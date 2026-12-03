---
title: "Review: Iteration 3 — Artifact Bake and Productionization"
type: note
permalink: prop-dspy-route-0709/planning/m3-optimize-ship/review-iteration-3-artifact-bake-and-productionization
tags: [planning-review, iteration-review, milestone-3]
---

# Review: Iteration 3 — Artifact Bake and Productionization

**Milestone:** M3 — optimize-ship
**Reviewed:** 2026-07-09
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

A tight, well-anchored iteration that cleanly decomposes the "winner baked +
version-stamped + runtime-purity" tail of the M3 goal into six coherent,
noun-named, vertically-sliced issues with a consistent dependency DAG and no
label/ID/OQ defects. The single Section-1 violation — every issue sits at or
below the PMBOK 8h floor — is explicitly acknowledged by a plausible
`sizing-rationale:` consistent with initiative precedent (M1-I1), so it caps
the verdict at `pass-with-concerns` rather than forcing revision. Two minor
substantive seams (the runtime version-string source for provenance telemetry;
the absent CI-floor-regression contingency) and mild effort optimism on the CI
issues are worth a one-line clarification but block nothing.

## Goal Coverage

The iteration goal maps clause-for-clause onto the issue set — a clean 100%-rule
decomposition:

- "baked (in-process extraction)" → **M3-I3-01** (extract `{instructions, demos}`
  via `program.predictors()`, no save/reload).
- "into the production `with_structured_output` prompt path preserving
  `render_tool_prompt`" → **M3-I3-02** (bake into `llm/prompts.py` + `config/prompts/*/*.yml`,
  preserve `render_tool_prompt` + `_SAFETY_SUFFIX`; transport unchanged).
- (implicit verification that the bake didn't regress) → **M3-I3-03** (M1 CI
  floor equal-or-better on held-out).
- "version-stamped with provenance" → **M3-I3-04** (`router_<optimizer>_<score>_<date>.json`
  store + provenance fields).
- "provenance telemetry" → **M3-I3-05** (artifact-version field into the P2.3
  `agent/tracing.py` → OpenSearch loop).
- "a CI invariant proves no `dspy`/`litellm` reachable from the runtime image"
  → **M3-I3-06** (import-graph/AST + container-side purity check on the merge gate).

Mode A's elegance is correctly exploited: because `render_tool_prompt` is
already the production prompt builder, baking static constants/yml into it
routes the winner into the live path with no runtime-wiring change — so no
separate "wire production to the artifact" issue is needed. The MIPROv2/GEPA
bakeoff itself is correctly out of scope here (M3-I2's job); I3 consumes the
M3-I2-05 winner. Coverage is complete.

One non-critical seam (see Missing Issues / Risks): **M3-I3-05** logs "which
baked-artifact version served each request," but no issue explicitly bakes a
runtime-readable version identifier into the code path. The chain
`01 → 04 → 05` produces the *store's* version stamp, but the runtime source of
truth that telemetry reads is left implicit.

## Issue Quality

High. Every issue carries a Description with concrete file+line anchors, an
embedded testable **Acceptance** clause, Labels, Effort, Blocks/Blocked-by,
Open Questions, and Notes with proposal citations. Nothing is ambiguous enough
to block a solo-dev-plus-Claude implementation.

Two soft notes:

- **M3-I3-05** — "the artifact-version field" needs a defined runtime source
  (see coverage seam). A one-line addition naming where the live version string
  comes from (baked constant in 02, or the canonical id from the 04 store)
  would remove the only real ambiguity in the iteration.
- **M3-I3-06** — acceptance offers two candidate mechanisms ("import-graph / AST
  check ... plus a container-side `python -c "import dspy"` expected-to-fail")
  under "E.g." The outcome (green gate that fails the merge on any
  runtime-reachable `dspy`/`litellm` import) is unambiguous; the mechanism is
  appropriately left negotiable. Acceptable.

## Dependency Analysis

DAG is correct and internally bidirectionally consistent:

- 01 Blocks 02, 04 — 02 Blocked-by 01 ✓, 04 Blocked-by 01 ✓
- 02 Blocks 03 — 03 Blocked-by 02 ✓
- 04 Blocks 05 — 05 Blocked-by 04 ✓
- 06 Blocks — / Blocked-by — (independent) ✓

No circular dependencies (two branches off 01: `01→02→03` and `01→04→05`; 06
standalone). External prerequisite `M3-I2-05` (the selected winner) is correctly
referenced on 01 and in Prerequisites. No missing intra-iteration edges are
required for correctness.

One optional edge worth considering: if the runtime version string that
**M3-I3-05** logs originates from the **M3-I3-02** bake (rather than solely the
04 store), then 05 would gain a soft dependency on 02. As currently modeled
(version comes from the 04 store), the declared `01→04→05` chain is defensible;
this is a modeling clarification, not a missing hard dependency.

## Effort Assessment

Scale in use is compressed: **S = 1–4 hr, M = 4–8 hr** (4×S + 2×M), totaling the
stated ~1.5–2.5 calendar days, consistent with proposal P6 ("M — 2 days").
Relative magnitudes are sensible: 02 (the bake, contract-preservation, tests) is
correctly the largest at M; 01/03/04 are small focused units; 05 (new field
through `tracing.py` end-to-end to OpenSearch) is reasonably M.

Mild optimism flags (watch, not block):

- **M3-I3-06** at S — an import-graph/AST tool + a container-side assertion +
  merge-gate wiring often surfaces CI/Docker-context friction; could creep to M.
- **M3-I3-05** at M — end-to-end field propagation + OpenSearch verification sits
  at the upper end of M.

All estimates are present (no INVEST-Estimable violation). All fall at/below the
8h floor — treated under Sizing, not as an effort defect.

## Ordering

Logical and dependency-implied:

1. **M3-I3-01** first (after M3-I2-05).
2. Two interleavable branches — value path `02 → 03` (bake then prove
   equal-or-better) and provenance path `04 → 05` (store then telemetry).
3. **M3-I3-06** fully independent — an ideal "fill" task once the M2 dev-only
   `dspy` group exists.

Critical path is `01 → 02 → 03` (the shippable baked prompt, proven on held-out).
For a solo dev, literal parallelism is limited, but 06 as a standalone and the
two branches give sensible scheduling slack. No reordering needed.

## Risks

- **DSPy PR #8093 demo-drop** — the entire 01 design (in-process extraction, no
  save/reload, non-empty-demos assertion) is built around this risk. Well
  mitigated.
- **M3-I2-05 winner must exist / be unambiguous** — hard prerequisite; if M3-I2
  slips or the bakeoff winner is marginal, I3 is blocked. Correctly modeled as a
  prerequisite.
- **CI-floor regression with no modeled contingency** — M3-I3-03 gates on
  delta ≥ 0, but no issue specifies what happens if the optimized winner
  *ties-or-loses* the hand-written baseline on the held-out test (keep
  hand-written? re-open the bakeoff?). Likely resolved implicitly by the M3-I2
  selection, but a one-line remediation note would close the loop.
- **Runtime version-string provenance seam** — telemetry (05) could log a
  version not authoritatively tied to the live baked constants unless a version
  identifier is baked in 02 or canonicalized in 04 (see Missing Issues).
- **Demo-to-surface mapping** — demos bake into the four per-surface yml trees
  (arkime / netbox / opensearch_dashboards / strelka, all confirmed present).
  If the winner carries demos that don't map cleanly to a surface (e.g., an
  adversarial-`unknown` example), the 02 bake target could be non-obvious. Minor.
- **LLM nondeterminism / eval-floor flakiness** — inherited by 03 from the M1
  gate (temp≈0 + seed, N-run median per proposal risks). Not re-litigated here;
  acceptable.

## Missing Issues

Decomposition is essentially complete for the stated goal. Candidates considered:

- **Runtime version identifier** — the one genuine (minor) gap: a
  runtime-readable version string that 05's telemetry reads. Best folded into 02
  (bake it alongside the prompt) or 04 (define it as the store's canonical id)
  rather than a new issue.
- **CI-floor-regression fallback** — see Risks; a note, not necessarily an issue.
- **ADR / docs update recording the cutover** (which model won, provenance) — not
  demanded by the goal; optional.
- **Dependency exclusion of `dspy`/`litellm` from the runtime image** — correctly
  *not* here; that is M2's dev-only-group job, and 06 only *asserts* the outcome.
  Proper scoping.

## OQ Bidirectional Linkage Check

`oq_files_referenced`: none. Result: **PASS (no linkage obligations, no mismatches).**

- Every issue's **Open Questions** field is `—` (M3-I3-01 through M3-I3-06). No
  issue references an OQ, so no forward-linkage obligation is triggered.
- Reverse check against `open-questions/index.md`: no OQ's `blocks-issues`
  targets an M3-I3-xx issue — OQ-001 → M1-I1-02/03; OQ-002 → M3-I2-05;
  OQ-003 → M1-I3-04/05; OQ-005 → M2-I2-01/02; OQ-004 deferred. None expect this
  iteration.
- Correctness note: **M3-I3-05**'s Notes mention OQ-003 narratively ("ties
  roadmap A2 / OQ-003, which is M1-scoped and resolved before M3 — no action
  here"). This is deliberately kept out of the **Open Questions** field, which
  is correct — placing it there would have manufactured a spurious linkage
  obligation to an M1-scoped OQ. A subtle correctness win.

No mismatches. Check passes.

## Label Compliance

All labels resolve against `labels.md` (generic + initiative extensions):

- 01 `dspy`, `python` ✓ · 02 `routing`, `python` ✓ · 03 `eval-harness`,
  `testing` ✓ · 04 `dspy`, `configuration` ✓ · 05 `routing`, `integration` ✓ ·
  06 `supply-chain`, `testing` ✓

No unknown labels. PASS.

## Issue ID Integrity

IDs M3-I3-01, -02, -03, -04, -05, -06 — all unique, all conform to
`M<X>-I<N>-<seq>` (`M3-I3-NN`), contiguous, no collisions, no format errors.
PASS.

## Sizing Assessment

- **Issue count:** 6 (target 6–10 absent team sizing; within the solo-dev+Claude
  4–8/iteration band). No warn signal. PASS.
- **Granularity outliers:** All 6 issues fall at/below the PMBOK 8h floor
  (S = 1–4h ×4: 01, 03, 04, 06; M = 4–8h ×2: 02, 05). This fires the `< 8h`
  Section-1 hard signal for the whole set. No issue approaches the 80h ceiling;
  no split candidates. Covered by a plausible `sizing-rationale:` → treated as a
  soft-warn outlier, not a revision trigger.
- **Vertical slicing:** PASS. The name "Artifact Bake and Productionization"
  and the rationale describe an outcome ("the winning artifact live in the
  production `with_structured_output` path with a proven-DSPy-free runtime"), and
  the issues cut vertically (`01→02→03` delivers a proven baked prompt
  end-to-end; `04→05` delivers provenance end-to-end; 06 the purity guarantee) —
  not a "prompts layer / telemetry layer" horizontal split.
- **Noun test:** PASS. All issues name outcomes — extraction (01), prompt (02),
  verification (03), store (04), telemetry (05), invariant (06). None are
  verb-led non-spikes.
- **`sizing-rationale:` entries present:** one iteration-level entry —
  **disposition: plausible.** It correctly identifies the sub-8h reality,
  justifies non-merging on reviewability/atomicity grounds, and cites consistency
  with initiative precedent (M1-I1). Per sizing-heuristics § 3, a Section-1
  violation with a plausible rationale caps the verdict at `pass-with-concerns`.
  - *Precision nit:* the rationale names only the **four S-rated** issues as
    "below the strict PMBOK 8h floor," but the two **M-rated** issues (4–8h) are
    also ≤ the floor (only the exact top of their range touches 8h). The rationale
    slightly understates the extent (all 6, not 4, are ≤ floor). This does not
    change plausibility — the same reviewability logic applies to 02/05 — but the
    framing could read as if 02/05 are safely above the floor when they are not.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** YES — a "Documentation references
  consulted during planning" section (11 refs) plus a "Proposal anchors" section
  (5 anchors). Unusually thorough.
- **Reference inventory:** ~16 distinct references — **all anchored**, 0
  unanchored. In-repo refs use the full `github.inl.gov:SMART/malcolm@4290f3e9:<path>:<Lrange>`
  format (host:group/repo@SHA:path[:lines]). No basic-memory or web refs (so no
  `(retrieved …)` needed). Per-issue Notes use a `...:Lxxx` shorthand that elides
  the SHA-bearing prefix established in the preamble/anchors — the SHA is
  unambiguously present in-file, so these are treated as anchored (minor
  stylistic point only, not an unanchored-reference finding).
- **High-impact spot-check results (all against `4290f3e9`, verified exact):**
  - `render_tool_prompt` @ `api/project/ai/llm/prompts.py:L69` — PASS (def on L69).
  - `_SAFETY_SUFFIX` @ `api/project/ai/agent/safety.py:L125` — PASS (assignment on L125).
  - `agent/tracing.py` exists — PASS.
  - `config/prompts/` subtrees arkime / netbox / opensearch_dashboards / strelka
    — PASS (all four present, matching the claim).
  - Proposal P6.1 @ `L399–405`, P6.2 @ `L407–411`, P6.3 @ `L414–418` — PASS
    (exact line-for-line).
  - Cross-cutting integration table @ `L150` (bake must preserve
    `render_tool_prompt` + `_SAFETY_SUFFIX`) — PASS (exact).
  - Production transport unchanged @ `L128–133` — PASS.
  - Success criterion 3 @ `L513` (matches-or-beats on held-out ≥3 spectrum
    models, no `dspy`/`litellm` reachable from runtime) — PASS (exact).
  - P2.3 telemetry (T6) @ `L251–256`, supply-chain risk @ `L500`, demo-drop
    risk @ `L502` — PASS.
  - Commit `4290f3e9` resolves (`test(bench): averaged size + quant sweep …`,
    2026-07-09).
- **Missing standard references:** none. Every subsystem the iteration touches —
  prompt/render contract, safety suffix, observability/telemetry
  (`tracing.py` → OpenSearch), supply-chain (`dspy`/`litellm` exclusion), the CI
  floor gate — is cited with an anchored, resolving reference. Exemplary hygiene.

## Recommendations

1. **(Substantive, minor)** Clarify the runtime version-string source that
   **M3-I3-05** telemetry reads — fold a runtime-readable version identifier into
   **M3-I3-02** (bake it alongside the prompt) or define it as the canonical id
   of the **M3-I3-04** store. This closes the only real seam between the store's
   version stamp and what the live path actually emits.
2. **(Substantive, minor)** Add a one-line contingency to **M3-I3-03** (or its
   Notes) for the case where the baked winner does *not* achieve delta ≥ 0 on the
   held-out test (retain hand-written prompt / re-open bakeoff), even if that
   decision is considered settled by M3-I2 selection.
3. **(Sizing rationale precision)** Amend the frontmatter `sizing-rationale:` to
   acknowledge that all six issues — not only the four S-rated ones — sit at/below
   the 8h floor (the two M-rated issues are 4–8h). The justification is unchanged;
   this only removes the implication that 02/05 clear the floor.
4. **(Watch, no change required)** Track possible effort creep on **M3-I3-06**
   (CI + container-side purity check + merge-gate wiring at S) and **M3-I3-05**
   (end-to-end field + OpenSearch verification at M); re-estimate to M / upper-M
   if execution surfaces CI/Docker friction.

None of the above are blocking. The OQ-linkage, dependency, label, ID,
vertical-slice, noun-test, and documentation-anchoring dimensions are all clean;
the sole Section-1 outlier is justified. Proceed after acknowledging the sizing
outlier and (ideally) tightening the version-string seam.
