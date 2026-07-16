#!/usr/bin/env python3
"""Offline **tier-attribution** emitter — the corpus-fitness sweep's tier signal
projected into telemetry-schema-shaped documents (prop-grounding-0709 M2-I1-05,
the tier-attribution half of proposal ``P3.3``).

What this module does
---------------------
The N×M corpus-fitness sweep (``corpus_fitness_sweep.run_sweep``) appends one
``corpus_fitness/1.0`` record per (format × model × query) cell to
``benchmark_results/corpus_fitness.jsonl``. Each carries the tier triple
``tier_hit`` / ``tier_expected`` / ``tier_correct`` already computed by the
judge-free scorer (``corpus_fitness_scorer.score_query`` — M2-I1-03 computes it
via the OQ-007 eval-corpus join; **this module only emits it**). This module:

1. **Projects** those per-cell records into small tier-attribution telemetry
   documents (:func:`project_tier_attribution`), each validated against the
   :class:`TierAttributionDoc` pydantic model (the ``"1"|"2"|"none"`` enums +
   ``tier_correct: bool``). Cells that recorded an ``error`` carry no tier
   signal and are skipped (and counted).
2. **Ships** those documents (:func:`ship_tier_attribution`) to the
   ``malcolm_ai_benchmarks-corpus_fitness-*`` benchmark index — the
   ADR-008-reserved offline benchmark sibling of the routing benchmark index —
   by **reusing** ``benchmark_to_opensearch``'s ``credentials()`` / ``_session()``
   helpers (consume, never fork) and mirroring its template-PUT + bulk-index +
   self-disable-when-no-cluster pattern.

The OQ-007 shared-definition guarantee (offline mirror of runtime telemetry)
----------------------------------------------------------------------------
These documents are the **offline mirror** of the runtime
``malcolm_ai_telemetry-*`` tier fields. Per the OQ-007 resolution
(2026-07-13, rcooley), the tier-attribution signal has ONE definition shared
across the offline eval (here) and the runtime telemetry (M3):

* ``tier_hit``      — keyword, allowed ``"1" | "2" | "none"`` (which tier
  answered; ``"none"`` = the gold UUID was not reachable / missed).
* ``tier_expected`` — keyword, allowed ``"1" | "2" | "none"``; the **eval-corpus
  join label** authored in ``M2-I1-01`` (``CorpusFitnessRecord.tier_expected``),
  **joined on — never inferred by a runtime heuristic**.
* ``tier_correct``  — boolean, the deterministic ``tier_hit == tier_expected``.

**M3-I1-01's ``malcolm_ai_telemetry-*`` mapping mirrors these three fields with
the identical enum/types.** Same field semantics, same allowed values — so an
offline row emitted here and a runtime row emitted by M3 are apples-to-apples.
The two homes differ only by index: the offline docs land in the benchmark
family (``malcolm_ai_benchmarks-corpus_fitness-*``, this module) and the runtime
docs in ``malcolm_ai_telemetry-*`` (M3-owned; this module does **not** create or
touch it). This shared definition is written down in
``corpus_fitness/TIER_TELEMETRY_CONTRACT.md``.

Consume, never fork
-------------------
This module modifies **none** of ``corpus_fitness_sweep.py`` /
``corpus_fitness_scorer.py`` / ``benchmark_to_opensearch.py`` / ``rag.py``. It
imports ``benchmark_to_opensearch``'s shipping helpers and reads
``corpus_fitness.jsonl``. New file only.

Index topology
--------------
Per ``docs/adr/008-ai-benchmark-index-topology.md``, offline benchmark baselines
live under the shared ``malcolm_ai_benchmarks-*`` pattern with a per-type sibling
index. The routing benchmark owns ``malcolm_ai_benchmarks-routing-*``; this is
the reserved corpus-fitness sibling ``malcolm_ai_benchmarks-corpus_fitness-*``,
with its OWN explicit mapping. It is deliberately **not** the runtime
``malcolm_ai_telemetry-*`` fact table (M3): offline eval baselines are retained
indefinitely to compare across quarters, runtime telemetry rides a 30–90d ISM
retention. A ``benchmark`` keyword discriminator on every doc keeps a
``malcolm_ai_benchmarks-*`` cross-query able to tell this sibling's rows apart.
"""

from __future__ import annotations

import argparse
import datetime
import json
import logging
import os
import sys
from pathlib import Path
from typing import Iterable, Iterator

from pydantic import BaseModel, ConfigDict, Field
from typing_extensions import Literal

# Make ``project.ai.*`` importable when invoked from ``api/`` (PYTHONPATH=.) or
# from the repo root. Mirrors the sweep / benchmark_to_opensearch path shim.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

# Reuse (consume, never fork) the routing benchmark shipper's OpenSearch
# credential + session helpers. These already implement the "no creds -> no
# session -> shipping self-disables" behavior we mirror below.
from project.ai.tests.benchmark_to_opensearch import (  # noqa: E402
    OS_URL as _DEFAULT_OS_URL,
)
from project.ai.tests.benchmark_to_opensearch import (  # noqa: E402
    _session,
    credentials,
)

LOG = logging.getLogger(__name__)

__all__ = [
    "BENCHMARK",
    "PREFIX",
    "INDEX",
    "ALIAS",
    "TEMPLATE",
    "TierAttributionDoc",
    "project_tier_attribution",
    "ship_tier_attribution",
    "credentials",
    "main",
]

# --------------------------------------------------------------------------
# Index topology (the corpus_fitness sibling of the routing benchmark index)
# --------------------------------------------------------------------------

#: This module owns the "corpus_fitness" offline benchmark. Its own BENCHMARK +
#: PREFIX; it reuses the routing shipper's session/credential helpers only.
BENCHMARK = "corpus_fitness"
CROSS_PATTERN = "malcolm_ai_benchmarks-*"  # spans every benchmark type
PREFIX = os.environ.get(
    "AI_BENCHMARK_INDEX_PREFIX", f"malcolm_ai_benchmarks-{BENCHMARK}"
)
INDEX = f"{PREFIX}-000001"
ALIAS = PREFIX
OS_URL = os.environ.get("OPENSEARCH_URL", _DEFAULT_OS_URL)

#: Default corpus-fitness record schema tag (mirrors ``corpus_fitness_sweep.SCHEMA``);
#: used only as the ``corpus_fitness_version`` fallback when a record predates it.
CORPUS_FITNESS_SCHEMA = "corpus_fitness/1.0"

#: The default corpus-fitness JSONL sink written by the sweep.
RESULTS = (
    Path(__file__).resolve().parent.parent
    / "benchmark_results" / "corpus_fitness.jsonl"
)

TEMPLATE = {
    "index_patterns": [f"{PREFIX}-*"],
    # Explicit priority so this per-benchmark template unambiguously wins over any
    # generic malcolm_ai_benchmarks-* fallback. Sibling benchmark templates don't
    # collide (patterns are disjoint: -routing-* vs -corpus_fitness-*); a collision
    # only arises against a broad -* template, and priority resolves it.
    "priority": 200,
    "template": {
        "settings": {"number_of_shards": 1, "number_of_replicas": 0},
        "mappings": {
            "dynamic": "strict",
            "_meta": {"mapping_version": 1, "mirrors": "malcolm_ai_telemetry-*"},
            "properties": {
                "@timestamp": {"type": "date"},
                # keyword discriminator so a malcolm_ai_benchmarks-* query can tell
                # this benchmark's docs from the routing sibling's (ADR-008).
                "benchmark": {"type": "keyword"},
                # --- the OQ-007 shared tier triple: byte-for-byte the field
                # names/types M3-I1-01's malcolm_ai_telemetry-* mapping carries,
                # so offline (here) <-> runtime (M3) rows are apples-to-apples. ---
                "tier_hit": {"type": "keyword"},        # "1" | "2" | "none"
                "tier_expected": {"type": "keyword"},   # "1" | "2" | "none"
                "tier_correct": {"type": "boolean"},    # tier_hit == tier_expected
                # --- offline context needed to compare cells ---
                "format_id": {"type": "keyword"},
                "model": {"type": "keyword"},
                "query_id": {"type": "keyword"},
                "run_id": {"type": "keyword"},
                "corpus_fitness_version": {"type": "keyword"},
            },
        },
    },
}


# --------------------------------------------------------------------------
# The tier-attribution telemetry document (the shared-definition contract)
# --------------------------------------------------------------------------


#: The allowed tier enum, identical for tier_hit and tier_expected, mirrored by
#: M3-I1-01's malcolm_ai_telemetry-* mapping (OQ-007). Also
#: ``corpus_fitness_loader.TIER_EXPECTED_VALUES``.
TIER_VALUES = ("1", "2", "none")


class TierAttributionDoc(BaseModel):
    """One offline tier-attribution telemetry document.

    Carries the OQ-007 shared tier triple plus the offline context (which
    format/model/query/run produced it) needed to compare cells. The enums +
    ``tier_correct: bool`` are the exact contract M3-I1-01's runtime
    ``malcolm_ai_telemetry-*`` mapping mirrors — validation here is what keeps
    the offline mirror honest.
    """

    model_config = ConfigDict(extra="forbid")

    #: Which tier answered ("none" = the gold was not reachable / missed).
    tier_hit: Literal["1", "2", "none"]
    #: The eval-corpus join label from M2-I1-01 (joined on, never inferred).
    tier_expected: Literal["1", "2", "none"]
    #: Deterministic tier_hit == tier_expected.
    tier_correct: bool
    #: The N-axis format variant id.
    format_id: str
    #: The M-axis model catalog id.
    model: str
    #: The corpus-fitness gold record id.
    query_id: str
    #: The sweep run id (a wall-clock stamp shared by every cell of one sweep).
    run_id: str
    #: The corpus-fitness record schema/version this cell was scored under.
    corpus_fitness_version: str = Field(default=CORPUS_FITNESS_SCHEMA)


# --------------------------------------------------------------------------
# Projection: sweep records -> validated tier-attribution documents
# --------------------------------------------------------------------------


def project_tier_attribution(records: Iterable[dict]) -> list[dict]:
    """Project the sweep's per-cell records into tier-attribution documents.

    For each ``corpus_fitness/1.0`` record (as produced by
    ``corpus_fitness_sweep.run_sweep``) build a :class:`TierAttributionDoc` from
    its tier triple + offline context and return the validated ``model_dump()``
    dicts. A cell that recorded an ``error`` has no meaningful tier signal (the
    model call or model build failed), so it is **skipped and counted** — a
    failed cell must not contribute a tier-attribution fact.

    Parameters
    ----------
    records
        An iterable of sweep ``corpus_fitness/1.0`` record dicts.

    Returns
    -------
    list[dict]
        One validated tier-attribution document per non-error record, in input
        order. The skip count is logged at INFO.

    Raises
    ------
    pydantic.ValidationError
        If a (non-error) record carries a tier value outside ``"1"|"2"|"none"``
        or a non-boolean ``tier_correct`` — validation is deliberately strict so
        a malformed cell fails loudly rather than shipping a bad tier fact.
    """
    docs: list[dict] = []
    skipped = 0
    for rec in records:
        if rec.get("error"):
            skipped += 1
            continue
        doc = TierAttributionDoc(
            tier_hit=rec["tier_hit"],
            tier_expected=rec["tier_expected"],
            tier_correct=rec["tier_correct"],
            format_id=rec["format_id"],
            model=rec["model"],
            query_id=rec["query_id"],
            run_id=rec["run_id"],
            corpus_fitness_version=rec.get("schema", CORPUS_FITNESS_SCHEMA),
        )
        docs.append(doc.model_dump())
    if skipped:
        LOG.info(
            "tier-attribution: skipped %d error cell(s) with no tier signal", skipped
        )
    return docs


def project_from_jsonl(path: str | Path) -> list[dict]:
    """Read a ``corpus_fitness.jsonl`` sweep sink and project every record."""
    path = Path(path)
    records = (
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )
    return project_tier_attribution(records)


# --------------------------------------------------------------------------
# Shipper (mirror benchmark_to_opensearch: template PUT + bulk + self-disable)
# --------------------------------------------------------------------------


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _ensure_index(session, os_url: str) -> None:
    """Register the template + concrete index + write alias (idempotent).

    Mirrors ``benchmark_to_opensearch.ensure_index`` for the corpus_fitness
    sibling index. Does NOT ``--recreate`` (the offline tier facts are additive
    + deterministically keyed, so there is no destructive-reindex path here).
    """
    r = session.put(f"{os_url}/_index_template/{PREFIX}", json=TEMPLATE, timeout=30)
    r.raise_for_status()
    r = session.put(
        f"{os_url}/{INDEX}",
        json={"aliases": {ALIAS: {"is_write_index": True}}},
        timeout=30,
    )
    if r.status_code not in (200, 201) and "already_exists" not in r.text:
        r.raise_for_status()


def _bulk_iter(docs: Iterable[dict]) -> Iterator[tuple[str, dict]]:
    """Yield ``(_id, doc)`` for each doc, stamping the index envelope fields.

    The natural key of a tier-attribution fact is
    ``(run_id, format_id, model, query_id)``; the tier triple is deterministic
    for a cell, so keying on it dedups identical ``runs`` repeats by overwrite
    (idempotent) rather than double-counting them.
    """
    for d in docs:
        doc = dict(d)
        doc.setdefault("@timestamp", _now_iso())
        doc.setdefault("benchmark", BENCHMARK)
        _id = f"{doc['run_id']}:{doc['format_id']}:{doc['model']}:{doc['query_id']}"
        yield _id, doc


def _bulk_ship(session, docs: Iterable[dict], os_url: str) -> int:
    """Bulk-index ``docs`` into the write alias. Returns the count sent."""
    body, n = [], 0
    for _id, doc in _bulk_iter(docs):
        body.append(json.dumps({"index": {"_index": ALIAS, "_id": _id}}))
        body.append(json.dumps(doc))
        n += 1
    if not n:
        return 0
    r = session.post(
        f"{os_url}/_bulk",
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


def ship_tier_attribution(docs, *, session=None, os_url: str | None = None) -> dict:
    """Ship tier-attribution documents to ``malcolm_ai_benchmarks-corpus_fitness-*``.

    Best-effort, mirroring ``benchmark_to_opensearch``'s "self-disables when no
    cluster" contract: if no session can be built (no credentials) or the
    cluster is unreachable / any I/O raises, this **returns a "skipped" status
    and never raises** — an eval report must not die because a cluster is
    absent.

    Parameters
    ----------
    docs
        Tier-attribution document dicts (as returned by
        :func:`project_tier_attribution`).
    session
        An injected ``requests.Session`` (tests inject a fake; a real caller
        omits it and one is built from ``benchmark_to_opensearch._session()``).
        An injected session is **not** closed here; a self-built one is.
    os_url
        Override the OpenSearch base URL (defaults to :data:`OS_URL`).

    Returns
    -------
    dict
        Status summary: ``{"status": "shipped"|"skipped", "shipped": int,
        "index": str, "alias": str, "reason": str?}``.
    """
    os_url = os_url or OS_URL
    docs = list(docs)
    own_session = False
    if session is None:
        session = _session()
        own_session = True
    if session is None:
        # No credentials -> no session -> shipping self-disables cleanly.
        LOG.info(
            "tier-attribution shipping disabled: no OpenSearch credentials "
            "(set OPENSEARCH_USER/PASSWORD or mount the curlrc)"
        )
        return {
            "status": "skipped",
            "reason": "no cluster (no credentials)",
            "shipped": 0,
            "index": INDEX,
            "alias": ALIAS,
        }
    try:
        _ensure_index(session, os_url)
        n = _bulk_ship(session, docs, os_url)
        session.post(f"{os_url}/{ALIAS}/_refresh", timeout=30)
        return {
            "status": "shipped",
            "shipped": n,
            "index": INDEX,
            "alias": ALIAS,
        }
    except Exception as e:  # noqa: BLE001 — best-effort by contract; never raise
        LOG.warning(
            "tier-attribution shipping disabled after error (%s); "
            "no cluster write, JSONL/report is unaffected", e
        )
        return {
            "status": "skipped",
            "reason": f"error: {e}",
            "shipped": 0,
            "index": INDEX,
            "alias": ALIAS,
        }
    finally:
        if own_session and session is not None:
            try:
                session.close()
            except Exception:  # noqa: BLE001 — teardown best-effort
                pass


# --------------------------------------------------------------------------
# CLI: project the sweep sink -> tier docs -> ship (self-disables offline)
# --------------------------------------------------------------------------


def main(argv=None) -> dict:
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="project + count only; do not ship to OpenSearch",
    )
    args = ap.parse_args(argv)

    docs = project_from_jsonl(args.results)
    LOG.info("projected %d tier-attribution documents from %s", len(docs), args.results)
    if args.dry_run:
        status = {"status": "dry-run", "shipped": 0, "projected": len(docs)}
    else:
        status = ship_tier_attribution(docs)
        status["projected"] = len(docs)
    print(json.dumps(status), flush=True)
    return status


if __name__ == "__main__":
    main()
