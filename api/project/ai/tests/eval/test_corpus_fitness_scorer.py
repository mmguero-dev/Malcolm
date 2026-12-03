"""Hermetic unit tests for the judge-free corpus-fitness UUID qrels scorer.

Import-light: exercises only
:mod:`project.ai.tests.eval.corpus_fitness_scorer` (stdlib ``math`` + pydantic;
no langgraph/flask/opensearch/rag) plus the pydantic-only
:class:`CorpusFitnessRecord` it consumes. Every assertion is a **known input ->
exact expected value** (mirroring ``test_scorer.py``): deterministic IR
arithmetic with no LLM-judge. Run in the pinned venv via::

    cd api && PYTHONPATH=. ../.venv/bin/python -m pytest \
        project/ai/tests/eval/test_corpus_fitness_scorer.py -v
"""

from __future__ import annotations

import math

import pytest

from project.ai.tests.eval.corpus_fitness_loader import (
    CorpusFitnessRecord,
    make_record_id,
)
from project.ai.tests.eval.corpus_fitness_scorer import (
    citation_exact_match,
    mrr,
    ndcg_at_k,
    recall_at_k,
    score_query,
    tier_correct,
)

# Two well-formed, lowercase gold UUIDs for the record-level tests.
GOLD = "11111111-1111-1111-1111-111111111111"
OTHER = "22222222-2222-2222-2222-222222222222"
THIRD = "33333333-3333-3333-3333-333333333333"


def _record(query: str, gold_uuids: list[str], tier_expected: str) -> CorpusFitnessRecord:
    return CorpusFitnessRecord(
        id=make_record_id(query),
        query=query,
        gold_uuids=gold_uuids,
        tier_expected=tier_expected,
    )


# --------------------------------------------------------------------------
# recall_at_k
# --------------------------------------------------------------------------


def test_recall_single_gold_top_hit():
    assert recall_at_k({"a"}, ["a", "b"], 1) == 1.0


def test_recall_half_of_two_gold_in_top_three():
    assert recall_at_k({"a", "b"}, ["a", "x", "y"], 3) == 0.5


def test_recall_zero_when_gold_below_cutoff():
    assert recall_at_k({"a", "b"}, ["x", "y", "a"], 1) == 0.0


def test_recall_full_when_all_gold_within_k():
    assert recall_at_k({"a", "b"}, ["a", "b", "c"], 3) == 1.0


def test_recall_k_larger_than_list_is_full():
    assert recall_at_k({"a", "b"}, ["a", "b"], 5) == 1.0


def test_recall_is_case_insensitive():
    assert recall_at_k({"ABC"}, ["abc"], 1) == 1.0


def test_recall_k_zero_is_zero_for_nonempty_gold():
    assert recall_at_k({"a"}, ["a"], 0) == 0.0


def test_recall_dedups_repeated_retrieved():
    # After de-dup the ranked list is just ["a"]; only 1 of the 2 gold present.
    assert recall_at_k({"a", "b"}, ["a", "a", "a"], 3) == 0.5


# --------------------------------------------------------------------------
# mrr
# --------------------------------------------------------------------------


def test_mrr_first_gold_at_rank_two():
    assert mrr({"b"}, ["a", "b", "c"]) == 0.5


def test_mrr_gold_at_rank_one():
    assert mrr({"a"}, ["a", "b", "c"]) == 1.0


def test_mrr_gold_at_rank_three():
    assert mrr({"c"}, ["a", "b", "c"]) == pytest.approx(1 / 3)


def test_mrr_no_gold_present_is_zero():
    assert mrr({"z"}, ["a", "b", "c"]) == 0.0


def test_mrr_is_case_insensitive():
    assert mrr({"B"}, ["a", "b"]) == 0.5


# --------------------------------------------------------------------------
# ndcg_at_k  (hand-computed values)
# --------------------------------------------------------------------------


def test_ndcg_perfect_single_hit_at_rank_one():
    assert ndcg_at_k({"a"}, ["a", "b"], 2) == 1.0


def test_ndcg_single_hit_at_rank_two_is_reciprocal_log2_3():
    # DCG = 1/log2(3), IDCG = 1/log2(2) = 1.0  ->  nDCG = 1/log2(3).
    # Hand-computed constant: 1/1.584962500721156 == 0.6309297535714574.
    assert ndcg_at_k({"a"}, ["b", "a"], 2) == pytest.approx(0.6309297535714574)


def test_ndcg_two_gold_perfect_order():
    assert ndcg_at_k({"a", "b"}, ["a", "b"], 2) == 1.0


def test_ndcg_two_gold_with_leading_miss():
    # top3 = [x, a, b]: DCG = 1/log2(3) + 1/log2(4); IDCG = 1/log2(2) + 1/log2(3).
    expected = (1 / math.log2(3) + 1 / math.log2(4)) / (
        1 / math.log2(2) + 1 / math.log2(3)
    )
    assert ndcg_at_k({"a", "b"}, ["x", "a", "b"], 3) == pytest.approx(expected)
    # sanity: hand decimal to 7 sig figs
    assert ndcg_at_k({"a", "b"}, ["x", "a", "b"], 3) == pytest.approx(0.6934264, rel=1e-6)


def test_ndcg_no_hit_is_zero():
    assert ndcg_at_k({"z"}, ["a", "b"], 2) == 0.0


def test_ndcg_k_zero_is_zero_for_nonempty_gold():
    assert ndcg_at_k({"a"}, ["a"], 0) == 0.0


# --------------------------------------------------------------------------
# citation_exact_match
# --------------------------------------------------------------------------


def test_citation_exact_match_case_insensitive():
    assert citation_exact_match({"a"}, "A") == 1.0


def test_citation_wrong_uuid_is_miss():
    assert citation_exact_match({"a"}, "b") == 0.0


def test_citation_none_is_miss_for_nonempty_gold():
    assert citation_exact_match({"a"}, None) == 0.0


def test_citation_empty_string_is_miss_for_nonempty_gold():
    assert citation_exact_match({"a"}, "") == 0.0
    assert citation_exact_match({"a"}, "   ") == 0.0


# --------------------------------------------------------------------------
# Empty-gold ("should-miss") semantics
# --------------------------------------------------------------------------


def test_empty_gold_recall_is_vacuously_one():
    assert recall_at_k(set(), ["anything"], 5) == 1.0
    assert recall_at_k(set(), [], 5) == 1.0


def test_empty_gold_mrr_is_vacuously_one():
    assert mrr(set(), ["a"]) == 1.0


def test_empty_gold_ndcg_is_vacuously_one():
    assert ndcg_at_k(set(), ["a"], 5) == 1.0


def test_empty_gold_citation_rewards_declining():
    assert citation_exact_match(set(), None) == 1.0
    assert citation_exact_match(set(), "") == 1.0
    assert citation_exact_match(set(), "   ") == 1.0


def test_empty_gold_citation_penalizes_false_grounding():
    assert citation_exact_match(set(), "a") == 0.0


# --------------------------------------------------------------------------
# tier_correct  (OQ-007 deterministic comparison)
# --------------------------------------------------------------------------


def test_tier_correct_exact_match_is_true():
    assert tier_correct("1", "1") is True
    assert tier_correct("2", "2") is True


def test_tier_correct_mismatch_is_false():
    assert tier_correct("2", "1") is False
    assert tier_correct("1", "none") is False


def test_tier_correct_none_hit_maps_to_none_tier():
    assert tier_correct(None, "none") is True
    assert tier_correct("none", "none") is True


def test_tier_correct_none_hit_against_tiered_expected_is_false():
    assert tier_correct(None, "1") is False


def test_tier_correct_returns_bool():
    assert isinstance(tier_correct("1", "1"), bool)


# --------------------------------------------------------------------------
# score_query  (the OQ-007 join point + full metric bundle)
# --------------------------------------------------------------------------

_BUNDLE_KEYS = {
    "recall@1",
    "recall@3",
    "recall@5",
    "mrr",
    "ndcg@5",
    "citation_exact_match",
    "tier_hit",
    "tier_expected",
    "tier_correct",
}


def test_score_query_perfect_tier1_bundle():
    rec = _record("which dashboard shows dns?", [GOLD], "1")
    bundle = score_query(rec, retrieved_uuids=[GOLD, OTHER], tier_hit="1", cited_uuid=GOLD)

    assert set(bundle) == _BUNDLE_KEYS
    assert bundle["recall@1"] == 1.0
    assert bundle["recall@3"] == 1.0
    assert bundle["recall@5"] == 1.0
    assert bundle["mrr"] == 1.0
    assert bundle["ndcg@5"] == 1.0
    assert bundle["citation_exact_match"] == 1.0
    assert bundle["tier_hit"] == "1"
    assert bundle["tier_expected"] == "1"
    assert bundle["tier_correct"] is True


def test_score_query_tier_join_reads_expected_from_record():
    # tier_expected comes from the RECORD (not inferred); tier_hit disagrees.
    rec = _record("panel-only query", [GOLD], "2")
    bundle = score_query(rec, retrieved_uuids=[OTHER], tier_hit="1", cited_uuid=None)

    assert bundle["recall@1"] == 0.0
    assert bundle["recall@5"] == 0.0
    assert bundle["mrr"] == 0.0
    assert bundle["ndcg@5"] == 0.0
    assert bundle["citation_exact_match"] == 0.0
    assert bundle["tier_hit"] == "1"
    assert bundle["tier_expected"] == "2"  # joined off the record
    assert bundle["tier_correct"] is False


def test_score_query_empty_gold_none_record():
    rec = _record("no good dashboard exists", [], "none")
    bundle = score_query(rec, retrieved_uuids=[OTHER], tier_hit="none", cited_uuid=None)

    assert bundle["recall@1"] == 1.0  # vacuous
    assert bundle["recall@5"] == 1.0
    assert bundle["mrr"] == 1.0
    assert bundle["ndcg@5"] == 1.0
    assert bundle["citation_exact_match"] == 1.0  # correctly declined
    assert bundle["tier_hit"] == "none"
    assert bundle["tier_expected"] == "none"
    assert bundle["tier_correct"] is True


def test_score_query_none_tier_hit_coerced_to_none_in_bundle():
    rec = _record("still no dashboard", [], "none")
    bundle = score_query(rec, retrieved_uuids=[], tier_hit=None, cited_uuid=None)

    assert bundle["tier_hit"] == "none"
    assert bundle["tier_correct"] is True


def test_score_query_partial_recall_ranking():
    rec = _record("two gold dashboards", [GOLD, OTHER], "1")
    # only GOLD retrieved, at rank 2 (THIRD is a miss at rank 1)
    bundle = score_query(rec, retrieved_uuids=[THIRD, GOLD], tier_hit="1", cited_uuid=GOLD)

    assert bundle["recall@1"] == 0.0  # GOLD not in top-1
    assert bundle["recall@3"] == 0.5  # 1 of 2 gold within top-3
    assert bundle["mrr"] == 0.5  # first gold at rank 2
    assert bundle["citation_exact_match"] == 1.0
    assert bundle["tier_correct"] is True


def test_score_query_case_insensitive_join():
    # Loader stores gold lowercase; retriever/citation echo uppercase.
    rec = _record("case test", [GOLD], "1")
    bundle = score_query(
        rec,
        retrieved_uuids=[GOLD.upper()],
        tier_hit="1",
        cited_uuid=GOLD.upper(),
    )
    assert bundle["recall@1"] == 1.0
    assert bundle["citation_exact_match"] == 1.0


def test_score_query_custom_ks_changes_keys_and_ndcg_cutoff():
    rec = _record("custom ks", [GOLD], "1")
    bundle = score_query(rec, retrieved_uuids=[GOLD], tier_hit="1", ks=(2,))
    assert set(bundle) == {
        "recall@2",
        "mrr",
        "ndcg@2",
        "citation_exact_match",
        "tier_hit",
        "tier_expected",
        "tier_correct",
    }
    assert bundle["recall@2"] == 1.0
    assert bundle["ndcg@2"] == 1.0
