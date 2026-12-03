"""Generate the OPERATOR saved-object bundle for `malcolm_ai_telemetry-*`.

Issue: prop-grounding-0709 / M3-I2-03 (operator dashboard bundle).

This module is the *source of truth* for the committed bundle at::

    dashboards/dashboards/<BUNDLE_UUID>.json

Unlike ``benchmark_dashboards.py`` (which POSTs its ndjson straight to the
Dashboards ``_import`` API), this bundle ships the **Malcolm way** (operator
decision D3, rcooley 2026-07-17): a static, old-style
``{"objects": [...], "version": ...}`` JSON file baked into the
dashboards-helper image (``Dockerfiles/dashboards-helper.Dockerfile:56``:
``ADD dashboards/dashboards /opt/dashboards``) and imported at container
start by ``dashboards/scripts/shared-object-creation.sh`` (``:216`` detects
the old-style envelope, ``:225`` converts ``.objects[]`` to ndjson, ``:590``
POSTs to ``_import``).

Two D3 consequences this generator handles directly:

* **Freshness gate** — ``shared-object-creation.sh:585`` imports a dashboard
  only when the file's ``.updated_at`` (the ``type == "dashboard"`` object's)
  is lexicographically greater than the installed object's. A stale/missing
  timestamp is *silently skipped*. Every object here therefore carries a
  fresh, valid ISO-8601 ``updated_at`` (:data:`UPDATED_AT`). **Bump
  :data:`UPDATED_AT` and regenerate whenever the bundle changes**, or a
  re-import is a no-op.
* **Image rebuild** — the bundle is baked in at build time, so it needs a
  dashboards-helper image rebuild to take effect (Phase-3 live verify).

Why a generator and not hand-written JSON: the index-pattern's field list is
derived from the M3-I1-01 index template
(``agent/checkpoint/malcolm_ai_telemetry_index_template.json``) so the two
cannot drift, and the embedded ``visState`` / ``panelsJSON`` blobs are
JSON-encoded strings that are error-prone to hand-author. Object ids are
fixed (the ``benchmark_dashboards.py:45-47`` convention) so re-import
overwrites in place instead of accumulating duplicates.

Regenerate the committed artifact with::

    cd api && PYTHONPATH=../scripts python -m project.ai.tests.telemetry_operator_dashboards --write

``test_telemetry_operator_dashboards.py`` asserts the committed file matches
this generator's output byte-for-byte, so the two cannot silently diverge.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

# --- locations -------------------------------------------------------------
_THIS = Path(__file__).resolve()
_AI_DIR = _THIS.parents[1]                       # api/project/ai
_REPO_ROOT = _THIS.parents[4]                    # repo root
TEMPLATE_PATH = _AI_DIR / "agent" / "checkpoint" / "malcolm_ai_telemetry_index_template.json"
# Descriptive filename (the sibling bundles use uuids, but shared-object-creation.sh
# imposes no uuid requirement — it globs *.json/*.ndjson and keys identity off the
# object ids below, using the filename only as a fallback id we never rely on).
BUNDLE_FILENAME = "malcolm-ai-telemetry-operator.json"
BUNDLE_PATH = _REPO_ROOT / "dashboards" / "dashboards" / BUNDLE_FILENAME

# --- freshness gate --------------------------------------------------------
# BUMP THIS (and regenerate) on every bundle change, or shared-object-creation.sh
# will silently skip the re-import (:585 compares .updated_at, newer wins).
UPDATED_AT = "2026-07-31T20:40:00.000Z"

# --- stable object ids (fixed => re-import overwrites in place) -------------
IP_ID = "malcolm-ai-telemetry-index-pattern"
DASH_ID = "malcolm-ai-telemetry-operator-dashboard"
V_TOOL_VOLUME = "malcolm-ai-telemetry-tool-volume"
V_HITL = "malcolm-ai-telemetry-hitl-override"
V_ERRORS = "malcolm-ai-telemetry-error-stalls"
V_LATENCY = "malcolm-ai-telemetry-latency-by-model"
V_TIMELINE = "malcolm-ai-telemetry-activity-timeline"

INDEX_TITLE = "malcolm_ai_telemetry-*"   # underscore — OQ-003 regression guard
TIME_FIELD = "@timestamp"

# OpenSearch mapping type -> Dashboards field type. Covers every type present
# in the M3-I1-01 template (date/keyword/long/boolean/float). A missing entry
# KeyErrors at generate time rather than shipping a half-built pattern.
_TYPE = {
    "date": "date",
    "keyword": "string",
    "long": "number",
    "integer": "number",
    "float": "number",
    "boolean": "boolean",
}

_INDEX_REF_NAME = "kibanaSavedObjectMeta.searchSourceJSON.index"


def _load_template_properties() -> dict:
    tmpl = json.loads(TEMPLATE_PATH.read_text())
    return tmpl["template"]["mappings"]["properties"]


def index_pattern_fields(props: dict) -> str:
    """Derive the index-pattern's field list from the telemetry template so the
    two cannot drift. Mirrors benchmark_dashboards.py:index_pattern_fields."""
    fields = [
        {
            "name": name,
            "type": _TYPE[spec["type"]],
            "esTypes": [spec["type"]],
            "count": 0,
            "scripted": False,
            "searchable": True,
            "aggregatable": True,
            "readFromDocValues": True,
        }
        for name, spec in props.items()
    ]
    for meta, mtype in (("_id", "string"), ("_index", "string")):
        fields.append(
            {
                "name": meta,
                "type": mtype,
                "count": 0,
                "scripted": False,
                "searchable": True,
                "aggregatable": True,
                "readFromDocValues": False,
            }
        )
    fields.append(
        {
            "name": "_score",
            "type": "number",
            "count": 0,
            "scripted": False,
            "searchable": False,
            "aggregatable": False,
            "readFromDocValues": False,
        }
    )
    return json.dumps(fields)


def _search_source(kql: str = "") -> str:
    return json.dumps(
        {
            "query": {"query": kql, "language": "kuery"},
            "filter": [],
            "indexRefName": _INDEX_REF_NAME,
        }
    )


def _obj(oid: str, otype: str, attributes: dict, references: list) -> dict:
    return {
        "id": oid,
        "type": otype,
        "updated_at": UPDATED_AT,
        "version": "1",
        "attributes": attributes,
        "references": references,
    }


def index_pattern(props: dict) -> dict:
    return _obj(
        IP_ID,
        "index-pattern",
        {
            "title": INDEX_TITLE,
            "timeFieldName": TIME_FIELD,
            "fields": index_pattern_fields(props),
        },
        [],
    )


def _viz(vid: str, title: str, vtype: str, aggs: list, params: dict, kql: str = "") -> dict:
    return _obj(
        vid,
        "visualization",
        {
            "title": title,
            "visState": json.dumps({"title": title, "type": vtype, "aggs": aggs, "params": params}),
            "uiStateJSON": "{}",
            "description": "",
            "version": 1,
            "kibanaSavedObjectMeta": {"searchSourceJSON": _search_source(kql)},
        },
        [{"name": _INDEX_REF_NAME, "type": "index-pattern", "id": IP_ID}],
    )


# --- shared visState param blocks (modelled on benchmark_dashboards.py) -----
def _bar_params(title: str, horizontal: bool = True) -> dict:
    return {
        "type": "histogram",
        "grid": {"categoryLines": False},
        "categoryAxes": [
            {
                "id": "CategoryAxis-1",
                "type": "category",
                "position": "left" if horizontal else "bottom",
                "show": True,
                "scale": {"type": "linear"},
                "labels": {"show": True, "filter": False, "truncate": 200},
                "title": {},
            }
        ],
        "valueAxes": [
            {
                "id": "ValueAxis-1",
                "name": "LeftAxis-1",
                "type": "value",
                "position": "bottom" if horizontal else "left",
                "show": True,
                "scale": {"type": "linear", "mode": "normal"},
                "labels": {"show": True, "rotate": 0, "filter": False, "truncate": 100},
                "title": {"text": title},
            }
        ],
        "seriesParams": [
            {
                "show": True,
                "type": "histogram",
                "mode": "stacked",
                "data": {"label": title, "id": "1"},
                "valueAxis": "ValueAxis-1",
                "drawLinesBetweenPoints": True,
                "showCircles": True,
            }
        ],
        "addTooltip": True,
        "addLegend": True,
        "legendPosition": "right",
        "times": [],
        "addTimeMarker": False,
        "labels": {"show": False},
    }


def _tool_volume() -> dict:
    aggs = [
        {"id": "1", "enabled": True, "type": "count", "schema": "metric", "params": {}},
        {
            "id": "2",
            "enabled": True,
            "type": "terms",
            "schema": "segment",
            "params": {
                "field": "tool_name",
                "orderBy": "1",
                "order": "desc",
                "size": 20,
                "otherBucket": False,
                "missingBucket": False,
            },
        },
    ]
    return _viz(V_TOOL_VOLUME, "Tool volume (invocations by tool)", "horizontal_bar",
                aggs, _bar_params("Invocations"))


def _hitl_override() -> dict:
    aggs = [
        {"id": "1", "enabled": True, "type": "count", "schema": "metric", "params": {}},
        {
            "id": "2",
            "enabled": True,
            "type": "terms",
            "schema": "segment",
            "params": {
                "field": "user_decision",
                "orderBy": "1",
                "order": "desc",
                "size": 10,
                "otherBucket": False,
                "missingBucket": False,
            },
        },
    ]
    params = {
        "type": "pie",
        "addTooltip": True,
        "addLegend": True,
        "legendPosition": "right",
        "isDonut": True,
        "labels": {"show": False, "values": True, "last_level": True, "truncate": 100},
    }
    return _viz(V_HITL, "HITL override rate (by user_decision)", "pie", aggs, params)


def _error_stalls() -> dict:
    aggs = [
        {
            "id": "1",
            "enabled": True,
            "type": "count",
            "schema": "metric",
            "params": {"customLabel": "outcome:error (stalls)"},
        }
    ]
    params = {
        "addTooltip": True,
        "addLegend": False,
        "type": "metric",
        "metric": {
            "percentageMode": False,
            "useRanges": False,
            "colorSchema": "Green to Red",
            "metricColorMode": "None",
            "colorsRange": [{"from": 0, "to": 10000}],
            "labels": {"show": True},
            "invertColors": False,
            "style": {
                "bgFill": "#000",
                "bgColor": False,
                "labelColor": False,
                "subText": "",
                "fontSize": 42,
            },
        },
    }
    # The stall count IS the doc count under a baked outcome:error filter.
    return _viz(V_ERRORS, "Error stalls (outcome:error count)", "metric", aggs, params,
                kql='outcome:"error"')


def _latency_by_model() -> dict:
    aggs = [
        {
            "id": "1",
            "enabled": True,
            "type": "avg",
            "schema": "metric",
            "params": {"field": "duration_ms", "customLabel": "Avg latency (ms)"},
        },
        {
            "id": "2",
            "enabled": True,
            "type": "percentiles",
            "schema": "metric",
            "params": {
                "field": "duration_ms",
                "percents": [95],
                "customLabel": "p95 latency (ms)",
            },
        },
        {
            "id": "3",
            "enabled": True,
            "type": "terms",
            "schema": "bucket",
            "params": {
                "field": "model_id",
                "orderBy": "1",
                "order": "desc",
                "size": 30,
                "otherBucket": False,
                "missingBucket": False,
                "customLabel": "Model",
            },
        },
    ]
    params = {
        "perPage": 15,
        "showPartialRows": False,
        "showMetricsAtAllLevels": False,
        "showTotal": False,
        "totalFunc": "sum",
        "percentageCol": "",
    }
    return _viz(V_LATENCY, "Latency by model (avg / p95 duration_ms)", "table", aggs, params)


def _activity_timeline() -> dict:
    aggs = [
        {"id": "1", "enabled": True, "type": "count", "schema": "metric", "params": {}},
        {
            "id": "2",
            "enabled": True,
            "type": "date_histogram",
            "schema": "segment",
            "params": {
                "field": "@timestamp",
                "interval": "auto",
                "drop_partials": False,
                "min_doc_count": 1,
                "extended_bounds": {},
            },
        },
        {
            "id": "3",
            "enabled": True,
            "type": "terms",
            "schema": "group",
            "params": {
                "field": "event_type",
                "orderBy": "1",
                "order": "desc",
                "size": 10,
                "otherBucket": False,
                "missingBucket": False,
            },
        },
    ]
    params = _bar_params("Events", horizontal=False)
    params["seriesParams"][0]["type"] = "area"
    params["type"] = "area"
    return _viz(V_TIMELINE, "Activity timeline (events over time, split by event_type)",
                "area", aggs, params)


def _panels(specs: list) -> tuple[str, list]:
    panels, refs = [], []
    for i, (oid, x, y, w, h) in enumerate(specs, start=1):
        panels.append(
            {
                # Match the stock Malcolm dashboards' panel version — verified
                # rendering on this OSD (3.5). The previous "7.10.0" was never
                # browser-verified; a panel missing panelIndex/embeddableConfig
                # (or with an unrecognized version) does not render and can
                # blank the whole dashboard.
                "version": "1.3.1",
                "gridData": {"x": x, "y": y, "w": w, "h": h, "i": str(i)},
                "panelIndex": str(i),
                "embeddableConfig": {},
                "panelRefName": f"panel_{i}",
            }
        )
        refs.append({"name": f"panel_{i}", "type": "visualization", "id": oid})
    return json.dumps(panels), refs


# --- navigation bar (cross-links the two AI telemetry dashboards + traces) ---
NAV_ID = "malcolm-ai-telemetry-nav-operator"
_OP_URL = f"/dashboards/app/dashboards#/view/{DASH_ID}"
_IN_URL = "/dashboards/app/dashboards#/view/malcolm-ai-telemetry-introspection-dashboard"
_TRACES_URL = "/dashboards/app/observability-traces#/traces"


def nav_markdown(current: str) -> str:
    """Markdown for the nav bar; ``current`` bolds the active dashboard."""
    op = "**Operator**" if current == "operator" else f"[Operator]({_OP_URL})"
    intro = (
        "**Agent Introspection**" if current == "introspection"
        else f"[Agent Introspection]({_IN_URL})"
    )
    return (
        f"**Malcolm AI · Telemetry** &nbsp;&nbsp;|&nbsp;&nbsp; {op} &nbsp;·&nbsp; {intro} "
        f"&nbsp;·&nbsp; [Span traces ↗]({_TRACES_URL})\n\n"
        f"Every row carries a `traceId` — open **Span traces** and search that id to see the "
        f"request's full LangGraph span tree."
    )


def nav_viz(vid: str, title: str, current: str) -> dict:
    """A markdown visualization object for the nav bar (no index-pattern)."""
    vis_state = {
        "title": title,
        "type": "markdown",
        "aggs": [],
        "params": {"fontSize": 11, "openLinksInNewTab": True, "markdown": nav_markdown(current)},
    }
    return _obj(
        vid,
        "visualization",
        {
            "title": title,
            "visState": json.dumps(vis_state),
            "uiStateJSON": "{}",
            "description": "",
            "version": 1,
            "kibanaSavedObjectMeta": {
                "searchSourceJSON": json.dumps({"query": {"query": "", "language": "kuery"}, "filter": []})
            },
        },
        [],  # markdown is static — no index-pattern reference
    )


def _dashboard() -> dict:
    specs = [
        (NAV_ID, 0, 0, 48, 6),           # nav bar spans the top
        (V_ERRORS, 0, 6, 12, 10),
        (V_HITL, 12, 6, 18, 10),
        (V_TOOL_VOLUME, 30, 6, 18, 10),
        (V_LATENCY, 0, 16, 24, 16),
        (V_TIMELINE, 24, 16, 24, 16),
    ]
    panels_json, refs = _panels(specs)
    attrs = {
        "title": "Malcolm AI — Telemetry (Operator)",
        "hits": 0,
        "description": (
            "Operator view of the malcolm_ai_telemetry-* fact table (prop-grounding-0709 "
            "M3-I2-03): tool volume, HITL override rate, outcome:error stalls, latency by "
            "model, and an activity timeline."
        ),
        "panelsJSON": panels_json,
        "optionsJSON": json.dumps({"hidePanelTitles": False, "useMargins": True}),
        "version": 1,
        # Telemetry is time-series; a fixed 30d window aligns with the default
        # ISM retention band so the dashboard opens on data instead of empty.
        "timeRestore": True,
        "timeTo": "now",
        "timeFrom": "now-30d",
        "refreshInterval": {"pause": True, "value": 0},
        "kibanaSavedObjectMeta": {
            "searchSourceJSON": json.dumps({"query": {"query": "", "language": "kuery"}, "filter": []})
        },
    }
    return _obj(DASH_ID, "dashboard", attrs, refs)


def build_bundle() -> dict:
    props = _load_template_properties()
    # Dashboard first — the universal Malcolm on-disk convention (84/85 sibling
    # bundles have .objects[0].type == "dashboard"; shared-object-creation.sh's
    # _import resolves references order-independently, so deps may follow).
    objects = [
        _dashboard(),
        nav_viz(NAV_ID, "Malcolm AI — Telemetry Nav (Operator)", "operator"),
        _tool_volume(),
        _hitl_override(),
        _error_stalls(),
        _latency_by_model(),
        _activity_timeline(),
        index_pattern(props),
    ]
    return {"objects": objects, "version": "7.10.0"}


def render() -> str:
    """The exact bytes of the committed bundle (indent=2, trailing newline)."""
    return json.dumps(build_bundle(), indent=2) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true", help=f"write {BUNDLE_PATH}")
    args = ap.parse_args()
    text = render()
    if args.write:
        BUNDLE_PATH.write_text(text)
        print(f"wrote {BUNDLE_PATH} ({len(build_bundle()['objects'])} objects)")
    else:
        print(text)


if __name__ == "__main__":
    main()
