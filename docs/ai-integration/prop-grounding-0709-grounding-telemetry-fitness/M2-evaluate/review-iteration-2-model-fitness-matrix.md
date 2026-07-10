---
title: "Review: Iteration 2 — Model-Fitness Matrix"
type: note
permalink: prop-grounding-0709/planning/m2-evaluate/review-iteration-2-model-fitness-matrix
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 2 — Model-Fitness Matrix

**Milestone:** M2 — evaluate
**Reviewed:** 2026-07-10
**Round:** 2
**Verdict:** pass-with-concerns

## Summary

Round-2 re-review after the Phase-5 revision. **The single round-1 blocker — the
`Blocks`/`Blocked by` asymmetry — is fully resolved.** All six forward edges now
reciprocate a reverse edge and vice-versa; the DAG is `01 → {02,03,04} → 05`,
acyclic, and matches both the prose and the intended three-wide parallel band.
Every other mandatory gate that passed in round 1 still passes (OQ-005
bidirectional linkage, ID uniqueness, label compliance, consume-not-fork,
parallel-safe-with-M1, anchored-reference resolution at `@89b4dc56`). The verdict
is **`pass-with-concerns`, not `pass`**, solely because the deliberate
initiative-wide sub-8h sizing convention is a Section-1 8/80-floor outlier that —
even with a plausible `sizing-rationale:` — caps the verdict at
`pass-with-concerns` per sizing-heuristics §3. This matches the sibling M2-I1
review verdict (also `pass-with-concerns`). No further revision is required to
proceed.

## Goal Coverage

Unchanged from round 1: complete. The iteration goal (a reproducible,
CI-disclosed model × quant × hardware matrix that **consumes** `prop-dspy-route-0709/P1`,
scored on the held-out test split, with Q5_K_M + quant metadata + hardware-class
telemetry + a per-class recommendation) maps cleanly onto the five issues and
onto proposal P4's four deliverables:

- P4.1 runner-on-P1 → **M2-I2-01** (held-out split, no-fork)
- P4.2 quant → **M2-I2-02** (Q5_K_M add; `QUANT_MODELS` verified to lack Q5_K_M)
- P4.2 hardware → **M2-I2-03** (tok/s, VRAM, cold/warm, p50/p95, fit-check)
- P4.3 statistical → **M2-I2-04** (CI over `--runs`)
- P4.3 rendering → **M2-I2-05** (whitepaper matrix + per-class recommendation)

100%-rule coverage, no gaps or overlaps; the P4.3 split across 04+05 remains a
legitimate seam (statistical method vs. rendering are independently testable).

## Issue Quality

Unchanged and high. Descriptions are specific, name the concrete surfaces to
extend, and carry per-issue anchored Notes. A developer with Claude assistance
could implement each without ambiguity. Prior observations still hold and are
non-blocking: M2-I2-02 bundles the Q5_K_M sweep entry with the additive model-card
metadata (cohesive under "quant dimension," acceptable), and M2-I2-03 correctly
separates hardware-invariant accuracy from per-class latency/VRAM and names the
CPU-only RSS/RAM-delta substitute.

## Dependency Analysis

**Round-1 blocker RESOLVED — `Blocks`/`Blocked by` now fully symmetric.** The
revised fields are:

| Issue | `Blocks` | `Blocked by` |
|---|---|---|
| M2-I2-01 | 02, 03, 04 | OQ-005 |
| M2-I2-02 | 05 | 01 |
| M2-I2-03 | 05 | 01 |
| M2-I2-04 | 05 | 01 |
| M2-I2-05 | — | 02, 03, 04 |

Edge-by-edge reciprocity check (the exact round-1 defect):

| Forward edge (`X Blocks Y`) | Reciprocal (`Y Blocked by X`) |
|---|---|
| 01 → 02 | 02 blocked-by 01 ✓ |
| 01 → 03 | 03 blocked-by 01 ✓ |
| 01 → 04 | 04 blocked-by 01 ✓ |
| 02 → 05 | 05 blocked-by 02 ✓ |
| 03 → 05 | 05 blocked-by 03 ✓ |
| 04 → 05 | 05 blocked-by 04 ✓ |

And the reverse direction (`Y Blocked by X` ⇒ `X Blocks Y`) holds for all six
edges. Every `Blocks` edge has a reciprocal `Blocked by` and vice-versa — the
round-1 miswiring (01 omitting 04; 02/03 pointing at 04 instead of 05) is
corrected exactly as round-1 Recommendation 1 prescribed. The resulting DAG
`01 → {02,03,04} → 05` is **acyclic** and now matches the prose ("M2-I2-05 …
Consumes the quant dims (02), the hardware telemetry (03), and the CI (04)").

Cross-proposal / OQ blockers are correct: 01 `Blocked by OQ-005`; 01 also noted
`Blocked by prop-dspy-route-0709/P1` (external, cross-proposal) in Notes and in
Prerequisites — appropriate and consistent with the milestone-index dependency
table.

**Minor, non-blocking:** OQ-005 gates both 01 and 03 (per Prerequisites and per
each issue's `Open Questions` field), but only 01 surfaces OQ-005 in its
`Blocked by` line; 03's `Blocked by` lists only M2-I2-01. This is a cosmetic
representation asymmetry in the `Blocked by` line, not a linkage failure — the
mandatory OQ linkage runs through the `Open Questions` field, which is symmetric
(see below). Optional to normalize.

## Effort Assessment

Unchanged and internally plausible for solo-dev + Claude-assisted work: 01 M
(4-6h), 02 S (3-4h), 03 M (5-7h), 04 S (3-4h), 05 S (3-4h); total ≈22h. All five
sit below the PMBOK 8/80 lower bound — a Section-1 hard signal covered by the
frontmatter `sizing-rationale:` (see Sizing Assessment). Relative sizing is
sensible: 03 (multi-metric hardware telemetry across classes) is correctly the
heaviest and still sits under the ⅓-iteration-capacity cap (~7.3h).

## Ordering

The symmetric DAG now implies the correct, unambiguous plan: resolve OQ-005 →
**01** → **02, 03, 04 in parallel** → **05**. The round-1 note that the miswired
`Blocks` fields would have wrongly serialized 02→04 and 03→04 is now moot — the
corrected edges restore the intended three-wide parallel middle band. Good
parallelism; no further ordering concern.

## Risks

Unchanged from round 1; all previously identified and mitigated:

- **OQ-005 unresolved** blocks 01 (runner home) and 03 (telemetry source +
  CPU-only substitute) — flagged in Prerequisites; resolve or record a
  risk-acceptance override before those execute. Leanings are strong, so low risk.
- **Sibling P1 not yet built** — 01 imports the loader/`route_metric`/CI-floor
  from `prop-dspy-route-0709/P1`; correctly stated as the only hard prerequisite;
  sequence M2 after the sibling's M1 executes.
- **Hardware-class coverage** — the fail-soft "N/A — exceeds class budget" cell
  keeps partial coverage honest; the accuracy axis is hardware-invariant, so
  partial coverage still yields a valid recommendation.
- **CI method choice** (bootstrap vs t-CI) in 04 remains left to
  implementation-time; still worth pinning so `route_score ± CI` semantics are
  uniform across the whitepaper (carried non-blocking recommendation).

## Missing Issues

None material. Testing is embedded per-issue (03 carries `testing`;
reproducibility statement lives in 05's whitepaper). OQ-005 is correctly modeled
as a blocker, not an issue.

## OQ Bidirectional Linkage Check

**PASS.** OQ-005 (`OQ-005-matrix-runner-home-and-telemetry-source.md`)
`blocks-issues: [M2-I2-01, M2-I2-03]`.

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
`M<X>-I<N>-<seq>` (X=2, N=2, seq=01–05). No collisions with M2-I1-* or across the
tree; consistent with the milestone-index "IDs globally unique, verified" claim.

## Sizing Assessment

- **Issue count:** 5 (target 6–10). Below target but **above** the `< 3` warn
  line, so it does not trip a Section-1 count warn or hard signal. Frontmatter
  `sizing-rationale` + the in-body Sizing note justify it: P4's four deliverables
  decomposed to five by splitting the P4.3 statistical seam from the rendering
  seam. Plausible.
- **Granularity outliers:** **all five** issues < 8h (S/M, ~3–7h) — a Section-1
  8/80-floor hard signal. Covered by a frontmatter `sizing-rationale:` invoking
  the deliberate initiative-wide sub-8h scale convention (mirrored from the
  sibling `prop-dspy-route-0709` M1-I1). Verified plausible: iteration total
  ≈22h ≈ one 8/80 package; ⅓-capacity cap ≈7.3h and the largest issue (03,
  5–7h) sits under it; each issue is a distinct independently-reviewable seam;
  merging would blur the consume-not-fork boundary. Per sizing-heuristics §3,
  a Section-1 violation **with** a plausible rationale caps the verdict at
  **`pass-with-concerns`** — it does not force `needs-revision`, but it does
  prevent a clean `pass`. This is the sole residual concern behind the round-2
  verdict, and it matches the sibling M2-I1 review's disposition.
- **Vertical slicing:** PASS. Iteration name "Model-Fitness Matrix" is an outcome
  (published artifact), not an architectural layer.
- **Noun test:** PASS. Issue names name outcomes/artifacts (runner, quant
  metadata, hardware harness, CI upgrade, rendered matrix); no verb-named
  non-spike issues.
- **`sizing-rationale:` entries present:** one (frontmatter, iteration-level) —
  disposition **plausible**. No per-issue rationale required beyond it.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** yes — a comprehensive "Cross-cutting doc
  references (form-at-time-of-reference)" block (9 refs) plus per-issue anchored
  Notes.
- **Reference inventory:** ~24 references total. In-repo refs in the preamble and
  most per-issue Notes use the full anchored form
  `github.inl.gov:SMART/malcolm@89b4dc56:<path>:L<range>`. A handful of per-issue
  inline refs use the ellipsis shorthand (`…grounding-telemetry-fitness-07-09-2026.md:L164`)
  whose full SHA-anchored form is established in the preamble — anchored-by-context,
  not a violation.
- **Unanchored references requiring revision:** none.
- **High-impact spot-check results (all resolve at `@89b4dc56`, re-verified this
  round):**
  - `benchmark_models.py:L133-L142` (`QUANT_MODELS`) → confirmed; **no Q5_K_M
    present** (validates the M2-I2-02 premise). PASS
  - `catalog.py:L40-L42` (`ModelDef.__slots__`) → confirmed; quant metadata
    (`quant_tier`/`params_B`/`size_GB`) absent (validates the additive-extension
    target). PASS
  - Proposal `:L320-L332` (P4 header, "Parallel-safe with P1–P2", P4.1 held-out
    split + "No fork of the corpus or scorer") → resolves. PASS
  - Proposal `:L161` ("Consume, never fork; keep corpora separate") and `:L164`
    (additive model-card row, mirrors sibling `temperature`/`seed`) → resolve. PASS
- **Missing standard references:** none — the benchmark-harness / model-catalog
  subsystem is thoroughly cited.

**Cross-proposal consume-not-fork verification (PASS):** M2-I2-01 frames the
runner as "a new orchestration surface *around* the sibling harness, importing
its primitives … No fork of the corpus or the scorer," and Prerequisites names P1
as "the only hard prerequisite … Consume, never fork." Matches proposal `:L161`.

**Parallel-safe-with-M1 verification (PASS):** The iteration scores routing
accuracy on the sibling's **routing** corpus (P1 test split), not M1's grounding
retrieval, so it depends only on external P1 — not on M1. Consistent with
proposal P4 ("Parallel-safe with P1–P2") and does not contradict the
milestone-index M2-level `M1` dependency (inherited from M2's *other* iteration,
the corpus-fitness eval = P3).

## Recommendations

1. **(Resolved — was the round-1 blocker.)** The `Blocks`/`Blocked by`
   reconciliation to `01 → {02,03,04} → 05` has been applied correctly and
   verified symmetric. No action.
2. **(Non-blocking, carried.)** Pin the CI method in M2-I2-04 (bootstrap vs t-CI)
   so `route_score ± CI` semantics are uniform across every matrix cell.
3. **(Non-blocking, optional.)** Surface OQ-005 in M2-I2-03's `Blocked by` line
   for parity with M2-I2-01 (or drop it from 01's for the inverse consistency) —
   the `Open Questions` linkage is already symmetric, so this is cosmetic.
4. **(Non-blocking, optional.)** Normalize the ellipsis-shorthand doc refs in the
   per-issue Notes to the full `@89b4dc56:` anchored form for grep-ability.

The mandatory graph-integrity gate that forced round-1 `needs-revision` is
cleared. The residual `pass-with-concerns` is solely the plausibly-justified
Section-1 sub-8h sizing outlier (capped, not blocked, per sizing-heuristics §3),
consistent with the sibling M2-I1 verdict. The iteration is cleared to proceed;
Recommendations 2–4 are optional polish and require no re-review.
