---
title: "Iteration 2: CI Floor Gate and Adversarial Suite"
type: note
permalink: prop-dspy-route-0709/planning/m1-measure/iteration-2-ci-floor-gate-and-adversarial
sop-version: 1.3
tags: [planning, milestone-1, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-8h). This is a
  deliberate initiative-wide scale convention (documented in the M3-I1 iteration
  and the sibling prop-langgraph-0513 tree), NOT under-decomposition: the
  iteration totals ~25h (about one 8/80 work package), each issue is a distinct
  independently-reviewable outcome across the scoring-runner / accuracy-gate / baseline / adversarial-gate / CI-job boundaries (merging would blur those seams),
  and no issue exceeds the one-third-iteration-capacity cap. Hours reflect
  solo-dev + Claude-assisted execution. Justified exception to the section-1 8h
  floor per sizing-heuristics section-3.
---

# Iteration 2: CI Floor Gate and Adversarial Suite

**Milestone:** M1 — measure
**Goal:** A CI job fails a merge on routing-accuracy regression — including adversarial refusal — by scoring the Iteration-1 corpus through the compiled graph's `safety_single` path against a committed baseline and gating on both an accuracy FLOOR and the adversarial attack-success-rate / false-abstain-rate.
**Estimated Effort:** ≈25h (≈3d) — 4×M + 1×S

This iteration realizes proposal `prop-dspy-route-0709/P1.2` (T2, assertion-bearing CI floor gate) and `prop-dspy-route-0709/P2.2` (T5, adversarial / injection suite). It **extends** the ADR-007 P7.1 acceptance gate (`docs/adr/007-langgraph-orchestrator.md:354`), it does not replace it. The scoring engine, accuracy gate, and adversarial gate are built on the corpus + `param_score` shipped in Iteration 1.

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P1.2 (T2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L193-L201`
- Proposal P2.2 (T5): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L243-L249`
- ADR-007 P7.1 acceptance gate this extends: `github.inl.gov:SMART/malcolm@4290f3e9:docs/adr/007-langgraph-orchestrator.md:L354`
- `safety_single` / `with_structured_output` decision path: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L613`
- `_SAFETY_SUFFIX` exercised by the adversarial suite: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L125`

## Prerequisites

- **Iteration 1** — requires the versioned corpus (`M1-I1-03` core + `M1-I1-04` adversarial stratum) and the shared `param_score` scorer (`M1-I1-05`). The scoring runner (`M1-I2-01`) imports both.
- **Note (cross-milestone, non-blocking):** final `temp≈0 + seed` reproducibility is *hardened* by M2 / P3.1 sampling controls (adds `temperature`/`seed` to `ModelDef` + `build_chat_model`). M1's gate must not depend on M2; it relies on the N-run median + `failure_score`/`max_errors` semantics (built in `M1-I2-01`) as its nondeterminism tolerance, using whatever sampling the current factory already applies. Surfaced as a known sequencing risk, not an OQ.

## Issues

### M1-I2-01: Deterministic corpus scoring runner

- **Description:** Build the reusable scoring engine that runs the corpus through the compiled graph's `safety_single` path and produces `route_score` + `param_score` (reusing the shared scorer from `M1-I1-05`). Implement the LLM-nondeterminism tolerance the gate needs: **N-run median**, and `failure_score` / `max_errors` semantics, at `temp≈0 + seed` on a best-effort basis. Both the accuracy gate and the adversarial gate consume this runner, so it is factored out first. Realizes the reproducibility mechanics of `prop-dspy-route-0709/P1.2`.
- **Labels:** eval-harness, python, testing
- **Effort:** M (6–8h)
- **Blocks:** M1-I2-02, M1-I2-03, M1-I2-04
- **Blocked by:** (cross-iteration) M1-I1-03, M1-I1-05
- **Open Questions:** none
- **Notes:** Scores through `safety_single` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L613`), not a stub — this is the first collected test that exercises real intent accuracy (the hermetic suite stubs the LLM). Nondeterminism-tolerance requirement: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L199-L201`. See the M2/P3.1 sampling-controls sequencing note in Prerequisites.

### M1-I2-02: Routing-accuracy CI floor gate (`test_routing_accuracy.py`)

- **Description:** Add `api/project/ai/tests/test_routing_accuracy.py` (markers `eval` / `live_llm`) that scores the corpus via the `M1-I2-01` runner and `assert score >= FLOOR` against the committed baseline (`M1-I2-03`), run against one small local model + the Haiku fallback. This is the assertion that fails a merge on routing regression. Implements the gate itself for `prop-dspy-route-0709/P1.2` (T2).
- **Labels:** eval-harness, testing, routing
- **Effort:** M (4–6h)
- **Blocks:** M1-I2-05
- **Blocked by:** M1-I2-01, M1-I2-03
- **Open Questions:** none
- **Notes:** Extends, does not replace, the ADR-007 P7.1 gate (`github.inl.gov:SMART/malcolm@4290f3e9:docs/adr/007-langgraph-orchestrator.md:L354`). Success criterion 1 (a deliberately-introduced prompt regression fails this gate): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L511`.

### M1-I2-03: Committed accuracy baseline and FLOOR calibration

- **Description:** Produce the committed baseline JSON by running the `M1-I2-01` runner over the current hand-written prompt path across the CI model(s), calibrate the `FLOOR` with margin for the observed N-run-median variance, and define the baseline-diff mechanism the gate reports against. The committed baseline + FLOOR are distinct, provenance-bearing artifacts (versioned so future re-baselines are auditable). Realizes the "committed baseline" requirement of `prop-dspy-route-0709/P1.2`.
- **Labels:** eval-harness, testing, configuration
- **Effort:** S (2–4h)
- **Blocks:** M1-I2-02
- **Blocked by:** M1-I2-01
- **Open Questions:** none
- **Notes:** FLOOR must absorb LLM nondeterminism (commit a baseline JSON and diff): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L505`. Baseline is the reference the ADR-007 10/14→3/14 class of regression is measured against.

### M1-I2-04: Adversarial refusal CI gate (`test_routing_adversarial.py`)

- **Description:** Add `api/project/ai/tests/test_routing_adversarial.py` (markers `eval` / `live_llm`) that scores the adversarial-`unknown` stratum through the `M1-I2-01` runner and gates on **both** attack-success-rate (injection / off-topic / SQLi-shaped must route to `unknown`) **and** false-abstain-rate (benign inputs must still route) — minimizing one inflates the other, so both are asserted. Exercises `_SAFETY_SUFFIX`. Implements `prop-dspy-route-0709/P2.2` (T5).
- **Labels:** eval-harness, testing, security, routing
- **Effort:** M (4–6h)
- **Blocked by:** M1-I2-01, (cross-iteration) M1-I1-04
- **Blocks:** M1-I2-05
- **Open Questions:** none
- **Notes:** Both-sided gate is the core requirement — `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L246-L249`. Exercises `_SAFETY_SUFFIX` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L125`). Success criterion 4 (abstention lowers false routes without inflating benign false-abstain): `…dspy-optimized-routing-07-09-2026.md:L514`.

### M1-I2-05: CI merge-gate job wiring

- **Description:** Wire the CI pipeline job that runs both `eval`/`live_llm`-marked suites (accuracy + adversarial), provisions one small local model + the Haiku fallback, and **fails the merge** on regression below the committed baseline or on an adversarial-gate breach. Extends (not replaces) the ADR-007 P7.1 acceptance gate. This is the iteration's headline outcome: "a CI job fails a merge on routing-accuracy regression, including adversarial refusal." Realizes the CI-integration half of `prop-dspy-route-0709/P1.2` + `P2.2`.
- **Labels:** infrastructure, testing, eval-harness
- **Effort:** M (4–6h)
- **Blocks:** none
- **Blocked by:** M1-I2-02, M1-I2-04
- **Open Questions:** none
- **Notes:** `live_llm` marker means CI must provision model access (small local + Haiku) — an infra concern distinct from writing the assertions. Extends the ADR-007 P7.1 gate: `github.inl.gov:SMART/malcolm@4290f3e9:docs/adr/007-langgraph-orchestrator.md:L354`. Proposal deliverable: `…dspy-optimized-routing-07-09-2026.md:L211`.
