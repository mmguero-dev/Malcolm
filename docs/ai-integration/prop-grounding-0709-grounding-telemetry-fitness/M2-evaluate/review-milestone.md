---
title: "Milestone Review: M2 — evaluate"
type: note
permalink: prop-grounding-0709/planning/m2-evaluate/review-milestone
tags: [planning-review, milestone-review, milestone-2]
---

# Milestone Review: M2 — evaluate

**Reviewed:** 2026-07-10
**Verdict:** needs-iteration-revision

## Summary

**Plan quality is `ready`-class; the verdict is forced by the mandatory OQ gate alone — not by any plan defect.** On the merits M2 is a well-constructed milestone: two cleanly-bounded iterations that partition the milestone goal exactly along the proposal's two phase deliverables (I1 = P3 corpus-fitness eval, I2 = P4 model-fitness matrix), 11 outcome-named issues, balanced child counts (6/5), no hard cross-iteration dependency, 100%-rule coverage with no gap or overlap, and two plausible `sizing-rationale:` entries that legitimately engage the § 3 escape hatch for the initiative-wide sub-8h convention. Both iterations hold a current `pass-with-concerns` verdict (I2 after a clean Round-2 re-review that cleared its sole Round-1 graph-integrity blocker), and every residual concern is soft. **The load-bearing cross-proposal boundary — consume, never fork `prop-dspy-route-0709/P1` — is modeled correctly and pervasively, and M2 is correctly sequenced after the sibling's M1.**

**However, dimension 6 (mandatory OQ gate) blocks a `ready`/`ready-with-override` verdict.** Three OQs whose `blocks-milestones` includes M2 — **OQ-004** (corpus source-of-truth + UUID drift), **OQ-005** (matrix runner home + hardware-telemetry source), **OQ-007** (`tier_expected` labeling source) — are all `status: open`, and **no `risk-acceptance-log.md` exists** at `M2-evaluate/`, so none is overridden. Per the gate the verdict MUST be `needs-iteration-revision` or higher. It is `needs-iteration-revision` (not `needs-restructuring` — the iteration boundaries are correct). The revision required is narrow and specific: **resolve OQ-004/005/007, or record a valid risk-acceptance override**, after which M2 flips to `ready` (resolved) or `ready-with-override` (open-but-overridden). It does **not** require reworking the iteration plans. This exactly mirrors the sibling tree's Phase-6 disposition (`prop-dspy-route-0709/M1` also landed `needs-iteration-revision` on the OQ gate alone, then advanced to `ready` in Phase 7).

## Goal Coverage Analysis

The milestone goal decomposes into two deliverable strands, one per proposal phase; each maps onto exactly one iteration, and the two iteration goals together cover the milestone goal (100%-rule holds):

| Goal strand | Iteration | Issues | Proposal |
|---|---|---|---|
| Judge-free N-format × M-model corpus-fitness eval scoring grounding by dashboard-UUID qrels; names best Tier-1 corpus shape per model-class; tier-attribution signal | I1 | M2-I1-01 (gold set), -02 (renderer), -03 (qrels scorer), -04 (N×M sweep on P1 runner), -05 (tier-attribution signal), -06 (best-format report → A1) | P3 |
| Customer-facing model × quant × hardware fitness matrix with disclosed CIs + per-class recommendation | I2 | M2-I2-01 (`matrix_runner.py` on P1), -02 (quant metadata + Q5_K_M), -03 (hardware-class harness), -04 (CI over `--runs`), -05 (rendered matrix) | P4 |

No critical goal gap. Both iteration reviews independently verified 100%-rule coverage of their respective proposal phase (P3's five deliverables → I1's six issues; P4's four deliverables → I2's five issues, P4.3 split cleanly across 04+05). Two soft coverage seams persist from the iteration reviews and remain non-blocking: (a) M2-I1-02's "N = curated subset of the cross-product" defers the concrete axis-combination budget to execution (I1 Rec 3); (b) M2-I2-04 leaves the CI method (bootstrap vs t-CI) to implementation time (I2 Rec 2). Both are scope-note-resolvable, not new issues.

## Iteration Sequencing

Declared order — **I1 → I2** — is defensible for solo execution but **not forced by any hard dependency**. The two iterations are independently gated on their external prerequisites and touch disjoint corpora/scorers:

- **I1 (P3)** depends on **M1 (ground)** internally (the sweep retrieves over M1's `malcolm-ai-grounding` index) **and** on the external sibling `prop-dspy-route-0709/P1` (the runner).
- **I2 (P4)** depends only on the external sibling **P1** and is explicitly **parallel-safe with M1** (it scores routing accuracy on the sibling's *routing* corpus test split, not grounding retrieval).

There is **no intra-milestone I1→I2 edge**, which is correct — the two are genuinely independent measurement surfaces. Because I2 carries the *lighter* prerequisite set (P1 only, no M1), it is in fact the more schedule-robust of the two: if this tree's M1 slips, I2 can proceed while I1's executable half (M2-I1-04 onward) waits on the grounding index. For a single executor at concurrency = 1 this is latent rather than exploitable parallelism, and the linear I1→I2 order is fine; no sequencing defect.

## Cross-Iteration Dependencies

**No hard cross-iteration dependency exists between I1 and I2.** They consume different corpora (grounding corpus_fitness vs routing test split), define different scorers (UUID qrels recall@k/MRR/nDCG vs `route_metric`/`param_score`), and produce different artifacts (best-format report vs whitepaper matrix). The only shared surfaces are:

1. **Sibling `prop-dspy-route-0709/P1` harness** — both iterations *consume* it (loader, `route_metric`/`param_score`, eval store, CI floor). This is a shared external prerequisite, not an intra-milestone edge (see Integration Points).
2. **Additive record-shape coordination seam (soft).** I1 adds `format_id` to the JSONL record (M2-I1-02, mirroring the `run_index` precedent at `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L672-L689`); I2 adds `quant_tier`/`params_B`/`size_GB` to `ModelDef` (M2-I2-02, extending `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/models/catalog.py:L40-L42`) plus `hardware_class`/telemetry fields (M2-I2-03) and the CI figure (M2-I2-04). Both sides are specified **additive and backward-compatible**, so there is no conflict; but if the two iterations are ever worked concurrently they touch neighbouring surfaces in the same benchmark-harness module and should land as non-conflicting additive edits. One-line coordination note, not a hidden hard dependency.

```
external: prop-dspy-route-0709/P1 (loader / route_metric / eval-store / CI floor)
              │ (consume, never fork)
     ┌────────┴───────────────────────────┐
   I1 (P3)                              I2 (P4)
   + M1 grounding index                 (parallel-safe with M1; routing corpus only)
   01 → {02,03} → 04 → {05,06}          01 → {02,03,04} → 05
        │                                    │
   05 → tier signal → M3/P5 (soft, OQ-007)   05 → whitepaper matrix
   06 → A1 corpus-shape decision (M2→M1 feedback)
```

Both intra-iteration DAGs are acyclic and reciprocal (verified in the iteration reviews and re-confirmed against the current files).

## Iteration Review Summary

Both iterations currently sit at **`pass-with-concerns`**. I2 has a superseded `-r1.md` (Round 1, `needs-revision`).

- **Iteration 1 — Corpus-Fitness Eval (Round 1, `pass-with-concerns`).** Two non-blocking concerns: (1) all six issues below the 8/80 floor — covered by a plausible frontmatter `sizing-rationale:`; (2) a `Blocks`/`Blocked by` asymmetry on the 01→04 edge (a redundant transitive edge, DAG correctness unaffected), with Rec 1 to reconcile to one representation. **Status note:** the current I1 file no longer contains that asymmetry — **M2-I1-01 now declares `Blocks: M2-I1-02, M2-I1-03`** only (the redundant 01→04 edge is gone), yielding a fully symmetric DAG `01 → {02,03} → 04 → {05,06}`. This matches Rec 1 (option A: drop 04 from 01's `Blocks`); the file mtime post-dates the review, and I1 was **not** formally re-reviewed (same pattern as several sibling-tree iterations). Evaluated directly here: the dependency graph is clean. Remaining non-blocking item: record the curated axis-combination budget when M2-I1-02 executes (Rec 3).
- **Iteration 2 — Model-Fitness Matrix (Round 2, `pass-with-concerns`).** The Round-1 blocker — a `Blocks`/`Blocked by` asymmetry (a graph-integrity invariant, same class as OQ-linkage/ID-uniqueness) — is **fully resolved**; the revised DAG `01 → {02,03,04} → 05` is symmetric and acyclic, exactly as Round-1 Rec 1 prescribed. Every other mandatory gate that passed in Round 1 still passes. The residual `pass-with-concerns` is *solely* the plausibly-justified sub-8h sizing outlier (capped, not blocked, per § 3). Non-blocking carried recs: pin the CI method in M2-I2-04 (bootstrap vs t-CI); surface OQ-005 in M2-I2-03's `Blocked by` line for parity (the `Open Questions` linkage is already symmetric — cosmetic); normalize a few ellipsis-shorthand doc refs.

**Net:** every concern across both reviews is soft/non-blocking and either already remediated in-file (the I1 dependency asymmetry) or resolvable via a scope note / cosmetic edit. None is a plan defect this milestone review must escalate.

## Cumulative Effort Assessment

Per-iteration granular sums: I1 ≈22h (2×M + 4×S), I2 ≈22h (2×M + 3×S) → **≈44h (~5.5 working days)** for the milestone. This matches the milestone-index effort-reconciliation row (M2 granular ≈44h/~5.5d) and sits **below** the proposal's compressed ~7–9d for P3+P4 — the "extend, don't build / consume-not-fork" substrate reuse is exactly why the granular decomposition did not balloon (the milestone-index records this disposition as `granular ≈ proposal`, not a blocker, recalibrate after M1-I1 executes). For a solo dev + Claude, ~5.5 working days (~1–1.5 calendar weeks at the stated single-milestone concurrency) is realistic. No stated deadline is breached. The dominant tail risks — all flagged in the iteration reviews and none a plan defect — are: the external P1 delivery slipping (both iterations import it); the physical hardware-class hosts for M2-I2-03's telemetry; and the curated-subset sizing of the M2-I1-02 sweep (under-curate → miss the winning format; over-curate → cost explosion).

## Open-Question Blocking Status

**MANDATORY GATE — this section forces the verdict.** Three OQs list M2 in `blocks-milestones`; all are `open`; `risk-acceptance-log.md` **does not exist** at `M2-evaluate/risk-acceptance-log.md`, so none has an override.

| OQ | Status | `blocks-milestones` | `blocks-issues` (touched in M2) | Override? | Disposition |
|---|---|---|---|---|---|
| **OQ-004** — corpus source-of-truth (in-repo catalog vs #964) + UUID-drift | `open` | `[M1, M2]` | **M2-I1-01** (also M1-I1-01, M1-I1-03 in M1) | **No** (no log) | **BLOCKS `ready`.** Verdict forced ≥ `needs-iteration-revision`. |
| **OQ-005** — matrix runner home + VRAM/tok-s telemetry source + CPU RAM substitute | `open` | `[M2]` | **M2-I2-01, M2-I2-03** | **No** (no log) | **BLOCKS `ready`.** |
| **OQ-007** — corpus-fitness `tier_expected` labeling source (eval-corpus join vs runtime heuristic) | `open` | `[M2, M3]` | **M2-I1-05** (also M3-I1-01 in M3) | **No** (no log) | **BLOCKS `ready`.** |

Bidirectional linkage is intact for all three (verified against `open-questions/index.md` and the iteration files): OQ-004 ↔ M2-I1-01; OQ-005 ↔ {M2-I2-01, M2-I2-03}; OQ-007 ↔ M2-I1-05. Every decider is `rcooley`, and `tracker-config.md` names `rcooley` as the authorized override decider — so either resolution path is available to the project lead.

Per dimension 6 (`open`/`investigating` AND no `risk-acceptance-log.md` entry → verdict MUST be `needs-iteration-revision` or higher), M2 **cannot** be `ready` or `ready-with-override` in its current state. It is not `needs-restructuring` (boundaries are correct), so it lands at **`needs-iteration-revision`**. Clearing the gate requires, per OQ, one of:

- **Resolve** OQ-004 / OQ-005 / OQ-007 (record the decision, flip status to `resolved`) → M2 can move to `ready`; or
- **Record a valid risk-acceptance override** in a newly-created `M2-evaluate/risk-acceptance-log.md` by `rcooley` → M2 can move to `ready-with-override`.

**Resolution should be fast:** all three carry strong documented leanings (OQ-004 → in-repo catalog now, #964 later; OQ-005 → thin `matrix_runner.py` + Ollama `/api/ps`/`eval_count` + peak-RSS CPU substitute; OQ-007 → eval-corpus join). OQ-004 and OQ-007 are the genuine cross-cutting decisions (OQ-004 is the one cross-fork dependency; OQ-007 must be defined identically across M2's offline eval and M3/P5's runtime signal), so front-load those two. OQ-006 (M3) and OQ-001/002/003 (M1) do not block M2 and are correctly out of scope here.

## Integration Points

M2 sits between M1 (upstream), the sibling P1 (external), and M3 (downstream). Four interfaces:

1. **M1 → M2 (internal, well-defined).** The corpus-fitness sweep (M2-I1-04) retrieves over M1's `malcolm-ai-grounding` index (P2) and against M1's grounding corpus (P1). Correctly flagged: M2-I1's Prerequisites states the gold-set authoring (M2-I1-01) can start from the in-repo catalog, but the executable sweep (M2-I1-04 onward) requires M1's retrieval to exist. Only I1 depends on M1; I2 is parallel-safe. The seam is explicit and the milestone-index dependency table records it. **Well-defined; the handoff is the retrieval interface M1 already delivers.**
2. **M2 → M1 (feedback, well-modeled).** M2-I1-06's "best Tier-1 format per model-class" report feeds back into M1's (A1) Tier-1 corpus-shape decision, and is wired as a re-runnable regression gate on corpus shape. This is a cross-milestone **feedback** edge (M1 v1 → M2 eval → informs M1 corpus refinement), an iterative loop, **not** a hard blocking cycle — M1 must produce the index first for M2 to run, so there is no deadlock. Correctly modeled as a feedback artifact, and recorded in the milestone-index dependency table.
3. **`prop-dspy-route-0709/P1` → M2 (cross-proposal, TASK-CRITICAL — assessed clean).** Both iterations consume the sibling's versioned corpus store, `route_metric`/`param_score`, eval store, and CI floor. The **consume-not-fork** boundary is stated at every seam (I1: corpus placed at a *physically distinct* `api/project/ai/tests/eval/corpus_fitness/` reusing P1's loader conventions "same record/JSONL idiom, different directory"; scorer exposed through the P1 eval-store seam as a *different* metric family; sweep runs "on the P1 runner … changing none of it". I2: `matrix_runner.py` is "a new orchestration surface *around* the sibling harness, importing its primitives … No fork of the corpus or the scorer"), anchored to proposal `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L160-L161` ("Consume, never fork; keep corpora separate"). The dependency is one-directional, carried in Prerequisites + per-issue Notes + the milestone-index dependency table (not in `Blocked by`, which references intra-tree IDs only — consistent with sibling-tree convention), and **explicitly sequenced after the sibling's M1** (which delivers P1). Cross-checked against the sibling tree: its milestone-index decision history (2026-07-09, Phase 7) advances **all four milestones to `ready`**, so P1 will in fact be available once the sibling's M1 executes — the sequencing assumption is sound, not aspirational. **This interface is correctly modeled as an external prerequisite (consume-not-fork), and M2 is correctly sequenced after the sibling's M1.**
4. **M2 → M3 (soft, well-flagged).** M2-I1-05 emits the `tier_hit`/`tier_expected`/`tier_correct` signal into the `malcolm_ai_telemetry-*` schema owned by M3/P5. M2 defines the *shared field semantics* (the offline mirror of A2's runtime closed loop); M3 owns the *index*. Parallel-safe. OQ-007 gates the shared `tier_expected` definition across both — correctly the reason OQ-007 blocks both M2 and M3.

No underspecified handoff. The only interface whose semantics are pending is the `tier_expected` label (interface 4) — and that is pending only because OQ-007 is open (it resolves with the gate, not with a plan change).

## Sizing Assessment

- **Iteration count:** **2** (target 2–5). **PASS** — at the low end of the band but within it; each iteration maps to one distinct proposal phase (P3, P4), so this is not a single-child-collapse candidate (that fires at `= 1`), and it is far below the `> 6` split signal.
- **Implied time-span:** ≈44h cumulative ≈ ~5.5 working days ≈ **~1–1.5 calendar weeks** solo (concurrency = 1). Well under the warn threshold (> 12 weeks) and split threshold (> 26 weeks). **PASS.**
- **Child-count balance across iterations:** I1 = 6, I2 = 5. Even; no severe imbalance. **PASS.**
- **100% rule at iteration boundary:** **PASS — no gaps, no overlaps.** The two iteration goals partition the milestone goal exactly along the proposal's phase boundary (P3 corpus-fitness eval = I1; P4 model-fitness matrix = I2). The shared consumption of sibling P1 is a *common external dependency*, not an inter-iteration scope overlap; the additive-record touch-points (I1 `format_id` vs I2 quant/hardware fields) are a producer-side coordination seam on a shared module, not a scope leak.
- **`sizing-rationale:` dispositions:**
  - **I1 frontmatter** — **PLAUSIBLE.** Names the sub-8h violation, invokes § 3 explicitly, grounds it in the documented initiative-wide convention (mirrored from sibling `prop-dspy-route-0709` M1-I1), checks the arithmetic (≈22h ≈ one 8/80 package; ⅓-capacity cap ≈7.3h and the largest issue at 6h sits under it), and argues outcome-based decomposition across the gold-set/renderer/scorer/sweep/tier-signal/report seams whose merge would blur the consume-not-fork boundary. Internally consistent.
  - **I2 frontmatter** — **PLAUSIBLE.** Same structure and convention; ≈22h ≈ one 8/80 package; largest issue (M2-I2-03, 5–7h) sits under the ⅓-cap ≈7.3h; P4's four deliverables decomposed to five by splitting the P4.3 statistical seam from the rendering seam. Round-2-reviewed and accepted.
  - **Issue-level:** none present, and none required — no issue exceeds the 80h ceiling, so the sub-8h floor is handled at the iteration level.

  No missing-but-required and no implausible rationales → the sizing dimension does **not** push the verdict toward `needs-iteration-revision`. The sub-8h convention is a deliberate, documented, solo-dev+Claude scale choice, consistent across the whole initiative and both sibling trees, and correctly escape-hatched. Per § 3, a Section-1 violation with a plausible rationale caps each iteration at `pass-with-concerns` (which is exactly where both sit) but does not block the milestone.

## Documentation References Coverage (v1.1+)

- **Aggregate reference count across iterations:** ~44 anchored references — I1 ~20 (7-ref "form-at-time-of-reference" preamble + per-issue Notes), I2 ~24 (9-ref preamble + per-issue Notes). Both iteration reviews report **0 unanchored references**; every in-repo/doc ref uses the `github.inl.gov:SMART/malcolm@89b4dc56:<path>:L<range>` permalink form (the two sibling-iteration refs carry the SHA without a line range — acceptable, line range optional).
- **SOP version recorded in `tracker-config.md`:** **1.3** — **matches** the current SOP (`CHANGELOG.md` latest entry `[1.3]`, 2026-05-05). Documentation-hygiene: pass. (The reviewer/sizing-heuristics artifact files themselves carry `version: 1.1`/`1.1` in their own frontmatter — a pre-existing SOP-package labeling artifact independent of this plan; the plan's `sop-version` correctly tracks the CHANGELOG package version, so no plan-side action.)
- **Subsystems touched without anchored doc reference:** **none load-bearing.** The subsystems M2 touches — the eval harness (sibling P1), the deterministic render path (`llm/prompts.py:L65-L69`), the UUID-keyed dashboard catalog (`config/dashboards/catalog.py:L27` + `security.yml`), the benchmark JSONL record / lifecycle helpers / `--runs` aggregation (`benchmark_models.py`), the model catalog (`config/models/catalog.py:L40-L42`), and the telemetry schema — all carry anchored refs. There is no governing ADR for these subsystems (unlike M1's ADR-007 gate); the load-bearing "standard" here is the **sibling P1 interface**, and *both* iterations anchor it (sibling M1-I1 iteration + sibling proposal P1 at `@89b4dc56`). No systematic standard gap.
- **Cross-iteration SHA consistency:** **fully consistent** — both iterations *and* all three blocking OQ files (OQ-004/005/007) pin the proposal and in-repo code at `@89b4dc56`. This is cleaner than the sibling M1 tree (which had an iteration-`@4290f3e9` vs OQ-`@0f50ef8d` divergence); here there is a single canonical anchor across iterations and OQs. No inconsistency.
- **Minor (recommendation, not a gap):** a handful of I2 per-issue Notes use the ellipsis shorthand (`…grounding-telemetry-fitness-07-09-2026.md:L164`) whose full SHA-anchored form is established in the preamble — anchored-by-context, worth normalizing to the full `@89b4dc56:` form for grep-ability.
- **Verdict:** **pass** (clean — 0 unanchored refs, single canonical SHA, no load-bearing standard uncited).

## Restructuring Signal

**None.** The iteration boundaries are correct: two iterations map one-to-one onto the two proposal phases (P3, P4), there is no hard cross-iteration dependency forcing a re-cut, the 100% rule holds with no gap or overlap, and neither the single-iteration nor the >6-iteration nor the >6-month split trigger fires. No restructuring is warranted.

## Recommendations

Ordered: the first is the sole verdict-clearing item; the rest are non-blocking quality/coordination items carried from the iteration reviews.

1. **(GATE — clears the verdict) Resolve or override the three blocking OQs.** For **OQ-004**, **OQ-005**, and **OQ-007** (decider = `rcooley`), either (a) record the decision and flip status to `resolved`, or (b) create `M2-evaluate/risk-acceptance-log.md` and record valid risk-acceptance overrides by the authorized decider. Doing so moves M2 to `ready` (resolved) or `ready-with-override` (open-but-overridden). Front-load **OQ-004** (the one cross-fork dependency — it fixes the UUID keyspace the entire I1 eval scores against) and **OQ-007** (the offline↔runtime `tier_expected` definition M3/P5 must share). All three carry strong leanings, so a fast Phase-7 pass is expected — mirroring the sibling tree.
2. **(Cross-proposal sequencing — pre-execution) Keep the "sequence M2 after sibling M1" gate live.** M2 execution must not start until `prop-dspy-route-0709/P1` is delivered by the sibling's M1. The sibling tree is now all-`ready` (its decision history 2026-07-09), so P1 will exist after the sibling's M1 executes; carry this as an execution-scheduling precondition, since `Blocked by` (intra-tree IDs only) cannot encode it.
3. **(Non-blocking, carried from I2) Pin the CI method in M2-I2-04** (bootstrap vs t-CI) so `route_score ± CI` semantics are uniform across every matrix cell.
4. **(Non-blocking, coordination) Note the additive-record seam.** I1's `format_id` (M2-I1-02) and I2's `quant_tier`/`params_B`/`size_GB` + `hardware_class` + CI fields (M2-I2-02/03/04) both extend `benchmark_models.py`'s JSONL record and `ModelDef` surfaces; both are specified additive/backward-compatible — land them as non-conflicting additive edits if the iterations are worked concurrently.
5. **(Non-blocking, optional)** Record the concrete curated axis-combination budget when M2-I1-02 executes (I1 Rec 3); surface OQ-005 in M2-I2-03's `Blocked by` line for parity with M2-I2-01 (cosmetic — the `Open Questions` linkage is already symmetric); normalize the ellipsis-shorthand doc refs in I2's per-issue Notes to the full `@89b4dc56:` anchored form.
6. **(Acknowledge, no action) I1 dependency asymmetry already remediated.** The current I1 file shows `M2-I1-01 Blocks: M2-I1-02, M2-I1-03` (the redundant 01→04 edge from the I1 Round-1 review is gone), yielding a symmetric DAG `01 → {02,03} → 04 → {05,06}`. Appears fixed per I1 Rec 1 (option A); I1 was not formally re-reviewed, and none is needed — the graph is clean.

---

**Verdict: `needs-iteration-revision`** — driven **solely** by the mandatory OQ gate (OQ-004, OQ-005, OQ-007 all `open`, no risk-acceptance override). Plan quality is otherwise `ready`-class: goal coverage is complete, the two iterations partition the milestone cleanly (P3 | P4) with balanced child counts and no cross-iteration deps, both `sizing-rationale:` entries are plausible, iteration boundaries are correct, all iteration-level concerns are soft (and the one I1 dependency asymmetry is already remediated in-file), doc references are fully anchored at a single canonical SHA, and — the task-critical checks — the `prop-dspy-route-0709/P1` cross-proposal dependency is correctly modeled as an external consume-not-fork prerequisite sequenced after the sibling's M1, and the M1→M2 grounding-index integration seam is well-defined. Clearing Recommendation 1 (resolve or override the three OQs) is the single action that lifts this milestone to `ready` or `ready-with-override`.
