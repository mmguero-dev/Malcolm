# Malcolm AI / LangGraph POC — Manual Demo Script

Self-contained run-book for screen-recording the demo yourself. Mirrors
the acts in `demo.yaml` so the structure stays in sync with the
automated pipeline.

**Target length:** ~15–17 min.
**Recommended recorder:** OBS Studio at 1920×1080, 30fps. Use a single
display source; don't capture the whole desktop unless you mean to.

---

## Pre-recording setup

### 1. Stack health

```bash
cd ~/_workspace/50.projects/31.SMART_malcolm

# All 28 containers up?
docker ps --format '{{.Names}}' | grep -c '31smart_malcolm-'        # expect 28

# Ollama relay alive?
pgrep -af 'socat.*11434' >/dev/null \
  || socat TCP-LISTEN:11434,bind=172.17.0.1,reuseaddr,fork TCP:127.0.0.1:11434 &

# API endpoint reachable through the bridge IP + basic auth?
set -a; source demo/.env; set +a
curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -o /dev/null -w "%{http_code}\n" \
  "$MALCOLM_URL/mapi/ai/v1/status"     # expect 200

# Pre-warm Ollama so the first widget query doesn't stall on cold start
curl -s http://127.0.0.1:11434/api/generate \
  -d '{"model":"llama3.1:8b","prompt":"hi","stream":false}' >/dev/null
```

### 2. Window layout (recommended)

| Pane | Contents | Purpose |
|------|---------|---------|
| **Browser tab T1** | `https://172.18.0.25/` (Malcolm landing) | Acts 0, 2, 6 |
| **Browser tab T2** | `https://langfuse.dev.asgard.lan/project/cmq8hnwyc00138507putktfrh/traces` (logged in) | Act 6 |
| **Browser tab T3** | `https://172.18.0.25/dashboards/` (warm) | Act 2.3 fallback |
| **Terminal P1** | `cd ~/_workspace/50.projects/31.SMART_malcolm`, env sourced | All curl commands |
| **Terminal P2** | `cd ~/_workspace/50.projects/31.SMART_malcolm` | File walkthroughs (acts 1, 5, 7) |
| **Terminal P3** | `cd ~/_workspace/50.projects/31.SMART_malcolm` | Acts 4, 8 |
| **Editor (VS Code / nvim)** | `docs/adr/007-langgraph-orchestrator.md`, `docs/ai-integration/AI_BRANCH_OVERVIEW.md` pre-opened | Act 1 deep-dive (optional) |

Pre-source the env in every terminal pane:

```bash
set -a; source demo/.env; set +a
```

### 3. Browser hygiene

- Log in to Langfuse manually in T2 (SMART AD SSO) **before** you hit record. Browse to the traces view so the page is fully loaded.
- Clear the Malcolm widget's localStorage in T1 if you've been testing:
  ```js
  // In the browser devtools console at https://172.18.0.25/
  localStorage.clear()
  ```
- Open T1 fresh — you should see the Malcolm landing page with the floating wheel button bottom-right.

### 4. Cheat-sheet file (recommended)

Open this script in a 4th tab/window on a second monitor so you can glance at it during recording. Don't read line-by-line; use it as a guard-rail.

### 5. Recording config

- OBS scene: single 1920×1080 display capture.
- Microphone on.
- Hide system notifications (Do Not Disturb).
- Close noisy chat apps.
- One short test recording (~10 sec) to verify audio + video before the real take.

---

## Act 0 — Cold open (~30 s)

**Window:** T1, the Malcolm landing page.

**Action:** Slowly scroll halfway down the landing page, scroll back up. Hover the floating wheel button (FAB) at bottom-right so the spin animation plays. Hold for a beat.

**Say:**

> This is Malcolm — an open-source network-defense and PCAP-analysis platform. Over the last month I migrated the experimental AI assistant from a hand-rolled agent loop onto LangGraph, with first-party LangChain providers, MCP for external clients, defensive-routing fallbacks, human-in-the-loop confirmation for destructive tools, and full OpenTelemetry tracing.

---

## Act 1 — Architecture & motivation (~2 min)

**Window:** Terminal P2 with `bat` for syntax-highlighted file reading.

**Actions and narration:**

1. Show ADR-007 (the override of the March rejection):
   ```bash
   bat --paging=always --style=plain docs/adr/007-langgraph-orchestrator.md
   ```
   Scroll through with PageDown — pause on the **Context and Problem Statement** and the **Decision** sections. ~30 seconds.

2. Show the architecture diagram:
   ```bash
   bat --paging=always --style=plain docs/ai-integration/AI_BRANCH_OVERVIEW.md
   ```
   Scroll to the ASCII architecture diagram (around line 30), hold on it. ~30 seconds.

**Say:**

> The original Malcolm AI ran a hand-rolled ReAct loop in agent/loop.py calling `any-llm`. That was rejected from LangGraph in March because small Ollama models couldn't drive it reliably. ADR-007 documents the deliberate override of that earlier rejection. The runtime is now a compiled LangGraph StateGraph with HITL pause/resume, audit-as-graph-property, and OpenSearchSaver checkpointing.

---

## Act 2 — Analyst widget (~4 min)

### 2.1 Widget tour (~45 s)

**Window:** T1.

**Actions:**

1. Hover the FAB → click to open the widget panel.
2. Demonstrate drag-to-resize: grab the resize handle in the panel header and pull. Release.
3. Click the collapse button (▼ in the header), pause, click again to re-expand.
4. Type any message into the input box — **do not press Enter**. Just to demonstrate the input.

**Say:**

> 906 lines of vanilla JS, injected by an nginx sub_filter into every Malcolm page. The widget scrapes the host page's URL for dashboard UUID, time range, Arkime expression, and active filters, so every request to the backend ships current UI context.

### 2.2 Natural language → auto-navigate (~60 s)

**Window:** T1, panel open.

**Actions:**

1. Clear the input box.
2. Type: `lateral movement detections`
3. Press Enter.
4. Wait — the widget shows a `opensearch_dashboards:open` response card, then auto-navigates to the Lateral Movement Detections dashboard a moment later.
5. Pause on the destination dashboard.

**Say:**

> A SOC analyst types "lateral movement detections". The LLM picks a routing-shortcut from the seven UI-level tools — `opensearch_dashboards:open` — and the dashboard catalog resolves the topic to its UUID. Python builds the final URL. LLM picks the action, Python builds the artifact.

**Recovery if model flakes:** If the widget returns `unknown` instead, click into the input again and try one of these (all empirically reliable on the small model): `show me the SSH dashboard`, `suricata alerts`, `who owns 10.50.1.10`.

### 2.3 Slash commands (~45 s)

**Window:** T1.

**Actions:**

1. Navigate back to `https://172.18.0.25/`.
2. Open the widget. Click the input.
3. Type `/` — the autocomplete dropdown shows the five slash commands. Hold for a beat.
4. Clear and type `/open dns`. Press Enter. Widget auto-navigates to the DNS dashboard.
5. Wait ~3 s for the dashboard to render.
6. **Without navigating away**, click the floating FAB on the dashboard page (the widget is on every Malcolm page).
7. Click into the input. Type `/filter last 7 days`. Press Enter. Widget applies a time filter to the current dashboard.

**Say:**

> Five slash commands defined as YAML in config/commands/. They're verb hints to the LLM, not deterministic code paths — the LLM still owns routing.

### 2.4 HITL `/confirm` flow (~75 s) — **headline**

**Window:** Terminal P1.

**Actions** (paste each curl block, watch the response):

1. Fire the destructive request. The graph routes to `arkime:export_pcap` which is a destructive tool — it pauses at the `interrupt_before` HITL gate.
   ```bash
   curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/ask \
     -H 'Content-Type: application/json' \
     -d '{"query":"export pcap for community id 1:abc=="}' | jq
   ```
   Highlight in the response: `status: "pending_confirmation"`, the `thread_id`, the `paused_at` field, and the proposed tool name + params.

2. Capture the thread_id so we can resume it:
   ```bash
   TID=$(curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/ask \
     -H 'Content-Type: application/json' \
     -d '{"query":"export pcap for community id 1:abc=="}' | jq -r .thread_id)
   echo "paused thread: $TID"
   ```

3. Resume with modifications — the operator gets to tweak params before approval:
   ```bash
   curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/confirm \
     -H 'Content-Type: application/json' \
     -d "{\"thread_id\":\"$TID\",\"approve\":true,\"modifications\":{\"date\":\"-2\"}}" | jq
   ```
   Highlight: the modifications got merged, the audit trail records the decision, the resume returns the final answer.

4. Second confirm on the same thread — the race-guard 409:
   ```bash
   curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/confirm \
     -H 'Content-Type: application/json' \
     -d "{\"thread_id\":\"$TID\",\"approve\":true}" -w '\nHTTP %{http_code}\n' | jq
   ```

**Say:**

> LangGraph's `interrupt_before=['tool_executor']` paused the graph. The state is checkpointed in OpenSearch. Any operator on any process can resume it because all four routes share the same `_get_confirm_graph()` singleton. The denied path still records the audit entry. A second `/confirm` returns HTTP 409 `already_resolved`.

---

## Act 3 — Multi-step workflows (~2 min)

**Window:** Terminal P1.

**Actions:**

1. Show the workflow YAML:
   ```bash
   cat api/project/ai/config/workflows/alert_triage.yml | head -30
   ```
   Hold for ~6 s so viewer can read the steps.

2. Run the workflow end-to-end through the API:
   ```bash
   curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/workflow \
     -H 'Content-Type: application/json' \
     -d '{"workflow":"alert_triage"}' | jq '.steps[] | {goal, tool, result_summary}'
   ```
   Hold on the response — each step's goal, tool selection, and summary should be visible.

**Say:**

> Five investigation workflows ship today: `alert_triage`, `investigate_alert`, `investigate_weird`, `investigate_connection`, `file_investigation`. Each step constrains the LLM's tool choice, threads `{prev.field}` data between steps, and uses `extract:` declarations to surface fields the next step needs.

---

## Act 4 — MCP for external agents (~2 min)

**Window:** Terminal P3.

**Actions:**

1. Show the README:
   ```bash
   cat api/project/ai/mcp/README.md | head -40
   ```
   Hold ~8 s.

2. Show the launcher's surface area — two transports, two servers:
   ```bash
   docker exec 31smart_malcolm-api-1 python -m project.ai.mcp.run_servers --help
   ```
   Hold ~7 s.

3. Show the server registry:
   ```bash
   docker exec 31smart_malcolm-api-1 python -m project.ai.mcp.run_servers --list
   ```

**Say:**

> Two MCP servers, two transports — stdio for external clients like Claude Desktop or Cursor, streamable-HTTP for the in-compose graph. One tool definition, three consumers: the widget, the agent's own selector, and external clients.

---

## Act 5 — Defensive routing & fallback chain (~90 s)

**Window:** Terminal P2.

**Actions:**

1. Show a model card with the `fallback_chain:` field:
   ```bash
   bat --style=plain api/project/ai/config/models/ollama-llama-3_1-8b.yml
   ```
   Hold ~8 s — point out `langchain_provider:` and `fallback_chain:`.

2. Grep the safety module for the actual fallback logic:
   ```bash
   rg -n "routing_attempts|fallback_chain|defensive" api/project/ai/agent/safety.py | head -20
   ```

**Say:**

> Every model card declares its langchain provider and optional fallback chain. When the primary fails — empty `tool_calls`, malformed JSON, or LangChain Issue 36349's empty `structured_response` — the safety branch walks the chain, capping at 5 attempts, appending each failure to `state.routing_attempts`. Air-gapped first via local Ollama; cloud opt-in via one YAML field.

---

## Act 6 — Observability (~2 min)

### 6.1 Fire a query through the widget

**Window:** T1.

**Actions:**

1. Go to `https://172.18.0.25/`.
2. Open the widget. Type:
   `show me the SSH dashboard`
3. Press Enter. Widget auto-navigates to the SSH dashboard. Hold ~3 s.
4. While the dashboard is loading, switch to T2 (Langfuse).

### 6.2 Show the trace in Langfuse

**Window:** T2 (already on the traces view).

**Actions:**

1. Click the **Refresh** button or reload the traces table — the new trace should be at the top.
2. Click the top row.
3. Show the span tree: `workflow_step_planner` → `safety_gate` → `tool_selector` → `tool_executor`, with timings, model id, prompt + completion, tool-call args + result.

**Say:**

> Wired by `agent/tracing/`. Self-signed asgard cert pinned via `OTEL_EXPORTER_OTLP_TRACES_CERTIFICATE`. Patch 19 added an `extra_hosts` entry so the api container resolves `langfuse.dev.asgard.lan` to the asgard ingress. Langfuse is the secondary, opt-in path — the primary exporter is an OpenSearch `_bulk` writer into `malcolm_ai_traces-000001`, same cluster as Malcolm's own data, no extra infra.

---

## Act 7 — YAML plug-and-play (~60 s)

**Window:** Terminal P2.

**Actions:**

1. Show the config tree:
   ```bash
   tree -L 2 api/project/ai/config | head -40
   ```
   Hold ~5 s.

2. Show the tool manifest (the single source of truth):
   ```bash
   bat --style=plain api/project/ai/config/tools/manifest.yml | head -50
   ```
   Hold ~7 s.

**Say:**

> Twenty-plus model cards, sixty-one dashboard definitions, five commands, five workflows, per-adapter prompt hints — all auto-discovered by glob. Drop a YAML file, no code change. The tool manifest is the single source of truth for the seven UI-level tools the LLM picks from; adding a new tool is one YAML entry plus one translator function in `translators.py`.

---

## Act 8 — Tests & benchmarks (~90 s)

**Window:** Terminal P3.

**Actions:**

1. Show the test surface:
   ```bash
   ls api/project/ai/tests/test_*.py | nl
   ```
   Hold ~7 s — point out `test_hitl_resume`, `test_checkpoint_resume`, `test_e2e_workflow`, `test_fallback_routing`, `test_destructive_interrupt`.

2. (Optional) Test file sizes for scale:
   ```bash
   wc -l api/project/ai/tests/test_*.py | tail -5
   ```

3. The P7.1 acceptance gate — cached benchmark results:
   ```bash
   tail -2 api/project/ai/tests/benchmark_results/results.jsonl \
     | jq '{model, route_score, param_score, total, avg_ms}'
   ```
   Highlight: `ollama-llama-3_1-8b` → 10/14 route (≥ baseline 10/14), `anthropic-claude-haiku` → 14/14 route (well above the 95% floor).

**Say:**

> Includes `test_hitl_resume.py` for the destructive-tool /confirm round-trip; `test_checkpoint_resume.py` for the OpenSearchSaver round-trip across process restart; `test_e2e_workflow.py` driving five real workflows through the graph; `test_fallback_routing.py` validating the defensive chain. P7.1 acceptance gate: the primary model meets-or-beats the hand-rolled-loop baseline at 10/14 routing accuracy, and the cloud fallback hits 14/14 — well above the 95% floor.

---

## Act 9 — Close (~45 s)

**Window:** Terminal P2 — back to the AI_BRANCH_OVERVIEW.md diagram, OR a static slide if you have one.

**Say:**

> Recap of what's now possible that wasn't:
> - Cross-process HITL pause/resume on destructive tools, backed by a real checkpointer.
> - Defensive routing with a configurable fallback chain — air-gapped first, cloud-opt-in via one YAML field.
> - Audit becomes a structural property of the graph, not a per-call discipline.
> - First-class MCP — same tool definitions consumed by the widget, the agent itself, and external clients like Claude Desktop.
> - OpenTelemetry tracing into OpenSearch by default, Langfuse as a secondary path.
> - Plug-and-play YAML for models, dashboards, commands, workflows, prompts, and the tool manifest.
>
> Branch `langchain-poc`, ADR-007, M3 acceptance gate landed 2026-06-10, 310 tests green.

---

## Appendix A — All curl one-liners in one place

For quick copy-paste during recording. Assumes `set -a; source demo/.env; set +a` has been run.

```bash
# /ask (intent classification + auto-navigate)
curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/ask \
  -H 'Content-Type: application/json' \
  -d '{"query":"<text>"}' | jq

# /workflow (multi-step investigation)
curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/workflow \
  -H 'Content-Type: application/json' \
  -d '{"workflow":"alert_triage"}' | jq

# /confirm (HITL resume)
curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/confirm \
  -H 'Content-Type: application/json' \
  -d "{\"thread_id\":\"$TID\",\"approve\":true,\"modifications\":{}}" | jq

# MCP launcher surfaces
docker exec 31smart_malcolm-api-1 python -m project.ai.mcp.run_servers --help
docker exec 31smart_malcolm-api-1 python -m project.ai.mcp.run_servers --list
```

---

## Appendix B — Recovery plays

| Problem | What to do |
|---------|------------|
| Widget returns `unknown` for the act 2.2 / act 6 query | Swap to a more reliable query: `show me the SSH dashboard`, `suricata alerts`, `lateral movement detections`, or `who owns 10.50.1.10`. All probed 3/3 deterministic. |
| Widget doesn't open when you click the FAB | Click slightly outside the centre — the FAB has a drag-detection threshold. Try once, give it a beat. Verify localStorage isn't stuck open. |
| Langfuse trace not showing | Hit the refresh button on the traces list. New traces can take a few seconds to propagate. |
| Ollama returns 500 / very slow | The pre-warm step may have been missed. Run the `/api/generate` warm-up curl from the setup section. |
| Curl returns 401 | `MALCOLM_USER` / `MALCOLM_PASSWORD` not in env. Re-source `demo/.env`. |
| Browser shows SSL error / `unrecognized_name` | You're hitting `https://localhost/` — the OpenResty/OpenSSL-3.5 bug. Use `https://172.18.0.25/` instead (the nginx-proxy bridge IP). |
| Multi-line curl breaks at the backslash | Some terminals double-escape. Paste as one line, or run from a here-doc. |

---

## Appendix C — Suggested take-list

For a clean cut, record in order with no audio between acts so you can edit in titles between them. If a clip blows (LLM flake, fat-finger), just say "take two" and continue — clean it up in post.

```
take 0   — pre-roll silence (3 s) + cold open
take 1   — architecture
take 2.1 — widget tour
take 2.2 — /ask auto-nav
take 2.3 — slash commands
take 2.4 — /confirm HITL (most important — get clean)
take 3   — workflows
take 4   — MCP
take 5   — defensive routing
take 6   — Langfuse
take 7   — YAML plug-and-play
take 8   — tests + benchmark
take 9   — close
```

Each "take" is a separate file in OBS — assemble in Descript or kdenlive afterward.
