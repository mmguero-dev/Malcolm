---
id: OQ-002
title: Which optimizer is the default — MIPROv2 or GEPA?
status: open
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: [M3-I2-05]
blocks-milestones: []
tags: [dspy, routing, research, open-question]
resolved-date: null
resolution-decided-by: null
superseded-by: null
supersedes: null
---

# OQ-002: Which optimizer is the default — MIPROv2 or GEPA?

## Context

M3 (P5) runs a bakeoff between the MIPROv2 baseline optimizer and the evolutionary GEPA track (elevated to a first-class comparative track per user direction 2026-07-09), plus the `BootstrapFewShotWithRandomSearch` floor rung. **The winner is the one whose optimized instructions+demos get baked into the production prompt path in P6.** Which optimizer becomes the default is therefore a real decision, but it is **decided by data, not by planning judgment**: the P5.3 selection evaluates all tracks on the **held-out test** split across ≥3 spectrum models and selects on test-set `route_score` (tie-break on param score + latency). The proposal's leaning is **GEPA if the feedback-rich metric pays off, MIPROv2 otherwise**.

This OQ blocks **M3** because M3's P6 bake step cannot proceed until a winner is selected — but the resolution mechanism (the P5 held-out bakeoff) is itself an M3 deliverable, so this is a **contingent/data-driven OQ** that resolves as an output of executing M3-P5, not a gate that must clear before M3 begins.

## Options Considered

- **Option A: MIPROv2 default.** Bake MIPROv2-compiled instructions + ~4 demos.
  - Pros: mature, well-documented `auto="light"` path; cheaper to run; strong baseline.
  - Cons: no reflective per-example feedback loop; may underperform on the adversarial/near-miss strata where GEPA's diagnostic feedback shines.
- **Option B: GEPA default** (proposal leaning-if-it-pays-off). Bake the GEPA reflective-evolutionary winner.
  - Pros: consumes the harness's rich per-example feedback (near-miss confusion, attack-success vs false-abstain) as fitness signal; Pareto frontier preserves complementary strategies; paper claims >10% aggregate over MIPROv2 at ~35× fewer rollouts.
  - Cons: newer API surface (drift risk — a Phase-0 researcher re-checks at execution time); needs a strong decoupled reflection LM (Haiku/Sonnet); more moving parts.
- **Option C: Per-model-size default.** Different optimizer wins at different model sizes; record per-tier winners rather than one global default.
  - Pros: matches the spectrum-sweep reality; feeds roadmap A3's matrix directly.
  - Cons: more artifacts to version and serve; complicates the "one baked prompt" story.

## Investigation Log

- 2026-07-09 (proposal author): raised in Open Questions; leaning GEPA if the feedback-rich metric pays off, MIPROv2 otherwise. Explicitly deferred to the P5 held-out bakeoff.
- 2026-07-09 (hierarchical-initiative-planning Phase 3, rcooley): seeded as OQ-002; `open`, blocking **M3**. Noted as **decided by the P5.3 held-out bakeoff** (contingent/data-driven): resolution is an output of M3 execution, not a pre-M3 gate. The bakeoff report in the eval-results store is the evidence for the choice.
- 2026-07-09 (hierarchical-initiative-planning Phase 4, M3-optimize-ship iteration planning, rcooley): M3-I2 (`iteration-2-gepa-evolutionary-and-bakeoff`) authored. **M3-I2-05 (Optimizer bakeoff selection + comparison record)** is the bakeoff-selection issue that resolves this OQ — it selects the winner from the M3-I2-04 held-out-test matrix by test-set `route_score` (tie-break `param_score`, then latency), records the full comparison, and may record per-model-size winners (Option C) if no single global winner emerges. Bidirectional link set: `blocks-issues: [M3-I2-05]`. Remains `open` (contingent/data-driven) until that selection lands during M3 execution.

## Investigation Log (Phase 7 reclassification)

- 2026-07-09 (Phase 7, rcooley): **Reclassified — `blocks-milestones` cleared
  ([M3] → []); `blocks-issues: [M3-I2-05]` retained.** Per the M3 milestone review,
  `blocks-milestones:[M3]` was a self-deadlock (OQ-002 is resolved *by* the
  M3-internal bakeoff-selection issue M3-I2-05, so it could never clear before M3
  began). It is now correctly modeled as an **intra-milestone, resolve-during-
  execution** dependency: M3 may start; OQ-002 resolves when M3-I2-05 records the
  held-out bakeoff winner. This clears M3's milestone OQ-gate → M3 `ready`. The OQ
  stays `open` (data-driven) until M3-I2-05 lands.

## Resolution

_Not yet resolved — resolves on completion of the P5.3 held-out bakeoff
(issue M3-I2-05). No longer gates M3 start (reclassified 2026-07-09, Phase 7)._

## Deferral

Not applicable (status `open`).

## Notes / Anchored references

- Proposal Open Questions: `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L518-L524`
- Proposal P5.2 GEPA evolutionary track + P5.3 bakeoff/selection: `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L340-L385`
- Proposal Success criterion 3 (baked prompt matches-or-beats hand-written on held-out test): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L513`
- GEPA paper (evolutionary optimizer): arXiv:2507.19457 — https://arxiv.org/abs/2507.19457 (retrieved 2026-07-09)
