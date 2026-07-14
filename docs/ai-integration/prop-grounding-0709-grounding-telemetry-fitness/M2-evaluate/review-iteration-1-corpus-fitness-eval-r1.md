**Superseded by:** the current review of the same name (round 2, after the Phase-7 OQ-resolution revision 2026-07-13).

---

---
title: "Review: Iteration 1 — Corpus-Fitness Eval"
type: note
permalink: prop-grounding-0709/planning/m2-evaluate/review-iteration-1-corpus-fitness-eval
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 1 — Corpus-Fitness Eval

**Milestone:** M2 — evaluate
**Reviewed:** 2026-07-10
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

A tightly-scoped, well-anchored iteration that correctly realizes proposal P3 and,
critically, **consumes** the sibling `prop-dspy-route-0709/P1` harness at every seam
rather than rebuilding it — the load-bearing cross-proposal boundary is honored
pervasively and explicitly. OQ bidirectional linkage is clean, IDs are valid, labels
comply, and all anchored references resolve at the cited commit. Two non-blocking
concerns cap the verdict at `pass-with-concerns`: (1) every issue is sized below the
8/80 lower bound — a Section-1 hard signal, but covered by a plausible
`sizing-rationale:`; and (2) one Blocks/Blocked-by asymmetry on M2-I1-01→M2-I1-04.

## Goal Coverage

The six issues cleanly cover the stated iteration goal and the five P3 deliverables
with no gaps (100% rule satisfied):

- separate grounding corpus (`corpus_fitness/`) → **M2-I1-01**
- deterministic format-variant renderer → **M2-I1-02**
- judge-free UUID qrels scorer (recall@k/MRR/nDCG + citation exact-match) → **M2-I1-03**
- N×M sweep on the P1 runner → **M2-I1-04**
- per-query tier-attribution signal into `malcolm_ai_telemetry-*` → **M2-I1-05**
- best-Tier-1-format-per-model-class report feeding A1 → **M2-I1-06**

The proposal's compound "renderer + N×M sweep" deliverable is decomposed into two
issues (02 renderer, 04 sweep); this is finer, not lossy. No coverage gaps.

## Issue Quality

Descriptions are implementation-ready. Each names the concrete artifact path, the
in-repo mechanism it extends, and the specific proposal sub-deliverable it implements.
M2-I1-02 usefully bounds scope ("N = a curated subset of the cross-product, not the
full combinatorial explosion") and pins the additive `format_id` field to the proven
`run_index` precedent. M2-I1-03 is precise about the judge-free/deterministic CI-gated
number vs the optional non-gating faithfulness judge. No issue is ambiguous enough to
block a developer with Claude assistance.

## Dependency Analysis

DAG is acyclic and the execution order is sound: 01 → {02, 03} → 04 → {05, 06}.
No circular dependencies.

**One asymmetry (concern, non-blocking):** M2-I1-01 declares `Blocks: M2-I1-02,
M2-I1-03, M2-I1-04`, but M2-I1-04's `Blocked by` lists only `M2-I1-02, M2-I1-03` —
it omits M2-I1-01. Because 01 already blocks 02 and 03, which both block 04, the
01→04 edge is a redundant transitive edge; the DAG's correctness and ordering are
unaffected either way. Still, the two fields disagree on the direct-edge set.
Recommend reconciling to one representation (either drop M2-I1-04 from M2-I1-01's
`Blocks`, or add M2-I1-01 to M2-I1-04's `Blocked by`).

The cross-proposal dep (`prop-dspy-route-0709/P1`) and the internal M1 (retrieval)
dep are intentionally carried in Prerequisites + per-issue Notes rather than the
`Blocked by` field (which references intra-tree issue/OQ IDs only) — consistent with
sibling-tree convention, and acceptable.

## Effort Assessment

Estimates are internally consistent: 2×M (4–6h) + 4×S (2–4h) sums to ~18–27h,
midpoint ≈22h, matching the header. The one-third-iteration-capacity cap holds (max
issue 6h < ~7.3h). All six sit **below** the 8h floor — see Sizing Assessment; this
is deliberate and rationalized, not an estimation error. No issue is over-scoped or
missing an estimate.

## Ordering

Natural order is 01 first (ground truth), then 02 and 03 **in parallel** (renderer
and scorer are independent, both blocked only by 01), then 04 (sweep integrates
both), then 05 and 06 **in parallel** (distinct consumers: 05 → A2 telemetry signal,
06 → A1 design decision). Parallelism is already maximal given the true data
dependencies; no reordering improves it.

## Risks

- **External sequencing:** M2-I1-04 cannot execute until the sibling's M1 produces
  P1 (the runner) AND this tree's M1 produces the `malcolm-ai-grounding` index. Both
  are correctly flagged. If either slips, 04–06 stall while 01–03 can still proceed —
  the decomposition deliberately front-loads the P1-independent work, which is good.
- **OQ-004 keyspace risk:** the source-of-truth choice sets the UUID keyspace the
  entire iteration scores against; a late flip to #964 forces a drift-reconciliation
  pass. Correctly gated on M2-I1-01.
- **OQ-007 shared-definition risk:** the offline `tier_expected` label must match the
  M3/P5 runtime definition; divergence would break the offline↔runtime mirror.
  Correctly gated on M2-I1-05.
- **Curated-subset selection (M2-I1-02):** "N = curated subset" defers the actual
  axis-combination choice; if under-curated the sweep misses the winning format, if
  over-curated cost explodes. Acceptable for this phase but worth an explicit budget
  when 02 executes.

## Missing Issues

None material. Coverage of P3 is complete. The regression-gate behavior (catching a
corpus edit that regresses the best-format score) is folded into M2-I1-06 rather than
being a standalone issue — reasonable, since it is the report's re-run mode, not a
separate artifact.

## OQ Bidirectional Linkage Check

- **OQ-004** ↔ **M2-I1-01**: issue `Open Questions: OQ-004` and `Blocked by: OQ-004`;
  OQ-004 `blocks-issues: [M1-I1-01, M1-I1-03, M2-I1-01]` includes M2-I1-01. **Reciprocal ✓**
- **OQ-007** ↔ **M2-I1-05**: issue `Open Questions: OQ-007`; OQ-007
  `blocks-issues: [M2-I1-05, M3-I1-01]` includes M2-I1-05. **Reciprocal ✓**
- Reverse direction (OQ `blocks-issues` entries that fall in *this* iteration):
  OQ-004→M2-I1-01 listed by the issue ✓; OQ-007→M2-I1-05 listed by the issue ✓.
  (M1-I1-01, M1-I1-03, M3-I1-01 belong to other iterations — out of scope here.)

No mismatches. Linkage passes.

## Label Compliance

All labels used — `eval`, `grounding`, `corpus-contract`, `documentation`, `python`,
`testing`, `telemetry` — are present in `labels.md`. No unknown labels.

## Issue ID Integrity

IDs M2-I1-01 … M2-I1-06 are unique, contiguous, and conform to `M<X>-I<N>-<seq>`
(M2-I1-0N). No collisions, no format errors.

## Sizing Assessment

- **Issue count:** 6 (target 6–10) — within range ✓
- **Granularity outliers:** **all six** are below the 8/80 lower bound
  (M2-I1-01 M/4–6h, 02 S/3–4h, 03 M/4–6h, 04 S/3–4h, 05 S/2–4h, 06 S/2–3h). This
  fires the Section-1 hard "< 8h → merge" signal for every issue.
- **Vertical slicing:** pass — iteration name ("Corpus-Fitness Eval") is an outcome
  (a working judge-free eval), not an architectural layer.
- **Noun test:** pass — all issue heads are outcome nouns (gold set, renderer,
  scorer, sweep, signal, report).
- **`sizing-rationale:` entries present:** one iteration-level rationale in
  frontmatter — **disposition: plausible.** It correctly invokes the Section-3 escape
  hatch, matches the documented initiative-wide sub-8h convention (mirrored from
  sibling `prop-dspy-route-0709` M1-I1), notes the ~22h total is under one 8/80 work
  package, argues each issue is an independently-reviewable seam whose merge would
  blur the consume-not-fork boundary, and confirms the one-third-capacity cap holds.
  Per Section 3 (violation + plausible rationale), verdict is capped at
  `pass-with-concerns`, not `needs-revision`.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** yes — a "Cross-cutting doc references
  (form-at-time-of-reference)" block with 7 anchored references.
- **Reference inventory:** ~20 total references (7 preamble + per-issue Notes);
  **all anchored** (0 unanchored). Every in-repo/doc ref uses the
  `github.inl.gov:SMART/malcolm@89b4dc56:<path>:L..` permalink format with a commit
  SHA; the two sibling-iteration refs carry the SHA without a line range (acceptable —
  line range is optional).
- **Unanchored references requiring revision:** none.
- **High-impact spot-check results (verified at 89b4dc56):**
  - proposal `:L160-L161` (consume-not-fork boundary) → resolves to the P1-harness
    row: "Consume, never fork; keep corpora separate" **PASS**
  - proposal `:L276`/`:L316` (P3 section bounds) → header + best-format deliverable **PASS**
  - `llm/prompts.py:L65-L69` → `build_dashboard_topics_str` / `render_tool_prompt` **PASS**
  - `config/dashboards/catalog.py:L27` → UUID-keyed dashboard iteration **PASS**
  - `benchmark_models.py:L681` → `"run_index": run_idx` additive field **PASS**
- **Missing standard references:** none — the subsystems touched (eval harness,
  render path, UUID catalog, JSONL record shape, telemetry schema) all carry anchored
  refs.

## Consume-not-fork Boundary (task-critical)

Verified clean and pervasive. No issue rebuilds the sibling's P1 harness:

- M2-I1-01 reuses the P1 corpus-loader conventions ("same record/JSONL idiom,
  different directory") and places the corpus at `api/project/ai/tests/eval/corpus_fitness/`,
  **physically distinct** from the routing corpus `tests/eval/corpus/*.jsonl`.
- M2-I1-02 adds `format_id` additively to the shared record ("consuming, not forking,
  the sibling harness record shape").
- M2-I1-03 exposes the scorer through the P1 eval-store/scorer seam (a different
  metric family, same integration point as `param_score`).
- M2-I1-04 runs "on the P1 runner … changing none of it."

The cross-proposal dependency is correctly marked (Prerequisites + M2-I1-04 Notes +
milestone-index dep table), one-directional, and sequenced after the sibling's M1.

## Recommendations

1. **(concern)** Reconcile the Blocks/Blocked-by asymmetry on the 01→04 edge: either
   remove `M2-I1-04` from **M2-I1-01**'s `Blocks` (it is transitive via 02/03), or add
   `M2-I1-01` to **M2-I1-04**'s `Blocked by`. Pick one representation for consistency.
2. **(acknowledge, non-blocking)** The all-issues-below-8h sizing is accepted on the
   strength of the plausible initiative-wide `sizing-rationale:`. No change required;
   noted so downstream milestone review (Phase 6) sees it acknowledged.
3. **(optional, at execution)** When M2-I1-02 executes, record the concrete curated
   axis-combination budget (which of the 6 swept axes and how many cells) so the
   "curated subset" decision is auditable rather than implicit.

No blocking changes. Proceed after acknowledging the sizing convention and, ideally,
fixing the single dependency-field asymmetry.