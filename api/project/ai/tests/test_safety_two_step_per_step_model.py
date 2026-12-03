"""Per-step model override consumption in ``safety_two_step`` (M3-I1-02).

Covers the M2-I2-05 hand-off closed by M3-I1-02: the ``safety_two_step``
branch now reads ``state.workflow_ctx.prev_results[CURRENT_STEP_KEY]["model"]``
(populated by :func:`project.ai.agent.workflow_executor.execute_step` at
M2-I2-05 commit ``42106430``) and uses it to override the step-2 params
LLM call by rebinding the resolved override onto ``default_model``. The
router (step-1) is NEVER affected by the override.

The four cases this module exercises:

1. **Override absent** (stash has no ``"model"`` key): ``default_model``
   is unchanged; the configured ``default`` is used for the params call.
2. **Override empty string** (``""``): ``default_model`` is unchanged.
3. **Override resolves cleanly** via ``model_lookup`` callable: the
   resolved override REPLACES ``default_model`` for the params call;
   the original ``default`` is NOT touched.
4. **Override ``model_lookup`` raises**: warning is logged, ``default_model``
   stays unchanged (warn-and-fallback semantics, matches M2-I2-04
   chain-exhaustion contract).

The test uses the same ``_StubModel`` pattern as ``test_safety_modes.py``:
each mock tracks its own ``with_structured_output`` / ``.invoke`` call
counts so the per-test assertion is "which model got the params call?".

All tests drive ``_safety_two_step_impl`` directly (not via
``compile_graph``) so the assertion surface is just the state-update
dict — independent of the surrounding graph topology.
"""
from __future__ import annotations

import logging
import os
import sys

import pytest


# Make the ``project.ai.*`` package importable when pytest is invoked from
# the repository root or from inside ``api/``. Mirrors the pattern in
# test_safety.py / test_safety_modes.py.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")

from langchain_core.messages import HumanMessage  # noqa: E402
from langchain_core.runnables import Runnable, RunnableLambda  # noqa: E402

from project.ai.agent.safety import _safety_two_step_impl  # noqa: E402
from project.ai.agent.state import AgentState, WorkflowContext  # noqa: E402
from project.ai.agent.workflow_executor import CURRENT_STEP_KEY  # noqa: E402
from project.ai.agent.selections import ToolParams, ToolRoute  # noqa: E402


# ===========================================================================
# Helpers
# ===========================================================================


class _StubModel:
    """Mock BaseChatModel returning a fixed structured response.

    Tracks ``with_structured_output`` / ``.invoke`` call counts so tests
    can assert which model was hit on the params (step-2) call. ``name``
    is a debug-only label printed in assertion messages.
    """

    def __init__(self, response, name: str = ""):
        self._response = response
        self.name = name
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


def _state_with_workflow(
    step_stash: dict | None = None,
    text: str = "find weird activity",
) -> AgentState:
    """Build an AgentState whose workflow_ctx carries a per-step stash.

    When ``step_stash`` is ``None`` the workflow_ctx is set up with an
    empty prev_results dict (i.e. NO CURRENT_STEP_KEY entry at all).
    Otherwise the stash dict is installed at
    ``workflow_ctx.prev_results[CURRENT_STEP_KEY]``.
    """
    prev_results: dict = {}
    if step_stash is not None:
        prev_results[CURRENT_STEP_KEY] = step_stash
    return AgentState(
        messages=[HumanMessage(content=text)],
        safety_mode="two_step",
        workflow_ctx=WorkflowContext(
            workflow_name="test-workflow",
            step_idx=0,
            steps=[{"goal": "test", "prompt": "test", "tools": []}],
            prev_results=prev_results,
        ),
    )


def _config(
    *,
    router: _StubModel,
    default: _StubModel,
    model_lookup=None,
    thread_id: str = "t-override",
) -> dict:
    """Build a RunnableConfig with router + default models + optional lookup."""
    configurable: dict = {
        "thread_id": thread_id,
        "models": {"router": router, "default": default},
    }
    if model_lookup is not None:
        configurable["model_lookup"] = model_lookup
    return {"configurable": configurable}


# ===========================================================================
# Override absent: stash exists but has no "model" key
# ===========================================================================


def test_override_absent_uses_configured_default():
    """No ``"model"`` key in stash → default_model is unchanged.

    The stash has the other fields populated (step_idx, allowed_tools,
    etc.) but no ``model`` entry. The override-resolution block must
    treat this as "no override" and leave ``default_model`` pointing at
    the configured default model. Assertion: default mock got the params
    call; the lookup callable was never invoked.
    """
    router = _StubModel(ToolRoute(safe=True, tool="opensearch:search"), name="router")
    default = _StubModel(ToolParams(params={"query": "*"}), name="default")
    override_mock = _StubModel(ToolParams(params={"never": "called"}), name="override")
    lookup_calls: list[str] = []

    def _lookup(model_id: str):
        lookup_calls.append(model_id)
        return override_mock

    state = _state_with_workflow(
        step_stash={
            "step_idx": 0,
            "workflow_name": "test-workflow",
            "goal": "test",
            "rendered_prompt": "test",
            "allowed_tools": [],
            "extract_fields": [],
            # NOTE: no "model" key — this is the absent-override case.
        }
    )
    cfg = _config(
        router=router,
        default=default,
        model_lookup=_lookup,
        thread_id="t-override-absent",
    )

    _safety_two_step_impl(state, cfg)

    # Default model is the one that ran the params call; override mock
    # untouched; lookup callable was never invoked.
    assert default.invoke_calls == 1, "default model should have run params call"
    assert override_mock.invoke_calls == 0, "override mock should NOT have been touched"
    assert lookup_calls == [], (
        f"model_lookup must not be called when override is absent; got {lookup_calls!r}"
    )
    # Router was hit exactly once for step 1.
    assert router.invoke_calls == 1, "router should have run step 1"


# ===========================================================================
# Override empty string
# ===========================================================================


def test_override_empty_string_uses_configured_default():
    """``"model": ""`` (empty string) → default_model unchanged.

    The empty-string guard in the override-resolution block must skip
    the lookup. Same assertion shape as the absent-key case.
    """
    router = _StubModel(ToolRoute(safe=True, tool="opensearch:search"), name="router")
    default = _StubModel(ToolParams(params={"query": "*"}), name="default")
    override_mock = _StubModel(ToolParams(params={"never": "called"}), name="override")
    lookup_calls: list[str] = []

    def _lookup(model_id: str):
        lookup_calls.append(model_id)
        return override_mock

    state = _state_with_workflow(
        step_stash={
            "step_idx": 0,
            "workflow_name": "test-workflow",
            "goal": "test",
            "rendered_prompt": "test",
            "allowed_tools": [],
            "model": "",  # empty-string override
            "extract_fields": [],
        }
    )
    cfg = _config(
        router=router,
        default=default,
        model_lookup=_lookup,
        thread_id="t-override-empty",
    )

    _safety_two_step_impl(state, cfg)

    assert default.invoke_calls == 1
    assert override_mock.invoke_calls == 0
    assert lookup_calls == []
    assert router.invoke_calls == 1


# ===========================================================================
# Override resolves cleanly
# ===========================================================================


def test_override_resolves_replaces_default_for_params_call():
    """Non-empty ``model`` ID + working ``model_lookup`` → override runs params.

    The configured ``default`` model must NOT be touched for the params
    call; the override (resolved via ``model_lookup``) takes its place.
    Router (step-1) is still the configured ``router`` model.
    """
    router = _StubModel(ToolRoute(safe=True, tool="opensearch:search"), name="router")
    default = _StubModel(ToolParams(params={"unused": "default"}), name="default")
    override_mock = _StubModel(
        ToolParams(params={"query": "from-override"}), name="override"
    )
    lookup_calls: list[str] = []

    def _lookup(model_id: str):
        lookup_calls.append(model_id)
        if model_id == "claude-sonnet-override":
            return override_mock
        return None

    state = _state_with_workflow(
        step_stash={
            "step_idx": 0,
            "workflow_name": "test-workflow",
            "goal": "test",
            "rendered_prompt": "test",
            "allowed_tools": [],
            "model": "claude-sonnet-override",
            "extract_fields": [],
        }
    )
    cfg = _config(
        router=router,
        default=default,
        model_lookup=_lookup,
        thread_id="t-override-ok",
    )

    _safety_two_step_impl(state, cfg)

    # Override won — it ran the params call.
    assert override_mock.invoke_calls == 1, (
        "override model should have run the params call when resolved cleanly"
    )
    # Default was NEVER called for params (override displaced it).
    assert default.invoke_calls == 0, (
        "configured default model must NOT be touched when override resolves; "
        f"default.invoke_calls={default.invoke_calls}"
    )
    # Router (step 1) ran exactly once on the configured router mock.
    assert router.invoke_calls == 1, "router must still be the configured router model"
    # Lookup was called exactly once with the stashed ID.
    assert lookup_calls == ["claude-sonnet-override"], (
        f"model_lookup should be called once with the override ID; got {lookup_calls!r}"
    )


# ===========================================================================
# Override resolution raises → warn-and-fallback
# ===========================================================================


def test_override_lookup_raises_falls_back_to_default(caplog):
    """``model_lookup`` raises on the override ID → warning + default unchanged.

    Warn-and-fallback semantics per the M2-I2-04 chain-exhaustion contract
    and the M3-I1-02 spec. Assertion: WARNING-level log emitted naming
    the override ID; default model ran the params call; override mock
    untouched (because the lookup never returned it).
    """
    router = _StubModel(ToolRoute(safe=True, tool="opensearch:search"), name="router")
    default = _StubModel(ToolParams(params={"query": "*"}), name="default")
    override_mock = _StubModel(ToolParams(params={"never": "called"}), name="override")

    def _lookup(model_id: str):
        # Simulate a catalog miss / lookup failure.
        raise KeyError(f"model {model_id!r} not in catalog")

    state = _state_with_workflow(
        step_stash={
            "step_idx": 0,
            "workflow_name": "test-workflow",
            "goal": "test",
            "rendered_prompt": "test",
            "allowed_tools": [],
            "model": "unavailable-model",
            "extract_fields": [],
        }
    )
    cfg = _config(
        router=router,
        default=default,
        model_lookup=_lookup,
        thread_id="t-override-raises",
    )

    with caplog.at_level(logging.WARNING, logger="project.ai.agent.safety"):
        _safety_two_step_impl(state, cfg)

    # Default model fell through and ran the params call.
    assert default.invoke_calls == 1, (
        "default model must run the params call after override-lookup failure"
    )
    assert override_mock.invoke_calls == 0
    assert router.invoke_calls == 1
    # Warning was logged naming the override ID.
    warning_msgs = [
        rec.message for rec in caplog.records if rec.levelno >= logging.WARNING
    ]
    assert any(
        "unavailable-model" in msg and "model_lookup" in msg for msg in warning_msgs
    ), (
        "expected a WARNING naming the override ID and the lookup failure; "
        f"got log records: {warning_msgs!r}"
    )


# ===========================================================================
# Override resolves to None → warn-and-fallback
# ===========================================================================


def test_override_lookup_returns_none_falls_back_to_default(caplog):
    """``model_lookup(<id>) -> None`` → warning + default unchanged.

    A working ``model_lookup`` that returns ``None`` for the override ID
    is a soft failure (catalog miss handled gracefully). Same contract
    as the raises-case: warn-and-fallback.
    """
    router = _StubModel(ToolRoute(safe=True, tool="opensearch:search"), name="router")
    default = _StubModel(ToolParams(params={"query": "*"}), name="default")

    def _lookup(model_id: str):  # noqa: ARG001
        return None

    state = _state_with_workflow(
        step_stash={
            "step_idx": 0,
            "workflow_name": "test-workflow",
            "goal": "test",
            "rendered_prompt": "test",
            "allowed_tools": [],
            "model": "missing-model",
            "extract_fields": [],
        }
    )
    cfg = _config(
        router=router,
        default=default,
        model_lookup=_lookup,
        thread_id="t-override-none",
    )

    with caplog.at_level(logging.WARNING, logger="project.ai.agent.safety"):
        _safety_two_step_impl(state, cfg)

    assert default.invoke_calls == 1
    assert router.invoke_calls == 1
    warning_msgs = [
        rec.message for rec in caplog.records if rec.levelno >= logging.WARNING
    ]
    assert any(
        "missing-model" in msg for msg in warning_msgs
    ), f"expected a WARNING naming the override ID; got: {warning_msgs!r}"
