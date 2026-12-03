**Superseded by:** the current review of the same name (round 2, after Phase-5 revision 2026-07-09).

---

---
title: "Review: Iteration 2 — Dashboards and Retention"
type: note
permalink: prop-grounding-0709/planning/m3-observe/review-iteration-2-dashboards-and-retention
tags: [planning-review, iteration-review, milestone-3]
---

# Review: Iteration 2 — Dashboards and Retention

**Milestone:** M3 — observe
**Reviewed:** 2026-07-10
**Round:** 1
**Verdict:** needs-revision

## Summary

A strong, tightly-scoped realization of `prop-grounding-0709/P5.3` (dashboards + retention/PII): clean vertical slicing, noun-named outcomes, well-anchored doc references (all high-impact reuse citations spot-checked and resolve exactly at `@89b4dc56`), and complete OQ-006 bidirectional linkage. One blocking defect forces `needs-revision`: `query_hash` — the join key that M3-I2-04's introspection pack keys on and that M3-I2-01 produces — has **no home in the explicit, non-`dynamic` telemetry mapping** authored by M3-I1-01, and the M3-I1-01→M3-I2-01 cross-iteration dependency edge declared in Iteration 1 is **not reciprocated** in M3-I2-01's `Blocked by`. Both stem from the same root and are fixed together.

## Goal Coverage

The iteration goal decomposes into five deliverables, each with an owning issue:

| Goal clause | Issue | Covered |
|---|---|---|
| Operator pack (tool volume, HITL override rate, `outcome:error` stalls, latency by model, timeline) | M3-I2-03 | yes |
| Agent-introspection pack keyed on `query_hash`+`tier_hit`, surfaced as retrieval tool | M3-I2-04 | partial — see gap below |
| ISM retention policy (rollover→delete, tunable window) on the rollover alias | M3-I2-02 | yes |
| Raw query never persisted: `_redact_params` at write time + sha256 `query_hash` | M3-I2-01 | partial — see gap below |
| End-to-end verification | M3-I2-05 | yes |

**Blocking coverage gap (query_hash has no schema home).** The M3-I1-01 telemetry mapping is authored **explicit / non-`dynamic`** (emphasized repeatedly in Iteration 1 and proposal P5.1). Its field list — verified against proposal P5.1 (`@89b4dc56:…grounding-telemetry-fitness-07-09-2026.md:L370-L382`) — is `event_type, node_name, tool_name, params_redacted, outcome, size, user_decision, destructive, duration_ms, model_id, surface, traceId, thread_id, tier_hit, tier_expected, tier_correct, route_confidence`. It contains **no `query_hash`** (confirmed: `query_hash` first appears in the proposal only at P5.3, L396/L400, never in P5.1). M3-I2-01 hashes the raw query into a `query_hash` field, and M3-I2-04 keys the introspection dashboard/tool on `query_hash`+`tier_hit`. In a non-`dynamic` index an un-mapped field is not indexed and cannot be aggregated/queried — so the introspection pack's headline capability ("seen this query before?") cannot be realized as decomposed. No issue in either M3 iteration declares adding `query_hash` to the mapping. This is a real gap, not cosmetic.

Everything else is fully covered and traces cleanly to proposal P5.3 and success criteria 4 & 5 (`@89b4dc56:…:L485-L488`, both verified).

## Issue Quality

Descriptions are unusually implementation-ready — concrete file targets, reuse anchors, and explicit "reuse, don't duplicate" guidance. Minor quality notes:

- **M3-I2-01** should name the mapping-extension step explicitly (add `query_hash` keyword to the M3-I1-01 template) rather than only "hash … into a `query_hash` field," which reads as a write-time-only change and hides the schema dependency (see Dependency Analysis).
- **M3-I2-03 / M3-I2-04** are clear on fields and pipeline reuse; the "soft dependency on `M3-I1-03` (populated index) only to eyeball-verify rendering" note in M3-I2-03 is a good, honest distinction and correctly *not* encoded as a hard `Blocked by`.
- **M3-I2-05** cleanly maps to success criteria 4 & 5 and exercises the real `_import` path.

## Dependency Analysis

Within-iteration Blocks/Blocked-by symmetry is **perfect**:

- M3-I2-01 → {M3-I2-04, M3-I2-05}; both list M3-I2-01. ✓
- M3-I2-02 → M3-I2-05; listed. ✓
- M3-I2-03 → M3-I2-05; listed. ✓
- M3-I2-04 → M3-I2-05; listed. ✓
- M3-I2-05 `Blocked by` {01,02,03,04} — all four block it. ✓

No cycles. Cross-iteration edges to M3-I1 (checked against `iteration-1-telemetry-index-and-producer.md`):

| Iter-1 forward edge (M3-I1 `Blocks`) | Iter-2 reciprocal (`Blocked by`) | Symmetric |
|---|---|---|
| M3-I1-01 → M3-I2-03 | M3-I2-03 ← M3-I1-01 | yes |
| M3-I1-01 → M3-I2-04 | M3-I2-04 ← M3-I1-01 | yes |
| **M3-I1-01 → M3-I2-01** | **M3-I2-01 ← M3-I1-03 only** | **NO** |
| M3-I1-02 → M3-I2-02 | M3-I2-02 ← M3-I1-02 | yes |
| M3-I1-03 → M3-I2-01 | M3-I2-01 ← M3-I1-03 | yes |

**Blocking asymmetry.** Iteration 1 declares `M3-I1-01 Blocks … (cross-iteration) M3-I2-01`, but M3-I2-01's `Blocked by` is `M3-I1-03` only. This is not a stray edge in Iteration 1 — it is the correct dependency, because M3-I2-01 must extend the M3-I1-01 non-`dynamic` mapping to give `query_hash` a home (the coverage gap above). The two findings are one root cause: **add `M3-I1-01` to M3-I2-01's `Blocked by`** (and the `query_hash` mapping step to its scope), OR add `query_hash` to M3-I1-01's field list. Either restores symmetry and closes the gap.

## Effort Assessment

Estimates are internally consistent and plausible for solo-dev + Claude against a shipped substrate. `3×S + 2×M` matches per-issue tags (01/02/05 = S, 03/04 = M). Header states ≈18h; summing declared ranges is ~18–22h (midpoint ~20h), so "≈18h" is at the low edge but within tolerance — not a concern. No issue exceeds the ⅓-iteration-capacity cap. All five sit below the 8/80 lower bound; this is covered by the `sizing-rationale:` (see Sizing Assessment) and is not a `needs-revision` driver on its own.

## Ordering

Dependency-implied order is sound and admits good parallelism once Iteration 1 lands:

- Wave A (parallel): M3-I2-01 (after M3-I1-03 + M3-I1-01), M3-I2-02 (after M3-I1-02), M3-I2-03 (after M3-I1-01).
- Wave B: M3-I2-04 (after M3-I2-01 + M3-I1-01).
- Wave C: M3-I2-05 (after all).

The critical path (M3-I2-01 → M3-I2-04 → M3-I2-05) is the correct one to watch. No ordering changes needed beyond the dependency fix above (which adds one edge to the M3-I2-01 predecessor set without lengthening the critical path).

## Risks

- **query_hash schema drift (primary).** Addressed by the fix above; if left implicit, the introspection dashboard silently returns empty aggregations on a non-`dynamic` index — a failure M3-I2-05 should explicitly assert against (add a "`query_hash` is a mapped, aggregatable field" check).
- **ISM on OpenSearch flavor.** M3-I2-02 assumes ISM (OpenSearch) semantics; if the target cluster is ELK the policy grammar differs. OQ-006's same-cluster leaning (Malcolm's OpenSearch) makes this low-risk, but note it.
- **OQ-006 still open.** M3-I2-01/02/04 encode the same-cluster + env-tunable *leanings* as the default variant; an isolated-cluster resolution changes how M3-I2-04's tool reaches the index and where the ISM policy lands. Correctly surfaced in each issue's Notes.
- **Retention validation timing.** M3-I2-05 simulates rollover→delete "on a short window"; ISM state transitions are poll-interval-driven and can be slow to observe in a hermetic test — budget for a forced-transition/short poll interval.

## Missing Issues

No missing *issue* per se — the gap is a missing *step/edge* inside M3-I2-01 (the `query_hash` mapping + the M3-I1-01 dependency), not a sixth issue. Optionally, M3-I2-05's acceptance list should add an explicit `query_hash`-is-mapped assertion so the gap can't regress silently. Issue count is otherwise complete for the goal.

## OQ Bidirectional Linkage Check

Referenced OQ: **OQ-006** (`blocks-issues: [M3-I1-02, M3-I2-01, M3-I2-02, M3-I2-04]`).

| Issue (this iteration) | References OQ | OQ-006 lists it | Reciprocal |
|---|---|---|---|
| M3-I2-01 | OQ-006 | yes | ✓ |
| M3-I2-02 | OQ-006 | yes | ✓ |
| M3-I2-03 | none | n/a | ✓ (correctly absent) |
| M3-I2-04 | OQ-006 | yes | ✓ |
| M3-I2-05 | none | n/a | ✓ (correctly absent) |

Reverse direction: every issue in OQ-006's `blocks-issues` that belongs to this iteration (M3-I2-01/02/04) references OQ-006; the remaining entry (M3-I1-02) is Iteration 1 and correctly references OQ-006 there. **Bidirectional linkage PASSES.** Note: the iteration's Prerequisites say OQ-006 "must add" M3-I2-01/02/04 as a Phase-7/caller task — those links are already present in `OQ-006-*.md` (per the milestone-index Phase-4 decision history), so this is satisfied, not pending. No hard failure here.

## Label Compliance

All labels resolve against `labels.md`: `telemetry, security, python` (I2-01); `telemetry, opensearch, infrastructure` (I2-02); `telemetry, opensearch, documentation` (I2-03); `telemetry, grounding, integration` (I2-04); `telemetry, testing, security` (I2-05). No unknown labels.

## Issue ID Integrity

IDs `M3-I2-01 … M3-I2-05` — all unique, all conform to `M<X>-I<N>-<seq>`, and globally distinct from Iteration 1's `M3-I1-*`. No collisions or format errors.

## Sizing Assessment

- Issue count: **5** (target 6–10 absent team sizing; warn `<3` or `>10`). 5 is under target but above the `<3` warn floor — not a hard signal; consistent with Iteration 1's 5-issue shape.
- Granularity outliers: **all 5 issues below the 8/80 lower bound** (S/M, ~2–6h). Hard signal, but covered by `sizing-rationale:`.
- Vertical slicing: **pass.** "Dashboards and Retention" names outcomes; issues cut across redaction / ISM / operator-pack / introspection-pack / validation rather than an architectural layer.
- Noun test: **pass.** All five issues name outcomes (hashing+redaction, retention policy, dashboard bundle, dashboard bundle + tool, validation).
- `sizing-rationale:` entries present: **iteration-level rationale present** — disposition **plausible**. It correctly invokes the initiative-wide sub-8h convention (shared with Iteration 1 and the sibling `prop-dspy-route-0709` tree), names the five outcome seams, and asserts the ⅓-capacity cap holds. Per sizing-heuristics §3, the sub-8h violation with a plausible rationale caps at `pass-with-concerns` and is **not** the reason for this verdict.

## Documentation References (v1.1+)

- Iteration-level preamble present: **yes** — "Cross-cutting doc references (form-at-time-of-reference)," 6 entries.
- Reference inventory: **~18 total** references across preamble + issue Notes — **all anchored** (every in-repo ref carries `@89b4dc56`; whole-file refs to `docs/index-management.md` include the SHA and so are anchored, not bare). **0 unanchored.**
- Unanchored references requiring revision: **none.**
- High-impact spot-check results (all verified at `@89b4dc56`):
  - `dashboards/scripts/shared-object-creation.sh:225` → jq json→ndjson convert ✓; `:504`/`:546` → index-pattern create ✓; `:590` → `_import?overwrite=true` ✓
  - `api/project/ai/agent/middleware/audit.py:178` → `def _redact_params(...)` ✓; `:162` → `_REDACT_SUBSTRINGS` blocklist ✓
  - proposal `:L391-L401` (P5.3) ✓, `:L403-L408` (deliverables) ✓, `:L485-L488` (success criteria 4/5) ✓, `:L151-L154` (closed loop) ✓, `:L77` (roadmap-OQ raw-query-persists row) ✓
  - `docs/index-management.md` exists ✓; `agent/checkpoint/bootstrap.py:117,182` ✓
- Missing standard references: none — retention/ISM, saved-object pipeline, and the redactor are all cited with resolving anchors.
- Nit (non-blocking): the body says this "closes the roadmap OQ … (`docs/index-management.md`)"; per proposal L77 the roadmap OQ itself lives at `…exec-summary.md:175`, while `index-management.md` is the *gap source*. Consider citing exec-summary.md:175 as the OQ being closed to avoid conflation.

## Recommendations

1. **(Blocking) Give `query_hash` a schema home.** Preferred: add `query_hash` (keyword) to the M3-I1-01 telemetry mapping field list so the non-`dynamic` index maps it; alternatively, add an explicit "extend the telemetry mapping with `query_hash`" step to M3-I2-01's Description. Without this, M3-I2-04's introspection pack cannot key on `query_hash`.
2. **(Blocking) Restore the cross-iteration edge.** Add `M3-I1-01` to M3-I2-01's `Blocked by` (Iteration 1 already declares `M3-I1-01 Blocks … M3-I2-01`). If instead you resolve (1) by adding `query_hash` in M3-I1-01, keep the edge; either way the two files must agree.
3. **(Recommended) Harden M3-I2-05.** Add an explicit assertion that `query_hash` is a mapped, aggregatable field (not just present in a document) so the gap in (1) cannot regress silently.
4. **(Optional) Effort header.** Reconcile the ≈18h header with the ~18–22h issue-range sum, or note the header is the low-bound sum.
5. **(Optional) Doc-ref nit.** Cite `…exec-summary.md:175` for the roadmap OQ being closed, distinct from the `docs/index-management.md` gap source.