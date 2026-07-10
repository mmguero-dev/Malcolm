---
title: "Review: Iteration 1 — Runtime DSPy and Constraints"
type: note
permalink: prop-dspy-route-0709/planning/m4-stretch/review-iteration-1-runtime-dspy-and-constraints
tags: [planning-review, iteration-review, milestone-4]
---

# Review: Iteration 1 — Runtime DSPy and Constraints

**Milestone:** M4 — stretch
**Reviewed:** 2026-07-09
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

A tightly-scoped, honestly-shaped single-iteration stretch milestone. The gate structure (one unconditional decision spike gating three conditional build issues) is clean, the dependency DAG is correct and acyclic, and the documentation-reference discipline is exemplary — every in-repo anchor carries the SHA-pinned `@4290f3e9:…:Lxxx` form and the high-impact ones all resolve. The only concerns are Section-1 soft-warn sizing outliers (three `M` issues whose 4–8h band straddles the 8/80 floor, plus the effective single-unconditional-issue shape of a single-iteration milestone), all of which are pre-emptively covered by a plausible `sizing-rationale:`, and one minor goal-coverage gap (the GO-path P6.3 re-scope/re-verify work is a completion criterion but not a discrete, costed issue). None of these are blocking.

## Goal Coverage

Iteration goal: *a runtime Mode-B routing capability behind a default-off flag, OR a recorded decision not to build it — gated by a bounded decision spike (M4-I1-01); the other three issues are conditional on a GO.*

Coverage maps cleanly onto the P7 deliverable ("`safety_dspy` branch + flag; or a documented decision not to pursue Mode B"):

- **NO-GO path:** M4-I1-01 alone produces the recorded decision → terminal, valid milestone outcome. Fully covered.
- **GO path:** M4-I1-02 (D4 branch) + M4-I1-03 (D6 constraint) + M4-I1-04 (D6 two-step) cover all three P7 sub-deliverables (D4, D6-constraint, D6-two-step). Fully covered.

The four issues cover 100% of P7's scope with no gaps or overlaps (100% Rule satisfied); each of D4/D6-constraint/D6-two-step maps to exactly one issue.

**One minor gap.** Completion criterion #5 ("If GO: the P6.3 runtime-purity CI invariant is re-scoped … and re-verified") is real GO-path engineering work but is not represented as a discrete issue. It is split across M4-I1-01 (which *decides* the re-scoping) and, implicitly, M4-I1-02 (which makes DSPy runtime-reachable and would have to update/re-run the P6.3 CI assertion). M4-I1-02's `L` effort breakdown does not name the P6.3 CI-check update among its enumerated work items, so this work is at risk of being under-costed. Not a critical gap (it is assignable to M4-I1-02 without restructuring), but it should be made explicit — see Recommendations.

## Issue Quality

Uniformly high. Each issue names the exact seam it touches (`_invoke_with_fallback_chain` at `safety.py:227`, the `routing_attempts` union contract at `:49-57`, the `_selection_stash` at `:596`, `_safety_two_step_impl` at `:745`, `enforce_allowlist` at `workflow_executor.py:459`), the contract it must preserve, and the proposal anchor it derives from. A solo dev + Claude could implement any of these without ambiguity about *what* or *where*.

- **M4-I1-01** — excellent structure: three named decision axes (supply-chain / hot-path latency / marginal quality), each with the concrete baseline to measure against, and a concrete output (a `## Decision` block and/or ADR-007 addendum). One softness: the go/no-go *thresholds* are qualitative ("beat … by enough to justify"), not numeric. For a judgment spike this is defensible, but a crisper decision rubric (e.g., minimum held-out delta and a latency ceiling) would reduce the risk of a decision made on estimate rather than measurement. Soft note only.
- **M4-I1-02** — clear on the two contract obligations (routing_attempts union return + tool_selection stash) and the default-off mandate. The `dspy.BaseLM`-subclass-over-app-clients mechanism is well specified and correctly flagged as litellm-free.
- **M4-I1-03** — reward definition (allowlist membership + param-schema match), the explicit "NOT `dspy.Assert`/`Suggest` (deprecated)" constraint, and the deliberately-deferred augment-vs-replace decision are all clear; reusing `param_score`/`route_metric` as the schema-match half is a good single-scorer discipline.
- **M4-I1-04** — the two modules are precisely defined and the Patch-15 shortcut-name-alignment preservation constraint is called out as hard.

## Dependency Analysis

Correct, complete, and acyclic.

- M4-I1-01 → blocks 02, 03, 04; blocked-by M3-complete (external prerequisite). First/unconditional. ✓
- M4-I1-02 → blocks 03, 04; blocked-by 01. ✓
- M4-I1-03 → blocks nothing; blocked-by 02 (transitively 01). ✓
- M4-I1-04 → blocks nothing; blocked-by 02 (transitively 01). ✓

All Blocks/Blocked-by pairs are reciprocal (01↔02/03/04; 02↔03/04). No circular dependencies. The DAG is linear-then-fan-out: `01 → 02 → {03 ∥ 04}`. M4-I1-04 correctly notes it is an independent sibling of M4-I1-03 (both wrap 02's program, neither depends on the other). No missing edges.

## Effort Assessment

| Issue | Estimate | Assessment |
|---|---|---|
| M4-I1-01 | M (4–8h) | Reasonable for a 3-axis bounded evaluation + written decision; correctly capped at M by "bounded-spike discipline." |
| M4-I1-02 | L (1–3d) | Reasonable, possibly slightly optimistic given the `AgentState`-contract subtlety and the novel `dspy.BaseLM` subclass, but `L` (up to 3d) carries headroom. This is P7's largest deliverable. |
| M4-I1-03 | M (4–8h) | Plausible *if* `param_score` is genuinely reusable as the schema-match half; the augment-vs-replace decision + `enforce_allowlist` Mode-A fallback preservation adds surface. |
| M4-I1-04 | M (4–8h) | Plausible for a 2-module program + wiring + held-out eval, given the Signature/metric already exist from M2. |

No issue lacks an estimate (INVEST Estimable satisfied). The `M`-band lower bound (4h) dipping below the 8/80 floor is discussed under Sizing. M4-I1-02's estimate does not visibly reserve time for the P6.3 CI-check re-scope/re-verify — a possible under-cost (see Goal Coverage / Recommendations).

## Ordering

Execution order is forced by the gate and correctly implied by the dependencies: **M4-I1-01 (gate) → M4-I1-02 (core branch) → M4-I1-03 ∥ M4-I1-04 (parallel siblings)**. On a GO, M4-I1-03 and M4-I1-04 can run concurrently once M4-I1-02 lands its runtime program; the plan explicitly recognizes this parallelism in the M4-I1-04 notes. No serialization is imposed that the dependencies don't require. Ordering is optimal for the structure.

## Risks

1. **The "litellm-free `dspy.BaseLM`" premise is load-bearing for the whole GO path.** If DSPy transitively hard-depends on LiteLLM at runtime, the "litellm-free" claim collapses and P6.3 cannot be preserved even in a narrowed form. The plan correctly makes M4-I1-01 assess exactly this ("*fully* preserves … or only *narrows*"), but it is the single biggest technical risk and the GO decision hinges on it.
2. **Likely-NO-GO framing.** The entire initiative exists to keep `dspy`/`litellm` out of the runtime image; Mode B deliberately reopens that. The plan handles this honestly (NO-GO is an explicit, complete outcome), but there is a real risk the latency/quality axes get *estimated* rather than *measured* if the spike is time-pressured — weakening the recorded decision.
3. **Cross-initiative ownership.** M4-I1-02 branches behind a seam whose `graph`/`safety_*` nodes are owned by the sibling `prop-langgraph-0513` tree. The plan bounds this correctly ("no node topology changes; alternate impl *behind* the existing seam"), but coordination/regression risk against that initiative remains.
4. **DSPy 2.6+ API stability.** `dspy.Refine`/`dspy.BestOfN` are the chosen APIs precisely because `Assert`/`Suggest` were deprecated; a further API shift in the still-moving DSPy surface would land on M4-I1-03.
5. **Patch-15 shortcut-name-alignment regression** (M4-I1-04) — modeling step-2 as a DSPy module risks regressing to raw MCP tool names; flagged as a hard preservation constraint, which is the right mitigation.

## Missing Issues

No critical omissions. The gate structure covers P7's full scope. Two soft observations:

- **P6.3 re-scope + re-verify (GO path)** — real work carried only as a completion criterion; should be an explicit line item on M4-I1-02 (or its own micro-issue). See Recommendations.
- **ADR-007 addendum / decision doc** — folded into M4-I1-01's output; adequate, no separate issue needed.

No rollback/flag-removal issue is needed since Mode A stays the shipping default and the flag is default-off.

## OQ Bidirectional Linkage Check

**M4 carries no open questions.** All four issues declare `Open Questions: —`. The OQ index (`open-questions/index.md`) lists OQ-001 (→ M1), OQ-002 (→ M3), OQ-003 (→ M1), OQ-005 (→ M2) as active and OQ-004 as deferred; **none** lists any M4 issue in its `Blocks`/`blocks-issues`. There are therefore zero issue→OQ references and zero OQ→issue references touching this iteration.

- Issue→OQ direction: nothing to verify (no references). ✓
- OQ→issue direction: no OQ names an M4 issue. ✓

Bidirectional linkage is **vacuously satisfied — no mismatch**. This is consistent with the iteration's own note that M4 pre-registers no OQ and will raise one only if the spike surfaces a decision-worthy ambiguity.

## Label Compliance

All labels used are present in `labels.md`. No unknown labels.

| Issue | Labels | Status |
|---|---|---|
| M4-I1-01 | `research`, `dspy`, `routing`, `supply-chain` | all known ✓ |
| M4-I1-02 | `dspy`, `routing`, `python`, `llm`, `supply-chain` | all known ✓ |
| M4-I1-03 | `dspy`, `routing`, `python` | all known ✓ |
| M4-I1-04 | `dspy`, `routing`, `python` | all known ✓ |

`research` is generic (SOP set); `dspy`/`routing`/`supply-chain`/`python`/`llm` are the documented initiative-specific extensions. Label usage is apt to each issue's actual surface.

## Issue ID Integrity

All four IDs — M4-I1-01, M4-I1-02, M4-I1-03, M4-I1-04 — are unique, sequential, and conform to the `M<X>-I<N>-<seq>` format (M4 / I1 / 01–04). No collisions, no format errors.

## Sizing Assessment

- **Issue count:** 4. Target is 1–1.5 × team size (~6–10 absent team sizing); the warn band is `< 3` or `> 10`. **4 sits below the 6–10 target but above the `< 3` warn floor, so no warn/hard signal fires on the declared count.** The `sizing-rationale:` additionally, and correctly, notes the *effective unconditional* count is one (M4-I1-01) — the honest shape of a fully-gated optional stretch. The single-iteration-milestone (single-child-collapse) concern is a milestone-reviewer matter, but the iteration carries the justification for it. **Disposition: plausible.**
- **Granularity outliers (8/80):** M4-I1-01, M4-I1-03, M4-I1-04 are all `M` (4–8h); the lower half of that band falls below the 8h 8/80 floor (`< 8h` merge-candidate territory). M4-I1-02 (`L`, ~8–24h) is comfortably inside 8/80. The three `M` issues are **soft-warn outliers** — but each is a genuine single-concern unit, M4-I1-01 is a discipline-capped spike, and the `sizing-rationale:` explicitly anticipates this ("straddle the strict 8h floor — intentional and consistent with the initiative-wide S/M single-concern issue pattern"). No issue lacks an estimate.
- **Vertical slicing:** pass. The iteration name ("Runtime DSPy and Constraints") reads slightly technology/mechanism-flavored, but the underlying deliverable is a vertically-sliced, shippable capability (a flag-gated routing branch working end-to-end behind an existing seam, or a recorded decision) — not a horizontal "author the layer / wire it / test it" split. Each issue delivers end-to-end value. The `sizing-rationale:` addresses this directly. Soft note on the name only.
- **Noun test:** pass. M4-I1-02 ("branch"), M4-I1-03 ("enforcement"), M4-I1-04 ("program") name outcomes. M4-I1-01 ("Decide go/no-go …") is verb-named but is an explicitly-declared, effort-bounded **decision spike** — the noun-test spike exception applies.
- **`sizing-rationale:` entries present:** one (iteration-frontmatter, covering the single-iteration-milestone shape, the sub-target issue count, the effective-single-unconditional shape, the `M`-band 8h-floor straddle, the spike verb-name exception, and the vertical-slice claim). **Disposition: plausible** — it is specific, cites the governing PMBOK/§3 rules, cross-references the milestone-level M4 rationale (verified in `milestone-index.md:L26-L30`) and the sibling `prop-langgraph-0513` S/M pattern, and its arguments (folding P7 into M3 would blur M3's acceptance boundary; a filler second iteration would be spurious decomposition of gated, not-yet-existing work) are sound.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **yes** — a "Documentation references consulted during planning" block (10 entries) plus a "Proposal anchors" block (4 entries). Exemplary.
- **Reference inventory:** ~14 distinct references across the two preamble blocks, plus per-issue Notes anchors — **effectively 100% anchored, 0 unanchored.** Every in-repo reference uses the SHA-pinned form `github.inl.gov:SMART/malcolm@4290f3e9:<path>:Lxxx`. No basic-memory or web references are used (none needed — all sources are in-repo). The one whole-file reference (sizing-heuristics.md, no line range) is SHA-anchored and appropriately file-level (it points at the whole companion doc, not a specific pattern).
- **Unanchored references requiring revision:** **none.**
- **High-impact spot-check results** (verified against `git show 4290f3e9:…`):
  - `safety.py:227` `_invoke_with_fallback_chain` → **resolves** (function def present). ✓
  - `safety.py:49-57` `routing_attempts` no-reducer union contract → **resolves** (exact docstring on union-of-prior-plus-new accumulation). ✓
  - `safety.py:596` `_selection_stash` → **resolves** (function def present). ✓
  - `safety.py:745` `_safety_two_step_impl` → **resolves** (two-step router/params impl). ✓
  - `workflow_executor.py:459` `enforce_allowlist` → **resolves** (function def present). ✓
  - `graph.py:213,364` `enforce_allowlist` callers → **both resolve.** ✓
  - Proposal `P7 L428-L446` (D4/D6-constraint/D6-two-step/Deliverables) → **resolves verbatim**, including the "prefer `dspy.BaseLM` over `dspy.LM`" and "**not** `dspy.Assert`/`Suggest` (deprecated)" binding constraints the issues cite. ✓
  - Proposal `L38-L41` (LiteLLM March-2026 compromise), `L59-L61`/`L101` (Non-goals), `L500` (Risks row), `L414-L418` (P6.3 invariant) → **all resolve.** ✓
  - `milestone-index.md:L26-L30` (M4 milestone-level `sizing-rationale`) → **resolves** (M4 row at L26 + the sizing-rationale block at L30). ✓
  - Cited SHA `4290f3e9` exists in the repo. ✓
- **Missing standard references:** **none.** The subsystems touched — supply-chain/runtime-purity (P6.3, LiteLLM risk row), the `safety.py` routing seam and `AgentState` contract, `enforce_allowlist`, and DSPy Signature/metric reuse — are each backed by a resolving anchor. This is one of the better-anchored iteration files in the tree.

## Recommendations

1. **(Goal coverage / effort)** Make the GO-path **P6.3 CI re-scope + re-verification** an explicit, costed work item — either add it to **M4-I1-02**'s Description/effort breakdown (the branch that makes DSPy runtime-reachable is the natural owner of updating and re-running the runtime-purity assertion) or split it out as a small dependent issue. Right now it lives only as completion criterion #5 and is at risk of being under-costed inside M4-I1-02's `L`.
2. **(Issue quality — non-blocking)** Give **M4-I1-01** a crisper, ideally numeric, go/no-go rubric (a minimum held-out `route_score`/`param_score` delta over the M3-baked Mode-A + M2-abstention baseline, and a hot-path latency ceiling in ms). This hardens the "measured, not estimated" discipline the notes already ask for.
3. **(Sizing — acknowledge, do not revise)** The three `M` (4–8h) issues straddling the 8/80 floor and the effective-single-unconditional-issue shape are **soft-warn Section-1 outliers with a plausible `sizing-rationale:`** — acknowledge and proceed; no restructuring required. If a light tightening is ever wanted, M4-I1-03 and M4-I1-04 could be co-scoped as one "constraint + two-step" issue on the GO path (both wrap M4-I1-02, both are `M`), but the current split is defensible as single-concern units and keeps the D6 sub-deliverables individually checkpointable.
4. **(Risk hygiene — optional)** Consider recording, as a one-line planning risk on M4-I1-01, the load-bearing "DSPy-minus-LiteLLM is achievable at runtime" premise, so the NO-GO branch is triggered cleanly if the spike finds DSPy transitively pulls LiteLLM.

No blocking changes. Verdict **pass-with-concerns**: proceed after acknowledging the sizing soft-warns (Recommendation 3, covered by a plausible rationale) and folding in Recommendation 1.
