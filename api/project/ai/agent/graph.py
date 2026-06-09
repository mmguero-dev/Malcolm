"""LangGraph topology factory for the prop-langgraph-0513 migration.

Implements P2.3 of the proposal (proposal lines L274-L287): a 7-node
``StateGraph`` over :class:`project.ai.agent.state.AgentState` with the
conditional-edge shape M2 will fill in with real node bodies.

M1 ships the *topology only*. Every node here is a deterministic stub that
appends an :class:`~project.ai.agent.state.AuditEntry` to ``state.audit_trail``
(via the reducer wired in M1-I1-06) so the graph is end-to-end exercisable
without LLM calls, real tools, or MCP servers. Real node implementations
(``model.with_structured_output(ToolSelection)`` in ``tool_selector``,
``ToolNode`` over the merged direct + MCP tool list in ``tool_executor``,
``{prev.field}`` substitution in ``workflow_advance``, etc.) land in M2.

The static ``interrupt_before=["tool_executor"]`` configuration (OQ-3
resolution in the proposal) is wired here. Callers feed a ``BaseCheckpointSaver``
to :func:`compile_graph` -- typically the
:class:`project.ai.agent.checkpoint.OpenSearchSaver` in production or a
``MemorySaver`` in tests (the type hint is the abstract base so M1-I2-07 can
swap in ``MemorySaver`` without ceremony).

Routing decisions (conditional edges):

* ``router`` -> ``workflow_step_planner`` when ``state.workflow_ctx`` is not
  None (workflow mode); ``safety_gate`` otherwise (single-step mode).
* ``safety_gate`` -> one of ``safety_single`` / ``safety_two_step`` /
  ``safety_disabled`` per ``state.safety_mode`` (M2-I2-01 wired the three
  real ``RunnableLambda`` branches from :mod:`project.ai.agent.safety`);
  each branch then converges back at ``tool_selector``.
* ``workflow_advance`` -> ``workflow_step_planner`` when there is another
  step (``step_idx < len(steps)``); ``END`` otherwise.

Linear edges: ``tool_selector -> tool_executor -> result_postprocessor ->
workflow_advance``. ``START -> router``.
"""
from __future__ import annotations

from typing import Any

from langchain_core.runnables import RunnableLambda
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from project.ai.agent.safety import safety_disabled, safety_single, safety_two_step
from project.ai.agent.state import AgentState, AuditEntry, WorkflowContext


# --- helpers ---------------------------------------------------------------

def _thread_id_from_state(state: AgentState) -> str:
    """Best-effort thread-id extraction for stub audit entries.

    The real graph reads ``thread_id`` from the LangGraph runtime config (via
    ``RunnableConfig``); the stubs don't take a config arg, so we fall back to
    the most recent ``RoutingAttempt`` (if any), else a sentinel. The point is
    that audit entries are traceable in M1-I2-07's end-to-end test, not that
    they reflect the production thread-id sourcing.
    """
    if state.routing_attempts:
        # RoutingAttempt has no thread_id field; use model_id as a
        # deterministic stand-in so the stub remains traceable.
        return state.routing_attempts[-1].model_id
    return "stub-no-thread"


def _stub_audit(
    node_name: str,
    state: AgentState,
    params: dict[str, Any] | None = None,
    result_summary: str = "stub",
) -> AuditEntry:
    """Build a deterministic AuditEntry for a stub node."""
    return AuditEntry(
        tool_name=f"{node_name}.stub",
        params=params or {},
        result_summary=result_summary,
        thread_id=_thread_id_from_state(state),
        user_decision_for_destructive_tools=None,
    )


# --- node stubs ------------------------------------------------------------

def _router(state: AgentState) -> dict[str, Any]:
    """No-op state mutation. Routing happens in the conditional edge."""
    return {"audit_trail": [_stub_audit("router", state)]}


def _workflow_step_planner(state: AgentState) -> dict[str, Any]:
    """Stub: record current step_idx for traceability."""
    step_idx = state.workflow_ctx.step_idx if state.workflow_ctx else 0
    return {
        "audit_trail": [
            _stub_audit(
                "workflow_step_planner",
                state,
                params={"step_idx": step_idx},
            )
        ]
    }


def _safety_gate(state: AgentState) -> dict[str, Any]:
    """Thin pass-through that records the chosen ``safety_mode``.

    Per M2-I2-01 resolved-for-you decision #4 (option i): the real safety
    work lives in the three downstream ``RunnableLambda`` branches
    (``safety_single`` / ``safety_two_step`` / ``safety_disabled``) wired
    via ``_route_from_safety_gate``. This node stays as a no-op state
    pass-through so the M1-I2-04 topology shape is preserved and the
    diff is auditable: M1's linear ``sg -> ts`` becomes ``sg -> one of
    three branches -> ts`` without ripping the M1 topology apart.

    The audit entry the M1 stub emitted is still emitted here so the
    M1-I2-07 topology tests keep passing without modification.
    """
    return {
        "audit_trail": [
            _stub_audit(
                "safety_gate",
                state,
                params={"mode": state.safety_mode},
            )
        ]
    }


def _tool_selector(state: AgentState) -> dict[str, Any]:
    """Stub: never selects a destructive tool, so pending_confirmation stays None.

    M2 will replace this body with
    ``model.with_structured_output(ToolSelection)`` and set
    ``pending_confirmation`` when the chosen tool is tagged destructive.
    """
    return {
        "pending_confirmation": None,
        "audit_trail": [_stub_audit("tool_selector", state)],
    }


def _tool_executor(state: AgentState) -> dict[str, Any]:
    """Stub: ``interrupt_before=["tool_executor"]`` pauses the graph before this.

    On resume, this stub just emits an audit entry. M2 replaces this with a
    ``ToolNode`` over the merged direct + MCP tool list.
    """
    return {"audit_trail": [_stub_audit("tool_executor", state)]}


def _result_postprocessor(state: AgentState) -> dict[str, Any]:
    """Stub: M2 will flatten ``opensearch:search`` / ``arkime:list_sessions``
    hits and derive navigation URLs here. M1 just emits an audit entry.
    """
    return {"audit_trail": [_stub_audit("result_postprocessor", state)]}


def _workflow_advance(state: AgentState) -> dict[str, Any]:
    """Stub: bump ``workflow_ctx.step_idx`` if in workflow mode.

    Defensive no-op when ``workflow_ctx`` is None -- ``workflow_advance``
    should only run after ``workflow_step_planner``, but the stub doesn't
    enforce this. M2 will apply ``{prev.field}`` substitution to the next
    step's params here.
    """
    if state.workflow_ctx is None:
        return {"audit_trail": [_stub_audit("workflow_advance", state)]}
    bumped = WorkflowContext(
        workflow_name=state.workflow_ctx.workflow_name,
        step_idx=state.workflow_ctx.step_idx + 1,
        steps=list(state.workflow_ctx.steps),
        prev_results=dict(state.workflow_ctx.prev_results),
    )
    return {
        "workflow_ctx": bumped,
        "audit_trail": [
            _stub_audit(
                "workflow_advance",
                state,
                params={"new_step_idx": bumped.step_idx},
            )
        ],
    }


# --- conditional edge routers ---------------------------------------------

def _route_from_router(state: AgentState) -> str:
    """Branch on workflow mode vs single-step mode."""
    if state.workflow_ctx is not None:
        return "workflow_step_planner"
    return "safety_gate"


def _route_from_safety_gate(state: AgentState) -> str:
    """Three-way branch on ``state.safety_mode`` (M2-I2-01).

    Routes to one of three downstream ``RunnableLambda`` nodes defined in
    :mod:`project.ai.agent.safety`:

    * ``"single"``    -> :func:`project.ai.agent.safety.safety_single`
    * ``"two_step"``  -> :func:`project.ai.agent.safety.safety_two_step`
    * ``"disabled"``  -> :func:`project.ai.agent.safety.safety_disabled`

    The branch names match the node names in the conditional-edge map
    below for readability — ``state.safety_mode`` is already typed as
    ``Literal["single", "two_step", "disabled"]`` so the three branches
    are exhaustive.
    """
    mode = state.safety_mode
    if mode == "disabled":
        return "safety_disabled"
    if mode == "two_step":
        return "safety_two_step"
    # "single" (default)
    return "safety_single"


def _route_from_workflow_advance(state: AgentState) -> str:
    """Loop back to ``workflow_step_planner`` or terminate at ``END``."""
    ctx = state.workflow_ctx
    if ctx is None:
        return END
    if ctx.step_idx < len(ctx.steps):
        return "workflow_step_planner"
    return END


# --- factory ---------------------------------------------------------------

def compile_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    """Build and compile the prop-langgraph-0513 StateGraph.

    Seven topology nodes from M1-I2-04 (``router``,
    ``workflow_step_planner``, ``safety_gate``, ``tool_selector``,
    ``tool_executor``, ``result_postprocessor``, ``workflow_advance``) plus
    three M2-I2-01 safety-mode branches (``safety_single``,
    ``safety_two_step``, ``safety_disabled``) wired downstream of
    ``safety_gate`` via a conditional edge keyed on ``state.safety_mode``
    — 10 nodes total. Conditional edges follow proposal P2.3 L274-L287.
    Static ``interrupt_before=["tool_executor"]`` so HITL approval is the
    default pause point for destructive-tool invocations.

    Parameters
    ----------
    checkpointer:
        Any :class:`langgraph.checkpoint.base.BaseCheckpointSaver`. In
        production this is :class:`project.ai.agent.checkpoint.OpenSearchSaver`;
        tests typically pass a ``MemorySaver``. The type hint is the abstract
        base so the factory stays decoupled from the concrete saver.

    Returns
    -------
    CompiledStateGraph
        Ready to ``.invoke(state, config={"configurable": {"thread_id": ...}})``
        or ``.stream(...)``. The caller owns invocation/streaming.
    """
    graph = StateGraph(AgentState)

    # nodes
    graph.add_node("router", RunnableLambda(_router))
    graph.add_node(
        "workflow_step_planner", RunnableLambda(_workflow_step_planner)
    )
    graph.add_node("safety_gate", RunnableLambda(_safety_gate))
    # Three safety-mode branches (M2-I2-01) — real LLM-call bodies for
    # ``single`` + ``two_step`` and a bypass for ``disabled``. Wired
    # downstream of ``safety_gate`` via the conditional edges below;
    # each converges back at ``tool_selector``.
    graph.add_node("safety_single", safety_single)
    graph.add_node("safety_two_step", safety_two_step)
    graph.add_node("safety_disabled", safety_disabled)
    graph.add_node("tool_selector", RunnableLambda(_tool_selector))
    graph.add_node("tool_executor", RunnableLambda(_tool_executor))
    graph.add_node(
        "result_postprocessor", RunnableLambda(_result_postprocessor)
    )
    graph.add_node("workflow_advance", RunnableLambda(_workflow_advance))

    # entry
    graph.add_edge(START, "router")

    # router -> workflow_step_planner | safety_gate
    graph.add_conditional_edges(
        "router",
        _route_from_router,
        {
            "workflow_step_planner": "workflow_step_planner",
            "safety_gate": "safety_gate",
        },
    )

    # workflow_step_planner -> safety_gate (workflow path still goes through
    # the safety gate before selecting a tool; only the *planning* of the next
    # step differs between workflow and single-step modes).
    graph.add_edge("workflow_step_planner", "safety_gate")

    # safety_gate -> one of three branches keyed on state.safety_mode
    # (M2-I2-01). Each branch flows on to tool_selector via the
    # unconditional edges below.
    graph.add_conditional_edges(
        "safety_gate",
        _route_from_safety_gate,
        {
            "safety_single": "safety_single",
            "safety_two_step": "safety_two_step",
            "safety_disabled": "safety_disabled",
        },
    )

    # All three safety branches converge at tool_selector.
    graph.add_edge("safety_single", "tool_selector")
    graph.add_edge("safety_two_step", "tool_selector")
    graph.add_edge("safety_disabled", "tool_selector")

    # linear segment through tool execution and postprocessing
    graph.add_edge("tool_selector", "tool_executor")
    graph.add_edge("tool_executor", "result_postprocessor")
    graph.add_edge("result_postprocessor", "workflow_advance")

    # workflow_advance -> loop (workflow_step_planner) | terminate (END)
    graph.add_conditional_edges(
        "workflow_advance",
        _route_from_workflow_advance,
        {"workflow_step_planner": "workflow_step_planner", END: END},
    )

    return graph.compile(
        checkpointer=checkpointer,
        interrupt_before=["tool_executor"],
    )
