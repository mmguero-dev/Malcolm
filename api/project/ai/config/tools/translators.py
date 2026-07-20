"""Translator functions for converting UI-level tool params to service-level params.

Each function takes the params dict from the LLM's tool selection and returns
a params dict suitable for the service-level tool (MCP server or direct-HTTP
``@tool`` function from :mod:`project.ai.agent.tools`).
"""

from ...field_mappings import ecs_filters_to_arkime_expression, ecs_filters_to_lucene_query


def _filters_of(params):
    """Read the filters out of an LLM-authored params dict.

    The model uses the plural ``filters`` most of the time but emits the
    singular ``filter`` often enough to matter (observed live 2026-07-20),
    and ``params.get("filters")`` silently missed it — yielding "no filters",
    which for a search widens to match-all.
    """
    if not isinstance(params, dict):
        return {}
    value = params.get("filters")
    if value in (None, {}, [], ""):
        value = params.get("filter")
    return value if value is not None else {}


def times_of(params):
    """Read the (from, to) time range out of an LLM-authored params dict.

    The time range arrives under inconsistent keys: the tool schemas use
    ``time_from``/``time_to``, but the widget's context-scrape (and therefore
    the model, which sees that context) emits ``time_range_from``/
    ``time_range_to`` — observed live 2026-07-20 as ``{"time_range_from":
    "now-6y"}``. Reading only ``time_from`` silently DROPPED the range, so
    "filter to the last 6 years" applied nothing. Accept both, plus the bare
    ``from``/``to`` and ``from_time``/``to_time`` variants seen occasionally.
    Returns ``("", "")`` when absent so callers can pass through unchanged.
    """
    if not isinstance(params, dict):
        return "", ""
    frm = (params.get("time_from") or params.get("time_range_from")
           or params.get("from_time") or params.get("from") or "")
    to = (params.get("time_to") or params.get("time_range_to")
          or params.get("to_time") or params.get("to") or "")
    return frm, to


_TIME_FILTER_KEYS = ("time_range", "time", "@timestamp", "timestamp", "time_period")


def lift_time_from_filters(filters):
    """Pop a time range that the model packed INTO a filters dict.

    Besides time_range_from/time_range_to, the model sometimes packs the whole
    range into a single filter field — observed live 2026-07-20 as
    ``{"time_range": "now-2y, now"}``. Left in the filters it renders as a
    bogus ``match_phrase`` on a non-existent field (and the dashboard time
    picker never changes); lifted out it feeds the time picker instead.
    Returns ``(from, to, cleaned_filters)``. Value may be "from, to" or just
    "from". Non-dict input passes through untouched.
    """
    if not isinstance(filters, dict):
        return "", "", filters
    frm = to = ""
    cleaned = dict(filters)
    for k in _TIME_FILTER_KEYS:
        if k not in cleaned:
            continue
        val = cleaned.pop(k)
        parts = [p.strip() for p in str(val).split(",") if p.strip()]
        if parts and not frm:
            frm = parts[0]
            if len(parts) > 1:
                to = parts[1]
    return frm, to, cleaned


def arkime_open(params):
    """Translate arkime:open params to arkime:list_sessions params."""
    frm, to = times_of(params)
    return {
        "expression": ecs_filters_to_arkime_expression(_filters_of(params)),
        "start_time": frm,
        "end_time": to,
        "limit": 50,
    }


def dashboard_open(params):
    """Translate opensearch_dashboards:open params to opensearch:search params.

    Note: in navigate mode, _build_action handles dashboard resolution by topic.
    This translator is only used in execute mode where we query OpenSearch directly.
    """
    return {
        "query": ecs_filters_to_lucene_query(_filters_of(params)),
        "limit": 50,
    }


def dashboard_filter(params):
    """Translate opensearch_dashboards:filter params to opensearch:search params."""
    return {
        "query": ecs_filters_to_lucene_query(_filters_of(params)),
        "limit": 50,
    }


def netbox_search(params):
    """Translate netbox:search params to netbox:lookup_device params."""
    return {
        "query": params.get("query", ""),
    }


def arkime_export(params):
    """Translate arkime:export params to arkime:export_pcap params.

    Reads ``filters`` like its sibling :func:`arkime_open`, falling back to a
    literal ``expression`` when the model supplies one.

    This translator was **never executed before M4-I1-06** — nothing called
    ``ToolManifest.resolve()`` — and it read only ``params["expression"]``,
    a key the model does not emit. ``manifest.yml`` advertises ``expression``
    for this tool, but that block feeds ``get_param_schema`` (SafetyGate
    step-2) and the live stack runs ``safety_mode=single``, so the model
    emits ECS ``filters`` here exactly as it does for every other command.
    The result was a constant empty expression, measured live on rlyeh.
    """
    expression = params.get("expression") or ecs_filters_to_arkime_expression(
        _filters_of(params)
    )
    frm, to = times_of(params)
    return {
        "expression": expression,
        "start_time": frm,
        "end_time": to,
    }


def strelka_open(params):
    """Translate strelka:open params to opensearch:search for file results."""
    return {
        "query": ecs_filters_to_lucene_query(_filters_of(params)),
        "index": "arkime_sessions3-*",
        "limit": 50,
    }


# Registry of translator functions by name (referenced from manifest.yml)
TRANSLATORS = {
    "arkime_open": arkime_open,
    "dashboard_open": dashboard_open,
    "dashboard_filter": dashboard_filter,
    "netbox_search": netbox_search,
    "arkime_export": arkime_export,
    "strelka_open": strelka_open,
}
