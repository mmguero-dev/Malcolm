"""Read-side telemetry introspection (prop-grounding-0709/P5.3, issue M3-I2-04).

The write-only counterpart is :mod:`project.ai.agent.telemetry_drain`; this
module is the **read** path over the same ``malcolm_ai_telemetry-*`` fact
table. It answers exactly one question for the agent — *"has this query been
seen before, and which tier answered?"* — by hashing the natural-language
query and searching for prior documents that carry the same ``query_hash``.

Why a separate module (not an addition to ``telemetry_drain``)
-------------------------------------------------------------

The drain is deliberately **write-only**: it projects the audit trail into
documents and bulk-writes them, never reads. Folding a reader into it would
blur that seam. This module keeps the read side isolated so the drain stays a
one-way producer and this stays a one-way consumer.

⚠️ ONE HASHER, NOT TWO
----------------------

The query is hashed with :func:`telemetry_drain.hash_query` — the **same**
function the drain used to stamp ``query_hash`` on every row (M3-I2-01). This
is load-bearing: a second hasher that normalized differently (e.g. skipped the
``.strip().lower()``) would compute a digest that **never matches** what the
drain wrote, so "seen this query before?" would silently always answer "no".
The reuse is imported, not re-implemented, precisely so the two cannot drift.

⚠️ THE RAW QUERY TEXT IS NEVER RETURNED OR LOGGED
-------------------------------------------------

The whole point of hashing (M3-I2-01, the P5.3 PII guarantee) is that the raw
query string is never persisted. This reader honours the same contract on the
way back out: the returned summary carries only the 64-char ``query_hash``
digest and aggregate counts, never the query text, and log lines reference the
hash, never the query.

Read style
----------

Mirrors the injectable-IO shape of ``telemetry_drain.drain_audit_trail`` and
the OpenSearch read helpers in ``project.ai.rag`` (module-level connection
settings + ``httpx.AsyncClient(verify=..., auth=..., timeout=...)``):

* :func:`query_telemetry_history` is **best-effort and never raises** — per
  OQ-006 the telemetry index is co-located on Malcolm's own OpenSearch, whose
  degradation is an explicitly accepted coupling. A cluster that is down, a
  404 (the index does not exist yet), or a malformed response all degrade to a
  clean "not seen" / "unavailable" summary rather than an exception into the
  agent's hot path.
* The ``client`` parameter is the IO seam: inject an ``httpx.AsyncClient``-
  shaped object and this function performs no connection setup of its own —
  the same seam ``drain_audit_trail`` exposes, and the surface the hermetic
  tests drive.
"""
from __future__ import annotations

import logging
from typing import Any

from ..connections import (
    OPENSEARCH_AUTH as _OS_AUTH,
    OPENSEARCH_URL as _OS_URL,
    OPENSEARCH_VERIFY_SSL as _OS_VERIFY,
)
from .telemetry_drain import hash_query, telemetry_alias

__all__ = [
    "query_telemetry_history",
    "telemetry_read_index",
]

logger = logging.getLogger(__name__)


def telemetry_read_index() -> str:
    """The index pattern to read prior telemetry from.

    Reads across **every** rolled index (``{prefix}-000001``, ``-000002`` …),
    not just the current write index, so "seen this query before?" dedups over
    the full retained history rather than only the newest segment. Derived from
    the same :func:`telemetry_drain.telemetry_alias` the drain writes through,
    so the read and write targets cannot drift: the write alias is the bare
    prefix, and the concrete indices behind it are ``{prefix}-00000N`` — which
    ``{prefix}-*`` matches (and is exactly the ``malcolm_ai_telemetry-*``
    index-pattern the M3-I2-03/04 dashboards render).
    """
    return f"{telemetry_alias()}-*"


def _not_seen(query_hash: str | None, status: str = "not_seen") -> dict[str, Any]:
    """A clean "never seen" summary. Carries the hash (never the raw query)."""
    return {
        "query_hash": query_hash,
        "seen_count": 0,
        "tiers": {},
        "last_seen": None,
        "status": status,
    }


def _history_body(query_hash: str) -> dict[str, Any]:
    """The OpenSearch search body: an exact ``query_hash`` term match plus the
    dedup aggregations. ``size: 0`` — we want the counts, not the documents (and
    fetching ``_source`` could surface ``params_redacted`` we have no need for).
    ``track_total_hits`` so ``seen_count`` is exact past the 10k default.
    """
    return {
        "size": 0,
        "track_total_hits": True,
        # Exact match on the keyword join key M3-I2-01 stamped. This term value
        # IS hash_query(query); breaking the hash reuse changes this key and the
        # search stops matching what the drain wrote.
        "query": {"term": {"query_hash": query_hash}},
        "aggs": {
            # Which tier answered, across all prior occurrences of this query.
            "tiers": {"terms": {"field": "tier_hit", "size": 10}},
            # Most-recent occurrence timestamp.
            "last_seen": {"max": {"field": "@timestamp"}},
        },
    }


def _interpret_history_response(resp: Any, query_hash: str) -> dict[str, Any]:
    """Project a ``_search`` response into the dedup summary (never raises).

    A 404 means the telemetry index does not exist yet — a legitimate "never
    seen", not an error. Any other non-2xx, or an undecodable body, degrades to
    ``status: "unavailable"`` with ``seen_count: 0`` (we genuinely do not know,
    and say so rather than fabricating a zero-that-reads-as-a-measurement).
    """
    status = getattr(resp, "status_code", None)
    if status == 404:
        return _not_seen(query_hash)
    if status not in (200, 201):
        logger.warning(
            "telemetry history query: search failed HTTP %s (hash %s)",
            status,
            query_hash[:12] if query_hash else None,
        )
        return _not_seen(query_hash, status="unavailable")

    try:
        payload = resp.json()
    except Exception:  # noqa: BLE001 — best-effort read, never raises
        return _not_seen(query_hash, status="unavailable")
    if not isinstance(payload, dict):
        return _not_seen(query_hash, status="unavailable")

    total = payload.get("hits", {}).get("total", {})
    seen_count = total.get("value", 0) if isinstance(total, dict) else 0

    aggs = payload.get("aggregations", {}) or {}
    buckets = aggs.get("tiers", {}).get("buckets", []) or []
    tiers = {
        b["key"]: b["doc_count"]
        for b in buckets
        if isinstance(b, dict) and "key" in b and "doc_count" in b
    }
    last_seen = aggs.get("last_seen", {}).get("value_as_string")

    return {
        "query_hash": query_hash,
        "seen_count": seen_count,
        "tiers": tiers,
        "last_seen": last_seen,
        "status": "ok",
    }


async def query_telemetry_history(
    query: str | None,
    *,
    index: str | None = None,
    client: Any = None,
    timeout: float = 15.0,
) -> dict[str, Any]:
    """Has this query been seen before, and which tier answered? (M3-I2-04).

    Hashes ``query`` with :func:`telemetry_drain.hash_query` (the **same**
    hasher the drain wrote with) and searches ``malcolm_ai_telemetry-*`` for
    prior documents carrying that ``query_hash``.

    **Best-effort by contract: never raises.** OpenSearch down / unreachable, a
    404 (index absent), or a malformed response all degrade to a clean summary
    rather than an exception — telemetry introspection must never break the
    agent's turn (OQ-006 same-cluster coupling, explicitly accepted).

    Parameters
    ----------
    query:
        The natural-language query to look up. ``None`` / empty / whitespace-only
        short-circuits to a "not seen" summary **without touching OpenSearch**
        (there is nothing to hash — matching :func:`hash_query`'s null rule).
    index:
        Override the read index pattern (defaults to :func:`telemetry_read_index`).
    client:
        Inject an ``httpx.AsyncClient``-shaped object. The IO seam — supply it
        and this function performs no connection setup of its own.
    timeout:
        Per-request timeout, matching ``project.ai.rag``'s 15s reads.

    Returns
    -------
    ``{"query_hash": str|None, "seen_count": int, "tiers": {tier: count},
    "last_seen": str|None, "status": "ok"|"not_seen"|"unavailable"}``.

    **The raw query text is never present in the return value or the logs** —
    only its digest and aggregate counts.
    """
    query_hash = hash_query(query)
    if query_hash is None:
        # Nothing to look up; no OpenSearch call at all.
        return _not_seen(query_hash)

    target = index or telemetry_read_index()
    body = _history_body(query_hash)
    headers = {"Content-Type": "application/json"}

    try:
        if client is not None:
            resp = await client.post(
                f"/{target}/_search", json=body, headers=headers
            )
            return _interpret_history_response(resp, query_hash)

        import httpx  # noqa: PLC0415 — lazy, mirrors rag.py / telemetry_drain

        async with httpx.AsyncClient(
            verify=_OS_VERIFY, auth=_OS_AUTH, timeout=timeout
        ) as http:
            resp = await http.post(
                f"{_OS_URL}/{target}/_search", json=body, headers=headers
            )
            return _interpret_history_response(resp, query_hash)
    except Exception:  # noqa: BLE001 — telemetry read never breaks the graph
        logger.warning(
            "telemetry history query failed (hash %s); degrading to not-seen",
            query_hash[:12],
        )
        return _not_seen(query_hash, status="unavailable")
