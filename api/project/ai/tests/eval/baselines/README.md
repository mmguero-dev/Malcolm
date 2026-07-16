# Committed routing-accuracy baselines (M1-I2-03)

One JSON artifact per model — the reference the **M1-I2-02** routing-accuracy
gate measures against. Code: [`../baseline.py`](../baseline.py).

> **Status right now: `phi4-q4_K_M.json` is PROVISIONAL — it has never been
> measured.** It carries `"floor": null` and `"report": null`. Nothing gates
> against it, and nothing can: `floor_from_baseline()` raises
> `BaselineNotPopulated` rather than returning a permissive default. Populate it
> with the operator procedure below.

## Why there are no numbers in here yet

A real baseline requires a live-LLM run against the stack host's Ollama relay, which is
a **Phase-3 operator activity**. Inventing plausible-looking numbers would be
strictly worse than shipping none: the gate would go green against fiction and
report a safety property it does not have. The machinery, the schema, the FLOOR
policy, and the diff are built and tested hermetically; the numbers come from a
real run.

## Baseline vs FLOOR — two different things

The artifact keeps them structurally apart, because they answer different
questions and change for different reasons:

| block | question | changes when |
|---|---|---|
| `provenance` + `report` | **what was observed** | you re-run the models |
| `floor` | **what is tolerable** (policy) | you change `z` / `min_margin` — *no model has regressed* |

A FLOOR moving without `provenance` moving is a **policy** change and must be
reviewed as one. That is the whole reason they are not one number.

## Artifact schema (`routing_baseline/1.0`)

```jsonc
{
  "schema": "routing_baseline/1.0",
  "status": "provisional" | "populated",   // only "populated" may gate
  "floor": {                                // null while provisional — POLICY
    "route": 0.82,                          // the number M1-I2-02 asserts against
    "param": 0.71,
    "policy":     { "z": 2.0, "min_margin": 0.02, "quantize": 0.01 },
    "derivation": { "route": { ...full arithmetic... }, "param": { ... } }
  },
  "provenance": {                           // MEASUREMENT
    "baseline_version": 1,                  // bump on every re-baseline (auditable)
    "model": "phi4-q4_K_M",
    "model_card": { "model": "phi4:14b-q4_K_M", "provider": "ollama", ... },
    "corpus_version": "1.0.0",              // CORPUS_VERSION from eval/loader.py
    "n_records": 205, "split": null, "stratum": null,
    "safety_mode": "single",
    "runs": 3, "n_errors": 0, "errors_allowed": false,
    "observed":   { "route_score": 0.84, "param_score": 0.73 },
    "run_spread": { "route": { "run_scores": [...], "sigma": 0.01, "spread": 0.02 } },
    "git_sha": "...", "created_at": "2026-07-16T...+00:00", "notes": ""
  },
  "report": { ...CorpusScoreReport.to_dict() verbatim... }
}
```

`report` is M1-I2-01's `report.to_dict()` **unchanged** — that dict *is* the
baseline shape, not a parallel schema. Its per-run score lists are retained
deliberately: they are the variance data the FLOOR margin is sized from, so the
FLOOR can be **re-derived and audited without re-running any model**
(`--derive-floor`).

## FLOOR derivation policy

```
FLOOR = quantize_down(observed − max(z * sigma_run, MIN_MARGIN))
```

* `sigma_run` — stdev of the **per-run corpus scores** (run *k*'s score = the
  mean across records of that record's run-*k* score). This is *observed*
  run-to-run flakiness, not a guess.
* **Not** the stdev across records: the corpus is fixed and re-scored in full
  each run, so its record-to-record spread is reproducible signal, not noise.
  Folding it in would inflate the FLOOR's slack for the wrong reason and the
  gate would stop catching real regressions.
* `MIN_MARGIN` (0.02) — with `runs=3`, `sigma_run == 0` usually means three
  samples agreed, not that the model is deterministic. Without this guard the
  FLOOR would equal the observed score and go red on the first unlucky run.
* Quantized **down**, never to nearest, so rounding can never eat the margin.

Full rationale lives in `baseline.py`'s module docstring.

---

## Operator procedure — populate the real baseline (Phase 3)

**Run it in the api container on the stack host**, the same way `benchmark_models.py` is
run. `--update` needs the real runtime, and `project/__init__.py` imports the
Flask/dateparser/redis stack — so a bare host python cannot import it. (The
offline `--show` / `--diff` / `--derive-floor` paths are stdlib-only and *do*
run anywhere the `project` package is importable.)

**Prerequisite:** a reachable model endpoint. `OLLAMA_URL` is
`http://172.17.0.1:11434`, resolving *on the stack host* via the socat relay — the usual
suspect. If `/ask` returns `intent=unknown`, check socat before blaming anything
here.

```bash
C=31smart_malcolm-api-1

# 1. Smoke the endpoint BEFORE spending 20+ minutes on a full corpus run
docker exec $C python -m project.ai.tests.eval.baseline --update \
    --model phi4-q4_K_M --stratum seed --runs 3 --out /tmp/smoke.json

# 2. The real baseline: whole corpus (205 records), 3 runs each
docker exec $C python -m project.ai.tests.eval.baseline --update \
    --model phi4-q4_K_M --runs 3

# 3. Inspect what landed, then commit the artifact
docker exec $C python -m project.ai.tests.eval.baseline --show --model phi4-q4_K_M
```

**No `docker cp` is needed — the artifact is already in your working tree.**
`docker-compose.override.yml:16-19` bind-mounts `./api/project` →
`/malcolm/api/project`, and `baselines/` lives under it, so a file written by
`--update` in the container appears on the host immediately. Just commit it:

```bash
git add api/project/ai/tests/eval/baselines/phi4-q4_K_M.json
```

> **Corrected 2026-07-16 (Phase-3).** This section previously claimed the image
> `ADD`s `./api` "rather than bind-mounting it", and prescribed a `docker cp`.
> The `ADD ./api "${APP_HOME}"` at `Dockerfiles/api.Dockerfile:62` is real, but
> the override's bind mount **shadows** `/malcolm/api/project` at runtime, so the
> `docker cp` copied the file onto itself. Harmless in effect, but the reasoning
> would mislead anyone working out where artifacts live. Confirmed live: the
> first real calibration run showed up instantly as a modified file in the the stack host
> working tree. (The old claim *is* true for `./api` paths **outside** `project/`
> — `conftest.py`, `requirements.txt` — which are `ADD`ed only.)
>
> **⚠️ The dangerous corollary:** because the mount is live, **never
> `git reset --hard` or re-sync the stack host's tree while a calibration is running** —
> it swaps the code out from under the running process mid-run.

**Model:** `phi4-q4_K_M` (the current default; card at
`project/ai/config/models/phi4-q4_K_M.yml`). Add others by re-running with
`--model <id>` — one artifact per model, so each model's FLOOR history is
readable on its own.

**Expected runtime:** 205 records x 3 runs = **615 graph invocations**. At the
~1.25s/`ask` figure the relay currently shows that is **~15-25 min** for a 14B
q4 model; the `--stratum seed` smoke is 14x3 = 42 invocations (~1-2 min). The
per-invocation ceiling is 60s (`runner.DEFAULT_TIMEOUT`).

### What to check before trusting the result

1. **Exit code 3 = `CorpusRunAborted`.** More than 10 invocations errored. This
   means **the measurement did not happen** — a dead relay, not a regression. No
   baseline is written. Fix the endpoint and re-run. *Never* read the scores.
2. **`n_errors` must be 0.** `--update` refuses to write a baseline from a report
   with errored invocations (those banked `failure_score` and would encode an
   outage as the model's capability). `--allow-errors` overrides and records the
   override in provenance — reach for it only deliberately.
3. **`runs` must be odd** (3 or 5). Even `N` makes `statistics.median` average
   the two middles, so records score `0.5` and the reference is meaningless. The
   builder rejects even `runs` outright.
4. **Sanity-check `observed.route_score`.** The 14-query seed historically ran
   ~10-12/14 for good local cards. A corpus-wide score near 0.0 or 1.0 means
   something is wrong (dead relay / saturated metric), not that you got lucky —
   the sibling `corpus_fitness/report_baseline.json` is saturated at 1.0 and is
   uninformative precisely because nobody checked this.
5. **Eyeball `run_spread.route.sigma`.** If it is large (say > 0.05) the model is
   flaky and the derived FLOOR will be correspondingly loose. That is the FLOOR
   working as intended, but it is worth knowing.
6. **Review the FLOOR before committing.** It is policy. `--derive-floor
   --min-margin X` re-derives it from the committed run without re-running
   anything, so you can see the effect of a policy change directly.

### Re-baselining

Re-run `--update` for the model. `baseline_version` auto-increments, and the old
artifact's provenance stays in git history — that is the audit trail. State
*why* with `--notes "..."`.

## Reading a red gate

```bash
python -m project.ai.tests.eval.baseline --diff /path/to/report.json --model phi4-q4_K_M
```

Prints the corpus delta, the FLOOR verdict, and the regressed records worst-first
with the tool the model picked instead of the expected one. Exit `1` when the
current score is below the FLOOR. This module **reports**; the
`assert score >= FLOOR` lives in the M1-I2-02 gate.
