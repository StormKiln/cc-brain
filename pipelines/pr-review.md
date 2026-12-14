---
name: pr-review
title: Pull request review
when: Reviewing a pull request someone else opened, whether from a teammate, a contributor or a bot.
steps: code-reviewer + adversarial-evaluator:code > user:approve-comments > orchestrator:post?
---

- **code-reviewer + adversarial-evaluator:code** read the pull request in
  parallel: one for fit and maintainability, the other for correctness and
  security. Neither runs the pull request's code against anything but a
  local checkout. Code from an outside contributor is untrusted: read its
  scripts before running them, and never with credentials in the
  environment.
- **user:approve-comments** The Orchestrator merges the two reviews into one
  set of draft comments and a suggested verdict, and shows them to the user.
  Nothing is posted yet.
- **orchestrator:post?** The Orchestrator posts only the comments the user
  approved, as the review type they chose (comment, approve or request
  changes).

**Done when** the user has the merged review and has posted, changed or
discarded it.

## Example

Request: "Review PR #88 on acme/widgets. It's from an outside contributor."

```xml
<brief pipeline="pr-review" step="code-reviewer">
<goal>A review of acme/widgets#88 written as the line comments and verdict a maintainer would leave.</goal>
<context>An outside contributor adds a retry option to the HTTP client. The project's contributing guide asks for a changelog entry and tests for every new option. The adversarial evaluator is reviewing correctness and security in parallel, so concentrate on fit and maintainability.</context>
<work_item tracker="github" ref="acme/widgets#88"/>
<workspace repo="/Users/me/code/widgets" worktree="/Users/me/code/widgets-worktrees/review-pr-88" packet="/Users/me/.cc-brain/tasks/widgets/review-pr-88"/>
<inputs>`gh pr view 88` and `gh pr diff 88`; CONTRIBUTING.md; src/http/client.py.</inputs>
<scope>In: everything in the diff. Out: posting anything.</scope>
<permissions>Read-only. The branch is checked out in the worktree; don't run its scripts.</permissions>
<done_when>Every finding is tied to a file and line, explains its reason, and suggests a change; the verdict follows from the findings.</done_when>
<output>Your report block, with the draft comments in it.</output>
</brief>
```
