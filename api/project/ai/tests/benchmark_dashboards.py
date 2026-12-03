"""Generate + import the OpenSearch Dashboards saved-object pack for benchmark results.

    docker exec 31smart_malcolm-api-1 \
        python -m project.ai.tests.benchmark_dashboards --import

Emits an ndjson saved-object bundle (index-pattern + visualizations + dashboard) in the
same shape Malcolm's own dashboards/scripts/shared-object-creation.sh imports, and posts
it to the Dashboards `_import` API.

The index-pattern's field list is derived from the index template in
benchmark_to_opensearch.py rather than hand-written, so the two cannot drift apart.

Object IDs are fixed (not random), so re-importing overwrites in place instead of
accumulating duplicate copies of the dashboard.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
from pathlib import Path

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from project.ai.tests.benchmark_to_opensearch import (  # noqa: E402
    ALIAS,
    CROSS_PATTERN,
    OS_URL,
    PREFIX,
    TEMPLATE,
    credentials,
)

DASHB_URL = os.environ.get("DASHBOARDS_URL", "http://dashboards:5601/dashboards")
DASHB_BASEPATH = os.environ.get("DASHBOARDS_BASEPATH", "/dashboards")
TRACES_PATTERN = os.environ.get("AI_TRACES_INDEX_PATTERN", "malcolm_ai_traces-*")
NS = "malcolm-ai-bench"
IP_ID = f"{NS}-index-pattern"          # malcolm_ai_benchmarks-routing-*
IP_ALL_ID = f"{NS}-all-index-pattern"  # malcolm_ai_benchmarks-*  (cross-benchmark)
TRACES_IP_ID = "malcolm-ai-traces-index-pattern"  # malcolm_ai_traces-*
DASH_ID = f"{NS}-dashboard"            # routing dashboard
OVERVIEW_ID = f"{NS}-overview"         # cross-benchmark overview
SEARCH_ID = f"{NS}-search"            # per-query saved search (clickable cross-links)

# OpenSearch mapping type -> Dashboards field type. `float` is required as of the
# M1-I1-05 rev: the index template now maps `param_score` / `run_param_score` as
# float, and index_pattern_fields() maps every template type through this dict —
# a missing entry would KeyError at dashboard-build time.
_TYPE = {
    "keyword": "string",
    "boolean": "boolean",
    "integer": "number",
    "float": "number",
    "date": "date",
}


# --- cross-link deep-links (ADR-008) ---------------------------------------
# A URL field-format renders a field value as a link into Discover, pre-filtered to
# the correlated docs. The template is the fully-URL-encoded Discover rison (verified
# against OSD 3.5) with a {{value}} placeholder that OSD encodes on substitution.


def _discover_link(target_pattern_id: str, target_field: str, columns: list[str]) -> str:
    cols = ",".join(columns)
    # Sentinel where the field value goes; quote() leaves it intact, then we swap in
    # the OSD placeholder. The value is double-quoted inside KQL so colon-bearing
    # values (thread_id = bench:run:model:r0:q05) match exactly instead of misparsing.
    a = (
        f"(index:'{target_pattern_id}',query:(language:kuery,"
        f"query:'{target_field}:\"__V__\"'),columns:!({cols}))"
    )
    g = "(time:(from:now-2y,to:now))"
    enc_a = urllib.parse.quote(a, safe="").replace("__V__", "{{value}}")
    enc_g = urllib.parse.quote(g, safe="")
    return f"{DASHB_BASEPATH}/app/discover#/?_g={enc_g}&_a={enc_a}"


def _url_format(target_pattern_id: str, target_field: str, columns: list[str]) -> dict:
    return {
        "id": "url",
        "params": {
            "urlTemplate": _discover_link(target_pattern_id, target_field, columns),
            "labelTemplate": "{{value}} ↗",
            "openLinkInCurrentTab": False,
        },
    }


# Columns shown in the traces Discover view a benchmark row jumps to.
_TRACE_COLS = ["serviceName", "name", "durationInNanos", "attributes.node_name"]
# Columns shown in the benchmark Discover view a span jumps back to.
_BENCH_COLS = ["model", "category", "correct", "got_tool"]


def bench_format_map() -> dict:
    """Field formats for a benchmark index pattern: numeric display + forward links."""
    return {
        # Without these, accuracy renders as a bare 0.928 and latency as 831.0217...
        "correct_int": {"id": "percent", "params": {"pattern": "0.0%"}},
        "latency_ms": {"id": "number", "params": {"pattern": "0,0"}},
        "run_avg_ms": {"id": "number", "params": {"pattern": "0,0"}},
        # Forward cross-links -> the trace spans for this benchmark row.
        "thread_id": _url_format(TRACES_IP_ID, "attributes.thread_id.keyword", _TRACE_COLS),
        "trace_id": _url_format(TRACES_IP_ID, "traceId", _TRACE_COLS),
        "trace_service": _url_format(TRACES_IP_ID, "serviceName", _TRACE_COLS),
    }


def index_pattern_fields() -> str:
    props = TEMPLATE["template"]["mappings"]["properties"]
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
    for meta, mtype in (("_id", "string"), ("_index", "string"), ("_type", "string")):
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


_SEARCH_SOURCE = json.dumps(
    {
        "query": {"query": "", "language": "kuery"},
        "filter": [],
        "indexRefName": "kibanaSavedObjectMeta.searchSourceJSON.index",
    }
)


def viz(vid: str, title: str, vtype: str, aggs: list, params: dict, index_id: str = IP_ID) -> dict:
    return {
        "id": f"{NS}-{vid}",
        "type": "visualization",
        "attributes": {
            "title": title,
            "visState": json.dumps(
                {"title": title, "type": vtype, "aggs": aggs, "params": params}
            ),
            "uiStateJSON": "{}",
            "description": "",
            "version": 1,
            "kibanaSavedObjectMeta": {"searchSourceJSON": _SEARCH_SOURCE},
        },
        "references": [
            {
                "name": "kibanaSavedObjectMeta.searchSourceJSON.index",
                "type": "index-pattern",
                "id": index_id,
            }
        ],
    }


def index_pattern(pid: str, title: str, fields_json: str, format_map: dict,
                  time_field: str = "@timestamp") -> dict:
    return {
        "id": pid,
        "type": "index-pattern",
        "attributes": {
            "title": title,
            "timeFieldName": time_field,
            "fields": fields_json,
            "fieldFormatMap": json.dumps(format_map),
        },
        "references": [],
    }


def _field(name, ftype, es=None, agg=True, doc_values=True):
    return {
        "name": name,
        "type": ftype,
        "esTypes": [es or ftype],
        "count": 0,
        "scripted": False,
        "searchable": True,
        "aggregatable": agg,
        "readFromDocValues": doc_values,
    }


def traces_fields() -> str:
    """Curated field list for the malcolm_ai_traces-* pattern.

    Enough to drive Discover + the backward link on attributes.thread_id; OSD can
    refresh the full dynamic set from the UI. attributes.* is text+keyword (dynamic
    mapping), so the aggregatable/link key is the .keyword sub-field.
    """
    fields = [
        _field("startTime", "date"),
        _field("endTime", "date"),
        _field("traceId", "string", "keyword"),
        _field("spanId", "string", "keyword"),
        _field("parentSpanId", "string", "keyword"),
        _field("serviceName", "string", "keyword"),
        _field("name", "string", "text", agg=False, doc_values=False),
        _field("name.keyword", "string", "keyword"),
        _field("kind", "string", "keyword"),
        _field("traceGroup", "string", "keyword"),
        _field("durationInNanos", "number", "long"),
        _field("status.code", "number", "long"),
        _field("attributes.thread_id", "string", "text", agg=False, doc_values=False),
        _field("attributes.thread_id.keyword", "string", "keyword"),
        _field("attributes.node_name", "string", "text", agg=False, doc_values=False),
        _field("attributes.node_name.keyword", "string", "keyword"),
        _field("_id", "string", "_id", doc_values=False),
        _field("_index", "string", "_index", doc_values=False),
    ]
    return json.dumps(fields)


def markdown(vid: str, title: str, md: str) -> dict:
    return {
        "id": f"{NS}-{vid}",
        "type": "visualization",
        "attributes": {
            "title": title,
            "visState": json.dumps(
                {
                    "title": title,
                    "type": "markdown",
                    "aggs": [],
                    "params": {"markdown": md, "openLinksInNewTab": True, "fontSize": 11},
                }
            ),
            "uiStateJSON": "{}",
            "description": "",
            "version": 1,
            "kibanaSavedObjectMeta": {
                "searchSourceJSON": json.dumps(
                    {"query": {"query": "", "language": "kuery"}, "filter": []}
                )
            },
        },
        "references": [],
    }


def saved_search(sid: str, title: str, columns: list[str], index_id: str) -> dict:
    """A per-doc table. On a dashboard its rows honor field formatters, so the
    trace_service / thread_id columns render as clickable jumps to the spans."""
    return {
        "id": sid,
        "type": "search",
        "attributes": {
            "title": title,
            "description": "",
            "hits": 0,
            "columns": columns,
            "sort": [["@timestamp", "desc"]],
            "version": 1,
            "kibanaSavedObjectMeta": {"searchSourceJSON": _SEARCH_SOURCE},
        },
        "references": [
            {
                "name": "kibanaSavedObjectMeta.searchSourceJSON.index",
                "type": "index-pattern",
                "id": index_id,
            }
        ],
    }


def metric(vid, title, agg_type, field=None, index_id=IP_ID):
    # customLabel, or the tile reads "Average correct_int" instead of what it means.
    m = {
        "id": "1",
        "enabled": True,
        "type": agg_type,
        "schema": "metric",
        "params": {"customLabel": title},
    }
    if field:
        m["params"]["field"] = field
    return viz(
        vid,
        title,
        "metric",
        [m],
        {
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
        },
        index_id=index_id,
    )


def bars(vid, title, metric_agg, metric_field, bucket_field, size, order,
         horizontal=True, index_id=IP_ID):
    # A count aggregation takes no field; everything else does.
    metric_params = {} if metric_agg == "count" else {"field": metric_field}
    aggs = [
        {
            "id": "1",
            "enabled": True,
            "type": metric_agg,
            "schema": "metric",
            "params": metric_params,
        },
        {
            "id": "2",
            "enabled": True,
            "type": "terms",
            "schema": "segment",
            "params": {
                "field": bucket_field,
                "orderBy": "1",
                "order": order,
                "size": size,
                "otherBucket": False,
                "missingBucket": False,
            },
        },
    ]
    params = {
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
                "mode": "normal",
                "data": {"label": title, "id": "1"},
                "valueAxis": "ValueAxis-1",
                "drawLinesBetweenPoints": True,
                "showCircles": True,
            }
        ],
        "addTooltip": True,
        "addLegend": False,
        "legendPosition": "right",
        "times": [],
        "addTimeMarker": False,
        "labels": {"show": True},
    }
    return viz(vid, title, "horizontal_bar" if horizontal else "histogram", aggs, params,
               index_id=index_id)


def build() -> list[dict]:
    objs: list[dict] = [
        # Three index patterns (ADR-008): the routing benchmark, the cross-benchmark
        # superset, and the traces index (so Discover + the backward link work).
        index_pattern(IP_ID, f"{PREFIX}-*", index_pattern_fields(), bench_format_map()),
        index_pattern(IP_ALL_ID, CROSS_PATTERN, index_pattern_fields(), bench_format_map()),
        index_pattern(
            TRACES_IP_ID,
            TRACES_PATTERN,
            traces_fields(),
            {
                "durationInNanos": {"id": "number", "params": {"pattern": "0,0"}},
                # Backward cross-link: from a span back to its benchmark row.
                "attributes.thread_id": _url_format(IP_ALL_ID, "thread_id", _BENCH_COLS),
            },
            time_field="startTime",
        ),
        # Per-query saved search — its trace_service / thread_id cells are clickable
        # jumps to the spans (the forward link).
        saved_search(
            SEARCH_ID,
            "Benchmark runs — per query (click trace_service / thread_id → spans)",
            ["model", "category", "correct", "got_tool", "latency_ms",
             "trace_service", "thread_id", "trace_id"],
            IP_ID,
        ),
        metric("m-queries", "Query evaluations", "count"),
        metric("m-acc", "Mean routing accuracy", "avg", "correct_int"),
        metric("m-latency", "Mean latency (ms)", "avg", "latency_ms"),
        metric("m-models", "Models benchmarked", "cardinality", "model"),
        bars("v-model-acc", "Routing accuracy by model", "avg", "correct_int", "model", 30, "desc"),
        bars(
            "v-cat-acc",
            "Routing accuracy by query category (worst first)",
            "avg",
            "correct_int",
            "category",
            20,
            "asc",
        ),
        bars("v-model-ms", "Latency by model (ms)", "avg", "latency_ms", "model", 30, "asc"),
        bars("v-quant-acc", "Routing accuracy by quantization tier", "avg", "correct_int", "quant", 10, "desc"),
    ]

    # Heatmap: model x category — the diagnostic grid. Pale column = a category every
    # model fails, which is a prompt/corpus defect rather than a model defect.
    objs.append(
        viz(
            "v-heat",
            "Accuracy: model x query category",
            "heatmap",
            [
                {
                    "id": "1",
                    "enabled": True,
                    "type": "avg",
                    "schema": "metric",
                    "params": {"field": "correct_int"},
                },
                {
                    "id": "2",
                    "enabled": True,
                    "type": "terms",
                    "schema": "segment",
                    "params": {
                        "field": "category",
                        "orderBy": "_key",
                        "order": "asc",
                        "size": 20,
                    },
                },
                {
                    "id": "3",
                    "enabled": True,
                    "type": "terms",
                    "schema": "group",
                    "params": {
                        "field": "model",
                        "orderBy": "1",
                        "order": "desc",
                        "size": 30,
                    },
                },
            ],
            {
                "type": "heatmap",
                "addTooltip": True,
                "addLegend": True,
                "enableHover": True,
                "legendPosition": "right",
                "colorsNumber": 8,
                "colorSchema": "Blues",
                "setColorRange": False,
                "invertColors": False,
                "percentageMode": True,
                "valueAxes": [
                    {
                        "show": False,
                        "id": "ValueAxis-1",
                        "type": "value",
                        "scale": {"type": "linear", "defaultYExtents": False},
                        "labels": {"show": False, "rotate": 0, "color": "black"},
                    }
                ],
            },
        )
    )

    # Per-model summary table — the WCAG-clean twin of every chart above.
    objs.append(
        viz(
            "v-table",
            "Model summary",
            "table",
            [
                {
                    "id": "1",
                    "enabled": True,
                    "type": "avg",
                    "schema": "metric",
                    "params": {"field": "correct_int", "customLabel": "Accuracy"},
                },
                {
                    "id": "3",
                    "enabled": True,
                    "type": "avg",
                    "schema": "metric",
                    "params": {"field": "latency_ms", "customLabel": "Latency (ms)"},
                },
                {
                    "id": "4",
                    "enabled": True,
                    "type": "cardinality",
                    "schema": "metric",
                    "params": {"field": "run_id", "customLabel": "Run batches"},
                },
                {
                    "id": "2",
                    "enabled": True,
                    "type": "terms",
                    "schema": "bucket",
                    "params": {
                        "field": "model",
                        "orderBy": "1",
                        "order": "desc",
                        "size": 30,
                        "customLabel": "Model",
                    },
                },
            ],
            {
                "perPage": 15,
                "showPartialRows": False,
                "showMetricsAtAllLevels": False,
                "showTotal": False,
                "totalFunc": "sum",
                "percentageCol": "",
            },
        )
    )

    # Routing dashboard — the existing per-model view, plus a per-query table whose
    # trace_service / thread_id cells are the clickable jump into telemetry.
    v = lambda vid: (f"{NS}-{vid}", "visualization")  # noqa: E731
    objs.append(
        _dashboard(
            DASH_ID,
            "Malcolm AI — Routing Benchmark",
            "Routing accuracy, latency, and per-category failure modes across the model "
            "benchmark sweep. Source: api/project/ai/tests/benchmark_results/results.jsonl.",
            [
                (*v("m-queries"), 0, 0, 12, 8),
                (*v("m-acc"), 12, 0, 12, 8),
                (*v("m-latency"), 24, 0, 12, 8),
                (*v("m-models"), 36, 0, 12, 8),
                (*v("v-model-acc"), 0, 8, 24, 20),
                (*v("v-cat-acc"), 24, 8, 24, 20),
                (*v("v-heat"), 0, 28, 48, 24),
                (*v("v-model-ms"), 0, 52, 16, 18),
                (*v("v-quant-acc"), 16, 52, 14, 18),
                (*v("v-table"), 30, 52, 18, 18),
                (SEARCH_ID, "search", 0, 70, 48, 22),
            ],
        )
    )

    # Cross-benchmark overview — rolls up every benchmark type (malcolm_ai_benchmarks-*)
    # and hosts the correlation guide + the clickable jump table.
    objs += [
        metric("ov-queries", "Query evaluations", "count", index_id=IP_ALL_ID),
        metric("ov-benchmarks", "Benchmark types", "cardinality", "benchmark", index_id=IP_ALL_ID),
        metric("ov-models", "Models", "cardinality", "model", index_id=IP_ALL_ID),
        metric("ov-acc", "Mean accuracy", "avg", "correct_int", index_id=IP_ALL_ID),
        bars("ov-bench-acc", "Accuracy by benchmark type", "avg", "correct_int",
             "benchmark", 20, "desc", index_id=IP_ALL_ID),
        bars("ov-bench-count", "Evaluations by benchmark type", "count", "",
             "benchmark", 20, "desc", index_id=IP_ALL_ID),
        markdown("ov-md", "How to correlate", _CORRELATION_MD),
    ]
    objs.append(
        _dashboard(
            OVERVIEW_ID,
            "Malcolm AI — Benchmarks Overview",
            "Cross-benchmark rollup over malcolm_ai_benchmarks-*, with the "
            "benchmark <-> telemetry correlation guide (ADR-008).",
            [
                (f"{NS}-ov-md", "visualization", 0, 0, 48, 12),
                (*v("ov-queries"), 0, 12, 12, 8),
                (*v("ov-benchmarks"), 12, 12, 12, 8),
                (*v("ov-models"), 24, 12, 12, 8),
                (*v("ov-acc"), 36, 12, 12, 8),
                (*v("ov-bench-acc"), 0, 20, 24, 16),
                (*v("ov-bench-count"), 24, 20, 24, 16),
                (SEARCH_ID, "search", 0, 36, 48, 24),
            ],
        )
    )
    return objs


_CORRELATION_MD = """## Malcolm AI — Benchmarks (all types)

Cross-benchmark rollup over `malcolm_ai_benchmarks-*`. Each benchmark type (routing
today; corpus-fitness and the model-fitness matrix as they land) is a `benchmark`
value backed by its own sibling index — see **ADR-008**.

### Jump between a benchmark result and its telemetry

Every benchmark query is joined to its trace spans by **`thread_id`**
(`bench:{run_id}:{model}:r{run}:q{query}`), which LangGraph stamps onto every span as
`attributes.thread_id`.

- **Result → telemetry:** in the per-query table below, click **`trace_service`** (all
  spans for that model), **`thread_id`** (that one query's spans), or **`trace_id`**
  (that single trace).
- **Telemetry → result:** in Discover on `malcolm_ai_traces-*`, click
  **`attributes.thread_id`** to jump back to the benchmark row.

_Exact links populate on runs produced after this feature landed; earlier rows carry
only the coarse `trace_service` link._
"""


def _panels(specs: list) -> tuple[str, list]:
    panels_json, refs = [], []
    for i, (oid, otype, x, y, w, h) in enumerate(specs, start=1):
        panels_json.append(
            {
                "version": "2.13.0",
                "gridData": {"x": x, "y": y, "w": w, "h": h, "i": str(i)},
                "panelIndex": str(i),
                "embeddableConfig": {},
                "panelRefName": f"panel_{i}",
            }
        )
        refs.append({"name": f"panel_{i}", "type": otype, "id": oid})
    return json.dumps(panels_json), refs


def _dashboard(dash_id: str, title: str, description: str, specs: list) -> dict:
    panels_json, refs = _panels(specs)
    return {
        "id": dash_id,
        "type": "dashboard",
        "attributes": {
            "title": title,
            "hits": 0,
            "description": description,
            "panelsJSON": panels_json,
            "optionsJSON": json.dumps({"hidePanelTitles": False, "useMargins": True}),
            "version": 1,
            # Benchmark data is historical, so pin the window — otherwise the dashboard
            # opens on "last 15 minutes" and renders empty.
            "timeRestore": True,
            "timeTo": "now",
            "timeFrom": "now-2y",
            "refreshInterval": {"pause": True, "value": 0},
            "kibanaSavedObjectMeta": {
                "searchSourceJSON": json.dumps(
                    {"query": {"query": "", "language": "kuery"}, "filter": []}
                )
            },
        },
        "references": refs,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path("benchmark-dashboards.ndjson"))
    ap.add_argument("--import", dest="do_import", action="store_true")
    args = ap.parse_args()

    objs = build()
    nd = "\n".join(json.dumps(o) for o in objs) + "\n"
    args.out.write_text(nd)
    print(f"wrote {args.out}  ({len(objs)} saved objects)")

    if not args.do_import:
        return

    creds = credentials()
    if creds is None:
        raise SystemExit("no OpenSearch/Dashboards credentials in env or curlrc")
    s = requests.Session()
    s.auth = creds
    s.verify = False
    r = s.post(
        f"{DASHB_URL}/api/saved_objects/_import?overwrite=true",
        headers={"osd-xsrf": "true"},
        files={"file": ("benchmark-dashboards.ndjson", nd, "application/ndjson")},
        timeout=90,
    )
    body = r.json()
    if not body.get("success"):
        print(json.dumps(body, indent=2)[:2500])
        raise SystemExit("import failed")
    print(f"imported {body.get('successCount')} objects -> {DASHB_URL}")
    print(f"open routing:  /dashboards/app/dashboards#/view/{DASH_ID}")
    print(f"open overview: /dashboards/app/dashboards#/view/{OVERVIEW_ID}")

    # Prove each dashboard resolves every panel it references — an import can report
    # success while a panel silently points at a missing visualization or search.
    for dash_id in (DASH_ID, OVERVIEW_ID):
        got = s.get(
            f"{DASHB_URL}/api/saved_objects/dashboard/{dash_id}",
            headers={"osd-xsrf": "true"},
            timeout=30,
        ).json()
        missing = [
            ref["id"]
            for ref in got.get("references", [])
            if s.get(
                f"{DASHB_URL}/api/saved_objects/{ref['type']}/{ref['id']}",
                headers={"osd-xsrf": "true"},
                timeout=30,
            ).status_code
            != 200
        ]
        if missing:
            raise SystemExit(f"{dash_id} references {len(missing)} missing objects: {missing}")
        print(f"verified: {dash_id} — all {len(got.get('references', []))} panels resolve")

    cnt = s.get(f"{OS_URL}/{ALIAS}/_count", timeout=30, verify=False).json()["count"]
    print(f"backing index {ALIAS} holds {cnt} docs")


if __name__ == "__main__":
    main()
