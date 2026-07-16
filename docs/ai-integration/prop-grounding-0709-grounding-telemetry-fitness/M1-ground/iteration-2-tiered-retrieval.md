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
  (merging the embedder swap into the mapping would couple the embedder-model
  decision, settled by OQ-001, to the index-topology decision, settled by
  OQ-002 — both resolved 2026-07-13; merging retrieval into the tools
  would blur the rag.py-vs-@tool boundary). No issue exceeds the
  one-third-iteration-capacity cap (~9h). Hours reflect solo-dev +
  Claude-assisted execution. Justified exception to the section-1 8h floor per
  sizing-heuristics section-3.
---

# Iteration 2: Tiered Retrieval

**Milestone:** M1 — ground
**Goal:** Tiered grounding retrieval is operational over OpenSearch: (a) `rag.py` extended to a single `malcolm-ai-grounding` index with `tier`/`uuid`/`title`/`text`/`keywords`/`embedding` (`knn_vector`, **768-d**, `space_type: cosine`) fields, the standalone `malcolm_knowledge` **decommissioned** and field-defs folded in as `tier:field`; (b) the 4096-d `llama3.1:8b` embedder swapped for **`nomic-embed-text` (768-d)** over the existing httpx→Ollama path with `space_type` fixed to **cosine**, which makes a **reindex mandatory** (dimension and `space_type` are both immutable on an existing mapping); (c) Tier-1 = hybrid BM25+kNN filtered `tier:1` (OpenSearch 3.5.0 normalization/RRF pipeline) with BM25 fallback when no embedder is deployed, and Tier-2 = lazy `term uuid:X` fetch; and (d) two `@tool`s — `grounding:search_dashboards` (Tier-1 → title+uuid+rationale) and `grounding:get_dashboard_detail` (Tier-2 lazy by uuid) — registered in `_DIRECT_TOOLS`, auto audit-wrapped, each emitting which tier answered. Verified by a committed retrieval test suite (recall smoke, lazy-by-UUID, tool registration).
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
- **Iteration 1 `M1-I1-07` (corpus vendoring + UUID reconciliation) — hard, cross-iteration** — `M1-I2-03` ingests the **vendored `llm-doc` corpus snapshot** (pinned commit) and relies on its bidirectional UUID-reconciliation check, so the vendoring must land first. Recorded as `Blocked by: (cross-iteration) M1-I1-07` on `M1-I2-03`, reciprocal to `M1-I1-07`'s `Blocks: … M1-I2-03` (per the **OQ-004 resolution, 2026-07-13, rcooley**). cisagov/Malcolm#964 is therefore a **refresh concern, not a blocker**.
- **All Iteration-2 open questions are resolved** — **OQ-001** (embedder + dimension + `space_type`) and **OQ-002** (index topology) were both decided on **2026-07-13 by rcooley**. OQ-001: **`nomic-embed-text`, 768-d, `space_type: cosine`**, and a **reindex off the current 4096-d `l2` vectors is mandatory** (both properties are immutable on an existing mapping). OQ-002: a **single `malcolm-ai-grounding` index** with `tier`/`uuid` **keyword** fields (Tier-1 = hybrid query filtered `tier:1`; Tier-2 = `term uuid:X` in the *same* index — no cross-index join), field-defs folded in as `tier:field`, and the standalone **`malcolm_knowledge` index retired/decommissioned**. Both decisions are folded into `M1-I2-01`, `M1-I2-02`, `M1-I2-03`, and `M1-I2-04`; **no issue in this iteration carries an open OQ.**

## Execution corrections (2026-07-15) — BINDING on M1-I2-03, M1-I2-04, M1-I2-06

Folded in at M1-I2 execution kickoff from the **residual** round-2-review recommendations
(`review-iteration-2-tiered-retrieval.md` — Rec 1 *residual*, Rec 5, Rec 6). The review's
other pre-execution recs were already folded during the 2026-07-14 review-loop closure —
Rec 2 (`field_name`/`category`/`source` retention → `M1-I2-01`), Rec 1's **destructive-path
core** (`build_knowledge_base`/`create_knowledge_index` neutralization → `M1-I2-03` Description
+ regression `M1-I2-06` case 6), Rec 3 (`test_tools.py:L773` anchor → `M1-I2-05`), Rec 4
(`_DIRECT_TOOL_MIN_ARGS` registration → `M1-I2-05`/`06`). These three are the residue. They are
review-recommended **clarifications, not supersessions** of a resolved decision, so no
supersession patch is opened. They override the pre-execution issue text below where they
conflict.

- **(Rec 1 residual — the `search_fields` *read* consumer, distinct from the destructive
  wipe).** Neutralizing `build_knowledge_base` (`M1-I2-03`) closes the *data-loss* half of the
  `malcolm_knowledge` retirement, but the **read** consumer is still unmigrated:
  `mcp/malcolm_server.py:search_fields()` calls `search_knowledge(query, k=k)` with **no tier
  filter** (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/mcp/malcolm_server.py:L742`,
  verified unchanged at `0fffec8e`). After the fold-in the unified index also holds `tier:1`/
  `tier:2` dashboard docs, so an unfiltered field search **ranks dashboard docs as field
  definitions**. **Binding:** `M1-I2-03` must make the `search_fields` path query the unified
  index constrained to **`tier:field`** — reuse the tier-filter mechanism `M1-I2-04` adds to
  `search_knowledge` (pass `tier="field"`); do **not** add a second code path. `M1-I2-06` gains
  a regression case (case 7): with the index populated across all three tiers, `search_fields`
  returns **only** `tier:field` docs — no dashboard docs leak into field-search results.

- **(Rec 5 — the RRF/normalization search-pipeline lifecycle, owned by `M1-I2-04`).** Nothing
  in `rag.py` has ever created an OpenSearch search pipeline; a pipeline is a cluster-level
  object with its own lifecycle. **Binding:** `M1-I2-04` registers the normalization/RRF
  pipeline **idempotently, create-if-absent** (`PUT _search/pipeline/<name>`), with `<name>`
  pinned as a module constant, at **index-bootstrap time** (the same non-destructive bootstrap
  path `M1-I2-03` establishes — *not* on every query). It is a config object with no external
  fetch, so it is **air-gap-safe**; the **BM25-only fallback must not require the pipeline**
  (embedder-less / field sites keep `method="text"`,
  `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L185-L220`).

- **(Rec 6 — `tier:field` docs are embedding-less by default; note in `M1-I2-03`).**
  `ingest_field_descriptions(..., include_embeddings=False)` defaults to **no vectors**
  (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L86-L87,L142-L143`), so the
  folded-in `tier:field` docs legitimately carry a **null/absent `embedding`**. **Binding:**
  this is expected, not a bug — the `M1-I2-01` `knn_vector` mapping must tolerate documents
  **without** an `embedding` field, and the Tier-1 hybrid query (filtered `tier:1`) never
  scores them. State it so it is not rediscovered as a surprise at reindex time.

> **Not file edits:** Rec 7 (`M1-I2-02` can run in a parallel lane — OQ-001 froze the
> dimension to the literal 768, so `Blocked by: M1-I2-01` now encodes intent, not a data
> dependency) is honored in the **execution round plan**, not here. Rec 8 (sub-8h sizing) is
> the accepted initiative-wide convention — **no action**. Rec 9 (stale `M1-I1-07`
> cross-edge prose + `milestone-index.md` pre-resolution OQ leanings) is for the **M1
> milestone re-review**, out of scope for this iteration file.

## Issues

### M1-I2-01: `malcolm-ai-grounding` index mapping & topology

- **Description:** Define the `malcolm-ai-grounding` index mapping — `tier` (keyword), `uuid` (keyword), `title`, `text`, `keywords`, and `embedding` (`knn_vector`, **`dimension: 768`**, **`space_type: cosine`**, HNSW/Lucene as in the existing `create_knowledge_index`) — as a **single tier-filtered index**. **The mapping must also retain the `tier:field` documents' own fields — `field_name` (keyword), `category`, `source`** — which the tier-agnostic field list above omits: the field-defs being folded in are keyed and *ranked* on `field_name`, and dropping it from the unified mapping silently breaks the very `search_fields` path the fold-in is meant to preserve (see Notes) (Tier-1 = hybrid query filtered `tier:1`; Tier-2 = `term uuid:X` against the *same* index, no cross-index join; field-defs folded in as `tier:field`), **decommissioning the standalone `malcolm_knowledge`**. The 768-d/cosine `knn_vector` settings are the `nomic-embed-text` output contract fixed by the OQ-001 resolution; the single-index topology is the OQ-002 resolution. This is the mapping+topology artifact every other issue in the iteration builds on. Implements the index half of `prop-grounding-0709/P2.1` and the topology decision of `prop-grounding-0709/P2`.
- **Labels:** opensearch, grounding, python
- **Effort:** M (5–6h)
- **Blocks:** M1-I2-02, M1-I2-03, M1-I2-04
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** **OQ-001 resolved 2026-07-13 (rcooley): `nomic-embed-text`, 768-d, `space_type: cosine`** — the `knn_vector` mapping is therefore fully specified here, and because both `dimension` and `space_type` are immutable on an existing mapping, the migration off today's `l2`/4096-d vectors (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L60-L67`) is a **mandatory reindex**, owned by `M1-I2-03`. **OQ-002 resolved 2026-07-13 (rcooley): a single `malcolm-ai-grounding` index with `tier`/`uuid` keyword fields; field-defs folded in as `tier:field`; `malcolm_knowledge` retired** — one mapping, one ingest path, one lifecycle, and the Tier-1→Tier-2 hand-off is a `term uuid:X` lookup in the same index. Extends `create_knowledge_index` `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L43-L83`. Proposal P2.1: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L239-L247`. **`field_name` retention (round-2 re-review, 2026-07-14 — verified against code):** the OQ-002 fold-in subsumes the `/mapi/fields` docs into this index as `tier:field`, but those docs carry `field_name` (keyword, `…:api/project/ai/rag.py:L57`), populated at ingest (`…:L137`) and **boosted ×3 in the BM25 path — the highest boost in the query, above `text`'s ×2** (`…:L215`), returned in `_source` and in the result shape (`…:L205`, `…:L236`). A unified mapping without `field_name`/`category`/`source` would fold the documents in while dropping the field their search actually ranks on, silently degrading the MCP `search_fields` tool rather than preserving it. Carry all three.
- **Execution outcome (2026-07-15, commit `733ffc37` on `prop-grounding-0709/M1-I2-01`, merged `e46e2ce3`):** Executed under multi-agent-iteration-execution SOP v1.3. **Purely additive** to `api/project/ai/rag.py` (86 insertions, 0 deletions): new constant `_GROUNDING_INDEX = 'malcolm-ai-grounding'`, pure builder **`_grounding_index_body()`**, and idempotent creator **`create_grounding_index()`** (HEAD-probe → PUT only on 404; **never DELETEs** — realizes review Rec 1's "non-destructive/idempotent" mandate at birth, returning `{"already_exists": True, ...}` on 200). Mapping: `tier`/`uuid` keyword, `title`/`text`/`keywords` text, retained `field_name`/`category`/`source` keyword (Rec 2), `embedding` knn_vector hnsw/lucene **`space_type: cosine`**. **Deviation (ratified):** `embedding.dimension` is bound to `_EMBED_DIM` (still 4096 this round) rather than the literal `768` in the spec — M1-I2-02 flips `_EMBED_DIM`→768 and nothing creates/populates the index until M1-I2-03 (after 02), so the effective creation-time dimension is 768; the hermetic test asserts `dimension == _EMBED_DIM` (structural) so it survives the swap. Scope held: `create_knowledge_index`, `_RAG_INDEX` (still `malcolm_knowledge`/`l2`), `search_knowledge`, `ingest_field_descriptions`, and `mcp/malcolm_server.py` all untouched — the repoint + destructive-path neutralization stay owned by M1-I2-03. New hermetic test `api/project/ai/tests/test_grounding_rag.py` (6 tests, offline, green; opensearch-py 3.1.0 / httpx 0.28.1 / pydantic 2.13.4 venv). **Downstream inherits:** `_GROUNDING_INDEX`, `_grounding_index_body()`, `create_grounding_index()`, and the dimension-via-`_EMBED_DIM` binding.

### M1-I2-02: Dedicated small embedder swap (`get_embedding` + `OLLAMA_EMBED_MODEL`)

- **Description:** Swap the 4096-d `llama3.1:8b` embedder for **`nomic-embed-text` (768-d)** — the model fixed by the OQ-001 resolution — over the **existing httpx→Ollama path**: default `OLLAMA_EMBED_MODEL` (`connections.py:56`) to `nomic-embed-text`, set `_EMBED_DIM = 768` (`rag.py:21`), keep `get_embedding` litellm-free, and add the model to the **air-gap model-bake list** so it is pullable/bakeable via Ollama at field sites. The 768-d output must match the `knn_vector` `dimension` set in `M1-I2-01`. Implements the embedder half of `prop-grounding-0709/P2.1`.
- **Labels:** llm, grounding, python
- **Effort:** S (3–4h)
- **Blocks:** M1-I2-03
- **Blocked by:** M1-I2-01
- **Open Questions:** none
- **Notes:** **OQ-001 resolved 2026-07-13 (rcooley): `nomic-embed-text` 768-d, cosine** — model and dimension are no longer open; `bge-small-en` (384-d) is held in reserve for the most constrained field hardware but is **not** the default, and keeping `llama3.1:8b` was rejected. Current embedder call (httpx→Ollama, no litellm) `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L26-L40`; `_EMBED_DIM=4096` `…:L20-L21`; env `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/connections.py:L56`. Runtime-purity invariant (no runtime litellm) preserved — proposal "What this is not" `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L65-L67`. The swap **forces the reindex** (risk row `…:L469`), which `M1-I2-03` now carries as a hard, unconditional step.
- **Execution outcome (2026-07-15, commit `5e42ac7a` on `prop-grounding-0709/M1-I2-02`, merged `a5b85ab8`):** Executed under SOP v1.3. `connections.py:57` default `OLLAMA_EMBED_MODEL` → `nomic-embed-text` (+ a `# Requires: ollama pull nomic-embed-text` comment mirroring the model-card convention); `rag.py:21` `_EMBED_DIM` 4096→768 (+ comment). `get_embedding` kept litellm-free — request shape `{"model": _EMBED_MODEL, "prompt": text}` unchanged. Because the grounding mapping binds `"dimension": _EMBED_DIM`, the flip auto-propagates the `malcolm-ai-grounding` mapping to 768-d (no hardcoded literal). **Air-gap bake list:** no machine-readable pull-list exists in-repo (models are pulled manually; each `config/models/*.yml` carries its own `# Requires:` line), so bakeability is recorded via the `connections.py` `# Requires:` comment + a one-line note near the `rag.py` bullet in `docs/ai-integration/AI_BRANCH_OVERVIEW.md` (a non-planning doc; in scope). Test suite `test_grounding_rag.py` grew to 7 (added `test_embed_dim_is_768`), green. **M1-I2-03 inherits (important):** `_EMBED_DIM` is a single shared constant, so the OLD `create_knowledge_index` (`malcolm_knowledge`) mapping is ALSO 768-d now — M1-I2-03 must (a) carry the mandatory full reindex this swap forces and (b) retire/neutralize that legacy path as planned rather than assume it is still 4096-d.

### M1-I2-03: Grounding-corpus ingest & reindex migration (`tier:field` fold-in)

- **Description:** Ingest the **vendored `llm-doc` dashboard corpus** (the in-tree snapshot at the pinned commit produced by `M1-I1-07`) into `malcolm-ai-grounding` with embeddings from the new `nomic-embed-text` embedder: Tier-1 concise docs (`tier:1`, title/uuid/viz-list/fields-of-interest) and Tier-2 detail (`tier:2`) **chunked per-panel under the parent `uuid`**. Two migration steps are **mandatory, not conditional**: (1) a **full reindex** — the OQ-001 embedder swap moves the vectors from 4096-d/`l2` to **768-d/cosine**, and both `dimension` and `space_type` are immutable on an existing mapping, so every document must be re-embedded and re-written into the new index (no in-place upgrade path exists); and (2) **folding the current `/mapi/fields` field-defs ingest in as `tier:field` documents and decommissioning the standalone `malcolm_knowledge` index** — its content is subsumed by the `tier:field` docs in the unified index, leaving one ingest path and one lifecycle (OQ-002). Reuse the existing bulk-ingest + refresh machinery in `rag.py`. **Third, and mandatory: neutralize the destructive `create_knowledge_index()` path before repointing `_RAG_INDEX`.** `create_knowledge_index()` is a **delete-then-put** (`DELETE {_OS_URL}/{_RAG_INDEX}` immediately followed by `PUT`), and it is reachable from the **MCP surface** — `mcp/malcolm_server.py:build_knowledge_base()` calls it unconditionally and is exposed as an MCP tool alongside `search_knowledge` (as `search_fields`). Once `_RAG_INDEX` points at `malcolm-ai-grounding`, **any invocation of `build_knowledge_base` silently drops the entire grounding corpus** and rebuilds the index with field-defs only — a total, unrecoverable loss of Tier-1/Tier-2 content with no error raised. The migration must therefore either (a) make index creation non-destructive / idempotent (create-if-absent, refusing to delete a populated grounding index), or (b) rewrite `build_knowledge_base` into a `tier:field`-scoped **partial** re-ingest that never deletes the index — and in either case update its hardcoded `"index": "malcolm_knowledge"` return value. This produces the populated index the retrieval logic (`M1-I2-04`) queries. Implements the ingest/reindex half of `prop-grounding-0709/P2.1`.
- **Labels:** opensearch, grounding, python
- **Effort:** M (5–6h)
- **Blocks:** M1-I2-04
- **Blocked by:** M1-I2-01, M1-I2-02, (cross-iteration) M1-I1-07
- **Open Questions:** none
- **Notes:** **OQ-001 resolved 2026-07-13 (rcooley): `nomic-embed-text` 768-d, cosine — the reindex off the current 4096-d `l2` vectors is mandatory**, so the migration is a hard requirement of this issue rather than a conditional step. **OQ-002 resolved 2026-07-13 (rcooley): single tier-filtered index; field-defs folded in as `tier:field`; `malcolm_knowledge` retired** — decommissioning that index (and its divergently-maintained knowledge store) is part of this migration, not a follow-up. **OQ-004 resolved 2026-07-13 (rcooley): the corpus is vendored in-tree at a pinned commit** — hence the reciprocal cross-iteration edge to `M1-I1-07` (which lists `Blocks: … M1-I2-03`): this ingest consumes the vendored snapshot and its bidirectional UUID-reconciliation check, so the vendoring lands first; cisagov/Malcolm#964 is a refresh concern, not a blocker. Reuses `ingest_field_descriptions` + `_flush_bulk` bulk idiom `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L86-L182`; per-panel Tier-2 chunking + `tier:field` fold-in + `malcolm_knowledge` retirement per proposal P2.1/P2.2 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L245-L256`; embedder-swap-forces-reindex risk row `…:L469`. UUID keyspace is fixed by the `M1-I1-01` corpus contract (Iteration 1). **Destructive-reindex hazard (surfaced by the round-2 re-review, 2026-07-14 — verified against code):** `create_knowledge_index` deletes before it puts (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L74-L80`), and the MCP tool `build_knowledge_base` calls it unconditionally then hardcodes `"index": "malcolm_knowledge"` in its result (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/mcp/malcolm_server.py:L746-L761`; the sibling `search_knowledge` MCP tool is exposed as `search_fields` at `…:L728-L743`). This file is **not** referenced anywhere else in the iteration — retiring `malcolm_knowledge` without touching it converts an operator's routine "rebuild the knowledge base" into silent destruction of the grounding corpus. `M1-I2-06` carries the regression test (an index populated with `tier:1`/`tier:2` docs must survive a `build_knowledge_base` call). **Execution corrections (2026-07-15, see the Execution-corrections block above):** (a) also migrate the `search_fields` *read* path — `mcp/malcolm_server.py:search_fields()` (`…:L729-L743`) currently calls `search_knowledge(query, k=k)` with no filter, so post-fold-in it must constrain to `tier:field` via the `M1-I2-04` tier-filter (Rec 1 residual; `M1-I2-06` case 7 guards it); (b) the folded-in `tier:field` docs are ingested **without embeddings** (`include_embeddings=False`, `…:api/project/ai/rag.py:L86-L87`), so they carry a null/absent `embedding` — expected, and the `M1-I2-01` mapping must tolerate it (Rec 6).

### M1-I2-04: Hybrid Tier-1 (BM25+kNN) + lazy Tier-2 retrieval + BM25 fallback

- **Description:** Implement the two retrieval paths over `malcolm-ai-grounding`: **Tier-1** = hybrid BM25+kNN filtered `tier:1` via an OpenSearch **normalization/RRF search-pipeline** (GA in 3.x; the image is OpenSearch 3.5.0), with a **BM25-only fallback** when no embedder is deployed (air-gap/field sites — `rag.py` already defaults `method="text"`); **Tier-2** = `term uuid:X` lazy fetch (no vector search) returning the per-panel detail chunks under that `uuid`. Extends `search_knowledge` rather than replacing it. This is the retrieval engine the `@tool`s (`M1-I2-05`) wrap. Implements `prop-grounding-0709/P2.2`.
- **Labels:** opensearch, grounding, python
- **Effort:** M (5–6h)
- **Blocks:** M1-I2-05
- **Blocked by:** M1-I2-01, M1-I2-03
- **Open Questions:** none
- **Notes:** **OQ-002 resolved 2026-07-13 (rcooley)** clarifies both paths against the *single* index: Tier-1 is the `tier:1`-filtered hybrid query and Tier-2 is a `term uuid:X` fetch **in the same index — no cross-index join**. BM25 fallback already exists as the `method="text"` default `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L207-L220`; vector path `…:L196-L206`. Hybrid pipeline requires OpenSearch 3.x `github.inl.gov:SMART/malcolm@89b4dc56:Dockerfiles/opensearch.Dockerfile:L1`. Proposal P2.2: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L249-L256`. True hybrid fusion (RRF) is the net-new bit over today's separate BM25/kNN paths (proposal revision note `…:L556`). **Execution correction (2026-07-15, see the Execution-corrections block above):** register the normalization/RRF **search pipeline** idempotently (**create-if-absent**, `PUT _search/pipeline/<name>`, `<name>` a pinned module constant) at **index-bootstrap time** on the same non-destructive bootstrap path `M1-I2-03` establishes — *not* per-query; it is an air-gap-safe cluster config object, and the **BM25-only fallback must not require it** (Rec 5).

### M1-I2-05: Grounding `@tool`s + tier-hit signal (`search_dashboards`, `get_dashboard_detail`)

- **Description:** Add two thin `@tool` wrappers over `M1-I2-04`'s retrieval: `grounding:search_dashboards` (Tier-1 hybrid → title + uuid + rationale) and `grounding:get_dashboard_detail` (Tier-2 lazy by uuid). Register both in `_DIRECT_TOOLS` so `build_direct_tools` auto audit-wraps + paginates them — matching `@tool("opensearch:search")`. Each tool's return **emits which tier answered** (the `tier_hit` signal) so the corpus-fitness loop (M2/P3) and telemetry (M3/P5) can close the loop. Update the `_DIRECT_TOOL_NAMES` count invariant (the module hardcodes 16; adding two makes 18 — the `len(_DIRECT_TOOL_NAMES) == 16` assertion and its test must move to 18). Implements `prop-grounding-0709/P2.3`.
- **Labels:** grounding, python, integration
- **Effort:** M (5–6h)
- **Blocks:** M1-I2-06
- **Blocked by:** M1-I2-04
- **Open Questions:** none
- **Notes:** Registration idiom + audit-wrapping: `@tool("opensearch:search")` `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/tools.py:L252-L275`; `_DIRECT_TOOLS` tuple `…:L618-L635`; `build_direct_tools` `…:L643-L659`. **Concrete finding:** the count invariant is hardcoded at 16 and must become 18 when the two grounding tools are added. **Anchor correction (round-2 re-review, 2026-07-14):** `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/tools.py:L637-L640` is a **comment**, not an assertion — the executable check that will actually fail is `assert len(direct_names) == 16` in `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/test_tools.py:L773` (`test_f_all_direct_tools_present_after_pipeline`, whose docstring also says "All 16 direct tool names"). Update the test, not just the module. **Silent-coverage gap (same re-review):** `_DIRECT_TOOL_MIN_ARGS` (`…:api/project/ai/tests/test_tools.py:L103`) is a hand-maintained dict, and the audit-wrap tests parametrize over **its keys** rather than over the live tool registry (`…:L199`, `…:L217`) — so two tools added to `_DIRECT_TOOLS` but *not* to that dict **silently skip audit-wrap coverage instead of failing**. This issue's "auto audit-wrapped" claim is therefore untested for exactly the tools it adds unless both grounding tools are also registered in `_DIRECT_TOOL_MIN_ARGS`. Do that here; `M1-I2-06` case (3) asserts it. Tier-hit emission per proposal P2.3 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L258-L264`.

### M1-I2-06: Grounding retrieval test suite (recall smoke, lazy-by-UUID, tool registration)

- **Description:** Commit a pytest suite covering: (1) **retrieval smoke** — recall on a small seed grounding-query set (query → expected gold dashboard UUID reachable from Tier-1); (2) **lazy-by-UUID** — `get_dashboard_detail` returns the per-panel Tier-2 chunks for a known uuid and issues no vector search; (3) **tool registration** — both grounding tools appear in `build_direct_tools()` and the `_DIRECT_TOOL_NAMES` set/count reflects them; (4) **BM25 fallback** — Tier-1 degrades to BM25 when no embedder is configured; (5) **tier-hit signal emission** — both grounding tools emit the `tier_hit` signal (which tier answered) in their result payload, asserted explicitly because it is load-bearing for M2's corpus-fitness eval (P3) and M3's telemetry (P5); and (6) **destructive-rebuild regression (guards `M1-I2-03`)** — an index populated with `tier:1`/`tier:2` grounding docs **survives a `build_knowledge_base()` call**, with its grounding content still present and retrievable afterwards; and (7) **field-search tier isolation (guards the `search_fields` read-path migration, Rec 1 residual — see the Execution-corrections block)** — with the unified index populated across `tier:1`/`tier:2`/`tier:field`, the MCP `search_fields` path returns **only** `tier:field` documents, with no dashboard docs leaking into field-search results. Case (6) is the guard on the single most dangerous seam in the iteration (the MCP `build_knowledge_base` → `create_knowledge_index` delete-then-put path): it must **fail** against today's code and pass only once `M1-I2-03` neutralizes it. Case (3) must additionally assert **audit-wrap coverage** for the two new tools, not merely their presence — see Notes. Guards the retrieval layer and the tool surface against regression. Realizes the "tests: retrieval smoke, lazy-by-UUID, tool registration" deliverable of `prop-grounding-0709/P2`.
- **Labels:** grounding, testing, python
- **Effort:** S (3–4h)
- **Blocks:** none
- **Blocked by:** M1-I2-05
- **Open Questions:** none
- **Notes:** Validates `M1-I2-03`/`04`/`05` outputs; the seed-query recall set is the offline precursor to M2/P3's full corpus-fitness qrels (kept a *separate* corpus). Deliverable list: proposal P2 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L268-L272`. Registration invariant asserted against the updated count from `M1-I2-05` — the live assertion is `assert len(direct_names) == 16` at `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/test_tools.py:L773`, which becomes 18. **Case (3) must assert audit-wrap coverage, not just presence:** the existing audit-wrap tests parametrize over the hand-maintained `_DIRECT_TOOL_MIN_ARGS` dict (`…:api/project/ai/tests/test_tools.py:L103`, consumed at `…:L199` and `…:L217`), so a tool absent from that dict is **skipped silently rather than failing** — assert both grounding tools are actually present in it. **Case (6)** guards the destructive-rebuild hazard documented in `M1-I2-03` (`create_knowledge_index`'s delete-then-put at `…:api/project/ai/rag.py:L74-L80`, reachable from the MCP tool `build_knowledge_base` at `…:api/project/ai/mcp/malcolm_server.py:L746-L761`).
