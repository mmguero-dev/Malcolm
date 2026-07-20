"""End-to-end topology tests for ``project.ai.agent.graph`` (M1-I2-07).

These tests are the **iteration acceptance gate** for M1-I2. They exercise
``compile_graph()`` with an in-memory ``MemorySaver`` (the production
``OpenSearchSaver`` has its own tests in M1-I2-03 and the topology test must
not depend on infra), walking the compiled graph through both router
branches and asserting on:

* ``audit_trail`` accumulation via the ``_audit_reducer`` wired in M1-I1-06.
* The static ``interrupt_before=["tool_executor"]`` actually pauses the
  graph at ``tool_executor``.
* Resume semantics work both via ``invoke(None, ...)`` and via the explicit
  ``Command(resume=...)`` API.
* The workflow loop terminates once ``step_idx >= len(steps)``.

Mock model
----------
The spec calls for a ``RunnableLambda`` mock model returning a fixed
``ToolSelection``. The M1 stub ``tool_selector`` does **not** actually
invoke any LLM (M2 wires ``model.with_structured_output(ToolSelection)``),
so the mock here is plumbing-only: we construct it and pass it through
``config["configurable"]["model"]`` to validate the config plumbing, even
though no stub will consume it. We use a dict-shaped ``ToolSelection``
(``{"safe": True, "tool": "opensearch:search", "params": {}}``) to stay
hermetic — importing the real ``project.ai.llm.safety.ToolSelection`` would
pull Flask deps under the conftest stub.

No ``pytest.mark.opensearch`` marker — these tests touch no infra.
"""
from __future__ import annotations

import asyncio
import os
import sys

import pytest

# Make the ``project.ai.*`` package importable when pytest is invoked from
# the repository root or from inside ``api/``. The tests directory lives at
# ``api/project/ai/tests`` so walk three levels up to reach ``api/``.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

# Skip the whole module if langgraph isn't installed in the active env (it
# is required by the test, but the conftest stub keeps the project package
# importable). The module-level skip keeps collection clean elsewhere.
pytest.importorskip("langgraph")

from langchain_core.runnables import RunnableLambda  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402
from langgraph.types import Command  # noqa: E402

from project.ai.agent.graph import compile_graph  # noqa: E402
from project.ai.agent.state import AgentState, WorkflowContext  # noqa: E402


# --- helpers ---------------------------------------------------------------

# Fixed ToolSelection-shaped payload the M2 tool_selector will eventually
# expect from the model. M1 stubs do not invoke it; it's wired for plumbing
# validation only (see module docstring).
_FIXED_TOOL_SELECTION = {
    "safe": True,
    "tool": "opensearch:search",
    "params": {},
}


def _mock_model() -> RunnableLambda:
    """RunnableLambda that returns a fixed ToolSelection regardless of input."""
    return RunnableLambda(lambda _input: dict(_FIXED_TOOL_SELECTION))


def _config(thread_id: str) -> dict:
    """Build a per-test config dict carrying thread_id + the mock model."""
    return {
        "configurable": {
            "thread_id": thread_id,
            "model": _mock_model(),
        }
    }


def _tool_names(audit_trail) -> list[str]:
    """Extract the ``tool_name`` field from each AuditEntry in order."""
    return [entry.tool_name for entry in audit_trail]


# Expected audit sequences per the M1-I2-04 wiring (binding), updated for
# M2-I2-01 which inserts a real ``safety_single`` (default mode)
# RunnableLambda between ``safety_gate.stub`` and ``tool_selector.stub``.
# The new entry is the audit emitted by ``safety_single`` itself
# (tool_name="safety_single", per safety.py's _safety_single_impl); the
# rest of the M1 stub trail is unchanged.
_SINGLE_STEP_PRE_INTERRUPT = [
    "router.stub",
    "safety_gate.stub",
    "safety_single",
    "tool_selector",
]
_SINGLE_STEP_FULL = [
    "router.stub",
    "safety_gate.stub",
    "safety_single",
    "tool_selector",
    "tool_executor",
    "result_postprocessor.stub",
    "workflow_advance",
]
_WORKFLOW_PRE_INTERRUPT = [
    "router.stub",
    "workflow_step_planner",
    "safety_gate.stub",
    "safety_single",
    "tool_selector",
]
_WORKFLOW_FULL_ONE_STEP = [
    "router.stub",
    "workflow_step_planner",
    "safety_gate.stub",
    "safety_single",
    "tool_selector",
    "tool_executor",
    "result_postprocessor.stub",
    "workflow_advance",
]


# --- single-step path ------------------------------------------------------

def test_single_step_run_pauses_at_tool_executor():
    """No workflow_ctx: router -> safety_gate -> tool_selector -> [interrupt]."""
    graph = compile_graph(MemorySaver())
    cfg = _config("test-single-pause")

    initial = AgentState()
    asyncio.run(graph.ainvoke(initial, config=cfg))

    snapshot = graph.get_state(cfg)
    # The graph is paused before tool_executor.
    assert snapshot.next == ("tool_executor",), (
        f"expected next=('tool_executor',), got {snapshot.next!r}"
    )
    # Audit trail accumulated exactly the three pre-interrupt stub entries.
    assert (
        _tool_names(snapshot.values["audit_trail"]) == _SINGLE_STEP_PRE_INTERRUPT
    )


def test_single_step_resume_completes_through_workflow_advance():
    """After interrupt, invoke(None, ...) resumes and runs through to END.

    Single-step path has 6 entries (no workflow_step_planner).
    """
    graph = compile_graph(MemorySaver())
    cfg = _config("test-single-resume")

    asyncio.run(graph.ainvoke(AgentState(), config=cfg))
    # Confirm we paused.
    paused = graph.get_state(cfg)
    assert paused.next == ("tool_executor",)

    # Resume by re-invoking with None.
    asyncio.run(graph.ainvoke(None, config=cfg))

    final = graph.get_state(cfg)
    assert final.next == ()  # terminated at END
    assert _tool_names(final.values["audit_trail"]) == _SINGLE_STEP_FULL


# --- workflow-mode path ----------------------------------------------------

def _wf_ctx(num_steps: int = 1) -> WorkflowContext:
    return WorkflowContext(
        workflow_name="test",
        step_idx=0,
        steps=[{"tool": "opensearch:search"} for _ in range(num_steps)],
        prev_results={},
    )


def test_workflow_mode_run_routes_through_workflow_step_planner():
    """workflow_ctx set: router -> workflow_step_planner -> safety_gate -> ..."""
    graph = compile_graph(MemorySaver())
    cfg = _config("test-wf-route")

    initial = AgentState(workflow_ctx=_wf_ctx(1))
    asyncio.run(graph.ainvoke(initial, config=cfg))

    snapshot = graph.get_state(cfg)
    assert snapshot.next == ("tool_executor",)
    names = _tool_names(snapshot.values["audit_trail"])
    assert names == _WORKFLOW_PRE_INTERRUPT
    # The workflow planner ran before the safety gate (binding M1-I2-04 edge).
    assert names.index("workflow_step_planner") < names.index("safety_gate.stub")


def test_workflow_mode_resume_completes_full_chain():
    """Workflow with 1 step: resume completes; full 7-entry trail; step_idx 0->1."""
    graph = compile_graph(MemorySaver())
    cfg = _config("test-wf-full")

    initial = AgentState(workflow_ctx=_wf_ctx(1))
    asyncio.run(graph.ainvoke(initial, config=cfg))
    asyncio.run(graph.ainvoke(None, config=cfg))

    final = graph.get_state(cfg)
    assert final.next == ()  # terminated; no loop because step_idx == len(steps)
    assert _tool_names(final.values["audit_trail"]) == _WORKFLOW_FULL_ONE_STEP
    # workflow_advance bumped step_idx from 0 to 1.
    assert final.values["workflow_ctx"].step_idx == 1


# --- resume mechanisms -----------------------------------------------------

def test_resume_via_Command_works():
    """Command(resume=...) is a valid resume mechanism in LangGraph 0.3.x."""
    graph = compile_graph(MemorySaver())
    cfg = _config("test-cmd-resume")

    asyncio.run(graph.ainvoke(AgentState(), config=cfg))
    assert graph.get_state(cfg).next == ("tool_executor",)

    # Resume via Command(resume=...).
    asyncio.run(graph.ainvoke(Command(resume={"approved": True}), config=cfg))

    final = graph.get_state(cfg)
    assert final.next == ()
    assert _tool_names(final.values["audit_trail"]) == _SINGLE_STEP_FULL


# --- reducer accumulation guarantee ---------------------------------------

def test_audit_trail_reducer_appends_not_overwrites():
    """audit_trail is monotonically growing across node invocations.

    Captures the trail length at the interrupt point, resumes, captures
    again, and asserts every pre-interrupt entry is preserved verbatim in
    the post-resume trail (proves the M1-I1-06 reducer wiring still holds
    across the checkpoint boundary).
    """
    graph = compile_graph(MemorySaver())
    cfg = _config("test-reducer")

    asyncio.run(graph.ainvoke(AgentState(), config=cfg))
    pre = list(graph.get_state(cfg).values["audit_trail"])
    pre_names = _tool_names(pre)

    asyncio.run(graph.ainvoke(None, config=cfg))
    post = list(graph.get_state(cfg).values["audit_trail"])
    post_names = _tool_names(post)

    # Monotonic growth.
    assert len(post) > len(pre)
    # Every pre-interrupt entry preserved in order at the start of the trail.
    assert post_names[: len(pre_names)] == pre_names
    # And the full sequence matches the single-step expectation.
    assert post_names == _SINGLE_STEP_FULL


# --- workflow loop termination --------------------------------------------

def test_workflow_loop_terminates_after_all_steps():
    """2-step workflow: workflow_step_planner runs twice; run terminates."""
    graph = compile_graph(MemorySaver())
    cfg = _config("test-wf-loop")

    initial = AgentState(workflow_ctx=_wf_ctx(2))

    # Step 1: pause at tool_executor.
    asyncio.run(graph.ainvoke(initial, config=cfg))
    assert graph.get_state(cfg).next == ("tool_executor",)

    # Resume: workflow_advance bumps step_idx 0 -> 1; loop back to
    # workflow_step_planner; pause again at tool_executor for step 2.
    asyncio.run(graph.ainvoke(None, config=cfg))
    mid = graph.get_state(cfg)
    assert mid.next == ("tool_executor",), (
        f"expected second pause at tool_executor, got next={mid.next!r}"
    )
    mid_names = _tool_names(mid.values["audit_trail"])
    # workflow_step_planner has run exactly twice by the second pause.
    assert mid_names.count("workflow_step_planner") == 2
    assert mid.values["workflow_ctx"].step_idx == 1

    # Resume the second iteration through to END.
    asyncio.run(graph.ainvoke(None, config=cfg))
    final = graph.get_state(cfg)
    assert final.next == ()  # terminated
    final_names = _tool_names(final.values["audit_trail"])
    # Exactly two workflow_step_planner invocations across the whole run.
    assert final_names.count("workflow_step_planner") == 2
    # step_idx advanced past the end of the steps list.
    assert final.values["workflow_ctx"].step_idx == 2
    # No further workflow_step_planner re-entry after the loop exit.
    assert final_names[-1] == "workflow_advance"


# --- tool_executor audit-write invariant (M3-I1-01 R1 rec #6) -------------

def test_tool_executor_audit_invariant_skip_path():
    """``_tool_executor`` contributes exactly ONE audit entry per dispatch.

    M3-I1-01 R1 rec #6 (fixture-level invariant): whichever audit-write
    path runs in ``_tool_executor`` (real-tool dispatch via the audit
    wrapper, or the graceful-no-op when there's no stash / unknown /
    registry-miss), ``state.audit_trail`` must grow by exactly 1 across
    the node — no double-write, no missed write.

    In this mock-driven topology test the safety branches don't stash a
    ToolSelection (the mock model is plumbing-only per the module
    docstring), so the executor takes the graceful-no-op "no stash"
    branch and emits a single AuditEntry tagged ``"tool_executor"`` with
    ``result_summary='{"outcome":"skipped","reason":...}'``.
    """
    import json as _json

    graph = compile_graph(MemorySaver())
    cfg = _config("test-tool-executor-invariant")

    # Run to the interrupt before tool_executor.
    asyncio.run(graph.ainvoke(AgentState(), config=cfg))
    pre = list(graph.get_state(cfg).values["audit_trail"])
    pre_len = len(pre)

    # Resume — tool_executor + result_postprocessor.stub + workflow_advance
    # all run on the resume side. Total trail growth across the resume is +3.
    asyncio.run(graph.ainvoke(None, config=cfg))
    post = list(graph.get_state(cfg).values["audit_trail"])

    # Find the tool_executor entry (must be exactly 1 — no double-write).
    executor_indices = [
        i for i, e in enumerate(post) if e.tool_name == "tool_executor"
    ]
    assert len(executor_indices) == 1, (
        f"expected exactly one 'tool_executor' audit entry, got "
        f"{len(executor_indices)} (full trail: {_tool_names(post)})"
    )
    executor_entry = post[executor_indices[0]]

    # The new entry sits at position pre_len (first post-resume entry).
    assert executor_indices[0] == pre_len, (
        f"expected tool_executor at index {pre_len} (right after the "
        f"interrupt), got index {executor_indices[0]}"
    )

    # result_summary is JSON-decodable and reports outcome=skipped.
    summary = _json.loads(executor_entry.result_summary)
    assert summary["outcome"] == "skipped", (
        f"expected outcome=skipped, got {summary!r}"
    )
    assert "reason" in summary and isinstance(summary["reason"], str), (
        f"expected a 'reason' string in result_summary, got {summary!r}"
    )
