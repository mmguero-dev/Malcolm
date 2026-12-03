---
title: "Review: Iteration 3 — Hardening and Telemetry"
type: note
permalink: prop-dspy-route-0709/planning/m1-measure/review-iteration-3-hardening-and-telemetry
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 3 — Hardening and Telemetry

**Milestone:** M1 — measure
**Reviewed:** 2026-07-09
**Round:** 1
**Verdict:** needs-revision
**Superseded by:** review-iteration-3-hardening-and-telemetry.md (round 2, 2026-07-09)

## Summary

This is a well-constructed, tightly-scoped iteration: every issue traces cleanly to a proposal sub-deliverable (P2.1a/b/c, P2.3 schema, P2.3 emission), the OQ-003 bidirectional linkage is intact, IDs and labels are clean, dependencies are correct and acyclic, and the proposal doc anchors are SHA-pinned and verified-resolving. The single blocking finding is mechanical, not substantive: all five issues are estimated **below the 8/80 floor (< 8h)** with **no `sizing-rationale:`** anywhere in the file — a Section 1 hard signal that the SOP's verdict rules make an automatic `needs-revision` in the absence of a rationale. The remedy is a one-line frontmatter addition (documenting the solo+Claude sub-8h calibration), plus a handful of non-blocking clean-ups (unanchored in-code references, an OQ-003-presupposing description, and a Dashboards-visibility scope nuance).

## Goal Coverage

The iteration goal — fix the one open routing defect (`safety_disabled`), land routing telemetry in OpenSearch, and add regression/guard tests for the Patch-15 two-step alignment and the latent async-tool path — is **fully covered** by the five issues:

- **M1-I3-01** → `safety_disabled` fix + regression (the one real defect; proposal success-criterion 5, verified at `@4290f3e9:...:L515`).
- **M1-I3-02** → Patch-15 two-step regression test (coverage-only, correctly demoted by audit F1).
- **M1-I3-03** → async-`StructuredTool` guard test (correctly reframed as latent by audit F3).
- **M1-I3-04 + M1-I3-05** → telemetry schema/index alignment then emission (success-criterion 6, `@4290f3e9:...:L516`).

This maps to the "hardening & telemetry" half of the M1 milestone goal (the eval-harness half is Iterations 1–2), so 100%-rule coverage at the iteration boundary is satisfied *within this iteration's remit*.

Two soft coverage nuances (not gaps that block, but worth resolving):

1. **"visible in OpenSearch/Dashboards" (success-criterion 6).** M1-I3-05 emits documents into the `_bulk` path, which makes them queryable in OpenSearch — but "visible in **Dashboards**" typically also requires an index-pattern (and possibly a saved visualization) object in OpenSearch Dashboards. It is unclear whether creating that object is in-scope for M1-I3-05 or an implicit follow-on. State it explicitly.
2. **Index template / mapping.** M1-I3-04 "defines the schema," but it's ambiguous whether that includes registering an OpenSearch index template/mapping (so `latency`/`confidence` get correct field types) versus only the document shape. Clarify.

## Issue Quality

Descriptions are strong overall — each carries the code location, the legacy reference, the proposal anchor, and (where relevant) the success criterion. A developer with Claude assistance could implement M1-I3-01/02/03/05 with little ambiguity.

One real quality concern:

- **M1-I3-04 presupposes OQ-003's outcome.** The description says the index pattern is fixed "in alignment with roadmap A2's `malcolm-ai-telemetry-*`" — i.e., it assumes **Option A (shared/A2-aligned)** — while OQ-003 is genuinely `open` with three live options (A shared, B isolated `malcolm_ai_routing-*`, C isolated-with-alias). Since M1-I3-04 is `blocked-by: OQ-003`, its description should be **conditional** on the resolution ("align to whichever pattern OQ-003 selects") rather than baking in Option A. As written, the issue quietly pre-decides the very question the OQ exists to answer.

Minor: M1-I3-03 is a bounded spike with a *conditional* fix ("only fix if it reproduces"). That's a clear, sensible framing, but see Effort/Risks — the contingency fix is unbounded within an S estimate.

## Dependency Analysis

Dependencies are **correct and acyclic**:

- M1-I3-01, -02, -03 — independent (no blocks / blocked-by). Correct: the two test-only issues and the defect fix are hermetic (stub the LLM) and share no code path that forces ordering.
- M1-I3-04 — `blocks: M1-I3-05`, `blocked-by: OQ-003`. Correct: schema/index must be fixed before emission.
- M1-I3-05 — `blocked-by: M1-I3-04, OQ-003`. Correct and consistent with OQ-003's `blocks-issues`.

No missing edges of note. One could argue M1-I3-05 (which emits "chosen tool" from every routing path, including the disabled path) has a soft affinity to M1-I3-01, but it is not a hard dependency — telemetry emission is orthogonal to the specific `safety_disabled` fix, so leaving them independent is correct and improves parallelism. The Iteration-1 prerequisite is appropriately marked "recommended, non-hard."

## Effort Assessment

Individual estimates are **reasonable in magnitude** for a solo+Claude team:

| Issue | Est. | Assessment |
|---|---|---|
| M1-I3-01 | M (4–8h) | Reasonable; wiring the disabled-path tool-selection LLM call (per legacy `_acomb_disabled`) + hermetic regression. Could reach the 8h ceiling if the graph plumbing is deeper than the TODO implies. |
| M1-I3-02 | S (2–3h) | Reasonable — pure regression test over already-shipped behavior. |
| M1-I3-03 | S (3–4h) | Reasonable **only if the defect proves absent or a trivial shim suffices**. If it reproduces, an async-all-the-way fix is unbounded and will exceed S (see Risks). |
| M1-I3-04 | S (2–4h) | Reasonable *given OQ-003 resolved*; the work itself is small. |
| M1-I3-05 | M (4–6h) | Reasonable — emission into the existing `_bulk` exporter path. |

**Blocking granularity finding (see Sizing).** Every issue's estimate is below the 8/80 floor: ceilings of 8h, 3h, 4h, 4h, 6h against a rule of 8–80h. Iteration capacity is ≈21h (~2.6× the 8h floor and well under a single 80h issue), so at the issue level the iteration is effectively under-decomposed relative to the SOP's issue-size target. This is an initiative-wide calibration (M1 sums to ~72h across 16 issues, ~4.5h/issue; Iterations 1 and 2 share the pattern), which is *appropriate* for solo+Claude — but the SOP requires that appropriateness to be recorded as a `sizing-rationale:`, and none is present.

## Ordering

The dependency graph implies a clean order with good parallelism already available:

- **Track A (tests, fully parallel, any order):** M1-I3-01, -02, -03 — no cross-dependencies; can all run concurrently.
- **Track B (telemetry, serial, OQ-gated):** resolve/override **OQ-003 first**, then M1-I3-04 → M1-I3-05.

Track A and Track B are independent and can proceed in parallel. The only sequencing constraint that isn't purely mechanical is that **OQ-003 must be decided (or risk-accepted) before Track B starts** — the Prerequisites section handles this correctly ("Resolve or record a risk-acceptance override before those two issues land data"). No ordering changes needed.

## Risks

1. **OQ-003 unresolved → Track B stalls.** If the shared-vs-isolated index decision isn't made (or overridden), M1-I3-04/05 cannot land and the telemetry half of the iteration goal slips. This is the primary schedule risk; mitigated by the documented risk-acceptance override path.
2. **M1-I3-03 fix contingency is unbounded.** If the sync-over-async `StructuredTool` defect **reproduces**, the "async-all-the-way / sync-shim" fix could substantially exceed the S estimate. Consider pre-agreeing a split: keep the guard test as the S deliverable, and spin any confirmed fix into a follow-on issue rather than absorbing unbounded work into M1-I3-03.
3. **Telemetry co-tenancy with existing thread/checkpoint signal.** M1-I3-05 writes into the shared OTel→OpenSearch `_bulk` path; the sibling initiative's `malcolm_ai_threads-*`→`malcolm_ai_checkpoints-*` rename is the cautionary precedent OQ-003 exists to pre-empt. Landing before the index name is settled is the exact hazard.
4. **`confidence` field null until M2 (P3.2).** Correctly documented as non-blocking; the only risk is a mapping surprise if the field type isn't pinned when it first appears — reinforces the index-template clarification under Goal Coverage.
5. **M1-I3-01 scope creep.** Wiring the disabled-path LLM call may touch more of the graph than the in-code TODO scopes ("out of scope for M2-I2-02"), risking the 8h ceiling.

## Missing Issues

No hard-missing issues. Candidate additions (all soft — resolve by either adding scope notes to existing issues or splitting out follow-ons):

- **OpenSearch Dashboards index-pattern / visualization object** so telemetry is "visible in Dashboards" per success-criterion 6 — currently implicit in M1-I3-05.
- **OpenSearch index template / field mapping** registration for the new telemetry index — currently ambiguous whether it's inside M1-I3-04's "schema."
- **Operator-facing note** documenting the new index + schema (the OQ flags "two index patterns for operators to know" under Option B/C). Minor.

## OQ Bidirectional Linkage Check

**PASS — no mismatches.**

| OQ | OQ `blocks-issues` | Issue "Open Questions" field | Bidirectional? |
|---|---|---|---|
| OQ-003 | `[M1-I3-04, M1-I3-05]` | M1-I3-04 lists `OQ-003` ✓ | ✓ matched |
| OQ-003 | `[M1-I3-04, M1-I3-05]` | M1-I3-05 lists `OQ-003` ✓ | ✓ matched |

- M1-I3-01, -02, -03 declare "Open Questions: none" — no linkage required.
- Reverse sweep of the OQ index: OQ-001 (→ M1-I1-*), OQ-002 (→ M3-*), OQ-005 (→ M2-*) list no M1-I3 issue; OQ-004 is deferred. So no OQ points at an iteration-3 issue that fails to reciprocate. Linkage is complete in both directions.

## Label Compliance

**PASS.** All labels used resolve to `labels.md`:

- M1-I3-01: `python`, `routing`, `testing` ✓
- M1-I3-02: `testing`, `routing` ✓
- M1-I3-03: `testing`, `routing`, `python` ✓
- M1-I3-04: `routing`, `infrastructure`, `integration`, `configuration`, `blocked` ✓
- M1-I3-05: `routing`, `infrastructure`, `integration`, `python` ✓

No unknown labels. (`blocked` correctly applied to the one OQ-gated issue that isn't itself blocked by a sibling issue only — M1-I3-04; M1-I3-05 omits `blocked` despite being `blocked-by: OQ-003` too, a minor inconsistency but not a label-set violation.)

## Issue ID Integrity

**PASS.** IDs `M1-I3-01` … `M1-I3-05` all follow `M<X>-I<N>-<seq>`, are unique, and are contiguous. No collisions, no format errors.

## Sizing Assessment

- **Issue count:** 5 (target 6–10 / 1–1.5× team). **Not flagged** — 5 is neither `< 3` nor `> 10`, and sits inside the team's stated ~4–8 issues/iteration band, if slightly below the 6–10 sweet spot.
- **Granularity outliers (8/80): ALL FIVE issues are `< 8h`** — ceilings of 8h (M1-I3-01), 3h (M1-I3-02), 4h (M1-I3-03), 4h (M1-I3-04), 6h (M1-I3-05). Four of the five are unambiguously sub-8h even at their ceilings. This is a **Section 1 hard "merge" signal** per the 8/80 rule (PMBOK). **No `sizing-rationale:` is present** in the frontmatter or under any issue → per sizing-heuristics § 3 ("violation AND no rationale → automatic `needs-revision`") and the reviewer verdict rule, this is the blocking finding.
- **Vertical slicing:** **PASS.** "Hardening and Telemetry" is not an architectural layer; the iteration delivers shippable outcomes (a fixed defect + a telemetry signal). Mild note: "Hardening" is activity-flavored and brushes the Scrum hardening-sprint anti-pattern (§ 5, Scrum.org), but the iteration carries genuine feature value (telemetry), so it is not a pure hardening sprint and does not fail this dimension.
- **Noun test:** **PASS.** All issue names name artifacts/outcomes ("regression test", "guard test", "schema and index alignment", "emission to OpenSearch"), not bare verbs. M1-I3-03 is additionally an explicit bounded spike (verb-naming would be permitted regardless).
- **`sizing-rationale:` entries present:** **none — missing-but-required.** The initiative demonstrably uses this mechanism where intended (see M4's rationale in `milestone-index.md`), so its absence here is an omission, not unfamiliarity. Required to lift the sub-8h granularity signal.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **yes** — "Cross-cutting doc references (form-at-time-of-reference)" lists six anchors. Good practice; the observability/index subsystems it touches are represented (proposal cross-cutting table + roadmap A2 via OQ-003).
- **Reference inventory:** ~14 distinct references — **8 anchored** proposal line-refs (all SHA-pinned `@4290f3e9`, verified-resolving; one, the success-criterion-5 ref, abbreviates the path with `…` and elides the SHA), **4 unanchored** bare in-repo code paths, and **2 commit-only** patch refs (`5aaa360b`, "Patch 16/18") that cite a SHA but no `path:line`.
- **Unanchored references requiring revision (soft-warn):**
  - Preamble + **M1-I3-01**: `api/project/ai/agent/graph.py:186-200` — bare path, no `<host>:<repo>@<sha>:` prefix.
  - Preamble + **M1-I3-02**: `api/project/ai/agent/safety.py:811,949` — bare path.
  - Preamble + **M1-I3-04** + **M1-I3-05**: `api/project/ai/agent/tracing.py` — bare path.
  - **M1-I3-01**: legacy `llm/safety.py` `SafetyGate._acomb_disabled` — bare path, no line.
  - **M1-I3-01**: success-criterion-5 ref `…dspy-optimized-routing-07-09-2026.md:L515` — path/SHA abbreviated to `…`; keep the full `@sha` anchor as used elsewhere.
  The "form-at-time-of-reference" label is a partial acknowledgment, but line numbers (`811`, `949`, `186-200`) will drift, so a SHA anchor is genuinely valuable here — the proposal refs already model this well.
- **High-impact spot-check results (verified against git):**
  - `@4290f3e9:...:L72` (motivating-example dead-TODO row) → **resolves, matches** ✓
  - `@4290f3e9:...:L152` (telemetry-index "align before landing" constraint) → **resolves, matches** ✓
  - `@4290f3e9:...:L227-L231` / `L235-L241` (Patch-15 / async-tool anchors) → **resolve** ✓
  - `@4290f3e9:...:L515` / `L516` (success criteria 5 & 6) → **resolve** ✓
  - `graph.py:186-200` @4290f3e9 → the `stash is None` dead-TODO branch and `tool_name = "unknown"` are present (TODO at L189-192, forced-unknown at L199) ✓ — content correct despite the unanchored citation form.
  - `safety.py:811,949` @4290f3e9 → both lines are Patch-15 markers ✓; `tracing.py` @4290f3e9 → exists, is the OTel→OpenSearch `_bulk` exporter ✓.
- **Missing standard references:** none glaring. The touched subsystem (OpenSearch telemetry indexing / OTel export) is represented via the exporter path, roadmap A2, and OQ-003. If an in-repo OpenSearch index-template/ILM/mapping convention doc exists, M1-I3-04 would benefit from citing it; otherwise not applicable.
- **Verdict impact:** the unanchored in-code refs are a `pass-with-concerns`-class soft-warn on their own; they are subsumed by the sizing `needs-revision` and should be cleaned up in the same revision pass.

## Recommendations

1. **(Blocking) Add a `sizing-rationale:` for the sub-8h issue granularity.** Insert a one-line frontmatter entry in `iteration-3-hardening-and-telemetry.md` — mirroring M4's style in `milestone-index.md` — explaining that the solo-dev+Claude operating model produces sub-8h issues by design and that each issue maps 1:1 to a distinct proposal deliverable (P2.1a/b/c, P2.3 schema, P2.3 emission), so merging to reach the 8/80 floor would reduce clarity without adding value. This is the single change that lifts the blocking § 1 signal. No re-estimation or merge is required — the estimates themselves are appropriate. (Efficiency note: because Iterations 1 and 2 share this pattern and no project-level convention documents it, consider recording the calibration once as an initiative convention in `AGENTS.md`/`tracker-config.md` and referencing it — but the SOP's literal requirement is a per-file rationale, so add the iteration-3 line regardless.)
2. **(M1-I3-04) De-presuppose OQ-003.** Reword the description so the index pattern aligns to *whichever option OQ-003 selects* (A shared / B isolated / C isolated-with-alias), rather than asserting Option A's `malcolm-ai-telemetry-*` up front. As written it pre-decides the open question.
3. **(M1-I3-04 / M1-I3-05) Pin the Dashboards + mapping scope.** Add explicit scope notes: (a) whether creating the OpenSearch Dashboards index-pattern/visualization object is in-scope for M1-I3-05 (needed for success-criterion 6's "Dashboards" wording), and (b) whether M1-I3-04's "schema" includes registering an OpenSearch index template/mapping (field types for `latency`/`confidence`).
4. **(M1-I3-03) Bound the fix contingency.** State that if the async-tool defect reproduces, the confirmed fix spins out to a follow-on issue rather than absorbing unbounded work into the S-sized guard-test issue.
5. **(Docs) Anchor the in-code references.** Add `github.inl.gov:SMART/malcolm@<sha>:` prefixes to `graph.py:186-200`, `safety.py:811,949`, `tracing.py`, and the legacy `llm/safety.py` ref (`@4290f3e9` works — all were verified to resolve there), and expand the `…`-abbreviated success-criterion-5 anchor to its full form.
6. **(Minor) Label consistency.** Consider adding `blocked` to M1-I3-05 (it is `blocked-by: OQ-003` and M1-I3-04), matching M1-I3-04's label set — non-blocking.
