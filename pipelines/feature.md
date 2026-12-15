---
name: feature
title: Feature
when: A new capability or a user-visible change in behaviour, usually from a work item.
steps: product-manager? > ux-designer? > architect > adversarial-evaluator:design > engineer + platform-engineer? > tester > code-reviewer > adversarial-evaluator:code > sdet? > tech-writer? > marketeer? > adversarial-evaluator:content? > product-manager:acceptance > release-engineer?
---

- **product-manager?** Run it when the request isn't yet a work item with
  testable acceptance criteria. If it is, the item's criteria are the run's
  definition of done.
- **ux-designer?** Run it when the change touches anything a person sees. Its
  `ux.md` is an input to the architect, so it goes first.
- **architect, then the design gate.** If the gate raises a question that
  changes scope or cost, bring it to the user before anyone builds.
- **engineer + platform-engineer?** Add the platform engineer when the change
  also touches infrastructure, CI or deploy code. The two get disjoint file
  sets and run in parallel.
- **code-reviewer, then the code gate.** The reviewer checks fit and
  maintainability first; the adversarial evaluator then attacks correctness
  and security.
- **sdet?** Run it when a gate's findings need more than a one-line fix.
  Afterwards, re-run a gate only as the Orchestrator's gate rules allow:
  after a blocking verdict or a fix that changed more than its finding,
  and only on that change.
- **tech-writer? and marketeer?** Run the tech writer when a public interface
  or documented behaviour changed, and the marketeer when users will notice
  the change. Either one brings in the content gate.
- **release-engineer?** Run it when the repo ships on merge or the user asked
  for a release; otherwise the run ends at a green, merged PR.

**Done when** the acceptance review passes, the PR's CI is green, and the
change is on the main branch.

## Example

Request: "Let people save a search on the reports dashboard and come back to
it later. It's issue #142."

The work item already has acceptance criteria, so the product manager is
skipped; the change has a UI, so the UX designer runs. The architect's brief:

```xml
<brief pipeline="feature" step="architect">
<goal>A design for saved searches on the reports dashboard that the engineer can build from without further questions.</goal>
<context>Analysts rebuild the same five or six filters every morning; issue #142 asks to save and reopen them. Saved searches are per user for now; sharing them is out of scope (the issue says so). The UX designer's ux.md in the packet already fixes the flows and copy.</context>
<work_item tracker="github" ref="acme/reports#142"/>
<workspace repo="/Users/me/code/reports" worktree="/Users/me/code/reports-worktrees/feat-142-saved-searches" packet="/Users/me/.cc-brain/tasks/reports/feat-142-saved-searches"/>
<inputs>ux.md in the packet; the filter state code in web/src/filters/ and the API in api/reports/.</inputs>
<scope>In: the data model, API endpoints, client state and migration for saved searches. Out: sharing, scheduling and notifications.</scope>
<permissions>Read anything in the worktree; write only design.md in the packet.</permissions>
<done_when>design.md covers the data model and migration, the API contract, how filter state is serialised and versioned, the error cases from the issue's acceptance criteria, and a task breakdown with file paths, and names every open question with your recommended answer.</done_when>
<output>design.md in the packet, then your report block.</output>
</brief>
```
