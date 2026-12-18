---
name: data-quality
title: Data quality
when: A question about what stored data holds, or a suspected data-quality problem (gaps, placeholders, units or conventions).
steps: data-analyst > user:decide
---

- **data-analyst** designs a sample and read-only queries, and reports a
  verdict on each claim (supported, not supported or can't tell) with its
  counts, frame and caveats. A hosted or production source needs the user's
  yes and a budget first (the Orchestrator's "Hosted environments" section in
  [`personas/orchestrator.md`](../personas/orchestrator.md)); a source
  confirmed local (rule 3 in
  [`personas/_shared/data.md`](../personas/_shared/data.md)) needs neither.
  The run changes no repo files, so it needs no worktree: the brief gives the
  repo, the packet and the scratch folder.
- **user:decide** The user decides what the findings mean. The output is
  findings and a decision, never a data change: a code defect becomes a
  `bug` run, and a stored-data repair becomes a `schema` run.

**Done when** each claim has a verdict with its counts, the user has decided
what happens next, and the run's scratch folder is deleted.

## Example

Request: "Issue #42 says some KPI rows were stored without a unit and need
a rerun. Check that before anyone fixes anything."

The user approved read-only GET queries of the staging reporting API for
this run, with a budget of 300 requests, and the Orchestrator logged both.

```xml
<brief pipeline="data-quality" step="data-analyst">
<goal>A verdict, with counts, on whether KPI rows written by worker versions 3.2.0 to 3.4.1 were stored without a unit, and what the sample can't rule out.</goal>
<context>Issue #42 says these rows have no unit and need a rerun; the version range came from reading the code, not the data. The user approved read-only GET queries of the staging reporting API in this run, with a budget of 300 requests, recorded in the packet log; 300 remain. A full scan is about 9,000 pages, so sample. The connection details are in the user's `reporting-api` skill, and the token is in REPORTING_API_TOKEN; the user said that token is read-only.</context>
<work_item tracker="github" ref="acme/reports#42"/>
<workspace repo="/Users/me/code/reports" packet="/Users/me/.cc-brain/tasks/reports/dq-42-missing-units"/>
<inputs>Issue #42; api/kpi/ for the row shape. Raw extracts go to /Users/me/.cc-brain/tasks/.scratch/reports/dq-42-missing-units/.</inputs>
<scope>In: rows written by worker versions 3.2.0 to 3.4.1, plus 3.1.x rows as a control. Out: why the code wrote them (sdet), and any repair.</scope>
<permissions>Read-only: GET requests to the API, and reading the repo. Write analysis-42-units.md and your queries in the packet, and raw extracts only in the scratch folder.</permissions>
<done_when>analysis-42-units.md gives the estimate before the first request, the frame and why, counts per version with zeros included, a verdict per claim, the requests spent, and what a fuller check would take.</done_when>
<output>analysis-42-units.md in the packet, then your report block with the requests spent.</output>
</brief>
```
