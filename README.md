# cc-brain

Guidance, personas and tooling for running multi-agent software development with
[Claude Code](https://code.claude.com) and
[herdr](https://herdr.dev).

Start `cc-brain` and you are talking to the **Orchestrator**. Say "Add X to
the app" and it picks the pipeline for that kind of work and runs a team
through it. For a feature, the Product Manager turns the idea into a work
item in your tracker (GitHub issues, Jira or Markdown files), the UX
Designer and Architect design it, the Adversarial Evaluator challenges the
design, the Engineer builds it (with the Platform Engineer for
infrastructure), the Tester hardens the tests, the Code Reviewer and the
Adversarial Evaluator review it, the SDET fixes what they find, and the
Release Engineer ships it. Docs changes have their own pipeline, where the
Tech Writer works; the Marketeer is available when you ask. Bugs, data-quality
checks, performance work, schema changes, CI, PR reviews, spikes, trivial fixes and releases each
have their own, shorter pipeline.
Under herdr, each persona runs in its own terminal you can watch, peek at and
steer.

```mermaid
flowchart LR
    U([You]) --> O[Orchestrator]
    O --> P[Product Manager<br/>work item] --> X[UX Designer<br/>UI only] --> A[Architect] --> G1{{Design gate<br/>Adversarial Evaluator}}
    G1 --> E[Engineer<br/>+ Platform Engineer] --> T[Tester] --> CR{{Code review<br/>Code Reviewer}} --> G2{{Code + security gate<br/>Adversarial Evaluator}}
    G2 -- findings --> S[SDET] -- re-gate --> G2
    G2 --> P2[Product Manager<br/>acceptance] --> R[Release Engineer] --> O
```

That's the feature pipeline; optional steps are skipped when they don't
apply. Every pipeline, with an example, is in
[docs/pipelines.md](docs/pipelines.md).

## What's here

| Path | What |
|---|---|
| [`personas/`](personas/) | The fourteen personas, one Markdown file each, plus the shared working protocol. **The single source of truth.** |
| [`docs/setup.md`](docs/setup.md) | Install herdr and Claude Code, install the personas, make the Orchestrator your default. |
| [`pipelines/`](pipelines/) | One file per kind of request: its steps, when the optional ones run, and an example brief. |
| [`docs/how-it-works.md`](docs/how-it-works.md) | Pipelines, gates, work packets, permissions, and how herdr and subagents fit together. |
| [`docs/pipelines.md`](docs/pipelines.md) | Every pipeline in full, generated from `pipelines/`. |
| [`docs/trackers.md`](docs/trackers.md) | Using GitHub issues, Jira or Markdown files as your tracker. |
| [`docs/prompting.md`](docs/prompting.md) | The house style for persona prompts and briefs, from Anthropic's current guidance. |
| `scripts/brain.py` | Checks the personas and pipelines, and renders them into Claude Code agents, herdr templates and docs. |
| `Makefile` | `make help` lists every target. |

## Quick start

```bash
git clone https://github.com/StormKiln/cc-brain.git ~/code/cc-brain
```

```bash
cd ~/code/cc-brain && make install
```

```bash
cc-brain
```

`cc-brain` is a small launcher `make install` puts in `~/.local/bin`: it
starts `claude --agent orchestrator` in auto mode with the work-packet folder
`~/.cc-brain/tasks` attached. To start every session as the Orchestrator, and for the herdr setup, see
[docs/setup.md](docs/setup.md).

### Your tracker

The team works from **work items** in whichever tracker you use: GitHub
issues, Jira, or Markdown files in each repo. The Product Manager files them
there, every run links its branch and PR to one, and the Release Engineer
builds release notes from them. The first time you run `make install` in a
terminal, it asks which one you use; press Enter to skip, and the team uses
GitHub issues for repos on GitHub and Markdown files (`docs/issues/`)
elsewhere. Change it any time:

```bash
make tracker KIND=github
make tracker KIND=jira PROJECT=ABC SITE=example.atlassian.net
make tracker KIND=markdown DIR=docs/issues
make tracker            # show the current setting
```

A repo can override your default with a line in its `CLAUDE.md`, such as
`Tracker: jira ABC example.atlassian.net`. Writing to GitHub or Jira is
visible to others, so the Orchestrator asks before the first change in each
run. Details, including what Jira needs, are in
[docs/trackers.md](docs/trackers.md).

### Let Claude set you up

Or let Claude do it: after cloning, run `claude` in the clone and say "set me
up". The repo's [`CLAUDE.md`](CLAUDE.md) has it check your Claude Code version,
run the installer, verify the result and ask before anything that changes
settings beyond this repo's links.

## Make targets

`make help` lists them all. The ones you'll use most:

| Target | What it does |
|---|---|
| `make doctor` | Checks the prerequisites: Python, git, make, Claude Code (2.1.295 or later), herdr, `gh` or `acli` for your tracker, and `~/.local/bin` on your `PATH`. Run it first. |
| `make install` | Renders the personas and links them, the launcher and the pull hooks into place. |
| `make list` | A table of every persona: model, effort, what it may change, and where it runs. |
| `make status` | Which personas, launcher and hooks are installed, and from which checkout. |
| `make check` | Validates the personas and pipelines, then shows any drift between this checkout and what's installed (a stale `build/`, a missing link, a link into another checkout). Drift is reported, not an error. |
| `make smoke` | Loads every installed persona for real with `claude -p` and checks each one answers as itself. It makes one small request per persona on your account, so run it after an install, not on every change. |
| `make quality` | Everything CI runs: `check`, `render` and `test`. |
| `make uninstall` | Removes everything the installer wrote: the agent, template and launcher links, the pull hooks, `build/`, your tracker setting, an empty packet folder, and the default-agent setting if `make set-default-agent` added it. Work packets are kept. |
| `make tracker` | Shows or sets your tracker (see above). |

## Running alongside another persona set

cc-brain installs agents with plain names (`orchestrator`, `engineer`, ...)
into `~/.claude/agents/`. If another tool already put a file or link with one
of those names there, `make install` leaves it alone and reports it as
`skipped (not ours)`. Remove or rename the other set yourself if you want
cc-brain's.

## Changing a persona

Edit `personas/<name>.md`, then `make install` (it re-renders; the installed
files are symlinks, so nothing else to copy). `make quality` runs what CI runs
on every pull request; `make smoke` checks the installed personas load.

Everyone else gets your change with a plain `git pull`: the hooks `make
install` adds re-render and relink after every pull. `make update` pulls and
reinstalls in one step if the hooks couldn't be added. Restart any running
`claude` sessions to pick it up.

## License

[MIT](LICENSE)
