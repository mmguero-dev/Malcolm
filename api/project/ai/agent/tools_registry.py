"""Single tool-registration path for the LangGraph agent (prop-langgraph-0513 P3.5).

This module exposes :func:`build_all_tools` (sync) and
:func:`abuild_all_tools` (async) — the SINGLE public entry point for
assembling the full tool list the compiled graph (M1-I2-04) binds to
its LLM. The graph MUST NOT call :func:`build_direct_tools` or
:func:`build_mcp_tools` directly; doing so would bypass the
audit-wrapping layer and break audit §2.8 ("audit every MCP tool
call"). The structural-enforcement test in M2-I1-06's group (f)
verifies this by importing the compiled graph and asserting every
node-bound tool has ``_audit_wrapped is True``.

Pipeline
--------

For every direct-HTTP tool (from :func:`build_direct_tools`, 16
tools) and every MCP tool (from :func:`build_mcp_tools` /
:func:`aget_mcp_tools`, prefixed ``malcolm_*`` / ``malcolm_api_*``)::

    audit_wrap(paginate(tool))

Pagination is on the inside so audit records what the LLM actually
saw (post-pagination payload, including any ``next_page_cursor``).
The ``core:next_page`` advance tool is also audit-wrapped (without
re-pagination — it has no row-shaped payload to paginate).

Final list order (deterministic):

1. ``audit_wrap(paginate(direct_tool))`` × 16 — same order as
   :data:`project.ai.agent.tools._DIRECT_TOOLS`.
2. ``audit_wrap(next_page_tool)`` — the ``core:next_page`` advance
   tool, audited so its invocations also appear in
   ``state.audit_trail``.
3. ``audit_wrap(paginate(mcp_tool))`` × N — same order as the MCP
   adapter returns them.

Graceful degradation
--------------------

When the MCP servers are unreachable at compile time (e.g. during
local dev with the malcolm-stack docker compose not running), the
helper :func:`_safe_build_mcp_tools` catches the exception and
returns ``[]`` after logging a warning. The graph still compiles
with the 16 direct tools + ``core:next_page``; MCP tools simply
aren't available until the servers come back up. The async variant
:func:`_async_safe_build_mcp_tools` mirrors this contract.

``state`` parameter
-------------------

The ``state`` argument on :func:`build_all_tools` /
:func:`abuild_all_tools` is reserved for future state-aware
filtering (e.g. selective tool exposure based on
``state.safety_mode``); the current implementation ignores it. The
parameter is kept on the signature so call-sites added in M2-I2-XX
can pass state through without a signature change.

Anchors:
* Proposal P3.5 (``docs/ai-integration/proposals/langgraph-migration-05-13-2026.md``
  L335-L338).
* Audit §2.8 (``docs/ai-integration/onboarding-05-08-2026.md`` L219).
* Direct tools: :mod:`project.ai.agent.tools`.
* MCP tools:    :mod:`project.ai.agent.mcp_client`.
* Middleware:   :mod:`project.ai.agent.middleware`.
"""
from __future__ import annotations

import logging
from typing import Any

from langchain_core.tools import BaseTool

from project.ai.agent.mcp_client import aget_mcp_tools, build_mcp_tools
from project.ai.agent.middleware import audit_wrap, next_page_tool, paginate
from project.ai.agent.tools import build_direct_tools


__all__ = ["build_all_tools", "abuild_all_tools"]

logger = logging.getLogger(__name__)


# --- internal helpers ------------------------------------------------------


def _safe_build_mcp_tools() -> list[BaseTool]:
    """Sync wrapper around :func:`build_mcp_tools` with graceful degradation.

    Catches any exception from the MCP client (connection refused,
    transport timeout, malformed adapter response, etc.) and returns
    ``[]`` after logging a warning. The graph remains compilable so
    long as the direct-HTTP tools and ``core:next_page`` can be
    constructed — MCP-tool absence is a soft failure.
    """
    try:
        return build_mcp_tools()
    except Exception as exc:  # noqa: BLE001 — degrade gracefully
        logger.warning(
            "MCP tools unavailable (graph degrades to direct + next_page): %s",
            exc,
        )
        return []


async def _async_safe_build_mcp_tools() -> list[BaseTool]:
    """Async variant of :func:`_safe_build_mcp_tools`.

    Drives :func:`aget_mcp_tools` directly so it works inside an
    already-running event loop (the sync helper raises ``RuntimeError``
    in that case — see ``mcp_client.build_mcp_tools``). Otherwise same
    semantics: log + return ``[]`` on any failure.
    """
    try:
        return await aget_mcp_tools()
    except Exception as exc:  # noqa: BLE001 — degrade gracefully
        logger.warning(
            "MCP tools unavailable (graph degrades to direct + next_page): %s",
            exc,
        )
        return []


def _assemble(
    direct: list[BaseTool], mcp: list[BaseTool]
) -> list[BaseTool]:
    """Pipeline both tool lists through ``audit_wrap(paginate(...))``.

    Order: direct (16) → ``core:next_page`` (audited, not paginated) →
    MCP (N). ``audit_wrap`` is idempotent (sentinel check); calling it
    twice on a tool is a no-op.
    """
    result: list[BaseTool] = []
    for tool in direct:
        result.append(audit_wrap(paginate(tool)))
    # core:next_page is a paginated-result advancer; it returns a
    # Command(update=...) directly, has no row-shaped payload, and is
    # therefore NOT itself paginated — it just needs auditing.
    result.append(audit_wrap(next_page_tool))
    for tool in mcp:
        result.append(audit_wrap(paginate(tool)))
    return result


# --- public entrypoints ----------------------------------------------------


def build_all_tools(state: Any = None) -> list[BaseTool]:
    """Return the full tool registry for the LangGraph agent (sync).

    Single public registration path — the compiled graph MUST bind
    tools via this function (or its async sibling). Returns a list
    where every item has ``_audit_wrapped is True``.

    Parameters
    ----------
    state
        Reserved for future state-aware filtering (e.g. exposing a
        narrower tool set based on ``state.safety_mode``). Ignored in
        the current implementation; kept on the signature so
        M2-I2-XX callers can pass state through without a signature
        change.

    Returns
    -------
    list[BaseTool]
        16 direct tools + ``core:next_page`` + N MCP tools, all
        audit-wrapped (and the direct/MCP tools also pagination-
        wrapped). MCP-tool count drops to 0 with a warning when the
        MCP servers are unreachable (graceful degradation).
    """
    _ = state  # explicitly ignored — see docstring
    direct = build_direct_tools()
    mcp = _safe_build_mcp_tools()
    return _assemble(direct, mcp)


async def abuild_all_tools(state: Any = None) -> list[BaseTool]:
    """Return the full tool registry for the LangGraph agent (async).

    Same contract as :func:`build_all_tools` but uses
    :func:`aget_mcp_tools` so it works from inside an already-running
    LangGraph event loop. Prefer this entrypoint from async graph
    setup code; use the sync variant only from synchronous startup
    paths.
    """
    _ = state  # explicitly ignored — see docstring
    direct = build_direct_tools()
    mcp = await _async_safe_build_mcp_tools()
    return _assemble(direct, mcp)
