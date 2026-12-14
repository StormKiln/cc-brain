---
name: docs
title: Documentation
when: A documentation-only change, such as a new guide, a reference that drifted from the code, or an audit of existing docs.
steps: tech-writer > adversarial-evaluator:content
---

- **tech-writer** writes from the code as it is, and runs every command and
  example it publishes. If the docs are wrong because the code is wrong, it
  reports that, and the work may become a bug run.
- **adversarial-evaluator:content** spot-checks the examples against the code
  and checks the docs cover the public surface they claim to.

**Done when** every published example was run (or is marked untested, with
the reason), the content gate passes, and
the change is on the main branch.

## Example

Request: "Our export API has no docs beyond the OpenAPI file. Write a proper
guide."

```xml
<brief pipeline="docs" step="tech-writer">
<goal>A how-to guide for the export API that takes a new integrator from an API key to a downloaded export, with every example verified.</goal>
<context>Integrators currently read the raw OpenAPI file and open support tickets about pagination and expiring download links. The reference stays generated from the OpenAPI file; this guide links to it instead of repeating it.</context>
<work_item tracker="markdown" ref="docs/issues/0044-export-api-guide.md"/>
<workspace repo="/Users/me/code/billing" worktree="/Users/me/code/billing-worktrees/docs-0044-export-guide" packet="/Users/me/.cc-brain/tasks/billing/docs-0044-export-guide"/>
<inputs>openapi/exports.yaml, api/exports/, and the five most recent export support tickets summarised in the packet's README.</inputs>
<scope>In: docs/guides/exports.md and a link from the docs index. Out: the API itself and the generated reference.</scope>
<permissions>Edit docs/**; run the API locally with `make dev` to verify examples; leave changes uncommitted (the Orchestrator commits).</permissions>
<done_when>Every request and response in the guide was run against the local API and matches; the guide covers authentication, creating an export, polling, pagination, link expiry and errors.</done_when>
<output>docs-report.md in the packet listing each verified example, then your report block.</output>
</brief>
```
