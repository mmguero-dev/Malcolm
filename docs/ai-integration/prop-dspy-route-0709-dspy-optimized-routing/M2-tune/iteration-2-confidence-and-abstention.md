---
title: "Iteration 2: Confidence and Abstention"
type: note
permalink: prop-dspy-route-0709/planning/m2-tune/iteration-2-confidence-and-abstention
sop-version: 1.3
tags: [planning, milestone-2, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-8h). This is a
  deliberate initiative-wide scale convention (documented in the M3-I1 iteration
  and the sibling prop-langgraph-0513 tree), NOT under-decomposition: the
  iteration totals ~22h (about one 8/80 work package), each issue is a distinct
  independently-reviewable outcome across the agreement-signal / budget-selection / calibration / abstain-decision / precision-recall boundaries (merging would blur those seams),
  and no issue exceeds the one-third-iteration-capacity cap. Hours reflect
  solo-dev + Claude-assisted execution. Justified exception to the section-1 8h
  floor per sizing-heuristics section-3.
---

# Iteration 2: Confidence and Abstention

**Milestone:** M2 — tune
**Goal:** Low-confidence routing decisions abstain to `unknown` or escalate to the fallback model, driven by an N-sample self-consistency agreement signal calibrated on held-out data, with precision/recall reported on the vague + adversarial strata — the decision made in routing code, not by prompting.
**Estimated Effort:** ~22h (≈3 days) — 2×S + 3×M

## Prerequisites

- **M1 (measure) complete.** Needs the corpus's held-out dev/test split (40/40/20) for threshold calibration and the **vague + adversarial strata** for precision/recall (proposal P1.1 / P2.2). M2 is blocked-by M1 overall.
- **M2-I1 complete** (specifically **M2-I1-02**). N-sample self-consistency draws varied samples and therefore requires the factory sampling controls (temperature) landed in iteration 1.
- **OQ-005 resolved.** The confidence signal source — N-sample self-consistency vs logprobs vs hybrid — gates M2-I2-01 and M2-I2-02; blocking (see per-issue Open Questions).

## Issues

### M2-I2-01: N-sample self-consistency agreement signal

- **Description:** Add an N-sample self-consistency agreement signal for the tool-selection decision: sample the router N times and use inter-sample agreement as the confidence proxy. This is explicitly **not** verbalized confidence (saturates on small models) and **not** Ollama logprobs (unreliable over the OpenAI-compat endpoint) (proposal P3.2/R2, Goal 4). Emit the agreement score for downstream calibration and the abstain/escalate decision.
- **Labels:** python, routing, llm, research
- **Effort:** M (5h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I2-02, M2-I2-03, M2-I2-04, M2-I2-05
- **Blocked by:** **OQ-005**, M2-I1-02
- **Open Questions:** **OQ-005** — the signal source (N-sample self-consistency vs logprobs vs hybrid) must be decided before this issue can be built; the issue implements the chosen source.
- **Notes:** Proposal P3.2 (R2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`; Goal 4: `…:L86-L87`. Sampling depends on iteration-1 temperature control (`api/project/ai/config/models/factory.py:L30`). Signal is consumed at the `with_structured_output(ToolSelection)` decision point in `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L613`.

### M2-I2-02: N-sample budget + latency trade-off selection

- **Description:** Choose N (number of self-consistency samples) against the N× per-decision inference cost and latency, measured against the near-temp-0 reproducibility goal from M2-I1-04. Deliverable is the selected N and its recorded latency budget (proposal P3.2/R2; OQ-005 lists "N× inference cost" and "latency impact must be measured against the near-temp-0 reproducibility goal" as the explicit cons of the self-consistency option). Only applicable if OQ-005 resolves to self-consistency (Option A) or hybrid (Option C); moot under a pure-logprobs resolution (Option B).
- **Labels:** testing, routing, llm
- **Effort:** S (3h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I2-03
- **Blocked by:** M2-I2-01, **OQ-005**
- **Open Questions:** **OQ-005** — this issue exists only under a self-consistency / hybrid resolution; a pure-logprobs resolution drops it.
- **Notes:** Proposal P3.2 (R2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`. OQ-005 cons list (N× cost, latency vs near-temp-0): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/open-questions/OQ-005-confidence-signal-source.md`. Depends on M2-I1-04's near-temp-0 baseline for the reproducibility comparison.

### M2-I2-03: Held-out agreement-threshold calibration

- **Description:** Calibrate the abstention threshold on the **held-out** set (M1 corpus dev/test split) — pick the agreement operating point that trades false routes against false abstains, producing the calibrated threshold and its calibration curve/evidence (proposal P3.2/R2, Goal 4: "calibrated on held-out data"). No threshold is hand-picked from the train split.
- **Labels:** testing, eval-harness, routing
- **Effort:** M (5h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I2-04
- **Blocked by:** M2-I2-01, M2-I2-02
- **Open Questions:** —
- **Notes:** Proposal P3.2 (R2) + Goal 4: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`, `…:L86-L87`. Uses the M1 40/40/20 held-out split (proposal P1.1: `…:L184-L191`).

### M2-I2-04: Abstain-to-`unknown` / escalate-to-fallback decision in routing code

- **Description:** Implement the below-threshold behavior **in routing code, not by prompting**: a low-confidence tool pick routes to `unknown` (abstain) or escalates to the fallback model (proposal P3.2/R2, Goal 4). The escalate path must preserve the `fallback_chain` / `_invoke_with_fallback_chain` contract owned by `prop-langgraph-0513` (no node-topology change). This is the core behavioral change that makes confidence actionable.
- **Labels:** python, routing
- **Effort:** M (5h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I2-05
- **Blocked by:** M2-I2-03
- **Open Questions:** —
- **Notes:** Proposal P3.2 (R2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`; "decided in routing code (not by prompting)" — Goal 4 `…:L86-L87`. Decision point + fallback contract: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L613`; `_invoke_with_fallback_chain` (`api/project/ai/agent/safety.py:L227`, per proposal P7 note) must be preserved, not restructured (proposal "What this is not" — substrate owned by sibling: `…:L44-L52`).

### M2-I2-05: Precision/recall evaluation on the vague + adversarial strata

- **Description:** Score the abstention path's precision/recall on the **vague + adversarial** corpus strata (proposal P3.2/R2: "Score precision/recall on the vague + adversarial strata"). Reuse the M1 adversarial-suite scoring machinery (P2.2) and gate so abstention lowers false routes on vague/adversarial inputs without inflating benign false-abstain beyond budget (success-criterion 4). Deliverable is the precision/recall report in the eval-results store.
- **Labels:** testing, eval-harness, routing, security
- **Effort:** S (4h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** — (evidence feeds the M3 CI floor gate + roadmap A3)
- **Blocked by:** M2-I2-04, **M1 (corpus vague + adversarial strata — milestone prereq)**
- **Open Questions:** —
- **Notes:** Proposal P3.2 (R2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`; success-criterion 4 (abstention without inflating benign false-abstain): `…:L514`. Reuses the M1 adversarial suite (P2.2: `…:L243-L249`) and its ASR / false-abstain dual gate.
