---
title: "Review: Iteration 2 — Acceptance and Docs"
type: note
permalink: prop-langgraph-0513/planning/m3-cutover-and-acceptance/review-iteration-2-acceptance-and-docs
tags: [planning-review, iteration-review, milestone-3]
---

# Review: Iteration 2 — Acceptance and Docs

**Milestone:** M3 — cutover-and-acceptance
**Iteration:** 2 — acceptance-and-docs
**Review round:** R1
**Reviewer:** iteration-reviewer (Claude Opus 4.7)
**Reviewed:** 2026-06-10
**Verdict:** **pass-with-concerns**

---

## Summary

A well-constructed final iteration. Eight issues with consistent structure,
proposal-anchored descriptions, a substantive documentation-references
preamble, and a tight dependency fan-in (seven contributors block the single
acceptance-gate issue M3-I2-08). The sizing-rationale is plausible and
covers both the S-floor outliers and the split decisions. The novel
"contingent OQ" pattern for OQ-R2 is appropriate for a P7-data-driven
trigger; the iteration's framing is consistent with the index.

Concerns are minor and non-blocking: one upstream-doc line-anchor framing
inaccuracy (Patch 2 / L296 — landmark exists but the section header in the
iteration differs from the file), one ambiguity in M3-I2-01 about whether
the benchmark calls `compile_graph()` directly or routes through Flask, and
a couple of structural risks worth flagging for execution-time attention
(M3-I2-07 single-commit landing across 7 files + a directory deletion is
the most ambitious change in this iteration; M3-I2-05 process-restart test
is novel territory).

The verdict is **pass-with-concerns** rather than `pass` because the
concerns below merit a quick acknowledgment from the next-stage executor,
not because anything is wrong enough to block iteration close.

---

## Dimension-by-Dimension Assessment

### 1. Goal Coverage

Every clause of the iteration goal maps cleanly to an issue:

| Goal clause | Issue |
|---|---|
| 14-query benchmark — primary ≥ baseline | M3-I2-01 |
| 14-query benchmark — Haiku ≥ 95% floor | M3-I2-02 |
| E2E workflow test file | M3-I2-03 |
| HITL resume test file | M3-I2-04 |
| Checkpoint resume test file | M3-I2-05 |
| Integration skip-decorator | M3-I2-06 |
| 14 supersession patches applied + SOP delete | M3-I2-07 |
| AI_BRANCH_OVERVIEW.md + ADR-007 finalize | M3-I2-08 |

100% rule (PMBOK) satisfied — no gaps, no overlaps. M3-I2-08 is the
explicit acceptance gate per the iteration text and matches proposal
success criterion #8.

### 2. Issue Quality

Issues are implementable by a developer + Claude without ambiguity in all
but one place:

- **M3-I2-01 ambiguity:** "The benchmark drives the graph via
  `compile_graph()` (post M3-I1-01 wiring) so routing-accuracy measurement
  reflects the real production code path, not a mocked path" — but the
  Blocked-by line says "the benchmark may call into the route or it may
  call `compile_graph()` directly; confirm at issue start". This is
  acceptable as a planning-time decision deferral (the M2 precedent for
  "decide at issue start" is established), but flag the trade-off: routing
  through `/ask` exercises the full caller surface; calling `compile_graph()`
  directly isolates the benchmark from caller-surface noise. The right
  choice is the latter (benchmark should measure routing accuracy of the
  graph, not the HTTP envelope) but the issue text leaves room either way.
  **Recommendation:** when this issue starts, lock the decision in writing
  before measurement (per the proposal's "same query set" binding).

- All other issues carry concrete acceptance criteria, fixture-reuse
  pointers (M3-I2-03 → M2-I2-08; M3-I2-04 → M2-I2-03/07; M3-I2-05 → M1-I2-03),
  and explicit decision-marker comments ("Decided-during-planning
  (Notes-level, NOT an OQ)") that distinguish locked-in calls from runtime
  open questions.

- M3-I2-08's "Post-implementation realities" section enumeration is
  unusually thorough (9 deviations listed) — this is the right framing
  given that ADR-007 finalization is the milestone acceptance gate.

### 3. Dependency Accuracy

No circular dependencies. The DAG shape is:

```
M3-I2-01 ──┐
M3-I2-02 ──┤
M3-I2-03 ──┤
M3-I2-04 ──┤──> M3-I2-08
M3-I2-05 ──┤
M3-I2-06 ──┤  (parallel; not on path)
M3-I2-07 ──┘
```

M3-I2-06 is the only fully-parallel issue (no Blocks, no Blocked-by within
this iteration). M3-I2-02 correctly depends on M3-I2-01 (benchmark-harness
migration is done once, in -01). All M3-I1 cross-iteration references
(M3-I1-01, M3-I1-02, M3-I1-03, M3-I1-06) exist in `iteration-1-caller-migration.md`
(verified).

### 4. Effort Estimates

| Issue | Estimate | Plausibility |
|---|---|---|
| M3-I2-01 | M (4-8h) | Reasonable — proposal sizes the full P7 at 1d, harness-migration is the time sink |
| M3-I2-02 | S (1-4h) | Plausible given M3-I2-01 lays the rails |
| M3-I2-03 | M (4-8h) | Reasonable — M2-I2-08 fixture corpus carries most weight |
| M3-I2-04 | M (4-8h) | Reasonable — live-OS fixture is the cost |
| M3-I2-05 | M (4-8h) | Plausible but tight — process-restart simulation is novel; could overflow |
| M3-I2-06 | S (1-4h) | Reasonable |
| M3-I2-07 | M (4-8h) | Plausible — 14 patches × ~20min each + SOP deletion |
| M3-I2-08 | M (4-8h) | Plausible given transcription nature |

Iteration total 26-56h matches the iteration's stated range. The "M2
calibration signal — milestone effort midpoint exceeded proposal by ~45%"
note in the estimate framing is appropriately conservative.

### 5. Ordering

Logical. M3-I2-01 → M3-I2-02 (benchmark sequencing) is correct because
harness migration is a single-time cost. M3-I2-03/04/05 are independently
parallelizable (no inter-dependencies between them; all three feed
M3-I2-08). M3-I2-06 is fully parallel. M3-I2-07 is also fully parallel
(supersession-patch work doesn't depend on test/benchmark outcomes).
M3-I2-08 is the strict tail.

**Parallelism opportunity:** in a multi-worktree execution, the three
test-file issues (M3-I2-03/04/05) + the supersession-patch issue (M3-I2-07)
+ the integration-marker issue (M3-I2-06) can all run in parallel after
M3-I1-01/02/03 land, with M3-I2-01/02 as a sequential sub-thread. This
gives 5-way fan-out into the M3-I2-08 acceptance gate.

### 6. Risks

Identified risks, with disposition:

- **R1 — M3-I2-01 gate fail triggers OQ-007 promotion:** the iteration
  text correctly handles this by naming the contingent OQ + PAUSE
  semantic. Healthy.

- **R2 — M3-I2-02 Haiku floor fail = structural weakening:** the iteration
  flags this and routes it to "a separate strategy proposal" — appropriate
  for a milestone that's supposed to *close*, not re-open.

- **R3 — M3-I2-05 process-restart simulation may surface saver defects:**
  the iteration acknowledges this with the "Patch-15 supersession candidate"
  open-follow-up — appropriate. Risk: if a defect surfaces, the iteration
  could blow its estimate by 50-100%. Flag for execution-time monitoring.

- **R4 — M3-I2-07 "single-commit landing" of 14 patches across 7 files +
  directory deletion:** this is the largest single change in the iteration.
  The rationale (prevent inconsistent intermediate state) is sound, but if
  any individual patch is non-trivial (Patches 11/12/13/14 are the M2-era
  ones, all touching the proposal text) the commit could grow large.
  Suggestion at execution time: stage patches incrementally in the working
  tree but land as a single commit. Not a planning-time blocker.

- **R5 — M3-I2-08 transcription-burden underestimate:** the issue enumerates
  9 distinct deviations for the ADR-007 "Post-implementation realities"
  section. Each deviation needs prose + a citation. The "M (4-8h)"
  estimate is plausible but on the boundary — could overflow to L if any
  deviation requires re-reading source to verify the citation. The
  iteration's `sizing-rationale:` correctly notes M2 calibration pushes the
  realistic estimate toward the high end.

Assumptions that may not hold:

- **Operator-environment availability:** the iteration's Prerequisites
  note correctly flags that benchmarks need OpenSearch + Ollama + Anthropic
  key on the box, and the "decide CI worker vs. dev box at issue start"
  framing is appropriately deferred.

- **`OpenSearchSaver` reliability under process-restart:** assumed working
  per M2 Phase 3 fixes; if not, M3-I2-05 surfaces a regression. The
  iteration's negative-case test ("corrupt the persisted checkpoint")
  partially insures against this.

### 7. Missing Issues

No obvious tasks missing. The iteration is the closing pass on P7+P8; it
exhaustively covers:

- both benchmark dimensions (primary + fallback floor)
- all four new test files named in P7.2
- all 14 supersession patches catalogued
- the fork-local SOP deletion (P8.2)
- both operator-facing doc surfaces (AI_BRANCH_OVERVIEW + ADR-007)

One small thing that could-conceivably-be-its-own-issue but reasonably
isn't: the marker registration for `@pytest.mark.opensearch` is folded
into M3-I2-04's Notes ("register in `pyproject.toml`/`pytest.ini` as a
one-line follow-up in this issue if not already done") and M3-I2-06's
"Open follow-up (paperwork)". This is the right call — marker registration
is too small for its own issue per the 8/80 rule, and the work is touched
twice naturally.

### 8. OQ Bidirectional Linkage (MANDATORY)

**Two OQ treatments evaluated:**

**OQ-005 (resolved):** referenced in M3-I2-03 Notes as context for the
`LEGACY_FIELD_MAPPING` carryover from M2-I2-05. Not listed as a
`blocks-issues` link in the OQ file's frontmatter — correctly, because
the OQ is already resolved and its decision has been implemented; M3-I2-03
merely *re-verifies* the mapping against the new IR. The OQ-005 file's
`blocks-issues: [M2-I2-05]` is correct — that's the issue the OQ
originally blocked. Bidirectional-linkage requirement: SATISFIED — the
iteration cites the resolved OQ file by path; the OQ file's resolution
already names the dependency.

**OQ-R2 (contingent):** appears in the carried-over-from-proposal list at
the index, NOT in `open-questions/active/`. The iteration's M3-I2-01
Notes correctly describe this as **contingent**: "only promoted to OQ-007
if this issue's benchmark fails the ≥-baseline gate. At planning time
the OQ stays in the carried-over-from-proposal list, NOT in
`open-questions/active/`." This is consistent with the index's "not yet
promoted" row.

**On the contingent-OQ pattern novelty:** I considered whether this should
instead be a planning-time OQ file with `status: open` and a documented
promotion trigger. My judgment: the current treatment is correct given
the SOP's promotion semantics. The OQ-R2 question is **data-driven** — it
cannot be answered or even meaningfully constrained at planning time; the
benchmark *is* the answer. Promoting it to an open OQ-007 at planning
time would: (a) carry no investigation log content (there is nothing to
investigate until M3-I2-01 runs), (b) artificially block M3-I2-01 (which
should run *to produce* the data), and (c) leave a stale-open OQ in the
index if the benchmark passes (which is the expected outcome per the
M2-I2-04 fallback-chain work). The "contingent OQ in carryover list"
pattern is a clean planning-posture choice — the index's "not yet
promoted" row + the iteration's PAUSE-and-promote rule on gate-fail is
sufficient bidirectional linkage. If the gate fails and OQ-007 is born,
it will be a fully-formed active OQ at promotion time (with M3-I2-01's
failure-mode data as the investigation log).

**Recommendation:** when OQ-007 is hypothetically promoted, ensure the
promotion regenerates the index — the SOP's index-regeneration cadence
covers this naturally.

**Linkage check:** PASS.

### 9. Label Compliance

All labels referenced in this iteration's 8 issues are present in
`labels.md`:

| Label | In labels.md? | Used by |
|---|---|---|
| `benchmark` | yes (initiative-specific) | M3-I2-01, M3-I2-02 |
| `model-routing` | yes (initiative-specific) | M3-I2-01, M3-I2-02 |
| `langgraph` | yes (initiative-specific) | M3-I2-03, M3-I2-05 |
| `testing` | yes (generic) | M3-I2-03, M3-I2-04, M3-I2-05, M3-I2-06 |
| `hitl` | yes (initiative-specific) | M3-I2-04 |
| `flask-api` | yes (initiative-specific) | M3-I2-04 |
| `checkpointer` | yes (initiative-specific) | M3-I2-05 |
| `mcp` | yes (initiative-specific) | M3-I2-06 |
| `configuration` | yes (generic) | M3-I2-06 |
| `supersession` | yes (initiative-specific) | M3-I2-07, M3-I2-08 |
| `documentation` | yes (generic) | M3-I2-07, M3-I2-08 |

Both reviewer-flagged labels (`supersession` for M3-I2-07, `documentation`
for M3-I2-08) confirmed present in `labels.md`.

### 10. Issue ID Uniqueness

All 8 IDs unique and format-correct: M3-I2-01, M3-I2-02, M3-I2-03,
M3-I2-04, M3-I2-05, M3-I2-06, M3-I2-07, M3-I2-08. No collisions with
M3-I1-* (verified by reading iteration-1's issue list — M3-I1-01..07).
Format `M{milestone}-I{iteration}-{NN}` consistent with M1 and M2.

### 11. Sizing — Issue Count

8 issues, within the 6-10 target band. The `sizing-rationale:` in
frontmatter explicitly addresses the split decisions (P7 benchmark split
into primary + fallback; P7 tests split four ways; P8 docs split
supersession-vs-operator). Each split is justified by reviewability +
parallel-execution. The rationale is plausible.

### 12. Sizing — 8/80 Granularity

Two S-rated issues fall below the strict 8h floor:

- **M3-I2-02 (1-4h):** the iteration's rationale ("a fixture swap + a
  re-run") is plausible. The Anthropic API key handling + 95% threshold
  assertion are genuinely small. The S-rating is consistent with the
  initiative-wide S-issue pattern. **OK with rationale.**

- **M3-I2-06 (1-4h):** the iteration's rationale ("small marker addition
  + one-time probe-function authoring + per-test decoration") is plausible.
  Adding a `pytest.mark.skipif` to N test functions is genuinely a few
  hours of work. **OK with rationale.**

Neither issue could plausibly be merged (M3-I2-02 with M3-I2-01 would
mix two acceptance gates into one issue; M3-I2-06 has no natural merge
target — it's the integration-test surface, which is orthogonal to
unit-test surfaces). The sizing-rationale's "consistent with the
initiative-wide S-issue pattern" framing matches the M2 precedent (M2
had two S-rated issues for the same reason).

No issues exceed 80h. No issues lack estimates.

### 13. Sizing — Vertical Slicing

Iteration name "Acceptance and Docs" describes an outcome — the proposal
acceptance (benchmark + tests + supersession + ADR finalization). Each
issue maps to that outcome:

- M3-I2-01/02 = benchmark acceptance
- M3-I2-03/04/05/06 = test-coverage acceptance
- M3-I2-07 = doc-supersession acceptance
- M3-I2-08 = operator-doc + ADR finalization (the milestone gate)

This is not a horizontal split (no "test layer" vs "doc layer" vs
"benchmark layer" framing — though those words appear in the rationale,
the issues are outcomes, not layers). The iteration is correctly
vertically sliced. **PASS.**

### 14. Sizing — Noun Test

Issue names — disposition:

| Issue | Name | Outcome (noun) or action (verb)? |
|---|---|---|
| M3-I2-01 | "Re-run 14-query benchmark for primary model..." | Mixed — "Re-run" is a verb but the issue's outcome is "benchmark passed for primary model"; the verb framing is acceptable for a benchmark issue (the outcome IS the run) |
| M3-I2-02 | "Benchmark Anthropic Claude Haiku as fallback floor..." | "Benchmark" reads as verb-OR-noun; the parenthetical "(≥95% routing accuracy)" is the outcome marker |
| M3-I2-03 | "`tests/test_e2e_workflow.py` — every shipped workflow runs end-to-end..." | Outcome (test file with shipped-workflow coverage) |
| M3-I2-04 | "`tests/test_hitl_resume.py` — destructive-tool interrupt + `/confirm`-resume round-trip" | Outcome (test file with HITL-resume coverage) |
| M3-I2-05 | "`tests/test_checkpoint_resume.py` — `OpenSearchSaver` round-trip across process restarts" | Outcome |
| M3-I2-06 | "`tests/test_integration.py` — `@pytest.mark.skip_if_no_external_mcp` decorator" | Outcome (the decorator applied) |
| M3-I2-07 | "Apply Patches 1-14 to proposal text + affected upstream docs + delete fork-local SOP case-study" | Verb-heavy ("Apply", "delete") but the outcome is "all 14 patches applied + SOP deleted" — acceptable for stabilization-time edits |
| M3-I2-08 | "`AI_BRANCH_OVERVIEW.md` + `ADR-007` finalization (milestone acceptance gate)" | Outcome ("finalization" is the noun form) |

M3-I2-01 and M3-I2-07 are the most verb-leaning but both name the outcome
in the description's first sentence. None are spikes (so the
verb-name-only-for-spikes exception doesn't apply). The departures from
strict noun-naming are minor and consistent with the M2 iteration's
naming patterns. **PASS with a soft note** — future iterations might
reframe "Re-run" / "Apply" as "Benchmark result" / "Supersession landing"
but the current naming is comprehensible and matches initiative
convention.

### 15. Documentation References Audit

**Iteration-level "Documentation references consulted during planning" preamble:**

(a) PRESENT and substantive — 11 distinct references; 8 cite specific
line ranges; 3 are bare path references (benchmark harness, integration
tests, supersession patches catalogue — appropriate for whole-file
references).

(b) Each in-repo reference uses the `github.inl.gov:SMART/malcolm@<sha>:<path>`
form with the SHA `c639e740` and line anchors where applicable. SHA
c639e740 is the head of `langchain-poc` at the time of this review
(verified: `c639e740 planning(M2): supersession Patches 12-14 +
milestone-index Phase 3 close`).

(c) **High-impact references spot-checked at the cited SHA:**

- **`langgraph-migration-05-13-2026.md@c639e740:L462-L521` (P7 + P8):**
  L462 = `## prop-langgraph-0513/P7: Acceptance — benchmarks & integration`
  (correct — section start). L521 = end of P8 deliverables
  ("`docs/adr/007-langgraph-orchestrator.md` finalized..."). Boundaries
  verified.

- **`langgraph-migration-05-13-2026.md@c639e740:L466-L471` (P7.1):**
  L466 = `### prop-langgraph-0513/P7.1 Re-run the 14-query benchmark`
  (correct heading), L470-471 = Haiku 95% floor framing. Verified.

- **`langgraph-migration-05-13-2026.md@c639e740:L472-L477` (P7.2):**
  L472 = `### prop-langgraph-0513/P7.2 Integration test sweep`. Verified.

- **`langgraph-migration-05-13-2026.md@c639e740:L587-L588` (OQ-R2):**
  L587 = `**OQ-R2**: What's the Gemma 4 vs Llama 3.1 8B trade-off...`
  (correct). Verified.

- **`AI_BRANCH_OVERVIEW.md@c639e740` (L296 reference):**
  Spot-checked. **Minor framing inaccuracy:** the iteration's "Patch 2,
  applied by M3-I2-07" reference describes L296 as the
  "`'No LangChain/LangGraph' historicization claim`". At c639e740, L296
  is in the **`## What's NOT Here`** section (not `§"Design principles"`
  as the supersession-patches.md says). The line content matches
  ("- **No LangChain/LangGraph** — Hand-rolled agent loop, simpler and
  controllable") so the *patch target is correct*; only the section-header
  label in the source patches.md is mis-described.

  This is **a supersession-patches.md text inaccuracy, not an iteration
  defect** — but the iteration inherits the framing. **Soft
  recommendation:** when M3-I2-07 applies Patch 2, fix the section-header
  label in supersession-patches.md alongside the actual edit (locate by
  content-match per the iteration's own guidance under M3-I2-07 Notes:
  "If a patch references a line number that has drifted since the patch
  was written, locate the equivalent text by content-match and update
  both the patch's anchor AND the applied change"). The same procedure
  covers the section-header drift.

- **`supersession-patches.md@c639e740` (14 patches catalogued):**
  Verified — Patches 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14 all
  present as `## Patch N:` headings. Patch 7 is marked superseded by
  Patch 11 in the summary table (line 318) and in Patch 11's body
  ("supersedes Patch 7"). The iteration text correctly notes "Patch 7 is
  **superseded by Patch 11** (strike Patch 7 from the proposal-text
  revision)" in M3-I2-07's description.

**Patch-count audit for M3-I2-07:** the iteration says "all 14
supersession patches" and "Patches 1-14". The catalogue has 14 patch
entries (1-14); Patch 7 is struck per Patch 11's supersession; net
**13 patch applications** + 1 struck-from-revision note. The iteration
acknowledges this in M3-I2-07's description. No patches missed; no
extraneous patches claimed. **PASS.**

**Spot-checked 3 patches against `supersession-patches.md`:**

- **Patch 6** (Delete fork-local SOP case-study tree): catalogue
  confirms `git rm -r` of
  `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/malcolm-fork-sop-recreation-2026-05-08/`.
  The tree exists in the working tree (verified `ls` returns
  `new-idea-investigation` + `README.md`). M3-I2-07's description
  matches. **PASS.**

- **Patch 11** (langchain-* 1.x bump, supersedes Patch 7): catalogue
  body shows applied at integration commit `bd2b4022`; supersedes Patch 7
  explicitly. M3-I2-07's description notes Patch 7 → struck. **PASS.**

- **Patch 14** (`LangGraphSpanCallbackHandler` runtime wiring +
  `malcolm_ai_traces` template): catalogue confirms applied at
  `56d0b0fb`; affects P2.2 (bootstrap section) and P6.1 (caller migration).
  M3-I2-08's enumeration of "Post-implementation realities" calls out
  "the OTel callback wiring + traces template (M2 Phase 3 + Patch 14)" —
  correctly bound. **PASS.**

---

## Issue ID Integrity

- All 8 IDs unique within M3-I2.
- All format-correct (`M{milestone}-I{iteration}-{NN}`).
- No collisions with M3-I1 (M3-I1-01..07 verified distinct).
- No collisions with M1 or M2 issue IDs by virtue of the milestone prefix.

---

## Sizing Assessment

- **Issue count:** 8 (target 6-10) — PASS
- **Granularity outliers:**
  - M3-I2-02 (S, 1-4h) — below 8h floor; sizing-rationale plausible
  - M3-I2-06 (S, 1-4h) — below 8h floor; sizing-rationale plausible
  - No issues above 80h
- **Vertical slicing:** PASS — iteration name "Acceptance and Docs" is an
  outcome; issues are not layer-split
- **Noun test:** PASS with soft note — M3-I2-01 ("Re-run") and M3-I2-07
  ("Apply") are verb-leaning but the outcome is named in the description
- **`sizing-rationale:` entries present:**
  - Iteration frontmatter `sizing-rationale:` — PRESENT and plausible
    (covers S-floor exemption, P7 split-into-2, test split-into-4, P8
    split-into-2, M2 calibration signal in the effort range)
  - No per-issue rationale needed (the iteration-level one covers both
    S-rated outliers)

---

## OQ Bidirectional Linkage

- **OQ-005** (resolved): referenced as context in M3-I2-03 Notes; OQ file
  carries `blocks-issues: [M2-I2-05]` — correct historical record; no
  M3 issue is *blocked* by OQ-005 (only re-verifying the resolved
  mapping). **PASS.**

- **OQ-R2** (contingent, not yet promoted): index "Carried over from the
  proposal" table shows `not yet promoted / M3 Phase 4 will raise when
  sizing P7 issues`. The iteration's M3-I2-01 Notes correctly frame it as
  contingent on benchmark-gate-fail. No active OQ file exists at planning
  time; promotion to OQ-007 documented as the gate-fail response. **PASS
  (novel pattern judged appropriate — see Dimension 8 above for
  rationale).**

---

## Findings (numbered)

### F1 (minor, non-blocking) — M3-I2-01 benchmark caller-surface ambiguity

The Blocked-by line for M3-I2-01 says "the benchmark may call into the
route or it may call `compile_graph()` directly; confirm at issue start".
The description's main paragraph says the benchmark drives
`compile_graph()` directly. Reconcile at issue-start.

**Recommendation:** when M3-I2-01 starts, lock the decision in writing
(probably to "directly via `compile_graph()`" to isolate routing-accuracy
from HTTP envelope noise). No iteration-revision needed — this is a
runtime call.

### F2 (minor, non-blocking) — Patch 2 section-header drift in supersession-patches.md

`AI_BRANCH_OVERVIEW.md@c639e740:L296` is in `## What's NOT Here`, not
`§"Design principles"` as `supersession-patches.md` Patch 2 claims. The
patch's *line target* and *text-to-replace* are correct; only the
section-header label is off.

**Recommendation:** when M3-I2-07 applies Patch 2, also fix the
section-header label in `supersession-patches.md` (the iteration's own
"locate by content-match" guidance under M3-I2-07 Notes covers this).
No iteration-revision needed.

### F3 (informational) — M3-I2-05 process-restart simulation is novel territory

The process-restart test (rebuild a NEW graph instance bound to the same
`OpenSearchSaver`, drive `/confirm` against the captured `thread_id`) is
the first explicit cross-process resume test in the initiative. The
iteration acknowledges this via the "Open follow-up: if the process-restart
simulation reveals saver behaviors that the M2 Phase 3 fixes didn't cover,
surface as a Patch-15 supersession candidate". This is the right framing,
but flag at execution time: if the test reveals a defect, M3-I2-05's
estimate could overflow significantly (4-8h → 12-20h). Not a planning-time
revision trigger.

### F4 (informational) — M3-I2-07 single-commit landing of 14 patches is large

The "single-commit landing" rationale (prevent inconsistent intermediate
state, especially Patch 6 SOP delete + supersession Patch text co-changes)
is sound. The commit will touch 7+ files and remove a directory tree. At
execution time, stage incrementally; commit once. If the commit becomes
unwieldy, split into "stabilization patches (1-6) + execution-discovered
patches (8-14) + SOP delete" — but the iteration's framing is the
preferred path.

### F5 (informational) — M3-I2-08 transcription burden on the boundary

The ADR-007 "Post-implementation realities" section enumerates 9 distinct
deviations to document. Each needs prose + a citation back to the
M1/M2/M3 supersession patch or execution-outcome bullet. The M (4-8h)
estimate is plausible but tight. If overflow surfaces, document with a
sizing-rationale-amendment in the issue's outcome bullet — not a
planning-time revision.

---

## Verdict

**pass-with-concerns.**

The iteration is solidly planned. All five mandatory checks (OQ
bidirectional linkage, issue-ID uniqueness, no circular dependencies, no
critical goal-coverage gap, no unjustified sizing §1 hard signals) pass.
The five findings above are minor and non-blocking — three are
informational (execution-time monitoring flags), two are minor framing
fixes that the iteration's own execution mechanics naturally address
(F1 lock-the-call-at-issue-start; F2 fix-section-header-alongside-Patch-2).

The iteration is **ready to advance to milestone-reviewer (Phase 6)**.
The contingent-OQ pattern for OQ-R2 is a novel but appropriate planning
posture — the SOP's promotion semantics support it and the index's
"not yet promoted" row gives a clean bidirectional linkage trail.

No revision required.
