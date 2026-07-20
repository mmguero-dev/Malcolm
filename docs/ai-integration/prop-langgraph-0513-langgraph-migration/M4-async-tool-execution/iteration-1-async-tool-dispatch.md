---
title: "Iteration 1: Async Tool Dispatch"
type: note
permalink: prop-langgraph-0513/planning/m4-async-tool-execution/iteration-1-async-tool-dispatch
sop-version: 1.3
tags: [planning, milestone-4, iteration, defect]
sizing-rationale: >
  Five issues, ~20h. This is a defect-remediation iteration, not a feature
  iteration: the decomposition follows the **composition order of the broken
  call chain** (`audit_wrap(paginate(tool))` → `_tool_executor` → route), one
  issue per layer, because each layer independently refuses async and each can
  be made async + tested in isolation. Merging them would produce a single
  untestable "make it async" commit spanning four files and five route
  callsites. M4-I1-01/02 are S (a `coroutine=` twin each, mechanical once the
  shape is fixed); M4-I1-03/04 are M (graph semantics + five callsites incl.
  the HITL resume path); M4-I1-05 is the acceptance gate and is deliberately
  sized M because the assertion that matters — dispatch a real async tool
  THROUGH the compiled graph — is the one no existing test makes. Vertical
  slice: the outcome is that the agent can actually execute a tool.
---

# Iteration 1: Async Tool Dispatch

**Milestone:** M4 — async-tool-execution
**Goal:** `tool_executor` can dispatch the shipped tool set. All 19 `@tool`s in `agent/tools.py` are `async def`; today the entire dispatch chain is sync and every tool invocation raises `NotImplementedError: StructuredTool does not support sync invocation`. This iteration adds an async path through all three wrapper layers (`paginate` → `audit_wrap` → `_tool_executor`), drives the compiled graph with `ainvoke` at the five `routes.py` callsites, and proves it with an acceptance test that dispatches a **real async tool through the compiled graph** — not via `.func`/`.coroutine`, which is precisely the shortcut that hid this defect from ~300 green tests.
**Estimated Effort:** ≈20h (≈2.5d) — 2×S + 3×M

## Why this milestone exists

**Found 2026-07-17 during `prop-grounding-0709` M3 Phase-3 live verification** (addendum in `prop-grounding-0709-grounding-telemetry-fitness/M3-observe/phase-3-runbook.md`, commit `9efaf069`). Chasing a null `tier_hit` column surfaced that the graph's tool-execution node has never been able to execute anything.

**Measured live, in the api container on rlyeh:**

```
grounding:search_dashboards  .func      -> None       (async tools store .coroutine)
                             .coroutine -> present
                             .ainvoke() -> {'count': 2, 'tier_hit': '1', 'retrieval_mode': 'hybrid'}   ✅
                             .invoke()  -> NotImplementedError: StructuredTool does not
                                           support sync invocation.                       ❌
```

Reproduced end-to-end through `/execute` (temporarily setting `AI_EXECUTE_ENABLED=true`, reverted after): `grounding:search_dashboards` → `{"error":"StructuredTool does not support sync invocation."}`. **`malcolm_api:list_fields` — a long-shipped, non-grounding tool — fails identically**, so this is neither grounding-specific nor introduced by any `prop-grounding-0709` work. It is a substrate defect in this initiative.

**The exact causal chain (every link verified in-pass at HEAD):**

1. `_tool_executor` is a **sync** `def` — `agent/graph.py:269` — and dispatches with `bound.invoke(envelope, config=config)` — `agent/graph.py:458`.
2. `bound` is the audit-wrapped tool. Its wrapper `_wrapped` is **sync** and built via `StructuredTool.from_function(func=_wrapped, ...)` — `agent/middleware/audit.py:704` — with **no `coroutine=`**.
3. Inside `_wrapped`, the inner tool is reached by one of two branches. For an async-only inner tool `tool.func` is `None`, so the injection branch is skipped and control falls to **`raw = tool.invoke(kwargs, config=config)`** — this is the line that raises.
4. The pagination wrapper underneath has the **same shape**: `raw = inner.invoke(kwargs)` at `agent/middleware/pagination.py:271`, built by `StructuredTool.from_function` at `:304`, no `coroutine=`.
5. The graph itself is driven synchronously — `graph.invoke(...)` at `routes.py:351, 687, 987, 1028, 1340`. **No `ainvoke` path exists anywhere in `graph.py`.**

**The codebase already named the fix.** `agent/middleware/audit.py:60-68` documents the sync-call-time constraint and offers: *"a future issue can either (a) make this wrapper async via `StructuredTool(coroutine=_awrapped)` or (b) hook a graph-end callback that drains `state.audit_trail`…"*. **Option (b) landed** as `prop-grounding-0709/P5.2` (the telemetry drain). **This iteration is option (a)** — and (a) was always the half that makes tools *runnable*, while (b) only made their audit rows *shippable*.

**Why ~300 green tests never caught it — three masks, all removed by the live run:**
1. `AI_EXECUTE_ENABLED` defaults to **false**, so `/execute` is off in normal operation.
2. `/ask` **never reaches** `tool_executor`: static `interrupt_before=["tool_executor"]` (`graph.py:15`, the OQ-3 resolution) pauses first, and `/ask` deliberately abandons the thread there (`routes.py:386-389`).
3. Tests invoke tools via `.func(...)` / direct coroutines rather than through the graph's dispatch — the documented sidestep for the `InjectedState` marker-stripping problem. **The composed production path was never executed.** This is [[feedback_hermetic_test_blind_spots]] species 1 ("a seam always injected under test is never tested"), 5th occurrence across these initiatives.

**Blast radius of the defect (what is currently non-functional):**
- The agent cannot execute **any** of the 19 direct tools through the graph.
- `prop-grounding-0709`'s A1 grounding retrieval tools are registered, counted (18→19) and hermetically green — and **unreachable at agent runtime**.
- `tier_hit` can never populate, so **OQ-007's runtime mirror of the corpus-fitness loop is not closed** (the offline half works).

## Prerequisites

- **M1–M3 executed** (this milestone repairs their composition; no new substrate).
- `tools_registry.py` **already ships a sync/async twin precedent** — `build_all_tools` (sync) and `abuild_all_tools` (async), `tools_registry.py:3-4`. Mirror that naming and layering rather than inventing a new convention.
- **No open OQs.** The design question ("(a) async wrapper or (b) graph-end drain?") was posed in `audit.py:60-68` and is settled: (b) already shipped for audit persistence; (a) is required for execution and is what this iteration builds. They are complementary, not alternatives.

## Issues

### M4-I1-01: Async pagination wrapper (`coroutine=` twin)

- **Description:** Give the pagination middleware an async path. Today `paginate(tool)` builds a sync-only `StructuredTool` (`agent/middleware/pagination.py:304`) whose body calls `raw = inner.invoke(kwargs)` (`:271`) — which raises for an async-only inner tool. Add an `_apaginated` coroutine mirroring `_paginated` exactly (same page/handle/state semantics, same return shape) that `await`s `inner.ainvoke(kwargs)`, and pass it as `coroutine=` to `StructuredTool.from_function` alongside the existing `func=`. **Both paths must remain** — the sync path stays correct for any sync inner tool and for existing sync tests. This is the innermost layer of `audit_wrap(paginate(tool))`, so it lands first.
- **Labels:** `langgraph`, `middleware`, `defect`
- **Effort:** S (3–4h) — mechanical once the twin shape is fixed; the care is in not duplicating the pagination state logic (extract the shared body if it drifts).
- **Blocks:** M4-I1-02
- **Blocked by:** —
- **Open Questions:** —
- **Notes:** Keep the two bodies provably in step — a divergence between sync and async pagination would be invisible until a live run, which is the failure mode this whole milestone exists to fix. Prefer one shared inner helper over two copies.
- **Execution outcome (2026-07-20, commit `ecbddbef` on `langchain-poc`):** LANDED — `_apaginated` added at `pagination.py:309`, awaiting `inner.ainvoke(kwargs)`; passed as `coroutine=_apaginated` at `:339` to the `StructuredTool.from_function` call at `:337`, alongside the pre-existing `func=`. Both paths retained as specified. The Notes' preference for "one shared inner helper over two copies" was **taken**: the sync and async twins share a single body for everything that shapes the paginated envelope, so the two paths cannot drift. No new pagination-state logic was introduced. Landed together with M4-I1-02/03/04/06 in one commit rather than as an isolated commit per the sizing rationale's one-issue-per-layer decomposition — see *Plan defects surfaced during execution* §4 for why that decomposition did not survive contact.

### M4-I1-02: Async audit wrapper — `StructuredTool(coroutine=_awrapped)`

- **Description:** Implement option (a) from `agent/middleware/audit.py:60-68` by name. Add `_awrapped`, an async twin of `_wrapped`, and pass it as `coroutine=` to the `StructuredTool.from_function` call at `audit.py:704`. `_awrapped` must reproduce `_wrapped`'s contract exactly: same `InjectedState`/`InjectedToolCallId` handling, same `compose_injected_schema` args schema, same `_redact_params` call, same `AuditEntry` construction and `Command(update=...)` shape, same error contract (**audit via the module logger then re-raise — never swallow**, and never both `Command(update=...)` and `raise`, per the M2 rule). The one substantive difference is the inner call: where `_wrapped` does `tool.invoke(kwargs, config=config)`, `_awrapped` does `await tool.ainvoke(kwargs, config=config)`; and where `_wrapped` calls `tool.func(...)` for the injection case, `_awrapped` must use the inner's coroutine equivalent. **Preserve the `_audit_wrapped` sentinel** (`object.__setattr__`, `audit.py:~715`) — it is Pydantic-guarded and read by callers.
- **Labels:** `langgraph`, `audit`, `middleware`, `defect`
- **Effort:** S (4h) — small diff, high care: this wrapper is the audit trail's sole producer, and `state.audit_trail` feeds the `prop-grounding-0709` telemetry drain downstream.
- **Blocks:** M4-I1-03
- **Blocked by:** M4-I1-01
- **Open Questions:** —
- **Notes:** ⚠️ **Update the `audit.py:60-68` docstring in the same commit** — it currently reads as though option (a) is hypothetical future work. Leaving it stale would make a shipped mechanism read as unbuilt (the "planned-but-described-as-present" hazard this fork has hit before). The `AuditEntry` produced on the async path must be byte-identical in shape to the sync path's, or `_build_result_summary` → telemetry-drain projection drifts silently.
- **Execution outcome (2026-07-20, commit `ecbddbef` on `langchain-poc`):** LANDED — option (a) implemented by name. `async def _awrapped` at `audit.py:740`; the `StructuredTool.from_function` call moved to `:800` and now passes `coroutine=_awrapped` at `:802`. The Notes' docstring requirement was **honoured in the same commit**: `audit.py:61` now names `StructuredTool(coroutine=_awrapped)` as shipped rather than hypothetical, and `:69` records that `coroutine=_awrapped` "is what makes tools *runnable*" against (b)'s audit-row shipping. The shape-identity requirement was met structurally rather than by assertion: `audit.py:571` carries an explicit comment that `_wrapped` (sync) and `_awrapped` (async) **differ ONLY in** the inner call, with everything that shapes an `AuditEntry` sharing one body — so the telemetry-drain projection cannot drift between paths. Error contract preserved (audit via module logger, then re-raise; never both `Command(update=...)` and `raise`), and the `_audit_wrapped` sentinel preserved. Verified by M4-I1-05 gate case (b), which asserts the error path audits then re-raises through the compiled graph.

### M4-I1-03: Async `_tool_executor` + async-capable compile path

- **Description:** Convert `_tool_executor` (`agent/graph.py:269`) to `async def` and change the dispatch at `:458` to `result = await bound.ainvoke(envelope, config=config)`. Preserve every existing contract documented in its docstring (`:274-300`): the no-stash graceful no-op with `result_summary='{"outcome":"skipped",...}'`, the `enforce_allowlist` re-application, the newest-first `_read_tool_selection_stash` walk, the `{"name","args","id","type":"tool_call"}` envelope, `pending_confirmation` clearing, and the `Command` vs dict return shapes. LangGraph supports async node callables; a graph containing one must be driven with `ainvoke`. Verify whether any **other** node needs converting for the async graph to compile and run (the remaining nodes are sync stubs/branches — sync nodes coexist with async ones, but confirm rather than assume), and confirm `interrupt_before=["tool_executor"]` still fires identically on the async path.
- **Labels:** `langgraph`, `defect`, `breaking-change`
- **Effort:** M (5–6h)
- **Blocks:** M4-I1-04
- **Blocked by:** M4-I1-02
- **Open Questions:** —
- **Notes:** The static interrupt is the OQ-3 resolution and the HITL safety property of the whole system — an async conversion that silently changed *when* the graph pauses would be a safety regression, not a refactor. Assert the pause point explicitly on the async path.
- **Execution outcome (2026-07-20, commit `ecbddbef` on `langchain-poc`):** LANDED — `_tool_executor` is now `async def` at `graph.py:321`, dispatching via `result = await bound.ainvoke(envelope, config=config)` at `:551`. Every documented contract preserved (no-stash no-op, `enforce_allowlist` re-application, newest-first stash walk, tool-call envelope, `pending_confirmation` clearing, `Command`-vs-dict returns); the pause point is asserted explicitly on the async path by M4-I1-05 gate case (d). **The "verify whether any other node needs converting … confirm rather than assume" clause paid for itself and is the single highest-value sentence in this plan.** Sync and async nodes do coexist, so no other node required conversion — but the check surfaced an unforeseen defect: `_tool_executor` was still calling the **sync** `build_all_tools`, which *refuses to run inside a live event loop*, so invoking it from an async node **silently degraded the registry from 34 tools to 20, dropping all 14 MCP tools** without raising. Fixed by awaiting `abuild_all_tools(state)` at `graph.py:467` (the sync/async twin precedent the Prerequisites section already pointed at). This degradation is invisible to any assertion about *whether a tool ran* — it only shows up in *which tools exist* — so M4-I1-05 case (f) was added specifically to pin it, and mutation 3 of the gate reverts this exact line.

### M4-I1-04: Drive the graph with `ainvoke` at all five route callsites

- **Description:** Convert the five `graph.invoke(...)` callsites in `api/project/ai/routes.py` to `ainvoke`, bridged through the existing `_run_async` helper (`routes.py:93`) since Flask handlers are sync. The five are **not** homogeneous and each must be handled on its own terms: `:351` (`/ask`, single invoke then abandon at the interrupt), `:687` (`/workflow`), `:987` (`/execute`), **`:1028` (`graph.invoke(None, config=config)` inside a `while snapshot.next and max_resumes > 0` resume loop)**, and **`:1340` (`/confirm`, `graph.invoke(Command(resume=approve, update={...}), ...)` — the HITL approve/deny path)**. Verify `_run_async` behaves correctly for each (nested-loop and already-running-loop cases). The M3-I1-06 telemetry drain hangs off these same callsites (`_drain_telemetry` at `routes.py:145`) and must keep firing exactly once per thread — **`/confirm` remains deliberately undrained** (drain-once-per-thread policy; re-draining a cumulative append-reducer trail would duplicate rows).
- **Labels:** `langgraph`, `api`, `defect`
- **Effort:** M (5–6h)
- **Blocks:** M4-I1-05
- **Blocked by:** M4-I1-03
- **Open Questions:** —
- **Notes:** ⚠️ `/execute` is gated by `AI_EXECUTE_ENABLED` (default **false**) — one of the three masks that hid this defect. Any manual verification must enable it explicitly and **revert afterwards**. The `/confirm` resume path is the highest-risk callsite: it carries `Command(resume=...)` plus a state update, and it is the surface where a HITL approval either executes a destructive tool or does not.
- **Execution outcome (2026-07-20, commit `ecbddbef` on `langchain-poc`):** LANDED, **but the issue title is wrong: there were nine callsites, not five.** ⚠️ This is the iteration's most consequential planning defect — see *Plan defects surfaced during execution* §1. The five `routes.py` drivers named in the description were all converted and are now at `routes.py:355` (`/ask`), `:692` (`/workflow`), `:993` (`/execute`), `:1038` (the resume loop) and `:1363` (`/confirm`), each bridged through `_run_async` (`routes.py:94`) as specified — except the resume loop, which was handled better than the plan asked: rather than one `_run_async` per iteration, the **whole `while` loop now runs inside a single coroutine** (`_resume_past_interrupt`, awaited once at `routes.py:1043`), so `/execute` no longer spins up an event loop per resume. The telemetry drain still fires exactly once per thread and `/confirm` remains deliberately undrained, per the drain-once policy. **Four callsites the plan did not list were also converted:** `mcp/malcolm_server.py:218` and `:606` (previously `:217`/`:604`), and the two runner drivers at `tests/eval/runner.py:329` and `tests/benchmark_models.py:525`, which had been hiding inside `asyncio.to_thread(graph.invoke, ...)` — a shape no `graph.invoke(` scan of `routes.py` would surface. The MCP pair is the substantive miss: converting only the five planned callsites would have left **external MCP clients on the broken path** while the Flask surface appeared fixed, which is a worse failure mode than the original defect because it is asymmetric and therefore harder to notice. A tenth textual occurrence at `agent/tracing.py:808` is a docstring usage example and was updated for consistency only. Census verified this pass via `git grep -n "graph\.invoke(" ba15217f`.

### M4-I1-05: Acceptance gate — dispatch a real async tool THROUGH the compiled graph

- **Description:** The iteration's verifiable close. A committed test that compiles the real graph (`compile_graph` with a `MemorySaver`), drives it to `tool_executor`, and dispatches a **real async `@tool`** end-to-end, asserting the tool's payload comes back through the audited+paginated wrapper stack. **The assertion must go through the graph — never `.func(...)`, `.coroutine(...)`, or a directly-constructed tool.** Cover: (a) a normal async tool dispatch returns its payload and lands exactly one `AuditEntry`; (b) the error path audits via the module logger and re-raises; (c) the no-stash graceful no-op; (d) `interrupt_before` still pauses at `tool_executor`; (e) **a grounding tool dispatch produces `tier_hit` in the resulting `AuditEntry.result_summary`** — the assertion that closes `prop-grounding-0709`'s OQ-007 runtime mirror. **Mutation-verify (e):** revert the executor to `.invoke` and confirm the test fails with `NotImplementedError` — a gate that cannot reproduce the original defect is not a gate.
- **Labels:** `langgraph`, `testing`, `defect`
- **Effort:** M (5–6h) — the densest issue; it must construct the composed stack faithfully rather than mocking the seam under test.
- **Blocks:** —
- **Blocked by:** M4-I1-04
- **Open Questions:** —
- **Notes:** ⭐ **This issue is the whole point of the milestone.** The defect survived ~300 green tests precisely because every existing test invokes tools via `.func`/`.coroutine` to sidestep `InjectedState` marker-stripping (the documented workaround). A gate that repeats that shortcut would re-create the blind spot verbatim. If the composed-stack invocation is awkward to set up, that awkwardness **is the finding** — it is why nobody tested this path — and the setup belongs in a shared fixture other tests can adopt.
  **Cross-initiative:** on green, notify `prop-grounding-0709` — its M3 Phase-3 sign-off records `tier_hit` as structurally unpopulatable, and this iteration is what changes that. Its introspection dashboard's tier panels and the corpus-fitness closed loop both unblock here.
- **Execution outcome (2026-07-20, commit `581ac14f` on `langchain-poc`):** LANDED — acceptance gate GREEN and **mutation-verified**. `tests/test_async_tool_dispatch_gate.py`, 7 tests, every one driving the real compiled graph (`compile_graph` + `MemorySaver`) via `graph.ainvoke`. The file's central restriction held: **nothing** calls `.func` / `.coroutine` / `.invoke` / `.ainvoke` on a tool directly, and nothing constructs a tool outside the registry; `.func`/`.coroutine` appear only in an *inverted precondition* assertion. Only the innermost tool body is stubbed (plus, for grounding, the retrieval backend the real tool awaits) — `paginate` → `audit_wrap` → `_tool_executor` → the compiled `StateGraph` with its static `interrupt_before` are all production code. All five planned cases (a)–(e) shipped, **plus a sixth**: (f) asserts the async node reaches the **async MCP entrypoint**, added after M4-I1-03 surfaced the 34→20 registry degradation. **Mutation verification (the plan's demand, and the reason this gate is real):** reverting `await bound.ainvoke` → `bound.invoke` fails (a)(b)(e) with `NotImplementedError: StructuredTool does not support sync invocation`, while (c)(d) correctly still pass because they never dispatch; reverting `abuild_all_tools` → `build_all_tools` fails (f) with `reached=['sync']`; bypassing `_resolve_service_tool` is caught by the two confirm/destructive tests re-expressed in `ecbddbef`. ⭐ **The mutation demand caught a bad draft**: an earlier version of (f) patched the registry builder — *the seam under test* — and failed mutation 3 with an `AttributeError` on the patch target rather than on the property. That gate would have been **green for the wrong reason**, i.e. exactly the blind spot this issue exists to avoid, reproduced one level up. The shipped (f) deliberately does not patch the builder; the real `abuild_all_tools` runs and only the two MCP entrypoints beneath it are instrumented. **Cross-initiative notification discharged:** case (e) asserts a real grounding tool populates `tier_hit` in `result_summary` through the compiled graph, closing `prop-grounding-0709`'s **OQ-007 runtime mirror** — recorded there as structurally impossible. **Verification classes, not conflated:** hermetic suite at this commit 1566 passed / 18 skipped / 1 xfailed (1594 after the three downstream fixes); *live on rlyeh* separately confirmed the 34-tool registry, the full HITL export chain dispatching with the correct expression, and `tier_hit` populating. The Notes' prediction that awkward setup "**is the finding**" was borne out — the gate needed its own file precisely because the composed path had no existing fixture.

### M4-I1-06: Wire `ToolManifest.resolve()` — UI-intent → audited-registry translation  ⚠️ UNPLANNED

> **⚠️ Retroactively added 2026-07-20, after execution.** This issue was **never scoped, sized, or
> reviewed**. It is recorded here because it is roughly **half of what shipped** in `ecbddbef`, and a
> plan tree that silently absorbed it into its five planned issues would misrepresent both the
> milestone's size and the quality of its planning. Effort and dependency fields are stated as
> *observed*, not as estimates — there were none.

- **Description:** The LLM's tool vocabulary is **UI-level**, sourced from `config/commands/*.yml`: `arkime:export`, `arkime:open`, `netbox:search`, `opensearch_dashboards:{open,filter}`, `strelka:open`. The audited registry is keyed by the `@tool` names: `arkime:export_pcap`, `arkime:list_sessions`, `netbox:lookup_device`, `opensearch:search`. The bridge between the two is `manifest.yml`'s `service_tool:` field, applied by `ToolManifest.resolve()` (`config/tools/catalog.py:69`) — **which had zero callers repo-wide.** So **every** tool name the LLM can emit missed the registry, not merely one, and each dispatch degraded to `outcome=skipped, tool not in audited registry`. Wire the resolution into `_tool_executor`.
- **Labels:** `langgraph`, `defect` *(note: `defect` is undeclared in `labels.md` — see Plan defects §3)*
- **Effort:** not estimated (unplanned). Landed within `ecbddbef` alongside M4-I1-01..04.
- **Blocks:** M4-I1-05 in practice — the gate's confirm/destructive cases cannot pass without it.
- **Blocked by:** M4-I1-03 in practice (the resolution site is inside the async `_tool_executor`).
- **Open Questions:** —
- **Execution outcome (2026-07-20, commit `ecbddbef` on `langchain-poc`):** LANDED — `_TOOL_MANIFEST.resolve(ui_tool, params)` now called at `graph.py:308`. **Ordering is a safety invariant, not a style choice:** resolution happens **after** `enforce_allowlist` and `detect_destructive`, because `manifest.yml` keys `destructive: true` **by UI name** — translating earlier would silently defeat the HITL gate by presenting the allowlist and the destructive-detector with a name they do not key on. That invariant currently lives only in this bullet and in `ecbddbef`'s commit body; the retrospective review's Recommendation 1 asks that it be migrated into the executor's own docstring, where the next person to touch it would actually look. **Two tests were passing *because* dispatch was broken** and had to be re-expressed: both asserted `"tool_executor" in trail_names` as a proxy for "the executor fired", but that name is emitted **only** by `_executor_skip_audit` — so the assertion succeeded exactly when nothing ran. Rewritten to assert the resolved tool dispatched **and** that no skip row was emitted. **Why the plan missed this** (the part worth keeping): the *Why this milestone exists* analysis at `:44-52` reasoned **backward from a stack trace**. That method is excellent at finding every link that `raise`s — it found all four — and **structurally blind** to a defect whose signature is a silent `outcome=skipped` with a 200 response. The async defect was loud; this one was quiet, sat one step earlier in the same node, and would have left the milestone's goal ("`tool_executor` can dispatch the shipped tool set") **unmet even with all five planned issues green**. This is a **fourth species** for [[feedback_hermetic_test_blind_spots]] — *a test that passes because the system is broken* — distinct from the three masks enumerated at `:54-57`.

## Deferred / explicitly out of scope

- **MCP tools.** `tools_registry.py` composes `audit_wrap(paginate(mcp_tool))` × N through the same stack, so they benefit automatically — but MCP tool dispatch is **not** verified by this iteration's gate (it needs a live MCP server). Note it; do not claim it.
- **Making the remaining stub nodes real.** `router` and `safety_gate` still emit `.stub` audit rows (`graph.py:107,112` via `_stub_audit`). That is a separate gap, unrelated to async dispatch, and `model_id` staying null in telemetry traces back to it.
- **A live Phase-3 run.** Required before this milestone is closed — the defect it fixes was itself invisible to a green hermetic suite. Budget it.
  - **Outcome (2026-07-20):** run on rlyeh, and it earned its budget several times over. It confirmed the 34-tool registry, the full HITL export chain dispatching with the correct expression, and `tier_hit` populating — **and it found three further defects that no hermetic test could have caught, because they only become reachable once dispatch works** (`fce34e5d`, `b49ef308`, `b38e4f35`; see *Plan defects* §5). Note the filing error: an item stating "required before this milestone is closed" was placed under **"explicitly out of scope"**, which is where a reader looks for things that will *not* happen. It should have been a completion criterion.
- **MCP tool dispatch** was correctly flagged here as benefiting automatically but **not verified** by the gate. Execution changed this on both sides: M4-I1-03 found that MCP tools were being *dropped entirely* (34→20) by the sync registry builder, and M4-I1-05 case (f) now asserts the async node reaches the async MCP entrypoint. Full MCP dispatch against a live server remains unverified by the gate, as scoped.

## Plan defects surfaced during execution

Recorded as process signal per the tree's convention of preserving planning errors rather than
editing them away. The plan body above is left **unmodified**; this section is the correction layer.
Assessed independently in `review-iteration-1-async-tool-dispatch.md` (verdict `pass-with-concerns`).

1. **The `graph.invoke` callsite census was wrong — five asserted, nine actual.** Stated five times
   (`:15`, `:25`, `:50`, `:102`, `:104`) and propagated into the milestone goal row in
   `milestone-index.md`. Repetition gave a single unverified count the appearance of corroboration.
   The four unlisted drivers were `mcp/malcolm_server.py:217,604` and — hidden inside
   `asyncio.to_thread(graph.invoke, ...)`, a shape a literal `graph.invoke(` scan of `routes.py`
   will not surface — `tests/eval/runner.py:327` and `tests/benchmark_models.py:524`. **The MCP pair
   is the substantive miss:** shipping the five planned conversions alone would have left external
   MCP clients on the broken path while the Flask surface worked, an asymmetric failure that is
   harder to detect than the original symmetric one. Root cause: the census was scoped to one file
   before it was established that one file was the whole surface.
2. **M4-I1-06 was never planned** — see the issue's own outcome bullet for the causal analysis. The
   short form: the plan reasoned backward from a stack trace, which is exhaustive for defects that
   `raise` and blind to defects that return `outcome=skipped` with a 200.
3. **Three labels used but undeclared.** `defect`, `middleware` and `api` appear across this
   iteration's issues but are not in `labels.md`. First label-hygiene failure across M1–M4.
4. **The one-issue-per-layer decomposition did not survive contact.** The sizing rationale argued
   that merging the layers "would produce a single untestable 'make it async' commit spanning four
   files and five route callsites" — and that is precisely what `ecbddbef` is (five files, nine
   callsites, plus an unplanned issue). The rationale was sound; the layers turned out to be
   **atomically coupled** — no intermediate state runs, so no intermediate state is independently
   testable, which is why a per-layer commit series was not achievable in practice.
5. **The blast-radius analysis (`:59-62`) was one-directional.** It asked only what was *broken*
   while dispatch was inert. It never asked what became newly *dangerous* once dispatch worked. That
   omission is why `b38e4f35`'s finding shipped as post-hoc fallout rather than in-scope work:
   `arkime_export_pcap` reached the tool with an unconstrained `"*"` expression in **7 of 20**
   rehearsal runs (**3/3** on the scripted demo query) and, with `date=-1`, that means the entire
   capture across all time. Post-M4 those calls **actually executed** — only an incidental Arkime 401
   prevented a full-capture export, and the graph still recorded `outcome: success`. **Any milestone
   that makes a previously-inert destructive path live should carry a "what becomes dangerous"
   analysis beside its "what is broken" analysis.** This is the most transferable lesson here.
6. **The test-side conversion was unbudgeted.** The plan costed production callsites only; the
   existing suite drove the graph synchronously in several files and had to be converted too. It
   stayed cheap only because the conversions wrapped the drivers
   (`asyncio.run(graph.ainvoke(...))`) rather than converting the tests themselves to `async def`.
7. **No SHA-anchored permalinks.** `AGENTS.md:101` requires commit-pinned citations for influencing
   sources; M2 and M3 both complied. This iteration cites bare `file:line`, which is exactly why so
   many of its anchors had drifted by execution time.
8. **No completion-criteria section** was written (added retroactively below), and the mandatory
   review pass (`AGENTS.md:50-55`) was skipped — see the review-posture note in the criteria.

## Iteration completion criteria

*Added retroactively 2026-07-20; the original plan carried none.* Checked against code opened in the
same pass and against the commit record.

- [x] All 5 planned issues closed, **plus 1 unplanned** (M4-I1-06) recorded honestly above.
- [x] `pagination.py` and `audit.py` each pass a `coroutine=` twin (`:339`, `:802`), with the sync
      and async bodies sharing one `AuditEntry`-shaping path so telemetry projection cannot drift.
- [x] `_tool_executor` is `async def` (`graph.py:321`) and dispatches via
      `await bound.ainvoke(...)` (`:551`); registry built via `await abuild_all_tools` (`:467`).
- [x] All **nine** graph drivers converted to `ainvoke` (not the five planned).
- [x] `interrupt_before=["tool_executor"]` still pauses identically on the async path — asserted by
      gate case (d), and correctly *unaffected* by mutation 1.
- [x] Acceptance gate drives the **real compiled graph**; no `.func`/`.coroutine`/`.invoke` shortcut
      anywhere in the file.
- [x] Gate is **mutation-verified** — each half of the fix reverted, defect reproduced.
- [x] `tier_hit` populates through the compiled graph (case (e)); `prop-grounding-0709` OQ-007
      runtime mirror closed and notified.
- [x] **Hermetic**: suite 1594 passed / 18 skipped / 1 xfailed. *Author-reported from commit
      trailers — this fork has no CI and no pytest in the api container, so it is not independently
      reproducible from the repo.*
- [x] **Live (Phase 3, rlyeh)**: 34-tool registry; full HITL export chain dispatches with the
      correct expression; `tier_hit` populates. *A distinct evidence class from the line above —
      neither substitutes for the other, and the live run is what found the three downstream
      defects.*
- [x] Downstream defects found by the live run fixed and pinned: `fce34e5d`, `b49ef308`,
      `b38e4f35` (the last making `arkime_export_pcap` **fail closed** on an unconstrained
      expression — a property that does not depend on filter-shape coverage keeping up with the
      model).
- [~] **Mandatory review pass** (`AGENTS.md:50-55`) — **skipped before execution; conducted
      retrospectively on 2026-07-20 rather than waived.** `review-iteration-1-async-tool-dispatch.md`
      = `pass-with-concerns`; `review-milestone.md` = `ready`, scoped to the shipped outcome, with
      the reviewer recording that **a pre-execution review of this plan would have returned
      `needs-iteration-revision`** on the callsite-census error alone. Marked `[~]` rather than `[x]`
      because a retrospective review cannot do what a pre-execution review does — it can explain the
      nine-vs-five error but could not prevent it. **M4 is the only milestone in M1–M4 to skip it.**
- [ ] **Open follow-up (review Recommendation 1):** migrate the `_resolve_service_tool` ordering
      invariant — resolution must run *after* `enforce_allowlist`/`detect_destructive` because
      `manifest.yml` keys `destructive: true` by UI name — out of `ecbddbef`'s commit body and into
      the executor's docstring. It is a live HITL safety invariant that currently lives nowhere the
      next person to touch `_tool_executor` would look.
- [ ] **Open follow-up (second instance of *Plan defects* §5):** the Arkime **identity-header trust
      boundary**, filed as [[OQ-007-arkime-identity-header-trust-boundary]]. `3f5e508b` fixed a real
      401 by sending `X-Forwarded-User` directly to Arkime (nginx is bypassed), and Arkime trusts
      that header **unconditionally** — so the agent's static identity can act as any Arkime user
      and Arkime's audit cannot attribute agent actions to the human who asked. Like `b38e4f35`,
      this was invisible before M4 and became reachable the moment dispatch worked, which is exactly
      the "what becomes dangerous" gap §5 names. **The header fix shipped; the identity-propagation
      fix has NOT** — threading the requesting user from Flask through the graph to the tool layer
      is unbuilt, unscoped and unreviewed (≈2.5–4d first-pass estimate in the OQ, gated on a design
      decision that has not been made). Immediate low-cost mitigation available independently: a
      dedicated least-privileged Arkime service account instead of the current `rcooley` default
      (`docker-compose.override.yml:42`).
- [x] **RESOLVED 2026-07-20 (was: observability half of the M3-I1-06 `/confirm`-not-drained note):**
      the "Agent Introspection" telemetry dashboard was **structurally empty** — filed as
      [[OQ-008-telemetry-introspection-dashboard-empty]], now **resolved** (moved to
      `open-questions/resolved/`). Fix: a new `/discover` command + `_EXECUTE_INLINE_TOOLS` in
      `routes.py` run a grounding tool on the drained `/ask` path (`cf57cc3a`), so `tier_hit` reaches
      the fact table (LIVE-VERIFIED 0 → 1; `route_score` 0.927 ≥ 0.87). **The framing below was
      corrected in the OQ:** tying this to `/confirm`-not-drained was wrong — grounding is
      non-destructive and never reaches `/confirm`, so draining it could never have fixed this.
      Case (e) proved `tier_hit` populates
      through the graph and lands in `AuditEntry`, but no normal-operation path writes a `tier_hit`
      (or executed-tool) row to the `malcolm_ai_telemetry-*` fact table the dashboard reads: the
      grounding tools (the only `tier_hit` producers) are not in the `/ask` routing vocabulary, and
      the only path that executes selected tools — `/confirm` after a HITL approve — is deliberately
      not drained (`routes.py:1378-1384`) because the append-only `audit_trail` reducer would re-emit
      pre-pause rows. Measured live 2026-07-20: `exists: tier_hit` count = 0. Options recorded, not
      decided; observability-only and bounded (**blocks nothing**).
- [ ] **Open follow-up:** effort actuals were never recorded and are now unrecoverable (commit
      timestamps span 46 minutes of agent cadence, not human effort), so M3's Recommendation 7
      (track actual vs. estimated at iteration close) is unhonoured for M4 — a second-order cost of
      the skipped gate.
