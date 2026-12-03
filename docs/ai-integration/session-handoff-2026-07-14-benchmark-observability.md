# Session handoff — 2026-07-14 — benchmark observability + telemetry cross-links

**Branch:** `langchain-poc` · **Tip after this session:** `10d08e36`
**Next session starts:** the **integrated RAG** (prop-grounding-0709 Initiative A, M1 — tiered grounding). Pointers at the bottom.

This session was bookended by a team meeting. It began as meeting-prep (a full review of the AI-integration work) and turned into shipping a complete benchmark-observability surface plus its correlation to telemetry.

---

## What shipped (3 commits)

1. **`c1569854` docs(ai): refresh AI_BRANCH_OVERVIEW** — brought the overview current with the default-model switch the *other* session made (`96f6a55c`: default is now `phi4-q4_K_M`, 13.00/14 / 92.9% / zero variance, set via `AI_DEFAULT_MODEL` in `docker-compose.override.yml`, local `→ llama-3_2-3b-q3_K_M` fallback) and the expanded sweep (162 runs / 27 models; 40 model cards). Left the frozen dated records (`onboarding-05-08`, ADR-007) alone on purpose.

2. **`10d08e36` feat(ai): OpenSearch benchmark indexing + reporting + dashboards + telemetry cross-links** — the main body of work (details below).

3. *(this doc)* the session handoff.

Nothing pushed yet — `langchain-poc` is ahead of `origin`. Pushing publishes both this work and the concluded telemetry session's commits.

---

## The benchmark observability surface

Three new modules under `api/project/ai/tests/`, all stdlib + `requests`, runnable in the api container:

| File | What it does |
|---|---|
| `benchmark_report.py` | Renders `benchmark_results/results.jsonl` → a single self-contained HTML report (no CDN/server/build; opens air-gapped). Committed copy at `docs/ai-integration/benchmarks/routing-benchmark.html`. Five views, CVD-validated palette (light + dark), every chart has a table view. |
| `benchmark_to_opensearch.py` | Ships results to OpenSearch. Shared module: live `ship_run()` (called by the harness) + a backfill CLI. Owns the index template. |
| `benchmark_dashboards.py` | Generates + imports the OSD saved-object pack (index patterns, visualizations, saved search, two dashboards). |

**The harness (`benchmark_models.py`) now writes two sinks per run:** the durable `results.jsonl` *and* OpenSearch, best-effort (self-disables when no cluster is reachable; `--no-opensearch` forces JSONL-only).

### How to run (in the api container on rlyeh)
```bash
# a fresh sweep ships to OpenSearch automatically; to backfill history / reprovision:
docker exec 31smart_malcolm-api-1 python -m project.ai.tests.benchmark_to_opensearch --recreate
docker exec 31smart_malcolm-api-1 python -m project.ai.tests.benchmark_dashboards --import
# regenerate the committed HTML (from repo root, local):
python api/project/ai/tests/benchmark_report.py --out docs/ai-integration/benchmarks/routing-benchmark.html
```
Dashboards: **Malcolm AI — Routing Benchmark** and **Malcolm AI — Benchmarks Overview**.

---

## Index topology decision — ADR-008

`docs/adr/008-ai-benchmark-index-topology.md`. Results go to a **dedicated `malcolm_ai_benchmarks-routing-*`** family, deliberately NOT:
- `malcolm_ai_traces-*` (OTel span schema for Trace Analytics; the harness already ships its *execution spans* there — scored *results* are a different shape), nor
- the planned runtime `malcolm_ai_telemetry-*` fact table (short ISM retention + redaction; benchmark baselines are kept indefinitely).

Future benchmarks (corpus-fitness, model-fitness matrix) get sibling `malcolm_ai_benchmarks-<type>-*` indices under the shared `malcolm_ai_benchmarks-*` pattern, discriminated by a `benchmark` keyword field.

---

## Benchmark ↔ telemetry cross-linking (the second half of the session)

**Join key: `thread_id`.** The harness sets a structured, self-describing thread_id per query — `bench:{run_id}:{model}:r{run}:q{query}` — which LangGraph stamps onto every span as `attributes.thread_id`. Each benchmark doc stores `thread_id`, the captured `trace_id`, and `trace_service` (= span `serviceName`, derivable even for backfilled rows).

- **tracing.py** got one additive change: `LangGraphSpanCallbackHandler.last_trace_id` so the harness reads back the traceId. No-op when tracing is disabled; not read by any runtime (`/ask`) path.
- Clickable OSD **URL field-formatters** both directions: benchmark row → the trace spans; span → the benchmark row (a `malcolm_ai_traces-*` index pattern is provisioned for the backward link + Discover).
- **Verified end-to-end against a live `phi4-q4_K_M` run:** a query's `thread_id` and its captured `trace_id` each resolve to the same 13 spans; a span's `attributes.thread_id` resolves back to exactly 1 benchmark row. Screenshot-confirmed the forward link lands on the 13 node spans.

Exact links populate for runs from now on; the 162 historical rows carry only the coarse `trace_service` link (their old spans used an unstructured thread_id we can't reconstruct from the JSONL).

---

## Landmines discovered (so the next person doesn't re-hit them)

- **OSD URL field-formatter deep-links need fully-URL-encoded rison.** Literal quotes break the router ("did not load properly"); `%22`-only encoding drops the query. Encode the *entire* `_a`/`_g` rison; put a sentinel where the value goes, encode, then swap in `{{value}}` (OSD encodes the substituted value). Basepath `/dashboards` goes in the template and is NOT double-prepended. Verified on OSD 3.5.0.
- **OSD rejects `avg` on a boolean field** even though OpenSearch accepts it — that's why `correct` (boolean, for filtering) ships alongside `correct_int` (integer, for accuracy aggs). A dashboard can import cleanly and still render "invalid field" in every panel; import success ≠ render success (screenshot to confirm).
- **`--runs N` re-runs the same model under one `run_id`** — `run_id`+`model` is not a run key. Docs use `run_index` (or a computed counter for legacy rows) in the `_id`, else repeats collide and silently flatten variance. Guarded by an `indexed == count` assertion on `--recreate`.
- **Index-template priority collision:** a generic `malcolm_ai_benchmarks-*` template at priority 0 collides with a per-benchmark `-routing-*` template. Per-benchmark templates now carry `priority: 200`.

---

## Dev-stack / verification state

- Everything ran + was verified on the **rlyeh-hosted stack** (28 containers) via the carcossa → rlyeh ssh tunnel to the nginx bridge IP; OSD reached through a local header-injecting auth proxy (URL-embedded creds break OSD's own fetch). See `docs/ai-integration/DEV_STACK.md`.
- rlyeh's working tree is **byte-identical** to local for all touched files (verified by md5).
- Live index state after the session: `malcolm_ai_benchmarks-routing-000001` holds **2282 docs** (162-run backfill + the one live phi4 run = 163 runs; `results.jsonl` synced to 163 and the HTML report regenerated).
- The one live phi4 run reinforced the finding: `phi4-q4_K_M` now n=7, all 13/14.

---

## Next session — the integrated RAG

Target: **prop-grounding-0709** (Initiative A), **M1 — tiered grounding** (`docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/`). Planning is complete (all milestones `ready`); execution starts at **M1-I1** (grounding corpus + Tier 0).

Carry-ins that matter:
- **The shared linchpin:** grounding's M2 (corpus-fitness eval + model-fitness matrix) *consumes* `prop-dspy-route-0709` P1 (the eval corpus/scorer harness), which is **not built yet** (that initiative is PARKED). M1 and M3 don't depend on it. The benchmark infra shipped this session (`benchmark_to_opensearch.py` shipping helpers, the index-family pattern, the `_bulk` + saved-object idioms, ADR-008) is directly reusable when that harness lands.
- **Verified execution landmine:** `rag.py`'s `create_knowledge_index()` is a delete-then-put reachable from the MCP tool `build_knowledge_base` — once OQ-002 repoints `_RAG_INDEX` at the grounding index, an operator "rebuild" silently wipes the corpus. M1-I2-03 must neutralize it; M1-I2-06 has the regression test that must fail against today's code.
- OQ resolutions already locked: embedder → `nomic-embed-text` 768-d cosine (mandatory reindex off the 4096-d `l2` vectors); single `malcolm-ai-grounding` index; Tier-0 areas reuse the `config/dashboards/*.yml` split; corpus is **vendored** from Seth's `llm-doc` at a pinned commit (cisagov#964 downgraded to a refresh concern).
- Telemetry now terminates in Malcolm's OpenSearch (`malcolm_ai_traces-*` via Trace Analytics; Langfuse dropped) — the other session's `264f607c` / `21f82ec1`. Grounding's M3 telemetry fact table (`malcolm_ai_telemetry-*`) is a distinct index from both traces and benchmarks.
