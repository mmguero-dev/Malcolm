<!--
Template for a single research note produced in Phase 2.
Filename pattern: docs/ai-integration/proposals/prop-<slug>/research/NN-<topic>.md
Replace <slug>, NN, <topic>, and all placeholder text. Fill in every field of the
Metadata block. Delete this comment block.
-->

# Research note NN — <topic>

## Metadata

```yaml
sop: new-idea-investigation
sop_version: 0.1
phase: 2
slug: <investigation-slug>
thread: A | B | C | D | E | F | G | H   # from phase-2-research.md menu
created: YYYY-MM-DD
updated: YYYY-MM-DD
model: <model-id>           # e.g. claude-opus-4-7
author: agent <agent_id> | human <name>
```

## Question

One sentence stating exactly what this note answers. If you can't write it in one sentence, the thread is too broad — split it.

## Method

How the evidence was gathered. Be specific:

- Files read: `path:line-range`, `path:line-range`
- URLs fetched: full URLs
- Searches run: queries
- Subagents dispatched (if any): type and prompt summary

## Findings

Bulleted facts, each with a citation. Group under H3 subheadings if more than ~10 bullets.

- Fact about the codebase. (`api/project/ai/loop.py:87`)
- Fact about an external library. (`https://...`)
- Fact about prior planning. (`docs/ai-integration/AI_BRANCH_OVERVIEW.md:309`)

If a finding contradicts another note in this investigation or one of the planning docs, call that out explicitly.

## Implications for the proposal

What does this evidence support, rule out, or complicate? 3–6 bullets. No advocacy for a specific approach — just "this rules out X" / "this means Y is harder than Z assumed".

## Open questions

Things this thread couldn't answer or chose not to chase. The proposal phase will either resolve these or punt them with a default.

- Question 1
- Question 2

## References

Optional. Use when the citation count is high enough that inline links get noisy.

- [Title](URL) — short note on what it provides
- `file:path` — what's in it
