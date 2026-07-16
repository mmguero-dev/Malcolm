"""RAG pipeline — semantic search over Malcolm field documentation.

Uses Ollama for embeddings and OpenSearch k-NN for vector storage.
Ingests field descriptions from Malcolm's /mapi/fields endpoint and
makes them searchable by natural language queries.
"""

import json
import logging
from pathlib import Path

import httpx

from .connections import (
    OPENSEARCH_URL as _OS_URL, OPENSEARCH_AUTH as _OS_AUTH, OPENSEARCH_VERIFY_SSL as _OS_VERIFY,
    OLLAMA_URL as _OLLAMA_URL, OLLAMA_EMBED_MODEL as _EMBED_MODEL,
    MALCOLM_API_VERIFY_SSL as _API_VERIFY,
)

logger = logging.getLogger(__name__)

# dimension depends on the model (nomic-embed-text is 768)
_EMBED_DIM = 768

# Unified grounding index (OQ-002): a single tier-filtered index that replaces
# the standalone `malcolm_knowledge`. Tier-1 = hybrid query filtered `tier:1`;
# Tier-2 = `term uuid:X` against this SAME index (no cross-index join); the
# `/mapi/fields` field-defs are folded in as `tier:field` docs. Introduced
# additively here (M1-I2-01); the live paths are migrated onto it by M1-I2-03.
_GROUNDING_INDEX = 'malcolm-ai-grounding'

# malcolm_knowledge retired (OQ-002); the legacy _RAG_INDEX name now aliases the
# unified grounding index so search_knowledge/ingest/index_exists all target it.
_RAG_INDEX = _GROUNDING_INDEX

# Vendored `llm-doc` dashboard corpus (M1-I1-07 snapshot); the content
# source-of-truth ingested by `ingest_grounding_corpus`. Resolved from this
# file so it is cwd-independent (mirrors gen_tier0._CORPUS_FILE).
_CORPUS_FILE = (
    Path(__file__).resolve().parent
    / "config" / "grounding" / "corpus" / "dashboards-reference.md"
)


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


def _grounding_index_body():
    """Build the index-creation body for the unified `malcolm-ai-grounding` index.

    Pure / side-effect-free so the mapping+settings can be asserted offline
    (no live OpenSearch). Mirrors the legacy knowledge index's settings and HNSW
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
    refuses to clobber a populated grounding index. As of M1-I2-03 this is the
    ONLY index creator: the live retrieval/ingest paths (`search_knowledge`,
    `ingest_*`, `index_exists`) target this index, and the legacy destructive
    delete-then-put creator has been removed, so an operator's
    `build_knowledge_base` rebuild is now a non-destructive partial re-ingest.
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
                # OQ-002 fold-in: field-defs become `tier:field` docs in the
                # unified grounding index (search_fields queries them via
                # search_knowledge(..., tier="field")). No `embedding` key by
                # default (include_embeddings=False) — Rec 6, tolerated by the
                # M1-I2-01 mapping (knn_vector does not force every doc to carry
                # a vector).
                "tier": "field",
            }

            if include_embeddings and embed_client:
                doc["embedding"] = await get_embedding(text, embed_client)

            # Bulk API format: action line + doc line
            bulk_body.append('{"index":{}}')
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


def _parse_visualizations_by_uuid(lines):
    """Map dashboard ``uuid -> [panel names]`` from each entry's
    ``#### Visualizations`` subsection.

    Reuses the Tier-0 generator's entry-block boundary regexes + skip rule so
    the entry definition and the UUID join key stay byte-identical to
    ``gen_tier0._parse_entries`` (CORPUS_CONTRACT §4 parse-tolerance). This is
    the ``#### Visualizations`` analog of ``gen_tier0._extract_fields`` (same
    ``_H4_RE`` / ``_FIELD_RE``, subsection literal ``"Visualizations"``, which
    every entry carries, 85/85). Keyed by uuid so callers join it to the
    authoritative ``_parse_entries`` output.
    """
    from project.ai.tools.gen_tier0 import (
        _H2_RE, _H3_RE, _H4_RE, _FIELD_RE, _CORPUS_ID_RE, _SKIP_GROUPS,
    )

    viz: dict[str, list[str]] = {}
    current_group = None
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]

        h2 = _H2_RE.match(line)
        if h2:
            current_group = h2.group(1).strip()
            i += 1
            continue

        h3 = _H3_RE.match(line)
        if not h3:
            i += 1
            continue

        # Collect this ### block up to the next ###/## heading (same bounds as
        # _parse_entries).
        j = i + 1
        block = []
        while j < n and not _H3_RE.match(lines[j]) and not _H2_RE.match(lines[j]):
            block.append(lines[j])
            j += 1

        block_text = "\n".join(block)
        id_match = _CORPUS_ID_RE.search(block_text)
        if current_group in _SKIP_GROUPS or id_match is None:
            i = j
            continue

        uuid = id_match.group(1).lower()
        panels: list[str] = []
        in_viz = False
        for ln in block:
            h4 = _H4_RE.match(ln)
            if h4:
                in_viz = h4.group(1).strip() == "Visualizations"
                continue
            if not in_viz:
                continue
            if ln.strip().startswith("---"):
                break
            if not ln.strip():
                continue
            m = _FIELD_RE.match(ln)
            if m:
                panels.append(m.group(1).strip().strip("`").strip())
        viz[uuid] = panels
        i = j

    return viz


async def ingest_grounding_corpus(corpus_path=None, include_tier2_embeddings=False):
    """Ingest the vendored ``llm-doc`` dashboard corpus into the grounding index.

    Parses the vendored corpus (M1-I1-07 snapshot) with the SAME Tier-0 parser
    (``gen_tier0._parse_entries`` + a mirrored ``#### Visualizations``
    extractor — no divergent fork) and bulk-writes two doc classes into
    ``_GROUNDING_INDEX``:

      * **Tier-1** (``tier:"1"``, one per dashboard uuid): ``title`` +
        fields-of-interest ``keywords`` + first-sentence ``text`` hint, WITH a
        nomic-embed-text ``embedding`` of ``title + keywords + hint`` — the
        concise, vector-searchable nav doc.
      * **Tier-2** (``tier:"2"``, per-panel under the parent uuid): one doc per
        ``#### Visualizations`` panel name. Ingested WITHOUT embeddings by
        default: M1-I2-04 fetches Tier-2 by ``term uuid:X`` (not vector search),
        so embedding them would be wasted cost. Pass
        ``include_tier2_embeddings=True`` to opt in.

    Ingests ALL corpus entries (the corpus is the content source-of-truth — no
    filtering by the ``config/dashboards/*.yml`` catalog; the 85-vs-61 UUID
    drift is reconciled informationally by M1-I1-07, not by dropping entries).
    Reuses ``_flush_bulk`` + the ``_refresh`` idiom; action lines carry no
    explicit ``_id`` (auto-id), same as ``ingest_field_descriptions``.
    """
    from project.ai.tools.gen_tier0 import _parse_entries, _first_sentence

    path = Path(corpus_path) if corpus_path else _CORPUS_FILE
    lines = path.read_text(encoding="utf-8").splitlines()
    entries = _parse_entries(lines)
    viz_by_uuid = _parse_visualizations_by_uuid(lines)

    logger.info(
        "Ingesting grounding corpus: %d dashboards from %s", len(entries), path,
    )

    embed_client = httpx.AsyncClient(timeout=60.0)
    os_client = httpx.AsyncClient(verify=_OS_VERIFY, auth=_OS_AUTH, timeout=30.0)

    bulk_body = []
    tier1 = 0
    tier2 = 0
    try:
        for e in entries:
            uuid = e["uuid"]
            title = e["title"]
            keywords = " ".join(e.get("fields_of_interest") or [])
            hint = _first_sentence(e.get("description") or "")

            embed_text = " ".join(p for p in (title, keywords, hint) if p)
            tier1_doc = {
                "tier": "1",
                "uuid": uuid,
                "title": title,
                "text": hint,
                "keywords": keywords,
                "embedding": await get_embedding(embed_text, embed_client),
            }
            bulk_body.append('{"index":{}}')
            bulk_body.append(json.dumps(tier1_doc))
            tier1 += 1

            for panel in viz_by_uuid.get(uuid, []):
                tier2_doc = {
                    "tier": "2",
                    "uuid": uuid,
                    "title": panel,
                    "text": f"{panel} ({title})",
                }
                if include_tier2_embeddings:
                    tier2_doc["embedding"] = await get_embedding(
                        f"{panel} {title}", embed_client,
                    )
                bulk_body.append('{"index":{}}')
                bulk_body.append(json.dumps(tier2_doc))
                tier2 += 1

            # Flush in batches (action+doc pairs, so an even count).
            if len(bulk_body) >= 400:
                await _flush_bulk(os_client, bulk_body)
                bulk_body.clear()
                logger.info("Ingested %d tier:1 + %d tier:2 docs so far", tier1, tier2)

        if bulk_body:
            await _flush_bulk(os_client, bulk_body)
    finally:
        await embed_client.aclose()
        await os_client.aclose()

    # Refresh so the newly-ingested docs are immediately searchable.
    async with httpx.AsyncClient(verify=_OS_VERIFY, auth=_OS_AUTH, timeout=15.0) as client:
        await client.post(f"{_OS_URL}/{_RAG_INDEX}/_refresh")

    logger.info(
        "Ingested grounding corpus into %s: %d tier:1 + %d tier:2 docs (%d dashboards)",
        _RAG_INDEX, tier1, tier2, len(entries),
    )
    return {
        "dashboards": len(entries),
        "tier1_docs": tier1,
        "tier2_docs": tier2,
        "total": tier1 + tier2,
    }


async def search_knowledge(query, k=5, method="text", tier=None):
    """Search the knowledge base using text matching or semantic search.

    Args:
        query: Natural language query
        k: Number of results to return
        method: Search method — 'text' (BM25, default) or 'vector' (k-NN)
        tier: Optional tier constraint (e.g. '1', '2', 'field'). When not None,
            a `{"term": {"tier": tier}}` filter is applied in BOTH the text and
            vector branches by wrapping the base query under `bool.must` and
            adding `bool.filter`. M1-I2-03 adds this minimal shared tier filter;
            M1-I2-04 builds the hybrid RRF Tier-1 retrieval on top and MUST
            preserve this param (and the search_fields tier="field" path).

    Returns:
        List of matching documents with scores
    """
    # tier/uuid/title added (M1-I2-03) so callers (search_fields today; the
    # M1-I2-04 lazy Tier-2 `term uuid:X` retrieval next) can read them.
    _source = ["text", "field_name", "category", "source", "tier", "uuid", "title"]

    if method == "vector":
        embedding = await get_embedding(query)
        base_query = {
            "knn": {
                "embedding": {"vector": embedding, "k": k},
            },
        }
    else:
        # BM25 text search — works reliably without a dedicated embedding model
        base_query = {
            "bool": {
                "should": [
                    {"match": {"text": {"query": query, "boost": 2}}},
                    {"match": {"field_name": {"query": query, "boost": 3}}},
                ],
            },
        }

    if tier is not None:
        # Wrap so the term-filter constrains BOTH branches; unchanged default
        # (tier is None) leaves `base_query` bare — identical to the pre-M1-I2-03
        # query shape.
        query_body = {
            "bool": {
                "must": [base_query],
                "filter": [{"term": {"tier": tier}}],
            },
        }
    else:
        query_body = base_query

    body = {"size": k, "query": query_body, "_source": _source}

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
            "text": hit["_source"].get("text", ""),
            "field_name": hit["_source"].get("field_name", ""),
            "tier": hit["_source"].get("tier"),
            "uuid": hit["_source"].get("uuid"),
            "title": hit["_source"].get("title"),
            "score": hit["_score"],
        }
        for hit in data.get("hits", {}).get("hits", [])
    ]


async def index_exists():
    """Check if the knowledge index exists."""
    async with httpx.AsyncClient(verify=_OS_VERIFY, auth=_OS_AUTH, timeout=5.0) as client:
        resp = await client.head(f"{_OS_URL}/{_RAG_INDEX}")
        return resp.status_code == 200
