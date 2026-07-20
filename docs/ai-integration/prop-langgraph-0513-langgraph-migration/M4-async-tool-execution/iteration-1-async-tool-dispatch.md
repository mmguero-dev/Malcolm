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

### M4-I1-02: Async audit wrapper — `StructuredTool(coroutine=_awrapped)`

- **Description:** Implement option (a) from `agent/middleware/audit.py:60-68` by name. Add `_awrapped`, an async twin of `_wrapped`, and pass it as `coroutine=` to the `StructuredTool.from_function` call at `audit.py:704`. `_awrapped` must reproduce `_wrapped`'s contract exactly: same `InjectedState`/`InjectedToolCallId` handling, same `compose_injected_schema` args schema, same `_redact_params` call, same `AuditEntry` construction and `Command(update=...)` shape, same error contract (**audit via the module logger then re-raise — never swallow**, and never both `Command(update=...)` and `raise`, per the M2 rule). The one substantive difference is the inner call: where `_wrapped` does `tool.invoke(kwargs, config=config)`, `_awrapped` does `await tool.ainvoke(kwargs, config=config)`; and where `_wrapped` calls `tool.func(...)` for the injection case, `_awrapped` must use the inner's coroutine equivalent. **Preserve the `_audit_wrapped` sentinel** (`object.__setattr__`, `audit.py:~715`) — it is Pydantic-guarded and read by callers.
- **Labels:** `langgraph`, `audit`, `middleware`, `defect`
- **Effort:** S (4h) — small diff, high care: this wrapper is the audit trail's sole producer, and `state.audit_trail` feeds the `prop-grounding-0709` telemetry drain downstream.
- **Blocks:** M4-I1-03
- **Blocked by:** M4-I1-01
- **Open Questions:** —
- **Notes:** ⚠️ **Update the `audit.py:60-68` docstring in the same commit** — it currently reads as though option (a) is hypothetical future work. Leaving it stale would make a shipped mechanism read as unbuilt (the "planned-but-described-as-present" hazard this fork has hit before). The `AuditEntry` produced on the async path must be byte-identical in shape to the sync path's, or `_build_result_summary` → telemetry-drain projection drifts silently.

### M4-I1-03: Async `_tool_executor` + async-capable compile path

- **Description:** Convert `_tool_executor` (`agent/graph.py:269`) to `async def` and change the dispatch at `:458` to `result = await bound.ainvoke(envelope, config=config)`. Preserve every existing contract documented in its docstring (`:274-300`): the no-stash graceful no-op with `result_summary='{"outcome":"skipped",...}'`, the `enforce_allowlist` re-application, the newest-first `_read_tool_selection_stash` walk, the `{"name","args","id","type":"tool_call"}` envelope, `pending_confirmation` clearing, and the `Command` vs dict return shapes. LangGraph supports async node callables; a graph containing one must be driven with `ainvoke`. Verify whether any **other** node needs converting for the async graph to compile and run (the remaining nodes are sync stubs/branches — sync nodes coexist with async ones, but confirm rather than assume), and confirm `interrupt_before=["tool_executor"]` still fires identically on the async path.
- **Labels:** `langgraph`, `defect`, `breaking-change`
- **Effort:** M (5–6h)
- **Blocks:** M4-I1-04
- **Blocked by:** M4-I1-02
- **Open Questions:** —
- **Notes:** The static interrupt is the OQ-3 resolution and the HITL safety property of the whole system — an async conversion that silently changed *when* the graph pauses would be a safety regression, not a refactor. Assert the pause point explicitly on the async path.

### M4-I1-04: Drive the graph with `ainvoke` at all five route callsites

- **Description:** Convert the five `graph.invoke(...)` callsites in `api/project/ai/routes.py` to `ainvoke`, bridged through the existing `_run_async` helper (`routes.py:93`) since Flask handlers are sync. The five are **not** homogeneous and each must be handled on its own terms: `:351` (`/ask`, single invoke then abandon at the interrupt), `:687` (`/workflow`), `:987` (`/execute`), **`:1028` (`graph.invoke(None, config=config)` inside a `while snapshot.next and max_resumes > 0` resume loop)**, and **`:1340` (`/confirm`, `graph.invoke(Command(resume=approve, update={...}), ...)` — the HITL approve/deny path)**. Verify `_run_async` behaves correctly for each (nested-loop and already-running-loop cases). The M3-I1-06 telemetry drain hangs off these same callsites (`_drain_telemetry` at `routes.py:145`) and must keep firing exactly once per thread — **`/confirm` remains deliberately undrained** (drain-once-per-thread policy; re-draining a cumulative append-reducer trail would duplicate rows).
- **Labels:** `langgraph`, `api`, `defect`
- **Effort:** M (5–6h)
- **Blocks:** M4-I1-05
- **Blocked by:** M4-I1-03
- **Open Questions:** —
- **Notes:** ⚠️ `/execute` is gated by `AI_EXECUTE_ENABLED` (default **false**) — one of the three masks that hid this defect. Any manual verification must enable it explicitly and **revert afterwards**. The `/confirm` resume path is the highest-risk callsite: it carries `Command(resume=...)` plus a state update, and it is the surface where a HITL approval either executes a destructive tool or does not.

### M4-I1-05: Acceptance gate — dispatch a real async tool THROUGH the compiled graph

- **Description:** The iteration's verifiable close. A committed test that compiles the real graph (`compile_graph` with a `MemorySaver`), drives it to `tool_executor`, and dispatches a **real async `@tool`** end-to-end, asserting the tool's payload comes back through the audited+paginated wrapper stack. **The assertion must go through the graph — never `.func(...)`, `.coroutine(...)`, or a directly-constructed tool.** Cover: (a) a normal async tool dispatch returns its payload and lands exactly one `AuditEntry`; (b) the error path audits via the module logger and re-raises; (c) the no-stash graceful no-op; (d) `interrupt_before` still pauses at `tool_executor`; (e) **a grounding tool dispatch produces `tier_hit` in the resulting `AuditEntry.result_summary`** — the assertion that closes `prop-grounding-0709`'s OQ-007 runtime mirror. **Mutation-verify (e):** revert the executor to `.invoke` and confirm the test fails with `NotImplementedError` — a gate that cannot reproduce the original defect is not a gate.
- **Labels:** `langgraph`, `testing`, `defect`
- **Effort:** M (5–6h) — the densest issue; it must construct the composed stack faithfully rather than mocking the seam under test.
- **Blocks:** —
- **Blocked by:** M4-I1-04
- **Open Questions:** —
- **Notes:** ⭐ **This issue is the whole point of the milestone.** The defect survived ~300 green tests precisely because every existing test invokes tools via `.func`/`.coroutine` to sidestep `InjectedState` marker-stripping (the documented workaround). A gate that repeats that shortcut would re-create the blind spot verbatim. If the composed-stack invocation is awkward to set up, that awkwardness **is the finding** — it is why nobody tested this path — and the setup belongs in a shared fixture other tests can adopt.
  **Cross-initiative:** on green, notify `prop-grounding-0709` — its M3 Phase-3 sign-off records `tier_hit` as structurally unpopulatable, and this iteration is what changes that. Its introspection dashboard's tier panels and the corpus-fitness closed loop both unblock here.

## Deferred / explicitly out of scope

- **MCP tools.** `tools_registry.py` composes `audit_wrap(paginate(mcp_tool))` × N through the same stack, so they benefit automatically — but MCP tool dispatch is **not** verified by this iteration's gate (it needs a live MCP server). Note it; do not claim it.
- **Making the remaining stub nodes real.** `router` and `safety_gate` still emit `.stub` audit rows (`graph.py:107,112` via `_stub_audit`). That is a separate gap, unrelated to async dispatch, and `model_id` staying null in telemetry traces back to it.
- **A live Phase-3 run.** Required before this milestone is closed — the defect it fixes was itself invisible to a green hermetic suite. Budget it.
