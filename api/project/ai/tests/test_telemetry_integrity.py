"""Cross-seam integrity of the telemetry write (M3-I1-05, the iteration-1 gate).

Hermetic — no live cluster, no LLM, no network. It loads the **real** template
JSON from disk, the **real** drain projection, and the **real** ``result_summary``
producer from the audit middleware, and asserts they compose into a document the
strict mapping would actually accept.

Why this module exists (and the false premise it corrects)
----------------------------------------------------------

The M3-I1-05 brief framed the load-bearing assertion as
``DRAIN_COLUMNS ⊆ template_properties`` and claimed "nobody asserts these two
agree." That premise is **false**: ``test_telemetry_drain.py`` (M3-I1-03) already
loads the real template from disk *and* the real ``DRAIN_COLUMNS`` and cross-
checks them **bidirectionally** — ``test_drain_columns_are_all_mapped_in_the_template``
and ``test_every_mapped_column_is_emitted_by_the_drain``. That key-set seam is
crossed, and the subset holds today (in fact the two are **equal**, 19 == 19).
Re-asserting it here would be a third copy of the field list — a third thing to
drift — and prove nothing new. It is recorded once below, and no more.

What no existing test crosses is the **type** half of the same seam::

    dynamic:strict rejects the whole document not only for an UNMAPPED field,
    but also for a value whose JSON type the mapped type will not accept
    (a str/dict into a ``long``, a bool into a ``long``, a dict into a
    ``keyword`` — each a mapper_parsing_exception that fails the bulk item).

The two prior tests check each side's **key set** against the other:

* ``test_telemetry_index_template.py`` pins the template's field *types* against
  its own hand-written ``EXPECTED_PROPERTIES`` copy — it never sees a drain doc.
* ``test_telemetry_drain.py`` cross-checks the **key sets** of ``DRAIN_COLUMNS``
  and the template, and checks individual emitted *values* (``size == 3``,
  ``destructive is True``) — but never asserts, contract-wide, that the type of
  every value the drain emits is one the mapped type accepts.

So the question "does the document the drain ACTUALLY produces get ACCEPTED by
the mapping the template ACTUALLY declares?" is answered here for the **first
time on the type axis**, end to end through the real producer + real drain +
real mapping. This is [[feedback_hermetic_test_blind_spots]] species 6 (the
mapping the hermetic tests cannot see) closed on the dimension the sibling issues
left open: a drain column that is present-but-wrongly-typed is invisible to every
key-set check, and is a guaranteed production write failure.

The type oracle is itself mutation-verified below (``test_the_type_oracle_...``)
so it cannot be a green no-op — a strict-mapping acceptance check that accepts
everything is the "a seam always injected under test is never tested" trap, and
it is disarmed by feeding the oracle documents that MUST be rejected.
"""

from __future__ import annotations

import asyncio
import datetime
import fnmatch
import json
from pathlib import Path

import pytest

from project.ai.agent.middleware.audit import (
    _RESULT_SUMMARY_MAX_LEN,
    _build_result_summary,
    _tier_hit_from_result,
    audit_wrap,
)
from project.ai.agent.state import AuditEntry
from project.ai.agent.telemetry_drain import (
    DEFAULT_TELEMETRY_PREFIX,
    DRAIN_COLUMNS,
    EVENT_TYPE_HITL_DECISION,
    DrainContext,
    drain_audit_trail,
    entry_to_doc,
    project_audit_trail,
    telemetry_alias,
)

# The one artifact under test that is a file, loaded the same way its siblings do.
TEMPLATE_PATH = (
    Path(__file__).resolve().parent.parent
    / "agent" / "checkpoint" / "malcolm_ai_telemetry_index_template.json"
)


@pytest.fixture(scope="module")
def template() -> dict:
    assert TEMPLATE_PATH.is_file(), f"telemetry template missing at {TEMPLATE_PATH}"
    return json.loads(TEMPLATE_PATH.read_text())


@pytest.fixture(scope="module")
def properties(template: dict) -> dict:
    return template["template"]["mappings"]["properties"]


# ==========================================================================
# The JSON-type <-> OpenSearch-type acceptance oracle
# ==========================================================================
#
# Encodes, per OpenSearch mapped type, the Python/JSON value types that the type
# UNAMBIGUOUSLY accepts under a strict mapping WITHOUT relying on coercion. The
# drain emits exactly these safe types today; the point is that it must keep
# doing so, because relying on coercion is itself the "number-shaped
# non-measurement" this fact table is being kept clean of (a bool coerced into a
# ``long`` indexes True as 1, a measurement that never happened).
#
# ``None`` is accepted by every field: the drain emits explicit nulls for
# unmeasured columns on purpose (they stay in ``_source`` as "we looked, there
# was nothing"), and OpenSearch never rejects a null.

#: Every OpenSearch ``type`` string the oracle knows how to reason about. If the
#: template ever grows a field of a type not in this set,
#: ``test_all_mapped_types_are_understood_by_the_oracle`` fails loudly rather
#: than the oracle silently waving the new column through unchecked.
_KNOWN_OS_TYPES: frozenset[str] = frozenset(
    {"keyword", "text", "date", "long", "integer", "boolean", "float", "double"}
)


def _value_ok(os_type: str, value: object) -> bool:
    """Would OpenSearch's strict mapping accept ``value`` in a field of ``os_type``?

    Conservative: models only the unambiguously-accepted (no-coercion) subset, so
    a ``True`` return means "certainly accepted" and a ``False`` return means
    "a contract smell, and at worst a mapper_parsing_exception that fails the
    whole bulk item under dynamic:strict."
    """
    if value is None:
        return True
    if os_type not in _KNOWN_OS_TYPES:
        raise AssertionError(
            f"oracle asked about an unknown OpenSearch type {os_type!r}; "
            "extend _KNOWN_OS_TYPES / _value_ok before trusting this check"
        )
    if os_type in ("keyword", "text", "date"):
        # A keyword/date field wants a string. A dict/list is a
        # mapper_parsing_exception ("can't get text on a START_OBJECT"); a
        # bare number/bool is a producer contract smell even where coercion
        # would hide it. The drain emits str|None for all of these.
        return isinstance(value, str)
    if os_type in ("long", "integer"):
        # bool is an int subclass and is explicitly NOT a long here: OpenSearch
        # rejects VALUE_TRUE for a numeric field, and the drain's _coerce_size
        # rejects bool for the same reason.
        return isinstance(value, int) and not isinstance(value, bool)
    if os_type == "boolean":
        return isinstance(value, bool)
    # float / double
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def assert_write_accepted(doc: dict, properties: dict) -> None:
    """Assert the strict mapping would ACCEPT this exact document.

    Two ways a ``dynamic:strict`` bulk item is rejected, both asserted against
    the *real* emitted doc and the *real* mapping:

    * an emitted key with no mapped home  -> strict_dynamic_mapping_exception;
    * an emitted value whose JSON type the mapped type will not take
      -> mapper_parsing_exception.
    """
    for key, value in doc.items():
        assert key in properties, (
            f"drain emits {key!r}, which the template does NOT map -> "
            "dynamic:strict rejects the ENTIRE document at write time"
        )
        os_type = properties[key]["type"]
        assert _value_ok(os_type, value), (
            f"{key}={value!r} ({type(value).__name__}) contradicts the mapped "
            f"type {os_type!r}: dynamic:strict would reject the document"
        )


# ==========================================================================
# The real-producer -> real-drain document battery
# ==========================================================================
#
# Each entry's ``result_summary`` is built by the REAL _build_result_summary
# (the audit middleware's producer), then projected by the REAL entry_to_doc.
# No reimplementation of either half.

_TS = datetime.datetime(2026, 7, 17, 12, 0, 0, tzinfo=datetime.timezone.utc)


def _entry(
    *,
    tool_name: str = "grounding:search_dashboards",
    params: dict | None = None,
    result_summary: str = "",
    thread_id: str = "thread-abc123",
    user_decision: str | None = None,
) -> AuditEntry:
    return AuditEntry(
        tool_name=tool_name,
        params={"query": "dns tunneling"} if params is None else params,
        result_summary=result_summary,
        timestamp=_TS,
        thread_id=thread_id,
        user_decision_for_destructive_tools=user_decision,
    )


def _grounding_summary(tier_hit: str, rows_key: str, n_rows: int) -> str:
    result = {rows_key: [{"title": f"d{i}", "uuid": f"u{i}"} for i in range(n_rows)]}
    result["tier_hit"] = tier_hit
    return _build_result_summary(
        result=result,
        outcome="success",
        node_name="tool_executor",
        tier_hit=_tier_hit_from_result(result),
        duration_ms=42,
    )


def _oversized_summary() -> str:
    """A summary whose first_row_keys alone blows the budget -> the shed path."""
    first_row = {f"an_extremely_long_column_name_number_{i:03d}": i for i in range(10)}
    result = {
        "dashboards": [first_row] + [{"x": 1}] * 199,
        "count": 200,
        "tier_hit": "1",
    }
    return _build_result_summary(
        result=result,
        outcome="success",
        node_name="tool_executor",
        tier_hit=_tier_hit_from_result(result),
        duration_ms=17,
    )


def _real_documents() -> list[tuple[str, dict]]:
    """(label, telemetry document) across every AuditEntry shape the drain sees.

    Built with the real producer + real drain. Deliberately spans: the tier-1
    and tier-2 grounding paths, the overflow shed path, the error path, the
    free-form-prose path (graph.py/safety.py summaries), the human-decision
    (HITL) path, the destructive-resolved paths, empty params, and a fully
    populated invocation context.
    """
    full_ctx = DrainContext(
        model_id="phi4:14b-q4_K_M",
        surface="ask",
        trace_id="0123456789abcdef0123456789abcdef",
        destructive_tools=frozenset({"arkime:export_pcap"}),
    )
    error_summary = _build_result_summary(
        result=None, outcome="error", node_name="tool_executor",
        error="boom: upstream 500", duration_ms=3,
    )
    return [
        (
            "grounding_tier1",
            entry_to_doc(_entry(result_summary=_grounding_summary("1", "dashboards", 3))),
        ),
        (
            "grounding_tier2_full_ctx",
            entry_to_doc(
                _entry(
                    tool_name="grounding:get_dashboard_detail",
                    result_summary=_grounding_summary("2", "panels", 5),
                ),
                full_ctx,
            ),
        ),
        (
            "overflow_shed_path",
            entry_to_doc(_entry(result_summary=_oversized_summary()), full_ctx),
        ),
        (
            "error_path",
            entry_to_doc(_entry(result_summary=error_summary), full_ctx),
        ),
        (
            "free_form_prose_summary",
            entry_to_doc(_entry(result_summary="noop")),
        ),
        (
            "empty_result_summary",
            entry_to_doc(_entry(result_summary="")),
        ),
        (
            "hitl_approved",
            entry_to_doc(
                _entry(
                    tool_name="arkime:export_pcap",
                    user_decision="approved",
                    result_summary=_grounding_summary("1", "dashboards", 1),
                ),
                full_ctx,
            ),
        ),
        (
            "hitl_denied_destructive_false",
            entry_to_doc(
                _entry(tool_name="opensearch:search", user_decision="denied"),
                full_ctx,
            ),
        ),
        (
            "empty_params",
            entry_to_doc(_entry(params={})),
        ),
    ]


_DOCUMENTS = _real_documents()


# ==========================================================================
# The recorded finding: the key-set subset (already covered by M3-I1-03)
# ==========================================================================


def test_the_key_subset_holds_today__already_pinned_by_m3_i1_03(properties: dict) -> None:
    """DRAIN_COLUMNS ⊆ template_properties — recorded, not owned here.

    This is the assertion the brief called load-bearing, and it holds: the two
    sets are in fact **equal** (19 == 19). It is already asserted, from both
    directions, by ``test_telemetry_drain.py`` (M3-I1-03) against the same two
    real artifacts. It lives here as a single executable record of that result
    and as the precondition for the type-acceptance sweep below — not as a third,
    independently-drifting copy of the field list.
    """
    drain = set(DRAIN_COLUMNS)
    mapped = set(properties)
    assert drain <= mapped, f"drain emits unmapped columns: {sorted(drain - mapped)}"
    assert drain == mapped, (
        f"drain/template key sets diverged: only-drain={sorted(drain - mapped)} "
        f"only-template={sorted(mapped - drain)}"
    )


# ==========================================================================
# NEW cross-seam: the drain's write target vs the template's index pattern
# ==========================================================================


def test_the_drain_default_write_target_matches_the_template_index_pattern(
    template: dict,
) -> None:
    """The concrete index the alias points at must match the template glob.

    The drain writes to ``DEFAULT_TELEMETRY_PREFIX`` (the rollover write alias);
    the bootstrap (M3-I1-02) points that alias at ``{prefix}-000001``; the
    template claims ``index_patterns: ["malcolm_ai_telemetry-*"]``. If the
    default prefix did not match that glob, every drained document would land in
    a **dynamically-created** index and this strict mapping would never apply —
    a silent cross-seam break no single-artifact test can see. M3-I1-01 pins the
    pattern against a hardcoded string; M3-I1-03 pins the alias against the
    prefix constant; nobody pins that the alias's index matches the pattern.
    """
    concrete_index = f"{DEFAULT_TELEMETRY_PREFIX}-000001"
    patterns = template["index_patterns"]
    assert any(fnmatch.fnmatch(concrete_index, p) for p in patterns), (
        f"the write alias's index {concrete_index!r} matches none of the "
        f"template patterns {patterns!r}: documents would miss the strict mapping"
    )


def test_the_env_overridden_alias_target_also_matches_the_pattern(
    template: dict, monkeypatch
) -> None:
    """The env override is the customer-tunable knob; its default resolution must
    still match the pattern, or a fresh deploy silently loses the strict mapping.
    """
    assert telemetry_alias() == DEFAULT_TELEMETRY_PREFIX
    concrete = f"{telemetry_alias()}-000001"
    assert any(fnmatch.fnmatch(concrete, p) for p in template["index_patterns"])


# ==========================================================================
# THE HEADLINE: emitted value types are accepted by the mapped types
# ==========================================================================


@pytest.mark.parametrize("label,doc", _DOCUMENTS, ids=[d[0] for d in _DOCUMENTS])
def test_emitted_value_types_are_accepted_by_the_strict_mapping(
    label: str, doc: dict, properties: dict
) -> None:
    """⭐ The seam no sibling issue crosses.

    For a real document produced by the real producer + real drain, every value
    is of a type the mapped OpenSearch type accepts. A drain column that is
    present-but-wrongly-typed passes every key-set check in the tree and is a
    guaranteed dynamic:strict write failure in production.
    """
    assert_write_accepted(doc, properties)


def test_a_full_context_document_populates_and_type_checks_every_column(
    properties: dict,
) -> None:
    """The completeness direction, on a LIVE doc: the fully-populated invocation
    projects to exactly the mapped column set, and every value type-checks.

    ``set(doc) == set(properties)`` here is asserted on the drain's actual output
    (not the DRAIN_COLUMNS constant, which M3-I1-03 owns), so it also catches an
    ``entry_to_doc`` that silently stopped emitting a column its constant still
    lists.
    """
    label, doc = next(d for d in _DOCUMENTS if d[0] == "grounding_tier2_full_ctx")
    assert set(doc) == set(properties), (
        f"live doc keys != mapped columns: "
        f"only-doc={sorted(set(doc) - set(properties))} "
        f"only-mapping={sorted(set(properties) - set(doc))}"
    )
    assert_write_accepted(doc, properties)
    # And the specific typed columns the brief names, spot-checked positively.
    assert isinstance(doc["size"], int) and not isinstance(doc["size"], bool)
    assert isinstance(doc["duration_ms"], int) and not isinstance(doc["duration_ms"], bool)
    assert isinstance(doc["destructive"], bool)
    assert doc["tier_correct"] is None  # boolean-nullable, no producer
    assert doc["route_confidence"] is None  # float-nullable, no producer


def test_the_overflow_document_is_still_type_accepted(properties: dict) -> None:
    """The _RESULT_SUMMARY_MAX_LEN shed path, end to end.

    M3-I1-03 proves ``tier_hit``'s VALUE survives the shed. This proves the
    document the drain builds from an overflowed summary is still TYPE-accepted
    by the strict mapping — a different property: the shed rebuilds the summary
    JSON, and a rebuild that changed ``size``/``duration_ms`` into strings, or
    corrupted the JSON so the drain fell back to nulls-of-the-wrong-shape, would
    be caught here and nowhere else.
    """
    summary = _oversized_summary()
    assert len(summary) <= _RESULT_SUMMARY_MAX_LEN
    decoded = json.loads(summary)
    assert decoded["first_row_keys"] is None, "the driver did not reach the shed path"
    doc = entry_to_doc(_entry(result_summary=summary))
    assert_write_accepted(doc, properties)
    # The measurements that rode through the shed are still their mapped types.
    assert isinstance(doc["size"], int) and not isinstance(doc["size"], bool)
    assert isinstance(doc["duration_ms"], int)
    assert doc["tier_hit"] == "1"


# ==========================================================================
# The fullest chain: producer -> audit_wrap -> drain -> mapping
# ==========================================================================


def _run_wrapped(name: str, payload: dict, **kwargs) -> AuditEntry:
    """Drive a grounding-shaped tool through the REAL audit_wrap, ToolNode-style."""
    from langchain_core.runnables import RunnableConfig
    from langchain_core.tools import StructuredTool

    tool = StructuredTool.from_function(
        func=lambda query: payload, name=name, description="stub grounding tool"
    )
    config: RunnableConfig = {
        "configurable": {"thread_id": "thread-wired"},
        "metadata": {"langgraph_node": "tool_executor"},
    }
    command = audit_wrap(tool).func(
        state=None, tool_call_id="call-1", config=config, **kwargs
    )
    return command.update["audit_trail"][0]


def test_a_wrapped_tool_invocation_produces_a_type_accepted_document(
    properties: dict,
) -> None:
    """producer -> real audit_wrap -> real entry_to_doc -> real mapping.

    The whole chain composes into a write the strict mapping accepts. Distinct
    from M3-I1-03's wiring tests (which assert specific VALUES out of the
    wrapper): this asserts the whole emitted document is type-acceptable.
    """
    entry = _run_wrapped(
        "grounding:search_dashboards",
        {"dashboards": [{"title": "DNS", "uuid": "u1"}], "count": 1, "tier_hit": "1"},
        query="dns tunneling",
    )
    doc = entry_to_doc(entry, DrainContext(model_id="phi4:14b-q4_K_M", surface="ask"))
    assert_write_accepted(doc, properties)
    assert doc["tier_hit"] == "1"
    assert isinstance(doc["duration_ms"], int)


def test_the_bulk_body_that_goes_over_the_wire_is_type_accepted(
    properties: dict,
) -> None:
    """The truest form: type-check the document AFTER it is serialised into the
    ndjson bulk body and re-parsed — i.e. exactly what OpenSearch receives.

    The async IO half is driven with an injected client (no cluster, no loop
    plugin — an explicit ``asyncio.run`` in a sync test, per the repo's
    async-test convention). M3-I1-03 checks the bulk body's KEY set; this checks
    every value's TYPE survives the json round-trip a wrongly-typed column would
    fail after.
    """

    class _FakeResponse:
        status_code = 200

        @staticmethod
        def json() -> dict:
            return {"errors": False, "items": []}

    captured: list[str] = []

    class _FakeClient:
        async def post(self, url: str, *, content: str, headers: dict) -> "_FakeResponse":
            captured.append(content)
            return _FakeResponse()

    entries = [
        _entry(result_summary=_grounding_summary("1", "dashboards", 2)),
        _entry(
            tool_name="arkime:export_pcap",
            user_decision="approved",
            result_summary="noop",
        ),
    ]
    result = asyncio.run(
        drain_audit_trail(
            entries,
            DrainContext(model_id="phi4:14b-q4_K_M", surface="ask", trace_id="ab" * 16),
            client=_FakeClient(),
        )
    )
    assert result == {"status": "ok", "shipped": 2}

    lines = [line for line in captured[0].split("\n") if line]
    docs = [json.loads(lines[i]) for i in range(1, len(lines), 2)]  # skip action lines
    assert len(docs) == 2
    for doc in docs:
        assert_write_accepted(doc, properties)
    # The HITL row is a hitl_decision event even after the wire round-trip.
    assert docs[1]["event_type"] == EVENT_TYPE_HITL_DECISION


# ==========================================================================
# Self-tests: the oracle must actually be able to FAIL (no green no-op)
# ==========================================================================


@pytest.mark.parametrize(
    "field,bad_value,why",
    [
        ("size", "3", "str into long"),
        ("size", True, "bool into long"),
        ("duration_ms", 4.5, "float into long"),
        ("destructive", "true", "str into boolean"),
        ("tier_correct", 1, "int into boolean"),
        ("route_confidence", "0.5", "str into float"),
        ("params_redacted", {"a": 1}, "dict into keyword"),
        ("tool_name", 123, "int into keyword"),
        ("@timestamp", 1_700_000_000, "epoch-int the drain never emits into date"),
    ],
)
def test_the_type_oracle_rejects_known_contradictions(
    field: str, bad_value: object, why: str, properties: dict
) -> None:
    """Disarms the "a check that can't fail is a green no-op" trap.

    Each of these is a value the drain must never emit for that column; the
    acceptance check must raise on every one, or its passing on real documents
    means nothing.
    """
    with pytest.raises(AssertionError):
        assert_write_accepted({field: bad_value}, properties)


def test_the_acceptance_check_rejects_an_unmapped_column(properties: dict) -> None:
    """The strict-rejection direction of the oracle: an emitted key with no
    mapped home fails the whole write, and the check must see it."""
    with pytest.raises(AssertionError):
        assert_write_accepted({"a_column_the_template_never_declared": "x"}, properties)


def test_an_unknown_mapping_type_is_a_loud_failure() -> None:
    """If the mapping grows a type the oracle does not model, the oracle raises
    rather than silently accepting the new column untyped."""
    with pytest.raises(AssertionError):
        _value_ok("geo_point", "12.3,45.6")


def test_all_mapped_types_are_understood_by_the_oracle(properties: dict) -> None:
    """Forces the oracle to be extended in lockstep with the mapping: every type
    the template actually uses is one _value_ok reasons about, so a future field
    of an unmodelled type cannot slip through the sweep above."""
    used = {spec["type"] for spec in properties.values()}
    unknown = used - _KNOWN_OS_TYPES
    assert not unknown, f"mapping uses types the oracle does not model: {sorted(unknown)}"
