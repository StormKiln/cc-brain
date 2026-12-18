# cc-brain

Personas, guidance and tooling for multi-agent work with Claude Code and herdr.

- `personas/*.md` is the source of truth. `build/` is generated: never edit it.
- Shared specialist rules live in `personas/_shared/protocol.md`; don't copy
  them into individual personas.
- Use the Makefile (`make help` lists it). Run `make quality` (everything CI
  runs) before every commit.
- `scripts/` is Python 3 standard library only.
- If you add or rename a persona, update `SPECIALISTS` and `ACCESS` in `scripts/brain.py`,
  the Orchestrator's `Agent(...)` list and roster, `personas/README.md`, and
  the tests, and add the persona to at least one pipeline (`make check` fails
  for a persona no pipeline uses), unless it is briefed only on request, in
  which case list it in `ON_DEMAND` in `scripts/brain.py`.
- `pipelines/*.md` is the source of truth for pipelines. `docs/pipelines.md`
  is generated from it: run `make docs`, never edit it by hand.
- Docs describe what was verified; say which versions they were checked
  against.

## Setting up a developer's machine

When someone asks you to set them up (install, onboard, "get this working"),
follow [docs/setup.md](docs/setup.md); it is the single source of truth, so
don't repeat or improvise its steps. In short:

1. Run `make doctor`. Claude Code must be 2.1.295 or later; if it's older,
   offer `claude update`; you can't update the session you are running in, so they
   restart `claude` afterwards.
2. `hc --version` checks for herdr. If it's missing, show the install
   command from setup.md section 2 and ask before running it: it pipes a
   remote script to `sh`. The personas work without herdr (as subagents), so
   carry on if they say no.
3. Run `make install` from the main clone, not a git worktree. If it reports
   `skipped (not ours)`, stop and show them the clash; never move, delete or
   overwrite their files to make room. If it says `~/.local/bin` is not on
   their `PATH`, show them the line to add to their shell profile; don't edit
   the profile for them.
4. Verify with `make check` (it should end `installed copy matches this
   checkout`), `make status` (all 26 persona entries, the launcher and both
   git hooks `installed`) and, if herdr is installed, `hc templates` (thirteen personas).
   If a hook shows `CONFLICT` or `not added`, tell them to use `make update`
   instead of `git pull` to get changes; don't edit their hooks or
   `core.hooksPath`. Offer `make smoke` to prove every persona loads; ask
   first, because it makes one small request per persona on their account.
5. Ask which tracker they use (GitHub issues, Jira or Markdown files) and
   run `make tracker` with their answer; `make install` asks only in a
   terminal, so it won't have asked when you ran it (setup.md section 3). If they don't
   know, skip it: detection picks GitHub or Markdown per repo.
6. Ask before `make set-default-agent`. It edits `~/.claude/settings.json`
   and makes every `claude` session they start, in any repo, the
   Orchestrator. Explain that (setup.md section 4) and offer the `cc-brain`
   launcher as the lighter option.
7. Finish with what they still do themselves: start a new session with
   `cc-brain` (it starts in auto mode), and trust each repo folder once
   (setup.md section 6). Never answer a trust or
   permission prompt for them.

To update an existing setup, `git pull` is enough (the hooks reinstall), or
run `make update`; then restart any running `claude` sessions.
