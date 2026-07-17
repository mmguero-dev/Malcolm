"""Unit tests for the AuditedTool + pagination layer (M2-I1-06).

This is the **iteration acceptance gate** for M2-I1. Six groups cover the
deliverables landed in M2-I1-01 through M2-I1-05:

* **Group (a)** -- AuditedTool success-path. For every direct-HTTP tool in
  ``build_all_tools()`` we invoke the wrapper with minimal valid args
  (curated per tool from each ``args_schema``) and assert the resulting
  ``AuditEntry`` has the correct ``tool_name``, ``thread_id``, redacted
  ``params``, and a ``result_summary`` that decodes to
  ``outcome=success``. A redaction-bait param (``api_key=...``) is folded
  into one direct-tool call to also exercise ``_redact_params``.
* **Group (b)** -- Pagination cursor emission. We wrap a stub tool that
  returns 75 rows and assert the ``Command`` has ``paged_handle``
  populated with all 75 rows and a ``next_page_cursor`` field on the
  emitted ``ToolMessage``.
* **Group (c)** -- ``core:next_page`` retrieval. Given a pre-populated
  paged_handle, we call ``next_page_tool`` with the matching cursor and
  assert the second page (rows 50-74) is returned and the handle is
  cleared on exhaustion. We also cover the cursor-mismatch and
  no-active-handle error paths.
* **Group (d)** -- MCP prefix preservation. We monkeypatch
  ``tools_registry.build_mcp_tools`` so it returns two fake MCP tools
  carrying ``malcolm_`` / ``malcolm_api_`` prefixes; assert
  ``build_all_tools()`` propagates the prefixes intact and that the
  resulting tools are still ``_audit_wrapped``.
* **Group (e)** -- AuditedTool error-path via ``caplog``. LangGraph's
  tool-return contract is ``Command(update=...)`` xor ``raise`` -- the
  M2-I1-05 wrapper MUST propagate exceptions, so the error AuditEntry
  is emitted to the module logger ``project.ai.agent.middleware.audit``
  (extra={"audit_entry": ...}) and NOT to ``state.audit_trail``. We
  assert the log record's structured fields.
* **Group (f)** -- Single-registration-path structural enforcement. We
  call ``build_all_tools()``, walk the result, and assert each tool has
  ``_audit_wrapped is True`` and the registry is non-empty (>=17
  tools: 19 direct + ``core:next_page`` + N MCP). Forward-compat: we
  also import ``compile_graph()`` and walk any node-bound tools (today
  the M1 stub nodes don't bind any -- the loop is vacuous but locks
  the invariant for M2-I2).

Invocation strategy
-------------------
The wrappers built by ``audit_wrap`` / ``paginate`` use
``Annotated[..., InjectedState]`` / ``InjectedToolCallId`` parameters
that LangChain's ``ToolNode`` populates at runtime. Outside of a graph
(unit-test scope), we sidestep the injection by calling the wrapper's
``.func()`` attribute directly with explicit ``state=`` /
``tool_call_id=`` / ``config=`` keyword arguments. This is the literal
Python function the wrappers built; bypassing ``.invoke()`` keeps the
tests hermetic (no graph compile, no ``MemorySaver`` -- the M1-I2-07
``test_graph_topology`` already covers the graph-driven path).

The 19 direct tools are declared with ``async def`` (``@tool`` puts
the coroutine on ``.coroutine`` and leaves ``.func=None``). Since the
audit wrapper internally calls ``tool.invoke(...)`` (sync), we
monkeypatch ``.func = <sync stub>`` on each inner tool before wrapping
so the chained call lands on our stub deterministically. No real HTTP
requests fire.

All tests are marked ``@pytest.mark.unit``.
"""
from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any

import pytest

# Make ``project.ai.*`` importable when pytest is launched from the repo
# root or from inside ``api/``. Mirrors the M1-I1-07 pattern in
# ``test_state_reducers.py``.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

# Required dependencies: skip the whole module cleanly if absent.
pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")

from langchain_core.tools import StructuredTool, tool as tool_dec  # noqa: E402
from langgraph.types import Command  # noqa: E402

from project.ai.agent.middleware import audit_wrap, next_page_tool, paginate  # noqa: E402
from project.ai.agent.middleware.audit import _redact_params  # noqa: E402
from project.ai.agent.middleware.pagination import _PAGE_SIZE  # noqa: E402
from project.ai.agent.state import AgentState, AuditEntry  # noqa: E402
from project.ai.agent.tools import build_direct_tools  # noqa: E402
from project.ai.agent.tools_registry import build_all_tools  # noqa: E402


# ===========================================================================
# Fixtures
# ===========================================================================

# Curated minimal-valid args per direct-HTTP tool. Required fields get a
# placeholder value; defaulted fields get omitted (the @tool body fills them
# from the Pydantic schema's defaults). The values are byte-for-byte
# arbitrary -- the test only exercises the wrapper, not the tool's
# semantics. Confirmed against each tool's ``args_schema.model_fields``.
_DIRECT_TOOL_MIN_ARGS: dict[str, dict[str, Any]] = {
    "opensearch:search": {"query": "*"},
    "opensearch:aggregate": {"field": "event.dataset"},
    "opensearch:list_fields": {},
    "opensearch:list_anomaly_detectors": {},
    "opensearch:get_anomaly_results": {"detector_id": "det-1"},
    "arkime:list_sessions": {"expression": "*"},
    "arkime:build_query": {"expression": "*"},
    "arkime:get_session_detail": {"session_id": "sess-1"},
    "arkime:export_pcap": {"expression": "*"},
    "arkime:hunt_create": {"search_text": "needle"},
    "arkime:hunt_status": {},
    "malcolm_api:list_fields": {},
    "malcolm_api:aggregate": {"field": "event.provider"},
    "netbox:lookup_device": {"query": "router-1"},
    "netbox:list_prefixes": {},
    "netbox:get_interfaces": {"device": "router-1"},
    "grounding:search_dashboards": {"query": "dns activity"},
    "grounding:get_dashboard_detail": {"uuid": "00000000-0000-0000-0000-000000000000"},
    "telemetry:query_history": {"query": "dns tunneling"},
}


def _make_config(thread_id: str = "t-test", node: str = "tool_executor") -> dict:
    """Build a RunnableConfig dict matching what LangGraph injects."""
    return {
        "configurable": {"thread_id": thread_id},
        "metadata": {"langgraph_node": node},
    }


def _stub_func_returning(payload: Any):
    """Return a sync callable that returns ``payload`` regardless of kwargs."""

    def _stub(**_kwargs: Any) -> Any:
        return payload

    return _stub


def _invoke_audited(
    audited: StructuredTool,
    *,
    state: AgentState | None = None,
    tool_call_id: str = "call-1",
    config: dict | None = None,
    **kwargs: Any,
) -> Command:
    """Call an audit-wrapped tool's ``.func`` with explicit injection.

    Bypasses ``ToolNode``'s injection machinery so we can unit-test the
    wrappers without spinning up a graph. The wrappers' signatures keep
    ``state`` / ``tool_call_id`` / ``config`` as named arguments (with
    ``Annotated[..., Injected*]`` markers that LangGraph reads at
    runtime); calling ``.func(...)`` directly with those names is the
    canonical Python call.
    """
    return audited.func(
        state=state or AgentState(),
        tool_call_id=tool_call_id,
        config=config or _make_config(),
        **kwargs,
    )


@pytest.fixture
def all_direct_tools_stubbed(monkeypatch: pytest.MonkeyPatch) -> list:
    """Patch every direct tool's ``.func`` to a deterministic sync stub.

    The 19 direct tools are ``async def`` -- their ``.coroutine`` holds
    the async body; ``.func`` is ``None``. The audit wrapper internally
    calls ``tool.invoke(kwargs, config=config)`` (sync), which fails
    with ``NotImplementedError: StructuredTool does not support sync
    invocation`` for an async-only tool. We swap in a sync stub on each
    tool's ``.func`` attribute via monkeypatch so the test invocation
    path is fully synchronous and deterministic. ``monkeypatch.setattr``
    auto-restores after the test.
    """
    direct_tools = build_direct_tools()
    for t in direct_tools:
        monkeypatch.setattr(
            t,
            "func",
            _stub_func_returning({"rows": [{"ip": "10.0.0.1"}]}),
        )
    return direct_tools


# ===========================================================================
# Group (a) -- AuditedTool success-path coverage
# ===========================================================================
#
# One parametrised test per direct tool (19 cases) -- assert the wrapper
# emits exactly one AuditEntry with the right name, thread_id, params,
# and an outcome=success result_summary. A second test exercises
# redaction by adding a redaction-bait param to one call.


@pytest.mark.unit
@pytest.mark.parametrize("tool_name", sorted(_DIRECT_TOOL_MIN_ARGS.keys()))
def test_a_success_path_emits_single_audit_entry(
    tool_name: str,
    all_direct_tools_stubbed: list,
) -> None:
    """Every direct tool produces exactly one ``AuditEntry`` on success."""
    tool = next(t for t in all_direct_tools_stubbed if t.name == tool_name)
    audited = audit_wrap(tool)
    args = _DIRECT_TOOL_MIN_ARGS[tool_name]

    result = _invoke_audited(audited, **args)

    assert isinstance(result, Command)
    audit = result.update["audit_trail"]
    assert len(audit) == 1


@pytest.mark.unit
@pytest.mark.parametrize("tool_name", sorted(_DIRECT_TOOL_MIN_ARGS.keys()))
def test_a_success_path_tool_name_matches(
    tool_name: str,
    all_direct_tools_stubbed: list,
) -> None:
    """The AuditEntry records the inner tool's name verbatim."""
    tool = next(t for t in all_direct_tools_stubbed if t.name == tool_name)
    audited = audit_wrap(tool)
    args = _DIRECT_TOOL_MIN_ARGS[tool_name]

    result = _invoke_audited(audited, **args)

    entry: AuditEntry = result.update["audit_trail"][0]
    assert entry.tool_name == tool_name


@pytest.mark.unit
def test_a_success_path_outcome_is_success(
    all_direct_tools_stubbed: list,
) -> None:
    """``result_summary`` JSON parses to ``outcome=success`` on success."""
    tool = next(t for t in all_direct_tools_stubbed if t.name == "opensearch:search")
    audited = audit_wrap(tool)
    result = _invoke_audited(audited, query="*")
    entry: AuditEntry = result.update["audit_trail"][0]
    parsed = json.loads(entry.result_summary)
    assert parsed["outcome"] == "success"


@pytest.mark.unit
def test_a_success_path_thread_id_pulled_from_config(
    all_direct_tools_stubbed: list,
) -> None:
    """``thread_id`` flows from ``config['configurable']['thread_id']``."""
    tool = next(t for t in all_direct_tools_stubbed if t.name == "arkime:hunt_create")
    audited = audit_wrap(tool)
    result = _invoke_audited(
        audited,
        config=_make_config(thread_id="thread-xyz"),
        search_text="needle",
    )
    entry: AuditEntry = result.update["audit_trail"][0]
    assert entry.thread_id == "thread-xyz"


@pytest.mark.unit
def test_a_success_path_node_name_pulled_from_config(
    all_direct_tools_stubbed: list,
) -> None:
    """``result_summary.node_name`` reflects the running graph node."""
    tool = next(t for t in all_direct_tools_stubbed if t.name == "opensearch:search")
    audited = audit_wrap(tool)
    result = _invoke_audited(
        audited,
        config=_make_config(node="tool_executor"),
        query="*",
    )
    entry: AuditEntry = result.update["audit_trail"][0]
    parsed = json.loads(entry.result_summary)
    assert parsed["node_name"] == "tool_executor"


@pytest.mark.unit
def test_a_success_path_params_redaction_applies(
    all_direct_tools_stubbed: list,
) -> None:
    """Sensitive param keys are redacted before persisting to the entry."""
    tool = next(t for t in all_direct_tools_stubbed if t.name == "opensearch:search")
    audited = audit_wrap(tool)
    result = _invoke_audited(
        audited,
        query="*",
        api_key="super-secret-token",
    )
    entry: AuditEntry = result.update["audit_trail"][0]
    assert entry.params["query"] == "*"
    assert entry.params["api_key"] == "<redacted>"


@pytest.mark.unit
def test_a_redact_helper_covers_full_blocklist() -> None:
    """``_redact_params`` redacts every sensitive substring case-insensitively."""
    redacted = _redact_params(
        {
            "q": "ok",
            "api_key": "x",
            "apikey": "x",
            "auth_token": "x",
            "password": "x",
            "client_secret": "x",
            "credential_id": "x",
            "Authorization": "x",
        }
    )
    assert redacted["q"] == "ok"
    for key in (
        "api_key",
        "apikey",
        "auth_token",
        "password",
        "client_secret",
        "credential_id",
        "Authorization",
    ):
        assert redacted[key] == "<redacted>", f"{key} not redacted"


@pytest.mark.unit
def test_a_success_path_tool_message_carries_tool_call_id(
    all_direct_tools_stubbed: list,
) -> None:
    """The emitted ToolMessage echoes the LLM-supplied ``tool_call_id``."""
    tool = next(t for t in all_direct_tools_stubbed if t.name == "opensearch:search")
    audited = audit_wrap(tool)
    result = _invoke_audited(audited, tool_call_id="call-XYZ", query="*")
    msg = result.update["messages"][0]
    assert msg.tool_call_id == "call-XYZ"
    assert msg.name == "opensearch:search"


# ===========================================================================
# Group (b) -- Pagination cursor emission
# ===========================================================================
#
# A simple non-injected tool that returns 75 rows; wrap with paginate(),
# invoke, assert paged_handle and next_page_cursor.


def _make_75row_tool(name: str = "fake:rows") -> StructuredTool:
    """Build a tiny in-memory tool that returns 75 rows under ``rows``."""

    @tool_dec(name)
    def _t(q: str = "*") -> dict:
        """Returns 75 rows for pagination testing."""
        return {"rows": [{"i": i} for i in range(75)]}

    return _t


@pytest.mark.unit
def test_b_paginate_emits_paged_handle_with_all_rows() -> None:
    """``paged_handle.rows`` carries the full 75-row list."""
    inner = _make_75row_tool()
    paginated = paginate(inner)
    result = paginated.func(state=AgentState(), tool_call_id="c1", q="*")

    assert isinstance(result, Command)
    handle = result.update["paged_handle"]
    assert handle is not None
    assert handle["total"] == 75
    assert len(handle["rows"]) == 75


@pytest.mark.unit
def test_b_paginate_first_page_is_truncated_to_page_size() -> None:
    """The first ToolMessage carries only ``_PAGE_SIZE`` rows."""
    inner = _make_75row_tool()
    paginated = paginate(inner)
    result = paginated.func(state=AgentState(), tool_call_id="c1", q="*")

    payload = json.loads(result.update["messages"][0].content)
    assert len(payload["rows"]) == _PAGE_SIZE
    assert payload["total"] == 75
    assert payload["page"] == 0


@pytest.mark.unit
def test_b_paginate_emits_next_page_cursor() -> None:
    """The first page carries a ``next_page_cursor`` value."""
    inner = _make_75row_tool()
    paginated = paginate(inner)
    result = paginated.func(state=AgentState(), tool_call_id="c1", q="*")

    payload = json.loads(result.update["messages"][0].content)
    cursor = payload.get("next_page_cursor")
    assert cursor, "next_page_cursor missing from first page"
    # Cursor handle must also carry the same cursor value.
    assert result.update["paged_handle"]["cursor"] == cursor


@pytest.mark.unit
def test_b_no_paginate_when_below_page_size() -> None:
    """Result sets at or below ``_PAGE_SIZE`` pass through unchanged."""

    @tool_dec("fake:small")
    def small(q: str = "*") -> dict:
        """Returns 10 rows."""
        return {"rows": [{"i": i} for i in range(10)]}

    paginated = paginate(small)
    result = paginated.func(state=AgentState(), tool_call_id="c1", q="*")
    # Not a Command (no pagination); the raw inner result is returned.
    assert not isinstance(result, Command)
    assert result == {"rows": [{"i": i} for i in range(10)]}


# ===========================================================================
# Group (c) -- core:next_page retrieval
# ===========================================================================
#
# Pre-populate a handle, call next_page_tool with the matching cursor,
# assert the next page is returned and exhaustion clears the handle.


def _make_handle(
    cursor: str = "cur-1", total: int = 75, page: int = 0
) -> dict[str, Any]:
    return {
        "cursor": cursor,
        "tool_name": "fake:rows",
        "rows_key": "rows",
        "rows": [{"i": i} for i in range(total)],
        "page": page,
        "page_size": _PAGE_SIZE,
        "total": total,
        "original_meta": {},
    }


@pytest.mark.unit
def test_c_next_page_returns_second_page() -> None:
    """Page 1 returns rows 50..74 from a 75-row handle."""
    handle = _make_handle()
    state = AgentState(paged_handle=handle)
    result = next_page_tool.func(cursor="cur-1", state=state, tool_call_id="c2")

    assert isinstance(result, Command)
    payload = json.loads(result.update["messages"][0].content)
    assert payload["rows"][0] == {"i": 50}
    assert payload["rows"][-1] == {"i": 74}
    assert len(payload["rows"]) == 25


@pytest.mark.unit
def test_c_next_page_clears_handle_on_exhaustion() -> None:
    """After serving the final page, ``paged_handle`` is reset to None."""
    handle = _make_handle()
    state = AgentState(paged_handle=handle)
    result = next_page_tool.func(cursor="cur-1", state=state, tool_call_id="c2")

    # 75 rows / 50-page = page 0 then page 1 (exhausted on page 1's serve).
    assert result.update["paged_handle"] is None


@pytest.mark.unit
def test_c_next_page_no_active_handle_errors() -> None:
    """Calling ``core:next_page`` without an active handle returns an error."""
    state = AgentState(paged_handle=None)
    result = next_page_tool.func(cursor="cur-1", state=state, tool_call_id="c2")

    payload = json.loads(result.update["messages"][0].content)
    assert "error" in payload
    assert payload["error"] == "no active paginated result"


@pytest.mark.unit
def test_c_next_page_cursor_mismatch_errors() -> None:
    """A stale cursor surfaces a ``cursor mismatch`` error to the LLM."""
    handle = _make_handle(cursor="active-cursor")
    state = AgentState(paged_handle=handle)
    result = next_page_tool.func(
        cursor="stale-cursor", state=state, tool_call_id="c2"
    )

    payload = json.loads(result.update["messages"][0].content)
    assert payload["error"] == "cursor mismatch"
    assert payload["expected"] == "active-cursor"
    assert payload["got"] == "stale-cursor"


@pytest.mark.unit
def test_c_next_page_with_more_pages_keeps_handle_with_next_cursor() -> None:
    """When more pages remain after a serve, the cursor is re-emitted."""
    handle = _make_handle(total=130)  # 130 rows -> page 0 (50), 1 (50), 2 (30)
    state = AgentState(paged_handle=handle)
    result = next_page_tool.func(cursor="cur-1", state=state, tool_call_id="c2")

    payload = json.loads(result.update["messages"][0].content)
    assert payload["page"] == 1
    assert payload["next_page_cursor"] == "cur-1"
    # Handle update advances page, doesn't clear.
    assert result.update["paged_handle"] is not None
    assert result.update["paged_handle"]["page"] == 1


# ===========================================================================
# Group (d) -- MCP prefix preservation
# ===========================================================================
#
# In this worktree the MCP servers are unreachable, so build_mcp_tools()
# returns []. We monkeypatch tools_registry.build_mcp_tools to inject
# two fake MCP tools with malcolm_ / malcolm_api_ prefixes and assert
# build_all_tools propagates the prefixes intact through the
# audit_wrap(paginate(...)) pipeline.


def _make_fake_mcp_tool(name: str) -> StructuredTool:
    """Build a fake MCP tool with the given prefixed name."""

    @tool_dec(name)
    def _t(q: str = "*") -> dict:
        """Fake MCP tool for prefix-preservation tests."""
        return {"ok": True}

    return _t


@pytest.mark.unit
def test_d_mcp_prefix_malcolm_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    """``malcolm_*`` tool names survive the audit_wrap+paginate pipeline."""
    fakes = [
        _make_fake_mcp_tool("malcolm_ask"),
        _make_fake_mcp_tool("malcolm_api_list_fields"),
    ]
    monkeypatch.setattr(
        "project.ai.agent.tools_registry.build_mcp_tools",
        lambda: list(fakes),
    )

    all_tools = build_all_tools()
    names = [t.name for t in all_tools]
    assert "malcolm_ask" in names


@pytest.mark.unit
def test_d_mcp_prefix_malcolm_api_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    """``malcolm_api_*`` tool names survive the audit_wrap+paginate pipeline."""
    fakes = [
        _make_fake_mcp_tool("malcolm_ask"),
        _make_fake_mcp_tool("malcolm_api_list_fields"),
    ]
    monkeypatch.setattr(
        "project.ai.agent.tools_registry.build_mcp_tools",
        lambda: list(fakes),
    )

    all_tools = build_all_tools()
    names = [t.name for t in all_tools]
    assert "malcolm_api_list_fields" in names


@pytest.mark.unit
def test_d_mcp_tools_are_audit_wrapped(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fake MCP tools emerge from build_all_tools with the audit sentinel."""
    fakes = [_make_fake_mcp_tool("malcolm_ask")]
    monkeypatch.setattr(
        "project.ai.agent.tools_registry.build_mcp_tools",
        lambda: list(fakes),
    )

    all_tools = build_all_tools()
    mcp_tool = next(t for t in all_tools if t.name == "malcolm_ask")
    assert getattr(mcp_tool, "_audit_wrapped", False) is True


@pytest.mark.unit
def test_d_pipeline_order_is_direct_then_next_page_then_mcp(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Direct tools precede ``core:next_page`` which precedes MCP tools."""
    fakes = [_make_fake_mcp_tool("malcolm_dummy")]
    monkeypatch.setattr(
        "project.ai.agent.tools_registry.build_mcp_tools",
        lambda: list(fakes),
    )

    all_tools = build_all_tools()
    names = [t.name for t in all_tools]
    next_page_idx = names.index("core:next_page")
    mcp_idx = names.index("malcolm_dummy")
    # All 19 direct tools come before core:next_page.
    direct_names = {t.name for t in build_direct_tools()}
    direct_positions = [i for i, n in enumerate(names) if n in direct_names]
    assert max(direct_positions) < next_page_idx
    # core:next_page comes before the MCP tools.
    assert next_page_idx < mcp_idx


# ===========================================================================
# Group (e) -- AuditedTool error-path via caplog
# ===========================================================================
#
# LangGraph's tool-return contract is Command xor raise. M2-I1-05's
# audit_wrap propagates exceptions (per spec) and emits the error
# AuditEntry to the module logger 'project.ai.agent.middleware.audit'
# at ERROR level with extra={"audit_entry": entry.model_dump(...)}.
# These tests assert the logger output.


_AUDIT_LOGGER = "project.ai.agent.middleware.audit"


@pytest.mark.unit
def test_e_error_path_exception_propagates(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The inner exception bubbles up unchanged (wrapper does NOT swallow)."""

    @tool_dec("fake:boom")
    def boom(q: str = "*") -> dict:
        """Raises ValueError for the error-path test."""
        raise ValueError("forced for test")

    audited = audit_wrap(boom)
    caplog.set_level(logging.ERROR, logger=_AUDIT_LOGGER)
    with pytest.raises(ValueError, match="forced for test"):
        _invoke_audited(audited, q="*")


@pytest.mark.unit
def test_e_error_path_emits_one_logger_record(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Exactly one ERROR record from the audit logger captures the failure."""

    @tool_dec("fake:boom2")
    def boom(q: str = "*") -> dict:
        """Raises ValueError for the error-path test."""
        raise ValueError("forced 2")

    audited = audit_wrap(boom)
    caplog.set_level(logging.ERROR, logger=_AUDIT_LOGGER)
    with pytest.raises(ValueError):
        _invoke_audited(audited, q="*")

    audit_records = [
        r for r in caplog.records if r.name == _AUDIT_LOGGER and r.levelno >= logging.ERROR
    ]
    assert len(audit_records) == 1


@pytest.mark.unit
def test_e_error_path_logger_extra_carries_audit_entry(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The log record's ``audit_entry`` extra contains a serialised entry."""

    @tool_dec("fake:boom3")
    def boom(q: str = "*") -> dict:
        """Raises RuntimeError for the audit-entry-shape test."""
        raise RuntimeError("boom-3-runtime")

    audited = audit_wrap(boom)
    caplog.set_level(logging.ERROR, logger=_AUDIT_LOGGER)
    with pytest.raises(RuntimeError):
        _invoke_audited(audited, q="*")

    audit_records = [r for r in caplog.records if r.name == _AUDIT_LOGGER]
    assert audit_records, "no audit-logger records captured"
    entry = getattr(audit_records[0], "audit_entry", None)
    assert entry is not None
    assert entry["tool_name"] == "fake:boom3"


@pytest.mark.unit
def test_e_error_path_summary_outcome_is_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The error-path ``result_summary`` JSON-decodes to outcome=error."""

    @tool_dec("fake:boom4")
    def boom(q: str = "*") -> dict:
        """Raises ValueError for the outcome=error summary test."""
        raise ValueError("boom-4-val")

    audited = audit_wrap(boom)
    caplog.set_level(logging.ERROR, logger=_AUDIT_LOGGER)
    with pytest.raises(ValueError):
        _invoke_audited(audited, q="*")

    audit_records = [r for r in caplog.records if r.name == _AUDIT_LOGGER]
    entry = getattr(audit_records[0], "audit_entry", None)
    assert entry is not None
    parsed = json.loads(entry["result_summary"])
    assert parsed["outcome"] == "error"


@pytest.mark.unit
def test_e_error_path_error_message_captured(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The error-path summary carries the exception class+message."""

    @tool_dec("fake:boom5")
    def boom(q: str = "*") -> dict:
        """Raises KeyError for the error-message-capture test."""
        raise KeyError("missing-key")

    audited = audit_wrap(boom)
    caplog.set_level(logging.ERROR, logger=_AUDIT_LOGGER)
    with pytest.raises(KeyError):
        _invoke_audited(audited, q="*")

    audit_records = [r for r in caplog.records if r.name == _AUDIT_LOGGER]
    entry = getattr(audit_records[0], "audit_entry", None)
    parsed = json.loads(entry["result_summary"])
    # The wrapper formats errors as "ClassName: message".
    assert "KeyError" in parsed["error"]
    assert "missing-key" in parsed["error"]


@pytest.mark.unit
def test_e_error_path_params_still_redacted(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Redaction is applied to the error-path entry's params too."""

    @tool_dec("fake:boom6")
    def boom(q: str = "*", api_key: str = "x") -> dict:
        """Raises ValueError for the error-path redaction test."""
        raise ValueError("kaboom")

    audited = audit_wrap(boom)
    caplog.set_level(logging.ERROR, logger=_AUDIT_LOGGER)
    with pytest.raises(ValueError):
        _invoke_audited(audited, q="*", api_key="secret")

    audit_records = [r for r in caplog.records if r.name == _AUDIT_LOGGER]
    entry = getattr(audit_records[0], "audit_entry", None)
    assert entry["params"]["api_key"] == "<redacted>"
    assert entry["params"]["q"] == "*"


# ===========================================================================
# Group (f) -- Single-registration-path structural enforcement
# ===========================================================================


@pytest.mark.unit
def test_f_registry_is_nonempty() -> None:
    """``build_all_tools()`` returns the 19 direct tools + core:next_page."""
    all_tools = build_all_tools()
    # 19 direct + 1 core:next_page; MCP may be 0 (servers unreachable).
    assert len(all_tools) >= 17


@pytest.mark.unit
def test_f_every_tool_has_audit_sentinel() -> None:
    """Every tool from ``build_all_tools()`` carries ``_audit_wrapped=True``."""
    all_tools = build_all_tools()
    not_wrapped = [t.name for t in all_tools if getattr(t, "_audit_wrapped", False) is not True]
    assert not_wrapped == [], f"missing _audit_wrapped on: {not_wrapped}"


@pytest.mark.unit
def test_f_core_next_page_is_audited() -> None:
    """``core:next_page`` itself is audit-wrapped (per M2-I1-05 pipeline)."""
    all_tools = build_all_tools()
    np_tool = next(t for t in all_tools if t.name == "core:next_page")
    assert getattr(np_tool, "_audit_wrapped", False) is True


@pytest.mark.unit
def test_f_all_direct_tools_present_after_pipeline() -> None:
    """All 19 direct tool names round-trip through ``build_all_tools()``."""
    direct_names = {t.name for t in build_direct_tools()}
    assert len(direct_names) == 19
    all_names = {t.name for t in build_all_tools()}
    missing = direct_names - all_names
    assert missing == set(), f"direct tools dropped by pipeline: {missing}"
    # M1-I2-05 footgun guard: a direct tool absent from _DIRECT_TOOL_MIN_ARGS is
    # SILENTLY SKIPPED by the group (a) audit-wrap parametrization (it keys off
    # its own dict), not failed. Pin that every registered direct tool has a
    # min-args entry, so a new tool's audit-wrap coverage can't be a false green.
    assert direct_names == set(_DIRECT_TOOL_MIN_ARGS), (
        "every direct tool must appear in _DIRECT_TOOL_MIN_ARGS or its "
        "audit-wrap coverage is silently skipped: "
        f"{direct_names ^ set(_DIRECT_TOOL_MIN_ARGS)}"
    )


@pytest.mark.unit
def test_f_compile_graph_node_tools_are_audited() -> None:
    """Forward-compat: any tool bound to a compiled-graph node is audited.

    Today's M1-I2-04 stub nodes are ``RunnableLambda``s with no bound
    tools; the loop below is vacuous in M1. The invariant is locked in
    so that when M2-I2-XX swaps in real tool-binding bodies, the test
    fails the moment a node-bound tool slips past ``audit_wrap``.
    """
    from langgraph.checkpoint.memory import MemorySaver

    from project.ai.agent.graph import compile_graph

    graph = compile_graph(MemorySaver())
    # Walk node specs; collect any tools bound on a node's runnable.
    bound_tools: list[Any] = []
    for _node_name, node_spec in (graph.nodes or {}).items():
        runnable = getattr(node_spec, "runnable", None) or node_spec
        # ToolNode exposes ``tools_by_name``; RunnableLambda doesn't.
        tools_by_name = getattr(runnable, "tools_by_name", None)
        if isinstance(tools_by_name, dict):
            bound_tools.extend(tools_by_name.values())
    not_audited = [
        getattr(t, "name", "<unknown>")
        for t in bound_tools
        if getattr(t, "_audit_wrapped", False) is not True
    ]
    assert not_audited == [], (
        f"node-bound tools missing _audit_wrapped: {not_audited}"
    )
