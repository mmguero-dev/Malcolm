---
title: "Review: Iteration 2 — Safety and Workflow"
type: note
permalink: prop-langgraph-0513/planning/m2-tools-safety-workflow/review-iteration-2-safety-and-workflow
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 2 — Safety and Workflow

**Milestone:** M2 — tools-safety-workflow
**Reviewed:** 2026-05-26
**Round:** 2
**Verdict:** pass

## Summary

Round 2 of this iteration plan is clean: all six Round-1 revisions landed verbatim,
OQ bidirectional linkage is intact for all three referenced OQs, the ADR-007 content-binding
is honored, sizing is justified, and the documentation preamble is fully anchored at SHA
`5284be80` (with one explicit, acknowledged forward-looking deferral on the ADR-007 path).
The iteration is ready for Phase 6 milestone review.

## Goal Coverage

Goal clauses (1) three-branch `safety_gate`, (2) destructive-tool detection +
`pending_confirmation`, (3) Flask `/confirm` resume route, (4) R-override fallback chain,
(5) workflow runtime executor, (6) `_export_investigation` as projection, (7) 5-workflow
E2E — all mapped to dedicated issues, plus M2-I2-07 covering the cross-cutting P4 test
gate. Mapping unchanged from R1:

| Goal clause | Issue |
|---|---|
| (1) Three `safety_gate` branches | M2-I2-01 |
| (2) Destructive detection + `pending_confirmation` | M2-I2-02 |
| (3) Flask `/confirm` resume route | M2-I2-03 |
| (4) R-override fallback chain | M2-I2-04 |
| (5) Workflow runtime executor | M2-I2-05 |
| (6) Investigation export projection | M2-I2-06 |
| (7) 5-workflows E2E acceptance | M2-I2-08 |
| (cross-cutting) P4 test coverage | M2-I2-07 |

No coverage gaps. The interrupt-behavior boundary ("interrupt_before wired in M1, not
modified here") remains correctly scoped to M2-I2-02.

## Issue Quality

R1 flagged three minor quality nits; the R2 revision addresses all three:

- **M2-I2-02** — the residual `"if OQ-004 resolves to..."` conditional clause has been
  pruned. The description now states the resolved facts directly: `arkime:hunt_create`
  exists at `agent/tools.py:L129-L140` (registration) and `:L350-L364` (request builder),
  and the manifest amendment (a) adds `destructive: true` to the existing `arkime:export`
  entry AND (b) adds a new entry for `arkime:hunt_create`. The cost-estimate `null` +
  `estimate_unavailable: true` resolution for `arkime:hunt_create` is preserved both in
  description and Notes.
- **M2-I2-04** — now cross-references M1-I1-03's model-card schema file explicitly:
  *"the same schema file M1-I1-03 amends to add the `langchain_provider:` field; place
  the new `fallback_chain:` extension alongside that one to keep schema changes
  co-located."* A chain-length cap (4-5 models) is added with explicit retry-storm
  rationale.
- **M2-I2-03** — adds a one-line race-condition acknowledgment in Notes: two
  concurrent operators submitting conflicting `/confirm` decisions → the second handler
  sees `state.pending_confirmation = None` and returns 409. Documented for second-operator
  UI surfacing.

R1's third nit (M2-I2-03 "or wherever the existing `/mapi/ai/v1/*` routes are defined —
confirm before placing" hedge) is **not addressed** but was explicitly classified as
non-blocking in R1 and remains acceptable as a planning-time hedge.

Overall issue descriptions remain detailed and implementation-ready.

## Dependency Analysis

Dependency graph unchanged from R1; no circular dependencies, no missing back-edges:

```
M2-I2-01 (safety_gate branches) ──┐
                                   ├──> M2-I2-07 (P4 tests)
M2-I2-02 (destructive detect) ────┤
   └──> M2-I2-03 (Flask /confirm) ─┤
M2-I2-04 (R-override) ─────────────┘

M2-I2-05 (workflow_executor) ────┐
M2-I2-06 (investigation proj.) ──┴──> M2-I2-08 (5-workflow E2E)
                                       (also depends on M2-I2-07)
```

The gating-semantics dep from M2-I2-08 → M2-I2-07 (P4 must be green before declaring P5
acceptance) remains noted and acceptable.

## Effort Assessment

| Issue | Estimate | R2 Assessment |
|---|---|---|
| M2-I2-01 | M (4-8h) | Plausible |
| M2-I2-02 | S (1-4h) | Plausible (per rationale; below 8h floor) |
| M2-I2-03 | M (4-8h) | Plausible — race-condition note is one-line documentation only, no scope increase |
| M2-I2-04 | M (4-8h) | Plausible — chain-length cap is a one-line constant + one assert, no scope creep |
| M2-I2-05 | M (4-8h) | Plausible |
| M2-I2-06 | S (1-4h) | Plausible (per rationale) |
| M2-I2-07 | M (4-8h) | Plausible — added "at-most-once" assertion is one extra assert |
| M2-I2-08 | M (4-8h) | Plausible — `freezegun` / `mock.patch('datetime.datetime')` is standard fixture |

Iteration-total ~30-50h, ~4-6 calendar days — frontmatter range still aligns with the
midpoint sum (~41h). No estimate revision needed.

## Ordering

Unchanged from R1. Three tracks (Safety+HITL / Routing / Workflow) converge through
M2-I2-07 then M2-I2-08; the parallelization candidate (M2-I2-02 ‖ M2-I2-04 after
M2-I2-01) is still valid for multi-developer execution.

## Risks

R1's five named risks are now addressed in the iteration text (1, 2, 3, 4) or remain
documented dependencies (5):

1. **OQ-005 / `InvestigationDelta` shape dependency** — still acknowledged in M2-I2-05's
   Notes. Mitigation (M2-I2-08 E2E tests as safety net) unchanged.
2. **Retry-storm in defensive routing** — now hard-asserted in M2-I2-07.c:
   *"assert the chain walks **at most once** through each fallback model (no
   double-retry against the same model — guards against retry-storms if a card
   mis-declares its fallback)."* M2-I2-04 also adds the 4-5 model chain-length cap.
3. **Flask `/confirm` race conditions** — now documented in M2-I2-03 Notes with the
   explicit 409 fallback behavior and a directive that the route docstring should surface
   "already resolved" rather than failing opaquely.
4. **`MALCOLM_INVESTIGATIONS_DIR` byte-equivalence timestamp handling** — now spelled out
   in M2-I2-08.d with the specific legacy call sites (`loop.py:164` for body
   `isoformat()`, `loop.py:156` for filename `strftime`) and the two acceptable test
   strategies (`freezegun` / `mock.patch('datetime.datetime')` or modulo-timestamp
   comparison).
5. **`safety_two_step` model-call counting in tests** — R1's observation about counting
   call invocations rather than just presence remains an implementer-time concern; not
   a planning blocker. The two-distinct-mocks contract in M2-I2-07.a is sufficient at
   the planning layer.

No new risks introduced by the revisions.

## Missing Issues

None. The 8 issues continue to cover the iteration goal completely.

## OQ Bidirectional Linkage Check

| OQ | `blocks-issues` (OQ file) | `Open Questions` (issue file) | Match |
|---|---|---|---|
| OQ-004-arkime-hunt-create-tool-shape | `[M2-I2-02]` (line 10) | M2-I2-02 line 81: `[[OQ-004-arkime-hunt-create-tool-shape]]` | PASS |
| OQ-005-prev-field-substitution-source | `[M2-I2-05]` (line 10) | M2-I2-05 line 111: `[[OQ-005-prev-field-substitution-source]]` | PASS |
| OQ-006-investigation-ir-markdown-retention | `[M2-I2-06]` (line 10) | M2-I2-06 line 121: `[[OQ-006-investigation-ir-markdown-retention]]` | PASS |

**Important re-verification for R2:** the M2-I2-02 description was significantly
rewritten in this round (residual conditional pruned, resolved facts inserted, line
references to `agent/tools.py:L129-L140` added). The `[[OQ-004-arkime-hunt-create-tool-shape]]`
link **survived the rewrite** and remains in the Open Questions field at line 81. The
required bidirectional symmetry is intact.

All three OQs are in `open-questions/resolved/`; their resolution dates (OQ-004 and
OQ-005 on 2026-05-26; OQ-006 on 2026-05-21) match the index. No mismatches.

## Label Compliance

All labels used by issues are present in `labels.md`:

| Label | Used by | In labels.md? |
|---|---|---|
| `langgraph` | M2-I2-01, -04, -05, -06, -07, -08 | yes |
| `model-routing` | M2-I2-01, -04, -07 | yes |
| `hitl` | M2-I2-02, -03, -07 | yes |
| `mcp` | M2-I2-02 | yes |
| `configuration` | M2-I2-02, -04, -05, -06 | yes |
| `flask-api` | M2-I2-03 | yes |
| `audit` | M2-I2-03, -08 | yes |
| `testing` | M2-I2-07, -08 | yes |

No unknown labels. PASS.

## Issue ID Integrity

All eight IDs follow `M<X>-I<N>-<seq>`: M2-I2-01 through M2-I2-08. Sequence contiguous;
no collisions. PASS.

## Sizing Assessment

- **Issue count:** 8 — within 6-10 target. PASS.
- **Granularity outliers:** M2-I2-02 (S, 1-4h) and M2-I2-06 (S, 1-4h) sit below the 8h
  8/80 floor. Both are covered by the iteration-level `sizing-rationale:` in frontmatter:
  *"Two S-rated issues (M2-I2-02 manifest amendment, M2-I2-06 investigation projection)
  sit below the strict 8h floor — both are focused single-concern changes consistent with
  the initiative-wide S-issue pattern."* Plausible. PASS with rationale.
- **Vertical slicing:** PASS. Iteration name describes the outcome set; rationale
  explicitly cites "Vertical slice: outcome is the complete agent behavior".
- **Noun test:** all eight issue names name outcomes (the M2-I2-06 "reimplemented as a
  projection" qualifier still reads as outcome). PASS.
- **`sizing-rationale:` entries:** iteration-level rationale present in frontmatter
  (lines 7-19); covers both S outliers, the I2-07/I2-08 test split, and the vertical
  slice claim. Plausible.

## Documentation References (v1.1+)

- **Iteration-level preamble:** present (lines 35-50) — 14 entries.
- **Reference inventory:** ~22 distinct anchored references plus 7 "Proposal anchors"
  back-references (lines 52-60). The Round-1 unanchored count drops from 2 to 1.
- **R1 unanchored references — disposition:**
  1. **Preamble line 44 manifest path** — R1 flagged
     `github.inl.gov:SMART/malcolm@5284be80:config/tools/manifest.yml`. R2 file line 44
     now reads `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/config/tools/manifest.yml`.
     **FIXED.**
  2. **Preamble line 43 ADR-007 path** — `docs/adr/007-langgraph-orchestrator.md`
     (in-fork; same SHA after M1 lands) — bare path with forward-looking placeholder.
     **Explicitly deferred** per the round-2 task brief until M1-I1-02 lands ADR-007
     at a concrete SHA. Recorded as a known forward-looking risk; NOT a Round 2 blocker.
- **High-impact anchored-reference spot-checks** (re-verified):

  | Reference | Result |
  |---|---|
  | Proposal P4.1 `...@5284be80:...L354-L366` | PASS (re-verified R1) |
  | Proposal P4.2 `...@5284be80:...L368-L375` | PASS (re-verified R1) |
  | Proposal P4.3 `...@5284be80:...L376-L387` | PASS (re-verified R1) |
  | Proposal P5.1 `...@5284be80:...L402-L407` | PASS (re-verified R1) |
  | Proposal P5.2 `...@5284be80:...L408-L412` | PASS (re-verified R1) |
  | `agent/tools.py:L129-L140` (new in R2 M2-I2-02) | PASS — file confirmed by OQ-004 resolution |
  | Manifest `api/project/ai/config/tools/manifest.yml` (corrected preamble) | PASS — full path matches issue-body refs at L76 and L147 |

- **Missing standard references:** none. All touched subsystems (LangGraph, Flask routing,
  MCP, YAML loaders, audit) have documented anchors.

Net: documentation references move from "one unanchored MUST-use reference (manifest
path) + one acknowledged-deferred placeholder" → "zero unanchored MUST-use references +
one acknowledged-deferred placeholder". The remaining ADR-007 placeholder is the only
soft warn, and it's explicitly out-of-scope per the round-2 task brief.

## Recommendations

R1's 1-6 are addressed in R2. R1's #7 (ADR-007 re-anchoring once M1-I1-02 lands) is
explicitly deferred and remains a forward-looking watch item:

1. **[forward-looking, post-M1]** Once M1-I1-02 lands ADR-007 at a concrete SHA, the
   iteration preamble line 43 reference should be re-anchored from
   `docs/adr/007-langgraph-orchestrator.md` (bare path with "same SHA after M1 lands"
   placeholder) to a SHA-anchored form. Tracking as a milestone-review watch item, not a
   Phase-5 blocker.

2. **[optional, defer to implementation]** M2-I2-03's "or wherever the existing
   `/mapi/ai/v1/*` routes are defined — confirm before placing" hedge can be resolved
   with a 30-second grep at implementation time. Not a planning blocker.

No other revisions required. The iteration is ready for milestone review (Phase 6).

---

**Round 2 verdict:** PASS. All Round 1 soft-warn items and minor recommendations are
addressed; the one explicit deferral (ADR-007 SHA re-anchoring) is acknowledged and
out-of-scope for this round per the task brief. OQ bidirectional linkage is verified
intact after the M2-I2-02 description rewrite. The iteration is **ready for Phase 6
milestone review.**
