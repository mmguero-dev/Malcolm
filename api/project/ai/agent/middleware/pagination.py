"""Pagination middleware for the LangGraph agent (prop-langgraph-0513 P3.4).

Per R2 prior-art synthesis (research-notes/02-synthesis-and-boundary.md §5
gotcha 3), neither LangGraph nor ``langchain-mcp-adapters`` provides
auto-pagination. The legacy hand-rolled loop (``agent/loop.py`` _PAGE_SIZE=50
+ ``_paginate_result`` / ``_get_next_page``) preserves the 14-query
performance gate by truncating large result sets at the tool boundary; this
module reproduces that contract in LangGraph-native form so the M3-P7.1
benchmark gate still holds.

Design
------

:func:`paginate` takes a ``BaseTool`` (typically a direct-HTTP ``@tool`` from
``agent/tools.py`` or an MCP-sourced tool from ``langchain_mcp_adapters``) and
returns a ``StructuredTool`` with the *same* name, description, and
``args_schema`` -- pagination is transparent at the LLM-facing surface. The
wrapper intercepts the result and:

1. Detects "paginate me" responses: a dict with a ``rows`` (or ``documents`` /
   ``sessions``) key whose value is a list of length > :data:`_PAGE_SIZE`, OR
   a top-level list of length > :data:`_PAGE_SIZE`. Other shapes pass through
   unchanged (scalar counts, single-record gets, small lists -- no false
   positives).
2. On paginate: stores the full row list on ``state.paged_handle`` keyed by a
   stable :func:`_make_cursor` cursor (``{tool_slug}_{thread_prefix}_{uuid}``)
   so operators can trace cursors back to their originating tool + run.
3. Returns the first ``_PAGE_SIZE`` rows plus a ``next_page_cursor`` field so
   the LLM can request the next page via the :data:`next_page_tool`
   (``core:next_page``) without the tool-author having to know about
   pagination at all.

The wrapper mutates state via a ``langgraph.types.Command(update=...)``
returned from the tool function. LangGraph 0.3 tool functions can return
``Command`` to update state alongside the tool message; see
https://langchain-ai.github.io/langgraph/concepts/low_level/#command (retrieved
2026-05-21). The wrapper also takes the running state via
``Annotated[AgentState, InjectedState]`` so it can read the current
``thread_id`` (via routing_attempts) for cursor traceability, and the
``tool_call_id`` via ``Annotated[str, InjectedToolCallId]`` so the emitted
``ToolMessage`` matches the LLM's tool-call (``ToolNode`` validates this --
see ``langgraph/prebuilt/tool_node.py:_validate_tool_command``).

State-write semantics
---------------------

* ``AgentState.paged_handle`` is a single ``dict[str, Any] | None`` (see
  ``state.py``) -- only one paged result is "active" at a time. The wrapper
  REPLACES any existing handle when a new paginated tool runs; the legacy
  loop has the same behaviour (``state._last_paged_result`` is overwritten).
* :data:`next_page_tool` advances the handle's ``page`` counter in place and
  returns the next ``_PAGE_SIZE`` rows. When the handle is exhausted (no more
  rows), it returns ``{"rows": [], "exhausted": true}`` and clears the
  handle (``paged_handle = None``).

Handle shape
------------

The handle is a plain dict so we don't have to amend the locked
``AgentState.paged_handle: dict[str, Any] | None`` typing. Keys:

* ``cursor``        -- the cursor string (round-trips back from the LLM).
* ``tool_name``     -- originating tool, for traceability + audit join.
* ``rows_key``      -- the dict-key the rows lived under (``rows`` /
                       ``documents`` / ``sessions``), or ``None`` if the
                       original tool returned a bare list.
* ``rows``          -- the full row list (all pages).
* ``page``          -- 0-indexed; ``page=0`` means "first page already
                       served".
* ``page_size``     -- :data:`_PAGE_SIZE`.
* ``total``         -- ``len(rows)``.
* ``original_meta`` -- non-row keys from the dict response, so
                       :data:`next_page_tool` can return the surrounding
                       metadata unchanged.

Scope (what this module deliberately does NOT do)
-------------------------------------------------

* Audit wrapping (M2-I1-05) -- ``audit_wrap`` will be composed on the
  outside: ``audit_wrap(paginate(tool))``.
* Tools-registry assembly (M2-I1-05).
* Tests (M2-I1-06) -- this module is exercised end-to-end by the M2-I1-06
  integration suite.

Anchors:
* Proposal P3.4 (``docs/ai-integration/proposals/langgraph-migration-05-13-2026.md``
  L326-L334).
* Legacy reference: ``agent/loop.py:_PAGE_SIZE`` / ``_paginate_result`` /
  ``_get_next_page`` (L359-L419).
"""
from __future__ import annotations

import json
import uuid
from typing import Annotated, Any, Final

from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool, InjectedToolCallId, StructuredTool, tool
from langgraph.prebuilt import InjectedState
from langgraph.types import Command

from project.ai.agent.middleware._schema import compose_injected_schema
from project.ai.agent.state import AgentState


# --- module constants ------------------------------------------------------

#: Page size used by the pagination middleware. Matches the legacy
#: ``agent/loop.py:_PAGE_SIZE`` constant so the M3-P7.1 14-query benchmark
#: gate still holds.
_PAGE_SIZE: Final[int] = 50

#: Candidate dict-keys that a row-shaped response might use. Order matters --
#: ``rows`` is preferred when present (the generic naming the LangGraph
#: middleware adopts); ``documents`` / ``sessions`` are recognised for
#: compatibility with the existing OpenSearch / Arkime tool returns.
_ROW_KEYS: Final[tuple[str, ...]] = ("rows", "documents", "sessions")


# --- helpers ---------------------------------------------------------------

def _thread_id_from_state(state: AgentState | None) -> str:
    """Best-effort thread-id extraction for cursor traceability.

    Mirrors ``graph._thread_id_from_state``. The real graph reads
    ``thread_id`` from the LangGraph runtime config (``RunnableConfig``);
    when the wrapper is invoked without a usable state, we fall back to a
    sentinel so cursor generation never raises.
    """
    if state is None:
        return "no-thread"
    if getattr(state, "routing_attempts", None):
        return state.routing_attempts[-1].model_id
    return "no-thread"


def _make_cursor(tool_name: str, thread_id: str) -> str:
    """Generate a deterministic-prefix cursor for a paged result.

    Format: ``{tool_slug}_{thread_prefix}_{uuid4_hex_first16}`` where the
    slug replaces ``:`` (used in direct-tool names like ``opensearch:search``)
    with ``_`` so the cursor is safe to serialize anywhere. The thread prefix
    is the first 8 chars of the thread_id (stripped of non-word chars),
    giving operators a fast visual link between a cursor in an audit row and
    the run it came from.
    """
    slug = tool_name.replace(":", "_").replace("/", "_")
    thread_prefix = "".join(ch for ch in thread_id if ch.isalnum())[:8] or "nothread"
    return f"{slug}_{thread_prefix}_{uuid.uuid4().hex[:16]}"


def _decode_result(result: Any) -> Any:
    """Decode a JSON-string tool result into its structured form.

    Direct-HTTP tools currently return JSON strings (legacy
    ``agent/tools.py`` convention) while MCP tools return Python objects via
    ``langchain_mcp_adapters``. This helper normalises both so
    :func:`_should_paginate` can inspect the shape uniformly. Non-JSON
    strings (e.g. error messages) are returned unchanged so the caller can
    pass them through.
    """
    if isinstance(result, (dict, list)):
        return result
    if isinstance(result, str):
        try:
            return json.loads(result)
        except (ValueError, TypeError):
            return result
    return result


def _should_paginate(decoded: Any) -> tuple[bool, str | None, list[Any]]:
    """Determine whether ``decoded`` is a paginate-able row set.

    Returns ``(yes, rows_key, rows)`` where ``rows_key`` is the dict-key the
    rows live under (one of :data:`_ROW_KEYS`), or ``None`` when ``decoded``
    is itself a bare list. ``rows`` is the row list; when the answer is
    "no", returns ``(False, None, [])``.
    """
    if isinstance(decoded, list):
        if len(decoded) > _PAGE_SIZE:
            return True, None, decoded
        return False, None, []
    if isinstance(decoded, dict):
        for key in _ROW_KEYS:
            val = decoded.get(key)
            if isinstance(val, list) and len(val) > _PAGE_SIZE:
                return True, key, val
    return False, None, []


def _build_first_page(
    decoded: Any,
    rows_key: str | None,
    rows: list[Any],
    cursor: str,
) -> dict[str, Any]:
    """Build the JSON-serialisable first-page response the LLM sees."""
    page_rows = rows[:_PAGE_SIZE]
    if rows_key is None:
        # Bare list -> still hand back a dict so the cursor + total can ride
        # alongside; the LLM is told to use ``rows``.
        return {
            "rows": page_rows,
            "total": len(rows),
            "page": 0,
            "page_size": _PAGE_SIZE,
            "next_page_cursor": cursor,
        }
    # Original dict with row-key: preserve all other keys, replace just the
    # row-list with the first page, add the pagination metadata.
    out: dict[str, Any] = {k: v for k, v in decoded.items() if k != rows_key}
    out[rows_key] = page_rows
    out["total"] = len(rows)
    out["page"] = 0
    out["page_size"] = _PAGE_SIZE
    out["next_page_cursor"] = cursor
    return out


def _build_handle(
    cursor: str,
    tool_name: str,
    rows_key: str | None,
    rows: list[Any],
    decoded: Any,
) -> dict[str, Any]:
    """Build the dict that lands on ``state.paged_handle``."""
    if rows_key is None:
        original_meta: dict[str, Any] = {}
    else:
        original_meta = {k: v for k, v in decoded.items() if k != rows_key}
    return {
        "cursor": cursor,
        "tool_name": tool_name,
        "rows_key": rows_key,
        "rows": rows,
        "page": 0,
        "page_size": _PAGE_SIZE,
        "total": len(rows),
        "original_meta": original_meta,
    }


# --- the paginate() factory ------------------------------------------------

def paginate(inner: BaseTool) -> StructuredTool:
    """Wrap a tool so large row-shaped results paginate transparently.

    The wrapped tool keeps ``inner.name``, ``inner.description``, and
    ``inner.args_schema`` -- pagination is invisible at the LLM-facing
    surface. The wrapper adds an injected ``state`` arg (filtered out of the
    args schema by ``InjectedState``) so it can read ``thread_id`` for the
    cursor + write back the handle via a ``Command(update=...)``.

    See module docstring for the full design rationale.
    """

    inner_name = inner.name
    inner_description = inner.description or ""

    def _post(
        raw: Any,
        state: AgentState,
        tool_call_id: str,
    ) -> Any:
        """Paginate ``raw`` if it is row-shaped. Shared by both twins.

        M4-I1-01: the sync and async wrappers below differ ONLY in how
        they reach the inner tool. Every decision about *whether* and
        *how* to paginate lives here so the two paths cannot drift —
        a divergence would be invisible until a live run, which is the
        exact failure mode M4 exists to fix.
        """
        decoded = _decode_result(raw)
        paginate_it, rows_key, rows = _should_paginate(decoded)
        if not paginate_it:
            return raw

        thread_id = _thread_id_from_state(state)
        cursor = _make_cursor(inner_name, thread_id)
        first_page = _build_first_page(decoded, rows_key, rows, cursor)
        handle = _build_handle(cursor, inner_name, rows_key, rows, decoded)
        return Command(  # type: ignore[arg-type]
            update={
                "paged_handle": handle,
                "messages": [
                    ToolMessage(
                        content=json.dumps(first_page, default=str),
                        tool_call_id=tool_call_id,
                        name=inner_name,
                    )
                ],
            }
        )

    def _wrapped(
        state: Annotated[AgentState, InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
        **kwargs: Any,
    ) -> Any:
        # Invoke the wrapped tool with the LLM-supplied kwargs only. The
        # injected state + tool_call_id are stripped by LangGraph before
        # forwarding; we accept them on the signature so InjectedState /
        # InjectedToolCallId can populate them at call time.
        raw = inner.invoke(kwargs)
        return _post(raw, state, tool_call_id)

    async def _apaginated(
        state: Annotated[AgentState, InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
        **kwargs: Any,
    ) -> Any:
        """Async twin of :func:`_wrapped` (M4-I1-01).

        Every ``@tool`` in ``agent/tools.py`` is ``async def``, so its
        ``.func`` is ``None`` and ``.invoke()`` raises
        ``NotImplementedError``. This path awaits ``inner.ainvoke``
        instead; ``_post`` then applies identical pagination semantics.
        """
        raw = await inner.ainvoke(kwargs)
        return _post(raw, state, tool_call_id)

    # We deliberately copy across the inner tool's args_schema and
    # description so the LLM-facing surface is identical. ``InjectedState``
    # is filtered out of the prompt schema by LangGraph at bind time.
    # The schema is *composed* (see ``middleware/_schema.py``) so the two
    # ``Annotated[..., Injected*]`` markers on ``_wrapped``'s signature
    # round-trip into ``args_schema`` — without this, ``ToolNode``-driven
    # ``.invoke(...)`` fails because the injection walker only inspects
    # ``args_schema`` fields, not the raw function signature.
    composed_schema = compose_injected_schema(inner.args_schema)

    # Both paths are registered: ``func`` stays correct for sync inner
    # tools and for the existing sync tests; ``coroutine`` is what the
    # async-only ``@tool``s in ``agent/tools.py`` actually need (M4-I1-01).
    return StructuredTool.from_function(
        func=_wrapped,
        coroutine=_apaginated,
        name=inner_name,
        description=inner_description,
        args_schema=composed_schema,
        return_direct=False,
    )


# --- core:next_page tool ---------------------------------------------------

@tool("core:next_page")
def next_page_tool(
    cursor: str,
    state: Annotated[AgentState, InjectedState],
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> Any:
    """Advance through a paginated result previously returned by another tool.

    Takes the ``next_page_cursor`` value the LLM saw on the prior call and
    returns the next ``_PAGE_SIZE`` rows from ``state.paged_handle``. When
    the handle is exhausted, returns ``{"rows": [], "exhausted": true}`` and
    clears ``state.paged_handle`` so a subsequent paged tool call starts
    cleanly.

    Errors (returned to the LLM as JSON in the ToolMessage):

    * No active handle (``state.paged_handle`` is ``None``) ->
      ``{"error": "no active paginated result"}``.
    * Cursor mismatch (the LLM passed a stale cursor) ->
      ``{"error": "cursor mismatch", "expected": <active>, "got": <cursor>}``.
    """
    handle: dict[str, Any] | None = getattr(state, "paged_handle", None)
    if handle is None:
        return _emit_next_page(
            tool_call_id,
            {"error": "no active paginated result"},
            handle_update=None,
            clear_handle=False,
        )
    active_cursor = handle.get("cursor")
    if cursor != active_cursor:
        return _emit_next_page(
            tool_call_id,
            {
                "error": "cursor mismatch",
                "expected": active_cursor,
                "got": cursor,
            },
            handle_update=None,
            clear_handle=False,
        )

    rows: list[Any] = handle.get("rows") or []
    page: int = int(handle.get("page", 0)) + 1
    start = page * _PAGE_SIZE
    end = start + _PAGE_SIZE
    next_rows = rows[start:end]

    if not next_rows:
        # Exhausted: clear the handle so the next paged tool starts fresh.
        return _emit_next_page(
            tool_call_id,
            {"rows": [], "exhausted": True},
            handle_update=None,
            clear_handle=True,
        )

    rows_key = handle.get("rows_key") or "rows"
    original_meta: dict[str, Any] = dict(handle.get("original_meta") or {})
    has_more = end < len(rows)
    response: dict[str, Any] = dict(original_meta)
    response[rows_key] = next_rows
    response["total"] = handle.get("total", len(rows))
    response["page"] = page
    response["page_size"] = _PAGE_SIZE
    if has_more:
        response["next_page_cursor"] = active_cursor

    new_handle = dict(handle)
    new_handle["page"] = page
    return _emit_next_page(
        tool_call_id,
        response,
        handle_update=new_handle if has_more else None,
        clear_handle=not has_more,
    )


def _emit_next_page(
    tool_call_id: str,
    payload: dict[str, Any],
    handle_update: dict[str, Any] | None,
    clear_handle: bool,
) -> Command:
    """Build the ``Command`` that ``next_page_tool`` returns.

    Centralises the ``ToolMessage`` construction + the handle-update
    semantics so the branches above stay tidy. ``handle_update=None`` +
    ``clear_handle=True`` means "set state.paged_handle to None";
    ``handle_update=None`` + ``clear_handle=False`` means "leave the handle
    alone" (error paths).
    """
    update: dict[str, Any] = {
        "messages": [
            ToolMessage(
                content=json.dumps(payload, default=str),
                tool_call_id=tool_call_id,
                name="core:next_page",
            )
        ],
    }
    if clear_handle:
        update["paged_handle"] = None
    elif handle_update is not None:
        update["paged_handle"] = handle_update
    return Command(update=update)  # type: ignore[arg-type]


# Re-export so callers can ``from project.ai.agent.middleware.pagination
# import paginate, next_page_tool, _PAGE_SIZE``.
__all__ = ["paginate", "next_page_tool", "_PAGE_SIZE"]
