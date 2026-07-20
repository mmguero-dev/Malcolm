"""M4-I1-05 — acceptance gate for async tool dispatch.

THE POINT OF THIS FILE
======================

Every assertion here drives the **real compiled graph** via
``graph.ainvoke(...)``. Nothing in this file calls ``tool.func(...)``,
``tool.coroutine(...)``, ``tool.invoke(...)`` or ``tool.ainvoke(...)``
directly, and nothing constructs a tool outside the registry.

That restriction is the entire reason the file exists. The M4 defect —
``_tool_executor`` could not execute a single tool, because all 19
``@tool``s in ``agent/tools.py`` are ``async def`` while the whole
dispatch chain was sync — survived ~1548 green tests precisely because
every existing test reaches tools via ``.func`` / ``.coroutine`` to
sidestep ``InjectedState`` marker-stripping. That shortcut is the
documented workaround, and it meant **the composed production path was
never executed by the suite**. A gate that repeated the shortcut would
recreate the blind spot verbatim. See
[[feedback_hermetic_test_blind_spots]] species 1 — "a seam always
injected under test is never tested".

The only thing stubbed is the *innermost tool body* (and, for the
grounding case, the retrieval backend the real tool awaits). Everything
outward of that — ``paginate`` -> ``audit_wrap`` -> ``_tool_executor``
-> the compiled ``StateGraph`` with its static
``interrupt_before=["tool_executor"]`` — is production code.

Coverage (per the M4-I1-05 spec):
  (a) a normal async dispatch returns its payload and lands exactly one
      AuditEntry
  (b) the error path audits via the module logger and re-raises
  (c) the no-stash case is a graceful no-op
  (d) ``interrupt_before`` still pauses at ``tool_executor``
  (e) a **real** grounding tool dispatch produces ``tier_hit`` in the
      resulting ``AuditEntry.result_summary`` — the assertion that closes
      prop-grounding-0709's OQ-007 runtime mirror

MUTATION-VERIFIED: reverting ``_tool_executor`` to ``bound.invoke(...)``
makes (a), (b) and (e) fail with ``NotImplementedError: StructuredTool
does not support sync invocation``. A gate that cannot reproduce the
original defect is not a gate.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver

from project.ai.agent import graph as graph_module
from project.ai.agent import tools as tools_module
from project.ai.agent.graph import compile_graph
from project.ai.agent.middleware.audit import audit_wrap
from project.ai.agent.middleware.pagination import paginate
from project.ai.agent.state import AgentState


# ===========================================================================
# Async tools under test. These are REAL ``@tool``s — async def, so their
# ``.func`` is None and ``.coroutine`` is the only callable, exactly like
# all 19 production tools.
# ===========================================================================

@tool("m4:echo_async")
async def echo_async(message: str) -> dict[str, Any]:
    """Echo a message back (async)."""
    return {"echoed": message, "ok": True}


@tool("m4:boom_async")
async def boom_async(message: str) -> dict[str, Any]:
    """Always raises (async)."""
    raise RuntimeError(f"tool exploded: {message}")


def _assert_async_only(t) -> None:
    """Guard: these must be async-only, or the gate proves nothing.

    If a future refactor made these sync, every assertion below would
    still pass while testing the path that was never broken.
    """
    assert t.func is None, f"{t.name} must be async-only for this gate"
    assert t.coroutine is not None


def test_gate_preconditions_tools_are_async_only():
    _assert_async_only(echo_async)
    _assert_async_only(boom_async)
    _assert_async_only(tools_module.grounding_search_dashboards)


# ===========================================================================
# Registry + graph plumbing
# ===========================================================================

def _install_registry(monkeypatch, tools) -> None:
    """Patch the graph's async registry builder with the composed stack.

    ``audit_wrap(paginate(t))`` is the production composition from
    ``tools_registry._assemble`` — reused verbatim so the wrapper layers
    under test are the real ones.
    """
    assembled = [audit_wrap(paginate(t)) for t in tools]

    async def _abuild_all_tools(_state: Any = None):
        return list(assembled)

    monkeypatch.setattr(graph_module, "abuild_all_tools", _abuild_all_tools)


def _state_with_stash(tool_name: str, params: dict[str, Any]) -> AgentState:
    """Seed a ToolSelection stash the way the safety branches do.

    ``safety_mode="disabled"`` routes straight to ``tool_selector`` with
    no LLM call (``_safety_disabled_impl`` is a pure pass-through) and
    deliberately stashes nothing, so the stash seeded here is the one
    ``_read_tool_selection_stash`` finds.
    """
    return AgentState(
        messages=[
            HumanMessage(content="drive the executor"),
            AIMessage(
                content="",
                additional_kwargs={
                    "tool_selection": {
                        "safe": True,
                        "tool": tool_name,
                        "params": params,
                    }
                },
            ),
        ],
        safety_mode="disabled",
    )


def _cfg(thread_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread_id}}


def _drive_to_interrupt(graph, state, cfg):
    """First ainvoke: runs to the static interrupt before tool_executor."""
    asyncio.run(graph.ainvoke(state, config=cfg))
    return graph.get_state(cfg)


def _resume(graph, cfg):
    """Second ainvoke: crosses the interrupt and dispatches the tool."""
    asyncio.run(graph.ainvoke(None, config=cfg))
    return graph.get_state(cfg)


def _trail(snapshot):
    return snapshot.values["audit_trail"]


def _entry_for(snapshot, tool_name: str):
    matches = [e for e in _trail(snapshot) if e.tool_name == tool_name]
    assert len(matches) == 1, (
        f"expected exactly one AuditEntry for {tool_name!r}, got "
        f"{[e.tool_name for e in _trail(snapshot)]}"
    )
    return matches[0]


# ===========================================================================
# (d) the static interrupt still pauses at tool_executor
# ===========================================================================

def test_d_interrupt_before_still_pauses_at_tool_executor(monkeypatch):
    """The HITL safety property must be identical on the async path.

    ``interrupt_before=["tool_executor"]`` is the OQ-3 resolution and the
    safety property of the whole system. An async conversion that moved
    the pause point would be a safety regression, not a refactor.
    """
    _install_registry(monkeypatch, [echo_async])
    graph = compile_graph(MemorySaver())
    cfg = _cfg("m4-gate-interrupt")

    paused = _drive_to_interrupt(graph, _state_with_stash(
        "m4:echo_async", {"message": "hello"}), cfg)

    assert paused.next == ("tool_executor",), (
        f"expected the graph to pause before tool_executor, got {paused.next!r}"
    )
    # Nothing dispatched yet.
    assert "m4:echo_async" not in [e.tool_name for e in _trail(paused)]


# ===========================================================================
# (a) normal async dispatch: payload returns, exactly one AuditEntry
# ===========================================================================

def test_a_async_tool_dispatches_through_the_compiled_graph(monkeypatch):
    """The assertion M4 exists for: a real async tool actually runs.

    Before M4 this raised ``NotImplementedError: StructuredTool does not
    support sync invocation`` at ``graph.py``'s ``bound.invoke(...)``.
    """
    _install_registry(monkeypatch, [echo_async])
    graph = compile_graph(MemorySaver())
    cfg = _cfg("m4-gate-dispatch")

    _drive_to_interrupt(graph, _state_with_stash(
        "m4:echo_async", {"message": "hello"}), cfg)
    final = _resume(graph, cfg)

    # The graph ran to completion.
    assert final.next == ()

    # Exactly one AuditEntry, produced by audit_wrap and named after the
    # tool that ran (NOT "tool_executor" — that name is emitted only by
    # _executor_skip_audit on the graceful no-op paths).
    entry = _entry_for(final, "m4:echo_async")
    assert "tool_executor" not in [e.tool_name for e in _trail(final)], (
        "a skip/no-op row was emitted; the tool did not really dispatch"
    )
    summary = json.loads(entry.result_summary)
    assert summary["outcome"] == "success"
    assert summary["node_name"] == "tool_executor"
    assert entry.thread_id == "m4-gate-dispatch"
    assert entry.params == {"message": "hello"}

    # The tool's payload came back through the audited+paginated stack
    # onto the ToolMessage the LLM would see.
    tool_msgs = [
        m for m in final.values["messages"]
        if getattr(m, "name", None) == "m4:echo_async"
    ]
    assert len(tool_msgs) == 1
    assert json.loads(tool_msgs[0].content) == {"echoed": "hello", "ok": True}


# ===========================================================================
# (b) error path: audit via the module logger, then re-raise
# ===========================================================================

def test_b_async_error_path_audits_then_reraises(monkeypatch, caplog):
    """Never swallow: a raising tool must log an error AuditEntry and propagate.

    The M2 rule is that a tool either returns ``Command(update=...)`` or
    raises — never both — so the error-path entry cannot ride state and
    goes to the module logger instead.
    """
    _install_registry(monkeypatch, [boom_async])
    graph = compile_graph(MemorySaver())
    cfg = _cfg("m4-gate-error")

    _drive_to_interrupt(graph, _state_with_stash(
        "m4:boom_async", {"message": "kaboom"}), cfg)

    with caplog.at_level(logging.ERROR):
        with pytest.raises(RuntimeError, match="tool exploded: kaboom"):
            _resume(graph, cfg)

    audit_records = [r for r in caplog.records if hasattr(r, "audit_entry")]
    assert len(audit_records) == 1, (
        "expected exactly one error-path audit log record from audit_wrap"
    )
    logged = audit_records[0].audit_entry
    assert logged["tool_name"] == "m4:boom_async"
    summary = json.loads(logged["result_summary"])
    assert summary["outcome"] == "error"
    assert "RuntimeError: tool exploded: kaboom" in summary["error"]


# ===========================================================================
# (c) no stash: graceful no-op
# ===========================================================================

def test_c_no_stash_is_a_graceful_no_op(monkeypatch):
    """No ToolSelection on state.messages -> skip row, no dispatch, no raise."""
    _install_registry(monkeypatch, [echo_async])
    graph = compile_graph(MemorySaver())
    cfg = _cfg("m4-gate-nostash")

    # safety_mode="disabled" stashes nothing, and we seed no AIMessage.
    state = AgentState(
        messages=[HumanMessage(content="no stash here")],
        safety_mode="disabled",
    )
    _drive_to_interrupt(graph, state, cfg)
    final = _resume(graph, cfg)

    assert final.next == ()
    entry = _entry_for(final, "tool_executor")
    summary = json.loads(entry.result_summary)
    assert summary["outcome"] == "skipped"
    assert "m4:echo_async" not in [e.tool_name for e in _trail(final)]


# ===========================================================================
# (f) the async node must use the ASYNC registry builder
# ===========================================================================

def test_f_executor_uses_the_async_registry_builder(monkeypatch):
    """Guard against silently dropping every MCP tool.

    ``build_all_tools`` (sync) reaches ``build_mcp_tools()``, which refuses
    to run inside a live event loop. ``_tool_executor`` is an async node,
    so it always is one: calling the sync builder there does not fail
    loudly — it logs a warning, swallows the error, and degrades the
    registry to direct tools only, dropping all 14 MCP tools (34 -> 20).

    This regression was introduced and caught during M4 execution. No
    other test detects it: hermetic runs have no MCP server, so the MCP
    tools are absent either way and the degradation is invisible in a
    tool count. So assert on *which MCP entrypoint the registry reached*.

    Deliberately does NOT patch the registry builder — that is the seam
    under test, and patching it is what would hide the defect (the M4
    lesson). The REAL ``abuild_all_tools`` runs; only the two MCP
    entrypoints beneath it are instrumented, and the dispatched tool is a
    real production tool with just its retrieval backend stubbed.
    """
    import project.ai.agent.tools_registry as registry_module

    reached: list[str] = []

    def _sync_mcp():
        reached.append("sync")
        return []

    async def _async_mcp():
        reached.append("async")
        return []

    monkeypatch.setattr(registry_module, "build_mcp_tools", _sync_mcp)
    monkeypatch.setattr(registry_module, "aget_mcp_tools", _async_mcp)

    async def _fake_search(query: str, k: int = 5):
        return []

    monkeypatch.setattr(
        tools_module, "search_grounding_dashboards", _fake_search
    )

    graph = compile_graph(MemorySaver())
    cfg = _cfg("m4-gate-async-registry")

    _drive_to_interrupt(graph, _state_with_stash(
        "grounding:search_dashboards", {"query": "dns", "k": 1}), cfg)
    final = _resume(graph, cfg)

    # The real registry assembled and dispatched the real tool...
    _entry_for(final, "grounding:search_dashboards")
    # ...via the ASYNC MCP entrypoint.
    assert reached == ["async"], (
        "the async tool_executor reached the wrong MCP entrypoint "
        f"(reached={reached!r}); the sync path silently drops all MCP tools"
    )


# ===========================================================================
# (e) a REAL grounding tool dispatch populates tier_hit
# ===========================================================================

def test_e_grounding_dispatch_populates_tier_hit(monkeypatch):
    """Closes prop-grounding-0709's OQ-007 runtime mirror.

    That initiative's M3 Phase-3 sign-off recorded ``tier_hit`` as
    structurally unpopulatable: the grounding tools were registered,
    counted and hermetically green, but unreachable at agent runtime
    because the executor could not await them. This asserts the signal
    now survives the whole path — real tool body, real ``audit_wrap``
    lift via ``_tier_hit_from_result``, real graph.

    Only the retrieval backend is stubbed; ``tier_hit="1"`` is emitted by
    the production tool body in ``agent/tools.py``, not by the stub.
    """
    async def _fake_search(query: str, k: int = 5):
        return [
            {
                "title": f"Dashboard for {query}",
                "uuid": "abc-123",
                "rationale": "matched",
                "retrieval_mode": "hybrid",
            }
        ]

    monkeypatch.setattr(
        tools_module, "search_grounding_dashboards", _fake_search
    )
    _install_registry(monkeypatch, [tools_module.grounding_search_dashboards])
    graph = compile_graph(MemorySaver())
    cfg = _cfg("m4-gate-tierhit")

    _drive_to_interrupt(graph, _state_with_stash(
        "grounding:search_dashboards", {"query": "dns tunneling", "k": 5}), cfg)
    final = _resume(graph, cfg)

    entry = _entry_for(final, "grounding:search_dashboards")
    summary = json.loads(entry.result_summary)
    assert summary["outcome"] == "success"
    assert summary["tier_hit"] == "1", (
        "tier_hit did not survive into AuditEntry.result_summary; the "
        "telemetry column stays null and OQ-007's runtime mirror is still open"
    )
    # duration_ms is the drain's other lifted signal — measured at the
    # audit layer around the real await.
    assert isinstance(summary["duration_ms"], int)
