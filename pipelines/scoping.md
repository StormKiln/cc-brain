---
name: scoping
title: Scoping
when: An idea or a conversation that isn't yet a work item with testable acceptance criteria.
steps: product-manager > adversarial-evaluator:scope > user:approve > product-manager:file
---

- **product-manager** searches the tracker for duplicates, then drafts work
  items in the packet in the shape the tracker guide describes, sliced so
  each one fits a single pipeline run.
- **adversarial-evaluator:scope** challenges the drafts: are the acceptance
  criteria observable and testable, is anything important missing, and are
  the slices really independent?
- **user:approve** The user sees the drafts and edits, approves or drops
  each one.
- **product-manager:file** files the approved items in the user's tracker
  (GitHub, Jira or Markdown) and records their references. Each item then
  gets its own run, in dependency order.

**Done when** the approved items exist in the tracker and the packet lists
their references and order.

## Example

Request: "I want teams to be able to share a workspace. Not sure what that
means yet. Let's figure it out."

```xml
<brief pipeline="scoping" step="product-manager">
<goal>Draft work items for shared team workspaces, sliced so each can be built in one run, with every decision the conversation left open listed.</goal>
<context>Today every workspace has a single owner. The user wants a team of up to about 20 people to share one, mainly to see and edit the same documents. Billing and SSO are out of scope for this round. This repo tracks work as Markdown files in docs/issues/.</context>
<work_item tracker="markdown" ref="docs/issues/"/>
<workspace repo="/Users/me/code/notes" worktree="/Users/me/code/notes-worktrees/scope-team-workspaces" packet="/Users/me/.cc-brain/tasks/notes/scope-team-workspaces"/>
<inputs>The conversation summary in the packet README; models/workspace.py; docs/issues/ for related items.</inputs>
<scope>In: membership, roles, invitations, what happens to existing single-owner workspaces. Out: billing, SSO and real-time co-editing.</scope>
<permissions>Read the repo; write issues.md in the packet only. Don't create files in docs/issues/ yet.</permissions>
<done_when>issues.md has each item in the tracker guide's format with observable acceptance criteria, ordered with dependencies, and every open decision has your recommended answer.</done_when>
<output>issues.md in the packet, then your report block.</output>
</brief>
```
