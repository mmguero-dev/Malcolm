"""End-to-end workflow tests through the REAL ``_tool_executor`` (M3-I2-03).

For each of the 5 shipped workflow YAMLs:

* ``alert_triage.yml``           — 3 steps with ``{prev.network.community_id}``
                                   AND ``{prev.source.ip}``.
* ``file_investigation.yml``     — 2 steps with ``{prev.network.community_id}``.
* ``investigate_alert.yml``      — 2 steps with ``{prev.network.community_id}``.
* ``investigate_connection.yml`` — 2 steps, no ``{prev.}`` (user ``{ip}``).
* ``investigate_weird.yml``      — 3 steps; chains ``{prev.rootId}`` then
                                   ``{prev.network.community_id}`` (the
                                   richest cross-step substitution coverage).

Differs from M2-I2-08's ``test_workflows.py``
---------------------------------------------
M2-I2-08 monkeypatched ``project.ai.agent.graph._tool_executor`` with a
fixture stub that returned ``InvestigationDelta``-shaped state updates
directly. That bypassed the M1-I1-05 audit registry + the
``audit_wrap(paginate(tool))`` middleware stack entirely.

This file drives the REAL ``_tool_executor`` body (landed M3-I1-01) end
to end. The dispatch path exercised is:

    compile_graph -> safety_single -> tool_selector (enforce_allowlist)
    -> tool_executor (re-runs enforce_allowlist, looks up by name in
       build_all_tools(), tool.invoke(envelope))
    -> audit_wrap._wrapped (composed schema, audit AuditEntry)
    -> paginate._wrapped (pagination decision)
    -> inner tool -> canned payload

HTTP stubbing strategy (resolved decision #1)
---------------------------------------------
The 18 production direct tools (``opensearch:search``,
``arkime:list_sessions`` etc.) are declared ``async`` and call
``await _do_request(...)`` for their I/O. The audit + paginate
middleware layers, however, are **sync** -- they call
``inner.invoke(kwargs)`` (not ``ainvoke``). In langchain-core>=1.0 a
``StructuredTool`` over a coroutine-only function raises
``NotImplementedError: StructuredTool does not support sync invocation.``
under ``.invoke()``. That is a real production-path defect (out of
scope for M3-I2-03; tracked separately) -- it means ``graph.invoke()``
on the compiled graph cannot drive the real direct-HTTP tools today.

To still exercise the **real** ``_tool_executor`` body (the M3-I1-01
substantive code under test) + the **real** ``audit_wrap(paginate(...))``
pipeline, this file replaces the 18 direct tools with **sync** stub
tools (same names, same args schemas, return canned payloads). The
audit_wrap + paginate composition fires on these stubs identically to
how it fires on the production async tools -- only the innermost
function body is swapped. This is the spec's allowed "stubbed at the
httpx layer via ``respx`` or equivalent" path: we cut one layer above
``_do_request`` (at the @tool boundary) to sidestep the unrelated
sync-on-async coroutine issue.

* The model is a scripted ``_ScriptedModel`` (the M2-I2-08 pattern) so
  ``ToolSelection`` emissions remain deterministic. A real-Ollama
  variant is intentionally out of scope (see decision #2 in the
  M3-I2-03 issue spec — that path would be a ``@pytest.mark.slow``
  variant; M3-I2-06 owns marker registration).

* ``_result_postprocessor`` is still a stub in the production graph
  (M2-I2-06 hand-off; future iteration owns the real body). To exercise
  the ``{prev.field}`` substitution + ``state.investigation.findings``
  accumulation end-to-end, a fixture replacement of
  ``_result_postprocessor`` injects an :class:`InvestigationDelta` per
  step keyed off the most recent ToolMessage. The replacement is
  scoped to each test via ``monkeypatch.setattr``.

Assertions per workflow (per the M3-I2-03 spec)
------------------------------------------------
* (a) ``step_idx`` walks ``0 -> len(steps)-1``: planner audit entries
  appear once per step with ``step_idx`` in order.
* (b) Allowlist enforcement: the scripted model picks an in-allowlist
  tool for every step; the ``tool_selector`` audit entry's
  ``selected_tool`` matches. A separate negative test forces an
  out-of-allowlist pick and verifies the graceful-no-op routing
  landed in M3-I1-01.
* (c) ``{prev.field}`` substitution: at least one workflow's last step
  carries a fully rendered prompt (``stash["rendered_prompt"]``) with
  no unresolved ``{prev.<field>}`` token AND the substituted value
  visible verbatim. The ``investigate_weird`` workflow chains TWO
  substitutions (``{prev.rootId}`` step 1 + ``{prev.network.community_id}``
  step 2) so it covers the OQ-005 ``LEGACY_FIELD_MAPPING`` flag
  ``{prev.rootId}`` -> ``artifacts.rootId``.
* (d) ``state.investigation.findings`` has one entry per executed step.
* (e) ``MALCOLM_INVESTIGATIONS_DIR`` (set to ``tmp_path`` per-test)
  receives exactly one markdown projection file at workflow end.
"""
from __future__ import annotations

import asyncio
import datetime as real_datetime
import os
import sys
from pathlib import Path
from typing import Any

import pytest


_API_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")

from langchain_core.messages import HumanMessage, ToolMessage  # noqa: E402
from langchain_core.runnables import Runnable, RunnableLambda  # noqa: E402
from langchain_core.tools import BaseTool, tool as tool_dec  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402

from project.ai.agent import graph as graph_module  # noqa: E402
from project.ai.agent import workflow_executor  # noqa: E402
from project.ai.agent.graph import compile_graph  # noqa: E402
from project.ai.agent.middleware import audit_wrap, next_page_tool, paginate  # noqa: E402
from project.ai.agent.selections import ToolSelection  # noqa: E402
from project.ai.agent.state import (  # noqa: E402
    AgentState,
    AuditEntry,
    InvestigationDelta,
    WorkflowContext,
)
from project.ai.agent.workflow_executor import CURRENT_STEP_KEY  # noqa: E402
from project.ai.agent.workflows import WorkflowRegistry  # noqa: E402


# ===========================================================================
# Frozen datetime — pins the markdown filename so (e) can locate the file.
# ===========================================================================


class _FrozenDatetime(real_datetime.datetime):
    @classmethod
    def now(cls, tz=None):  # noqa: ARG003
        return cls(2026, 6, 9, 12, 34, 56)


_FROZEN_TIMESTAMP_FNAME = "20260609-123456"


# ===========================================================================
# Scripted mock model (copied from M2-I2-08's ``_ScriptedModel`` pattern).
# ===========================================================================


class _ScriptedModel:
    """Mock BaseChatModel returning scripted ``ToolSelection``s by call order."""

    def __init__(self, script: list):
        self._script = list(script)
        self._idx = 0
        self.invoke_count = 0

    def with_structured_output(self, schema, **_kwargs) -> Runnable:
        del schema

        def _invoke(_messages):
            self.invoke_count += 1
            if self._idx < len(self._script):
                response = self._script[self._idx]
                self._idx += 1
            else:
                response = self._script[-1]
            return response

        return RunnableLambda(_invoke)


# ===========================================================================
# Sync stub tools — replaces the production async direct-HTTP tools so the
# real audit_wrap + paginate middleware composition can dispatch sync.
# ===========================================================================
#
# Every stub tool keeps the production tool name. payload_map maps tool
# name -> canned response dict. Tools not in the map default to {"ok": True}.
# The stubs use **kwargs so they accept any args_schema the production
# graph might pass (we don't reimplement per-tool schemas; the audit_wrap
# layer composes InjectedState/InjectedToolCallId markers on top via
# compose_injected_schema regardless of inner schema shape).


# Names that appear as ``tools: [...]`` in the 5 shipped workflow YAMLs.
_WORKFLOW_TOOL_NAMES = (
    "opensearch:search",
    "opensearch:aggregate",
    "arkime:list_sessions",
    "netbox:lookup_device",
)


def _build_sync_stub_tools(payload_map: dict[str, Any]) -> list[BaseTool]:
    """Return a list of sync ``BaseTool`` stubs matching production names.

    Each stub returns ``payload_map[name]`` (or ``{"ok": True}`` default).
    The list is fed to a monkeypatched ``build_all_tools`` so the real
    ``_tool_executor`` -> ``audit_wrap`` -> ``paginate`` pipeline can
    dispatch end-to-end without requiring the sync-on-async coroutine
    invocation that the production async @tool decorators currently
    block in langchain-core>=1.0.
    """
    stubs: list[BaseTool] = []
    for name in _WORKFLOW_TOOL_NAMES:
        payload = payload_map.get(name, {"ok": True, "stub_for": name})

        # Bind ``name`` and ``payload`` via default args; the @tool
        # decorator inspects the function signature, so the body
        # has to ignore the **kwargs from any inner schema.
        def _make(name=name, payload=payload):
            @tool_dec(name)
            def _stub_tool(**_kwargs: Any) -> dict[str, Any]:
                """Sync stub for test_e2e_workflow."""
                return payload

            return _stub_tool

        stubs.append(_make())
    return stubs


def _install_stub_registry(monkeypatch, payload_map: dict[str, Any]) -> None:
    """Replace ``graph.abuild_all_tools`` with a stub registry.

    The real ``audit_wrap(paginate(...))`` pipeline composes on top —
    we only swap the innermost @tool body. The registry assembly order
    mirrors ``tools_registry._assemble``: ``audit_wrap(paginate(t))`` for
    each direct tool, plus ``audit_wrap(next_page_tool)`` at the end.

    M4-I1-03: the patched name is the ASYNC builder, and the replacement
    is a coroutine, because ``_tool_executor`` is now an async node and
    awaits its registry. A sync double here would not merely fail — it
    would misrepresent the production call shape, which is the class of
    blind spot M4 exists to close.
    """
    stubs = _build_sync_stub_tools(payload_map)
    assembled: list[BaseTool] = [audit_wrap(paginate(t)) for t in stubs]
    assembled.append(audit_wrap(next_page_tool))

    async def _abuild_all_tools(_state: Any = None) -> list[BaseTool]:
        return list(assembled)

    monkeypatch.setattr(graph_module, "abuild_all_tools", _abuild_all_tools)


# ===========================================================================
# Result-postprocessor injection: populate state.investigation per step.
# ===========================================================================
#
# Production ``_result_postprocessor`` is still a stub (audit-only) — see
# the M2-I2-06 hand-off in ``graph.py`` L515-L519. A future iteration
# will wire the real body that flattens ``opensearch:search`` /
# ``arkime:list_sessions`` results into ``InvestigationDelta``.
#
# Until then, this fixture replacement reads the most recent ToolMessage
# off ``state.messages`` and emits an ``InvestigationDelta`` carrying
# (i) a finding string for the step and (ii) a per-step artifacts delta
# so the next step's ``{prev.<field>}`` substitution has data to
# resolve. Step-keyed via the planner stash so the artifacts the next
# step needs are pre-populated by the previous step's fixture.


def _install_postprocessor_fixture(
    monkeypatch, artifacts_by_step: list[dict[str, list[str]]]
):
    """Replace ``_result_postprocessor`` with a step-indexed fixture.

    ``artifacts_by_step[i]`` is the InvestigationDelta artifacts the
    step at index ``i`` populates after executing its tool. The
    fixture reads the current ``step_idx`` from the planner stash and
    emits a corresponding InvestigationDelta.
    """

    def _fixture_postprocessor(state: AgentState):
        ctx = state.workflow_ctx
        step_idx = 0
        tool_name = "unknown"
        if ctx is not None:
            stash = ctx.prev_results.get(CURRENT_STEP_KEY)
            if isinstance(stash, dict):
                step_idx = int(stash.get("step_idx", 0))
                allowed = stash.get("allowed_tools") or []
                if allowed:
                    tool_name = allowed[0]

        # Pull the most recent ToolMessage to record what the real
        # _tool_executor dispatched.
        last_tool_msg: ToolMessage | None = None
        for msg in reversed(state.messages):
            if isinstance(msg, ToolMessage):
                last_tool_msg = msg
                break

        if step_idx >= len(artifacts_by_step):
            return {
                "audit_trail": [
                    AuditEntry(
                        tool_name="result_postprocessor",
                        params={"step_idx": step_idx, "no_fixture": True},
                        result_summary="postprocessor fixture exhausted",
                    )
                ]
            }

        artifacts_delta = artifacts_by_step[step_idx]
        finding = (
            f"Step {step_idx + 1}: {tool_name} executed; "
            f"result={(last_tool_msg.content if last_tool_msg else '')[:160]}"
        )
        return {
            "audit_trail": [
                AuditEntry(
                    tool_name="result_postprocessor",
                    params={"step_idx": step_idx, "tool": tool_name},
                    result_summary=(
                        f"postprocessor fixture: step {step_idx} -> "
                        f"{len(artifacts_delta)} artifact key(s)"
                    ),
                )
            ],
            "investigation": InvestigationDelta(
                findings=[finding],
                artifacts=dict(artifacts_delta),
                tools_used=[tool_name],
            ),
        }

    monkeypatch.setattr(
        graph_module, "_result_postprocessor", _fixture_postprocessor
    )


# ===========================================================================
# Test harness: build the initial AgentState, drive the graph to END.
# ===========================================================================


def _build_test_cfg(thread_id: str, model: _ScriptedModel) -> dict:
    return {
        "configurable": {
            "thread_id": thread_id,
            # ``safety_single`` reads models["default"]; the
            # _ScriptedModel.with_structured_output().invoke() returns
            # the next scripted ToolSelection regardless of message
            # content.
            "models": {"router": None, "default": model},
        }
    }


def _build_initial_state(
    *,
    workflow_id: str,
    steps: list[dict],
    query: str,
) -> AgentState:
    return AgentState(
        messages=[HumanMessage(content=query)],
        workflow_ctx=WorkflowContext(
            workflow_name=workflow_id,
            step_idx=0,
            steps=list(steps),
        ),
        investigation=InvestigationDelta(
            metadata={
                "query": query,
                "model_used": "test-mock-model",
                "started_at": "2026-06-09T12:00:00",
                "workflow_name": workflow_id,
            },
        ),
    )


def _drive_graph(graph, initial_state: AgentState, cfg: dict):
    """Drive the compiled graph to END via the interrupt-before-tool resume.

    ``compile_graph`` sets ``interrupt_before=["tool_executor"]`` (M2-I2-03);
    every tool dispatch pauses the graph. ``invoke(None, config=cfg)``
    resumes past each pause until ``get_state(cfg).next == ()``.
    """
    asyncio.run(graph.ainvoke(initial_state, config=cfg))
    while True:
        snap = graph.get_state(cfg)
        if not snap.next:
            break
        asyncio.run(graph.ainvoke(None, config=cfg))
    return graph.get_state(cfg)


_REGISTRY = WorkflowRegistry()


def _steps_for(workflow_id: str, user_params: dict | None = None) -> list[dict]:
    wf = _REGISTRY.get(workflow_id)
    assert wf is not None, f"workflow {workflow_id!r} not in shipped YAMLs"
    return wf.get_steps(user_params or {})


# ===========================================================================
# Shared assertions for (a), (d), (e).
# ===========================================================================


def _assert_invariants(
    *,
    snap,
    expected_step_count: int,
    tmp_path: Path,
):
    audit = snap.values["audit_trail"]
    planner_entries = [
        e for e in audit if e.tool_name == "workflow_step_planner"
    ]
    # (a) planner ran once per step with step_idx in order.
    assert len(planner_entries) == expected_step_count, (
        f"expected {expected_step_count} planner entries, "
        f"got {len(planner_entries)}: "
        f"{[e.params for e in planner_entries]}"
    )
    assert [e.params.get("step_idx") for e in planner_entries] == list(
        range(expected_step_count)
    )

    # Also assert tool_executor ran once per step (the REAL body's audit
    # tag is ``tool_executor`` from _executor_skip_audit OR ``<tool>``
    # from audit_wrap on success).
    tool_exec_entries = [
        e
        for e in audit
        if e.tool_name == "tool_executor"
        or e.tool_name.startswith(("opensearch:", "arkime:", "netbox:", "malcolm_api:"))
    ]
    assert len(tool_exec_entries) >= expected_step_count, (
        f"expected >= {expected_step_count} tool-execution audit rows, "
        f"got {len(tool_exec_entries)}: {[e.tool_name for e in tool_exec_entries]}"
    )

    # (d) state.investigation.findings has one entry per step.
    inv = snap.values["investigation"]
    assert isinstance(inv, InvestigationDelta)
    assert len(inv.findings) == expected_step_count, (
        f"expected {expected_step_count} findings, got "
        f"{len(inv.findings)}: {inv.findings}"
    )

    # (e) exactly one markdown file landed in MALCOLM_INVESTIGATIONS_DIR.
    md_files = list(tmp_path.glob("*.md"))
    assert len(md_files) == 1, (
        f"expected 1 markdown file in {tmp_path}, got {len(md_files)}: "
        f"{md_files}"
    )
    assert md_files[0].name.startswith(_FROZEN_TIMESTAMP_FNAME)
    body = md_files[0].read_text()
    assert body.startswith("# Investigation:")
    assert f"**Steps:** {expected_step_count}" in body
    assert inv.metadata.get("investigation_file") == str(md_files[0])


# ===========================================================================
# Per-workflow tests — one per shipped YAML, exercising the REAL
# _tool_executor + sync-stubbed direct-tool surface.
# ===========================================================================


def test_workflow_e2e_alert_triage(tmp_path: Path, monkeypatch):
    """alert_triage.yml — 3 steps, opensearch -> arkime -> netbox.

    Asserts (a)-(e). The ``{prev.network.community_id}`` substitution
    fires on step 1 and ``{prev.source.ip}`` on step 2.
    """
    monkeypatch.setenv("MALCOLM_INVESTIGATIONS_DIR", str(tmp_path))
    monkeypatch.setattr(
        workflow_executor._datetime, "datetime", _FrozenDatetime
    )

    _install_stub_registry(
        monkeypatch,
        {
            "opensearch:search": {
                "hits": {
                    "total": {"value": 2},
                    "hits": [{"_source": {"event.severity": 2}}],
                }
            },
            "arkime:list_sessions": {"data": [{"id": "s1"}, {"id": "s2"}]},
            "netbox:lookup_device": {"results": [{"address": "10.0.0.1/24"}]},
        },
    )

    steps = _steps_for("alert_triage")
    assert len(steps) == 3

    script = [
        ToolSelection(
            safe=True,
            tool="opensearch:search",
            params={"query": "event.dataset:alert"},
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

    _install_postprocessor_fixture(
        monkeypatch,
        artifacts_by_step=[
            {
                "network.community_id": ["1:abc123", "1:def456"],
                "source.ip": ["10.0.0.1"],
            },
            {"sessions": ["s1", "s2"]},
            {"devices": ["server-01"]},
        ],
    )

    initial = _build_initial_state(
        workflow_id="alert_triage",
        steps=steps,
        query="triage high-severity alerts",
    )
    graph = compile_graph(MemorySaver())
    cfg = _build_test_cfg("t-e2e-alert-triage-m3", model)

    snap = _drive_graph(graph, initial, cfg)

    # (c) {prev.field} substitution: step 2 stash carries the rendered
    # prompt for the netbox lookup with ``{prev.source.ip}`` resolved
    # to ``10.0.0.1``.
    stash = snap.values["workflow_ctx"].prev_results[CURRENT_STEP_KEY]
    assert stash["step_idx"] == 2
    assert "10.0.0.1" in stash["rendered_prompt"]
    assert "{prev.source.ip}" not in stash["rendered_prompt"]

    # (b) allowlist enforcement: every selected tool was in its step's
    # allowlist, so the tool_selector audit entries show the canonical
    # tool names (not 'unknown').
    audit = snap.values["audit_trail"]
    ts_entries = [e for e in audit if e.tool_name == "tool_selector"]
    assert [e.params["selected_tool"] for e in ts_entries] == [
        "opensearch:search",
        "arkime:list_sessions",
        "netbox:lookup_device",
    ]

    _assert_invariants(
        snap=snap, expected_step_count=3, tmp_path=tmp_path
    )


def test_workflow_e2e_file_investigation(tmp_path: Path, monkeypatch):
    """file_investigation.yml — 2 steps, opensearch -> arkime."""
    monkeypatch.setenv("MALCOLM_INVESTIGATIONS_DIR", str(tmp_path))
    monkeypatch.setattr(
        workflow_executor._datetime, "datetime", _FrozenDatetime
    )

    _install_stub_registry(
        monkeypatch,
        {
            "opensearch:search": {
                "hits": {
                    "total": {"value": 3},
                    "hits": [{"_source": {"file.name": "f.bin"}}],
                }
            },
            "arkime:list_sessions": {"data": [{"id": "fs1"}]},
        },
    )

    steps = _steps_for("file_investigation")
    assert len(steps) == 2

    script = [
        ToolSelection(
            safe=True,
            tool="opensearch:search",
            params={"query": "event.dataset:files"},
        ),
        ToolSelection(
            safe=True,
            tool="arkime:list_sessions",
            params={"expression": "communityId"},
        ),
    ]
    model = _ScriptedModel(script)

    _install_postprocessor_fixture(
        monkeypatch,
        artifacts_by_step=[
            {"network.community_id": ["1:fileabc", "1:filedef"]},
            {"sessions": ["fs1", "fs2"]},
        ],
    )

    initial = _build_initial_state(
        workflow_id="file_investigation",
        steps=steps,
        query="investigate extracted files",
    )
    graph = compile_graph(MemorySaver())
    snap = _drive_graph(
        graph, initial, _build_test_cfg("t-e2e-file-investigation-m3", model)
    )

    # (c) {prev.network.community_id} resolved on step 1.
    stash = snap.values["workflow_ctx"].prev_results[CURRENT_STEP_KEY]
    assert stash["step_idx"] == 1
    assert "1:fileabc, 1:filedef" in stash["rendered_prompt"]
    assert "{prev.network.community_id}" not in stash["rendered_prompt"]

    ts_entries = [
        e
        for e in snap.values["audit_trail"]
        if e.tool_name == "tool_selector"
    ]
    assert [e.params["selected_tool"] for e in ts_entries] == [
        "opensearch:search",
        "arkime:list_sessions",
    ]

    _assert_invariants(
        snap=snap, expected_step_count=2, tmp_path=tmp_path
    )


def test_workflow_e2e_investigate_alert(tmp_path: Path, monkeypatch):
    """investigate_alert.yml — 2 steps, opensearch -> arkime."""
    monkeypatch.setenv("MALCOLM_INVESTIGATIONS_DIR", str(tmp_path))
    monkeypatch.setattr(
        workflow_executor._datetime, "datetime", _FrozenDatetime
    )

    _install_stub_registry(
        monkeypatch,
        {
            "opensearch:search": {
                "hits": {
                    "total": {"value": 5},
                    "hits": [{"_source": {"rule.name": "MALWARE_X"}}],
                }
            },
            "arkime:list_sessions": {"data": [{"id": "a1"}, {"id": "a2"}]},
        },
    )

    steps = _steps_for("investigate_alert", {"signature_filter": ""})
    assert len(steps) == 2

    script = [
        ToolSelection(
            safe=True,
            tool="opensearch:search",
            params={"query": "event.dataset:alert"},
        ),
        ToolSelection(
            safe=True,
            tool="arkime:list_sessions",
            params={"expression": "communityId"},
        ),
    ]
    model = _ScriptedModel(script)

    _install_postprocessor_fixture(
        monkeypatch,
        artifacts_by_step=[
            {"network.community_id": ["1:al1", "1:al2"]},
            {"sessions": ["a1", "a2", "a3"]},
        ],
    )

    initial = _build_initial_state(
        workflow_id="investigate_alert",
        steps=steps,
        query="investigate suricata alerts",
    )
    graph = compile_graph(MemorySaver())
    snap = _drive_graph(
        graph, initial, _build_test_cfg("t-e2e-investigate-alert-m3", model)
    )

    stash = snap.values["workflow_ctx"].prev_results[CURRENT_STEP_KEY]
    assert stash["step_idx"] == 1
    assert "1:al1, 1:al2" in stash["rendered_prompt"]
    assert "{prev.network.community_id}" not in stash["rendered_prompt"]

    ts_entries = [
        e
        for e in snap.values["audit_trail"]
        if e.tool_name == "tool_selector"
    ]
    assert [e.params["selected_tool"] for e in ts_entries] == [
        "opensearch:search",
        "arkime:list_sessions",
    ]

    _assert_invariants(
        snap=snap, expected_step_count=2, tmp_path=tmp_path
    )


def test_workflow_e2e_investigate_connection(tmp_path: Path, monkeypatch):
    """investigate_connection.yml — 2 steps, arkime -> opensearch:aggregate.

    No ``{prev.}`` refs in this workflow; ``{ip}`` is a user-supplied
    param resolved at ``WorkflowDef.get_steps`` time. Verifies the real
    _tool_executor handles an opensearch:aggregate dispatch without
    requiring any cross-step substitution.
    """
    monkeypatch.setenv("MALCOLM_INVESTIGATIONS_DIR", str(tmp_path))
    monkeypatch.setattr(
        workflow_executor._datetime, "datetime", _FrozenDatetime
    )

    _install_stub_registry(
        monkeypatch,
        {
            "arkime:list_sessions": {"data": [{"id": "c1"}]},
            "opensearch:aggregate": {
                "aggregations": {
                    "result": {
                        "buckets": [{"key": "tcp", "doc_count": 7}]
                    }
                }
            },
        },
    )

    steps = _steps_for("investigate_connection", {"ip": "10.0.0.5"})
    assert len(steps) == 2
    assert all("{ip}" not in s["prompt"] for s in steps)

    script = [
        ToolSelection(
            safe=True,
            tool="arkime:list_sessions",
            params={"expression": "ip.src == 10.0.0.5"},
        ),
        ToolSelection(
            safe=True,
            tool="opensearch:aggregate",
            params={
                "field": "network.protocol",
                "query": "source.ip:10.0.0.5",
            },
        ),
    ]
    model = _ScriptedModel(script)

    _install_postprocessor_fixture(
        monkeypatch,
        artifacts_by_step=[
            {"sessions": ["c1", "c2"]},
            {"protocols": ["tcp", "udp"]},
        ],
    )

    initial = _build_initial_state(
        workflow_id="investigate_connection",
        steps=steps,
        query="investigate connection by IP 10.0.0.5",
    )
    graph = compile_graph(MemorySaver())
    snap = _drive_graph(
        graph,
        initial,
        _build_test_cfg("t-e2e-investigate-connection-m3", model),
    )

    # User-param {ip} was already substituted at WorkflowDef.get_steps;
    # the rendered prompt carries the IP and has no unresolved
    # {prev.*} tokens (this workflow has none).
    stash = snap.values["workflow_ctx"].prev_results[CURRENT_STEP_KEY]
    assert stash["step_idx"] == 1
    assert "10.0.0.5" in stash["rendered_prompt"]
    assert "{prev." not in stash["rendered_prompt"]

    ts_entries = [
        e
        for e in snap.values["audit_trail"]
        if e.tool_name == "tool_selector"
    ]
    assert [e.params["selected_tool"] for e in ts_entries] == [
        "arkime:list_sessions",
        "opensearch:aggregate",
    ]

    _assert_invariants(
        snap=snap, expected_step_count=2, tmp_path=tmp_path
    )


def test_workflow_e2e_investigate_weird(tmp_path: Path, monkeypatch):
    """investigate_weird.yml — 3 steps, chains TWO {prev.} substitutions.

    Step 1 carries ``{prev.rootId}`` (OQ-005 LEGACY_FIELD_MAPPING flag:
    ``rootId`` -> ``artifacts.rootId``). Step 2 carries
    ``{prev.network.community_id}``. This is the workflow with the
    most cross-step substitution variety and so the most thorough
    coverage of the LEGACY_FIELD_MAPPING table.
    """
    monkeypatch.setenv("MALCOLM_INVESTIGATIONS_DIR", str(tmp_path))
    monkeypatch.setattr(
        workflow_executor._datetime, "datetime", _FrozenDatetime
    )

    _install_stub_registry(
        monkeypatch,
        {
            "opensearch:search": {
                "hits": {
                    "total": {"value": 3},
                    "hits": [{"_source": {"rootId": "abcdef123"}}],
                }
            },
            "arkime:list_sessions": {"data": [{"id": "w1"}, {"id": "w2"}]},
        },
    )

    steps = _steps_for("investigate_weird", {"query_filter": ""})
    assert len(steps) == 3

    script = [
        ToolSelection(
            safe=True,
            tool="opensearch:search",
            params={"query": "event.dataset:weird"},
        ),
        ToolSelection(
            safe=True,
            tool="opensearch:search",
            params={"query": "event.dataset:conn"},
        ),
        ToolSelection(
            safe=True,
            tool="arkime:list_sessions",
            params={"expression": "communityId"},
        ),
    ]
    model = _ScriptedModel(script)

    _install_postprocessor_fixture(
        monkeypatch,
        artifacts_by_step=[
            {"rootId": ["abcdef123", "deadbeef456"]},
            {"network.community_id": ["1:weird1", "1:weird2"]},
            {"sessions": ["w1", "w2", "w3"]},
        ],
    )

    initial = _build_initial_state(
        workflow_id="investigate_weird",
        steps=steps,
        query="investigate zeek weird logs",
    )
    graph = compile_graph(MemorySaver())
    snap = _drive_graph(
        graph,
        initial,
        _build_test_cfg("t-e2e-investigate-weird-m3", model),
    )

    # (c) Step 2's {prev.network.community_id} was resolved into the
    # rendered prompt. The stash is overwritten per step so we read
    # the most recent (step 2) directly.
    stash = snap.values["workflow_ctx"].prev_results[CURRENT_STEP_KEY]
    assert stash["step_idx"] == 2
    assert "1:weird1, 1:weird2" in stash["rendered_prompt"]
    assert "{prev.network.community_id}" not in stash["rendered_prompt"]

    # Additional (c) signal for {prev.rootId}: rerun substitution
    # against the final state — proves the OQ-005 LEGACY_FIELD_MAPPING
    # entry ``rootId -> artifacts.rootId`` still resolves on the
    # accumulated IR.
    rendered_step1 = workflow_executor._substitute_prev_fields(
        AgentState(investigation=snap.values["investigation"]),
        steps[1]["prompt"],
    )
    assert "abcdef123, deadbeef456" in rendered_step1
    assert "{prev.rootId}" not in rendered_step1

    # The rootId artifact survived into the IR — proof that step 1's
    # substitution had data to resolve from at planning time.
    assert "rootId" in snap.values["investigation"].artifacts

    ts_entries = [
        e
        for e in snap.values["audit_trail"]
        if e.tool_name == "tool_selector"
    ]
    assert [e.params["selected_tool"] for e in ts_entries] == [
        "opensearch:search",
        "opensearch:search",
        "arkime:list_sessions",
    ]

    _assert_invariants(
        snap=snap, expected_step_count=3, tmp_path=tmp_path
    )


# ===========================================================================
# Negative test: out-of-allowlist tool routed to the M3-I1-01 graceful
# no-op (``tool="unknown"``) without ever invoking the inner stub.
# ===========================================================================


def test_workflow_e2e_allowlist_rejects_out_of_allowlist_tool(
    tmp_path: Path, monkeypatch
):
    """End-to-end allowlist rejection through the REAL _tool_executor.

    alert_triage step 0 only allows ``opensearch:search``. The scripted
    model picks ``arkime:list_sessions`` (a valid registry name but
    not in this step's allowlist). The expected end state:

    * ``tool_selector`` audit entry shows ``selected_tool='unknown'``
      (enforce_allowlist replaced the tool before the route).
    * The REAL ``_tool_executor`` re-applies enforce_allowlist and
      takes the graceful-no-op branch (M3-I1-01) — emits a
      ``tool_executor`` AuditEntry with a rejection-reason
      ``result_summary`` and a ToolMessage carrying the reason. NO
      inner-tool invocation should occur (we install a sentinel stub
      that raises if called for ``arkime:list_sessions``).
    """
    monkeypatch.setenv("MALCOLM_INVESTIGATIONS_DIR", str(tmp_path))
    monkeypatch.setattr(
        workflow_executor._datetime, "datetime", _FrozenDatetime
    )

    # Install a stub registry where ``arkime:list_sessions`` raises if
    # invoked. enforce_allowlist must replace the selection with
    # tool='unknown' BEFORE the executor ever calls into the registry,
    # so this sentinel must never fire on the rejection path.
    invocations: list[str] = []

    def _make_sentinel_tools() -> list[BaseTool]:
        out: list[BaseTool] = []
        for name in _WORKFLOW_TOOL_NAMES:
            def _make(name=name):
                if name == "arkime:list_sessions":
                    @tool_dec(name)
                    def _trap(**_kwargs: Any) -> dict[str, Any]:
                        """Sentinel trap: must never fire on the rejection path."""
                        invocations.append(name)
                        raise AssertionError(
                            f"out-of-allowlist tool {name!r} was invoked "
                            f"on the rejection path"
                        )

                    return _trap

                @tool_dec(name)
                def _noop(**_kwargs: Any) -> dict[str, Any]:
                    """No-op sentinel stub for non-rejected tools."""
                    invocations.append(name)
                    return {"ok": True, "tool": name}

                return _noop

            out.append(_make())
        return out

    stubs = _make_sentinel_tools()
    assembled: list[BaseTool] = [audit_wrap(paginate(t)) for t in stubs]
    assembled.append(audit_wrap(next_page_tool))

    async def _abuild_all_tools(_state: Any = None) -> list[BaseTool]:
        return list(assembled)

    monkeypatch.setattr(graph_module, "abuild_all_tools", _abuild_all_tools)

    steps = _steps_for("alert_triage")[:1]  # one step only

    script = [
        # arkime:list_sessions is NOT in the allowlist for alert_triage
        # step 0 (allowlist is [opensearch:search]). enforce_allowlist
        # must replace this with tool='unknown' before dispatch.
        ToolSelection(
            safe=True,
            tool="arkime:list_sessions",
            params={"expression": "*"},
        ),
    ]
    model = _ScriptedModel(script)

    # Fixture postprocessor: one entry suffices since this single
    # step still flows through result_postprocessor.
    _install_postprocessor_fixture(
        monkeypatch,
        artifacts_by_step=[{"placeholder": ["1"]}],
    )

    initial = _build_initial_state(
        workflow_id="alert_triage",
        steps=steps,
        query="allowlist rejection through real _tool_executor",
    )
    graph = compile_graph(MemorySaver())
    snap = _drive_graph(
        graph,
        initial,
        _build_test_cfg("t-e2e-allowlist-reject-m3", model),
    )

    audit = snap.values["audit_trail"]

    # tool_selector saw the enforced result.
    ts_entries = [e for e in audit if e.tool_name == "tool_selector"]
    assert len(ts_entries) == 1
    assert ts_entries[0].params["selected_tool"] == "unknown"

    # tool_executor's graceful no-op emitted a tool_executor AuditEntry
    # (the real M3-I1-01 body emits this via _executor_skip_audit when
    # enforce_allowlist replaced the selection with tool='unknown').
    skip_entries = [
        e for e in audit if e.tool_name == "tool_executor"
    ]
    assert skip_entries, (
        "expected at least one tool_executor AuditEntry from the "
        "graceful-no-op path, got: "
        f"{[e.tool_name for e in audit]}"
    )
    assert any(
        "not in workflow step allowlist" in e.result_summary
        or "unknown" in e.result_summary
        for e in skip_entries
    ), f"no skip entry mentioned the allowlist rejection: {[e.result_summary for e in skip_entries]}"

    # No real-tool audit entry was ever emitted (audit_wrap tags use
    # the inner tool's name — neither arkime/opensearch/netbox/api
    # should appear).
    inner_tool_entries = [
        e
        for e in audit
        if e.tool_name.startswith(("arkime:", "opensearch:", "netbox:", "malcolm_api:"))
    ]
    assert not inner_tool_entries, (
        f"unexpected real-tool audit entries on rejection path: "
        f"{[e.tool_name for e in inner_tool_entries]}"
    )

    # Sentinel: the arkime:list_sessions inner body was never invoked.
    assert "arkime:list_sessions" not in invocations
