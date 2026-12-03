---
title: "Milestone Review: M4 — stretch"
type: note
permalink: prop-dspy-route-0709/planning/m4-stretch/review-milestone
tags: [planning-review, milestone-review, milestone-4]
---

# Milestone Review: M4 — stretch

**Reviewed:** 2026-07-09
**Verdict:** ready

## Summary

M4 is an honestly-shaped, explicitly-optional stretch milestone that resolves to one of two terminal outcomes — a feature-flagged `safety_dspy` runtime branch (GO) or a documented decision not to pursue Mode B (NO-GO) — both of which fully cover the P7 goal. The single-iteration structure trips the PMBOK single-child-collapse hard signal (dimension 9), but that signal is pre-emptively covered by a plausible `sizing-rationale:` at BOTH the iteration-frontmatter and the milestone-index levels, so per sizing-heuristics § 3 it does not force restructuring. The mandatory OQ gate is trivially satisfied: no open question carries `blocks-milestones: [M4]`, so `ready` is reachable. The sole iteration passed its own review `pass-with-concerns` with only non-blocking soft-warns (M-band 8/80 straddle, an uncosted GO-path P6.3 re-verify), and the documentation-reference discipline is the strongest in the tree (≈14 SHA-pinned anchors, all high-impact ones verified to resolve). No blocking finding at the milestone level; the outstanding recommendations are carried forward for the executor to fold in at GO time.

## Goal Coverage Analysis

**Milestone goal (from milestone-index / this task):** "(Optional) runtime DSPy `safety_dspy` feature-flagged branch behind `_invoke_with_fallback_chain` preserving the `AgentState` contract + `dspy.Refine`/`dspy.BestOfN` graded-reward constraint enforcement, OR a documented decision not to pursue Mode B."

The single iteration covers 100% of that scope across both explicit branches:

- **NO-GO branch → "documented decision not to pursue Mode B":** M4-I1-01 (the bounded decision spike) alone produces the recorded go/no-go decision. This is a terminal, complete, valid milestone outcome — not a failure. Fully covered by one unconditional issue.
- **GO branch → "runtime branch + constraint enforcement":**
  - `safety_dspy` feature-flagged branch behind `_invoke_with_fallback_chain`, `AgentState`-contract-preserving → **M4-I1-02** (P7 D4).
  - `dspy.Refine`/`dspy.BestOfN` graded-reward constraint enforcement (allowlist membership + param-schema match) → **M4-I1-03** (P7 D6 constraint).
  - Two-step router+params as a 2-module DSPy program → **M4-I1-04** (P7 D6 two-step).

Each P7 sub-deliverable maps to exactly one issue; no P7 deliverable is unrepresented, and no issue exceeds P7's scope.

**One residual gap (carried from the iteration review, non-blocking).** GO-path completion criterion #5 — re-scoping and re-verifying the P6.3 runtime-purity CI invariant once DSPy becomes runtime-reachable — is real GO-path engineering work that lives only as a completion criterion, split implicitly between M4-I1-01 (which *decides* the re-scope) and M4-I1-02 (which *makes* DSPy reachable and would own the CI-assertion update). M4-I1-02's `L` breakdown does not enumerate this line item, so it is at risk of being under-costed. This is assignable to M4-I1-02 without restructuring; it does not create a coverage hole in the goal. Recorded as Recommendation 1.

## Iteration Sequencing

Not applicable across iterations — M4 has a single iteration, so there is no inter-iteration ordering decision, nothing to parallelize across iterations, and nothing to reorder. The intra-iteration order is gate-forced and correct: `M4-I1-01 (unconditional gate) → M4-I1-02 (core branch, on GO) → {M4-I1-03 ∥ M4-I1-04} (parallel siblings, on GO)`. On a GO, M4-I1-03 and M4-I1-04 can run concurrently once M4-I1-02's runtime program exists; the plan explicitly recognizes this. No serialization is imposed beyond what the dependencies require.

## Cross-Iteration Dependencies

No cross-iteration dependencies exist within M4 (single iteration). The relevant dependencies are **cross-milestone inbound**, and all are captured in the iteration's Prerequisites block:

- **M3 → M4** (primary blocker): the entire Mode-B stretch builds on the M3-baked Mode-A compiled program (P6.2 version-stamped artifact) reused as the runtime program, and is measured against the P6.3-green runtime-purity baseline it knowingly puts pressure on.
- **M2 → M4** (transitive): the P3.2 confidence/abstention path is the comparison baseline; the P4 typed Signature + shared `route_metric` + dev-only hash-pinned `dspy`/`litellm` group is the reusable foundation for the runtime program.
- **M1 → M4** (transitive): the P1 versioned corpus + `route_score`/`param_score` + assertion-bearing CI floor is the measurement surface every M4 issue (spike and conditional builds) scores against.

Dependency DAG (intra-iteration): `01 → 02 → {03 ∥ 04}` — linear-then-fan-out, acyclic, with reciprocal Blocks/Blocked-by pairs (verified by the iteration review). No hidden dependency is unaccounted for. M4 is terminal in the initiative graph — no downstream milestone depends on M4 — so the only handoff surface is inbound.

## Iteration Review Summary

**Iteration 1 — Runtime DSPy and Constraints** — verdict **pass-with-concerns** (round 1, 2026-07-09).

Concerns raised, with milestone-level disposition (note: the iteration file was intentionally not revised per the reviewing constraint, so these carry forward as recommendations rather than showing as "addressed in-file"):

| # | Concern (from iteration review) | Class | Status at milestone level |
|---|---|---|---|
| R1 | GO-path P6.3 CI re-scope/re-verify is a completion criterion, not a discrete costed issue → under-cost risk inside M4-I1-02's `L` | Goal-coverage / effort, non-blocking | **Outstanding** — carried as milestone Recommendation 1. Not a coverage hole; assignable without restructuring. |
| R2 | M4-I1-01 go/no-go thresholds are qualitative, not numeric | Issue-quality, non-blocking | **Outstanding** — carried as milestone Recommendation 2. Defensible for a judgment spike. |
| R3 | Three `M` (4–8h) issues straddle the 8/80 floor + effective-single-unconditional-issue shape | Sizing soft-warn, non-blocking | **Acknowledged** — covered by a plausible `sizing-rationale:`; acknowledge-and-proceed (§ 3). See Sizing Assessment. |
| R4 | Load-bearing "DSPy-minus-LiteLLM at runtime is achievable" premise not recorded as a planning risk | Risk-hygiene, optional | **Outstanding** — carried as milestone Recommendation 4. |

All four are explicitly non-blocking; the iteration review's own verdict rationale is "proceed after acknowledging the sizing soft-warns and folding in Recommendation 1." Nothing in the iteration review rises to `needs-revision`, and no concern touches the mandatory OQ gate.

## Cumulative Effort Assessment

- **GO path:** ~20–48h (M4-I1-01 spike `M` + M4-I1-02 `L` + M4-I1-03 `M` + M4-I1-04 `M`) ≈ 3–6 calendar days at solo pace.
- **NO-GO path:** ~4–8h (M4-I1-01 decision spike alone; the other three dropped).

Realistic for a solo dev + Claude. No milestone deadline is stated; the milestone-index marks M4 as unestimated in the proposal's core effort table and fully droppable. Implied time-span is far below the dimension-9 warn threshold (3 months) and split threshold (6 months) on either branch. The initiative-wide effort-reconciliation finding (granular sums running higher than the proposal's compressed phase numbers) is an M1/M2 concern, not an M4 one — M4's granular estimate (GO ~20–48h) is a fresh decomposition, not a reconciliation delta.

## Open-Question Blocking Status

**MANDATORY GATE — satisfied.** No open question carries `blocks-milestones: [M4]`, and no OQ names any M4 issue in its `Blocks`/`blocks-issues`.

| OQ | Status | Blocks (per index) | Touches M4? | Disposition |
|---|---|---|---|---|
| OQ-001 corpus authorship | open | M1-I1-02, M1-I1-03 · M1 | no | Not an M4 gate |
| OQ-002 default optimizer MIPROv2 vs GEPA | open | M3-I2-05 · M3 | no | Not an M4 gate |
| OQ-003 telemetry index coupling | open | M1-I3-04, M1-I3-05 · M1 | no | Not an M4 gate |
| OQ-005 confidence signal source | open | M2-I2-01, M2-I2-02 · M2 | no | Not an M4 gate |
| OQ-004 small-model JSON reliability | deferred | (non-blocking) | no | Deferred → acceptable |

Zero blocking OQs for M4 → no `risk-acceptance-log.md` is required (correctly absent). All four issues declare `Open Questions: —`, consistent with the iteration's own note that M4 pre-registers no OQ and will raise one only if the spike surfaces a decision-worthy ambiguity. Bidirectional linkage is vacuously satisfied. This gate does not push the verdict below `ready`.

## Integration Points

M4 is the terminal, optional stretch — no milestone consumes its output — so its integration surface is inbound and lateral, and each interface is well-defined via SHA-pinned anchors (`@4290f3e9`):

- **← M3 baked artifact + P6.3 baseline:** Mode B reuses the M3 version-stamped compiled program (P6.2) as its runtime program rather than re-optimizing, and measures itself against the P6.3-green runtime-purity baseline. Well-defined; the reuse (not re-optimize) contract is stated explicitly in M4-I1-02's Notes.
- **← M2 abstention + Signature/metric:** P3.2 confidence/abstention is the comparison baseline; P4's typed Signature + `route_metric` is reused (M4-I1-03 reuses `param_score`/`route_metric` as the schema-match half of the graded reward — good single-scorer discipline). Well-defined.
- **← M1 eval harness:** the P1 held-out test / CI floor scores the go/no-go decision and the two-step-vs-single choice. Well-defined.
- **⇄ Cross-initiative seam (`prop-langgraph-0513`):** M4-I1-02 branches *behind* `_invoke_with_fallback_chain` (`safety.py:227`); the `graph`/`safety_*` node topology is owned by the sibling `prop-langgraph-0513` tree. **Flagged handoff:** the plan bounds this correctly ("no node topology changes; alternate implementation behind the existing seam") and pins the exact contract obligations (`routing_attempts` union `safety.py:49-57`, `_selection_stash` `safety.py:596`), but coordination/regression risk against that initiative is real and remains the one interface worth watching at execution time. It is well-specified, not underspecified — recorded as a risk, not a blocker.

The M3 → M4 dependency in the milestone-index cross-milestone table ("P7 is scoped only after P1–P6 land; the Mode-B runtime module builds on the baked Mode-A artifacts and the confidence/abstention plumbing") matches the iteration's Prerequisites exactly. No handoff is underspecified.

## Sizing Assessment

- **Iteration count:** **1** (target 2–5). This is the dimension-9 `= 1` hard signal (single-child collapse — "a single iteration under a milestone means you have an iteration, not a milestone"). It is covered by a plausible `sizing-rationale:` at BOTH levels (see Rationale dispositions below), so per sizing-heuristics § 3 it does **not** force `needs-restructuring`. Evaluated for plausibility per the review directive rather than auto-restructured.
- **Implied time-span:** ~0.5–1 day (NO-GO) to ~3–6 days (GO). Far below the warn threshold (> 12 weeks) and the split threshold (> 26 weeks). No time-span signal.
- **Child-count balance across iterations:** N/A (single iteration). Within the iteration: 4 issues (1 unconditional gate + 3 GO-conditional) — no severe imbalance.
- **100% rule at iteration boundary:** **pass.** With one iteration, the iteration goal must cover 100% of the milestone goal — it does, across both GO and NO-GO branches, with D4/D6-constraint/D6-two-step each mapping to exactly one issue. No gaps, no overlaps (no scope-leak).
- **`sizing-rationale:` dispositions:**
  1. **Milestone-index M4 milestone-level rationale** (`milestone-index.md:L30`): **plausible.** Argues M4 is kept distinct (not folded into M3) because it is fully gated behind P1–P6, carries the Mode-B supply-chain risk Mode A exists to avoid, is droppable in full, and folding it into M3 would blur M3's clean "ship the baked artifact, keep runtime pure" acceptance boundary. Notes milestone count (4) sits inside the § 1 target of 3–8 per initiative. Sound.
  2. **Iteration-1 frontmatter rationale** (`iteration-1:L7-L30`): **plausible.** Explicitly names the single-child-collapse trip, declines the collapse for stated reasons (P7 is an optional, gated, possibly no-code phase; a filler second iteration would be spurious decomposition of gated, not-yet-existing work; the effective unconditional count is one — the honest shape of an optional stretch), justifies the `M`-band 8h-floor straddle as consistent with the initiative-wide S/M single-concern pattern, invokes the noun-test spike exception for M4-I1-01, and asserts the vertical-slice (flag-gated end-to-end capability, not a horizontal layer). It cites the governing PMBOK/§ 3 rules and cross-references the milestone-level rationale. Sound.
  3. **Issue-level rationales:** none present as discrete lines; the three `M` (4–8h) issues straddling the 8/80 floor are covered by the iteration-level rationale's explicit mention rather than per-issue entries. Acceptable under § 3 (iteration-frontmatter rationale is a permitted location).

No implausible or missing-but-required rationale. The single-iteration hard signal + plausible rationale caps the downgrade at a proceed-class verdict; combined with zero blocking OQs, that proceed-class verdict is `ready`.

## Documentation References Coverage (v1.1+)

- **Aggregate reference count across iterations:** ≈14 distinct references (10 "Documentation references consulted during planning" + 4 "Proposal anchors"), plus per-issue Notes anchors — effectively **100% anchored, 0 unanchored**. Every in-repo reference uses the SHA-pinned `github.inl.gov:SMART/malcolm@4290f3e9:<path>:Lxxx` form. The one whole-file reference (sizing-heuristics.md) is SHA-anchored and appropriately file-level.
- **SOP version recorded in `tracker-config.md`:** **1.3** — matches the current SOP (`Standard Procedure.md` frontmatter `version: 1.3`): **yes.** (The milestone-index, open-questions index, and iteration file all also record `sop-version: 1.3`, internally consistent.) Note as documentation hygiene only, not a verdict factor: the companion artifacts `sizing-heuristics.md` and `milestone-reviewer.md` carry their own per-artifact `version: 1.1` frontmatter (last-touched artifact versioning), distinct from the package `sop-version: 1.3` the plan binds to; the CHANGELOG states the package version governs all artifacts, so the per-artifact `1.1` fields are a minor housekeeping drift in the SOP package, not in this plan.
- **Subsystems touched without anchored doc reference:** **none.** Each load-bearing subsystem has a resolving anchor — supply-chain/runtime-purity (P6.3 `:L414-L418`, LiteLLM Risks row `:L500`, Background `:L38-L41`), the `safety.py` routing seam + `AgentState` contract (`:227` / `:49-57` / `:596` / `:745`), `enforce_allowlist` (`workflow_executor.py:459`, callers `graph.py:213,364`), and the binding P7 constraints ("prefer `dspy.BaseLM`", "**not** `dspy.Assert`/`Suggest`") at proposal `L428-L446`. The iteration review verified the high-impact anchors resolve against `git show 4290f3e9`.
- **Cross-iteration SHA inconsistencies:** N/A — single iteration; every anchor uses the same SHA `4290f3e9`, internally consistent. No stale-SHA divergence possible.
- **Verdict:** **pass.** This is one of the best-anchored iteration files in the tree; no systematic doc-reference gap; no load-bearing standard uncited.

## Recommendations

1. **(Goal coverage / effort — fold in at execution, non-blocking)** Make the GO-path **P6.3 CI re-scope + re-verification** an explicit, costed work item on **M4-I1-02** (the branch that makes DSPy runtime-reachable is the natural owner of updating and re-running the runtime-purity assertion), or split it as a small dependent issue. It currently lives only as completion criterion #5 and risks being under-costed inside M4-I1-02's `L`. (Carries R1 from the iteration review.)
2. **(Issue quality — non-blocking)** Give **M4-I1-01** a crisper, ideally numeric go/no-go rubric — a minimum held-out `route_score`/`param_score` delta over the M3-baked Mode-A + M2-abstention baseline, plus a hot-path latency ceiling in ms — to harden the "measured, not estimated" discipline the notes already ask for. (Carries R2.)
3. **(Sizing — acknowledge, do not revise)** The single-iteration shape and the three `M` (4–8h) issues straddling the 8/80 floor are soft-warn § 1 outliers **covered by a plausible `sizing-rationale:` at both the iteration and milestone-index levels** — acknowledge and proceed; no restructuring or iteration revision required. If a light tightening is ever wanted, M4-I1-03 and M4-I1-04 (both `M`, both wrapping M4-I1-02, mutually independent) could be co-scoped into one "constraint + two-step" GO-path issue, but the current single-concern split keeps the D6 sub-deliverables individually checkpointable and is defensible as-is. (Carries R3.)
4. **(Risk hygiene — optional)** Record, as a one-line planning risk on **M4-I1-01**, the load-bearing "DSPy-minus-LiteLLM is achievable at runtime" premise, so the NO-GO branch trips cleanly if the spike finds DSPy transitively pulls LiteLLM into the runtime image. (Carries R4.)
5. **(Documentation hygiene — optional, SOP-side not plan-side)** The SOP companion artifacts (`sizing-heuristics.md`, `milestone-reviewer.md`) still carry per-artifact `version: 1.1` while the package `sop-version` is `1.3`; reconcile the per-artifact version fields in the SOP package at some point. Not a blocker and not a change to this plan tree.

**No blocking changes.** All recommendations are non-blocking and were flagged as such in the iteration's own `pass-with-concerns` review. The mandatory OQ gate is satisfied (no blocking OQ), the single-iteration hard signal is covered by a plausible dual-level rationale, the 100% rule holds, and documentation-reference coverage passes — so the milestone plan is execution-ready. **Verdict: `ready`.**
