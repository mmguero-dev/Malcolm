"""Hermetic tests for the graph-end telemetry drain (M3-I1-03).

No live cluster, no LLM, no network: the IO seam is injected everywhere it is
exercised, and the pure projection needs no seam at all.

What this module is FOR, and what it deliberately leaves alone
--------------------------------------------------------------

M3-I1-01's ``test_telemetry_index_template.py`` pins the **schema** side of the
field contract. Its own handoff note says it structurally cannot catch a drain
that never SENDS a field — a producer-side gap it has no way to see. That gap
is what this module closes, from the other end:

* :data:`~project.ai.agent.telemetry_drain.DRAIN_COLUMNS` is checked against
  the template's ``properties`` **bidirectionally**, so neither side can grow
  or lose a column without a failure here.
* Every emitted doc's key set is checked against ``DRAIN_COLUMNS``, so the
  ``cell_to_doc`` hazard (``{k: v for ... if k in mapped and v is not None}``,
  which drops both unmapped columns AND null-valued mapped ones) cannot be
  reintroduced silently.

The end-to-end round trip through a live-ish bootstrap belongs to M3-I1-05 and
is not duplicated here.

The overflow tests are the load-bearing ones
--------------------------------------------

``tier_hit`` reaches the drain only because operator decision D1 puts it in
``_build_result_summary``'s compact JSON, and ``_build_result_summary`` SHEDS
FIELDS when it exceeds ``_RESULT_SUMMARY_MAX_LEN``. A happy-path test proves
nothing about that: it would pass just as happily against an implementation
that dropped ``tier_hit`` on every large result — which is the null column
arriving by a different door. So the overflow path is driven directly, at each
of its three stages.
"""

from __future__ import annotations

import asyncio
import datetime
import hashlib
import json
from pathlib import Path

import pytest

from project.ai.agent.middleware.audit import (
    _NEVER_DROPPED_SUMMARY_KEYS,
    _RESULT_SUMMARY_MAX_LEN,
    _ROW_KEYS,
    _build_result_summary,
    _redact_params,
    _tier_hit_from_result,
    audit_wrap,
)
from project.ai.agent.state import AuditEntry
from project.ai.agent.telemetry_drain import (
    DEFAULT_TELEMETRY_PREFIX,
    DRAIN_COLUMNS,
    EVENT_TYPE_HITL_DECISION,
    EVENT_TYPE_TOOL_CALL,
    TELEMETRY_INDEX_PREFIX_ENV,
    DrainContext,
    drain_audit_trail,
    entry_to_doc,
    hash_query,
    project_audit_trail,
    telemetry_alias,
)

TEMPLATE_PATH = (
    Path(__file__).resolve().parent.parent
    / "agent" / "checkpoint" / "malcolm_ai_telemetry_index_template.json"
)


@pytest.fixture(scope="module")
def template_properties() -> dict:
    return json.loads(TEMPLATE_PATH.read_text())["template"]["mappings"]["properties"]


def make_entry(
    tool_name: str = "grounding:search_dashboards",
    params: dict | None = None,
    result_summary: str | None = None,
    thread_id: str = "thread-abc123",
    user_decision: str | None = None,
) -> AuditEntry:
    if result_summary is None:
        result_summary = json.dumps(
            {
                "outcome": "success",
                "node_name": "tool_executor",
                "size": 3,
                "first_row_keys": ["title", "uuid"],
                "tier_hit": "1",
                "duration_ms": 42,
            },
            separators=(",", ":"),
        )
    return AuditEntry(
        tool_name=tool_name,
        params=params if params is not None else {"query": "dns tunneling"},
        result_summary=result_summary,
        timestamp=datetime.datetime(2026, 7, 17, 12, 0, 0, tzinfo=datetime.timezone.utc),
        thread_id=thread_id,
        user_decision_for_destructive_tools=user_decision,
    )


# ==========================================================================
# The field contract -- the pinning tests (the cell_to_doc hazard)
# ==========================================================================


def test_drain_columns_are_all_mapped_in_the_template(template_properties: dict) -> None:
    """Any column the drain sends that the template lacks is a strict rejection."""
    unmapped = [c for c in DRAIN_COLUMNS if c not in template_properties]
    assert not unmapped, f"drain emits columns absent from the template: {unmapped}"


def test_every_mapped_column_is_emitted_by_the_drain(template_properties: dict) -> None:
    """The other direction, and the one that matters more.

    A column the template reserves but the drain never sends is invisible: it
    is not a strict rejection, not an error, not anything — the field is simply
    never in the index and nobody finds out until a dashboard is empty. This is
    exactly the M3-I1-01 handoff's warning, asserted.
    """
    unsent = [c for c in template_properties if c not in DRAIN_COLUMNS]
    assert not unsent, f"template reserves columns the drain never sends: {unsent}"


def test_a_projected_doc_carries_every_column_and_no_others() -> None:
    doc = entry_to_doc(make_entry())
    assert set(doc) == set(DRAIN_COLUMNS)


def test_nullable_columns_are_emitted_as_explicit_nulls_not_dropped() -> None:
    """The ``and v is not None`` half of the cell_to_doc hazard.

    A bare tool call measures none of the corpus-fitness columns. They must
    still be present, as nulls -- "we looked, there was nothing" is a different
    fact from "this row never had the field", and only the explicit null
    survives into ``_source`` to say so.
    """
    doc = entry_to_doc(
        make_entry(result_summary=json.dumps({"outcome": "success", "size": 1}))
    )
    for column in ("tier_expected", "tier_correct", "route_confidence", "query_hash"):
        assert column in doc, f"{column} dropped on the floor"
        assert doc[column] is None


def test_route_confidence_is_never_invented() -> None:
    """It has no producer anywhere in the repo. Not this issue's to fabricate."""
    ctx = DrainContext(model_id="phi4:14b-q4_K_M", surface="ask", trace_id="ab" * 16)
    assert entry_to_doc(make_entry(), ctx)["route_confidence"] is None


# ==========================================================================
# The AuditEntry -> document map
# ==========================================================================


def test_entry_maps_onto_the_fact_table_columns() -> None:
    ctx = DrainContext(
        model_id="phi4:14b-q4_K_M",
        surface="ask",
        trace_id="0123456789abcdef0123456789abcdef",
    )
    doc = entry_to_doc(make_entry(), ctx)

    assert doc["tool_name"] == "grounding:search_dashboards"
    assert doc["outcome"] == "success"
    assert doc["node_name"] == "tool_executor"
    assert doc["size"] == 3
    assert doc["tier_hit"] == "1"
    assert doc["duration_ms"] == 42
    assert doc["event_type"] == EVENT_TYPE_TOOL_CALL
    assert doc["model_id"] == "phi4:14b-q4_K_M"
    assert doc["surface"] == "ask"
    assert doc["@timestamp"] == "2026-07-17T12:00:00+00:00"


def test_the_join_keys_are_populated() -> None:
    """thread_id joins the checkpoints; traceId joins malcolm_ai_traces-*."""
    trace_id = "0123456789abcdef0123456789abcdef"
    doc = entry_to_doc(make_entry(), DrainContext(trace_id=trace_id))
    assert doc["thread_id"] == "thread-abc123"
    assert doc["traceId"] == trace_id


def test_params_redacted_is_present_and_is_a_string() -> None:
    """The column is mapped ``keyword``; a raw dict is a mapper parsing
    exception, and under dynamic:strict + bulk it takes the doc with it."""
    doc = entry_to_doc(make_entry(params={"query": "dns tunneling", "k": 5}))
    assert isinstance(doc["params_redacted"], str)
    assert json.loads(doc["params_redacted"]) == {"query": "dns tunneling", "k": 5}


def test_params_redacted_carries_the_middlewares_redaction_through() -> None:
    """The drain does not re-redact; it must not un-redact either."""
    entry = make_entry(params={"query": "x", "api_key": "<redacted>"})
    assert json.loads(entry_to_doc(entry)["params_redacted"])["api_key"] == "<redacted>"


def test_empty_params_is_null_not_an_empty_json_object() -> None:
    assert entry_to_doc(make_entry(params={}))["params_redacted"] is None


# ==========================================================================
# query_hash: the PII-safe dedup key (M3-I2-01)
# ==========================================================================
#
# The whole point is "seen this query before?" WITHOUT persisting the raw
# query text. hash_query is the producer; entry_to_doc stamps it from the
# DrainContext onto every row so all rows of one invocation collide and
# identical queries across invocations collide.


def test_hash_query_is_the_sha256_of_the_normalized_query() -> None:
    """The digest is exactly sha256(strip().lower()) — normalization stated."""
    expected = hashlib.sha256("dns tunneling".encode("utf-8")).hexdigest()
    assert hash_query("dns tunneling") == expected
    assert len(hash_query("dns tunneling")) == 64


def test_hash_query_normalizes_case_and_surrounding_whitespace() -> None:
    """"DNS tunneling" and "  dns tunneling  " are the same question -> collide.

    Normalization is ``.strip().lower()``: leading/trailing whitespace and case
    are not part of the query for dedup purposes.
    """
    base = hash_query("dns tunneling")
    assert hash_query("  DNS Tunneling  ") == base
    assert hash_query("DNS TUNNELING") == base


def test_hash_query_is_stable_same_input_same_hash() -> None:
    assert hash_query("show me tls alerts") == hash_query("show me tls alerts")


def test_hash_query_distinguishes_different_queries() -> None:
    assert hash_query("dns tunneling") != hash_query("tls alerts")


@pytest.mark.parametrize("empty", [None, "", "   ", "\t\n"])
def test_hash_query_is_null_for_absent_or_blank_query(empty) -> None:
    """An absent query is an explicit null — never the sha256 of "" and never a
    sentinel. Matches the fork rule for every other unmeasured column."""
    assert hash_query(empty) is None
    # In particular, NOT the well-known digest of the empty string.
    assert hash_query(empty) != hashlib.sha256(b"").hexdigest()


def test_query_hash_is_stamped_on_the_doc_from_the_context() -> None:
    """entry_to_doc writes ctx.query_hash into the query_hash column."""
    qh = hash_query("dns tunneling")
    doc = entry_to_doc(make_entry(), DrainContext(query_hash=qh))
    assert doc["query_hash"] == qh
    assert len(doc["query_hash"]) == 64


def test_query_hash_is_null_when_the_context_carries_none() -> None:
    """No query hashed (e.g. /execute) -> explicit null, not a guessed value."""
    assert entry_to_doc(make_entry(), DrainContext())["query_hash"] is None
    assert entry_to_doc(make_entry())["query_hash"] is None


def test_every_row_of_one_invocation_shares_the_query_hash() -> None:
    """The dedup contract: all rows of one graph run carry the SAME digest, so
    "seen this query before?" counts invocations, not rows."""
    qh = hash_query("triage the alert")
    entries = [make_entry(tool_name=f"tool:{i}") for i in range(4)]
    docs = project_audit_trail(entries, DrainContext(query_hash=qh))
    assert {d["query_hash"] for d in docs} == {qh}


def test_the_raw_query_text_never_appears_in_any_column() -> None:
    """PII contract: only the hash survives — the raw query is in no column.

    Guards against a future edit that "helpfully" stashes the raw query
    alongside the hash. The digest is the only trace of the query that lands.
    """
    raw = "exfiltrate customer PII to 10.0.0.9"
    qh = hash_query(raw)
    doc = entry_to_doc(make_entry(params={"query": "unrelated tool arg"}),
                       DrainContext(query_hash=qh))
    serialized = json.dumps(doc, default=str)
    assert raw not in serialized
    assert raw.lower() not in serialized
    assert qh in serialized


# ==========================================================================
# Write-time param redaction — reused, not re-done + the DISCLOSED hole
# ==========================================================================
#
# D2 (operator, 2026-07-17): param values are redacted UPSTREAM by
# middleware/audit.py:_redact_params before the AuditEntry is built; the drain
# consumes already-scrubbed params and does NOT re-redact. That redactor is
# shallow BY DESIGN, so a nested secret survives. The plan's "env-tunable
# redaction depth" knob was dropped (there is no depth to tune) and the hole is
# DISCLOSED here as executable knowledge instead of a sentence in a doc.


def test_top_level_secret_is_redacted_before_it_reaches_the_fact_table() -> None:
    """The guarantee that DOES hold: a top-level sensitive key is scrubbed
    upstream, and the drain carries the redaction through unchanged."""
    redacted = _redact_params({"query": "x", "api_key": "sk-super-secret"})
    assert redacted["api_key"] == "<redacted>"
    entry = make_entry(params=redacted)
    carried = json.loads(entry_to_doc(entry)["params_redacted"])
    assert carried["api_key"] == "<redacted>"
    assert "sk-super-secret" not in entry_to_doc(entry)["params_redacted"]


@pytest.mark.xfail(
    strict=True,
    reason=(
        "KNOWN LIMITATION (operator decision D2, 2026-07-17): "
        "middleware/audit.py:_redact_params is shallow by design ('Only the top "
        "level is scanned') — a secret nested one level down is NOT redacted and "
        "reaches the fact table verbatim. There is no recursion to tune, so the "
        "M3-I2-01 'env-tunable redaction depth' knob was dropped. "
        "Follow-up (out of M3 scope): recursive redaction in _redact_params, "
        "which fixes the live audit path as well as telemetry. When that lands, "
        "this xfail flips to xpass (strict) and MUST be removed."
    ),
)
def test_a_nested_secret_is_redacted_KNOWN_HOLE_pins_the_gap() -> None:
    """Executable pin of the disclosed nested-redaction hole.

    This asserts the CORRECT desired behaviour — a nested ``api_key`` should be
    redacted. It fails today (shallow redactor), so it is marked ``xfail`` with
    ``strict=True``: the day someone builds recursive redaction, this starts
    passing and strict-xfail turns the XPASS into a failure, forcing this marker
    (and the disclosure) to be revisited. The hole is thus tracked in CI, not
    just prose.
    """
    nested = {"filter": {"api_key": "sk-nested-secret", "size": 10}}
    redacted = _redact_params(nested)
    # DESIRED: the nested secret is scrubbed. ACTUAL today: it is not (xfail).
    assert redacted["filter"]["api_key"] == "<redacted>"


def test_a_nested_secret_reaches_the_document_verbatim_TODAY() -> None:
    """The flip side of the xfail, asserted as present-tense reality so the
    disclosure is unambiguous: the nested secret DOES land in params_redacted
    today. If recursive redaction lands, this test fails and is updated
    alongside the xfail above — the two move together, by design.
    """
    nested = {"filter": {"api_key": "sk-nested-secret"}}
    entry = make_entry(params=_redact_params(nested))
    params_redacted = entry_to_doc(entry)["params_redacted"]
    assert "sk-nested-secret" in params_redacted  # the disclosed hole, pinned


def test_user_decision_is_renamed_from_the_audit_entry_field() -> None:
    """``user_decision_for_destructive_tools`` -> ``user_decision``.

    The rename happens here and nowhere else -- M3-I1-01's mapping pins the
    target name, ``AuditEntry`` owns the source name, and this is the seam.
    """
    doc = entry_to_doc(make_entry(user_decision="approved"))
    assert doc["user_decision"] == "approved"
    assert "user_decision_for_destructive_tools" not in doc


@pytest.mark.parametrize("decision", ["approved", "denied"])
def test_an_entry_with_a_human_decision_is_a_hitl_decision_event(decision: str) -> None:
    doc = entry_to_doc(make_entry(user_decision=decision))
    assert doc["event_type"] == EVENT_TYPE_HITL_DECISION


@pytest.mark.parametrize("decision", [None, "n/a"])
def test_an_entry_without_a_real_decision_keeps_the_context_event_type(decision) -> None:
    doc = entry_to_doc(make_entry(user_decision=decision))
    assert doc["event_type"] == EVENT_TYPE_TOOL_CALL


def test_destructive_is_null_when_the_tool_set_was_not_resolved() -> None:
    """"not checked" and "checked, it is safe" must not share an encoding."""
    assert entry_to_doc(make_entry())["destructive"] is None


def test_destructive_is_measured_when_the_tool_set_is_supplied() -> None:
    ctx = DrainContext(destructive_tools=frozenset({"arkime:export_pcap"}))
    assert entry_to_doc(make_entry(tool_name="arkime:export_pcap"), ctx)["destructive"] is True
    assert entry_to_doc(make_entry(tool_name="opensearch:search"), ctx)["destructive"] is False


def test_a_graph_wide_duration_is_never_stamped_onto_a_tool_row() -> None:
    """``duration_ms`` is per-tool, measured by the audit wrapper.

    ``DrainContext.duration_ms`` is invocation-level. Copying it onto every
    tool row would place a number in a per-tool column that was never a
    per-tool measurement -- a fabricated measurement, which the standing rule
    forbids more strongly than it forbids a null.
    """
    summary = json.dumps({"outcome": "success", "size": 1, "duration_ms": 7})
    doc = entry_to_doc(make_entry(result_summary=summary), DrainContext(duration_ms=9999))
    assert doc["duration_ms"] == 7


@pytest.mark.parametrize("summary_duration", [None, 0])
def test_the_graph_duration_does_not_leak_in_when_the_tool_measured_none(
    summary_duration,
) -> None:
    """The unmeasured case -- and the one a ``summary.get(...) or ctx.duration_ms``
    fallback would quietly get wrong.

    This is the mutant the first test above could not see: with a truthy
    per-tool duration present, a fallback never fires. It fires exactly when
    the tool measured nothing (null) or measured a real, sub-millisecond zero
    -- i.e. precisely when the invocation-level number would be substituted for
    a per-tool one. A null must stay null and a measured 0 must stay 0.
    """
    payload = {"outcome": "success", "size": 1}
    if summary_duration is not None:
        payload["duration_ms"] = summary_duration
    doc = entry_to_doc(
        make_entry(result_summary=json.dumps(payload)),
        DrainContext(duration_ms=9999),
    )
    assert doc["duration_ms"] == summary_duration


# ==========================================================================
# Tolerating the other AuditEntry producers
# ==========================================================================


def test_a_free_form_result_summary_still_produces_a_valid_document() -> None:
    """``graph.py`` / ``safety.py`` / ``workflow_executor.py`` build AuditEntry
    values with prose summaries (``"noop"``, ``"...out of range"``). Those are
    real audit rows; they reach the fact table with the columns they cannot
    supply left null, rather than being dropped or crashing the drain."""
    doc = entry_to_doc(make_entry(result_summary="noop"))
    assert set(doc) == set(DRAIN_COLUMNS)
    assert doc["outcome"] is None
    assert doc["size"] is None
    assert doc["tool_name"] == "grounding:search_dashboards"


def test_a_partial_json_summary_fills_what_it_can() -> None:
    summary = json.dumps({"outcome": "skipped", "reason": "not in allowlist"})
    doc = entry_to_doc(make_entry(result_summary=summary))
    assert doc["outcome"] == "skipped"
    assert doc["node_name"] is None
    assert doc["size"] is None


def test_a_boolean_size_is_rejected_rather_than_indexed_as_one() -> None:
    summary = json.dumps({"outcome": "success", "size": True})
    assert entry_to_doc(make_entry(result_summary=summary))["size"] is None


def test_project_audit_trail_preserves_order_and_length() -> None:
    entries = [make_entry(tool_name=f"tool:{i}") for i in range(4)]
    docs = project_audit_trail(entries, DrainContext(surface="ask"))
    assert [d["tool_name"] for d in docs] == ["tool:0", "tool:1", "tool:2", "tool:3"]


# ==========================================================================
# tier_hit: the happy path, and then the path that actually matters
# ==========================================================================


def test_tier_hit_is_lifted_from_a_grounding_tools_return_dict() -> None:
    """The Tier-1 nav search's real return shape (agent/tools.py)."""
    result = {
        "dashboards": [{"title": "DNS", "uuid": "u1"}],
        "count": 1,
        "tier_hit": "1",
        "retrieval_mode": "hybrid",
    }
    assert _tier_hit_from_result(result) == "1"


def test_tier_hit_is_lifted_from_the_tier_2_detail_fetch() -> None:
    result = {"uuid": "u1", "panels": [{"name": "p"}], "count": 1, "tier_hit": "2"}
    assert _tier_hit_from_result(result) == "2"


def test_tier_hit_is_lifted_through_a_json_string_result() -> None:
    """The direct-HTTP tools return JSON strings, not dicts."""
    assert _tier_hit_from_result(json.dumps({"tier_hit": "2"})) == "2"


def test_tier_hit_is_null_for_a_tool_that_emits_no_tier_signal() -> None:
    assert _tier_hit_from_result({"rows": [{"a": 1}], "total": 1}) is None
    assert _tier_hit_from_result("not json at all") is None
    assert _tier_hit_from_result(None) is None


def test_a_boolean_tier_hit_is_not_a_tier() -> None:
    assert _tier_hit_from_result({"tier_hit": True}) is None


def test_tier_hit_reaches_the_document_end_to_end() -> None:
    summary = _build_result_summary(
        result={"dashboards": [{"title": "DNS"}], "count": 1, "tier_hit": "1"},
        outcome="success",
        node_name="tool_executor",
        tier_hit=_tier_hit_from_result(
            {"dashboards": [{"title": "DNS"}], "count": 1, "tier_hit": "1"}
        ),
    )
    assert entry_to_doc(make_entry(result_summary=summary))["tier_hit"] == "1"


# --- the overflow path -----------------------------------------------------


def _oversized_rows_result(tier_hit: str = "1") -> dict:
    """A result whose ``first_row_keys`` alone blows the summary budget."""
    first_row = {f"an_extremely_long_column_name_number_{i:03d}": i for i in range(10)}
    return {
        "dashboards": [first_row] + [{"x": 1}] * 199,
        "count": 200,
        "tier_hit": tier_hit,
    }


def test_the_overflow_driver_actually_overflows() -> None:
    """Guard the guard: if this stopped overflowing, every test below would
    silently degrade into a happy-path test and assert nothing about shedding.
    """
    result = _oversized_rows_result()
    unbounded = json.dumps(
        {
            "outcome": "success",
            "node_name": "tool_executor",
            "size": 200,
            "first_row_keys": list(result["dashboards"][0].keys()),
            "tier_hit": "1",
            "duration_ms": 5,
        },
        separators=(",", ":"),
    )
    assert len(unbounded) > _RESULT_SUMMARY_MAX_LEN


def test_tier_hit_survives_the_overflow_that_sheds_first_row_keys() -> None:
    """⭐ The regression this issue exists to prevent.

    ``_build_result_summary`` sheds fields to stay under the cap. If
    ``tier_hit`` were shed with them, the telemetry column would be null on
    exactly the large results most worth measuring -- the same permanently-null
    column D1 was decided to avoid, arriving by a different door. A happy-path
    test cannot see this.
    """
    result = _oversized_rows_result()
    summary = _build_result_summary(
        result=result,
        outcome="success",
        node_name="tool_executor",
        tier_hit=_tier_hit_from_result(result),
        duration_ms=5,
    )
    assert len(summary) <= _RESULT_SUMMARY_MAX_LEN
    decoded = json.loads(summary)
    assert decoded["first_row_keys"] is None, "the driver did not reach the shed path"
    assert decoded["tier_hit"] == "1"
    assert decoded["duration_ms"] == 5
    assert entry_to_doc(make_entry(result_summary=summary))["tier_hit"] == "1"


def test_tier_hit_survives_the_overflow_that_truncates_the_error() -> None:
    summary = _build_result_summary(
        result=None,
        outcome="error",
        node_name="tool_executor",
        error="E" * 5000,
        tier_hit="2",
        duration_ms=11,
    )
    assert len(summary) <= _RESULT_SUMMARY_MAX_LEN
    decoded = json.loads(summary)
    assert decoded["tier_hit"] == "2"
    assert decoded["duration_ms"] == 11
    assert entry_to_doc(make_entry(result_summary=summary))["tier_hit"] == "2"


def test_tier_hit_survives_the_last_resort_rebuild() -> None:
    """Stage 3: a node_name long enough that even a truncated error overflows.

    ``node_name`` comes from ``config['metadata']['langgraph_node']``, not from
    the audit module, so its length is not this module's to assume.
    """
    summary = _build_result_summary(
        result=None,
        outcome="error",
        node_name="n" * 4000,
        error="E" * 5000,
        tier_hit="1",
        duration_ms=3,
    )
    assert len(summary) <= _RESULT_SUMMARY_MAX_LEN
    decoded = json.loads(summary)
    assert decoded["tier_hit"] == "1"
    assert decoded["duration_ms"] == 3


@pytest.mark.parametrize(
    "kwargs",
    [
        {"result": _oversized_rows_result(), "outcome": "success", "node_name": "n"},
        {"result": None, "outcome": "error", "node_name": "n", "error": "E" * 5000},
        {"result": None, "outcome": "error", "node_name": "n" * 4000, "error": "E" * 900},
        {"result": {"rows": []}, "outcome": "success", "node_name": "n" * 4000},
    ],
)
def test_every_overflow_stage_returns_decodable_json_with_the_never_dropped_set(
    kwargs: dict,
) -> None:
    """The stage-3 branch used to ``return json.dumps(payload)[:MAX_LEN]`` --
    hard-slicing the ENCODED STRING, which yields a truncated, undecodable
    document. That drops not one field but all of them, never-dropped set
    included. This asserts the property the slice violated.
    """
    summary = _build_result_summary(tier_hit="1", duration_ms=1, **kwargs)
    assert len(summary) <= _RESULT_SUMMARY_MAX_LEN
    decoded = json.loads(summary)  # must not raise
    for key in _NEVER_DROPPED_SUMMARY_KEYS:
        assert key in decoded, f"{key} shed from the never-dropped set"
    assert decoded["tier_hit"] == "1"


def test_a_pathological_tier_hit_cannot_blow_the_summary_budget() -> None:
    result = {"dashboards": [], "tier_hit": "9" * 10_000}
    summary = _build_result_summary(
        result=result,
        outcome="success",
        node_name="tool_executor",
        tier_hit=_tier_hit_from_result(result),
    )
    assert len(summary) <= _RESULT_SUMMARY_MAX_LEN
    assert len(json.loads(summary)["tier_hit"]) == 16


# ==========================================================================
# The WIRING -- driven through the real audit_wrap, not around it
# ==========================================================================
#
# Everything above calls ``_build_result_summary`` directly. That proves the
# function keeps tier_hit; it proves NOTHING about whether ``audit_wrap``
# actually passes it in. Delete ``tier_hit=_tier_hit_from_result(raw)`` from
# the wrapper and every test above still passes while the column goes null
# forever -- the exact defect shape that shipped an unwired telemetry seam in
# M2-I2 Phase 3, and the "a seam always injected under test is never tested"
# blind spot. These tests inject nothing and drive the real wrapper.


def _run_wrapped(tool, **kwargs):
    """Invoke an audit-wrapped tool the way ToolNode does, and return the entry."""
    from langchain_core.runnables import RunnableConfig

    config: RunnableConfig = {
        "configurable": {"thread_id": "thread-wired"},
        "metadata": {"langgraph_node": "tool_executor"},
    }
    command = audit_wrap(tool).func(
        state=None, tool_call_id="call-1", config=config, **kwargs
    )
    return command.update["audit_trail"][0]


def _grounding_shaped_tool(name: str, payload: dict):
    from langchain_core.tools import StructuredTool

    return StructuredTool.from_function(func=lambda query: payload, name=name,
                                        description="stub grounding tool")


def test_audit_wrap_actually_wires_the_tier_hit_extractor() -> None:
    """⭐ The wiring, end to end through the real wrapper."""
    payload = {
        "dashboards": [{"title": "DNS", "uuid": "u1"}, {"title": "TLS", "uuid": "u2"}],
        "count": 2,
        "tier_hit": "1",
        "retrieval_mode": "hybrid",
    }
    entry = _run_wrapped(_grounding_shaped_tool("grounding:search_dashboards", payload),
                         query="dns tunneling")
    doc = entry_to_doc(entry, DrainContext(model_id="phi4:14b-q4_K_M", surface="ask"))
    assert doc["tier_hit"] == "1", "audit_wrap is not passing tier_hit to the summary"
    assert doc["size"] == 2, "audit_wrap is not counting the dashboards"
    assert doc["thread_id"] == "thread-wired"
    assert doc["node_name"] == "tool_executor"
    assert doc["outcome"] == "success"


def test_audit_wrap_actually_wires_the_duration_measurement() -> None:
    """``duration_ms`` is real wall-clock, measured around the inner call.

    Asserted as "the key is present and is an int", not as a latency bound: a
    stub tool returns in microseconds, so the honest measurement is 0 ms. A
    test that demanded > 0 here would be asserting the clock is slow.
    """
    payload = {"panels": [{"n": 1}], "count": 1, "tier_hit": "2"}
    entry = _run_wrapped(_grounding_shaped_tool("grounding:get_dashboard_detail", payload),
                         query="u1")
    summary = json.loads(entry.result_summary)
    assert "duration_ms" in summary, "audit_wrap is not measuring duration"
    assert isinstance(summary["duration_ms"], int)
    assert summary["duration_ms"] >= 0
    assert entry_to_doc(entry)["duration_ms"] == summary["duration_ms"]


def test_a_wrapped_non_grounding_tool_reports_no_tier() -> None:
    """The wiring must not invent a tier for tools that emit none."""
    entry = _run_wrapped(_grounding_shaped_tool("opensearch:search",
                                                {"rows": [{"a": 1}], "total": 1}),
                         query="*")
    assert entry_to_doc(entry)["tier_hit"] is None


def test_a_wrapped_tools_redaction_survives_into_the_document() -> None:
    """params_redacted end-to-end: the middleware redacts, the drain carries."""
    entry = _run_wrapped(
        _grounding_shaped_tool("grounding:search_dashboards", {"dashboards": [], "tier_hit": "1"}),
        query="secret-hunting-api_key-bait",
    )
    doc = entry_to_doc(entry)
    assert doc["params_redacted"] is not None
    assert json.loads(doc["params_redacted"]) == {"query": "secret-hunting-api_key-bait"}


# ==========================================================================
# size: the decision, asserted (false premise 5)
# ==========================================================================


def test_size_counts_the_grounding_tools_rows_not_their_dict_keys() -> None:
    """⭐ The DECISION: ``_ROW_KEYS`` is extended with dashboards/panels.

    Before, neither key matched, ``_result_size_and_first_keys`` fell through
    to ``return len(result), None``, and ``size`` was the TOP-LEVEL KEY COUNT
    -- a constant 4 for both grounding tools, regardless of how many rows came
    back. A 4 in the ``size`` column reads as a measurement; it was not one.
    The alternative was mapping size null for these tools; counting the rows is
    strictly better because the measurement is right there.
    """
    result = {
        "dashboards": [{"title": f"d{i}", "uuid": f"u{i}"} for i in range(7)],
        "count": 7,
        "tier_hit": "1",
        "retrieval_mode": "hybrid",
    }
    assert len(result) == 4, "the dict-key-count proxy would have said 4"
    summary = _build_result_summary(result, "success", "tool_executor", tier_hit="1")
    assert json.loads(summary)["size"] == 7
    assert entry_to_doc(make_entry(result_summary=summary))["size"] == 7


def test_size_counts_the_tier_2_panels() -> None:
    result = {"uuid": "u1", "panels": [{"n": i} for i in range(12)], "count": 12, "tier_hit": "2"}
    assert len(result) == 4
    summary = _build_result_summary(result, "success", "tool_executor", tier_hit="2")
    assert json.loads(summary)["size"] == 12


def test_row_keys_still_starts_with_the_pagination_set_in_order() -> None:
    """Audit's ``_ROW_KEYS`` is a SUPERSET of ``pagination._ROW_KEYS``, and the
    shared prefix must stay first: ``_result_size_and_first_keys`` returns on
    the first match, so prepending would silently change which key wins for a
    response carrying two of them.
    """
    from project.ai.agent.middleware.pagination import _ROW_KEYS as PAGINATION_ROW_KEYS

    assert _ROW_KEYS[: len(PAGINATION_ROW_KEYS)] == PAGINATION_ROW_KEYS
    assert set(PAGINATION_ROW_KEYS) < set(_ROW_KEYS)


def test_rows_still_win_over_the_new_keys() -> None:
    result = {"rows": [{"a": 1}, {"a": 2}], "dashboards": [{"b": 1}] * 9}
    summary = _build_result_summary(result, "success", "n")
    assert json.loads(summary)["size"] == 2


def test_size_is_null_not_zero_on_the_error_path() -> None:
    """A 0 reads as "measured, and the result was empty". On an error path the
    result object is meaningless and the size was never measured at all."""
    summary = _build_result_summary(None, "error", "tool_executor", error="boom")
    assert json.loads(summary)["size"] is None
    assert entry_to_doc(make_entry(result_summary=summary))["size"] is None


def test_an_empty_grounding_result_is_zero_which_IS_a_measurement() -> None:
    """The converse, so the rule above is not misread as "null everything":
    zero dashboards found is a real, measured zero."""
    summary = _build_result_summary(
        {"dashboards": [], "count": 0, "tier_hit": "1"}, "success", "n", tier_hit="1"
    )
    assert json.loads(summary)["size"] == 0


# ==========================================================================
# The IO half -- injected seam, never a live cluster
# ==========================================================================


class FakeResponse:
    def __init__(self, status_code: int = 200, payload: dict | None = None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {"errors": False, "items": []}
        self.text = json.dumps(self._payload)

    def json(self) -> dict:
        return self._payload


class FakeClient:
    """The IO seam. Records what would have gone over the wire."""

    def __init__(self, response: FakeResponse | None = None, raises: Exception | None = None):
        self.response = response or FakeResponse()
        self.raises = raises
        self.calls: list[tuple[str, str]] = []

    async def post(self, url: str, *, content: str, headers: dict) -> FakeResponse:
        if self.raises:
            raise self.raises
        self.calls.append((url, content))
        return self.response


def test_drain_ships_one_bulk_line_pair_per_entry() -> None:
    client = FakeClient()
    result = asyncio.run(drain_audit_trail([make_entry(), make_entry()], client=client))
    assert result == {"status": "ok", "shipped": 2}
    _, body = client.calls[0]
    lines = [line for line in body.split("\n") if line]
    assert len(lines) == 4  # action + doc, twice


def test_the_bulk_body_docs_carry_the_full_column_set() -> None:
    """The wire-level assertion: what is actually SENT, not what was projected.

    If a projection filter were ever reintroduced between ``entry_to_doc`` and
    the request, every test above would still pass and this one would not.
    """
    client = FakeClient()
    asyncio.run(drain_audit_trail([make_entry()], client=client))
    _, body = client.calls[0]
    doc = json.loads([line for line in body.split("\n") if line][1])
    assert set(doc) == set(DRAIN_COLUMNS)
    assert "tier_hit" in doc


def test_drain_targets_the_write_alias() -> None:
    client = FakeClient()
    asyncio.run(drain_audit_trail([make_entry()], client=client))
    action = json.loads(client.calls[0][1].split("\n")[0])
    assert action["index"]["_index"] == DEFAULT_TELEMETRY_PREFIX


def test_an_empty_trail_ships_nothing() -> None:
    client = FakeClient()
    assert asyncio.run(drain_audit_trail([], client=client)) == {"status": "empty", "shipped": 0}
    assert client.calls == []


def test_the_drain_never_raises_when_the_cluster_explodes() -> None:
    """Telemetry describing a graph run must never fail the graph run -- and
    per OQ-006 this index shares Malcolm's OpenSearch, whose degradation is an
    explicitly accepted coupling. Best-effort is load-bearing, not politeness.
    """
    client = FakeClient(raises=RuntimeError("connection refused"))
    result = asyncio.run(drain_audit_trail([make_entry()], client=client))
    assert result["status"] == "error"
    assert result["shipped"] == 0


def test_a_strict_mapping_rejection_is_reported_not_swallowed() -> None:
    """``_bulk`` returns 200 with per-item errors on a strict rejection -- it
    does NOT set a non-2xx status. Since the drain cannot raise, a rejection
    that is not counted here is a rejection nobody ever learns about.
    """
    payload = {
        "errors": True,
        "items": [{"index": {"error": {"type": "strict_dynamic_mapping_exception"}}}],
    }
    client = FakeClient(response=FakeResponse(200, payload))
    result = asyncio.run(drain_audit_trail([make_entry()], client=client))
    assert result["status"] == "error"
    assert result["rejected"] == 1


def test_a_non_2xx_bulk_response_is_an_error() -> None:
    client = FakeClient(response=FakeResponse(503, {"error": "unavailable"}))
    result = asyncio.run(drain_audit_trail([make_entry()], client=client))
    assert result["status"] == "error"


def test_the_alias_is_env_tunable_with_the_house_default(monkeypatch) -> None:
    assert telemetry_alias() == DEFAULT_TELEMETRY_PREFIX
    monkeypatch.setenv(TELEMETRY_INDEX_PREFIX_ENV, "custom_telemetry")
    assert telemetry_alias() == "custom_telemetry"
