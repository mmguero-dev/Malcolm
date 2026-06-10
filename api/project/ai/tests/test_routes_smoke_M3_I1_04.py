"""Smoke tests for /status (AI_ENABLED) + /execute (graph-driven) — M3-I1-04.

Marked ``delete-me-during-M3-I1-07``: M3-I1-07 will ship the full
contract-test suite for the Flask routes and supersede this file. These
smoke tests exist to guarantee the M3-I1-04 spec's acceptance criteria
are met independently of M3-I1-03's /ask + /workflow rewrite (which
ships in parallel and could otherwise block CI).

Coverage:
* /status: ``ai_enabled`` field defaults to True and flips to False when
  ``AI_ENABLED=false`` is set in the env.
* /execute: ``AI_EXECUTE_ENABLED=false`` returns 403.
* /execute: ``AI_EXECUTE_ENABLED=true`` + a graph injected via
  ``_set_confirm_graph_for_tests`` drives the graph and returns a
  ``{"tool", "status", "data"}`` envelope.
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
pytest.importorskip("flask")

from flask import Flask  # noqa: E402
from langchain_core.messages import ToolMessage  # noqa: E402
from langchain_core.runnables import RunnableLambda  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402

from project.ai.agent.graph import compile_graph  # noqa: E402
from project.ai import routes as routes_mod  # noqa: E402
from project.ai.routes import (  # noqa: E402
    _rate_limit_buckets,
    _set_confirm_graph_for_tests,
    ai_bp,
)


# ===========================================================================
# Fixtures
# ===========================================================================


@pytest.fixture
def app() -> Flask:
    app = Flask("test_m3_i1_04")
    app.register_blueprint(ai_bp, url_prefix="/mapi/ai/v1")
    return app


@pytest.fixture(autouse=True)
def _clear_graph_singleton():
    _set_confirm_graph_for_tests(None)
    yield
    _set_confirm_graph_for_tests(None)


@pytest.fixture(autouse=True)
def _clear_rate_limit_bucket():
    _rate_limit_buckets.clear()
    yield
    _rate_limit_buckets.clear()


@pytest.fixture
def _short_circuit_ensure_init(monkeypatch):
    """Make ``_ensure_init`` a no-op so /execute doesn't spin up MCP.

    The full MCP init (``project.ai.mcp.malcolm_server._init``) is
    test-hostile — it expects live OpenSearch / Arkime backends. The
    M3-I1-06 cleanup will drop ``_ensure_init`` from /execute since the
    route no longer needs ``_ask_fn`` / ``_workflow_fn`` / etc. Until
    then we short-circuit it in tests.
    """
    monkeypatch.setattr(routes_mod, "_initialized", True)


# ===========================================================================
# /status — AI_ENABLED env-var wiring (audit §2.13.P)
# ===========================================================================


def test_status_ai_enabled_true_by_default(app, monkeypatch):
    """Default: AI_ENABLED unset → ai_enabled is True (opt-out semantic)."""
    monkeypatch.delenv("AI_ENABLED", raising=False)
    client = app.test_client()
    resp = client.get("/mapi/ai/v1/status")
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert body["ai_enabled"] is True
    # Existing fields are preserved.
    assert "enabled" in body


def test_status_ai_enabled_false_when_env_set(app, monkeypatch):
    """AI_ENABLED=false → ai_enabled is False; widget can hide itself."""
    monkeypatch.setenv("AI_ENABLED", "false")
    client = app.test_client()
    resp = client.get("/mapi/ai/v1/status")
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert body["ai_enabled"] is False


def test_status_ai_enabled_case_insensitive_truthy(app, monkeypatch):
    """``YES`` / ``1`` / ``TRUE`` all count as enabled."""
    for truthy in ("YES", "1", "TRUE", "yes", "true"):
        monkeypatch.setenv("AI_ENABLED", truthy)
        client = app.test_client()
        resp = client.get("/mapi/ai/v1/status")
        assert resp.status_code == 200, (truthy, resp.get_json())
        assert resp.get_json()["ai_enabled"] is True, truthy


# ===========================================================================
# /execute — AI_EXECUTE_ENABLED gate
# ===========================================================================


def test_execute_403_when_disabled(app, monkeypatch):
    """AI_EXECUTE_ENABLED=false → 403."""
    monkeypatch.setenv("AI_EXECUTE_ENABLED", "false")
    client = app.test_client()
    resp = client.post(
        "/mapi/ai/v1/execute",
        json={"tool": "opensearch:search", "params": {}},
    )
    assert resp.status_code == 403, resp.get_json()
    assert "disabled" in resp.get_json()["error"].lower()


def test_execute_400_when_tool_missing(app, monkeypatch, _short_circuit_ensure_init):
    """Empty body or missing 'tool' field → 400."""
    monkeypatch.setenv("AI_EXECUTE_ENABLED", "true")
    # Inject a stub graph so the route doesn't try to lazy-build the
    # production OpenSearch-backed graph.
    _set_confirm_graph_for_tests(compile_graph(MemorySaver()))
    client = app.test_client()
    resp = client.post("/mapi/ai/v1/execute", json={})
    assert resp.status_code == 400
    assert "tool" in resp.get_json()["error"].lower()


def test_execute_drives_graph_and_returns_legacy_shape(app, monkeypatch, _short_circuit_ensure_init):
    """Successful /execute: graph runs, response carries {tool, status, data}.

    Builds a graph whose tool_executor is monkey-patched at the
    project.ai.agent.graph module level so we don't need real backing
    services (OpenSearch, Arkime). The stub _tool_executor emits a
    ToolMessage with a small JSON-decodable payload; the route extracts
    it into the ``data`` field.
    """
    monkeypatch.setenv("AI_EXECUTE_ENABLED", "true")

    # Build a graph whose tool_executor returns a deterministic
    # ToolMessage. We bypass the production tool_executor by replacing
    # the bound RunnableLambda with a stub at module level BEFORE the
    # graph is compiled.
    from project.ai.agent import graph as graph_mod
    from project.ai.agent.state import AuditEntry

    def _stub_tool_executor(state, config=None):
        payload = '{"rows": [{"id": "ok"}], "total": 1}'
        return {
            "audit_trail": [
                AuditEntry(
                    tool_name="tool_executor",
                    params={},
                    result_summary="stub-success",
                    thread_id="execute-stub",
                ),
            ],
            "messages": [
                ToolMessage(
                    content=payload,
                    tool_call_id="m3-i1-04-stub-0001",
                    name="opensearch:search",
                ),
            ],
        }

    monkeypatch.setattr(graph_mod, "_tool_executor", _stub_tool_executor)

    # Also bypass the /execute route's fast-path 400 unknown-tool check
    # by stubbing build_all_tools to expose the tool name we'll send.
    # The route imports the symbol locally; patch it on the routes
    # module after import.
    from project.ai.agent import tools_registry as tools_registry_mod

    class _NamedStub:
        def __init__(self, name: str):
            self.name = name

    def _stub_build_all_tools(state=None):
        return [_NamedStub("opensearch:search")]

    monkeypatch.setattr(tools_registry_mod, "build_all_tools", _stub_build_all_tools)

    _set_confirm_graph_for_tests(compile_graph(MemorySaver()))

    client = app.test_client()
    resp = client.post(
        "/mapi/ai/v1/execute",
        json={"tool": "opensearch:search", "params": {"query": "*"}},
    )
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert body["tool"] == "opensearch:search"
    assert body["status"] == "ok"
    assert "data" in body
    # The stub emits a JSON-encoded payload; the route decodes it.
    assert body["data"] == {"rows": [{"id": "ok"}], "total": 1}


def test_execute_400_on_unknown_tool(app, monkeypatch, _short_circuit_ensure_init):
    """Fast-path: unknown tool name → 400 with available-list."""
    monkeypatch.setenv("AI_EXECUTE_ENABLED", "true")

    from project.ai.agent import tools_registry as tools_registry_mod

    class _NamedStub:
        def __init__(self, name: str):
            self.name = name

    monkeypatch.setattr(
        tools_registry_mod,
        "build_all_tools",
        lambda state=None: [_NamedStub("opensearch:search"), _NamedStub("arkime:list_sessions")],
    )

    _set_confirm_graph_for_tests(compile_graph(MemorySaver()))
    client = app.test_client()
    resp = client.post(
        "/mapi/ai/v1/execute",
        json={"tool": "totally:made_up_tool", "params": {}},
    )
    assert resp.status_code == 400, resp.get_json()
    body = resp.get_json()
    assert "Unknown tool" in body["error"]
    assert "available" in body
    assert "opensearch:search" in body["available"]
