"""Integrity gate for the corpus-fitness gold set (M2-I1-01).

This is the load-bearing ground truth the whole M2-I1 iteration scores against,
so its integrity test is deliberately strict. It asserts the schema/loader
contract AND — the crux — **bidirectional reconciliation**: every gold UUID
must resolve on BOTH sides (the vendored ``llm-doc`` corpus, the *content*
source-of-truth, AND the ``config/dashboards/*.yml`` catalog, the *UUID
keyspace*). A gold UUID that resolves on only one side fails loudly here rather
than silently mis-scoring retrieval downstream. See
``config/grounding/CORPUS_CONTRACT.md`` §4 for the reconciliation definition.

Hermetic: imports only the import-light loader (stdlib + pydantic) plus the
import-light corpus parser (``tools.gen_tier0``) and catalog discovery
(``config.dashboards.catalog``), both of which need only pyyaml. Never stands
up the LangGraph runtime, so it runs anywhere the ``api/`` conftest stub is
active.
"""

from __future__ import annotations

from project.ai.config.dashboards.catalog import DashboardCatalog, _discover_dashboards
from project.ai.tests.eval.corpus_fitness_loader import (
    CORPUS_FITNESS_VERSION,
    TIER_EXPECTED_VALUES,
    CorpusFitnessRecord,
    load_corpus_fitness,
    make_record_id,
)
from project.ai.tools import gen_tier0


# --------------------------------------------------------------------------
# Reconciliation keyspaces (the two sides every non-empty gold UUID must join)
# --------------------------------------------------------------------------


def _corpus_uuids() -> set[str]:
    """UUID set parsed from the vendored corpus via the shipped parser.

    Reuses ``gen_tier0._parse_entries`` (do NOT re-implement a parser) — the
    same content source-of-truth the Tier-0 generator consumes.
    """
    lines = gen_tier0._CORPUS_FILE.read_text(encoding="utf-8").splitlines()
    return {e["uuid"].lower() for e in gen_tier0._parse_entries(lines)}


def _catalog_uuids() -> set[str]:
    """UUID keyspace from ``config/dashboards/*.yml`` (lowercased)."""
    entries, _profiles, _low = _discover_dashboards()
    return {str(u).lower() for u in entries}


CORPUS_UUIDS = _corpus_uuids()
CATALOG_UUIDS = _catalog_uuids()


# --------------------------------------------------------------------------
# Schema / loader contract
# --------------------------------------------------------------------------


def test_records_load_and_validate():
    recs = load_corpus_fitness()
    assert recs, "corpus-fitness gold set is empty"
    assert all(isinstance(r, CorpusFitnessRecord) for r in recs)
    # Authored in the 18-24 range (M2-I1-01 decision 3).
    assert 18 <= len(recs) <= 24, f"unexpected gold-set size {len(recs)}"


def test_loader_round_trips_deterministically():
    a = load_corpus_fitness()
    b = load_corpus_fitness()
    assert [r.model_dump() for r in a] == [r.model_dump() for r in b]
    # Deterministic order: sorted by (stratum, seq, id).
    keyed = sorted(
        a, key=lambda r: (r.stratum, r.seq if r.seq is not None else 1_000_000, r.id)
    )
    assert [r.id for r in a] == [r.id for r in keyed]


def test_version_and_tier_enum_surface():
    assert CORPUS_FITNESS_VERSION == "1.0.0"
    assert TIER_EXPECTED_VALUES == frozenset({"1", "2", "none"})


# --------------------------------------------------------------------------
# tier_expected contract (values + none<->empty invariant)
# --------------------------------------------------------------------------


def test_tier_expected_values_are_enumerated():
    recs = load_corpus_fitness()
    assert all(r.tier_expected in TIER_EXPECTED_VALUES for r in recs)


def test_tier_none_iff_gold_empty():
    recs = load_corpus_fitness()
    for r in recs:
        assert (r.tier_expected == "none") == (r.gold_uuids == []), (
            f"record {r.id!r}: tier_expected=='none' must hold IFF gold_uuids==[]"
        )


def test_all_three_tier_labels_represented():
    tiers = {r.tier_expected for r in load_corpus_fitness()}
    assert tiers == {"1", "2", "none"}, f"missing tier labels: {tiers}"


# --------------------------------------------------------------------------
# Reconciliation — the load-bearing guard (fail loudly)
# --------------------------------------------------------------------------


def test_every_gold_uuid_resolves_in_corpus():
    for r in load_corpus_fitness():
        for u in r.gold_uuids:
            assert u in CORPUS_UUIDS, (
                f"record {r.id!r}: gold UUID {u} not in the vendored corpus "
                f"keyspace (content source-of-truth) — fix the gold or re-pin"
            )


def test_every_gold_uuid_resolves_in_catalog():
    catalog = DashboardCatalog()
    for r in load_corpus_fitness():
        for u in r.gold_uuids:
            assert u in CATALOG_UUIDS and catalog.exists(u), (
                f"record {r.id!r}: gold UUID {u} not in the config/dashboards "
                f"catalog keyspace — fix the gold or add the dashboard"
            )


def test_gold_uuids_are_in_the_reconciled_intersection():
    # Stronger restatement of the two tests above: every non-empty gold UUID
    # lives in corpus∩catalog (never a corpus-only orphan per
    # RECONCILE_EXCEPTIONS.yml, never a catalog-only one).
    intersection = CORPUS_UUIDS & CATALOG_UUIDS
    for r in load_corpus_fitness():
        for u in r.gold_uuids:
            assert u in intersection, (
                f"record {r.id!r}: gold UUID {u} is not in corpus∩catalog"
            )


def test_gold_uuids_are_wellformed():
    for r in load_corpus_fitness():
        for u in r.gold_uuids:
            assert u == u.lower(), f"gold UUID not lowercase: {u}"
            assert len(u) == 36, f"gold UUID not 36 chars: {u!r}"
            assert u.count("-") == 4, f"gold UUID not 8-4-4-4-12 shape: {u!r}"


# --------------------------------------------------------------------------
# Record ids (unique + deterministic)
# --------------------------------------------------------------------------


def test_ids_unique_and_deterministic():
    recs = load_corpus_fitness()
    for r in recs:
        assert r.id == make_record_id(r.query), (
            f"record {r.id!r}: id is not make_record_id(query) — regenerate"
        )
    assert len({r.id for r in recs}) == len(recs), "duplicate record ids"


def test_queries_are_unique():
    queries = [r.query for r in load_corpus_fitness()]
    assert len(queries) == len(set(queries)), "duplicate query text"


# --------------------------------------------------------------------------
# Filter API (AND semantics, mirrors the routing loader)
# --------------------------------------------------------------------------


def test_filter_by_tier_expected():
    for tier in ("1", "2", "none"):
        recs = load_corpus_fitness(tier_expected=tier)
        assert recs
        assert all(r.tier_expected == tier for r in recs)


def test_filter_combination_is_and():
    # A tier-"none" record can never carry split!=test AND still be "none"; use
    # a contradiction that must be empty: tier "none" AND stratum "does-not-exist".
    assert load_corpus_fitness(tier_expected="none", stratum="nope") == []
