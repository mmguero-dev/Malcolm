# Routing benchmark — reporting

The benchmark harness (`api/project/ai/tests/benchmark_models.py`) writes results to
**two sinks at once**:

1. `benchmark_results/results.jsonl` — the durable, in-repo source of truth (append-only,
   162 runs × 27 models × the 14-query suite = 2,268 query evaluations as of this writing).
2. OpenSearch `malcolm_ai_benchmarks-routing-*` — the live query/visualization surface,
   written per run via `benchmark_to_opensearch.ship_run` (best effort; a run that can't
   reach a cluster still writes JSONL).

Both the HTML report and the OpenSearch dashboard compute their numbers independently and
agree — the OpenSearch aggregation reproduces the HTML leaderboard exactly. That agreement
is the check that the ingest is faithful; if the two ever diverge, the ingest is wrong, not
the report.

Where benchmark results live (and why not the telemetry index) is
[ADR-008](../../adr/008-ai-benchmark-index-topology.md).

## 1. Self-contained HTML report

```bash
python api/project/ai/tests/benchmark_report.py --out routing-benchmark.html
```

One file, no CDN, no build step, no server — it opens on an air-gapped host and can be
emailed or dropped in Slack as-is. A rendered copy is committed here as
[`routing-benchmark.html`](routing-benchmark.html); regenerate it after any new sweep.

Five views: leaderboard with best/worst-run whiskers, accuracy-vs-latency Pareto
frontier, quantization cost (accuracy and latency as two charts — never one with two
axes), a model × query-category failure heatmap, and run-to-run variance plotted against
the 10/14 acceptance gate. Every chart has a table view and a hover readout, so no value
is reachable only by color.

## 2. OpenSearch Dashboards

A fresh sweep ships to OpenSearch automatically. To **backfill** the whole JSONL history
(e.g. after a fresh `docker compose down -v`) and (re)provision the dashboard, run both
from inside the api container, which can resolve `opensearch` and `dashboards`:

```bash
docker exec 31smart_malcolm-api-1 python -m project.ai.tests.benchmark_to_opensearch --recreate
docker exec 31smart_malcolm-api-1 python -m project.ai.tests.benchmark_dashboards --import
```

Two dashboards import: **Malcolm AI — Routing Benchmark** (the per-model view) and
**Malcolm AI — Benchmarks Overview** (a cross-benchmark rollup over
`malcolm_ai_benchmarks-*` that hosts the correlation guide and the clickable jump table).

`benchmark_to_opensearch.py` writes one document per (run × query) into
`malcolm_ai_benchmarks-routing-000001` behind a `malcolm_ai_benchmarks-routing` write
alias. `benchmark_dashboards.py` generates and imports the saved-object pack (three index
patterns, visualizations, a saved search, and both dashboards) with fixed object IDs, so
re-importing overwrites in place rather than accumulating copies.

To disable OpenSearch shipping for a purely local run, pass `--no-opensearch` to the
harness.

### Jumping between a benchmark result and its telemetry

The harness emits its execution spans to `malcolm_ai_traces-*` (one span per graph node),
and joins them to the benchmark result by **`thread_id`**
(`bench:{run_id}:{model}:r{run}:q{query}`), which LangGraph stamps onto every span as
`attributes.thread_id`. See [ADR-008](../../adr/008-ai-benchmark-index-topology.md).

In the dashboards this is clickable both ways:

- **Result → telemetry:** in the per-query table, click `trace_service` (all spans for the
  model), `thread_id` (that one query's spans), or `trace_id` (that single trace).
- **Telemetry → result:** in Discover on `malcolm_ai_traces-*`, click `attributes.thread_id`
  to jump back to the benchmark row.

Exact links populate on runs produced after this landed; earlier backfilled rows carry only
the coarse `trace_service` link.

### Two traps this hit, so you don't

- **`--runs N` re-runs the same model under one `run_id`.** `run_id` + `model` therefore
  does *not* identify a run. Document IDs include the run's `run_index` (or a computed
  counter for legacy records) or the repeats collide and silently overwrite each other —
  which flattens every variance aggregation while still reporting a successful bulk index.
  `benchmark_to_opensearch.py` asserts `indexed == count` on `--recreate` to catch exactly
  this.
- **Dashboards rejects `avg` on a boolean field**, even though OpenSearch itself accepts
  it. So `correct` (boolean, for `correct:false` filtering) ships alongside `correct_int`
  (integer, for the accuracy aggregations). A dashboard can import cleanly, resolve all
  its panels, and *still* render "Saved field is invalid for use with the Average
  aggregation" in every panel — import success is not render success.
