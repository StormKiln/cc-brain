---
name: security-review
title: Security review
when: The question is whether something is secure, as a review on its own rather than part of a change, for example before a launch or after an incident elsewhere.
steps: adversarial-evaluator:security > user:triage > sdet? > adversarial-evaluator:recheck?
---

- **adversarial-evaluator:security** attacks the named area like an
  adversary would: it traces hostile input end to end and names a concrete
  exploit path for each finding. It works against the worktree and local
  builds only. A hosted environment needs the user's explicit yes for that
  environment and that kind of testing, recorded in the packet log, and
  production or a customer's environment is never a target.
- **user:triage** The Orchestrator presents the findings with a recommended
  action for each (fix, accept the risk, or defer), and the user decides.
- **sdet? and recheck?** These run only for findings the user chose to fix.
  The recheck confirms each fix closes its exploit path.

**Done when** every finding has the user's decision recorded and every fix
has passed the recheck.

## Example

Request: "Before we open sign-ups, is the team invite flow safe?"

```xml
<brief pipeline="security-review" step="adversarial-evaluator:security">
<goal>A security verdict on the team invite flow, with every exploitable weakness shown as a concrete path from attacker input to impact.</goal>
<context>Public sign-ups open next month, so anyone will be able to create an account and send invites. Invites are links with a token, emailed by api/invites/; accepting one adds the user to a team with the invited role. This is a review only; nothing is being changed yet.</context>
<workspace repo="/Users/me/code/teams" worktree="/Users/me/code/teams-worktrees/sec-invites" packet="/Users/me/.cc-brain/tasks/teams/sec-invites"/>
<inputs>api/invites/, api/auth/, web/src/pages/invite/, and the invite tests.</inputs>
<scope>In: token generation, expiry and reuse; role assignment; acceptance by the wrong account; enumeration; rate limits; email content injection. Out: the rest of auth, unless an invite path leads there.</scope>
<permissions>Read-only; run the app and tests locally. No hosted environment.</permissions>
<done_when>Every finding names the exploit path, its evidence and a recommended fix, with a confidence, and the verdict says what is safe as well as what isn't.</done_when>
<output>Your report block, with all findings in it.</output>
</brief>
```
