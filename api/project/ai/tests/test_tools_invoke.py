"""Regression test for the InjectedState wrapper defect (M2-I2-01).

M2-I1-06 flagged a defect in ``audit_wrap`` and ``paginate``: both used
``StructuredTool.from_function(..., args_schema=inner.args_schema, ...)``
which discarded the ``InjectedState`` / ``InjectedToolCallId`` markers
from the wrapper's ``_wrapped`` signature. ``ToolNode._inject_state``
walks ``args_schema``'s fields looking for those markers, so without
them the injection never happens and ``wrapper.invoke(...)`` fails with
``TypeError: missing required positional arguments: 'state' and
'tool_call_id'``. The M2-I1-06 test suite had to call
``wrapper.func(...)`` directly to sidestep the defect.

M2-I2-01's middleware fix (``middleware/_schema.compose_injected_schema``)
rebuilds the args_schema to include the two Annotated injected fields
alongside the inner-tool fields. This test is the regression gate:

* Wraps a tool through the production audit_wrap pipeline.
* Drives it through a ``ToolNode.invoke(...)`` end-to-end with a
  ``ToolCall`` shape — the same path the compiled graph takes.
* Asserts the call succeeds and an AuditEntry is produced.

If the schema composition ever regresses, ``ToolNode`` will fail this
test before any production-code path hits the defect.
"""
from __future__ import annotations

import os
import sys

import pytest

_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")

from langchain_core.messages import AIMessage  # noqa: E402
from langchain_core.tools import tool as tool_dec  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402
from langgraph.graph import END, START, StateGraph  # noqa: E402
from langgraph.prebuilt import ToolNode  # noqa: E402

from project.ai.agent.middleware import audit_wrap, paginate  # noqa: E402
from project.ai.agent.middleware._schema import compose_injected_schema  # noqa: E402
from project.ai.agent.state import AgentState  # noqa: E402
from project.ai.agent.tools_registry import build_all_tools  # noqa: E402


def _make_simple_tool():
    """A trivial sync tool returning a small dict (no pagination triggered)."""

    @tool_dec("test:echo")
    def echo(q: str = "hi") -> dict:
        """Return the query verbatim for round-trip testing."""
        return {"echoed": q}

    return echo


# ===========================================================================
# Schema-shape assertions
# ===========================================================================


def test_audit_wrap_schema_includes_injected_state_marker():
    """The composed args_schema carries fields named ``state`` and ``tool_call_id``."""
    inner = _make_simple_tool()
    wrapped = audit_wrap(inner)
    fields = set(wrapped.args_schema.model_fields.keys())
    # Inner field present.
    assert "q" in fields
    # Injected fields present — proves the defect is fixed.
    assert "state" in fields
    assert "tool_call_id" in fields


def test_paginate_schema_includes_injected_state_marker():
    """The same fix applies to the pagination wrapper."""
    inner = _make_simple_tool()
    paginated = paginate(inner)
    fields = set(paginated.args_schema.model_fields.keys())
    assert "q" in fields
    assert "state" in fields
    assert "tool_call_id" in fields


def test_compose_injected_schema_is_idempotent():
    """Composing twice returns the same schema, not a doubly-wrapped one."""
    inner = _make_simple_tool()
    s1 = compose_injected_schema(inner.args_schema)
    s2 = compose_injected_schema(s1)
    assert s1 is s2


def test_build_all_tools_schemas_all_have_injection_markers():
    """Production tool list: every wrapped tool's schema carries the markers."""
    tools = build_all_tools()
    for t in tools:
        # core:next_page's inner schema is the @tool's own (cursor + state +
        # tool_call_id) — once audit_wrap composes onto it, the markers
        # should still be present after de-duplication via the idempotence
        # sentinel.
        fields = set(t.args_schema.model_fields.keys()) if t.args_schema else set()
        assert "state" in fields, f"{t.name}: missing state in args_schema"
        assert "tool_call_id" in fields, f"{t.name}: missing tool_call_id in args_schema"


# ===========================================================================
# End-to-end: ToolNode-driven invocation works without TypeError
# ===========================================================================


def _compile_single_tool_graph(tool):
    """Wrap a single ToolNode in a minimal compiled graph.

    ToolNode in langgraph 1.x reads CONFIG_KEY_RUNTIME from the runtime
    config its host graph injects — calling ``ToolNode.invoke(...)``
    bare-handed raises ``ValueError: Missing required config key 'N/A'``.
    The minimum harness is a 1-node StateGraph that contains the
    ToolNode; ``graph.invoke(state)`` then drives the tool through the
    proper graph-internal path.
    """
    g = StateGraph(AgentState)
    g.add_node("tools", ToolNode([tool]))
    g.add_edge(START, "tools")
    g.add_edge("tools", END)
    return g.compile(checkpointer=MemorySaver())


def test_tool_node_invoke_round_trips_through_audit_wrapper():
    """A compiled graph driving a ToolNode succeeds end-to-end through audit_wrap.

    Builds a tiny single-node StateGraph wrapping a ToolNode over an
    audit-wrapped tool, feeds in an AIMessage with a ``tool_calls`` entry
    naming that tool, and asserts the resulting state contains an
    AuditEntry — proving the InjectedState markers round-trip through
    ``ToolNode``'s injection walker, which populates ``state`` +
    ``tool_call_id`` on the wrapper's call signature.

    This is the literal regression test for the M2-I1-06 defect: pre-fix
    (when ``args_schema`` was ``inner.args_schema`` verbatim) ToolNode's
    walker found no ``InjectedState`` field in the schema, skipped
    injection, and the wrapper raised ``TypeError: missing required
    positional arguments: 'state' and 'tool_call_id'``. Post-fix
    (composed schema via ``middleware/_schema.compose_injected_schema``),
    the walker finds the field, populates the kwargs, and the wrapper
    body runs cleanly.
    """
    inner = _make_simple_tool()
    wrapped = audit_wrap(inner)
    graph = _compile_single_tool_graph(wrapped)

    ai = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "test:echo",
                "args": {"q": "hello"},
                "id": "call-1",
                "type": "tool_call",
            }
        ],
    )

    cfg = {"configurable": {"thread_id": "t-injected"}}
    final = graph.invoke(AgentState(messages=[ai]), config=cfg)

    audit = final.get("audit_trail") or []
    assert len(audit) == 1
    assert audit[0].tool_name == "test:echo"
    assert audit[0].thread_id == "t-injected"

    # The wrapper-emitted ToolMessage rides on the messages reducer.
    msgs = final.get("messages") or []
    tool_msgs = [m for m in msgs if getattr(m, "tool_call_id", None) == "call-1"]
    assert tool_msgs, "no ToolMessage with the expected tool_call_id"


def test_tool_node_invoke_round_trips_through_audit_paginate_pipeline():
    """The full ``audit_wrap(paginate(tool))`` pipeline survives graph-driven invoke."""
    inner = _make_simple_tool()
    composed = audit_wrap(paginate(inner))
    graph = _compile_single_tool_graph(composed)

    ai = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "test:echo",
                "args": {"q": "yo"},
                "id": "call-2",
                "type": "tool_call",
            }
        ],
    )
    cfg = {"configurable": {"thread_id": "t-pipeline"}}
    final = graph.invoke(AgentState(messages=[ai]), config=cfg)

    audit = final.get("audit_trail") or []
    assert len(audit) == 1
    assert audit[0].tool_name == "test:echo"
