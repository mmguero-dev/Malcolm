"""Wiring tests for the graph-end telemetry drain callsite (M3-I1-06).

Round 2 shipped ``agent/telemetry_drain.py`` (M3-I1-03) complete and tested —
and with **no caller**. Its own module docstring says so. This module is the
test for the fix: it does not construct the drain and call it (that proves
nothing about wiring, and ``test_telemetry_drain.py`` already owns the pure
projection); it drives the **real** ``/ask`` / ``/workflow`` / ``/execute``
Flask entrypoints and asserts the route reaches out to the drain **on the
default path**, passing the join keys populated.

The specific defect being guarded against is the sibling's shipped one
(``74c2f3ef`` / ``_git_sha()`` returning ``""``): a join key that is silently
empty. So the load-bearing assertions are that ``DrainContext.trace_id`` (the
``traceId`` join into ``malcolm_ai_traces-*``) is the invocation's real hex id
and that the ``AuditEntry`` rows handed to the drain carry their ``thread_id``
join key — not that *a* call happened.

Two more contracts are pinned here because they are the ones that, if wrong,
turn this wiring from a feature into an incident:

* **Gated** — ``AI_AUDIT_ENABLED`` off (the default) ⇒ the drain is never
  called, so the default request path is unchanged (non-breaking).
* **Never fails the request** — a drain that raises must not 500 ``/ask``.
  OQ-006 accepts telemetry degrading with the cluster for introspection
  *reads*; it does not license a failed write breaking the agent.

Injection style mirrors ``test_routes.py``: a graph seam is set via
``_set_confirm_graph_for_tests`` and the drain function is monkeypatched on the
``routes`` module (it is a module-level import there, so the route resolves the
patched name). No live cluster, no LLM, no OpenSearch.
"""
from __future__ import annotations

import json
import os
import sys
from types import SimpleNamespace

import pytest


_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")
pytest.importorskip("flask")

from flask import Flask  # noqa: E402
from langchain_core.messages import ToolMessage  # noqa: E402

from project.ai import routes as routes_mod  # noqa: E402
from project.ai.agent import tools_registry as tools_registry_mod  # noqa: E402
from project.ai.agent.state import AuditEntry  # noqa: E402
from project.ai.agent.telemetry_drain import (  # noqa: E402
    DrainContext,
    entry_to_doc,
    hash_query,
)
from project.ai.routes import (  # noqa: E402
    _rate_limit_buckets,
    _set_confirm_graph_for_tests,
    ai_bp,
)


# ===========================================================================
# Seams — a graph the route can drive and a drain the route can call, both
# fully under the test's control.
# ===========================================================================


class _Snapshot:
    """Minimal ``graph.get_state`` return: ``.values`` + ``.next``."""

    def __init__(self, values: dict, nxt: tuple = ()):
        self.values = values
        self.next = nxt


class _FakeHandler:
    """Stands in for the ``LangGraphSpanCallbackHandler`` baked into the graph.

    The real handler exposes ``last_trace_id`` after an invoke; the wiring
    reads it off ``graph.config["callbacks"]`` by duck-typing on that
    attribute, so this needs nothing else.
    """

    def __init__(self, trace_id: str | None):
        self.last_trace_id = trace_id


class _FakeGraph:
    """A graph seam that returns a controlled snapshot and carries a handler.

    Drives the real route handlers (``ask_route`` et al.) without a real
    LangGraph: ``invoke`` is a no-op that records its call, ``get_state``
    returns the fixed snapshot, and ``config`` mirrors the production
    ``.with_config({"callbacks": [...]})`` wiring so ``_last_trace_id`` has
    somewhere real to read from.
    """

    def __init__(
        self,
        *,
        audit_trail,
        trace_id: str | None,
        messages=None,
        routing_attempts=None,
        nxt: tuple = (),
        pending_confirmation=None,
    ):
        self._values = {
            "audit_trail": audit_trail,
            "messages": messages or [],
            "routing_attempts": routing_attempts or [],
            "pending_confirmation": pending_confirmation,
        }
        self._next = nxt
        self.config = {
            "configurable": {"thread_id": "wiring-thread"},
            "callbacks": [_FakeHandler(trace_id)],
        }
        self.invocations: list = []

    def invoke(self, state, config=None):
        self.invocations.append((state, config))
        return self._values

    async def ainvoke(self, state, config=None):
        # M4: the route handlers drive the graph with ``ainvoke`` now that
        # ``_tool_executor`` is an async node. Same recording semantics as
        # ``invoke`` so assertions over ``invocations`` are unchanged.
        return self.invoke(state, config)

    def get_state(self, config):
        return _Snapshot(self._values, self._next)


class _DrainSpy:
    """Async stand-in for ``drain_audit_trail`` that records how it was called."""

    def __init__(self, *, raises: BaseException | None = None):
        self.calls: list[dict] = []
        self._raises = raises

    async def __call__(self, entries, ctx=None, **kwargs):
        self.calls.append({"entries": list(entries), "ctx": ctx, "kwargs": kwargs})
        if self._raises is not None:
            raise self._raises
        return {"status": "ok", "shipped": len(self.calls)}


def _entry(thread_id: str = "ask-deadbeef00", tool_name: str = "tool_selector") -> AuditEntry:
    return AuditEntry(
        tool_name=tool_name,
        params={"query": "dns tunneling"},
        result_summary=json.dumps({"outcome": "success", "node_name": "tool_selector"}),
        thread_id=thread_id,
    )


TRACE_ID = "0123456789abcdef0123456789abcdef"


@pytest.fixture(autouse=True)
def _reset_between_tests(monkeypatch):
    """Short-circuit MCP init, reset the graph singleton + rate-limit bucket.

    Mirrors ``test_routes.py``'s autouse fixtures so these route drives are
    hermetic (no MCP/OpenSearch spin-up) and isolated.
    """
    monkeypatch.setattr(routes_mod, "_initialized", True)
    _set_confirm_graph_for_tests(None)
    _rate_limit_buckets.clear()
    yield
    _set_confirm_graph_for_tests(None)
    _rate_limit_buckets.clear()


def _client(graph) -> tuple[Flask, "FlaskClient"]:  # noqa: F821
    app = Flask("test_telemetry_wiring")
    app.register_blueprint(ai_bp, url_prefix="/mapi/ai/v1")
    _set_confirm_graph_for_tests(graph)
    return app, app.test_client()


# ===========================================================================
# _last_trace_id — the join-key reader in isolation
# ===========================================================================


def test_last_trace_id_reads_the_handler_off_the_graph_config():
    """It pulls ``last_trace_id`` out of the graph's bound tracing callback."""
    graph = _FakeGraph(audit_trail=[_entry()], trace_id=TRACE_ID)
    assert routes_mod._last_trace_id(graph) == TRACE_ID


def test_last_trace_id_is_none_when_no_tracing_callback_is_installed():
    """No handler ⇒ the join key is null, never fabricated (tracing disabled)."""

    class _G:
        config = {"configurable": {"thread_id": "t"}}

    assert routes_mod._last_trace_id(_G()) is None


def test_last_trace_id_is_none_when_the_graph_has_no_config():
    """A bare compiled graph (no ``.with_config``) must not blow up the reader."""

    class _G:
        pass

    assert routes_mod._last_trace_id(_G()) is None


# ===========================================================================
# /ask — THE test that matters: real entrypoint, populated join keys
# ===========================================================================


def test_ask_drains_the_audit_trail_with_populated_join_keys(monkeypatch):
    """Drive the real ``/ask`` route; assert it calls the drain with the
    ``traceId`` join key populated from the invocation's handler, the surface
    stamped, and the ``AuditEntry`` rows (carrying the ``thread_id`` join key)
    handed through unchanged.

    This is the anti-``74c2f3ef`` assertion: a wired-but-empty join key is the
    exact defect the sibling shipped, so ``trace_id`` and ``thread_id`` being
    *non-empty and correct* is the point, not merely that a call occurred.
    """
    monkeypatch.setenv("AI_AUDIT_ENABLED", "true")
    spy = _DrainSpy()
    monkeypatch.setattr(routes_mod, "drain_audit_trail", spy)

    entries = [_entry(thread_id="ask-deadbeef00")]
    graph = _FakeGraph(
        audit_trail=entries,
        trace_id=TRACE_ID,
        routing_attempts=[SimpleNamespace(model_id="phi4:14b-q4_K_M")],
    )
    app, client = _client(graph)

    with app.test_request_context():
        resp = client.post("/mapi/ai/v1/ask", json={"query": "show me dns tunneling"})

    assert resp.status_code == 200, resp.get_json()
    assert len(spy.calls) == 1, "the /ask route did not reach the drain"

    call = spy.calls[0]
    ctx = call["ctx"]
    assert isinstance(ctx, DrainContext)
    # traceId join key — populated from the invocation's tracing handler.
    assert ctx.trace_id == TRACE_ID
    # surface + model attribution the fact table needs.
    assert ctx.surface == "ask"
    assert ctx.model_id == "phi4:14b-q4_K_M"
    # thread_id join key — carried on the AuditEntry rows, intact.
    assert [e.thread_id for e in call["entries"]] == ["ask-deadbeef00"]


def _ask_and_capture_ctx(monkeypatch, query: str) -> DrainContext:
    """Drive the real /ask route once (gate on) and return the DrainContext the
    route handed the drain."""
    monkeypatch.setenv("AI_AUDIT_ENABLED", "true")
    spy = _DrainSpy()
    monkeypatch.setattr(routes_mod, "drain_audit_trail", spy)
    graph = _FakeGraph(audit_trail=[_entry()], trace_id=TRACE_ID)
    app, client = _client(graph)
    with app.test_request_context():
        resp = client.post("/mapi/ai/v1/ask", json={"query": query})
    assert resp.status_code == 200, resp.get_json()
    assert len(spy.calls) == 1, "the /ask route did not reach the drain"
    return spy.calls[0]["ctx"]


def test_ask_drains_a_populated_stable_query_hash(monkeypatch):
    """⭐ THE query_hash wiring test: drive the real /ask route and assert the
    drained context carries a populated, stable, correct ``query_hash``.

    Mutation guard: delete ``query_hash=hash_query(query)`` from
    ``_drain_telemetry`` (or the stamp in ``entry_to_doc``) and this fails —
    the hash goes null and the equality assertions break. A wired-but-null
    ``query_hash`` is the same defect species this whole module exists to catch
    (cf. the ``74c2f3ef`` empty-join-key incident).
    """
    ctx = _ask_and_capture_ctx(monkeypatch, "show me dns tunneling")

    # Populated, and exactly the sha256 of the normalized query — not empty,
    # not a guess.
    assert ctx.query_hash == hash_query("show me dns tunneling")
    assert ctx.query_hash is not None
    assert len(ctx.query_hash) == 64

    # End-to-end: the populated hash reaches the DOC the drain would ship.
    doc = entry_to_doc(_entry(), ctx)
    assert doc["query_hash"] == ctx.query_hash
    # And the raw USER QUERY string is nowhere in the shipped document — only
    # its hash rode along. (The doc's params_redacted is the _entry() fixture's
    # tool args, which are unrelated to the /ask query text.)
    assert "show me dns tunneling" not in json.dumps(doc, default=str)


def test_ask_query_hash_is_stable_across_identical_queries(monkeypatch):
    """Same query on two requests -> identical hash (dedup works across runs)."""
    a = _ask_and_capture_ctx(monkeypatch, "list beacons")
    b = _ask_and_capture_ctx(monkeypatch, "list beacons")
    assert a.query_hash == b.query_hash
    assert a.query_hash is not None


def test_ask_query_hash_differs_for_different_queries(monkeypatch):
    """Different queries -> different hashes (no false-positive dedup)."""
    a = _ask_and_capture_ctx(monkeypatch, "list beacons")
    b = _ask_and_capture_ctx(monkeypatch, "show dns tunneling")
    assert a.query_hash != b.query_hash


def test_ask_hashes_the_post_slash_rewrite_form(monkeypatch):
    """A ``/command arg`` query is rewritten to ``arg`` before the graph runs
    (routes.py:265-268); query_hash keys on THAT (what the agent processed),
    so ``/dns show tunneling`` and a bare ``show tunneling`` collide."""
    slashed = _ask_and_capture_ctx(monkeypatch, "/dns show tunneling")
    bare = _ask_and_capture_ctx(monkeypatch, "show tunneling")
    assert slashed.query_hash == bare.query_hash == hash_query("show tunneling")


def test_ask_survives_a_drain_that_raises(monkeypatch):
    """A drain blowing up must NOT fail ``/ask``. Telemetry degrading must
    never degrade the agent (OQ-006 covers reads, not breaking the request)."""
    monkeypatch.setenv("AI_AUDIT_ENABLED", "true")
    spy = _DrainSpy(raises=RuntimeError("opensearch is on fire"))
    monkeypatch.setattr(routes_mod, "drain_audit_trail", spy)

    graph = _FakeGraph(audit_trail=[_entry()], trace_id=TRACE_ID)
    app, client = _client(graph)

    with app.test_request_context():
        resp = client.post("/mapi/ai/v1/ask", json={"query": "anything"})

    # The request path is unaffected...
    assert resp.status_code == 200, resp.get_json()
    # ...and the drain WAS attempted (the exception was swallowed, not skipped).
    assert len(spy.calls) == 1


def test_ask_does_not_drain_when_the_gate_is_off(monkeypatch):
    """Default (``AI_AUDIT_ENABLED`` unset) ⇒ no drain, unchanged behaviour."""
    monkeypatch.delenv("AI_AUDIT_ENABLED", raising=False)
    spy = _DrainSpy()
    monkeypatch.setattr(routes_mod, "drain_audit_trail", spy)

    graph = _FakeGraph(audit_trail=[_entry()], trace_id=TRACE_ID)
    app, client = _client(graph)

    with app.test_request_context():
        resp = client.post("/mapi/ai/v1/ask", json={"query": "anything"})

    assert resp.status_code == 200, resp.get_json()
    assert spy.calls == [], "drain ran with the enablement gate off"


def test_ask_does_not_drain_an_empty_trail(monkeypatch):
    """Nothing accumulated ⇒ nothing shipped (no empty-bulk request)."""
    monkeypatch.setenv("AI_AUDIT_ENABLED", "true")
    spy = _DrainSpy()
    monkeypatch.setattr(routes_mod, "drain_audit_trail", spy)

    graph = _FakeGraph(audit_trail=[], trace_id=TRACE_ID)
    app, client = _client(graph)

    with app.test_request_context():
        resp = client.post("/mapi/ai/v1/ask", json={"query": "anything"})

    assert resp.status_code == 200, resp.get_json()
    assert spy.calls == []


def test_ask_emits_a_null_trace_id_rather_than_fabricating_one(monkeypatch):
    """Tracing disabled (no handler) ⇒ ``trace_id`` is None, still drained.

    The drain must still run — the tool rows are real — but the unmeasured
    join key is an explicit null, per the fork's standing rule, never a guess.
    """
    monkeypatch.setenv("AI_AUDIT_ENABLED", "true")
    spy = _DrainSpy()
    monkeypatch.setattr(routes_mod, "drain_audit_trail", spy)

    graph = _FakeGraph(audit_trail=[_entry()], trace_id=None)
    app, client = _client(graph)

    with app.test_request_context():
        resp = client.post("/mapi/ai/v1/ask", json={"query": "anything"})

    assert resp.status_code == 200, resp.get_json()
    assert len(spy.calls) == 1
    assert spy.calls[0]["ctx"].trace_id is None


# ===========================================================================
# /workflow + /execute — the other two thread-starting entrypoints are wired
# ===========================================================================


def test_workflow_completion_drains_with_the_workflow_surface(monkeypatch):
    """The ``/workflow`` synchronous-completion path reaches the drain."""
    monkeypatch.setenv("AI_AUDIT_ENABLED", "true")
    spy = _DrainSpy()
    monkeypatch.setattr(routes_mod, "drain_audit_trail", spy)

    entries = [_entry(thread_id="workflow-abc123", tool_name="tool_executor")]
    graph = _FakeGraph(audit_trail=entries, trace_id=TRACE_ID)
    app, client = _client(graph)

    with app.test_request_context():
        resp = client.post(
            "/mapi/ai/v1/workflow",
            json={"query": "triage alerts", "workflow_id": "alert_triage"},
        )

    assert resp.status_code == 200, resp.get_json()
    assert len(spy.calls) == 1
    ctx = spy.calls[0]["ctx"]
    assert ctx.surface == "workflow"
    assert ctx.trace_id == TRACE_ID
    assert [e.thread_id for e in spy.calls[0]["entries"]] == ["workflow-abc123"]


def test_execute_completion_drains_with_the_execute_surface(monkeypatch):
    """The ``/execute`` completion path (past the static interrupt) drains."""
    monkeypatch.setenv("AI_EXECUTE_ENABLED", "true")
    monkeypatch.setattr(routes_mod, "AI_EXECUTE_ENABLED", True)
    monkeypatch.setenv("AI_AUDIT_ENABLED", "true")

    # Both the telemetry drain AND the legacy /execute audit log read
    # AI_AUDIT_ENABLED. The legacy log (unrelated to this issue) would reach
    # network on that gate, so stub it to a no-op; the fast-path unknown-tool
    # check needs the tool to be known.
    from project.ai import audit as audit_mod  # noqa: PLC0415

    class _NoopAuditLogger:
        def __init__(self, *a, **k):
            pass

        async def log(self, *a, **k):
            return None

    monkeypatch.setattr(audit_mod, "AuditLogger", _NoopAuditLogger)
    monkeypatch.setattr(
        tools_registry_mod,
        "build_all_tools",
        lambda state=None: [SimpleNamespace(name="opensearch:search")],
    )

    spy = _DrainSpy()
    monkeypatch.setattr(routes_mod, "drain_audit_trail", spy)

    entries = [_entry(thread_id="execute-xyz789", tool_name="tool_executor")]
    graph = _FakeGraph(
        audit_trail=entries,
        trace_id=TRACE_ID,
        messages=[
            ToolMessage(
                content=json.dumps({"rows": [{"id": "a"}]}),
                tool_call_id="m3-i1-06",
                name="opensearch:search",
            )
        ],
        pending_confirmation=None,
        nxt=(),
    )
    app, client = _client(graph)

    resp = client.post(
        "/mapi/ai/v1/execute",
        json={"tool": "opensearch:search", "params": {"query": "*"}},
    )

    assert resp.status_code == 200, resp.get_json()
    assert len(spy.calls) == 1
    ctx = spy.calls[0]["ctx"]
    assert ctx.surface == "execute"
    assert ctx.trace_id == TRACE_ID
    assert [e.thread_id for e in spy.calls[0]["entries"]] == ["execute-xyz789"]
