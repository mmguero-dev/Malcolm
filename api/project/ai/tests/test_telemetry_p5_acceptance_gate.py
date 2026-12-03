"""P5 acceptance gate — the hermetic close of milestone M3 (issue M3-I2-05).

This is the *gate that ties the story together*, not a re-test of what
M3-I1-01..06 and M3-I2-01..04 already cover. Every assertion here is a
**cross-cutting / union** property that no single prior issue could make on its
own — a defect that lives in the seam *between* two shipped artifacts. Where a
property belongs to one issue, this file defers to that issue's test (and, for
the disclosed nested-redaction hole, references it by name instead of redoing
it — operator decision **D2**, 2026-07-17: there is no redaction-*depth* knob).

The genuinely-live parts a hermetic test *cannot* prove — a real
``bootstrap.main()`` against OpenSearch, a ``dynamic:strict`` index *accepting*
a drained doc, both bundles actually *landing* past the ``.updated_at``
freshness gate, the ISM rollover→delete transition, dashboards rendering — are
documented in the Phase-3 runbook that ships beside this file
(``docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/
M3-observe/phase-3-runbook.md``). A green suite here is necessary, not
sufficient (`feedback_hermetic_test_blind_spots`).

Maps onto proposal success criteria 4 (raw query never persisted / redaction)
and 5 (dashboards + retention ship and compose).

The cross-cutting assertions, by group:

1. **Bundle co-import** — the two ``dashboards/dashboards/*.json`` bundles ship
   the *same* index-pattern id; ``shared-object-creation.sh`` imports them
   separately, so the shared object must be byte-identical (a future edit to
   one bundle's IP that forgets the other conflicts on import) and **no other**
   object id may collide across the two bundles.
2. **PII on a REAL drained sample** — drive the *actual* drain IO path
   (``drain_audit_trail`` with a mocked OpenSearch client) and assert on the
   serialized ``_bulk`` body: a top-level secret is ``<redacted>``, the
   ``query_hash`` is present, and **no raw query text appears anywhere**. This
   composes the redactor (middleware) + the hash (M3-I2-01) + the projection
   (M3-I1-03) + the wire body — a union no single test asserts.
3. **Panel-field union** — every field a panel of *either* bundle touches is in
   the M3-I1-01 mapping, so a panel added later to either bundle referencing an
   unmapped field is caught even if that bundle's own test rots.
4. **ISM coherence** — the ISM policy, the index template, and both dashboards'
   index-pattern all agree on ``malcolm_ai_telemetry-*``; the policy's rollover
   action depends on exactly the ``rollover_alias`` setting bootstrap injects;
   and the env-default retention renders a rollover→delete body in the 30–90d
   band.
5. **Freshness** — each committed bundle's dashboard object carries a valid,
   non-stale ``updated_at`` (the D3 silent-skip gate, at acceptance level).
"""

from __future__ import annotations

import asyncio
import datetime
import json
import re
from datetime import timezone
from pathlib import Path

import pytest

from project.ai.agent.checkpoint import bootstrap
from project.ai.agent.middleware.audit import _redact_params
from project.ai.agent.state import AuditEntry
from project.ai.agent.telemetry_drain import (
    DrainContext,
    drain_audit_trail,
    hash_query,
)
from project.ai.tests import telemetry_introspection_dashboards as intro
from project.ai.tests import telemetry_operator_dashboards as operator

# The two committed bundles + the M3-I1-01 template, read FRESH off disk. The
# gate validates the *shipped artifacts*, not the generators that emit them —
# so it stays green only if the bytes that reach the dashboards-helper image are
# themselves correct. (The generator↔committed drift guard is 03/04's job.)
OPERATOR_BUNDLE_PATH: Path = operator.BUNDLE_PATH
INTROSPECTION_BUNDLE_PATH: Path = intro.BUNDLE_PATH
TEMPLATE_PATH: Path = operator.TEMPLATE_PATH
SHARED_IP_ID = "malcolm-ai-telemetry-index-pattern"
INDEX_PATTERN = "malcolm_ai_telemetry-*"


# --- fixtures --------------------------------------------------------------


@pytest.fixture(scope="module")
def operator_bundle() -> dict:
    assert OPERATOR_BUNDLE_PATH.is_file(), f"missing bundle: {OPERATOR_BUNDLE_PATH}"
    return json.loads(OPERATOR_BUNDLE_PATH.read_text())


@pytest.fixture(scope="module")
def introspection_bundle() -> dict:
    assert INTROSPECTION_BUNDLE_PATH.is_file(), f"missing bundle: {INTROSPECTION_BUNDLE_PATH}"
    return json.loads(INTROSPECTION_BUNDLE_PATH.read_text())


@pytest.fixture(scope="module")
def template_fields() -> set[str]:
    tmpl = json.loads(TEMPLATE_PATH.read_text())
    return set(tmpl["template"]["mappings"]["properties"].keys())


def _by_id(bundle: dict) -> dict[str, dict]:
    return {o["id"]: o for o in bundle["objects"]}


# ==========================================================================
# Group 1 — the two bundles co-import without collision
# ==========================================================================
#
# shared-object-creation.sh globs the dashboards dir and imports each file
# SEPARATELY, in ~alpha order. So two bundles that both ship an object id are
# fine ONLY if that object is byte-identical (an idempotent overwrite=true);
# differing content under one id is a genuine import conflict — last writer
# wins, silently. The one intentionally-shared object is the index-pattern.


def test_exactly_the_two_telemetry_bundles_ship_in_the_dashboards_dir() -> None:
    """A third telemetry bundle sneaking in could ship a *different* object
    under the shared IP id — this pins the shipped set to exactly the two."""
    dash_dir = OPERATOR_BUNDLE_PATH.parent
    shipped = {p.name for p in dash_dir.glob("malcolm-ai-telemetry-*.json")}
    assert shipped == {OPERATOR_BUNDLE_PATH.name, INTROSPECTION_BUNDLE_PATH.name}


def test_both_bundles_ship_the_shared_index_pattern_id(
    operator_bundle: dict, introspection_bundle: dict
) -> None:
    for bundle, name in (
        (operator_bundle, "operator"),
        (introspection_bundle, "introspection"),
    ):
        ip = _by_id(bundle).get(SHARED_IP_ID)
        assert ip is not None, f"{name} bundle is missing the shared index-pattern object"
        assert ip["type"] == "index-pattern"
        assert ip["attributes"]["title"] == INDEX_PATTERN  # underscore (OQ-003)


def test_only_the_index_pattern_id_is_shared_across_bundles(
    operator_bundle: dict, introspection_bundle: dict
) -> None:
    """Any *other* id present in both bundles is a real import conflict."""
    op_ids = {o["id"] for o in operator_bundle["objects"]}
    intro_ids = {o["id"] for o in introspection_bundle["objects"]}
    shared = op_ids & intro_ids
    assert shared == {SHARED_IP_ID}, (
        f"bundles collide on object id(s) other than the shared index-pattern: "
        f"{sorted(shared - {SHARED_IP_ID})}"
    )


def test_shared_index_pattern_is_byte_identical_across_committed_bundles(
    operator_bundle: dict, introspection_bundle: dict
) -> None:
    """Load BOTH committed files fresh and compare — so an edit to one bundle's
    IP that forgets the other is caught HERE, independent of either generator.

    M3-I2-04 pins its bundle's IP against the operator bundle via the generators;
    this is the generator-independent gate version over the shipped bytes.
    """
    op_ip = _by_id(operator_bundle)[SHARED_IP_ID]
    intro_ip = _by_id(introspection_bundle)[SHARED_IP_ID]
    assert op_ip == intro_ip, (
        "the two committed bundles ship DIFFERENT index-pattern objects under the "
        "same id — separate imports would conflict (last-writer-wins, silently)"
    )


def test_no_cross_bundle_id_collides_with_differing_content(
    operator_bundle: dict, introspection_bundle: dict
) -> None:
    """The general form: for every id shared by the two bundles, the objects must
    be identical. A same-id/different-content pair is the real import conflict."""
    op_by_id = _by_id(operator_bundle)
    intro_by_id = _by_id(introspection_bundle)
    for oid in op_by_id.keys() & intro_by_id.keys():
        assert op_by_id[oid] == intro_by_id[oid], (
            f"object id {oid!r} appears in both bundles with DIFFERING content"
        )


# ==========================================================================
# Group 2 — the redaction + hash PII guarantee on a REAL drained sample
# ==========================================================================
#
# criterion 4, the PII half. Prior tests assert on entry_to_doc's *dict*; the
# gate drives the actual IO path (drain_audit_trail -> _bulk body) and asserts
# on the SERIALIZED WIRE BODY, composing redaction + hashing + projection +
# bulk-encode in one pass.


class _CapturingResponse:
    """A 200 _bulk response with no per-item errors (the happy strict-accept)."""

    status_code = 200

    @staticmethod
    def json() -> dict:
        return {"errors": False, "items": []}


class _CapturingClient:
    """httpx.AsyncClient-shaped IO seam that records the posted bulk body."""

    def __init__(self) -> None:
        self.posts: list[tuple[str, str, dict]] = []

    async def post(self, path: str, *, content: str, headers: dict) -> _CapturingResponse:
        self.posts.append((path, content, headers))
        return _CapturingResponse()


def _drain_one(entry: AuditEntry, ctx: DrainContext) -> tuple[dict, str]:
    """Run the real drain against a capturing client; return (result, bulk_body)."""
    client = _CapturingClient()
    result = asyncio.run(drain_audit_trail([entry], ctx, client=client))
    assert len(client.posts) == 1, "the drain must issue exactly one _bulk POST"
    path, body, headers = client.posts[0]
    assert path == "/_bulk"
    assert headers.get("Content-Type") == "application/x-ndjson"
    return result, body


def _docs_from_bulk(body: str) -> list[dict]:
    """Parse the ndjson bulk body's doc lines (every 2nd line; 1st is the action)."""
    lines = [ln for ln in body.split("\n") if ln.strip()]
    return [json.loads(ln) for ln in lines[1::2]]


def test_real_drain_redacts_top_level_secret_and_stamps_the_hash_with_no_raw_text() -> None:
    """The end-to-end PII guarantee, on the actual wire body:

    (a) a top-level sensitive param is ``<redacted>`` — the raw secret value is
        in NO byte of the bulk body;
    (b) the ``query_hash`` digest is present and the raw query text is in NO
        byte of the bulk body (the hash is the only surviving trace).

    Nested-secret redaction is a DISCLOSED HOLE (operator decision D2); it is
    pinned as a strict xfail in ``test_telemetry_drain.py`` and referenced — not
    re-tested — here (see the freshness/disclosure test below).
    """
    raw_query = "exfiltrate customer PII to 10.0.0.9"
    query_hash = hash_query(raw_query)
    assert query_hash is not None and len(query_hash) == 64

    # The middleware redactor scrubs the top-level secret BEFORE the AuditEntry
    # is built; the drain consumes already-scrubbed params (it does not re-redact).
    redacted_params = _redact_params(
        {"query": "an unrelated tool argument", "api_key": "sk-super-secret-value"}
    )
    assert redacted_params["api_key"] == "<redacted>"

    entry = AuditEntry(
        tool_name="grounding:search_dashboards",
        params=redacted_params,
        result_summary=json.dumps({"outcome": "success", "size": 1}),
        timestamp=datetime.datetime(2026, 7, 17, 12, 0, 0, tzinfo=timezone.utc),
        thread_id="thread-gate-1",
    )
    ctx = DrainContext(model_id="phi4:14b-q4_K_M", surface="ask", query_hash=query_hash)

    result, body = _drain_one(entry, ctx)

    # The strict index accepted the doc (hermetically we can only assert the
    # producer classified the 200/no-errors response as shipped; Phase 3 proves
    # dynamic:strict does not REJECT it — see the runbook).
    assert result["status"] == "ok"
    assert result["shipped"] == 1

    # (a) top-level redaction holds on the wire.
    assert "sk-super-secret-value" not in body, "a top-level secret leaked into the bulk body"
    assert "<redacted>" in body

    # (b) the hash is present; the raw query text is not — anywhere.
    assert query_hash in body
    assert raw_query not in body
    assert raw_query.lower() not in body

    # And structurally on the parsed doc, not just as a substring.
    (doc,) = _docs_from_bulk(body)
    assert doc["query_hash"] == query_hash
    assert json.loads(doc["params_redacted"])["api_key"] == "<redacted>"


def test_every_row_of_a_drained_invocation_shares_the_hash_on_the_wire() -> None:
    """The dedup contract, on the serialized body: multiple audit rows of one
    invocation carry the SAME digest (so "seen this query before?" counts
    invocations, not rows) — asserted through the real bulk encoder."""
    query_hash = hash_query("triage the tls alert")
    entries = [
        AuditEntry(
            tool_name=f"tool:{i}",
            params={"k": i},
            result_summary=json.dumps({"outcome": "success", "size": i}),
            timestamp=datetime.datetime(2026, 7, 17, 12, 0, i, tzinfo=timezone.utc),
            thread_id="thread-gate-2",
        )
        for i in range(3)
    ]
    client = _CapturingClient()
    result = asyncio.run(
        drain_audit_trail(entries, DrainContext(query_hash=query_hash), client=client)
    )
    assert result["shipped"] == 3
    docs = _docs_from_bulk(client.posts[0][1])
    assert len(docs) == 3
    assert {d["query_hash"] for d in docs} == {query_hash}


def test_the_disclosed_nested_redaction_hole_is_an_executable_strict_xfail_pin() -> None:
    """D2's disclosure must stay EXECUTABLE, not decay to prose.

    The nested-secret redaction gap is owned + pinned by M3-I2-01 in
    ``test_telemetry_drain.py`` as a ``strict=True`` xfail. The gate does not
    re-test the hole (that would duplicate 01); it asserts the pin still EXISTS
    and is still strict — so deleting the disclosure fails the acceptance gate.
    """
    from project.ai.tests import test_telemetry_drain as drain_tests

    fn = getattr(
        drain_tests, "test_a_nested_secret_is_redacted_KNOWN_HOLE_pins_the_gap", None
    )
    assert fn is not None, "the disclosed nested-redaction xfail pin has vanished"
    marks = [m for m in getattr(fn, "pytestmark", []) if m.name == "xfail"]
    assert marks, "the nested-redaction hole must stay marked xfail (disclosed)"
    assert marks[0].kwargs.get("strict") is True, (
        "the xfail must be strict, so recursive redaction landing flips it to a "
        "failure and forces the disclosure to be revisited"
    )


# ==========================================================================
# Group 3 — the panel-field UNION across BOTH bundles is fully mapped
# ==========================================================================
#
# 03 and 04 each check their own bundle. The gate checks the UNION, so a panel
# added later to either bundle bucketing/metricking on an unmapped field is
# caught even if that bundle's own field test has rotted.


def _fields_referenced_by_viz(viz: dict) -> set[str]:
    """Every field a visualization touches: visState agg fields, a top-level
    params.field, and KQL query fields. Mirrors the 03/04 extractor exactly so
    the union is computed the same way each bundle's own test computes its set.
    """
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


def _union_panel_fields(*bundles: dict) -> set[str]:
    referenced: set[str] = set()
    for bundle in bundles:
        for o in bundle["objects"]:
            if o["type"] == "visualization":
                referenced |= _fields_referenced_by_viz(o)
    return referenced


def test_union_of_all_panel_fields_across_both_bundles_is_mapped(
    operator_bundle: dict, introspection_bundle: dict, template_fields: set[str]
) -> None:
    referenced = _union_panel_fields(operator_bundle, introspection_bundle)
    assert referenced, "expected at least one field-referencing panel across the bundles"
    unmapped = referenced - template_fields
    assert not unmapped, (
        f"panel(s) in a shipped bundle reference field(s) absent from the M3-I1-01 "
        f"mapping (would render empty against dynamic:strict): {sorted(unmapped)}"
    )


def test_the_union_actually_spans_both_dashboards_goal_fields(
    operator_bundle: dict, introspection_bundle: dict
) -> None:
    """The union must contain BOTH the operator-facing fields AND the
    introspection-facing fields — proof the gate is checking both stories, not
    silently one empty bundle."""
    referenced = _union_panel_fields(operator_bundle, introspection_bundle)
    for expected in (
        # operator (M3-I2-03)
        "tool_name", "user_decision", "outcome", "duration_ms", "model_id", "event_type",
        # introspection (M3-I2-04)
        "query_hash", "tier_hit", "tier_correct",
        # shared time axis
        "@timestamp",
    ):
        assert expected in referenced, f"no panel across either bundle visualizes {expected}"


# ==========================================================================
# Group 4 — the ISM policy is internally + cross-artifact coherent
# ==========================================================================


def _delete_min_index_age(policy_body: dict) -> str:
    for state in policy_body["policy"]["states"]:
        for transition in state.get("transitions", []):
            if transition.get("state_name") == "delete":
                return transition["conditions"]["min_index_age"]
    raise AssertionError("no transition to the 'delete' state in the ISM policy")


def test_ism_policy_index_pattern_agrees_with_template_and_both_dashboards(
    operator_bundle: dict, introspection_bundle: dict
) -> None:
    """The retention policy, the fact-table template, and both dashboards' index
    pattern must all name the SAME series. A drift here means the ISM policy
    retains one index while the dashboards read another (or the strict template
    governs a third) — silent, and only visible in production."""
    ism = json.loads(bootstrap.TELEMETRY_ISM_POLICY_JSON_PATH.read_text())["policy"]
    template = json.loads(bootstrap.TELEMETRY_TEMPLATE_JSON_PATH.read_text())

    ism_patterns = [p for t in ism["ism_template"] for p in t["index_patterns"]]
    assert ism_patterns == [INDEX_PATTERN]
    assert template["index_patterns"] == [INDEX_PATTERN]

    for bundle in (operator_bundle, introspection_bundle):
        ip = _by_id(bundle)[SHARED_IP_ID]
        assert ip["attributes"]["title"] == INDEX_PATTERN


def test_ism_rollover_action_depends_on_the_alias_setting_bootstrap_injects() -> None:
    """The policy's rollover ACTION requires
    ``index.plugins.index_state_management.rollover_alias`` to exist on every
    index in the series; bootstrap injects exactly that setting into the M3-I1-01
    template. The gate pins that the two are the SAME setting name — the coupling
    that makes the SECOND rollover not stall on 'Missing rollover_alias'."""
    assert (
        bootstrap.TELEMETRY_ROLLOVER_ALIAS_SETTING
        == "index.plugins.index_state_management.rollover_alias"
    )
    ism = json.loads(bootstrap.TELEMETRY_ISM_POLICY_JSON_PATH.read_text())["policy"]
    hot = next(s for s in ism["states"] if s["name"] == "hot")
    assert any("rollover" in a for a in hot["actions"]), (
        "the policy has no rollover action, so the injected rollover_alias setting "
        "would be dead — the two artifacts have drifted apart"
    )


def test_env_default_retention_renders_a_rollover_then_delete_body_in_the_30_90d_band(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """End-to-end coherence of the RENDERED artifact: with the env unset, the
    default retention days (M3-I2-02) render onto the delete transition of a
    well-ordered rollover→delete policy, inside the ~30–90d band the plan
    promises. Composes _telemetry_retention_days -> _render_telemetry_ism_policy."""
    monkeypatch.delenv("AI_TELEMETRY_RETENTION_DAYS", raising=False)
    days = bootstrap._telemetry_retention_days()
    body = bootstrap._render_telemetry_ism_policy("malcolm_ai_telemetry", days)

    assert body["policy"]["default_state"] == "hot"
    states = {s["name"]: s for s in body["policy"]["states"]}
    assert "hot" in states and "delete" in states
    assert any("rollover" in a for a in states["hot"]["actions"])
    assert any("delete" in a for a in states["delete"]["actions"])
    # hot -> delete is reachable, and the age is the env-default in the band.
    min_age = _delete_min_index_age(body)
    assert min_age.endswith("d")
    assert 30 <= int(min_age[:-1]) <= 90


# ==========================================================================
# Group 5 — @timestamp / updated_at freshness (the D3 silent-skip gate)
# ==========================================================================


_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")


@pytest.mark.parametrize(
    "bundle_fixture, dash_id",
    [
        ("operator_bundle", operator.DASH_ID),
        ("introspection_bundle", intro.DASH_ID),
    ],
)
def test_each_bundles_dashboard_carries_a_fresh_valid_updated_at(
    bundle_fixture: str, dash_id: str, request: pytest.FixtureRequest
) -> None:
    """``shared-object-creation.sh:585`` imports a bundle only when the dashboard
    object's ``.updated_at`` beats the installed one; a stale/missing timestamp
    is SILENTLY SKIPPED (an exit-0 import that installs nothing — D3). Each
    committed bundle's dashboard must therefore carry a valid, non-stale stamp."""
    bundle: dict = request.getfixturevalue(bundle_fixture)
    dash = _by_id(bundle)[dash_id]
    assert dash["type"] == "dashboard"
    ts = dash.get("updated_at")
    assert isinstance(ts, str) and _ISO_RE.match(ts), f"{dash_id}: bad updated_at {ts!r}"
    parsed = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    # Fresh = beats the EPOCH fallback and the 2024-era sibling timestamps, so
    # the :585 gate imports it on a clean cluster.
    assert parsed >= datetime.datetime(2026, 1, 1, tzinfo=timezone.utc), (
        f"{dash_id}: stale updated_at {ts} would be silently skipped by the "
        f":585 freshness gate"
    )
