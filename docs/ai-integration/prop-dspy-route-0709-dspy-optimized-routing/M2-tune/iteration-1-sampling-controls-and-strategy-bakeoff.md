---
title: "Iteration 1: Sampling Controls and Strategy Bakeoff"
type: note
permalink: prop-dspy-route-0709/planning/m2-tune/iteration-1-sampling-controls-and-strategy-bakeoff
sop-version: 1.3
tags: [planning, milestone-2, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-8h). This is a
  deliberate initiative-wide scale convention (documented in the M3-I1 iteration
  and the sibling prop-langgraph-0513 tree), NOT under-decomposition: the
  iteration totals ~21h (about one 8/80 work package), each issue is a distinct
  independently-reviewable outcome across the card-schema / factory-passthrough / structured-output / variance-sweep / strategy-bakeoff boundaries (merging would blur those seams),
  and no issue exceeds the one-third-iteration-capacity cap. Hours reflect
  solo-dev + Claude-assisted execution. Justified exception to the section-1 8h
  floor per sizing-heuristics section-3.
---

# Iteration 1: Sampling Controls and Strategy Bakeoff

**Milestone:** M2 — tune
**Goal:** Routing generation parameters (`temperature`/`seed`/`structured_output`) are tunable and honored across the Ollama / Anthropic / OpenAI-compat provider spectrum, and the best-performing routing strategy per model size is known from a harness-run bakeoff.
**Estimated Effort:** ~21h (≈2.5–3 days) — 2×S + 3×M

## Prerequisites

- **M1 (measure) complete.** M2 is **blocked-by M1** (proposal Implementation Summary — P3 blocked-by P1: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L482-L486`). This iteration needs P1's versioned ≥200-example corpus, the shared param/route scorer (P1.3), and the CI floor gate to measure the temperature-variance sweep and the strategy bakeoff against. The M1 benchmark harness (`benchmark_models.py` promoted to `tests/eval/`) is the vehicle for both the sweep (M2-I1-04) and the bakeoff (M2-I1-05).

## Issues

### M2-I1-01: Sampling-control fields on the model card

- **Description:** Add optional `temperature` and `seed` fields to `ModelDef` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/config/models/catalog.py:L37`), with safe defaults so the ~28 existing `*.yml` cards and the `prop-langgraph-0513` loader validation stay backward-compatible (proposal P3.1/R1; cross-cutting integration row "Model-card schema" — new fields optional with safe defaults). This is the schema seam every downstream tuning issue reads from.
- **Labels:** python, llm, configuration
- **Effort:** S (2h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I1-02, M2-I1-03
- **Blocked by:** —
- **Open Questions:** —
- **Notes:** Proposal P3.1 (R1): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L270-L276`; Goal 3: `…:L83-L85`; cross-cutting model-card-schema constraint (loader-compatible, additive): `…:L149`. `ModelDef` and its accepted-key set: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/config/models/catalog.py:L37-L53`. Substrate (`ModelDef` + loader) owned by sibling `prop-langgraph-0513` — additive optional fields only.

### M2-I1-02: Factory sampling-control pass-through across the provider spectrum

- **Description:** Thread `temperature`/`seed` from the card through `build_chat_model` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/config/models/factory.py:L30`) into all three provider branches — Ollama (`temperature`, `num_predict`, and `seed` via the options path), Anthropic (`ChatAnthropic`), and OpenAI-compat (`ChatOpenAI`, vllm/litellm/openai-compatible). Today the factory hard-wires only `num_predict=model_def.max_tokens` for Ollama and passes no temperature/seed (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/config/models/factory.py:L39-L73`) (proposal P3.1/R1). Cover each branch with a construction test asserting the params reach the client.
- **Labels:** python, llm
- **Effort:** M (5h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I1-03, M2-I1-04, M2-I1-05, M2-I2-01
- **Blocked by:** M2-I1-01
- **Open Questions:** —
- **Notes:** Proposal P3.1 (R1): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L270-L276`. `build_chat_model` + provider branches: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/config/models/factory.py:L30-L73`. Enables N-sample self-consistency in iteration 2 (varied sampling needs temperature control) — hence it blocks M2-I2-01.

### M2-I1-03: Honored `structured_output` card field

- **Description:** Wire the loaded-but-ignored `structured_output` card field into the model-construction path. `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/config/models/catalog.py:L53` already loads `structured_output` (default `'json'`) into `ModelDef`, but `build_chat_model` never consumes it — so the structured-output method/mode is not card-driven. Thread it through so the `with_structured_output` transport used by the `safety_single` path honors the card (proposal P3.1/R1: "wire the loaded-but-ignored `structured_output` card field"). Preserve the `ToolSelection` structured-output contract owned by `prop-langgraph-0513`.
- **Labels:** python, llm, routing
- **Effort:** S (2h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** —
- **Blocked by:** M2-I1-01, M2-I1-02
- **Open Questions:** —
- **Notes:** Proposal P3.1 (R1): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L270-L276`. Field currently loaded but unused: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/config/models/catalog.py:L53`. The `with_structured_output(ToolSelection)` call this feeds: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L613`.

### M2-I1-04: Temperature-variance sweep report + near-temp-0 routing baseline

- **Description:** Using the M1 harness, sweep `temperature` × model across the spectrum and record routing-score variance per model; establish the near-temp-0 setting that gives reproducible exact-match routing, and set it as the routing baseline on the cards (proposal P3.1/R1: "Sweep temperature × model and record variance; final routing runs near-temp-0 for reproducible exact-match"; deliverable "temperature-variance report"). Outcome is a variance report in the eval-results store plus the applied near-temp-0 default.
- **Labels:** testing, eval-harness, llm
- **Effort:** M (5h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I1-05
- **Blocked by:** M2-I1-02, **M1 (harness — milestone prereq)**
- **Open Questions:** —
- **Notes:** Proposal P3.1 (R1) + P3 deliverables: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L270-L276`, `…:L294-L297`. The near-temp-0 reproducibility goal is in tension with iteration 2's N-sample self-consistency (which samples at temperature > 0) — that trade-off is surfaced by OQ-005 and handled in M2-I2-02.

### M2-I1-05: Single-vs-two-step-vs-router-then-params strategy bakeoff

- **Description:** Benchmark the three routing strategies across the model spectrum via the M1 harness and record which wins per model size, landing the results in the eval-results store (proposal P3.3/R3). Arms: **single** (`safety_single`), **two-step** (`_safety_two_step_impl` — already routing-shortcut-aligned since Patch 15, so no two-step fix is a prerequisite), and **router-then-params** (a thin third arm; add a minimal harness variant if one does not already exist). Deliverable is the strategy-bakeoff comparison; the winner-per-size feeds M3's optimizer target selection.
- **Labels:** testing, eval-harness, routing
- **Effort:** M (7h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** — (feeds M3 optimizer/target selection)
- **Blocked by:** M2-I1-02, M2-I1-04, **M1 (harness — milestone prereq)**
- **Open Questions:** —
- **Notes:** Proposal P3.3 (R3): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L286-L291`. Two-step is already shortcut-aligned (audit F1 / Patch 15): `_safety_two_step_impl` at `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L745`; Patch-15 shortcut-catalogue marker at `…safety.py:L811`. R3 is "no longer blocked on a two-step fix — that shipped post-M3."
