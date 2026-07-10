---
title: "Review: Iteration 1 — Telemetry Index and Producer"
type: note
permalink: prop-grounding-0709/planning/m3-observe/review-iteration-1-telemetry-index-and-producer
tags: [planning-review, iteration-review, milestone-3]
---

# Review: Iteration 1 — Telemetry Index and Producer

**Milestone:** M3 — observe
**Reviewed:** 2026-07-10
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

A tightly-scoped, well-anchored iteration that stands up the net-new
`malcolm_ai_telemetry-*` fact-table index (schema + bootstrap/rollover) and the
producer drain, exactly matching proposal P5.1/P5.2 and correctly refusing to
extend the locked `traces`/`checkpoints` templates. Goal coverage is complete,
OQ bidirectional linkage is clean, IDs and labels are valid, and every anchored
reference I spot-checked resolves at SHA `89b4dc56`. The verdict is capped at
`pass-with-concerns` for one reason: every issue is sub-8h (below the PMBOK 8/80
floor). A plausible `sizing-rationale:` is present, so this is an
acknowledge-and-proceed concern, not a blocker. Two minor documentation
concerns follow.

## Goal Coverage

Full. The five issues realize the whole iteration goal and both proposal
sub-phases:

- **M3-I1-01** — the explicit (non-`dynamic:true`) mapping carrying the full
  P5.1 field set including the corpus-fitness `tier_*`/`route_confidence`
  columns (schema half of P5.1).
- **M3-I1-02** — bootstrap registration + the net-new rollover write-alias
  (rollover half of P5.1).
- **M3-I1-03** — the graph-end drain of the deferred audit write (P5.2).
- **M3-I1-04** — the T6 co-producer alignment contract + shared writer helper
  ("T6 alignment confirmed" deliverable of P5.2).
- **M3-I1-05** — the hermetic integrity test (verifiable half of the goal).

Iteration 2's deferral of dashboards, ISM retention, and query hashing/redaction
is correct and matches the milestone-index breakdown. The soft dependency on
M1/M2 for *populating* the `tier_*` columns (vs. *authoring* them here) is
stated accurately and does not create a coverage gap — the schema ships
unpopulated by design so offline eval and runtime telemetry share one signal
definition.

## Issue Quality

High. Each issue names the concrete files it touches, the exact field/type
contract, the idiom to mirror (`_put_traces_template`/`_ensure_traces_index`),
and the proposal deliverable it realizes. The `AuditEntry`→fact-table field
mapping in M3-I1-03 is spelled out field-by-field, which removes ambiguity for
the implementer. No issue needs more detail to be actionable.

One clarity nit (not a quality blocker): M3-I1-01 and M3-I1-04 both reference
"OQ-003" meaning the **roadmap/proposal** OQ-003 (telemetry naming, already
resolved to the underscore form). This initiative's **local** OQ-003 is an
unrelated, still-open question ("Tier-0 area grouping source", blocks M1). A
reader cross-referencing the local OQ index will hit a name collision. The
collision is inherited from the proposal itself (P5.1's header also says "OQ-003
naming resolved"), so it is defensible, but a parenthetical like "(roadmap
OQ-003, not this tree's OQ-003)" would prevent confusion. No linkage impact —
OQ-003 is correctly absent from every issue's "Open Questions" field.

## Dependency Analysis

The DAG is well-formed and acyclic:

- `M3-I1-01` → `M3-I1-02`, `M3-I1-03`, `M3-I1-04` (all Blocked-by reciprocate).
- `M3-I1-02` + `M3-I1-03` → `M3-I1-05` (reciprocated).
- `M3-I1-04` blocks nothing (correctly — it only informs sibling T6 execution).

Cross-iteration forward edges into Iteration 2 all point to real IDs
(`M3-I2-01/02/03/04` exist). Reciprocity checks:

- `M3-I1-01` → `M3-I2-03` ✓ (I2-03 Blocked-by lists M3-I1-01), → `M3-I2-04` ✓.
- `M3-I1-02` → `M3-I2-02` ✓.
- `M3-I1-03` → `M3-I2-01` ✓.

**One symmetry inconsistency (soft):** `M3-I1-01`'s Blocks enumerates
*transitive* descendants (`M3-I1-05`, `M3-I2-01`) whose Blocked-by lists only
their *proximate* parent (`M3-I1-05` ← I1-02/I1-03; `M3-I2-01` ← I1-03). The
edges are transitively satisfied and introduce no cycle, but strict pairwise
Blocks/Blocked-by symmetry is not maintained. This is a consistent
"root-node lists full downstream fan-out" authoring convention, not a random
error. Recommend either trimming `M3-I1-01`'s Blocks to direct dependents
(I1-02, I1-03, I1-04, I2-03, I2-04) or documenting the convention.

## Effort Assessment

Estimates: I1-01 S(3–4h), I1-02 S(3–4h), I1-03 M(5–6h), I1-04 S(2–3h),
I1-05 S(3–4h); iteration total ≈16h. Relative sizing is sensible — the drain
(I1-03) as the largest is correct given the sync→async bridging constraint
documented in `audit.py`, and the alignment contract (I1-04) as the smallest is
correct given it is mostly a shared helper + prose. The absolute magnitudes all
sit below the 8/80 floor; see Sizing Assessment — this is the sole verdict cap.

## Ordering

Clean and parallelism-friendly: `M3-I1-01` (schema) first, then
`M3-I1-02`/`M3-I1-03`/`M3-I1-04` fan out in parallel (all depend only on the
schema), then `M3-I1-05` (integrity test) last once bootstrap + drain exist.
No serialization is over-tight; no additional parallelism is being left on the
table.

## Risks

1. **OQ-006 unresolved (same-cluster vs isolated).** M3-I1-02 leans
   same-cluster by construction (reuses the checkpoint OpenSearch client). If
   OQ-006 resolves to *isolated*, I1-02 takes its stated isolated-endpoint
   variant — bounded rework, called out in the issue Notes.
2. **OQ-007 unresolved (`tier_expected` labeling).** The column ships either
   way, but its *semantics* (eval-corpus join vs runtime heuristic) must agree
   with M2's eval before the value is authoritative. Correctly modeled as a
   soft/shared decision.
3. **Drift between the authored `tier_*` schema and what M1/M2 actually emit.**
   Because the columns are authored here but populated later, a definition
   mismatch could surface only when M1/M2 land. The integrity test (I1-05)
   guards types/presence but cannot guard semantic agreement — OQ-007 must.
4. **T6 rename risk is real, not hypothetical.** I verified the sibling
   `dspy-optimized-routing-07-09-2026.md:L253-255` still uses the **hyphen**
   form `malcolm-ai-telemetry-*` in prose. M3-I1-04 (shared writer helper +
   contract) is therefore load-bearing to force the underscore alignment before
   T6 ships. Good that it exists and ships a helper, not just prose.
5. **Async drain correctness.** I1-03 must implement option (b) (graph-end
   batched async drain) correctly given the documented reason the write was
   deferred (`asyncio.run` from inside the LangGraph loop fails). Non-breaking
   is asserted but the event-loop bridging is the trickiest part of the
   iteration.

## Missing Issues

None material. Dashboards / ISM / query-hashing are correctly deferred to
Iteration 2. A docs/README note announcing the new index could be folded into
I1-01 but does not warrant its own issue.

## OQ Bidirectional Linkage Check

- **M3-I1-01 ↔ OQ-007:** issue lists `OQ-007`; OQ-007 `blocks-issues:
  [M2-I1-05, M3-I1-01]` includes `M3-I1-01`. **MATCH.**
- **M3-I1-02 ↔ OQ-006:** issue lists `OQ-006`; OQ-006 `blocks-issues:
  [M3-I1-02, M3-I2-01, M3-I2-02, M3-I2-04]` includes `M3-I1-02`. **MATCH.**
- **Reverse sweep of referenced OQs (in-scope entries only):** OQ-007 →
  `M3-I1-01` reciprocated ✓ (`M2-I1-05` is out of this iteration's scope);
  OQ-006 → `M3-I1-02` reciprocated ✓ (`M3-I2-01/02/04` are Iteration-2 scope).

No mismatches. The Prerequisites "Bidirectional OQ note" reads as a Phase-7
to-do ("OQ-007 must add M3-I1-01…"), but both links are **already present** in
the OQ files (per the milestone-index Phase-4 decision history). Recommend
softening that note to "confirm" rather than "must add", to avoid implying an
open action.

## Label Compliance

All labels resolve against `labels.md`:

- I1-01: `telemetry`, `opensearch`, `configuration` ✓
- I1-02: `telemetry`, `opensearch`, `infrastructure` ✓
- I1-03: `telemetry`, `python`, `integration` ✓
- I1-04: `telemetry`, `integration`, `documentation` ✓
- I1-05: `telemetry`, `testing`, `python` ✓

No unknown labels.

## Issue ID Integrity

`M3-I1-01`..`M3-I1-05` — five IDs, all unique, all conforming to
`M<X>-I<N>-<seq>`. No collisions with Iteration 2 (`M3-I2-01`..`M3-I2-05`,
confirmed by direct read). Pass.

## Sizing Assessment

- **Issue count:** 5 (target 6–10 absent team sizing; warn `<3` or `>10`). 5 is
  just below the 6–10 band but comfortably clear of the `<3` hard signal —
  acceptable for a substrate-reuse iteration; not flagged.
- **Granularity outliers (8/80):** **all five issues** are `< 8h` (S=2–4h,
  M=5–6h). This is a Section-1 hard "merge" signal on every issue.
- **Vertical slicing:** pass. "Telemetry Index and Producer" names an outcome
  (data flows end-to-end AuditEntry → telemetry doc, guarded by a test), not a
  bare architectural layer. The paired index + producer + integrity test make
  the slice shippable.
- **Noun test:** pass. All issue names are outcome/noun-phrased ("…index
  template", "…bootstrap + rollover alias", "Producer drain…", "…alignment
  contract", "…integrity test"); none are verb-imperative non-spikes.
- **`sizing-rationale:` entries present:** one iteration-level frontmatter
  rationale — **plausible**. It correctly invokes the Section-3 escape hatch:
  initiative-wide scale convention shared with the sibling
  `prop-dspy-route-0709` tree and M1/M2 grounding iterations; ~16h total ≈ two
  8/80 work packages; each issue is a distinct independently-reviewable seam
  (schema-contract / bootstrap-rollover / drain / T6-seam / integrity) whose
  merger would blur boundaries; no issue exceeds the ⅓-iteration-capacity cap.
  Per Section 3, a target violation **with** a plausible rationale caps the
  verdict at `pass-with-concerns` (it cannot be a clean `pass`), which is the
  operative reason for this verdict.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** yes — a thorough "Cross-cutting doc
  references (form-at-time-of-reference)" block with 10 anchored references
  covering the proposal, the audit middleware, the bootstrap idiom, both locked
  templates, and the sibling T6 seam. This is exactly the subsystem coverage
  (OpenSearch templates / bootstrap / audit / observability) the SOP wants.
- **Reference inventory:** ~18 total references (10 preamble + ~8 in per-issue
  Notes/Descriptions) — **all anchored**, **0 unanchored**. Every in-repo ref
  uses the `github.inl.gov:SMART/malcolm@89b4dc56:<path>:L<line>` SHA-pinned
  form; no bare `docs/foo.md` paths.
- **Unanchored references requiring revision:** none.
- **High-impact spot-check results (verified at SHA `89b4dc56`):**
  - `bootstrap.py:L117` `_put_traces_template` → PASS (def at L116, ref lands in
    the function; trivially off-by-one, not a failure).
  - `bootstrap.py:L182` prefix env in `main()` → PASS (`AI_TRACES_INDEX_PREFIX`
    line present).
  - `middleware/audit.py:L52-L68` deferred write + option (b) graph-end drain →
    PASS (docstring names option (b) verbatim).
  - `traces_index_template.json:L14` `dynamic:true` → PASS.
  - `index_template.json:L14` `dynamic:strict` → PASS.
  - `middleware/audit.py:L178` `_redact_params` → PASS.
  - `dspy-optimized-routing-07-09-2026.md:L251-262` T6 signal → PASS (and
    surfaced the still-hyphenated `malcolm-ai-telemetry-*` at L253 — see Risk 4).
  - `grounding-…-07-09-2026.md:L378-382` field list → PASS (matches I1-01).
- **Missing standard references:** none.

Documentation discipline is a strength of this iteration.

## Recommendations

1. **(soft) Disambiguate the OQ-003 name collision** in M3-I1-01 and M3-I1-04
   Notes/Descriptions — mark the resolved telemetry-naming reference as "roadmap
   OQ-003" to distinguish it from this tree's open local OQ-003 (Tier-0 grouping).
2. **(soft) Resolve the Blocks/Blocked-by asymmetry** on `M3-I1-01`: either trim
   its Blocks to direct dependents (`M3-I1-02`, `M3-I1-03`, `M3-I1-04`,
   `M3-I2-03`, `M3-I2-04`) or document the "root lists full fan-out" convention
   so the transitive edges to `M3-I1-05`/`M3-I2-01` read intentionally.
3. **(soft) Soften the Prerequisites bidirectional-OQ note** from "must add" to
   "confirm present" — both OQ↔issue links already exist in OQ-006/OQ-007.
4. **(acknowledge) Accept the sub-8h granularity** on the strength of the
   plausible initiative-wide `sizing-rationale:`; no split/merge required. This
   is the standing cap that keeps the verdict at `pass-with-concerns`.
5. **(execution watch, no plan change) Ensure OQ-007 settles before the
   `tier_*` columns become load-bearing**, and treat the async graph-end drain
   (M3-I1-03) as the iteration's highest-risk implementation surface.
