---
title: "Review: Iteration 1 — Corpus-Fitness Eval"
type: note
permalink: prop-grounding-0709/planning/m2-evaluate/review-iteration-1-corpus-fitness-eval
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 1 — Corpus-Fitness Eval

**Milestone:** M2 — evaluate
**Reviewed:** 2026-07-13
**Round:** 2 (re-review after the Phase-7 OQ-resolution revision)
**Verdict:** pass-with-concerns

## Summary

The Phase-7 revision lands cleanly. Both OQs that gated this iteration are resolved
and **correctly baked in**: OQ-004's vendored-corpus decision now sources the gold UUID
set from the vendored `llm-doc` corpus cross-checked against the `config/dashboards/*.yml`
UUID keyspace (M2-I1-01 is no longer OQ-blocked, and cisagov#964 is correctly demoted to
a refresh concern), and OQ-007's eval-corpus join makes `tier_expected` a **labeled corpus
field** the scorer joins on, with M3's runtime telemetry mirroring the identical definition.
Round-1's single blocking-adjacent finding — the 01→04 Blocks/Blocked-by asymmetry — is
**fixed**; the DAG is now symmetric and acyclic. No issue cites a resolved OQ; every
`Open Questions` field reads `none`. The consume-not-fork boundary and the physical
corpus separation both hold. Verdict is capped at `pass-with-concerns` solely by the
carried-forward sub-8h sizing convention (plausible `sizing-rationale:`), plus one new
minor traceability gap: OQ-007's stated impact on **M2-I1-03** was not written into that
issue.

## Goal Coverage

Complete — the six issues still cover the five P3 deliverables under the 100% rule, and
the revision *strengthened* coverage rather than diluting it:

| Iteration-goal element | Issue |
|---|---|
| separate grounding corpus at `tests/eval/corpus_fitness/` + gold UUIDs + `tier_expected` labels | **M2-I1-01** |
| deterministic format-variant renderer + sweep config | **M2-I1-02** |
| judge-free UUID qrels scorer (recall@k / MRR / nDCG + citation exact-match) | **M2-I1-03** |
| N×M sweep on the `prop-dspy-route-0709/P1` runner | **M2-I1-04** |
| per-query tier-attribution into `malcolm_ai_telemetry-*` | **M2-I1-05** |
| "best Tier-1 format per model-class" report feeding A1 | **M2-I1-06** |

The two OQ resolutions added *scope inside existing issues* (a `tier_expected` label column
in 01; a bidirectional UUID reconciliation on the gold set in 01) rather than requiring a
new issue — the right call: neither is an independently-shippable outcome, and the vendoring
mechanism itself correctly lives in M1 as the net-new `M1-I1-07`, not here. Verified: that
issue exists at `M1-ground/iteration-1-grounding-corpus-and-tier0.md` and ships exactly the
bidirectional reconciliation check M2-I1-01 says it reuses. No gaps.

## Issue Quality

Implementation-ready, and materially sharper than round 1 on the two revised issues.

- **M2-I1-01** is now unambiguous about ground truth: *content* from the vendored corpus,
  *UUID keyspace* from `config/dashboards/*.yml`, reconciled bidirectionally so a
  non-resolving gold UUID "fails loudly rather than silently mis-scoring retrieval." That
  is the correct reading of the OQ-004 split-by-concern, and it names the reuse
  (`M1-I1-07`'s reconciliation) instead of re-deriving it.
- **M2-I1-05** is now unambiguous about `tier_expected`: a labeled field in the corpus,
  **joined not inferred**, with `tier_correct` a deterministic comparison — and it states
  the M3 mirror explicitly.
- **Residual imprecision (minor).** Two spots:
  1. **M2-I1-03** says nothing about the tier fields, yet **M2-I1-05** attributes the join
     to "the scorer" — the artifact 03 builds. OQ-007's own *Impact on issues* list names
     **M2-I1-03** as "clarified: `tier_correct` is scored off the joined label." That
     clarification landed in 05 only, so ownership of the `tier_expected`/`tier_correct`
     comparison is now implicit at the 03↔05 seam. See Recommendation 1.
  2. **M2-I1-01**'s Notes still carries the pre-resolution phrase "authoring can proceed
     from the catalog." Under OQ-004 the catalog is the *keyspace*, not the *content* SoT,
     so a gold set authored purely from it would not be the corpus-derived set the
     Description mandates. Harmless in practice (M1 precedes M2, so the vendored snapshot
     will exist), but the sentence is a stale echo. See Recommendation 2.

## Dependency Analysis

**DAG (intra-iteration):** `01 → {02, 03} → 04 → {05, 06}`. Acyclic.

**Blocks / Blocked-by symmetry — verified pairwise, now fully symmetric:**

| Edge | Declared on source `Blocks` | Declared on target `Blocked by` | Symmetric |
|---|---|---|---|
| 01 → 02 | ✓ | ✓ | ✓ |
| 01 → 03 | ✓ | ✓ | ✓ |
| 02 → 04 | ✓ | ✓ | ✓ |
| 03 → 04 | ✓ | ✓ | ✓ |
| 04 → 05 | ✓ | ✓ | ✓ |
| 04 → 06 | ✓ | ✓ | ✓ |

**Round-1 finding cleared:** M2-I1-01's `Blocks` no longer lists the redundant transitive
`M2-I1-04` edge. The two fields now agree on the direct-edge set. No dangling references,
no self-edges, no cycles.

**M1 dependency characterisation — correct.** It is deliberately split by hardness, and
the split is right:

- **Hard (execution):** M2-I1-04 onward needs M1's live `malcolm-ai-grounding` index to
  retrieve against. Stated in Prerequisites *and* in M2-I1-04's Notes.
- **Soft (content):** M2-I1-01 needs M1-I1-07's vendored corpus snapshot + reconciliation
  check. Stated in M2-I1-01's Notes; `Blocked by: none (internal M1 dep is soft — see Notes)`.
- **Cross-proposal:** `prop-dspy-route-0709/P1` (runner) carried in Prerequisites + M2-I1-04
  Notes.

Carrying cross-milestone and cross-proposal edges in prose rather than `Blocked by` (which
holds intra-iteration IDs only) is the established convention across both trees — and M2 is
sequenced after M1 and after the sibling's M1 anyway, so the soft/hard distinction has no
scheduling consequence here.

**M2 → M1 feedback edge (M2-I1-06) is not a cycle.** It is a *design-input* feedback loop
(best-format report seeds A1's Tier-1 corpus-shape decision), not an execution dependency;
the milestone-index dependency table records it inside the `M1 → M2` row's reason. Correctly
represented.

## Effort Assessment

Unchanged and internally consistent: 2×M (4–6h) + 4×S (2–4h) = 18–27h, midpoint ≈22h,
matching the header. The one-third-iteration-capacity cap holds (max issue 6h < 7.3h).

The revision **added scope without re-estimating** — M2-I1-01 now also carries the
`tier_expected` label column and the bidirectional UUID reconciliation, on top of the gold
UUID authoring. It remains **M (4–6h)**. That is defensible: the reconciliation is *reused*
from M1-I1-07 (not built here) and the label is one extra column per record — but 01 is now
the fullest issue in the iteration and sits at the top of the effort band. If it slips, it
slips at the head of the DAG. Flagging as a watch item, not a re-estimate demand.

All six issues are estimated (no INVEST *Estimable* violation). None exceeds 80h.

## Ordering

Optimal as-is: **01** (ground truth) → **02 ∥ 03** (renderer and scorer are independent,
both blocked only by 01) → **04** (sweep integrates both) → **05 ∥ 06** (distinct consumers:
05 feeds A2 telemetry, 06 feeds A1 design). Two parallel pairs; no reordering improves
throughput given the true data dependencies.

The decomposition also front-loads the P1-independent work (01–03), so a slip in the
sibling's M1 or this tree's M1 stalls only 04–06. That property survived the revision.

## Risks

- **Vendored-snapshot staleness (new shape, lower severity).** OQ-004 converted the
  cisagov#964 coupling from a schedule blocker into a refresh concern — correct, and
  correctly reflected. The residual risk migrates: a gold set authored against pin *X*
  silently measures a corpus that has moved to pin *Y*. Mitigated by M1-I1-07's refresh
  procedure + CI reconciliation, which M2-I1-01 explicitly reuses. Acceptable.
- **Gold-set / keyspace drift.** Any gold UUID must resolve on *both* sides. The
  bidirectional check is the whole defence, and it lives in M1 — so an M1-I1-07 that ships
  a one-directional check would silently weaken M2's ground truth. Worth confirming at
  M1-I1-07 execution (its text does say bidirectional).
- **Offline↔runtime definition drift (OQ-007).** Now bounded, not eliminated: the label
  definition is shared by construction, but it lives in *two* files (M2-I1-01's corpus schema
  and M3-I1-01's index mapping). Both currently state "same field semantics, same allowed
  values." Cross-checked M3-I1-01 — it matches, and adds the nullable-for-unlabeled-live-query
  rule. The allowed-value enumeration itself is not yet written down in either place; that is
  the concrete thing that could drift.
- **Curated-subset selection (M2-I1-02).** Unchanged from round 1: "N = curated subset"
  defers the axis-combination choice. Under-curate → the sweep misses the winning format;
  over-curate → cost explodes. Fine for planning; needs an explicit budget at execution.
- **External sequencing.** M2-I1-04 needs both the sibling's P1 runner and M1's index.
  Correctly flagged in two places.

## Missing Issues

None. Coverage of P3 is complete and the OQ resolutions did not open a new deliverable —
the vendoring mechanism they *did* create is correctly homed in M1 (`M1-I1-07`), not
duplicated here. The regression-gate behaviour stays folded into M2-I1-06 as the report's
re-run mode; still the right call (it is a mode, not an artifact).

## OQ Bidirectional Linkage Check

**All 7 initiative OQs are resolved** (`open-questions/index.md`, regenerated 2026-07-13;
Active table is empty). **No issue in this iteration references any OQ** — all six
`Open Questions` fields read `none`. Verified by grep: the only OQ tokens remaining in the
file are prose citations of the *resolutions* (in Prerequisites and in Notes), which is the
intended post-Phase-7 form.

| Issue | `Open Questions` field | Status |
|---|---|---|
| M2-I1-01 | `none` | ✓ (was OQ-004 in round 1) |
| M2-I1-02 | `none` | ✓ |
| M2-I1-03 | `none` | ✓ |
| M2-I1-04 | `none` | ✓ |
| M2-I1-05 | `none` | ✓ (was OQ-007 in round 1) |
| M2-I1-06 | `none` | ✓ |

**Reverse direction — the one thing that could read as a false positive.** The resolved OQ
files retain their `blocks-issues:` frontmatter:

- `resolved/OQ-004-...md` → `blocks-issues: [M1-I1-01, M1-I1-03, M2-I1-01]`
- `resolved/OQ-007-...md` → `blocks-issues: [M2-I1-05, M3-I1-01]`

M2-I1-01 and M2-I1-05 no longer name these OQs. **This is not a linkage failure.** The
SOP's mandatory check is scoped to OQs *referenced by* an issue (i.e. active blocks); on a
`status: resolved` OQ, `blocks-issues` is a historical impact trace — and both files carry
an explicit *Impact on issues* section recording those same issues as **unblocked**. The
sibling `prop-dspy-route-0709` tree uses the identical convention. Additionally,
`M1-ground/iteration-1` and `M3-observe/iteration-1` both independently state "no issue in
this iteration carries an open OQ," so the tree is internally consistent.

**Linkage passes. No mismatches.**

## Label Compliance

All labels used — `eval`, `grounding`, `corpus-contract`, `documentation`, `python`,
`testing`, `telemetry` — are declared in `labels.md` (generic set + initiative-specific
extensions). No unknown labels. `corpus-contract` on M2-I1-01 remains apt post-OQ-004: the
contract is now with an in-tree pinned artifact rather than a cross-fork branch, but it is
still a corpus contract.

## Issue ID Integrity

`M2-I1-01` … `M2-I1-06` — six IDs, unique, contiguous, all conforming to `M<X>-I<N>-<seq>`.
No collisions with the M1/M3 iterations (M1-I1-01…07, M1-I2-*, M2-I2-*, M3-I1-*, M3-I2-*).
No format errors. The revision introduced no new IDs in this iteration (the net-new
`M1-I1-07` belongs to M1).

## Sizing Assessment

- **Issue count:** 6 (target 6–10) — **within range ✓**
- **Granularity outliers:** **all six** below the 8/80 lower bound —
  M2-I1-01 M/4–6h · 02 S/3–4h · 03 M/4–6h · 04 S/3–4h · 05 S/2–4h · 06 S/2–3h. Fires the
  Section-1 hard `< 8h → merge` signal on every issue.
- **Vertical slicing:** **pass** — "Corpus-Fitness Eval" names an outcome (a working
  judge-free eval), not an architectural layer. Note the issues *within* it slice by seam
  (corpus / renderer / scorer / sweep / signal / report), which reads layer-ish in
  isolation but is defensible: the sweep (04) is the integrating vertical, and 01–03 are
  its irreducible inputs.
- **Noun test:** **pass** — all six heads are outcome nouns (gold set, renderer, scorer,
  sweep, signal, report). No verb-named non-spikes.
- **`sizing-rationale:` entries present:** one, in frontmatter — **disposition: plausible
  (carried, unchanged from round 1).** It invokes the Section-3 escape hatch by name,
  matches the documented initiative-wide sub-8h convention (mirrored from sibling
  `prop-dspy-route-0709` M1-I1 and from this tree's own M1-I1), notes the ~22h total is
  roughly one 8/80 work package, argues each issue is an independently-reviewable seam whose
  merger would blur the consume-not-fork boundary, and confirms the one-third-capacity cap.
  Per Section 3 (violation + plausible rationale), verdict is capped at
  **`pass-with-concerns`**, not `needs-revision`.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **yes** — "Cross-cutting doc references
  (form-at-time-of-reference)", 7 entries, all SHA-anchored at `89b4dc56`.
- **Reference inventory:** ~21 total (7 preamble + ~14 in per-issue Notes/Descriptions) —
  **21 anchored, 0 unanchored.** Every reference either carries the full
  `github.inl.gov:SMART/malcolm@89b4dc56:<path>:L..` form or uses the tree-wide `…<file>:L..`
  elision whose SHA-bearing full form appears in the preamble. Two sibling-iteration refs
  carry the SHA without a line range (acceptable — line range is optional). Two inline
  shorthand mentions in Descriptions (`llm/prompts.py:65,69`, `benchmark_models.py:681`) are
  each backed by an anchored form in the same issue's Notes.
- **Unanchored references requiring revision:** **none.**
- **High-impact spot-check results — all verified at `89b4dc56` (commit exists; all six
  cited paths present):**

| Reference | Resolves to | Result |
|---|---|---|
| proposal `:L160-L161` (consume-not-fork) | the P1-harness cross-cutting row — "Consume, never fork; keep corpora separate" | **PASS** |
| proposal `:L288-L290` (physical separation) | "**separate** corpus dir `tests/eval/corpus_fitness/` … distinct from the routing corpus `tests/eval/corpus/*.jsonl`" | **PASS** |
| proposal `:L292-L299` (judge-free metric) | recall@k/MRR/nDCG + UUID-citation exact-match, no LLM-judge in the CI-gated number, Ollama-pinned embeddings | **PASS** |
| proposal `:L301-L308` / `:L151-L154` (tier-attribution, closed loop) | P3.3 "Feed A1 + A2" + the offline-mirror framing | **PASS** |
| proposal `:L380-L382` (schema fields) | `tier_hit`/`tier_expected`/`tier_correct`/`route_confidence` | **PASS** |
| proposal `:L480-L482` (success criterion 2) | judge-free deterministic score per (format × model) | **PASS** |
| `llm/prompts.py:L65-L69` | `build_dashboard_topics_str` / `render_tool_prompt` | **PASS** |
| `config/dashboards/catalog.py:L27` | UUID-keyed `for uuid, entry in data['dashboards'].items()` | **PASS** |
| `config/dashboards/security.yml` | UUID-keyed `dashboards:` map (`95479950-41f2-…: Security Overview`) | **PASS** |
| `benchmark_models.py:L672-L689` | the `run_record` dict incl. additive `"run_index": run_idx` + its "additive (absent in legacy records)" comment | **PASS** |
| sibling `M1-measure/iteration-1-eval-corpus-and-scoring.md` @`89b4dc56` | present; defines `load_corpus()`, the JSONL corpus at `tests/eval/corpus/*.jsonl`, and the shared `param_score` seam | **PASS** |
| sibling proposal `:L79-L91` (P1 harness definition) | the CI-gated eval-harness + param-content-scoring deliverables | **PASS** |

- **Missing standard references:** none. Every subsystem the iteration touches (eval harness,
  deterministic render path, UUID catalog, JSONL record shape, telemetry schema, vendored
  corpus) carries an anchored reference. The two OQ resolutions are cited by ID + date +
  decider in both Prerequisites and the affected issues' Notes.

## Consume-not-fork Boundary (task-critical) — VERIFIED, still holds

The revision did not erode the boundary at any seam. Confirmed against the sibling's actual
M1-I1 at `89b4dc56`:

| Seam | Sibling P1 owns | This iteration does | Verdict |
|---|---|---|---|
| Corpus store / loader | `load_corpus()` + JSONL records under `api/project/ai/tests/eval/corpus/*.jsonl` | M2-I1-01 authors a **second** corpus at `api/project/ai/tests/eval/corpus_fitness/`, reusing the loader **conventions** ("same record/JSONL idiom, different directory") | **consume ✓** |
| Record shape | `run_record` in `benchmark_models.py` | M2-I1-02 adds `format_id` **additively**, explicitly mirroring the `run_index` precedent — no schema break | **consume ✓** |
| Scorer seam | shared `param_score` (routing metric family) | M2-I1-03 exposes a **different metric family** (UUID qrels) through the **same** eval-store/scorer integration point | **consume ✓** |
| Runner | the benchmark loop + model lifecycle + `results.jsonl` append | M2-I1-04 runs the N×M sweep **on** it, "changing none of it" | **consume ✓** |

**Physical corpus separation: verified.** `tests/eval/corpus_fitness/` (this tree) vs
`tests/eval/corpus/*.jsonl` (sibling) — two corpora, one harness, exactly as the proposal
mandates at `:L288-L290`. Neither path exists yet at `89b4dc56` (both are net-new), so there
is no collision risk to inherit — the separation is a design commitment the plan states in
three places (goal, M2-I1-01 description, milestone index).

The cross-proposal dependency remains **one-directional** and is recorded in Prerequisites,
M2-I1-04's Notes, and the milestone-index dependency table ("Sequence M2 after the sibling's
M1 executes"). Nothing in this iteration mutates sibling-owned artifacts.

## Recommendations

1. **(concern — new, from OQ-007's own impact list)** Add the `tier_expected` clarification
   to **M2-I1-03**. OQ-007's *Impact on issues* explicitly names M2-I1-03 as "clarified:
   `tier_correct` is scored off the joined label, keeping the scorer judge-free and
   deterministic" — but only **M2-I1-05** was updated, and 05's text attributes the join to
   "the scorer" (03's artifact). Resolve the 03↔05 ownership seam with one clause: either
   03 surfaces the joined `tier_expected` → `tier_correct` comparison (and 05 emits it), or
   03 stays UUID-qrels-only and 05 owns the join outright. Either is fine; leaving it
   implicit is what to avoid.
2. **(concern — stale echo)** In **M2-I1-01**'s Notes, drop or restate "authoring can proceed
   from the catalog." Post-OQ-004, `config/dashboards/*.yml` is the **UUID keyspace**, not the
   content source-of-truth; the sentence is a survivor of the pre-resolution framing and mildly
   contradicts the Description's "gold UUID set **derives from the vendored `llm-doc` corpus**."
   Suggested restatement: *the gold-set schema and loader can be scaffolded ahead of M1-I1-07;
   the gold content is authored against the vendored corpus once it lands.*
3. **(optional, execution-time)** Write down the **allowed-value enumeration** for
   `tier_expected` (e.g. `1 | 2 | none`) in **M2-I1-01**'s corpus schema, and have **M3-I1-01**'s
   index mapping reference that enumeration rather than restating it. Both files currently
   promise "same allowed values" without either one defining them — the single most likely
   place for the offline↔runtime mirror to drift.
4. **(acknowledge, non-blocking — carried from round 1)** The all-issues-below-8h sizing is
   accepted on the strength of the plausible initiative-wide `sizing-rationale:`. No change
   required; noted so the Phase-6 milestone re-review sees it acknowledged.
5. **(optional, at execution — carried from round 1)** When **M2-I1-02** executes, record the
   concrete curated axis-combination budget (which of the 6 axes, how many cells) so the
   "curated subset" decision is auditable rather than implicit.
6. **(out of scope for this file — for the Phase-6 milestone re-review)** `milestone-index.md`'s
   *Open questions* table still shows pre-resolution **leanings** (e.g. OQ-004 → "in-repo now,
   #964 later", which the resolution superseded with Option D — Vendor). The iteration files are
   correct; the milestone index is stale. Regenerate it alongside the milestone re-reviews.

**Round-1 items now closed:** the 01→04 Blocks/Blocked-by asymmetry (fixed), OQ-004's
keyspace risk (resolved — vendored corpus + bidirectional reconciliation), OQ-007's
shared-definition risk (resolved — eval-corpus label, mirrored by M3-I1-01).

**No blocking changes.** Proceed. Recommendations 1–2 are cheap text fixes worth folding in
before execution; 3 is worth doing at M2-I1-01 execution time.
