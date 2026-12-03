**Superseded by:** the current review of the same name (round 2, after Phase-5 revision 2026-07-09).

---

---
title: "Review: Iteration 2 — Model-Fitness Matrix"
type: note
permalink: prop-grounding-0709/planning/m2-evaluate/review-iteration-2-model-fitness-matrix
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 2 — Model-Fitness Matrix

**Milestone:** M2 — evaluate
**Reviewed:** 2026-07-10
**Round:** 1
**Verdict:** needs-revision

## Summary

Substantively excellent iteration: goal coverage is complete against proposal
P4, the consume-not-fork boundary against the sibling `prop-dspy-route-0709/P1`
harness is stated crisply and correctly, the mandatory OQ-005 bidirectional
linkage check passes perfectly, and every anchored doc reference I spot-checked
resolves at `@89b4dc56`. The single blocking defect is a **Blocks/Blocked-by
asymmetry**: the reverse-edge (`Blocked by`) set forms a correct acyclic DAG,
but the forward-edge (`Blocks`) fields of issues 01/02/03 are miswired and do
not reconcile with it. This is a graph-integrity invariant (the same class as OQ
linkage and ID uniqueness), so it forces `needs-revision`. The fix is purely
mechanical — no re-planning, no scope change.

## Goal Coverage

Complete. The iteration goal (a reproducible, CI-disclosed model × quant ×
hardware matrix that **consumes** P1, scored on the held-out test split, with
Q5_K_M + quant metadata + hardware-class telemetry + a per-class recommendation)
maps cleanly onto the five issues and onto proposal P4's four deliverables
(`@89b4dc56:…grounding-telemetry-fitness-07-09-2026.md:L357-L362`):

- P4.1 runner-on-P1 → **M2-I2-01** (held-out split, no-fork verified at proposal `:L324-L332`)
- P4.2 quant → **M2-I2-02** (Q5_K_M add; `QUANT_MODELS` sweep verified to lack Q5_K_M at `benchmark_models.py:L133-L142`)
- P4.2 hardware → **M2-I2-03** (tok/s, VRAM, cold/warm, p50/p95, fit-check)
- P4.3 statistical → **M2-I2-04** (CI over `--runs`)
- P4.3 rendering → **M2-I2-05** (whitepaper matrix + per-class recommendation; success-criterion-3 anchor `:L483-L485`)

100%-rule coverage with no gaps or overlaps; the P4.3 split across 04+05 is a
legitimate seam (statistical method vs. rendering are independently testable).

## Issue Quality

High. Descriptions are specific, name the concrete surfaces to extend, and carry
per-issue anchored Notes. A developer with Claude assistance could implement
each without ambiguity. Minor observations:

- **M2-I2-02** bundles two outcomes (Q5_K_M sweep entry **and** additive
  `quant_tier`/`params_B`/`size_GB` model-card metadata). Both are small and
  cohesive under "quant dimension," so this is acceptable, not a split trigger.
- **M2-I2-03** correctly separates hardware-invariant accuracy from per-class
  latency/VRAM and names the CPU-only RSS/RAM-delta substitute — the ambiguity
  is pre-resolved by OQ-005 leanings.

## Dependency Analysis

**Blocking defect — Blocks/Blocked-by asymmetry (3 broken reciprocal edges).**
The `Blocked by` fields form a correct acyclic DAG:

- 02 ← 01, 03 ← 01, 04 ← 01, 05 ← {02, 03, 04}

The `Blocks` fields do **not** reconcile with it:

| Issue | Declares `Blocks` | Reciprocal `Blocked by` present? |
|---|---|---|
| M2-I2-01 | 02, 03 | 02 ✓, 03 ✓ — but **04 lists 01 as a blocker and 01 does not list 04** ✗ |
| M2-I2-02 | 04 | **04's `Blocked by` = [01] only; does not list 02** ✗ (should be `Blocks: 05`) |
| M2-I2-03 | 04 | **04's `Blocked by` = [01] only; does not list 03** ✗ (should be `Blocks: 05`) |
| M2-I2-04 | 05 | 05 ✓ |
| M2-I2-05 | none | n/a — but its `Blocked by` [02,03,04] is only reciprocated by 04 |

The intended DAG — evidenced by the self-consistent `Blocked by` fields and by
the prose ("M2-I2-05 … Consumes the quant dims (02), the hardware telemetry
(03), and the CI (04)") — is `01 → {02,03,04} → 05`. The `Blocks` fields encode
a different, contradictory graph (`01→{02,03}`, `02→04`, `03→04`). Not circular,
but internally inconsistent. See Recommendations for the mechanical fix.

Cross-proposal / OQ blockers are correct: 01 and 03 `Blocked by` OQ-005
(reciprocated below); 01 additionally noted `Blocked by prop-dspy-route-0709/P1`
(external, cross-proposal) in Notes — appropriate, and consistent with the
Prerequisites section and the milestone-index dependency table.

## Effort Assessment

Estimates are internally plausible for solo-dev + Claude-assisted work: 01 M
(4-6h), 02 S (3-4h), 03 M (5-7h), 04 S (3-4h), 05 S (3-4h); total ≈22h. All five
sit **below** the PMBOK 8/80 lower bound — a Section 1 hard signal, but one
covered by a frontmatter `sizing-rationale:` (see Sizing Assessment). The
relative sizing is sensible: 03 (multi-metric hardware telemetry across classes)
is correctly the heaviest; 04/05 as S are reasonable given they extend existing
`--runs` aggregation and rendering.

## Ordering

The reverse-edge DAG implies the correct plan: resolve OQ-005 → **01** → **02,
03, 04 in parallel** → **05**. Good parallelism (three-wide middle band). The
`Blocks`-field defect matters here: taken literally it would serialize 02→04 and
03→04 (quant/hardware before the CI upgrade), which is wrong — those are
independent — and it hides that 02/03 actually gate 05. Fixing the symmetry
restores the intended three-wide parallel band.

## Risks

- **OQ-005 unresolved** blocks 01 (runner home) and 03 (telemetry source +
  CPU-only substitute) — flagged in Prerequisites; resolve or record a
  risk-acceptance override before those execute. Leanings are strong (thin
  `matrix_runner.py`; Ollama `/api/ps`+`eval_count`; RSS delta), so low risk.
- **Sibling P1 not yet built** — 01 imports the loader/`route_metric`/CI-floor
  from `prop-dspy-route-0709/P1`; sequence M2 after the sibling's M1 executes.
  Correctly stated as the only hard prerequisite.
- **Hardware-class coverage** — the matrix needs stable physical hosts; the
  fail-soft "N/A — exceeds class budget" cell (extending `:L609-L639`) keeps
  partial coverage honest. Accuracy axis is hardware-invariant, so partial
  coverage still yields a valid recommendation.
- **CI method choice** (bootstrap vs t-CI) in 04 is left open in-description;
  acceptable as an implementation-time call, but worth pinning so cell
  `route_score ± CI` semantics are consistent across the whitepaper.

## Missing Issues

None material. Testing is embedded per-issue (03 carries `testing`;
reproducibility statement lives in 05's whitepaper). OQ-005 is correctly modeled
as a blocker, not an issue. No separate reproducibility-validation issue is
needed given 05's methodology/reproducibility section.

## OQ Bidirectional Linkage Check

**PASS.** OQ-005 `blocks-issues: [M2-I2-01, M2-I2-03]`.

- M2-I2-01 `Open Questions: OQ-005` → OQ-005 lists M2-I2-01 ✓
- M2-I2-03 `Open Questions: OQ-005` → OQ-005 lists M2-I2-03 ✓
- OQ-005 → M2-I2-01: issue lists OQ-005 ✓
- OQ-005 → M2-I2-03: issue lists OQ-005 ✓

No issue references an OQ absent from that OQ's `blocks-issues`, and no
`blocks-issues` entry lacks a reciprocal issue reference. Consistent with the
milestone-index Phase-4 record (`OQ-005→[M2-I2-01,M2-I2-03]`) and the OQ index
(`blocks-milestones: [M2]`). No mismatches.

## Label Compliance

**PASS.** All labels used (`eval`, `model-fitness`, `python`, `llm`,
`configuration`, `testing`, `documentation`) are defined in `labels.md`. No
unknown labels.

## Issue ID Integrity

**PASS.** Five IDs M2-I2-01…M2-I2-05, all unique, all conforming to
`M<X>-I<N>-<seq>` (X=2, N=2, seq=01–05). No collisions with M2-I1-* (the sibling
corpus-fitness iteration) or across the tree; consistent with the milestone-index
"IDs globally unique, verified" claim.

## Sizing Assessment

- **Issue count:** 5 (target 6–10). Below target but **not** in the `< 3` hard
  warn zone. Frontmatter `sizing-rationale` + the in-body Sizing note justify it:
  P4's four deliverables decomposed to five by splitting the P4.3 statistical
  seam from the rendering seam. Plausible.
- **Granularity outliers:** **all five** issues < 8h (S/M, ~3–7h) — a Section 1
  8/80-floor hard signal. Covered by a frontmatter `sizing-rationale:` invoking
  the deliberate initiative-wide sub-8h scale convention (mirrored from the
  sibling `prop-dspy-route-0709` M1-I1). Verified plausible: iteration total
  ≈22h ≈ one 8/80 package; ⅓-capacity cap ≈7.3h and the largest issue (03,
  5–7h) sits under it; each issue is a distinct independently-reviewable seam;
  merging would blur the consume-not-fork boundary. Per sizing-heuristics §3,
  a Section-1 violation **with** a plausible rationale caps the verdict at
  `pass-with-concerns` on this axis — it does **not** by itself force
  `needs-revision`.
- **Vertical slicing:** PASS. Iteration name "Model-Fitness Matrix" is an
  outcome (published artifact), not an architectural layer; issues are seams
  each delivering a vertical increment of the matrix.
- **Noun test:** PASS. Issue names name outcomes/artifacts (runner, quant
  metadata, hardware harness, CI upgrade, rendered matrix); no verb-named
  non-spike issues.
- **`sizing-rationale:` entries present:** one (frontmatter, iteration-level) —
  disposition **plausible**. No per-issue rationale required beyond it.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** yes — a comprehensive
  "Cross-cutting doc references (form-at-time-of-reference)" block (9 refs) plus
  per-issue anchored Notes.
- **Reference inventory:** ~24 references total. All in-repo refs in the preamble
  and most per-issue Notes use the full anchored form
  `github.inl.gov:SMART/malcolm@89b4dc56:<path>:L<range>`. A handful of per-issue
  inline refs use the ellipsis shorthand `…grounding-telemetry-fitness-07-09-2026.md:L164`
  (SHA dropped), but each abbreviates a file whose full SHA-anchored form is
  established in the preamble — anchored-by-context, not a violation.
- **Unanchored references requiring revision:** none.
- **High-impact spot-check results (all resolve at `@89b4dc56`):**
  - `benchmark_models.py:L133-L142` (`QUANT_MODELS`) → confirmed; **no Q5_K_M
    present** (validates the M2-I2-02 premise). PASS
  - `catalog.py:L40-L42` (`ModelDef.__slots__`) → confirmed; quant metadata
    absent (validates the additive-extension target). PASS
  - `benchmark_models.py:L145` / `:L248` / `:L580` / `:L609-L639` / `:L672-L689`
    / `:L760-L770` → all resolve (lifecycle helpers, `OLLAMA_URL` param,
    fail-soft skip, `results.jsonl` append, `--runs` mean+range). PASS
  - Proposal `:L160-L161` (consume-never-fork), `:L164` (additive model-card
    row), `:L320-L322` (P4 header/parallel-safe), `:L324-L332` (held-out split),
    `:L483-L485` (success criterion 3) → all resolve. PASS
- **Missing standard references:** none — this iteration's subsystem (benchmark
  harness / model catalog) is thoroughly cited.

**Cross-proposal consume-not-fork verification (PASS):** M2-I2-01 explicitly
frames the runner as "a new orchestration surface *around* the sibling harness,
importing its primitives … No fork of the corpus or the scorer," and
Prerequisites names P1 as "the only hard prerequisite … Consume, never fork."
This matches proposal `:L161` ("Consume, never fork; keep corpora separate").

**Parallel-safe-with-M1 verification (PASS):** The iteration correctly states it
scores routing accuracy on the sibling's **routing** corpus (P1 test split), not
M1's grounding retrieval, so it depends only on external P1 — not on M1. This is
consistent with proposal P4 ("Parallel-safe with P1–P2") and does not contradict
the milestone-index M2-level `M1` dependency (which is inherited from M2's
*other* iteration, the corpus-fitness eval = P3, that is genuinely blocked by
M1's P2).

## Recommendations

1. **(Blocking) Reconcile the `Blocks` fields with the `Blocked by` DAG.** Adopt
   the intended graph `01 → {02,03,04} → 05`:
   - **M2-I2-01:** `Blocks:` → `M2-I2-02, M2-I2-03, M2-I2-04` (add 04).
   - **M2-I2-02:** `Blocks:` → `M2-I2-05` (change 04 → 05).
   - **M2-I2-03:** `Blocks:` → `M2-I2-05` (change 04 → 05).
   - **M2-I2-04:** `Blocks: M2-I2-05` — already correct; leave as is.
   - Leave all `Blocked by` fields unchanged (they are already the correct DAG).
   Re-verify symmetry after editing: every `X Blocks Y` must have a matching
   `Y Blocked by X`, and vice-versa.
2. **(Non-blocking) Pin the CI method in M2-I2-04** (bootstrap vs t-CI) so the
   `route_score ± CI` semantics are uniform across every matrix cell in the
   whitepaper.
3. **(Non-blocking, optional) Normalize the ellipsis-shorthand doc refs** in the
   per-issue Notes to the full `@89b4dc56:` anchored form for grep-ability,
   matching the preamble. Cosmetic only.

Once Recommendation 1 lands, this iteration clears to `pass` — all mandatory
gates (OQ bidirectional linkage, ID uniqueness, consume-not-fork, sizing
rationale, doc-reference resolution) already pass.