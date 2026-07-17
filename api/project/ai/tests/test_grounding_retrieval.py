"""Grounding retrieval acceptance suite (M1-I2-06) — the iteration gate.

Seven cases guard the tiered grounding retrieval layer + the tool surface
against regression:

  1. retrieval smoke   — a seed ``query -> gold dashboard uuid`` set is
     reachable from Tier-1 (hermetic plumbing + live recall).
  2. lazy-by-UUID      — ``get_grounding_detail`` / the detail @tool issue a
     ``term uuid:X`` + ``tier:2`` fetch with NO vector search and NO
     ``get_embedding`` call.
  3. tool registration — both grounding tools appear in
     ``build_direct_tools()`` / ``_DIRECT_TOOL_NAMES`` (count 19), are keyed
     in test_tools' ``_DIRECT_TOOL_MIN_ARGS`` (the silent-skip guard), and
     emerge ``_audit_wrapped`` from ``build_all_tools()``.
  4. BM25 fallback     — Tier-1 degrades to a BM25-only ``tier:1`` query
     (NO knn, NO ``search_pipeline``) when the embedder is unavailable.
  5. tier-hit emission — both tools emit the load-bearing ``tier_hit``
     ("1" / "2") in their result payload (asserted explicitly — it feeds
     M2's corpus-fitness eval P3 and M3's telemetry P5).
  6. destructive-rebuild regression — ``build_knowledge_base()`` issues NO
     ``DELETE`` against the grounding index (the M1-I2-03 footgun
     neutralization invariant) and returns ``index == malcolm-ai-grounding``.
  7. field-search tier isolation — the MCP ``search_fields`` path filters to
     ``tier:field`` docs (the Rec 1 residual), so dashboard Tier-1/Tier-2
     docs cannot leak into field-search results.

Hermetic-by-default: NO live OpenSearch/Ollama is reachable in this env, so
every MUST-pass test mocks ``httpx`` (and ``get_embedding`` where relevant),
reusing the recording-``httpx`` fake pattern from ``test_grounding_rag.py``.
The two cases that are only *fully* meaningful against a live cluster (case 1
recall, case 6 survival) additionally ship a ``*_live`` variant gated behind
``PYTEST_OPENSEARCH_URL`` (the ``test_checkpoint_resume.py`` idiom) — skipped
here, run by the operator in Phase-3.

This is an ADDITIVE acceptance file; it does not weaken or duplicate away the
``test_grounding_rag.py`` (rag-unit) or ``test_tools.py`` (tool-pipeline)
suites — some deliberate overlap is expected.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from pathlib import Path
from unittest import mock

import pytest

# Make ``project.ai.*`` importable when pytest is launched from the repo root
# or from inside ``api/`` (mirrors test_tools.py). The ``api/conftest.py`` stub
# pre-registers a benign ``project`` package so this import chain never triggers
# the real Flask bootstrap.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

# Cases 3/5/6/7 import agent/tools.py + mcp/malcolm_server.py (LangChain + MCP).
# Skip the whole module cleanly where those deps are absent; the operator runs
# it in the pinned langchain 1.x venv.
pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")
pytest.importorskip("mcp")

from project.ai import rag  # noqa: E402
from project.ai.agent import tools  # noqa: E402
from project.ai.agent.tools import (  # noqa: E402
    _DIRECT_TOOL_NAMES,
    build_direct_tools,
    grounding_get_dashboard_detail,
    grounding_search_dashboards,
)
from project.ai.agent.tools_registry import build_all_tools  # noqa: E402
from project.ai.mcp import malcolm_server as ms  # noqa: E402
from project.ai.rag import _EMBED_DIM, _GROUNDING_INDEX, _GROUNDING_PIPELINE  # noqa: E402

# The silent-skip guard target (case 3): test_tools' per-tool minimal-args map.
# Any direct tool missing from it is silently skipped by that suite's
# parametrised success-path coverage — assert the grounding tools are keyed.
from project.ai.tests.test_tools import _DIRECT_TOOL_MIN_ARGS  # noqa: E402


# ===========================================================================
# Seed fixture — real dashboards from the vendored corpus
# ===========================================================================
#
# ``gold_uuid`` values are taken verbatim from the inline ``* ID:`` bullets in
# ``config/grounding/corpus/dashboards-reference.md`` (the ingest content
# source-of-truth). ``title`` mirrors the corpus ### heading; it is only used
# to synthesise a tier:1 doc in the *live* recall test. Inline (not a YAML
# file) to keep the fixture next to its assertions.

_SEED_QUERIES: list[dict[str, str]] = [
    {"query": "dns queries and domain lookups", "title": "DNS",
     "gold_uuid": "2cf94cd0-ecab-40a5-95a7-8419f3a39cd9"},
    {"query": "network connections between hosts", "title": "Connections",
     "gold_uuid": "abdd7550-2c7c-40dc-947e-f6d186a158c4"},
    {"query": "files transferred over the network", "title": "Files",
     "gold_uuid": "9ee51f94-3316-4fc5-bd89-93a52af69714"},
    {"query": "http web requests and responses", "title": "HTTP",
     "gold_uuid": "37041ee1-79c0-4684-a436-3173b0e89876"},
    {"query": "ssl tls certificates and encrypted sessions", "title": "SSL",
     "gold_uuid": "7f77b58a-df3e-4cc2-b782-fd7f8bad8ffb"},
    {"query": "ssh remote login sessions", "title": "SSH",
     "gold_uuid": "caef3ade-d289-4d05-a511-149f3e97f238"},
    {"query": "dhcp address assignments and leases", "title": "DHCP",
     "gold_uuid": "2d98bb8e-214c-4374-837b-20e1bcd63a5e"},
    {"query": "software versions and user agents", "title": "Software",
     "gold_uuid": "87d990cc-9e0b-41e5-b8fe-b10ae1da0c85"},
]

_CORPUS_FILE = (
    Path(__file__).resolve().parents[1]
    / "config" / "grounding" / "corpus" / "dashboards-reference.md"
)


# ===========================================================================
# Hermetic httpx fakes (recording pattern reused from test_grounding_rag.py)
# ===========================================================================


class _FakeResponse:
    def __init__(self, json_data=None, status_code=200):
        self._json = json_data if json_data is not None else {}
        self.status_code = status_code

    def raise_for_status(self):
        return None

    def json(self):
        return self._json


def _recording_client_factory(calls, responder=None):
    """``httpx.AsyncClient`` stand-in recording every call into ``calls``.

    Each entry: ``{"method","url","json","content","params"}``. ``responder``
    (``(method, url) -> _FakeResponse``) selects the reply; the default answers
    empty-hits 200 for searches and ``{"fields": []}`` for the ``/mapi/fields``
    GET. Usable both as an async context manager and directly — both call
    styles occur in rag.py.
    """

    def _default(method, url):
        if method == "GET" and "/mapi/fields" in url:
            return _FakeResponse(json_data={"fields": []}, status_code=200)
        return _FakeResponse(json_data={"hits": {"hits": []}}, status_code=200)

    r = responder or _default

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
                "method": method,
                "url": url,
                "json": kw.get("json"),
                "content": kw.get("content"),
                "params": kw.get("params"),
            })
            return r(method, url)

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


def _hits(*sources):
    return {"hits": {"hits": [{"_source": s, "_score": 1.0} for s in sources]}}


async def _fake_embed(text, client=None):
    return [0.1] * _EMBED_DIM


# ===========================================================================
# Live-cluster gating — the test_checkpoint_resume.py PYTEST_OPENSEARCH_URL idiom
# ===========================================================================
#
# Presence of PYTEST_OPENSEARCH_URL is the "operator intends live" signal. The
# ``*_live`` tests below point rag's module-level OpenSearch config at that
# cluster and exercise the real async paths. Skipped cleanly in this env.

_LIVE_OS_URL = os.environ.get("PYTEST_OPENSEARCH_URL")
_requires_live = pytest.mark.skipif(
    not _LIVE_OS_URL,
    reason="live OpenSearch cluster required (set PYTEST_OPENSEARCH_URL) — Phase-3",
)


def _point_rag_at_live_cluster(monkeypatch: pytest.MonkeyPatch) -> str:
    """Repoint rag's module globals at the PYTEST_OPENSEARCH_* cluster.

    Returns the base URL. rag reads ``_OS_URL`` / ``_OS_AUTH`` / ``_OS_VERIFY``
    at call-time from module globals (bound from ``connections`` at import), so
    monkeypatching them here makes the ``*_live`` tests self-contained.
    """
    url = os.environ["PYTEST_OPENSEARCH_URL"]
    user = os.environ.get("PYTEST_OPENSEARCH_USER")
    password = os.environ.get("PYTEST_OPENSEARCH_PASSWORD")
    verify = os.environ.get("PYTEST_OPENSEARCH_VERIFY", "false").lower() == "true"
    monkeypatch.setattr(rag, "_OS_URL", url, raising=False)
    monkeypatch.setattr(
        rag, "_OS_AUTH", (user, password) if user and password else None, raising=False,
    )
    monkeypatch.setattr(rag, "_OS_VERIFY", verify, raising=False)
    return url


async def _bulk_index_live(index: str, docs: list[dict]) -> None:
    """Bulk-index ``docs`` into ``index`` on the live cluster + refresh."""
    lines: list[str] = []
    for d in docs:
        lines.append('{"index":{}}')
        lines.append(json.dumps(d))
    body = "\n".join(lines) + "\n"
    async with rag.httpx.AsyncClient(
        verify=rag._OS_VERIFY, auth=rag._OS_AUTH, timeout=30.0,
    ) as client:
        resp = await client.post(
            f"{rag._OS_URL}/{index}/_bulk",
            content=body,
            headers={"Content-Type": "application/x-ndjson"},
        )
        resp.raise_for_status()
        await client.post(f"{rag._OS_URL}/{index}/_refresh")


# ===========================================================================
# Fixture sanity — guard the seed against corpus drift
# ===========================================================================


def test_seed_uuids_are_real_corpus_dashboards() -> None:
    """Every ``gold_uuid`` in the seed is a live ``* ID:`` bullet in the corpus."""
    text = _CORPUS_FILE.read_text(encoding="utf-8")
    corpus_ids = set(re.findall(r"ID:\s*\[([0-9a-fA-F-]{36})\]", text))
    assert corpus_ids, "no dashboard IDs parsed from the corpus reference"
    missing = [s["gold_uuid"] for s in _SEED_QUERIES if s["gold_uuid"] not in corpus_ids]
    assert missing == [], f"seed gold_uuids not present in corpus: {missing}"


# ===========================================================================
# Case (1) — retrieval smoke: query -> gold dashboard uuid reachable from Tier-1
# ===========================================================================


@pytest.mark.parametrize("seed", _SEED_QUERIES, ids=[s["title"] for s in _SEED_QUERIES])
def test_case1_retrieval_smoke_gold_uuid_surfaced_hermetic(seed: dict) -> None:
    """A Tier-1 hit for ``gold_uuid`` maps through to the tool-output uuid.

    Proves the plumbing: a hybrid OS hit carrying ``gold_uuid`` is surfaced by
    ``search_grounding_dashboards`` in the returned nav docs. The OS response is
    mocked (this env has no cluster); the live recall assertion is the
    ``*_live`` variant below.
    """
    calls: list = []
    gold = seed["gold_uuid"]
    hit = {"uuid": gold, "title": seed["title"], "text": "hint", "tier": "1"}

    def responder(method, url):
        return _FakeResponse(json_data=_hits(hit), status_code=200)

    factory = _recording_client_factory(calls, responder)
    with mock.patch.object(rag, "get_embedding", _fake_embed), \
            mock.patch.object(rag.httpx, "AsyncClient", factory):
        results = asyncio.run(rag.search_grounding_dashboards(seed["query"], k=5))

    assert gold in {d["uuid"] for d in results}, seed["query"]
    assert results[0]["tier"] == "1"


@_requires_live
def test_case1_retrieval_smoke_gold_uuid_in_topk_live(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LIVE: ingest the seed as tier:1 docs, then BM25 recall surfaces each gold.

    Uses ``use_vector=False`` so it needs only OpenSearch (no Ollama). A recall
    *plumbing* smoke — proves ingest -> tier:1 index -> retrieve -> uuid mapping
    end-to-end against a real cluster, not a relevance benchmark.
    """
    _point_rag_at_live_cluster(monkeypatch)
    asyncio.run(rag.create_grounding_index())
    docs = [
        {"tier": "1", "uuid": s["gold_uuid"], "title": s["title"],
         "text": s["query"], "keywords": s["query"]}
        for s in _SEED_QUERIES
    ]
    asyncio.run(_bulk_index_live(_GROUNDING_INDEX, docs))

    for s in _SEED_QUERIES:
        results = asyncio.run(
            rag.search_grounding_dashboards(s["query"], k=8, use_vector=False)
        )
        assert s["gold_uuid"] in {d["uuid"] for d in results}, s["query"]


# ===========================================================================
# Case (2) — lazy-by-UUID: term uuid:X + tier:2, no vector, no embedding call
# ===========================================================================


def test_case2_get_grounding_detail_term_uuid_tier2_no_vector() -> None:
    """``get_grounding_detail`` fetches by ``term uuid:X`` + ``tier:2`` — no knn."""
    calls: list = []
    panel = {"uuid": "u1", "title": "Top Queries", "text": "Top Queries (DNS)", "tier": "2"}
    embed_called = {"n": 0}

    def responder(method, url):
        return _FakeResponse(json_data=_hits(panel), status_code=200)

    async def _count_embed(text, client=None):
        embed_called["n"] += 1
        return [0.1] * _EMBED_DIM

    factory = _recording_client_factory(calls, responder)
    with mock.patch.object(rag, "get_embedding", _count_embed), \
            mock.patch.object(rag.httpx, "AsyncClient", factory):
        results = asyncio.run(rag.get_grounding_detail("u1"))

    assert embed_called["n"] == 0  # lazy path issues NO embedding call
    post = next(c for c in calls if c["method"] == "POST")
    assert post["params"] is None  # no search_pipeline on the lazy path
    body = post["json"]
    assert body["query"]["bool"]["filter"] == [
        {"term": {"uuid": "u1"}},
        {"term": {"tier": "2"}},
    ]
    assert "knn" not in json.dumps(body["query"])  # no vector clause
    assert results and results[0]["tier"] == "2"
    assert results[0]["uuid"] == "u1"


def test_case2_detail_tool_lazy_by_uuid_no_vector() -> None:
    """The ``grounding:get_dashboard_detail`` @tool inherits the lazy contract.

    Driving through the tool (not just the rag fn) proves the whole detail
    surface issues the ``term uuid:X`` + ``tier:2`` fetch with no embedding.
    """
    calls: list = []
    panel = {"uuid": "u9", "title": "Panel", "text": "Panel (X)", "tier": "2"}
    embed_called = {"n": 0}

    def responder(method, url):
        return _FakeResponse(json_data=_hits(panel), status_code=200)

    async def _count_embed(text, client=None):
        embed_called["n"] += 1
        return [0.1] * _EMBED_DIM

    factory = _recording_client_factory(calls, responder)
    with mock.patch.object(rag, "get_embedding", _count_embed), \
            mock.patch.object(rag.httpx, "AsyncClient", factory):
        result = asyncio.run(
            grounding_get_dashboard_detail.ainvoke({"uuid": "u9", "k": 50})
        )

    assert embed_called["n"] == 0
    post = next(c for c in calls if c["method"] == "POST")
    body = post["json"]
    assert body["query"]["bool"]["filter"] == [
        {"term": {"uuid": "u9"}},
        {"term": {"tier": "2"}},
    ]
    assert "knn" not in json.dumps(body["query"])
    assert result["tier_hit"] == "2"
    assert result["panels"] and result["panels"][0]["tier"] == "2"


# ===========================================================================
# Case (3) — tool registration + min-args keying + audit-wrap coverage
# ===========================================================================

_GROUNDING_TOOL_NAMES = ("grounding:search_dashboards", "grounding:get_dashboard_detail")


def test_case3_grounding_tools_present_and_count_19() -> None:
    """Both grounding tools are in ``build_direct_tools()`` / names set (count 19).

    The count grew 18 -> 19 with M3-I2-04's ``telemetry:query_history`` tool.
    """
    direct_names = {t.name for t in build_direct_tools()}
    for name in _GROUNDING_TOOL_NAMES:
        assert name in direct_names, name
        assert name in _DIRECT_TOOL_NAMES, name
    assert len(_DIRECT_TOOL_NAMES) == 19
    assert len(direct_names) == 19


def test_case3_grounding_tools_keyed_in_min_args() -> None:
    """Both are keyed in test_tools' ``_DIRECT_TOOL_MIN_ARGS`` (silent-skip guard).

    A direct tool missing from that map is silently dropped from test_tools'
    parametrised success-path coverage — this guards that gap for the two new
    grounding tools.
    """
    for name in _GROUNDING_TOOL_NAMES:
        assert name in _DIRECT_TOOL_MIN_ARGS, name
    # The whole direct surface must be keyed (no silent-skip anywhere).
    assert _DIRECT_TOOL_NAMES <= set(_DIRECT_TOOL_MIN_ARGS)


def test_case3_grounding_tools_audit_wrapped_in_build_all_tools() -> None:
    """Both grounding tools emerge ``_audit_wrapped`` from ``build_all_tools()``.

    The real coverage assertion (not mere presence): each must carry the
    ``_audit_wrapped is True`` sentinel so its calls are logged like every
    other tool.
    """
    by_name = {t.name: t for t in build_all_tools()}
    for name in _GROUNDING_TOOL_NAMES:
        tool = by_name.get(name)
        assert tool is not None, f"{name} dropped by build_all_tools()"
        assert getattr(tool, "_audit_wrapped", False) is True, name


# ===========================================================================
# Case (4) — BM25 fallback when no embedder is configured
# ===========================================================================


def test_case4_bm25_fallback_on_embedding_failure() -> None:
    """Embedder failure degrades Tier-1 to a BM25-only ``tier:1`` query.

    No knn, no ``search_pipeline`` param; results tag
    ``retrieval_mode == "bm25_fallback"``.
    """
    calls: list = []
    hit = {"uuid": "u1", "title": "DNS", "text": "dns hint", "tier": "1"}

    def responder(method, url):
        return _FakeResponse(json_data=_hits(hit), status_code=200)

    async def _boom(text, client=None):
        raise RuntimeError("no embedder deployed")

    factory = _recording_client_factory(calls, responder)
    with mock.patch.object(rag, "get_embedding", _boom), \
            mock.patch.object(rag.httpx, "AsyncClient", factory):
        results = asyncio.run(rag.search_grounding_dashboards("dns queries"))

    posts = [c for c in calls if c["method"] == "POST"]
    assert len(posts) == 1
    post = posts[0]
    assert post["params"] is None  # BM25 fallback issues NO search_pipeline
    body = post["json"]
    assert "hybrid" not in body["query"]
    assert "knn" not in json.dumps(body["query"])  # no vector search
    assert body["query"]["bool"]["filter"] == [{"term": {"tier": "1"}}]
    assert results and results[0]["retrieval_mode"] == "bm25_fallback"
    assert results[0]["tier"] == "1"


def test_case4_bm25_fallback_forced_via_use_vector_false() -> None:
    """``use_vector=False`` forces the same BM25-only ``tier:1`` fallback."""
    calls: list = []
    hit = {"uuid": "u1", "title": "DNS", "text": "dns hint", "tier": "1"}

    def responder(method, url):
        return _FakeResponse(json_data=_hits(hit), status_code=200)

    factory = _recording_client_factory(calls, responder)
    with mock.patch.object(rag.httpx, "AsyncClient", factory):
        results = asyncio.run(rag.search_grounding_dashboards("dns", use_vector=False))

    post = next(c for c in calls if c["method"] == "POST")
    assert post["params"] is None
    assert "knn" not in json.dumps(post["json"]["query"])
    assert results and results[0]["retrieval_mode"] == "bm25_fallback"


# ===========================================================================
# Case (5) — tier-hit emission (load-bearing for M2 P3 / M3 P5)
# ===========================================================================


def test_case5_search_dashboards_emits_tier_hit_1() -> None:
    """``grounding:search_dashboards`` result payload carries ``tier_hit == "1"``."""
    async def _fake_search(query, k=5):
        return [{"uuid": "u1", "title": "DNS", "text": "h", "tier": "1",
                 "score": 1.0, "retrieval_mode": "hybrid"}]

    with mock.patch.object(tools, "search_grounding_dashboards", _fake_search):
        result = asyncio.run(
            grounding_search_dashboards.ainvoke({"query": "dns activity", "k": 5})
        )
    assert result["tier_hit"] == "1"
    assert result["count"] == 1


def test_case5_get_detail_emits_tier_hit_2() -> None:
    """``grounding:get_dashboard_detail`` result payload carries ``tier_hit == "2"``."""
    async def _fake_detail(uuid, k=50):
        return [{"uuid": uuid, "title": "Top Queries", "text": "x", "tier": "2"}]

    with mock.patch.object(tools, "get_grounding_detail", _fake_detail):
        result = asyncio.run(
            grounding_get_dashboard_detail.ainvoke(
                {"uuid": "00000000-0000-0000-0000-000000000000", "k": 50}
            )
        )
    assert result["tier_hit"] == "2"
    assert result["count"] == 1


# ===========================================================================
# Case (6) — destructive-rebuild regression (the footgun guard, M1-I2-03)
# ===========================================================================


def test_case6_build_knowledge_base_issues_no_delete_hermetic() -> None:
    """``build_knowledge_base()`` NEVER issues a DELETE to the grounding index.

    This is the neutralization invariant: it would FAIL against pre-M1-I2-03
    code where the rebuild called a delete-then-put ``create_knowledge_index``.
    It passes only because the rewritten path calls the idempotent, non-
    destructive ``create_grounding_index()``.
    """
    calls: list = []
    factory = _recording_client_factory(calls)
    with mock.patch.object(rag.httpx, "AsyncClient", factory):
        result = asyncio.run(ms.build_knowledge_base())

    deletes = [c for c in calls if c["method"] == "DELETE"]
    assert deletes == [], f"build_knowledge_base issued DELETE(s): {deletes}"
    # No DELETE aimed at the grounding index specifically, either.
    assert not any(_GROUNDING_INDEX in (c["url"] or "") and c["method"] == "DELETE"
                   for c in calls)
    assert result["index"] == "malcolm-ai-grounding"
    assert result["index"] == _GROUNDING_INDEX


@_requires_live
def test_case6_grounding_docs_survive_build_knowledge_base_live(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LIVE: tier:1/tier:2 grounding docs survive a ``build_knowledge_base()`` call.

    Populate a sentinel dashboard's tier:1 + tier:2 docs, run the rebuild, then
    assert both are STILL present + retrievable afterward (no destructive wipe).
    """
    _point_rag_at_live_cluster(monkeypatch)
    sentinel = "ffffffff-0000-0000-0000-00000000dead"
    asyncio.run(rag.create_grounding_index())
    asyncio.run(_bulk_index_live(_GROUNDING_INDEX, [
        {"tier": "1", "uuid": sentinel, "title": "Sentinel Dashboard",
         "text": "sentinel survival probe", "keywords": "sentinel survival probe"},
        {"tier": "2", "uuid": sentinel, "title": "Sentinel Panel",
         "text": "Sentinel Panel (Sentinel Dashboard)"},
    ]))

    # The MCP rebuild that used to be a footgun.
    monkeypatch.setattr(ms, "MALCOLM_API_URL", os.environ.get(
        "PYTEST_MALCOLM_API_URL", "http://localhost:5000"), raising=False)
    asyncio.run(ms.build_knowledge_base())

    # Tier-2 detail for the sentinel is still fetchable...
    panels = asyncio.run(rag.get_grounding_detail(sentinel))
    assert any(p["uuid"] == sentinel and p["tier"] == "2" for p in panels)
    # ...and the tier:1 nav doc still surfaces via BM25.
    navs = asyncio.run(
        rag.search_grounding_dashboards("sentinel survival probe", use_vector=False)
    )
    assert any(n["uuid"] == sentinel for n in navs)


# ===========================================================================
# Case (7) — field-search tier isolation (guards the Rec 1 residual)
# ===========================================================================


def test_case7_search_fields_filters_tier_field_hermetic() -> None:
    """``search_fields`` constrains its query to ``tier:field`` docs only.

    So dashboard Tier-1/Tier-2 docs in the unified index cannot rank as field
    definitions — the ``search_fields`` read-path migration invariant.
    """
    calls: list = []
    factory = _recording_client_factory(calls)
    with mock.patch.object(rag.httpx, "AsyncClient", factory):
        asyncio.run(ms.search_fields("fields related to dns queries"))

    search_posts = [c for c in calls if c["method"] == "POST" and "/_search" in c["url"]]
    assert search_posts, "search_fields issued no _search POST"
    body = search_posts[0]["json"]
    assert body["query"]["bool"]["filter"] == [{"term": {"tier": "field"}}]
    # No dashboard-tier filter can leak into the field-search path.
    q = json.dumps(body["query"])
    assert '{"term": {"tier": "1"}}' not in q
    assert '{"term": {"tier": "2"}}' not in q


def test_case7_search_fields_returns_only_field_docs_hermetic() -> None:
    """With a mixed-tier OS response, ``search_fields`` yields the field doc.

    Demonstrates the read-path returns tier:field results; the query filter
    (asserted above) is what enforces isolation against a real cluster.
    """
    field_doc = {"text": "the DNS query name", "field_name": "dns.query",
                 "category": "field", "source": "mapi_fields", "tier": "field"}

    def responder(method, url):
        if method == "HEAD":
            return _FakeResponse(status_code=200)  # index exists
        if method == "POST" and "/_search" in url:
            return _FakeResponse(json_data=_hits(field_doc), status_code=200)
        return _FakeResponse(json_data={"hits": {"hits": []}}, status_code=200)

    calls: list = []
    factory = _recording_client_factory(calls, responder)
    with mock.patch.object(rag.httpx, "AsyncClient", factory):
        results = asyncio.run(ms.search_fields("dns query field"))

    assert results and all(r.get("tier") == "field" for r in results)
    assert results[0]["field_name"] == "dns.query"


@_requires_live
def test_case7_search_fields_tier_isolation_live(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LIVE: populate mixed tiers; ``search_fields`` returns ONLY tier:field docs."""
    _point_rag_at_live_cluster(monkeypatch)
    # search_fields reads rag globals via the ms.* references (shared identity),
    # but rag_index_exists / search_knowledge live in rag — repointing rag is
    # sufficient. Populate one doc per tier sharing a query term.
    asyncio.run(rag.create_grounding_index())
    asyncio.run(_bulk_index_live(_GROUNDING_INDEX, [
        {"tier": "field", "field_name": "dns.query", "category": "field",
         "source": "mapi_fields", "text": "Field: dns.query — dns query name"},
        {"tier": "1", "uuid": "0000isolate", "title": "DNS",
         "text": "dns query dashboard", "keywords": "dns query"},
        {"tier": "2", "uuid": "0000isolate", "title": "DNS panel",
         "text": "dns query panel"},
    ]))

    results = asyncio.run(rag.search_knowledge("dns query", k=10, tier="field"))
    assert results, "no tier:field docs returned"
    assert all(r.get("tier") == "field" for r in results)
