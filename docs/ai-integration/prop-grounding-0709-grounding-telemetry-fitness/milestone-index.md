---
title: Milestone Index — prop-grounding-0709-grounding-telemetry-fitness
type: note
permalink: prop-grounding-0709/planning/milestone-index
sop-version: 1.3
initiative: prop-grounding-0709-grounding-telemetry-fitness
proposal: docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md
last-updated: 2026-07-09
---

# Milestone Index — Grounding RAG, Telemetry & Model-Fitness (prop-grounding-0709)

Master status dashboard. Sourced from the stable proposal at
`docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md` (~18–22d
across P1–P5, three milestones = roadmap Initiative A minus the eval-harness
mechanics already owned by `prop-dspy-route-0709`).

## Status lifecycle

`not-started` → `in-progress` → `cycles-defined` → `reviews-complete` → `ready`
(or `ready-with-override`)

## Milestones

| ID | Name | Goal | Dependencies | Status | Folder |
|----|------|------|--------------|--------|--------|
| M1 | ground | Tiered grounding retrieval operational: a build-time Tier-0 nav-index (auto-generated from the corpus + UUID-keyed override merge) injected into `render_tool_prompt` under a token budget; `rag.py` extended to a `malcolm-ai-grounding` index (`tier`/`uuid` fields) with hybrid BM25+kNN Tier-1, lazy-by-UUID Tier-2, and a dedicated small Ollama embedder; and two `@tool`s (`grounding:search_dashboards`, `grounding:get_dashboard_detail`) returning UUID+rationale and emitting a tier-hit signal. (P1+P2, ~6–8d) | — (needs cisagov#964 corpus to *complete*) | reviews-complete | [M1-ground/](M1-ground/) |
| M2 | evaluate | Corpus-fitness eval + model-fitness matrix operational: a judge-free N-format × M-model corpus-fitness eval scoring grounding correctness by dashboard-UUID qrels (recall@k/MRR/nDCG + citation exact-match) that names the best Tier-1 corpus shape per model-class, and a customer-facing model × quant × hardware fitness matrix with disclosed CIs and per-class recommendation — **both consuming `prop-dspy-route-0709/P1`** (corpus store, `route_metric`, CI floor), not rebuilding it. (P3+P4, ~7–9d) | M1; **cross-proposal: `prop-dspy-route-0709/P1`** | reviews-complete | [M2-evaluate/](M2-evaluate/) |
| M3 | observe | Agent telemetry operational: a `malcolm_ai_telemetry-*` fact-table index (rollover + ISM), a producer drain from the deferred audit-middleware write, operator + agent-introspection dashboard bundles shipped via the saved-object pipeline, and retention/PII (ISM + write-time `_redact_params` + query hashing). Resolves the **roadmap/proposal OQ-003** telemetry-index-**naming** decision (`malcolm_ai_telemetry-*` underscore) — NB distinct from this plan tree's OQ-003 (Tier-0 grouping); the coupling half of the roadmap OQ-003 is this tree's OQ-006. (P5, ~3–4d) | — (parallel-safe with M1; soft: corpus-fitness closed loop consumes M1+M2 signals) | reviews-complete | [M3-observe/](M3-observe/) |

**Total**: ~18–22d aggregate across M1–M3 (P1–P5). No stretch milestone (the proposal
has no stretch phase; Initiative B is a separate future proposal).

## Iteration breakdown (Phase 4 — 2026-07-09)

All three milestones are `cycles-defined`: **6 iterations, 33 issues** (IDs verified
globally unique). Reviews (Phase 5/6) run next.

| Milestone | Iterations | Issues | Iteration files |
|---|---|---|---|
| M1 ground | 2 | 12 | grounding-corpus-and-tier0 · tiered-retrieval |
| M2 evaluate | 2 | 11 | corpus-fitness-eval · model-fitness-matrix |
| M3 observe | 2 | 10 | telemetry-index-and-producer · dashboards-and-retention |

### Effort reconciliation (Phase 4 finding)

Per-issue granular sums land **near** the proposal's compressed phase estimates (the
"extend, don't build" thesis kept the granular decomposition from ballooning):

| Milestone | Proposal (compressed) | Phase-4 granular sum |
|---|---|---|
| M1 | ~6–8d (P1+P2) | ~52h (~6.5d) |
| M2 | ~7–9d (P3+P4) | ~44h (~5.5d) |
| M3 | ~3–4d (P5) | ~34–43h (~4–5d) |

**Disposition**: granular ≈ proposal (unlike the sibling dspy tree where granular ran
higher) — the substrate reuse is why. Recalibrate after M1-I1 executes. Not a blocker.

### Phase-4 concrete findings surfaced by the planners (for execution)

- **M1-I2**: `_DIRECT_TOOL_NAMES` hardcodes a `len(...) == 16` test invariant
  (`agent/tools.py:637-640`) — adding the two grounding tools requires bumping it to 18.
- **M3-I1**: shipped telemetry writes to `{prefix}-000001` with "no ISM rollover yet"
  (`agent/tracing.py:364-380`) — the rollover write-alias + ISM policy are genuinely net-new.

## Phase → milestone mapping

| Phase | Effort | Tier | Milestone |
|---|---|---|---|
| P1 (Grounding corpus + Tier 0) | ~3–4d | 1 | M1 |
| P2 (Tiered retrieval over OpenSearch) | ~3–4d | 1 | M1 |
| P3 (Corpus-fitness eval) | ~3–4d | 2 | M2 |
| P4 (Model-fitness matrix) | ~4–5d | 2 | M2 |
| P5 (Telemetry index + dashboards) | ~3–4d | 3 | M3 |

> `prop-grounding-0709/P0` (Aigentic workflow pattern — worktrees + subagent roles) is
> process scaffolding, not an implementation phase, so it is intentionally NOT mapped to
> a milestone (mirrors the proposal's own omission of P0 from its effort table and both
> sibling trees).

## Cross-milestone / cross-proposal dependencies

| From | To | Reason |
|---|---|---|
| M1 | M2 | P3 (corpus-fitness eval) measures retrieval over M1's `malcolm-ai-grounding` index + corpus; the "best Tier-1 shape" output feeds back into M1's corpus decisions. |
| `prop-dspy-route-0709/P1` | M2 | P3 + P4 consume the sibling's versioned corpus store, `route_metric`/`param_score`, and CI floor (proposal cross-cutting table). Sequence M2 after the sibling's M1 executes. Cross-proposal, one-directional (consume, never fork). |
| M1 + M2 | M3 | M3's corpus-fitness closed loop consumes A1 tier-hit + A3 tier-attribution signals (soft — the telemetry index/dashboards themselves are parallel-safe). |

## Concurrency

Maximum concurrent in-progress milestones: **1** (solo execution on `langchain-poc`;
the proposal's tier ordering — P1/P2 Tier 1, P3/P4 Tier 2, P5 Tier 3 — is sequential).
M3 (`observe`) is parallel-safe and lowest priority per the user's A2 steer.

## Open questions (seeded Phase 3 from proposal Open Questions)

Seven proposal open questions seeded as OQ-001..OQ-007. `blocks-issues` links are
filled in Phase 4 (iteration planning). Summary:

| OQ | Question | Blocks (milestone) | Leaning |
|---|---|---|---|
| OQ-001 | Embedder + dimension + `space_type` | M1 | `nomic-embed-text` 768-d, cosine |
| OQ-002 | Single `malcolm-ai-grounding` index vs per-tier | M1 | single index |
| OQ-003 | Tier-0 area grouping source | M1 | reuse `config/dashboards/*.yml` split |
| OQ-004 | Corpus-fitness source-of-truth (in-repo vs #964) + UUID drift | M1, M2 | in-repo now, #964 later |
| OQ-005 | Matrix runner home + VRAM/tok-s source + CPU RAM substitute | M2 | thin `matrix_runner.py` |
| OQ-006 | Telemetry same-cluster vs isolated; retention/redaction tunability | M3 | same-cluster; env-tunable window |
| OQ-007 | Corpus-fitness `tier_expected` labeling source | M2, M3 | eval-corpus join |

> **Note:** OQ-001/002/003/005 carry strong leanings and may resolve quickly in
> Phase 7; OQ-004 (cross-fork), OQ-006 (coupling — the deferred half of the proposal's
> OQ-003), and OQ-007 (labeling) are the genuine decisions.

## Decision history

- **2026-07-09** — Milestones derived (Phase 3). Three-milestone split: M1 `ground`
  (P1+P2), M2 `evaluate` (P3+P4), M3 `observe` (P5). Mapping mirrors the proposal's
  Tier structure (Tier 1 = M1, Tier 2 = M2, Tier 3 = M3). No stretch milestone. Seven
  proposal OQs seeded as OQ-001..OQ-007. Tracker `plan-tree-only` (Phase 8 deferred).
  Ready for Phase 4 (iteration planning).
- **2026-07-09 (Phase 4)** — Iteration cycles planned for all three milestones via 3
  parallel planners. **6 iterations, 33 issues** (IDs globally unique, verified).
  Bidirectional OQ links written: OQ-001→[M1-I2-01,M1-I2-02], OQ-002→[M1-I2-01],
  OQ-003→[M1-I1-03], OQ-004→[M1-I1-01,M1-I1-03,M2-I1-01], OQ-005→[M2-I2-01,M2-I2-03],
  OQ-006→[M3-I1-02,M3-I2-01,M3-I2-02,M3-I2-04], OQ-007→[M2-I1-05,M3-I1-01]. All
  milestones → `cycles-defined`. **Next: Phase 5 (iteration reviews) + Phase 6
  (milestone reviews).**
- **2026-07-09 (Phase 5 — iteration reviews)** — All 6 iterations reviewed. Round 1:
  4 `pass-with-concerns` (M1-I1, M1-I2, M2-I1, M3-I1), 2 `needs-revision` (M2-I2:
  `Blocks` fields contradicted the Blocked-by DAG; M3-I2: `query_hash` unmapped in
  M3-I1-01 + a missing cross-iteration `Blocked by`). Consolidated revision fixed both
  blockers + 4 cosmetic Blocks/Blocked-by reciprocities + added the tier-hit-emission
  assertion (M1-I2-06); archived the 2 round-1 reviews to `-r1.md`. Round 2: both
  flipped to `pass-with-concerns`. **All 6 iterations now pass/pass-with-concerns.**
- **2026-07-09 (Phase 6 — milestone reviews)** — M1/M2/M3 all
  `needs-iteration-revision`, but **each forced SOLELY by the mandatory open-OQ gate
  (dim 6); plan quality is `ready`-class on all three** (correct iteration boundaries,
  100%-rule coverage, effort reconciled, consume-not-fork dependency clean,
  single-SHA anchoring). Milestones → `reviews-complete`. Mirrors the sibling
  `prop-dspy-route-0709` Phase-6 disposition exactly. **Next: Phase 7 — rcooley (decider)
  resolves or overrides the 7 OQs; that flips each milestone to `ready`/`ready-with-override`.**
