---
name: performance
title: Performance
when: Something is measurably too slow or uses too much memory, CPU or money, and the goal is a measured improvement.
steps: sdet:measure > architect? > adversarial-evaluator:design? > sdet:fix > tester:benchmark > code-reviewer > adversarial-evaluator:code > release-engineer?
---

- **sdet:measure** sets a reproducible baseline (the command, the data set
  and the numbers), profiles it, finds where the time or memory goes, and
  proposes remedies, each with its expected gain and cost.
- **architect? and the design gate** run only when the chosen remedy changes
  a design: a data model, a cache layer, a new dependency, or an async
  boundary. A local fix goes straight to `sdet:fix`.
- **tester:benchmark** makes the baseline a repeatable benchmark or
  performance test, at the level the repo keeps such tests, so the gain can't
  quietly regress.

**Done when** the same measurement shows the target met (or the user accepts
the gain reached), the gates pass, and the change is on the main branch.

## Example

Request: "GET /orders has a p95 of 2.3 seconds for big accounts. Get it under
500 ms."

```xml
<brief pipeline="performance" step="sdet:measure">
<goal>A measured explanation of why GET /orders is slow for large accounts, and remedies ranked by expected gain and cost.</goal>
<context>The target is p95 under 500 ms for accounts with 50,000 orders, as the operations dashboard measures it. The staging database is off limits; use the seed script, which can generate a large account locally.</context>
<workspace repo="/Users/me/code/shop" worktree="/Users/me/code/shop-worktrees/perf-orders-p95" packet="/Users/me/.cc-brain/tasks/shop/perf-orders-p95"/>
<inputs>api/orders/, db/queries/orders.sql, and scripts/seed.py --orders 50000.</inputs>
<scope>In: measuring and profiling the endpoint locally, and proposing remedies. Out: implementing any of them; that is the next step, after a remedy is chosen.</scope>
<permissions>Read and run code locally; write measurement scripts and results in the packet only.</permissions>
<done_when>perf-baseline.md has the exact commands and numbers, the profile showing where time goes, and at least two remedies with expected gain, cost and risk.</done_when>
<output>perf-baseline.md in the packet, then your report block.</output>
</brief>
```
