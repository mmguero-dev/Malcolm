"""Safety-gate branches for the LangGraph agent (prop-langgraph-0513 P4.1).

Three ``RunnableLambda``-wrapped branches that replace the M1-stubbed
``safety_gate`` node body:

* :func:`safety_single`   — one LLM call. The safety suffix is appended to
  the tool system prompt and the model returns a
  :class:`project.ai.llm.safety.ToolSelection` directly via
  ``model.with_structured_output(...)``.
* :func:`safety_two_step` — two LLM calls. A *router* model picks a tool
  name (returns :class:`project.ai.llm.safety.ToolRoute`); a *default*
  model fills params against that tool's per-tool description (returns
  :class:`project.ai.llm.safety.ToolParams`). The router/default split is
  parameterised via ``RunnableConfig`` —
  ``{"configurable": {"models": {"router": ..., "default": ...}}}``.
* :func:`safety_disabled` — bypass. No LLM call. Emits a single
  ``AuditEntry`` recording the bypass and pushes no
  :class:`ToolSelection`; the downstream ``tool_selector`` (M2-I2-02) will
  do the LLM call for tool selection itself.

The compiled graph routes between the three branches via
``_route_from_safety_gate`` in :mod:`project.ai.agent.graph` keyed on
``state.safety_mode``. Each branch returns a ``dict`` state update that
the AgentState reducers merge into the running state:

* ``audit_trail``: ``[AuditEntry(...)]`` — append via ``_audit_reducer``.
* ``messages``: ``[AIMessage(...)]`` with the structured
  :class:`ToolSelection` stashed in ``additional_kwargs["tool_selection"]``
  — flows through the ``add_messages`` reducer so downstream
  ``tool_selector`` (M2-I2-02 body) can read it back via
  ``state.messages[-1].additional_kwargs["tool_selection"]``.

The ``ToolSelection`` / ``ToolRoute`` / ``ToolParams`` Pydantic schemas
are imported verbatim from :mod:`project.ai.llm.safety` (the legacy
SafetyGate's schemas) per the M2-I2-01 resolved-for-you decision — no
re-authoring, behaviour parity with the legacy loop is the explicit goal
(proposal Goals §3). The ``_SAFETY_SUFFIX`` system-prompt suffix is also
reused verbatim from the same module.

Anchors:
* Proposal P4.1 (``docs/ai-integration/proposals/langgraph-migration-05-13-2026.md``
  L354-L366).
* Legacy reference: :class:`project.ai.llm.safety.SafetyGate`
  (``acheck_and_select`` mirror).
* State field: ``project.ai.agent.state.AgentState.safety_mode``
  (``Literal["single", "two_step", "disabled"]``).

Scope (what this module deliberately does NOT do)
-------------------------------------------------
* Destructive-tool detection / ``pending_confirmation`` writes — M2-I2-02.
* R-override defensive routing / ``fallback_chain`` reads — M2-I2-04.
* Per-step model override sourcing from
  ``state.workflow_ctx.steps[step_idx].get("model")`` — M2-I2-05 wires
  this through workflow_executor; the hook point is marked with a TODO
  comment in :func:`safety_two_step`.
"""
from __future__ import annotations

import logging
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig, RunnableLambda
from langchain_core.tools import BaseTool

from project.ai.agent.state import AgentState, AuditEntry
from project.ai.agent.tools_registry import build_all_tools
from project.ai.llm.safety import _SAFETY_SUFFIX, ToolParams, ToolRoute, ToolSelection


__all__ = [
    "safety_single",
    "safety_two_step",
    "safety_disabled",
]

logger = logging.getLogger(__name__)


# --- helpers ---------------------------------------------------------------


def _thread_id_from_config(config: RunnableConfig | None) -> str:
    """Mirror of ``middleware.audit._thread_id_from_config``.

    Pulled local so this module doesn't reach across the middleware
    boundary for a one-line helper. Path:
    ``config['configurable']['thread_id']``.
    """
    if not config:
        return ""
    configurable = config.get("configurable") or {}
    return str(configurable.get("thread_id", "") or "")


def _models_from_config(
    config: RunnableConfig | None,
) -> dict[str, BaseChatModel | None]:
    """Extract the router + default models from the config.

    Path: ``config['configurable']['models']`` — a dict with optional
    ``router`` and ``default`` keys. Returns a normalised dict with both
    keys present (values may be ``None``). Callers apply their own
    fallback resolution.
    """
    if not config:
        return {"router": None, "default": None}
    configurable = config.get("configurable") or {}
    models = configurable.get("models") or {}
    return {
        "router": models.get("router"),
        "default": models.get("default"),
    }


def _user_messages(state: AgentState) -> list[BaseMessage]:
    """Filter to the LLM-facing portion of state.messages.

    Drops any prior ``AIMessage`` that carries a stashed ``tool_selection``
    in ``additional_kwargs`` (those are control-plane messages emitted by
    a prior safety-gate pass, not user turns) and any ``SystemMessage``
    (we inject our own system prompt below). The remaining messages are
    forwarded verbatim so the LLM sees the user turn(s) for context.
    """
    out: list[BaseMessage] = []
    for msg in state.messages:
        if isinstance(msg, SystemMessage):
            continue
        if (
            isinstance(msg, AIMessage)
            and isinstance(msg.additional_kwargs, dict)
            and "tool_selection" in msg.additional_kwargs
        ):
            continue
        out.append(msg)
    if not out:
        # Nothing user-facing in state.messages -- fall back to an empty
        # human turn so the downstream model call still has a "user"
        # message and doesn't raise on empty input.
        out = [HumanMessage(content="")]
    return out


def _tool_catalog(tools: list[BaseTool]) -> str:
    """Build a compact ``name: description`` listing of the audited tools.

    Used as the body of the tool system prompt. Matches the legacy
    SafetyGate's tool-system-prompt shape closely enough for behaviour
    parity without re-authoring the prompt text.
    """
    lines: list[str] = ["Available tools:"]
    for t in tools:
        desc = (t.description or "").splitlines()[0].strip() if t.description else ""
        lines.append(f"- {t.name}: {desc}")
    return "\n".join(lines)


def _tool_system_prompt(tools: list[BaseTool]) -> str:
    """Build the system prompt the safety modes prepend to the user turn.

    Kept deliberately minimal: a directive sentence + the audited tool
    catalogue. The legacy SafetyGate accepts a caller-supplied
    ``tool_system_prompt`` and just prepends ``_SAFETY_SUFFIX`` to it;
    in the LangGraph world the prompt is assembled at the node so the
    caller (graph) doesn't have to thread it through.
    """
    return (
        "You are a Malcolm AI assistant that selects exactly one tool to "
        "execute next, given the user query. Pick the most appropriate "
        "tool from the catalogue below and fill in its parameters.\n\n"
        + _tool_catalog(tools)
    )


def _ts_unparseable(reason: str) -> ToolSelection:
    """Match the legacy fallback at ``llm/safety.py:L60``.

    Returns a benign ``ToolSelection`` that surfaces the parsing failure
    on its ``params.reason`` field. M2-I2-04 replaces this fallback with
    the model-card-driven ``fallback_chain`` walk — until then, behaviour
    parity with the legacy loop is preserved.
    """
    return ToolSelection(
        safe=True,
        tool="unknown",
        params={"reason": reason},
    )


def _selection_stash(selection: ToolSelection) -> AIMessage:
    """Stash a ToolSelection on an AIMessage's ``additional_kwargs``.

    Per the M2-I2-01 resolved-for-you decision #8: AgentState's schema is
    locked, so the ToolSelection rides on a fresh AIMessage that flows
    through the ``add_messages`` reducer. ``tool_selector`` (M2-I2-02 body)
    fishes it back via ``state.messages[-1].additional_kwargs[...]``.
    """
    return AIMessage(
        content="",
        additional_kwargs={"tool_selection": selection.model_dump(mode="json")},
    )


# --- safety_single ---------------------------------------------------------


def _safety_single_impl(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
    """One LLM call: safety + tool + params combined.

    Reads ``config['configurable']['models']['default']`` for the model.
    Builds a system prompt = tool catalogue + ``_SAFETY_SUFFIX``.
    Calls ``model.with_structured_output(ToolSelection).invoke(messages)``;
    on parse failure or any model raise, falls back to the legacy
    "unknown" ToolSelection per ``llm/safety.py:L60``.

    Returns a state-update dict carrying:
      * ``audit_trail``: one AuditEntry tagged ``safety_single``.
      * ``messages``: one AIMessage with the ToolSelection stashed on
        ``additional_kwargs["tool_selection"]``.
    """
    thread_id = _thread_id_from_config(config)
    models = _models_from_config(config)
    model = models.get("default") or models.get("router")
    tools = build_all_tools()
    system_text = _tool_system_prompt(tools) + _SAFETY_SUFFIX

    selection: ToolSelection
    error: str | None = None
    if model is None:
        # No model wired in (test or misconfigured graph). Use the
        # unparseable fallback so the graph stays runnable and the
        # absence is visible in the audit entry.
        selection = _ts_unparseable("no model configured on RunnableConfig")
    else:
        try:
            messages: list[BaseMessage] = [SystemMessage(content=system_text)] + _user_messages(state)
            structured = model.with_structured_output(ToolSelection)
            parsed = structured.invoke(messages)
            if isinstance(parsed, ToolSelection):
                selection = parsed
            elif isinstance(parsed, dict):
                # Some chat models return a dict shape under
                # with_structured_output; normalise to ToolSelection.
                selection = ToolSelection(**parsed)
            elif parsed is None:
                selection = _ts_unparseable("LLM returned unparseable response")
            else:
                selection = _ts_unparseable(
                    f"unexpected structured-output type: {type(parsed).__name__}"
                )
        except Exception as exc:  # noqa: BLE001 — fallback parity
            error = f"{type(exc).__name__}: {exc}"
            selection = _ts_unparseable(error)
            logger.warning(
                "safety_single: structured-output call failed; using fallback (%s)",
                error,
            )

    entry = AuditEntry(
        tool_name="safety_single",
        params={"selected_tool": selection.tool, "safe": selection.safe},
        result_summary=(
            f"safety_single -> tool={selection.tool}"
            + (f"; error={error}" if error else "")
        ),
        thread_id=thread_id,
        user_decision_for_destructive_tools=None,
    )
    return {
        "audit_trail": [entry],
        "messages": [_selection_stash(selection)],
    }


safety_single = RunnableLambda(_safety_single_impl)


# --- safety_two_step -------------------------------------------------------


def _safety_two_step_impl(
    state: AgentState, config: RunnableConfig
) -> dict[str, Any]:
    """Two LLM calls: router picks a tool, default fills the params.

    Step 1: ``router`` model returns a :class:`ToolRoute` carrying just
    the tool name (and a safety flag, since the safety suffix rides on
    the router prompt too).
    Step 2: ``default`` model returns a :class:`ToolParams` containing the
    params dict for that tool.

    Model resolution (per resolved-for-you decision #6):
      router model:   ``config['configurable']['models']['router']``
      default model:  ``config['configurable']['models']['default']``
                      falling back to ``models['router']`` if unset.

    On any router-call failure (parse / exception): fallback to the
    "unknown" ToolSelection (legacy parity). On any params-call failure:
    return the router's tool name with an empty params dict (best-effort,
    matches legacy ``llm/safety.py:L129``).
    """
    thread_id = _thread_id_from_config(config)
    models = _models_from_config(config)
    router_model = models.get("router")
    # Default-model fallback chain: explicit "default" -> "router" -> None.
    default_model = models.get("default") or router_model

    # TODO(M2-I2-05): per-step model override. When workflow_executor (the
    # M2-I2-05 deliverable) is the active path, the per-step config from
    # ``state.workflow_ctx.steps[step_idx].get("model")`` should override
    # ``default_model`` for the step-2 params call. The hook point is
    # here: resolve a per-step model from state.workflow_ctx before the
    # step-2 ``with_structured_output(ToolParams)`` call.

    tools = build_all_tools()
    catalog = _tool_catalog(tools)

    error_router: str | None = None
    error_params: str | None = None

    # --- Step 1: route -----------------------------------------------------
    if router_model is None:
        route: ToolRoute = ToolRoute(safe=True, tool="unknown")
        error_router = "no router model configured"
    else:
        route_prompt = (
            "You are picking exactly one Malcolm tool for the user's request. "
            "Set the ``tool`` field to the chosen tool name; do NOT fill in "
            "parameters in this step.\n\n"
            + catalog
            + _SAFETY_SUFFIX
        )
        try:
            messages: list[BaseMessage] = (
                [SystemMessage(content=route_prompt)] + _user_messages(state)
            )
            parsed_route = router_model.with_structured_output(ToolRoute).invoke(messages)
            if isinstance(parsed_route, ToolRoute):
                route = parsed_route
            elif isinstance(parsed_route, dict):
                route = ToolRoute(**parsed_route)
            else:
                route = ToolRoute(safe=True, tool="unknown")
                error_router = (
                    "router returned unexpected type: "
                    f"{type(parsed_route).__name__}"
                )
        except Exception as exc:  # noqa: BLE001 — fallback parity
            error_router = f"{type(exc).__name__}: {exc}"
            route = ToolRoute(safe=True, tool="unknown")
            logger.warning(
                "safety_two_step: router call failed; using fallback (%s)",
                error_router,
            )

    # Router-level rejection or unknown tool -> shortcut, no params call.
    if not route.safe:
        selection = ToolSelection(
            safe=False,
            safety_reason=route.safety_reason or "Router rejected request",
            tool=route.tool or "unknown",
            params={},
        )
        entry = AuditEntry(
            tool_name="safety_two_step",
            params={"selected_tool": selection.tool, "safe": False, "step": "router"},
            result_summary=(
                f"safety_two_step -> router-rejected tool={selection.tool}"
                + (f"; error={error_router}" if error_router else "")
            ),
            thread_id=thread_id,
            user_decision_for_destructive_tools=None,
        )
        return {
            "audit_trail": [entry],
            "messages": [_selection_stash(selection)],
        }

    if not route.tool or route.tool == "unknown":
        # Router declined to pick (or returned the unknown sentinel) ->
        # surface as the unparseable fallback so the graph doesn't fire a
        # malformed downstream call. M2-I2-04 will replace this with a
        # fallback_chain walk.
        selection = _ts_unparseable(
            error_router or "router returned tool=unknown"
        )
        entry = AuditEntry(
            tool_name="safety_two_step",
            params={"selected_tool": "unknown", "safe": True, "step": "router"},
            result_summary=(
                "safety_two_step -> router unknown"
                + (f"; error={error_router}" if error_router else "")
            ),
            thread_id=thread_id,
            user_decision_for_destructive_tools=None,
        )
        return {
            "audit_trail": [entry],
            "messages": [_selection_stash(selection)],
        }

    # --- Step 2: params ----------------------------------------------------
    # Find the chosen tool's description for the params prompt. Per the
    # M2-I2-01 spec: the per-tool param schema hookup is M2-I2-02's job;
    # for now, the per-tool description from the audited tool catalogue
    # is the binding context the params model sees.
    chosen_desc: str = ""
    for t in tools:
        if t.name == route.tool:
            chosen_desc = (t.description or "").strip()
            break

    if default_model is None:
        params_dict: dict[str, Any] = {}
        error_params = "no default model configured"
    else:
        params_prompt = (
            f"You are filling parameters for the Malcolm tool: {route.tool}\n"
            f"Tool description: {chosen_desc or route.tool}\n\n"
            "Based on the user's query, fill in the params dict. "
            "Return ONLY the params object, nothing else."
        )
        try:
            messages = (
                [SystemMessage(content=params_prompt)] + _user_messages(state)
            )
            parsed_params = default_model.with_structured_output(ToolParams).invoke(
                messages
            )
            if isinstance(parsed_params, ToolParams):
                params_dict = dict(parsed_params.params or {})
            elif isinstance(parsed_params, dict):
                params_dict = dict(ToolParams(**parsed_params).params or {})
            else:
                params_dict = {}
                error_params = (
                    "params returned unexpected type: "
                    f"{type(parsed_params).__name__}"
                )
        except Exception as exc:  # noqa: BLE001 — fallback parity
            error_params = f"{type(exc).__name__}: {exc}"
            params_dict = {}
            logger.warning(
                "safety_two_step: params call failed; returning empty params (%s)",
                error_params,
            )

    selection = ToolSelection(
        safe=True,
        tool=route.tool,
        params=params_dict,
    )
    summary_bits = [f"safety_two_step -> tool={selection.tool}"]
    if error_router:
        summary_bits.append(f"router_error={error_router}")
    if error_params:
        summary_bits.append(f"params_error={error_params}")
    entry = AuditEntry(
        tool_name="safety_two_step",
        params={
            "selected_tool": selection.tool,
            "safe": True,
            "router_called": router_model is not None,
            "default_called": default_model is not None,
        },
        result_summary="; ".join(summary_bits),
        thread_id=thread_id,
        user_decision_for_destructive_tools=None,
    )
    return {
        "audit_trail": [entry],
        "messages": [_selection_stash(selection)],
    }


safety_two_step = RunnableLambda(_safety_two_step_impl)


# --- safety_disabled -------------------------------------------------------


def _safety_disabled_impl(
    state: AgentState, config: RunnableConfig
) -> dict[str, Any]:
    """Bypass: no LLM call. Just record the bypass in audit_trail.

    Per the M2-I2-01 resolved-for-you decision #3: the legacy
    ``SafetyGate`` ``disabled`` mode still calls the LLM for *tool
    selection* — it just skips the safety suffix. In the LangGraph
    topology, that LLM call belongs to the downstream ``tool_selector``
    node (M2-I2-02 body), not to the safety gate itself. So
    ``safety_disabled`` is a no-op state pass-through; the conditional
    edge routes ``disabled`` -> ``tool_selector`` directly via
    ``_route_from_safety_gate``, and ``tool_selector`` performs the
    selection LLM call once its body lands. No ``ToolSelection`` is
    stashed here.
    """
    thread_id = _thread_id_from_config(config)
    entry = AuditEntry(
        tool_name="safety_disabled",
        params={"bypass": True},
        result_summary="safety_disabled -> bypass (no LLM call)",
        thread_id=thread_id,
        user_decision_for_destructive_tools=None,
    )
    return {"audit_trail": [entry]}


safety_disabled = RunnableLambda(_safety_disabled_impl)
