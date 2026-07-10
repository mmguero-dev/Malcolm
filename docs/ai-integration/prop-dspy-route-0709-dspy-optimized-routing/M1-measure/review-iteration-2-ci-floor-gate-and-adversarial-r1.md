---
title: "Review: Iteration 2 — CI Floor Gate and Adversarial Suite"
type: note
permalink: prop-dspy-route-0709/planning/m1-measure/review-iteration-2-ci-floor-gate-and-adversarial
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 2 — CI Floor Gate and Adversarial Suite

**Milestone:** M1 — measure
**Reviewed:** 2026-07-09
**Round:** 1
**Verdict:** needs-revision
**Superseded by:** review-iteration-2-ci-floor-gate-and-adversarial.md (round 2, 2026-07-09)

## Summary

This is a tightly-scoped, well-anchored iteration that fully covers its goal: a
keystone scoring runner feeds an accuracy floor gate + a committed baseline + a
both-sided adversarial gate, all wired into a merge-blocking CI job. Dependency
integrity, ID integrity, label compliance, OQ linkage, vertical slicing, and the
high-impact documentation references are all clean or exemplary. The **sole
blocker** is a sizing-heuristics § 1/§ 2 hard signal: four of five issues are
estimated below the 8-hour 8/80 floor (the fifth straddles it) with **no**
`sizing-rationale:` present — which under the verdict rules and sizing-heuristics
§ 3 is an automatic `needs-revision`. Remediation is one line (add a rationale)
or a light merge; nothing structural is wrong.

## Goal Coverage

**Verdict: covered.** The iteration goal — "a CI job fails a merge on
routing-accuracy regression, including adversarial refusal (attack-success-rate
AND false-abstain-rate)" — is met end-to-end by the issue chain:

- **M1-I2-01** builds the reusable scoring engine (route/param scoring through the
  real `safety_single` path + N-run-median / `failure_score` / `max_errors`
  nondeterminism tolerance). This is the shared foundation both gates consume.
- **M1-I2-03** produces the committed, provenance-bearing baseline JSON and
  calibrates the accuracy `FLOOR`.
- **M1-I2-02** is the accuracy assertion (`assert score >= FLOOR`) that fails a
  merge on routing regression — the P1.2/T2 deliverable.
- **M1-I2-04** is the both-sided adversarial gate (ASR **and** false-abstain),
  the P2.2/T5 deliverable, correctly noting that minimizing one inflates the
  other so both must be asserted.
- **M1-I2-05** wires the CI job that runs both suites and *fails the merge* — the
  headline outcome.

Two soft coverage nuances (not critical gaps):

1. **Demonstration of success criterion 1.** The proposal's success criterion 1
   (L511) is "a deliberately-introduced prompt regression **fails the CI
   eval-floor gate** (demonstrated)". M1-I2-02 cites L511 but no issue or
   acceptance step explicitly *demonstrates* the gate going red on a planted
   regression. Consider making this an acceptance line on M1-I2-02 or M1-I2-05.
2. **Adversarial-threshold provenance.** M1-I2-03 commits/ calibrates the accuracy
   FLOOR, but there is no analogous committed-artifact step for the adversarial
   ASR / false-abstain **budgets** consumed by M1-I2-04. Either fold that
   calibration+commit explicitly into M1-I2-04 or add a note. See Missing Issues.

## Issue Quality

Strong across the board. Every issue carries a clear Description, Labels, Effort,
Blocks / Blocked-by, Open Questions, and Notes with exact file paths and anchored
proposal/ADR line ranges. A developer with Claude assistance could implement each
without material ambiguity. Specific observations:

- **M1-I2-01** is dense (scoring engine + N-run median + `failure_score` /
  `max_errors` + `temp≈0 + seed` best-effort, all consuming the compiled graph),
  but it is the deliberate "factor-out-first" keystone and is well-bounded. The
  Prerequisites note correctly scopes the M2/P3.1 sampling-controls sequencing so
  M1's gate does not depend on M2 — a good, explicit boundary.
- **M1-I2-03 vs M1-I2-02** — the "baseline-diff mechanism the gate reports
  against" is described in I2-03, while the `assert score >= FLOOR` lives in
  I2-02. The split is coherent (artifact/calibration vs assertion) but the two
  descriptions lightly overlap on "what the gate reports"; a one-line note on
  which issue owns the diff/report output would remove all ambiguity.
- **M1-I2-04** clearly states the both-sided requirement and the rationale — no
  ambiguity.
- **M1-I2-05** cleanly separates the infra concern (CI provisions
  `live_llm` model access: small local + Haiku) from writing the assertions.

## Dependency Analysis

**All edges are bidirectionally consistent; no missing, no circular.**

| Issue | Blocks | Blocked-by |
|---|---|---|
| M1-I2-01 | I2-02, I2-03, I2-04 | (x-iter) M1-I1-03, M1-I1-05 |
| M1-I2-02 | I2-05 | I2-01, I2-03 |
| M1-I2-03 | I2-02 | I2-01 |
| M1-I2-04 | I2-05 | I2-01, (x-iter) M1-I1-04 |
| M1-I2-05 | none | I2-02, I2-04 |

- Every "Blocks" edge has its matching "Blocked-by" and vice-versa (I2-01→{02,03,04},
  I2-03→02, I2-02→05, I2-04→05 all reconcile). No dangling or one-directional edges.
- No cycles: the DAG is a clean funnel (I2-01 → {03,04} → {02} → 05).
- **Cross-iteration blocked-by targets verified to exist** in Iteration 1:
  M1-I1-03 (Core stratified routing corpus), M1-I1-04 (Adversarial-`unknown`
  corpus stratum), M1-I1-05 (Param-content scorer `param_score`). Correctly
  labeled "(cross-iteration)".

One dependency worth a second look (non-blocking): **M1-I2-04 is blocked-by
I2-01 and M1-I1-04 only — not by I2-03.** This is correct *if* the adversarial
gate's ASR/false-abstain thresholds are absolute budgets rather than a diff
against a committed baseline. If those thresholds turn out to need a
committed/calibrated artifact analogous to the accuracy FLOOR, an I2-03-style
dependency (or a dedicated step) would emerge. Flagged, not required.

## Effort Assessment

Estimates and the stated ranges:

| Issue | Size | Range | 8/80 status |
|---|---|---|---|
| M1-I2-01 | M | 6–8h | straddles floor (ceiling = 8h) |
| M1-I2-02 | M | 4–6h | **below 8h floor** |
| M1-I2-03 | S | 2–4h | **below 8h floor** |
| M1-I2-04 | M | 4–6h | **below 8h floor** |
| M1-I2-05 | M | 4–6h | **below 8h floor** |

Sum ≈ 25h (matches the header's "≈25h — 4×M + 1×S"). Relative sizing is
reasonable: I2-01 as the largest (keystone), I2-03 as the smallest (baseline
generation reusing I2-01 tooling). Two concerns:

- **Absolute granularity is systematically sub-8h** — see Sizing Assessment; this
  is the blocking finding.
- **Optimism flags (soft):** (a) M1-I2-03's FLOOR calibration must empirically
  characterize the N-run-median variance across CI model(s); 2–4h is tight if
  that requires several full corpus runs. (b) M1-I2-05 provisions **live** LLM
  access in CI (secrets, local-model pull, Haiku API, runtime/cost); if no
  `live_llm` CI lane exists yet, 4–6h is optimistic — this is the iteration's
  highest-variance estimate.
- **Label-range inconsistency (nit):** the `M` label maps to *6–8h* on I2-01 but
  *4–6h* on I2-02/04/05. Pick one M range for consistency.

## Ordering

The implied order is sound and already expresses the available parallelism:

1. **M1-I2-01** (keystone) — after M1-I1-03/05 land.
2. **M1-I2-03** and **M1-I2-04** can proceed in parallel once I2-01 is done
   (I2-04 also needs M1-I1-04).
3. **M1-I2-02** after I2-01 + I2-03.
4. **M1-I2-05** last (needs I2-02 + I2-04).

Critical path: I2-01 → I2-03 → I2-02 → I2-05 (~20h); I2-04 runs alongside the
I2-03→I2-02 branch. For a solo executor the parallelism is latent rather than
exploitable, but the DAG is correctly drawn and leaves no false serialization.

## Risks

- **CI eval-floor flakiness from LLM nondeterminism** — the central risk, and
  well-mitigated in-plan (N-run median, `failure_score`/`max_errors`, temp≈0+seed).
  The Prerequisites note correctly surfaces the cross-milestone sequencing risk
  that true `temperature`/`seed` reproducibility is only *hardened* by M2/P3.1;
  M1 relies on best-effort sampling + median tolerance. Good, explicit, non-OQ.
- **FLOOR calibration knife-edge** — too tight → chronic red; too loose → misses
  the ADR-007-class 10/14→3/14 regression. Quality of I2-03 gates the whole
  iteration's value.
- **Live-LLM CI provisioning (I2-05)** — highest operational risk: runner model
  access, API secrets, pull latency/cost, and the possibility that CI itself
  becomes nondeterministic. Confirm a `live_llm` CI lane exists or budget for it.
- **Adversarial thresholds lack an explicit committed artifact** (see Dependency
  Analysis / Missing Issues) — risk that budgets are set ad hoc and drift.
- **Upstream dependency** — the entire iteration is inert until Iteration 1 ships
  the corpus + scorer; correctly modeled as cross-iteration blocked-by.

## Missing Issues

No missing issue rises to a critical-gap level. Candidates to consider (all minor):

1. **Regression-demonstration acceptance** — an explicit step proving a planted
   prompt regression turns the gate red (success criterion 1 / L511). Best folded
   into M1-I2-02 or M1-I2-05 acceptance rather than a new issue.
2. **Adversarial budget artifact** — a committed/versioned ASR + false-abstain
   budget (parallel to M1-I2-03's FLOOR), or an explicit note that these live
   inside M1-I2-04.
3. **Gate operations note (optional)** — how to re-baseline auditably and how to
   read a red gate. Arguably out of M1 scope; mentioning for completeness.

## OQ Bidirectional Linkage Check

**PASS (vacuously — this iteration references no OQ).**

- Every issue (M1-I2-01…05) declares `Open Questions: none`. Confirmed no issue
  references any OQ, so there is no issue→OQ edge to reconcile.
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
iteration, sequential, and conform to the `M<X>-I<N>-<seq>` format. No collisions
or format errors. (Consistent with the milestone-index's "IDs globally unique,
verified" claim.)

## Sizing Assessment

- **Issue count:** 5 (target 1–1.5 × team, or 6–10 absent team sizing). With the
  provided team context — solo dev + Claude, ~4–8 issues/iteration — 5 sits
  comfortably inside the operating band and well clear of the `< 3` / `> 10` hard
  signals. **No count violation.** (It is one below the generic 6–10 band, but
  the team-sized band governs and 5 is in-band.)
- **Granularity outliers (8/80) — HARD SIGNAL:** M1-I2-02 (4–6h), M1-I2-03 (2–4h),
  M1-I2-04 (4–6h), M1-I2-05 (4–6h) are all **below the 8-hour floor**; M1-I2-01
  (6–8h) straddles it. This is a systematic sub-8h pattern — the PMBOK 8/80 rule
  and sizing-heuristics § 2 flag every one of these as a merge candidate ("under
  8h = administrative overhead exceeds execution value"). All issues *are*
  estimated (no INVEST-Estimable violation) and none exceed 80h.
- **Vertical slicing:** PASS. "CI Floor Gate and Adversarial Suite" names a
  shippable outcome (a merge-blocking gate), not an architectural layer.
- **Noun test:** PASS. Runner / gate / baseline / gate are outcome-nouns. Minor:
  M1-I2-05 "…job wiring" leans gerund but reads as an artifact ("the wired CI
  job"); acceptable.
- **`sizing-rationale:` entries present:** **NONE** — neither in the iteration
  frontmatter nor inline on any issue. Under sizing-heuristics § 3 ("violation AND
  no rationale → automatic needs-revision") and the reviewer verdict rules, the
  sub-8h hard signal with no rationale forces `needs-revision`.

**Disposition:** This is a low-effort fix, not a structural defect. Either:
(a) add a one-line iteration-frontmatter `sizing-rationale:` acknowledging the
intentional sub-8h granularity (e.g., AI-assisted solo work is deliberately
right-sized at 2–8h to stay checkpointable within a ~3-day iteration; the 8/80
floor is a human-team heuristic that would over-bundle these); **or** (b) merge
to reach ≥8h granularity — e.g., fold M1-I2-03 (baseline) into M1-I2-02 (gate)
to make one ~6–10h accuracy-gate issue, yielding a 4-issue iteration.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** YES — "Cross-cutting doc references
  (form-at-time-of-reference)" lists 5 references, and per-issue Notes add more.
- **Reference inventory:** 5 preamble + 8 per-issue-Notes citations ≈ 13
  reference tokens across the file, resolving to ~8 distinct targets.
  - **Fully anchored** (`github.inl.gov:SMART/malcolm@4290f3e9:<path>:L…`):
    Proposal P1.2 L193-L201, Proposal P2.2 L243-L249, ADR-007 L354 (preamble +
    repeated in I2-02/I2-05), Proposal L199-L201 (I2-01), Proposal L511 (I2-02),
    Proposal L246-L249 (I2-04). All carry the SHA. ✓
  - **Unanchored:** two source-code locators — `api/project/ai/agent/safety.py:613`
    and `:125` (preamble, repeated in I2-01 and I2-04) — carry **no commit SHA**,
    so they violate the in-repo permalink format despite the preamble's
    "form-at-time-of-reference" header. Plus three **ellipsis-abbreviated** proposal
    refs — `…dspy-optimized-routing-07-09-2026.md:L505` (I2-03),
    `…:L514` (I2-04), `…:L211` (I2-05) — that elide the SHA via "…" and rely on
    the reader prepending the prefix established elsewhere in the file.
- **Unanchored references requiring revision (soft):**
  - M1-I2-01 / M1-I2-04 / preamble — `safety.py:613` and `safety.py:125` (no SHA).
  - M1-I2-03 — `…:L505`; M1-I2-04 — `…:L514`; M1-I2-05 — `…:L211` (SHA elided).
  These are soft warns (pass-with-concerns class), **not** independent blockers:
  the safety.py entries are code locators, not "MUST use / established convention"
  claims, and they mirror the proposal's own citation convention. Fix by anchoring
  the safety.py refs with `@<sha>` and expanding the three "…" refs to the full
  form so each is standalone-verifiable.
- **High-impact spot-check results (all resolve at `4290f3e9`):**
  - Proposal L193-L201 (P1.2/T2, defines the gate + "extends ADR-007") — **PASS**.
  - Proposal L243-L249 (P2.2/T5, the binding both-sided gate requirement) — **PASS**.
  - ADR-007 L354 (the P7.1 acceptance gate this "extends, not replaces") —
    **PASS** (resolves into the P7.1 acceptance-threshold section).
  - `safety.py:613` (`_safety_single_impl`) and `:125` (`_SAFETY_SUFFIX`) —
    **PASS** on resolution at both `4290f3e9` and the current worktree, but
    unanchored as cited.
  - Proposal L511 (success criterion 1) and L505 (FLOOR/nondeterminism
    mitigation) — **PASS**.
- **Missing standard references:** none. The subsystems touched (eval harness, CI,
  routing) are governed by the ADR-007 gate and the proposal, both cited. None of
  the dimension-15 "obvious-standard" subsystems (TLS, ingress, secrets, CNPG,
  observability) apply here, so no missing-preamble flag.

## Recommendations

1. **[Blocking — resolves the verdict]** Address the 8/80 sub-8h granularity hard
   signal on M1-I2-02/03/04/05 (and the straddling M1-I2-01). Either add a
   one-line `sizing-rationale:` to the iteration frontmatter justifying the
   intentional sub-8h, AI-assisted-solo granularity, **or** merge — e.g., fold
   **M1-I2-03** (baseline/FLOOR) into **M1-I2-02** (accuracy gate) to form one
   ~6–10h issue, producing a 4-issue iteration at ≥8h granularity.
2. **[Non-blocking — fold into the same revision]** Anchor the two `safety.py`
   references (`:613`, `:125`) with `@<sha>` and expand the three ellipsis-
   abbreviated proposal refs (M1-I2-03 L505, M1-I2-04 L514, M1-I2-05 L211) to the
   full `github.inl.gov:SMART/malcolm@4290f3e9:…` form, honoring the preamble's
   "form-at-time-of-reference" promise.
3. **[Non-blocking]** Add an explicit acceptance line demonstrating that a
   deliberately-introduced prompt regression turns the gate red (success
   criterion 1 / proposal L511) — on M1-I2-02 or M1-I2-05.
4. **[Non-blocking]** Clarify where the adversarial ASR / false-abstain **budgets**
   are committed/calibrated — either an explicit step or a note inside M1-I2-04
   (parallel to M1-I2-03's accuracy FLOOR).
5. **[Non-blocking]** Normalize the `M` effort-label range (6–8h on M1-I2-01 vs
   4–6h elsewhere) to a single M band for internal consistency.
6. **[Non-blocking]** Confirm a `live_llm` CI lane (runner model access, Haiku
   secret, local-model pull) exists before committing M1-I2-05's 4–6h estimate;
   it is the iteration's highest-variance item.
