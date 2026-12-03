"""Pre-migration response shapes for Flask ``/mapi/ai/v1/*`` routes.

Captured against SHA ``c639e740`` BEFORE M3-I1-03's route rewrite drove
the four primary AI routes (``/ask``, ``/workflow``, ``/execute``, plus
the read-only ``/status`` and ``/commands``) through the compiled
LangGraph singleton from :func:`project.ai.routes._get_confirm_graph`.

M3-I1-07's acceptance gate (``test_routes.py``) asserts that the new
graph-driven routes produce responses whose JSON envelopes match the
field shapes recorded here for the golden-path requests. M3-I1-06's
grep audit checks for this file's presence as part of its
pre-deletion gate (R1 recommendation #1 — first-class deliverable).

Each constant is a ``dict[str, type]`` mapping field name to the Python
type the legacy handler returned. Use :func:`assert_response_matches`
to compare a JSON response dict against a schema; types are checked
with ``isinstance`` (so ``int`` does NOT match ``bool`` because of
``isinstance(True, int) == True`` — be intentional about which dicts
specify ``bool`` vs ``int``). Optional/extra keys carried by the new
handler are tolerated; missing required keys fail the assertion.

Per proposal success criterion #6 (``L578``): the Flask
``/mapi/ai/v1/*`` API contract must remain unchanged for the four
public routes through the graph migration.
"""

from __future__ import annotations

from typing import Any


# ---------------------------------------------------------------------------
# /status -- GET (legacy SHA c639e740: routes.py L101-L116)
# ---------------------------------------------------------------------------
#
# Success body:
#     {"enabled": True, "default_model": str, "safety_mode": str,
#      "execute_enabled": bool}
# Failure body (config load raised):
#     {"enabled": False, "error": str}
# Only the success body is captured as a contract; the error branch is
# best-effort.
STATUS_FIELDS: dict[str, type] = {
    "enabled": bool,
    "default_model": str,
    "safety_mode": str,
    "execute_enabled": bool,
}


# ---------------------------------------------------------------------------
# /ask -- POST (legacy SHA c639e740: routes.py L125-L249)
# ---------------------------------------------------------------------------
#
# Body axis ``mode`` selects the response shape:
#     mode="navigate" (default)  -> ASK_NAVIGATE_RESOLVED_FIELDS or
#                                   ASK_NAVIGATE_ERROR_FIELDS
#     mode="data"                -> ASK_DATA_FIELDS
#     mode="execute"             -> ASK_EXECUTE_FIELDS (if enabled)
#
# Navigate / resolved branch (status="resolved", tool selected, _build_action
# produced a navigation envelope -- L226-L233 of legacy file):
ASK_NAVIGATE_RESOLVED_FIELDS: dict[str, type] = {
    "status": str,           # always "resolved"
    "intent": str,           # the resolved tool name
    "actions": list,         # list of action dicts from _build_action
    "auto_navigate": bool,   # always True on resolved
    "message": str,          # human-readable description of the action
    "duration_ms": int,
}

# Navigate / blocked or unknown branch (status="error", L243-L249):
ASK_NAVIGATE_ERROR_FIELDS: dict[str, type] = {
    "status": str,           # "error"
    "intent": str,           # tool name or "unknown"
    "message": str,          # one of _UNKNOWN_MESSAGES entries
    "auto_navigate": bool,   # always False
    "duration_ms": int,
}

# Data mode (L183-L191):
ASK_DATA_FIELDS: dict[str, type] = {
    "status": str,           # "resolved" | "blocked" | "error"
    "tool": str,
    "params": dict,
    "model_used": str,
    # "artifacts": dict | None  -- may be None; not strictly typed here.
    "duration_ms": int,
}

# Execute mode success (L209-L216):
ASK_EXECUTE_FIELDS: dict[str, type] = {
    "status": str,           # "ok" | "error"
    "tool": str,
    "params": dict,
    "data": dict,            # actual tool output (or {"error": ...})
    "model_used": str,
    "duration_ms": int,
}


# ---------------------------------------------------------------------------
# /commands -- GET (legacy SHA c639e740: routes.py L252-L258)
# ---------------------------------------------------------------------------
COMMANDS_FIELDS: dict[str, type] = {
    "commands": list,
}


# ---------------------------------------------------------------------------
# /workflow -- POST (legacy SHA c639e740: routes.py L261-L285)
# ---------------------------------------------------------------------------
#
# Legacy /workflow passes through the ``AgentResult.model_dump()`` envelope
# from ``project.ai.agent.loop.run_agent`` (agent/models.py L49-L58). All
# the documented fields the run_agent contract guarantees:
WORKFLOW_FIELDS: dict[str, type] = {
    "success": bool,
    "answer": str,
    "steps": list,          # list of StepRecord dicts
    "urls": dict,
    "data": dict,
    "error": str,
    "model_used": str,
    "total_steps": int,
}

# Graph-paused-at-destructive-interrupt response (NEW shape introduced by
# M3-I1-03 because the graph can now pause mid-workflow). Tracked here so
# M3-I1-07's tests have a canonical shape to assert against. The legacy
# /workflow never produced this branch.
WORKFLOW_PAUSED_FIELDS: dict[str, type] = {
    "thread_id": str,
    "paused_at": str,        # "destructive_confirmation_required"
    "pending": dict,         # PendingConfirmation.model_dump()
}


# ---------------------------------------------------------------------------
# /execute -- POST (legacy SHA c639e740: routes.py L288-L344)
# ---------------------------------------------------------------------------
EXECUTE_FIELDS: dict[str, type] = {
    "tool": str,
    "status": str,           # "ok" | "error"
    "data": dict,            # tool result (or {"error": ...})
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def assert_response_matches(
    response: dict[str, Any],
    schema: dict[str, type],
    *,
    allow_extra: bool = True,
) -> None:
    """Assert that ``response`` contains every key in ``schema`` with the
    typed value the schema declares.

    Parameters
    ----------
    response:
        The decoded JSON body from a route under test.
    schema:
        One of the ``*_FIELDS`` constants in this module.
    allow_extra:
        When ``True`` (the default), keys in ``response`` not present in
        ``schema`` are tolerated. M3-I1-07's acceptance gate uses this
        forgiving mode because the graph-driven routes may carry richer
        diagnostic envelopes than the legacy handlers did.

    Raises
    ------
    AssertionError
        On a missing required key, a wrong-type value, or (when
        ``allow_extra=False``) an unexpected extra key.
    """
    missing = [k for k in schema if k not in response]
    assert not missing, f"missing keys: {missing!r} in {sorted(response.keys())!r}"

    for key, expected_type in schema.items():
        value = response[key]
        assert isinstance(value, expected_type), (
            f"field {key!r}: expected {expected_type.__name__}, "
            f"got {type(value).__name__} (value={value!r})"
        )

    if not allow_extra:
        extra = [k for k in response if k not in schema]
        assert not extra, f"unexpected extra keys: {extra!r}"
