---
name: bug
title: Bug
when: Behaviour that contradicts a spec, a test or reasonable expectation, from a report, a stack trace or a failing or flaky test.
steps: data-analyst:check? > sdet > tester > code-reviewer > adversarial-evaluator:code > release-engineer?
---

- **data-analyst:check?** Run it first when the report rests on a claim
  about stored data: how many rows, which versions wrote them, or whether a
  value occurs at all. sdet then starts from the analyst's counts, not the
  claim. If such a claim comes up after sdet's root cause, borrow
  `data-analyst:check` out loud before work builds on it.
- **sdet** reproduces the bug as a failing test before changing any code,
  finds the root cause, compares at least two remedies, and implements the one
  that removes the whole class of bug, not just this instance.
- **tester** judges the regression test and the tests around it: would it
  have caught the bug, and does it test behaviour rather than the fix?
- **release-engineer?** Run it when the fix should ship now, for example a
  production bug or a release branch backport.

If the root cause turns out to be a design flaw that needs new behaviour,
stop and bring it to the user; it may become a feature run.

**Done when** the regression test fails without the fix and passes with it,
both gates pass, and the change is on the main branch.

## Example

Request: "CSV export drops any row whose name has a comma in it. ABC-212."

```xml
<brief pipeline="bug" step="sdet">
<goal>CSV exports include every row, whatever characters its fields contain, with a regression test that proves it.</goal>
<context>Customers reconciling invoices found missing rows; ABC-212 has a sample file. The export is generated in api/exports/csv.py. Fixing the immediate case is not enough if other characters (quotes, newlines) break it the same way.</context>
<work_item tracker="jira" ref="ABC-212" site="example.atlassian.net"/>
<workspace repo="/Users/me/code/billing" worktree="/Users/me/code/billing-worktrees/fix-ABC-212-csv-commas" packet="/Users/me/.cc-brain/tasks/billing/fix-ABC-212-csv-commas"/>
<inputs>The sample file attached to ABC-212; api/exports/ and tests/exports/.</inputs>
<scope>In: CSV generation and its tests. Out: other export formats, unless the same root cause affects them; then report it.</scope>
<permissions>Edit api/exports/** and tests/exports/**; leave changes uncommitted (the Orchestrator commits).</permissions>
<done_when>A test reproduces the dropped row before the fix; the fix handles commas, quotes and newlines; `make test` passes; sdet-ABC-212.md compares the remedies you considered.</done_when>
<output>sdet-ABC-212.md in the packet, then your report block.</output>
</brief>
```
