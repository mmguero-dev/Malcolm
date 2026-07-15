# ADR-008: AI benchmark results go to a dedicated OpenSearch index family, not the telemetry index

- **Status**: Accepted
- **Date (Accepted)**: 2026-07-14
- **Deciders**: rcooley (sole maintainer on `langchain-poc`)
- **Consulted**: the benchmark reporting work under `docs/ai-integration/benchmarks/`;
  the AI-telemetry-into-OpenSearch commits `264f607c` / `21f82ec1`; the
  `prop-grounding-0709` M3 (telemetry) and `prop-dspy-route-0709` (routing telemetry)
  planning trees.
- **Informed**: implementers of `prop-grounding-0709` M3 (the runtime
  `malcolm_ai_telemetry-*` fact table) and any future benchmark author (corpus-fitness,
  the model-fitness matrix).

---

## Context and Problem Statement

The model benchmark harness (`api/project/ai/tests/benchmark_models.py`) drives the
compiled LangGraph topology over a labeled query corpus and, until now, wrote its scored
results only to `benchmark_results/results.jsonl`. We want those results in OpenSearch so
they are queryable and chartable in Dashboards, and so a fresh sweep populates the
visualization surface without a manual export step.

That raises a topology question the team asked to settle deliberately: **do benchmark
results belong in an existing AI index (traces or the planned runtime telemetry fact
table), or in their own index family?** And if their own — **one index, or a family that
anticipates the benchmarks we already know are coming** (corpus-fitness recall@k/MRR/nDCG
from `prop-grounding-0709` M2; the model-fitness matrix with tok/s, VRAM, and hardware
class from the same milestone; the adversarial routing suite from `prop-dspy-route-0709`)?

The AI subsystem already writes several OpenSearch index families:

| Index pattern | Shape | Producer | Lifecycle |
|---|---|---|---|
| `malcolm_ai_traces-*` | OTel spans, Data-Prepper otel-trace schema | live agent + the benchmark harness's own span callback | rendered by Trace Analytics |
| `malcolm_ai_audit-*` | audit entries | audit middleware | operational |
| `malcolm_ai_checkpoints-*` | LangGraph state blobs | `OpenSearchSaver` | per-thread |
| `malcolm_ai_telemetry-*` (planned, `prop-grounding-0709` M3) | runtime operational fact table (ask/tool_call/hitl/route) | audit-drain, live | ISM 30–90 day retention + query redaction |
| `malcolm_ai_routing-*` (planned, `prop-dspy-route-0709` OQ-003) | routing-fitness telemetry | live routing | aliased into telemetry later |

## Decision Drivers

- **Data shape.** Benchmark *scored results* are a fact table keyed on (model × query),
  carrying ground-truth labels (`expected_tool`) and correctness — not spans, and not
  live operational events.
- **Retention.** Benchmark baselines must be kept **indefinitely** to compare across
  quarters (the model-fitness matrix is a quarterly customer-facing deliverable). Runtime
  telemetry is the opposite: short ISM retention with PII redaction.
- **Producer & trust.** Benchmarks are produced by a dev CLI over a fixed corpus. Runtime
  telemetry is produced by the live agent over real analyst queries.
- **Schema divergence across future benchmarks.** Routing scores `expected_tool`/`category`;
  corpus-fitness scores `recall@k`/`mrr`/`ndcg`/`gold_uuids`; the model-fitness matrix adds
  `tokens_per_sec`/`peak_vram_gb`/`hardware_class`. A single strict mapping would be the
  union of all of these, mostly null per doc, and would churn on mapping conflicts.
- **Don't repeat the rename hazard.** `prop-langgraph-0513` already paid for a
  `malcolm_ai_threads-*` → `malcolm_ai_checkpoints-*` rename. Naming for the benchmarks we
  know are coming, now, avoids a repeat.

## Considered Options

1. **Put results in `malcolm_ai_traces-*`** (the telemetry/traces index).
2. **Put results in the planned runtime `malcolm_ai_telemetry-*` fact table.**
3. **A dedicated benchmark index family** under a shared `malcolm_ai_benchmarks-*` prefix,
   split per benchmark type (`malcolm_ai_benchmarks-routing-*`, and future
   `-corpus_fitness-*`, `-model_fitness-*`).

## Decision Outcome

**Chosen: Option 3 — a dedicated benchmark index family, split per benchmark type under a
shared `malcolm_ai_benchmarks-*` prefix.** Routing results land in
`malcolm_ai_benchmarks-routing-000001` behind a `malcolm_ai_benchmarks-routing` write
alias, one document per (run × query), with a `benchmark` keyword discriminator on every
doc so a `malcolm_ai_benchmarks-*` query can still span every benchmark type. The
per-benchmark template carries an explicit `priority` so it wins unambiguously over any
broad fallback template.

**Option 1 rejected.** `malcolm_ai_traces-*` is the OTel/Data-Prepper *span* index that
commits `264f607c` / `21f82ec1` just repaired (keyword vs. text field types) so Trace
Analytics can group spans into traces. Scored results are not spans and would pollute that
UI. Note the distinction the harness already draws correctly: it emits its *execution
spans* (how the graph ran, one span per node) to `malcolm_ai_traces-*` via
`make_tracing_callback` — that is the right use of the traces index — while the *scored
results* (how well it routed) are the fact table this ADR routes to `-benchmarks-`.

**Option 2 rejected.** The runtime `malcolm_ai_telemetry-*` fact table is designed for live
operational events under short ISM retention with query redaction. Benchmark baselines have
the opposite lifecycle (retained indefinitely) and a different producer, schema, and trust
model. Co-locating them would force every operator dashboard to filter out benchmark noise
and would delete the historical baseline on the telemetry retention schedule.

This decision does not collide with the planned telemetry naming: `malcolm_ai_benchmarks-*`
is a distinct namespace from `malcolm_ai_telemetry-*` and `malcolm_ai_routing-*`.

## Consequences

**Positive**
- Benchmark baselines persist independently of any runtime-telemetry retention policy.
- Each benchmark type gets its own mapping and lifecycle; adding one is a new
  `-benchmarks-<type>-*` template, never a mapping change to a shared index.
- A `malcolm_ai_benchmarks-*` index pattern can still power a cross-benchmark overview via
  the shared core fields (`benchmark`, `run_id`, `model`, `@timestamp`).
- The routing harness now writes both sinks: `results.jsonl` (durable source of truth) and
  OpenSearch (query/viz), with the OpenSearch write best-effort so a run against an
  unreachable cluster still produces JSONL.

**Negative / costs**
- One more index family to bootstrap and, eventually, apply retention to (benchmark data is
  small and bounded, so an ISM policy is optional, not urgent).
- The `correct` boolean is duplicated as `correct_int` because OpenSearch Dashboards rejects
  `avg` on a boolean field — a deliberate, documented redundancy.

## Cross-linking benchmark results to telemetry

A dedicated benchmark index does not mean the two are disconnected. A benchmark run and
its trace spans (which the harness already emits to `malcolm_ai_traces-*` via
`make_tracing_callback`, one span per graph node) are joined by **`thread_id`**.

The harness sets a structured, self-describing thread_id per query —
`bench:{run_id}:{model}:r{run_index}:q{query_index}` — which LangGraph stamps onto every
span as `attributes.thread_id`. Each benchmark doc stores that `thread_id`, the captured
`trace_id`, and `trace_service` (the span `serviceName`, `malcolm-ai-bench-{model}`, which
is derivable even for backfilled rows). Both joins were verified end-to-end: a query's
`thread_id` and its captured `trace_id` each resolve to the same 13 spans, and a span's
`attributes.thread_id` resolves back to exactly one benchmark row.

These are surfaced as clickable OpenSearch Dashboards URL field-formatters:

- **Result → telemetry** (on the benchmark index patterns): `thread_id` / `trace_id` /
  `trace_service` link to Discover on `malcolm_ai_traces-*`, pre-filtered to the spans.
- **Telemetry → result** (on a `malcolm_ai_traces-*` index pattern this pack provisions):
  `attributes.thread_id` links back to Discover on `malcolm_ai_benchmarks-*`.

Exact links populate on runs produced after this landed; earlier backfilled rows carry
only the coarse `trace_service` link. Capturing the traceId back to the caller needed one
additive change to the tracing handler (`LangGraphSpanCallbackHandler.last_trace_id`); it
is a no-op when tracing is disabled and is not read by any runtime (`/ask`) path.

## Validation

- The backfill CLI asserts `indexed == count` on `--recreate`; a mismatch fails loudly
  (guards the `run_index` de-duplication).
- The OpenSearch aggregation reproduces the committed HTML leaderboard exactly; divergence
  means the ingest is wrong.
- The dashboard importer verifies every panel of both dashboards resolves before returning
  (a clean import is not the same as a rendering dashboard).
- The cross-links are verified against a real run: `thread_id` → its spans, `trace_id` →
  the same spans, and a span → its one benchmark row.
- Re-check when the first sibling benchmark (corpus-fitness) lands: it must reuse the
  shipping helpers and add a `-benchmarks-corpus_fitness-*` template, not extend the routing
  mapping.

## References

- Shipping + index template: `api/project/ai/tests/benchmark_to_opensearch.py`
- Dashboard saved-object pack: `api/project/ai/tests/benchmark_dashboards.py`
- HTML report + reporting overview: `docs/ai-integration/benchmarks/`
- Telemetry-into-OpenSearch decision this builds beside: commits `264f607c`, `21f82ec1`
- Runtime telemetry fact table (distinct index): `prop-grounding-0709` M3 —
  `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/M3-observe/`
- Routing telemetry naming (distinct index): `prop-dspy-route-0709` OQ-003
