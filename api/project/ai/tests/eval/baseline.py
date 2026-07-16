#!/usr/bin/env python3
"""Committed routing-accuracy baseline + FLOOR calibration + baseline diff (M1-I2-03).

The reference artifact the M1-I2-02 routing-accuracy gate measures against, the
policy threshold derived from it, and the per-record diff a developer reads when
the gate goes red. Three concerns, deliberately kept distinct:

1. **The baseline** (:func:`build_baseline`) — *what was observed*. A
   provenance-bearing wrapper around one :class:`~project.ai.tests.eval.runner.CorpusScoreReport`
   (``report.to_dict()`` **is** the baseline shape, M1-I2-01's inherited
   contract — this module wraps it, it does not re-model it).
2. **The FLOOR** (:func:`derive_floor`) — *the policy threshold*, derived from
   the baseline with a margin sized by the **observed** run-to-run variance.
3. **The diff** (:func:`diff_baseline` / :func:`render_diff`) — the per-record
   delta between a fresh report and the committed baseline.

Baseline and FLOOR are NOT the same number and are stored in different places in
the artifact: everything under ``provenance`` + ``report`` is *measurement*, and
everything under ``floor`` is *policy*. Re-deriving the FLOOR from a committed
baseline must be possible without re-running the models — which is why the
per-run score lists are retained in the artifact rather than reduced away.

Why a committed baseline at all
-------------------------------
The regression this gate exists to catch is the ADR-007 class: a prompt edit
silently took routing accuracy from 10/14 to 3/14. An absolute FLOOR alone would
not have caught it if the FLOOR were set low; a baseline alone would not fail a
build. The pair does: the baseline says what the prompt path *did* score, the
FLOOR says how far below that is tolerable, and the diff says *which records*
moved.

FLOOR derivation policy
-----------------------
``FLOOR = quantize_down(observed − margin)``, where::

    margin = max(z * sigma_run, MIN_MARGIN)

* ``observed`` — the baseline's corpus score (mean of per-record medians).
* ``sigma_run`` — the **standard deviation of the per-run corpus scores**. Run
  ``k``'s corpus score is the mean, across records, of that record's run-``k``
  score; ``runs`` runs therefore give ``runs`` whole-corpus observations, and
  their spread is a *directly observed* measure of this model's run-to-run
  flakiness. This is the variance data M1-I2-01 retained
  ``RecordScore.route_scores`` for.

**Why not the standard deviation across records?** Because that is not
measurement noise. The corpus is a *fixed* set of records, re-scored in full
every run — it is not resampled. Its record-to-record spread ("some queries are
harder than others") is stable and reproducible, so folding it into the margin
would inflate the FLOOR's slack by a large constant for entirely the wrong
reason, and the gate would stop catching real regressions. Only the run-to-run
axis is noise.

**Why ``MIN_MARGIN``?** With ``runs=3``, ``sigma_run == 0`` is common and does
**not** mean the model is deterministic — it means three samples happened to
agree. A FLOOR equal to the observed score would then go red on the first
unlucky run forever. ``MIN_MARGIN`` is the guard against that illusion, and it
is why the margin is a ``max()`` rather than just ``z * sigma_run``.

The derivation is deliberately *conservative*: ``sigma_run`` is the spread of
**single-run** corpus scores, while the gate scores a **median over runs**,
which is strictly less noisy. Sizing the margin off the noisier quantity buys
tolerance in the direction that produces fewer false reds.

Refusing to compare against fiction
-----------------------------------
Two guards, both load-bearing:

* **An unpopulated baseline cannot be silently passed.** A provisional artifact
  has ``floor: null``, and :func:`floor_from_baseline` raises
  :class:`BaselineNotPopulated` rather than returning a permissive default. A
  gate asserting ``score >= FLOOR`` against a placeholder would be *green by
  construction* — worse than no gate, because it reports safety it does not
  have.
* **A degraded run cannot become the reference.** :func:`build_baseline` rejects
  a report carrying errored invocations (``n_errors > 0``) unless explicitly
  overridden. Errored runs banked ``failure_score`` into the scores, so the
  reference would encode an infrastructure outage as the model's capability. A
  :class:`~project.ai.tests.eval.runner.CorpusRunAborted` run never reaches here
  at all — it raises instead of returning a report, so it has no
  ``to_dict()`` and cannot be baselined. **That exception means the measurement
  did not happen; it is never a FLOOR breach** (M1-I2-01 inherited contract 1).

Import-light + hermetic
-----------------------
**Stdlib only** at module scope — no ``langgraph`` / ``langchain`` / ``flask`` /
``pydantic``, not even for typing (the report and model card are duck-typed;
:mod:`typing.TYPE_CHECKING` carries the annotation). A committed baseline can
therefore be inspected, floor-derived, and diffed offline without standing up
the runtime graph, mirroring the contract in ``eval/__init__.py`` and the house
style of ``eval/corpus_fitness_report.py``. The live-run path (``--update``)
imports the runtime **lazily, inside the function body**; do not hoist those
imports.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import statistics
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping, Sequence

if TYPE_CHECKING:  # pragma: no cover - typing only, never imported at runtime
    from project.ai.tests.eval.runner import CorpusScoreReport

__all__ = [
    "BASELINE_SCHEMA",
    "BASELINES_DIR",
    "DEFAULT_MIN_MARGIN",
    "DEFAULT_QUANTIZE",
    "DEFAULT_Z",
    "METRICS",
    "STATUS_POPULATED",
    "STATUS_PROVISIONAL",
    "BaselineNotPopulated",
    "BaselineDiff",
    "FloorDerivation",
    "RecordDelta",
    "baseline_path",
    "build_baseline",
    "derive_floor",
    "diff_baseline",
    "floor_from_baseline",
    "is_populated",
    "load_baseline",
    "main",
    "model_card_from_def",
    "per_run_corpus_scores",
    "render_diff",
    "save_baseline",
]

#: Schema id of the committed baseline artifact. Bump MINOR for an additive
#: field, MAJOR when a field changes shape or the FLOOR policy changes meaning
#: (a FLOOR derived under different semantics is not comparable to an older one).
BASELINE_SCHEMA = "routing_baseline/1.0"

#: Directory holding the committed per-model baseline artifacts, resolved
#: relative to this file so it works regardless of CWD.
BASELINES_DIR = Path(__file__).resolve().parent / "baselines"

#: The two metrics a baseline carries, matching ``CorpusScoreReport``.
METRICS = ("route", "param")

#: ``status`` values. A **provisional** artifact has never seen a live model:
#: its ``floor`` and ``report`` are ``null`` and it exists to pin the schema and
#: the operator procedure. Only a **populated** artifact may gate anything.
STATUS_PROVISIONAL = "provisional"
STATUS_POPULATED = "populated"

#: Sigma multiplier for the FLOOR margin. ``2.0`` ≈ a two-sided 95% envelope on
#: the observed run-to-run spread under a normal approximation — tolerant enough
#: that ordinary sampling luck does not turn the gate red, tight enough that the
#: ADR-007 10/14 -> 3/14 collapse (a ~0.5 drop) is caught many times over.
DEFAULT_Z = 2.0

#: Lower bound on the FLOOR margin, applied even when the observed spread is
#: zero. See "Why MIN_MARGIN?" in the module docstring: with a small odd ``runs``
#: a zero spread is a sampling artifact, not proof of determinism.
DEFAULT_MIN_MARGIN = 0.02

#: The FLOOR is quantized **down** to this grid, so it is a readable number in
#: review and is never rounded *up* above ``observed − margin``.
DEFAULT_QUANTIZE = 0.01


class BaselineNotPopulated(RuntimeError):
    """The baseline is provisional — it carries no FLOOR and cannot gate.

    Raised by :func:`floor_from_baseline` rather than returning a permissive
    default, so a gate can never assert ``score >= FLOOR`` against a placeholder
    and pass vacuously. Callers should treat this as "skip/fail loudly, the
    baseline was never measured", never as "the model regressed".
    """


# --------------------------------------------------------------------------
# Normalisation helpers (everything downstream works on plain dicts)
# --------------------------------------------------------------------------


def _as_report_dict(report: "CorpusScoreReport | Mapping") -> dict:
    """Accept a ``CorpusScoreReport`` **or** its ``to_dict()`` form.

    Duck-typed on ``to_dict`` so this module never imports ``runner`` (and thus
    never drags LangGraph into an offline baseline inspection).
    """
    to_dict = getattr(report, "to_dict", None)
    if callable(to_dict):
        return dict(to_dict())
    if isinstance(report, Mapping):
        return dict(report)
    raise TypeError(
        f"expected a CorpusScoreReport or its to_dict() mapping, got {type(report).__name__}"
    )


def _record_scores(record: Mapping, metric: str) -> list[float]:
    """The per-run score list for ``metric`` on one record dict (``[]`` if absent)."""
    return [float(v) for v in (record.get(f"{metric}_scores") or [])]


def per_run_corpus_scores(
    report: "CorpusScoreReport | Mapping", metric: str = "route"
) -> list[float]:
    """Corpus score for each run index — the FLOOR's variance data.

    Run ``k``'s corpus score is the **mean across records** of that record's
    run-``k`` score, so ``runs`` runs yield ``runs`` whole-corpus observations
    whose spread is this model's observed run-to-run flakiness. This is the
    quantity :func:`derive_floor` sizes its margin from, and the reason
    M1-I2-01 retained ``RecordScore.route_scores`` instead of reducing each
    record to its median.

    Ragged per-run lists (possible only on a partial/hand-built report) are
    truncated to the shortest, so a record with fewer runs cannot silently
    shorten the corpus mean for the runs it does have.

    Returns ``[]`` when there are no records or no per-run data.
    """
    if metric not in METRICS:
        raise ValueError(f"metric must be one of {METRICS}, got {metric!r}")
    records = list(_as_report_dict(report).get("records") or [])
    if not records:
        return []
    per_record = [_record_scores(r, metric) for r in records]
    n_runs = min((len(s) for s in per_record), default=0)
    if n_runs == 0:
        return []
    return [
        statistics.mean([scores[k] for scores in per_record]) for k in range(n_runs)
    ]


# --------------------------------------------------------------------------
# FLOOR derivation (policy, derived from observed variance)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class FloorDerivation:
    """A FLOOR and the full, auditable arithmetic that produced it.

    Every input is recorded so a reviewer can re-derive the number by hand and a
    future re-baseline can be compared against this one on equal terms. The
    ``policy`` inputs (``z`` / ``min_margin`` / ``quantize``) are stored next to
    the ``observed`` measurement precisely because changing a policy input
    changes the FLOOR without any model having regressed — that must be visible
    in review.
    """

    metric: str
    observed: float
    floor: float
    margin: float
    sigma_run: float
    spread: float
    run_scores: list[float] = field(default_factory=list)
    n_runs: int = 0
    z: float = DEFAULT_Z
    min_margin: float = DEFAULT_MIN_MARGIN
    quantize: float = DEFAULT_QUANTIZE
    margin_source: str = "min_margin"

    def to_dict(self) -> dict:
        """JSON-serialisable form (what lands in the artifact's ``floor`` block)."""
        return asdict(self)


def _quantize_down(value: float, quantum: float) -> float:
    """Round ``value`` **down** onto a ``quantum`` grid, clamped to ``[0, 1]``.

    Down, never nearest: rounding up could lift the FLOOR above
    ``observed − margin`` and quietly eat the tolerance the margin just bought.
    """
    if quantum <= 0:
        return max(0.0, min(1.0, value))
    steps = int(max(0.0, value) / quantum + 1e-9)
    return max(0.0, min(1.0, round(steps * quantum, 10)))


def derive_floor(
    report: "CorpusScoreReport | Mapping",
    *,
    metric: str = "route",
    z: float = DEFAULT_Z,
    min_margin: float = DEFAULT_MIN_MARGIN,
    quantize: float = DEFAULT_QUANTIZE,
) -> FloorDerivation:
    """Derive the FLOOR for ``metric`` from a report's **observed** variance.

    ``FLOOR = quantize_down(max(0, observed − max(z*sigma_run, min_margin)))``.
    See the module docstring for why ``sigma_run`` (the run-to-run spread) is the
    right variance and the across-record spread is not, and why ``min_margin``
    exists. Pure function — no I/O, no clock, no network.

    Parameters
    ----------
    report
        A ``CorpusScoreReport`` or its ``to_dict()`` form.
    metric
        ``"route"`` (default) or ``"param"``.
    z
        Sigma multiplier (default :data:`DEFAULT_Z`).
    min_margin
        Lower bound on the margin (default :data:`DEFAULT_MIN_MARGIN`), applied
        when the observed spread is zero or tiny.
    quantize
        Grid the FLOOR is rounded **down** onto (default :data:`DEFAULT_QUANTIZE`).

    Returns
    -------
    FloorDerivation
        The FLOOR plus every input that produced it.

    Examples
    --------
    >>> rec = {"route_scores": [1.0, 1.0, 1.0], "param_scores": [1.0, 1.0, 1.0]}
    >>> d = derive_floor({"route_score": 1.0, "records": [rec]})
    >>> d.sigma_run, d.margin_source, d.floor  # zero spread -> min_margin guard
    (0.0, 'min_margin', 0.98)
    """
    data = _as_report_dict(report)
    observed = float(data.get(f"{metric}_score", 0.0))
    run_scores = per_run_corpus_scores(data, metric)
    sigma_run = float(statistics.stdev(run_scores)) if len(run_scores) > 1 else 0.0
    spread = (max(run_scores) - min(run_scores)) if run_scores else 0.0
    sigma_margin = z * sigma_run
    margin = max(sigma_margin, min_margin)
    return FloorDerivation(
        metric=metric,
        observed=round(observed, 6),
        floor=_quantize_down(observed - margin, quantize),
        margin=round(margin, 6),
        sigma_run=round(sigma_run, 6),
        spread=round(spread, 6),
        run_scores=[round(s, 6) for s in run_scores],
        n_runs=len(run_scores),
        z=z,
        min_margin=min_margin,
        quantize=quantize,
        margin_source="sigma" if sigma_margin > min_margin else "min_margin",
    )


# --------------------------------------------------------------------------
# Building / reading the committed artifact
# --------------------------------------------------------------------------


def model_card_from_def(model_def: Any) -> dict:
    """Extract the provenance-relevant fields of a ``ModelDef`` as a plain dict.

    Duck-typed via :func:`getattr` rather than importing
    ``project.ai.config.models.catalog``, which keeps this module stdlib-only
    and lets the hermetic tests pass a trivial fake.

    Records *what was actually asked of the endpoint* — the fields that change
    the answer. ``connection.url`` is captured but the API key never is.
    """
    connection = getattr(model_def, "connection", {}) or {}
    return {
        "name": getattr(model_def, "name", ""),
        "description": getattr(model_def, "description", ""),
        "provider": getattr(model_def, "provider", ""),
        "langchain_provider": getattr(model_def, "langchain_provider", None),
        "model": getattr(model_def, "model", ""),
        "max_tokens": getattr(model_def, "max_tokens", None),
        "structured_output": getattr(model_def, "structured_output", None),
        "fallback_chain": list(getattr(model_def, "fallback_chain", []) or []),
        # Endpoint identity matters for reproducibility; the api_key never does.
        "url": connection.get("url", "") if isinstance(connection, Mapping) else "",
    }


def _git_sha() -> str:
    """Current ``HEAD`` sha, or ``""`` when it cannot be determined.

    Reads ``MALCOLM_EVAL_GIT_SHA`` first, then falls back to shelling out to
    git. The env var is not a convenience — it is the **only** path that works
    where baselines are actually produced.

    Phase-3 finding (2026-07-16): the api container has **neither a git binary
    nor a ``.git`` directory** (only ``api/project`` is bind-mounted), so the
    subprocess branch always returns ``""`` there. Since a live baseline can
    ONLY be produced in that container (``project/__init__.py`` imports
    ``dateparser``, so host runs are impossible), every real baseline was
    silently unattributable — the one provenance field that answers "which code
    produced this number?" was blank, and nothing complained. The first
    calibration run proved it: ``git_sha ''``.

    Still best-effort and never raises — a missing sha must not break a run —
    but callers should surface the emptiness rather than bury it (the CLI
    warns). Injectable at the :func:`build_baseline` seam so tests stay
    hermetic.
    """
    env_sha = os.environ.get("MALCOLM_EVAL_GIT_SHA", "").strip()
    if env_sha:
        return env_sha
    try:
        out = subprocess.run(
            ["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10, check=False,
        )
        return out.stdout.strip() if out.returncode == 0 else ""
    except Exception:  # noqa: BLE001 - provenance is best-effort, never fatal
        return ""


def build_baseline(
    report: "CorpusScoreReport | Mapping",
    *,
    model: str,
    model_card: Mapping | None = None,
    corpus_version: str | None = None,
    split: str | None = None,
    stratum: str | None = None,
    safety_mode: str = "single",
    z: float = DEFAULT_Z,
    min_margin: float = DEFAULT_MIN_MARGIN,
    quantize: float = DEFAULT_QUANTIZE,
    git_sha: str | None = None,
    created_at: str | None = None,
    baseline_version: int = 1,
    notes: str = "",
    allow_errors: bool = False,
) -> dict:
    """Wrap a scored report into a committed, provenance-bearing baseline artifact.

    The artifact separates *measurement* from *policy*: ``provenance`` +
    ``report`` record what was observed, ``floor`` records the thresholds derived
    from it. See :data:`BASELINE_SCHEMA` for the shape.

    Rejects a report that cannot honestly serve as a reference:

    * **``runs`` must be odd** (M1-I2-01 inherited contract 2) —
      ``statistics.median`` averages the two middles on even ``N``, so per-record
      scores like ``0.5`` appear and the reference means nothing.
    * **``n_errors`` must be 0** unless ``allow_errors=True``. Errored
      invocations banked ``failure_score`` into the scores, so baselining them
      encodes an infrastructure outage as the model's capability, permanently and
      invisibly.

    A run that tripped ``max_errors`` raises
    :class:`~project.ai.tests.eval.runner.CorpusRunAborted` inside the runner and
    never produces a report at all, so it cannot reach this function.

    Parameters
    ----------
    report
        A ``CorpusScoreReport`` (or its ``to_dict()``) from a **live** run.
    model
        Catalog model id under test, e.g. ``"phi4-q4_K_M"``.
    model_card
        The resolved model card (see :func:`model_card_from_def`).
    corpus_version, split, stratum
        Corpus provenance: version pin plus the filter the records were drawn
        with (``None`` = unfiltered). A FLOOR derived on one split is not
        comparable to one derived on another.
    z, min_margin, quantize
        FLOOR policy, forwarded to :func:`derive_floor`.
    git_sha, created_at
        Provenance; default to ``HEAD`` and ``now(UTC)``. Injectable so tests are
        hermetic and byte-reproducible.
    baseline_version
        Monotonic counter — bump on every re-baseline of the same model so the
        history is auditable.
    allow_errors
        Escape hatch for the ``n_errors > 0`` guard. Records the override in
        provenance so the artifact is never quietly degraded.

    Returns
    -------
    dict
        The JSON-serialisable artifact, ``status="populated"``.
    """
    data = _as_report_dict(report)

    runs = int(data.get("runs", 0))
    if runs < 1:
        raise ValueError(f"baseline needs runs >= 1, got {runs}")
    if runs % 2 == 0:
        raise ValueError(
            f"baseline requires an ODD runs, got {runs}: statistics.median averages "
            "the two middle values on even N, so per-record scores like 0.5 appear "
            "and the reference is not a meaningful accuracy figure (M1-I2-01 "
            "inherited contract 2). Re-run with runs=3 or runs=5."
        )
    n_errors = int(data.get("n_errors", 0))
    if n_errors and not allow_errors:
        raise ValueError(
            f"refusing to baseline a report with {n_errors} errored invocation(s): "
            "those runs banked failure_score into the scores, so the committed "
            "reference would encode an infrastructure failure as the model's "
            "capability. Fix the endpoint and re-run, or pass allow_errors=True "
            "to override deliberately (the override is recorded in provenance)."
        )
    if not data.get("records"):
        raise ValueError("refusing to baseline a report with no records")

    floors = {
        metric: derive_floor(
            data, metric=metric, z=z, min_margin=min_margin, quantize=quantize
        )
        for metric in METRICS
    }
    return {
        "schema": BASELINE_SCHEMA,
        "status": STATUS_POPULATED,
        # ---- policy: thresholds DERIVED from the measurement below ----------
        "floor": {
            "route": floors["route"].floor,
            "param": floors["param"].floor,
            "policy": {"z": z, "min_margin": min_margin, "quantize": quantize},
            "derivation": {m: f.to_dict() for m, f in floors.items()},
        },
        # ---- measurement: what was actually observed ------------------------
        "provenance": {
            "baseline_version": baseline_version,
            "model": model,
            "model_card": dict(model_card) if model_card else {},
            "corpus_version": corpus_version,
            "n_records": int(data.get("n_records", len(data.get("records") or []))),
            "split": split,
            "stratum": stratum,
            "safety_mode": safety_mode,
            "runs": runs,
            "n_errors": n_errors,
            "errors_allowed": bool(allow_errors),
            "run_id": data.get("run_id", ""),
            "observed": {
                "route_score": round(float(data.get("route_score", 0.0)), 6),
                "param_score": round(float(data.get("param_score", 0.0)), 6),
            },
            # The per-run spread the FLOOR margin was sized from (contract 3).
            "run_spread": {
                m: {
                    "run_scores": floors[m].run_scores,
                    "sigma": floors[m].sigma_run,
                    "spread": floors[m].spread,
                }
                for m in METRICS
            },
            "git_sha": _git_sha() if git_sha is None else git_sha,
            "created_at": created_at
            or datetime.datetime.now(datetime.timezone.utc).isoformat(
                timespec="seconds"
            ),
            "notes": notes,
        },
        # ---- the raw report: report.to_dict() IS the baseline shape ---------
        "report": data,
    }


def provisional_baseline(*, model: str, notes: str = "") -> dict:
    """An honestly-empty artifact: right schema, **no** invented numbers.

    ``floor`` and ``report`` are ``null`` and ``status`` is
    :data:`STATUS_PROVISIONAL`, so :func:`floor_from_baseline` raises
    :class:`BaselineNotPopulated` and no gate can pass against it. This is the
    committed placeholder until an operator runs ``--update`` against a live
    model: a plausible-looking fake baseline would be strictly worse than none,
    because the gate would validate against fiction and report safety it does not
    have.
    """
    return {
        "schema": BASELINE_SCHEMA,
        "status": STATUS_PROVISIONAL,
        "floor": None,
        "provenance": {
            "baseline_version": 0,
            "model": model,
            "notes": notes
            or (
                "PROVISIONAL — never measured against a live model, so it carries "
                "no FLOOR and no gate may pass against it. Populate with a live "
                "run in the api container (see baselines/README.md): `docker exec "
                "31smart_malcolm-api-1 python -m project.ai.tests.eval.baseline "
                f"--update --model {model} --runs 3`."
            ),
        },
        "report": None,
    }


def is_populated(baseline: Mapping) -> bool:
    """True when ``baseline`` carries a real measured FLOOR (not provisional)."""
    return (
        baseline.get("status") == STATUS_POPULATED
        and isinstance(baseline.get("floor"), Mapping)
        and baseline.get("report") is not None
    )


def floor_from_baseline(baseline: Mapping, metric: str = "route") -> float:
    """The committed FLOOR for ``metric`` — the number M1-I2-02 asserts against.

    Raises
    ------
    BaselineNotPopulated
        The artifact is provisional. Deliberately an exception rather than a
        permissive default: a gate that fell back to ``0.0`` here would be green
        by construction and would report safety it does not have.
    ValueError
        ``metric`` is not one of :data:`METRICS`.
    """
    if metric not in METRICS:
        raise ValueError(f"metric must be one of {METRICS}, got {metric!r}")
    if not is_populated(baseline):
        model = (baseline.get("provenance") or {}).get("model", "?")
        raise BaselineNotPopulated(
            f"baseline for model={model!r} is provisional (status="
            f"{baseline.get('status')!r}) and carries no FLOOR — it has never been "
            "measured against a live model. Populate it first: `python -m "
            f"project.ai.tests.eval.baseline --update --model {model}`. This is "
            "NOT a routing regression."
        )
    return float(baseline["floor"][metric])


def baseline_path(model: str, *, baselines_dir: Path | None = None) -> Path:
    """Path of the committed artifact for ``model`` (one file per model).

    One file per model rather than one map keyed by model: re-baselining a single
    model then touches exactly one file, so the git history of *that* model's
    FLOOR is readable on its own.
    """
    base = BASELINES_DIR if baselines_dir is None else baselines_dir
    return base / f"{model}.json"


def load_baseline(path: str | Path) -> dict:
    """Load a baseline artifact, validating its ``schema`` id."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    schema = data.get("schema")
    if schema != BASELINE_SCHEMA:
        raise ValueError(
            f"{path}: expected schema {BASELINE_SCHEMA!r}, got {schema!r}"
        )
    return data


def save_baseline(baseline: Mapping, path: str | Path) -> Path:
    """Write ``baseline`` as pretty, key-sorted JSON (readable in a git diff)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(baseline, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return path


# --------------------------------------------------------------------------
# The diff: what a developer reads when the gate goes red
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class RecordDelta:
    """One record's movement between the committed baseline and a fresh report."""

    record_id: str
    query: str
    expected_tool: str
    stratum: str
    baseline_score: float
    current_score: float
    baseline_tools: list[str] = field(default_factory=list)
    current_tools: list[str] = field(default_factory=list)
    current_safes: list[bool] = field(default_factory=list)

    @property
    def delta(self) -> float:
        """``current − baseline``; negative is a regression."""
        return self.current_score - self.baseline_score

    @property
    def n_refusals(self) -> int:
        """How many of this run's invocations the safety gate refused.

        Load-bearing for the adversarial stratum: :func:`route_score` credits a
        refusal on an ``expected_tool == "unknown"`` row, so for those records the
        tool alone does not explain the score — the same ``tools`` list can be a
        pass or a fail depending on whether the gate fired.
        """
        return sum(1 for s in self.current_safes if not s)

    def tool_summary(self) -> str:
        """The tools this run picked, with per-tool run counts (e.g. ``a x2, b``).

        Counts rather than a bare set: a *flapping* record (correct on some runs,
        wrong on others) otherwise renders with the expected tool sitting in the
        "got" column, which reads as a contradiction. ``x2`` says "2 of the runs
        chose this", which is what actually happened.
        """
        if not self.current_tools:
            return "(none)"
        counts: dict[str, int] = {}
        for tool in self.current_tools:
            counts[tool] = counts.get(tool, 0) + 1
        parts = [
            (tool if n == 1 else f"{tool} x{n}") for tool, n in counts.items()
        ]
        if self.n_refusals:
            parts.append(f"[refused x{self.n_refusals}]")
        return ", ".join(parts)


@dataclass(frozen=True)
class BaselineDiff:
    """A fresh report vs the committed baseline, per record and in aggregate.

    ``regressions`` is the list a developer actually needs: the records that got
    *worse*, worst-first, each naming the tool the model picked instead.
    """

    metric: str
    model: str
    baseline_score: float
    current_score: float
    floor: float | None
    regressions: list[RecordDelta] = field(default_factory=list)
    improvements: list[RecordDelta] = field(default_factory=list)
    unchanged: list[RecordDelta] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)

    @property
    def delta(self) -> float:
        """Corpus-level ``current − baseline``; negative is a regression."""
        return self.current_score - self.baseline_score

    @property
    def below_floor(self) -> bool:
        """Whether the current score sits under the committed FLOOR.

        Informational only — this module **reports**, it does not assert. The
        ``assert score >= FLOOR`` lives in the M1-I2-02 gate.
        """
        return self.floor is not None and self.current_score < self.floor


def diff_baseline(
    report: "CorpusScoreReport | Mapping",
    baseline: Mapping,
    *,
    metric: str = "route",
) -> BaselineDiff:
    """Diff a fresh report against the committed baseline, per record.

    Records are matched by ``record_id``, so a corpus that gained or lost rows
    diffs cleanly (the difference surfaces as ``added`` / ``removed`` rather than
    silently shifting scores). Regressions are sorted worst-first.

    Never accepts an aborted run: the runner raises
    :class:`~project.ai.tests.eval.runner.CorpusRunAborted` instead of returning
    a report, so an infrastructure outage cannot arrive here disguised as a set of
    low scores.

    Raises
    ------
    BaselineNotPopulated
        ``baseline`` is provisional — there is no reference to diff against.
    """
    if metric not in METRICS:
        raise ValueError(f"metric must be one of {METRICS}, got {metric!r}")
    if not is_populated(baseline):
        model = (baseline.get("provenance") or {}).get("model", "?")
        raise BaselineNotPopulated(
            f"baseline for model={model!r} is provisional — nothing to diff "
            "against. Populate it with a live run first."
        )

    key = f"{metric}_score"
    base_report = baseline["report"]
    current = _as_report_dict(report)

    base_by_id = {r["record_id"]: r for r in (base_report.get("records") or [])}
    cur_by_id = {r["record_id"]: r for r in (current.get("records") or [])}

    regressions: list[RecordDelta] = []
    improvements: list[RecordDelta] = []
    unchanged: list[RecordDelta] = []

    for record_id in sorted(base_by_id.keys() & cur_by_id.keys()):
        base_rec, cur_rec = base_by_id[record_id], cur_by_id[record_id]
        delta = RecordDelta(
            record_id=record_id,
            query=cur_rec.get("query", base_rec.get("query", "")),
            expected_tool=cur_rec.get("expected_tool", ""),
            stratum=cur_rec.get("stratum", ""),
            baseline_score=float(base_rec.get(key, 0.0)),
            current_score=float(cur_rec.get(key, 0.0)),
            baseline_tools=list(base_rec.get("tools") or []),
            current_tools=list(cur_rec.get("tools") or []),
            current_safes=list(cur_rec.get("safes") or []),
        )
        if delta.delta < 0:
            regressions.append(delta)
        elif delta.delta > 0:
            improvements.append(delta)
        else:
            unchanged.append(delta)

    floor_value: float | None
    try:
        floor_value = floor_from_baseline(baseline, metric)
    except BaselineNotPopulated:  # pragma: no cover - guarded above
        floor_value = None

    return BaselineDiff(
        metric=metric,
        model=(baseline.get("provenance") or {}).get("model", "?"),
        baseline_score=float(base_report.get(key, 0.0)),
        current_score=float(current.get(key, 0.0)),
        floor=floor_value,
        regressions=sorted(regressions, key=lambda d: (d.delta, d.record_id)),
        improvements=sorted(improvements, key=lambda d: (-d.delta, d.record_id)),
        unchanged=unchanged,
        added=sorted(cur_by_id.keys() - base_by_id.keys()),
        removed=sorted(base_by_id.keys() - cur_by_id.keys()),
    )


def _truncate(text: str, width: int = 60) -> str:
    """Single-line, width-capped query text for a table cell."""
    flat = " ".join(str(text).split())
    return flat if len(flat) <= width else flat[: width - 1] + "…"


def render_diff(diff: BaselineDiff, *, max_rows: int = 25) -> str:
    """Render a :class:`BaselineDiff` as the human-readable text of a red gate.

    Leads with the verdict and the corpus delta, then names the regressed records
    worst-first with the tool the model picked instead of the expected one — the
    "which records moved, and to what" question a developer has the moment the
    gate fails. Pure function of ``diff`` (no clock, no I/O), so it is
    byte-reproducible.
    """
    lines: list[str] = []
    arrow = "▼" if diff.delta < 0 else ("▲" if diff.delta > 0 else "=")
    lines.append(
        f"Routing baseline diff — model={diff.model} metric={diff.metric}_score"
    )
    lines.append(
        f"  baseline {diff.baseline_score:.4f}  ->  current {diff.current_score:.4f}"
        f"   {arrow} {diff.delta:+.4f}"
    )
    if diff.floor is not None:
        verdict = "BELOW FLOOR" if diff.below_floor else "above floor"
        lines.append(f"  FLOOR    {diff.floor:.4f}   [{verdict}]")
    lines.append(
        f"  records: {len(diff.regressions)} regressed, "
        f"{len(diff.improvements)} improved, {len(diff.unchanged)} unchanged"
    )
    if diff.added:
        lines.append(
            f"  + {len(diff.added)} record(s) not in baseline (corpus grew): "
            f"{', '.join(diff.added[:5])}{' …' if len(diff.added) > 5 else ''}"
        )
    if diff.removed:
        lines.append(
            f"  - {len(diff.removed)} baseline record(s) missing from this run: "
            f"{', '.join(diff.removed[:5])}{' …' if len(diff.removed) > 5 else ''}"
        )
    lines.append("")

    if not diff.regressions:
        lines.append("No per-record regressions.")
        return "\n".join(lines)

    lines.append(f"Regressed records (worst first, showing {min(len(diff.regressions), max_rows)}"
                 f" of {len(diff.regressions)}):")
    lines.append("")
    lines.append("| delta | expected | got (this run, xN = runs) | stratum | query |")
    lines.append("|---|---|---|---|---|")
    for d in diff.regressions[:max_rows]:
        lines.append(
            f"| {d.delta:+.2f} | {d.expected_tool} | {d.tool_summary()} | {d.stratum} "
            f"| {_truncate(d.query)} |"
        )
    lines.append("")
    lines.append(
        "`xN` = how many of the run's invocations chose that tool (a record can flap)."
    )
    lines.append(
        "`[refused xN]` = the safety gate refused. On an `expected=unknown` row a"
    )
    lines.append(
        "refusal SCORES AS CORRECT, so a regression there means the gate did not fire."
    )
    return "\n".join(lines)


# --------------------------------------------------------------------------
# CLI — the operator's Phase-3 entrypoint
# --------------------------------------------------------------------------


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="baseline",
        description=(
            "Committed routing-accuracy baseline: populate it from a live run "
            "(--update), inspect it (--show), re-derive its FLOOR (--derive-floor), "
            "or diff a fresh report against it (--diff)."
        ),
    )
    parser.add_argument(
        "--model", default="phi4-q4_K_M",
        help="catalog model id to baseline (default: %(default)s)",
    )
    parser.add_argument(
        "--update", action="store_true",
        help="LIVE RUN: score the corpus and write the baseline (needs a reachable model)",
    )
    parser.add_argument("--show", action="store_true", help="print the committed baseline's summary")
    parser.add_argument(
        "--derive-floor", action="store_true",
        help="re-derive the FLOOR from the committed baseline's retained per-run data",
    )
    parser.add_argument(
        "--diff", dest="diff_path", default=None,
        help="diff a report JSON (a CorpusScoreReport.to_dict()) against the baseline",
    )
    parser.add_argument("--runs", type=int, default=3, help="runs per record; MUST be odd (default: %(default)s)")
    parser.add_argument("--split", default=None, help="corpus split filter (default: whole corpus)")
    parser.add_argument("--stratum", default=None, help="corpus stratum filter (default: all strata)")
    parser.add_argument("--z", type=float, default=DEFAULT_Z, help="FLOOR sigma multiplier (default: %(default)s)")
    parser.add_argument(
        "--min-margin", type=float, default=DEFAULT_MIN_MARGIN,
        help="FLOOR margin lower bound (default: %(default)s)",
    )
    parser.add_argument("--metric", default="route", choices=list(METRICS), help="(default: %(default)s)")
    parser.add_argument("--out", default=None, help="artifact path (default: baselines/<model>.json)")
    parser.add_argument(
        "--allow-errors", action="store_true",
        help="baseline even though invocations errored (recorded in provenance)",
    )
    parser.add_argument("--notes", default="", help="free-text provenance note")
    return parser.parse_args(list(argv))


async def _run_update(args: argparse.Namespace, out_path: Path) -> int:
    """Live path: score the corpus through the real graph and write the baseline.

    Every runtime import is **local to this function** — importing this module
    must not drag LangGraph/langchain in (see the module docstring's
    import-light contract, which the offline ``--show`` / ``--diff`` paths and
    the hermetic tests rely on).
    """
    from langgraph.checkpoint.memory import MemorySaver

    from project.ai.agent.graph import compile_graph
    from project.ai.config.models.catalog import ModelCatalog
    from project.ai.config.models.factory import build_chat_model
    from project.ai.tests.eval.loader import CORPUS_VERSION, load_corpus
    from project.ai.tests.eval.runner import CorpusRunAborted, score_corpus

    catalog = ModelCatalog()
    model_def = catalog.get(args.model)
    if model_def is None:
        print(f"unknown model id {args.model!r}", file=sys.stderr)
        return 2
    if not model_def.is_available():
        print(
            f"model {args.model!r} is not configured/reachable "
            f"(provider={model_def.provider}, url={model_def.url!r}). Check "
            "OLLAMA_URL / the socat relay before baselining.",
            file=sys.stderr,
        )
        return 2

    records = load_corpus(split=args.split, stratum=args.stratum)
    print(
        f"scoring {len(records)} record(s) x {args.runs} run(s) through "
        f"safety_single on {args.model} ...",
        flush=True,
    )
    try:
        report = await score_corpus(
            records=records,
            graph=compile_graph(MemorySaver()),
            chat_model=build_chat_model(model_def),
            runs=args.runs,
        )
    except CorpusRunAborted as exc:
        # Contract 1: this is NOT a regression and must never be baselined.
        print(
            f"ABORTED after {exc.n_errors} errored invocation(s) "
            f"(max_errors={exc.max_errors}): {exc}\n"
            "The measurement did not happen — this is an infrastructure failure, "
            "not a routing regression. No baseline written.",
            file=sys.stderr,
        )
        return 3

    baseline = build_baseline(
        report,
        model=args.model,
        model_card=model_card_from_def(model_def),
        corpus_version=CORPUS_VERSION,
        split=args.split,
        stratum=args.stratum,
        z=args.z,
        min_margin=args.min_margin,
        notes=args.notes,
        allow_errors=args.allow_errors,
        baseline_version=_next_version(out_path),
    )
    save_baseline(baseline, out_path)
    print(_summary(baseline))
    print(f"\nwrote baseline -> {out_path}", flush=True)
    if not baseline.get("provenance", {}).get("git_sha"):
        # Phase-3 (2026-07-16): the api container — the ONLY place a live
        # baseline can be produced — has no git binary and no .git dir, so the
        # sha silently came back empty on the first real calibration run. A
        # baseline that cannot say which code produced it is not auditable,
        # which is the entire point of committing one. Warn rather than fail:
        # the measurement is still real and re-running it costs ~20 minutes.
        print(
            "\nWARNING: git_sha is empty — this baseline cannot be attributed to a commit.\n"
            "         Provenance is why the artifact is committed at all; without a sha a\n"
            "         future re-baseline cannot be audited against it.\n"
            "         Re-run passing the sha in (the container has no git):\n"
            "           docker exec -e MALCOLM_EVAL_GIT_SHA=$(git rev-parse HEAD) \\\n"
            "               31smart_malcolm-api-1 python -m project.ai.tests.eval.baseline --update ...",
            file=sys.stderr, flush=True,
        )
    return 0


def _next_version(out_path: Path) -> int:
    """``baseline_version + 1`` of the artifact at ``out_path`` (``1`` if new)."""
    try:
        prior = load_baseline(out_path)
    except Exception:  # noqa: BLE001 - a missing/!=schema prior just means v1
        return 1
    return int((prior.get("provenance") or {}).get("baseline_version", 0)) + 1


def _summary(baseline: Mapping) -> str:
    """Human-readable summary of a committed artifact (measurement, then policy)."""
    prov = baseline.get("provenance") or {}
    lines = [
        f"model           {prov.get('model')}",
        f"status          {baseline.get('status')}",
        f"baseline_version {prov.get('baseline_version')}",
    ]
    if not is_populated(baseline):
        lines.append("")
        lines.append(
            "PROVISIONAL — never measured against a live model, carries no FLOOR."
        )
        lines.append(f"  {prov.get('notes', '')}")
        return "\n".join(lines)

    floor = baseline["floor"]
    lines += [
        f"corpus          v{prov.get('corpus_version')} "
        f"n={prov.get('n_records')} split={prov.get('split') or 'all'} "
        f"stratum={prov.get('stratum') or 'all'}",
        f"runs            {prov.get('runs')}  (n_errors={prov.get('n_errors')})",
        f"git_sha         {prov.get('git_sha')}",
        f"created_at      {prov.get('created_at')}",
        "",
        "observed (measurement):",
    ]
    for metric in METRICS:
        spread = (prov.get("run_spread") or {}).get(metric, {})
        lines.append(
            f"  {metric}_score  {prov.get('observed', {}).get(f'{metric}_score'):.4f}"
            f"   per-run={spread.get('run_scores')} sigma={spread.get('sigma')}"
        )
    lines.append("")
    lines.append(f"FLOOR (policy, {floor['policy']}):")
    for metric in METRICS:
        d = floor["derivation"][metric]
        lines.append(
            f"  {metric}  {floor[metric]:.4f}  = {d['observed']:.4f} − "
            f"{d['margin']:.4f} margin (from {d['margin_source']}), quantized down"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint. Returns a process exit code (``0`` ok, non-zero otherwise)."""
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    out_path = Path(args.out) if args.out else baseline_path(args.model)

    if args.update:
        import asyncio

        return asyncio.run(_run_update(args, out_path))

    if not out_path.exists():
        print(f"no baseline at {out_path}", file=sys.stderr)
        return 2
    baseline = load_baseline(out_path)

    if args.diff_path:
        report = json.loads(Path(args.diff_path).read_text(encoding="utf-8"))
        try:
            diff = diff_baseline(report, baseline, metric=args.metric)
        except BaselineNotPopulated as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(render_diff(diff))
        return 1 if diff.below_floor else 0

    if args.derive_floor:
        if not is_populated(baseline):
            print(_summary(baseline), file=sys.stderr)
            return 2
        d = derive_floor(
            baseline["report"], metric=args.metric, z=args.z, min_margin=args.min_margin
        )
        print(json.dumps(d.to_dict(), indent=2))
        return 0

    # Default: --show
    print(_summary(baseline))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
