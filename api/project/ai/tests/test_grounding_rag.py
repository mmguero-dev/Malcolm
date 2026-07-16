"""Hermetic structural tests for the `malcolm-ai-grounding` index (M1-I2-01).

Asserts the STRUCTURE of the body `create_grounding_index()` would PUT — the
single tier-filtered index topology (OQ-002) and the 768/cosine `knn_vector`
contract (OQ-001) — WITHOUT a live OpenSearch. The pure builder
`_grounding_index_body()` is introspected directly: no network, no running
OpenSearch, no `project` bootstrap beyond the `api/conftest.py` stub.

Later issues (M1-I2-02..05) extend this file; the comprehensive retrieval
suite is a separate file (M1-I2-06).
"""

from __future__ import annotations

import asyncio
import json
from unittest import mock

from project.ai import rag
from project.ai.rag import (
    _EMBED_DIM,
    _GROUNDING_INDEX,
    _grounding_index_body,
)


def _props() -> dict:
    return _grounding_index_body()["mappings"]["properties"]


def test_grounding_index_name() -> None:
    # (a) — the fixed index name every downstream issue references.
    assert _GROUNDING_INDEX == "malcolm-ai-grounding"


def test_all_nine_properties_present_with_types() -> None:
    # (b) — all nine mapping properties present with the right OpenSearch type.
    props = _props()
    expected = {
        "tier": "keyword",
        "uuid": "keyword",
        "title": "text",
        "text": "text",
        "keywords": "text",
        "field_name": "keyword",
        "category": "keyword",
        "source": "keyword",
        "embedding": "knn_vector",
    }
    assert set(props) == set(expected)
    for name, typ in expected.items():
        assert props[name]["type"] == typ, name


def test_embedding_knn_method_contract() -> None:
    # (c) — HNSW/Lucene/cosine knn_vector method (space_type hardcoded here).
    method = _props()["embedding"]["method"]
    assert method["name"] == "hnsw"
    assert method["space_type"] == "cosine"
    assert method["engine"] == "lucene"


def test_embedding_dimension_bound_to_constant() -> None:
    # (d) — structural: dimension is bound to _EMBED_DIM, NOT the literal 768.
    # M1-I2-02 flipped _EMBED_DIM to 768 (nomic-embed-text); the binding holds.
    assert _props()["embedding"]["dimension"] == _EMBED_DIM


def test_embed_dim_is_768() -> None:
    # M1-I2-02 — pin: nomic-embed-text (768-d) is the resolved embedder (OQ-001).
    assert _EMBED_DIM == 768


def test_folded_field_def_keys_are_keyword() -> None:
    # (e) — field_name/category/source retained as keyword for the tier:field
    # fold-in (field_name carries the ×3 BM25 boost in search_knowledge).
    props = _props()
    for name in ("field_name", "category", "source"):
        assert props[name]["type"] == "keyword", name


def test_settings_mirror_knowledge_index() -> None:
    # Settings identical to the legacy knowledge index's (knn on, ef_search 100,
    # 1 shard, 0 replicas).
    settings = _grounding_index_body()["settings"]
    assert settings["index"]["knn"] is True
    assert settings["index"]["knn.algo_param.ef_search"] == 100
    assert settings["number_of_shards"] == 1
    assert settings["number_of_replicas"] == 0


# ---------------------------------------------------------------------------
# M1-I2-03: ingest / reindex migration + footgun neutralization
#
# Hermetic — no live OpenSearch/Ollama. A capturing httpx.AsyncClient fake
# records the POSTed request bodies (search JSON + bulk NDJSON), and
# `get_embedding` is stubbed. Async entry points are driven via asyncio.run.
# ---------------------------------------------------------------------------


class _FakeResponse:
    def __init__(self, json_data=None, status_code=200):
        self._json = json_data if json_data is not None else {}
        self.status_code = status_code

    def raise_for_status(self):
        return None

    def json(self):
        return self._json


def _fake_client_factory(posts, *, response_json=None, status_code=200, get_json=None):
    """Return an httpx.AsyncClient stand-in that records every POST.

    Usable both as an async context manager (`async with ...`) and directly
    (`c = AsyncClient(...); await c.post(...)`), covering both call styles in
    rag.py. `posts` accumulates {url, json, content} dicts.
    """
    resp_json = response_json if response_json is not None else {"hits": {"hits": []}}

    class _Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def aclose(self):
            return None

        async def head(self, url, **kw):
            return _FakeResponse(status_code=200)

        async def get(self, url, **kw):
            return _FakeResponse(json_data=get_json or {"fields": []})

        async def delete(self, url, **kw):
            return _FakeResponse(status_code=200)

        async def post(self, url, json=None, content=None, headers=None):
            posts.append({"url": url, "json": json, "content": content})
            return _FakeResponse(json_data=resp_json, status_code=status_code)

    return _Client


async def _fake_embed(text, client=None):
    return [0.1] * _EMBED_DIM


def _docs_from_posts(posts):
    """Parse the doc lines out of every captured bulk NDJSON body."""
    docs = []
    for p in posts:
        content = p.get("content")
        if not content:
            continue
        body_lines = [ln for ln in content.splitlines() if ln.strip()]
        # bulk format is alternating action-line / doc-line pairs.
        for idx, ln in enumerate(body_lines):
            if idx % 2 == 1:
                docs.append(json.loads(ln))
    return docs


def test_create_knowledge_index_removed() -> None:
    # The destructive delete-then-put path ceases to exist entirely.
    assert not hasattr(rag, "create_knowledge_index")


def test_rag_index_aliases_grounding() -> None:
    # `_RAG_INDEX` now aliases the unified grounding index (OQ-002).
    assert rag._RAG_INDEX == rag._GROUNDING_INDEX == "malcolm-ai-grounding"


def test_search_knowledge_tier_filter_injected() -> None:
    # tier= injects a term filter under bool.filter in the text branch.
    posts: list = []
    with mock.patch.object(rag.httpx, "AsyncClient", _fake_client_factory(posts)):
        asyncio.run(rag.search_knowledge("dns queries", tier="field"))
    body = next(p["json"] for p in posts if p["json"] is not None)
    assert body["query"]["bool"]["filter"] == [{"term": {"tier": "field"}}]
    # the original BM25 query is preserved under bool.must
    assert "should" in body["query"]["bool"]["must"][0]["bool"]


def test_search_knowledge_default_body_unchanged() -> None:
    # tier=None leaves the query shape identical to the pre-M1-I2-03 body.
    posts: list = []
    with mock.patch.object(rag.httpx, "AsyncClient", _fake_client_factory(posts)):
        asyncio.run(rag.search_knowledge("dns queries"))
    body = next(p["json"] for p in posts if p["json"] is not None)
    assert body["query"] == {
        "bool": {
            "should": [
                {"match": {"text": {"query": "dns queries", "boost": 2}}},
                {"match": {"field_name": {"query": "dns queries", "boost": 3}}},
            ],
        },
    }
    assert "filter" not in body["query"]["bool"]


def test_search_knowledge_vector_tier_filter() -> None:
    # tier= also wraps the vector (knn) branch under bool.must + filter.
    posts: list = []
    with mock.patch.object(rag, "get_embedding", _fake_embed), \
            mock.patch.object(rag.httpx, "AsyncClient", _fake_client_factory(posts)):
        asyncio.run(rag.search_knowledge("dns", method="vector", tier="1"))
    body = next(p["json"] for p in posts if p["json"] is not None)
    assert body["query"]["bool"]["filter"] == [{"term": {"tier": "1"}}]
    assert "knn" in body["query"]["bool"]["must"][0]


def test_ingest_field_descriptions_tier_field_no_embedding() -> None:
    # Folded-in field-defs carry tier="field" and NO embedding key by default.
    posts: list = []
    get_json = {
        "fields": [
            {"name": "dns.query", "type": "keyword", "description": "the DNS query"},
            {"name": "source.ip", "type": "ip"},
        ]
    }
    factory = _fake_client_factory(posts, get_json=get_json)
    with mock.patch.object(rag.httpx, "AsyncClient", factory):
        count = asyncio.run(
            rag.ingest_field_descriptions("http://api:5000", None, include_embeddings=False)
        )
    docs = _docs_from_posts(posts)
    assert count == 2
    assert len(docs) == 2
    for d in docs:
        assert d["tier"] == "field"
        assert d["category"] == "field"
        assert d["source"] == "mapi_fields"
        assert "embedding" not in d


def test_ingest_grounding_corpus_doc_mapping() -> None:
    # Parse -> doc mapping: one tier:1 per dashboard (85), per-panel tier:2
    # under the parent uuid, tier:1 embedded / tier:2 embedding-less.
    posts: list = []
    factory = _fake_client_factory(posts)
    with mock.patch.object(rag, "get_embedding", _fake_embed), \
            mock.patch.object(rag.httpx, "AsyncClient", factory):
        result = asyncio.run(rag.ingest_grounding_corpus())

    docs = _docs_from_posts(posts)
    tier1 = [d for d in docs if d.get("tier") == "1"]
    tier2 = [d for d in docs if d.get("tier") == "2"]

    # One tier:1 doc per corpus dashboard — 85 at the pin (CORPUS_CONTRACT §3).
    assert len(tier1) == 85
    assert result["dashboards"] == 85
    assert result["tier1_docs"] == 85
    assert result["tier2_docs"] == len(tier2) > 0
    assert result["total"] == len(tier1) + len(tier2)

    # tier:1 docs carry uuid/title/keywords + an embedding of the right dim.
    uuids1 = set()
    for d in tier1:
        assert d["uuid"] and d["title"]
        assert "keywords" in d
        assert len(d["embedding"]) == _EMBED_DIM
        uuids1.add(d["uuid"])
    # tier:1 uuids are distinct (85 distinct dashboards).
    assert len(uuids1) == 85

    # tier:2 docs are per-panel under a parent tier:1 uuid, embedding-less.
    for d in tier2:
        assert d["uuid"] in uuids1
        assert d["title"]
        assert "embedding" not in d


def test_ingest_grounding_corpus_action_lines_have_no_id() -> None:
    # Bulk action lines use auto-id (no explicit _id), same as field-defs.
    posts: list = []
    factory = _fake_client_factory(posts)
    with mock.patch.object(rag, "get_embedding", _fake_embed), \
            mock.patch.object(rag.httpx, "AsyncClient", factory):
        asyncio.run(rag.ingest_grounding_corpus())
    action_lines = []
    for p in posts:
        content = p.get("content")
        if not content:
            continue
        body_lines = [ln for ln in content.splitlines() if ln.strip()]
        action_lines.extend(body_lines[0::2])
    assert action_lines  # some bulk was written
    assert all(ln == '{"index":{}}' for ln in action_lines)
