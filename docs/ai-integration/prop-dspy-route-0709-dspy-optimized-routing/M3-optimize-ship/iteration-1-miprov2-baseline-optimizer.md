---
title: "Iteration 1: MIPROv2 Baseline Optimizer"
type: note
permalink: prop-dspy-route-0709/planning/m3-optimize-ship/iteration-1-miprov2-baseline-optimizer
sop-version: 1.3
tags: [planning, milestone-3, iteration]
sizing-rationale: >
  Six issues — within the 4–8 per-iteration target for a solo/small team.
  Three S-rated issues (M3-I1-01 API-drift spike, M3-I1-05 RandomSearch floor
  rung, M3-I1-06 dev-split comparison) sit below the strict PMBOK 8h floor
  cited in sizing-heuristics § 2; this is intentional and consistent across
  the initiative (mirrors M1-I1). Each is a coherent atomic work package
  (a bounded verification spike, a cheap floor-rung compile, a dev-split
  comparison record) that would lose reviewability if merged into the L
  compile. The single L issue (M3-I1-04, the MIPROv2 compile) is within the
  8/80 range — optimizer compiles are dominated by local-model rollout
  wall-clock and are naturally L; no outlier rationale required. Vertical
  slice: the outcome is a MIPROv2-compiled routing program that beats/matches
  the hand-written prompt on the dev split — not a horizontal "optimizer
  plumbing" layer.
---

# Iteration 1: MIPROv2 Baseline Optimizer

**Milestone:** M3 — optimize-ship
**Goal:** A `MIPROv2(auto="light")`-compiled routing program — instructions rewritten + ~4 demos co-tuned, bootstrapped by an Anthropic Haiku teacher for the small models, with a `BootstrapFewShotWithRandomSearch` floor rung as the cheap comparison baseline — is produced against the M2 typed `dspy.Signature` + shared `route_metric`, and **beats-or-matches the hand-written prompt on the dev split**. (Held-out **test** evaluation is deferred to Iteration 2's P5.3 bakeoff so the 40/40/20 held-out split stays untouched.)
**Estimated Effort:** ~2–3 calendar days at solo pace (3×S + 2×M + 1×L; the P5.1 slice of the proposal's P5 3–4d).

## Prerequisites

- **M2 (`tune`) complete.** M3 is blocked-by M2 per the milestone index. Iteration 1 specifically consumes the M2 deliverables from **P4** — the typed `dspy.Signature` (`query`, `surface` → `tool: Literal[...]`, `params: dict`), the shared `route_metric` (P4.2 / D1), and the **dev-only, hash-pinned `dspy`/`litellm` dependency group** (`litellm<=1.82.6`) — and from **P3.1** the `temperature`/`seed` sampling controls threaded through `build_chat_model` (the optimizers run rollouts near temp-0 for reproducible exact-match). It also consumes the M1/P1 versioned corpus (≥200 stratified examples, 40/40/20 split).
- No prior M3 iterations (Iteration 1 is the first M3 iteration).

## Documentation references consulted during planning

- Proposal P5.1 (baseline optimizer — MIPROv2 / D2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L334-L338`
- Proposal P4.2 (typed Signature + shared `route_metric` — the compile target): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L314-L321`
- Proposal architecture (offline optimize lane, dev-only `dspy`+`litellm`, `save_program=False` JSON bake): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L113-L125`
- Proposal P0.2 (subagent roles — the Researcher does DSPy API-drift checks at execution time): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L170-L177`
- Proposal risk rows (small-model unreliability + Haiku teacher; DSPy API drift; demo-drop PR #8093): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L499-L507`
- SOP sizing-heuristics (binding for issue-count + 8/80 evaluation): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/sops/hierarchical-initiative-planning/sizing-heuristics.md`
- Milestone index (M3 dependency on M2 / P4 + P3.1): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/milestone-index.md:L41`

## Proposal anchors

- P5 § Evolutionary optimization bakeoff (parent phase): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L330-L332`
- P5.1 § MIPROv2 (D2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L334-L338`
- P5 § Deliverables: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L387-L391`

## Deferred / non-blocking watch-item

- **OQ-004** (small-model JSON-decode reliability — vLLM guided decoding / Ollama `format` grammar) is **deferred** and **non-blocking** for this iteration. It is a conditional spike, NOT a committed deliverable. It is relevant here only because the MIPROv2 compile targets the smallest spectrum models; the Haiku teacher (M3-I1-03) is itself a primary mitigation. Per the deferred OQ's own frontmatter, this iteration is intentionally **not** listed in `OQ-004.blocks-issues`. Re-raise (promote to active, blocking M3) only if small-model JSON-decode failures prevent the P5 bakeoff from producing a floor-meeting candidate. See `open-questions/deferred/OQ-004-small-model-json-decode-constraints.md`.

## Issues

### M3-I1-01: DSPy optimizer API-drift verification spike

- **Description:** Before any compile, re-verify the DSPy 3.2.x optimizer API surface that the M3 compile issues assume, against the version actually installed by the M2 dev-only group: the `MIPROv2(auto="light")` constructor + `.compile()` signature, the teacher-LM / `teacher_settings` wiring used to bootstrap demos, `BootstrapFewShotWithRandomSearch`, and — feeding Iteration 2 — the `dspy.GEPA` wrapper signature (feedback-metric shape, budget knobs, `reflection_lm`). Record the confirmed-or-drifted API and any required adaptations in a short spike note under the proposal's `spikes/` area. This applies the P0.2 Researcher role + the "DSPy API drift" risk-row mitigation at execution time. Bounded spike (verify + document, no production code). **Acceptance:** a spike note stating, per optimizer (MIPROv2, RandomSearch, GEPA), whether the installed `dspy` matches the proposal's assumed API and what, if anything, must be adapted.
- **Labels:** `research`, `dspy`
- **Effort:** S (1-4 hr)
- **Blocks:** M3-I1-02, M3-I1-04, M3-I2-02
- **Blocked by:** — (the M2 dev-only `dspy`/`litellm` group is a milestone prerequisite, not an issue-level blocker)
- **Open Questions:** —
- **Notes:** Verb-named **spike** — allowed under the sizing § 2 noun-test exception (explicitly deferring a decision; bounded in effort). Cross-iteration: this spike also de-risks the fast-moving GEPA API used in Iteration 2, so it blocks M3-I2-02. Cite proposal P0.2 `...:L170-L177`, risk row "DSPy API drift (GEPA/MIPROv2 move fast)" `...:L506`, and the GEPA research note `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/prop-dspy-route-0709/research-notes/03-gepa-evolutionary-optimizer.md`.

### M3-I1-02: Offline optimizer-run harness

- **Description:** A reusable **offline** harness/module (under the proposal's `spikes/`-adjacent optimize area or the tests eval-optimize area — execution decides) that loads the M2 typed `dspy.Signature` + shared `route_metric` (P4 / D1) and the M1 versioned corpus splits (P1 / T1), points `dspy.LM` at an Ollama rollout target and Anthropic, and provides the shared **compile → `dspy.Evaluate` → persist** scaffolding consumed by the MIPROv2, RandomSearch-floor, and (Iteration 2) GEPA compile issues. Version-stamps each compiled program's metadata. The runtime image is untouched (dev-only lane). **Acceptance:** the harness compiles a trivial program end-to-end and writes a version-stamped JSON artifact + an eval score, re-using the M2 Signature/metric without redefining either.
- **Labels:** `dspy`, `python`
- **Effort:** M (4-8 hr)
- **Blocks:** M3-I1-03, M3-I1-04, M3-I1-05, M3-I2-03
- **Blocked by:** M3-I1-01
- **Open Questions:** —
- **Notes:** The vertical seam shared across all three optimizer tracks — consumes M2/P4 (Signature + `route_metric`) and M1/P1 (corpus). Keeps `dspy`/`litellm` strictly in the offline lane per the architecture diagram `...:L113-L125`. Cite proposal P5 `...:L330-L332`, P4.2 `...:L314-L321`.

### M3-I1-03: Haiku teacher-bootstrapped demo set

- **Description:** Configure **Anthropic Haiku as the DSPy teacher** to bootstrap few-shot demos over the corpus **trainset** for the small target models — a strong teacher produces higher-quality demos than a small model can self-generate (the core mitigation for small-model demo quality). Assert the bootstrapped demo set is non-empty (an early guard against the PR #8093 demo-drop class, long before the P6 bake). Produces the teacher-bootstrapped demo artifact the MIPROv2 compile seeds from. **Acceptance:** a persisted, non-empty demo set bootstrapped via the Haiku teacher over the trainset, each demo validated by `route_metric`.
- **Labels:** `dspy`, `python`
- **Effort:** M (4-8 hr)
- **Blocks:** M3-I1-04
- **Blocked by:** M3-I1-02
- **Open Questions:** —
- **Notes:** Non-blocking watch-item **OQ-004** (small-model JSON-decode reliability) applies here — the Haiku teacher is itself a primary mitigation; intentionally NOT listed in `OQ-004.blocks-issues` (deferred). Cite proposal P5.1 `...:L334-L338` and the small-model-unreliability risk row (Haiku-teacher mitigation) `...:L499`.

### M3-I1-04: MIPROv2(auto="light") compiled routing program

- **Description:** Run `MIPROv2(auto="light")` — instruction rewriting + co-tuning of ~4 demos — against the M2 typed Signature + `route_metric`, seeding bootstrapping from the Haiku-teacher demo set (M3-I1-03) for the small models. Emit a **version-stamped compiled program** (JSON, `save_program=False`) through the M3-I1-02 harness. This is the baseline-optimizer deliverable of P5.1. **Acceptance:** a compiled MIPROv2 program persisted with metadata, scoring ≥ the hand-written prompt's dev-split `route_score`.
- **Labels:** `dspy`, `eval-harness`
- **Effort:** L (1-3 days)
- **Blocks:** M3-I1-06, M3-I2-04
- **Blocked by:** M3-I1-01, M3-I1-02, M3-I1-03
- **Open Questions:** —
- **Notes:** Optimizer compile → **L** is expected (local-model rollouts dominate wall-clock; within the 8/80 range, so no outlier rationale required). Non-blocking watch-item **OQ-004** applies to the smallest spectrum targets — re-raise only if decode failures prevent a floor-meeting candidate. Cite proposal P5.1 (D2) `...:L334-L338`, the `save_program=False` JSON-bake note `...:L122-L125`, and P5 deliverables `...:L387-L391`.

### M3-I1-05: BootstrapFewShotWithRandomSearch floor-rung program

- **Description:** Compile the cheap `BootstrapFewShotWithRandomSearch` floor rung against the same Signature + `route_metric` through the M3-I1-02 harness, as the low-cost comparison baseline for the P5.3 bakeoff (the "floor" that both MIPROv2 and GEPA must beat). Version-stamped. **Acceptance:** a compiled RandomSearch program persisted with a dev-split score, runnable through the same harness as MIPROv2.
- **Labels:** `dspy`, `eval-harness`
- **Effort:** S (1-4 hr)
- **Blocks:** M3-I2-04, M3-I1-06
- **Blocked by:** M3-I1-02
- **Open Questions:** —
- **Notes:** The "cheap floor rung" named in P5.1 `...:L338`. Feeds the three-way held-out bakeoff (MIPROv2 vs GEPA vs RandomSearch) in M3-I2-04.

### M3-I1-06: Dev-split MIPROv2-vs-hand-written comparison

- **Description:** Evaluate the MIPROv2 compiled program (M3-I1-04) against the hand-written prompt and the RandomSearch floor (M3-I1-05) on the **dev** split, recording the comparison (`route_score`, `param_score`, latency) in the eval-results store. This is the iteration's outcome check: the MIPROv2 program beats/matches the hand-written prompt on dev. **Acceptance:** a recorded dev-split comparison table showing MIPROv2 ≥ hand-written on `route_score` (and the RandomSearch floor for context).
- **Labels:** `eval-harness`, `testing`
- **Effort:** S (1-4 hr)
- **Blocks:** —
- **Blocked by:** M3-I1-04, M3-I1-05
- **Open Questions:** —
- **Notes:** Uses the **dev** split only — the 40/40/20 held-out **test** stays untouched until Iteration 2 / P5.3. Cite proposal P1.1 40/40/20 split `...:L184-L191` and the eval-results store `...:L295-L297`.

## Iteration completion criteria

- [ ] All 6 issues closed.
- [ ] M3-I1-01 spike note records the confirmed/drifted DSPy optimizer API for MIPROv2, RandomSearch, and GEPA.
- [ ] The offline optimizer-run harness (M3-I1-02) compiles + evaluates + persists a version-stamped program, re-using the M2 Signature + `route_metric`.
- [ ] A Haiku-teacher-bootstrapped, non-empty demo set exists (M3-I1-03).
- [ ] A version-stamped `MIPROv2(auto="light")` compiled program (M3-I1-04) and a RandomSearch floor-rung program (M3-I1-05) exist.
- [ ] The dev-split comparison (M3-I1-06) shows MIPROv2 ≥ the hand-written prompt on `route_score`.
- [ ] The held-out **test** split has NOT been touched (reserved for Iteration 2 / P5.3).
