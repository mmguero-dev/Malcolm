---
id: OQ-005
title: Matrix runner home + VRAM/tok-s telemetry source + CPU-only RAM substitute
status: open
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: [M2-I2-01, M2-I2-03]
blocks-milestones: [M2]
tags: [eval, model-fitness, python, open-question]
resolved-date: null
resolution-decided-by: null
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

## Resolution

_Not yet resolved._

## Notes / Anchored references

- Existing sweeps/averaging to consume: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L133-L142`
- Proposal P4.1–P4.2: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
