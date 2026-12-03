---
title: "Review: Iteration 1 — Grounding Corpus and Tier 0"
type: note
permalink: prop-grounding-0709/planning/m1-ground/review-iteration-1-grounding-corpus-and-tier0
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 1 — Grounding Corpus and Tier 0

**Milestone:** M1 — ground
**Reviewed:** 2026-07-14
**Round:** 2 (re-review after the Phase-7 OQ-resolution revision)
**Verdict:** pass-with-concerns

## Summary

The Phase-7 revision is baked in correctly and the iteration is materially stronger than
round 1. OQ-004's **VENDOR** decision is faithfully realized: the net-new `M1-I1-07` ships the
vendored snapshot, the `VENDOR.md` pin, a refresh procedure, and a **bidirectional** UUID
reconciliation; `M1-I1-01` is rescoped from cross-fork *negotiation* to in-tree *contract*;
`M1-I1-03`'s parse target is flipped to the vendored markdown; cisagov#964 is demoted from
schedule blocker to refresh concern in Prerequisites, in `M1-I1-01`, and in the downgraded
risk row. OQ-003 is folded into `M1-I1-03` (grouping from the `config/dashboards/*.yml` file
split). Both round-1 defects are **fixed** (the `M1-I1-06` Blocks/Blocked-by asymmetry; the
inconsistent OQ-blocking representation). The `M1-I1-07` ↔ `M1-I2-03` cross-iteration edge is
**reciprocal and declared on both sides**. OQ linkage, ID integrity, labels, goal coverage and
the scope boundary all pass; the DAG is acyclic and now fully symmetric.

Verdict is capped at `pass-with-concerns`, not `pass`, by four non-blocking items: the carried
sub-8h sizing convention (plausible `sizing-rationale:` → §3 cap); **OQ-003's own stated impact
on `M1-I1-02` (the `area` field's allowed values) was never written into that issue**; the "zero
new taxonomy" grouping has **two real edge cases in the actual file split** that no issue
addresses; and `M1-I1-07` carries an **unstated access prerequisite** (the upstream `llm-doc`
ref must be reachable and pinnable) that now sits on the critical path.

## Goal Coverage

The four-clause goal maps completely onto the seven issues under the 100% rule, and the
revision **expanded** coverage rather than diluting it:

| Iteration-goal clause | Issue(s) |
|---|---|
| (a) vendored-corpus contract — vendor path, `VENDOR.md` provenance pin, refresh procedure, automated UUID reconciliation against `config/dashboards/*.yml` | **M1-I1-01** (contract/shape) + **M1-I1-07** (mechanics: snapshot, refresh script, bidirectional check) |
| (b) `tools/gen_tier0.py` deterministically parses the **vendored markdown**, emits a `# GENERATED — DO NOT EDIT` `tier0.index.yml`, areas from the `config/dashboards/*.yml` split | **M1-I1-03** (schema pinned by **M1-I1-02**) |
| (c) UUID-keyed `tier0.overrides.yml` deep-merges over the generated index (`hint`/`tier` wins; `additions:` block) | **M1-I1-04** |
| (d) merged block injected into `render_tool_prompt` on **both** paths, UUIDs resolution-only, build-time token-budget assertion | **M1-I1-05** |
| P1 deliverable: "unit tests: generator determinism, override-merge precedence, budget assertion" | **M1-I1-06** |

All four proposal-P1 deliverables (verified at `89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L228-L231`)
are represented. **Splitting the corpus work into 01 (contract) + 07 (mechanics) is the right
decomposition:** the contract is a reviewable doc artifact that must precede the pull; the
pull/refresh/reconcile is code plus a large committed snapshot. Merging them would bury a spec
inside a snapshot diff.

The OQ-004 resolution's four named issue impacts (`M1-I1-01` rescoped, `M1-I1-03` parse target,
`M2-I1-01` gold set, `M1-I1-07` created) are **all present** in the tree, and OQ-003's impact on
`M1-I1-03` is present. **OQ-003's impact on `M1-I1-02` is not** — see Issue Quality.

No goal clause is unaddressed.

## Issue Quality

Descriptions remain unusually implementation-ready: artifact, file path, "implements P1.x"
tie-back, and SHA-anchored code references on every issue. The two rewritten issues (01, 03) and
the net-new 07 are the sharpest in the tree.

- **M1-I1-07** is exemplary. It names three concrete deliverables (snapshot / refresh script /
  CI-runnable reconciliation), specifies the check is **bidirectional** ("every UUID in the
  vendored corpus resolves in `config/dashboards/*.yml` and vice-versa"), and specifies
  *informative* failure (orphans on each side + the pin + remediation). M2-I1-01's gold set
  depends on that bidirectionality — it is stated, not assumed.
- **M1-I1-03** now draws the source split unambiguously: *content* from the vendored corpus,
  *taxonomy + UUID keyspace* from `config/dashboards/*.yml`, joined on UUID — exactly the
  OQ-003 × OQ-004 combined reading. It correctly delegates orphan-UUID handling to 07's check
  rather than silently dropping.
- **M1-I1-01** correctly stops negotiating a cross-fork contract and instead specifies the shape
  of an artifact we now own a snapshot of.

Three quality gaps, all non-blocking:

1. **`M1-I1-02` never absorbed OQ-003.** OQ-003's *Impact on issues* says verbatim: "**M1-I1-02**
   (Tier-0 entry schema & override-file contract) — **clarified**: the `area` field's allowed
   values are exactly the `config/dashboards/*.yml` basenames." M1-I1-02's Description still
   enumerates the per-entry shape as `title`, `uuid`, `tier`, `pointer`, `hint`, optional
   `fields_of_interest` — **no `area` field at all** — and its Notes never mention OQ-003. The one
   issue whose job is to *pin the data contract* is the only one that does not know what an area
   is or where its values come from, while its consumer (`M1-I1-03`) does. Same shape as the gap
   flagged in the M2-I1 round-2 review (OQ-007 → M2-I1-03). See Recommendation 1.

2. **The "zero new taxonomy" grouping has unhandled edge cases in the real file split.** OQ-003
   says "the YAML filename *is* the capability-area key". Resolved against the actual directory
   at `89b4dc56` (`git ls-tree` + entry counts):

   | File | Dashboards | Fits as a Tier-0 "capability area"? |
   |---|---|---|
   | `protocols.yml` | **36** | yes — but it is 36 of 61 entries (59%) |
   | `ics.yml` | 9 | yes |
   | `connection_variants.yml` | 8 | **no** — header reads "Connection variant dashboards (geo maps, sub-views) … indexed with lower search priority"; **all 8 carry `low_priority: true`** |
   | `files.yml` | 3 | yes |
   | `security.yml` | 3 | yes |
   | `opensearch.yml` | 2 | **doubtful** — service-named; contents are "Overview"-class dashboards, not a capability |

   Two consequences no issue currently owns: (i) a Tier-0 area literally named
   `connection_variants`, populated entirely with low-priority variant dashboards, gets surfaced
   to the router as a navigation hint — useless as a hint and pure cost against the always-loaded
   token budget; (ii) `protocols` swallows 59% of the corpus, so the area layer alone gives the
   router little discrimination. The catalog already tracks `low_priority_ids`
   (`catalog.py:L33-L34`, `L46`), so the exclusion/fold-in rule is cheap — it just has to be
   *decided and written down*. See Recommendation 2. This does **not** invalidate OQ-003 (Option A
   is still right); it needs one clause of policy.

3. **`M1-I1-05` still does not name the token-budget value or the tokenizer** (carried from round
   1, unaddressed). `M1-I1-06` asserts "within the token budget on the real corpus" — against an
   undefined number. See Recommendation 4.

## Dependency Analysis

**Edge set — 10 intra-iteration + 1 cross-iteration, checked pairwise in both directions:**

| Edge | Source `Blocks:` names target | Target `Blocked by:` names source | Symmetric |
|---|---|---|---|
| 01 → 03 | ✓ | ✓ | ✓ |
| 01 → 07 | ✓ | ✓ | ✓ |
| 02 → 03 | ✓ | ✓ | ✓ |
| 02 → 04 | ✓ | ✓ | ✓ |
| 03 → 04 | ✓ | ✓ | ✓ |
| 03 → 06 | ✓ | ✓ | ✓ **(round-1 defect fixed)** |
| 04 → 05 | ✓ | ✓ | ✓ |
| 04 → 06 | ✓ | ✓ | ✓ **(round-1 defect fixed)** |
| 05 → 06 | ✓ | ✓ | ✓ |
| 07 → 03 | ✓ | ✓ | ✓ |
| **07 → M1-I2-03** (cross-iteration) | ✓ `Blocks: … M1-I2-03 (cross-iteration)` | ✓ `M1-I2-03` declares `Blocked by: M1-I2-01, M1-I2-02, (cross-iteration) M1-I1-07` | ✓ **reciprocal** |

**Symmetry: complete. No dangling IDs, no self-edges, no cycles.** A topological order exists —
`{01, 02} → 07 → 03 → 04 → 05 → 06` — so the graph is acyclic.

The **cross-iteration edge is verified reciprocal in the sibling file, in three places**:
Iteration 2's Prerequisites bullet ("Recorded as `Blocked by: (cross-iteration) M1-I1-07` on
`M1-I2-03`, reciprocal to `M1-I1-07`'s `Blocks: … M1-I2-03`"), `M1-I2-03`'s `Blocked by:` field,
and `M1-I2-03`'s Notes. `M1-I1-07`'s Notes correctly state the edge "does not participate in this
iteration's Blocks/Blocked-by symmetry" — the right convention, and it is honored on both sides
anyway. Nothing to fix.

**Round-1 defects closed:** the `M1-I1-06` asymmetry (03/04 did not reciprocate) is **fixed**; the
OQ-blocking representation inconsistency between 01 and 03 is **moot** (both OQs resolved; every
`Open Questions` field reads `none`).

## Effort Assessment

Header: `≈29h (≈3.5d) — 4×S + 2×M + 1×S–M (7 issues)`. Verified per-issue:

| Issue | Size | Hours |
|---|---|---|
| M1-I1-01 | S | 3–4 |
| M1-I1-02 | S | 2–4 |
| M1-I1-03 | M | 4–6 |
| M1-I1-04 | S | 3–4 |
| M1-I1-05 | M | 5–6 |
| M1-I1-06 | S | 2–3 |
| M1-I1-07 | S–M | 4–6 |
| **Total** | 4×S + 2×M + 1×S–M ✓ | **23–33h (mid ≈28h)** |

Header composition and the ≈29h midpoint both check out. Every issue is estimated (no INVEST
*Estimable* violation); none exceeds 80h; the ⅓-iteration-capacity cap (≈9.7h) holds (max issue
6h). The milestone index's M1 roll-up (~57h "incl. M1-I1-07 vendoring") is consistent with this
iteration's 29h plus Iteration 2's 28h.

Two watch items, neither a re-estimate demand:

- **`M1-I1-07` at S–M (4–6h) is the optimistic one.** It bundles (a) obtaining + committing an
  upstream snapshot, (b) a refresh script, and (c) a bidirectional reconciliation checker with
  informative diff output. (c) alone is real code with a real error-reporting surface. 6h holds
  only if (a) is a clean fetch — see Risk 1.
- **`M1-I1-05` (5–6h)** remains the likeliest overrun: two-path injection plus a net-new token
  accounting facility that does not exist in the package today. Unchanged from round 1.

## Ordering

Critical path: **01 → 07 → 03 → 04 → 05 → 06 = 21–29h** against a 23–33h total. Only **`M1-I1-02`
(2–4h)** is genuinely parallelizable (unblocked; consumed by 03/04).

That is the one structural cost of the revision worth naming: inserting 07 between 01 and 03 made
the iteration **almost entirely serial**. Round 1 had two unblocked roots and a 5-deep chain;
round 2 has effectively one root and a 6-deep chain absorbing ~90% of capacity. Not a planning
defect (the snapshot genuinely must exist before the generator can parse it), but the slack is
gone: any slip in 01 or 07 slips the iteration.

One cheap compression is available at execution: **the corpus *pull* does not actually need the
contract.** `M1-I1-07` is `Blocked by: M1-I1-01` because 01 fixes the vendor path + `VENDOR.md`
shape — but *obtaining and pinning* the upstream snapshot (07's deliverable 1) is independent of
where it eventually lands. Fetching/pinning early, in parallel with 01, de-risks the access
question (Risk 1) before it can hurt. Keep the declared 01→07 edge; this is an execution note, not
a graph change.

## Risks

1. **[NEW — highest] The upstream `llm-doc` ref must be reachable and pinnable, and nothing in the
   iteration says who verifies that.** OQ-004 removed the *schedule* coupling to
   cisagov/Malcolm#964; it did not remove the *access* coupling — it concentrated it into a single
   issue that now sits on the critical path. Concretely: this working clone has exactly one remote
   (`origin`, a local mirror of the SMART fork) and **no `llm-doc` ref present**. Before `M1-I1-07`
   can pin a SHA, someone must be able to fetch cisagov/Malcolm's `llm-doc` PR branch from this
   environment. If that is blocked (network policy, fork isolation), the entire critical path
   stalls at 07 and the "no longer a blocker" property OQ-004 bought is lost. **Mitigation:**
   verify reachability *before* starting M1-I1-01 — a five-minute check that protects 29h of work.
2. **[NEW] A PR-branch SHA is not a stable pin.** #964 is an open PR; PR branches get rebased and
   force-pushed, after which the pinned SHA can become unreachable and the refresh script's
   "diff against the previous pin" breaks. **Mitigation:** have `VENDOR.md` record the upstream SHA
   **and** a content hash of the vendored files, so an upstream rewrite is detected as *changed
   content* rather than a *missing ref*. Cheap; fold into `M1-I1-07`.
3. **[NEW] The always-loaded budget is a function of a taxonomy nobody has curated.** 61 dashboards
   across 6 files, 8 of them `low_priority` variants, 36 of them in one area. Whatever the budget
   turns out to be, the block's *size* is decided by the policy in Issue-Quality #2 — which has not
   been written. `M1-I1-06`'s real-corpus assertion is the guard, but it fails *after* the fact.
   Decide the exclusion/compaction rule in `M1-I1-03`; the proposal already anticipates compaction
   (risk row `…:L473` — "area headers always, per-entry hints on active surface").
4. **Determinism is harder than it reads** (carried, unaddressed). Byte-identical YAML requires
   explicit key ordering, scalar formatting and anchor suppression. `M1-I1-03` asserts the outcome;
   `M1-I1-06` guards it; nobody engineers it. Budget for stable serialization inside 03.
5. **Token-budget assertion is net-new** (carried). No token accounting exists in the package —
   verified at the proposal's cross-cutting prompt-surface row (`…:L165`).
6. **Vendored-snapshot staleness** — the risk OQ-004 deliberately *chose*, and correctly. The
   iteration downgrades the cross-fork risk row to staleness in three places; contained by 07's
   refresh procedure + CI reconciliation. Accepted.

## Missing Issues

**No critical omission.** All four P1 deliverables plus the vendoring mechanism are covered and the
7-issue set is complete against the goal. Three sub-issue-sized gaps, all foldable — none warrants
a new issue:

- **The `area` field / taxonomy policy** (Issue Quality #1 and #2) belongs inside `M1-I1-02`
  (schema) and `M1-I1-03` (grouping rule).
- **CI wiring.** `M1-I1-07` says the reconciliation check is "runnable in CI" and `M1-I1-06` is a
  pytest suite, but no issue *wires* either into the pipeline. With an existing pytest CI that is a
  line of config, not an issue — but say so, so "runnable in CI" does not quietly become "runnable
  locally".
- **A "committed index equals fresh regeneration" freshness check** (carried from round 1).
  Substantially covered by `M1-I1-06`'s determinism assertion; naming it in 06's scope closes the
  gap without a new issue.

## OQ Bidirectional Linkage Check

**All 7 initiative OQs are resolved** (`open-questions/index.md`, regenerated 2026-07-13; the Active
table is empty). **No issue in this iteration references an OQ** — all seven `Open Questions:`
fields read `none`. The only OQ tokens left in the file are prose citations of the *resolutions*
(Prerequisites + per-issue Notes), which is the intended post-Phase-7 form.

| Issue | `Open Questions` field | Status |
|---|---|---|
| M1-I1-01 | `none` | ✓ (was OQ-004 in round 1) |
| M1-I1-02 | `none` | ✓ |
| M1-I1-03 | `none` | ✓ (was OQ-003 + OQ-004 in round 1) |
| M1-I1-04 | `none` | ✓ |
| M1-I1-05 | `none` | ✓ |
| M1-I1-06 | `none` | ✓ |
| M1-I1-07 | `none` | ✓ (net-new; *created by* OQ-004, not blocked by it) |

**Reverse direction — the potential false positive, examined and dismissed.** The resolved OQ files
retain their `blocks-issues:` frontmatter:

- `resolved/OQ-003-tier0-area-grouping-source.md` → `blocks-issues: [M1-I1-03]`
- `resolved/OQ-004-corpus-source-of-truth-and-uuid-drift.md` → `blocks-issues: [M1-I1-01, M1-I1-03, M2-I1-01]`

`M1-I1-01` and `M1-I1-03` no longer name these OQs. **This is not a linkage failure.** The SOP's
mandatory check is scoped to OQs *referenced by* an issue (i.e. live blocks); on a
`status: resolved` OQ, `blocks-issues` is a historical impact trace — and both files carry an
explicit *Impact on issues* section recording exactly those issues as **unblocked**. Both files are
`status: resolved`, `resolved-date: 2026-07-13`, `resolution-decided-by: rcooley`,
`superseded-by: null`. The same convention is used by the sibling `prop-dspy-route-0709` tree and
was accepted in the M2-I1 round-2 review. Note also that OQ-004's `blocks-issues` does **not** list
`M1-I1-07` — correct, since 07 was *created by* the resolution rather than blocked by the question.

**Linkage PASSES. No mismatches.**

## Label Compliance

All labels used are declared in `labels.md` (generic set + initiative-specific extensions):

| Issue | Labels | Result |
|---|---|---|
| M1-I1-01 | `corpus-contract`, `documentation`, `integration`, `research` | ✓ all declared |
| M1-I1-02 | `grounding`, `documentation`, `python` | ✓ |
| M1-I1-03 | `grounding`, `python` | ✓ |
| M1-I1-04 | `grounding`, `python` | ✓ |
| M1-I1-05 | `grounding`, `python` | ✓ |
| M1-I1-06 | `grounding`, `testing`, `python` | ✓ |
| M1-I1-07 | `corpus-contract`, `integration`, `python`, `testing` | ✓ all declared |

No unknown labels. **PASS.** One doc-hygiene nit (not a compliance failure): `labels.md` still
defines `corpus-contract` as "**Cross-fork** `llm-doc` / cisagov#964 ingest contract". Post-OQ-004
the contract is with an in-tree pinned artifact and the cross-fork tie is a refresh concern — the
label is still apt on 01/07, but its *definition text* is a pre-resolution survivor.

## Issue ID Integrity

`M1-I1-01` … `M1-I1-07` — **seven IDs, unique, contiguous, all conforming to `M<X>-I<N>-<seq>`.** No
collisions with the tree's other five iterations (`M1-I2-01…06`, `M2-I1-01…06`, `M2-I2-*`,
`M3-I1-*`, `M3-I2-*`). The net-new `M1-I1-07` **extends the sequence contiguously with no
renumbering of 01–06** — the right call: it preserves every ID referenced from the OQ files, the
milestone index and the sibling iteration. The milestone index's global count was correctly updated
to **34 issues** to absorb it. **PASS.**

(Observation, out of scope: `agent/tools.py:L637-L639` at `89b4dc56` carries a code comment
referencing "**M2-I1-06**'s tests" — an ID from the *sibling* `prop-langgraph-0513` tree that
collides namespace-wise with this tree's own `M2-I1-06`. Issue IDs are only unique *within* an
initiative. Harmless; noted so nobody chases it during execution.)

## Sizing Assessment

- **Issue count:** **7** (target 6–10 absent team sizing) — **within range ✓**. Not a `<3` or `>10`
  signal; the revision moved it 6 → 7, further into the band.
- **Granularity outliers:** **all seven** below the 8/80 lower bound — 01 S/3–4h · 02 S/2–4h ·
  03 M/4–6h · 04 S/3–4h · 05 M/5–6h · 06 S/2–3h · 07 S–M/4–6h. Fires the §1 hard `< 8h → merge`
  signal on every issue. None exceeds 80h.
- **Vertical slicing:** **PASS.** "Grounding Corpus and Tier 0" names an *outcome* (a Tier-0 nav
  block vendored-from → generated → merged → injected under a budget), not an architectural layer.
  The issues within it slice by *seam*, which reads layer-ish in isolation, but the injection (05)
  is the integrating vertical and 01–04/07 are its irreducible inputs — the same pattern accepted
  in the M2-I1 round-2 review.
- **Noun test:** **PASS.** All seven heads name artifacts/outcomes — contract, schema, generator +
  index, override merge, prompt-block injection, test suite, corpus vendoring + reconciliation. No
  verb-named non-spikes.
- **`sizing-rationale:` entries present:** one, in frontmatter — **disposition: plausible.** It
  invokes the §3 escape hatch by name ("Justified exception to the section-1 8h floor per
  sizing-heuristics section-3"), matches the documented initiative-wide sub-8h convention (mirrored
  from sibling `prop-dspy-route-0709` M1/M3-I1 and from this tree's other five iterations), argues
  the ~29h total is about one 8/80 work package, names each of the seven seams and why merging
  would blur them ("merging would … couple the corpus-vendoring mechanics to the prompt-budget
  wiring"), and asserts the ⅓-capacity cap — **verified internally: max issue 6h < 9.7h**. It was
  also **correctly re-run for round 2** (six → seven issues; ~24h → ~29h; the seventh seam named and
  attributed to OQ-004), which is exactly the §3 discipline of refreshing the rationale when the
  plan changes.

Per §3, a §1 violation **with** a plausible rationale caps the verdict at **`pass-with-concerns`** —
not `needs-revision`. **Disposition: plausible → pass-with-concerns.**

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **YES** — "Cross-cutting doc references
  (form-at-time-of-reference)", 6 entries, all SHA-anchored at `89b4dc56`.
- **Reference inventory:** **~30 total** (6 preamble + ~24 in per-issue Notes/Descriptions) —
  **30 anchored, 0 unanchored.** Every in-repo reference uses the SOP's
  `github.inl.gov:SMART/malcolm@89b4dc56:<path>:L..` form, or the tree-wide `…:L..` elision whose
  SHA-bearing full form appears earlier in the same issue's Notes or in the preamble. Inline
  shorthand in Descriptions (`llm/prompts.py:L39`, `agent/safety.py:641`, `config/dashboards/*.yml`)
  is backed by an anchored form in the same issue's Notes. `cisagov/Malcolm#964` is an
  issue-tracker ID, not a doc reference — and the *content* pin it stands for is precisely what
  `M1-I1-07`'s `VENDOR.md` SHA exists to anchor.
- **Unanchored references requiring revision:** **none.**
- **High-impact spot-check results — resolved at `89b4dc56` with `git show`, line numbers checked
  against what is claimed:**

| Reference | What actually resolves there | Result |
|---|---|---|
| proposal `:L191-L231` (P1, whole) | `## prop-grounding-0709/P1: Grounding corpus & Tier 0 nav index` at L191 through the deliverables list ending L231 | **PASS** |
| proposal `:L204-L214` (P1.2 — binding on 02/03/04) | P1.2 §; "capability-areas grouped by **reusing the existing `config/dashboards/*.yml` file split** (protocols/ics/security/files/…) — zero new taxonomy" (L207-208); glob-and-merge idiom + `catalog.py:42` (L211-213); per-entry shape `title`/`uuid`/`tier`/`pointer`/one-line `hint`/optional `fields_of_interest` (L213-214); `additions:` block (L209-210) | **PASS** — and confirms OQ-003 Option A was already the proposal's own text, so the resolution ratifies rather than changes it |
| proposal `:L217-L224` (P1.3 — binding on 05) | inject between `_SYSTEM_HEADER` (`prompts.py:10`) and the tool list, replacing `{dashboard_topics}` (`prompts.py:32,46,65`), assembled at `safety.py:641`, **plus the no-context generic path (`prompts.py:141-145`)**, UUIDs resolution-only (`prompts.py:39`), build-time token-budget assertion ("no token accounting today") | **PASS** — every sub-claim in M1-I1-05 traces to this block |
| proposal `:L228-L231` (deliverables — the 100%-rule target) | the four checkboxes: corpus-ingest contract + drift plan / `gen_tier0.py` + index + overrides / Tier-0 wired into `render_tool_prompt` with a size assertion / unit tests (determinism, override precedence, budget) | **PASS** |
| proposal `:L156-L165` (cross-cutting table) | L162 = UUID-keyed dashboard-catalog row; **L163** = the `llm-doc` corpus-contract row (cited by 01 and 07); **L165** = the prompt-surface row incl. "add a build-time token-budget assertion (no token accounting exists today)" | **PASS** — all three cited rows land where claimed |
| proposal `:L433` (boundary) | `Routing substrate / prompt surface \| prop-grounding-0709/P1 (Tier-0 block, retrieval tools) \| prop-langgraph-0513 (…) \| **Preserve contract; no topology change**` | **PASS** |
| proposal `:L468` / `:L473` (risk rows) | L468 = the `llm-doc` #964 anchors/UUIDs-drift row (the one the iteration downgrades to staleness); L473 = the Tier-0 always-loaded-block token-budget row, incl. the "compaction (area headers always, per-entry hints on active surface)" mitigation | **PASS** |
| `config/dashboards/catalog.py:L21-L49` (the "reuse this" idiom — binding on 03/04) | `_load_dashboard_file` at **L21**; UUID-keyed load loop `for uuid, entry in data['dashboards'].items()` at **L27-L37**; `low_priority` capture at **L33-L34**; `_discover_dashboards` at **L42**; `sorted(glob.glob(os.path.join(directory, '*.yml')))` at **L47** | **PASS** — every anchor exact |
| `llm/prompts.py:L10 / L32 / L39 / L46 / L69 / L145` (binding on 05) | `_SYSTEM_HEADER` = **L10**; `{dashboard_topics}` in `_SYSTEM_FOOTER` = **L32**; "For topic, use a dashboard name … NOT a UUID" = **L39**; `{dashboard_topics}` in `_CONTEXT_FOOTER` = **L46**; `def render_tool_prompt(...)` = **L69**; `_SYSTEM_FOOTER.format(dashboard_topics=topics)` = **L145** | **PASS** — and the **two-path claim is real**: the ui_context branch returns at L135 after `_CONTEXT_FOOTER.format(…)` (L133), the generic branch returns at L147 after `_SYSTEM_FOOTER.format(…)` (L145). M1-I1-05's insistence on patching *both* is load-bearing and correct |
| `agent/safety.py:L641` | `system_text = _render_safety_system_prompt(state)` | **PASS** |
| `agent/tools.py:L637-L640` (the `== 16` invariant — cited by M1-I2-05, **not** by this iteration) | `#: Canonical set of the 16 direct-HTTP tool names … ``len(_DIRECT_TOOL_NAMES) == 16``` | **PASS** — see Scope-Boundary below |
| `config/dashboards/catalog.py:L139-L149` (cited by M1-I1-02) | `get_profile` / `get_field_hints` / `get_primary_fields` — the profile-accessor block. **The file is 148 lines**, so the cited range overruns EOF by one line | **PASS (cosmetic)** — content is as claimed; trim to `L139-L148` |

- **Missing standard references:** none. Every subsystem the iteration touches (dashboard catalog,
  prompt surface, safety assembly, corpus contract, vendored snapshot) carries an anchored
  reference. The one subsystem with **no** existing standard — token accounting — is explicitly
  called out as net-new and anchored to the proposal's cross-cutting and risk rows, which is the
  correct handling rather than an omission. Both OQ resolutions are cited by ID + date + decider in
  Prerequisites *and* in every affected issue's Notes.

Documentation anchoring remains this iteration's standout strength and survived the revision intact
— the three new/rewritten issues (01, 03, 07) are anchored to the same standard as the originals.

## Scope-Boundary Adherence

**PASS — verified against code at `89b4dc56`, including the `_DIRECT_TOOL_NAMES` trap specifically.**

- **The `len(_DIRECT_TOOL_NAMES) == 16` invariant is confirmed in place** at
  `api/project/ai/agent/tools.py:L637-L640`, and **this iteration does not touch it.** No M1-I1
  issue adds, registers, or enumerates a tool: `M1-I1-05` injects a *prompt block* into
  `render_tool_prompt`, whose tool list is rendered from the `surface_tools`/`all_tools` arguments
  passed in — it never reads `_DIRECT_TOOLS`. The bump to 18 is correctly and exclusively owned by
  **`M1-I2-05`**, which states it explicitly ("the module hardcodes 16; adding two makes 18 — the
  `len(_DIRECT_TOOL_NAMES) == 16` assertion and its test must move to 18"). **No silent dependency.
  Clean.**
- **No `render_tool_prompt` signature change** — 05 says so, and the injection sits inside the
  existing body between `_SYSTEM_HEADER` and the tool list.
- **No node-topology change** — asserted by the iteration and confirmed by the boundary row at
  proposal `:L433`; topology stays owned by `prop-langgraph-0513`.
- **Nothing owned by `prop-dspy-route-0709` is touched** (no corpus store, no `route_metric`, no CI
  floor) — that coupling begins at M2.
- **The generator reuses the catalog's glob-and-merge idiom** rather than forking it (03/04), and
  `M1-I1-07`'s vendored corpus lands in a new subtree (`api/project/ai/config/grounding/corpus/`)
  that collides with nothing at `89b4dc56` — `api/project/ai/tools/` does not exist yet either, so
  both the corpus path and the generator path are net-new, as intended.

## Recommendations

1. **(concern — from OQ-003's own impact list) Write the `area` field into `M1-I1-02`.** OQ-003's
   *Impact on issues* explicitly names M1-I1-02 as "clarified: the `area` field's allowed values are
   exactly the `config/dashboards/*.yml` basenames" — but only `M1-I1-03` was updated. Add `area` to
   M1-I1-02's per-entry shape with its allowed-value rule, and cite OQ-003 in its Notes. Without it,
   the *schema* issue does not define the field the *generator* issue must populate. One clause; the
   cheapest fix in the tree.
2. **(concern — new, concrete) Decide the area-taxonomy edge cases in `M1-I1-03`.** "Zero new
   taxonomy" resolves cleanly for `protocols`/`ics`/`security`/`files`, but the split also contains
   `connection_variants.yml` (8 dashboards, **all `low_priority: true`**, explicitly "geo maps,
   sub-views") and `opensearch.yml` (2 service-named "Overview"-class dashboards). State the rule —
   e.g. *exclude `low_priority` entries from Tier-0 (the catalog already tracks `low_priority_ids` at
   `catalog.py:L33-L34`), and fold `opensearch.yml` into a generic/overview area*. Also note
   `protocols` holds 36 of 61 dashboards (59%), so the area layer alone gives the router little
   discrimination; the proposal's compaction mitigation (`…:L473`) is the lever.
3. **(concern — new, execution-gating) Add an upstream-reachability check to Prerequisites and run it
   first.** `M1-I1-07` assumes cisagov/Malcolm's `llm-doc` branch (#964) can be fetched and pinned
   from this environment. This clone has only `origin` (a local mirror of the SMART fork) and no
   `llm-doc` ref. If that fetch is not possible, the *entire* critical path (01 → 07 → 03 → 04 → 05 →
   06) stalls — OQ-004 removed the schedule coupling but concentrated the *access* coupling into one
   now-critical issue. Relatedly, have `VENDOR.md` record a **content hash** alongside the upstream
   SHA, since an open PR branch can be force-pushed and render the pinned SHA unreachable.
4. **(carried from round 1, still open) Pin the token-budget source/value in `M1-I1-05`** — which
   tokenizer, what threshold, derived from what (model context window? fixed constant?). The package
   has no token accounting (verified at proposal `…:L165`), and `M1-I1-06` asserts "within budget on
   the real corpus" against a number nobody has named.
5. **(carried from round 1, still open) Make YAML-serialization determinism explicit in `M1-I1-03`**
   (stable key order, scalar formatting, anchor suppression) so the byte-identical guarantee is
   engineered rather than incidental — otherwise `M1-I1-06`'s determinism test will flap.
6. **(optional) Say "in CI" out loud in `M1-I1-06` and `M1-I1-07`.** 07 says the reconciliation is
   "runnable in CI" and 06 is a pytest suite; neither names the wiring. Both guards are worthless if
   they only ever run locally. Also fold the explicit "committed `tier0.index.yml` equals a fresh
   regeneration" freshness check into 06's scope (carried from round 1).
7. **(cosmetic) Trim `M1-I1-02`'s `catalog.py:L139-L149` to `:L139-L148`** — the file is 148 lines;
   the cited range overruns EOF by one. Content is otherwise exactly as claimed.
8. **(cosmetic, `labels.md`) Refresh the `corpus-contract` definition** — it still reads "Cross-fork
   `llm-doc` / cisagov#964 ingest contract"; post-OQ-004 it is a *vendored, in-tree, pinned* corpus
   contract with a refresh procedure. The label remains correctly applied; only its definition text
   is a pre-resolution survivor.

**Round-1 items closed:**

- ✅ **Blocks↔Blocked-by asymmetry on `M1-I1-06`** (03 and 04 did not reciprocate) — **fixed**; full
  pairwise symmetry verified above.
- ✅ **Inconsistent OQ-blocking representation between 01 and 03** — **moot/fixed**; both OQs
  resolved, every `Open Questions` field reads `none`.
- ✅ **OQ-003 / OQ-004 unresolved and blocking `M1-I1-03`** (round-1 Risk 1) — **resolved
  2026-07-13**; the "late flip to #964-as-source" scenario round 1 feared can no longer happen,
  because the corpus is in-tree at a pin.
- ⚠️ **Token-budget source unnamed** (round-1 Rec 3) — **still open** → Rec 4 here.
- ⚠️ **YAML determinism not engineered** (round-1 Rec 4) — **still open** → Rec 5 here.
- ⚠️ **Freshness check not explicit in `M1-I1-06`** (round-1 Rec 5) — **still open** → Rec 6 here.

**No blocking changes. Proceed.** Recommendations 1–3 are the ones worth folding in *before*
execution: 1 and 2 are one-clause text fixes that keep an ambiguity out of the generated artifact,
and 3 is a five-minute check that protects the whole critical path.
