---
title: "Iteration 3: DSPy Offline Foundation"
type: note
permalink: prop-dspy-route-0709/planning/m2-tune/iteration-3-dspy-offline-foundation
sop-version: 1.3
tags: [planning, milestone-2, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-8h). This is a
  deliberate initiative-wide scale convention (documented in the M3-I1 iteration
  and the sibling prop-langgraph-0513 tree), NOT under-decomposition: the
  iteration totals ~18h (about one 8/80 work package), each issue is a distinct
  independently-reviewable outcome across the dev-deps / offline-spike / Signature / route-metric boundaries (merging would blur those seams),
  and no issue exceeds the one-third-iteration-capacity cap. Hours reflect
  solo-dev + Claude-assisted execution. Justified exception to the section-1 8h
  floor per sizing-heuristics section-3.
---

# Iteration 3: DSPy Offline Foundation

**Milestone:** M2 — tune
**Goal:** A typed routing `dspy.Signature` + `dspy.Predict` reproduces the benchmark `route_score` offline over the M1 corpus, backed by one shared `route_metric` (the same scorer as M1 P1.3) and a dev-only, hash-pinned `dspy`/`litellm` dependency group proven to sit outside the runtime image path.
**Estimated Effort:** ~18h (≈2–2.5 days) — 1×S + 3×M

## Prerequisites

- **M1 (measure) complete.** Needs P1's versioned corpus and the **P1.3 param/route scorer** that `route_metric` must reuse verbatim (proposal P4.2: "the metric is the *same* scorer as P1.3"). M2 is blocked-by M1 overall.
- This iteration is the **DSPy offline lane** (dev-only; touches no production routing code), so it is code-independent of iterations 1 and 2 — in solo sequential execution it runs after them, but it shares no source with them.

## Issues

### M2-I3-01: Dev-only hash-pinned `dspy`/`litellm` dependency group

- **Description:** Add `dspy` (and its transitive `litellm`) to a **dev-only** dependency group via `uv add --group dev`, hash-pin `litellm<=1.82.6` (neutralizing the March-2026 maintainer-account-takeover of `litellm` 1.82.7/1.82.8), and audit the transitive tree with `uv pip tree` (proposal P4.1/D0; Risks — LiteLLM supply-chain; cross-cutting "Dev dependency group"). Deliverable is the dev-only group present in the lockfile with the pin and the audit recorded; the runtime image must remain unaffected (the P6.3 runtime-purity invariant is verified later in M3, but this group must be dev-scoped from creation).
- **Labels:** supply-chain, configuration, dspy, security
- **Effort:** S (3h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I3-02, M2-I3-03, M2-I3-04
- **Blocked by:** —
- **Open Questions:** —
- **Notes:** Proposal P4.1 (D0): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L305-L312`; LiteLLM supply-chain risk row: `…:L500`; cross-cutting dev-dependency-group constraint (hash-pinned, `litellm<=1.82.6`, never in the runtime image): `…:L153`. Per global convention, use `uv` for all dependency operations.

### M2-I3-02: Offline routing spike — zero-shot `dspy.Predict` reproducing `route_score`

- **Description:** A **throwaway** spike script under `docs/ai-integration/proposals/prop-dspy-route-0709/spikes/` that wraps routing as a typed `dspy.Signature` + `dspy.Predict`, points `dspy.LM` at both Ollama and Anthropic, runs zero-shot over the M1 corpus, and **reproduces the benchmark `route_score`** — de-risking the whole DSPy bet before any production-shaped change (proposal P4.1/D0). Deliverable is the spike script plus a zero-shot-vs-benchmark comparison number.
- **Labels:** dspy, eval-harness, routing
- **Effort:** M (5h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I3-03, M2-I3-04
- **Blocked by:** M2-I3-01, **M1 (corpus + `route_score` scorer — milestone prereq)**
- **Open Questions:** —
- **Notes:** Proposal P4.1 (D0): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L305-L312`; offline-optimize-lane diagram: `…:L112-L137`. Explicitly throwaway — lives under the proposal's `spikes/`, not in `api/`. Reproduces the benchmark scorer from `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/tests/benchmark_models.py`.

### M2-I3-03: Typed routing `dspy.Signature`

- **Description:** Define the reusable typed Signature — `query`, `surface` → `tool: Literal[...]`, `params: dict` — where the `tool` Literal is the routing-shortcut set (`arkime:open`, `opensearch_dashboards:open`, `netbox:search`, `strelka:open`, `unknown`); use `dspy.Predict` and **skip CoT on <3B models** (proposal P4.2/D1). This is the productionizable Signature the M3 optimizers (MIPROv2 / GEPA) compile against, distinct from the throwaway spike.
- **Labels:** dspy, routing, python
- **Effort:** M (5h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** M2-I3-04
- **Blocked by:** M2-I3-01, M2-I3-02
- **Open Questions:** —
- **Notes:** Proposal P4.2 (D1): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L314-L320`; Goal 5 (offline optimizer, artifacts baked into the existing path): `…:L88-L91`. The `tool` Literal set is the shortcut catalogue from the proposal Background: `…:L20`. Feeds M3's P5 optimizer target.

### M2-I3-04: Shared `route_metric` scorer

- **Description:** Implement one `route_metric(example, pred, trace)` that returns a weighted **float** when `trace is None` (driving `dspy.Evaluate` and the M3 optimizers) and a **bool** when bootstrapping demos (proposal P4.2/D1). It must be the **same scorer as M1 P1.3** (route + param-content scoring), not a parallel reimplementation — this shared metric is the seam the M3 MIPROv2/GEPA tracks and the CI floor all consume.
- **Labels:** dspy, eval-harness, python
- **Effort:** M (5h)
  - XS: < 1 hr / S: 1-4 hr / M: 4-8 hr / L: 1-3 days / XL: 3+ days
- **Blocks:** — (consumed by M3 P5 optimizers + the P1 CI floor)
- **Blocked by:** M2-I3-01, M2-I3-02, M2-I3-03
- **Open Questions:** —
- **Notes:** Proposal P4.2 (D1): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L314-L320`; "SAME scorer as P1.3" (P1.3 param-content scoring replacing boolean `has_params`): `…:L203-L207`. Reuses the M1 param/route scorer built over `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/tests/benchmark_models.py:L432`. In M3, GEPA extends this same metric to the feedback signature (proposal P5.2: `…:L353-L354`).
