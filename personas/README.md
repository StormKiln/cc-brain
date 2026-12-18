# Personas

Each file here is one persona: YAML frontmatter (Claude Code agent fields) and
a Markdown body (its system prompt). `scripts/brain.py` turns each one into:

- a **Claude Code agent** (`~/.claude/agents/<name>.md`): the persona body,
  plus [`_shared/protocol.md`](_shared/protocol.md) for every specialist, and
  [`_shared/data.md`](_shared/data.md) for the data personas only;
- a **herdr template** (`~/.config/herdr-core/templates/<name>.md`) that
  launches `claude --agent <name>` so the Orchestrator can start the persona
  in its own herdr terminal.

## The roster

| Persona | File | Model | Can change files? | Role |
|---|---|---|---|---|
| Orchestrator | [orchestrator.md](orchestrator.md) | sonnet | packet and git only (by rule) | Plans the run, briefs and gates the others, owns commits and PRs. The main-session agent. |
| Product Manager | [product-manager.md](product-manager.md) | sonnet | packet only (by rule); files work items only when briefed | Turns a quick chat into scoped work items (GitHub, Jira or Markdown) with acceptance criteria; checks finished work against them. |
| Architect | [architect.md](architect.md) | sonnet | packet only (by rule) | Researches and designs, including API and MCP surfaces; names knowns and unknowns; insists on DRY and proven tech. |
| UX Designer | [ux-designer.md](ux-designer.md) | sonnet | packet only (by rule) | UX spec before a UI build and UX review after it: flows, states, accessibility, consistency. Skipped for packages with no UI. |
| Engineer | [engineer.md](engineer.md) | sonnet | yes, briefed paths | Implements the design, test-first. |
| Platform Engineer | [platform-engineer.md](platform-engineer.md) | sonnet | infra, CI and deploy code, briefed paths; applies nothing unless briefed | Infrastructure as code, networking, CI and deploy pipelines; keeps infrastructure portable toward cloud-agnostic. |
| Tester | [tester.md](tester.md) | sonnet | tests only (by rule) | Judges and improves tests; stable, high-value, library-backed. |
| Code Reviewer | [code-reviewer.md](code-reviewer.md) | sonnet | **no** (no Write/Edit tools) | Reviews fit with the codebase, readability, simplicity and diff hygiene; reviews other people's PRs: APPROVE / APPROVE WITH NITS / REQUEST CHANGES. |
| Tech Writer | [tech-writer.md](tech-writer.md) | sonnet | docs only (by rule) | Documents public interfaces (APIs, MCP servers) and UIs; accurate, clear, beautiful. |
| Marketeer | [marketeer.md](marketeer.md) | sonnet | packet drafts only (by rule) | Release notes, one-sheets, slicks, statements; accurate and engaging. |
| Adversarial Evaluator | [adversarial-evaluator.md](adversarial-evaluator.md) | sonnet | **no** (no Write/Edit tools) | Gates designs, code, content, scope and security, as the pipelines name: PASS / PASS WITH NITS / FAIL. |
| Release Engineer | [release-engineer.md](release-engineer.md) | sonnet | version and changelog files, briefed paths; ships only when briefed | Version, changelog, release notes, tag or release PR, deploy through the repo's own process; confirms the deployed version. |
| SDET | [sdet.md](sdet.md) | sonnet | yes, briefed paths | Root-causes issues; compares 2+ remedies; fixes holistically. |
| Data Analyst | [data-analyst.md](data-analyst.md) | sonnet | packet only (by rule); read-only on data sources (by rule) | Answers questions from stored data with read-only samples and queries; checks claims about stored data. |

"By tool" limits are enforced by Claude Code. "By rule" limits are in the
persona's instructions and the Orchestrator's brief; Bash can still write
files, so treat those as policy, not a sandbox.

## Rules the check enforces (`make check`)

- Exactly these fourteen personas; `name` matches the file name, and each
  has an `ACCESS` entry in `scripts/brain.py` for `make list`.
- `model` and `effort` use values Claude Code accepts.
- The Orchestrator's `tools` contains exactly one `Agent(...)` entry listing
  exactly the thirteen specialists, so it cannot spawn anything else, and its
  team table has a row for each of them.
- Every specialist lists `Agent` in `disallowedTools`: only the Orchestrator
  starts agents.
- The Adversarial Evaluator and the Code Reviewer cannot use `Write`, `Edit`
  or `NotebookEdit`.
- Every pipeline in `../pipelines/` uses only real personas (or `user` and
  `orchestrator` steps), and every specialist appears in at least one
  pipeline.
- `../docs/pipelines.md` matches a fresh render (`make docs`).
- No specialist can use the `claude-code-remote` or `computer-use` MCP
  servers.
- Frontmatter keys are ones Claude Code documents; duplicates are errors.

## Writing or changing a persona

- Keep the frontmatter on single lines (`key: value`); the renderer is
  deliberately simple.
- Put rules every specialist shares in `_shared/protocol.md`, not in each file.
  The tracker guide, `_shared/trackers.md`, is added to the Orchestrator, the
  Product Manager and the Release Engineer, the personas that write to a
  tracker. The data rules, `_shared/data.md`, are added only to the data
  personas (today the Data Analyst), the ones that read data sources.
- Write for current Claude models: see [docs/prompting.md](../docs/prompting.md).
- The `description` is what Claude reads when deciding whether to delegate.
  Lead with what the persona does, then when to use it.
- The Orchestrator's body **replaces** Claude Code's default system prompt when
  it runs as the main session. Keep it self-sufficient.
- After editing, run `make install` and try it: `claude --agent <name>`.
