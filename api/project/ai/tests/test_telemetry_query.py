"""Hermetic tests for the read-side telemetry introspection tool (M3-I2-04).

The tool's OpenSearch read is a live surface, so these tests drive it against a
mocked client and assert the properties that a live-only test could not (and
that the M3 ``feedback_hermetic_test_blind_spots`` species-1 trap warns about:
a seam always injected under test is never tested). Specifically:

* the query is hashed with the **same** ``hash_query`` the drain wrote with —
  the search term equals ``hash_query(query)`` exactly, so two queries that
  differ only in case/whitespace collide on one ``query_hash`` key. **This is
  the mutation seam:** break the hash reuse (a second, differently-normalizing
  hasher) and the term key stops matching what the drain wrote — the assertion
  fails;
* a not-seen query returns ``seen_count == 0`` cleanly (no error);
* an empty / whitespace query short-circuits without touching OpenSearch;
* the raw query text is never present in the return value;
* a 404 (index absent) and an OpenSearch outage both degrade cleanly, never
  raising into the agent's turn.

Repo convention: explicit ``asyncio.run(...)`` per coroutine — NO
``pytest-asyncio`` (a plugin-less async test that never actually runs is a
false green).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys

import pytest

_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from project.ai.agent import telemetry_query as tq  # noqa: E402
from project.ai.agent.telemetry_drain import hash_query  # noqa: E402


# --- test doubles ----------------------------------------------------------


class _FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200):
        self._payload = payload
        self.status_code = status_code
        self.text = json.dumps(payload)

    def json(self) -> dict:
        return self._payload


class _RecordingClient:
    """An ``httpx.AsyncClient``-shaped double that records every POST."""

    def __init__(self, response: _FakeResponse | None = None, raises: Exception | None = None):
        self._response = response
        self._raises = raises
        self.calls: list[dict] = []

    async def post(self, url, *, json=None, headers=None):
        self.calls.append({"url": url, "json": json, "headers": headers})
        if self._raises is not None:
            raise self._raises
        return self._response


def _hits(total: int, tier_buckets: list[dict], last_seen: str | None) -> dict:
    return {
        "hits": {"total": {"value": total, "relation": "eq"}},
        "aggregations": {
            "tiers": {"buckets": tier_buckets},
            "last_seen": {"value": 1.0 if last_seen else None, "value_as_string": last_seen}
            if last_seen
            else {"value": None},
        },
    }


# --- the mutation seam: hash reuse -----------------------------------------


def test_search_term_equals_hash_query_exactly():
    """The tool hashes with the SAME hash_query the drain wrote with.

    MUTATION: replace the reused ``hash_query`` with any hasher that normalizes
    differently (e.g. raw sha256 without ``.strip().lower()``) and this term no
    longer equals ``hash_query(query)`` — the search would never match the
    drain's rows and this test fails.
    """
    client = _RecordingClient(_FakeResponse(_hits(0, [], None)))
    query = "DNS Tunneling"
    asyncio.run(tq.query_telemetry_history(query, client=client))

    assert len(client.calls) == 1
    body = client.calls[0]["json"]
    term = body["query"]["term"]["query_hash"]
    assert term == hash_query(query)
    # And it is genuinely the normalized digest, not the raw-text digest.
    assert term == hashlib.sha256(query.strip().lower().encode()).hexdigest()
    assert term != hashlib.sha256(query.encode()).hexdigest()


def test_case_and_whitespace_variants_collide_on_one_key():
    """Identical intent → identical query_hash key (the dedup guarantee)."""
    a = _RecordingClient(_FakeResponse(_hits(0, [], None)))
    b = _RecordingClient(_FakeResponse(_hits(0, [], None)))
    asyncio.run(tq.query_telemetry_history("DNS Tunneling", client=a))
    asyncio.run(tq.query_telemetry_history("   dns tunneling  ", client=b))
    assert (
        a.calls[0]["json"]["query"]["term"]["query_hash"]
        == b.calls[0]["json"]["query"]["term"]["query_hash"]
    )


def test_search_targets_the_full_rolled_index_pattern():
    """Reads the ``*`` pattern (all rolled indices), not the bare write alias."""
    client = _RecordingClient(_FakeResponse(_hits(0, [], None)))
    asyncio.run(tq.query_telemetry_history("anything", client=client))
    assert client.calls[0]["url"] == f"/{tq.telemetry_read_index()}/_search"
    assert tq.telemetry_read_index().endswith("-*")


def test_search_body_requests_counts_not_documents():
    """size:0 + track_total_hits — we want the dedup counts, not _source rows."""
    client = _RecordingClient(_FakeResponse(_hits(0, [], None)))
    asyncio.run(tq.query_telemetry_history("q", client=client))
    body = client.calls[0]["json"]
    assert body["size"] == 0
    assert body["track_total_hits"] is True
    assert set(body["aggs"]) == {"tiers", "last_seen"}
    assert body["aggs"]["tiers"]["terms"]["field"] == "tier_hit"


# --- the dedup summary shape -----------------------------------------------


def test_seen_query_returns_dedup_summary():
    payload = _hits(
        3,
        [{"key": "1", "doc_count": 2}, {"key": "2", "doc_count": 1}],
        "2026-07-16T12:00:00.000Z",
    )
    client = _RecordingClient(_FakeResponse(payload))
    result = asyncio.run(tq.query_telemetry_history("dns tunneling", client=client))
    assert result["query_hash"] == hash_query("dns tunneling")
    assert result["seen_count"] == 3
    assert result["tiers"] == {"1": 2, "2": 1}
    assert result["last_seen"] == "2026-07-16T12:00:00.000Z"
    assert result["status"] == "ok"


def test_not_seen_query_returns_clean_zero():
    client = _RecordingClient(_FakeResponse(_hits(0, [], None)))
    result = asyncio.run(tq.query_telemetry_history("never asked this", client=client))
    assert result["seen_count"] == 0
    assert result["tiers"] == {}
    assert result["last_seen"] is None
    assert result["status"] == "ok"  # a real search that found nothing
    assert result["query_hash"] == hash_query("never asked this")


# --- PII: the raw query never comes back -----------------------------------


def test_raw_query_text_is_never_returned():
    secret = "exfiltrate customer PII to 10.0.0.9"
    payload = _hits(1, [{"key": "1", "doc_count": 1}], "2026-07-16T00:00:00.000Z")
    client = _RecordingClient(_FakeResponse(payload))
    result = asyncio.run(tq.query_telemetry_history(secret, client=client))
    assert secret not in json.dumps(result)
    # Only the digest survives.
    assert result["query_hash"] == hash_query(secret)


# --- short-circuit + degradation (never raises, never fabricates) ----------


@pytest.mark.parametrize("empty", ["", "   ", "\t\n", None])
def test_empty_query_short_circuits_without_touching_opensearch(empty):
    client = _RecordingClient(_FakeResponse(_hits(0, [], None)))
    result = asyncio.run(tq.query_telemetry_history(empty, client=client))
    assert client.calls == []  # no OpenSearch call at all
    assert result == {
        "query_hash": None,
        "seen_count": 0,
        "tiers": {},
        "last_seen": None,
        "status": "not_seen",
    }


def test_index_absent_404_is_not_seen_not_error():
    client = _RecordingClient(_FakeResponse({}, status_code=404))
    result = asyncio.run(tq.query_telemetry_history("q", client=client))
    assert result["seen_count"] == 0
    assert result["status"] == "not_seen"
    assert result["query_hash"] == hash_query("q")


def test_opensearch_error_degrades_to_unavailable():
    client = _RecordingClient(raises=RuntimeError("cluster down"))
    result = asyncio.run(tq.query_telemetry_history("q", client=client))
    assert result["seen_count"] == 0
    assert result["status"] == "unavailable"  # honest: we do not know
    assert result["query_hash"] == hash_query("q")


def test_non_2xx_status_degrades_to_unavailable():
    client = _RecordingClient(_FakeResponse({"error": "boom"}, status_code=503))
    result = asyncio.run(tq.query_telemetry_history("q", client=client))
    assert result["status"] == "unavailable"
    assert result["seen_count"] == 0


def test_malformed_json_body_degrades_cleanly():
    class _BadResponse:
        status_code = 200

        def json(self):
            raise ValueError("not json")

    client = _RecordingClient()
    client._response = _BadResponse()  # type: ignore[assignment]
    result = asyncio.run(tq.query_telemetry_history("q", client=client))
    assert result["status"] == "unavailable"
    assert result["seen_count"] == 0


# --- registration guards (the M1-I2-05 silent-skip footgun) ----------------


def test_tool_is_registered_in_build_direct_tools():
    from project.ai.agent.tools import build_direct_tools

    names = {t.name for t in build_direct_tools()}
    assert "telemetry:query_history" in names


def test_tool_is_in_direct_tool_min_args_so_audit_wrap_is_not_skipped():
    # The group (a) audit-wrap tests parametrize over _DIRECT_TOOL_MIN_ARGS's
    # own keys; a tool missing from it is silently skipped, not failed.
    from project.ai.tests.test_tools import _DIRECT_TOOL_MIN_ARGS

    assert "telemetry:query_history" in _DIRECT_TOOL_MIN_ARGS
