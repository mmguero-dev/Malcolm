# Supersession Patches — prop-dspy-route-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 7
**Date**: 2026-07-09

One supersession candidate surfaced in Phase 2/4 (prior-art F-PA2 / synthesis
boundary). Listed with land path per the SOP's four options.

---

## Patch 1: roadmap post-cutover exec-summary §A3 (eval harness)

**Affected file**: `docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md`
**Section**: `## Initiative A — … ### A3 — Eval harness and model-fitness matrix` (lines 56–65)
**Action**: add a scope-clarification marker distinguishing the *eval-harness
mechanics* (now owned by `prop-dspy-route-0709`) from the *model-fitness
recommendation matrix* (retained by A3).

**Exact text to add at the top of the A3 subsection**:

> **Scope note (2026-07-09)**: the **eval-harness mechanics** implied here — the
> versioned labeled corpus, the assertion-bearing CI-gated routing-accuracy gate,
> param-content scoring, and (new) a **DSPy prompt-optimizer** including the GEPA
> evolutionary track — are now owned by `prop-dspy-route-0709`
> (`docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md`). A3 here
> **retains the customer-facing model-fitness recommendation matrix** (the
> N-models × quant × hardware deliverable) and the corpus-fitness-into-A2 telemetry
> framing. `prop-dspy-route-0709/P1` produces the harness the matrix runs on.

**Land via**: **Same MR** as this proposal.
Rationale: the roadmap exec-summary is a DRAFT living in-tree on `langchain-poc`
with no in-flight branch and no concurrent editing session, so the cleanest land
path (SOP Phase 7 land-path option 1) applies — the reviewer sees the boundary in
one diff. Not filed as a Tracked OQ or pending-action-note because neither
precondition (in-flight sibling branch / concurrent session) holds.

**Status**: [x] **applied** 2026-07-09 — scope-note blockquote inserted at the top
of the A3 subsection (`2026-06-10-post-cutover-roadmap-exec-summary.md`), landing in
the same commit as the proposal.

---

## Patch 2: M1-I1-05 `param_score` — additive stopgap → clean replace (execution-time, 2026-07-15)

**Affected**: iteration spec `M1-measure/iteration-1-eval-corpus-and-scoring.md` issue
**M1-I1-05** ("Replace the benchmark's boolean `has_params` with a field/value-aware
`param_score`") and proposal **P1.3 (T3)**.

**Context**: the M1-I1-05 spec + its code anchors were authored `@4290f3e9`. Between
planning and execution, the **benchmark-observability** work (2026-07-14, **ADR-008**)
landed a dedicated `malcolm_ai_benchmarks-routing-*` OpenSearch index shipping a
run-level **integer** `param_score` + per-query boolean `has_params`, with an HTML
report + OSD dashboards reading those fields. The spec's literal "replace `has_params`"
therefore intersected a mapping/report/dashboard surface that did not exist at
planning time.

**Resolution** (decider: rcooley, 2026-07-15): executed as a **CLEAN REPLACE**. An
initial additive stopgap (commit `50c9282c` — kept `has_params` + the integer count to
avoid disturbing the index) was superseded within the same iteration (commit
`875597b3`) once the operator confirmed the dev index is disposable. `param_score` is
now THE param metric: the seed's backfilled `expected_params` (11/14 non-empty, from
M1-I1-03) are threaded into the 14-query run and graded by the field/value-aware
scorer; boolean `has_params` and the integer run-level count are **dropped**; run-level
`param_score` is a **float** sum of per-query partial credit (X/14, parallel to
`route_score`). OpenSearch mapping bumped to `_meta.mapping_version: 2` (per-query
`param_score` float; `run_param_score` integer→float). **Deferred operator step:** the
disposable `malcolm_ai_benchmarks-routing-*` dev index must be dropped +
`--recreate`-backfilled and the dashboards pack re-imported before the next benchmark
run (incompatible in-place mapping change).

**Land via**: landed on integration branch `prop-dspy-route-0709/M1-I1` (additive
`50c9282c` → clean-replace `875597b3`), mirrored in the M1-I1-05 execution-outcome
bullet in the iteration file. Recorded here as the durable "why the spec text and the
landed reality diverge" trail per the multi-agent-execution SOP Phase-2 cross-cutting-fix
rule.

**Status**: [x] **applied** 2026-07-15.

---

## Execution notes — M1-I1 (2026-07-15): considered-but-not-supersession

A few M1-I1 execution deviations were considered as supersession candidates and
dispositioned as **internal execution artifacts** (recorded in the iteration file's
execution-outcome bullets + commit messages), NOT proposal-text supersessions:

- **M1-I1-01 loader tests updated for the filled corpus** (commit `3252efd6`). Four
  loader tests asserted seed-only invariants (exact arkime/netbox query sets, all-seed
  `split=train`, all-seed `expected_params={}`) that M1-I1-03 intentionally superseded by
  filling/backfilling/rebalancing the corpus. The operator relaxed them to test loader
  mechanics (filter predicate holds; frozen seed queries remain a subset). Internal test
  maintenance within the iteration — no divergence from proposal/plan text.
- **`opensearch_dashboards:open` `topic` param** (M1-I1-02 guideline). The labeling
  guideline documents `topic` (dashboard name) as scored `expected_params` ground truth,
  an enrichment beyond the iteration note's simplified "filters+time" shape, grounded in
  the manifest + routing prompt. A ground-truth-labeling decision, captured in the
  M1-I1-02 execution bullet.
- **`load_corpus` gained an `expected_tool` filter** and `KNOWN_TOOLS` includes the
  destructive `arkime:export` (M1-I1-01). Loader-API refinements the proposal does not
  constrain.

---

## Note — no substrate supersession

`prop-langgraph-0513` (the substrate owner) is **not** superseded by this proposal:
this proposal extends and optimizes on top of the substrate and deletes/re-owns no
migration-created artifact (audit Cat 1/2 verdicts: complementary/clean). No patch
against `langgraph-migration-05-13-2026.md` is required.
