---
title: "Iteration 2: Acceptance and Docs"
type: note
permalink: prop-langgraph-0513/planning/m3-cutover-and-acceptance/iteration-2-acceptance-and-docs
sop-version: 1.3
tags: [planning, milestone-3, iteration]
sizing-rationale: >
  Eight issues — within the 6–10 per-iteration target. No L outliers;
  the iteration is a tight cluster of M and S work because each issue
  maps to one already-named proposal artifact (benchmark fixture, test
  file, doc patch, ADR finalize). Two S-rated issues (M3-I2-02 fallback-
  model benchmark, M3-I2-06 integration-test skip-decorator) sit below
  the strict 8h floor — both are focused single-concern changes
  consistent with the initiative-wide S-issue pattern. P7 benchmark work
  is split into two issues (M3-I2-01 primary, M3-I2-02 fallback) rather
  than one large bundle — this preserves reviewability and lets the
  primary-model acceptance gate fail independently from the fallback-
  model floor. P7 test files are split into four issues (E2E workflow,
  HITL resume, checkpoint resume, integration skip-decorator) rather
  than bundled — same reviewability + parallel-execution rationale. P8
  documentation work is split into two issues (M3-I2-07 supersession
  patches + SOP deletion, M3-I2-08 operator docs + ADR-007 finalization)
  so the supersession-patch application is reviewable as a single change
  separate from the operator-facing doc rewrites. Vertical slice:
  outcome is the full proposal acceptance — 14-query benchmark passes
  ≥-baseline gate, every shipped workflow runs E2E through the migrated
  graph, HITL + checkpoint-resume round-trip green, all 14 supersession
  patches applied to proposal text, fork-local SOP case-study deleted,
  AI_BRANCH_OVERVIEW.md + ADR-007 finalized.
---

# Iteration 2: Acceptance and Docs

**Milestone:** M3 — cutover-and-acceptance
**Goal:** Re-run `api/project/ai/tests/benchmark_models.py` against the migrated graph: `ollama-llama-3_1-8b` (the new default) achieves routing accuracy ≥ `llama-3_2-3b` (the prior default) on the same 14-query set, and Anthropic Claude Haiku (the fallback floor) achieves ≥ 95% routing accuracy; the new `results.jsonl` is committed. Four new test files land — `tests/test_e2e_workflow.py` exercises every shipped workflow end-to-end through the real `_tool_executor` (post M3-I1-01); `tests/test_hitl_resume.py` proves the destructive-tool interrupt + `/confirm`-resume round-trip end-to-end; `tests/test_checkpoint_resume.py` proves an `OpenSearchSaver`-backed thread paused mid-workflow can be resumed in a new process via the same `thread_id`; `tests/test_integration.py` gets a `@pytest.mark.skip_if_no_external_mcp` decorator so the external-MCP-on-8086/8087 failure mode is surfaced cleanly. Documentation lands: all 14 supersession patches (Patches 1–14 in `docs/ai-integration/proposals/prop-langgraph-0513/supersession-patches.md`) are applied to the proposal text and to the affected upstream docs; the fork-local `new-idea-investigation` v0.1 SOP tree at `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/malcolm-fork-sop-recreation-2026-05-08/` is deleted; `docs/ai-integration/AI_BRANCH_OVERVIEW.md` is updated with the new `/confirm` route + HITL flow, the new `OPENSEARCH_VERIFY_SSL` / `langchain_provider:` / `fallback_chain:` env-var + model-card-field surface, the MCP streamable-HTTP port + config, and the `malcolm_ai_threads-*` / `malcolm_ai_audit-*` / `malcolm_ai_traces-*` index name conventions; `docs/adr/007-langgraph-orchestrator.md` is finalized with post-implementation realities (status → Implemented; append a "Post-implementation realities" section capturing the M1/M2/M3 execution-discovered deviations).

**Estimated Effort:** ~26-56h (~3-7 calendar days at solo pace; proposal sizes P7+P8 at ~2d but the M2 calibration signal — milestone effort midpoint exceeded proposal by ~45% — pushes the realistic estimate toward the high end; the test-file work (M3-I2-03/04/05) is the largest single block; the dependency-chain shape (most-parallel-fan-out → M3-I2-08 solo acceptance gate) keeps wall-clock manageable)

## Prerequisites

- M3 Iteration 1 complete (or pass-with-concerns): real `_tool_executor` body, real `_workflow_advance` body, Flask routes + MCP `ask`/`workflow` driving the graph, hand-rolled loop + legacy models + legacy safety + `ToolRegistry` shim all deleted, `tests/test_routes.py` acceptance gate green.
- M2 complete: 278/278 tests + 5/5 live HITL smoke GREEN; supersession patches 1-14 catalogued in `supersession-patches.md` (12-14 added during M2 Phase 3 deferred verification).
- M1 ready: ADR-007 already exists at `docs/adr/007-langgraph-orchestrator.md` (landed M1-I1-02); this iteration *finalizes* it, does not create it.
- Operator-environment: live OpenSearch + at least one runnable Ollama model + an Anthropic API key on the box are required for the benchmark issues (M3-I2-01, M3-I2-02); decide before issue start whether to run the benchmarks in a CI worker or the dev box. Per session-handoff #3 the API container rebuild may be needed before M3-I2's checkpoint-resume work — defer the decision to issue-time.

## Documentation references consulted during planning

- Upstream proposal (binding for all P7 + P8 directives): `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L462-L521`
- Proposal Risks § (R-override mitigation — benchmark is the acceptance gate; R-default-model — resource-implication doc landing surface): `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L558-L569`
- Proposal Success criteria § (criteria #1, #2, #3, #4, #5, #6, #7, #8 all verified or referenced in this iteration): `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L571-L580`
- Proposal Open questions OQ-R2 (Gemma 4 vs Llama 3.1 8B — defer to P7 benchmark, data-driven; this iteration's M3-I2-01 is the trigger surface): `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L587-L588`
- Current benchmark harness (P7.1 re-run target): `github.inl.gov:SMART/malcolm@c639e740:api/project/ai/tests/benchmark_models.py` + `api/project/ai/tests/benchmark_results/` (prior `results.jsonl` is the ≥-baseline reference)
- Current integration tests (P7.2 skip-decorator target — broken external-MCP expectation): `github.inl.gov:SMART/malcolm@c639e740:api/project/ai/tests/test_integration.py`
- Existing supersession patches (14 patches catalogued): `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/prop-langgraph-0513/supersession-patches.md`
- Affected upstream docs (P8.1 patch targets):
  - `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/malcolm-ai-integration.md` (L510 reversal marker)
  - `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/AI_BRANCH_OVERVIEW.md` (L296 + general updates per P8.3)
  - `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/onboarding-05-08-2026.md` (L30, L54, L213 — append-only)
  - `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/README.md` (intro rewrite + broken link)
  - `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/rafe-notes.md` (strike any-llm gateway item)
- Fork-local SOP case-study tree (P8.2 deletion target — preserved in AIGENTIC hub): `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/sops/research-and-proposal-authoring/case-studies/malcolm-fork-sop-recreation-2026-05-08/`
- ADR-007 (P8.3 finalization target; landed M1-I1-02): `github.inl.gov:SMART/malcolm@c639e740:docs/adr/007-langgraph-orchestrator.md`
- M2-I2-08 `test_workflows.py` (PRIOR-ART reference — M3-I2-03 builds on this; the difference is M3-I2-03 exercises the real `_tool_executor` from M3-I1-01, not a monkeypatched stub): `github.inl.gov:SMART/malcolm@c639e740:api/project/ai/tests/test_workflows.py`
- M2-I2-03 `test_confirm_endpoint.py` + M2-I2-07 `test_destructive_interrupt.py` (PRIOR-ART references — M3-I2-04 builds on both; the difference is M3-I2-04 exercises a process-restart scenario via `OpenSearchSaver`, not a single-process MemorySaver test): `github.inl.gov:SMART/malcolm@c639e740:api/project/ai/tests/test_confirm_endpoint.py` + `api/project/ai/tests/test_destructive_interrupt.py`
- M1-I2-03 `test_opensearch_saver.py` (PRIOR-ART reference — M3-I2-05 builds on its live-OS fixture pattern): `github.inl.gov:SMART/malcolm@c639e740:api/project/ai/tests/test_opensearch_saver.py`

## Proposal anchors

- P7.1 § Re-run the 14-query benchmark — `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L466-L471`
- P7.2 § Integration test sweep — `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L472-L477`
- P7 § Deliverables checklist — `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L479-L483`
- P8.1 § Doc supersession patches — `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L491-L499`
- P8.2 § Delete the fork-local new-idea-investigation SOP — `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L501-L503`
- P8.3 § Operator-facing docs — `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L505-L514`
- P8 § Deliverables checklist — `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L516-L521`

## Issues

### M3-I2-01: Re-run 14-query benchmark for primary model (`ollama-llama-3_1-8b`)

- **Description:** Run `api/project/ai/tests/benchmark_models.py` against the migrated stack with `ollama-llama-3_1-8b` as the candidate primary model. Acceptance criterion per proposal P7.1 + R-override mitigation: routing accuracy ≥ `llama-3_2-3b`'s recorded accuracy in the prior `benchmark_results/results.jsonl` on the same 14-query set. Commit the new `results.jsonl` (rename or version the old one — see Notes). The benchmark drives the graph via `compile_graph()` (post M3-I1-01 wiring) so routing-accuracy measurement reflects the real production code path, not a mocked path. If the gate FAILS (primary accuracy < baseline), this issue PAUSES and the iteration triggers an OQ-007 promotion (Gemma 4 vs Llama 3.1 8B — proposal OQ-R2 at `:L587-L588` ready for promotion; data-driven Gemma-4 spike replaces the primary if Ollama's compose-stack version supports Gemma 4). On gate pass, the result + commentary (per-query accuracy, latency p50/p95, token counts) is captured in the issue's Execution-outcome bullet for the supersession-patch trail.
- **Labels:** `benchmark`, `model-routing`
- **Effort:** M (4-8 hr) — the benchmark itself is ~10-15 min of wall-clock per model on a warm Ollama; the time sinks are (a) preparing the benchmark to drive the migrated graph (the legacy benchmark used the hand-rolled loop), (b) per-query failure-mode analysis if the gate is close to failing.
- **Blocks:** M3-I2-08
- **Blocked by:** M3-I1-01 (real `_tool_executor`), M3-I1-03 (`/ask` Flask route — the benchmark may call into the route or it may call `compile_graph()` directly; confirm at issue start)
- **Open Questions:** OQ-R2 (Gemma 4 vs Llama 3.1 8B trade-off) — **contingent**: only promoted to OQ-007 if this issue's benchmark fails the ≥-baseline gate. At planning time the OQ stays in the carried-over-from-proposal list, NOT in `open-questions/active/`.
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L466-L471` and proposal success criterion #4 (`L576`). The "same 14-query set" condition is binding — do NOT add new queries here (that's a follow-up benchmark, not this issue's scope). Re the prior `results.jsonl`: the existing file lives at `api/project/ai/tests/benchmark_results/results.jsonl`; rename it to `results-pre-langgraph.jsonl` and commit the new one as `results.jsonl`. The R-default-model resource implication (`L563`) must be captured in the issue's outcome — note the per-query Ollama latency at the dev-box baseline. **Open follow-up (if surfaced):** if Anthropic Claude Sonnet is also re-benchmarked as a "premium fallback", make that a separate post-M3 issue — it's NOT in this iteration's scope.

### M3-I2-02: Benchmark Anthropic Claude Haiku as fallback floor (≥95% routing accuracy)

- **Description:** Re-run `benchmark_models.py` with `anthropic-claude-haiku` as the model under test. Per proposal P7.1 (`:L470`): Haiku is the fallback floor — must achieve ≥ 95% routing accuracy as a hard threshold. Same 14-query set as M3-I2-01. Same results commitment path (`benchmark_results/results.jsonl` accumulates both rows; the file is JSON-lines, so this is an append). Per proposal Risks §R-override (`L562`): Haiku is the second model in the proposal's named fallback chain `ollama-llama-3_1-8b → anthropic-claude-haiku`; a failure here means the WHOLE chain is unreliable, not just the primary. On gate fail, this issue PAUSES and triggers a same-iteration discussion (raise an OQ for the broader fallback strategy — out of scope for this proposal's revision pass, but the gate IS the proposal's commitment).
- **Labels:** `benchmark`, `model-routing`
- **Effort:** S (1-4 hr) — the benchmark harness reuse from M3-I2-01 means this is a fixture swap + a re-run; the only new work is the Anthropic API key handling + the 95% threshold assertion.
- **Blocks:** M3-I2-08
- **Blocked by:** M3-I2-01 (benchmark harness must be migrated to drive the new graph first; this issue rides on that infrastructure)
- **Open Questions:** —
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L470` and proposal success criterion #4 (`L576`). The Anthropic API key handling: existing `connections.py` env-var conventions (`ANTHROPIC_API_KEY`) — do NOT introduce a new key; do NOT commit the key. The 95% threshold is a hard floor — if Haiku scores below, the proposal's defensive-routing mitigation is structurally weakened and a separate strategy proposal is needed.

### M3-I2-03: `tests/test_e2e_workflow.py` — every shipped workflow runs end-to-end through real `_tool_executor`

- **Description:** Create `api/project/ai/tests/test_e2e_workflow.py`. For each of the 5 shipped workflow YAMLs (`alert_triage.yml`, `file_investigation.yml`, `investigate_alert.yml`, `investigate_connection.yml`, `investigate_weird.yml`), drive `compile_graph()` (with `MemorySaver` for isolation; backing-service responses stubbed at the httpx layer via `respx` or equivalent — see Notes for the rationale) and assert: (a) every step in the workflow YAML is reached (i.e. the `step_idx` walks 0 → len(steps)-1); (b) the tool allowlist is enforced (out-of-allowlist `ToolSelection` is rejected and routed to the `tool="unknown"` graceful no-op path landed in M3-I1-01); (c) `{prev.field}` substitution resolves correctly per OQ-005's LEGACY_FIELD_MAPPING (re-verify against the new IR after the real `_tool_executor` populates `state.investigation.artifacts`); (d) the final state's `state.investigation.findings` carries one entry per executed step; (e) `MALCOLM_INVESTIGATIONS_DIR` (set to a tempdir per-test) receives the markdown projection at workflow end. **This differs from M2-I2-08's `test_workflows.py`** in two ways: (i) M2-I2-08 monkeypatched `_tool_executor` to bypass real dispatch; M3-I2-03 exercises the REAL `_tool_executor` from M3-I1-01; (ii) M2-I2-08 used a `_ScriptedModel` to drive deterministic `ToolSelection`s; M3-I2-03 should reuse that pattern OR optionally exercise a real Ollama model behind a `@pytest.mark.slow` decorator (default-skip) — keep the deterministic-script path as the default fast-test path.
- **Labels:** `langgraph`, `testing`
- **Effort:** M (4-8 hr) — five per-workflow tests + the httpx stub-server fixture; the M2-I2-08 fixture corpus is reusable but the assertions shift from "node was reached" to "tool was actually dispatched + audit-logged".
- **Blocks:** M3-I2-08
- **Blocked by:** M3-I1-01 (real `_tool_executor`), M3-I1-02 (`_workflow_advance` body + per-step model override), M2-I2-08 (`test_workflows.py` fixture corpus to reuse)
- **Open Questions:** —
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L472-L477` (P7.2 first bullet) and proposal success criterion #5 indirectly (`L577` is checkpoint resume; this issue is workflow-runtime correctness, not resume). **Decided-during-planning (Notes-level, NOT an OQ):** backing-service responses are stubbed at the httpx layer rather than running real OpenSearch/Arkime/Malcolm-API/NetBox services. Reasoning: (a) the integration tests covering the real backing services are M3-I2-06's `test_integration.py` territory (with the skip-decorator); (b) deterministic stubbed responses keep these tests CI-fast; (c) M2-I2-08 already proved the workflow EXECUTOR semantics with mocked tool dispatch — this issue extends to PROVING the real-`ToolNode` dispatch path didn't break the executor's contract. The `respx` library or `httpx.MockTransport` are both viable; the existing dependency surface should drive the choice.

### M3-I2-04: `tests/test_hitl_resume.py` — destructive-tool interrupt + `/confirm`-resume round-trip

- **Description:** Create `api/project/ai/tests/test_hitl_resume.py`. End-to-end test of the destructive-tool HITL flow that M2 shipped, now driven through the real M3 caller surface (Flask `/ask` or `/workflow` to start, Flask `/confirm` to resume). Test groups: (a) **Approve path**: drive `/ask` (or `/workflow` with `alert_triage.yml`) into a destructive-tool selection (`arkime:export_pcap` or `arkime:hunt_create`), assert the response carries `paused_at: "destructive_confirmation_required"` + `thread_id` + `pending` (the M3-I1-03 shape); POST `/confirm` with `approve=true`; assert the resumed graph executes the tool, the `state.audit_trail` carries the operator approval entry, and the final state has `state.pending_confirmation = None`. (b) **Deny path**: same start, POST `/confirm` with `approve=false`; assert the tool is NOT executed, the audit entry records the denial, the final state's `state.pending_confirmation = None`. (c) **Amend-and-approve path**: same start, POST `/confirm` with `approve=true, modifications={"<param>": "<new_value>"}`; assert the tool executes with the amended params, the audit entry records both the original and amended params (the M2-I2-03 `result_summary` shape). (d) **Double-resolve path**: POST `/confirm approve=true`; assert success; POST `/confirm approve=true` again with the same thread_id; assert STRICT 409 `{"error": "already_resolved", ...}` (this is the M2-I2-03 follow-up tightening — see M3-I1-01's pending_confirmation-clearing contract). Uses live `OpenSearchSaver` (not `MemorySaver`) so the test exercises the same write-path the production graph uses; reuses the M1-I2-03 live-OS fixture pattern.
- **Labels:** `hitl`, `flask-api`, `testing`
- **Effort:** M (4-8 hr) — four test groups; the live-OpenSearch fixture is the main effort sink (env-var setup, refresh="wait_for" handling, cleanup).
- **Blocks:** M3-I2-08
- **Blocked by:** M3-I1-01 (real `_tool_executor` clears `pending_confirmation`), M3-I1-03 (real `/ask`/`/workflow` routes for the start side)
- **Open Questions:** —
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L472-L477` (P7.2 second bullet) and proposal success criterion #3 (`L575`). Re-uses M2-I2-03's `test_confirm_endpoint.py` patterns (`_set_confirm_graph_for_tests` + autouse-reset fixture); the key difference is the test STARTS via `/ask` or `/workflow` (not via direct `compile_graph().invoke(...)`) so the full caller-surface path is exercised. The `OpenSearchSaver` fixture pattern from M1-I2-03 is the reference — same env-var setup (`PYTEST_OPENSEARCH_*`), same `refresh="wait_for"` reliance, same cleanup. Tag with `@pytest.mark.opensearch` (the marker M1-I2-03's tests use; M2 noted the marker is unregistered — register it in `pyproject.toml`/`pytest.ini` as a one-line follow-up in this issue if not already done).

### M3-I2-05: `tests/test_checkpoint_resume.py` — `OpenSearchSaver` round-trip across process restarts

- **Description:** Create `api/project/ai/tests/test_checkpoint_resume.py`. Proves a thread paused mid-workflow can be resumed in a NEW process via the same `thread_id`. Test shape: (a) **Process A** drives `/workflow` with `investigate_alert.yml` until a destructive tool fires the interrupt; capture `thread_id` and the persisted checkpoint via `OpenSearchSaver.get_tuple(...)`. (b) Simulate a process restart: tear down the in-test graph singleton, build a NEW graph instance bound to the same `OpenSearchSaver` (same OS client, same index prefix `malcolm_ai_checkpoints`). (c) **Process B (the new graph)** receives a POST `/confirm` with the captured `thread_id` and `approve=true`; assert resumption succeeds, the workflow continues from the post-interrupt step, and the final state's `state.investigation.findings` is identical to a single-process run of the same workflow (modulo timestamps). (d) Negative case: corrupt the persisted checkpoint (e.g., delete the `pending_writes` sub-document); assert the resume fails gracefully with a clear error rather than silently producing a wrong result. Per proposal R-checkpointer-eventual-consistency (`L564`): the test must observe the `refresh: "wait_for"` semantic — between the put and the new-process read, the test should not need to `sleep()`; if it does, that's an `OpenSearchSaver` defect (M2 Phase 3 fixes covered the known race conditions, so this test is also a regression catch).
- **Labels:** `langgraph`, `checkpointer`, `testing`
- **Effort:** M (4-8 hr) — the process-restart simulation is the trickiest part; "new graph instance bound to same saver" is implementable with a fixture that explicitly rebuilds rather than reuses the singleton.
- **Blocks:** M3-I2-08
- **Blocked by:** M3-I1-01 (real `_tool_executor`), M3-I1-03 (real `/workflow`)
- **Open Questions:** —
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L472-L477` (P7.2 third bullet) and proposal success criterion #5 (`L577`). Reuses M1-I2-03's live-OS fixture pattern + M2 Phase 3's saver-correctness regression test (`test_put_writes_upserts_on_missing_parent`) — this issue is essentially that regression test scaled to the full workflow lifecycle. The "corrupted checkpoint" negative case is the failure-mode coverage that's hardest to surface in normal unit tests; do not skip it. Tag with `@pytest.mark.opensearch` (same marker as M3-I2-04). **Open follow-up (if surfaced):** if the process-restart simulation reveals saver behaviors that the M2 Phase 3 fixes didn't cover (a known unknown), surface as a Patch-15 supersession candidate and add to `supersession-patches.md`.

### M3-I2-06: `tests/test_integration.py` — `@pytest.mark.skip_if_no_external_mcp` decorator

- **Description:** Add a `@pytest.mark.skip_if_no_external_mcp` marker (or `@pytest.mark.skipif(<probe>, ...)` pattern, choose the cleaner one) to the existing `api/project/ai/tests/test_integration.py` tests that depend on external MCP servers running on ports 8086 / 8087 (per audit §2.13.R: those community MCPs don't exist in the current stack and never have). The decorator probes for the servers (e.g., a quick TCP-port-open check on 8086/8087 with a short timeout) and skips with a clear message if absent — so the failure mode is "skipped, external MCP not running" rather than the current "test failed, connection refused". Register the marker in `pyproject.toml` or `pytest.ini`. **Out of scope per proposal P7.2:** fixing the missing community MCPs is explicitly NOT in this proposal's scope — only the surfacing of the skip path.
- **Labels:** `mcp`, `testing`, `configuration`
- **Effort:** S (1-4 hr) — small marker addition + one-time probe-function authoring + per-test decoration.
- **Blocks:** —
- **Blocked by:** —
- **Open Questions:** —
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L472-L477` (P7.2 first bullet's `tests/test_integration.py` clause). Per proposal text: "the missing community MCPs are out of scope (the proposal does not fix this), but does add a `@pytest.mark.skip_if_no_external_mcp` decorator to make the failure mode obvious." Register the marker — the unregistered `@pytest.mark.opensearch` from M1-I2-03 emits warnings; do not perpetuate the pattern. **Open follow-up (paperwork):** while editing `pyproject.toml`/`pytest.ini`, register the existing `@pytest.mark.opensearch` and `@pytest.mark.unit` markers if still unregistered (the session-handoff #4 carryover).

### M3-I2-07: Apply Patches 1-14 to proposal text + affected upstream docs + delete fork-local SOP case-study

- **Description:** Two related changes that land together as a single commit per the supersession-patches contract: (a) **Apply all 14 supersession patches** catalogued in `docs/ai-integration/proposals/prop-langgraph-0513/supersession-patches.md`. Patches 1-6 are stabilization-time edits to upstream docs (`malcolm-ai-integration.md`, `AI_BRANCH_OVERVIEW.md`, `onboarding-05-08-2026.md`, `proposals/README.md`, `rafe-notes.md`). Patches 7-14 are M1/M2 execution-discovered amendments to the proposal text itself (`langgraph-migration-05-13-2026.md`). The patches' "Land via" sections each name a specific revision target; follow those. Patch 7 is **superseded by Patch 11** (strike Patch 7 from the proposal-text revision). Each patch's `[ ]` Applied checkbox in `supersession-patches.md` flips to `[x]` with the commit SHA. (b) **Delete the fork-local `new-idea-investigation` v0.1 SOP** per OQ-8 resolution (proposal `:L501-L503` + supersession Patch 6). The entire tree `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/malcolm-fork-sop-recreation-2026-05-08/` is removed. Per supersession Patch 6's text: it is preserved in the AIGENTIC hub as a case study; the in-repo copy is redundant. **Single-commit landing** for both changes (one commit, two changesets) — the supersession-patch trail and the SOP deletion are linked by Patch 6.
- **Labels:** `supersession`, `documentation`
- **Effort:** M (4-8 hr) — 14 patch applications spread across 7 files; the per-patch read-find-edit cycle is the time sink. Most patches are ≤10 lines; Patches 11, 12, 13, 14 (the M2-era ones) carry the most complex text.
- **Blocks:** M3-I2-08
- **Blocked by:** —
- **Open Questions:** —
- **Notes:** Cite proposal anchors `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L491-L503` (P8.1 + P8.2). The "single-commit landing" decision is a planning-time call to prevent inconsistent intermediate state (a Patch-6 land without the SOP delete, or vice versa, would briefly contradict itself). Verify each patch's "Land via" field is honored — some say "next proposal-text revision" (proposal text edit), others say "next upstream-doc revision" (upstream-doc edit); the supersession-patches.md table at `:L309+` is the authoritative checklist. If a patch references a line number that has drifted since the patch was written, locate the equivalent text by content-match and update both the patch's anchor AND the applied change in the proposal. **Carryover from supersession-patches.md:** ALL 14 patches must be applied; no defer-with-rationale entries exist today, so this is a clean sweep.

### M3-I2-08: `AI_BRANCH_OVERVIEW.md` + `ADR-007` finalization (milestone acceptance gate)

- **Description:** Two final-mile documentation changes that lock the M3 milestone closed: (a) **`docs/ai-integration/AI_BRANCH_OVERVIEW.md`** receives the operator-facing rewrite per proposal P8.3 (`:L505-L514`). Document: the new `/confirm` route + HITL flow (M2-I2-03 + M3-I1-04); the new `OPENSEARCH_VERIFY_SSL` env var honoring (M2-I1-01 + connections.py); the new `langchain_provider:` model card field (M1-I1-03); the new `fallback_chain:` model card field (M2-I2-04); the MCP streamable-HTTP port + config (M2-I1-02 + the new README.md at `api/project/ai/mcp/README.md`); the index name conventions for `malcolm_ai_checkpoints-*` (note: proposal text says `malcolm_ai_threads-*` but the M1-I2-01 landing chose `malcolm_ai_checkpoints-*` — supersession Patch 10 may rename this; align with the landed reality, not the proposal-original name), `malcolm_ai_audit-*`, and `malcolm_ai_traces-*`. Correct the "No LangChain/LangGraph" historicization claim at L296 (Patch 2, applied by M3-I2-07). Per audit §2.9: correct any feature-count discrepancies in the same pass. (b) **`docs/adr/007-langgraph-orchestrator.md`** is finalized with post-implementation realities. The ADR landed in M1-I1-02 with Status `Accepted`; this issue flips it to `Implemented` and appends a "Post-implementation realities" section capturing: the langchain-* ecosystem 1.x bump (M2-I1-03 + Patch 11), the InjectedState wrapper-schema-composition fix (M2-I2-01), the saver upsert + retry corrections (M2 Phase 3 + Patches 12/13), the OTel callback wiring + traces template (M2 Phase 3 + Patch 14), the `langchain_provider:` longer-form naming (Patch 8), the InvestigationDelta singular-not-list framing (Patch 8 footnote), the `workflow_step_planner → safety_gate` edge confirmation (Patch 9), the OQ-005 LEGACY_FIELD_MAPPING resolution (M2-I2-05), the `fallback_chain` model_lookup-callable opt-in discriminator (M2-I2-04). **This issue is the milestone acceptance gate** — if AI_BRANCH_OVERVIEW + ADR-007 are landed and reflect the true post-implementation state, M3 advances to `executed` (or `executed, production-ready end-to-end` after Phase 3 deferred verification, per M2 precedent).
- **Labels:** `documentation`, `supersession`
- **Effort:** M (4-8 hr) — AI_BRANCH_OVERVIEW is a substantive rewrite spanning multiple subsections; ADR-007 finalization is appending a section + a Status flip. The work is largely transcription from the supersession-patches and per-iteration outcome bullets accumulated across M1/M2/M3-I1.
- **Blocks:** —
- **Blocked by:** M3-I2-01, M3-I2-02, M3-I2-03, M3-I2-04, M3-I2-05, M3-I2-06, M3-I2-07 (every prior issue contributes a fact that this issue's docs reflect)
- **Open Questions:** —
- **Notes:** Cite proposal anchors `github.inl.gov:SMART/malcolm@c639e740:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L505-L521` (P8.3 + P8 deliverables) and proposal success criterion #8 (`L580`): "`docs/adr/007-langgraph-orchestrator.md` exists and matches the implementation reality post-migration." The "matches the implementation reality" condition IS the acceptance gate — ADR-007's Post-implementation realities section must enumerate every execution-discovered deviation (supersession Patches 7-14 are the canonical list). **Decided-during-planning (Notes-level, NOT an OQ):** ADR-007 finalization is a STATUS flip + APPEND, not a rewrite. ADRs are historical records by convention; the original "Accepted" version stays intact, and the post-implementation realities go in a new section. This avoids re-litigating ADR-007's original framing. **Open follow-up (paperwork):** if the `malcolm_ai_threads-*` → `malcolm_ai_checkpoints-*` rename surfaces as a real divergence (proposal text vs landed reality), surface as supersession Patch 15 in `supersession-patches.md` and apply in this issue's same commit (rather than deferring to a future revision).

## Iteration completion criteria

- [ ] All 8 issues closed.
- [ ] `benchmark_results/results.jsonl` contains entries for both `ollama-llama-3_1-8b` and `anthropic-claude-haiku` against the same 14-query set; primary ≥ baseline gate green; Haiku ≥ 95% floor green.
- [ ] `tests/test_e2e_workflow.py` green — all 5 shipped workflows pass through real `_tool_executor`.
- [ ] `tests/test_hitl_resume.py` green — approve / deny / amend-and-approve / strict-409 double-resolve paths all pass with live `OpenSearchSaver`.
- [ ] `tests/test_checkpoint_resume.py` green — process-restart resume of a mid-workflow paused thread succeeds; corrupted-checkpoint negative case fails gracefully.
- [ ] `tests/test_integration.py` skips cleanly when external MCPs absent — no false failures; new marker registered in `pyproject.toml`/`pytest.ini`.
- [ ] All 14 supersession patches applied (`supersession-patches.md` checklist all `[x]`); fork-local `new-idea-investigation` SOP case-study tree deleted; landing commit references both.
- [ ] `docs/ai-integration/AI_BRANCH_OVERVIEW.md` reflects the post-M3 reality across all P8.3 surface bullets (`/confirm` route, env vars, model-card fields, MCP HTTP, index names).
- [ ] `docs/adr/007-langgraph-orchestrator.md` Status flipped to `Implemented`; "Post-implementation realities" section appended; every supersession Patch 7-14 noted in the section.
- [ ] No imports of `agent/loop.py`, legacy `agent/models.py`, `llm/safety.py`, or `ToolRegistry` shim anywhere in the codebase — re-run M3-I1-06's grep audit as a regression check (proposal success criterion #1).
- [ ] M3 milestone gate green: full regression test suite (M1 + M2 + M3 unit + M3 integration) all green; production-ready end-to-end (Phase 3 deferred-verification path — operator-environment smoke against the live compose stack) completes successfully (or is explicitly deferred per the M2-precedent rationale).
