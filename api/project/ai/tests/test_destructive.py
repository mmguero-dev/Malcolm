"""Tests for destructive-tool detection + ``tool_selector`` HITL gating (M2-I2-02).

Two layers of coverage:

1. Unit tests for :mod:`project.ai.agent.destructive` —
   ``load_destructive_tools`` reads the manifest correctly; ``detect_destructive``
   returns a ``PendingConfirmation`` with the right cost-estimate shape for
   each destructive tool and ``None`` for non-destructive ones.

2. Graph-level smoke test driving ``compile_graph()`` through a
   ``safety_single`` → ``tool_selector`` path with a ``ToolSelection`` whose
   tool is ``arkime:export`` and asserting ``state.pending_confirmation`` is
   populated before the static ``interrupt_before=["tool_executor"]`` pause.

Hermetic — uses ``MemorySaver`` and a ``RunnableLambda`` mock model that
returns a fixed ``ToolSelection``. No real LLM calls, no infra.
"""
from __future__ import annotations

import os
import sys

import pytest


# Make the ``project.ai.*`` package importable when pytest is invoked from
# the repository root or from inside ``api/``. Mirrors the pattern in
# test_safety.py / test_graph_topology.py.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")

from langchain_core.messages import AIMessage, HumanMessage  # noqa: E402
from langchain_core.runnables import Runnable, RunnableLambda  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402

from project.ai.agent.destructive import (  # noqa: E402
    detect_destructive,
    load_destructive_tools,
)
from project.ai.agent.graph import compile_graph  # noqa: E402
from project.ai.agent.state import (  # noqa: E402
    AgentState,
    InvestigationDelta,
    PendingConfirmation,
)
from project.ai.agent.selections import ToolSelection  # noqa: E402


# ===========================================================================
# load_destructive_tools
# ===========================================================================


def test_load_destructive_tools_includes_both_arkime_destructives():
    """The bundled manifest flags ``arkime:export`` AND ``arkime:hunt_create``."""
    destructive = load_destructive_tools()
    assert "arkime:export" in destructive
    assert "arkime:hunt_create" in destructive


def test_load_destructive_tools_excludes_safe_tools():
    """Non-destructive tools (the majority) are not flagged."""
    destructive = load_destructive_tools()
    # A representative spot-check across the manifest.
    assert "opensearch_dashboards:open" not in destructive
    assert "netbox:search" not in destructive
    assert "arkime:open" not in destructive
    assert "unknown" not in destructive


# ===========================================================================
# detect_destructive — per-tool cost-estimate semantics
# ===========================================================================


def _state_with_sessions(count: int) -> AgentState:
    """Build an AgentState whose investigation.artifacts has a session list."""
    sessions = [f"session-{i}" for i in range(count)]
    return AgentState(
        investigation=InvestigationDelta(artifacts={"sessions": sessions})
    )


def test_detect_destructive_arkime_export_with_session_count():
    """``arkime:export`` cost estimate = len(state.investigation.artifacts['sessions'])."""
    state = _state_with_sessions(42)
    pending = detect_destructive("arkime:export", {"expression": "ip.src == 1.2.3.4"}, state)

    assert isinstance(pending, PendingConfirmation)
    assert pending.tool == "arkime:export"
    assert pending.params == {"expression": "ip.src == 1.2.3.4"}
    assert pending.cost_estimate == 42
    assert pending.estimate_unavailable is False


def test_detect_destructive_arkime_export_no_session_count_emits_unavailable():
    """No preceding session count: ``cost_estimate=None``, ``estimate_unavailable=True``."""
    state = AgentState()  # default empty InvestigationDelta
    pending = detect_destructive("arkime:export", {"expression": "*"}, state)

    assert isinstance(pending, PendingConfirmation)
    assert pending.tool == "arkime:export"
    assert pending.cost_estimate is None
    assert pending.estimate_unavailable is True


def test_detect_destructive_arkime_hunt_create_always_unavailable():
    """Per OQ-004: hunts have no reliable session-count proxy.

    Even when state.investigation.artifacts["sessions"] is populated (from a
    preceding non-hunt step), ``arkime:hunt_create``'s cost-estimate is
    ``None`` with ``estimate_unavailable=True``.
    """
    state = _state_with_sessions(100)  # would yield 100 for arkime:export
    pending = detect_destructive(
        "arkime:hunt_create",
        {"search_text": "malicious-domain.example", "search_type": "ascii"},
        state,
    )

    assert isinstance(pending, PendingConfirmation)
    assert pending.tool == "arkime:hunt_create"
    assert pending.params["search_text"] == "malicious-domain.example"
    assert pending.cost_estimate is None
    assert pending.estimate_unavailable is True


def test_detect_destructive_returns_none_for_non_destructive_tools():
    """Safe tools yield ``None`` so caller leaves pending_confirmation untouched."""
    state = _state_with_sessions(5)
    assert detect_destructive("opensearch:search", {"query": "*"}, state) is None
    assert detect_destructive("arkime:list_sessions", {}, state) is None
    assert detect_destructive("netbox:lookup_device", {"query": "10.0.0.1"}, state) is None


def test_detect_destructive_params_are_copied_not_shared():
    """The PendingConfirmation params dict is a copy, not a shared reference."""
    state = AgentState()
    original = {"expression": "*"}
    pending = detect_destructive("arkime:export", original, state)
    assert pending is not None
    pending.params["expression"] = "mutated"
    # Original dict is not mutated.
    assert original["expression"] == "*"


# ===========================================================================
# Graph-level smoke: safety_single → tool_selector → pending_confirmation
# ===========================================================================


class _StubStructuredOutputModel:
    """Mock BaseChatModel that returns a fixed ToolSelection on with_structured_output."""

    def __init__(self, selection: ToolSelection):
        self._selection = selection

    def with_structured_output(self, schema, **_kwargs) -> Runnable:
        del schema
        selection = self._selection

        def _invoke(_messages):
            return selection

        return RunnableLambda(_invoke)


def _config_with_default_model(model, thread_id: str = "t-destructive") -> dict:
    return {
        "configurable": {
            "thread_id": thread_id,
            "models": {"router": None, "default": model},
        }
    }


def test_tool_selector_sets_pending_confirmation_on_destructive_arkime_export():
    """End-to-end via compile_graph: arkime:export selection → pending_confirmation set.

    Drives the compiled graph through ``safety_single`` (which stashes a
    ``ToolSelection`` on an AIMessage) and into ``tool_selector`` (which
    reads the stash, detects the destructive tool, writes
    ``pending_confirmation``). The static ``interrupt_before=["tool_executor"]``
    then pauses at the interrupt boundary — we assert the pending field is
    populated at that point.
    """
    model = _StubStructuredOutputModel(
        ToolSelection(
            safe=True,
            tool="arkime:export",
            params={"expression": "ip.src == 10.0.0.1"},
        )
    )
    graph = compile_graph(MemorySaver())
    cfg = _config_with_default_model(model)
    initial = AgentState(
        messages=[HumanMessage(content="export packets from 10.0.0.1")],
        investigation=InvestigationDelta(
            artifacts={"sessions": ["s1", "s2", "s3"]}
        ),
    )

    graph.invoke(initial, config=cfg)

    snapshot = graph.get_state(cfg)
    # Graph paused before tool_executor per M1-I2-04 interrupt config.
    assert snapshot.next == ("tool_executor",), (
        f"expected next=('tool_executor',), got {snapshot.next!r}"
    )

    pending = snapshot.values["pending_confirmation"]
    assert pending is not None, "pending_confirmation must be set for destructive tool"
    assert pending.tool == "arkime:export"
    assert pending.params == {"expression": "ip.src == 10.0.0.1"}
    # Three sessions in investigation.artifacts -> cost estimate = 3.
    assert pending.cost_estimate == 3
    assert pending.estimate_unavailable is False

    # Audit trail includes the (real, no .stub) tool_selector entry tagged
    # with destructive=True.
    trail = snapshot.values["audit_trail"]
    ts_entries = [e for e in trail if e.tool_name == "tool_selector"]
    assert len(ts_entries) == 1
    assert ts_entries[0].params["selected_tool"] == "arkime:export"
    assert ts_entries[0].params["destructive"] is True


def test_tool_selector_leaves_pending_confirmation_none_for_safe_tool():
    """Non-destructive ToolSelection: pending_confirmation stays None."""
    model = _StubStructuredOutputModel(
        ToolSelection(
            safe=True,
            tool="opensearch:search",
            params={"query": "weird"},
        )
    )
    graph = compile_graph(MemorySaver())
    cfg = _config_with_default_model(model, thread_id="t-safe")
    initial = AgentState(
        messages=[HumanMessage(content="find weird activity")]
    )

    graph.invoke(initial, config=cfg)
    snapshot = graph.get_state(cfg)

    # Still pauses before tool_executor (the interrupt is static).
    assert snapshot.next == ("tool_executor",)
    # No pending confirmation for a safe tool. ``snapshot.values`` is a dict
    # view of the AgentState; the field defaults to ``None`` on AgentState
    # construction, and ``tool_selector`` deliberately does not write the
    # key for non-destructive selections (decision #2 — omit-when-None
    # avoids clobbering any future write).
    assert snapshot.values.get("pending_confirmation") is None

    trail = snapshot.values["audit_trail"]
    ts_entries = [e for e in trail if e.tool_name == "tool_selector"]
    assert len(ts_entries) == 1
    assert ts_entries[0].params["selected_tool"] == "opensearch:search"
    assert ts_entries[0].params["destructive"] is False


def test_tool_selector_handles_missing_stash_gracefully():
    """If no AIMessage carries a tool_selection stash, ``tool_selector`` falls back.

    Reproduces the ``safety_disabled`` path (which deliberately doesn't
    stash per M2-I2-01 decision b) at the node level. We invoke
    ``_tool_selector`` directly with a state that has no stash; expect a
    warning-logged audit entry with selected_tool=unknown and no
    pending_confirmation key in the update.
    """
    from project.ai.agent.graph import _tool_selector  # local import; private

    state = AgentState(messages=[HumanMessage(content="hi")])
    update = _tool_selector(state)

    assert "pending_confirmation" not in update  # explicit omit per spec decision #2
    audit = update["audit_trail"]
    assert len(audit) == 1
    assert audit[0].tool_name == "tool_selector"
    assert audit[0].params["selected_tool"] == "unknown"
    assert audit[0].params["destructive"] is False
