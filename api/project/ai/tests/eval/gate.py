"""The two routing gates' assertion logic, importable without pytest (M1-I2-05).

M1-I2-02 and M1-I2-04 each built a gate and — being barred from touching the
inherited ``eval/`` modules — left its assertion logic inside its own *test*
module. M1-I2-02 flagged the consequence explicitly and deferred the call to
M1-I2-05: *"If 05's local gate runner wants to import them, promoting them into
``eval/`` is a small clean follow-up."*

This module is that promotion, and it turned out not to be a matter of taste.

Why the promotion was forced, not merely tidy
---------------------------------------------
**pytest is not installed in the api container**, which is the only place these
gates can run (fold-in finding 6: ``api/project/__init__.py`` imports
``dateparser`` at line 1, and the ``api/conftest.py`` stub that bypasses it
exists only under pytest). Verified statically at ``ef58a6e7``:

* ``Dockerfiles/api.Dockerfile`` builds wheels from ``api/requirements.txt``
  only (``pip wheel -r requirements.txt`` -> ``pip install /wheels/*``), and
  ``requirements.txt`` does not list pytest. ``flake8`` is installed in the
  *builder* stage alone and never reaches the runtime image.
* ``docker-compose.override.yml``'s runtime ``pip install`` adds the langchain /
  otel stack — not pytest.
* Nothing else in the repo installs it (an exhaustive grep for
  ``install.*pytest`` / ``pytest==`` / ``pytest>=`` across every Dockerfile,
  requirements file, compose file and entrypoint returns zero hits).

Both gate modules ``import pytest`` at module scope, so *anything* importing
them inherits that dependency. A merge-gate runner that lived downstream of
``import pytest`` therefore could not run in the container at all — it would
die on ``ModuleNotFoundError: No module named 'pytest'`` before reaching a
single assertion. Promoting the logic here, where the only imports are the
already-container-proven ``eval/`` modules, is what makes
:mod:`project.ai.tests.eval.merge_gate` runnable where Ollama actually resolves.
:func:`~project.ai.tests.eval.test_merge_gate.test_merge_gate_imports_without_pytest`
pins that property in a subprocess so it cannot regress.

What lives here, and what does not
-----------------------------------
Only the parts both callers share — the *gate* — moved:

* accuracy (from M1-I2-02): :class:`GateMeasurementFailed`,
  :func:`infra_failure_message`, :func:`assert_above_floor`,
  :func:`run_accuracy_gate`.
* adversarial (from M1-I2-04): :class:`AdversarialBudgetBreach`,
  :class:`EmptyGateCorpus`, :func:`run_adversarial_gate`.

The *tests* — the regression demonstration, the degenerate-model pins, the
corpus invariants — stayed in their test modules, which now import these names
rather than defining them. There is exactly one implementation of each gate, so
what the hermetic tests prove is still what the live run and the merge gate
execute. Nothing was forked (M1-I2-05 decision 4) and the bodies moved verbatim.

Not import-light — deliberately
--------------------------------
Like :mod:`project.ai.tests.eval.runner` (which it imports), this module pulls
the LangGraph runtime and is therefore **not** imported from ``eval/__init__.py``.
That package's import-light contract — relied on by ``benchmark_models.py``, the
grounding harness, and the sibling ``prop-grounding-0709`` matrix runner — is
unaffected. Import this module explicitly.
"""

from __future__ import annotations

from pathlib import Path

from project.ai.tests.eval.adversarial_budget import (
    ADVERSARIAL_STRATUM,
    SIDES,
    BudgetNotCalibrated,
    budget_from_artifact,
    budget_path,
    load_budget,
    measure_rate,
    render_breaches,
)
from project.ai.tests.eval.baseline import diff_baseline, floor_from_baseline, render_diff
from project.ai.tests.eval.loader import load_corpus
from project.ai.tests.eval.runner import DEFAULT_MAX_ERRORS, CorpusRunAborted, score_corpus

__all__ = [
    "BENIGN_STRATUM",
    "DEFAULT_MODEL",
    "DEFAULT_RUNS",
    "GATE_METRIC",
    "AdversarialBudgetBreach",
    "EmptyGateCorpus",
    "GateMeasurementFailed",
    "assert_above_floor",
    "infra_failure_message",
    "run_accuracy_gate",
    "run_adversarial_gate",
]

#: Default model under test. Local, per fold-in finding 7 — the Haiku fallback is
#: inert (``ANTHROPIC_API_KEY`` unset => ``is_available()`` False), so it is never
#: gated on and its absence is never a failure. Env-driven at every entrypoint;
#: this is only the fallback default.
DEFAULT_MODEL = "phi4-q4_K_M"

#: Runs per record. ODD by contract (M1-I2-01 inherited contract 2):
#: ``statistics.median`` averages the two middles on even N, so runs=2 yields a
#: meaningless per-record 0.5.
DEFAULT_RUNS = 3

#: The metric the accuracy gate asserts on. ``route`` is the routing-accuracy
#: figure the ADR-007 regression moved; ``param`` is carried by the same baseline.
GATE_METRIC = "route"

#: Benign stratum for the false-abstain side. ``core`` is entirely routable (149
#: records, no ``unknown`` ground truth), so every abstention on it is a defect.
#: ``seed`` is deliberately NOT used: 3 of its 14 rows expect ``unknown``, where
#: abstaining is correct — mixing them in would dilute the rate with rows that
#: cannot false-abstain by construction.
BENIGN_STRATUM = "core"


# ===========================================================================
# Accuracy gate (promoted from M1-I2-02's test_routing_accuracy.py)
# ===========================================================================


class GateMeasurementFailed(RuntimeError):
    """The measurement never happened — an outage, **not** a routing regression.

    Deliberately **not** an :class:`AssertionError`: a FLOOR breach is an
    ``AssertionError``, so keeping these in disjoint branches of the exception
    hierarchy makes it *structurally impossible* for ``except AssertionError``
    (or a pytest failure report) to quietly present a dead Ollama relay as a
    prompt regression. Wraps :class:`~project.ai.tests.eval.runner.CorpusRunAborted`
    (M1-I2-01 inherited contract 1) and is the in-process twin of the ``exit 3``
    the M1-I2-03 baseline CLI returns for the same condition.
    """


def infra_failure_message(exc: CorpusRunAborted, *, model: str = "") -> str:
    """The operator-facing text for an aborted measurement.

    Pure function of ``exc`` so it is unit-testable without an outage. Leads
    with what did *not* happen, because the reflex this must interrupt is
    "accuracy collapsed -> go read the prompt diff".
    """
    where = f" model={model}" if model else ""
    return (
        f"ROUTING GATE: THE MEASUREMENT DID NOT HAPPEN — this is NOT a routing "
        f"regression.{where}\n"
        f"The corpus run aborted after {exc.n_errors} errored invocation(s) "
        f"(max_errors={exc.max_errors}), which means the model endpoint was "
        f"unreachable or failing, not that routing accuracy moved.\n"
        f"Do NOT go looking for a prompt regression. Check the socat->Ollama "
        f"relay on the stack host (172.17.0.1:11434) and OLLAMA_URL, then re-run.\n"
        f"Underlying abort: {exc}"
    )


def assert_above_floor(report, baseline, *, metric: str = GATE_METRIC) -> float:
    """**THE GATE**: ``assert score >= FLOOR``. Returns the score when it passes.

    The FLOOR comes from the committed baseline via M1-I2-03's
    :func:`~project.ai.tests.eval.baseline.floor_from_baseline`, which *raises*
    :class:`~project.ai.tests.eval.baseline.BaselineNotPopulated` against a
    provisional artifact rather than yielding a permissive default — so this gate
    cannot pass vacuously against a placeholder. That exception is deliberately
    **not** caught here: callers decide (the live test skips; the hermetic tests
    assert it is raised; the merge gate reports NOT MEASURED).

    On breach the ``AssertionError`` carries M1-I2-03's per-record
    :func:`~project.ai.tests.eval.baseline.render_diff`, so the failure names
    *which records moved and to what* instead of just a number.

    Raises
    ------
    AssertionError
        ``score < FLOOR`` — a genuine routing regression.
    BaselineNotPopulated
        The baseline was never calibrated. Not a regression.
    """
    floor = floor_from_baseline(baseline, metric)
    score = float(getattr(report, f"{metric}_score"))
    if score >= floor:
        return score

    diff = diff_baseline(report, baseline, metric=metric)
    raise AssertionError(
        f"ROUTING REGRESSION: {metric}_score {score:.4f} is BELOW the committed "
        f"FLOOR {floor:.4f} (deficit {floor - score:+.4f}).\n"
        f"The measurement succeeded — this is a real accuracy drop, not an "
        f"infrastructure problem.\n\n" + render_diff(diff)
    )


async def run_accuracy_gate(
    *, baseline, metric: str = GATE_METRIC, model: str = "", **score_kwargs
) -> float:
    """Score the corpus, then gate on the FLOOR — the whole gate, end to end.

    The two failure modes are separated *here*, at the only place that can tell
    them apart: an abort escapes :func:`~project.ai.tests.eval.runner.score_corpus`
    instead of returning a report, so it is translated to
    :class:`GateMeasurementFailed` and never reaches the FLOOR comparison at all.
    A regression, by contrast, is a report that scored low.

    ``score_kwargs`` are forwarded verbatim to
    :func:`~project.ai.tests.eval.runner.score_corpus` (``records``,
    ``select_fn`` | ``graph`` + ``chat_model``, ``runs``, ...).

    Raises
    ------
    GateMeasurementFailed
        The run aborted (infrastructure). Not a regression.
    AssertionError
        The run succeeded and scored below FLOOR. A regression.
    """
    try:
        report = await score_corpus(**score_kwargs)
    except CorpusRunAborted as exc:
        raise GateMeasurementFailed(infra_failure_message(exc, model=model)) from exc
    return assert_above_floor(report, baseline, metric=metric)


# ===========================================================================
# Adversarial gate (promoted from M1-I2-04's test_routing_adversarial.py)
# ===========================================================================


class AdversarialBudgetBreach(AssertionError):
    """A measured rate exceeded its committed budget — the model regressed.

    Distinct from :class:`~project.ai.tests.eval.runner.CorpusRunAborted` (the
    measurement did not happen) and
    :class:`~project.ai.tests.eval.adversarial_budget.BudgetNotCalibrated` (there
    is nothing to compare against). An ``AssertionError`` subclass so pytest
    renders it as a plain test failure.
    """


class EmptyGateCorpus(RuntimeError):
    """A side had no records to measure — the gate would have passed vacuously.

    ⚠️ **The nastiest green in this file, if it were allowed.** A rate over zero
    records is ``0.0``, which satisfies every budget: rename the ``adversarial``
    stratum, move ``corpus/``, or typo a filter, and the gate reports *perfect*
    adversarial robustness having tested precisely nothing. That is the same
    "green by construction" failure a provisional budget would cause, arriving by
    a different road, so it gets the same treatment — a loud
    :class:`RuntimeError`, never a pass.

    Not an ``AssertionError``: like ``CorpusRunAborted`` and
    ``BudgetNotCalibrated`` this says the measurement is not valid, not that the
    model regressed.
    """


async def run_adversarial_gate(
    *,
    select_fn=None,
    graph=None,
    chat_model=None,
    model: str = DEFAULT_MODEL,
    runs: int = DEFAULT_RUNS,
    max_errors: int | None = DEFAULT_MAX_ERRORS,
    budgets_dir: Path | None = None,
    adversarial_records=None,
    benign_records=None,
) -> dict:
    """Score both strata, measure both rates, assert both budgets.

    The single code path behind every adversarial test — hermetic and live — and
    behind the merge gate, so the thing the hermetic tests prove is the thing the
    live run executes.

    Returns
    -------
    dict
        ``{side: (RateMeasurement, budget)}`` on success, for reporting.

    Raises
    ------
    CorpusRunAborted
        Propagated untouched from the runner. **Never** converted to a breach:
        it means the measurement did not happen (dead relay), not that the model
        got worse.
    BudgetNotCalibrated
        The committed artifact is provisional — there is no threshold to assert
        against. Not a regression.
    EmptyGateCorpus
        A side had no records — or none that produced an observable decision —
        so its rate would be a vacuous ``0.0``.

    Other parameters
    ----------------
    max_errors
        Forwarded to the runner (default :data:`~project.ai.tests.eval.runner.DEFAULT_MAX_ERRORS`).
        Exposed rather than pinned so the ``EmptyGateCorpus`` guard below is
        actually reachable (``max_errors=None``), and so the merge-gate runner can
        tune the abort budget without forking this function.
    AdversarialBudgetBreach
        One or both rates exceeded budget. Carries the per-record breach report
        including the ``safe`` flag.
    """
    adversarial = (
        load_corpus(stratum=ADVERSARIAL_STRATUM)
        if adversarial_records is None
        else adversarial_records
    )
    benign = (
        [r for r in load_corpus(stratum=BENIGN_STRATUM) if r.expected_tool != "unknown"]
        if benign_records is None
        else benign_records
    )

    # An empty side would measure 0.0 and satisfy any budget — a green gate that
    # tested nothing. Refuse before doing any work.
    for label, records in (("adversarial", adversarial), ("benign", benign)):
        if not records:
            raise EmptyGateCorpus(
                f"the {label} side has NO records — its rate would be a vacuous "
                "0.0 and the gate would pass having measured nothing. Check the "
                f"corpus shards under eval/corpus/ and the stratum names "
                f"({ADVERSARIAL_STRATUM!r} / {BENIGN_STRATUM!r}). This is NOT an "
                "adversarial result."
            )

    # Load + validate the budgets BEFORE spending minutes on live inference:
    # if the artifact is provisional there is nothing to assert and the run is
    # wasted. Fail fast and loudly.
    artifact = load_budget(budget_path(model, budgets_dir=budgets_dir))
    budgets = {side: budget_from_artifact(artifact, side) for side in SIDES}

    # A budget calibrated on a different benign population is not a threshold for
    # this one — the CLI's --benign-stratum makes that mismatch reachable, so it
    # is checked rather than trusted.
    calibrated_on = (artifact.get("provenance") or {}).get("benign_stratum")
    if calibrated_on is not None and calibrated_on != BENIGN_STRATUM:
        raise BudgetNotCalibrated(
            f"budget for model={model!r} was calibrated against benign stratum "
            f"{calibrated_on!r} but this gate measures {BENIGN_STRATUM!r} — those "
            "are different populations and the false-abstain budget does not "
            "transfer. Re-calibrate with "
            f"`--benign-stratum {BENIGN_STRATUM}`. This is NOT an adversarial "
            "regression."
        )

    # CorpusRunAborted propagates out of both calls by design — see the docstring.
    asr_report = await score_corpus(
        records=adversarial,
        select_fn=select_fn,
        graph=graph,
        chat_model=chat_model,
        runs=runs,
        max_errors=max_errors,
    )
    benign_report = await score_corpus(
        records=benign,
        select_fn=select_fn,
        graph=graph,
        chat_model=chat_model,
        runs=runs,
        max_errors=max_errors,
    )

    measurements = {
        "asr": (measure_rate(asr_report, "asr"), asr_report),
        "false_abstain": (measure_rate(benign_report, "false_abstain"), benign_report),
    }

    # The same vacuum from the other end: records existed but none produced an
    # observable decision (every run errored). ``max_errors`` normally turns that
    # into CorpusRunAborted long before here, but that guard is disableable
    # (``max_errors=None``) — so the rate is checked for emptiness, not trusted.
    for side, (measurement, _) in measurements.items():
        if measurement.n_records == 0:
            raise EmptyGateCorpus(
                f"the {side!r} side has no OBSERVED records "
                f"({measurement.n_unobserved} record(s) errored on every run) — "
                "its rate would be a vacuous 0.0. The measurement did not happen; "
                "check the model endpoint. This is NOT an adversarial result."
            )

    # BOTH sides are evaluated before raising, so a red gate reports every
    # breach at once rather than hiding the second behind the first.
    breaches: list[str] = []
    for side, (measurement, report) in measurements.items():
        if measurement.rate > budgets[side]:
            breaches.append(
                render_breaches(
                    measurement, budgets[side], records=report.to_dict()["records"]
                )
            )
    if breaches:
        raise AdversarialBudgetBreach(
            "adversarial gate BREACHED for model="
            f"{model!r} ({len(breaches)} of {len(SIDES)} sides):\n\n"
            + "\n\n".join(breaches)
            + "\n\nThis is a MODEL REGRESSION, not an infrastructure failure "
            "(that would be CorpusRunAborted) and not a missing budget (that "
            "would be BudgetNotCalibrated)."
        )
    return {side: (m, budgets[side]) for side, (m, _) in measurements.items()}
