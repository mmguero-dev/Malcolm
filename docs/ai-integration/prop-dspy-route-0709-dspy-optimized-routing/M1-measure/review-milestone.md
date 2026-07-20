---
title: "Milestone Review: M1 — measure"
type: note
permalink: prop-dspy-route-0709/planning/m1-measure/review-milestone
tags: [planning-review, milestone-review, milestone-1]
---

# Milestone Review: M1 — measure

**Reviewed:** 2026-07-09
**Verdict:** needs-iteration-revision

## Summary

**Plan quality is sound; the verdict is forced by the mandatory OQ gate alone — not by any plan defect.** On the merits, M1 is a well-constructed milestone: three cleanly-bounded iterations (data → gates → hardening+telemetry), 16 outcome-named issues, balanced child counts (6/5/5), a coherent cross-iteration DAG with reciprocal edges, 100%-rule coverage of the milestone goal with no cross-iteration gap or overlap, and three plausible `sizing-rationale:` entries that legitimately engage the § 3 escape hatch for the initiative-wide sub-8h convention. All three iterations hold a current verdict of `pass-with-concerns`, and every residual concern is soft/non-blocking. If OQ status were the only question, this milestone would sit at `ready`-class quality.

**However, dimension 6 (mandatory OQ gate) blocks a `ready`/`ready-with-override` verdict.** Two OQs whose `blocks-milestones` includes M1 — **OQ-001** (corpus authorship model) and **OQ-003** (telemetry index coupling) — are both `status: open`, and **no `risk-acceptance-log.md` exists**, so there is no override. Per the gate, the verdict MUST be `needs-iteration-revision` or higher. It is `needs-iteration-revision` (not `needs-restructuring` — iteration boundaries are correct). The revision this verdict requires is narrow and specific: **resolve OQ-001 and OQ-003, or record a valid risk-acceptance override**, after which the milestone flips to `ready` (resolved) or `ready-with-override` (open-but-overridden). It does **not** require reworking the iteration plans.

## Goal Coverage Analysis

The milestone goal decomposes into six deliverable strands. Every strand maps onto a concrete issue set, and the three iteration goals together cover the milestone goal (100%-rule holds):

| Goal strand | Iteration(s) | Issues |
|---|---|---|
| Versioned ≥200-example stratified corpus (40/40/20) | I1 | M1-I1-01 (schema/loader), M1-I1-02 (taxonomy), M1-I1-03 (core corpus), M1-I1-06 (integrity gate) |
| Param-content scoring | I1 | M1-I1-05 (`param_score`) |
| Adversarial ASR/false-abstain suite | I1 (data) → I2 (gate) | M1-I1-04 (adversarial-`unknown` stratum) → M1-I2-04 (both-sided gate) |
| CI floor gate extending ADR-007 P7.1 | I2 | M1-I2-01 (runner), M1-I2-03 (baseline+FLOOR), M1-I2-02 (accuracy gate), M1-I2-05 (CI wiring) |
| `safety_disabled` fix (+ 2 audit-reframed defects) | I3 | M1-I3-01 (real fix), M1-I3-02 (Patch-15 regression), ~~M1-I3-03 (async guard)~~ **— obsolete 2026-07-20; defect confirmed real and fixed in `prop-langgraph-0513/M4-I1`** |
| Routing telemetry into OpenSearch | I3 | M1-I3-04 (schema/index), M1-I3-05 (emission) |

No critical goal gap. The soft coverage seams already surfaced in the iteration reviews persist and remain non-blocking: (a) whether `benchmark_models.py` is actually refactored to *consume* the file-backed corpus (implicit inside M1-I1-01); (b) the "versioned" property's provenance/bump documentation (no explicit owner); (c) an explicit demonstration of success-criterion-1 (a planted prompt regression turning the gate red); (d) a committed adversarial ASR/false-abstain **budget** artifact analogous to M1-I2-03's FLOOR; (e) "visible in **Dashboards**" (SC-6) possibly needing an index-pattern/visualization object beyond `_bulk` write; and (f) whether M1-I3-04's "schema" includes registering an OpenSearch index template/mapping. All are scope-note-resolvable, not new issues.

## Iteration Sequencing

Declared order — **I1 → I2 → I3** — is correct on the hard dependencies and is the natural solo-dev lane. I2 is genuinely gated on I1 (it scores the I1 corpus with the I1 scorer). I3, by contrast, is **substantially parallelizable**:

- **I3 Track A** (M1-I3-01/02/03 — hermetic tests + one hermetic fix) has *zero* dependency on I1 or I2. The `safety_disabled` fix (M1-I3-01) is "the one genuinely-open routing defect"; there is a real argument for **front-loading it** rather than deferring it to last.
- **I3 Track B** (M1-I3-04/05 — telemetry) depends only on OQ-003, not on I1/I2.

So I3 could run concurrently with I1/I2 (its I1 prerequisite is explicitly *recommended, non-hard* — the corpus merely lets the `safety_disabled` fix be regression-checked). For a single executor this is latent rather than exploitable parallelism, and the linear order is defensible, but the plan should acknowledge that I3 is not truly downstream of I2. No sequencing defect.

## Cross-Iteration Dependencies

Three hard cross-iteration edges, all captured and reciprocal:

```
        I1 (corpus + scorer)                         I3 (hardening + telemetry)
   ┌──────────┬───────────────┐                  Track A: I3-01,-02,-03  (independent)
   │          │               │                  Track B: OQ-003 → I3-04 → I3-05
 I1-03      I1-04           I1-05
   │          │               │
   └──►I2-01◄─┼───────────────┘       (I2-01 blocked-by I1-03, I1-05)
        │     └──►I2-04                (I2-04 blocked-by I1-04)
      I2-01 → {I2-02, I2-03, I2-04} → I2-05
```

- `M1-I1-03 → M1-I2-01` and `M1-I1-05 → M1-I2-01` (core corpus + shared scorer feed the scoring runner) — reciprocal with I2-01's `blocked-by`. ✓
- `M1-I1-04 → M1-I2-04` (adversarial stratum feeds the adversarial gate) — reciprocal with I2-04's `blocked-by`. ✓
- Soft `I1 → I3` (recommended, non-hard) — correctly modeled as non-blocking.

No hidden dependencies of concern. Two worth a one-line flag, neither a defect:
1. **Scorer-signature coupling (I1 → I2 → M2/M3).** `M1-I1-05`'s `param_score` is consumed by I2's runner *and* becomes the M2/M3 `route_metric` base. Its public signature is a cross-iteration/cross-milestone interface, but no issue yet freezes it (I1-review Rec 6). Flag under Integration Points.
2. **Baseline vs `safety_disabled` fix.** M1-I2-03 commits a baseline over the `safety_single` path; M1-I3-01 fixes the disjoint `safety_disabled` path. They do not collide (default routing uses `safety_single`), so no edge is missing — but if I3-01 landed *before* the I2 baseline, confirm it leaves the `safety_single` baseline untouched. Verify-in-execution, not a plan change.

## Iteration Review Summary

All three iterations currently sit at **`pass-with-concerns`**. Iterations 2 and 3 each have a superseded `-r1.md` (Round 1, `needs-revision`) whose sole blocker — a Section-1 sub-8h granularity signal with **no** `sizing-rationale:` — was remedied by adding the frontmatter rationale; their current Round-2 reviews judge that rationale plausible and clear the block.

- **Iteration 1 — Eval Corpus and Scoring (Round 1, pass-with-concerns).** Concerns: (1) sub-8h estimates with no `sizing-rationale:`, (2) unanchored `path:line` code refs, plus recommendations (front-load OQ-001, freeze scorer signature, make M1-I1-06's stratum-balance tolerance concrete, make CLI-consumption explicit, own corpus versioning). **Status note:** the I1 file has since been edited to **add** the `sizing-rationale:` (Rec 1 — the file's mtime post-dates the review), but **I1 was not re-reviewed** (unlike I2/I3, which got Round-2 passes after their rationale additions). I evaluate the now-present I1 rationale directly under Sizing Assessment (disposition: plausible). Outstanding non-blocking items: doc-anchoring, scorer-signature freeze, tolerance quantification, CLI-consumption/versioning scope notes.
- **Iteration 2 — CI Floor Gate and Adversarial Suite (Round 2, pass-with-concerns).** Round-1 blocker (missing rationale) **resolved**. Outstanding non-blocking: anchor `safety.py:613`/`:125` and expand three ellipsis-abbreviated proposal refs; add a regression-demonstration acceptance step (SC-1/L511); commit/calibrate the adversarial ASR/false-abstain budgets (parallel to the FLOOR); normalize the `M` label range (6–8h vs 4–6h); confirm a `live_llm` CI lane exists before trusting M1-I2-05's 4–6h.
- **Iteration 3 — Hardening and Telemetry (Round 2, pass-with-concerns).** Round-1 blocker (missing rationale) **resolved**. Outstanding non-blocking: **M1-I3-04 pre-decides OQ-003's outcome** (bakes in Option A `malcolm-ai-telemetry-*` though OQ-003 is open with three live options — reword to be conditional on the resolution); pin Dashboards + index-template/mapping scope; bound M1-I3-03's contingency fix to a follow-on; anchor the bare code paths; cosmetic ⅓-cap softening; add `blocked` label to M1-I3-05.

**Net:** every concern across the three reviews is soft/non-blocking and addressable via in-place scope notes or doc-anchoring. None is a plan defect that this milestone review must escalate. The one item that is more than cosmetic — M1-I3-04 presupposing OQ-003 — is itself downstream of the OQ gate and resolves naturally when OQ-003 is decided.

## Cumulative Effort Assessment

Per-iteration granular sums: I1 ≈26h, I2 ≈25h, I3 ≈21h → **≈72h (~9 working days)** for the milestone. This matches the milestone-index effort-reconciliation row (M1 granular ≈72h/~9d vs the proposal's compressed ~4–6d for P1+P2), whose delta drivers are corpus authoring (M1-I1-03) and live-LLM CI work — recorded there as a `pass-with-concerns`-class note, not a blocker, with a plan to recalibrate after M1-I1 executes (the first real datapoint). I concur: the granular figure is the more honest post-decomposition estimate.

For a solo dev + Claude, ~9 working days (~2 calendar weeks at the stated single-milestone concurrency) is realistic for the scope. No deadline is stated to breach. The estimate's real tail risks — all flagged in the iteration reviews — are: **M1-I1-03** (corpus authoring at ~2 min/example is achievable only with heavy Claude-assisted generation + curation, and balloons if OQ-001 resolves to Option B / analyst-sourced); **M1-I2-03 / M1-I2-05** (FLOOR calibration variance and live-LLM CI provisioning — the highest-variance items); and ~~**M1-I3-03** (an unbounded async-fix contingency inside an S estimate)~~ — **this tail risk is RETIRED as of 2026-07-20: the async defect was confirmed real and FIXED in the sibling `prop-langgraph-0513/M4-I1` (`ecbddbef` + `581ac14f`, live-verified), so M1-I3-03 carries no contingency and is obsolete; see the closure banner on the issue itself.** OQ-001's resolution is the dominant schedule lever: an Option-B shift is the single change that could materially move the ~9d figure.

## Open-Question Blocking Status

**MANDATORY GATE — this section forces the verdict.** Two OQs list M1 in `blocks-milestones`; both are `open`; `risk-acceptance-log.md` **does not exist** at `M1-measure/risk-acceptance-log.md`, so neither has an override.

| OQ | Status | `blocks-milestones` | `blocks-issues` (touched) | Override present? | Disposition |
|---|---|---|---|---|---|
| **OQ-001** — corpus authorship model (internal / analyst-sourced / mixed) | `open` | `[M1]` | M1-I1-02, M1-I1-03 (Iteration 1) | **No** (no `risk-acceptance-log.md`) | **BLOCKS `ready`.** Verdict forced to ≥ `needs-iteration-revision`. |
| **OQ-003** — telemetry index coupling (shared A2-aligned / isolated / isolated-with-alias) | `open` | `[M1]` | M1-I3-04, M1-I3-05 (Iteration 3) | **No** (no `risk-acceptance-log.md`) | **BLOCKS `ready`.** Verdict forced to ≥ `needs-iteration-revision`. |

Bidirectional linkage is intact for both (verified against the OQ index and the iteration files): OQ-001 ↔ {M1-I1-02, M1-I1-03}; OQ-003 ↔ {M1-I3-04, M1-I3-05}. Both deciders are `rcooley`, and `tracker-config.md` names `rcooley` as the authorized override decider — so either resolution path (decide the OQ, or record an override) is available to the project lead.

Per the dimension-6 rule ("`open`/`investigating` AND no `risk-acceptance-log.md` entry → verdict MUST be `needs-iteration-revision` or higher"), the milestone **cannot** be `ready` or `ready-with-override` in its current state. It is not `needs-restructuring` (boundaries are correct), so it lands at **`needs-iteration-revision`**. Clearing the gate requires one of, per OQ:

- **Resolve** OQ-001 / OQ-003 (record the decision, flip status to `resolved`) → milestone can move to `ready`; or
- **Record a valid risk-acceptance override** in a newly-created `M1-measure/risk-acceptance-log.md` by the authorized decider (`rcooley`) → milestone can move to `ready-with-override`.

OQ-004/OQ-002/OQ-005 do not block M1 (OQ-004 deferred; OQ-002→M3; OQ-005→M2) and are correctly out of scope here.

## Integration Points

M1 is the initiative's foundation; downstream milestones consume its artifacts (milestone-index cross-milestone table: M1 → M2, M1 → M2/M3):

- **Shared scorer → M2/M3 `route_metric` (well-defined interface, not yet frozen).** `M1-I1-05`'s `param_score` is the base metric for MIPROv2/GEPA fitness (proposal P4.2: "the metric is the *same* scorer as P1.3"). The handoff is clear in intent but **underspecified as a contract** — no issue freezes the public signature/return shape, so downstream churn is possible. Recommend adding a signature-freeze acceptance note to M1-I1-05 (I1-review Rec 6). This is the single most load-bearing M1→M2/M3 interface.
- **Held-out test split → M2/M3 fitness surface (well-defined).** The 40/40/20 split with a disjoint, untouched test split (guarded by M1-I1-06) is the measurement surface for the M2/M3 bakeoff. Interface is explicit and gated.
- **CI floor gate → M2/M3 acceptance (well-defined).** The committed baseline + FLOOR (M1-I2-03) and the merge-gate job (M1-I2-05) extend (not replace) the ADR-007 P7.1 gate that M3's artifact-bake (P6) is gated by. Clean.
- **Sampling reproducibility ← M2/P3.1 (well-flagged, non-blocking).** M1's gate relies on best-effort `temp≈0 + seed` + N-run-median tolerance; true `temperature`/`seed` reproducibility is *hardened* by M2/P3.1. The Prerequisites note correctly keeps M1 from depending on M2.
- **Telemetry index → roadmap A2 `malcolm-ai-telemetry-*` (UNDERSPECIFIED — this *is* OQ-003).** M1-I3-04/05's target index is the exact coupling OQ-003 must settle before the first document lands (the `malcolm_ai_threads-*`→`malcolm_ai_checkpoints-*` rename is the cited precedent hazard). Underspecified by design pending OQ-003; not a plan defect.
- **`confidence` telemetry field ← M2/P3.2 (well-flagged, non-blocking).** Emitted null/absent until the M2 confidence/abstention signal exists; documented.

Only one integration interface is underspecified *and* fixable within M1 today — the scorer-signature freeze. The telemetry-index interface is underspecified only because OQ-003 is open (it resolves with the gate).

## Sizing Assessment

- **Iteration count:** **3** (target 2–5). **PASS.**
- **Implied time-span:** ≈72h cumulative ≈ ~9 working days ≈ **~2 calendar weeks** solo (concurrency = 1). Well under the warn threshold (> 12 weeks) and the split threshold (> 26 weeks). **PASS.**
- **Child-count balance across iterations:** I1 = 6, I2 = 5, I3 = 5. Even; no severe imbalance. **PASS.**
- **100% rule at iteration boundary:** **PASS — no gaps, no overlaps.** The three iteration goals partition the milestone goal cleanly (data → gates → hardening+telemetry). The adversarial work spanning I1 (author the ground-truth stratum) and I2 (build the gate that scores it) is a producer/consumer **seam**, not an overlap; likewise param-scoring (I1 authors the scorer, I2 consumes it in the runner). The only overlap flagged anywhere is intra-I2 (I2-02 `assert` vs I2-03 baseline-diff description), resolvable with a one-line ownership note — not a cross-iteration scope-leak.
- **`sizing-rationale:` dispositions:**
  - **I1 frontmatter** — **PLAUSIBLE.** Now present (added post-Round-1 per that review's Rec 1; not re-reviewed at iteration level, evaluated here). Same structure as I2/I3: names the sub-8h violation, invokes § 3 explicitly, grounds it in the initiative-wide convention (M3-I1 + sibling prop-langgraph-0513), argues outcome-based decomposition across the loader/stratification/corpus/adversarial/scorer/validation seams, and checks the arithmetic (≈26h ≈ one 8/80 package; max issue 8h ≤ ⅓-capacity ≈8.7h). Corroborated and internally consistent.
  - **I2 frontmatter** — **PLAUSIBLE.** Round-2-reviewed and accepted; ≈25h, largest issue (I2-01) tops at 8h ≤ ⅓-cap ≈8.3h; convention corroborated by M3-I1.
  - **I3 frontmatter** — **PLAUSIBLE**, with one soft overstatement: it claims "no issue exceeds the ⅓-iteration-capacity cap," but M1-I3-01's M *ceiling* (8h) nudges just over ⅓ of ≈21h (≈7h); holds on the point/midpoint estimate. Cosmetic; does not undermine plausibility.
  - **Issue-level:** none present, and none required — no issue exceeds the 80h upper bound, so the sub-8h floor is handled at the iteration level.

  No missing-but-required and no implausible rationales → the sizing dimension does **not** push the verdict toward `needs-iteration-revision`. The sub-8h convention is a deliberate, documented, solo-dev+Claude scale choice, consistent with the whole initiative, and correctly escape-hatched.

## Documentation References Coverage (v1.1+)

- **Aggregate reference count across iterations:** substantial — I1 ~12 occurrences (~4 distinct unanchored), I2 ~13 tokens/~8 distinct (2 unanchored code locators + 3 ellipsis-abbreviated proposal refs), I3 ~14 distinct (8 SHA-anchored proposal refs, 4 bare in-repo code paths, 2 commit-only patch refs). Each iteration carries a "form-at-time-of-reference" preamble.
- **SOP version recorded in `tracker-config.md`:** **1.3** — **matches** the current SOP (CHANGELOG latest entry `[1.3]`, 2026-05-05). Documentation-hygiene: pass. (Aside: the reviewer/sizing-heuristics artifact files carry `version: 1.1` in their own frontmatter, a pre-existing SOP-package labeling artifact independent of this plan; the plan's `sop-version` correctly tracks the CHANGELOG's package version, so no plan-side action.)
- **Subsystems touched without anchored doc reference:** none load-bearing. The governing standards **are** anchored — ADR-007 P7.1 gate (`@4290f3e9:docs/adr/007-langgraph-orchestrator.md:L354`) and the proposal (SHA-pinned throughout). The only candidate is a possible in-repo OpenSearch index-template/ILM/mapping convention for M1-I3-04; the I3 review's read (cite it *if it exists*, else N/A) is correct — not a systematic standard gap.
- **Cross-iteration SHA consistency:** **consistent** — all three iterations pin the proposal at `@4290f3e9`. The only divergence is *iteration-vs-OQ*: the OQ files pin the same proposal at `@0f50ef8d` (an earlier same-day commit). Both SHAs exist and resolve; form-at-time-of-reference legitimately allows this. Harmless; worth a one-line reconciliation note if a single canonical anchor is preferred.
- **Systematic pattern (milestone-level signal):** the **bare `path:line` code locators without a SHA prefix recur across all three iterations** (`benchmark_models.py:86/:432`, `safety.py:125/:613/:811,949`, `graph.py:186-200`, `tracing.py`), plus ellipsis-abbreviated proposal refs. This *is* systematic — but every one is a **work-target locator** (code about to be edited), not a "MUST-use / established-convention" invocation, and no load-bearing standard is left uncited. Per dimension 13 ("push toward `needs-iteration-revision` only if a load-bearing standard is uncited; otherwise record as a recommendation"), this is a **recommendation**, not a verdict driver. The irony noted in every iteration review stands: these are precisely the lines that will drift as the code is edited, so SHA-anchoring (`@4290f3e9` resolves for all) is worth the small effort.
- **Verdict:** **concerns** (systematic-but-soft code-locator anchoring gap; no systematic *standard* gap).

## Recommendations

Ordered: the first is the sole verdict-clearing item; the rest are non-blocking quality improvements carried from the iteration reviews.

1. **(GATE — clears the verdict) Resolve or override both blocking OQs.** For **OQ-001** and **OQ-003** (deciders = `rcooley`), either (a) record the decision and flip status to `resolved`, or (b) create `M1-measure/risk-acceptance-log.md` and record a valid risk-acceptance override by the authorized decider. Doing so moves M1 to `ready` (resolved) or `ready-with-override` (open-but-overridden). Front-load **OQ-001** in particular — it sits on the critical path to M1-I1-02 → M1-I1-03 (the load-bearing corpus) and its Option-B branch is the milestone's dominant schedule risk.
2. **(Interface — do before M2 starts) Freeze the shared scorer signature.** Add an acceptance note to **M1-I1-05** freezing `param_score`'s public inputs/return shape/partial-credit semantics — it becomes the M2/M3 `route_metric` base, and an unstable signature propagates rework downstream.
3. **(De-presuppose OQ-003) Make M1-I3-04 conditional.** Reword M1-I3-04 so the index pattern aligns to *whichever* option OQ-003 selects (A shared / B isolated / C isolated-with-alias) rather than baking in Option A's `malcolm-ai-telemetry-*`.
4. **(Doc anchoring — systematic) SHA-anchor the recurring bare code locators** across I1/I2/I3 (`benchmark_models.py:86/:432`, `safety.py:125/:613/:811,949`, `graph.py:186-200`, `tracing.py`, the legacy `llm/safety.py` ref) and expand the ellipsis-abbreviated proposal refs to the full `github.inl.gov:SMART/malcolm@4290f3e9:…` form. Optionally reconcile the iteration `@4290f3e9` vs OQ `@0f50ef8d` proposal pins to one canonical anchor.
5. **(Close soft coverage seams via scope notes, not new issues):** make the `benchmark_models.py` corpus-consumption refactor explicit in M1-I1-01; assign corpus versioning/provenance ownership (a subsection of M1-I1-02's guideline); add a planted-regression demonstration acceptance step to M1-I2-02 or M1-I2-05 (SC-1/L511); commit/calibrate the adversarial ASR/false-abstain budgets alongside M1-I2-04 (parallel to M1-I2-03's FLOOR); and pin M1-I3-04/05's Dashboards index-pattern + index-template/mapping scope (SC-6).
6. **(Determinism & bounds):** fix concrete per-stratum target counts + an explicit balance tolerance in M1-I1-02 for M1-I1-06 to consume verbatim; ~~bound M1-I3-03's contingency async-fix to a spun-out follow-on rather than absorbing unbounded work into an S issue~~ — **MOOT as of 2026-07-20: the contingency fired, and it was in fact spun out exactly as recommended — into the sibling `prop-langgraph-0513/M4-I1`, where it landed as `ecbddbef` + `581ac14f` (live-verified). M1-I3-03 itself is obsolete**; and confirm a `live_llm` CI lane exists before trusting M1-I2-05's 4–6h estimate.
7. **(Cosmetic):** re-review Iteration 1 at Round 2 to formally bless its now-present `sizing-rationale:` (currently only the Round-1 review exists, and it still reads "missing"); soften I3's ⅓-cap claim to "no issue's point estimate exceeds …"; normalize I2's `M` label range (6–8h vs 4–6h); add the `blocked` label to M1-I3-05; and add a one-line intra-I2 note on whether M1-I2-02 or M1-I2-03 owns the baseline-diff/report output.

---

**Verdict: `needs-iteration-revision`** — driven **solely** by the mandatory OQ gate (OQ-001 and OQ-003 `open`, no risk-acceptance override). Plan quality is otherwise `ready`-class: coverage is complete, sizing rationales are plausible, iteration boundaries are correct, and all iteration-level concerns are soft. Clearing Recommendation 1 (resolve or override both OQs) is the single action that lifts this milestone to `ready` or `ready-with-override`.
