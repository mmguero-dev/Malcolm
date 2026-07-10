---
title: "Review: Iteration 2 — GEPA Evolutionary Track and Bakeoff"
type: note
permalink: prop-dspy-route-0709/planning/m3-optimize-ship/review-iteration-2-gepa-evolutionary-and-bakeoff
tags: [planning-review, iteration-review, milestone-3]
---

# Review: Iteration 2 — GEPA Evolutionary Track and Bakeoff

**Milestone:** M3 — optimize-ship
**Reviewed:** 2026-07-09
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

This is a strong, execution-ready iteration. The five issues form a clean linear
pipeline — feedback-metric → decoupled optimizer config → GEPA compile → held-out
bakeoff → data-driven selection — that fully covers the stated goal and terminates
in a shippable outcome (a selected+evidenced optimizer that resolves OQ-002 and
feeds the Iteration-3 bake). The mandatory OQ bidirectional linkage check passes,
every cross-iteration dependency ID resolves, and all four high-impact documentation
references were spot-checked and resolve exactly at the cited SHA. The concerns below
are minor polish items (an unrationalized M-band 8/80 edge, one precision gap in a
per-issue `Blocked-by`, and two conventionally-relative sibling-doc paths); **none is
blocking and no revision is required to proceed.**

## Goal Coverage

Iteration goal: *the GEPA evolutionary track runs (feedback-metric + decoupled Haiku
`reflection_lm`) and a winning optimizer is selected on the held-out test across ≥3
spectrum models; the selection resolves OQ-002.*

Coverage is complete and traceable:

- **GEPA feedback-metric** → M3-I2-01 (extends `route_metric` to the GEPA
  `metric(...) -> dspy.Prediction(score, feedback)` signature).
- **Decoupled Haiku/Sonnet `reflection_lm`** → M3-I2-02 (reflection LM decoupled from
  the Ollama rollout target; one-budget-knob + `pareto`).
- **GEPA track runs (compile)** → M3-I2-03 (version-stamped compiled program within budget).
- **Held-out test across ≥3 spectrum models** → M3-I2-04 (per-model × per-optimizer
  held-out-test matrix).
- **Winner selected + resolves OQ-002** → M3-I2-05 (selection by `route_score`,
  tie-break param + latency; OQ-002 → resolved).

The 100% rule holds at the iteration boundary: the metric→config→compile→eval→select
chain covers the goal with no gaps or overlaps. Correctly out of scope and deferred to
Iteration 3 are the two remaining M3-milestone clauses — *baking the winner into the
`with_structured_output` (Mode A) path* and the *runtime-purity invariant* (both P6 /
M3-I3, with M3-I2-05 Blocking M3-I3-01). No coverage gaps.

## Issue Quality

Uniformly high. Every issue carries a concrete Description, explicit Acceptance
criteria, Labels, Effort, bidirectional dependency fields, and anchored citations.
Descriptions are implementation-ready:

- M3-I2-01 pins the exact feedback signature, the diagnostic-string quality bar, an
  adversarial worked-example requirement, and an explicit *legacy float/bool path
  unchanged* regression assertion.
- M3-I2-02 names the wrapper-not-standalone import discipline, the decoupled
  `reflection_lm`, the exactly-one-budget-knob rule, and a guard test asserting a
  two-knob call raises.
- M3-I2-03 / -04 / -05 specify persisted artifacts, the floor-gate, the results-matrix
  columns, and the selection + tie-break trace.

Minor (non-blocking): M3-I2-04 says "≥3 spectrum models" without naming which models,
but "spectrum models" is a fixed initiative concept inherited from the M2/M3-I1 harness
config, so this is not an implementation ambiguity.

## Dependency Analysis

Internal edges are consistent in both directions and form a clean acyclic linear chain:

| Edge | Blocks side | Blocked-by side | Consistent? |
|---|---|---|---|
| 01→02 | M3-I2-01 Blocks 02 | M3-I2-02 Blocked-by 01 | yes |
| 02→03 | M3-I2-02 Blocks 03 | M3-I2-03 Blocked-by 02 | yes |
| 03→04 | M3-I2-03 Blocks 04 | M3-I2-04 Blocked-by 03 | yes |
| 04→05 | M3-I2-04 Blocks 05 | M3-I2-05 Blocked-by 04 | yes |

No circular dependencies. Cross-iteration references all resolve — verified that
**M3-I1-01, M3-I1-02, M3-I1-04, M3-I1-05** exist in `iteration-1-...` and **M3-I3-01**
exists in `iteration-3-...`. The `Blocked-by M3-I1-01` on M3-I2-02 (GEPA constructor
signature confirmed by the drift spike) and the `Blocked-by M3-I1-04, M3-I1-05` on
M3-I2-04 (bakeoff needs the MIPROv2 and RandomSearch programs) are correct and complete.

**Minor precision gap (non-blocking):** M3-I2-03's acceptance gate is "scoring ≥ the
RandomSearch floor (M3-I1-05) on the dev split," which consumes M3-I1-05's floor score,
yet M3-I2-03's `Blocked-by` lists only M3-I2-02 and M3-I1-02 (not M3-I1-05). This is
already covered at the iteration level (the Prerequisites section makes all of M3-I1 a
hard prerequisite and lists M3-I1-05 among consumed deliverables), so execution is
unaffected; the per-issue edge is a precision improvement only.

## Effort Assessment

Distribution: 3×M (01, 02, 04), 1×L (03), 1×S (05) — matches the iteration header and
the team context ("L optimizer-compile issues expected").

- **M3-I2-01 (M):** extend metric + seeded-failure-case tests reusing existing harness
  signals — reasonable M.
- **M3-I2-02 (M):** configured-optimizer factory + one-knob guard test; API-drift care
  justifies M over S — reasonable.
- **M3-I2-03 (L):** the actual GEPA compile; reflective rollouts + reflection-LM calls
  dominate wall-clock. L (1–3 days ≈ 8–24h) is expected and within 8/80. Correct.
- **M3-I2-04 (M):** orchestrating 3 tracks × ≥3 models on the held-out split against an
  existing harness. Compute-heavy but mostly orchestration; sits at the high end of M
  but acceptable.
- **M3-I2-05 (S):** decide + record — reasonable S; see Sizing for the sub-floor note.

Estimates look reasonable; none reads as wildly optimistic or pessimistic.

## Ordering

Dependencies imply a strict sequence 01 → 02 → 03 → 04 → 05, which is correct: each
stage consumes the prior artifact (metric feeds config, config feeds compile, compile
feeds eval, eval feeds selection). Little in-iteration parallelism is available or
warranted — 02 genuinely needs 01's metric to wire, and for a solo dev the sequential
critical path is fine. The multi-edge blocker on M3-I2-04 collapses to just M3-I2-03 in
practice, since M3-I1-04/-05 are Iteration-1 prerequisites already complete before this
iteration starts. No reordering needed.

## Risks

1. **GEPA API drift materializes late.** Mitigated by making M3-I1-01 (drift spike) a
   `Blocked-by` for M3-I2-02, but drift discovered during the compile (M3-I2-03) could
   still force rework of the config/compile pair. Residual, accepted.
2. **Reflection-LM cost/wall-clock dominance.** Haiku/Sonnet `reflection_lm` calls can
   dominate budget; the single-budget-knob discipline (M3-I2-02) is the control. Watch
   the `light|medium|heavy` choice on the first real compile.
3. **Small-model JSON-decode reliability (OQ-004).** GEPA compiles against a small
   Ollama rollout target; decode failures could prevent a floor-meeting candidate
   (M3-I2-03 acceptance). Handled as a deferred, non-blocking watch-item with explicit
   re-raise conditions — correct posture.
4. **GEPA underperforms the RandomSearch floor.** M3-I2-03's acceptance ("≥ floor on
   dev") is a sanity gate (a compiled program worse than random search is broken),
   distinct from the bakeoff's test-set selection vs MIPROv2. If GEPA legitimately loses
   the bakeoff, that is a valid data-driven outcome (OQ-002 Option A/C), not an iteration
   failure — the interplay between the dev-split sanity gate and the test-split selection
   is worth keeping explicit during execution.
5. **Held-out test contamination.** M3-I2-04 is the "first and only" use of the test
   split; the plan explicitly guards it as untouched through Iteration 1. Residual risk
   is process adherence only.
6. **Spectrum-model availability (operational).** The bakeoff needs ≥3 models live
   simultaneously; in this environment Ollama relay fragility is a known operational
   hazard — a soft ops risk, not a plan defect.

## Missing Issues

None material. The metric→config→compile→eval→select chain is complete, and OQ-002
resolution is explicitly carried by M3-I2-05. Test-split protection and per-stratum
reporting live inside M3-I2-04 rather than as separate issues, which is appropriate.
Spectrum-model provisioning is inherited from the M2/M3-I1 harness (Prerequisites) and
correctly not re-issued here.

## OQ Bidirectional Linkage Check

**MANDATORY check — PASS.**

| OQ | Issue reference (issue → OQ) | `blocks-issues` (OQ → issue) | Bidirectional? |
|---|---|---|---|
| OQ-002 | M3-I2-05 "Open Questions" field lists `[[OQ-002-default-optimizer-miprov2-vs-gepa]]` | OQ-002 frontmatter `blocks-issues: [M3-I2-05]` | **yes — verified both directions** |

- Reverse check: OQ-002's only `blocks-issues` entry is M3-I2-05, and M3-I2-05 does
  reference OQ-002. No dangling entries.
- Index consistency: `open-questions/index.md` Active row for OQ-002 shows Blocks =
  "M3-I2-05 · M3" — consistent.
- **OQ-004 (deferred):** `blocks-issues: []`. The iteration references it only as prose
  in M3-I2-03 Notes and the "Deferred / non-blocking watch-item" section — deliberately
  *not* in any issue's "Open Questions" field. This is consistent with `blocks-issues:
  []`; no bidirectional-linkage violation. Correct handling of a non-blocking watch-item.

No mismatches. This dimension does not trigger `needs-revision`.

## Label Compliance

All labels used are present in `labels.md`:

- M3-I2-01: `dspy`, `eval-harness` ✓
- M3-I2-02: `dspy`, `python` ✓
- M3-I2-03: `dspy`, `eval-harness` ✓
- M3-I2-04: `eval-harness`, `testing` ✓
- M3-I2-05: `eval-harness`, `research` ✓

No unknown labels.

## Issue ID Integrity

IDs M3-I2-01, M3-I2-02, M3-I2-03, M3-I2-04, M3-I2-05 — all unique, all conform to the
`M<X>-I<N>-<seq>` format, sequential 01–05. No collisions, no format errors.

## Sizing Assessment

- **Issue count:** 5 (team target for this solo-dev + Claude context is ~4–8/iteration;
  5 is comfortably inside it, above the `<3` hard-signal floor and below the `>10`
  ceiling). No hard signal. The `sizing-rationale:` explicitly asserts "within the 4–8
  per-iteration target" — plausible.
- **Granularity outliers (8/80):**
  - **M3-I2-05 (S, 1–4h):** below the strict PMBOK 8h floor. This is a genuine `<8h`
    hard signal, but it carries a **plausible `sizing-rationale:`** (bounded
    decide-and-record work package; must stay distinct from the M3-I2-04 measurement to
    preserve the "measure vs decide" seam; consistent with M1-I1). Justified → does not
    trigger `needs-revision`.
  - **M3-I2-01 / -02 / -04 (M, 4–8h):** the lower half of the M band dips below the 8h
    PMBOK floor. The `sizing-rationale:` addresses only the S issue as sub-floor and is
    silent on the M band. Because the M band tops out *at* the 8h floor and the
    compressed T-shirt scale is deliberately initiative-consistent, this is a **soft
    observation, not a hard signal** — see Recommendation 1.
  - No issue exceeds the 80h ceiling (L ≈ 8–24h).
  - Every issue is estimated — no INVEST Estimable violation.
- **Vertical slicing:** PASS. Iteration name/goal describes an outcome (a *running* GEPA
  evolutionary track plus a *data-selected* winning optimizer on held-out test), not an
  architectural layer. The internal metric/config/compile/eval/select staging is a
  single vertical pipeline that terminates in a shippable decision (M3-I2-05 resolves
  OQ-002 and feeds the Iteration-3 bake), not a horizontal "metric layer / optimizer
  layer" split. The `sizing-rationale:` explicitly and correctly makes this argument.
- **Noun test:** PASS. All five names denote outcomes/artifacts (feedback-metric,
  optimizer configuration, compiled routing program, bakeoff evaluation, selection +
  comparison record) — none is a bare verb phrase.
- **`sizing-rationale:` entries present:** one iteration-level frontmatter rationale
  covering (a) issue count within 4–8 — **plausible**; (b) the S issue sub-floor —
  **plausible**; (c) the L issue within 8/80 — **plausible**; (d) the vertical slice —
  **plausible**. Gap: it does not address the M-band lower-bound relative to the 8h floor
  (**minor — soft**).

No Section 1 hard signal fires without a plausible rationale. Sizing does not trigger
`needs-revision`.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** YES — a rich "Documentation references consulted
  during planning" block (6 references) plus a "Proposal anchors" block (4 references),
  all pinned to `@4290f3e9`.
- **Reference inventory:** ~14 distinct references across preamble, proposal-anchors, and
  per-issue Notes. **12 anchored** (full `<host>:<group>/<repo>@<sha>:<path>` form, most
  with line ranges); **2 unanchored** (bare intra-initiative relative paths — see below).
- **Unanchored references requiring revision:** none *require* revision. Two soft
  unanchored refs noted:
  - M3-I2-05 Notes cites the OQ-002 file as bare `open-questions/OQ-002-default-optimizer-miprov2-vs-gepa.md`
    (no SHA). This is a living sibling planning doc (bidirectional OQ link), where a
    relative path is the correct convention, and the *same* OQ is redundantly anchored in
    the preamble (L39) with a SHA. Not a "MUST use"/"established convention" binding
    citation → does not trip the `pass-with-concerns` unanchored-reference clause.
  - The "Deferred / non-blocking watch-item" section cites
    `open-questions/deferred/OQ-004-...md` as a bare relative path — same disposition
    (living sibling doc, conventional relative ref).
- **High-impact spot-check results (verified at `@4290f3e9`):**
  - P5.2 feedback-metric signature + worked adversarial example, L353–L361 → **PASS**
    (matches the metric signature and injection example cited by M3-I2-01 verbatim).
  - P5.2 config notes (decoupled `reflection_lm`, exactly-one budget knob, `pareto`,
    `dspy.GEPA` wrapper-not-standalone), L363–L371 → **PASS** (all four binding claims in
    M3-I2-02 present).
  - P5.3 bakeoff + selection (held-out test, ≥3 models, tie-break param + latency),
    L380–L385 → **PASS**.
  - Success criterion 3 (matches-or-beats on held-out test across ≥3 models + no
    dspy/litellm import in runtime), L513 → **PASS**.
  - GEPA research note path (`.../research-notes/03-gepa-evolutionary-optimizer.md`) →
    **PASS** (exists at `@4290f3e9`).
- **Missing standard references:** none material. The subsystems this iteration touches
  (DSPy optimizers, eval harness / adversarial suite, Anthropic reflection LM) are all
  covered by the proposal + GEPA research note + sizing-heuristics citations. The
  runtime-purity (Mode A) standard belongs to Iteration 3 and is appropriately absent here.

Documentation discipline on this iteration is exemplary — anchored, line-ranged, and
independently verified.

## Recommendations

All recommendations are **optional polish; none blocks execution.**

1. **(Sizing, soft)** Extend the `sizing-rationale:` one clause to acknowledge the three
   M-rated issues (4–8h) at the 8h PMBOK boundary — or confirm they land at ≥8h effective
   once their bundled test-writing is counted — so the rationale covers the full sub-/at-
   floor picture, not only the S issue.
2. **(Dependencies, precision)** Add `M3-I1-05` to M3-I2-03's `Blocked-by` (its acceptance
   gate consumes the RandomSearch dev-split floor score). Already covered at the iteration
   prerequisite level, so this is precision only.
3. **(Doc refs, trivial)** Optionally anchor the two sibling-doc relative paths (the
   OQ-002 file in M3-I2-05 Notes and the OQ-004 file in the watch-item) with `@<sha>`, or
   leave them relative by deliberate living-link convention — either is defensible; note
   the choice.
4. **(Risk hygiene, optional)** In M3-I2-03, add one sentence clarifying that failing the
   dev-split floor gate is a *broken-compile* signal, whereas losing the test-split
   bakeoff to MIPROv2 is a *valid data-driven* OQ-002 outcome — so the two bars are not
   conflated during execution.

**Disposition:** `pass-with-concerns`. No revision required; the author may proceed to
execute Iteration 2 as written, folding in the above at convenience.
