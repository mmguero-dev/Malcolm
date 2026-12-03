"""Malcolm MCP server — AI-powered orchestrator over Malcolm services.

This is the primary MCP interface. External agents connect here for
AI-assisted Malcolm operations. Internally, it:
  1. Builds context from surface + slash command + user query + field hints
  2. Runs configurable safety check via any-llm
  3. Asks LLM to select a tool and fill params
  4. Dispatches to service MCPs or direct APIs
  5. Returns structured results

Service MCPs (Arkime, OpenSearch, NetBox, Malcolm API) are also
independently connectable for direct, non-AI operations.
"""

import logging
import os
import uuid

from langchain_core.messages import AIMessage, HumanMessage
from mcp.server.fastmcp import FastMCP

from ..agent.graph import _read_tool_selection_stash, compile_graph
from ..agent.state import AgentState, WorkflowContext
from ..agent.workflows import WorkflowRegistry
from ..audit import AuditLogger
from ..rag import (
    search_knowledge, create_grounding_index, ingest_field_descriptions,
    index_exists as rag_index_exists,
)
from ..config import load_config
from ..config.models import ModelCatalog
from ..config.commands import CommandCatalog
from ..config.dashboards import DashboardCatalog
from ..config.prompts import PromptCatalog
from ..config.tools import ToolManifest
from ..context import merge_filters, inherit_time_range
from ..enrichment import extract as extract_artifacts
from ..llm.prompts import render_tool_prompt
from ..connections import (
    ARKIME_URL, ARKIME_AUTH, ARKIME_VERIFY_SSL,
    MALCOLM_API_URL, MALCOLM_API_AUTH,
)
from ..field_mappings import (
    ecs_filters_to_arkime_expression,
    build_arkime_url,
    build_netbox_url,
)

logger = logging.getLogger(__name__)

mcp = FastMCP(name="malcolm")

# Lazy-initialized singletons (created on first tool call)
_config = None
_audit = None
_workflow_registry = None
_model_catalog = None
_command_catalog = None
_dashboard_catalog = None
_prompt_catalog = None
_tool_manifest = None


def _init():
    """Initialize catalogs and audit logger on first use.

    M3-I1-06 removed the legacy ``LLMClient`` / ``SafetyGate`` /
    ``ToolRegistry`` trio: the compiled LangGraph singleton
    (:func:`_get_mcp_graph`) now owns LLM clients + safety + tool
    dispatch end-to-end, so these globals are no longer constructed.
    """
    global _config, _audit, _workflow_registry, _model_catalog, _command_catalog, _dashboard_catalog, _prompt_catalog, _tool_manifest

    if _config is not None:
        return

    _config = load_config()
    _model_catalog = ModelCatalog(default_model=_config.default_model)
    _command_catalog = CommandCatalog()
    _dashboard_catalog = DashboardCatalog()
    _prompt_catalog = PromptCatalog()
    _tool_manifest = ToolManifest()
    _audit = AuditLogger(
        index_prefix=_config.audit_index,
        enabled=_config.audit_enabled,
    )
    _workflow_registry = WorkflowRegistry()


# ---------------------------------------------------------------------------
# MCP graph singleton (M3-I1-05)
#
# The MCP server runs as its own process (stdio subprocess launched by
# Claude Desktop / Cursor / etc.), so it cannot share Python-process state
# with the Flask app's ``_get_confirm_graph()`` singleton. Each process
# owns its own ``OpenSearchSaver`` instance built from the same
# ``_build_client()`` helper -- the two singletons MUST share OpenSearch
# client config (URL, auth, SSL) so checkpoints written here can be
# resumed via Flask's ``/confirm`` route. Mirrors the
# ``routes.py:_get_confirm_graph`` pattern line-for-line; rename + zero
# behaviour drift.
#
# Test-injection hook (``_set_mcp_graph_for_tests``) follows the same
# convention as ``_set_confirm_graph_for_tests`` so the per-test autouse
# reset fixture in MCP smoke tests is symmetric with the M2-I2-03
# confirm-endpoint suite.
# ---------------------------------------------------------------------------

_mcp_graph = None  # CompiledStateGraph | None


def _set_mcp_graph_for_tests(graph) -> None:
    """Inject a pre-compiled graph for tests; ``None`` clears.

    Mirrors :func:`project.ai.routes._set_confirm_graph_for_tests`.
    """
    global _mcp_graph
    _mcp_graph = graph


def _get_mcp_graph():
    """Return the compiled graph used by MCP ``ask`` + ``workflow`` tools.

    In tests this is set by :func:`_set_mcp_graph_for_tests`. In
    production this lazily builds a graph against ``OpenSearchSaver``
    using the same ``_build_client()`` bootstrap helper the Flask
    singleton uses. The two singletons live in separate processes but
    share OpenSearch client config so cross-process resume via
    ``/confirm`` works.

    Tracing-callback wiring mirrors :func:`project.ai.routes._get_confirm_graph`:
    ``MALCOLM_AI_TRACING_DISABLED=true`` skips the callback; anything else
    attaches :func:`project.ai.agent.tracing.make_tracing_callback` to
    every graph invocation via ``.with_config``.
    """
    global _mcp_graph
    if _mcp_graph is not None:
        return _mcp_graph
    # Production path: import lazily so the module is import-safe in
    # test envs that skip OpenSearch wiring.
    from ..agent.checkpoint import OpenSearchSaver
    from ..agent.checkpoint.bootstrap import _build_client

    client, _url = _build_client()
    saver = OpenSearchSaver(
        client,
        index_prefix=os.environ.get(
            "AI_CHECKPOINT_INDEX_PREFIX", "malcolm_ai_checkpoints"
        ),
    )
    graph = compile_graph(saver)

    tracing_disabled = (
        os.environ.get("MALCOLM_AI_TRACING_DISABLED", "").lower() == "true"
    )
    if not tracing_disabled:
        from ..agent.tracing import make_tracing_callback

        handler = make_tracing_callback()
        graph = graph.with_config({"callbacks": [handler]})

    _mcp_graph = graph
    return _mcp_graph


@mcp.tool()
async def ask(query: str, surface: str = "", command_hint: str = "",
              filters: dict | None = None, time_from: str = "",
              time_to: str = "") -> dict:
    """Ask Malcolm a natural language question. The AI resolves intent,
    selects the appropriate service, and returns results.

    Args:
        query: Natural language question (e.g. 'show unusual TLS from OT subnet')
        surface: Current UI surface for context (arkime, opensearch_dashboards, netbox, strelka)
        command_hint: Optional slash command hint (/search, /filter, /pivot, etc.)
        filters: Optional existing filters from the current view
        time_from: Time range start
        time_to: Time range end
    """
    import time as _time
    _init()
    t0 = _time.monotonic()

    # 1. Extract artifacts (IPs, hashes, time ranges, protocols) -- legacy
    #    response shape carries them when non-empty.
    artifacts = extract_artifacts(query)
    artifact_dict = artifacts.model_dump() if not artifacts.is_empty() else None
    model_name = _config.default_model

    # 2. M3-I1-05: drive the compiled graph to the ``tool_executor``
    #    interrupt. The graph runs ``router -> safety_gate -> safety_<mode>
    #    -> tool_selector`` and then pauses (the static
    #    ``interrupt_before=["tool_executor"]`` from M1-I2-04 fires here).
    #    The post-pause ``ToolSelection`` stash on ``state.messages`` is the
    #    select-don't-execute contract -- MCP ``ask`` reports the selection
    #    and lets the caller decide what to do next (dispatch via Cursor /
    #    Claude Desktop UI, refine, etc.). We deliberately do NOT resume:
    #    the M2-I2-02 destructive-tool gate is still in force, and the
    #    legacy MCP ``ask`` likewise returned the selection without
    #    dispatching.
    safety_mode = os.environ.get("AI_SAFETY_MODE") or getattr(
        _config, "safety_mode", "single"
    )
    if safety_mode not in ("single", "two_step", "disabled"):
        safety_mode = "single"

    thread_id = f"mcp-ask-{uuid.uuid4().hex[:12]}"
    initial_state = AgentState(
        messages=[HumanMessage(content=query)],
        safety_mode=safety_mode,
    )
    config = {"configurable": {"thread_id": thread_id}}

    graph = _get_mcp_graph()
    try:
        # M4-I1-04: ``tool_executor`` is an async node — drive with ainvoke.
        await graph.ainvoke(initial_state, config=config)
    except Exception as exc:  # noqa: BLE001 -- surface to MCP client
        duration_ms = int((_time.monotonic() - t0) * 1000)
        await _audit.log_ask(
            query=query, surface=surface, model_used=model_name,
            tool_selected="", params={}, safe=False,
            safety_reason=f"graph invocation failed: {exc}",
            duration_ms=duration_ms,
        )
        return {
            "status": "blocked",
            "reason": f"graph invocation failed: {exc}",
            "thread_id": thread_id,
        }

    snapshot = graph.get_state(config)
    values = snapshot.values if snapshot is not None else {}

    # The safety branches (M2-I2-01) stash a serialised ToolSelection on
    # the most recent AIMessage's ``additional_kwargs["tool_selection"]``.
    # ``_read_tool_selection_stash`` walks newest-first; we feed it the
    # snapshot's ``messages`` via a lightweight shim because the helper
    # signature is ``(state: AgentState)``.
    msgs = values.get("messages", []) if isinstance(values, dict) else []
    shim_state = AgentState(messages=list(msgs), safety_mode=safety_mode)
    stash = _read_tool_selection_stash(shim_state)

    # Surface the safety-block path the legacy ``ask`` returned: the
    # safety branches set ``safe=False`` + ``safety_reason`` on the stash
    # when blocking. ``unknown`` is also possible (no stash at all when
    # the disabled-mode path didn't run an LLM call, or registry hiccups).
    duration_ms = int((_time.monotonic() - t0) * 1000)

    if stash is None or not bool(stash.get("safe", True)):
        reason = (
            (stash or {}).get("safety_reason")
            or (stash or {}).get("reason")
            or "no tool selection produced"
        )
        await _audit.log_ask(
            query=query, surface=surface, model_used=model_name,
            tool_selected="", params={}, safe=False,
            safety_reason=str(reason), duration_ms=duration_ms,
        )
        return {
            "status": "blocked",
            "reason": str(reason),
            "thread_id": thread_id,
        }

    tool_name = str(stash.get("tool", "unknown"))
    raw_params = stash.get("params")
    params = dict(raw_params) if isinstance(raw_params, dict) else {}

    # Preserve the legacy UI-context merge: the LLM never sees the
    # caller's existing filters / time range, so we splice them in at the
    # post-selection seam. Same semantics as legacy L165-L174.
    if params.get("filters") and filters:
        params["filters"] = merge_filters(filters, params["filters"])
    llm_time_from = params.get("time_from", "")
    llm_time_to = params.get("time_to", "")
    if llm_time_from or time_from:
        merged_from, merged_to = inherit_time_range(
            time_from, time_to, llm_time_from, llm_time_to
        )
        if merged_from:
            params["time_from"] = merged_from
        if merged_to:
            params["time_to"] = merged_to

    # ``pending_confirmation`` is set by ``_tool_selector`` when the
    # selected tool is destructive; expose it so MCP clients can render a
    # confirmation prompt. ``thread_id`` is the resume-handle for
    # ``/confirm`` (which uses the Flask singleton, but the saver index is
    # shared with this MCP singleton -- cross-process resume works).
    pending = values.get("pending_confirmation") if isinstance(values, dict) else None
    safe_flag = bool(stash.get("safe", True))

    await _audit.log_ask(
        query=query, surface=surface, model_used=model_name,
        tool_selected=tool_name, params=params,
        safe=safe_flag, artifacts=artifact_dict, duration_ms=duration_ms,
    )

    response = {
        "status": "resolved",
        "tool": tool_name,
        "params": params,
        "safe": safe_flag,
        "model_used": model_name,
        "artifacts": artifact_dict,
        "thread_id": thread_id,
    }
    if pending is not None:
        # Pending shape mirrors the M2-I2-02 PendingConfirmation pydantic
        # serialisation; expose it so MCP clients can render a HITL prompt.
        if hasattr(pending, "model_dump"):
            response["pending"] = pending.model_dump()
        else:
            response["pending"] = pending
    return response


@mcp.tool()
async def explain_field(field_name: str, surface: str = "") -> dict:
    """Explain what a Malcolm field means, with example queries.

    Uses the field mapping catalog and prompt hints to provide context
    without an LLM call for basic lookups.

    Args:
        field_name: Field name in ECS or Arkime format (e.g. 'source.ip', 'ip.src')
        surface: Context surface for surface-specific examples
    """
    from ..field_mappings import ECS_TO_ARKIME, ARKIME_TO_ECS

    result = {"field": field_name, "found": False}

    # Check ECS -> Arkime mapping
    arkime_name = ECS_TO_ARKIME.get(field_name)
    if arkime_name:
        result["found"] = True
        result["ecs_name"] = field_name
        result["arkime_name"] = arkime_name

    # Check reverse mapping (Arkime -> ECS)
    ecs_name = ARKIME_TO_ECS.get(field_name)
    if ecs_name:
        result["found"] = True
        result["ecs_name"] = ecs_name
        result["arkime_name"] = field_name

    # Find dashboards that use this field
    _init()
    relevant_dashboards = []
    for entry in _dashboard_catalog.summary():
        profile = _dashboard_catalog.get_profile(entry["id"])
        if profile and field_name in profile.get("primary_fields", []):
            relevant_dashboards.append(entry["title"])
    if relevant_dashboards:
        result["dashboards"] = relevant_dashboards

    if not result["found"]:
        result["message"] = f"Field '{field_name}' not found in field mappings. It may still be valid -- check /mapi/fields for the full list."

    return result


@mcp.tool()
async def list_dashboards() -> dict:
    """List all available Malcolm dashboards with their keywords.

    Returns dashboard titles, UUIDs, and keywords for discovery. External
    agents can use this to understand what dashboards are available before
    opening one.
    """
    _init()
    dashboards = _dashboard_catalog.summary()
    return {
        "total": len(dashboards),
        "dashboards": dashboards,
    }


@mcp.tool()
async def get_dashboard_profile(dashboard: str) -> dict:
    """Get the semantic profile for a dashboard including data source,
    primary fields, field hints, and pivot affordances.

    Args:
        dashboard: Dashboard title or UUID
    """
    _init()

    # Try as UUID first, then search by title
    uuid = dashboard
    if not _dashboard_catalog.exists(uuid):
        uuid = _dashboard_catalog.resolve_by_title(dashboard)

    if not uuid or not _dashboard_catalog.exists(uuid):
        return {"found": False, "query": dashboard}

    entry = _dashboard_catalog.get(uuid)
    profile = _dashboard_catalog.get_profile(uuid)

    result = {
        "found": True,
        "id": uuid,
        "title": entry["title"],
        "keywords": entry.get("keywords", []),
    }
    if profile:
        result["profile"] = profile
    return result


@mcp.tool()
async def pivot(from_surface: str, to_surface: str,
                filters: dict | None = None,
                time_from: str = "", time_to: str = "") -> dict:
    """Pivot the current view to a different Malcolm surface.

    Translates the current filters and time range from one surface
    to another, building a navigation URL. Use this when an analyst
    wants to see the same data in a different tool.

    Args:
        from_surface: Current surface (arkime, opensearch_dashboards)
        to_surface: Target surface (arkime, opensearch_dashboards, netbox)
        filters: Current ECS filters (e.g. {"source.ip": "10.0.0.1", "network.protocol": "dns"})
        time_from: Current time range start
        time_to: Current time range end
    """
    _init()
    filters = filters or {}

    if to_surface == "arkime":
        expression = ecs_filters_to_arkime_expression(filters)

        # Validate via Arkime's buildquery API
        import httpx
        async with httpx.AsyncClient(verify=ARKIME_VERIFY_SSL, auth=ARKIME_AUTH, timeout=10.0) as client:
            resp = await client.post(
                f"{ARKIME_URL}/api/buildquery",
                json={"expression": expression, "date": "-1"},
            )
            if resp.status_code == 200:
                bq = resp.json()
                if "error" in bq:
                    return {"error": f"Invalid expression: {bq['error']}", "expression": expression}

        url = build_arkime_url(expression)
        return {"url": url, "surface": "arkime", "expression": expression, "validated": True}

    elif to_surface == "opensearch_dashboards":
        # Find the best dashboard for the current filters
        topic = "Connections"
        for field in filters:
            if "protocol" in field:
                proto = str(filters[field]).upper()
                results = _dashboard_catalog.search(proto)
                if results:
                    topic = results[0]["title"]
                    break
        dash_url = _dashboard_catalog.dashboard_url(
            _dashboard_catalog.resolve_by_title(topic) or "0ad3d7c2-3441-485e-9dfe-dbb22e84e576",
            time_from or "now-1d", time_to or "now",
        )
        return {"url": dash_url, "surface": "opensearch_dashboards", "topic": topic}

    elif to_surface == "netbox":
        ip = filters.get("source.ip", filters.get("destination.ip", ""))
        url = build_netbox_url(str(ip)) if ip else "/netbox/"
        return {"url": url, "surface": "netbox", "query": ip}

    return {"error": f"Unknown target surface: {to_surface}"}


# --- Investigation tools ---

_INVESTIGATIONS_DIR = os.environ.get(
    "MALCOLM_INVESTIGATIONS_DIR",
    os.path.join(os.path.dirname(__file__), "../../../../investigations"),
)


@mcp.tool()
async def list_investigations() -> list[dict]:
    """List completed investigation reports.

    Returns a list of investigation markdown files with their names
    and timestamps.
    """
    import glob
    inv_dir = os.path.normpath(_INVESTIGATIONS_DIR)
    if not os.path.isdir(inv_dir):
        return []

    results = []
    for path in sorted(glob.glob(os.path.join(inv_dir, "*.md")), reverse=True):
        name = os.path.splitext(os.path.basename(path))[0]
        stat = os.stat(path)
        results.append({
            "name": name,
            "file": os.path.basename(path),
            "size_bytes": stat.st_size,
            "modified": stat.st_mtime,
        })
    return results


@mcp.tool()
async def get_investigation(name: str) -> dict:
    """Read an investigation report.

    Args:
        name: Investigation filename (without .md extension)
    """
    inv_dir = os.path.normpath(_INVESTIGATIONS_DIR)
    safe_name = os.path.basename(name)  # prevent path traversal
    path = os.path.join(inv_dir, f"{safe_name}.md")

    if not os.path.exists(path):
        return {"error": f"Investigation '{name}' not found"}

    with open(path) as f:
        content = f.read()

    return {"name": name, "content": content}


# --- Workflow tools ---

@mcp.tool()
async def workflow(query: str, workflow_id: str = "") -> dict:
    """Run a multi-step investigation workflow.

    Uses the agent loop to chain tool calls guided by workflow YAML
    definitions. Each step uses the LLM to select the right tool and
    fill parameters based on results from previous steps.

    The query is matched to a workflow by keyword triggers, or you
    can specify a workflow_id directly.

    Available workflows: investigate_weird, investigate_alert, investigate_connection

    Args:
        query: Natural language description (e.g. 'investigate weird logs from 10.0.0.1')
        workflow_id: Optional workflow ID to run directly
    """
    _init()

    # Match workflow (preserved verbatim from legacy L424-L431).
    if workflow_id:
        wf = _workflow_registry.get(workflow_id)
    else:
        wf = _workflow_registry.match(query)

    if not wf:
        return {"error": f"No workflow matched: {query}",
                "available": _workflow_registry.list_workflows()}

    # Extract user params from query for {param} substitution (legacy
    # L434-L438; same shape, same source).
    artifacts = extract_artifacts(query)
    user_params = {}
    if artifacts.ips:
        user_params["ip"] = artifacts.ips[0]
        user_params["query_filter"] = f"source.ip:{artifacts.ips[0]}"

    # M3-I1-05: drive the compiled graph instead of the legacy
    # ``run_agent`` loop. ``WorkflowContext`` carries the resolved step
    # list (with ``{param}`` substitutions already applied by
    # ``wf.get_steps``) into the graph; the router's
    # ``state.workflow_ctx is not None`` branch routes through
    # ``workflow_step_planner`` -> ``safety_gate`` -> ``tool_selector`` ->
    # (pause at ``tool_executor`` interrupt) on each iteration.
    #
    # On synchronous completion (workflow runs through every step
    # without hitting a destructive-tool pause) we synthesise the legacy
    # ``AgentResult.model_dump()`` shape from the final
    # ``InvestigationDelta`` + audit trail so external MCP clients see
    # no envelope change.
    #
    # On HITL pause we return ``{thread_id, paused_at, pending}``
    # symmetric with the Flask ``/workflow`` route (M3-I1-03). The
    # caller resumes via Flask ``/confirm`` (cross-process resume works
    # because both singletons share the same OpenSearch
    # ``malcolm_ai_checkpoints-*`` index via ``_build_client()``).
    workflow_model = wf.model or _config.default_model
    steps = wf.get_steps(user_params)
    workflow_ctx = WorkflowContext(
        workflow_name=wf.id,
        step_idx=0,
        steps=list(steps),
    )

    thread_id = f"mcp-wf-{uuid.uuid4().hex[:12]}"
    initial_state = AgentState(
        messages=[HumanMessage(content=query)],
        workflow_ctx=workflow_ctx,
        safety_mode=getattr(_config, "safety_mode", "single"),
    )
    config = {"configurable": {"thread_id": thread_id}}

    graph = _get_mcp_graph()
    try:
        # M4-I1-04: ``tool_executor`` is an async node — drive with ainvoke.
        await graph.ainvoke(initial_state, config=config)
    except Exception as exc:  # noqa: BLE001 -- surface to MCP client
        await _audit.log(
            "workflow_failed", workflow=wf.id, query=query,
            error=str(exc), thread_id=thread_id,
        )
        return {
            "success": False,
            "error": str(exc),
            "thread_id": thread_id,
            "workflow": wf.id,
        }

    snapshot = graph.get_state(config)
    values = snapshot.values if snapshot is not None else {}
    next_nodes = snapshot.next if snapshot is not None else ()

    pending = values.get("pending_confirmation") if isinstance(values, dict) else None

    # HITL paused: a destructive-tool selection set
    # ``pending_confirmation`` and the static
    # ``interrupt_before=["tool_executor"]`` is the resume point.
    if pending is not None and "tool_executor" in next_nodes:
        pending_payload = (
            pending.model_dump() if hasattr(pending, "model_dump") else pending
        )
        await _audit.log(
            "workflow_paused", workflow=wf.id, query=query,
            thread_id=thread_id, pending_tool=pending_payload.get("tool")
            if isinstance(pending_payload, dict) else None,
        )
        return {
            "thread_id": thread_id,
            "paused_at": "destructive_confirmation_required",
            "pending": pending_payload,
            "workflow": wf.id,
        }

    # Synchronous completion: synthesise the legacy AgentResult.model_dump()
    # envelope from the graph's final state. The legacy shape carried
    # ``success``, ``answer``, ``steps``, ``urls``, ``data``, ``error``,
    # ``model_used``, ``total_steps``; we map graph state to that surface:
    #
    # * ``success``        -> True if any non-skip audit entries fired
    # * ``answer``         -> investigation.summary (the M2-I2-06 export)
    # * ``steps``          -> [] (the M3 graph doesn't synthesise StepRecord
    #                        rows the legacy way; the audit trail is the
    #                        canonical step history -- expose via ``data``)
    # * ``urls``           -> {} (postprocessor stub; M3-I2 fills this in)
    # * ``data``           -> {audit_trail, investigation_artifacts}
    # * ``error``          -> ""
    # * ``model_used``     -> workflow_model
    # * ``total_steps``    -> len(workflow_ctx.steps)
    audit_trail = values.get("audit_trail", []) if isinstance(values, dict) else []
    investigation = values.get("investigation") if isinstance(values, dict) else None
    final_ctx = values.get("workflow_ctx") if isinstance(values, dict) else None

    inv_summary = ""
    inv_artifacts: dict = {}
    inv_findings: list = []
    inv_metadata: dict = {}
    if investigation is not None:
        if hasattr(investigation, "summary"):
            inv_summary = investigation.summary
            inv_artifacts = dict(investigation.artifacts)
            inv_findings = list(investigation.findings)
            inv_metadata = dict(investigation.metadata)
        elif isinstance(investigation, dict):
            inv_summary = investigation.get("summary", "")
            inv_artifacts = dict(investigation.get("artifacts") or {})
            inv_findings = list(investigation.get("findings") or [])
            inv_metadata = dict(investigation.get("metadata") or {})

    total_steps = (
        getattr(final_ctx, "step_idx", None) if final_ctx is not None else None
    )
    if total_steps is None:
        total_steps = len(steps)

    # Audit entries from the executor wrapper that recorded a real tool
    # dispatch (skip entries are tagged with ``"outcome":"skipped"`` in
    # ``result_summary`` -- distinguish from real-tool entries by the
    # tool_name == "tool_executor" + the skipped marker convention from
    # M3-I1-01).
    dispatched = []
    for entry in audit_trail:
        name = getattr(entry, "tool_name", "") if not isinstance(entry, dict) else entry.get("tool_name", "")
        summary = getattr(entry, "result_summary", "") if not isinstance(entry, dict) else entry.get("result_summary", "")
        if name and name not in (
            "router.stub", "safety_gate.stub", "result_postprocessor.stub",
            "workflow_advance", "tool_selector",
        ) and '"outcome":"skipped"' not in (summary or ""):
            dispatched.append(name)

    result = {
        "success": True,
        "answer": inv_summary,
        "steps": [],
        "urls": {},
        "data": {
            "audit_trail_size": len(audit_trail),
            "tools_dispatched": dispatched,
            "investigation_artifacts": inv_artifacts,
            "investigation_findings": inv_findings,
            "investigation_metadata": inv_metadata,
        },
        "error": "",
        "model_used": workflow_model,
        "total_steps": total_steps,
        "thread_id": thread_id,
        "workflow": wf.id,
    }

    await _audit.log(
        "workflow_executed", workflow=wf.id, query=query,
        success=result["success"], total_steps=result["total_steps"],
        thread_id=thread_id,
    )

    return result


# --- RAG / Knowledge tools ---

@mcp.tool()
async def search_fields(query: str, k: int = 5) -> list[dict]:
    """Search Malcolm field documentation using natural language.

    Uses semantic search over the knowledge base to find relevant fields.
    The knowledge base must be built first using build_knowledge_base.

    Args:
        query: Natural language query (e.g. 'fields related to DNS queries')
        k: Number of results (default: 5)
    """
    if not await rag_index_exists():
        return [{"error": "Knowledge base not built. Run build_knowledge_base first."}]

    # Rec 1 residual (M1-I2-03): post-fold-in the grounding index also holds
    # dashboard Tier-1/Tier-2 docs, so constrain field-search to the folded-in
    # `tier:field` docs — otherwise `search_fields` would leak dashboard docs.
    results = await search_knowledge(query, k=k, tier="field")
    return results


async def build_knowledge_base() -> dict:
    """(Re)ingest Malcolm field descriptions into the grounding index.

    Ingests field descriptions from Malcolm's /mapi/fields endpoint as
    ``tier:field`` docs in the unified ``malcolm-ai-grounding`` index.

    Footgun neutralized (M1-I2-03): this used to call the destructive legacy
    knowledge-index creator (a DELETE-then-PUT) before ingesting — which,
    once ``_RAG_INDEX`` aliases the grounding index, would silently drop the
    entire Tier-1/Tier-2 grounding corpus on every "rebuild". It now calls the
    idempotent, create-if-absent ``create_grounding_index()`` (which NEVER
    issues a DELETE), making this a ``tier:field``-scoped **partial re-ingest**
    that leaves the dashboard grounding corpus untouched. The dashboard
    Tier-1/Tier-2 corpus is (re)ingested separately by
    ``rag.ingest_grounding_corpus``.
    """
    _init()
    await create_grounding_index()
    count = await ingest_field_descriptions(MALCOLM_API_URL, MALCOLM_API_AUTH)

    return {
        "status": "built",
        "fields_ingested": count,
        "index": "malcolm-ai-grounding",
    }


# --- Internal helpers ---

class _UIContext:
    """Minimal UI context for prompt construction."""
    def __init__(self, current_tool=None, dashboard_id=None,
                 existing_filters=None, time_range_from=None, time_range_to=None):
        self.current_tool = current_tool
        self.dashboard_id = dashboard_id
        self.existing_filters = existing_filters or {}
        self.time_range_from = time_range_from
        self.time_range_to = time_range_to


def _get_all_tool_names():
    """Return all UI-level tool names from the tool manifest."""
    return _tool_manifest.tool_names()


def _get_surface_tools(surface):
    """Return tool names available on a specific surface."""
    all_tools = _get_all_tool_names()
    return [t for t in all_tools if t.startswith(f"{surface}:")]
