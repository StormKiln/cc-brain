# Trackers: GitHub, Jira or Markdown

cc-brain works from **work items**, whichever tracker your team uses. The
Product Manager drafts and files them, every brief names the item it serves,
the Release Engineer links releases to them, and the Orchestrator keeps them
in step with the run. All three personas follow the same guide,
[`personas/_shared/trackers.md`](../personas/_shared/trackers.md), which is
built into their prompts.

## Choose your tracker

`make install` asks for your default the first time you run it in a
terminal. To set or change it yourself:

```bash
make tracker KIND=github
make tracker KIND=jira PROJECT=ABC SITE=example.atlassian.net
make tracker KIND=markdown DIR=docs/issues
make tracker            # show the current default
```

This writes `~/.cc-brain/config.json`. A repo can override it with one line in
its `CLAUDE.md`, which suits teams whose repos differ:

```markdown
Tracker: jira ABC example.atlassian.net
```

The Orchestrator uses the first of these that answers: the repo's `Tracker:`
line, your default, then detection (a GitHub remote means GitHub issues,
otherwise Markdown in `docs/issues/`). If you name an item in your request,
such as a URL, `#42`, `ABC-123` or a file path, its tracker wins for that run.

## What each tracker needs

| Tracker | Needs | Notes |
|---|---|---|
| GitHub | `gh`, signed in (`gh auth status`) | Pull requests close their issue with `Closes #<n>`. |
| Jira | a Jira MCP server in your Claude Code setup, or Atlassian's `acli` CLI | Without either, the team drafts items for you to file. The key goes in branch names and PR titles so Jira links them. |
| Markdown | nothing | One file per item in `docs/issues/<id>-<slug>.md`, with frontmatter for status; changes ship in the run's PR. |

## What the team does without asking

Reading items is always fine. Writing to GitHub or Jira (creating items,
commenting, changing status) is visible to other people, so the Orchestrator
asks you the first time a run would do it and records your answer for that
run. Markdown items change on the run's branch like any other file, and you
see them in the PR.

Checked against `gh` 2.x and Claude Code 2.1.346, December 2026. The Jira
route was designed from Atlassian's documentation and has not been tested
against a live Jira site.
