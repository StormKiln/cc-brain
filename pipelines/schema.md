---
name: schema
title: Schema or contract change
when: A change to a database schema, a stored data format, or a public API or wire contract that existing data or clients depend on.
steps: architect > adversarial-evaluator:design > user:approve-migration > engineer > tester > code-reviewer > adversarial-evaluator:code > tech-writer? > release-engineer?
---

- **architect** designs the change as a safe sequence: usually expand (add
  the new shape alongside the old), migrate or backfill, switch readers and
  writers, then contract (remove the old shape) in a later release. The
  design names the migration tool the repo already uses, how long a backfill
  takes on realistic data, how each step rolls back, and what old clients
  see.
- **user:approve-migration** Changes to stored data are hard to undo, so the
  user approves the migration plan before any code is written.
- **tester** includes a test that runs the migration up and, where the repo
  supports it, down, on data shaped like production's.
- **tech-writer?** Run it when a public API or file format changed.
- **release-engineer?** Run it when deploys must happen in a set order, for
  example migrate, then deploy readers, then deploy writers. It writes that
  order into `release.md`.

**Done when** the migration has run forward (and back, where supported) in a
test, the gates pass, and the deploy order is written down.

## Example

Request: "Split users.name into given_name and family_name. The mobile app
still reads name."

```xml
<brief pipeline="schema" step="architect">
<goal>A migration design that splits users.name into given_name and family_name without breaking the mobile app, which reads name and updates slowly.</goal>
<context>About 4 million users. Mobile versions from the last six months must keep working, so the API has to serve name for at least that long. Schema changes go through alembic only. Names don't split cleanly in every culture, so the design must say what happens to names it can't split.</context>
<work_item tracker="github" ref="acme/accounts#88"/>
<workspace repo="/Users/me/code/accounts" worktree="/Users/me/code/accounts-worktrees/schema-88-split-name" packet="/Users/me/.cc-brain/tasks/accounts/schema-88-split-name"/>
<inputs>models/user.py, migrations/, api/users/ serializers, and the mobile API contract in docs/api/users.md.</inputs>
<scope>In: the schema steps, the backfill, the API's compatibility behaviour and the deploy order. Out: mobile app changes.</scope>
<permissions>Read the worktree; write design.md in the packet only.</permissions>
<done_when>design.md gives each expand, migrate and contract step with its rollback, the backfill's batching and expected duration, what the API returns at each stage, and the open questions with your recommended answers.</done_when>
<output>design.md in the packet, then your report block.</output>
</brief>
```
