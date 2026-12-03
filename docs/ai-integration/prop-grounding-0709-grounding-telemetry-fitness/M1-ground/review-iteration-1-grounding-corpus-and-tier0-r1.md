**Superseded by:** the current review of the same name (round 2, after the Phase-7 OQ-resolution revision 2026-07-13).

---

---
title: "Review: Iteration 1 — Grounding Corpus and Tier 0"
type: note
permalink: prop-grounding-0709/planning/m1-ground/review-iteration-1-grounding-corpus-and-tier0
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 1 — Grounding Corpus and Tier 0

**Milestone:** M1 — ground
**Reviewed:** 2026-07-10
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

A tight, well-anchored iteration that vertically slices the Tier-0 substrate end-to-end
(corpus contract → entry/override schema → deterministic generator → override merge →
prompt injection + budget → hermetic tests). Documentation anchoring is exemplary
(every reference SHA-pinned to `89b4dc56`; spot-checks resolve exactly). Verdict is
`pass-with-concerns` — not `pass` — for two reasons: (1) all six issues sit below the
PMBOK 8/80 floor, an intentional initiative-wide convention with a plausible
`sizing-rationale:` (§3 → caps at pass-with-concerns); and (2) a minor Blocks/Blocked-by
asymmetry around `M1-I1-06`. Neither is a `needs-revision` trigger; OQ linkage, ID
integrity, labels, scope boundary, and goal coverage all pass cleanly.

## Goal Coverage

The four-part iteration goal maps completely onto the issue set with no gaps:

- (a) documented corpus-ingest contract + #964 drift-reconciliation → **M1-I1-01**
- (b) deterministic `gen_tier0.py` emitting a `# GENERATED — DO NOT EDIT`
  `tier0.index.yml` with the per-entry shape, capability-areas by the existing
  `config/dashboards/*.yml` split → **M1-I1-03** (schema pinned by **M1-I1-02**)
- (c) UUID-keyed `tier0.overrides.yml` deep-merging over the generated index
  (`hint`/`tier` wins; `additions:` block) → **M1-I1-04**
- (d) merged block injected into `render_tool_prompt` on both context and no-context
  paths, UUIDs resolution-only, build-time token-budget assertion → **M1-I1-05**
- plus the P1 deliverable "unit tests: determinism / override precedence / budget" →
  **M1-I1-06**

All four proposal-P1 deliverables (proposal L228-231, verified at SHA) are represented.
The added **M1-I1-02** (schema/override contract, no code) is a sound decomposition
choice: it pins the seam both the generator and the merge consume before either is
built. No goal clause is unaddressed.

## Issue Quality

Descriptions are unusually implementation-ready: each states the artifact, the file
path, the "implements P1.x" tie-back, and anchored code references. A developer with
Claude assistance could execute each without guesswork. Minor quality notes:

- **M1-I1-05** correctly flags the token-budget assertion as **net-new** (no token
  accounting exists today; anchored to `config/models/catalog.py:52` via proposal
  L223-224) but does not name the budget *value* or the tokenizer to count with. Not
  blocking — it is genuinely a design decision for execution — but worth pinning the
  threshold source (model context window? a fixed constant?) before the assertion is
  written, so **M1-I1-06**'s "within budget on the real corpus" test has a concrete
  target.
- **M1-I1-03** determinism ("byte-identical") implicitly requires deciding YAML
  emission determinism (key ordering, float/scalar formatting, anchor suppression).
  The description asserts the outcome; execution should treat stable serialization as
  an explicit sub-task. **M1-I1-06** guards it, so risk is contained.

## Dependency Analysis

Graph (Blocked-by → Blocks):

- **M1-I1-01**: blocked-by none; blocks M1-I1-03
- **M1-I1-02**: blocked-by none; blocks M1-I1-03, M1-I1-04
- **M1-I1-03**: blocked-by M1-I1-01, M1-I1-02, OQ-003, OQ-004; blocks M1-I1-04
- **M1-I1-04**: blocked-by M1-I1-02, M1-I1-03; blocks M1-I1-05
- **M1-I1-05**: blocked-by M1-I1-04; blocks M1-I1-06
- **M1-I1-06**: blocked-by M1-I1-03, M1-I1-04, M1-I1-05; blocks none

**No circular dependencies.** Symmetry is correct on every edge **except** the two
declared on **M1-I1-06**:

- M1-I1-06 lists `Blocked by: M1-I1-03` — but **M1-I1-03's `Blocks:` names only
  M1-I1-04**, not M1-I1-06.
- M1-I1-06 lists `Blocked by: M1-I1-04` — but **M1-I1-04's `Blocks:` names only
  M1-I1-05**, not M1-I1-06.

This is a genuine consistency defect (dimension #3 / the Blocks↔Blocked-by symmetry
check), though a benign one: the test suite genuinely consumes all three artifacts, so
listing them as its blockers is semantically right, and the ordering is unambiguous
regardless (M1-I1-06 runs last). It is *not* a `needs-revision` trigger (not circular;
Blocked-by side complete). Fix by adding `M1-I1-06` to the `Blocks:` lists of M1-I1-03
and M1-I1-04 (preferred, keeps the direct-dependency semantics), or by trimming
M1-I1-06's Blocked-by to the direct predecessor M1-I1-05 and relying on transitivity
(less informative — discouraged).

Secondary, cosmetic: **M1-I1-03** places OQ-003/OQ-004 in *both* `Blocked by` and
`Open Questions`, while **M1-I1-01** places OQ-004 only in `Open Questions` with
`Blocked by: none` (the Prerequisites section still says OQ-004 blocks it). The
canonical OQ linkage is the `Open Questions` field (which is symmetric — see below), so
this is not a linkage failure, but the two issues represent OQ-blocking inconsistently.
Consider aligning them.

## Effort Assessment

Header: `≈24h — 4×S + 2×M`. Per-issue: 01 S(3-4h), 02 S(2-4h), 03 M(4-6h), 04 S(3-4h),
05 M(5-6h), 06 S(2-3h) → 19-27h, consistent with the ≈24h header. Estimates are
reasonable for solo + Claude-assisted execution. The only mild optimism is **M1-I1-05**
(5-6h) which bundles two-path injection *and* a net-new token-budget assertion with no
existing accounting to build on; 6h is defensible but is the likeliest overrun. Every
issue is under the ⅓-iteration warn cap (~8h), so the sizing-rationale's internal claim
holds. See Sizing Assessment for the 8/80-floor treatment.

## Ordering

Clean DAG with one real parallelism opportunity: **M1-I1-01 and M1-I1-02 are both
unblocked and can run concurrently** (contract + schema). The remainder is inherently
sequential — 03 (needs 01+02) → 04 → 05 → 06 — because it is a data-contract →
generator → merge → inject → validate pipeline; that sequentiality is a property of the
slice, not a planning defect. Critical path: 01/02 → 03 → 04 → 05 → 06. OQ-003 and
OQ-004 must resolve (or take a risk-acceptance override) before 03 starts; the strong
leanings keep that low-risk and off the critical-path-blocking list.

## Risks

1. **OQ-004 (cross-fork source-of-truth) and OQ-003 (area-grouping source) unresolved**
   and both block M1-I1-03. The "in-repo now, #964 later" and "reuse the `*.yml` split"
   leanings de-risk execution, but a late flip to #964-as-source would re-open
   M1-I1-01's contract and M1-I1-03's parse target. The drift-reconciliation plan in
   M1-I1-01 is the correct hedge.
2. **Determinism is harder than it reads.** Byte-identical YAML across runs requires
   deterministic dict ordering and scalar formatting; if not handled explicitly the
   M1-I1-06 determinism test will flap. Low severity (test catches it), but budget for
   it inside M1-I1-03.
3. **Token-budget assertion is net-new** — no token accounting exists in the package
   today. Risk of choosing the wrong tokenizer or an arbitrary threshold that later
   proves too tight/loose. Pin the budget source during M1-I1-05.
4. **Always-loaded static block grows with the corpus.** The whole point of the budget
   assertion, but as dashboards/areas are added the block can silently approach the
   cap; M1-I1-06's real-corpus budget check is the guard — ensure it runs in CI, not
   just locally.

## Missing Issues

No critical omission. All four P1 deliverables are covered. Two optional considerations,
neither blocking:

- A **CI freshness check** that the committed `tier0.index.yml` equals a fresh
  regeneration (guards against a hand-edited or stale generated artifact). M1-I1-06's
  determinism assertion covers "regeneration is a no-op," which substantially overlaps
  this; calling it out explicitly in M1-I1-06's scope would close the gap without a new
  issue.
- Naming the **token-budget constant / source** (could live in M1-I1-05) rather than
  leaving it implicit.

## OQ Bidirectional Linkage Check

Issues in this iteration that reference OQs: **M1-I1-01 → OQ-004**;
**M1-I1-03 → OQ-003, OQ-004**. All pairs verified symmetric:

| Issue | Lists OQ | OQ `blocks-issues` | Symmetric? |
|---|---|---|---|
| M1-I1-01 | OQ-004 | `[M1-I1-01, M1-I1-03, M2-I1-01]` | ✓ (M1-I1-01 present) |
| M1-I1-03 | OQ-003 | `[M1-I1-03]` | ✓ |
| M1-I1-03 | OQ-004 | `[M1-I1-01, M1-I1-03, M2-I1-01]` | ✓ (M1-I1-03 present) |

Reverse direction (every issue in a referenced OQ's `blocks-issues` that lives in *this*
iteration lists the OQ): OQ-003 → M1-I1-03 lists OQ-003 ✓. OQ-004 → M1-I1-01 lists
OQ-004 ✓, M1-I1-03 lists OQ-004 ✓. OQ-004's third entry `M2-I1-01` belongs to milestone
M2 (out of this iteration's scope, not verifiable here — flagged for the M2-I1 review,
not a defect here). **No mismatches. Bidirectional linkage PASSES.**

## Label Compliance

All labels used are defined in `labels.md`:

- 01: `corpus-contract`, `documentation`, `integration`, `research` — all present
- 02: `grounding`, `documentation`, `python` — all present
- 03/04/05: `grounding`, `python` — all present
- 06: `grounding`, `testing`, `python` — all present

No unknown labels. PASS.

## Issue ID Integrity

IDs `M1-I1-01` … `M1-I1-06`: all unique, all conform to `M<X>-I<N>-<seq>`
(`M1-I1-0N`). No collisions, no format errors, contiguous sequence. Consistent with the
milestone-index global-uniqueness claim (12 issues across M1's two iterations). PASS.

## Sizing Assessment

- **Issue count:** 6 (target 6–10 absent team sizing). Within range, at the lower edge;
  not a `< 3` or `> 10` signal. PASS.
- **Granularity outliers:** **All six issues are below the 8h 8/80 floor** (S/M,
  ~2–6h) — a systematic Section-1 hard signal. A frontmatter `sizing-rationale:` is
  present and is **plausible**: it declares an intentional, initiative-wide sub-8h
  convention (matching the sibling `prop-dspy-route-0709` M1/M3-I1 trees), argues the
  iteration totals ~24h (≈ one 8/80 work package), that each issue is a distinct
  independently-reviewable seam (contract / schema / generator / merge / injection /
  tests) whose merging would blur seams, and that no issue exceeds the ⅓-iteration cap
  (~8h) — internally verified (largest issue M1-I1-05 ≈ 6h < 8h). Per §3, a Section-1
  violation with a plausible rationale caps the verdict at `pass-with-concerns` (not
  `needs-revision`). Disposition: **plausible → pass-with-concerns**.
- **Vertical slicing:** PASS. The iteration name and goal describe an *outcome* (a
  Tier-0 nav block generated, merged, and injected into the prompt under a budget), not
  an architectural layer. The internally sequential issues collectively deliver one
  shippable vertical slice; the rationale explicitly defends the seam decomposition.
- **Noun test:** PASS. All issue names name artifacts/outcomes (contract, schema,
  generator + index, override merge, prompt-block injection, test suite). No verb-named
  non-spike issues.
- **`sizing-rationale:` entries present:** one (frontmatter, iteration-wide) —
  **plausible**. No per-issue rationale needed beyond it.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** YES — "Cross-cutting doc references
  (form-at-time-of-reference)" lists 6 references, all SHA-anchored.
- **Reference inventory:** ~25 distinct references across the preamble and per-issue
  Notes — **all anchored, 0 unanchored.** Every in-repo reference uses the
  `github.inl.gov:SMART/malcolm@89b4dc56:<path>:<lines>` SHA-pinned form required by the
  SOP permalink table. No bare `docs/foo.md` paths.
- **Unanchored references requiring revision:** none.
- **High-impact spot-check results (all verified at SHA `89b4dc56`):**
  - `config/dashboards/catalog.py:42` `_discover_dashboards` glob-and-merge idiom (the
    "MUST reuse" pattern in 03/04) → **PASS**, `_discover_dashboards` is at line 42.
  - `llm/prompts.py:10/32/39/46` — `_SYSTEM_HEADER` (L10), `{dashboard_topics}` in
    `_SYSTEM_FOOTER` (L32) and `_CONTEXT_FOOTER` (L46), resolution-only "name … NOT a
    UUID" rule (L39) → **PASS**, all resolve.
  - `agent/safety.py:641` `system_text` assembly → **PASS**, `system_text = ...` at 641.
  - Proposal P1 (L191-231), cross-cutting table (L156-165), boundary row (L433
    "Preserve contract; no topology change") → **PASS**, all resolve and confirm scope.
  - `config/dashboards/catalog.py:139-149` profile accessors (M1-I1-02) → PASS (profile
    getter block; the reference is to profile-shaped curation, accurate enough).
- **Missing standard references:** none. The one subsystem with no existing standard
  (token accounting) is explicitly called out as net-new and anchored to the proposal's
  risk/cross-cutting rows — the correct handling, not an omission.

Documentation anchoring is a standout strength of this iteration.

## Scope-Boundary Adherence

PASS. M1 **extends** existing substrate and **owns nothing** from the sibling
proposals. It adds a Tier-0 prompt *block* inside the existing `render_tool_prompt`
contract with no signature change and, per the iteration's own statement and the
verified boundary row (proposal L433), **no node-topology change** — node topology and
the `render_tool_prompt` contract remain owned by `prop-langgraph-0513`. The eval
harness (corpus store / `route_metric` / CI floor) owned by `prop-dspy-route-0709` is
not touched here. The generator reuses the catalog's glob-and-merge idiom rather than
forking it. Clean boundary.

## Recommendations

1. **Fix the Blocks↔Blocked-by asymmetry:** add `M1-I1-06` to the `Blocks:` field of
   both **M1-I1-03** and **M1-I1-04** (M1-I1-06 declares them as blockers but they do
   not reciprocate). Non-blocking but should be corrected for graph consistency.
2. **Align OQ-blocking representation** between **M1-I1-01** (OQ-004 only in
   `Open Questions`, `Blocked by: none`) and **M1-I1-03** (OQs in both fields). Pick one
   convention; the Prerequisites section already treats OQ-004 as blocking M1-I1-01.
3. **Pin the token-budget source/value** in **M1-I1-05** (which tokenizer, what
   threshold) so **M1-I1-06**'s budget assertion has a concrete target; the package has
   no token accounting today.
4. **Make YAML-serialization determinism explicit** in **M1-I1-03** (stable key order /
   scalar formatting) so the byte-identical guarantee is engineered, not incidental.
5. (Optional) Fold an explicit **"committed generated index equals fresh regeneration"
   CI check** into **M1-I1-06**'s scope to guard against a stale/hand-edited
   `tier0.index.yml`.

None of the above blocks execution. Acknowledge the sub-8h sizing convention (rationale
accepted as plausible) and address recommendation #1 when convenient.