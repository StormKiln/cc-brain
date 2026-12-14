---
name: trivial
title: Trivial fix
when: A small change with an obvious, local fix and no change in behaviour beyond the fix, such as a typo, copy text, a log message, a one-line config value or a version pin.
steps: engineer > code-reviewer
---

- **engineer** makes the change and runs the repo's checks.
- **code-reviewer** confirms the change is what was asked and nothing more.

If the fix changes behaviour beyond what was asked, or needs a new or
changed test rather than the same text edit in existing assertions, stop and
move it to the pipeline it really is, such as bug or feature.

**Done when** the review approves and the change is on the main branch.

## Example

Request: "The error says 'Recieved invalid token'. Fix the spelling."

```xml
<brief pipeline="trivial" step="engineer">
<goal>The error message reads "Received invalid token" everywhere it appears.</goal>
<context>A customer screenshot made the typo public. Tests that assert on the message text need the same fix.</context>
<workspace repo="/Users/me/code/gateway" worktree="/Users/me/code/gateway-worktrees/fix-received-typo" packet="/Users/me/.cc-brain/tasks/gateway/fix-received-typo"/>
<scope>In: every occurrence of the misspelling in code, tests and docs. Out: rewording the message.</scope>
<permissions>Edit any file containing the misspelling; leave changes uncommitted (the Orchestrator commits).</permissions>
<done_when>`git grep -i recieved` finds nothing and `make test` passes.</done_when>
<output>Your report block.</output>
</brief>
```
