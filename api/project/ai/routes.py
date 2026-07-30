"""Flask API routes for the AI chat widget.

These routes bridge HTTP requests from the browser widget to the
LangGraph-driven AI agent (prop-langgraph-0513). The widget calls
these endpoints; the routes invoke the compiled graph via the shared
``_get_confirm_graph()`` singleton (M2-I2-03) so /ask, /workflow,
/execute, and /confirm all share one checkpointer-bound graph.

Endpoints:
  GET  /mapi/ai/v1/status    — Is AI enabled? Widget checks this before rendering.
  POST /mapi/ai/v1/ask       — Process a natural language query.
  GET  /mapi/ai/v1/commands  — List available slash commands.
  POST /mapi/ai/v1/workflow  — Run a multi-step workflow.
  POST /mapi/ai/v1/execute   — Execute a named tool directly (rate-limited).
  POST /mapi/ai/v1/confirm   — Resume a HITL-paused destructive-tool invocation.
"""

import asyncio
import collections
import json
import logging
import os
import time
import uuid

from flask import Blueprint, current_app, jsonify, request
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from .agent.state import AgentState, WorkflowContext
from .agent.telemetry_drain import DrainContext, drain_audit_trail, hash_query
from .connections import AI_EXECUTE_ENABLED
from .rag import dashboard_field_hints
from .config.tools.translators import resolve_time_and_filters
from .field_mappings import (
    canonicalize_filters,
    ecs_filters_to_arkime_expression,
    ecs_filters_to_lucene_query,
    build_arkime_url,
    build_netbox_url,
    relative_time_to_arkime_date,
)

logger = logging.getLogger(__name__)

ai_bp = Blueprint("ai", __name__)

# Tools that /ask should EXECUTE inline (drive past the tool_executor
# interrupt and return their result set) rather than turn into a navigation
# URL. These are non-destructive, non-navigation retrieval tools whose value
# is the data they return. Keeping this an explicit allow-list means /ask's
# default "route then abandon at the interrupt" contract is unchanged for
# every other tool — only these opt into execution.
_EXECUTE_INLINE_TOOLS = frozenset({"grounding:search_dashboards"})

# Rate limiter for /execute — tracks calls per user per minute
_rate_limit_window = 60  # seconds
_rate_limit_max = int(os.environ.get("AI_EXECUTE_RATE_LIMIT", "30"))  # calls per window
_rate_limit_buckets: dict[str, list[float]] = collections.defaultdict(list)


def _check_rate_limit(user_id: str) -> bool:
    """Returns True if the request is within rate limits."""
    now = time.time()
    bucket = _rate_limit_buckets[user_id]
    # Prune old entries
    _rate_limit_buckets[user_id] = [t for t in bucket if now - t < _rate_limit_window]
    if len(_rate_limit_buckets[user_id]) >= _rate_limit_max:
        return False
    _rate_limit_buckets[user_id].append(now)
    return True

# Lazy-loaded MCP tool functions (avoids circular imports)
_initialized = False
_ask_fn = None
_workflow_fn = None
_explain_field_fn = None
_search_fields_fn = None
_command_catalog = None
_tool_manifest = None


def _ensure_init():
    """Lazy-load the MCP tool internals."""
    global _initialized, _ask_fn, _workflow_fn
    global _explain_field_fn, _search_fields_fn, _command_catalog, _tool_manifest
    if _initialized:
        return

    from .mcp.malcolm_server import (
        ask, workflow, explain_field, search_fields,
        _init as mcp_init,
    )
    from .config.commands import CommandCatalog
    from .config.tools import ToolManifest

    mcp_init()
    _ask_fn = ask
    _workflow_fn = workflow
    _explain_field_fn = explain_field
    _search_fields_fn = search_fields
    _command_catalog = CommandCatalog()
    _tool_manifest = ToolManifest()
    _initialized = True


def _run_async(coro):
    """Run an async function from sync Flask context."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result(timeout=120)
    else:
        return asyncio.run(coro)


def _telemetry_enabled() -> bool:
    """True iff the audit/telemetry enablement gate is on.

    Reuses the same ``AI_AUDIT_ENABLED`` env the ``/execute`` audit log
    already reads (``routes.py`` above), read at request time so ops/tests
    can flip it without a restart. There is no separate telemetry gate:
    the graph-end drain is the deferred half of the same audit write, so it
    rides the same switch (M3-I1-06).
    """
    return os.environ.get("AI_AUDIT_ENABLED", "false").lower() in ("true", "1", "yes")


def _last_trace_id(graph) -> str | None:
    """Read the invocation's ``traceId`` off the graph's bound tracing callback.

    ``_get_confirm_graph`` bakes a :class:`LangGraphSpanCallbackHandler`
    (M1-I2-05) into the compiled graph via ``.with_config({"callbacks": [...]})``.
    That handler holds ``last_trace_id`` — the hex id of the most recent
    invoke's spans — which is the join key into ``malcolm_ai_traces-*``. The
    drain's documented wiring recipe reads it off a local ``handler``; in this
    module the handler is not a local, it lives in the graph's bound
    RunnableConfig, so pull it back out of there. Duck-typed on the attribute
    (not the class) to avoid importing the OpenTelemetry-heavy ``tracing``
    module at route import time. Returns ``None`` when tracing is disabled or
    no such callback is installed — an unset join key is a null, never a guess.
    """
    config = getattr(graph, "config", None)
    if not isinstance(config, dict):
        return None
    for cb in config.get("callbacks") or []:
        trace_id = getattr(cb, "last_trace_id", None)
        if trace_id:
            return str(trace_id)
    return None


def _drain_telemetry(
    graph, audit_trail, *, surface: str, model_used: str = "", query: str = ""
) -> None:
    """Graph-end producer drain: project ``state.audit_trail`` into telemetry.

    This is the caller M3-I1-03's ``agent/telemetry_drain.py`` shipped without
    (issue M3-I1-06). It runs after a graph invoke, off the response's critical
    correctness path, and carries the invocation's ``traceId`` join key so the
    telemetry rows join back to ``malcolm_ai_traces-*``.

    ``query_hash`` (M3-I2-01)
    -------------------------

    The raw user ``query`` is hashed once here via
    :func:`~project.ai.agent.telemetry_drain.hash_query` (sha256 of the
    ``.strip().lower()``-normalized text) and threaded onto the ``DrainContext``
    so **every** row of this invocation carries the same digest — the PII-safe
    key the M3-I2-04 introspection tool dedups on ("seen this query before?").
    **The raw query text is never persisted**; only the hash lands. Callers with
    no natural-language query (``/execute``) pass none, and ``query_hash`` is a
    clean null for those rows rather than a hash of a synthetic string.

    ⚠️ Sensitive **param** values are redacted UPSTREAM — the ``AuditEntry``'s
    ``params`` are already scrubbed by ``middleware/audit.py:_redact_params``
    before they reach the drain, which does not (and must not) re-redact. That
    redactor is shallow by design, so a secret nested one level down is a known,
    disclosed hole (operator decision D2); see the drain's ``_params_redacted``
    docstring and the strict-``xfail`` pin in ``test_telemetry_drain.py``.

    Two hard contracts:

    * **Gated** by :func:`_telemetry_enabled` (``AI_AUDIT_ENABLED``) — off by
      default, so the default request path pays nothing and existing behaviour
      is unchanged (non-breaking).
    * **Never fails the request.** Telemetry describing a graph run must never
      be able to break the graph run. OQ-006 accepts telemetry degrading with
      the cluster for introspection *reads*; it does not license a failed index
      write 500-ing ``/ask``. Every exception here — including any raised by the
      drain itself, which is best-effort but is belt-and-braces wrapped anyway —
      is swallowed and logged, never propagated.
    """
    if not _telemetry_enabled():
        return
    try:
        entries = audit_trail or []
        if not entries:
            return
        ctx = DrainContext(
            model_id=model_used or None,
            surface=surface,
            trace_id=_last_trace_id(graph),
            query_hash=hash_query(query),
        )
        _run_async(drain_audit_trail(entries, ctx))
    except Exception:  # noqa: BLE001 — telemetry must never break the request
        logger.exception("telemetry drain failed at graph end; request unaffected")


@ai_bp.route("/status", methods=["GET"])
def status():
    """Check if AI features are enabled.

    The new ``ai_enabled`` field (audit §2.13.P) is sourced from the
    ``AI_ENABLED`` env var with a default of ``true`` — opt-out
    semantic so existing deployments keep working without
    configuration changes. The widget reads this and hides itself when
    ``AI_ENABLED=false`` is set on the API container. ``enabled`` is
    preserved as-is and indicates "the /status route is operational".
    """
    ai_enabled = os.environ.get("AI_ENABLED", "true").lower() in ("true", "1", "yes")
    from . import config
    try:
        cfg = config.load_config()
        return jsonify({
            "enabled": True,
            "ai_enabled": ai_enabled,
            "default_model": cfg.default_model,
            "safety_mode": cfg.safety_mode,
            "execute_enabled": AI_EXECUTE_ENABLED,
        })
    except Exception as e:
        logger.exception("AI status check failed")
        return jsonify({"enabled": False, "ai_enabled": ai_enabled, "error": str(e)})


_UNKNOWN_MESSAGES = {
    "off_topic": "That request isn't related to Malcolm network analysis. Try asking about traffic, sessions, alerts, or assets.",
    "unsafe": "Request blocked by safety check.",
    "no_tool": "Malcolm doesn't have a tool for that. Try asking about traffic, sessions, dashboards, or assets.",
}


@ai_bp.route("/ask", methods=["POST"])
def ask_route():
    """Process a natural language query via the compiled LangGraph.

    M3-I1-03 rewrite: invokes the shared ``_get_confirm_graph()`` singleton
    (same instance ``/confirm`` and ``/workflow`` use) so destructive-tool
    pauses can be resumed via ``/confirm`` against the returned ``thread_id``.

    Two mode axes:

    * **Request-level ``mode`` body field** (legacy axis (i)): selects the
      response envelope shape — ``navigate`` (default) | ``data`` |
      ``execute``. Preserved verbatim from the legacy handler.
    * **Safety-mode axis** (axis (ii)): ``single`` | ``two_step`` |
      ``disabled``. Independent of the body's ``mode``; sourced from the
      ``AI_DEFAULT_SAFETY_MODE`` env var (default ``single``) and passed
      into ``state.safety_mode`` so the graph's safety_gate router picks
      the right branch.

    Response shapes (per ``tests/_route_contracts.py``):

    * ``navigate`` (resolved)  -> ASK_NAVIGATE_RESOLVED_FIELDS
    * ``navigate`` (blocked / unknown) -> ASK_NAVIGATE_ERROR_FIELDS
    * ``data``                 -> ASK_DATA_FIELDS
    * ``execute``              -> ASK_EXECUTE_FIELDS

    Any branch may additionally carry ``thread_id`` + ``paused_at`` +
    ``pending`` when the graph paused at the destructive interrupt — the
    client is expected to call ``/confirm`` with the ``thread_id`` to
    approve/deny and resume.

    Request body:
        query: str — The user's natural language query
        mode: str — 'navigate' (default) | 'data' | 'execute'
        current_context: dict — UI context (surface, dashboard, filters, time)
    """
    _ensure_init()
    t0 = time.monotonic()

    data = request.get_json() or {}
    query = data.get("query", "").strip()
    mode = data.get("mode", "navigate")
    if not query:
        return jsonify({"error": "Empty query"}), 400
    if len(query) > 2000:
        return jsonify({"error": "Query too long (max 2000 chars)"}), 400

    ctx = data.get("current_context", {})
    command_hint = ""

    if query.startswith("/"):
        parts = query.split(None, 1)
        command_hint = parts[0]
        query = parts[1] if len(parts) > 1 else ""

    # Execute mode is gated by env regardless of the graph's runtime
    # state — preserve the legacy 403 behaviour to keep the
    # widget/MCP contract stable.
    if mode == "execute" and not AI_EXECUTE_ENABLED:
        return jsonify({
            "error": "Execute mode is disabled. Set AI_EXECUTE_ENABLED=true.",
        }), 403

    # Safety-mode axis (independent of body mode). Sourced from env so
    # operators can flip safety_mode globally without redeploying the
    # widget; per-request override via ``data.get("safety_mode")`` is
    # accepted for MCP/API consumers.
    safety_mode = data.get("safety_mode") or os.environ.get(
        "AI_DEFAULT_SAFETY_MODE", "single"
    )
    if safety_mode not in ("single", "two_step", "disabled"):
        safety_mode = "single"

    # Tier-1 retrieval hop: resolve the dashboards this query is about and
    # pull their real ECS field names into the context, so the routing prompt
    # can tell the model what it may filter on. Without this the model names
    # the field from memory and invents one — `mime_type` / `file type` /
    # `filetype` for `file.mime_type` across three runs (2026-07-30) — and an
    # unknown field returns zero documents with no error.
    #
    # Runs here rather than inside the graph because the safety nodes are
    # sync; this is the nearest point that already has an async escape hatch.
    # Best-effort by construction: `dashboard_field_hints` swallows every
    # retrieval failure and returns [], leaving the prompt exactly as before.
    if query:
        hints = _run_async(dashboard_field_hints(query))
        if hints:
            ctx = dict(ctx or {})
            ctx["field_hints"] = hints

    # Compose the initial AgentState. The HumanMessage carries the user
    # query (possibly with a slash-command hint preserved in
    # ``additional_kwargs`` so a future router can use it). UI context
    # rides on ``additional_kwargs`` too — out of scope for this issue
    # to wire into the graph but persisted so downstream nodes can grow
    # into it.
    initial_state = AgentState(
        messages=[
            HumanMessage(
                content=query,
                additional_kwargs={
                    "command_hint": command_hint,
                    "current_context": ctx,
                },
            )
        ],
        safety_mode=safety_mode,
    )

    thread_id = f"ask-{uuid.uuid4().hex[:12]}"
    config: dict = {
        "configurable": {
            "thread_id": thread_id,
            "safety_mode": safety_mode,
        }
    }

    graph = _get_confirm_graph()

    # Optional per-request model override: ``data.get("model")`` is a model
    # ID known to the catalog (e.g. ``ollama-llama-3_1-8b``). When present
    # and resolvable, it replaces ``configurable.models.default`` for this
    # invocation only; LangChain's per-key config merge takes the value
    # here over the graph-level default baked in ``_get_confirm_graph``.
    # When absent, the graph-level default wins.
    override_id = (data.get("model") or "").strip()
    if override_id:
        override_model = _resolve_override_model(override_id)
        if override_model is not None:
            config["configurable"]["models"] = {"default": override_model}
    try:
        # M4-I1-04: ``tool_executor`` is an async node, so the graph must be
        # driven with ``ainvoke``; bridged through ``_run_async`` because
        # Flask handlers are sync.
        _run_async(graph.ainvoke(initial_state, config=config))
    except Exception as e:
        logger.exception("/ask graph invocation failed")
        return jsonify({
            "error": str(e),
            "duration_ms": int((time.monotonic() - t0) * 1000),
        }), 500

    snapshot = graph.get_state(config)
    final_values = snapshot.values if snapshot else {}
    paused_at_executor = bool(snapshot and snapshot.next == ("tool_executor",))

    # Extract the most recent ToolSelection stash from messages — same
    # convention safety_single/safety_two_step push and tool_selector reads.
    selection_stash = _last_tool_selection(final_values.get("messages") or [])
    tool = str(selection_stash.get("tool", "")) if selection_stash else ""
    params = dict(selection_stash.get("params") or {}) if selection_stash else {}
    safe = bool(selection_stash.get("safe", True)) if selection_stash else True

    # Pull the model name (best effort) from the routing_attempts trail
    # or fall back to env default. Legacy /ask carried ``model_used`` so
    # MCP consumers could attribute the response to a model — keep that.
    model_used = ""
    for attempt in reversed(final_values.get("routing_attempts") or []):
        # The first attempt's model_id is the model that ultimately ran
        # (subsequent attempts are fallbacks). Walking newest-first lands
        # on the last attempt, which on a successful run is the same as
        # the only attempt; on a fallback run is the model that
        # succeeded — either is reasonable for ``model_used``.
        model_used = getattr(attempt, "model_id", "")
        if model_used:
            break

    # === Discovery tools: execute-inline, not navigate ===
    # /ask normally abandons at the static tool_executor interrupt and returns
    # a navigation URL without running any tool. The grounding discovery tool
    # is different: it has no URL to navigate to — its VALUE is the ranked
    # result set it returns — so for this (non-destructive) selection we drive
    # the graph PAST the interrupt to actually run it. Done BEFORE the drain
    # below, deliberately, so the grounding tool's audit row (which carries
    # tier_hit) is shipped in the SAME single drain as the routing rows — no
    # second drain, so no double-emit of the pre-interrupt rows. This is the
    # only runtime path that populates the telemetry introspection dashboard.
    discovery_data: dict | None = None
    if (
        tool in _EXECUTE_INLINE_TOOLS
        and paused_at_executor
        and final_values.get("pending_confirmation") is None
    ):
        try:
            async def _run_inline_tool(snap, max_resumes=4):
                while snap is not None and snap.next and max_resumes > 0:
                    await graph.ainvoke(None, config=config)
                    snap = graph.get_state(config)
                    max_resumes -= 1
                return snap

            snapshot = _run_async(_run_inline_tool(snapshot))
            final_values = snapshot.values if snapshot else final_values
            paused_at_executor = bool(snapshot and snapshot.next == ("tool_executor",))
            discovery_data = _last_tool_message_data(final_values.get("messages") or [])
        except Exception:
            logger.exception("/ask inline discovery execution failed for tool=%s", tool)
            discovery_data = None

    # M3-I1-06: drain the accumulated audit trail into malcolm_ai_telemetry-*.
    # Unconditional (not gated on the pause): /ask deliberately abandons the
    # thread at the static tool_executor interrupt, so this single invoke IS
    # the graph end for the router/safety/tool_selector rows it accumulated —
    # deferring to a resume that (for non-destructive /ask) never comes would
    # drop them. Gated + best-effort inside the helper; never fails the request.
    #
    # M3-I2-01: ``query`` here is the POST-slash-rewrite form (a leading
    # ``/command`` prefix was stripped at :265-268, so ``query`` is exactly the
    # HumanMessage content the graph processed). We hash THAT, not the original,
    # so ``query_hash`` keys on what the agent actually acted on and a bare
    # slash-command that rewrote to "" hashes to a clean null.
    _drain_telemetry(
        graph,
        final_values.get("audit_trail"),
        surface="ask",
        model_used=model_used,
        query=query,
    )

    # Pause envelope: present on every branch when the destructive
    # interrupt fired so the client can route to /confirm with thread_id.
    pause_envelope: dict | None = None
    if paused_at_executor:
        pending = final_values.get("pending_confirmation")
        if pending is not None:
            pause_envelope = {
                "thread_id": thread_id,
                "paused_at": "destructive_confirmation_required",
                "pending": _model_dump(pending),
            }

    duration_ms = int((time.monotonic() - t0) * 1000)

    # === Data mode: raw tool selection envelope ===
    if mode == "data":
        # Status mirrors the legacy mapping: blocked from safety, error
        # if no tool was selected, resolved otherwise.
        if not safe:
            status = "blocked"
        elif not tool or tool == "unknown":
            status = "error"
        else:
            status = "resolved"
        envelope: dict = {
            "status": status,
            "tool": tool,
            "params": params,
            "model_used": model_used,
            "artifacts": _artifacts_from_state(final_values),
            "duration_ms": duration_ms,
        }
        if pause_envelope:
            envelope.update(pause_envelope)
        return jsonify(envelope)

    # === Execute mode: dispatch through graph + return tool data ===
    if mode == "execute":
        if paused_at_executor:
            # Destructive selection — the graph paused before the
            # executor could run. Return the pause envelope so the
            # client can /confirm to actually execute.
            return jsonify({
                "status": "pending_confirmation",
                "tool": tool,
                "params": params,
                "data": {},
                "model_used": model_used,
                "duration_ms": duration_ms,
                **pause_envelope,
            } if pause_envelope else {
                "status": "pending_confirmation",
                "tool": tool,
                "params": params,
                "data": {},
                "model_used": model_used,
                "duration_ms": duration_ms,
            })
        tool_data = _last_tool_message_data(final_values.get("messages") or [])
        return jsonify({
            "status": "ok" if "error" not in tool_data else "error",
            "tool": tool,
            "params": params,
            "data": tool_data,
            "model_used": model_used,
            "duration_ms": duration_ms,
        })

    # === Discovery mode: inline results from an executed grounding tool ===
    # The tool already ran (above), so return its ranked dashboards for the
    # widget to render as links — no navigation, no pause.
    if discovery_data is not None:
        dashboards = (
            discovery_data.get("dashboards", [])
            if isinstance(discovery_data, dict) else []
        )
        results = [
            {
                "title": d.get("title", "(untitled dashboard)"),
                "url": f"/dashboards/app/dashboards#/view/{d['uuid']}",
                "rationale": d.get("rationale") or d.get("text") or "",
            }
            for d in dashboards
            if isinstance(d, dict) and d.get("uuid")
        ]
        n = len(results)
        return jsonify({
            "status": "ok" if "error" not in discovery_data else "error",
            "intent": tool,
            "results": results,
            "auto_navigate": False,
            "message": (
                f"Found {n} dashboard{'s' if n != 1 else ''} matching your topic."
                if n else "No matching dashboards found."
            ),
            "duration_ms": duration_ms,
        })

    # === Navigate mode (default): URL + action for the widget ===
    if safe and tool and tool != "unknown":
        nav_params = dict(params)
        if ctx.get("dashboard_id"):
            nav_params["_dashboard_id"] = ctx["dashboard_id"]
        action = _build_action(tool, nav_params)
        if action:
            envelope = {
                "status": "resolved",
                "intent": tool,
                "actions": [action],
                "auto_navigate": True,
                "message": action.get("description", f"Opening {tool}"),
                "duration_ms": duration_ms,
            }
            if pause_envelope:
                envelope.update(pause_envelope)
                # Auto-navigate must be false when a pause requires
                # operator action before any URL becomes meaningful.
                envelope["auto_navigate"] = False
            return jsonify(envelope)

    # Blocked / unknown branch
    if not safe:
        msg = _UNKNOWN_MESSAGES["unsafe"]
    elif tool == "unknown" or not tool:
        msg = _UNKNOWN_MESSAGES["off_topic"]
    else:
        msg = _UNKNOWN_MESSAGES["no_tool"]

    envelope = {
        "status": "error",
        "intent": tool or "unknown",
        "message": msg,
        "auto_navigate": False,
        "duration_ms": duration_ms,
    }
    if pause_envelope:
        envelope.update(pause_envelope)
    return jsonify(envelope)


def _last_tool_selection(messages: list) -> dict | None:
    """Walk ``messages`` newest-first for an AIMessage carrying a
    ``tool_selection`` stash on ``additional_kwargs``.

    Mirrors :func:`project.ai.agent.graph._read_tool_selection_stash` but
    operates on the post-invoke ``snapshot.values["messages"]`` list (the
    pydantic-dumped form may carry messages as dicts depending on the
    checkpointer's round-trip; handle both).
    """
    for msg in reversed(messages):
        # AIMessage instance
        if isinstance(msg, AIMessage):
            kwargs = getattr(msg, "additional_kwargs", None) or {}
            if isinstance(kwargs, dict) and "tool_selection" in kwargs:
                stash = kwargs["tool_selection"]
                if isinstance(stash, dict):
                    return stash
        # Dict-form (checkpointer round-trip)
        elif isinstance(msg, dict):
            if msg.get("type") == "ai" or msg.get("type") == "AIMessage":
                kwargs = msg.get("additional_kwargs") or {}
                stash = kwargs.get("tool_selection") if isinstance(kwargs, dict) else None
                if isinstance(stash, dict):
                    return stash
    return None


def _last_tool_message_data(messages: list) -> dict:
    """Return the most recent ToolMessage's content decoded as a dict.

    Used by ``/ask`` ``mode=execute`` and ``/workflow`` to surface the
    underlying tool output. ToolMessage.content is typically a string —
    audited tools serialize their result via ``json.dumps`` so we try
    ``json.loads`` and fall back to wrapping the raw content.
    """
    import json
    for msg in reversed(messages):
        if isinstance(msg, ToolMessage):
            content = msg.content
        elif isinstance(msg, dict) and msg.get("type") in ("tool", "ToolMessage"):
            content = msg.get("content", "")
        else:
            continue
        if isinstance(content, dict):
            return content
        if isinstance(content, str):
            try:
                decoded = json.loads(content)
            except (TypeError, ValueError):
                return {"output": content}
            if isinstance(decoded, dict):
                return decoded
            return {"output": decoded}
        return {"output": str(content)}
    return {}


def _model_dump(obj) -> dict:
    """JSON-safe dict view of a pydantic model or pass-through dict."""
    if obj is None:
        return {}
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if isinstance(obj, dict):
        return obj
    return {"value": str(obj)}


def _artifacts_from_state(values: dict) -> dict | None:
    """Best-effort artifact map drawn from ``state.investigation.artifacts``.

    The legacy ``mode=data`` response carried ``artifacts`` populated from
    the MCP ``ask`` tool's ``extract_artifacts`` step. In the graph the
    equivalent surface is the ``InvestigationDelta.artifacts`` dict — when
    populated by upstream extractors it surfaces here unchanged.
    Returns ``None`` when no artifacts have accumulated yet (matches the
    legacy semantics where ``artifacts`` was ``None`` on empty extractions).
    """
    investigation = values.get("investigation")
    if investigation is None:
        return None
    artifacts = (
        investigation.artifacts
        if hasattr(investigation, "artifacts")
        else (investigation.get("artifacts") if isinstance(investigation, dict) else None)
    )
    if not artifacts:
        return None
    return dict(artifacts)


@ai_bp.route("/commands", methods=["GET"])
def commands():
    """Return available slash commands."""
    _ensure_init()
    return jsonify({
        "commands": _command_catalog.slash_commands(),
    })


@ai_bp.route("/workflow", methods=["POST"])
def workflow_route():
    """Run a multi-step investigation workflow via the compiled graph.

    M3-I1-03 rewrite: drives the same ``_get_confirm_graph()`` singleton
    ``/ask`` and ``/confirm`` use. The graph's ``workflow_ctx`` branch
    runs the multi-step planner; the static
    ``interrupt_before=["tool_executor"]`` pauses on destructive
    selections mid-workflow. The caller resumes via ``/confirm`` using
    the returned ``thread_id``.

    Returns:
        * Synchronous completion: the legacy ``AgentResult``-shaped
          envelope (success / total_steps / steps / answer / etc.)
          synthesized from ``state.investigation`` + ``state.audit_trail``
          so the contract from ``c639e740`` holds.
        * Destructive pause: ``{thread_id, paused_at, pending}`` —
          shape captured in
          ``tests/_route_contracts.WORKFLOW_PAUSED_FIELDS``.

    Request body:
        query: str — Natural language description
        workflow_id: str — Optional workflow ID
    """
    _ensure_init()
    t0 = time.monotonic()

    data = request.get_json() or {}
    query = data.get("query", "").strip()
    workflow_id = data.get("workflow_id", "")
    if not query:
        return jsonify({"error": "Empty query"}), 400

    # Resolve the workflow YAML — same registry-lookup the legacy
    # ``_workflow_fn`` used. We keep the registry resolution here
    # because the LangGraph topology consumes the resolved step list as
    # the ``WorkflowContext.steps`` payload; the graph nodes do not
    # re-run the keyword-trigger match themselves.
    try:
        wf, user_params = _resolve_workflow(query, workflow_id)
    except _WorkflowResolutionError as exc:
        return jsonify({
            "error": str(exc),
            "available": exc.available,
        }), 400

    safety_mode = data.get("safety_mode") or os.environ.get(
        "AI_DEFAULT_SAFETY_MODE", "single"
    )
    if safety_mode not in ("single", "two_step", "disabled"):
        safety_mode = "single"

    initial_state = AgentState(
        messages=[HumanMessage(content=query)],
        workflow_ctx=WorkflowContext(
            workflow_name=wf.id,
            step_idx=0,
            steps=wf.get_steps(user_params),
            prev_results={},
        ),
        safety_mode=safety_mode,
    )

    thread_id = f"workflow-{uuid.uuid4().hex[:12]}"
    config = {
        "configurable": {
            "thread_id": thread_id,
            "safety_mode": safety_mode,
        }
    }

    graph = _get_confirm_graph()
    try:
        # M4-I1-04: async ``tool_executor`` node — drive with ainvoke.
        _run_async(graph.ainvoke(initial_state, config=config))
    except Exception as e:
        logger.exception("/workflow graph invocation failed")
        return jsonify({
            "error": str(e),
            "duration_ms": int((time.monotonic() - t0) * 1000),
        }), 500

    snapshot = graph.get_state(config)
    final_values = snapshot.values if snapshot else {}
    paused_at_executor = bool(snapshot and snapshot.next == ("tool_executor",))

    if paused_at_executor:
        pending = final_values.get("pending_confirmation")
        return jsonify({
            "thread_id": thread_id,
            "paused_at": "destructive_confirmation_required",
            "pending": _model_dump(pending),
        })

    # Synchronous completion: synthesise the AgentResult-shaped envelope
    # from the graph's accumulated state so the legacy ``/workflow``
    # contract (WORKFLOW_FIELDS in tests/_route_contracts.py) holds.
    audit_trail = final_values.get("audit_trail") or []
    investigation = final_values.get("investigation")
    steps_records = _steps_from_audit(audit_trail)
    investigation_dump = _model_dump(investigation) if investigation else {}

    # ``success`` is True iff every recorded tool_executor entry resolved
    # to ``outcome=success``. The wrapper's audit row carries this on
    # ``result_summary`` as a JSON-encoded payload; the executor's
    # skip rows carry ``outcome=skipped`` — both are treated as
    # non-success for the legacy contract.
    success = _audit_success(audit_trail)

    model_used = ""
    for attempt in reversed(final_values.get("routing_attempts") or []):
        model_used = getattr(attempt, "model_id", "")
        if model_used:
            break

    # M3-I1-06: graph-end drain on the synchronous-completion path. The
    # destructive-pause branch returned above and hands its thread off to
    # /confirm (which does not re-drain — see the module note) so a thread is
    # drained exactly once.
    # M3-I2-01: ``query`` is the workflow's natural-language description
    # (no slash rewrite on this surface); hash it for query_hash dedup.
    _drain_telemetry(
        graph, audit_trail, surface="workflow", model_used=model_used, query=query
    )

    return jsonify({
        "success": success,
        "answer": (investigation_dump.get("summary") or "") if isinstance(investigation_dump, dict) else "",
        "steps": steps_records,
        "urls": (investigation_dump.get("artifacts") or {}).get("urls", {}) if isinstance(investigation_dump, dict) else {},
        "data": investigation_dump,
        "error": "" if success else "one or more steps did not complete successfully",
        "model_used": model_used,
        "total_steps": len(steps_records),
        "thread_id": thread_id,
    })


# ---------------------------------------------------------------------------
# /workflow helpers (M3-I1-03)
# ---------------------------------------------------------------------------


class _WorkflowResolutionError(Exception):
    """Raised when no workflow matches the query / workflow_id."""

    def __init__(self, message: str, available: list[dict] | None = None):
        super().__init__(message)
        self.available = available or []


def _resolve_workflow(query: str, workflow_id: str):
    """Resolve a workflow from the registry + extract user params.

    Mirrors the legacy ``mcp.malcolm_server.workflow`` resolution step
    so the new graph-driven ``/workflow`` route preserves the body
    contract (query + workflow_id) and the available-workflows error
    surface from SHA c639e740.
    """
    from .agent.workflows import WorkflowRegistry
    from .enrichment import extract as extract_artifacts

    registry = WorkflowRegistry()
    if workflow_id:
        wf = registry.get(workflow_id)
    else:
        wf = registry.match(query)
    if wf is None:
        raise _WorkflowResolutionError(
            f"No workflow matched: {query}",
            available=registry.list_workflows(),
        )

    artifacts = extract_artifacts(query)
    user_params: dict = {}
    if artifacts.ips:
        user_params["ip"] = artifacts.ips[0]
        user_params["query_filter"] = f"source.ip:{artifacts.ips[0]}"

    return wf, user_params


def _steps_from_audit(audit_trail: list) -> list[dict]:
    """Project ``audit_trail`` into the legacy StepRecord-shape list.

    Each ``tool_executor`` AuditEntry becomes one step row: ``{step,
    tool, params, reasoning, result_summary, result_data, error}`` —
    same shape ``project.ai.agent.models.StepRecord`` carried. We pull
    ``tool`` + ``params`` from the entry's params and surface the
    ``result_summary`` JSON unchanged for clients that introspect it.
    """
    import json
    out: list[dict] = []
    step_num = 0
    for entry in audit_trail:
        tool_name = getattr(entry, "tool_name", "") or (
            entry.get("tool_name", "") if isinstance(entry, dict) else ""
        )
        # Only tool_executor + wrapped-tool entries are "steps" in the
        # legacy sense; tool_selector/safety_gate/router stubs are not
        # steps the operator cares about.
        is_step = tool_name == "tool_executor" or ":" in tool_name
        if not is_step:
            continue
        step_num += 1
        params = (
            getattr(entry, "params", None)
            if not isinstance(entry, dict)
            else entry.get("params")
        ) or {}
        result_summary = (
            getattr(entry, "result_summary", "")
            if not isinstance(entry, dict)
            else entry.get("result_summary", "")
        )
        # Try to decode the JSON-encoded result_summary so result_data
        # can carry the structured outcome dict; fall back to {}.
        result_data: dict = {}
        if isinstance(result_summary, str) and result_summary:
            try:
                decoded = json.loads(result_summary)
                if isinstance(decoded, dict):
                    result_data = decoded
            except (TypeError, ValueError):
                pass
        out.append({
            "step": step_num,
            "tool": tool_name if tool_name != "tool_executor" else str(params.get("tool", "")),
            "params": dict(params),
            "reasoning": "",
            "result_summary": result_summary if isinstance(result_summary, str) else str(result_summary),
            "result_data": result_data,
            "error": result_data.get("reason", "") if result_data.get("outcome") == "skipped" else "",
        })
    return out


def _audit_success(audit_trail: list) -> bool:
    """Return True iff every step's outcome decodes to ``success``.

    A workflow that never dispatched a real tool (e.g. all
    ``tool_executor`` rows were ``outcome=skipped``) is considered
    non-success — matches the legacy contract where a workflow that
    failed to produce any tool output had ``success=False``.
    """
    import json
    saw_step = False
    for entry in audit_trail:
        tool_name = getattr(entry, "tool_name", "") or (
            entry.get("tool_name", "") if isinstance(entry, dict) else ""
        )
        if tool_name != "tool_executor" and ":" not in tool_name:
            continue
        saw_step = True
        result_summary = (
            getattr(entry, "result_summary", "")
            if not isinstance(entry, dict)
            else entry.get("result_summary", "")
        )
        if not isinstance(result_summary, str):
            continue
        try:
            decoded = json.loads(result_summary)
        except (TypeError, ValueError):
            continue
        if not isinstance(decoded, dict):
            continue
        if decoded.get("outcome") not in ("success", None):
            return False
    return saw_step


@ai_bp.route("/execute", methods=["POST"])
def execute_route():
    """Execute a tool directly via the compiled LangGraph and return the results.

    Disabled by default. Set AI_EXECUTE_ENABLED=true to enable.
    Rate-limited per user (AI_EXECUTE_RATE_LIMIT, default 30/min).
    All calls audit-logged.

    Request body:
        tool: str — Tool name (e.g. 'opensearch:search', 'arkime:list_sessions')
        params: dict — Tool parameters

    Migration notes (M3-I1-04)
    --------------------------
    /execute now drives the compile_graph() singleton shared with
    /confirm (and /ask + /workflow). The route pre-stashes a
    ``ToolSelection`` onto the initial AgentState's first AIMessage
    (``additional_kwargs["tool_selection"]``) so the safety_gate's
    LLM call is bypassed and the graph proceeds directly from
    safety_disabled → tool_selector → tool_executor. This matches the
    legacy /execute semantic of "user named the tool; just run it" —
    no LLM-driven tool selection happens for this endpoint.

    Response shape
    --------------
    The legacy shape ``{"tool", "status", "data"}`` is preserved on the
    success path. The destructive-tool HITL pause is a NEW path
    (legacy /execute had no HITL semantics) and returns a SUPERSET
    response carrying ``status="paused"`` + ``thread_id`` + ``pending``
    + ``paused_at`` so the operator UI can drive the existing /confirm
    flow.
    """
    # Gate: disabled by default. Read AT REQUEST TIME so tests + ops can
    # flip without a restart. The connections.AI_EXECUTE_ENABLED constant
    # remains the import-time fallback for other call-sites that rely on
    # it; here we prefer the env var so monkeypatch.setenv works.
    execute_enabled = os.environ.get(
        "AI_EXECUTE_ENABLED", "true" if AI_EXECUTE_ENABLED else "false"
    ).lower() in ("true", "1", "yes", "on")
    if not execute_enabled:
        return jsonify({"error": "Tool execution endpoint is disabled. Set AI_EXECUTE_ENABLED=true to enable."}), 403

    _ensure_init()

    # Rate limit by authenticated user
    user_id = request.authorization.username if request.authorization else "anonymous"
    if not _check_rate_limit(user_id):
        logger.warning("Rate limit exceeded for user %s on /execute", user_id)
        return jsonify({"error": "Rate limit exceeded. Try again later."}), 429

    data = request.get_json() or {}
    tool = data.get("tool", "").strip()
    params = data.get("params", {})

    if not tool:
        return jsonify({"error": "Missing 'tool' field"}), 400

    # Fast-path 400 for a typo'd tool name. The graph's _tool_executor
    # would graceful-no-op on an unknown tool, but failing fast is more
    # user-friendly and preserves the legacy /execute error shape.
    from .agent.tools_registry import build_all_tools
    try:
        known_names = {t.name for t in build_all_tools()}
    except Exception:  # noqa: BLE001 — registry build is best-effort here
        logger.exception("build_all_tools() failed during /execute fast-path validation")
        known_names = set()
    if known_names and tool not in known_names:
        return jsonify({
            "error": f"Unknown tool: {tool}",
            "available": sorted(known_names),
        }), 400

    # Audit log
    if os.environ.get("AI_AUDIT_ENABLED", "false").lower() in ("true", "1", "yes"):
        from .audit import AuditLogger
        audit = AuditLogger(enabled=True)
        _run_async(audit.log("execute", user=user_id, tool=tool, params=params))

    # Build the initial state with a pre-stashed ToolSelection so the
    # graph bypasses the safety-gate LLM call (safety_mode="disabled"
    # routes to safety_disabled, which is a bypass; _tool_selector then
    # reads the stash and dispatches via _tool_executor).
    from .agent.state import AgentState

    thread_id = f"execute-{uuid.uuid4().hex[:12]}"
    initial = AgentState(
        messages=[
            HumanMessage(content=f"Execute tool {tool!r} with the given parameters."),
            AIMessage(
                content="",
                additional_kwargs={
                    "tool_selection": {"safe": True, "tool": tool, "params": params},
                },
            ),
        ],
        safety_mode="disabled",
    )

    graph = _get_confirm_graph()
    config = {"configurable": {"thread_id": thread_id}}

    try:
        # M4-I1-04: async ``tool_executor`` node — drive with ainvoke.
        _run_async(graph.ainvoke(initial, config=config))
    except Exception as e:
        logger.exception("/execute graph invocation failed for tool=%s", tool)
        return jsonify({"error": str(e)}), 500

    # The graph has a static ``interrupt_before=["tool_executor"]`` so
    # EVERY first invoke pauses before tool_executor. We branch on
    # whether ``pending_confirmation`` was set by ``_tool_selector``:
    #
    # * Set: destructive tool — surface the HITL envelope and let the
    #   operator UI drive /confirm.
    # * Unset: non-destructive — auto-resume past the interrupt with a
    #   no-op invoke (mirrors the workflow-pause pattern in
    #   test_investigation_export._run_workflow_to_termination).
    snapshot = graph.get_state(config)
    pending = (
        snapshot.values.get("pending_confirmation") if snapshot is not None else None
    )
    if pending is not None:
        # Destructive: HITL pause path.
        pending_dump = (
            pending.model_dump(mode="json")
            if hasattr(pending, "model_dump")
            else pending
        )
        return jsonify({
            "tool": tool,
            "status": "paused",
            "paused_at": "destructive_confirmation_required",
            "thread_id": thread_id,
            "pending": pending_dump,
        })

    # Non-destructive: drive the graph past the static interrupt to
    # tool_executor → … → END. A handful of safety loops here (the
    # graph could in principle re-interrupt — only one interrupt point
    # exists today, but keep the loop bounded so a future graph
    # extension can't hang the request).
    try:
        # M4-I1-04: the loop drives the async ``tool_executor`` node, so the
        # WHOLE loop runs inside one coroutine. A ``_run_async`` call per
        # iteration would spin up and tear down an event loop each pass;
        # ``graph.get_state`` is sync and is fine to call from inside it.
        async def _resume_past_interrupt(snap, max_resumes=4):
            while snap is not None and snap.next and max_resumes > 0:
                await graph.ainvoke(None, config=config)
                snap = graph.get_state(config)
                max_resumes -= 1
            return snap

        snapshot = _run_async(_resume_past_interrupt(snapshot))
    except Exception as e:
        logger.exception("/execute resume-past-interrupt failed for tool=%s", tool)
        return jsonify({"error": str(e)}), 500

    # Success path: pull the last ToolMessage off state.messages and
    # decode its content into the ``data`` field.
    messages = snapshot.values.get("messages", []) if snapshot is not None else []
    last_tool_msg = next(
        (m for m in reversed(messages) if isinstance(m, ToolMessage)),
        None,
    )
    if last_tool_msg is None:
        return jsonify({
            "tool": tool,
            "status": "error",
            "data": {"error": "graph completed without emitting a ToolMessage"},
        }), 500

    raw = last_tool_msg.content
    tool_data: object
    if isinstance(raw, str):
        # Tools may emit either a JSON string or a human-readable string;
        # try JSON first and fall back to the raw string.
        try:
            tool_data = json.loads(raw)
        except (ValueError, TypeError):
            tool_data = raw
    else:
        tool_data = raw

    # M3-I1-06: graph-end drain on the /execute completion path (the resume
    # loop above drove the graph past the static interrupt to termination). The
    # destructive-pause branch returned earlier and defers to /confirm.
    # M3-I2-01: no ``query=`` — /execute names a tool + params directly and has
    # NO natural-language query (its HumanMessage is a synthetic "Execute tool
    # ..." string). Hashing that synthetic string would be a meaningless dedup
    # key, so query_hash is a clean null for /execute rows.
    _drain_telemetry(
        graph,
        snapshot.values.get("audit_trail") if snapshot is not None else None,
        surface="execute",
    )

    is_error = isinstance(tool_data, dict) and "error" in tool_data
    return jsonify({
        "tool": tool,
        "status": "error" if is_error else "ok",
        "data": tool_data,
    })


# ---------------------------------------------------------------------------
# HITL confirm endpoint (M2-I2-03)
#
# Module-level handle for the compiled LangGraph + its checkpointer-bound
# saver. Lazily built on first use in production; tests inject a graph
# compiled against ``MemorySaver`` via :func:`_set_confirm_graph_for_tests`
# so the suite is hermetic. Lifecycle mirrors ``_ensure_init`` above —
# import-time-safe, first-call-builds.
# ---------------------------------------------------------------------------

_confirm_graph = None  # CompiledStateGraph | None
_model_lookup = None  # Callable[[str], BaseChatModel | None] | None


def _get_model_lookup():
    """Return the process-wide catalog-backed ``model_lookup`` callable.

    Built lazily on first use so importing :mod:`project.ai.routes` in
    test contexts that never resolve a model doesn't load the YAML
    catalog. The lookup is shared between ``_get_confirm_graph`` (for
    the graph-level ``configurable.model_lookup`` + default-model
    resolution) and ``_resolve_override_model`` (per-request override
    path) so the catalog loads once per process.
    """
    global _model_lookup
    if _model_lookup is None:
        from .config.models.catalog import ModelCatalog
        from .config.models.factory import build_model_lookup

        _model_lookup = build_model_lookup(ModelCatalog())
    return _model_lookup


def _resolve_override_model(model_id: str):
    """Resolve a per-request model-ID override to a ``BaseChatModel``.

    Returns ``None`` when the ID is unknown, the card is unavailable, or
    construction fails — the caller leaves the graph-level default in
    place, which is the safe behaviour.
    """
    return _get_model_lookup()(model_id)


def _set_confirm_graph_for_tests(graph) -> None:
    """Inject a pre-compiled graph for tests; ``None`` clears.

    Tests build a ``compile_graph(MemorySaver())`` and pass it here before
    exercising ``/confirm``. The production code path (the lazy builder
    below) is never hit under the test client.
    """
    global _confirm_graph
    _confirm_graph = graph


def _get_confirm_graph():
    """Return the compiled graph used by ``/confirm``.

    In tests this is set by :func:`_set_confirm_graph_for_tests`. In
    production this lazily builds a graph against ``OpenSearchSaver`` —
    the OpenSearch client is sourced from the same bootstrap path the
    rest of the API uses; see ``agent/checkpoint/bootstrap.py``. The lazy
    builder is deliberately small: a follow-up M3-P6 issue will replace
    the legacy ``/intent`` and ``/workflow`` handlers with the same
    graph instance, at which point this singleton becomes shared.

    The compiled graph is wrapped in ``.with_config({"callbacks": [...]})``
    to install the :class:`LangGraphSpanCallbackHandler` (M1-I2-05) on
    every invocation. The callback is gated by the
    ``MALCOLM_AI_TRACING_DISABLED`` env var convention (same as
    :func:`init_tracer`): unset/empty/false ⇒ tracing on; ``=true`` ⇒
    skip attaching the callback entirely (zero exporter traffic).
    Surfaced by M2 Phase 3(c) deferred verification: the callback
    existed but was never installed into the api runtime's invoke
    config, so ``malcolm_ai_traces-*`` was empty system-wide.
    """
    if _confirm_graph is not None:
        return _confirm_graph
    # Production path: import lazily so the module is import-safe in
    # test envs that skip OpenSearch wiring.
    from .agent.checkpoint import OpenSearchSaver
    from .agent.checkpoint.bootstrap import _build_client
    from .agent.graph import compile_graph

    client, _url = _build_client()
    saver = OpenSearchSaver(client, index_prefix=os.environ.get(
        "AI_CHECKPOINT_INDEX_PREFIX", "malcolm_ai_checkpoints"
    ))
    graph = compile_graph(saver)

    # Resolve the env-default chat model + a catalog-backed model_lookup
    # callable, and bake them into the graph's RunnableConfig so every
    # route inherits a usable ``configurable.models.default`` without
    # threading the catalog through each handler. Per-request overrides
    # at the route layer take precedence via LangChain's per-key config
    # merge. ``AI_DEFAULT_MODEL`` unset / unavailable card: log + leave
    # ``models.default`` absent so the legacy "no model configured"
    # fallback surface remains observable rather than crashing startup.
    model_lookup = _get_model_lookup()
    default_model_id = os.environ.get("AI_DEFAULT_MODEL", "").strip()
    default_model = None
    if default_model_id:
        default_model = model_lookup(default_model_id)
        if default_model is None:
            logger.warning(
                "_get_confirm_graph: AI_DEFAULT_MODEL=%r unresolvable "
                "(unknown ID, unavailable card, or construction error); "
                "leaving configurable.models.default unset",
                default_model_id,
            )

    graph_config: dict = {
        "configurable": {
            "models": {"router": None, "default": default_model},
            "model_lookup": model_lookup,
        }
    }

    tracing_disabled = os.environ.get(
        "MALCOLM_AI_TRACING_DISABLED", ""
    ).lower() == "true"
    if not tracing_disabled:
        # ``make_tracing_callback`` is the canonical M1-I2-05 entrypoint:
        # it idempotently bootstraps the global TracerProvider (which in
        # turn registers the OpenSearch ``_bulk`` primary exporter, and
        # the optional Langfuse secondary when its env vars are set) and
        # returns a ready-to-use ``LangGraphSpanCallbackHandler``.
        # ``.with_config`` baked the callback into the compiled graph's
        # default RunnableConfig so every ``graph.ainvoke(...)`` call
        # picks it up without the route having to thread it through.
        from .agent.tracing import make_tracing_callback

        graph_config["callbacks"] = [make_tracing_callback()]

    graph = graph.with_config(graph_config)
    return graph


@ai_bp.route("/confirm", methods=["POST"])
def confirm_route():
    """Resume a destructive-tool invocation paused at the HITL interrupt.

    Request body (JSON)::

        {
            "thread_id": "<paused-graph thread id>",
            "approve": true | false,
            "modifications": {"<param>": "<new value>", ...}  # optional
        }

    Behavior:

    * Loads the paused checkpoint via the configured checkpointer
      (``OpenSearchSaver.get_tuple`` in production, ``MemorySaver`` in
      tests). If ``state.pending_confirmation`` is ``None`` — i.e. there
      is no pending HITL interrupt for this thread — returns HTTP 409
      with ``{"error": "already_resolved", "thread_id": ...}``. This
      surfaces the documented race condition where a second operator
      submits a conflicting decision after the first has already
      resumed: behavior is correct (the second resolve is a no-op) but
      the UI must render "already resolved" rather than failing opaquely.
    * If ``modifications`` is non-empty, amends
      ``state.pending_confirmation.params`` with the dict (shallow
      merge — modification keys override existing keys) BEFORE the
      resume so the amended params land in the post-resume state and
      are visible to the ``tool_executor`` node (``agent/graph.py:321``).
    * Calls ``graph.ainvoke(Command(resume=approve, update={...}),
      config={"configurable": {"thread_id": ...}})`` to resume, bridged
      through :func:`_run_async` (M4-I1-04 converted every graph-driving
      callsite off the sync ``graph.invoke``, because all 19 ``@tool``s
      in ``agent/tools.py`` are ``async def``).
    * Appends an :class:`AuditEntry` to ``state.audit_trail`` recording
      the operator decision **regardless** of approve/deny — denied
      destructive actions must remain traceable for incident response
      (proposal P4.2 anchor).
    * Returns 200 with the resumed graph's final state envelope.

    The checkpointer's ``put`` carries ``refresh: "wait_for"`` so the
    operator UI's next poll sees the post-resume state immediately
    (R-checkpointer-eventual-consistency mitigation; wired in the saver
    itself, not here).
    """
    data = request.get_json() or {}
    thread_id = data.get("thread_id", "").strip()
    if not thread_id:
        return jsonify({"error": "Missing 'thread_id' field"}), 400
    if "approve" not in data:
        return jsonify({"error": "Missing 'approve' field"}), 400
    approve = bool(data["approve"])
    modifications = data.get("modifications") or {}
    if modifications and not isinstance(modifications, dict):
        return jsonify({"error": "'modifications' must be a dict"}), 400

    user_id = request.authorization.username if request.authorization else "unknown"

    # Local imports keep the module importable in envs without
    # langgraph (e.g. when the AI blueprint is registered with
    # try/except in project/__init__.py and we still want /status etc.).
    from langgraph.types import Command
    from .agent.state import AuditEntry, PendingConfirmation

    graph = _get_confirm_graph()
    config = {"configurable": {"thread_id": thread_id}}

    # Load the paused checkpoint to validate the interrupt is real.
    # ``graph.get_state(config)`` delegates to the bound checkpointer's
    # ``get_tuple`` (production: OpenSearchSaver; tests: MemorySaver).
    snapshot = graph.get_state(config)
    pending_raw = snapshot.values.get("pending_confirmation") if snapshot else None
    if pending_raw is None:
        return jsonify({
            "error": "already_resolved",
            "thread_id": thread_id,
        }), 409

    # Normalise to a PendingConfirmation (snapshot.values may carry the
    # Pydantic instance directly under MemorySaver or the dict form when
    # the saver round-tripped through JSON; either is fine).
    if isinstance(pending_raw, PendingConfirmation):
        pending = pending_raw
    else:
        pending = PendingConfirmation(**pending_raw)

    # Amend params with the operator's modifications (shallow merge —
    # mod keys win over existing keys). The amended params are stored
    # on the audit entry below; pending_confirmation itself is cleared
    # on the resume (see the Command(update=...) call below) so the
    # 409 already_resolved race-condition path can fire on a follow-up
    # /confirm call against the same thread_id.
    amended_params = dict(pending.params)
    amended_params.update(modifications)

    # Build the operator-decision audit entry. Always emitted — denied
    # actions must remain traceable per the proposal's audit-trail
    # gap-closure requirement.
    audit_entry = AuditEntry(
        tool_name="confirm_endpoint",
        params={
            "approve": approve,
            "modifications": dict(modifications) if modifications else {},
            "amended_params": amended_params,
            "target_tool": pending.tool,
        },
        result_summary=f"operator={user_id} approve={approve} tool={pending.tool}",
        thread_id=thread_id,
        user_decision_for_destructive_tools="approved" if approve else "denied",
    )

    # Resume the graph. ``update`` deposits the audit entry (via the
    # _audit_reducer's list-append) and CLEARS pending_confirmation so
    # the documented "already_resolved" race-condition path can fire on
    # a subsequent /confirm call against the same thread_id. The
    # amended params are not lost: the AuditEntry just built records
    # ``params["amended_params"]``, which is the canonical record of
    # what the operator chose. Re-stamping pending_confirmation with
    # amended_pending (the pre-fix behaviour) made the 409 path
    # unreachable in production — surfaced by M2 Phase 3(b)
    # deferred verification.
    #
    # The static interrupt_before=["tool_executor"] (M1-I2-04) means
    # the resume picks up at tool_executor on next step.
    try:
        # M4-I1-04: async ``tool_executor`` node — drive with ainvoke. This
        # is the HITL approve/deny surface: the resume carries both a
        # Command(resume=...) and a state update, and it is where an
        # approved destructive tool actually executes. Before M4 it could
        # not — the dispatch raised NotImplementedError on every async tool
        # and the UI-name lookup missed the registry besides.
        result = _run_async(
            graph.ainvoke(
                Command(
                    resume=approve,
                    update={
                        "audit_trail": [audit_entry],
                        "pending_confirmation": None,
                    },
                ),
                config=config,
            )
        )
    except Exception as e:
        logger.exception("/confirm graph resume failed for thread_id=%s", thread_id)
        return jsonify({"error": str(e), "thread_id": thread_id}), 500

    # M3-I1-06 note: /confirm is deliberately NOT telemetry-drained. It
    # resumes a thread that /ask or /workflow already drained once, and the
    # drain ships the WHOLE cumulative audit_trail (append-reducer) with
    # auto-generated ids — re-draining here would re-emit those pre-pause rows
    # as duplicate telemetry events. Draining a thread exactly once, at its
    # starter, is the correct policy; the small cost is that a destructive
    # tool's post-resume row is not telemetered, which is a follow-up's to own.

    # Serialise the post-resume state into a JSON-safe envelope. The
    # AgentState pydantic model knows how to round-trip itself; we just
    # pass through the dict form. The operator UI consumes audit_trail
    # + investigation deltas from this response.
    return jsonify({
        "status": "ok",
        "thread_id": thread_id,
        "approve": approve,
        "modifications": modifications or {},
        "result": _serialise_state(result),
    })


def _serialise_state(state) -> dict:
    """JSON-safe view of the resumed graph state.

    ``graph.ainvoke`` may return either an ``AgentState`` instance (the
    Pydantic model) or a dict (langgraph 0.3.x serialises the dict
    view for the channel-merge layer). Normalise to dict and let
    Flask's jsonify handle the rest. Nested Pydantic models
    (AuditEntry, PendingConfirmation, InvestigationDelta) carry
    ``model_dump`` so the resulting tree is JSON-encodable.
    """
    if state is None:
        return {}
    if hasattr(state, "model_dump"):
        return state.model_dump(mode="json")
    if isinstance(state, dict):
        out: dict = {}
        for k, v in state.items():
            if hasattr(v, "model_dump"):
                out[k] = v.model_dump(mode="json")
            elif isinstance(v, list):
                out[k] = [
                    i.model_dump(mode="json") if hasattr(i, "model_dump") else i
                    for i in v
                ]
            else:
                out[k] = v
        return out
    return {"value": str(state)}


def _canonicalize_for(uuid, filters):
    """Snap LLM-authored filter fields to the dashboard's real field names.

    The grounding corpus knows every dashboard's fields; the model does not,
    and invents them (``mime_type`` / ``file type`` for ``file.mime_type``,
    measured 2026-07-30). Unresolved fields are passed through and flagged,
    never dropped — see :func:`canonicalize_filters` for why.

    Never raises: a dashboard outside the corpus (or a corpus that fails to
    load) yields no known fields, and the filters pass through unchanged.
    """
    try:
        from .config.grounding.tier0 import fields_by_uuid

        known = fields_by_uuid().get(str(uuid)) or []
    except Exception as exc:
        logger.warning("Tier-0 field list unavailable for %s (%s)", uuid, exc)
        return filters, []

    canonical, unverified = canonicalize_filters(filters, known)
    if unverified:
        logger.info(
            "Filter field(s) %s not in the Tier-0 list for dashboard %s; "
            "passing through unverified. Known fields: %s",
            unverified, uuid, known,
        )
    return canonical, unverified


def _dropped_note(unverified):
    """Surface unverified filter fields in the operator-visible description.

    Without this the operator cannot distinguish "this field does not exist,
    so nothing matched" from "this field exists and genuinely has no hits".
    """
    if not unverified:
        return ""
    return f" (unverified field: {', '.join(unverified)})"


def _build_action(tool, params):
    """Build a navigation action from a tool selection."""
    from .config.dashboards import DashboardCatalog

    if tool == "arkime:open":
        # resolve_time_and_filters, not _filters_of: a range the model packed
        # into `filters` used to survive into the expression as
        # `@timestamp == now-24h` — not an Arkime field, so it matched
        # nothing — and the range itself never reached the URL at all.
        frm, to, filters = resolve_time_and_filters(params)
        expression = ecs_filters_to_arkime_expression(filters)
        url = build_arkime_url(expression, date=relative_time_to_arkime_date(frm, to))
        return {"type": "url", "url": url, "description": f"Arkime: {expression}"}

    elif tool == "opensearch_dashboards:open":
        topic = params.get("topic", "Overview")
        dc = DashboardCatalog()
        results = dc.search(topic)
        if results:
            uuid = results[0]["id"]
            frm, to, filters = resolve_time_and_filters(params)
            filters, dropped = _canonicalize_for(uuid, filters)
            url = dc.dashboard_url_with_filters(
                uuid, filters=filters or None,
                from_time=frm or None,
                to_time=to or None,
            )
            return {
                "type": "url",
                "url": url,
                "description": f"Dashboard: {topic}{_dropped_note(dropped)}",
            }

    elif tool == "netbox:search":
        query = params.get("query", "")
        url = build_netbox_url(query)
        return {"type": "url", "url": url, "description": f"NetBox: {query}"}

    elif tool == "opensearch_dashboards:filter":
        # Rebuild the current dashboard URL with new filters/time applied.
        # The model emits the time range as time_range_from/time_range_to
        # (matching the widget's context-scrape), NOT time_from/time_to —
        # reading only the latter silently dropped "filter to the last N years"
        # (observed live 2026-07-20). times_of() accepts both. The model also
        # packs the range into a filter field sometimes (observed:
        # {"time_range": "now-2y, now"}); resolve_time_and_filters lifts it
        # out so it drives the time picker instead of becoming a match_phrase
        # filter on a field that does not exist.
        dc = DashboardCatalog()
        dashboard_id = params.get("_dashboard_id")  # injected by ask_route from context
        if dashboard_id and dc.exists(dashboard_id):
            frm, to, new_filters = resolve_time_and_filters(params)
            new_filters, dropped = _canonicalize_for(dashboard_id, new_filters)
            url = dc.dashboard_url_with_filters(
                dashboard_id, filters=new_filters or None,
                from_time=frm or None,
                to_time=to or None,
            )
            return {
                "type": "url",
                "url": url,
                "description": f"Apply filter{_dropped_note(dropped)}",
            }
        return {"type": "filter", "params": params, "description": "Apply filter"}

    elif tool == "strelka:open":
        # strelka:open had NO branch here at all, so every file-scanning
        # request fell through to the "no navigation available" info action
        # (measured 3/3 in the 2026-07-20 rehearsal) even though the tool is
        # in the router vocabulary and its dashboard exists. Strelka results
        # render in the File Scanning dashboard; route there with the filters.
        dc = DashboardCatalog()
        results = dc.search("strelka")
        if results:
            uuid = results[0]["id"]
            frm, to, filters = resolve_time_and_filters(params)
            filters, dropped = _canonicalize_for(uuid, filters)
            url = dc.dashboard_url_with_filters(
                uuid, filters=filters or None,
                from_time=frm or None,
                to_time=to or None,
            )
            query = ecs_filters_to_lucene_query(filters)
            return {
                "type": "url",
                "url": url,
                "description": f"File Scanning: {query}{_dropped_note(dropped)}",
            }

    elif tool == "arkime:export":
        # Same shape rule as the arkime:open branch above: the model emits
        # ECS ``filters``, not a literal ``expression``. Reading only
        # ``expression`` here produced an empty Arkime URL and a bare
        # "Arkime export: " description on every export intent — the
        # user-visible twin of the translator defect fixed in
        # config/tools/translators.py:arkime_export.
        frm, to, filters = resolve_time_and_filters(params)
        expression = params.get("expression") or ecs_filters_to_arkime_expression(filters)
        url = build_arkime_url(expression, date=relative_time_to_arkime_date(frm, to))
        return {"type": "url", "url": url, "description": f"Arkime export: {expression}"}

    logger.warning("No navigation action for tool '%s' — use execute mode or API", tool)
    return {"type": "info", "description": f"Tool {tool} selected but no navigation available"}
