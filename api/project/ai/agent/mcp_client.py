"""MCP-tool surface for the LangGraph agent (prop-langgraph-0513 P3.3).

This module exposes the MCP-sourced tools (the malcolm and malcolm-api
FastMCP servers shipped in :mod:`project.ai.mcp`) as a flat
``list[BaseTool]`` ready to be merged with the direct-HTTP tool list
returned by :func:`project.ai.agent.tools.build_direct_tools`. M2-I1-05's
audited-tool factory consumes both and applies the ``AuditedTool``
wrapper polymorphically.

Design intent
-------------

**Singleton with lazy init.** ``MultiServerMCPClient`` opens a fresh
session against each MCP server on every ``get_tools()`` call (see
``langchain-mcp-adapters`` client.py — the docstring on
``MultiServerMCPClient.get_tools`` notes "A new session will be created
for each tool call"), so re-instantiating the client per LangGraph
``compile()`` would re-handshake HTTP each time. We hold a module-level
``_MCP_CLIENT`` plus a cached ``_MCP_TOOLS`` list so the second-and-later
``build_mcp_tools()`` calls return in O(1).

**Streamable HTTP, not stdio.** Both the LangGraph process and the MCP
servers live in the same compose stack. HTTP avoids subprocess spawning
per server-per-graph-instance; stdio is reserved for external clients
(Claude Desktop, Cursor) via :mod:`project.ai.mcp.run_servers`.

**Prefix mapping (``tool_name_prefix=True``).** In
``langchain-mcp-adapters`` 0.2.x, ``tool_name_prefix=True`` causes each
tool to be renamed to ``f"{server_name}_{tool.name}"`` where
``server_name`` is the dict key in the ``connections`` argument
(see ``langchain_mcp_adapters/tools.py:423``). The mapping for this
module is therefore:

================  ===================  =================================
connection key    tool-prefix          example resulting names
================  ===================  =================================
``malcolm``       ``malcolm_``         ``malcolm_ask``, ``malcolm_pivot``
``malcolm_api``   ``malcolm_api_``     ``malcolm_api_malcolm_list_fields``
================  ===================  =================================

(The malcolm-api server's own tool function names already start with
``malcolm_``, so the resulting prefix is ``malcolm_api_malcolm_*`` — a
minor cosmetic redundancy that's harmless and gets normalized at LLM-
prompt time.) The prefix scheme prevents collisions with direct-HTTP
tool names like ``opensearch:search``, ``malcolm_api:list_fields``,
which use a different ``:`` separator. Future M3-P6.2 callers that
re-bind Flask routes onto these tools can read the prefix mapping
above without needing to inspect the adapter source.

URL conventions
---------------

Defaults match M2-I1-02's ``run_servers.py`` and the README at
``project/ai/mcp/README.md``:

- ``malcolm``:     ``http://localhost:8085/mcp``
- ``malcolm_api``: ``http://localhost:8088/mcp``

Overridable via env vars (same convention as ``run_servers.py``):

- ``AI_MCP_HTTP_BASE_URL``     base URL incl. scheme (default ``http://localhost``)
- ``AI_MCP_MALCOLM_PORT``      malcolm server port    (default ``8085``)
- ``AI_MCP_MALCOLM_API_PORT``  malcolm-api server port (default ``8088``)

The path suffix ``/mcp`` is fixed (it's where FastMCP mounts the
streamable-HTTP app — see ``run_servers.py``'s log line).

Sync vs async entrypoints
-------------------------

- :func:`aget_mcp_tools` (async, canonical) — preferred from async code
  paths (e.g. M2-I1-05's audited-tool-list builder when used inside
  LangGraph's async runtime).
- :func:`build_mcp_tools` (sync) — wrapper that uses
  :func:`asyncio.run` on cache miss. Raises :class:`RuntimeError` with a
  hint if invoked while an event loop is already running on the calling
  thread; the loop-aware caller must use :func:`aget_mcp_tools` instead.

Cache contract: both entrypoints share the module-level
``_MCP_TOOLS``. The :func:`_reset_mcp_state_for_tests` helper nulls
both ``_MCP_CLIENT`` and ``_MCP_TOOLS`` for tests in M2-I1-06.

R-mcp-structured-content survey
-------------------------------

A grep of ``api/project/ai/mcp/malcolm_server.py`` and
``api/project/ai/mcp/malcolm_api_server.py`` for ``structuredContent``
/ ``structured_content`` returned **zero hits** as of this issue's
implementation date (M2-I1-03, 2026-06-08). The adapter-version pin
window in ``api/requirements.txt`` (``langchain-mcp-adapters >=0.2.0,
<0.2.2``) is therefore sufficient — no current MCP tool depends on the
``structuredContent`` payload that adapter-issue #283 may strip, and
no test-level workaround is required at this layer. If a future MCP
tool starts returning ``structuredContent``, re-run the grep and
revisit either the adapter pin or M2-I1-06's tests.
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any

from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

logger = logging.getLogger(__name__)

__all__ = ["aget_mcp_tools", "build_mcp_tools"]


# --- module-level cache (singleton + memoized tools) -----------------------

_MCP_CLIENT: MultiServerMCPClient | None = None
_MCP_TOOLS: list[BaseTool] | None = None

# Default ports/paths — must match api/project/ai/mcp/run_servers.py
# (see SERVERS dict there and the FastMCP HTTP mount logged as ``/mcp``).
_DEFAULT_BASE_URL = "http://localhost"
_DEFAULT_MALCOLM_PORT = 8085
_DEFAULT_MALCOLM_API_PORT = 8088
_MCP_PATH = "/mcp"


# --- helpers ---------------------------------------------------------------


def _build_connections() -> dict[str, dict[str, Any]]:
    """Build the ``connections`` dict consumed by ``MultiServerMCPClient``.

    Keys are the server names that become tool-name prefixes when
    ``tool_name_prefix=True`` is set on the client (see module docstring's
    prefix-mapping table). Env vars override the defaults from
    ``run_servers.py``; the same vars are honored on both sides so the
    runner and the consumer agree on ports.
    """

    base_url = os.environ.get("AI_MCP_HTTP_BASE_URL", _DEFAULT_BASE_URL).rstrip("/")
    malcolm_port = int(
        os.environ.get("AI_MCP_MALCOLM_PORT", _DEFAULT_MALCOLM_PORT)
    )
    malcolm_api_port = int(
        os.environ.get("AI_MCP_MALCOLM_API_PORT", _DEFAULT_MALCOLM_API_PORT)
    )

    return {
        "malcolm": {
            "transport": "streamable_http",
            "url": f"{base_url}:{malcolm_port}{_MCP_PATH}",
        },
        "malcolm_api": {
            "transport": "streamable_http",
            "url": f"{base_url}:{malcolm_api_port}{_MCP_PATH}",
        },
    }


def _get_or_init_client() -> MultiServerMCPClient:
    """Return the module-level ``MultiServerMCPClient``, instantiating once.

    The constructor itself does not open any network connection
    (sessions are opened lazily by ``get_tools()`` / ``session()``),
    so this is cheap — but holding the same instance still matters
    because future M2/M3 work may attach interceptors or callbacks
    to the client and expect them to apply across all subsequent
    calls.
    """

    global _MCP_CLIENT
    if _MCP_CLIENT is None:
        connections = _build_connections()
        logger.debug(
            "Instantiating MultiServerMCPClient with connections=%s",
            {k: v["url"] for k, v in connections.items()},
        )
        _MCP_CLIENT = MultiServerMCPClient(
            connections=connections,
            tool_name_prefix=True,
        )
    return _MCP_CLIENT


# --- async entrypoint (canonical) ------------------------------------------


async def aget_mcp_tools() -> list[BaseTool]:
    """Return the list of MCP-sourced tools (async, cached).

    On the first call, instantiates :class:`MultiServerMCPClient` (via
    :func:`_get_or_init_client`) and awaits ``client.get_tools()`` to
    pull the tool descriptors from each MCP server over streamable
    HTTP. Subsequent calls return the cached list.

    Returns
    -------
    list[BaseTool]
        Flat list of LangChain tool instances, names already prefixed by
        their originating server (``malcolm_*`` / ``malcolm_api_*``).
        Shaped to match :func:`project.ai.agent.tools.build_direct_tools`
        so the two lists can be concatenated by the M2-I1-05
        audited-tool factory.
    """

    global _MCP_TOOLS
    if _MCP_TOOLS is not None:
        return list(_MCP_TOOLS)

    client = _get_or_init_client()
    tools = await client.get_tools()
    _MCP_TOOLS = list(tools)
    logger.info(
        "Loaded %d MCP tools (prefixes: %s)",
        len(_MCP_TOOLS),
        sorted({t.name.split("_", 1)[0] for t in _MCP_TOOLS}),
    )
    return list(_MCP_TOOLS)


# --- sync entrypoint (convenience wrapper) ---------------------------------


def build_mcp_tools() -> list[BaseTool]:
    """Return the list of MCP-sourced tools (sync wrapper, cached).

    Convenience shim around :func:`aget_mcp_tools` for callers that
    aren't already inside an async context — typically setup code that
    runs once at graph-compile time. On a cache hit, returns
    immediately without touching asyncio. On a cache miss, runs
    :func:`asyncio.run` to drive :func:`aget_mcp_tools` to completion.

    Raises
    ------
    RuntimeError
        If called while an event loop is already running on the current
        thread. The caller is in an async context already and must
        ``await aget_mcp_tools()`` directly. ``asyncio.run`` cannot be
        nested.
    """

    # Cache hit: no asyncio involvement needed at all.
    if _MCP_TOOLS is not None:
        return list(_MCP_TOOLS)

    # Cache miss: detect whether we're inside a running loop. If so, the
    # caller must use the async entrypoint — asyncio.run() refuses to
    # nest, and a half-baked workaround (nest_asyncio etc.) would hide a
    # real call-site bug.
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        # No running loop — safe to drive aget_mcp_tools() ourselves.
        return asyncio.run(aget_mcp_tools())

    raise RuntimeError(
        "build_mcp_tools() was invoked inside a running event loop; "
        "use 'await aget_mcp_tools()' instead from async contexts."
    )


# --- test hook -------------------------------------------------------------


def _reset_mcp_state_for_tests() -> None:
    """Reset the module-level singleton + cached tool list.

    Intended for M2-I1-06's tests. Not part of the public API; callers
    other than tests must not invoke this — a mid-flight reset would
    invalidate any tool references already handed out by
    :func:`aget_mcp_tools` / :func:`build_mcp_tools`.
    """

    global _MCP_CLIENT, _MCP_TOOLS
    _MCP_CLIENT = None
    _MCP_TOOLS = None
