"""Hermetic tests for the runtime telemetry fact-table mapping (M3-I1-01).

No live cluster, no LLM, no network: the artifact under test is a static JSON
index template, and the only other thing imported is the offline eval's
``TierAttributionDoc`` — the other half of the OQ-007 shared-definition mirror.

The field contract is **enumerated explicitly below**, never read back out of
the artifact under test. A test that derives its expectations from the file it
is checking asserts nothing; it would pass just as happily against a mapping
that had lost half its columns. ``EXPECTED_PROPERTIES`` is the second,
independent copy of the contract, and the diff between the two copies is the
entire value of this module.

Scope note: registration idempotency, the ``-000001`` write-alias resolution
and the drain round-trip belong to ``M3-I1-05`` and are deliberately not here.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import get_args

import pytest

# The template ships next to the checkpoint/traces templates it sits alongside.
TEMPLATE_PATH = (
    Path(__file__).resolve().parent.parent
    / "agent" / "checkpoint" / "malcolm_ai_telemetry_index_template.json"
)

#: The index pattern, with the resolved roadmap-OQ-003 UNDERSCORE naming. The
#: sibling dspy proposal still writes ``malcolm-ai-telemetry-*`` with hyphens;
#: that is a known defect being fixed at its source, and this test is the guard
#: that keeps the hyphenated spelling from ever landing here.
EXPECTED_INDEX_PATTERNS = ["malcolm_ai_telemetry-*"]

#: The M3-I1-01 field contract: the P5.1 field set (proposal L378-L382) + the
#: ``@timestamp`` every sibling shipper stamps + ``query_hash`` (produced at the
#: M3-I2-01 drain boundary, keyed on by the M3-I2-04 introspection dashboard, so
#: it needs a home in this strict mapping ahead of its producer).
#:
#: Written out by hand, on purpose. See the module docstring.
EXPECTED_PROPERTIES: dict[str, str] = {
    # --- stamp ---
    "@timestamp": "date",
    # --- join keys ---
    "traceId": "keyword",
    "thread_id": "keyword",
    # --- the P5.1 fact columns ---
    "event_type": "keyword",
    "node_name": "keyword",
    "tool_name": "keyword",
    "params_redacted": "keyword",
    "outcome": "keyword",
    "size": "long",
    "user_decision": "keyword",
    "destructive": "boolean",
    "duration_ms": "long",
    "model_id": "keyword",
    "surface": "keyword",
    # --- P5.3, mapped early (M3-I2-01 produces it) ---
    "query_hash": "keyword",
    # --- corpus-fitness columns ---
    "tier_hit": "keyword",
    "tier_expected": "keyword",
    "tier_correct": "boolean",
    "route_confidence": "float",
}

#: The subset carried identically by the offline eval mirror (OQ-007). Exactly
#: three fields — NOT four. ``route_confidence`` is not in this set and must not
#: be added to it: it has no offline mirror and no producer at all.
OQ_007_MIRRORED_FIELDS = ("tier_hit", "tier_expected", "tier_correct")

#: The shared tier enum. ``"none"`` is an eval-side computed value; the runtime
#: tools emit only ``"1"``/``"2"``. Mirrored for comparability, not because the
#: runtime path produces every member — so there is deliberately no test here
#: asserting the runtime emits ``"none"``.
EXPECTED_TIER_VALUES = ("1", "2", "none")

#: ``AuditEntry.user_decision_for_destructive_tools`` (agent/state.py:58-60) is
#: the drain's source for the ``user_decision`` column. The rename happens in
#: the drain (M3-I1-03), not in this mapping.
EXPECTED_EVENT_TYPES = ("ask", "tool_call", "hitl_decision", "route")


@pytest.fixture(scope="module")
def template() -> dict:
    """The parsed template. Also the 'it is valid JSON at the expected path' test."""
    assert TEMPLATE_PATH.is_file(), f"telemetry template missing at {TEMPLATE_PATH}"
    return json.loads(TEMPLATE_PATH.read_text())


@pytest.fixture(scope="module")
def mappings(template: dict) -> dict:
    return template["template"]["mappings"]


@pytest.fixture(scope="module")
def properties(mappings: dict) -> dict:
    return mappings["properties"]


# --------------------------------------------------------------------------
# The artifact itself
# --------------------------------------------------------------------------


def test_template_is_valid_json_at_the_expected_path(template: dict) -> None:
    """The fixture does the parsing; this pins that it produced a template."""
    assert template["template"]["mappings"]["properties"], "mapping has no properties"


def test_index_patterns_use_the_resolved_underscore_name(template: dict) -> None:
    """Guards the hyphen/underscore regression (roadmap OQ-003).

    ``malcolm-ai-telemetry-*`` (hyphens) is the sibling dspy proposal's spelling
    and is wrong here; a hyphenated pattern would silently never match the
    underscore-named index the bootstrap creates, and every document would land
    in a dynamically-mapped index instead of this strict one.
    """
    assert template["index_patterns"] == EXPECTED_INDEX_PATTERNS


def test_mapping_is_strict(mappings: dict) -> None:
    """Mirrors the sibling shippers. strict rejects unmapped fields loudly."""
    assert mappings["dynamic"] == "strict"


def test_meta_declares_mapping_version_one_and_the_schema_tag(mappings: dict) -> None:
    """v1: this index has never existed — no index, no template, no creating code."""
    assert mappings["_meta"]["mapping_version"] == 1
    assert mappings["_meta"]["schema"] == "telemetry/1.0"


def test_template_has_an_explicit_priority(template: dict) -> None:
    """Mirrors all four sibling templates, which pin priority 200."""
    assert template["priority"] == 200


# --------------------------------------------------------------------------
# The field contract (hand-enumerated; the point of the module)
# --------------------------------------------------------------------------


@pytest.mark.parametrize(("field", "expected_type"), sorted(EXPECTED_PROPERTIES.items()))
def test_every_contract_field_is_mapped_with_the_right_type(
    properties: dict, field: str, expected_type: str
) -> None:
    assert field in properties, f"{field} absent from the telemetry mapping"
    assert properties[field]["type"] == expected_type, (
        f"{field} is mapped as {properties[field]['type']!r}, "
        f"contract says {expected_type!r}"
    )


def test_the_mapping_carries_no_field_outside_the_contract(properties: dict) -> None:
    """The reverse direction: an undocumented column is a contract change.

    Under ``dynamic: strict`` every mapped column is a promise to a producer, so
    a field appearing here without appearing in the contract above means the two
    copies have drifted — which is exactly what this module exists to catch.
    """
    unexpected = sorted(set(properties) - set(EXPECTED_PROPERTIES))
    assert not unexpected, f"mapped but not in the M3-I1-01 contract: {unexpected}"


def test_route_confidence_is_disclosed_as_having_no_producer(mappings: dict) -> None:
    """False premise 2, pinned so it cannot be quietly forgotten.

    ``route_confidence`` has never existed in code — no producer, and no offline
    mirror either. It is mapped so the strict mapping has a home for it, and the
    disclosure has to travel with the mapping rather than living only in a
    planning doc.
    """
    assert "route_confidence" in mappings["_meta"]["unpopulated_fields"]


# --------------------------------------------------------------------------
# The OQ-007 mirror — the highest-value assertion here
# --------------------------------------------------------------------------


def test_tier_fields_agree_with_the_offline_TierAttributionDoc() -> None:
    """OQ-007: offline eval and runtime telemetry measure the SAME quantity.

    Imports the offline mirror and compares field-for-field. Fails loudly if
    either side drifts — which is the whole point of emitting the signal at
    runtime: an offline row and a runtime row must be apples-to-apples.
    """
    from project.ai.tests.eval.corpus_fitness_tier_emit import (
        TIER_VALUES,
        TierAttributionDoc,
    )

    fields = TierAttributionDoc.model_fields

    # Every mirrored field exists on both sides.
    for field in OQ_007_MIRRORED_FIELDS:
        assert field in fields, f"{field} vanished from the offline TierAttributionDoc"
        assert field in EXPECTED_PROPERTIES, f"{field} vanished from the runtime contract"

    # The enums agree: offline Literal args == the shared tuple == our expectation.
    assert TIER_VALUES == EXPECTED_TIER_VALUES
    for field in ("tier_hit", "tier_expected"):
        offline_enum = get_args(fields[field].annotation)
        assert offline_enum == EXPECTED_TIER_VALUES, (
            f"offline {field} enum is {offline_enum}, "
            f"runtime mapping documents {EXPECTED_TIER_VALUES}"
        )
        # An enum of strings must map as keyword on the runtime side.
        assert EXPECTED_PROPERTIES[field] == "keyword"

    # tier_correct is the deterministic comparison — bool on both sides.
    assert fields["tier_correct"].annotation is bool
    assert EXPECTED_PROPERTIES["tier_correct"] == "boolean"


def test_route_confidence_is_not_part_of_the_oq_007_mirror() -> None:
    """The proposal (L381) groups route_confidence with the tier fields as
    though M2 mirrors all four. It does not — ``TierAttributionDoc`` is
    ``extra='forbid'`` over a TRIPLE. Pin the triple/quartet distinction so the
    mirror claim cannot silently widen to a field that has no producer.
    """
    from project.ai.tests.eval.corpus_fitness_tier_emit import TierAttributionDoc

    assert "route_confidence" not in TierAttributionDoc.model_fields
    assert "route_confidence" not in OQ_007_MIRRORED_FIELDS


def test_the_offline_mirror_still_points_at_this_index() -> None:
    """The offline template's ``_meta.mirrors`` names this index by pattern. If
    the runtime index is ever renamed, that back-reference must move with it.
    """
    from project.ai.tests.eval.corpus_fitness_tier_emit import TEMPLATE

    assert (
        TEMPLATE["template"]["mappings"]["_meta"]["mirrors"]
        == EXPECTED_INDEX_PATTERNS[0]
    )


# --------------------------------------------------------------------------
# Source-field alignment for the drain (M3-I1-03 writes against this)
# --------------------------------------------------------------------------


def test_user_decision_column_covers_the_audit_entry_literal() -> None:
    """The drain renames ``AuditEntry.user_decision_for_destructive_tools`` ->
    ``user_decision``. The rename is M3-I1-03's; this pins that the source
    field's allowed values are still strings a keyword column can hold, so the
    rename stays a rename and never becomes a lossy conversion.
    """
    from project.ai.agent.state import AuditEntry

    annotation = AuditEntry.model_fields["user_decision_for_destructive_tools"].annotation
    # Literal["approved","denied","n/a"] | None  -> the Literal is one of the union args
    literals = [a for a in get_args(annotation) if get_args(a)]
    assert literals, f"unexpected user_decision annotation: {annotation!r}"
    assert set(get_args(literals[0])) == {"approved", "denied", "n/a"}
    assert EXPECTED_PROPERTIES["user_decision"] == "keyword"


def test_tier_hit_values_the_runtime_tools_emit_are_mappable() -> None:
    """The grounding tools emit only ``"1"``/``"2"`` (agent/tools.py:659,678);
    ``"none"`` is eval-side. Both runtime values must be in the mirrored enum —
    but deliberately no assertion that the runtime ever emits ``"none"``.
    """
    runtime_emitted = ("1", "2")
    for value in runtime_emitted:
        assert value in EXPECTED_TIER_VALUES
    assert "none" not in runtime_emitted
