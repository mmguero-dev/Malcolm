"""Translator functions for converting UI-level tool params to service-level params.

Each function takes the params dict from the LLM's tool selection and returns
a params dict suitable for the service-level tool (MCP server or direct-HTTP
``@tool`` function from :mod:`project.ai.agent.tools`).
"""

import re

from ...field_mappings import (
    ecs_filters_to_arkime_expression,
    ecs_filters_to_lucene_query,
    normalize_filters,
)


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

# The model writes the two endpoints of a packed range with any of these
# separators. ``..`` is the Lucene range idiom and is what the live stack
# actually emitted for "the last 24 hours" (measured 2026-07-30:
# ``{"timestamp": "now-24h..now"}``); splitting on "," alone left the whole
# string in ``from``, which then parsed as no range at all.
_RANGE_SEPARATORS = ("..", " TO ", " to ", ",")


def _split_range(value):
    """Split a packed "from<sep>to" range on the first separator present."""
    text = str(value).strip()
    for sep in _RANGE_SEPARATORS:
        if sep in text:
            parts = [p.strip() for p in text.split(sep, 1) if p.strip()]
            if parts:
                return parts[0], (parts[1] if len(parts) > 1 else "")
    return (text, "") if text else ("", "")


# Date-math, the only vocabulary the model uses for a relative range.
# Matching on the VALUE is what makes the lift robust: three consecutive live
# runs of one query put the range under three different keys
# (``timestamp``, ``time_range_from``, ``session.start_time``), so any
# allowlist of key names is guaranteed to be one sampling roll behind. No
# real Arkime or ECS field ever holds a ``now-24h`` value, so the value form
# identifies a range with no false positives.
_DATE_MATH_RE = re.compile(r"^now(?:[-+]\d+[smhdwMy])?(?:/[smhdwMy])?$")

# Key fragments that say WHICH endpoint a lone value is, when the model
# splits the range across two filter keys rather than packing it into one.
_END_HINTS = ("_to", "to_", "end", "stop", "until", "before", "latest")

# Key fragments that make a key time-ish enough to trust a bare "now" in it.
_TIME_KEY_HINTS = ("time", "date", "stamp", "period", "range")


def _is_date_math(value, key=""):
    """True when a filter value is a relative-time expression, not data.

    A bare ``"now"`` is ambiguous: it is the natural end of a split range
    (``{"start_time": "now-7d", "end_time": "now"}``) but also a perfectly
    ordinary data value (a hostname, an HTTP method, a DNS label). It counts
    as a range endpoint only when the KEY is itself time-ish; anything with
    an actual offset (``now-24h``) or two endpoints needs no such help.
    """
    if not isinstance(value, str):
        return False
    start, end = _split_range(value)
    parts = [p for p in (start, end) if p]
    if not parts or not all(_DATE_MATH_RE.match(p) for p in parts):
        return False
    if len(parts) == 1 and parts[0] == "now":
        return _looks_time_ish(key)
    return True


def _looks_time_ish(key):
    lowered = str(key).lower()
    return any(h in lowered for h in _TIME_KEY_HINTS + _END_HINTS)


def _names_an_endpoint(key):
    """True when the key says this value is the END of the range."""
    lowered = str(key).lower()
    return any(hint in lowered for hint in _END_HINTS)


def lift_time_from_filters(filters):
    """Pop a time range that the model packed INTO a filters dict.

    Besides time_range_from/time_range_to, the model packs the range into the
    filters themselves — observed live as ``{"time_range": "now-2y, now"}``
    (2026-07-20), ``{"timestamp": "now-24h..now"}``,
    ``{"time_range_from": "now-24h"}`` and ``{"session.start_time":
    "now-24h"}`` (all three on 2026-07-30, from three consecutive runs of the
    SAME query). Left in the filters it renders as a bogus ``match_phrase``
    on a field that does not exist — in Arkime, an expression that matches
    nothing — and the time picker never moves.

    Recognises a range two ways: under a known time key, or by any value that
    is date-math. The second rule is the load-bearing one; see
    :data:`_DATE_MATH_RE`. Returns ``(from, to, cleaned_filters)``; a value
    may carry both endpoints or just one. Non-dict input passes through.
    """
    if not isinstance(filters, dict):
        return "", "", filters
    frm = to = ""
    cleaned = dict(filters)

    for k in _TIME_FILTER_KEYS:
        if k not in cleaned:
            continue
        val = cleaned.pop(k)
        if not frm:
            frm, to = _split_range(val)

    for k in [k for k, v in cleaned.items() if _is_date_math(v, k)]:
        start, end = _split_range(cleaned.pop(k))
        if end:                       # one key carrying the whole range
            frm, to = frm or start, to or end
        elif _names_an_endpoint(k):
            to = to or start
        else:
            frm = frm or start

    return frm, to, cleaned


def resolve_time_and_filters(params):
    """Resolve the effective time range and the filters that survive it.

    The two time defects have the same root — the model puts the range
    wherever it likes — but only the ``opensearch_dashboards:filter`` path
    handled both halves. Everywhere else read :func:`times_of` alone, so a
    range packed into ``filters`` leaked through as a filter on a field that
    does not exist: "arkime sessions from the last 24 hours" produced the
    expression ``@timestamp == now-24h``, which is not valid Arkime syntax
    and silently matched NOTHING (rehearsal 2026-07-20).

    Normalises the filters first (the model emits list/str shapes that
    :func:`lift_time_from_filters` cannot see into), then prefers an
    explicit ``time_from``/``time_to`` over one lifted out of the filters.
    Returns ``(from, to, cleaned_filters)`` with the time keys removed.
    """
    frm, to = times_of(params)
    lifted_from, lifted_to, cleaned = lift_time_from_filters(
        normalize_filters(_filters_of(params))
    )
    return frm or lifted_from, to or lifted_to, cleaned


def arkime_open(params):
    """Translate arkime:open params to arkime:list_sessions params."""
    frm, to, filters = resolve_time_and_filters(params)
    return {
        "expression": ecs_filters_to_arkime_expression(filters),
        "start_time": frm,
        "end_time": to,
        "limit": 50,
    }


def dashboard_open(params):
    """Translate opensearch_dashboards:open params to opensearch:search params.

    Note: in navigate mode, _build_action handles dashboard resolution by topic.
    This translator is only used in execute mode where we query OpenSearch directly.
    """
    _frm, _to, filters = resolve_time_and_filters(params)
    return {
        "query": ecs_filters_to_lucene_query(filters),
        "limit": 50,
    }


def dashboard_filter(params):
    """Translate opensearch_dashboards:filter params to opensearch:search params."""
    _frm, _to, filters = resolve_time_and_filters(params)
    return {
        "query": ecs_filters_to_lucene_query(filters),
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
    frm, to, filters = resolve_time_and_filters(params)
    expression = params.get("expression") or ecs_filters_to_arkime_expression(filters)
    return {
        "expression": expression,
        "start_time": frm,
        "end_time": to,
    }


def strelka_open(params):
    """Translate strelka:open params to opensearch:search for file results."""
    _frm, _to, filters = resolve_time_and_filters(params)
    return {
        "query": ecs_filters_to_lucene_query(filters),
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
