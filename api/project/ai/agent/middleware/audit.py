"""Audit middleware for the LangGraph agent (prop-langgraph-0513 P3.5).

This module exposes :func:`audit_wrap` — a factory that takes any
``BaseTool`` and returns a ``StructuredTool`` whose every invocation
appends one :class:`project.ai.agent.state.AuditEntry` to
``state.audit_trail`` via the M1-I1-06 ``_audit_reducer``. The wrapper is
transparent to the LLM: ``name``, ``description``, and ``args_schema``
of the inner tool are preserved unchanged.

Composition order
-----------------

The canonical assembly is ``audit_wrap(paginate(tool))`` — audit is
OUTSIDE pagination so the audit entry records what the LLM actually
saw (post-pagination payload, including any ``next_page_cursor``).
``tools_registry.build_all_tools()`` enforces this order.

Sentinel attribute + idempotence
--------------------------------

Every wrapped tool has ``_audit_wrapped = True`` set on the returned
``StructuredTool``. ``StructuredTool`` is a Pydantic ``BaseModel`` with
``model_config = ConfigDict(arbitrary_types_allowed=True, ...)``; it is
not frozen, but Pydantic guards extra attributes — we set the sentinel
via :func:`object.__setattr__` to bypass field validation while still
making the attribute readable via ``getattr``. M2-I1-06's group-(f)
structural-enforcement test asserts that every tool bound to the
compiled graph has ``_audit_wrapped is True``.

The factory is idempotent: ``audit_wrap(audit_wrap(t))`` returns the
already-wrapped instance untouched. Callers that compose multiple
middleware layers therefore cannot double-audit a tool by mistake.

Redaction-by-composition (note about audit.py)
----------------------------------------------

The spec calls for "redaction reused by composition from audit.py
(``audit.py:L30-L56``), not duplicated". A grep of the current
``api/project/ai/audit.py`` (and the wider ``api/`` tree) shows no
existing redaction helper — ``log_tool_call`` at L75 forwards
``params`` verbatim to OpenSearch via :meth:`AuditLogger.log` (lines
29-56 are the OpenSearch-write body, not a redaction surface).
M2-I1-05 is scoped not-to-modify ``audit.py``, so this module ships
with a small inline redactor (:func:`_redact_params`) operating on a
conservative key-substring blocklist (``api_key``, ``token``,
``password``, ``secret``, ``credential``, ``authorization``). The
helper is module-private; when the canonical redactor lands in
``audit.py`` (post-M2-I1), swap the import here in one line — no
caller-facing change needed. The behaviour is otherwise equivalent
to "redact then audit, never log raw secrets".

log_tool_call inclusion
-----------------------

``audit.py``'s ``log_tool_call`` is async (writes to OpenSearch via
``httpx.AsyncClient``); the LangGraph tool-call surface is sync
(``StructuredTool.func`` is sync — ``langgraph.prebuilt.ToolNode``
calls ``.invoke()`` on each tool). Bridging sync→async via
``asyncio.run`` from inside an event loop fails (``ToolNode`` runs
inside the LangGraph event loop), and ``asyncio.create_task`` would
need a running loop reference we don't have at sync-call time. The
wrapper therefore DEFERS the OpenSearch write: the AuditEntry
appended to ``state.audit_trail`` is the in-memory audit primitive
(authoritative for the in-process M3-P7.1 14-query gate); a future
issue can either (a) make this wrapper async via
``StructuredTool(coroutine=_awrapped)`` or (b) hook a graph-end
callback that drains ``state.audit_trail`` into ``audit.log_tool_call``
in a single batched async pass. Both options are non-breaking.

AuditEntry shape (vs spec field list)
-------------------------------------

The state-side ``AuditEntry`` schema is locked at M1-I1-05 with the
following frozen fields:

* ``tool_name: str``
* ``params: dict[str, Any]``
* ``result_summary: str``
* ``timestamp: datetime``  (default: utcnow)
* ``thread_id: str``
* ``user_decision_for_destructive_tools: Literal["approved","denied","n/a"] | None``

The spec for M2-I1-05 lists additional fields (``outcome``, ``error``,
``node_name``) — since the schema cannot be modified in this issue,
these fields are folded into ``result_summary`` as a compact JSON
blob with keys ``summary``, ``outcome``, ``node_name``, and (on
error) ``error``. The JSON is bounded to ~500 bytes; consumers
parsing audit rows can JSON-decode ``result_summary`` to recover the
structured form.

State-write semantics
---------------------

The wrapper returns a ``langgraph.types.Command(update={"audit_trail":
[entry], "messages": [ToolMessage(...)]})`` so the audit append flows
through ``_audit_reducer`` (M1-I1-06) and the ToolMessage satisfies
``ToolNode._validate_tool_command`` (LangGraph requires a
``ToolMessage`` whose ``tool_call_id`` matches the LLM's tool-call ID
in any ``Command`` returned from a tool node — confirmed in M2-I1-04's
outcome). When the inner tool itself returns a ``Command`` (e.g. the
pagination wrapper does this on row-shaped responses), the wrapper
unpacks it and merges its ``update`` into a new ``Command`` with the
audit entry appended.

Exception propagation
---------------------

Exceptions raised by the inner tool are caught, an ``AuditEntry``
with ``outcome="error"`` is constructed (and surfaced via a logger
call so it isn't silently lost when re-raise discards the
``Command``), and then the exception is re-raised. The wrapper MUST
NOT swallow exceptions — LangGraph's ``ToolNode`` already converts
inner exceptions into ``ToolMessage(content=..., status="error")``
per its own error-handling contract, so the audit logger record +
the re-raise are independent concerns.

Limitation: a tool return value is either a ``Command(update=...)``
or a ``BaseException`` — never both. So when an inner tool raises,
the audit append CANNOT flow through ``_audit_reducer`` (the state
update is lost on the raise path). The error-path AuditEntry is
captured in the module logger (``logger.error(..., extra={"audit":
entry.model_dump()})``) so it remains traceable, and a future
async-wrapper variant could write it to the OpenSearch audit index
directly. Callers that need every error-path AuditEntry in
``state.audit_trail`` should configure their tool nodes to never
raise (i.e. catch + return error-shaped data) — that's a tool-
author contract, not an audit-wrapper contract.

Anchors:
* Proposal P3.5 (``docs/ai-integration/proposals/langgraph-migration-05-13-2026.md``
  L335-L338).
* Audit §2.8 (``docs/ai-integration/onboarding-05-08-2026.md`` L219).
* Pagination middleware: ``project.ai.agent.middleware.pagination``.
"""
from __future__ import annotations

import json
import logging
from typing import Annotated, Any

from langchain_core.messages import ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool, InjectedToolCallId, StructuredTool
from langgraph.prebuilt import InjectedState
from langgraph.types import Command

from project.ai.agent.middleware._schema import compose_injected_schema
from project.ai.agent.state import AgentState, AuditEntry


__all__ = ["audit_wrap"]

logger = logging.getLogger(__name__)


# --- redaction (inline; see module docstring for rationale) ----------------

#: Case-insensitive substrings that mark a param key as sensitive. When a
#: top-level key in the params dict contains any of these substrings, the
#: value is replaced with the literal string ``"<redacted>"`` before the
#: AuditEntry is constructed.
_REDACT_SUBSTRINGS: tuple[str, ...] = (
    "api_key",
    "apikey",
    "token",
    "password",
    "secret",
    "credential",
    "authorization",
)

#: Bound on the JSON-encoded result_summary so a single audit row can't
#: bloat state.audit_trail. The structured summary (see _build_result_summary)
#: keeps to ~50-150 bytes in the common case; this cap is a safety net.
_RESULT_SUMMARY_MAX_LEN: int = 500


def _redact_params(params: dict[str, Any] | None) -> dict[str, Any]:
    """Return a shallow-redacted copy of ``params``.

    Only the top level is scanned (matching the legacy ``log_tool_call``
    surface, which forwards ``params`` opaquely). Keys whose lowercased
    name contains any substring in :data:`_REDACT_SUBSTRINGS` have their
    value replaced with ``"<redacted>"``; other keys pass through
    unchanged. ``None`` becomes ``{}``.
    """
    if not params:
        return {}
    out: dict[str, Any] = {}
    for key, value in params.items():
        key_lower = str(key).lower()
        if any(sub in key_lower for sub in _REDACT_SUBSTRINGS):
            out[key] = "<redacted>"
        else:
            out[key] = value
    return out


# --- structured result_summary --------------------------------------------

#: Candidate dict-keys that a row-shaped response might use. Kept in sync
#: with ``pagination._ROW_KEYS`` so summary detection lines up with the
#: pagination wrapper's detection logic.
_ROW_KEYS: tuple[str, ...] = ("rows", "documents", "sessions")


def _result_size_and_first_keys(
    result: Any,
) -> tuple[int, list[str] | None]:
    """Best-effort ``(size, first_row_keys)`` extraction from a tool result.

    Heuristic (mirroring the spec):

    * If ``result`` is a dict containing one of :data:`_ROW_KEYS`, ``size``
      is ``len(rows)`` and ``first_row_keys`` is the dict-keys of the
      first row (capped at 10 entries to avoid bloat) or ``None`` if the
      list is empty / first row is not dict-shaped.
    * If ``result`` is a list, ``size`` is its length and
      ``first_row_keys`` is the keys of the first element when dict-
      shaped (else ``None``).
    * Otherwise, ``size = 1`` (scalar) and ``first_row_keys = None``.

    Pagination-aware: if the tool's pagination wrapper has already
    truncated the row list to ``_PAGE_SIZE``, this counts the truncated
    length (i.e. what the LLM saw). The ``total`` key from the paginated
    response is not consulted here — audit records what was visible at
    this layer.
    """
    if isinstance(result, dict):
        for key in _ROW_KEYS:
            val = result.get(key)
            if isinstance(val, list):
                size = len(val)
                first_keys = None
                if val and isinstance(val[0], dict):
                    first_keys = list(val[0].keys())[:10]
                return size, first_keys
        # No rows-shaped key; report dict-key count as the "size" proxy.
        return len(result), None
    if isinstance(result, list):
        size = len(result)
        first_keys = None
        if result and isinstance(result[0], dict):
            first_keys = list(result[0].keys())[:10]
        return size, first_keys
    if isinstance(result, str):
        # Try to decode JSON-string results (direct-HTTP tools return
        # JSON strings) so the LLM-visible structure is what gets
        # summarised — falling back to a length proxy on non-JSON.
        try:
            decoded = json.loads(result)
        except (ValueError, TypeError):
            return len(result), None
        return _result_size_and_first_keys(decoded)
    return 1, None


def _build_result_summary(
    result: Any,
    outcome: str,
    node_name: str,
    error: str | None = None,
) -> str:
    """Build the structured ``result_summary`` string.

    Encoded as compact JSON: ``{"outcome": "...", "node_name": "...",
    "size": N, "first_row_keys": [...] | null, "error": "..." | null}``.
    The error key is omitted on success-path entries.

    Bounded at :data:`_RESULT_SUMMARY_MAX_LEN` bytes; the
    ``first_row_keys`` list is dropped first on overflow, then ``error``
    is truncated.
    """
    if outcome == "error":
        # On the error path the result object is meaningless; record the
        # error message instead. Size is a sentinel.
        payload: dict[str, Any] = {
            "outcome": outcome,
            "node_name": node_name,
            "size": 0,
            "first_row_keys": None,
            "error": (error or "")[:200],
        }
    else:
        size, first_keys = _result_size_and_first_keys(result)
        payload = {
            "outcome": outcome,
            "node_name": node_name,
            "size": size,
            "first_row_keys": first_keys,
        }

    encoded = json.dumps(payload, default=str, separators=(",", ":"))
    if len(encoded) <= _RESULT_SUMMARY_MAX_LEN:
        return encoded

    # Overflow: drop first_row_keys first.
    payload["first_row_keys"] = None
    encoded = json.dumps(payload, default=str, separators=(",", ":"))
    if len(encoded) <= _RESULT_SUMMARY_MAX_LEN:
        return encoded

    # Still over budget: truncate the error message (and any free-form
    # outcome string). Keep the structural keys intact.
    if "error" in payload and isinstance(payload["error"], str):
        payload["error"] = payload["error"][:80] + "...<truncated>"
    return json.dumps(payload, default=str, separators=(",", ":"))[
        :_RESULT_SUMMARY_MAX_LEN
    ]


# --- runtime metadata extraction -------------------------------------------


def _thread_id_from_config(config: RunnableConfig | None) -> str:
    """Extract ``thread_id`` from the LangGraph ``RunnableConfig``.

    Path: ``config['configurable']['thread_id']``. LangGraph injects this
    when ``graph.invoke(state, config={"configurable": {"thread_id":
    ...}})`` is called (the standard checkpoint-keyed invocation
    pattern). Falls back to the empty string when absent so the
    AuditEntry's ``thread_id: str`` field is always populated.
    """
    if not config:
        return ""
    configurable = config.get("configurable") or {}
    return str(configurable.get("thread_id", "") or "")


def _node_name_from_config(config: RunnableConfig | None) -> str:
    """Extract the current node name from the ``RunnableConfig`` metadata.

    Path: ``config['metadata']['langgraph_node']``. LangGraph sets this
    on the config it passes into each node (and therefore each tool
    invoked from that node). Falls back to ``"unknown"`` when absent.
    Mirrors the lookup pattern used by
    :class:`project.ai.agent.tracing.LangGraphSpanCallbackHandler`.
    """
    if not config:
        return "unknown"
    metadata = config.get("metadata") or {}
    return str(metadata.get("langgraph_node", "unknown") or "unknown")


# --- the audit_wrap() factory ----------------------------------------------


def audit_wrap(tool: BaseTool) -> StructuredTool:
    """Wrap a tool so every invocation appends an ``AuditEntry`` to state.

    The wrapped tool keeps ``inner.name``, ``inner.description``, and
    ``inner.args_schema`` — audit is transparent to the LLM. The
    wrapper sets ``_audit_wrapped = True`` on the returned instance so
    M2-I1-06's structural-enforcement test can assert single-
    registration. Idempotent: if ``tool`` is already audit-wrapped, it
    is returned unchanged.

    Composition: typically wrapped over a paginated tool —
    ``audit_wrap(paginate(direct_or_mcp_tool))``. Layer order matters:
    audit sits OUTSIDE pagination so the AuditEntry sees the
    post-pagination, LLM-visible payload.
    """
    # Idempotence: detect a pre-existing sentinel and short-circuit.
    if getattr(tool, "_audit_wrapped", False) is True:
        # The sentinel guarantees this branch returns a StructuredTool
        # (audit_wrap only ever produces StructuredTools); the cast
        # below is informational only.
        return tool  # type: ignore[return-value]

    inner_name = tool.name
    inner_description = tool.description or ""

    def _wrapped(
        state: Annotated[AgentState, InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
        config: RunnableConfig,
        **kwargs: Any,
    ) -> Command:
        # Pull runtime metadata from the LangGraph-injected config.
        thread_id = _thread_id_from_config(config)
        node_name = _node_name_from_config(config)
        redacted_params = _redact_params(kwargs)

        # Invoke the inner tool. Exceptions are audited (via the
        # module logger, since a raise discards any Command-shaped
        # state update) then re-raised — never swallowed.
        #
        # When the inner tool is itself an InjectedState / InjectedToolCallId
        # wrapper (e.g., ``paginate(tool)`` in the canonical
        # ``audit_wrap(paginate(tool))`` composition), invoking it via
        # ``.invoke(kwargs, ...)`` strips the injected args and the
        # wrapper raises (LangChain's ``InjectedToolCallId`` enforcement
        # path). For that case we call the inner ``.func`` directly with
        # the injection kwargs supplied — this is the same call shape
        # ToolNode would build when invoking the wrapper at the graph
        # level. We detect the case by inspecting whether the inner
        # tool's args_schema declares the two injected fields.
        try:
            inner_schema = getattr(tool, "args_schema", None)
            inner_fields = (
                set(inner_schema.model_fields.keys())
                if inner_schema is not None
                else set()
            )
            needs_injection = (
                "state" in inner_fields and "tool_call_id" in inner_fields
            )
            if needs_injection and callable(getattr(tool, "func", None)):
                raw = tool.func(  # type: ignore[misc]
                    state=state,
                    tool_call_id=tool_call_id,
                    **kwargs,
                )
            else:
                raw = tool.invoke(kwargs, config=config)
        except Exception as exc:  # noqa: BLE001 — audit everything
            error_entry = AuditEntry(
                tool_name=inner_name,
                params=redacted_params,
                result_summary=_build_result_summary(
                    result=None,
                    outcome="error",
                    node_name=node_name,
                    error=f"{type(exc).__name__}: {exc}",
                ),
                thread_id=thread_id,
                user_decision_for_destructive_tools=None,
            )
            # Best-effort error-path audit: log so the record is
            # recoverable even though the raise discards the Command-
            # shaped state update. Downstream consumers can pick up
            # the JSON-serialised entry from the log line.
            logger.error(
                "audit_wrap error-path entry tool=%s thread=%s node=%s err=%s",
                inner_name,
                thread_id,
                node_name,
                f"{type(exc).__name__}: {exc}",
                extra={"audit_entry": error_entry.model_dump(mode="json")},
            )
            raise

        # Success path — capture the raw result for the summary, then
        # construct the AuditEntry + ToolMessage.
        entry = AuditEntry(
            tool_name=inner_name,
            params=redacted_params,
            result_summary=_build_result_summary(
                result=raw,
                outcome="success",
                node_name=node_name,
            ),
            thread_id=thread_id,
            user_decision_for_destructive_tools=None,
        )

        # If the inner tool returned a Command (e.g. the pagination
        # wrapper does this on row-shaped responses), merge its update
        # into our outgoing Command — preserving paged_handle writes,
        # appending the audit entry to audit_trail, and forwarding the
        # inner ToolMessage(s) unchanged so the LLM sees the paginated
        # payload, not a re-serialised summary.
        if isinstance(raw, Command):
            inner_update = dict(raw.update or {})
            merged: dict[str, Any] = {**inner_update}
            # audit_trail: append; the _audit_reducer handles list-concat.
            existing_audit = merged.get("audit_trail", []) or []
            merged["audit_trail"] = list(existing_audit) + [entry]
            # messages: if the inner Command already provides ToolMessages,
            # use those (they carry the inner tool's authoritative reply).
            # Only emit a fresh ToolMessage when the inner Command didn't.
            if "messages" not in merged or not merged["messages"]:
                merged["messages"] = [
                    ToolMessage(
                        content=json.dumps(
                            {"ok": True, "tool": inner_name}, default=str
                        ),
                        tool_call_id=tool_call_id,
                        name=inner_name,
                    )
                ]
            return Command(update=merged)  # type: ignore[arg-type]

        # Non-Command return: serialise the result onto a ToolMessage.
        if isinstance(raw, str):
            content = raw
        else:
            try:
                content = json.dumps(raw, default=str)
            except (TypeError, ValueError):
                content = str(raw)

        return Command(  # type: ignore[arg-type]
            update={
                "audit_trail": [entry],
                "messages": [
                    ToolMessage(
                        content=content,
                        tool_call_id=tool_call_id,
                        name=inner_name,
                    )
                ],
            }
        )

    # Compose a new args_schema that carries the InjectedState /
    # InjectedToolCallId markers alongside the inner tool's fields. Passing
    # ``args_schema=tool.args_schema`` verbatim drops those markers from
    # the schema, which in turn breaks ToolNode-driven invocation (see
    # ``middleware/_schema.py`` for the full rationale).
    composed_schema = compose_injected_schema(tool.args_schema)

    wrapped = StructuredTool.from_function(
        func=_wrapped,
        name=inner_name,
        description=inner_description,
        args_schema=composed_schema,
        return_direct=False,
    )

    # Set the sentinel. ``StructuredTool`` is a Pydantic v2 BaseModel
    # that disallows arbitrary attribute writes by default
    # (``model_config`` does NOT include ``extra="allow"``); use
    # ``object.__setattr__`` to bypass Pydantic's __setattr__ guard.
    # The attribute is then readable via ``getattr`` from any caller.
    object.__setattr__(wrapped, "_audit_wrapped", True)

    return wrapped
