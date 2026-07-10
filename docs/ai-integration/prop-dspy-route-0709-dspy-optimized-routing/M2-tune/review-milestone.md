---
title: "Milestone Review: M2 — tune"
type: note
permalink: prop-dspy-route-0709/planning/m2-tune/review-milestone
tags: [planning-review, milestone-review, milestone-2]
---

# Milestone Review: M2 — tune

**Reviewed:** 2026-07-09
**Verdict:** needs-iteration-revision → **CLEARED to `ready` (Phase 7, 2026-07-09)**

> **Post-review clearance (Phase 7, 2026-07-09):** the sole verdict driver — the
> mandatory open-OQ gate on **OQ-005** — was resolved by rcooley to **Hybrid**
> (logprobs-where-reliable + N-sample self-consistency fallback). The pre-shaping
> risk this review flagged was addressed: M2-I2 was augmented (new issue
> **M2-I2-06** logprob path + reliability detection; calibration M2-I2-03 widened to
> both paths; per-path eval) and re-reviewed at **round 3 → `pass-with-concerns`**.
> With the OQ resolved and the plan-quality assessment below unchanged (the
> augmentation is contained within M2-I2, no iteration-boundary or cross-iteration
> dependency shift), **M2 advances to `ready`.**

## Summary

**Plan quality and OQ-gate status are separated deliberately below, because they point in opposite directions.**

On plan quality alone, M2 is execution-ready. All three iterations passed their round-2 iteration reviews at `pass-with-concerns`; the three iteration goals cover 100% of the milestone goal with no gaps and no overlaps; cross-iteration dependencies are minimal, acyclic, and bidirectionally consistent; issue counts are balanced (5/5/4); every load-bearing standard (the proposal) is SHA-anchored; and each iteration carries a plausible, independently-verified `sizing-rationale:` for the systematic sub-8h granularity. No restructuring is warranted and no iteration boundary is mis-drawn.

The verdict is nonetheless **`needs-iteration-revision`, driven solely by the mandatory OQ gate (dimension 6)**: **OQ-005** (`blocks-milestones: [M2]`) is `open`, and `M2-tune/risk-acceptance-log.md` does not exist — so there is no override to carry the milestone to `ready-with-override`. The gate mechanically forecloses both `ready` and `ready-with-override`. This is not a quality defect in the iteration files; it is an unresolved decision plus a missing override record. Remediation is one of: (a) `rcooley` resolves OQ-005 (chooses the confidence signal source), or (b) an authorized override is recorded in `M2-tune/risk-acceptance-log.md`. A compounding plan risk raises the stakes on that choice: the milestone goal, the iteration-2 goal, its ~22h estimate, and four of five I2 issue titles are all **pre-shaped for OQ-005 Option A (N-sample self-consistency)** while the OQ that is supposed to *decide* A-vs-B-vs-C is still open — so a pure-logprobs (Option B) resolution would force genuine revision of iteration 2 (rewrite M2-I2-01, drop M2-I2-02). See Open-Question Blocking Status.

## Goal Coverage Analysis

The milestone goal decomposes into six clauses; every clause maps to an issue, with no orphan clause and no orphan issue:

| Goal clause | Iteration / issue |
|---|---|
| `temperature`/`seed`/`structured_output` honored by `build_chat_model` | I1 — M2-I1-01 (card fields), M2-I1-02 (factory pass-through, all 3 provider branches), M2-I1-03 (`structured_output` honored) |
| single-vs-two-step-vs-router bakeoff | I1 — M2-I1-05 (+ M2-I1-04 temperature-variance sweep / near-temp-0 baseline) |
| N-sample self-consistency abstention calibrated (on held-out data) | I2 — M2-I2-01 (signal), M2-I2-03 (held-out calibration), M2-I2-04 (abstain/escalate in routing code), M2-I2-05 (precision/recall on vague+adversarial) |
| offline spike reproducing `route_score` | I3 — M2-I3-02 (throwaway spike) |
| typed `dspy.Signature` + shared `route_metric` | I3 — M2-I3-03 (Signature), M2-I3-04 (`route_metric`, same scorer as M1 P1.3) |
| dev-only hash-pinned `dspy`/`litellm` group | I3 — M2-I3-01 (`uv add --group dev`, `litellm<=1.82.6`) |

Coverage is complete. Two things worth naming (neither a hole):

- **The goal's own wording pre-commits to Option A.** "N-sample self-consistency abstention calibrated" bakes OQ-005's *leaning* into the milestone definition, even though OQ-005 is the artifact meant to decide the signal source. This is a plan-coherence tension, not a coverage gap — see Open-Question Blocking Status and Recommendation 2.
- **Runtime-purity is only half-scoped here, by design.** M2-I3-01 dev-scopes the `dspy`/`litellm` group at creation but explicitly defers the P6.3 runtime-purity *verification* to M3 (the invariant cannot be checked until the M3 runtime-image build). Correct sequencing; disclosed in the issue.

## Iteration Sequencing

Order (I1 → I2 → I3) is sound for solo-sequential execution:

- **I1 before I2 is mandatory.** M2-I2-01 is `Blocked-by M2-I1-02` (N-sample self-consistency needs the factory temperature control). Hard edge.
- **I3 is order-independent of I1 and I2.** Its Prerequisites state it "shares no source with them" — it is the DSPy *offline* lane and depends only on M1 (corpus + P1.3 scorer). It is placed third but could run first, last, or concurrently with I1/I2 without harm. In a solo lane the practical parallelism is moot, so scheduling it third is a fine, low-risk default.

No reordering required. The only genuine parallelism opportunity (I3 ∥ {I1,I2}) is left available rather than serialized by a spurious edge — correct.

## Cross-Iteration Dependencies

Intra-M2 edges are sparse and clean:

```
M1 ──(corpus, P1.3 scorer, CI floor, adversarial strata)──> all of M2

I1:  01 → 02 → {03, 04} → 05
                 │
                 └─(hard)─> I2:01 → 02 → 03 → 04 → 05
        04 ┄┄(soft data)┄> I2:02        (near-temp-0 baseline)

I3:  01 → 02 → 03 → 04     (independent lane; only M1 upstream)
```

- **Hard cross-iteration edge:** M2-I1-02 `Blocks M2-I2-01`; M2-I2-01 `Blocked-by M2-I1-02`. Bidirectionally declared and verified in both iteration reviews. ✓
- **Soft (undeclared) cross-iteration edge:** M2-I1-04's near-temp-0 baseline feeds M2-I2-02's latency-vs-reproducibility comparison. Present in prose in both files but **not** declared as a hard `Blocked-by` edge. Both iteration reviews judged this acceptable ("promote to an explicit edge only if it truly gates the latency comparison"). At the milestone level I concur it is non-blocking, but it is the one hidden dependency in the milestone and should be promoted to an explicit edge if M2-I2-02 cannot start without the concrete near-temp-0 number.
- **No hidden I3 coupling.** I3-04 (`route_metric`) and I1-04/05 (harness sweep/bakeoff) both reuse the M1 P1.3 scorer, but independently and for different consumers — not a within-M2 build dependency and not a scope overlap.

No cycles anywhere.

## Iteration Review Summary

All three current reviews are Round 2, verdict `pass-with-concerns`, each after a round-1 `needs-revision` that was remediated.

- **I1 (sampling-controls-and-strategy-bakeoff).** Round-1 blocker (missing `sizing-rationale:`) **fixed and verified**. Standing concerns, all non-blocking: (1) sub-8h granularity on all 5 issues, carried by the rationale; (2) **M2-I1-05 sits at exactly the ⅓-capacity cap (7h = ⅓ × 21h)** *and* carries the open clause "add a minimal harness variant if one does not already exist" — if the router-then-params arm must be built, it breaches the cap and invalidates the rationale's ⅓-cap claim, forcing a re-size + re-review; (3) the `safety.py:L613` anchor is slightly coarse (cosmetic). **Outstanding but non-blocking.**
- **I2 (confidence-and-abstention).** Round-1 blocker (missing `sizing-rationale:`) **fixed and verified**. Standing concerns: (1) **two unanchored code references carried over** — `factory.py:L30` and `safety.py:L227`, the latter backing a MUST-preserve `_invoke_with_fallback_chain` / `fallback_chain` contract; these are the *only* reason the round is `pass-with-concerns` not clean `pass`; (2) **OQ-005 pre-shaping (highest execution risk in the milestone)** — see gate section; (3) thin held-out strata for calibration (~few dozen vague/adversarial examples) may make thresholds noisy; (4) no guard test asserting the fallback-contract preservation. **All non-blocking at the iteration level; item (2) is the milestone-level driver via the OQ gate.**
- **I3 (dspy-offline-foundation).** **Both** round-1 blockers (missing `sizing-rationale:` and the M2-I3-04 dependency asymmetry) **fixed and verified** — dependency graph is now fully bidirectionally symmetric. Standing concerns: (1) sub-8h granularity carried by the rationale; (2) the rationale's cross-reference ("documented in the M3-I1 iteration and the sibling `prop-langgraph-0513` tree") is itself unanchored (soft, frontmatter-only); (3) an optional `route_metric` == M1-P1.3 parity assertion. **All optional polish; nothing outstanding blocks.**

Net: every round-1 blocker across the milestone is closed. The residue is a consistent set of non-blocking `pass-with-concerns`-class items — none of which, individually or together, forces a verdict below `ready` on plan-quality grounds.

## Cumulative Effort Assessment

| Iteration | Issues | Sum | ⅓-cap | Largest issue |
|---|---|---|---|---|
| I1 | 5 | ~21h | 7.0h | M2-I1-05 (7h — **at** cap) |
| I2 | 5 | ~22h | ~7.3h | 5h (M2-I2-01/03/04) |
| I3 | 4 | ~18h | 6.0h | 5h |
| **M2** | **14** | **~61h (~7.5d)** | — | — |

~61h ≈ 7.5 focused solo-dev days ≈ 2–3 calendar weeks for a solo dev + Claude. Realistic and comfortably inside a milestone envelope (§1 target 6–12 weeks / 2–5 iterations). No stated deadline to breach.

The milestone-index Effort Reconciliation explicitly flags M2's granular sum (~61h) as **~2× the proposal's compressed P3+P4 estimate (~3–4d)**, and routes that flag to *this* Phase-6 review. Disposition: the granular figure is the more honest post-decomposition number; the proposal compressed the sweep/calibration/precision-recall rigor. This is a `pass-with-concerns`-class note, **not** a blocker — recalibrate after M1-I1 (the first real datapoint) executes. The single fragile line item is M2-I1-05's 7h estimate sitting exactly at the ⅓-cap while carrying a scope unknown (see Recommendation 4).

## Open-Question Blocking Status

**Mandatory gate (dimension 6) applied faithfully.**

| OQ | Status | blocks-milestones | blocks-issues (touched) | Override in `risk-acceptance-log.md`? | Disposition |
|---|---|---|---|---|---|
| OQ-005 — confidence signal source (N-sample self-consistency vs logprobs vs hybrid) | **open** | [M2] | M2-I2-01, M2-I2-02 (both in I2; both cite OQ-005 in `Blocked-by` + `Open Questions`) | **No — `M2-tune/risk-acceptance-log.md` does not exist** | **BLOCKS: `open` + no override → verdict floor `needs-iteration-revision`** |

Gate result: OQ-005 is `open` with **no** corresponding risk-acceptance override anywhere in the tree. Per dimension 6, verdict MUST be `needs-iteration-revision` or higher. Plan quality does not warrant restructuring, so the verdict lands at **`needs-iteration-revision`**. This gate — not any iteration-file defect — is the sole reason the milestone is not `ready`.

Bidirectional linkage is clean: OQ-005 `blocks-issues: [M2-I2-01, M2-I2-02]`; both issues reference OQ-005; the OQ index Active row agrees; no other OQ blocks any M2 issue (OQ-001→M1, OQ-002→M3, OQ-003→M1, OQ-004 deferred). So the gate is the only OQ obligation on M2.

**Pre-shaping is a real plan risk (explicitly flagged).** OQ-005 is meant to *choose* the signal source, yet the milestone goal ("N-sample self-consistency abstention"), the I2 goal, the ~22h I2 estimate, and four of five I2 issue titles are already committed to **Option A (self-consistency)**. The plan is partly honest about the contingency — M2-I2-02 states it is "moot under a pure-logprobs resolution (Option B)" — but the exposure is genuine:

- **If OQ-005 → Option A (self-consistency) or Option C (hybrid):** the iteration files stand as-is; no revision needed. Resolving the OQ (or recording an override) clears the gate and the milestone advances to `ready` / `ready-with-override` on re-review.
- **If OQ-005 → Option B (pure logprobs):** M2-I2-01 must be **rewritten** (logprob signal, not N-sample agreement), M2-I2-02 is **dropped**, and the milestone/I2 goal wording and ~22h estimate change — a genuine `needs-iteration-revision` of iteration 2.

Recommendation: resolve OQ-005 **before** starting M2-I2-01, and do not treat the goal's Option-A phrasing as settling the OQ.

## Integration Points

Inbound (M1 → M2): the entire milestone is `blocked-by M1` for the versioned ≥200-example corpus, the P1.3 param/route scorer, the CI floor gate, and the vague+adversarial strata. Every iteration's Prerequisites declares the relevant slice; well-specified.

Outbound (M2 → M3), per `milestone-index.md` cross-milestone deps — interfaces are defined and each has a concrete producing issue:

| M2 output | Consumer in M3 | Producing issue | Interface clarity |
|---|---|---|---|
| Strategy-bakeoff winner-per-size | M3 optimizer target selection | M2-I1-05 | Clear |
| Sampling controls (temp/seed) | M3 P5 (MIPROv2/GEPA compile with P3.1 controls) | M2-I1-01/02 | Clear |
| Typed `dspy.Signature` | M3 P5 optimizer compile target | M2-I3-03 | Clear — "productionizable" Signature named distinct from the throwaway spike |
| Shared `route_metric` | M3 optimizers + P1 CI floor | M2-I3-04 | Clear — "same scorer as M1 P1.3" is the shared seam |
| Precision/recall (abstention) | M3 CI floor gate + roadmap A3 | M2-I2-05 | Clear |
| Dev-only `dspy`/`litellm` group | M3 P6 runtime-purity invariant | M2-I3-01 | Clear — verification deliberately deferred to M3 |

No underspecified handoff blocks. The one interface to watch is the Signature/`route_metric` pair (I3-03/04): M3's optimizer bakeoff compiles directly against them, so any drift from the M1 P1.3 scorer (Risk 2 in the I3 review) would silently corrupt cross-baseline comparability — the optional parity assertion (I3-04) would harden this seam.

## Sizing Assessment

- **Iteration count:** 3 (target 2–5). In-band; no signal.
- **Implied time-span:** ~61h ≈ 2–3 weeks solo (warn > 12 weeks, split > 26). No signal.
- **Child-count balance across iterations:** pass — 5 / 5 / 4 issues, well-balanced; no mis-drawn-boundary signal.
- **100% rule at iteration boundary:** pass — the three iteration goals partition the milestone goal into tunability (I1), confidence/abstention (I2), and the DSPy offline lane (I3) with **no gaps and no overlaps**. The only shared substrate (M1 P1.3 scorer, reused by both I1's harness and I3-04) is consumed, not re-built, so it is not a scope overlap.
- **`sizing-rationale:` dispositions:**
  - **I1 (iteration-level):** PLAUSIBLE — all 5 issues sub-8h; ⅓-cap = 7h; largest (M2-I1-05) = 7h **exactly at** the cap. Verified by the I1 review. Caveat carried: the ⅓-cap claim is true only if M2-I1-05 lands at ≤7h (see Recommendation 4).
  - **I2 (iteration-level):** PLAUSIBLE — 5+3+5+5+4 = 22h; ⅓-cap ≈ 7.3h; largest = 5h (~23%), comfortably under. Arithmetic and the M3-I1 cross-reference independently re-verified in the I2 review.
  - **I3 (iteration-level):** PLAUSIBLE — total ~18h; ⅓-cap = 6h; largest = 5h, under. Verified by the I3 review.
  - **Milestone-level pattern:** ALL 14 issues are sub-8h — a systematic Section-1 hard signal (`< 8h → merge`). It is **carried, not removed**, by three plausible per-iteration rationales citing a documented initiative-wide scale convention (solo-dev + Claude-compressed hours). Per §3 this caps the verdict at `pass-with-concerns` (iteration) / `ready-with-override` (milestone) — it does **not** independently force `needs-iteration-revision` or `needs-restructuring`. No issue-level rationale is missing (each iteration's blanket rationale covers its sub-8h issues). **Sizing does not drive this verdict; the OQ gate does.**

## Documentation References Coverage (v1.1+)

- **Aggregate reference count across iterations:** ~43 (~15 in I1, 15 in I2, ~13 in I3). Anchored: ~40. Unanchored: 3.
- **SOP version recorded in `tracker-config.md`:** **1.3** — matches the current SOP version in the changelog (`[1.3] — 2026-05-05` is the latest entry). ✓ (Aside, non-blocking hygiene curiosity: the `milestone-reviewer.md` and `sizing-heuristics.md` artifacts carry their own `version: 1.1` field while the package changelog is at 1.3; that is an artifact-vs-package labeling drift in the SOP package itself, not in this plan, and dimension 13's check — tracker-config vs changelog — passes at 1.3.)
- **Subsystems touched without anchored doc reference:** none load-bearing. The subsystems here (model-card schema, model factory, eval harness, routing/safety, DSPy, supply-chain/dependency management) are **not** the SOP-flagged externally-standardized class (TLS / ingress / secrets / CNPG / observability). The governing standard — the proposal `dspy-optimized-routing-07-09-2026.md` — is densely and correctly anchored across all three iterations. No systematic standard-reference gap.
- **Unanchored references (all non-blocking, carried from iteration reviews):**
  1. **M2-I2-01** — `api/project/ai/config/models/factory.py:L30` (bare, no SHA); iteration-1 anchors the *same* file fully (`@4290f3e9:…factory.py:L30-L73`) — a lapse against the initiative's own convention.
  2. **M2-I2-04** — `api/project/ai/agent/safety.py:L227` (bare) backing the **MUST-preserve** `_invoke_with_fallback_chain` contract. Per the SOP's doc-review mandate, an unanchored reference behind a MUST-preserve constraint is a `pass-with-concerns`-class item — worth fixing, not verdict-blocking.
  3. **M2-I3** `sizing-rationale:` — "documented in the M3-I1 iteration and the sibling `prop-langgraph-0513` tree" (no path/SHA); frontmatter-only, soft.
- **Cross-iteration SHA consistency:** *within* the iteration files, all three consistently anchor the proposal + code at **`@4290f3e9`** — no intra-set inconsistency. There **is** a cross-artifact drift: the iteration files use `@4290f3e9` while **OQ-005 and the OQ index** anchor the same proposal at **`@0f50ef8d`**. I verified both SHAs resolve and are ancestors of HEAD (`8231f8d7`), so both anchors dereference — the drift is cosmetic, not a stale/broken reference. Optionally normalize to one SHA.
- **Verdict:** **concerns** — 3 unanchored refs out of ~43 (one behind a MUST-preserve contract), plus the iterations-vs-OQ SHA drift. This is a scattering of minor lapses, **not** a systematic gap; no load-bearing standard is uncited. It does not, on documentation grounds, push the verdict below what the OQ gate already sets.

## Recommendations

1. **[BLOCKER — clears the gate] Resolve OQ-005 or record an override.** The verdict is `needs-iteration-revision` solely because OQ-005 is `open` with no risk-acceptance override. Do **one** of: (a) have `rcooley` resolve OQ-005 (choose the confidence signal source) and update `OQ-005-…md` + the OQ index; or (b) create `M2-tune/risk-acceptance-log.md` with an authorized override (decider `rcooley` per `tracker-config.md`). Then re-run this milestone review — the milestone advances to `ready` (if resolved) or `ready-with-override` (if overridden), assuming the resolution is Option A or C.
2. **[Plan-coherence] Do not let the goal wording pre-settle OQ-005.** The milestone goal and iteration-2 are shaped for Option A (self-consistency). If OQ-005 resolves to **Option B (pure logprobs)**, iteration 2 needs genuine revision: rewrite **M2-I2-01** (logprob signal) and drop **M2-I2-02**, and soften the "N-sample self-consistency" phrasing in the milestone + I2 goals. Resolve OQ-005 *before* starting M2-I2-01 to avoid rework.
3. **[Non-blocking, I2] Anchor the two bare code references.** Add the `github.inl.gov:SMART/malcolm@<sha>:` prefix to M2-I2-01's `factory.py:L30` and M2-I2-04's `safety.py:L227`; the latter backs a MUST-preserve contract, so it matters most. Fix opportunistically — does not warrant its own revision loop.
4. **[Watch, I1] De-risk M2-I1-05's third bakeoff arm before trusting the 7h estimate.** It sits exactly at the ⅓-capacity cap and carries the open clause "add a minimal harness variant if one does not already exist." Confirm whether a router-then-params harness arm already exists; if it must be built, re-size the issue and re-run the I1 review (the new size would invalidate the I1 rationale's ⅓-cap claim).
5. **[Optional] Promote the soft I1-04 → I2-02 near-temp-0 edge** to an explicit `Blocked-by` if M2-I2-02 truly cannot begin without the concrete near-temp-0 number; **add the I3-04 `route_metric` == M1-P1.3 parity assertion** to harden the M3 hand-off seam; **normalize the proposal anchor SHA** across the iteration files (`@4290f3e9`) and the OQ files (`@0f50ef8d`); and **recalibrate the ~61h M2 estimate** after M1-I1 executes (per the milestone-index Effort Reconciliation).
