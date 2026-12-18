"""Tests for scripts/brain.py, scripts/tracker.py and scripts/set_default_agent.py.

The real personas must pass the checks, broken ones must fail, and install /
uninstall must only ever touch links into a cc-brain build/ folder. Tests
render into a temporary checkout and a temporary home, never the real ones."""

from __future__ import annotations

import argparse
import contextlib
import io
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("brain", ROOT / "scripts" / "brain.py")
assert spec is not None and spec.loader is not None
brain = importlib.util.module_from_spec(spec)
sys.modules["brain"] = brain
spec.loader.exec_module(brain)


def personas_by_name() -> dict:
    return {p.name: p for p in brain.load()}


def with_meta(p, **changes):
    return replace(p, meta={**p.meta, **changes})


def errors_after(name: str, **changes) -> list[str]:
    ps = personas_by_name()
    ps[name] = with_meta(ps[name], **changes)
    return brain.check(list(ps.values()))


# The two settled lines, copied verbatim from the issue text. Each is one Markdown line. They pin that text
# on purpose, so a change to either rule must change these constants too.
NO_DIRECT_WRITE = "Never write hosted or production data directly, meaning any write that bypasses the deployed application: SQL, database consoles, bulk or admin data APIs, or scripts or MCP tools against the data store. Stored data changes only through migrations or data processes committed to the repo, reviewed through the gates, and applied by its CI/CD at deployment. Using the deployed application's own UI or API on a non-production environment the user approved stays allowed; production stays off limits. Before running migrations, data jobs or tests that connect to a database themselves, resolve and print the target database, and stop unless it is on this machine: a file on a local disk, or a database server running here (a local install or a container); a port that forwards to another host is not (`lsof -nP -iTCP:<port> -sTCP:LISTEN` shows what listens), and if you cannot tell, stop."
WRITABLE_SET = '> The data-engineer may write only to a database file or container it created on this machine for this run, or a copy on this machine (file, or container it started) that the brief names; never a database reached over a network (including a file on a network mount or in a cloud-synced folder), or a localhost port it did not start, whatever the brief calls it.'
NO_DIRECT_WRITE_PHRASE = "Never write hosted or production data directly"


def rendered_agents() -> dict[str, str]:
    return {p.stem: t for p, t in brain.rendered_files(brain.load()).items() if p.parent == brain.BUILD_AGENTS}


def lines_with(text: str, phrase: str) -> list[str]:
    return [line for line in text.splitlines() if phrase in line]


class CheckTests(unittest.TestCase):
    def test_repo_personas_pass(self):
        self.assertEqual(brain.check(brain.load()), [])

    def test_specialist_with_agent_tool_fails(self):
        errors = errors_after("engineer", disallowedTools="mcp__claude-code-remote, mcp__computer-use")
        self.assertTrue(any("engineer" in e and "Agent" in e for e in errors), errors)

    def test_read_only_evaluator_cannot_write(self):
        denied = personas_by_name()["adversarial-evaluator"].meta["disallowedTools"].replace("Write, ", "")
        errors = errors_after("adversarial-evaluator", disallowedTools=denied)
        self.assertTrue(any("read-only" in e for e in errors), errors)

    def test_specialists_must_deny_remote_and_desktop_mcp(self):
        errors = errors_after("engineer", disallowedTools="Agent, mcp__claude-code-remote")
        self.assertTrue(any("engineer" in e and "mcp__computer-use" in e for e in errors), errors)

    def test_orchestrator_team_table_must_list_every_specialist(self):
        ps = personas_by_name()
        ps["orchestrator"] = replace(ps["orchestrator"], body=ps["orchestrator"].body.replace("| `ux-designer` |", "| ux |"))
        errors = brain.check(list(ps.values()))
        self.assertTrue(any("team table has no row for ['ux-designer']" in e for e in errors), errors)

    def test_orchestrator_spawn_list_must_match_specialists(self):
        tools = personas_by_name()["orchestrator"].meta["tools"].replace("sdet", "general-purpose")
        errors = errors_after("orchestrator", tools=tools)
        self.assertTrue(any("missing ['sdet']" in e and "general-purpose" in e for e in errors), errors)

    def test_bad_model_effort_and_unknown_key_fail(self):
        errors = errors_after("tester", model="gpt", effort="extreme", colour="red")
        self.assertTrue(any("model 'gpt'" in e for e in errors), errors)
        self.assertTrue(any("effort 'extreme'" in e for e in errors), errors)
        self.assertTrue(any("unknown frontmatter keys ['colour']" in e for e in errors), errors)

    def test_bypass_permissions_mode_fails(self):
        errors = errors_after("engineer", permissionMode="bypassPermissions")
        self.assertTrue(any("skips every permission check" in e for e in errors), errors)
        self.assertEqual(errors_after("engineer", permissionMode="acceptEdits"), [])

    def test_code_reviewer_is_read_only(self):
        self.assertIn("code-reviewer", brain.READ_ONLY)
        errors = errors_after("code-reviewer", disallowedTools="Agent, mcp__claude-code-remote, mcp__computer-use")
        self.assertTrue(any("code-reviewer" in e and "read-only" in e for e in errors), errors)

    def test_orchestrator_must_know_the_new_specialists(self):
        for name in ("code-reviewer", "release-engineer"):
            ps = personas_by_name()
            ps["orchestrator"] = replace(ps["orchestrator"], body=ps["orchestrator"].body.replace(f"| `{name}` |", "| x |"))
            errors = brain.check(list(ps.values()))
            self.assertTrue(any(f"team table has no row for ['{name}']" in e for e in errors), errors)
            tools = personas_by_name()["orchestrator"].meta["tools"].replace(f"{name}, ", "")
            errors = errors_after("orchestrator", tools=tools)
            self.assertTrue(any(f"missing ['{name}']" in e for e in errors), errors)

    def test_folder_access_is_only_the_tasks_folder(self):
        """Only these three `--add-dir` forms appear in the sources, so folder access stays the tasks folder."""
        found = set()
        for path in (*ROOT.glob("scripts/*.py"), *ROOT.glob("personas/**/*.md"), *ROOT.glob("pipelines/*.md")):
            found |= set(re.findall(r'--add-dir[= ]"?[^ "]+', path.read_text(encoding="utf-8")))
        self.assertEqual(found, {"--add-dir <dir>", '--add-dir="$HOME/.cc-brain/tasks',
                                 "--add-dir={shlex.quote(str(tasks_dir()))}"})

    def test_missing_persona_fails(self):
        ps = personas_by_name()
        del ps["marketeer"]
        self.assertTrue(any("persona set" in e for e in brain.check(list(ps.values()))))


class ParseTests(unittest.TestCase):
    def parse_text(self, text: str):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.md"
            path.write_bytes(text.encode())
            return brain.parse(path)

    def test_crlf_is_accepted(self):
        p = self.parse_text("---\r\nname: x\r\nmodel: opus\r\n---\r\nbody\r\n")
        self.assertEqual(p.meta, {"name": "x", "model": "opus"})

    def test_duplicate_key_is_rejected(self):
        with self.assertRaisesRegex(brain.PersonaError, "duplicate"):
            self.parse_text("---\nname: x\nname: y\n---\nbody\n")

    def test_missing_frontmatter_is_rejected(self):
        with self.assertRaisesRegex(brain.PersonaError, "frontmatter"):
            self.parse_text("# no frontmatter\n")

    def test_indented_or_keyless_lines_are_rejected(self):
        with self.assertRaisesRegex(brain.PersonaError, "key: value"):
            self.parse_text("---\nname: x\n  - nested\n---\nbody\n")


class RenderTests(unittest.TestCase):
    def test_specialists_get_shared_protocol_orchestrator_does_not(self):
        protocol = brain.SHARED_PROTOCOL.read_text()
        ps = personas_by_name()
        self.assertIn("## Working protocol", brain.render_agent(ps["sdet"], protocol))
        self.assertNotIn("## Working protocol", brain.render_agent(ps["orchestrator"], protocol))

    def test_template_launches_agent_with_effort_auto_mode_and_tasks_dir(self):
        with mock.patch.dict(os.environ, {"BRAIN_HOME": "/h"}):
            text = brain.render_template(personas_by_name()["architect"])
        self.assertIn("command: claude --agent architect --effort high "
                      "--permission-mode auto --add-dir=/h/.cc-brain/tasks\n", text)
        self.assertNotIn("<!--", text)  # herdr would send it as part of the task

    def test_rendered_frontmatter_round_trips(self):
        protocol = brain.SHARED_PROTOCOL.read_text()
        with tempfile.TemporaryDirectory() as tmp:
            for p in brain.load():
                for text in (brain.render_agent(p, protocol), brain.render_template(p)):
                    path = Path(tmp) / f"{p.name}.md"
                    path.write_text(text)
                    self.assertEqual(brain.parse(path).meta["name"], p.name)


class LauncherTests(unittest.TestCase):
    def test_launcher_creates_tasks_dir_and_execs_the_orchestrator_in_auto_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            home = tmp / "my home"  # a space, to prove the quoting
            with mock.patch.dict(os.environ, {"BRAIN_HOME": str(home)}):
                launcher = tmp / "cc-brain"
                launcher.write_text(brain.render_launcher())
            fake = tmp / "fakebin"
            fake.mkdir()
            (fake / "claude").write_text('#!/bin/sh\nfor a in "$@"; do printf "%s\\n" "$a"; done\n')
            (fake / "claude").chmod(0o755)
            out = subprocess.run(["sh", str(launcher), "fix #12", "--resume"], capture_output=True, text=True,
                                 env={**os.environ, "PATH": f"{fake}{os.pathsep}{os.environ['PATH']}"})
            self.assertEqual(out.returncode, 0, out.stderr)
            tasks = home / ".cc-brain" / "tasks"
            self.assertTrue(tasks.is_dir())
            # `--add-dir` is variadic in claude: it must be one `--add-dir=<dir>`
            # argument, or the prompt after it is read as another folder.
            self.assertEqual(out.stdout.splitlines(), ["--agent", "orchestrator", "--permission-mode", "auto",
                                                       f"--add-dir={tasks}", "fix #12", "--resume"])


class InstallTests(unittest.TestCase):
    """Runs against a fake checkout (tmp/checkout) and a fake home (tmp/home)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        checkout = self.tmp / "checkout"
        (checkout / "scripts").mkdir(parents=True)
        (checkout / "scripts" / "brain.py").write_text(brain.HOOK_MARKER)
        build = checkout / "build"
        for name, value in (("BUILD", build), ("BUILD_AGENTS", build / "claude-agents"),
                            ("BUILD_TEMPLATES", build / "herdr-templates"), ("BUILD_BIN", build / "bin")):
            patcher = mock.patch.object(brain, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        env = mock.patch.dict(os.environ, {"BRAIN_HOME": str(self.tmp / "home")})
        env.start()
        self.addCleanup(env.stop)
        brain.render(brain.load())
        self.agents = brain.claude_agents_dir()

    def install(self) -> list[str]:
        return (brain.link_all(brain.BUILD_AGENTS, self.agents)
                + brain.link_all(brain.BUILD_TEMPLATES, brain.herdr_templates_dir())
                + brain.link_all(brain.BUILD_BIN, brain.bin_dir(), brain.LAUNCHER))

    def uninstall(self) -> int:
        return (brain.unlink_all(self.agents) + brain.unlink_all(brain.herdr_templates_dir())
                + brain.unlink_all(brain.bin_dir(), brain.LAUNCHER))

    def test_install_links_everything_and_uninstall_removes_it(self):
        self.assertEqual(self.install(), [])
        self.assertEqual(len(list(self.agents.glob("*.md"))), 14)
        self.assertEqual(len(list(brain.herdr_templates_dir().glob("*.md"))), 14)
        self.assertTrue(os.access(brain.bin_dir() / brain.LAUNCHER, os.X_OK))
        self.assertEqual(self.uninstall(), 29)

    def test_the_users_own_files_in_their_bin_folder_are_left_alone(self):
        bin_dir = brain.bin_dir()
        bin_dir.mkdir(parents=True)
        theirs = bin_dir / brain.LAUNCHER
        theirs.write_text("#!/bin/sh\necho mine\n")
        (bin_dir / "other-tool").write_text("x")
        self.assertEqual(self.install(), [str(theirs)])
        self.uninstall()
        self.assertEqual(theirs.read_text(), "#!/bin/sh\necho mine\n")
        self.assertTrue((bin_dir / "other-tool").exists())

    def test_uninstall_removes_a_broken_launcher_link(self):
        bin_dir = brain.bin_dir()
        bin_dir.mkdir(parents=True)
        gone = self.tmp / "removed-worktree" / "build" / "bin" / brain.LAUNCHER
        (bin_dir / brain.LAUNCHER).symlink_to(gone)
        self.assertEqual(brain.unlink_all(bin_dir, brain.LAUNCHER), 1)

    def test_foreign_files_and_links_are_never_replaced_or_removed(self):
        self.agents.mkdir(parents=True)
        mine = self.agents / "architect.md"
        mine.write_text("the user's own architect")
        elsewhere = self.tmp / "elsewhere.md"
        elsewhere.write_text("x")
        foreign_link = self.agents / "engineer.md"
        foreign_link.symlink_to(elsewhere)

        conflicts = self.install()
        self.assertEqual(sorted(conflicts), sorted([str(mine), str(foreign_link)]))
        self.assertEqual(mine.read_text(), "the user's own architect")

        brain.unlink_all(self.agents)
        self.assertTrue(mine.exists() and foreign_link.is_symlink())

    def test_links_into_another_projects_build_are_not_ours(self):
        other = self.tmp / "other-brain"
        (other / "scripts").mkdir(parents=True)
        (other / "scripts" / "brain.py").write_text("# a different project's brain.py")
        target = other / "build" / "claude-agents" / "architect.md"
        target.parent.mkdir(parents=True)
        target.write_text("theirs")
        self.agents.mkdir(parents=True)
        link = self.agents / "architect.md"
        link.symlink_to(target)

        self.assertEqual(self.install(), [str(link)])
        self.assertEqual(brain.unlink_all(self.agents), 13)
        self.assertEqual(link.resolve(), target.resolve())

    def test_relative_links_resolve_against_the_link_folder(self):
        self.agents.mkdir(parents=True)
        link = self.agents / "architect.md"
        link.symlink_to(os.path.relpath(brain.BUILD_AGENTS / "architect.md", self.agents))
        with mock.patch("os.getcwd", return_value="/"):
            self.assertTrue(brain.ours(link))

    def test_links_from_a_removed_checkout_are_ours_and_get_replaced(self):
        gone = self.tmp / "removed-worktree" / "build" / "claude-agents" / "architect.md"
        self.agents.mkdir(parents=True)
        (self.agents / "architect.md").symlink_to(gone)
        self.assertEqual(self.install(), [])
        self.assertTrue((self.agents / "architect.md").exists())

    def test_stale_links_for_removed_personas_are_cleaned_up(self):
        self.agents.mkdir(parents=True)
        stale = self.agents / "old-persona.md"
        stale.symlink_to(brain.BUILD_AGENTS / "old-persona.md")  # no such build file
        self.install()
        self.assertFalse(stale.is_symlink())


class HookTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.hooks = Path(tmp.name) / "hooks"

    def test_install_writes_executable_hooks_and_remove_deletes_them(self):
        self.assertEqual(brain.install_hooks(self.hooks), [])
        for name in brain.HOOKS:
            self.assertTrue(os.access(self.hooks / name, os.X_OK))
        self.assertIn('[ "$1" = rebase ] || exit 0', (self.hooks / "post-rewrite").read_text())
        self.assertEqual(brain.remove_hooks(self.hooks), 2)
        self.assertEqual(list(self.hooks.iterdir()), [])

    def test_the_users_own_hooks_are_never_replaced_or_removed(self):
        self.hooks.mkdir()
        theirs = self.hooks / "post-merge"
        theirs.write_text("#!/bin/sh\necho mine\n")
        self.assertEqual(brain.install_hooks(self.hooks), [str(theirs)])
        self.assertEqual(brain.remove_hooks(self.hooks), 1)  # only post-rewrite
        self.assertEqual(theirs.read_text(), "#!/bin/sh\necho mine\n")


@unittest.skipUnless(shutil.which("git"), "needs git")
class PullReinstallsTests(unittest.TestCase):
    """End to end: install in a clone, change a persona upstream, `git pull`,
    and the installed agent shows the change without running `make install`."""

    def git(self, cwd: Path, *args: str) -> None:
        subprocess.run(["git", *args], cwd=cwd, env=self.env, check=True, capture_output=True)

    def test_pull_rerenders_the_installed_agent(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self.env = {**os.environ, "BRAIN_HOME": str(tmp / "home"), "GIT_CONFIG_GLOBAL": os.devnull,
                        "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
            upstream = tmp / "upstream"
            for part in ("personas", "pipelines", "scripts"):
                shutil.copytree(ROOT / part, upstream / part)
            self.git(upstream, "init", "-q", "-b", "main")
            self.git(upstream, "add", ".")
            self.git(upstream, "commit", "-qm", "init")
            self.git(tmp, "clone", "-q", str(upstream), "clone")
            clone = tmp / "clone"
            subprocess.run([sys.executable, "scripts/brain.py", "install"], cwd=clone, env=self.env, stdin=subprocess.DEVNULL,
                           check=True, capture_output=True)

            persona = upstream / "personas" / "tester.md"
            persona.write_text(persona.read_text() + "\nPULL-PROPAGATION-MARKER\n")
            self.git(upstream, "commit", "-qam", "change tester")
            self.git(clone, "pull", "-q", "--ff-only")

            installed = tmp / "home" / ".claude" / "agents" / "tester.md"
            self.assertIn("PULL-PROPAGATION-MARKER", installed.read_text())


class SetDefaultAgentTests(unittest.TestCase):
    def run_script(self, home: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "set_default_agent.py"), *args],
                              env={**os.environ, "BRAIN_HOME": str(home)}, capture_output=True, text=True)

    def test_set_then_unset_keeps_other_settings_and_backs_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".claude" / "agents").mkdir(parents=True)
            (home / ".claude" / "agents" / "orchestrator.md").write_text("x")
            settings = home / ".claude" / "settings.json"
            settings.write_text(json.dumps({"model": "opus"}))

            tasks = str(home / ".cc-brain" / "tasks")
            self.assertEqual(self.run_script(home, "orchestrator").returncode, 0)
            self.assertEqual(json.loads(settings.read_text()), {
                "model": "opus", "agent": "orchestrator",
                "permissions": {"additionalDirectories": [tasks]}})
            self.assertTrue(Path(tasks).is_dir())
            self.assertEqual(self.run_script(home, "--unset").returncode, 0)
            self.assertEqual(json.loads(settings.read_text()), {"model": "opus"})
            self.assertEqual(len(list(settings.parent.glob("settings.json.bak-*"))), 2)

    def test_unset_keeps_the_users_own_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".claude" / "agents").mkdir(parents=True)
            (home / ".claude" / "agents" / "orchestrator.md").write_text("x")
            settings = home / ".claude" / "settings.json"
            mine = {"permissions": {"allow": ["Bash(make:*)"], "additionalDirectories": ["/srv/data"]}}
            settings.write_text(json.dumps(mine))
            self.run_script(home, "orchestrator")
            self.run_script(home, "orchestrator")  # twice: no duplicate entry
            dirs = json.loads(settings.read_text())["permissions"]["additionalDirectories"]
            self.assertEqual(dirs, ["/srv/data", str(home / ".cc-brain" / "tasks")])
            self.run_script(home, "--unset")
            self.assertEqual(json.loads(settings.read_text()), mine)

    def test_malformed_permissions_are_refused_without_a_backup(self):
        for bad in ({"permissions": None}, {"permissions": []}, {"permissions": {"additionalDirectories": "/srv"}}):
            with tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp)
                (home / ".claude" / "agents").mkdir(parents=True)
                (home / ".claude" / "agents" / "orchestrator.md").write_text("x")
                settings = home / ".claude" / "settings.json"
                settings.write_text(json.dumps(bad))
                result = self.run_script(home, "orchestrator")
                self.assertEqual(result.returncode, 1, bad)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(json.loads(settings.read_text()), bad)
                self.assertEqual(list(settings.parent.glob("settings.json.bak-*")), [])

    def test_unset_keeps_empty_containers_it_did_not_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            settings = home / ".claude" / "settings.json"
            settings.parent.mkdir(parents=True)
            mine = {"agent": "orchestrator", "permissions": {"additionalDirectories": []}}
            settings.write_text(json.dumps(mine))
            self.run_script(home, "--unset")
            self.assertEqual(json.loads(settings.read_text()), {"permissions": {"additionalDirectories": []}})

    def test_refuses_an_agent_that_is_not_installed(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_script(Path(tmp), "--help")
            self.assertEqual(result.returncode, 1)
            self.assertFalse((Path(tmp) / ".claude" / "settings.json").exists())



class PipelineFixture(unittest.TestCase):
    """Pipelines copied into a temp folder that PIPELINES_DIR points at, so a test can break them."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.dir = self.tmp / "pipelines"
        shutil.copytree(ROOT / "pipelines", self.dir)
        patcher = mock.patch.object(brain, "PIPELINES_DIR", self.dir)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write(self, name: str, steps: str | None = None, text: str | None = None, **meta: str) -> None:
        fields = {"name": name, "title": "T", "when": "W.", "steps": steps or "engineer", **meta}
        header = "\n".join(f"{k}: {v}" for k, v in fields.items() if v is not None)
        (self.dir / f"{name}.md").write_text(text if text is not None else f"---\n{header}\n---\n\nbody\n")

    def errors(self) -> list[str]:
        return brain.check_pipelines()


class PipelineCheckTests(PipelineFixture):
    def test_repo_pipelines_pass_and_cover_every_specialist(self):
        self.assertEqual(brain.check(brain.load()), [])
        self.assertEqual([p.name for p in brain.load_pipelines()], list(brain.PIPELINES))

    def test_new_personas_are_registered(self):
        specialists = brain.SPECIALISTS
        self.assertEqual(specialists.index("code-reviewer"), specialists.index("tester") + 1)
        self.assertEqual(specialists.index("release-engineer"), specialists.index("adversarial-evaluator") + 1)
        self.assertEqual(len(brain.PIPELINES), 14)

    def test_data_quality_and_bug_steps(self):
        pipelines = {pl.name: pl for pl in brain.load_pipelines()}
        self.assertEqual(pipelines["data-quality"].steps_text(), "data-analyst > user:decide")
        self.assertEqual(pipelines["bug"].steps_text(),
                         "data-analyst:check? > sdet > tester > code-reviewer > adversarial-evaluator:code > release-engineer?")
        self.assertIn("data-quality", brain.PIPELINES)
        bug = " ".join(pipelines["bug"].body.split())
        self.assertIn("data-analyst:check", bug)
        self.assertIn("out loud", bug)
        quality = " ".join(pipelines["data-quality"].body.split())
        for phrase in ("supported, not supported or can't tell", "needs the user's yes and a budget first",
                       "needs no worktree", "a source confirmed local (rule 3 in [`personas/_shared/data.md`](../personas/_shared/data.md)) needs neither", "a `bug` run", "a `schema` run", "scratch folder is deleted"):
            self.assertIn(phrase, quality, phrase)
        self.assertIn('step="data-analyst"', pipelines["data-quality"].example)

    def test_missing_and_extra_pipeline_files_fail(self):
        (self.dir / "spike.md").unlink()
        self.write("bonus")
        errors = self.errors()
        self.assertTrue(any("no file for ['spike']" in e for e in errors), errors)
        self.assertTrue(any("unexpected files ['bonus']" in e for e in errors), errors)

    def test_missing_pipelines_folder_fails(self):
        with mock.patch.object(brain, "PIPELINES_DIR", self.tmp / "nope"):
            self.assertTrue(any("no file for" in e for e in brain.check_pipelines()))

    def test_missing_empty_and_unknown_keys_fail(self):
        self.write("spike", title=None)
        self.assertTrue(any("spike.md: missing frontmatter keys ['title']" in e for e in self.errors()))
        self.write("spike", when="")
        self.assertTrue(any("missing frontmatter keys ['when']" in e for e in self.errors()))
        self.write("spike", colour="red")
        self.assertTrue(any("unknown frontmatter keys ['colour']" in e for e in self.errors()))

    def test_name_must_match_the_file(self):
        self.write("spike", text="---\nname: other\ntitle: T\nwhen: W.\nsteps: architect\n---\nbody\n")
        self.assertTrue(any("name 'other' must match the file name 'spike'" in e for e in self.errors()))

    def test_a_file_without_frontmatter_is_reported_not_raised(self):
        self.write("spike", text="# nothing\n")
        self.assertTrue(any("spike.md: missing '---' frontmatter" in e for e in self.errors()))

    def test_malformed_steps_fail_with_a_useful_error(self):
        cases = {
            "architect > > engineer": "empty stage",
            "architect >": "empty stage",
            "architect + > engineer": "empty step",
            "architect > wizard": "unknown actor 'wizard'",
            "architect:Design": "label 'Design' must match",
            "architect:": "label '' must match",
            "architect:a_b": "label 'a_b' must match",
            "architect?:design": "'?' may only end a step",
            "architect?? > engineer": "'?' may only end a step",
            "architect:design?? ": "'?' may only end a step",
        }
        for steps, expected in cases.items():
            self.write("spike", steps)
            errors = self.errors()
            self.assertTrue(any("spike.md" in e and expected in e for e in errors), (steps, errors))

    def test_valid_step_forms_parse_into_stages(self):
        stages = brain.parse_steps("product-manager? > engineer + platform-engineer? > adversarial-evaluator:code > user:approve")
        self.assertEqual([[s.text() for s in st.steps] for st in stages], [
            ["product-manager?"], ["engineer", "platform-engineer?"], ["adversarial-evaluator:code"], ["user:approve"]])
        self.assertTrue(stages[0].steps[0].optional)
        self.assertEqual(stages[2].steps[0], brain.Step("adversarial-evaluator", "code", False))
        self.assertEqual(stages[3].steps[0].actor, "user")
        self.assertEqual(brain.parse_steps("orchestrator:verify")[0].steps[0].actor, "orchestrator")

    def test_a_specialist_in_no_pipeline_is_reported(self):
        for path in self.dir.glob("*.md"):
            path.write_text(path.read_text().replace("tech-writer", "engineer"))
        errors = self.errors()
        self.assertEqual([e for e in errors if "never used" in e],
                         ["persona 'tech-writer' is never used by a pipeline; add it to a pipelines/*.md steps line"])
        self.assertTrue(any("never used" in e for e in brain.check(brain.load())))

    def test_an_on_demand_persona_may_be_in_no_pipeline(self):
        for path in self.dir.glob("*.md"):
            path.write_text(path.read_text().replace("tech-writer", "engineer"))
        with mock.patch.object(brain, "ON_DEMAND", ("tech-writer", "marketeer")):
            self.assertEqual([e for e in self.errors() if "never used" in e], [])

    def test_trackers_file_is_required(self):
        self.assertTrue(brain.SHARED_TRACKERS.is_file())
        with mock.patch.object(brain, "SHARED_TRACKERS", ROOT / "personas" / "_shared" / "absent.md"):
            self.assertIn("missing personas/_shared/absent.md", brain.check(brain.load()))


class PipelineRenderTests(PipelineFixture):
    def setUp(self):
        super().setUp()
        self.write("spike", "architect > user:decide", title="Spike", when="Answer a | question.",
                   text="---\nname: spike\ntitle: Spike\nwhen: Answer a | question.\nsteps: architect > user:decide\n---\n\n"
                        "Do the spike.\n\n## Example\n\n### A walk-through\n\nEXAMPLE-ONLY-TEXT\n\n```\n# not a heading\n```\n")
        self.pipelines = brain.load_pipelines()

    def test_orchestrator_gets_the_table_and_bodies_but_not_examples(self):
        text = brain.render_agent(personas_by_name()["orchestrator"], "PROTOCOL", pipelines=self.pipelines)
        self.assertIn("## Pipelines", text)
        self.assertIn("| Pipeline | When | Steps |", text)
        self.assertIn("| `spike` | Answer a \\| question. | architect > user:decide |", text)
        self.assertIn("### Spike (`spike`)\n\nDo the spike.", text)
        self.assertIn("| `feature` |", text)
        self.assertIn("engineer + platform-engineer? > tester > code-reviewer > adversarial-evaluator:code", text)
        self.assertNotIn("EXAMPLE-ONLY-TEXT", text)
        self.assertNotIn("walk-through", text)
        self.assertNotIn("Placeholder example", text)
        self.assertTrue(text.index("## The team") < text.index("## Pipelines"))

    def test_specialists_do_not_get_pipelines(self):
        text = brain.render_agent(personas_by_name()["engineer"], "PROTOCOL", pipelines=self.pipelines)
        self.assertNotIn("## Pipelines", text)

    def test_example_is_split_out_of_the_body(self):
        spike = next(p for p in self.pipelines if p.name == "spike")
        self.assertEqual(spike.body, "Do the spike.\n")
        self.assertIn("EXAMPLE-ONLY-TEXT", spike.example)
        # Every real pipeline's example ends in a brief for one of its own steps.
        for p in self.pipelines:
            if p.name != "spike":
                match = re.search(rf'<brief pipeline="{p.name}" step="([^"]+)">', p.example)
                self.assertIsNotNone(match, p.name)
                steps = {s.actor + (":" + s.label if s.label else "") for st in p.stages for s in st.steps}
                self.assertIn(match.group(1), steps, p.name)

    def test_docs_include_examples_with_headings_demoted(self):
        docs = brain.render_docs(self.pipelines)
        self.assertTrue(docs.startswith("<!-- Generated by `make docs`"))
        self.assertIn("edit pipelines/*.md and run `make docs`", docs)
        self.assertIn("| `spike` |", docs)
        self.assertIn("## Spike (`spike`)\n\nDo the spike.\n\n### Example (illustrative)\n\n#### A walk-through\n\nEXAMPLE-ONLY-TEXT", docs)
        self.assertIn("```\n# not a heading\n```", docs)  # code blocks are left alone

    def test_staleness_check_catches_drift(self):
        docs = self.tmp / "pipelines.md"
        with mock.patch.object(brain, "DOCS_PIPELINES", docs):
            stale = ["docs/pipelines.md is out of date; run `make docs`"]
            self.assertEqual(brain.check_docs(self.pipelines), stale)  # missing file
            docs.write_text(brain.render_docs(self.pipelines))
            self.assertEqual(brain.check_docs(self.pipelines), [])
            docs.write_text(docs.read_text() + "hand edit\n")
            self.assertEqual(brain.check_docs(self.pipelines), stale)
            docs.write_text(brain.render_docs(self.pipelines))
            self.write("spike", "architect", text="---\nname: spike\ntitle: Spike\nwhen: W.\nsteps: architect\n---\nx\n")
            self.assertEqual(brain.check_docs(brain.load_pipelines()), stale)

    def test_the_committed_docs_are_current(self):
        with mock.patch.object(brain, "PIPELINES_DIR", ROOT / "pipelines"):
            self.assertEqual(brain.check_docs(brain.load_pipelines()), [])

    def test_docs_command_writes_the_file_and_check_command_flags_drift(self):
        docs = self.tmp / "out.md"
        with mock.patch.object(brain, "DOCS_PIPELINES", docs), mock.patch.object(brain, "PIPELINES_DIR", ROOT / "pipelines"):
            self.assertEqual(brain.cmd_check(None), 1)
            self.assertEqual(brain.cmd_docs(None), 0)
            self.assertEqual(docs.read_text(), brain.render_docs(brain.load_pipelines()))
            self.assertEqual(brain.cmd_check(None), 0)


class TrackerRenderTests(unittest.TestCase):
    def render(self, name: str) -> str:
        return brain.render_agent(personas_by_name()[name], "PROTOCOL", "TRACKERS-TEXT\n", brain.load_pipelines())

    def test_trackers_go_to_the_orchestrator_and_tracker_writers_only(self):
        for name in ("orchestrator", "product-manager", "release-engineer"):
            self.assertIn("TRACKERS-TEXT", self.render(name), name)
        for name in set(brain.SPECIALISTS) - brain.TRACKER_WRITERS:
            self.assertNotIn("TRACKERS-TEXT", self.render(name), name)

    def test_trackers_follow_the_protocol_for_specialists(self):
        text = self.render("product-manager")
        self.assertLess(text.index("PROTOCOL"), text.index("TRACKERS-TEXT"))

    def test_render_writes_trackers_into_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp) / "build"
            with (mock.patch.object(brain, "BUILD", build), mock.patch.object(brain, "BUILD_AGENTS", build / "a"),
                  mock.patch.object(brain, "BUILD_TEMPLATES", build / "t"), mock.patch.object(brain, "BUILD_BIN", build / "b")):
                brain.render(brain.load())
            marker = brain.SHARED_TRACKERS.read_text().strip()
            self.assertIn(marker, (build / "a" / "orchestrator.md").read_text())
            self.assertIn(marker, (build / "a" / "release-engineer.md").read_text())
            self.assertNotIn(marker, (build / "a" / "engineer.md").read_text())
            self.assertIn("## Pipelines", (build / "a" / "orchestrator.md").read_text())


class TrackerCliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.config = self.home / ".cc-brain" / "config.json"

    def run_tracker(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "tracker.py"), *args],
                              env={**os.environ, "BRAIN_HOME": str(self.home)}, capture_output=True, text=True)

    def stored(self):
        return json.loads(self.config.read_text())

    def test_show_with_nothing_set_reads_none_set_and_writes_nothing(self):
        result = self.run_tracker()
        self.assertEqual((result.returncode, result.stdout.strip()), (0, "none set"))
        self.assertFalse(self.config.exists())

    def test_each_kind_is_stored_and_shown(self):
        cases = [
            (("--kind", "github"), {"kind": "github"}),
            (("--kind", "jira", "--project", "ABC"), {"kind": "jira", "project": "ABC"}),
            (("--kind", "jira", "--project", "AB_1", "--site", "example.atlassian.net"),
             {"kind": "jira", "project": "AB_1", "site": "example.atlassian.net"}),
            (("--kind", "markdown"), {"kind": "markdown", "dir": "docs/issues"}),
            (("--kind", "markdown", "--dir", "notes/todo"), {"kind": "markdown", "dir": "notes/todo"}),
        ]
        for args, expected in cases:
            self.assertEqual(self.run_tracker(*args).returncode, 0, args)
            self.assertEqual(self.stored(), {"tracker": expected})
            self.assertEqual(json.loads(self.run_tracker().stdout), expected)

    def test_other_keys_are_kept(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_text(json.dumps({"theme": "dark", "tracker": {"kind": "github"}}))
        self.assertEqual(self.run_tracker("--kind", "markdown").returncode, 0)
        self.assertEqual(self.stored(), {"theme": "dark", "tracker": {"kind": "markdown", "dir": "docs/issues"}})
        self.assertEqual(list(self.config.parent.glob(".config.json.*")), [])  # no temp file left behind

    def test_invalid_input_exits_1_and_changes_nothing(self):
        self.config.parent.mkdir(parents=True)
        original = json.dumps({"tracker": {"kind": "github"}})
        self.config.write_text(original)
        bad = [
            ("--kind", "trello"),
            ("--kind", "jira"),
            ("--kind", "jira", "--project", "abc"),
            ("--kind", "jira", "--project", "A"),
            ("--kind", "jira", "--project", "ABC", "--site", "not a host"),
            ("--kind", "github", "--project", "ABC"),
            ("--kind", "markdown", "--site", "example.atlassian.net"),
            ("--kind", "jira", "--project", "ABC", "--dir", "docs"),
            ("--kind", "markdown", "--dir", "/etc"),
            ("--kind", "markdown", "--dir", "~/issues"),
            ("--kind", "markdown", "--dir", "../outside"),
            ("--kind", "markdown", "--dir", "a/../../b"),
            ("--kind", "markdown", "--dir", ""),
            ("--project", "ABC"),
        ]
        for args in bad:
            result = self.run_tracker(*args)
            self.assertEqual(result.returncode, 1, args)
            self.assertTrue(result.stderr.startswith("error:"), (args, result.stderr))
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(self.config.read_text(), original, args)

    def test_a_corrupt_config_is_refused_untouched(self):
        self.config.parent.mkdir(parents=True)
        for text in ("{not json", "[1, 2]"):
            self.config.write_text(text)
            for args in ((), ("--kind", "github")):
                result = self.run_tracker(*args)
                self.assertEqual(result.returncode, 1, (text, args))
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(self.config.read_text(), text)

    def test_make_target_passes_the_variables_through(self):
        if not shutil.which("make"):
            self.skipTest("needs make")
        env = {**os.environ, "BRAIN_HOME": str(self.home)}
        out = subprocess.run(["make", "-s", "tracker", "KIND=jira", "PROJECT=ABC", "SITE=example.atlassian.net"],
                             cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.stored(), {"tracker": {"kind": "jira", "project": "ABC", "site": "example.atlassian.net"}})
        shown = subprocess.run(["make", "-s", "tracker"], cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertIn('"project": "ABC"', shown.stdout)


    def test_make_ignores_exported_variables_and_quotes_values(self):
        if not shutil.which("make"):
            self.skipTest("needs make")
        env = {**os.environ, "BRAIN_HOME": str(self.home), "PROJECT": "LEAK", "DIR": "x", "KIND": "jira"}
        shown = subprocess.run(["make", "-s", "tracker"], cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual((shown.returncode, shown.stdout.strip()), (0, "none set"), shown.stderr)
        odd = "it's here/$(echo x)"
        out = subprocess.run(["make", "-s", "tracker", "KIND=markdown", f"DIR={odd}"],
                             cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.stored(), {"tracker": {"kind": "markdown", "dir": odd}})

    def test_write_keeps_permissions_and_follows_a_symlink(self):
        real = self.home / "dotfiles" / "config.json"
        real.parent.mkdir(parents=True)
        real.write_text("{}\n")
        real.chmod(0o640)
        self.config.parent.mkdir(parents=True)
        self.config.symlink_to(real)
        self.assertEqual(self.run_tracker("--kind", "github").returncode, 0)
        self.assertTrue(self.config.is_symlink())
        self.assertEqual(oct(real.stat().st_mode & 0o777), oct(0o640))
        self.assertEqual(json.loads(real.read_text()), {"tracker": {"kind": "github"}})

    def test_unreadable_config_is_a_clean_error(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_bytes(b"\xff\xfe not utf-8")
        result = self.run_tracker("--kind", "github")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(self.config.read_bytes(), b"\xff\xfe not utf-8")

    def test_site_labels_are_checked_one_by_one(self):
        for bad in ("a..b", "a.-b.com", "-a.com"):
            self.assertEqual(self.run_tracker("--kind", "jira", "--project", "ABC", "--site", bad).returncode, 1, bad)


class MarkdownStructureTests(PipelineFixture):
    BASE = "---\nname: spike\ntitle: S\nwhen: W.\nsteps: architect > user:decide\n---\n\n"

    def test_example_heading_inside_a_fence_does_not_split(self):
        self.write("spike", text=self.BASE + "Body.\n\n```md\n## Example\n```\n\nMore body.\n\n## Example\n\nEX\n")
        spike = next(p for p in brain.load_pipelines() if p.name == "spike")
        self.assertIn("More body.", spike.body)
        self.assertEqual(spike.example, "EX")

    def test_sections_after_the_example_or_big_headings_in_the_body_are_errors(self):
        for text in (self.BASE + "Body.\n\n## Example\n\nEX\n\n## Notes\n\nlost\n",
                     self.BASE + "## Notes\n\nBody.\n",
                     self.BASE + "Body.\n\n## Example\n\nA\n\n## Example\n\nB\n"):
            self.write("spike", text=text)
            self.assertTrue(any("pipelines/spike.md" in e for e in self.errors()), text)

    def test_demote_skips_tilde_indented_and_long_fences_and_non_headings(self):
        text = "# H\n~~~sh\n# c1\n~~~\n  ```\n# c2\n  ```\n````\n```\n# c3\n````\n#142 is not a heading\n## H2"
        self.assertEqual(brain.demote(text),
                         "## H\n~~~sh\n# c1\n~~~\n  ```\n# c2\n  ```\n````\n```\n# c3\n````\n#142 is not a heading\n### H2")

    def test_the_same_step_twice_in_a_stage_is_an_error(self):
        self.write("spike", "architect + architect > user:decide")
        self.assertTrue(any("same step twice" in e for e in self.errors()))

    def test_docs_explain_the_steps_notation(self):
        self.assertIn(brain.STEPS_LEGEND, brain.render_docs(brain.load_pipelines()))



class TrackerPromptTests(unittest.TestCase):
    """`make install` asks for a tracker when none is set, interactively only."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        patcher = mock.patch.dict(os.environ, {"BRAIN_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        sys.path.insert(0, str(ROOT / "scripts"))
        self.addCleanup(sys.path.remove, str(ROOT / "scripts"))
        import tracker
        self.tracker = tracker

    def answer(self, *answers: str):
        replies = iter(answers)
        said: list[str] = []
        result = self.tracker.prompt(ask=lambda _: next(replies), say=said.append)
        return result, said

    def test_each_choice_is_stored(self):
        cases = [(("1",), {"kind": "github"}),
                 (("2", "ABC", "example.atlassian.net"), {"kind": "jira", "project": "ABC", "site": "example.atlassian.net"}),
                 (("3", ""), {"kind": "markdown", "dir": "docs/issues"}),
                 (("markdown", "notes"), {"kind": "markdown", "dir": "notes"})]
        for answers, expected in cases:
            self.assertEqual(self.answer(*answers)[0], expected, answers)
            self.assertEqual(self.tracker.current(), expected)

    def test_enter_skips_and_stores_nothing(self):
        result, said = self.answer("")
        self.assertIsNone(result)
        self.assertIsNone(self.tracker.current())
        self.assertTrue(any("make tracker" in s for s in said))

    def test_bad_answers_are_asked_again(self):
        result, said = self.answer("9", "2", "abc", "", "2", "ABC", "")
        self.assertEqual(result, {"kind": "jira", "project": "ABC"})
        self.assertTrue(any("1, 2 or 3" in s for s in said))
        self.assertTrue(any(s.startswith("error:") for s in said))

    def test_install_asks_only_when_interactive_unset_and_not_from_the_hook(self):
        with mock.patch.object(self.tracker, "prompt") as prompt, mock.patch.object(sys.stdin, "isatty", return_value=False):
            brain.ask_for_tracker()
            prompt.assert_not_called()
        with mock.patch.object(self.tracker, "prompt") as prompt, mock.patch.object(sys.stdin, "isatty", return_value=True):
            with mock.patch.dict(os.environ, {"BRAIN_FROM_HOOK": "1"}):
                brain.ask_for_tracker()
            prompt.assert_not_called()
            brain.ask_for_tracker()
            prompt.assert_called_once()
        self.answer("1")
        with mock.patch.object(self.tracker, "prompt") as prompt, mock.patch.object(sys.stdin, "isatty", return_value=True):
            brain.ask_for_tracker()
            prompt.assert_not_called()


class DataRulesTests(unittest.TestCase):
    """personas/_shared/data.md goes to the personas in DATA_PERSONAS, after the protocol."""

    def render(self, name: str) -> str:
        return brain.render_agent(personas_by_name()[name], "PROTOCOL", "TRACKERS-TEXT\n", brain.load_pipelines(),
                                  data="DATA-TEXT\n")

    def rule(self, n: int) -> str:
        """The text of data rule `n`, whitespace-normalised."""
        text = brain.SHARED_DATA.read_text(encoding="utf-8")
        body = re.split(rf"^### {n}\. ", text, flags=re.M)[1]
        return " ".join(re.split(r"^### \d+\. ", body, flags=re.M)[0].split())

    def test_data_file_is_required(self):
        self.assertTrue(brain.SHARED_DATA.is_file())
        with mock.patch.object(brain, "SHARED_DATA", ROOT / "personas" / "_shared" / "absent.md"):
            self.assertIn("missing personas/_shared/absent.md", brain.check(brain.load()))

    def test_data_personas_must_be_specialists(self):
        for stray in ("nobody", brain.PRIMARY):  # the Orchestrator is not a specialist: it must never get the data rules
            with self.subTest(stray=stray), mock.patch.object(brain, "DATA_PERSONAS", {"engineer", stray}):
                errors = brain.check(brain.load())
            self.assertTrue(any(f"DATA_PERSONAS names ['{stray}']" in e for e in errors), errors)

    def test_data_text_goes_to_data_personas_only_and_after_the_protocol(self):
        with mock.patch.object(brain, "DATA_PERSONAS", {"engineer"}):
            text = self.render("engineer")
            self.assertLess(text.index("PROTOCOL"), text.index("DATA-TEXT"))
            for name in set(brain.SPECIALISTS) - {"engineer"}:
                self.assertNotIn("DATA-TEXT", self.render(name), name)
            self.assertNotIn("DATA-TEXT", self.render("orchestrator"))

    def test_data_text_goes_before_the_trackers(self):
        with mock.patch.object(brain, "DATA_PERSONAS", {"product-manager"}):
            text = self.render("product-manager")
        self.assertLess(text.index("DATA-TEXT"), text.index("TRACKERS-TEXT"))

    def test_render_without_data_text_adds_nothing(self):
        with mock.patch.object(brain, "DATA_PERSONAS", {"engineer"}):
            plain = brain.render_agent(personas_by_name()["engineer"], "PROTOCOL")
        self.assertNotIn("DATA-TEXT", plain)

    def test_render_writes_data_rules_into_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp) / "build"
            with (mock.patch.object(brain, "BUILD", build), mock.patch.object(brain, "BUILD_AGENTS", build / "a"),
                  mock.patch.object(brain, "BUILD_TEMPLATES", build / "t"), mock.patch.object(brain, "BUILD_BIN", build / "b")):
                brain.render(brain.load())
            marker = brain.SHARED_DATA.read_text().strip()
            self.assertIn(marker, (build / "a" / "data-analyst.md").read_text())
            self.assertNotIn(marker, (build / "a" / "engineer.md").read_text())

    def test_data_rules_name_the_read_only_modes_budget_and_scratch_folder(self):
        text = brain.SHARED_DATA.read_text(encoding="utf-8")
        for n in range(1, 7):
            self.assertIn(f"### {n}. ", text)
        for phrase in (
            "sqlite3 -readonly", "?mode=ro", "read_only=True", "(READ_ONLY)", "SET TRANSACTION READ ONLY", "`GET` only",
            "Never call an MCP or connector tool that can create, update, delete or run",
            "STATUS: blocked", "estimates the cost", "~/.cc-brain/tasks/.scratch/<repo>/<slug>/",
            "before the first data persona's brief", "counts, aggregates and internal numeric", "connection strings",
            "Protocol rule 10 is about writes", "is allowed on production too",
            "If a permission check blocks an approved read", "never retry it another way",
        ):
            self.assertIn(phrase, " ".join(text.split()), phrase)
        self.assertEqual(lines_with(text, NO_DIRECT_WRITE_PHRASE), [])

    def test_local_versus_hosted_is_defined(self):
        rule3 = self.rule(3)
        for phrase in ("A source is **local** only if it is a file on a local disk, or a server process running on this "
                       "machine", "and the persona has confirmed that", "Everything else is **hosted**",
                       "a port that forwards elsewhere", "lsof -nP -iTCP:<port> -sTCP:LISTEN", "network or cloud-synced mount",
                       "a shared source", "anything it can't confirm", "If unsure, stop with `STATUS: blocked`",
                       "confirm the resolved path is on a local disk (for example with `df` on the path)",
                       "a symlink or mount can point at a network share"):
            self.assertIn(phrase, rule3, phrase)
        self.assertIn("a shared source is hosted", self.rule(1))

    def test_hosted_reads_need_a_named_read_only_mechanism(self):
        rule2 = self.rule(2)
        for phrase in ("the brief must name the read-only mechanism: a read-only role or credential, or a connection the "
                       "user said is read-only", "Without one, stop with `STATUS: blocked`",
                       "`SET TRANSACTION READ ONLY` is an extra guard, never the mechanism",
                       "never an endpoint that starts work or cost", "even with `GET`", "sqlite3 -readonly -safe"):
            self.assertIn(phrase, rule2, phrase)

    def test_budget_is_tallied_and_enforced_mid_query(self):
        rule4 = self.rule(4)
        for phrase in ("running tally in the budget's unit", "stops when the tally reaches the approved budget",
                       "even mid-query or mid-pagination", "reports what it spent so far",
                       "If the unit can't be measured, it stops and says so",
                       "bound each statement on the server (a `LIMIT`, a statement timeout, a bytes-billed cap)",
                       "so one request can't spend more than what is left", "when that isn't possible, it stops and says so"):
            self.assertIn(phrase, rule4, phrase)

    def test_scratch_lifecycle_repo_ban_and_source_roles(self):
        rule5 = self.rule(5)
        for phrase in ("(mode 700)", "deletes it when the run ends or is aborted",
                       "When a data run is paused, it tells the user the folder still exists",
                       "never writes in any repository directory, the main clone included",
                       "by its role (for example \"staging reporting API\"), never by a customer or site name"):
            self.assertIn(phrase, rule5, phrase)

    def test_data_rules_go_to_data_personas_only(self):
        self.assertEqual(brain.DATA_PERSONAS, {"data-analyst"})
        rules = brain.SHARED_DATA.read_text(encoding="utf-8").strip()
        for name, text in rendered_agents().items():
            if name in brain.DATA_PERSONAS:
                self.assertIn(rules, text, name)
            else:
                self.assertNotIn("## Data handling", text, name)
        self.assertNotIn("sqlite3 -readonly", rendered_agents()["sdet"])

    def test_data_rules_follow_the_protocol_in_the_analyst(self):
        text = rendered_agents()["data-analyst"]
        self.assertLess(text.index("## Working protocol"), text.index("## Data handling"))

    def test_writable_set_is_one_identical_line(self):
        agents = rendered_agents()
        self.assertGreaterEqual(len(lines_with(agents["data-analyst"], "The data-engineer may write only to")), 1)
        hits = {line for text in agents.values() for line in lines_with(text, "The data-engineer may write only to")}
        self.assertEqual(hits, {WRITABLE_SET})

    def test_data_analyst_frontmatter_and_access(self):
        meta = personas_by_name()["data-analyst"].meta
        self.assertEqual(meta["model"], "sonnet")
        denied = {d.strip() for d in meta["disallowedTools"].split(",")}
        self.assertTrue({"Agent", "Edit", "NotebookEdit", "mcp__claude-code-remote", "mcp__computer-use"} <= denied, denied)
        self.assertEqual(brain.ACCESS["data-analyst"], "packet (by rule); read-only on data sources (by rule)")
        self.assertIn("data-analyst", brain.SPECIALISTS)

    def test_writable_set_is_in_data_rules_as_one_line(self):
        self.assertEqual(lines_with(brain.SHARED_DATA.read_text(encoding="utf-8"), "The data-engineer may write only to"),
                         [WRITABLE_SET])


class ProtocolRuleTests(unittest.TestCase):
    """Hard rule 10, the no-direct-write rule, reaches every specialist as one identical line."""

    def test_no_direct_write_is_one_identical_line_everywhere(self):
        agents = rendered_agents()
        for name in brain.SPECIALISTS:
            self.assertEqual(len(lines_with(agents[name], NO_DIRECT_WRITE_PHRASE)), 1, name)
        hits = {line for text in agents.values() for line in lines_with(text, NO_DIRECT_WRITE_PHRASE)}
        self.assertEqual(len(hits), 1, hits)
        line = hits.pop()
        self.assertEqual(line, f"10. {NO_DIRECT_WRITE}")
        self.assertIn("a port that forwards to another host is not", line)
        self.assertIn("if you cannot tell, stop", line)

    def test_the_rule_is_the_last_hard_rule(self):
        text = brain.SHARED_PROTOCOL.read_text(encoding="utf-8")
        rules = re.findall(r"^(\d+)\. ", text.split("### Hard rules")[1].split("### Know what you know")[0], re.M)
        self.assertEqual(rules, [str(n) for n in range(1, 11)])


class DeployDataBoundaryTests(unittest.TestCase):
    """Rule 10 stays verbatim, so the deploy personas carry the migration boundary in their own text."""

    def test_deploy_personas_never_migrate_from_their_own_shell(self):
        for name in ("release-engineer", "platform-engineer"):
            body = " ".join(personas_by_name()[name].body.split())
            for phrase in ("not direct data writes" if name == "release-engineer" else "is not a direct data write",
                           "only by triggering the repo's CI/CD or deploy system" if name == "release-engineer"
                           else "only through the repo's CI/CD or deploy system",
                           "never from your own shell against a hosted database", "report it as a blocker"):
                self.assertIn(phrase, body, f"{name}: {phrase}")
        release = " ".join(personas_by_name()["release-engineer"].body.split())
        self.assertIn("reading the deployed version afterwards", release)
        self.assertIn("stop and report it as a blocker", release)


class OrchestratorDataTests(unittest.TestCase):
    """The Orchestrator's data rules: routing, the scratch folder, and the Hosted environments section."""

    def setUp(self):
        self.body = personas_by_name()["orchestrator"].body
        self.flat = " ".join(self.body.split())

    def section(self, heading: str) -> str:
        """The text under `heading` up to the next heading, whitespace-normalised."""
        level = heading.split()[0]
        start = self.body.index(heading + "\n")
        rest = self.body[start + len(heading):]
        end = re.search(rf"^#{{1,{len(level)}}} ", rest, re.M)
        return " ".join((rest[:end.start()] if end else rest).split())

    def bullet(self, section: str, name: str) -> str:
        start = section.index(f"- **{name}.**")
        end = section.find(" - **", start + 1)
        return section[start:end if end != -1 else len(section)]

    def test_hosted_environments_rules(self):
        hosted = self.section("### Hosted environments")
        for phrase in ("bypasses the deployed application", "release engineer and the platform engineer",
                       "never includes a direct write", "CI/CD or deploy system runs them", "user's yes for that source",
                       "stated unit", "packet log", "remaining budget"):
            self.assertIn(phrase, hosted, phrase)
        production = self.bullet(hosted, "Production")
        for phrase in ("a data persona, for read-only queries of a source approved under Reading data",
                       "its read of the deployed version", "never runs migrations or data jobs from its own shell"):
            self.assertIn(phrase, production, phrase)
        writes = self.bullet(hosted, "No direct data writes")
        self.assertIn("on production, only the actions in the Production bullet", writes)
        self.assertNotIn("production stays off limits", writes)
        self.assertIn("Protocol rule 10 applies to every specialist", writes)
        self.assertIn("none writes hosted or production data directly, meaning", writes)
        self.assertIn("the release engineer and the platform engineer act there only for an action the user approved", writes)
        self.assertIn("a data persona only runs approved read-only queries", writes)
        self.assertNotIn("Only the release engineer and the platform engineer act there", writes)
        self.assertIn("approved for that environment by name", writes)
        self.assertIn("would run migrations or data jobs from the local shell against hosted data, the release engineer "
                      "reports a blocker", production)

    def test_the_orchestrator_never_quotes_the_protocol_rule(self):
        agents = rendered_agents()
        self.assertEqual(lines_with(agents["orchestrator"], NO_DIRECT_WRITE_PHRASE), [])
        self.assertEqual(sorted(n for n, text in agents.items() if NO_DIRECT_WRITE_PHRASE not in text), ["orchestrator"])

    def test_scratch_folder_is_created_and_deleted(self):
        for phrase in ("~/.cc-brain/tasks/.scratch/<repo>/<slug>/", "Before the first data persona's brief",
                       "with mode 700", "Delete it when the run ends or is aborted",
                       "When a data run is paused, tell the user the folder still exists"):
            self.assertIn(phrase, self.flat, phrase)

    def test_a_pipeline_that_changes_no_repo_files_needs_no_worktree(self):
        self.assertIn("A pipeline that changes no repo files (such as data-quality) needs no worktree", self.flat)
        self.assertIn("never let it write in the main clone", self.flat)

    def test_data_budget_tracking_and_local_definition(self):
        hosted = self.section("### Hosted environments")
        self.assertIn("A data persona that ends without a report counts as having spent its whole allocation",
                      self.bullet(hosted, "Budget tracking"))
        reading = self.bullet(hosted, "Reading data")
        for phrase in ("a forwarded port, a network or cloud-synced mount or a shared source is hosted",
                       "name the read-only mechanism in the brief",
                       "refer to a source by its role (for example \"staging reporting API\"), never by a customer or site name",
                       "keep names, email addresses, free text and raw rows out"):
            self.assertIn(phrase, reading, phrase)

    def test_data_work_routes_stored_data_claims_to_the_analyst(self):
        data_work = self.section("### Data work")
        for phrase in ("data-analyst", "sdet", "architect", "data-quality", "out loud"):
            self.assertIn(phrase, data_work, phrase)

    def test_pipeline_list_names_data_quality(self):
        self.assertIn("bug, data-quality, performance", self.flat)

    def test_hosted_data_sources_and_budgets_are_the_users_to_decide(self):
        self.assertIn("any hosted environment or hosted data source and its budget", self.flat)

    def test_team_row_and_spawn_list_name_the_analyst(self):
        meta = personas_by_name()["orchestrator"].meta
        self.assertIn("sdet, data-analyst)", meta["tools"])
        self.assertIn("| `data-analyst` | sonnet |", self.body)


class MakeTargetTests(InstallTests):
    """list, doctor, drift (check), smoke and the full uninstall, against a fake home and checkout."""

    def run_cmd(self, fn) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = fn(argparse.Namespace())
        return code, out.getvalue(), err.getvalue()

    def test_list_shows_every_persona_with_model_access_and_runtime(self):
        code, out, _ = self.run_cmd(brain.cmd_list)
        self.assertEqual(code, 0)
        for name in (brain.PRIMARY, *brain.SPECIALISTS):
            self.assertIn(name, out)
        self.assertIn("read-only (no Write/Edit tools)", out)
        self.assertIn("packet (by rule); read-only on data sources (by rule)", out)
        self.assertIn(f"main session (`{brain.LAUNCHER}`)", out)

    def test_every_persona_needs_an_access_entry(self):
        with mock.patch.dict(brain.ACCESS, clear=False):
            del brain.ACCESS["engineer"]
            self.assertTrue(any("ACCESS has no entry for ['engineer']" in e for e in brain.check(brain.load())))

    def test_drift_is_empty_after_install_and_names_each_kind_of_difference(self):
        self.install()
        self.assertEqual(brain.drift(brain.load()), [])
        (brain.BUILD_AGENTS / "engineer.md").write_text("stale")
        (self.agents / "tester.md").unlink()
        other = self.tmp / "other" / "build" / "claude-agents" / "sdet.md"
        other.parent.mkdir(parents=True)
        (self.tmp / "other" / "scripts").mkdir()
        (self.tmp / "other" / "scripts" / "brain.py").write_text(brain.HOOK_MARKER)
        other.write_text("x")
        (self.agents / "sdet.md").unlink()
        (self.agents / "sdet.md").symlink_to(other)
        problems = "\n".join(brain.drift(brain.load()))
        self.assertIn("engineer.md: older than the sources", problems)
        self.assertIn("tester.md: not installed", problems)
        self.assertIn("sdet.md: points at another checkout", problems)

    def test_check_reports_drift_without_failing(self):
        with mock.patch.object(brain, "check_docs", return_value=[]):
            code, out, _ = self.run_cmd(brain.cmd_check)
        self.assertEqual(code, 0)
        self.assertIn("drift from this checkout", out)
        self.install()
        with mock.patch.object(brain, "check_docs", return_value=[]):
            code, out, _ = self.run_cmd(brain.cmd_check)
        self.assertIn("installed copy matches this checkout", out)

    def test_doctor_fails_on_an_old_claude_and_warns_on_optional_tools(self):
        def which(tool):
            return None if tool in ("hc", "gh") else f"/usr/bin/{tool}"
        with mock.patch.object(brain.shutil, "which", side_effect=which), \
             mock.patch.object(brain, "version_of", return_value=(2, 0, 1)):
            results = {name: level for level, name, _ in brain.doctor_checks()}
            code, out, _ = self.run_cmd(brain.cmd_doctor)
        self.assertEqual(results["claude"], "FAIL")
        self.assertEqual(results["herdr (hc)"], "WARN")
        self.assertEqual(results["gh"], "WARN")
        self.assertEqual(code, 1)
        self.assertIn("claude update", out)

    def test_smoke_refuses_a_drifted_install(self):
        code, _, err = self.run_cmd(brain.cmd_smoke)
        self.assertEqual(code, 1)
        self.assertIn("run `make install` first", err)

    def test_smoke_checks_each_persona_answers_with_its_heading(self):
        self.install()
        personas = {p.name: p for p in brain.load()}

        def fake_run(command, **_):
            name = command[command.index("--agent") + 1]
            reply = "Something else" if name == "tester" else brain.heading(personas[name])
            return subprocess.CompletedProcess(command, 0, stdout=reply + "\n", stderr="")
        with mock.patch.object(brain.shutil, "which", return_value="/usr/bin/claude"), \
             mock.patch.object(brain.subprocess, "run", side_effect=fake_run):
            code, out, _ = self.run_cmd(brain.cmd_smoke)
        self.assertEqual(code, 1)
        self.assertRegex(out, r"FAIL\s+tester")
        self.assertRegex(out, r"ok\s+engineer")
        self.assertIn(f"{len(personas) - 1}/{len(personas)} personas loaded", out)

    def test_smoke_spots_an_agent_claude_code_did_not_find(self):
        p = brain.load()[0]
        missing = subprocess.CompletedProcess([], 0, stdout=f"--agent '{p.name}' not found. Available agents: x", stderr="")
        with mock.patch.object(brain.subprocess, "run", return_value=missing):
            self.assertEqual(brain.smoke_one(p, str(self.tmp))[0], False)

    def test_uninstall_removes_everything_install_wrote_but_keeps_packets(self):
        self.install()
        brain.tasks_dir().mkdir(parents=True)
        config = brain.tasks_dir().parent / "config.json"
        config.write_text(json.dumps({"tracker": {"kind": "github"}}))
        settings = brain.home() / ".claude" / "settings.json"
        settings.write_text(json.dumps({"agent": "orchestrator", "theme": "dark",
                                        "permissions": {"additionalDirectories": [str(brain.tasks_dir())]}}))
        with mock.patch.object(brain, "git_hooks_dir", return_value=(None, "test")):
            self.run_cmd(brain.cmd_uninstall)
        self.assertFalse(any(self.agents.glob("*.md")))
        self.assertFalse((brain.bin_dir() / brain.LAUNCHER).exists())
        self.assertFalse(brain.BUILD.exists())
        self.assertFalse(config.exists())
        self.assertFalse(brain.tasks_dir().parent.exists())
        self.assertEqual(json.loads(settings.read_text()), {"theme": "dark"})

    def test_uninstall_keeps_work_packets_and_other_settings(self):
        packet = brain.tasks_dir() / "repo" / "slug"
        packet.mkdir(parents=True)
        config = brain.tasks_dir().parent / "config.json"
        config.write_text(json.dumps({"tracker": {"kind": "github"}, "other": 1}))
        settings = brain.home() / ".claude" / "settings.json"
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(json.dumps({"agent": "someone-else"}))
        with mock.patch.object(brain, "git_hooks_dir", return_value=(None, "test")):
            _, out, _ = self.run_cmd(brain.cmd_uninstall)
        self.assertTrue(packet.is_dir())
        self.assertIn("kept", out)
        self.assertEqual(json.loads(config.read_text()), {"other": 1})
        self.assertEqual(json.loads(settings.read_text()), {"agent": "someone-else"})

if __name__ == "__main__":
    unittest.main()
