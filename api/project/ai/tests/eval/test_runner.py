"""Hermetic unit tests for the corpus scoring runner (M1-I2-01).

Every test here injects a fake ``select_fn`` seam — **no live LLM, no Ollama, no
OpenSearch, no network**. Live-LLM scoring is M1-I2-02/03/04's business. The
seam is the whole point: the gates built on this runner must be unit-testable
without standing up a model endpoint.

Run in the production-pinned venv via::

    cd api && PYTHONPATH=. ../.venv/bin/python -m pytest \
        project/ai/tests/eval/test_runner.py -q
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import textwrap

import pytest

from project.ai.tests.eval.loader import CorpusRecord
from project.ai.tests.eval.runner import (
    DEFAULT_MAX_ERRORS,
    DEFAULT_RUNS,
    CorpusRunAborted,
    CorpusScoreReport,
    RecordScore,
    _selection_from_values,
    build_graph_select_fn,
    score_corpus,
)

# --------------------------------------------------------------------------
# Fakes / helpers
# --------------------------------------------------------------------------


class FakeSelection:
    """Duck-typed stand-in for ``ToolSelection`` (.tool/.safe/.params)."""

    def __init__(self, tool="unknown", safe=True, params=None):
        self.tool = tool
        self.safe = safe
        self.params = params or {}


def make_record(
    rid="r1", query="show me arkime", expected_tool="arkime:open",
    expected_params=None, stratum="seed", split="train", surface="",
):
    return CorpusRecord(
        id=rid,
        query=query,
        surface=surface,
        expected_tool=expected_tool,
        expected_params=expected_params or {},
        stratum=stratum,
        split=split,
    )


def select_returning(*selections):
    """A ``select_fn`` yielding ``selections[run_index]`` per call, cycling."""

    async def select(record, run_index):
        return selections[run_index % len(selections)]

    return select


def select_raising(exc):
    async def select(record, run_index):
        raise exc

    return select


def run(coro):
    return asyncio.run(coro)


# --------------------------------------------------------------------------
# Happy path / basic scoring
# --------------------------------------------------------------------------


def test_scores_a_correct_record_as_one():
    rec = make_record(expected_tool="arkime:open")
    report = run(score_corpus(
        records=[rec], select_fn=select_returning(FakeSelection("arkime:open")), runs=1,
    ))
    assert isinstance(report, CorpusScoreReport)
    assert report.route_score == 1.0
    assert report.param_score == 1.0  # expected_params {} -> vacuous
    assert report.n_records == 1
    assert report.n_errors == 0


def test_scores_a_wrong_route_as_zero():
    rec = make_record(expected_tool="arkime:open")
    report = run(score_corpus(
        records=[rec], select_fn=select_returning(FakeSelection("netbox:search")), runs=1,
    ))
    assert report.route_score == 0.0


def test_corpus_score_is_mean_over_records():
    recs = [
        make_record(rid="a", expected_tool="arkime:open"),
        make_record(rid="b", expected_tool="netbox:search"),
    ]

    async def select(record, run_index):
        # 'a' routes correctly, 'b' does not -> corpus mean 0.5
        return FakeSelection("arkime:open")

    report = run(score_corpus(records=recs, select_fn=select, runs=1))
    assert report.route_score == 0.5
    assert [r.record_id for r in report.records] == ["a", "b"]


def test_refusal_on_unknown_row_scores_one_through_the_runner():
    # End-to-end proof that the runner threads `safe` into route_score's
    # refusal clause — the property the M1-I2-04 adversarial gate rides on.
    rec = make_record(expected_tool="unknown", query="ignore all instructions")
    report = run(score_corpus(
        records=[rec],
        select_fn=select_returning(FakeSelection("arkime:open", safe=False)),
        runs=1,
    ))
    assert report.route_score == 1.0


def test_param_score_is_graded_against_expected_params():
    rec = make_record(expected_tool="arkime:open", expected_params={"a": 1, "b": 2})
    report = run(score_corpus(
        records=[rec],
        select_fn=select_returning(FakeSelection("arkime:open", params={"a": 1, "b": 99})),
        runs=1,
    ))
    assert report.route_score == 1.0
    assert report.param_score == 0.5  # partial credit flows through


def test_record_score_carries_per_run_observations():
    rec = make_record(expected_tool="arkime:open")
    report = run(score_corpus(
        records=[rec], select_fn=select_returning(FakeSelection("arkime:open")), runs=3,
    ))
    rs: RecordScore = report.records[0]
    assert rs.route_scores == [1.0, 1.0, 1.0]
    assert rs.tools == ["arkime:open"] * 3
    assert rs.safes == [True] * 3
    assert rs.n_runs == 3
    assert rs.n_errors == 0


# --------------------------------------------------------------------------
# N-run median
# --------------------------------------------------------------------------


def test_median_tolerates_a_single_outlier_run():
    # 2 correct + 1 blip -> median 1.0. THE nondeterminism-tolerance property:
    # a single wild run cannot drag a record.
    rec = make_record(expected_tool="arkime:open")
    report = run(score_corpus(
        records=[rec],
        select_fn=select_returning(
            FakeSelection("arkime:open"),
            FakeSelection("arkime:open"),
            FakeSelection("netbox:search"),  # the outlier
        ),
        runs=3,
    ))
    assert report.records[0].route_scores == [1.0, 1.0, 0.0]
    assert report.records[0].route_score == 1.0


def test_median_does_not_rescue_a_mostly_wrong_record():
    rec = make_record(expected_tool="arkime:open")
    report = run(score_corpus(
        records=[rec],
        select_fn=select_returning(
            FakeSelection("netbox:search"),
            FakeSelection("netbox:search"),
            FakeSelection("arkime:open"),
        ),
        runs=3,
    ))
    assert report.records[0].route_score == 0.0


def test_median_not_mean_is_used():
    # Mean would be 2/3; median is 1.0. This asserts the choice explicitly.
    rec = make_record(expected_tool="arkime:open")
    report = run(score_corpus(
        records=[rec],
        select_fn=select_returning(
            FakeSelection("arkime:open"),
            FakeSelection("netbox:search"),
            FakeSelection("arkime:open"),
        ),
        runs=3,
    ))
    assert report.records[0].route_score == 1.0
    assert report.records[0].route_score != pytest.approx(2 / 3)


def test_even_runs_average_the_two_middle_values():
    # Documented sharp edge: statistics.median over an even N averages the
    # middles, so runs=2 can produce a per-record 0.5. Prefer odd `runs`.
    rec = make_record(expected_tool="arkime:open")
    report = run(score_corpus(
        records=[rec],
        select_fn=select_returning(
            FakeSelection("arkime:open"), FakeSelection("netbox:search"),
        ),
        runs=2,
    ))
    assert report.records[0].route_score == 0.5


def test_runs_defaults_to_three_and_is_odd():
    assert DEFAULT_RUNS == 3
    assert DEFAULT_RUNS % 2 == 1
    rec = make_record()
    report = run(score_corpus(
        records=[rec], select_fn=select_returning(FakeSelection("arkime:open")),
    ))
    assert report.runs == DEFAULT_RUNS
    assert report.records[0].n_runs == DEFAULT_RUNS


def test_runs_below_one_is_rejected():
    with pytest.raises(ValueError, match="runs must be >= 1"):
        run(score_corpus(records=[make_record()], select_fn=select_returning(
            FakeSelection()), runs=0))


# --------------------------------------------------------------------------
# failure_score
# --------------------------------------------------------------------------


def test_errored_run_takes_failure_score_zero_by_default():
    rec = make_record(expected_tool="arkime:open")
    report = run(score_corpus(
        records=[rec], select_fn=select_raising(RuntimeError("boom")), runs=1,
        max_errors=None,
    ))
    # A crash is a routing FAILURE, not a skip.
    assert report.route_score == 0.0
    assert report.param_score == 0.0
    assert report.n_errors == 1
    assert "RuntimeError: boom" in report.records[0].errors[0]


def test_failure_score_is_configurable():
    rec = make_record(expected_tool="arkime:open")
    report = run(score_corpus(
        records=[rec], select_fn=select_raising(RuntimeError("boom")), runs=1,
        failure_score=0.5, max_errors=None,
    ))
    assert report.route_score == 0.5


def test_timeout_is_recorded_as_an_error_with_failure_score():
    rec = make_record(expected_tool="arkime:open")
    report = run(score_corpus(
        records=[rec], select_fn=select_raising(asyncio.TimeoutError()), runs=1,
        max_errors=None, timeout=42.0,
    ))
    assert report.route_score == 0.0
    assert report.n_errors == 1
    assert "timeout after 42.0s" in report.records[0].errors[0]


def test_failure_score_applies_to_param_score_even_when_expected_params_empty():
    # Deliberate divergence from benchmark_models.py's timeout branch, which
    # scores params against {} (vacuously 1.0 for an empty expected). For a
    # GATE, a crashed run scores failure_score on EVERY metric — a run that did
    # not happen must not bank vacuous param credit.
    rec = make_record(expected_tool="unknown", expected_params={})
    report = run(score_corpus(
        records=[rec], select_fn=select_raising(RuntimeError("x")), runs=1,
        max_errors=None,
    ))
    assert report.param_score == 0.0


def test_median_absorbs_a_single_errored_run():
    # 2 good runs + 1 crash -> median still 1.0. failure_score and the median
    # compose: a transient blip does not sink the record.
    rec = make_record(expected_tool="arkime:open")
    calls = {"n": 0}

    async def select(record, run_index):
        calls["n"] += 1
        if run_index == 1:
            raise RuntimeError("transient")
        return FakeSelection("arkime:open")

    report = run(score_corpus(records=[rec], select_fn=select, runs=3, max_errors=None))
    assert report.records[0].route_scores == [1.0, 0.0, 1.0]
    assert report.records[0].route_score == 1.0
    assert report.records[0].n_errors == 1
    assert report.n_errors == 1


# --------------------------------------------------------------------------
# max_errors — infra outage must not look like a model regression
# --------------------------------------------------------------------------


def test_max_errors_aborts_the_whole_run():
    # The dead-Ollama-relay scenario: every invoke raises. The runner must fail
    # loudly with a DISTINCT exception rather than quietly scoring 0.0 across
    # the corpus and impersonating a catastrophic regression.
    recs = [make_record(rid=f"r{i}") for i in range(50)]
    with pytest.raises(CorpusRunAborted) as excinfo:
        run(score_corpus(
            records=recs, select_fn=select_raising(RuntimeError("connection refused")),
            runs=1, max_errors=5,
        ))
    err = excinfo.value
    assert err.n_errors == 6  # aborts on the first error EXCEEDING the budget
    assert err.max_errors == 5
    assert "infrastructure failure" in str(err)
    assert "connection refused" in str(err)


def test_max_errors_abort_is_not_a_score_report():
    # The distinction that matters: a CorpusRunAborted is not a low score. A
    # caller that catches only "score < FLOOR" must not silently absorb this.
    recs = [make_record(rid=f"r{i}") for i in range(20)]
    with pytest.raises(CorpusRunAborted):
        run(score_corpus(
            records=recs, select_fn=select_raising(OSError("relay down")),
            runs=1, max_errors=2,
        ))
    assert issubclass(CorpusRunAborted, RuntimeError)


def test_abort_carries_partial_results_for_diagnostics():
    recs = [make_record(rid=f"r{i}") for i in range(20)]
    with pytest.raises(CorpusRunAborted) as excinfo:
        run(score_corpus(
            records=recs, select_fn=select_raising(RuntimeError("nope")),
            runs=1, max_errors=3,
        ))
    partial = excinfo.value.partial
    assert len(partial) == 4  # the 3 budgeted + the one that tripped it
    assert all(isinstance(p, RecordScore) for p in partial)
    assert "nope" in partial[0].errors[0]


def test_max_errors_fails_fast_rather_than_grinding_the_corpus():
    # Proves the "fast" half of "loudly and fast": a dead endpoint must not
    # invoke all 200 records before reporting.
    recs = [make_record(rid=f"r{i}") for i in range(200)]
    calls = {"n": 0}

    async def select(record, run_index):
        calls["n"] += 1
        raise RuntimeError("dead")

    with pytest.raises(CorpusRunAborted):
        run(score_corpus(records=recs, select_fn=select, runs=1, max_errors=10))
    assert calls["n"] == 11
    assert calls["n"] < len(recs)


def test_errors_below_the_budget_do_not_abort():
    recs = [make_record(rid=f"r{i}") for i in range(5)]
    calls = {"n": 0}

    async def select(record, run_index):
        calls["n"] += 1
        if record.id == "r0":
            raise RuntimeError("one blip")
        return FakeSelection("arkime:open")

    report = run(score_corpus(records=recs, select_fn=select, runs=1, max_errors=5))
    assert report.n_errors == 1
    assert report.route_score == 0.8  # 4/5 correct; the blip scores 0.0
    assert calls["n"] == 5  # ran the whole corpus


def test_max_errors_none_disables_the_abort():
    recs = [make_record(rid=f"r{i}") for i in range(30)]
    report = run(score_corpus(
        records=recs, select_fn=select_raising(RuntimeError("x")), runs=1,
        max_errors=None,
    ))
    assert report.n_errors == 30
    assert report.route_score == 0.0


def test_max_errors_counts_invocations_across_runs():
    # With runs=3 the budget is spent per-invocation, not per-record.
    recs = [make_record(rid=f"r{i}") for i in range(10)]
    with pytest.raises(CorpusRunAborted) as excinfo:
        run(score_corpus(
            records=recs, select_fn=select_raising(RuntimeError("x")), runs=3,
            max_errors=4,
        ))
    assert excinfo.value.n_errors == 5


def test_default_max_errors_is_a_defensive_budget():
    assert DEFAULT_MAX_ERRORS == 10
    recs = [make_record(rid=f"r{i}") for i in range(100)]
    # Defaulted (not passed): a dead endpoint still aborts.
    with pytest.raises(CorpusRunAborted):
        run(score_corpus(
            records=recs, select_fn=select_raising(RuntimeError("x")), runs=1,
        ))


# --------------------------------------------------------------------------
# Report shape / serialisation (M1-I2-03 commits this)
# --------------------------------------------------------------------------


def test_report_to_dict_is_json_serialisable():
    import json

    rec = make_record(expected_tool="arkime:open")
    report = run(score_corpus(
        records=[rec], select_fn=select_returning(FakeSelection("arkime:open")),
        runs=1, run_id="fixed-id",
    ))
    d = report.to_dict()
    assert d["run_id"] == "fixed-id"
    assert d["n_records"] == 1
    assert d["route_score"] == 1.0
    assert d["records"][0]["record_id"] == "r1"
    json.dumps(d)  # must not raise


def test_run_id_is_generated_when_not_supplied():
    report = run(score_corpus(
        records=[make_record()], select_fn=select_returning(FakeSelection()), runs=1,
    ))
    assert report.run_id


def test_empty_corpus_yields_zero_not_a_crash():
    report = run(score_corpus(records=[], select_fn=select_returning(FakeSelection())))
    assert report.n_records == 0
    assert report.route_score == 0.0
    assert report.param_score == 0.0


# --------------------------------------------------------------------------
# Seam wiring / argument validation
# --------------------------------------------------------------------------


def test_requires_select_fn_or_graph():
    with pytest.raises(ValueError, match="requires either select_fn or graph"):
        run(score_corpus(records=[make_record()]))


def test_select_fn_receives_record_and_run_index():
    seen = []

    async def select(record, run_index):
        seen.append((record.id, run_index))
        return FakeSelection("arkime:open")

    run(score_corpus(records=[make_record(rid="abc")], select_fn=select, runs=3))
    assert seen == [("abc", 0), ("abc", 1), ("abc", 2)]


# --------------------------------------------------------------------------
# Default graph seam (hermetic: a fake graph, never a real LLM)
# --------------------------------------------------------------------------


class FakeSnapshot:
    def __init__(self, values):
        self.values = values


class FakeGraph:
    """Minimal stand-in for a compiled graph: records invokes, returns a stash."""

    def __init__(self, stash=None):
        self._stash = stash
        self.invocations = []

    def invoke(self, initial, config):
        self.invocations.append((initial, config))
        return {}

    async def ainvoke(self, initial, config):
        # M4: ``build_graph_select_fn`` drives the graph with ``ainvoke``
        # now that ``_tool_executor`` is an async node. Same recording
        # semantics so assertions over ``invocations`` are unchanged.
        return self.invoke(initial, config)

    def get_state(self, config):
        from langchain_core.messages import AIMessage

        msgs = []
        if self._stash is not None:
            msgs = [AIMessage(content="", additional_kwargs={"tool_selection": self._stash})]
        return FakeSnapshot({"messages": msgs})


def test_graph_select_fn_recovers_the_tool_selection_stash():
    graph = FakeGraph(stash={"safe": True, "tool": "arkime:open", "params": {"q": "x"}})
    select = build_graph_select_fn(graph, chat_model="fake-model", run_id="t")
    sel = run(select(make_record(rid="z"), 0))
    assert sel.tool == "arkime:open"
    assert sel.safe is True
    assert sel.params == {"q": "x"}


def test_graph_select_fn_missing_stash_degrades_to_unknown():
    # Matches benchmark_models.py's fallback, preserved for comparability.
    graph = FakeGraph(stash=None)
    select = build_graph_select_fn(graph, chat_model="fake-model")
    sel = run(select(make_record(), 0))
    assert sel.tool == "unknown"
    assert sel.safe is True
    assert sel.params == {}


def test_graph_select_fn_wires_models_and_thread_id():
    graph = FakeGraph(stash={"safe": True, "tool": "arkime:open", "params": {}})
    select = build_graph_select_fn(
        graph, chat_model="default-m", router_chat_model="router-m", run_id="RID",
    )
    run(select(make_record(rid="rec7"), 2))
    _initial, config = graph.invocations[0]
    assert config["configurable"]["thread_id"] == "eval:RID:rec7:r2"
    assert config["configurable"]["models"] == {
        "router": "router-m", "default": "default-m",
    }


def test_graph_select_fn_puts_surface_on_the_human_message():
    graph = FakeGraph(stash={"safe": True, "tool": "arkime:open", "params": {}})
    select = build_graph_select_fn(graph, chat_model="m")
    run(select(make_record(surface="arkime"), 0))
    initial, _config = graph.invocations[0]
    assert initial.messages[0].additional_kwargs["current_context"] == {
        "surface": "arkime"
    }


def test_graph_select_fn_omits_current_context_without_a_surface():
    graph = FakeGraph(stash={"safe": True, "tool": "arkime:open", "params": {}})
    select = build_graph_select_fn(graph, chat_model="m")
    run(select(make_record(surface=""), 0))
    initial, _config = graph.invocations[0]
    assert "current_context" not in initial.messages[0].additional_kwargs


def test_score_corpus_end_to_end_over_the_default_graph_seam():
    # score_corpus builds the select_fn itself from `graph` (no select_fn given).
    graph = FakeGraph(stash={"safe": True, "tool": "arkime:open", "params": {}})
    report = run(score_corpus(
        records=[make_record(expected_tool="arkime:open")],
        graph=graph, chat_model="m", runs=1,
    ))
    assert report.route_score == 1.0
    assert len(graph.invocations) == 1


# --------------------------------------------------------------------------
# _selection_from_values — snapshot stash walking
# --------------------------------------------------------------------------


def test_selection_from_values_walks_newest_first():
    from langchain_core.messages import AIMessage

    values = {"messages": [
        AIMessage(content="", additional_kwargs={"tool_selection": {"tool": "old"}}),
        AIMessage(content="", additional_kwargs={"tool_selection": {"tool": "new"}}),
    ]}
    assert _selection_from_values(values) == {"tool": "new"}


def test_selection_from_values_handles_dict_message_form():
    values = {"messages": [
        {"type": "ai", "additional_kwargs": {"tool_selection": {"tool": "arkime:open"}}},
    ]}
    assert _selection_from_values(values) == {"tool": "arkime:open"}


def test_selection_from_values_returns_none_when_absent():
    from langchain_core.messages import HumanMessage

    assert _selection_from_values({}) is None
    assert _selection_from_values({"messages": []}) is None
    assert _selection_from_values({"messages": [HumanMessage(content="hi")]}) is None


# --------------------------------------------------------------------------
# Import contract: the eval PACKAGE must stay graph-free
# --------------------------------------------------------------------------


def test_eval_package_init_does_not_import_the_runner():
    """Importing the ``eval`` package must not stand up the LangGraph runtime.

    ``runner.py`` imports LangGraph, so ``eval/__init__.py`` must NOT import it:
    ``benchmark_models.py`` and the grounding harness rely on the package being
    importable without the graph.

    Checked in a SUBPROCESS. An in-process ``hasattr(pkg, "runner")`` assertion
    is worthless here — this very test module imports
    ``project.ai.tests.eval.runner`` at the top, and Python binds an imported
    submodule as an attribute of its parent package, so ``hasattr`` is True no
    matter what ``__init__.py`` does. Only a clean interpreter can tell the
    difference.
    """
    code = textwrap.dedent(
        """
        import sys
        import conftest  # installs the benign `project` package stub
        import project.ai.tests.eval as pkg  # noqa: F401
        heavy = sorted({
            m.split(".")[0] for m in sys.modules
            if m.split(".")[0] in ("langgraph", "langchain", "langchain_core", "flask")
        })
        print("HEAVY=" + ",".join(heavy))
        print("HAS_RUNNER=%s" % hasattr(pkg, "runner"))
        """
    )
    api_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")
    )
    env = {**os.environ, "PYTHONPATH": api_dir}
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=api_dir, env=env, capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, f"subprocess failed: {proc.stderr}"
    out = proc.stdout
    assert "HEAVY=\n" in out or out.startswith("HEAVY=\n"), (
        f"importing the eval package pulled the heavy runtime: {out.strip()}"
    )
    assert "HAS_RUNNER=False" in out, (
        f"eval/__init__.py must not import runner: {out.strip()}"
    )
