"""Hermetic structural validation of the operator telemetry dashboard bundle.

Issue: prop-grounding-0709 / M3-I2-03.

We cannot import into a live OpenSearch Dashboards here (no cluster, no image
rebuild — that is Phase 3). So this asserts the *structural* guarantees that,
if violated, make the bundle import "succeed" while rendering nothing:

* the file is valid JSON in the old-style ``{"objects": [...], "version": ...}``
  envelope that ``shared-object-creation.sh:216`` detects and ``:225`` converts,
  with ``.objects[0].type == "dashboard"`` (the 84/85 sibling convention);
* every object has a stable ``id`` and a fresh, valid ``updated_at`` — the
  ``.updated_at`` on the ``dashboard`` object is what the ``:585`` freshness
  gate reads, and a stale/missing one is *silently skipped*;
* no dangling references — every dashboard panel resolves to an object shipped
  in the bundle, and every visualization points at the index-pattern we ship
  (a dangling ref is the classic import failure);
* the index-pattern ``title`` is exactly ``malcolm_ai_telemetry-*`` (the OQ-003
  underscore regression guard) with ``timeFieldName == "@timestamp"``;
* **every field referenced by a panel exists in the M3-I1-01 template
  mapping** — the highest-value assertion: a panel bucketing/metricking on an
  unmapped field renders empty against a ``dynamic: strict`` index.

Plus a drift guard: the committed artifact must equal the generator's output,
so the two cannot silently diverge.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

import pytest

from project.ai.tests import telemetry_operator_dashboards as gen

# --- fixtures --------------------------------------------------------------


@pytest.fixture(scope="module")
def bundle() -> dict:
    assert gen.BUNDLE_PATH.is_file(), f"committed bundle missing: {gen.BUNDLE_PATH}"
    return json.loads(gen.BUNDLE_PATH.read_text())


@pytest.fixture(scope="module")
def objects(bundle: dict) -> list[dict]:
    return bundle["objects"]


@pytest.fixture(scope="module")
def by_id(objects: list[dict]) -> dict[str, dict]:
    return {o["id"]: o for o in objects}


@pytest.fixture(scope="module")
def template_fields() -> set[str]:
    tmpl = json.loads(gen.TEMPLATE_PATH.read_text())
    return set(tmpl["template"]["mappings"]["properties"].keys())


# --- envelope + object identity --------------------------------------------


def test_envelope_is_old_style_object_shape(bundle: dict):
    # shared-object-creation.sh:216 requires exactly this shape to detect + convert.
    assert isinstance(bundle, dict)
    assert isinstance(bundle.get("objects"), list) and bundle["objects"]
    assert "version" in bundle


def test_dashboard_is_first_object(objects: list[dict]):
    # The 84/85 sibling convention; GetDashboardJsonInfo scans for it either way.
    assert objects[0]["type"] == "dashboard"


def test_every_object_has_stable_id_and_type(objects: list[dict]):
    ids = [o["id"] for o in objects]
    assert all(isinstance(i, str) and i for i in ids)
    assert len(ids) == len(set(ids)), "object ids must be unique (fixed => overwrite in place)"
    for o in objects:
        assert o["type"] in {"dashboard", "visualization", "index-pattern"}


_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")


def test_updated_at_is_fresh_and_valid(objects: list[dict]):
    for o in objects:
        ts = o.get("updated_at")
        assert isinstance(ts, str) and _ISO_RE.match(ts), f"{o['id']}: bad updated_at {ts!r}"
        parsed = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        # "Fresh" = beats the EPOCH fallback and the 2024-era sibling timestamps,
        # so the :585 gate imports it on a clean cluster and on re-import bumps.
        assert parsed >= datetime(2026, 1, 1, tzinfo=timezone.utc), f"{o['id']}: stale {ts}"


def test_gated_dashboard_timestamp_present(by_id: dict[str, dict]):
    # This is the object whose .updated_at the :585 freshness gate actually reads.
    dash = by_id[gen.DASH_ID]
    assert _ISO_RE.match(dash["updated_at"])


# --- references: nothing dangling ------------------------------------------


def test_dashboard_panels_have_no_dangling_references(by_id: dict[str, dict]):
    dash = by_id[gen.DASH_ID]
    refs = dash["references"]
    panels = json.loads(dash["attributes"]["panelsJSON"])
    ref_names = {r["name"] for r in refs}

    # Every panel's panelRefName resolves to a reference, and every such
    # reference resolves to an object shipped in this bundle.
    for panel in panels:
        name = panel["panelRefName"]
        assert name in ref_names, f"panel {name} has no matching reference"
    for r in refs:
        assert r["id"] in by_id, f"dashboard references missing object {r['id']}"
        assert by_id[r["id"]]["type"] == r["type"]

    # The nav bar + five operator panels are all present.
    assert len(panels) == 6
    assert len(refs) == 6


def test_visualizations_point_at_shipped_index_pattern(objects: list[dict], by_id: dict[str, dict]):
    assert gen.IP_ID in by_id, "the bundle must ship its own index-pattern object"
    for o in objects:
        if o["type"] != "visualization":
            continue
        # The nav-bar markdown viz is static (links only) and has no
        # index-pattern by design; every DATA visualization must reference one.
        if json.loads(o["attributes"].get("visState", "{}")).get("type") == "markdown":
            continue
        ip_refs = [r for r in o["references"] if r["type"] == "index-pattern"]
        assert ip_refs, f"{o['id']}: no index-pattern reference"
        for r in ip_refs:
            assert r["id"] == gen.IP_ID, f"{o['id']}: dangling index-pattern ref {r['id']}"


# --- index-pattern identity (OQ-003 guard) ---------------------------------


def test_index_pattern_title_and_time_field(by_id: dict[str, dict]):
    ip = by_id[gen.IP_ID]
    # UNDERSCORE, not hyphen — the OQ-003 regression guard.
    assert ip["attributes"]["title"] == "malcolm_ai_telemetry-*"
    assert ip["attributes"]["timeFieldName"] == "@timestamp"


def test_index_pattern_fields_are_all_mapped(by_id: dict[str, dict], template_fields: set[str]):
    ip = by_id[gen.IP_ID]
    fields = json.loads(ip["attributes"]["fields"])
    doc_fields = {f["name"] for f in fields if not f["name"].startswith("_")}
    # Every real (non-meta) field the pattern advertises comes from the template.
    assert doc_fields == template_fields


# --- the highest-value assertion: panel fields exist in the mapping --------


def _fields_referenced_by_viz(viz: dict) -> set[str]:
    """Every field a visualization touches: visState agg fields + KQL query fields."""
    found: set[str] = set()
    vis_state = json.loads(viz["attributes"]["visState"])
    for agg in vis_state.get("aggs", []):
        field = agg.get("params", {}).get("field")
        if field:
            found.add(field)
    top_field = vis_state.get("params", {}).get("field")
    if top_field:
        found.add(top_field)
    ss = json.loads(viz["attributes"]["kibanaSavedObjectMeta"]["searchSourceJSON"])
    kql = ss.get("query", {}).get("query", "") or ""
    found.update(re.findall(r"([A-Za-z_@][\w.]*)\s*:", kql))
    return found


def test_every_panel_field_exists_in_template_mapping(objects: list[dict], template_fields: set[str]):
    referenced: set[str] = set()
    for o in objects:
        if o["type"] == "visualization":
            referenced |= _fields_referenced_by_viz(o)
    assert referenced, "expected at least one field-referencing panel"
    unmapped = referenced - template_fields
    assert not unmapped, (
        f"panels reference field(s) absent from the M3-I1-01 mapping "
        f"(would render empty against dynamic:strict): {sorted(unmapped)}"
    )


def test_operator_goal_fields_are_covered(objects: list[dict]):
    """The five operator panels must actually visualize the goal's fields."""
    referenced: set[str] = set()
    for o in objects:
        if o["type"] == "visualization":
            referenced |= _fields_referenced_by_viz(o)
    # tool volume, HITL override, error stalls, latency-by-model, timeline (+split).
    for expected in ("tool_name", "user_decision", "outcome", "duration_ms", "model_id", "@timestamp"):
        assert expected in referenced, f"no panel visualizes {expected}"


# --- drift guard: committed artifact == generator output -------------------


def test_committed_bundle_matches_generator(bundle: dict):
    assert bundle == gen.build_bundle(), (
        "committed dashboards/dashboards/malcolm-ai-telemetry-operator.json is stale — "
        "regenerate (from api/) with: PYTHONPATH=../scripts python -m project.ai.tests.telemetry_operator_dashboards --write"
    )
