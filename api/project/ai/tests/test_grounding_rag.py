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
    # Settings identical to create_knowledge_index's (knn on, ef_search 100,
    # 1 shard, 0 replicas).
    settings = _grounding_index_body()["settings"]
    assert settings["index"]["knn"] is True
    assert settings["index"]["knn.algo_param.ef_search"] == 100
    assert settings["number_of_shards"] == 1
    assert settings["number_of_replicas"] == 0
