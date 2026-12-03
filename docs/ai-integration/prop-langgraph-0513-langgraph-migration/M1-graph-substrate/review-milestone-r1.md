---
title: "Milestone Review: M1 — graph-substrate"
type: note
permalink: prop-langgraph-0513/planning/m1-graph-substrate/review-milestone
tags: [planning-review, milestone-review, milestone-1]
---

# Milestone Review: M1 — graph-substrate

**Reviewed:** 2026-05-20
**Verdict:** needs-iteration-revision
**Superseded by:** [review-milestone.md](review-milestone.md) (round 2, 2026-05-21)

## Summary

The two iterations comprising M1 are individually execution-ready (each at round-2 `pass`), and together they cover the milestone goal cleanly with no gaps, overlaps, sequencing inversions, or hidden cross-iteration dependencies. Sizing is healthy: 2 iterations × 7 issues each, dependency edges are now bidirectionally consistent, all sizing-rationale entries are plausible, and the documentation-reference inventory is uniformly SHA-anchored. **However**, the mandatory OQ-blocking gate (assessment dimension 6) fires: `OQ-003` lists `blocks-milestones: [M1]` with `status: open`, and no `risk-acceptance-log.md` exists in this milestone folder. Per the gate rule, the milestone cannot be marked `ready` or `ready-with-override` until OQ-003 is resolved or a valid risk-acceptance override is recorded. The required revision is targeted and small (a 1-2h spike on OQ-003 plus the resulting M1-I2-05 effort confirmation, OR a documented override) — once landed, no other dimension blocks promotion.

## Goal Coverage Analysis

The milestone goal — "Foundation deps & ADR-007 landed; `AgentState`, `OpenSearchSaver`, and graph topology run end-to-end against a mock model and emit OTel spans" — decomposes into five concrete deliverables. Mapping:

| Deliverable | Iteration | Issues |
|---|---|---|
| Foundation deps landed (langgraph, langchain-core, langchain-mcp-adapters, langchain-anthropic, langchain-openai, langchain-ollama, otel-sdk, otel-exporter-otlp) | I1 | M1-I1-01 |
| ADR-007 landed (LangGraph orchestrator decision; supersedes 2026-03 rejection) | I1 | M1-I1-02 |
| `AgentState` schema + sub-schemas + reducers + unit tests | I1 | M1-I1-03 (catalog langchain_provider), M1-I1-04, M1-I1-05, M1-I1-06, M1-I1-07 |
| `OpenSearchSaver` round-trips checkpoints against in-compose OpenSearch | I2 | M1-I2-01, M1-I2-02, M1-I2-03 |
| Graph topology runs end-to-end against mock model and emits OTel spans | I2 | M1-I2-04, M1-I2-05, M1-I2-06, M1-I2-07 |

100% rule holds — every clause of the goal traces to at least one issue and no issue is outside the goal. No overlap between iterations (I1 ships schema-and-deps substrate; I2 ships runtime-and-persistence on top). No gaps detected.

The model-card `langchain_provider:` schema extension (M1-I1-03) is goal-adjacent — it lives in P1 of the proposal and is not literally listed in the milestone goal sentence, but it is a P1 deliverable per the milestone-index Phase→milestone mapping (P1 = "Foundation & dependencies, ~1.5d → M1") and shipping it in I1 alongside the dep installs is the right placement.

## Iteration Sequencing

Two-iteration sequence is correct and cannot be parallelized:

- **I1 → I2**: I2's M1-I2-01 (OpenSearchSaver) requires M1-I1-04 (`AgentState`) for serialization typing, and M1-I1-01 (the `langgraph` dep itself) for the `BaseCheckpointSaver` base class. M1-I2-04 (graph topology) requires M1-I1-04 for the state schema. M1-I2-05 (OTel) requires M1-I1-01 for the otel deps.
- **Within I1**: implied order from the DAG is `01 → 03 (parallel) → 04 → 05 → 06 → 07 → 02`. The I1 review captured this. No reordering required.
- **Within I2**: implied order is `(01, 04) in parallel → 02 → 03; 04 → (05, 07); 05 → 06; OQ-003 spike before 05 starts`. The I2 review captured this. No reordering required.

No iterations could plausibly run in parallel (single developer, sequential cutover on `langchain-poc`). The proposal-stated 3.5d milestone span (~22-25h + ~3-5d ≈ ~5-7.5 working days) is consistent with this ordering; if anything, slightly longer than the proposal's 3.5d aggregate — see Cumulative Effort.

## Cross-Iteration Dependencies

Forward-edges (Iteration 1 → Iteration 2):

```
M1-I1-01 ──┬──> M1-I2-01  (langgraph dep needed for BaseCheckpointSaver)
           ├──> M1-I2-04  (langgraph dep needed for StateGraph)
           └──> M1-I2-05  (otel deps needed for tracing)
M1-I1-04 ──┬──> M1-I2-01  (AgentState type for checkpoint payloads)
           └──> M1-I2-04  (AgentState as graph state schema)
```

All five cross-iteration edges are bidirectionally declared (confirmed in the I2 review's dependency table, lines 60-65). No hidden cross-iteration dependencies surfaced during this milestone-level read.

One latent edge worth naming explicitly (not a defect, but a watch-item): **M1-I1-02 (ADR-007)** is content-binding on M2 and M3, not just M1. The ADR enumerates the "defensive-routing mitigation" (R-override fallback chain) which is implemented in M2 (P4). The I1 review already flagged the ADR as "binding on the rest of M1-M3" in M1-I1-02 Notes. No action needed at M1 review, but the M2 reviewer should verify ADR-007's defensive-routing prescription is honored in M2's P4 issue definitions.

No hidden dependencies on M2 or M3 (M1 has no upstream milestones; M2/M3 are downstream). The milestone-index correctly records "Dependencies: —" for M1.

## Iteration Review Summary

Both iterations passed their round-2 reviews with verdict `pass`. Key concerns from each, and disposition:

**Iteration 1 (Foundation and State)** — round-2 verdict `pass`:
- All 10 round-1 fix items landed. Top three: (a) M1-I1-01 gained a `pip install --dry-run` acceptance gate against the Pydantic transitive-pin risk; (b) M1-I1-02 named rcooley as ADR-007 reviewer-of-record with a 5-item self-review checklist; (c) M1-I1-03 disambiguated `langchain_provider:` as explicit-required-with-load-time-rejection plus a structural test.
- Residual non-blocking flags carried forward: `langchain-mcp-adapters` 0.2.x API churn (out of M1 scope), and a recommendation to embed the `_investigation_reducer` precedence rule in the function docstring at implementation time.
- **All round-1 concerns addressed; no outstanding iteration-level issues.**

**Iteration 2 (Graph and Checkpoint)** — round-2 verdict `pass`:
- All 9 round-1 fix items landed, including: (a) `sizing-rationale:` block scalar in frontmatter addressing both the L outlier (M1-I2-01) and the S-below-8h pattern (M1-I2-02/05/06); (b) header effort reconciled to `~3-5d`; (c) M1-I2-03 named its `fresh_saver`/`restarted_saver` fixtures and `pytest.mark.opensearch` marker; (d) M1-I2-04 and M1-I2-01 forward `Blocks` edges completed; (e) M1-I2-05 embedded-uncertainty promoted to OQ-003 with bidirectional linkage.
- Residual non-blocking flags: (R2) `refresh: "wait_for"` performance impact deferred to post-M1 load scale; (R4) graph routing-logic translation requires careful reading of proposal L274-L287 by the implementer; (R5) optional `malcolm_ai_traces-*` explicit index template deferred unless dashboard smoke reveals mapping gaps.
- Optional follow-ups: (1) update OQ-003 lifecycle once spike completes; (2) potentially add M1-I2-08 for explicit traces index mapping.
- **All round-1 concerns addressed at the iteration level; the OQ-003 promotion converted an embedded uncertainty into a tracked blocking question — which now fires the milestone-level gate (see § Open-Question Blocking Status).**

No outstanding iteration-internal concerns. The single live concern at the milestone level is the OQ-003 disposition, which the iteration reviewers correctly punted to this layer.

## Cumulative Effort Assessment

- **Iteration 1**: ~22-25h (≈3 calendar days at solo pace). Per-issue sum: 6S × ~2-3h + 1M × ~6h ≈ 18-24h. Internally consistent.
- **Iteration 2**: ~3-5d. Per-issue sum (lower-upper): L(1d) + S(1h) + M(4h) + M(4h) + S(1h)[bumps to M=4h if OQ-003 → fallback] + S(1h) + M(4h) ≈ 2.9d → 8d wall-clock. Header midpoint is ~3-5d.
- **Milestone total**: ~5-7.5 working days (≈ 1 calendar week of focused solo work). The original proposal allocation for M1 was ~3.5d (P1 ~1.5d + P2 ~2d), and the milestone-index still carries `~3.5d`.

**Effort drift observation** (non-blocking): the iteration files' reconciled totals (~3d + ~3-5d = ~6-8d) overshoot the proposal/milestone-index allocation (~3.5d) by roughly 2-4d. This is consistent with the iteration-review philosophy of preferring honest per-issue sums over headline figures, and is acceptable for a solo execution where the upper bound of the L-issue range (M1-I2-01 at up to 3d) plus the OQ-003 fallback-bump on M1-I2-05 (S→M) accumulate. Two options:

1. **Accept the drift** — update `milestone-index.md` from `~3.5d` to `~5-8d` to reflect the per-iteration sums. Recommend during Phase 7 (OQ resolution pass) or Phase 8 (tracker export).
2. **Tighten estimates at execution time** — most likely M1-I2-01 lands at the 1-2d end if the developer scopes the four `BaseCheckpointSaver` methods aggressively. No planning-time correction needed.

Either way: **realistic for a single developer with Claude assistance**. No deadline is stated in the proposal that the drift would breach. Flag for awareness, not action.

## Open-Question Blocking Status

**Mandatory gate per assessment dimension 6.**

| OQ ID | Status | Blocks-milestones | Blocks-issues | Override in risk-acceptance-log.md? | Disposition |
|---|---|---|---|---|---|
| OQ-001 | resolved (2026-05-20) | [M1, M2, M3] | [] | n/a | **Acceptable.** 3-milestone split (Option A) chosen; reflected throughout planning tree. |
| OQ-002 | resolved (2026-05-20) | [] | [M1-I1-01] | n/a | **Acceptable.** Ship `langchain-openai`; reflected in M1-I1-01 dep list. |
| OQ-003 | **open** | **[M1]** | [M1-I2-05] | **No (risk-acceptance-log.md does not exist)** | **BLOCKS milestone promotion.** |

**OQ-003 disposition:** The question (does the in-compose OpenSearch version ship an OTLP receiver, or does M1-I2-05 need a `_bulk` fallback?) is well-scoped, has three clearly-articulated options (A: OTLP receiver / B: `_bulk` fallback / C: always `_bulk`), names a recommended resolution path (1-2h spike), and carries bidirectional linkage to M1-I2-05. The OQ file is correctly authored. **No resolution has been recorded yet.** Per the OQ body itself: *"Deferral would require a risk-acceptance override (M1's `risk-acceptance-log.md`) since deferring would leave M1-I2-05 unimplementable."*

**Risk-acceptance-log.md status:** The file path `/home/rcooley/_workspace/50.projects/31.SMART_malcolm-fork/planning/prop-langgraph-0513-langgraph-migration/M1-graph-substrate/risk-acceptance-log.md` **does not exist** (confirmed via directory listing — only the two iteration files and two iteration-review files are present in `M1-graph-substrate/`). No override is in effect for OQ-003.

**Note on the OpenSearch image (context provided by the task brief, recorded here for the resolver):** the image is `ghcr.io/idaholab/malcolm/opensearch:26.04.1`, a Malcolm-custom image based on upstream OpenSearch. OpenSearch 2.16+ ships a native OTLP receiver; whether `26.04.1` is built on that base is the empirical question OQ-003 asks. This review does NOT resolve OQ-003 — only reports its status.

**Gate verdict per assessment dimension 6:** because OQ-003 is `open` AND no risk-acceptance override exists, the milestone verdict MUST be `needs-iteration-revision` or higher. This is the sole reason the milestone is not `ready`.

## Integration Points

M1 has no upstream milestones (no dependencies inbound). Outbound integration points to M2 are governed by `milestone-index.md` § Cross-milestone dependencies. The four declared M1→M2 handoffs are:

| Handoff | M1 ships | M2 consumes | Defined? |
|---|---|---|---|
| `AgentState` schema | I1: `agent/state.py` with full schema + reducers | M2 tool wiring (`@tool` decorators, `AuditedTool` factory, MCP client) | **Well-defined.** Schema is precisely specified in M1-I1-04/05 with field-level types. |
| Graph topology | I2: `agent/graph.py` `compile_graph()` with 7 stubbed nodes + `interrupt_before` | M2 fills in real node bodies (router, safety_gate, tool_selector, tool_executor, workflow_step_planner, etc.) | **Well-defined.** M1-I2-04 ships exactly the stub shape M2 needs; the seven node names are enumerated. |
| Compiled graph path | I2: `compile_graph(checkpointer)` callable | M2 safety-gate-as-graph-node integration (P4.1) | **Well-defined.** The function signature is named in M1-I2-04. |
| `workflow_step_planner` node stub | I2: stubbed node | M2 workflow executor (P5.1) drives this node | **Well-defined.** Node name in the 7-stub set; M2 swaps the lambda for real logic. |

No underspecified handoffs. The interface from M1 → M2 is concrete (the function signature of `compile_graph`, the field set of `AgentState`, the seven node names, and the `interrupt_before=["tool_executor"]` static config). M2's reviewer can build on this without ambiguity.

The OpenSearchSaver integration point is internal to M1 (consumed by `compile_graph`'s `checkpointer` argument; M2/M3 receive it transitively through `compile_graph`'s public API).

## Sizing Assessment

- **Iteration count:** 2 (target 2-5). **PASS** at lower bound. No `sizing-rationale:` required for milestones at the lower bound per § 1; two iterations is acceptable for a ~3.5d (or ~5-8d) milestone where the seam between substrate (deps/schema) and runtime (graph/checkpoint) is architecturally meaningful.
- **Implied time-span:** ~22-25h + ~3-5d ≈ 5-8 working days. Well under the "> 12 weeks warn" and "> 26 weeks split" thresholds.
- **Child-count balance across iterations:** I1 = 7 issues, I2 = 7 issues. **PASS** — perfectly balanced.
- **100% rule at iteration boundary:** **PASS.** I1 covers deps + ADR + state schema; I2 covers checkpoint + graph + tracing. No gap (deliverables all accounted for in the Goal Coverage table above). No overlap (`agent/state.py` is I1-only; `agent/graph.py` and `agent/checkpoint/` are I2-only; `agent/__init__.py` or `agent/tracing.py` are I2-only).
- **`sizing-rationale:` dispositions:**
  - **I1 frontmatter `sizing-rationale:`** (block scalar lines 7-16) — addresses the six-S-issues-below-8h-floor pattern and the vertical-slice argument. Disposition: **plausible** (per § 3 escape hatch). The named work packages (dep adds, schema extension, pure-function reducers, focused unit tests) are coherent atomic units whose merger would harm reviewability.
  - **I2 frontmatter `sizing-rationale:`** (block scalar lines 7-17) — addresses the L outlier (M1-I2-01 OpenSearchSaver, with SPIDR splitting rejected on noun-test grounds) and the three S-below-8h work packages (M1-I2-02 bootstrap, M1-I2-05 OTel exporter, M1-I2-06 Langfuse exporter). Disposition: **plausible**. M1-I2-01's L sizing is consistent with `BaseCheckpointSaver`'s four-method surface plus the OpenSearch atomicity semantics; the S issues are each genuinely single-concern.
  - No issue-level `sizing-rationale:` entries (none required given the frontmatter coverage).

**Summary:** sizing is healthy at the milestone level. No hard signals fire. No `needs-restructuring` indicator on sizing grounds.

## Documentation References Coverage (v1.1+)

- **Aggregate reference count across iterations:**
  - I1: 8 preamble references + 2 proposal anchors + 6 per-issue Notes references = **16 references**, all SHA-anchored to `5284be80`.
  - I2: 6 preamble references (4 SHA-anchored + 2 external LangGraph URLs with retrieval-date stamps) + 3 proposal anchors + 7 per-issue Notes references = **16 references**, all anchored or retrieval-dated.
  - **Milestone total: 32 references, 100% anchored or retrieval-dated.**

- **SOP version recorded in `tracker-config.md`:** `1.3` (line 5; reaffirmed in the body at line 15). The planning tree was authored against hierarchical-initiative-planning v1.3. Per the milestone-reviewer template's documentation-references checklist, this should match the current SOP version visible in `basic-memory://meta/procedures/hierarchical-initiative-planning/changelog`. I did not perform the changelog lookup against basic-memory in this review session; flag as a documentation-hygiene check rather than a verdict-blocker.

- **Subsystems touched without anchored doc reference:** **None.** The milestone touches: API container compose stack (anchored: `docker-compose.override.yml` history at `d559f28e`); model-card catalog (anchored: `api/project/ai/config/models/*` at `5284be80`); the hand-rolled agent loop being superseded (anchored: `agent/loop.py:L151-L202` at `5284be80`); the 2026-03 LangGraph rejection (anchored: `malcolm-ai-integration.md:L510` at `5284be80`); LangGraph runtime (anchored externally at `langchain-ai.github.io/langgraph/reference/checkpoints/` and `…/graphs/#…add_messages` with retrieval-date stamp 2026-05-20); the upstream proposal (anchored at SHA `5284be80` across multiple line ranges).

- **Cross-iteration SHA inconsistencies:** **None.** Both iterations cite the same SHA `5284be80` for all in-repo references. The external LangGraph URLs in I2 use the same retrieval-date stamp (`2026-05-20`) as the planning session.

- **Verdict:** **PASS.** No load-bearing standard is uncited. The two iteration files together provide the documentation footprint a milestone reviewer or downstream M2/M3 reviewer needs.

## Recommendations

The only required change to clear the verdict to `ready` (or `ready-with-override`) is the OQ-003 disposition. Numbered list:

1. **(REQUIRED for `ready`)** Resolve OQ-003. Execute the 1-2h spike described in the OQ body: inspect the OpenSearch image (`ghcr.io/idaholab/malcolm/opensearch:26.04.1`) to determine the upstream OpenSearch version (read the image's Dockerfile/labels), then check that version's docs/CHANGELOG for OTLP receiver support. Document findings in OQ-003's `Investigation Log` and `Resolution` sections; transition `status: open` → `investigating` (during the spike) → `resolved`. If the chosen path is the `_bulk` fallback (Option B), bump M1-I2-05's effort from S to M in `iteration-2-graph-and-checkpoint.md`. Regenerate `open-questions/index.md` to reflect the new status. On completion: re-run the milestone review (this file), which should then yield `ready`.

2. **(ALTERNATIVE for `ready-with-override`)** If the spike cannot be executed before milestone promotion is desired, create `M1-graph-substrate/risk-acceptance-log.md` per the SOP's Risk-Acceptance Override section. The log entry must be authored by an authorized decider (`rcooley`, per `tracker-config.md` line 59), name OQ-003 explicitly, state the accepted risk (e.g., "starting M1-I2-05 implementation against the OTLP-receiver assumption; if discovery during implementation reveals the receiver is absent, fall back to `_bulk` mid-task with an effort bump from S to M"), and be dated. With that file present, re-run this milestone review for verdict `ready-with-override`.

3. **(Optional, non-blocking)** Reconcile the milestone-index `~3.5d` effort allocation with the per-iteration sums (~22-25h + ~3-5d ≈ 5-8 working days). Either update `milestone-index.md` to reflect the planning-layer sums, or note the proposal-layer estimate as the optimistic floor and the planning-layer estimate as the realistic range. Best handled during Phase 7 (OQ resolution pass) or Phase 8 (tracker export). No action required at milestone-review time.

4. **(Optional, non-blocking)** When the M2 reviewer takes over, verify that ADR-007's "defensive-routing mitigation (R-override fallback chain)" prescription is honored in M2's P4 (Safety, audit, HITL) issue definitions. M1-I1-02 names this as a binding deliverable for the ADR; M2 must consume it.

5. **(Optional, non-blocking, carryover from I2 r2 recommendation #2)** If the M1-I2-05 dashboard smoke test (post-execution) reveals that `malcolm_ai_traces-*` needs explicit field mapping for `node_name` / `thread_id` / `state_size` (rather than relying on OpenSearch dynamic mapping), add an M1-I2-08 issue for an explicit traces index template analogous to the checkpoint template. Likely unnecessary; deferrable until smoke-test evidence emerges.

6. **(Optional, documentation hygiene)** Verify that `tracker-config.md`'s `sop-version: 1.3` matches the current state of `basic-memory://meta/procedures/hierarchical-initiative-planning/changelog` at the next planning session. Mismatches are a documentation concern, not a verdict-blocker. Not actioned in this review.

**Final verdict: `needs-iteration-revision`** — solely on the strength of the OQ-003 mandatory-gate trigger. No iteration-internal revisions are required (both iterations are individually `pass` and remain so). The "iteration revision" required is the OQ-003 disposition step described in Recommendation #1, which manifests as a small edit to `iteration-2-graph-and-checkpoint.md` (updating M1-I2-05's effort line and possibly its Notes paragraph) plus the OQ-003 file transition. Alternatively, Recommendation #2 achieves the same promotion path via a risk-acceptance override.

Once Recommendation #1 or #2 is applied, this milestone is ready to execute.
