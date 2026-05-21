---
title: "Milestone Review: M1 — graph-substrate"
type: note
permalink: prop-langgraph-0513/planning/m1-graph-substrate/review-milestone
tags: [planning-review, milestone-review, milestone-1]
---

# Milestone Review: M1 — graph-substrate

**Reviewed:** 2026-05-21
**Round:** 2
**Verdict:** ready
**Supersedes:** [review-milestone-r1.md](review-milestone-r1.md) (round 1, `needs-iteration-revision`, 2026-05-20)

## Summary

Round 1's sole blocker — OQ-003 (`status: open`, `blocks-milestones: [M1]`) firing the mandatory open-question gate — has been resolved cleanly. The in-session spike (no compose-stack runtime needed) established empirically that the Malcolm stack ships **no** OTLP receiver: the bundled OpenSearch image installs only `repository-s3`, and the compose stack contains neither Data Prepper nor an OTel Collector. OQ-003 has moved to `resolved/` with Option B (`_bulk` direct-write path), the open-questions index has been regenerated (Active table empty), and M1-I2-05's effort has been bumped S→M with conditional language stripped. The iteration-2 review file pre-dates these changes; the delta is narrow and downstream of an OQ resolution that the milestone reviewer itself catalyzed, so it is acknowledged here without re-triggering an iteration review. With the gate cleared and no other dimension firing, the milestone is **ready** to execute.

## Goal Coverage Analysis

Unchanged from round 1 — the five-deliverable decomposition still holds, and no scope shifted with the OQ-003 resolution:

| Deliverable | Iteration | Issues |
|---|---|---|
| Foundation deps landed (langgraph, langchain-core, langchain-mcp-adapters, langchain-anthropic, langchain-openai, langchain-ollama, otel-sdk, otel-exporter-otlp) | I1 | M1-I1-01 |
| ADR-007 landed (LangGraph orchestrator decision; supersedes 2026-03 rejection) | I1 | M1-I1-02 |
| `AgentState` schema + sub-schemas + reducers + unit tests | I1 | M1-I1-03 (catalog `langchain_provider`), M1-I1-04, M1-I1-05, M1-I1-06, M1-I1-07 |
| `OpenSearchSaver` round-trips checkpoints against in-compose OpenSearch | I2 | M1-I2-01, M1-I2-02, M1-I2-03 |
| Graph topology runs end-to-end against mock model and emits OTel spans (via `_bulk` per resolved OQ-003) | I2 | M1-I2-04, M1-I2-05, M1-I2-06, M1-I2-07 |

100% rule holds: every clause traces to ≥1 issue, no issue is outside scope. The OQ-003 resolution preserved the goal's tracing-emit clause — only the transport changed (OTLP-receiver hypothesis → `_bulk` direct write), and "emit OTel spans to `malcolm_ai_traces-*`" is still the acceptance criterion (now via the custom `_bulk` exporter described in the revised M1-I2-05).

## Iteration Sequencing

Two-iteration sequence is correct and cannot be parallelized (unchanged from round 1):

- **I1 → I2**: I2's M1-I2-01 (OpenSearchSaver) requires M1-I1-04 (`AgentState`) and M1-I1-01 (langgraph dep); M1-I2-04 (graph topology) requires M1-I1-04; M1-I2-05 (tracing) requires M1-I1-01.
- **Within I1**: DAG implies `01 → 03 (parallel) → 04 → 05 → 06 → 07 → 02` (I1 review confirmed).
- **Within I2**: DAG implies `(01, 04) parallel → 02 → 03; 04 → (05, 07); 05 → 06`. The OQ-003-spike-before-M1-I2-05 sequencing dependency dissolves now that OQ-003 is resolved at planning time; M1-I2-05 can begin immediately when its predecessors land.

No iterations could plausibly run in parallel (single developer, sequential cutover on `langchain-poc`). Sequencing remains sound.

## Cross-Iteration Dependencies

Forward edges (Iteration 1 → Iteration 2), unchanged:

```
M1-I1-01 ──┬──> M1-I2-01  (langgraph dep needed for BaseCheckpointSaver)
           ├──> M1-I2-04  (langgraph dep needed for StateGraph)
           └──> M1-I2-05  (otel deps needed for tracing)
M1-I1-04 ──┬──> M1-I2-01  (AgentState type for checkpoint payloads)
           └──> M1-I2-04  (AgentState as graph state schema)
```

All five cross-iteration edges are bidirectionally declared (verified during the I2 r2 review's dependency table). The OQ-003 resolution did not introduce or remove any edges. No hidden dependencies surfaced during this milestone-level re-read.

Watch-item carried from round 1: **M1-I1-02 (ADR-007)** is content-binding on M2 and M3 (defensive-routing mitigation / R-override fallback chain lands in M2/P4). No action required at M1; the M2 reviewer should verify ADR-007's prescription is honored in M2's P4 issue set.

## Iteration Review Findings

Both iterations passed their round-2 reviews with verdict `pass`:

**Iteration 1 (Foundation and State)** — round-2 verdict `pass`. All 10 round-1 fix items landed (dry-run gate on M1-I1-01, reviewer-of-record + 5-item self-review checklist on M1-I1-02, explicit-required + load-time rejection + structural test on M1-I1-03, sizing-rationale block scalar, anchored references throughout). No outstanding iteration-level issues.

**Iteration 2 (Graph and Checkpoint)** — round-2 verdict `pass`. All 9 round-1 fix items landed (sizing-rationale addresses L outlier + S-below-8h pattern, header effort reconciled, M1-I2-03 fixtures named, forward `Blocks` edges completed, M1-I2-05 embedded uncertainty promoted to OQ-003 with bidirectional linkage).

**Iteration 2 review's pre-OQ-003-resolution provenance.** The round-2 I2 review (file as currently committed) was written before today's OQ-003 spike and resolution. The downstream edits to M1-I2-05 (effort S→M, description rewrite to bake the `_bulk` path in, conditional language removed, Notes updated to point at `resolved/OQ-003-…`) are:

- **Narrow in scope.** Single issue's effort estimate and description text. No new issues, no removed issues, no dependency-graph changes, no goal-coverage shifts.
- **Pre-anticipated by the I2 review itself.** The I2 r2 review (lines 88-91) records: *"S (1-4 hr) — explicitly annotated to bump to M if OQ-003 resolves toward the `_bulk` fallback. Honest estimate handling."* The current state (effort=M, `_bulk` path locked in) is exactly the contingency the review pre-approved.
- **Downstream of an OQ resolution this very milestone-reviewer catalyzed.** Re-running an iteration review just to re-bless the contingency the previous review already named would be ceremonial.

**Disposition: acknowledge here, do not require a fresh iteration review.** Recording the deviation in this milestone review preserves the audit trail without burning an extra review cycle. If the I2 r2 review is re-run for any other reason (e.g., a future round-3 trigger), it should at that time absorb the M1-I2-05 effort=M / Notes-points-at-resolved-OQ state.

Re-verifying the I2 effort range under M1-I2-05 = M (rather than S):

- Lower bound: L(1d) + S(1h) + M(4h) + M(4h) + **M(4h)** + S(1h) + M(4h) ≈ 1d + 17h ≈ **3.1d**.
- Upper bound: L(3d) + S(4h) + M(8h) + M(8h) + **M(8h)** + S(4h) + M(8h) ≈ 3d + 40h ≈ **8d**.

The iteration header `~3-5d` remains the midpoint of the range (now 3.1d–8d instead of the I2 r2 review's 2.9d–8d). The header text is still defensible without re-edit, but Recommendation #2 below offers an optional tighten.

## Cumulative Effort Assessment

- **Iteration 1**: ~22-25h (≈3 calendar days at solo pace). Per-issue sum: 6S × ~2-3h + 1M × ~6h ≈ 18-24h. Internally consistent.
- **Iteration 2**: ~3-5d (header). Per-issue sum (post-OQ-003 resolution): 1L + 4M + 2S ≈ 3.1d → 8d wall-clock. Header midpoint still lands in the range.
- **Milestone total**: ~5.5-8d working days (≈ 1–1.5 calendar weeks of focused solo work).

**Effort drift observation** (carried forward from round 1, non-blocking): the milestone-index records `~3.5d` for M1 (P1 ~1.5d + P2 ~2d per the proposal). The per-iteration sums total ~5.5–8d, which overshoots by ~2–4.5d. The M1-I2-05 S→M bump adds ~3h to the lower bound and ~4h to the upper bound; the drift cause is still dominated by M1-I2-01's L sizing (up to 3d), not the OQ-003 outcome. The proposal does not state a hard deadline that the drift would breach. Two options remain:

1. **Accept the drift** — update `milestone-index.md` `~3.5d` to `~5.5-8d`. Best handled during Phase 7 (OQ resolution pass — which is the next phase per the task list) or Phase 8 (tracker export).
2. **Tighten estimates at execution time** — most likely M1-I2-01 lands at 1-2d if the developer scopes `BaseCheckpointSaver`'s four methods aggressively, which would put the milestone total in the ~4.5-6d range.

Either way: **realistic for a single developer with Claude assistance.** No deadline breached. Flag for awareness, not action.

## Open-Question Blocking Status

**Mandatory gate per assessment dimension 6 — re-evaluated for round 2.**

| OQ ID | Status | Blocks-milestones | Blocks-issues | Override in risk-acceptance-log.md? | Disposition |
|---|---|---|---|---|---|
| OQ-001 | resolved (2026-05-20) | [M1, M2, M3] | [] | n/a | **Acceptable.** 3-milestone split (Option A) chosen; reflected throughout planning tree. |
| OQ-002 | resolved (2026-05-20) | [] | [M1-I1-01] | n/a | **Acceptable.** Ship `langchain-openai`; reflected in M1-I1-01 dep list. |
| OQ-003 | **resolved (2026-05-21)** | [M1] | [M1-I2-05] | n/a (not needed — resolved) | **Acceptable.** Option B (`_bulk` direct-write) selected per planning-time spike findings; M1-I2-05 updated (effort=M, conditional language removed); file moved to `open-questions/resolved/`. |

**OQ-003 resolution audit:**

- OQ-003's frontmatter: `status: resolved`, `resolved-date: 2026-05-21`, `resolution-decided-by: rcooley`. Body Resolution section names **Option B** (`_bulk` direct-write path) with three concrete spike findings (OpenSearch base = `opensearchproject/opensearch:3.5.0` at `Dockerfiles/opensearch.Dockerfile:L1`; only `repository-s3` plugin installed at `Dockerfiles/opensearch.Dockerfile:L52-L53`; zero matches for `data prepper|otel|opentelemetry|collector` in `docker-compose.yml`). Conclusion explicitly recorded: "no OTLP receiver anywhere in the Malcolm stack".
- File location: `open-questions/resolved/OQ-003-opensearch-otlp-receiver.md` (moved from `open-questions/`).
- `open-questions/index.md`: regenerated 2026-05-21. **Active table is empty.** OQ-003 listed in Resolved table with resolution text "Option B — `_bulk` direct-write path (no OTLP receiver in Malcolm stack; out of scope to add one)".
- M1-I2-05 iteration-file state: Title now reads "OTel SDK + `_bulk` exporter wiring for per-node spans". Description bakes in the `_bulk` custom exporter with no conditional language. Effort line: `M (4-8 hr) — promoted from S in OQ-003 resolution; the _bulk custom exporter is more work than the would-be OTLPSpanExporter one-liner.` Open Questions field still references `[[OQ-003-opensearch-otlp-receiver]]` for audit-trail continuity (annotated "resolved 2026-05-21"). Notes block links to the resolved-folder location and summarizes spike findings.

**Risk-acceptance-log.md status:** not needed — no OQ is in `open`/`investigating` state with `blocks-milestones: [M1]`. The file does not exist and the task brief confirms it is not required.

**Gate verdict per assessment dimension 6:** **PASS.** No OQ blocks M1; no risk-acceptance override is required.

## Integration Points

Unchanged from round 1 — M1 has no upstream milestones; M1→M2 outbound handoffs are well-defined:

| Handoff | M1 ships | M2 consumes | Defined? |
|---|---|---|---|
| `AgentState` schema | I1: `agent/state.py` with full schema + reducers | M2 tool wiring (`@tool` decorators, `AuditedTool` factory, MCP client) | **Well-defined** — field-level types specified in M1-I1-04/05. |
| Graph topology | I2: `agent/graph.py` `compile_graph()` with 7 stubbed nodes + `interrupt_before` | M2 fills in real node bodies | **Well-defined** — 7 node names enumerated in M1-I2-04. |
| Compiled graph path | I2: `compile_graph(checkpointer)` callable | M2 safety-gate-as-graph-node integration (P4.1) | **Well-defined** — signature named in M1-I2-04. |
| `workflow_step_planner` stub | I2: stubbed node | M2 workflow executor (P5.1) | **Well-defined** — node name in the 7-stub set. |

Internal-to-M1 integrations (OpenSearchSaver consumed by `compile_graph`; tracing exporter writing to `malcolm_ai_traces-*` via `_bulk` per resolved OQ-003) do not surface as M1→M2 handoffs.

## Restructuring Signal

None. Iteration boundaries are correct (substrate vs runtime), iteration count is at the lower bound of target (2), and the OQ-003 resolution did not surface any structural ambiguity. No `needs-restructuring` indicator fires.

## Sizing Assessment

- **Iteration count:** 2 (target 2–5). **PASS** at lower bound. No `sizing-rationale:` required at the milestone level for 2 iterations per § 1; the architecturally meaningful seam between substrate (deps/schema) and runtime (graph/checkpoint) justifies the split.
- **Implied time-span:** ~22-25h + ~3-5d ≈ 5.5–8 working days. Well under the "> 12 weeks warn" and "> 26 weeks split" thresholds.
- **Child-count balance across iterations:** I1 = 7 issues, I2 = 7 issues. **PASS** — perfectly balanced.
- **100% rule at iteration boundary:** **PASS.** I1 covers deps + ADR + state schema; I2 covers checkpoint + graph + tracing. No gap (every deliverable in the Goal Coverage table is mapped). No overlap (`agent/state.py` is I1-only; `agent/graph.py`, `agent/checkpoint/`, `agent/tracing.py` are I2-only).
- **Iteration-2 sizing-rationale consistency under the S→M bump:** Re-evaluated. The I2 frontmatter `sizing-rationale:` block (lines 7-17) names three S-below-8h issues as the pattern it explains: M1-I2-02 (bootstrap), M1-I2-05 (OTel exporter), M1-I2-06 (Langfuse exporter). With M1-I2-05 now sized M, the S-below-8h roster narrows to **two** (M1-I2-02 and M1-I2-06). The rationale text still applies to those two — both remain coherent single-concern below-8h work packages whose merger would degrade reviewability. The rationale wording technically names M1-I2-05 in the list of three, which is now stale by one item. **Disposition:** mild text-drift in the I2 frontmatter rationale string; non-blocking. The rationale's *substance* (escape-hatch coverage for the below-8h pattern) is still plausible for the remaining two S issues. See Recommendation #1.
- **Iteration-1 sizing-rationale:** unchanged; **plausible**. Six S issues + one M issue; vertical-slice argument made explicit.
- **Per-issue sizing-rationale entries:** none required given the frontmatter coverage. No issue-level rationale entries are missing.

**Sizing-bounds re-check under the iteration-2 shift from 1L+3M+3S to 1L+4M+2S:**

- Issues per iteration: 7. Unchanged. Inside the 6–10 target. PASS.
- 8/80 ceiling: M (4-8h) is within bounds. L (1-3d = 8-24h) is within bounds. No issue is over 80h. PASS.
- 8/80 floor: M1-I2-02 and M1-I2-06 remain S (1-4h, below 8h floor) — these are the two issues the iteration-2 sizing-rationale block scalar still legitimately covers. PASS-with-rationale.
- The shift did **not** push the iteration outside sizing bounds; it actually moves one issue from the "rationale-required" below-8h cohort into the "no rationale needed" 8/80-compliant cohort, which is a slight improvement.

**Summary:** sizing is healthy at the milestone level. No hard signals fire. No `needs-restructuring` indicator on sizing grounds.

## Documentation References Coverage (v1.1+)

- **Aggregate reference count across iterations:**
  - I1: 8 preamble + 2 proposal anchors + 6 per-issue Notes references = **16 references**, all SHA-anchored to `5284be80`.
  - I2: 6 preamble (4 SHA-anchored + 2 external LangGraph URLs with retrieval dates) + 3 proposal anchors + 7 per-issue Notes references = **16 references**, all anchored or retrieval-dated. M1-I2-05's Notes now additionally cites the OQ-003 spike findings with new anchored references (`Dockerfiles/opensearch.Dockerfile:L1` and `:L52-L53`) — these are intra-fork SHA-implied references via the resolved-OQ file, not directly anchored in the iteration file itself; the audit trail is intact via the OQ.
  - **Milestone total: 32+ references, 100% anchored or retrieval-dated.**

- **SOP version recorded in `tracker-config.md`:** `1.3`. Per round 1's note, the changelog-cross-check is a documentation-hygiene concern; not actioned in this round. No verdict impact.

- **Subsystems touched without anchored doc reference:** **None.** The milestone touches: API container compose stack, model-card catalog, hand-rolled agent loop being superseded, the 2026-03 LangGraph rejection, LangGraph runtime, the upstream proposal, and — newly via OQ-003 — the OpenSearch Dockerfile and the root compose file. All anchored.

- **Cross-iteration SHA inconsistencies:** **None.** Both iterations cite `5284be80` for in-repo references; OQ-003 cites the same SHA for its spike findings.

- **Verdict:** **PASS.**

## Recommendations

The OQ-003 gate is now cleared. No required changes remain for promotion to `ready`. The numbered list below is entirely optional / non-blocking:

1. **(Optional, low-priority text-drift fix)** Update the iteration-2 frontmatter `sizing-rationale:` block scalar (lines 7-17 of `iteration-2-graph-and-checkpoint.md`) to drop the M1-I2-05 reference from the "three S-rated issues" list. The post-OQ-003 below-8h roster is just M1-I2-02 and M1-I2-06. The rationale's substance is still correct for those two issues; only the enumeration is mildly stale. Trivial edit; do at next pass over the iteration file (Phase 7 or Phase 8). Not a verdict-blocker.

2. **(Optional, header tighten)** Iteration-2 header `~3-5d` is consistent with the post-S→M per-issue sum range of 3.1d–8d, but a tighter `~3.5-5d` would more honestly reflect the lower-bound shift. Skippable.

3. **(Optional)** Reconcile the milestone-index `~3.5d` effort allocation with the per-iteration sums (~5.5-8d). Either update `milestone-index.md` to reflect planning-layer sums, or note the proposal-layer estimate as the optimistic floor and the planning-layer estimate as the realistic range. Best handled during Phase 7 (OQ resolution pass) or Phase 8 (tracker export). No action required at milestone-review time.

4. **(Optional, M2-reviewer carryover)** When the M2 reviewer takes over, verify that ADR-007's "defensive-routing mitigation (R-override fallback chain)" prescription is honored in M2's P4 (Safety, audit, HITL) issue definitions. M1-I1-02 names this as a binding deliverable for the ADR; M2 must consume it.

5. **(Optional, carryover from I2 r2 recommendation #2)** If the M1-I2-05 dashboard smoke test (post-execution) reveals that `malcolm_ai_traces-*` needs explicit field mapping for `node_name` / `thread_id` / `state_size` (rather than relying on OpenSearch dynamic mapping), add an M1-I2-08 issue for an explicit traces index template analogous to the checkpoint template. Now slightly more relevant under Option B (custom `_bulk` exporter has explicit control over document shape, so an explicit mapping may be worth shipping proactively rather than discovered via smoke test). Still deferrable until evidence emerges.

6. **(Optional, documentation hygiene)** Verify that `tracker-config.md`'s `sop-version: 1.3` matches the current state of `basic-memory://meta/procedures/hierarchical-initiative-planning/changelog` at the next planning session. Mismatches are a documentation concern, not a verdict-blocker. Not actioned in this review.

**Final verdict: `ready`.** OQ-003 is resolved; no other blocking gates fire; iteration-2's M1-I2-05 S→M effort shift is internally consistent with both the iteration's pre-existing sizing-rationale (with a trivial text-drift noted under Recommendation #1) and the iteration's header effort estimate. Both iterations remain individually `pass`. The milestone is execution-ready.
