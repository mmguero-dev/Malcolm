"""Hermetic test for the offline tier-attribution emitter (M2-I1-05).

Exercises :mod:`project.ai.tests.eval.corpus_fitness_tier_emit` end-to-end
WITHOUT a live OpenSearch:

* (a) ``project_tier_attribution`` maps known sweep records -> valid
  ``TierAttributionDoc``s with the right tier triple;
* (b) ``error`` cells are skipped + counted;
* (c) enum/``bool`` validation rejects a bad tier value;
* (d) ``ship_tier_attribution`` self-disables (returns "skipped") when
  ``_session()`` yields None / the cluster is unreachable — no exception;
* (e) with an injected fake session it PUTs the template + bulk-indexes the docs
  to a ``malcolm_ai_benchmarks-corpus_fitness-*`` index.

Run in the pinned venv::

    cd api && PYTHONPATH=. ../.venv/bin/python -m pytest \
        project/ai/tests/eval/test_corpus_fitness_tier_emit.py -v
"""

from __future__ import annotations

import json
import logging

import pytest
from pydantic import ValidationError

from project.ai.tests.eval import corpus_fitness_tier_emit as emit
from project.ai.tests.eval.corpus_fitness_tier_emit import (
    ALIAS,
    INDEX,
    PREFIX,
    TierAttributionDoc,
    project_tier_attribution,
    ship_tier_attribution,
)


# --------------------------------------------------------------------------
# A known sweep record (mirrors corpus_fitness_sweep's corpus_fitness/1.0 shape)
# --------------------------------------------------------------------------

_GOLD = "11111111-1111-1111-1111-111111111111"


def _rec(
    *,
    query_id="q1",
    tier_hit="1",
    tier_expected="1",
    tier_correct=True,
    format_id="baseline",
    model="fake-a",
    run_id="20260715_120000",
    error=None,
):
    """One corpus_fitness/1.0 cell record, as run_sweep would append it."""
    rec = {
        "schema": "corpus_fitness/1.0",
        "run_id": run_id,
        "run_index": 0,
        "format_id": format_id,
        "model": model,
        "query_id": query_id,
        "query": "which dashboard shows Modbus register writes?",
        "gold_uuids": [_GOLD],
        "tier_expected": tier_expected,
        "retrieved_uuids": [_GOLD],
        "cited_uuid": _GOLD,
        "recall@1": 1.0,
        "recall@3": 1.0,
        "recall@5": 1.0,
        "mrr": 1.0,
        "ndcg@5": 1.0,
        "citation_exact_match": 1.0,
        "tier_hit": tier_hit,
        "tier_correct": tier_correct,
    }
    if error is not None:
        rec["error"] = error
    return rec


# --------------------------------------------------------------------------
# Fake requests.Session (records every call; assertions (d)/(e))
# --------------------------------------------------------------------------


class _FakeResp:
    def __init__(self, status_code=200, json_data=None, text=""):
        self.status_code = status_code
        self._json = json_data if json_data is not None else {}
        self.text = text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._json


class _FakeSession:
    """Records every call; PUTs return 200, the _bulk POST returns no errors."""

    def __init__(self):
        self.calls: list[tuple[str, str, dict]] = []
        self.closed = False

    def put(self, url, **kw):
        self.calls.append(("PUT", url, kw))
        return _FakeResp(status_code=200)

    def post(self, url, **kw):
        self.calls.append(("POST", url, kw))
        return _FakeResp(status_code=200, json_data={"errors": False, "items": []})

    def close(self):
        self.closed = True


class _BoomSession:
    """A session whose first PUT raises — an unreachable cluster."""

    def put(self, *a, **kw):
        raise ConnectionError("no route to cluster")

    def post(self, *a, **kw):
        raise ConnectionError("no route to cluster")

    def close(self):
        pass


# --------------------------------------------------------------------------
# (a) projection -> valid docs with the right tier triple
# --------------------------------------------------------------------------


def test_project_maps_records_to_valid_docs():
    records = [
        _rec(query_id="q1", tier_hit="1", tier_expected="1", tier_correct=True),
        _rec(query_id="q2", tier_hit="none", tier_expected="2", tier_correct=False),
        _rec(query_id="q3", tier_hit="none", tier_expected="none", tier_correct=True),
    ]
    docs = project_tier_attribution(records)
    assert len(docs) == 3

    # every projected doc is a valid TierAttributionDoc (round-trips the model)
    for d in docs:
        TierAttributionDoc.model_validate(d)

    by_q = {d["query_id"]: d for d in docs}
    # the tier triple survives the projection verbatim
    assert by_q["q1"]["tier_hit"] == "1"
    assert by_q["q1"]["tier_expected"] == "1"
    assert by_q["q1"]["tier_correct"] is True
    assert by_q["q2"]["tier_hit"] == "none"
    assert by_q["q2"]["tier_expected"] == "2"
    assert by_q["q2"]["tier_correct"] is False
    assert by_q["q3"]["tier_correct"] is True

    # the offline context is carried too
    assert by_q["q1"]["format_id"] == "baseline"
    assert by_q["q1"]["model"] == "fake-a"
    assert by_q["q1"]["run_id"] == "20260715_120000"
    assert by_q["q1"]["corpus_fitness_version"] == "corpus_fitness/1.0"
    # exactly the pinned field set (no leakage of sweep-only fields)
    assert set(docs[0]) == {
        "tier_hit", "tier_expected", "tier_correct", "format_id",
        "model", "query_id", "run_id", "corpus_fitness_version",
    }


# --------------------------------------------------------------------------
# (b) error cells are skipped + counted
# --------------------------------------------------------------------------


def test_error_cells_skipped_and_counted(caplog):
    records = [
        _rec(query_id="ok1"),
        _rec(query_id="bad1", error="cite failed: boom"),
        _rec(query_id="bad2", error="build_chat_model failed: nope"),
        _rec(query_id="ok2", model="fake-b"),
    ]
    with caplog.at_level(logging.INFO, logger=emit.__name__):
        docs = project_tier_attribution(records)

    ids = {d["query_id"] for d in docs}
    assert ids == {"ok1", "ok2"}          # the two error cells were skipped
    assert len(docs) == 2
    # ...and counted (logged)
    assert any("skipped 2 error" in r.message for r in caplog.records)


# --------------------------------------------------------------------------
# (c) enum/bool validation rejects a bad tier value
# --------------------------------------------------------------------------


def test_bad_tier_value_rejected():
    with pytest.raises(ValidationError):
        project_tier_attribution([_rec(tier_hit="3")])  # not in "1"|"2"|"none"

    with pytest.raises(ValidationError):
        project_tier_attribution([_rec(tier_expected="tier1")])

    # tier_correct must be a bool — a non-coercible string is rejected
    with pytest.raises(ValidationError):
        TierAttributionDoc(
            tier_hit="1", tier_expected="1", tier_correct="not-a-bool",
            format_id="baseline", model="fake-a", query_id="q1",
            run_id="r1", corpus_fitness_version="corpus_fitness/1.0",
        )


# --------------------------------------------------------------------------
# (d) shipper self-disables (returns "skipped") with no session / no cluster
# --------------------------------------------------------------------------


def test_ship_self_disables_when_no_session(monkeypatch):
    # _session() yields None (no credentials) -> shipping self-disables cleanly.
    monkeypatch.setattr(emit, "_session", lambda: None)
    docs = project_tier_attribution([_rec()])
    status = ship_tier_attribution(docs)  # no injected session -> builds via _session()
    assert status["status"] == "skipped"
    assert status["shipped"] == 0
    assert "no cluster" in status["reason"]
    # never raised; the index name is still reported for the caller
    assert status["index"] == INDEX


def test_ship_self_disables_when_cluster_unreachable():
    # An injected session whose I/O raises -> caught, "skipped", never re-raised.
    docs = project_tier_attribution([_rec()])
    status = ship_tier_attribution(docs, session=_BoomSession())
    assert status["status"] == "skipped"
    assert status["shipped"] == 0
    assert "error" in status["reason"]


# --------------------------------------------------------------------------
# (e) injected fake session: PUT template + PUT index + bulk-index the docs
# --------------------------------------------------------------------------


def test_ship_puts_template_and_bulk_indexes():
    records = [
        _rec(query_id="q1", format_id="baseline", model="fake-a"),
        _rec(query_id="q2", format_id="tiered", model="fake-b",
             tier_hit="none", tier_expected="none", tier_correct=True),
    ]
    docs = project_tier_attribution(records)
    session = _FakeSession()

    status = ship_tier_attribution(docs, session=session, os_url="https://os:9200")

    assert status["status"] == "shipped"
    assert status["shipped"] == 2
    # the ship target is the corpus_fitness benchmark sibling index
    assert status["index"] == INDEX
    assert "malcolm_ai_benchmarks-corpus_fitness" in INDEX

    puts = [c for c in session.calls if c[0] == "PUT"]
    posts = [c for c in session.calls if c[0] == "POST"]

    # template PUT to the corpus_fitness index-template
    assert any(url.endswith(f"/_index_template/{PREFIX}") for _, url, _ in puts)
    # concrete index PUT (creates the write alias)
    assert any(url.endswith(f"/{INDEX}") for _, url, _ in puts)

    # a _bulk POST carrying the docs, all targeting the corpus_fitness alias
    bulk = [c for c in posts if c[1].endswith("/_bulk")]
    assert len(bulk) == 1
    body = bulk[0][2]["data"]
    lines = [json.loads(ln) for ln in body.splitlines() if ln.strip()]
    action_lines = lines[0::2]
    doc_lines = lines[1::2]
    assert len(doc_lines) == 2
    for action in action_lines:
        assert action["index"]["_index"] == ALIAS
        assert "malcolm_ai_benchmarks-corpus_fitness" in ALIAS
    # the tier triple + envelope survived into the shipped body
    shipped_by_q = {d["query_id"]: d for d in doc_lines}
    assert shipped_by_q["q1"]["tier_hit"] == "1"
    assert shipped_by_q["q2"]["tier_correct"] is True
    for d in doc_lines:
        assert d["benchmark"] == "corpus_fitness"
        assert "@timestamp" in d

    # a _refresh was issued after the bulk
    assert any(url.endswith(f"/{ALIAS}/_refresh") for _, url, _ in posts)
    # an injected session is NOT closed by the shipper (caller owns it)
    assert session.closed is False


def test_ship_empty_docs_is_a_noop_ship():
    # No docs -> bulk sends 0, still a clean "shipped" status (template ensured).
    session = _FakeSession()
    status = ship_tier_attribution([], session=session, os_url="https://os:9200")
    assert status["status"] == "shipped"
    assert status["shipped"] == 0
