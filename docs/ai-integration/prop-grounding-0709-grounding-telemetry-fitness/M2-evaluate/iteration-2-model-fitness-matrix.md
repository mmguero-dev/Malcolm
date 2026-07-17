---
title: "Iteration 2: Model-Fitness Matrix"
type: note
permalink: prop-grounding-0709/planning/m2-evaluate/iteration-2-model-fitness-matrix
sop-version: 1.3
tags: [planning, milestone-2, iteration]
sizing-rationale: >
  All five issues are sized below the PMBOK 8/80 lower bound (S/M, ~3-7h). This
  is the deliberate initiative-wide scale convention (documented in the sibling
  prop-dspy-route-0709 M1-I1 iteration and mirrored across this tree), NOT
  under-decomposition: the iteration totals ~22h (about one 8/80 work package),
  each issue is a distinct independently-reviewable outcome across the
  runner / quant-metadata / hardware-harness / CI-aggregation / rendered-matrix
  seams (merging would blur those seams and the consume-not-fork boundary
  against the sibling harness), and no issue exceeds the one-third-iteration-
  capacity cap. Hours reflect solo-dev + Claude-assisted execution. Justified
  exception to the section-1 8h floor per sizing-heuristics section-3.
---

# Iteration 2: Model-Fitness Matrix

**Milestone:** M2 — evaluate
**Goal:** A customer-facing model-fitness matrix exists and is reproducible: a **thin `matrix_runner.py`** that **consumes `prop-dspy-route-0709/P1`** (corpus loader, `route_metric`/`param_score`, CI-floor baseline) — never forks it, and leaves `benchmark_models.py` intact so its CLI-baseline JSONL stays comparable — scored on the held-out test split only; a quant dimension extended with **Q5_K_M** plus additive quant metadata (`quant_tier`/`params_B`/`size_GB`) on the model cards; a hardware-class dimension with real inference telemetry sourced from **Ollama's own API** — `/api/generate` (`eval_count`/`eval_duration` → tok/s) plus `/api/ps` (resident model size / VRAM occupancy), **no NVML/`nvidia-smi` dependency** — reporting tok/s, a **memory column (peak VRAM on GPU classes, peak RSS / RAM-delta on CPU-only classes)**, cold-vs-warm, and p50/p95, with a per-class fit-check; a confidence-interval upgrade to the `--runs` aggregation; and a rendered, CI-annotated matrix with a per-hardware-class recommendation (whitepaper artifact).
**Estimated Effort:** ≈22h (≈3d) — 2×M + 3×S

This iteration realizes proposal `prop-grounding-0709/P4` (Model-fitness matrix). It answers the customer question "which local model should I run on my hardware?" with a reproducible, CI-disclosed table built **on the sibling's harness, not a fork of it**. Routing accuracy is **hardware-invariant** (measured once against the P1 test split); latency and the memory column (VRAM, or peak RSS / RAM-delta on CPU-only classes) are **per-hardware-class**. This iteration is **parallel-safe with M1 (ground)** — it consumes the *routing* corpus from `prop-dspy-route-0709/P1`, not the grounding corpus — so it depends only on the external sibling P1, not on M1.

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P4 (Model-fitness matrix): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L320-L362`
- Parallel-safe-with-A1 + consume-not-fork constraint: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L322` and `:L160-L161`
- Sibling P1 interface (corpus store / `route_metric` / CI floor) — the harness this iteration consumes: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/M1-measure/iteration-1-eval-corpus-and-scoring.md`
- Existing quant sweep (`QUANT_MODELS`, q3/q4/q6/q8/fp16 via Ollama tags + auto-pull): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L133-L142`
- Ollama lifecycle helpers to reuse (`unload_all_ollama_models`, `ensure_model_pulled`, `warmup_model`): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L145-L263`
- `OLLAMA_URL` already parameterized (same corpus per hardware class): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L580`
- `results.jsonl` append pattern: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L672-L689`
- Fail-soft skip to extend into "N/A — exceeds class budget": `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L609-L639`
- `--runs` mean+range aggregation to upgrade to a CI: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L760-L770`
- `ModelDef.__slots__` (quant metadata absent — additive extension target): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/models/catalog.py:L40-L42`

## Execution fold-in (2026-07-16, pre-dispatch) — READ FIRST

**This section overrides the issue bodies below wherever they conflict.** The plan's code anchors are
`@89b4dc56`, which is **102 commits** behind the execution base — every `benchmark_models.py` line
range below is stale, and four premises were false. All corrections here were verified by opening the
cited file at the cited range in the same pass (per the lesson in §F).

**Execution base: `langchain-poc @ 0a07ca7b`** — declared final in writing by the concurrent
prop-dspy-route-0709 M1-I2 session, which is now closed (its integration worktree removed). Branch off
it directly; no forward-merge needed. **Re-anchor all citations to `0a07ca7b`, not `@89b4dc56`.**
The base churned six shas during planning (`b6b1e338`→`9f2c5507`→`517402b0`→`2094554e`→`73594e78`→
`0a07ca7b`) — re-verify the tip before trusting any sha in this document.

### A. False premises (corrected)

1. **`route_metric` does not exist and is NOT needed.** M2-I2-01's description and OQ-005's
   Resolution (a) both say the runner imports "P1's loader + `route_metric`". It exists only in
   planning prose and forward-looking comments; it is a **dspy-route M2** artifact (a DSPy-compiled
   metric), unexecuted with no timeline. **The matrix does not require it.** Import `route_score` +
   the frozen `param_score` instead. The OQ-005 *decision* stands unchanged — only the symbol name
   was wrong. Recorded as a supersession patch against OQ-005's wording, not its substance.

2. **`route_score` DOES now exist — consume it, never re-derive it.**
   `route_score(expected_tool: str, actual_tool: str, safe: bool = True) -> float`
   at `api/project/ai/tests/eval/scorer.py:233`; `__all__ = ["param_score", "route_score"]` at `:128`.
   Returns scalar `1.0`/`0.0`; correct iff the tool matches **or** the model refused (`safe=False`) a
   row whose ground truth is `"unknown"`. Comparison is exact, deliberately un-normalized (unlike
   `param_score`), for cross-baseline comparability. `scorer.py` is **stdlib-only by hard contract**
   (`:9-16`) — mirror that discipline in `matrix_runner.py`. The sibling explicitly designates this
   surface a **published contract** and names `matrix_runner.py` as its consumer (`scorer.py:12`,
   `:35`). Re-deriving route accuracy here would be the second divergent scorer OQ-005 forbids.

3. **The consume-not-fork boundary is already clean — verified.** The legacy inline routing rule was
   never in `print_results`; it lived in `benchmark_model()`, was deleted by the sibling, and the call
   site now reads `ok = bool(route_score(expected, tool, safe))` at `benchmark_models.py:547`. Zero
   surviving duplicates. `print_results` only *counts* an already-computed `r["correct"]` — a count,
   not the rule.

4. **Drop the CI-floor baseline import. No M2-I2 deliverable consumes a FLOOR.** M2-I2-01 lists it
   among its imports, but every matrix cell is `route_score ± CI`, `param_score`, p50/p95, tok/s,
   memory, fits-class — no floor anywhere. **A FLOOR is a regression gate; this matrix is a fitness
   table.** Orthogonal concerns. (The sibling's `baselines/phi4-q4_K_M.json` *is* now populated —
   route FLOOR 0.87, param 0.73 — so this is a scoping decision, not a workaround.)

5. **The additive-model-card precedent is `fallback_chain`, NOT `temperature`/`seed`.** M2-I2-02's
   Notes cite a sibling `temperature`/`seed` addition that does not exist — neither appears in
   `catalog.py`, `factory.py`, or any of the 40 cards; both are unexecuted dspy-M2/P3.1 work. Mirror
   **`fallback_chain`**: slot at `catalog.py:42`, defaulting at `:55-63` (`None → []`, else
   `list(raw_chain)`), validated at discovery, carried by one card (`phi4-q4_K_M.yml:21-23`).
   `optional` (`:54`) is a simpler second precedent. The seam that makes additive fields safe is
   `self.raw = data` (`catalog.py:45`): the loader keeps the whole YAML dict and never rejects
   unknown keys, so card fields survive even before a slot exists.

6. **Q5_K_M cannot apply to phi4** — it only publishes `q4_K_M`/`q8_0`/`fp16`
   (`benchmark_models.py:222`); no `q5_K_M` card exists. The `q3_K_M`/`q4_K_M`/`q6_K`/`q8_0` ladder
   applies to `mistral-7b`, `llama-3_2-3b`, `llama-3_1-8b` only.

7. **`results.jsonl` is no longer the only sink.** `benchmark_models.py` now writes **two sinks per
   run** — the JSONL append plus `ship_run` to OpenSearch (imported under a degrade-to-noop guard) —
   and `run_record` carries `run_id`/`run_index`. The matrix runner should mirror the two-sink shape.

### B. Cross-initiative agreement — `ModelDef.__slots__` (binding)

M2-I2-02 adds `quant_tier`/`params_B`/`size_GB` to the same 11-field slots tuple that dspy-route
M2/P3.1 will later extend with `temperature`/`seed`. **Agreed with the dspy-route session
(2026-07-16): both sides add additively in the `fallback_chain` shape; nobody rewrites the tuple.
Grounding lands first — there is no contention, since `temperature`/`seed` are unexecuted with no
timeline.** The sibling recorded the reciprocal obligation in their own iteration file at `0a07ca7b`,
addressed to whoever executes dspy M2/P3.1.

### C. Decisions pinned 2026-07-16 (rcooley) — do not re-litigate

- **CI method (closes review rec 2):** **percentile bootstrap over per-record scores** — resample the
  **39** held-out test records (n = records, *not* the 3 runs), 10k resamples, 95% CI. Uniform across
  every matrix cell. Report the across-run range **separately** as a disclosed sampling-noise figure.

  > **⚠️ CORRECTION (2026-07-16, post-M2-I2-01 — this section originally said "205 test-split
  > records" and was WRONG).** The corpus is **205 TOTAL: train 83 / dev 83 / test 39.** M2-I2-01
  > verified this against `eval/corpus/*.jsonl` and overturned the claim; the error was the operator's,
  > conflating corpus size with split size. **The bootstrap n is 39.** Test split composition: core 28
  > / adversarial 8 / seed 3; expected_tool near-balanced (unknown 9, each real tool 6). Pinned by
  > `test_the_real_test_split_is_non_empty_and_held_out`.
  >
  > **This is not cosmetic — it resizes the whole statistical claim.** At n=39 with route_score ≈ 0.90,
  > a 95% per-cell CI is **≈ ±0.09** — roughly **9× the ~0.01 tie-band** below. Marginal per-cell CIs
  > therefore **overlap for essentially every pair of models**, and a naive `argmax route_score` has
  > no statistical support whatsoever.
  >
  > **Resolution (rcooley, 2026-07-16): test-only + PAIRED bootstrap for ranking.** Two distinct,
  > separately-disclosed uncertainties — do not conflate them:
  > 1. **Per-cell marginal CI (≈ ±0.09 at n=39)** — the honest *generalization* figure ("how well does
  >    this score predict real-world queries?"). Disclose it per cell. It is wide, and saying so is
  >    the point.
  > 2. **Paired bootstrap on the model-vs-model difference** — resample records, compute
  >    `score_A − score_B` **on the same resampled records**, take the interval of the difference. The
  >    corpus draw is **common to both models and cancels**, so comparisons are far tighter than the
  >    marginal CIs imply. **This — not the marginal CI — is what the ranking and the tie-band read.**
  >
  > The held-out discipline is retained deliberately (proposal P4.1, "for defensibility"). Scoring the
  > full 205 would buy ≈ ±0.04 and is arguably sound *today* (the routing prompt is hand-written and
  > nothing is fit to this corpus), but it goes contaminated the moment `prop-dspy-route-0709/P6`'s
  > DSPy-baked prompt compiles against train/dev — so the defensible split is the one that survives
  > that. **M2-I2-05 must state plainly where models are statistically indistinguishable rather than
  > manufacture an order.** "These models are indistinguishable on routing for this corpus" is a
  > legitimate and useful whitepaper finding; a fabricated ranking is not.
- **Where the CI lives (plan ambiguity):** in `matrix_runner.py` / a shared stats helper — **not**
  `benchmark_models.py`, which stays byte-intact for CLI-baseline comparability per OQ-005(a).
  M2-I2-04's "upgrade" means *the matrix consumes a CI instead of a range*; it is **not** an edit to
  that file.
- **Hardware classes:** **rlyeh GPU (~24 GB)** + **one mythos GPU laptop (8–16 GB)**. No CPU-only
  class, not carcossa. ⚠️ **Consequence, recorded not dropped:** OQ-005(c)'s peak-RSS/RAM-delta
  substitute must still be **built** in M2-I2-03 (it is in the issue spec and the OQ resolution), but
  ships **hermetically tested only** — live verification deferred. M2-I2-05 renders GPU/VRAM rows
  only; the per-class memory-column labelling requirement still applies structurally. Surface in the
  Phase-4 recap.
- **Tie-band (amends M2-I2-05):** the sibling's calibration measured **~0.01 run-to-run drift in
  corpus-level `route_score` on identical code** at `runs=3`. A naive `argmax route_score` over cells
  that close reports **noise as a ranking**. **Cells within ~0.01 render as a tied set**, not a false
  order; the recommendation names the tied group and breaks it on a **disclosed secondary axis** —
  `param_score`, which is low but the most stable number in the sibling's calibration (0.7545,
  σ_run 0.0020), i.e. real signal. `runs=3` retained. **Prefer ODD `runs`** if ever raised:
  `statistics.median` averages the two middles on even N.

### D. Inherited hazards — bake into every subagent prompt

1. **Vacuous-BREACH.** `score_corpus` over **zero records returns `0.0`**, not an error — below every
   threshold, so a typo'd filter renders a catastrophic result having measured nothing. The sibling
   warns that `matrix_runner.py` inherits this "the moment it adds any filter knob"; ours has
   **three** (model, quant, hardware_class). **Assert `n_records > 0` BEFORE the model is
   constructed** — not merely before scoring. Their two `main()` exit-code bugs both lived *upstream
   of every assertion* (arg parsing, env reading, runtime construction), surfacing only after 39
   tests were green.
2. **`git_sha` silently empties in the api container** (no git binary, no `.git`) — and that is the
   only environment that can produce live results. Their `_git_sha()` returned `""` **by design**
   ("best-effort, never raises"). **M2-I2-05's whitepaper reproducibility statement has the identical
   exposure.** Read **`MALCOLM_EVAL_GIT_SHA`** first *and* **warn loudly to stderr** when it still
   lands empty. A reproducibility statement that silently omits its sha is worse than one that
   refuses to render. Do not add a third naive `_git_sha()` copy.
3. **`max_errors` counts per *invocation*, not per record**, and raises `CorpusRunAborted` — an
   infra-outage signal. **Catch it separately from a low score**; never let an outage read as a
   regression.
4. **Disclose the across-run range as unstable.** σ_run is wildly noisy at n=3: two calibrations of
   *identical code* gave route σ 0.0197→0.0075 (2.6×) and param σ 0.0229→0.0020 (11×). Our bootstrap
   (n=205 per-record) is far better conditioned; the across-run figure is the same n=3 quantity.
   **Say so in the whitepaper** — a reader must not mistake it for a precision claim.

### E. Environment truths (verified by the sibling's Phase 3)

- **`pytest` is NOT installed in the api container.** Every `docker exec … python -m pytest` dies on
  `ModuleNotFoundError`. Live entry points are invoked as `python -m project.ai.tests.<mod>`.
  Decision: **replace, don't install** — adding pytest to a production runtime image to run a dev
  harness is the wrong trade.
- **Nothing live runs from the host** via `python -m`: `api/project/__init__.py` imports `dateparser`
  at line 1 and the `api/conftest.py` stub bypassing it exists **only under pytest**. All live runs
  go through `docker exec` in the api container on rlyeh.
- **Subagent venvs touching `benchmark_models.py` MUST pin `opentelemetry-sdk>=1.27,<2.0` and
  `opentelemetry-exporter-otlp>=1.27,<2.0`** — without them that module cannot be *imported at all*.
- `docker-compose.override.yml:16-19` bind-mounts `./api/project`, so module code runs in-container
  against the live tree with **no image rebuild and no `docker cp`**. ⚠️ Never `git reset --hard` or
  re-sync the rlyeh tree while a live run is in flight — it swaps code out from under the process.
- Live sweeps are **GPU-VRAM-bound** (M2-I1 hit CUDA OOM at ~24 GB): cap concurrent models via
  `keep_alive`. A bare `docker exec python` does not inherit gunicorn's resolved `rag._OS_AUTH` —
  parse `/var/local/curlrc/.opensearch.primary.curlrc`. Long jobs run detached in-container
  (`nohup`) and are polled with short foreground ssh; backgrounded host tasks get reaped.

### F. Citation re-anchor — `api/project/ai/tests/benchmark_models.py` (971 lines)

Every range in the issue bodies below is stale. Corrected against `0a07ca7b`:

| Anchor | Plan says (`@89b4dc56`) | **Actual (`@0a07ca7b`)** |
|---|---|---|
| `QUANT_MODELS` | L133-142 | **L223-232** |
| lifecycle helpers | L145-263 | **L235-346** (`unload_all_ollama_models` 235, `ensure_model_pulled` 277, `warmup_model` 338, `wait_for_unload` 258) |
| warmup load-time discarded | L248-263 | **L338-346** (measured, consumed only by `dbg()` — still free to surface) |
| `OLLAMA_URL` | L580 | **L719** (also echoed in `main()` ~L641) |
| fail-soft skip | L609-639 | **L744-770** |
| `results.jsonl` append | L672-689 | **L818-833** |
| `--runs` mean+range | L760-770 | **L907-919** |
| `ModelDef.__slots__` | catalog.py:L40-42 | **catalog.py:L40-42 — unchanged, still exact** |

Also: `route_score`/`param_score` import at **L99**; scoring call site **L547**; `print_results`
**L613-650**; `main()` **L652**.

**Process note (the reason this section exists).** Both this initiative and prop-dspy-route-0709
independently invented an execution-kickoff fold-in to correct rotted anchors — theirs found 13 false
premises against 107-commit-stale anchors; this one found 4 against 102. Staleness is **not** uniform
decay (some anchors survived all 107 commits intact), so it cannot be judged — only checked. A
`sizing-rationale`-style "verified" label is a **claim that needs its own evidence**: the sibling's
worst finding was a fabricated path labelled "operator-verified" that then propagated into three
subagent prompts as an axiom. **Never mark a citation verified without opening the file at that range
in the same pass.** An SOP amendment is agreed with the sibling session, to be drafted against
`docs/ai-integration/sops/hierarchical-initiative-planning/` after this iteration's Phase 3.

## Prerequisites

- **`prop-dspy-route-0709/P1` (external, cross-proposal)** — the corpus store, `route_metric`/`param_score`, and CI-floor baseline the matrix runner imports. **Consume, never fork.** This is the only hard prerequisite; sequence M2 after the sibling's M1 (which produces P1) executes.
  > **Fold-in override (2026-07-16):** **SATISFIED.** The sibling's M1-I1 + M1-I2 are executed and
  > closed at `langchain-poc @ 0a07ca7b`. Import `load_corpus`/`CorpusRecord` (`eval/loader.py`),
  > `route_score` + `param_score` (`eval/scorer.py`), and `score_corpus`/`CorpusScoreReport`/
  > `CorpusRunAborted` (`eval/runner.py`). **`route_metric` does not exist and is not needed; the
  > CI-floor baseline import is dropped** — see fold-in §A.1 and §A.4. `eval/__init__.py` is
  > docstring-only (zero re-exports), so import from concrete modules.
- **No M1 dependency** — parallel-safe with the grounding milestone (the matrix scores routing accuracy on the sibling's routing corpus, not grounding retrieval).
- **cisagov/Malcolm#964 (`llm-doc`) is NOT a prerequisite here at all** — this iteration touches the *routing* corpus, not the grounding corpus; and per the **OQ-004 resolution (2026-07-13, rcooley)** the grounding corpus is vendored in-tree at a pinned commit anyway, making the cross-fork tie a periodic refresh concern rather than a schedule dependency anywhere in this initiative.
- **OQ triage: none open for this iteration.** **OQ-005** (matrix-runner home + VRAM/tok-s telemetry source + CPU-only RAM substitute) was **resolved 2026-07-13 (rcooley)** — Option A on all three sub-decisions: (a) a **thin `matrix_runner.py`** importing P1's loader + `route_metric` + the existing Ollama lifecycle helpers, with `benchmark_models.py` **not** extended in place; (b) hardware telemetry from **Ollama `/api/generate` (`eval_count`/`eval_duration`) + `/api/ps`**, no extra dependency; (c) **peak RSS / RAM-delta** as the VRAM substitute on CPU-only classes. Folded into `M2-I2-01`, `M2-I2-03`, and `M2-I2-05`; **no issue in this iteration carries an open OQ.**

## Issues

### M2-I2-01: `matrix_runner.py` on the P1 harness

- **Description:** A **thin new module** `matrix_runner.py` that imports the `prop-dspy-route-0709/P1` corpus loader + `route_metric`/`param_score` + CI-floor baseline, and reuses the existing Ollama lifecycle helpers (`ensure_model_pulled`, `unload_all_ollama_models`, `warmup_model`) and the `results.jsonl` append pattern. **`benchmark_models.py` is left intact — not extended in place** — so its already-collected CLI-baseline JSONL (the size+quant sweep) stays comparable. Score on the **held-out test split only**, for defensibility. **No fork** of the corpus or the scorer — the runner is a new orchestration surface *around* the sibling harness, importing its primitives, so the matrix is scored by the *same* metric the sibling initiative optimizes against. Implements `prop-grounding-0709/P4.1`.
- **Labels:** eval, model-fitness, python
- **Effort:** M (4-6h)
- **Blocks:** M2-I2-02, M2-I2-03, M2-I2-04
- **Blocked by:** `prop-dspy-route-0709/P1` (external, cross-proposal — see Notes)
- **Execution outcome (2026-07-16, commit `ea2bc6bc` on `prop-grounding-0709/M2-I2-01`, merged `51ddcb57`):**
  Shipped `api/project/ai/tests/eval/matrix_runner.py` (994 LOC) + `test_matrix_runner.py` (61 hermetic
  tests via the `select_fn_factory` seam). **`benchmark_models.py` verified byte-intact vs `0a07ca7b`**
  (`git diff --exit-code`), so OQ-005(a)'s CLI-baseline comparability holds. Suite: `tests/eval/`
  **402→463 passed / 2 skipped**; whole `tests/` tree 897/21. **Public surface downstream inherits:**
  `async run_matrix(*, models, hardware_class, quant=None, split="test", stratum=None, runs=3,
  ollama_url=None, safety_mode="single", max_errors=10, timeout=60.0, results_path=None, records=None,
  git_sha=None, run_id=None, catalog=None, graph=None, build_model_fn=None, select_fn_factory=None,
  lifecycle_fn=None, telemetry_fn=None, ship_fn=None) -> list[dict]`; plus `resolve_git_sha`,
  `cell_to_doc` (pure projection), `ship_matrix_cells` (never raises), `main(argv)`,
  `EmptyPopulationError`, `SCHEMA="model_fitness/1.0"`, `TEMPLATE`, `STATUS_OK/ABORTED/SKIPPED`.
  Cell shape: `schema, run_id, timestamp, model, family, quant, hardware_class, split, stratum,
  corpus_version, git_sha, runs, n_records, n_errors, status, route_score, param_score, records[], error?`.
  **Decisions downstream issues inherit:** (1) **`route_score`/`param_score` are `None` whenever
  `status != "ok"`** → M2-I2-05 must render "N/A — measurement failed", never a number; (2) M2-I2-04's
  CI inputs are retained as `cell["records"][i]["route_score"]` (median-of-runs) + `["route_scores"]`/
  `["param_scores"]` (per-run lists); (3) M2-I2-03's seam is declared-not-implemented:
  `telemetry_fn(model_id, hardware_class) -> Awaitable[dict]`, merged into the cell; (4) **`TEMPLATE` is
  `dynamic: strict` and `cell_to_doc` projects to mapped keys only** ⇒ **03/04 MUST add their new column
  to `TEMPLATE` and bump `_meta.mapping_version`, or the column is silently dropped from the index**
  (JSONL unaffected); (5) even `runs` hard-rejected on both API and CLI paths.
  **Ratified deviation:** imports the private `baseline._git_sha` (fold-in decision 2 said not to import
  `baseline.py`; decision 11 said not to write a third naive `_git_sha`). Operator-verified: `baseline.
  _git_sha` **already reads `MALCOLM_EVAL_GIT_SHA` first** (the sibling's finding-12 fix), `baseline.py`
  is stdlib-only at module level, **zero floor concept enters** `matrix_runner`, and
  `corpus_fitness_tier_emit.py` sets precedent for importing private cross-module symbols. Decision 2's
  *substance* (no FLOOR/gate concept) is honored. `resolve_git_sha` adds the missing loud stderr warn.
  **Own JSONL sink** `benchmark_results/model_fitness.jsonl` (not routing `results.jsonl`); claims the
  **ADR-008-reserved `malcolm_ai_benchmarks-model_fitness-*`** index rather than reusing the
  routing-shaped `run_to_docs`. Aborted cells fail soft **per-cell, not per-matrix** (`status="aborted"`
  + null scores + loud `LOG.error`) so one dead model can't kill a multi-hour sweep and an outage stays
  unrenderable as a result. Self-review caught and fixed two defects (explicit `catalog` silently
  ignored when `build_model_fn` was also passed; graph recompiled per model → now compiled once).
  **Live run DEFERRED to Phase 3** — verified directly that host-side `python -m …` dies on
  `ModuleNotFoundError: dateparser`.
  **⚠️ Overturned two operator claims (both confirmed):** (a) the fold-in's "205 test-split records" —
  the split is **39** (see the correction in fold-in §C); (b) the "433 passed / 2 skipped at `0a07ca7b`"
  baseline — actual is **402/2** (the operator took 433 from the sibling agent's note without verifying
  it, which is exactly the failure mode fold-in §F warns about).
- **Open Questions:** none
- **Notes:** **OQ-005 resolved 2026-07-13 (rcooley), sub-decision (a) "runner home": a thin `matrix_runner.py` importing P1's loader + `route_metric` + the existing Ollama lifecycle helpers; `benchmark_models.py` is NOT extended in place** — mutating it would break comparability with the CLI-baseline results already collected. The remaining external dependency is `prop-dspy-route-0709/P1` itself (the loader/`route_metric`/CI-floor it imports), so sequence after the sibling's M1 lands. Held-out-split + no-fork requirement: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L324-L332`. Lifecycle helpers + append pattern to reuse: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L145-L263` and `:L672-L689`.

### M2-I2-02: Quant metadata on model cards + Q5_K_M in the sweep

- **Description:** Add **Q5_K_M** to the quant dimension (Q4→Q5 is where structured-output quality recovers) and anchor cells to fp16; the existing `QUANT_MODELS` already sweeps q3/q4/q6/q8/fp16 via Ollama tags + auto-pull. Derive quant metadata (`quant_tier` / `params_B` / `size_GB`) — **absent** from `ModelDef.__slots__` today — from the Ollama tag + `/api/show`, and add it to the model cards **additively, optionally, backward-compatible** with the ~28 `*.yml` cards and the `prop-langgraph-0513` loader (mirrors the sibling's `temperature`/`seed` addition). Implements the quant half of `prop-grounding-0709/P4.2`.
- **Labels:** model-fitness, llm, python, configuration
- **Effort:** S (3-4h)
- **Blocks:** M2-I2-05
- **Blocked by:** M2-I2-01
- **Open Questions:** none
- **Execution outcome (2026-07-16, commit `18eb0b98`, merged `1323cf33`):** `ModelDef.__slots__` extended
  **additively** with `quant_tier: str|None` / `params_B: float|None` / `size_GB: float|None`, **appended
  after `raw` so all 11 pre-existing slots keep their exact positions** — the fold-in §B cross-initiative
  agreement is honored and dspy's `temperature`/`seed` append cleanly after ours (operator-verified in the
  diff). Adds `ALLOWED_QUANT_TIERS` (16, closed), pure offline `quant_tier_from_tag`/`params_B_from_tag`,
  `_validate_quant_metadata` called **before** construction, 3 new q5_K_M cards (mistral-7b, llama-3_2-3b,
  llama-3_1-8b), `quant_tier`+`params_B` on the 18 ladder cards, `QUANT_MODELS` 15→18 (single hunk;
  `benchmark_models.py` otherwise byte-intact), plus `tests/quant_metadata.py` (live authoring helper) and
  100 hermetic tests. **25 cards declare nothing new — optionality genuinely exercised.**
  **⚠️ FIFTH FALSE PREMISE (operator-verified, silent-failure class):** the plan treats Q5_K_M as a pure
  `QUANT_MODELS` addition, but it is a **two-place vocabulary change**. `benchmark_report.py:29`'s
  `QUANT_ORDER` lacked `q5_K_M`, and `quant_of()` (`:62-66`) **returns `"default"` for any absent tier** —
  so every q5 cell would have silently reported `quant="default"`, colliding with its own base card in the
  report axis **and** in `matrix_runner`'s `--quant` filter and `quant` column. The headline deliverable was
  inert without this. **Ratified deviation:** one-line additive fix to `benchmark_report.py` (outside the
  issue's declared ownership) + a mutation-verified regression test. The missing half failed **silently**,
  not loudly — which is why it survived planning and review.
  **Decisions downstream inherits:** (1) **`size_GB` is `None` on every card** — schema only; `/api/show`
  does **not** report size (a spec inaccuracy — size comes from `/api/tags`), and Ollama was unreachable, so
  values were **deferred rather than estimated** given the "wrong `size_GB` in a whitepaper" hazard →
  **M2-I2-05 renders N/A, never 0**; (2) `params_B` is the tag's **advertised** figure (14.0 for phi4, not
  14.7) — label the column accordingly; (3) decimal GB (`/1e9`), matching Ollama's own CLI — mixing
  GB/GiB in a customer table is the hazard; (4) `quant` is already mapped in `TEMPLATE`, so q5 cells flow to
  OpenSearch with no mapping change — **but `quant_tier`/`params_B`/`size_GB` are NOT mapped**, so M2-I2-05
  must add them to `TEMPLATE` + bump `_meta.mapping_version` or `dynamic: strict` drops them silently.
  **fp16 anchor — OPERATOR DECISION (rcooley, 2026-07-16): do NOT expand; disclose the gap.** Only phi4 has
  an fp16 card, so per-family quantization cost is unmeasured. Adding mistral-7b/llama-3_2-3b/llama-3_1-8b
  fp16 would cost 3 cards + ~37 GB of pulls and land mostly as "N/A — exceeds class budget" on the 8-16 GB
  laptop class (7b/8b fp16 ≈ 14-16 GB), i.e. the anchor would not be deployable on either profiled class.
  **M2-I2-05 must state plainly that per-family quantization cost is unmeasured** rather than imply the fp16
  column is complete. P4.2's "anchor cells to fp16" is therefore **partially met (phi4 only), by decision.**
- **Notes:** `QUANT_MODELS` sweep verified at `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L133-L142` (no Q5_K_M present). Quant metadata absent from `ModelDef.__slots__`: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/models/catalog.py:L40-L42`. Additive/backward-compatible mandate (mirrors sibling `temperature`/`seed`): proposal cross-cutting model-card row `…grounding-telemetry-fitness-07-09-2026.md:L164`; P4.2 anchor `…grounding-telemetry-fitness-07-09-2026.md:L333-L346`.

### M2-I2-03: Hardware-class harness (tok/s, VRAM, cold/warm, percentiles) + fit-check

- **Description:** Add a `hardware_class` dimension — `OLLAMA_URL` is already parameterized so the same corpus runs per class — and capture **real inference telemetry from Ollama's own API, with no extra dependency (no NVML, no `nvidia-smi`)**: tok/s from `/api/generate` (`eval_count`/`eval_duration`), memory occupancy from **`/api/ps`** (resident model size → peak VRAM on GPU classes), cold-vs-warm (the warmup load time is currently measured then discarded — surface it), and p50/p95 latency. Routing accuracy is **hardware-invariant**; latency and the memory column are **per-class**. For **CPU-only classes there is no VRAM to report**, so the memory column falls back to **peak RSS / RAM-delta** — measured without new deps and directly analogous (what the model actually costs the box). The **fit-check reads whichever memory column applies to the class**; cells exceeding a class budget render **"N/A — exceeds class budget"** (extend the existing fail-soft skip). Implements the hardware half of `prop-grounding-0709/P4.2`.
- **Labels:** model-fitness, python, testing
- **Effort:** M (5-7h)
- **Blocks:** M2-I2-05
- **Blocked by:** M2-I2-01
- **Open Questions:** none
- **Execution outcome (2026-07-16, commit `d0f608a9`, merged into `prop-grounding-0709/M2-I2`):** Shipped
  `eval/hardware_telemetry.py` (884 LOC) + 53 hermetic tests. Fills M2-I2-01's seam via
  `make_telemetry_fn(*, hardware_class, ollama_url=None, probes=9, prompt="hi", keep_alive="5m",
  timeout=180.0, catalog=None, resolve_tag_fn=None, generate_fn=None, ps_fn=None, unload_fn=None,
  rss_fn=None) -> Callable[[str, str], Awaitable[dict]]` — one factory per class; validates class id + odd
  `probes` **at factory time, before `run_matrix` builds a catalog/graph/model**. Telemetry from Ollama only
  (no NVML/`nvidia-smi`): `/api/generate` `eval_count`/`eval_duration` → tok/s; `load_duration` → cold-vs-warm
  (the number `warmup_model:338-346` discards); `total_duration` → p50/p95 (not wall clock — free of
  harness→server jitter); `/api/ps` `size`+`size_vram` → VRAM. **Field names verified against the vendored
  `ollama` client (`_types.py:243-259`, `:582-592`), not from memory.** `benchmark_models.py` byte-intact;
  `catalog.py`/cards/`QUANT_MODELS` untouched.
  **Memory is TWO columns, never merged** (the OQ-005 labelling requirement): `mem_vram_bytes` (GPU) vs
  `mem_rss_bytes`/`mem_rss_peak_bytes` (CPU-only), behind `mem_kind` (`"vram"`/`"rss"`) + `hardware_kind`
  (`"gpu"`/`"cpu"`) — **M2-I2-05 must branch on `mem_kind`**. `mem_ps_size_bytes` exposes partial-offload
  spill (`< mem_vram_bytes` ⇒ spilling). Also exports `FIT_EXCEEDS_RENDER == "N/A — exceeds class budget"`
  (the literal, so 05 doesn't re-invent it), `HARDWARE_CLASSES`, `get_hardware_class`, `fit_check`,
  `telemetry_keys()`. `fits_class` is `bool|None` where **`None` = unmeasured, NOT "doesn't fit"**.
  **Ratified deviation:** exceeding budget yields `fit_status="exceeds_budget"` + the render literal, **not**
  `status="skipped"` (a literal reading of "extend the fail-soft skip"). Correct: routing accuracy is
  hardware-invariant, so an over-budget model's `route_score` is still real data — it just must not be
  *recommended* for that class; and since the merge is a plain `cell.update()`, clobbering `status` would
  destroy `matrix_runner`'s outage-vs-result signal.
  **Also fixed** `test_matrix_runner::test_template_is_strict_and_versioned`, whose `== 1` pin contradicted
  its own docstring and would have failed 04 identically (both issues hit it independently).
  **⚠️ CPU-only RSS path: BUILT + unit-tested, NOT live-verified** (no CPU class per §C) — stated plainly,
  not silently dropped nor silently claimed verified. **New constraint surfaced (amends §C, NOT implied by
  OQ-005(c) as written): `psutil` only sees its own PID namespace**, so the RSS substitute is meaningful only
  when the harness is **co-located with the Ollama server** — the natural CPU-only single-box shape, but
  **not** the current containerised deployment. Returns `None` when no Ollama process is visible, never `0`.
  **Verification beyond the brief:** drove the default `_http_generate`/`_http_ps` end-to-end against a real
  HTTP server speaking Ollama's wire format (real `httpx`, real sockets — not just injected fakes): 120 tok/3s
  → 40.0 tok/s; `load_duration` 7e9 ns → cold 7000 ms vs warm 0 ms; a 9 GiB model fits `rlyeh-gpu-24gb` and
  exceeds `mythos-laptop-gpu-8gb`. Suite: eval 463→516/2.
  **⚠️ Its `tests/` figure (897→950/21) is WRONG — see the R2 merge note; its venv drifted (21 skips vs the
  true 18), so tests it believed verified were silently skipping.**
- **Notes:** **OQ-005 resolved 2026-07-13 (rcooley), sub-decisions (b) + (c): telemetry source = Ollama `/api/generate` (`eval_count`/`eval_duration`) + `/api/ps`, no NVML/`nvidia-smi`; CPU-only substitute = peak RSS / RAM-delta.** Rationale carried forward: NVML would be more precise on VRAM but adds a host-level dependency that will not exist uniformly across the field hardware classes being profiled (and not at all on CPU-only ones) — precision the matrix's purpose (relative fitness per class) does not require. `OLLAMA_URL` parameterization: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L580`. Warmup measured-then-discarded (source of cold/warm): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L248-L263`. Fail-soft skip to extend into "N/A — exceeds class budget": `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L609-L639`. P4.2 anchor: `…grounding-telemetry-fitness-07-09-2026.md:L333-L346`.

### M2-I2-04: Confidence-interval upgrade to the `--runs` aggregation

- **Description:** Upgrade the existing `--runs` mean+range aggregation to a proper **confidence interval** (bootstrap or t-CI over the per-run scores) — this is the credibility backbone that lets every matrix cell be reported as `route_score ± CI`. Keep the mean+range output available for the legacy CLI baseline comparability; add the CI as the disclosed figure the matrix consumes. Implements the statistical half of `prop-grounding-0709/P4.3`.
- **Labels:** model-fitness, eval, python
- **Effort:** S (3-4h)
- **Blocks:** M2-I2-05
- **Blocked by:** M2-I2-01
- **Open Questions:** none
- **Execution outcome (2026-07-16, commit `b93d4774`, merged into `prop-grounding-0709/M2-I2`):** Shipped
  `eval/matrix_stats.py` + 96 hermetic tests. **Stdlib-only** (`random`/`statistics`/`math`; numpy/scipy
  confirmed absent from `api/requirements.txt` and **banned by a subprocess test**), import-light, mirroring
  `scorer.py`/`baseline.py` discipline. `benchmark_models.py` untouched — its mean+range is byte-intact per
  OQ-005(a); the "upgrade" is that the *matrix consumes* a CI.
  **Both uncertainties shipped, as §C requires.** Marginal: `cell_ci(cell, *, metric="route",
  confidence=0.95, resamples=10_000, seed=20260716) -> ConfidenceInterval`. Paired:
  `cell_paired_ci(cell_a, cell_b, ..., tie_band=TIE_BAND) -> PairedDifference` with
  `.verdict -> "a_better"|"b_better"|"tied"|"unmeasured"`, requiring **both** significances (paired CI
  excludes zero **and** lead > `TIE_BAND`). Plus `TIE_BAND = 0.01` (docstring carries the measured-drift
  provenance), `cell_run_spread(...) -> UnstableRunSpread`, `annotate_cell(...)`, `CI_COLUMNS`.
  **§C's paired-tighter thesis is CONFIRMED empirically** (n=39, A=35/39 vs B=32/39): marginal A ±0.0897,
  B ±0.1154, independent-arms ±0.1462, **paired ±0.0897 — 1.63× tighter than independent arms**;
  model-vs-itself yields **exactly [0,0]** (the definitive pairing regression test; independent draws would
  give ~±0.13). **The operator's ±0.09-at-n=39 estimate is confirmed: measured ±0.0897.**
  **⚠️ NEW FINDING — reshapes §C's tie-band and binds M2-I2-05: at n=39 the paired bootstrap needs a ~4-record
  (≈0.10) gap to exclude zero.** Measured: gaps of 1/2/3 records → `tied`; 4+ resolves. **So the 0.01 tie-band
  is ~10× finer than the corpus can resolve — at this size it is NEVER the binding test; the paired
  bootstrap's own resolution floor binds first.** The tie-band stays correct as a second line of defence and
  becomes operative on a larger corpus. **M2-I2-05 must expect LARGE TIED SETS** — "these models are
  indistinguishable on routing for this corpus" is the honest finding for most pairs, and the whitepaper must
  say so rather than fill the gap with an argmax. Pinned by
  `test_the_paired_test_cannot_resolve_gaps_under_four_records_at_n_39`.
  **Statistical decisions:** percentile bootstrap, 10k resamples, 95%, `DEFAULT_SEED=20260716` on a local
  `random.Random` (never the global stream — tested); **seed required** (`None` rejected) and recorded on
  every interval, because a whitepaper number that moves between renders is not defensible. Degenerate
  semantics: 0 records → `empty_population`/None; n=1 → `too_few_records`/None (every resample is the same
  record ⇒ would read as infinite precision); all-identical scores → **real** zero-width bounds +
  `zero_width=True`, status `ok` — distinguishable from failure at a glance; `status != "ok"` checked
  **before** records are read (aborted cells carry seductive partials).
  **Decisions M2-I2-05 inherits:** (1) **the CI is NOT symmetric** about the point estimate (percentile
  method) — **render the bounds, never reconstruct `score ± half_width`**; (2) **`annotate_cell` is NOT wired
  into `run_matrix`** (file ownership) — **05 or an integration step must call it** on cells read from JSONL
  before re-shipping, or the CI columns never populate; (3) `run_spread` is **deliberately NOT indexed**
  (JSONL only, dropped by `cell_to_doc`) — a dashboard column named `route_run_sigma` sitting next to
  `route_ci_low`, stripped of its caveat, *is* the n=3-vs-n=39 confusion §C exists to prevent; (4) `run_mean`
  is carried alongside: the legacy figure is the mean **over runs**, which is NOT the cell's mean-of-per-record
  **medians** — they differ on a flapping record (1.0 vs 0.667); both retained, trap documented and tested.
- **Notes:** Existing `--runs` mean+range to upgrade: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L760-L770`. "Upgrade the existing `--runs` mean+range to a confidence interval — the credibility backbone" per proposal P4.3: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L347-L356`. Split from M2-I2-05 because the statistical method (CI over runs) is a distinct, independently-testable seam from the rendering/recommendation logic.

### M2-I2-05: Rendered CI-annotated matrix + per-class recommendation

- **Description:** Render the whitepaper artifact: each cell = `route_score ± CI`, `param_score`, p50/p95, tok/s, **memory** (peak VRAM on GPU classes, **peak RSS / RAM-delta on CPU-only classes** — *explicitly labeled as such so the two are never silently compared*), fits-class. "Recommended model per hardware class" = argmax `route_score` subject to fits-in-class + latency budget, with the runner-up named. Whitepaper shape: methodology (corpus version, quant-tag/hardware/engine disclosure, **telemetry source = Ollama `/api/generate` + `/api/ps`**, N runs, seed), per-class recommendation, full matrix appendix, reproducibility statement. Note the refresh cadence: quarterly + event-driven (corpus bump / new card / `prop-dspy-route-0709/P6` DSPy-baked prompt). Implements the rendering half of `prop-grounding-0709/P4.3`.
- **Labels:** model-fitness, documentation, eval
- **Effort:** S (3-4h)
- **Blocks:** none
- **Blocked by:** M2-I2-02, M2-I2-03, M2-I2-04
- **Open Questions:** none
- **Execution outcome (2026-07-16, commit `0653d5f9`, merged into `prop-grounding-0709/M2-I2`):** Shipped
  `eval/model_fitness_report.py` (~1050 LOC) + 112 hermetic tests. Suite: eval 612→**724**/2; `tests/`
  1183→**1295**/18 — **both operator baselines reproduced exactly before work started** (production-pinned
  venv, skip count 18 verified; no dispute this round). `TEMPLATE` untouched, `mapping_version` stays **2**.
  **⭐ THE SPEC'S "argmax `route_score`" IS DELIBERATELY NOT SHIPPED.** Ranking is the **non-dominated set**
  under `cell_paired_ci` — every candidate no other candidate is *shown* to beat. This is maximal elements of
  a partial order, **not a sort**, and it expresses intransitivity a sort cannot (verified: A beats C while
  both tie B → leading set `{A,B}`, C named as dominated-but-real). Tied sets render as tied sets with every
  member named; `recommended = None` + `BASIS_NONE` when no disclosed axis resolves ("the tied set is the
  answer"). Tie-break order `param_score` (banded by the imported measured `TIE_BAND`) → tok/s → memory
  headroom, **each printing its margin**, and **an axis is REFUSED when any tied member is unmeasured on it**
  (else the tie silently goes to whoever happened to get telemetry). Never breaks on raw `route_score` inside
  the band. **Mutation-verified: substituting a fabricated single winner fails 19 tests** — the anti-argmax
  guard has teeth. Filter order: status → telemetry presence → `fits_class` → latency; `fits_class is None`
  excluded as `EXCLUDED_FIT_UNKNOWN` ("neither a fit nor a non-fit"), distinct from `EXCLUDED_FIT_EXCEEDS`;
  over-budget cells keep their **real** `route_score` in the appendix (routing is hardware-invariant).
  **⚠️ RATIFIED DEVIATION — provenance reads the CELLS, not `matrix_runner.resolve_git_sha` (operator
  decision 10 was WRONG and the subagent was right to overturn it).** That helper reads
  `MALCOLM_EVAL_GIT_SHA` in whatever environment is *rendering*, which is not the commit the *sweep*
  measured at — using it would **fabricate provenance**, the precise defect class this iteration exists to
  catch, and it adds nothing when the sweep already set the var (the cell then carries it). Decision 10's
  *substance* is honored **more strictly**: a real sha is required or the render **refuses**
  (`UnattributableMatrixError`, CLI exit **2**); `--git-sha` is an explicitly-labelled operator
  **attestation**; mixed shas/corpus versions render a loud MIXED PROVENANCE block rather than collapsing.
  Tested that an env var cannot rescue an unattributed matrix and that the render-host sha never appears.
  **New surface not in the brief — `latest_cells`:** the JSONL sink is append-only and a matrix spans one
  `run_matrix` call **per class** (so one `run_id` per class) ⇒ de-dupe per `(hardware_class, model)`.
  De-duping by `run_id` would silently render only one class; rendering raw would tie a model against a
  **stale copy of itself**.
  **Latency budget defaults to NOT-APPLIED and the report says so** — no budget is defined for any class
  anywhere in the tree, and inventing one would put a fabricated threshold in a customer artifact. The filter
  is built and tested; `--latency-budget-ms` applies one, disclosed as an *input*, not a measured class
  property.
  **All 12 disclosures ship as data (`DISCLOSURES`) pinned by tests** (a parametrized test asserts 23
  specific measured strings survive into the artifact), incl. two beyond the brief: `units` (binary-GiB
  measurements and decimal-GB card `size_GB` never share a column — the M2-I2-02 hazard) and
  `failure_is_not_a_number`. Appendix tables split **per (class × mem_kind)** so VRAM and RSS
  *structurally* cannot share a column; spilling (`size > size_vram`) flagged. Self-caught during the round:
  its own first-draft import-ban test contained an `or True` making it vacuous — replaced with a subprocess
  contract test.
  **⚠️ GAP SURFACED, NOT CLOSED (needs an owner — Phase-3 or M3 follow-up):** `annotate_cell` is wired on the
  **render** path per the brief, but **nothing annotates before `ship_matrix_cells`**, so the 11 CI columns
  mapped in `TEMPLATE` **never populate in OpenSearch**. The whitepaper is unaffected (it renders from
  JSONL). Closing it means wiring `annotate_cell` into `run_matrix` or adding an annotate-and-reship step —
  both outside 05's ownership.
- **Notes:** **OQ-005 resolved 2026-07-13 (rcooley)** clarifies this issue: the memory column is **VRAM for GPU classes and peak-RSS/RAM-delta for CPU-only classes**, and must be **labeled per class in the rendered matrix** so the two are not silently compared; the disclosed telemetry source is Ollama's `/api/generate` + `/api/ps` (no NVML). Consumes the quant dims (M2-I2-02), the hardware telemetry (M2-I2-03), and the CI (M2-I2-04) — the aggregation point of the matrix. Success criterion 3 (published matrix with disclosed CIs + per-class recommendation, reproducible from the versioned P1 corpus): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L483-L485`. Whitepaper shape + refresh cadence: `…grounding-telemetry-fitness-07-09-2026.md:L347-L356`.

## Sizing note

Five issues (target 6–10; slightly under, justified per frontmatter `sizing-rationale` — the P4 deliverable set is four items, decomposed to five clean vertical seams by splitting the P4.3 statistical-method seam from the rendering seam). All S/M under the initiative-wide sub-8h convention. Iteration name is an outcome (a published fitness matrix), not an architectural layer — vertical-slice compliant. Issue names are outcomes (runner, quant metadata, hardware harness, CI aggregation, rendered matrix) — noun-test compliant. 100%-rule coverage of P4: runner (01) + quant (02) + hardware (03) + CI (04) + rendered matrix (05), matching all four P4 deliverables (P4.3 split across 04+05) with no gaps or overlaps.

## R2 merge note (operator, 2026-07-16)

**`TEMPLATE` union resolved at `mapping_version: 2`, not 3.** M2-I2-03 and M2-I2-04 each independently
bumped `1 -> 2` and each flagged an expected conflict. `matrix_runner.py` in fact **auto-merged cleanly** —
both property sets landed (03's 17 telemetry columns, 04's 11 CI columns) and both wrote the identical
version line, so git saw one change. **Version 2 is correct as the union**: the two column sets ship
together in M2-I2 and no mapping ever existed in the wild carrying only one of them, so numbering the union
3 would imply a phantom version 2 that was never released. Operator-verified both sets survive in the merged
dict. The only real conflict was `test_matrix_runner::test_template_is_strict_and_versioned`, which **both
issues had independently relaxed** from `== 1` (its own docstring mandated a bump the pin then broke);
resolved to a `>= 2` floor with a merged docstring.

**⚠️ Suite-baseline dispute RESOLVED — and the resolution is a lesson, not bookkeeping.**
M2-I2-03 reported the `tests/` tree as 897→950 / **21 skipped** and said it had "independently re-verified"
the 897/21 baseline. M2-I2-04 reported **922 / 18 skipped** at the same base commit and overturned the
figure. **04 is right.** Operator ran the whole tree at the integration tip in a clean venv installed from
`api/requirements.txt` (production pins):

| scope | authoritative (production venv) |
|---|---|
| `tests/eval/` at `0a07ca7b` | **402 / 2** |
| `tests/eval/` after M2-I2 R1+R2 | **612 / 2** (= 402 + 61 + 53 + 96) |
| `tests/` at `3e76460a` (04's base) | **922 / 18** |
| `tests/` after M2-I2 R1+R2 | **1183 / 18** (= 922 + 112 + 53 + 96 — closes exactly) |

**Root cause: venv drift, not arithmetic.** 03's environment reported **21** skips against the true **18** —
three tests it believed it had verified were silently *skipping* on a missing dependency. The pass count
followed. This is [[feedback_python_env_conventions]] and the multi-agent SOP's full-production-pin-set rule
firing exactly as predicted, and it sharpens the "verified label" rule from fold-in §F: **verification in a
non-representative environment is not verification** — 03 did check, honestly, and was still wrong, because
a skipped test is a *green* test. **Only `tests/eval/` is venv-stable** (it has few optional deps and both
subagents plus the operator agree on it exactly); **the wider `tests/` count is venv-sensitive and must only
be quoted from a production-pinned venv.**

**Whole `tests/eval/` suite verified GREEN post-union: 612 passed / 2 skipped**, and `tests/` at
**1183 passed / 18 skipped** — neither subagent tested the union of the two `TEMPLATE` edits; the operator
did.

## Iteration completion checklist (build phase)

- [x] **M2-I2-01** `matrix_runner.py` on the P1 harness — `ea2bc6bc`, merged `51ddcb57`
- [x] **M2-I2-02** quant metadata + Q5_K_M — `18eb0b98`, merged `1323cf33`
- [x] **M2-I2-03** hardware-class harness + fit-check — `d0f608a9`, merged
- [x] **M2-I2-04** confidence-interval upgrade — `b93d4774`, merged
- [x] **M2-I2-05** rendered matrix + per-class recommendation — `0653d5f9`, merged
- [x] Whole `tests/eval/` green: **724 passed / 2 skipped** (operator-run, production-pinned venv)
- [x] Whole `tests/` green: **1295 passed / 18 skipped** (skip count 18 ⇒ venv representative)
- [x] `benchmark_models.py` byte-intact apart from M2-I2-02's single `QUANT_MODELS` hunk (OQ-005(a) holds)
- [x] Consume-not-fork boundary intact — `route_score` imported, never re-derived; zero duplicates in tree
- [x] Cross-initiative `ModelDef.__slots__` agreement honored (additive; 11 pre-existing slots unmoved)
- [x] **Phase 3 — live matrix sweep on rlyeh. DONE 2026-07-16.** 18 cells x 39 records x 3 runs =
      2106 invocations, **0 errors**, all `status=ok`; shipped 18 docs to
      `malcolm_ai_benchmarks-model_fitness-000001` (independently verified). Results committed at
      `15489ba6`. **Caught 2 real defects the hermetic suite structurally could not** — see below.

## Phase-3 deferral list (nothing here is silently dropped)

1. **The live matrix sweep itself** — 18 quant cells × 2 GPU classes. No live matrix data exists yet;
   everything above is fixture-driven and hermetic. Run via `docker exec` in the api container on rlyeh
   (**nothing live runs from the host** — `project/__init__.py` imports `dateparser` at line 1, and the
   `conftest.py` stub is pytest-only). **`pytest` is NOT installed in that container** — invoke
   `python -m project.ai.tests.eval.matrix_runner`. **Pass `-e MALCOLM_EVAL_GIT_SHA=$(git rev-parse HEAD)`
   or the render will refuse the matrix as unattributable** (by design). Sweeps are GPU-VRAM-bound — M2-I1
   hit CUDA OOM at ~24 GB; `keep_alive` defaults to `5m` to bound residency. Never `git reset --hard` the
   rlyeh tree mid-run.
2. **`size_GB` on the 18 ladder cards** — currently `None` everywhere (values deferred, not estimated).
   Populate via `python -m project.ai.tests.quant_metadata --model <tag>` in the container. Note `/api/show`
   does **not** report size; it comes from `/api/tags`.
3. **Verify the 3 new q5_K_M tags pull** (`mistral:7b-instruct-v0.3-q5_K_M`, `llama3.2:3b-instruct-q5_K_M`,
   `llama3.1:8b-instruct-q5_K_M`). A wrong tag fails loudly at pull, not silently.
4. **The CPU-only peak-RSS/RAM-delta path stays UNVERIFIED LIVE** — no CPU class is profiled (operator
   decision). It is built + unit-tested and **disclosed as unverified in the whitepaper**. It additionally
   requires harness/Ollama **PID-namespace co-location** (psutil cannot see a remote or separately-
   containerised Ollama) — a constraint OQ-005(c) does not imply and which bounds any future CPU class.
5. **The `annotate_cell` → `ship_matrix_cells` wiring gap** — the 11 CI columns mapped in `TEMPLATE` never
   populate in OpenSearch. Whitepaper unaffected. Needs an owner.
6. **`quant_tier`/`params_B`/`size_GB` are unmapped in `TEMPLATE`** — only matters if they should be
   queryable; the report reads them from the cards.

## Cross-initiative follow-ups (outside this iteration)

- **SOP amendment on anchor rot — the dspy-route M1-I2 agent agreed to co-author after this Phase 3.**
  Both trees independently invented an execution-kickoff fold-in; their anchors were 107 commits stale
  (13 false premises), ours 102 (**5**, one of which — `quant_of() -> "default"` — would have shipped an
  inert deliverable). Staleness is **not** uniform decay, so it cannot be judged, only checked. Pair it with
  the "verified label" rule: **a "verified" label is a claim that needs its own evidence.** This iteration
  produced two fresh proofs — the operator quoted a 433-test baseline taken from another agent's note
  without opening a file, and M2-I2-03 "independently verified" a baseline in a drifted venv where three
  tests were silently *skipping*. **A skipped test is a green test; verification in a non-representative
  environment is not verification.**
- **`corpus_fitness_sweep.py:191-193` docstring** — ours to fix (grounding M2-I1 owns `b424c7b8`). It claims
  temperature "is set at model construction (the card's `temperature`)"; no card has that field and
  `build_chat_model` never passes one. Per the dspy agent's sharpening, fix it by saying **"planned: dspy
  M2/P3.1"** rather than deleting — it describes something *not yet true*, so it will quietly become true
  when that lands and read as prescient rather than wrong.
- **M2-I1's `report_baseline.json` is saturated** (recall@5 = 1.0 on every model ⇒ discriminates nothing).
  The dspy agent's critique is correct and accepted: a gate that cannot fail is not a gate. Move to a metric
  with observed spread (recall@1 / MRR / nDCG all discriminated in the 720-cell sweep) or harden the gold
  set. Their mirror-image lesson applies to us both: **a threshold derived from a measurement that was never
  challenged.**

## Phase 3 — live sweep on rlyeh (2026-07-16). DONE.

**Outcome: 18 cells x 39 held-out records x 3 runs = 2106 invocations, 0 errors, all `status=ok`.**
Sweep ran at `74c2f3ef`; 18 docs shipped to `malcolm_ai_benchmarks-model_fitness-000001` and
**independently verified** (`telemetry_status: ok` x18, `fit_status: fits` x18,
`hardware_class: rlyeh-gpu-48gb` x18, `git_sha: 74c2f3eff34f` x18) rather than taken from the
runner's own success report. Artifacts committed at `15489ba6`:
`eval/model_fitness/RESULTS-2026-07-16.md` (the whitepaper) + `cells-2026-07-16.jsonl` (the data it
renders from). Ollama placed every model on the free GPU 1 **by itself** — verified by watching
`nvidia-smi` during the smoke run, so no `CUDA_VISIBLE_DEVICES` pinning was needed and the
root-owned vLLM on GPU 0 was never touched.

### ⭐ The result — and the operator's pessimism was wrong in the useful direction

`route_score` spread **0.256 .. 0.923**. The fold-in warned to "expect large tied sets"; in fact the
paired bootstrap **resolves phi4 against every other model** (a ~10-record gap, far past the
~4-record floor). The honest matrix is not a shrug:

| model | route | tok/s | p50 | VRAM |
|---|---|---|---|---|
| `phi4-fp16` | 0.923 | 31.1 | 1016 ms | 30.9 G |
| `phi4-q8_0` | 0.897 | 55.5 | 570 ms | 17.3 G |
| `phi4-q4_K_M` | 0.846 | 86.9 | 415 ms | 10.9 G |
| *…then a cliff* | 0.256–0.590 | — | — | — |

The three phi4 quants **are** mutually indistinguishable (1–2 record gaps) → rendered as a **tied set
of 3**, broken on the disclosed **tok/s** axis after `param_score` fell inside the measured 0.01
tie-band (0.7906 vs 0.7821). The 15 non-phi4 cells are correctly reported as **beaten** — a real
result, not a tie. **Customer answer: phi4 at any quant; fp16→q4 costs no measurable routing
accuracy and buys 2.8× the throughput.**

**Cross-check against the sibling:** our `phi4-q4` = 0.846 on the 39-record test split vs their
0.8976 on 205 records. Different populations; our marginal CI [0.718, 0.949] contains theirs.
Consistent.

### ⚠️ Defect 1 — the rlyeh hardware class was a FABRICATED 24 GiB (`464b7ce0`)

**The operator's own error, and the worst of the round because it nearly shipped.**
`HARDWARE_CLASSES` carried `rlyeh-gpu-24gb` / `24 * _GIB` / label "rlyeh GPU (~24 GB VRAM)". That
number **was never measured** — it was *inferred from an OOM symptom* in the M2-I1 notes and written
into fold-in §C, whence it propagated into the registry, the `keep_alive` rationale, the
`matrix_runner` lifecycle docstring, the whitepaper's own disclosure text, and **four tests — one of
which asserted the fabricated value, pinning it in place**. `nvidia-smi`: **2 × RTX 6000 Ada, 49140
MiB each**. M2-I1's OOM was **contention, not capacity** — an unrelated root-owned vLLM
(`Devstral-Small-24B`, TP=1) holds ~43.7 GB of GPU 0. Corrected to a measured `49140 * _MIB`; the
`mythos-laptop-*` budgets are now labelled **UNVERIFIED** (their VRAM was never readable either).
**An inference wearing a measurement's clothes is this initiative's signature defect, and the
operator committed it while writing the rule against it.**

### ⚠️ Defect 2 — the CLI never wired the telemetry seam (`74c2f3ef`)

`main()` never passed `telemetry_fn`, so **the only live path silently emitted cells with no tok/s,
no VRAM, no cold/warm and no fit-check.** It did not error — it wrote a well-formed cell missing
half the matrix. **Nobody owned the wiring:** M2-I2-01 wrote `main()` before `hardware_telemetry`
existed; M2-I2-03 was scoped to its own module + `TEMPLATE` and correctly stayed there; M2-I2-05
renders from JSONL. Each issue was right in isolation; the integration fell through the gap between
them — the cost of the very ownership boundaries that kept R2 conflict-free.
**The hermetic tests could not have caught it: every one injects `telemetry_fn` into `run_matrix`,
so none exercised the default wiring.** That is the *identical* blind spot that let the sibling ship
a silently-empty `git_sha` (their tests injected the sha at the `build_baseline` seam). Two
initiatives, one lesson: **a seam that is always injected under test is never tested.** Fixed +
`--no-telemetry` added as an explicit opt-out + 3 regression tests driving `main()`
(mutation-verified: reverting the wiring fails 2).

### Deferral list — status after Phase 3

1. ~~Live matrix sweep~~ **DONE** (18/18, 0 errors).
2. ~~The 3 q5_K_M tags~~ **DONE** — all pulled, all tag names verified correct; rlyeh now has 18/18.
3. **`size_GB` on the ladder cards: STILL `None`.** Not blocking — the report reads VRAM from live
   `/api/ps` (measured) and renders `size_GB` as N/A. Populate via
   `python -m project.ai.tests.quant_metadata` if the card metadata is ever wanted for offline
   fit-checks. Note `/api/show` does **not** report size — it comes from `/api/tags`.
4. **CPU-only RSS path: still live-UNVERIFIED** (no CPU class), plus the psutil PID-namespace
   co-location constraint. Disclosed in the whitepaper.
5. **`annotate_cell` → `ship_matrix_cells` gap: STILL OPEN.** Confirmed live — the 18 shipped docs
   carry the telemetry columns (03 mapped them) but **not** the 11 CI columns, because nothing
   annotates before shipping. **Whitepaper unaffected** (it annotates at render time from JSONL), so
   this is cosmetic: the index has 11 mapped columns that never populate. Needs an owner.
6. `quant_tier`/`params_B`/`size_GB` remain unmapped in `TEMPLATE` (only matters if queryable).

### Operational notes for the next live run
- **The `tests/` suite count is venv-sensitive; `tests/eval/` is not.** Quote wider-tree figures only
  from a venv installed off `api/requirements.txt` (skip count must be **18**).
- `connections.OPENSEARCH_AUTH` **401s from a bare `docker exec`** (it resolves under gunicorn only).
  Use `benchmark_to_opensearch._session()` — it parses the curlrc, whose value is **quoted**
  (`user: "u:p"`). That is how `ship_matrix_cells` authenticates, which is why the ship succeeded
  while a hand-rolled query did not.
- The JSONL lands at `api/project/ai/tests/benchmark_results/model_fitness.jsonl` (**not**
  `eval/`), and the bind-mount surfaces it on the host with no `docker cp`.
- `main()` prints its per-cell summary only **after all cells finish** — during a sweep, progress must
  be read from the log's warm-up lines, not from that summary.
