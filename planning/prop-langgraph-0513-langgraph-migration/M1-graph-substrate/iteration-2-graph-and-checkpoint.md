---
title: "Iteration 2: Graph and Checkpoint"
type: note
permalink: prop-langgraph-0513/planning/m1-graph-substrate/iteration-2-graph-and-checkpoint
sop-version: 1.3
tags: [planning, milestone-1, iteration]
sizing-rationale: >
  Seven issues — within 6–10 per-iteration target. M1-I2-01 (OpenSearchSaver)
  is the sole L outlier; rationale: BaseCheckpointSaver has four required
  methods with non-trivial OpenSearch atomicity (`_seq_no`/`_primary_term`)
  semantics, and SPIDR splitting (one issue per method) would create
  artificial PR boundaries and violate the noun test. Two S-rated issues
  (M1-I2-02 bootstrap, M1-I2-06 Langfuse exporter) sit below the strict 8h
  floor; these are intentional below-8h work packages consistent with the
  initiative-wide pattern (focused single-concern changes that would harm
  reviewability if merged). M1-I2-05 (OTel `_bulk` exporter) was promoted
  from S to M during OQ-003 resolution (2026-05-21) — the custom `_bulk`
  exporter is meaningfully more work than the otherwise-trivial OTLP
  one-liner the proposal had assumed. Vertical slice: outcome is a runnable
  graph with persistence + tracing exercised by an end-to-end test.
---

# Iteration 2: Graph and Checkpoint

**Milestone:** M1 — graph-substrate
**Goal:** `OpenSearchSaver` round-trips checkpoints against the in-compose OpenSearch; `agent/graph.py` `compile_graph()` produces a runnable `StateGraph` with all 7 nodes stubbed (and `interrupt_before=["tool_executor"]` configured); OTel spans emit to `malcolm_ai_traces-*` for a sample run; an end-to-end test through the graph with a mock model is green.
**Estimated Effort:** ~3-5d (one developer, focused; revised in round-2 review to reconcile with one L + three M + three S issues)

## Prerequisites

- Iteration 1 complete: `agent/state.py` with reducers, deps installed, ADR landed.

## Documentation references consulted during planning

- Upstream proposal (binding for all P2.2/P2.3/P2.4 directives): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L262-L297`
- Proposal Risks section (R-checkpointer-eventual-consistency drives `refresh: "wait_for"`): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L558-L569`
- Compose-override history (audit found pyyaml was added in commit `d559f28e`): `github.inl.gov:SMART/malcolm@5284be80:docker-compose.override.yml`
- Existing test layout (where new test files slot in): `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/tests/`
- LangGraph `BaseCheckpointSaver` interface (external, retrieved 2026-05-20): `https://langchain-ai.github.io/langgraph/reference/checkpoints/`
- LangGraph `add_messages` reducer reference (external, retrieved 2026-05-20): `https://langchain-ai.github.io/langgraph/reference/graphs/#langgraph.graph.message.add_messages`

## Proposal anchors

- P2.2 § OpenSearchSaver — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L262-L273`
- P2.3 § Graph topology — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L274-L287`
- P2.4 § OpenSearch+OTel tracing wiring — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L288-L291`

## Issues

### M1-I2-01: Implement OpenSearchSaver (BaseCheckpointSaver subclass)

- **Description:** Create `api/project/ai/agent/checkpoint/__init__.py` and `api/project/ai/agent/checkpoint/opensearch_saver.py`. Subclass `langgraph.checkpoint.base.BaseCheckpointSaver`. Implement `put(config, checkpoint, metadata, new_versions)` with atomic write semantics via OpenSearch `_seq_no` / `_primary_term`; `get_tuple(config)` returning the latest checkpoint for a `thread_id`; `list(config, ...)` paged enumeration ordered by version desc; `put_writes(config, writes, task_id, task_path)` for resumability. All writes use `refresh: "wait_for"` on critical paths (HITL resume, audit append) per R-checkpointer-eventual-consistency mitigation. Ship `api/project/ai/agent/checkpoint/index_template.json` defining the `malcolm_ai_checkpoints-*` index mapping.
- **Labels:** `langgraph`, `checkpointer`, `infrastructure`
- **Effort:** L (1-3 days)
- **Blocks:** M1-I2-02, M1-I2-03, M1-I2-04
- **Blocked by:** M1-I1-01 (langgraph dep), M1-I1-04 (AgentState exists)
- **Open Questions:** —
- **Notes:** The proposal explicitly warns this is the heaviest single chunk in M1 — the `OpenSearchSaver` is built upfront because the alternative (in-memory then swap later) was rejected during OQ-1 resolution in the proposal phase. Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L262-L273`. Risk R-checkpointer-eventual-consistency lives here.
- **Execution outcome (2026-06-08, commit `4d5f00fb` on `prop-langgraph-0513/M1-I2-01`):** Landed. `agent/checkpoint/__init__.py` re-exports `OpenSearchSaver`; `opensearch_saver.py` (640 LOC) subclasses `langgraph.checkpoint.base.BaseCheckpointSaver` (langgraph 0.3.34) and takes an `opensearchpy.OpenSearch` client + `index_prefix` (default `"malcolm_ai_checkpoints"`, writes to `{prefix}-000001`, reads via `{prefix}-*` wildcard). **Doc shape:** `_id = "{thread_id}:{checkpoint_ns}:{checkpoint_id}"`; opaque payloads (`checkpoint`, `metadata`, `channel_versions`, each `pending_writes[i]`) stored as `{type, base64(data)}` from `JsonPlusSerializer.dumps_typed`. **Atomicity:** `put` uses `op_type=create` on first write, `if_seq_no` + `if_primary_term` on overwrite, `refresh: "wait_for"`. `put_writes` uses painless `_update` script with `(task_id, slot)` dedup (slot = `WRITES_IDX_MAP.get(channel, idx)`; negative slots overwrite, positive skip-existing) + `retry_on_conflict=3` + `refresh: "wait_for"`. `list` sorts by `version` desc then `checkpoint_id` desc; `before=` becomes a `range` filter on `version`. Async methods are `asyncio.to_thread` wrappers. **Local additions beyond spec:** (1) `CheckpointConflictError(RuntimeError)` defined locally — `langgraph.errors` 0.3.x has no checkpoint-conflict class; detection uses `opensearchpy.exceptions.ConflictError` + 409 fallback. (2) `put` overwrite preserves existing `pending_writes` by copying forward from the read `_source` (otherwise a resume-then-overwrite would wipe writes recorded between `put` and `put_writes`). (3) `version` field is a hash-of-prefix `long` derived from the checkpoint_id (not a strict monotonic counter) — M1-I2-03 ordering assertions should sort by `checkpoint_id` keyword (the langgraph ULID-prefix guarantee), not by `version`. **Verification:** live round-trip against opensearch:3.5.0 PASS — put 791 ms, get_tuple 10 ms, put_writes 1015 ms, list 168 ms (sub-second writes dominated by `refresh: "wait_for"` ≈ OpenSearch's 1s refresh interval, by design); MRO check PASS (`OpenSearchSaver -> BaseCheckpointSaver -> Generic -> object`); `index_template.json` parses with 10 mapped fields (`thread_id`, `checkpoint_ns`, `checkpoint_id`, `parent_checkpoint_id`, `ts`, `version`, `checkpoint`, `metadata`, `channel_versions`, `pending_writes`; the 4 opaque blobs `enabled: false`); concurrency-conflict simulation (two writers racing the same `_id`) raised `ConflictError` as expected via `_is_version_conflict`. **Decisions M1-I2-02/03/04 inherit:** (1) bootstrap PUTs `_index_template/malcolm_ai_checkpoints` with the shipped JSON then check-creates `malcolm_ai_checkpoints-000001` idempotently; (2) M1-I2-03 fixtures own client construction and inject the client into `OpenSearchSaver(client=..., index_prefix=...)`; (3) M1-I2-03 resumability tests assert `(task_id, slot)` dedup semantics (overwrite negative-slot specials, skip-existing positive); (4) sort by `checkpoint_id` keyword, not by `version`. **Open follow-ups (non-blocking):** `JsonPlusSerializer` emits a deprecation warning about `allowed_objects` defaults — M2/M3 should pass `allowed_objects='messages'` explicitly when forwarding the langgraph pin.

### M1-I2-02: Idempotent compose-startup bootstrap for checkpointer index

- **Description:** Add an idempotent bootstrap step to the API container's startup sequence that creates the `malcolm_ai_checkpoints-*` index template via the OpenSearch API if it doesn't exist. Gate behind `AI_CHECKPOINT_BOOTSTRAP_ON_START=true` (default false) so re-runs are explicit, and re-runs against an existing template are no-ops. Extend `docker-compose.override.yml` (or the API container's entrypoint) — choose whichever is the existing convention.
- **Labels:** `checkpointer`, `infrastructure`, `configuration`
- **Effort:** S (1-4 hr)
- **Blocks:** M1-I2-03
- **Blocked by:** M1-I2-01
- **Open Questions:** —
- **Notes:** Examine the existing startup conventions in the compose stack before deciding placement. Audit recorded that pyyaml had to be added to docker-compose.override.yml in commit `d559f28e` — that file is the right place to extend. Cite anchor `github.inl.gov:SMART/malcolm@5284be80:docker-compose.override.yml`.
- **Execution outcome (2026-06-08, commit `6894513c` on `prop-langgraph-0513/M1-I2-02`):** Landed. New `api/project/ai/agent/checkpoint/bootstrap.py` (156 LOC) reads env (`OPENSEARCH_URL`, `OPENSEARCH_CREDS_CONFIG_FILE`, `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION`, `AI_CHECKPOINT_INDEX_PREFIX`), builds an `opensearchpy.OpenSearch` client, PUTs `/_index_template/{prefix}` (upsert) with the JSON from M1-I2-01 (`index_patterns` rewritten to `["{prefix}-*"]` on PUT so the same module can bootstrap arbitrary prefixes), then check-creates `{prefix}-000001` (catches `resource_already_exists_exception` 400s as no-op). Uses `malcolm_utils.ParseCurlFile` when importable with an inline curlrc fallback. Override edit: api service `command:` gained `if [ "$$AI_CHECKPOINT_BOOTSTRAP_ON_START" = "true" ]; then PYTHONPATH=/malcolm/api python -m project.ai.agent.checkpoint.bootstrap 2>&1 || exit 1; fi;` between pip-install and gunicorn (double-`$$` escape so Compose doesn't interpolate); `AI_CHECKPOINT_BOOTSTRAP_ON_START=false` added to api `environment:` block. `|| exit 1` makes bootstrap failures loud (gunicorn won't start). **Verification:** live first-run against opensearch:3.5.0 PASS (template + index created, exit 0); second-run PASS (template upsert + "already exists; no-op", exit 0); smoke cleanup PASS; YAML parse PASS; `docker compose -f docker-compose.yml -f docker-compose.override.yml config` rc=0. **Local invocation caveat:** `python -m project.ai.agent.checkpoint.bootstrap` outside the container requires the full `api/requirements.txt` venv (`api/project/__init__.py` eagerly imports `dateparser`/`redis`/`flask`); the live smoke ran the module via direct file path to bypass. Inside the container all deps are present so the `python -m` invocation works. Unblocks M1-I2-03.

### M1-I2-03: Integration tests for OpenSearchSaver

- **Description:** Create `api/project/ai/tests/test_opensearch_saver.py`. Tests: (a) put-then-get round-trip preserves checkpoint payload, (b) list returns latest first, (c) `put_writes` survives a process restart — use a pytest fixture explicitly named `fresh_saver` that yields a `OpenSearchSaver` instance against a unique test-scoped index, and a second fixture `restarted_saver` that re-instantiates against the same index name to simulate the post-restart process boundary, (d) `refresh: "wait_for"` makes the next read deterministic. Tests run against the in-compose `opensearch` service (NOT against the external-MCP fixture used by `tests/test_integration.py` — that's broken per audit §2.13.R and explicitly out of scope here). Tests are decorated with a pytest marker (`pytest.mark.opensearch`) that skips them when OpenSearch is unreachable so the existing `tests/benchmark_models.py` workflow stays functional.
- **Labels:** `langgraph`, `checkpointer`, `testing`
- **Effort:** M (4-8 hr)
- **Blocks:** —
- **Blocked by:** M1-I2-02
- **Open Questions:** —
- **Notes:** Existing test layout: `api/project/ai/tests/` already has `benchmark_models.py`, `test_integration.py`, `test_widget_playwright.py`. The new file follows existing naming. Cite anchor `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/tests/test_integration.py` for the OpenSearch fixture pattern (if any).

### M1-I2-04: Graph topology compile_graph() with 7 stubbed nodes

- **Description:** Create `api/project/ai/agent/graph.py` with `compile_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph`. Define 7 nodes as `RunnableLambda` stubs: `router`, `workflow_step_planner`, `safety_gate`, `tool_selector`, `tool_executor`, `result_postprocessor`, `workflow_advance`. Each stub returns a deterministic state update so the graph can be exercised end-to-end without LLM calls or real tools. Wire the static `interrupt_before=["tool_executor"]` configuration. The conditional edges (router → workflow_step_planner vs safety_gate; safety_gate three-way branch; workflow_advance → loop vs terminate) are wired with the routing logic specified in the proposal. Real node implementations land in M2 — M1 ships the topology only.
- **Labels:** `langgraph`
- **Effort:** M (4-8 hr)
- **Blocks:** M1-I2-05, M1-I2-07
- **Blocked by:** M1-I1-04 (AgentState), M1-I2-01 (checkpointer signature)
- **Open Questions:** —
- **Notes:** This is the topology specification — the *shape* of the graph that M2 will fill in with real node bodies. Stubs must accept an `AgentState`, mutate it predictably, and return. Cite anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L274-L287`.
- **Execution outcome (2026-06-08, commit `77beb1d7` on `prop-langgraph-0513/M1-I2-04`):** Landed. `api/project/ai/agent/graph.py` (295 LOC) defines 7 stub nodes + 3 conditional-edge routers + `compile_graph(BaseCheckpointSaver) -> CompiledStateGraph` with static `interrupt_before=["tool_executor"]`. **Conditional edges wired per proposal L274-L287:** (1) `router → {workflow_step_planner | safety_gate}` on `workflow_ctx is not None`; (2) `safety_gate → tool_selector` (three-way placeholder where M2 introduces the `single`/`two_step`/`disabled` divergence — the branch function is structured as three explicit if-blocks so the divergence point is visually obvious); (3) `workflow_advance → {workflow_step_planner | END}` on `step_idx < len(steps)`. **Linear segment:** `tool_selector → tool_executor → result_postprocessor → workflow_advance`. **Decision flagged for M2 confirmation:** wired `workflow_step_planner → safety_gate` (workflow runs still pass through safety gating per step); proposal L274-L287 doesn't explicitly diagram this edge — if M2 wants workflow runs to bypass safety_gate, this is the re-route point. **Other decisions:** all 7 stubs emit `<node>.stub` audit entries (including `router`) so M1-I2-07's reducer-accumulation assertions can trace every node; `_thread_id_from_state` falls back to `routing_attempts[-1].model_id` (RoutingAttempt has no `thread_id` field per state.py L97-113) with `"stub-no-thread"` sentinel — M2 will source the real thread_id from `RunnableConfig`. **Verification:** smoke test PASS (compile, all 7 nodes present, `interrupt_before` pauses, resume completes); single-step branch reaches `safety_gate` (audit_trail = `[router.stub, safety_gate.stub, tool_selector.stub]`); workflow-mode branch reaches `workflow_step_planner` with `step_idx` bumped 0→1 then terminates; mypy `--ignore-missing-imports` clean. **Mermaid render quirk:** LangGraph 0.3.x adds an implicit `safety_gate → END` to the mermaid output because the conditional path_map only enumerates `tool_selector`; runtime behavior is correct (verified) — M2 polishes when the three-way divergence makes the path_map complete. **Decisions M1-I2-05/M1-I2-07 inherit:** (1) all 7 stubs emit `"<node>.stub"` audit entries — M1-I2-07 asserts the accumulation; (2) M1-I2-05 OTel callback handler can layer over the existing RunnableLambdas without topology changes; (3) smoke-test bootstrap stubs `project` as an empty package to bypass `api/project/__init__.py`'s Flask deps (mirrors the `api/conftest.py` pattern from M1-I1 post-exec).

### M1-I2-05: OTel SDK + `_bulk` exporter wiring for per-node spans

- **Description:** Wire `opentelemetry-sdk` in the agent module's bootstrap (a new `agent/tracing.py`). Configure a `TracerProvider` with a custom `SpanExporter` subclass that batches spans via `BatchSpanProcessor` and translates each batch into an OpenSearch `_bulk` request body, written to the `malcolm_ai_traces-*` index. Follow the OpenSearch Observability / Data Prepper trace schema for field names (so future Data Prepper or OTel Collector adoption requires no re-indexing). Add a LangGraph callback handler that emits one span per node entry/exit, tagging `node_name`, `thread_id`, `state_size`. Verify spans land in OpenSearch Dashboards for a manual graph invocation. **Resolution context**: the OTLP-vs-`_bulk` choice was resolved in [[OQ-003-opensearch-otlp-receiver]] — Malcolm's compose stack has no OTLP receiver (no Data Prepper, no OTel Collector, and the bundled OpenSearch image installs only `repository-s3`), so the `_bulk` direct-write path is the only viable option for M1.
- **Labels:** `langgraph`, `infrastructure`
- **Effort:** M (4-8 hr) — promoted from S in OQ-003 resolution; the `_bulk` custom exporter is more work than the would-be `OTLPSpanExporter` one-liner.
- **Blocks:** M1-I2-06
- **Blocked by:** M1-I1-01 (otel deps), M1-I2-04 (graph exists to trace)
- **Open Questions:** [[OQ-003-opensearch-otlp-receiver]] (resolved 2026-05-21)
- **Notes:** [[OQ-003-opensearch-otlp-receiver]] resolution (in `open-questions/resolved/`) documents the spike findings: OpenSearch base `3.5.0` (Dockerfile L1), no OTel plugin installed (Dockerfile L52-53), no Data Prepper or OTel Collector in compose. Cite anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L288-L291`.

### M1-I2-06: Langfuse secondary exporter (gated by LANGFUSE_* env)

- **Description:** Add an optional secondary OTel exporter that routes the same per-node spans to Langfuse when `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY`, and `LANGFUSE_SECRET_KEY` are all set. When any are unset, the exporter is not registered (no warnings, no errors — quiet no-op). Document the env vars in `config/process.env.example`.
- **Labels:** `langgraph`, `configuration`, `infrastructure`
- **Effort:** S (1-4 hr)
- **Blocks:** —
- **Blocked by:** M1-I2-05
- **Open Questions:** —
- **Notes:** This is OQ-6 from the proposal phase — already resolved as "yes, secondary export to Langfuse". Cite anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L290`.

### M1-I2-07: End-to-end test through graph with mock model

- **Description:** Create `api/project/ai/tests/test_graph_topology.py`. The test instantiates `compile_graph()` with a `MemorySaver` (NOT `OpenSearchSaver` — the latter has its own tests in M1-I2-03 and the topology test should not depend on infra), feeds an `AgentState` with a single user message, walks the graph through router → workflow_step_planner (or router → safety_gate, both branches tested) → tool_selector → (interrupted at tool_executor) → resume → result_postprocessor → END. Asserts: (a) state.audit_trail accumulates correctly via the reducer, (b) `interrupt_before` actually pauses at `tool_executor`, (c) `Command(resume=...)` resumes correctly. Mock model: a `RunnableLambda` that returns a fixed `ToolSelection` regardless of input.
- **Labels:** `langgraph`, `testing`
- **Effort:** M (4-8 hr)
- **Blocks:** —
- **Blocked by:** M1-I2-04
- **Open Questions:** —
- **Notes:** This is the iteration's *acceptance gate*. If this test passes, the graph topology is sound and M2's node-body work can build on it. Cite proposal Goals §6 and Deliverables checklist anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L292-L297`.

## Iteration completion criteria

- [ ] All 7 issues closed.
- [ ] `agent/checkpoint/opensearch_saver.py`, `agent/checkpoint/index_template.json`, `agent/graph.py`, OTel wiring all exist; lint/type-check clean.
- [ ] `tests/test_opensearch_saver.py` green against in-compose OpenSearch.
- [ ] `tests/test_graph_topology.py` green against `MemorySaver` with mock model.
- [ ] Manual smoke: a graph invocation produces spans observable in OpenSearch Dashboards.
- [ ] If LANGFUSE_* env vars are populated, spans also appear in Langfuse; otherwise no exporter is registered.
