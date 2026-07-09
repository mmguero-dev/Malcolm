---
id: OQ-004
title: Does small-model JSON reliability need decode-time constraints (vLLM guided decoding / Ollama grammar)?
status: deferred
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: []
blocks-milestones: []
tags: [llm, routing, research, open-question]
resolved-date: null
resolution-decided-by: null
superseded-by: null
supersedes: null
---

# OQ-004: Does small-model JSON reliability need decode-time constraints (vLLM guided decoding / Ollama grammar)?

## Context

The core ADR-007 risk is small-model structured-output unreliability. The proposal's primary mitigations are the DSPy ChatAdapter→JSONAdapter fallback + `json_repair` (more forgiving than a single `with_structured_output` call) and MIPROv2/GEPA prompt optimization. **Decode-time constraints** — vLLM guided decoding or Ollama `format` grammar — are named as a **possible spike**, not a committed deliverable: the proposal explicitly labels this "a deferred spike." It only becomes relevant if, after the P1–P4 mitigations, small-model JSON decoding is still unreliable enough to hold back the P5 bakeoff.

## Options Considered

- **Option A: Do nothing extra (rely on adapter fallback + json_repair + optimization).** The proposal's default posture.
  - Pros: no new runtime coupling; keeps provider portability clean; least work.
  - Cons: may leave a residual small-model failure floor that caps P5 gains.
- **Option B: Spike decode-time constraints.** Prototype vLLM guided decoding and/or Ollama `format` grammar for the routing decode.
  - Pros: hard structural guarantee on JSON shape; could lift the smallest models over the reliability bar.
  - Cons: provider-specific plumbing; potential runtime coupling that cuts against the Mode-A provider-portability guarantee; extra maintenance.

## Investigation Log

- 2026-07-09 (proposal author): raised in Open Questions and in the small-model-unreliability risk row as a **deferred spike** ("consider decode-time constraints … as a spike").
- 2026-07-09 (hierarchical-initiative-planning Phase 3, rcooley): seeded directly as **deferred** per user mapping — it is a conditional spike, not a planning-time blocker. Filed in `deferred/`. No milestone listed in `blocks-milestones`; re-raise conditions recorded below.

## Resolution

Not applicable (status `deferred`).

## Deferral

**Deferred to:** a conditional spike inside M3 (P5), or later — only if triggered.
**Rationale:** Decode-time constraints are an explicitly-optional spike, not a committed deliverable. The proposal's primary small-model mitigations (adapter fallback + `json_repair` + MIPROv2/GEPA optimization, validated across the spectrum with a Haiku teacher) are attempted first. Adding vLLM/Ollama decode constraints pre-emptively would risk provider-specific runtime coupling that cuts against the Mode-A provider-portability guarantee — so it stays off the critical path until evidence shows it's needed.
**Re-raise conditions:** Re-raise (promote to an active OQ blocking M3) if **small-model JSON-decode reliability blocks P5** — i.e., if after the P1–P4 mitigations the smallest spectrum models still fail JSON decoding often enough that the P5 MIPROv2/GEPA bakeoff cannot produce a candidate meeting the P1 CI floor on those models.

## Notes / Anchored references

- Proposal Open Questions (deferred-spike line): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L518-L524`
- Proposal risk row — small-model structured-output unreliability + "consider decode-time constraints … as a spike": `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L499`
- Proposal P5 evolutionary optimization bakeoff (the phase this would gate if re-raised): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L330-L385`
- ADR-007 §6 prompt-fragility evidence (the binding small-model-fragility record): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/adr/007-langgraph-orchestrator.md:L454`
