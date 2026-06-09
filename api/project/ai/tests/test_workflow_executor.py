"""Unit tests for ``project.ai.agent.workflow_executor`` (M2-I2-05).

Hermetic tests that drive :func:`project.ai.agent.workflow_executor.execute_step`
directly with synthetic :class:`AgentState` instances. No graph
compilation, no LLM calls, no infra dependencies.

These tests are the M2-I2-05 acceptance gate for workflow_executor.py;
the full M2-I2-08 E2E workflow suite (driving compiled workflows through
``compile_graph()``) is a separate issue.
"""
from __future__ import annotations

import os
import sys

import pytest

# Make the ``project.ai.*`` package importable when pytest is invoked
# from the repository root or from inside ``api/``.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")

from project.ai.agent.state import (  # noqa: E402
    AgentState,
    InvestigationDelta,
    WorkflowContext,
)
from project.ai.agent.workflow_executor import (  # noqa: E402
    CURRENT_STEP_KEY,
    LEGACY_FIELD_MAPPING,
    execute_step,
)


# ===========================================================================
# Helpers
# ===========================================================================


def _three_step_workflow() -> list[dict]:
    """Fixture: 3 steps with distinct goals, tools, and a {prev.field}
    substitution on step 2."""
    return [
        {
            "goal": "step 0 goal",
            "tools": ["opensearch:search"],
            "prompt": "Search OpenSearch for alerts.",
            "extract": ["network.community_id"],
        },
        {
            "goal": "step 1 goal",
            "tools": ["arkime:list_sessions"],
            "prompt": "Find sessions for {prev.network.community_id}",
        },
        {
            "goal": "step 2 goal",
            "tools": ["netbox:lookup_device"],
            "prompt": "Look up {prev.source.ip}",
            "model": "ollama-llama-3_1-8b",
        },
    ]


def _make_state(
    *,
    step_idx: int,
    steps: list[dict] | None = None,
    artifacts: dict[str, list[str]] | None = None,
    workflow_name: str = "test_wf",
    prev_results: dict | None = None,
) -> AgentState:
    """Build an AgentState with a WorkflowContext + InvestigationDelta."""
    return AgentState(
        workflow_ctx=WorkflowContext(
            workflow_name=workflow_name,
            step_idx=step_idx,
            steps=list(steps) if steps is not None else _three_step_workflow(),
            prev_results=dict(prev_results) if prev_results else {},
        ),
        investigation=InvestigationDelta(
            artifacts=dict(artifacts) if artifacts else {},
        ),
    )


def _stash(update: dict) -> dict:
    """Extract the __current_step__ stash from an execute_step update."""
    return update["workflow_ctx"].prev_results[CURRENT_STEP_KEY]


# ===========================================================================
# Tests
# ===========================================================================


def test_execute_step_reads_current_step():
    """step_idx=1 picks step 1's prompt + tools, not step 0 or step 2."""
    state = _make_state(
        step_idx=1,
        artifacts={"network.community_id": ["1:abc"]},
    )
    update = execute_step(state)
    stash = _stash(update)

    assert stash["step_idx"] == 1
    assert stash["goal"] == "step 1 goal"
    # Tools come from step 1 (arkime), not step 0 (opensearch) or step 2
    # (netbox).
    assert stash["allowed_tools"] == ["arkime:list_sessions"]
    assert "Find sessions for" in stash["rendered_prompt"]


def test_execute_step_stashes_allowed_tools():
    """The step's ``tools: [...]`` list lands verbatim on the stash."""
    state = _make_state(step_idx=0)
    update = execute_step(state)
    stash = _stash(update)

    assert stash["allowed_tools"] == ["opensearch:search"]


def test_execute_step_substitutes_prev_field():
    """{prev.network.community_id} resolves to the artifact value."""
    state = _make_state(
        step_idx=1,
        artifacts={"network.community_id": ["1:abc123"]},
    )
    update = execute_step(state)
    rendered = _stash(update)["rendered_prompt"]

    assert "1:abc123" in rendered
    assert "{prev.network.community_id}" not in rendered


def test_execute_step_prev_field_fallback():
    """Missing artifact triggers the legacy '(no <field> found yet)' fallback."""
    state = _make_state(step_idx=1, artifacts={})  # empty investigation
    update = execute_step(state)
    rendered = _stash(update)["rendered_prompt"]

    assert "(no network.community_id found yet)" in rendered


def test_execute_step_list_flattening():
    """Multiple values render as ', '-joined per legacy semantics."""
    state = _make_state(
        step_idx=1,
        artifacts={"network.community_id": ["1:abc", "1:def", "1:ghi"]},
    )
    update = execute_step(state)
    rendered = _stash(update)["rendered_prompt"]

    assert "1:abc, 1:def, 1:ghi" in rendered


def test_execute_step_per_step_model_stash():
    """A step's ``model:`` key lands on stash['model'] verbatim."""
    state = _make_state(
        step_idx=2,
        artifacts={"source.ip": ["10.0.0.1"]},
    )
    update = execute_step(state)
    stash = _stash(update)

    assert stash["model"] == "ollama-llama-3_1-8b"


def test_execute_step_does_not_bump_step_idx():
    """M1 contract: _workflow_advance owns step_idx bumping, not execute_step."""
    state = _make_state(step_idx=1, artifacts={"network.community_id": ["x"]})
    pre_idx = state.workflow_ctx.step_idx

    update = execute_step(state)

    assert update["workflow_ctx"].step_idx == pre_idx
    assert update["workflow_ctx"].step_idx == 1


# --- Supplementary coverage ------------------------------------------------


def test_execute_step_emits_audit_entry():
    """One AuditEntry is appended, tagged 'workflow_step_planner' (no .stub)."""
    state = _make_state(step_idx=0)
    update = execute_step(state)

    audit = update["audit_trail"]
    assert len(audit) == 1
    assert audit[0].tool_name == "workflow_step_planner"
    # Audit params carry traceable step context.
    assert audit[0].params["step_idx"] == 0
    assert audit[0].params["workflow_name"] == "test_wf"
    assert audit[0].params["allowed_tools"] == ["opensearch:search"]


def test_execute_step_no_workflow_ctx_is_defensive_noop():
    """When workflow_ctx is None, emit audit only — no crash."""
    state = AgentState()  # no workflow_ctx
    update = execute_step(state)

    assert "workflow_ctx" not in update  # no state mutation
    audit = update["audit_trail"]
    assert len(audit) == 1
    assert audit[0].tool_name == "workflow_step_planner"


def test_execute_step_step_idx_out_of_range():
    """step_idx past the end emits audit but no stash."""
    state = _make_state(step_idx=99)
    update = execute_step(state)

    # No stash should be written for an out-of-range step.
    assert "workflow_ctx" not in update
    audit = update["audit_trail"]
    assert len(audit) == 1
    assert "out of range" in audit[0].result_summary


def test_execute_step_preserves_existing_prev_results():
    """Existing prev_results entries survive the stash write."""
    state = _make_state(
        step_idx=1,
        artifacts={"network.community_id": ["1:abc"]},
        prev_results={"step_0": {"result": "first step output"}},
    )
    update = execute_step(state)

    new_prev = update["workflow_ctx"].prev_results
    # Pre-existing key preserved.
    assert new_prev["step_0"] == {"result": "first step output"}
    # New control-plane key written.
    assert CURRENT_STEP_KEY in new_prev


def test_execute_step_root_id_substitution():
    """{prev.rootId} mapping resolves via LEGACY_FIELD_MAPPING."""
    steps = [
        {
            "goal": "find weird logs",
            "tools": ["opensearch:search"],
            "prompt": "Search weird logs",
            "extract": ["rootId"],
        },
        {
            "goal": "find connections",
            "tools": ["opensearch:search"],
            "prompt": "Conn where rootId matches {prev.rootId}",
        },
    ]
    state = _make_state(
        step_idx=1,
        steps=steps,
        artifacts={"rootId": ["abcdef123", "deadbeef456"]},
    )
    update = execute_step(state)
    rendered = _stash(update)["rendered_prompt"]

    assert "abcdef123, deadbeef456" in rendered
    assert "{prev.rootId}" not in rendered


def test_execute_step_source_ip_substitution():
    """{prev.source.ip} mapping resolves via LEGACY_FIELD_MAPPING."""
    state = _make_state(
        step_idx=2,
        artifacts={"source.ip": ["10.0.0.1"]},
    )
    update = execute_step(state)
    rendered = _stash(update)["rendered_prompt"]

    assert "10.0.0.1" in rendered


def test_legacy_field_mapping_covers_known_keys():
    """All 3 unique {prev.*} keys from the shipped YAMLs are mapped."""
    expected = {"network.community_id", "source.ip", "rootId"}
    assert expected.issubset(set(LEGACY_FIELD_MAPPING.keys()))


def test_execute_step_no_steps_falls_back_to_registry_load():
    """Empty ``steps`` list: defensive registry load."""
    # Use the real shipped workflow id 'investigate_connection' (no
    # {prev.*} refs, so we don't need to populate artifacts).
    state = AgentState(
        workflow_ctx=WorkflowContext(
            workflow_name="investigate_connection",
            step_idx=0,
            steps=[],  # empty -> trigger registry fallback
            prev_results={},
        ),
        investigation=InvestigationDelta(),
    )
    update = execute_step(state)

    # Registry load found the workflow, so we get a stash.
    assert "workflow_ctx" in update
    stash = _stash(update)
    # investigate_connection step 0 uses arkime:list_sessions.
    assert stash["allowed_tools"] == ["arkime:list_sessions"]


def test_execute_step_unknown_workflow_no_stash():
    """Empty ``steps`` + unknown workflow_name: no stash, audit only."""
    state = AgentState(
        workflow_ctx=WorkflowContext(
            workflow_name="this-workflow-does-not-exist",
            step_idx=0,
            steps=[],
            prev_results={},
        ),
    )
    update = execute_step(state)

    assert "workflow_ctx" not in update
    audit = update["audit_trail"]
    assert len(audit) == 1


def test_execute_step_accepts_config():
    """The optional config arg is accepted (signature compatibility)."""
    state = _make_state(step_idx=0)
    cfg = {"configurable": {"thread_id": "t-cfg-test"}}
    update = execute_step(state, cfg)

    assert update["audit_trail"][0].thread_id == "t-cfg-test"
