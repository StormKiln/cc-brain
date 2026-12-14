# Writing prompts for cc-brain

Every persona file and every brief the Orchestrator writes is a prompt for a
current Claude model. Each persona's `model:` field says which: the
Orchestrator and the personas that judge, design or root-cause run on Opus
5.5, and most of the others on Sonnet 5.5. This page is the house style for both, distilled
from Anthropic's guidance (sources at the end). Use it when you change a
persona or a pipeline, and when you judge a brief.

## Principles

**Give context, not volume.** The model follows instructions closely and
literally, so the most valuable words are the ones only you know: who the
work is for, why a constraint exists, which decisions are already made, and
what done looks like. A constraint with its reason ("tags are visible to
customers, so ask before you push one") generalises better than a bare rule.

**Say it at normal volume.** Capitals, "CRITICAL" and "you MUST" made older
models pay attention; current models over-apply them, become rigid and
cautious, and the prompt's anxious register leaks into the work. Hedges have
the opposite problem: "try to include a summary if possible" now reads as
permission to skip it. State each requirement once, plainly.

**Describe the goal, not the method.** Give the outcome, the constraints and
how to verify it, and let the model plan. Keep exact, numbered steps only for
fragile operations where one sequence is safe, such as a migration, a
release, or an auth flow.

**Positive and specific beats a list of don'ts.** A prohibition against a
mistake the model wasn't going to make can steer it toward that mistake. Keep
prohibitions that encode a real constraint, with the reason, and rewrite the
rest as what to do.

**Don't ask for generic diligence.** "Be thorough", "don't be lazy" and
"double-check your work" add cost and change little on current models; Opus
5.5 checks its own work unprompted. A *specific* check stays, such as "the
import script exits 0 on partial failure, so read its log", and so do the
review gates a person designed, like this team's.

**Hold the scope.** Ask for what the task needs, and have extra findings
(pre-existing bugs, cleanups, ideas) reported as follow-ups rather than done.
The shared protocol says this once for every specialist.

**Name the actions that need approval.** "Ask before risky changes" makes the
model stop on routine work. Name the actions instead (tagging, deploying,
posting to a tracker, deleting data) and say why each needs a person.

**Structure with XML tags.** Tags separate the parts of a prompt that mixes
instructions, context and inputs, so none is mistaken for another. Briefs
use a fixed set of tags; persona bodies use Markdown headings and prose,
because behavioural guidance reads best as sentences that carry their reasons.

**Examples are the strongest signal.** The model copies an example's length,
tone and structure. Keep examples varied (the pipeline examples use different
domains and all three trackers), label them as illustrative, and keep them out
of prompts where they would freeze one pattern. That's why pipeline examples
are generated into the docs but left out of the Orchestrator's prompt.

**Brief once, precisely.** Each subagent starts with nothing but its brief.
Briefing it fully the first time costs less than launching, waiting and
re-briefing, and once it reports, the Orchestrator builds on its findings
instead of redoing them.

## The brief

Every brief the Orchestrator sends has this shape. Leave out a tag that
doesn't apply.

```xml
<brief pipeline="bug" step="sdet">
<goal>What done looks like, in a sentence or two.</goal>
<context>Why it matters, who it is for, constraints, decisions already made and why.</context>
<work_item tracker="github|jira|markdown" ref="…"/>
<workspace repo="…" worktree="…" packet="…"/>
<inputs>Files and artifacts to read first.</inputs>
<scope>In: what the persona owns. Out: what it must not touch.</scope>
<permissions>What it may change, and whether it may commit.</permissions>
<done_when>The checks that show the work is finished.</done_when>
<output>The file to write in the packet, then the report block.</output>
</brief>
```

Before sending a brief, check it against these questions:

- Could a capable colleague who has never seen this repo or conversation act
  on it without asking anything?
- Does `<context>` give the reasons, not just the rules?
- Is `<done_when>` something the persona can check itself, such as a command,
  a test, or a list of things a document must cover?
- Are the permissions the narrowest that let it finish?
- Is every risky action it may take named, along with who approved it?

There is one worked example per pipeline in [pipelines.md](pipelines.md).

## Changing a persona

- Persona bodies are prose with Markdown headings. Lead with who the persona
  is and what it values, then how it works, then its output.
- The `description` field is routing text: Claude Code reads it to decide
  when to use the persona. Lead with what the persona does, then when to use
  it.
- Keep the rules every specialist shares in `personas/_shared/protocol.md`,
  and the tracker rules in `personas/_shared/trackers.md`. Copies drift apart
  over time.
- Run `make check test`, then `make install`, and try the persona with
  `claude --agent <name>`.

## Sources

Checked against these on 14 December 2026, with Claude Code 2.1.346:

- [Prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices):
  clarity, context, examples, XML tags, autonomy and safety, and subagent
  orchestration.
- [Prompting Claude Opus 5.5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5)
  and [Prompting Claude Opus 5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5),
  which Opus 5.5 builds on: scope, over-verification, and subagent
  delegation.
- [Prompting Claude Sonnet 5.5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-5).
- The prompt-audit guide in Claude Code's bundled `claude-api` skill: its
  dated patterns (pressure language, scaffolds, over-specification) and the
  keep list.
