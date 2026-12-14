---
name: ui
title: UI change
when: A change that is mostly about what people see or how they interact, with little or no new backend behaviour.
steps: ux-designer > adversarial-evaluator:design > engineer > tester > code-reviewer > adversarial-evaluator:code + ux-designer:review > sdet? > tech-writer? > product-manager:acceptance? > release-engineer?
---

- **ux-designer** writes `ux.md` (flows, states, copy and accessibility
  checks). The design gate challenges it before any code is written. When the
  change also needs new data or endpoints, use the feature pipeline instead.
- **ux-designer:review** runs the built UI locally against `ux.md`, in
  parallel with the code gate.
- **tech-writer?** Run it when user-facing help or screenshots in the docs go
  stale.
- **product-manager:acceptance?** Run it when the work came from a work item
  with acceptance criteria.
- **release-engineer?** Run it as in the feature pipeline.

**Done when** both the UX review and the code gate pass and the change is on
the main branch.

## Example

Request: "The projects page is a blank white box for new accounts. Give it a
proper empty state."

```xml
<brief pipeline="ui" step="ux-designer">
<goal>A UX spec for the projects page's empty state that the engineer can build exactly.</goal>
<context>New accounts land on /projects with no projects and see an empty table with no explanation, and support tickets show people think the app is broken. The design system already has an EmptyState component; prefer it over anything new.</context>
<work_item tracker="markdown" ref="docs/issues/0031-projects-empty-state.md"/>
<workspace repo="/Users/me/code/console" worktree="/Users/me/code/console-worktrees/ui-0031-empty-state" packet="/Users/me/.cc-brain/tasks/console/ui-0031-empty-state"/>
<inputs>web/src/pages/projects/ and web/src/components/EmptyState.tsx; run the app with `make dev` to see the current page.</inputs>
<scope>In: the empty state, its copy, its call to action, and the loading and error states around it. Out: the populated table.</scope>
<permissions>Read and run the app locally; write ux.md and screenshots under ux/ in the packet only.</permissions>
<done_when>ux.md specifies each state with its copy, which component it uses, keyboard and screen-reader behaviour, and the WCAG 2.2 AA checks the reviewer will run.</done_when>
<output>ux.md in the packet, then your report block.</output>
</brief>
```
