---
title: "Iteration 2: GEPA Evolutionary Track and Bakeoff"
type: note
permalink: prop-dspy-route-0709/planning/m3-optimize-ship/iteration-2-gepa-evolutionary-and-bakeoff
sop-version: 1.3
tags: [planning, milestone-3, iteration]
sizing-rationale: >
  Five issues — within the 4–8 per-iteration target for a solo/small team.
  The single S-rated issue (M3-I2-05, bakeoff selection + comparison record)
  sits below the strict PMBOK 8h floor cited in sizing-heuristics § 2; this is
  intentional and consistent across the initiative (mirrors M1-I1). It is a
  bounded decide-and-record work package that resolves OQ-002 from the held-out
  matrix and must stay distinct from the evaluation run (M3-I2-04) that
  produces its inputs — merging them would blur the "measure vs decide" seam.
  The single L issue (M3-I2-03, the GEPA compile) is within the 8/80 range —
  reflective rollouts + reflection-LM calls dominate wall-clock and are
  naturally L; no outlier rationale required. Vertical slice: the outcome is a
  run GEPA evolutionary track plus a data-selected winning optimizer on the
  held-out test — not a horizontal "metric layer / optimizer layer" split.
---

# Iteration 2: GEPA Evolutionary Track and Bakeoff

**Milestone:** M3 — optimize-ship
**Goal:** The **evolutionary GEPA track runs** — `dspy.GEPA` with a diagnostic feedback-metric, a decoupled Haiku/Sonnet `reflection_lm` optimizing a small Ollama target over a Pareto frontier under a single budget knob — and a **winning optimizer is selected on the held-out test** split across ≥3 spectrum models by `route_score` (tie-break param + latency), with the full comparison recorded as the evidence for the optimizer choice. This selection **resolves OQ-002**.
**Estimated Effort:** ~2.5–3.5 calendar days at solo pace (3×M + 1×L + 1×S; the P5.2 + P5.3 slice of the proposal's P5 3–4d).

## Prerequisites

- **M3-I1 (`miprov2-baseline-optimizer`) complete.** Iteration 2 consumes the Iteration 1 deliverables: the offline optimizer-run harness (M3-I1-02), the MIPROv2 compiled program (M3-I1-04) and RandomSearch floor-rung program (M3-I1-05) that the bakeoff evaluates against GEPA, and the confirmed GEPA API surface from the M3-I1-01 drift spike.
- Transitively: **M2 (`tune`) complete** — the shared `route_metric` (P4 / D1) that M3-I2-01 extends, plus the P3.1 sampling controls and the dev-only `dspy`/`litellm` group.

## Documentation references consulted during planning

- Proposal P5.2 (evolutionary track — GEPA / D2-evo): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L340-L378`
- Proposal P5.3 (bakeoff + selection): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L380-L385`
- Companion GEPA research note (grounding: API, feedback-metric shape, one-budget-knob rule, wrapper-vs-standalone, reflection-LM decoupling): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/prop-dspy-route-0709/research-notes/03-gepa-evolutionary-optimizer.md`
- Proposal Success criterion 3 (matches-or-beats on held-out test across ≥3 spectrum models): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L513`
- OQ-002 (default optimizer — MIPROv2 vs GEPA; contingent/data-driven, resolved by the P5.3 bakeoff): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/open-questions/OQ-002-default-optimizer-miprov2-vs-gepa.md`
- SOP sizing-heuristics (binding for issue-count + 8/80 evaluation): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/sops/hierarchical-initiative-planning/sizing-heuristics.md`

## Proposal anchors

- P5.2 § GEPA feedback-metric signature + worked feedback example: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L353-L361`
- P5.2 § GEPA config notes (decoupled `reflection_lm`, exactly-one budget knob, `pareto`, `dspy.GEPA` wrapper): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L363-L371`
- P5.2 § evolutionary optimize → evaluate → gate loop: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L373-L378`
- P5.3 § bakeoff + selection (held-out test, ≥3 models, tie-break param + latency): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L380-L385`

## Deferred / non-blocking watch-item

- **OQ-004** (small-model JSON-decode reliability) remains **deferred** and **non-blocking**. It is relevant to M3-I2-03 (GEPA compiling against a small Ollama rollout target) but is intentionally NOT listed in `OQ-004.blocks-issues` (deferred). Re-raise only if small-model JSON-decode failures prevent the GEPA track from producing a floor-meeting candidate. See `open-questions/deferred/OQ-004-small-model-json-decode-constraints.md`.

## Issues

### M3-I2-01: GEPA feedback-metric

- **Description:** Extend the shared `route_metric` (M2 / P4 / D1) to the GEPA feedback signature `metric(gold, pred, trace, pred_name, pred_trace) -> dspy.Prediction(score, feedback)`. The `feedback` string must be **specific, diagnostic, and actionable** — name the predicted-vs-expected tool, the category/stratum, and *why* the prediction is wrong — reusing the rich per-example signals the M1 eval harness already emits (near-miss confusion, attack-success vs false-abstain). Preserve the existing `route_metric(example, pred, trace)` float-when-`trace is None` / bool-when-bootstrapping behavior so `dspy.Evaluate` and the Iteration 1 MIPROv2 path are unaffected. **Acceptance:** the metric returns a `dspy.Prediction(score, feedback)` with a populated diagnostic feedback string on a set of seeded failure cases (including an adversarial prompt-injection example matching the proposal's worked example), and the legacy float/bool path is verified unchanged.
- **Labels:** `dspy`, `eval-harness`
- **Effort:** M (4-8 hr)
- **Blocks:** M3-I2-02
- **Blocked by:** — (extends the M2/P4 `route_metric`; M3-I1 is the iteration prerequisite)
- **Open Questions:** —
- **Notes:** Feedback quality is GEPA's dominant lever (research note). The near-miss / attack-success / false-abstain feedstock is produced by the M1/P2 adversarial suite (T5). Cite proposal P5.2 feedback-metric + worked example `...:L353-L361` and the GEPA research note `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/prop-dspy-route-0709/research-notes/03-gepa-evolutionary-optimizer.md`.

### M3-I2-02: Decoupled GEPA optimizer configuration

- **Description:** Configure `dspy.GEPA` — using the **DSPy wrapper** (`gepa[dspy]`, which gives metric/trace integration for free), NOT the standalone `gepa` PyPI package — with the **reflection LM decoupled from the target**: `reflection_lm` = Anthropic Haiku/Sonnet (strong model; DSPy default `temperature=1.0`, large `max_tokens`) while the small Ollama model is the rollout target. Set **exactly one** budget knob (`auto='light'` *or* `max_full_evals` *or* `max_metric_calls` — passing more than one errors) and `candidate_selection_strategy='pareto'`. Package this as a configured-optimizer factory plus a guard test asserting that supplying two budget knobs raises. **Acceptance:** a factory returning a valid `dspy.GEPA` wired to the M3-I2-01 feedback-metric and a decoupled reflection LM, plus a passing guard test for the one-budget-knob rule and an assertion that the `dspy.GEPA` wrapper (not standalone `gepa`) is the import path.
- **Labels:** `dspy`, `python`
- **Effort:** M (4-8 hr)
- **Blocks:** M3-I2-03
- **Blocked by:** M3-I2-01, M3-I1-01
- **Open Questions:** —
- **Notes:** The one-budget-knob rule, wrapper-not-standalone, and the `reflection_prompt_template`-now-raises gotcha are captured in the GEPA research note and P5.2 config notes `...:L363-L371`. Reflection-LM token cost can dominate — budget accordingly. Blocked-by M3-I1-01 because that spike confirms the exact `dspy.GEPA` constructor signature.

### M3-I2-03: GEPA-compiled routing program

- **Description:** Run the configured `dspy.GEPA` (M3-I2-02) against the M2 trainset using the feedback-metric (M3-I2-01) through the Iteration 1 optimizer harness (M3-I1-02) — optimizing the small Ollama rollout target while the decoupled reflection LM reads trajectories + textual feedback, diagnoses failures, and evolves candidates over the Pareto frontier. Emit a **version-stamped compiled program** (JSON, `save_program=False`). **Acceptance:** a compiled GEPA program persisted with metadata, produced within the single declared budget, scoring ≥ the RandomSearch floor (M3-I1-05) on the dev split.
- **Labels:** `dspy`, `eval-harness`
- **Effort:** L (1-3 days)
- **Blocks:** M3-I2-04
- **Blocked by:** M3-I2-02, M3-I1-02
- **Open Questions:** —
- **Notes:** Optimizer compile → **L** is expected (reflective rollouts + reflection-LM calls dominate wall-clock; within the 8/80 range, no outlier rationale required). Non-blocking watch-item **OQ-004** applies to the small Ollama target — re-raise only if decode failures prevent a floor-meeting candidate. Cite proposal P5.2 (D2-evo) `...:L340-L378` and the optimize → evaluate → gate loop `...:L373-L378`.

### M3-I2-04: Spectrum-model held-out bakeoff evaluation

- **Description:** Evaluate all three tracks — MIPROv2 (M3-I1-04), GEPA (M3-I2-03), and the RandomSearch floor (M3-I1-05) — on the **held-out test** split across **≥3 spectrum models**, reporting the same per-stratum strata (per-category accuracy, near-miss rate, adversarial attack-success, false-abstain). This is the P5.3 bakeoff measurement; the held-out test split is touched for the first time here. **Acceptance:** a per-model × per-optimizer held-out-test results matrix (`route_score`, `param_score`, latency, adversarial ASR / false-abstain) recorded in the eval-results store.
- **Labels:** `eval-harness`, `testing`
- **Effort:** M (4-8 hr)
- **Blocks:** M3-I2-05
- **Blocked by:** M3-I2-03, M3-I1-04, M3-I1-05
- **Open Questions:** —
- **Notes:** First and only use of the held-out **test** split (kept untouched through Iteration 1). This produces the *evidence* that feeds OQ-002; the *decision* is recorded separately in M3-I2-05. Cite proposal P5.3 `...:L380-L385` and Success criterion 3 (matches-or-beats on held-out test across ≥3 models) `...:L513`.

### M3-I2-05: Optimizer bakeoff selection + comparison record

- **Description:** Select the winning optimizer from the M3-I2-04 held-out-test matrix by test-set `route_score` (tie-break on `param_score`, then latency), and record the full comparison + the selection decision in the eval-results store as the evidence for the optimizer choice. **This issue resolves OQ-002** (default optimizer — MIPROv2 vs GEPA): the selected winner is the artifact baked into the production prompt path in Iteration 3. If the spectrum sweep shows no single global winner, record **per-model-size winners** (OQ-002 Option C) rather than forcing one global default. **Acceptance:** a recorded winner (or per-tier winners) with the tie-break trace, and OQ-002 transitioned to `resolved` with the bakeoff report cited.
- **Labels:** `eval-harness`, `research`
- **Effort:** S (1-4 hr)
- **Blocks:** M3-I3-01
- **Blocked by:** M3-I2-04
- **Open Questions:** [[OQ-002-default-optimizer-miprov2-vs-gepa]] — contingent / data-driven; **resolved by this issue** as an output of the P5.3 held-out bakeoff (not a pre-M3 gate).
- **Notes:** OQ-002 is the only OQ blocking M3; it is resolved here **by data, not by planning judgment**. Bidirectional link: `OQ-002.blocks-issues = [M3-I2-05]`. Cite proposal P5.3 selection + tie-break `...:L380-L385`, the OQ-002 file `open-questions/OQ-002-default-optimizer-miprov2-vs-gepa.md`, and the proposal Open Questions default-optimizer leaning (GEPA-if-it-pays-off, MIPROv2-otherwise) `...:L518-L524`.

## Iteration completion criteria

- [ ] All 5 issues closed.
- [ ] `route_metric` extended to the GEPA `dspy.Prediction(score, feedback)` signature with diagnostic feedback, legacy float/bool path unchanged (M3-I2-01).
- [ ] A `dspy.GEPA` configured with a decoupled reflection LM + a single budget knob + `pareto` selection, guarded by a two-budget-knobs-raise test (M3-I2-02).
- [ ] A version-stamped GEPA-compiled program produced within budget (M3-I2-03).
- [ ] A held-out-test bakeoff matrix (MIPROv2 vs GEPA vs RandomSearch) across ≥3 spectrum models recorded (M3-I2-04).
- [ ] A winner (or per-tier winners) selected by held-out `route_score` (tie-break param + latency) and the comparison recorded (M3-I2-05).
- [ ] **OQ-002 resolved** with the bakeoff report as evidence.
