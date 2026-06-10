"""Compiled-graph tests for the three ``safety_mode`` branches (M2-I2-07).

Drives the M2-I2-01 ``safety_single`` / ``safety_two_step`` / ``safety_disabled``
``RunnableLambda``s through ``compile_graph()`` and asserts the correct
branch ran. Per-branch ``AuditEntry.tool_name`` is the cheapest signal
(``safety_single`` / ``safety_two_step`` / ``safety_disabled``); span-name
assertions would require wiring an OTel exporter (M1-I2-05 territory)
and are skipped.

The ``two_step`` test injects two **distinct** mock chat models — one as
``router``, one as ``default`` — and asserts each is called separately
(`with_structured_output().invoke()` invoked exactly once on each), which
is the spec-required "router-model and default-model are called
separately" assertion.

The ``disabled`` branch is a pure bypass — no LLM call. The test asserts:

* No ``with_structured_output(...)`` call ever lands on the supplied
  models (they raise ``AssertionError`` if touched).
* Downstream ``tool_selector`` sees no ``ToolSelection`` stash and emits
  ``selected_tool="unknown"`` (the documented warning-logged fallback
  from M2-I2-02).

All tests use ``MemorySaver`` per the spec's "same isolation pattern as
M1-I2-07" sentence.
"""
from __future__ import annotations

import os
import sys

import pytest


# Make the ``project.ai.*`` package importable when pytest is invoked from
# the repository root or from inside ``api/``. Mirrors the pattern in
# test_safety.py / test_destructive.py / test_confirm_endpoint.py.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")

from langchain_core.messages import HumanMessage  # noqa: E402
from langchain_core.runnables import Runnable, RunnableLambda  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402

from project.ai.agent.graph import compile_graph  # noqa: E402
from project.ai.agent.state import AgentState  # noqa: E402
from project.ai.agent.selections import ToolParams, ToolRoute, ToolSelection  # noqa: E402


# ===========================================================================
# Helpers
# ===========================================================================


class _StubModel:
    """Mock BaseChatModel returning a fixed structured response.

    Tracks call counts on ``with_structured_output`` AND on the inner
    ``.invoke(...)`` so tests can assert which models were actually
    exercised. Two distinct instances make the ``two_step`` "router and
    default called separately" assertion observable.
    """

    def __init__(self, response):
        self._response = response
        self.with_structured_output_calls = 0
        self.invoke_calls = 0

    def with_structured_output(self, schema, **_kwargs) -> Runnable:
        del schema
        self.with_structured_output_calls += 1
        response = self._response

        def _invoke(_messages):
            self.invoke_calls += 1
            return response

        return RunnableLambda(_invoke)


class _ForbiddenModel:
    """Mock model that fails the test if ``with_structured_output`` is hit.

    Used for the ``safety_disabled`` test — the disabled branch must
    never touch any model (decision #5 of the M2-I2-07 spec). If the
    branch ever calls into us, pytest captures the AssertionError.
    """

    def with_structured_output(self, schema, **_kwargs):  # noqa: ARG002
        raise AssertionError(
            "safety_disabled MUST NOT call any model — disabled mode is "
            "a pass-through; the downstream tool_selector owns the LLM "
            "call for that branch (M2-I2-02 TODO surface)."
        )


def _config(
    *,
    safety_mode: str,
    router=None,
    default=None,
    thread_id: str = "t-safety-modes",
) -> dict:
    """Build a RunnableConfig with the requested models.

    ``safety_mode`` rides on ``AgentState`` itself, not on the config — but
    each test wires the initial state with the requested mode so the
    ``_route_from_safety_gate`` conditional edge fires the matching branch.
    """
    del safety_mode  # informational; safety_mode lives on AgentState
    return {
        "configurable": {
            "thread_id": thread_id,
            "models": {"router": router, "default": default},
        }
    }


def _state(text: str = "find weird activity", mode: str = "single") -> AgentState:
    return AgentState(
        messages=[HumanMessage(content=text)],
        safety_mode=mode,  # type: ignore[arg-type]
    )


def _tool_names(audit_trail) -> list[str]:
    return [entry.tool_name for entry in audit_trail]


# ===========================================================================
# safety_mode="single"
# ===========================================================================


def test_safety_single_branch_emits_correct_audit_entry():
    """``safety_mode="single"`` routes through ``safety_single``; one audit entry.

    The compiled graph's ``_route_from_safety_gate`` reads
    ``state.safety_mode`` and routes to ``safety_single`` which emits an
    ``AuditEntry(tool_name="safety_single")``. We also assert the other
    two branches' audit names are absent — proves no cross-branch leak.
    """
    fake = _StubModel(
        ToolSelection(safe=True, tool="opensearch:search", params={"query": "*"})
    )
    graph = compile_graph(MemorySaver())
    cfg = _config(safety_mode="single", default=fake, thread_id="t-single")
    initial = _state(mode="single")

    graph.invoke(initial, config=cfg)
    snapshot = graph.get_state(cfg)
    names = _tool_names(snapshot.values["audit_trail"])

    # safety_single fired; the other two branches did NOT.
    assert "safety_single" in names
    assert "safety_two_step" not in names
    assert "safety_disabled" not in names

    # The default model was hit exactly once.
    assert fake.with_structured_output_calls == 1
    assert fake.invoke_calls == 1

    # Audit-entry shape for the safety_single row is the M2-I2-01 contract:
    # tool_name="safety_single", params carries the resolved tool.
    safety_entries = [
        e for e in snapshot.values["audit_trail"] if e.tool_name == "safety_single"
    ]
    assert len(safety_entries) == 1
    entry = safety_entries[0]
    assert entry.params["selected_tool"] == "opensearch:search"
    assert entry.params["safe"] is True
    assert entry.thread_id == "t-single"


# ===========================================================================
# safety_mode="two_step"
# ===========================================================================


def test_safety_two_step_branch_calls_router_and_default_separately():
    """``two_step`` invokes router AND default models exactly once each.

    The spec calls for "two distinct ``RunnableLambda`` mocks" with
    independent call tracking. Each ``_StubModel`` increments its own
    counters; the assertion is that BOTH counters are 1 (proves they
    were called separately, not aliased / not shared).
    """
    router_fake = _StubModel(ToolRoute(safe=True, tool="opensearch:search"))
    default_fake = _StubModel(ToolParams(params={"query": "weird-flows"}))

    graph = compile_graph(MemorySaver())
    cfg = _config(
        safety_mode="two_step",
        router=router_fake,
        default=default_fake,
        thread_id="t-two-step",
    )
    initial = _state(mode="two_step")

    graph.invoke(initial, config=cfg)
    snapshot = graph.get_state(cfg)
    names = _tool_names(snapshot.values["audit_trail"])

    # safety_two_step fired; the other two branches did NOT.
    assert "safety_two_step" in names
    assert "safety_single" not in names
    assert "safety_disabled" not in names

    # CRITICAL: router and default were each called exactly once on
    # DISTINCT model instances. This is the spec's "router-model and
    # default-model are called separately" assertion — two independent
    # counters, both at 1.
    assert router_fake.with_structured_output_calls == 1
    assert router_fake.invoke_calls == 1
    assert default_fake.with_structured_output_calls == 1
    assert default_fake.invoke_calls == 1
    # Sanity: the two mocks are distinct objects.
    assert router_fake is not default_fake

    # AuditEntry shape: tool_name="safety_two_step", params records both
    # router_called and default_called True (M2-I2-01 contract).
    safety_entries = [
        e for e in snapshot.values["audit_trail"] if e.tool_name == "safety_two_step"
    ]
    assert len(safety_entries) == 1
    entry = safety_entries[0]
    assert entry.params["selected_tool"] == "opensearch:search"
    assert entry.params["router_called"] is True
    assert entry.params["default_called"] is True
    assert entry.thread_id == "t-two-step"


def test_safety_two_step_default_not_aliased_to_router():
    """A clean negative: separate mocks ensure no aliasing of router→default.

    If the implementation accidentally falls back to the router model for
    the params step (the M2-I2-01 code path explicitly does this when
    ``default`` is ``None``), this test would catch it because the
    default-mock's counter would stay at 0 while the router-mock's would
    be 2. With both wired distinctly, each must register exactly one
    ``with_structured_output`` call.
    """
    router_fake = _StubModel(ToolRoute(safe=True, tool="opensearch:search"))
    default_fake = _StubModel(ToolParams(params={"query": "x"}))
    graph = compile_graph(MemorySaver())
    cfg = _config(
        safety_mode="two_step",
        router=router_fake,
        default=default_fake,
        thread_id="t-two-step-no-alias",
    )

    graph.invoke(_state(mode="two_step"), config=cfg)

    # router=1, default=1, neither double-called.
    assert router_fake.invoke_calls == 1, (
        "router model invoked != 1 — implementation may be re-invoking it "
        "for the params step instead of using the distinct default model."
    )
    assert default_fake.invoke_calls == 1, (
        "default model invoked != 1 — implementation may be aliasing it "
        "to the router model or skipping the second call."
    )


# ===========================================================================
# safety_mode="disabled"
# ===========================================================================


def test_safety_disabled_branch_emits_no_llm_call():
    """``disabled`` mode is a pure bypass: no model touched, audit-only.

    The ``_ForbiddenModel`` raises ``AssertionError`` on any
    ``with_structured_output`` access — if the disabled branch ever
    reaches into either of the configured models, the test fails loudly.

    Downstream ``tool_selector`` finds no ``ToolSelection`` stash (per
    M2-I2-01 decision (b): disabled deliberately does not stash) and
    emits its M2-I2-02 documented warning-logged fallback with
    ``selected_tool="unknown"`` — this is the "no LLM call" signal in
    disabled mode (decision #5 of M2-I2-07).
    """
    router_forbidden = _ForbiddenModel()
    default_forbidden = _ForbiddenModel()
    graph = compile_graph(MemorySaver())
    cfg = _config(
        safety_mode="disabled",
        router=router_forbidden,
        default=default_forbidden,
        thread_id="t-disabled",
    )
    initial = _state(mode="disabled")

    # If either forbidden model is touched, the AssertionError from
    # _ForbiddenModel.with_structured_output bubbles up and fails the
    # test. The graph.invoke succeeds iff neither model was touched.
    graph.invoke(initial, config=cfg)
    snapshot = graph.get_state(cfg)
    names = _tool_names(snapshot.values["audit_trail"])

    # safety_disabled fired; the other two branches did NOT.
    assert "safety_disabled" in names
    assert "safety_single" not in names
    assert "safety_two_step" not in names

    # The disabled branch emits exactly one AuditEntry with params.bypass=True.
    disabled_entries = [
        e for e in snapshot.values["audit_trail"] if e.tool_name == "safety_disabled"
    ]
    assert len(disabled_entries) == 1
    assert disabled_entries[0].params["bypass"] is True
    assert disabled_entries[0].thread_id == "t-disabled"

    # Downstream tool_selector sees no stash and emits the unknown-tool
    # fallback (M2-I2-02's documented warning-logged path).
    ts_entries = [
        e for e in snapshot.values["audit_trail"] if e.tool_name == "tool_selector"
    ]
    assert len(ts_entries) == 1
    assert ts_entries[0].params["selected_tool"] == "unknown"
    assert ts_entries[0].params["destructive"] is False


def test_safety_disabled_emits_no_messages_state_update():
    """The disabled branch returns ONLY an audit_trail update — no messages.

    Per M2-I2-01 decision (b): the disabled branch deliberately does not
    push a ToolSelection-stash AIMessage. The only message in the final
    state is the original HumanMessage the test seeded; no AIMessage with
    ``additional_kwargs["tool_selection"]`` is appended by the disabled
    branch.
    """
    graph = compile_graph(MemorySaver())
    cfg = _config(
        safety_mode="disabled",
        router=_ForbiddenModel(),
        default=_ForbiddenModel(),
        thread_id="t-disabled-no-msgs",
    )

    graph.invoke(_state(mode="disabled"), config=cfg)
    snapshot = graph.get_state(cfg)
    messages = snapshot.values["messages"]

    # No AIMessage carrying a tool_selection stash from the disabled branch.
    from langchain_core.messages import AIMessage

    stash_msgs = [
        m for m in messages
        if isinstance(m, AIMessage)
        and isinstance(m.additional_kwargs, dict)
        and "tool_selection" in m.additional_kwargs
    ]
    assert stash_msgs == [], (
        "safety_disabled must not stash a ToolSelection; the downstream "
        "tool_selector handles the disabled-mode selection path."
    )


# ===========================================================================
# Cross-branch routing dispatch
# ===========================================================================


@pytest.mark.parametrize(
    "mode,expected_audit_name",
    [
        ("single", "safety_single"),
        ("two_step", "safety_two_step"),
        ("disabled", "safety_disabled"),
    ],
)
def test_safety_mode_routing_dispatches_to_correct_branch(mode, expected_audit_name):
    """Parametrized: each ``safety_mode`` value lands in its matching branch.

    Exercises ``_route_from_safety_gate`` from M2-I2-01 — the conditional
    edge that branches on ``state.safety_mode``. The matching branch's
    audit entry must appear; the other two must NOT.
    """
    # Wire models that won't blow up regardless of branch chosen.
    router_fake = _StubModel(ToolRoute(safe=True, tool="opensearch:search"))
    default_fake = _StubModel(
        ToolSelection(safe=True, tool="opensearch:search", params={"query": "*"})
    )
    # For two_step, default needs to be a ToolParams response, not ToolSelection.
    if mode == "two_step":
        default_fake = _StubModel(ToolParams(params={"query": "*"}))

    graph = compile_graph(MemorySaver())
    cfg = _config(
        safety_mode=mode,
        router=router_fake,
        default=default_fake,
        thread_id=f"t-dispatch-{mode}",
    )
    graph.invoke(_state(mode=mode), config=cfg)
    snapshot = graph.get_state(cfg)
    names = _tool_names(snapshot.values["audit_trail"])

    assert expected_audit_name in names
    other_names = {"safety_single", "safety_two_step", "safety_disabled"} - {
        expected_audit_name
    }
    for other in other_names:
        assert other not in names, (
            f"safety_mode={mode!r} routed through {other!r} unexpectedly"
        )
