"""Direct-HTTP tool surface for the LangGraph agent (prop-langgraph-0513 P3.1).

This module exposes 19 Malcolm direct tools — 16 direct-HTTP tools (OpenSearch,
Arkime, Malcolm-API, NetBox) plus 2 grounding retrieval tools (M1-I2-05) plus 1
telemetry-introspection retrieval tool (M3-I2-04) — as LangChain
``@tool``-decorated functions (``StructuredTool`` instances under the hood). The
graph-side caller obtains them via :func:`build_direct_tools`; M2-I1-05's
``AuditedTool`` wrapper layers audit/state-injection on top.

Inventory (19; the 16 HTTP names byte-for-byte preserved for M3-P6.2 caller
migration):

  OpenSearch (5)
    - opensearch:search
    - opensearch:aggregate
    - opensearch:list_fields
    - opensearch:list_anomaly_detectors
    - opensearch:get_anomaly_results

  Arkime (6)
    - arkime:list_sessions
    - arkime:build_query
    - arkime:get_session_detail
    - arkime:export_pcap
    - arkime:hunt_create
    - arkime:hunt_status

  Malcolm-API (2)
    - malcolm_api:list_fields
    - malcolm_api:aggregate

  NetBox (3)
    - netbox:lookup_device
    - netbox:list_prefixes
    - netbox:get_interfaces

  Grounding (2)  — thin wrappers over ``project.ai.rag`` tiered retrieval,
                   each emitting the ``tier_hit`` signal (M1-I2-05, P2.3)
    - grounding:search_dashboards
    - grounding:get_dashboard_detail

  Telemetry introspection (1)  — READ-only lookup over the same-cluster
                   ``malcolm_ai_telemetry-*`` fact table: "seen this query
                   before, and which tier answered?" (M3-I2-04, P5.3)
    - telemetry:query_history

Audit §2.4 fixes embedded in this migration (proposal P3.1 "fixes" callouts):

  (a) **SSL-verify honors env vars.** The legacy hard-coded
      ``verify=False`` on a single shared async client is gone — the new
      ``@tool`` bodies pass ``verify=OPENSEARCH_VERIFY_SSL`` /
      ``verify=ARKIME_VERIFY_SSL`` / ``verify=MALCOLM_API_VERIFY_SSL`` /
      ``verify=NETBOX_VERIFY_SSL`` per service, all sourced from the
      env-var conventions in :mod:`project.ai.connections`
      (``NETBOX_VERIFY_SSL`` added in P3.1 to round out the pattern).
      Defaults remain ``false`` (backwards-compatible); a future proposal
      can flip the default once the deployment story for trusted CAs is
      settled.

  (b) **NetBox token wired into Authorization header.** The old code read
      ``NETBOX_TOKEN`` from env but never sent it. The new NetBox tool bodies
      send ``Authorization: Token <NETBOX_TOKEN>`` (NetBox's standard API
      auth scheme) on every request, falling back to HTTP-basic via
      ``NETBOX_AUTH`` if the token is empty.

State-injection: none of the 19 tools needs ``InjectedState`` today; they
are stateless and idempotent (within the limits of the underlying HTTP
services). Pagination wrapping (M2-I1-04) and audit wrapping (M2-I1-05) ride
on the outside via middleware/factory layers — those layers consume what
:func:`build_direct_tools` returns.

The legacy ``ToolRegistry`` shim, kept transiently during the M2 → M3
caller migration, was deleted by M3-I1-06 (proposal P6.3) once
``mcp/malcolm_server.py``, ``agent/loop.py``, and ``routes.py`` were all
migrated off it. This module now exposes only the ``@tool``-decorated
direct-HTTP surface.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

import httpx
from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

from ..connections import (
    ARKIME_AUTH,
    ARKIME_HEADERS,
    ARKIME_URL,
    ARKIME_VERIFY_SSL,
    MALCOLM_API_AUTH,
    MALCOLM_API_PREFIX,
    MALCOLM_API_URL,
    MALCOLM_API_VERIFY_SSL,
    NETBOX_AUTH,
    NETBOX_TOKEN,
    NETBOX_URL,
    NETBOX_VERIFY_SSL,
    OPENSEARCH_AUTH,
    OPENSEARCH_URL,
    OPENSEARCH_VERIFY_SSL,
)
from ..field_mappings import build_arkime_pcap_url
from ..rag import get_grounding_detail, search_grounding_dashboards
from .telemetry_query import query_telemetry_history

logger = logging.getLogger(__name__)

# Default per-tool HTTP timeout (30s) — preserves the prior behaviour
# of the legacy registry-shim execute path that this surface replaces.
_DEFAULT_TIMEOUT = 30.0


# --- helpers ---------------------------------------------------------------


def _netbox_headers(extra: Optional[dict[str, str]] = None) -> dict[str, str]:
    """Build NetBox request headers, honoring ``NETBOX_TOKEN`` (audit §2.4b).

    NetBox's API accepts ``Authorization: Token <token>``. The legacy code
    read ``NETBOX_TOKEN`` but never sent it; this helper closes that gap. We
    leave ``NETBOX_AUTH`` (HTTP-basic) untouched as a fallback for
    deployments that haven't issued a token yet — httpx will send both an
    Authorization header (token) and basic-auth if both are supplied, and
    NetBox honors the header.
    """

    headers: dict[str, str] = {"Accept": "application/json"}
    if NETBOX_TOKEN:
        headers["Authorization"] = f"Token {NETBOX_TOKEN}"
    if extra:
        headers.update(extra)
    return headers


def _netbox_auth() -> Optional[tuple[str, str]]:
    """Return basic-auth tuple for NetBox only when there's no token.

    Avoids confusing servers that don't accept both schemes simultaneously.
    """

    if NETBOX_TOKEN:
        return None
    return NETBOX_AUTH


async def _do_request(
    method: str,
    url: str,
    *,
    verify: bool,
    auth: Optional[tuple[str, str]] = None,
    timeout: float = _DEFAULT_TIMEOUT,
    **kwargs: Any,
) -> dict[str, Any]:
    """Run an httpx request and return parsed JSON or a structured error.

    Returns a ``{"error": "<message>"}`` envelope on failure — the same
    shape the prior registry-shim execute path returned, kept stable so
    downstream tool-result consumers don't need to special-case.
    """

    try:
        async with httpx.AsyncClient(verify=verify, auth=auth, timeout=timeout) as client:
            resp = await client.request(method, url, **kwargs)
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPStatusError as e:  # noqa: PERF203 — explicit branches preserved
        return {"error": f"HTTP {e.response.status_code}: {e.response.text[:200]}"}
    except Exception as e:  # pragma: no cover — network/parse errors
        return {"error": str(e)}


# --- args schemas ----------------------------------------------------------
#
# Pydantic schemas are derived automatically by ``@tool`` from each function's
# signature. We declare explicit ``args_schema`` BaseModels only where we
# want to constrain optional/default behavior in a way LangChain's auto
# derivation can't express cleanly (e.g. fields with both ``None``-default
# and a typed default-on-the-server-side).


class _OSSearchArgs(BaseModel):
    query: str = Field(default="*", description="Lucene query string")
    index: str = Field(default="arkime_sessions3-*", description="OpenSearch index pattern")
    limit: int = Field(default=100, description="Max documents to return")


class _OSAggregateArgs(BaseModel):
    field: str = Field(default="event.dataset", description="Field to aggregate on")
    index: str = Field(default="arkime_sessions3-*", description="OpenSearch index pattern")
    size: int = Field(default=10, description="Number of top buckets")
    query: Optional[str] = Field(default=None, description="Optional Lucene filter")


class _OSListFieldsArgs(BaseModel):
    index: str = Field(default="arkime_sessions3-*", description="OpenSearch index pattern")


class _OSListDetectorsArgs(BaseModel):
    pass


class _OSAnomalyResultsArgs(BaseModel):
    detector_id: str = Field(..., description="Detector ID from list_anomaly_detectors")
    start_time: str = Field(default="now-7d", description="Start time (OpenSearch date-math)")
    end_time: str = Field(default="now", description="End time (OpenSearch date-math)")


class _ArkimeListSessionsArgs(BaseModel):
    expression: str = Field(default="*", description="Arkime expression")
    limit: int = Field(default=100, description="Max sessions to return")


class _ArkimeBuildQueryArgs(BaseModel):
    expression: str = Field(default="*", description="Arkime expression")


class _ArkimeSessionDetailArgs(BaseModel):
    session_id: str = Field(..., description="Session ID from list_sessions")
    node: str = Field(default="", description="Arkime node name (optional)")


class _ArkimeExportPcapArgs(BaseModel):
    expression: str = Field(default="*", description="Arkime expression")


class _ArkimeHuntCreateArgs(BaseModel):
    search_text: str = Field(..., description="Text/pattern to find in packet payloads")
    expression: Optional[str] = Field(default=None, description="Optional Arkime filter")
    search_type: str = Field(default="ascii", description="'ascii', 'hex', or 'regex'")
    src_or_dst: str = Field(default="either", description="'src', 'dst', or 'either'")


class _ArkimeHuntStatusArgs(BaseModel):
    hunt_id: Optional[str] = Field(
        default=None,
        description="Specific hunt ID; if omitted, returns all hunts (legacy behavior)",
    )


class _NetBoxLookupArgs(BaseModel):
    query: str = Field(..., description="IP, hostname, device name, or CIDR")


class _NetBoxPrefixesArgs(BaseModel):
    site: Optional[str] = Field(default=None, description="Site slug filter")
    vlan: Optional[int] = Field(default=None, description="VLAN ID filter")


class _NetBoxInterfacesArgs(BaseModel):
    device: str = Field(..., description="Device name")


class _APIFieldsArgs(BaseModel):
    pass


class _APIAggregateArgs(BaseModel):
    field: str = Field(default="event.provider", description="Field to aggregate on")


class _GroundingSearchArgs(BaseModel):
    query: str = Field(..., description="Natural-language topic, e.g. 'dns tunneling activity'")
    k: int = Field(default=5, description="Max dashboards to return")


class _GroundingDetailArgs(BaseModel):
    uuid: str = Field(..., description="Dashboard UUID from search_dashboards results")
    k: int = Field(default=50, description="Max per-panel detail chunks to return")


class _TelemetryHistoryArgs(BaseModel):
    query: str = Field(
        ...,
        description=(
            "Natural-language query to check against prior telemetry. It is "
            "hashed before lookup; the raw text is never stored or returned."
        ),
    )


# --- OpenSearch tools ------------------------------------------------------


@tool("opensearch:search", args_schema=_OSSearchArgs)
async def opensearch_search(
    query: str = "*", index: str = "arkime_sessions3-*", limit: int = 100
) -> dict[str, Any]:
    """Search OpenSearch for network log documents.

    Params: query (Lucene string, e.g. 'event.dataset:weird AND source.ip:10.0.0.1'),
    index (default: arkime_sessions3-*), limit (default: 100).
    Returns: total count and matching documents.
    """

    body = {
        "size": limit,
        "query": {"query_string": {"query": query}},
        "sort": [{"@timestamp": {"order": "desc"}}],
    }
    return await _do_request(
        "POST",
        f"{OPENSEARCH_URL}/{index}/_search",
        verify=OPENSEARCH_VERIFY_SSL,
        auth=OPENSEARCH_AUTH,
        json=body,
        headers={"Content-Type": "application/json"},
    )


@tool("opensearch:aggregate", args_schema=_OSAggregateArgs)
async def opensearch_aggregate(
    field: str = "event.dataset",
    index: str = "arkime_sessions3-*",
    size: int = 10,
    query: Optional[str] = None,
) -> dict[str, Any]:
    """Run an aggregation on a field in OpenSearch.

    Params: field (e.g. 'network.protocol'), size (default: 10),
    query (optional Lucene filter).
    Returns: top value buckets with counts.
    """

    body: dict[str, Any] = {
        "size": 0,
        "aggs": {"result": {"terms": {"field": field, "size": size}}},
    }
    if query:
        body["query"] = {"query_string": {"query": query}}
    return await _do_request(
        "POST",
        f"{OPENSEARCH_URL}/{index}/_search",
        verify=OPENSEARCH_VERIFY_SSL,
        auth=OPENSEARCH_AUTH,
        json=body,
        headers={"Content-Type": "application/json"},
    )


@tool("opensearch:list_fields", args_schema=_OSListFieldsArgs)
async def opensearch_list_fields(index: str = "arkime_sessions3-*") -> dict[str, Any]:
    """List available fields and their types for an index.

    Params: index (default: arkime_sessions3-*).
    Returns: field names and types. Use this to discover what fields exist.
    """

    return await _do_request(
        "GET",
        f"{OPENSEARCH_URL}/{index}/_mapping",
        verify=OPENSEARCH_VERIFY_SSL,
        auth=OPENSEARCH_AUTH,
    )


@tool("opensearch:list_anomaly_detectors", args_schema=_OSListDetectorsArgs)
async def opensearch_list_anomaly_detectors() -> dict[str, Any]:
    """List configured anomaly detectors in OpenSearch.

    Returns: detector names, IDs, monitored indices, feature names.
    Use this to discover what anomaly detection is available.
    """

    body = {
        "query": {"match_all": {}},
        "size": 50,
        "_source": ["name", "description", "indices", "feature_attributes"],
    }
    return await _do_request(
        "POST",
        f"{OPENSEARCH_URL}/_plugins/_anomaly_detection/detectors/_search",
        verify=OPENSEARCH_VERIFY_SSL,
        auth=OPENSEARCH_AUTH,
        json=body,
        headers={"Content-Type": "application/json"},
    )


@tool("opensearch:get_anomaly_results", args_schema=_OSAnomalyResultsArgs)
async def opensearch_get_anomaly_results(
    detector_id: str, start_time: str = "now-7d", end_time: str = "now"
) -> dict[str, Any]:
    """Get anomaly detection results for a detector.

    Params: detector_id (from list_anomaly_detectors),
    start_time (default: now-7d), end_time (default: now).
    Returns: anomaly grades, confidence scores, timestamps.
    """

    body = {
        "size": 20,
        "query": {
            "bool": {
                "must": [
                    {"term": {"detector_id": detector_id}},
                    {"range": {"data_start_time": {"gte": start_time, "lte": end_time}}},
                ]
            }
        },
        "sort": [{"anomaly_grade": {"order": "desc"}}],
    }
    return await _do_request(
        "POST",
        f"{OPENSEARCH_URL}/.opendistro-anomaly-results*/_search",
        verify=OPENSEARCH_VERIFY_SSL,
        auth=OPENSEARCH_AUTH,
        json=body,
        headers={"Content-Type": "application/json"},
    )


# --- Arkime tools ----------------------------------------------------------


@tool("arkime:list_sessions", args_schema=_ArkimeListSessionsArgs)
async def arkime_list_sessions(expression: str = "*", limit: int = 100) -> dict[str, Any]:
    """Search Arkime sessions with an expression.

    Params: expression (Arkime syntax, e.g. 'ip.src == 10.0.0.1 && protocols == dns'),
    limit (default: 100).
    IMPORTANT: Quote values with special characters: communityId == "1:abc+def=".
    Returns: session count, session data, sessions_url, pcap_url.
    """

    return await _do_request(
        "GET",
        f"{ARKIME_URL}/api/sessions",
        verify=ARKIME_VERIFY_SSL,
        auth=ARKIME_AUTH,
        headers=ARKIME_HEADERS,
        params={"expression": expression, "length": limit, "date": "-1"},
    )


@tool("arkime:build_query", args_schema=_ArkimeBuildQueryArgs)
async def arkime_build_query(expression: str = "*") -> dict[str, Any]:
    """Validate an Arkime expression and compile to OpenSearch DSL.

    Params: expression (Arkime syntax).
    Returns: valid flag, compiled query, sessions_url, pcap_url.
    """

    return await _do_request(
        "POST",
        f"{ARKIME_URL}/api/buildquery",
        verify=ARKIME_VERIFY_SSL,
        auth=ARKIME_AUTH,
        headers=ARKIME_HEADERS,
        json={"expression": expression, "date": "-1"},
    )


@tool("arkime:get_session_detail", args_schema=_ArkimeSessionDetailArgs)
async def arkime_get_session_detail(session_id: str, node: str = "") -> dict[str, Any]:
    """Get full detail for a single Arkime session.

    Params: session_id (from list_sessions results), node (Arkime node name).
    Returns: complete session metadata, packet info, protocol details.
    """

    if node:
        url = f"{ARKIME_URL}/api/session/{node}/{session_id}/detail"
    else:
        url = f"{ARKIME_URL}/api/session/{session_id}/detail"
    return await _do_request(
        "GET",
        url,
        verify=ARKIME_VERIFY_SSL,
        auth=ARKIME_AUTH,
        headers=ARKIME_HEADERS,
    )


@tool("arkime:export_pcap", args_schema=_ArkimeExportPcapArgs)
async def arkime_export_pcap(expression: str = "*") -> dict[str, Any]:
    """Build a PCAP download URL for matching sessions.

    Params: expression (Arkime syntax).
    Returns: download URL. This is a high-cost operation.

    **Fails closed on an unconstrained expression.** With ``date=-1`` below,
    an ``expression`` of ``"*"`` or ``""`` means *the entire capture, all
    time*. This tool is ``destructive: true`` in the manifest, so reaching it
    at all means an operator already approved it at the HITL gate — but they
    approved the request they SAW ("export pcap for community id X"), not a
    full-capture dump. Silently widening an approved narrow export into a
    total one violates that consent.

    This is a real path, not a hypothetical: measured live 2026-07-20, 35% of
    runs of a filtered export request reached this tool with ``"*"`` because
    the model emitted a filter shape the translator did not recognise. Shape
    coverage is best-effort and will always lag the model; refusing here does
    not. Only an incidental Arkime 401 stopped a full-capture export during
    that rehearsal.
    """

    if not expression or expression.strip() in ("*", ""):
        return {
            "error": (
                "Refusing unconstrained PCAP export: no filter could be "
                "derived from the request, and an unfiltered export would "
                "download the entire capture across all time. Re-issue with "
                "an explicit Arkime expression, e.g. 'ip.src == 10.0.0.1'."
            ),
            "expression": expression,
            "refused": True,
        }

    # Return the download URL; do NOT stream the capture through the agent.
    #
    # This previously GET'd /api/sessions/pcap and handed the response to
    # ``_do_request``, which calls ``.json()`` on it. That endpoint returns
    # raw PCAP BYTES, so every successful export died with
    # "'utf-8' codec can't decode byte 0xd4 in position 0" — a decode error
    # standing in for what was actually a success. It stayed invisible until
    # the Arkime identity header landed, because before that the call 401'd
    # and never reached the body.
    #
    # Returning the URL is also what this tool's docstring has always
    # promised, and it is the right shape regardless: a matching export can
    # be gigabytes, and pulling that into the agent would put it through the
    # audit trail and the LLM context. The operator clicks the link and
    # Arkime streams it to them directly.
    return {
        "url": build_arkime_pcap_url(expression),
        "expression": expression,
        "note": "Open the URL to download the matching PCAP from Arkime.",
    }


@tool("arkime:hunt_create", args_schema=_ArkimeHuntCreateArgs)
async def arkime_hunt_create(
    search_text: str,
    expression: Optional[str] = None,
    search_type: str = "ascii",
    src_or_dst: str = "either",
) -> dict[str, Any]:
    """Create an Arkime hunt job to search packet payloads for strings or patterns.

    Params: search_text (text to find), expression (optional Arkime filter),
    search_type ('ascii', 'hex', or 'regex').
    Returns: hunt_id. Poll arkime:hunt_status for results.
    This is a high-cost operation.
    """

    body: dict[str, Any] = {
        "totalSessions": 0,
        "name": f"AI Hunt: {search_text[:50]}",
        "size": 10000,
        "search": search_text,
        "searchType": search_type,
        "type": src_or_dst,
        "src": src_or_dst in ("src", "either"),
        "dst": src_or_dst in ("dst", "either"),
    }
    if expression:
        body["query"] = {"expression": expression}
    return await _do_request(
        "POST",
        f"{ARKIME_URL}/api/hunt",
        verify=ARKIME_VERIFY_SSL,
        auth=ARKIME_AUTH,
        headers=ARKIME_HEADERS,
        json=body,
    )


@tool("arkime:hunt_status", args_schema=_ArkimeHuntStatusArgs)
async def arkime_hunt_status(hunt_id: Optional[str] = None) -> dict[str, Any]:
    """Check the status of an Arkime hunt job.

    Params: hunt_id (from hunt_create).
    Returns: status, matched sessions count, searched count.
    """

    # Legacy behavior: GET /api/hunts returns all hunts; caller filters by id.
    # We preserve that shape rather than calling a per-id endpoint that the
    # current code never hit.
    _ = hunt_id  # accepted for forward-compat / signature stability
    return await _do_request(
        "GET",
        f"{ARKIME_URL}/api/hunts",
        verify=ARKIME_VERIFY_SSL,
        auth=ARKIME_AUTH,
        headers=ARKIME_HEADERS,
    )


# --- Malcolm-API tools -----------------------------------------------------


@tool("malcolm_api:list_fields", args_schema=_APIFieldsArgs)
async def malcolm_api_list_fields() -> dict[str, Any]:
    """List all available fields across Malcolm indices.

    Returns: field names, types, and count.
    """

    return await _do_request(
        "GET",
        f"{MALCOLM_API_URL}/{MALCOLM_API_PREFIX}/fields",
        verify=MALCOLM_API_VERIFY_SSL,
        auth=MALCOLM_API_AUTH,
    )


@tool("malcolm_api:aggregate", args_schema=_APIAggregateArgs)
async def malcolm_api_aggregate(field: str = "event.provider") -> dict[str, Any]:
    """Quick aggregation via Malcolm API.

    Params: field (e.g. 'event.provider').
    Returns: top values and counts.
    """

    return await _do_request(
        "GET",
        f"{MALCOLM_API_URL}/{MALCOLM_API_PREFIX}/agg",
        verify=MALCOLM_API_VERIFY_SSL,
        auth=MALCOLM_API_AUTH,
        params={"field": field},
        follow_redirects=True,
    )


# --- NetBox tools ----------------------------------------------------------


@tool("netbox:lookup_device", args_schema=_NetBoxLookupArgs)
async def netbox_lookup_device(query: str) -> dict[str, Any]:
    """Look up a device, IP address, or asset in NetBox.

    Params: query (IP address, hostname, device name, or CIDR).
    Returns: device name, role, site, status, primary IP.
    """

    base = NETBOX_URL.rstrip("/")
    return await _do_request(
        "GET",
        f"{base}/api/ipam/ip-addresses/",
        verify=NETBOX_VERIFY_SSL,
        auth=_netbox_auth(),
        params={"q": query},
        headers=_netbox_headers(),
    )


@tool("netbox:list_prefixes", args_schema=_NetBoxPrefixesArgs)
async def netbox_list_prefixes(
    site: Optional[str] = None, vlan: Optional[int] = None
) -> dict[str, Any]:
    """List IP subnets/prefixes from NetBox.

    Params: site (optional site slug), vlan (optional VLAN ID).
    Use to determine what subnet an IP belongs to.
    """

    qp: dict[str, Any] = {"limit": 100}
    if site:
        qp["site"] = site
    if vlan is not None:
        qp["vlan_id"] = vlan
    base = NETBOX_URL.rstrip("/")
    return await _do_request(
        "GET",
        f"{base}/api/ipam/prefixes/",
        verify=NETBOX_VERIFY_SSL,
        auth=_netbox_auth(),
        params=qp,
        headers=_netbox_headers(),
    )


@tool("netbox:get_interfaces", args_schema=_NetBoxInterfacesArgs)
async def netbox_get_interfaces(device: str) -> dict[str, Any]:
    """Get network interfaces for a device from NetBox.

    Params: device (device name).
    Returns: interface names, MAC addresses, enabled status.
    """

    base = NETBOX_URL.rstrip("/")
    return await _do_request(
        "GET",
        f"{base}/api/dcim/interfaces/",
        verify=NETBOX_VERIFY_SSL,
        auth=_netbox_auth(),
        params={"device": device, "limit": 100},
        headers=_netbox_headers(),
    )


# --- Grounding tools -------------------------------------------------------
#
# Thin @tool wrappers over M1-I2-04's tiered grounding retrieval
# (``project.ai.rag``). Each return emits the load-bearing ``tier_hit``
# signal ("1" for the Tier-1 nav search, "2" for the lazy Tier-2 detail
# fetch) so the corpus-fitness loop (M2/P3) and telemetry (M3/P5) can tell
# which tier answered. Registered in ``_DIRECT_TOOLS`` below so
# ``build_direct_tools`` auto audit-wraps + paginates them, exactly like the
# HTTP tools (proposal P2.3).


@tool("grounding:search_dashboards", args_schema=_GroundingSearchArgs)
async def grounding_search_dashboards(query: str, k: int = 5) -> dict[str, Any]:
    """Find Malcolm dashboards by natural-language topic (Tier-1 nav search).

    Params: query (natural-language topic, e.g. 'dns tunneling activity'),
    k (default: 5).
    Returns: matching dashboards as title + uuid + rationale text, plus
    ``tier_hit`` ("1") and ``retrieval_mode`` (hybrid vs bm25_fallback).
    Pass a returned ``uuid`` to grounding:get_dashboard_detail for per-panel
    detail.
    """

    results = await search_grounding_dashboards(query, k=k)
    return {
        "dashboards": results,
        "count": len(results),
        "tier_hit": "1",
        "retrieval_mode": results[0]["retrieval_mode"] if results else "hybrid",
    }


@tool("grounding:get_dashboard_detail", args_schema=_GroundingDetailArgs)
async def grounding_get_dashboard_detail(uuid: str, k: int = 50) -> dict[str, Any]:
    """Fetch per-panel detail for a specific dashboard uuid (lazy Tier-2).

    Params: uuid (from grounding:search_dashboards results), k (default: 50).
    Returns: the dashboard's per-panel detail chunks, plus ``tier_hit`` ("2").
    Only call this once you have a uuid from a Tier-1 nav search.
    """

    results = await get_grounding_detail(uuid, k=k)
    return {
        "uuid": uuid,
        "panels": results,
        "count": len(results),
        "tier_hit": "2",
    }


# --- Telemetry introspection tool ------------------------------------------
#
# The runtime side of the corpus-fitness closed loop (M3-I2-04). A READ-only
# @tool over the SAME-cluster ``malcolm_ai_telemetry-*`` fact table (OQ-006):
# it lets the agent ask "have we answered this exact question before, and which
# tier answered?" without re-running retrieval. It hashes the query with the
# SAME ``hash_query`` the drain wrote with (M3-I2-01) so the digest matches,
# and NEVER returns or logs the raw query text (the PII-safe dedup guarantee).
# Registered in ``_DIRECT_TOOLS`` below so it is audit-wrapped + paginated like
# every other direct tool.


@tool("telemetry:query_history", args_schema=_TelemetryHistoryArgs)
async def telemetry_query_history(query: str) -> dict[str, Any]:
    """Check whether this query has been seen before, and which tier answered.

    Params: query (the natural-language question; hashed before lookup, never
    stored or returned raw).
    Returns: a PII-safe dedup summary — ``query_hash`` (64-char digest),
    ``seen_count`` (how many prior telemetry rows carried this hash),
    ``tiers`` (``{tier_hit: count}`` — which tier(s) answered before),
    ``last_seen`` (ISO timestamp of the most recent occurrence, or null), and
    ``status`` ("ok" / "not_seen" / "unavailable"). ``seen_count`` is 0 for a
    query never seen before; the tool degrades cleanly (never errors) if the
    telemetry index is absent or OpenSearch is unavailable.
    """

    return await query_telemetry_history(query)


# --- factory + name set ----------------------------------------------------


_DIRECT_TOOLS: tuple[BaseTool, ...] = (
    opensearch_search,
    opensearch_aggregate,
    opensearch_list_fields,
    opensearch_list_anomaly_detectors,
    opensearch_get_anomaly_results,
    arkime_list_sessions,
    arkime_build_query,
    arkime_get_session_detail,
    arkime_export_pcap,
    arkime_hunt_create,
    arkime_hunt_status,
    malcolm_api_list_fields,
    malcolm_api_aggregate,
    netbox_lookup_device,
    netbox_list_prefixes,
    netbox_get_interfaces,
    grounding_search_dashboards,
    grounding_get_dashboard_detail,
    telemetry_query_history,
)

#: Canonical set of the 19 direct tool names (16 direct-HTTP + 2 grounding + 1
#: telemetry introspection). M2-I1-06's tests assert
#: ``set(t.name for t in build_direct_tools()) == _DIRECT_TOOL_NAMES`` and
#: ``len(_DIRECT_TOOL_NAMES) == 19``.
_DIRECT_TOOL_NAMES: frozenset[str] = frozenset(t.name for t in _DIRECT_TOOLS)


def build_direct_tools() -> list[BaseTool]:
    """Return the 19 direct tools as a list of ``BaseTool`` instances.

    16 direct-HTTP tools + the 2 grounding retrieval tools (M1-I2-05) + the 1
    telemetry-introspection retrieval tool (M3-I2-04).

    The instances are LangChain ``StructuredTool`` objects (the concrete type
    produced by ``@tool``) and can be:

      * Invoked directly via ``tool.ainvoke({"arg": ...})`` (async) or
        ``tool.invoke({"arg": ...})`` (sync — will block on the underlying
        coroutine when running outside an event loop).
      * Wrapped by ``AuditedTool`` (M2-I1-05) without re-implementation.
      * Bound to an LLM via ``llm.bind_tools(build_direct_tools())``.

    Returning a fresh list (not the tuple itself) so callers can append MCP
    tools without aliasing this module's state.
    """

    return list(_DIRECT_TOOLS)
