---
title: "Iteration 2: Safety and Workflow"
type: note
permalink: prop-langgraph-0513/planning/m2-tools-safety-workflow/iteration-2-safety-and-workflow
sop-version: 1.3
tags: [planning, milestone-2, iteration]
sizing-rationale: >
  Eight issues — within the 6–10 per-iteration target. No L outliers;
  the iteration is a tight cluster of M and S work because each issue maps
  to one already-stubbed M1 node body or one already-named Flask route.
  Two S-rated issues (M2-I2-02 manifest amendment, M2-I2-06 investigation
  projection) sit below the strict 8h floor — both are focused single-
  concern changes consistent with the initiative-wide S-issue pattern.
  Test work is split into two issues (M2-I2-07 covers P4's three test
  files; M2-I2-08 covers P5's workflow E2E) rather than one large bundle —
  this preserves reviewability and lets P4 and P5 acceptance gates fail
  independently. Vertical slice: outcome is the complete agent
  behavior — safe routing, destructive-tool HITL, fallback resilience,
  workflow runtime — running end-to-end against all 5 shipped workflows.
---

# Iteration 2: Safety and Workflow

**Milestone:** M2 — tools-safety-workflow
**Goal:** `agent/safety.py` implements the three `safety_gate` branches (`single` / `two_step` / `disabled`); `tool_selector` sets `state.pending_confirmation` on destructive tools and the static `interrupt_before=["tool_executor"]` (from M1-I2-04) pauses the graph; `POST /mapi/ai/v1/confirm` Flask route resumes the graph via `Command(resume=…)` with audit-write regardless of approve/deny; R-override defensive routing walks a model-card-defined `fallback_chain:` on tool-call parsing failures; `agent/workflow_executor.py` is the body of the `workflow_step_planner` node and applies the step's `tools=[...]` allowlist plus `{prev.field}` substitution against the source resolved by [[OQ-005-prev-field-substitution-source]]; `_export_investigation` is reimplemented as a projection from `state.investigation`; all 5 shipped workflows pass an end-to-end test through the fully wired graph.

**Estimated Effort:** ~30-50h (~4-6 calendar days at solo pace; proposal sizes P4+P5 at ~3d but historical drift on M1 suggests M-bunched iterations land closer to the high end)

## Prerequisites

- M2 Iteration 1 complete (or pass-with-concerns): all 16 direct tools + MCP tools registered via `AuditedTool`; pagination + `core:next_page` operational; M2-I1-06 acceptance gate green.
- M1 ready: graph topology compiled with the 7 stubbed nodes and `interrupt_before=["tool_executor"]`; `state.pending_confirmation`, `state.safety_mode`, `state.routing_attempts`, `state.workflow_ctx`, `state.investigation` fields and reducers (M1-I1-04 / M1-I1-05 / M1-I1-06) in place.
- ADR-007 (M1-I1-02) landed — its defensive-routing-mitigation prescription is **content-binding** on M2-I2-04 (per M1 review-milestone watch item).

## Documentation references consulted during planning

- Upstream proposal (binding for all P4 + P5 directives): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L350-L420`
- Proposal Architecture § (safety-gate three-mode contract, HITL pattern): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L55-L185`
- Proposal Risks § (R-override defensive routing, R-checkpointer-eventual-consistency): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L558-L569`
- Proposal motivating examples (destructive-tool HITL anchor): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L25-L35`
- Proposal research notes — R1 synthesis (default-model decision; small-Ollama flakiness drives R-override fallback chain): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/prop-langgraph-0513/research-notes/02-synthesis-and-boundary.md`
- Audit-report §2.4 (motivating evidence for the destructive-tool HITL): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/prop-langgraph-0513/audit-report.md`
- ADR-007 (defensive-routing-mitigation prescription — landed by M1-I1-02): `docs/adr/007-langgraph-orchestrator.md` (in-fork; same SHA after M1 lands)
- Current tool manifest (P4.2 destructive-flag amendment target): `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/config/tools/manifest.yml`
- Current workflow YAMLs (5 files; P5.1 runtime executor target): `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/config/workflows/` — `alert_triage.yml`, `file_investigation.yml`, `investigate_alert.yml`, `investigate_connection.yml`, `investigate_weird.yml`
- Legacy tools= allowlist enforcement (P5.1 cites as equivalent reference): `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/agent/loop.py:L110-L118`
- Legacy `{prev.field}` substitution (P5.1 cites as equivalent reference): `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/agent/loop.py:L259-L270`
- Legacy `_export_investigation` (P5.2 reimplements as projection): `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/agent/loop.py:L151-L202`
- LangChain `with_structured_output()` + Issue #36349 empty-response context (external, retrieved 2026-05-21): `https://github.com/langchain-ai/langchain/issues/36349`
- LangGraph `Command(resume=…)` reference (external, retrieved 2026-05-21): `https://langchain-ai.github.io/langgraph/concepts/human_in_the_loop/`

## Proposal anchors

- P4.1 § SafetyGate as graph nodes — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L354-L366`
- P4.2 § Destructive-tool HITL — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L368-L375`
- P4.3 § R-override defensive routing — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L376-L387`
- P4 § Deliverables checklist — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L388-L395`
- P5.1 § YAML → runtime executor — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L402-L407`
- P5.2 § Investigation export as projection — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L408-L412`
- P5 § Deliverables checklist — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L414-L418`

## Issues

### M2-I2-01: `safety_gate` three-branch implementation (`agent/safety.py`)

- **Description:** Create `api/project/ai/agent/safety.py` defining three `RunnableLambda`s — `safety_single`, `safety_two_step`, `safety_disabled` — that replace the M1-stubbed `safety_gate` node body. (a) `safety_single` makes one LLM call with the safety-suffix in the system prompt and returns a `ToolSelection` (Pydantic schema, M1-I1-04). (b) `safety_two_step` makes a router-model call to pick a tool name, then a default-model (or per-step-specified-model) call to fill params against the chosen tool's per-tool param schema; the router/default split is parameterized via `RunnableConfig` (`{"configurable": {"models": {"router": <BaseChatModel>, "default": <BaseChatModel>}}}`). (c) `safety_disabled` is a bypass — emits a conditional-edge signal so the graph routes directly to `tool_selector` without an LLM call. Wire all three into `compile_graph()` as a conditional-edge branch keyed on `state.safety_mode` (set by the upstream `router` node). Each branch must accept an `AgentState`, perform its work, and return a state update that the graph reducer can merge.
- **Labels:** `langgraph`, `model-routing`
- **Effort:** M (4-8 hr)
- **Blocks:** M2-I2-07
- **Blocked by:** M1-I2-04 (graph topology compile path), M1-I1-04 (`state.safety_mode`, `ToolSelection` schema), M2-I1-05 (`AuditedTool` wrapping must already be in place — tool calls inside `safety_two_step` flow through audited tools)
- **Open Questions:** —
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L354-L366`. The `safety_two_step` model split is a defining behavior of the migration vs. the legacy loop; keep the `RunnableConfig` pass-through explicit so per-step model overrides work end-to-end. Reuse the existing safety-suffix string from the legacy `agent/loop.py` system-prompt assembly rather than re-authoring — proposal Goals §3 calls out behavior parity.
- **Execution outcome (2026-06-09, commit `403543ec` on `prop-langgraph-0513/M2-I2-01`):** Landed. **8 files (1235 LOC added, 28 removed):** `agent/safety.py` (510 LOC, new) with `safety_single` / `safety_two_step` / `safety_disabled` `RunnableLambda`s; `agent/graph.py` (+84/−28) wires the three new nodes downstream of `safety_gate` (kept as thin pass-through per resolved-decision #4 option-i) and updates `_route_from_safety_gate` to branch on `state.safety_mode`; `agent/middleware/_schema.py` (136 LOC, new) ships the `compose_injected_schema(inner_schema, *, name_suffix="WithInjected")` helper with an idempotence sentinel attr; `agent/middleware/audit.py` (+39/−12) + `agent/middleware/pagination.py` (+10/−2) both now compose the args_schema instead of passing `inner.args_schema` verbatim; `tests/test_safety.py` (270 LOC, 7 tests, new), `tests/test_tools_invoke.py` (203 LOC, 6 tests, new), `tests/test_graph_topology.py` (+8/−3 — expected audit sequences updated to include the new `safety_single` entry that fires between `safety_gate.stub` and `tool_selector.stub` on the default `safety_mode="single"` path). **InjectedState defect (M2-I1-06 carryover) FIXED via option (a) — Pydantic schema composition.** `compose_injected_schema` rebuilds args_schema as a fresh `create_model()` carrying inner fields + `state: Annotated[AgentState, InjectedState]` + `tool_call_id: Annotated[str, InjectedToolCallId]`; both injected fields are optional at the schema level (`default=None` / `default=""`) so direct `.func(...)` callers still work, and `ToolNode._inject_state` now finds the markers on the wrapper's published `args_schema` instead of an empty inner. **🚧 Additional middleware adjustment surfaced during execution (NOT in spec, ratified):** `audit.py`'s internal `tool.invoke(kwargs, config=config)` call to the inner tool also needed routing through `inner.func(state=..., tool_call_id=..., **kwargs)` when the inner is itself a wrapper carrying injection markers — without this the canonical `audit_wrap(paginate(tool))` pipeline fails at the inner `.invoke()` call because LangChain's `InjectedToolCallId` enforcement requires a full ToolCall input shape. Detection via `args_schema` field inspection (`"state" in inner_fields and "tool_call_id" in inner_fields`); falls back to original `.invoke()` path for plain (non-wrapper) inner tools. This is the only path that keeps both wrappers composable AND ToolNode-invokable. M2-I2-02's subagent should be told the composition surface evolved if it adds a third wrapper layer. **Other ratified decisions:** (1) `safety_two_step` second-call model resolution: explicit `default` → falls back to `router` → falls back to `None` (returns empty params with `default_called=False` in the audit); a TODO marks the M2-I2-05 per-step-override hook point at the obvious extension site; (2) ToolSelection stash mechanism: `AIMessage.additional_kwargs["tool_selection"]` (per resolved-decision #8) — flows through `add_messages` reducer; downstream `tool_selector` (M2-I2-02) fishes via `state.messages[-1].additional_kwargs["tool_selection"]`; (3) `safety_disabled` returns ONLY `audit_trail` — no `ToolSelection` stash, no LLM call; conditional edge routes the `disabled` mode straight to `tool_selector`, which owns the selection LLM call once M2-I2-02 fills its body; (4) **`workflow_step_planner → safety_gate` edge kept** (closes M1-I2-04 Patch 9 carryover) — workflow steps must still pass through safety gating per legacy `loop.py` behavior. **Verification (in-worktree, py3.12 venv pinned to api/requirements.txt's 1.x set):** 13 new tests green (7 safety + 6 tools_invoke); **193/193** with the prior 180 M1+M2-I1 regression (excluding 7 async `test_integration.py` tests requiring live services — same baseline as M2-I1-06). InjectedState round-trip explicitly verified via `test_tool_node_invoke_round_trips_through_audit_wrapper` AND `test_tool_node_invoke_round_trips_through_audit_paginate_pipeline`. `compile_graph(MemorySaver())` produces 11 nodes (`__start__` + 7 original + 3 safety branches). `git status` clean post-commit. **Decisions M2-I2-02 inherits:** (a) the `tool_selector` stub still emits its M1 stub audit entry — your real body replaces it and reads the ToolSelection back via `state.messages[-1].additional_kwargs["tool_selection"]`; (b) `safety_disabled` does NOT stash a ToolSelection — `tool_selector` must handle that mode by performing the selection LLM call itself (the legacy `SafetyGate._acomb_disabled` path at `llm/safety.py:L52-L62` is the reference); (c) the `audit.py` inner-call routing through `inner.func` when the inner has injection markers is now load-bearing for any wrapper composition — if you add another middleware layer, follow the same detection pattern; (d) `AIMessage`-based stash flows through `add_messages` reducer, so multiple safety-gate passes append (don't replace) — `tool_selector` should always read the most recent stash via `state.messages[-1]` walk.

### M2-I2-02: Destructive-tool manifest amendment + `tool_selector` detection

- **Description:** Amend `api/project/ai/config/tools/manifest.yml` to (a) add `destructive: true` to the existing `arkime:export` entry (lines L49-L57 in the current file) and (b) add a new UI-level entry for `arkime:hunt_create` with `destructive: true` — the underlying direct-HTTP tool exists at `api/project/ai/agent/tools.py:L129-L140` (registration) and `:L350-L364` (request builder) per OQ-004's resolution. Suggested YAML shape and parameter descriptions live in the resolved OQ-004 file. Implement detection in `agent/safety.py` (or a small `agent/destructive.py` helper, depending on where module boundaries land cleanly): when `tool_selector` produces a `ToolSelection` whose `tool_name` matches a manifest entry with `destructive: true`, set `state.pending_confirmation = {tool, params, cost_estimate}`. Cost-estimate computation is best-effort per the proposal: for `arkime:export` (whose `service_tool` is `arkime:export_pcap`), use the search-result count from the preceding step if available in `state.investigation` or the most recent tool result; for `arkime:hunt_create`, emit `null` with `estimate_unavailable: true` (no reliable session count is available for payload-scanning hunts — per OQ-004's resolution). The static `interrupt_before=["tool_executor"]` (M1-I2-04) then pauses the graph automatically; this issue does not modify the interrupt configuration.
- **Labels:** `hitl`, `mcp`, `configuration`
- **Effort:** S (1-4 hr)
- **Blocks:** M2-I2-03, M2-I2-07
- **Blocked by:** M1-I1-04 (`state.pending_confirmation` schema), M1-I2-04 (interrupt_before wired), M2-I2-01 (`tool_selector` integration point)
- **Open Questions:** [[OQ-004-arkime-hunt-create-tool-shape]] (resolved 2026-05-26 — Option A: tool exists in `agent/tools.py:L129-L140`; manifest-only amendment)
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L368-L375` and motivating example at `L25-L35`. The cost-estimate contract is intentionally minimal — better cost estimation is named as "out of scope (future proposal)" in P4.2 text. Per OQ-004 resolution: `arkime:hunt_create` cost-estimate emits `null` with `estimate_unavailable: true` (no preceding session count is reliably available for payload-scanning hunts).

### M2-I2-03: Flask `POST /mapi/ai/v1/confirm` endpoint

- **Description:** Add a new Flask route `POST /mapi/ai/v1/confirm` in the existing `/mapi/ai/v1/*` blueprint accepting JSON body `{thread_id: str, approve: bool, modifications?: dict}`. Handler: load the paused graph state via `OpenSearchSaver.get_tuple({"thread_id": thread_id})`; if the state's `pending_confirmation` is null, return 409 (no pending interrupt); otherwise, optionally amend `params` from `modifications`, then call the compiled graph's `.invoke(Command(resume=approve), config={"configurable": {"thread_id": thread_id}})`. Append an `AuditEntry` to `state.audit_trail` recording the operator decision (approve/deny, the modifications dict, the operator's identity if available from request context) **regardless** of approve/deny. Return 200 with the resumed-graph response. Reuse the existing `/mapi/ai/v1/*` Flask blueprint conventions (auth, error shapes, JSON response envelope) rather than introducing a new pattern — proposal Goals §3 (behavior parity for callers) demands consistency. The new route lives in `api/project/ai/api/routes.py` (or wherever the existing `/mapi/ai/v1/*` routes are defined — confirm before placing).
- **Labels:** `hitl`, `flask-api`, `audit`
- **Effort:** M (4-8 hr)
- **Blocks:** M2-I2-07
- **Blocked by:** M2-I2-02 (`pending_confirmation` write path must exist), M1-I2-01 (OpenSearchSaver `get_tuple`)
- **Open Questions:** —
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L368-L375`. The "audit on deny too" requirement closes a real audit-trail gap — without it, a denied destructive action is invisible to incident response. Apply `refresh: "wait_for"` on the resume-path checkpointer write (R-checkpointer-eventual-consistency mitigation from M1-I2-01); the operator UI must see the post-resume state on the next poll, not eventually. **Race-condition note:** if two operators submit conflicting `/confirm` decisions against the same `thread_id` (e.g., approve then deny within the same write window), the second handler will see `state.pending_confirmation = None` (already cleared by the first resume) and return 409. Behavior is correct but low-frequency; document it in the route docstring so the second-operator UI surfaces "already resolved" rather than failing opaquely.

### M2-I2-04: R-override defensive routing + model-card `fallback_chain:` field

- **Description:** Extend `agent/safety.py` (or a sibling `agent/routing.py`, again per cleanest module boundary) so the `tool_selector` node's LLM call wraps with defensive routing per ADR-007's prescription. On any of: (a) tool-call parsing failure (empty `tool_calls` field, malformed JSON, validation error against `ToolSelection`); (b) empty `structured_response` per LangChain Issue #36349; (c) a throw from `with_structured_output()` — the node records a `RoutingAttempt` entry in `state.routing_attempts` (M1-I1-04 schema), reads the current model card's `fallback_chain: [<model-id>, ...]` field, and retries against the next model in the chain. If the chain exhausts without a parseable `ToolSelection`, emit a `core:fallback_exhausted` final-answer message with the structured failure trail (model IDs attempted, failure modes per attempt, original user query). Extend the model-card YAML schema (under `api/project/ai/config/models/` — the same schema file M1-I1-03 amends to add the `langchain_provider:` field; place the new `fallback_chain:` extension alongside that one to keep schema changes co-located) so each card carries an optional `fallback_chain: [<model-id>, ...]` field; populate it for the models named in the proposal — at minimum `ollama-llama-3_1-8b` → `anthropic-claude-haiku` fallback. The model-card loader (existing) gains validation for the new field; unknown fallback IDs raise at startup. Enforce a chain-length cap (proposal Risks does not name a hard cap, but 4-5 models is a reasonable default to prevent retry-storms in the unlikely event a card mis-declares a fallback that itself fallbacks to the primary).
- **Labels:** `model-routing`, `langgraph`, `configuration`
- **Effort:** M (4-8 hr)
- **Blocks:** M2-I2-07
- **Blocked by:** M1-I1-02 (ADR-007 — content-binding), M1-I1-03 (model-card `langchain_provider:` field added; this issue extends the same schema), M2-I2-01 (`tool_selector` integration point)
- **Open Questions:** —
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L376-L387` and ADR-007. The "ADR-007 content-binding" callout is from M1 review-milestone watch item (L57 / L177): the reviewer flagged that this issue's existence is the verification that ADR-007's defensive-routing prescription is honored — make sure the issue title and description visibly trace back to ADR-007.

### M2-I2-05: Workflow runtime executor (`agent/workflow_executor.py`)

- **Description:** Create `api/project/ai/agent/workflow_executor.py` exposing `execute_step(state: AgentState) -> dict` — the body of the M1-stubbed `workflow_step_planner` node. It reads the current step from `state.workflow_ctx` (M1-I1-04 schema), enforces the step's `tools=[...]` allowlist (mirroring the legacy `loop.py:110-118` pattern: the next `tool_selector` call is constrained to only the named tools), and applies `{prev.field}` substitution against the source resolved by [[OQ-005-prev-field-substitution-source]] before the substituted prompt is handed to the next graph node. No code generation. No per-workflow subgraphs. The 5 workflow YAML files (`api/project/ai/config/workflows/*.yml`) keep their existing format unchanged — the executor reads them via the existing YAML loader path. The function signature must match the `workflow_step_planner` stub's signature from M1-I2-04 so the topology binding is a one-line swap.
- **Labels:** `langgraph`, `configuration`
- **Effort:** M (4-8 hr)
- **Blocks:** M2-I2-08
- **Blocked by:** M1-I1-04 (`state.workflow_ctx`), M1-I2-04 (`workflow_step_planner` stub), M2-I1-05 (audited-tool registry — the allowlist constrains the audited tool set, not the legacy registry)
- **Open Questions:** [[OQ-005-prev-field-substitution-source]] (resolved 2026-05-26 — Option C: path-rewriting table in `workflow_executor.py`; YAMLs unchanged)
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L402-L407`. Per OQ-005 resolution: implement a `LEGACY_FIELD_MAPPING: dict[str, str]` table mapping the workflow-YAML `{prev.<flat-key>}` form to a dotted path into `state.investigation`, plus a resolver function preserving the legacy fallback string (`f"(no {field_name} found yet)"`) and list-flattening (`", ".join(...)`) semantics. Three unique paths to map at planning time (`network.community_id`, `source.ip`, `rootId`); right-hand-side IR paths finalize once M1-I1-05 lands the `InvestigationDelta` shape. M2-I2-08's workflow E2E tests verify the mapping.

### M2-I2-06: Investigation export reimplemented as a projection

- **Description:** Replace the legacy `agent/loop.py:L151-L202` `_export_investigation()` function with a stateless projection from `state.investigation` (M1-I1-05 schema; M1-I1-06 reducer) into the same markdown format the legacy function emitted. The new projection function lives in `agent/workflow_executor.py` (alongside M2-I2-05's runtime executor) — both are step-end concerns of the workflow runtime. It is invoked from the `result_postprocessor` node at workflow end (or the `workflow_advance` node, depending on which is the workflow-terminal handler; verify against the M1-I2-04 topology). `MALCOLM_INVESTIGATIONS_DIR` keeps the markdown drop for backwards compatibility — `list_investigations` / `get_investigation` MCP tools continue to work without changes. No env-var gate; default-on behavior matches the legacy.
- **Labels:** `langgraph`, `configuration`
- **Effort:** S (1-4 hr)
- **Blocks:** M2-I2-08
- **Blocked by:** M1-I1-05 (InvestigationDelta schema), M1-I1-06 (`_investigation_reducer`), M2-I2-05 (workflow_executor module exists)
- **Open Questions:** [[OQ-006-investigation-ir-markdown-retention]] (resolved 2026-05-21)
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L408-L412`. OQ-006 (in `open-questions/resolved/`) confirms the markdown drop is preserved verbatim — Option A. The legacy function body at `agent/loop.py:L151-L202` is the format reference; the projection must produce byte-equivalent output for the same `InvestigationDelta` stream so existing analyst handoff workflows are unaffected.

### M2-I2-07: P4 test coverage — safety modes + destructive interrupt + fallback routing

- **Description:** Create three test files: (a) `tests/test_safety_modes.py` — for each of the three branches (`single`, `two_step`, `disabled`), invoke the compiled graph with `state.safety_mode` set accordingly and assert the correct branch ran (per-branch span name and per-branch `AuditEntry` shape are the cheapest signals). The `two_step` branch test asserts the router-model and default-model are called separately (use two distinct `RunnableLambda` mocks). (b) `tests/test_destructive_interrupt.py` — invoke the graph with a request that triggers a destructive tool; assert (i) `state.pending_confirmation` is populated before the interrupt, (ii) `interrupt_before` pauses the graph at `tool_executor`, (iii) `POST /mapi/ai/v1/confirm` with `approve=true` resumes and the tool runs, (iv) `approve=false` aborts and an `AuditEntry` records the denial. (v) Modification path: `approve=true` with `modifications={"some_param": "new_value"}` resumes with amended params and the amendment shows up in the audit entry. (c) `tests/test_fallback_routing.py` — induce a tool-call parsing failure (mock model returns malformed JSON), assert `state.routing_attempts` accumulates correctly, assert the chain walks through configured fallback models, assert the chain walks **at most once** through each fallback model (no double-retry against the same model — guards against retry-storms if a card mis-declares its fallback), assert `core:fallback_exhausted` final answer emits when the chain is exhausted. All tests use `MemorySaver` (not `OpenSearchSaver`) for graph state — same isolation pattern as M1-I2-07.
- **Labels:** `langgraph`, `hitl`, `model-routing`, `testing`
- **Effort:** M (4-8 hr)
- **Blocks:** —
- **Blocked by:** M2-I2-01, M2-I2-02, M2-I2-03, M2-I2-04
- **Open Questions:** —
- **Notes:** Cite proposal P4 deliverables `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L388-L395`. The Flask-route test (`POST /mapi/ai/v1/confirm`) uses Flask's test client against the existing app factory — pattern off the conventions in the current `/mapi/ai/v1/*` test suite if any exists; if not, the test client setup is one of the test-fixture costs absorbed in this issue's M estimate. Three test files in one issue keeps the P4 acceptance gate (safe routing + HITL + fallback) atomic — see sizing rationale.

### M2-I2-08: P5 acceptance — `tests/test_workflows.py` (5 workflows E2E)

- **Description:** Create `api/project/ai/tests/test_workflows.py`. For each of the 5 shipped workflow YAMLs (`alert_triage.yml`, `file_investigation.yml`, `investigate_alert.yml`, `investigate_connection.yml`, `investigate_weird.yml`), instantiate the compiled graph (`MemorySaver` + mock model + audited tool registry), drive a workflow start-to-finish, and assert: (a) the `workflow_step_planner` node loads the right step at each iteration; (b) the `tools=[...]` allowlist is enforced — a `ToolSelection` for a tool outside the allowlist is rejected before reaching `tool_executor`; (c) `{prev.field}` substitution resolves correctly per the OQ-005 resolution; (d) end-of-workflow markdown export lands in a tempdir-`MALCOLM_INVESTIGATIONS_DIR`, byte-equivalent to the legacy `_export_investigation` output for the same fixture `InvestigationDelta` stream — **timestamp handling**: the legacy function embeds `datetime.datetime.now().isoformat()` in the markdown body (`loop.py:164`) and `datetime.datetime.now().strftime("%Y%m%d-%H%M%S")` in the filename (`loop.py:156`), so the test must either freeze time via `freezegun`/`mock.patch('datetime.datetime')` or compare modulo the timestamp field; (e) `state.investigation` carries the canonical IR after the run. Mock model returns deterministic `ToolSelection`s scripted per workflow so the test is reproducible. **This is the milestone's overall acceptance gate** — if this test is green, M2 is functionally complete and ready for M3 cutover.
- **Labels:** `langgraph`, `testing`, `audit`
- **Effort:** M (4-8 hr)
- **Blocks:** —
- **Blocked by:** M2-I2-05, M2-I2-06, M2-I2-07 (P4 must pass first — `test_workflows.py` does not re-test P4 paths, but exercises them implicitly)
- **Open Questions:** —
- **Notes:** Cite proposal P5 deliverables `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L414-L418`. This issue's scope is intentionally bounded to the 5 *currently shipped* workflows — no new workflow content is authored here. M3-P7.1 (14-query benchmark) is the next acceptance milestone above this and is out of scope for M2.

## Iteration completion criteria

- [ ] All 8 issues closed.
- [ ] `agent/safety.py`, `agent/workflow_executor.py`, `api/project/ai/config/tools/manifest.yml` amendment, `/mapi/ai/v1/confirm` Flask route, model-card `fallback_chain:` schema extension all exist; lint/type-check clean.
- [ ] `tests/test_safety_modes.py`, `tests/test_destructive_interrupt.py`, `tests/test_fallback_routing.py`, `tests/test_workflows.py` all green against `MemorySaver` with a mock model.
- [ ] Manual smoke: a destructive-tool request through the live compose stack (a) pauses the graph, (b) waits on `POST /mapi/ai/v1/confirm`, (c) resumes correctly with an audit entry written regardless of decision.
- [ ] All 5 shipped workflows pass an end-to-end run with byte-equivalent investigation markdown output vs. the legacy `_export_investigation` baseline.
- [ ] ADR-007's defensive-routing prescription (R-override fallback chain) is verifiably honored — the test_fallback_routing.py case asserts the chain walk for the documented primary→fallback model pair.
