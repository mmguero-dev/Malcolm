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
- **Notes:** `QUANT_MODELS` sweep verified at `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L133-L142` (no Q5_K_M present). Quant metadata absent from `ModelDef.__slots__`: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/models/catalog.py:L40-L42`. Additive/backward-compatible mandate (mirrors sibling `temperature`/`seed`): proposal cross-cutting model-card row `…grounding-telemetry-fitness-07-09-2026.md:L164`; P4.2 anchor `…grounding-telemetry-fitness-07-09-2026.md:L333-L346`.

### M2-I2-03: Hardware-class harness (tok/s, VRAM, cold/warm, percentiles) + fit-check

- **Description:** Add a `hardware_class` dimension — `OLLAMA_URL` is already parameterized so the same corpus runs per class — and capture **real inference telemetry from Ollama's own API, with no extra dependency (no NVML, no `nvidia-smi`)**: tok/s from `/api/generate` (`eval_count`/`eval_duration`), memory occupancy from **`/api/ps`** (resident model size → peak VRAM on GPU classes), cold-vs-warm (the warmup load time is currently measured then discarded — surface it), and p50/p95 latency. Routing accuracy is **hardware-invariant**; latency and the memory column are **per-class**. For **CPU-only classes there is no VRAM to report**, so the memory column falls back to **peak RSS / RAM-delta** — measured without new deps and directly analogous (what the model actually costs the box). The **fit-check reads whichever memory column applies to the class**; cells exceeding a class budget render **"N/A — exceeds class budget"** (extend the existing fail-soft skip). Implements the hardware half of `prop-grounding-0709/P4.2`.
- **Labels:** model-fitness, python, testing
- **Effort:** M (5-7h)
- **Blocks:** M2-I2-05
- **Blocked by:** M2-I2-01
- **Open Questions:** none
- **Notes:** **OQ-005 resolved 2026-07-13 (rcooley), sub-decisions (b) + (c): telemetry source = Ollama `/api/generate` (`eval_count`/`eval_duration`) + `/api/ps`, no NVML/`nvidia-smi`; CPU-only substitute = peak RSS / RAM-delta.** Rationale carried forward: NVML would be more precise on VRAM but adds a host-level dependency that will not exist uniformly across the field hardware classes being profiled (and not at all on CPU-only ones) — precision the matrix's purpose (relative fitness per class) does not require. `OLLAMA_URL` parameterization: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L580`. Warmup measured-then-discarded (source of cold/warm): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L248-L263`. Fail-soft skip to extend into "N/A — exceeds class budget": `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L609-L639`. P4.2 anchor: `…grounding-telemetry-fitness-07-09-2026.md:L333-L346`.

### M2-I2-04: Confidence-interval upgrade to the `--runs` aggregation

- **Description:** Upgrade the existing `--runs` mean+range aggregation to a proper **confidence interval** (bootstrap or t-CI over the per-run scores) — this is the credibility backbone that lets every matrix cell be reported as `route_score ± CI`. Keep the mean+range output available for the legacy CLI baseline comparability; add the CI as the disclosed figure the matrix consumes. Implements the statistical half of `prop-grounding-0709/P4.3`.
- **Labels:** model-fitness, eval, python
- **Effort:** S (3-4h)
- **Blocks:** M2-I2-05
- **Blocked by:** M2-I2-01
- **Open Questions:** none
- **Notes:** Existing `--runs` mean+range to upgrade: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/tests/benchmark_models.py:L760-L770`. "Upgrade the existing `--runs` mean+range to a confidence interval — the credibility backbone" per proposal P4.3: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L347-L356`. Split from M2-I2-05 because the statistical method (CI over runs) is a distinct, independently-testable seam from the rendering/recommendation logic.

### M2-I2-05: Rendered CI-annotated matrix + per-class recommendation

- **Description:** Render the whitepaper artifact: each cell = `route_score ± CI`, `param_score`, p50/p95, tok/s, **memory** (peak VRAM on GPU classes, **peak RSS / RAM-delta on CPU-only classes** — *explicitly labeled as such so the two are never silently compared*), fits-class. "Recommended model per hardware class" = argmax `route_score` subject to fits-in-class + latency budget, with the runner-up named. Whitepaper shape: methodology (corpus version, quant-tag/hardware/engine disclosure, **telemetry source = Ollama `/api/generate` + `/api/ps`**, N runs, seed), per-class recommendation, full matrix appendix, reproducibility statement. Note the refresh cadence: quarterly + event-driven (corpus bump / new card / `prop-dspy-route-0709/P6` DSPy-baked prompt). Implements the rendering half of `prop-grounding-0709/P4.3`.
- **Labels:** model-fitness, documentation, eval
- **Effort:** S (3-4h)
- **Blocks:** none
- **Blocked by:** M2-I2-02, M2-I2-03, M2-I2-04
- **Open Questions:** none
- **Notes:** **OQ-005 resolved 2026-07-13 (rcooley)** clarifies this issue: the memory column is **VRAM for GPU classes and peak-RSS/RAM-delta for CPU-only classes**, and must be **labeled per class in the rendered matrix** so the two are not silently compared; the disclosed telemetry source is Ollama's `/api/generate` + `/api/ps` (no NVML). Consumes the quant dims (M2-I2-02), the hardware telemetry (M2-I2-03), and the CI (M2-I2-04) — the aggregation point of the matrix. Success criterion 3 (published matrix with disclosed CIs + per-class recommendation, reproducible from the versioned P1 corpus): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L483-L485`. Whitepaper shape + refresh cadence: `…grounding-telemetry-fitness-07-09-2026.md:L347-L356`.

## Sizing note

Five issues (target 6–10; slightly under, justified per frontmatter `sizing-rationale` — the P4 deliverable set is four items, decomposed to five clean vertical seams by splitting the P4.3 statistical-method seam from the rendering seam). All S/M under the initiative-wide sub-8h convention. Iteration name is an outcome (a published fitness matrix), not an architectural layer — vertical-slice compliant. Issue names are outcomes (runner, quant metadata, hardware harness, CI aggregation, rendered matrix) — noun-test compliant. 100%-rule coverage of P4: runner (01) + quant (02) + hardware (03) + CI (04) + rendered matrix (05), matching all four P4 deliverables (P4.3 split across 04+05) with no gaps or overlaps.
