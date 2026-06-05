"""LangGraph state schema for the prop-langgraph-0513 migration.

This module declares the AgentState that the new StateGraph operates on. It
coexists with the legacy `agent/models.py` AgentState (which the old hand-rolled
loop uses) during the migration -- they are deleted in M3 (P6.3).

Sub-schemas (AuditEntry, InvestigationDelta, RoutingAttempt, PendingConfirmation,
WorkflowContext) landed in M1-I1-05. Reducer bodies land in M1-I1-06; they are
stubbed here for forward references.

Derived from proposal docs/ai-integration/proposals/langgraph-migration-05-13-2026.md
lines L123-L148.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any, Literal

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, ConfigDict, Field


# --- helpers ---------------------------------------------------------------

def _utcnow() -> datetime:
    """Return a timezone-aware UTC ``datetime``.

    Used as ``default_factory`` for the ``timestamp`` fields on frozen
    sub-schemas (AuditEntry, RoutingAttempt). Pulled out as a module-level
    function so the default is picklable and inspectable.
    """
    return datetime.now(timezone.utc)


# --- sub-schemas -----------------------------------------------------------

class AuditEntry(BaseModel):
    """One row in the append-only audit trail for an agent run.

    Mirrors what ``api/project/ai/audit.py`` currently persists to the
    ``malcolm_ai_audit-*`` OpenSearch index, but in a typed in-memory form so
    the LangGraph reducer (M1-I1-06) can accumulate entries without round-
    tripping through OpenSearch.

    Frozen: audit is append-only -- entries are written once and never
    mutated. The state reducer constructs new ``AuditEntry`` values rather
    than editing existing ones.
    """

    model_config = ConfigDict(frozen=True)

    tool_name: str
    params: dict[str, Any] = Field(default_factory=dict)
    result_summary: str = ""
    timestamp: datetime = Field(default_factory=_utcnow)
    thread_id: str = ""
    user_decision_for_destructive_tools: (
        Literal["approved", "denied", "n/a"] | None
    ) = None


class InvestigationDelta(BaseModel):
    """Structured form of the markdown investigation export.

    The current export at ``agent/loop.py:151-202`` (``_export_investigation``)
    writes a markdown file built from:

      * ``query``                   -> heading title (carried in ``metadata``)
      * ``result.model_used``       -> ``metadata["model_used"]``
      * ``result.total_steps``      -> derivable from ``len(findings)`` and
                                       also stored explicitly in ``metadata``
      * ``state.urls``              -> ``artifacts["urls"]`` (key->URL list,
                                       flattened to per-key list)
      * ``state.extracted``         -> ``artifacts`` (one list per extracted
                                       key: IPs, ports, domains, hashes,
                                       sessions, etc.)
      * iterated ``result.steps``   -> ``findings`` (one markdown-friendly
                                       narrative entry per step) and
                                       ``tools_used`` (deduped tool names)
      * timestamps + filename       -> ``metadata`` (``started_at``,
                                       ``exported_at``, ``investigation_file``,
                                       ``workflow_name``, ``step_count``)

    Mutable: the state reducer (M1-I1-06) deep-merges incoming deltas into
    the running InvestigationDelta -- findings list-append, artifacts per-key
    list-extend (with dedup), summary last-write-wins, metadata deep-merge.
    """

    summary: str = ""
    artifacts: dict[str, list[str]] = Field(default_factory=dict)
    tools_used: list[str] = Field(default_factory=list)
    findings: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RoutingAttempt(BaseModel):
    """One historical record of a model-routing attempt.

    The router (M2 work) records every attempted model invocation so that
    fallback decisions and post-mortem analysis can see the full chain of
    failures, not just the model that finally succeeded.

    Frozen: an attempt is a historical event -- its fields don't change after
    it happens.
    """

    model_config = ConfigDict(frozen=True)

    model_id: str
    error_type: str
    error_msg: str
    timestamp: datetime = Field(default_factory=_utcnow)


class PendingConfirmation(BaseModel):
    """A destructive-tool invocation that's awaiting user approval.

    Set on ``AgentState.pending_confirmation`` while the HITL gate is open;
    cleared once the user approves or denies. Not frozen because the dialog
    layer may rewrite the params or cost_estimate before approval (e.g. the
    user adjusts the time window of an Arkime deletion).
    """

    tool: str
    params: dict[str, Any] = Field(default_factory=dict)
    cost_estimate: int | float | None = None
    estimate_unavailable: bool = False


class WorkflowContext(BaseModel):
    """Runtime state for a workflow being executed by the agent graph.

    ``steps`` mirrors the list returned by ``WorkflowRegistry.get_steps()``
    (see ``agent/workflows.py``) -- each step is a dict with at minimum
    ``tools`` / ``prompt`` / ``output_key`` keys plus arbitrary YAML-defined
    extensions. We keep it as ``list[dict[str, Any]]`` rather than a typed
    schema to stay tolerant of new step-descriptor fields added in YAML
    without code changes.

    Mutable: ``step_idx`` and ``prev_results`` advance as the workflow
    executes; the graph writes back the new context after each step.
    """

    workflow_name: str
    step_idx: int = 0
    steps: list[dict[str, Any]] = Field(default_factory=list)
    prev_results: dict[str, Any] = Field(default_factory=dict)


# --- reducer stubs (real implementations in M1-I1-06) ----------------------

def _audit_reducer(
    left: list[AuditEntry],
    right: list[AuditEntry],
) -> list[AuditEntry]:
    """Stub append reducer for ``audit_trail``.

    TODO M1-I1-06: replace with the real append-only implementation that
    guarantees monotonic accumulation across checkpoint replays (see proposal
    L147). The naive concatenation here is sufficient for skeleton imports and
    will be validated by the unit tests added in M1-I1-07.
    """
    # TODO M1-I1-06: real implementation
    return (left or []) + (right or [])


def _investigation_reducer(
    left: InvestigationDelta,
    right: InvestigationDelta,
) -> InvestigationDelta:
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
    workflow_ctx: WorkflowContext | None = None
    pending_confirmation: PendingConfirmation | None = None
    safety_mode: Literal["single", "two_step", "disabled"] = "single"
    audit_trail: Annotated[list[AuditEntry], _audit_reducer] = Field(
        default_factory=list,
    )
    investigation: Annotated[InvestigationDelta, _investigation_reducer] = Field(
        default_factory=InvestigationDelta,
    )
    routing_attempts: list[RoutingAttempt] = Field(default_factory=list)
    paged_handle: dict[str, Any] | None = None
