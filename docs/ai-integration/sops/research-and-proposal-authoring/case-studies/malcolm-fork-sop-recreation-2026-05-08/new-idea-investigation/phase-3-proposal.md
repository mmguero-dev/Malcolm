# Phase 3 — Proposal

## Metadata

```yaml
type: sop
sop: new-idea-investigation
version: 0.1
status: draft
last_updated: 2026-05-08
maintainer: fork maintainers
```

**Goal**: Pick *one* approach. Write it down such that a reasonable engineer reading only the proposal could decide to approve, reject, or send back for revision.

**Inputs**: Phase 1 gate block + all of `proposals/prop-<slug>/research/`.

**Outputs**:
- `docs/ai-integration/proposals/prop-<slug>/proposal.md`
- An entry in `docs/ai-integration/proposals/README.md` index.

## What a proposal is, and isn't

**A proposal is**:
- A decision document. It chooses one approach and argues for it.
- An invariant. Once approved, Phase 4 breaks it down faithfully — it doesn't second-guess.
- Sized to be readable in one sitting (target: 1500–3500 words; hard cap: 5000).

**A proposal is not**:
- A research summary. The research is in `proposals/prop-<slug>/research/`. The proposal cites it but doesn't repeat it.
- A task list. That's Phase 4.
- A tutorial. Implementation details belong in the implementation guide, not here.

## Required sections

Use [`templates/proposal.md`](templates/proposal.md) as the starting point. Sections, in order:

1. **Metadata block** (required, see SOP catalog schema): `sop`, `sop_version`, `phase: 3`, `slug`, `status` (`draft` / `approved` / `superseded` / `parked`), `created`, `updated`, `model`, `author`.
2. **Summary** (≤ 5 bullets): the change in plain English.
3. **Problem statement**: imported from Phase 1, possibly sharpened by what research revealed.
4. **Goals & non-goals**: imported from Phase 1, expanded if research surfaced clarifications.
5. **Approach**: the one chosen approach, in enough detail that the implementation guide can be derived from it.
   - Architecture: diagram or prose. New components, modified components, removed components.
   - Public surface: API endpoints, CLI flags, config fields, file formats *as they will exist after the change*.
   - Data flow: how requests/data move through the new system end-to-end for the primary use cases.
6. **Alternatives considered**: ≥ 2 alternatives that came out of research. For each: one paragraph + why rejected.
7. **Trade-offs accepted**: things that get worse with this approach. Be specific. ("Cold-start time goes from 3s to 7s." "We pin to library X version Y for at least 6 months.")
8. **Risks**: what could derail this? For each risk: likelihood (low/med/high), impact (low/med/high), mitigation.
9. **Migration & compatibility**:
   - What existing code/config/data is touched?
   - Is there a backwards-compat story or is this a breaking change?
   - For air-gapped deployments: how do they get the new artifacts?
   - For BYOAPI deployments: any change?
10. **Validation plan**: how do we know the proposal is *implemented correctly*? Each Phase 1 success criterion → an observable check. Performance regressions to watch for.
11. **Open questions**: explicitly punted decisions, with proposed default + when/how they'd be revisited.
12. **References**: pointers into `proposals/prop-<slug>/research/`. Each major claim → a research note.

## Style rules

- **One approach, one proposal.** If research surfaced two viable architectures and the agent genuinely cannot pick, that's a signal Phase 2 isn't done — go back, run a "side-by-side prototype" research thread.
- **Cite, don't restate.** "Per `proposals/prop-<slug>/research/03-langchain-state-of-art.md`, LangChain 0.3 dropped support for X" is good. Pasting two paragraphs from the research note is bad.
- **Show the diff in your head.** When describing the approach, say what *changes* against the current state, not just what the end state is. "Today, `agent/loop.py` does X; under this proposal, it does Y" beats "the loop does Y."
- **Use file paths the way the implementation will use them.** If the proposal says "a new `api/project/ai/orchestrator/graph.py` will hold the LangGraph state graph," that's the path Phase 4 will create.
- **No code unless it's load-bearing.** Pseudocode for an algorithm with non-obvious control flow is fine. A 60-line Python snippet is not.
- **Quantify when you can.** "~5x slower" beats "slower". "Adds ~120MB to image size" beats "adds some weight".

## Quality bar — agent self-review before presenting

Before going to the gate, the agent reads its own proposal and checks:

- [ ] Could a reader pick this up cold (no conversation context) and follow it?
- [ ] Does each Goal have a check in the Validation plan?
- [ ] Does each major claim have a citation into `proposals/prop-<slug>/research/`?
- [ ] Are alternatives rejected with reasons, not dismissed?
- [ ] Are migration impacts honest (no "trivial migration" hand-waves)?
- [ ] Are the open questions genuinely open, or am I just dodging?

If any answer is "no", revise before presenting.

## Optional: code-reviewer pass

For high-risk proposals (anything that touches the agent loop, audit, security gates, or external service integration), spawn a `code-reviewer` subagent on the draft proposal as an independent sanity check. Prompt:

> Review the draft proposal at `proposals/prop-<slug>/proposal.md`. The investigation context is in `proposals/prop-<slug>/research/`. Independent read: is the chosen approach sound? Are the trade-offs honest? Is anything obviously missing from the validation plan? Report under 400 words.

Fold any sharp findings into the proposal. Don't fold in nits.

## Phase 3 gate

Present:

```
Proposal: <slug>
Approach: <one sentence>
Key trade-offs: <2-3 bullets>
Open questions: <bullet list>
Migration impact: <one line>

Full proposal: docs/ai-integration/proposals/prop-<slug>/proposal.md
```

Ask one of:
- "Approve, proceed to Phase 4 (implementation guide)?"
- "Revise — I want to change X."
- "Reject — go back to Phase 2 and research Y."
- "Park — approve but defer implementation."

On approval, set the proposal `status:` field to `approved` and the date.

**Do not start Phase 4 until the human approves the proposal.**

## Anti-patterns

- **Two proposals dressed as one.** "We could do A or B; we propose A but B is also fine" — pick.
- **Restating research as approach.** If your "Approach" section reads like a literature review, you haven't decided yet.
- **Open-ending the open questions.** Each open question needs a *default* the implementation can use if the question never gets answered.
- **No validation plan.** Goals without checks are wishes.
- **Skipping the code-reviewer pass on a load-bearing change.** It's a 5-minute gain on a multi-week project.

## Agent invocation guide

```
1. Read this file + the Phase 1 gate block + every note in proposals/prop-<slug>/research/ (including index.md).
2. mkdir -p docs/ai-integration/proposals/prop-<slug>/
3. Copy templates/proposal.md → proposals/prop-<slug>/proposal.md
4. Fill in every section. Cite research notes.
5. Self-review against the checklist above.
6. (If load-bearing) dispatch a code-reviewer subagent against the draft.
7. Update docs/ai-integration/proposals/README.md with the new entry.
8. Present the gate block.
```

## Hand-off contract to Phase 4

Phase 4 needs:

- [ ] `proposal.md` exists and is `status: approved`.
- [ ] Approach is specific enough that file paths are nameable.
- [ ] Validation plan exists.
- [ ] Migration story exists (even if "no migration needed").
- [ ] Open questions have defaults.

If any are missing, do not proceed.
