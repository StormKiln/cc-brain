# Setup: herdr, Claude Code and the Orchestrator

This gets you to: open a terminal (or a herdr tab), type `claude`, and you are
talking to the Orchestrator, which runs the other personas as herdr terminals
you can watch.

Checked against Claude Code 2.1.337 and herdr-core (`hc`) 0.1.23 on macOS,
December 2026.

## 1. Install Claude Code

You need **Claude Code 2.1.295 or later**. That release added the Program
Status Protocol (OSC 7501), which is how herdr sees whether a persona is
working, blocked or done. Older versions report nothing, so herdr never shows
their status and templates can't tell when to send the brief.

If `claude --version` prints 2.1.295 or later, skip this. If it's older, run
`claude update`. Otherwise follow <https://code.claude.com/docs/en/setup> and
sign in once with `claude`.

## 2. Install herdr

herdr is two programs: **Herdr** (the desktop app: spaces, tabs, panes) and
**herdr-core** (`hc`, the runtime that keeps every terminal and agent alive,
even when the app is closed). The app installer also installs herdr-core.

macOS (Apple silicon) or Linux:

```bash
curl -fsSL https://releases.herdr.dev/app/install.sh | sh
```

Or download <https://releases.herdr.dev/app/Herdr.dmg> and drag it to
Applications. Headless machines can install the runtime only:

```bash
curl -fsSL https://releases.herdr.dev/core/install.sh | sh
```

Check it:

```bash
hc --version
```

Later updates: the app updates itself; `hc update` updates herdr-core.

> On macOS, privacy prompts from programs inside herdr belong to **Herdr
> Core**, not Herdr.app. Grants you gave Herdr.app do not carry over.

## 3. Install the personas

```bash
git clone https://github.com/StormKiln/cc-brain.git ~/code/cc-brain
```

Check the prerequisites first. `make doctor` reports each one as `OK`,
`WARN` (optional, such as herdr) or `FAIL`, and exits non-zero if anything
must be fixed:

```bash
cd ~/code/cc-brain && make doctor
```

```bash
cd ~/code/cc-brain && make install
```

`make install` checks the personas, renders them into `build/`, and symlinks:

| Into | What | Used by |
|---|---|---|
| `~/.claude/agents/<name>.md` | 14 Claude Code agents | `claude --agent …` and the Orchestrator's `Agent` tool |
| `~/.config/herdr-core/templates/<name>.md` | 14 herdr templates | `hc run <name> "task"` |
| `~/.local/bin/cc-brain` | the launcher | you, to start the Orchestrator |

and creates `~/.cc-brain/tasks/`, where the work packets live. `~/.local/bin`
must be on your `PATH`; `make install` warns if it isn't.

It also adds two git hooks to your clone (`post-merge` and `post-rewrite`),
so every later `git pull` re-renders and relinks by itself; see
[Staying up to date](#staying-up-to-date).

It never replaces a file or hook it did not create; a clash is reported and
skipped. Check what is installed with `make status`. `make uninstall`
removes everything the installer wrote (links, launcher, hooks, `build/`, the
tracker setting, and the default agent if `make set-default-agent` set it)
and keeps your work packets.

Verify:

```bash
hc templates
```

```bash
make status
```

```bash
make check
```

`make check` ends with `installed copy matches this checkout`, or lists the
drift. To prove every persona really loads, run `make smoke`: it starts each
one with `claude -p` and checks it answers as itself. That's one small
request per persona on your account.

### Choose your tracker

Tell the team where your work items live: GitHub issues, Jira, or Markdown
files in each repo. `make install` asks the first time you run it in a
terminal, and again on later installs until it's set; it never asks from the
`git pull` hook or without a terminal. To set or change it yourself: ```bash
make tracker KIND=github          # or: KIND=jira PROJECT=ABC SITE=example.atlassian.net
                                  # or: KIND=markdown DIR=docs/issues
```

With no choice set, the team uses GitHub issues for repos with a GitHub
remote and Markdown files otherwise. A repo can override your default with a
`Tracker:` line in its `CLAUDE.md`. See [trackers.md](trackers.md).

## 4. Start as the Orchestrator

```bash
cc-brain
```

The launcher is a small POSIX `sh` script. It creates `~/.cc-brain/tasks` and
runs:

```sh
claude --agent orchestrator --permission-mode auto --add-dir="$HOME/.cc-brain/tasks" "$@"
```

so the Orchestrator starts in auto mode with access to the work packets.
Anything after `cc-brain` goes to `claude`, such as a first prompt or
`--resume`. It runs on macOS, Linux, WSL, and Git Bash on Windows; native
Windows (cmd, PowerShell) isn't supported yet.

Every session instead (adds `"agent": "orchestrator"` and the tasks folder
to `~/.claude/settings.json`, after backing it up; the permission mode stays
whatever your settings say):

```bash
make set-default-agent
```

Undo with `make unset-default-agent`, which removes both again. With the default set, `claude --agent
<other>` still picks a different persona for one session.

Know what the default changes. It applies to **every** `claude` you start:
personal projects, scripted `claude -p` runs, and the plain Claude Code that
herdr's + menu opens. In all of them the Orchestrator's prompt replaces the
default one, and the session can spawn only the thirteen specialists (no
general-purpose or Explore subagents). If you want the Orchestrator only some
of the time, skip the default and use `cc-brain` or the herdr button below.

What changes when the Orchestrator is the main agent:

- Its persona **replaces** Claude Code's default system prompt. Your
  `CLAUDE.md` files still load, and the persona defers to them.
- It can spawn only the thirteen specialists (enforced by Claude Code), and it
  has no MCP servers beyond what your settings allow every session. Add servers to the `tools:` line in `personas/orchestrator.md` if it
  needs them.
- It is meant to coordinate, not to code. For a quick, hands-on session
  without the team, unset the default (`make unset-default-agent`) or start
  `claude --agent engineer` for that one session.

## 5. Run it inside herdr

1. Open Herdr. Make a **space** for the repo you are working on (or open the
   folder; herdr names the space after the repo).
2. In a tab, run `cc-brain` (or `claude` with the default set). Add a one-click launcher too (below).
3. Ask for work: "Add X to the app".

Inside herdr, the Orchestrator sees `$HC_TERMINAL_ID` and launches personas
with `hc run --bg --name <persona> --cwd <worktree> <persona> "<brief>"`.
Each one appears under the Orchestrator's tab in the sidebar. You can:

- **peek** at a persona (click it in the sidebar, or Ctrl-/Cmd-click its
  address such as `t7` in terminal text);
- **keep** it to give it a pane of its own;
- **steer** it directly: type into its pane, or ask the Orchestrator to
  `hc send` it a correction;
- **attach** from any terminal: `hc attach architect` (Ctrl+\ detaches).

Personas report back to the Orchestrator with `hc send`; their reports show
up in its input as `<hc from="t7 architect">…</hc>`. Long reports go into the
work packet (`~/.cc-brain/tasks/<repo>/<slug>/`).

Outside herdr, the Orchestrator falls back to Claude Code subagents (the
`Agent` tool) with the same briefs and the same personas. You just don't get
the separate panes.

### Optional: an Orchestrator button in herdr's + menu

Ask the agent in herdr to add it, or create
`~/.config/herdr-app/programs.json` yourself (merge if it exists):

```json
{
  "programs": {
    "claude-orchestrator": {
      "name": "Orchestrator",
      "icon": "icons/claude.svg",
      "run": ["cc-brain"]
    }
  }
}
```

herdr applies it live; mistakes are written to `programs.error` beside it.
If herdr can't find `cc-brain`, use its full path (`~/.local/bin/cc-brain`,
expanded).

## 6. First-run checklist

- [ ] `make doctor` reports no `FAIL`.
- [ ] `make check` says `installed copy matches this checkout`.
- [ ] `make smoke` loads every persona.
- [ ] `make status` shows all 28 persona entries and the launcher as
      `installed`, pointing at your main clone, and both git hooks as `installed` (install refuses to run from a git worktree unless you set
      `BRAIN_ALLOW_WORKTREE=1`).
- [ ] `hc templates` lists the fourteen personas.
- [ ] `cc-brain` shows `@orchestrator` in its header and starts in auto mode
      (the mode shows in the footer; `Shift+Tab` cycles it).
- [ ] Trust each repo folder once in a normal `claude` session before the
      Orchestrator launches personas there. A persona started in an untrusted
      folder stops at Claude Code's trust prompt (herdr marks it `blocked`), and
      only you should answer that.
- [ ] Personas run in auto mode when auto mode is available to you, and
      prompt otherwise. The Orchestrator never approves a permission prompt
      for you.

## Staying up to date

The installed agents and templates are symlinks into your clone's `build/`
folder, which is generated and not in git. So a change to a persona reaches
you only when `build/` is rendered again. You don't have to do that by hand:

```bash
cd ~/code/cc-brain && git pull
```

The hooks `make install` added re-render and relink after the pull (a merge,
fast-forward or `git pull --rebase`). Then start a new `claude` session, or
restart running personas: a session keeps the persona it started with.

`make update` does the same in one step (`git pull --ff-only`, then
`make install`). Use it if `make status` shows the hooks as `CONFLICT (not
ours)` or `not added`. That happens when you already had your own
`post-merge` or `post-rewrite` hook, or have `core.hooksPath` set (for
example by husky); the installer leaves those alone. A pull inside a git
worktree skips the reinstall; the main clone's install is the one in use.

Checked with git 2.43 on Linux, December 2026.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `hc run architect …` says the first message was not sent, `blocked (permission)` | The persona is at a prompt, usually folder trust. The Orchestrator shows you its text and waits. Answer it yourself in the pane (peek it in herdr, or `hc attach <name>`), then tell the Orchestrator to resend the brief. |
| A persona shows no status in herdr | It is not reporting OSC 7501 status. Update Claude Code to 2.1.295 or later (`claude update`). Programs inside tmux inside a herdr pane cannot report status. |
| Orchestrator says it cannot spawn an agent type | By design it can spawn only the thirteen specialists. Add a persona to this repo and its name to the `Agent(...)` list. |
| `make install` reports `skipped (not ours)` | A file with that name already exists in `~/.claude/agents`, the templates folder or `~/.local/bin`. Rename or move yours, then install again. |
| `cc-brain: command not found` | `~/.local/bin` isn't on your `PATH`. Add `export PATH="$HOME/.local/bin:$PATH"` to your shell profile and open a new terminal. |
| Sessions start in manual mode, not auto | Auto mode isn't available to you (plan, model, or an admin's `disableAutoMode`). Claude Code falls back to prompting; see <https://code.claude.com/docs/en/permission-modes>. |
| An agent edit doesn't take effect | Run `make update` (or `make install` if you have already pulled), then start a new session. |

## Sources

- herdr: <https://herdr.dev/>, <https://herdr.dev/guide/>, the app's own guide
  (`~/.config/herdr-app/AGENTS.md`) and `hc --skill`.
- Claude Code subagents and `--agent`: <https://code.claude.com/docs/en/sub-agents>.
- Claude Code CLI: <https://code.claude.com/docs/en/cli-reference>.
- Permission modes and how subagents inherit them:
  <https://code.claude.com/docs/en/permission-modes>. Checked against Claude
  Code 2.1.346, December 2026.
