"""The model must not name a filter field the data does not have.

Measured live 2026-07-30: asked to filter file-scanning results to PDFs, the
model emitted ``file type``, ``mime_type`` and ``filetype`` across three runs.
The real field is ``file.mime_type`` — and it was already sitting in the
grounding corpus the whole time, in the File Scanning entry's
``fields_of_interest``. OpenSearch does not reject an unknown field; the
match_phrase simply returns zero documents. The operator saw a correct
dashboard, a correct time window, and no results.

Three defences, in the order they fire:

1. **Retrieval** (``rag.dashboard_field_hints``) tells the model the real
   field names for the dashboards this query is about, before it writes one.
2. **Canonicalisation** (``field_mappings.canonicalize_field``) snaps a name
   it invented anyway onto the real one — but only when unambiguous.
3. **Flagging** surfaces whatever survives unresolved, so an empty result is
   distinguishable from a wrong field.

The load-bearing constraint across all three is that they must NEVER discard
or rewrite a legitimate filter. ``fields_of_interest`` is a curated highlight
list, not a schema — ``source.ip`` appears in NO dashboard's list and in only
the ECS↔Arkime map, yet it is this deployment's most-used filter.
"""
import pytest

from project.ai.config.grounding.tier0 import fields_by_uuid
from project.ai.field_mappings import (
    canonicalize_field,
    canonicalize_filters,
)
from project.ai.rag import fields_of
from project.ai.routes import _build_action

FILE_SCANNING_UUID = "248cae60-eff9-11f0-b83f-8f35d6995138"


@pytest.fixture()
def file_scanning_fields():
    fields = fields_by_uuid().get(FILE_SCANNING_UUID)
    assert fields, "File Scanning must be in the Tier-0 corpus"
    return fields


# ------------------------------------------------ 1. retrieval surfaces them

def test_the_corpus_actually_carries_the_field_that_was_being_invented(
    file_scanning_fields,
):
    """The whole premise: the right answer was already in the corpus."""
    assert "file.mime_type" in file_scanning_fields


def test_fields_of_recovers_the_list_from_the_joined_keywords():
    """Ingest joins fields_of_interest into `keywords`; retrieval splits it
    back. Field names are dotted paths with no whitespace, so the round-trip
    is lossless and the 6546-doc index needs no rebuild."""
    doc = {"keywords": "file.mime_type file.name rule.name"}
    assert fields_of(doc) == ["file.mime_type", "file.name", "rule.name"]


@pytest.mark.parametrize("source,expected", [
    ({}, []),
    ({"keywords": ""}, []),
    ({"keywords": None}, []),
    (None, []),
    ({"keywords": ["a.b", "c.d"]}, ["a.b", "c.d"]),   # already a list
])
def test_fields_of_degrades_quietly(source, expected):
    assert fields_of(source) == expected


# --------------------------------------------- 2. canonicalisation, cautious

@pytest.mark.parametrize("invented", ["mime_type", "file type", "MIME_TYPE"])
def test_the_names_observed_live_snap_to_the_real_field(
    invented, file_scanning_fields,
):
    assert canonicalize_field(invented, file_scanning_fields) == "file.mime_type"


def test_an_already_correct_field_is_returned_unchanged(file_scanning_fields):
    assert canonicalize_field("file.mime_type", file_scanning_fields) == "file.mime_type"


@pytest.mark.parametrize("opaque", ["filetype", "sha256", "nonsense", ""])
def test_an_unresolvable_name_returns_none_rather_than_guessing(
    opaque, file_scanning_fields,
):
    """A wrong snap silently searches for something the analyst never asked
    for — worse than the bug being fixed. ``filetype`` is one opaque token
    matching no real field's tokens, so it must NOT resolve."""
    assert canonicalize_field(opaque, file_scanning_fields) is None


def test_an_ambiguous_name_does_not_resolve():
    """Two candidates tie on the `.name` suffix, so neither may win."""
    known = ["file.name", "rule.name"]
    assert canonicalize_field("name", known) is None


def test_no_known_fields_means_no_opinion():
    assert canonicalize_field("anything", []) is None


# --------------------------------------- 3. never discard a genuine filter

def test_an_unresolved_field_is_passed_through_not_dropped(file_scanning_fields):
    """The defect is the SILENCE, not the filter. Dropping would destroy the
    analyst's actual search term."""
    filters, unverified = canonicalize_filters({"filetype": "pdf"}, file_scanning_fields)

    assert filters == {"filetype": "pdf"}, "the filter must survive"
    assert unverified == ["filetype"], "but it must be reported"


def test_source_ip_is_not_flagged_even_though_no_dashboard_lists_it():
    """The regression that this design nearly shipped. `source.ip` is in no
    dashboard's fields_of_interest and in only the ECS↔Arkime register — an
    earlier cut flagged (and briefly dropped) the demo's most common filter."""
    dns_fields = fields_by_uuid().get("2cf94cd0-ecab-40a5-95a7-8419f3a39cd9") or []
    filters, unverified = canonicalize_filters({"source.ip": "10.0.0.1"}, dns_fields)

    assert filters == {"source.ip": "10.0.0.1"}
    assert unverified == []


def test_a_real_and_an_invented_field_are_handled_independently(
    file_scanning_fields,
):
    filters, unverified = canonicalize_filters(
        {"mime_type": "application/pdf", "filetype": "pdf"}, file_scanning_fields
    )
    assert filters["file.mime_type"] == "application/pdf"   # snapped
    assert filters["filetype"] == "pdf"                     # kept
    assert unverified == ["filetype"]                       # and flagged


def test_list_shaped_filters_are_normalised_before_canonicalising(
    file_scanning_fields,
):
    """The LLM emits filters as a list of objects as often as a dict."""
    filters, _ = canonicalize_filters(
        [{"field": "mime_type", "value": "application/pdf"}], file_scanning_fields
    )
    assert filters == {"file.mime_type": "application/pdf"}


# ------------------------------------------------------- end-to-end action

def test_strelka_navigation_carries_the_snapped_field():
    action = _build_action("strelka:open", {"filters": {"mime_type": "application/pdf"}})

    assert "file.mime_type" in action["url"]
    assert "unverified" not in action["description"]


def test_an_unverified_field_is_visible_to_the_operator():
    action = _build_action("strelka:open", {"filters": {"filetype": "pdf"}})

    assert "unverified field: filetype" in action["description"], (
        "an empty result must be distinguishable from a wrong field"
    )


def test_a_dashboard_outside_the_corpus_passes_filters_through():
    """Absence of a field list is not evidence that a field is wrong."""
    filters, unverified = canonicalize_filters({"whatever.field": "x"}, [])
    assert filters == {"whatever.field": "x"}
    assert unverified == []
