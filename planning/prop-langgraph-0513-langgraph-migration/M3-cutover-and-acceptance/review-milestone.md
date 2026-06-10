---
title: "Milestone Review: M3 — Cutover and Acceptance"
type: note
permalink: prop-langgraph-0513/planning/m3-cutover-and-acceptance/review-milestone
tags: [planning-review, milestone-review, milestone-3]
---

# Milestone Review: M3 — Cutover and Acceptance

**Reviewed:** 2026-06-10
**Verdict:** ready

## Summary

M3's two-iteration plan covers proposal phases P6 (caller migration), P7 (acceptance — benchmarks + integration), and P8 (documentation + supersession) at full goal fidelity, with explicit closure of every M2 carryover documented in `M2-tools-safety-workflow/iteration-2-safety-and-workflow.md` (M2-I2-03 `pending_confirmation` follow-up, M2-I2-05 per-step model override TODO, M2-I2-06 `.stub` audit-tag rename, M2-I2-08 `tool="unknown"` graceful no-op contract). Both iteration reviews are at terminal verdicts (M3-I1 R2 = `pass`; M3-I2 R1 = `pass-with-concerns` with reviewer's explicit "No revision required"); the inbound M2→M3 contract is well-defined and consumed at concrete file paths; the outbound M3→production handoff is the milestone-terminal acceptance gate at M3-I2-08 (ADR-007 finalization + AI_BRANCH_OVERVIEW rewrite). Sizing is healthy across 15 issues (7+8), the 100% rule holds at the iteration boundary, the contingent-OQ pattern for OQ-R2 (Gemma 4 vs Llama 3.1 8B) is the appropriate posture given the data-driven trigger, and cross-iteration SHA consistency at `c639e740` is verified (24+32=56 anchored references with no drift). No blocking OQs; no `risk-acceptance-log.md` needed.

## Goal Coverage Analysis

The milestone goal ("Flask `/mapi/ai/v1/*` and MCP `ask`/`workflow` driven by the new graph; hand-rolled loop deleted; 14-query benchmark ≥ baseline; doc supersession patches applied. (P6-P8, ~3.5d)") decomposes into eight executable clauses, each mapped 1:1 to issues across the two iterations with no gap and no overlap:

| Goal clause | Iteration | Issue(s) |
|---|---|---|
| Real `_tool_executor` body + `pending_confirmation` clearing | I1 | M3-I1-01 |
| Real `_workflow_advance` + per-step model override consumption | I1 | M3-I1-02 |
| Flask `/ask` + `/workflow` rewrite | I1 | M3-I1-03 |
| Flask `/execute` + `/status` + `/commands` + docstring cleanup | I1 | M3-I1-04 |
| MCP `ask` + `workflow` rewrite | I1 | M3-I1-05 |
| Delete `agent/loop.py`, legacy `agent/models.py`, `llm/safety.py`, `ToolRegistry` shim | I1 | M3-I1-06 |
| `tests/test_routes.py` golden-path acceptance gate | I1 | M3-I1-07 |
| 14-query benchmark primary (`ollama-llama-3_1-8b`) ≥ baseline | I2 | M3-I2-01 |
| 14-query benchmark fallback floor (Anthropic Haiku) ≥ 95% | I2 | M3-I2-02 |
| `tests/test_e2e_workflow.py` (5 shipped workflows through real `_tool_executor`) | I2 | M3-I2-03 |
| `tests/test_hitl_resume.py` (destructive interrupt + `/confirm` round-trip) | I2 | M3-I2-04 |
| `tests/test_checkpoint_resume.py` (`OpenSearchSaver` across process restarts) | I2 | M3-I2-05 |
| `tests/test_integration.py` `@pytest.mark.skip_if_no_external_mcp` decorator | I2 | M3-I2-06 |
| Apply all 14 supersession patches + delete fork-local SOP case-study | I2 | M3-I2-07 |
| `AI_BRANCH_OVERVIEW.md` + ADR-007 finalization (milestone acceptance gate) | I2 | M3-I2-08 |

Two acceptance gates positioned correctly: M3-I1-07 (`test_routes.py`) is the I1 iteration-terminal gate; M3-I2-08 (ADR-007 `Implemented` flip + "Post-implementation realities" enumeration) is the milestone-terminal gate per proposal success criterion #8. **No coverage gap detected.**

## Iteration Sequencing

The sequencing is correct and matches the proposal's P6 → P7 → P8 ordering:

- **I1 first** (caller migration): the real `_tool_executor` body (M3-I1-01) is a hard prerequisite for I2 — every test in I2-03/04/05 and the benchmark in I2-01 exercises the real tool dispatch path. There is no realistic parallelization between I1 and I2 because I2's tests assert against I1's deletions (M3-I1-06 must complete before I2's regression checks pass).
- **Within I1**: four-round structure (R1 M3-I1-01 solo → R2 four-way fan-out M3-I1-02 ∥ M3-I1-03 ∥ M3-I1-04 ∥ M3-I1-05 → R3 M3-I1-06 solo grep-audit gate → R4 M3-I1-07 acceptance gate). I1 R2 review verified the topology.
- **Within I2**: three-round structure (R1 M3-I2-01 solo benchmark-harness migration → R2 six-way fan-out M3-I2-02 ∥ M3-I2-03 ∥ M3-I2-04 ∥ M3-I2-05 ∥ M3-I2-06 ∥ M3-I2-07 → R3 M3-I2-08 solo milestone acceptance gate).

For a solo developer the linearization I1 → I2 with the per-iteration sub-DAGs is the right path. No iteration could be reordered or parallelized at the milestone level.

## Cross-Iteration Dependencies

Cross-iteration deps are explicit and traceable through `Blocked by:` clauses on every I2 issue:

| Edge | Concrete contract |
|---|---|
| M3-I2-01 → M3-I1-01, M3-I1-03 | benchmark drives `compile_graph()` via real `_tool_executor` and (optionally) `/ask` route |
| M3-I2-03 → M3-I1-01, M3-I1-02 | E2E workflow tests assert against real `_tool_executor` + `_workflow_advance` |
| M3-I2-04 → M3-I1-01, M3-I1-03 | HITL resume starts via real `/ask` or `/workflow` route; `_tool_executor` clears `pending_confirmation` |
| M3-I2-05 → M3-I1-01, M3-I1-03 | checkpoint resume drives real `/workflow` route |
| M3-I2-08 → M3-I2-01..07 | every prior I2 issue contributes a fact reflected in AI_BRANCH_OVERVIEW + ADR-007 |
| (I2 regression check) → M3-I1-06 | I2 completion criteria re-runs the grep audit on the deletions |

Dependency-graph sketch (cross-iteration edges shown explicitly):

```
I1:  01 ──┬─→ 03 ───┐
         ├─→ 04 ──┐ │
         ├─→ 05 ─┐│ │
     02 ─┐       ││ │
         └────→ 06 → 07
                 │      
                 │ (real tool exec / route surface consumed by every I2 test)
                 ▼      
I2:  01 ──┬─→ 02 ─┐
         │         │
         ├─→ 03 ──┤
         ├─→ 04 ──┤───→ 08
         ├─→ 05 ──┤
         │   06 ──┤
         │   07 ──┘
```

No hidden cross-iteration deps surfaced during this review. The M3-I2-08 ↔ M1-I1-02 (ADR-007 file) edge is the content-binding for the milestone acceptance gate and is visibly honored in M3-I2-08's description.

## Iteration Review Summary

### Iteration 1 — caller-migration (current verdict: `pass`, R2)

**R1 concerns raised (6 recommendations, all non-blocking):**

1. **R1.1** — `tests/_route_contracts.py` as first-class deliverable in M3-I1-03 → resolved at R2 via three-layer enforcement (per-issue DoD in M3-I1-03 description, cross-issue pre-deletion gate in M3-I1-06, iteration-level completion criterion final bullet).
2. **R1.2** — `mode`-axis disambiguation (`navigate|data|execute` vs `single|two_step`) in M3-I1-03 → resolved at R2 with both axes named explicitly + spot-check action with routes.py line citations.
3. **R1.3** — MCP graph-singleton persistence semantics + config-drift watch in M3-I1-05 → resolved at R2 with explicit clarifier (saver retention is the cleanup surface) + forward-looking risk note.
4. **R1.4** — M3-I1-06 grep-audit path scope + historical-doc exemption → resolved at R2 with both prongs addressed (test scope clarified; `onboarding-05-08-2026.md` audit-snapshot exemption documented).
5. **R1.5** — AI_BRANCH_OVERVIEW deferral in iteration completion criteria → resolved at R2 with boundary made explicit and enumeration of deferred env vars.
6. **R1.6** — M3-I1-01 audit-write path verification check → resolved at R2 with concrete recipe (assert `audit_trail` length increments by exactly 1; fixture-level invariant).

**Outstanding for milestone review:** none. All six R1 recs absorbed substantively; R2 confirmed no regressions to dependency graph, issue IDs, label set, SHA anchors, sizing rationale, or OQ linkage. R2 verdict promoted from R1 `pass-with-concerns` to `pass`.

### Iteration 2 — acceptance-and-docs (current verdict: `pass-with-concerns`, R1 — reviewer's explicit "No revision required")

**R1 concerns raised (5 findings, all non-blocking):**

- **F1 (minor)** — M3-I2-01 benchmark caller-surface ambiguity (route vs `compile_graph()` directly): the description's main paragraph says `compile_graph()` directly; the Blocked-by line says "confirm at issue start". Reviewer's recommendation: lock the decision at issue-start to `compile_graph()` directly (isolates routing accuracy from HTTP envelope). **Disposition: runtime call, no iteration-revision needed.**
- **F2 (minor)** — Patch 2 section-header label drift in `supersession-patches.md` (claims `§"Design principles"`; actual L296 is in `## What's NOT Here`). The patch's line target and text-to-replace are correct; only the section-header label is off. Reviewer's recommendation: fix the section-header label inline when M3-I2-07 applies Patch 2. **Disposition: M3-I2-07's own "locate by content-match" guidance covers this; no iteration-revision needed.**
- **F3 (informational)** — M3-I2-05 process-restart simulation is novel territory; if saver defect surfaces, estimate could overflow 50-100%. Flag for execution-time monitoring.
- **F4 (informational)** — M3-I2-07 "single-commit landing" of 14 patches across 7 files + directory deletion is the largest single change in this iteration. The rationale is sound; reviewer suggests staging incrementally but committing once.
- **F5 (informational)** — M3-I2-08 transcription burden on the boundary (9 distinct deviations to document in ADR-007 "Post-implementation realities"). M (4-8h) estimate is plausible but tight; M2 calibration signal in `sizing-rationale:` is the appropriate hedge.

**Outstanding for milestone review:** none requiring iteration-revision. F1 and F2 are execution-time fixes already provisioned by iteration mechanics; F3/F4/F5 are execution-time monitoring flags. Reviewer's explicit "No revision required" indicates the pass-with-concerns floor is not a Phase 6 gate-blocker.

## Cumulative Effort Assessment

| Iteration | Issue count | Effort range (header) | Issue-sum lower | Issue-sum upper |
|---|---|---|---|---|
| I1 — caller-migration | 7 (5 M, 2 S) | ~27-46h (~3.5-6d) | ~22h | ~44h |
| I2 — acceptance-and-docs | 8 (6 M, 2 S) | ~26-56h (~3-7d) | ~26h | ~52h |
| **Milestone total** | **15** | **~53-102h (~6.5-13d)** | **~48h** | **~96h** |

Proposal Implementation Summary sizes M3 (P6+P7+P8) at **~3.5d**. The plan-tree midpoint (~75h ≈ ~9.5d at solo pace) is materially above the proposal's headline figure but consistent with M2's calibration signal (M2 milestone effort midpoint hit ~8d vs proposal's ~5.5d — ~45% over). Both iterations explicitly absorb this calibration in their `Estimated Effort:` framings ("M2 calibration signal — milestone effort midpoint exceeded proposal by ~45% — pushes the realistic estimate to the high end of the envelope"). **No deadline conflict** — this initiative has no externally imposed deadline. The dependency-chain wall-clock (R1 solo → R2 fan-out → R3 solo → R4 solo for I1; R1 solo → R2 six-way → R3 solo for I2) extends calendar time even with parallelism. **Plausible** at the upper-end framing given the M2 precedent.

## Open-Question Blocking Status

Per Dimension 6 (MANDATORY GATE):

| OQ | Status | Resolution date | `blocks-milestones` | `blocks-issues` | Override needed? | Disposition |
|---|---|---|---|---|---|---|
| OQ-R2 (Gemma 4 vs Llama 3.1 8B) | not promoted (contingent; carried-over-from-proposal table) | n/a — data-driven trigger | `[M3]` (carryover row) | M3-I2-01 (contingent — only promotes to OQ-007 if benchmark fails ≥-baseline gate) | n/a | **Acceptable.** |

**Contingent-OQ pattern verification against the SOP's gating rule** (`agents/milestone-reviewer.md:L58-L61`):

> "If status is `open` or `investigating` AND there is no corresponding entry in `risk-acceptance-log.md` → verdict MUST be `needs-iteration-revision` or higher."

OQ-R2's status is **neither `open` nor `investigating` nor `resolved` nor `deferred`** — it is **not yet promoted**, sitting in the index's "Carried over from the proposal" table (`open-questions/index.md:L46`) with promotion-status `not yet promoted`. The promotion trigger is M3-I2-01's benchmark outcome: pass → no promotion needed; fail → OQ-007 promotion with M3-I2-01's failure data as the investigation log. M3-I2-01 Notes formally adopt this framing: "**contingent**: only promoted to OQ-007 if this issue's benchmark fails the ≥-baseline gate. At planning time the OQ stays in the carried-over-from-proposal list, NOT in `open-questions/active/`."

This pattern is consistent with the SOP's promotion semantics for the following reasons (M3-I2 R1 review's Dimension 8 analysis explicitly endorses this judgment):

1. The question is **data-driven** — it cannot be answered or meaningfully constrained at planning time; the benchmark *is* the answer.
2. Promoting it to an open OQ-007 at planning time would carry no investigation log content (nothing to investigate until M3-I2-01 runs) and would artificially block M3-I2-01 itself (which must run to produce the data).
3. The gate-fail-then-promote path produces a fully-formed active OQ at promotion time, with the failure-mode data as the investigation log content.
4. The carried-over-from-proposal-list entry + PAUSE-and-promote rule provide sufficient bidirectional linkage at planning time.

**Gate result: CLEARS.** No blocking OQs in `open` or `investigating` status. No `risk-acceptance-log.md` needed (and the file correctly does not exist). The verdict floor is `ready`, not `ready-with-override`.

## Integration Points

### Inbound (M2 → M3): well-defined and locatable

| Handoff | M2 ships (issue + file) | M3 consumes (issue) | Status |
|---|---|---|---|
| `build_all_tools(state) -> list[BaseTool]` audited registry | M2-I1-05 — `agent/tools_registry.py` | M3-I1-01 (real `_tool_executor` dispatch path) | **Well-defined** — wrapper's composed `args_schema` (M2-I2-01 fix) makes ToolNode-driven invocation work. |
| `state.pending_confirmation` written by `_tool_selector` on destructive tools | M2-I2-02 — destructive manifest amendment | M3-I1-01 (clears on successful execution) | **Well-defined** — closes M2-I2-03 follow-up at the tool-executor side. |
| `POST /mapi/ai/v1/confirm` Flask route + `_get_confirm_graph()` lazy-builder pattern | M2-I2-03 — `routes.py:L426-L573` | M3-I1-03/04/05 (Flask routes + MCP tools all reuse the pattern) | **Well-defined** — same singleton graph instance for resume parity. |
| Model-card `fallback_chain:` + defensive-routing chain dedup | M2-I2-04 + integration commit `44149431` | M3-I1-02 (per-step model override consumption), M3-I2-01/02 (benchmark of primary + fallback floor) | **Well-defined** — chain-length cap, dedup via set tracking, `model_lookup` callable contract. |
| `workflow_executor.execute_step` + `enforce_allowlist` + `CURRENT_STEP_KEY` stash | M2-I2-05 — `agent/workflow_executor.py` | M3-I1-02 (per-step model override read from `prev_results[CURRENT_STEP_KEY]["model"]`) | **Well-defined** — TODO marker removal is the close-criterion. |
| `tool="unknown"` graceful no-op contract | M2-I2-08 (`enforce_allowlist` reject-and-replace) | M3-I1-01 (graceful `ToolMessage` + AuditEntry no-op) | **Well-defined.** |
| `OpenSearchSaver` `put_writes` upsert + `put` retry-on-conflict (M2 Phase 3 fixes) | M2 Phase 3 `343b2f75`, `21dd766a` | M3-I2-04 (HITL live-OS test), M3-I2-05 (process-restart resume) | **Well-defined and production-ready** — 278/278 + 5/5 live HITL smoke GREEN. |
| OTel callback wiring + `malcolm_ai_traces` template (M2 Phase 3 fix) | M2 Phase 3 `56d0b0fb` (Patch 14) | M3-I2-08 (AI_BRANCH_OVERVIEW + ADR-007 documentation surfaces) | **Well-defined.** |
| 14 supersession patches catalogued | M1+M2 cumulative — `supersession-patches.md` | M3-I2-07 (apply all 14; strike Patch 7 per Patch 11 supersession) | **Well-defined** — checkbox-based application trail. |

### Outbound (M3 → production): the milestone-terminal gate

M3 is the terminal milestone; "outbound" means the production-readiness handoff:

| Handoff | M3 ships (issue) | Production consumes | Locatability |
|---|---|---|---|
| Hand-rolled loop deleted; greenfield code path | M3-I1-06 (grep audit: zero hits in `api/ docs/ scripts/`) | the `langchain-poc` branch fast-forwards into the production branch | **Locatable** — single deletion commit + grep output. |
| Flask `/mapi/ai/v1/*` contract unchanged (success criterion #6) | M3-I1-07 (`test_routes.py` golden-path) | external HTTP callers (no contract change) | **Locatable** — `tests/_route_contracts.py` is the baseline reference. |
| MCP `ask`/`workflow` tool schemas unchanged (success criterion #7) | M3-I1-05 (MCP rewrite preserving response shapes) | external MCP clients (Claude Desktop, Cursor) | **Locatable** — `@mcp.tool()` registrations remain. |
| 14-query benchmark ≥ baseline + Haiku ≥ 95% floor (success criterion #4) | M3-I2-01, M3-I2-02 | `benchmark_results/results.jsonl` committed | **Locatable.** |
| HITL + checkpoint resume round-trip (success criteria #3, #5) | M3-I2-04, M3-I2-05 | live-OS test suite | **Locatable.** |
| ADR-007 Status `Implemented` + post-implementation realities (success criterion #8) | M3-I2-08 | `docs/adr/007-langgraph-orchestrator.md` | **Locatable** — milestone-terminal acceptance gate. |

**No underspecified handoffs.** Every M3→production contract names either a file path, a public route/tool, or a verifiable test artifact.

## Restructuring Signal

No restructuring signal. The two-iteration boundary (P6 vs P7+P8) is the natural one: I1 ships the caller-migration code surface (Flask + MCP + deletions), I2 ships the acceptance evidence (benchmarks + tests + supersession + docs). The decision-history entry from 2026-06-09T23:30 explicitly justifies the split: I1 is the code-only iteration; I2 is the proof-and-document iteration. The 100% rule holds at the iteration boundary (verified below). M3-I1-04's docstring/`AI_ENABLED` work is code-only (the doc-prose for `AI_ENABLED` is explicitly deferred to M3-I2-08 per R1.5). **Verdict component: pass.**

## Sizing Assessment

- **Iteration count:** 2 (target 2–5). **PASS.**
- **Implied time-span:** ~6.5-13 calendar days. (Warn threshold > 12 weeks; split-required at > 26 weeks.) **PASS** with substantial margin even at the upper estimate.
- **Child-count balance across iterations:** I1=7, I2=8. Difference of 1 issue; both within the 6-10 target band; the close balance is structurally appropriate (I1 = caller-migration tasks + deletion + acceptance gate; I2 = two benchmarks + four test files + supersession + docs). **PASS** — no severe imbalance.
- **100% rule at iteration boundary:** I1 covers P6 (caller migration — Flask + MCP + deletion + acceptance) end-to-end; I2 covers P7+P8 (benchmark acceptance + integration tests + supersession + operator docs + ADR finalization) end-to-end. The two iterations are disjoint by phase and converge through M3-I1-01's real `_tool_executor` (I1 output, I2 dependency for every test and benchmark). **No gap, no overlap.** **PASS.**
- **`sizing-rationale:` dispositions:**
  - I1 frontmatter rationale (lines 7-23): covers the 7-issue count (within 6-10 band), the two S outliers (M3-I1-02 = workflow_advance + model-override single-concern bundle; M3-I1-04 = three small route touches + docstring), the three-way caller-migration split (M3-I1-03/04/05 disjoint for reviewability + parallel execution), and the vertical-slice outcome framing. **Disposition: plausible.**
  - I2 frontmatter rationale (lines 7-30): covers the 8-issue count, the two S outliers (M3-I2-02 benchmark fixture-swap; M3-I2-06 integration-test marker), the P7 benchmark split (primary + fallback as independent gates), the P7 test-file split (4 disjoint files for parallel execution), the P8 doc split (supersession-patch application separate from operator-facing rewrites), and the vertical-slice outcome framing. **Disposition: plausible.**
  - No issue-level `sizing-rationale:` entries (none needed beyond the iteration-level blocks).
  - No `missing-but-required` rationales detected.

## Documentation References Coverage (v1.1+)

- **Aggregate reference count across iterations:** I1 contributes ~17 anchored references (12 spot-checked in R1 review pass + the audit-doc + LangGraph external + M2-iteration hand-off cross-refs); I2 contributes ~11 anchored references in the preamble (8 with line ranges + 3 whole-file) plus ~3 internal planning-tree cross-refs. **Milestone footprint: ~28 distinct preamble references**; raw SHA citation count: **I1 = 24 occurrences of `c639e740`; I2 = 32 occurrences** (verified by grep). **Footprint is healthy for the closing milestone.**
- **SOP version recorded in `tracker-config.md`:** `sop-version: 1.3` (verified). Matches the iteration files' `sop-version: 1.3` frontmatter. **Matches: yes.**
- **Subsystems touched without anchored doc reference:** none. Every touched subsystem (LangGraph `ToolNode` / `Command(resume=…)`, Flask `/mapi/ai/v1/*` blueprint, MCP server registration, `OpenSearchSaver`, benchmark harness `benchmark_models.py`, supersession-patches.md, ADR-007, audit §2.13.P/Q) has at least one anchored reference in the milestone's combined preambles or M3-I1-06's grep-audit specification.
- **Cross-iteration SHA inconsistencies:** **none — verified.** All anchored references in both I1 and I2 are at SHA `c639e740` (the head of `langchain-poc` at planning time, per the M3 decision-history entry: "Both iteration files drafted at SHA `c639e740`"). The R2 review for I1 verified 12 high-impact spot-checks at this SHA without drift; the R1 review for I2 verified 5 high-impact spot-checks (P7 + P8 anchor pairs, OQ-R2, `AI_BRANCH_OVERVIEW.md:L296`, the 14-patch catalogue) at this SHA. The external LangGraph `ToolNode` reference in I1 is dated `retrieved 2026-06-09` consistently.
- **Cross-iteration content consistency:** I1 and I2 reference the same proposal Goals + Success criteria sections, the same `supersession-patches.md` catalogue (with Patch 7 marked superseded by Patch 11 noted in both files), and the same M2 hand-off lines in `iteration-2-safety-and-workflow.md`. No content divergence.
- **Known carryover (informational only, non-blocking):** Patch 2 section-header label drift in `supersession-patches.md` (I2 R1 Finding F2). This is a `supersession-patches.md` text inaccuracy that I2 inherits via Patch 2's "Land via" reference; M3-I2-07's own "locate by content-match" guidance resolves it inline at execution time.
- **Verdict:** **pass.** Documentation footprint is solid and SHA-consistent; no load-bearing standard uncited.

## Recommendations

The milestone clears to `ready`. The following are non-blocking observations to carry into M3 execution:

1. **(Carryover from I2 R1 F1, non-blocking)** When M3-I2-01 starts, lock the benchmark-caller-surface decision in writing — recommended path: drive `compile_graph()` directly (not via `/ask` HTTP envelope) to isolate routing-accuracy from caller-surface noise. The iteration text already accommodates either path; just commit at issue-start before measurement.

2. **(Carryover from I2 R1 F2, non-blocking)** When M3-I2-07 applies Patch 2, also fix the section-header label in `supersession-patches.md` (the patch claims `§"Design principles"`; the actual L296 is in `## What's NOT Here`). M3-I2-07's own "locate by content-match" guidance covers this; flag in the commit message body.

3. **(Execution-time monitoring, I2 R1 F3)** M3-I2-05 process-restart simulation is novel territory; if a saver defect surfaces, estimate could overflow significantly (4-8h → 12-20h). Per the iteration's own open-follow-up wording, any defect surfaces as a Patch-15 supersession candidate and applies in M3-I2-08's same scope.

4. **(Execution-time monitoring, I2 R1 F4)** M3-I2-07 "single-commit landing" of 14 patches across 7 files + directory deletion is the largest single change in M3-I2. Stage incrementally in the working tree; land as one commit per the iteration's framing. If commit becomes unwieldy, split into stabilization patches (1-6) + execution-discovered patches (8-14) + SOP delete — but the iteration's preferred path is single-commit.

5. **(Execution-time monitoring, I2 R1 F5)** M3-I2-08's ADR-007 "Post-implementation realities" enumerates 9 distinct deviations to document. Each needs prose + citation. If overflow surfaces, document via a sizing-rationale-amendment in the issue's outcome bullet — not a planning-time revision trigger.

6. **(Carryover from I1 R2 R1.3, forward-looking)** The MCP graph singleton and the Flask graph singleton share the same `_build_client()` helper but graph compile-time options could diverge post-Phase-3. Flag any future asymmetric config edits in M3-I1-05's outcome bullet.

7. **(Calibration record-keeping, post-execution)** Track actual vs estimated effort at each iteration close (I1, then I2). The midpoint (~75h ≈ ~9.5d) exceeds the proposal's `~3.5d` headline by a factor of ~2.7x. If actuals stay within the iteration ranges (I1 ~27-46h; I2 ~26-56h), the M2 calibration signal carries forward as the new initiative norm. If actuals exceed even the upper bounds, surface as a post-mortem item for future LangGraph-shaped initiatives.

8. **(Contingent-OQ promotion procedure, contingent)** If M3-I2-01's benchmark fails the ≥-baseline gate, promote OQ-R2 to OQ-007 with the failure-mode data as the investigation log content. Regenerate `open-questions/index.md` per the SOP's index-regeneration cadence. The M3-I2-01 PAUSE-and-promote rule is the gate-fail response path; no additional documentation needed at planning time.

---

**Final verdict: `ready`.** All 13 assessment dimensions clear. The OQ blocking gate clears without overrides (OQ-R2's contingent-OQ posture is judged appropriate per the SOP's promotion semantics and the M3-I2 R1 reviewer's explicit endorsement). Both iteration reviews are at terminal verdicts (I1 R2 `pass`; I2 R1 `pass-with-concerns` with reviewer's explicit "No revision required"). M2→M3 inbound handoffs are well-defined and consumed at concrete file paths; M3→production outbound handoffs are well-defined and locatable. Sizing is healthy at every level; 100% rule holds; cross-iteration SHA consistency at `c639e740` verified. The milestone is execution-ready; advance through `reviews-complete` to **`ready`** (terminal state). Execution can begin in a new session.
