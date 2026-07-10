---
title: "Review: Iteration 3 — DSPy Offline Foundation"
type: note
permalink: prop-dspy-route-0709/planning/m2-tune/review-iteration-3-dspy-offline-foundation
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 3 — DSPy Offline Foundation

**Milestone:** M2 — tune
**Reviewed:** 2026-07-09
**Round:** 1
**Verdict:** needs-revision
**Superseded by:** review-iteration-3-dspy-offline-foundation.md (round 2, 2026-07-09)

## Summary

This is a well-constructed, tightly-scoped iteration: the four issues (dev-only dependency group → offline spike → typed Signature → shared metric) form a clean, de-risked path to the offline-foundation outcome, and the documentation anchoring is exemplary — every one of the ~13 references carries the `@4290f3e9` SHA and all spot-checked references resolve exactly. The verdict is `needs-revision` for one mechanical, cheap-to-fix reason: **all four issues are estimated below the 8/80 lower bound (3h/5h/5h/5h) with no `sizing-rationale:` present**, which is an automatic `needs-revision` trigger per sizing-heuristics §3. A secondary, non-blocking dependency Blocks/Blocked-by asymmetry on M2-I3-04 should be corrected in the same pass.

## Goal Coverage

The iteration goal has four commitments; coverage is strong but with two seams worth tightening.

- **Typed `dspy.Signature` + `dspy.Predict` reproduces benchmark `route_score` offline** — covered, but split across two issues in a way that leaves a small gap. The *reproduction* claim is demonstrated by **M2-I3-02** (the throwaway spike), while the durable, productionizable Signature is **M2-I3-03**, whose deliverable is only "the Signature" with no acceptance criterion tying it back to `route_score`. So the goal's reproduction is proven by the disposable artifact, not by the artifacts M3 actually compiles against (I3-03 + I3-04). Consider an explicit acceptance criterion (or a micro-check folded into I3-04) that runs the *productionizable* Signature through `dspy.Evaluate` with `route_metric` and confirms it matches the benchmark — so the goal is met by the seam that survives into M3, not only by the spike.
- **Backed by one shared `route_metric` (same scorer as M1 P1.3)** — covered by **M2-I3-04**. Well specified (float when `trace is None`, bool when bootstrapping; verbatim reuse of the P1.3 scorer rather than a parallel reimplementation).
- **Dev-only, hash-pinned `dspy`/`litellm` group** — covered by **M2-I3-01**.
- **"Proven to sit outside the runtime image path"** — *partially* covered. I3-01 explicitly defers the runtime-purity **proof** to M3 (P6.3 invariant), delivering only "dev-scoped from creation." The goal sentence therefore slightly overstates what this iteration verifies. This is acceptable (the proof genuinely belongs to M3), but the goal wording ("proven to sit outside") should be softened to "dev-scoped from creation (runtime-purity invariant verified in M3)" to avoid implying an in-iteration proof that does not exist.

No critical goal gap; the two items above are refinements, not blockers.

## Issue Quality

Issue descriptions are clear, self-contained, and implementable with Claude assistance. Each states a concrete deliverable (I3-01: dev-only group in the lockfile + audit; I3-02: spike script + a zero-shot-vs-benchmark comparison number; I3-03: the typed Signature with the exact `tool` Literal set; I3-04: the dual-return `route_metric`). One clarity note:

- **M2-I3-04 reuse mechanism.** "Same scorer as M1 P1.3, not a parallel reimplementation" is the right intent, but it presumes M1's P1.3 scorer is extracted into an **importable** function that both `benchmark_models.py` and `route_metric` can consume. The current benchmark keys the score inline (`has_params = bool(sel.params) …` at `benchmark_models.py:L432`), so verbatim reuse depends on M1 having refactored that logic into a shared callable. Worth one sentence in I3-04 naming that seam (or naming it as a dependency on the M1 P1.3 deliverable's *shape*), otherwise "reuse verbatim" is not mechanically achievable and the issue silently becomes a reimplementation — the exact failure the proposal warns against.

## Dependency Analysis

The graph is a strict linear chain 01 → 02 → 03 → 04, acyclic, with M1 as a milestone prerequisite. No circular dependencies. Two accuracy issues:

- **Blocks/Blocked-by asymmetry on M2-I3-04 (fix in this pass).** I3-01 declares `Blocks: …-02, …-03, …-04` and I3-02 declares `Blocks: …-03, …-04`, but **I3-04's `Blocked by` lists only M2-I3-03** — it omits 01 and 02 that both claim to block it. This is transitively consistent (04 ← 03 ← 02 ← 01, no cycle) so it is not a hard failure, but it breaks the symmetric-edge convention the sibling iterations follow (e.g., M2-I1: every `Blocks` target lists the source in its `Blocked by`). Resolve by either (a) making I3-04 `Blocked by: M2-I3-01, M2-I3-02, M2-I3-03`, or (b) trimming the redundant transitive edges so I3-01 only lists `…-02, …-03` and I3-02 only lists `…-03`. Option (a) is truer to reality (I3-04 does need `dspy` installed [01] to run `dspy.Evaluate`, and the spike's findings [02] inform it).
- **M1 prereq annotation asymmetry (soft).** I3-02 explicitly carries the M1 milestone prereq in its `Blocked by` ("M1 (corpus + `route_score` scorer)"); I3-04, whose *direct* content dependency is the M1 P1.3 scorer, carries no M1 annotation. It is transitively covered through the chain, and the iteration-level Prerequisites section does call out the P1.3 dependency, so this is a consistency nit rather than a defect — but adding "M1 (P1.3 scorer — milestone prereq)" to I3-04 would make the content dependency legible at the issue level.

## Effort Assessment

Estimates are internally plausible on the initiative's own hour scale:

- **M2-I3-01 (S, 3h)** — add dev group, hash-pin `litellm<=1.82.6`, `uv pip tree` audit. Reasonable.
- **M2-I3-02 (M, 5h)** — spike script, `dspy.LM` wired to both Ollama and Anthropic, zero-shot run over the ≥200-example corpus, comparison number. Slightly optimistic given the two-provider `dspy.LM` wiring (LiteLLM Ollama vs OpenAI-compat quirks can eat time), but defensible for a throwaway.
- **M2-I3-03 (M, 5h)** — because I3-02 already builds essentially the same Signature as a spike, productionizing it (plus the skip-CoT-on-<3B logic) may land closer to S; 5h is the upper-plausible end, not a concern.
- **M2-I3-04 (M, 5h)** — dual-return metric + verbatim P1.3 reuse + validation. Reasonable.

The estimates are *reasonable relative to each other*; the problem is not their relative sizing but that they all sit under the 8/80 floor — see Sizing Assessment.

## Ordering

The implied order is fully sequential (01 → 02 → 03 → 04), which is fine for solo execution and matches the proposal's decision-gate order (D0 spike before D1 Signature+metric). One parallelism opportunity:

- **I3-03 and I3-04 need not be strictly sequential.** `route_metric` (04) compares `pred.tool`/`pred.params` against `expected_params` and reuses the P1.3 scorer; it does not depend on the *internals* of the Signature (03), only on the prediction shape (`tool`, `params`), which is already fixed by the spike (02). The `04 ← 03` edge is defensible (Evaluate needs a program to evaluate) but is stronger than the true data dependency; 03 and 04 could be built in parallel off 02. Low value for a solo dev, noted for completeness.

## Risks

- **The central bet may fail in the spike (by design).** If zero-shot `dspy.Predict` materially underperforms the benchmark `route_score`, the entire DSPy foundation is called into question. Front-loading this as I3-02 is exactly right — but the iteration has no stated contingency for a *negative* spike result (does I3-03/I3-04 still proceed? does it trigger an OQ?). Consider a one-line "if the spike does not reproduce within tolerance X, escalate to …" note.
- **P1.3 scorer shape dependency (see Issue Quality).** If M1 does not deliver the param/route scorer as an importable callable, I3-04's "reuse verbatim" is unachievable and silently degrades to a reimplementation.
- **Runtime-purity leak undetected until M3.** The dev-only isolation is asserted at creation but not *proven* until M3's P6.3 invariant; a stray import into the runtime path would not be caught in this iteration.
- **Corpus availability.** The spike (02) and metric validation depend on M1's ≥200-example corpus; M1 corpus-authoring slippage (flagged in the milestone-index effort reconciliation) would block meaningful execution here.
- **LiteLLM supply-chain.** Mitigated by the `<=1.82.6` pin + hash audit, but the audit's correctness is itself the residual risk (the 1.82.7/1.82.8 takeover is the reason the pin exists).

## Missing Issues

No critical missing issue. Two candidates, both optional:

- A durable-path reproduction check (see Goal Coverage) — currently `route_score` reproduction is only demonstrated by the throwaway spike (02), not by the Signature+metric (03+04) that M3 consumes. This could be an acceptance criterion on I3-04 rather than a new issue.
- Explicit unit coverage of `route_metric`'s two return modes (float vs bool) — implied by "implement," but not called out.

## OQ Bidirectional Linkage Check

**PASS (vacuous — no OQ linkage in this iteration).**

- All four issues (M2-I3-01…04) have `Open Questions: —`; `oq_files_referenced` is empty. There are no issue→OQ edges to verify.
- Reverse direction: no active or deferred OQ in the index lists any `M2-I3-xx` issue in its `blocks-issues`. OQ-005 (confidence signal) blocks M2-I2-01/M2-I2-02 (iteration 2); OQ-002 blocks M3-I2-05; OQ-001/OQ-003 block M1 issues; OQ-004 is deferred/non-blocking. No `M2-I3` collision.
- Sanity on *should there be* a link: OQ-004 (small-model JSON reliability) is topically adjacent to the small-model DSPy path but is explicitly deferred and non-blocking, so its absence from this iteration is correct. No mismatch.

## Label Compliance

**PASS.** All labels resolve against `labels.md`:

- I3-01: `supply-chain`, `configuration`, `dspy`, `security` — all present.
- I3-02: `dspy`, `eval-harness`, `routing` — all present.
- I3-03: `dspy`, `routing`, `python` — all present.
- I3-04: `dspy`, `eval-harness`, `python` — all present.

No unknown labels.

## Issue ID Integrity

**PASS.** IDs M2-I3-01, M2-I3-02, M2-I3-03, M2-I3-04 are unique within the iteration, follow the `M<X>-I<N>-<seq>` format, and are consistent with the milestone-index's "51 globally-unique IDs" claim. No collisions or format errors.

## Sizing Assessment

- **Issue count:** 4 (target 1–1.5 × team, or 6–10 absent team sizing; team context states ~4–8/iteration). 4 sits at the low end of the stated team target and below the generic 6–10 default, but **above the `< 3` hard-floor and the `< 3` warn threshold** — no signal fires. Consistent with sibling M2 iterations (5 issues each). Acceptable.
- **Granularity outliers (8/80):** **ALL FOUR issues violate the 8/80 lower bound.** I3-01 = 3h, I3-02 = 5h, I3-03 = 5h, I3-04 = 5h — every issue is `< 8h` (PMBOK 8/80 / INVEST-Small; sizing-heuristics §2). This is a Section-1 hard signal firing on 100% of issues.
- **Vertical slicing:** Pass. The iteration name ("DSPy Offline Foundation") reads slightly enabler-flavored ("Foundation"), but it maps to a demonstrable, testable outcome (an offline DSPy program that reproduces `route_score`), and the four issues are components of that one capability delivered together — not horizontally layered ("dep layer / signature layer"). Not a horizontal split.
- **Noun test:** Pass. I3-01 ("dependency group"), I3-03 ("Signature"), I3-04 ("`route_metric` scorer") name outcomes; I3-02 is an explicit **spike** (verb-ish "reproducing" is exempt under the noun-test spike exception).
- **`sizing-rationale:` entries present:** **NONE** — and one is now required. Per sizing-heuristics §3: a target violation (all issues `< 8h`) **with no `sizing-rationale:`** → *automatic* `needs-revision`. This is the primary blocker.

  Assessment of intent: the sub-8h sizing is clearly a **deliberate, initiative-wide convention** — every issue embeds an effort legend where `M = 4–8 hr`, and the team context (solo dev + Claude, ~4–8 issues/iteration at ~18h/iteration) is *mathematically incompatible* with an 8h issue floor (4–8 issues × 8h = 32–64h ≫ the ~18h iteration). So the compressed hour scale reflects AI-assisted execution, not under-decomposition. That makes this a strong `sizing-rationale:` candidate, not a genuine merge-the-issues problem — merging to reach 8h+ (e.g., I3-01+I3-02, I3-03+I3-04 → 2 issues) would *harm* the clean seams and vertical value and is **not** recommended. The fix is documentation, not restructuring.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** No — but **not-required-because** this iteration touches dev-tooling/eval/supply-chain surfaces rather than the SOP's enumerated standards-heavy subsystems (TLS, ingress, secrets, CNPG, observability), and the per-issue Notes carry fully-anchored references. A one-line preamble pointing at the proposal + `benchmark_models.py` + the M1 P1.3 scorer would be a nice-to-have, not a gap.
- **Reference inventory:** ~13 total references — **13 anchored, 0 unanchored.** Every in-repo reference uses the `github.inl.gov:SMART/malcolm@4290f3e9:<path>[:lines]` form (SHA present); the `…:Lxxx` shorthand correctly continues the same SHA+file. 12 carry line ranges; 1 (the `benchmark_models.py` ref in I3-02) is file-level SHA-anchored without a line range — still anchored.
- **Unanchored references requiring revision:** None. (Nit, not a doc-reference violation: I3-01's "Per global convention, use `uv`" cites a workflow convention, not a repo doc — no anchor needed.)
- **High-impact spot-check results (verified against SHA `4290f3e9`):**
  - `proposal:L305-L312` (P4.1/D0 spike, throwaway, dev-only group, `litellm<=1.82.6`) — **PASS**, exact match.
  - `proposal:L153` (cross-cutting dev-dependency-group row: hash-pinned, `litellm<=1.82.6`, never in runtime image) — **PASS**.
  - `proposal:~L500` (LiteLLM supply-chain risk row: Mode A keeps `dspy`/`litellm` out of runtime, P6.3 invariant) — **PASS**.
  - `proposal:L314-L320` (P4.2/D1 Signature + `route_metric` float/bool contract, skip-CoT <3B, "same scorer as P1.3") — **PASS**.
  - `proposal:L203-L207` (P1.3 replaces boolean `has_params` at `benchmark_models.py:432` with `param_score`) — **PASS**.
  - `proposal:L20` (routing-shortcut catalogue) — **PASS**.
  - `proposal:L88-L91` (Goal 5 — offline optimizer, artifacts baked into existing path) — **PASS**.
  - `proposal:L112-L137` (offline-optimize-lane diagram, "dev only … never in runtime image") — **PASS**.
  - `proposal:L353-L354` (P5.2 — GEPA extends `route_metric` to the feedback signature) — **PASS**.
  - `api/project/ai/tests/benchmark_models.py:L432` (`has_params = bool(sel.params) …`) — **PASS**, exact line.
- **Missing standard references:** None applicable. The subsystems touched (uv dependency management, DSPy, LiteLLM supply-chain, benchmark harness) are all covered by the anchored proposal + benchmark references.

Documentation anchoring is the strongest part of this iteration and should be treated as the template for the rest of the initiative.

## Recommendations

1. **[Blocker — Sizing/§3] Add a `sizing-rationale:` for the sub-8h issue convention.** Add a one-line `sizing-rationale:` to the iteration frontmatter (or, better, establish it once at the initiative/milestone level and reference it) documenting that this initiative deliberately sizes issues below the PMBOK 8/80 floor because solo-dev + Claude execution compresses effort, keeping 4–8 atomic, vertically-sliced issues per ~18h iteration. Do **not** merge issues to reach 8h — that would damage the clean dep-group → spike → Signature → metric seams. This single line flips the granularity finding from `needs-revision` to `pass-with-concerns`. (Applies to M2-I3-01…04; note this convention is initiative-wide — siblings M2-I1/M2-I2 share it.)
2. **[Fix] Correct the M2-I3-04 dependency symmetry.** Set I3-04 `Blocked by: M2-I3-01, M2-I3-02, M2-I3-03` (preferred — reflects the real need for `dspy` installed and the spike's findings), OR trim the redundant transitive edges from I3-01 (`Blocks: …-02, …-03`) and I3-02 (`Blocks: …-03`). Pick one so `Blocks`/`Blocked by` are symmetric as in the sibling iterations.
3. **[Refine] Tighten the goal's runtime-purity wording.** Reword "proven to sit outside the runtime image path" → "dev-scoped from creation (runtime-purity invariant proven in M3/P6.3)," matching what I3-01 actually delivers.
4. **[Refine] Close the durable-reproduction gap.** Add an acceptance criterion to M2-I3-04 (or M2-I3-03) that the *productionizable* Signature + `route_metric` reproduce the benchmark `route_score` via `dspy.Evaluate` — so the goal's reproduction claim rests on the artifacts M3 consumes, not only on the throwaway spike (I3-02).
5. **[Refine] Name the P1.3 reuse seam in M2-I3-04.** State that `route_metric` imports M1's P1.3 scorer as a shared callable (and add "M1 (P1.3 scorer — milestone prereq)" to I3-04's `Blocked by`), so "reuse verbatim" is mechanically achievable rather than an implicit reimplementation.
6. **[Optional] Add a negative-spike contingency to M2-I3-02.** One line: if zero-shot `dspy.Predict` does not reproduce `route_score` within a stated tolerance, what happens to I3-03/I3-04 (proceed / raise an OQ / escalate).
