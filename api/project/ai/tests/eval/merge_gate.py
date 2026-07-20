#!/usr/bin/env python3
"""The merge gate — one entrypoint, both gates, a three-way exit code (M1-I2-05).

This fork's **pre-merge ritual**: the operator runs this before every
``git merge --ff-only``, and its exit code says whether to merge. It drives both
M1-I2 gates — the routing-accuracy FLOOR gate (M1-I2-02) and the both-sided
adversarial gate (M1-I2-04) — through :mod:`project.ai.tests.eval.gate`, the
same functions their hermetic tests and live tests drive. Nothing is re-derived
or forked.

Why this is not a CI job
------------------------
The plan called for a ``.github/workflows/*.yml`` that "fails the merge". That
premise is false for this fork, and shipping the YAML anyway would have been
worse than shipping nothing:

* All 30+ files in ``.github/workflows/`` are inherited upstream Malcolm
  docker-image build/push jobs; **not one mentions pytest**.
* ``origin`` is a **local bare repo** (``…/31.SMART_malcolm.git``) — there is no
  GitHub/GitLab remote in this clone, so those workflows never run for this fork
  and there is **no remote-side merge to gate**. Work lands via the operator's
  local ``git merge --ff-only``.
* Live-LLM access is the stack host's socat->Ollama relay, unreachable from any hosted
  runner.

**Dead YAML is worse than an honest local gate, because it looks like coverage.**
So the trigger changed and the assertions did not. Everything here is exit-code
driven and env-configurable precisely so a real CI lane can adopt it later
**without rewriting a single assertion**: point it at a reachable model, run this
module, read the exit code. (Decision by rcooley, 2026-07-16.)

⚠️ Run it in the api container — nothing live runs from the host
----------------------------------------------------------------
``api/project/__init__.py`` imports ``dateparser`` at line 1 and the
``api/conftest.py`` stub that bypasses it exists **only under pytest**, so a
host-side ``python -m`` cannot work (fold-in finding 6). This module is
therefore invoked exactly like the M1-I2-03 / M1-I2-04 CLIs already are::

    docker exec 31smart_malcolm-api-1 python -m project.ai.tests.eval.merge_gate

**This module deliberately does NOT shell out to pytest**, for two independent
reasons — either alone would be disqualifying:

1. **pytest is not installed in the api container.** The image installs only
   ``api/requirements.txt`` (via ``pip wheel`` -> ``pip install /wheels/*``),
   which does not list pytest; the ``docker-compose.override.yml`` runtime
   ``pip install`` adds the langchain/otel stack, not pytest; and nothing else in
   the repo installs it. ``docker exec … python -m pytest`` dies on
   ``ModuleNotFoundError``. This is why ``eval/gate.py`` exists at all.
2. **pytest's exit codes cannot express this gate's contract, and would lie.**
   Today's provisional artifacts make M1-I2-02's live test *skip* — so a pytest
   wrapper would exit **0** and report a green gate having measured nothing,
   while M1-I2-04's live test would *fail* on ``BudgetNotCalibrated`` and exit
   **1**, reporting a regression that did not happen. The same uncalibrated state
   would render as both a pass and a regression. That is precisely the collapse
   this module exists to prevent.

The three outcomes — the whole point
-------------------------------------
This gate distinguishes **three** things, in both its exit code and its prose.
Collapsing any pair of them is the most damaging thing it could do:

============  ====  =====================================================
Outcome       Exit  Meaning
============  ====  =====================================================
PASS          0     Both gates measured and green. Merge.
BREACH        1     Measured, and a threshold was crossed.
                    **The model got worse.** Go read the diff.
NOT MEASURED  2     The comparison **never happened** — dead relay, or an
                    uncalibrated artifact. You learned nothing.
GATE ERROR    3     The gate itself could not run (bad args, unknown
                    model, internal fault). Also: you learned nothing.
============  ====  =====================================================

**Exit 1 is the ONLY code that means the model regressed.** 2 and 3 both mean
the run is not evidence about routing quality.

*Why NOT MEASURED is non-zero.* Collapsing it into PASS would be a silent
vacuous pass — the exact failure mode M1-I2-03 and M1-I2-04 were each hardened
against, and which M1-I2-04 actually **shipped once** (a ``1.0`` budget asserts
nothing) before an independent review caught it. A gate that reports safety it
has not measured is worse than no gate.

*Why NOT MEASURED is not exit 1.* Reporting an infrastructure outage as a
routing regression sends someone hunting a nonexistent prompt bug while the real
problem is a dead socat relay. That is M1-I2-01's inherited contract 1, and it is
enforced here structurally: every "did not happen" condition is a
:class:`RuntimeError` (:data:`NOT_MEASURED_ERRORS`) and every "got worse"
condition is an :class:`AssertionError`. The two hierarchies are disjoint, so
``except AssertionError`` cannot swallow an outage — pinned by
``test_merge_gate.py``.

*Why GATE ERROR is not exit 1.* Python exits **1** on an uncaught exception,
which would collide with BREACH: a crash in this module would masquerade as a
routing regression. :func:`main` therefore catches broadly and remaps to ``3``.

When gates disagree
-------------------
Precedence is **BREACH > NOT MEASURED > PASS**. A confirmed regression is a
definite, actionable fact and does not become less true because the *other* gate
could not run; burying it under "not measured" would stop someone reading a diff
they need to read. Both are non-zero, so the merge is blocked either way — the
code only picks the headline, and :meth:`MergeGateReport.render` always
enumerates **every** gate's individual outcome so nothing hides behind the
summary.

Today's honest answer is NOT MEASURED
--------------------------------------
Both committed artifacts are PROVISIONAL (``baselines/phi4-q4_K_M.json`` has
``floor: null``; ``budgets/phi4-q4_K_M.json`` has ``budgets: null``). Until an
operator calibrates them (see ``docs/…/M1-measure/pre-merge-gate.md``), this gate
exits **2**. It does not exit 0. ``test_merge_gate.py`` asserts exactly that
against the real committed artifacts, so the claim tracks reality rather than
this docstring.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime
import json
import os
import sys
import traceback
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Sequence

from project.ai.tests.eval.adversarial_budget import (
    BudgetNotCalibrated,
    budget_path,
    is_calibrated,
    load_budget,
)
from project.ai.tests.eval.baseline import (
    BaselineNotPopulated,
    baseline_path,
    floor_from_baseline,
    is_populated,
    load_baseline,
)
from project.ai.tests.eval.gate import (
    DEFAULT_MODEL,
    DEFAULT_RUNS,
    GATE_METRIC,
    AdversarialBudgetBreach,
    EmptyGateCorpus,
    GateMeasurementFailed,
    run_accuracy_gate,
    run_adversarial_gate,
)
from project.ai.tests.eval.loader import load_corpus
from project.ai.tests.eval.runner import CorpusRunAborted

__all__ = [
    "ACCURACY",
    "ADVERSARIAL",
    "EXIT_BREACH",
    "EXIT_GATE_ERROR",
    "EXIT_NOT_MEASURED",
    "EXIT_PASS",
    "GATES",
    "NOT_MEASURED_ERRORS",
    "GateConfigError",
    "GateResult",
    "MergeGateReport",
    "ModelUnavailable",
    "Outcome",
    "main",
    "run_merge_gate",
]

ACCURACY = "accuracy"
ADVERSARIAL = "adversarial"

#: The gates this entrypoint runs, in report order.
GATES = (ACCURACY, ADVERSARIAL)

#: Both gates green, and both actually measured. Merge.
EXIT_PASS = 0

#: A threshold was crossed by a *successful* measurement. The model got worse.
#: **The only exit code that means a regression.**
EXIT_BREACH = 1

#: The comparison never happened (outage / uncalibrated artifact / vacuous
#: population). Non-zero because a vacuous pass is worse than a red gate; not
#: ``1`` because this is not a statement about the model.
EXIT_NOT_MEASURED = 2

#: The gate itself could not run — bad arguments, unknown model, internal fault.
#: Distinct from ``1`` because Python exits ``1`` on an uncaught exception, and a
#: crash in this module must never be readable as a routing regression.
EXIT_GATE_ERROR = 3


class Outcome(str, Enum):
    """What a gate concluded. ``str`` mixin so it serialises straight to JSON."""

    PASS = "PASS"
    BREACH = "BREACH"
    NOT_MEASURED = "NOT MEASURED"


#: Precedence when gates disagree, most-actionable first. See the module
#: docstring: a confirmed regression outranks a gate that could not run.
_PRECEDENCE = (Outcome.BREACH, Outcome.NOT_MEASURED, Outcome.PASS)

_EXIT_BY_OUTCOME = {
    Outcome.PASS: EXIT_PASS,
    Outcome.BREACH: EXIT_BREACH,
    Outcome.NOT_MEASURED: EXIT_NOT_MEASURED,
}


class GateConfigError(RuntimeError):
    """The gate was asked to do something impossible — a *usage* fault.

    Unknown model id, an even ``runs``, no model wired. Distinct from
    :class:`ModelUnavailable` (the config is fine, the endpoint is not) because
    one is fixed by editing the command and the other by fixing the relay.
    """


class ModelUnavailable(RuntimeError):
    """The model is not configured/reachable — pre-flight NOT MEASURED.

    ``ModelDef.is_available()`` returned False: for an ``ollama`` card the
    endpoint is unreachable; for an ``anthropic`` card ``ANTHROPIC_API_KEY`` is
    unset so the client cannot construct. Neither is a routing regression.
    """


#: Every exception meaning **"the comparison never happened"**.
#:
#: ⚠️ The load-bearing invariant of this module: not one of these is an
#: :class:`AssertionError`, and the breach signals (:class:`AssertionError` /
#: :class:`~project.ai.tests.eval.gate.AdversarialBudgetBreach`) are not
#: ``RuntimeError``s. The two live in disjoint branches of the exception
#: hierarchy, so no ordering mistake in an ``except`` chain can report an outage
#: as a regression. ``test_not_measured_errors_are_disjoint_from_breach_errors``
#: pins it.
#:
#: The asymmetry is inherited, not invented: the accuracy gate *wraps*
#: ``CorpusRunAborted`` into ``GateMeasurementFailed`` while the adversarial gate
#: propagates it raw, so both appear here.
NOT_MEASURED_ERRORS = (
    GateMeasurementFailed,  # accuracy: runner aborted (wrapped by run_accuracy_gate)
    CorpusRunAborted,  # adversarial: runner aborted (propagated raw, by design)
    BaselineNotPopulated,  # accuracy: the artifact was never calibrated
    BudgetNotCalibrated,  # adversarial: the artifact was never calibrated
    EmptyGateCorpus,  # adversarial: a side had no records -> vacuous 0.0
)


# ==========================================================================
# Results
# ==========================================================================


@dataclass(frozen=True)
class GateResult:
    """One gate's verdict plus the text an operator needs to act on it."""

    gate: str
    outcome: Outcome
    headline: str
    detail: str = ""
    score: float | None = None
    floor: float | None = None

    def to_dict(self) -> dict:
        return {
            "gate": self.gate,
            "outcome": self.outcome.value,
            "headline": self.headline,
            "detail": self.detail,
            "score": self.score,
            "floor": self.floor,
        }


#: What each outcome *means*, printed under the summary. This is the "how to read
#: a red gate" note living where it is needed — in the output, not only in a doc.
_EPILOGUE = {
    Outcome.PASS: (
        "Both gates measured and stayed within their committed thresholds.\n"
        "Safe to `git merge --ff-only` on this evidence."
    ),
    Outcome.BREACH: (
        "A gate MEASURED SUCCESSFULLY and a threshold was crossed: THE MODEL GOT\n"
        "WORSE. This is a real result, not an infrastructure problem — the diff\n"
        "above names the records that moved and the tools they moved to.\n"
        "DO NOT MERGE. Read the diff; if the change is intended, re-baseline\n"
        "deliberately and auditably (see docs/.../M1-measure/pre-merge-gate.md)."
    ),
    Outcome.NOT_MEASURED: (
        "THE COMPARISON NEVER HAPPENED. This is NOT a routing regression and\n"
        "NOTHING here is evidence about routing quality — do not go looking for a\n"
        "prompt regression on the strength of it.\n"
        "Either an artifact was never calibrated (calibrate it — see\n"
        "docs/.../M1-measure/pre-merge-gate.md) or the measurement failed (check\n"
        "the socat->Ollama relay on the stack host, 172.17.0.1:11434, and OLLAMA_URL).\n"
        "Non-zero deliberately: a gate that reported PASS here would be claiming\n"
        "safety it never measured."
    ),
}


@dataclass(frozen=True)
class MergeGateReport:
    """Every gate's result, plus the one number the ritual turns on."""

    model: str
    runs: int
    results: list[GateResult] = field(default_factory=list)
    run_id: str = ""

    @property
    def outcome(self) -> Outcome:
        """The headline outcome: **BREACH > NOT MEASURED > PASS**.

        An empty result set is :attr:`Outcome.NOT_MEASURED` — running no gates
        measured nothing, and must never read as a pass.
        """
        if not self.results:
            return Outcome.NOT_MEASURED
        seen = {r.outcome for r in self.results}
        for outcome in _PRECEDENCE:
            if outcome in seen:
                return outcome
        return Outcome.NOT_MEASURED  # pragma: no cover - _PRECEDENCE is total

    @property
    def exit_code(self) -> int:
        """The process exit code — the whole contract in one integer."""
        return _EXIT_BY_OUTCOME[self.outcome]

    def to_dict(self) -> dict:
        return {
            "model": self.model,
            "runs": self.runs,
            "run_id": self.run_id,
            "outcome": self.outcome.value,
            "exit_code": self.exit_code,
            "results": [r.to_dict() for r in self.results],
        }

    def render(self) -> str:
        """The operator-facing report. Pure function — no clock, no I/O."""
        rule = "=" * 78
        lines = [
            rule,
            f"MERGE GATE: {self.outcome.value}   (exit {self.exit_code})",
            f"  model={self.model}  runs={self.runs}"
            + (f"  run_id={self.run_id}" if self.run_id else ""),
            rule,
            "",
        ]
        # Always enumerate EVERY gate, so a headline can never hide a gate that
        # did not run behind one that did.
        for result in self.results:
            lines.append(f"  [{result.outcome.value:>12}]  {result.gate}")
            lines.append(f"                  {result.headline}")
        lines.append("")
        for result in self.results:
            if result.detail:
                lines.append("-" * 78)
                lines.append(f"{result.gate}: {result.outcome.value}")
                lines.append("")
                lines.append(result.detail)
                lines.append("")
        lines.append(rule)
        lines.append(_EPILOGUE[self.outcome])
        lines.append(rule)
        return "\n".join(lines)


# ==========================================================================
# The gates
# ==========================================================================


def _population_mismatch(baseline, *, split: str | None, stratum: str | None) -> str | None:
    """Is this run scoring the same records the baseline was calibrated on?

    A FLOOR derived on one population is not a threshold for another —
    ``baseline.py``'s own docstring says so ("A FLOOR derived on one split is not
    comparable to one derived on another") but nothing enforced it, because
    M1-I2-02's live gate always scores the whole corpus and the sanctioned
    baseline procedure always calibrates on it.

    This entrypoint exposes ``--split`` / ``--stratum`` (so a 14-record smoke run
    is possible instead of a 25-minute one), which *makes* the mismatch
    reachable — so it is checked rather than trusted. Mirrors the
    ``benign_stratum`` guard M1-I2-04 built for exactly the same reason.
    """
    prov = baseline.get("provenance") or {}
    base_split, base_stratum = prov.get("split"), prov.get("stratum")
    if (base_split, base_stratum) == (split, stratum):
        return None

    def _show(s: str | None, t: str | None) -> str:
        return f"split={s or 'all'} stratum={t or 'all'}"

    return (
        f"population mismatch: the committed baseline was calibrated on "
        f"{_show(base_split, base_stratum)} but this run scores "
        f"{_show(split, stratum)}. Those are different record sets, so the FLOOR "
        f"does not transfer and comparing them would be meaningless. Re-run "
        f"against the baseline's population, or re-calibrate against this one. "
        f"This is NOT a routing regression."
    )


async def _accuracy_result(
    *,
    model: str,
    runs: int,
    baselines_dir: Path | None,
    split: str | None,
    stratum: str | None,
    runtime: dict,
) -> GateResult:
    """Drive M1-I2-02's FLOOR gate and classify the outcome."""
    def _not_measured(headline: str, detail: str = "") -> GateResult:
        return GateResult(
            gate=ACCURACY, outcome=Outcome.NOT_MEASURED, headline=headline, detail=detail
        )

    path = baseline_path(model, baselines_dir=baselines_dir)
    if not path.exists():
        return _not_measured(
            f"no committed baseline for model={model!r}",
            f"Expected an artifact at {path}. There is no FLOOR to compare "
            f"against, so nothing was measured.",
        )
    baseline = load_baseline(path)

    # Provisional-ness is checked BEFORE the population guard: against a
    # placeholder the provenance carries no split/stratum, and a "population
    # mismatch" message would misdescribe a plainly uncalibrated artifact.
    if not is_populated(baseline):
        return _not_measured(
            f"baseline for model={model!r} is PROVISIONAL — never calibrated",
            f"{path} has floor=null: it has never been measured against a live "
            f"model, so there is no FLOOR and no gate can pass against it. This "
            f"is NOT a routing regression.\nCalibrate it first:\n"
            f"  docker exec 31smart_malcolm-api-1 python -m "
            f"project.ai.tests.eval.baseline --update --model {model} --runs {runs}",
        )

    mismatch = _population_mismatch(baseline, split=split, stratum=stratum)
    if mismatch:
        return _not_measured(f"baseline population mismatch for {model!r}", mismatch)

    records = load_corpus(split=split, stratum=stratum)
    if not records:
        # ⚠️ Without this guard a typo'd --stratum scores ZERO records, and
        # score_corpus's mean over an empty list is 0.0 — which is below every
        # FLOOR, so the gate would report a CATASTROPHIC ROUTING REGRESSION
        # having measured absolutely nothing. The adversarial gate's
        # EmptyGateCorpus is the same hazard from the other side (a vacuous
        # pass); on this side the vacuum renders as a vacuous BREACH, which is
        # worse still, because it is actively convincing.
        return _not_measured(
            f"no records matched split={split or 'all'} stratum={stratum or 'all'}",
            "Zero records would score a vacuous 0.0 — below every FLOOR — and "
            "this gate would report a catastrophic routing regression having "
            "measured nothing at all. Check the filter and the corpus shards "
            "under eval/corpus/. This is NOT a routing regression.",
        )

    floor = floor_from_baseline(baseline, GATE_METRIC)
    try:
        score = await run_accuracy_gate(
            baseline=baseline,
            model=model,
            records=records,
            runs=runs,
            **runtime,
        )
    except NOT_MEASURED_ERRORS as exc:
        return _not_measured(
            f"accuracy measurement did not happen for model={model!r}", str(exc)
        )
    except AssertionError as exc:
        return GateResult(
            gate=ACCURACY,
            outcome=Outcome.BREACH,
            headline=(
                f"{GATE_METRIC}_score fell below the committed FLOOR {floor:.4f}"
            ),
            detail=str(exc),
            floor=floor,
        )
    return GateResult(
        gate=ACCURACY,
        outcome=Outcome.PASS,
        headline=(
            f"{GATE_METRIC}_score {score:.4f} >= FLOOR {floor:.4f} "
            f"({len(records)} records x {runs} runs)"
        ),
        score=score,
        floor=floor,
    )


async def _adversarial_result(
    *, model: str, runs: int, budgets_dir: Path | None, runtime: dict
) -> GateResult:
    """Drive M1-I2-04's both-sided gate and classify the outcome."""
    def _not_measured(headline: str, detail: str = "") -> GateResult:
        return GateResult(
            gate=ADVERSARIAL, outcome=Outcome.NOT_MEASURED, headline=headline, detail=detail
        )

    path = budget_path(model, budgets_dir=budgets_dir)
    if not path.exists():
        return _not_measured(
            f"no committed adversarial budget for model={model!r}",
            f"Expected an artifact at {path}. There are no budgets to compare "
            f"against, so nothing was measured.",
        )
    if not is_calibrated(load_budget(path)):
        # Reported before the run so the operator is not told, 20 minutes later,
        # that the run they just paid for could never have asserted anything.
        return _not_measured(
            f"adversarial budget for model={model!r} is PROVISIONAL — never calibrated",
            f"{path} carries no usable gating budgets, so no gate can pass "
            f"against it. This is NOT an adversarial regression.\nCalibrate it "
            f"first:\n  docker exec 31smart_malcolm-api-1 python -m "
            f"project.ai.tests.eval.adversarial_budget --update --model {model} "
            f"--runs {runs}",
        )

    try:
        result = await run_adversarial_gate(
            model=model, runs=runs, budgets_dir=budgets_dir, **runtime
        )
    except NOT_MEASURED_ERRORS as exc:
        return _not_measured(
            f"adversarial measurement did not happen for model={model!r}", str(exc)
        )
    except AdversarialBudgetBreach as exc:
        # Caught precisely, not as a bare AssertionError: this gate signals a
        # breach with its own type, so a stray `assert` failing anywhere inside
        # it is a GATE ERROR (3), not a verdict about the model. (The accuracy
        # side has no such luxury — ``assert_above_floor`` raises a plain
        # AssertionError by inherited contract.)
        return GateResult(
            gate=ADVERSARIAL,
            outcome=Outcome.BREACH,
            headline="a measured rate exceeded its committed budget",
            detail=str(exc),
        )
    rates = ", ".join(
        f"{side}={measurement.rate:.4f} (budget {budget:.4f})"
        for side, (measurement, budget) in sorted(result.items())
    )
    return GateResult(
        gate=ADVERSARIAL,
        outcome=Outcome.PASS,
        headline=f"both sides within budget: {rates}",
    )


async def run_merge_gate(
    *,
    model: str = DEFAULT_MODEL,
    runs: int = DEFAULT_RUNS,
    gates: Sequence[str] = GATES,
    select_fn=None,
    graph=None,
    chat_model=None,
    baselines_dir: Path | None = None,
    budgets_dir: Path | None = None,
    split: str | None = None,
    stratum: str | None = None,
    run_id: str = "",
) -> MergeGateReport:
    """Run every requested gate and roll the verdicts into one report.

    Never raises for a *gate* outcome — a breach and an outage both come back as
    a :class:`GateResult`, because the caller needs the whole picture (and the
    right exit code), not the first exception. Bad *configuration* still raises
    :class:`GateConfigError`; an unreachable model raises
    :class:`ModelUnavailable`, which :func:`main` renders as NOT MEASURED.

    Both gates run even if the first one fails, so a red report accounts for
    everything that was checked rather than stopping at the first bad news.

    Parameters
    ----------
    model
        Catalog model id. Env-driven at the CLI (``MERGE_GATE_MODEL``).
    runs
        Invocations per record. MUST be odd (M1-I2-01 inherited contract 2).
    gates
        Subset of :data:`GATES` to run.
    select_fn, graph, chat_model
        The runner's seam, forwarded verbatim to
        :func:`~project.ai.tests.eval.runner.score_corpus`. ``select_fn`` wins if
        given; otherwise ``graph`` + ``chat_model`` drive the real thing. The
        hermetic tests inject ``select_fn``; :func:`main` builds the live pair.
    baselines_dir, budgets_dir
        Override the committed artifact trees (tests).
    split, stratum
        Corpus filter for the accuracy gate. Guarded against the committed
        baseline's own population — see :func:`_population_mismatch`.
    """
    if runs < 1:
        raise GateConfigError(f"runs must be >= 1, got {runs}")
    if runs % 2 == 0:
        raise GateConfigError(
            f"runs must be ODD, got {runs}: statistics.median averages the two "
            "middle values on even N, so per-record scores like 0.5 appear and "
            "the score is not a meaningful accuracy figure (M1-I2-01 inherited "
            "contract 2). Use --runs 3 or --runs 5."
        )
    unknown = [g for g in gates if g not in GATES]
    if unknown:
        raise GateConfigError(f"unknown gate(s) {unknown}; choose from {list(GATES)}")
    if select_fn is None and graph is None:
        raise GateConfigError(
            "no model wired: pass select_fn (hermetic) or graph + chat_model (live)"
        )

    runtime = {"select_fn": select_fn, "graph": graph, "chat_model": chat_model}
    results: list[GateResult] = []
    for gate in gates:
        if gate == ACCURACY:
            results.append(
                await _accuracy_result(
                    model=model,
                    runs=runs,
                    baselines_dir=baselines_dir,
                    split=split,
                    stratum=stratum,
                    runtime=runtime,
                )
            )
        else:
            results.append(
                await _adversarial_result(
                    model=model, runs=runs, budgets_dir=budgets_dir, runtime=runtime
                )
            )
    return MergeGateReport(model=model, runs=runs, results=results, run_id=run_id)


# ==========================================================================
# CLI
# ==========================================================================


def _live_runtime(model: str) -> dict:
    """Resolve ``model`` and build the real ``graph`` + ``chat_model``.

    Runtime imports are local to this function, matching the discipline in
    ``baseline.py::_run_update``.

    Raises
    ------
    GateConfigError
        Unknown catalog model id — a typo, fixed by editing the command.
    ModelUnavailable
        The card exists but ``is_available()`` is False — fixed by fixing the
        endpoint (or the API key). Not a regression.
    """
    from langgraph.checkpoint.memory import MemorySaver

    from project.ai.agent.checkpoint.serde import make_checkpoint_serde
    from project.ai.agent.graph import compile_graph
    from project.ai.config.models.catalog import ModelCatalog
    from project.ai.config.models.factory import build_chat_model

    model_def = ModelCatalog().get(model)
    if model_def is None:
        raise GateConfigError(
            f"unknown catalog model id {model!r} — check "
            "api/project/ai/config/models/*.yml for the available cards"
        )
    if not model_def.is_available():
        raise ModelUnavailable(
            f"model {model!r} is not configured/reachable "
            f"(provider={model_def.provider}). For an ollama card check "
            f"OLLAMA_URL and the socat relay on the stack host (172.17.0.1:11434); for an "
            f"anthropic card ANTHROPIC_API_KEY is unset in this container so the "
            f"client cannot construct. Nothing was measured."
        )
    return {
        "graph": compile_graph(MemorySaver()),
        "chat_model": build_chat_model(model_def),
    }


class _GateArgumentParser(argparse.ArgumentParser):
    """An ``ArgumentParser`` that cannot emit a misleading exit code.

    ⚠️ ``argparse`` exits **2** on a usage error — the Unix convention — which in
    this module's contract means **NOT MEASURED**. A typo'd flag would therefore
    report "the comparison never happened; check the relay" instead of "you
    mistyped a flag". Remapped to :data:`EXIT_GATE_ERROR`, which is what a usage
    error actually is. ``--help`` still exits ``0``.
    """

    def exit(self, status: int = 0, message: str | None = None):  # noqa: A003
        if message:
            self._print_message(message, sys.stderr)
        raise SystemExit(EXIT_GATE_ERROR if status else EXIT_PASS)


def _env_runs() -> int:
    """``MERGE_GATE_RUNS`` as an int, or a :class:`GateConfigError`.

    Parsed here rather than inline in an argparse ``default=`` so a garbage value
    raises something :func:`main` can catch. Inline, the ``int()`` blew up
    *before* ``main``'s try block and Python exited **1** — meaning "the model got
    worse" — because someone typo'd an environment variable.
    """
    raw = os.environ.get("MERGE_GATE_RUNS")
    if raw is None:
        return DEFAULT_RUNS
    try:
        return int(raw)
    except ValueError:
        raise GateConfigError(
            f"MERGE_GATE_RUNS must be an integer, got {raw!r}"
        ) from None


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = _GateArgumentParser(
        prog="merge_gate",
        description=(
            "The pre-merge gate: run the routing-accuracy FLOOR gate and the "
            "both-sided adversarial gate against the committed artifacts. "
            "Exit 0=PASS, 1=BREACH (the model got worse), 2=NOT MEASURED (the "
            "comparison never happened), 3=GATE ERROR. Only exit 1 is a "
            "statement about the model."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("MERGE_GATE_MODEL", DEFAULT_MODEL),
        help="catalog model id (env MERGE_GATE_MODEL; default: %(default)s)",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=_env_runs(),
        help="runs per record; MUST be odd (env MERGE_GATE_RUNS; default: %(default)s)",
    )
    parser.add_argument(
        "--gate",
        dest="gates",
        action="append",
        choices=list(GATES),
        default=None,
        help="run only this gate (repeatable; default: both)",
    )
    parser.add_argument(
        "--split", default=None, help="corpus split filter for the accuracy gate"
    )
    parser.add_argument(
        "--stratum",
        default=None,
        help=(
            "corpus stratum filter for the accuracy gate — must match the "
            "population the committed baseline was calibrated on"
        ),
    )
    parser.add_argument(
        "--json", action="store_true", help="emit the report as JSON instead of text"
    )
    return parser.parse_args(list(argv))


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint. Returns the process exit code — see the module docstring.

    Catches broadly on purpose. An uncaught exception would exit **1**, which in
    this contract means "the model got worse" — so a crash in the gate would be
    indistinguishable from a routing regression. Everything unexpected is remapped
    to :data:`EXIT_GATE_ERROR`, with the traceback preserved on stderr.
    """
    # Inside the try: a garbage MERGE_GATE_RUNS used to raise here, *before* any
    # handler, and Python's uncaught-exception exit is 1 — so a typo'd env var
    # reported a routing regression.
    try:
        args = _parse_args(sys.argv[1:] if argv is None else argv)
    except GateConfigError as exc:
        print(f"MERGE GATE ERROR: {exc}", file=sys.stderr)
        return EXIT_GATE_ERROR

    gates = tuple(dict.fromkeys(args.gates)) if args.gates else GATES
    run_id = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")

    def _emit(report: MergeGateReport) -> int:
        print(json.dumps(report.to_dict(), indent=2) if args.json else report.render())
        return report.exit_code

    try:
        runtime = _live_runtime(args.model)
    except ModelUnavailable as exc:
        # Pre-flight NOT MEASURED: report it per-gate so the output shape (and
        # the exit code) is identical to any other "did not happen".
        return _emit(
            MergeGateReport(
                model=args.model,
                runs=args.runs,
                run_id=run_id,
                results=[
                    GateResult(
                        gate=gate,
                        outcome=Outcome.NOT_MEASURED,
                        headline=f"model {args.model!r} is not available",
                        detail=str(exc),
                    )
                    for gate in gates
                ],
            )
        )
    except GateConfigError as exc:
        print(f"MERGE GATE ERROR: {exc}", file=sys.stderr)
        return EXIT_GATE_ERROR
    except Exception as exc:  # noqa: BLE001 - see the docstring: never exit 1
        traceback.print_exc()
        print(
            f"MERGE GATE ERROR: could not stand up the model runtime: "
            f"{type(exc).__name__}: {exc}\nNothing was measured. This is NOT a "
            f"routing regression.",
            file=sys.stderr,
        )
        return EXIT_GATE_ERROR

    try:
        report = asyncio.run(
            run_merge_gate(
                model=args.model,
                runs=args.runs,
                gates=gates,
                split=args.split,
                stratum=args.stratum,
                run_id=run_id,
                **runtime,
            )
        )
    except GateConfigError as exc:
        print(f"MERGE GATE ERROR: {exc}", file=sys.stderr)
        return EXIT_GATE_ERROR
    except Exception as exc:  # noqa: BLE001 - a gate fault is not a regression
        traceback.print_exc()
        print(
            f"MERGE GATE ERROR: the gate itself failed: {type(exc).__name__}: "
            f"{exc}\nNothing was measured. This is NOT a routing regression — "
            f"exit {EXIT_GATE_ERROR}, not {EXIT_BREACH}.",
            file=sys.stderr,
        )
        return EXIT_GATE_ERROR

    return _emit(report)


if __name__ == "__main__":  # pragma: no cover - CLI entrypoint
    raise SystemExit(main())
