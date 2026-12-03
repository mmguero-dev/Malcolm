---
title: "Review: Iteration 2 — Confidence and Abstention"
type: note
permalink: prop-dspy-route-0709/planning/m2-tune/review-iteration-2-confidence-and-abstention
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 2 — Confidence and Abstention

**Milestone:** M2 — tune
**Reviewed:** 2026-07-09
**Round:** 1
**Verdict:** needs-revision
**Superseded by:** review-iteration-2-confidence-and-abstention.md (round 2, 2026-07-09)

## Summary

This is a strong, tightly-scoped iteration: goal coverage is complete, the
dependency chain is coherent and acyclic, the OQ-005 bidirectional linkage is
clean, labels and issue IDs are valid, and per-issue documentation anchoring is
unusually thorough. There is exactly **one blocking finding**: every one of the
five issues is estimated under 8h with no `sizing-rationale:` present, which
per sizing-heuristics.md § 2 (8/80 rule) + § 3 review behavior is an automatic
`needs-revision`. The remediation is mechanical — a single iteration-level
rationale line legitimizing the compressed solo-dev + Claude effort scale — and
the decomposition itself is sound and should not be restructured.

## Goal Coverage

The iteration goal decomposes cleanly and each clause maps to an issue:

- **N-sample self-consistency agreement signal** → M2-I2-01
- **N-budget / latency trade-off** → M2-I2-02
- **calibrated on held-out data** → M2-I2-03 (uses the M1 40/40/20 split)
- **abstain-to-`unknown` / escalate-to-fallback in routing code (not prompting)**
  → M2-I2-04
- **precision/recall on the vague + adversarial strata** → M2-I2-05

Coverage is complete; no clause of the goal is unrepresented. Two soft gaps:

1. The goal, effort figure, and four of five issue titles are **pre-committed
   to Option A (self-consistency)** while OQ-005 is still `open`. The issues
   acknowledge the conditionality (M2-I2-02 explicitly notes it is "moot under a
   pure-logprobs resolution"), but the iteration *shape* assumes Option A. A
   pure-logprobs (Option B) resolution would collapse M2-I2-02 and substantially
   rewrite M2-I2-01. This is coverage-adjacent risk, not a coverage gap — see
   Risks.
2. The "decision in routing code, **not by prompting**" constraint is asserted
   inside M2-I2-04's implementation but has no dedicated verification deliverable
   (e.g., a guard test asserting no prompt-side confidence logic). Minor.

## Issue Quality

Issue descriptions are above the bar for solo-dev + Claude execution: each names
a concrete decision point, cites the governing proposal section, and states what
the deliverable is (score emission, selected N, calibration curve, routing
behavior, precision/recall report). M2-I2-01 correctly defers the actual N value
to M2-I2-02 rather than hard-coding it. No issue is ambiguous enough to block
implementation.

Two small clarity notes (non-blocking):

- **M2-I2-01** would benefit from naming a *starting* N range or default to make
  the first sample loop concrete before M2-I2-02 tunes it (the description says
  "sample the router N times" without an initial N).
- **M2-I2-04** should state where the calibrated threshold and selected N are
  *read from* at runtime (model card? config?) — the implementation touches the
  decision point but the config surface for the two tuned parameters is implicit.

## Dependency Analysis

The DAG is acyclic and internally consistent within the iteration:

- M2-I2-01 → 02 → 03 → 04 → 05 (strict chain), plus redundant transitive edges
  from 01 to 03/04/05.
- Cross-iteration blocks resolve: M2-I2-01 "Blocked by M2-I1-02", and iteration-1
  M2-I1-02 lists "Blocks … M2-I2-01" — bidirectionally consistent.
- OQ-005 blocks M2-I2-01 and M2-I2-02 (both list it as Blocked-by) — consistent.
- M1 milestone prereq (vague + adversarial strata) correctly cited as Blocked-by
  on M2-I2-05.

No circular dependencies. One **convention inconsistency** worth noting: `Blocks`
fields use the *transitive closure* (M2-I2-01 lists 02, 03, 04, 05) while
`Blocked by` fields list only *direct* predecessors (M2-I2-04 lists only 03, not
01). This is not a correctness error — the closure is consistent — but the
asymmetry can confuse a reader reconstructing the graph. Recommend either listing
direct edges on both sides or documenting the closure convention.

The M2-I1-04 dependency in M2-I2-02 ("Depends on M2-I1-04's near-temp-0 baseline")
is a soft data dependency, not a declared hard block, and M2-I1-04 does not list
M2-I2-02 in its Blocks. That is acceptable (it is a comparison input, not a
gating predecessor), but if it is a true prerequisite for the latency comparison,
promote it to an explicit Blocked-by edge.

## Effort Assessment

On the project's own declared scale (XS <1h / S 1-4h / M 4-8h / L 1-3d / XL 3+d)
the estimates are internally plausible and the arithmetic is consistent:
3h + 5h + 5h + 5h + 4h = 22h = "~22h (2×S + 3×M)" as stated.

- M2-I2-01 M (5h) — slightly optimistic. Wiring an N-sample loop around the
  `with_structured_output(ToolSelection)` call, computing inter-sample agreement,
  emitting the score, *and* construction tests may run to M-high; watch for
  interaction between repeated sampling and structured-output coercion.
- M2-I2-02 S (3h), M2-I2-03 M (5h), M2-I2-04 M (5h), M2-I2-05 S (4h) — reasonable
  on-scale.

The absolute 8/80 concern is handled in Sizing Assessment, not here.

## Ordering

Dependencies imply a single topological order: 01 → 02 → 03 → 04 → 05. This is a
**fully serial chain with zero parallelism** — intrinsic to a confidence
pipeline (signal → N-budget → calibrate → decide → evaluate), so it is justified
rather than a defect. The one theoretical parallelism candidate (run M2-I2-02
N-budget and M2-I2-03 calibration concurrently) is correctly foreclosed:
calibration is threshold-for-a-fixed-N, so N must be chosen first. No ordering
change recommended.

## Risks

1. **OQ-005 unresolved, iteration pre-shaped for Option A (highest risk).** The
   iteration commits its title, structure, and 22h estimate to N-sample
   self-consistency while the signal source is still open. A pure-logprobs
   resolution (Option B) invalidates M2-I2-02 entirely and rewrites M2-I2-01. The
   prerequisites section correctly states "OQ-005 resolved" as a gate, but the
   plan should not be *executed* until it is — resolve OQ-005 before starting
   M2-I2-01, or the sunk planning work is at risk.
2. **Thin held-out strata for calibration.** A ≥200-example corpus at 40/40/20
   yields ~80 dev / ~40 test, and M2-I2-03/05 calibrate + score on the *vague +
   adversarial subsets* of that — potentially a few dozen examples. Threshold
   calibration and per-stratum precision/recall may be noisy. Consider whether
   the corpus has enough vague/adversarial density to calibrate stably.
3. **Sibling-substrate preservation (prop-langgraph-0513).** M2-I2-04's escalate
   path must reuse `_invoke_with_fallback_chain` / `fallback_chain` without
   restructuring node topology. The risk is an accidental substrate edit; the
   issue names the constraint but has no guard test asserting the contract stays
   intact (see Missing Issues).
4. **N× latency vs near-temp-0 goal.** M2-I2-02 explicitly owns this trade-off;
   flagged here only as a live execution risk, not a plan gap.

## Missing Issues

Coverage is essentially complete. Two optional additions, both mergeable into
existing issues rather than standalone:

- **Fallback-contract regression/guard test** — a test asserting M2-I2-04's
  escalate path leaves the `prop-langgraph-0513` `fallback_chain` topology
  unchanged. Could fold into M2-I2-04's deliverable, but naming it makes the
  "must be preserved, not restructured" constraint checkable.
- **Config surface for threshold + N** — where the calibrated threshold and
  selected N land at runtime (card field vs config). May already be implied by
  M2-I2-03/04; call it out if so.

Neither rises to a blocking gap.

## OQ Bidirectional Linkage Check

Referenced OQ: **OQ-005** (`blocks-issues: [M2-I2-01, M2-I2-02]`).

| OQ | Issue | Issue → OQ (Open Questions field) | OQ → Issue (`blocks-issues`) | Match |
|----|-------|-----------------------------------|------------------------------|-------|
| OQ-005 | M2-I2-01 | references OQ-005 (Blocked-by + Open Questions) | listed | ✅ |
| OQ-005 | M2-I2-02 | references OQ-005 (Blocked-by + Open Questions) | listed | ✅ |

Reverse sweep: OQ-005's `blocks-issues` contains exactly M2-I2-01 and M2-I2-02;
both are in this iteration and both cite OQ-005. Issues M2-I2-03/04/05 declare no
OQ (Open Questions: "—") and are not listed by any OQ — consistent. The OQ index
Active row ("Blocks: M2-I2-01, M2-I2-02 · M2") agrees.

**Bidirectional linkage: PASS.** No mismatch; this dimension does not trigger a
hard failure.

## Label Compliance

All labels used are present in `labels.md`:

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
  5 is within that norm and above the § 1 warn floor of 3, below the ceiling of
  10. PASS (lower-mid of the band).
- **Granularity outliers (8/80):** **ALL FIVE issues violate the 8/80 rule** —
  M2-I2-01 5h, M2-I2-02 3h, M2-I2-03 5h, M2-I2-04 5h, M2-I2-05 4h — every issue
  is `< 8h` (§ 1 hard split/merge column: "< 8h → merge"; § 2 8/80 rule). No
  issue lacks an estimate (no INVEST-Estimable violation). **No `sizing-rationale:`
  is present** in the iteration frontmatter or under any issue.
- **Vertical slicing:** PASS. The iteration name ("Confidence and Abstention")
  and its goal describe an *outcome* (low-confidence routes abstain/escalate),
  not an architectural layer. Not a horizontal split.
- **Noun test:** PASS. All five issue names are outcome/artifact nouns
  ("agreement signal", "budget + latency trade-off selection", "threshold
  calibration", "decision in routing code", "precision/recall evaluation"). No
  bare verb-named non-spike issues.
- **`sizing-rationale:` entries present:** none — **missing-but-required.**

**Disposition:** Per § 3 review behavior ("Reviewer finds a violation AND no
rationale → automatic needs-revision") and the reviewer verdict rule listing
"`< 8h` … issue … without a plausible `sizing-rationale:`" as a `needs-revision`
trigger, the 8/80 violation across all issues with no rationale is the sole
blocking finding.

**Important context (do not restructure):** This is a scale-calibration artifact,
not a decomposition defect. The initiative uses a compressed effort scale
(XS <1h … XL 3+d) suited to Claude-assisted solo-dev cadence; the *entire
iteration* is ~22h, which itself sits inside one PMBOK 8/80 work package. The
issues are correctly proportioned *relative to* the iteration — none exceeds the
§ 1 ⅓-of-capacity warn line (⅓ × 22h ≈ 7.3h; the largest issue is 5h ≈ 23%). The
five issues are genuinely distinct deliverables in a real dependency chain and
should **not** be merged. The correct remedy is the documented escape hatch: add
a one-line `sizing-rationale:` legitimizing the scale — e.g. *"Effort scale is
compressed for solo-dev + Claude cadence; iteration total ~22h ≈ one 8/80 work
package. Issues are intentionally sub-day for iteration-boundary checkpointing;
none exceeds ⅓ iteration capacity. Justified exception to the 8/80 lower bound."*
Once present, this converts to `pass` / `pass-with-concerns`. (Note: iterations 1
and 3 in this milestone almost certainly share the same scale; a milestone- or
iteration-level rationale convention would resolve all three uniformly.)

## Documentation References (v1.1+)

- **Iteration-level preamble present:** no. Not strictly required here — this
  iteration touches routing code, the model factory, and the eval-harness, none
  of which are the externally-standardized subsystems (TLS/ingress/secrets/CNPG/
  observability) whose absence the SOP mandates flagging. The governing
  "standards" are the proposal and the sibling `prop-langgraph-0513` contracts,
  and those are cited thoroughly per-issue. Soft observation only: a short
  preamble mirroring iteration-1's convention would improve consistency.
- **Reference inventory:** 15 doc/code references across the five issues — **13
  anchored, 2 unanchored.** (Continuation refs of the form `…:L86-L87` are
  treated as anchored: they elide the `github.inl.gov:SMART/malcolm@4290f3e9:…`
  base established by the preceding full anchor for the same proposal doc.)
- **Unanchored references requiring attention:**
  1. **M2-I2-01 Notes** — `` `api/project/ai/config/models/factory.py:L30` `` (bare
     in-repo path, no commit SHA) backing "Sampling depends on iteration-1
     temperature control". Notably iteration-1's M2-I1-02 anchors the *same*
     location fully as
     `` `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/config/models/factory.py:L30-L73` `` —
     so this is a lapse against the initiative's own convention. (Semantically it
     is also a forward reference: `factory.py` at `@4290f3e9` has no temperature
     handling yet — that is exactly what the M2-I1-02 prerequisite adds — so the
     cite points to the insertion-point function head, which is fine once
     SHA-anchored.)
  2. **M2-I2-04 Notes** — `` `api/project/ai/agent/safety.py:L227` `` (bare path)
     backing the binding "`_invoke_with_fallback_chain` … must be preserved, not
     restructured" contract. Because it supports a *MUST-preserve* constraint, an
     unanchored code ref here is a `pass-with-concerns`-class item on its own. It
     is partly mitigated: the same note also anchors the authoritative
     "What this is not" proposal source (`…:L44-L52`) and the decision point
     (`…safety.py:L613`), both with SHAs. Still, add the `@4290f3e9:` prefix.
- **High-impact spot-check results (verified against the repo):**
  - `…@4290f3e9:…dspy-optimized-routing-07-09-2026.md:L278-L284` (P3.2/R2) →
    **PASS** — resolves to "Confidence / abstention (R2) … N-sample
    self-consistency … route to `unknown` or escalate … decision made in routing
    code, not by prompting."
  - `…:L86-L87` (Goal 4) → **PASS** — "Confidence/abstention: low-confidence tool
    picks route to `unknown` or escalate, decided in routing code … calibrated on
    held-out data."
  - `…safety.py:L227` → **PASS** (line content) — resolves exactly to
    `def _invoke_with_fallback_chain(` (anchoring format is the issue, not the
    target).
  - `…safety.py:L613` (claimed `with_structured_output(ToolSelection)` decision
    point) → **PASS with minor imprecision** — L613 is the head of
    `_safety_single_impl`, whose body/docstring performs the
    `with_structured_output(ToolSelection).invoke(...)` call (the literal call is
    ~L662). The anchor points to the correct decision *function*; acceptable.
  - `…:L514` (success-criterion 4) → **PASS** — resolves to "Confidence-abstention
    lowers false routes on the adversarial+vague strata without raising benign
    false-abstain beyond a set budget."
  - Commits `4290f3e9` and OQ-005 file both exist at `@4290f3e9`;
    `4290f3e9` is an ancestor of HEAD. No dangling anchors.
- **Missing standard references:** none. (SHA inconsistency across the initiative
  — the iteration anchors at `@4290f3e9` while OQ-005 and the OQ index anchor the
  proposal at `@0f50ef8d` — is a cosmetic drift, not a resolution failure; both
  commits resolve. Optionally normalize to one SHA.)

## Recommendations

1. **[BLOCKING] Add a `sizing-rationale:` to legitimize the sub-8h issues.** Every
   issue is `< 8h` with no rationale, which is an automatic `needs-revision` per
   sizing-heuristics § 3. Add one iteration-frontmatter line documenting the
   compressed solo-dev + Claude effort scale (iteration ~22h ≈ one 8/80 work
   package; issues intentionally sub-day; none > ⅓ iteration capacity). Do **not**
   merge the issues — the decomposition is correct. Consider a milestone-wide
   convention so iterations 1 and 3 are covered uniformly. This single change
   clears the verdict.
2. **Anchor the two bare code references.** M2-I2-01's `factory.py:L30` and
   M2-I2-04's `safety.py:L227` should carry the `github.inl.gov:SMART/malcolm@<sha>:`
   prefix (iteration-1 already anchors `factory.py` this way). The
   `safety.py:L227` cite backs a MUST-preserve contract, so anchoring it matters
   most.
3. **Gate execution on OQ-005 before starting M2-I2-01.** The iteration is
   pre-shaped for Option A (self-consistency); resolve the signal source first so
   a pure-logprobs outcome does not strand M2-I2-01/02. (Plan text already lists
   this as a prerequisite — this is an execution-sequencing reminder.)
4. **Add a fallback-contract guard test to M2-I2-04.** Make "preserve the
   `fallback_chain` / `_invoke_with_fallback_chain` contract, no node-topology
   change" checkable rather than asserted.
5. **Normalize the dependency-notation convention.** `Blocks` uses transitive
   closure while `Blocked by` lists direct predecessors only; pick one (or note
   the closure convention) so the graph reads unambiguously.
6. **Minor polish:** name a starting N range in M2-I2-01; state the runtime config
   surface for the calibrated threshold + N in M2-I2-03/04; optionally add a short
   iteration-level documentation preamble and normalize the anchor SHA
   (`@4290f3e9` vs `@0f50ef8d`) across the initiative.
