# Synthesis & Boundary Statement — prop-grounding-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 4
**Date**: 2026-07-09
**Inputs**: `00-scope-statement.md`, `01-prior-art-and-boundary.md`,
`03-research-dispatch.md` (5 Phase-3 slices).

## Plain-language synthesis (frames the proposal Background)

Formalizing roadmap Initiative A looked like three greenfield builds. Phase-3
research found the opposite: **the substrate already carries the spine of all three
milestones.** `api/project/ai/rag.py` already runs an OpenSearch k-NN index with
hybrid BM25+kNN retrieval and litellm-free Ollama embeddings; `config/dashboards/*.yml`
is already a UUID-keyed dashboard catalog; `tests/benchmark_models.py` already sweeps
model size and quantization and averages runs; and the audit/traces/checkpoints index
machinery plus the Dashboards saved-object shipping pipeline already exist. Initiative
A is therefore **assembly + extension against a corpus keyed on dashboard UUIDs**, not
a from-scratch RAG/telemetry/benchmark stack — which materially shrinks the effort and
de-risks it. The three milestones reduce to: **M-A1** wire Seth's `llm-doc` corpus into
the existing retrieval as tiers + a generated Tier-0 nav index; **M-A3** point the
existing benchmark at `prop-dspy-route-0709/P1`'s versioned corpus and add a
hardware/quant fitness matrix plus a corpus-shape eval; **M-A2** add one purpose-built
telemetry index + dashboards + retention, reusing the shipped index and saved-object
plumbing.

## Per-milestone recommendation

| Milestone | Becomes (given repo findings) | Reuses | Net-new |
|---|---|---|---|
| **M-A1** Grounding RAG | Extend `rag.py`'s k-NN/hybrid search to a single `malcolm-ai-grounding` index with `tier`/`uuid` fields; swap the 4096-d `llama3.1:8b` embedder for a small dedicated one (`nomic-embed-text` 768 / `bge-small` 384); build-time Tier-0 YAML generator + UUID-keyed override merge; two `@tool`s | `rag.py:44-236`, `config/dashboards/*.yml`, `PromptCatalog`/`DashboardCatalog` merge idiom, `@tool`+`_DIRECT_TOOLS` (`tools.py:252,618`), `render_tool_prompt` (`prompts.py:69`) | Tier-0 generator, override-merge, dashboard tiers 1/2, embedder swap+reindex, prompt-budget assertion, corpus contract w/ Seth |
| **M-A3** Fitness eval + matrix | Thin `matrix_runner.py` consuming `prop-dspy-route-0709/P1` corpus + `route_metric`; add `hardware_class` + real inference telemetry + Q5_K_M; separate corpus-fitness eval (N formats × M models) scored by UUID qrels | `benchmark_models.py` sweeps/averaging (`:113,133-142,248,580,753`), P1 corpus/scorer/CI-floor, UUID-keyed catalog | Hardware-class harness (tok/s, VRAM, cold/warm, p50/p95), quant metadata on cards, format-variant renderer, qrels scorer, rendered whitepaper matrix |
| **M-A2** Telemetry | New `malcolm_ai_telemetry-*` fact-table index (**underscore**, OQ-003 resolved), rollover+ISM; operator + agent-introspection dashboards; write-time redaction + query hashing | shipped `malcolm_ai_audit/traces/checkpoints` templates + bootstrap (`bootstrap.py:117,182`), `_redact_params` (`middleware/audit.py:162`), saved-object pipeline (`shared-object-creation.sh:225,590`) | Telemetry schema, producer drain from deferred audit write, ISM retention policy, two dashboard bundles, introspection tool |

## Boundary statement (path:line cited)

**vs `prop-dspy-route-0709` (stable sibling)** — it owns *measuring and optimizing the
routing decision*; this proposal owns *grounding the agent in the Malcolm corpus (A1),
evaluating corpus-shape & model fitness (A3), and the agent-telemetry infrastructure
(A2)*. Specifically:

- The **eval-harness mechanics** (versioned corpus store, CI floor gate, `param_score`,
  routing-accuracy metric) are owned by `prop-dspy-route-0709/P1`
  (`docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:79-82`). M-A3
  **consumes** them; the sibling itself states "P1 produces the harness the matrix runs
  on" (`2026-06-10-post-cutover-roadmap-exec-summary.md:65`).
- The **DSPy optimizer** (MIPROv2/GEPA, artifact bake) is owned by
  `prop-dspy-route-0709` (`dspy-optimized-routing-07-09-2026.md:88-91`). Out of scope
  here.
- The sibling's **T6 routing-telemetry producer** writes into A2's index
  (`dspy-optimized-routing-07-09-2026.md:251-256`, cross-cutting row `:152`). This
  proposal **owns the index/pattern (M-A2)**; the sibling is a co-producer that aligns
  to the `malcolm_ai_telemetry-*` name M-A2 fixes.
- The sibling's **routing corpus** `tests/eval/corpus/*.jsonl`
  (`dspy-optimized-routing-07-09-2026.md:186`) stays distinct from M-A3's
  `tests/eval/corpus_fitness/`; two corpora, one harness.

**vs `prop-langgraph-0513` (implementing sibling)** — it owns the routing substrate
(`StateGraph`, `safety_*`, `ToolSelection`, `render_tool_prompt`, `fallback_chain`,
`benchmark_models.py`) (`dspy-optimized-routing-07-09-2026.md:454-457`). M-A1 registers
retrieval `@tool`s on the existing tool surface and injects a Tier-0 block into the
existing prompt assembly — **no node-topology change**; the model-card schema addition
(quant metadata) is additive and loader-compatible, mirroring the sibling's own
`temperature`/`seed` addition (`dspy-optimized-routing-07-09-2026.md:149`).

**vs roadmap Initiative A (the DRAFT being formalized)** — this proposal **is** the
formalization of Initiative A (A1+A2+A3) minus the eval-harness-mechanics slice already
ceded to `prop-dspy-route-0709`. It files a supersession patch marking A1/A2/A3 owned
here.

## Supersession candidates (→ Phase 7 patch list)

1. **Roadmap A1** (`2026-06-10-post-cutover-roadmap-exec-summary.md:32-45`) — mark
   "formalized by `prop-grounding-0709/P1–P2`".
2. **Roadmap A2** (`…:47-54`) — mark "formalized by `prop-grounding-0709/P5`"; record
   the OQ-003 naming resolution (`malcolm_ai_telemetry-*`, underscore) at the roadmap
   source since the hyphen spelling there is the outlier.
3. **Roadmap A3 residual** (`…:56-74`) — the matrix + corpus-fitness eval; mark
   "formalized by `prop-grounding-0709/P3–P4`", complementing the existing
   `prop-dspy-route-0709` harness-mechanics marker already in that section.
4. **Roadmap open questions** (`…:172-175`) — OQ "telemetry retention & PII" and OQ
   "telemetry index coupling" now **owned** by M-A2; mark resolved-in-`prop-grounding-0709`.

## Cross-cutting integration points (→ proposal section)

| Integration point | Consumers | Producers | Constraint |
|---|---|---|---|
| `malcolm_ai_telemetry-*` index (OQ-003) | operators, agent introspection, roadmap A2 dashboards, corpus-fitness loop | **M-A2** (owner); `prop-dspy-route-0709/T6` (co-producer) | Underscore name fixed by M-A2 **before** T6 ships, else rename (`prop-dspy-route-0709/audit-report.md:26`) |
| `prop-dspy-route-0709/P1` harness (corpus store, `route_metric`/`param_score`, eval store, CI floor) | **M-A3** matrix + corpus-fitness eval | `prop-dspy-route-0709/P1` | Consume, never fork; keep corpora separate |
| UUID-keyed dashboard catalog (`config/dashboards/*.yml`) | Tier-0 generator, corpus-fitness qrels, grounding index key, matrix routing target | existing catalog; Seth `llm-doc` (#964) | UUID drift between in-repo catalog and `dashboards-reference.md` must be reconciled |
| `llm-doc` corpus contract (cisagov/Malcolm#964) | M-A1 ingest | Seth (cross-fork) | Stable per-dashboard anchors/frontmatter + stable UUIDs |
| Model-card schema (`config/models/catalog.py`, `ModelDef`) | `factory`, `safety`, `benchmark_models`, M-A3 | **M-A3** (adds `quant_tier`/`params_B`/`size_GB`) | Additive, optional, backward-compatible w/ ~28 cards + `prop-langgraph-0513` loader |
| Prompt surface (`render_tool_prompt` + Tier-0 block) | `safety_single`/`two_step`, `benchmark_models` | **M-A1** (Tier-0), DSPy-baked after `prop-dspy-route-0709/P6` | Preserve the `render_tool_prompt` contract (`prompts.py:69`); add build-time token budget |

## Open decisions carried into the proposal (Open Questions)

1. Embedder + dimension + `space_type` (cosine vs current `l2`) — fixes the
   `knn_vector` mapping and forces a reindex.
2. Single `malcolm-ai-grounding` index (tier/uuid fields) vs per-tier indices; retire
   `malcolm_knowledge`?
3. Tier-0 area grouping source: reuse `config/dashboards/*.yml` split (recommended) vs
   corpus H1/H2 vs maintained keyword→area map.
4. Corpus-fitness source-of-truth: in-repo `config/dashboards/*.yml` now vs switch to
   `dashboards-reference.md` (#964) later; UUID-drift reconciliation.
5. Matrix runner home: extend `benchmark_models.py` in place vs thin `matrix_runner.py`
   (recommended); hardware provisioning + VRAM/tok-s telemetry source (Ollama API vs NVML).
6. Telemetry same-cluster vs isolated (roadmap OQ `:174`) — recommend same-cluster for
   introspection, note the failure-mode coupling; retention window + redaction depth as
   customer-tunable env vars vs fixed.
7. Corpus-fitness `tier_expected` labeling source (eval-corpus join vs runtime heuristic).
