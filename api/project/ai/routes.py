"""Flask API routes for the AI chat widget.

These routes bridge HTTP requests from the browser widget to the
MCP-based AI tools. The widget calls these endpoints; the routes
call the MCP tools internally.

Endpoints:
  GET  /mapi/ai/v1/status    — Is AI enabled? Widget checks this before rendering.
  POST /mapi/ai/v1/intent    — Process a natural language query.
  GET  /mapi/ai/v1/commands  — List available slash commands.
  POST /mapi/ai/v1/workflow  — Run a multi-step workflow.
  POST /mapi/ai/v1/confirm   — Resume a HITL-paused destructive-tool invocation.
"""

import asyncio
import collections
import logging
import os
import time

from flask import Blueprint, current_app, jsonify, request

from .connections import AI_EXECUTE_ENABLED
from .field_mappings import (
    ecs_filters_to_arkime_expression,
    build_arkime_url,
    build_netbox_url,
)

logger = logging.getLogger(__name__)

ai_bp = Blueprint("ai", __name__)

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


@ai_bp.route("/status", methods=["GET"])
def status():
    """Check if AI features are enabled."""
    from . import config
    try:
        cfg = config.load_config()
        return jsonify({
            "enabled": True,
            "default_model": cfg.default_model,
            "safety_mode": cfg.safety_mode,
            "execute_enabled": AI_EXECUTE_ENABLED,
        })
    except Exception as e:
        logger.exception("AI status check failed")
        return jsonify({"enabled": False, "error": str(e)})


_UNKNOWN_MESSAGES = {
    "off_topic": "That request isn't related to Malcolm network analysis. Try asking about traffic, sessions, alerts, or assets.",
    "unsafe": "Request blocked by safety check.",
    "no_tool": "Malcolm doesn't have a tool for that. Try asking about traffic, sessions, dashboards, or assets.",
}


@ai_bp.route("/ask", methods=["POST"])
def ask_route():
    """Process a natural language query.

    Two modes (set via 'mode' in request body):
      navigate (default): Returns URL + auto_navigate for the widget.
      data: Returns raw tool selection for MCP/API consumers.

    Request body:
        query: str — The user's natural language query
        mode: str — 'navigate' (default) or 'data'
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
    surface = ctx.get("current_tool", "")
    command_hint = ""
    filters = ctx.get("existing_filters", {})
    time_from = ctx.get("time_range_from", "")
    time_to = ctx.get("time_range_to", "")

    if query.startswith("/"):
        parts = query.split(None, 1)
        command_hint = parts[0]
        query = parts[1] if len(parts) > 1 else ""

    try:
        result = _run_async(_ask_fn(
            query=query,
            surface=surface,
            command_hint=command_hint,
            filters=filters if filters else None,
            time_from=time_from,
            time_to=time_to,
        ))
    except Exception as e:
        logger.exception("Ask processing failed")
        return jsonify({"error": str(e)}), 500

    duration_ms = int((time.monotonic() - t0) * 1000)

    if not result or not isinstance(result, dict):
        return jsonify({"error": "LLM returned no result", "duration_ms": duration_ms}), 500

    tool = result.get("tool", "")
    status = result.get("status", "error")

    # === Data mode: raw tool selection for MCP/API consumers ===
    if mode == "data":
        return jsonify({
            "status": status,
            "tool": tool,
            "params": result.get("params", {}),
            "model_used": result.get("model_used", ""),
            "artifacts": result.get("artifacts"),
            "duration_ms": duration_ms,
        })

    # === Execute mode: pick tool AND run it, return data ===
    if mode == "execute" and not AI_EXECUTE_ENABLED:
        return jsonify({"error": "Execute mode is disabled. Set AI_EXECUTE_ENABLED=true."}), 403
    if mode == "execute" and status == "resolved" and tool and tool != "unknown":
        from .agent.tools import ToolRegistry
        registry = ToolRegistry()

        # Map navigation tool names to executable service tools
        exec_tool, exec_params = _tool_manifest.resolve(tool, result.get("params", {}))

        try:
            tool_data = _run_async(registry.execute(exec_tool, exec_params))
        except Exception as e:
            logger.exception("Execute mode tool execution failed: %s", exec_tool)
            tool_data = {"error": str(e)}

        return jsonify({
            "status": "ok" if "error" not in tool_data else "error",
            "tool": tool,
            "params": result.get("params", {}),
            "data": tool_data,
            "model_used": result.get("model_used", ""),
            "duration_ms": int((time.monotonic() - t0) * 1000),
        })

    # === Navigate mode: URL + action for widget ===
    if status == "resolved" and tool and tool != "unknown":
        nav_params = dict(result.get("params", {}))
        # Inject dashboard context so _build_action can rebuild filter URLs
        if ctx.get("dashboard_id"):
            nav_params["_dashboard_id"] = ctx["dashboard_id"]
        action = _build_action(tool, nav_params)
        if action:
            return jsonify({
                "status": "resolved",
                "intent": tool,
                "actions": [action],
                "auto_navigate": True,
                "message": action.get("description", f"Opening {tool}"),
                "duration_ms": duration_ms,
            })

    # Blocked or unknown
    if status == "blocked":
        msg = _UNKNOWN_MESSAGES["unsafe"]
    elif tool == "unknown":
        msg = _UNKNOWN_MESSAGES["off_topic"]
    else:
        msg = _UNKNOWN_MESSAGES["no_tool"]

    return jsonify({
        "status": "error",
        "intent": tool,
        "message": msg,
        "auto_navigate": False,
        "duration_ms": duration_ms,
    })


@ai_bp.route("/commands", methods=["GET"])
def commands():
    """Return available slash commands."""
    _ensure_init()
    return jsonify({
        "commands": _command_catalog.slash_commands(),
    })


@ai_bp.route("/workflow", methods=["POST"])
def workflow_route():
    """Run a multi-step investigation workflow via the agent loop.

    Request body:
        query: str — Natural language description
        workflow_id: str — Optional workflow ID
    """
    _ensure_init()

    data = request.get_json() or {}
    query = data.get("query", "").strip()
    if not query:
        return jsonify({"error": "Empty query"}), 400

    try:
        result = _run_async(_workflow_fn(
            query=query,
            workflow_id=data.get("workflow_id", ""),
        ))
    except Exception as e:
        logger.exception("Workflow execution failed")
        return jsonify({"error": str(e)}), 500

    return jsonify(result)


@ai_bp.route("/execute", methods=["POST"])
def execute_route():
    """Execute a tool directly and return the results.

    Disabled by default. Set AI_EXECUTE_ENABLED=true to enable.
    Rate-limited per user (AI_EXECUTE_RATE_LIMIT, default 30/min).
    All calls audit-logged.

    Request body:
        tool: str — Tool name (e.g. 'opensearch:search', 'arkime:list_sessions')
        params: dict — Tool parameters
    """
    # Gate: disabled by default
    if not AI_EXECUTE_ENABLED:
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

    from .agent.tools import ToolRegistry
    registry = ToolRegistry()

    if not registry.get(tool):
        return jsonify({
            "error": f"Unknown tool: {tool}",
            "available": registry.list_tools(),
        }), 400

    # Audit log
    if os.environ.get("AI_AUDIT_ENABLED", "false").lower() in ("true", "1", "yes"):
        from .audit import AuditLogger
        audit = AuditLogger(enabled=True)
        _run_async(audit.log("execute", user=user_id, tool=tool, params=params))

    try:
        result = _run_async(registry.execute(tool, params))
    except Exception as e:
        logger.exception("Tool execution failed")
        return jsonify({"error": str(e)}), 500

    return jsonify({
        "tool": tool,
        "status": "ok" if "error" not in result else "error",
        "data": result,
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
        # default RunnableConfig so every ``graph.invoke(...)`` call
        # picks it up without the route having to thread it through.
        from .agent.tracing import make_tracing_callback

        handler = make_tracing_callback()
        graph = graph.with_config({"callbacks": [handler]})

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
      are visible to the (M3-future) ``tool_executor`` node.
    * Calls ``graph.invoke(Command(resume=approve, update={...}),
      config={"configurable": {"thread_id": ...}})`` to resume.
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
        result = graph.invoke(
            Command(
                resume=approve,
                update={
                    "audit_trail": [audit_entry],
                    "pending_confirmation": None,
                },
            ),
            config=config,
        )
    except Exception as e:
        logger.exception("/confirm graph resume failed for thread_id=%s", thread_id)
        return jsonify({"error": str(e), "thread_id": thread_id}), 500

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

    ``graph.invoke`` may return either an ``AgentState`` instance (the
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


def _build_action(tool, params):
    """Build a navigation action from a tool selection."""
    from .config.dashboards import DashboardCatalog

    if tool == "arkime:open":
        expression = ecs_filters_to_arkime_expression(params.get("filters", {}))
        url = build_arkime_url(expression)
        return {"type": "url", "url": url, "description": f"Arkime: {expression}"}

    elif tool == "opensearch_dashboards:open":
        topic = params.get("topic", "Overview")
        dc = DashboardCatalog()
        results = dc.search(topic)
        if results:
            uuid = results[0]["id"]
            url = dc.dashboard_url_with_filters(
                uuid, filters=params.get("filters") or None,
                from_time=params.get("time_from", "now-1d"),
                to_time=params.get("time_to", "now"),
            )
            return {"type": "url", "url": url, "description": f"Dashboard: {topic}"}

    elif tool == "netbox:search":
        query = params.get("query", "")
        url = build_netbox_url(query)
        return {"type": "url", "url": url, "description": f"NetBox: {query}"}

    elif tool == "opensearch_dashboards:filter":
        # Rebuild the current dashboard URL with new filters/time applied
        dc = DashboardCatalog()
        dashboard_id = params.get("_dashboard_id")  # injected by ask_route from context
        if dashboard_id and dc.exists(dashboard_id):
            new_filters = params.get("filters", {})
            url = dc.dashboard_url_with_filters(
                dashboard_id, filters=new_filters or None,
                from_time=params.get("time_from"),
                to_time=params.get("time_to"),
            )
            return {"type": "url", "url": url, "description": "Apply filter"}
        return {"type": "filter", "params": params, "description": "Apply filter"}

    elif tool == "arkime:export":
        expression = params.get("expression", "")
        url = build_arkime_url(expression)
        return {"type": "url", "url": url, "description": f"Arkime export: {expression}"}

    logger.warning("No navigation action for tool '%s' — use execute mode or API", tool)
    return {"type": "info", "description": f"Tool {tool} selected but no navigation available"}
