---
title: "Review: Iteration 1 — Eval Corpus and Scoring"
type: note
permalink: prop-dspy-route-0709/planning/m1-measure/review-iteration-1-eval-corpus-and-scoring
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 1 — Eval Corpus and Scoring

**Milestone:** M1 — measure
**Reviewed:** 2026-07-09
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

This is a well-structured, tightly-scoped iteration: six outcome-named issues with a clean single-root dependency fan-out from `M1-I1-01`, correct and reciprocal Blocks/Blocked-by links, valid labels, unique IDs, and a passing OQ bidirectional-linkage check. Goal coverage is essentially complete and the anchored proposal references I spot-checked all resolve. Two non-blocking concerns hold it back from a clean `pass`: (1) every issue is estimated below the 8h PMBOK floor with no `sizing-rationale:` frontmatter line documenting the solo-dev+AI hour calibration, and (2) several load-bearing source-code references ("replace *this* line") are unanchored (bare `path:line`, no SHA), which is fragile precisely because those line numbers will drift as the code is edited.

## Goal Coverage

Iteration goal (as scoped in the file): a versioned, labeled ≥200-example stratified corpus (`expected_tool` **and** `expected_params`, adversarial-`unknown` stratum, 40/40/20 split) committed under `api/project/ai/tests/eval/corpus/*.jsonl`, plus a field/value-aware param-content scorer, both loadable/queryable by the CLI and the pytest harness.

Coverage maps cleanly onto the issue set:
- Schema + JSONL loader + query API → **M1-I1-01**
- Stratification taxonomy + labeling guideline → **M1-I1-02**
- Core ≥200-example corpus with params + 40/40/20 split → **M1-I1-03**
- Adversarial-`unknown` stratum → **M1-I1-04**
- Param-content scorer (`param_score`) → **M1-I1-05**
- "Loadable/queryable" acceptance (hermetic validation pytest) → **M1-I1-06**

No critical gap. Two soft coverage seams worth naming (neither blocking, see Missing Issues):
1. **CLI consumption vs. API availability.** The goal says loadable/queryable "by the CLI and the pytest harness." `M1-I1-01` delivers an importable `load_corpus()`/query API and `M1-I1-06` proves loadability via pytest — so the *contract* is covered. Whether `benchmark_models.py` is actually refactored to *consume* the file-backed corpus (replacing inline `BENCHMARK_QUERIES` usage at its call sites) is left implicit inside `M1-I1-01`. That is acceptable as-scoped, but the plan should state it explicitly so it isn't silently deferred to Iteration 2.
2. **"Versioned" as an artifact property.** The goal's "versioned" adjective implies a schema/version stamp and a documented bump/provenance process; the schema in `M1-I1-01` can carry a version field, but no issue explicitly owns corpus versioning/provenance documentation.

## Issue Quality

Descriptions are consistently detailed, each ties back to a proposal target (P1.1 / P1.3), and each carries anchored proposal references — a high bar overall. Points that could be sharpened before execution:

- **M1-I1-06 — undefined tolerance.** "stratum balance within tolerance across category × surface" leaves the tolerance unquantified. Because this is a committed gate, an unspecified tolerance risks either a subjective/flaky assertion or per-run bikeshedding. The concrete numbers (target count per stratum + allowed deviation) should be fixed by the taxonomy in `M1-I1-02` and consumed verbatim by `M1-I1-06`.
- **M1-I1-02 — inter-rater agreement in a solo-dev context.** The guideline mandates an "inter-rater-agreement measurement procedure," but with a single author IRA is degenerate until analysts engage. This is correctly tied to OQ-001, yet the issue should say what the procedure degrades to under the internal-seed (Option A/C-seed) path so it isn't a dead requirement.
- **M1-I1-05 — scorer interface stability.** The Notes correctly flag that this scorer is reused as the M2/M3 `route_metric` base. Because downstream milestones depend on its signature, the issue would benefit from an explicit "freeze the public signature" acceptance note (inputs, return shape, partial-credit semantics) to avoid churn later.

Otherwise the issues are implementable by a developer with Claude assistance without material ambiguity.

## Dependency Analysis

Graph (intra-iteration):
- `M1-I1-01` → blocks 02, 03, 04, 05, 06 (root; blocked by none)
- `M1-I1-02` → blocks 03, 04 (blocked by 01)
- `M1-I1-03` → blocked by 01, 02, OQ-001 (blocks cross-iter `M1-I2-01`)
- `M1-I1-04` → blocked by 01, 02 (blocks cross-iter `M1-I2-04`)
- `M1-I1-05` → blocked by 01 (blocks cross-iter `M1-I2-01`)
- `M1-I1-06` → blocked by 01 (blocks none)

Reciprocity checked, all consistent:
- 01→{02,03,04,05,06} each has 01 in Blocked-by ✓
- 02→{03,04} each has 02 in Blocked-by ✓

No circular dependencies (it is a DAG rooted at `M1-I1-01`). Cross-iteration Blocks targets (`M1-I2-01`, `M1-I2-04`) are stated but cannot be reciprocity-checked here (Iteration 2 file not in scope) — flag for the milestone-level pass.

One asymmetry, minor and non-blocking: **`M1-I1-02` lists `OQ-001` in its Open Questions field but not in Blocked-by** (Blocked-by = `M1-I1-01` only), whereas `M1-I1-03` lists `OQ-001` in *both*. The Prerequisites narrative explicitly says OQ-001 blocks both 02 and 03, so the intent is clear and the bidirectional OQ check still passes; but for internal consistency `M1-I1-02` should either add `OQ-001` to Blocked-by (as 03 does) or the two issues should be treated the same way.

## Effort Assessment

Stated total: ≈26h (4×S + 2×M). Per-issue:

| Issue | Est. | Assessment |
|---|---|---|
| M1-I1-01 | S (3–4h) | Slightly optimistic — a schema + loader + query API that must serve *two* consumers and promote `BENCHMARK_QUERIES` is real surface. Borderline OK. |
| M1-I1-02 | S (2–4h) | Reasonable for a taxonomy + guideline doc. |
| M1-I1-03 | M (6–8h) | **Optimistic.** Authoring + labeling ~186 net-new examples (200 minus the 14-query seed), each with a ground-truth `expected_params` dict, stratified, at 6–8h is ≈2 min/example. Plausible *only* with heavy Claude-assisted candidate generation + human curation, which the Notes imply. The real driver is param-adjudication effort, which the estimate under-weights. Ties directly to the OQ-001 risk below. |
| M1-I1-04 | S (3–4h) | Reasonable for the ~40-example adversarial subset. |
| M1-I1-05 | M (4–6h) | Reasonable for a partial-credit field/value scorer. |
| M1-I1-06 | S (2–3h) | Reasonable for a hermetic validation pytest. |

The single estimate I would actively challenge is **M1-I1-03** — and it is exactly the issue OQ-001 can invalidate (an Option-B shift materially changes it). See Sizing Assessment for the separate 8/80-floor observation that applies to all six.

## Ordering

Implied order is sound and offers useful parallelism for a solo-dev+AI lane:

1. **First:** resolve OQ-001 (decider = rcooley) *and* land `M1-I1-01`. OQ-001 sits on the critical path to `M1-I1-02` → `M1-I1-03` (the load-bearing deliverable), so deciding it up front — before or in parallel with `M1-I1-01` — avoids a mid-iteration stall.
2. **After 01, in parallel:** `M1-I1-05` (scorer), `M1-I1-06` (validation, TDD-style — "fails informatively until the corpus is filled"), and `M1-I1-02` (taxonomy).
3. **After 02, in parallel:** `M1-I1-03` (core corpus) and `M1-I1-04` (adversarial stratum).

No ordering defect. The only ordering-adjacent risk is treating OQ-001 as a late gate; it should be front-loaded.

## Risks

1. **OQ-001 unresolved / Option-B shift (highest).** `M1-I1-03`'s M(6–8h) assumes the mixed internal-seed leaning. An analyst-sourced choice adds sourcing, PII scrubbing, and scheduling surface that is not currently budgeted, and would balloon the estimate. This is correctly modeled as a hard block, but it is the iteration's dominant schedule risk.
2. **`expected_params` ground-truth adjudication.** Param-level ground truth on ambiguous queries is the corpus's central *validity* risk — label noise here silently biases every downstream score (CI floor, MIPROv2/GEPA fitness). The labeling guideline (`M1-I1-02`) must pin adjudication rules concretely.
3. **Undefined stratum-balance tolerance** (see Issue Quality) → risk of a subjective/flaky `M1-I1-06` gate.
4. **Seed-set / split contamination.** Preserving the original 14-query seed "inside the corpus" while keeping the test split held-out requires specifying *which* split the seed lands in; seed queries scattered across splits could break the ADR-007 P7.1 baseline comparability the plan is trying to protect.
5. **Shared-scorer interface churn.** `M1-I1-05` is reused as the M2/M3 `route_metric`; an unstable signature propagates rework downstream (mitigate by freezing the signature now).
6. **Effort optimism on `M1-I1-03`** (see Effort Assessment).

## Missing Issues

None that create a critical goal gap. Candidates worth folding in as explicit scope (or explicitly deferring):
- **CLI wiring** — an explicit acceptance line in `M1-I1-01` (or a small sibling) that `benchmark_models.py` is refactored to consume `load_corpus()` at its call sites, so "queryable by the CLI" is proven, not just importable.
- **Corpus versioning/provenance doc** — owns the "versioned" property: schema-version field, changelog/bump process, and example provenance. Could be a subsection of `M1-I1-02`'s guideline rather than a new issue.
- **Regression sweep for existing consumers** — if `BENCHMARK_QUERIES` (`benchmark_models.py:86`) or `has_params` (`:432`) is referenced anywhere beyond `benchmark_models.py`, replacing them needs a call-site sweep; worth a one-line check in `M1-I1-01`/`M1-I1-05`.

## OQ Bidirectional Linkage Check

**PASS.** No mismatches.

| OQ | OQ `blocks-issues` | Issue Open-Questions field | Reciprocal? |
|---|---|---|---|
| OQ-001 | `[M1-I1-02, M1-I1-03]` | M1-I1-02: `OQ-001` ✓ | ✓ |
| OQ-001 | `[M1-I1-02, M1-I1-03]` | M1-I1-03: `OQ-001` ✓ | ✓ |

- Every issue that names an OQ (02, 03) is listed in that OQ's `blocks-issues`, and every issue in OQ-001's `blocks-issues` (02, 03) names OQ-001. Confirmed.
- Issues 01, 04, 05, 06 declare `Open Questions: none` — no dangling OQ reference.
- OQ index "Blocks" column for OQ-001 (`M1-I1-02, M1-I1-03 · M1`) is consistent with the OQ file frontmatter and both issues.
- Other active OQs (OQ-002/003/005) block issues in M2/M3 and other M1 iterations, not this iteration's issues — out of scope, correctly not referenced here.

(Note: the Blocked-by asymmetry on `M1-I1-02` noted under Dependency Analysis is a *dependency-field* nit, not an OQ-linkage failure — the OQ ↔ Open-Questions-field linkage is fully reciprocal.)

## Label Compliance

**PASS.** All labels used resolve in `labels.md`:
- Generic: `research`, `documentation`, `security`, `blocked` ✓
- Initiative-specific: `python`, `eval-harness`, `testing` ✓

`blocked` on `M1-I1-03` is appropriate (it is hard-blocked by OQ-001). No unknown labels.

## Issue ID Integrity

**PASS.** IDs `M1-I1-01` … `M1-I1-06` are unique, sequential, and conform to `M<X>-I<N>-<seq>`. No collisions, no format errors.

## Sizing Assessment

- **Issue count:** 6 (target 1–1.5× team, or 6–10 absent team sizing; effective solo-dev+AI target 4–8). **In range — PASS.**
- **Granularity outliers (8/80):** **All six issues estimated below the 8h floor** (upper bounds: 01=4h, 02=4h, 03=8h [at the boundary], 04=4h, 05=6h, 06=3h). Under a literal PMBOK 8/80 reading these are merge candidates, and **no `sizing-rationale:` line is present**. However: (a) every issue *is* estimated (no INVEST Estimable violation); (b) no issue exceeds ⅓ of iteration capacity (⅓ × 26h ≈ 8.7h; max is 03 at 8h); and (c) the issues are genuinely distinct, valuable, independently-testable *outcomes* — merging any pair would blur the OQ-001 block boundary (which lands precisely on 02/03), collapse the clean dependency fan-out, and reduce checkpointability. The 8h-merge remedy exists to eliminate admin-overhead micro-tasks; these are substantive deliverables, not admin tasks. The sub-8h hours reflect a systematic solo-dev + Claude-assisted velocity calibration (the whole iteration is ~26h across 6 issues, and the project's own S/M T-shirt scale tops at 8h) — the same calibration under which the effective issue-per-iteration target is 4–8. **Disposition: Section-1 soft-warn**, consistent with dimension-15's own characterization of "a missing `sizing-rationale:` on a Section 1 outlier" as "soft warn → revise if feasible," and with the heuristics doc's standing that "no target is a hard block." The correct remedy is **not** to merge but to add the escape-hatch line (see Recommendations).
- **Vertical slicing:** **PASS.** "Eval Corpus and Scoring" names two tightly-coupled outcomes (the corpus and the scorer that grades against its `expected_params`), not an architectural layer. The bundling is justified — both are M1's foundational data artifacts consumed together by Iteration 2.
- **Noun test:** **PASS.** All six names denote outcomes/artifacts (schema+loader, taxonomy+guideline, corpus, stratum, scorer, validation). No verb-named non-spike issues.
- **`sizing-rationale:` entries present:** **None** — `missing-but-required` for the sub-8h estimates (the one formal gap; substantively a plausible rationale exists but is un-transcribed). Recommend an iteration-level entry.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **Yes** — a "Cross-cutting doc references (form-at-time-of-reference)" block with 4 references.
- **Reference inventory:** ~12 reference occurrences across the preamble and per-issue Notes; ~4 *distinct* targets are unanchored, the rest anchored. Anchored proposal references all carry `github.inl.gov:SMART/malcolm@4290f3e9:...` with line ranges.
- **Unanchored references requiring revision (bare `path:line`, no SHA):**
  - Iteration preamble + `M1-I1-01`: `api/project/ai/tests/benchmark_models.py:86` (BENCHMARK_QUERIES)
  - Iteration preamble + `M1-I1-05`: `api/project/ai/tests/benchmark_models.py:432` (has_params)
  - `M1-I1-04`: `api/project/ai/agent/safety.py:125` (_SAFETY_SUFFIX)
  - `M1-I1-03`: "Success criterion 2: `…dspy-optimized-routing-07-09-2026.md:L512`" — abbreviated, missing the `<host>:<group>/<repo>@<sha>:` prefix.
  These are load-bearing "replace/append at *this* exact line" references; their line numbers will drift as the very code they point at is edited, so anchoring them to a SHA (e.g., `@4290f3e9`, matching the proposal anchors) is worth the small effort.
- **High-impact spot-check results (all resolve):**
  - `4290f3e9` exists (commit, 2026-07-09 21:02); proposal `docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md` present at that SHA. **PASS.**
  - Proposal `@4290f3e9:L184-L206` → covers P1.1 (versioned corpus / T1) and P1.3 (param-content scoring / T3). **PASS.**
  - Proposal `@4290f3e9:L151` → the "keep the original 14-query set comparable for the ADR-007 P7.1 baseline" row. **PASS.**
  - Proposal `@4290f3e9:L512` → "Corpus is ≥200 labeled examples … 40/40/20 split" (success criterion 2). **PASS.**
  - `benchmark_models.py:86` → `BENCHMARK_QUERIES` definition. **PASS.** `benchmark_models.py:432` → `has_params = bool(sel.params) …`. **PASS.** `safety.py:125` → `_SAFETY_SUFFIX`. **PASS.**
- **Cross-artifact SHA divergence (observation, not a defect):** the iteration anchors the proposal at `@4290f3e9` while OQ-001 anchors the *same* proposal at `@0f50ef8d` (14:48, an earlier commit the same day). Both resolve; form-at-time-of-reference legitimately allows this. Harmless, but noting it in case a single canonical anchor is preferred.
- **Missing standard references:** none material. The iteration touches eval-harness/security/testing and the adversarial stratum correctly cites `safety.py`; a preamble is present. No obvious documented-standard subsystem is left un-referenced.

## Recommendations

1. **(Sizing — do before execution)** Add a one-line iteration-level `sizing-rationale:` frontmatter entry documenting the solo-dev + Claude-assisted hour calibration — i.e., issues are decomposed by *outcome* (not to hit an 8h floor) and hours are compressed under the AI-assisted lane, so the six sub-8h estimates are intentional, not under-decomposition. This formally engages the §3 escape hatch and stops every future ~4h-issue iteration from tripping the same signal. **Do not merge issues** — merging would degrade the decomposition and blur the OQ-001 boundary.
2. **(Doc refs — revise if feasible)** Anchor the four unanchored source-code/proposal references to a SHA (`benchmark_models.py:86`, `:432`, `safety.py:125`, and the abbreviated `…:L512`), using `@4290f3e9` to match the proposal anchors. These point at code about to be edited, so SHA-anchoring is the whole point.
3. **(Dependency consistency)** In `M1-I1-02`, add `OQ-001` to Blocked-by (mirroring `M1-I1-03`), or otherwise make the two OQ-001-blocked issues represent the block identically.
4. **(De-risk M1-I1-03)** Front-load the OQ-001 decision (it is on the critical path) and, in `M1-I1-03`'s Notes, state the assumed authorship path and a fallback plan if OQ-001 resolves to Option B (analyst-sourced), so the M(6–8h) estimate's assumption is explicit.
5. **(Make M1-I1-06 deterministic)** Fix concrete per-stratum target counts and an explicit balance tolerance in `M1-I1-02`, and have `M1-I1-06` consume those numbers, so the integrity gate is objective rather than "within tolerance."
6. **(Interface stability)** Add an acceptance note to `M1-I1-05` that freezes the shared scorer's public signature/return shape (it becomes the M2/M3 `route_metric` base).
7. **(Close the coverage seams)** Make the `benchmark_models.py` corpus-consumption refactor explicit in `M1-I1-01`, and assign ownership of corpus versioning/provenance documentation (a subsection of `M1-I1-02`'s guideline is sufficient).

None of these are hard-failure triggers: OQ bidirectional linkage passes, IDs are unique, dependencies are acyclic, goal coverage has no critical gap, and no sizing hard signal fires that lacks a defensible (if un-transcribed) rationale. The verdict is **pass-with-concerns** — proceed after acknowledging, ideally landing Recommendations 1–3 first.
