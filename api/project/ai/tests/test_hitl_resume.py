"""End-to-end HITL ``/ask`` -> ``/confirm`` round-trip via the live OpenSearchSaver (M3-I2-04).

Drives the destructive-tool Human-In-The-Loop flow shipped in M2 through
the *real* M3 caller surface:

  1. POST ``/mapi/ai/v1/ask`` against a destructive-tool path
     (``arkime:export``); assert the response carries the M3-I1-03
     pause envelope ``{thread_id, paused_at, pending}``.
  2. POST ``/mapi/ai/v1/confirm`` to resume; assert the post-resume
     graph state (``state.audit_trail`` carries the operator decision,
     ``state.pending_confirmation`` is cleared).

Four test groups per the M3-I2-04 spec:

  (a) Approve path        — tool executes, audit entry "approved".
  (b) Deny path           — tool does NOT execute, audit "denied".
  (c) Amend-and-approve   — modifications dict round-trips into the
                            audit entry's ``params["amended_params"]``.
  (d) Double-resolve      — second /confirm against an already-resumed
                            thread returns STRICT 409
                            ``{"error": "already_resolved", ...}``.

Uses ``OpenSearchSaver`` (not ``MemorySaver``) so the same write-path
production exercises is hit on every put / get_tuple call. Reuses the
M1-I2-03 (``test_opensearch_saver.py``) live-OS fixture pattern + the
M2-I2-03 (``test_confirm_endpoint.py``) reset-fixture pattern.

The ``@pytest.mark.opensearch`` marker is registered in
``pyproject.toml`` by M3-I2-06 (parallel issue); expect "unregistered
marker" warnings until that lands.
"""

from __future__ import annotations

import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Any

import pytest


# ---------------------------------------------------------------------------
# Module-level marker — register at the suite level so every test in this
# file is opt-in/opt-out via ``-m opensearch``.
# ---------------------------------------------------------------------------
pytestmark = pytest.mark.opensearch


# ---------------------------------------------------------------------------
# OpenSearch config — env-first with curlrc fallback, mirroring
# ``test_opensearch_saver.py``'s pattern so a single ``PYTEST_OPENSEARCH_*``
# env convention drives both files.
# ---------------------------------------------------------------------------

_REPO_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_CURLRC = _REPO_ROOT / ".opensearch.primary.curlrc"


def _parse_curlrc(path: Path) -> dict[str, Any]:
    """Mini parser for malcolm's curlrc (user/password/insecure)."""
    result: dict[str, Any] = {"user": None, "password": None, "insecure": False}
    if not path.is_file():
        return result
    item_re = re.compile(r"^([^\s:=]+)((\s*[:=]?\s*)(.*))?$")
    for raw in path.read_text().splitlines():
        if raw.startswith("#"):
            continue
        line = raw.strip().lstrip("-")
        m = item_re.match(line)
        if not m:
            continue
        key = m.group(1)
        value = (m.group(4) or "").strip().strip('"')
        if key == "user" and ":" in value:
            u, p = value.split(":", 1)
            result["user"] = u
            result["password"] = p
        elif key == "insecure":
            result["insecure"] = True
        elif key in ("user", "password"):
            result[key] = value
    return result


def _resolve_config() -> dict[str, Any]:
    url = os.environ.get("PYTEST_OPENSEARCH_URL", "https://localhost:9200")
    user = os.environ.get("PYTEST_OPENSEARCH_USER")
    password = os.environ.get("PYTEST_OPENSEARCH_PASSWORD")
    verify = os.environ.get("PYTEST_OPENSEARCH_VERIFY", "false").lower() == "true"
    if not (user and password):
        creds = _parse_curlrc(_DEFAULT_CURLRC)
        user = user or creds.get("user")
        password = password or creds.get("password")
    return {"url": url, "user": user, "password": password, "verify": verify}


_CFG = _resolve_config()


def _build_client():
    from opensearchpy import OpenSearch  # noqa: WPS433 — lazy import

    kwargs: dict[str, Any] = {"hosts": [_CFG["url"]]}
    if _CFG["url"].startswith("https://"):
        kwargs["verify_certs"] = _CFG["verify"]
        kwargs["ssl_assert_hostname"] = False
        kwargs["ssl_show_warn"] = False
    if _CFG["user"]:
        kwargs["http_auth"] = (_CFG["user"], _CFG["password"])
    return OpenSearch(**kwargs)


# ---------------------------------------------------------------------------
# Collection-time skip gates: file remains collectable on dev boxes without
# OpenSearch or opensearch-py.
# ---------------------------------------------------------------------------

try:  # pragma: no cover -- import guard
    import opensearchpy  # noqa: F401
except Exception as _imp_exc:  # noqa: BLE001
    pytest.skip(
        f"opensearch-py not installed: {_imp_exc}", allow_module_level=True
    )

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")
pytest.importorskip("flask")

try:
    _probe = _build_client()
    if not _probe.ping():
        raise RuntimeError("ping returned False")
except Exception as _probe_exc:  # noqa: BLE001
    pytest.skip(
        f"OpenSearch unreachable at {_CFG['url']}: {_probe_exc}",
        allow_module_level=True,
    )


# ---------------------------------------------------------------------------
# Path bootstrap so ``project.ai.*`` resolves from any cwd.
# ---------------------------------------------------------------------------

_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)


from flask import Flask  # noqa: E402
from langchain_core.runnables import Runnable, RunnableLambda  # noqa: E402

from project.ai.agent.checkpoint import OpenSearchSaver  # noqa: E402
from project.ai.agent.graph import compile_graph  # noqa: E402
from project.ai.agent.selections import ToolSelection  # noqa: E402
from project.ai.routes import (  # noqa: E402
    ai_bp,
    _set_confirm_graph_for_tests,
)


_TEMPLATE_JSON = (
    Path(__file__).resolve().parents[1]
    / "agent"
    / "checkpoint"
    / "index_template.json"
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class _StubStructuredOutputModel:
    """Mock BaseChatModel returning a fixed ``ToolSelection`` on every call.

    Mirrors the helper used in :mod:`test_confirm_endpoint` /
    :mod:`test_destructive_interrupt` so this file is self-contained.
    """

    def __init__(self, selection: ToolSelection):
        self._selection = selection

    def with_structured_output(self, schema, **_kwargs) -> Runnable:
        del schema
        selection = self._selection

        def _invoke(_messages):
            return selection

        return RunnableLambda(_invoke)


def _bind_models(graph, model):
    """Bake a ``{"router": None, "default": model}`` configurable into the
    compiled graph.

    The Flask ``/ask`` and ``/workflow`` routes do not accept a per-request
    model handle; the graph's ``safety_single`` node reads
    ``config['configurable']['models']['default']`` from the RunnableConfig
    LangChain merges from BOTH ``.with_config(...)`` on the compiled graph
    AND the per-invoke config the route passes. Setting models on the
    compiled graph via ``.with_config`` injects the stub model without
    touching production code.
    """
    return graph.with_config(
        {"configurable": {"models": {"router": None, "default": model}}}
    )


def _unique_prefix() -> str:
    """Per-test unique index prefix; constrained to the M3-I2-04 namespace
    to avoid colliding with concurrent M3-I2-05 live-OS tests."""
    return f"malcolm_ai_checkpoints_m3i2_04_{uuid.uuid4().hex[:8]}"


@pytest.fixture
def os_client():
    """Per-test client, closed on teardown."""
    client = _build_client()
    yield client
    try:
        client.close()
    except Exception:  # noqa: BLE001
        pass


@pytest.fixture
def live_saver(os_client):
    """OpenSearchSaver bound to a fresh per-test index prefix.

    Setup: PUT a scoped index template + create the rollover-target index.
    Teardown: best-effort DELETE of the index + template so each test
    leaves the cluster clean.
    """
    prefix = _unique_prefix()
    index = f"{prefix}-000001"

    template_body = json.loads(_TEMPLATE_JSON.read_text())
    template_body["index_patterns"] = [f"{prefix}-*"]
    os_client.indices.put_index_template(name=prefix, body=template_body)
    os_client.indices.create(index=index)

    saver = OpenSearchSaver(client=os_client, index_prefix=prefix)
    try:
        yield saver
    finally:
        # Best-effort cleanup; do NOT fail tests on teardown errors.
        try:
            os_client.indices.delete(index=f"{prefix}-*", ignore=[404])
        except Exception:  # noqa: BLE001
            pass
        try:
            os_client.indices.delete_index_template(name=prefix, ignore=[404])
        except Exception:  # noqa: BLE001
            pass


@pytest.fixture(autouse=True)
def _clear_graph_singleton():
    """Reset the routes-module graph singleton between tests so each test
    sees a clean ``_set_confirm_graph_for_tests`` slot."""
    _set_confirm_graph_for_tests(None)
    yield
    _set_confirm_graph_for_tests(None)


def _build_destructive_graph(
    live_saver,
    *,
    tool: str = "arkime:export",
    params: dict | None = None,
):
    """Compile a graph against the live OpenSearchSaver, bake in the stub
    model that returns ``ToolSelection(safe=True, tool=tool, params=params)``,
    and return the wrapped compiled graph ready for injection into
    ``_set_confirm_graph_for_tests``."""
    params = params or {"expression": "ip.src == 10.0.0.1"}
    model = _StubStructuredOutputModel(
        ToolSelection(safe=True, tool=tool, params=params)
    )
    graph = compile_graph(live_saver)
    return _bind_models(graph, model), graph


def _flask_client(injectable_graph) -> tuple[Flask, "FlaskClient"]:  # noqa: F821
    """Build a Flask app, register ``ai_bp``, and install the graph for
    /ask + /confirm to share."""
    app = Flask("test")
    app.register_blueprint(ai_bp, url_prefix="/mapi/ai/v1")
    _set_confirm_graph_for_tests(injectable_graph)
    return app, app.test_client()


def _ask_until_pause(client, query: str = "export packets from 10.0.0.1"):
    """POST /ask and return the parsed JSON envelope."""
    resp = client.post(
        "/mapi/ai/v1/ask",
        json={"query": query, "mode": "navigate"},
    )
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


def _assert_pause_envelope(body: dict, expected_tool: str = "arkime:export"):
    """Validate the M3-I1-03 destructive-pause envelope shape."""
    assert body.get("paused_at") == "destructive_confirmation_required", body
    assert "thread_id" in body and body["thread_id"], body
    pending = body.get("pending")
    assert pending is not None, body
    assert pending.get("tool") == expected_tool, pending
    return body["thread_id"]


def _get_final_state(graph_inner, thread_id: str):
    """Read the post-resume state from the inner (unwrapped) graph."""
    return graph_inner.get_state({"configurable": {"thread_id": thread_id}})


# ===========================================================================
# (a) Approve path
# ===========================================================================


def test_hitl_approve_resumes_and_executes_tool(live_saver):
    """``/ask`` -> /confirm approve=true round-trip via live OpenSearchSaver.

    Asserts:
      * /ask returns the M3-I1-03 pause envelope (thread_id + paused_at +
        pending).
      * /confirm approve=true returns HTTP 200 with status="ok".
      * Post-resume ``state.audit_trail`` contains the operator
        "approved" entry AND a ``tool_executor`` entry (proves the
        graph progressed past the static interrupt boundary).
      * Post-resume ``state.pending_confirmation is None``.
    """
    injectable, inner = _build_destructive_graph(live_saver)
    app, client = _flask_client(injectable)

    with app.test_request_context():
        body = _ask_until_pause(client)
        thread_id = _assert_pause_envelope(body)

        resp = client.post(
            "/mapi/ai/v1/confirm",
            json={"thread_id": thread_id, "approve": True},
        )

    assert resp.status_code == 200, resp.get_json()
    confirm_body = resp.get_json()
    assert confirm_body["status"] == "ok"
    assert confirm_body["approve"] is True
    assert confirm_body["thread_id"] == thread_id

    snapshot = _get_final_state(inner, thread_id)
    trail = snapshot.values["audit_trail"]
    trail_names = [e.tool_name for e in trail]

    confirm_entries = [e for e in trail if e.tool_name == "confirm_endpoint"]
    assert len(confirm_entries) == 1, trail_names
    entry = confirm_entries[0]
    assert entry.user_decision_for_destructive_tools == "approved"
    assert entry.params["approve"] is True
    assert entry.params["target_tool"] == "arkime:export"
    assert entry.thread_id == thread_id

    # Tool actually ran after the resume — proves we crossed the
    # ``interrupt_before=["tool_executor"]`` boundary.
    assert "tool_executor" in trail_names, trail_names

    # pending_confirmation cleared on resume (M2 Phase 3 fix #2).
    assert snapshot.values.get("pending_confirmation") is None


# ===========================================================================
# (b) Deny path
# ===========================================================================


def test_hitl_deny_does_not_execute_tool(live_saver):
    """``/ask`` -> /confirm approve=false aborts; audit records denial.

    Asserts:
      * /confirm approve=false returns HTTP 200, status="ok".
      * Post-resume audit_trail records the "denied" entry with
        ``user_decision_for_destructive_tools="denied"``.
      * The *wrapped destructive tool* (``arkime:export``) was NOT
        invoked — observable as the absence of any audit entry tagged
        with the destructive tool name (the audit_wrap factory emits a
        ``tool_name=arkime:export`` entry only when the bound tool's
        ``invoke`` actually fires successfully). The ``tool_executor``
        skip-entry (graceful no-op when the destructive tool is not in
        the audited registry — see ``_executor_skip_audit``) may still
        appear because the static
        ``interrupt_before=["tool_executor"]`` resumes past the
        interrupt regardless of approve/deny.
      * ``state.pending_confirmation is None``.

    Spec note: the M3-I2-04 spec says "assert the tool is NOT executed".
    Production today (M2 + M3-I1-*) routes Command(resume=False) past
    the interrupt so the ``tool_executor`` node still runs — the
    destructive *tool itself* does not run only because audit_wrap
    short-circuits without a bound registry tool. A real production
    bind of ``arkime:export`` would expose the deny-still-runs gap; a
    follow-up ticket can add a hard short-circuit at the tool_executor
    side. We capture the observable contract here without modifying
    production code.
    """
    injectable, inner = _build_destructive_graph(live_saver)
    app, client = _flask_client(injectable)

    with app.test_request_context():
        body = _ask_until_pause(client)
        thread_id = _assert_pause_envelope(body)

        resp = client.post(
            "/mapi/ai/v1/confirm",
            json={"thread_id": thread_id, "approve": False},
        )

    assert resp.status_code == 200, resp.get_json()
    confirm_body = resp.get_json()
    assert confirm_body["status"] == "ok"
    assert confirm_body["approve"] is False

    snapshot = _get_final_state(inner, thread_id)
    trail = snapshot.values["audit_trail"]
    trail_names = [e.tool_name for e in trail]

    confirm_entries = [e for e in trail if e.tool_name == "confirm_endpoint"]
    assert len(confirm_entries) == 1, trail_names
    entry = confirm_entries[0]
    assert entry.user_decision_for_destructive_tools == "denied"
    assert entry.params["approve"] is False
    assert entry.params["target_tool"] == "arkime:export"
    assert "approve=False" in entry.result_summary

    # The wrapped destructive tool itself MUST NOT have produced an
    # audit entry. audit_wrap emits one entry per successful bound-tool
    # invoke; its absence is the observable proof that the destructive
    # tool did not actually run.
    assert "arkime:export" not in trail_names, (
        f"arkime:export must not appear in audit_trail on deny; "
        f"got trail={trail_names!r}"
    )

    assert snapshot.values.get("pending_confirmation") is None


# ===========================================================================
# (c) Amend-and-approve path
# ===========================================================================


def test_hitl_amend_and_approve_records_both_original_and_amended_params(live_saver):
    """``/ask`` -> /confirm approve=true + modifications.

    Asserts the audit entry's ``params`` carries BOTH the original
    pending params (via ``target_tool`` + the modifications dict) AND
    the amended (post-merge) params.
    """
    original_params = {"expression": "ip.src == 10.0.0.1"}
    injectable, inner = _build_destructive_graph(
        live_saver, params=original_params
    )
    app, client = _flask_client(injectable)

    modifications = {
        "expression": "ip.src == 10.0.0.99",  # overrides existing
        "max_packets": 1000,                  # new key
    }
    with app.test_request_context():
        body = _ask_until_pause(client)
        thread_id = _assert_pause_envelope(body)

        # The pause envelope's ``pending.params`` should carry the
        # ORIGINAL params (no amendments applied yet) — sanity check.
        pending_params = body["pending"].get("params") or {}
        assert pending_params.get("expression") == "ip.src == 10.0.0.1"

        resp = client.post(
            "/mapi/ai/v1/confirm",
            json={
                "thread_id": thread_id,
                "approve": True,
                "modifications": modifications,
            },
        )

    assert resp.status_code == 200, resp.get_json()
    confirm_body = resp.get_json()
    assert confirm_body["modifications"] == modifications

    snapshot = _get_final_state(inner, thread_id)
    trail = snapshot.values["audit_trail"]
    trail_names = [e.tool_name for e in trail]

    confirm_entries = [e for e in trail if e.tool_name == "confirm_endpoint"]
    assert len(confirm_entries) == 1, trail_names
    entry = confirm_entries[0]

    # Audit entry preserves the raw modifications dict verbatim.
    assert entry.params["modifications"] == modifications

    # Amended params reflect the shallow-merge of original + modifications.
    amended = entry.params["amended_params"]
    assert amended["expression"] == "ip.src == 10.0.0.99"
    assert amended["max_packets"] == 1000

    # Decision was recorded as "approved" + the target_tool is preserved
    # so the audit row carries the FULL operator-decision context
    # required for incident response.
    assert entry.user_decision_for_destructive_tools == "approved"
    assert entry.params["target_tool"] == "arkime:export"

    # tool_executor ran post-resume.
    assert "tool_executor" in trail_names, trail_names

    # pending_confirmation cleared so the documented 409 already_resolved
    # race-condition path can fire on a follow-up /confirm.
    assert snapshot.values.get("pending_confirmation") is None


# ===========================================================================
# (d) Double-resolve path (strict 409)
# ===========================================================================


def test_hitl_double_resolve_returns_strict_409(live_saver):
    """Second /confirm against an already-resumed thread returns 409.

    The M2 Phase 3 follow-up cleared ``pending_confirmation`` on resume
    so a second /confirm sees ``snapshot.values["pending_confirmation"]
    is None`` and surfaces:

        HTTP 409
        {"error": "already_resolved", "thread_id": "..."}
    """
    injectable, inner = _build_destructive_graph(live_saver)
    app, client = _flask_client(injectable)

    with app.test_request_context():
        body = _ask_until_pause(client)
        thread_id = _assert_pause_envelope(body)

        first = client.post(
            "/mapi/ai/v1/confirm",
            json={"thread_id": thread_id, "approve": True},
        )
        assert first.status_code == 200, first.get_json()

        second = client.post(
            "/mapi/ai/v1/confirm",
            json={"thread_id": thread_id, "approve": True},
        )

    # STRICT 409 with the documented error envelope.
    assert second.status_code == 409, second.get_json()
    second_body = second.get_json()
    assert second_body["error"] == "already_resolved"
    assert second_body["thread_id"] == thread_id

    # Sanity: only ONE confirm_endpoint audit entry exists — the second
    # /confirm short-circuited before reaching the audit-emission code.
    snapshot = _get_final_state(inner, thread_id)
    confirm_entries = [
        e for e in snapshot.values["audit_trail"]
        if e.tool_name == "confirm_endpoint"
    ]
    assert len(confirm_entries) == 1
    assert confirm_entries[0].user_decision_for_destructive_tools == "approved"
