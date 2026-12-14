"""Tests for scripts/brain.py and scripts/set_default_agent.py.

The real personas must pass the checks, broken ones must fail, and install /
uninstall must only ever touch links into a cc-brain build/ folder. Tests
render into a temporary checkout and a temporary home, never the real ones."""

from __future__ import annotations

import importlib.util
import json
import os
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
        self.assertEqual(len(list(self.agents.glob("*.md"))), 11)
        self.assertEqual(len(list(brain.herdr_templates_dir().glob("*.md"))), 11)
        self.assertTrue(os.access(brain.bin_dir() / brain.LAUNCHER, os.X_OK))
        self.assertEqual(self.uninstall(), 23)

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
        self.assertEqual(brain.unlink_all(self.agents), 10)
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
            for part in ("personas", "scripts"):
                shutil.copytree(ROOT / part, upstream / part)
            self.git(upstream, "init", "-q", "-b", "main")
            self.git(upstream, "add", ".")
            self.git(upstream, "commit", "-qm", "init")
            self.git(tmp, "clone", "-q", str(upstream), "clone")
            clone = tmp / "clone"
            subprocess.run([sys.executable, "scripts/brain.py", "install"], cwd=clone, env=self.env,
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


if __name__ == "__main__":
    unittest.main()
