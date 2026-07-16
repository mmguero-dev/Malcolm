"""Hermetic tests for the corpus-fitness format-variant renderer (M2-I1-02).

Import-light: exercises only ``corpus_fitness_renderer`` (stdlib + pyyaml +
pydantic) over the vendored corpus (``gen_tier0._CORPUS_FILE``) — no network,
no graph, no ``rag`` import. Asserts:

* determinism (same input -> identical output),
* ``baseline`` reproduces the documented ``ingest_grounding_corpus`` Tier-1
  shape (mirrored here, since ``rag`` can't be imported),
* per-format doc shapes match their axes,
* ``list_formats`` returns every ``formats/*.yml`` id,
* per-format doc counts over all 85 dashboards.
"""

from __future__ import annotations

import pytest

from project.ai.tools import gen_tier0
from project.ai.tests.eval.corpus_fitness_renderer import (
    BASELINE_FORMAT_ID,
    FormatSpec,
    list_formats,
    load_format,
    parse_corpus,
    render_corpus_variant,
)

# Corpus facts (asserted below so a corpus re-pin that changes them fails loud).
EXPECTED_DASHBOARDS = 85
EXPECTED_TIER2_PANELS = 795

# Curated budget (formats/README.md). id -> (tier1 count, tier2 count).
EXPECTED_FORMATS = {
    "baseline": (85, 0),
    "verbose": (85, 0),
    "no_fields": (85, 0),
    "viz_keywords": (85, 0),
    "tiered": (85, 795),
    "rich": (85, 795),
}


@pytest.fixture(scope="module")
def corpus():
    """Parsed ``(entries, viz_by_uuid)`` from the vendored corpus."""
    return parse_corpus()


def _mirror_ingest_tier1(e: dict) -> dict:
    """The exact Tier-1 doc ``ingest_grounding_corpus`` builds (sans embedding).

    Mirrored here because ``rag.py`` can't be imported (httpx). Kept in lockstep
    with ``rag.ingest_grounding_corpus`` via ``formats/README.md``.
    """
    return {
        "tier": "1",
        "uuid": e["uuid"],
        "title": e["title"],
        "text": gen_tier0._first_sentence(e.get("description") or ""),
        "keywords": " ".join(e.get("fields_of_interest") or []),
    }


def _split(docs: list[dict]) -> tuple[list[dict], list[dict]]:
    t1 = [d for d in docs if d["tier"] == "1"]
    t2 = [d for d in docs if d["tier"] == "2"]
    return t1, t2


# --------------------------------------------------------------------------
# Corpus sanity
# --------------------------------------------------------------------------


def test_corpus_facts(corpus):
    entries, viz = corpus
    assert len(entries) == EXPECTED_DASHBOARDS
    assert sum(len(viz.get(e["uuid"], [])) for e in entries) == EXPECTED_TIER2_PANELS


# --------------------------------------------------------------------------
# Format discovery / loading
# --------------------------------------------------------------------------


def test_list_formats_returns_all_yml_ids():
    assert list_formats() == sorted(EXPECTED_FORMATS)


@pytest.mark.parametrize("fmt_id", sorted(EXPECTED_FORMATS))
def test_load_format_roundtrip(fmt_id):
    spec = load_format(fmt_id)
    assert isinstance(spec, FormatSpec)
    assert spec.id == fmt_id


def test_load_unknown_format_raises():
    with pytest.raises(FileNotFoundError):
        load_format("does_not_exist")


def test_format_spec_rejects_unknown_key():
    with pytest.raises(Exception):
        FormatSpec.model_validate({"id": "x", "bogus_axis": True})


# --------------------------------------------------------------------------
# Determinism
# --------------------------------------------------------------------------


@pytest.mark.parametrize("fmt_id", sorted(EXPECTED_FORMATS))
def test_render_is_deterministic(corpus, fmt_id):
    entries, viz = corpus
    spec = load_format(fmt_id)
    first = render_corpus_variant(entries, viz, spec)
    second = render_corpus_variant(entries, viz, spec)
    assert first == second
    # Independent of input identity: re-parsing yields an identical render.
    entries2, viz2 = parse_corpus()
    assert render_corpus_variant(entries2, viz2, spec) == first


# --------------------------------------------------------------------------
# Baseline fidelity
# --------------------------------------------------------------------------


def test_baseline_reproduces_ingest_tier1_shape(corpus):
    entries, viz = corpus
    docs = render_corpus_variant(entries, viz, load_format(BASELINE_FORMAT_ID))
    t1, t2 = _split(docs)
    # Byte-for-byte the ingest Tier-1 doc set, in corpus order, and no Tier-2.
    assert t1 == [_mirror_ingest_tier1(e) for e in entries]
    assert t2 == []


# --------------------------------------------------------------------------
# Per-format doc counts
# --------------------------------------------------------------------------


@pytest.mark.parametrize("fmt_id,counts", sorted(EXPECTED_FORMATS.items()))
def test_per_format_doc_counts(corpus, fmt_id, counts):
    entries, viz = corpus
    docs = render_corpus_variant(entries, viz, load_format(fmt_id))
    t1, t2 = _split(docs)
    exp_t1, exp_t2 = counts
    assert len(t1) == exp_t1
    assert len(t2) == exp_t2
    # Every doc carries the invariant keys; Tier-1 also carries text+keywords.
    for d in docs:
        assert set(d) >= {"tier", "uuid", "title", "text"}
    for d in t1:
        assert "keywords" in d


# --------------------------------------------------------------------------
# Per-axis shape assertions
# --------------------------------------------------------------------------


def test_verbosity_axis(corpus):
    entries, viz = corpus
    terse, _ = _split(render_corpus_variant(entries, viz, load_format("baseline")))
    verbose, _ = _split(render_corpus_variant(entries, viz, load_format("verbose")))
    by_uuid_terse = {d["uuid"]: d for d in terse}
    changed = 0
    for d in verbose:
        t = by_uuid_terse[d["uuid"]]
        # verbose text is a superset (starts with the terse first sentence).
        assert d["text"].startswith(t["text"]) or d["text"] == t["text"]
        # keywords unchanged (only the verbosity axis moved).
        assert d["keywords"] == t["keywords"]
        if d["text"] != t["text"]:
            changed += 1
    # The overwhelming majority have a multi-sentence lead paragraph.
    assert changed >= 80


def test_fields_off_empties_keywords(corpus):
    entries, viz = corpus
    t1, _ = _split(render_corpus_variant(entries, viz, load_format("no_fields")))
    assert all(d["keywords"] == "" for d in t1)


def test_viz_keywords_axis_appends_panels(corpus):
    entries, viz = corpus
    base = {d["uuid"]: d for d in _split(
        render_corpus_variant(entries, viz, load_format("baseline")))[0]}
    vk, _ = _split(render_corpus_variant(entries, viz, load_format("viz_keywords")))
    appended = 0
    for d in vk:
        b = base[d["uuid"]]
        panels = viz.get(d["uuid"], [])
        if panels:
            expected_suffix = " ".join(panels)
            assert d["keywords"].endswith(expected_suffix)
            # Fields (if any) still lead the keywords.
            assert d["keywords"].startswith(b["keywords"])
            if b["keywords"]:
                assert len(d["keywords"]) > len(b["keywords"])
            appended += 1
    assert appended == EXPECTED_DASHBOARDS  # all 85 have >=1 panel


def test_tier_scope_emits_tier2(corpus):
    entries, viz = corpus
    docs = render_corpus_variant(entries, viz, load_format("tiered"))
    _, t2 = _split(docs)
    assert len(t2) == EXPECTED_TIER2_PANELS
    # Tier-2 doc shape mirrors ingest: title=panel, text="panel (dashboard)".
    titles = {e["uuid"]: e["title"] for e in entries}
    for d in t2:
        assert d["text"] == f'{d["title"]} ({titles[d["uuid"]]})'
        assert "keywords" not in d  # ingest Tier-2 carries no keywords


def test_rich_is_verbose_plus_viz_plus_tier2(corpus):
    entries, viz = corpus
    t1, t2 = _split(render_corpus_variant(entries, viz, load_format("rich")))
    verbose_t1 = {d["uuid"]: d for d in _split(
        render_corpus_variant(entries, viz, load_format("verbose")))[0]}
    assert len(t2) == EXPECTED_TIER2_PANELS
    for d in t1:
        v = verbose_t1[d["uuid"]]
        assert d["text"] == v["text"]  # verbose text
        panels = viz.get(d["uuid"], [])
        if panels:
            assert d["keywords"].endswith(" ".join(panels))  # viz folded in
