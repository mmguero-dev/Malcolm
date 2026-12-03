# Malcolm AI / LangGraph POC — Manual Demo Script

> ## ⚠️ READ `demo-script.md` FIRST — updated 2026-07-20
>
> `demo-script.md` was dry-run against the live stack on 2026-07-19 and re-verified
> after milestone **M4** landed on 2026-07-20. It is the **authoritative, verified**
> source for commands, counts, and narration. This manual has received the same
> **critical** corrections (marked 🔁 / 🆕 below) but has **not** been line-by-line
> dry-run. Where the two disagree, `demo-script.md` wins.
>
> **Five things that will break a recording if you don't read them:**
> 1. **`demo/.env` credentials are REJECTED by the current stack — verified 401.** The
>    stack was rebuilt from scratch on 2026-07-19, which regenerated auth. **Every
>    `curl -u "$MALCOLM_USER:$MALCOLM_PASSWORD"` in this file returns 401 until you
>    refresh `demo/.env`.** Re-run `auth_setup` and update the file, or use the
>    `docker exec` form in `demo-script.md` Appendix A, which needs no auth.
> 2. **`{"workflow":"alert_triage"}` is a dead contract** → `{"error":"Empty query"}`.
>    It is now `{"query":"…","workflow_id":"alert_triage"}`.
> 3. 🆕 **The agent DOES execute tools now.** The 2026-07-19 blocker (sync
>    `tool_executor` vs 19 async `@tool`s) shipped as `prop-langgraph-0513/M4` on
>    2026-07-20, along with the UI→registry tool-name join. An approved `arkime:export`
>    resolves to `arkime:export_pcap` and dispatches for real. **Any narration in this
>    file or your notes saying "it cannot fetch data" is now FALSE and will be
>    contradicted by the output on screen.**
> 4. 🆕 **Act 2.2's primary query `lateral movement detections` is NOT reliable.** It
>    routed to three different dashboards in three runs on 2026-07-20 and never to the
>    dashboard the narration names. Appendix B's "3/3 deterministic" claim for it was
>    **wrong**. See Act 2.2 below for the replacement.
> 5. **Langfuse was dropped 2026-07-14.** Act 6 must be recorded against OpenSearch.
>
> Also: 🆕 **MCP is fixed** (Act 4 is no longer cut — 34 tools in the runtime registry),
> the default model is `phi4-q4_K_M`, and `open arkime` misroutes ~5 times in 6.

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

# 🔴 🆕 2026-07-30 — THE DASHBOARD-ACT KILLER. Must print `now-6y`.
ssh rlyeh 'docker exec 31smart_malcolm-api-1 printenv AI_DEFAULT_TIME_FROM'   # expect now-6y
# This capture spans 2021-03..2022-03. The product default window is `now-1d`, which
# holds ZERO of the 279,147 documents — so every dashboard the assistant opens renders
# EMPTY while routing, dashboard id and filter are all correct. It is set in
# docker-compose.override.yml; `docker compose restart` does NOT re-read env, so if this
# prints nothing, run `docker compose up -d api` and re-check. Arkime acts are immune
# (they default to all-time), so a green Arkime rehearsal does NOT clear the dashboards.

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
| **Browser tab T2** | 🔁 Operator dashboard, deep-linked: `https://172.18.0.25/dashboards/app/dashboards#/view/malcolm-ai-telemetry-operator-dashboard` (Langfuse dropped 2026-07-14; must be imported first — see Act 6.0) | Act 6 |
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

> 🆕 **PRIMARY QUERY CHANGED 2026-07-20 — do not use `lateral movement detections`.**
> Rehearsed 3 runs: it routed to **Connections**, then **Overview**, then **Security
> Overview** — and never to the "Lateral Movement Detections" dashboard this act's
> narration promised. Narrating the old line would have you naming a dashboard the
> browser is not showing. Appendix B's "3/3 deterministic" label for it was false and has
> been corrected.

**Actions:**

1. Clear the input box.
2. Type: `open arkime sessions for source ip 10.0.0.1`
3. Press Enter.
4. Wait — the widget shows an `arkime:open` response card, then auto-navigates to Arkime
   with the expression `ip.src == 10.0.0.1` applied.
5. Pause on the destination, and let the expression in the Arkime search bar be readable.

> ✅ **Why this one:** measured **10/10** on 2026-07-20 — the most stable query on this
> stack — and it demonstrates *two* things at once: routing, and the deterministic
> ECS→Arkime parameter translation. The old query only demonstrated routing.

**Say:**

> A SOC analyst types "open arkime sessions for source ip ten-oh-oh-one". The LLM picks a routing-shortcut from the seven UI-level tools — `arkime:open` — and emits an ECS-style field name, `source.ip`. It does *not* write the query. Deterministic Python in `field_mappings.py` translates that to Arkime's native `ip.src` and builds the URL. LLM picks the action, Python builds the artifact — which is why a small local model is safe in front of a query language it doesn't reliably know.

**Recovery if model flakes:** click into the input again and try one of these, all measured 3/3 on 2026-07-20: `open the DNS dashboard` (most stable dashboard query), `show me the SSH dashboard`, `suricata alerts`. 🆕 **`who owns 10.50.1.10` (netbox:search) is USABLE AGAIN** — NetBox was re-enabled 2026-07-20 (`NETBOX_MODE=local`, nginx `/netbox/*` route restored), so it routes correctly *and* navigates instead of 404ing. (That config lives in the deployed, gitignored config on rlyeh — if you rebuild elsewhere with `NETBOX_MODE=disabled` it 404s again; re-enable via reconfigure + restart.)

### 2.3 Slash commands (~45 s)

**Window:** T1.

**Actions:**

1. Navigate back to `https://172.18.0.25/`.
2. Open the widget. Click the input.
3. Type `/` — the autocomplete dropdown shows the slash commands. Hold for a beat.
   🆕 **There are now SIX** (was five): `/search /open /filter /pivot /export` **plus the new
   `/discover`**. (Derived from the config tree — 6 glob-loaded YAMLs in `config/commands/`, no
   exclusion filter; the on-camera dropdown count was not separately re-rehearsed, so glance at it
   before you narrate a number.)
4. Clear and type `/open dns`. Press Enter. Widget auto-navigates to the DNS dashboard.
   ✅ Verified 3/3 on 2026-07-20.
5. Wait ~3 s for the dashboard to render.
6. 🆕 **(Optional new beat) Semantic dashboard search — `/discover`, distinct from `/open`.** Clear
   the input and type `/discover what dashboards cover DNS`. Press Enter. Unlike `/open` (which
   *navigates* to one named dashboard), `/discover` returns an **inline ranked list** of matching
   dashboards as clickable links — a RAG retrieval over the dashboard corpus. LIVE-VERIFIED
   2026-07-20 → returns **5** dashboards. This is also the one path that seeds the Agent Introspection
   telemetry (see Act 6.2b), so running a couple here doubles as prep for Act 6.
7. **Without navigating away**, click the floating FAB on the dashboard page (the widget is on every Malcolm page).
8. 🔁 🆕 **`/filter last N` now WORKS — but it is model-dependent on the time VALUE.** The prior
   "structural no-op" was a real plumbing bug and it is **fixed** (2026-07-20, `5b00aea8` +
   `294c4983`): the model emits the range under `time_range_from` (or packs it into a filter field),
   and the code now reads **both** shapes via `translators.times_of` / `lift_time_from_filters` and
   feeds the dashboard time picker. **What is NOT guaranteed is the value the model extracts:** in a
   short test "filter on the last 6 years" resolved to `now-6y` 6/6 *after* a prompt hint was added
   (`cd72e7db`), but earlier runs produced `now-2y` / `now-1d` — the same class of variability as
   routing. So: the range now *applies* (the picker changes on camera), but rehearse the exact phrase
   and confirm the picker shows the window you narrate before you record. If it lands wrong, re-run or
   fall back to a second `/open`.

**Say:**

> Six slash commands defined as YAML in config/commands/ — the newest, `/discover`, does semantic dashboard retrieval. They're verb hints to the LLM, not deterministic code paths — the LLM still owns routing.

### 2.4 Context-aware routing — **NOT COVERED HERE**

> Deliberately omitted from this condensed manual for time; it is **Act 2.4 in
> `demo-script.md`**. The number is held open so **every act number below means
> the same thing in both documents** — this file previously numbered HITL as 2.4,
> which silently disagreed with the script's 2.5 and is exactly the kind of
> mismatch that derails a live recording.

### 2.5 HITL `/confirm` flow (~75 s) — **headline**

**Window:** Terminal P1.

> 🆕 **QUERY CHANGED 2026-07-20 — use `export the pcap for traffic from 10.0.0.1`.**
> The old `export pcap for community id 1:abc==` now hits a **safety refusal** roughly 1
> run in 3. The refusal is correct: `b38e4f35` made unconstrained exports fail closed,
> because an unconstrained expression with `date=-1` means the entire capture across all
> time — and since M4 made dispatch work, that call would genuinely execute. But a
> refusal is not the shot this act wants.
>
> **MEASURED 2026-07-20 at tip `b38e4f35`, 12 consecutive runs of the narrower query:**
> routes to `arkime:export` **12/12**; filter survives and the export executes
> **11/12**; widens to match-all and **refuses safely 1/12**. Pre-fix the same query was
> **13/20 (65%)** — so **65% → 92%**, with the residual failure now failing *safe*.
>
> ⚠️ **Expect roughly 1 take in 12 to show the refusal path.** Measured rate, not a
> hedge — do not read it as "reliable." Routing is 12/12, so you always reach the HITL
> pause; only the executor outcome varies. Keep the refusal narration ready (step 3
> below): it is a documented ~8% case, not a hypothetical.

**Actions** (paste each curl block, watch the response):

1. Fire the destructive request. The graph routes to `arkime:export_pcap` which is a destructive tool — it pauses at the `interrupt_before` HITL gate.
   ```bash
   curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/ask \
     -H 'Content-Type: application/json' \
     -d '{"query":"export the pcap for traffic from 10.0.0.1"}' | jq
   ```
   🔁 Highlight the `thread_id`, the **`paused_at`** field, and the proposed tool name +
   params. **Not `status`** — `status` reads `"resolved"`, not `"pending_confirmation"`;
   the pause is signalled by `paused_at` and `pending`. (Correction carried from
   `demo-script.md` Act 2.5.)

2. Capture the thread_id so we can resume it:
   ```bash
   TID=$(curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/ask \
     -H 'Content-Type: application/json' \
     -d '{"query":"export the pcap for traffic from 10.0.0.1"}' | jq -r .thread_id)
   echo "paused thread: $TID"
   ```

3. Resume with modifications — the operator gets to tweak params before approval:
   ```bash
   curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/confirm \
     -H 'Content-Type: application/json' \
     -d "{\"thread_id\":\"$TID\",\"approve\":true,\"modifications\":{\"date\":\"-2\"}}" | jq
   ```
   Highlight: the modifications got merged, and the audit trail records the decision.

   🆕 **And highlight the `tool_executor` row — this is what changed.** It now reads
   `{"outcome":"success","node_name":"tool_executor"}`: `arkime:export` was resolved to
   the registry's `arkime:export_pcap` and dispatched with the real filter
   (`{'expression': 'ip.src == 10.0.0.1'}`). On 2026-07-19 this row read
   `"outcome":"skipped"` and nothing ran. **Do not say "the resume returns the final
   answer"** — that was the pre-2026-07-19 claim and it is still not quite what the
   response shows; point at the executor row and the audit trail instead.

   ⚠️ **If the run refuses instead — the measured 1-in-12 case** — that is the
   fail-closed guard, not a bug. See `demo-script.md` Act 2.5 for scripted narration that
   turns it into a strong moment.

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
   🔁 **Do not hold expecting per-step goals/tools/summaries.** The `.steps[]` jq filter
   had nothing to select in the 2026-07-19 observation:
   ```json
   {"paused_at":"destructive_confirmation_required","pending":{},"thread_id":"workflow-133b93c32828"}
   ```
   The workflow enters the graph, plans, and **pauses at the same HITL gate** with a
   `workflow-` prefixed thread id. That shared pause semantic is what to point at.

   🆕 **Caveat 2026-07-20:** the reason given for this cut — "no step executes a tool
   (M4 defect)" — **no longer applies**; workflow steps can execute tools now. But a full
   multi-step workflow run **was not re-rehearsed** on this stack, so the response above
   is still the last thing anyone actually saw. **Rehearse before restoring per-step
   narration.** See `demo-script.md` Act 3.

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

> 🆕 **This act was "treat as cut" on 2026-07-19. It is no longer cut.** All three
> blockers were fixed on 2026-07-20: the launcher's stale `ai.mcp.*` module path
> (`f8c5a26a`), the fact that **nothing had ever started the servers** (`dfc99b98`), and
> the resulting silent degradation to 20 direct tools. The runtime registry now builds
> **34 tools** = 19 direct + `core:next_page` + **14 MCP**. The commands in steps 2–3
> above now resolve instead of raising `ModuleNotFoundError`.
>
> ⚠️ **Still unverified: an actual Claude Desktop / Cursor attach.** It should work; it
> was not tested. Rehearse it or don't claim it.

**Say:**

> Two MCP servers, two transports — stdio for external clients like Claude Desktop or Cursor, streamable-HTTP for the in-compose graph. One tool definition, three consumers: the widget, the agent's own selector, and external clients. Fourteen of the thirty-four tools this agent can call are themselves MCP tools.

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

### 6.0 🔗 Direct links to the observability surfaces (VERIFIED 2026-07-20)

All three resolve live on rlyeh @ `899d2554`. Two forms per link: through the
**carcossa tunnel** (`https://localhost:8443`) and **on-box / bridge**
(`https://172.18.0.25`). Both go through nginx Basic Auth.

| Surface | Link (tunnel form) | What it actually shows |
|---|---|---|
| **Operator dashboard** | `https://localhost:8443/dashboards/app/dashboards#/view/malcolm-ai-telemetry-operator-dashboard` | ✅ REAL DATA — ~188 requests telemetered today: routing nodes, safety mode, **HITL `user_decision`**, **`duration_ms` latency**. This is the one to demo. |
| **Agent Introspection dashboard** | `https://localhost:8443/dashboards/app/dashboards#/view/malcolm-ai-telemetry-introspection-dashboard` | 🆕 NOW DEMOABLE **once seeded** — run a few `/discover` queries first (see 6.2b) and the tier panels populate. A fresh stack starts EMPTY. Previously a hard DO-NOT-DEMO; that was fixed 2026-07-20 (`/discover` + `_EXECUTE_INLINE_TOOLS`, OQ-008 resolved). |
| **Trace Analytics (Span traces)** | `https://localhost:8443/dashboards/app/observability-traces#/traces` — OR the **Span traces ↗** link now on both AI dashboards (see 6.2c) — OR Menu (☰) → **Observability → Traces** | ✅ **3,137 spans** as of 2026-07-20; ~8–13 per request, `traceGroup: LangGraph`. Span index set to `malcolm_ai_traces-*`. The app path was taken from this OSD 3.5's own plugin bundle; **click-test the link once before recording** — if it lands off-target, the menu path always works. |
| **Raw fact table (fallback)** | Discover → index pattern `malcolm_ai_telemetry-*` | The underlying rows, if a panel misbehaves on camera. |

> ✅ **These dashboards auto-provision the standard Malcolm way — VERIFIED 2026-07-20.**
> They are committed at `dashboards/dashboards/malcolm-ai-telemetry-{operator,introspection}.json`,
> baked into the dashboards-helper image by `Dockerfiles/dashboards-helper.Dockerfile:56`
> (`ADD dashboards/dashboards /opt/dashboards`), and imported by `shared-object-creation.sh`
> on container start — it auto-converts the old-style `{objects:[]}` JSON to NDJSON, so no
> special format is needed. **Confirmed by deleting both and removing the import marker
> `/tmp/shared-objects-created`: the next 2-min cron re-imported them cleanly.**
>
> Two real gotchas, though:
> - **The import is gated to run once per container start** (else once/24h) via that marker
>   (`shared-object-creation.sh:348` — a `>= 86400s` interval check). So editing a bundle
>   does NOT hot-reload; you must restart dashboards-helper or delete the marker.
> - **The bundle is baked at image BUILD time.** A bundle added/changed in the tree needs
>   `docker compose build dashboards-helper` before a fresh stack will have it. The current
>   rlyeh image was built 2026-07-19 and DOES contain both.
>
> If they're ever missing (image predates the bundle, or you want an immediate refresh after
> editing one) — force it without a full restart, and re-point Trace Analytics:
>
> ```bash
> # on rlyeh, from the repo root
> C=31smart_malcolm-dashboards-helper-1
> docker exec $C rm -f /tmp/shared-objects-created     # drop the once-per-day gate
> # …then wait for the next */2 cron, OR import directly:
> for b in operator introspection; do
>   docker cp dashboards/dashboards/malcolm-ai-telemetry-$b.json $C:/tmp/ai-$b.json
>   docker exec $C sh -c "jq -c '.objects[]' /tmp/ai-$b.json > /tmp/ai-$b.ndjson && \
>     curl -s --config /var/local/curlrc/.opensearch.primary.curlrc \
>       -XPOST 'http://dashboards:5601/dashboards/api/saved_objects/_import?overwrite=true' \
>       -H 'osd-xsrf:true' --form file=@/tmp/ai-$b.ndjson"
> done
> # re-point Trace Analytics at the AI span index (also baked/auto-set on a fresh image)
> docker exec $C sh -c "curl -s --config /var/local/curlrc/.opensearch.primary.curlrc \
>   -XPOST 'http://dashboards:5601/dashboards/api/opensearch-dashboards/settings' \
>   -H 'osd-xsrf:true' -H 'Content-Type: application/json' \
>   -d '{\"changes\":{\"observability:traceAnalyticsSpanIndices\":\"malcolm_ai_traces-*\",\"observability:traceAnalyticsCustomModeDefault\":true}}'"
> ```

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
   > 🆕 **The "no tool results to show" cut is lifted** — tools execute now, and a run
   > that dispatches one produces a tool span with args and result. **But the query in
   > 6.1 (`show me the SSH dashboard`) is pure navigation and dispatches no tool**, so
   > its trace has no tool span. To show a tool-result payload, trace the **Act 2.5
   > export** run instead. `model_id` may still read null, because `router` and
   > `safety_gate` still emit `.stub` audit rows (`graph.py:107,112`).

**Say:**

> 🔁 Wired by `agent/tracing.py` — a **module**, not the `agent/tracing/` package this file used to cite. The exporter is `OpenSearchBulkSpanExporter` (`tracing.py:348`), a `_bulk` writer straight into `malcolm_ai_traces-000001`, the same cluster as Malcolm's own data. No extra infrastructure, nothing leaves the box. The bootstrap module idempotently registers the index template at api start when `AI_CHECKPOINT_BOOTSTRAP_ON_START=true`.

*(Langfuse is gone: the asgard wiring — `langfuse.dev.asgard.lan`, `OTEL_EXPORTER_OTLP_TRACES_CERTIFICATE`, the `extra_hosts` entry — was removed from code and compose on 2026-07-14. Only a dormant env-gated exporter function survives at `tracing.py:454`.)*

### 6.2b ✨ NEW — telemetry fact table + operator dashboard (recommended, ~60 s)

See `demo-script.md` Act 6.2 for full narration. Verified live 2026-07-20:
`malcolm_ai_telemetry-*` (752 rows), ISM policy `malcolm_ai_telemetry_ism`
registered. Grounding index holds 6,546 docs — **narrate that as a live cluster
count, not a curated corpus size.** The two saved dashboards were **NOT present
until imported out-of-band on 2026-07-20** (see the re-provision block in 6.0);
the earlier "both saved dashboards present" note was wrong — they render the
committed bundle only after an explicit import.

> 🆕 **The Agent Introspection tier panels are NOW DEMOABLE — but you must SEED them first.**
> Fixed 2026-07-20 (OQ-008 resolved). The structural gap is closed: there is now a routable
> grounding path — the new **`/discover`** command — plus an `_EXECUTE_INLINE_TOOLS` path in `/ask`
> that actually runs the grounding tool and drains its `tier_hit` row into the fact table. So to
> demo the tier panels:
>
> 1. In the widget, run a few `/discover` queries to seed `tier_hit` rows, e.g.:
>    - `/discover what dashboards cover DNS`  (LIVE-VERIFIED 2026-07-20 → executes grounding, returns
>      **5** dashboards)
>    - `/discover find dashboards about lateral movement`
> 2. Give the drain a few seconds, refresh the Agent Introspection dashboard, and the tier panels
>    ("Which tier answered", "Query volume over time" split by `tier_hit`) now show data. Verified
>    live: `malcolm_ai_telemetry-*` went **0 → 1** `tier_hit` rows after one `/discover`.
>
> ⚠️ **Honest caveat — a FRESH stack starts EMPTY.** `tier_hit` only accumulates as `/discover` (or
> other grounding-routed) traffic runs; the panels are not retroactive. If you rebuilt the stack,
> seed with a handful of `/discover` queries before this act or the panels will be blank on camera.
> (`tier_correct` stays null by design — that panel is unlabeled-live regardless.)
>
> ✅ **The Operator dashboard IS demo-worthy.** ~188 telemetered requests today with real
> routing, safety-mode, HITL `user_decision`, and `duration_ms` latency. Its "tool
> volume" panel shows the routing/stub nodes (`router.stub`, `safety_gate.stub`,
> `safety_single`, `tool_selector`) — plus, once you have run any `/discover` queries,
> a real executed-tool bucket for `grounding:search_dashboards` (the one tool `/ask` now
> runs inline and drains). It still does NOT show tools that ride the undrained `/confirm`
> path, e.g. `arkime:export_pcap`. Frame it as "every request's decision path and latency,"
> and note `/discover`'s grounding call is the one executed tool that also appears.

### 6.2c ✨ NEW — cross-linking + span traces (recommended, ~60 s)

**Window:** T2 (an AI telemetry dashboard). **Setup:** open the **Operator** dashboard and let it
load; if you did 6.2b, you've already seeded `tier_hit` rows.

Both AI telemetry dashboards now carry a **navigation bar at the top** (added 2026-07-20,
`dashboards/dashboards/malcolm-ai-telemetry-{operator,introspection}.json`) linking the sibling
dashboard and **Span traces**. Links open in a new tab.

**Actions:**

1. Point at the nav bar: **Malcolm AI · Telemetry** | Operator · Agent Introspection · **Span traces ↗**.
2. Click **Agent Introspection** → the sibling dashboard opens (new tab). One sentence: "same fact
   table, two lenses — operator-facing volume/latency here, agent-internal tier retrieval there."
3. Back on a dashboard, click **Span traces ↗** → OSD Trace Analytics, `traceGroup: LangGraph`,
   ~8–13 spans per request.
4. **The join — the payoff beat.** Every telemetry row carries a `traceId`. Show the pivot: in the
   fact table (Discover on `malcolm_ai_telemetry-*`, or the nav-bar note) copy a row's `traceId`,
   paste it into Trace Analytics' search → land on that exact request's span tree
   (`tool_executor` → `result_postprocessor` → `workflow_advance` under the `LangGraph` root).
   LIVE-VERIFIED 2026-07-20: a `/discover` row's `traceId` resolved to its **8-span** trace.

**Say:**

> Telemetry and tracing are joined by a real `traceId` — a row in the fact table links to the exact
> span tree of the request that produced it. No external tracing service; the spans live in Malcolm's
> own OpenSearch alongside the data.

> ⚠️ **Two honesty notes for this act.** (1) The linking is **dashboard-to-dashboard**, not per-row —
> clicking a specific chart bar does NOT open that row's trace; the `traceId` pivot in step 4 is
> manual (copy/paste). A per-row click-through drilldown is deliberately out of scope (OSD 3.5
> URL-drilldown wiring, unproven on camera). (2) The **Span traces ↗** URL was taken from the OSD
> plugin bundle but **not browser-verified** — click-test it before the take; the ☰ menu path is the
> safe fallback.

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

> 🔁 **Forty-three** model cards, sixty-one dashboard definitions, six commands, five workflows, per-adapter prompt hints — all auto-discovered by glob. Drop a YAML file, no code change. The tool manifest is the single source of truth for the seven UI-level tools the LLM picks from; adding a new tool is one YAML entry plus one translator function in `translators.py`.

*(Counts re-verified 2026-07-19: model cards **43** — "twenty-plus" was true but badly undersold; dashboards **61** ✅ exact; workflows 5 ✅; UI-level tools 7 ✅ plus an `unknown` sentinel. 🆕 **Commands are now 6, not 5** — `/discover` was added 2026-07-20 (`config/commands/discover.yml`, `grounding:search_dashboards`); verified as 6 glob-loaded YAMLs in the tree. 🆕 **The runtime execution registry ships 34 tools, not 20** — 19 direct `@tool`s + `core:next_page` + 14 MCP tools. The old figure of 20 was measured while the MCP servers were not running.)*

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
   🔁 **These numbers are stale — `tail -2` no longer returns them.** The
   `ollama-llama-3_1-8b` 10/14 and `anthropic-claude-haiku` 14/14 records are the **two
   oldest** rows in the file (2026-06-10). Current tail: `llama-3_1-8b-q8_0` 8/14 @ 690 ms
   (2026-07-09) and **`phi4-q4_K_M` 13/14 route, 13/14 param @ 929 ms** (2026-07-15).
   See `demo-script.md` Act 8.2, which also describes the calibrated merge gate — a
   better thing to show than a `tail`.

**Say:**

> Includes `test_hitl_resume.py` for the destructive-tool /confirm round-trip; `test_checkpoint_resume.py` for the OpenSearchSaver round-trip across process restart; `test_e2e_workflow.py` driving five real workflows through the graph; `test_fallback_routing.py` validating the defensive chain. The acceptance gate is the 14-query benchmark from ADR-007, and the default model clears it at 13 of 14 on both routing and parameters.

🆕 **Strongly recommended addition — see `demo-script.md` Act 8.1 for the full wording.**
Tell the M4 story here, **in the past tense**: fifteen hundred green tests never caught
that the executor was sync while every tool was async, because every one of them invoked
tools directly and bypassed the graph's dispatch path. It's fixed, and there's now an
acceptance test on the dispatch path itself. A seam that is always mocked under test is a
seam that is never tested. *(Past tense matters — the Act 2.5 footage in the same
recording visibly shows tools executing.)*

---

## Act 9 — Close (~45 s)

**Window:** Terminal P2 — back to the AI_BRANCH_OVERVIEW.md diagram, OR a static slide if you have one.

**Say:**

> Recap of what's now possible that wasn't:
> - Cross-process HITL pause/resume on destructive tools, backed by a real checkpointer.
> - Defensive routing with a configurable fallback chain — air-gapped first, cloud-opt-in via one YAML field.
> - Audit becomes a structural property of the graph, not a per-call discipline.
> - 🆕 MCP tool definitions in place — nine tools exposed to external clients, and fourteen MCP tools loaded into the agent's own execution registry. *(Do NOT claim a **verified external client attach** — that specific step is still untested. See `demo-script.md` Act 4.)*
> - 🆕 **And the agent actually executes those tools** — an approved destructive action resolves from the UI-level name to the service-level tool and dispatches for real, under the HITL gate.
> - 🔁 OpenTelemetry tracing into Malcolm's own OpenSearch — no external observability infrastructure, nothing leaves the box.
> - ✨ A telemetry fact table with an operator dashboard and a 90-day ISM retention policy aligned to Arkime's.
> - ✨ Retrieval grounding against Malcolm's own dashboard catalogue — hybrid BM25-plus-vector, degrading gracefully to BM25 air-gapped.
> - Plug-and-play YAML for models, dashboards, commands, workflows, prompts, and the tool manifest.
>
> 🆕 Branch `langchain-poc` @ `b38e4f35`, ADR-007, acceptance gate **13/14**, routing floor 0.87 PASS, **1,594 tests green**.

🆕 *Updated 2026-07-20. Was `22dc3e28` / 1,548 tests; M4 and the export-safety fixes added ~46 tests. **Add the known-gaps list from `demo-script.md` Act 9 — but note that list changed**: the two gaps the old close led with (sync executor "can't fetch data", and the `arkime:export` vs `arkime:export_pcap` name join) **both shipped as M4 and must NOT be read** — they would contradict the Act 2.5 footage. Lead instead with routing non-determinism, which is real and is the honest headline gap.*

---

## Appendix A — All curl one-liners in one place

For quick copy-paste during recording. Assumes `set -a; source demo/.env; set +a` has been run.

> ⚠️ **These `-u "$MALCOLM_USER:$MALCOLM_PASSWORD"` forms return 401 today** — verified
> 2026-07-19 against the rebuilt stack. Either refresh `demo/.env` first, or use the
> auth-free `docker exec` forms in **`demo-script.md` Appendix A**, every one of which
> was run successfully this session.

```bash
# /ask (intent classification + auto-navigate)
# 🆕 Best query: the FILTERED arkime form — 10/10 stable, and it also demonstrates the
#    ECS->Arkime translation. NEVER "open arkime" (misroutes ~5 times in 6).
curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/ask \
  -H 'Content-Type: application/json' \
  -d '{"query":"open arkime sessions for source ip 10.0.0.1","current_context":{"surface":""}}' | jq

# /ask destructive -> HITL pause
# 🆕 Use the CONSTRAINED phrasing. Measured 2026-07-20, 12 runs: routes 12/12,
#    exports 11/12, refuses safely 1/12. "export pcap for community id ..." refuses ~1 in 3.
curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/ask \
  -H 'Content-Type: application/json' \
  -d '{"query":"export the pcap for traffic from 10.0.0.1","current_context":{"surface":""}}' | jq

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
| Widget returns `unknown` for the act 2.2 / act 6 query | Swap to a more reliable query: `open arkime sessions for source ip 10.0.0.1` (**10/10**), `open the DNS dashboard`, `show me the SSH dashboard`, or `suricata alerts` (all 3/3 on 2026-07-20). 🆕 **`who owns 10.50.1.10` (netbox:search) is USABLE AGAIN** — NetBox re-enabled 2026-07-20 (`NETBOX_MODE=local`, nginx `/netbox/*` route restored); it routes fine *and* navigates now (was 404 under the old `NETBOX_MODE=disabled`). 🆕 **`lateral movement detections` still REMOVED** — the "3/3 deterministic" claim was false (three different dashboards in three runs). |
| 🆕 Query routes to the wrong dashboard | Re-run it — routing is non-deterministic sampling, not a broken build. If it misroutes twice, fall back to `open the DNS dashboard`. Do not ad-lib a rephrasing on camera. |
| 🆕 `/ask` returns a refusal on the Act 2.5 export | Working as designed — unconstrained PCAP exports fail closed (`b38e4f35`). **Measured 1/12 runs**, so expect it roughly one take in twelve. Narrate it as the guard working; see `demo-script.md` Act 2.5. Re-running is fine — 11/12 export cleanly. |
| Widget doesn't open when you click the FAB | Click slightly outside the centre — the FAB has a drag-detection threshold. Try once, give it a beat. Verify localStorage isn't stuck open. |
| 🔁 Trace not showing in OpenSearch *(was "Langfuse trace not showing" — Langfuse was dropped 2026-07-14)* | Hit refresh on the Trace Analytics / Discover list. New spans can take a few seconds to propagate. |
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
