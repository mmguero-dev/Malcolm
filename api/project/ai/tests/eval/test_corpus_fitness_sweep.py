"""Hermetic wiring test for the N x M corpus-fitness sweep (M2-I1-04).

Exercises :func:`project.ai.tests.eval.corpus_fitness_sweep.run_sweep` end-to-end
WITHOUT a live OpenSearch or Ollama by injecting every live seam:

* a **recording OS client** (the fake OS client) for the temp-index lifecycle,
* a **fake embed** for ingest,
* a **canned retrieval** returning known uuids,
* a **fake cite** for the model citation,
* a **sentinel model builder** (no real ``build_chat_model`` / catalog).

It asserts the sweep's wiring contract (see :func:`run_sweep`), NOT retrieval
relevance — the real N x M x queries sweep is the operator's Phase-3 live run.
Run in the pinned venv::

    cd api && PYTHONPATH=. ../.venv/bin/python -m pytest \
        project/ai/tests/eval/test_corpus_fitness_sweep.py -v
"""

from __future__ import annotations

import asyncio
import json

import pytest

# The sweep imports config.models.factory (langchain_core) + rag (httpx). Skip
# cleanly where those are absent; the operator runs in the pinned langchain venv.
pytest.importorskip("langchain_core")
pytest.importorskip("httpx")

from project.ai import rag  # noqa: E402
from project.ai.rag import _EMBED_DIM  # noqa: E402
from project.ai.tests.eval.corpus_fitness_loader import load_corpus_fitness  # noqa: E402
from project.ai.tests.eval.corpus_fitness_sweep import (  # noqa: E402
    SCHEMA,
    run_sweep,
    temp_index_name,
)

# The 9-key score bundle every cell record must carry (default ks=(1,3,5)).
_SCORE_KEYS = {
    "recall@1", "recall@3", "recall@5", "mrr", "ndcg@5",
    "citation_exact_match", "tier_hit", "tier_expected", "tier_correct",
}

_FORMATS = ["baseline", "tiered"]  # a t1 format + a t1_t2 format
_MODELS = ["fake-a", "fake-b"]
_LIMIT = 2
_DECOY = "00000000-0000-0000-0000-0000000000de"


# --------------------------------------------------------------------------
# Recording OS client (the "fake OS client" for assertions (d))
# --------------------------------------------------------------------------


class _FakeResponse:
    def __init__(self, json_data=None, status_code=200):
        self._json = json_data if json_data is not None else {}
        self.status_code = status_code

    def raise_for_status(self):
        return None

    def json(self):
        return self._json


def _recording_client_factory(calls):
    """``os_client_factory`` stand-in recording every call into ``calls``.

    HEAD -> 404 (temp index absent, so the create PUT is issued and assertable);
    GET  -> 200 (hybrid pipeline already exists, so its PUT is skipped);
    everything else -> empty-hits 200.
    """

    def responder(method, url):
        if method == "HEAD":
            return _FakeResponse(status_code=404)
        if method == "GET":
            return _FakeResponse(json_data={}, status_code=200)
        return _FakeResponse(json_data={"hits": {"hits": []}}, status_code=200)

    class _Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def aclose(self):
            return None

        async def _record(self, method, url, **kw):
            calls.append({
                "method": method, "url": url,
                "json": kw.get("json"), "content": kw.get("content"),
            })
            return responder(method, url)

        async def head(self, url, **kw):
            return await self._record("HEAD", url, **kw)

        async def get(self, url, **kw):
            return await self._record("GET", url, **kw)

        async def put(self, url, **kw):
            return await self._record("PUT", url, **kw)

        async def post(self, url, **kw):
            return await self._record("POST", url, **kw)

        async def delete(self, url, **kw):
            return await self._record("DELETE", url, **kw)

    return _Client


# --------------------------------------------------------------------------
# Fake seams
# --------------------------------------------------------------------------


async def _fake_embed(text):
    return [0.1] * _EMBED_DIM


def _hit(uuid, title=None):
    return {
        "uuid": uuid, "title": title or f"title-{uuid[:8]}",
        "text": "hint", "tier": "1", "score": 1.0, "retrieval_mode": "hybrid",
    }


def _make_canned_retrieve(target_query, target_gold):
    """Canned retrieval: for the spot-check query return [DECOY, gold] (gold at
    rank 2); for every other query return that query's own gold hits."""
    gold_by_query = {r.query: list(r.gold_uuids) for r in load_corpus_fitness()[:_LIMIT]}

    async def _retrieve(query, k):
        if query == target_query:
            return [_hit(_DECOY), _hit(target_gold)]
        return [_hit(u) for u in gold_by_query.get(query, [])]

    return _retrieve


async def _fake_cite(model_id, chat_model, query, retrieved):
    # Cite the LAST retrieved uuid (== gold for the spot-check cell), or decline.
    return retrieved[-1]["uuid"] if retrieved else None


def _sentinel_build(model_id):
    return object()


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------


def _first_targeted_record():
    """The first gold record with a non-empty gold set (the spot-check target)."""
    for rec in load_corpus_fitness()[:_LIMIT]:
        if rec.gold_uuids:
            return rec
    pytest.skip("no non-empty gold record in the first _LIMIT corpus-fitness rows")


def test_sweep_wiring_full(tmp_path):
    """(a)+(b)+(c)+(d): shape, per-cell tags+scores, injected-value scoring, temp
    index lifecycle on the fake OS client."""
    target = _first_targeted_record()
    gold = target.gold_uuids[0]
    calls: list = []
    saved_globals = (rag._GROUNDING_INDEX, rag._RAG_INDEX)
    out_file = tmp_path / "corpus_fitness.jsonl"

    records = asyncio.run(run_sweep(
        models=_MODELS,
        formats=_FORMATS,
        limit=_LIMIT,
        runs=1,
        results_path=out_file,
        retrieve_fn=_make_canned_retrieve(target.query, gold),
        embed_fn=_fake_embed,
        cite_fn=_fake_cite,
        build_model_fn=_sentinel_build,
        os_client_factory=_recording_client_factory(calls),
    ))

    # (a) one record per (format x query x run x model)
    assert len(records) == len(_FORMATS) * _LIMIT * 1 * len(_MODELS)

    # (b) each record carries the additive tags + the 9 score keys
    for r in records:
        assert r["schema"] == SCHEMA
        assert r["format_id"] in _FORMATS
        assert r["model"] in _MODELS
        assert r["query_id"]
        assert _SCORE_KEYS <= set(r)
        assert "retrieved_uuids" in r and "cited_uuid" in r

    # every (format x model) pairing is present for the target query
    pairs = {(r["format_id"], r["model"]) for r in records if r["query_id"] == target.id}
    assert pairs == {(f, m) for f in _FORMATS for m in _MODELS}

    # (c) score_query is driven by the INJECTED retrieved/cited values: for the
    # target cell the canned retrieval put gold at rank 2 and cite returned gold.
    cell = next(
        r for r in records
        if r["format_id"] == "baseline" and r["model"] == "fake-a"
        and r["query_id"] == target.id
    )
    assert cell["retrieved_uuids"] == [_DECOY, gold]
    assert cell["cited_uuid"] == gold
    assert cell["recall@1"] == 0.0          # gold not in top-1
    assert cell["recall@3"] == 1.0          # gold within top-3
    assert cell["mrr"] == 0.5               # first gold at rank 2
    assert cell["citation_exact_match"] == 1.0
    assert cell["tier_hit"] == "1"
    assert "error" not in cell

    # (d) a per-format temp index name is created + torn down on the fake OS client
    put_urls = [c["url"] for c in calls if c["method"] == "PUT"]
    delete_urls = [c["url"] for c in calls if c["method"] == "DELETE"]
    for fmt in _FORMATS:
        temp = temp_index_name(fmt)
        assert temp == f"malcolm-ai-grounding-fit-{fmt}"
        assert any(u.endswith("/" + temp) for u in put_urls), f"no create PUT for {temp}"
        assert any(u.endswith("/" + temp) for u in delete_urls), f"no DELETE for {temp}"

    # the sweep leaves rag's globals exactly as it found them (no residue)
    assert (rag._GROUNDING_INDEX, rag._RAG_INDEX) == saved_globals

    # results_path was appended: one JSON line per cell record
    lines = out_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == len(records)
    assert all(json.loads(ln)["schema"] == SCHEMA for ln in lines)


def test_sweep_cite_failure_degrades_no_abort():
    """(e): a model-call failure records cited_uuid=None + error and does NOT abort."""
    target = _first_targeted_record()
    gold = target.gold_uuids[0]
    calls: list = []
    saved_globals = (rag._GROUNDING_INDEX, rag._RAG_INDEX)

    async def _cite_boom(model_id, chat_model, query, retrieved):
        if model_id == "fake-b":
            raise RuntimeError("boom-cite")
        return retrieved[-1]["uuid"] if retrieved else None

    records = asyncio.run(run_sweep(
        models=_MODELS,
        formats=_FORMATS,
        limit=_LIMIT,
        runs=1,
        results_path=None,  # never touch the real results file
        retrieve_fn=_make_canned_retrieve(target.query, gold),
        embed_fn=_fake_embed,
        cite_fn=_cite_boom,
        build_model_fn=_sentinel_build,
        os_client_factory=_recording_client_factory(calls),
    ))

    # No abort: the full cross-product still produced records.
    assert len(records) == len(_FORMATS) * _LIMIT * 1 * len(_MODELS)

    fake_b = [r for r in records if r["model"] == "fake-b"]
    fake_a = [r for r in records if r["model"] == "fake-a"]
    assert fake_b, "expected fake-b cells"
    for r in fake_b:
        assert r["cited_uuid"] is None
        assert "boom-cite" in r.get("error", "")
    # The healthy model is unaffected — no error stamped on its cells.
    for r in fake_a:
        assert "error" not in r

    # globals restored even though a cite raised inside the format loop
    assert (rag._GROUNDING_INDEX, rag._RAG_INDEX) == saved_globals


def test_sweep_model_build_failure_degrades():
    """A model-construction failure degrades every cell for that model, no abort."""
    target = _first_targeted_record()
    gold = target.gold_uuids[0]
    calls: list = []

    def _build_boom(model_id):
        if model_id == "fake-b":
            raise RuntimeError("boom-build")
        return object()

    records = asyncio.run(run_sweep(
        models=_MODELS,
        formats=["baseline"],
        limit=_LIMIT,
        runs=1,
        results_path=None,
        retrieve_fn=_make_canned_retrieve(target.query, gold),
        embed_fn=_fake_embed,
        cite_fn=_fake_cite,
        build_model_fn=_build_boom,
        os_client_factory=_recording_client_factory(calls),
    ))

    assert len(records) == 1 * _LIMIT * 1 * len(_MODELS)
    for r in (r for r in records if r["model"] == "fake-b"):
        assert r["cited_uuid"] is None
        assert "boom-build" in r.get("error", "")


def test_sweep_runs_multiplies_cells():
    """``runs=N`` multiplies the model-axis cells (retrieval computed once/query)."""
    target = _first_targeted_record()
    gold = target.gold_uuids[0]
    calls: list = []

    records = asyncio.run(run_sweep(
        models=["fake-a"],
        formats=["baseline"],
        limit=_LIMIT,
        runs=3,
        results_path=None,
        retrieve_fn=_make_canned_retrieve(target.query, gold),
        embed_fn=_fake_embed,
        cite_fn=_fake_cite,
        build_model_fn=_sentinel_build,
        os_client_factory=_recording_client_factory(calls),
    ))

    assert len(records) == 1 * _LIMIT * 3 * 1
    assert {r["run_index"] for r in records} == {0, 1, 2}
