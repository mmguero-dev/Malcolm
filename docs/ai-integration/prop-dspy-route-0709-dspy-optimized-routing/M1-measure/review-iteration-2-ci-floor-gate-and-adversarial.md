---
title: "Review: Iteration 2 — CI Floor Gate and Adversarial Suite"
type: note
permalink: prop-dspy-route-0709/planning/m1-measure/review-iteration-2-ci-floor-gate-and-adversarial
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 2 — CI Floor Gate and Adversarial Suite

**Milestone:** M1 — measure
**Reviewed:** 2026-07-09
**Round:** 2
**Verdict:** pass-with-concerns

## Summary

Round 1's sole blocker — a Section-1 8/80 sub-floor granularity signal (four of
five issues under 8h, the fifth straddling) with **no** `sizing-rationale:` — has
been resolved: a frontmatter `sizing-rationale:` is now present and plausible. The
sub-8h granularity is still a genuine Section-1 target violation, but with a
matching, plausible rationale it caps at `pass-with-concerns` per
sizing-heuristics § 3 (not a clean `pass`). Everything else the iteration does —
goal coverage, dependency integrity, ID integrity, label compliance, OQ linkage,
vertical slicing, high-impact doc-reference resolution — remains clean or
exemplary. The only remaining non-blocking concerns are the same soft
documentation-anchoring warnings noted in Round 1 (unanchored `safety.py` code
locators + three ellipsis-abbreviated proposal refs).

## Goal Coverage

**Verdict: covered.** No change from Round 1 (the issue set is unchanged). The
iteration goal — "a CI job fails a merge on routing-accuracy regression,
including adversarial refusal (attack-success-rate AND false-abstain-rate)" — is
met end-to-end:

- **M1-I2-01** builds the reusable scoring engine (route/param scoring through
  the real `safety_single` path + N-run-median / `failure_score` / `max_errors`
  nondeterminism tolerance) — the shared foundation both gates consume.
- **M1-I2-03** produces the committed, provenance-bearing baseline JSON and
  calibrates the accuracy `FLOOR`.
- **M1-I2-02** is the accuracy assertion (`assert score >= FLOOR`) that fails a
  merge on routing regression — the P1.2/T2 deliverable.
- **M1-I2-04** is the both-sided adversarial gate (ASR **and** false-abstain),
  the P2.2/T5 deliverable, correctly noting that minimizing one inflates the
  other so both must be asserted.
- **M1-I2-05** wires the CI job that runs both suites and *fails the merge* — the
  headline outcome.

Two soft coverage nuances carry over from Round 1 (neither critical, neither
blocking):

1. **Demonstration of success criterion 1.** Proposal L511 requires a
   *demonstrated* red gate on a deliberately-introduced prompt regression.
   M1-I2-02 cites L511 but no issue carries an explicit acceptance step that
   demonstrates it. Best folded into M1-I2-02 or M1-I2-05 acceptance.
2. **Adversarial-threshold provenance.** M1-I2-03 commits/calibrates the accuracy
   FLOOR, but there is no analogous committed-artifact step for the adversarial
   ASR / false-abstain **budgets** consumed by M1-I2-04. Fold that calibration +
   commit into M1-I2-04 or add a note (see Missing Issues).

## Issue Quality

Strong across the board; unchanged from Round 1. Every issue carries a clear
Description, Labels, Effort, Blocks / Blocked-by, Open Questions, and Notes with
exact file paths and anchored proposal/ADR line ranges. A developer with Claude
assistance could implement each without material ambiguity.

- **M1-I2-01** is dense (scoring engine + N-run median + `failure_score` /
  `max_errors` + `temp≈0 + seed` best-effort) but is the deliberate
  "factor-out-first" keystone and is well-bounded. The Prerequisites note
  correctly scopes the M2/P3.1 sampling-controls sequencing so M1's gate does not
  depend on M2 — a good, explicit boundary.
- **M1-I2-03 vs M1-I2-02** — a light description overlap on "what the gate
  reports" (I2-03 owns the baseline-diff mechanism, I2-02 owns the
  `assert score >= FLOOR`). The split is coherent; a one-line note on which issue
  owns the diff/report output would remove all residual ambiguity.
- **M1-I2-04** states the both-sided requirement and its rationale unambiguously.
- **M1-I2-05** cleanly separates the infra concern (CI provisions `live_llm`
  model access: small local + Haiku) from writing the assertions.

## Dependency Analysis

**All edges bidirectionally consistent; no missing, no circular.** Unchanged from
Round 1.

| Issue | Blocks | Blocked-by |
|---|---|---|
| M1-I2-01 | I2-02, I2-03, I2-04 | (x-iter) M1-I1-03, M1-I1-05 |
| M1-I2-02 | I2-05 | I2-01, I2-03 |
| M1-I2-03 | I2-02 | I2-01 |
| M1-I2-04 | I2-05 | I2-01, (x-iter) M1-I1-04 |
| M1-I2-05 | none | I2-02, I2-04 |

- Every "Blocks" edge has its matching "Blocked-by" and vice-versa
  (I2-01→{02,03,04}, I2-03→02, I2-02→05, I2-04→05 all reconcile). No dangling or
  one-directional edges.
- No cycles: the DAG is a clean funnel (I2-01 → {03,04} → 02 → 05).
- **Cross-iteration blocked-by targets exist** in Iteration 1: M1-I1-03 (core
  routing corpus), M1-I1-04 (adversarial-`unknown` stratum), M1-I1-05
  (`param_score` scorer). Correctly labeled "(cross-iteration)".

Non-blocking, carried over: **M1-I2-04 is blocked-by I2-01 and M1-I1-04 only —
not by I2-03.** Correct *if* the adversarial ASR/false-abstain thresholds are
absolute budgets rather than a diff against a committed baseline. If those
budgets turn out to need a committed/calibrated artifact analogous to the FLOOR,
an I2-03-style dependency would emerge. Flagged, not required.

## Effort Assessment

Estimates unchanged from Round 1:

| Issue | Size | Range | 8/80 status |
|---|---|---|---|
| M1-I2-01 | M | 6–8h | straddles floor (ceiling = 8h) |
| M1-I2-02 | M | 4–6h | below 8h floor |
| M1-I2-03 | S | 2–4h | below 8h floor |
| M1-I2-04 | M | 4–6h | below 8h floor |
| M1-I2-05 | M | 4–6h | below 8h floor |

Sum ≈ 25h (matches the header "≈25h — 4×M + 1×S"). Relative sizing is reasonable
(I2-01 largest as keystone; I2-03 smallest, reusing I2-01 tooling). The systematic
sub-8h absolute granularity is now **justified** by the added `sizing-rationale:`
— see Sizing Assessment. Residual soft optimism flags (unchanged, non-blocking):

- **M1-I2-03** FLOOR calibration must empirically characterize N-run-median
  variance across CI model(s); 2–4h is tight if that needs several full corpus
  runs.
- **M1-I2-05** provisions **live** LLM access in CI (secrets, local-model pull,
  Haiku API, cost); if no `live_llm` CI lane exists yet, 4–6h is optimistic —
  the iteration's highest-variance estimate.
- **Label-range nit:** `M` maps to *6–8h* on I2-01 but *4–6h* on I2-02/04/05.
  Pick one M range for internal consistency.

## Ordering

Sound and already expresses the available parallelism; unchanged:

1. **M1-I2-01** (keystone) — after M1-I1-03/05 land.
2. **M1-I2-03** and **M1-I2-04** in parallel once I2-01 is done (I2-04 also needs
   M1-I1-04).
3. **M1-I2-02** after I2-01 + I2-03.
4. **M1-I2-05** last (needs I2-02 + I2-04).

Critical path: I2-01 → I2-03 → I2-02 → I2-05 (~20h); I2-04 runs alongside the
I2-03→I2-02 branch. For a solo executor the parallelism is latent rather than
exploitable, but the DAG is correctly drawn with no false serialization.

## Risks

- **CI eval-floor flakiness from LLM nondeterminism** — central risk, well
  mitigated in-plan (N-run median, `failure_score`/`max_errors`, temp≈0+seed).
  The Prerequisites note correctly surfaces the cross-milestone sequencing risk
  that true `temperature`/`seed` reproducibility is only *hardened* by M2/P3.1;
  M1 relies on best-effort sampling + median tolerance. Good, explicit, non-OQ.
- **FLOOR calibration knife-edge** — too tight → chronic red; too loose → misses
  the ADR-007-class 10/14→3/14 regression. Quality of I2-03 gates the iteration's
  value.
- **Live-LLM CI provisioning (I2-05)** — highest operational risk: runner model
  access, API secrets, pull latency/cost, and the possibility CI itself becomes
  nondeterministic. Confirm a `live_llm` CI lane exists or budget for it.
- **Adversarial thresholds lack an explicit committed artifact** (see Dependency
  Analysis / Missing Issues) — risk that budgets are set ad hoc and drift.
- **Upstream dependency** — the iteration is inert until Iteration 1 ships the
  corpus + scorer; correctly modeled as cross-iteration blocked-by.

## Missing Issues

No missing issue rises to a critical-gap level. Minor candidates (unchanged):

1. **Regression-demonstration acceptance** — an explicit step proving a planted
   prompt regression turns the gate red (success criterion 1 / L511). Best folded
   into M1-I2-02 or M1-I2-05 acceptance rather than a new issue.
2. **Adversarial budget artifact** — a committed/versioned ASR + false-abstain
   budget (parallel to M1-I2-03's FLOOR), or an explicit note that these live
   inside M1-I2-04.
3. **Gate operations note (optional)** — how to re-baseline auditably and how to
   read a red gate. Arguably out of M1 scope; noted for completeness.

## OQ Bidirectional Linkage Check

**PASS (vacuously — this iteration references no OQ).**

- Every issue (M1-I2-01…05) declares `Open Questions: none`. No issue→OQ edge
  exists to reconcile.
- Reverse direction verified against `open-questions/index.md`: no active or
  deferred OQ's `blocks-issues` points into this iteration:
  - OQ-001 → M1-I1-02, M1-I1-03 (Iteration 1) — not here.
  - OQ-002 → M3-I2-05 (M3) — not here.
  - OQ-003 → M1-I3-04, M1-I3-05 (Iteration 3) — not here.
  - OQ-005 → M2-I2-01, M2-I2-02 (M2) — not here.
  - OQ-004 → deferred / non-blocking — no linkage.
- Note: OQ-002/OQ-005 block `*-I2-*` IDs but in **M3/M2**, not M1 — no collision
  with this iteration's `M1-I2-*` IDs.

No mismatches. This dimension does not force a verdict.

## Label Compliance

**PASS.** All labels used resolve to `labels.md`:

- `eval-harness`, `python`, `routing` — initiative extensions ✓
- `testing`, `configuration`, `security`, `infrastructure` — generic set ✓

No unknown labels.

## Issue ID Integrity

**PASS.** IDs `M1-I2-01`, `-02`, `-03`, `-04`, `-05` are unique within the
iteration, sequential, and conform to `M<X>-I<N>-<seq>`. No collisions or format
errors.

## Sizing Assessment

- **Issue count:** 5 (target 1–1.5 × team, or 6–10 absent team sizing). With the
  provided team context — solo dev + Claude, ~4–8 issues/iteration — 5 sits
  comfortably inside the operating band and clear of the `< 3` / `> 10` hard
  signals. **No count violation.**
- **Granularity outliers (8/80):** M1-I2-02 (4–6h), M1-I2-03 (2–4h), M1-I2-04
  (4–6h), M1-I2-05 (4–6h) are all **below the 8-hour floor**; M1-I2-01 (6–8h)
  straddles it. This remains a genuine Section-1 target violation (PMBOK 8/80 /
  sizing-heuristics § 2). All issues *are* estimated (no INVEST-Estimable
  violation) and none exceed 80h.
- **Vertical slicing:** PASS. "CI Floor Gate and Adversarial Suite" names a
  shippable outcome (a merge-blocking gate), not an architectural layer.
- **Noun test:** PASS. Runner / gate / baseline / gate are outcome-nouns.
  M1-I2-05 "…job wiring" leans gerund but reads as an artifact ("the wired CI
  job"); acceptable.
- **`sizing-rationale:` entries present — RESOLVED (Round 1 blocker):** an
  iteration-frontmatter `sizing-rationale:` is now present. **Disposition:
  plausible.** It:
  - correctly identifies the violation (all issues below the PMBOK 8/80 lower
    bound, ~2–8h) and invokes the § 3 escape hatch explicitly;
  - grounds the sub-8h granularity in a **verified** initiative-wide convention
    — the cited M3-I1 iteration carries the same rationale (and M3-I1's own text
    states it is "intentional and consistent across the initiative (mirrors
    M1-I1)"), and the sibling M1-I1 iteration uses a near-identical rationale, so
    the "documented convention" claim is not hand-waved;
  - makes an INVEST-Independence argument (each issue is a distinct
    independently-reviewable outcome across the scoring-runner / accuracy-gate /
    baseline / adversarial-gate / CI-job seams; merging would blur them) — which
    matches the actual 5-issue decomposition;
  - checks the two quantitative claims: total ≈ 25h ≈ one 8/80 work package
    (matches the header), and no issue exceeds the ⅓-iteration-capacity cap
    (⅓ × ~25h ≈ 8.3h; the largest issue M1-I2-01 tops out at 8h, under the cap).

  Per sizing-heuristics § 3 ("violation AND matching `sizing-rationale:` →
  verdict at most `pass-with-concerns` if the rationale is plausible"), the
  plausible rationale removes the automatic `needs-revision` and caps the verdict
  at `pass-with-concerns`. It does not license a clean `pass`, because the
  Section-1 target violation itself still stands (it is justified, not absent).

## Documentation References (v1.1+)

- **Iteration-level preamble present:** YES — "Cross-cutting doc references
  (form-at-time-of-reference)" lists 5 references, and per-issue Notes add more.
- **Reference inventory:** ~13 reference tokens across the file (5 preamble +
  ~8 per-issue Notes), resolving to ~8 distinct targets.
  - **Fully anchored** (`github.inl.gov:SMART/malcolm@4290f3e9:<path>:L…`):
    Proposal P1.2 L193-L201, Proposal P2.2 L243-L249, ADR-007 L354 (preamble +
    repeated in I2-02/I2-05), Proposal L199-L201 (I2-01), Proposal L511 (I2-02),
    Proposal L246-L249 (I2-04). All carry the SHA. ✓
  - **Unanchored:** two source-code locators — `api/project/ai/agent/safety.py:613`
    and `:125` (preamble, repeated in I2-01 / I2-04) — carry **no commit SHA**, so
    they violate the in-repo permalink format despite the "form-at-time-of-
    reference" header. Plus three **ellipsis-abbreviated** proposal refs —
    `…dspy-optimized-routing-07-09-2026.md:L505` (I2-03), `…:L514` (I2-04),
    `…:L211` (I2-05) — that elide the SHA via "…" and rely on the reader
    prepending the prefix established elsewhere in the file.
- **Unanchored references requiring revision (soft, non-blocking):**
  - preamble / M1-I2-01 / M1-I2-04 — `safety.py:613`, `safety.py:125` (no SHA).
  - M1-I2-03 — `…:L505`; M1-I2-04 — `…:L514`; M1-I2-05 — `…:L211` (SHA elided).
  These are pass-with-concerns-class soft warns, **not** independent blockers: the
  `safety.py` entries are code locators, not "MUST use / established convention"
  claims, and they mirror the proposal's own citation convention. Fix by anchoring
  the `safety.py` refs with `@<sha>` and expanding the three "…" refs to the full
  standalone form.
- **High-impact spot-check results (re-verified this round; all resolve at
  `4290f3e9`):**
  - Proposal L193-L201 (P1.2/T2 — defines the gate, "extends ADR-007 P7.1",
    temp≈0+seed, N-run median) — **PASS**.
  - Proposal L243-L249 (P2.2/T5 — binding both-sided ASR + false-abstain gate,
    cites `_SAFETY_SUFFIX` at safety.py:125) — **PASS**.
  - ADR-007 L354 (the P7.1 acceptance gate this "extends, not replaces") —
    **PASS** (resolves into the P7.1 acceptance-threshold section).
  - `safety.py:613` (`_safety_single_impl`) and `:125` (`_SAFETY_SUFFIX`) —
    **PASS** on resolution in the current worktree, but unanchored as cited.
- **Missing standard references:** none. The subsystems touched (eval harness, CI,
  routing) are governed by the ADR-007 gate and the proposal, both cited. None of
  the dimension-15 "obvious-standard" subsystems (TLS, ingress, secrets, CNPG,
  observability) apply here, so no missing-preamble flag.

## Recommendations

1. **[Round-1 blocker — RESOLVED]** The missing `sizing-rationale:` is now present
   and plausible; no further action required on the sizing dimension. The rationale
   text is immutable once this review completes (sizing-heuristics § 3) — edit only
   by re-running the review.
2. **[Non-blocking]** Anchor the two `safety.py` references (`:613`, `:125`) with
   `@<sha>` and expand the three ellipsis-abbreviated proposal refs (M1-I2-03 L505,
   M1-I2-04 L514, M1-I2-05 L211) to the full
   `github.inl.gov:SMART/malcolm@4290f3e9:…` form, honoring the preamble's
   "form-at-time-of-reference" promise.
3. **[Non-blocking]** Add an explicit acceptance line demonstrating a
   deliberately-introduced prompt regression turns the gate red (success criterion
   1 / proposal L511) — on M1-I2-02 or M1-I2-05.
4. **[Non-blocking]** Clarify where the adversarial ASR / false-abstain **budgets**
   are committed/calibrated — an explicit step or a note inside M1-I2-04 (parallel
   to M1-I2-03's accuracy FLOOR).
5. **[Non-blocking]** Normalize the `M` effort-label range (6–8h on M1-I2-01 vs
   4–6h elsewhere) to a single M band.
6. **[Non-blocking]** Confirm a `live_llm` CI lane (runner model access, Haiku
   secret, local-model pull) exists before committing M1-I2-05's 4–6h estimate;
   it is the iteration's highest-variance item.
