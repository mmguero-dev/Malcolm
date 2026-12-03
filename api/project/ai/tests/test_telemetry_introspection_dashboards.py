"""Hermetic structural validation of the agent-introspection telemetry bundle.

Issue: prop-grounding-0709 / M3-I2-04.

We cannot import into a live OpenSearch Dashboards here (no cluster, no image
rebuild — that is Phase 3). So this asserts the *structural* guarantees that,
if violated, make the bundle import "succeed" while rendering nothing — the
same guard shape as the M3-I2-03 operator test, plus the one property unique to
this bundle: the shared index-pattern object must be **byte-identical** to the
operator bundle's, so shipping the same object id from two bundles is an
idempotent overwrite, never a conflict.

* old-style ``{"objects": [...], "version": ...}`` envelope with
  ``.objects[0].type == "dashboard"``;
* every object has a stable ``id`` and a fresh, valid ``updated_at`` (the
  ``:585`` freshness gate reads the dashboard's; a stale/missing one is
  *silently skipped*);
* no dangling references — every panel resolves to a shipped object, every
  visualization points at the shared index-pattern id;
* the index-pattern ``title`` is exactly ``malcolm_ai_telemetry-*`` (OQ-003
  underscore guard) with ``timeFieldName == "@timestamp"``;
* **the index-pattern object is byte-identical to the operator bundle's** — one
  logical object, shipped from both, never two conflicting ones;
* **every field a panel touches exists in the M3-I1-01 template mapping** — a
  panel bucketing on an unmapped field renders empty against ``dynamic:strict``;
* the introspection goal fields (``query_hash``, ``tier_hit``, ``tier_correct``,
  ``@timestamp``) are actually visualized.

Plus a drift guard: the committed artifact must equal the generator's output.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

import pytest

from project.ai.tests import telemetry_introspection_dashboards as gen
from project.ai.tests import telemetry_operator_dashboards as operator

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
    assert isinstance(bundle, dict)
    assert isinstance(bundle.get("objects"), list) and bundle["objects"]
    assert "version" in bundle


def test_dashboard_is_first_object(objects: list[dict]):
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
        assert parsed >= datetime(2026, 1, 1, tzinfo=timezone.utc), f"{o['id']}: stale {ts}"


def test_gated_dashboard_timestamp_present(by_id: dict[str, dict]):
    # The object whose .updated_at the :585 freshness gate actually reads.
    dash = by_id[gen.DASH_ID]
    assert _ISO_RE.match(dash["updated_at"])


# --- references: nothing dangling ------------------------------------------


def test_dashboard_panels_have_no_dangling_references(by_id: dict[str, dict]):
    dash = by_id[gen.DASH_ID]
    refs = dash["references"]
    panels = json.loads(dash["attributes"]["panelsJSON"])
    ref_names = {r["name"] for r in refs}

    for panel in panels:
        name = panel["panelRefName"]
        assert name in ref_names, f"panel {name} has no matching reference"
    for r in refs:
        assert r["id"] in by_id, f"dashboard references missing object {r['id']}"
        assert by_id[r["id"]]["type"] == r["type"]

    # nav bar + four introspection panels
    assert len(panels) == 5
    assert len(refs) == 5


def test_visualizations_point_at_shipped_index_pattern(objects: list[dict], by_id: dict[str, dict]):
    assert gen.IP_ID in by_id, "the bundle must ship its own copy of the index-pattern"
    for o in objects:
        if o["type"] != "visualization":
            continue
        # The static nav-bar markdown viz has no index-pattern by design.
        if json.loads(o["attributes"].get("visState", "{}")).get("type") == "markdown":
            continue
        ip_refs = [r for r in o["references"] if r["type"] == "index-pattern"]
        assert ip_refs, f"{o['id']}: no index-pattern reference"
        for r in ip_refs:
            assert r["id"] == gen.IP_ID, f"{o['id']}: dangling index-pattern ref {r['id']}"


# --- ONE index-pattern object: byte-identical to the operator bundle's ------


def test_ships_exactly_one_index_pattern(objects: list[dict]):
    ips = [o for o in objects if o["type"] == "index-pattern"]
    assert len(ips) == 1, "exactly one index-pattern object (no second, conflicting one)"


def test_shared_index_pattern_id_matches_operator_bundle():
    # Not a fork of the id — literally the operator generator's IP_ID.
    assert gen.IP_ID == operator.IP_ID == "malcolm-ai-telemetry-index-pattern"


def test_index_pattern_is_byte_identical_to_operator_bundle(by_id: dict[str, dict]):
    """The two bundles ship the SAME index-pattern object, so the same id from
    both is an idempotent overwrite, never a genuine conflict."""
    intro_ip = by_id[gen.IP_ID]
    operator_committed = json.loads(operator.BUNDLE_PATH.read_text())
    operator_ip = next(o for o in operator_committed["objects"] if o["id"] == operator.IP_ID)
    assert intro_ip == operator_ip, (
        "the introspection bundle's index-pattern must be byte-identical to the "
        "operator bundle's (same id + content), or the two bundles conflict on import"
    )
    # And both are exactly what the shared generator derives from the template.
    assert intro_ip == operator.index_pattern(operator._load_template_properties())


# --- index-pattern identity (OQ-003 guard) ---------------------------------


def test_index_pattern_title_and_time_field(by_id: dict[str, dict]):
    ip = by_id[gen.IP_ID]
    assert ip["attributes"]["title"] == "malcolm_ai_telemetry-*"  # UNDERSCORE
    assert ip["attributes"]["timeFieldName"] == "@timestamp"


def test_index_pattern_fields_are_all_mapped(by_id: dict[str, dict], template_fields: set[str]):
    ip = by_id[gen.IP_ID]
    fields = json.loads(ip["attributes"]["fields"])
    doc_fields = {f["name"] for f in fields if not f["name"].startswith("_")}
    assert doc_fields == template_fields


# --- the highest-value assertion: panel fields exist in the mapping --------


def _fields_referenced_by_viz(viz: dict) -> set[str]:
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


def test_introspection_goal_fields_are_covered(objects: list[dict]):
    """The four panels must visualize the introspection goal's fields."""
    referenced: set[str] = set()
    for o in objects:
        if o["type"] == "visualization":
            referenced |= _fields_referenced_by_viz(o)
    # repeat-queries(query_hash), tier_hit, tier_correct, timeline(@timestamp + query_hash).
    for expected in ("query_hash", "tier_hit", "tier_correct", "@timestamp"):
        assert expected in referenced, f"no panel visualizes {expected}"


# --- drift guard: committed artifact == generator output -------------------


def test_committed_bundle_matches_generator(bundle: dict):
    assert bundle == gen.build_bundle(), (
        "committed dashboards/dashboards/malcolm-ai-telemetry-introspection.json is stale — "
        "regenerate (from api/) with: PYTHONPATH=../scripts python -m project.ai.tests.telemetry_introspection_dashboards --write"
    )
