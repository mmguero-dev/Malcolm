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
  iteration totals ~28h across 6 issues (about one 8/80 work package; still within
  the 4–8 issues-per-iteration target), each issue is a distinct
  independently-reviewable outcome across the agreement-signal / logprob-confidence-path / budget-selection / calibration / abstain-decision / precision-recall boundaries (merging would blur those seams),
  and no issue exceeds the one-third-iteration-capacity cap. Hours reflect
  solo-dev + Claude-assisted execution. Justified exception to the section-1 8h
  floor per sizing-heuristics section-3.
---

# Iteration 2: Confidence and Abstention

**Milestone:** M2 — tune
**Goal:** Low-confidence routing decisions abstain to `unknown` or escalate to the fallback model, driven by the **OQ-005 Hybrid signal** — token logprobs where a model/build reliably surfaces them, N-sample self-consistency agreement as the fallback, a per-model/build reliability-detection step selecting the path — calibrated on held-out data across both paths, with precision/recall reported per signal path on the vague + adversarial strata. The decision is made in routing code, not by prompting.
**Estimated Effort:** ~27–29h (≈3–4 days) — 2×S + 4×M

**OQ resolution (2026-07-09):** This iteration was augmented for the **OQ-005 Hybrid (Option C)** resolution — use token logprobs where reliably surfaced, with N-sample self-consistency agreement as the fallback, and a per-model/build reliability-detection step selecting the path (adds **M2-I2-06**). The abstain/escalate decision stays in routing code. The original iteration was shaped for the self-consistency-only path (Option A); this augmentation adds the logprob leg without disturbing the existing vertical slice.

## Prerequisites

- **M1 (measure) complete.** Needs the corpus's held-out dev/test split (40/40/20) for threshold calibration and the **vague + adversarial strata** for precision/recall (proposal P1.1 / P2.2). M2 is blocked-by M1 overall.
- **M2-I1 complete** (specifically **M2-I1-02**). N-sample self-consistency draws varied samples and therefore requires the factory sampling controls (temperature) landed in iteration 1.
- **OQ-005 resolved 2026-07-09 → Hybrid (Option C)** — logprobs-where-reliable + N-sample self-consistency fallback, with a per-model/build reliability-detection step selecting the path. **Satisfied**, not an open gate: this iteration is shaped accordingly (M2-I2-01 self-consistency fallback + M2-I2-06 logprob path). See per-issue Open Questions / Notes for the historical driver record.

## Issues

### M2-I2-01: N-sample self-consistency agreement signal

- **Description:** Add an N-sample self-consistency agreement signal for the tool-selection decision: sample the router N times and use inter-sample agreement as the confidence proxy. This is explicitly **not** verbalized confidence (saturates on small models) and **not** Ollama logprobs (unreliable over the OpenAI-compat endpoint) (proposal P3.2/R2, Goal 4). Emit the agreement score for downstream calibration and the abstain/escalate decision.
- **Labels:** python, routing, llm, research
- **Effort:** M (5h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I2-02, M2-I2-03, M2-I2-04, M2-I2-05, M2-I2-06
- **Blocked by:** M2-I1-02
- **Open Questions:** **OQ-005 (resolved 2026-07-09 → Hybrid)** — the driver for this issue: the signal source was decided as Hybrid (Option C), and this issue implements the self-consistency leg (the fallback path; the logprob leg is M2-I2-06).
- **Notes:** Proposal P3.2 (R2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`; Goal 4: `…:L86-L87`. Sampling depends on iteration-1 temperature control (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/config/models/factory.py:L30`). Signal is consumed at the `with_structured_output(ToolSelection)` decision point in `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L613`.

### M2-I2-02: N-sample budget + latency trade-off selection

- **Description:** Choose N (number of self-consistency samples) against the N× per-decision inference cost and latency, measured against the near-temp-0 reproducibility goal from M2-I1-04. Deliverable is the selected N and its recorded latency budget (proposal P3.2/R2; OQ-005 lists "N× inference cost" and "latency impact must be measured against the near-temp-0 reproducibility goal" as the explicit cons of the self-consistency option). Only applicable if OQ-005 resolves to self-consistency (Option A) or hybrid (Option C); moot under a pure-logprobs resolution (Option B).
- **Labels:** testing, routing, llm
- **Effort:** S (3h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I2-03
- **Blocked by:** M2-I2-01
- **Open Questions:** **OQ-005 (resolved 2026-07-09 → Hybrid)** — the driver for this issue: it is retained because the Hybrid resolution keeps the self-consistency path (a pure-logprobs resolution would have dropped it).
- **Notes:** Proposal P3.2 (R2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`. OQ-005 cons list (N× cost, latency vs near-temp-0): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/open-questions/OQ-005-confidence-signal-source.md`. Depends on M2-I1-04's near-temp-0 baseline for the reproducibility comparison.

### M2-I2-03: Held-out agreement-threshold calibration

- **Description:** Calibrate the abstention threshold(s) on the **held-out** set (M1 corpus dev/test split) for **both signal paths** — the logprob-confidence threshold (M2-I2-06) AND the self-consistency-agreement operating point (M2-I2-01) — each trading false routes against false abstains, producing the calibrated thresholds and their calibration curves/evidence (proposal P3.2/R2, Goal 4: "calibrated on held-out data"). No threshold is hand-picked from the train split.
- **Labels:** testing, eval-harness, routing
- **Effort:** M (5-7h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I2-04
- **Blocked by:** M2-I2-01, M2-I2-02, M2-I2-06
- **Open Questions:** —
- **Notes:** Proposal P3.2 (R2) + Goal 4: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`, `…:L86-L87`. Uses the M1 40/40/20 held-out split (proposal P1.1: `…:L184-L191`).

### M2-I2-04: Abstain-to-`unknown` / escalate-to-fallback decision in routing code

- **Description:** Implement the below-threshold behavior **in routing code, not by prompting**: a low-confidence tool pick routes to `unknown` (abstain) or escalates to the fallback model (proposal P3.2/R2, Goal 4). The escalate path must preserve the `fallback_chain` / `_invoke_with_fallback_chain` contract owned by `prop-langgraph-0513` (no node-topology change). This is the core behavioral change that makes confidence actionable.
- **Labels:** python, routing
- **Effort:** M (5h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I2-05
- **Blocked by:** M2-I2-03, M2-I2-06
- **Open Questions:** —
- **Notes:** Proposal P3.2 (R2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`; "decided in routing code (not by prompting)" — Goal 4 `…:L86-L87`. Decision point + fallback contract: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L613`; `_invoke_with_fallback_chain` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L227`, per proposal P7 note) must be preserved, not restructured (proposal "What this is not" — substrate owned by sibling: `…:L44-L52`).

### M2-I2-05: Precision/recall evaluation on the vague + adversarial strata

- **Description:** Score the abstention path's precision/recall on the **vague + adversarial** corpus strata (proposal P3.2/R2: "Score precision/recall on the vague + adversarial strata"). Reuse the M1 adversarial-suite scoring machinery (P2.2) and gate so abstention lowers false routes on vague/adversarial inputs without inflating benign false-abstain beyond budget (success-criterion 4). Report precision/recall **per signal path** — the logprob-confidence path, the self-consistency path, and the hybrid selector (M2-I2-06) that chooses between them — so the reliability-detection decision is itself evaluable. Deliverable is the precision/recall report in the eval-results store.
- **Labels:** testing, eval-harness, routing, security
- **Effort:** S (4h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** — (evidence feeds the M3 CI floor gate + roadmap A3)
- **Blocked by:** M2-I2-04, **M1 (corpus vague + adversarial strata — milestone prereq)**
- **Open Questions:** —
- **Notes:** Proposal P3.2 (R2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`; success-criterion 4 (abstention without inflating benign false-abstain): `…:L514`. Reuses the M1 adversarial suite (P2.2: `…:L243-L249`) and its ASR / false-abstain dual gate.

### M2-I2-06: Logprob-reliability detection and logprob confidence path

- **Description:** A per-model/build detection step that determines whether token **logprobs are reliably surfaced** for the active provider/build (Ollama over the OpenAI-compat endpoint is the known-unreliable case), using LiteLLM `get_supported_openai_params`-style capability probing where applicable, plus a **logprob-based confidence signal** used when logprobs are reliable — falling back to the **M2-I2-01** N-sample self-consistency signal otherwise. This is the logprob leg of the OQ-005 **Hybrid (Option C)** resolution; the reliability detector is the path selector. The abstain/escalate decision itself stays in routing code (M2-I2-04), consuming whichever signal is active.
- **Labels:** python, routing, llm, research
- **Effort:** M (5-7h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I2-03, M2-I2-04
- **Blocked by:** M2-I2-01
- **Open Questions:** — (OQ-005 is now **resolved** — Hybrid / Option C; it drives this issue, see Notes.)
- **Notes:** Driver is the **OQ-005 Hybrid (Option C)** resolution (2026-07-09): logprobs where reliably surfaced, N-sample self-consistency agreement as the fallback, reliability detection per model/build selecting the path; the abstain/escalate decision stays in routing code. Proposal `prop-dspy-route-0709/P3.2` (R2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L278-L284`. OQ-005 resolution: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/open-questions/OQ-005-confidence-signal-source.md`. Falls back to the M2-I2-01 self-consistency signal (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L613`); consumed by M2-I2-03 (calibration of both paths) and M2-I2-04 (abstain/escalate on the active signal).
