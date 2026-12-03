#!/usr/bin/env python3
"""**Confidence intervals for the model-fitness matrix** (prop-grounding-0709
M2-I2-04, implements the statistical half of ``prop-grounding-0709/P4.3``).

The credibility backbone of the matrix: every cell ``matrix_runner`` produces is
a point estimate, and a point estimate published without an interval is a claim
the data does not support. This module turns each cell into
``route_score ± CI`` — and, separately, answers the *comparison* question the
recommendation actually rests on.

Two uncertainties, deliberately never conflated
-----------------------------------------------
This is the whole point of the module, and the single easiest thing to get
wrong. They are different questions with different answers:

1. **The per-cell MARGINAL CI** (:func:`cell_ci`) — *"how well does this cell's
   score predict real-world queries?"* A percentile bootstrap over the cell's
   own per-record scores. At ``route_score ≈ 0.90`` with the held-out split's
   **n = 39** records this is **≈ ±0.09**. It is **wide**, it **overlaps for
   essentially every pair of models**, and **disclosing that is the point**. A
   naive ``argmax route_score`` over these has no statistical support whatsoever.

2. **The PAIRED bootstrap on the model-vs-model DIFFERENCE**
   (:func:`cell_paired_ci`) — *"is model A actually better than model B?"*
   Resample the records **once**, then score **both** models on the **same**
   resampled records and take the interval of ``score_A − score_B``. Because the
   corpus draw is common to both models it **cancels**, so this interval is far
   tighter than (1) makes it look.

**A ranking built on (1) would conclude nothing; a generalization claim built on
(2) would overclaim.** So both ship, and they are structurally distinct types
(:class:`ConfidenceInterval` vs :class:`PairedDifference`) precisely so a
consumer cannot reach for the wrong one by accident. **M2-I2-05's ranking and
tie-band read (2), never (1).**

Why a bootstrap over RECORDS, not over runs
-------------------------------------------
``n`` is the **39 held-out test records**, not the **3 runs**. The interval this
module reports answers "what if we had drawn a different corpus?" — which is the
question a reader of the whitepaper is actually asking, and the axis along which
the matrix generalizes. Bootstrapping the 3 runs instead would answer "what if we
had re-run the same 39 questions?", a far narrower claim, and would rest an
interval on **three points**. A t-CI is rejected for the same reason plus one
more: it assumes normality, which per-record 0/1 route scores averaged over 39
records do not have to honour.

The across-run figure is still reported — see :func:`cell_run_spread` — but as a
**separately-typed, explicitly-unstable** disclosure, never as the CI.

Determinism
-----------
A whitepaper number that moves between renders is not defensible. Every
bootstrap here is driven by a **local** :class:`random.Random` seeded from
:data:`DEFAULT_SEED` — never the global ``random`` module, whose stream would
make a matrix cell depend on unrelated calls elsewhere in the process. The seed
is **required** (``None`` is rejected) and is **recorded on the returned
interval**, so a published number can always be reproduced from its own metadata.

Refusing to render a failure as a number
----------------------------------------
M2-I2-01's contract: ``route_score``/``param_score`` are ``None`` whenever
``status != "ok"``. This module extends that discipline rather than eroding it —
**a CI over an aborted/skipped cell has ``None`` bounds and an explicit
:attr:`ConfidenceInterval.status`, never ``±0.0``**. A ``±0.0`` reading as
"infinitely precise" instead of "we failed to measure" is exactly the defect
class this initiative keeps catching. Note that an aborted cell **does** carry
partial records, so the status is checked **before** the records are ever
touched.

The one legitimate zero-width interval — every record scoring identically — is
reported with real bounds and :attr:`ConfidenceInterval.zero_width` set, so it is
distinguishable from a failure at a glance.

Import-light + hermetic
-----------------------
**Stdlib only** at module scope (plus ``baseline``, itself stdlib-only). No
``numpy``/``scipy``: neither is a production dependency, and ``scorer.py`` is
stdlib-only by hard contract — a whitepaper's statistics should not be the thing
that drags a compiled numerics stack into the eval harness. No ``matrix_runner``
import either: that module pulls LangGraph/LangChain at module scope, and
M2-I2-05 renders offline from the JSONL sink. The one value shared with it —
:data:`CELL_STATUS_OK` — is mirrored as a schema literal and pinned equal by a
test rather than imported (the same trade ``baseline.py`` makes when it
duck-types ``CorpusScoreReport`` instead of importing ``runner``).
"""

from __future__ import annotations

import logging
import math
import random
import statistics
from dataclasses import asdict, dataclass, field
from typing import Mapping, Sequence

# ``per_run_corpus_scores`` is the sibling's across-run reduction. Imported, not
# re-derived (a second copy would be free to drift from the FLOOR's variance
# data). ``baseline`` is stdlib-only at module scope, so this import is cheap and
# carries **no** FLOOR concept in with it.
from project.ai.tests.eval.baseline import per_run_corpus_scores

LOG = logging.getLogger(__name__)

__all__ = [
    "CELL_STATUS_OK",
    "CI_COLUMNS",
    "CI_EMPTY",
    "CI_METHOD",
    "CI_OK",
    "CI_TOO_FEW",
    "CI_UNMEASURED",
    "DEFAULT_CONFIDENCE",
    "DEFAULT_RESAMPLES",
    "DEFAULT_SEED",
    "METRICS",
    "MIN_BOOTSTRAP_N",
    "MIN_RESAMPLES",
    "RUN_SPREAD_CAVEAT",
    "TIE_BAND",
    "VERDICT_A",
    "VERDICT_B",
    "VERDICT_TIED",
    "VERDICT_UNMEASURED",
    "ConfidenceInterval",
    "PairedDifference",
    "UnstableRunSpread",
    "annotate_cell",
    "bootstrap_ci",
    "cell_ci",
    "cell_paired_ci",
    "cell_run_spread",
    "paired_bootstrap_ci",
]

#: The two metrics a matrix cell carries, matching ``CorpusScoreReport`` and
#: ``baseline.METRICS``.
METRICS = ("route", "param")

#: Resamples per bootstrap. 10k is the standard percentile-bootstrap working
#: point: enough that the 2.5%/97.5% order statistics are stable to ~1e-3 (the
#: Monte-Carlo error of the interval is then far below the ~0.09 interval itself,
#: so the reported number is a property of the data and not of the resampling),
#: and cheap enough — 10k x 39 draws is well under a second of stdlib Python —
#: that no caller is tempted to quietly lower it.
DEFAULT_RESAMPLES = 10_000

#: Two-sided coverage of the reported interval.
DEFAULT_CONFIDENCE = 0.95

#: Fixed default seed. **Not** cosmetic: the matrix is a published artifact, and
#: a CI that moves between renders of the same data cannot be defended in review.
#: Overridable per call, and always recorded on the returned interval, so any
#: published number can be reproduced from its own metadata.
DEFAULT_SEED = 20260716

#: Hard floor on ``n`` for a percentile bootstrap. At ``n = 1`` every resample is
#: necessarily the same single record, so the interval collapses to zero width
#: and reads as *infinite precision* — the exact failure mode this module exists
#: to prevent. At ``n >= 2`` the method can at least express uncertainty, so a
#: wide, ugly interval is returned rather than a refusal: "we know almost
#: nothing" is a true and useful statement, and suppressing it would be its own
#: kind of dishonesty. (The design point is the held-out split's **n = 39**;
#: this floor is a guard, not a target.)
MIN_BOOTSTRAP_N = 2

#: Hard floor on the resample count. Below this a 95% percentile interval has no
#: tail resolution — and at ``resamples=1`` the interval would be zero-width and
#: read as infinitely precise. Argument validation, not taste (see the
#: "validate before expensive work" discipline in :func:`_validate_ci_args`).
MIN_RESAMPLES = 100

#: Method tag recorded on every interval and shipped as a matrix column, so a
#: published figure discloses how it was produced.
CI_METHOD = "percentile_bootstrap"

#: **The tie-band.** Cells whose scores differ by less than this are a **tied
#: set, not an order**.
#:
#: Sized from measurement, not taste: the sibling's calibration ran *identical
#: code* twice and saw **~0.01 run-to-run drift in corpus-level ``route_score``**
#: at ``runs=3``. A difference smaller than the harness's own drift is not a
#: finding about the models — a naive ``argmax route_score`` across cells that
#: close is **reporting noise as a ranking**.
#:
#: Used by :attr:`PairedDifference.verdict` as the *practical*-significance
#: half of the tie test; the paired bootstrap supplies the *statistical* half.
#: Both must clear for an order to be claimed. M2-I2-05 renders the tied set;
#: this module defines it.
TIE_BAND = 0.01

#: The disclosure that must travel with every across-run figure. See
#: :func:`cell_run_spread`.
RUN_SPREAD_CAVEAT = (
    "UNSTABLE n=3 sampling-noise figure — NOT the confidence interval. Two "
    "calibrations of IDENTICAL code gave route sigma 0.0197 -> 0.0075 (2.6x) "
    "and param sigma 0.0229 -> 0.0020 (11x): at three runs this quantity is "
    "itself mostly noise. It must never be read as a precision claim, and it is "
    "not comparable to the n=39 per-record bootstrap CI."
)

#: Cell status meaning "this cell carries real scores". Mirrors
#: ``matrix_runner.STATUS_OK`` as a **schema literal** of ``model_fitness/1.0``
#: rather than importing it, which would drag LangGraph into an offline render
#: (see the import-light contract in the module docstring). Pinned equal to the
#: runner's constant by ``test_matrix_stats.py`` so the mirror cannot drift.
CELL_STATUS_OK = "ok"

#: :attr:`ConfidenceInterval.status` values. Only :data:`CI_OK` carries bounds;
#: every other value carries ``None`` bounds and a human-readable ``reason``.
CI_OK = "ok"
CI_UNMEASURED = "unmeasured"
CI_EMPTY = "empty_population"
CI_TOO_FEW = "too_few_records"

#: :attr:`PairedDifference.verdict` values.
VERDICT_A = "a_better"
VERDICT_B = "b_better"
VERDICT_TIED = "tied"
VERDICT_UNMEASURED = "unmeasured"

#: The flat cell columns :func:`annotate_cell` writes. **Every one of these MUST
#: be a mapped property of ``matrix_runner.TEMPLATE``** — that mapping is
#: ``dynamic: strict`` and ``cell_to_doc`` projects a cell down to mapped keys
#: only, so an unmapped column is **silently dropped from the index** (the JSONL
#: keeps it and nothing errors). Pinned by
#: ``test_ci_columns_are_all_mapped_in_the_matrix_template``.
CI_COLUMNS = (
    "route_ci_low",
    "route_ci_high",
    "route_ci_half_width",
    "param_ci_low",
    "param_ci_high",
    "param_ci_half_width",
    "ci_method",
    "ci_confidence",
    "ci_resamples",
    "ci_seed",
    "ci_status",
)


# --------------------------------------------------------------------------
# Validation — everything here runs BEFORE any resampling
# --------------------------------------------------------------------------


def _validate_metric(metric: str) -> str:
    if metric not in METRICS:
        raise ValueError(f"metric must be one of {METRICS}, got {metric!r}")
    return metric


def _validate_ci_args(confidence: float, resamples: int, seed: int) -> None:
    """Reject bad CI arguments **before** a single resample is drawn.

    Deliberately eager. The sibling shipped two bugs where a bad env var and an
    argparse usage error escaped *upstream of every assertion* and surfaced only
    after 39 tests were green — validation that runs after the expensive work is
    validation that runs after the damage.

    Raises
    ------
    ValueError
        ``confidence`` outside ``(0, 1)``, ``resamples`` below
        :data:`MIN_RESAMPLES`, or a non-integer / ``None`` ``seed``.
    """
    if not isinstance(confidence, (int, float)) or isinstance(confidence, bool):
        raise ValueError(f"confidence must be a number in (0, 1), got {confidence!r}")
    if not 0.0 < float(confidence) < 1.0:
        raise ValueError(
            f"confidence must be strictly inside (0, 1), got {confidence!r}: "
            "1.0 would demand an interval spanning every resample and 0.0 an "
            "empty one — neither is a coverage claim."
        )
    if not isinstance(resamples, int) or isinstance(resamples, bool):
        raise ValueError(f"resamples must be an int, got {resamples!r}")
    if resamples < MIN_RESAMPLES:
        raise ValueError(
            f"resamples must be >= {MIN_RESAMPLES}, got {resamples}: below that a "
            f"{DEFAULT_CONFIDENCE:.0%} percentile interval has no tail resolution, "
            "and at resamples=1 it would be zero-width — i.e. it would render as "
            "infinitely precise."
        )
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise ValueError(
            f"seed must be an int, got {seed!r}: a published confidence interval "
            "must be reproducible, so there is no unseeded path — pass a "
            "different int if you want a different stream."
        )


# --------------------------------------------------------------------------
# The bootstrap kernel
# --------------------------------------------------------------------------


def _percentile(values: Sequence[float], p: float) -> float:
    """Linear-interpolated percentile of an **already-sorted** sequence.

    The standard interpolation (identical to ``numpy.percentile``'s default
    ``linear`` method), implemented in stdlib so the whitepaper's statistics do
    not import a numerics stack. ``p`` is a fraction in ``[0, 1]``.
    """
    if not values:
        raise ValueError("percentile of an empty sequence")
    if len(values) == 1:
        return float(values[0])
    k = (len(values) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi:
        return float(values[int(k)])
    return float(values[lo] * (hi - k) + values[hi] * (k - lo))


def _bootstrap_columns(
    columns: Sequence[Sequence[float]], *, resamples: int, rng: random.Random
) -> list[list[float]]:
    """Resample record indices and take **every column's mean on the SAME draw**.

    This function is the entire technical content of "paired". Each iteration
    draws **one** index vector — one hypothetical corpus — and then evaluates
    *all* columns against it. For a single column that is an ordinary bootstrap
    of the mean; for two columns it means the corpus draw is **common to both
    models**, so when the caller subtracts them the shared "which questions did
    we happen to draw?" variance **cancels** and only the models' disagreement
    survives.

    Drawing an independent index vector per column instead would silently turn
    the paired comparison back into a marginal one and inflate the difference's
    interval by roughly √2 — a mistake that produces a plausible-looking number,
    which is why the shared ``idx`` lives here rather than at each call site.

    Returns one list of ``resamples`` means per input column, index-aligned.
    """
    n = len(columns[0])
    idx_pool = range(n)
    out: list[list[float]] = [[] for _ in columns]
    for _ in range(resamples):
        idx = rng.choices(idx_pool, k=n)  # ONE corpus draw, shared by all columns
        for slot, column in enumerate(columns):
            out[slot].append(math.fsum(column[i] for i in idx) / n)
    return out


def _interval(distribution: list[float], confidence: float) -> tuple[float, float]:
    """The two-sided percentile interval of a bootstrap ``distribution``."""
    distribution.sort()
    alpha = (1.0 - confidence) / 2.0
    return _percentile(distribution, alpha), _percentile(distribution, 1.0 - alpha)


# --------------------------------------------------------------------------
# The marginal per-cell CI
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class ConfidenceInterval:
    """A per-cell **marginal** CI plus every input that produced it.

    Mirrors ``baseline.FloorDerivation``: the interval and its *policy* inputs
    (``method`` / ``confidence`` / ``resamples`` / ``seed``) travel together, so
    a reviewer can reproduce the number from the object alone and a change in
    policy is visible rather than silently re-pricing a published figure.

    **This is the generalization figure, not the comparison figure.** It is wide
    at ``n = 39`` (≈ ±0.09 near 0.90) and marginal CIs for two models will
    overlap almost always. That overlap does **not** mean the models are
    indistinguishable — use :func:`cell_paired_ci` to compare. See the module
    docstring.

    ``point`` / ``low`` / ``high`` / ``half_width`` are ``None`` for any
    ``status != "ok"``: a failed measurement must never surface as a number, and
    ``±0.0`` in particular would read as infinite precision.
    """

    metric: str
    status: str
    point: float | None
    low: float | None
    high: float | None
    half_width: float | None
    n_records: int
    zero_width: bool = False
    reason: str = ""
    method: str = CI_METHOD
    confidence: float = DEFAULT_CONFIDENCE
    resamples: int = DEFAULT_RESAMPLES
    seed: int = DEFAULT_SEED

    @property
    def measured(self) -> bool:
        """True iff this interval carries real bounds."""
        return self.status == CI_OK

    def to_dict(self) -> dict:
        """JSON-serialisable form."""
        return asdict(self)


def _unmeasured_ci(
    metric: str,
    status: str,
    reason: str,
    *,
    n_records: int = 0,
    confidence: float = DEFAULT_CONFIDENCE,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
) -> ConfidenceInterval:
    """An honestly-empty interval: null bounds + why. **Never** ``±0.0``."""
    return ConfidenceInterval(
        metric=metric,
        status=status,
        point=None,
        low=None,
        high=None,
        half_width=None,
        n_records=n_records,
        reason=reason,
        confidence=confidence,
        resamples=resamples,
        seed=seed,
    )


def bootstrap_ci(
    scores: Sequence[float],
    *,
    metric: str = "route",
    confidence: float = DEFAULT_CONFIDENCE,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
) -> ConfidenceInterval:
    """Percentile-bootstrap CI of the **mean** of ``scores`` (the pure primitive).

    ``scores`` are **per-record** scores — one per corpus record, each already a
    median over runs. Resampling them answers "what if we had drawn a different
    corpus?", which is the generalization question the matrix is published to
    answer. See :func:`cell_ci` for the cell-aware wrapper that gates on status.

    Degenerate inputs are handled explicitly rather than arithmetically:

    * **zero records** -> :data:`CI_EMPTY`, null bounds. (``score_corpus``
      returns ``0.0`` over an empty population — a convincing-looking
      catastrophe that measured nothing. Never reproduce that here.)
    * **n < ``MIN_BOOTSTRAP_N``** -> :data:`CI_TOO_FEW`, null bounds.
    * **all scores identical** -> a real, zero-width interval with
      :attr:`~ConfidenceInterval.zero_width` set. This one is a legitimate
      result, not a failure, and is typed as such.

    Pure: no I/O, no clock, no global RNG.

    Examples
    --------
    >>> ci = bootstrap_ci([1.0] * 20, resamples=200)
    >>> ci.status, ci.point, ci.zero_width  # every record agrees -> real 0 width
    ('ok', 1.0, True)
    >>> bootstrap_ci([], resamples=200).low is None  # measured nothing
    True
    """
    _validate_metric(metric)
    _validate_ci_args(confidence, resamples, seed)

    values = [float(s) for s in scores]
    n = len(values)
    if n == 0:
        return _unmeasured_ci(
            metric,
            CI_EMPTY,
            "zero records: there is nothing to bootstrap. An empty population is "
            "a filter error, not a score of 0.0.",
            confidence=confidence, resamples=resamples, seed=seed,
        )
    if n < MIN_BOOTSTRAP_N:
        return _unmeasured_ci(
            metric,
            CI_TOO_FEW,
            f"n={n} < MIN_BOOTSTRAP_N={MIN_BOOTSTRAP_N}: every resample of a "
            "single record is that same record, so the interval would be "
            "zero-width and read as infinitely precise.",
            n_records=n, confidence=confidence, resamples=resamples, seed=seed,
        )

    rng = random.Random(seed)
    (distribution,) = _bootstrap_columns([values], resamples=resamples, rng=rng)
    low, high = _interval(distribution, confidence)
    return ConfidenceInterval(
        metric=metric,
        status=CI_OK,
        point=round(statistics.fmean(values), 6),
        low=round(low, 6),
        high=round(high, 6),
        half_width=round((high - low) / 2.0, 6),
        n_records=n,
        # A real zero-width interval, reached iff every record scored the same.
        # Typed distinctly from a failure, which has null bounds instead.
        zero_width=(high == low),
        confidence=confidence,
        resamples=resamples,
        seed=seed,
    )


def _record_medians(cell: Mapping, metric: str) -> list[float]:
    """The cell's per-record scores — each already a median over runs."""
    out: list[float] = []
    for record in cell.get("records") or []:
        value = record.get(f"{metric}_score")
        if value is None:
            raise ValueError(
                f"record {record.get('record_id')!r} carries no {metric}_score: "
                "the cell is malformed. Refusing to average around the gap."
            )
        out.append(float(value))
    return out


def cell_ci(
    cell: Mapping,
    *,
    metric: str = "route",
    confidence: float = DEFAULT_CONFIDENCE,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
) -> ConfidenceInterval:
    """The marginal CI of one ``model_fitness/1.0`` cell.

    Gates on the cell's ``status`` **before touching its records** — an aborted
    cell carries *partial* records (``CorpusRunAborted.partial``), so reading
    them first would compute a confident-looking interval over an infrastructure
    outage. That is M2-I2-01's contract extended, not eroded: scores are ``None``
    whenever ``status != "ok"``, and so is their interval.

    Returns a :class:`ConfidenceInterval` **always** — the failure signal is
    ``status`` + null bounds, never an exception and never ``±0.0``, so a caller
    that forgets to check cannot accidentally format a zero.
    """
    _validate_metric(metric)
    _validate_ci_args(confidence, resamples, seed)

    status = cell.get("status")
    if status != CELL_STATUS_OK:
        return _unmeasured_ci(
            metric,
            CI_UNMEASURED,
            f"cell status={status!r}: the measurement did not happen "
            f"({cell.get('error') or 'no error recorded'}). Render 'N/A — "
            "measurement failed', never a number.",
            confidence=confidence, resamples=resamples, seed=seed,
        )
    if cell.get(f"{metric}_score") is None:
        # Defensive: contract says this cannot happen while status == "ok". If it
        # ever does, the cell is lying about one of the two — refuse both.
        return _unmeasured_ci(
            metric,
            CI_UNMEASURED,
            f"cell claims status={CELL_STATUS_OK!r} but its {metric}_score is "
            "None — contradictory cell, refusing to interval it.",
            confidence=confidence, resamples=resamples, seed=seed,
        )
    return bootstrap_ci(
        _record_medians(cell, metric),
        metric=metric,
        confidence=confidence,
        resamples=resamples,
        seed=seed,
    )


# --------------------------------------------------------------------------
# The paired model-vs-model difference — what the ranking actually reads
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class PairedDifference:
    """The CI of ``score_A − score_B`` under a **paired** bootstrap.

    Structurally distinct from :class:`ConfidenceInterval` on purpose: these two
    answer different questions and are not interchangeable, so the type system
    should not let them be. This is the object M2-I2-05's ranking and tie-band
    read.

    ``point > 0`` means A scored higher **on the observed records**;
    :attr:`verdict` says whether that lead survives both significance tests.
    """

    metric: str
    status: str
    model_a: str
    model_b: str
    point: float | None
    low: float | None
    high: float | None
    half_width: float | None
    n_records: int
    reason: str = ""
    method: str = CI_METHOD
    confidence: float = DEFAULT_CONFIDENCE
    resamples: int = DEFAULT_RESAMPLES
    seed: int = DEFAULT_SEED
    tie_band: float = TIE_BAND

    @property
    def measured(self) -> bool:
        """True iff this difference carries real bounds."""
        return self.status == CI_OK

    @property
    def excludes_zero(self) -> bool:
        """**Statistical** significance: the interval does not straddle 0.

        False means "we cannot tell these apart", which is a legitimate and
        useful finding — not a licence to fall back on the point estimate.
        """
        if not self.measured or self.low is None or self.high is None:
            return False
        return self.low > 0.0 or self.high < 0.0

    @property
    def within_tie_band(self) -> bool:
        """**Practical** insignificance: the lead is smaller than :data:`TIE_BAND`.

        A difference under the harness's own ~0.01 run-to-run drift is not a
        fact about the models, even if the paired bootstrap can resolve it.
        """
        if not self.measured or self.point is None:
            return False
        return abs(self.point) < self.tie_band

    @property
    def verdict(self) -> str:
        """Whether an order may be claimed — and if so, which way.

        Both tests must clear: the paired bootstrap must exclude zero
        (*statistical*) **and** the lead must exceed :data:`TIE_BAND`
        (*practical*). Either failing is a :data:`VERDICT_TIED` — the models are
        a **tied set, not an order**.

        "These models are indistinguishable on routing for this corpus" is a
        legitimate whitepaper finding; a fabricated ranking is not.
        """
        if not self.measured:
            return VERDICT_UNMEASURED
        if not self.excludes_zero or self.within_tie_band:
            return VERDICT_TIED
        return VERDICT_A if (self.point or 0.0) > 0 else VERDICT_B

    def to_dict(self) -> dict:
        """JSON-serialisable form, including the derived verdict."""
        data = asdict(self)
        data["verdict"] = self.verdict
        data["excludes_zero"] = self.excludes_zero
        data["within_tie_band"] = self.within_tie_band
        return data


def _unmeasured_diff(
    metric: str,
    status: str,
    reason: str,
    *,
    model_a: str,
    model_b: str,
    n_records: int = 0,
    confidence: float = DEFAULT_CONFIDENCE,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
    tie_band: float = TIE_BAND,
) -> PairedDifference:
    """An honestly-empty difference: null bounds + why."""
    return PairedDifference(
        metric=metric,
        status=status,
        model_a=model_a,
        model_b=model_b,
        point=None,
        low=None,
        high=None,
        half_width=None,
        n_records=n_records,
        reason=reason,
        confidence=confidence,
        resamples=resamples,
        seed=seed,
        tie_band=tie_band,
    )


def paired_bootstrap_ci(
    scores_a: Sequence[float],
    scores_b: Sequence[float],
    *,
    metric: str = "route",
    model_a: str = "a",
    model_b: str = "b",
    confidence: float = DEFAULT_CONFIDENCE,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
    tie_band: float = TIE_BAND,
) -> PairedDifference:
    """Paired percentile bootstrap of ``mean(A) − mean(B)`` (the pure primitive).

    ``scores_a[i]`` and ``scores_b[i]`` **must be the same corpus record** — the
    pairing is positional here, and :func:`cell_paired_ci` is what establishes it
    by ``record_id``. Feeding misaligned lists produces a number that looks fine
    and means nothing.

    Each resample draws **one** index vector and scores both models on it, so the
    corpus draw cancels and the interval reflects only where the two models
    actually disagree. On correlated inputs — which two models on one corpus
    always are, since hard questions are hard for both — this is **much tighter**
    than the two marginal CIs suggest, and that gap is the entire reason the
    ranking is defensible at n=39 when the marginals overlap.

    Pure: no I/O, no clock, no global RNG.

    Examples
    --------
    >>> a = [1.0, 1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0]
    >>> d = paired_bootstrap_ci(a, a, resamples=500)  # a model vs itself
    >>> d.point, d.low, d.high, d.verdict  # identical -> exactly no difference
    (0.0, 0.0, 0.0, 'tied')
    """
    _validate_metric(metric)
    _validate_ci_args(confidence, resamples, seed)
    if not isinstance(tie_band, (int, float)) or isinstance(tie_band, bool):
        raise ValueError(f"tie_band must be a number, got {tie_band!r}")
    if tie_band < 0:
        raise ValueError(f"tie_band must be >= 0, got {tie_band!r}")

    a = [float(s) for s in scores_a]
    b = [float(s) for s in scores_b]
    if len(a) != len(b):
        raise ValueError(
            f"paired bootstrap needs equal-length, record-aligned inputs, got "
            f"{len(a)} vs {len(b)}: an unpaired difference is not the quantity "
            "this function reports. Use cell_paired_ci to align by record_id."
        )

    kwargs = dict(
        model_a=model_a, model_b=model_b, confidence=confidence,
        resamples=resamples, seed=seed, tie_band=tie_band,
    )
    n = len(a)
    if n == 0:
        return _unmeasured_diff(
            metric, CI_EMPTY,
            "zero paired records: nothing to compare. An empty population is a "
            "filter error, not a difference of 0.0.",
            **kwargs,
        )
    if n < MIN_BOOTSTRAP_N:
        return _unmeasured_diff(
            metric, CI_TOO_FEW,
            f"n={n} < MIN_BOOTSTRAP_N={MIN_BOOTSTRAP_N}: every resample is the "
            "same single record, so the difference would be zero-width and read "
            "as infinitely precise.",
            n_records=n, **kwargs,
        )

    rng = random.Random(seed)
    # ONE shared index draw per resample — this is what makes it paired.
    dist_a, dist_b = _bootstrap_columns([a, b], resamples=resamples, rng=rng)
    diffs = [x - y for x, y in zip(dist_a, dist_b)]
    low, high = _interval(diffs, confidence)
    return PairedDifference(
        metric=metric,
        status=CI_OK,
        model_a=model_a,
        model_b=model_b,
        point=round(statistics.fmean(a) - statistics.fmean(b), 6),
        low=round(low, 6),
        high=round(high, 6),
        half_width=round((high - low) / 2.0, 6),
        n_records=n,
        confidence=confidence,
        resamples=resamples,
        seed=seed,
        tie_band=tie_band,
    )


def cell_paired_ci(
    cell_a: Mapping,
    cell_b: Mapping,
    *,
    metric: str = "route",
    confidence: float = DEFAULT_CONFIDENCE,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
    tie_band: float = TIE_BAND,
) -> PairedDifference:
    """Paired difference between two cells, **aligned by ``record_id``**.

    Alignment is by id rather than position because a positional zip of two
    cells whose record order differs would silently compare unrelated questions
    and still return a plausible number. Cells of one matrix score the same
    corpus, so a mismatch means something is wrong upstream: the intersection is
    used and the drop is **logged loudly** rather than swallowed.

    Either cell failing (``status != "ok"``) makes the comparison unmeasured —
    an outage in one arm is not evidence about the other.
    """
    _validate_metric(metric)
    _validate_ci_args(confidence, resamples, seed)

    model_a = str(cell_a.get("model", "a"))
    model_b = str(cell_b.get("model", "b"))
    kwargs = dict(
        model_a=model_a, model_b=model_b, confidence=confidence,
        resamples=resamples, seed=seed, tie_band=tie_band,
    )

    for label, cell in (("a", cell_a), ("b", cell_b)):
        status = cell.get("status")
        if status != CELL_STATUS_OK:
            return _unmeasured_diff(
                metric, CI_UNMEASURED,
                f"cell {label} ({cell.get('model')!r}) has status={status!r}: the "
                "measurement did not happen, so there is nothing to compare "
                "against. This is not a tie.",
                **kwargs,
            )

    by_id_a = {r.get("record_id"): r for r in cell_a.get("records") or []}
    by_id_b = {r.get("record_id"): r for r in cell_b.get("records") or []}
    common = sorted(k for k in (by_id_a.keys() & by_id_b.keys()) if k is not None)
    if len(common) != len(by_id_a) or len(common) != len(by_id_b):
        LOG.warning(
            "paired comparison %s vs %s: record sets differ (%d vs %d, %d in "
            "common) — cells of one matrix should score the SAME corpus, so this "
            "signals a corpus/filter mismatch upstream. Comparing on the "
            "intersection only.",
            model_a, model_b, len(by_id_a), len(by_id_b), len(common),
        )
    if not common:
        return _unmeasured_diff(
            metric, CI_EMPTY,
            f"cells {model_a!r} and {model_b!r} share no record_ids — they did "
            "not score the same corpus, so no paired comparison exists.",
            **kwargs,
        )

    key = f"{metric}_score"
    return paired_bootstrap_ci(
        [float(by_id_a[k][key]) for k in common],
        [float(by_id_b[k][key]) for k in common],
        metric=metric,
        **kwargs,
    )


# --------------------------------------------------------------------------
# The across-run spread — retained, disclosed, and deliberately awkward to
# mistake for the CI above
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class UnstableRunSpread:
    """The **n=3 across-run** sampling-noise figure. **Not a confidence interval.**

    Named and shaped to be hard to misuse. It shares **no** field name with
    :class:`ConfidenceInterval` — no ``low``/``high``/``point``/``half_width`` —
    so it cannot be duck-typed into a ± slot and rendered as a precision claim.
    It reports ``n_runs`` where the CI reports ``n_records``, because the whole
    distinction is *which* n you are quoting: **3** here, **39** there.

    Retained because it is real, disclosed because it is unreliable: see
    :data:`RUN_SPREAD_CAVEAT`, which every instance carries.

    ``run_mean`` + ``run_range`` are the legacy ``--runs`` mean+range pair, kept
    so the matrix stays comparable with the CLI baseline's already-collected
    JSONL (``benchmark_models.py``'s aggregation, which this issue upgrades
    *around* rather than edits).

    ⚠️ **``run_mean`` is not the cell's ``route_score``.** The legacy figure is
    the mean **over runs** of each run's corpus score; the cell's score is the
    mean over records of each record's **median** over runs. On a record that
    flaps 1/1/0 those differ (median 1.0 vs mean 0.667), so the two numbers are
    close but not equal — and quoting one as the other would be a silent
    comparability bug. The distinction is why both are carried.
    """

    metric: str
    n_runs: int
    run_scores: list[float] = field(default_factory=list)
    run_mean: float | None = None
    sigma_run: float | None = None
    run_range: float | None = None
    caveat: str = RUN_SPREAD_CAVEAT

    def to_dict(self) -> dict:
        """JSON-serialisable form — caveat included, never strippable by accident."""
        return asdict(self)


def cell_run_spread(cell: Mapping, *, metric: str = "route") -> UnstableRunSpread:
    """The cell's across-run spread — the legacy mean+range figure, kept honest.

    This is the ``--runs`` aggregation the CLI baseline reports, retained for
    comparability. The per-run corpus scores come from
    ``baseline.per_run_corpus_scores`` — **imported, not recomputed** — so this
    module cannot drift from the FLOOR's variance data.

    **It is not the matrix's disclosed uncertainty.** At ``runs=3`` this quantity
    is itself mostly noise (:data:`RUN_SPREAD_CAVEAT` carries the measured 2.6x
    and 11x swings between identical runs), which is exactly why M2-I2-04 exists:
    the matrix consumes :func:`cell_ci`'s bootstrap instead. Use this only as a
    disclosed footnote, and only with its caveat attached.

    ``sigma_run``/``run_range`` are ``None`` — never ``0.0`` — when there is no
    across-run data to reduce, because a zero spread and an absent spread are
    very different claims.
    """
    _validate_metric(metric)
    if cell.get("status") != CELL_STATUS_OK:
        return UnstableRunSpread(metric=metric, n_runs=0)
    # The cell is duck-compatible with a report dict (it carries ``records`` with
    # per-run ``*_scores`` lists), which is exactly the shape ``baseline`` reads.
    run_scores = per_run_corpus_scores(cell, metric)
    return UnstableRunSpread(
        metric=metric,
        n_runs=len(run_scores),
        run_scores=[round(s, 6) for s in run_scores],
        # The legacy ``--runs`` mean: mean OVER RUNS, which is NOT the cell's
        # mean-of-per-record-medians. See the class docstring.
        run_mean=round(statistics.fmean(run_scores), 6) if run_scores else None,
        sigma_run=(
            round(statistics.stdev(run_scores), 6) if len(run_scores) > 1 else None
        ),
        run_range=(
            round(max(run_scores) - min(run_scores), 6) if run_scores else None
        ),
    )


# --------------------------------------------------------------------------
# Cell annotation — what M2-I2-05 consumes
# --------------------------------------------------------------------------


def annotate_cell(
    cell: Mapping,
    *,
    confidence: float = DEFAULT_CONFIDENCE,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
) -> dict:
    """A **copy** of ``cell`` carrying its CIs — the ``route_score ± CI`` shape.

    Adds the flat :data:`CI_COLUMNS` (all mapped in ``matrix_runner.TEMPLATE``,
    so they survive ``cell_to_doc`` into the index) plus a nested ``run_spread``
    block.

    ``run_spread`` is **deliberately not** a mapped column. It is not the
    hazard-1 "silently dropped" bug: it is the n=3 figure, and a dashboard field
    sitting next to ``route_ci_low`` is precisely the confusion this module is
    built to prevent. It stays in the JSONL — the durable source of truth
    M2-I2-05 renders the whitepaper from — where it can keep its caveat attached.
    Pinned by ``test_run_spread_is_deliberately_not_indexed``.

    On a failed cell every CI column is ``None``; ``cell_to_doc`` drops null
    values, so such a cell ships with **no** CI fields rather than ``±0.0``.

    Pure: returns a new dict and never mutates ``cell``.
    """
    _validate_ci_args(confidence, resamples, seed)
    out = dict(cell)
    intervals = {
        metric: cell_ci(
            cell, metric=metric, confidence=confidence, resamples=resamples, seed=seed
        )
        for metric in METRICS
    }
    for metric, ci in intervals.items():
        out[f"{metric}_ci_low"] = ci.low
        out[f"{metric}_ci_high"] = ci.high
        out[f"{metric}_ci_half_width"] = ci.half_width
    out["ci_method"] = CI_METHOD
    out["ci_confidence"] = confidence
    out["ci_resamples"] = resamples
    out["ci_seed"] = seed
    # Both metrics gate identically (same status, same records), so route's
    # status is the cell's status. Pinned by test_ci_status_agrees_across_metrics.
    out["ci_status"] = intervals["route"].status
    out["run_spread"] = {
        metric: cell_run_spread(cell, metric=metric).to_dict() for metric in METRICS
    }
    return out
