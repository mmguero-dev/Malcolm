---
title: "Review: Iteration 2 — Graph and Checkpoint"
type: note
permalink: prop-langgraph-0513/planning/m1-graph-substrate/review-iteration-2-graph-and-checkpoint
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 2 — Graph and Checkpoint

**Milestone:** M1 — graph-substrate
**Reviewed:** 2026-05-20
**Round:** 1
**Verdict:** pass-with-concerns
**Superseded by:** [review-iteration-2-graph-and-checkpoint.md](review-iteration-2-graph-and-checkpoint.md) (round 2, 2026-05-20)

## Summary

The iteration is well-scoped, internally consistent, and ships a coherent vertical slice (runnable graph + checkpoint persistence + tracing + end-to-end test). All seven issues map cleanly onto P2.2–P2.4 of the upstream proposal. The OpenSearchSaver `L` outlier carries an inline sizing rationale that is plausible. A few non-blocking concerns: (1) the iteration estimate of ~2d is inconsistent with an `L` issue (1-3 days) plus six S/M issues — likely closer to 3-4d; (2) M1-I2-05 contains a small embedded research/spike ("verify OTLP receiver; if not, fall back to `_bulk`") that should ideally be resolved up-front or spun out; (3) there is no iteration-level "Documentation references consulted during planning" preamble, though per-issue anchoring is consistent.

## Goal Coverage

The iteration goal has four explicit deliverables. Each is mapped to issues:

- `OpenSearchSaver` round-trips checkpoints against in-compose OpenSearch → **M1-I2-01** (impl) + **M1-I2-02** (index bootstrap) + **M1-I2-03** (integration tests).
- `compile_graph()` produces a runnable `StateGraph` with 7 stubbed nodes and `interrupt_before=["tool_executor"]` → **M1-I2-04**.
- OTel spans emit to `malcolm_ai_traces-*` → **M1-I2-05** (primary) + **M1-I2-06** (Langfuse secondary; per proposal L290 and the resolved OQ-6).
- End-to-end test with mock model passes → **M1-I2-07**.

Coverage is complete; the 100% rule holds at iteration boundary. The completion criteria checklist at the bottom of the iteration file additionally requires a manual smoke check of spans in OpenSearch Dashboards — that is captured as part of M1-I2-05 acceptance.

One minor coverage observation: the goal references `malcolm_ai_traces-*` as the destination index, but **no issue creates an index template for the traces index** (analogous to the checkpoint template created by M1-I2-01). If OpenSearch auto-creates the index with default mapping that may be acceptable, but if structured fields (`node_name`, `thread_id`, `state_size`) need keyword vs text mapping for the manual dashboard verification to be useful, that mapping should be explicit. This is a soft gap, not a blocker.

## Issue Quality

Issue descriptions are uniformly strong — each names files to be created, function signatures or method names where applicable, the proposal section it traces to, and acceptance behavior. Specific notes:

- **M1-I2-01** — well-scoped; explicitly references `BaseCheckpointSaver`'s four required methods, atomic-write semantics (`_seq_no`/`_primary_term`), and `refresh: "wait_for"` mitigation. Good.
- **M1-I2-02** — appropriately defers placement choice to existing conventions; the audit note about `pyyaml`/commit `d559f28e` is a useful hint.
- **M1-I2-03** — concrete test enumeration (a)–(d). The pytest-marker skip-on-unreachable approach is a sensible compromise. One small ambiguity: "use pytest fixture that simulates restart by re-instantiating the saver against the same index" — recommend explicitly naming the fixture (`fresh_saver` or similar) to lock in the contract.
- **M1-I2-04** — the seven node names are enumerated and the conditional-edge logic is described at the level of "routing logic specified in the proposal." A developer following P2.3 (proposal L274-L287) will have what they need.
- **M1-I2-05** — see Risks below; this issue carries an embedded uncertainty ("if OpenSearch ships no OTLP receiver, fall back to `_bulk`"). That uncertainty should be resolved before this issue is started, or the issue should be split into a spike + impl.
- **M1-I2-06** — clean; quiet no-op pattern is well-stated.
- **M1-I2-07** — explicitly names this as the iteration's acceptance gate. Uses `MemorySaver` (not `OpenSearchSaver`) — good separation of concerns; `OpenSearchSaver` has its own tests in M1-I2-03.

## Dependency Analysis

The dependency graph for this iteration:

```
M1-I1-01 ──┬──> M1-I2-01 ──> M1-I2-02 ──> M1-I2-03
M1-I1-04 ──┤                  │
           └──> M1-I2-04 ─────┘──> M1-I2-07
                  │
M1-I1-01 ─────────┴──> M1-I2-05 ──> M1-I2-06
```

Verified against Iteration 1:

- **M1-I2-01 blocked-by M1-I1-01, M1-I1-04** — Iteration 1 declares M1-I1-01 (deps) blocks `M1-I2-01` and M1-I1-04 (AgentState) blocks `M1-I2-04`. Iteration 1 does **not** explicitly list M1-I2-01 in M1-I1-04's `Blocks` field. This is an inter-iteration bidirectional check failure on the forward direction: M1-I1-04 says it blocks `M1-I1-05, M1-I1-06, M1-I2-04` but **not M1-I2-01**, yet M1-I2-01 declares it is blocked by M1-I1-04. Since M1-I2-01 only uses `AgentState` for typing the checkpoint payload, this dependency is real and the missing entry is in Iteration 1's M1-I1-04 `Blocks` line, not here. **Action: fix in Iteration 1 (not this review's iteration file), or note explicitly in the review of Iteration 1.** Not blocking for this iteration's verdict.
- **M1-I2-04 blocked-by M1-I1-04, M1-I2-01** — M1-I1-04's `Blocks` field in Iteration 1 includes `M1-I2-04`. Correct. M1-I2-01's `Blocks` field in this iteration includes `M1-I2-02, M1-I2-03` but does **not** include M1-I2-04. Same forward-direction gap. **Action: M1-I2-01 `Blocks` field should also list M1-I2-04** (since M1-I2-04 is blocked-by M1-I2-01). Soft fix; the reverse linkage is intact.
- **M1-I2-05 blocked-by M1-I1-01, M1-I2-04** — Iteration 1 M1-I1-01 `Blocks` line includes `M1-I2-05`. Correct. M1-I2-04 `Blocks` includes `M1-I2-07` but not `M1-I2-05`. Same gap pattern. **Action: M1-I2-04 should also list M1-I2-05 in `Blocks`.**
- **M1-I2-07 blocked-by M1-I2-04** — M1-I2-04 lists `M1-I2-07` in `Blocks`. Correct.

Summary: forward-direction (`Blocks`) entries are systematically under-populated; reverse-direction (`Blocked by`) entries are complete and correct. No circular deps. No false dependencies. The under-population is a minor hygiene issue, not a blocker for execution since the `Blocked by` side is sufficient for scheduling.

## Effort Assessment

- **M1-I2-01: L (1-3 days)** — Plausible. Four BaseCheckpointSaver methods, each with OpenSearch interaction, optimistic concurrency via `_seq_no`/`_primary_term`, plus the index template JSON. The proposal explicitly labels this as the heaviest single chunk. Concur with the inline `Sizing rationale` block.
- **M1-I2-02: S (1-4 hr)** — Reasonable for an idempotent bootstrap script gated by an env var.
- **M1-I2-03: M (4-8 hr)** — Reasonable for four integration tests against in-compose OpenSearch including a process-restart fixture.
- **M1-I2-04: M (4-8 hr)** — Reasonable for seven stub nodes + conditional-edge wiring + interrupt configuration. Could lean toward the upper bound if the conditional-edge routing logic needs more careful translation from prose to code than expected.
- **M1-I2-05: S (1-4 hr)** — Possibly optimistic. The "verify OTLP receiver; if absent, fall back to `_bulk`" branch is a meaningful fork. If the fallback path is needed, this likely creeps into M territory. Recommend either (a) pre-resolving the OTLP receiver question, or (b) re-estimating as S–M.
- **M1-I2-06: S (1-4 hr)** — Reasonable.
- **M1-I2-07: M (4-8 hr)** — Reasonable for an end-to-end graph test with interrupt + resume + reducer assertions.

**Iteration total at lower bound:** L(1d) + S(1h) + M(4h) + M(4h) + S(1h) + S(1h) + M(4h) ≈ 1d + 15h ≈ 2.9 days.
**Iteration total at upper bound:** L(3d) + S(4h) + M(8h) + M(8h) + S(4h) + S(4h) + M(8h) ≈ 3d + 36h ≈ 7.5 days.

The header states `**Estimated Effort:** ~2d`. **This is inconsistent with the per-issue estimates.** A more honest number is ~3-5d (midpoint). Not a blocker — the per-issue estimates are the binding ones — but the header should be revised.

## Ordering

Implied execution order from dependencies:

1. M1-I2-01 (OpenSearchSaver) — blocks the checkpointer chain
2. M1-I2-04 (Graph topology) — can begin in parallel with M1-I2-01 since both only need Iteration 1 done
3. M1-I2-02 (bootstrap) — after M1-I2-01
4. M1-I2-05 (OTel) — after M1-I2-04 (and M1-I1-01)
5. M1-I2-03 (saver tests) — after M1-I2-02
6. M1-I2-06 (Langfuse) — after M1-I2-05
7. M1-I2-07 (end-to-end test) — after M1-I2-04

**Parallelism opportunities:**
- M1-I2-01 and M1-I2-04 can run concurrently from iteration start (both only depend on Iteration 1).
- M1-I2-05 and M1-I2-03 can run concurrently once their respective predecessors land.
- M1-I2-07 can be drafted (test scaffolding, mock model) in parallel with M1-I2-04 once the node list is fixed.

Order is sound; for a solo developer the natural sequence is: start M1-I2-04 (faster feedback loop, no infra) while M1-I2-01 progresses, then converge.

## Risks

- **R1 — OTLP-receiver availability (M1-I2-05).** The fallback-to-`_bulk` branch is non-trivial; if the compose stack's OpenSearch version doesn't ship an OTLP receiver, the issue's effort approximately doubles. Recommend a short pre-iteration spike to confirm. This is the proposal's R-trace-volume territory.
- **R2 — `refresh: "wait_for"` performance impact (M1-I2-01).** Using `wait_for` on critical paths is correct semantically but slows write throughput. For a sample-run scale this is fine; for production load this could surface later. Worth noting as a future concern, not an M1 blocker.
- **R3 — Header effort estimate (~2d) is unrealistic.** Risk of plan-vs-actual drift if the ~2d figure is communicated upward. See Effort Assessment.
- **R4 — Graph routing-logic translation (M1-I2-04).** The conditional edges are described in the proposal at L274-L287 in prose; translating "three-way branch on safety_mode" into LangGraph conditional edges without ambiguity may require a careful read. If the developer disagrees with the prose interpretation, an OQ may surface mid-iteration.
- **R5 — Index template for traces (M1-I2-05).** If `malcolm_ai_traces-*` needs explicit field mapping for dashboard usefulness, that work is currently implicit (auto-created index).

## Missing Issues

No major missing issues. Minor:

- An optional `M1-I2-08: malcolm_ai_traces-* index template` issue could be added if explicit mapping is required (see R5). Likely deferrable; OpenSearch dynamic mapping will probably suffice for the M1 acceptance gate.
- No spike issue covers the OTLP-receiver verification (R1). If pre-resolved out-of-band, fine; if not, consider a 1-2h spike before M1-I2-05.

## OQ Bidirectional Linkage Check

**No issue in this iteration references any OQ in its `Open Questions:` field.** All seven issues have `Open Questions: —`. The OQ index (`open-questions/index.md`) shows zero active OQs and zero resolved OQs — the carried-over OQ-R1 through OQ-R4 from the proposal phase have not yet been promoted to active OQ-NNN files.

M1-I2-06 mentions "OQ-6 from the proposal phase — already resolved as 'yes, secondary export to Langfuse'" in its Notes, but this is **historical commentary about a proposal-phase OQ**, not a reference to a planning-phase OQ file under `open-questions/`. No bidirectional check is triggered. The Notes correctly cite the proposal anchor (L290) rather than a planning OQ file.

**Result: PASS — no bidirectional linkage to verify.** This is consistent with the index's current state and is appropriate (no planning-phase OQs have been raised yet).

## Label Compliance

All labels used in this iteration are present in `labels.md`:

- `langgraph` — generic-extension, listed
- `checkpointer` — initiative-specific, listed
- `infrastructure` — generic, listed
- `configuration` — generic, listed
- `testing` — generic, listed

No unknown labels. `audit` is defined in `labels.md` but not used in this iteration (used in Iteration 1) — that's fine. No `documentation`, `security`, `integration`, `hitl`, etc. labels appear, which is expected for a topology+persistence+tracing iteration.

## Issue ID Integrity

All seven IDs follow `M<X>-I<N>-<seq>` format: `M1-I2-01` through `M1-I2-07`. Sequential, no gaps, no collisions, no duplication with Iteration 1's `M1-I1-01..M1-I1-07`. **Pass.**

## Sizing Assessment

- **Issue count:** 7 (target 6-10 for a small team; within range). Pass.
- **Granularity outliers (8/80 check):**
  - `L (1-3 days)` = 8h-24h — within 8/80 bounds. M1-I2-01 is the sole L issue.
  - `M (4-8 hr)` — within 8/80 bounds (at lower edge). M1-I2-03, M1-I2-04, M1-I2-07.
  - `S (1-4 hr)` — **below 8h floor**. M1-I2-02, M1-I2-05, M1-I2-06 are each estimated at 1-4h, which is < 8h. Strictly per 8/80, S issues are under-decomposed merge candidates.
  - **Disposition:** The S sizing scale is used consistently across the initiative (Iteration 1 has 6 S issues) and reflects the realities of small, focused changes (env var addition, single-file integration, idempotent script). Merging S issues to satisfy 8/80 would harm reviewability and obscure independent value. Per sizing-heuristics § 3, this is the kind of pattern that should be acknowledged via rationale; the iteration's `## Sizing rationale` block addresses the L outlier but does **not** address the S-below-8h pattern. **Soft warn → pass-with-concerns trigger.** Suggest adding one sentence to the rationale block confirming S issues are intentional below-8h work packages.
- **Vertical slicing:** Pass. The iteration name "Graph and Checkpoint" is two coupled nouns naming outcomes (a running graph; a working checkpointer); the iteration ships a vertically-sliced acceptance test (M1-I2-07). Not a horizontal "checkpointer layer" or "OTel layer" split.
- **Noun test:** All issue names name outcomes or artifacts ("Implement OpenSearchSaver", "Idempotent compose-startup bootstrap", "Integration tests for OpenSearchSaver", "Graph topology compile_graph() with 7 stubbed nodes", "OTel SDK + exporter wiring", "Langfuse secondary exporter", "End-to-end test through graph"). M1-I2-01 starts with "Implement" (a verb) but the rest of the title is the outcome ("OpenSearchSaver"); reads acceptably. Pass.
- **`sizing-rationale:` entries:** One inline rationale block at end of file defending M1-I2-01 as `L`. **Disposition: plausible.** BaseCheckpointSaver has four required methods with non-trivial atomicity semantics; SPIDR splitting (by method) would create artificial PR boundaries and violate the noun-test for sub-issues. Accepted.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** No dedicated "Documentation references consulted during planning" block, but the iteration has a `## Proposal anchors` section listing three anchored permalinks (P2.2, P2.3, P2.4). This is functionally equivalent and is consistent with Iteration 1's pattern. **Acceptable** — but flag as a minor style departure from the SOP v1.1+ preamble convention.

- **Reference inventory:** 8 doc references total:
  1. Proposal anchor P2.2 (L262-L273) — anchored with SHA `5284be80`. **Pass.**
  2. Proposal anchor P2.3 (L274-L287) — anchored. **Pass.**
  3. Proposal anchor P2.4 (L288-L291) — anchored. **Pass.**
  4. M1-I2-01 Notes → proposal L262-L273 anchor — anchored. **Pass.**
  5. M1-I2-02 Notes → `docker-compose.override.yml` at SHA `5284be80` — anchored. **Pass.**
  6. M1-I2-03 Notes → `api/project/ai/tests/test_integration.py` at SHA — anchored. **Pass.**
  7. M1-I2-04 Notes → proposal L274-L287 anchor — anchored. **Pass.**
  8. M1-I2-05 Notes → proposal L288-L291 anchor — anchored. **Pass.**
  9. M1-I2-06 Notes → proposal L290 anchor — anchored. **Pass.**
  10. M1-I2-07 Notes → proposal L292-L297 (Deliverables) anchor — anchored. **Pass.**

  All 10 references are anchored with commit SHA `5284be80`. Zero unanchored.

- **High-impact spot-check results:**
  - **P2.2 § OpenSearchSaver (L262-L273)** — read directly from `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`. The cited range covers the OpenSearchSaver implementation directives, the four method signatures (`put`, `get_tuple`, `list`, `put_writes`), the index-template location, and the bootstrap env-var. **Resolves correctly.** The iteration faithfully follows the proposal.
  - **P2.3 § Graph topology (L274-L287)** — verified. The cited range enumerates the seven node names exactly as M1-I2-04 lists them (`router`, `workflow_step_planner`, `safety_gate`, `tool_selector`, `tool_executor`, `result_postprocessor`, `workflow_advance`) and states `interrupt_before=["tool_executor"]` per OQ-3. **Resolves correctly.**
  - **P2.4 § OpenSearch+OTel tracing wiring (L288-L291)** — verified. The cited range covers `opentelemetry-sdk` + `opentelemetry-exporter-otlp`, destination index `malcolm_ai_traces-*`, and the LANGFUSE_* secondary-export hook. **Resolves correctly.**

- **Missing standard references:** None. The iteration touches the OpenSearch checkpoint layer, the LangGraph orchestrator, and the OTel observability subsystem — each has its anchor cited.

## Recommendations

1. **(Minor / Iteration 1 fix)** Update Iteration 1's M1-I1-04 `Blocks` field to include `M1-I2-01` (currently missing the forward edge). Not blocking this iteration's verdict.
2. **(Minor / hygiene)** Update M1-I2-01's `Blocks` field to include `M1-I2-04` (forward edge for the M1-I2-04 dependency on the checkpointer signature is currently only declared in reverse).
3. **(Minor / hygiene)** Update M1-I2-04's `Blocks` field to include `M1-I2-05` (forward edge for OTel dependency on the graph existing).
4. **(Header correction)** Revise the iteration header `**Estimated Effort:** ~2d` to a more realistic `~3-5d` consistent with one L + three M + three S issues.
5. **(Sizing rationale extension)** Add one sentence to the `## Sizing rationale` block explicitly acknowledging that S-sized issues (1-4h) are intentional below-8h work packages and would harm reviewability if merged. This closes the soft-warn from sizing-heuristics § 1.
6. **(Risk mitigation, optional)** Add a short pre-iteration spike (or a Notes pointer in M1-I2-05) to verify OTLP-receiver availability in the compose stack version before starting M1-I2-05; alternatively re-size M1-I2-05 to S–M.
7. **(Optional)** Consider adding a small issue (or extending M1-I2-05) to create an explicit index template for `malcolm_ai_traces-*` if structured field mapping is needed for the dashboard smoke test.
8. **(Optional / clarity)** In M1-I2-03, name the process-restart pytest fixture explicitly (e.g., `fresh_saver`) to lock the test contract.
