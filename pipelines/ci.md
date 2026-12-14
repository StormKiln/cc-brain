---
name: ci
title: CI, build and infrastructure
when: A change to CI workflows, build tooling, infrastructure as code, networking or deploy pipelines.
steps: architect? > adversarial-evaluator:design? > platform-engineer > code-reviewer > adversarial-evaluator:code > user:approve-apply? > platform-engineer:apply?
---

- **architect? and the design gate** run for significant changes: a new
  provider or service, a change to how environments are isolated, or anything
  that adds lock-in. A routine workflow or module change goes straight to the
  platform engineer.
- **platform-engineer** writes the change and proves it with a plan, a dry
  run or a CI run on the branch. It applies nothing.
- **user:approve-apply? and platform-engineer:apply?** run only when the
  change must be applied to a real environment. The user approves each
  environment by name, the approval goes into the packet log, and the
  platform engineer applies only what was approved, with the rollback stated
  first.

**Done when** the plan or dry run matches the intent, the gates pass, and any
approved apply is confirmed by reading back the live state.

## Example

Request: "Stop using the long-lived AWS keys in the deploy workflow. Use OIDC."

```xml
<brief pipeline="ci" step="platform-engineer">
<goal>The deploy workflow authenticates to AWS through GitHub's OIDC provider with a role scoped to this repo's main branch, and the static access keys are no longer used.</goal>
<context>The keys are stored as repository secrets and haven't been rotated in a year. The architect's design.md in the packet chose a role per environment, with a trust policy pinned to repo and branch. Removing the old secrets is the user's job after the switch is proven; don't delete them.</context>
<workspace repo="/Users/me/code/site" worktree="/Users/me/code/site-worktrees/ci-oidc-deploy" packet="/Users/me/.cc-brain/tasks/site/ci-oidc-deploy"/>
<inputs>design.md in the packet; .github/workflows/deploy.yml; infra/iam/.</inputs>
<scope>In: the IAM role and OIDC provider in infra/iam/, and the workflow's auth step. Out: anything else in the workflow, and applying the infrastructure.</scope>
<permissions>Edit infra/iam/** and .github/workflows/deploy.yml; run `make plan` locally; leave changes uncommitted; no apply.</permissions>
<done_when>`make plan` shows only the new provider and roles; the workflow has no reference to the static keys; platform.md states the apply order and the rollback.</done_when>
<output>platform.md in the packet, then your report block.</output>
</brief>
```
