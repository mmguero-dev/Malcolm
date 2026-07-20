---
title: "M3 Phase-3 Runbook: live-cluster verification of the telemetry story"
type: note
permalink: prop-grounding-0709/planning/m3-observe/phase-3-runbook
tags: [runbook, phase-3, milestone-3, telemetry]
---

# M3 Phase-3 Runbook — the live parts a hermetic test cannot prove

**Issue:** M3-I2-05 (acceptance gate, close of milestone M3).
**Companion test:** `api/project/ai/tests/test_telemetry_p5_acceptance_gate.py` (hermetic).

This runbook is the other half of the M3-I2-05 gate. The pytest asserts every
property that can be checked *without* a cluster; this document lists the five
checks that **structurally cannot** be made hermetically ([[feedback_hermetic_test_blind_spots]])
— a seam always injected under test is never tested, a strict index that never
runs never rejects, and an exit-0 import is not evidence a bundle landed. **A
green suite is necessary, not sufficient.** Run these on the live rlyeh stack
before declaring M3 closed.

Every prior Phase-3 pass in this initiative has caught something (a fabricated
24 GiB class budget; a CLI that never wired `telemetry_fn`). Treat these as
defect-finding, not ceremony.

## Prerequisites

- **⚠️ dashboards-helper image rebuild.** The two bundles are baked into the
  image at build time — `Dockerfiles/dashboards-helper.Dockerfile:56`
  (`ADD dashboards/dashboards /opt/dashboards`). A running stack imports
  whatever is baked in; editing the committed JSON on disk does **nothing**
  until the image is rebuilt. Sequence this with the dashboards-helper rebuild
  already tracked as a live carryover in [[project_langgraph_migration]].
- Live Malcolm stack on rlyeh, reached the usual way (`ssh -L 8443 → rlyeh
  bridge 172.18.0.25:443`; runbook `docs/ai-integration/DEV_STACK.md`). If
  `/ask` returns `intent=unknown`, check the ollama socat relay first
  ([[feedback_ollama_socat_relay]]).
- Shell inside (or `docker compose exec` into) the `api` container for the
  bootstrap step; shell inside the `dashboards-helper` container for the import
  step. `OPENSEARCH_URL` / auth resolve from the container's runtime config.

Set once (adjust to the stack's values):

```
OS=https://opensearch:9200          # OpenSearch, from inside the compose net
DB=http://dashboards-helper:5601     # OpenSearch Dashboards
PFX=malcolm_ai_telemetry             # AI_TELEMETRY_INDEX_PREFIX default
```

---

## LIVE-1 — `bootstrap.main()` registers template + write-alias + ISM policy, idempotently

*Why not hermetic:* the tests patch `_build_client`, so `main()` never speaks to
a real cluster; a real PUT can be rejected by a server-side validator the fake
never runs.

1. Run the checkpoint bootstrap in the `api` container (the same entrypoint that
   runs at container start; `python -m project.ai.agent.checkpoint.bootstrap`).
   Expect `rc == 0`.
2. Verify the three registrations landed:
   ```
   curl -sk "$OS/_index_template/$PFX"           | jq '.index_templates[0].name'
   curl -sk "$OS/_alias/$PFX"                     | jq 'keys'          # -> ["malcolm_ai_telemetry-000001"]
   curl -sk "$OS/$PFX-000001/_alias/$PFX"         | jq '.[].aliases["'"$PFX"'"].is_write_index'   # -> true
   curl -sk "$OS/_plugins/_ism/policies/${PFX}_ism" | jq '.policy.policy_id'   # -> malcolm_ai_telemetry_ism
   ```
   Confirm the `-000001` index carries
   `index.plugins.index_state_management.rollover_alias == "$PFX"`:
   ```
   curl -sk "$OS/$PFX-000001/_settings" | jq '.[].settings.index.plugins.index_state_management.rollover_alias'
   ```
3. **Idempotency:** run bootstrap a **second** time. Expect `rc == 0` again, no
   duplicate policy, the ISM re-PUT 409 swallowed (the hermetic test models this;
   here confirm the real server returns the 409 the fake asserts, and that
   `add_policy` re-attach is benign).

## LIVE-2 — a real drain writes a doc the `dynamic:strict` index ACCEPTS

*Why not hermetic:* `dynamic:strict` rejects unmapped fields **at index time**;
with no cluster there is nothing to reject. The drain also cannot raise (it
swallows a strict rejection into a logged `{"status":"error"}`), so a rejection
is invisible unless a live index is watched.

1. Drive one real graph invocation that produces an audit trail — e.g. `/ask`
   with a grounding query (`docs/ai-integration/DEV_STACK.md` for the tunnelled
   endpoint). This exercises the `routes.py` `_drain_telemetry` wiring (M3-I1-06)
   → `DrainContext.query_hash` (M3-I2-01) → `drain_audit_trail`.
2. Confirm rows landed and were **accepted**, not silently rejected:
   ```
   curl -sk "$OS/$PFX-*/_refresh"
   curl -sk "$OS/$PFX-*/_count" | jq .count            # > 0
   curl -sk "$OS/$PFX-*/_search?size=1" | jq '.hits.hits[0]._source | {query_hash, params_redacted, event_type, tool_name}'
   ```
3. **Grep the container logs for `telemetry drain: ... doc(s) rejected`** — a
   strict rejection surfaces there and *only* there (drain never raises). Any
   hit is a real mapping/producer drift and a Phase-3 defect.
4. **PII spot-check on the live doc:** the `query_hash` is a 64-char hex digest;
   the raw query text appears in **no** `_source` field, and any sensitive
   top-level param reads `<redacted>`. (Nested secrets are the disclosed D2 hole
   — pinned as a strict xfail in `test_telemetry_drain.py`, out of M3 scope.)

## LIVE-3 — BOTH bundles actually LAND (load-bearing)

*Why not hermetic, and why this is the load-bearing check:* `shared-object-creation.sh`
imports a dashboard **only if** the file's `.updated_at` beats the installed
object's (`:585`); a stale/missing timestamp is **silently skipped** — the
import "succeeds" (exit 0) and nothing appears ([[feedback_hermetic_test_blind_spots]]
species 1). An exit-0 import is therefore **not** evidence. The only proof is to
query the saved object back.

1. After the image rebuild, let the `dashboards-helper` import run at container
   start (or re-run `shared-object-creation.sh`). It globs `*.ndjson`
   (`:594`) — the two old-style JSON bundles are converted to ndjson at runtime
   (`:224-225`) — and POSTs to `/api/saved_objects/_import?overwrite=true`
   (`:590`).
2. **Query each object back** — this, not the import exit code, is the check:
   ```
   curl -sk "$DB/api/saved_objects/dashboard/malcolm-ai-telemetry-operator-dashboard"       | jq '.id, .updated_at'
   curl -sk "$DB/api/saved_objects/dashboard/malcolm-ai-telemetry-introspection-dashboard"  | jq '.id, .updated_at'
   curl -sk "$DB/api/saved_objects/index-pattern/malcolm-ai-telemetry-index-pattern"        | jq '.id, .attributes.title'
   ```
   Expect all three to resolve (HTTP 200, matching ids); the index-pattern
   title is `malcolm_ai_telemetry-*` (underscore). Both bundles ship the **same**
   index-pattern id — the second import is an idempotent `overwrite=true` no-op,
   never a conflict (the gate pins byte-identity hermetically).
3. If a dashboard is **absent** despite an exit-0 import, the `.updated_at` gate
   skipped it — bump `UPDATED_AT` in the generator, regenerate, rebuild, retry.

## LIVE-4 — ISM rollover → delete transitions on a short window

*Why not hermetic:* ISM transitions are poll-interval-driven server-side state
machine steps; no fake advances them.

1. Bootstrap a **smoke prefix** so production data is untouched, with a tiny
   retention: set `AI_TELEMETRY_INDEX_PREFIX=smoke_telemetry` and
   `AI_TELEMETRY_RETENTION_DAYS` to a short value (the env override is the
   supported knob — do **not** hand-edit the policy JSON), and shorten the ISM
   poll interval on the cluster for the test.
2. Force a rollover (`POST $OS/smoke_telemetry/_rollover`) or write past the
   `~1d`/`~10gb` `hot` threshold; write a doc dated older than the retention
   window.
3. Watch the managed index walk `hot → delete` and the old index disappear:
   ```
   curl -sk "$OS/_plugins/_ism/explain/smoke_telemetry-*" | jq '.[] | {index, state: .state.name, action: .action.name}'
   ```
   Expect the aged index to reach `delete` and be removed. Tear down the smoke
   prefix (delete the smoke indices + policy) afterward.

## LIVE-5 — dashboards render against a populated index

*Why not hermetic:* rendering is an OpenSearch Dashboards concern; the JSON
being structurally valid does not prove a panel populates.

1. With rows present (LIVE-2) and the bundles landed (LIVE-3), open both
   dashboards in the tunnelled Dashboards UI:
   - **Malcolm AI — Telemetry (Operator):** tool-volume, HITL-override,
     error-stalls, latency-by-model, and the activity timeline populate (not
     "No results found").
   - **Malcolm AI — Telemetry (Agent Introspection):** repeat-queries by
     `query_hash`, tier-hit, tier-correctness, and the query-volume timeline
     populate.
2. Confirm the default `now-30d` window shows data (it aligns with the ISM
   retention band by design) and that no panel errors on an unknown field —
   the hermetic gate pins the panel-field union against the mapping, but a
   live render is the proof the field is also *aggregatable* as advertised.

---

## Sign-off

Record the outcome (pass / defects found) in the M3-I2 iteration doc's
execution-outcomes section, matching the R1/R2 precedent. If any live check
fails where the hermetic gate passed, that gap is itself the finding — capture
it in [[feedback_hermetic_test_blind_spots]] as a new species.

---

## ~~⚠️ PHASE-3 ADDENDUM (2026-07-17)~~ — ✅ SUPERSEDED 2026-07-20: THE DEFECT IS FIXED

> **STATUS: RESOLVED. Do not act on this addendum — it is retained as the diagnostic record
> only.** The substrate defect described below was fixed on **2026-07-20** by
> `prop-langgraph-0513/M4-I1` and **live-verified on rlyeh**:
>
> - `ecbddbef` — `fix(langgraph): M4-I1-01..04,06 — tool_executor could not execute ANY tool`
> - `581ac14f` — `test(langgraph): M4-I1-05 — acceptance gate for async tool dispatch`
>
> **What this tree gets, measured (not inferred):** `tier_hit` **populates**. Measured through
> the real registry with real grounding retrieval:
> `{"outcome":"success","node_name":"tool_executor","tier_hit":"1","duration_ms":1037}`
> (3 results, hybrid retrieval). **The OQ-007 runtime mirror is CLOSED** — the thing this
> addendum recorded as *structurally impossible* now happens. A1's two grounding retrieval
> `@tool`s are **reachable at agent runtime**.
>
> `581ac14f`'s gate case (e) is the standing regression guard: it drives a **real** grounding
> tool through the **compiled** graph via `graph.ainvoke(...)` and asserts `tier_hit` lands in
> `result_summary` — i.e. it honors this addendum's own instruction that the acceptance test
> must dispatch through the graph rather than via `.func`/`.coroutine`. The fix was
> mutation-verified: reverting `await bound.ainvoke` → `bound.invoke` reproduces the original
> `NotImplementedError` on exactly that case.
>
> **⚠️ One correction to the diagnosis below.** The addendum's account of the *async* half is
> accurate. But the root cause was **not single** — a **second, independent** defect had to be
> fixed for any tool to run: `ToolManifest.resolve()` (the `manifest.yml` `service_tool:` field
> that bridges the LLM's UI-level tool vocabulary — `arkime:export`, `netbox:search` — to the
> audited registry's `@tool` names — `arkime:export_pcap`, `netbox:lookup_device`) **had ZERO
> callers repo-wide**, so every name the LLM can emit missed the registry and degraded to
> `outcome=skipped, tool not in audited registry`. A third: `_tool_executor` called the sync
> `build_all_tools`, which refuses to run inside a live event loop and silently degraded the
> registry from 34 tools to 20 (dropping all MCP tools). See `ecbddbef` for all three.

Chasing why `tier_hit` stayed null (LIVE-5) surfaced a defect **outside M3's scope that
blocks M3's signal and A1's runtime deliverable**. Recorded here because the runbook is
where the next live-verifier will look.

**Finding: `tool_executor` cannot execute ANY tool. All 19 `@tool`s are async-only; the
executor is sync.**

- Every `@tool` in `agent/tools.py` is `async def` — **19 of 19**, zero sync tools
  (the three bare `def`s are helpers: `_netbox_headers`, `_netbox_auth`, `build_direct_tools`).
- `_tool_executor` is a **sync** `def` (`agent/graph.py:269`) and dispatches with
  `bound.invoke(envelope, config=config)` (`graph.py:458`). The whole graph is driven
  synchronously — `graph.invoke(...)` at `routes.py:351,687,987,1028,1340`. **No `ainvoke`
  path exists anywhere in `graph.py`.**
- LangChain's `StructuredTool` over an async-only function **refuses sync invocation**.

**Measured live, in-container:**

```
grounding:search_dashboards  .func      -> None      (async tools store .coroutine)
                             .coroutine -> present
                             .ainvoke() -> {'count': 2, 'tier_hit': '1', 'retrieval_mode': 'hybrid'}   ✅
                             .invoke()  -> NotImplementedError: StructuredTool does not
                                           support sync invocation.                       ❌
```

Reproduced end-to-end via `/execute` (temporarily enabling `AI_EXECUTE_ENABLED`, reverted
after): `grounding:search_dashboards` → `{"error":"StructuredTool does not support sync
invocation."}`, and **`malcolm_api:list_fields` — a long-shipped, non-M3 tool — fails
identically**, so this is **not** grounding-specific and **not** introduced by M1-I2 or M3.

**Why it stayed latent (three masks, all removed by this test):**
1. `AI_EXECUTE_ENABLED` defaults to **false**, so `/execute` is off in normal operation.
2. `/ask` **never reaches** `tool_executor` — static `interrupt_before=["tool_executor"]`
   (`graph.py:15`, the OQ-3 resolution) pauses first, and `/ask` deliberately abandons the
   thread there (`routes.py:386-389`).
3. Hermetic tests call tools via `.func(...)`/direct coroutines rather than through the
   graph's sync dispatch — [[feedback_hermetic_test_blind_spots]] species 1 again: the
   composed production path was never executed.

**Consequences (~~as recorded 2026-07-17~~ — ALL REVERSED 2026-07-20, see the banner above):**
- ~~**`tier_hit` can never populate**~~ — **it populates.** Live-verified 2026-07-20:
  `tier_hit:"1"` reached the drain through the compiled graph. The **OQ-007 runtime mirror**
  is **CLOSED**.
- ~~**A1's two grounding retrieval `@tool`s are unreachable at agent runtime.**~~ — **they are
  reachable**, and one of them is the subject of `581ac14f`'s standing gate case (e).
- ~~The introspection dashboard's tier panels stay empty for the same reason.~~ — the blocker
  is removed; the tier panels populate once agent-path traffic accumulates. **Panel render on
  populated tier data is not itself re-verified** — that remains a live-render follow-up, but
  it is now a data-volume question, not a structural one.

**~~Fix shape (NOT done~~ — ✅ DONE 2026-07-20 in `ecbddbef` + `581ac14f`; the shape below was
predicted correctly, and the executed fix additionally covered the `service_tool` translation
and the `abuild_all_tools` registry degradation, neither of which this prediction anticipated):** make
`_tool_executor` `async def` + `await bound.ainvoke(...)`, and drive the graph with
`graph.ainvoke(...)` at the five `routes.py` callsites (LangGraph supports async nodes).
Requires care around the sync `_run_async` helper, the HITL `Command(resume=...)` path, and
the `interrupt_before` semantics. **The acceptance test must dispatch a real async tool
THROUGH the graph** — not via `.func`/`.coroutine` — or it will re-create the exact blind
spot that hid this.

### ✅ Scoped as a langgraph-0513 milestone (2026-07-17) → ✅ **EXECUTED AND LIVE-VERIFIED (2026-07-20)**

**Outcome:** the milestone landed as `ecbddbef` (fix, issues 01–04 + 06) and `581ac14f`
(acceptance gate, issue 05). Suite `api/project/ai/tests/` = **1566 passed / 18 skipped /
1 xfailed** (from 1548/18/1). The fix converted the graph drivers to `ainvoke` at **more**
callsites than the plan listed — the 5 in `routes.py`, plus 2 in `mcp/malcolm_server.py` and
the eval + benchmark runners. **Nothing further is owed to this tree by that milestone.**

The fix is now planned, not just filed: **`prop-langgraph-0513/M4 — async-tool-execution`**,
1 iteration / 5 issues / ~2.5d →
`docs/ai-integration/prop-langgraph-0513-langgraph-migration/M4-async-tool-execution/iteration-1-async-tool-dispatch.md`
(status `ready`, unexecuted). It decomposes along the broken call chain — one issue per layer:
`paginate` coroutine twin → `audit_wrap` `coroutine=_awrapped` (literally option (a) named at
`audit.py:60-68`) → async `_tool_executor` → `ainvoke` at the five `routes.py` callsites → an
acceptance gate that dispatches a real async tool **through the compiled graph**.

**What this tree got when M4 landed (2026-07-20 — delivered, not pending):** A1's grounding retrieval
tools **are** reachable at agent runtime, and **`tier_hit` populates** — **closing the OQ-007 runtime
mirror** this Phase-3 recorded as structurally impossible. The introspection dashboard's tier panels
are unblocked (they fill as agent-path traffic accumulates; a live panel render on populated tier data
is not yet re-run). `M4-I1-05` carried a reciprocal note to notify this initiative on green, and case
(e) of that gate is the permanent regression guard for `tier_hit`.
