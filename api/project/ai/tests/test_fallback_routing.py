"""R-override defensive routing tests (M2-I2-04 / ADR-007).

Exercises the fallback-chain helper baked into
:mod:`project.ai.agent.safety` (``_invoke_with_fallback_chain``) plus
the catalog-level ``fallback_chain`` field on
:class:`project.ai.config.models.catalog.ModelDef`.

Tests drive ``safety_single`` directly via ``.invoke(state, config)``
and inject a dict-backed ``model_lookup`` callable on
``configurable.model_lookup`` so the safety branch can resolve fallback
IDs to mock models. This is the contract the eventual graph driver
(M3-P6.1) will honour at runtime.

The legacy-shape mocks already exercised in ``test_safety.py`` remain
the regression boundary for the *no-model_lookup* compatibility path;
this file focuses on the *with-model_lookup* defensive-routing path
plus the catalog schema extension.
"""
from __future__ import annotations

import os
import sys
import tempfile
import textwrap
from pathlib import Path

import pytest

_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")

from langchain_core.messages import AIMessage, HumanMessage  # noqa: E402
from langchain_core.runnables import Runnable, RunnableLambda  # noqa: E402

from project.ai.agent import safety as safety_module  # noqa: E402
from project.ai.agent.safety import (  # noqa: E402
    _FALLBACK_CHAIN_CAP,
    safety_single,
)
from project.ai.agent.state import AgentState, RoutingAttempt  # noqa: E402
from project.ai.config.models.catalog import ModelCatalog  # noqa: E402
from project.ai.llm.safety import ToolSelection  # noqa: E402


# ===========================================================================
# Helpers — mock models that the fallback chain can walk
# ===========================================================================


class _FakeModel:
    """Mock chat model with a configurable model_id + scripted response.

    ``response`` is one of:
      * a ``ToolSelection`` instance — returned as-is from
        ``with_structured_output(...).invoke(...)``.
      * an ``Exception`` instance — raised from ``invoke(...)``.
      * ``None`` — returned as-is (triggers the unparseable path).
      * the string ``"return_dict_wrong_shape"`` — returns a dict that
        fails ``ToolSelection(**dict)`` validation.

    Records ``invoke`` calls on ``self.calls`` for assertions.
    """

    def __init__(self, model_id: str, response):
        self.model_id = model_id
        self.model = model_id  # _model_id_for probes 'model_id' then 'model_name' then 'model'
        self._response = response
        self.calls: list[list] = []

    def with_structured_output(self, schema, **_kwargs) -> Runnable:
        del schema  # mock returns the canned response regardless

        def _invoke(messages):
            self.calls.append(messages)
            if isinstance(self._response, Exception):
                raise self._response
            if self._response == "return_dict_wrong_shape":
                return {"definitely_not": "ToolSelection_fields"}
            return self._response

        return RunnableLambda(_invoke)


def _config(
    *,
    default,
    model_lookup,
    thread_id: str = "t-fallback",
):
    """Build a RunnableConfig with model_lookup wired in."""
    return {
        "configurable": {
            "thread_id": thread_id,
            "models": {"router": None, "default": default},
            "model_lookup": model_lookup,
        }
    }


def _state(text: str = "find suspicious flows") -> AgentState:
    return AgentState(messages=[HumanMessage(content=text)])


@pytest.fixture(autouse=True)
def _patch_fallback_lookup(monkeypatch):
    """Per-test injection point for ``_fallback_chain_for``.

    Each test sets ``_chain_for_model`` on the fixture object; the patched
    function reads from there. Defaults to "no fallback chain" so tests
    that don't override get the legacy single-attempt behaviour.
    """
    chains: dict[str, list[str]] = {}

    def _override(model):
        from project.ai.agent.safety import _model_id_for

        return list(chains.get(_model_id_for(model), []))

    monkeypatch.setattr(safety_module, "_fallback_chain_for", _override)
    return chains


# ===========================================================================
# Tests
# ===========================================================================


def test_fallback_chain_walks_through_models(_patch_fallback_lookup):
    """First model raises; second succeeds → one RoutingAttempt; ToolSelection from m2."""
    m1 = _FakeModel("model-1", RuntimeError("simulated outage"))
    m2 = _FakeModel(
        "model-2", ToolSelection(safe=True, tool="opensearch:search", params={"q": "*"})
    )
    _patch_fallback_lookup["model-1"] = ["model-2"]

    cfg = _config(default=m1, model_lookup={"model-2": m2}.get)
    update = safety_single.invoke(_state(), config=cfg)

    # Both models were invoked exactly once each.
    assert len(m1.calls) == 1
    assert len(m2.calls) == 1

    # ToolSelection stash carries m2's output (not an exhausted message).
    msgs = update["messages"]
    assert len(msgs) == 1
    assert isinstance(msgs[0], AIMessage)
    assert "tool_selection" in msgs[0].additional_kwargs
    assert msgs[0].additional_kwargs["tool_selection"]["tool"] == "opensearch:search"

    # Exactly one RoutingAttempt recorded (for model-1's failure).
    attempts = update["routing_attempts"]
    assert len(attempts) == 1
    assert attempts[0].model_id == "model-1"
    assert attempts[0].error_type == "RuntimeError"
    assert "simulated outage" in attempts[0].error_msg


def test_fallback_chain_caps_at_five(_patch_fallback_lookup):
    """Chain of 10 failing models → cap kicks in at 5 attempts; exhaustion fires."""
    models = [
        _FakeModel(f"m-{i}", RuntimeError(f"boom-{i}"))
        for i in range(10)
    ]
    _patch_fallback_lookup["m-0"] = [f"m-{i}" for i in range(1, 10)]

    lookup_dict = {m.model_id: m for m in models}
    cfg = _config(default=models[0], model_lookup=lookup_dict.get)
    update = safety_single.invoke(_state(), config=cfg)

    # Exactly _FALLBACK_CHAIN_CAP (=5) attempts recorded — initial + 4
    # fallbacks; the rest of the chain was truncated by the cap.
    attempts = update["routing_attempts"]
    assert len(attempts) == _FALLBACK_CHAIN_CAP == 5
    assert [a.model_id for a in attempts] == [
        "m-0", "m-1", "m-2", "m-3", "m-4",
    ]

    # All five models were actually invoked.
    for i in range(5):
        assert len(models[i].calls) == 1, f"m-{i} should have been called once"
    # Models 5-9 must NOT have been called.
    for i in range(5, 10):
        assert len(models[i].calls) == 0, f"m-{i} must NOT be called past cap"

    # Exhaustion path emits the core:fallback_exhausted AIMessage.
    msg = update["messages"][0]
    assert isinstance(msg, AIMessage)
    assert msg.additional_kwargs.get("fallback_exhausted") is True
    assert len(msg.additional_kwargs["attempts"]) == 5


def test_fallback_exhausted_emits_final_answer(_patch_fallback_lookup):
    """Chain exhausts → AIMessage has fallback_exhausted=True + structured trail."""
    m1 = _FakeModel("m-1", RuntimeError("primary down"))
    m2 = _FakeModel("m-2", ValueError("secondary bad shape"))
    _patch_fallback_lookup["m-1"] = ["m-2"]

    cfg = _config(default=m1, model_lookup={"m-2": m2}.get)
    state = _state("the original user question")
    update = safety_single.invoke(state, config=cfg)

    msg = update["messages"][0]
    assert isinstance(msg, AIMessage)
    assert msg.content.startswith("Unable to route this request")
    kwargs = msg.additional_kwargs
    assert kwargs["fallback_exhausted"] is True
    # Two attempts recorded — one per failed model.
    assert len(kwargs["attempts"]) == 2
    assert kwargs["attempts"][0]["model_id"] == "m-1"
    assert kwargs["attempts"][0]["error_type"] == "RuntimeError"
    assert kwargs["attempts"][1]["model_id"] == "m-2"
    assert kwargs["attempts"][1]["error_type"] == "ValueError"
    # Original user query is surfaced.
    assert kwargs["original_query"] == "the original user question"


def test_fallback_no_chain_exhausts_after_one_attempt(_patch_fallback_lookup):
    """Card with no fallback_chain + single attempt fails → exhaustion after 1."""
    m1 = _FakeModel("solo-model", RuntimeError("nope"))
    # No chain registered for 'solo-model' → _fallback_chain_for returns [].

    cfg = _config(default=m1, model_lookup={}.get)
    update = safety_single.invoke(_state(), config=cfg)

    # Exactly one attempt.
    attempts = update["routing_attempts"]
    assert len(attempts) == 1
    assert attempts[0].model_id == "solo-model"
    assert attempts[0].error_type == "RuntimeError"

    # Exhaustion message emitted (because model_lookup was provided —
    # defensive-routing mode is in effect).
    msg = update["messages"][0]
    assert msg.additional_kwargs.get("fallback_exhausted") is True
    assert len(msg.additional_kwargs["attempts"]) == 1


def test_fallback_unknown_model_id_at_load(tmp_path):
    """Catalog raises at load time when fallback_chain references an unknown ID."""
    # Build a minimal model-card directory: one valid card + one card
    # whose fallback_chain points to a non-existent ID.
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    (model_dir / "good.yml").write_text(
        textwrap.dedent(
            """\
            name: good-card
            description: valid card
            provider: ollama
            langchain_provider: langchain_ollama
            connection:
              url: http://localhost
            model: m-good
            """
        )
    )
    (model_dir / "bad.yml").write_text(
        textwrap.dedent(
            """\
            name: bad-card
            description: references missing fallback
            provider: ollama
            langchain_provider: langchain_ollama
            connection:
              url: http://localhost
            model: m-bad
            fallback_chain:
              - does-not-exist
            """
        )
    )

    with pytest.raises(ValueError, match="unknown model ID 'does-not-exist'"):
        ModelCatalog(directory=str(model_dir))


def test_fallback_success_path_unchanged(_patch_fallback_lookup):
    """Happy path: parse succeeds first try → NO RoutingAttempt written."""
    m1 = _FakeModel(
        "primary",
        ToolSelection(safe=True, tool="opensearch:search", params={"query": "*"}),
    )
    # Even if a chain were declared, success on the first attempt means
    # the walk never reaches the chain.
    _patch_fallback_lookup["primary"] = ["fallback-never-called"]

    cfg = _config(default=m1, model_lookup={}.get)
    update = safety_single.invoke(_state(), config=cfg)

    # ToolSelection stash matches what m1 returned.
    msg = update["messages"][0]
    stash = msg.additional_kwargs["tool_selection"]
    assert stash["tool"] == "opensearch:search"
    assert stash["params"] == {"query": "*"}

    # CRITICAL: no routing_attempts key written on the happy path —
    # resolved decision #8.
    assert "routing_attempts" not in update


def test_catalog_loads_ollama_fallback_chain():
    """Real catalog: ollama-llama-3_1-8b card declares the fallback to haiku."""
    catalog = ModelCatalog()
    card = catalog.get("ollama-llama-3_1-8b")
    assert card is not None
    assert card.fallback_chain == ["anthropic-claude-haiku"]

    # Sanity: cards without a chain default to an empty list (not None).
    haiku = catalog.get("anthropic-claude-haiku")
    assert haiku is not None
    assert haiku.fallback_chain == []


# ===========================================================================
# M2-I2-07 augmentation: no-double-retry against the same model
# ===========================================================================


@pytest.mark.xfail(
    reason=(
        "Production defect surfaced by M2-I2-07: "
        "_invoke_with_fallback_chain does NOT deduplicate models when the "
        "fallback_chain includes duplicates (whether the primary repeats "
        "or a fallback ID repeats). Today the walk attempts the same "
        "model multiple times — exactly the retry-storm the spec warns "
        "against. Production-side fix (track attempted model IDs in a "
        "set during the walk and skip re-attempts) is out of scope for "
        "this test-coverage-only issue per M2-I2-07 scope discipline #9. "
        "Once production fix lands, remove xfail."
    ),
    strict=True,
)
def test_fallback_chain_skips_duplicate_models(_patch_fallback_lookup):
    """Asserts the chain walks **at most once** through each model.

    Spec (M2-I2-07): "the chain walks at most once through each fallback
    model (no double-retry against the same model — guards against
    retry-storms if a card mis-declares its fallback)".

    Test setup mirrors a misdeclared card:

    * Primary model is ``m-primary`` (always fails).
    * Card's ``fallback_chain`` is ``["m-primary", "m-b", "m-b"]`` — both
      a self-reference (primary repeated as a fallback) AND an inner
      duplicate of the same fallback model.

    Spec contract: the helper must invoke each distinct model AT MOST
    ONCE — i.e. ``m-primary`` has exactly one ``invoke`` call (from the
    initial attempt; the chain re-entry is skipped) AND ``m-b`` has
    exactly one ``invoke`` call (the inner duplicate is skipped). Total
    attempts in ``routing_attempts`` is therefore 2 (one per distinct
    model), not 4.

    This is the retry-storm guard the spec requires. The test currently
    XFAILS — production code does NOT dedupe — see xfail reason above.
    """
    primary = _FakeModel("m-primary", RuntimeError("primary down"))
    fb_b = _FakeModel("m-b", RuntimeError("b-down"))
    # Chain mis-declares: primary appears as fallback AND m-b is duplicated.
    _patch_fallback_lookup["m-primary"] = ["m-primary", "m-b", "m-b"]

    cfg = _config(
        default=primary,
        model_lookup={"m-primary": primary, "m-b": fb_b}.get,
    )
    update = safety_single.invoke(_state(), config=cfg)

    # Each distinct model invoked AT MOST ONCE — the spec contract.
    assert len(primary.calls) == 1, (
        f"m-primary invoked {len(primary.calls)} times — retry-storm; "
        "the chain's self-reference must be skipped (already attempted)."
    )
    assert len(fb_b.calls) == 1, (
        f"m-b invoked {len(fb_b.calls)} times — retry-storm; "
        "the chain's inner duplicate must be skipped (already attempted)."
    )

    # routing_attempts has one entry per DISTINCT model attempt — two total,
    # not four. (Duplicated entries would prove the dedupe failed.)
    attempts = update.get("routing_attempts", [])
    distinct_ids = {a.model_id for a in attempts}
    assert len(attempts) == 2, (
        f"routing_attempts has {len(attempts)} entries with ids="
        f"{[a.model_id for a in attempts]}; expected 2 distinct attempts "
        "(retry-storm: duplicate model IDs each got their own attempt)."
    )
    assert distinct_ids == {"m-primary", "m-b"}
