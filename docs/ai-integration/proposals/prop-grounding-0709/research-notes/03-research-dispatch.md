# Phase 3 Research Dispatch — prop-grounding-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 3
**Date**: 2026-07-09
**Method**: 5 parallel `general-purpose` research agents, one per near-independent
slice, each briefed with the scope, boundary constraints (runtime-purity,
consume-don't-rebuild the `prop-dspy-route-0709/P1` harness, OQ-003), and repo
anchors. Condensed capture below; each slice's full recommendation is folded into
`02-synthesis-and-boundary.md`.

## Slice 1 — Tier-aware RAG over OpenSearch (→ M-A1)

**Headline:** A1 is **extend, not greenfield.** `api/project/ai/rag.py` already ships a
`malcolm_knowledge` k-NN index (`knn_vector`, HNSW, Lucene engine, `rag.py:44-71`)
with a `search_knowledge(query, k, method)` supporting **both BM25 (`text`) and kNN
(`vector`)** (`rag.py:186-236`), embedding over **raw httpx to Ollama** (litellm-free,
`rag.py:32-36`) — today `llama3.1:8b`@4096-dim ingesting *field* descriptions.

- **Retrieval:** hybrid BM25+kNN via an OpenSearch normalization/RRF search-pipeline
  (GA in 3.x); BM25 fallback when no embedder deployed.
- **Embedder ranking:** (b) Ollama dedicated small embedder (`nomic-embed-text` 768-d
  or `bge-small-en` 384-d) **>** (c) `any-llm` embeddings (portability adapter) **>**
  (a) OpenSearch ml-commons native (fallback for non-Ollama sites; ONNX/TorchScript
  bundling + JVM memory cost). Swap off `llama3.1:8b`@4096 — wasteful.
- **Storage:** single `malcolm-ai-grounding` index, `tier`/`uuid` keyword fields;
  Tier 1 = hybrid query filtered `tier:1`; Tier 2 = `term uuid:X` lazy; fold field-defs
  in as `tier:field`, retiring standalone `malcolm_knowledge`. Tier 0 is **not** an
  index (prompt-injected).
- **Tool surface:** two `@tool`s `grounding:search_dashboards` + `grounding:get_dashboard_detail`,
  thin wrappers over rag.py, registered in `_DIRECT_TOOLS` (`tools.py:618`) so
  `build_all_tools` auto audit-wraps them — matching `@tool("opensearch:search")`
  (`tools.py:252`).
- **Env:** OpenSearch **3.5.0** (`Dockerfiles/opensearch.Dockerfile:1`), k-NN core
  plugin present (rag.py proves it).

## Slice 2 — Tier 0 nav-index auto-generation (→ M-A1)

**Headline:** build-time generator → `tier0.index.yml` (`# DO NOT EDIT`) **deep-merged**
with hand-authored `tier0.overrides.yml` keyed by UUID. Reuses the repo's existing
glob-and-merge idiom (`PromptCatalog._discover`, `DashboardCatalog._discover_dashboards`,
`config/dashboards/catalog.py:43`).

- **Generation:** markdown-AST parse (markdown-it-py/mistune), H2/H3 → dashboard entry
  (`title`,`uuid`,`tier`,`pointer`,`hint`,`fields_of_interest`); group into
  capability-areas by reusing the existing `config/dashboards/*.yml` file split
  (protocols/ics/security/files/…) — zero new taxonomy.
- **Overrides:** separate-file deep-merge wins over sentinel-regions / per-entry keys;
  carries an `additions:` block for synthetic areas with no backing doc (the
  "agent-skills-subsumed-into-Tier-0" hand hints).
- **Prompt loading:** slots between `_SYSTEM_HEADER` (`prompts.py:10`) and the tool
  list, replacing the thin `{dashboard_topics}` line (`prompts.py:32,46,65`);
  assembled into `system_text` at `agent/safety.py:641`. **No token accounting exists
  today** (`max_tokens` governs generation only) → add a build-time size assertion.
  Keep UUIDs resolution-only (the "route by name NOT a UUID" rule already exists,
  `prompts.py:39`); prompt-cache the static block.
- **Prior art:** `llms.txt` (one-line-desc-per-pointer, section-size cap) + Anthropic
  **Agent Skills** progressive disclosure (Level-1 metadata always-loaded = Tier 0→1→2).

## Slice 3 — Model-fitness matrix methodology (→ M-A3)

**Headline:** `benchmark_models.py` is **~80% of the runner already** — drives
`compile_graph()` end-to-end, sweeps size (`--spectrum`) + quant (`--quant`), auto-pulls/
warms Ollama, averages `--runs` into mean+range.

- **Consume P1 (4 interfaces):** versioned corpus store (replace hardcoded
  `BENCHMARK_QUERIES`, `:89-105`, score **held-out test split** only); shared
  `route_metric`/`param_score` (replace boolean `has_params`, `:432`); the
  `compile_graph(MemorySaver())` scoring path (`:601`); the CI floor baseline JSON.
- **Quant:** `QUANT_MODELS` already sweeps q3_K_M/q4_K_M/q6_K/q8_0/fp16 (`:133-142`)
  via real Ollama tags + auto-pull; **add Q5_K_M** (Q4→Q5 is where structured-output
  quality recovers) and consider IQ4_XS; anchor to fp16 ceiling. Cards lack quant
  metadata (`ModelDef.__slots__` `catalog.py:40-42` has no `quant_tier`/`params_B`/
  `size_GB`) → derive from tag + `/api/show`.
- **Hardware dimension (net-new):** `OLLAMA_URL` already parameterized (`:580`) so
  same corpus runs per class; ADD `hardware_class` tag, real tokens/sec (Ollama
  `eval_count`/`eval_duration`), peak VRAM (NVML/`nvidia-smi` or `/api/ps`),
  cold-vs-warm (warmup load time is measured then discarded, `:248-260`), latency
  percentiles. **Accuracy is hardware-invariant; latency/VRAM are per-class.** Cells
  that exceed a class VRAM budget render **"N/A — exceeds class budget"** (extend the
  fail-soft skip `:612-628`).
- **Rendering:** cell = `route_score ± CI`, `param_score`, p50/p95, tok/s, peak VRAM,
  fits-class; `--runs` mean+range (`:753-770`) upgraded to CI = credibility backbone;
  "recommended model per hardware class" = argmax route_score s.t. fits+latency budget.
  Whitepaper shape; refresh **quarterly** + event-driven (corpus bump / new card / P6
  DSPy-baked prompt). **Recommend a thin `matrix_runner.py`** importing P1 loader +
  `route_metric` + Ollama lifecycle helpers, over extending the CLI in place.

## Slice 4 — Corpus-fitness eval design (→ M-A3, seeds A1 + A2 loop)

**Headline:** two-factor sweep **N grounding-format variants × M models**, reusing P1's
loader/eval-store/runner against a **separate** corpus + a **different** scorer. Ground
truth already in-tree: `config/dashboards/*.yml` is UUID-keyed
(`protocols.yml:5` `2cf94cd0-…: DNS` with `primary_fields`/`field_hints`/
`pivot_affordances`, loaded `config/dashboards/catalog.py:27`). Seth's
`dashboards-reference.md` is an alternate rendering of the **same UUID keyspace** — no
new labels needed.

- **"Corpus formats" = a corpus-variant build config** (`tests/eval/corpus_fitness/
  formats/<id>.yml`) deterministically rendered via `build_dashboard_topics_str`/
  `render_tool_prompt` (`prompts.py:65,69,150`). Axes: verbosity (terse↔verbose),
  fields-of-interest on/off, chunk granularity, tier scope (T1-only↔T1+T2),
  anti-examples on/off, pivot-affordances on/off. N = curated subset of the cross
  product; `format_id` added to the JSONL record (like `run_index` `:681`).
- **Metric (judge-free CI):** retrieval correctness = **recall@k / MRR / nDCG** on gold
  UUIDs (pure IR, deterministic); end-to-end = **UUID-citation exact-match**. Differs
  from sibling `route_score` (5-way shortcut exact-match `:433`) — corpus-fitness's
  label space is dozens of UUIDs and its independent variable is corpus *shape*. Any
  LLM-judge stays **optional, non-gating, Anthropic-portable**.
- **Feeds A1/A2:** best-scoring format per model-class = the A1 Tier-1 shape decision;
  per-query **tier-attribution** (gold reachable from T1 vs only T2 vs missed) is the
  offline mirror of A2's closed-loop signal → same `malcolm_ai_telemetry-*` schema.
- **Reuse w/o coupling:** reuse loader/eval-store/runner/telemetry; net-new = second
  corpus dir + format-variant renderer + retrieval/citation scorer. Keep the two
  corpora physically separate (routing `tests/eval/corpus/*.jsonl` vs corpus-fitness).
- **Prior art:** BEIR/TREC qrels backbone (offline, deterministic); RAGAS *definitions*
  only (its default judge is cloud/LLM-heavy); pin embeddings to Ollama (offline).

## Slice 5 — A2 telemetry index & dashboards (→ M-A2)

**Headline + OQ-003 verdict:** ship a **new purpose-built fact-table index named
`malcolm_ai_telemetry-*` (underscore)**, overriding the roadmap's hyphen. Repo-wide
convention is `snake_case-suffix`: `arkime_sessions3-*`/alias `malcolm_network`
(`config/opensearch.env.example:45,47`), `malcolm_beats_*` (`:63`), and shipped AI
indices `malcolm_ai_audit-*` (`audit.py:22`), `malcolm_ai_traces-*` (`agent/tracing.py:101`),
`malcolm_ai_checkpoints-*` (`agent/checkpoint/index_template.json:2`). The hyphen was
**never written** (prose only, `dspy:152,253`) → **migration cost zero**.

- **Schema (don't extend traces/checkpoints):** `traces` is OTel/Data-Prepper-locked
  `dynamic:true` (`traces_index_template.json:5`); `checkpoints` is `dynamic:strict`
  opaque blobs (`index_template.json:14,22`). Telemetry = denormalized fact table, one
  doc per audit-entry/tool-call/HITL/route, `traceId`+`thread_id` join keys. Fields
  (mostly keyword): `event_type` (`ask|tool_call|hitl_decision|route`), `node_name`,
  `tool_name`, `params_redacted`, `outcome`, `size`, `user_decision`, `destructive`,
  `duration_ms`, `model_id`, `surface`, + **corpus-fitness:** `tier_hit`,
  `tier_expected`, `tier_correct`, `route_confidence`. Mirrors existing
  `_build_result_summary` (`middleware/audit.py:258`) + `AuditEntry.user_decision_for_
  destructive_tools` (`state.py:58`). **Rollover alias + ISM** (traces precedent
  `agent/tracing.py:380`), registered at bootstrap (`agent/checkpoint/bootstrap.py:117,182`).
- **Dashboards:** ship as saved-object ndjson bundles via
  `dashboards/scripts/shared-object-creation.sh` (`:225` convert, `:590` import,
  `:504,546` index-pattern). Operator pack (tool volume, HITL override rate,
  `outcome:error` stalls, latency by model, timeline) + agent-introspection
  (`query_hash`+`tier_hit` "seen this before?" surfaced as a retrieval tool).
- **Retention/PII (closes roadmap OQ `:175`):** ship an ISM policy (rollover→delete,
  ~30–90d) — AI indices ship with **no policy today** (`docs/index-management.md`).
  Redact at write via `middleware/audit.py:_redact_params` (`:162`); **hash raw query
  → `query_hash`** so introspection dedup survives without persisting field-site query
  text; keep human-readable query in a shorter-lived field.
- **Producer bridge:** audit middleware currently appends `AuditEntry` in-memory and
  **defers** the OpenSearch write (`middleware/audit.py:52-68`) → needs a graph-end
  drain / async wrapper (decide in the proposal).

## Cross-slice convergences (feed Phase 4)

- **The repo already carries the spine.** rag.py (k-NN+hybrid+Ollama), the UUID-keyed
  `config/dashboards/*.yml` catalog, `benchmark_models.py` (sweeps+averaging), the
  audit/traces/checkpoints index machinery, and the saved-object shipping pipeline all
  exist. Initiative A is **assembly + extension**, materially smaller than a greenfield
  read of the roadmap implies.
- **UUIDs are the universal ground truth** — Tier 0 pointers, corpus-fitness qrels, the
  grounding index key, and the matrix's routing target all key on dashboard UUIDs.
- **Runtime-purity holds naturally** — embeddings over httpx→Ollama, evals judge-free,
  benchmark/matrix are dev CLIs; no litellm on any runtime path.
- **`malcolm_ai_telemetry-*` (underscore) is the single naming decision** that unblocks
  the sibling's T6 producer and the corpus-fitness closed loop.
