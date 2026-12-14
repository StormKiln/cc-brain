---
name: spike
title: Spike
when: A question to answer or an option to evaluate before committing to build, where the output is a decision, not shipped code.
steps: architect:research > engineer:prototype? > adversarial-evaluator:design > user:decide > product-manager?
---

- **architect:research** answers the question from current, primary sources
  (official docs, changelogs, benchmarks) and the codebase, and compares the
  options against criteria agreed with the user at intake.
- **engineer:prototype?** Run it when a claim can only be settled by trying
  it. The prototype lives on a throwaway branch and is never merged. It
  proves the claim and nothing more, so its brief says test-first and a
  finished design don't apply.
- **user:decide** The user makes the call from the recommendation.
- **product-manager?** Run it when the decision leads to work; it turns the
  decision into work items.

**Done when** the user has a recommendation they can act on, with its
evidence and the unknowns that remain.

## Example

Request: "We keep losing jobs when the worker restarts. Should we move from
Redis lists to a real queue, and which one?"

```xml
<brief pipeline="spike" step="architect:research">
<goal>A recommendation on whether to replace the Redis-list job queue, and with what, backed by evidence.</goal>
<context>Jobs are lost when a worker dies between popping a job and finishing it; about 40 a week, per the incident notes in the packet. The team runs on AWS, has no one to operate a broker cluster, and processes about 200 jobs a minute at peak. The criteria agreed with the user are no job loss on worker crash, operational burden, cost at peak and migration effort.</context>
<workspace repo="/Users/me/code/jobs" worktree="/Users/me/code/jobs-worktrees/spike-queue" packet="/Users/me/.cc-brain/tasks/jobs/spike-queue"/>
<inputs>worker/queue.py, worker/main.py, and the incident notes in the packet.</inputs>
<scope>In: fixing the current Redis usage (for example a reliable-queue pattern) and two or three managed or library alternatives. Out: building any of them.</scope>
<permissions>Read the worktree and the web; write design.md in the packet only.</permissions>
<done_when>design.md scores each option against the four criteria with cited sources, recommends one, names what would change the recommendation, and says whether a prototype would settle anything still open.</done_when>
<output>design.md in the packet, then your report block.</output>
</brief>
```
