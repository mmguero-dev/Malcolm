#!/usr/bin/env python3
"""Best-format-per-model-class report + regression gate feeding M1/A1.

The **feedback artifact** of the prop-grounding-0709 M2-I1 "corpus-fitness"
iteration (the A1-feedback half of ``prop-grounding-0709/P3.3``). It reduces the
N x M sweep's per-``(format x model x query x run)`` ``corpus_fitness/1.0``
records (appended by ``corpus_fitness_sweep.run_sweep`` to
``benchmark_results/corpus_fitness.jsonl``) into the single decision the offline
eval exists to inform: **which Tier-1 corpus shape retrieves the gold UUIDs
best**, per model-class and overall. That answer seeds M1's (A1) Tier-1
corpus-shape design decision — the cross-milestone ``M2 -> M1`` feedback edge.

Two things live here, both pure functions of a given ``corpus_fitness.jsonl``:

1. **The report** (:func:`render_report`) — a markdown artifact with a
   per-``(format x model)`` score table, the best Tier-1 format **per model**,
   the **overall** best format (mean across models), and a one-paragraph **A1
   recommendation** naming the winning corpus shape.
2. **The regression gate** (:func:`check_regression`) — a re-runnable check that
   compares the *current* best-format score per model against a stored
   ``baseline`` and flags a drop beyond ``tolerance`` as a regression. Wired as a
   gate on corpus shape, it catches a corpus edit that regresses the best-format
   score as the corpus evolves.

Ranking (auditable, a named constant)
-------------------------------------
Formats are ranked by a **primary metric** :data:`RANKING_METRIC` = mean
``recall@5`` (retrieval quality — the corpus-shape signal A1 wants), with
:data:`TIEBREAK_METRIC` = mean ``citation_exact_match`` (end-to-end grounding)
as the tiebreak. ``error`` records are excluded from the means and counted
separately (so a model that fell over is not silently averaged in as zeros).

Import-light + deterministic
----------------------------
**Stdlib only** (``json`` + ``statistics`` + ``dataclasses``). No
langchain / opensearch / httpx / rag / pydantic import is required, so the
pytest gate imports it without standing up the runtime graph, and the report is
reproducible bit-for-bit from a given ``corpus_fitness.jsonl``. This module
**consumes, never forks**: it imports nothing from the sweep / scorer / renderer
and modifies no existing file.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Mapping, Sequence

__all__ = [
    "SCHEMA",
    "RANKING_METRIC",
    "TIEBREAK_METRIC",
    "IR_METRICS",
    "MEAN_METRICS",
    "DEFAULT_TOLERANCE",
    "FormatModelAggregate",
    "reduce_records",
    "best_format_per_model",
    "overall_best_format",
    "render_report",
    "build_baseline",
    "check_regression",
    "load_records",
    "main",
]

#: The input record schema this reducer consumes (written by the sweep).
SCHEMA = "corpus_fitness/1.0"

#: PRIMARY ranking metric — mean ``recall@5``. This is the corpus-shape signal
#: A1 asks for ("which shape retrieves the gold UUIDs best"). Named so the
#: ranking is auditable and changeable in exactly one place.
RANKING_METRIC = "recall@5"

#: TIEBREAK when two formats tie on :data:`RANKING_METRIC` — mean
#: ``citation_exact_match`` (the end-to-end grounding signal). A remaining tie
#: is broken by ``format_id`` (ascending) so the pick is fully deterministic.
TIEBREAK_METRIC = "citation_exact_match"

#: Retrieval (IR) metric keys carried by every ``corpus_fitness/1.0`` record.
IR_METRICS = ("recall@1", "recall@3", "recall@5", "mrr", "ndcg@5")

#: End-to-end grounding metric key.
GROUNDING_METRIC = "citation_exact_match"

#: Tier-attribution key (a bool per record; averaged into a rate).
TIER_METRIC = "tier_correct"

#: Every metric averaged into a per-(format x model) aggregate. ``tier_correct``
#: is a bool per record, so its mean is the tier-correct *rate*.
MEAN_METRICS = (*IR_METRICS, GROUNDING_METRIC, TIER_METRIC)

#: Default regression tolerance — a best-format ``recall@5`` drop larger than
#: this (vs the stored baseline) is a regression.
DEFAULT_TOLERANCE = 0.02

#: One-line shape hints per format id, mirroring
#: ``corpus_fitness/formats/README.md`` — so the A1 recommendation names *what*
#: the winning shape is, not just its id. Unknown ids degrade to the bare id.
FORMAT_HINTS: dict[str, str] = {
    "baseline": (
        "today's ingest shape (terse first-sentence text, fields-of-interest "
        "keywords, Tier-1 nav docs only) — the control cell"
    ),
    "verbose": "verbose lead-paragraph text (Tier-1 only)",
    "no_fields": "fields-of-interest vocabulary dropped from keywords (Tier-1 only)",
    "viz_keywords": "visualization panel names folded into keywords (Tier-1 only)",
    "tiered": "adds per-panel Tier-2 docs (t1+t2)",
    "rich": "verbose text + viz keywords + per-panel Tier-2 docs (the combined corner)",
}


# --------------------------------------------------------------------------
# Reduction: per-(format x model) aggregate over its query x run cells
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class FormatModelAggregate:
    """Reduced score for one ``(format_id, model)`` cell of the sweep.

    ``metrics`` holds the **mean** of each :data:`MEAN_METRICS` key over the
    cell's non-error query x run records (``tier_correct`` becomes a rate).
    ``n_scored`` is how many records fed the means; ``n_errors`` is how many
    ``error`` records were excluded (counted, never averaged in as zeros).
    """

    format_id: str
    model: str
    n_scored: int
    n_errors: int
    metrics: Mapping[str, float] = field(default_factory=dict)

    @property
    def rank_value(self) -> float:
        """The primary ranking value — mean :data:`RANKING_METRIC`."""
        return float(self.metrics.get(RANKING_METRIC, 0.0))

    @property
    def tiebreak_value(self) -> float:
        """The tiebreak value — mean :data:`TIEBREAK_METRIC`."""
        return float(self.metrics.get(TIEBREAK_METRIC, 0.0))


def _mean(values: Sequence[float]) -> float:
    """Mean of ``values``; ``0.0`` for an empty sequence (never raises)."""
    return float(statistics.mean(values)) if values else 0.0


def reduce_records(records: Iterable[Mapping]) -> list[FormatModelAggregate]:
    """Reduce per-cell ``corpus_fitness/1.0`` records to per-(format x model) means.

    Groups records by ``(format_id, model)`` and, per group, averages each
    :data:`MEAN_METRICS` key over the group's **non-error** records. ``error``
    records are skipped from the means but counted in ``n_errors`` (a model that
    fell over is surfaced, not silently zero-averaged). Result is sorted by
    ``(format_id, model)`` for a stable, reproducible table order.
    """
    groups: dict[tuple[str, str], list[Mapping]] = defaultdict(list)
    for rec in records:
        groups[(str(rec.get("format_id")), str(rec.get("model")))].append(rec)

    aggregates: list[FormatModelAggregate] = []
    for (format_id, model), recs in sorted(groups.items()):
        scored = [r for r in recs if not r.get("error")]
        n_errors = len(recs) - len(scored)
        metrics: dict[str, float] = {}
        for key in MEAN_METRICS:
            vals = [float(r[key]) for r in scored if r.get(key) is not None]
            metrics[key] = _mean(vals)
        aggregates.append(
            FormatModelAggregate(
                format_id=format_id,
                model=model,
                n_scored=len(scored),
                n_errors=n_errors,
                metrics=metrics,
            )
        )
    return aggregates


def _rank_key(agg: FormatModelAggregate) -> tuple[float, float, str]:
    """Descending on primary + tiebreak metric, ascending on ``format_id``.

    Sorting a list of aggregates by this key puts the **best** Tier-1 format
    first; ``format_id`` is the final, deterministic tiebreak.
    """
    return (-agg.rank_value, -agg.tiebreak_value, agg.format_id)


def best_format_per_model(
    aggregates: Sequence[FormatModelAggregate],
) -> dict[str, FormatModelAggregate]:
    """Pick the best-scoring format per model (rank :data:`RANKING_METRIC`, tiebreak).

    Returns ``{model: winning FormatModelAggregate}``. Ranking is by mean
    ``recall@5`` (primary), mean ``citation_exact_match`` (tiebreak), then
    ``format_id`` (deterministic final tiebreak).
    """
    by_model: dict[str, list[FormatModelAggregate]] = defaultdict(list)
    for agg in aggregates:
        by_model[agg.model].append(agg)
    return {
        model: sorted(aggs, key=_rank_key)[0]
        for model, aggs in by_model.items()
    }


def overall_best_format(
    aggregates: Sequence[FormatModelAggregate],
) -> tuple[str | None, list[tuple[str, dict[str, float]]]]:
    """Overall best format = mean each format's metrics across models, then rank.

    Returns ``(best_format_id, ranked)`` where ``ranked`` is
    ``[(format_id, {metric: cross-model mean}), ...]`` sorted best-first by the
    same primary/tiebreak/id rule. ``best_format_id`` is ``None`` for empty
    input.
    """
    by_format: dict[str, list[FormatModelAggregate]] = defaultdict(list)
    for agg in aggregates:
        by_format[agg.format_id].append(agg)

    format_means: list[tuple[str, dict[str, float]]] = []
    for format_id, aggs in by_format.items():
        means = {
            key: _mean([a.metrics.get(key, 0.0) for a in aggs])
            for key in MEAN_METRICS
        }
        format_means.append((format_id, means))

    ranked = sorted(
        format_means,
        key=lambda kv: (
            -kv[1].get(RANKING_METRIC, 0.0),
            -kv[1].get(TIEBREAK_METRIC, 0.0),
            kv[0],
        ),
    )
    best = ranked[0][0] if ranked else None
    return best, ranked


# --------------------------------------------------------------------------
# Regression gate (re-runnable corpus-shape guard)
# --------------------------------------------------------------------------


def build_baseline(records: Iterable[Mapping]) -> dict[str, dict[str, float | str]]:
    """Build the stored baseline ``{model: {"format", "recall@5"}}`` from records.

    This is what ``--update-baseline`` writes: the current best format + its
    ``recall@5`` per model, the reference the gate later compares against.
    """
    best = best_format_per_model(reduce_records(records))
    return {
        model: {
            "format": agg.format_id,
            RANKING_METRIC: round(agg.rank_value, 6),
        }
        for model, agg in sorted(best.items())
    }


def check_regression(
    records: Iterable[Mapping],
    baseline: Mapping[str, Mapping],
    *,
    tolerance: float = DEFAULT_TOLERANCE,
) -> tuple[bool, list[str]]:
    """Gate the current sweep's best-format score per model against ``baseline``.

    For each ``model`` in ``baseline``, compares the model's *current* best
    ``recall@5`` (over ``records``) against the stored baseline ``recall@5``. A
    drop larger than ``tolerance`` is a **regression**; a model present in the
    baseline but absent from ``records`` is also flagged (the reference model
    disappeared, so its score cannot be verified). An **empty** baseline (``{}``)
    has nothing to regress against, so the gate passes.

    Returns ``(passed, regressions)`` where ``passed = not regressions`` and
    ``regressions`` is a list of human-readable one-line explanations.
    """
    current = best_format_per_model(reduce_records(records))
    regressions: list[str] = []
    for model, ref in sorted(baseline.items()):
        ref_score = float(ref.get(RANKING_METRIC, 0.0))
        ref_format = str(ref.get("format", "?"))
        agg = current.get(model)
        if agg is None:
            regressions.append(
                f"{model}: baseline model absent from current sweep "
                f"(baseline best {ref_format} {RANKING_METRIC}={ref_score:.3f})"
            )
            continue
        cur_score = agg.rank_value
        drop = ref_score - cur_score
        if drop > tolerance:
            regressions.append(
                f"{model}: best-format {RANKING_METRIC} regressed "
                f"{ref_score:.3f} -> {cur_score:.3f} (drop {drop:.3f} > "
                f"tol {tolerance:.3f}); baseline best {ref_format}, "
                f"current best {agg.format_id}"
            )
    return (not regressions), regressions


# --------------------------------------------------------------------------
# Markdown report (the A1 feedback artifact)
# --------------------------------------------------------------------------


def _fmt(x: float) -> str:
    """Format a metric mean to 3 decimals (tabular-friendly, deterministic)."""
    return f"{float(x):.3f}"


def _format_hint(format_id: str | None) -> str:
    """Human-readable shape hint for ``format_id`` (bare id if unknown)."""
    if not format_id:
        return "(none)"
    return FORMAT_HINTS.get(format_id, format_id)


def render_report(records: Iterable[Mapping], *, source: str | None = None) -> str:
    """Render the best-format-per-model report as a markdown string.

    Sections: a per-(format x model) score table, the best Tier-1 format **per
    model**, the **overall** best format (cross-model mean), and a one-paragraph
    **A1 recommendation** naming the winning corpus shape. Pure function of
    ``records`` (+ an optional ``source`` provenance line); no timestamps, so it
    is byte-reproducible from a given ``corpus_fitness.jsonl``.
    """
    records = list(records)
    aggregates = reduce_records(records)

    lines: list[str] = []
    lines.append("# Corpus-fitness — best format per model-class (feeds A1)")
    lines.append("")
    if source:
        lines.append(f"_Source: `{source}`_")
        lines.append("")
    lines.append(
        f"Ranked by **primary metric `{RANKING_METRIC}`** (mean retrieval "
        f"quality — the corpus-shape signal for A1), tiebroken by mean "
        f"`{TIEBREAK_METRIC}` (end-to-end grounding). `error` records are "
        f"excluded from the means and counted separately."
    )
    lines.append("")

    if not aggregates:
        lines.append("_No `corpus_fitness/1.0` records found — run the sweep first._")
        lines.append("")
        return "\n".join(lines)

    # --- Per-(format x model) score table -----------------------------------
    lines.append("## Per-(format × model) scores")
    lines.append("")
    header = (
        "| format | model | n | err | recall@1 | recall@3 | recall@5 "
        "| mrr | ndcg@5 | citation | tier_ok |"
    )
    sep = "|" + "|".join(["---"] * 11) + "|"
    lines.append(header)
    lines.append(sep)
    # Group by model, best-first within each model, for a readable table.
    by_model: dict[str, list[FormatModelAggregate]] = defaultdict(list)
    for agg in aggregates:
        by_model[agg.model].append(agg)
    for model in sorted(by_model):
        for agg in sorted(by_model[model], key=_rank_key):
            m = agg.metrics
            lines.append(
                f"| {agg.format_id} | {agg.model} | {agg.n_scored} "
                f"| {agg.n_errors} | {_fmt(m.get('recall@1', 0.0))} "
                f"| {_fmt(m.get('recall@3', 0.0))} | {_fmt(m.get('recall@5', 0.0))} "
                f"| {_fmt(m.get('mrr', 0.0))} | {_fmt(m.get('ndcg@5', 0.0))} "
                f"| {_fmt(m.get(GROUNDING_METRIC, 0.0))} "
                f"| {_fmt(m.get(TIER_METRIC, 0.0))} |"
            )
    lines.append("")

    # --- Best Tier-1 format per model ---------------------------------------
    best_per_model = best_format_per_model(aggregates)
    lines.append("## Best Tier-1 format per model")
    lines.append("")
    lines.append(f"| model | best format | {RANKING_METRIC} | {TIEBREAK_METRIC} |")
    lines.append("|---|---|---|---|")
    for model in sorted(best_per_model):
        agg = best_per_model[model]
        lines.append(
            f"| {model} | {agg.format_id} | {_fmt(agg.rank_value)} "
            f"| {_fmt(agg.tiebreak_value)} |"
        )
    lines.append("")

    # --- Overall best format (cross-model mean) -----------------------------
    best_overall, ranked = overall_best_format(aggregates)
    lines.append("## Overall best format (mean across models)")
    lines.append("")
    lines.append(f"| rank | format | {RANKING_METRIC} | {TIEBREAK_METRIC} |")
    lines.append("|---|---|---|---|")
    for i, (format_id, means) in enumerate(ranked, start=1):
        lines.append(
            f"| {i} | {format_id} | {_fmt(means.get(RANKING_METRIC, 0.0))} "
            f"| {_fmt(means.get(TIEBREAK_METRIC, 0.0))} |"
        )
    lines.append("")

    # --- A1 recommendation --------------------------------------------------
    lines.append("## A1 recommendation")
    lines.append("")
    if best_overall is not None:
        best_means = dict(ranked[0][1])
        lines.append(
            f"Tier-1 corpus shape **`{best_overall}`** — {_format_hint(best_overall)} "
            f"— scores best across models "
            f"(mean `{RANKING_METRIC}`={_fmt(best_means.get(RANKING_METRIC, 0.0))}, "
            f"mean `{TIEBREAK_METRIC}`={_fmt(best_means.get(TIEBREAK_METRIC, 0.0))}). "
            f"Consider it for the A1 Tier-1 corpus-shape decision (P1/P2). This "
            f"report is the M2→M1 feedback edge: re-run it on each corpus edit "
            f"and gate on `check_regression` so a shape change that regresses the "
            f"best-format score is caught as the corpus evolves."
        )
    else:
        lines.append("_No format scored — cannot make an A1 recommendation._")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# I/O + CLI
# --------------------------------------------------------------------------


def load_records(path: str | Path) -> list[dict]:
    """Load ``corpus_fitness/1.0`` records from a JSONL file (blank lines skipped).

    Records whose ``schema`` is present but is not :data:`SCHEMA` are skipped, so
    a mixed sink degrades gracefully; a record with no ``schema`` key is kept
    (lenient for hand-built inputs).
    """
    path = Path(path)
    out: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        schema = rec.get("schema")
        if schema is not None and schema != SCHEMA:
            continue
        out.append(rec)
    return out


def _default_results_path() -> Path:
    """The sweep's default sink — ``tests/benchmark_results/corpus_fitness.jsonl``."""
    return (
        Path(__file__).resolve().parent.parent
        / "benchmark_results" / "corpus_fitness.jsonl"
    )


def _default_baseline_path() -> Path:
    """The committed baseline seed — ``eval/corpus_fitness/report_baseline.json``."""
    return Path(__file__).resolve().parent / "corpus_fitness" / "report_baseline.json"


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="corpus_fitness_report",
        description=(
            "Reduce the corpus-fitness sweep to the best Tier-1 format per model "
            "(rank mean recall@5, citation tiebreak), render an A1-feedback "
            "markdown report, and run a re-runnable regression gate on corpus "
            "shape (P3.3)."
        ),
    )
    parser.add_argument(
        "--in", dest="in_path", default=None,
        help="input corpus_fitness.jsonl (default: the sweep sink)",
    )
    parser.add_argument(
        "--out", default=None,
        help="write the markdown report here (default: print to stdout)",
    )
    parser.add_argument(
        "--baseline", default=None,
        help="baseline JSON for the regression gate (default: the committed seed)",
    )
    parser.add_argument(
        "--update-baseline", action="store_true",
        help="write the current best-format-per-model as the new baseline and exit",
    )
    parser.add_argument(
        "--tolerance", type=float, default=DEFAULT_TOLERANCE,
        help=f"regression tolerance on recall@5 (default {DEFAULT_TOLERANCE})",
    )
    return parser.parse_args(list(argv))


def main(argv: Sequence[str] | None = None) -> int:
    """CLI: render the report and/or run the regression gate.

    Returns a process exit code: ``0`` on success (or gate pass), ``1`` when the
    regression gate flags a regression.
    """
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    in_path = Path(args.in_path) if args.in_path else _default_results_path()
    baseline_path = Path(args.baseline) if args.baseline else _default_baseline_path()

    records = load_records(in_path)

    if args.update_baseline:
        baseline = build_baseline(records)
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(
            json.dumps(baseline, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(
            f"wrote baseline for {len(baseline)} model(s) -> {baseline_path}",
            flush=True,
        )
        return 0

    report = render_report(records, source=str(in_path))
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(report, encoding="utf-8")
        print(f"wrote corpus-fitness report -> {out_path}", flush=True)
    else:
        print(report, flush=True)

    exit_code = 0
    if baseline_path.exists():
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        passed, regressions = check_regression(
            records, baseline, tolerance=args.tolerance
        )
        if passed:
            print(
                f"regression gate: PASS ({len(baseline)} model(s) vs baseline)",
                flush=True,
            )
        else:
            print("regression gate: FAIL", flush=True)
            for r in regressions:
                print(f"  - {r}", flush=True)
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
