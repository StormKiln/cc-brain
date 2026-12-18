# How it works

The Orchestrator's persona ([`personas/orchestrator.md`](../personas/orchestrator.md))
is the authoritative playbook. This page explains the moving parts and why
they are built this way.

## Pipelines

Every kind of request has a semi-fixed pipeline: an ordered list of steps,
some optional, defined in [`pipelines/`](../pipelines/) and listed in full,
with an example brief each, in [pipelines.md](pipelines.md). The
Orchestrator picks the pipeline at intake, tells you which optional steps it
will run or skip and why, and runs the required steps in order. It can change
a pipeline for one run, but only by telling you and logging the reason.

| Pipeline | For |
|---|---|
| `scoping` | an idea that isn't yet a work item |
| `feature` | a new capability or user-visible change |
| `ui` | a change mostly about what people see |
| `bug` | behaviour that's wrong |
| `data-quality` | a question about what stored data holds, or a suspected data-quality problem |
| `performance` | something measurably too slow or costly |
| `security-review` | "is X secure?", as a review on its own |
| `schema` | a database, data format or public contract change |
| `ci` | CI, build, infrastructure and deploy pipelines |
| `docs` | documentation-only work |
| `pr-review` | reviewing someone else's pull request |
| `spike` | a question to answer before building |
| `trivial` | a typo, copy or one-line config change |
| `release` | cutting and shipping a release |

Work starts from a **work item** in whichever tracker your team uses: GitHub
issues, Jira, or Markdown files in the repo (see [trackers.md](trackers.md)).
Hand the Orchestrator a work item and its acceptance criteria become the
run's definition of done; hand it an idea and it runs `scoping` first, shows
you the drafts, and files them once you approve. Each item then gets its own
run, branch and PR, and the Product Manager checks the result against the
item's acceptance criteria before it ships.

## Gates

Creators make things; the Code Reviewer and the Adversarial Evaluator judge
them. Neither can edit files, so their judgement stays independent.

- **Scope gate**: the Product Manager's draft work items, before you see them.
- **Design gate**: the Architect's `design.md` (and the UX Designer's
  `ux.md`), before any code.
- **Code review**: the Code Reviewer checks fit, readability and diff
  hygiene, after the Tester.
- **Code gate**, security included: the Adversarial Evaluator, after the
  code review.
- **UX review**: the UX Designer runs a changed UI locally and checks it
  against `ux.md`, in parallel with the code gate.
- **Content gate**: docs, in the docs pipeline.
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
├── README.md            request, pipeline, tracker and work item, plan, decisions, run log
├── issues.md            Product Manager (scoping drafts)
├── design.md            Architect
├── ux.md, ux-review.md  UX Designer, plus ux/ screenshots
├── implementation.md    Engineer
├── platform.md          Platform Engineer
├── test-report.md       Tester
├── analysis-<topic>.md  Data Analyst (data runs)
├── sdet-<issue>.md      SDET, one per defect
├── perf-baseline.md     SDET (performance runs)
├── release.md           Release Engineer
├── docs-report.md       Tech Writer
├── acceptance.md        Product Manager, at close
├── gates/               reviewers' verdicts, <step>-<round>.md, filed by the Orchestrator
└── marketing/           Marketeer drafts + marketing-report.md (on request)
```

Personas hand work to each other through these files, not through chat, so
each step is reviewable and a persona can be restarted without losing context.
Keeping it outside the repo means nothing in it is committed by accident and
it outlives the worktree. Before the pull request, the Orchestrator decides
with you what belongs in the repo (usually the design) and copies only that
in. The `cc-brain` launcher (and `make set-default-agent`) add the folder to
the session's allowed directories, so writing there doesn't prompt.

A data run's raw extracts don't go in the packet. They go to a scratch folder,
`~/.cc-brain/tasks/.scratch/<repo>/<slug>/`, which sits outside the packet and
has mode 700. The Orchestrator deletes it when the run ends or is aborted.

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
     thirteen specialists;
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
