# Manual API test commands — Malcolm AI endpoints

A hand-runnable checklist for exercising every AI API surface the way the chat
widget (and its tool-calling) drives it. Use this before a demo recording, or
to sanity-check a fresh deploy.

**Last verified live:** 2026-07-20 on rlyeh @ `langchain-poc 899d2554`.
Routing is **non-deterministic** — the same query can route differently run to
run (see the notes on each command). Numbers below are measured hit-rates, not
guarantees.

---

## How to run these

There are two vantage points. Pick based on what you're testing.

### A. Inside the api container (bypasses nginx / auth — tests the AI logic)

```bash
ssh rlyeh 'docker exec 31smart_malcolm-api-1 \
  curl -s -X POST http://localhost:5000/mapi/ai/v1/ask \
  -H "Content-Type: application/json" \
  -d "{\"query\":\"open arkime sessions for source ip 10.0.0.1\"}"'
```

This is what the sweeps in this doc used. It reaches the endpoint directly, so
it does NOT exercise nginx auth or the operator's identity — good for testing
routing and tool dispatch in isolation.

### B. Through the browser tunnel (the real path an operator hits)

Bring the tunnel up first (self-healing across VPN blips):

```bash
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 \
    -L 127.0.0.1:8443:172.18.0.25:443 rlyeh
```

Then from carcossa, with Basic-Auth credentials:

```bash
curl -sk -u '<user>:<pass>' -X POST \
  https://localhost:8443/mapi/ai/v1/ask \
  -H 'Content-Type: application/json' \
  -d '{"query":"open arkime sessions for source ip 10.0.0.1"}'
```

Use **B** for anything touching identity/auth (e.g. clicking an Arkime export
download link — nginx stamps *your* `x-forwarded-user`, not the service's).

> **⚠ Time-picker gotcha.** The loaded test PCAPs are captured **2021-03-01 →
> 2022-03-31**. The AI-generated Arkime/dashboard URLs carry `date=-1` (all
> time), so they show data. But if you browse a dashboard manually, set the
> time range to **Absolute 2021-03-01 → 2022-04-01** or everything looks empty.

Set a couple of shell vars to shorten the examples below:

```bash
API='docker exec 31smart_malcolm-api-1 curl -s'      # vantage A, run under: ssh rlyeh '...'
B=http://localhost:5000/mapi/ai/v1
```

---

## 1. Health / capability endpoints (GET, no side effects)

```bash
# Is AI enabled? What model, safety mode, is /execute on?
ssh rlyeh "$API $B/status"
# expect: {"ai_enabled":true,"default_model":"phi4-q4_K_M","enabled":true,
#          "execute_enabled":false,"safety_mode":"single"}

# The slash-command catalog the widget renders in its popup.
ssh rlyeh "$API $B/commands"
# expect: a JSON object with a "commands" list — now SIX: /search /open /filter /pivot
#         /export plus /discover (added 2026-07-20; semantic dashboard search via
#         grounding:search_dashboards).
```

---

## 2. Non-destructive intents via /ask (the common path)

These route, resolve, and return an `actions[].url` for the widget to navigate
to. **None of them pause** — they are read/navigate operations. Verify the
`intent` is right and the filter/target survived into the URL.

```bash
# --- arkime:open — search sessions with a filter ---
# ✅ VERIFIED 10/10 stable, filter survives. The strongest demo query.
ssh rlyeh "$API -X POST $B/ask -H 'Content-Type: application/json' \
  -d '{\"query\":\"open arkime sessions for source ip 10.0.0.1\"}'"
# expect intent=arkime:open, url .../sessions?expression=ip.src == 10.0.0.1

# --- netbox:search — asset / ownership lookup ---
# ✅ ROUTING 3/3 stable, ✅ and the URL now NAVIGATES (NetBox re-enabled 2026-07-20).
ssh rlyeh "$API -X POST $B/ask -H 'Content-Type: application/json' \
  -d '{\"query\":\"who owns 10.50.1.10\"}'"
# expect intent=netbox:search, url /netbox/search/?q=10.50.1.10
# ✅ NETBOX_MODE=local on this stack now: the nginx /netbox route is restored, so the browser
#    resolves the destination instead of 404ing. (Earlier this doc noted NETBOX_MODE=disabled —
#    that was true before the 2026-07-20 re-enable.) NETBOX_MODE lives in the deployed, gitignored
#    config on rlyeh (not the repo). If you redeploy elsewhere with NETBOX_MODE=disabled, the tool
#    still routes but the browser 404s again (nginx_netbox_location_rt.conf empty → static miss);
#    re-enable via reconfigure + restart. The NetBox API the AI tools call works either way
#    (container + token).

# --- opensearch_dashboards:open — open a named dashboard ---
# ✅ VERIFIED 3/3 stable for a NAMED dashboard.
ssh rlyeh "$API -X POST $B/ask -H 'Content-Type: application/json' \
  -d '{\"query\":\"open the DNS dashboard\"}'"
# expect intent=opensearch_dashboards:open, url /dashboards/app/dashboards#/view/<uuid>
# Good stable variants: "open the Suricata Alerts dashboard",
#                        "show me the SSH dashboard", "suricata alerts", "/open dns"

# --- a search phrasing (also routes to a dashboard open in practice) ---
ssh rlyeh "$API -X POST $B/ask -H 'Content-Type: application/json' \
  -d '{\"query\":\"search for DNS traffic\"}'"

# --- /discover — semantic dashboard search (grounding, NEW 2026-07-20) ---
# 🆕 Unlike the others this does NOT return a nav URL — it EXECUTES a grounding tool
#    inline and returns a ranked `results` list of dashboards. It is the one routable
#    path that dispatches a grounding tool, so it is what populates `tier_hit` in
#    malcolm_ai_telemetry-* (feeds the Agent Introspection dashboard). LIVE-VERIFIED
#    2026-07-20: returns 5 dashboards; tier_hit rows in the fact table went 0 -> 1.
ssh rlyeh "$API -X POST $B/ask -H 'Content-Type: application/json' \
  -d '{\"query\":\"/discover what dashboards cover DNS\"}'"
# expect intent=grounding:search_dashboards, results:[...ranked dashboards...]
```

### Known non-deterministic / weak spots (test but don't rely on for a take)

```bash
# ⚠ Routes to a DIFFERENT dashboard on different runs (saw Connections /
#   Overview / Security Overview across 3 runs). NOT "the Lateral Movement
#   dashboard". If demoing this, rehearse the exact take you record.
ssh rlyeh "$API -X POST $B/ask -H 'Content-Type: application/json' \
  -d '{\"query\":\"lateral movement detections\"}'"

# 🆕 /filter with a relative time range now APPLIES (fixed 2026-07-20, `5b00aea8` +
#   `294c4983`): the code reads both the `time_range_from` shape and a range packed
#   INTO a filter field (`translators.times_of` / `lift_time_from_filters`), so the
#   dashboard time picker actually changes. CAVEAT: the VALUE the model extracts is
#   model-dependent — "last 6 years" hit `now-6y` 6/6 in a short test after a prompt
#   hint (`cd72e7db`) but earlier gave `now-2y`/`now-1d`. Plumbing is fixed; accuracy
#   is only as good as the model. Rehearse the exact phrase; verify the picker.
ssh rlyeh "$API -X POST $B/ask -H 'Content-Type: application/json' \
  -d '{\"query\":\"filter to the last 7 days\"}'"

# ⚠ strelka:open has no navigation branch — returns type:info,
#   "no navigation available". Avoid Strelka ad-libs on camera.
ssh rlyeh "$API -X POST $B/ask -H 'Content-Type: application/json' \
  -d '{\"query\":\"show me files in strelka from 10.0.0.1\"}'"
```

---

## 3. Destructive intent → HITL pause → /confirm (the headline flow)

Two tools are `destructive: true` and require explicit approval:
**`arkime:export`** and **`arkime:hunt_create`**. `/ask` pauses BEFORE running
them and returns `paused_at:"destructive_confirmation_required"` + a `pending`
envelope + its own `thread_id`. Nothing runs until you POST that thread_id to
`/confirm`.

```bash
# Step 1 — ask. Capture the thread_id from the response.
ssh rlyeh "$API -X POST $B/ask -H 'Content-Type: application/json' \
  -d '{\"query\":\"export the pcap for traffic from 10.0.0.1\"}'"
# expect: intent=arkime:export, paused_at=destructive_confirmation_required,
#         pending.tool=arkime:export, thread_id=ask-XXXXXXXX
# ✅ filter survives 11/12 runs; 1/12 the model emits no filter and the tool
#    REFUSES (see below) rather than exporting everything.

# Step 2a — APPROVE (use the thread_id from step 1):
TID=ask-XXXXXXXX
ssh rlyeh "$API -X POST $B/confirm -H 'Content-Type: application/json' \
  -d '{\"thread_id\":\"$TID\",\"approve\":true}'"
# expect success: the last tool message carries
#   {"url":"/arkime/api/sessions/pcap?expression=ip.src == 10.0.0.1&date=-1",
#    "note":"Open the URL to download the matching PCAP from Arkime."}
# The tool returns a LINK, it does not stream the file. Open the URL (via the
# browser tunnel, vantage B) to actually download the pcap.

# Step 2b — or DENY (fresh /ask first; a thread can only be resolved once):
ssh rlyeh "$API -X POST $B/confirm -H 'Content-Type: application/json' \
  -d '{\"thread_id\":\"$TID\",\"approve\":false}'"
# expect: the tool does NOT run.

# Step 3 — 409 on double-resolve. Re-POST the SAME thread_id after resolving:
ssh rlyeh "$API -X POST $B/confirm -H 'Content-Type: application/json' \
  -d '{\"thread_id\":\"$TID\",\"approve\":true}'"
# expect: HTTP 409, {"error":"already_resolved",...}
```

### The fail-closed safety property (worth demoing deliberately)

`arkime:export_pcap` sends `date=-1`, so an unconstrained expression would dump
the ENTIRE capture. If no filter can be derived, the tool **refuses** instead
of exporting everything. To force it, use a phrasing the model tends to leave
filterless:

```bash
# ~1 in 3 runs of this phrasing yields no filter -> refusal on approve.
ssh rlyeh "$API -X POST $B/ask -H 'Content-Type: application/json' \
  -d '{\"query\":\"export pcap for community id 1:abc==\"}'"
# then approve; on the filterless runs the tool message is:
#   {"refused":true,"error":"Refusing unconstrained PCAP export: ..."}
# In the widget this renders as "Not run — ...", distinct from a tool error.
```

---

## 4. /workflow — multi-step investigation (POST)

Runs a named multi-step workflow to completion (or to a HITL pause on a
destructive step). Same graph, same audit trail as /ask.

```bash
ssh rlyeh "$API -X POST $B/workflow -H 'Content-Type: application/json' \
  -d '{\"query\":\"investigate alerts for 10.0.0.1\",\"workflow_id\":\"alert_triage\"}'"
# ✅ VERIFIED 2026-07-20: this workflow's first step is a DESTRUCTIVE tool, so
#    it does NOT run to completion — it returns {paused_at, pending, thread_id}
#    exactly like a destructive /ask. Resume it the same way, via /confirm with
#    the returned thread_id. A workflow whose steps are all non-destructive
#    returns the completed result (audit_trail + investigation) instead.
# ⚠ Workflows were re-scoped in the demo docs — do not promise multi-step
#   results with real data until re-rehearsed. Test the shape, verify the
#   steps ran, don't assume the content.
```

---

## 5. /execute — direct named-tool call (POST, gated OFF)

Bypasses routing and the LLM: names a registry tool and its params directly.
**Gated by `AI_EXECUTE_ENABLED`, which is `false` on this stack.**

```bash
# Gate check — with the gate off this must be refused, not silently run:
ssh rlyeh "$API -o /dev/null -w 'HTTP %{http_code}\n' -X POST $B/execute \
  -H 'Content-Type: application/json' \
  -d '{\"tool\":\"opensearch:search\",\"params\":{\"query\":\"*\"}}'"
# expect: HTTP 403  (✅ verified 2026-07-20)
```

To actually test `/execute`, an operator must set `AI_EXECUTE_ENABLED=true` and
recreate the api container (`docker compose up -d api` — NOT `restart`, which
does not re-read env). **Revert it afterwards.** When enabled, `/execute` still
honors the HITL interrupt for destructive tools. 🆕 **Update 2026-07-20:**
`grounding:search_dashboards` IS now in the routing vocabulary — reachable via the
new `/discover` command (`/ask` runs it inline; see §2). `grounding:get_dashboard_detail`
is still NOT routable, so `/execute` remains the only route-level way to reach that one.

---

## Coverage map — which endpoint exercises what

| Endpoint | Method | Exercises | Gated? |
|---|---|---|---|
| `/status` | GET | enablement, model, safety mode | no |
| `/commands` | GET | slash-command catalog | no |
| `/ask` | POST | routing → tool dispatch → nav action (+ HITL pause) | no |
| `/confirm` | POST | HITL approve/deny, 409 double-resolve, destructive exec | no |
| `/workflow` | POST | multi-step investigation | no |
| `/execute` | POST | direct named-tool call, all 34 registry tools | `AI_EXECUTE_ENABLED` |

## What is NOT covered here

- **Backend auth at execution time.** Arkime tools now send an identity header
  (`ARKIME_FORWARDED_USER`); see [[open-questions/OQ-007]] for the trust
  boundary. NetBox uses `NETBOX_TOKEN`, Malcolm-API needs none internally.
- **MCP tool dispatch** — the 14 MCP tools compose through the same audit +
  paginate stack but are not verified by the acceptance gate (needs a live MCP
  server; they are up on this stack but untested end-to-end via a tool call).
- **The datastore write path** in `elasticsearch-remote` mode (hardwired to
  `opensearchpy`; documented limitation).
