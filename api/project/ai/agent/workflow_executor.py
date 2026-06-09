"""Workflow runtime executor (prop-langgraph-0513 P5.1 / M2-I2-05).

Replaces the M1-stubbed ``workflow_step_planner`` node body. On each
invocation, the executor:

1. Reads the current step from ``state.workflow_ctx.steps[step_idx]``
   (M1-I1-04 schema). Falls back to a defensive
   ``WorkflowRegistry().get_steps(workflow_name)`` load if ``steps`` is
   empty (covers callers that wired ``WorkflowContext`` without
   pre-populating the step list).
2. Renders the step's ``prompt`` with ``{prev.<field>}`` substituted via
   :func:`_substitute_prev_fields`, which mirrors the legacy
   ``loop.py:259-270`` semantics — list-flattening with ``", "``, and the
   legacy missing-key fallback ``f"(no {field_name} found yet)"``.
3. Resolves each ``{prev.<field>}`` via :data:`LEGACY_FIELD_MAPPING`
   (OQ-005 Option C: path-rewriting table; YAMLs unchanged) against
   :attr:`project.ai.agent.state.AgentState.investigation` (the new
   Investigation IR).
4. Stashes the rendered prompt + step metadata + the step's
   ``tools=[...]`` allowlist + per-step ``model:`` override on
   ``state.workflow_ctx.prev_results["__current_step__"]`` so downstream
   nodes (``safety_*`` branches and ``tool_selector``, M2-I2-01 /
   M2-I2-02) can read them without polluting the message stream.

The function signature matches the M1 stub
(``def execute_step(state: AgentState) -> dict[str, Any]``) so the
topology binding in :mod:`project.ai.agent.graph` is a one-line swap. An
optional ``config: RunnableConfig | None`` is accepted (LangGraph allows
both single-arg and two-arg RunnableLambda functions) so a future round
can thread per-step config without changing this signature.

The five shipped workflow YAML files
(``api/project/ai/config/workflows/*.yml``) keep their existing format
unchanged — the executor reads them through :class:`WorkflowRegistry`.
No code generation, no per-workflow subgraphs (P5.1 prohibits both).

Audit-trail tagging
-------------------
The audit entry's ``tool_name`` is the bare ``"workflow_step_planner"``
(no ``.stub`` suffix) — this is the M2 rename that signals "real body,
not the M1 stub" (matches the parallel ``tool_selector`` rename in
M2-I2-02).

LEGACY_FIELD_MAPPING contents (OQ-005 resolution)
-------------------------------------------------
The legacy ``state.extracted`` dict stored ECS-style dotted field names
as literal flat-string keys (e.g.
``state.extracted["network.community_id"] = ["1:abc...", "1:def..."]``).
The new :class:`project.ai.agent.state.InvestigationDelta` carries the
same data under ``artifacts``, keyed by the same dotted field name —
that's how the legacy ``_extract_workflow_data`` writes to ``extracted``
(``loop.py:316-345``) and how the new IR reducer accumulates artifacts.

Right-hand side of the mapping is therefore ``artifacts.<field>`` — a
dotted path into :class:`InvestigationDelta` resolved by
:func:`_deep_get_attr`.

Stash key convention
--------------------
``state.workflow_ctx.prev_results["__current_step__"]`` — the
double-underscore prefix signals "control plane, not workflow output".
Workflow-result writes (from ``result_postprocessor``) go under regular
keys (e.g. ``step_0``, ``step_1``); the control-plane key is
write-once-per-step and overwritten on the next planner invocation.

The stash payload is::

    {
        "step_idx": int,
        "workflow_name": str,
        "goal": str,
        "rendered_prompt": str,
        "allowed_tools": list[str],
        "model": str | None,
        "extract_fields": list[str],
    }

Hand-offs to other M2 issues:

* ``allowed_tools`` is *visible* here; the actual enforcement
  (rejecting a ``ToolSelection`` for a tool outside the allowlist) lives
  in M2-I2-02 (``tool_selector`` body) and M2-I2-08's E2E gate.
* ``model`` is *stashed* here; the actual injection into the
  ``RunnableConfig`` for the per-step LLM call is a future round —
  ``safety.py:safety_two_step`` has the ``TODO(M2-I2-05)`` marker at
  the hook point, but the injection itself is not owned by M2-I2-05.

Anchors
-------
* Proposal P5.1:
  ``docs/ai-integration/proposals/langgraph-migration-05-13-2026.md``
  L402-L407.
* OQ-005 resolution:
  ``planning/.../open-questions/resolved/OQ-005-prev-field-substitution-source.md``
  (Option C — path-rewriting table in this module).
* Legacy parity reference: ``agent/loop.py:L259-L270`` (substitution)
  and ``L110-L118`` (allowlist enforcement).
"""
from __future__ import annotations

import logging
import re
from typing import Any

from langchain_core.runnables import RunnableConfig

from project.ai.agent.state import (
    AgentState,
    AuditEntry,
    InvestigationDelta,
    WorkflowContext,
)
from project.ai.agent.workflows import WorkflowRegistry


__all__ = [
    "execute_step",
    "LEGACY_FIELD_MAPPING",
]

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# OQ-005 resolution: path-rewriting table.
# ---------------------------------------------------------------------------

#: Legacy-flat-key → new-IR dotted path.
#:
#: The keys on the left mirror every distinct ``{prev.<key>}`` token
#: appearing across the 5 shipped workflow YAMLs (see OQ-005
#: enumeration table). The right-hand-side paths walk
#: :class:`project.ai.agent.state.InvestigationDelta` via dotted notation
#: resolved by :func:`_deep_get_attr` (attribute access for Pydantic
#: fields, dict-lookup for inner ``artifacts``/``metadata`` keys).
#:
#: New entries are added here when new ``{prev.<key>}`` tokens appear in
#: workflow YAMLs; the YAMLs themselves are never edited.
LEGACY_FIELD_MAPPING: dict[str, str] = {
    "network.community_id": "artifacts.network.community_id",
    "source.ip":            "artifacts.source.ip",
    "rootId":               "artifacts.rootId",
}


# ---------------------------------------------------------------------------
# Stash key convention.
# ---------------------------------------------------------------------------

#: Control-plane key under ``WorkflowContext.prev_results`` that carries
#: the current step's rendered prompt, allowlist, and per-step model
#: override. Double-underscore prefix signals "control plane, not
#: workflow output" — workflow-result writes use regular keys.
CURRENT_STEP_KEY: str = "__current_step__"


# ---------------------------------------------------------------------------
# Helpers.
# ---------------------------------------------------------------------------

_PREV_FIELD_RE = re.compile(r"\{prev\.([\w.]+)\}")


def _deep_get_attr(root: Any, dotted_path: str) -> Any:
    """Walk a dotted path through Pydantic attrs + nested dicts.

    Returns the resolved value or ``None`` if any segment is missing.
    Used to resolve the right-hand side of :data:`LEGACY_FIELD_MAPPING`
    against :class:`project.ai.agent.state.InvestigationDelta`.

    Walk semantics: at each segment, try attribute access first
    (``getattr``); if that fails or yields ``None``, try dict-style
    ``[key]`` lookup. This handles the ``InvestigationDelta`` shape where
    ``artifacts`` is a Pydantic field but its keys (e.g.
    ``"network.community_id"``) are stored as flat string keys in the
    underlying dict.

    Notably, the *full remainder* of the path after ``artifacts`` is
    treated as a single flat key (mirroring the legacy ``state.extracted``
    convention) — so ``"artifacts.network.community_id"`` resolves to
    ``investigation.artifacts["network.community_id"]``, not
    ``investigation.artifacts["network"]["community_id"]``.
    """
    if not dotted_path:
        return root
    segments = dotted_path.split(".", 1)
    head, tail = segments[0], segments[1] if len(segments) > 1 else ""

    # Attribute step (e.g. ``artifacts`` on InvestigationDelta).
    next_val: Any = None
    if hasattr(root, head):
        next_val = getattr(root, head, None)
    elif isinstance(root, dict):
        next_val = root.get(head)
    else:
        return None

    if next_val is None:
        return None

    if not tail:
        return next_val

    # Once we're inside a dict-typed field (artifacts, metadata), the
    # remainder of the path is a *single flat key* — legacy
    # state.extracted used flat dotted keys (e.g. "network.community_id"
    # as one literal string).
    if isinstance(next_val, dict):
        if tail in next_val:
            return next_val[tail]
        # Fall through to recursion only if the flat key isn't there;
        # this lets metadata-style nested dicts still resolve.
        return _deep_get_attr(next_val, tail)

    return _deep_get_attr(next_val, tail)


def _resolve_prev_field(state: AgentState, field_name: str) -> str:
    """Resolve a single ``{prev.<field_name>}`` reference.

    Mirrors the legacy ``loop.py:259-270`` semantics:

    * Look up the field in :data:`LEGACY_FIELD_MAPPING`; if absent,
      probe ``investigation.artifacts.<field_name>`` directly (covers
      unmapped fields gracefully).
    * If the resolved value is a list, render as ``", ".join(...)``.
    * If the resolved value is ``None`` (missing key) or otherwise
      empty, render the legacy fallback string
      ``f"(no {field_name} found yet)"``.
    * Otherwise, ``str(value)``.
    """
    investigation = state.investigation
    if investigation is None:
        return f"(no {field_name} found yet)"

    target_path = LEGACY_FIELD_MAPPING.get(
        field_name, f"artifacts.{field_name}"
    )
    value = _deep_get_attr(investigation, target_path)

    if value is None:
        return f"(no {field_name} found yet)"
    if isinstance(value, list):
        if not value:
            return f"(no {field_name} found yet)"
        return ", ".join(str(v) for v in value)
    return str(value)


def _substitute_prev_fields(state: AgentState, text: str) -> str:
    """Replace every ``{prev.<field>}`` token in ``text``.

    Regex matches ``\\{prev\\.([\\w.]+)\\}`` — accepts dotted field
    names (e.g. ``network.community_id``) as one capture group, mirroring
    the legacy resolver at ``loop.py:270``.
    """
    if not text:
        return text

    def _replacer(match: re.Match[str]) -> str:
        return _resolve_prev_field(state, match.group(1))

    return _PREV_FIELD_RE.sub(_replacer, text)


def _thread_id_from_config(config: RunnableConfig | None) -> str:
    """Pull ``thread_id`` from RunnableConfig; empty-string on miss.

    Mirrors the helper in :mod:`project.ai.agent.safety` so the audit
    entry can be traced back to the LangGraph run.
    """
    if not config:
        return ""
    configurable = config.get("configurable") or {}
    return str(configurable.get("thread_id", "") or "")


def _load_steps_defensively(workflow_name: str) -> list[dict[str, Any]]:
    """Defensive fallback: load steps via WorkflowRegistry on demand.

    Used when ``state.workflow_ctx.steps`` is empty — covers callers
    that wired ``WorkflowContext(workflow_name=...)`` without
    pre-populating the step list. Returns ``[]`` if the workflow id
    isn't known to the registry.
    """
    try:
        registry = WorkflowRegistry()
    except Exception:  # pragma: no cover -- defensive against import-time issues
        logger.exception(
            "WorkflowRegistry construction failed during defensive load "
            "for workflow_name=%r",
            workflow_name,
        )
        return []
    wf = registry.get(workflow_name)
    if wf is None:
        logger.warning(
            "execute_step: unknown workflow_name=%r; no steps to plan.",
            workflow_name,
        )
        return []
    return list(wf.steps)


# ---------------------------------------------------------------------------
# Node body.
# ---------------------------------------------------------------------------


def execute_step(
    state: AgentState,
    config: RunnableConfig | None = None,
) -> dict[str, Any]:
    """Plan the current workflow step. Body of ``workflow_step_planner``.

    Reads ``state.workflow_ctx.steps[step_idx]``, renders the step's
    prompt with ``{prev.<field>}`` substitution, and stashes the
    rendered prompt + allowlist + per-step model on
    ``state.workflow_ctx.prev_results[CURRENT_STEP_KEY]``. Emits a
    single :class:`AuditEntry` tagged ``"workflow_step_planner"``.

    Does **not** bump ``state.workflow_ctx.step_idx`` — that's
    ``_workflow_advance``'s job (M1 contract preserved).

    Returns a state-update dict for the AgentState reducers. Defensive
    no-op (audit only) when ``workflow_ctx`` is ``None`` — the M1
    topology routes through this node only when ``workflow_ctx`` is
    set, but the stub didn't enforce it and we don't either.
    """
    thread_id = _thread_id_from_config(config)

    if state.workflow_ctx is None:
        return {
            "audit_trail": [
                AuditEntry(
                    tool_name="workflow_step_planner",
                    params={},
                    result_summary="no workflow_ctx; no-op",
                    thread_id=thread_id,
                )
            ]
        }

    ctx = state.workflow_ctx
    step_idx = ctx.step_idx
    steps = list(ctx.steps) if ctx.steps else _load_steps_defensively(
        ctx.workflow_name
    )

    if not steps or step_idx >= len(steps):
        return {
            "audit_trail": [
                AuditEntry(
                    tool_name="workflow_step_planner",
                    params={
                        "step_idx": step_idx,
                        "workflow_name": ctx.workflow_name,
                    },
                    result_summary=(
                        "step_idx out of range" if steps
                        else "no steps available"
                    ),
                    thread_id=thread_id,
                )
            ]
        }

    step = steps[step_idx]
    raw_prompt = str(step.get("prompt", "") or "")
    rendered_prompt = _substitute_prev_fields(state, raw_prompt)
    allowed_tools = list(step.get("tools", []) or [])
    per_step_model = step.get("model")
    if per_step_model is not None:
        per_step_model = str(per_step_model)
    goal = str(step.get("goal", "") or "")
    extract_fields = list(step.get("extract", []) or [])

    stash_payload: dict[str, Any] = {
        "step_idx": step_idx,
        "workflow_name": ctx.workflow_name,
        "goal": goal,
        "rendered_prompt": rendered_prompt,
        "allowed_tools": allowed_tools,
        "model": per_step_model,
        "extract_fields": extract_fields,
    }

    new_prev_results = dict(ctx.prev_results)
    new_prev_results[CURRENT_STEP_KEY] = stash_payload

    updated_ctx = WorkflowContext(
        workflow_name=ctx.workflow_name,
        step_idx=ctx.step_idx,  # M1 contract: do NOT bump step_idx here.
        steps=list(ctx.steps) if ctx.steps else list(steps),
        prev_results=new_prev_results,
    )

    audit = AuditEntry(
        tool_name="workflow_step_planner",
        params={
            "step_idx": step_idx,
            "workflow_name": ctx.workflow_name,
            "allowed_tools": allowed_tools,
            "model": per_step_model,
        },
        result_summary=(
            f"planned step {step_idx} ({goal!r}) with "
            f"{len(allowed_tools)} allowed tool(s)"
        ),
        thread_id=thread_id,
    )

    return {
        "workflow_ctx": updated_ctx,
        "audit_trail": [audit],
    }
