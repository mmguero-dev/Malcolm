# Proposal: Grounding RAG, AI Telemetry & Model-Fitness (Roadmap Initiative A)

**Date**: 2026-07-09
**Status**: Stable
**Stabilized**: 2026-07-09
**Branch**: `langchain-poc` (proposal authored on this branch; implementation branches `prop-grounding-0709/<phase-slug>` derive from it after the downstream planning SOP runs)
**Slug**: `prop-grounding-0709`
**SOP version**: research-and-proposal-authoring v1.2
**Downstream**: `hierarchical-initiative-planning` SOP (planning tree path: `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/`)

## Background

The LangGraph migration (`prop-langgraph-0513`, M1–M3) gave Malcolm a production-grade
agent substrate — idiomatic `StateGraph`, checkpointer, audit middleware, HITL gate,
MCP tool surface — but it does **not yet deliver customer-visible AI value beyond
parity** with the prior hand-rolled loop
(`docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md:14`).
The post-cutover roadmap proposed two paired initiatives to change that; its
eval-harness-mechanics + DSPy-optimizer slice was already carved into the stable
`prop-dspy-route-0709`. **This proposal formalizes the rest of roadmap Initiative A**:
grounding the agent in Malcolm's own reference corpus (**A1**), evaluating which corpus
shape and which model fit which hardware (**A3**), and projecting agent activity into
Malcolm-native telemetry (**A2**).

The agent today is **ungrounded**. Its only knowledge of Malcolm's ~120 dashboards is a
flat comma-separated list of titles injected into the routing prompt via
`{dashboard_topics}` (`api/project/ai/llm/prompts.py:32,46`, built at `:65`); it cannot
point an operator to a specific dashboard, cite a UUID, or explain *why*. There is no
customer-facing guidance on which local model to run on which hardware — that answer
lives only in an uncollected benchmark CLI (`api/project/ai/tests/benchmark_models.py`).
And while the substrate writes an audit trail to OpenSearch
(`malcolm_ai_audit-*`, `api/project/ai/audit.py:22`), there is **no operator-facing
telemetry**, no agent introspection, and **no retention/redaction policy** on any AI
index (`docs/index-management.md`).

Phase-3 research changed the shape of the work. The substrate **already carries the
spine of all three milestones**: `api/project/ai/rag.py` runs an OpenSearch k-NN index
with BM25 and kNN retrieval paths and litellm-free Ollama embeddings (`rag.py:44-236`);
`api/project/ai/config/dashboards/*.yml` is a **UUID-keyed dashboard catalog** with
`primary_fields`/`field_hints`/`pivot_affordances`; `benchmark_models.py` already sweeps
model size and quantization and averages runs; and the audit/traces/checkpoints index
templates plus the Dashboards saved-object shipping pipeline
(`dashboards/scripts/shared-object-creation.sh`) already exist. Initiative A is
therefore **assembly and extension against a corpus keyed on dashboard UUIDs** — not a
greenfield RAG/telemetry/benchmark build. That is the thesis: *ground the agent in the
corpus, measure which corpus and model fit, and make the whole thing observable — by
extending what already ships.*

### What this is *not*

- **Not the DSPy optimizer or the routing-accuracy eval mechanics.** The versioned
  routing corpus, CI floor gate, `param_score`, and MIPROv2/GEPA optimizer are owned by
  `prop-dspy-route-0709` (`docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:79-91`).
  M-A3 **consumes** that harness (`…:65` "P1 produces the harness the matrix runs on");
  it does not rebuild it.
- **Not a re-architecture of the routing substrate.** The `StateGraph`, `safety_*`
  nodes, `ToolSelection`, `render_tool_prompt`, and `fallback_chain` are owned by
  `prop-langgraph-0513` (`dspy-optimized-routing-07-09-2026.md:454-457`). M-A1 registers
  retrieval tools and injects a prompt block; no node topology changes.
- **Not Initiative B** — specialist subgraphs, the PCAP→dashboards demo, investigation
  memory, or threat-intel (`2026-06-10-post-cutover-roadmap-exec-summary.md:78-108`).
  B2's demo has a **hard dependency on this proposal's A1 + A3** (`…:100`).
- **Not a new-models or catalog-packaging effort** — that is a separate initiative, as
  in `prop-langgraph-0513`.
- **Not runtime `litellm`/`dspy`.** All embeddings run over raw `httpx` to Ollama
  (`rag.py:32-36`), evals are judge-free, and the matrix is a dev-only CLI — the
  runtime-purity invariant `prop-dspy-route-0709/P6` established is preserved.

## Motivating examples

| Failure mode | Today | With this proposal |
|---|---|---|
| Operator asks "which dashboard shows Modbus register writes?" | The router knows 5 shortcut tools + a flat comma list of dashboard *titles* (`llm/prompts.py:32`); it cannot cite a specific dashboard or UUID | Tier-0 nav + Tier-1 semantic retrieval return the dashboard UUID(s) + rationale + deeplink (M-A1) |
| Operator asks "which local model should I run on my field NUC?" | Answerable only by hand-running `benchmark_models.py` and eyeballing `results.jsonl`; no quant×hardware guidance | Published model-fitness matrix: per-hardware-class recommendation with disclosed CIs (M-A3) |
| A dashboard description is authored too thin — a question that should hit Tier 1 falls through to Tier 2 | No signal; nobody learns the description is weak | Corpus-fitness eval scores it offline; A2 tier-attribution telemetry flags it live (`…exec-summary.md:54`) |
| Operator wants to see what the AI did, where it stalled, where they overrode | Audit entries land in `malcolm_ai_audit-*` but there is no operator dashboard; introspection is impossible | `malcolm_ai_telemetry-*` fact table + operator & agent-introspection dashboard packs (M-A2) |
| Agent telemetry on a customer site incidentally captures a sensitive query string | AI indices ship with **no** ISM policy; raw query text persists indefinitely (`docs/index-management.md`) | Write-time redaction + query hashing + ISM retention policy (M-A2) — closes roadmap OQ (`…exec-summary.md:175`) |
| The sibling's routing-telemetry (T6) needs an index to write to | Shipped indices use `malcolm_ai_*` underscores; the roadmap specced a hyphen — a latent rename | M-A2 fixes `malcolm_ai_telemetry-*` (underscore) that T6 aligns to (OQ-003) |

## Goals and non-goals

**Goals**:

1. A **tiered grounding retrieval layer** — Tier 0 (auto-generated + overridable nav
   YAML, always-loaded), Tier 1 (semantic over dashboard descriptions), Tier 2
   (lazy-by-UUID detail) — exposed as LangGraph `@tool`s, **extending `rag.py`**, keyed
   on dashboard UUIDs.
2. A **corpus-fitness eval** (N corpus-format variants × M models) scoring grounding
   correctness by **UUID qrels** (recall@k/MRR/nDCG + UUID-citation exact-match,
   judge-free), which seeds A1's corpus shape and re-runs as the corpus evolves.
3. A **customer-facing model-fitness matrix** (N models × M quant tiers × K hardware
   classes) built **on `prop-dspy-route-0709/P1`**, with disclosed confidence intervals
   and a per-hardware-class recommendation.
4. An **agent-telemetry index** `malcolm_ai_telemetry-*` (fact table, rollover + ISM)
   plus **operator** and **agent-introspection** dashboard packs, reusing the shipped
   index-template + saved-object machinery.
5. **Telemetry retention + PII redaction from day one** — ISM retention, write-time
   `_redact_params` reuse, and query hashing — closing roadmap OQ
   (`…exec-summary.md:175`).
6. **OQ-003 naming-alignment resolved**: `malcolm_ai_telemetry-*` (underscore) naming,
   matching the repo-wide convention, that `prop-dspy-route-0709/T6` aligns to. (The
   *coupling* half of OQ-003 — same-cluster vs isolated — is deferred; see Open Questions.)

**Non-goals**:

- **DSPy optimizer / routing-accuracy eval mechanics** — `prop-dspy-route-0709`.
- **Routing substrate changes** — `prop-langgraph-0513`.
- **Initiative B** (specialists, PCAP→dashboards demo, investigation memory,
  threat-intel) — later proposal(s).
- **New models / catalog packaging** — separate initiative.
- **Runtime `litellm`/`dspy`** — preserved dev/eval-only.

## Architecture

Three milestones over one corpus keyed on dashboard UUIDs. **M-A1** grounds the agent;
**M-A3** evaluates corpus-shape & model fitness on the sibling's harness; **M-A2** makes
it all observable. The routing substrate and the DSPy harness are unchanged inputs.

```
  CORPUS (Seth llm-doc / cisagov#964) + in-repo config/dashboards/*.yml  [UUID-keyed]
        │
        ├── build-time Tier-0 generator ──► tier0.index.yml ⊕ tier0.overrides.yml
        │        (DO-NOT-EDIT)      (deep-merge, UUID-keyed)   │
        │                                                      ▼
        │                                    injected into render_tool_prompt (llm/prompts.py:69)
        │                                         [always-loaded, budget-asserted]
        ▼
   M-A1  extend rag.py ──► malcolm-ai-grounding index (tier/uuid fields)
        Tier 1: hybrid BM25+kNN filtered tier:1   ─┐  small Ollama embedder (httpx, no litellm)
        Tier 2: term uuid:X (lazy)                 ─┤► @tool grounding:search_dashboards
        Tier field: field defs (lexical+semantic)  ─┘► @tool grounding:get_dashboard_detail
        │                                              (registered in _DIRECT_TOOLS, auto audit-wrapped)
        │
   M-A3 (consumes prop-dspy-route-0709/P1: corpus store · route_metric/param_score · CI floor)
        ├── corpus-fitness eval: N format-variants × M models
        │        format renderer ─► retrieve ─► UUID qrels (recall@k/MRR/nDCG) + citation exact-match
        │        best format per model-class ─► A1 Tier-1 shape decision
        └── model-fitness matrix: matrix_runner.py
                 N models × M quant (add Q5_K_M) × K hardware classes
                 + tok/s (eval_count/eval_duration) · peak VRAM · cold/warm · p50/p95
                 ─► rendered whitepaper matrix (route_score ± CI, per-class recommendation)
        │
   M-A2  malcolm_ai_telemetry-* (underscore, OQ-003)  ◄── prop-dspy-route-0709/T6 aligns here
        fact table: event_type · tool_name · user_decision · duration_ms · model_id
                    + tier_hit/tier_expected/tier_correct/route_confidence
        producer: drain the deferred audit write (agent/middleware/audit.py:52-68)
        dashboards: operator pack + agent-introspection (query_hash+tier_hit) via saved-object ndjson
        retention/PII: ISM (rollover→delete) + _redact_params + sha256(query)→query_hash
```

The corpus-fitness eval's per-query **tier-attribution** (was the gold UUID reachable
from Tier 1, only Tier 2, or missed?) is the *offline mirror* of A2's *runtime*
corpus-fitness closed loop — both emit into the same `malcolm_ai_telemetry-*` schema, so
the eval and the live telemetry share one signal definition.

## Cross-cutting integration points

| Integration point | Consumers | Producers | Constraints |
|---|---|---|---|
| `malcolm_ai_telemetry-*` index (OQ-003) | operators, agent introspection, corpus-fitness loop, roadmap A2 dashboards | **`prop-grounding-0709/P5`** (owner); `prop-dspy-route-0709/T6` (co-producer, `dspy-optimized-routing-07-09-2026.md:251`) | Underscore name fixed by P5 **before** T6 ships, or a rename results (`prop-dspy-route-0709/audit-report.md:26`) |
| `prop-dspy-route-0709/P1` harness (corpus store, `route_metric`/`param_score`, eval store, CI floor) | **`prop-grounding-0709/P3`, `/P4`** | `prop-dspy-route-0709/P1` (`dspy-optimized-routing-07-09-2026.md:79-82`) | Consume, never fork; keep corpora separate |
| UUID-keyed dashboard catalog (`config/dashboards/*.yml`) | Tier-0 generator, corpus-fitness qrels, grounding index key, matrix routing target | existing catalog; Seth `llm-doc` (#964) | Reconcile UUID drift between in-repo catalog and `dashboards-reference.md` |
| `llm-doc` corpus contract (cisagov/Malcolm#964) | `prop-grounding-0709/P1` ingest | Seth (cross-fork) | Stable per-dashboard anchors/frontmatter + stable UUIDs before ingest hardens |
| Model-card schema (`config/models/catalog.py`, `ModelDef`) | `factory`, `agent/safety.py`, `benchmark_models.py`, `prop-grounding-0709/P4` | **`prop-grounding-0709/P4`** (adds `quant_tier`/`params_B`/`size_GB`) | Additive, optional, backward-compatible with the ~28 `*.yml` cards and the `prop-langgraph-0513` loader (mirrors the sibling's `temperature`/`seed` addition, `dspy-optimized-routing-07-09-2026.md:149`) |
| Prompt surface (`render_tool_prompt` + Tier-0 block) | `safety_single`/`safety_two_step`, `benchmark_models.py` | **`prop-grounding-0709/P1`** (Tier-0); DSPy-baked after `prop-dspy-route-0709/P6` | Preserve the `render_tool_prompt` contract (`llm/prompts.py:69`); add a build-time token-budget assertion (no token accounting exists today) |

---

## prop-grounding-0709/P0: Aigentic workflow pattern

### prop-grounding-0709/P0.1 Worktree strategy

| Worktree | Branch | Scope |
|---|---|---|
| `../prop-grounding-0709-P1` | `prop-grounding-0709/P1` | Grounding corpus + Tier 0 |
| `../prop-grounding-0709-P2` | `prop-grounding-0709/P2` | Tiered retrieval over OpenSearch |
| `../prop-grounding-0709-P3` | `prop-grounding-0709/P3` | Corpus-fitness eval |
| `../prop-grounding-0709-P4` | `prop-grounding-0709/P4` | Model-fitness matrix |
| `../prop-grounding-0709-P5` | `prop-grounding-0709/P5` | Telemetry index + dashboards |

### prop-grounding-0709/P0.2 Subagent roles

| Role | Agent type | Responsibility | Context budget |
|---|---|---|---|
| Researcher | general-purpose | Corpus-contract drift with Seth's `llm-doc` (#964); OpenSearch neural-search / ml-commons API drift at execution time | small |
| Implementer | general-purpose | Per-phase code + tests, per the `multi-agent-iteration-execution` SOP | medium |
| Validator | general-purpose | Retrieval/eval correctness (qrels, recall@k), dashboard saved-object import verification, index-mapping + ISM apply checks | small–medium |

---

## prop-grounding-0709/P1: Grounding corpus & Tier 0 nav index

**Effort**: M — ~3–4 days. **Milestone: M-A1.**

### prop-grounding-0709/P1.1 Corpus contract with `llm-doc` (#964)

Establish the cross-fork ingest contract with Seth's `dashboards-reference.md`: stable
per-dashboard anchors/frontmatter, stable UUIDs, and the tier content split (Tier-1
concise: title/UUID/viz-list/fields-of-interest; Tier-2 detail: use-cases, panels,
related log types). Until #964 hardens, generate from the in-repo UUID-keyed catalog
(`config/dashboards/*.yml`) and reconcile drift (see Open Questions).

### prop-grounding-0709/P1.2 Tier-0 generator + override merge

A build-time generator (`tools/gen_tier0.py`, dev-only) parses the markdown corpus via a
markdown-AST library into `tier0.index.yml` (header `# GENERATED — DO NOT EDIT`),
capability-areas grouped by **reusing the existing `config/dashboards/*.yml` file split**
(protocols/ics/security/files/…) — zero new taxonomy. Deep-merge a hand-authored
`tier0.overrides.yml` keyed by UUID (override `hint`/`tier` wins; an `additions:` block
carries synthetic areas with no backing doc — the "agent-skills-subsumed-into-Tier-0"
hints, `…exec-summary.md:45,151`). This reuses the repo's existing glob-and-merge idiom
(`PromptCatalog._discover`, `DashboardCatalog._discover_dashboards`,
`config/dashboards/catalog.py:42`). Per-entry shape: `title`, `uuid`, `tier`, `pointer`,
one-line `hint`, optional `fields_of_interest`.

### prop-grounding-0709/P1.3 Prompt injection + budget

Inject the Tier-0 block between `_SYSTEM_HEADER` (`llm/prompts.py:10`) and the tool list,
replacing the thin `{dashboard_topics}` line (`llm/prompts.py:32,46,65`), assembled into
`system_text` at `agent/safety.py:641`; also wire the no-context generic path
(`llm/prompts.py:141-145`). Keep UUIDs **resolution-only** (the "route by name NOT a UUID"
rule already exists, `llm/prompts.py:39`). Add a **build-time token-budget assertion** — the
package has no token accounting today (`max_tokens` governs generation only,
`config/models/catalog.py:52`) — and prompt-cache the static block.

### Deliverables

- [ ] Corpus-ingest contract note + drift-reconciliation plan against #964
- [ ] `tools/gen_tier0.py` + `tier0.index.yml` (generated) + `tier0.overrides.yml` (curated)
- [ ] Tier-0 block wired into `render_tool_prompt` with a build-time size assertion
- [ ] Unit tests: generator determinism, override-merge precedence, budget assertion

---

## prop-grounding-0709/P2: Tiered retrieval over OpenSearch

**Effort**: M — ~3–4 days. **Milestone: M-A1.** **Blocked by**: P1.

### prop-grounding-0709/P2.1 Grounding index + embedder

Extend `rag.py` to a single `malcolm-ai-grounding` index with `tier` (keyword), `uuid`
(keyword), `title`, `text`, `keywords`, and `embedding` (`knn_vector`, HNSW/Lucene as in
`rag.py:44-71`). **Swap the 4096-d `llama3.1:8b` embedder** (`rag.py:21`,
`connections.py:56`) for a dedicated small model (`nomic-embed-text` 768-d or
`bge-small-en` 384-d) over the existing httpx→Ollama path; fix `space_type` (cosine for
text) — this forces a reindex. Fold the current field-defs ingest in as `tier:field`,
retiring the standalone `malcolm_knowledge`.

### prop-grounding-0709/P2.2 Tiered retrieval

Tier 1 = hybrid BM25+kNN filtered `tier:1` via an OpenSearch normalization/RRF
search-pipeline (GA in 3.x; OpenSearch is **3.5.0**, `Dockerfiles/opensearch.Dockerfile:1`),
with BM25 fallback when no embedder is deployed (`rag.py` already defaults `method="text"`).
Tier 2 = `term uuid:X` lazy fetch (no vector search); large detail chunked per-panel
under the parent `uuid`.

### prop-grounding-0709/P2.3 Retrieval tools + tier signal

Add `grounding:search_dashboards` (Tier-1 hybrid → title+uuid+rationale) and
`grounding:get_dashboard_detail` (Tier-2 lazy by uuid), thin wrappers over `rag.py`,
registered in `_DIRECT_TOOLS` (`agent/tools.py:618`) so `build_all_tools` auto audit-wraps +
paginates them — matching `@tool("opensearch:search")` (`agent/tools.py:252`). Each tool's
return **emits which tier answered** so the corpus-fitness loop (P3) and A2 telemetry
(P5) can close the loop.

### Deliverables

- [ ] `malcolm-ai-grounding` index mapping + reindex migration; `malcolm_knowledge` retired
- [ ] Dedicated embedder wired (dimension + `space_type` decided)
- [ ] Hybrid Tier-1 + lazy Tier-2 retrieval with BM25 fallback
- [ ] Two `@tool`s registered + audit-wrapped; tier-hit emitted in the tool result
- [ ] Tests: retrieval smoke (recall on a seed query set), lazy-by-UUID, tool registration

---

## prop-grounding-0709/P3: Corpus-fitness eval

**Effort**: M — ~3–4 days. **Milestone: M-A3.** **Blocked by**: P2, `prop-dspy-route-0709/P1`.

### prop-grounding-0709/P3.1 Format-variant renderer + corpus

A corpus-variant build config (`tests/eval/corpus_fitness/formats/<id>.yml`)
deterministically rendered via `build_dashboard_topics_str`/`render_tool_prompt`
(`llm/prompts.py:65,69`). Swept axes: verbosity (terse↔verbose), fields-of-interest
on/off, chunk granularity, tier scope (T1-only↔T1+T2), anti-examples on/off,
pivot-affordances on/off. N = a curated subset of the cross-product; `format_id` added to
the JSONL record additively (mirroring `run_index`, `benchmark_models.py:681`). A
**separate** corpus dir `tests/eval/corpus_fitness/` (grounding queries → gold UUIDs),
distinct from the routing corpus `tests/eval/corpus/*.jsonl`
(`dspy-optimized-routing-07-09-2026.md:186`).

### prop-grounding-0709/P3.2 Judge-free UUID metric

Retrieval correctness = **recall@k / MRR / nDCG** on gold dashboard UUIDs (pure IR,
deterministic — ground truth already in-tree, `config/dashboards/*.yml` UUID-keyed).
End-to-end grounding = **UUID-citation exact-match**. No LLM-judge in the CI-gated
number; any faithfulness judge stays optional, non-gating, and Anthropic-portable
(BEIR/TREC qrels backbone; RAGAS definitions only). Embeddings pinned to Ollama for
offline determinism.

### prop-grounding-0709/P3.3 Feed A1 + A2

Best-scoring format per model-class → the A1 Tier-1 shape decision (the eval "seeds the
design decisions for A1", `…exec-summary.md:69`) and re-runs as the corpus evolves
(regression gate on shape). Per-query **tier-attribution** (gold reachable from Tier 1 vs
only Tier 2 vs missed) is emitted into the `malcolm_ai_telemetry-*` schema (P5) — the
offline mirror of A2's closed loop (`…exec-summary.md:54`). Reuse the P1 loader,
eval-store, and runner; net-new is only the second corpus, the renderer, and the scorer.

### Deliverables

- [ ] `tests/eval/corpus_fitness/` corpus (grounding queries → gold UUIDs) + format configs
- [ ] Format-variant renderer + N×M sweep on the P1 runner
- [ ] Judge-free qrels scorer (recall@k/MRR/nDCG + UUID citation exact-match)
- [ ] Tier-attribution signal emitted into the telemetry schema
- [ ] "Best format per model-class" report feeding P1/P2 corpus-shape decisions

---

## prop-grounding-0709/P4: Model-fitness matrix

**Effort**: L — ~4–5 days. **Milestone: M-A3.** **Blocked by**: `prop-dspy-route-0709/P1`. **Parallel-safe** with P1–P2.

### prop-grounding-0709/P4.1 Matrix runner on P1

A thin `matrix_runner.py` importing the `prop-dspy-route-0709/P1` corpus loader +
`route_metric`/`param_score` + CI floor baseline, and reusing the existing Ollama
lifecycle helpers (`ensure_model_pulled:187`, `unload_all_ollama_models:145`,
`warmup_model:248`) and the `results.jsonl` append pattern (`benchmark_models.py:675-689`).
Score on the **held-out test split** only, for defensibility. No fork of the corpus or
scorer.

### prop-grounding-0709/P4.2 Quant + hardware dimensions

Quant: `QUANT_MODELS` already sweeps q3/q4/q6/q8/fp16 via Ollama tags + auto-pull
(`benchmark_models.py:133-142`); **add Q5_K_M** (Q4→Q5 is where structured-output quality
recovers) and anchor cells to fp16. Derive quant metadata (`quant_tier`/`params_B`/
`size_GB`) — absent from `ModelDef.__slots__` (`config/models/catalog.py:40-42`) — from
the tag + Ollama `/api/show`. Hardware: `OLLAMA_URL` is already parameterized
(`benchmark_models.py:580`) so the same corpus runs per class; **add** `hardware_class`,
real tok/s (Ollama `eval_count`/`eval_duration`), peak VRAM (NVML/`/api/ps`),
cold-vs-warm (warmup load time is measured then discarded, `:248-260`), and p50/p95
latency. Routing accuracy is **hardware-invariant**; latency/VRAM are **per-class**.
Cells exceeding a class VRAM budget render **"N/A — exceeds class budget"** (extend the
fail-soft skip, `:612-628`).

### prop-grounding-0709/P4.3 Rendered matrix

Cell = `route_score ± CI`, `param_score`, p50/p95, tok/s, peak VRAM, fits-class. Upgrade
the existing `--runs` mean+range (`:753-770`) to a confidence interval — the credibility
backbone. "Recommended model per hardware class" = argmax `route_score` subject to
fits-in-class + latency budget, runner-up named. Whitepaper shape: methodology (corpus
version, quant-tag/hardware/engine disclosure, N runs, seed), per-class recommendation,
full matrix appendix, reproducibility statement. Refresh **quarterly**
(`…exec-summary.md:70`) + event-driven (corpus bump / new card / P6 DSPy-baked prompt).

### Deliverables

- [ ] `matrix_runner.py` consuming P1 corpus + `route_metric` + CI floor
- [ ] Quant metadata on model cards (additive); Q5_K_M added to the sweep
- [ ] Hardware-class harness (tok/s, VRAM, cold/warm, percentiles) + fit-check
- [ ] Rendered, CI-annotated matrix + per-class recommendation (whitepaper artifact)

---

## prop-grounding-0709/P5: Agent telemetry index & dashboards

**Effort**: M — ~3–4 days. **Milestone: M-A2** (lowest intra-proposal priority). **Parallel-safe** with P1–P4.

### prop-grounding-0709/P5.1 Telemetry index (OQ-003 naming resolved; coupling deferred)

A **new** `malcolm_ai_telemetry-*` fact-table index (**underscore** — the repo-wide
convention `snake_case-suffix`: `arkime_sessions3-*` `config/opensearch.env.example:45`,
shipped `malcolm_ai_audit/traces/checkpoints`; the hyphen exists only in prose,
migration cost zero). **Do not extend** `traces` (OTel/Data-Prepper-locked `dynamic:true`,
`agent/checkpoint/traces_index_template.json:14`) or `checkpoints` (`dynamic:strict`
opaque blobs, `agent/checkpoint/index_template.json:14,22`). One doc per audit-entry/tool-call/HITL/route,
`traceId`+`thread_id` join keys; fields (mostly keyword): `event_type`
(`ask|tool_call|hitl_decision|route`), `node_name`, `tool_name`, `params_redacted`,
`outcome`, `size`, `user_decision`, `destructive`, `duration_ms`, `model_id`, `surface`,
+ corpus-fitness `tier_hit`/`tier_expected`/`tier_correct`/`route_confidence`. Rollover
alias + registered at bootstrap (`agent/checkpoint/bootstrap.py:117,182`).

### prop-grounding-0709/P5.2 Producer drain

The audit middleware currently appends `AuditEntry` in-memory and **defers** the
OpenSearch write (`api/project/ai/agent/middleware/audit.py:52-68`); add a graph-end drain /
async wrapper that projects entries into the telemetry index. `prop-dspy-route-0709/T6`
is a co-producer that aligns to this index.

### prop-grounding-0709/P5.3 Dashboards + retention/PII

Ship two saved-object ndjson bundles via `dashboards/scripts/shared-object-creation.sh`
(`:225` convert, `:590` import, `:504,546` index-pattern): an **operator** pack (tool
volume, HITL override rate, `outcome:error` stalls, latency by model, activity timeline)
and an **agent-introspection** pack (`query_hash`+`tier_hit` "seen this query before?",
surfaced to the agent as a retrieval tool). **Retention/PII**: an ISM policy
(rollover→delete, ~30–90d, customer-tunable) — AI indices ship with none today; redact at
write via `_redact_params` (`agent/middleware/audit.py:178`); **hash the raw query
(sha256 → `query_hash`)** so introspection dedup survives without persisting field-site
query text. Closes roadmap OQ (`…exec-summary.md:175`).

### Deliverables

- [ ] `malcolm_ai_telemetry-*` index template + rollover alias registered at bootstrap
- [ ] Producer drain from the deferred audit write; T6 alignment confirmed
- [ ] Operator + agent-introspection dashboard bundles (saved-object ndjson)
- [ ] ISM retention policy + write-time redaction + query hashing

---

## Overlap with sibling proposals

### Boundary statement

`prop-dspy-route-0709` owns **measuring and optimizing the routing decision**;
`prop-grounding-0709` owns **grounding the agent in the Malcolm corpus (A1), evaluating
corpus-shape & model fitness (A3), and the agent-telemetry infrastructure (A2)**. The
one hard seam is the eval harness: M-A3 **consumes** `prop-dspy-route-0709/P1` (corpus
store, `route_metric`, CI floor) and never forks it, and M-A2 **owns** the
`malcolm_ai_telemetry-*` index that the sibling's T6 producer aligns to.
`prop-langgraph-0513` owns the substrate; M-A1 only registers tools and injects a prompt
block.

### Overlap matrix

| Tool / concept | This proposal | Sibling proposal | Resolution |
|---|---|---|---|
| Eval harness (corpus store, `route_metric`, CI floor) | consumed by `prop-grounding-0709/P3`,`/P4` | `prop-dspy-route-0709/P1` (`dspy-optimized-routing-07-09-2026.md:79-82`) | Consume, never fork |
| Routing vs corpus-fitness corpus | `prop-grounding-0709/P3` (`tests/eval/corpus_fitness/`) | `prop-dspy-route-0709/P1` (`tests/eval/corpus/*.jsonl`, `…:186`) | Two corpora, one harness — kept separate |
| `malcolm_ai_telemetry-*` index | owned by `prop-grounding-0709/P5` | `prop-dspy-route-0709/T6` co-produces (`…:251`) | P5 owns pattern+naming; T6 aligns (OQ-003) |
| Model-card schema | `prop-grounding-0709/P4` (quant metadata) | `prop-dspy-route-0709/P3` (`temperature`/`seed`, `…:149`); `prop-langgraph-0513` (loader) | Additive, optional, backward-compatible |
| Routing substrate / prompt surface | `prop-grounding-0709/P1` (Tier-0 block, retrieval tools) | `prop-langgraph-0513` (`render_tool_prompt`, tool surface, `…:454-457`) | Preserve contract; no topology change |
| Retrieval-augmented routing | owned here (A1) | excluded by `prop-dspy-route-0709` (`…:57-58`) | Clean — this proposal claims it |

### Action items (post-audit)

_Filled by Phase 7._ Anticipated supersession patches: roadmap A1/A2/A3 markers +
OQ-003/OQ-retention resolution in `2026-06-10-post-cutover-roadmap-exec-summary.md`; a
confirmation note in `prop-dspy-route-0709`'s cross-cutting row that M-A2 owns the
telemetry index it aligns to.

---

## Implementation summary

| Phase | Effort | Tier | Blocks | Blocked by |
|---|---|---|---|---|
| P1 Grounding corpus + Tier 0 | ~3–4d | 1 | P2, P3 | none (needs #964 corpus to *complete*) |
| P2 Tiered retrieval | ~3–4d | 1 | P3 | P1 |
| P3 Corpus-fitness eval | ~3–4d | 2 | — | P2, `prop-dspy-route-0709/P1` |
| P4 Model-fitness matrix | ~4–5d | 2 | — | `prop-dspy-route-0709/P1` |
| P5 Telemetry index + dashboards | ~3–4d | 3 | — (schema co-consumed by P3/T6) | none |
| **Total** | **~18–22d (3.5–4.5 wks)** | | | |

Milestone rollup: **M-A1** = P1+P2 · **M-A3** = P3+P4 · **M-A2** = P5. A1 and A2 are
parallel-safe (`…exec-summary.md:125`); A3 depends on the DSPy harness + A1 corpus.

> **Note**: `prop-grounding-0709/P0` is the process-only Aigentic-workflow phase
> (worktree + subagent pattern); it produces no implementation artifact and is
> intentionally omitted from the effort table above (mirroring the sibling
> `prop-dspy-route-0709`).

## Risks

| Risk | Mitigation |
|---|---|
| Seth's `llm-doc` corpus (#964) is not yet stable — anchors/UUIDs drift | Generate from the in-repo UUID-keyed catalog first; harden the ingest contract before P2 index freeze; reconcile drift in P1.1 |
| Embedder swap forces a reindex and changes `space_type` | Isolate in P2.1; keep BM25 fallback so retrieval degrades gracefully with no embedder (air-gap/field sites) |
| M-A3 depends on `prop-dspy-route-0709/P1` landing its corpus/scorer interfaces | P4 is parallel-safe with A1 but blocked on P1; sequence A3 after the sibling's P1 stabilizes; consume-not-fork keeps the coupling one-directional |
| Hardware-class matrix needs stable physical hosts (laptop/NUC, mid-server, GPU) | Enumerate hosts per refresh in the whitepaper; render "N/A — exceeds class budget" honestly; accuracy axis is hardware-invariant so partial coverage still yields a valid recommendation |
| Telemetry incidentally captures field-site PII | Write-time `_redact_params` + sha256 query hashing + ISM retention from day one (P5.3); customer-tunable window |
| Tier-0 always-loaded block grows past a token budget as fields/query-syntax areas are added | Build-time size assertion (P1.3); UUIDs resolution-only; prompt-cache the static block; compaction (area headers always, per-entry hints on active surface) |
| `malcolm_ai_telemetry-*` naming diverges from the sibling's T6 | P5.1 fixes the underscore name and files the roadmap-source correction before T6 ships (OQ-003) |

## Success criteria

1. The agent answers "which dashboard for X?" with a specific dashboard **UUID + rationale
   + deeplink**, retrieved via the tiered `@tool`s, on a held-out grounding query set.
2. The corpus-fitness eval produces a **judge-free, deterministic** recall@k/MRR/nDCG +
   UUID-citation score per (format × model), and names the best Tier-1 format per
   model-class.
3. A **published model-fitness matrix** exists with disclosed CIs and a per-hardware-class
   recommendation, reproducible from the versioned P1 corpus.
4. `malcolm_ai_telemetry-*` is populated by the drained audit producer, an ISM retention
   policy is applied, and query text is redacted/hashed at write time.
5. Operator + agent-introspection dashboards import cleanly via the saved-object pipeline
   and render against the telemetry index.
6. OQ-003's naming-alignment is resolved (`malcolm_ai_telemetry-*` underscore) and
   `prop-dspy-route-0709/T6` aligns to it with no rename; the coupling half (same-cluster
   vs isolated) remains an open question.

## Open questions

- Embedder + dimension + `space_type` (cosine vs current `l2`) — fixes the `knn_vector`
  mapping and forces a reindex. — leaning `nomic-embed-text` 768-d, cosine.
- Single `malcolm-ai-grounding` index (tier/uuid fields) vs per-tier indices; retire
  `malcolm_knowledge`? — leaning single index.
- Tier-0 area grouping source: reuse `config/dashboards/*.yml` split (leaning) vs corpus
  H1/H2 vs maintained keyword→area map.
- Corpus-fitness source-of-truth: in-repo catalog now vs `dashboards-reference.md` (#964)
  later; UUID-drift reconciliation.
- Matrix runner home: thin `matrix_runner.py` (leaning) vs extend `benchmark_models.py`
  in place; VRAM/tok-s source (Ollama API vs NVML); RAM-delta substitute for CPU-only
  classes.
- Telemetry same-cluster vs isolated (roadmap OQ `…exec-summary.md:174`) — leaning
  same-cluster for introspection; note failure-mode coupling; retention window +
  redaction depth as customer-tunable env vars.
- Corpus-fitness `tier_expected` labeling source (eval-corpus join vs runtime heuristic).

## Tracking notes

**Research backing**: `docs/ai-integration/proposals/prop-grounding-0709/research-notes/`
(`00-scope-statement.md`, `01-prior-art-and-boundary.md`, `02-synthesis-and-boundary.md`,
`03-research-dispatch.md`).

**Slug registry entry**: `docs/ai-integration/proposals/SLUGS.md` — `prop-grounding-0709`.

**Related proposals**:
- [DSPy-Optimized Routing + CI-Gated Eval Harness](./dspy-optimized-routing-07-09-2026.md) — sibling; owns the eval harness M-A3 consumes and the T6 producer M-A2's index receives.
- [LangGraph Migration](./langgraph-migration-05-13-2026.md) — owns the substrate M-A1 extends.
- [Post-Cutover Roadmap (DRAFT)](./2026-06-10-post-cutover-roadmap-exec-summary.md) — the predecessor this proposal formalizes (Initiative A).

**Related ADRs**:
- [ADR-007 LangGraph orchestrator](../../adr/007-langgraph-orchestrator.md) — routing-shortcut catalogue + P7.1 acceptance gate context.

---

## Revision history (filled as proposal evolves)

### Revision 2026-07-09

- Initial draft (SOP Phases 1–5). Scope: full roadmap Initiative A (A1+A2+A3), three
  milestones. A2 initially deferred then re-added as milestone M-A2 on user direction.
  Phase-3 research reframed all three milestones as extension of existing substrate
  (`rag.py`, `config/dashboards/*.yml`, `benchmark_models.py`, audit/traces index +
  saved-object pipeline). OQ-003 naming-alignment resolved to `malcolm_ai_telemetry-*`
  (underscore); the coupling half (same-cluster vs isolated) deferred.

### Revision 2026-07-09 (Phase 6–7)

- **Overlap audit**: verdict `pass-with-concerns` (0 blockers, 3 concerns, 6
  informational); report at `prop-grounding-0709/audit-report.md`. The "extend, don't
  build" thesis was independently verified true; the DSPy P1 harness is correctly
  treated as a not-yet-built dependency; structure verified clean (slug-prefixed
  headers, no duplicate sections/anchors).
- **F1** (concern): corrected the audit-middleware path to `agent/middleware/audit.py`
  and `_redact_params` to `:178` (line 162 is the `_REDACT_SUBSTRINGS` blocklist).
- **F2** (concern): added a note that `prop-grounding-0709/P0` is process-only and
  intentionally absent from the Implementation Summary table.
- **F3** (concern): reworded "OQ-003 resolved" → naming-alignment resolved; coupling
  (same-cluster vs isolated) deferred to Open Questions.
- **F4–F9** (informational): fixed line/path drifts (`connections.py:56`,
  `traces_index_template.json:14`, `config/dashboards/catalog.py:42`, `llm/`+`agent/`
  path prefixes) and softened the Background "hybrid" wording (true hybrid fusion is
  net-new in P2.2).
