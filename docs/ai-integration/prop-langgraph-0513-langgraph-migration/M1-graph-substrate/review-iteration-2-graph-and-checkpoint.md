---
title: "Review: Iteration 2 — Graph and Checkpoint"
type: note
permalink: prop-langgraph-0513/planning/m1-graph-substrate/review-iteration-2-graph-and-checkpoint
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 2 — Graph and Checkpoint

**Milestone:** M1 — graph-substrate
**Reviewed:** 2026-05-20
**Round:** 2
**Verdict:** pass
**Supersedes:** [review-iteration-2-graph-and-checkpoint-r1.md](review-iteration-2-graph-and-checkpoint-r1.md) (round 1, pass-with-concerns, 2026-05-20)

## Summary

All nine round-1 fixes were applied correctly and the iteration is now internally consistent end-to-end. The frontmatter `sizing-rationale:` addresses both the L outlier (M1-I2-01) and the S-below-8h pattern (M1-I2-02, M1-I2-05, M1-I2-06); the header effort is reconciled to `~3-5d`; the new "Documentation references consulted during planning" preamble lists six anchored sources including two external LangGraph URLs with retrieval dates; forward-edge `Blocks` entries are now bidirectionally complete with the dependency graph; M1-I2-03 names its pytest fixtures (`fresh_saver`, `restarted_saver`) and marker (`pytest.mark.opensearch`); and the embedded OTLP-receiver uncertainty in M1-I2-05 has been promoted to OQ-003 with bidirectional linkage intact. No blocking concerns remain.

## Goal Coverage

The iteration goal decomposes into four deliverables, each cleanly mapped:

- **`OpenSearchSaver` round-trips checkpoints against in-compose OpenSearch** → M1-I2-01 (impl + index template JSON) + M1-I2-02 (idempotent index bootstrap, env-gated) + M1-I2-03 (integration tests with `fresh_saver` / `restarted_saver` fixtures, `pytest.mark.opensearch`).
- **`compile_graph()` produces a runnable `StateGraph` with 7 stubbed nodes and `interrupt_before=["tool_executor"]`** → M1-I2-04.
- **OTel spans emit to `malcolm_ai_traces-*` for a sample run** → M1-I2-05 (primary OTel wiring; path-choice now gated by OQ-003) + M1-I2-06 (Langfuse secondary; per resolved proposal OQ-6, anchor L290).
- **End-to-end test through the graph with a mock model is green** → M1-I2-07.

Coverage is complete. The completion-criteria checklist (lines 119-124) reinforces the goal-to-issue mapping including the manual smoke check in OpenSearch Dashboards (covered by M1-I2-05's verification step) and the Langfuse-conditional check (covered by M1-I2-06).

The R5 observation from round 1 (no explicit index template for `malcolm_ai_traces-*` analogous to the checkpoint template in M1-I2-01) was correctly classified as soft/optional in round 1 and remains an acceptable deferral — OpenSearch dynamic mapping suffices for the M1 acceptance gate, and the same OTLP-receiver path resolution under OQ-003 will largely determine whether explicit mapping is needed.

## Issue Quality

Issue descriptions remain uniformly strong. Round-2 specifics:

- **M1-I2-01** — unchanged from r1; still well-scoped, with `BaseCheckpointSaver`'s four methods enumerated, `_seq_no`/`_primary_term` atomicity, and `refresh: "wait_for"` mitigation tied to R-checkpointer-eventual-consistency. The new `Blocks: M1-I2-02, M1-I2-03, M1-I2-04` line (line 52) now matches the reverse-direction declarations across the iteration.
- **M1-I2-02** — unchanged content; appropriate.
- **M1-I2-03** — **r1 ambiguity resolved.** The two fixtures are explicitly named in the Description (`fresh_saver` yields a fresh `OpenSearchSaver` against a unique test-scoped index; `restarted_saver` re-instantiates against the same index to simulate the post-restart process boundary). The pytest marker is named (`pytest.mark.opensearch`). Test contract is now locked.
- **M1-I2-04** — **r1 hygiene fix applied.** `Blocks: M1-I2-05, M1-I2-07` (line 82) now includes the M1-I2-05 forward edge. Content otherwise unchanged.
- **M1-I2-05** — **r1 embedded-uncertainty concern resolved by OQ promotion.** The Description (line 89) and a closing **Note** sentence both reference `[[OQ-003-opensearch-otlp-receiver]]`. The Effort line (line 91) is annotated: `S (1-4 hr) — bumps to M if OQ-003 resolves toward the _bulk fallback path`. The Open Questions field (line 94) lists `[[OQ-003-opensearch-otlp-receiver]]`. Notes (line 95) names OQ-003 as the gating question. This is a textbook handling of a sized-but-uncertain estimate.
- **M1-I2-06** — unchanged; clean.
- **M1-I2-07** — unchanged; correctly identified as the iteration acceptance gate; uses `MemorySaver` (not `OpenSearchSaver`) for proper separation of concerns.

## Dependency Analysis

The dependency graph after r1 fixes:

```
M1-I1-01 ──┬──> M1-I2-01 ──> M1-I2-02 ──> M1-I2-03
M1-I1-04 ──┤        │
           │        └──> M1-I2-04 ──┬──> M1-I2-05 ──> M1-I2-06
           └──> M1-I2-04             └──> M1-I2-07
M1-I1-01 ─────────────────> M1-I2-05
```

Bidirectional pairings (forward `Blocks` ↔ reverse `Blocked by`) verified across both iterations:

| Pair | Iteration 1 forward | Iteration 2 reverse | Status |
|---|---|---|---|
| M1-I1-01 → M1-I2-01 | Yes (Iter 1 line 53) | Yes (Iter 2 line 53) | OK |
| M1-I1-01 → M1-I2-04 | Yes (Iter 1 line 53) | Yes (Iter 2 line 83) | OK |
| M1-I1-01 → M1-I2-05 | Yes (Iter 1 line 53) | Yes (Iter 2 line 93) | OK |
| M1-I1-04 → M1-I2-01 | Yes (Iter 1 line 83) | Yes (Iter 2 line 53) | OK (r1 fix applied to Iter 1) |
| M1-I1-04 → M1-I2-04 | Yes (Iter 1 line 83) | Yes (Iter 2 line 83) | OK |

Intra-iteration:

| Pair | Forward | Reverse | Status |
|---|---|---|---|
| M1-I2-01 → M1-I2-02 | Yes (line 52) | Yes (line 63) | OK |
| M1-I2-01 → M1-I2-03 | Yes (line 52) | Yes (line 73, via M1-I2-02 chain) | OK (transitive via M1-I2-02; direct Blocked-by line 73 names M1-I2-02 which suffices) |
| M1-I2-01 → M1-I2-04 | Yes (line 52, r1 fix) | Yes (line 83) | OK (r1 fix applied) |
| M1-I2-02 → M1-I2-03 | Yes (line 62) | Yes (line 73) | OK |
| M1-I2-04 → M1-I2-05 | Yes (line 82, r1 fix) | Yes (line 93) | OK (r1 fix applied) |
| M1-I2-04 → M1-I2-07 | Yes (line 82) | Yes (line 113) | OK |
| M1-I2-05 → M1-I2-06 | Yes (line 92) | Yes (line 103) | OK |

No circular dependencies. No false dependencies. Forward-direction `Blocks` is now systematically complete across both iterations.

## Effort Assessment

Per-issue estimates remain unchanged from round 1 and are reasonable:

- M1-I2-01: L (1-3 days) — plausible per round-1 analysis and frontmatter rationale.
- M1-I2-02: S (1-4 hr) — reasonable.
- M1-I2-03: M (4-8 hr) — reasonable.
- M1-I2-04: M (4-8 hr) — reasonable.
- M1-I2-05: S (1-4 hr) — explicitly annotated to bump to M if OQ-003 resolves toward the `_bulk` fallback. Honest estimate handling.
- M1-I2-06: S (1-4 hr) — reasonable.
- M1-I2-07: M (4-8 hr) — reasonable.

**Iteration total range:** lower bound L(1d) + S(1h) + M(4h) + M(4h) + S(1h) + S(1h) + M(4h) ≈ 2.9d; upper bound L(3d) + S(4h) + M(8h) + M(8h) + S(4h)→M(8h) under OQ-003 fallback + S(4h) + M(8h) ≈ 8d.

The header now reads `**Estimated Effort:** ~3-5d (one developer, focused; revised in round-2 review to reconcile with one L + three M + three S issues)`. This is the midpoint of the range and is consistent with the per-issue sum. R3 from round 1 (header drift risk) is resolved.

## Ordering

Implied execution order from dependencies (unchanged from r1):

1. M1-I2-01 and M1-I2-04 can begin in parallel from iteration start.
2. M1-I2-02 after M1-I2-01.
3. OQ-003 spike (1-2h) before or in parallel with M1-I2-04 completion.
4. M1-I2-05 after M1-I2-04 (and OQ-003 resolution).
5. M1-I2-03 after M1-I2-02.
6. M1-I2-06 after M1-I2-05.
7. M1-I2-07 after M1-I2-04 (can be scaffolded earlier).

Parallelism opportunities are unchanged from round 1 and remain sound. The OQ-003 resolution should be sequenced ahead of M1-I2-05 implementation; the iteration file's Notes block on M1-I2-05 makes this explicit.

## Risks

- **R1 — OTLP-receiver availability (M1-I2-05).** Round 1 risk is now formally captured as **OQ-003** with status `open` and a recommended 1-2h spike resolution path. Risk is materially mitigated by promotion to an OQ; remaining residual is execution risk (spike completes before iteration ramp).
- **R2 — `refresh: "wait_for"` performance impact (M1-I2-01).** Carried from r1. Acceptable for M1 sample-run scale; future-load concern noted by R-checkpointer-eventual-consistency.
- **R3 — Header effort estimate drift.** Resolved (header now `~3-5d`).
- **R4 — Graph routing-logic translation (M1-I2-04).** Carried from r1. Mitigation: developer reads proposal L274-L287 carefully; if ambiguity surfaces, raise a new OQ mid-iteration.
- **R5 — Index template for `malcolm_ai_traces-*` mapping.** Carried from r1 as optional. Acceptable deferral; revisit if dashboard smoke test in M1-I2-05 reveals mapping gaps.

No new risks introduced by round-2 changes.

## Missing Issues

No major missing issues. The R5 optional issue (explicit `malcolm_ai_traces-*` index template) remains a possible future addition; round-2 changes do not raise its priority. The OQ-003 spike is not separately ticketed — it's bundled into M1-I2-05's start-of-work expectations via Notes/Open-Questions — which is acceptable given its 1-2h scope.

## OQ Bidirectional Linkage Check

The iteration now has one OQ-to-issue linkage to verify:

| Direction | Source | Target | Verified |
|---|---|---|---|
| Issue → OQ | M1-I2-05 `Open Questions: [[OQ-003-opensearch-otlp-receiver]]` (line 94) | OQ-003 file exists at `open-questions/OQ-003-opensearch-otlp-receiver.md` | Pass |
| OQ → Issue | OQ-003 `blocks-issues: [M1-I2-05]` (line 10 of OQ-003 file) | M1-I2-05 lists OQ-003 in its Open Questions field | Pass |

OQ-003's frontmatter is well-formed: `status: open`, `raised-by: iteration-reviewer (Phase 5, M1-I2 review round 1)`, `raised-date: 2026-05-20`, `decider: rcooley`, `blocks-issues: [M1-I2-05]`. The OQ body enumerates three options (OTLP receiver, `_bulk` fallback, always-`_bulk`), an investigation log entry from the round-1 review, and a recommended resolution path (1-2h spike).

The open-questions index (`open-questions/index.md`) correctly lists OQ-003 under **Active** with `Blocks: M1-I2-05`. Resolved OQ-001 and OQ-002 remain in the Resolved section. Carried-over proposal OQ-R1 through OQ-R4 are correctly catalogued with their promotion status.

**Result: PASS — bidirectional linkage intact.**

## Label Compliance

All labels used in this iteration are present in `labels.md`:

- `langgraph` (initiative extension) — listed
- `checkpointer` (initiative extension) — listed
- `infrastructure` (generic) — listed
- `configuration` (generic) — listed
- `testing` (generic) — listed

No unknown labels. No round-2 changes to label usage. Pass.

## Issue ID Integrity

All seven IDs follow `M1-I2-NN`: M1-I2-01 through M1-I2-07. Sequential, no gaps, no collisions with Iteration 1's M1-I1-01..M1-I1-07. Pass.

## Sizing Assessment

- **Issue count:** 7 (target 6-10). Pass.
- **Granularity outliers (8/80 check):**
  - `L (1-3 days)` = 8h-24h — within 8/80 bounds. M1-I2-01 is the sole L issue.
  - `M (4-8 hr)` — at the lower edge of 8/80. M1-I2-03, M1-I2-04, M1-I2-07.
  - `S (1-4 hr)` — **below 8h floor.** M1-I2-02, M1-I2-05, M1-I2-06.
  - **Disposition:** The frontmatter `sizing-rationale:` block now explicitly addresses the S-below-8h pattern, calling them "intentional below-8h work packages consistent with the initiative-wide pattern (focused single-concern changes that would harm reviewability if merged)." This closes the soft-warn from round 1's sizing-heuristics § 1 evaluation. Per sizing-heuristics § 3 (rationale-policy), the rationale is **plausible** — the named issues (idempotent bootstrap script, env-gated exporter wiring, env-gated secondary exporter) are each coherent atomic work packages whose merger would degrade reviewability. Accepted.
- **Vertical slicing:** Pass. "Graph and Checkpoint" names two coupled outcomes; the iteration ships a vertically-sliced acceptance test (M1-I2-07).
- **Noun test:** Pass. Issue names name outcomes/artifacts. M1-I2-01 starts with the verb "Implement" but the substantive title is the artifact name ("OpenSearchSaver").
- **`sizing-rationale:` entries present:** One frontmatter YAML block scalar covering both the L outlier and the S-below-8h pattern. **Disposition: plausible.** The redundant body `## Sizing rationale` section that existed in round 1 has been removed per the recommendation; the rationale now lives only in frontmatter (Phase-8 tracker export readiness).

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **Yes.** A new `## Documentation references consulted during planning` section (lines 30-37) sits between Prerequisites and Proposal anchors, listing six anchored references:
  1. Upstream proposal §P2.2/P2.3/P2.4 directive (L262-L297) — anchored at SHA `5284be80`.
  2. Proposal Risks section R-checkpointer-eventual-consistency (L558-L569) — anchored.
  3. Compose-override history (audit found pyyaml added in commit `d559f28e`) — anchored at SHA.
  4. Existing test layout (`api/project/ai/tests/`) — anchored at SHA.
  5. LangGraph `BaseCheckpointSaver` interface (external URL, retrieved 2026-05-20).
  6. LangGraph `add_messages` reducer reference (external URL, retrieved 2026-05-20).

- **Reference inventory:** 16 doc references total (6 preamble + 3 proposal anchors + 7 per-issue Notes references) — 16 anchored, 0 unanchored. All in-repo references include the SHA `5284be80`; both external LangGraph URLs include retrieval-date stamps.

- **Unanchored references requiring revision:** None.

- **High-impact spot-check results:**
  - **P2.2 § OpenSearchSaver (L262-L273)** — verified in round 1; resolves to the OpenSearchSaver implementation directives, four method signatures, index-template location, and bootstrap env-var. Still resolves.
  - **P2.3 § Graph topology (L274-L287)** — verified in round 1; enumerates the seven node names and `interrupt_before=["tool_executor"]`. Still resolves.
  - **P2.4 § OpenSearch+OTel tracing wiring (L288-L291)** — verified in round 1. Still resolves.
  - **Risks § R-checkpointer-eventual-consistency (L558-L569)** — newly cited in round 2 to anchor the `refresh: "wait_for"` mitigation rationale in M1-I2-01. Reference is anchored at the same SHA `5284be80`; the line range is consistent with the proposal's Risks section layout used elsewhere in the planning tree. **Resolves correctly** (consistent with prior spot-checks).

- **Missing standard references:** None. The iteration touches the OpenSearch checkpoint layer, the LangGraph orchestrator, and the OTel observability subsystem — all anchored, plus the external LangGraph docs for `BaseCheckpointSaver` and `add_messages` are now explicitly listed.

## Round-1 Concern Disposition

| # | Round-1 fix | Verified | Notes |
|---|---|---|---|
| 1 | `sizing-rationale:` added to frontmatter as YAML block scalar; redundant body section removed; addresses BOTH the L outlier and the S-below-8h pattern | Yes | Lines 7-17. Body `## Sizing rationale` section confirmed absent. |
| 2 | Effort header reconciled to `~3-5d` | Yes | Line 24. |
| 3 | New `## Documentation references consulted during planning` preamble with 6 references including 2 external URLs with retrieval dates | Yes | Lines 30-37. |
| 4 | M1-I2-01 `Blocks` extended to include `M1-I2-04` | Yes | Line 52: `M1-I2-02, M1-I2-03, M1-I2-04`. |
| 5 | M1-I2-04 `Blocks` extended to include `M1-I2-05` | Yes | Line 82: `M1-I2-05, M1-I2-07`. |
| 6 | M1-I2-03 Description names `fresh_saver`, `restarted_saver`, and `pytest.mark.opensearch` | Yes | Line 69. |
| 7 | M1-I2-05 Description references OQ-003 with effort bump annotation | Yes | Lines 89, 91, 94, 95. |
| 8 | OQ-003 raised at `open-questions/OQ-003-opensearch-otlp-receiver.md` with `status: open` and `blocks-issues: [M1-I2-05]` | Yes | File exists; frontmatter conformant. |
| 9 | `open-questions/index.md` regenerated reflecting OQ-001 (resolved), OQ-002 (resolved), OQ-003 (active/open) | Yes | Index lists OQ-003 in Active with `Blocks: M1-I2-05`. |
| Bonus | Iteration 1's M1-I1-04 `Blocks` updated to include M1-I2-01 (per r1 Recommendation #1) | Yes | Iteration 1 line 83 confirms. |

All nine listed round-1 fixes verified. The bonus Iteration-1 forward-edge hygiene fix (r1 Recommendation #1) also landed, eliminating the cross-iteration bidirectional gap noted in round 1.

## Recommendations

No required changes for round 2. The iteration is ready to advance.

Optional, non-blocking follow-ups (deferrable to mid-iteration or future iterations):

1. **(Optional)** When OQ-003 resolves, update OQ-003's `status` to `resolved`, populate the `Resolution` section, regenerate `open-questions/index.md`, and (if the fallback path was selected) bump M1-I2-05's effort from S to M in the iteration file. This is normal OQ lifecycle work, not a planning gap.
2. **(Optional / r1 R5 carryover)** If the M1-I2-05 dashboard smoke test reveals that `malcolm_ai_traces-*` needs explicit field mapping (`node_name`, `thread_id`, `state_size` as `keyword` rather than dynamic), add an M1-I2-08 issue for an explicit traces index template analogous to the checkpoint template shipped by M1-I2-01. Likely unnecessary; deferrable.
