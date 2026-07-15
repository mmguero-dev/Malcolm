"""Hermetic unit tests for the shared param-content scorer.

Import-light: exercises only :func:`project.ai.tests.eval.scorer.param_score`
(stdlib only, no langgraph/flask). Run in the production-pinned venv via::

    cd api && PYTHONPATH=. ../.venv/bin/python -m pytest \
        project/ai/tests/eval/test_scorer.py -q
"""

from __future__ import annotations

import pytest

from project.ai.tests.eval.scorer import param_score


# --------------------------------------------------------------------------
# Empty / vacuous expected  ->  1.0
# --------------------------------------------------------------------------


def test_empty_expected_is_vacuously_one_regardless_of_actual():
    assert param_score({}, {"anything": 1}) == 1.0
    assert param_score({}, {}) == 1.0
    assert param_score({}, {"filters": {"source.ip": "10.0.0.1"}}) == 1.0


def test_seed_path_semantics_empty_expected_scores_one():
    # The frozen 14-query seed shard has expected_params == {} for every record,
    # so param_score is vacuously 1.0. This is the invariant that makes the
    # additive benchmark wiring inert on the routing OpenSearch index.
    assert param_score({}, {"query": "10.50.1.10"}) == 1.0


def test_non_dict_expected_is_treated_as_no_constraint():
    assert param_score(None, {"a": 1}) == 1.0  # type: ignore[arg-type]


# --------------------------------------------------------------------------
# Exact match  ->  1.0
# --------------------------------------------------------------------------


def test_exact_scalar_match():
    assert param_score({"query": "10.50.1.10"}, {"query": "10.50.1.10"}) == 1.0


def test_exact_multi_field_match():
    expected = {"query": "ssh dashboard", "index": "sessions-*"}
    assert param_score(expected, dict(expected)) == 1.0


def test_extra_actual_keys_are_ignored():
    assert param_score({"query": "x"}, {"query": "x", "limit": 50, "junk": True}) == 1.0


# --------------------------------------------------------------------------
# Total mismatch  ->  0.0
# --------------------------------------------------------------------------


def test_total_value_mismatch():
    assert param_score({"a": "1", "b": "2"}, {"a": "9", "b": "8"}) == 0.0


def test_all_keys_missing_from_actual():
    assert param_score({"a": 1, "b": 2}, {}) == 0.0


def test_non_dict_actual_is_treated_as_empty():
    assert param_score({"a": 1}, None) == 0.0  # type: ignore[arg-type]
    assert param_score({"a": 1}, "not-a-dict") == 0.0  # type: ignore[arg-type]


# --------------------------------------------------------------------------
# Partial credit fractions
# --------------------------------------------------------------------------


def test_half_match_two_fields():
    assert param_score({"a": 1, "b": 2}, {"a": 1, "b": 999}) == 0.5


def test_missing_one_of_two_keys_is_half():
    assert param_score({"a": 1, "b": 2}, {"a": 1}) == 0.5


def test_one_of_three_fields_is_one_third():
    score = param_score({"a": 1, "b": 2, "c": 3}, {"a": 1, "b": 99, "c": 99})
    assert score == pytest.approx(1 / 3)


def test_two_of_three_fields_is_two_thirds():
    score = param_score({"a": 1, "b": 2, "c": 3}, {"a": 1, "b": 2, "c": 99})
    assert score == pytest.approx(2 / 3)


# --------------------------------------------------------------------------
# Normalized scalar equality
# --------------------------------------------------------------------------


def test_case_insensitive_scalar_match():
    assert param_score({"proto": "DNS"}, {"proto": "dns"}) == 1.0


def test_number_and_string_scalar_match():
    assert param_score({"limit": 10}, {"limit": "10"}) == 1.0


def test_whitespace_is_stripped():
    assert param_score({"q": " lateral movement "}, {"q": "lateral movement"}) == 1.0


# --------------------------------------------------------------------------
# Nested ECS-filter dicts (recursion)
# --------------------------------------------------------------------------


def test_nested_ecs_filter_exact_match():
    expected = {
        "filters": {"source.ip": "10.200.1.252", "network.protocol": "dns"},
        "time_from": "",
        "time_to": "",
    }
    assert param_score(expected, dict(expected)) == 1.0


def test_nested_ecs_filter_partial_case():
    # One of the two filter fields matches -> filters sub-score 0.5. It is the
    # only expected top-level key, so param_score == 0.5.
    expected = {"filters": {"source.ip": "10.0.0.1", "destination.ip": "10.0.0.2"}}
    actual = {"filters": {"source.ip": "10.0.0.1", "destination.ip": "9.9.9.9"}}
    assert param_score(expected, actual) == 0.5


def test_nested_dict_missing_in_actual_scores_zero():
    expected = {"filters": {"source.ip": "10.0.0.1"}}
    assert param_score(expected, {}) == 0.0


def test_nested_expected_dict_against_non_dict_actual_scores_zero():
    expected = {"filters": {"source.ip": "10.0.0.1"}}
    assert param_score(expected, {"filters": "10.0.0.1"}) == 0.0


def test_empty_nested_expected_dict_is_vacuous():
    # An empty expected nested dict imposes no constraint on that field.
    assert param_score({"filters": {}}, {"filters": {"source.ip": "x"}}) == 1.0


def test_mixed_top_level_and_nested_partial():
    # filters fully matches (1.0), time_from matches (1.0), time_to mismatches
    # (0.0) -> mean over 3 top-level keys == 2/3.
    expected = {
        "filters": {"source.ip": "10.0.0.1"},
        "time_from": "2024-01-01",
        "time_to": "2024-01-31",
    }
    actual = {
        "filters": {"source.ip": "10.0.0.1"},
        "time_from": "2024-01-01",
        "time_to": "WRONG",
    }
    assert param_score(expected, actual) == pytest.approx(2 / 3)


# --------------------------------------------------------------------------
# List values (ECS OR-groups)
# --------------------------------------------------------------------------


def test_list_exact_match_order_independent():
    expected = {"filters": {"source.ip": ["10.0.0.1", "10.0.0.2"]}}
    actual = {"filters": {"source.ip": ["10.0.0.2", "10.0.0.1"]}}
    assert param_score(expected, actual) == 1.0


def test_list_partial_credit():
    # One of two expected list items present -> 0.5 for that field (sole key).
    expected = {"filters": {"source.ip": ["10.0.0.1", "10.0.0.2"]}}
    actual = {"filters": {"source.ip": ["10.0.0.1", "8.8.8.8"]}}
    assert param_score(expected, actual) == 0.5


def test_scalar_actual_matches_single_item_list():
    expected = {"filters": {"source.ip": ["10.0.0.1"]}}
    actual = {"filters": {"source.ip": "10.0.0.1"}}
    assert param_score(expected, actual) == 1.0


# --------------------------------------------------------------------------
# Return contract: always a float in [0, 1]
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "expected, actual",
    [
        ({}, {}),
        ({"a": 1}, {"a": 1}),
        ({"a": 1, "b": 2}, {"a": 1}),
        ({"a": 1, "b": 2, "c": 3}, {"a": 9}),
        ({"filters": {"x": "1", "y": "2"}}, {"filters": {"x": "1"}}),
    ],
)
def test_return_is_float_in_unit_interval(expected, actual):
    score = param_score(expected, actual)
    assert isinstance(score, float)
    assert 0.0 <= score <= 1.0
