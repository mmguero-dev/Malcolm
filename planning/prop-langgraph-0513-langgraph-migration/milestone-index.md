---
title: Milestone Index — prop-langgraph-0513-langgraph-migration
type: note
permalink: prop-langgraph-0513/planning/milestone-index
sop-version: 1.3
initiative: prop-langgraph-0513-langgraph-migration
proposal: docs/ai-integration/proposals/langgraph-migration-05-13-2026.md
last-updated: 2026-06-08
---

# Milestone Index — LangGraph Migration (prop-langgraph-0513)

Master status dashboard for the LangGraph migration initiative. Sourced from the stable proposal at `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md` (12.5d aggregate effort across P1–P8).

## Status lifecycle

`not-started` → `in-progress` → `cycles-defined` → `reviews-complete` → `ready` (or `ready-with-override`)

## Milestones

| ID | Name | Goal | Dependencies | Status | Folder |
|----|------|------|--------------|--------|--------|
| M1 | graph-substrate | Foundation deps & ADR-007 landed; `AgentState`, `OpenSearchSaver`, and graph topology run end-to-end against a mock model and emit OTel spans. (P1-P2, ~3.5d) | — | executed (all iterations done; M1-I1 + M1-I2 acceptance gates GREEN) | [M1-graph-substrate/](M1-graph-substrate/) |
| M2 | tools-safety-workflow | Direct + MCP tools wired through `AuditedTool` and pagination middleware; `SafetyGate`, destructive-tool HITL, and R-override fallback routing operational; workflow runtime executor passes all 5 shipped workflows end-to-end. (P3-P5, ~5.5d) | M1 | ready | [M2-tools-safety-workflow/](M2-tools-safety-workflow/) |
| M3 | cutover-and-acceptance | Flask `/mapi/ai/v1/*` and MCP `ask`/`workflow` driven by the new graph; hand-rolled loop deleted; 14-query benchmark ≥ baseline; doc supersession patches applied. (P6-P8, ~3.5d) | M2 | not-started | [M3-cutover-and-acceptance/](M3-cutover-and-acceptance/) |

**Total**: 12.5d aggregate effort across 3 milestones (matches proposal Implementation Summary).

## Concurrency

Maximum concurrent in-progress milestones: **1** (solo execution on the `langchain-poc` branch; sequential cutover per the proposal's Architecture section).

## Cross-milestone dependencies (summary)

| From | To | Reason |
|---|---|---|
| M1 | M2 | M2's tool wiring (`@tool` decorators, `AuditedTool` factory, MCP client) requires the `AgentState` schema and graph topology landed in M1. The graph's `tool_executor` node cannot bind tools until P2.3 ships. |
| M1 | M2 | M2's safety gate as graph nodes (P4.1) requires the M1 graph compile path. |
| M1 | M2 | M2's workflow executor (P5.1) drives the `workflow_step_planner` node which is defined in M1. |
| M2 | M3 | M3's caller migration (P6.1, P6.2) drives the *fully wired* graph — Flask and MCP need every node (router, safety_gate, tool_selector, tool_executor, workflow_step_planner, etc.) to be functional and pointed at audited+gated tools. |
| M2 | M3 | M3's benchmark acceptance (P7.1) measures end-to-end routing accuracy through the M2 stack. |

## Phase → milestone mapping

| Phase | Effort | Milestone |
|---|---|---|
| P1 (Foundation & dependencies) | ~1.5d | M1 |
| P2 (State, graph, OpenSearchSaver) | ~2d | M1 |
| P3 (Tools — direct + MCP coexistence) | ~2.5d | M2 |
| P4 (Safety, audit, HITL) | ~2d | M2 |
| P5 (Workflow runtime executor) | ~1d | M2 |
| P6 (Caller migration — Flask + MCP) | ~1.5d | M3 |
| P7 (Acceptance — benchmarks & integration) | ~1.5d | M3 |
| P8 (Documentation & supersession) | ~0.5d | M3 |

## Decision history

- **2026-05-20** — milestone count and split resolved via [OQ-001](open-questions/resolved/OQ-001-milestone-split.md) (3-milestone Option A). Inherited from proposal OQ-R1.
- **2026-05-21** — M2 advanced to `in-progress`. Phase 4 iteration planning kicked off with a 2-iteration split (mirrors M1): I1 *tools-and-audit* (P3, ~2.5d) and I2 *safety-and-workflow* (P4+P5, ~3d). Rationale: each iteration ends with a runnable artifact; I2 absorbs P5 (~1d) because alone it would sit below the per-iteration issue floor and its inputs (tools registered via `AuditedTool`) come from I1, not from P4.
- **2026-05-21** — M2 advanced to `cycles-defined`. Both iteration files drafted (14 issues total: I1 has 6, I2 has 8). Two OQs raised during planning (OQ-004 blocks M2-I2-02; OQ-005 blocks M2-I2-05) — both have ≤45-min read-only spike paths to resolution. [OQ-006](open-questions/resolved/OQ-006-investigation-ir-markdown-retention.md) promoted from proposal-phase OQ-R4 and resolved immediately (proposal P5.2 text binding). Ready for Phase 5 (iteration review loop).
- **2026-05-26** — Both M2 open questions resolved via parallel Explore-agent spikes (findings cross-checked by direct `grep`). [OQ-004](open-questions/resolved/OQ-004-arkime-hunt-create-tool-shape.md) → Option A (tool exists in `agent/tools.py:L129-L140`; M2-I2-02 is manifest-only, stays S-scoped). [OQ-005](open-questions/resolved/OQ-005-prev-field-substitution-source.md) → Option C (path-rewriting table in `workflow_executor.py`; YAMLs unchanged; 3 unique paths to map). Cross-cutting fix in the same change: iteration files corrected from `config/workflows/` and `config/tools/manifest.yml` to `api/project/ai/config/workflows/` and `api/project/ai/config/tools/manifest.yml` (caught during OQ verification). M2 has zero blocking OQs; ready to advance into Phase 5 (iteration review loop).
- **2026-05-26** — Phase 5 (iteration review loop) ran a two-round loop on both iterations; M2 stays at `cycles-defined` until Phase 6 (milestone review) completes — SOP lifecycle reserves `reviews-complete` for the post-milestone-review state.
- **2026-06-05** — **M1-I1 Docker verification PASS** against `ghcr.io/idaholab/malcolm/api:26.04.1` (Python 3.14.4): all 10 new/upgraded deps install cleanly into the actual API base image; `python -c "import langgraph, langchain_mcp_adapters"` returns cleanly; all 9 pinned packages comply with their constraints (including `pydantic==2.13.4` satisfying the existing `>=2.7.2,<3.0.0` pin). The M1-I1-01 agent's `--dry-run` resolution exactly matched in-container reality. Last open M1-I1 completion-criteria item now ✅; M1-I1 fully done.
- **2026-06-05** — **M1-I1 (foundation-and-state) execution complete on branch `prop-langgraph-0513/M1-I1`.** All 7 issues landed across 7 feature branches, each merged via `--no-ff` (M1-I1-01 `44ad7f92`, M1-I1-02 `d056fb24`, M1-I1-03 `46151560`, M1-I1-04 `7a74acd4`, M1-I1-05 `fb065fef`, M1-I1-06 `ae68f4aa`, M1-I1-07 `483e4e1a`). Worktree etiquette honored throughout: each issue executed in its own short-lived worktree branched off `prop-langgraph-0513/M1-I1`, parent merged back, worktree pruned. Subagents ran Rounds 1+2 in parallel (M1-I1-01∥03, then M1-I1-02∥04 after 01's deps landed); Rounds 3–5 ran sequential (05→06→07) due to dependency chain. Two pin/value deviations from the proposal text were ratified during execution and recorded as supersession-patch candidates: (i) `langchain-mcp-adapters` pin loosened to `>=0.2.0,<0.2.2` (proposal pin `>=0.2.2,<0.3` conflicts with `langchain-core>=0.3,<0.4`); (ii) model-card `langchain_provider` values use the `langchain_*` prefix instead of the proposal's bare `ollama`/`anthropic` to match package names and disambiguate. **Iteration completion criteria** all checked except API container rebuild (file edits landed; Docker rebuild deferred to user — pip `--dry-run` resolution PASSED with no transitive conflicts). 111 unit tests passing locally (`test_state_reducers.py` 21 + `test_model_card_schema.py` 90 parametrized assertions). M1-I2 (graph-and-checkpoint) not yet executed.
- **2026-05-26** — Phase 6 (milestone review) complete; verdict `ready` (see `M2-tools-safety-workflow/review-milestone.md`). All three blocking OQs resolved (no `risk-acceptance-log.md` needed); 100% rule holds at iteration boundary with no gap/overlap; ADR-007 content-binding visibly honored at M2-I2-04; M1→M2 inbound and M2→M3 outbound handoffs well-defined and locatable in concrete files. Milestone advanced through `reviews-complete` to **`ready`** in one step (terminal state). Effort midpoint (~66h ≈ ~8d) moderately exceeds proposal's ~5.5d for P3+P4+P5 — flagged as a calibration signal for M3 sizing, not a blocker. Two acknowledged minor carryovers from Phase 5 are recorded as recommendations, not gating: (a) I1 header effort range stays at conservative `~20-32h` framing; (b) I2 preamble ADR-007 reference is a bare path pending M1-I1-02 landing. **Round 1** verdicts: both iterations `pass-with-concerns`. I1 had 4 REQUIRED-for-pass findings (audit-doc target-path errors, `agent/connections.py` → `connections.py` path fix, stdio/HTTP current-state mis-statement, `OPENSEARCH_VERIFY_SSL` vs `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION` env-var naming) plus 7 applied recommended fixes. I2 had 2 soft-warn findings (preamble manifest path, M2-I2-02 conditional pruning) plus 4 applied minor refinements. Both Round-1 reviews archived as `-r1.md` with `Superseded by:` headers. **Round 2** verdicts: both iterations `pass` — verified against on-disk content at SHA `5284be80`, OQ bidirectional linkage intact, 15-dimension checklist clean. Two acknowledged non-blocking carryovers: (a) I1 header effort range stays at `~20-32h` conservative end (vs. full per-issue sum `~56h`); (b) I2 preamble ADR-007 reference is a bare path pending M1-I1-02 landing — re-anchor post-M1. Ready for Phase 6 (milestone review).
- **2026-06-08** — **M1-I2 (graph-and-checkpoint) execution complete on integration branch `prop-langgraph-0513/M1-I2`, fast-forwarded into `langchain-poc` at HEAD `360a568f`.** All 7 issues landed across 7 feature branches, each merged via `--no-ff` (M1-I2-01 `4d5f00fb`, M1-I2-02 `6894513c`, M1-I2-03 `5c478c27`, M1-I2-04 `77beb1d7`, M1-I2-05 `fc939714`, M1-I2-06 `4a0fbd12`, M1-I2-07 `e52a0efe`). Worktree etiquette held throughout: each issue executed in its own short-lived worktree branched off the integration branch; merged via `--no-ff`; per-issue worktrees pruned. **Round dispatch:** Round 1 = M1-I2-01 solo (L-scoped saver); Round 2 = M1-I2-02 ∥ M1-I2-04 (bootstrap + topology, disjoint files); Round 3 = M1-I2-03 ∥ M1-I2-05 ∥ M1-I2-07 (saver tests, OTel exporter, graph e2e — three-way parallel against the live opensearch:3.5.0); Round 4 = M1-I2-06 solo (Langfuse secondary, serial after M1-I2-05). **Acceptance gate (M1-I2-07): 7 e2e tests PASS** against `MemorySaver` with mock model — single-step + workflow-mode branches verified; `interrupt_before=["tool_executor"]` confirmed; `Command(resume=...)` path works; reducer accumulation monotonic. **Live OS verification (M1-I2-03):** 8 integration tests PASS against in-compose opensearch:3.5.0; mutation-sanity confirmed (`refresh: "wait_for"` test flakes 5/5 when the saver setting is mutated). **Live OS verification (M1-I2-05):** 17 spans landed in `malcolm_ai_traces-*` with full Data Prepper field shape from a single graph invocation; `MALCOLM_AI_TRACING_DISABLED=true` returns NoOp without registering. **Ratified deviations / supersession-patch candidates:** (i) M1-I2-04 wired `workflow_step_planner → safety_gate` (workflow runs still pass through safety gating per step) — proposal L274-L287 doesn't explicitly diagram this edge; M2 should confirm or re-route; (ii) `version` field on checkpoint docs is a hash-of-prefix `long` (not a strict counter), so `list()` ordering uses the `checkpoint_id` keyword sort (langgraph ULID guarantee); (iii) single rollover-style `{prefix}-000001` index pattern, deferring ISM/rollover to a post-M1 follow-on; (iv) Langfuse exporter uses OTLP HTTP via the already-pinned `opentelemetry-exporter-otlp` meta — no new `langfuse` package added (closes proposal OQ-6). **Operator-environment commit (`d1c59eeb` on `langchain-poc`):** `./scripts/auth_setup` + `./scripts/configure` ran on the dev box; the regenerated `docker-compose-dev.yml` / `docker-compose.override.yml` / `docker-compose.yml` were committed as a separate prep commit with explicit user opt-in, plus a `127.0.0.1:9200:9200` direct port-forward on the opensearch service so host-side pytest fixtures can reach the cluster. Fresh checkouts still need `./scripts/auth_setup && ./scripts/configure` + a manual keystore bootstrap (the opensearch container's `create_host_path: false` bind mount on `opensearch/opensearch.keystore` doesn't auto-create; one-off `docker run` with `OPENSEARCH_PATH_CONF=/keystore opensearch-keystore create` covers it). **Iteration completion criteria all checked** (see iteration-2 file). **Carryovers (non-blocking):** API container rebuild + Dashboards eyeball + live Langfuse verification deferred at operator's request — none are M1-gating. **M1 milestone complete.** M2 (tools-safety-workflow) was already at `ready` per its 2026-05-26 milestone review; M2 execution can begin in a new session.
