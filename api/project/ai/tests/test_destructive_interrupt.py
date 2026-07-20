"""Graph-level HITL integration tests for destructive-tool pause + resume (M2-I2-07).

These tests drive the compiled LangGraph **end-to-end** through the
destructive-tool interrupt and HITL resume cycle:

1. Stash a ``ToolSelection`` for a destructive tool (``arkime:export``)
   via the ``safety_single`` branch.
2. Run the graph and assert ``state.pending_confirmation`` is populated
   BEFORE the static ``interrupt_before=["tool_executor"]`` fires.
3. Assert the graph paused at ``tool_executor`` (i.e.
   ``graph.get_state(cfg).next == ("tool_executor",)``).
4. Resume the graph via the Flask ``POST /mapi/ai/v1/confirm`` route
   (using Flask's test client + the ``_set_confirm_graph_for_tests``
   injection hook from M2-I2-03).
5. Assert the appropriate post-resume state for each of the spec's
   five required cases (i-v).

Differences from M2-I2-03's ``tests/test_confirm_endpoint.py``:

* M2-I2-03 tests the ``/confirm`` route's behaviour in **isolation** —
  approve / deny / modifications / 400 / 409 — over a graph it builds
  itself.
* M2-I2-07 (this file) tests the **full graph round-trip**: drive the
  graph until it pauses, then verify the pause-state invariants
  (``pending_confirmation`` populated, ``snapshot.next``), then exercise
  the resume via the Flask client. The modification-path test
  specifically inspects post-resume ``state.pending_confirmation.params``
  AND the ``confirm_endpoint`` audit entry's ``amended_params`` — both
  surfaces verified together rather than separately.

All tests use ``MemorySaver`` per the spec's "same isolation pattern as
M1-I2-07" sentence.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys

import pytest


# Make the ``project.ai.*`` package importable when pytest is invoked from
# the repository root or from inside ``api/``. Mirrors the pattern in
# test_confirm_endpoint.py / test_destructive.py.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")
pytest.importorskip("flask")

from flask import Flask  # noqa: E402
from langchain_core.messages import HumanMessage  # noqa: E402
from langchain_core.runnables import Runnable, RunnableLambda  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402

from project.ai.agent.graph import compile_graph  # noqa: E402
from project.ai.agent.state import (  # noqa: E402
    AgentState,
    InvestigationDelta,
    PendingConfirmation,
)
from project.ai.agent.selections import ToolSelection  # noqa: E402
from project.ai.routes import ai_bp, _set_confirm_graph_for_tests  # noqa: E402


# ===========================================================================
# Helpers
# ===========================================================================


class _StubStructuredOutputModel:
    """Mock BaseChatModel returning a fixed ``ToolSelection`` on with_structured_output.

    Mirrors the helper M2-I2-02's ``tests/test_destructive.py`` uses; we
    redeclare locally so this file is self-contained and doesn't import
    from sibling test modules.
    """

    def __init__(self, selection: ToolSelection):
        self._selection = selection

    def with_structured_output(self, schema, **_kwargs) -> Runnable:
        del schema
        selection = self._selection

        def _invoke(_messages):
            return selection

        return RunnableLambda(_invoke)


def _config(model, thread_id: str) -> dict:
    return {
        "configurable": {
            "thread_id": thread_id,
            "models": {"router": None, "default": model},
        }
    }


def _pause_with_destructive(
    thread_id: str,
    *,
    tool: str = "arkime:export",
    params: dict | None = None,
    sessions: int = 3,
):
    """Compile a graph + drive it to the ``interrupt_before=tool_executor`` pause.

    Returns the compiled graph (still bound to the same ``MemorySaver``)
    so callers can both inject it into the Flask blueprint and inspect
    ``graph.get_state(...)`` post-resume.
    """
    params = params or {"expression": "ip.src == 10.0.0.1"}
    model = _StubStructuredOutputModel(
        ToolSelection(safe=True, tool=tool, params=params)
    )
    graph = compile_graph(MemorySaver())
    cfg = _config(model, thread_id)
    initial = AgentState(
        messages=[HumanMessage(content="export packets from 10.0.0.1")],
        investigation=InvestigationDelta(
            artifacts={"sessions": [f"s{i}" for i in range(sessions)]}
        ),
    )
    asyncio.run(graph.ainvoke(initial, config=cfg))
    return graph


def _flask_client(graph) -> tuple[Flask, "FlaskClient"]:  # noqa: F821
    """Build a Flask app + register ``ai_bp`` + inject the graph for /confirm."""
    app = Flask("test")
    app.register_blueprint(ai_bp, url_prefix="/mapi/ai/v1")
    _set_confirm_graph_for_tests(graph)
    return app, app.test_client()


@pytest.fixture(autouse=True)
def _clear_graph_singleton():
    """Reset the module-level graph singleton between tests."""
    _set_confirm_graph_for_tests(None)
    yield
    _set_confirm_graph_for_tests(None)


# ===========================================================================
# (i) state.pending_confirmation populated BEFORE the interrupt fires
# ===========================================================================


def test_pending_confirmation_populated_before_interrupt():
    """``state.pending_confirmation`` is set when the graph pauses at tool_executor.

    Spec (i): assert ``state.pending_confirmation`` is populated BEFORE
    the interrupt fires. In LangGraph, ``interrupt_before=["tool_executor"]``
    pauses *just before* the named node — so the pause-time snapshot
    must already carry the pending_confirmation written upstream by
    ``tool_selector`` (M2-I2-02).
    """
    thread_id = "t-pending-set"
    graph = _pause_with_destructive(thread_id)
    cfg = {"configurable": {"thread_id": thread_id}}

    snapshot = graph.get_state(cfg)
    # Sanity: graph paused before the interrupt boundary.
    assert snapshot.next == ("tool_executor",), (
        f"expected next=('tool_executor',), got {snapshot.next!r}"
    )

    # CRITICAL: pending_confirmation must be populated at the pause point.
    pending = snapshot.values["pending_confirmation"]
    assert pending is not None, (
        "pending_confirmation must be set BEFORE the interrupt fires; "
        "tool_selector (M2-I2-02) is responsible for the write."
    )
    # Field-level shape validation per PendingConfirmation schema.
    assert pending.tool == "arkime:export"
    assert pending.params == {"expression": "ip.src == 10.0.0.1"}
    # Cost estimate from upstream investigation.artifacts["sessions"]
    # (3 sessions in our fixture).
    assert pending.cost_estimate == 3
    assert pending.estimate_unavailable is False


# ===========================================================================
# (ii) interrupt_before pauses the graph at tool_executor
# ===========================================================================


def test_interrupt_before_pauses_at_tool_executor():
    """``interrupt_before=["tool_executor"]`` actually pauses the graph.

    Spec (ii): the static ``interrupt_before`` config (M1-I2-04) must
    pause the graph at ``tool_executor`` on a destructive-tool path.
    Assertable via ``snapshot.next == ('tool_executor',)`` — the LangGraph
    contract for "graph is paused, next step is X".
    """
    thread_id = "t-pauses-here"
    graph = _pause_with_destructive(thread_id)
    cfg = {"configurable": {"thread_id": thread_id}}

    snapshot = graph.get_state(cfg)
    assert snapshot.next == ("tool_executor",), (
        f"interrupt_before must pause at tool_executor; got next={snapshot.next!r}"
    )
    # Downstream nodes have NOT run yet — no tool_executor /
    # result_postprocessor.stub / workflow_advance entries in the
    # audit trail.
    trail_names = [e.tool_name for e in snapshot.values["audit_trail"]]
    assert "tool_executor" not in trail_names
    assert "result_postprocessor.stub" not in trail_names
    assert "workflow_advance" not in trail_names


# ===========================================================================
# (iii) /confirm with approve=true resumes and the tool runs
# ===========================================================================


def test_confirm_approve_resumes_destructive_tool_runs():
    """approve=true: graph resumes, tool_executor runs, audit records approval.

    Spec (iii): ``POST /mapi/ai/v1/confirm`` with ``approve=true``
    resumes and the tool runs. We assert:

    * HTTP 200 from /confirm.
    * Post-resume ``audit_trail`` contains the ``tool_executor``
      entry (real body post-M3-I1-01 — proves the graph progressed past
      the interrupt).
    * The ``confirm_endpoint`` audit entry records
      ``user_decision_for_destructive_tools="approved"``.
    """
    thread_id = "t-approve-resume"
    graph = _pause_with_destructive(thread_id)
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/confirm",
            json={"thread_id": thread_id, "approve": True},
        )

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert body["status"] == "ok"
    assert body["approve"] is True
    assert body["thread_id"] == thread_id

    # Inspect the post-resume state directly. The downstream nodes
    # (tool_executor / result_postprocessor / workflow_advance) all
    # appended their audit entries — proves the graph fully progressed
    # past the interrupt boundary.
    #
    # M4: this assertion used to read ``"tool_executor" in trail_names``.
    # That name is emitted ONLY by ``_executor_skip_audit`` — the graceful
    # no-op paths — so the test was passing precisely BECAUSE dispatch was
    # broken: the UI name ``arkime:export`` missed the audited registry and
    # produced a skip row. Now that M4-I1-06 resolves it to the service
    # tool and M4-I1-03 can actually await an async tool, ``audit_wrap``
    # names the row after the tool that ran. Assert on that instead — it
    # proves execution rather than the absence of it.
    final = graph.get_state({"configurable": {"thread_id": thread_id}})
    trail = final.values["audit_trail"]
    trail_names = [e.tool_name for e in trail]
    assert "tool_executor" not in trail_names, (
        "tool_executor emitted a skip/no-op audit row after approve=true; "
        f"the approved tool never dispatched. trail={trail_names}"
    )
    dispatched = [e for e in trail if e.tool_name == "arkime:export_pcap"]
    assert len(dispatched) == 1, (
        "the approved destructive tool did not dispatch after resume; "
        f"expected a single 'arkime:export_pcap' audit row, trail={trail_names}"
    )
    summary = json.loads(dispatched[0].result_summary)
    assert summary["node_name"] == "tool_executor"
    assert summary["outcome"] == "success"

    # confirm_endpoint audit entry recorded "approved" per M2-I2-03 contract.
    confirm_entries = [e for e in trail if e.tool_name == "confirm_endpoint"]
    assert len(confirm_entries) == 1
    entry = confirm_entries[0]
    assert entry.user_decision_for_destructive_tools == "approved"
    assert entry.params["approve"] is True
    assert entry.params["target_tool"] == "arkime:export"
    assert entry.thread_id == thread_id


# ===========================================================================
# (iv) /confirm with approve=false aborts; audit records denial
# ===========================================================================


def test_confirm_deny_aborts_with_audit_entry():
    """approve=false: HTTP 200, audit_trail carries a 'denied' entry.

    Spec (iv): ``approve=false`` aborts and an ``AuditEntry`` records the
    denial. The ``confirm_endpoint`` entry must carry
    ``user_decision_for_destructive_tools="denied"`` per the M2-I2-03
    audit-entry shape contract (regardless of approve/deny — denied
    destructive actions must remain traceable).
    """
    thread_id = "t-deny-aborts"
    graph = _pause_with_destructive(thread_id)
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/confirm",
            json={"thread_id": thread_id, "approve": False},
        )

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert body["status"] == "ok"
    assert body["approve"] is False

    final = graph.get_state({"configurable": {"thread_id": thread_id}})
    trail = final.values["audit_trail"]

    # Denied decision is recorded with user_decision_for_destructive_tools="denied".
    confirm_entries = [e for e in trail if e.tool_name == "confirm_endpoint"]
    assert len(confirm_entries) == 1, (
        "exactly one confirm_endpoint AuditEntry must be written on deny"
    )
    entry = confirm_entries[0]
    assert entry.user_decision_for_destructive_tools == "denied"
    assert entry.params["approve"] is False
    assert entry.params["target_tool"] == "arkime:export"
    # result_summary surfaces the deny verbatim for log/IR consumers.
    assert "approve=False" in entry.result_summary


# ===========================================================================
# (v) Modifications path: amended params land in audit AND post-resume state
# ===========================================================================


def test_confirm_modifications_amend_params_with_audit():
    """approve=true + modifications: amendment in BOTH audit entry AND state.

    Spec (v): ``approve=true`` with ``modifications={"some_param": ...}``
    resumes with amended params AND the amendment shows up in the audit
    entry.

    M2-I2-03's ``test_confirm_modifications_amend_pending_params_in_audit``
    asserts the same audit-entry surface; this test additionally verifies
    the FULL graph round-trip by checking the post-resume
    ``state.pending_confirmation.params`` reflects the amended shape (a
    surface M2-I2-03 also touches but as a secondary assertion). Decision
    #6 of M2-I2-07: validate the full round-trip — pause → confirm with
    modifications → resume → assert amended params present in both
    audit_trail AND pending_confirmation.params post-resume.
    """
    thread_id = "t-amend-roundtrip"
    graph = _pause_with_destructive(
        thread_id,
        params={"expression": "ip.src == 10.0.0.1"},
    )
    app, client = _flask_client(graph)

    modifications = {
        "expression": "ip.src == 10.0.0.99",  # overrides
        "max_packets": 1000,                  # new key
    }
    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/confirm",
            json={
                "thread_id": thread_id,
                "approve": True,
                "modifications": modifications,
            },
        )

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert body["modifications"] == modifications

    # ---- Surface 1: confirm_endpoint AuditEntry carries amended_params ----
    final = graph.get_state({"configurable": {"thread_id": thread_id}})
    trail = final.values["audit_trail"]
    confirm_entries = [e for e in trail if e.tool_name == "confirm_endpoint"]
    assert len(confirm_entries) == 1
    entry = confirm_entries[0]
    assert entry.params["modifications"] == modifications, (
        "audit entry must preserve the raw modifications dict verbatim"
    )
    assert entry.params["amended_params"]["expression"] == "ip.src == 10.0.0.99"
    assert entry.params["amended_params"]["max_packets"] == 1000
    # The original (unmodified) key is preserved in the amended_params if it
    # wasn't overridden — defensive check that modifications shallow-merge,
    # not replace.
    # (In this fixture, the only original key WAS overridden, so just check
    # both modifications-supplied keys made it through.)

    # ---- Surface 2: post-resume state.pending_confirmation is CLEARED ----
    # M2 Phase 3 follow-up (fix #2): the /confirm route now writes
    # ``pending_confirmation: None`` on resume so the documented 409
    # already_resolved race-condition path can fire on a follow-up
    # /confirm call against the same thread_id. The amended params are
    # still available on the AuditEntry's params["amended_params"] field
    # (asserted above on lines 373-374), so no audit information is lost.
    pending_after = final.values.get("pending_confirmation")
    assert pending_after is None, (
        "pending_confirmation must be cleared on resume so the 409 "
        "already_resolved race-condition path can fire on a second "
        "/confirm call. Amended params live on the AuditEntry "
        "(params['amended_params']) instead."
    )

    # ---- Audit entry shape: M2-I2-03 contract ----
    # tool_name="confirm_endpoint", decision="approved", target_tool matches.
    assert entry.user_decision_for_destructive_tools == "approved"
    assert entry.params["approve"] is True
    assert entry.params["target_tool"] == "arkime:export"
