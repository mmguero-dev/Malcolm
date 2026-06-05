"""LangGraph state schema for the prop-langgraph-0513 migration.

This module declares the AgentState that the new StateGraph operates on. It
coexists with the legacy `agent/models.py` AgentState (which the old hand-rolled
loop uses) during the migration -- they are deleted in M3 (P6.3).

Sub-schemas (AuditEntry, InvestigationDelta, RoutingAttempt, PendingConfirmation,
WorkflowContext) land in M1-I1-05. Reducer bodies land in M1-I1-06; they are
stubbed here for forward references.

Derived from proposal docs/ai-integration/proposals/langgraph-migration-05-13-2026.md
lines L123-L148.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any, Literal

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    # Real class declarations land in M1-I1-05; static type-checkers see them
    # via this TYPE_CHECKING block. Self-referential to avoid a synthetic stub
    # module; M1-I1-05 will move these into this same file's runtime namespace.
    from .state import (  # noqa: F401
        AuditEntry,
        InvestigationDelta,
        PendingConfirmation,
        RoutingAttempt,
        WorkflowContext,
    )

# Runtime aliases for forward references. M1-I1-05 will replace these with the
# real Pydantic sub-schemas; until then `Any` keeps AgentState fully defined so
# that callers can instantiate it (proposal L132-L145 -- defaults must work for
# the M1-I1-07 reducer tests and the M2 graph-compile smoke tests). The static
# type annotations (above, under TYPE_CHECKING) carry the real type info.
#
# TODO M1-I1-05: delete these aliases when the real classes land below.
AuditEntry = Any  # type: ignore[assignment,misc]
InvestigationDelta = Any  # type: ignore[assignment,misc]
PendingConfirmation = Any  # type: ignore[assignment,misc]
RoutingAttempt = Any  # type: ignore[assignment,misc]
WorkflowContext = Any  # type: ignore[assignment,misc]


# --- reducer stubs (real implementations in M1-I1-06) ----------------------

def _audit_reducer(
    left: list["AuditEntry"],
    right: list["AuditEntry"],
) -> list["AuditEntry"]:
    """Stub append reducer for ``audit_trail``.

    TODO M1-I1-06: replace with the real append-only implementation that
    guarantees monotonic accumulation across checkpoint replays (see proposal
    L147). The naive concatenation here is sufficient for skeleton imports and
    will be validated by the unit tests added in M1-I1-07.
    """
    # TODO M1-I1-06: real implementation
    return (left or []) + (right or [])


def _investigation_reducer(
    left: "InvestigationDelta",
    right: "InvestigationDelta",
) -> "InvestigationDelta":
    """Stub deep-merge reducer for ``investigation``.

    TODO M1-I1-06: replace with the real deep-merge implementation that folds
    InvestigationDelta updates into the running Investigation IR (proposal
    L141-L147). Until then this is a last-write-wins placeholder so the graph
    can be constructed.
    """
    # TODO M1-I1-06: real implementation
    return right if right is not None else left


# --- state schema ----------------------------------------------------------

class AgentState(BaseModel):
    """Top-level LangGraph state for the prop-langgraph-0513 migration.

    Derived from proposal
    docs/ai-integration/proposals/langgraph-migration-05-13-2026.md L123-L148.

    The two append reducers on ``audit_trail`` and ``investigation`` are the
    architectural primitive that makes state monotonically accumulate across
    checkpoint replays, which is what turns LangGraph state into the
    Investigation IR substrate. Their real bodies land in M1-I1-06.

    This class deliberately coexists with ``agent/models.py`` ``AgentState``
    (the legacy mutable container used by the hand-rolled loop). The legacy
    class is removed in M3 (P6.3); until then callers must import explicitly:

        from project.ai.agent.state import AgentState        # new (this file)
        from project.ai.agent.models import AgentState       # legacy
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    messages: Annotated[list[BaseMessage], add_messages] = Field(
        default_factory=list,
    )
    workflow_ctx: "WorkflowContext | None" = None
    pending_confirmation: "PendingConfirmation | None" = None
    safety_mode: Literal["single", "two_step", "disabled"] = "single"
    audit_trail: Annotated[list["AuditEntry"], _audit_reducer] = Field(
        default_factory=list,
    )
    # TODO M1-I1-05: replace `dict` with the real InvestigationDelta type once
    # the sub-schema lands; ``Field(default_factory=dict)`` keeps AgentState
    # instantiable in the meantime so M1-I1-07 tests can construct instances.
    investigation: Annotated["InvestigationDelta", _investigation_reducer] = Field(
        default_factory=dict,
    )
    routing_attempts: list["RoutingAttempt"] = Field(default_factory=list)
    paged_handle: dict[str, Any] | None = None
