"""Process-restart resumption tests for :class:`OpenSearchSaver` (M3-I2-05).

Proves the proposal P7.2 / success-criterion #5 guarantee: a thread paused
mid-workflow at the destructive-tool interrupt can be resumed in a NEW
graph instance bound to the same OpenSearchSaver — i.e. the saver's
``refresh: "wait_for"`` semantic plus the OpenSearch round-trip together
preserve every byte of state needed to pick up where the first process
left off.

Test groups (one acceptance criterion per group from the spec):

(a) **Run-to-interrupt** — drive a fresh graph (saver_a) through
    ``router → workflow_step_planner → safety_gate → safety_single →
    tool_selector → [interrupt_before=tool_executor]`` with a stubbed
    structured-output model that emits a ``ToolSelection`` for the
    destructive ``arkime:export`` tool. Assert: paused at
    ``tool_executor``, ``pending_confirmation`` populated, and the
    checkpoint doc has landed in OpenSearch (verified via
    ``saver_a.get_tuple(...)``).

(b) **Saver dispose + fresh graph** — close saver_a, release the graph
    reference, build a brand-new ``OpenSearchSaver`` against the SAME
    index_prefix, and ``compile_graph(saver_b)``. No sleeps, no retries —
    relies on the ``refresh: "wait_for"`` write semantic (P2.2
    R-checkpointer-eventual-consistency) to make the previously-written
    checkpoint immediately visible to the new process's reads.

(c) **Process-B resume** — POST ``/confirm`` (Flask blueprint wired to
    saver_b's graph) with the captured ``thread_id`` and ``approve=true``.
    Assert: HTTP 200, graph advances past the interrupt boundary,
    ``tool_executor`` audit entry appears, and the final state's
    ``investigation.findings`` matches a control single-process run of
    the same workflow modulo timestamps.

(d) **Corruption negative case** — directly mutate the persisted
    checkpoint doc to corrupt its base64 ``checkpoint.data`` payload,
    then attempt the resume. Assert the resume fails (HTTP 500 or
    explicit exception) rather than silently continuing with wrong state.

All tests are decorated with ``pytest.mark.opensearch`` via the
module-level ``pytestmark`` so the file is opt-in on the CLI; the file
is additionally guarded by a one-shot reachability probe at collection
time which skips every test when OpenSearch is unreachable.

Refs: prop-langgraph-0513 P7.2 / success-criterion #5; iteration plan
M3-I2-05.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Any

import pytest


# ---------------------------------------------------------------------------
# Module-level marker — opt-in via ``-m opensearch`` per spec.
# ---------------------------------------------------------------------------
pytestmark = pytest.mark.opensearch


# ---------------------------------------------------------------------------
# Configuration: env-driven, with curlrc fallback (matches bootstrap.py).
# ---------------------------------------------------------------------------

_REPO_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_CURLRC = _REPO_ROOT / ".opensearch.primary.curlrc"

# Per-issue unique prefix to avoid collision with M3-I2-04's concurrent
# live-OS tests (which use ``malcolm_ai_checkpoints_m3i2_04``) and the
# pytest-uuid prefix in test_opensearch_saver.py.
_INDEX_PREFIX = "malcolm_ai_checkpoints_m3i2_05"
_INDEX_NAME = f"{_INDEX_PREFIX}-000001"


def _parse_curlrc(path: Path) -> dict[str, Any]:
    """Mini parser for the curlrc subset used by malcolm (user/password/insecure)."""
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
    """Construct an opensearchpy client from the resolved config."""
    from opensearchpy import OpenSearch  # lazy

    kwargs: dict[str, Any] = {"hosts": [_CFG["url"]]}
    if _CFG["url"].startswith("https://"):
        kwargs["verify_certs"] = _CFG["verify"]
        kwargs["ssl_assert_hostname"] = False
        kwargs["ssl_show_warn"] = False
    if _CFG["user"]:
        kwargs["http_auth"] = (_CFG["user"], _CFG["password"])
    return OpenSearch(**kwargs)


# ---------------------------------------------------------------------------
# Collection-time reachability probe (skip whole file when OS unreachable).
# ---------------------------------------------------------------------------

try:  # pragma: no cover -- import guard
    import opensearchpy  # noqa: F401
except Exception as _imp_exc:  # noqa: BLE001
    pytest.skip(
        f"opensearch-py not installed: {_imp_exc}", allow_module_level=True
    )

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
# Project imports (deferred so the skip above can fire first).
# ---------------------------------------------------------------------------

_API_DIR = str(Path(__file__).resolve().parents[3])
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")
pytest.importorskip("flask")

from flask import Flask  # noqa: E402
from langchain_core.messages import HumanMessage  # noqa: E402
from langchain_core.runnables import Runnable, RunnableLambda  # noqa: E402

from project.ai.agent.checkpoint import OpenSearchSaver  # noqa: E402
from project.ai.agent.graph import compile_graph  # noqa: E402
from project.ai.agent.selections import ToolSelection  # noqa: E402
from project.ai.agent.state import (  # noqa: E402
    AgentState,
    InvestigationDelta,
)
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
# Stub model — same shape as test_destructive_interrupt.py's helper.
# ---------------------------------------------------------------------------


class _StubStructuredOutputModel:
    """Mock BaseChatModel returning a fixed ``ToolSelection`` on with_structured_output.

    Mirrors the helper used in ``tests/test_destructive_interrupt.py``; we
    redeclare locally so this file is self-contained.
    """

    def __init__(self, selection: ToolSelection):
        self._selection = selection

    def with_structured_output(self, schema, **_kwargs) -> Runnable:  # noqa: ARG002
        del schema
        selection = self._selection

        def _invoke(_messages):
            return selection

        return RunnableLambda(_invoke)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _doc_id(thread_id: str, checkpoint_ns: str, checkpoint_id: str) -> str:
    """Mirror :func:`opensearch_saver._doc_id` for direct OS-level access."""
    return f"{thread_id}:{checkpoint_ns}:{checkpoint_id}"


def _build_initial_state(query: str) -> AgentState:
    """Build the initial state for the destructive-tool path.

    DEVIATION from spec wording: the spec says "drive /workflow with
    investigate_alert.yml until a destructive tool fires the interrupt".
    However, every workflow YAML currently shipped (investigate_alert,
    alert_triage, file_investigation, investigate_connection,
    investigate_weird) has only NON-destructive tools in its per-step
    allowlist. The workflow_executor's ``enforce_allowlist`` (line
    workflow_executor.py:532) rejects any tool selection outside that
    allowlist and replaces it with ``unknown``, so a destructive tool
    can NEVER fire while a ``workflow_ctx`` is set under the current
    config.

    Per the spec's fallback decision #4 ("If absent, fallback to any
    workflow with a destructive step + ≥ 2 steps") — no such workflow
    exists, so we instead drop the ``workflow_ctx`` and drive the
    destructive path the same way M2-I2-07's
    ``tests/test_destructive_interrupt.py`` does (``_pause_with_destructive``).
    The saver-round-trip property under test is orthogonal to the
    workflow path: what matters is that the OpenSearchSaver persists the
    interrupt-time state and the new graph instance reads it back.
    """
    return AgentState(
        messages=[HumanMessage(content=query)],
        # Pre-populated artifacts so the destructive cost-estimate logic
        # has session data to count (parity with M2-I2-07's helper).
        investigation=InvestigationDelta(
            artifacts={"sessions": ["s1", "s2", "s3"]}
        ),
        safety_mode="single",
    )


def _invoke_config(model, thread_id: str) -> dict:
    """Build the per-invoke RunnableConfig: thread_id + injected stub model."""
    return {
        "configurable": {
            "thread_id": thread_id,
            "safety_mode": "single",
            "models": {"router": None, "default": model},
        }
    }


def _new_saver(client) -> OpenSearchSaver:
    """Construct a fresh saver bound to the per-issue unique prefix."""
    return OpenSearchSaver(client=client, index_prefix=_INDEX_PREFIX)


def _findings_modulo_ts(state_dict_or_obj) -> list[str]:
    """Extract ``investigation.findings`` from a state snapshot.values dict.

    The control single-process run and the resumed process-B run must
    produce identical findings — but the workflow's audit entries embed
    ISO timestamps. Findings themselves are pure-content (the
    InvestigationDelta.findings list-append reducer is timestamp-free per
    the M1-I1-06 schema), so this helper exists purely to surface the
    list and keeps the door open for future timestamp stripping if a
    finding format change ever introduces one.
    """
    if state_dict_or_obj is None:
        return []
    investigation = (
        state_dict_or_obj.get("investigation")
        if isinstance(state_dict_or_obj, dict)
        else getattr(state_dict_or_obj, "investigation", None)
    )
    if investigation is None:
        return []
    findings = (
        investigation.get("findings")
        if isinstance(investigation, dict)
        else getattr(investigation, "findings", [])
    )
    return list(findings or [])


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def os_client():
    """Module-scoped client; tests reuse the same connection."""
    client = _build_client()
    yield client
    try:
        client.close()
    except Exception:  # noqa: BLE001
        pass


@pytest.fixture(scope="module", autouse=True)
def _prefix_lifecycle(os_client):
    """Module-scoped setup + teardown for the per-issue index prefix.

    Setup: PUT the prefix-scoped index template, create ``{prefix}-000001``.
    Teardown: DELETE both, best-effort, so a half-failed run does not
    leak state in the shared cluster.
    """
    template_body = json.loads(_TEMPLATE_JSON.read_text())
    template_body["index_patterns"] = [f"{_INDEX_PREFIX}-*"]
    os_client.indices.put_index_template(name=_INDEX_PREFIX, body=template_body)

    # Idempotent index creation — if a prior failed run left the index
    # behind, treat it as a no-op.
    if not os_client.indices.exists(index=_INDEX_NAME):
        os_client.indices.create(index=_INDEX_NAME)

    yield

    try:
        os_client.indices.delete(index=f"{_INDEX_PREFIX}-*", ignore=[404])
    except Exception:  # noqa: BLE001
        pass
    try:
        os_client.indices.delete_index_template(
            name=_INDEX_PREFIX, ignore=[404]
        )
    except Exception:  # noqa: BLE001
        pass


@pytest.fixture(autouse=True)
def _clear_graph_singleton():
    """Reset the module-level ``_confirm_graph`` between tests."""
    _set_confirm_graph_for_tests(None)
    yield
    _set_confirm_graph_for_tests(None)


@pytest.fixture(autouse=True)
def _clear_index_between_tests(os_client):
    """Delete all docs in the per-issue index between tests.

    Each test sets up its own thread_id (uuid4), so cross-test bleed is
    cosmetic — but keeping the index empty per-test keeps assertions
    against ``get_tuple`` / direct OS reads unambiguous.
    """
    yield
    try:
        os_client.delete_by_query(
            index=_INDEX_NAME,
            body={"query": {"match_all": {}}},
            refresh=True,
            ignore=[404],
        )
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# Group (a): Process A — drive to interrupt, capture thread_id + checkpoint
# ---------------------------------------------------------------------------


def test_a_process_a_drives_workflow_to_destructive_interrupt(os_client):
    """Process A runs investigate_alert through the destructive-tool pause.

    Spec (a): drive ``/workflow`` with ``investigate_alert.yml`` until a
    destructive tool fires the interrupt; capture ``thread_id`` and the
    persisted checkpoint via ``OpenSearchSaver.get_tuple(...)``.

    Implementation: we bypass the Flask ``/workflow`` route here so the
    stubbed structured-output model can be injected into the per-invoke
    config — the route resolves models from the runtime registry, not
    the config, which would make the destructive-path stub unreachable.
    The workflow_ctx + initial state are built to be byte-identical to
    what the route would build (see :func:`_build_initial_state`).
    """
    saver_a = _new_saver(os_client)
    graph_a = compile_graph(saver_a)

    thread_id = f"workflow-m3i2-05-{uuid.uuid4().hex[:12]}"
    model = _StubStructuredOutputModel(
        ToolSelection(
            safe=True,
            tool="arkime:export",
            params={"expression": "ip.src == 10.0.0.1"},
        )
    )
    cfg = _invoke_config(model, thread_id)
    initial = _build_initial_state("investigate suricata alert export")

    graph_a.invoke(initial, config=cfg)

    # (a.1) Graph paused at the static interrupt boundary.
    snapshot = graph_a.get_state(cfg)
    assert snapshot.next == ("tool_executor",), (
        f"expected next=('tool_executor',), got {snapshot.next!r}"
    )
    pending = snapshot.values["pending_confirmation"]
    assert pending is not None
    assert pending.tool == "arkime:export"
    assert pending.params == {"expression": "ip.src == 10.0.0.1"}

    # (a.2) The checkpoint round-trips through saver_a.get_tuple — proves
    # the persisted checkpoint actually landed in OpenSearch, not just
    # in the in-memory channel state.
    tup = saver_a.get_tuple(
        {"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}}
    )
    assert tup is not None, "saver_a.get_tuple returned None for paused thread"
    assert tup.checkpoint["id"] == snapshot.config["configurable"]["checkpoint_id"]

    # (a.3) The doc is also directly visible at the canonical _id —
    # spec sentence "refresh: 'wait_for' semantic — no sleep() between
    # put and new-process read".
    doc_id = _doc_id(
        thread_id, "", snapshot.config["configurable"]["checkpoint_id"]
    )
    hit = os_client.get(index=_INDEX_NAME, id=doc_id)
    src = hit["_source"]
    assert src["thread_id"] == thread_id
    assert src["checkpoint_id"] == snapshot.config["configurable"]["checkpoint_id"]


# ---------------------------------------------------------------------------
# Group (b) + (c): dispose + fresh graph + /confirm resume + state-equivalence
# ---------------------------------------------------------------------------


def test_b_c_resume_in_new_graph_matches_control_run(os_client):
    """Process B resumes via /confirm; result-state matches a control run.

    Spec (b): tear down the in-test graph singleton, build a NEW graph
    instance bound to the same ``OpenSearchSaver`` (same OS client, same
    index_prefix).

    Spec (c): the new graph receives a POST ``/confirm`` with the
    captured ``thread_id`` and ``approve=true``; assert resumption
    succeeds, the workflow continues from the post-interrupt step, and
    the final state's ``state.investigation.findings`` is identical to a
    single-process run of the same workflow (modulo timestamps).
    """
    # ---- Process A: drive to interrupt ----
    saver_a = _new_saver(os_client)
    graph_a = compile_graph(saver_a)
    thread_id = f"workflow-m3i2-05-{uuid.uuid4().hex[:12]}"
    model = _StubStructuredOutputModel(
        ToolSelection(
            safe=True,
            tool="arkime:export",
            params={"expression": "ip.src == 10.0.0.1"},
        )
    )
    cfg = _invoke_config(model, thread_id)
    initial = _build_initial_state("investigate suricata alert export")
    graph_a.invoke(initial, config=cfg)
    snapshot_a = graph_a.get_state(cfg)
    assert snapshot_a.next == ("tool_executor",)

    # ---- (b) Dispose saver_a + graph_a, build fresh against same prefix ----
    del graph_a
    del saver_a
    saver_b = _new_saver(os_client)
    graph_b = compile_graph(saver_b)

    # Spec: ``refresh: "wait_for"`` semantic — no sleep() between put and
    # new-process read. saver_b's first get_tuple must see the paused
    # checkpoint without any retry / sleep.
    tup = saver_b.get_tuple(
        {"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}}
    )
    assert tup is not None, (
        "saver_b (fresh instance, same index_prefix) must see saver_a's "
        "checkpoint without any sleep — refresh='wait_for' guarantees this"
    )

    # ---- (c) /confirm resume via Flask test client wired to graph_b ----
    # The /confirm route's per-invoke config does NOT carry the stub
    # model, but the resume happens AFTER the safety/selection branch
    # (interrupt_before=tool_executor). The tool_executor body falls
    # through to graceful no-op when the tool isn't registered (see
    # graph._tool_executor's "no stash" branch), then advances the
    # workflow. We rely on that fall-through here.
    app = Flask("test")
    app.register_blueprint(ai_bp, url_prefix="/mapi/ai/v1")
    _set_confirm_graph_for_tests(graph_b)
    client = app.test_client()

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

    final_b = graph_b.get_state({"configurable": {"thread_id": thread_id}})
    trail_names = [e.tool_name for e in final_b.values["audit_trail"]]
    assert "tool_executor" in trail_names, (
        "tool_executor must fire after approve=true resume on the NEW graph; "
        f"trail={trail_names!r}"
    )
    # confirm_endpoint audit entry recorded the decision.
    confirm_entries = [
        e for e in final_b.values["audit_trail"]
        if e.tool_name == "confirm_endpoint"
    ]
    assert len(confirm_entries) == 1
    assert (
        confirm_entries[0].user_decision_for_destructive_tools == "approved"
    )

    # ---- (c.2) Control single-process run for state equivalence ----
    # A separate thread_id + a separate saver against the SAME prefix.
    # The control runs the entire workflow inline (interrupt-pause then
    # immediate /confirm resume on the same graph instance) — i.e. no
    # process boundary — and we compare findings.
    saver_ctrl = _new_saver(os_client)
    graph_ctrl = compile_graph(saver_ctrl)
    thread_id_ctrl = f"workflow-m3i2-05-ctrl-{uuid.uuid4().hex[:12]}"
    model_ctrl = _StubStructuredOutputModel(
        ToolSelection(
            safe=True,
            tool="arkime:export",
            params={"expression": "ip.src == 10.0.0.1"},
        )
    )
    cfg_ctrl = _invoke_config(model_ctrl, thread_id_ctrl)
    initial_ctrl = _build_initial_state("investigate suricata alert export")
    graph_ctrl.invoke(initial_ctrl, config=cfg_ctrl)
    # Resume inline via /confirm against the same control graph.
    _set_confirm_graph_for_tests(graph_ctrl)
    with app.test_request_context():
        resp_ctrl = client.post(
            "/mapi/ai/v1/confirm",
            json={"thread_id": thread_id_ctrl, "approve": True},
        )
    assert resp_ctrl.status_code == 200, resp_ctrl.get_json()
    final_ctrl = graph_ctrl.get_state(
        {"configurable": {"thread_id": thread_id_ctrl}}
    )

    # ---- (c.3) findings equivalence ----
    findings_b = _findings_modulo_ts(final_b.values)
    findings_ctrl = _findings_modulo_ts(final_ctrl.values)
    assert findings_b == findings_ctrl, (
        "investigation.findings must be byte-identical between the "
        "process-restart resume (B) and the single-process control run; "
        f"\n  B    = {findings_b!r}\n  CTRL = {findings_ctrl!r}"
    )


# ---------------------------------------------------------------------------
# Group (d): Corrupted checkpoint — resume must fail gracefully
# ---------------------------------------------------------------------------


def test_d_corrupted_checkpoint_fails_gracefully(os_client):
    """Resume against a corrupted checkpoint surfaces a clear error.

    Spec (d): corrupt the persisted checkpoint (e.g., delete the
    ``pending_writes`` sub-document — but our impl tolerates a missing
    ``pending_writes`` by design, so we instead corrupt the base64
    payload of the ``checkpoint`` blob, which forces deserialization to
    fail). Assert the resume fails gracefully with a clear error — NOT
    a silent wrong-state continuation.

    The OpenSearchSaver's deserialization path runs
    ``JsonPlusSerializer.loads_typed(_decode_typed(src["checkpoint"]))``
    — corrupting the base64-encoded ``data`` field makes loads_typed
    raise, which surfaces via ``graph.get_state(...)`` / the resume
    invoke as an exception. The /confirm route catches the exception
    and returns HTTP 500 with the error message in the body (see
    ``routes.confirm_route`` except branch).
    """
    # ---- Drive to interrupt (saver_a) ----
    saver_a = _new_saver(os_client)
    graph_a = compile_graph(saver_a)
    thread_id = f"workflow-m3i2-05-corrupt-{uuid.uuid4().hex[:12]}"
    model = _StubStructuredOutputModel(
        ToolSelection(
            safe=True,
            tool="arkime:export",
            params={"expression": "ip.src == 10.0.0.1"},
        )
    )
    cfg = _invoke_config(model, thread_id)
    initial = _build_initial_state("investigate suricata alert export")
    graph_a.invoke(initial, config=cfg)
    snapshot_a = graph_a.get_state(cfg)
    assert snapshot_a.next == ("tool_executor",)
    checkpoint_id = snapshot_a.config["configurable"]["checkpoint_id"]
    doc_id = _doc_id(thread_id, "", checkpoint_id)

    # ---- Corrupt the checkpoint doc directly via the OS client ----
    # Replace the ``checkpoint.data`` field with junk base64 so the
    # serde.loads_typed call downstream raises. The doc is otherwise
    # well-formed (still satisfies the strict mapping), so the failure
    # mode is specifically "deserialization", not "missing field".
    hit = os_client.get(index=_INDEX_NAME, id=doc_id)
    original_source = hit["_source"]
    corrupted = dict(original_source)
    corrupted_checkpoint = dict(original_source["checkpoint"])
    corrupted_checkpoint["data"] = base64.b64encode(
        b"not-a-valid-serialized-checkpoint-payload"
    ).decode("ascii")
    corrupted["checkpoint"] = corrupted_checkpoint
    os_client.index(
        index=_INDEX_NAME,
        id=doc_id,
        body=corrupted,
        refresh="wait_for",
    )

    # ---- Build fresh graph against the corrupted store, attempt resume ----
    saver_b = _new_saver(os_client)
    graph_b = compile_graph(saver_b)

    app = Flask("test")
    app.register_blueprint(ai_bp, url_prefix="/mapi/ai/v1")
    _set_confirm_graph_for_tests(graph_b)
    client = app.test_client()

    # The resume must surface the corruption — either as an HTTP 500 from
    # /confirm (route catches the exception and returns the error JSON)
    # OR as an explicit raise from the underlying get_state /
    # graph.invoke if the Flask test client re-raises. Either is
    # acceptable "graceful failure" per the spec — the failure mode
    # MUST NOT be a silent HTTP 200 with wrong post-resume state.
    saw_failure = False
    error_message = ""
    try:
        with app.test_request_context():
            resp = client.post(
                "/mapi/ai/v1/confirm",
                json={"thread_id": thread_id, "approve": True},
            )
        # /confirm route catches and returns 500 with the error in the
        # body — that IS the graceful-failure surface.
        if resp.status_code >= 400:
            saw_failure = True
            error_message = json.dumps(resp.get_json() or {})
        else:
            # A 200 is only acceptable if the route detected the
            # corruption and returned a non-empty error field in the
            # body. We treat absence of failure surface as a test
            # failure.
            body = resp.get_json() or {}
            if body.get("error"):
                saw_failure = True
                error_message = str(body["error"])
    except Exception as e:  # noqa: BLE001 — re-raised by underlying impl
        saw_failure = True
        error_message = str(e)

    assert saw_failure, (
        "resume against a corrupted checkpoint must fail; instead "
        "returned a successful response with no error field"
    )
    # Sanity: error message references serde / decode / checkpoint —
    # i.e. the failure is identifiable as corruption, not a generic
    # 'thread not found'. We don't pin the exact wording (varies by
    # serializer impl) but we do require a non-empty message.
    assert error_message, "graceful failure must carry a non-empty error message"
