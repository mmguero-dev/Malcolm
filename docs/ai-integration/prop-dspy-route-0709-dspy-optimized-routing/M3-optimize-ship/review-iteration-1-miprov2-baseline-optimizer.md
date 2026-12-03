---
title: "Review: Iteration 1 — MIPROv2 Baseline Optimizer"
type: note
permalink: prop-dspy-route-0709/planning/m3-optimize-ship/review-iteration-1-miprov2-baseline-optimizer
tags: [planning-review, iteration-review, milestone-3]
---

# Review: Iteration 1 — MIPROv2 Baseline Optimizer

**Milestone:** M3 — optimize-ship
**Reviewed:** 2026-07-09
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

A tight, well-anchored, genuinely vertically-sliced iteration: six issues carry a spike → harness → teacher-demos → MIPROv2 compile → RandomSearch floor → dev-split comparison chain that ends in a measurable outcome (MIPROv2 ≥ hand-written on the dev split). Documentation anchoring is exemplary — every high-impact proposal reference spot-checked resolves at the pinned SHA. The two concerns are both non-blocking: three sub-8h issues (rationalized and plausible per sizing-heuristics § 3) and one missing dependency edge (M3-I1-06 consumes the RandomSearch floor M3-I1-05 in its comparison table but does not list it in `Blocked by`).

## Goal Coverage

The iteration goal — "a `MIPROv2(auto="light")`-compiled routing program (Haiku as teacher) beats/matches the hand-written prompt on the DEV split; RandomSearch floor rung established" — is fully covered by the issue set:

- **Foundation:** M3-I1-01 (API-drift spike) + M3-I1-02 (offline harness) establish the reusable compile → `dspy.Evaluate` → persist scaffolding.
- **Teacher bootstrap:** M3-I1-03 produces the Haiku-teacher demo set (the named small-model mitigation).
- **Compiled program:** M3-I1-04 emits the version-stamped MIPROv2 program.
- **Floor rung:** M3-I1-05 compiles the `BootstrapFewShotWithRandomSearch` baseline.
- **Outcome check:** M3-I1-06 records the dev-split comparison (MIPROv2 ≥ hand-written).

The completion criteria map 1:1 onto the issues and correctly reserve the held-out **test** split for Iteration 2 / P5.3, preserving the 40/40/20 invariant. The 100%-rule holds at the milestone→iteration boundary: the ≥3-model **held-out test** bakeoff belongs to Iteration 2 (gepa-evolutionary-and-bakeoff), so Iteration 1's narrower DEV-split / MIPROv2-only slice is coherent, not a gap.

**Minor coverage clarity (non-blocking):**
- **Model breadth of the Iteration-1 compile is under-specified.** M3-I1-04 says it compiles "for the small models" / "the smallest spectrum targets" but never states whether it produces one compiled program evaluated on the dev split or a per-model set across the spectrum. Since the ≥3-model spectrum eval is explicitly deferred to Iteration 2, a one-line scope note ("Iteration 1 produces a single MIPROv2 program; spectrum evaluation is Iteration 2") would remove the ambiguity and de-risk the L estimate.
- **Provenance of the hand-written dev-split baseline score** that M3-I1-04 / M3-I1-06 compare against is assumed, not sourced. It is presumably the M2 offline spike that "reproduces `route_score`," but neither issue names where the hand-written baseline comes from. A one-line pointer would close the loop.

## Issue Quality

Uniformly high. Every issue carries a specific **Description** and an explicit, testable **Acceptance** clause. Notably strong:

- M3-I1-01 names the exact API surfaces to re-verify (`MIPROv2(auto="light")` ctor + `.compile()`, `teacher_settings`, `BootstrapFewShotWithRandomSearch`, and the forward-looking `dspy.GEPA` signature) and pins the deliverable to a spike note.
- M3-I1-03 bakes in an early non-empty-demo assertion as a guard against the PR #8093 demo-drop class — a concrete, testable INVEST-Valuable check.

**Negotiable-by-design (acceptable):** M3-I1-02 leaves the artifact location ("`spikes/`-adjacent optimize area or the tests eval-optimize area — execution decides") to execution. This is fine — the acceptance (compiles trivially end-to-end, writes a version-stamped JSON + eval score, re-uses the M2 Signature/metric) is unambiguous.

## Dependency Analysis

The DAG is acyclic. Critical path: `M3-I1-01 → M3-I1-02 → M3-I1-03 → M3-I1-04 → M3-I1-06`, with `M3-I1-05` branching off `M3-I1-02`. Cross-iteration forward blocks (`M3-I1-01 → M3-I2-02`, `M3-I1-02 → M3-I2-03`, `M3-I1-04 → M3-I2-04`, `M3-I1-05 → M3-I2-04`) are internally consistent within this file; their reverse links must be confirmed when Iteration 2 is reviewed.

**Missing dependency edge (non-blocking concern):**
- **M3-I1-06 is not `Blocked by` M3-I1-05.** Its Description evaluates the MIPROv2 program "against the hand-written prompt **and the RandomSearch floor (M3-I1-05)**," and its Acceptance table includes "the RandomSearch floor for context." To produce that table, M3-I1-05 must be complete — so the edge is real. It is missing on **both** sides: M3-I1-06's `Blocked by` lists only M3-I1-04, and M3-I1-05's `Blocks` lists only M3-I2-04. Either add the edge (M3-I1-06 `Blocked by: M3-I1-04, M3-I1-05`; M3-I1-05 `Blocks: M3-I1-06, M3-I2-04`) or explicitly downgrade the floor to optional context in M3-I1-06's Description. This does not create a cycle and does not break the DAG, hence non-blocking.

**Transitively-satisfied, optional to add:**
- M3-I1-03 and M3-I1-05 both depend on API surfaces the M3-I1-01 spike verifies (teacher bootstrap; RandomSearch), but list only M3-I1-02 as their blocker. The ordering is preserved transitively (01 → 02 → {03,05}), so no correctness issue; a direct `Blocked by: M3-I1-01` would be more explicit but is not required.

## Effort Assessment

Mix: 3×S + 2×M + 1×L, ~2–3 calendar days at solo pace — consistent with the P5.1 slice of the proposal's P5 (3–4d).

- **M3-I1-04 (L, 1–3d):** Reasonable. The estimate is dominated by local-model rollout wall-clock; `auto="light"` bounds the trial budget. Within the 8/80 range (8–24h). The one thing that could push it over is compiling across the full spectrum rather than a single program — see the model-breadth clarity note under Goal Coverage.
- **M3-I1-02 / M3-I1-03 (M, 4–8h):** Plausible for a harness build and a teacher-bootstrap run. Note these straddle the 8h PMBOK floor at their lower bound; the sizing-rationale addresses only the S issues, not these.
- **M3-I1-01 / M3-I1-05 / M3-I1-06 (S, 1–4h):** All below the strict 8h floor. Explicitly rationalized (see Sizing Assessment). Absolute sizes are believable: a bounded verify-and-document spike, a cheap floor-rung compile reusing the harness, and a comparison-record write.

No issue exceeds 80h; none lacks an estimate (no INVEST-Estimable violation).

## Ordering

Sound. The API-drift spike (M3-I1-01) correctly gates all compile work. After M3-I1-02, both M3-I1-03 and M3-I1-05 are independent and could run in parallel; for a solo operator this mainly means M3-I1-05 (floor rung) can be knocked out while the longer M3-I1-03 → M3-I1-04 chain runs. M3-I1-06 is the terminal outcome check. No reordering needed.

## Risks

1. **Central success criterion may not hold.** The iteration's headline outcome — MIPROv2 ≥ hand-written on dev — is not guaranteed on small models. Mitigations are in-plan (Haiku teacher M3-I1-03; OQ-004 decode-constraints escape hatch) but there is no contingency issue if MIPROv2 underperforms. This is correctly handled as a risk + deferred OQ rather than a speculative issue; flagging it so the outcome isn't assumed.
2. **DSPy API drift** (GEPA/MIPROv2 move fast) — mitigated up-front by M3-I1-01.
3. **Demo-drop (PR #8093 class)** — mitigated by the non-empty assertion in M3-I1-03.
4. **Rollout wall-clock overrun** on M3-I1-04 if the compile silently spans the full model spectrum — tied to the model-breadth ambiguity above.
5. **Upstream baseline availability** — M3-I1-06 depends on a hand-written dev-split score whose source (M2 offline spike) is implicit.

## Missing Issues

No hard gaps. Candidates considered and correctly excluded:
- **Contingency for MIPROv2 < hand-written** — handled as risk + OQ-004 re-raise, not a speculative issue. Correct.
- **Runtime-purity / supply-chain / artifact-bake** — deferred to M3 Iteration 3 (artifact-bake-and-productionization) per the milestone index; correctly out of scope here (the `supply-chain` label is intentionally absent).
- **Held-out test bakeoff across ≥3 models** — Iteration 2. Correct.

The only near-miss is that the hand-written dev-split baseline is consumed but not produced within this iteration; recommend a source pointer rather than a new issue (it is an M2 artifact).

## OQ Bidirectional Linkage Check

**PASS — no mismatches.**

- **No issue references an OQ in its `Open Questions` field.** All six issues (M3-I1-01…06) have `Open Questions: —`.
- **OQ-004** (small-model JSON-decode constraints, deferred) is invoked only in the iteration preamble ("Deferred / non-blocking watch-item") and in the Notes of M3-I1-03 and M3-I1-04, in every case explicitly as a **non-blocking** watch-item. Its frontmatter `blocks-issues: []` is empty — verified in `open-questions/deferred/OQ-004-small-model-json-decode-constraints.md`. So OQ-004 lists none of these issues, and none of these issues list OQ-004 as blocking. Consistent.
- **No other OQ blocks any Iteration-1 issue.** A grep of the entire `open-questions/` tree for `M3-I1` returns nothing. Per the index, OQ-002 blocks M3-**I2**-05 (Iteration 2), and OQ-001/003/005 block M1/M2 issues only. No linkage owed to this iteration.

The task's specific check — "verify OQ-004 is NOT in any blocks-issues for this iteration" — is confirmed. No hard-failure trigger.

## Label Compliance

**PASS.** All labels used are defined in `labels.md`:
- `research`, `dspy`, `python`, `eval-harness`, `testing` — all present (generic `research`/`testing`; initiative-specific `dspy`/`python`/`eval-harness`).
- Per-issue: M3-I1-01 {research, dspy}; -02 {dspy, python}; -03 {dspy, python}; -04 {dspy, eval-harness}; -05 {dspy, eval-harness}; -06 {eval-harness, testing}. No unknown labels.

## Issue ID Integrity

**PASS.** IDs M3-I1-01 … M3-I1-06 are unique and conform to `M<X>-I<N>-<seq>` (M3-I1-NN). Cross-iteration references (M3-I2-02/03/04) are also well-formed. No collisions, no format errors.

## Sizing Assessment

- **Issue count:** 6 (target 6–10, or 1–1.5 × team for a solo dev + Claude at ~4–8 issues/iteration). Within target — no hard signal.
- **Granularity outliers (8/80):** M3-I1-01 (S, 1–4h), M3-I1-05 (S, 1–4h), M3-I1-06 (S, 1–4h) sit below the 8h PMBOK floor → hard signal fires. M3-I1-02 and M3-I1-03 (M, 4–8h) straddle the floor at their lower bound (a soft observation, not called out in the rationale). M3-I1-04 (L, 8–24h) is within range. None exceed 80h.
- **Vertical slicing:** PASS. The outcome is a MIPROv2-compiled routing program that beats/matches the hand-written prompt on the dev split — not a horizontal "optimizer plumbing" layer. (Observation: the iteration *name* "MIPROv2 Baseline Optimizer" is technique-flavored, but the goal and the issue chain are genuinely outcome-oriented and the rationale defends the slice. No horizontal split.)
- **Noun test:** PASS. M3-I1-02/03/04/05/06 name outcomes (harness, demo set, compiled program, floor-rung program, comparison). M3-I1-01 is verb-flavored ("verification spike") but is an explicit, effort-bounded **spike** — allowed under the § 2 noun-test exception (and the issue Notes invoke it explicitly).
- **`sizing-rationale:` entries present:** One, in frontmatter — **plausible**. It correctly identifies the three sub-8h S issues, argues each is a coherent atomic work package (bounded verification spike / cheap floor-rung compile / dev-split comparison record) that would lose reviewability if merged into the L compile, notes consistency with the initiative's M1-I1 precedent, and defends the vertical slice. This satisfies § 3, so the sub-8h hard signal downgrades to `pass-with-concerns` rather than `needs-revision`.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** YES — a "Documentation references consulted during planning" block (7 refs) plus a "Proposal anchors" block (3 refs).
- **Reference inventory:** 16 distinct references (10 in the two preamble blocks + per-issue Notes citations). **All anchored** — every in-repo reference uses the `github.inl.gov:SMART/malcolm@4290f3e9:<path>:<Lrange>` form with a commit SHA; the deferred OQ-004 file uses `@0f50ef8d`. 0 unanchored references.
- **Unanchored references requiring revision:** none.
- **High-impact spot-check results (verified at SHA 4290f3e9):**
  - P5.1 MIPROv2 (D2) `...:L334-L338` → **PASS** (exact: `MIPROv2(auto="light")`, Haiku teacher, RandomSearch floor rung).
  - P4.2 typed Signature + `route_metric` (D1) `...:L314-L321` → **PASS** (the compile target).
  - Architecture / offline optimize lane + `save_program=False` JSON bake `...:L113-L125` → **PASS**.
  - Risk rows: small-model unreliability `...:L499` and "DSPy API drift" `...:L506` → **PASS** (both present).
  - P0.2 Subagent roles (Researcher = API-drift checks) `...:L170-L177` → **PASS**.
  - Milestone index M2→M3 dependency `milestone-index.md:L41` → **PASS**.
  - P1.1 40/40/20 split `...:L184-L191` → **PASS** (the "40/40/20 train/dev/test" line resolves at L191).
  - P5 deliverables `...:L387-L391` → **PASS**.
  - GEPA research note `...:docs/.../prop-dspy-route-0709/research-notes/03-gepa-evolutionary-optimizer.md` → **PASS** (path exists at the SHA; whole-doc pointer, no line range — acceptable, SHA-anchored).
- **Missing standard references:** none material. The offline-lane / dev-only-`dspy` purity is anchored (architecture L113-L125); the runtime-purity invariant is legitimately Iteration-3 scope.
- **Style note (non-blocking):** per-issue Notes use an ellipsis shorthand (`...:L338`) that resolves against the proposal path+SHA fixed in the preamble. This is a reasonable local convention, not an unanchored reference — the full anchor is established up top.

## Recommendations

1. **(Concern) Add the missing M3-I1-05 → M3-I1-06 dependency edge.** M3-I1-06's comparison table includes the RandomSearch floor, so set M3-I1-06 `Blocked by: M3-I1-04, M3-I1-05` and M3-I1-05 `Blocks: M3-I1-06, M3-I2-04`. Alternatively, if the floor is truly "context only," reword M3-I1-06's Description to mark it explicitly optional so the omission is intentional on the record.
2. **(Clarity) Pin the model breadth of M3-I1-04.** State whether Iteration 1 produces a single MIPROv2 program (with the ≥3-model spectrum eval deferred to Iteration 2) or compiles per-model. This removes the L-estimate risk of a silently spectrum-wide compile.
3. **(Clarity) Name the source of the hand-written dev-split baseline** that M3-I1-04 / M3-I1-06 compare against (presumably the M2 offline spike reproducing `route_score`). A one-line pointer closes the upstream-dependency loop.
4. **(Optional) Add direct `Blocked by: M3-I1-01`** to M3-I1-03 and M3-I1-05, since both rely on API surfaces the spike verifies. Transitively satisfied today; the explicit edge is documentation hygiene only.
5. **(Optional) Effort note:** consider acknowledging in the sizing-rationale that the two M issues (M3-I1-02/03) also sit at/near the 8h floor, or leave as-is — the current rationale is already plausible and this does not affect the verdict.

**Verdict rationale:** No `needs-revision` trigger fires — bidirectional OQ linkage passes, IDs are unique, dependencies are acyclic, goal coverage has no critical gap, and the only Section-1 hard signal (three sub-8h issues) carries a plausible `sizing-rationale:` per § 3. The sub-8h outlier (explicitly a `pass-with-concerns` case in the verdict rules) plus the missing M3-I1-05 → M3-I1-06 dependency edge place this at **pass-with-concerns**. The iteration may proceed after acknowledging Recommendations 1–3.
