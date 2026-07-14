# Open Questions Index

**Last regenerated:** 2026-07-13 (Phase 7 — all 7 OQs resolved by rcooley)

> Auto-generated dashboard — do not hand-edit; regenerate from the OQ files in this
> folder and its `resolved/` and `deferred/` subfolders.

## Active

_none_ — all open questions resolved (Phase 7, 2026-07-13).

| ID | Title | Status | Owner | Blocks (milestone) | Leaning |
|----|-------|--------|-------|--------------------|---------|
| _none_ | | | | | |

## Resolved

| ID | Title | Resolved | Resolution |
|----|-------|----------|------------|
| [OQ-001](resolved/OQ-001-embedder-dimension-space-type.md) | Embedder + dimension + space_type | 2026-07-13 | **Option A** — `nomic-embed-text` **768-d**, `space_type: cosine`; reindex off the 4096-d `l2` vectors required |
| [OQ-002](resolved/OQ-002-grounding-index-topology.md) | Grounding index topology (single vs per-tier) | 2026-07-13 | **Option A** — single `malcolm-ai-grounding` index with `tier`/`uuid` keyword fields (Tier-1 = hybrid filtered `tier:1`, Tier-2 = `term uuid:X`); field-defs folded in as `tier:field`; `malcolm_knowledge` retired |
| [OQ-003](resolved/OQ-003-tier0-area-grouping-source.md) | Tier-0 area grouping source | 2026-07-13 | **Option A** — reuse the existing `config/dashboards/*.yml` file split (protocols/ics/security/files/…) as the capability-area taxonomy; zero new taxonomy |
| [OQ-004](resolved/OQ-004-corpus-source-of-truth-and-uuid-drift.md) | Corpus source-of-truth + UUID drift (#964) | 2026-07-13 | **Option D — Vendor** (new) — vendor Seth's `llm-doc` corpus in-tree now, pinned to an upstream commit, with a refresh + UUID-reconciliation procedure; vendored corpus = **content** SoT, `config/dashboards/*.yml` = **UUID keyspace**. Cross-fork dependency becomes a **refresh concern, not a blocker**; new issue **M1-I1-07** |
| [OQ-005](resolved/OQ-005-matrix-runner-home-and-telemetry-source.md) | Matrix runner home + hw telemetry source | 2026-07-13 | **Option A ×3** — thin `matrix_runner.py` on `prop-dspy-route-0709/P1` (loader + `route_metric` + Ollama lifecycle helpers); telemetry from Ollama `/api/generate` (`eval_count`/`eval_duration`) + `/api/ps`; **peak RSS / RAM-delta** as the CPU-only VRAM substitute |
| [OQ-006](resolved/OQ-006-telemetry-cluster-coupling-and-retention.md) | Telemetry cluster coupling + retention tunability | 2026-07-13 | **Same-cluster + customer-tunable** — co-locate on Malcolm's existing OpenSearch (agent introspection must query it); failure-mode coupling **explicitly accepted**; ISM retention window env-tunable (~30–90d default) and redaction depth tunable |
| [OQ-007](resolved/OQ-007-tier-expected-labeling-source.md) | Corpus-fitness `tier_expected` labeling source | 2026-07-13 | **Option A** — eval-corpus join; each query carries a labeled `tier_expected` and M3 runtime telemetry mirrors the same label definition (apples-to-apples offline↔runtime). No runtime heuristic |

## Deferred

| ID | Title | Deferred | Rationale |
|----|-------|----------|-----------|
| _none_ | | | |
