---
title: "Review: Iteration 1 — Caller Migration (Round 1, archived)"
type: note
permalink: prop-langgraph-0513/planning/m3-cutover-and-acceptance/review-iteration-1-caller-migration-r1
tags: [planning-review, iteration-review, milestone-3, archived]
---

**Superseded by:** [review-iteration-1-caller-migration.md](review-iteration-1-caller-migration.md) (R2, 2026-06-10) — iteration-1 was revised at 2026-06-10 to absorb all 6 R1 recommendations (M3-I1-01 audit-write verification note; M3-I1-03 `mode`-axis disambiguation + `_route_contracts.py` first-class deliverable; M3-I1-05 graph-singleton-persistence + config-drift watch notes; M3-I1-06 grep-path scope clarification + `_route_contracts.py` pre-deletion gate; iteration completion criteria gained AI_BRANCH_OVERVIEW deferral and `_route_contracts.py` production lines). R2 verifies the revisions and re-confirms the verdict.

---

# Review: Iteration 1 — Caller Migration

**Milestone:** M3 — cutover-and-acceptance
**Reviewed:** 2026-06-10
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

A strong, well-scoped iteration plan that maps cleanly to proposal P6.1–P6.3 and explicitly closes every M2 hand-off documented in `iteration-2-safety-and-workflow.md` (M2-I2-03 follow-up, M2-I2-05 model-override TODO, M2-I2-06 `.stub` rename, M2-I2-08 `tool="unknown"` no-op contract). The 7-issue decomposition is in the target band, dependency wiring is acyclic and accurate, and the documentation-references preamble is unusually substantive. One borderline 8/80 outlier (M3-I1-02) is acknowledged inline with explicit rationale; one small but visible ambiguity around M3-I1-05's "graph singleton" plus a couple of light gaps (no explicit doc-supersession touchpoint, P8 work explicitly deferred to M3-I2) are the only soft concerns.

## Goal Coverage

Each clause of the iteration goal is mapped:

- "Real `_tool_executor` body" → **M3-I1-01** (explicit; includes `tool="unknown"` graceful-no-op contract per M2-I2-08).
- "Real `_workflow_advance` + per-step model-override consumption" → **M3-I1-02** (bundles both small closes).
- "Flask routes rewritten" → **M3-I1-03** (`/ask` + `/workflow`) and **M3-I1-04** (`/execute` + `/status` + `/commands` no-op + module-docstring fix). Coverage of the 5 routes plus the audit §2.13.P and §2.13.Q cleanups is complete.
- "MCP `ask` + `workflow` rewritten" → **M3-I1-05**.
- "Delete `agent/loop.py` + legacy `agent/models.py` + `llm/safety.py` + `ToolRegistry` shim" → **M3-I1-06** (with `grep -rn` import-cleanliness audit as the gate).
- "Contract preservation via `tests/test_routes.py`" → **M3-I1-07** (acceptance gate covering all 6 routes plus the `test_confirm_409_on_double_resolve` tightening).

No gaps. The "no module imports the deleted modules anywhere in the codebase" success criterion (proposal §Success #1) is operationalized as the M3-I1-06 grep audit.

## Issue Quality

Issue bodies are unusually detailed — each cites the relevant proposal anchor by SHA + line range, names the exact file path, and identifies the M2 commit that produced the input contract being consumed. Specific call-outs:

- **M3-I1-01** explicitly addresses the `tool="unknown"` graceful no-op (matches M2-I2-08 hand-off at iteration-2-safety-and-workflow.md:L150) and clarifies the `pending_confirmation = None` clearing requirement closes the M2-I2-03 follow-up. The "consider prebuilt `ToolNode` vs hand-rolled" guidance is non-prescriptive but unambiguous about acceptance criteria — good.
- **M3-I1-02** is the only multi-concern bundle (audit-tag rename + body completion + model-override consumption). The two sub-parts (a) and (b) are independently testable and the bundling rationale (both surgical, both close M2 hand-offs) is sound.
- **M3-I1-03** load-bearing detail: the "capture legacy response shapes into `tests/_route_contracts.py` BEFORE deleting legacy code" instruction is critical — without that artifact M3-I1-07's acceptance gate has no baseline. Worth confirming the artifact production is wired into the M3-I1-03 definition-of-done.
- **M3-I1-05** has one minor ambiguity (see Recommendations): the "navigate mode without dispatching" semantics rely on `interrupt_before=["tool_executor"]` to pause the graph and reading `state.messages[-1].additional_kwargs["tool_selection"]` from the paused state. This is a clever pattern but reads as somewhat indirect — worth a one-liner clarifying what happens to the paused thread (does it persist? is `OpenSearchSaver` writing checkpoints for every MCP `ask` call?).
- **M3-I1-06** explicitly handles the legacy-`ToolSelection`-migration watch-item before deletion, which is exactly right.
- **M3-I1-07** is comprehensive; the six route-test groups (a)–(f) map 1:1 to M3-I1-03/04 outputs and the `test_confirm_409_on_double_resolve` tightening explicitly closes the M2-I2-03 open follow-up.

## Dependency Analysis

The dep graph is acyclic and reads as a natural Round 1 → 2 → 3 → 4 pipeline:

```
R1:  M3-I1-01 (real _tool_executor)
R2:  M3-I1-02 (workflow_advance + model-override)  ∥  M3-I1-03 (Flask /ask+/workflow)  ∥  M3-I1-04 (Flask /execute+/status+/commands)  ∥  M3-I1-05 (MCP ask+workflow)
R3:  M3-I1-06 (deletions — grep audit gate)
R4:  M3-I1-07 (acceptance gate)
```

Cross-checks:

- M3-I1-01 `Blocks:` [03, 04, 05, 07] — verified: 03/04/05 are blocked-by 01, 07 is blocked-by 06 (transitively 01). Good.
- M3-I1-02 `Blocks:` [07] only, `Blocked by:` empty — correctly identifies it as parallel to 03/04/05 within R2. Good.
- M3-I1-06 `Blocked by:` [03, 04, 05] — correct (the grep audit MUST run after all three caller migrations land). Good.
- M3-I1-07 `Blocked by:` [02, 06] — correct (02's workflow_advance + model-override surface in the test; 06's deletions must complete first). Good.

No circular paths; no missing edges.

## Effort Assessment

Total: ~27–46h. Issue-level distribution:

- M3-I1-01: M (4–8h) — plausible. The body change is small but the topology-test surface impact (renames in `test_graph_topology.py` across 4 `_SINGLE_STEP_*`/`_WORKFLOW_*` constants) plus the first real-tool-dispatch test path adds work. M-rated is right.
- M3-I1-02: S (1–4h) — below the 8/80 floor; iteration rationale explicitly flags this and justifies via "focused single-concern changes consistent with the initiative-wide S-issue pattern." Plausible per § 3.
- M3-I1-03: M (4–8h) — `/ask` rewrite alone replaces 127 LOC of legacy logic; M is the right ceiling.
- M3-I1-04: S (1–4h) — below the 8/80 floor; bundled across 3 small route changes + docstring fix. Rationale acknowledges this and the bundling is sound.
- M3-I1-05: M (4–8h) — MCP `ask` "select-without-dispatching" via graph pause is non-trivial; M is reasonable.
- M3-I1-06: M (4–8h) — mechanical deletions but the cross-repo grep audits + the "one caller was missed" buffer justifies M.
- M3-I1-07: M (4–8h) — six route-test groups; fixture-curation for baselines is the main effort. M is plausible but realistically on the high side of M.

Aggregate range of 27–46h with the cited 45% M2 calibration overrun gives an upper bound around the realistic max; the iteration's "~3.5–6 calendar days" framing is honest about the dependency-chain wall-clock cost.

## Ordering

Four-round structure (R1 solo → R2 four-way fan-out → R3 solo → R4 solo) is right. R2 has genuine parallelism — `/ask+/workflow` (03), `/execute+/status` (04), MCP `ask+workflow` (05), and the small workflow_advance/model-override close (02) are independent. The plan does not explicitly call out worktree parallelism but the M2 SOP convention (per-issue worktrees pinned to production Python) applies naturally.

One minor sequencing note: M3-I1-03's Notes correctly identify the "capture legacy response shapes into `tests/_route_contracts.py` BEFORE deleting legacy code" prerequisite — that step must complete during M3-I1-03 (or as its first action) because M3-I1-06's deletions otherwise erase the baseline. Worth surfacing in M3-I1-03's completion criteria (see Recommendations).

## Risks

- **R-contract-capture-timing.** If M3-I1-03's `_route_contracts.py` baseline-capture step is deferred or forgotten, M3-I1-07's acceptance gate has no pre-migration shapes to assert against — the gate becomes self-referential. Mitigation: explicit DoD line in M3-I1-03 + a check in M3-I1-06's grep audit that `tests/_route_contracts.py` exists before the `git rm` runs.
- **R-`/ask`-mode-semantic-drift.** Legacy `/ask` supports `mode` values `navigate`, `data`, `execute` (per routes.py L143/L182/L194). M3-I1-03's Notes mention "the existing `mode` body field semantics (`single` / `two_step` per the legacy code path)" — but the legacy `mode` field is NOT `single`/`two_step` (that's safety-mode terminology). The iteration may be conflating two distinct `mode` axes (request-`mode` for navigate/data/execute vs safety-`mode` for single/two_step). Suggest spot-checking before M3-I1-03 starts.
- **R-MCP-graph-singleton-isolation.** M3-I1-05 declares a parallel `_get_mcp_graph()` lazy-builder distinct from `_get_confirm_graph()` (Flask). This is correct (separate process, separate OpenSearchSaver binding) but introduces a second graph instance to maintain. Worth a one-line note that the two instances may diverge if checkpointer config (refresh, retry policy) is updated asymmetrically.
- **R-`ToolNode`-vs-hand-rolled-decision.** M3-I1-01 leaves the choice between `langgraph.prebuilt.ToolNode` and a hand-rolled `_tool_executor` open. This is reasonable for an initial implementation but could surface schema-composition friction late in the work. Risk is low because the fallback (hand-rolled body matching the wrapper's `inner.func(state=..., tool_call_id=..., **kwargs)` idiom) is well-precedented.
- **R-test-fixture-curation-debt.** M3-I1-07's "six route-test groups + the `/confirm` regression re-run" is genuinely M-sized but trends toward the upper end of M. If fixture curation surfaces gaps in the pre-migration capture, the work could spill into M3-I2.

## Missing Issues

No critical gaps. Two minor observations:

- **Doc/supersession-patch touchpoint is intentionally absent.** The iteration explicitly defers `AI_BRANCH_OVERVIEW.md` documentation of the new `AI_ENABLED` env var (M3-I1-04 Notes: "M3-I2-08 owns the doc update; this issue is code-only"). This is correct scoping — P8 work belongs to M3-I2 — but the iteration could note this explicitly in the Iteration completion criteria so the reviewer doesn't need to chase the boundary.
- **No issue covers `loop.py` import-cleanup in `tests/`.** M3-I1-06 says "the grep MUST return zero hits before the `git rm`'s the file" but the grep target list is `api/ docs/ scripts/`. Test files (`api/project/ai/tests/`) are covered by `api/` but worth a one-line clarification that test imports of `agent/loop.py` (if any survive) are part of the same audit.

## OQ Bidirectional Linkage Check

The iteration file's "Open Questions" field is empty (`—`) on all 7 issues. The open-questions/index.md shows zero active OQs and 6 resolved OQs (OQ-001 through OQ-006); no `blocks-issues` frontmatter cross-reference to M3-I1-* is needed because no M3-I1-* issue references an OQ.

Verified by inspection: no `OQ-NNN-` token appears anywhere in the iteration file's issue bodies. The M2 hand-off references (`M2-tools-safety-workflow/iteration-2-safety-and-workflow.md:L95`/L117/L128/L150) are internal planning-tree cross-references, not OQ links.

**Linkage check: PASS** (zero OQs referenced; nothing to cross-verify).

## Label Compliance

All labels used in M3-I1-01 through M3-I1-07 are present in `labels.md`:

- `langgraph` ✓ (initiative-specific)
- `audit` ✓
- `breaking-change` ✓
- `model-routing` ✓
- `flask-api` ✓
- `configuration` ✓
- `mcp` ✓
- `testing` ✓ (generic)

No unknown labels.

## Issue ID Integrity

All IDs unique and format-correct per `M<X>-I<N>-<seq>`:

- M3-I1-01, M3-I1-02, M3-I1-03, M3-I1-04, M3-I1-05, M3-I1-06, M3-I1-07 ✓ — sequential, no gaps, no collisions.

## Sizing Assessment

- **Issue count:** 7 (target 6–10) — within band. ✓
- **Granularity outliers:** Two issues rated S (1–4h) — M3-I1-02 and M3-I1-04. Both are below the strict 8h floor.
  - M3-I1-02: justified inline ("focused single-concern changes consistent with the initiative-wide S-issue pattern"). Plausible — both sub-parts are surgical edits closing M2 hand-offs.
  - M3-I1-04: bundles 3 small route touches + a docstring edit. Justified by composition.
  - Iteration-level `sizing-rationale:` explicitly acknowledges both and ties them to the initiative-wide S-issue precedent (M2 also carried S issues for similar surgical closes).
  - Disposition: **plausible** per § 3 escape hatch — no need for revision.
- **Vertical slicing:** PASS. Iteration name "Caller Migration" is an outcome (the complete caller surface — Flask + MCP — driven by the new graph with the hand-rolled loop deleted). Not a horizontal architectural layer.
- **Noun test:** PASS — all 7 issue names describe outcomes:
  - M3-I1-01 "Real `_tool_executor` body" (outcome) ✓
  - M3-I1-02 "Real `_workflow_advance` body + per-step model override consumption" (outcome — compound but both outcome-shaped) ✓
  - M3-I1-03 "Rewrite Flask `/ask` + `/workflow` routes" — verb-led ("Rewrite") but the outcome is unmistakable; mirrors M2-I2-03's "Flask `POST /mapi/ai/v1/confirm` endpoint" pattern. Acceptable.
  - M3-I1-04 "Rewrite Flask `/execute` + `/status` + `/commands` + module docstring cleanup" — same verb-led pattern; acceptable.
  - M3-I1-05 "Rewrite MCP `ask` + `workflow` tools" — same; acceptable.
  - M3-I1-06 "Delete `agent/loop.py`, `agent/models.py`, `llm/safety.py`, and `ToolRegistry` shim" — verb-led ("Delete") but the outcome (no module imports the deleted modules) is the work-package. Acceptable per proposal §Success #1.
  - M3-I1-07 "`tests/test_routes.py` — golden-path contract verification (acceptance gate)" — outcome-shaped ✓
- **`sizing-rationale:` entries present:** iteration-level rationale covers 7-issue count + the two S-rated outliers + vertical-slicing justification. **Plausible.**

## Documentation References (v1.1+)

- **Iteration-level preamble present:** YES — substantive, with 17 distinct references spanning proposal anchors, current-code citations, M2 hand-off cross-refs, audit §2.13.P/§2.13.Q references, and an external LangGraph `ToolNode` reference with retrieval date. Above average for this initiative.
- **Reference inventory:** ~17 total references. 14 anchored (`github.inl.gov:SMART/malcolm@c639e740:<path>` form); 4 are M2-iteration cross-refs (line-anchor format, internal planning-tree refs — exempt per review brief); 1 external (LangGraph docs, dated `retrieved 2026-06-09`). No unanchored "MUST use" / "established convention" references.
- **High-impact spot-check results** (verified at SHA `c639e740`):
  1. `routes.py:L101-L124` (status route) — VERIFIED. `@ai_bp.route("/status", methods=["GET"])` at L101 through `return jsonify({"enabled": False, "error": str(e)})` at L115; trailing whitespace and `_UNKNOWN_MESSAGES` declaration through L122. Iteration's claim of L101-L124 is correct (the L124 endpoint includes the trailing blank line and `_UNKNOWN_MESSAGES` declaration).
  2. `routes.py:L125-L251` (`/ask` route) — VERIFIED. `@ai_bp.route("/ask", methods=["POST"])` at L125; `def ask_route()` at L126; the final `})` at L249-L251 closes the legacy handler. Correct.
  3. `routes.py:L252-L260` (`/commands`), `L261-L287` (`/workflow`), `L288-L359` (`/execute`) — VERIFIED. All three line ranges match the SHA-pinned file exactly.
  4. `routes.py:L426-L573` (`/confirm`) — VERIFIED. `@ai_bp.route("/confirm", methods=["POST"])` at L426; route body extends through `_serialise_state` definition at L574. Iteration's L426-L573 claim is correct (the L574 boundary is where the helper starts — appropriate cutoff).
  5. `agent/loop.py` LOC = 419 — VERIFIED (`wc -l` returns 419 at SHA c639e740).
  6. `llm/safety.py` LOC = 131 — VERIFIED.
  7. `agent/models.py` LOC = 167 — VERIFIED (iteration says "167 LOC" in M3-I1-06 description; matches).
  8. `mcp/malcolm_server.py:L94` (`ask` tool) — VERIFIED. `async def ask(...)` at L94.
  9. `mcp/malcolm_server.py:L404` (`workflow` tool) — VERIFIED. `async def workflow(...)` at L404.
  10. `agent/safety.py` `TODO(M2-I2-05)` marker — VERIFIED at L666. Marker text matches "per-step model override" context.
  11. M2-I2-03 hand-off (iteration-2-safety-and-workflow.md:L95) — VERIFIED. The "Open follow-up (non-blocking)" text about `test_confirm_409_on_double_resolve` tightening from `200|409` to `== 409` is at L95 in the execution outcome block.
  12. M2-I2-08 hand-off (iteration-2-safety-and-workflow.md:L150) — VERIFIED. The "tool='unknown' with params['reason']" graceful-no-op contract appears in the M2-I2-08 hand-off block.

  All 12 spot-checks pass. Confidence in the documentation-references audit is high.

- **Missing standard references:** none. The iteration touches Flask routing, MCP tooling, LangGraph node-binding, and audit-trail wiring — all of which have prior-iteration references included.

## Recommendations

1. **(M3-I1-03)** Add an explicit completion-criteria line: "`tests/_route_contracts.py` (or inline `test_routes.py` fixture dicts) carries pre-migration response shapes for `/ask`, `/workflow`, `/execute`, `/status`, `/commands` captured against SHA `c639e740` BEFORE any legacy code is removed." This makes the baseline-capture step a first-class deliverable, not a side-effect in Notes.

2. **(M3-I1-03)** Spot-check the `mode` field semantics before starting: confirm whether legacy `/ask`'s `mode=navigate|data|execute` request field is the same axis as the safety-mode `single|two_step` referenced in the iteration's "(currently L125-L251) ... safety mode" text. If they are distinct axes, clarify in the issue description.

3. **(M3-I1-05)** Add a one-line clarifier on the MCP `ask`-via-paused-graph pattern: does each MCP `ask` invocation produce a persistent `OpenSearchSaver` checkpoint? If yes, is there a cleanup path? (The intended behavior is probably "yes, and it's fine — the thread sits until garbage-collected per the saver's retention policy" — but worth stating.)

4. **(M3-I1-06)** Extend the grep audit's path list from `api/ docs/ scripts/` to explicitly include `api/project/ai/tests/` (covered by `api/` but worth making the intent visible) and document in the issue whether docs-internal references to `loop.py` / `safety.py` / `ToolRegistry` (e.g. in `onboarding-05-08-2026.md` audit snapshots) are considered acceptable (likely yes — they're historical) or require markup.

5. **(Iteration completion criteria)** Add a line stating that `AI_BRANCH_OVERVIEW.md` updates (env-var documentation, route documentation) are explicitly deferred to M3-I2-08 (per P8.3 and M3-I1-04 Notes), so the M3-I1 close-out doesn't get held up by documentation chasing.

6. **(Optional — M3-I1-01)** If `langgraph.prebuilt.ToolNode` is chosen over a hand-rolled body, the audit-write path (`audit_wrap` in `middleware/audit.py`) needs verification — prebuilt `ToolNode` may invoke tools through a path that bypasses the wrapper composition. Worth a one-line "verify audit-trail emission with whichever path is chosen" check at implementation start.

None of these are blocking. Verdict remains **pass-with-concerns**.
