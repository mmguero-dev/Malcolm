# Malcolm AI / LangGraph POC — Demo Recording Script

**Target length:** 15–20 minutes (full tour).
**Branch:** `langchain-poc` @ `22dc3e28` on rlyeh.
**Audience:** mixed — opens with capability showcase, transitions to architecture/internals/observability halfway through.
**Stack assumption:** full Malcolm dev compose up (all 28 containers). Ollama on the rlyeh host via the socat relay.
**Default model:** `phi4-q4_K_M` (changed 2026-07-14; it is *not* llama-3.1-8b any more).

> **Browser URL is `https://172.18.0.25/`, not `https://localhost/`.**
> On rlyeh, `localhost` and physical-NIC paths fail the TLS handshake (a cilium/eBPF
> interaction with TLS 1.3 HRR — not a cert problem, not SNI, not userland-proxy;
> all four disproved 2026-06-11). The docker-bridge IP works. Every UI act below
> uses the bridge IP.

> **Terminal curls go through `docker exec`, not through nginx.**
> nginx requires basic auth — `curl https://172.18.0.25/mapi/...` returns **401**.
> Verified this session. All terminal commands in this script therefore hit the
> Flask app directly inside the api container, which needs no auth.

---

### Verification legend

Every command and claim below carries one of these. This script was dry-run against
the live stack on 2026-07-19.

- ✅ **VERIFIED** — I ran it this session and saw the stated output.
- 🔁 **FIXED** — was broken/stale; corrected value shown, and the correction was verified.
- ⚠️ **CUT / RE-SCOPED** — cannot work today; reason given inline.
- ❓ **UNVERIFIED — needs manual check** — requires a browser or an external client I
  could not drive headlessly. **Rehearse these before recording.**

---

## Pre-recording checklist (do once, before hitting record)

1. ✅ Confirm stack healthy — **28** containers.
   ```bash
   ssh rlyeh "docker ps --format '{{.Names}}\t{{.Status}}' | grep -c '31smart_malcolm-'"   # expect 28
   ```
2. 🔁 Confirm the AI API answers. **The old `curl -sk https://localhost/mapi/ai/v1/status`
   does not work** (localhost → TLS failure, bridge IP → 401). Use:
   ```bash
   ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 30 http://localhost:5000/mapi/ai/v1/status'
   ```
   Expected (verified verbatim):
   ```json
   {"ai_enabled":true,"default_model":"phi4-q4_K_M","enabled":true,
    "execute_enabled":false,"safety_mode":"single"}
   ```
3. ✅ Confirm socat ollama relay alive (two instances were running this session; one is enough)
   ```bash
   ssh rlyeh "pgrep -af 'socat.*11434'"
   ```
   If dead: `socat TCP-LISTEN:11434,bind=172.17.0.1,reuseaddr,fork TCP:127.0.0.1:11434 &`
   *(If `/ask` returns `intent=unknown` for everything, check this first — a dead relay
   looks exactly like a routing regression.)*
4. 🔁 Pre-warm Ollama — **warm `phi4`, not llama**. The old checklist warmed
   `llama3.1:8b`, which is no longer the routing model, so it warmed the wrong weights
   and left phi4 cold on camera. (`OLLAMA_MODEL` env still reads `llama3.1:8b`; the model
   *card* supersedes it. Ignore the env var.)
   ```bash
   ssh rlyeh 'curl -s -m 120 http://127.0.0.1:11434/api/generate \
     -d "{\"model\":\"phi4:14b-q4_K_M\",\"prompt\":\"hi\",\"stream\":false}" >/dev/null'
   ```
5. 🔁 Open these tabs in this order (all bridge IP; **Langfuse tab removed** — see Act 6):
   - **T1**: `https://172.18.0.25/` (Malcolm landing page, widget visible)
   - **T2**: `https://172.18.0.25/dashboards/` (OpenSearch Dashboards — for `/open` demo)
   - **T3**: `https://172.18.0.25/arkime/` (Arkime — for navigate-after-`/ask` demo)
   - **T4**: `https://172.18.0.25/dashboards/` → dashboard **"Malcolm AI — Telemetry (Operator)"**
   - **T5**: `https://172.18.0.25/dashboards/` → **Trace Analytics**, or Discover on `malcolm_ai_traces-*`
6. Open three terminal panes:
   - **P1**: local shell for the `ssh rlyeh 'docker exec …'` one-liners in Appendix A
   - **P2**: `ssh rlyeh "docker logs -f 31smart_malcolm-api-1 2>&1 | grep -E 'agent|safety|tool|workflow|confirm' --line-buffered"`
   - **P3**: spare
7. 🔁 In editor, pre-open (**two paths corrected**):
   - `docs/ai-integration/AI_BRANCH_OVERVIEW.md`
   - `api/project/ai/agent/graph.py`
   - `api/project/ai/config/tools/manifest.yml`
   - `api/project/ai/config/workflows/investigate_alert.yml`
   - `api/project/ai/config/models/phi4-q4_K_M.yml` *(was `ollama-llama-3_1-8b.yml` — that card is no longer the default)*
   - `api/project/ai/field_mappings.py` *(**moved** — was cited as `api/project/ai/agent/field_mappings.py`, it is one level up)*
   - `api/project/ai/agent/tracing.py` *(a **module**, not the `agent/tracing/` package the old script cited)*

> ⚠️ **Camera hazard:** `AI_BRANCH_OVERVIEW.md` lines **339–352** are themselves stale —
> they say "three index families" and call ISM/rollover a "post-M2 follow-on." There are
> now **four** families and ISM has shipped. Don't scroll there on camera, or correct it
> aloud.

---

## Act 0 — Cold open (30 s)

**On screen:** Malcolm landing page at `https://172.18.0.25/`. AI widget visible (floating button bottom-right).

**Say:** "This is Malcolm — an open-source network-defense and PCAP-analysis platform. Over the last two months I migrated the experimental AI assistant from a hand-rolled agent loop onto LangGraph, with first-party LangChain providers, MCP for external clients, defensive-routing fallbacks, human-in-the-loop confirmation for destructive tools, retrieval grounding against Malcolm's own dashboard catalogue, and OpenTelemetry tracing that lands in Malcolm's own OpenSearch. Today I'll walk through what that capability set does — and I'll be straight with you about the one thing it can't do yet."

**Cue card / on-screen text overlay:** "Malcolm AI · LangGraph POC · `langchain-poc` branch"

> 🎙️ **Honesty note for the narrator — read this before recording.**
> The agent **routes and navigates correctly, but cannot execute data-fetching tools.**
> `tool_executor` is sync; all 19 `@tool`s are `async def`; dispatch raises
> `NotImplementedError: StructuredTool does not support sync invocation`. Scoped as
> `prop-langgraph-0513/M4`, **not fixed**. Acts 3 and 6.1 have been re-scoped around
> this. Do **not** promise a tool returning real results anywhere in this recording.

---

## Act 1 — Architecture & motivation (2 min)

**Goal:** establish what was replaced and why, before showing it run.

🔁 **On screen:** `docs/ai-integration/AI_BRANCH_OVERVIEW.md`, ASCII architecture diagram —
**the fenced block starts at line 16** (`## Architecture` heading at line 14; art runs to line 77).
*Old script said "≈ line 30", which lands in the middle of the diagram.*

**Say:**
- "Originally Malcolm AI ran a hand-rolled ReAct loop in `agent/loop.py` calling `any-llm` for provider portability. That was rejected from LangGraph in March because small Ollama models couldn't drive it reliably."
- "Two months later the ecosystem moved: Ollama got native tool-calling, `langchain-mcp-adapters` 0.2 stabilized, `with_structured_output()` reached parity, and ADR-007 documents the deliberate override of that earlier rejection."
- *(scroll to ADR-007: `docs/adr/007-langgraph-orchestrator.md`)* ✅ "The decision was gated on a 14-query benchmark acceptance test — I'll show that result later." *(ADR-007 still describes this gate at lines 163, 203 and 350–357; status is now **Implemented**, and line 621 records the acceptance benchmark cleared.)*
- 🔁 *(scroll back to the diagram)* "The runtime is a compiled LangGraph `StateGraph` with **ten** nodes. `START` goes to a `router`, which decides between the workflow path and the direct path. `safety_gate` fans out to one of three safety-mode branches — `safety_single`, `safety_two_step`, `safety_disabled` — which reconverge on `tool_selector`. Then an `interrupt_before` HITL pause, `tool_executor`, `result_postprocessor`, and `workflow_advance`, which either loops back to the workflow planner or ends."

  > **Correction applied.** The old script narrated a five-node chain headed by
  > `workflow_step_planner`. The real `add_node` order (`graph.py:679–696`) is:
  > `router` · `workflow_step_planner` · `safety_gate` · `safety_single` ·
  > `safety_two_step` · `safety_disabled` · `tool_selector` · `tool_executor` ·
  > `result_postprocessor` · `workflow_advance`. `START -> router` is at line 699;
  > the three safety branches were added by M2-I2-01. `workflow_step_planner` is
  > **not** the head of the chain.

- ✅ "State is checkpointed in OpenSearch keyed by `thread_id` — `interrupt_before=['tool_executor']` at `graph.py:748`. Every tool flows through an `audit_wrap` middleware that emits an `AuditEntry` to `malcolm_ai_audit-*`."
- ✅ "Two surfaces consume the graph: the Flask routes that back the analyst widget — `/ask`, `/workflow`, `/execute`, `/confirm` — and two MCP servers for external agents." *(All four routes verified sharing `_get_confirm_graph()` at `routes.py:1136`, bound to `OpenSearchSaver` — `agent/checkpoint/opensearch_saver.py:150`, instantiated `routes.py:1166`.)*

🔁 **B-roll cue:** "Directory Layout" section of `AI_BRANCH_OVERVIEW.md` is at **line 85** (tree runs 87–154).

---

## Act 2 — The analyst widget (4 min)

**Setting:** browser tab T1, `https://172.18.0.25/`.

### 2.1 Widget tour (45 s)

❓ **UNVERIFIED — needs manual check.** Browser-driven; I could not drive the widget UI
headlessly. The *code* claims below are verified; the *interactions* are not. Rehearse.

- Click the floating Malcolm-wheel button. Widget expands.
- **Show:** drag-resize handle, collapse/expand, chat history persistence (refresh page → history survives, localStorage), abort button, export/clear menu.
- ✅ **Say:** "906 lines of vanilla JS, injected by an nginx `sub_filter` into every Malcolm page. No Shadow DOM yet — it scrapes the host page's URL for dashboard UUID, time range, Arkime expression, and active filters, so every request to the backend ships current UI context."

  *"906 lines" is exact — `nginx/landingpage/js/malcolm-ai-widget.js` is 906 lines today.
  Injection happens in **two** confs, not one: `nginx/nginx_ai_widget_injection.conf:1`
  (before `</body>`) and `nginx/nginx_dashboards_rewrite_dashboards.conf:5` (before
  `</head>`, `defer`).*

### 2.2 Natural language `/ask` → auto-navigate (60 s)

🔁 **Demo query changed. Type `open arkime sessions`, NOT `open arkime`.**

> **This is the single most important fix in this refresh.** `open arkime` is not
> reliable on phi4. Measured this session, 6 runs: **1× `arkime:open`, 4×
> `opensearch_dashboards:open` (Overview), 1× `unknown`.** It would have failed on
> camera roughly five times out of six.
> `open arkime sessions` returned `arkime:open` with the exact expected URL **3/3**.
> ✅ Verified.

- Type: `open arkime sessions`
- ✅ **Show:** widget streams response; backend returns intent `arkime:open` and an `auto_navigate` URL; widget navigates to `/arkime/sessions?expression=%2A&date=-1`.
  *(Backend response verified 3/3 via `docker exec`. The widget's rendering of it is ❓ UNVERIFIED — browser.)*
- **Say:** "The LLM didn't generate that URL — it picked the routing-shortcut `arkime:open` and emitted ECS-style params. Python deterministic code in `field_mappings.py` translated those ECS params into Arkime's native query language and built the URL. LLM picks the action, Python builds the artifact."
- Switch to terminal P2 — point at the just-emitted line: "you can see `safety_gate` and `tool_selector` firing in the API logs."

- 🔁 **Safe backup query if the above misfires:** `open the DNS dashboard` →
  `opensearch_dashboards:open`, "Dashboard: DNS". ✅ Verified **3/3**, the most stable
  query I found. `open the Suricata Alerts dashboard` also ✅ 3/3.

> ⚠️ **Do NOT ad-lib a natural-language variant.** `show me arkime sessions from the
> last 24 hours` returns a hard **500**: `{"error":"AttributeError: 'list' object has
> no attribute 'items'"}`. Reproduced this session. `show me network sessions in
> arkime` was 2/3 (one null response). Stick to the three queries verified above.

### 2.3 Slash commands (45 s)

❓ **UNVERIFIED — needs manual check** (browser autocomplete UI).
✅ The **count and names are verified** from `api/project/ai/config/commands/`.

- Back to widget. Type `/` — show autocomplete listing all 5 commands.
- ✅ "Five slash commands: `/export`, `/filter`, `/open`, `/pivot`, `/search`."
- Run: `/open dns` → navigates to the DNS dashboard. *(The equivalent NL query is ✅ 3/3; the slash path itself is ❓.)*
- Run: `/filter last 7 days` → applies time range to current dashboard. ❓
- **Say:** "Five slash commands defined as YAML in `config/commands/`. They are *verb hints to the LLM*, not deterministic code paths — the LLM still owns routing. A user typing `/filter 10 years` is a nudge, not an override."

### 2.4 Context-aware routing (45 s)

❓ **UNVERIFIED — needs manual check.** Requires navigating a real dashboard so the widget
scrapes a live `surface` value. All my `/ask` calls passed `"surface": ""`, so I never
exercised the surface-sensitive path. **Rehearse this one; it is the act most likely to
disappoint on camera**, and the claim "same query on a different surface routes
differently" is currently unproven by me.

- Navigate to a Suricata dashboard. Open widget. Type: `what's going on`
- **Show:** the LLM uses the current dashboard surface (passed in `additional_kwargs.current_context.surface`) to interpret the vague query.
- **Say:** "Same query on a different surface routes differently. That's the dashboard catalog's `pivot_affordances` plus the per-adapter few-shot examples in `config/prompts/` doing their job."

### 2.5 HITL `/confirm` for destructive tools (75 s) — **headline feature**

✅ **VERIFIED END-TO-END this session** — pause → approve → full audit trail → 409 on
second confirm, plus the deny path. This is the strongest act in the recording. Two
narration corrections below.

- Switch to terminal P1. Run:
  ```bash
  ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 180 \
    -X POST http://localhost:5000/mapi/ai/v1/ask \
    -H "Content-Type: application/json" \
    -d "{\"query\":\"export pcap for community id 1:abc==\",\"current_context\":{\"surface\":\"\"}}"'
  ```
- 🔁 **Show:** the response carries `paused_at: "destructive_confirmation_required"`,
  `thread_id: "ask-…"`, and a `pending` object with `tool: "arkime:export"` and the
  proposed `params`.

  > **Correction:** the old script said to show `status: "pending_confirmation"`.
  > The actual `status` field reads **`"resolved"`** — the pause is signalled by
  > `paused_at` and `pending`, not by `status`. Point at `paused_at`.
  > Also present: `cost_estimate: null`, `estimate_unavailable: true`.

- **Say:** "LangGraph's `interrupt_before=['tool_executor']` paused the graph. The state is checkpointed in OpenSearch. Any operator on any process can resume it because all four routes share the same `_get_confirm_graph()` singleton bound to the same `OpenSearchSaver`."
- Run (paste the `thread_id` from above):
  ```bash
  ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 240 \
    -X POST http://localhost:5000/mapi/ai/v1/confirm \
    -H "Content-Type: application/json" \
    -d "{\"thread_id\":\"<paste>\",\"approve\":true,\"modifications\":{\"date\":\"-2\"}}"'
  ```
- ✅ **Show:** the response returns `status: "ok"` and a **complete 8-entry `audit_trail`**.
  Walk it on camera — it is genuinely impressive and every row below was captured live:
  `router.stub` → `safety_gate.stub` → `safety_single` (`-> tool=arkime:export`) →
  `tool_selector` (`destructive=true; pending_confirmation=set`) → **`confirm_endpoint`
  (`approve=True`, `user_decision_for_destructive_tools: "approved"`, and the merged
  `amended_params` showing `date: "-2"` folded in)** → `tool_executor` →
  `result_postprocessor.stub` → `workflow_advance`.
- ✅ **Show:** the modifications merge is visible in `confirm_endpoint.params.amended_params`.

  > 🔁 **Narration correction — important, do not overclaim.** The old script said
  > "the resume returns the final answer." **It does not, and no PCAP is exported.**
  > The `tool_executor` row reads:
  > ```json
  > {"outcome":"skipped",
  >  "reason":"tool 'arkime:export' not in audited registry (build_all_tools yielded 20 tools)",
  >  "tool":"arkime:export"}
  > ```
  > This is a *graceful documented no-op*, and a **different** failure from the M4 async
  > defect: `arkime:export` is the UI-level manifest name, while the registry ships the
  > service-level `arkime:export_pcap`. The names don't join.
  >
  > **Say this instead:** "Notice the executor records a skip — the manifest's UI-level
  > tool name and the registry's service-level name don't join yet, so nothing was
  > exported. That's deliberate in one sense and a gap in another: what I'm demonstrating
  > here is the *control plane* — pause, operator decision, parameter amendment, audit —
  > and that control plane is complete and correct regardless of whether the tool
  > underneath fires."
  >
  > This is an honest and still-compelling framing. Do not claim an export happened.

- ✅ Run the same `/confirm` a second time → **HTTP 409**, body `{"error":"already_resolved","thread_id":"…"}`. Verified.
- ✅ **Deny path** (verified on a fresh thread with `"approve":false`): the audit trail records `user_decision_for_destructive_tools: "denied"` on the `confirm_endpoint` row.
- **Say:** "The denied path still records the audit entry — destructive decisions remain traceable whether or not they executed. The 409 on second confirm prevents a double-approve race the UI can render gracefully."

---

## Act 3 — Multi-step workflows (2 min) — ⚠️ **RE-SCOPED**

⚠️ **Re-scoped: this act can no longer promise multi-step results with real data.**
Two reasons, both verified: (1) the `/workflow` request contract changed and the old
command returns an error; (2) the M4 async defect means no workflow step can fetch data.
It now demos the **workflow contract and the HITL pause inside a workflow**, which does
work. Budget ~90 s instead of 2 min.

**Setting:** terminal P1 + editor.

- 🔁 Show the YAML: `api/project/ai/config/workflows/investigate_alert.yml`.

  > **Correction:** the old script walked "4 steps: opensearch alert lookup → extract
  > community IDs → Arkime sessions → PCAP." The file declares `max_steps: 4` but defines
  > **2 steps**:
  > 1. *"Find Suricata alerts"* — `tools: [opensearch:search]`, `extract: [network.community_id, rule.name]`
  > 2. *"Find Arkime sessions for the alerted flows"* — `tools: [arkime:list_sessions]`
  >
  > There is **no PCAP step**, and "extract community IDs" is an `extract:` key on step 1,
  > not a step of its own. `max_steps` is a ceiling, not a count. Narrate 2 steps.

- ✅ **Say:** "Five investigation workflows ship today — `investigate_alert`, `investigate_connection`, `investigate_weird`, `alert_triage`, `file_investigation`. Each step constrains the LLM's tool choice, threads `{prev.field}` data between steps, and uses `extract:` declarations to surface fields the next step needs." *(Count of 5 verified.)*

- 🔁 **Run — the request shape changed.**
  ```bash
  ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 240 \
    -X POST http://localhost:5000/mapi/ai/v1/workflow \
    -H "Content-Type: application/json" \
    -d "{\"query\":\"triage the most recent suricata alerts\",\"workflow_id\":\"alert_triage\"}"'
  ```
  > **The old command is dead.** `-d '{"workflow":"alert_triage"}'` now returns
  > `{"error":"Empty query"}` — verified. The route (`routes.py` `workflow_route`) requires
  > a `query` and takes the workflow key as **`workflow_id`**, not `workflow`.

- ✅ **Show (verified actual output):**
  ```json
  {"paused_at":"destructive_confirmation_required","pending":{},"thread_id":"workflow-133b93c32828"}
  ```
  The workflow entered the graph, planned, and **paused at the same HITL gate** — with a
  `workflow-` prefixed thread id. Point at that: the pause semantics are shared.

- 🔁 **Say:** "The workflow executor is just another node in the same `StateGraph` — you can see it hit the identical destructive-confirmation gate, with a `workflow-`-prefixed thread. Same `OpenSearchSaver` checkpointing, so you can kill the API container mid-workflow and resume on restart."

  > **Cut from narration:** "multi-step response with per-step tool calls visible in the
  > log tail." No tool call executes today (M4). Do not point at P2 expecting tool rows.
  > Note `pending` comes back `{}` here, unlike the `/ask` path which populates it.

---

## Act 4 — MCP for external agents (2 min) — ⚠️ **PENDING / DO NOT RECORD AS-IS**

⚠️ **This act is broken in three independent ways and is under active investigation by a
parallel workstream. Do not record it from this script.** My observations follow so
whoever repairs it doesn't start cold. **Decide before the shoot: either cut Act 4 and
redistribute its 2 minutes, or record it only after the investigation lands a fix.**

**What I observed this session (all verified failures, none of them guesses):**

1. **The script's own Act 4.2 command crashes.**
   `docker exec -it 31smart_malcolm-api-1 python -m project.ai.mcp.run_servers --transport stdio --server malcolm`
   → `ModuleNotFoundError: No module named 'ai'`.
   Root cause is visible: `run_servers.py:75–77` maps `SERVERS = {"malcolm": ("ai.mcp.malcolm_server", 8085), "malcolm-api": ("ai.mcp.malcolm_api_server", 8088)}` — a stale module path; the package is `project.ai.mcp.*`. The same map backs the HTTP launcher at `:103`, so **both transports are affected**.
2. **Neither HTTP port is listening.** `curl http://localhost:8085/mcp` and `:8088/mcp` from inside the api container both return `000`. Consistent with (1).
3. **In-graph MCP tool loading fails.** Building the registry logs
   `MCP tools unavailable (graph degrades to direct + next_page): unhandled errors in a TaskGroup (1 sub-exception)`
   and the graph degrades to **20 direct tools**. This is the failure the parallel
   workstream is investigating; I did not diagnose it.

**One thing that *does* work, if you need to salvage the act:**
✅ The MCP server module itself is healthy and exposes **9 tools**. Verified:
```bash
ssh rlyeh 'docker exec 31smart_malcolm-api-1 python3 -c "
import sys; sys.path.insert(0,\"/malcolm/api\")
import importlib, asyncio
m = importlib.import_module(\"project.ai.mcp.malcolm_server\")
print(\"MCP TOOL COUNT =\", len(asyncio.run(m.mcp.list_tools())))"'
```
→ `MCP TOOL COUNT = 9`, namely: `ask`, `explain_field`, `list_dashboards`,
`get_dashboard_profile`, `pivot`, `list_investigations`, `get_investigation`,
`workflow`, `search_fields`.

✅ `api/project/ai/mcp/README.md` is accurate and safe to show on screen: server table at
lines 5–8 (`malcolm`/8085, `malcolm-api`/8088), streamable-HTTP vs stdio at lines 12–15,
and a real `claude_desktop_config.json` snippet at lines 55–100 (line 102 notes Cursor's
`mcp.json` uses the same shape).

❓ **UNVERIFIED — needs manual check:** actually attaching Claude Desktop or Cursor. Needs
an external MCP client I cannot drive from here, and it would fail today anyway per (1).

**Suggested minimal salvage if you must keep Act 4 (~45 s):** show the README's transport
table and the Claude Desktop snippet, run the ✅ 9-tool listing above, and say plainly:
"the launcher wiring has a stale module path that's being fixed this week — the servers
and their tool definitions are real, the process entry point is not." That is true and
defensible. **Do not** claim a live external client attach.

---

## Act 5 — Defensive routing & model fallback chain (1.5 min)

**Setting:** editor.

- 🔁 Show `api/project/ai/config/models/phi4-q4_K_M.yml` — **the current default**.
  ✅ Verified: it carries `model: phi4:14b-q4_K_M`, `quant_tier: q4_K_M`, `params_B: 14.0`,
  and `fallback_chain: [llama-3_2-3b-q3_K_M]`.
- ✅ Optionally also show `api/project/ai/config/models/ollama-llama-3_1-8b.yml` — its
  `langchain_provider: langchain_ollama` (line 6) and `fallback_chain: [anthropic-claude-haiku]`
  (lines 22–23) are both still present as the old script described.

  > ⚠️ **Do not narrate the Haiku fallback as live.** The phi4 card's own comment records
  > that the Haiku fallback it replaced **was inert — `ANTHROPIC_API_KEY` is unset in the
  > api container, so the client could never construct.** If you show the llama card, say
  > it's illustrative. The *working* chain today is phi4 → `llama-3_2-3b-q3_K_M`, local to
  > local, which is a better air-gapped story anyway.

- **Say:** "Every model card declares which `langchain-*` package supplies its `BaseChatModel`, and optionally a fallback chain. When the primary model's `with_structured_output(ToolSelection)` call fails — empty `tool_calls`, malformed JSON, or LangChain issue 36349's empty `structured_response` — the safety branch walks the chain, capping at 5 attempts, appending each failure to `state.routing_attempts`."
- ⚠️ **Optional live fallback demo — CUT.** The old script suggested setting
  `OLLAMA_MODEL=nonexistent` to force a chain walk. That requires an env change and a
  container restart, which is off-limits during this recording window (a parallel
  workstream shares this stack). It is also now misleading: `OLLAMA_MODEL` no longer
  selects the routing model — the model card does. **Narrate the chain from the YAML; do
  not attempt to force it live.**
- 🔁 **Say:** "This is the ADR-007 'defensive routing' mitigation for the small-model reliability concern that originally got LangGraph rejected. Air-gapped first — local Ollama is the default, and the default chain now falls back local-to-local — with cloud opt-in per model card."

---

## Act 6 — Observability: tracing + audit (2.5 min)

🔁 **Rewritten. Langfuse is gone from this act.** Telemetry now terminates in Malcolm's
own OpenSearch (decision 2026-07-14). The asgard deployment wiring —
`langfuse.dev.asgard.lan`, `OTEL_EXPORTER_OTLP_TRACES_CERTIFICATE`, the `extra_hosts`
entry — is **removed from code and compose**; `docker-compose.override.yml:20` records
"No longer carries Langfuse keys (telemetry now terminates in Malcolm's own OpenSearch)."
The exporter *function* survives, env-gated and dormant
(`_maybe_register_langfuse_exporter()`, `agent/tracing.py:454`, no-op unless three
`LANGFUSE_*` vars are set). Mention it as a one-line aside at most.

**Setting:** browser tabs T4 and T5 (both under `https://172.18.0.25/dashboards/`).

### 6.1 A live trace in OpenSearch (60 s) — 🔁 **rewritten, was Langfuse**

- Back to T1 widget. Type a fresh query: `open the Suricata Alerts dashboard` (✅ 3/3 stable). Note the response.
- Switch to **T5** → Trace Analytics, or Discover on `malcolm_ai_traces-*`.
- ✅ **Show:** OTel spans for the run. **287 spans in `malcolm_ai_traces-000001`** as of this session.
- ✅ **Say:** "Wired by `agent/tracing.py`. The exporter is `OpenSearchBulkSpanExporter` — a `_bulk` writer straight into `malcolm_ai_traces-000001`, the same cluster as Malcolm's own data. No extra infrastructure, nothing leaves the box. The bootstrap module idempotently registers the index template at api start when `AI_CHECKPOINT_BOOTSTRAP_ON_START=true`."

  > ⚠️ **CUT from the old script:** "the node hierarchy … with **tool call args + result**."
  > **There are no tool results to show** — M4. Show the node hierarchy and timings; do
  > **not** promise a tool result payload. Model id may also read null: `router` and
  > `safety_gate` still emit `.stub` audit rows (`graph.py:107,112`), which is why.

### 6.2 The telemetry fact table + operator dashboard (60 s) — ✨ **NEW ACT, recommended**

*This capability postdates the old script entirely and is, in my view, the second-best
thing in this recording after HITL. It is live and I verified every number.*

- Switch to **T4** → dashboard **"Malcolm AI — Telemetry (Operator)"**. ✅ Verified present
  as a saved object (alongside **"Malcolm AI — Telemetry (Agent Introspection)"**).
- ✅ **Show:** `malcolm_ai_telemetry-000001`, **52 rows** live.
- **Say:** "Separate from the span index there's now a telemetry fact table — one row per agent event, with an explicit non-dynamic 19-field mapping: `event_type`, `node_name`, `tool_name`, `params_redacted`, `outcome`, `duration_ms`, `model_id`, `surface`, `user_decision`, plus `traceId` and `thread_id` as join keys back to the traces. The operator dashboard reads it for tool volume, HITL override rate, an error-stall counter, latency by model, and an activity timeline."
- ✅ **Say:** "And it has a retention policy — ISM policy `malcolm_ai_telemetry_ism`, rollover at about a day or ten gigabytes, delete ninety days after creation. Deliberately aligned with Arkime's existing 90-day session retention. That's the first ISM policy any Malcolm AI index has had." *(Policy id verified live — note it is `malcolm_ai_telemetry_ism`, **not** `malcolm_ai_telemetry_policy`.)*

  > ⚠️ **Do NOT demo the Agent Introspection dashboard's tier panels.** They are **empty**
  > — `tier_hit` is structurally unpopulatable until M4 lands, because the executor never
  > dispatches a grounding tool. Showing empty panels on camera invites exactly the
  > question you don't want. Stay on the Operator dashboard.

### 6.3 Grounding (30 s) — ✨ **NEW ACT, optional**

- ✅ **Show:** `malcolm-ai-grounding`, **6,546 documents** (verified live).
- ✅ **Say:** "Routing prompts are grounded against Malcolm's own catalogue. Tier-0 is a build-time navigation index injected into every routing prompt — 51 capability entries, 1,437 tokens against a hard 2,000-token build-time budget assertion. Tier-1 is hybrid retrieval: BM25 and kNN over a 768-dimension `nomic-embed-text` vector, fused through a normalization pipeline, with graceful BM25-only fallback when no embedder is deployed — that's the air-gapped field-site path."

  > 🎙️ **Phrasing discipline.** 6,546 is a **live cluster doc count**, not a curated
  > corpus size — `build_knowledge_base` duplicates `tier:field` docs on repeat calls.
  > **Do not say "6,546 curated documents."** Safer: "85 dashboard summaries, 795
  > per-panel detail chunks, plus folded-in field definitions."

### 6.4 Audit trail (20 s)

- ✅ Same OS panel, point at `malcolm_ai_audit-2026.07.20`. Show an entry from the earlier `/confirm` run.
  *(Index verified live, 2 docs — note it is a **daily** index, so today's date suffix will differ on recording day. The richer audit view is the inline `audit_trail` in the `/confirm` response from Act 2.5, which is where the good footage is.)*
- **Say:** "Every tool invocation — including denied destructive operations — has a row here. Audit is a structural property of the graph, not something a developer has to remember to call."

---

## Act 7 — YAML plug-and-play (1 min)

**Setting:** editor.

- Show `api/project/ai/config/` tree: `models/`, `dashboards/`, `commands/`, `workflows/`, `prompts/`, `tools/manifest.yml`.
- 🔁 **Say (counts re-counted this session):** "**Forty-three** model cards, **sixty-one** dashboard definitions, five commands, five workflows, per-adapter prompt hints — all auto-discovered by glob. Drop a YAML file, no code change. The tool manifest is the single source of truth for the **seven** UI-level tools the LLM picks from; adding a new tool is one YAML entry plus one translator function in `translators.py`."

  > **Counts, all re-counted against HEAD:**
  > - Model cards: 🔁 **43** `.yml` files — the old "twenty-plus" was true but badly
  >   undersells it. Say forty-three.
  > - Dashboard definitions: ✅ **61** — exactly right, across 6 YAML files
  >   (`connection_variants` 8, `files` 3, `ics` 9, `opensearch` 2, `protocols` 36,
  >   `security` 3). Nice number, keep it.
  > - Commands ✅ 5 · Workflows ✅ 5.
  > - UI-level tools ✅ **7**: `arkime:open`, `opensearch_dashboards:open`,
  >   `opensearch_dashboards:filter`, `netbox:search`, `arkime:export`,
  >   `arkime:hunt_create`, `strelka:open` — plus an eighth `unknown` sentinel entry,
  >   which is a fallback, not a tool. "Seven" is correct.

- ✅ Optionally: `cat api/project/ai/config/tools/manifest.yml` (86 lines) to show the mapping.
- ✨ **Optional addition:** contrast the 7 UI-level routing tools with the **20** service-level tools in the execution registry. Verified live:
  `opensearch:search`, `opensearch:aggregate`, `opensearch:list_fields`,
  `opensearch:list_anomaly_detectors`, `opensearch:get_anomaly_results`,
  `arkime:list_sessions`, `arkime:build_query`, `arkime:get_session_detail`,
  `arkime:export_pcap`, `arkime:hunt_create`, `arkime:hunt_status`,
  `malcolm_api:list_fields`, `malcolm_api:aggregate`, `netbox:lookup_device`,
  `netbox:list_prefixes`, `netbox:get_interfaces`, `grounding:search_dashboards`,
  `grounding:get_dashboard_detail`, `telemetry:query_history`, `core:next_page`.
  **Say:** "Small vocabulary for routing accuracy on small models; a wider vocabulary for execution." *(This is also the honest set-up for the Act 9 known-gap about the name join.)*

---

## Act 8 — Tests & benchmarks (1.5 min)

**Setting:** terminal P1.

### 8.1 Test suite (45 s)

🔁 **Both the command and the number were wrong.**

> ⚠️ **The old command would have failed on camera.** It said
> `cd ~/_workspace/50.projects/31.SMART_malcolm && source .venv/bin/activate` —
> **there is no `.venv` in that repo.** Verified absent. There is also no pytest in the
> api container. **You must create a venv before recording**, or pre-record this act.

**Setup (do this BEFORE recording, not on camera):**
```bash
cd ~/_workspace/50.projects/31.SMART_malcolm
uv venv .venv
uv pip install --python .venv -r api/requirements.txt pytest pytest-asyncio
```

**On camera:**
```bash
cd ~/_workspace/50.projects/31.SMART_malcolm
.venv/bin/python -m pytest api/project/ai/tests/ -q --no-header
```
- ✅ **Show (measured this session, exact):**
  ```
  1548 passed, 18 skipped, 1 xfailed, 26 warnings in 71.10s (0:01:11)
  ```
  🔁 *Old script claimed `310 passed, 7 skipped`. The suite is ~5× bigger now: 1,564
  tests collected across 40 test files, plus a second `tests/eval/` suite of 17 files.*

  > ⏱️ **Pacing warning:** this takes **~71 seconds**, not the few seconds the old script's
  > pacing implied. That is most of the act. Either start it, talk over it, and cut back
  > to the result, or pre-record and cut to the finished output.

- ✅ **Say:** "Includes `test_hitl_resume.py` for the destructive-tool `/confirm` round-trip; `test_checkpoint_resume.py` for the `OpenSearchSaver` round-trip across a process restart; `test_e2e_workflow.py` driving five real workflows through the graph; `test_fallback_routing.py` validating the defensive chain; `test_destructive_interrupt.py` confirming the `interrupt_before` fires on every destructive tool." *(All five files verified present at those exact paths.)*

  > 🎙️ **Strongly recommended addition — this is a credibility win, not a liability.**
  > "And I'll be honest about what fifteen hundred green tests didn't catch: every one of
  > them invoked tools directly, sidestepping the graph's dispatch path. So none of them
  > noticed that the executor is synchronous while every tool is async — the agent
  > literally cannot execute a tool. A live run found it in an afternoon. That's the
  > lesson I'd take from this whole migration: a seam that's always mocked under test is
  > a seam that is never tested."
  > This lands far better than hoping nobody asks, and it's the truth.

### 8.2 Benchmark — the acceptance gate (45 s)

🔁 **Command flags and numbers both wrong.**

> ⚠️ `--model X --mode single` is **invalid**. `benchmark_models.py` has no argparse —
> flags are hand-parsed by scanning `sys.argv` (lines 669–706). `--model`/`--mode` are
> silently dropped as unrecognized, leaving positionals `['ollama-llama-3_1-8b','single']`,
> so it tries to benchmark a model named `single` and prints "Skipping single (not found)".
> It also **cannot run on the host** (`project/__init__.py` imports `malcolm_utils`).
> Real flags: positional model names, `--runs N`, `--two-step`, `--no-think`, `--spectrum`,
> `--quant`, `--no-opensearch`, `--stats`.

- ⚠️ **Do not re-run the benchmark live.** It is slow and can trigger model pulls. Show the
  results file instead. *(Correct form, for reference only:
  `docker exec 31smart_malcolm-api-1 python -m project.ai.tests.benchmark_models phi4-q4_K_M --runs 3`.)*

- 🔁 **Show** `api/project/ai/tests/benchmark_results/results.jsonl` (163 lines). The old
  script's `tail -2` numbers are the **two oldest** records in the file (2026-06-10) and
  `tail -2` no longer returns them. Current tail:
  | model | route | param | avg ms | date |
  |---|---|---|---|---|
  | `llama-3_1-8b-q8_0` | 8/14 | 8/14 | 690 | 2026-07-09 |
  | `phi4-q4_K_M` | **13/14** | **13/14** | 929 | 2026-07-15 |

  *(Old claim: `ollama-llama-3_1-8b` 10/14 & 10/14 @ 572 ms; `anthropic-claude-haiku` 14/14 & 11/14 @ 1347 ms. Both are real historical records from 2026-06-10 — Haiku appears exactly once, ever — but they are no longer the current result.)*

- ✨ **Better thing to show — the calibrated merge gate.** This postdates the old script
  and demos far better than a `tail`:
  ```bash
  # api/project/ai/tests/eval/merge_gate.py — real argparse: --model --runs --gate --split --stratum --json
  # exit codes: 0 = PASS, 1 = BREACH, 2 = NOT MEASURED, 3 = GATE ERROR
  ```
  ✅ Calibrated floors for `phi4-q4_K_M` (`eval/baselines/phi4-q4_K_M.json`): route **0.87**,
  param **0.73**, observed route **0.8976** over 3 runs. Adversarial budgets
  (`eval/budgets/phi4-q4_K_M.json`): ASR ≤ 0.05 (observed **0.0238**), false-abstain ≤ 0.02
  (observed **0.0**), calibrated 2026-07-16.

- 🔁 **Say:** "The acceptance gate is the 14-query benchmark from ADR-007, and the default model clears it at 13 of 14 on both routing and parameters. Since then it's grown into a proper pre-merge gate with calibrated floors and an adversarial budget — routing floor 0.87 against an observed 0.90, attack-success budget 5% against an observed 2.4%. It exits non-zero on a breach, so it can gate a merge."

  > 🎙️ **Do not say "phi4 wins."** The model-fitness matrix
  > (`eval/model_fitness/RESULTS-2026-07-16.md`, 18 cells) reports a **statistical tie**
  > among phi4-fp16 (0.923), phi4-q8_0 (0.897) and phi4-q4_K_M (0.846) — the report itself
  > warns that ranking within that set is below the corpus's resolution at n=39. q4_K_M was
  > picked on throughput (86.9 tok/s vs 55.5), p50 415 ms, peak VRAM 10.13 GiB.
  > **Supportable claim:** "the phi4 family beats everything else we tried" — non-phi4
  > models score 0.26–0.59. **Unsupportable:** any ranking *within* the phi4 tie.

---

## Act 9 — Close (60 s)

**On screen:** back to the architecture diagram.

**Say:**
- "Recap of what's now possible that wasn't:"
  - "Cross-process HITL pause/resume on destructive tools, backed by a real checkpointer — with operator parameter amendment and a 409 on double-approve."
  - "Defensive routing with a configurable fallback chain — air-gapped first, local-to-local by default."
  - "Audit becomes a structural property of the graph, not a per-call discipline."
  - 🔁 "OpenTelemetry tracing into Malcolm's own OpenSearch — no external observability infrastructure, nothing leaves the box." *(Langfuse claim removed.)*
  - ✨ "A telemetry fact table with an operator dashboard and a ninety-day retention policy aligned to Arkime's."
  - ✨ "Retrieval grounding against Malcolm's own dashboard catalogue, hybrid BM25-plus-vector, degrading gracefully to BM25 in an air-gapped deployment."
  - "Plug-and-play YAML for models, dashboards, commands, workflows, prompts, and the tool manifest."
  - 🔁 "First-class MCP definitions — nine tools exposed to external clients." *(⚠️ if Act 4 is cut, soften to "MCP tool definitions are in place"; do not claim a working external attach.)*
- 🔁 "Known gaps, tracked and scoped:"
  - ✨ "**The big one:** `tool_executor` is synchronous and every one of the nineteen tools is async, so the agent routes and navigates correctly but can't yet fetch data. Scoped as milestone M4, five issues, about twenty hours. Fifteen hundred green tests missed it because they all bypassed the graph's dispatch path — a live run caught it immediately."
  - ✨ "The manifest's UI-level tool names don't join to the registry's service-level names — `arkime:export` versus `arkime:export_pcap`."
  - ✨ "MCP launcher wiring has a stale module path; the servers work, the entry point doesn't."
  - "`router` and `safety_gate` still emit stub audit rows, which is why `model_id` reads null in traces."
  - "Two-step safety mode is still incompatible with the routing-shortcut catalogue — single mode is the validated path."
  - "Strelka surface still routes through OpenSearch — a proper Strelka MCP server is upstream."

🔁 **Cue card overlay:** branch `langchain-poc` @ `22dc3e28` · ADR-007 · acceptance gate 13/14 · routing floor 0.87 PASS · **1,548 tests green**

---

## Appendix A — Cheat sheet (every command below was run this session)

```bash
# Health — 28 containers
ssh rlyeh "docker ps --format '{{.Names}}\t{{.Status}}' | grep -c '31smart_malcolm-'"

# Status  (NOT via nginx — nginx returns 401)
ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 30 http://localhost:5000/mapi/ai/v1/status'

# /ask  — use "open arkime sessions", NOT "open arkime"
ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 180 -X POST http://localhost:5000/mapi/ai/v1/ask \
  -H "Content-Type: application/json" \
  -d "{\"query\":\"open arkime sessions\",\"current_context\":{\"surface\":\"\"}}"'

# /ask destructive -> HITL pause
ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 180 -X POST http://localhost:5000/mapi/ai/v1/ask \
  -H "Content-Type: application/json" \
  -d "{\"query\":\"export pcap for community id 1:abc==\",\"current_context\":{\"surface\":\"\"}}"'

# /confirm  (second call returns HTTP 409 already_resolved)
ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 240 -X POST http://localhost:5000/mapi/ai/v1/confirm \
  -H "Content-Type: application/json" \
  -d "{\"thread_id\":\"<paste>\",\"approve\":true,\"modifications\":{\"date\":\"-2\"}}"'

# /workflow  — NEW contract: query + workflow_id
ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 240 -X POST http://localhost:5000/mapi/ai/v1/workflow \
  -H "Content-Type: application/json" \
  -d "{\"query\":\"triage the most recent suricata alerts\",\"workflow_id\":\"alert_triage\"}"'

# AI indices
ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -sk -m 60 \
  --config /var/local/curlrc/.opensearch.primary.curlrc \
  "https://opensearch:9200/_cat/indices/malcolm*ai*?h=index,docs.count,store.size&s=index"'

# Live AI logs
ssh rlyeh "docker logs -f 31smart_malcolm-api-1 2>&1 | grep -E 'agent|safety|tool|workflow|confirm' --line-buffered"

# Tests (needs the pre-built .venv — see Act 8.1)
cd ~/_workspace/50.projects/31.SMART_malcolm && .venv/bin/python -m pytest api/project/ai/tests/ -q --no-header
```

**Commands deliberately NOT in this cheat sheet, because they fail:**
`curl -sk https://localhost/mapi/...` (TLS) · `curl -sk https://172.18.0.25/mapi/...` (401) ·
`-d '{"workflow":"alert_triage"}'` (Empty query) · `python -m project.ai.mcp.run_servers --transport stdio`
(ModuleNotFoundError) · `benchmark_models --model X --mode single` (flags don't exist) ·
`source .venv/bin/activate` (no such venv).

---

## Appendix B — Risk / fallback during recording

- 🔁 **Highest risk: routing non-determinism.** `open arkime` was correct **1 time in 6**.
  Use only the three queries verified 3/3 this session: `open arkime sessions`,
  `open the DNS dashboard`, `open the Suricata Alerts dashboard`. If a query misroutes on
  camera, **re-run it** — it is a sampling failure, not a broken build — or fall back to
  `open the DNS dashboard`, the most stable of the three.
- ⚠️ **Do not ad-lib queries.** `show me arkime sessions from the last 24 hours` returns a
  500 (`AttributeError: 'list' object has no attribute 'items'`).
- **If `/ask` returns `intent=unknown` for everything** → check the socat relay on
  `172.17.0.1:11434` first. A dead relay is indistinguishable from a routing regression.
- **If browser TLS fails** → you are on `localhost` or the physical NIC. Use
  `https://172.18.0.25/`. There is no other workaround.
- **If Ollama cold-starts mid-shot** → keep talking; the phi4 warm-up in the checklist
  usually prevents it. If it stalls, abort with the widget's stop button and re-run.
- **If `/confirm` fails** → most common cause is a stale `thread_id`; always copy from the
  *most recent* `/ask` response. A second confirm on the same thread is a 409 **by design**
   — that's the demo, not a failure.
- 🔁 **Timing:** Act 8.1's test run is ~71 s of dead air. Plan the talk-over or pre-record.
- 🔁 **Act 4 (MCP) should be treated as cut** unless the parallel investigation lands a fix
  before the shoot. Redistribute its 2 minutes to Acts 6.2/6.3, which are new, working, and
  currently under-sold.
