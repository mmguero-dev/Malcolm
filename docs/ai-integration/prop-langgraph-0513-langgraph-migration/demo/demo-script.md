# Malcolm AI / LangGraph POC — Demo Recording Script

**Target length:** 15–20 minutes (full tour).
**Branch:** `langchain-poc` @ `b38e4f35` on rlyeh.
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
the live stack on 2026-07-19 and **re-verified on 2026-07-20 after milestone M4 landed**
(async tool dispatch + the UI→registry tool-name join). Claims touched by M4 are marked
🆕 **M4** below.

> **What changed on 2026-07-20 — read this first.**
> M4 fixed the defect that dominated the 2026-07-19 draft: `tool_executor` was
> synchronous while all 19 `@tool`s are `async def`, so the agent **could not execute
> any tool at all**. It now can — dispatch is `await bound.ainvoke(...)`
> (`graph.py:551`) — and the UI-level → service-level tool-name join is applied via
> `_resolve_service_tool()` (`graph.py:276`). Separately, the MCP servers now actually
> start with the api container. **Acts 3, 4, 6.1, 6.2 and 9 were re-scoped around those
> gaps on 2026-07-19 and have been scoped back.** If you are working from a printout
> older than 2026-07-20, discard it.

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

**Say:** "This is Malcolm — an open-source network-defense and PCAP-analysis platform. Over the last two months I migrated the experimental AI assistant from a hand-rolled agent loop onto LangGraph, with first-party LangChain providers, MCP for external clients, defensive-routing fallbacks, human-in-the-loop confirmation for destructive tools, retrieval grounding against Malcolm's own dashboard catalogue, and OpenTelemetry tracing that lands in Malcolm's own OpenSearch. Today I'll walk through what that capability set does — and I'll be straight with you about where the rough edges still are."

**Cue card / on-screen text overlay:** "Malcolm AI · LangGraph POC · `langchain-poc` branch"

> 🎙️ **Honesty note for the narrator — read this before recording.**
> 🆕 **M4** The agent **routes, navigates, and now executes tools.** The 2026-07-19
> blocker — sync `tool_executor` vs 19 `async def` tools — landed as
> `prop-langgraph-0513/M4` on 2026-07-20 and is **fixed and live-verified**: an approved
> `arkime:export` resolves to `arkime:export_pcap` and dispatches with the real filter
> (e.g. `{'expression': 'ip.src == 10.0.0.1'}`), returning
> `{"outcome":"success","node_name":"tool_executor"}`.
>
> **What is still honestly rough, and worth owning on camera:**
> - **Routing is non-deterministic.** Rehearse the exact query strings in this script;
>   do not ad-lib. Several plausible-sounding phrasings misroute (see Appendix B).
> - 🔁 **Corrected 2026-07-30 — both of these are now FIXED and re-verified live.**
>   `strelka:open` navigates to the File Scanning dashboard, and `/filter last 7 days`
>   applies `now-7d` (3/3). The old text called them out as gaps; do not narrate them
>   as gaps any more. See Appendix B.
> - `two-step` safety mode is still not validated against the shortcut catalogue.
>
> Do **not** recycle the old "it can't execute tools" framing — it is now false, and the
> on-screen output will contradict it.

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

🔁 **Demo query changed — twice. Type `open arkime sessions for source ip 10.0.0.1`.**

> **Use the filtered form.** 🆕 **M4** Rehearsed 2026-07-20, **10 runs out of 10**:
> `open arkime sessions for source ip 10.0.0.1` → `arkime:open` with
> `Arkime: ip.src == 10.0.0.1`. This is the **most stable query measured on this stack
> and the strongest on-camera demonstration available** — it shows routing *and* the
> ECS→Arkime parameter translation in a single shot, which the bare
> `open arkime sessions` does not.
>
> Prior measurements, kept for context: `open arkime sessions` (unfiltered) → `arkime:open`
> 3/3 on 2026-07-19. `open arkime` is **not** usable — 6 runs gave 1× `arkime:open`,
> 4× `opensearch_dashboards:open` (Overview), 1× `unknown`.

- Type: `open arkime sessions for source ip 10.0.0.1`
- ✅ **Show:** widget streams response; backend returns intent `arkime:open` and an
  `auto_navigate` URL carrying the translated expression `ip.src == 10.0.0.1`.
  *(Backend response verified 10/10 via `docker exec`. The widget's rendering of it is
  ❓ UNVERIFIED — browser.)*
- **Say:** "The LLM didn't generate that URL — it picked the routing-shortcut `arkime:open` and emitted an ECS-style field, `source.ip`. Python deterministic code in `field_mappings.py` translated that into Arkime's native query language — `ip.src` — and built the URL. LLM picks the action, Python builds the artifact. That translation layer is why a small local model is safe to put in front of a query language it doesn't reliably know."
- Switch to terminal P2 — point at the just-emitted line: "you can see `safety_gate` and `tool_selector` firing in the API logs."

- 🔁 **Safe backup queries if the above misfires:** `open the DNS dashboard` →
  `opensearch_dashboards:open`, "Dashboard: DNS". ✅ Verified 3/3 on both 2026-07-19 and
  2026-07-20 — the most stable *dashboard* query. `open the Suricata Alerts dashboard`
  ✅ 3/3. `who owns 10.50.1.10` → `/netbox/search/?q=10.50.1.10` ✅ 3/3.

> ⚠️ **Do NOT ad-lib a natural-language variant.** 🔁 **Corrected 2026-07-30:**
> `show me arkime sessions from the last 24 hours` now builds a correct URL —
> expression `*` with `&date=24`, 6/6 runs. The invalid `@timestamp == now-24h` syntax
> is fixed. **It is still the wrong thing to say on camera:** this stack's capture runs
> 2021-03..2022-03, so "the last 24 hours" honestly matches zero sessions. You would be
> demonstrating a correct empty result. `show me network sessions in arkime` was 2/3
> (one null response). Stick to the verified queries above.

### 2.3 Slash commands (45 s)

❓ **UNVERIFIED — needs manual check** (browser autocomplete UI).
✅ The **count and names are verified** from `api/project/ai/config/commands/`.

- Back to widget. Type `/` — show autocomplete listing all 5 commands.
- ✅ "Five slash commands: `/export`, `/filter`, `/open`, `/pivot`, `/search`."
- Run: `/open dns` → navigates to the DNS dashboard. ✅ Verified 3/3 on 2026-07-20 (the
  slash path itself, not just the NL equivalent).
- ✅ 🔁 **`/filter last 7 days` is UN-CUT — it works.** Re-rehearsed 3/3 on 2026-07-30:
  the URL now carries `time:(from:'now-7d',to:'now')`. The old cut was correct when
  written — `_build_action` read only `time_from`/`time_to` and the model emits neither
  for this phrasing. The action builder now resolves the range from wherever the model
  actually put it. **Run it while a dashboard is open** (it needs
  `current_context.dashboard_id`); from a bare widget it degrades to a non-navigating
  `type:"filter"` action.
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

✅ **VERIFIED END-TO-END** — pause → approve → **tool actually executes** → full audit
trail → 409 on second confirm, plus the deny path. This is the strongest act in the
recording, and 🆕 **M4** made it stronger: the approved tool now really runs.

> ⚠️ **CHANGE THE SCRIPTED QUERY. Use `export the pcap for traffic from 10.0.0.1`,
> not `export pcap for community id 1:abc==`.**
>
> The old community-id query now hits a **safety refusal** roughly 1 run in 3. That
> refusal is correct and desirable — commit `b38e4f35` made unconstrained exports
> **fail closed**, because `arkime_export_pcap(expression="*")` with `date=-1` means
> *the entire capture across all time*, and since M4 made dispatch work those calls
> would genuinely execute. But on camera a refusal is not the shot you want: you would
> narrate an approved export and the terminal would print an explanatory error.
>
> **MEASURED 2026-07-20 at tip `b38e4f35`, 12 consecutive runs of
> `export the pcap for traffic from 10.0.0.1`:**
>
> | outcome | rate |
> |---|---|
> | routed to `arkime:export` | **12/12** |
> | filter survived (`ip.src == 10.0.0.1`) → export executes | **11/12** |
> | widened to match-all (`*`) → **refuses safely**, no export | **1/12** |
>
> For contrast, the same query pre-fix was **13/20 (65%)** per commit `b38e4f35`'s
> message. So: **65% → 92%**, and the residual failure now fails *safe* rather than
> exporting the entire capture.
>
> ⚠️ **Plan for roughly 1 take in 12 to show the refusal path.** That is a measured rate,
> not a hedge — do not read it as "reliable" or "usually works." Routing itself is
> 12/12, so the act will always reach the HITL pause; it is only the executor outcome
> that varies. Have the refusal narration below ready; it is a documented ~8% case, not
> a hypothetical.

- Switch to terminal P1. Run:
  ```bash
  ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 180 \
    -X POST http://localhost:5000/mapi/ai/v1/ask \
    -H "Content-Type: application/json" \
    -d "{\"query\":\"export the pcap for traffic from 10.0.0.1\",\"current_context\":{\"surface\":\"\"}}"'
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

  > 🆕 **M4 — this is the part that changed, and it is the money shot.** On 2026-07-19
  > the `tool_executor` row read `{"outcome":"skipped", "reason":"tool 'arkime:export'
  > not in audited registry (build_all_tools yielded 20 tools)"}` — the UI-level manifest
  > name never joined to the service-level registry name, and the executor was sync
  > anyway. **Both are fixed.** The row now reads:
  > ```json
  > {"outcome":"success","node_name":"tool_executor"}
  > ```
  > with `arkime:export` resolved to `arkime:export_pcap` via `_resolve_service_tool()`
  > (`graph.py:276`) and dispatched with the real filter, e.g.
  > `{'expression': 'ip.src == 10.0.0.1'}`. ✅ Live-verified 2026-07-20.
  >
  > *If you ever do see a registry miss, the message reads `abuild_all_tools yielded N
  > tools` now (`graph.py:512`) — note the leading `a`, the builder is async too. Seeing
  > `N` come back as 20 rather than 34 means the MCP servers didn't start; check
  > `/tmp/mcp_servers.log` in the api container.*
  >
  > **Say:** "And notice the executor row says success — the tool actually ran. The
  > manifest's UI-level name, `arkime:export`, was resolved to the registry's
  > service-level `arkime:export_pcap`, and dispatched with the filter the model
  > produced. So what you're seeing end-to-end is the full control plane — pause,
  > operator decision, parameter amendment, audit — *and* the execution it guards."
  >
  > ⚠️ **If the run refuses instead — the measured 1-in-12 case** (unconstrained
  > expression; see the rate table above), do not re-shoot in a panic. This is a
  > documented ~8% outcome, not a surprise. **Say this, it is a strong moment:** "That's the
  > guard doing its job. The model didn't constrain the expression, and an unconstrained
  > PCAP export means the entire capture across all time — so the tool refuses rather
  > than executing it. Before this week that call would have been a silent no-op for an
  > unrelated reason; now it executes, which is exactly why it has to be able to say no."
  >
  > Do not claim an export happened if the terminal shows a refusal, and do not claim a
  > refusal is a bug.

- ✅ Run the same `/confirm` a second time → **HTTP 409**, body `{"error":"already_resolved","thread_id":"…"}`. Verified.
- ✅ **Deny path** (verified on a fresh thread with `"approve":false`): the audit trail records `user_decision_for_destructive_tools: "denied"` on the `confirm_endpoint` row.
- **Say:** "The denied path still records the audit entry — destructive decisions remain traceable whether or not they executed. The 409 on second confirm prevents a double-approve race the UI can render gracefully."

---

## Act 3 — Multi-step workflows (2 min) — 🆕 **PARTIALLY UN-SCOPED (M4)**

🆕 **M4** One of the two reasons this act was cut down on 2026-07-19 is gone: workflow
steps **can** now execute tools, because the executor is async and the tool-name join
works. The other reason stands: the `/workflow` request contract changed, and the old
command still returns an error — use the corrected command below.

⚠️ **But do not over-restore this act.** What was verified on 2026-07-20 is the
*substrate* (dispatch works, verified via `/ask` + `/confirm`), **not** a full multi-step
workflow run producing per-step results on this stack. The `/workflow` response captured
below is still the 2026-07-19 observation. **Either rehearse a full workflow run before
the shoot and re-time this act, or keep it at ~90 s on the contract-and-pause framing,
which remains true.** Do not narrate per-step results you have not personally seen.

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

  > 🆕 **M4 — conditionally restorable.** The 2026-07-19 cut ("multi-step response with
  > per-step tool calls visible in the log tail") was cut because *no* tool could
  > execute. That is no longer the reason to avoid it. **Restore this beat only if you
  > rehearse it and actually see tool rows in P2** — it was not re-verified on
  > 2026-07-20. If you have not rehearsed it, do not point at P2 promising tool rows.
  > Note `pending` comes back `{}` here, unlike the `/ask` path which populates it.

---

## Act 4 — MCP for external agents (2 min) — 🆕 **UN-CUT: the three blockers are fixed**

🆕 **The 2026-07-19 "do not record this act" verdict is withdrawn.** All three failures
below were repaired on 2026-07-20 (`f8c5a26a`, `dfc99b98`, `7d7f7ba2`). Recording this
act is now viable. Kept below for the record, each with its fix:

1. ~~**The launcher crashes** with `ModuleNotFoundError: No module named 'ai'`~~ —
   **FIXED** (`f8c5a26a`). `SERVERS` hardcoded the module path `ai.mcp.*`, which only
   resolved under one of the two documented import roots. It is now
   `f"{__package__}.malcolm_server"`, which resolves under both. Verified in-tree.
2. ~~**Neither HTTP port is listening**~~ — **FIXED** (`dfc99b98`). Root cause was
   blunter than expected: *nothing had ever started the servers.* `api.command` ran only
   pip-install → checkpoint bootstrap → gunicorn, and `git log -S'8085'` over the compose
   files returned zero commits. `run_servers` now launches with the api container,
   logging to `/tmp/mcp_servers.log`.
3. ~~**In-graph MCP tool loading fails**, degrading to 20 direct tools~~ — **FIXED**, and
   it was a *consequence* of (2), not an independent defect: the graceful-degradation
   path silently swallowed a connection refusal to a server that was never running.
   🆕 The registry now builds **34 tools** (19 direct + `core:next_page` + **14 MCP**).

> ⚠️ **Still ❓ UNVERIFIED: an actual external client attach.** Claude Desktop / Cursor
> connecting over stdio was not tested — it needs an external client that could not be
> driven from here. The servers start, the tools load into the graph, and the config
> snippet is real; **an end-to-end external attach is not something I can attest to.**
> If you demo the attach, rehearse it first, and if you skip it say "the definitions and
> the transport are in place" rather than claiming a live client.

**Also verified, and a good salvage or supplement:**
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
an external MCP client I cannot drive from here. It should now work — the launcher and
the transports are fixed — but "should" is not "verified." Rehearse before recording it.

**Suggested shape for Act 4 now (~90 s):** show the README's transport table and the
Claude Desktop snippet, run the 9-tool listing above, then point at the **34-tool**
runtime registry and say: "the same tool definitions serve three consumers — the widget,
the agent's own selector, and external clients over MCP. Fourteen of the thirty-four
tools the graph can call are themselves MCP tools." That is verified and defensible.
**Only** claim a live external client attach if you have rehearsed one on camera.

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

  > 🆕 **M4 — the 2026-07-19 cut is lifted, with one caveat.** That draft cut "the node
  > hierarchy … with **tool call args + result**" because no tool could execute, so no
  > result payload existed. Tools execute now, and a run that dispatches one **does**
  > produce a tool span with args and result. **But note the query above
  > (`open the Suricata Alerts dashboard`) is a pure navigation route — it does not
  > dispatch a tool**, so its trace has no tool span. If you want the tool-result payload
  > on camera, trace the **Act 2.5 export** run instead, which does dispatch.
  > Model id may still read null: `router` and `safety_gate` still emit `.stub` audit
  > rows (`graph.py:107,112`), which is why.

### 6.2 The telemetry fact table + operator dashboard (60 s) — ✨ **NEW ACT, recommended**

*This capability postdates the old script entirely and is, in my view, the second-best
thing in this recording after HITL. It is live and I verified every number.*

- Switch to **T4** → dashboard **"Malcolm AI — Telemetry (Operator)"**. ✅ Verified present
  as a saved object (alongside **"Malcolm AI — Telemetry (Agent Introspection)"**).
- ✅ **Show:** `malcolm_ai_telemetry-000001`, **52 rows** live.
- **Say:** "Separate from the span index there's now a telemetry fact table — one row per agent event, with an explicit non-dynamic 19-field mapping: `event_type`, `node_name`, `tool_name`, `params_redacted`, `outcome`, `duration_ms`, `model_id`, `surface`, `user_decision`, plus `traceId` and `thread_id` as join keys back to the traces. The operator dashboard reads it for tool volume, HITL override rate, an error-stall counter, latency by model, and an activity timeline."
- ✅ **Say:** "And it has a retention policy — ISM policy `malcolm_ai_telemetry_ism`, rollover at about a day or ten gigabytes, delete ninety days after creation. Deliberately aligned with Arkime's existing 90-day session retention. That's the first ISM policy any Malcolm AI index has had." *(Policy id verified live — note it is `malcolm_ai_telemetry_ism`, **not** `malcolm_ai_telemetry_policy`.)*

  > 🆕 **M4 — the Agent Introspection tier panels are now demoable.** The 2026-07-19
  > draft said "do NOT demo them: `tier_hit` is structurally unpopulatable." **That is no
  > longer true.** `tier_hit` was unpopulatable only because the executor could not
  > dispatch a grounding tool; the grounding tools emit it on return
  > (`agent/tools.py:703,722`) and dispatch now works, so the signal populates.
  >
  > ⚠️ **Caveat before you put it on screen:** the panels aggregate *historical* rows, so
  > they will only look populated if grounding tools have actually been dispatched on
  > this stack since M4 landed. **Load the dashboard during rehearsal and look.** If the
  > panels are still thin, stay on the Operator dashboard — an empty panel invites
  > exactly the question you don't want, and "it works now but nothing has exercised it
  > yet" is a bad sentence to say on camera.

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
- ✨ **Optional addition:** contrast the 7 UI-level routing tools with the **34** tools in
  the runtime execution registry. 🆕 **Updated 2026-07-20** — the old figure of 20 was
  measured while the MCP servers were not running; with MCP fixed the registry builds
  **34 = 19 direct `@tool`s + `core:next_page` + 14 MCP tools**. The 20 names below are
  the direct set:
  `opensearch:search`, `opensearch:aggregate`, `opensearch:list_fields`,
  `opensearch:list_anomaly_detectors`, `opensearch:get_anomaly_results`,
  `arkime:list_sessions`, `arkime:build_query`, `arkime:get_session_detail`,
  `arkime:export_pcap`, `arkime:hunt_create`, `arkime:hunt_status`,
  `malcolm_api:list_fields`, `malcolm_api:aggregate`, `netbox:lookup_device`,
  `netbox:list_prefixes`, `netbox:get_interfaces`, `grounding:search_dashboards`,
  `grounding:get_dashboard_detail`, `telemetry:query_history`, `core:next_page`.
  **Say:** "Seven tools for routing — a deliberately small vocabulary, because routing
  accuracy on a small local model degrades as the menu grows. Thirty-four for execution,
  fourteen of them arriving over MCP. The manifest joins the two vocabularies: the model
  picks `arkime:export`, and `_resolve_service_tool` maps that to the registry's
  `arkime:export_pcap` before dispatch." 🆕 *(That join is M4 work — on 2026-07-19 the
  names did not join and every destructive approval was a silent no-op. It is now the
  set-up for a capability, not for a known gap.)*

  > ⚠️ **Open question worth a rehearsal, not a claim.** The routing vocabulary is still
  > 7, so growing the registry 20→34 should not affect routing. But routing
  > non-determinism was *observed* on 2026-07-20 (Act 2.2, Appendix B) and the two
  > changes landed together. **Nobody has isolated whether 34 tools hurt routing.** Do
  > not assert on camera that it didn't.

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
- ✅ **Show (measured at the current tip `b38e4f35`, exact):**
  ```
  1594 passed, 18 skipped, 1 xfailed
  ```
  🆕 *Was `1548 passed` on 2026-07-19 @ `22dc3e28`; M4 and the export-safety fixes added
  ~46 tests, including the M4-I1-05 acceptance gate for async tool dispatch.*
  🔁 *The original script claimed `310 passed, 7 skipped`. The suite is ~5× bigger now,
  across 40 test files, plus a second `tests/eval/` suite of 17 files.*

  > ⏱️ **Pacing warning:** this takes **~71 seconds**, not the few seconds the old script's
  > pacing implied. That is most of the act. Either start it, talk over it, and cut back
  > to the result, or pre-record and cut to the finished output.

- ✅ **Say:** "Includes `test_hitl_resume.py` for the destructive-tool `/confirm` round-trip; `test_checkpoint_resume.py` for the `OpenSearchSaver` round-trip across a process restart; `test_e2e_workflow.py` driving five real workflows through the graph; `test_fallback_routing.py` validating the defensive chain; `test_destructive_interrupt.py` confirming the `interrupt_before` fires on every destructive tool." *(All five files verified present at those exact paths.)*

  > 🎙️ **Strongly recommended addition — this is a credibility win, not a liability.**
  > 🆕 **Retold in past tense — the defect is fixed, the lesson is the point.**
  > "And I'll be honest about what fifteen hundred green tests didn't catch. Every one of
  > them invoked tools directly, sidestepping the graph's dispatch path. So none of them
  > noticed that the executor was synchronous while every tool is async — which meant the
  > agent could not execute a single tool. Fifteen hundred passing tests, and the thing
  > in the middle didn't work. One live run found it in an afternoon; it's fixed now, and
  > there's an acceptance test on the dispatch path itself so it can't come back. That's
  > the lesson I'd take from this whole migration: a seam that is always mocked under
  > test is a seam that is never tested."
  > This lands far better than hoping nobody asks, and it's the truth. **Do not tell this
  > story in the present tense** — you will be describing a bug that the Act 2.5 footage
  > visibly disproves.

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
  - 🆕 "First-class MCP definitions — nine tools exposed to external clients, and fourteen MCP tools loaded into the agent's own execution registry." *(⚠️ do not claim a verified external client attach — see Act 4.)*
  - 🆕 "**And as of this week, the agent actually executes those tools** — an approved destructive action resolves from the UI-level name to the service-level tool and dispatches for real, under the HITL gate."
- 🔁 "Known gaps, tracked and scoped:"
  - 🆕 "Routing is non-deterministic on a small local model. Some phrasings route three different ways across three runs. The routing eval gate exists precisely because of this, and it's the main thing standing between this and production."
  - 🔁 **Three lines CUT 2026-07-30 — all three defects are fixed; claiming them would be
    narrating a gap that no longer exists.** (Was: `strelka:open` has no navigation branch;
    time-range arguments dropped on the filter path; Arkime `@timestamp` syntax matching
    nothing.) Replace with the honest survivor below.
  - 🆕 "The model puts a requested time range under a different key almost every run — we
    saw three different keys in three consecutive runs of one query. We stopped trying to
    enumerate the keys and now recognise a range by its *value*. That is the shape of most
    of the hardening work here: the model's output is a distribution, not a contract."
  - "`router` and `safety_gate` still emit stub audit rows, which is why `model_id` reads null in traces."
  - "Two-step safety mode is still incompatible with the routing-shortcut catalogue — single mode is the validated path."

  > 🆕 **Two gaps were REMOVED from this list on 2026-07-20 — do not read them.** The
  > sync-executor gap ("can't yet fetch data") and the tool-name join gap
  > (`arkime:export` vs `arkime:export_pcap`) **both shipped as M4.** Reading either one
  > would contradict the Act 2.5 footage on the same recording. The MCP stale-module-path
  > gap is likewise fixed. The M4 story now belongs in Act 8.1 as a *testing* lesson told
  > in the past tense, not here as an open gap.

🆕 **Cue card overlay:** branch `langchain-poc` @ `b38e4f35` · ADR-007 · acceptance gate 13/14 · routing floor 0.87 PASS · **1,594 tests green**

---

## Appendix A — Cheat sheet (every command below was run this session)

```bash
# Health — 28 containers
ssh rlyeh "docker ps --format '{{.Names}}\t{{.Status}}' | grep -c '31smart_malcolm-'"

# Status  (NOT via nginx — nginx returns 401)
ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 30 http://localhost:5000/mapi/ai/v1/status'

# /ask  — best query: filtered arkime (10/10 stable, shows ECS->Arkime translation)
ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 180 -X POST http://localhost:5000/mapi/ai/v1/ask \
  -H "Content-Type: application/json" \
  -d "{\"query\":\"open arkime sessions for source ip 10.0.0.1\",\"current_context\":{\"surface\":\"\"}}"'

# /ask destructive -> HITL pause
# Use the CONSTRAINED phrasing. Measured 2026-07-20, 12 runs: routes 12/12, exports
# 11/12, refuses safely 1/12 (65% -> 92% vs pre-fix). The community-id phrasing refuses
# ~1 run in 3 (fail-closed on unconstrained export, b38e4f35).
ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -m 180 -X POST http://localhost:5000/mapi/ai/v1/ask \
  -H "Content-Type: application/json" \
  -d "{\"query\":\"export the pcap for traffic from 10.0.0.1\",\"current_context\":{\"surface\":\"\"}}"'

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
`-d '{"workflow":"alert_triage"}'` (Empty query) ·
`benchmark_models --model X --mode single` (flags don't exist) ·
`source .venv/bin/activate` (no such venv).

🆕 *Removed from this fail-list 2026-07-20:
`python -m project.ai.mcp.run_servers --transport stdio` — the `ModuleNotFoundError` was
fixed in `f8c5a26a` and the command now resolves.*

---

## Appendix B — Risk / fallback during recording

- 🔁 **Highest risk: routing non-determinism.** Still the single biggest on-camera hazard.
  `open arkime` was correct **1 time in 6**. Use only these, all measured:
  | query | result | runs |
  |---|---|---|
  | `open arkime sessions for source ip 10.0.0.1` | `arkime:open`, `ip.src == 10.0.0.1` | ✅ **10/10** |
  | `open the DNS dashboard` | `opensearch_dashboards:open`, "DNS" | ✅ 3/3 |
  | `open the Suricata Alerts dashboard` | `opensearch_dashboards:open` | ✅ 3/3 |
  | `show me the SSH dashboard` | `opensearch_dashboards:open` | ✅ 3/3 |
  | `suricata alerts` | `opensearch_dashboards:open` | ✅ 3/3 |
  | `/open dns` | DNS dashboard | ✅ 3/3 |
  | `who owns 10.50.1.10` | `/netbox/search/?q=10.50.1.10` | ✅ 3/3 |

  If a query misroutes on camera, **re-run it** — it is a sampling failure, not a broken
  build — or fall back to `open the DNS dashboard`.
- ⚠️ 🆕 **`lateral movement detections` is NOT reliable — it was the manual's primary Act 2.2
  query.** Measured 2026-07-20: it routed to **three different dashboards in three runs**
  (Connections / Overview / Security Overview) and **never** to the "Lateral Movement
  Detections" dashboard the narration promises. The earlier "3/3 deterministic" claim for
  it was wrong. Do not use it.
- ⚠️ **Do not ad-lib queries.** 🔁 **Corrected 2026-07-30:** `show me arkime sessions from
  the last 24 hours` no longer emits invalid syntax — it now builds `*` with `&date=24`,
  6/6. **But still keep it off camera:** this dataset's capture is 2021-03..2022-03, so a
  literal "last 24 hours" correctly returns an EMPTY session list. It is now honest rather
  than broken, which is not the same as being a good demo.
- ✅ 🔁 **`strelka:open` navigates now** (fixed 2026-07-30; was "no navigation available"
  3/3). Use **`show me extracted files`** — 3/3, routes `strelka:open` → File Scanning,
  unscoped. **Do NOT use "pdf files":** the model invents a filter field (`file type`,
  `mime_type` — not the ECS `file.mime_type`), *and* this capture contains no PDFs at all.
  Top mime types present: `text/html` (3133), `text/plain` (358), `application/x-dosexec` (25).
- ✅ 🔁 **`/filter last 7 days` WORKS — un-cut it.** Verified 3/3 on 2026-07-30: the URL
  carries `time:(from:'now-7d',to:'now')`. It was a structural no-op when Act 2.3 was
  written. Requires a `current_context.dashboard_id` (i.e. run it while on a dashboard).
- 🔴 🆕 **The AI's default dashboard window was `now-1d` — which held ZERO of this stack's
  279,147 documents** (capture is 2021-03..2022-03). Every dashboard the assistant opened
  rendered empty while routing, dashboard id and filter were all correct. Fixed by
  `AI_DEFAULT_TIME_FROM=now-6y` in `docker-compose.override.yml`. **Pre-flight check:
  `docker exec 31smart_malcolm-api-1 printenv AI_DEFAULT_TIME_FROM` must print `now-6y`.**
  If a rebuild loses it, every dashboard act goes blank on camera. Arkime acts are immune
  (they default to all-time), which is very likely why Arkime queries felt like the
  strongest material in the 2026-07-20 rehearsal.
- ✅ 🆕 **Latency is not a risk.** Held ~1.1–1.3 s across every call measured 2026-07-20.
  No dead air to talk over on `/ask`.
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
- 🆕 **Act 4 (MCP) is no longer cut** — all three blockers were fixed 2026-07-20. Budget
  its time back in, but **do not demo an external client attach you haven't rehearsed**.
- 🆕 **Act 2.5 may show a refusal rather than an export** if the model leaves the export
  expression unconstrained. That is the safety guard working as designed, and there is
  scripted narration for it in Act 2.5. Rehearse the export query the morning of the shoot.
