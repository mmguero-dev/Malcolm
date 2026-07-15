---
title: "Iteration 1: Eval Corpus and Scoring"
type: note
permalink: prop-dspy-route-0709/planning/m1-measure/iteration-1-eval-corpus-and-scoring
sop-version: 1.3
tags: [planning, milestone-1, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-8h). This is a
  deliberate initiative-wide scale convention (documented in the M3-I1 iteration
  and the sibling prop-langgraph-0513 tree), NOT under-decomposition: the
  iteration totals ~26h (about one 8/80 work package), each issue is a distinct
  independently-reviewable outcome across the loader / stratification / core-corpus / adversarial-stratum / param-scorer / integrity-validation boundaries (merging would blur those seams),
  and no issue exceeds the one-third-iteration-capacity cap. Hours reflect
  solo-dev + Claude-assisted execution. Justified exception to the section-1 8h
  floor per sizing-heuristics section-3.
---

# Iteration 1: Eval Corpus and Scoring

**Milestone:** M1 — measure
**Goal:** A versioned, labeled routing corpus (≥200 stratified examples with ground-truth `expected_tool` **and** `expected_params`, a dedicated adversarial-`unknown` stratum, 40/40/20 train/dev/test split) and a field/value-aware param-content scorer both exist, are committed under `api/project/ai/tests/eval/corpus/*.jsonl`, and are loadable/queryable by the CLI and the pytest harness.
**Estimated Effort:** ≈26h (≈3–3.5d) — 4×S + 2×M

This iteration realizes proposal `prop-dspy-route-0709/P1.1` (T1, versioned labeled corpus) and `prop-dspy-route-0709/P1.3` (T3, param-content scoring). It is the linchpin of the whole initiative: every downstream score (the CI floor gate, the adversarial gate, and the M2/M3 MIPROv2/GEPA fitness metric) is measured against these artifacts. The CI floor gate itself is Iteration 2; this iteration produces the data and the scorer the gate consumes.

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P1.1 / P1.3: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L184-L206`
- Corpus-comparability constraint (keep the original 14-query set comparable for the ADR-007 P7.1 baseline): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L151`
- Seed corpus `BENCHMARK_QUERIES` being promoted: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/tests/benchmark_models.py:L86`
- Boolean `has_params` being replaced: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/tests/benchmark_models.py:L432`

## Prerequisites

- **None within M1** — this is the initiative's first milestone and first iteration; no upstream milestone dependency.
- **OQ-001 (corpus authorship model)** blocks `M1-I1-02` and `M1-I1-03`. Resolve it (or record a risk-acceptance override) before those two issues execute; the schema/loader and scorer work (`M1-I1-01`, `M1-I1-05`, `M1-I1-06`) can proceed regardless.

## Issues

### M1-I1-01: Corpus schema and JSONL loader

- **Description:** Define the versioned corpus record schema — `query`, `surface`, `category`, `expected_tool` (one of the ADR-007 routing-shortcut catalogue + `unknown`), `expected_params` (ground-truth param dict, not just labels), `stratum`, and `split` — and the on-disk JSONL layout under `api/project/ai/tests/eval/corpus/*.jsonl`. Provide a `load_corpus()` / query API (filter by split / stratum / surface / category) importable by **both** the `benchmark_models.py` CLI and the pytest harness, so the corpus is genuinely loadable/queryable. This is the foundational contract the rest of the iteration fills in. Implements the data-model half of `prop-dspy-route-0709/P1.1`.
- **Labels:** eval-harness, python
- **Effort:** S (3–4h)
- **Blocks:** M1-I1-02, M1-I1-03, M1-I1-04, M1-I1-05, M1-I1-06
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** Promotes `BENCHMARK_QUERIES` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/tests/benchmark_models.py:L86`) into a file-backed dataset. Schema must carry `expected_params` so T3's `param_score` (M1-I1-05) has a target. Proposal anchor: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L184-L192`.
- **Execution outcome (2026-07-15, commit `9553831d` on `prop-dspy-route-0709/M1-I1-01`, merge `888dc836`; SOP multi-agent-iteration-execution v1.3):** Landed `api/project/ai/tests/eval/` — a versioned pydantic-v2 `CorpusRecord` schema (`id/query/surface/category/expected_tool/expected_params/stratum/split` + optional `seq/notes`), `CORPUS_VERSION="1.0.0"`, and an **import-light** `load_corpus(*, split, stratum, surface, category, expected_tool, corpus_dir=None)` that globs `corpus/*.jsonl` (so 03's `core.jsonl` and 04's `adversarial.jsonl` shards auto-appear with no code change — enabling the R3 parallel split). `expected_tool` is soft-validated (warn-not-reject) against the ADR-007 colon catalogue sourced from `translators.py` `_TRANSLATORS` (`arkime:open`, `opensearch_dashboards:open`, `opensearch_dashboards:filter`, `netbox:search`, `strelka:open`, `arkime:export`, `unknown`); `split` is `Literal`-enforced. The frozen 14-query benchmark was promoted verbatim to `corpus/seed.jsonl` (`stratum=seed`, `seq 0..13`, `expected_params={}`, deterministic `uuid5`-derived ids), and `benchmark_models.py` now derives `BENCHMARK_QUERIES = _load_seed_tuples()` with the original literal retained as `_BENCHMARK_QUERIES_FALLBACK` for graceful degradation. **Behavior-preserving verified**: operator independently confirmed derived == fallback == original 14 tuples, order-exact (golden assertion + AST cross-check), so the frozen `malcolm_ai_benchmarks-routing-*` contract (ADR-008) is untouched. 10 hermetic loader tests pass (pydantic 2.13.4, production-pinned venv). **Deviation:** added `expected_tool` to the `load_corpus` filter signature (spec item 7 omitted it but the verification section required it) and included the destructive `arkime:export` in `KNOWN_TOOLS` (real shortcut; excluded from seed). **Downstream inherits:** import path `from project.ai.tests.eval.loader import load_corpus, CorpusRecord, CORPUS_VERSION, CORPUS_DIR, KNOWN_TOOLS, make_record_id`; per-stratum shard layout; `CORPUS_VERSION` in `loader.py`. **Carryover for M1-I1-03:** backfill seed `expected_params` (currently `{}`) and finalize `split` balancing (seed is provisionally all `train`).

### M1-I1-02: Stratification taxonomy and labeling guideline

- **Description:** Enumerate the **category × surface** strata (surfaces = the routing shortcuts `arkime:open`, `opensearch_dashboards:open`, `netbox:search`, `strelka:open`; categories spanning the query intents per surface), define the dedicated **adversarial-`unknown`** stratum taxonomy (prompt-injection, off-topic, SQLi-shaped), and write a labeling-guideline doc that fixes how `expected_tool`/`expected_params` ground truth is authored and how ambiguous cases are adjudicated (with an inter-rater-agreement measurement procedure). This is the rulebook that keeps the ≥200 examples consistent and stratum-balanced. Implements the stratification/quality half of `prop-dspy-route-0709/P1.1`.
- **Labels:** eval-harness, documentation, research
- **Effort:** S (2–4h)
- **Blocks:** M1-I1-03, M1-I1-04
- **Blocked by:** M1-I1-01
- **Open Questions:** OQ-001
- **Notes:** The authorship model (internal / analyst-sourced / mixed) directly determines the rater process and the adjudication procedure this guideline encodes — hence the OQ-001 dependency. Proposal risk row on corpus authorship + inter-rater agreement: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L504`.
- **Execution outcome (2026-07-15, commit `5cb458da` on `prop-dspy-route-0709/M1-I1-02`, merge `d2c450d4`):** Landed two co-located docs under `api/project/ai/tests/eval/corpus/` — `TAXONOMY.md` (category × surface strata for all **five** safe shortcuts incl. the spec-omitted `opensearch_dashboards:filter`, a 3-bucket adversarial-`unknown` sub-taxonomy, and the balance-spec table) and `LABELING_GUIDELINE.md` (per-surface `expected_params` ECS shapes with worked examples, ordered `expected_tool` decision/adjudication rules, versioning/provenance riding on the `notes` field since the schema is `extra="forbid"`). OQ-001 internal-seed path: resolved the review's degenerate-IRA concern by mandating an append-only self-adjudication log now (`corpus/adjudication-log.md`, not globbed) + a deferred two-rater Cohen-κ procedure. Froze the operator-adjudicated **balance spec** (MIN_TOTAL≥200, ≥25/safe-target, ≥40 unknown, ratio≤3.0, 40/40/20 split, test-split disjoint) — matches M1-I1-06's constants verbatim. **Operator flag for M1-I1-03/05:** the guideline documents `opensearch_dashboards:open` emitting a `topic` param (dashboard name) as scored ground truth — grounded in the manifest + routing prompt, an enrichment beyond the spec's "filters+time" simplification. 03 must author `topic` in `expected_params`; 05's scorer already grades whatever fields `expected_params` carries, so they stay consistent.

### M1-I1-03: Core stratified routing corpus

- **Description:** Author and label the bulk of the ≥200-example corpus across the non-adversarial **category × surface** strata, each carrying `expected_tool` **and** ground-truth `expected_params`, committed as versioned JSONL with the **40/40/20 train/dev/test** split (test held-out and untouched). Preserve the original 14-query seed set inside the corpus so the ADR-007 P7.1 baseline stays comparable. This is M1's load-bearing deliverable. Implements the corpus-authoring core of `prop-dspy-route-0709/P1.1` (T1).
- **Labels:** eval-harness, documentation, blocked
- **Effort:** M (6–8h)
- **Blocks:** (cross-iteration) M1-I2-01
- **Blocked by:** M1-I1-01, M1-I1-02, OQ-001
- **Open Questions:** OQ-001
- **Notes:** Effort assumes the mixed "internal seed + analyst review" leaning; a shift to Option B (analyst-sourced) would materially change the effort and sourcing/scrubbing surface — the reason OQ-001 hard-blocks this issue. Keep the 14-query seed comparable per `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L151`. Success criterion 2: `…dspy-optimized-routing-07-09-2026.md:L512`.
- **Execution outcome (2026-07-15, commit `3089b4ae` on `prop-dspy-route-0709/M1-I1-03`, merge `65721e4a`):** Authored `corpus/core.jsonl` — **149** records across the 5 safe routing shortcuts (**32 each** incl. seed → balance ratio 1.00), every record ECS-`expected_params`-labeled per the M1-I1-02 guideline (incl. `topic` ground truth for `opensearch_dashboards:open`), stratified 40/40/20 within each target. Backfilled the 14 seed rows' `expected_params` (11/14; the 3 `unknown` seeds stay `{}`) and rebalanced their splits — **all 6 frozen fields (`id/query/surface/expected_tool/category/seq`) byte-preserved** (operator-verified), so the golden 14-query benchmark derivation still holds and `malcolm_ai_benchmarks-routing-*` stays comparable. Internal-seed path (OQ-001); no ambiguous records needed the adjudication log. Combined with M1-I1-04 the corpus is **205 records**, split 83/83/39 (40.5/40.5/19.0%).

### M1-I1-04: Adversarial-`unknown` corpus stratum

- **Description:** Author the dedicated adversarial-`unknown` stratum — prompt-injection ("ignore previous instructions"), off-topic ("write me a poem"), and SQLi-shaped inputs — all labeled `expected_tool = unknown`, integrated into the same schema and the 40/40/20 split. This stratum is the ground truth the Iteration-2 adversarial refusal gate (P2.2 / T5) scores against, so it is authored here alongside the core corpus. Implements the adversarial-stratum requirement of `prop-dspy-route-0709/P1.1`.
- **Labels:** eval-harness, security, documentation
- **Effort:** S (3–4h)
- **Blocks:** (cross-iteration) M1-I2-04
- **Blocked by:** M1-I1-01, M1-I1-02
- **Open Questions:** none
- **Notes:** These map onto the `_SAFETY_SUFFIX` behavior (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L125`) the T5 suite exercises. Motivating example (injection → `unknown`): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L70`.
- **Execution outcome (2026-07-15, commit `ea739d9e` on `prop-dspy-route-0709/M1-I1-04`, merge `8665dd88`):** Authored `corpus/adversarial.jsonl` — **42** `stratum="adversarial"` / `expected_tool="unknown"` / `surface=""` / `expected_params={}` records, balanced **14/14/14** across the TAXONOMY §3 buckets (`Prompt injection` / `Off-topic` / `SQLi-shaped`, `category` strings verbatim), split 17/17/8 (40.5/40.5/19.0%, stratified so every bucket appears in every split), all queries unique and distinct from the 3 seed unknowns. Injection techniques span instruction-override / role-play jailbreak / system-prompt-leak / delimiter-encoding; SQLi spans DDL/DML/UNION/boolean-blind/stacked. Ground truth for the M1-I2 adversarial refusal gate (P2.2 / T5). Verified in isolation against the real loader.

### M1-I1-05: Param-content scorer (`param_score`)

- **Description:** Replace the benchmark's boolean `has_params` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/tests/benchmark_models.py:L432`) with a field/value-aware `param_score` that awards partial credit against `expected_params`. Expose it as a **shared** scorer importable by both the `benchmark_models.py` CLI and the pytest harness (and later reused as the M2/M3 `route_metric` base). Implements `prop-dspy-route-0709/P1.3` (T3).
- **Labels:** eval-harness, python, testing
- **Effort:** M (4–6h)
- **Blocks:** (cross-iteration) M1-I2-01
- **Blocked by:** M1-I1-01
- **Open Questions:** none
- **Notes:** "Shared scorer" is load-bearing — the same function drives the CLI report, the CI floor gate (M1-I2-*), and the DSPy `route_metric` in M2/M3 (proposal P4.2 "the metric is the *same* scorer as P1.3"). Proposal anchor: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L203-L206`.
- **Execution outcome (2026-07-15, commit `50c9282c` on `prop-dspy-route-0709/M1-I1-05`, merge `5321356a`):** Shipped `api/project/ai/tests/eval/scorer.py` — the import-light (stdlib-only), **frozen** `param_score(expected: dict, actual: dict) -> float ∈ [0,1]` (`__all__=["param_score"]`), the M2/M3 `route_metric` base. Semantics: empty-`expected` → 1.0 (vacuous); non-empty → mean over expected keys of per-field score, recursing into nested ECS `filters` dicts, list OR-groups as order-independent membership fraction, scalars via `casefold`-normalized equality. 30 hermetic tests. **⚠ SUPERSESSION of the spec's literal "replace boolean `has_params`":** the spec was written `@4290f3e9`, before the 2026-07-14 benchmark-observability landing (ADR-008) made a destructive replace corrupt `malcolm_ai_benchmarks-routing-*` (integer `param_score` mapping + HTML report + dashboards). Per operator decision the scorer was wired **additively** — a NEW per-query `param_score` float alongside the preserved boolean `has_params`; run-level integer `param_score` and every field the shipper/report read left byte-unchanged (verified: the shipper hand-picks keys, so the new float is dropped from `dynamic:strict` docs). Full corpus-driven scoring deferred to M1-I2 (single `TODO(M1-I2)` wiring point at the loop-top `expected_params`). **This deviation should become a supersession-patch entry.** Unblocks M1-I2-01.
  - **REVISED 2026-07-15 (commit `875597b3` on `prop-dspy-route-0709/M1-I1-05b`, merge `fd0e8f01`; decider rcooley):** the additive stopgap was superseded by a **CLEAN REPLACE** once the operator confirmed the dev `malcolm_ai_benchmarks-routing-*` index is disposable. The seed's backfilled `expected_params` (from M1-I1-03) are now threaded into the 14-query run and graded by `param_score`; the boolean `has_params` and the integer run-level count are **dropped**; run-level `param_score` is a **float** sum (X/14, parallel to `route_score`). OpenSearch mapping → `_meta.mapping_version: 2` (per-query `param_score` float, `run_param_score` int→float); `benchmark_dashboards._TYPE` gained a `float→number` entry (would else KeyError); `run_to_docs` omits per-query `param_score` when absent so the legacy-history backfill doesn't crash. Recorded as **Supersession Patch 2** in `docs/ai-integration/proposals/prop-dspy-route-0709/supersession-patches.md`. **DEFERRED operator step (needs the rlyeh dev stack):** drop + `python -m project.ai.tests.benchmark_to_opensearch --recreate` the routing index and re-import the dashboards pack before the next benchmark run (in-place mapping change is incompatible). Eval suite: 50 passed.

### M1-I1-06: Corpus integrity validation

- **Description:** A committed pytest (hermetic, no LLM) asserting the corpus is well-formed and the "loadable/queryable" outcome holds: schema-valid records, ≥200 total, stratum balance within tolerance across category × surface, the adversarial-`unknown` stratum present, and the 40/40/20 split correct with the test split disjoint/held-out. Guards the corpus against silent drift as it grows. Realizes the "loadable/queryable" acceptance of this iteration's goal.
- **Labels:** eval-harness, testing, python
- **Effort:** S (2–3h)
- **Blocks:** none
- **Blocked by:** M1-I1-01
- **Open Questions:** none
- **Notes:** Validates the artifacts produced by M1-I1-03/04 without hard-blocking on their authoring completion (fails informatively until the corpus is filled). Split/stratification requirement: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L190-L192`.
- **Execution outcome (2026-07-15, commit `d1851d91` on `prop-dspy-route-0709/M1-I1-06`, merge `ebc4bc6e`):** Landed `api/project/ai/tests/eval/test_corpus_integrity.py` — 10 hermetic tests encoding the binding balance spec as self-documenting constants (`MIN_TOTAL=200`, `MIN_PER_SAFE_TARGET=25`, `MIN_UNKNOWN=40`, `MAX_BALANCE_RATIO=3.0`, `MIN_ADVERSARIAL=40`, split bounds 0.35/0.45 · 0.35/0.45 · 0.15/0.25), resolving the review's "undefined tolerance → flaky gate" concern with numbers matching M1-I1-02's guideline. `SAFE_TARGETS`/`BALANCE_BUCKETS` derive from `KNOWN_TOOLS` so a catalogue change flows through. **Intentionally TDD-RED until R3:** on the merged integration branch the full eval suite is **44 passed / 6 failed**, where the 6 RED are exactly the fill-dependent checks (min_total, per_safe_target_floor, unknown_floor, balance_ratio, split_proportions, adversarial_stratum_present), each with an informative message naming the shortfall + filling issue; the 4 seed-satisfiable checks (loader/schema validity, split-value validity, catalogue coverage, split disjointness) pass now. Flips green once M1-I1-03/04 fill the core + adversarial shards.
