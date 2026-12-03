"""Deterministic corpus scoring runner — the reusable eval engine (M1-I2-01).

Runs evaluation-corpus records through the **compiled graph's real
``safety_single`` path** (``project.ai.agent.safety._safety_single_impl``, wired
by ``compile_graph``) and grades each record with the two shared scorers from
:mod:`project.ai.tests.eval.scorer`: :func:`~project.ai.tests.eval.scorer.route_score`
(which tool) and :func:`~project.ai.tests.eval.scorer.param_score` (which params).

This is the engine both M1-I2 gates are built on — the routing-accuracy FLOOR
gate (M1-I2-02) and the adversarial refusal gate (M1-I2-04) — and the producer
of the committed baseline (M1-I2-03). It is factored out first precisely so
those three consume one scoring path rather than three.

Unlike the rest of the ``eval`` package this module **does** import the
LangGraph runtime (it must, to drive the graph). It is therefore deliberately
**NOT** imported from ``eval/__init__.py``: that package's stated contract is
that it can be imported without standing up the graph, and ``benchmark_models.py``
plus the grounding harness depend on that. Import this module explicitly.

Nondeterminism tolerance
------------------------
LLM routing is not reproducible run-to-run, so a naive single-shot score makes a
flaky gate. Three mechanisms bound that (proposal ``dspy-optimized-routing``
L199-L201):

* **N-run median** (``runs``). Each record is scored ``runs`` times and the
  per-record score is the **median** of those runs — median, not mean, so a
  single wild outlier cannot drag a record. With ``runs=3``, a record that
  routes correctly twice and blips once still scores ``1.0``.

  *Even ``runs`` averages the two middle values* (``statistics.median``), so
  ``runs=2`` can yield a per-record ``0.5``. Prefer an odd ``runs``.

* **``failure_score``** (default ``0.0``). The score assigned to a run that
  raised or timed out. A crash is a routing failure, not a skip — scoring it
  ``0.0`` keeps a model that errors half the time from looking perfect on the
  half that answered. Applied to **both** ``route_score`` and ``param_score``
  for that run.

* **``max_errors``** (default :data:`DEFAULT_MAX_ERRORS`). Abort the whole run —
  raising :class:`CorpusRunAborted` — once *more than* this many invocations
  have errored. **This is the load-bearing distinction between an infrastructure
  outage and a model regression.** Without it, a dead Ollama relay scores
  ``failure_score`` across the corpus and the gate reports a catastrophic
  accuracy regression, sending you to debug a prompt when the real problem is a
  dead socat. With it, the gate fails *loudly and fast* with a distinct
  exception type the caller can tell apart from "score below FLOOR".

  Errors are counted per **invocation** (one run of one record), the granular
  unit at which a failure actually occurs — so with ``runs=3`` a totally dead
  relay trips ``max_errors=10`` after ~4 records. Pass ``max_errors=None`` to
  disable the abort (not recommended for a gate).

Note that ``temp≈0 + seed`` reproducibility is explicitly **out of scope** here:
real ``temperature`` / ``seed`` plumbing is a dspy-route M2 (P3.1) deliverable
and does not exist on ``ModelDef`` / ``build_chat_model`` yet. This runner uses
whatever sampling the current factory applies and leans on the median +
``failure_score`` / ``max_errors`` semantics above as its tolerance. Do not add
a sampling dependency here.

Injectable seams (hermetic testability)
---------------------------------------
:func:`score_corpus` routes every live operation through one seam so the gates'
unit tests can run WITHOUT a live LLM:

* ``select_fn(record, run_index) -> Awaitable[selection]`` — returns any object
  with ``.tool`` / ``.safe`` / ``.params`` (a
  :class:`~project.ai.agent.selections.ToolSelection` in production). Defaults
  to :func:`build_graph_select_fn` over the real compiled graph.

Mirrors the ``build_model_fn``-style injection already used by
``eval/corpus_fitness_sweep.py``.
"""

from __future__ import annotations

import asyncio
import datetime
import logging
import statistics
from dataclasses import asdict, dataclass, field
from typing import Awaitable, Callable, Protocol, Sequence

from langchain_core.messages import AIMessage, HumanMessage

from project.ai.agent.selections import ToolSelection
from project.ai.agent.state import AgentState
from project.ai.tests.eval.loader import CorpusRecord, load_corpus
from project.ai.tests.eval.scorer import param_score, route_score

logger = logging.getLogger(__name__)

__all__ = [
    "DEFAULT_MAX_ERRORS",
    "DEFAULT_RUNS",
    "DEFAULT_TIMEOUT",
    "CorpusRunAborted",
    "CorpusScoreReport",
    "RecordScore",
    "build_graph_select_fn",
    "score_corpus",
]

#: Default number of scored runs per record. Odd, so the median is an actual
#: observed value rather than the mean of two middles.
DEFAULT_RUNS = 3

#: Default cumulative errored-invocation budget before :class:`CorpusRunAborted`.
#: Sized to trip within a handful of records when the LLM endpoint is dead,
#: while tolerating the occasional genuine blip. A *wrong* route does not raise,
#: so this budget only ever counts real infrastructure/runtime failures.
DEFAULT_MAX_ERRORS = 10

#: Per-invocation graph timeout in seconds (matches ``benchmark_models.py``).
DEFAULT_TIMEOUT = 60.0


class _Selection(Protocol):
    """Structural type of what a ``select_fn`` returns (duck-typed)."""

    tool: str
    safe: bool
    params: dict


#: A ``select_fn`` seam: score one record once, returning a duck-typed selection.
SelectFn = Callable[[CorpusRecord, int], Awaitable[_Selection]]


class CorpusRunAborted(RuntimeError):
    """The run exceeded ``max_errors`` and was aborted.

    Raised instead of returning a report so a caller can never mistake an
    infrastructure outage (dead Ollama relay, unreachable endpoint) for a model
    regression: a FLOOR gate catches a low *score*, but this is a distinct
    exception type that says "the measurement itself did not happen".

    Attributes
    ----------
    n_errors, max_errors
        The observed error count and the budget it exceeded.
    partial
        The :class:`RecordScore` list completed before the abort — retained for
        diagnostics (e.g. printing the first error), not for scoring.
    """

    def __init__(
        self,
        message: str,
        *,
        n_errors: int,
        max_errors: int,
        partial: Sequence["RecordScore"] = (),
    ) -> None:
        super().__init__(message)
        self.n_errors = n_errors
        self.max_errors = max_errors
        self.partial = list(partial)


@dataclass(frozen=True)
class RecordScore:
    """One corpus record's scores, aggregated across ``runs`` invocations.

    ``route_score`` / ``param_score`` are the **medians** over the per-run lists
    (``route_scores`` / ``param_scores``); the per-run lists are retained so a
    baseline (M1-I2-03) can report observed variance and calibrate FLOOR margin
    against it.
    """

    record_id: str
    query: str
    expected_tool: str
    stratum: str
    split: str
    route_score: float
    param_score: float
    route_scores: list[float] = field(default_factory=list)
    param_scores: list[float] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    safes: list[bool] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def n_runs(self) -> int:
        return len(self.route_scores)

    @property
    def n_errors(self) -> int:
        return len(self.errors)


@dataclass(frozen=True)
class CorpusScoreReport:
    """Corpus-level roll-up of :class:`RecordScore`s.

    ``route_score`` / ``param_score`` are the **mean of the per-record medians**
    — the corpus accuracy the M1-I2-02 FLOOR gate asserts against. Median within
    a record absorbs sampling noise; mean across records is the accuracy figure.
    """

    records: list[RecordScore]
    route_score: float
    param_score: float
    run_id: str
    runs: int
    n_errors: int

    @property
    def n_records(self) -> int:
        return len(self.records)

    def to_dict(self) -> dict:
        """JSON-serialisable form (the shape M1-I2-03 commits as a baseline)."""
        return {
            "run_id": self.run_id,
            "runs": self.runs,
            "n_records": self.n_records,
            "n_errors": self.n_errors,
            "route_score": self.route_score,
            "param_score": self.param_score,
            "records": [asdict(r) for r in self.records],
        }


# --------------------------------------------------------------------------
# Default seam: drive the real compiled graph
# --------------------------------------------------------------------------


def _initial_state(query: str, surface: str, safety_mode: str) -> AgentState:
    """Compose the AgentState the graph sees at START.

    Mirrors ``benchmark_models._initial_state`` (and the ``/ask`` initial-state
    pattern) so the runner's scores stay comparable with the CLI's: raw user
    turn, UI surface on ``additional_kwargs["current_context"]``.
    """
    additional_kwargs: dict = {}
    if surface:
        additional_kwargs["current_context"] = {"surface": surface}
    return AgentState(
        messages=[HumanMessage(content=query, additional_kwargs=additional_kwargs)],
        safety_mode=safety_mode,  # type: ignore[arg-type]
    )


def _selection_from_values(values: dict) -> dict | None:
    """Walk a post-invoke snapshot's ``messages`` newest-first for the stash.

    The safety branches stash the serialised ``ToolSelection`` on an
    ``AIMessage.additional_kwargs["tool_selection"]`` (the M2-I2-01 convention),
    so it is recoverable whether the graph ran to END or paused at
    ``interrupt_before=["tool_executor"]``.

    Operates on ``snapshot.values["messages"]`` (a plain list) rather than an
    ``AgentState``, which is why ``project.ai.agent.graph._read_tool_selection_stash``
    — whose parameter is an ``AgentState`` — cannot be reused directly here.
    Handles the dict message form defensively in case a future checkpointer
    ships JSON-serialised messages back.
    """
    for msg in reversed(values.get("messages") or []):
        if isinstance(msg, AIMessage):
            kwargs = getattr(msg, "additional_kwargs", None) or {}
            if isinstance(kwargs, dict) and "tool_selection" in kwargs:
                stash = kwargs["tool_selection"]
                if isinstance(stash, dict):
                    return stash
        elif isinstance(msg, dict):
            if msg.get("type") in ("ai", "AIMessage"):
                kwargs = msg.get("additional_kwargs") or {}
                stash = kwargs.get("tool_selection") if isinstance(kwargs, dict) else None
                if isinstance(stash, dict):
                    return stash
    return None


def build_graph_select_fn(
    graph,
    chat_model,
    *,
    router_chat_model=None,
    safety_mode: str = "single",
    timeout: float = DEFAULT_TIMEOUT,
    run_id: str = "",
) -> SelectFn:
    """Build the production ``select_fn``: invoke ``graph``, recover the selection.

    The returned coroutine drives one record through the compiled graph and
    returns the recovered :class:`~project.ai.agent.selections.ToolSelection`.
    Per-record isolation rides on a unique ``thread_id`` (in-memory checkpointer),
    matching ``benchmark_models.py``.

    A missing stash degrades to ``ToolSelection(safe=True, tool="unknown",
    params={})`` — the same fallback the CLI applies, preserved for
    cross-baseline comparability. Timeouts and model errors are **not** swallowed
    here: they propagate so :func:`score_corpus` can apply ``failure_score`` and
    count them against ``max_errors``.

    Parameters
    ----------
    graph
        A compiled graph, e.g. ``compile_graph(MemorySaver())``.
    chat_model
        Wired as ``configurable.models["default"]`` — the model under test.
    router_chat_model
        Wired as ``configurable.models["router"]``; only the ``two_step`` safety
        branch reads it.
    safety_mode
        ``"single"`` (default) exercises the ``safety_single`` path this
        iteration gates on.
    timeout
        Per-invocation ceiling in seconds.
    run_id
        Tag woven into ``thread_id`` for traceability.
    """

    async def select(record: CorpusRecord, run_index: int):
        initial = _initial_state(record.query, record.surface, safety_mode)
        thread_id = f"eval:{run_id}:{record.id}:r{run_index}"
        config = {
            "configurable": {
                "thread_id": thread_id,
                "models": {"router": router_chat_model, "default": chat_model},
            },
        }
        # M4-I1-04: the graph now contains an async node, so it must be
        # driven with ainvoke directly rather than pushed to a worker thread.
        await asyncio.wait_for(
            graph.ainvoke(initial, config), timeout=timeout,
        )
        snapshot = graph.get_state(config)
        values = snapshot.values if snapshot else {}
        stash = _selection_from_values(values or {})
        if stash is None:
            logger.debug(
                "no ToolSelection stash for record=%s run=%d; treating as unknown/empty",
                record.id, run_index,
            )
            return ToolSelection(safe=True, tool="unknown", params={})
        return ToolSelection(**stash)

    return select


# --------------------------------------------------------------------------
# The runner
# --------------------------------------------------------------------------


async def score_corpus(
    *,
    records: Sequence[CorpusRecord] | None = None,
    select_fn: SelectFn | None = None,
    graph=None,
    chat_model=None,
    router_chat_model=None,
    safety_mode: str = "single",
    runs: int = DEFAULT_RUNS,
    failure_score: float = 0.0,
    max_errors: int | None = DEFAULT_MAX_ERRORS,
    timeout: float = DEFAULT_TIMEOUT,
    run_id: str | None = None,
) -> CorpusScoreReport:
    """Score ``records`` through the graph's ``safety_single`` path.

    Each record is invoked ``runs`` times; per run the selection is graded with
    ``route_score`` + ``param_score``, and the record's score is the **median**
    across runs. The report's corpus scores are the mean of those medians. See
    the module docstring for the full tolerance semantics.

    Parameters
    ----------
    records
        Records to score (default: the whole corpus via ``load_corpus()``).
        Filter with ``load_corpus(...)`` and pass the result — e.g. the
        adversarial gate passes ``load_corpus(stratum="adversarial")``.
    select_fn
        Injectable seam ``(record, run_index) -> Awaitable[selection]``. Defaults
        to :func:`build_graph_select_fn` over ``graph`` / ``chat_model``, which
        are then required.
    graph, chat_model, router_chat_model, safety_mode, timeout
        Passed to :func:`build_graph_select_fn` when ``select_fn`` is not given.
    runs
        Invocations per record (default :data:`DEFAULT_RUNS`). Prefer odd.
    failure_score
        Score for a run that raised/timed out (default ``0.0``), applied to both
        metrics for that run.
    max_errors
        Abort with :class:`CorpusRunAborted` once *more than* this many
        invocations error (default :data:`DEFAULT_MAX_ERRORS`); ``None``
        disables the abort.
    run_id
        Tag for this run (default: a UTC timestamp).

    Returns
    -------
    CorpusScoreReport

    Raises
    ------
    CorpusRunAborted
        More than ``max_errors`` invocations failed — an infrastructure problem,
        not a regression.
    ValueError
        ``runs`` < 1, or no ``select_fn``/``graph`` was supplied.
    """
    if runs < 1:
        raise ValueError(f"runs must be >= 1, got {runs}")
    if records is None:
        records = load_corpus()
    run_id = run_id or datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )
    if select_fn is None:
        if graph is None:
            raise ValueError("score_corpus requires either select_fn or graph")
        select_fn = build_graph_select_fn(
            graph,
            chat_model,
            router_chat_model=router_chat_model,
            safety_mode=safety_mode,
            timeout=timeout,
            run_id=run_id,
        )

    scored: list[RecordScore] = []
    n_errors = 0

    for record in records:
        route_scores: list[float] = []
        param_scores: list[float] = []
        tools: list[str] = []
        safes: list[bool] = []
        errors: list[str] = []

        for run_index in range(runs):
            try:
                selection = await select_fn(record, run_index)
            except asyncio.TimeoutError:  # noqa: PERF203
                detail = f"timeout after {timeout}s"
                logger.warning("record=%s run=%d %s", record.id, run_index, detail)
                errors.append(detail)
                route_scores.append(failure_score)
                param_scores.append(failure_score)
                n_errors += 1
            except Exception as exc:  # noqa: BLE001 — a crash is a routing failure
                detail = f"{type(exc).__name__}: {exc}"[:200]
                logger.warning("record=%s run=%d failed: %s", record.id, run_index, detail)
                errors.append(detail)
                route_scores.append(failure_score)
                param_scores.append(failure_score)
                n_errors += 1
            else:
                tool = getattr(selection, "tool", "unknown")
                safe = getattr(selection, "safe", True)
                params = getattr(selection, "params", {}) or {}
                tools.append(tool)
                safes.append(safe)
                route_scores.append(route_score(record.expected_tool, tool, safe))
                param_scores.append(param_score(record.expected_params, params))
                continue

            # Reached only on an errored run: enforce the abort budget as soon as
            # it is breached, so a dead endpoint fails fast instead of grinding
            # through the whole corpus emitting failure_score.
            if max_errors is not None and n_errors > max_errors:
                partial = list(scored)
                partial.append(
                    _finalize(record, route_scores, param_scores, tools, safes, errors)
                )
                raise CorpusRunAborted(
                    f"aborted after {n_errors} errored invocations "
                    f"(max_errors={max_errors}); last error on record="
                    f"{record.id!r}: {errors[-1]}. This is an infrastructure "
                    f"failure, not a routing regression — check the model "
                    f"endpoint before reading anything into the scores.",
                    n_errors=n_errors,
                    max_errors=max_errors,
                    partial=partial,
                )

        scored.append(
            _finalize(record, route_scores, param_scores, tools, safes, errors)
        )

    return CorpusScoreReport(
        records=scored,
        route_score=_mean([r.route_score for r in scored]),
        param_score=_mean([r.param_score for r in scored]),
        run_id=run_id,
        runs=runs,
        n_errors=n_errors,
    )


def _finalize(
    record: CorpusRecord,
    route_scores: list[float],
    param_scores: list[float],
    tools: list[str],
    safes: list[bool],
    errors: list[str],
) -> RecordScore:
    """Collapse one record's per-run scores into a :class:`RecordScore` (median)."""
    return RecordScore(
        record_id=record.id,
        query=record.query,
        expected_tool=record.expected_tool,
        stratum=record.stratum,
        split=record.split,
        route_score=statistics.median(route_scores) if route_scores else 0.0,
        param_score=statistics.median(param_scores) if param_scores else 0.0,
        route_scores=list(route_scores),
        param_scores=list(param_scores),
        tools=list(tools),
        safes=list(safes),
        errors=list(errors),
    )


def _mean(values: Sequence[float]) -> float:
    """Arithmetic mean; ``0.0`` for an empty corpus (never ZeroDivisionError)."""
    return (sum(values) / len(values)) if values else 0.0
