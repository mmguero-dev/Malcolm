---
title: "Review: Iteration 1 — Caller Migration (Round 2)"
type: note
permalink: prop-langgraph-0513/planning/m3-cutover-and-acceptance/review-iteration-1-caller-migration
tags: [planning-review, iteration-review, milestone-3]
---

# Review: Iteration 1 — Caller Migration (Round 2)

**Milestone:** M3 — cutover-and-acceptance
**Reviewed:** 2026-06-10
**Round:** 2
**Supersedes:** [R1 archived](review-iteration-1-caller-migration-r1.md)
**Verdict:** pass

## Summary

R2 verifies all six R1 recommendations were applied to the iteration file substantively, with explicit `R1 rec #N` markers at the touchpoints. The revisions tighten the iteration without expanding scope or perturbing the dependency graph: `tests/_route_contracts.py` is now a first-class deliverable in two places (M3-I1-03 description body and iteration completion criteria), the `/ask` `mode`-axis ambiguity is disambiguated in M3-I1-03 before edits start, the MCP graph-singleton persistence semantics are stated in M3-I1-05, the M3-I1-06 grep-audit scope is clarified for `tests/` and historical-doc exemptions, the AI_BRANCH_OVERVIEW deferral is acknowledged in completion criteria, and the M3-I1-01 audit-write verification check is wired into Notes. No regressions: dependency graph, issue IDs, label set, SHA anchors, sizing rationale, and OQ linkage all unchanged from R1's verified baseline. Verdict promoted from R1's `pass-with-concerns` to `pass`.

## R1 Recommendation Disposition

| R1 Rec | Target | Diff location in iteration file | Disposition |
|---|---|---|---|
| **R1.1** — `_route_contracts.py` as first-class deliverable in M3-I1-03 | M3-I1-03 description + iteration completion criteria | M3-I1-03 Description, last clause: "**Deliverable (R1 rec #1, first-class):** `tests/_route_contracts.py` (or inline fixture dicts in `tests/test_routes.py`) carrying pre-migration response shapes captured against SHA `c639e740` for `/ask`, `/workflow`, `/execute`, `/status`, `/commands` MUST exist before M3-I1-06's legacy-code deletion runs..."; mirrored in completion criteria final bullet "**`tests/_route_contracts.py` produced (R1 rec #1):**..."; M3-I1-06 description also reinforces with "**Pre-deletion gate:** also verify `tests/_route_contracts.py` (the M3-I1-03 deliverable) exists before the legacy `routes.py` shrinks..." | **applied** — three-layer enforcement (per-issue DoD, cross-issue pre-deletion gate, iteration-level completion criterion) |
| **R1.2** — `mode`-axis semantics disambiguation in M3-I1-03 | M3-I1-03 description | M3-I1-03 Description, early body: "**Two distinct `mode` axes to disambiguate before edits start (R1 rec #2):** (i) the request-level `mode` body field on legacy `/ask` accepts values like `navigate` / `data` / `execute` per routes.py L143/L182/L194; (ii) the safety-mode axis is independent (`single` / `two_step` / `disabled`) and is set by the upstream `router` node into `state.safety_mode`. The new `/ask` route preserves axis (i) verbatim... routes axis (ii) via `RunnableConfig.configurable.safety_mode`... Spot-check the legacy handler at issue start to confirm both axes are preserved without conflation." | **applied** — both axes named explicitly with line citations; spot-check action is concrete |
| **R1.3** — MCP `ask`-via-paused-graph persistence + config-drift watch | M3-I1-05 Notes | M3-I1-05 Notes: "**Graph-singleton persistence note (R1 rec #3):** each MCP `ask` invocation generates a thread_id that the graph's `OpenSearchSaver` will persist a checkpoint for — the thread sits in `malcolm_ai_checkpoints-*` until garbage-collected per the saver's retention policy. This is intentional: it matches the Flask-side singleton pattern, and the saver's retention is the right cleanup surface. No special MCP-side cleanup needed. **Configuration drift watch:** the MCP graph singleton and the Flask graph singleton share the same `_build_client()` helper... but the graph compile-time options (retry policy, refresh semantics if those become configurable post-M2 Phase 3) COULD diverge — flag any future asymmetric config edits in this issue's outcome bullet." | **applied** — clarifier present + the bonus "config-drift watch" addresses the implicit risk R1 flagged in the second sentence of the recommendation |
| **R1.4** — M3-I1-06 grep-path scope + docs exemption | M3-I1-06 description | M3-I1-06 Description, mid-paragraph: "**The grep path list `api/ docs/ scripts/` includes `api/project/ai/tests/` transitively (R1 rec #4)** — test imports of the deleted modules are scrubbed alongside production-code imports. Any matching reference inside `docs/ai-integration/onboarding-05-08-2026.md` (the audit snapshot) or other historical-content docs is treated as an acceptable exemption (those are immutable audit records, not live callers); document any such exemption in the commit message body alongside the grep output." | **applied** — both prongs (test-scope clarification + historical-content exemption with documentation requirement) addressed |
| **R1.5** — AI_BRANCH_OVERVIEW deferral in iteration completion criteria | Iteration completion criteria | Penultimate bullet: "**Documentation deferral acknowledged (R1 rec #5):** `AI_BRANCH_OVERVIEW.md` env-var documentation (new `AI_ENABLED` from M3-I1-04, `OPENSEARCH_VERIFY_SSL` from M2-I1-01, `langchain_provider:` / `fallback_chain:` model-card fields from M1-I1-03 / M2-I2-04) is **explicitly deferred to M3-I2-08** per proposal P8.3 — this iteration is code-only, no docs prose written here. M3-I1's close-out is not blocked by AI_BRANCH_OVERVIEW chasing." | **applied** — boundary made explicit; enumeration of which env vars are deferred adds traceability beyond what R1 asked for |
| **R1.6** — M3-I1-01 audit-write verification (optional) | M3-I1-01 Notes | M3-I1-01 Notes, last clause: "**Audit-write path verification at implementation start (R1 rec #6):** whichever path is chosen (prebuilt `ToolNode` vs hand-rolled), run a sanity check that the wrapper's `audit_wrap` still fires — prebuilt `ToolNode` may invoke tools through a path that bypasses the wrapper composition; verify by asserting `state.audit_trail` length increments by exactly 1 after a successful tool dispatch (this is a fixture-level invariant, not a new test file)." | **applied** — concrete verification recipe (assert `audit_trail` length increments by 1) rather than vague "verify"; scoped as a fixture-level invariant so it doesn't bloat the test surface |

All six recommendations addressed substantively. None lip-service.

## Goal Coverage

Re-verified at R2: every clause of the iteration goal still maps to an issue (M3-I1-01 → real `_tool_executor`; M3-I1-02 → workflow_advance + model-override; M3-I1-03/04 → Flask routes; M3-I1-05 → MCP tools; M3-I1-06 → deletions; M3-I1-07 → contract verification). R1 finding "no gaps" persists; revisions did not add or remove issues. **R1 finding resolved at R2 (sustained).**

## Issue Quality

Re-verified at R2. Issue bodies remain unusually detailed; the R2 revisions add precision without diluting clarity. Specific re-checks:

- **M3-I1-01**: `tool="unknown"` graceful no-op contract preserved; the new audit-write verification clause (R1.6) appears at the end of Notes where implementation start-of-work checks belong. Good placement.
- **M3-I1-02**: unchanged from R1. Two sub-parts (audit-tag rename + body completion; model-override consumption) still independently testable.
- **M3-I1-03**: now carries explicit `mode`-axis disambiguation (R1.2) up-front in description and the `_route_contracts.py` first-class-deliverable clause (R1.1) at the end. Both edits are in the description body, not buried in Notes — good visibility.
- **M3-I1-04**: unchanged from R1.
- **M3-I1-05**: new graph-singleton-persistence note (R1.3) plus the configuration-drift watch addresses both R1 ambiguities and a forward-looking risk.
- **M3-I1-06**: grep-path scope clarified (R1.4) for `tests/` transitively and historical-doc exemption pathway; the pre-deletion gate now explicitly checks for `tests/_route_contracts.py` existence, layering on top of the M3-I1-03 per-issue DoD.
- **M3-I1-07**: unchanged from R1; comprehensive six-route-test plan with the `test_confirm_409_on_double_resolve` tightening.

**R1 finding "one minor ambiguity around M3-I1-05" resolved at R2** via the explicit persistence-and-cleanup statement. No new concerns surfaced.

## Dependency Analysis

Re-verified: the R2 revisions are purely descriptive elaborations within existing issues. No `Blocks:` or `Blocked by:` line was modified. Re-running the topology check:

```
R1:  M3-I1-01 (real _tool_executor)
R2:  M3-I1-02  ∥  M3-I1-03  ∥  M3-I1-04  ∥  M3-I1-05
R3:  M3-I1-06 (deletions — grep audit gate)
R4:  M3-I1-07 (acceptance gate)
```

Cross-checks (re-verified at R2):
- M3-I1-01 `Blocks:` [03, 04, 05, 07] ✓
- M3-I1-02 `Blocks:` [07] only, `Blocked by:` empty ✓
- M3-I1-06 `Blocked by:` [03, 04, 05] ✓ — plus the implicit `tests/_route_contracts.py` existence gate added by R1.1 is consistent with this ordering (the file is produced inside M3-I1-03, which 06 already blocks on)
- M3-I1-07 `Blocked by:` [02, 06] ✓

No cycles, no missing edges, no R2-introduced ordering drift. **R1 finding resolved at R2 (sustained).**

## Effort Assessment

Re-verified at R2. Aggregate range remains ~27–46h. No R2 revision changed any issue's effort estimate. The added clauses (R1.1–R1.6 absorption) are documentation-level inside existing issues — they don't expand scope, so the estimates stand. R1 calibration note (~45% M2 overrun, dependency-chain wall-clock) carries forward unchanged. **R1 finding resolved at R2 (sustained).**

## Ordering

Re-verified at R2. The R1 sequencing note ("`_route_contracts.py` capture must happen inside M3-I1-03 before M3-I1-06") is now operationalized as a per-issue completion line in M3-I1-03 plus a pre-deletion gate check in M3-I1-06 — the second-layer check makes the ordering invariant a code-readable assertion, not just an instruction. **R1 finding resolved at R2.**

## Risks

Re-running the R1 risk register against R2:

- **R-contract-capture-timing** — **RESOLVED at R2.** R1.1 added the per-issue DoD line and M3-I1-06's pre-deletion existence check. Two-layer enforcement closes the risk.
- **R-`/ask`-mode-semantic-drift** — **RESOLVED at R2.** R1.2 explicitly disambiguates `mode` (axis i: navigate/data/execute) vs `safety_mode` (axis ii: single/two_step/disabled) before edits start.
- **R-MCP-graph-singleton-isolation** — **MITIGATED at R2.** R1.3's clarifier states the persistent-checkpoint behavior is intentional and adds a config-drift watch for future asymmetric changes. Risk downgraded to a watch item.
- **R-`ToolNode`-vs-hand-rolled-decision** — **MITIGATED at R2.** R1.6's audit-write verification clause makes the late-surfacing schema-composition risk a documented start-of-implementation check.
- **R-test-fixture-curation-debt** — **UNCHANGED.** M3-I1-07's M-sized estimate still trends toward the upper end of M; if fixture curation surfaces gaps in `_route_contracts.py`, the work could spill into M3-I2. Not blocking; flag for execution monitoring.

No new R2 risks surfaced.

## Missing Issues

R1 observations both resolved at R2:

- **Doc/supersession-patch touchpoint absence** — RESOLVED. The iteration completion criteria now explicitly defers AI_BRANCH_OVERVIEW.md updates to M3-I2-08 (R1.5).
- **`loop.py` import-cleanup in `tests/`** — RESOLVED. M3-I1-06 description now explicitly states `api/project/ai/tests/` is covered transitively by `api/` in the grep audit (R1.4).

No new R2 missing issues.

## OQ Bidirectional Linkage Check

Re-verified at R2: the iteration file's "Open Questions" field is still empty (`—`) on all 7 issues. `open-questions/index.md` still shows zero active OQs (six resolved: OQ-001 through OQ-006; none deferred). No `OQ-NNN-` token appears in the iteration file. The R2 revisions did not add or remove OQ references.

**Linkage check: PASS** (zero OQs referenced; nothing to cross-verify). R1 finding resolved at R2 (sustained).

## Label Compliance

Re-verified at R2 against `labels.md`. The R2 revisions did not introduce new labels. All labels in M3-I1-01 through M3-I1-07 are present in the effective label set:

- `langgraph` ✓, `audit` ✓, `breaking-change` ✓, `model-routing` ✓, `flask-api` ✓, `configuration` ✓, `mcp` ✓, `testing` ✓

No unknown labels. **R1 finding resolved at R2 (sustained).**

## Issue ID Integrity

Re-verified at R2. All IDs unchanged: M3-I1-01 through M3-I1-07 — sequential, no gaps, no collisions, format-correct per `M<X>-I<N>-<seq>`. **R1 finding resolved at R2 (sustained).**

## Sizing Assessment

Re-verified at R2:

- **Issue count:** 7 (target 6–10) — within band. ✓
- **Granularity outliers:** Two S-rated (M3-I1-02, M3-I1-04). Both justified inline + at iteration-level `sizing-rationale:` per R1 disposition. Unchanged at R2.
- **Vertical slicing:** PASS — "Caller Migration" is an outcome (complete caller surface driven by the new graph with hand-rolled loop deleted). Unchanged.
- **Noun test:** PASS — verb-led names (Rewrite, Delete) are acceptable per R1's reasoning; outcome remains clear.
- **`sizing-rationale:` entries:** present at iteration level, covers issue count + S-rated outliers + vertical-slicing — **plausible.**

**R1 finding resolved at R2 (sustained).**

## Documentation References (v1.1+)

Re-verified at R2:

- **Iteration-level preamble present:** YES — unchanged from R1 (17+ references; all anchored at `c639e740` or internal planning-tree cross-refs; one external LangGraph `ToolNode` reference dated 2026-06-09).
- **Reference inventory:** unchanged from R1 (~17 total; 14 anchored to SHA, 3 planning-tree cross-refs, 1 external dated).
- **SHA-anchor drift check:** R2 revisions did not touch any of the 12 high-impact spot-check anchors verified in R1. The text additions for R1.1–R1.6 cite no new SHAs; they cite line numbers already verified in R1's spot-check pass (`routes.py:L143/L182/L194` for `/ask` `mode` axis appears in R1.2's new text — this is within the L125-L251 range R1 already verified at SHA `c639e740` for the `/ask` route, so the citation is consistent with the verified anchor).
- **No new unanchored references.**
- **Missing standard references:** none.

**R1 finding resolved at R2 (sustained).**

## Recommendations

No new recommendations. All six R1 recommendations applied substantively; no R2 concerns surfaced.

**Verdict:** **pass**. The iteration is ready for execution. M3-I1's worktree fan-out can begin at R2 (M3-I1-01 first; then M3-I1-02/03/04/05 in parallel; then M3-I1-06; then M3-I1-07).
