# Phase 1 — Brainstorm

## Metadata

```yaml
type: sop
sop: new-idea-investigation
version: 0.1
status: draft
last_updated: 2026-05-08
maintainer: fork maintainers
```

**Goal**: Convert a fuzzy idea from the human into a sharp, agreed-upon scope statement and a stable slug, so the rest of the SOP has something concrete to chew on.

**Inputs**: free-form idea or goal from the human (one sentence to a few paragraphs).

**Output**: a brainstorm summary held in conversation context (no file written yet — this phase produces the *agreement* that gates Phase 2). Optionally captured later in `proposals/prop-<slug>/research/index.md` once the slug is settled.

## What the agent does

The agent's job in this phase is interrogation, not invention. The human has the idea; the agent's job is to make sure both parties are pointing at the same thing before any research effort gets spent.

The agent should answer five questions, in order, with the human:

1. **What problem does this solve?** Who feels the pain today? Which file/feature/workflow is affected?
2. **What does success look like?** A measurable or observable end state — not a vague "improvement". One to three concrete success criteria.
3. **What's explicitly out of scope?** Adjacent things the human is *not* asking for. Critical for keeping research bounded.
4. **What are the hard constraints?** Air-gapped deployment, license compatibility, must-not-break upstream merge, performance ceiling, etc.
5. **What's the rough shape of the answer the human expects?** A new container? A swapped library? A documentation overhaul? A refactor? This is a guess, not a commitment — but it shapes the research scope.

## Tooling

Use `AskUserQuestion` for each of the five questions when the human's framing is ambiguous. Use plain follow-up text when one or two sharp questions will close the gap.

Do not spawn research agents in this phase. No file writes (other than slug confirmation). No code reads beyond what's needed to disambiguate ("is this the loop in `agent/loop.py` or the SafetyGate in `llm/safety.py`?").

## The slug

After the five questions, propose a slug:

- lowercase, kebab-case, ≤ 40 chars
- describes the *outcome*, not the *idea*: prefer `langchain-langgraph-migration` over `try-langchain`
- check it doesn't collide with an existing `proposals/prop-<slug>/`

Confirm the slug with the human before moving on.

## Phase 1 gate

Before exiting Phase 1, present a single block to the human containing:

```
Slug: <slug>
Problem: <one sentence>
Success criteria:
  - <criterion 1>
  - <criterion 2>
Out of scope: <one sentence>
Hard constraints: <one or two bullets>
Likely shape of answer: <one sentence>
```

Ask the human one of:

- "Approve, proceed to Phase 2 (research)?"
- "Revise — which field?"
- "Park this — I want to think more before research starts."

**Do not start Phase 2 until the human approves the block above.**

## Anti-patterns

- **Brainstorming the answer instead of the question.** The agent should not propose technical approaches in Phase 1. That is Phase 3's job, after research.
- **Premature research.** Don't run web searches or read large files. The point of Phase 1 is to *avoid* researching the wrong thing.
- **Skipping the gate.** Even if the human's original prompt is detailed, run the five questions. The cheapest fix for a misunderstood scope is catching it before research starts.
- **Slug bikeshedding.** If the human doesn't care, pick one and move on. Slugs can be renamed if needed.

## Agent invocation guide

```
1. Read this file end-to-end.
2. Run the five questions, using AskUserQuestion for ambiguous framing, plain text for sharp follow-ups.
3. Propose a slug; confirm it.
4. Present the gate block.
5. On approval → proceed to phase-2-research.md.
   On revision  → re-run the relevant question.
   On park      → write a one-paragraph note in proposals/prop-<slug>/research/index.md (just the slug + brief sketch + "parked YYYY-MM-DD") and stop.
```

## Hand-off contract to Phase 2

Phase 2 needs these to be true:

- [ ] Slug is chosen and confirmed.
- [ ] Problem statement is one sentence, not three paragraphs.
- [ ] Success criteria are observable.
- [ ] Out-of-scope list exists (even if short).
- [ ] Hard constraints are enumerated, not implied.
- [ ] Human has approved the gate block.

If any are missing, do not proceed.
