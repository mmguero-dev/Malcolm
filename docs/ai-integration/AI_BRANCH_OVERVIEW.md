# Malcolm AI Integration — Branch Overview

**Branch:** `malcolm-ai-integration` (post-migration tip: `langchain-poc` — see ADR-007)
**Substrate (post 2026-06-10 cutover):** LangGraph `StateGraph` with `OpenSearchSaver` checkpointer, MCP tools surfaced via `langchain-mcp-adapters` over streamable-HTTP, defensive-routing fallback chain, HITL `interrupt_before` on destructive tools.

> ## ⚠️ Before you run anything: read [`DEV_STACK.md`](./DEV_STACK.md)
>
> This document describes **what the system is**, not how to run it. Do **not**
> `docker compose up` this stack on a workstation — the 29-container stack
> OOM'd and took a 62 GiB host down on 2026-07-07. The stack runs on rlyeh and
> you reach it over an ssh tunnel.
>
> [`DEV_STACK.md`](./DEV_STACK.md) is the operational runbook: spin-up, the
> tunnel, telemetry, **how to run the test suite** (it cannot run in the api
> container as shipped), MCP server startup, and host sync.

## What This Is

An AI-powered analyst assistant for Malcolm that works in two modes:

1. **Analyst Widget** — A floating chat panel injected into every Malcolm UI page. Analysts type natural language or slash commands to navigate dashboards, search sessions, and investigate alerts. The default model is `phi4-q4_K_M` (Phi-4 14B at q4_K_M via Ollama) for air-gapped deployments, with a local `llama-3_2-3b-q3_K_M` fallback in the defensive-routing chain.

2. **MCP Interface** — External AI agents (Claude, Gemini, ChatGPT, custom SOC tools) connect via Model Context Protocol to query Malcolm programmatically. Malcolm is a "useful dumb tool" that exposes its data — it doesn't try to be the AI. The MCP servers (`malcolm`, `malcolm-api`) ship **two transports**: streamable-HTTP (in-compose use by the same-stack LangGraph) and stdio (external clients).

## Architecture

```
                    ┌──────────────────────────────────────┐
                    │         External AI Agents           │
                    │   (Claude, Gemini, SOC tooling)      │
                    └────────────┬─────────────────────────┘
                                 │ MCP (stdio  OR  streamable-HTTP)
                    ┌────────────▼─────────────────────────┐
                    │       Malcolm MCP Servers            │
                    │   malcolm        :8085 (HTTP) + stdio│
                    │   malcolm-api    :8088 (HTTP) + stdio│
                    └────────────┬─────────────────────────┘
                                 │ in-compose: MultiServerMCPClient (HTTP)
                    ┌────────────▼─────────────────────────┐
                    │   LangGraph StateGraph (agent/graph) │
                    │                                      │
                    │  workflow_step_planner               │
                    │     │                                │
                    │     ▼                                │
                    │  safety_gate (route guard)           │
                    │     │                                │
                    │     ▼                                │
                    │  tool_selector  (defensive routing:  │
                    │     │            primary + fallback  │
                    │     │            chain per ModelDef) │
                    │     ▼                                │
                    │  [interrupt_before destructive tools]│
                    │     │                                │
                    │     ▼                                │
                    │  tool_executor                       │
                    │     │                                │
                    │     ▼                                │
                    │  END → final answer + Investigation  │
                    │                                      │
                    │  Checkpointer: OpenSearchSaver       │
                    │  Callbacks:    LangGraphSpanHandler  │
                    └────────────┬─────────────────────────┘
                                 │
              ┌──────────────────┼─────────────────┐
              │                  │                 │
    ┌─────────▼──────┐  ┌────────▼───────┐ ┌───────▼────────┐
    │ Direct-HTTP    │  │ MCP-sourced    │ │ Audit wrapper  │
    │ tools          │  │ tools (via     │ │ (every tool    │
    │ (agent/tools)  │  │ adapter)       │ │ passes through)│
    └─────────┬──────┘  └────────┬───────┘ └────────────────┘
              │                  │
              ▼                  ▼
    ┌─────────────────────────────────────────────────────┐
    │     Arkime · OpenSearch · NetBox · Strelka          │
    └─────────────────────────────────────────────────────┘

    ┌──────────────────────────────────────────────┐
    │            Analyst Chat Widget               │
    │    (nginx-injected JS, non-Shadow-DOM)       │
    │         malcolm-ai-widget.js                 │
    │                    │                         │
    │   Flask routes (routes.py)                   │
    │   /ask · /workflow · /execute · /confirm     │
    │         │                                    │
    │   shared _get_confirm_graph() singleton      │
    │   bound to OpenSearchSaver(checkpoints)      │
    └──────────────────────────────────────────────┘
```

The runtime substrate is a compiled LangGraph `StateGraph` (`agent/graph.py:compile_graph()`); the legacy hand-rolled loop, `SafetyGate`, and `ToolRegistry` shim were deleted at M3-I1-06.

## Code Location

All AI code lives in `api/project/ai/`. The widget is `nginx/landingpage/js/malcolm-ai-widget.js`.

### Directory Layout

```
api/project/ai/
├── mcp/                          # MCP servers (what we ship)
│   ├── malcolm_server.py         #   AI orchestrator — ask, pivot, workflow, dashboards
│   ├── malcolm_api_server.py     #   Wraps Malcolm's own /mapi/ endpoints
│   ├── run_servers.py            #   HTTP + stdio launcher (see api/project/ai/mcp/README.md)
│   └── README.md                 #   Operator-facing transport + env-var reference
│
├── llm/                          # LLM interaction layer (legacy any-llm path retained for airgap fallback)
│   ├── client.py                 #   Provider-agnostic calls via any-llm (secondary path)
│   └── prompts.py                #   Context-aware system prompt building (still used by safety.py
│                                 #   to assemble the routing-shortcut catalogue)
│
├── agent/                        # LangGraph substrate (replaces the hand-rolled loop)
│   ├── graph.py                  #   compile_graph() — StateGraph factory (proposal P2.3)
│   ├── state.py                  #   AgentState (Pydantic), reducers, AuditEntry,
│   │                             #   PendingConfirmation, InvestigationDelta (singular)
│   ├── safety.py                 #   safety_gate + tool_selector nodes + R-override
│   │                             #   defensive-routing fallback chain (proposal P4.1/P4.3)
│   ├── selections.py             #   ToolSelection / ToolParams / ToolRoute (canonical home)
│   ├── tools.py                  #   Direct-HTTP @tool functions (audit-wrapped)
│   ├── mcp_client.py             #   MultiServerMCPClient wiring (streamable-HTTP transport)
│   ├── middleware/pagination.py  #   Pagination + audit_wrap middleware
│   ├── checkpoint/
│   │   ├── opensearch_saver.py   #   OpenSearchSaver (BaseCheckpointSaver impl) + dedup script
│   │   ├── bootstrap.py          #   Idempotent index-template + index registration:
│   │   │                         #     malcolm_ai_checkpoints-000001
│   │   │                         #     malcolm_ai_traces-000001
│   │   ├── index_template.json   #   Checkpoint mapping
│   │   └── traces_index_template.json  # Data-Prepper-compatible OTel trace mapping
│   ├── tracing/                  #   LangGraphSpanCallbackHandler + OpenSearch _bulk exporter
│   │                             #   (spans -> malcolm_ai_traces-*; Langfuse path dormant/opt-in)
│   └── workflows.py              #   WorkflowRegistry — YAML workflow loader
│
├── config/                       # All YAML-driven configuration
│   ├── ai.yml                    #   Engine config (default model, safety mode)
│   ├── loader.py                 #   YAML loader with ${ENV_VAR:-default} interpolation
│   ├── settings.py               #   Typed AISettings from ai.yml
│   ├── tools/                    #   Tool manifest (single source of truth)
│   │   ├── manifest.yml          #     UI-level → service-level tool mapping
│   │   ├── catalog.py            #     ToolManifest loader
│   │   └── translators.py        #     Param translation functions
│   ├── models/*.yml              #   Model cards (43 Ollama/Anthropic models, incl. quant ladders)
│   ├── models/catalog.py         #   ModelCatalog — glob-based auto-discovery
│   ├── commands/*.yml            #   Slash command definitions (5 commands)
│   ├── commands/catalog.py       #   CommandCatalog
│   ├── dashboards/*.yml          #   Dashboard metadata (61 dashboards, profiles, pivots)
│   ├── dashboards/catalog.py     #   DashboardCatalog — search, URL generation
│   ├── prompts/<adapter>/*.yml   #   Per-tool few-shot examples and field guides
│   ├── prompts/catalog.py        #   PromptCatalog
│   └── workflows/*.yml           #   Multi-step investigation definitions (5 workflows)
│
├── connections.py                # Centralized service connection config
├── context.py                    # Filter merging + time inheritance
├── enrichment.py                 # Deterministic artifact extraction (regex)
├── field_mappings.py             # ECS ↔ Arkime field translation + URL builders
├── audit.py                      # Audit logger (writes to OpenSearch)
├── rag.py                        # RAG pipeline for field documentation search
├── routes.py                     # Flask routes bridging widget → MCP
│
├── tests/
│   ├── benchmark_models.py       #   Model benchmark framework (14 queries)
│   ├── test_integration.py       #   Integration tests
│   └── test_widget_playwright.py #   Widget test case documentation
│
nginx/landingpage/js/
└── malcolm-ai-widget.js          # Analyst chat widget (906 lines)
```

> **RAG grounding embedder:** `rag.py` requires the `nomic-embed-text` (768-d) Ollama embedder — `ollama pull nomic-embed-text` — pulled/baked at air-gapped field sites.

## Key Components

### 1. Tool Manifest — Single Source of Truth

`config/tools/manifest.yml` defines the 7 UI-level tools the LLM selects from:

| UI Tool | Maps To | Purpose |
|---------|---------|---------|
| `arkime:open` | `arkime:list_sessions` | Open Arkime sessions with ECS filters |
| `opensearch_dashboards:open` | `opensearch:search` | Navigate to a dashboard by topic |
| `opensearch_dashboards:filter` | `opensearch:search` | Apply filters/time to current dashboard |
| `netbox:search` | `netbox:lookup_device` | Look up device/IP in NetBox |
| `arkime:export` | `arkime:export_pcap` | Build PCAP export URL |
| `strelka:open` | `opensearch:search` | Open file scanning results |
| `unknown` | — | Off-topic/adversarial rejection |

Each entry has a `translator` function that converts ECS-style params to service-native params. Adding a tool = add YAML + translator function. SafetyGate, routes, and prompts all derive from this file.

### 2. Safety + Tool Routing (LangGraph nodes)

`agent/safety.py` — the routing & safety logic is now two graph nodes (`safety_gate` and `tool_selector`) inside the compiled `StateGraph`.

**Current modes:**
- **Single mode** (default): One LLM call returns safety check + tool + params via `with_structured_output(ToolSelection)`. The system prompt is built via `render_tool_prompt(dashboard_catalog, command_catalog, prompt_catalog, ui_context, surface_tools, all_tools)` (M3-I2-01 restoration) — it advertises the **routing-shortcut catalogue** (e.g., `arkime:open`) rather than the raw MCP registry tool names (e.g., `arkime:list_sessions`). Re-routing to `tool_selector` re-applies the manifest allowlist.
- **Two-step mode**: Fast model picks the tool (from 7 choices), default model fills params with per-tool schema. NOTE: the step-2 description lookup against `build_all_tools()` is currently incompatible with the routing-shortcut names emitted by step-1; this is a known issue tracked as a Patch-15/16 candidate.

**Defensive-routing fallback chain (R-override mitigation, ADR-007):**

Each `ModelDef` may declare a `fallback_chain: [<model-id>, ...]` field on its model-card YAML (`config/models/*.yml`). When the primary model's `with_structured_output(ToolSelection)` call fails (empty `tool_calls`, malformed JSON, exception thrown, or LangChain Issue #36349 empty `structured_response`), the agent's safety branch walks the chain in order, capping at 5 total attempts, and appends each attempt to `state.routing_attempts`. The shipped default chain is `phi4-q4_K_M → llama-3_2-3b-q3_K_M` (both local). If the chain exhausts, the graph emits a `core:fallback_exhausted` final answer carrying the failure trail.

**Model selection:**
1. `ai.yml` `default_model` → primary model for `tool_selector` (single mode) or param filling (two-step)
2. Model card YAML → declares `langchain_provider:` (one of `langchain_ollama` / `langchain_anthropic` / `langchain_openai`) for the LangChain provider import, plus `fallback_chain:` for the R-override chain (opt-in: cards without an explicit chain default to primary-only).
3. LangChain provider (`langchain-ollama`, `langchain-anthropic`, `langchain-openai`) → the LLM call.
4. `any-llm` → secondary path, retained as a library for airgap fallback (no gateway container).

**Prompt context** — the LLM receives a context-aware system prompt built from:
- Current surface (arkime, opensearch_dashboards, netbox) — threaded from `state.messages[0].additional_kwargs.current_context.surface`
- Dashboard profile (data source, primary fields, pivot affordances)
- Pre-extracted artifacts (IPs, ports, domains, hashes, protocols, time ranges)
- Slash command verb hints
- Per-adapter few-shot examples
- The routing-shortcut catalogue (one entry per UI-level tool, lazily cached at module scope)

### 3. Analyst Widget

`malcolm-ai-widget.js` — Injected into every Malcolm page via nginx `sub_filter`:

- **Floating draggable button** with spinning Malcolm wheel on hover
- **Resizable chat panel** with drag-to-resize handle
- **Chat history** persisted in localStorage (survives tab close)
- **Slash command autocomplete** — type `/` to see available commands
- **Abort/cancel** — Stop button during LLM inference
- **Export/clear** chat history
- **Collapse** mode (minimize to just header + input)
- **Auto-navigation** — LLM response builds a URL, widget navigates to it
- **SPA persistence** — MutationObserver re-attaches widget after React/Angular DOM replacement
- **Context scraping** — reads dashboard UUID, time range, filters, Arkime expression from URL

### 4. Slash Commands

5 commands defined in `config/commands/*.yml`:

| Command   | Purpose |
|-----------|---------|
| `/open`   | Open a dashboard or Arkime view |
| `/search` | Search across any surface |
| `/filter` | Apply filters or change time range on current view |
| `/export` | Export PCAP or search results |
| `/pivot`  | Translate filters to a different surface |

Commands are **verb hints for the LLM**, not fast-paths or authoritative directives. The LLM makes all routing decisions. Commands carry no execution logic, no model overrides, and no tool bindings — they only provide per-surface descriptions that help the LLM understand what actions are possible on the current surface. A user typing `/filter 10 years` is giving the LLM a nudge, not invoking a deterministic code path.

### 5. Workflows

5 investigation workflows in `config/workflows/*.yml`:

| Workflow | Steps | Purpose |
|----------|-------|---------|
| `investigate_alert` | 3 | Suricata alert → community_id → Arkime sessions |
| `investigate_connection` | 2 | IP → all sessions + protocol breakdown |
| `investigate_weird` | 4 | Zeek weird → conn logs → Arkime → PCAP |
| `alert_triage` | 3 | High-severity alerts → session details → NetBox |
| `file_investigation` | 3 | File scan → session lookup → PCAP |

Each workflow defines steps with constrained tool sets, prompt templates with `{param}` substitution, and `{prev.field}` data threading between steps.

### 6. Deterministic Enrichment

Python handles all facts the LLM shouldn't guess:

- **Artifact extraction** (`enrichment.py`): IPs, ports, domains, Suricata SIDs, community IDs, file hashes, protocols (50+), time ranges — all via regex
- **Field mappings** (`field_mappings.py`): 70 ECS ↔ Arkime field translations, Arkime expression builder (handles list values as OR groups), Lucene query builder, URL builders
- **Context merging** (`context.py`): `merge_filters()` accumulates same-key values into lists; `inherit_time_range()` uses LLM time if provided, else inherits from UI

### 7. YAML Plug-and-Play

Everything is auto-discovered via glob. Drop a file, it works:

| What | Directory | Discovery |
|------|-----------|-----------|
| Model cards | `config/models/*.yml` | ModelCatalog globs `*.yml` |
| Dashboards | `config/dashboards/*.yml` | DashboardCatalog globs `*.yml` |
| Commands | `config/commands/*.yml` | CommandCatalog globs `*.yml` |
| Workflows | `config/workflows/*.yml` | WorkflowRegistry globs `*.yml` |
| Prompt hints | `config/prompts/<adapter>/<action>.yml` | PromptCatalog walks directories |
| Tool manifest | `config/tools/manifest.yml` | ToolManifest loads single file |

### 8. External Service MCPs

Malcolm does **not** ship MCP servers for services it doesn't own. Official external MCPs exist:

| Service | MCP Server | Maintained By |
|---------|-----------|---------------|
| OpenSearch | [opensearch-mcp-server-py](https://github.com/opensearch-project/opensearch-mcp-server-py) | AWS/OpenSearch Project |
| NetBox | [netbox-mcp-server](https://github.com/netboxlabs/netbox-mcp-server) | NetBox Labs |
| Arkime | [arkime-mcp-server](https://glama.ai/mcp/servers/swannman/arkime-mcp-server) | Community |

### 9. Model Benchmarks

162 runs across 27 models using a 14-query benchmark suite (`python -m ai.tests.benchmark_models`), including a size spectrum (0.5B–30B) and a quantization ladder (q3/q4/q6/q8/fp16).

**Default model: `phi4-q4_K_M`** (set via `AI_DEFAULT_MODEL` in `docker-compose.override.yml`) — 13.00/14 mean routing accuracy (92.9%) with **zero run-to-run variance across 6 runs**, at ~1118 ms. It ties `phi4-fp16` on accuracy at ~1.8× the speed, and beats the outgoing default `ollama-llama-3_1-8b` (~9.0/14, 64.3%) by a wide margin. See `docs/ai-integration/benchmarks/` for the full report and the OpenSearch dashboard.

**Fallback chain:** `phi4-q4_K_M → llama-3_2-3b-q3_K_M` — a *local* fallback (deliberately decorrelated: a different tokenizer/template/training run from phi4, and the fastest strong non-phi card at ~469 ms). The earlier `anthropic-claude-haiku` cloud fallback was never reachable in-container (`ANTHROPIC_API_KEY` unset), so the shipped chain is now all-local.

Full leaderboard in `tests/benchmark_results/results.jsonl`; live in OpenSearch under `malcolm_ai_benchmarks-routing-*`.

## Configuration

### Engine Config (`config/ai.yml`)

```yaml
default_model: ${AI_DEFAULT_MODEL:-llama-3_2-3b}   # in-file fallback; the dev stack
                                                   # sets AI_DEFAULT_MODEL=phi4-q4_K_M
                                                   # via docker-compose.override.yml
safety:
  mode: ${AI_SAFETY_MODE:-single}      # single, two_step, disabled
  router_model: ${AI_ROUTER_MODEL:-}   # fast model for two_step mode
audit:
  enabled: ${AI_AUDIT_ENABLED:-false}
  index: malcolm_ai_audit
```

### Model Card Schema — new fields

Each `config/models/*.yml` card now declares two LangGraph-substrate fields:

```yaml
name: phi4-q4_K_M                      # the current shipped default card
provider: ollama
langchain_provider: langchain_ollama   # NEW (M1-I1-03, Patch 8): which langchain-* package
                                       # supplies the BaseChatModel. Allowed values:
                                       # langchain_ollama, langchain_anthropic, langchain_openai.
connection:
  url: ${OLLAMA_URL:-http://ollama:11434}
model: phi4:14b-q4_K_M
structured_output: json

fallback_chain:                        # NEW (M2-I2-04, Patch 8): opt-in R-override
  - llama-3_2-3b-q3_K_M                # local, decorrelated discriminator for defensive routing.
```

The loader (`config/models/catalog.py`) rejects any `langchain_provider:` value not in `ALLOWED_LANGCHAIN_PROVIDERS`. Cards without a `fallback_chain:` field default to primary-only (no fallback).

### Centralized Connections (`connections.py`)

All service URLs, auth, and SSL config in one place. Used by audit, RAG, agent tools, MCP servers, the `OpenSearchSaver`, the tracing OpenSearch `_bulk` exporter, and routes.

Module-level constants honored from env vars (M2-I1-01 + the bootstrap module):

| Module constant            | Env var                                  | Default                       |
| -------------------------- | ---------------------------------------- | ----------------------------- |
| `OPENSEARCH_URL`           | `OPENSEARCH_URL`                         | `https://opensearch:9200`     |
| `OPENSEARCH_VERIFY_SSL`    | `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION`| `false` (verify=False)        |
| `OPENSEARCH_AUTH`          | `OPENSEARCH_USER` / `OPENSEARCH_PASSWORD`| `admin/admin`                 |
| `ARKIME_VERIFY_SSL`        | `ARKIME_SSL_CERTIFICATE_VERIFICATION`    | `false`                       |
| `ARKIME_HEADERS`           | `ARKIME_FORWARDED_USER`                  | *(unset — see below)*         |
| `MALCOLM_API_VERIFY_SSL`   | `MALCOLM_API_VERIFY_SSL`                 | `false`                       |

All `agent/tools.py` direct-HTTP @tool bodies pass `verify=OPENSEARCH_VERIFY_SSL` (and the per-service equivalents) through to `requests`. Operators wanting strict TLS on the OpenSearch traffic from the AI subsystem set `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION=true` on the api container.

#### ⚠️ Arkime auth is an identity HEADER, not Basic Auth — and it is a trust boundary

Arkime does **not** use HTTP Basic Auth. `arkime/etc/config.ini` sets `userNameHeader=x-forwarded-user`, so the viewer trusts an identity **header**, and Malcolm's nginx populates it from the Basic-Auth user on browser requests. The AI agent talks to `https://arkime:8005` **directly**, bypassing nginx, so it must send the header itself — hence `ARKIME_FORWARDED_USER`. **Without it, every Arkime tool call returns HTTP 401.** (`ARKIME_USER`/`ARKIME_PASSWORD` still appear in `connections.py` but are inert: they are not Malcolm variables, `scripts/configure` never set them, and Basic Auth would not satisfy Arkime anyway.)

**Arkime trusts this header unconditionally.** The value **asserts** an identity; it does not prove one. Two consequences operators should plan around:

- The AI service identity can act as **any** Arkime user, including one more privileged than the human who asked.
- Arkime's own audit log attributes every agent-initiated action to that one static identity, so Arkime-side forensics cannot distinguish which human caused what.

This is the same trusted-network assumption nginx already relies on, so it is not a new class of risk for Malcolm — but it only became **reachable** on 2026-07-20, when M4 made tool dispatch work for the first time.

**Recommended:** set `ARKIME_FORWARDED_USER` to a **dedicated, least-privileged Arkime service account**, not a human analyst's account. The dev-stack default (`docker-compose.override.yml`) is `rcooley`, which is convenient for development and wrong for anything else.

**Not yet implemented:** propagating the *requesting* user's identity per request, so Arkime's audit reflects who actually asked. Tracked as [OQ-007](prop-langgraph-0513-langgraph-migration/open-questions/OQ-007-arkime-identity-header-trust-boundary.md) — it needs the user threaded from the Flask layer through the compiled graph down to the tool layer, which does not exist today.

### OpenSearch index conventions

The LangGraph substrate creates and maintains three OpenSearch index families. All three are bootstrapped idempotently at api-container start when `AI_CHECKPOINT_BOOTSTRAP_ON_START=true` by `agent/checkpoint/bootstrap.py`.

| Index pattern                  | Purpose                                                 | Template registered by                  | Env-var override                    |
| ------------------------------ | ------------------------------------------------------- | --------------------------------------- | ----------------------------------- |
| `malcolm_ai_checkpoints-*`     | LangGraph state checkpoints (per `thread_id`)           | `bootstrap.py:_put_template`            | `AI_CHECKPOINT_INDEX_PREFIX`        |
| `malcolm_ai_audit-*`           | `AuditEntry` writes from `audit_wrap` middleware        | `audit.py` (legacy, pre-existing)       | `AI_AUDIT_INDEX` (via `ai.yml`)     |
| `malcolm_ai_traces-*`          | OTel trace spans (Data-Prepper shape) from LangGraph    | `bootstrap.py:_put_traces_template`     | `AI_TRACES_INDEX_PREFIX`            |

The single concrete indices `malcolm_ai_checkpoints-000001` and `malcolm_ai_traces-000001` are created at bootstrap time; ISM/rollover is a forward-compatible post-M2 follow-on (no saver API change required). `bootstrap.py:main()` registers each template *before* creating its index, so a fresh stack maps both correctly — including the checkpoints index's `refresh_interval: 200ms`, which keeps `refresh="wait_for"` checkpoint writes from each blocking ~1s on the default refresh (a ~5s/request tax on the pre-2026-07-14 default of 1s).

Note: the proposal-original index name was `malcolm_ai_threads-*`; the landed implementation uses `malcolm_ai_checkpoints-*` (matches the LangGraph `BaseCheckpointSaver` terminology). The bootstrap module is authoritative.

### Tracing / telemetry (self-contained in Malcolm's OpenSearch)

**AI telemetry terminates in Malcolm's own OpenSearch. There is no external
dependency** — no Langfuse, no OTel collector, no Data Prepper, nothing extra to
deploy. This is the setup landed 2026-07-14 (see the milestone-index decision
history); earlier revisions of this doc described Langfuse as a co-equal path,
which was misleading — it was always a secondary mirror.

**Export path.** `agent/tracing/` wires a `LangGraphSpanCallbackHandler` onto
every compiled graph via `graph.with_config({"callbacks": [handler]})`. The
exporter is an OpenSearch `_bulk` writer (a `BatchSpanProcessor`, so it never
blocks a request) that writes LangGraph spans to `malcolm_ai_traces-000001` in
the Data Prepper otel-trace schema — `traceId` / `spanId` / `parentSpanId` /
`durationInNanos` / `serviceName` / `traceGroup` / `traceGroupFields` / …
Roughly 13 spans per `/ask`, grouped under `traceGroup: LangGraph`, one span per
graph node (`_router`, `_safety_gate`, `_tool_selector`, …). Tracing is a no-op
(`NoOpTracerProvider`) when `MALCOLM_AI_TRACING_DISABLED` is set.

**Viewing.** OpenSearch Dashboards → Observability → **Trace Analytics**. The UI
reads our index instead of its built-in `otel-v1-apm-span-*` default because
`dashboards/scripts/shared-object-creation.sh` sets two advanced settings on
every startup:

```
observability:traceAnalyticsCustomModeDefault = true
observability:traceAnalyticsSpanIndices       = malcolm_ai_traces-*
```

Those are saved objects, so this re-applies them after a `docker compose down -v`.
The **Service Map** tab stays empty — it needs an `otel-v1-apm-service-map`
index that only Data Prepper produces; the Traces and Spans views work.

**Mapping trap (operational).** `bootstrap.py:_ensure_traces_index` is
idempotent and index templates only apply at index *creation*, so if the
concrete index is ever created before its template registers, the fields fall
back to dynamic `text` mapping and spans can no longer be grouped into traces
(Trace Analytics shows nothing). If the UI is empty, check
`malcolm_ai_traces-000001`'s `traceId` mapping is `keyword`, not `text`; the
remedy is a reindex through a freshly-templated index, **not** a delete. Full
procedure in `docs/ai-integration/DEV_STACK.md`.

**Langfuse (dormant, opt-in).** The Langfuse OTLP-HTTP exporter code remains in
`tracing.py`, env-gated on all three of `LANGFUSE_HOST` / `LANGFUSE_PUBLIC_KEY`
/ `LANGFUSE_SECRET_KEY`. With any unset it is a silent no-op, so re-enabling
Langfuse later is config-only — no code change.

**Elasticsearch mode is unsupported** for the AI datastore path (tracing,
checkpoints, and audit all assume `opensearchpy`). See the Elasticsearch gap in
`docs/ai-integration/DEV_STACK.md`.

### Docker Dev Setup (`docker-compose.override.yml`)

- API container bind-mounts `api/project/` for hot-reload
- Nginx bind-mounts widget JS and wheel SVG
- `AI_ENABLED=true`, `OLLAMA_URL=http://172.19.0.1:11434`
- `AI_CHECKPOINT_BOOTSTRAP_ON_START=true` (idempotent template + index registration)
- `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION` controls TLS verification for AI traffic to OpenSearch

## API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/mapi/ai/v1/status` | Is AI enabled? Widget checks before rendering |
| POST | `/mapi/ai/v1/ask` | Natural language query → tool selection + navigation. May return `status: "pending_confirmation"` when the route hits a destructive-tool interrupt; the client must follow up via `/confirm`. |
| POST | `/mapi/ai/v1/workflow` | Run multi-step investigation workflow. Same pause/resume semantics as `/ask`. |
| GET | `/mapi/ai/v1/commands` | List available slash commands |
| POST | `/mapi/ai/v1/execute` | Execute a tool directly (rate-limited; `AI_EXECUTE_ENABLED=true` to enable). Pre-stashes a `pending_confirmation` for destructive tools and returns `paused_at` for the operator UI to drive `/confirm`. |
| POST | `/mapi/ai/v1/confirm` | **NEW (M2-I2-03 + M3-I1-04)** — resume a HITL-paused destructive-tool invocation. |

### `/confirm` HITL flow

Destructive tools (e.g., `arkime:export_pcap` writes) are gated by LangGraph's `interrupt_before=["tool_executor"]`. The flow is:

1. Operator calls `/ask` (or `/workflow`, or `/execute`). The graph routes to a destructive tool and pauses at the interrupt; the response carries `status: "pending_confirmation"`, `thread_id: "..."`, and `paused_at: "destructive_confirmation_required"`.
2. Operator UI surfaces the pending tool name + params, lets the user approve / deny / modify, and calls:
   ```json
   POST /mapi/ai/v1/confirm
   {
     "thread_id": "<paused-graph thread id>",
     "approve": true | false,
     "modifications": {"<param>": "<new value>", ...}   // optional
   }
   ```
3. `/confirm` loads the paused checkpoint via the shared `_get_confirm_graph()` singleton (bound to `OpenSearchSaver(index_prefix="malcolm_ai_checkpoints")`), amends `pending_confirmation.params` with the modifications dict, emits an `AuditEntry` (the canonical record of the operator decision — denied actions remain traceable), and resumes with `graph.invoke(Command(resume=approve, update={"audit_trail": [...], "pending_confirmation": None}), config={"configurable": {"thread_id": ...}})`. Clearing `pending_confirmation` on resume (Patch 13) is what makes the documented HTTP 409 `{"error": "already_resolved"}` race path reachable.
4. A second `/confirm` against the same `thread_id` after the first has resumed returns **HTTP 409** with the `already_resolved` envelope so the UI can render "already resolved" rather than failing opaquely.

The same `_get_confirm_graph()` singleton backs `/ask`, `/workflow`, `/execute`, and `/confirm` — the cross-process HITL flow works because all routes share the same `OpenSearchSaver` binding.

### MCP transport + ports

The MCP servers (`api/project/ai/mcp/README.md`) ship two transports:

| Transport          | Use                                                                            | Default ports                       | Env-var override                                  |
| ------------------ | ------------------------------------------------------------------------------ | ----------------------------------- | ------------------------------------------------- |
| streamable-HTTP    | In-compose: same-stack LangGraph (`MultiServerMCPClient`) consumes as HTTP     | `malcolm:8085`, `malcolm-api:8088`  | `AI_MCP_MALCOLM_PORT`, `AI_MCP_MALCOLM_API_PORT`  |
| stdio              | External clients: Claude Desktop, Cursor, custom SOC tooling                   | n/a (point-to-point)                | n/a                                               |

`python -m project.ai.mcp.run_servers` launches both servers as threaded uvicorn apps (HTTP). For stdio, pass `--transport stdio --server <name>`. See `api/project/ai/mcp/README.md` for the full env-var reference and a Claude Desktop config example.

## Design Principles

1. **Air-gapped first** — Everything works offline with local Ollama models; the shipped default and its `fallback_chain:` are both local (`phi4-q4_K_M → llama-3_2-3b-q3_K_M`). A cloud model (e.g. `anthropic-claude-haiku`) is an opt-in via the `fallback_chain:` field where an API key is available.
2. **Malcolm is a tool, not a command center** — MCP for external agents, widget for convenience.
3. **Python handles facts, LLM handles language** — Deterministic enrichment before LLM, deterministic execution after.
4. **YAML plug-and-play** — Drop a file, system discovers it. No code changes.
5. **Single source of truth** — Tool manifest owns tool definitions, connections.py owns service config.
6. **Two-tier tool names** — Small routing-shortcut vocabulary (7 UI-level tools) for small-model accuracy, service-level tools (34) for execution. The 34 = 19 direct-HTTP `@tool`s in `agent/tools.py` + `core:next_page` (`agent/middleware/pagination.py`) + 14 MCP tools (9 from `mcp/malcolm_server.py`, 5 from `mcp/malcolm_api_server.py`). The MCP count degrades to 0 with a warning if the MCP servers are unreachable — see `build_all_tools()` in `agent/tools_registry.py`.
7. **LangChain + LangGraph is the substrate (post-migration)** — First-party LangChain providers (`langchain-ollama`, `langchain-anthropic`, `langchain-openai`) drive the LLM calls; `any-llm` is retained as a library for airgap fallback only (no gateway container). MCP tools are surfaced through `langchain-mcp-adapters` over streamable-HTTP. State, checkpointing, HITL, audit, and tracing are properties of the graph substrate, not bespoke code.

## What's NOT Here

- ~~**No LangChain/LangGraph** — Hand-rolled agent loop, simpler and controllable~~ *(historical — the rejection recorded in March 2026 at `docs/ai-integration/malcolm-ai-integration.md:510` was superseded by `prop-langgraph-0513` (proposal 2026-05-13) and ADR-007. The migration landed across M1 + M2 + M3 (2026-06-05 → 2026-06-10); the hand-rolled loop, `SafetyGate`, `ToolRegistry` shim, and legacy `AgentState` were deleted at M3-I1-06. The post-migration substrate is described above.)*
- **No session memory in the widget** — Stateless from the widget's perspective; long-running investigations are checkpointed by `OpenSearchSaver` per `thread_id` and replayable via that key.
- **No custom service MCPs** — Use official external MCPs for Arkime/OpenSearch/NetBox.
- **No Shadow DOM** (yet) — Widget injects CSS directly for Playwright testing. Shadow DOM planned for production CSS isolation.

## Known Issues / Next Steps

- Widget non-Shadow-DOM may conflict with host page CSS in some edge cases.
- AI subsystem will eventually move to its own Docker container.
- Strelka MCP server doesn't exist yet (`strelka:open` routes through OpenSearch).
- Workflow YAML format is beta — may evolve toward more structured `tool: / args:` steps.
- Three-step safety/routing/params split is designed but deferred — single mode at the current 13/14 accuracy on `phi4-q4_K_M` is sufficient for now.
- **Arkime identity is asserted, not proven** — the agent sends `X-Forwarded-User` and Arkime trusts it unconditionally, so agent actions are attributed to one static identity rather than to the analyst who asked. Use a least-privileged service account; the per-request identity propagation that would fix attribution is unbuilt. See the Arkime trust-boundary note under *Centralized Connections* and [OQ-007](prop-langgraph-0513-langgraph-migration/open-questions/OQ-007-arkime-identity-header-trust-boundary.md).
- `field_mappings.py` duplicates knowledge from Malcolm's `docs/queries-cheat-sheet.md` — could be generated from it or from Arkime's `/api/fields` endpoint at runtime in the future.
