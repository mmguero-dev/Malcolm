---
title: "Review: Iteration 1 — Sampling Controls and Strategy Bakeoff"
type: note
permalink: prop-dspy-route-0709/planning/m2-tune/review-iteration-1-sampling-controls-and-strategy-bakeoff
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 1 — Sampling Controls and Strategy Bakeoff

**Milestone:** M2 — tune
**Reviewed:** 2026-07-09
**Round:** 2
**Verdict:** pass-with-concerns

## Summary

The Round 1 blocker is resolved: a `sizing-rationale:` is now present in frontmatter, it is targeted at the actual violation (all five issues fall below the PMBOK 8/80 lower bound), and it is plausible — it cites an initiative-wide scale convention, argues merge-resistance across real seams, respects the ⅓-iteration-capacity cap, and grounds the compressed hours in solo-dev + Claude-assisted execution. All other dimensions check out: goal coverage is complete, dependencies are internally consistent and acyclic, IDs and labels are clean, and every doc reference is SHA-anchored and resolves. Because a Section 1 hard signal (`< 8h` on every issue) still fires and is carried by a rationale rather than removed, the verdict is capped at `pass-with-concerns` per sizing-heuristics §3 — not `pass`.

## Goal Coverage

The iteration goal — routing generation params (`temperature`/`seed`/`structured_output`) tunable and honored across the provider spectrum, and the best safety strategy per model known from a bakeoff — is fully covered:

- **`temperature`/`seed` tunable via card:** M2-I1-01 (add fields to `ModelDef`) → M2-I1-02 (thread through `build_chat_model` into all three provider branches). Both halves of "via the model card + factory" are present.
- **`structured_output` honored:** M2-I1-03 wires the loaded-but-ignored field into the construction path.
- **Best strategy per model known:** M2-I1-04 (temperature-variance sweep + near-temp-0 baseline) and M2-I1-05 (single vs two-step vs router-then-params bakeoff) produce the per-model-size winner that feeds M3 target selection.

No critical gaps. Minor observation: `seed` reproducibility is validated only indirectly via M2-I1-04's near-temp-0 exact-match reproducibility work; there is no standalone "seed determinism" check, but folding it into the variance sweep is reasonable and not a coverage hole.

## Issue Quality

Issue descriptions are strong — each carries precise file/line anchors, a proposal cross-reference, and an explicit statement of the seam it owns. A developer with Claude assistance could implement each without further clarification, with one soft spot:

- **M2-I1-05** contains an open-ended clause — "add a minimal harness variant if one does not already exist" for the router-then-params arm. This is the only under-specified sub-task in the iteration; the reviewer should expect the executor to first confirm whether the third arm already exists in the M1 harness before sizing the work (see Effort and Risks).

All other issues (01–04) are unambiguous.

## Dependency Analysis

Internal edges are bidirectionally consistent and acyclic:

- 01 Blocks 02, 03 ↔ 02 Blocked-by 01, 03 Blocked-by 01 ✓
- 02 Blocks 03, 04, 05, M2-I2-01 ↔ 03 Blocked-by 02, 04 Blocked-by 02, 05 Blocked-by 02 ✓ (M2-I2-01 is a forward cross-iteration edge — cannot be verified from within this iteration, but is internally coherent)
- 04 Blocks 05 ↔ 05 Blocked-by 04 ✓

Topological order: 01 → 02 → {03, 04} → 05. No cycles. The milestone prereq **M1 (harness)** is correctly declared as a blocker on the two harness-consuming issues (04, 05) and echoed in Prerequisites. Note: 03's `Blocked-by: 01, 02` lists 01 explicitly even though 01→02→03 already implies it transitively — harmless redundancy, not an error.

## Effort Assessment

Estimates: 01=S(2h), 02=M(5h), 03=S(2h), 04=M(5h), 05=M(7h); total ~21h. Internally consistent with the file's own S=1–4h / M=4–8h legend. Relative sizing is sensible: schema-only additions (01, 03) as S; multi-branch threading + tests (02) and a cross-model harness sweep (04) as M; the three-arm bakeoff (05) as the largest at 7h. Two flags:

- **M2-I1-05 (7h) sits exactly at the ⅓-iteration-capacity cap** (⅓ × 21h = 7h). It is also the issue carrying the "add a minimal harness variant if one does not already exist" unknown. If that arm must be built, real effort could breach the cap — the estimate is the most optimistic in the set.
- All five estimates fall below the 8/80 floor — see Sizing Assessment; accepted via rationale.

## Ordering

Order is well-implied by the dependency graph and near-optimal for a solo executor: 01 must land first (schema seam everything reads), then 02 (factory pass-through, the widest fan-out node), after which 03 (structured-output) and 04 (variance sweep) are independent and parallelizable, converging on 05 (bakeoff). Given solo-dev capacity, serial execution in ID order is fine; the only genuine parallelism opportunity (03 ‖ 04) is correctly left available rather than serialized by a spurious edge.

## Risks

- **M1 completeness gates the back half.** M2-I1-04 and -05 need M1's versioned corpus, shared scorer, and CI floor gate. If M1 slips, the two eval issues stall; the first three issues (schema/factory/structured-output) can proceed regardless. Correctly surfaced in Prerequisites.
- **M2-I1-05 third-arm scope.** "router-then-params" may require net-new harness code; the 7h estimate assumes minimal new work. This is the top execution risk.
- **Cross-tree ownership of the substrate.** `ModelDef` + loader are owned by sibling `prop-langgraph-0513`; issues 01/03 are constrained to additive, loader-compatible, optional fields. A concurrent schema change in the sibling tree is a coordination risk (acknowledged in 01's Notes).
- **near-temp-0 vs N-sample tension.** M2-I1-04's reproducibility baseline is in tension with iteration 2's temperature>0 self-consistency; correctly deferred to OQ-005 / M2-I2-02 rather than resolved here.

## Missing Issues

No obvious missing issues. The two candidates considered and dismissed as appropriately folded-in:

- Bulk update of the ~28 existing `*.yml` cards with the new near-temp-0 default — folded into M2-I1-04's "applied near-temp-0 default" outcome; the new card fields are optional with safe defaults (01), so no separate migration issue is required.
- A dedicated seed-determinism validation — subsumed by M2-I1-04's reproducibility work (see Goal Coverage).

## OQ Bidirectional Linkage Check

`oq_files_referenced: none`, and this is corroborated: every issue's **Open Questions** field is `—`. No issue formally references an OQ, so there is no forward-direction link to verify.

Reverse direction: the OQ index shows **OQ-005** with `Blocks: M2-I2-01, M2-I2-02` — both in iteration 2, neither in this iteration. No active OQ lists any `M2-I1-xx` issue in its blocks, so there is no reverse-direction obligation on this iteration either.

Observation (not a linkage failure): M2-I1-04's Notes mention OQ-005 in prose ("that trade-off is surfaced by OQ-005 and handled in M2-I2-02"). This is an informational cross-reference, not a formal `Open Questions:` entry, and it is consistent with OQ-005's `blocks-issues` (which correctly points at M2-I2-02, not M2-I1-04). No mismatch. **Linkage check passes.**

## Label Compliance

All labels used are defined in `labels.md`:

- 01: python, llm, configuration — all present
- 02: python, llm — all present
- 03: python, llm, routing — all present
- 04: testing, eval-harness, llm — all present
- 05: testing, eval-harness, routing — all present

No unknown labels.

## Issue ID Integrity

IDs M2-I1-01 through M2-I1-05: all unique, sequential, and conforming to `M<X>-I<N>-<seq>`. No collisions, no format errors.

## Sizing Assessment

- **Issue count:** 5 (target 6–10 absent team sizing; team context is solo-dev + Claude at ~4–8 issues/iteration, so 5 is in-band; warn thresholds are `<3`/`>10`, neither tripped). No signal.
- **Granularity outliers:** ALL FIVE issues violate the 8/80 lower bound — 01 (2h), 02 (5h), 03 (2h), 04 (5h), 05 (7h). This is a Section 1 **hard signal** (`< 8h` issue). It is carried, not removed, by the `sizing-rationale:`.
- **Vertical slicing:** pass. Iteration name ("Sampling Controls and Strategy Bakeoff") names two shippable outcomes, not an architectural layer. Internal issues split the "params honored end-to-end" slice along SPIDR Interfaces/Paths (card → factory → structured-output) plus two eval outcomes — a legitimate vertical decomposition, not a horizontal ("schema iteration"/"UI iteration") split.
- **Noun test:** pass. All names are outcome nouns — "fields", "pass-through", "field", "report + baseline", "bakeoff". "Honored" (03) is a past-participle adjective on a noun, not an imperative verb. No verb-named non-spike issues.
- **`sizing-rationale:` entries present:** one, iteration-level — disposition **plausible**. It (a) names the exact violation (all issues below the 8/80 floor), (b) cites an initiative-wide scale convention with precedent (M3-I1 iteration + sibling `prop-langgraph-0513` tree — asserted, not independently verified here, but consistent with the known project structure), (c) gives a concrete merge-resistance argument across five real seams (INVEST-Independent / SPIDR-Interfaces), (d) correctly notes no issue exceeds the ⅓-capacity cap (7h = exactly ⅓ × 21h — at, not over), and (e) grounds the compressed hours in solo-dev + Claude-assisted execution, which is why the human-oriented 8/80 floor does not map cleanly. Per §3, a Section 1 violation with a plausible rationale caps the verdict at `pass-with-concerns`. Caveat carried into Recommendations: the ⅓-cap claim rests on M2-I1-05 landing at exactly 7h.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** no — there is no formal "Documentation references consulted during planning" preamble. Treated as **not-required** here: the subsystems touched (model-card schema, model factory, eval harness, routing/safety) are not the TLS/ingress/secrets/CNPG/observability class that triggers a mandatory preamble, and the governing standard (the proposal doc) is densely and correctly cited inline in Prerequisites and every issue's Notes. Soft observation only.
- **Reference inventory:** ~15 references total (Prerequisites: 1; per-issue Notes across 01–05: ~14). **All anchored** — every in-repo reference carries the `github.inl.gov:SMART/malcolm@4290f3e9:<path>:<lines>` form, and the `…:Lnn` ellipsis shorthands inherit the established `@4290f3e9` SHA within the same Note. **0 unanchored.** No bare `docs/foo.md`-style paths.
- **Unanchored references requiring revision:** none.
- **High-impact spot-check results** (all at cited SHA 4290f3e9, which resolves to commit "test(bench): averaged size + quant sweep results"):
  - `catalog.py:L37-L53` → PASS. `ModelDef.__slots__` contains no `temperature`/`seed` (validates M2-I1-01's "additive fields" premise); L53 loads `structured_output` default `'json'` (validates M2-I1-03's "loaded but ignored" premise).
  - `factory.py:L30-L73` → PASS. `build_chat_model` with exactly the three provider branches described; Ollama hard-wires `num_predict=max_tokens` and passes no temperature/seed; Anthropic/OpenAI likewise pass no sampling params (validates M2-I1-02's premise precisely).
  - `safety.py:L745` → PASS. Resolves to `def _safety_two_step_impl(`.
  - `safety.py:L811` → PASS. Resolves to the "Patch 15 … routing-shortcut catalogue" marker comment.
  - `safety.py:L613` → PASS with a minor precision note. L613 is the `def _safety_single_impl` line; the literal `with_structured_output(ToolSelection)` contract is documented in that function's docstring at L618 and dispatched via the `_invoke_structured` helper (`model.with_structured_output(schema)` at L309). The anchor lands on the owning function rather than the exact call site — accurate construct, slightly coarse line target.
- **Missing standard references:** none. No touched subsystem lacks a doc reference.

## Recommendations

1. **Proceed.** The Round 1 blocker (missing `sizing-rationale:`) is fixed and the rationale is plausible; no revision is required. Acknowledge the one carried concern below before starting.
2. **(Acknowledge, non-blocking) Sub-8h granularity is accepted-with-concern, not resolved.** Every issue is below the 8/80 floor; execution proceeds on the strength of the rationale. Keep the rationale text immutable (per §3, edit only by re-running the review).
3. **(Watch, M2-I1-05) De-risk the third bakeoff arm early.** Before committing to the 7h estimate, confirm whether a "router-then-params" harness variant already exists. If it must be built, the issue will breach both the M-size ceiling and the ⅓-iteration-capacity cap the rationale relies on — at which point re-size (and re-run this review, since that would invalidate the rationale's ⅓-cap claim).
4. **(Optional, cosmetic) Tighten the `safety.py:L613` anchor** in M2-I1-03's Notes to point at the actual `with_structured_output(ToolSelection)` construct (docstring L618 / dispatch helper ~L309) rather than the `_safety_single_impl` def line. Non-blocking; the reference resolves to the correct function today.
