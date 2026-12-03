---
title: "M1 Post-Execution Audit"
type: note
permalink: prop-langgraph-0513/planning/m1-graph-substrate/audit-post-execution
tags: [audit, milestone-1, post-execution]
---

# M1 Post-Execution Audit

**Audited:** 2026-06-08
**Auditor:** architect-review subagent (independent)
**Verdict:** green-with-followups

## Summary

All claimed M1 artifacts are present on disk in the shapes the iteration files describe, all 22 model cards carry `langchain_provider`, both `OpenSearchSaver` and `compile_graph()` integrate cleanly (saver subclasses `BaseCheckpointSaver`, factory type-hints the abstract base, both compose without modification), and the three host-runnable test files yield 118/118 green. Two paperwork follow-ups are outstanding but neither is a code-integrity or M2-readiness blocker: (1) `docs/ai-integration/proposals/prop-langgraph-0513/supersession-patches.md` has **not** been updated with the 4 ratified deviations the iteration files flagged; (2) the M1-I2 iteration-completion checklist (`iteration-2-graph-and-checkpoint.md:129-134`) is still `- [ ]` × 6 despite the milestone-index and per-issue outcomes asserting completion. Open-questions hygiene is clean (zero active OQs) and M2 handoff surfaces are all present in the expected shapes. Recommend M2 work proceed in parallel with the two cleanup items.

## On-disk artifact verification

| Claimed artifact | Present | Notes |
|---|---|---|
| `api/project/ai/agent/state.py` (`AgentState` + 5 sub-schemas + 2 reducers) | YES | 310 LOC; all 8 `AgentState` fields per proposal L123-L148 (`messages`, `workflow_ctx`, `pending_confirmation`, `safety_mode`, `audit_trail`, `investigation`, `routing_attempts`, `paged_handle`); `AuditEntry` + `RoutingAttempt` are `frozen=True` per spec; reducers `_audit_reducer` + `_investigation_reducer` are pure functions wired via `Annotated[]` |
| `api/project/ai/agent/checkpoint/__init__.py` | YES | Re-exports `OpenSearchSaver` |
| `api/project/ai/agent/checkpoint/opensearch_saver.py` | YES | 640 LOC; subclasses `langgraph.checkpoint.base.BaseCheckpointSaver`; `put` / `get_tuple` / `list` / `put_writes` + async variants; `CheckpointConflictError` locally defined |
| `api/project/ai/agent/checkpoint/index_template.json` | YES | 10 mapped fields per outcome; 4 opaque blobs `enabled: false`; `dynamic: strict` |
| `api/project/ai/agent/checkpoint/bootstrap.py` | YES | 156 LOC; env-driven, idempotent, `python -m` invocable |
| `api/project/ai/agent/graph.py` (`compile_graph` + 7 stubs + 3 routers) | YES | 296 LOC; type-hint `BaseCheckpointSaver`; `interrupt_before=["tool_executor"]` wired; conditional edges per proposal P2.3 |
| `api/project/ai/agent/tracing.py` (`init_tracer`, `OpenSearchBulkSpanExporter`, `LangGraphSpanCallbackHandler`, `_maybe_register_langfuse_exporter`) | YES | All four symbols present at lines 530 / 348 / 641 / 454 respectively |
| `api/project/ai/tests/test_state_reducers.py` | YES | 21 tests |
| `api/project/ai/tests/test_model_card_schema.py` | YES | 6 functions × 22 cards = 90 parametrized |
| `api/project/ai/tests/test_opensearch_saver.py` | YES | 8 tests, infra-gated |
| `api/project/ai/tests/test_graph_topology.py` | YES | 7 tests |
| `docs/adr/007-langgraph-orchestrator.md` + `docs/adr/README.md` | YES | Status: Accepted; supersedes `malcolm-ai-integration.md:510` |
| 22/22 model cards w/ `langchain_provider:` | YES | `grep -L` returns empty; sampled Anthropic + Ollama files all carry the field |
| `requirements.txt` deps (`langgraph`, `langchain-*`, `langchain-mcp-adapters`, `opentelemetry-*`) | YES | Lines 15-23; `langchain-mcp-adapters>=0.2.0,<0.2.2` (ratified deviation) |
| `docker-compose.override.yml` bootstrap hook | YES | `AI_CHECKPOINT_BOOTSTRAP_ON_START` env + entrypoint shim present |

## Code-integration sanity

- **Import resolution (stub-wrapped to skip Flask deps in host env, mirroring `api/conftest.py`):** `from project.ai.agent.checkpoint import OpenSearchSaver; from project.ai.agent.graph import compile_graph; from project.ai.agent.tracing import init_tracer, OpenSearchBulkSpanExporter, LangGraphSpanCallbackHandler, _maybe_register_langfuse_exporter` — all PASS.
- **`issubclass(OpenSearchSaver, BaseCheckpointSaver)`:** `True`.
- **`inspect.signature(compile_graph)`:** `(checkpointer: 'BaseCheckpointSaver') -> 'CompiledStateGraph'` — exactly the contract M2-I2-01 expects.
- **`compile_graph(MemorySaver()).nodes`:** `['__start__', 'result_postprocessor', 'router', 'safety_gate', 'tool_executor', 'tool_selector', 'workflow_advance', 'workflow_step_planner']` — 7 stubs + START as advertised.
- **`pytest api/project/ai/tests/test_state_reducers.py api/project/ai/tests/test_model_card_schema.py api/project/ai/tests/test_graph_topology.py`:** `118 passed, 27 warnings in 1.32s` (21 reducer + 90 schema + 7 topology = 118; matches the outcomes). Warnings are all `PytestUnknownMarkWarning: Unknown pytest.mark.unit` — cosmetic, flagged in the M1-I1-07 outcome as a known follow-up.

## Coverage of M1 goal

M1 goal (from `milestone-index.md:23`): *"Foundation deps & ADR-007 landed; `AgentState`, `OpenSearchSaver`, and graph topology run end-to-end against a mock model and emit OTel spans."*

| Goal element | Iteration | Status |
|---|---|---|
| Foundation deps in requirements + container | M1-I1-01 | DONE (live `--dry-run` PASS + in-container verification PASS) |
| ADR-007 landed | M1-I1-02 | DONE |
| `AgentState` schema + reducers | M1-I1-04 / 05 / 06 | DONE |
| `OpenSearchSaver` | M1-I2-01 | DONE (live OS round-trip verified) |
| Graph topology | M1-I2-04 | DONE (7 nodes + conditional edges) |
| End-to-end mock-model run | M1-I2-07 | DONE (7 tests green) |
| OTel spans | M1-I2-05 | DONE (17 spans landed in OS for one invocation) |

**No coverage gap.** The supersession-patches.md update and the M1-I2 checklist tick-off are paperwork hygiene, not goal-coverage.

## Cross-iteration integration

- `agent/graph.py:45` imports `AgentState`, `AuditEntry`, `WorkflowContext` from `project.ai.agent.state` (M1-I1-04/05 output). The `StateGraph(AgentState)` constructor at `agent/graph.py:240` uses M1-I1 output as the state schema — composition verified.
- `agent/graph.py:41` imports `BaseCheckpointSaver` from `langgraph.checkpoint.base`; `compile_graph(checkpointer: BaseCheckpointSaver)` type-hints the abstract base, decoupling M1-I2-04 from M1-I2-01's concrete `OpenSearchSaver`. Both `OpenSearchSaver` (production) and `MemorySaver` (tests) satisfy the contract.
- `agent/checkpoint/opensearch_saver.py:44-54` subclasses `BaseCheckpointSaver` and implements all four required methods plus async wrappers. The MRO check landed in M1-I2-01's outcome (`OpenSearchSaver -> BaseCheckpointSaver -> Generic -> object`) is independently verified.
- `agent/tracing.py:73` imports `BaseCallbackHandler` from `langchain_core.callbacks` — `LangGraphSpanCallbackHandler` layers over the existing `RunnableLambda` stubs without modifying the topology, per the M1-I2-05 hook design.
- The audit-trail accumulation path (`_stub_audit` at `graph.py:66-79` → `AuditEntry` from `state.py:38` → `_audit_reducer` from `state.py:205-218`) is exercised end-to-end by `test_graph_topology.py:test_audit_trail_reducer_appends_not_overwrites`.

**Cross-iteration integration is sound.**

## Ratified deviations

The two iteration files surface 4 distinct deviations and 1 informational footnote, consistent across files:

| # | Deviation | Source(s) | Status |
|---|---|---|---|
| D1 | `langchain-mcp-adapters` loosened to `>=0.2.0,<0.2.2` (proposal said `>=0.2.2,<0.3`) | M1-I1 outcomes; reaffirmed in milestone-index.md history | NOT in supersession-patches.md |
| D2 | Model-card `langchain_provider` values use `langchain_*` prefix (proposal said bare `ollama`/`anthropic`) | M1-I1-03 outcome; "deviations" section of iteration-1 | NOT in supersession-patches.md |
| D3 | `workflow_step_planner → safety_gate` edge wired (proposal L274-L287 didn't explicitly diagram this edge) | M1-I2-04 outcome | NOT in supersession-patches.md; M2-I2-01's `safety_gate` rebuild will encounter this directly |
| D4 | Checkpoint doc `version` field is a hash-of-prefix `long` (not a strict monotonic counter); `list()` ordering uses `checkpoint_id` keyword sort | M1-I2-01 outcome; ratified by M1-I2-03 tests | NOT in supersession-patches.md; internal to saver, no M2 surface impact |
| Fn1 | `investigation: InvestigationDelta` is singular (proposal markdown L141 renders as `list["InvestigationDelta"]`); deep-merge framing on L147 supports singular | M1-I1-04/05 outcomes | Footnoted only; ratified across both iterations |

All four deviations are internally consistent across the two iteration files. **D3 is the only one with M2 load-bearing implications** — the wired `workflow_step_planner → safety_gate` edge means M2-I2-01 (`safety_gate` body) will be invoked for *every* workflow step, not just for ad-hoc single-step requests. M2-I2-04 implicitly relies on this for "safety gating per step"; if M2 wants to bypass `safety_gate` for trusted workflow steps, this is the re-route point. The M1-I2-04 outcome explicitly flagged this for M2 confirmation.

## Supersession-patch status

`docs/ai-integration/proposals/prop-langgraph-0513/supersession-patches.md` was last edited 2026-05-13 (the proposal-stabilization commit `5284be80`); it contains the original 6 proposal-phase patches (P1–P6) and ends with an unchecked Phase-7 exit criterion line (`- [ ] Patches actually applied at MR commit time (deferred to Phase 8 stabilization + MR creation)`). **None of the 4 ratified iteration-execution deviations (D1, D2, D3, D4 above) have been added.** This is the largest cleanup item from M1 execution but is not an M2 blocker — it is proposal-document hygiene that should land before the M3 cutover so the proposal-as-shipped reflects reality.

## Open-questions hygiene

`docs/ai-integration/prop-langgraph-0513-langgraph-migration/open-questions/index.md` (regenerated 2026-05-26) shows:

- **Active:** none.
- **Resolved:** 6 (OQ-001 through OQ-006; OQ-007 referenced by M1-I1-01 outcome was never raised as a file because the same `langchain-mcp-adapters` calibration was folded into the iteration ratified-deviations section instead).
- **Deferred:** none.
- **Carried-from-proposal:** OQ-R2 (Gemma 4 vs Llama 3.1 8B trade-off) is `not yet promoted` — owned by M3 Phase 4 per the index note. No M2 dependency.

No active OQs would block M2. Note however that the M1-I1-01 outcome explicitly named an unraised `[[OQ-007-mcp-adapters-pin]]` follow-up that never made it into the `open-questions/` tree as a file — informational; the deviation is recorded in the iteration outcome and in this audit.

## M2 readiness

Surveyed M2-I1 (`iteration-1-tools-and-audit.md`) and M2-I2 (`iteration-2-safety-and-workflow.md`) `Blocked by` edges and `Notes` references to M1 outputs:

| M2 handoff surface expected | Present in M1? | Notes |
|---|---|---|
| `AgentState` schema (state.py) | YES | 8 fields per proposal; `safety_mode`, `pending_confirmation`, `routing_attempts`, `paged_handle`, `workflow_ctx` all there for M2-I2-01/02/04/05 to consume |
| `AuditEntry` + `_audit_reducer` | YES | M2-I1-05's `audit_wrap` will write through the reducer |
| `RoutingAttempt` (M2-I2-04 fallback chain) | YES | Frozen Pydantic; ready |
| `PendingConfirmation` (M2-I2-02 HITL) | YES | Mutable per spec |
| `WorkflowContext` (M2-I2-05 executor) | YES | Mutable per spec; step_idx/prev_results writable |
| `compile_graph(BaseCheckpointSaver)` | YES | Type-hint is the abstract base; M2-I2-01 can replace `safety_gate` body with `RunnableLambda` swap |
| `interrupt_before=["tool_executor"]` (M2-I2-02 + M2-I2-03) | YES | Hardcoded at `graph.py:294` |
| `OpenSearchSaver.get_tuple` (M2-I2-03 Flask /confirm route) | YES | Implemented; live-verified |
| 7-node topology with deterministic stubs | YES | `tool_selector`, `safety_gate`, `workflow_step_planner` stubs are explicit M2 swap-in points |
| `_audit_wrapped` sentinel infrastructure (M2-I1-06 group-f test) | N/A — M2-I1-05 introduces it | No M1 dependency |

**One nuance to flag:** M2-I2-04 introduces an *optional* `fallback_chain:` field on model cards. M1-I1-03's loader (per outcome) is strict on `langchain_provider` membership but does not (yet) reject unknown extra keys, so adding `fallback_chain:` should not require a loader patch — verify when implementing M2-I2-04. M2-I2-04 explicitly plans the schema extension; this is expected M2 work, not an M1 gap.

## Findings

1. **[follow-up]** `docs/ai-integration/proposals/prop-langgraph-0513/supersession-patches.md` does not contain the 4 iteration-execution-ratified deviations (D1–D4 above). The file's Phase-7 exit-criteria line `- [ ] Patches actually applied at MR commit time` at L160 remains unchecked. Recommend amending the file with a Patch 7 (mcp-adapters pin) and Patch 8 (model-card provider value naming) before M3 cutover; D3 and D4 are internal-to-this-fork and can be footnoted in the same amendment.
2. **[follow-up]** `docs/ai-integration/prop-langgraph-0513-langgraph-migration/M1-graph-substrate/iteration-2-graph-and-checkpoint.md:129-134` — the **Iteration completion criteria** checklist is all `- [ ]` × 6 despite the milestone-index entry (`milestone-index.md:23`) recording M1 as `executed (all iterations done; M1-I1 + M1-I2 acceptance gates GREEN)` and despite the per-issue execution outcomes documenting all six bullets as satisfied (issues closed, files exist, both test suites green, manual smoke + Langfuse verifications recorded in the 2026-06-08 milestone-index history entry). Tick the boxes for cross-document consistency. Compare to iteration-1, where the equivalent checklist *is* properly `- [x]` × 6 at L127-132.
3. **[informational]** 27 `PytestUnknownMarkWarning: Unknown pytest.mark.unit` warnings persist across `test_state_reducers.py` and `test_model_card_schema.py`. Already noted in M1-I1-07 outcome as a known cosmetic carryover; registering `unit` / `opensearch` markers in a future `pyproject.toml`/`pytest.ini` would silence them.
4. **[informational]** `agent/graph.py:187-201` (`_route_from_safety_gate`) has three branches that all return `"tool_selector"` — intentional per M1-I2-04 ("the divergence point is already wired"). This is M2-I2-01's swap-in surface, not a bug, but it does produce the documented mermaid-render quirk (LangGraph 0.3.x adds an implicit `safety_gate → END` edge to the mermaid output because `path_map` enumerates only one target). Runtime behavior is correct.
5. **[informational]** OQ-007 (the `langchain-mcp-adapters` pin calibration referenced by M1-I1-01's outcome) was never raised as a file under `open-questions/resolved/`. The substantive question is resolved (loosened the pin) and the deviation is recorded in the iteration file, but the file-form OQ would close the index loop. Optional.
6. **[informational]** D3 (the `workflow_step_planner → safety_gate` edge) is M2-I2-01's first decision: keep the wired edge (workflow runs always pass through `safety_gate`) or re-route. M1-I2-04's outcome flagged this for M2 confirmation; M2-I2-01's spec at `M2-tools-safety-workflow/iteration-2-safety-and-workflow.md:64-72` does not explicitly call out the re-route question. Recommend the M2-I2-01 implementer makes this decision an explicit early step.

## Recommendations

1. **(Finding 1)** Amend `docs/ai-integration/proposals/prop-langgraph-0513/supersession-patches.md` with two new patch entries covering D1 (mcp-adapters pin) and D2 (`langchain_provider` value naming), with D3 + D4 + Fn1 footnoted under the same entries. Tick the L160 Phase-7 exit criterion when done. Target: before M3 cutover, ideally during the next M2-I1 or M2-I2 planning-doc-update cycle.
2. **(Finding 2)** Edit `iteration-2-graph-and-checkpoint.md:129-134` to flip all six `- [ ]` to `- [x]` with brief evidence pointers (issue numbers + commit SHAs are already in the per-issue outcomes; the milestone-index 2026-06-08 history entry covers the deferred-but-completed items). Trivial 5-line edit.
3. **(Finding 6)** Add a one-line note in M2-I2-01 (or the M2-I2 milestone-review docket) explicitly asking the implementer to confirm-or-rewire the `workflow_step_planner → safety_gate` edge before swapping the `safety_gate` body. Prevents an M2-internal re-litigation later.
4. **(Findings 3, 5)** Optional housekeeping: register `unit` / `opensearch` pytest markers in `pyproject.toml` (or `api/pyproject.toml`/`api/pytest.ini`) and raise an `OQ-007-mcp-adapters-pin.md` file under `open-questions/resolved/` for index hygiene. Neither blocks anything.

**No blockers. M2 work may proceed in parallel with Recommendations 1 + 2.**
