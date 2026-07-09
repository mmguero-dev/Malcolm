# Malcolm AI / LangGraph POC — Demo Recording Script

**Target length:** 15–20 minutes (full tour).
**Branch:** `langchain-poc` @ `42cf4fcc` on rlyeh.
**Audience:** mixed — opens with capability showcase, transitions to architecture/internals/observability halfway through.
**Stack assumption:** full Malcolm dev compose up (all 28 containers) + asgard cluster reachable for Langfuse. `https://localhost/` works in-browser (docker userland-proxy fix applied).

---

## Pre-recording checklist (do once, before hitting record)

1. Confirm stack healthy
   ```bash
   docker ps --format '{{.Names}}\t{{.Status}}' | grep -E '31smart_malcolm-' | wc -l   # expect 28
   curl -sk -o /dev/null -w "status=%{http_code}\n" https://localhost/mapi/ai/v1/status   # expect 200
   ```
2. Confirm socat ollama relay alive (Patch 19 dependency)
   ```bash
   pgrep -af 'socat.*11434' || socat TCP-LISTEN:11434,bind=172.17.0.1,reuseaddr,fork TCP:127.0.0.1:11434 &
   ```
3. Pre-warm Ollama (avoid first-token cold start on camera)
   ```bash
   curl -s http://127.0.0.1:11434/api/generate -d '{"model":"llama3.1:8b","prompt":"hi","stream":false}' >/dev/null
   ```
4. Open these tabs in this order so they're ready to flip through:
   - **T1**: `https://localhost/` (Malcolm landing page, widget visible)
   - **T2**: `https://localhost/dashboards/` (OpenSearch Dashboards — for /open demo)
   - **T3**: `https://localhost/arkime/` (Arkime — for navigate-after-/ask demo)
   - **T4**: `https://langfuse.dev.asgard.lan/` (project: malcolm-ai)
   - **T5**: `https://localhost/dashboards/app/discover` filtered on `malcolm_ai_traces-*` (or use OS DevTools)
5. Open three terminal panes:
   - **P1**: `cd ~/_workspace/50.projects/31.SMART_malcolm` for curl + pytest
   - **P2**: `docker logs -f 31smart_malcolm-api-1 2>&1 | grep -E 'agent|safety|tool|workflow|confirm' --line-buffered` (live AI log tail)
   - **P3**: spare for Claude Desktop / `mcp` stdio demo
6. In editor (VS Code/nvim): pre-open `docs/ai-integration/AI_BRANCH_OVERVIEW.md`, `api/project/ai/agent/graph.py`, `api/project/ai/config/tools/manifest.yml`, `api/project/ai/config/workflows/investigate_alert.yml`, `api/project/ai/config/models/ollama-llama-3_1-8b.yml`.
7. Clear shell history (optional): `clear` in every pane right before record.

---

## Act 0 — Cold open (30 s)

**On screen:** Malcolm landing page at `https://localhost/`. AI widget visible (floating button bottom-right).

**Say:** "This is Malcolm — an open-source network-defense and PCAP-analysis platform. Over the last month I migrated the experimental AI assistant from a hand-rolled agent loop onto LangGraph, with first-party LangChain providers, MCP for external clients, defensive-routing fallbacks, human-in-the-loop confirmation for destructive tools, and full OpenTelemetry tracing. Today I'll walk through everything that capability set now does."

**Cue card / on-screen text overlay:** "Malcolm AI · LangGraph POC · `langchain-poc` branch"

---

## Act 1 — Architecture & motivation (2 min)

**Goal:** establish what was replaced and why, before showing it run.

**On screen:** `docs/ai-integration/AI_BRANCH_OVERVIEW.md` open in editor, scrolled to the ASCII architecture diagram (≈ line 30).

**Say:**
- "Originally Malcolm AI ran a hand-rolled ReAct loop in `agent/loop.py` calling `any-llm` for provider portability. That was rejected from LangGraph in March because small Ollama models couldn't drive it reliably."
- "Two months later the ecosystem moved: Ollama got native tool-calling, `langchain-mcp-adapters` 0.2 stabilized, `with_structured_output()` reached parity, and ADR-007 documents the deliberate override of that earlier rejection."
- *(scroll to ADR-007: `docs/adr/007-langgraph-orchestrator.md`)* "The decision was gated on a 14-query benchmark acceptance test — I'll show that result later."
- *(scroll back to the diagram)* "The runtime is now a compiled LangGraph `StateGraph` — `workflow_step_planner` → `safety_gate` → `tool_selector` → optional `interrupt_before` HITL pause → `tool_executor`. State is checkpointed in OpenSearch keyed by `thread_id`. Every tool flows through an `audit_wrap` middleware that emits an `AuditEntry` to `malcolm_ai_audit-*`."
- "Two surfaces consume the graph: the Flask routes that back the analyst widget — `/ask`, `/workflow`, `/execute`, `/confirm` — and two MCP servers that external agents like Claude Desktop or Cursor talk to over stdio or HTTP."

**B-roll cue:** quick pan over the directory tree shown in `AI_BRANCH_OVERVIEW.md` "Directory Layout" section.

---

## Act 2 — The analyst widget (4 min)

**Setting:** browser tab T1, `https://localhost/`.

### 2.1 Widget tour (45 s)

- Click the floating Malcolm-wheel button. Widget expands.
- **Show:** drag-resize handle, collapse/expand, chat history persistence (refresh page → history survives because it's in localStorage), abort button, export/clear menu.
- **Say:** "906 lines of vanilla JS, injected by an nginx `sub_filter` into every Malcolm page. No Shadow DOM yet — it scrapes the host page's URL for dashboard UUID, time range, Arkime expression, and active filters, so every request to the backend ships current UI context."

### 2.2 Natural language `/ask` → auto-navigate (60 s)

- Type: `open arkime`
- **Show:** widget streams response; backend returns intent `arkime:open` and an `auto_navigate` URL; widget navigates the browser to `/arkime/sessions?expression=%2A&date=-1`.
- **Say:** "The LLM didn't generate that URL — it picked the routing-shortcut `arkime:open` and emitted ECS-style params. Python deterministic code in `field_mappings.py` translated those ECS params into Arkime's native query language and built the URL. LLM picks the action, Python builds the artifact."
- Switch to terminal P2 — point at the just-emitted line: "you can see `safety_gate` and `tool_selector` firing in the API logs."

### 2.3 Slash commands (45 s)

- Back to widget. Type `/` — show autocomplete listing all 5 commands.
- Run: `/open dns`  → navigates to the DNS dashboard.
- Run: `/filter last 7 days` → applies time range to current dashboard.
- **Say:** "Five slash commands defined as YAML in `config/commands/`. They are *verb hints to the LLM*, not deterministic code paths — the LLM still owns routing. A user typing `/filter 10 years` is a nudge, not an override."

### 2.4 Context-aware routing (45 s)

- Navigate to a Suricata dashboard. Open widget. Type: `what's going on`
- **Show:** the LLM uses the current dashboard surface (passed in `additional_kwargs.current_context.surface`) to interpret the vague query.
- **Say:** "Same query on a different surface routes differently. That's the dashboard catalog's `pivot_affordances` plus the per-adapter few-shot examples in `config/prompts/` doing their job."

### 2.5 HITL `/confirm` for destructive tools (75 s) — **headline feature**

- Switch to terminal P1. Run:
  ```bash
  curl -sk -X POST https://localhost/mapi/ai/v1/ask \
    -H 'Content-Type: application/json' \
    -d '{"query":"export pcap for community id 1:abc=="}' | jq
  ```
- **Show:** response carries `status: "pending_confirmation"`, `thread_id: "..."`, `paused_at: "destructive_confirmation_required"`, plus the tool name and proposed params.
- **Say:** "LangGraph's `interrupt_before=['tool_executor']` paused the graph. The state is checkpointed in OpenSearch. Any operator on any process can resume it because all four routes share the same `_get_confirm_graph()` singleton bound to the same `OpenSearchSaver`."
- Run:
  ```bash
  curl -sk -X POST https://localhost/mapi/ai/v1/confirm \
    -H 'Content-Type: application/json' \
    -d '{"thread_id":"<paste>","approve":true,"modifications":{"date":"-2"}}' | jq
  ```
- **Show:** the modifications get merged, the resume returns the final answer, the audit trail records the operator decision.
- Run the same `/confirm` a second time → **HTTP 409 `already_resolved`**.
- **Say:** "The denied path still records the audit entry — destructive decisions remain traceable whether or not they executed. The 409 on second confirm prevents a double-approve race the UI can render gracefully."

---

## Act 3 — Multi-step workflows (2 min)

**Setting:** terminal P1 + browser tab T2 (Dashboards).

- Show the YAML: `api/project/ai/config/workflows/investigate_alert.yml`. Walk through the 4 steps: opensearch alert lookup → extract community IDs → Arkime sessions → PCAP.
- **Say:** "Five investigation workflows ship today — `investigate_alert`, `investigate_connection`, `investigate_weird`, `alert_triage`, `file_investigation`. Each step constrains the LLM's tool choice, threads `{prev.field}` data between steps, and uses `extract:` declarations to surface fields the next step needs."
- Run:
  ```bash
  curl -sk -X POST https://localhost/mapi/ai/v1/workflow \
    -H 'Content-Type: application/json' \
    -d '{"workflow":"alert_triage"}' | jq
  ```
- **Show:** multi-step response with per-step tool calls visible in P2 log tail.
- **Say:** "The workflow executor is just another node in the same `StateGraph`. Same HITL pause semantics if any step routes to a destructive tool. Same `OpenSearchSaver` checkpointing means you can kill the API container mid-workflow and resume on restart."

---

## Act 4 — MCP for external agents (2 min)

**Goal:** show Malcolm as a "useful dumb tool" consumable by *other* AIs.

**Setting:** terminal P3.

### 4.1 The two MCP servers (30 s)

- Show: `api/project/ai/mcp/README.md`. Highlight the transport table — stdio for external clients, streamable-HTTP for in-compose consumption.

### 4.2 stdio transport — point a generic MCP client at it (60 s)

- Run from P3:
  ```bash
  docker exec -it 31smart_malcolm-api-1 \
    python -m project.ai.mcp.run_servers --transport stdio --server malcolm 2>&1 | head -30
  ```
- **Show:** server announces its tool list on stdio.
- Optionally: paste a working Claude Desktop config snippet from the README to show how a real client wires it up.

### 4.3 HTTP transport — what the same-stack LangGraph consumes (30 s)

- Run:
  ```bash
  curl -s http://localhost:8085/  # if exposed, or curl from inside api container
  ```
- **Say:** "The in-compose graph uses `MultiServerMCPClient` over HTTP to pull the same tools. One tool definition, two transports, three consumers — the widget, external agents, and the agent's own selector."

---

## Act 5 — Defensive routing & model fallback chain (1.5 min)

**Setting:** editor.

- Show `api/project/ai/config/models/ollama-llama-3_1-8b.yml`. Highlight the `langchain_provider: langchain_ollama` and `fallback_chain: [anthropic-claude-haiku]` fields.
- **Say:** "Every model card declares which `langchain-*` package supplies its `BaseChatModel`, and optionally a fallback chain. When the primary model's `with_structured_output(ToolSelection)` call fails — empty `tool_calls`, malformed JSON, or LangChain issue 36349's empty `structured_response` — the safety branch walks the chain, capping at 5 attempts, appending each failure to `state.routing_attempts`."
- **(Optional live demo)** Force a fallback by setting `OLLAMA_MODEL=nonexistent` temporarily, run `/ask`, show the chain walking to Haiku.
- **Say:** "This is the ADR-007 'defensive routing' mitigation for the small-model reliability concern that originally got LangGraph rejected. Air-gapped first — local Ollama is the default — but the chain is opt-in per model card."

---

## Act 6 — Observability: tracing + audit (2 min)

**Setting:** browser tab T4 (Langfuse) and tab T5 (OpenSearch traces).

### 6.1 Langfuse trace from a live run (60 s)

- Back to T1 widget. Type a fresh query: `find suricata alerts in the last hour`. Note the response thread_id.
- Switch to T4 (`https://langfuse.dev.asgard.lan/`). Open the malcolm-ai project, filter recent traces, click the matching trace.
- **Show:** the LangGraph node hierarchy — `workflow_step_planner` → `safety_gate` → `tool_selector` → `tool_executor`, with timings, model id, prompt + completion, tool call args + result.
- **Say:** "Wired by `agent/tracing/`. Self-signed asgard cert is pinned via `OTEL_EXPORTER_OTLP_TRACES_CERTIFICATE`. Patch 19 added an `extra_hosts` entry so the api container resolves `langfuse.dev.asgard.lan` to the asgard ingress."

### 6.2 OpenSearch traces (primary exporter) (45 s)

- Switch to T5. Run a search against `malcolm_ai_traces-*`.
- **Show:** Data-Prepper-shape OTel spans for the same run.
- **Say:** "Langfuse is the secondary, opt-in path. The primary exporter is an OpenSearch `_bulk` writer to `malcolm_ai_traces-000001` — same cluster as Malcolm's own data, no extra infra. Bootstrap module idempotently registers the index template at api start when `AI_CHECKPOINT_BOOTSTRAP_ON_START=true`."

### 6.3 Audit trail (15 s)

- Same OS panel, point at `malcolm_ai_audit-*`. Show an entry from the earlier `/confirm` run.
- **Say:** "Every tool invocation — including denied destructive operations — has a row here. Audit is now a structural property of the graph, not something a developer has to remember to call."

---

## Act 7 — YAML plug-and-play (1 min)

**Setting:** editor.

- Show `api/project/ai/config/` tree: `models/`, `dashboards/`, `commands/`, `workflows/`, `prompts/`, `tools/manifest.yml`.
- **Say:** "Twenty-plus model cards, sixty-one dashboard definitions, five commands, five workflows, per-adapter prompt hints — all auto-discovered by glob. Drop a YAML file, no code change. The tool manifest is the single source of truth for the seven UI-level tools the LLM picks from; adding a new tool is one YAML entry plus one translator function in `translators.py`."
- Optionally: `cat api/project/ai/config/tools/manifest.yml` to show the 7×N mapping.

---

## Act 8 — Tests & benchmarks (1.5 min)

**Setting:** terminal P1.

### 8.1 Test suite (45 s)

- Run:
  ```bash
  cd ~/_workspace/50.projects/31.SMART_malcolm
  source .venv/bin/activate
  python -m pytest api/project/ai/tests/ -q --no-header 2>&1 | tail -10
  ```
- **Show:** `310 passed, 7 skipped`.
- **Say:** "Includes `test_hitl_resume.py` for the destructive-tool /confirm round-trip; `test_checkpoint_resume.py` for the OpenSearchSaver round-trip across a process restart; `test_e2e_workflow.py` driving five real workflows through the graph; `test_fallback_routing.py` validating the defensive chain; `test_destructive_interrupt.py` confirming the interrupt_before fires on every destructive tool."

### 8.2 Benchmark — the M3 acceptance gate (45 s)

- Show `api/project/ai/tests/benchmark_models.py` briefly.
- Optionally re-run quickly:
  ```bash
  python -m project.ai.tests.benchmark_models --model ollama-llama-3_1-8b --mode single 2>&1 | tail -5
  ```
- Or just `tail` the existing results:
  ```bash
  tail -2 api/project/ai/tests/benchmark_results/results.jsonl | jq '{model, route_score, param_score, total, avg_ms}'
  ```
- **Show:** `ollama-llama-3_1-8b` → 10/14 route, 10/14 param, 572 ms avg; `anthropic-claude-haiku` → 14/14 route, 11/14 param, 1347 ms avg.
- **Say:** "P7.1 acceptance gate: the primary model meets-or-beats the hand-rolled-loop baseline of 10/14 on routing, the cloud fallback hits the 95%+ floor at 14/14. The fallback chain has been validated end-to-end on a live trace."

---

## Act 9 — Close (45 s)

**On screen:** back to the architecture diagram.

**Say:**
- "Recap of what's now possible that wasn't:"
  - "Cross-process HITL pause/resume on destructive tools, backed by a real checkpointer."
  - "Defensive routing with a configurable fallback chain — air-gapped first, cloud-opt-in via one YAML field."
  - "Audit becomes a structural property of the graph, not a per-call discipline."
  - "First-class MCP — same tool definitions consumed by the widget, the agent itself, and external clients like Claude Desktop."
  - "OpenTelemetry tracing into OpenSearch by default, Langfuse as a secondary path."
  - "Plug-and-play YAML for models, dashboards, commands, workflows, prompts, and the tool manifest."
- "Known gaps tracked for the next iteration:"
  - "Sync `StructuredTool` over async `@tool` (langchain-core ≥1.0) — drives a patch-15/16 candidate to async-all-the-way or add a sync-shim."
  - "Two-step safety mode currently incompatible with the routing-shortcut catalogue — single mode is the validated path."
  - "Strelka surface still routes through OpenSearch — proper Strelka MCP server is upstream."

**Cue card overlay:** branch `langchain-poc` @ `42cf4fcc` · ADR-007 · M3 acceptance gate PASSED 2026-06-10 · 310 tests green.

---

## Appendix A — One-line cheat sheet for live commands

```bash
# /ask
curl -sk -X POST https://localhost/mapi/ai/v1/ask -H 'Content-Type: application/json' -d '{"query":"open arkime"}' | jq

# /workflow
curl -sk -X POST https://localhost/mapi/ai/v1/workflow -H 'Content-Type: application/json' -d '{"workflow":"alert_triage"}' | jq

# /confirm
curl -sk -X POST https://localhost/mapi/ai/v1/confirm -H 'Content-Type: application/json' -d '{"thread_id":"...","approve":true,"modifications":{}}' | jq

# Stdio MCP probe
docker exec -it 31smart_malcolm-api-1 python -m project.ai.mcp.run_servers --transport stdio --server malcolm

# Live AI logs
docker logs -f 31smart_malcolm-api-1 2>&1 | grep -E 'agent|safety|tool|workflow|confirm' --line-buffered

# Benchmark
python -m project.ai.tests.benchmark_models --model ollama-llama-3_1-8b --mode single
```

## Appendix B — Risk / fallback during recording

- **If Langfuse is unreachable** → skip 6.1, lean harder on 6.2 (OpenSearch traces are local).
- **If Ollama cold-starts mid-shot** → keep talking; the warm-up curl in pre-checklist usually prevents this. If it stalls, abort with the widget's stop button and re-run.
- **If `/confirm` race demo fails on first try** → the most common cause is reusing a stale `thread_id`; always copy from the *most recent* `/ask` response.
- **If browser TLS regresses mid-recording** → fall back to `https://172.18.0.25/` (the nginx-proxy bridge IP) per the documented workaround.
