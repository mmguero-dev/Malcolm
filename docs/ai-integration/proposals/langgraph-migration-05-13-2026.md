# Proposal: LangGraph Migration of the AI Agent Loop

**Date**: 2026-05-13
**Status**: Stable
**Stabilized**: 2026-05-13
**Branch**: `langchain-poc` (proposal authored on this branch; implementation branches `prop-langgraph-0513/<phase-slug>` will derive from it after the downstream planning SOP runs)
**Slug**: `prop-langgraph-0513`
**SOP version**: research-and-proposal-authoring v1.2
**Downstream**: `hierarchical-initiative-planning` SOP (planning tree at `docs/ai-integration/prop-langgraph-0513-langgraph-migration/`)

## Background

The Malcolm AI integration currently runs a hand-rolled ReAct loop (`api/project/ai/agent/loop.py`, ~419 LOC) because LangGraph was rejected during implementation in March 2026 — phi4 didn't tool-call on Ollama, and llama3.1:8b chained unreliably (`docs/ai-integration/malcolm-ai-integration.md:510`). Two months of ecosystem evolution have **partially but not decisively** invalidated that rejection: Ollama added native tool-calling for Gemma 4 (April 2026) and Phi-4-mini, LangChain's first-party providers ship `with_structured_output()` parity with the SDK pattern the fork already uses, and `langchain-mcp-adapters` 0.2.2 makes the originally-planned `MultiServerMCPClient` integration production-usable. But the rejection's spirit holds: small Ollama models still chain unreliably, `ChatOllama` has open bugs around nested-Pydantic schemas ([Issue #29410](https://github.com/langchain-ai/langchain/issues/29410)) and silent tool-call failure ([Issue #36349](https://github.com/langchain-ai/langchain/issues/36349)), and the fork's current default model `llama-3_2-3b` emits tool calls in the wrong message field ([Ollama #13519](https://github.com/ollama/ollama/issues/13519)), breaking LangChain's tool-handling.

This proposal advocates a **greenfield LangGraph rewrite with defensive routing**: a custom `StateGraph` with Pydantic state, first-party LangChain providers as the primary LLM transport, `any-llm` retained as a secondary airgap-fallback path, MCP tools surfaced through `MultiServerMCPClient` over a new streamable-HTTP transport on `malcolm_server.py`, and a runtime fallback that routes any small-Ollama-model tool-call failure to Anthropic. The migration opportunistically closes three audit-identified gaps that the hand-rolled loop never addressed — audit logging on every tool call (audit §2.8), HITL gating for destructive Arkime tools (audit §2.4), and the missing Investigation IR substrate (audit §2.5) — by mapping them onto LangGraph primitives (tool wrappers + reducers, `interrupt_before`, custom OpenSearch checkpointer).

### What this is *not*

- **Not a rewrite of the analyst widget** (`nginx/landingpage/js/malcolm-ai-widget.js`). The Flask API shape under `/mapi/ai/v1/*` is preserved as a contract; the widget is untouched.
- **Not a rewrite of the MCP server tool surface.** The 14 decorated `@mcp.tool()` functions across `malcolm_server.py` and `malcolm_api_server.py` keep their names and parameter schemas. Only the transport gains a streamable-HTTP option, and the in-process `ask` / `workflow` MCP tools are re-implemented to drive the new graph.
- **Not a Foundation-Sec / Phi-4 / Llama 3.1 8B / Gemma 4 packaging effort.** Model catalog additions are out of scope; the proposal changes the *default* model to one already in the catalog (`ollama-llama-3_1-8b`) and treats further model packaging as a separate initiative.
- **Not an Investigation-IR feature build.** The proposal builds the *substrate* (OpenSearchSaver + state reducer) but stops short of building the CRUD tools (`create_investigation`, `add_investigation_step`, etc.) the March 2026 plan called for. Those become a follow-on proposal once the substrate is shipped.
- **Not a re-validation of the March 2026 rejection.** The user has chosen to override the rejection without re-benchmarking pre-migration. The re-run of `tests/benchmark_models.py` is an *acceptance gate*, not a *go/no-go gate* — see R-override in Risks.

## Motivating examples

| Failure mode | Today | With this proposal |
|---|---|---|
| Analyst triggers a workflow that calls `arkime:export_pcap` (high-cost, terabyte-scale download) | Tool fires immediately if `AI_EXECUTE_ENABLED=true`; docstring warning only (`agent/tools.py:118`) | `interrupt_before=["tool_executor"]` pauses the graph; Flask `/confirm` route presents the pending call to the analyst; analyst approves or denies via `Command(resume=bool)` |
| Analyst opens an investigation, comes back next day, wants to continue | No persistent state — investigation is a markdown file dump at workflow end (`agent/loop.py:151-202`); no replay | LangGraph thread state survives via `OpenSearchSaver`; the same `thread_id` resumes the investigation with full history, audit trail, and evidence accumulator intact |
| Operator wants to know "which tools did the AI invoke last Tuesday and on whose behalf?" | `audit.log_tool_call` exists (`audit.py:75`) but is **never invoked** by the tool registry (`tools.py:266`) — answer is unobtainable from logs | Every `@tool` is wrapped by an `AuditedTool` factory that appends to `state.audit_trail` via a reducer; entries are projected to OpenSearch index `malcolm_ai_audit-*` on every node return |
| Operator switches a deployment to airgapped mode (no Anthropic egress) and the default model fails on a multi-step chain | Loop retries blindly until `max_steps`; analyst sees a vague "no result" (`loop.py:105`) | Runtime router catches tool-call parsing failures, attempts a fallback model from the model card chain, and only after exhausting the chain returns a structured "model-chain-exhausted" error to the analyst |
| New analyst tries to understand a workflow run failure mid-execution | No structured trace; debugging requires `docker logs` grepping | LangGraph's checkpointer + OpenSearch+OTel exporter produces per-thread, per-node traces queryable in Dashboards |

## Goals and non-goals

**Goals**:

1. The hand-rolled ReAct loop (`agent/loop.py`), the `SafetyGate` (`llm/safety.py`), and the `ToolRegistry` (`agent/tools.py` execute path) are replaced by an idiomatic LangGraph `StateGraph` with a Pydantic state schema. All 9 distinguishing features documented in `research-notes/02-synthesis-and-boundary.md` §"Recommendation table" are preserved.
2. Audit logging is **mandatory and automatic** for every tool call. No code path can execute a tool without an audit entry.
3. Destructive tools (`arkime:export_pcap`, `arkime:hunt_create`, and any tool tagged `destructive: true` in the manifest) require explicit analyst approval via HITL interrupt before execution.
4. Investigation state persists across analyst sessions via per-`thread_id` checkpoints in OpenSearch; the markdown export becomes a *projection*, not the canonical store.
5. The migration preserves the existing Flask `/mapi/ai/v1/*` API contract (verb, path, request schema, response schema) and the existing MCP tool surface (tool names, parameter schemas, return shapes).
6. The 14-query routing benchmark (`api/project/ai/tests/benchmark_models.py`) passes at ≥ parity with current results on the new default model, gated as an acceptance criterion.

**Non-goals**:

- **Re-litigating the March 2026 rejection pre-migration** — the user has chosen to override-without-re-benchmarking. The benchmark runs *after* the migration is implemented, as an acceptance gate.
- **Building the full Investigation IR CRUD surface** — only the substrate ships in this proposal.
- **Adding new MCP tools** — the missing 6 tools called out by the audit (`generate_rule`, `create_investigation`, etc.) stay missing; their construction is a separate initiative.
- **RAG pipeline repair** — `rag.py` has its own audit findings (audit §2.6); fixing it is out of scope.
- **Sidecar containerization** — the original plan called for one MCP container per service; the audit confirms direct-HTTP is the shipped pattern; this proposal does not revisit that decision.
- **`AI_ENABLED` env var resurrection** — its dead-code status (audit §2.13.P) is unchanged by this proposal.

## Architecture

The shape of the migration in one ASCII diagram:

```
                   Flask /mapi/ai/v1/{ask,workflow,execute,confirm}
                                       │
                                       ▼
                ┌──────────────────────────────────────────────┐
                │              compile()-d StateGraph          │
                │                                              │
                │   ┌─────────┐    ┌──────────────────────┐    │
                │   │ router  │───▶│ workflow_step_planner│    │
                │   │ (model  │    │  (YAML-driven        │    │
                │   │  pick)  │    │   runtime executor)  │    │
                │   └────┬────┘    └──────────┬───────────┘    │
                │        │                    │                │
                │        ▼                    ▼                │
                │   ┌─────────────────────────────────┐        │
                │   │      safety_gate (3 modes)      │        │
                │   │   single | two_step | disabled  │        │
                │   └────────────┬────────────────────┘        │
                │                │                             │
                │                ▼                             │
                │   ┌─────────────────────────────────┐        │
                │   │       tool_selector             │        │
                │   │   (sets pending_confirmation    │        │
                │   │    if tool tagged destructive)  │        │
                │   └────────────┬────────────────────┘        │
                │                │                             │
                │      [interrupt_before]                      │
                │                │                             │
                │                ▼                             │
                │   ┌─────────────────────────────────┐        │
                │   │       tool_executor             │        │
                │   │  (ToolNode w/ AuditedTool       │        │
                │   │   wrappers, pagination mw)      │        │
                │   └────────────┬────────────────────┘        │
                │                │                             │
                │                ▼                             │
                │   ┌─────────────────────────────────┐        │
                │   │     result_postprocessor        │        │
                │   │  (flatten hits, derive URLs)    │        │
                │   └────────────┬────────────────────┘        │
                │                │                             │
                │                ▼                             │
                │   ┌─────────────────────────────────┐        │
                │   │     workflow_advance            │        │
                │   │  ({prev.field} substitution)    │        │
                │   └────────────┬────────────────────┘        │
                │           ┌────┴────┐                        │
                │      loop │         │ terminate              │
                │           ▼         ▼                        │
                └──────────────────────────────────────────────┘
                            │                │
                            ▼                ▼
                  ┌──────────────────┐  ┌─────────────────┐
                  │ OpenSearchSaver  │  │ ToolNode tools: │
                  │ (checkpoints +   │  │   - 16 @tool    │
                  │  Investigation   │  │     (direct)    │
                  │  IR substrate)   │  │   - MCP tools   │
                  │                  │  │     via         │
                  │ Index:           │  │     Multi-      │
                  │  malcolm_ai_     │  │     Server-     │
                  │  threads-*       │  │     MCPClient   │
                  └──────────────────┘  └─────────────────┘
```

### State schema

A single Pydantic `BaseModel` is the graph's state contract. It carries everything the hand-rolled loop carried (history, workflow context, paged-result handle) plus the new accumulators (audit trail, investigation deltas, pending HITL payload).

```python
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict
from langgraph.graph.message import add_messages

class AgentState(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    messages: Annotated[list, add_messages]
    workflow_id: str | None = None
    step_idx: int = 0
    workflow_ctx: dict = {}                       # holds {prev.field} resolutions
    paged_handle: dict | None = None              # _last_paged_result analog
    audit_trail: Annotated[list["AuditEntry"], lambda a, b: a + b]
    investigation: Annotated[list["InvestigationDelta"], lambda a, b: a + b]
    pending_confirmation: dict | None = None
    safety_mode: Literal["single", "two_step", "disabled"] = "single"
    routing_attempts: list[str] = []              # provider chain failures for R-override fallback
```

The two append reducers on `audit_trail` and `investigation` are the key architectural primitive: they make state **monotonically accumulate** across checkpoint replays, which is what turns LangGraph state into the Investigation IR substrate.

### Provider layer (HYBRID)

Two `BaseChatModel` paths, selected at graph-compile time per model card:

1. **First-party LangChain providers** (primary) — `langchain-anthropic` for Anthropic, `langchain-ollama` for Ollama, `langchain-openai` if BYOAPI extension is requested. Each supports `with_structured_output(PydanticModel)` and `bind_tools()` natively.
2. **`any-llm` bridge** (secondary, airgap fallback) — a small `ChatAnyLLM(BaseChatModel)` wrapper (Mozilla maintains a reference implementation at `mozilla-ai/langchain-any-llm`; we will adapt or vendor it) for any model card that specifies `provider: any-llm`. Used when first-party LangChain coverage is absent or when the deployment needs to avoid a specific LangChain provider package.

Selection is per model card via a new `langchain_provider:` field on `ModelDef`. Existing model cards default to `provider: any-llm` (no behavior change for cards that don't yet specify `langchain_provider`).

### Checkpointer: `OpenSearchSaver` (built upfront)

A custom `BaseCheckpointSaver` implementation backed by OpenSearch. Index naming: `malcolm_ai_checkpoints-<YYYY.MM>` (daily roll-up; matches Malcolm's existing index conventions). The checkpointer implements `put`, `get_tuple`, `list`, `put_writes` against OpenSearch's stable APIs, with optimistic locking via `_seq_no` / `_primary_term` for concurrent-update safety.

<!-- M1-I2-01 chose `malcolm_ai_checkpoints-*` over the original `malcolm_ai_threads-*` proposal text; this prose was retro-aligned in post-M3 Patch 17. -->


Trade-off acknowledged: OpenSearch's eventual-consistency model means checkpoints are visible to subsequent reads within the refresh interval (typically 1s), not immediately. The `result_postprocessor` node does NOT depend on prior-step checkpoints (state is already in-process); the eventual-consistency window only affects cross-thread queries (e.g., "list all investigations") which can be staled by ≤1s without semantic harm.

The fork-local in-cluster `opensearch` service is the storage backend; no new infrastructure.

### MCP coexistence (HTTP + stdio)

`malcolm_server.py` and `malcolm_api_server.py` each currently run a single transport. The proposal adds a streamable-HTTP transport so:

- **External clients** (Claude Desktop, Cursor, etc.) continue to connect via stdio — no contract change for them.
- **In-process LangGraph** consumes tools through `MultiServerMCPClient` over streamable-HTTP — avoiding the per-client-stdio-subprocess fanout that the alternative would force.

Both transports serve from the same process, sharing the `@mcp.tool()` registrations.

### Default-model change

The proposal flips `AI_DEFAULT_MODEL` from `llama-3_2-3b` to `ollama-llama-3_1-8b`. Rationale:

- `llama-3_2-3b` emits tool calls in the wrong message field ([Ollama #13519](https://github.com/ollama/ollama/issues/13519)) — would force the migration to ship a parser shim for the default model on day one.
- `ollama-llama-3_1-8b` works natively with LangChain `ChatOllama` and is the strongest stable 8B-class choice per R1's research.
- The model card already exists in the catalog (`config/models/ollama-llama-3_1-8b.yml`); no new dependency.

`llama-3_2-3b` remains in the catalog as a benchmark target and fallback for resource-constrained deployments.

## Cross-cutting integration points

| Integration point | Consumers | Producers | Constraints |
|---|---|---|---|
| OpenSearch index `malcolm_ai_checkpoints-*` | LangGraph checkpointer (write), Investigation IR projection (read), Dashboards UI (read) | This proposal (P2) | Index template must be created before first checkpoint write; ILM policy defines retention; aligns with existing Malcolm index naming |
| OpenSearch index `malcolm_ai_audit-*` | OpenSearch+OTel exporter (write), Dashboards / SIEM consumers (read) | This proposal (P4) | Replaces the never-invoked `audit.py` write path; must be created before first audit entry; aligns with `rafe-notes.md` OTel-via-OpenSearch direction |
| MCP `malcolm` server streamable-HTTP endpoint | In-process LangGraph (consume), external Claude Desktop / Cursor (consume via stdio side) | This proposal (P3) | Port must not collide with existing services; expose only to in-network clients by default; document the port in `config/process.env.example` |
| Flask `/mapi/ai/v1/confirm` (new) | Analyst widget (`malcolm-ai-widget.js`) | This proposal (P4) | Must accept `{thread_id, approve: bool}`; resume via `Command(resume=...)`; widget update is a separate small UI proposal — for v1 the endpoint is callable via curl/Postman until the widget is updated |
| Model card schema (new `langchain_provider:` field) | Graph compile-time provider selection | This proposal (P1) | Backwards-compatible default (`any-llm` if absent); breaks no existing card |

## prop-langgraph-0513/P0: Aigentic workflow pattern

**Single worktree, single implementer.** The migration is serial across phases (each phase's changes flow through the same set of files), and the dependency chain prevents meaningful parallelism. Phase 0 ceremony (multi-worktree split, subagent roles) is **skipped**. All implementation lands on branches `prop-langgraph-0513/<phase-slug>` derived from `langchain-poc`.

---

## prop-langgraph-0513/P1: Foundation & dependencies

**Effort**: M — 1 day.

### prop-langgraph-0513/P1.1 Dependency adds

Add to `api/requirements.txt` (the AI-application dependency file — Malcolm has per-service `requirements.txt` files; there is no top-level one. The existing pins at `api/requirements.txt:12-15` for `any-llm-sdk[ollama,anthropic,openai]`, `mcp>=1.0.0`, and `pydantic>=2.7.2,<3.0.0` remain alongside the new pins below):

```
langgraph>=1.0,<2
langchain>=1.0,<2
langchain-core>=1.0,<2
langchain-anthropic>=1.0,<2
langchain-ollama>=1.0,<2
langchain-openai>=1.0,<2
langchain-mcp-adapters>=0.2.2,<0.3
mcp>=1.6
```

*Note on the 1.x bump (Patch 11, ratified at integration commit `bd2b4022`)*: the proposal's original `>=0.3,<0.4` window for the langchain-* + langgraph ecosystem is not satisfiable in combination with `langchain-mcp-adapters>=0.2.2,<0.3` — adapter 0.2.2 requires `langchain-core>=1.0.0`, adapter 0.2.0 fails at import (`ModuleNotFoundError: langchain_core.messages.content`), and `langgraph>=0.3,<0.4` itself pins `langchain-core<0.4`. The only viable resolution is to bump the entire ecosystem to 1.x, at which point the adapter window resolves to 0.2.2 cleanly. LangGraph 1.0 release notes (2025-10-22) state "no breaking changes" in the core `StateGraph`/`BaseCheckpointSaver` API surface; the only deprecation relevant to this fork (`create_react_agent`) is not in use.

Keep `any-llm-sdk[ollama,anthropic,openai]` and `pydantic>=2.7.2,<3.0.0` — both still used by the HYBRID provider layer and the state schema respectively.

Extend `docker-compose.override.yml`'s `pip install` line to include the new packages. **Note**: per audit §2.12, the override's runtime pip-install pattern is itself fragile and re-installs deps the base image should have. Address in P8 documentation (not by changing the base image — out of scope).

### prop-langgraph-0513/P1.2 ADR-007 creation

Per the audit (§2.13.S), `api/project/ai/mcp/run_servers.py:73` cites `docs/adr/007` which doesn't exist. Create the directory and ADR-007:

```
docs/adr/
  README.md                           # ADR index + how-to
  007-langgraph-orchestrator.md       # this proposal's adoption decision
```

ADR-007 documents the migration decision (one page, references this proposal). It satisfies the dangling citation and creates the `docs/adr/` infrastructure for future decisions.

*Note: jumping straight to ADR-007 (rather than backfilling ADR-001 through ADR-006 first) is intentional — the existing `run_servers.py:73` citation locks in the number 007 for this decision. Retrospective backfill of earlier ADRs is a future docs-hygiene task, out of scope for this proposal.*

### prop-langgraph-0513/P1.3 Model card schema extension

Add `langchain_provider:` field to `ModelDef` (`config/models/catalog.py`). Default: `null` (means "use `any-llm` bridge"). The allowed values match the Python package names (disambiguating from the existing `provider:` field and aligning with the import strings each card resolves to); the catalog loader rejects any value not in `ALLOWED_LANGCHAIN_PROVIDERS`. Add this field to each existing model card with the appropriate value:

- Anthropic cards → `langchain_provider: langchain_anthropic`
- Ollama cards → `langchain_provider: langchain_ollama`
- OpenAI cards (when added) → `langchain_provider: langchain_openai`

*Note on state schema:* the landed `AgentState.investigation` field is the singular `InvestigationDelta` folded by `_investigation_reducer` (deep-merge framing), NOT a list. The schema snippet earlier in this proposal renders it with `list[...]` but the iteration spec's singular wording won the deviation during M1-I1-04/05; the singular form is authoritative.

### Deliverables

- [ ] `requirements.txt` updated and `docker-compose.override.yml` pip-install extended
- [ ] `docs/adr/README.md` and `docs/adr/007-langgraph-orchestrator.md` exist
- [ ] All existing model cards carry a `langchain_provider:` field

---

## prop-langgraph-0513/P2: State, graph, OpenSearchSaver

**Effort**: XL — 3 days. This is the heavy phase.

### prop-langgraph-0513/P2.1 `AgentState` schema

Implement `api/project/ai/agent/state.py` containing `AgentState`, `AuditEntry`, `InvestigationDelta`. Pydantic v2, all fields typed, reducers on `audit_trail` and `investigation`.

### prop-langgraph-0513/P2.2 `OpenSearchSaver`

Implement `api/project/ai/agent/checkpoint/opensearch_saver.py` as a `BaseCheckpointSaver` subclass. Index template lives at `api/project/ai/agent/checkpoint/index_template.json`. Bootstrap is via a one-shot script run at container start (extension of the existing `docker-compose.override.yml` startup) — gated by an `AI_CHECKPOINT_BOOTSTRAP_ON_START=true` env var so re-runs are idempotent.

Functional requirements:
- `put(config, checkpoint, metadata, new_versions)` — atomic write via `_seq_no`/`_primary_term`; MUST retry on `VersionConflictEngineException` (bounded — landed `_MAX_PUT_RETRIES=5`) so an interleaved `put_writes` bumping seq_no doesn't propagate as `CheckpointConflictError` to the caller
- `get_tuple(config)` — latest checkpoint for a `thread_id`; sort by `checkpoint_id` keyword desc (langgraph's ULID-prefix ordering is the authoritative monotonic order)
- `list(config, ...)` — paged enumeration. Primary sort is `checkpoint_id` desc; the `version` field exists only for `before=` range filters. Tests asserting "latest first" MUST sort by `checkpoint_id`, not `version`.
- `put_writes(config, writes, task_id, task_path)` — pending writes for resumability. MUST be `scripted_upsert` (or `doc_as_upsert`) so a fresh `checkpoint_id` whose parent `put` hasn't landed yet creates a minimal seed doc (`{thread_id, checkpoint_ns, checkpoint_id, pending_writes: []}`) instead of raising `NotFoundError(404, 'document_missing_exception')`. langgraph's interrupt/resume flow legitimately calls `put_writes` for a `checkpoint_id` whose parent `put` hasn't landed yet (the resume `Command` writes channel deltas before the next full snapshot). The existing painless dedup script (negative-slot OVERWRITE / positive-slot SKIP-EXISTING) runs on both fresh and existing docs.

**Client construction**: pure dependency injection — `OpenSearchSaver(client=os_client, index_prefix=...)`. A future env-vars-to-client builder helper is intentionally NOT inside the saver: bootstrap (the container-startup wiring under `agent/checkpoint/bootstrap.py`) owns startup wiring; tests own per-fixture client construction.

**`version` field semantics**: `version` is a `long` field derived from a hash of the first 8 bytes of `checkpoint_id` — it is monotonic-ish but NOT a strict counter. Use `checkpoint_id` for ordering; `version` for `before=` range filters only.

**Index template registration**: bootstrap MUST register BOTH the `malcolm_ai_checkpoints` template AND the `malcolm_ai_traces` template (see P2.4 + P6.1); both are idempotent. The traces template carries the 19 Data-Prepper-compatible top-level fields (`traceId`, `spanId`, `parentSpanId`, `traceState`, `name`, `kind`, `startTime`, `endTime`, `durationInNanos`, `serviceName`, `traceGroup`, `traceGroupFields`, `droppedAttributesCount`, `droppedEventsCount`, `droppedLinksCount`, `status`, `attributes`, `instrumentationScope`, `resource`, plus `events` and `links`).

**Rollover note**: the single-rollover-style `{index_prefix}-000001` index is the M1 target; ISM/rollover is a forward-compatible post-M1 follow-on (no saver API change required).

Tests live at `tests/test_opensearch_saver.py` and run against the in-compose `opensearch` service. The integration test container (which currently expects external MCPs on ports 8086/8087 — audit §2.13.R) is **not** modified; this proposal's tests use the existing `opensearch` service and pytest fixtures, not the `tests/test_integration.py` external-MCP fixture.

### prop-langgraph-0513/P2.3 Graph topology

Implement `api/project/ai/agent/graph.py` containing the `compile_graph()` factory. Node implementations:

- `router` — chooses workflow vs single-step path
- `workflow_step_planner` — reads next step from `state.workflow_ctx`
- `safety_gate` — three conditional edges based on `state.safety_mode`
- `tool_selector` — calls the LLM via `model.with_structured_output(ToolSelection)`; sets `state.pending_confirmation` if tool is tagged destructive
- `tool_executor` — `ToolNode` over the merged direct + MCP tool list
- `result_postprocessor` — flattens `opensearch:search` / `arkime:list_sessions` hits, derives navigation URLs
- `workflow_advance` — applies `{prev.field}` substitution to next step, increments `step_idx`, decides loop vs terminate

Edge wiring (key edges, ratified by M1-I2-04 + M2-I2-01):

- `router → workflow_step_planner` (workflow path) or `router → safety_gate` (single-step path)
- `workflow_step_planner → safety_gate` — safety gating applies per workflow step (workflows do NOT bypass `safety_gate`); M2-I2-01's workflow runtime executor consumes this routing
- `safety_gate → {safety_single, safety_two_step, safety_disabled}` (conditional on `state.safety_mode`)
- each safety branch → `tool_selector`
- `tool_selector → tool_executor` (with `interrupt_before` pause if `state.pending_confirmation` set)

Static `interrupt_before=["tool_executor"]` per OQ-3 resolution.

### prop-langgraph-0513/P2.4 OpenSearch+OTel tracing wiring

Wire `opentelemetry-sdk` + `opentelemetry-exporter-otlp` to emit per-node spans. The OpenSearch exporter writes traces to `malcolm_ai_traces-*` (separate from the audit and checkpoint indexes). `LANGFUSE_*` env vars, if set, route a secondary export to Langfuse (per OQ-6).

### Deliverables

- [ ] `agent/state.py`, `agent/checkpoint/opensearch_saver.py`, `agent/graph.py`
- [ ] `tests/test_opensearch_saver.py` green against the in-compose OpenSearch
- [ ] `tests/test_graph_topology.py` green — at least one end-to-end test through the graph with a mock model
- [ ] OTel spans observable in OpenSearch Dashboards for a sample run

---

## prop-langgraph-0513/P3: Tools (direct + MCP coexistence)

**Effort**: L — 2 days.

### prop-langgraph-0513/P3.1 Direct-HTTP tools migrated to `@tool`

Rewrite `agent/tools.py` to expose the 16 direct-HTTP tools (OpenSearch, Arkime, Malcolm-API, NetBox) as LangChain `@tool` decorators. Each tool:

- Keeps its current name (`opensearch:search`, `arkime:list_sessions`, ...) via the `@tool(name="...")` argument
- Reads HTTP auth from env vars exactly as today via `connections.py`
- Returns the same JSON shapes today's `ToolRegistry.execute()` returns
- **Fixes the SSL-off override** (audit §2.4): replace the hard-coded `verify=False` (`tools.py:52`) with respect-the-env-var behavior controlled by `OPENSEARCH_VERIFY_SSL` (default: `false` for backwards compatibility, but the var is now read)

The 16 tools include the **`netbox` tools** which currently read `NETBOX_TOKEN` from env but never pass it to a request builder (audit §2.4). Fix this dead-code in the migration — wire the token into the Authorization header.

### prop-langgraph-0513/P3.2 MCP streamable-HTTP transport

Extend `api/project/ai/mcp/run_servers.py` to register both stdio and streamable-HTTP transports on `malcolm` and `malcolm-api` servers. Port assignments documented in `config/process.env.example`; defaults that don't collide with existing services. External Claude Desktop / Cursor users keep their stdio configuration unchanged.

### prop-langgraph-0513/P3.3 `MultiServerMCPClient` wiring

Implement `agent/mcp_client.py` that instantiates a `MultiServerMCPClient` connecting to both MCP servers over HTTP (not stdio — the LangGraph process is in the same compose stack, HTTP is cheaper than spawning subprocesses), calls `get_tools()`, and returns a list ready to merge with the direct-HTTP tools list.

`tool_name_prefix=True` is set so MCP tool names get prefixed (`malcolm_ask`, `malcolm_api_list_fields`) — preventing collisions with direct-tool names like `opensearch:search`.

### prop-langgraph-0513/P3.4 Pagination middleware

Per R2 §5 gotcha 3: neither LangGraph nor `langchain-mcp-adapters` provides auto-pagination. Re-implement the hand-rolled loop's `_PAGE_SIZE=50` + `next_page` pseudo-tool pattern as a tool-wrapping middleware. Implementation: `agent/middleware/pagination.py` decorates each `@tool` with logic that:

- Detects responses where `len(rows) > _PAGE_SIZE`
- Stores the full result on `state.paged_handle` with a stable `cursor`
- Returns only the first page + a `next_page_cursor` to the LLM
- A new `core:next_page` tool retrieves subsequent pages from `state.paged_handle`

### prop-langgraph-0513/P3.5 `AuditedTool` factory

Per R3 §6: every tool — direct or MCP-sourced — is wrapped by an `AuditedTool` factory that returns a `StructuredTool` whose `func` appends to `state.audit_trail` via the reducer. Implementation: `agent/middleware/audit.py`. This closes audit §2.8 ("Audit every MCP tool call — ❌ not wired") **by construction** — no code path can register a tool without going through this factory.

### Deliverables

- [ ] `agent/tools.py` rewritten; 16 tools as `@tool`s; NetBox token wired; SSL-verify honors env var
- [ ] `mcp/run_servers.py` exposes both stdio and HTTP transports
- [ ] `agent/mcp_client.py` builds a working `MultiServerMCPClient`
- [ ] `agent/middleware/pagination.py` + `core:next_page` tool
- [ ] `agent/middleware/audit.py` + integration into the tool registration path
- [ ] `tests/test_tools.py` — every tool registered via `AuditedTool`; every large-response path produces a paginated cursor

---

## prop-langgraph-0513/P4: Safety, audit, HITL

**Effort**: L — 2 days.

### prop-langgraph-0513/P4.1 SafetyGate as graph nodes

`safety_gate` becomes three explicit branches:

- `single` — one LLM call with the safety suffix in the system prompt; returns a `ToolSelection`
- `two_step` — router model picks a tool name; default model (or a per-step-specified model) fills params with the tool's per-tool param schema
- `disabled` — bypass; conditional edge to `tool_selector` directly

Each branch is a separate `RunnableLambda` so the topology is legible. The router/default model split for `two_step` is parameterized via `RunnableConfig`:

```python
{"configurable": {"models": {"router": <BaseChatModel>, "default": <BaseChatModel>}}}
```

### prop-langgraph-0513/P4.2 Destructive-tool HITL

Tool manifest (`config/tools/manifest.yml`) gains a `destructive: true` flag on `arkime:export_pcap` and `arkime:hunt_create`. The `tool_selector` node sets `state.pending_confirmation = {tool, params, cost_estimate}` for any destructive tool. The static `interrupt_before=["tool_executor"]` then pauses the graph.

Flask side: new `POST /mapi/ai/v1/confirm` accepting `{thread_id, approve: bool, modifications?: dict}`. The handler resumes the graph via `Command(resume=approve)` after optionally amending params from `modifications`. Audit entry is written regardless of approve/deny.

**Resume contract**: `/confirm` MUST clear `state.pending_confirmation` (write `None`) on the resume `Command`. The amended params are preserved on the resume's `AuditEntry.params["amended_params"]` — that is the authoritative record of any modifications; the `pending_confirmation` field is for HITL signaling only. This makes the documented HTTP 409 `{"error": "already_resolved", "thread_id": ...}` branch reachable for a second-operator UI surface: a second `/confirm` call against the same `thread_id` sees no `pending_confirmation` and returns 409 instead of attempting to re-resume.

Cost-estimate computation for `arkime:export_pcap` and `arkime:hunt_create` is best-effort — uses the search-result count from the preceding step if available; otherwise returns `null` with `estimate_unavailable: true`. Better cost-estimation is out of scope (future proposal).

### prop-langgraph-0513/P4.3 R-override defensive routing

The `tool_selector` node attempts the LLM call with the configured primary model. On any of:

- Tool-call parsing failure (empty `tool_calls` field, malformed JSON, validation error against `ToolSelection`)
- Empty `structured_response` per LangChain Issue #36349
- A throw from `with_structured_output()`

…the node records the failure in `state.routing_attempts`, walks a model-card-defined fallback chain (e.g., `ollama-llama-3_1-8b` → `anthropic-claude-haiku`), and retries. If the chain exhausts without a parseable `ToolSelection`, the node emits a `core:fallback_exhausted` final answer with the failure trail.

Model card gains a `fallback_chain: [<model-id>, ...]` optional field for this.

### Deliverables

- [ ] `agent/safety.py` — three graph-node implementations
- [ ] `config/tools/manifest.yml` — `destructive:` flag on the two Arkime tools
- [ ] Flask `/mapi/ai/v1/confirm` endpoint with audit-write
- [ ] Model cards carry `fallback_chain:` where appropriate
- [ ] `tests/test_safety_modes.py`, `tests/test_destructive_interrupt.py`, `tests/test_fallback_routing.py`

---

## prop-langgraph-0513/P5: Workflow runtime executor

**Effort**: M — 1 day.

### prop-langgraph-0513/P5.1 YAML → runtime executor

The 5 workflows currently shipped (`config/workflows/*.yml`) keep their YAML format unchanged. A new `agent/workflow_executor.py` is the body of the `workflow_step_planner` node — it reads the current step from `state.workflow_ctx`, enforces the step's `tools=[...]` allowlist (`loop.py:110-118` equivalent), and applies `{prev.field}` substitution (`loop.py:259-270` equivalent) before delegating to the next graph node.

No code generation. No per-workflow subgraphs.

### prop-langgraph-0513/P5.2 Investigation export as projection

The current `_export_investigation()` (`agent/loop.py:151-202`) writes a markdown file at workflow end. Reimplement it as a projection from `state.investigation` (the new reducer-accumulated structured data) into the same markdown format. The markdown export is still useful (it's the analyst handoff artifact), but the canonical store is now `state` + `OpenSearchSaver`.

`MALCOLM_INVESTIGATIONS_DIR` keeps the markdown drop for backwards compatibility (`list_investigations` / `get_investigation` MCP tools keep working).

### Deliverables

- [ ] `agent/workflow_executor.py` with allowlist enforcement and `{prev.field}` substitution
- [ ] `tests/test_workflows.py` — all 5 shipped workflows pass an end-to-end test
- [ ] `_export_investigation` reimplemented as a projection from `state.investigation`

---

## prop-langgraph-0513/P6: Caller migration (Flask + MCP)

**Effort**: L — 2 days.

### prop-langgraph-0513/P6.1 Flask routes

Rewrite `api/project/ai/routes.py`:

- `POST /ask` — drives the graph for one step (single or two_step safety mode); preserves the existing `mode` body field semantics
- `POST /workflow` — drives the graph for a full workflow; returns final result or paused `thread_id` if a HITL interrupt fired
- `POST /execute` — preserved with same `AI_EXECUTE_ENABLED` gating + rate limit, drives the graph in execute-on-success mode
- `POST /confirm` — **new**, per P4.2
- `GET /status` — wire `AI_ENABLED` env var per audit §2.13.P recommendation, since we're rewriting routes.py anyway
- `GET /commands` — unchanged

The module docstring's stale `/intent` reference (audit §2.13.Q) is also fixed in this rewrite.

**Runtime tracing-callback wiring**: any caller compiling a graph against `OpenSearchSaver` MUST attach `LangGraphSpanCallbackHandler` to the runtime invoke config — typically via `graph.with_config({"callbacks": [handler]})` at compile time so every subsequent `.invoke(...)` picks it up. Gate via the `MALCOLM_AI_TRACING_DISABLED` env var (presence ⇒ no-op; absence ⇒ wire the callback). The `make_tracing_callback()` builder is idempotent at the `TracerProvider` level (bootstraps OpenSearch `_bulk` primary + optional Langfuse secondary on first call; subsequent calls return the existing provider's handler). Without this wiring the `malcolm_ai_traces-*` index stays empty system-wide even after successful checkpoint commits — the M1-I2-05 OTel exporter exists but is never installed into the api runtime's invoke config until P6.1 lands.

### prop-langgraph-0513/P6.2 MCP `ask` and `workflow` tools

In `api/project/ai/mcp/malcolm_server.py`, the `ask` tool currently routes via `SafetyGate` and returns `{tool, params, safe}` without dispatching (`malcolm_server.py:94`). The `workflow` tool dispatches via `agent.loop.run_agent()` (`:404`). Both are reimplemented to drive the new graph:

- `ask` → invokes the graph with `mode=navigate`; returns the same shape (`{tool, params, safe}`) so external clients see no contract change
- `workflow` → invokes the graph with the workflow name; returns the final result

### prop-langgraph-0513/P6.3 Delete the hand-rolled loop

Delete `agent/loop.py` (the 419-LOC ReAct loop), the existing `agent/models.py` `StepDecision`/`AgentState`/`ToolSelection` (replaced by `agent/state.py`), and the existing `llm/safety.py` (replaced by `agent/safety.py`).

Replaces with new files; no shim layer, no backwards-compatibility re-exports — the greenfield rewrite was the user's Phase 1 choice. Anything still importing the old modules at this phase is a caller migration that was missed in P6.1/P6.2.

### Deliverables

- [ ] `routes.py` rewritten; all routes drive the graph; `/confirm` shipped
- [ ] `mcp/malcolm_server.py` `ask` and `workflow` tools rewritten
- [ ] `agent/loop.py`, old `agent/models.py`, old `llm/safety.py` deleted
- [ ] No imports of the deleted modules remain anywhere in the codebase
- [ ] `tests/test_routes.py` — every route returns the same shape it did before the migration for the golden-path requests

---

## prop-langgraph-0513/P7: Acceptance — benchmarks & integration

**Effort**: M — 1 day.

### prop-langgraph-0513/P7.1 Re-run the 14-query benchmark

`api/project/ai/tests/benchmark_models.py` is re-run against the migrated stack. The acceptance criterion (per R-override mitigation): **the new default model (`ollama-llama-3_1-8b`) must achieve routing accuracy ≥ the current default's (`llama-3_2-3b`) recorded accuracy in `results.jsonl`** on the same 14-query set. If it does not, the proposal exits to a revision pass (re-evaluate default-model choice — possibly Gemma 4 if Ollama version supports it by then).

Anthropic Claude Haiku is also re-benchmarked as the fallback model — must achieve ≥ 95% routing accuracy as the floor of the fallback chain.

### prop-langgraph-0513/P7.2 Integration test sweep

- `tests/test_integration.py` — note that this currently expects external MCPs on 8086/8087 (audit §2.13.R) which don't exist; the proposal does not fix this (the missing community MCPs are out of scope), but does add a `@pytest.mark.skip_if_no_external_mcp` decorator to make the failure mode obvious
- New `tests/test_e2e_workflow.py` — every shipped workflow runs end-to-end against the new graph
- New `tests/test_hitl_resume.py` — destructive-tool interrupt + resume round-trip
- New `tests/test_checkpoint_resume.py` — `OpenSearchSaver` round-trip — a thread is paused mid-workflow, the process is restarted, and the same `thread_id` resumes correctly

### Deliverables

- [ ] Benchmark passes acceptance threshold; new `results.jsonl` committed
- [ ] All new tests green
- [ ] `tests/test_integration.py` skips cleanly when external MCPs absent (no false failures)

---

## prop-langgraph-0513/P8: Documentation & supersession

**Effort**: S — 0.5 days.

### prop-langgraph-0513/P8.1 Doc supersession patches

Apply the supersession patches listed in `supersession-patches.md` (to be filled in P7 of the SOP — see the proposal's own Phase 7 in the SOP sense, not this proposal's P8):

- `docs/ai-integration/malcolm-ai-integration.md:510` — reversal marker
- `docs/ai-integration/AI_BRANCH_OVERVIEW.md:296` — historicize the "No LangChain/LangGraph" claim
- `docs/ai-integration/onboarding-05-08-2026.md:30,54,213` — append 2026-05-xx update marker (this is an audit snapshot, do not edit the body)
- `docs/ai-integration/proposals/README.md` — rewrite intro to point at the vendored SOP, fix broken link
- `docs/ai-integration/rafe-notes.md` — strike "any-llm gateway container deployed and wired" (HYBRID keeps any-llm but as a library, not a gateway)

### prop-langgraph-0513/P8.2 Delete the fork-local new-idea-investigation SOP

Per OQ-8 resolution: delete `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/malcolm-fork-sop-recreation-2026-05-08/` (entire tree). It is preserved in the AIGENTIC hub as a case study; the in-repo copy is now redundant.

### prop-langgraph-0513/P8.3 Operator-facing docs

Add `docs/ai-integration/AI_BRANCH_OVERVIEW.md` updates documenting:

- The new `/confirm` route and HITL flow
- The new `OPENSEARCH_VERIFY_SSL` env var honoring
- The new `langchain_provider:` model card field
- The new `fallback_chain:` model card field
- The new MCP streamable-HTTP port + config
- Index name conventions: `malcolm_ai_checkpoints-*`, `malcolm_ai_audit-*`, `malcolm_ai_traces-*`

### Deliverables

- [ ] All supersession patches applied
- [ ] Fork-local new-idea-investigation SOP deleted
- [ ] `AI_BRANCH_OVERVIEW.md` updated; counts corrected per audit §2.9 in the same pass
- [ ] `docs/adr/007-langgraph-orchestrator.md` finalized with the post-implementation realities

---

## Overlap with sibling proposals

**No sibling proposals exist** in `docs/ai-integration/proposals/` as of 2026-05-13 (this proposal is the first under the vendored SOP). The overlap matrix and boundary statement are therefore trivial. The `Action items (post-audit)` subsection is reserved for Phase 7 (overlap audit) findings.

### Action items (post-audit)

*Filled by Phase 7 of the SOP (revision & supersession patch list). Empty in this draft.*

---

## Implementation summary

| Phase | Effort | Tier | Blocks | Blocked by |
|---|---|---|---|---|
| P1 | 1d | 1 | P2 | — |
| P2 | 3d | 1 | P3, P4, P5, P6 | P1 |
| P3 | 2d | 1 | P4, P5, P6 | P2 |
| P4 | 2d | 1 | P6 | P3 |
| P5 | 1d | 1 | P6 | P3 |
| P6 | 2d | 1 | P7 | P4, P5 |
| P7 | 1d | 2 | P8 | P6 |
| P8 | 0.5d | 2 | — | P7 |
| **Total** | **12.5d** | | | |

*P0 (Aigentic workflow pattern) is omitted from this table because it is intentionally skipped — see `prop-langgraph-0513/P0` above. No deliverables, no effort.*

**12.5 days exceeds the "3 days – 2 weeks" Phase 1 sizing-heuristic bucket by 0.5d.** Driver: OQ-1's "OpenSearchSaver upfront" decision. Options for the downstream `hierarchical-initiative-planning` SOP:

- Accept the overflow as small (treat the proposal as upper-end of "standard").
- Split into two milestones: **M1 = P1–P5** (substrate + tools + safety + workflows; ~9d), **M2 = P6–P8** (caller migration + acceptance + docs; ~3.5d). M1 ships a working graph that the existing `agent/loop.py` callers don't yet use; M2 cuts callers over. This gives a parallelism point where Flask/MCP work could be done in a separate worktree from acceptance/docs.

The proposal recommends **the split** if planning capacity is constrained, otherwise the single-milestone path.

## Risks

| Risk | Mitigation |
|---|---|
| **R-override** — The March 2026 LangChain/Ollama rejection (`malcolm-ai-integration.md:510`) is only partially invalidated (R1 verdict: MEDIUM). Migration may surface tool-call parsing failures on small Ollama models. | Two layers: (a) the `fallback_chain` defensive routing in P4.3 catches failures at runtime and re-routes to Anthropic; (b) the 14-query benchmark in P7.1 is a hard acceptance gate. |
| **R-default-model** — `ollama-llama-3_1-8b` is more resource-intensive than `llama-3_2-3b` (8B vs 3B params). Operators on small Ollama containers may see slower responses. | Document the resource implication; keep `llama-3_2-3b` in the catalog as an explicit "fast but flaky" choice; surface the trade-off in `AI_BRANCH_OVERVIEW.md`. |
| **R-checkpointer-eventual-consistency** — `OpenSearchSaver` reads inherit OpenSearch's ≤1s refresh window. Same-thread reads in quick succession could see stale state. | Pin `refresh: "wait_for"` on critical writes (HITL resume, audit append); document the constraint. |
| **R-mcp-structured-content** — `langchain-mcp-adapters` issue #283 (structured tool results aren't propagated). The tools that today return rich JSON via MCP may lose the structured channel. | Affected tools surveyed in P3; for any tool that genuinely depends on `structuredContent`, document the limitation and either patch upstream or use the LangGraph `tool_interceptors` middleware as a workaround. |
| **R-mcp-port-collision** — adding streamable-HTTP transport requires a port. Existing Malcolm services consume many ports. | Pick ports outside the Malcolm-standard range; document in `config/process.env.example`; verify no collision in the compose stack as part of P3.2 acceptance. |
| **R-ssl-verify-toggle** — flipping `OPENSEARCH_VERIFY_SSL` from hard-coded-false to env-controlled may break deployments that depended on the implicit no-verify. | Default of `false` preserves current behavior; the change is opt-in. Document the new env var explicitly. |
| **R-rewrite-scope-creep** — greenfield rewrites are notorious for absorbing adjacent work. Audit §2.14 lists 10 follow-ups; only a subset is in scope. | The "What this is not" section is the boundary contract. Anything not listed there gets deferred to a separate proposal. |
| **R-test-coverage** — the existing test suite is thin (`tests/benchmark_models.py`, `tests/test_integration.py`, `tests/test_widget_playwright.py`). Greenfield code lands with low coverage if we don't deliberately add tests. | Every phase has a `tests/test_*.py` deliverable; P7 specifically lists three new test files. CI must run these on every implementation MR. |

## Success criteria

1. The custom ReAct loop (`agent/loop.py`), the `SafetyGate` (`llm/safety.py`), and the `ToolRegistry` execute path (`agent/tools.py`) are removed from the repo and no module imports them.
2. Every tool execution emits an audit entry (verifiable via `malcolm_ai_audit-*` index). Zero tool executions without an audit entry across a 24-hour soak test.
3. Every destructive tool invocation (`arkime:export_pcap`, `arkime:hunt_create`) pauses the graph for confirmation. Verified by integration test `tests/test_destructive_interrupt.py`.
4. The 14-query benchmark passes with `ollama-llama-3_1-8b` at ≥ the current `llama-3_2-3b` accuracy on the same query set.
5. A thread paused mid-workflow can be resumed in a new process via the same `thread_id`. Verified by `tests/test_checkpoint_resume.py`.
6. The Flask `/mapi/ai/v1/*` API contract is unchanged for the existing four routes (`/ask`, `/workflow`, `/execute`, `/status`, `/commands`). Verified by `tests/test_routes.py` against pre-migration response captures.
7. External MCP clients (Claude Desktop, Cursor) connecting to `malcolm_server.py` over stdio see no change in tool names, schemas, or behavior. Verified manually + via `tests/test_mcp_stdio_contract.py`.
8. `docs/adr/007-langgraph-orchestrator.md` exists and matches the implementation reality post-migration.

## Open questions

The 8 OQs raised in Phase 4 synthesis were all resolved by the user on 2026-05-13 (see `research-notes/02-synthesis-and-boundary.md` §"Resolutions"). The proposal commits to all 8 resolutions. The following residual questions remain:

- **OQ-R1**: Should the M1/M2 split (Implementation summary) be the default planning path, or only invoked if capacity is constrained? — leaning: ask the downstream planning SOP to make this call based on capacity.
- **OQ-R2**: What's the Gemma 4 vs Llama 3.1 8B trade-off if Ollama's compose-stack version supports Gemma 4 natively by P7 time? — leaning: defer to P7 benchmark and choose data-driven; the proposal commits to Llama 3.1 8B but does not preclude a P7-time switch if Gemma 4 outperforms.
- **OQ-R3**: Should `langchain-openai` actually ship in `requirements.txt` if no OpenAI model cards exist today? — leaning: yes (cheap, common BYOAPI request), but acknowledge it's speculative.
- **OQ-R4**: Should the Investigation IR markdown export be retained at all, or only the OpenSearch-backed substrate? — leaning: keep markdown (analyst handoff artifact), but flag in P8 docs that it's a *projection*, not the source of truth.

## Tracking notes

**Research backing**:
- `docs/ai-integration/proposals/prop-langgraph-0513/research-notes/00-scope-statement.md` (P1)
- `docs/ai-integration/proposals/prop-langgraph-0513/research-notes/01-prior-art-summary.md` (P2)
- `docs/ai-integration/proposals/prop-langgraph-0513/research-notes/02-synthesis-and-boundary.md` (P3+P4 — includes raw R1/R2/R3/R4 citations)
- Raw research transcripts: `/tmp/claude-1001/.../tasks/{a4d07d03,a9ac61f5,a73494101,a1bad8091}*.output` (ephemeral; key facts captured in 02-synthesis-and-boundary.md)

**Slug registry entry**: `docs/ai-integration/proposals/SLUGS.md` — `prop-langgraph-0513`

**Related proposals**: none (first proposal under the vendored SOP in this fork).

**Related ADRs**: `docs/adr/007-langgraph-orchestrator.md` (to be created in P1).

**Affected upstream docs** (will be patched in SOP Phase 7):
- `docs/ai-integration/malcolm-ai-integration.md:510`
- `docs/ai-integration/AI_BRANCH_OVERVIEW.md:296`
- `docs/ai-integration/onboarding-05-08-2026.md` (append-only)
- `docs/ai-integration/proposals/README.md`
- `docs/ai-integration/rafe-notes.md`

**Deletions** (SOP Phase 7):
- `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/malcolm-fork-sop-recreation-2026-05-08/` (entire tree, per OQ-8 resolution)

---

## Revision history

### Revision 2026-05-13 — Initial draft

- First draft of the proposal authored under SOP `research-and-proposal-authoring` v1.2, following Phases 1–4. Phase 5 (slug allocation + draft) is this commit.
- All 8 Open Questions resolved by user before draft (recorded in `research-notes/02-synthesis-and-boundary.md`).
- Pending: Phase 6 overlap audit (next), Phase 7 revisions + supersession patches, Phase 8 stability declaration.

### Revision 2026-05-13 — Post-audit revisions

Phase 6 overlap-audit verdict: `pass-with-concerns` (0 blockers, 2 concerns, 6 informational). Audit report at `prop-langgraph-0513/audit-report.md`. Applied:

- **F1** (concern): `requirements.txt` → `api/requirements.txt` (P1.1; corrected to reflect Malcolm's per-service deps file structure)
- **F2** (concern): `config/process.env` → `config/process.env.example` (P3.2, Cross-cutting integration points table; corrected to reflect the committed `.example` artifact convention)
- **F3** (informational, optional polish): added a footnote under the Implementation Summary table noting P0 is intentionally absent
- **F4** (informational, optional polish): added the one-line note to P1.2 explaining why ADR-007 is the first ADR

No re-audit required — all four edits are mechanical path/text corrections. Supersession-patches list filed at `prop-langgraph-0513/supersession-patches.md` (Phase 7 deliverable).
