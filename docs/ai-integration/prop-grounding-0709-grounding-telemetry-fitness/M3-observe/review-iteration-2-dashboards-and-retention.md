---
title: "Review: Iteration 2 — Dashboards and Retention"
type: note
permalink: prop-grounding-0709/planning/m3-observe/review-iteration-2-dashboards-and-retention
tags: [planning-review, iteration-review, milestone-3]
---

# Review: Iteration 2 — Dashboards and Retention

**Milestone:** M3 — observe
**Reviewed:** 2026-07-10
**Round:** 2
**Verdict:** pass-with-concerns

## Summary

Round-2 re-review after the Phase-5 revision. The **single blocking root cause from round 1 is fully resolved.** `query_hash` (keyword) now has an explicit home in M3-I1-01's non-`dynamic` telemetry mapping, with in-line reasoning tying it to its P5.3 producer (M3-I2-01) and consumer (M3-I2-04); and M3-I2-01's `Blocked by` now lists `M3-I1-01`, reciprocating the `M3-I1-01 Blocks … M3-I2-01` edge declared in Iteration 1. All five cross-iteration edges are now symmetric, OQ-006 linkage is bidirectional, IDs/labels/anchors are clean. Verdict lands at `pass-with-concerns` (not clean `pass`) solely because of the initiative-wide sub-8h sizing convention, which carries a plausible `sizing-rationale:` and therefore caps at this level per sizing-heuristics §3 — not a blocker.

## Goal Coverage

The iteration goal decomposes into five deliverables, each with an owning issue — now **all fully covered**:

| Goal clause | Issue | Covered |
|---|---|---|
| Operator pack (tool volume, HITL override rate, `outcome:error` stalls, latency by model, timeline) | M3-I2-03 | yes |
| Agent-introspection pack keyed on `query_hash`+`tier_hit`, surfaced as retrieval tool | M3-I2-04 | **yes (gap closed)** |
| ISM retention policy (rollover→delete, tunable window) on the rollover alias | M3-I2-02 | yes |
| Raw query never persisted: `_redact_params` at write time + sha256 `query_hash` | M3-I2-01 | **yes (gap closed)** |
| End-to-end verification | M3-I2-05 | yes |

**Round-1 blocking gap (query_hash had no schema home) — RESOLVED.** M3-I1-01's field list now explicitly ends with `… + route_confidence (float), and query_hash (keyword)`, followed by: *"`query_hash` is produced at the drain boundary (`M3-I2-01`) and keyed on by the introspection dashboard (`M3-I2-04`), so it must have a home in this strict (non-`dynamic`) mapping even though the proposal only introduces it in P5.3."* This gives the non-`dynamic` index a mapped, aggregatable `query_hash`, so M3-I2-04's headline capability ("seen this query before?") can now be realized as decomposed. The producer↔consumer↔schema triangle (M3-I2-01 hashes → M3-I1-01 maps → M3-I2-04 keys) is internally consistent. Everything else remains fully covered and traces cleanly to proposal P5.3 and success criteria 4 & 5 (`@89b4dc56:…:L485-L488`).

## Issue Quality

Descriptions are implementation-ready — concrete file targets, reuse anchors, and explicit "reuse, don't duplicate" guidance. The round-1 quality note (M3-I2-01 hiding the schema dependency) is now addressed at the source: M3-I1-01 owns the `query_hash` mapping step explicitly, so M3-I2-01 correctly reads as the write-time producer (`_redact_params` reuse + sha256) against a field the schema already declares. M3-I2-03's "soft dependency on M3-I1-03 (populated index) only to eyeball-verify rendering" remains a good, honest distinction correctly *not* encoded as a hard `Blocked by`. M3-I2-05 cleanly maps to success criteria 4 & 5 and exercises the real `_import` path.

## Dependency Analysis

Within-iteration Blocks/Blocked-by symmetry is **perfect**:

- M3-I2-01 → {M3-I2-04, M3-I2-05}; both list M3-I2-01. ✓
- M3-I2-02 → M3-I2-05; listed. ✓
- M3-I2-03 → M3-I2-05; listed. ✓
- M3-I2-04 → M3-I2-05; listed. ✓
- M3-I2-05 `Blocked by` {01,02,03,04} — all four block it. ✓

No cycles. Cross-iteration edges to M3-I1 (checked against `iteration-1-telemetry-index-and-producer.md`) — **all five now symmetric**:

| Iter-1 forward edge (M3-I1 `Blocks`) | Iter-2 reciprocal (`Blocked by`) | Symmetric |
|---|---|---|
| M3-I1-01 → M3-I2-01 | M3-I2-01 ← **M3-I1-01**, M3-I1-03 | **yes (fixed)** |
| M3-I1-01 → M3-I2-03 | M3-I2-03 ← M3-I1-01 | yes |
| M3-I1-01 → M3-I2-04 | M3-I2-04 ← M3-I2-01, M3-I1-01 | yes |
| M3-I1-02 → M3-I2-02 | M3-I2-02 ← M3-I1-02 | yes |
| M3-I1-03 → M3-I2-01 | M3-I2-01 ← M3-I1-03 | yes |

**Round-1 blocking asymmetry — RESOLVED.** M3-I2-01's `Blocked by` is now `M3-I1-01, M3-I1-03`, reciprocating Iteration 1's `M3-I1-01 Blocks … (cross-iteration) M3-I2-01`. This is the correct dependency: M3-I2-01's producer writes a `query_hash` that must exist in the M3-I1-01 mapping first. No stray or dangling edges remain in either direction.

## Effort Assessment

Estimates are internally consistent and plausible for solo-dev + Claude against a shipped substrate. `3×S + 2×M` matches per-issue tags (01/02/05 = S, 03/04 = M). Header states ≈18h; summing declared ranges is ~18–22h (midpoint ~20h), so "≈18h" is at the low edge but within tolerance — non-blocking (see Recommendations). No issue exceeds the ⅓-iteration-capacity cap. Adding the `M3-I1-01` predecessor to M3-I2-01 does not lengthen the critical path (M3-I1-01 already precedes M3-I2-04 and M3-I2-03). All five sit below the 8/80 lower bound; covered by `sizing-rationale:` (see Sizing Assessment) and not a `needs-revision` driver.

## Ordering

Dependency-implied order is sound and admits good parallelism once Iteration 1 lands:

- Wave A (parallel): M3-I2-01 (after M3-I1-01 + M3-I1-03), M3-I2-02 (after M3-I1-02), M3-I2-03 (after M3-I1-01).
- Wave B: M3-I2-04 (after M3-I2-01 + M3-I1-01).
- Wave C: M3-I2-05 (after all four).

The critical path (M3-I2-01 → M3-I2-04 → M3-I2-05) remains the correct one to watch. The added M3-I1-01→M3-I2-01 edge is subsumed by Iteration 1's completion gate, so ordering is unchanged.

## Risks

- **query_hash schema drift (primary, now mitigated by design).** With `query_hash` mapped in M3-I1-01 and the M3-I1-01→M3-I2-01 gate explicit, the round-1 silent-empty-aggregation failure mode is designed out. Residual: M3-I2-05 verifies `query_hash` on a drained *sample* but does not yet assert it is a *mapped, aggregatable* field (and M3-I1-05's contract check names `tier_*`/`route_confidence` but not `query_hash`). Non-blocking, but see Recommendation 1.
- **ISM on OpenSearch flavor.** M3-I2-02 assumes ISM (OpenSearch) semantics; OQ-006's same-cluster leaning (Malcolm's OpenSearch) keeps this low-risk, but an ELK target would change the policy grammar.
- **OQ-006 still open.** M3-I2-01/02/04 encode the same-cluster + env-tunable *leanings* as the default variant; an isolated-cluster resolution changes how M3-I2-04's tool reaches the index and where the ISM policy lands. Correctly surfaced in each issue's Notes.
- **Retention validation timing.** M3-I2-05 simulates rollover→delete "on a short window"; ISM state transitions are poll-interval-driven — budget for a forced-transition/short poll interval in the hermetic test.

## Missing Issues

No missing issue. The round-1 gap was a missing *step/edge* inside the M3-I1-01↔M3-I2-01 pair, now supplied on both sides. Issue count (5) is complete for the goal. Optional hardening only: an explicit "`query_hash` is mapped/aggregatable" assertion in M3-I2-05 (or M3-I1-05's contract check) so the closed gap cannot silently regress.

## OQ Bidirectional Linkage Check

Referenced OQ: **OQ-006** (`blocks-issues: [M3-I1-02, M3-I2-01, M3-I2-02, M3-I2-04]`), confirmed against `OQ-006-telemetry-cluster-coupling-and-retention.md`.

| Issue (this iteration) | References OQ | OQ-006 lists it | Reciprocal |
|---|---|---|---|
| M3-I2-01 | OQ-006 | yes | ✓ |
| M3-I2-02 | OQ-006 | yes | ✓ |
| M3-I2-03 | none | n/a | ✓ (correctly absent) |
| M3-I2-04 | OQ-006 | yes | ✓ |
| M3-I2-05 | none | n/a | ✓ (correctly absent) |

Reverse direction: every entry in OQ-006's `blocks-issues` that belongs to this iteration (M3-I2-01/02/04) references OQ-006; the remaining entry (M3-I1-02) is Iteration 1 and references OQ-006 there. **Bidirectional linkage PASSES.** No hard failure.

## Label Compliance

All labels resolve against `labels.md`: `telemetry, security, python` (I2-01); `telemetry, opensearch, infrastructure` (I2-02); `telemetry, opensearch, documentation` (I2-03); `telemetry, grounding, integration` (I2-04); `telemetry, testing, security` (I2-05). No unknown labels.

## Issue ID Integrity

IDs `M3-I2-01 … M3-I2-05` — all unique, all conform to `M<X>-I<N>-<seq>`, and globally distinct from Iteration 1's `M3-I1-*`. No collisions or format errors.

## Sizing Assessment

- Issue count: **5** (target 6–10 absent team sizing; warn `<3` or `>10`). 5 is under target but above the `<3` warn floor — not a hard signal; consistent with Iteration 1's 5-issue shape.
- Granularity outliers: **all 5 issues below the 8/80 lower bound** (S/M, ~2–6h). Hard signal, but covered by `sizing-rationale:`.
- Vertical slicing: **pass.** "Dashboards and Retention" names outcomes; issues cut across redaction / ISM / operator-pack / introspection-pack / validation, not an architectural layer.
- Noun test: **pass.** All five name outcomes (hashing+redaction, retention policy, dashboard bundle, dashboard bundle + tool, validation).
- `sizing-rationale:` entries present: **iteration-level rationale present** — disposition **plausible**. It invokes the initiative-wide sub-8h convention (shared with Iteration 1 and the sibling `prop-dspy-route-0709` tree), names the five outcome seams, and asserts the ⅓-capacity cap holds. Per sizing-heuristics §3, the sub-8h violation with a plausible rationale caps the verdict at `pass-with-concerns` and is the reason this round is not a clean `pass`.

## Documentation References (v1.1+)

- Iteration-level preamble present: **yes** — "Cross-cutting doc references (form-at-time-of-reference)," 6 entries.
- Reference inventory: **~18 total** references across preamble + issue Notes — **all anchored** (every in-repo ref carries `@89b4dc56`; whole-file refs to `docs/index-management.md` include the SHA, so anchored, not bare). **0 unanchored.** Unchanged from round 1; the revision touched only M3-I1-01's mapping and M3-I2-01's `Blocked by` and added no new references.
- Unanchored references requiring revision: **none.**
- High-impact spot-check results (re-verified at `@89b4dc56`):
  - `dashboards/scripts/shared-object-creation.sh:225` json→ndjson convert ✓; `:504`/`:546` index-pattern create ✓; `:590` `_import` ✓
  - `api/project/ai/agent/middleware/audit.py:178` `_redact_params` ✓; `:162` `_REDACT_SUBSTRINGS` blocklist ✓
  - proposal `:L391-L401` (P5.3) ✓, `:L403-L408` (deliverables) ✓, `:L485-L488` (success criteria 4/5) ✓, `:L151-L154` (closed loop) ✓
- Missing standard references: none — retention/ISM, saved-object pipeline, and the redactor are all cited with resolving anchors.
- Nit (non-blocking, carried from round 1): the body says this "closes the roadmap OQ … (`docs/index-management.md`)"; per proposal L77 the roadmap OQ lives at `…exec-summary.md:175`, while `index-management.md` is the *gap source*. Optional clarification only.

## Recommendations

1. **(Recommended, non-blocking) Harden the regression guard.** Add an explicit "`query_hash` is a mapped, aggregatable field" assertion to M3-I2-05's acceptance list (or to M3-I1-05's mapping-contract check, which currently names `tier_*`/`route_confidence` but not `query_hash`), so the now-closed schema gap cannot silently regress.
2. **(Optional) Effort header.** Reconcile the ≈18h header with the ~18–22h issue-range sum, or note the header is the low-bound sum.
3. **(Optional) Doc-ref nit.** Cite `…exec-summary.md:175` for the roadmap OQ being closed, distinct from the `docs/index-management.md` gap source.

**Disposition:** The two round-1 blockers are resolved on both sides. No `needs-revision` trigger fires. Remaining items are all non-blocking; proceed. Verdict `pass-with-concerns` reflects only the acknowledged sub-8h sizing convention (plausible rationale) plus the minor recommendations above.
