---
title: "Iteration 2: Model-Fitness Matrix"
type: note
permalink: prop-grounding-0709/planning/m2-evaluate/iteration-2-model-fitness-matrix
sop-version: 1.3
tags: [planning, milestone-2, iteration]
sizing-rationale: >
  All five issues are sized below the PMBOK 8/80 lower bound (S/M, ~3-7h). This
  is the deliberate initiative-wide scale convention (documented in the sibling
  prop-dspy-route-0709 M1-I1 iteration and mirrored across this tree), NOT
  under-decomposition: the iteration totals ~22h (about one 8/80 work package),
  each issue is a distinct independently-reviewable outcome across the
  runner / quant-metadata / hardware-harness / CI-aggregation / rendered-matrix
  seams (merging would blur those seams and the consume-not-fork boundary
  against the sibling harness), and no issue exceeds the one-third-iteration-
  capacity cap. Hours reflect solo-dev + Claude-assisted execution. Justified
  exception to the section-1 8h floor per sizing-heuristics section-3.
---

# Iteration 2: Model-Fitness Matrix

**Milestone:** M2 — evaluate
**Goal:** A customer-facing model-fitness matrix exists and is reproducible: a thin `matrix_runner.py` that **consumes `prop-dspy-route-0709/P1`** (corpus loader, `route_metric`/`param_score`, CI-floor baseline) — never forks it — scored on the held-out test split only; a quant dimension extended with **Q5_K_M** plus additive quant metadata (`quant_tier`/`params_B`/`size_GB`) on the model cards; a hardware-class dimension with real inference telemetry (tok/s, peak VRAM, cold-vs-warm, p50/p95) and a per-class fit-check; a confidence-interval upgrade to the `--runs` aggregation; and a rendered, CI-annotated matrix with a per-hardware-class recommendation (whitepaper artifact).
**Estimated Effort:** ≈22h (≈3d) — 2×M + 3×S

This iteration realizes proposal `prop-grounding-0709/P4` (Model-fitness matrix). It answers the customer question "which local model should I run on my hardware?" with a reproducible, CI-disclosed table built **on the sibling's harness, not a fork of it**. Routing accuracy is **hardware-invariant** (measured once against the P1 test split); latency and VRAM are **per-hardware-class**. This iteration is **parallel-safe with M1 (ground)** — it consumes the *routing* corpus from `prop-dspy-route-0709/P1`, not the grounding corpus — so it depends only on the external sibling P1, not on M1.

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P4 (Model-fitness matrix): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L320-L362`
- Parallel-safe-with-A1 + consume-not-fork constraint: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L322` and `:L160-L161`
- Sibling P1 interface (corpus store / `route_metric` / CI floor) — the harness this iteration consumes: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/M1-measure/iteration-1-eval-corpus-and-scoring.md`
- Existing quant sweep (`QUANT_MODELS`, q3/q4/q6/q8/fp16 via Ollama tags + auto-pull): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L133-L142`
- Ollama lifecycle helpers to reuse (`unload_all_ollama_models`, `ensure_model_pulled`, `warmup_model`): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L145-L263`
- `OLLAMA_URL` already parameterized (same corpus per hardware class): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L580`
- `results.jsonl` append pattern: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L672-L689`
- Fail-soft skip to extend into "N/A — exceeds class budget": `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L609-L639`
- `--runs` mean+range aggregation to upgrade to a CI: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L760-L770`
- `ModelDef.__slots__` (quant metadata absent — additive extension target): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/models/catalog.py:L40-L42`

## Prerequisites

- **`prop-dspy-route-0709/P1` (external, cross-proposal)** — the corpus store, `route_metric`/`param_score`, and CI-floor baseline the matrix runner imports. **Consume, never fork.** This is the only hard prerequisite; sequence M2 after the sibling's M1 (which produces P1) executes.
- **No M1 dependency** — parallel-safe with the grounding milestone (the matrix scores routing accuracy on the sibling's routing corpus, not grounding retrieval).
- **OQ triage:** **OQ-005** (matrix-runner home + VRAM/tok-s telemetry source + CPU-only RAM substitute) blocks `M2-I2-01` (runner home) and `M2-I2-03` (telemetry source + CPU substitute). Resolve (or record a risk-acceptance override) before those issues execute.

## Issues

### M2-I2-01: `matrix_runner.py` on the P1 harness

- **Description:** A **thin** `matrix_runner.py` that imports the `prop-dspy-route-0709/P1` corpus loader + `route_metric`/`param_score` + CI-floor baseline, and reuses the existing Ollama lifecycle helpers (`ensure_model_pulled`, `unload_all_ollama_models`, `warmup_model`) and the `results.jsonl` append pattern. Score on the **held-out test split only**, for defensibility. **No fork** of the corpus or the scorer — the runner is a new orchestration surface *around* the sibling harness, importing its primitives. Implements `prop-grounding-0709/P4.1`.
- **Labels:** eval, model-fitness, python
- **Effort:** M (4-6h)
- **Blocks:** M2-I2-02, M2-I2-03, M2-I2-04
- **Blocked by:** OQ-005
- **Open Questions:** OQ-005
- **Notes:** **Blocked by `prop-dspy-route-0709/P1` (external, cross-proposal)** — the loader/`route_metric`/CI-floor it imports. OQ-005 sub-decision (a) "runner home" resolves here: thin `matrix_runner.py` (leaning) vs extending `benchmark_models.py` in place — the thin runner keeps the CLI-baseline JSONL comparable. Held-out-split + no-fork requirement: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L324-L332`. Lifecycle helpers + append pattern to reuse: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L145-L263` and `:L672-L689`.

### M2-I2-02: Quant metadata on model cards + Q5_K_M in the sweep

- **Description:** Add **Q5_K_M** to the quant dimension (Q4→Q5 is where structured-output quality recovers) and anchor cells to fp16; the existing `QUANT_MODELS` already sweeps q3/q4/q6/q8/fp16 via Ollama tags + auto-pull. Derive quant metadata (`quant_tier` / `params_B` / `size_GB`) — **absent** from `ModelDef.__slots__` today — from the Ollama tag + `/api/show`, and add it to the model cards **additively, optionally, backward-compatible** with the ~28 `*.yml` cards and the `prop-langgraph-0513` loader (mirrors the sibling's `temperature`/`seed` addition). Implements the quant half of `prop-grounding-0709/P4.2`.
- **Labels:** model-fitness, llm, python, configuration
- **Effort:** S (3-4h)
- **Blocks:** M2-I2-05
- **Blocked by:** M2-I2-01
- **Open Questions:** none
- **Notes:** `QUANT_MODELS` sweep verified at `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L133-L142` (no Q5_K_M present). Quant metadata absent from `ModelDef.__slots__`: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/models/catalog.py:L40-L42`. Additive/backward-compatible mandate (mirrors sibling `temperature`/`seed`): proposal cross-cutting model-card row `…grounding-telemetry-fitness-07-09-2026.md:L164`; P4.2 anchor `…grounding-telemetry-fitness-07-09-2026.md:L333-L346`.

### M2-I2-03: Hardware-class harness (tok/s, VRAM, cold/warm, percentiles) + fit-check

- **Description:** Add a `hardware_class` dimension — `OLLAMA_URL` is already parameterized so the same corpus runs per class — and capture **real inference telemetry**: tok/s (Ollama `eval_count`/`eval_duration`), peak VRAM (`/api/ps`, or NVML/`nvidia-smi`), cold-vs-warm (the warmup load time is currently measured then discarded — surface it), and p50/p95 latency. Routing accuracy is **hardware-invariant**; latency/VRAM are **per-class**. Cells exceeding a class VRAM budget render **"N/A — exceeds class budget"** (extend the existing fail-soft skip). For CPU-only classes with no VRAM, substitute a peak RSS/RAM-delta metric. Implements the hardware half of `prop-grounding-0709/P4.2`.
- **Labels:** model-fitness, python, testing
- **Effort:** M (5-7h)
- **Blocks:** M2-I2-05
- **Blocked by:** M2-I2-01
- **Open Questions:** OQ-005
- **Notes:** OQ-005 sub-decisions (b) telemetry source (Ollama `/api/generate`+`/api/ps`, leaning, vs external NVML/`nvidia-smi`) and (c) CPU-only substitute (peak RSS/RAM delta, leaning) resolve here. `OLLAMA_URL` parameterization: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L580`. Warmup measured-then-discarded (source of cold/warm): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L248-L263`. Fail-soft skip to extend into "N/A — exceeds class budget": `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L609-L639`. P4.2 anchor: `…grounding-telemetry-fitness-07-09-2026.md:L333-L346`.

### M2-I2-04: Confidence-interval upgrade to the `--runs` aggregation

- **Description:** Upgrade the existing `--runs` mean+range aggregation to a proper **confidence interval** (bootstrap or t-CI over the per-run scores) — this is the credibility backbone that lets every matrix cell be reported as `route_score ± CI`. Keep the mean+range output available for the legacy CLI baseline comparability; add the CI as the disclosed figure the matrix consumes. Implements the statistical half of `prop-grounding-0709/P4.3`.
- **Labels:** model-fitness, eval, python
- **Effort:** S (3-4h)
- **Blocks:** M2-I2-05
- **Blocked by:** M2-I2-01
- **Open Questions:** none
- **Notes:** Existing `--runs` mean+range to upgrade: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L760-L770`. "Upgrade the existing `--runs` mean+range to a confidence interval — the credibility backbone" per proposal P4.3: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L347-L356`. Split from M2-I2-05 because the statistical method (CI over runs) is a distinct, independently-testable seam from the rendering/recommendation logic.

### M2-I2-05: Rendered CI-annotated matrix + per-class recommendation

- **Description:** Render the whitepaper artifact: each cell = `route_score ± CI`, `param_score`, p50/p95, tok/s, peak VRAM, fits-class. "Recommended model per hardware class" = argmax `route_score` subject to fits-in-class + latency budget, with the runner-up named. Whitepaper shape: methodology (corpus version, quant-tag/hardware/engine disclosure, N runs, seed), per-class recommendation, full matrix appendix, reproducibility statement. Note the refresh cadence: quarterly + event-driven (corpus bump / new card / `prop-dspy-route-0709/P6` DSPy-baked prompt). Implements the rendering half of `prop-grounding-0709/P4.3`.
- **Labels:** model-fitness, documentation, eval
- **Effort:** S (3-4h)
- **Blocks:** none
- **Blocked by:** M2-I2-02, M2-I2-03, M2-I2-04
- **Open Questions:** none
- **Notes:** Consumes the quant dims (M2-I2-02), the hardware telemetry (M2-I2-03), and the CI (M2-I2-04) — the aggregation point of the matrix. Success criterion 3 (published matrix with disclosed CIs + per-class recommendation, reproducible from the versioned P1 corpus): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L483-L485`. Whitepaper shape + refresh cadence: `…grounding-telemetry-fitness-07-09-2026.md:L347-L356`.

## Sizing note

Five issues (target 6–10; slightly under, justified per frontmatter `sizing-rationale` — the P4 deliverable set is four items, decomposed to five clean vertical seams by splitting the P4.3 statistical-method seam from the rendering seam). All S/M under the initiative-wide sub-8h convention. Iteration name is an outcome (a published fitness matrix), not an architectural layer — vertical-slice compliant. Issue names are outcomes (runner, quant metadata, hardware harness, CI aggregation, rendered matrix) — noun-test compliant. 100%-rule coverage of P4: runner (01) + quant (02) + hardware (03) + CI (04) + rendered matrix (05), matching all four P4 deliverables (P4.3 split across 04+05) with no gaps or overlaps.
