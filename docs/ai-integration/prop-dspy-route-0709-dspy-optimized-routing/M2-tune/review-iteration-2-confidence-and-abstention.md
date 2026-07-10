---
title: "Review: Iteration 2 — Confidence and Abstention"
type: note
permalink: prop-dspy-route-0709/planning/m2-tune/review-iteration-2-confidence-and-abstention
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 2 — Confidence and Abstention

**Milestone:** M2 — tune
**Reviewed:** 2026-07-09
**Round:** 3
**Verdict:** pass-with-concerns

## Summary

The OQ-005 → **Hybrid (Option C)** augmentation is well-executed: the 6-issue plan
now covers both signal legs (self-consistency M2-I2-01 + logprob path/selector
M2-I2-06), widened calibration (M2-I2-03), the routing-code abstain/escalate
decision (M2-I2-04), and per-path evaluation (M2-I2-05). The core rewired chain
M2-I2-01 → 06 → {03, 04} is acyclic and bidirectionally consistent, IDs are unique
(including the new 06), labels are all known, and every spot-checked doc reference
resolves at the cited SHA. No blocking defects were found. Verdict is
**pass-with-concerns** (not clean `pass`) for three non-blocking reasons: (1) all
issues sit below the 8/80 floor — a Section-1 hard signal that caps the verdict at
`pass-with-concerns` even with the plausible `sizing-rationale:` present (per
sizing-heuristics § 3); (2) three code references are unanchored (bare paths, no
SHA) while the same files are SHA-anchored elsewhere in the file; (3) the top-line
**Goal** sentence still reads as the pre-augmentation self-consistency-only goal and
was not updated to name the Hybrid signal.

## Goal Coverage

The augmented iteration_goal — "abstain-to-`unknown` or escalate, using the OQ-005
Hybrid signal (logprobs where reliable + N-sample self-consistency fallback)
calibrated on held-out data" — is now **fully decomposed**:

| Goal component | Covered by | Status |
|---|---|---|
| Self-consistency fallback signal | M2-I2-01 | ✓ |
| N budget / latency trade-off (self-consistency leg) | M2-I2-02 | ✓ |
| Logprob confidence path | M2-I2-06 | ✓ |
| Path selection (reliability detection per model/build) | M2-I2-06 | ✓ |
| Calibration on held-out data — **both** paths | M2-I2-03 | ✓ |
| Abstain-to-`unknown` / escalate decision **in routing code** | M2-I2-04 | ✓ |
| Precision/recall on vague + adversarial strata — **per path + selector** | M2-I2-05 | ✓ |

All five signal-path facets the task flagged (both paths + selection + calibration +
per-path eval) are represented. The 100% Rule holds at the issue boundary: the
signal → selection → calibration → decision → eval seam is covered with no visible
gap and no obvious overlap.

**One coverage nit (non-blocking).** The iteration file's top-line **Goal** sentence
(line 22) still reads "*driven by an N-sample self-consistency agreement signal
calibrated on held-out data*" — the Option-A framing. The Hybrid augmentation is
correctly described in the "OQ resolution (2026-07-09)" note (lines 24–25) and fully
carried by the issues, but the Goal line itself was not reconciled to name the
logprob leg. The stated iteration_goal (Hybrid) and the file's Goal sentence
(self-consistency only) are therefore out of sync at the headline. Recommend
updating the Goal line to name both legs (see Recommendation 1).

## Issue Quality

Descriptions are implementable for a solo-dev + Claude workflow. Each issue names a
concrete deliverable (agreement score emitted; selected N + latency budget;
calibrated thresholds + curves; the routing-code branch; the per-path P/R report;
the reliability detector + logprob signal). Notable strengths:

- **M2-I2-06** is specific about mechanism — LiteLLM `get_supported_openai_params`-style
  capability probing, Ollama-over-OpenAI-compat named as the known-unreliable case,
  explicit fallback to M2-I2-01 — which removes ambiguity about what "reliability
  detection" means.
- **M2-I2-04** correctly fences the escalate path against the sibling-owned
  `fallback_chain` / `_invoke_with_fallback_chain` contract (no node-topology change),
  preserving the `prop-langgraph-0513` substrate boundary.
- **M2-I2-05** was widened cleanly to report per-path (logprob / self-consistency /
  hybrid selector), which makes the reliability-detection decision itself evaluable —
  a good instinct.

Minor: **M2-I2-02**'s description retains conditional phrasing ("*Only applicable if
OQ-005 resolves to self-consistency (Option A) or hybrid (Option C); moot under a
pure-logprobs resolution (Option B)*"). Now that OQ-005 is resolved to Hybrid, this
conditional is settled — the issue is unconditionally in-scope. The clause reads as
residual planning-time hedging; consider trimming it to past tense for clarity (the
Open Questions field already does this correctly).

## Dependency Analysis

Full edge set (X → Y means X blocks Y):

```
M2-I1-02 → 01
01 → 02, 01 → 03, 01 → 04, 01 → 05, 01 → 06
02 → 03
06 → 03, 06 → 04
03 → 04
04 → 05
M1 → 05   (milestone prereq)
```

**Acyclicity: PASS.** A valid topological order exists — `M2-I1-02, M1, 01, {02, 06},
03, 04, 05` — with no back edges. No cycle.

**Core rewired chain (task focus b): CONSISTENT.** M2-I2-01 → 06 → {03, 04} is
bidirectionally clean:
- 01 Blocks 06 ↔ 06 Blocked-by 01 ✓
- 06 Blocks 03 ↔ 03 Blocked-by 06 ✓
- 06 Blocks 04 ↔ 04 Blocked-by 06 ✓

All other reciprocations also hold: 01↔02, 01↔03, 02↔03, 03↔04, 04↔05.

**One consistency defect (non-blocking).** M2-I2-01's **Blocks** list is
`[02, 03, 04, 05, 06]`, but **04** lists Blocked-by `[03, 06]` and **05** lists
Blocked-by `[04, M1]` — neither names 01. So `01 → 04` and `01 → 05` are declared in
01's Blocks with **no reciprocal Blocked-by entry**. Both are transitively implied
(01→03→04, 01→06→04, 01→…→04→05), so they are harmless *redundant* edges rather than
missing dependencies, but they break strict Blocks/Blocked-by symmetry. Recommend
removing 04 and 05 from 01's Blocks list (keep only the direct successors 02, 03, 06)
so the graph is a clean transitive reduction. Not blocking — no cycle, no missing
dependency, and the executable order is unaffected.

## Effort Assessment

| Issue | Size | Hours | Read |
|---|---|---|---|
| M2-I2-01 | M | 5 | reasonable — sampling loop + agreement metric on an existing decision point |
| M2-I2-02 | S | 3 | reasonable — a bounded measurement/selection task |
| M2-I2-03 | M | 5–7 | reasonable, arguably the tightest — calibrating **two** paths on held-out data doubles the surface; 7h is a fair ceiling |
| M2-I2-04 | M | 5 | reasonable — a contained routing-code branch that must respect the fallback contract |
| M2-I2-05 | S | 4 | reasonable — reuses M1 adversarial-suite machinery; per-path reporting adds modest surface |
| M2-I2-06 | M | 5–7 | reasonable for a spike-adjacent detector + a second signal path; watch for underestimate if capability probing varies by build |

Total ≈ 27–31h; header "~27–29h" and frontmatter "~28h" are internally consistent
and match the S/M breakdown ("2×S + 4×M": S = {02, 05}, M = {01, 03, 04, 06}). Every
issue is below the 8/80 floor — addressed under Sizing, not here. The two most
likely to run hot are **M2-I2-03** (dual-path calibration) and **M2-I2-06** (build-dependent
reliability probing); both cap at 7h, under the ⅓-iteration cap (~9.3h), so no split
pressure.

## Ordering

Implied order is sound and admits real parallelism:

1. **M2-I2-01** (foundation signal) — first.
2. **M2-I2-02** and **M2-I2-06** — parallelizable; both depend only on 01. This is the
   payoff of the rewire: the logprob leg (06) develops alongside the N-budget work (02).
3. **M2-I2-03** — after 01, 02, 06 (needs both signal paths present to calibrate both).
4. **M2-I2-04** — after 03 and 06.
5. **M2-I2-05** — after 04 and the M1 strata.

No serialization is forced beyond the data dependencies. Parallelism is already at its
practical ceiling for a solo-dev + Claude cadence.

## Risks

1. **Reliability-detection heuristic fragility (M2-I2-06).** Whether logprobs are
   "reliably surfaced" is per-build and can drift silently; a mis-classification routes
   confidence through the wrong path. The self-consistency fallback bounds the blast
   radius, but a flaky detector could oscillate. Mitigation: make the detector's verdict
   observable/loggable and pin it per model-card build.
2. **Dual-path calibration data thinness (M2-I2-03).** The held-out split now has to
   support two operating-point calibrations; if the logprob path only applies to a
   subset of models/builds, its per-path calibration sample may be small and noisy.
3. **N× cost/latency vs near-temp-0 goal (M2-I2-02).** Self-consistency remains the
   backbone on small Ollama models where logprobs are unreliable, so the N× latency cost
   is not eliminated by Hybrid — it is merely avoided where logprobs are trustworthy.
4. **Environment coupling (operational, not plan defect).** The self-consistency leg
   and any Ollama-over-OpenAI-compat probing ride on the known-fragile Ollama relay path;
   intermittent endpoint behavior could confound both the signal and the reliability
   detector during development. Worth a dev-environment sanity check before calibration.
5. **Fallback-contract preservation (M2-I2-04).** The escalate path must not restructure
   the sibling-owned `_invoke_with_fallback_chain`; the issue calls this out, but it is
   the highest-coupling risk to the `prop-langgraph-0513` substrate.

## Missing Issues

No blocking omissions. Two observations:

- **Shared confidence-signal interface.** M2-I2-04 consumes "whichever signal is active"
  and M2-I2-06 is the selector between two producers. A thin common interface/abstraction
  that both the logprob and self-consistency legs implement is implied but not called out
  as its own issue. It is small enough to fold into M2-I2-06's "path selector" scope, so
  this is a note, not a required new issue — but worth an explicit line in 06 so the seam
  isn't discovered late in 04.
- **Detector regression coverage.** Consider ensuring M2-I2-05 (or 06) leaves behind a
  test that asserts the selector's chosen path per model, so a build change that flips
  logprob availability is caught. Likely already implicit in "per-path evaluable," but not
  named as a deliverable.

## OQ Bidirectional Linkage Check (MANDATORY)

**Referenced OQ:** OQ-005 (RESOLVED 2026-07-09 → Hybrid / Option C), now in `resolved/`.
`blocks-issues: [M2-I2-01, M2-I2-02]` (historical record, frozen at resolution time).

| OQ | blocks-issues | Issue | Issue "Open Questions" references OQ-005? | Consistent? |
|---|---|---|---|---|
| OQ-005 | M2-I2-01 | M2-I2-01 | Yes — "resolved 2026-07-09 → Hybrid", as the driver | ✓ |
| OQ-005 | M2-I2-02 | M2-I2-02 | Yes — "resolved 2026-07-09 → Hybrid", retained under Hybrid | ✓ |

Both issues named in `blocks-issues` reference OQ-005 in past-tense/resolved form, and
both past-tense references point back to OQ-005. Per the review guidance for a **resolved**
OQ, a `blocks-issues` set that still matches the issues' past-tense Open-Questions
references is **CONSISTENT**, not a mismatch. **PASS.**

**M2-I2-06 note (not a mismatch).** M2-I2-06 mentions OQ-005 in its Open Questions field
as "*(OQ-005 is now resolved — Hybrid / Option C; it drives this issue, see Notes)*" and in
Notes as its driver, yet 06 is **not** in OQ-005's `blocks-issues`. This is correct and
expected, not a linkage failure: M2-I2-06 was **created by** the resolution (it did not
exist when OQ-005 was open), so it was never *blocked* by an open question — retroactively
adding it to a resolved OQ's frozen `blocks-issues` would misrepresent history. 06's field
is framed as resolved-driver, not as an active gate. No bidirectional failure.

**Gating-language hygiene:** the previously-stale "Blocked by: OQ-005" gating references
have been cleaned to past-tense across issues and the Prerequisites section ("Satisfied,
not an open gate"), consistent with OQ-005's resolved status. Good.

## Label Compliance

All labels used are present in `labels.md`:

| Issue | Labels | All known? |
|---|---|---|
| M2-I2-01 | python, routing, llm, research | ✓ |
| M2-I2-02 | testing, routing, llm | ✓ |
| M2-I2-03 | testing, eval-harness, routing | ✓ |
| M2-I2-04 | python, routing | ✓ |
| M2-I2-05 | testing, eval-harness, routing, security | ✓ |
| M2-I2-06 | python, routing, llm, research | ✓ |

Distinct set {python, routing, llm, research, testing, eval-harness, security} ⊆
labels.md (generic + initiative-specific). No unknown labels. **PASS.**

## Issue ID Integrity

IDs: M2-I2-01, -02, -03, -04, -05, -06. All unique (the new **M2-I2-06** introduces no
collision), all conform to `M<X>-I<N>-<seq>` (M2 / I2 / zero-padded seq), sequence is
contiguous 01–06. **PASS.**

## Sizing Assessment

- **Issue count:** 6 (target 6–10 absent team sizing; solo-dev + Claude cadence stated as
  ~4–8/iteration). Within range — not `< 3`, not `> 10`. PASS.
- **Granularity outliers (8/80):** **All six** issues are below the 8h floor (S = 3–4h,
  M = 5–7h). This is a Section-1 hard signal (`< 8h → merge`). A `sizing-rationale:` is
  present (see below), so per § 3 the verdict is **capped at `pass-with-concerns`** —
  it cannot be a clean `pass`, but it is not `needs-revision`.
- **Vertical slicing:** PASS. "Confidence and Abstention" names an outcome (low-confidence
  routes abstain/escalate), not an architectural layer; the issues form a vertical slice
  signal → selection → calibration → decision → eval.
- **Noun test:** PASS. All six names denote outcomes/artifacts (signal, selection,
  calibration, decision, evaluation, detection/path) — no bare-verb task names; no spikes
  needing the verb exception.
- **`sizing-rationale:` entries present:** one, in iteration frontmatter (lines 7–16).
  **Disposition: plausible.** It correctly frames the sub-8h sizing as a deliberate
  initiative-wide scale convention (cross-referenced to M3-I1 and the sibling
  prop-langgraph-0513 tree), notes the ~28h/6-issue total ≈ one 8/80 work package, asserts
  each issue is a distinct independently-reviewable outcome across the
  agreement-signal / logprob-path / budget-selection / calibration / abstain-decision /
  precision-recall seams, and confirms no issue exceeds the ⅓-iteration cap (⅓·28 ≈ 9.3h;
  max issue = 7h ✓). The rationale was updated for the augmentation — it now enumerates
  6 seams including the new logprob-confidence-path boundary and cites 6 issues/~28h.
  The arithmetic and seam count reconcile with the augmented plan. Consistent with the
  Round-2 acceptance of the same convention.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** No dedicated "Documentation references consulted
  during planning" preamble block. Not strictly required here — every binding reference is
  carried inline in per-issue Notes, and the subsystems touched (routing/confidence,
  LiteLLM capability probing, the fallback-chain contract) are all anchored to the proposal
  and code at a SHA within the issues. Soft note only.
- **Reference inventory:** ~18 reference occurrences across the six issues.
  **Anchored (SHA / proposal-line):** the proposal refs (`…@4290f3e9:…dspy-optimized-routing-07-09-2026.md`
  at L278-284, L86-87, L184-191, L243-249, L514, L44-52), the OQ-005 file ref
  (`…@4290f3e9:…OQ-005-confidence-signal-source.md`), and `safety.py:L613` **where SHA-prefixed**
  in M2-I2-01 and M2-I2-04. **Unanchored (bare path, no SHA):** 3 —
  - **M2-I2-01:** `api/project/ai/config/models/factory.py:L30` (temperature-control pointer).
  - **M2-I2-04:** `api/project/ai/agent/safety.py:L227` for `_invoke_with_fallback_chain`,
    attached to the binding "**must be preserved, not restructured**" contract claim.
  - **M2-I2-06:** `api/project/ai/agent/safety.py:L613` (self-consistency fallback pointer).
- **Unanchored references requiring revision (soft-warn → revise if feasible):**
  - M2-I2-04 — "*`_invoke_with_fallback_chain` (`api/project/ai/agent/safety.py:L227`) …
    must be preserved*" — highest-impact of the three (a binding contract claim referenced
    by bare path, while the adjacent `safety.py:L613` in the same note **is** SHA-anchored).
  - M2-I2-01 — "*Sampling depends on iteration-1 temperature control
    (`api/project/ai/config/models/factory.py:L30`)*" — bare path.
  - M2-I2-06 — "*Falls back to the M2-I2-01 self-consistency signal
    (`api/project/ai/agent/safety.py:L613`)*" — bare path, though the **same** line is
    SHA-anchored in M2-I2-01 and M2-I2-04.
  The inconsistency (same file/line anchored in one issue, bare in another) is what pushes
  this to a `pass-with-concerns` concern rather than a clean pass. Fix by prefixing the
  three bare code paths with `github.inl.gov:SMART/malcolm@4290f3e9:` (see Recommendation 3).
- **High-impact spot-check results (verified at commit `4290f3e9`):**
  - proposal `…:L86-L87` → Goal 4 "*Confidence/abstention … decided in routing code (not by
    prompting), calibrated on held-out data*" — **resolves, exact.** ✓
  - proposal `…:L278-L284` → P3.2 (R2) "*N-sample self-consistency agreement … Ollama
    logprobs are unreliable over the OpenAI-compat endpoint … route to `unknown` or
    escalate … Score precision/recall on the vague + adversarial strata*" — **resolves,
    exact** (and directly substantiates the Hybrid framing). ✓
  - `api/project/ai/agent/safety.py:L613` → `_safety_single_impl` decision point — **resolves.** ✓
  - `api/project/ai/agent/safety.py:L227` → `def _invoke_with_fallback_chain(...)` — **resolves,
    exact** (the "must be preserved" contract is real). ✓
  - `api/project/ai/config/models/factory.py:L30` → `def build_chat_model(...)` (temperature
    control) — **resolves.** ✓
  All spot-checked anchored citations are accurate; the only defect is the missing SHA prefix
  on the three bare code paths, not a wrong path or line.
- **Missing standard references:** None material. The routing/fallback substrate and the
  proposal goals are all cited; no obviously-documented subsystem is touched without a
  reference.

## Recommendations

1. **Reconcile the top-line Goal sentence to the Hybrid resolution.** Update line 22 so the
   Goal names both legs (e.g., "*…driven by the OQ-005 Hybrid signal — token logprobs where
   reliably surfaced, N-sample self-consistency agreement as fallback — calibrated on
   held-out data*"). The augmentation note and issues already carry Hybrid; only the headline
   is stale. (Non-blocking.)
2. **Anchor the three bare code references** by prefixing `github.inl.gov:SMART/malcolm@4290f3e9:`
   — `factory.py:L30` (M2-I2-01), `safety.py:L227` (M2-I2-04, the "must be preserved"
   contract), and `safety.py:L613` (M2-I2-06). This removes the anchored-vs-bare inconsistency
   for the same files. (Non-blocking; clears the `pass-with-concerns` doc trigger.)
3. **Tighten M2-I2-01's Blocks list to its direct successors** `[02, 03, 06]`, dropping the
   transitively-implied `04` and `05`, so Blocks/Blocked-by are strictly symmetric (a clean
   transitive reduction). (Non-blocking; no cycle or missing dependency today.)
4. **Trim M2-I2-02's residual conditional** ("*Only applicable if OQ-005 resolves to … Option A
   or Option C; moot under Option B*") to past tense now that Hybrid is decided, matching the
   already-corrected Open Questions field. (Cosmetic.)
5. **Optional — surface the shared confidence-signal interface** explicitly in M2-I2-06's scope
   (a common contract both the logprob and self-consistency legs implement), so the seam that
   M2-I2-04 consumes ("whichever signal is active") is defined before 04 rather than discovered
   during it. (Optional; can stay folded into 06.)

**Net:** The augmentation is sound, the previously-blocking OQ-005 is resolved and correctly
reflected, and no blocking defect remains — the plan is executable as written. Verdict is
**pass-with-concerns**, driven by the (accepted-convention) sub-8h sizing cap plus the small
doc-anchoring, goal-line, and dependency-symmetry cleanups above. None require another review
round before M2 advances; apply Recommendations 1–3 opportunistically.
