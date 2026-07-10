---
title: "Review: Iteration 2 — Confidence and Abstention"
type: note
permalink: prop-dspy-route-0709/planning/m2-tune/review-iteration-2-confidence-and-abstention
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 2 — Confidence and Abstention

**Milestone:** M2 — tune
**Reviewed:** 2026-07-09
**Round:** 2
**Verdict:** pass-with-concerns
**Supersedes:** review-iteration-2-confidence-and-abstention-r1.md (round 1, needs-revision)

## Summary

Round 1's **sole blocking finding** — every issue estimated `< 8h` with no
`sizing-rationale:` — has been remediated exactly as recommended: an
iteration-frontmatter `sizing-rationale:` now legitimizes the compressed
solo-dev + Claude effort scale. I re-ran all 15 dimensions against the current
file (git confirms the only change since the last commit is the 9-line rationale
block; no issue bodies moved) and independently re-verified the rationale's
arithmetic and its cross-reference. The rationale is **plausible**, so the 8/80
violation drops from an automatic `needs-revision` to a soft-warn outlier riding
the § 3 escape hatch. Two non-blocking items carry over from Round 1 unchanged
(two unanchored code references, one backing a MUST-preserve contract); per
dimension #15 these hold the verdict at `pass-with-concerns` rather than clean
`pass`. Nothing blocks execution — this iteration is cleared to proceed.

## Goal Coverage

Unchanged from Round 1 and re-confirmed: the goal decomposes cleanly and every
clause maps to an issue.

- **N-sample self-consistency agreement signal** → M2-I2-01
- **N-budget / latency trade-off** → M2-I2-02
- **calibrated on held-out data** → M2-I2-03 (M1 40/40/20 split)
- **abstain-to-`unknown` / escalate-to-fallback in routing code (not prompting)**
  → M2-I2-04
- **precision/recall on the vague + adversarial strata** → M2-I2-05

Coverage is complete. The two soft gaps noted in Round 1 persist and remain
non-blocking: (1) the goal, the ~22h estimate, and four of five issue titles are
pre-committed to Option A (self-consistency) while OQ-005 is still `open` — a
pure-logprobs (Option B) resolution would collapse M2-I2-02 and rewrite
M2-I2-01 (see Risks); (2) the "not by prompting" constraint is asserted inside
M2-I2-04 but has no dedicated verification deliverable. Neither is a coverage gap.

## Issue Quality

Re-confirmed above the bar for solo-dev + Claude execution. Each issue names a
concrete decision point, cites the governing proposal section, and states its
deliverable (score emission, selected N, calibration curve, routing behavior,
precision/recall report). M2-I2-01 correctly defers the N value to M2-I2-02. No
issue is ambiguous enough to block implementation. The two Round-1 clarity notes
still apply as polish, not blockers: name a starting N range/default in M2-I2-01,
and state where the calibrated threshold + selected N are read from at runtime
(card vs config) in M2-I2-03/04.

## Dependency Analysis

The DAG is acyclic and internally consistent; re-verified against the repo:

- Intra-iteration chain M2-I2-01 → 02 → 03 → 04 → 05, with redundant transitive
  edges from 01 to 03/04/05.
- Cross-iteration: M2-I2-01 "Blocked by M2-I1-02"; iteration-1's M2-I1-02 lists
  "Blocks … M2-I2-01" (confirmed at line 47 of the iteration-1 file:
  `Blocks: M2-I1-03, M2-I1-04, M2-I1-05, M2-I2-01`). Bidirectionally consistent.
- OQ-005 blocks M2-I2-01 and M2-I2-02 (both list it Blocked-by) — consistent.
- M1 milestone prereq (vague + adversarial strata) correctly cited Blocked-by on
  M2-I2-05.

No circular dependencies. The Round-1 convention observation stands (non-error):
`Blocks` fields use the transitive closure while `Blocked by` lists only direct
predecessors — the asymmetry is consistent but can confuse a reader
reconstructing the graph. The M2-I1-04 → M2-I2-02 near-temp-0 baseline remains a
soft data dependency (not a declared hard block); acceptable, promote to an
explicit edge only if it truly gates the latency comparison.

## Effort Assessment

On the project's declared compressed scale (XS <1h / S 1-4h / M 4-8h / L 1-3d /
XL 3+d) the estimates are internally plausible and the arithmetic holds:
3h + 5h + 5h + 5h + 4h = 22h = "~22h (2×S + 3×M)". Cross-checked the size tags:
2×S = M2-I2-02 (3h) + M2-I2-05 (4h); 3×M = M2-I2-01 + M2-I2-03 + M2-I2-04 (5h
each) — consistent with the header. M2-I2-01 (M/5h) remains slightly optimistic
(N-sample loop around `with_structured_output(ToolSelection)` + agreement
computation + score emission + tests may run to M-high), but on-scale. The
absolute 8/80 concern is handled in Sizing Assessment.

## Ordering

Unchanged: the dependencies imply a single topological order 01 → 02 → 03 → 04 →
05 — a fully serial chain with zero parallelism, intrinsic to a confidence
pipeline (signal → N-budget → calibrate → decide → evaluate) and therefore
justified rather than a defect. The one theoretical parallelism candidate
(M2-I2-02 N-budget || M2-I2-03 calibration) is correctly foreclosed: calibration
is threshold-for-a-fixed-N, so N must be chosen first. No ordering change.

## Risks

Carried from Round 1, still live (execution risks, not plan gaps):

1. **OQ-005 unresolved, iteration pre-shaped for Option A (highest).** Title,
   structure, and 22h estimate commit to self-consistency while the signal source
   is open. A pure-logprobs resolution invalidates M2-I2-02 and rewrites
   M2-I2-01. Resolve OQ-005 before starting M2-I2-01. The Prerequisites section
   already gates on "OQ-005 resolved" — this is an execution-sequencing reminder.
2. **Thin held-out strata for calibration.** ~200-example corpus at 40/40/20 →
   ~80 dev / ~40 test, and M2-I2-03/05 operate on the vague + adversarial subsets
   of that — possibly a few dozen examples. Threshold calibration and per-stratum
   precision/recall may be noisy.
3. **Sibling-substrate preservation (prop-langgraph-0513).** M2-I2-04's escalate
   path must reuse `_invoke_with_fallback_chain` / `fallback_chain` without
   restructuring node topology; the risk is an accidental substrate edit and there
   is no guard test asserting the contract (see Missing Issues).
4. **N× latency vs near-temp-0 goal.** Owned by M2-I2-02; a live execution risk.

## Missing Issues

Coverage is essentially complete. Two optional additions remain, both mergeable
into existing issues rather than standalone (neither blocking):

- **Fallback-contract regression/guard test** — assert M2-I2-04's escalate path
  leaves the `prop-langgraph-0513` `fallback_chain` topology unchanged. Foldable
  into M2-I2-04's deliverable; naming it makes the "must be preserved, not
  restructured" constraint checkable.
- **Config surface for threshold + N** — where the calibrated threshold and
  selected N land at runtime (card field vs config). May already be implied by
  M2-I2-03/04.

## OQ Bidirectional Linkage Check

Referenced OQ: **OQ-005** (`blocks-issues: [M2-I2-01, M2-I2-02]`). Re-verified
against the current OQ-005 file, the OQ index, and the iteration.

| OQ | Issue | Issue → OQ (Open Questions / Blocked-by) | OQ → Issue (`blocks-issues`) | Match |
|----|-------|-----------------------------------------|------------------------------|-------|
| OQ-005 | M2-I2-01 | references OQ-005 (Blocked-by + Open Questions) | listed | ✅ |
| OQ-005 | M2-I2-02 | references OQ-005 (Blocked-by + Open Questions) | listed | ✅ |

Reverse sweep: OQ-005's `blocks-issues` is exactly `[M2-I2-01, M2-I2-02]`; both
are in this iteration and both cite OQ-005. Issues M2-I2-03/04/05 declare no OQ
("Open Questions: —") and are not listed by any OQ — consistent. The OQ index
Active row ("Blocks: M2-I2-01, M2-I2-02 · M2") agrees.

**Bidirectional linkage: PASS.** No mismatch; does not trigger a hard failure.

## Label Compliance

All labels used are present in `labels.md` (re-checked):

- M2-I2-01: python, routing, llm, research ✅
- M2-I2-02: testing, routing, llm ✅
- M2-I2-03: testing, eval-harness, routing ✅
- M2-I2-04: python, routing ✅
- M2-I2-05: testing, eval-harness, routing, security ✅

No unknown labels. PASS.

## Issue ID Integrity

IDs M2-I2-01 … M2-I2-05 are unique, sequential, and conform to the
`M<X>-I<N>-<seq>` format. No collisions, no format errors. PASS.

## Sizing Assessment

- **Issue count:** 5. Team context is solo dev + Claude at ~4–8 issues/iteration;
  5 sits within that norm, above the § 1 warn floor of 3 and below the ceiling of
  10. PASS.
- **Granularity outliers (8/80):** **all five issues are `< 8h`** — M2-I2-01 5h,
  M2-I2-02 3h, M2-I2-03 5h, M2-I2-04 5h, M2-I2-05 4h (§ 1 hard split/merge column
  "< 8h → merge"; § 2 8/80 rule). No issue lacks an estimate (no INVEST-Estimable
  violation). **A `sizing-rationale:` is now present** in the iteration
  frontmatter (this is the Round 1 → Round 2 fix).
- **Vertical slicing:** PASS. The iteration name ("Confidence and Abstention") and
  its goal describe an *outcome* (low-confidence routes abstain/escalate), not an
  architectural layer.
- **Noun test:** PASS. All five issue names are outcome/artifact nouns
  ("agreement signal", "budget + latency trade-off selection", "threshold
  calibration", "decision in routing code", "precision/recall evaluation"). No
  bare verb-named non-spike issues.
- **`sizing-rationale:` entries present:** one iteration-level entry —
  **disposition: PLAUSIBLE.**

### `sizing-rationale:` evaluation (§ 3)

The new rationale asserts: (a) all issues sit below the 8/80 lower bound as a
deliberate initiative-wide scale convention documented in M3-I1 and the sibling
`prop-langgraph-0513` tree; (b) the iteration totals ~22h ≈ one 8/80 work
package; (c) each issue is a distinct independently-reviewable outcome across the
agreement-signal / budget-selection / calibration / abstain-decision /
precision-recall seams (merging would blur them); (d) no issue exceeds the
one-third-iteration-capacity cap; (e) hours reflect solo-dev + Claude execution;
(f) a justified § 3 exception to the § 1 8h floor.

I independently verified the load-bearing claims:

- **Arithmetic (b):** 5+3+5+5+4 = 22h ✅, and 22h lies inside one PMBOK 8/80 work
  package (8–80h) ✅.
- **⅓-capacity cap (d):** ⅓ × 22h ≈ 7.3h; the largest issue is 5h ≈ 23% of
  capacity — no issue exceeds the cap ✅.
- **Cross-reference (a):** confirmed the M3-I1 iteration
  (`M3-optimize-ship/iteration-1-miprov2-baseline-optimizer.md`) carries a
  matching frontmatter `sizing-rationale:` that names the same convention
  ("intentional and consistent across the initiative (mirrors M1-I1)"). The
  cross-references are mutually coherent, which strengthens plausibility. (The
  sibling `prop-langgraph-0513` tree is outside this review's file set; the M3-I1
  corroboration alone is sufficient.)
- **Distinct-seam claim (c):** matches the actual decomposition — each issue is a
  separately-reviewable deliverable in a real dependency chain; merging would
  destroy iteration-boundary checkpointability.

Minor imprecision (non-material): the rationale characterizes the issues as
"~2-8h" whereas the actual spread is 3–5h, and an M rating nominally tops out
*at* 8h rather than *below* it — but the operative claim (every issue is sub-8h,
none breaches the ⅓ cap) is true and verified. No correction required.

**Disposition per § 3 review behavior:** a Section-1 target violation **with** a
plausible `sizing-rationale:` → verdict is at most `pass-with-concerns` (not
`needs-revision`). The Round 1 blocker is fully cleared. Do **not** merge the
issues — the decomposition is correct and the escape hatch is properly invoked.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** no. Not required here — this iteration
  touches routing code, the model factory, and the eval-harness, none of which are
  the externally-standardized subsystems (TLS/ingress/secrets/CNPG/observability)
  whose absence the SOP mandates flagging. The governing "standards" are the
  proposal and the sibling `prop-langgraph-0513` contracts, both cited thoroughly
  per-issue. Soft observation only: a short preamble mirroring iteration-1's
  convention would improve consistency.
- **Reference inventory:** 15 doc/code references across the five issues — **13
  anchored, 2 unanchored.** (Continuation refs of the form `…:L86-L87` are treated
  as anchored: they elide the `github.inl.gov:SMART/malcolm@4290f3e9:…` base
  established by the preceding full anchor for the same proposal doc.) Unchanged
  from Round 1 — the fix touched only frontmatter (git: 1 file, 9 insertions).
- **Unanchored references requiring attention (carried over — still non-blocking):**
  1. **M2-I2-01 Notes** — `` `api/project/ai/config/models/factory.py:L30` ``
     (bare in-repo path, no SHA) backing "Sampling depends on iteration-1
     temperature control". Iteration-1's M2-I1-02 anchors the *same* file fully as
     `` `…@4290f3e9:api/project/ai/config/models/factory.py:L30-L73` `` — so this
     is a lapse against the initiative's own convention. (Also a forward
     reference: `factory.py@4290f3e9:L30` is the head of `build_chat_model` — the
     temperature handling is what the M2-I1-02 prerequisite adds — so the cite
     points at the insertion-point function head, fine once SHA-anchored.)
  2. **M2-I2-04 Notes** — `` `api/project/ai/agent/safety.py:L227` `` (bare path)
     backing the binding "`_invoke_with_fallback_chain` … must be preserved, not
     restructured" contract. Per dimension #15, an unanchored reference supporting
     a **MUST-preserve** constraint is itself a `pass-with-concerns`-class item.
     Partly mitigated: the same note also anchors the authoritative "What this is
     not" proposal source (`…:L44-L52`) and the decision point (`…safety.py:L613`)
     with SHAs. Add the `@4290f3e9:` prefix.
- **High-impact spot-check results (re-verified against the repo this round):**
  - `…@4290f3e9:…dspy-optimized-routing-07-09-2026.md:L278-L284` (P3.2/R2) →
    **PASS** — resolves to "P3.2 Confidence / abstention (R2) … N-sample
    self-consistency … route to `unknown` or escalate … decision made in routing
    code, not by prompting. Score precision/recall on the vague + adversarial
    strata."
  - `…:L86-L87` (Goal 4) → **PASS** — "low-confidence tool picks route to
    `unknown` or escalate, decided in routing code (not by prompting), calibrated
    on held-out data."
  - `…:L514` (success-criterion 4) → **PASS** — "Confidence-abstention lowers
    false routes on the adversarial+vague strata **without** raising benign
    false-abstain beyond a set budget."
  - `…safety.py:L227` → **PASS** (line content) — resolves to
    `def _invoke_with_fallback_chain(` (anchoring format is the issue, not the
    target).
  - `…safety.py:L613` (claimed `with_structured_output(ToolSelection)` decision
    point) → **PASS with minor imprecision** — L613 is the head of
    `_safety_single_impl`, the function whose body performs the structured-output
    call; the anchor points at the correct decision *function*. Acceptable.
  - `…factory.py:L30` → **PASS** (line content) — resolves to
    `def build_chat_model(model_def: ModelDef) -> BaseChatModel:` (the insertion
    point; format is the issue, not the target).
  - Commits `4290f3e9` and `0f50ef8d` both exist; `4290f3e9` is an ancestor of
    HEAD. No dangling anchors.
- **Missing standard references:** none. The SHA drift across the initiative (the
  iteration anchors at `@4290f3e9`; OQ-005 and the OQ index anchor the proposal at
  `@0f50ef8d`) is cosmetic — both commits resolve. Optionally normalize to one SHA.

## Recommendations

1. **[RESOLVED — verified] `sizing-rationale:` added.** The Round 1 blocker is
   cleared. The new iteration-frontmatter rationale is plausible and its
   load-bearing claims (22h total, ⅓-capacity cap, M3-I1 cross-reference) are
   independently verified. No further sizing action required; do not merge issues.
2. **[Non-blocking, carried over] Anchor the two bare code references.** Add the
   `github.inl.gov:SMART/malcolm@<sha>:` prefix to M2-I2-01's `factory.py:L30` and
   M2-I2-04's `safety.py:L227`. The `safety.py:L227` cite backs a MUST-preserve
   contract, so it matters most; iteration-1 already anchors `factory.py` this way.
   These are the only reason this round is `pass-with-concerns` rather than clean
   `pass` — fix opportunistically, they do not warrant another revision loop.
3. **[Execution] Gate execution on OQ-005 before starting M2-I2-01.** The
   iteration is pre-shaped for Option A; resolve the signal source first so a
   pure-logprobs outcome does not strand M2-I2-01/02.
4. **[Polish, optional] Add a fallback-contract guard test to M2-I2-04**; name a
   starting N range in M2-I2-01; state the runtime config surface for the
   calibrated threshold + N in M2-I2-03/04; normalize the dependency notation
   (`Blocks` closure vs `Blocked by` direct) and the anchor SHA across the
   initiative; consider a short iteration-level documentation preamble.

---

**Round 2 outcome:** The single Round 1 blocker (missing `sizing-rationale:`) is
remediated with a plausible, independently-verified rationale. Verdict advances
from `needs-revision` → **`pass-with-concerns`**. Residual concerns are
non-blocking and do not require a Round 3; the iteration is cleared to execute
(after resolving OQ-005 per Recommendation 3).
