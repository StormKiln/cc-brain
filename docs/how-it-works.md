# How it works

The Orchestrator's persona ([`personas/orchestrator.md`](../personas/orchestrator.md))
is the authoritative playbook. This page explains the moving parts and why
they are built this way.

## Tracks

Not every request needs eleven personas. The Orchestrator picks a track and says
which personas it skips and why.

| Track | Example | Personas |
|---|---|---|
| Scoping | a quick chat about an idea | Product Manager → Adversarial Evaluator → you approve → issues filed |
| Feature | "Add saved searches to the dashboard" | all that apply (see below) |
| Platform | "Move the build to OIDC", "Add a private link to the database" | Architect (if significant) → Platform Engineer → Adversarial Evaluator → SDET |
| Fix | a stack trace, a flaky test, a slow endpoint | SDET → gates |
| Hardening | "Is the invite flow secure?" | Adversarial Evaluator (security focus) → SDET |
| Docs | "Document the export API" | Tech Writer → Adversarial Evaluator |
| Release comms | "Release notes for 4.2" | Marketeer (+ Tech Writer) → Adversarial Evaluator |
| Question | "Should we use X or Y?" | Orchestrator, or one Architect brief |

Work starts from GitHub issues. Hand the Orchestrator an issue and its
acceptance criteria become the run's definition of done; hand it a chat or an
idea and it runs Scoping first, shows you the draft issues, and files them
once you approve. Each issue then gets its own run, branch and PR
(`Closes #<n>`), and the Product Manager checks the result against the
issue's acceptance criteria before the PR.

Some personas apply only to some changes:

- **UX Designer**: changes to a user interface (a web, mobile or
  desktop frontend). Skipped for packages with no UI, such as libraries and
  services that ship only an API and an MCP server. There the Architect and Tech Writer treat the API
  and the MCP tools as the product, with guidance for both in their personas.
- **Platform Engineer**: any change to infrastructure, networking, CI, build
  or deploy, in any track. It proves changes with plans and dry runs; a real
  apply or deploy needs your yes for that environment.

## Gates

Creators make things; the Adversarial Evaluator judges them. It never fixes
what it finds, so its judgement stays independent.

- **Scope gate**: the Product Manager's draft issues, before you see them.
- **Design gate**: the Architect's `design.md` (and the UX Designer's
  `ux.md`), before any code.
- **Code gate**, security included: after the Tester.
- **UX review**: the UX Designer runs a changed UI locally and checks it
  against `ux.md`, in parallel with the code gate.
- **Content gate**: docs and marketing.
- **Acceptance**: the Product Manager checks the issue's acceptance criteria.

Verdicts are `PASS`, `PASS WITH NITS` or `FAIL`. Any standing `critical` or
`high` finding fails the gate. The Orchestrator triages each finding (accept,
reject with a written reason, or ask you), sends accepted ones to the SDET,
and re-runs only the gates whose findings changed. Three failed rounds on one
gate, and it stops and brings you the details.

## The work packet

Every run gets a folder outside the repo, `~/.cc-brain/tasks/<repo>/<slug>/`:

```text
~/.cc-brain/tasks/<repo>/<slug>/
├── README.md            request, issue, track, plan, decisions, run log
├── issues.md            Product Manager (Scoping)
├── design.md            Architect
├── ux.md, ux-review.md  UX Designer, plus ux/ screenshots
├── implementation.md    Engineer
├── platform.md          Platform Engineer
├── test-report.md       Tester
├── sdet-<issue>.md      SDET, one per issue
├── docs-report.md       Tech Writer
├── acceptance.md        Product Manager, at close
├── gates/               Adversarial Evaluator verdicts, filed by the Orchestrator
└── marketing/           Marketeer drafts + marketing-report.md
```

Personas hand work to each other through these files, not through chat, so
each step is reviewable and a persona can be restarted without losing context.
Keeping it outside the repo means nothing in it is committed by accident and
it outlives the worktree. Before the pull request, the Orchestrator decides
with you what belongs in the repo (usually the design) and copies only that
in. The `cc-brain` launcher (and `make set-default-agent`) add the folder to
the session's allowed directories, so writing there doesn't prompt.

## Permissions: three layers

1. **Your Claude Code settings and permission mode.** The outer bound for
   every persona. Nothing below can widen it, and no persona answers a
   permission prompt for you. `cc-brain` starts the Orchestrator in **auto
   mode**: instead of prompting, Claude Code's classifier reviews each action
   against your rules and blocks risky ones. Subagents inherit the
   Orchestrator's mode, and herdr-launched personas start in auto mode too.
   Where auto mode isn't available (your plan, an admin setting, or the
   model), Claude Code falls back to prompting. The Orchestrator can start a
   herdr persona in plan mode to narrow it (a subagent always runs in the
   Orchestrator's mode); nothing runs in `bypassPermissions`.
2. **The persona's tools**, enforced by Claude Code:
   - only the Orchestrator has the `Agent` tool, and it can spawn only the
     ten specialists;
   - no specialist can use the `claude-code-remote` (cloud sessions,
     scheduled tasks) or `computer-use` MCP servers;
   - the Adversarial Evaluator has no `Write`, `Edit` or `NotebookEdit`.
3. **The brief**, enforced by instruction: which paths a persona may change,
   read-only or not, commit or not. The Orchestrator gives write access to as
   few personas as possible, never lets two writers share files at once, and
   keeps commits, pushes and PRs to itself.

Layer 3 is policy, not a sandbox. A persona with Bash can write anywhere its
permission mode allows, and could in principle run `claude` or `hc run`
itself. The rules against that are in every persona, and the gates and
the Orchestrator's own diff review are what catch a persona that strays. For a
hard boundary, run sessions in Claude Code's sandbox or a stricter permission
mode.

**Prompts are always yours.** When a persona stops at a trust or permission
prompt, the Orchestrator shows you the prompt's text and waits. It never types
into a blocked persona to get past it.

## herdr or subagents?

| | herdr (`hc run`) | Claude Code subagents (`Agent` tool) |
|---|---|---|
| When | the Orchestrator runs inside herdr (`$HC_TERMINAL_ID` set) | anywhere else |
| Each persona is | a full interactive `claude --agent <name>` session in its own terminal | a subagent inside the Orchestrator's session |
| You can | watch, peek, attach, type into it, give it a pane | see its result when it finishes |
| Follow-ups | `hc send` into the same session (keeps context) | `SendMessage` to the same subagent |
| Survives closing the app | yes, while the Orchestrator's own session runs (personas end with their parent) | no |
| Cost | one full session per persona | lighter |

Both use the same persona files and the same briefs, so the team behaves the
same either way.

## Why one source file per persona

Each persona is written once, in `personas/`. The build adds the shared
protocol to every specialist and generates the herdr template that launches
it. Nothing is copied by hand, so a change to a persona or to the protocol
reaches both Claude Code and herdr with one `make install`.

## Known limits

- **Main-session effort.** herdr launches pass `--effort` explicitly. When the
  Orchestrator is the main session via the `agent` setting, Claude Code may use
  your session effort rather than the persona's `effort: high`; check the
  status line and use `/effort` if needed.
- **Plugin packaging.** Claude Code ignores `permissionMode`, `hooks` and
  `mcpServers` for plugin agents, so the personas install as user agents, not
  as a plugin. Revisit if that changes.
- **Agent teams.** Claude Code's experimental agent teams
  (`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS`) overlap with herdr. This repo uses
  herdr for visibility and persistence; teams are not enabled.
