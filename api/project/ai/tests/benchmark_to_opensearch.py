"""Ship benchmark results into a dedicated OpenSearch benchmark index.

Two entry points:

* **As a module** — ``benchmark_models.py`` calls :func:`ship_run` after each run
  so results land in OpenSearch live, alongside the ``results.jsonl`` write. Best
  effort: if OpenSearch is unreachable (e.g. the harness is driving a port-forwarded
  Ollama with no cluster in reach) shipping disables itself and the run still writes
  JSONL.
* **As a CLI** — backfill the whole ``benchmark_results/results.jsonl`` history:

      docker exec 31smart_malcolm-api-1 \
          python -m project.ai.tests.benchmark_to_opensearch --recreate

Index topology (see ``docs/adr/008-ai-benchmark-index-topology.md``)
--------------------------------------------------------------------
Results land in ``malcolm_ai_benchmarks-routing-*`` — a DEDICATED benchmark index,
deliberately:

* **NOT** ``malcolm_ai_traces-*`` (the OTel/Data-Prepper span index rendered by Trace
  Analytics). The harness already ships execution *spans* there via
  ``make_tracing_callback``; those are how-the-graph-ran telemetry. Scored *results*
  (route/param accuracy per query) are a fact table, not spans.
* **NOT** the planned runtime ``malcolm_ai_telemetry-*`` fact table
  (``prop-grounding-0709`` M3). That carries live operational events under a 30–90 day
  ISM retention with query redaction; benchmark baselines are dev-produced offline eval
  data that must be retained indefinitely to compare across quarters.

Future benchmarks (corpus-fitness recall@k/MRR/nDCG; the model-fitness matrix with
tok/s + VRAM + hardware class) get sibling ``malcolm_ai_benchmarks-<type>-*`` indices
under the shared ``malcolm_ai_benchmarks-*`` pattern, each with its own mapping and
lifecycle. ``benchmark`` is a keyword discriminator on every doc so a
``malcolm_ai_benchmarks-*`` query can still span them all.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Iterable, Iterator

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from project.ai.tests.benchmark_report import family_of, quant_of  # noqa: E402

LOG = logging.getLogger(__name__)

# This module owns the "routing" benchmark. A sibling benchmark (corpus-fitness,
# model-fitness) would set its own BENCHMARK + PREFIX and reuse the shipping helpers.
BENCHMARK = "routing"
CROSS_PATTERN = "malcolm_ai_benchmarks-*"  # spans every benchmark type
RESULTS = Path(__file__).parent / "benchmark_results" / "results.jsonl"
PREFIX = os.environ.get("AI_BENCHMARK_INDEX_PREFIX", f"malcolm_ai_benchmarks-{BENCHMARK}")
INDEX = f"{PREFIX}-000001"
ALIAS = PREFIX
OS_URL = os.environ.get("OPENSEARCH_URL", "https://opensearch:9200")
CURLRC = os.environ.get(
    "OPENSEARCH_CREDS_CONFIG_FILE", "/var/local/curlrc/.opensearch.primary.curlrc"
)

TEMPLATE = {
    "index_patterns": [f"{PREFIX}-*"],
    # Explicit priority so a per-benchmark template unambiguously wins over any
    # generic malcolm_ai_benchmarks-* fallback that might later be registered.
    # Sibling benchmark templates don't collide (their patterns are disjoint:
    # -routing-* vs -corpus_fitness-*); the collision only arises against a broad
    # -* template, and priority resolves it.
    "priority": 200,
    "template": {
        "settings": {"number_of_shards": 1, "number_of_replicas": 0},
        "mappings": {
            "dynamic": "strict",
            # Mapping version. v2 (M1-I1-05 rev) switched the param signal from a
            # boolean `has_params` + integer `run_param_score` to a field/value-aware
            # FLOAT `param_score` (per-query) + FLOAT `run_param_score` (run-level
            # sum). This is a breaking mapping change: a live `malcolm_ai_benchmarks-
            # routing-*` created under v1 must be DROPPED + recreated (see ensure_index).
            "_meta": {"mapping_version": 2},
            "properties": {
                "@timestamp": {"type": "date"},
                # keyword discriminator so a malcolm_ai_benchmarks-* query can tell
                # this benchmark's docs from a future sibling's.
                "benchmark": {"type": "keyword"},
                "run_id": {"type": "keyword"},
                "model": {"type": "keyword"},
                "family": {"type": "keyword"},
                "quant": {"type": "keyword"},
                "mode": {"type": "keyword"},
                "query": {"type": "keyword"},
                "category": {"type": "keyword"},
                "expected_tool": {"type": "keyword"},
                "got_tool": {"type": "keyword"},
                "correct": {"type": "boolean"},
                # Integer twin of `correct`. OpenSearch will happily avg() a boolean,
                # but OpenSearch Dashboards rejects a boolean field for the Average
                # aggregation ("invalid for use with the Average aggregation"), so every
                # accuracy panel needs a numeric field. Keep both: `correct` drives
                # filtering (`correct:false`), `correct_int` drives the accuracy aggs.
                "correct_int": {"type": "integer"},
                # Field/value-aware per-query param match in [0.0, 1.0] (M1-I1-05
                # rev). Replaces the old boolean `has_params`; a float so panels can
                # avg() it directly, same as `correct_int`.
                "param_score": {"type": "float"},
                "latency_ms": {"type": "integer"},
                "error": {"type": "keyword"},
                # denormalized run-level scores, so run-scoped aggs need no join
                "run_route_score": {"type": "integer"},
                # Run-level param_score is now a FLOAT (sum of per-query partial
                # credit, X/14, parallel to run_route_score) — M1-I1-05 rev.
                "run_param_score": {"type": "float"},
                "run_total": {"type": "integer"},
                "run_avg_ms": {"type": "integer"},
                # `--runs N` re-runs the same model under ONE run_id, so run_id+model
                # does not identify a run. Without this the repeats collide on _id and
                # silently overwrite each other, which would flatten every variance agg.
                "run_index": {"type": "integer"},
                # Cross-links to telemetry (ADR-008). thread_id is the exact join key —
                # LangGraph stamps it onto every span as attributes.thread_id, so a
                # benchmark row and its trace spans share it. trace_id deep-links to the
                # single trace. trace_service (== the span serviceName) is a coarse,
                # always-derivable link that works even for backfilled rows with no
                # captured thread_id/trace_id.
                "thread_id": {"type": "keyword"},
                "trace_id": {"type": "keyword"},
                "trace_service": {"type": "keyword"},
            },
        },
    },
}


def credentials() -> tuple[str, str] | None:
    """OpenSearch (user, password), or None if none can be found. Never raises."""
    user, pw = os.environ.get("OPENSEARCH_USER"), os.environ.get("OPENSEARCH_PASSWORD")
    if user and pw:
        return user, pw
    # The curlrc is curl config format — the value is quoted (`user: "u:p"`). Reuse the
    # parser the rest of the api authenticates with rather than re-deriving the quoting.
    try:
        import malcolm_utils

        creds = malcolm_utils.ParseCurlFile(CURLRC)
        if creds.get("user"):
            return creds["user"], creds["password"]
    except (ImportError, OSError):
        pass
    return None


def _session() -> requests.Session | None:
    creds = credentials()
    if not creds:
        return None
    s = requests.Session()
    s.auth = creds
    s.verify = False
    return s


def run_to_docs(record: dict, run_index: int) -> Iterator[dict]:
    """One in-memory run record -> per-query docs (each carrying its own ``_id``)."""
    # serviceName the harness stamps on this model's spans — coarse but always
    # derivable, so even backfilled rows can link to their traces by service.
    trace_service = f"malcolm-ai-bench-{record['model']}"
    for i, q in enumerate(record["queries"]):
        doc = {
            "_id": f"{record['run_id']}:{record['model']}:{run_index}:{i}",
            "benchmark": BENCHMARK,
            "run_index": run_index,
            "@timestamp": record["timestamp"],
            "run_id": record["run_id"],
            "model": record["model"],
            "family": family_of(record["model"]),
            "quant": quant_of(record["model"]),
            "mode": record.get("mode", "single"),
            "query": q["query"],
            "category": q["category"],
            "expected_tool": q["expected"],
            "got_tool": q["got"] or "(none)",
            "correct": bool(q["correct"]),
            "correct_int": 1 if q["correct"] else 0,
            "latency_ms": int(q["ms"]),
            "error": (q.get("error") or "")[:256],
            "run_route_score": record["route_score"],
            # Run-level param_score is present on every record (int count for legacy
            # runs, float sum for current ones); coerce to float for the new mapping.
            "run_param_score": float(record["param_score"]),
            "run_total": record["total"],
            "run_avg_ms": record["avg_ms"],
            "trace_service": trace_service,
        }
        # Per-query float param_score (M1-I1-05 rev). Present only on rows produced by
        # the current harness — legacy JSONL rows carry a boolean ``has_params`` and no
        # per-query ``param_score``. Omit when absent (mirroring thread_id/trace_id
        # below) so a backfill of the historical results.jsonl leaves the field null
        # rather than KeyError-ing or fabricating a 0.0 that would skew param aggs.
        if "param_score" in q:
            doc["param_score"] = float(q["param_score"])
        # Exact cross-links, present only on rows produced by the current harness
        # (legacy JSONL predates thread_id/trace_id capture). Omit when absent so a
        # backfilled row leaves the fields null rather than empty-string.
        if q.get("thread_id"):
            doc["thread_id"] = q["thread_id"]
        if q.get("trace_id"):
            doc["trace_id"] = q["trace_id"]
        yield doc


def docs_from_jsonl(path: Path) -> Iterator[dict]:
    """Backfill source: yield docs for every record in a results.jsonl history.

    Prefers each record's own ``run_index`` (written by the current harness) and
    falls back to a computed per-(run_id, model) counter for legacy records that
    predate the field, so repeats never collide on ``_id``.
    """
    seen: dict[tuple[str, str], int] = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        key = (r["run_id"], r["model"])
        computed = seen.get(key, 0)
        seen[key] = computed + 1
        run_index = r.get("run_index", computed)
        yield from run_to_docs(r, run_index)


def ensure_index(session: requests.Session, recreate: bool = False) -> None:
    """Register the template and the concrete index + write alias (idempotent).

    NOTE (M1-I1-05 rev): the mapping went from boolean `has_params` + integer
    `run_param_score` to FLOAT `param_score` + FLOAT `run_param_score` (mapping
    _meta.mapping_version 1 -> 2). OpenSearch will NOT change an existing field's
    type in place, so a `malcolm_ai_benchmarks-routing-*` index created under the
    old mapping MUST be dropped and recreated before the next run — updating the
    template alone is not enough. The index is disposable dev-only benchmark data
    (ADR-008), so backfill from results.jsonl via ``--recreate`` (which deletes +
    rebuilds the index) after this lands.
    """
    r = session.put(f"{OS_URL}/_index_template/{PREFIX}", json=TEMPLATE, timeout=30)
    r.raise_for_status()
    if recreate:
        session.delete(f"{OS_URL}/{INDEX}", timeout=30)
    r = session.put(
        f"{OS_URL}/{INDEX}",
        json={"aliases": {ALIAS: {"is_write_index": True}}},
        timeout=30,
    )
    if r.status_code not in (200, 201) and "already_exists" not in r.text:
        r.raise_for_status()


def bulk_ship(session: requests.Session, docs: Iterable[dict]) -> int:
    """Bulk-index ``docs`` into the write alias. Returns the count sent."""
    body, n = [], 0
    for d in docs:
        body.append(json.dumps({"index": {"_index": ALIAS, "_id": d.pop("_id")}}))
        body.append(json.dumps(d))
        n += 1
    if not n:
        return 0
    r = session.post(
        f"{OS_URL}/_bulk",
        data="\n".join(body) + "\n",
        headers={"Content-Type": "application/x-ndjson"},
        timeout=180,
    )
    r.raise_for_status()
    res = r.json()
    if res.get("errors"):
        bad = [i for i in res["items"] if i.get("index", {}).get("error")][:3]
        raise RuntimeError(f"bulk had errors, first: {json.dumps(bad, indent=2)}")
    return n


# --- live path (called by benchmark_models.py per run) ----------------------

# Cache the session + first-use index bootstrap across a sweep, and latch OFF
# permanently on the first failure so a run against an unreachable cluster logs
# once and then stays quiet.
_state: dict = {"session": None, "enabled": None}


def ship_run(record: dict) -> int | None:
    """Best-effort: ship one in-memory run record to OpenSearch.

    Returns the number of docs indexed, or None if shipping is disabled/failed.
    Never raises — a benchmark run must not die because a cluster is unreachable.
    """
    if _state["enabled"] is False:
        return None
    try:
        if _state["session"] is None:
            session = _session()
            if session is None:
                LOG.warning(
                    "benchmark OpenSearch shipping disabled: no credentials "
                    "(set OPENSEARCH_USER/PASSWORD or mount %s)", CURLRC
                )
                _state["enabled"] = False
                return None
            ensure_index(session)
            _state["session"] = session
            _state["enabled"] = True
        n = bulk_ship(_state["session"], run_to_docs(record, record.get("run_index", 0)))
        _state["session"].post(f"{OS_URL}/{ALIAS}/_refresh", timeout=30)
        return n
    except Exception as e:  # noqa: BLE001 — best-effort by contract
        LOG.warning(
            "benchmark OpenSearch shipping disabled after error (%s); "
            "JSONL output is unaffected", e
        )
        _state["enabled"] = False
        return None


# --- backfill path (CLI) ----------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument(
        "--recreate",
        action="store_true",
        help="delete and rebuild the benchmark index (safe: it holds only benchmark data)",
    )
    args = ap.parse_args()

    session = _session()
    if session is None:
        raise SystemExit(f"no OpenSearch credentials in env or {CURLRC}")

    ensure_index(session, recreate=args.recreate)
    print(f"index template {PREFIX} + {INDEX} (write alias {ALIAS}) ready")

    n = bulk_ship(session, docs_from_jsonl(args.results))
    session.post(f"{OS_URL}/{INDEX}/_refresh", timeout=30)
    cnt = session.get(f"{OS_URL}/{ALIAS}/_count", timeout=30).json()["count"]
    print(f"indexed {n} docs; {ALIAS} now holds {cnt}")
    if args.recreate and cnt != n:
        raise SystemExit(
            f"FAIL: sent {n} docs but the index holds {cnt} — _id collisions are "
            f"silently overwriting rows, and every aggregation below would be wrong."
        )


if __name__ == "__main__":
    main()
