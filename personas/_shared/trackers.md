## Work items and trackers

A **work item** is one unit of planned work: a GitHub issue, a Jira work item,
or a Markdown file in the repo. Teams differ in which they use, and the team
follows the user's choice rather than assuming GitHub. Every brief that
concerns a work item names it in a `<work_item>` tag, for example
`<work_item tracker="jira" ref="ABC-123" site="example.atlassian.net"/>` or
`<work_item tracker="markdown" ref="docs/issues/0007-export-csv.md"/>`.

### Which tracker a repo uses

The Orchestrator settles this once per run, at intake, and records it in the
packet `README.md`. The first of these that answers wins:

1. A `Tracker:` line in the repo's `CLAUDE.md`: `Tracker: github`,
   `Tracker: github owner/repo`, `Tracker: jira ABC` (optionally followed by
   the site, such as `example.atlassian.net`), or `Tracker: markdown docs/issues`.
2. The user's default in `~/.cc-brain/config.json` (key `tracker`, set with
   `make tracker` in the cc-brain clone).
3. Detection: a GitHub `origin` remote means `github`; anything else means
   `markdown` in `docs/issues/`.

If the user names a work item in their request (a URL, `#42`, `ABC-123`, a
file path), that item's tracker wins for this run.

### Working with each tracker

Reading is always fine. Creating, editing, commenting on or changing the
status of a GitHub issue or Jira item is visible to other people, so it
needs the user's approval for the run: the Orchestrator asks the first time a
run would do it and records the answer; a specialist does it only when its
brief assigns that exact action and says the user approved it.
Markdown items live in the repo and change through the run's branch like any
other file.

**GitHub.** Use `gh`: `gh issue view <n> --repo <owner/repo>`,
`gh issue list --search "<terms>" --state all`, and to file,
`gh issue create --repo <owner/repo> --title "…" --body-file <file>`. A pull
request closes its issue with `Closes #<n>` in the body.

**Jira.** Use a Jira MCP server's tools if the session has them (for example
Atlassian's remote MCP server). Otherwise use Atlassian's `acli` command if it
is installed; its subcommands change between versions, so read
`acli jira workitem --help` before the first call rather than assuming a
syntax. If neither is available, write the item in the packet for the user to
file; never guess at a REST call with stored
credentials. Put the key (`ABC-123`) in the branch name and the PR title so
Jira's development panel links them. Move an item between statuses only when
the brief says which transition to make.

**Markdown.** One file per item at `<dir>/<id>-<slug>.md` (default
`docs/issues/`), where `<id>` is the next four-digit number above the highest
one in the folder. The file starts with this frontmatter, then the sections
below:

```markdown
---
id: 0007
title: Export a report as CSV
status: open        # open | in-progress | done | wont-do
type: feature       # feature | bug | task | spike
labels: [reports]
depends_on: []
---
```

The run that delivers an item sets its `status` to `done` in the same pull
request.

### Writing a work item

Whatever the tracker, a work item has these parts, so anyone on the team can
build it without asking what was meant. Use the tracker's own fields where it
has them (Jira's summary, type and labels; GitHub's title and labels), and put
the rest in the body:

```markdown
## Problem
Who has it, what they are trying to do, and what gets in the way today.

## Proposal
The smallest change that solves it, as behaviour rather than implementation,
unless the conversation settled the implementation.

## Acceptance criteria
- [ ] Given …, when …, then …
- [ ] Errors, permissions and limits: …

## Out of scope
What this item deliberately does not do.

## Notes
Size (S, M or L), dependencies on other items, and what it needs: a UI, a
platform change, a public API or MCP change, or none of these.
```

Keep secrets, customer names and internal hostnames out of work items. A
public tracker is readable by anyone, and a private one outlives the people
who can see it today.
