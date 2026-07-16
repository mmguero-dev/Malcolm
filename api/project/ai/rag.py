"""RAG pipeline — semantic search over Malcolm field documentation.

Uses Ollama for embeddings and OpenSearch k-NN for vector storage.
Ingests field descriptions from Malcolm's /mapi/fields endpoint and
makes them searchable by natural language queries.
"""

import logging

import httpx

from .connections import (
    OPENSEARCH_URL as _OS_URL, OPENSEARCH_AUTH as _OS_AUTH, OPENSEARCH_VERIFY_SSL as _OS_VERIFY,
    OLLAMA_URL as _OLLAMA_URL, OLLAMA_EMBED_MODEL as _EMBED_MODEL,
    MALCOLM_API_VERIFY_SSL as _API_VERIFY,
)

logger = logging.getLogger(__name__)

# dimension depends on the model (nomic-embed-text is 768)
_EMBED_DIM = 768

_RAG_INDEX = 'malcolm_knowledge'

# Unified grounding index (OQ-002): a single tier-filtered index that replaces
# the standalone `malcolm_knowledge`. Tier-1 = hybrid query filtered `tier:1`;
# Tier-2 = `term uuid:X` against this SAME index (no cross-index join); the
# `/mapi/fields` field-defs are folded in as `tier:field` docs. Introduced
# additively here (M1-I2-01); the live paths are migrated onto it by M1-I2-03.
_GROUNDING_INDEX = 'malcolm-ai-grounding'


async def get_embedding(text, client=None):
    """Get embedding vector from Ollama."""
    should_close = client is None
    if client is None:
        client = httpx.AsyncClient(timeout=30.0)
    try:
        resp = await client.post(
            f"{_OLLAMA_URL}/api/embeddings",
            json={"model": _EMBED_MODEL, "prompt": text},
        )
        resp.raise_for_status()
        return resp.json()["embedding"]
    finally:
        if should_close:
            await client.aclose()


async def create_knowledge_index():
    """Create the k-NN index for Malcolm knowledge."""
    body = {
        "settings": {
            "index": {
                "knn": True,
                "knn.algo_param.ef_search": 100,
            },
            "number_of_shards": 1,
            "number_of_replicas": 0,
        },
        "mappings": {
            "properties": {
                "text": {"type": "text"},
                "field_name": {"type": "keyword"},
                "category": {"type": "keyword"},
                "source": {"type": "keyword"},
                "embedding": {
                    "type": "knn_vector",
                    "dimension": _EMBED_DIM,
                    "method": {
                        "name": "hnsw",
                        "space_type": "l2",
                        "engine": "lucene",
                    },
                },
            },
        },
    }

    async with httpx.AsyncClient(verify=_OS_VERIFY, auth=_OS_AUTH, timeout=15.0) as client:
        # Delete if exists
        await client.delete(f"{_OS_URL}/{_RAG_INDEX}")
        resp = await client.put(
            f"{_OS_URL}/{_RAG_INDEX}",
            json=body,
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        logger.info("Created knowledge index: %s", _RAG_INDEX)
        return resp.json()


def _grounding_index_body():
    """Build the index-creation body for the unified `malcolm-ai-grounding` index.

    Pure / side-effect-free so the mapping+settings can be asserted offline
    (no live OpenSearch). Mirrors `create_knowledge_index`'s settings and HNSW
    method structure, with two deliberate changes for the grounding contract:
    `space_type` is `cosine` (OQ-001) and `tier`/`uuid` keyword fields plus a
    `title`/`keywords` text pair are added for the single-index topology
    (OQ-002). The folded-in `tier:field` docs' own `field_name`/`category`/
    `source` fields are retained (see below).
    """
    return {
        "settings": {
            "index": {
                "knn": True,
                "knn.algo_param.ef_search": 100,
            },
            "number_of_shards": 1,
            "number_of_replicas": 0,
        },
        "mappings": {
            "properties": {
                "tier": {"type": "keyword"},
                "uuid": {"type": "keyword"},
                "title": {"type": "text"},
                "text": {"type": "text"},
                # array-friendly + BM25-searchable
                "keywords": {"type": "text"},
                # Retained from the folded-in `tier:field` docs: `field_name`
                # carries the ×3 BM25 boost in search_knowledge (the highest in
                # the query, above `text`'s ×2), so dropping it would silently
                # break the search_fields path the fold-in exists to preserve.
                "field_name": {"type": "keyword"},
                "category": {"type": "keyword"},
                "source": {"type": "keyword"},
                "embedding": {
                    "type": "knn_vector",
                    # space_type=cosine, dimension=_EMBED_DIM (768 after
                    # M1-I2-02's nomic-embed-text swap). `tier:field` docs are
                    # folded in without embeddings and may omit this field —
                    # a knn_vector mapping does not force every doc to carry it.
                    "dimension": _EMBED_DIM,
                    "method": {
                        "name": "hnsw",
                        "space_type": "cosine",
                        "engine": "lucene",
                    },
                },
            },
        },
    }


async def create_grounding_index():
    """Create the unified `malcolm-ai-grounding` k-NN index if absent.

    Idempotent / non-destructive (Rec 1): probes with HEAD and only PUTs the
    mapping when the index does not exist (404). NEVER issues a DELETE, so it
    refuses to clobber a populated grounding index. Purely additive alongside
    `create_knowledge_index`; the live retrieval/ingest paths are repointed at
    this index by M1-I2-03 (which also neutralizes the destructive
    delete-then-put footgun in `create_knowledge_index`).
    """
    body = _grounding_index_body()
    async with httpx.AsyncClient(verify=_OS_VERIFY, auth=_OS_AUTH, timeout=15.0) as client:
        head = await client.head(f"{_OS_URL}/{_GROUNDING_INDEX}")
        if head.status_code == 200:
            logger.info("Grounding index already exists: %s (no-op)", _GROUNDING_INDEX)
            return {"acknowledged": True, "already_exists": True, "index": _GROUNDING_INDEX}
        resp = await client.put(
            f"{_OS_URL}/{_GROUNDING_INDEX}",
            json=body,
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        logger.info("Created grounding index: %s", _GROUNDING_INDEX)
        return resp.json()


async def ingest_field_descriptions(malcolm_api_url, malcolm_auth=None,
                                    include_embeddings=False):
    """Ingest field descriptions from Malcolm's /mapi/fields endpoint.

    Args:
        malcolm_api_url: Malcolm API base URL (e.g. http://api:5000)
        malcolm_auth: (user, pass) tuple for Malcolm API
        include_embeddings: Whether to generate vector embeddings (slow)
    """
    async with httpx.AsyncClient(verify=_API_VERIFY, auth=malcolm_auth, timeout=30.0) as api_client:
        resp = await api_client.get(f"{malcolm_api_url}/mapi/fields")
        resp.raise_for_status()
        fields_data = resp.json()

    fields = fields_data.get("fields", [])
    if isinstance(fields, dict):
        field_list = []
        for name, info in fields.items():
            if isinstance(info, dict):
                field_list.append({"name": name, **info})
            else:
                field_list.append({"name": name, "type": str(info)})
        fields = field_list

    logger.info("Ingesting %d field descriptions (embeddings=%s)", len(fields), include_embeddings)

    embed_client = httpx.AsyncClient(timeout=60.0) if include_embeddings else None
    os_client = httpx.AsyncClient(verify=_OS_VERIFY, auth=_OS_AUTH, timeout=15.0)

    # Bulk ingest for speed
    bulk_body = []
    ingested = 0
    try:
        for field in fields:
            name = field.get("name", field.get("field", ""))
            if not name:
                continue

            field_type = field.get("type", "")
            description = field.get("description", "")
            text = f"Field: {name}"
            if field_type:
                text += f" (type: {field_type})"
            if description:
                text += f" — {description}"
            else:
                parts = name.replace(".", " ").replace("_", " ").split()
                text += f" — {' '.join(parts)}"

            doc = {
                "text": text,
                "field_name": name,
                "category": "field",
                "source": "mapi_fields",
            }

            if include_embeddings and embed_client:
                doc["embedding"] = await get_embedding(text, embed_client)

            # Bulk API format: action line + doc line
            bulk_body.append('{"index":{}}')
            import json
            bulk_body.append(json.dumps(doc))
            ingested += 1

            # Flush every 200 docs
            if len(bulk_body) >= 400:
                await _flush_bulk(os_client, bulk_body)
                bulk_body.clear()
                logger.info("Ingested %d/%d fields", ingested, len(fields))

        # Final flush
        if bulk_body:
            await _flush_bulk(os_client, bulk_body)

    finally:
        if embed_client:
            await embed_client.aclose()
        await os_client.aclose()

    # Refresh
    async with httpx.AsyncClient(verify=_OS_VERIFY, auth=_OS_AUTH, timeout=15.0) as client:
        await client.post(f"{_OS_URL}/{_RAG_INDEX}/_refresh")

    logger.info("Ingested %d field descriptions into %s", ingested, _RAG_INDEX)
    return ingested


async def _flush_bulk(client, bulk_lines):
    """Send a bulk index request."""
    body = "\n".join(bulk_lines) + "\n"
    resp = await client.post(
        f"{_OS_URL}/{_RAG_INDEX}/_bulk",
        content=body,
        headers={"Content-Type": "application/x-ndjson"},
    )
    resp.raise_for_status()


async def search_knowledge(query, k=5, method="text"):
    """Search the knowledge base using text matching or semantic search.

    Args:
        query: Natural language query
        k: Number of results to return
        method: Search method — 'text' (BM25, default) or 'vector' (k-NN)

    Returns:
        List of matching documents with scores
    """
    if method == "vector":
        embedding = await get_embedding(query)
        body = {
            "size": k,
            "query": {
                "knn": {
                    "embedding": {"vector": embedding, "k": k},
                },
            },
            "_source": ["text", "field_name", "category", "source"],
        }
    else:
        # BM25 text search — works reliably without a dedicated embedding model
        body = {
            "size": k,
            "query": {
                "bool": {
                    "should": [
                        {"match": {"text": {"query": query, "boost": 2}}},
                        {"match": {"field_name": {"query": query, "boost": 3}}},
                    ],
                },
            },
            "_source": ["text", "field_name", "category", "source"],
        }

    async with httpx.AsyncClient(verify=_OS_VERIFY, auth=_OS_AUTH, timeout=15.0) as client:
        resp = await client.post(
            f"{_OS_URL}/{_RAG_INDEX}/_search",
            json=body,
            headers={"Content-Type": "application/json"},
        )
        if resp.status_code == 404:
            return []
        resp.raise_for_status()
        data = resp.json()

    return [
        {
            "text": hit["_source"]["text"],
            "field_name": hit["_source"].get("field_name", ""),
            "score": hit["_score"],
        }
        for hit in data.get("hits", {}).get("hits", [])
    ]


async def index_exists():
    """Check if the knowledge index exists."""
    async with httpx.AsyncClient(verify=_OS_VERIFY, auth=_OS_AUTH, timeout=5.0) as client:
        resp = await client.head(f"{_OS_URL}/{_RAG_INDEX}")
        return resp.status_code == 200
