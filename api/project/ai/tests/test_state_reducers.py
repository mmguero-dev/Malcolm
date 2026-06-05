"""Unit tests for ``project.ai.agent.state`` reducers (M1-I1-07).

Covers the contracts ratified across M1-I1-04/05/06:

* ``_audit_reducer`` — append-only list concat: multi-invocation accumulation,
  no input mutation, empty/None handling, frozen-entry guarantees, and the
  aliased-input safety property M1-I1-06 specifically flagged (``+`` not
  ``extend``).
* ``_investigation_reducer`` — structured deep-merge: nested metadata merge,
  ``findings`` list-append-with-no-dedup, ``tools_used`` order-preserving
  dedup, per-key ``artifacts`` merge, ``summary`` last-write-wins-with-empty-
  skip plus the whitespace-only-overwrite contract from M1-I1-06, identity-
  preserving None-side behaviour, and full input purity.
* Composition with LangGraph's internal accumulator — a real ``StateGraph``
  is built, compiled, and stepped through twice; the test is guarded by
  ``importorskip`` so it remains collectable in environments without
  ``langgraph`` installed. A pure-Python compose-loop sibling test gives
  equivalent coverage when LangGraph is unavailable.

All tests are marked ``@pytest.mark.unit`` — no infra dependencies.
"""
from __future__ import annotations

import os
import sys

import pytest
from pydantic import ValidationError

# Make the ``project.ai.*`` package importable when pytest is invoked from the
# repository root or from inside ``api/``. The tests directory lives at
# ``api/project/ai/tests`` so walk three levels up to reach ``api/``.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from project.ai.agent.state import (  # noqa: E402
    AuditEntry,
    InvestigationDelta,
    _audit_reducer,
    _deep_merge_dict,
    _dedup_preserve_order,
    _investigation_reducer,
)


# --- fixtures --------------------------------------------------------------

def _entry(tool: str, summary: str = "") -> AuditEntry:
    """Build an ``AuditEntry`` with deterministic minimal fields."""
    return AuditEntry(tool_name=tool, result_summary=summary, thread_id="t-1")


# ===========================================================================
# _audit_reducer
# ===========================================================================

@pytest.mark.unit
def test_audit_reducer_multi_invocation_accumulates_all_entries():
    """(a) Three chained reducer calls preserve all six entries in order."""
    e1, e2 = _entry("arkime", "1"), _entry("arkime", "2")
    e3, e4 = _entry("zeek", "3"), _entry("zeek", "4")
    e5, e6 = _entry("suricata", "5"), _entry("suricata", "6")

    s1 = _audit_reducer([e1], [e2])
    s2 = _audit_reducer(s1, [e3, e4])
    s3 = _audit_reducer(s2, [e5, e6])

    assert s3 == [e1, e2, e3, e4, e5, e6]
    assert len(s3) == 6


@pytest.mark.unit
def test_audit_reducer_does_not_mutate_inputs():
    """(b) Inputs are byte-equivalent (via model_dump) before and after."""
    left = [_entry("arkime", "L1"), _entry("arkime", "L2")]
    right = [_entry("zeek", "R1")]

    left_snap = [e.model_dump() for e in left]
    right_snap = [e.model_dump() for e in right]
    left_id, right_id = id(left), id(right)

    _ = _audit_reducer(left, right)

    assert [e.model_dump() for e in left] == left_snap
    assert [e.model_dump() for e in right] == right_snap
    # The reducer returns a fresh list and the input lists themselves are
    # untouched references.
    assert id(left) == left_id
    assert id(right) == right_id


@pytest.mark.unit
def test_audit_reducer_empty_and_none_handling():
    """Empty list / None on either side falls through to the other side."""
    e = _entry("arkime")
    assert _audit_reducer([], [e]) == [e]
    assert _audit_reducer([e], []) == [e]
    assert _audit_reducer(None, [e]) == [e]
    assert _audit_reducer([e], None) == [e]
    assert _audit_reducer(None, None) == []


@pytest.mark.unit
def test_audit_entry_is_frozen():
    """AuditEntry fields cannot be reassigned after construction."""
    e = _entry("arkime")
    with pytest.raises(ValidationError):
        e.tool_name = "tampered"  # type: ignore[misc]


@pytest.mark.unit
def test_audit_reducer_aliased_inputs_return_new_list():
    """``reducer(L, L)`` returns a NEW list (not ``L``) and ``L`` is unchanged.

    M1-I1-06 specifically chose ``left + right`` over ``extend`` to make this
    safe; this test pins the contract so a future "optimisation" can't break
    it without a red light.
    """
    e1, e2 = _entry("arkime"), _entry("zeek")
    shared = [e1, e2]
    shared_snap = list(shared)

    out = _audit_reducer(shared, shared)

    assert out is not shared
    assert shared == shared_snap  # input list unchanged
    assert out == [e1, e2, e1, e2]


# ===========================================================================
# _investigation_reducer
# ===========================================================================

@pytest.mark.unit
def test_investigation_reducer_deep_merges_nested_metadata():
    """(c) Nested metadata is merged recursively per the documented semantics."""
    left = InvestigationDelta(
        metadata={
            "model_used": "phi4",
            "step_count": 3,
            "nested": {"started_at": "T0", "tags": ["a", "b"]},
        }
    )
    right = InvestigationDelta(
        metadata={
            "step_count": 5,  # scalar last-write-wins
            "nested": {"exported_at": "T1", "tags": ["c"]},
            "extra": "kept",
        }
    )

    merged = _investigation_reducer(left, right)

    assert merged.metadata == {
        "model_used": "phi4",
        "step_count": 5,
        "nested": {
            "started_at": "T0",
            "exported_at": "T1",
            "tags": ["a", "b", "c"],  # list-concat at depth
        },
        "extra": "kept",
    }


@pytest.mark.unit
def test_investigation_reducer_metadata_dict_vs_non_dict_right_wins():
    """When a key holds a dict on one side and a non-dict on the other, right wins outright."""
    # right has dict where left has scalar -> right replaces
    out = _investigation_reducer(
        InvestigationDelta(metadata={"k": "scalar"}),
        InvestigationDelta(metadata={"k": {"nested": 1}}),
    )
    assert out.metadata == {"k": {"nested": 1}}

    # right has scalar where left has dict -> right also wins (replaces)
    out = _investigation_reducer(
        InvestigationDelta(metadata={"k": {"nested": 1}}),
        InvestigationDelta(metadata={"k": "scalar"}),
    )
    assert out.metadata == {"k": "scalar"}


@pytest.mark.unit
def test_investigation_reducer_findings_appends_without_dedup():
    """(d) findings is narrative — duplicates are preserved by design."""
    left = InvestigationDelta(findings=["A", "B"])
    right = InvestigationDelta(findings=["B", "C"])
    out = _investigation_reducer(left, right)
    assert out.findings == ["A", "B", "B", "C"]


@pytest.mark.unit
def test_investigation_reducer_tools_used_order_preserving_dedup():
    """tools_used dedup keeps first-seen order — not ``list(set(...))``."""
    left = InvestigationDelta(tools_used=["arkime", "zeek"])
    right = InvestigationDelta(tools_used=["zeek", "suricata"])
    out = _investigation_reducer(left, right)
    assert out.tools_used == ["arkime", "zeek", "suricata"]


@pytest.mark.unit
def test_investigation_reducer_tools_used_is_not_set_semantics():
    """Pin first-seen-order: a ``list(set(...))`` impl would lose order across runs.

    We assert the exact ordering rather than membership equality so the test
    fails loudly if someone swaps the dedup helper for a set-cast.
    """
    left = InvestigationDelta(tools_used=["zeek", "arkime"])
    right = InvestigationDelta(tools_used=["suricata", "arkime", "netbox"])
    out = _investigation_reducer(left, right)
    assert out.tools_used == ["zeek", "arkime", "suricata", "netbox"]


@pytest.mark.unit
def test_investigation_reducer_artifacts_per_key_merge_and_dedup():
    """artifacts: keys-in-both deduped, single-side keys kept, internal dups untouched."""
    # Same-side internal duplicates pass through unchanged (M1-I1-06 note #2).
    left = InvestigationDelta(
        artifacts={
            "ips": ["1.1.1.1", "1.1.1.1", "2.2.2.2"],  # internal dup on left
            "ports": ["80", "443"],
        }
    )
    right = InvestigationDelta(
        artifacts={
            "ips": ["2.2.2.2", "3.3.3.3"],  # overlap with left
            "domains": ["example.com"],
        }
    )
    out = _investigation_reducer(left, right)

    # Merged-and-deduped at the boundary; first-seen order across L+R.
    assert out.artifacts["ips"] == ["1.1.1.1", "2.2.2.2", "3.3.3.3"]
    # Keys present only on one side kept verbatim.
    assert out.artifacts["ports"] == ["80", "443"]
    assert out.artifacts["domains"] == ["example.com"]


@pytest.mark.unit
def test_investigation_reducer_artifacts_same_side_internal_dups_preserved():
    """Internal duplication on a single side that has no overlap with the other
    side passes through unchanged — dedup happens only at the merge boundary.
    """
    left = InvestigationDelta(artifacts={"ips": ["1.1.1.1", "1.1.1.1"]})
    right = InvestigationDelta(artifacts={"domains": ["a.com"]})
    out = _investigation_reducer(left, right)
    assert out.artifacts["ips"] == ["1.1.1.1", "1.1.1.1"]


@pytest.mark.unit
def test_investigation_reducer_summary_last_write_wins_skips_empty_string():
    """summary: ``("prior","newer") -> "newer"``; ``("prior","") -> "prior"``."""
    out = _investigation_reducer(
        InvestigationDelta(summary="prior"),
        InvestigationDelta(summary="newer"),
    )
    assert out.summary == "newer"

    out = _investigation_reducer(
        InvestigationDelta(summary="prior"),
        InvestigationDelta(summary=""),
    )
    assert out.summary == "prior"


@pytest.mark.unit
def test_investigation_reducer_summary_whitespace_overwrites():
    """Whitespace-only summary is truthy and overwrites — M1-I1-06's open contract."""
    out = _investigation_reducer(
        InvestigationDelta(summary="prior"),
        InvestigationDelta(summary="   "),
    )
    # The contract chosen in M1-I1-06: truthiness only — whitespace overwrites.
    assert out.summary == "   "


@pytest.mark.unit
def test_investigation_reducer_purity_model_dump_snapshots():
    """Pre/post model_dump snapshots of left/right are equal."""
    left = InvestigationDelta(
        summary="L",
        findings=["a", "b"],
        tools_used=["arkime"],
        artifacts={"ips": ["1.1.1.1"]},
        metadata={"k": {"nested": [1, 2]}},
    )
    right = InvestigationDelta(
        summary="R",
        findings=["c"],
        tools_used=["zeek"],
        artifacts={"ips": ["2.2.2.2"], "ports": ["80"]},
        metadata={"k": {"nested": [3]}, "extra": True},
    )
    left_snap = left.model_dump()
    right_snap = right.model_dump()

    _ = _investigation_reducer(left, right)

    assert left.model_dump() == left_snap
    assert right.model_dump() == right_snap


@pytest.mark.unit
def test_investigation_reducer_none_side_returns_by_identity():
    """``_investigation_reducer(None, x)`` and ``(x, None)`` return ``x`` itself.

    M1-I1-06 contract: by identity, not a copy. This test is the canary if a
    future caller ever changes the contract.
    """
    x = InvestigationDelta(findings=["only"])
    assert _investigation_reducer(None, x) is x
    assert _investigation_reducer(x, None) is x


@pytest.mark.unit
def test_investigation_reducer_both_none_returns_fresh_empty():
    """(None, None) yields a freshly constructed empty delta."""
    out = _investigation_reducer(None, None)
    assert isinstance(out, InvestigationDelta)
    assert out.findings == []
    assert out.tools_used == []
    assert out.artifacts == {}
    assert out.summary == ""
    assert out.metadata == {}


# --- helper-coverage spot checks (cheap, keep contract on _dedup_preserve_order) ---

@pytest.mark.unit
def test_dedup_preserve_order_empty_and_singletons():
    assert _dedup_preserve_order([]) == []
    assert _dedup_preserve_order(["a"]) == ["a"]
    assert _dedup_preserve_order(["a", "a", "a"]) == ["a"]


@pytest.mark.unit
def test_deep_merge_dict_disjoint_keys():
    out = _deep_merge_dict({"a": 1}, {"b": 2})
    assert out == {"a": 1, "b": 2}


# ===========================================================================
# (e) Composition — LangGraph StateGraph + pure-Python compose loop
# ===========================================================================

@pytest.mark.unit
def test_compose_pure_python_loop_audit_and_investigation():
    """Pure-Python compose mimicking what LangGraph would do over 5 updates.

    Runs even when ``langgraph`` is unavailable. Asserts both reducers
    accumulate monotonically and remain pure across many iterations.
    """
    from project.ai.agent.state import (
        AgentState,
        AuditEntry,
        InvestigationDelta,
    )

    state = AgentState()
    for i in range(5):
        state = AgentState(
            messages=state.messages,
            workflow_ctx=state.workflow_ctx,
            pending_confirmation=state.pending_confirmation,
            safety_mode=state.safety_mode,
            audit_trail=_audit_reducer(
                state.audit_trail,
                [AuditEntry(tool_name=f"t{i}", thread_id="t-1")],
            ),
            investigation=_investigation_reducer(
                state.investigation,
                InvestigationDelta(
                    findings=[f"step-{i}"],
                    tools_used=[f"t{i}"],
                    metadata={"counter": i, "history": [i]},
                ),
            ),
            routing_attempts=state.routing_attempts,
            paged_handle=state.paged_handle,
        )

    assert [e.tool_name for e in state.audit_trail] == [f"t{i}" for i in range(5)]
    assert state.investigation.findings == [f"step-{i}" for i in range(5)]
    assert state.investigation.tools_used == [f"t{i}" for i in range(5)]
    # last-write-wins on the scalar metadata key
    assert state.investigation.metadata["counter"] == 4
    # nested list concat across all 5 updates
    assert state.investigation.metadata["history"] == [0, 1, 2, 3, 4]


@pytest.mark.unit
def test_compose_with_real_langgraph_stategraph():
    """(e) Real ``StateGraph`` over ``AgentState`` — two passes through one node.

    Guarded by ``importorskip`` so this gracefully no-ops in envs without
    LangGraph installed. The assertions confirm the annotated reducers are
    actually invoked by LangGraph's accumulator on each update.
    """
    langgraph = pytest.importorskip("langgraph")  # noqa: F841

    from langgraph.graph import END, START, StateGraph

    from project.ai.agent.state import (
        AgentState,
        AuditEntry,
        InvestigationDelta,
    )

    def step_a(state: AgentState) -> dict:
        return {
            "audit_trail": [AuditEntry(tool_name="step_a", thread_id="t-1")],
            "investigation": InvestigationDelta(
                findings=["step-a"],
                tools_used=["arkime"],
                metadata={"step": "a"},
            ),
        }

    def step_b(state: AgentState) -> dict:
        return {
            "audit_trail": [AuditEntry(tool_name="step_b", thread_id="t-1")],
            "investigation": InvestigationDelta(
                findings=["step-b"],
                tools_used=["zeek", "arkime"],  # arkime overlap exercises dedup
                metadata={"step": "b"},
            ),
        }

    builder: StateGraph = StateGraph(AgentState)
    builder.add_node("step_a", step_a)
    builder.add_node("step_b", step_b)
    builder.add_edge(START, "step_a")
    builder.add_edge("step_a", "step_b")
    builder.add_edge("step_b", END)

    graph = builder.compile()
    result = graph.invoke(AgentState())

    # LangGraph returns either an AgentState or a dict depending on schema —
    # support both for forward-compat.
    audit_trail = (
        result.audit_trail if hasattr(result, "audit_trail") else result["audit_trail"]
    )
    investigation = (
        result.investigation
        if hasattr(result, "investigation")
        else result["investigation"]
    )

    assert [e.tool_name for e in audit_trail] == ["step_a", "step_b"]
    assert investigation.findings == ["step-a", "step-b"]
    # tools_used dedup across the two updates
    assert investigation.tools_used == ["arkime", "zeek"]
    # last-write-wins on the scalar metadata.step key
    assert investigation.metadata["step"] == "b"
