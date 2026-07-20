# Malcolm AI / LangGraph POC — Manual Demo Script

> ## ⚠️ READ `demo-script.md` FIRST — 2026-07-19
>
> `demo-script.md` was dry-run against the live stack on 2026-07-19 and is the
> **authoritative, verified** source for commands, counts, and narration. This manual
> has received the same **critical** corrections (marked 🔁 below) but has **not** been
> line-by-line dry-run. Where the two disagree, `demo-script.md` wins.
>
> **Four things that will break a recording if you don't read them:**
> 1. **`demo/.env` credentials are REJECTED by the current stack — verified 401.** The
>    stack was rebuilt from scratch on 2026-07-19, which regenerated auth. **Every
>    `curl -u "$MALCOLM_USER:$MALCOLM_PASSWORD"` in this file returns 401 until you
>    refresh `demo/.env`.** Re-run `auth_setup` and update the file, or use the
>    `docker exec` form in `demo-script.md` Appendix A, which needs no auth.
> 2. **`{"workflow":"alert_triage"}` is a dead contract** → `{"error":"Empty query"}`.
>    It is now `{"query":"…","workflow_id":"alert_triage"}`.
> 3. **The agent cannot execute tools.** `tool_executor` is sync, all 19 `@tool`s are
>    async (`prop-langgraph-0513/M4`, unfixed). It routes and navigates; it does not
>    fetch data. Any act promising real tool results is re-scoped in `demo-script.md`.
> 4. **Langfuse was dropped 2026-07-14.** Act 6 must be recorded against OpenSearch.
>
> Also: MCP is broken three ways (Act 4 — treat as cut), the default model is now
> `phi4-q4_K_M`, and `open arkime` misroutes ~5 times in 6.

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
# 🔁 VERIFIED FAILING 2026-07-19: returns 401 — demo/.env creds are stale against the
#    rebuilt stack. Refresh them (auth_setup) BEFORE recording, or use the docker exec
#    form below, which needs no auth.
set -a; source demo/.env; set +a
curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -o /dev/null -w "%{http_code}\n" \
  "$MALCOLM_URL/mapi/ai/v1/status"     # expect 200; currently returns 401

# 🔁 Auth-free fallback (VERIFIED WORKING 2026-07-19) — hits Flask directly:
ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 30 http://localhost:5000/mapi/ai/v1/status'
# => {"ai_enabled":true,"default_model":"phi4-q4_K_M","enabled":true,
#     "execute_enabled":false,"safety_mode":"single"}

# 🔁 Pre-warm Ollama — warm phi4, NOT llama. phi4-q4_K_M is the default model since
#    2026-07-14; the old line warmed the wrong weights and left phi4 cold on camera.
#    (OLLAMA_MODEL env still reads llama3.1:8b — the model CARD supersedes it. Ignore it.)
curl -s http://127.0.0.1:11434/api/generate \
  -d '{"model":"phi4:14b-q4_K_M","prompt":"hi","stream":false}' >/dev/null
```

### 2. Window layout (recommended)

| Pane | Contents | Purpose |
|------|---------|---------|
| **Browser tab T1** | `https://172.18.0.25/` (Malcolm landing) | Acts 0, 2, 6 |
| **Browser tab T2** | 🔁 `https://172.18.0.25/dashboards/` → dashboard **"Malcolm AI — Telemetry (Operator)"** (Langfuse dropped 2026-07-14) | Act 6 |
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

- 🔁 *(Langfuse SSO login step removed — Langfuse was dropped 2026-07-14.)* Instead, open T2 on the **"Malcolm AI — Telemetry (Operator)"** dashboard and let it fully load before you hit record.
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

### 2.4 Context-aware routing — **NOT COVERED HERE**

> Deliberately omitted from this condensed manual for time; it is **Act 2.4 in
> `demo-script.md`**. The number is held open so **every act number below means
> the same thing in both documents** — this file previously numbered HITL as 2.4,
> which silently disagreed with the script's 2.5 and is exactly the kind of
> mismatch that derails a live recording.

### 2.5 HITL `/confirm` flow (~75 s) — **headline**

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

2. 🔁 Run the workflow through the API — **new request contract**:
   ```bash
   # OLD (dead): -d '{"workflow":"alert_triage"}'  =>  {"error":"Empty query"}
   ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 240 \
     -X POST http://localhost:5000/mapi/ai/v1/workflow \
     -H "Content-Type: application/json" \
     -d "{\"query\":\"triage the most recent suricata alerts\",\"workflow_id\":\"alert_triage\"}"'
   ```
   🔁 **Do not hold expecting per-step goals/tools/summaries — there are none.** The
   `.steps[]` jq filter has nothing to select. Verified actual response:
   ```json
   {"paused_at":"destructive_confirmation_required","pending":{},"thread_id":"workflow-133b93c32828"}
   ```
   The workflow enters the graph, plans, and **pauses at the same HITL gate** with a
   `workflow-` prefixed thread id. That shared pause semantic is what to point at. No
   step executes a tool (M4 defect). See `demo-script.md` Act 3 for the re-scoped
   narration.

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
4. While the dashboard is loading, switch to T2 (OpenSearch Dashboards).

### 6.2 🔁 Show the trace in OpenSearch — **rewritten, was Langfuse**

**Window:** T2 → **Trace Analytics**, or Discover on `malcolm_ai_traces-*`.

**Actions:**

1. Refresh — the new spans should appear (287 spans in `malcolm_ai_traces-000001` as of 2026-07-19).
2. Open the matching trace.
3. Show the node hierarchy and timings.
   > ⚠️ **CUT: "prompt + completion, tool-call args + result."** There are no tool
   > results to show — M4. `model_id` may also read null, because `router` and
   > `safety_gate` still emit `.stub` audit rows (`graph.py:107,112`). Show the node
   > tree and timings only.

**Say:**

> 🔁 Wired by `agent/tracing.py` — a **module**, not the `agent/tracing/` package this file used to cite. The exporter is `OpenSearchBulkSpanExporter` (`tracing.py:348`), a `_bulk` writer straight into `malcolm_ai_traces-000001`, the same cluster as Malcolm's own data. No extra infrastructure, nothing leaves the box. The bootstrap module idempotently registers the index template at api start when `AI_CHECKPOINT_BOOTSTRAP_ON_START=true`.

*(Langfuse is gone: the asgard wiring — `langfuse.dev.asgard.lan`, `OTEL_EXPORTER_OTLP_TRACES_CERTIFICATE`, the `extra_hosts` entry — was removed from code and compose on 2026-07-14. Only a dormant env-gated exporter function survives at `tracing.py:454`.)*

### 6.2b ✨ NEW — telemetry fact table + operator dashboard (recommended, ~60 s)

See `demo-script.md` Act 6.2 for full narration. Verified live 2026-07-19:
`malcolm_ai_telemetry-000001` (52 rows), both saved dashboards present
("Malcolm AI — Telemetry (Operator)" and "(Agent Introspection)"), ISM policy
`malcolm_ai_telemetry_ism` registered. Grounding index `malcolm-ai-grounding` holds
6,546 docs — **narrate that as a live cluster count, not a curated corpus size.**

> ⚠️ **Do NOT demo the Agent Introspection tier panels — they are empty.** `tier_hit`
> is structurally unpopulatable until M4 lands. Stay on the Operator dashboard.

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

> 🔁 **Forty-three** model cards, sixty-one dashboard definitions, five commands, five workflows, per-adapter prompt hints — all auto-discovered by glob. Drop a YAML file, no code change. The tool manifest is the single source of truth for the seven UI-level tools the LLM picks from; adding a new tool is one YAML entry plus one translator function in `translators.py`.

*(Counts re-verified 2026-07-19: model cards **43** — "twenty-plus" was true but badly undersold; dashboards **61** ✅ exact; commands 5 ✅; workflows 5 ✅; UI-level tools 7 ✅ plus an `unknown` sentinel. The execution registry separately ships **20** service-level tools.)*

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
> - 🔁 MCP tool definitions in place — nine tools exposed to external clients. *(Do NOT claim a working external attach; the launcher is broken. See `demo-script.md` Act 4.)*
> - 🔁 OpenTelemetry tracing into Malcolm's own OpenSearch — no external observability infrastructure, nothing leaves the box.
> - ✨ A telemetry fact table with an operator dashboard and a 90-day ISM retention policy aligned to Arkime's.
> - ✨ Retrieval grounding against Malcolm's own dashboard catalogue — hybrid BM25-plus-vector, degrading gracefully to BM25 air-gapped.
> - Plug-and-play YAML for models, dashboards, commands, workflows, prompts, and the tool manifest.
>
> 🔁 Branch `langchain-poc` @ `22dc3e28`, ADR-007, acceptance gate **13/14**, routing floor 0.87 PASS, **1,548 tests green**.

🔁 *Old close said "310 tests green" and "M3 acceptance gate landed 2026-06-10". Measured 2026-07-19: `1548 passed, 18 skipped, 1 xfailed in 71.10s`. Also add the known-gaps list from `demo-script.md` Act 9 — leading with the M4 tool-execution gap. Owning it lands better than hoping nobody asks.*

---

## Appendix A — All curl one-liners in one place

For quick copy-paste during recording. Assumes `set -a; source demo/.env; set +a` has been run.

> ⚠️ **These `-u "$MALCOLM_USER:$MALCOLM_PASSWORD"` forms return 401 today** — verified
> 2026-07-19 against the rebuilt stack. Either refresh `demo/.env` first, or use the
> auth-free `docker exec` forms in **`demo-script.md` Appendix A**, every one of which
> was run successfully this session.

```bash
# /ask (intent classification + auto-navigate)
# 🔁 Use "open arkime sessions" — NOT "open arkime" (misroutes ~5 times in 6).
curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/ask \
  -H 'Content-Type: application/json' \
  -d '{"query":"open arkime sessions","current_context":{"surface":""}}' | jq

# /workflow (multi-step investigation)
# 🔁 NEW CONTRACT — the old {"workflow":"..."} returns {"error":"Empty query"}
curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/workflow \
  -H 'Content-Type: application/json' \
  -d '{"query":"triage the most recent suricata alerts","workflow_id":"alert_triage"}' | jq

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
take 2.5 — /confirm HITL (most important — get clean)
take 3   — workflows
take 4   — MCP
take 5   — defensive routing
take 6   — observability (OpenSearch traces + telemetry; NOT Langfuse — dropped 2026-07-14)
take 7   — YAML plug-and-play
take 8   — tests + benchmark
take 9   — close
```

Each "take" is a separate file in OBS — assemble in Descript or kdenlive afterward.
