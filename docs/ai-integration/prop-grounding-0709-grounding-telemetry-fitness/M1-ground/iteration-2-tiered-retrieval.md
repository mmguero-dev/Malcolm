---
title: "Iteration 2: Tiered Retrieval"
type: note
permalink: prop-grounding-0709/planning/m1-ground/iteration-2-tiered-retrieval
sop-version: 1.3
tags: [planning, milestone-1, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~3-6h). This is a
  deliberate initiative-wide scale convention (documented in the sibling
  prop-dspy-route-0709 M1 tree and its M3-I1 iteration), NOT under-decomposition:
  the iteration totals ~28h (about one 8/80 work package), and each issue is a
  distinct independently-reviewable outcome across the index-mapping /
  embedder-swap / ingest-reindex / hybrid-retrieval / tool-surface / test seams
  (merging the embedder swap into the mapping would couple the OQ-001 model
  decision to the OQ-002 topology decision; merging retrieval into the tools
  would blur the rag.py-vs-@tool boundary). No issue exceeds the
  one-third-iteration-capacity cap (~9h). Hours reflect solo-dev +
  Claude-assisted execution. Justified exception to the section-1 8h floor per
  sizing-heuristics section-3.
---

# Iteration 2: Tiered Retrieval

**Milestone:** M1 — ground
**Goal:** Tiered grounding retrieval is operational over OpenSearch: (a) `rag.py` extended to a single `malcolm-ai-grounding` index with `tier`/`uuid`/`title`/`text`/`keywords`/`embedding` (`knn_vector`) fields, the standalone `malcolm_knowledge` retired and field-defs folded in as `tier:field`; (b) the 4096-d `llama3.1:8b` embedder swapped for a dedicated small model (per OQ-001) over the existing httpx→Ollama path with `space_type` fixed (cosine), forcing a reindex; (c) Tier-1 = hybrid BM25+kNN filtered `tier:1` (OpenSearch 3.5.0 normalization/RRF pipeline) with BM25 fallback when no embedder is deployed, and Tier-2 = lazy `term uuid:X` fetch; and (d) two `@tool`s — `grounding:search_dashboards` (Tier-1 → title+uuid+rationale) and `grounding:get_dashboard_detail` (Tier-2 lazy by uuid) — registered in `_DIRECT_TOOLS`, auto audit-wrapped, each emitting which tier answered. Verified by a committed retrieval test suite (recall smoke, lazy-by-UUID, tool registration).
**Estimated Effort:** ≈28h (≈3.5d) — 4×M + 2×S

This iteration realizes proposal `prop-grounding-0709/P2` (Tiered retrieval over OpenSearch — P2.1 grounding index + embedder, P2.2 tiered retrieval, P2.3 retrieval tools + tier signal). It grounds the *agent*: Iteration 1's always-loaded Tier-0 nav block points at capability-areas, and this iteration adds the semantic (Tier-1) and lazy-detail (Tier-2) retrieval the router calls when Tier-0 is not enough. The "extend, don't build" thesis was verified against the code: `rag.py` already runs the OpenSearch k-NN + BM25 paths over httpx→Ollama (no litellm), and the two new tools slot into the existing `_DIRECT_TOOLS`/`build_direct_tools` registration + audit-wrapping idiom with **no node-topology change**. The tier-hit signal each tool emits is the seam M2's corpus-fitness eval (P3) and M3's telemetry (P5) close their loops on.

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P2 (Tiered retrieval over OpenSearch): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L235-L272`
- Existing k-NN index this extends (`create_knowledge_index`, `l2`/hnsw/lucene, `_EMBED_DIM=4096`, `_RAG_INDEX='malcolm_knowledge'`): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L20-L83`
- Existing BM25 default + vector path (`search_knowledge`, `method="text"` fallback): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L185-L240`
- Current embedder model/env the swap replaces: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/connections.py:L56`
- Tool registration idiom the two `@tool`s join (`@tool("opensearch:search")`, `_DIRECT_TOOLS`, `build_direct_tools`): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/tools.py:L252-L275`, `…:L618-L659`
- OpenSearch version for the hybrid normalization/RRF pipeline (GA in 3.x): `github.inl.gov:SMART/malcolm@89b4dc56:Dockerfiles/opensearch.Dockerfile:L1`
- Boundary (M1 registers tools + a prompt block only; substrate owned by prop-langgraph-0513): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L433`

## Prerequisites

- **Iteration 1 (grounding-corpus-and-tier0 / P1)** — the corpus-ingest contract (`M1-I1-01`) fixes the UUID keyspace this index is keyed on and the tier content split (Tier-1 concise vs Tier-2 detail) that the ingest (`M1-I2-03`) materializes. Retrieval can be developed in parallel, but the index freeze depends on the corpus contract landing.
- **OQ-001 (embedder + dimension + `space_type`)** blocks `M1-I2-01` (the `knn_vector` mapping needs the dimension + `space_type`) and `M1-I2-02` (the embedder swap itself). The leaning (`nomic-embed-text` 768-d, cosine) fixes both; resolving OQ-001 forces the reindex to be planned once.
- **OQ-002 (single `malcolm-ai-grounding` index vs per-tier; retire `malcolm_knowledge`)** blocks `M1-I2-01` (the index topology decision). The leaning (single tier-filtered index) is what the goal above assumes; a shift to per-tier indices changes the mapping and the Tier-2 fetch from a `term uuid:X` filter to a cross-index join.

## Issues

### M1-I2-01: `malcolm-ai-grounding` index mapping & topology

- **Description:** Define the `malcolm-ai-grounding` index mapping — `tier` (keyword), `uuid` (keyword), `title`, `text`, `keywords`, and `embedding` (`knn_vector`, HNSW/Lucene as in the existing `create_knowledge_index`) — as a **single tier-filtered index** (Tier-1 = hybrid query filtered `tier:1`; Tier-2 = `term uuid:X`; field-defs folded in as `tier:field`), retiring the standalone `malcolm_knowledge`. The `knn_vector` `dimension` and `space_type` (cosine for text) are set from OQ-001. This is the mapping+topology artifact every other issue in the iteration builds on. Implements the index half of `prop-grounding-0709/P2.1` and the topology decision of `prop-grounding-0709/P2`.
- **Labels:** opensearch, grounding, python
- **Effort:** M (5–6h)
- **Blocks:** M1-I2-02, M1-I2-03, M1-I2-04
- **Blocked by:** OQ-001, OQ-002
- **Open Questions:** OQ-001, OQ-002
- **Notes:** OQ-001 fixes the `knn_vector` `dimension` + `space_type` (the mapping cannot be frozen without it — current `l2`/4096-d at `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L60-L67`); OQ-002 fixes single-vs-per-tier + `malcolm_knowledge` retirement. Extends `create_knowledge_index` `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L43-L83`. Proposal P2.1: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L239-L247`.

### M1-I2-02: Dedicated small embedder swap (`get_embedding` + `OLLAMA_EMBED_MODEL`)

- **Description:** Swap the 4096-d `llama3.1:8b` embedder for the dedicated small model resolved by OQ-001 (leaning `nomic-embed-text` 768-d, alt `bge-small-en` 384-d), over the **existing httpx→Ollama path** — update `OLLAMA_EMBED_MODEL` (`connections.py:56`) and `_EMBED_DIM` (`rag.py:21`), keep `get_embedding` litellm-free, and ensure the model is air-gap-bakeable via Ollama. The embedder output dimension must match the `knn_vector` `dimension` set in `M1-I2-01`. Implements the embedder half of `prop-grounding-0709/P2.1`.
- **Labels:** llm, grounding, python
- **Effort:** S (3–4h)
- **Blocks:** M1-I2-03
- **Blocked by:** M1-I2-01, OQ-001
- **Open Questions:** OQ-001
- **Notes:** OQ-001 is the model+dimension decision. Current embedder call (httpx→Ollama, no litellm) `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L26-L40`; `_EMBED_DIM=4096` `…:L20-L21`; env `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/connections.py:L56`. Runtime-purity invariant (no runtime litellm) preserved — proposal "What this is not" `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L65-L67`. Embedder-swap-forces-reindex risk row `…:L469`.

### M1-I2-03: Grounding-corpus ingest & reindex migration (`tier:field` fold-in)

- **Description:** Ingest the dashboard corpus into `malcolm-ai-grounding` with embeddings from the new embedder: Tier-1 concise docs (`tier:1`, title/uuid/viz-list/fields-of-interest) and Tier-2 detail (`tier:2`) **chunked per-panel under the parent `uuid`**. **Fold the current `/mapi/fields` field-defs ingest in as `tier:field`** and retire the standalone `malcolm_knowledge` index (reindex migration). Reuse the existing bulk-ingest + refresh machinery in `rag.py`. This produces the populated index the retrieval logic (`M1-I2-04`) queries. Implements the ingest/reindex half of `prop-grounding-0709/P2.1`.
- **Labels:** opensearch, grounding, python
- **Effort:** M (5–6h)
- **Blocks:** M1-I2-04
- **Blocked by:** M1-I2-01, M1-I2-02
- **Open Questions:** none
- **Notes:** Reuses `ingest_field_descriptions` + `_flush_bulk` bulk idiom `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L86-L182`; per-panel Tier-2 chunking + `tier:field` fold-in + `malcolm_knowledge` retirement per proposal P2.1/P2.2 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L245-L256`. UUID keyspace is fixed by the `M1-I1-01` corpus contract (Iteration 1).

### M1-I2-04: Hybrid Tier-1 (BM25+kNN) + lazy Tier-2 retrieval + BM25 fallback

- **Description:** Implement the two retrieval paths over `malcolm-ai-grounding`: **Tier-1** = hybrid BM25+kNN filtered `tier:1` via an OpenSearch **normalization/RRF search-pipeline** (GA in 3.x; the image is OpenSearch 3.5.0), with a **BM25-only fallback** when no embedder is deployed (air-gap/field sites — `rag.py` already defaults `method="text"`); **Tier-2** = `term uuid:X` lazy fetch (no vector search) returning the per-panel detail chunks under that `uuid`. Extends `search_knowledge` rather than replacing it. This is the retrieval engine the `@tool`s (`M1-I2-05`) wrap. Implements `prop-grounding-0709/P2.2`.
- **Labels:** opensearch, grounding, python
- **Effort:** M (5–6h)
- **Blocks:** M1-I2-05
- **Blocked by:** M1-I2-01, M1-I2-03
- **Open Questions:** none
- **Notes:** BM25 fallback already exists as the `method="text"` default `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L207-L220`; vector path `…:L196-L206`. Hybrid pipeline requires OpenSearch 3.x `github.inl.gov:SMART/malcolm@89b4dc56:Dockerfiles/opensearch.Dockerfile:L1`. Proposal P2.2: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L249-L256`. True hybrid fusion (RRF) is the net-new bit over today's separate BM25/kNN paths (proposal revision note `…:L556`).

### M1-I2-05: Grounding `@tool`s + tier-hit signal (`search_dashboards`, `get_dashboard_detail`)

- **Description:** Add two thin `@tool` wrappers over `M1-I2-04`'s retrieval: `grounding:search_dashboards` (Tier-1 hybrid → title + uuid + rationale) and `grounding:get_dashboard_detail` (Tier-2 lazy by uuid). Register both in `_DIRECT_TOOLS` so `build_direct_tools` auto audit-wraps + paginates them — matching `@tool("opensearch:search")`. Each tool's return **emits which tier answered** (the `tier_hit` signal) so the corpus-fitness loop (M2/P3) and telemetry (M3/P5) can close the loop. Update the `_DIRECT_TOOL_NAMES` count invariant (the module hardcodes 16; adding two makes 18 — the `len(_DIRECT_TOOL_NAMES) == 16` assertion and its test must move to 18). Implements `prop-grounding-0709/P2.3`.
- **Labels:** grounding, python, integration
- **Effort:** M (5–6h)
- **Blocks:** M1-I2-06
- **Blocked by:** M1-I2-04
- **Open Questions:** none
- **Notes:** Registration idiom + audit-wrapping: `@tool("opensearch:search")` `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/tools.py:L252-L275`; `_DIRECT_TOOLS` tuple `…:L618-L635`; `build_direct_tools` `…:L643-L659`. **Concrete finding:** the count invariant is hardcoded at 16 with a test assertion `len(_DIRECT_TOOL_NAMES) == 16` `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/tools.py:L637-L640` — must become 18 when the two grounding tools are added. Tier-hit emission per proposal P2.3 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L258-L264`.

### M1-I2-06: Grounding retrieval test suite (recall smoke, lazy-by-UUID, tool registration)

- **Description:** Commit a pytest suite covering: (1) **retrieval smoke** — recall on a small seed grounding-query set (query → expected gold dashboard UUID reachable from Tier-1); (2) **lazy-by-UUID** — `get_dashboard_detail` returns the per-panel Tier-2 chunks for a known uuid and issues no vector search; (3) **tool registration** — both grounding tools appear in `build_direct_tools()` and the `_DIRECT_TOOL_NAMES` set/count reflects them; (4) **BM25 fallback** — Tier-1 degrades to BM25 when no embedder is configured; (5) **tier-hit signal emission** — both grounding tools emit the `tier_hit` signal (which tier answered) in their result payload, asserted explicitly because it is load-bearing for M2's corpus-fitness eval (P3) and M3's telemetry (P5). Guards the retrieval layer and the tool surface against regression. Realizes the "tests: retrieval smoke, lazy-by-UUID, tool registration" deliverable of `prop-grounding-0709/P2`.
- **Labels:** grounding, testing, python
- **Effort:** S (3–4h)
- **Blocks:** none
- **Blocked by:** M1-I2-05
- **Open Questions:** none
- **Notes:** Validates `M1-I2-03`/`04`/`05` outputs; the seed-query recall set is the offline precursor to M2/P3's full corpus-fitness qrels (kept a *separate* corpus). Deliverable list: proposal P2 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L268-L272`. Registration invariant asserted against the updated count from `M1-I2-05`.
