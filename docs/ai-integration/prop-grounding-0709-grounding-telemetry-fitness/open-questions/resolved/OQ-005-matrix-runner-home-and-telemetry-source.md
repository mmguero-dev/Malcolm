---
id: OQ-005
title: Matrix runner home + VRAM/tok-s telemetry source + CPU-only RAM substitute
status: resolved
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: rcooley
decider: rcooley
blocks-issues: [M2-I2-01, M2-I2-03]
blocks-milestones: [M2]
tags: [eval, model-fitness, python, open-question]
resolved-date: 2026-07-13
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-005: Matrix runner home + hardware telemetry source

## Context

M2-P4 builds the model-fitness matrix on `prop-dspy-route-0709/P1`. Three coupled
sub-decisions: (a) where the runner lives, (b) where VRAM/tokens-per-sec come from,
(c) the substitute metric for CPU-only classes with no VRAM.

## Options Considered

- **(a) Runner home** — **thin `matrix_runner.py` importing P1's loader + `route_metric`
  + Ollama lifecycle helpers** (leaning) vs. extending `benchmark_models.py` in place.
  The thin runner keeps the CLI-baseline JSONL comparable.
- **(b) Telemetry source** — Ollama `/api/generate` (`eval_count`/`eval_duration`) +
  `/api/ps` (leaning, no extra dep) vs. external NVML/`nvidia-smi` (more precise VRAM).
- **(c) CPU-only substitute** — peak RSS/RAM delta in place of VRAM for laptop/NUC
  CPU-only runs (leaning).

## Investigation Log

- 2026-07-09 (proposal author): raised; leanings as above.
- 2026-07-09 (HIP Phase 3, rcooley): seeded OQ-005, `open`, blocking **M2**.
- 2026-07-13 (HIP Phase 7, rcooley): **resolved — Option A on all three sub-decisions**:
  (a) a thin **`matrix_runner.py`** importing `prop-dspy-route-0709/P1`'s loader +
  `route_metric` + the existing Ollama lifecycle helpers; (b) hardware telemetry from
  **Ollama `/api/generate` (`eval_count`/`eval_duration`) + `/api/ps`**, no extra
  dependency; (c) **peak RSS / RAM-delta** as the VRAM substitute on CPU-only classes.
  Status → `resolved`; file moved to `open-questions/resolved/`; M2-I2-01 and M2-I2-03
  unblocked.

## Resolution

**Decision:** **Option A on all three sub-decisions.**

- **(a) Runner home** — a **thin `matrix_runner.py`** that *imports*
  `prop-dspy-route-0709/P1`'s corpus loader + `route_metric` and the **existing Ollama
  lifecycle helpers** from `benchmark_models.py`. `benchmark_models.py` is **not**
  extended in place.
- **(b) Hardware telemetry source** — **Ollama's own API**: `/api/generate`
  (`eval_count` / `eval_duration` → tokens-per-second) plus **`/api/ps`** (resident
  model size / VRAM occupancy). **No extra dependency** (no NVML, no `nvidia-smi`).
- **(c) CPU-only substitute** — **peak RSS / RAM-delta** stands in for VRAM on
  laptop/NUC CPU-only hardware classes.

**Rationale:**
- **(a)** A thin runner **keeps the CLI-baseline JSONL comparable** — `benchmark_models.py`
  already emits the sweep/averaging baseline (including the 162-run size+quant sweep),
  and mutating it in place would break comparability with results already collected.
  Importing P1's loader and `route_metric` also means the matrix is scored by the *same*
  metric the sibling initiative optimizes against — no second, divergent scorer.
- **(b)** Ollama already reports `eval_count`/`eval_duration` per generation and model
  residency via `/api/ps`, so tok/s and a usable VRAM figure come **free, in-process, with
  zero new dependency**. NVML/`nvidia-smi` would give more precise VRAM but adds a
  host-level dependency that will not exist uniformly across the field hardware classes
  being profiled (and not at all on the CPU-only ones) — precision that the matrix's
  purpose (relative fitness per hardware class) does not require.
- **(c)** CPU-only classes have no VRAM to report at all, so the matrix needs a
  comparable memory-pressure column or those rows are blank. **Peak RSS / RAM-delta** is
  the direct analogue (what the model actually costs the box), is measurable without new
  deps, and keeps the fit-check ("does this model fit this class?") answerable uniformly
  across GPU and CPU-only rows.

**Decided by:** rcooley (2026-07-13, Phase 7).

**Date:** 2026-07-13.

**Impact on issues:**
- **M2-I2-01** (`matrix_runner.py` on the P1 harness) — **unblocked**. Scope is fixed: a
  **thin new module** importing P1's loader + `route_metric` + the existing Ollama
  lifecycle helpers; `benchmark_models.py` is left intact so its CLI-baseline JSONL stays
  comparable.
- **M2-I2-03** (hardware-class harness — tok/s, VRAM, cold/warm, percentiles + fit-check)
  — **unblocked**. Telemetry is sourced from `/api/generate` (`eval_count` /
  `eval_duration`) and `/api/ps`; the **VRAM column falls back to peak RSS / RAM-delta on
  CPU-only classes**, and the fit-check must read whichever column applies to the class.
- **M2-I2-05** (rendered CI-annotated matrix + per-class recommendation) — **clarified**:
  the memory column is VRAM for GPU classes and peak-RSS/RAM-delta for CPU-only classes,
  and must be labeled as such in the rendered matrix so the two are not silently compared.
- **Cross-initiative:** reinforces the existing dependency on `prop-dspy-route-0709/M1`
  (which delivers P1) — M2-I2-01 consumes P1's loader and `route_metric`, so the sibling's
  M1 must land first.

## Notes / Anchored references

- Existing sweeps/averaging to consume: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L133-L142`
- Proposal P4.1–P4.2: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
- Sibling P1 (loader + `route_metric` + CI floor): `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/`
