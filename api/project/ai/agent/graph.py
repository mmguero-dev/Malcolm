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

import logging
import os
from typing import Any

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from project.ai.agent.destructive import detect_destructive
from project.ai.agent.safety import safety_disabled, safety_single, safety_two_step
from project.ai.agent.state import (
    AgentState,
    AuditEntry,
    InvestigationDelta,
    WorkflowContext,
)
from project.ai.agent.workflow_executor import (
    enforce_allowlist,
    execute_step,
    export_investigation,
)
from project.ai.llm.safety import ToolSelection


logger = logging.getLogger(__name__)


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


def _read_tool_selection_stash(state: AgentState) -> dict[str, Any] | None:
    """Walk ``state.messages`` newest-first for the most recent stash.

    Per M2-I2-01 convention: each safety_gate branch (``safety_single`` /
    ``safety_two_step``) pushes an :class:`AIMessage` whose
    ``additional_kwargs["tool_selection"]`` carries the serialised
    :class:`project.ai.llm.safety.ToolSelection`. ``safety_disabled``
    intentionally does NOT stash — see decision (b) in the M2-I2-01
    execution outcome — so the disabled-mode path falls back here.

    Walking newest-first means multiple safety-gate passes (workflow mode)
    will read the most recent decision rather than the oldest.

    Returns ``None`` when no stash is found.
    """
    for msg in reversed(state.messages):
        if (
            isinstance(msg, AIMessage)
            and isinstance(msg.additional_kwargs, dict)
            and "tool_selection" in msg.additional_kwargs
        ):
            stash = msg.additional_kwargs["tool_selection"]
            if isinstance(stash, dict):
                return stash
    return None


def _tool_selector(state: AgentState) -> dict[str, Any]:
    """Detect destructive tool selections and gate them via ``pending_confirmation``.

    Reads the most recent ``ToolSelection`` stash from
    ``state.messages[-1].additional_kwargs["tool_selection"]`` (set by the
    ``safety_single`` / ``safety_two_step`` branches in M2-I2-01). When a
    stash is present and its tool name matches a ``destructive: true``
    entry in the tool manifest, sets ``state.pending_confirmation`` so the
    static ``interrupt_before=["tool_executor"]`` (M1-I2-04) pauses the
    graph for HITL approval.

    Fallback path: ``safety_disabled`` deliberately does not stash a
    selection (M2-I2-01 decision b). When no stash is found, this node
    logs a warning and emits a minimal placeholder ``ToolSelection`` so
    downstream nodes see a consistent shape. The full disabled-mode LLM
    call belongs to a follow-up issue — see TODO below.

    Audit-trail tag changes from M1's ``tool_selector.stub`` to plain
    ``tool_selector`` (real body now). The M1-I2-07 topology tests track
    this rename via their ``_SINGLE_STEP_*`` audit-name constants.
    """
    thread_id = _thread_id_from_state(state)
    stash = _read_tool_selection_stash(state)

    if stash is None:
        # TODO(future): perform a tool-selection LLM call here for the
        # safety_disabled path (legacy reference: llm/safety.py SafetyGate
        # ._acomb_disabled at L52-L62). Out of scope for M2-I2-02; spec is
        # "manifest amendment + tool_selector detection" only.
        logger.warning(
            "tool_selector: no ToolSelection stash in state.messages; "
            "downstream nodes will see an empty selection. This typically "
            "indicates the safety_disabled path was taken without a "
            "follow-up LLM call wired in."
        )
        tool_name = "unknown"
        params: dict[str, Any] = {}
    else:
        tool_name = str(stash.get("tool", "unknown"))
        raw_params = stash.get("params")
        params = dict(raw_params) if isinstance(raw_params, dict) else {}

    # M2-I2-08: enforce the workflow step's ``tools=[...]`` allowlist
    # before destructive detection. ``enforce_allowlist`` is a no-op when
    # ``workflow_ctx`` is None (single-step mode) or no allowlist is
    # stashed; in workflow mode it replaces an out-of-allowlist
    # ``ToolSelection`` with ``tool="unknown"`` carrying a rejection
    # reason on ``params["reason"]``. Closes the M2-I2-05 hand-off.
    selection = ToolSelection(safe=True, tool=tool_name, params=params)
    enforced = enforce_allowlist(selection, state)
    tool_name = enforced.tool
    params = dict(enforced.params or {})

    pending = detect_destructive(tool_name, params, state)

    update: dict[str, Any] = {
        "audit_trail": [
            AuditEntry(
                tool_name="tool_selector",
                params={
                    "selected_tool": tool_name,
                    "destructive": pending is not None,
                },
                result_summary=(
                    f"tool_selector -> tool={tool_name}"
                    + ("; pending_confirmation=set" if pending is not None else "")
                ),
                thread_id=thread_id,
                user_decision_for_destructive_tools=None,
            )
        ],
    }
    if pending is not None:
        update["pending_confirmation"] = pending
    return update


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
    """Bump ``workflow_ctx.step_idx`` and trigger the investigation export
    on the terminal pass (M2-I2-06).

    Defensive no-op when ``workflow_ctx`` is ``None`` -- ``workflow_advance``
    should only run after ``workflow_step_planner``, but the stub didn't
    enforce this and neither do we. In the ``workflow_ctx is None`` branch
    we still emit the markdown projection because that path is also a
    workflow-terminal route (``_route_from_workflow_advance`` returns
    ``END``).

    Termination detection mirrors :func:`_route_from_workflow_advance`:
    the run is terminating when ``workflow_ctx`` is ``None`` OR when the
    post-bump ``step_idx`` is past the end of the steps list. On the
    terminal pass we call :func:`project.ai.agent.workflow_executor.export_investigation`
    with ``MALCOLM_INVESTIGATIONS_DIR`` (empty disables) and write the
    resulting filepath back via the :class:`InvestigationDelta` reducer
    so ``state.investigation.metadata["investigation_file"]`` reflects
    the on-disk drop.
    """
    export_dir = os.environ.get("MALCOLM_INVESTIGATIONS_DIR", "")

    if state.workflow_ctx is None:
        # Single-step / END-of-workflow path: also terminal — fire the
        # projection.
        update: dict[str, Any] = {
            "audit_trail": [_stub_audit("workflow_advance", state)]
        }
        filepath = export_investigation(state, export_dir)
        if filepath is not None:
            update["investigation"] = InvestigationDelta(
                metadata={"investigation_file": filepath}
            )
        return update

    bumped = WorkflowContext(
        workflow_name=state.workflow_ctx.workflow_name,
        step_idx=state.workflow_ctx.step_idx + 1,
        steps=list(state.workflow_ctx.steps),
        prev_results=dict(state.workflow_ctx.prev_results),
    )
    update = {
        "workflow_ctx": bumped,
        "audit_trail": [
            _stub_audit(
                "workflow_advance",
                state,
                params={"new_step_idx": bumped.step_idx},
            )
        ],
    }

    # Termination branch: the post-bump step_idx has run off the end of
    # the steps list — _route_from_workflow_advance will route to END.
    # Fire the markdown projection exactly once per investigation.
    if bumped.step_idx >= len(bumped.steps):
        filepath = export_investigation(state, export_dir)
        if filepath is not None:
            update["investigation"] = InvestigationDelta(
                metadata={"investigation_file": filepath}
            )

    return update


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
        "workflow_step_planner", RunnableLambda(execute_step)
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
