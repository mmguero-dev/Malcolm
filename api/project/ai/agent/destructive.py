"""Destructive-tool detection for the LangGraph agent (prop-langgraph-0513 P4.2).

Replaces the legacy hard-coded destructive-tool list with a manifest-driven
flag. The tool manifest at ``api/project/ai/config/tools/manifest.yml`` is
the single source of truth: tools that carry ``destructive: true`` route
the graph through the HITL pause point.

The ``tool_selector`` node (in :mod:`project.ai.agent.graph`) calls
:func:`detect_destructive` after the ``safety_gate`` branches produce a
:class:`project.ai.llm.safety.ToolSelection`. When the selected tool is
destructive, ``detect_destructive`` returns a
:class:`project.ai.agent.state.PendingConfirmation` carrying a best-effort
cost estimate; ``tool_selector`` writes it to ``state.pending_confirmation``
and the static ``interrupt_before=["tool_executor"]`` (M1-I2-04) pauses the
graph automatically. The Flask ``POST /mapi/ai/v1/confirm`` route
(M2-I2-03) resumes execution.

Cost-estimate heuristic (per proposal P4.2 — intentionally minimal; better
estimation is named as "out of scope" for the migration):

* ``arkime:export`` — try to read a preceding search-result count from
  ``state.investigation.artifacts["sessions"]`` (the canonical IR field
  populated by upstream ``opensearch:search`` / ``arkime:list_sessions``
  result postprocessing). Falls back to ``cost_estimate=None`` with
  ``estimate_unavailable=True`` when no count is available.
* ``arkime:hunt_create`` — emits ``cost_estimate=None`` with
  ``estimate_unavailable=True`` per OQ-004 resolution: hunts search
  payloads not session metadata, so no preceding-step session count is a
  reliable proxy.

This module deliberately does NOT:

* edit ``state.pending_confirmation`` directly (the ``tool_selector`` node
  owns that write surface);
* modify ``interrupt_before`` configuration (already wired in M1-I2-04);
* implement R-override defensive routing (M2-I2-04).

Anchors:
* Proposal P4.2 (``docs/ai-integration/proposals/langgraph-migration-05-13-2026.md``
  L368-L375).
* Motivating example: same proposal L25-L35.
* OQ-004 resolution: ``docs/ai-integration/prop-langgraph-0513-langgraph-migration/
  open-questions/resolved/OQ-004-arkime-hunt-create-tool-shape.md``.
"""
from __future__ import annotations

import logging
from typing import Any

from project.ai.agent.state import AgentState, PendingConfirmation
from project.ai.config.tools.catalog import ToolManifest


__all__ = [
    "load_destructive_tools",
    "detect_destructive",
]

logger = logging.getLogger(__name__)


# Module-level cache: the manifest file changes only between deploys, so a
# single load is correct for the process lifetime. Mirror the lazy-init
# pattern used by routes.py / malcolm_server.py (they instantiate
# ``ToolManifest()`` once at module-import time).
_DESTRUCTIVE_TOOLS_CACHE: set[str] | None = None


def load_destructive_tools(manifest_file: str | None = None) -> set[str]:
    """Return the set of UI-level tool names flagged ``destructive: true``.

    Reads ``api/project/ai/config/tools/manifest.yml`` via the existing
    :class:`project.ai.config.tools.catalog.ToolManifest` loader so the
    parse path is identical to what routes.py / malcolm_server.py use.

    Parameters
    ----------
    manifest_file:
        Optional override path (test-only). When ``None``, the default
        bundled manifest at ``api/project/ai/config/tools/manifest.yml`` is
        loaded. Passing an explicit path bypasses the module-level cache so
        tests can swap fixtures without monkeypatching the cache slot.

    Returns
    -------
    set[str]
        The tool names whose manifest entries carry ``destructive: true``.
        Empty set if the manifest defines no destructive tools.
    """
    global _DESTRUCTIVE_TOOLS_CACHE

    if manifest_file is None and _DESTRUCTIVE_TOOLS_CACHE is not None:
        return _DESTRUCTIVE_TOOLS_CACHE

    manifest = ToolManifest(manifest_file=manifest_file)
    destructive: set[str] = set()
    # ToolManifest exposes ``tool_names()`` + ``get_param_schema()`` but not
    # the raw defn dict; reach into the private slot since both live in the
    # same project and the alternative is parallel parsing of the file. The
    # ``_tools`` slot is the same dict-of-dicts ``yaml.safe_load`` produced.
    for name, defn in manifest._tools.items():  # noqa: SLF001 — module-internal cohesion
        if isinstance(defn, dict) and defn.get("destructive") is True:
            destructive.add(name)

    if manifest_file is None:
        _DESTRUCTIVE_TOOLS_CACHE = destructive

    return destructive


def _count_from_investigation_artifacts(state: AgentState) -> int | None:
    """Try to read a session-count from ``state.investigation.artifacts``.

    Returns the length of the ``"sessions"`` artifact list when present and
    non-empty. The result-postprocessor (M2 follow-up) is responsible for
    populating this artifact key from upstream ``opensearch:search`` /
    ``arkime:list_sessions`` results; this helper is best-effort and stays
    silent when the field is absent.
    """
    if state.investigation is None:
        return None
    sessions = state.investigation.artifacts.get("sessions")
    if isinstance(sessions, list) and sessions:
        return len(sessions)
    return None


def _estimate_cost(
    tool_name: str,
    params: dict[str, Any],
    state: AgentState,
) -> tuple[int | float | None, bool]:
    """Compute the best-effort cost estimate for a destructive tool.

    Returns ``(cost_estimate, estimate_unavailable)`` per the
    :class:`PendingConfirmation` schema contract — when the estimate is
    real, ``estimate_unavailable`` is ``False``; when it can't be
    determined, the estimate is ``None`` and ``estimate_unavailable`` is
    ``True``.

    Per-tool heuristic:

    * ``arkime:export`` — read session count from
      ``state.investigation.artifacts["sessions"]``.
    * ``arkime:hunt_create`` — always unavailable per OQ-004 (payload-scan
      cost is not modelled by session count).
    * any other future destructive tool — unavailable until a follow-up
      proposal defines its heuristic.

    Parameters
    ----------
    tool_name:
        Manifest UI-level tool name (e.g. ``"arkime:export"``).
    params:
        Tool-call params (not currently used by either heuristic; reserved
        for tools whose cost depends on a param like ``time_from``).
    state:
        Current ``AgentState`` — read-only.
    """
    del params  # not currently used; reserved for future heuristics

    if tool_name == "arkime:export":
        count = _count_from_investigation_artifacts(state)
        if count is not None:
            return count, False
        return None, True

    if tool_name == "arkime:hunt_create":
        # Per OQ-004 resolution: payload-scan hunts have no reliable
        # session-count proxy. Surface this explicitly via
        # estimate_unavailable=True so the UI can render an "unknown cost"
        # warning rather than silently assume zero.
        return None, True

    # Default for any future destructive tool: emit unavailable so a
    # follow-up issue must consciously add a heuristic before the
    # confirmation card renders a number.
    return None, True


def detect_destructive(
    tool_name: str,
    params: dict[str, Any],
    state: AgentState,
) -> PendingConfirmation | None:
    """Return a :class:`PendingConfirmation` iff ``tool_name`` is destructive.

    Called from the ``tool_selector`` node body after the safety branches
    produce a :class:`ToolSelection`. When ``tool_name`` is listed
    ``destructive: true`` in the tool manifest, returns a
    ``PendingConfirmation`` carrying the tool name, params, and the cost
    estimate computed by :func:`_estimate_cost`. When not destructive,
    returns ``None`` so the caller can leave ``state.pending_confirmation``
    untouched (the field defaults to ``None`` on a fresh ``AgentState``).

    Parameters
    ----------
    tool_name:
        Manifest UI-level tool name from the upstream ``ToolSelection``.
    params:
        Tool-call params from the same ``ToolSelection``. Passed through
        verbatim to the ``PendingConfirmation``; the HITL endpoint may
        override these via the ``modifications`` body field (M2-I2-03).
    state:
        Current ``AgentState`` (read-only) for cost-estimate context.

    Returns
    -------
    PendingConfirmation | None
        A ``PendingConfirmation`` with both ``cost_estimate`` and
        ``estimate_unavailable`` populated when ``tool_name`` is
        destructive; ``None`` otherwise.
    """
    destructive_tools = load_destructive_tools()
    if tool_name not in destructive_tools:
        return None

    cost_estimate, estimate_unavailable = _estimate_cost(
        tool_name, params, state
    )
    return PendingConfirmation(
        tool=tool_name,
        params=dict(params or {}),
        cost_estimate=cost_estimate,
        estimate_unavailable=estimate_unavailable,
    )
