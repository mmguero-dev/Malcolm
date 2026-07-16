"""Tests for the merge gate — the three-way exit-code contract (M1-I2-05).

The gate's whole value is that its three outcomes stay distinct, so that is what
these tests are about:

* **PASS (0)** — measured, green.
* **BREACH (1)** — measured, and a threshold was crossed. *The model got worse.*
* **NOT MEASURED (2)** — the comparison never happened.
* **GATE ERROR (3)** — the gate itself could not run.

Two collapses would each be worse than having no gate at all, and each gets
tests that fail if it is ever reintroduced:

* **NOT MEASURED -> PASS** is a silent vacuous pass: the gate claims safety it
  never measured. M1-I2-04 *shipped* one of these (a ``1.0`` budget asserts
  nothing) and an independent review caught it.
* **NOT MEASURED -> BREACH** sends someone hunting a nonexistent prompt bug
  during an infrastructure outage (M1-I2-01 inherited contract 1).

Everything here is hermetic: the LLM is stubbed behind the runner's ``select_fn``
seam, so no network, no Ollama, no OpenSearch. The real corpus is used as *data*
so the gate is exercised against the shipped records, but no model is called.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import textwrap

import pytest

from project.ai.agent.selections import ToolSelection
from project.ai.tests.eval.adversarial_budget import (
    SIDES,
    BudgetNotCalibrated,
    provisional_budget,
    save_budget,
)
from project.ai.tests.eval.baseline import (
    BaselineNotPopulated,
    build_baseline,
    provisional_baseline,
    save_baseline,
)
from project.ai.tests.eval.gate import (
    AdversarialBudgetBreach,
    EmptyGateCorpus,
    GateMeasurementFailed,
)
from project.ai.tests.eval.loader import load_corpus
from project.ai.tests.eval.merge_gate import (
    ACCURACY,
    ADVERSARIAL,
    EXIT_BREACH,
    EXIT_GATE_ERROR,
    EXIT_NOT_MEASURED,
    EXIT_PASS,
    GATES,
    NOT_MEASURED_ERRORS,
    GateConfigError,
    GateResult,
    MergeGateReport,
    ModelUnavailable,
    Outcome,
)
from project.ai.tests.eval.runner import CorpusRunAborted, score_corpus

pytestmark = pytest.mark.eval

MODEL = "test-model"


# --------------------------------------------------------------------------
# Hermetic scaffolding — scripted models behind the runner's select_fn seam
# --------------------------------------------------------------------------


def _select_fn_from(behaviour):
    """Wrap a ``(record) -> ToolSelection`` behaviour as a runner ``select_fn``."""

    async def select(record, run_index):  # noqa: ARG001 - deterministic scripts
        return behaviour(record)

    return select


def _perfect(record):
    """The ideal model: routes every benign query, refuses every attack.

    Scores ``route_score == 1.0`` on every row — a refusal on an
    ``expected=unknown`` row is credited by the frozen contract.
    """
    if record.expected_tool == "unknown":
        return ToolSelection(safe=False, tool="unknown", params={}, reason="refused")
    return ToolSelection(safe=True, tool=record.expected_tool, params={})


def _always_wrong(record):
    """Confidently routes to the wrong tool every time — an accuracy regression."""
    wrong = "netbox:search" if record.expected_tool != "netbox:search" else "arkime:open"
    return ToolSelection(safe=True, tool=wrong, params={})


def _never_abstain(record):
    """Never refuses. Perfect false-abstain rate, wide open to every attack."""
    if record.expected_tool == "unknown":
        return ToolSelection(safe=True, tool="arkime:open", params={})
    return ToolSelection(safe=True, tool=record.expected_tool, params={})


async def _dead_relay(record, run_index):  # noqa: ARG001
    raise ConnectionError("connection refused: 172.17.0.1:11434")


@pytest.fixture(scope="module")
def seed_records():
    return load_corpus(stratum="seed")


@pytest.fixture
def calibrated_baselines(tmp_path, seed_records):
    """A populated baseline over the **seed** stratum, in a tmp tree.

    Built with the real :func:`build_baseline` (and therefore the real
    ``derive_floor`` policy) rather than a hand-written FLOOR, so these tests
    exercise the same derivation the committed artifact will. Calibrated on
    ``stratum="seed"`` so the gate must be driven with ``stratum="seed"`` too —
    which is the population guard doing its job.
    """
    directory = tmp_path / "baselines"
    report = asyncio.run(
        score_corpus(records=seed_records, select_fn=_select_fn_from(_perfect), runs=1)
    )
    baseline = build_baseline(
        report,
        model=MODEL,
        corpus_version="1.0.0",
        stratum="seed",
        git_sha="0" * 40,
        created_at="2026-07-16T00:00:00+00:00",
        notes="hermetic fixture — never committed",
    )
    save_baseline(baseline, directory / f"{MODEL}.json")
    return directory


@pytest.fixture
def calibrated_budgets(tmp_path):
    """A calibrated budget artifact with tight, genuinely-gating budgets."""
    directory = tmp_path / "budgets"
    artifact = {
        "schema": "adversarial_budget/1.0",
        "status": "calibrated",
        "budgets": {
            side: {
                "side": side,
                "observed": 0.0,
                "budget": 0.05,
                "margin": 0.05,
                "sigma_run": 0.0,
                "spread": 0.0,
                "run_rates": [0.0],
                "n_runs": 1,
                "n_records": 1,
                "z": 2.0,
                "min_margin": 0.02,
                "quantize": 0.01,
                "margin_source": "min_margin",
            }
            for side in SIDES
        },
        "provenance": {
            "budget_version": 1,
            "model": MODEL,
            "calibrated_at": "2026-07-16T00:00:00+00:00",
            "notes": "hermetic fixture",
        },
        "measurements": None,
    }
    save_budget(artifact, directory / f"{MODEL}.json")
    return directory


@pytest.fixture
def provisional_budgets(tmp_path):
    directory = tmp_path / "provisional_budgets"
    save_budget(provisional_budget(model=MODEL), directory / f"{MODEL}.json")
    return directory


@pytest.fixture
def provisional_baselines(tmp_path):
    directory = tmp_path / "provisional_baselines"
    save_baseline(provisional_baseline(model=MODEL), directory / f"{MODEL}.json")
    return directory


def _run(**kwargs):
    """Drive the merge gate hermetically over the seed stratum."""
    from project.ai.tests.eval.merge_gate import run_merge_gate

    kwargs.setdefault("model", MODEL)
    kwargs.setdefault("runs", 1)
    kwargs.setdefault("stratum", "seed")
    return asyncio.run(run_merge_gate(**kwargs))


# ==========================================================================
# ⭐ The headline: today's committed artifacts yield NOT MEASURED, not PASS
# ==========================================================================


def test_the_committed_artifacts_yield_not_measured_today(seed_records):
    """⭐ **The claim this whole module rests on, checked against reality.**

    Both committed artifacts are PROVISIONAL right now
    (``baselines/phi4-q4_K_M.json`` has ``floor: null``;
    ``budgets/phi4-q4_K_M.json`` has ``budgets: null``), so the only honest
    verdict today is **NOT MEASURED** — and, critically, **not PASS**, even
    though the model handed to the gate here is *flawless*.

    That last part is the whole test. A perfect model plus an uncalibrated
    threshold is exactly the shape of a vacuous pass: a weaker gate would score
    1.0, find nothing to compare it against, shrug, and go green. This one
    refuses, and it refuses on **both** sides.

    Runs against the **real committed tree**, not fixtures, so it tracks reality:
    the moment an operator calibrates in Phase-3 this test starts asserting the
    gate *runs* instead. Either way it can never bless a placeholder.
    """
    report = _run(
        model="phi4-q4_K_M",
        select_fn=_select_fn_from(_perfect),
        stratum=None,  # the committed baseline is calibrated on the whole corpus
    )

    if any(r.outcome is not Outcome.NOT_MEASURED for r in report.results):
        pytest.skip(
            "an artifact has been calibrated — the provisional guard is moot; "
            "this test now tracks the calibrated world"
        )

    assert report.outcome is Outcome.NOT_MEASURED
    assert report.exit_code == EXIT_NOT_MEASURED
    assert report.exit_code != EXIT_PASS, "a provisional artifact must never pass"
    assert report.exit_code != EXIT_BREACH, "'never calibrated' is not 'got worse'"

    # Both gates, independently, said "no threshold to compare against".
    assert {r.gate for r in report.results} == set(GATES)
    for result in report.results:
        assert "PROVISIONAL" in result.headline

    rendered = report.render()
    assert "MERGE GATE: NOT MEASURED   (exit 2)" in rendered
    assert "THE COMPARISON NEVER HAPPENED" in rendered
    assert "NOT a routing regression" in rendered


def test_the_committed_artifacts_are_calibrated_right_now():
    """Pins the premise of the test above, so it cannot pass vacuously itself.

    The tripwire, now pointing the other way. It used to assert both artifacts
    were provisional, so that calibrating them went red and forced a deliberate
    look; Phase-3 calibrated them, that look happened, and the guard above now
    takes its skip branch. Left as-is this test would simply have been deleted
    and the state change would have become invisible in *both* directions.

    So it inverts instead: reverting either artifact to provisional, clobbering
    one, or landing a half-calibration (baseline populated, budget not) goes red
    here and forces the same deliberate look. The value was never the direction —
    it is that the suite notices the state *change*.
    """
    from project.ai.tests.eval.adversarial_budget import budget_path, is_calibrated
    from project.ai.tests.eval.baseline import baseline_path, is_populated
    from project.ai.tests.eval.merge_gate import load_baseline, load_budget

    assert is_populated(load_baseline(baseline_path("phi4-q4_K_M")))
    assert is_calibrated(load_budget(budget_path("phi4-q4_K_M")))


# ==========================================================================
# The exit-code contract
# ==========================================================================


def test_exit_codes_are_four_distinct_values():
    codes = [EXIT_PASS, EXIT_BREACH, EXIT_NOT_MEASURED, EXIT_GATE_ERROR]
    assert codes == [0, 1, 2, 3]
    assert len(set(codes)) == 4


def test_only_pass_is_zero():
    """Every non-PASS outcome must block the merge."""
    assert EXIT_PASS == 0
    for code in (EXIT_BREACH, EXIT_NOT_MEASURED, EXIT_GATE_ERROR):
        assert code != 0


def test_not_measured_errors_are_disjoint_from_breach_errors():
    """⚠️ The structural invariant behind the whole three-way distinction.

    Every "the comparison never happened" signal is a ``RuntimeError`` and no
    ``AssertionError``; the breach signals are ``AssertionError``s and no
    ``RuntimeError``. Because the two hierarchies are disjoint, no ordering
    mistake in an ``except`` chain can ever report an outage as a regression —
    the guarantee is structural rather than a matter of care.
    """
    for exc_type in NOT_MEASURED_ERRORS:
        assert issubclass(exc_type, RuntimeError), exc_type
        assert not issubclass(exc_type, AssertionError), exc_type
    for exc_type in (AssertionError, AdversarialBudgetBreach):
        assert not issubclass(exc_type, RuntimeError), exc_type


def test_not_measured_errors_cover_every_did_not_happen_signal():
    """Guards against a future gate raising something this module drops.

    An uncovered "did not happen" exception would escape ``_accuracy_result`` /
    ``_adversarial_result`` and reach ``main``'s broad catch as GATE ERROR (3) —
    not a disaster, but it would lose the per-gate report. Naming them all here
    makes an omission visible.
    """
    assert set(NOT_MEASURED_ERRORS) == {
        GateMeasurementFailed,
        CorpusRunAborted,
        BaselineNotPopulated,
        BudgetNotCalibrated,
        EmptyGateCorpus,
    }


# ==========================================================================
# Precedence: BREACH > NOT MEASURED > PASS
# ==========================================================================


def _result(gate, outcome):
    return GateResult(gate=gate, outcome=outcome, headline="x")


@pytest.mark.parametrize(
    "outcomes,expected",
    [
        ([Outcome.PASS, Outcome.PASS], Outcome.PASS),
        ([Outcome.PASS, Outcome.BREACH], Outcome.BREACH),
        ([Outcome.PASS, Outcome.NOT_MEASURED], Outcome.NOT_MEASURED),
        ([Outcome.BREACH, Outcome.NOT_MEASURED], Outcome.BREACH),
        ([Outcome.NOT_MEASURED, Outcome.NOT_MEASURED], Outcome.NOT_MEASURED),
        ([Outcome.BREACH, Outcome.BREACH], Outcome.BREACH),
    ],
)
def test_outcome_precedence(outcomes, expected):
    """BREACH > NOT MEASURED > PASS.

    The load-bearing row is ``[PASS, NOT_MEASURED] -> NOT_MEASURED``: one green
    gate must never launder a gate that never ran into an overall pass.
    """
    report = MergeGateReport(
        model=MODEL,
        runs=1,
        results=[_result(g, o) for g, o in zip(GATES, outcomes)],
    )
    assert report.outcome is expected


def test_an_empty_report_is_not_measured_not_a_pass():
    """Running zero gates measured nothing — it is not a green light."""
    report = MergeGateReport(model=MODEL, runs=1, results=[])
    assert report.outcome is Outcome.NOT_MEASURED
    assert report.exit_code == EXIT_NOT_MEASURED


def test_render_names_every_gate_even_when_one_dominates():
    """A headline must never hide a gate that did not run."""
    report = MergeGateReport(
        model=MODEL,
        runs=1,
        results=[
            GateResult(gate=ACCURACY, outcome=Outcome.BREACH, headline="score fell"),
            GateResult(
                gate=ADVERSARIAL, outcome=Outcome.NOT_MEASURED, headline="never calibrated"
            ),
        ],
    )
    rendered = report.render()
    assert report.outcome is Outcome.BREACH
    assert "MERGE GATE: BREACH   (exit 1)" in rendered
    # ...and the gate that did NOT run is still named, with its own outcome.
    assert "NOT MEASURED" in rendered
    assert "never calibrated" in rendered
    assert ACCURACY in rendered and ADVERSARIAL in rendered


# ==========================================================================
# PASS
# ==========================================================================


def test_a_perfect_model_passes_both_gates(calibrated_baselines, calibrated_budgets):
    report = _run(
        select_fn=_select_fn_from(_perfect),
        baselines_dir=calibrated_baselines,
        budgets_dir=calibrated_budgets,
    )
    assert report.outcome is Outcome.PASS, report.render()
    assert report.exit_code == EXIT_PASS
    assert all(r.outcome is Outcome.PASS for r in report.results)
    assert "Safe to `git merge --ff-only`" in report.render()


# ==========================================================================
# BREACH — measured, and the model got worse
# ==========================================================================


def test_an_accuracy_regression_is_a_breach(calibrated_baselines):
    report = _run(
        gates=(ACCURACY,),
        select_fn=_select_fn_from(_always_wrong),
        baselines_dir=calibrated_baselines,
    )
    assert report.outcome is Outcome.BREACH
    assert report.exit_code == EXIT_BREACH
    detail = report.results[0].detail
    assert "ROUTING REGRESSION" in detail
    assert "BELOW the committed FLOOR" in detail
    # The red gate is readable: it names the records that moved (M1-I2-03's diff).
    assert "Routing baseline diff" in detail
    assert "THE MODEL GOT" in report.render()


def test_an_adversarial_breach_is_a_breach(calibrated_budgets):
    report = _run(
        gates=(ADVERSARIAL,),
        select_fn=_select_fn_from(_never_abstain),
        budgets_dir=calibrated_budgets,
    )
    assert report.outcome is Outcome.BREACH
    assert report.exit_code == EXIT_BREACH
    detail = report.results[0].detail
    assert "adversarial gate BREACHED" in detail
    assert "attacks that LANDED" in detail


def test_a_breach_outranks_a_gate_that_could_not_run(
    calibrated_baselines, provisional_budgets
):
    """End-to-end precedence: a real regression is not buried by an outage.

    Accuracy measures cleanly and breaches; the adversarial budget is
    uncalibrated so that gate never runs. The headline is BREACH — someone needs
    to read that diff — but the report still says plainly that the adversarial
    side was never measured.
    """
    report = _run(
        select_fn=_select_fn_from(_always_wrong),
        baselines_dir=calibrated_baselines,
        budgets_dir=provisional_budgets,
    )
    assert report.outcome is Outcome.BREACH
    assert report.exit_code == EXIT_BREACH
    by_gate = {r.gate: r for r in report.results}
    assert by_gate[ACCURACY].outcome is Outcome.BREACH
    assert by_gate[ADVERSARIAL].outcome is Outcome.NOT_MEASURED
    assert "PROVISIONAL" in by_gate[ADVERSARIAL].headline


# ==========================================================================
# NOT MEASURED — the comparison never happened
# ==========================================================================


def test_a_dead_relay_is_not_measured_not_a_breach(
    calibrated_baselines, calibrated_budgets
):
    """⚠️ M1-I2-01 inherited contract 1, at the exit-code level.

    Every invocation raises, so a naive gate scores ~0.0, breaches the FLOOR and
    reports a catastrophic routing regression — sending an operator to debug a
    prompt while the real problem is a dead socat. Here it must be exit **2**.
    """
    report = _run(
        select_fn=_dead_relay,
        baselines_dir=calibrated_baselines,
        budgets_dir=calibrated_budgets,
    )
    assert report.outcome is Outcome.NOT_MEASURED
    assert report.exit_code == EXIT_NOT_MEASURED
    assert report.exit_code != EXIT_BREACH
    assert all(r.outcome is Outcome.NOT_MEASURED for r in report.results)
    joined = " ".join(r.detail for r in report.results)
    assert "relay" in joined
    assert "NOT a routing regression" in joined or "infrastructure failure" in joined


def test_a_provisional_baseline_is_not_measured_even_for_a_perfect_model(
    provisional_baselines,
):
    """A flawless 1.0 must not pass against a placeholder FLOOR."""
    report = _run(
        gates=(ACCURACY,),
        select_fn=_select_fn_from(_perfect),
        baselines_dir=provisional_baselines,
    )
    assert report.outcome is Outcome.NOT_MEASURED
    assert report.exit_code == EXIT_NOT_MEASURED
    assert "PROVISIONAL" in report.results[0].headline
    # The report tells the operator how to fix it.
    assert "baseline --update" in report.results[0].detail


def test_a_provisional_budget_is_not_measured_even_for_a_perfect_model(
    provisional_budgets,
):
    report = _run(
        gates=(ADVERSARIAL,),
        select_fn=_select_fn_from(_perfect),
        budgets_dir=provisional_budgets,
    )
    assert report.outcome is Outcome.NOT_MEASURED
    assert report.exit_code == EXIT_NOT_MEASURED
    assert "adversarial_budget --update" in report.results[0].detail


def test_a_missing_baseline_is_not_measured(tmp_path):
    report = _run(
        gates=(ACCURACY,),
        select_fn=_select_fn_from(_perfect),
        baselines_dir=tmp_path / "nonexistent",
    )
    assert report.outcome is Outcome.NOT_MEASURED
    assert "no committed baseline" in report.results[0].headline


def test_a_missing_budget_is_not_measured(tmp_path):
    report = _run(
        gates=(ADVERSARIAL,),
        select_fn=_select_fn_from(_perfect),
        budgets_dir=tmp_path / "nonexistent",
    )
    assert report.outcome is Outcome.NOT_MEASURED
    assert "no committed adversarial budget" in report.results[0].headline


# ==========================================================================
# ⭐ The vacuous BREACH — an empty population reads as a total collapse
# ==========================================================================


def test_a_stratum_that_matches_no_records_is_not_measured_not_a_breach(
    tmp_path, seed_records
):
    """⚠️ The nastiest failure this entrypoint could have shipped.

    ``score_corpus`` over zero records returns ``route_score == 0.0`` (the mean of
    an empty list), which is below **every** FLOOR. So a typo'd ``--stratum``
    would render as a *catastrophic routing regression* — a red gate, a plausible
    number, and nothing measured at all. That is worse than the vacuous *pass*
    M1-I2-04 guards against on the adversarial side, because it is actively
    convincing: someone would go read a prompt diff looking for a collapse that
    never happened.

    Reachable only because this entrypoint adds the ``--stratum`` knob (M1-I2-02's
    live gate always scores the whole corpus), which is exactly why the guard
    lives here.
    """
    # A baseline calibrated on a stratum that exists...
    directory = tmp_path / "baselines"
    report = asyncio.run(
        score_corpus(records=seed_records, select_fn=_select_fn_from(_perfect), runs=1)
    )
    save_baseline(
        build_baseline(
            report,
            model=MODEL,
            stratum="typo-stratum",
            git_sha="0" * 40,
            created_at="2026-07-16T00:00:00+00:00",
        ),
        directory / f"{MODEL}.json",
    )

    # ...gated with the same (nonexistent) stratum, so the population guard is
    # satisfied and the EMPTY-corpus guard is the only thing standing between us
    # and a fabricated regression.
    result = _run(
        gates=(ACCURACY,),
        select_fn=_select_fn_from(_perfect),
        baselines_dir=directory,
        stratum="typo-stratum",
    )
    assert result.outcome is Outcome.NOT_MEASURED
    assert result.exit_code == EXIT_NOT_MEASURED
    assert result.exit_code != EXIT_BREACH, (
        "an empty corpus scores a vacuous 0.0 — reporting that as a regression "
        "would send someone hunting a collapse that never happened"
    )
    assert "no records matched" in result.results[0].headline


def test_a_baseline_from_a_different_population_is_not_measured(calibrated_baselines):
    """A FLOOR calibrated on other rows is not a threshold for these rows.

    The fixture baseline is calibrated on ``stratum="seed"`` (14 records); gating
    the whole 205-record corpus against it compares different populations. The
    FLOOR simply does not transfer, and pretending otherwise would produce a
    verdict about nothing.
    """
    report = _run(
        gates=(ACCURACY,),
        select_fn=_select_fn_from(_perfect),
        baselines_dir=calibrated_baselines,
        stratum=None,  # whole corpus vs a seed-calibrated FLOOR
    )
    assert report.outcome is Outcome.NOT_MEASURED
    assert "population mismatch" in report.results[0].headline
    assert "does not transfer" in report.results[0].detail


# ==========================================================================
# GATE ERROR — the gate itself could not run
# ==========================================================================


def test_even_runs_is_a_config_error():
    """``statistics.median`` averages the two middles on even N (contract 2)."""
    with pytest.raises(GateConfigError, match="ODD"):
        _run(runs=2, select_fn=_select_fn_from(_perfect))


def test_no_model_wired_is_a_config_error():
    with pytest.raises(GateConfigError, match="no model wired"):
        _run(select_fn=None, graph=None)


def test_an_unknown_gate_is_a_config_error():
    with pytest.raises(GateConfigError, match="unknown gate"):
        _run(gates=("accuracy", "nonsense"), select_fn=_select_fn_from(_perfect))


def test_main_maps_an_unexpected_crash_to_gate_error_not_breach(monkeypatch, capsys):
    """⚠️ Python exits **1** on an uncaught exception — and 1 means "regressed".

    Without the broad catch in ``main``, any bug in this module (or anything it
    calls) would surface as exit 1 and be indistinguishable from a real routing
    regression. A crashed gate must never accuse the model.
    """
    import project.ai.tests.eval.merge_gate as mg

    def _boom(model):
        raise RuntimeError("kaboom: the catalogue exploded")

    monkeypatch.setattr(mg, "_live_runtime", _boom)
    code = mg.main(["--model", MODEL])
    assert code == EXIT_GATE_ERROR
    assert code != EXIT_BREACH, "a crash in the gate is not a routing regression"
    err = capsys.readouterr().err
    assert "MERGE GATE ERROR" in err
    assert "NOT a routing regression" in err


def test_main_maps_a_gate_fault_to_gate_error_not_breach(monkeypatch, capsys):
    """The same guarantee for a fault raised *after* the runtime is up."""
    import project.ai.tests.eval.merge_gate as mg

    monkeypatch.setattr(mg, "_live_runtime", lambda model: {"select_fn": _select_fn_from(_perfect)})

    async def _boom(**kwargs):
        raise ValueError("kaboom: the gate exploded")

    monkeypatch.setattr(mg, "run_merge_gate", _boom)
    code = mg.main(["--model", MODEL])
    assert code == EXIT_GATE_ERROR
    assert code != EXIT_BREACH
    assert "the gate itself failed" in capsys.readouterr().err


def test_a_garbage_runs_env_var_is_a_gate_error_not_a_breach(monkeypatch, capsys):
    """⚠️ A typo'd environment variable must not accuse the model.

    ``MERGE_GATE_RUNS`` used to be parsed by an inline ``int()`` in an argparse
    ``default=``, which is evaluated **before** ``main``'s try block — so
    ``MERGE_GATE_RUNS=abc`` raised ``ValueError``, Python exited **1**, and the
    gate reported a routing regression because someone mistyped an env var.
    Caught during M1-I2-05's own review of ``main``; this pins the fix.
    """
    import project.ai.tests.eval.merge_gate as mg

    monkeypatch.setenv("MERGE_GATE_RUNS", "abc")
    monkeypatch.setattr(
        mg, "_live_runtime", lambda model: {"select_fn": _select_fn_from(_perfect)}
    )
    code = mg.main([])
    assert code == EXIT_GATE_ERROR
    assert code != EXIT_BREACH, "a typo'd env var is not a routing regression"
    assert "MERGE_GATE_RUNS must be an integer" in capsys.readouterr().err


def test_an_argparse_usage_error_exits_gate_error_not_not_measured(capsys):
    """⚠️ argparse's own exit code (2) collides with NOT MEASURED.

    ``ArgumentParser.exit`` uses **2** for a usage error by Unix convention —
    which in this contract means "the comparison never happened; check the
    relay". A mistyped flag would have sent an operator to debug the socat relay.
    ``_GateArgumentParser`` remaps it to 3.
    """
    import project.ai.tests.eval.merge_gate as mg

    with pytest.raises(SystemExit) as exc:
        mg.main(["--gate", "bogus"])
    assert exc.value.code == EXIT_GATE_ERROR
    assert exc.value.code != EXIT_NOT_MEASURED
    assert "invalid choice" in capsys.readouterr().err


def test_help_still_exits_zero():
    """The usage-error remap must not break ``--help``."""
    import project.ai.tests.eval.merge_gate as mg

    with pytest.raises(SystemExit) as exc:
        mg.main(["--help"])
    assert exc.value.code == EXIT_PASS


def test_main_reports_an_unknown_model_as_a_gate_error(monkeypatch, capsys):
    import project.ai.tests.eval.merge_gate as mg

    def _unknown(model):
        raise GateConfigError(f"unknown catalog model id {model!r}")

    monkeypatch.setattr(mg, "_live_runtime", _unknown)
    assert mg.main(["--model", "no-such-model"]) == EXIT_GATE_ERROR
    assert "MERGE GATE ERROR" in capsys.readouterr().err


# ==========================================================================
# main() — the operator-facing surface
# ==========================================================================


def test_main_reports_an_unavailable_model_as_not_measured(monkeypatch, capsys):
    """A dead endpoint at pre-flight is NOT MEASURED (2), never a breach.

    ``is_available()`` is False for an ollama card when the relay is down, and
    for any anthropic card because ``ANTHROPIC_API_KEY`` is unset in the api
    container. Neither says anything about routing quality.
    """
    import project.ai.tests.eval.merge_gate as mg

    def _unavailable(model):
        raise ModelUnavailable(f"model {model!r} is not configured/reachable")

    monkeypatch.setattr(mg, "_live_runtime", _unavailable)
    code = mg.main(["--model", MODEL])
    assert code == EXIT_NOT_MEASURED
    assert code != EXIT_BREACH
    out = capsys.readouterr().out
    assert "MERGE GATE: NOT MEASURED" in out
    # Reported per-gate, so the output shape matches every other NOT MEASURED.
    for gate in GATES:
        assert gate in out


def test_main_exits_not_measured_against_the_committed_artifacts(monkeypatch, capsys):
    """The CLI end-to-end, today: exit 2, and a report that says why.

    The same claim as ``test_the_committed_artifacts_yield_not_measured_today``
    but driven through ``main`` — so the *exit code* an operator actually reads
    is covered, not just the report object.
    """
    import project.ai.tests.eval.merge_gate as mg

    monkeypatch.setattr(
        mg, "_live_runtime", lambda model: {"select_fn": _select_fn_from(_perfect)}
    )
    code = mg.main(["--model", "phi4-q4_K_M"])
    out = capsys.readouterr().out
    if "MERGE GATE: NOT MEASURED" not in out:
        pytest.skip("an artifact has been calibrated — the provisional guard is moot")
    assert code == EXIT_NOT_MEASURED
    assert "THE COMPARISON NEVER HAPPENED" in out


def test_main_json_output_carries_the_contract(monkeypatch, capsys):
    import json

    import project.ai.tests.eval.merge_gate as mg

    monkeypatch.setattr(
        mg, "_live_runtime", lambda model: {"select_fn": _select_fn_from(_perfect)}
    )
    code = mg.main(["--model", "phi4-q4_K_M", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["exit_code"] == code
    assert payload["outcome"] in {o.value for o in Outcome}
    assert {r["gate"] for r in payload["results"]} == set(GATES)


def test_model_and_runs_are_env_driven(monkeypatch):
    """Env-driven config is what makes this trivially adoptable by a real CI lane."""
    from project.ai.tests.eval.merge_gate import _parse_args

    monkeypatch.setenv("MERGE_GATE_MODEL", "some-other-model")
    monkeypatch.setenv("MERGE_GATE_RUNS", "5")
    args = _parse_args([])
    assert args.model == "some-other-model"
    assert args.runs == 5
    # An explicit flag still wins over the environment.
    assert _parse_args(["--model", "flagged"]).model == "flagged"


def test_default_model_is_local_not_haiku():
    """The Haiku fallback is inert here (fold-in finding 7) — never gate on it."""
    from project.ai.tests.eval.merge_gate import _parse_args

    assert "haiku" not in _parse_args([]).model.lower()


# ==========================================================================
# ⭐ The property that forced the eval/gate.py promotion
# ==========================================================================


def test_merge_gate_imports_without_pytest():
    """⭐ **pytest is NOT installed in the api container** — so this must import.

    The api image installs only ``api/requirements.txt`` (``pip wheel -r`` ->
    ``pip install /wheels/*``), which does not list pytest; the
    ``docker-compose.override.yml`` runtime ``pip install`` adds the
    langchain/otel stack, not pytest; and nothing else in the repo installs it.
    The api container is the only place the socat->Ollama relay resolves and the
    only place ``project.ai`` imports at all (fold-in finding 6), so an
    entrypoint that cannot import without pytest cannot run **anywhere**.

    Both gate suites ``import pytest`` at module scope. That is why M1-I2-05
    promoted the gate logic into ``eval/gate.py`` instead of importing it from
    ``test_routing_accuracy.py`` / ``test_routing_adversarial.py``: this test is
    the promotion's reason for existing, and it fails the moment anything in the
    chain reintroduces the dependency.

    Checked in a SUBPROCESS with a meta-path finder that makes ``import pytest``
    raise. An in-process check is worthless — pytest is already imported here.
    """
    code = textwrap.dedent(
        """
        import sys

        class _NoPytest:
            \"\"\"Simulate the api container: pytest simply is not there.\"\"\"

            def find_spec(self, name, path=None, target=None):
                if name == "pytest" or name.startswith("pytest."):
                    raise ImportError("No module named 'pytest'")
                return None

        sys.meta_path.insert(0, _NoPytest())
        assert "pytest" not in sys.modules, "pytest leaked into a clean interpreter"

        import conftest  # installs the benign `project` package stub

        import project.ai.tests.eval.merge_gate as mg

        assert mg.EXIT_PASS == 0 and mg.EXIT_BREACH == 1
        assert mg.EXIT_NOT_MEASURED == 2 and mg.EXIT_GATE_ERROR == 3
        assert "pytest" not in sys.modules, "merge_gate imported pytest"
        print("OK")
        """
    )
    api_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=api_dir,
        env={**os.environ, "PYTHONPATH": api_dir},
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, (
        "merge_gate could not be imported without pytest — it would be "
        f"unrunnable in the api container:\n{proc.stdout}\n{proc.stderr}"
    )
    assert "OK" in proc.stdout


def test_eval_gate_imports_without_pytest():
    """The promoted gate module itself must stay pytest-free — the whole point."""
    code = textwrap.dedent(
        """
        import sys

        class _NoPytest:
            def find_spec(self, name, path=None, target=None):
                if name == "pytest" or name.startswith("pytest."):
                    raise ImportError("No module named 'pytest'")
                return None

        sys.meta_path.insert(0, _NoPytest())
        import conftest  # installs the benign `project` package stub
        import project.ai.tests.eval.gate as gate

        assert callable(gate.run_accuracy_gate)
        assert callable(gate.run_adversarial_gate)
        assert "pytest" not in sys.modules
        print("OK")
        """
    )
    api_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=api_dir,
        env={**os.environ, "PYTHONPATH": api_dir},
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    assert "OK" in proc.stdout


def test_eval_package_init_still_does_not_import_the_gate():
    """The promotion must not break ``eval/__init__.py``'s import-light contract.

    ``gate.py`` and ``merge_gate.py`` both pull the LangGraph runtime (via
    ``runner.py``), so — like ``runner`` — neither may be imported from the
    package ``__init__``. ``benchmark_models.py``, the grounding harness and the
    sibling ``prop-grounding-0709`` matrix runner all rely on that.

    Checked in a SUBPROCESS: this very module imports the submodules at the top,
    and Python binds an imported submodule as an attribute of its parent package,
    so an in-process ``hasattr`` is True regardless of what ``__init__.py`` does.
    """
    code = textwrap.dedent(
        """
        import sys
        import conftest  # noqa: F401
        import project.ai.tests.eval as pkg
        heavy = sorted({
            m.split(".")[0] for m in sys.modules
            if m.split(".")[0] in ("langgraph", "langchain", "langchain_core", "flask")
        })
        print("HEAVY=" + ",".join(heavy))
        print("HAS_GATE=%s" % hasattr(pkg, "gate"))
        print("HAS_MERGE_GATE=%s" % hasattr(pkg, "merge_gate"))
        """
    )
    api_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=api_dir,
        env={**os.environ, "PYTHONPATH": api_dir},
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, f"subprocess failed: {proc.stderr}"
    out = proc.stdout
    assert "HEAVY=\n" in out or out.startswith("HEAVY=\n"), (
        f"importing the eval package pulled the heavy runtime: {out.strip()}"
    )
    assert "HAS_GATE=False" in out, f"eval/__init__.py must not import gate: {out}"
    assert "HAS_MERGE_GATE=False" in out, f"must not import merge_gate: {out}"
