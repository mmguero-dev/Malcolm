---
title: "Iteration 1: Corpus-Fitness Eval"
type: note
permalink: prop-grounding-0709/planning/m2-evaluate/iteration-1-corpus-fitness-eval
sop-version: 1.3
tags: [planning, milestone-2, iteration]
sizing-rationale: >
  All six issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-6h). This
  is the deliberate initiative-wide scale convention (documented in the sibling
  prop-dspy-route-0709 M1-I1 iteration and mirrored across this tree), NOT
  under-decomposition: the iteration totals ~22h (about one 8/80 work package),
  each issue is a distinct independently-reviewable outcome across the
  gold-set / renderer / scorer / sweep-integration / tier-attribution /
  best-format-report seams (merging would blur those seams and the
  consume-not-fork boundary against the sibling harness), and no issue exceeds
  the one-third-iteration-capacity cap. Hours reflect solo-dev + Claude-assisted
  execution. Justified exception to the section-1 8h floor per
  sizing-heuristics section-3.
---

# Iteration 1: Corpus-Fitness Eval

**Milestone:** M2 — evaluate
**Goal:** A judge-free corpus-fitness eval exists and runs: a **separate** grounding corpus under `api/project/ai/tests/eval/corpus_fitness/` (grounding queries → gold dashboard UUIDs, kept physically distinct from the routing corpus at `tests/eval/corpus/`), a deterministic format-variant renderer that sweeps N corpus shapes × M models **on the `prop-dspy-route-0709/P1` runner (consume, never fork)**, a judge-free UUID qrels scorer (recall@k / MRR / nDCG + UUID-citation exact-match), a per-query tier-attribution signal emitted into the `malcolm_ai_telemetry-*` schema, and a "best Tier-1 format per model-class" report that feeds back into M1's (A1) corpus-shape decision.
**Estimated Effort:** ≈22h (≈3d) — 2×M + 4×S

This iteration realizes proposal `prop-grounding-0709/P3` (Corpus-fitness eval). It is the offline half of Initiative A's corpus-fitness closed loop: it measures *which corpus shape* makes grounding retrieval correct, seeds A1's Tier-1 design decision, and defines the tier-attribution signal that A2's runtime telemetry (M3/P5) mirrors. Net-new here is only the second corpus, the renderer, the qrels scorer, and the tier signal — the loader, eval-store, and runner are **consumed from the sibling's `prop-dspy-route-0709/P1`**, never rebuilt.

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P3 (Corpus-fitness eval): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L276-L317`
- Consume-not-fork boundary (harness ownership): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L160-L161`
- Sibling P1 interface (corpus store / `route_metric` / eval store / CI floor) — the harness this iteration consumes, and the quality/format model for these issues: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/M1-measure/iteration-1-eval-corpus-and-scoring.md`
- Sibling proposal P1 (harness definition): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L79-L91`
- UUID-keyed dashboard catalog (qrels ground truth): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L27` + `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/security.yml`
- Deterministic render path (`build_dashboard_topics_str` / `render_tool_prompt`): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/llm/prompts.py:L65-L69`
- Additive JSONL record field pattern (`run_index`, to be mirrored by `format_id`): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L672-L689`

## Prerequisites

- **M1 (ground)** — internal cross-milestone dependency. The corpus-fitness eval retrieves over M1's `malcolm-ai-grounding` index (P2) and against M1's grounding corpus (P1). The gold-set authoring (M2-I1-01) can start from the in-repo catalog, but the executable sweep (M2-I1-04 onward) requires M1's retrieval to exist.
- **`prop-dspy-route-0709/P1` (external, cross-proposal)** — the eval harness (corpus store, loader, `route_metric`/`param_score`, eval store, CI floor) that the renderer, scorer, and sweep run on. **Consume, never fork.** Sequence M2 after the sibling's M1 (which produces P1) executes.
- **OQ triage:** **OQ-004** (corpus source-of-truth + UUID drift) blocks `M2-I1-01`; **OQ-007** (`tier_expected` labeling source) blocks `M2-I1-05`. Resolve (or record a risk-acceptance override) before those issues execute; the renderer/scorer/sweep can proceed regardless.

## Issues

### M2-I1-01: Corpus-fitness gold set (grounding queries → gold UUIDs)

- **Description:** Author the **separate** corpus-fitness corpus under `api/project/ai/tests/eval/corpus_fitness/` — grounding queries (e.g. "which dashboard shows Modbus register writes?") each labeled with gold dashboard **UUID(s)** drawn from the in-repo UUID-keyed catalog, forming the qrels ground truth for the scorer. Keep this corpus **physically distinct** from the routing corpus at `tests/eval/corpus/*.jsonl` (two corpora, one harness). Define the on-disk layout and a loader that reuses the `prop-dspy-route-0709/P1` corpus-loader conventions (**consume, never fork** — same record/JSONL idiom, different directory). This is the load-bearing ground truth the whole iteration scores against. Implements the corpus half of `prop-grounding-0709/P3.1`.
- **Labels:** eval, grounding, corpus-contract, documentation
- **Effort:** M (4-6h)
- **Blocks:** M2-I1-02, M2-I1-03, M2-I1-04
- **Blocked by:** OQ-004
- **Open Questions:** OQ-004
- **Notes:** Ground truth is deterministic and already in-tree — the dashboard `*.yml` files are UUID-keyed (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/security.yml`, catalog loader `…config/dashboards/catalog.py:L27`). OQ-004 hard-blocks because the source-of-truth choice (in-repo catalog now vs Seth's `dashboards-reference.md` / cisagov#964 later) determines the UUID keyspace and the drift-reconciliation step. Physical-separation mandate + proposal anchor: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L288-L290`. Internal M1 dep is soft here (authoring from the catalog, not the live index).

### M2-I1-02: Format-variant renderer + sweep config

- **Description:** A corpus-variant build config (`api/project/ai/tests/eval/corpus_fitness/formats/<id>.yml`) deterministically rendered via `build_dashboard_topics_str` / `render_tool_prompt` (`llm/prompts.py:65,69`). Swept axes: verbosity (terse↔verbose), fields-of-interest on/off, chunk granularity, tier scope (T1-only↔T1+T2), anti-examples on/off, pivot-affordances on/off. N = a curated subset of the cross-product (not the full combinatorial explosion). Add `format_id` to the JSONL record **additively**, mirroring how `run_index` was added (`benchmark_models.py:681`) — no schema break to the shared record. The renderer emits corpus variants that feed the sweep; it is a thin producer over the existing render path, **consuming, not forking, the sibling harness record shape**. Implements the renderer half of `prop-grounding-0709/P3.1`.
- **Labels:** eval, grounding, python
- **Effort:** S (3-4h)
- **Blocks:** M2-I1-04
- **Blocked by:** M2-I1-01
- **Open Questions:** none
- **Notes:** Render path verified deterministic and reusable at `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/llm/prompts.py:L65-L69`; `format_id` mirrors the additive `run_index` field at `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L672-L689`. Axes enumerated in proposal `…grounding-telemetry-fitness-07-09-2026.md:L280-L290`.

### M2-I1-03: Judge-free UUID qrels scorer (recall@k / MRR / nDCG + citation exact-match)

- **Description:** A judge-free scorer: retrieval correctness = **recall@k / MRR / nDCG** over the gold dashboard UUIDs (pure IR on a BEIR/TREC qrels backbone, deterministic — ground truth already in-tree), and end-to-end grounding = **UUID-citation exact-match**. No LLM-judge in the CI-gated number; any faithfulness judge stays optional, non-gating, and Anthropic-portable (RAGAS definitions only). Pin embeddings to the Ollama path for offline determinism. Expose the scorer through the `prop-dspy-route-0709/P1` eval-store/scorer conventions (**consume, never fork** — same integration seam as the sibling's shared `param_score`, a *different* metric family for retrieval). Implements `prop-grounding-0709/P3.2`.
- **Labels:** eval, testing, python
- **Effort:** M (4-6h)
- **Blocks:** M2-I1-04
- **Blocked by:** M2-I1-01
- **Open Questions:** none
- **Notes:** "Shared scorer, consumed harness" mirrors the sibling's `param_score` seam (`github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/M1-measure/iteration-1-eval-corpus-and-scoring.md`). Judge-free/deterministic requirement + qrels backbone: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L292-L299`. Success criterion 2: `…grounding-telemetry-fitness-07-09-2026.md:L480-L482`.

### M2-I1-04: N×M corpus-fitness sweep on the P1 runner

- **Description:** Wire the format-variant renderer (M2-I1-02) and the qrels scorer (M2-I1-03) into an **N-format × M-model** sweep executed **on the `prop-dspy-route-0709/P1` runner** — reusing its loop, model lifecycle, and `results.jsonl`-style append, appending `format_id`-tagged records per (format × model). The sweep retrieves over M1's `malcolm-ai-grounding` index and scores each cell judge-free. This is the executable eval that produces the per-(format × model) qrels table. **Consume, never fork** the runner. Implements the sweep-integration of `prop-grounding-0709/P3.1`.
- **Labels:** eval, python, testing
- **Effort:** S (3-4h)
- **Blocks:** M2-I1-05, M2-I1-06
- **Blocked by:** M2-I1-02, M2-I1-03
- **Open Questions:** none
- **Notes:** **Blocked by `prop-dspy-route-0709/P1` (external, cross-proposal)** — the runner it executes on — and by **M1 (ground)** internally, since retrieval runs over M1's index. Append/lifecycle pattern to reuse: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L672-L689`. This is the point where "consume, not fork" is load-bearing: the sweep adds a second corpus + renderer + scorer *around* the sibling's runner, changing none of it.

### M2-I1-05: Tier-attribution signal into the telemetry schema

- **Description:** Emit a per-query **tier-attribution** signal from the sweep — was the gold UUID reachable from **Tier 1**, only from **Tier 2**, or **missed**? — into the `malcolm_ai_telemetry-*` schema fields `tier_hit` / `tier_expected` / `tier_correct`. This is the **offline mirror** of A2's runtime corpus-fitness closed loop: the eval and the live telemetry (M3/P5) share one signal definition, so the `tier_expected` labeling source must be agreed across both. Implements the tier-attribution half of `prop-grounding-0709/P3.3`.
- **Labels:** eval, telemetry, grounding
- **Effort:** S (2-4h)
- **Blocked by:** M2-I1-04
- **Blocks:** none
- **Open Questions:** OQ-007
- **Notes:** OQ-007 (`tier_expected` labeling source — eval-corpus join vs runtime heuristic) blocks this issue because the offline eval and the runtime signal must use the *same* definition; leaning is the eval-corpus join (Option A). Soft cross-milestone tie to **M3/P5**, which *owns* the `malcolm_ai_telemetry-*` index and schema — M3 is parallel-safe, so this issue defines the shared field semantics that P5's schema carries, not the index itself. Proposal P3.3 + closed-loop framing: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L301-L308` and `:L151-L154`. Schema fields: `…grounding-telemetry-fitness-07-09-2026.md:L380-L382`.

### M2-I1-06: "Best format per model-class" report feeding A1

- **Description:** Reduce the sweep's per-(format × model) qrels table to the **best-scoring Tier-1 format per model-class**, and render a report that feeds M1's (A1) Tier-1 corpus-shape decision (the eval "seeds the design decisions for A1"). Wire it as a re-runnable regression gate on corpus shape, so a corpus edit that regresses the best-format score is caught as the corpus evolves. This is the feedback artifact that closes the offline loop back to M1. Implements the A1-feedback half of `prop-grounding-0709/P3.3`.
- **Labels:** eval, grounding, documentation
- **Effort:** S (2-3h)
- **Blocked by:** M2-I1-04
- **Blocks:** none
- **Open Questions:** none
- **Notes:** Output feeds **back to M1 (P1/P2 corpus-shape decision)** — cross-milestone feedback edge (M2→M1), already recorded in the milestone index dependency table. Kept separate from M2-I1-05 because it has a *different consumer* (A1 design decision vs A2 telemetry signal). Proposal anchor: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L301-L316`.

## Sizing note

Six issues (target 6–10); all S/M under the initiative-wide sub-8h convention (see frontmatter `sizing-rationale`). Iteration name is an outcome (a working corpus-fitness eval), not an architectural layer — vertical-slice compliant. Issue names are outcomes (gold set, renderer, scorer, sweep, tier-attribution signal, best-format report) — noun-test compliant. 100%-rule coverage of P3: corpus (01) + renderer (02) + scorer (03) + sweep (04) + tier-attribution signal (05) + A1-feedback report (06), matching all five P3 deliverables with no gaps or overlaps.
