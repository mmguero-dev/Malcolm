"""The checkpoint serde must reconstruct every custom state type, not warn or
degrade it to a raw dict.

LangGraph's default serializer reconstructs unknown types but logs a one-time
"Deserializing unregistered type … blocked in a future version" warning. Our
``make_checkpoint_serde`` replaces that with an explicit allowlist so the
warning is gone AND we're future-proof against the announced strict default.

The trap this file guards: an explicit allowlist BLOCKS anything not listed,
and a blocked type does not raise — it comes back as the raw ``dict`` of its
fields. So a state type that gets added later but not registered would
silently deserialize as a dict and blow up downstream on attribute access.
This round-trips a FULLY-POPULATED AgentState and asserts each custom field
comes back as its Pydantic type. If the allowlist drifts behind the state
schema, this fails loudly instead of shipping a typed-field-becomes-dict bug.
"""
import logging

from project.ai.agent.checkpoint.serde import (
    CHECKPOINT_STATE_TYPES,
    make_checkpoint_serde,
)
from project.ai.agent.state import (
    AgentState,
    AuditEntry,
    InvestigationDelta,
    PendingConfirmation,
    RoutingAttempt,
    WorkflowContext,
)


def _populated_state() -> AgentState:
    """An AgentState carrying one of every checkpoint-riding custom type."""
    return AgentState(
        audit_trail=[
            AuditEntry(tool_name="grounding:search_dashboards",
                       result_summary='{"outcome":"success","tier_hit":"1"}',
                       thread_id="t-1"),
        ],
        routing_attempts=[
            RoutingAttempt(model_id="phi4-q4_K_M", error_type="timeout", error_msg="x"),
        ],
        pending_confirmation=PendingConfirmation(tool="arkime:export",
                                                 params={"expression": "ip.src == 10.0.0.1"}),
        workflow_ctx=WorkflowContext(workflow_name="alert_triage", step_idx=1),
        investigation=InvestigationDelta(summary="s", tools_used=["arkime:export_pcap"]),
    )


def test_round_trip_preserves_every_custom_type():
    serde = make_checkpoint_serde()
    state = _populated_state()

    restored = serde.loads_typed(serde.dumps_typed(state))

    # Top-level and every nested custom field must come back as its type,
    # NOT a raw dict (which is what a blocked/unlisted type degrades to).
    assert isinstance(restored, AgentState)
    assert isinstance(restored.audit_trail[0], AuditEntry)
    assert restored.audit_trail[0].tool_name == "grounding:search_dashboards"
    assert isinstance(restored.routing_attempts[0], RoutingAttempt)
    assert isinstance(restored.pending_confirmation, PendingConfirmation)
    assert restored.pending_confirmation.tool == "arkime:export"
    assert isinstance(restored.workflow_ctx, WorkflowContext)
    assert isinstance(restored.investigation, InvestigationDelta)


def test_round_trip_emits_no_unregistered_or_blocked_warning(caplog):
    serde = make_checkpoint_serde()
    with caplog.at_level(logging.WARNING):
        serde.loads_typed(serde.dumps_typed(_populated_state()))
    noise = [
        r.getMessage() for r in caplog.records
        if "unregistered type" in r.getMessage()
        or "Blocked deserialization" in r.getMessage()
    ]
    assert not noise, f"serde still warns/blocks: {noise}"


def test_allowlist_covers_all_agentstate_custom_field_types():
    """Guard: every project Pydantic model referenced by AgentState (directly
    or as a list/optional element) must be in CHECKPOINT_STATE_TYPES.

    Catches the "added a state field of a new type, forgot to register it"
    drift at the schema level, independent of whether a given test happens to
    populate it.
    """
    import typing

    registered = set(CHECKPOINT_STATE_TYPES)

    def _custom_models(tp):
        for arg in typing.get_args(tp) or ():
            yield from _custom_models(arg)
        if isinstance(tp, type) and tp.__module__.startswith("project.ai"):
            yield tp

    referenced = set()
    for field in AgentState.model_fields.values():
        referenced.update(_custom_models(field.annotation))

    missing = referenced - registered
    assert not missing, (
        f"AgentState references custom types absent from CHECKPOINT_STATE_TYPES: "
        f"{sorted(t.__name__ for t in missing)} — add them or they will "
        f"deserialize as raw dicts."
    )
