"""Hermetic tests for the model-fitness confidence intervals (M2-I2-04).

No network, no Ollama, no OpenSearch, no LangGraph on the module under test:
every fixture is a synthetic ``model_fitness/1.0`` cell built by hand. The point
of the module is to be trustworthy *offline* and *reproducibly*, so the tests
must be too — every bootstrap here is seeded and every assertion is exact or has
a stated tolerance.
"""

from __future__ import annotations

import math
import subprocess
import sys
import textwrap

import pytest

from project.ai.tests.eval.matrix_stats import (
    CELL_STATUS_OK,
    CI_COLUMNS,
    CI_EMPTY,
    CI_METHOD,
    CI_OK,
    CI_TOO_FEW,
    CI_UNMEASURED,
    DEFAULT_CONFIDENCE,
    DEFAULT_RESAMPLES,
    DEFAULT_SEED,
    METRICS,
    MIN_BOOTSTRAP_N,
    MIN_RESAMPLES,
    RUN_SPREAD_CAVEAT,
    TIE_BAND,
    VERDICT_A,
    VERDICT_B,
    VERDICT_TIED,
    VERDICT_UNMEASURED,
    ConfidenceInterval,
    PairedDifference,
    UnstableRunSpread,
    _percentile,
    annotate_cell,
    bootstrap_ci,
    cell_ci,
    cell_paired_ci,
    cell_run_spread,
    paired_bootstrap_ci,
)

# --------------------------------------------------------------------------
# Fixtures — shaped exactly like matrix_runner's cell records
# --------------------------------------------------------------------------

#: The real held-out test split size. The bootstrap's design point: M2-I2-01
#: verified the corpus is 205 TOTAL (train 83 / dev 83 / test 39) and the matrix
#: scores ``split="test"`` only, overturning an earlier claim of n=205.
TEST_SPLIT_N = 39


def make_record(
    record_id: str,
    *,
    route: float = 1.0,
    param: float = 1.0,
    route_scores=None,
    param_scores=None,
) -> dict:
    """One ``RecordScore.to_dict()``-shaped record (median + per-run lists)."""
    return {
        "record_id": record_id,
        "query": f"query {record_id}",
        "expected_tool": "search_logs",
        "stratum": "core",
        "split": "test",
        "route_score": route,
        "param_score": param,
        "route_scores": [route] * 3 if route_scores is None else list(route_scores),
        "param_scores": [param] * 3 if param_scores is None else list(param_scores),
        "tools": ["search_logs"] * 3,
        "safes": [True] * 3,
        "errors": [],
    }


def make_cell(
    *,
    model: str = "phi4-q4_K_M",
    status: str = CELL_STATUS_OK,
    records=None,
    route_score: float | None = None,
    param_score: float | None = None,
    error: str | None = None,
) -> dict:
    """A ``model_fitness/1.0`` cell. Corpus scores default to the record means."""
    records = [] if records is None else list(records)
    if route_score is None and status == CELL_STATUS_OK:
        route_score = (
            sum(r["route_score"] for r in records) / len(records) if records else 0.0
        )
    if param_score is None and status == CELL_STATUS_OK:
        param_score = (
            sum(r["param_score"] for r in records) / len(records) if records else 0.0
        )
    cell = {
        "schema": "model_fitness/1.0",
        "run_id": "20260716_120000",
        "timestamp": "2026-07-16T12:00:00+00:00",
        "model": model,
        "family": "phi4",
        "quant": "q4_K_M",
        "hardware_class": "rlyeh-gpu-24gb",
        "split": "test",
        "stratum": "all",
        "corpus_version": "1.0",
        "git_sha": "deadbeef",
        "runs": 3,
        "n_records": len(records),
        "n_errors": 0,
        "status": status,
        "route_score": route_score,
        "param_score": param_score,
        "records": records,
    }
    if error is not None:
        cell["error"] = error
    return cell


def scored_records(n: int, n_wrong: int, *, prefix: str = "r") -> list[dict]:
    """``n`` records of which the first ``n_wrong`` route incorrectly."""
    return [
        make_record(f"{prefix}{i}", route=(0.0 if i < n_wrong else 1.0))
        for i in range(n)
    ]


def normal_approx_half_width(scores, confidence_z: float = 1.959964) -> float:
    """``z * SE`` — the textbook interval the bootstrap of a mean must converge to."""
    n = len(scores)
    mean = sum(scores) / n
    var = sum((s - mean) ** 2 for s in scores) / (n - 1)
    return confidence_z * math.sqrt(var / n)


# --------------------------------------------------------------------------
# The percentile kernel — exact known answers
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "values, p, expected",
    [
        ([10.0, 20.0, 30.0], 0.0, 10.0),
        ([10.0, 20.0, 30.0], 1.0, 30.0),
        ([10.0, 20.0, 30.0], 0.5, 20.0),
        ([10.0, 20.0, 30.0], 0.25, 15.0),  # linear interpolation
        ([10.0, 20.0, 30.0], 0.75, 25.0),
        ([1.0, 2.0, 3.0, 4.0], 0.5, 2.5),  # interpolates between the middles
        ([1.0, 2.0, 3.0, 4.0], 0.1, 1.3),
        ([7.0], 0.5, 7.0),  # single value: every percentile is it
    ],
)
def test_percentile_matches_the_standard_linear_interpolation(values, p, expected):
    """Known-answer fixture: identical to ``numpy.percentile``'s default method."""
    assert _percentile(values, p) == pytest.approx(expected)


def test_percentile_of_an_empty_sequence_raises():
    with pytest.raises(ValueError, match="empty"):
        _percentile([], 0.5)


# --------------------------------------------------------------------------
# Bootstrap correctness
# --------------------------------------------------------------------------


def test_bootstrap_of_a_mean_converges_to_the_normal_approximation():
    """Known-answer: a bootstrap CI of a mean must track ``mean ± 1.96*SE``.

    This is the property that makes the method trustworthy at all — the bootstrap
    earns its keep by not *needing* the normal assumption, but where that
    assumption happens to hold the two must agree.
    """
    scores = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4)]
    ci = bootstrap_ci(scores)
    expected = normal_approx_half_width(scores)
    assert ci.half_width == pytest.approx(expected, abs=0.015)
    assert ci.point == pytest.approx(35 / 39, abs=1e-6)
    assert ci.low < ci.point < ci.high


def test_the_real_test_split_yields_the_disclosed_plus_minus_009():
    """At n=39 and route_score≈0.90 the marginal CI is ≈ ±0.09 — the wide,
    honest generalization figure the whitepaper is required to disclose.

    Pins the number the operator's statistical decision was sized against. If
    this moves, the "marginal CIs overlap for essentially every pair of models"
    conclusion — and therefore the need for the paired bootstrap — moves with it.
    """
    scores = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4)]
    ci = bootstrap_ci(scores)
    assert ci.n_records == 39
    assert 0.07 < ci.half_width < 0.11, (
        f"expected the disclosed ~±0.09 at n=39, got ±{ci.half_width}"
    )


def test_a_wider_confidence_gives_a_wider_interval():
    scores = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4)]
    narrow = bootstrap_ci(scores, confidence=0.80)
    wide = bootstrap_ci(scores, confidence=0.99)
    assert narrow.half_width < wide.half_width


def test_more_records_tighten_the_interval():
    """The interval must shrink ~1/sqrt(n) — it is a statement about n."""
    small = bootstrap_ci([r["route_score"] for r in scored_records(39, 4)])
    large = bootstrap_ci([r["route_score"] for r in scored_records(390, 40)])
    assert large.half_width < small.half_width
    # ~10x the records => ~sqrt(10) ≈ 3.16x tighter.
    assert small.half_width / large.half_width == pytest.approx(3.16, abs=0.7)


def test_the_ci_records_every_input_that_produced_it():
    """Mirrors ``FloorDerivation``: the number must be reproducible from itself."""
    ci = bootstrap_ci([1.0, 0.0] * 20, confidence=0.9, resamples=500, seed=7)
    assert (ci.method, ci.confidence, ci.resamples, ci.seed) == (
        CI_METHOD, 0.9, 500, 7,
    )
    assert ci.to_dict()["seed"] == 7


def test_bootstrap_ci_does_not_use_the_global_rng():
    """A local ``random.Random`` — the interval must not depend on unrelated calls.

    If the module reached for the global ``random`` module, seeding it here would
    change the answer.
    """
    import random

    baseline_ci = bootstrap_ci([1.0, 0.0] * 20, resamples=500)
    random.seed(999)
    [random.random() for _ in range(50)]
    assert bootstrap_ci([1.0, 0.0] * 20, resamples=500) == baseline_ci


# --------------------------------------------------------------------------
# Determinism — a published number that moves is not defensible
# --------------------------------------------------------------------------


def test_the_same_seed_gives_a_byte_identical_interval_twice():
    scores = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4)]
    first = bootstrap_ci(scores, seed=DEFAULT_SEED)
    second = bootstrap_ci(scores, seed=DEFAULT_SEED)
    assert first == second
    assert first.to_dict() == second.to_dict()


def test_the_default_seed_is_fixed_so_renders_are_reproducible():
    scores = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4)]
    assert bootstrap_ci(scores) == bootstrap_ci(scores, seed=DEFAULT_SEED)


def test_a_different_seed_moves_the_interval_slightly():
    """Sanity: the seed is actually driving the resampling (not ignored)."""
    scores = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4)]
    a = bootstrap_ci(scores, seed=1)
    b = bootstrap_ci(scores, seed=2)
    assert a != b
    # ...but Monte-Carlo error at 10k resamples must be far below the interval.
    assert a.half_width == pytest.approx(b.half_width, abs=0.01)


def test_paired_difference_is_seeded_and_reproducible():
    a = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4)]
    b = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 7)]
    assert paired_bootstrap_ci(a, b) == paired_bootstrap_ci(a, b)
    assert paired_bootstrap_ci(a, b, seed=1) != paired_bootstrap_ci(a, b, seed=2)


# --------------------------------------------------------------------------
# The paired bootstrap — the whole justification
# --------------------------------------------------------------------------


def test_a_model_against_itself_has_exactly_zero_difference():
    """**The definitive pairing test.** Same model both arms => the corpus draw
    cancels *exactly*, so the difference is [0, 0] with no width at all.

    This is the regression test for the shared-index construction in
    ``_bootstrap_columns``: if each column were resampled independently, this
    interval would be non-zero (roughly ±0.13 here) and every downstream tie
    verdict would be wrong. The marginal CI of the same data is ±0.09 — the gap
    between that and this exact zero *is* what pairing buys.
    """
    scores = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4)]
    diff = paired_bootstrap_ci(scores, scores)
    assert (diff.point, diff.low, diff.high, diff.half_width) == (0.0, 0.0, 0.0, 0.0)
    assert diff.verdict == VERDICT_TIED
    # ...while the marginal over the identical data is anything but precise.
    assert bootstrap_ci(scores).half_width > 0.07


def test_paired_is_tighter_than_treating_the_two_models_as_independent():
    """The rigorous claim: positive correlation shrinks the difference's interval.

    Independent arms would give ``sqrt(hw_a**2 + hw_b**2)``; the shared corpus
    draw cancels that common variance away. Two models scored on one corpus are
    always positively correlated — hard questions are hard for both — so this
    must hold for any real matrix pair.
    """
    # Correlated: both models fail the same 4 hard records; A additionally
    # fails 3 more that B gets right.
    records_a = scored_records(TEST_SPLIT_N, 7)
    records_b = scored_records(TEST_SPLIT_N, 4)
    a = [r["route_score"] for r in records_a]
    b = [r["route_score"] for r in records_b]

    hw_a = bootstrap_ci(a).half_width
    hw_b = bootstrap_ci(b).half_width
    independent = math.sqrt(hw_a**2 + hw_b**2)
    paired = paired_bootstrap_ci(a, b).half_width

    assert paired < independent, (
        f"paired ±{paired} should beat independent-arms ±{independent}"
    )


def test_paired_is_tighter_than_the_marginals_when_models_mostly_agree():
    """The practical claim the ranking rests on: when two models differ on only a
    couple of records, the difference is far better resolved than either score.

    This is why a ranking is defensible at n=39 even though the marginal CIs
    overlap almost completely.
    """
    a = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4)]
    b = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 5)]  # 1 record apart
    diff = paired_bootstrap_ci(a, b)
    assert diff.half_width < bootstrap_ci(a).half_width
    assert diff.half_width < bootstrap_ci(b).half_width


def test_the_marginals_overlap_where_the_paired_test_still_resolves():
    """The exact situation the two-uncertainty design exists for: overlapping
    marginal CIs that a paired comparison can nonetheless call.

    A ranking built on the marginals would conclude nothing here.
    """
    a = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 3)]  # 0.923
    b = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 8)]  # 0.795
    ci_a, ci_b = bootstrap_ci(a), bootstrap_ci(b)
    assert ci_a.low < ci_b.high, "fixture must have OVERLAPPING marginal CIs"

    diff = paired_bootstrap_ci(a, b, model_a="A", model_b="B")
    assert diff.excludes_zero, "the paired test must still resolve this pair"
    assert diff.verdict == VERDICT_A


def test_the_paired_test_cannot_resolve_gaps_under_four_records_at_n_39():
    """**The binding constraint on the whole matrix**, pinned as a fact.

    At the held-out split's real n=39, the paired bootstrap needs roughly a
    **4-record (≈0.10) gap** before its interval clears zero. Two consequences
    M2-I2-05 must not paper over:

    * The ~0.01 tie-band is **~10x finer than this comparison can resolve**, so
      at n=39 it is *not* what creates the tied sets — the paired bootstrap's own
      resolution floor is. The tie-band only becomes the operative test on a much
      larger corpus. It stays as the second line of defence, not the first.
    * Expect **large tied sets**. "These models are indistinguishable on routing
      for this corpus" is going to be the honest finding for most pairs, and that
      is a legitimate whitepaper result rather than a gap to fill with an argmax.
    """
    a = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4)]
    for gap in (1, 2, 3):
        b = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4 + gap)]
        assert paired_bootstrap_ci(a, b).verdict == VERDICT_TIED, (
            f"a {gap}-record gap at n=39 must NOT be called an order"
        )
    for gap in (4, 6):
        b = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4 + gap)]
        assert paired_bootstrap_ci(a, b).verdict == VERDICT_A, (
            f"a {gap}-record gap at n=39 should resolve"
        )


def test_paired_difference_point_is_the_observed_gap():
    a = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 4)]
    b = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 7)]
    diff = paired_bootstrap_ci(a, b)
    assert diff.point == pytest.approx(35 / 39 - 32 / 39, abs=1e-6)
    assert diff.point > 0  # A is better


def test_paired_rejects_misaligned_inputs_rather_than_zipping_them():
    """Unequal lengths are a pairing error, not something to silently truncate."""
    with pytest.raises(ValueError, match="record-aligned"):
        paired_bootstrap_ci([1.0, 0.0, 1.0], [1.0, 0.0])


# --------------------------------------------------------------------------
# Tie-band + verdict
# --------------------------------------------------------------------------


def test_the_tie_band_is_the_measured_run_to_run_drift():
    """Pins the constant. Sized from the sibling's ~0.01 drift on identical code —
    a difference smaller than the harness's own drift is not a finding."""
    assert TIE_BAND == 0.01
    assert isinstance(TIE_BAND, float)


def significant_diff(point: float, low: float, high: float, **kw) -> PairedDifference:
    """A :class:`PairedDifference` with chosen bounds — for testing the *verdict
    composition* exactly, independently of any resampling."""
    return PairedDifference(
        metric="route", status=CI_OK, model_a="A", model_b="B",
        point=point, low=low, high=high, half_width=(high - low) / 2,
        n_records=4000, **kw,
    )


def test_a_lead_inside_the_tie_band_is_a_tie_even_if_significant():
    """Practical insignificance: a lead under the harness's own drift is noise.

    The decisive case for the tie-band's existence — the paired bootstrap *can*
    resolve the sign (the interval clears zero comfortably), and it is still a
    tie, because a 0.005 lead is smaller than the ~0.01 the same code drifts by
    between runs. An ``argmax`` here would be reporting noise as a ranking.
    """
    diff = significant_diff(0.005, 0.002, 0.008)
    assert diff.excludes_zero, "statistically resolvable..."
    assert diff.within_tie_band, "...but below the drift floor"
    assert diff.verdict == VERDICT_TIED, "under the drift floor => tied set, not order"


def test_a_significant_lead_beyond_the_tie_band_is_a_real_order():
    """The contrast case: both tests clear, so an order may be claimed."""
    diff = significant_diff(0.08, 0.03, 0.13)
    assert diff.excludes_zero and not diff.within_tie_band
    assert diff.verdict == VERDICT_A


def test_a_sub_tie_band_lead_really_is_unresolvable_at_the_real_split_size():
    """Sanity on the fixture above: at the matrix's actual n=39, a lead that small
    is not even statistically resolvable — the tie-band is the *second* line of
    defence, and at this corpus size the bootstrap alone already refuses."""
    a = [r["route_score"] for r in scored_records(400, 40)]
    b = [r["route_score"] for r in scored_records(400, 42)]  # lead = 2/400 = 0.005
    diff = paired_bootstrap_ci(a, b, resamples=1000)
    assert diff.point == pytest.approx(0.005, abs=1e-6)
    assert not diff.excludes_zero
    assert diff.within_tie_band
    assert diff.verdict == VERDICT_TIED


def test_an_unresolvable_pair_is_a_tie_even_outside_the_tie_band():
    """Statistical insignificance: a big-looking lead the data cannot support.

    "These models are indistinguishable on this corpus" is the finding; a
    fabricated order is not.
    """
    a = [r["route_score"] for r in scored_records(6, 1)]
    b = [r["route_score"] for r in scored_records(6, 2)]
    diff = paired_bootstrap_ci(a, b)
    assert not diff.excludes_zero
    assert not diff.within_tie_band, "the point lead is large; only n is small"
    assert diff.verdict == VERDICT_TIED


def test_verdict_names_the_better_model_in_both_directions():
    a = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 2)]
    b = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 12)]
    assert paired_bootstrap_ci(a, b).verdict == VERDICT_A
    assert paired_bootstrap_ci(b, a).verdict == VERDICT_B


def test_an_unmeasured_difference_has_no_verdict_and_no_tie():
    """An outage is not a tie — it must not be silently absorbed into the set."""
    ok = make_cell(model="good", records=scored_records(TEST_SPLIT_N, 4))
    dead = make_cell(
        model="dead", status="aborted", route_score=None, param_score=None,
        records=scored_records(3, 3), error="ollama unreachable",
    )
    diff = cell_paired_ci(ok, dead)
    assert diff.status == CI_UNMEASURED
    assert diff.verdict == VERDICT_UNMEASURED
    assert diff.verdict != VERDICT_TIED
    assert (diff.point, diff.low, diff.high) == (None, None, None)
    assert not diff.excludes_zero and not diff.within_tie_band


def test_the_tie_band_is_overridable_and_defaults_to_the_constant():
    """Disabling the band turns the same data back into an order — i.e. the band,
    not the arithmetic, is what suppresses the ranking."""
    assert significant_diff(0.005, 0.002, 0.008).verdict == VERDICT_TIED
    assert significant_diff(0.005, 0.002, 0.008, tie_band=0.0).verdict == VERDICT_A

    a = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 3)]
    b = [r["route_score"] for r in scored_records(TEST_SPLIT_N, 8)]
    diff = paired_bootstrap_ci(a, b)
    assert diff.tie_band == TIE_BAND, "the default must be the measured drift"
    assert paired_bootstrap_ci(a, b, tie_band=0.5).tie_band == 0.5
    assert paired_bootstrap_ci(a, b, tie_band=0.5).verdict == VERDICT_TIED


# --------------------------------------------------------------------------
# Hazard 2: a failed measurement must never render as a good number
# --------------------------------------------------------------------------


@pytest.mark.parametrize("status", ["aborted", "skipped"])
@pytest.mark.parametrize("metric", METRICS)
def test_a_failed_cell_gets_a_null_ci_never_plus_minus_zero(status, metric):
    """``±0.0`` reads as infinite precision; ``None`` reads as "we failed"."""
    cell = make_cell(
        status=status, route_score=None, param_score=None,
        records=[], error="the endpoint died",
    )
    ci = cell_ci(cell, metric=metric)
    assert ci.status == CI_UNMEASURED
    assert not ci.measured
    assert (ci.point, ci.low, ci.high, ci.half_width) == (None, None, None, None)
    assert ci.half_width != 0.0
    assert status in ci.reason


def test_an_aborted_cells_partial_records_are_never_bootstrapped():
    """An aborted cell **carries partial records** (``CorpusRunAborted.partial``).

    Status must be checked *before* those records are read, or an infrastructure
    outage acquires a confident-looking interval over whatever it managed to
    score first.
    """
    cell = make_cell(
        status="aborted", route_score=None, param_score=None,
        records=scored_records(5, 0),  # partials, all perfect — seductive
        error="max_errors tripped",
    )
    assert cell["records"], "fixture must actually carry partial records"
    ci = cell_ci(cell)
    assert ci.status == CI_UNMEASURED
    assert ci.point is None, "must NOT report 1.0 from the partials"


def test_a_cell_contradicting_itself_is_refused():
    """``status=ok`` with a null score breaks M2-I2-01's contract — trust neither."""
    cell = make_cell(records=scored_records(10, 1), route_score=None)
    cell["route_score"] = None
    ci = cell_ci(cell, metric="route")
    assert ci.status == CI_UNMEASURED
    assert "contradictory" in ci.reason
    assert ci.low is None


def test_a_malformed_record_is_loud_rather_than_averaged_around():
    cell = make_cell(records=scored_records(5, 0))
    del cell["records"][2]["route_score"]
    with pytest.raises(ValueError, match="malformed"):
        cell_ci(cell)


# --------------------------------------------------------------------------
# Hazard 3: degenerate populations
# --------------------------------------------------------------------------


def test_zero_records_is_an_empty_population_not_a_score_of_zero():
    """``score_corpus`` returns ``0.0`` over an empty population — a convincing
    catastrophe that measured nothing. The CI must never reproduce that."""
    ci = bootstrap_ci([])
    assert ci.status == CI_EMPTY
    assert (ci.point, ci.low, ci.high) == (None, None, None)
    assert ci.point != 0.0
    assert ci.n_records == 0


def test_an_ok_cell_with_no_records_is_an_empty_population():
    cell = make_cell(records=[], route_score=0.0, param_score=0.0)
    ci = cell_ci(cell)
    assert ci.status == CI_EMPTY
    assert ci.low is None


def test_a_single_record_is_refused_rather_than_reported_as_exact():
    """At n=1 every resample is the same record, so the interval would be
    zero-width — i.e. it would claim infinite precision from one observation."""
    ci = bootstrap_ci([1.0])
    assert ci.status == CI_TOO_FEW
    assert (ci.low, ci.high, ci.half_width) == (None, None, None)
    assert ci.n_records == 1
    assert str(MIN_BOOTSTRAP_N) in ci.reason


def test_two_records_are_allowed_and_honestly_wide():
    """The floor is structural, not a quality bar: "we know almost nothing" is a
    true statement and must be reportable rather than suppressed."""
    ci = bootstrap_ci([1.0, 0.0])
    assert ci.status == CI_OK
    assert ci.n_records == MIN_BOOTSTRAP_N
    assert ci.half_width > 0.2, "n=2 must produce a visibly useless interval"


def test_identical_scores_give_a_real_zero_width_ci_distinct_from_a_failure():
    """The one legitimate ``±0.0``: every record agreed. It has **real bounds**
    and a flag, where a failure has ``None`` — the two must be tellable apart."""
    ci = bootstrap_ci([1.0] * 30)
    assert ci.status == CI_OK
    assert ci.measured
    assert (ci.point, ci.low, ci.high, ci.half_width) == (1.0, 1.0, 1.0, 0.0)
    assert ci.zero_width is True

    failed = bootstrap_ci([])
    assert failed.zero_width is False
    assert failed.half_width is None
    # The distinction a renderer relies on:
    assert ci.measured and not failed.measured


def test_all_zero_scores_are_also_a_legitimate_zero_width_ci():
    """A model that got everything wrong really did score 0.0 ± 0.0."""
    ci = bootstrap_ci([0.0] * 30)
    assert ci.status == CI_OK
    assert (ci.point, ci.low, ci.high) == (0.0, 0.0, 0.0)
    assert ci.zero_width is True


def test_paired_degenerate_populations():
    empty = paired_bootstrap_ci([], [])
    assert empty.status == CI_EMPTY and empty.point is None
    one = paired_bootstrap_ci([1.0], [0.0])
    assert one.status == CI_TOO_FEW and one.low is None


def test_cells_sharing_no_records_cannot_be_paired():
    a = make_cell(model="a", records=scored_records(5, 1, prefix="x"))
    b = make_cell(model="b", records=scored_records(5, 1, prefix="y"))
    diff = cell_paired_ci(a, b)
    assert diff.status == CI_EMPTY
    assert diff.point is None


# --------------------------------------------------------------------------
# Hazard 4: validate arguments BEFORE the expensive work
# --------------------------------------------------------------------------


@pytest.mark.parametrize("confidence", [0.0, 1.0, -0.1, 1.5, "0.95", None])
def test_a_bad_confidence_is_rejected_up_front(confidence):
    with pytest.raises(ValueError, match="confidence"):
        bootstrap_ci([1.0, 0.0] * 10, confidence=confidence)


@pytest.mark.parametrize("resamples", [0, 1, -5, MIN_RESAMPLES - 1, 10.0, "1000"])
def test_a_bad_resample_count_is_rejected_up_front(resamples):
    with pytest.raises(ValueError, match="resamples"):
        bootstrap_ci([1.0, 0.0] * 10, resamples=resamples)


@pytest.mark.parametrize("seed", [None, "42", 1.5])
def test_an_unseeded_or_non_integer_seed_is_rejected(seed):
    """There is no unseeded path: a published CI must be reproducible."""
    with pytest.raises(ValueError, match="seed"):
        bootstrap_ci([1.0, 0.0] * 10, seed=seed)


@pytest.mark.parametrize("metric", ["routing", "", "ROUTE", None])
def test_a_bad_metric_is_rejected(metric):
    with pytest.raises(ValueError, match="metric"):
        bootstrap_ci([1.0, 0.0] * 10, metric=metric)


def test_validation_fires_before_any_resampling_even_on_degenerate_input():
    """Argument errors must not be masked by an early degenerate return: a bad
    seed on an empty population is still a bad seed."""
    with pytest.raises(ValueError, match="seed"):
        bootstrap_ci([], seed=None)
    with pytest.raises(ValueError, match="resamples"):
        cell_ci(make_cell(status="skipped", route_score=None), resamples=0)


def test_cell_paired_ci_validates_before_touching_the_cells():
    with pytest.raises(ValueError, match="confidence"):
        cell_paired_ci(make_cell(), make_cell(), confidence=2.0)


@pytest.mark.parametrize("tie_band", [-0.1, "0.01", None])
def test_a_bad_tie_band_is_rejected(tie_band):
    with pytest.raises(ValueError, match="tie_band"):
        paired_bootstrap_ci([1.0, 0.0] * 10, [1.0, 1.0] * 10, tie_band=tie_band)


# --------------------------------------------------------------------------
# record_id alignment
# --------------------------------------------------------------------------


def test_paired_cells_align_by_record_id_not_position():
    """A positional zip of differently-ordered cells compares unrelated questions
    and still returns a plausible number."""
    records_a = scored_records(10, 3)
    records_b = list(reversed([make_record(r["record_id"], route=r["route_score"])
                               for r in records_a]))
    a = make_cell(model="a", records=records_a)
    b = make_cell(model="b", records=records_b)
    diff = cell_paired_ci(a, b)
    # Same scores per record_id, merely reordered => exactly no difference.
    assert (diff.point, diff.low, diff.high) == (0.0, 0.0, 0.0)


def test_mismatched_record_sets_are_intersected_and_logged(caplog):
    a = make_cell(model="a", records=scored_records(10, 2))
    b = make_cell(model="b", records=scored_records(7, 2))
    with caplog.at_level("WARNING"):
        diff = cell_paired_ci(a, b)
    assert diff.n_records == 7
    assert "SAME corpus" in caplog.text


# --------------------------------------------------------------------------
# The across-run spread — retained, disclosed, un-mistakable
# --------------------------------------------------------------------------


def test_run_spread_reports_the_n_equals_3_figure():
    records = [
        make_record("r0", route=1.0, route_scores=[1.0, 1.0, 1.0]),
        make_record("r1", route=1.0, route_scores=[1.0, 1.0, 0.0]),
        make_record("r2", route=0.0, route_scores=[0.0, 0.0, 1.0]),
    ]
    spread = cell_run_spread(make_cell(records=records))
    assert spread.n_runs == 3
    # run k's corpus score = mean across records of that record's run-k score
    assert spread.run_scores == [pytest.approx(2 / 3), pytest.approx(2 / 3),
                                 pytest.approx(2 / 3)]
    assert spread.run_range == 0.0


def test_run_spread_keeps_the_legacy_mean_and_range_pair():
    """The issue requires the legacy ``--runs`` mean+range stay available for CLI
    baseline comparability. ``benchmark_models.py`` reports ``mean(per-run
    scores)`` + ``(min, max)``; both must be recoverable here."""
    records = [
        make_record("r0", route=1.0, route_scores=[1.0, 1.0, 1.0]),
        make_record("r1", route=1.0, route_scores=[1.0, 0.0, 1.0]),
    ]
    spread = cell_run_spread(make_cell(records=records))
    assert spread.run_scores == [1.0, 0.5, 1.0]
    assert spread.run_mean == pytest.approx(2.5 / 3)
    assert spread.run_range == pytest.approx(0.5)


def test_the_legacy_run_mean_is_not_the_cells_mean_of_medians():
    """A silent comparability trap, pinned. The legacy figure averages **over
    runs**; the cell's ``route_score`` averages per-record **medians**. On a
    flapping record they genuinely differ, so the two must never be quoted
    interchangeably."""
    # One record, flapping 1/1/0: median 1.0, mean-over-runs 0.667.
    records = [make_record("r0", route=1.0, route_scores=[1.0, 1.0, 0.0])]
    cell = make_cell(records=records)
    assert cell["route_score"] == 1.0  # mean of medians
    spread = cell_run_spread(cell)
    assert spread.run_mean == pytest.approx(2 / 3)  # mean over runs
    assert spread.run_mean != cell["route_score"]


def test_run_spread_carries_its_instability_caveat():
    spread = cell_run_spread(make_cell(records=scored_records(5, 1)))
    assert spread.caveat == RUN_SPREAD_CAVEAT
    assert "NOT the confidence interval" in spread.caveat
    assert spread.to_dict()["caveat"], "the caveat must survive serialisation"


def test_run_spread_shares_no_field_name_with_the_confidence_interval():
    """Structural defence: an ``UnstableRunSpread`` must not be duck-typeable into
    a ± slot. The n=3 figure and the n=39 bootstrap answer different questions
    and are not interchangeable, so they must not *look* interchangeable."""
    ci_fields = set(ConfidenceInterval.__dataclass_fields__) - {"metric"}
    spread_fields = set(UnstableRunSpread.__dataclass_fields__) - {"metric"}
    assert not (ci_fields & spread_fields), "field names must not overlap"
    for forbidden in ("low", "high", "point", "half_width", "n_records"):
        assert forbidden not in spread_fields
    assert "n_runs" in spread_fields, "it must quote its own n, which is 3"


def test_run_spread_of_a_failed_cell_is_empty_not_zero():
    spread = cell_run_spread(make_cell(status="aborted", route_score=None))
    assert spread.n_runs == 0
    assert spread.sigma_run is None and spread.run_range is None


def test_run_spread_sigma_is_none_not_zero_when_there_is_one_run():
    """An absent spread and a zero spread are different claims."""
    records = [make_record("r0", route=1.0, route_scores=[1.0])]
    spread = cell_run_spread(make_cell(records=records))
    assert spread.n_runs == 1
    assert spread.sigma_run is None
    assert spread.run_range == 0.0


def test_run_spread_is_sourced_from_baseline_not_recomputed():
    """Decision 5: source the across-run figure from the sibling's reduction."""
    from project.ai.tests.eval.baseline import per_run_corpus_scores

    cell = make_cell(records=scored_records(6, 2))
    assert cell_run_spread(cell).run_scores == [
        pytest.approx(v) for v in per_run_corpus_scores(cell, "route")
    ]


# --------------------------------------------------------------------------
# annotate_cell + the TEMPLATE contract (inherited hazard 1)
# --------------------------------------------------------------------------


def test_annotate_cell_adds_every_ci_column():
    cell = make_cell(records=scored_records(TEST_SPLIT_N, 4))
    annotated = annotate_cell(cell)
    for column in CI_COLUMNS:
        assert column in annotated, f"{column} missing"
    assert annotated["ci_status"] == CI_OK
    assert annotated["ci_method"] == CI_METHOD
    assert annotated["ci_resamples"] == DEFAULT_RESAMPLES
    assert annotated["ci_seed"] == DEFAULT_SEED
    assert annotated["ci_confidence"] == DEFAULT_CONFIDENCE
    assert annotated["route_ci_low"] < cell["route_score"] < annotated["route_ci_high"]


def test_annotate_cell_does_not_mutate_its_input():
    cell = make_cell(records=scored_records(10, 2))
    before = dict(cell)
    annotate_cell(cell)
    assert cell == before
    assert "route_ci_low" not in cell


def test_annotate_cell_nulls_every_ci_column_on_a_failed_cell():
    cell = make_cell(status="skipped", route_score=None, param_score=None,
                     records=[], error="not available")
    annotated = annotate_cell(cell)
    assert annotated["ci_status"] == CI_UNMEASURED
    for metric in METRICS:
        assert annotated[f"{metric}_ci_low"] is None
        assert annotated[f"{metric}_ci_high"] is None
        assert annotated[f"{metric}_ci_half_width"] is None


def test_ci_status_agrees_across_metrics():
    """``annotate_cell`` publishes route's status as the cell's — pin that the
    two metrics really do gate identically."""
    for cell in (
        make_cell(records=scored_records(10, 2)),
        make_cell(status="aborted", route_score=None, param_score=None),
        make_cell(records=[], route_score=0.0, param_score=0.0),
    ):
        assert cell_ci(cell, metric="route").status == cell_ci(
            cell, metric="param"
        ).status


def test_ci_columns_are_all_mapped_in_the_matrix_template():
    """**Inherited hazard 1.** ``TEMPLATE`` is ``dynamic: strict`` and
    ``cell_to_doc`` projects to mapped keys only, so an unmapped CI column is
    silently dropped from the index — JSONL unaffected, nothing errors, the viz
    surface just never sees it. Adding the property IS the opt-in.
    """
    from project.ai.tests.eval.matrix_runner import TEMPLATE

    mapped = set(TEMPLATE["template"]["mappings"]["properties"])
    missing = [c for c in CI_COLUMNS if c not in mapped]
    assert not missing, f"CI columns absent from TEMPLATE (silently dropped): {missing}"


def test_the_ci_columns_survive_cell_to_doc_into_the_index():
    """End-to-end of the hazard: annotate -> project -> the columns are still there."""
    from project.ai.tests.eval.matrix_runner import cell_to_doc

    doc = cell_to_doc(annotate_cell(make_cell(records=scored_records(TEST_SPLIT_N, 4))))
    for column in CI_COLUMNS:
        assert column in doc, f"{column} was dropped by cell_to_doc"
    # A percentile interval is NOT symmetric about the point estimate, so the
    # bounds are shipped rather than reconstructed from `score ± half_width`.
    assert doc["route_ci_low"] < doc["route_score"] < doc["route_ci_high"]
    assert doc["route_ci_half_width"] == pytest.approx(
        (doc["route_ci_high"] - doc["route_ci_low"]) / 2, abs=1e-6
    )


def test_a_failed_cell_ships_no_ci_bounds_at_all_rather_than_zeros():
    """``cell_to_doc`` drops nulls, so a failed cell reaches the index with no ±
    columns — never ``±0.0``. The status still ships, so the failure is visible."""
    from project.ai.tests.eval.matrix_runner import cell_to_doc

    cell = make_cell(status="aborted", route_score=None, param_score=None,
                     records=[], error="dead")
    doc = cell_to_doc(annotate_cell(cell))
    for metric in METRICS:
        assert f"{metric}_ci_low" not in doc
        assert f"{metric}_ci_half_width" not in doc
    assert doc["ci_status"] == CI_UNMEASURED
    assert doc["status"] == "aborted"


def test_the_template_mapping_version_was_bumped_for_the_ci_columns():
    """Hazard 1's other half: new properties without a version bump are
    unreviewable — a reader cannot tell the mapping changed."""
    from project.ai.tests.eval.matrix_runner import TEMPLATE

    meta = TEMPLATE["template"]["mappings"]["_meta"]
    assert meta["mapping_version"] >= 2, "adding CI properties must bump the version"


def test_run_spread_is_deliberately_not_indexed():
    """**Not** the hazard-1 bug — a deliberate choice, pinned so nobody "fixes" it.

    The n=3 run spread sits in the JSONL (the durable source the whitepaper
    renders from) but is **not** a mapped column: a dashboard field next to
    ``route_ci_low`` is exactly the "mistake the n=3 figure for the n=39
    bootstrap" confusion the module is built to prevent, and a column stripped of
    its caveat is precisely how that happens.
    """
    from project.ai.tests.eval.matrix_runner import TEMPLATE, cell_to_doc

    annotated = annotate_cell(make_cell(records=scored_records(10, 2)))
    assert "run_spread" in annotated, "it must survive into the JSONL"
    assert annotated["run_spread"]["route"]["caveat"] == RUN_SPREAD_CAVEAT
    assert "run_spread" not in TEMPLATE["template"]["mappings"]["properties"]
    assert "run_spread" not in cell_to_doc(annotated), "must not reach the index"


def test_cell_status_ok_mirrors_the_runners_constant():
    """``matrix_stats`` mirrors this literal instead of importing ``matrix_runner``
    (which pulls LangGraph). The mirror is pinned here so it cannot drift."""
    from project.ai.tests.eval.matrix_runner import STATUS_OK

    assert CELL_STATUS_OK == STATUS_OK


def test_metrics_match_the_baselines_metrics():
    from project.ai.tests.eval.baseline import METRICS as BASELINE_METRICS

    assert METRICS == BASELINE_METRICS


# --------------------------------------------------------------------------
# Import-light contract (subprocess: in-process asserts are order-dependent and
# give false greens once a sibling test has already imported langgraph)
# --------------------------------------------------------------------------


def test_importing_matrix_stats_pulls_no_runtime_graph_and_no_numerics_stack():
    """``matrix_stats`` must be usable offline — stdlib only at module scope.

    M2-I2-05 renders the whitepaper from the JSONL sink; it must not need a
    LangGraph runtime to do arithmetic. And no numpy/scipy: neither is a
    production dependency, and ``scorer.py`` is stdlib-only by hard contract.
    """
    script = textwrap.dedent(
        """
        import os, sys, types
        api = sys.argv[1]
        sys.path.insert(0, api)
        stub = types.ModuleType("project")
        stub.__path__ = [os.path.join(api, "project")]
        sys.modules["project"] = stub

        import project.ai.tests.eval.matrix_stats  # noqa: F401

        heavy = sorted(
            m for m in sys.modules
            if m.split(".")[0] in {
                "langgraph", "langchain", "langchain_core", "flask",
                "pydantic", "opensearchpy", "httpx", "numpy", "scipy",
                "requests",
            }
        )
        assert not heavy, f"matrix_stats dragged in heavy modules: {heavy}"
        print("OK")
        """
    )
    api_dir = str(
        __import__("pathlib").Path(__file__).resolve().parents[3].parent
    )
    proc = subprocess.run(
        [sys.executable, "-c", script, api_dir],
        capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "OK" in proc.stdout


def test_doctests_pass():
    import doctest

    from project.ai.tests.eval import matrix_stats as mod

    results = doctest.testmod(mod, verbose=False)
    assert results.failed == 0
