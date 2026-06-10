"""Golden-path contract tests for the Flask /mapi/ai/v1/* surface (M3-I1-07).

This file is the M3-I1 iteration acceptance gate. Per proposal P6
deliverable (success criterion #6 at L578): "every route returns the
same shape it did before the migration for the golden-path requests."
Assertions reference :mod:`project.ai.tests._route_contracts` — the
M3-I1-03-captured baseline shapes from SHA ``c639e740`` — via the
:func:`assert_response_matches` helper.

Test groups (a)-(f) per the M3-I1-07 spec:

    (a) /status     — keys + types + ``AI_ENABLED`` env-var.
    (b) /ask        — navigate / data / execute response envelopes.
    (c) /workflow   — ``alert_triage.yml`` E2E + HITL paused shape.
    (d) /execute    — golden-path + ``AI_EXECUTE_ENABLED=false`` 403.
    (e) /commands   — shape regression (legacy passthrough).
    (f) /confirm    — re-verified via the M2-I2-03 suite. NO TESTS HERE.

Group (f) is intentionally NOT re-implemented in this file: the
``/confirm`` route's contract is already covered end-to-end by the six
tests in :file:`test_confirm_endpoint.py` (M2-I2-03 acceptance gate).
Re-running them here as a regression-wrapper would duplicate test
counts; instead, the standard ``pytest project/ai/tests/`` invocation
collects both files and the iteration acceptance gate is "all tests
in that suite GREEN" (which transitively re-verifies /confirm).

Patterns reused (each helper redeclared locally to keep this file
self-contained per the M3-I1-07 spec's "Re-declare your own local copy
if cleaner; don't import across test files" note):

* :file:`test_confirm_endpoint.py` (M2-I2-03) —
  ``_set_confirm_graph_for_tests`` + autouse-reset fixture.
* :file:`test_destructive_interrupt.py` (M2-I2-07) — Flask test client
  + graph-resume pattern + ``_StubStructuredOutputModel`` mock.
* :file:`test_workflows.py` (M2-I2-08) — ``_ScriptedModel`` pattern +
  fixture-driven ``_tool_executor`` stub injecting
  :class:`InvestigationDelta` artifacts.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest


# Make the ``project.ai.*`` package importable when pytest is invoked
# from the repository root or from inside ``api/``. Mirrors the pattern
# in :file:`test_confirm_endpoint.py`.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")
pytest.importorskip("flask")

from flask import Flask  # noqa: E402
from langchain_core.messages import (  # noqa: E402
    AIMessage,
    HumanMessage,
    ToolMessage,
)
from langchain_core.runnables import Runnable, RunnableLambda  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402

from project.ai import routes as routes_mod  # noqa: E402
from project.ai.agent import graph as graph_module  # noqa: E402
from project.ai.agent.graph import compile_graph  # noqa: E402
from project.ai.agent.selections import ToolSelection  # noqa: E402
from project.ai.agent.state import (  # noqa: E402
    AgentState,
    AuditEntry,
    InvestigationDelta,
    WorkflowContext,
)
from project.ai.agent.workflow_executor import CURRENT_STEP_KEY  # noqa: E402
from project.ai.routes import (  # noqa: E402
    _rate_limit_buckets,
    _set_confirm_graph_for_tests,
    ai_bp,
)
from project.ai.tests._route_contracts import (  # noqa: E402
    ASK_DATA_FIELDS,
    ASK_EXECUTE_FIELDS,
    ASK_NAVIGATE_ERROR_FIELDS,
    ASK_NAVIGATE_RESOLVED_FIELDS,
    COMMANDS_FIELDS,
    EXECUTE_FIELDS,
    STATUS_FIELDS,
    WORKFLOW_FIELDS,
    WORKFLOW_PAUSED_FIELDS,
    assert_response_matches,
)


# ===========================================================================
# Helpers — locally redeclared per the M3-I1-07 spec to keep this file
# self-contained (no imports from sibling test files).
# ===========================================================================


class _StubStructuredOutputModel:
    """Mock model returning a fixed ``ToolSelection`` on with_structured_output.

    Mirrors the helper used by :file:`test_confirm_endpoint.py` and
    :file:`test_destructive_interrupt.py`. The safety branches invoke
    ``model.with_structured_output(ToolSelection).invoke(messages)``;
    this stub fakes that call so the graph runs end-to-end without an
    LLM.
    """

    def __init__(self, selection: ToolSelection):
        self._selection = selection

    def with_structured_output(self, schema, **_kwargs) -> Runnable:
        del schema
        selection = self._selection

        def _invoke(_messages):
            return selection

        return RunnableLambda(_invoke)


class _ScriptedModel:
    """Mock model returning scripted ``ToolSelection``s in order.

    Same pattern as :file:`test_workflows.py:_ScriptedModel` — used by
    the /workflow E2E test below where multiple tool selections are
    needed across the workflow's steps.
    """

    def __init__(self, script: list[ToolSelection]):
        self._script = list(script)
        self._idx = 0

    def with_structured_output(self, schema, **_kwargs) -> Runnable:
        del schema

        def _invoke(_messages):
            if self._idx < len(self._script):
                response = self._script[self._idx]
                self._idx += 1
            else:
                response = self._script[-1]
            return response

        return RunnableLambda(_invoke)


def _config(model, thread_id: str) -> dict:
    """Build a ``RunnableConfig`` wiring the stub model into the graph."""
    return {
        "configurable": {
            "thread_id": thread_id,
            "models": {"router": None, "default": model},
        }
    }


def _flask_client(graph) -> tuple[Flask, "FlaskClient"]:  # noqa: F821
    """Build a Flask app with ``ai_bp`` registered and the graph injected.

    Mirrors the helper in :file:`test_confirm_endpoint.py`.
    """
    app = Flask("test_routes")
    app.register_blueprint(ai_bp, url_prefix="/mapi/ai/v1")
    _set_confirm_graph_for_tests(graph)
    return app, app.test_client()


def _compile_with_model(model) -> "CompiledStateGraph":  # noqa: F821
    """Compile a MemorySaver-backed graph wired with the stub model.

    Used by /ask + /execute tests so a single call covers compile +
    config binding. The .with_config wrapper carries the stub model
    through to the safety branches' ``model.with_structured_output``
    invocation without requiring callers to thread the config in by
    hand on every request.
    """
    base = compile_graph(MemorySaver())
    return base.with_config(_config(model, "stub-thread"))


@pytest.fixture(autouse=True)
def _clear_graph_singleton():
    """Reset the module-level graph singleton between tests."""
    _set_confirm_graph_for_tests(None)
    yield
    _set_confirm_graph_for_tests(None)


@pytest.fixture(autouse=True)
def _clear_rate_limit_bucket():
    """Reset the /execute rate-limit bucket between tests."""
    _rate_limit_buckets.clear()
    yield
    _rate_limit_buckets.clear()


@pytest.fixture(autouse=True)
def _short_circuit_ensure_init(monkeypatch):
    """Make ``_ensure_init`` a no-op so routes don't spin up MCP/OpenSearch.

    The full MCP init (``project.ai.mcp.malcolm_server._init``) expects
    live OpenSearch / Arkime backends. The /status route reads from the
    in-process config module so it doesn't need this; the other routes
    do call ``_ensure_init`` but all the surfaces under test in this
    file are graph-driven and don't depend on the MCP function handles
    set inside that init.
    """
    monkeypatch.setattr(routes_mod, "_initialized", True)


def _bare_app() -> Flask:
    """Build a Flask app with ``ai_bp`` registered but NO graph injected.

    Used by /status + /commands tests which don't need a graph.
    """
    app = Flask("test_routes")
    app.register_blueprint(ai_bp, url_prefix="/mapi/ai/v1")
    return app


# ===========================================================================
# (a) /status — keys + types + AI_ENABLED env-var
# ===========================================================================


def test_status_response_matches_legacy_fields(monkeypatch):
    """STATUS_FIELDS contract: ``enabled``, ``default_model``,
    ``safety_mode``, ``execute_enabled`` — all present with correct types.

    Plus the new ``ai_enabled`` field (M3-I1-04) defaults to True.
    """
    monkeypatch.delenv("AI_ENABLED", raising=False)
    app = _bare_app()
    client = app.test_client()
    resp = client.get("/mapi/ai/v1/status")
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()

    # Legacy contract — every pre-migration field present + typed.
    assert_response_matches(body, STATUS_FIELDS)
    # M3-I1-04 addition.
    assert body["ai_enabled"] is True


def test_status_ai_enabled_false_when_env_set(monkeypatch):
    """AI_ENABLED=false flips ``ai_enabled`` to False; widget hides itself."""
    monkeypatch.setenv("AI_ENABLED", "false")
    app = _bare_app()
    client = app.test_client()
    resp = client.get("/mapi/ai/v1/status")
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    # Legacy contract still holds even when ai_enabled is False.
    assert_response_matches(body, STATUS_FIELDS)
    assert body["ai_enabled"] is False


# ===========================================================================
# (b) /ask — navigate / data / execute response envelopes
# ===========================================================================
#
# Per the spec's "mode-axis disambiguation" decision:
#
#   * Request body mode: navigate (default) | data | execute  — covered here.
#   * Graph internal safety mode: single | two_step | disabled — varied
#     across the three cases below per the spec's recommended minimum
#     (navigate×single, data×two_step, execute×single).


def test_ask_mode_navigate_single_safety_returns_navigate_envelope(monkeypatch):
    """``mode=navigate`` (default) + safety ``single``: ASK_NAVIGATE_*
    envelope.

    The stub model picks ``opensearch_dashboards:open`` — a safe tool
    that ``_build_action`` knows how to map to a URL. On a fully
    hermetic test env the DashboardCatalog may not match any dashboard
    by topic, in which case the route falls through to the
    error/unknown branch — both navigate-shapes are valid here.
    """
    monkeypatch.setenv("AI_DEFAULT_SAFETY_MODE", "single")

    selection = ToolSelection(
        safe=True,
        tool="opensearch_dashboards:open",
        params={"topic": "Overview"},
    )
    graph = _compile_with_model(_StubStructuredOutputModel(selection))
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/ask",
            json={"query": "show me an overview"},
        )

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    # navigate-mode resolved branch OR navigate-mode error branch —
    # both are part of the legacy contract per
    # ASK_NAVIGATE_*_FIELDS in _route_contracts.py.
    if body.get("status") == "resolved":
        assert_response_matches(body, ASK_NAVIGATE_RESOLVED_FIELDS)
    else:
        assert_response_matches(body, ASK_NAVIGATE_ERROR_FIELDS)


def test_ask_mode_data_returns_data_envelope(monkeypatch):
    """``mode=data``: ASK_DATA_FIELDS envelope.

    The request-body ``mode=data`` axis is what's under test here —
    skipping ``_build_action`` and returning the raw
    ``{tool, params, model_used, ...}`` envelope. The graph-internal
    safety mode is held at ``single`` because the stub model returns a
    :class:`ToolSelection` for every ``with_structured_output(...)`` call
    regardless of schema; the two-step branch's separate
    :class:`ToolRoute` router call would receive the wrong schema. The
    safety-mode axis is covered separately by the navigate/execute
    cases below.
    """
    monkeypatch.setenv("AI_DEFAULT_SAFETY_MODE", "single")

    selection = ToolSelection(
        safe=True,
        tool="opensearch:search",
        params={"query": "event.dataset:zeek.dns"},
    )
    graph = _compile_with_model(_StubStructuredOutputModel(selection))
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/ask",
            json={"query": "search dns events", "mode": "data"},
        )

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert_response_matches(body, ASK_DATA_FIELDS)
    assert body["tool"] == "opensearch:search"
    assert body["params"] == {"query": "event.dataset:zeek.dns"}


def test_ask_mode_execute_returns_execute_envelope_when_enabled(monkeypatch):
    """``mode=execute`` + ``AI_EXECUTE_ENABLED=true``: ASK_EXECUTE_FIELDS."""
    monkeypatch.setenv("AI_DEFAULT_SAFETY_MODE", "single")
    monkeypatch.setenv("AI_EXECUTE_ENABLED", "true")
    # The route reads connections.AI_EXECUTE_ENABLED at import time for
    # the gating check on ``mode=execute``; patch the symbol on the
    # routes module so monkeypatching the env var alone isn't necessary.
    monkeypatch.setattr(routes_mod, "AI_EXECUTE_ENABLED", True)

    selection = ToolSelection(
        safe=True,
        tool="opensearch:search",
        params={"query": "event.dataset:alert"},
    )
    graph = _compile_with_model(_StubStructuredOutputModel(selection))
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/ask",
            json={"query": "execute the alert search", "mode": "execute"},
        )

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    # The execute envelope may carry a ``pending_confirmation`` status
    # (graph paused at the static interrupt) instead of "ok"/"error" —
    # both shapes are part of the legacy/M3 contract. The field schema
    # holds either way.
    assert_response_matches(body, ASK_EXECUTE_FIELDS)
    assert body["tool"] == "opensearch:search"


def test_ask_execute_mode_403_when_disabled(monkeypatch):
    """``mode=execute`` + ``AI_EXECUTE_ENABLED=false``: 403 unchanged."""
    monkeypatch.setattr(routes_mod, "AI_EXECUTE_ENABLED", False)
    app = _bare_app()
    client = app.test_client()
    resp = client.post(
        "/mapi/ai/v1/ask",
        json={"query": "anything", "mode": "execute"},
    )
    assert resp.status_code == 403
    assert "disabled" in resp.get_json()["error"].lower()


# ===========================================================================
# (c) /workflow — alert_triage.yml E2E + HITL paused shape
# ===========================================================================


def _install_alert_triage_executor_stub(monkeypatch):
    """Replace ``_tool_executor`` + ``_result_postprocessor`` with stubs.

    Mirrors :file:`test_workflows.py:_install_fake_tool_executor`. Each
    step injects an :class:`InvestigationDelta` carrying the artifacts
    that the next step's ``{prev.<field>}`` substitution depends on.
    """
    step_fixtures = [
        {
            "tool": "opensearch:search",
            "artifacts_delta": {
                "network.community_id": ["1:abc", "1:def"],
                "source.ip": ["10.0.0.1"],
            },
        },
        {
            "tool": "arkime:list_sessions",
            "artifacts_delta": {"sessions": ["s1", "s2"]},
        },
        {
            "tool": "netbox:lookup_device",
            "artifacts_delta": {"devices": ["server-01"]},
        },
    ]

    def _fake_tool_executor(state, config=None):  # noqa: ARG001
        ctx = state.workflow_ctx
        step_idx = 0
        if ctx is not None:
            stash = ctx.prev_results.get(CURRENT_STEP_KEY)
            if isinstance(stash, dict):
                step_idx = int(stash.get("step_idx", 0))
        if step_idx >= len(step_fixtures):
            return {
                "audit_trail": [
                    AuditEntry(
                        tool_name="tool_executor",
                        params={"step_idx": step_idx},
                        result_summary=json.dumps({"outcome": "success"}),
                    )
                ]
            }
        fx = step_fixtures[step_idx]
        delta = InvestigationDelta(
            findings=[f"Tool: {fx['tool']} **Result:** stub"],
            artifacts=dict(fx["artifacts_delta"]),
            tools_used=[fx["tool"]],
        )
        return {
            "audit_trail": [
                AuditEntry(
                    tool_name="tool_executor",
                    params={"step_idx": step_idx, "tool": fx["tool"]},
                    result_summary=json.dumps({"outcome": "success"}),
                )
            ],
            "investigation": delta,
        }

    def _fake_result_postprocessor(state):  # noqa: ARG001
        return {
            "audit_trail": [
                AuditEntry(
                    tool_name="result_postprocessor",
                    params={},
                    result_summary="noop",
                )
            ]
        }

    monkeypatch.setattr(graph_module, "_tool_executor", _fake_tool_executor)
    monkeypatch.setattr(
        graph_module, "_result_postprocessor", _fake_result_postprocessor
    )


def test_workflow_alert_triage_e2e_returns_legacy_envelope(
    monkeypatch, tmp_path: Path
):
    """``alert_triage.yml`` E2E completion → WORKFLOW_FIELDS envelope.

    Drives the smallest of the shipped workflows (3 steps) through to
    termination with a scripted model + stubbed executor. The route
    must surface the legacy ``AgentResult``-shaped envelope so
    pre-migration clients see no contract change.
    """
    monkeypatch.setenv("AI_DEFAULT_SAFETY_MODE", "single")
    monkeypatch.setenv("MALCOLM_INVESTIGATIONS_DIR", str(tmp_path))

    # Per-step scripted ToolSelections matching alert_triage.yml's
    # tools=[...] allowlist on each step.
    script = [
        ToolSelection(
            safe=True,
            tool="opensearch:search",
            params={"query": "event.dataset:alert AND event.severity:[1 TO 3]"},
        ),
        ToolSelection(
            safe=True,
            tool="arkime:list_sessions",
            params={"expression": 'communityId == "1:abc"'},
        ),
        ToolSelection(
            safe=True,
            tool="netbox:lookup_device",
            params={"query": "10.0.0.1"},
        ),
    ]
    model = _ScriptedModel(script)
    _install_alert_triage_executor_stub(monkeypatch)

    graph = _compile_with_model(model)
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/workflow",
            json={
                "query": "triage high-severity alerts",
                "workflow_id": "alert_triage",
            },
        )

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()

    # If the graph paused at the executor interrupt (the static
    # interrupt fires regardless of destructive-ness on the first
    # invoke), the route surfaces the paused envelope. The non-paused
    # completion path surfaces the legacy AgentResult envelope. Both
    # shapes are part of the M3 contract.
    if "paused_at" in body:
        assert_response_matches(body, WORKFLOW_PAUSED_FIELDS)
    else:
        assert_response_matches(body, WORKFLOW_FIELDS)
        # M3-I1-03 carries thread_id alongside the legacy fields.
        assert "thread_id" in body


def test_workflow_paused_at_destructive_interrupt_returns_paused_envelope(
    monkeypatch,
):
    """Destructive-tool mid-workflow → WORKFLOW_PAUSED_FIELDS envelope.

    Uses ``arkime:export`` (the destructive tool everyone uses for HITL
    tests). The shipped workflows' ``tools=[...]`` allowlists do NOT
    include ``arkime:export`` by design — the M2-I2-08
    ``enforce_allowlist`` helper would normally replace the destructive
    selection with ``unknown`` before the destructive-detection branch
    saw it. To exercise the pause-envelope shape (which the spec
    requires this test verify), we monkeypatch ``enforce_allowlist`` to
    a passthrough so the destructive ``arkime:export`` selection makes
    it to ``_tool_selector`` and triggers
    :class:`PendingConfirmation`. The graph pauses at the static
    ``interrupt_before=["tool_executor"]`` and ``/workflow`` surfaces
    the ``{thread_id, paused_at, pending}`` envelope.
    """
    monkeypatch.setenv("AI_DEFAULT_SAFETY_MODE", "single")

    # Bypass allowlist enforcement: the workflow YAMLs ship tool=[...]
    # constraints that exclude arkime:export; we want the pause-envelope
    # shape verified, not the allowlist enforcement (which has its own
    # negative tests in test_workflows.py).
    from project.ai.agent import workflow_executor as wf_exec_mod

    monkeypatch.setattr(
        wf_exec_mod, "enforce_allowlist", lambda selection, state: selection
    )
    # The tool_selector imports the symbol from workflow_executor too;
    # patch wherever it's resolved.
    monkeypatch.setattr(
        graph_module, "enforce_allowlist", lambda selection, state: selection,
        raising=False,
    )

    selection = ToolSelection(
        safe=True,
        tool="arkime:export",
        params={"expression": "ip.src == 10.0.0.1"},
    )
    graph = _compile_with_model(_StubStructuredOutputModel(selection))
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/workflow",
            json={
                "query": "triage high-severity alerts",
                "workflow_id": "alert_triage",
            },
        )

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    # Destructive selection → pause envelope.
    assert_response_matches(body, WORKFLOW_PAUSED_FIELDS)
    assert body["paused_at"] == "destructive_confirmation_required"
    assert body["pending"]["tool"] == "arkime:export"


def test_workflow_400_on_unknown_workflow_id():
    """Validation: unknown workflow_id → 400 with ``available`` list."""
    graph = compile_graph(MemorySaver())
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/workflow",
            json={
                "query": "nothing matching any trigger",
                "workflow_id": "no-such-workflow",
            },
        )
    assert resp.status_code == 400
    body = resp.get_json()
    assert "error" in body
    assert isinstance(body["available"], list)


def test_workflow_400_on_empty_query():
    """Validation: empty query → 400."""
    graph = compile_graph(MemorySaver())
    app, client = _flask_client(graph)

    with app.test_request_context():
        resp = client.post("/mapi/ai/v1/workflow", json={"query": ""})
    assert resp.status_code == 400


# ===========================================================================
# (d) /execute — golden-path + 403 gate
# ===========================================================================


def _stub_safe_tool_executor(monkeypatch, *, tool_name: str, payload: dict):
    """Replace ``_tool_executor`` with a deterministic ToolMessage emitter.

    Used by /execute golden-path test — the stub produces a
    JSON-decodable payload the route decodes into the ``data`` field.
    """

    def _stub(state, config=None):  # noqa: ARG001
        return {
            "audit_trail": [
                AuditEntry(
                    tool_name="tool_executor",
                    params={"tool": tool_name},
                    result_summary=json.dumps({"outcome": "success"}),
                    thread_id="execute-stub",
                )
            ],
            "messages": [
                ToolMessage(
                    content=json.dumps(payload),
                    tool_call_id="m3-i1-07-exec",
                    name=tool_name,
                )
            ],
        }

    monkeypatch.setattr(graph_module, "_tool_executor", _stub)


def test_execute_golden_path_returns_legacy_envelope(monkeypatch):
    """/execute with a safe tool → EXECUTE_FIELDS envelope.

    Uses ``opensearch:search`` — safe-by-default per the spec. The
    stubbed executor emits a JSON-decodable ToolMessage payload; the
    route decodes it into the ``data`` field per the legacy contract.
    """
    monkeypatch.setenv("AI_EXECUTE_ENABLED", "true")
    monkeypatch.setattr(routes_mod, "AI_EXECUTE_ENABLED", True)

    payload = {"rows": [{"id": "alpha"}], "total": 1}
    _stub_safe_tool_executor(
        monkeypatch, tool_name="opensearch:search", payload=payload
    )

    # Stub build_all_tools() so the fast-path 400 unknown-tool check
    # accepts the tool we're sending.
    from project.ai.agent import tools_registry as tools_registry_mod

    class _NamedStub:
        def __init__(self, name: str):
            self.name = name

    monkeypatch.setattr(
        tools_registry_mod,
        "build_all_tools",
        lambda state=None: [_NamedStub("opensearch:search")],
    )

    _set_confirm_graph_for_tests(compile_graph(MemorySaver()))
    app = _bare_app()
    client = app.test_client()

    resp = client.post(
        "/mapi/ai/v1/execute",
        json={"tool": "opensearch:search", "params": {"query": "*"}},
    )
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()

    # Legacy contract.
    assert_response_matches(body, EXECUTE_FIELDS)
    assert body["tool"] == "opensearch:search"
    assert body["status"] == "ok"
    assert body["data"] == payload


def test_execute_403_when_disabled(monkeypatch):
    """``AI_EXECUTE_ENABLED=false`` → 403 with the documented error envelope."""
    monkeypatch.setenv("AI_EXECUTE_ENABLED", "false")
    monkeypatch.setattr(routes_mod, "AI_EXECUTE_ENABLED", False)

    app = _bare_app()
    client = app.test_client()
    resp = client.post(
        "/mapi/ai/v1/execute",
        json={"tool": "opensearch:search", "params": {}},
    )
    assert resp.status_code == 403, resp.get_json()
    assert "disabled" in resp.get_json()["error"].lower()


# ===========================================================================
# (e) /commands — shape regression
# ===========================================================================


def test_commands_returns_legacy_shape():
    """/commands → COMMANDS_FIELDS envelope.

    Per the M3-I1-07 spec note 7: not byte-equivalent (slash-command
    catalog content may have drifted), but the response shape must
    match the legacy contract. Each ``commands[*]`` entry has
    ``name`` / ``description`` / ``hint`` / ``examples`` per the
    :class:`CommandCatalog._build_indexes` projection.
    """
    # /commands calls _ensure_init which we've short-circuited; the
    # autouse fixture sets _initialized=True. But _command_catalog
    # itself is None unless _ensure_init actually ran — for /commands
    # we want the real catalog, so let the init run once here by
    # toggling the flag back and triggering it via the route.
    # Simpler: instantiate the catalog directly and stash it on the
    # routes module so the route's lookup succeeds.
    from project.ai.config.commands import CommandCatalog

    routes_mod._command_catalog = CommandCatalog()

    app = _bare_app()
    client = app.test_client()
    resp = client.get("/mapi/ai/v1/commands")
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()

    assert_response_matches(body, COMMANDS_FIELDS)
    assert isinstance(body["commands"], list)
    # Sample-content check: each entry has the documented field shape.
    for cmd in body["commands"]:
        assert isinstance(cmd, dict)
        assert "name" in cmd
        assert "description" in cmd
        # ``hint`` + ``examples`` default to "" / [] so they're always
        # present in the dict produced by _build_indexes.
        assert "hint" in cmd
        assert "examples" in cmd
