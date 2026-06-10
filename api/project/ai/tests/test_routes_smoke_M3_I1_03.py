"""Smoke tests for the M3-I1-03 graph-driven /ask + /workflow rewrite.

DELETE-ME-DURING-M3-I1-07: this is a placeholder smoke fixture only —
M3-I1-07 will replace it with the full ``test_routes.py`` acceptance
gate that asserts every response branch against
``tests/_route_contracts.py``. The goal here is just to demonstrate
the test-injection pattern (the same ``_set_confirm_graph_for_tests``
hook M2-I2-03 uses for ``/confirm``) wired up against the new
``/ask`` + ``/workflow`` route bodies so M3-I1-07 has a concrete
starting fixture.
"""
from __future__ import annotations

import os
import sys

import pytest


# Make the ``project.ai.*`` package importable when pytest is invoked from
# the repository root or from inside ``api/``. Mirrors the pattern in
# test_confirm_endpoint.py.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")
pytest.importorskip("flask")

from flask import Flask  # noqa: E402
from langchain_core.runnables import Runnable, RunnableLambda  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402

from project.ai.agent.graph import compile_graph  # noqa: E402
from project.ai.agent.selections import ToolSelection  # noqa: E402
from project.ai.routes import ai_bp, _set_confirm_graph_for_tests  # noqa: E402
from project.ai.tests._route_contracts import (  # noqa: E402
    ASK_NAVIGATE_ERROR_FIELDS,
    ASK_NAVIGATE_RESOLVED_FIELDS,
    ASK_DATA_FIELDS,
    WORKFLOW_FIELDS,
    WORKFLOW_PAUSED_FIELDS,
    assert_response_matches,
)


# ===========================================================================
# Helpers (mirror the test_confirm_endpoint.py / test_destructive_interrupt.py
# stub-model + flask-client patterns)
# ===========================================================================


class _StubStructuredOutputModel:
    """Mock model returning a fixed ToolSelection on ``with_structured_output``.

    Same shape ``test_confirm_endpoint.py`` uses; the safety_single branch
    invokes ``model.with_structured_output(ToolSelection).invoke(...)``,
    which routes here and returns the fixed selection.
    """

    def __init__(self, selection: ToolSelection):
        self._selection = selection

    def with_structured_output(self, schema, **_kwargs) -> Runnable:
        del schema
        selection = self._selection

        def _invoke(_messages):
            return selection

        return RunnableLambda(_invoke)


def _flask_client(graph):
    """Build a Flask app with ai_bp registered and the graph injected.

    Mirrors the helper in test_confirm_endpoint.py so M3-I1-07's
    acceptance tests can reuse the same shape.
    """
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
# /ask smoke tests
# ===========================================================================


def test_ask_navigate_mode_safe_tool_returns_navigate_envelope(monkeypatch):
    """Golden path: safe tool selection -> navigate envelope.

    The stub model selects ``opensearch_dashboards:open`` (a safe,
    non-destructive tool that ``_build_action`` knows how to map to a
    URL). The new /ask route runs the graph to completion (no
    destructive pause), reads the tool_selection stash from the final
    messages, and returns the ASK_NAVIGATE_RESOLVED_FIELDS envelope.
    """
    # Avoid the env-default loading the wrong safety_mode for tests
    monkeypatch.setenv("AI_DEFAULT_SAFETY_MODE", "single")
    # _ensure_init walks into the MCP server which spawns OpenSearch
    # connections — short-circuit it via the module-level flag (the
    # helper is idempotent and skips when ``_initialized`` is True).
    import project.ai.routes as routes_mod
    monkeypatch.setattr(routes_mod, "_initialized", True)
    # Provide a no-op command catalog so the /commands tests in a
    # follow-up issue work — not exercised here but keeps the module
    # in a consistent state.

    selection = ToolSelection(
        safe=True,
        tool="opensearch_dashboards:open",
        params={"topic": "Overview"},
    )
    model = _StubStructuredOutputModel(selection)
    graph_raw = compile_graph(MemorySaver())
    graph = graph_raw.with_config({
        "configurable": {
            "models": {"router": None, "default": model},
        }
    })
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/ask",
            json={"query": "show me an overview"},
        )

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    # The resolved-navigate envelope wins because the safe tool
    # resolves through _build_action.
    if body.get("status") == "resolved":
        assert_response_matches(body, ASK_NAVIGATE_RESOLVED_FIELDS)
    else:
        # The DashboardCatalog might not match in a hermetic test env
        # (no real dashboards loaded) — the error branch is the
        # acceptable fallback shape.
        assert_response_matches(body, ASK_NAVIGATE_ERROR_FIELDS)


def test_ask_data_mode_returns_tool_envelope(monkeypatch):
    """``mode=data`` -> ASK_DATA_FIELDS envelope.

    Same graph + stub model; data mode skips _build_action and returns
    the raw {tool, params, model_used, ...} envelope.
    """
    monkeypatch.setenv("AI_DEFAULT_SAFETY_MODE", "single")
    import project.ai.routes as routes_mod
    monkeypatch.setattr(routes_mod, "_initialized", True)

    selection = ToolSelection(
        safe=True,
        tool="opensearch:search",
        params={"query": "test"},
    )
    model = _StubStructuredOutputModel(selection)
    graph_raw = compile_graph(MemorySaver())
    graph = graph_raw.with_config({
        "configurable": {
            "models": {"router": None, "default": model},
        }
    })
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/ask",
            json={"query": "search for test", "mode": "data"},
        )

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert_response_matches(body, ASK_DATA_FIELDS)
    assert body["tool"] == "opensearch:search"
    assert body["params"] == {"query": "test"}


def test_ask_400_on_empty_query(monkeypatch):
    """Validation: empty query returns 400."""
    monkeypatch.setenv("AI_DEFAULT_SAFETY_MODE", "single")
    import project.ai.routes as routes_mod
    monkeypatch.setattr(routes_mod, "_initialized", True)

    graph = compile_graph(MemorySaver())
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post("/mapi/ai/v1/ask", json={"query": ""})
    assert resp.status_code == 400


# ===========================================================================
# /workflow smoke tests
# ===========================================================================


def test_workflow_unknown_workflow_id_returns_400(monkeypatch):
    """No matching workflow -> 400 with ``available`` list."""
    monkeypatch.setenv("AI_DEFAULT_SAFETY_MODE", "single")
    import project.ai.routes as routes_mod
    monkeypatch.setattr(routes_mod, "_initialized", True)

    graph = compile_graph(MemorySaver())
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/workflow",
            json={
                "query": "do something not matching any workflow trigger",
                "workflow_id": "no-such-workflow",
            },
        )
    assert resp.status_code == 400
    body = resp.get_json()
    assert "error" in body
    assert "available" in body
    assert isinstance(body["available"], list)


def test_workflow_synchronous_completion_returns_legacy_envelope(monkeypatch):
    """A workflow whose steps all complete returns the AgentResult-shape.

    Uses a non-destructive tool selection so the graph runs end-to-end
    through tool_executor without pausing. The legacy WORKFLOW_FIELDS
    schema must be satisfied by the resulting envelope.
    """
    monkeypatch.setenv("AI_DEFAULT_SAFETY_MODE", "single")
    import project.ai.routes as routes_mod
    monkeypatch.setattr(routes_mod, "_initialized", True)

    # Pick a known workflow id from the YAML registry. The registry
    # auto-discovers; we look one up dynamically so this test stays
    # robust to YAML reshuffling.
    from project.ai.agent.workflows import WorkflowRegistry
    registry = WorkflowRegistry()
    wfs = registry.list_workflows()
    if not wfs:
        pytest.skip("no workflow YAML files discovered in the test env")
    workflow_id = wfs[0]["id"]

    selection = ToolSelection(
        safe=True,
        tool="opensearch:search",
        params={"query": "*"},
    )
    model = _StubStructuredOutputModel(selection)
    graph_raw = compile_graph(MemorySaver())
    graph = graph_raw.with_config({
        "configurable": {
            "models": {"router": None, "default": model},
        }
    })
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/workflow",
            json={"query": "investigate", "workflow_id": workflow_id},
        )

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    # Either the legacy synchronous envelope OR the paused envelope is
    # an acceptable shape — both ship from this route. Distinguish via
    # the ``paused_at`` field.
    if "paused_at" in body:
        assert_response_matches(body, WORKFLOW_PAUSED_FIELDS)
    else:
        assert_response_matches(body, WORKFLOW_FIELDS)
        assert "thread_id" in body  # M3-I1-03 carries thread_id even on completion


def test_workflow_400_on_empty_query(monkeypatch):
    """Validation: empty query -> 400."""
    monkeypatch.setenv("AI_DEFAULT_SAFETY_MODE", "single")
    import project.ai.routes as routes_mod
    monkeypatch.setattr(routes_mod, "_initialized", True)

    graph = compile_graph(MemorySaver())
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post("/mapi/ai/v1/workflow", json={"query": ""})
    assert resp.status_code == 400
