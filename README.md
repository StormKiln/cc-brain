# cc-brain

Guidance, personas and tooling for running multi-agent software development with
[Claude Code](https://code.claude.com) and
[herdr](https://herdr.dev).

You start `claude`, and it is the **Orchestrator**. Say "Add X to the app" and
the Orchestrator runs a team: the Product Manager turns the idea into scoped
GitHub issues, the Architect designs it (with the UX Designer for anything
users see), the Engineer builds it (with the Platform Engineer for
infrastructure, CI and deploys), the Tester hardens the tests, the
Adversarial Evaluator tries to break it (security included), the SDET fixes
what it finds, and the Tech Writer and Marketeer document and announce it.
Under herdr, each persona runs in its own terminal you can watch, peek at and
steer.

```mermaid
flowchart LR
    U([You]) --> O[Orchestrator]
    O --> P[Product Manager<br/>issues] --> A[Architect] & X[UX Designer<br/>UI only] --> G1{{Design gate<br/>Adversarial Evaluator}}
    G1 --> E[Engineer] & PE[Platform Engineer<br/>infra, CI, deploy] --> T[Tester]
    T --> G2{{Code + security gate<br/>Adversarial Evaluator}}
    G2 -- findings --> S[SDET] -- re-gate --> G2
    T --> W[Tech Writer] & M[Marketeer] --> G4{{Content gate}}
    T --> G5{{UX review<br/>UI only}}
    G2 & G4 & G5 -- pass --> P2[Product Manager<br/>acceptance] --> O
    O --> PR([PR · CI green · landed on main])
```

## What's here

| Path | What |
|---|---|
| [`personas/`](personas/) | The eleven personas, one Markdown file each, plus the shared working protocol. **The single source of truth.** |
| [`docs/setup.md`](docs/setup.md) | Install herdr and Claude Code, install the personas, make the Orchestrator your default. |
| [`docs/how-it-works.md`](docs/how-it-works.md) | Tracks, gates, work packets, permissions, and how herdr and subagents fit together. |
| `scripts/brain.py` | Checks the personas and renders them into Claude Code agents and herdr templates. |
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

Or let Claude do it: after cloning, run `claude` in the clone and say "set me
up". The repo's [`CLAUDE.md`](CLAUDE.md) has it check your Claude Code version,
run the installer, verify the result and ask before anything that changes
settings beyond this repo's links.

## Running alongside another persona set

cc-brain installs agents with plain names (`orchestrator`, `engineer`, ...)
into `~/.claude/agents/`. If another tool already put a file or link with one
of those names there, `make install` leaves it alone and reports it as
`skipped (not ours)`. Remove or rename the other set yourself if you want
cc-brain's.

## Changing a persona

Edit `personas/<name>.md`, then `make install` (it re-renders; the installed
files are symlinks, so nothing else to copy). `make check` and `make test` run
in CI on every pull request.

Everyone else gets your change with a plain `git pull`: the hooks `make
install` adds re-render and relink after every pull. `make update` pulls and
reinstalls in one step if the hooks couldn't be added. Restart any running
`claude` sessions to pick it up.

## License

[MIT](LICENSE)
