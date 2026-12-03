"""Hermetic tests for the best-format-per-model report + regression gate (M2-I1-06).

Exercises :mod:`project.ai.tests.eval.corpus_fitness_report` on **synthetic**
``corpus_fitness/1.0`` records (no live sweep, no OpenSearch / Ollama, no
langchain — the module is stdlib-only). Covers:

* (a) reduction computes correct per-(format x model) means;
* (b) best-Tier-1-format-per-model picks the highest mean ``recall@5`` with
  ``citation_exact_match`` as the tiebreak on a crafted table;
* (c) overall-best is the cross-model winner;
* (d) ``render_report`` produces a markdown string with the score table +
  per-model best + the A1 recommendation;
* (e) ``error`` records are excluded from the means and counted;
* (f) ``check_regression`` flags a >tolerance drop and passes a within-tolerance
  one;
* (g) empty-baseline ``{}`` -> gate passes (nothing to regress against).

Run in the pinned venv::

    cd api && PYTHONPATH=. ../.venv/bin/python -m pytest \
        project/ai/tests/eval/test_corpus_fitness_report.py -v
"""

from __future__ import annotations

import json

from project.ai.tests.eval.corpus_fitness_report import (
    RANKING_METRIC,
    TIEBREAK_METRIC,
    build_baseline,
    best_format_per_model,
    check_regression,
    load_records,
    main,
    overall_best_format,
    reduce_records,
    render_report,
)

SCHEMA = "corpus_fitness/1.0"


def _rec(
    format_id: str,
    model: str,
    query_id: str,
    *,
    r1: float = 0.0,
    r3: float = 0.0,
    r5: float = 0.0,
    mrr: float = 0.0,
    ndcg5: float = 0.0,
    citation: float = 0.0,
    tier_correct: bool = True,
    error: str | None = None,
) -> dict:
    """A synthetic ``corpus_fitness/1.0`` cell record (only the fields the
    reducer reads need be present)."""
    rec = {
        "schema": SCHEMA,
        "format_id": format_id,
        "model": model,
        "query_id": query_id,
        "recall@1": r1,
        "recall@3": r3,
        "recall@5": r5,
        "mrr": mrr,
        "ndcg@5": ndcg5,
        "citation_exact_match": citation,
        "tier_correct": tier_correct,
    }
    if error is not None:
        rec["error"] = error
    return rec


# --------------------------------------------------------------------------
# (a) reduction — per-(format x model) means
# --------------------------------------------------------------------------


def test_reduce_computes_per_cell_means():
    # Two queries in one (format, model) cell: recall@5 {0.4, 0.8} -> mean 0.6.
    records = [
        _rec("baseline", "m1", "q1", r5=0.4, r1=0.2, citation=1.0, tier_correct=True),
        _rec("baseline", "m1", "q2", r5=0.8, r1=0.0, citation=0.0, tier_correct=False),
    ]
    aggs = reduce_records(records)
    assert len(aggs) == 1
    agg = aggs[0]
    assert agg.format_id == "baseline"
    assert agg.model == "m1"
    assert agg.n_scored == 2
    assert agg.n_errors == 0
    assert abs(agg.metrics["recall@5"] - 0.6) < 1e-9
    assert abs(agg.metrics["recall@1"] - 0.1) < 1e-9
    assert agg.metrics["citation_exact_match"] == 0.5
    # tier_correct is a bool per record -> mean is a rate.
    assert agg.metrics["tier_correct"] == 0.5


def test_reduce_groups_distinct_cells():
    records = [
        _rec("baseline", "m1", "q1", r5=0.5),
        _rec("verbose", "m1", "q1", r5=0.9),
        _rec("baseline", "m2", "q1", r5=0.3),
    ]
    aggs = reduce_records(records)
    keys = {(a.format_id, a.model) for a in aggs}
    assert keys == {("baseline", "m1"), ("verbose", "m1"), ("baseline", "m2")}


# --------------------------------------------------------------------------
# (b) best Tier-1 format per model — recall@5 primary, citation tiebreak
# --------------------------------------------------------------------------


def test_best_format_per_model_picks_highest_recall5():
    records = [
        _rec("baseline", "m1", "q1", r5=0.5, citation=1.0),
        _rec("verbose", "m1", "q1", r5=0.9, citation=0.0),  # best recall@5
        _rec("rich", "m1", "q1", r5=0.7, citation=1.0),
    ]
    best = best_format_per_model(reduce_records(records))
    assert best["m1"].format_id == "verbose"
    assert best["m1"].metrics[RANKING_METRIC] == 0.9


def test_best_format_tiebreak_is_citation():
    # baseline and viz_keywords tie on recall@5 (0.8); viz_keywords wins on
    # citation_exact_match (the documented tiebreak).
    records = [
        _rec("baseline", "m1", "q1", r5=0.8, citation=0.4),
        _rec("viz_keywords", "m1", "q1", r5=0.8, citation=0.9),
        _rec("no_fields", "m1", "q1", r5=0.6, citation=1.0),
    ]
    best = best_format_per_model(reduce_records(records))
    assert best["m1"].format_id == "viz_keywords"
    assert best["m1"].metrics[TIEBREAK_METRIC] == 0.9


# --------------------------------------------------------------------------
# (c) overall best format — cross-model winner
# --------------------------------------------------------------------------


def test_overall_best_is_cross_model_winner():
    # verbose: mean recall@5 across m1,m2 = (0.9+0.7)/2 = 0.8 -> overall best.
    # baseline: (0.5+0.6)/2 = 0.55.
    records = [
        _rec("baseline", "m1", "q1", r5=0.5),
        _rec("verbose", "m1", "q1", r5=0.9),
        _rec("baseline", "m2", "q1", r5=0.6),
        _rec("verbose", "m2", "q1", r5=0.7),
    ]
    best_overall, ranked = overall_best_format(reduce_records(records))
    assert best_overall == "verbose"
    # ranked is best-first and carries the cross-model means.
    assert ranked[0][0] == "verbose"
    assert abs(ranked[0][1][RANKING_METRIC] - 0.8) < 1e-9
    assert ranked[1][0] == "baseline"


# --------------------------------------------------------------------------
# (d) render_report — markdown with table + per-model best + A1 recommendation
# --------------------------------------------------------------------------


def test_render_report_contains_required_sections():
    records = [
        _rec("baseline", "m1", "q1", r5=0.5, citation=0.5),
        _rec("verbose", "m1", "q1", r5=0.9, citation=1.0),
        _rec("baseline", "m2", "q1", r5=0.6, citation=0.5),
        _rec("verbose", "m2", "q1", r5=0.7, citation=1.0),
    ]
    report = render_report(records, source="benchmark_results/corpus_fitness.jsonl")
    assert isinstance(report, str)
    # score table
    assert "Per-(format × model) scores" in report
    assert "recall@5" in report
    assert "| baseline | m1 |" in report
    # per-model best
    assert "Best Tier-1 format per model" in report
    # overall best
    assert "Overall best format" in report
    # A1 recommendation names the winning shape + the A1 hook
    assert "A1 recommendation" in report
    assert "verbose" in report
    assert "A1" in report
    # deterministic: same input -> byte-identical output
    assert render_report(records, source="benchmark_results/corpus_fitness.jsonl") == report


def test_render_report_empty_records():
    report = render_report([])
    assert isinstance(report, str)
    assert "No `corpus_fitness/1.0` records" in report


# --------------------------------------------------------------------------
# (e) error records excluded from means + counted
# --------------------------------------------------------------------------


def test_error_records_excluded_and_counted():
    records = [
        _rec("baseline", "m1", "q1", r5=0.8, citation=1.0),
        _rec("baseline", "m1", "q2", r5=0.0, citation=0.0, error="cite failed: boom"),
    ]
    aggs = reduce_records(records)
    assert len(aggs) == 1
    agg = aggs[0]
    # the error record is NOT averaged in (mean is over the 1 scored record)
    assert agg.n_scored == 1
    assert agg.n_errors == 1
    assert agg.metrics["recall@5"] == 0.8
    assert agg.metrics["citation_exact_match"] == 1.0


# --------------------------------------------------------------------------
# (f) regression gate — flags >tolerance drop, passes within-tolerance
# --------------------------------------------------------------------------


def _one_cell_records(r5: float) -> list[dict]:
    return [_rec("baseline", "m1", "q1", r5=r5, citation=1.0)]


def test_check_regression_flags_drop_beyond_tolerance():
    baseline = {"m1": {"format": "baseline", RANKING_METRIC: 0.80}}
    passed, regressions = check_regression(
        _one_cell_records(0.70), baseline, tolerance=0.02
    )
    assert passed is False
    assert len(regressions) == 1
    assert "m1" in regressions[0]


def test_check_regression_passes_within_tolerance():
    baseline = {"m1": {"format": "baseline", RANKING_METRIC: 0.80}}
    # 0.79 is only 0.01 below 0.80 (< 0.02 tolerance) -> pass.
    passed, regressions = check_regression(
        _one_cell_records(0.79), baseline, tolerance=0.02
    )
    assert passed is True
    assert regressions == []


def test_check_regression_improvement_passes():
    baseline = {"m1": {"format": "baseline", RANKING_METRIC: 0.80}}
    passed, regressions = check_regression(_one_cell_records(0.95), baseline)
    assert passed is True
    assert regressions == []


def test_check_regression_missing_model_flagged():
    baseline = {"m_absent": {"format": "baseline", RANKING_METRIC: 0.80}}
    passed, regressions = check_regression(_one_cell_records(0.90), baseline)
    assert passed is False
    assert "m_absent" in regressions[0]


# --------------------------------------------------------------------------
# (g) empty baseline -> gate passes
# --------------------------------------------------------------------------


def test_empty_baseline_passes():
    passed, regressions = check_regression(_one_cell_records(0.10), {})
    assert passed is True
    assert regressions == []


# --------------------------------------------------------------------------
# build_baseline round-trips through the gate (re-runnable regression seed)
# --------------------------------------------------------------------------


def test_build_baseline_round_trips_clean():
    records = [
        _rec("baseline", "m1", "q1", r5=0.5, citation=0.5),
        _rec("verbose", "m1", "q1", r5=0.9, citation=1.0),
    ]
    baseline = build_baseline(records)
    assert baseline["m1"]["format"] == "verbose"
    assert abs(baseline["m1"][RANKING_METRIC] - 0.9) < 1e-9
    # A baseline built from the same records must not self-regress.
    passed, regressions = check_regression(records, baseline)
    assert passed is True
    assert regressions == []


# --------------------------------------------------------------------------
# CLI / IO paths (report render, baseline update, gate exit code)
# --------------------------------------------------------------------------


def test_load_records_filters_foreign_schema(tmp_path):
    path = tmp_path / "corpus_fitness.jsonl"
    lines = [
        json.dumps(_rec("baseline", "m1", "q1", r5=0.5)),
        "",  # blank line skipped
        json.dumps({"schema": "some/other", "format_id": "x", "model": "y"}),
        json.dumps(_rec("verbose", "m1", "q1", r5=0.9)),
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    recs = load_records(path)
    assert len(recs) == 2
    assert {r["format_id"] for r in recs} == {"baseline", "verbose"}


def test_main_writes_report_and_updates_baseline(tmp_path):
    in_path = tmp_path / "corpus_fitness.jsonl"
    in_path.write_text(
        "\n".join(
            json.dumps(r)
            for r in [
                _rec("baseline", "m1", "q1", r5=0.5, citation=0.5),
                _rec("verbose", "m1", "q1", r5=0.9, citation=1.0),
            ]
        ),
        encoding="utf-8",
    )
    baseline_path = tmp_path / "report_baseline.json"

    # --update-baseline writes the best-per-model reference.
    rc = main(["--in", str(in_path), "--baseline", str(baseline_path),
               "--update-baseline"])
    assert rc == 0
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    assert baseline["m1"]["format"] == "verbose"

    # Rendering + gate against the just-written baseline passes (rc 0).
    out_path = tmp_path / "report.md"
    rc = main(["--in", str(in_path), "--out", str(out_path),
               "--baseline", str(baseline_path)])
    assert rc == 0
    assert "A1 recommendation" in out_path.read_text(encoding="utf-8")


def test_main_gate_fails_on_regression(tmp_path):
    in_path = tmp_path / "corpus_fitness.jsonl"
    in_path.write_text(
        json.dumps(_rec("baseline", "m1", "q1", r5=0.50, citation=1.0)),
        encoding="utf-8",
    )
    baseline_path = tmp_path / "report_baseline.json"
    baseline_path.write_text(
        json.dumps({"m1": {"format": "baseline", RANKING_METRIC: 0.90}}),
        encoding="utf-8",
    )
    rc = main(["--in", str(in_path), "--baseline", str(baseline_path)])
    assert rc == 1
