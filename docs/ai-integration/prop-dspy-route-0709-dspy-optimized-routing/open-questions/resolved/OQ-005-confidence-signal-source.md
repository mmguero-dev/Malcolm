---
id: OQ-005
title: What is the confidence signal source — N-sample self-consistency or logprobs?
status: resolved
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: [M2-I2-01, M2-I2-02]
blocks-milestones: [M2]
tags: [routing, llm, research, open-question]
resolved-date: 2026-07-09
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-005: What is the confidence signal source — N-sample self-consistency or logprobs?

## Context

M2 (P3.2 / R2) adds confidence/abstention: below a held-out-calibrated threshold, low-confidence tool picks route to `unknown` or escalate to the fallback model — **the decision made in routing code, not by prompting**. What signal drives that threshold is open. The proposal's leaning is **N-sample self-consistency agreement**, because verbalized confidence saturates on small models and Ollama logprobs are unreliable over the OpenAI-compat endpoint — but logprobs remain a candidate **only if a given Ollama build surfaces them reliably**.

This OQ blocks **M2** because R2's confidence/abstention path (and its precision/recall calibration on the vague + adversarial strata) cannot be built until the signal source is chosen.

## Options Considered

- **Option A: N-sample self-consistency agreement** (proposal leaning). Sample the router N times; use inter-sample agreement as the confidence proxy; abstain/escalate below a calibrated agreement threshold.
  - Pros: model-agnostic; robust on small models where verbalized confidence saturates; no dependence on endpoint logprob support; directly calibratable on held-out data.
  - Cons: N× inference cost per routing decision; N and threshold both need tuning; latency impact must be measured against the near-temp-0 reproducibility goal.
- **Option B: Token logprobs.** Use the model's emitted logprobs for the tool token as the confidence signal.
  - Pros: single-shot (no N× cost); a direct probability signal when available.
  - Cons: **Ollama logprobs are unreliable over the OpenAI-compat endpoint** (proposal's stated concern); availability is per-build; not portable across the provider spectrum.
- **Option C: Hybrid — logprobs where reliably surfaced, self-consistency fallback.** Detect logprob availability per model/build; fall back to N-sample agreement otherwise.
  - Pros: cheapest signal where trustworthy, robust everywhere else.
  - Cons: two code paths + a reliability-detection heuristic to maintain; calibration must cover both.

## Investigation Log

- 2026-07-09 (proposal author): raised in Open Questions as "confidence signal source: N-sample self-consistency vs logprobs (only if a given Ollama build surfaces them)". Leaning N-sample self-consistency; logprobs noted unreliable over the OpenAI-compat endpoint.
- 2026-07-09 (hierarchical-initiative-planning Phase 3, rcooley): seeded as OQ-005; `open`, blocking **M2**. The signal choice gates R2's abstention path and its held-out precision/recall calibration.
- 2026-07-09 (hierarchical-initiative-planning Phase 4, rcooley): linked to the M2-tune iteration plan. Iteration-2 (confidence-and-abstention) issues **M2-I2-01** (N-sample self-consistency agreement signal) and **M2-I2-02** (N-sample budget + latency trade-off selection) are blocked-by this OQ — neither can be built until the signal source (self-consistency vs logprobs vs hybrid) is chosen, and M2-I2-02 exists only under a self-consistency/hybrid resolution. `blocks-issues` set to `[M2-I2-01, M2-I2-02]` (bidirectional link to `M2-tune/iteration-2-confidence-and-abstention.md`). Both issues reference OQ-005 in their Open Questions field.

## Resolution

**Decision:** Option C — **Hybrid: token logprobs where reliably surfaced,
N-sample self-consistency agreement as the fallback.** A per-model/build
reliability-detection step decides which signal is used; abstain-to-`unknown` /
escalate is decided in routing code below a held-out-calibrated threshold.
**Rationale:** cheapest trustworthy signal where logprobs are reliable, robust
everywhere else via self-consistency (which stays the backbone on small
Ollama/OpenAI-compat models where logprobs are unreliable). Accepts two code paths
+ a reliability-detection heuristic as the cost of both cost-efficiency and
portability.
**Decided by:** rcooley (2026-07-09, Phase 7).
**Impact on issues (M2-I2 augmentation required):** M2-I2 was pre-shaped for
Option A (self-consistency only), so Hybrid needs a **light plan augmentation**:
- **M2-I2-01** (N-sample self-consistency agreement) — stands; it is the Hybrid fallback.
- **M2-I2-02** (N-sample budget/latency) — stands.
- **NEW M2-I2-06** — logprob-availability/reliability detection (per model/build) +
  the logprob confidence path, with self-consistency fallback.
- **M2-I2-03** (threshold calibration) — widen to calibrate **both** signal paths
  on held-out data.
- **M2-I2-05** (precision/recall eval) — report per-path.
M2-I2 is re-reviewed after this augmentation before M2 advances to `ready`.

## Deferral

Not applicable (status `open`).

## Notes / Anchored references

- Proposal Open Questions: `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L518-L524`
- Proposal P3.2 confidence / abstention (R2): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`
- Proposal Goal 4 (confidence/abstention decided in routing code, calibrated on held-out data): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L86-L87`
