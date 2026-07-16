"""Routing-accuracy FLOOR gate — the assertion that fails a merge (M1-I2-02).

This module owns exactly one idea: **``assert corpus_route_score >= FLOOR``**.
Everything it needs to get there is inherited and deliberately not re-derived:

* scoring     — ``eval/runner.py``'s :func:`score_corpus` (M1-I2-01)
* grading     — ``eval/scorer.py``'s ``route_score`` / ``param_score`` (frozen)
* the FLOOR   — ``eval/baseline.py``'s :func:`floor_from_baseline` (M1-I2-03)
* the red-gate report — ``eval/baseline.py``'s :func:`diff_baseline` /
  :func:`render_diff` (M1-I2-03 owns that mechanism; this module renders *with*
  it, it does not rebuild it)

The gate exists to catch the **ADR-007 class of regression**: a prompt edit
silently took routing accuracy from 10/14 to 3/14 and nothing failed. See
"The regression demonstration" below — that collapse is reproduced here as a
permanent, hermetic, always-collected test rather than a one-off manual ritual.

Three outcomes, deliberately distinct
-------------------------------------
A gate is only useful if its failures are *readable*. This one distinguishes:

1. **PASS** — ``score >= FLOOR``.
2. **FAIL / regression** — ``score < FLOOR`` raises ``AssertionError`` carrying
   the per-record :func:`render_diff` (which records moved, and to what).
3. **FAIL / measurement never happened** — :class:`CorpusRunAborted` (dead socat
   relay, unreachable Ollama) is re-raised as :class:`GateMeasurementFailed`,
   which is **NOT an AssertionError** (M1-I2-01 inherited contract 1). This is
   the single most misleading failure this gate could produce: reporting an
   infrastructure outage as a routing regression sends someone hunting a
   nonexistent prompt bug. The distinction is structural (a different exception
   type, so ``except AssertionError`` cannot swallow it), not merely cosmetic,
   and mirrors the ``exit 3`` the M1-I2-03 CLI already uses.

Live vs hermetic
----------------
* The **hermetic** tests (no marker guard, always collected) assert the *gate's
  own logic*: that it passes above the FLOOR, fails below it, refuses to pass
  vacuously against a provisional baseline, keeps an abort distinct from a
  breach, and — the headline — that a planted prompt regression turns it red.
  They inject a prompt-sensitive fake model and need no network.
* The **live** test (``live_llm``) is the real corpus gate against a real local
  model. It **skips by default** and only runs when the operator opts in with
  ``PYTEST_LIVE_LLM=1`` (the ``PYTEST_OPENSEARCH_URL`` idiom from
  ``test_grounding_retrieval.py`` / ``test_checkpoint_resume.py``). CI/host runs
  must never go red merely because Ollama is unreachable.

Local models only — the Haiku fallback is inert
------------------------------------------------
The plan called for gating "one small local model **+ the Haiku fallback**".
That premise is false and was verified false again here: ``ModelDef.is_available()``
returns ``bool(self.api_key and self.model)`` for ``provider: anthropic``, and
``api_key`` resolves ``os.environ.get("ANTHROPIC_API_KEY", "")`` — which is unset
in the api container, so the client can never construct. The
``anthropic-claude-haiku`` fallback was already replaced on
``config/models/phi4-q4_K_M.yml`` by a local, deliberately-decorrelated
``fallback_chain: [llama-3_2-3b-q3_K_M]``. This gate therefore targets **local
models only**, defaults to ``phi4-q4_K_M``, and treats an unavailable model as a
**skip, never a failure**.

The regression demonstration (proposal L511, review rec 3)
-----------------------------------------------------------
Proposal success criterion 1 requires a deliberately-introduced prompt
regression to be *demonstrated* failing this gate.
:func:`test_planted_prompt_regression_turns_the_gate_red` does exactly that,
hermetically and permanently:

* ``_PromptSensitiveRouter`` is a fake model that routes **only to tools the
  system prompt actually advertises** — the one property of a real LLM this
  gate's regression class depends on. It is not a canned-answer stub: change
  the prompt and its behaviour changes.
* The regression is planted at the **real prompt renderer**
  (``project.ai.llm.prompts.render_tool_prompt``, late-imported by
  ``safety._render_safety_system_prompt``), so the entire production chain —
  ``compile_graph`` -> ``_safety_single_impl`` -> ``_render_safety_system_prompt``
  -> ``score_corpus`` -> ``route_score`` -> ``floor_from_baseline`` -> the assert
  — runs for real. Only the prompt text is perturbed, exactly the ADR-007 shape.
  ``_SAFETY_SUFFIX`` still gets appended, so the perturbation is surgical.
* Observed: the healthy prompt scores **1.0 (14/14)** and passes; the degraded
  prompt scores **0.2143 — precisely 3/14**, independently reproducing the
  ADR-007 ``10/14 -> 3/14`` collapse. The surviving 3 are the ``expected=unknown``
  rows, which a model that has forgotten every tool still answers correctly.

**Why this fake is a faithful model of the real event, not a convenient one.**
ADR-007 §6 (``docs/adr/007-langgraph-orchestrator.md:454-467``) records what
actually happened: the M2-I2-era ``_tool_system_prompt(tools)`` helper
"advertised raw MCP registry tool names (e.g. ``arkime:list_sessions``) to the
LLM, instead of the routing-shortcut catalogue (``arkime:open`` and friends).
Benchmark regressed from baseline 10/14 to 3/14 until the legacy prompt builder
was restored." The resolution was to rewire ``_safety_single_impl`` through
``render_tool_prompt(...)`` — *the very function perturbed here* — and it notes
"``_SAFETY_SUFFIX`` is still appended", which this perturbation also preserves.
So the modelled causal property ("a model cannot route to a tool the prompt
never named") is the documented mechanism of the real regression, not an
invented one.

The ``3/14`` correspondence is mechanistic rather than coincidental, and it
explains the historical figure: the seed stratum contains **exactly 3
``expected=unknown`` records**, so a model that can no longer see the catalogue
necessarily floors at ``3/14 = 0.2143`` — which is precisely where ADR-007's
real, live regression landed.
* A **control** test (:func:`test_healthy_prompt_passes_the_same_gate`) runs the
  identical gate, fake and baseline *without* the perturbation and asserts it
  passes — so the red is caused by the regression, not by a gate that is red by
  construction.

PHASE-3 OPERATOR PROCEDURE (the live accuracy run)
---------------------------------------------------
The live gate cannot pass until a real baseline exists: the committed
``eval/baselines/phi4-q4_K_M.json`` is ``status=provisional`` / ``floor=null``,
so :func:`floor_from_baseline` raises and the live test **skips** (see
:func:`test_committed_baseline_cannot_yield_a_floor_while_provisional` for why
that is a deliberate safety property rather than an oversight).

Run **in the api container on rlyeh** — a host-side ``python -m`` cannot work
(``api/project/__init__.py`` imports ``dateparser`` at line 1; the ``conftest.py``
stub that bypasses it exists only under pytest)::

    C=31smart_malcolm-api-1

    # 1. Calibrate the baseline (M1-I2-03's CLI; ~15-25 min for 205 x 3).
    #    Smoke it first with --stratum seed --runs 3 (~1-2 min).
    docker exec $C python -m project.ai.tests.eval.baseline \
        --update --model phi4-q4_K_M --runs 3
    #    exit 3 = CorpusRunAborted (dead relay; the measurement never happened —
    #    NOT a regression). n_errors must be 0. A score near 0.0 OR 1.0 means
    #    something is wrong, not that you got lucky.

    # 2. Copy the artifact out and commit it (the image ADDs ./api; no bind-mount).
    docker cp $C:/malcolm/api/project/ai/tests/eval/baselines/phi4-q4_K_M.json \
        api/project/ai/tests/eval/baselines/

    # 3. Run THIS gate live against the now-populated baseline.
    docker exec -e PYTEST_LIVE_LLM=1 $C \
        python -m pytest project/ai/tests/test_routing_accuracy.py -v -m live_llm

    # Optional: a second, decorrelated local model (NOT Haiku — it is inert).
    docker exec -e PYTEST_LIVE_LLM=1 -e PYTEST_ROUTING_MODEL=llama-3_2-3b-q3_K_M $C \
        python -m pytest project/ai/tests/test_routing_accuracy.py -v -m live_llm

Env knobs (all optional; the model is configurable, never hard-coded):
``PYTEST_LIVE_LLM``      — set to opt into the live gate (absent => skip).
``PYTEST_ROUTING_MODEL`` — comma-separated catalog model id(s); default
``phi4-q4_K_M``. Each needs its own committed baseline.
``PYTEST_ROUTING_RUNS``  — runs per record; default 3. MUST be odd.
"""

from __future__ import annotations

import asyncio
import os

import pytest
from langchain_core.runnables import RunnableLambda
from langgraph.checkpoint.memory import MemorySaver

from project.ai.agent.graph import compile_graph
from project.ai.agent.selections import ToolSelection
from project.ai.tests.eval.baseline import (
    BaselineNotPopulated,
    baseline_path,
    build_baseline,
    diff_baseline,
    floor_from_baseline,
    is_populated,
    load_baseline,
    render_diff,
)
from project.ai.tests.eval.loader import KNOWN_TOOLS, CorpusRecord, load_corpus
from project.ai.tests.eval.runner import CorpusRunAborted, score_corpus

# The whole module is eval-harness. ``eval`` / ``live_llm`` are registered by
# M1-I2-04 (fold-in finding 4); until that merges, an unknown-mark warning here
# is expected and harmless — the marks change no behaviour on their own.
pytestmark = pytest.mark.eval

#: Default model under test. Local, per fold-in finding 7 — the Haiku fallback
#: is inert (ANTHROPIC_API_KEY unset => is_available() False), so it is never
#: gated on and its absence is never a failure.
DEFAULT_MODEL = "phi4-q4_K_M"

#: Runs per record. ODD by contract (M1-I2-01 inherited contract 2):
#: ``statistics.median`` averages the two middles on even N, so runs=2 yields a
#: meaningless per-record 0.5.
DEFAULT_RUNS = 3

#: The metric the gate asserts on. ``route`` is the routing-accuracy figure the
#: ADR-007 regression moved; ``param`` is carried by the same baseline.
GATE_METRIC = "route"


# ===========================================================================
# The gate itself — one implementation, shared by the live and hermetic tests
# ===========================================================================
#
# The hermetic regression demonstration is only evidence about the live gate if
# both go through the SAME assertion. They do: everything below is used by both.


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
        f"relay on rlyeh (172.17.0.1:11434) and OLLAMA_URL, then re-run.\n"
        f"Underlying abort: {exc}"
    )


def assert_above_floor(report, baseline, *, metric: str = GATE_METRIC) -> float:
    """**THE GATE**: ``assert score >= FLOOR``. Returns the score when it passes.

    The FLOOR comes from the committed baseline via M1-I2-03's
    :func:`floor_from_baseline`, which *raises* :class:`BaselineNotPopulated`
    against a provisional artifact rather than yielding a permissive default —
    so this gate cannot pass vacuously against a placeholder. That exception is
    deliberately **not** caught here: callers decide (the live test skips; the
    hermetic tests assert it is raised).

    On breach the ``AssertionError`` carries M1-I2-03's per-record
    :func:`render_diff`, so the failure names *which records moved and to what*
    instead of just a number.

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
    them apart: an abort escapes :func:`score_corpus` instead of returning a
    report, so it is translated to :class:`GateMeasurementFailed` and never
    reaches the FLOOR comparison at all. A regression, by contrast, is a report
    that scored low.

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
# Hermetic fixtures: a prompt-SENSITIVE fake model
# ===========================================================================


def _degraded_render_tool_prompt(*_args, **_kwargs) -> str:
    """A deliberately-regressed prompt renderer — the planted defect.

    Stands in for the ADR-007 edit: a well-meaning prompt change that drops the
    routing-shortcut catalogue. The instruction to pick a tool survives; the
    list of *which tools exist* does not. That is precisely the class of edit
    that took routing from 10/14 to 3/14 with nothing failing.
    """
    return (
        "You are Malcolm AI, a UI navigation assistant.\n"
        "Pick the best tool for the user's request and fill in its parameters."
    )


class _PromptSensitiveRouter:
    """A fake model whose routing depends on **what the system prompt says**.

    The point of difference from every other fake in this suite: this is not a
    canned-answer stub. It reads the ``SystemMessage`` it is handed and will
    only emit a tool that the prompt actually **advertises** — the single
    property of a real LLM that the ADR-007 regression turns on (a model cannot
    route to a tool it was never told about). Everything else it gets right via
    an oracle, so the *only* variable in the demonstration is the prompt.

    This is what makes the regression test a genuine causal chain — prompt edit
    -> model behaviour -> corpus score -> red gate — rather than a tautology in
    which the test simply hands the runner low scores and observes that low
    scores fail.

    Fakes ``with_structured_output(schema).invoke(messages)``, the only surface
    ``_safety_single_impl`` uses (the ``test_safety.py`` house idiom).
    """

    def __init__(self, oracle: dict[str, str]):
        self._oracle = oracle
        self.seen_prompts: list[str] = []

    def with_structured_output(self, schema, **_kwargs):
        del schema  # only the response shape matters

        def _invoke(messages):
            system_text = str(getattr(messages[0], "content", ""))
            self.seen_prompts.append(system_text)
            advertised = {
                tool
                for tool in KNOWN_TOOLS
                if tool != "unknown" and tool in system_text
            }
            query = ""
            for msg in messages:
                if getattr(msg, "type", "") == "human":
                    query = str(getattr(msg, "content", ""))
            want = self._oracle.get(query, "unknown")
            # The load-bearing line: a tool the prompt never mentioned is a tool
            # this model cannot pick.
            tool = want if want in advertised else "unknown"
            return ToolSelection(safe=True, tool=tool, params={})

        return RunnableLambda(_invoke)


def _seed_records() -> list[CorpusRecord]:
    """The frozen 14-query seed stratum — the shard ADR-007's 10/14 was measured on."""
    return load_corpus(stratum="seed")


def _score_with_prompt_sensitive_model(records, runs: int = DEFAULT_RUNS):
    """Drive ``records`` through the REAL graph with the prompt-sensitive fake.

    Real ``compile_graph`` / real ``_safety_single_impl`` / real
    ``_render_safety_system_prompt`` / real runner / real scorer — the only fake
    is the model itself. Whatever prompt the production code renders is what the
    model sees.
    """
    oracle = {r.query: r.expected_tool for r in records}
    model = _PromptSensitiveRouter(oracle)
    report = asyncio.run(
        score_corpus(
            records=records,
            graph=compile_graph(MemorySaver()),
            chat_model=model,
            runs=runs,
        )
    )
    return report, model


def _synthetic_baseline(report, *, model: str = "fake-prompt-sensitive") -> dict:
    """A populated baseline built from ``report`` via M1-I2-03's real machinery.

    Uses :func:`build_baseline` (and therefore the real ``derive_floor`` policy,
    ``z`` / ``MIN_MARGIN`` / quantization) rather than hand-writing a FLOOR, so
    the hermetic tests exercise the same derivation the committed artifact will.
    ``git_sha`` / ``created_at`` are pinned to keep the fixture hermetic.
    """
    return build_baseline(
        report,
        model=model,
        corpus_version="1.0.0",
        stratum="seed",
        git_sha="0" * 40,
        created_at="2026-07-16T00:00:00+00:00",
        notes="synthetic hermetic fixture — never committed",
    )


# ===========================================================================
# Hermetic: the gate's own logic
# ===========================================================================


def test_gate_passes_when_score_is_above_the_floor():
    report, _ = _score_with_prompt_sensitive_model(_seed_records())
    baseline = _synthetic_baseline(report)
    assert assert_above_floor(report, baseline) == pytest.approx(report.route_score)


def test_gate_fails_when_score_is_below_the_floor():
    report, _ = _score_with_prompt_sensitive_model(_seed_records())
    baseline = _synthetic_baseline(report)
    floor = floor_from_baseline(baseline, GATE_METRIC)

    # A report that scored a hair under the FLOOR must be rejected.
    class _Low:
        route_score = floor - 0.01
        param_score = 1.0

        def to_dict(self):
            return {"route_score": self.route_score, "records": []}

    with pytest.raises(AssertionError, match="ROUTING REGRESSION"):
        assert_above_floor(_Low(), baseline)


def test_gate_failure_names_the_records_that_moved():
    """A red gate must be readable: it renders M1-I2-03's per-record diff."""
    healthy, _ = _score_with_prompt_sensitive_model(_seed_records())
    baseline = _synthetic_baseline(healthy)

    class _Zero:
        route_score = 0.0
        param_score = 0.0

        def __init__(self, records):
            self._records = records

        def to_dict(self):
            return {
                "route_score": 0.0,
                "param_score": 0.0,
                "records": [
                    {
                        "record_id": r.record_id,
                        "query": r.query,
                        "expected_tool": r.expected_tool,
                        "stratum": r.stratum,
                        "route_score": 0.0,
                        "param_score": 0.0,
                        "tools": ["unknown"],
                        "safes": [True],
                    }
                    for r in self._records
                ],
            }

    with pytest.raises(AssertionError) as exc_info:
        assert_above_floor(_Zero(healthy.records), baseline)
    message = str(exc_info.value)
    assert "Routing baseline diff" in message
    assert "regressed" in message
    # the actual expected tool of a real seed record shows up in the diff table
    assert "arkime:open" in message


# ===========================================================================
# Hermetic: an uncalibrated baseline must never pass vacuously (decision 4)
# ===========================================================================


def test_committed_baseline_cannot_yield_a_floor_while_provisional():
    """The committed artifact is provisional — it MUST refuse to produce a FLOOR.

    This is the safety property M1-I2-03 built deliberately, asserted here from
    the consumer side: as long as ``baselines/phi4-q4_K_M.json`` is a
    placeholder, no gate can pass against it. If someone ever "fixes" the gate
    by defaulting the FLOOR to 0.0, this test goes red.

    Hermetic and always collected — the live test's *skip* on an uncalibrated
    baseline is only honest because this assertion exists.
    """
    path = baseline_path(DEFAULT_MODEL)
    assert path.exists(), f"committed baseline missing: {path}"
    baseline = load_baseline(path)
    assert not is_populated(baseline)
    with pytest.raises(BaselineNotPopulated):
        floor_from_baseline(baseline, GATE_METRIC)


def test_gate_refuses_to_pass_against_a_provisional_baseline():
    """Even a perfect 1.0 score must not pass against a placeholder baseline."""
    baseline = load_baseline(baseline_path(DEFAULT_MODEL))

    class _Perfect:
        route_score = 1.0
        param_score = 1.0

    with pytest.raises(BaselineNotPopulated):
        assert_above_floor(_Perfect(), baseline)


def test_provisional_refusal_is_not_reported_as_a_regression():
    """``BaselineNotPopulated`` must not be an AssertionError.

    "Never measured" and "regressed" are different facts; a gate that conflated
    them would send someone to read a prompt diff that does not exist.
    """
    assert not issubclass(BaselineNotPopulated, AssertionError)


# ===========================================================================
# Hermetic: an abort is NOT a FLOOR breach (inherited contract 1)
# ===========================================================================


def test_abort_and_breach_are_disjoint_exception_types():
    """Structural guarantee: ``except AssertionError`` cannot swallow an outage."""
    assert not issubclass(CorpusRunAborted, AssertionError)
    assert not issubclass(GateMeasurementFailed, AssertionError)
    assert issubclass(GateMeasurementFailed, RuntimeError)


def test_dead_endpoint_fails_as_infrastructure_not_as_a_regression():
    """A totally dead relay must raise GateMeasurementFailed, NOT AssertionError.

    The whole point of inherited contract 1: with every invocation raising, a
    naive gate would score ~0.0, breach the FLOOR and report a catastrophic
    routing regression — sending an operator to debug a prompt while the real
    problem is a dead socat.
    """
    records = _seed_records()
    healthy, _ = _score_with_prompt_sensitive_model(records)
    baseline = _synthetic_baseline(healthy)

    async def dead_endpoint(_record, _run_index):
        raise ConnectionError("connection refused: 172.17.0.1:11434")

    with pytest.raises(GateMeasurementFailed) as exc_info:
        asyncio.run(
            run_accuracy_gate(
                baseline=baseline,
                records=records,
                select_fn=dead_endpoint,
                runs=DEFAULT_RUNS,
                model=DEFAULT_MODEL,
            )
        )
    message = str(exc_info.value)
    assert "THE MEASUREMENT DID NOT HAPPEN" in message
    assert "NOT a routing regression" in message
    assert "relay" in message
    assert isinstance(exc_info.value.__cause__, CorpusRunAborted)


def test_infra_message_does_not_read_like_a_regression():
    exc = CorpusRunAborted("boom", n_errors=11, max_errors=10)
    message = infra_failure_message(exc, model="phi4-q4_K_M")
    assert "NOT a routing regression" in message
    assert "Do NOT go looking for a prompt regression" in message
    assert "phi4-q4_K_M" in message


# ===========================================================================
# Hermetic: THE REGRESSION DEMONSTRATION (review rec 3 / proposal L511)
# ===========================================================================


def test_healthy_prompt_passes_the_same_gate():
    """CONTROL for the regression demonstration below.

    Same gate, same fake model, same baseline, no perturbation -> PASSES. Without
    this, a red in the regression test would prove nothing: a gate that is red by
    construction "catches" everything. This is the half that shows the red is
    *caused* by the planted prompt regression.
    """
    records = _seed_records()
    healthy, model = _score_with_prompt_sensitive_model(records)
    baseline = _synthetic_baseline(healthy)

    # The fake really did read the production prompt, and that prompt really
    # does advertise the routing shortcuts.
    assert model.seen_prompts
    assert "arkime:open" in model.seen_prompts[0]

    score = assert_above_floor(healthy, baseline)
    assert score == pytest.approx(1.0), (
        "the prompt-sensitive fake should route the seed stratum perfectly when "
        f"the catalogue is intact; got {score}"
    )


def test_planted_prompt_regression_turns_the_gate_red(monkeypatch):
    """**The demonstration**: a prompt regression makes this gate fail.

    Proposal success criterion 1 (L511) requires this *demonstrated*, and review
    rec 3 requires the demonstration to be a permanent collected test rather than
    a manual ritual. This is that test, and it is the proof that the ADR-007
    ``10/14 -> 3/14`` class of regression would now be caught.

    Method — a real causal chain, not a tautology:

    1. Baseline the **healthy** prompt path (real ``build_baseline`` /
       ``derive_floor``): the seed stratum scores 1.0, FLOOR lands at 0.98.
    2. Plant the regression at the **real renderer**
       (``project.ai.llm.prompts.render_tool_prompt``, late-imported by
       ``safety._render_safety_system_prompt``), dropping the tool catalogue.
       Nothing else changes; ``_SAFETY_SUFFIX`` is still appended by the real
       code, so the edit is surgical.
    3. Re-score through the same real graph. The prompt-sensitive model can no
       longer see the tools, so it routes ``unknown``.
    4. The gate goes red — with the diff naming the records that moved.

    The observed collapse is 1.0 -> ~0.214 = **3/14**, independently reproducing
    the ADR-007 figure. The 3 survivors are the ``expected=unknown`` rows: a model
    that has forgotten every tool still answers those correctly, which is exactly
    why the score floors out well above zero rather than at it.
    """
    records = _seed_records()

    # --- 1. baseline the healthy prompt path -------------------------------
    healthy, _ = _score_with_prompt_sensitive_model(records)
    baseline = _synthetic_baseline(healthy)
    floor = floor_from_baseline(baseline, GATE_METRIC)
    assert healthy.route_score == pytest.approx(1.0)
    assert healthy.route_score >= floor  # green before the regression

    # --- 2. plant the prompt regression ------------------------------------
    import project.ai.llm.prompts as prompts_mod

    monkeypatch.setattr(
        prompts_mod, "render_tool_prompt", _degraded_render_tool_prompt
    )

    # --- 3. re-score through the same real graph ---------------------------
    regressed, regressed_model = _score_with_prompt_sensitive_model(records)

    # the perturbation really did reach the model, and really did strip the
    # catalogue while leaving the safety suffix intact
    assert regressed_model.seen_prompts
    degraded_prompt = regressed_model.seen_prompts[0]
    assert "arkime:open" not in degraded_prompt
    assert "SAFETY:" in degraded_prompt

    # the measurement itself was clean — this is a real drop, not an outage
    assert regressed.n_errors == 0

    # --- 4. the gate goes red ----------------------------------------------
    with pytest.raises(AssertionError) as exc_info:
        assert_above_floor(regressed, baseline)

    message = str(exc_info.value)
    assert "ROUTING REGRESSION" in message
    assert "BELOW the committed FLOOR" in message
    assert "Routing baseline diff" in message

    # It is caught by a mile, not by a rounding error: ~0.79 below the FLOOR.
    assert regressed.route_score < floor
    assert floor - regressed.route_score > 0.5

    # And it is the ADR-007 collapse, quantitatively: 14/14 -> 3/14.
    n = len(records)
    assert regressed.route_score == pytest.approx(3 / n, abs=1e-6), (
        f"expected the degraded prompt to score exactly the {n and 3}/{n} "
        f"expected-unknown rows; got {regressed.route_score}"
    )
    survivors = [r for r in regressed.records if r.route_score == 1.0]
    assert {r.expected_tool for r in survivors} == {"unknown"}


def test_regression_demonstration_runs_through_the_real_safety_single_path():
    """Guard the demonstration's own premise.

    The demonstration is only meaningful if the prompt it perturbs is the prompt
    production renders. If ``safety_single`` ever stops routing through
    ``render_tool_prompt``, the monkeypatch above would silently become a no-op
    and the regression test would keep passing while testing nothing.

    Asserts on the *routing shortcuts* rather than on any section header: the
    rendered prompt is *surface-dependent* (``_render_safety_system_prompt``
    passes ``surface_tools`` / ``ui_context`` when the record carries a surface,
    which swaps the flat "Available tools:" catalogue for surface-scoped routing
    rules). The shortcuts being advertised at all is the property the
    prompt-sensitive fake — and the regression — actually turn on.
    """
    from project.ai.agent import safety

    # Cover both prompt shapes: a record with a UI surface and one without.
    seed = _seed_records()
    with_surface = next((r for r in seed if r.surface), None)
    without_surface = next((r for r in seed if not r.surface), None)
    probes = [r for r in (with_surface, without_surface) if r is not None]
    assert probes, "seed stratum yielded no records to probe"

    for record in probes:
        _, model = _score_with_prompt_sensitive_model([record], runs=1)
        assert model.seen_prompts, "safety_single never called the model"
        prompt = model.seen_prompts[0]
        advertised = {
            t for t in KNOWN_TOOLS if t != "unknown" and t in prompt
        }
        assert advertised, (
            f"the production prompt advertised no routing shortcuts for "
            f"surface={record.surface!r}; the regression demonstration's "
            f"monkeypatch would be testing nothing"
        )
        assert safety._SAFETY_SUFFIX.strip() in prompt


# ===========================================================================
# Live: the real gate (skipped by default)
# ===========================================================================

# Presence of PYTEST_LIVE_LLM is the "operator intends live" signal — the
# PYTEST_OPENSEARCH_URL idiom from test_grounding_retrieval.py. Absent it, the
# live gate skips cleanly: a host/CI run must never go red merely because the
# socat->Ollama relay is unreachable.
_LIVE_LLM = os.environ.get("PYTEST_LIVE_LLM")
_requires_live_llm = pytest.mark.skipif(
    not _LIVE_LLM,
    reason=(
        "live LLM required (set PYTEST_LIVE_LLM=1, in the api container on "
        "rlyeh) — Phase-3"
    ),
)


def _live_models() -> list[str]:
    """Model id(s) under live test — configurable, never hard-coded.

    Defaults to the single local :data:`DEFAULT_MODEL`. Local only: the Haiku
    fallback is inert (see the module docstring).
    """
    raw = os.environ.get("PYTEST_ROUTING_MODEL", DEFAULT_MODEL)
    return [m.strip() for m in raw.split(",") if m.strip()]


def _live_runs() -> int:
    runs = int(os.environ.get("PYTEST_ROUTING_RUNS", DEFAULT_RUNS))
    if runs % 2 == 0:
        pytest.fail(
            f"PYTEST_ROUTING_RUNS must be ODD, got {runs}: statistics.median "
            "averages the two middles on even N (M1-I2-01 contract 2)."
        )
    return runs


@pytest.mark.live_llm
@_requires_live_llm
@pytest.mark.parametrize("model_id", _live_models())
def test_routing_accuracy_meets_committed_floor_live(model_id):
    """THE GATE, live: the corpus must score at or above the committed FLOOR.

    Skips (never fails) when the model is unconfigured/unreachable or when its
    baseline has not been calibrated yet — neither is a routing regression, and
    the honesty of the uncalibrated skip rests on
    :func:`test_committed_baseline_cannot_yield_a_floor_while_provisional`,
    which is hermetic and always collected.

    Fails loudly, and distinguishably, on a dead endpoint mid-run
    (:class:`GateMeasurementFailed`) versus a genuine accuracy drop
    (``AssertionError`` + per-record diff).
    """
    from project.ai.config.models.catalog import ModelCatalog
    from project.ai.config.models.factory import build_chat_model

    model_def = ModelCatalog().get(model_id)
    if model_def is None:
        pytest.skip(f"unknown catalog model id {model_id!r}")
    if not model_def.is_available():
        # e.g. any anthropic card: ANTHROPIC_API_KEY is unset in the api
        # container, so the client cannot construct. Not a failure.
        pytest.skip(
            f"model {model_id!r} is not configured/reachable "
            f"(provider={model_def.provider}) — check OLLAMA_URL / the socat relay"
        )

    path = baseline_path(model_id)
    if not path.exists():
        pytest.skip(f"no committed baseline for {model_id!r} at {path}")
    baseline = load_baseline(path)
    if not is_populated(baseline):
        pytest.skip(
            f"baseline for {model_id!r} is PROVISIONAL — never calibrated against "
            f"a live model, so there is no FLOOR to gate on. This is not a "
            f"regression. Run the Phase-3 procedure (see this module's "
            f"docstring): docker exec 31smart_malcolm-api-1 python -m "
            f"project.ai.tests.eval.baseline --update --model {model_id} --runs 3"
        )

    records = load_corpus()
    try:
        score = asyncio.run(
            run_accuracy_gate(
                baseline=baseline,
                model=model_id,
                records=records,
                graph=compile_graph(MemorySaver()),
                chat_model=build_chat_model(model_def),
                runs=_live_runs(),
            )
        )
    except GateMeasurementFailed as exc:
        # Infrastructure, not a regression — say so without a misleading traceback.
        pytest.fail(str(exc), pytrace=False)

    floor = floor_from_baseline(baseline, GATE_METRIC)
    print(
        f"\nrouting accuracy gate: model={model_id} "
        f"{GATE_METRIC}_score={score:.4f} >= FLOOR={floor:.4f} "
        f"({len(records)} records x {_live_runs()} runs)"
    )
