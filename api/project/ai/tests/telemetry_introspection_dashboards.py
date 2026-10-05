"""Generate the AGENT-INTROSPECTION saved-object bundle for `malcolm_ai_telemetry-*`.

Issue: prop-grounding-0709 / M3-I2-04 (agent-introspection dashboard bundle).

The runtime, human-facing companion to the retrieval ``@tool``
``telemetry:query_history`` (``agent/telemetry_query.py``): where the tool lets
the *agent* ask "have we answered this exact question before, and which tier
answered?", this dashboard lets an *operator* see the same corpus-fitness
signal at a glance — keyed on ``query_hash`` (repeat queries / dedup) and
``tier_hit`` (which tier answered), plus ``tier_correct`` where a row is
labeled.

This is the *source of truth* for the committed bundle at::

    dashboards/dashboards/<BUNDLE_FILENAME>.json

It ships the **Malcolm way** (operator decision D3, rcooley 2026-07-17): a
static, old-style ``{"objects": [...], "version": ...}`` JSON file baked into
the dashboards-helper image (``Dockerfiles/dashboards-helper.Dockerfile:56``)
and imported at container start by ``dashboards/scripts/shared-object-creation.sh``
(``:216`` detects the old-style envelope, ``:225`` converts ``.objects[]`` to
ndjson, ``:590`` POSTs to ``_import``). It handles the same two D3 consequences
as the M3-I2-03 operator bundle:

* **Freshness gate** — ``shared-object-creation.sh:585`` re-imports a dashboard
  only when the file's ``.updated_at`` is newer than the installed object's; a
  stale/missing one is *silently skipped*. Every object carries a fresh, valid
  ISO-8601 ``updated_at`` (:data:`UPDATED_AT`). **Bump :data:`UPDATED_AT` and
  regenerate whenever the bundle changes**, or a re-import is a no-op.
* **Image rebuild** — the bundle is baked in at build time, so it needs a
  dashboards-helper image rebuild to take effect (Phase-3 live verify).

⚠️ ONE INDEX-PATTERN OBJECT, NOT TWO
------------------------------------

The M3-I2-03 operator bundle already ships the ``malcolm_ai_telemetry-*``
index-pattern saved object under the fixed id
``malcolm-ai-telemetry-index-pattern``. Each bundle is converted to its own
ndjson and imported **separately** (``shared-object-creation.sh`` globs the
dir; import order is roughly alphabetical, so *this* bundle imports **before**
``...-operator``). A cross-bundle reference to an object the operator bundle
has not imported yet would dangle on that first import. So this bundle ships
its own copy of the index-pattern — **byte-identical**, by reusing the operator
generator's :func:`telemetry_operator_dashboards.index_pattern` verbatim
(derived from the same M3-I1-01 template, same fixed id, same ``updated_at``).
Two bundles carrying the same object id with identical content is safe: each
``_import`` uses ``overwrite=true``, so whichever lands second is an idempotent
no-op. ``test_telemetry_introspection_dashboards.py`` pins the byte-identity so
the two can never drift into a genuine conflict.

Regenerate the committed artifact with::

    cd api && PYTHONPATH=../scripts python -m project.ai.tests.telemetry_introspection_dashboards --write
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from project.ai.tests import telemetry_operator_dashboards as operator

# --- locations -------------------------------------------------------------
_THIS = Path(__file__).resolve()
_REPO_ROOT = _THIS.parents[4]                    # repo root

# Reused from the operator generator so the two cannot drift.
TEMPLATE_PATH = operator.TEMPLATE_PATH
#: The SAME index-pattern object id the operator bundle ships. We ship a
#: byte-identical copy under this id (see module docstring), never a second one.
IP_ID = operator.IP_ID
INDEX_TITLE = operator.INDEX_TITLE

BUNDLE_FILENAME = "malcolm-ai-telemetry-introspection.json"
BUNDLE_PATH = _REPO_ROOT / "dashboards" / "dashboards" / BUNDLE_FILENAME

# --- freshness gate --------------------------------------------------------
# BUMP THIS (and regenerate) on every bundle change, or shared-object-creation.sh
# will silently skip the re-import (:585 compares .updated_at, newer wins).
UPDATED_AT = "2026-07-31T20:40:00.000Z"

# --- stable object ids (fixed => re-import overwrites in place) -------------
DASH_ID = "malcolm-ai-telemetry-introspection-dashboard"
NAV_ID = "malcolm-ai-telemetry-nav-introspection"
V_REPEAT = "malcolm-ai-telemetry-repeat-queries"
V_TIER_HIT = "malcolm-ai-telemetry-tier-hit"
V_TIER_CORRECT = "malcolm-ai-telemetry-tier-correctness"
V_TIMELINE = "malcolm-ai-telemetry-query-volume-timeline"

_INDEX_REF_NAME = operator._INDEX_REF_NAME


def _obj(oid: str, otype: str, attributes: dict, references: list) -> dict:
    return {
        "id": oid,
        "type": otype,
        "updated_at": UPDATED_AT,
        "version": "1",
        "attributes": attributes,
        "references": references,
    }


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
            "kibanaSavedObjectMeta": {"searchSourceJSON": operator._search_source(kql)},
        },
        # Reference the SHARED index-pattern id (byte-identical object shipped below).
        [{"name": _INDEX_REF_NAME, "type": "index-pattern", "id": IP_ID}],
    )


def _pie_params(is_donut: bool = True) -> dict:
    return {
        "type": "pie",
        "addTooltip": True,
        "addLegend": True,
        "legendPosition": "right",
        "isDonut": is_donut,
        "labels": {"show": False, "values": True, "last_level": True, "truncate": 100},
    }


# --- panels ----------------------------------------------------------------


def _repeat_queries() -> dict:
    """Top recurring queries by hash — the dedup / "seen this before?" view.

    Keyed on ``query_hash`` (the PII-safe digest M3-I2-01 stamped): a tall bar
    means the same question keeps being asked, which is exactly what the
    corpus-fitness loop wants surfaced. The raw text is never shown — only the
    hash and its count.
    """
    aggs = [
        {"id": "1", "enabled": True, "type": "count", "schema": "metric", "params": {}},
        {
            "id": "2",
            "enabled": True,
            "type": "terms",
            "schema": "segment",
            "params": {
                "field": "query_hash",
                "orderBy": "1",
                "order": "desc",
                "size": 20,
                "otherBucket": False,
                "missingBucket": False,
                "customLabel": "query_hash (repeat queries)",
            },
        },
    ]
    return _viz(V_REPEAT, "Repeat queries (top query_hash by volume)", "horizontal_bar",
                aggs, operator._bar_params("Occurrences"))


def _tier_hit_breakdown() -> dict:
    """Which tier answered — the ``tier_hit`` distribution across all rows."""
    aggs = [
        {"id": "1", "enabled": True, "type": "count", "schema": "metric", "params": {}},
        {
            "id": "2",
            "enabled": True,
            "type": "terms",
            "schema": "segment",
            "params": {
                "field": "tier_hit",
                "orderBy": "1",
                "order": "desc",
                "size": 10,
                "otherBucket": False,
                "missingBucket": False,
            },
        },
    ]
    return _viz(V_TIER_HIT, "Which tier answered (tier_hit)", "pie", aggs, _pie_params())


def _tier_correctness() -> dict:
    """Was the hit tier the expected one — ``tier_correct`` where a row is labeled.

    ``tier_correct`` is null on unlabeled live rows (the drain emits it null;
    only the eval/offline mirror populates it), so this panel renders on the
    labeled subset. That is the honest surface: it shows correctness where
    ground truth exists and is empty where it does not, rather than inferring.
    """
    aggs = [
        {"id": "1", "enabled": True, "type": "count", "schema": "metric", "params": {}},
        {
            "id": "2",
            "enabled": True,
            "type": "terms",
            "schema": "segment",
            "params": {
                "field": "tier_correct",
                "orderBy": "1",
                "order": "desc",
                "size": 5,
                "otherBucket": False,
                "missingBucket": False,
            },
        },
    ]
    return _viz(V_TIER_CORRECT, "Tier correctness (tier_correct, where labeled)", "pie",
                aggs, _pie_params())


def _query_volume_timeline() -> dict:
    """Unique queries over time, split by which tier answered.

    Metric = cardinality of ``query_hash`` (distinct questions per bucket);
    split by ``tier_hit`` so a shift in which tier carries the load is visible.
    """
    aggs = [
        {
            "id": "1",
            "enabled": True,
            "type": "cardinality",
            "schema": "metric",
            "params": {"field": "query_hash", "customLabel": "Unique queries"},
        },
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
                "field": "tier_hit",
                "orderBy": "1",
                "order": "desc",
                "size": 5,
                "otherBucket": False,
                "missingBucket": False,
            },
        },
    ]
    params = operator._bar_params("Unique queries", horizontal=False)
    params["seriesParams"][0]["type"] = "area"
    params["type"] = "area"
    return _viz(V_TIMELINE, "Query volume over time (unique query_hash, split by tier_hit)",
                "area", aggs, params)


def _dashboard() -> dict:
    specs = [
        (NAV_ID, 0, 0, 48, 6),           # nav bar spans the top
        (V_TIER_HIT, 0, 6, 16, 12),
        (V_TIER_CORRECT, 16, 6, 16, 12),
        (V_REPEAT, 32, 6, 16, 12),
        (V_TIMELINE, 0, 18, 48, 16),
    ]
    panels_json, refs = operator._panels(specs)
    attrs = {
        "title": "Malcolm AI — Telemetry (Agent Introspection)",
        "hits": 0,
        "description": (
            "Agent-introspection view of the malcolm_ai_telemetry-* fact table "
            "(prop-grounding-0709 M3-I2-04): repeat queries by query_hash, which "
            "tier answered (tier_hit), tier correctness where labeled "
            "(tier_correct), and unique-query volume over time. The runtime "
            "companion to the telemetry:query_history retrieval tool. No raw "
            "query text is ever stored or shown — only the query_hash digest."
        ),
        "panelsJSON": panels_json,
        "optionsJSON": json.dumps({"hidePanelTitles": False, "useMargins": True}),
        "version": 1,
        # Time-series; a fixed 30d window aligns with the default ISM retention
        # band so the dashboard opens on data instead of empty.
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
    props = operator._load_template_properties()
    objects = [
        _dashboard(),
        operator.nav_viz(NAV_ID, "Malcolm AI — Telemetry Nav (Introspection)", "introspection"),
        _repeat_queries(),
        _tier_hit_breakdown(),
        _tier_correctness(),
        _query_volume_timeline(),
        # SHARED index-pattern — byte-identical to the operator bundle's, by
        # construction (same generator, same fixed id). See module docstring.
        operator.index_pattern(props),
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
