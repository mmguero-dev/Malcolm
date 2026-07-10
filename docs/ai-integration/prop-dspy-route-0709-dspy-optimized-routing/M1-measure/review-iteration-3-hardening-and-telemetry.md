---
title: "Review: Iteration 3 — Hardening and Telemetry"
type: note
permalink: prop-dspy-route-0709/planning/m1-measure/review-iteration-3-hardening-and-telemetry
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 3 — Hardening and Telemetry

**Milestone:** M1 — measure
**Reviewed:** 2026-07-09
**Round:** 2
**Verdict:** pass-with-concerns
**Supersedes:** review-iteration-3-hardening-and-telemetry-r1.md (round 1, `needs-revision`)

## Summary

Round 1's single blocking finding — all five issues estimated below the 8/80 floor with **no `sizing-rationale:`** — has been remedied. A frontmatter `sizing-rationale:` is now present, correctly invokes the sizing-heuristics § 3 escape hatch, and is **plausible**: its central claim (an initiative-wide sub-8h scale convention) is corroborated by the M3-I1 iteration file, which carries the same rationale ("intentional and consistent across the initiative … mirrors M1-I1"), and its arithmetic (≈21h total, distinct outcome per issue) checks out. Per § 3, an 8/80 outlier with a plausible rationale caps the verdict at **`pass-with-concerns`**; it lifts the automatic `needs-revision`. The residual concerns are the same non-blocking items flagged in Round 1 (unanchored in-code references, M1-I3-04 pre-deciding OQ-003's outcome, a Dashboards/mapping scope nuance) — none of which was in the revision scope for this round, and none of which blocks.

## Goal Coverage

Unchanged from Round 1 — **fully covered**. The iteration goal (fix the one open `safety_disabled` defect with regression coverage; add regression/guard tests for the Patch-15 two-step alignment and the latent async path; land routing telemetry in OpenSearch) maps 1:1 onto the five issues:

- **M1-I3-01** → `safety_disabled` fix + regression (the one real defect; proposal success-criterion 5, verified resolving at `@4290f3e9:…:L515`).
- **M1-I3-02** → Patch-15 two-step regression test (coverage-only; correctly demoted by audit F1).
- **M1-I3-03** → async-`StructuredTool` guard test (correctly reframed as latent by audit F3).
- **M1-I3-04 + M1-I3-05** → telemetry schema/index alignment then emission (success-criterion 6, `@4290f3e9:…:L516`).

This is the "hardening & telemetry" half of the M1 milestone goal (the eval-harness half is Iterations 1–2), so 100%-rule coverage holds within this iteration's remit. The two soft coverage nuances from Round 1 persist (both non-blocking):

1. **"visible in Dashboards" (SC-6).** M1-I3-05 makes documents queryable in OpenSearch via `_bulk`, but "visible in **Dashboards**" typically also needs an index-pattern (and possibly a saved visualization) object. Whether creating that is in-scope for M1-I3-05 or an implicit follow-on is still unstated.
2. **Index template / mapping.** M1-I3-04 "defines the schema," but whether that includes registering an OpenSearch index template/mapping (correct field types for `latency`/`confidence`) versus only the document shape remains ambiguous.

## Issue Quality

Strong overall — each issue carries its code location, legacy reference, proposal anchor, and (where relevant) the success criterion; M1-I3-01/02/03/05 are implementable with little ambiguity by a solo dev + Claude. One quality concern carries over unchanged:

- **M1-I3-04 presupposes OQ-003's outcome.** The description still fixes the index pattern "in alignment with roadmap A2's `malcolm-ai-telemetry-*`" — i.e., it assumes **Option A (shared/A2-aligned)** — while OQ-003 is genuinely `open` with three live options (A shared, B isolated `malcolm_ai_routing-*`, C isolated-with-alias). Since M1-I3-04 is `blocked-by: OQ-003`, its description should be **conditional** on the resolution rather than baking in Option A. This is a wording nit, not a structural defect; non-blocking.

Minor: M1-I3-03 is a bounded spike with a *conditional* fix ("only fix if it reproduces"); the framing is clear, but the contingency fix is unbounded within an S estimate (see Risks).

## Dependency Analysis

**Correct and acyclic** — no change:

- M1-I3-01, -02, -03 — independent (hermetic tests + one hermetic fix; no shared path forcing order).
- M1-I3-04 — `blocks: M1-I3-05`, `blocked-by: OQ-003` (schema/index before emission — correct).
- M1-I3-05 — `blocked-by: M1-I3-04, OQ-003` (consistent with OQ-003's `blocks-issues`).

No missing edges, no cycles. The soft affinity between M1-I3-05 (which will emit telemetry from every routing path, including the disabled path) and M1-I3-01 is correctly left as a non-dependency to preserve parallelism.

## Effort Assessment

Individual estimates remain reasonable in magnitude for a solo + Claude team (M1-I3-01 M/4–8h; -02 S/2–3h; -03 S/3–4h; -04 S/2–4h; -05 M/4–6h). The Round-1 granularity finding — every issue below the 8/80 floor — is unchanged **as a fact**, but is now covered by a plausible `sizing-rationale:` (see Sizing Assessment), so it is no longer blocking. The only estimate carrying real tail risk is M1-I3-03: if the sync-over-async `StructuredTool` defect reproduces, an async-all-the-way fix is unbounded and would exceed S (Risk 2).

## Ordering

Unchanged — a clean two-track order with parallelism already available:

- **Track A (tests, fully parallel):** M1-I3-01, -02, -03 — no cross-dependencies.
- **Track B (telemetry, serial, OQ-gated):** decide/override **OQ-003 first**, then M1-I3-04 → M1-I3-05.

Tracks A and B are independent and can run concurrently. The Prerequisites section correctly gates Track B on resolving or risk-accepting OQ-003 before data lands. No ordering changes needed.

## Risks

Carried forward from Round 1 (no new risks introduced by the rationale addition):

1. **OQ-003 unresolved → Track B stalls.** Primary schedule risk; mitigated by the documented risk-acceptance override path in Prerequisites.
2. **M1-I3-03 fix contingency is unbounded.** A confirmed async-tool defect could blow the S estimate; pre-agree to spin any confirmed fix into a follow-on rather than absorbing it.
3. **Telemetry co-tenancy / rename hazard.** M1-I3-05 writes into the shared OTel→OpenSearch `_bulk` path; the sibling's `malcolm_ai_threads-*`→`malcolm_ai_checkpoints-*` rename is the precedent OQ-003 exists to pre-empt. Landing before the index name is settled is the exact hazard.
4. **`confidence` null until M2 (P3.2).** Documented non-blocking; only risk is a mapping surprise if the field type isn't pinned when it first appears — reinforces the index-template clarification above.

## Missing Issues

No hard-missing issues. The same soft candidates from Round 1 remain (all resolvable via scope notes rather than new issues): an OpenSearch Dashboards index-pattern/visualization object (SC-6 "Dashboards"); an OpenSearch index template/field mapping registration; and an operator-facing note documenting the new index + schema.

## OQ Bidirectional Linkage Check

**PASS — no mismatches** (mandatory check; re-verified, unchanged since Round 1):

| OQ | OQ `blocks-issues` | Issue "Open Questions" field | Bidirectional? |
|---|---|---|---|
| OQ-003 | `[M1-I3-04, M1-I3-05]` | M1-I3-04 lists `OQ-003` | matched |
| OQ-003 | `[M1-I3-04, M1-I3-05]` | M1-I3-05 lists `OQ-003` | matched |

- M1-I3-01, -02, -03 declare "Open Questions: none" — no linkage required.
- Reverse sweep of the OQ index: OQ-001 (→ M1-I1-*), OQ-002 (→ M3-*), OQ-005 (→ M2-*) point at no M1-I3 issue; OQ-004 is deferred. No OQ points at an iteration-3 issue that fails to reciprocate. Linkage complete in both directions.

## Label Compliance

**PASS.** Every label resolves to `labels.md` (generic set + initiative extensions):

- M1-I3-01: `python`, `routing`, `testing`
- M1-I3-02: `testing`, `routing`
- M1-I3-03: `testing`, `routing`, `python`
- M1-I3-04: `routing`, `infrastructure`, `integration`, `configuration`, `blocked`
- M1-I3-05: `routing`, `infrastructure`, `integration`, `python`

No unknown labels. Minor consistency note (non-blocking, carried from R1): M1-I3-05 is also `blocked-by: OQ-003` yet omits the `blocked` label that M1-I3-04 carries.

## Issue ID Integrity

**PASS.** IDs `M1-I3-01` … `M1-I3-05` follow `M<X>-I<N>-<seq>`, are unique, and contiguous. No collisions, no format errors.

## Sizing Assessment

- **Issue count:** 5 (target 1–1.5× team / 6–10 absent sizing; team here is solo + Claude at ~4–8 issues/iteration). **Not flagged** — 5 is neither `< 3` nor `> 10` and sits inside the stated ~4–8 band, if just below the 6–10 sweet spot.
- **Granularity outliers (8/80):** **ALL FIVE issues `< 8h`** — ceilings of 8h (M1-I3-01), 3h (-02), 4h (-03), 4h (-04), 6h (-05); four are unambiguously sub-8h even at their ceilings. This is a Section 1 hard "merge" signal per the PMBOK 8/80 rule. **Now covered by a `sizing-rationale:`** (disposition below), so it is downgraded from blocking to a `pass-with-concerns` acknowledgment.
- **Vertical slicing:** **PASS.** "Hardening and Telemetry" is an outcome pair (a fixed defect + a telemetry signal), not an architectural layer. Mild note: "Hardening" is activity-flavored and brushes the Scrum hardening-sprint anti-pattern, but the iteration carries genuine feature value (telemetry), so it does not fail this dimension.
- **Noun test:** **PASS.** All issue names name artifacts/outcomes ("regression test", "guard test", "schema and index alignment", "emission to OpenSearch"). M1-I3-03 is additionally an explicit bounded spike (verb-naming would be permitted regardless).
- **`sizing-rationale:` entries present:** **1 — frontmatter, disposition = PLAUSIBLE.** Evaluated per § 3:
  - **Correctly invokes the escape hatch.** It names the exact violation (sub-8h issues), cites "sizing-heuristics section-3," and frames the whole iteration as "about one 8/80 work package" — an honest statement of the under-decomposition trade-off rather than a denial of it.
  - **The convention claim is corroborated, not asserted.** It cites "the M3-I1 iteration and the sibling prop-langgraph-0513 tree." I verified `M3-optimize-ship/iteration-1-miprov2-baseline-optimizer.md` carries a matching rationale ("… below the strict PMBOK 8h floor … this is intentional and consistent across the initiative (mirrors M1-I1) … would lose reviewability if merged"). So the cross-reference resolves and reinforces the plausibility. (I did not exhaustively walk the sibling `prop-langgraph-0513` tree; the in-initiative M3-I1 corroboration is sufficient on its own.)
  - **The numbers check out.** Estimate sum is 15–25h (midpoint ≈20–21h), consistent with the header's "≈21h — 2×M + 3×S," and each of the five issues is a distinct proposal deliverable (P2.1a/b/c, P2.3 schema, P2.3 emission) whose seam merging would blur — the same 1:1 traceability the reviewer independently confirmed under Goal Coverage. This is a genuine INVEST-Independent/clarity argument, not hand-waving.
  - **One minor overstatement (soft note, non-blocking).** The rationale asserts "no issue exceeds the one-third-iteration-capacity cap." ⅓ of ≈21h is ≈7h; M1-I3-01's M *ceiling* (8h) nudges just over that cap, though its midpoint (6h) is under. The claim holds on point estimates and is within estimate noise, so it does not undermine plausibility — but it is not strictly true at the ceiling. Worth a one-word softening ("no issue's point estimate exceeds …") if the file is touched again; not worth a revision round on its own.

**Net:** violation + plausible rationale → the sizing dimension is `pass-with-concerns`, not `needs-revision`. The Round-1 blocking signal is cleared.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **yes** — "Cross-cutting doc references (form-at-time-of-reference)" lists six anchors; the touched subsystems (OpenSearch telemetry indexing / OTel export) are represented via the exporter path, roadmap A2, and OQ-003.
- **Reference inventory:** ~14 distinct references — **8 anchored** proposal line-refs (SHA-pinned `@4290f3e9`), **4 unanchored** bare in-repo code paths, **2 commit-only** patch refs (`5aaa360b`; "Patch 16/18") citing a SHA but no `path:line`. Anchored vs unanchored is unchanged from Round 1 (this round added only the `sizing-rationale:` line, which introduces no new references).
- **Unanchored references requiring revision (soft-warn, carried from R1):**
  - Preamble + **M1-I3-01**: `api/project/ai/agent/graph.py:186-200` — bare path, no `<host>:<repo>@<sha>:` prefix.
  - Preamble + **M1-I3-02**: `api/project/ai/agent/safety.py:811,949` — bare path.
  - Preamble + **M1-I3-04** + **M1-I3-05**: `api/project/ai/agent/tracing.py` — bare path.
  - **M1-I3-01**: legacy `llm/safety.py` `SafetyGate._acomb_disabled` — bare path.
  - **M1-I3-01**: success-criterion-5 ref `…dspy-optimized-routing-07-09-2026.md:L515` — path/SHA abbreviated to `…`.
  These are all work-target locators (the code being modified) rather than "documented pattern / MUST-use" invocations, so they sit at the soft-warn end; but the cited line numbers (`186-200`, `811,949`) will drift, so a SHA anchor is genuinely valuable — the proposal refs already model this correctly.
- **High-impact spot-check results (re-verified against git this round):**
  - `4290f3e9` and `0f50ef8d` both exist; proposal doc is 578 lines, so all cited lines are in range.
  - `@4290f3e9:…:L152` (telemetry-index "align before landing" constraint — drives OQ-003 and M1-I3-04) → **resolves, matches** (the roadmap-A2 `malcolm-ai-telemetry-*` alignment row).
  - `@4290f3e9:…:L515` / `L516` (success criteria 5 & 6) → **resolve, match**.
  - `@4290f3e9:…:L72` (motivating dead-TODO row) → **resolves, matches** (`safety_disabled → tool_selector` always emits `unknown`).
  - `graph.py` `stash is None` dead-TODO branch (forced `tool_name = "unknown"`, TODO citing `llm/safety.py SafetyGate._acomb_disabled`) → **present**; `safety.py:811,949` → both are Patch-15 routing-shortcut-alignment markers; `tracing.py` → exists (OTel→OpenSearch `_bulk` exporter).
- **Minor anchor inconsistency (non-blocking):** the iteration cites the proposal at `@4290f3e9` while OQ-003 cites the same doc at `@0f50ef8d` (HEAD). Both SHAs exist and both resolve at the cited lines (`4290f3e9` is a benchmark-results commit one step back that did not touch the proposal), so neither anchor is broken — but sibling planning files pinning the same doc to different SHAs is worth a note.
- **Missing standard references:** none glaring. If an in-repo OpenSearch index-template/ILM/mapping convention doc exists, M1-I3-04 would benefit from citing it; otherwise not applicable.

## Recommendations

The blocking item from Round 1 is resolved; the following are all **non-blocking** and may be batched into the next time the file is touched (or accepted as-is under `pass-with-concerns`):

1. **(M1-I3-04) De-presuppose OQ-003.** Reword so the index pattern aligns to *whichever option OQ-003 selects* (A shared / B isolated / C isolated-with-alias) rather than asserting Option A's `malcolm-ai-telemetry-*` up front.
2. **(M1-I3-04 / M1-I3-05) Pin Dashboards + mapping scope.** State (a) whether creating the OpenSearch Dashboards index-pattern/visualization object is in-scope for M1-I3-05 (SC-6 "Dashboards"), and (b) whether M1-I3-04's "schema" includes registering an OpenSearch index template/mapping.
3. **(M1-I3-03) Bound the fix contingency.** State that a confirmed async-tool defect spins out to a follow-on issue rather than absorbing unbounded work into the S-sized guard-test issue.
4. **(Docs) Anchor the in-code references.** Add `github.inl.gov:SMART/malcolm@<sha>:` prefixes to `graph.py:186-200`, `safety.py:811,949`, `tracing.py`, and the legacy `llm/safety.py` ref (`@4290f3e9` resolves for all), and expand the `…`-abbreviated SC-5 anchor. Optionally reconcile the `@4290f3e9` vs OQ-003's `@0f50ef8d` proposal pin.
5. **(Sizing, cosmetic) Soften the ⅓-cap claim.** M1-I3-01's 8h ceiling marginally exceeds ⅓ of iteration capacity; "no issue's point estimate exceeds the one-third cap" would be strictly accurate. Optional.
6. **(Minor) Label consistency.** Consider adding `blocked` to M1-I3-05 (also `blocked-by: OQ-003`), matching M1-I3-04.

**Verdict: `pass-with-concerns`.** The Round-1 `needs-revision` was driven solely by the missing `sizing-rationale:`; that rationale is now present, correctly scoped to the § 3 escape hatch, and plausible (corroborated by the M3-I1 iteration convention and internally consistent arithmetic). All mandatory checks (OQ bidirectional linkage, issue-ID integrity, label compliance, dependency acyclicity) pass. The remaining items are soft-warns that do not block execution.
