---
name: release
title: Release
when: Cutting a release, publishing a package or deploying merged work, with its changelog and release notes.
steps: release-engineer:prepare > marketeer? > adversarial-evaluator:content? > user:approve-release > release-engineer:ship
---

- **release-engineer:prepare** follows the repo's own release process: the
  version, the changelog, release notes built from the work items, and the
  release PR or tag ready to go, with the build and tests run.
- **marketeer? and the content gate** run when the release has news for
  users: an announcement, polished release notes or a feature page.
- **user:approve-release** Tagging, publishing and deploying are visible and
  some can't be undone, so the user approves the version, the notes and each
  target environment by name.
- **release-engineer:ship** ships exactly what was approved, then confirms
  the deployed version matches the build and updates the work items.

**Done when** the release is published or deployed, the deployed version is
confirmed, and the work items are updated.

## Example

Request: "Cut 2.4.0 and deploy it to staging, then production."

```xml
<brief pipeline="release" step="release-engineer:prepare">
<goal>Release 2.4.0 prepared through the repo's release process and ready for the user's approval, with nothing tagged or deployed yet.</goal>
<context>2.4.0 is the user's choice of version. Work items are in Jira project WEB. Staging and production deploys go through `make deploy ENV=...` and the deployed version is shown at /version. The user will approve staging and production separately.</context>
<work_item tracker="jira" ref="WEB" site="example.atlassian.net"/>
<workspace repo="/Users/me/code/web" worktree="/Users/me/code/web-worktrees/release-2.4.0" packet="/Users/me/.cc-brain/tasks/web/release-2.4.0"/>
<inputs>RELEASING.md, CHANGELOG.md, and `git log v2.3.0..main`.</inputs>
<scope>In: the version bump, the changelog, release notes linked to WEB items, and the release PR's title and body, drafted in release.md. Out: tagging and deploying, which come after approval.</scope>
<permissions>Edit the version file and CHANGELOG.md; commit on this branch; run `make build test`; don't push or tag.</permissions>
<done_when>release.md lists every change since 2.3.0 with its WEB key, the build and test output, the exact commands that ship it, and the rollback to 2.3.0.</done_when>
<output>release.md in the packet, then your report block.</output>
</brief>
```
