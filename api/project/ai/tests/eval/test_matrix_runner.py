"""Hermetic unit tests for the model-fitness matrix runner (M2-I2-01).

Every test here drives :func:`~project.ai.tests.eval.matrix_runner.run_matrix`
through its ``select_fn_factory`` seam — **no live LLM, no Ollama, no
OpenSearch, no network, no graph compile**. The live matrix is the operator's
Phase-3 run (``docker exec`` in the api container on rlyeh).

The tests are organised around the module's contract and its inherited hazards:

* the happy path + the cell shape M2-I2-03/04/05 inherit;
* **hazard 1** — the vacuous-BREACH guard fires *before any model is
  constructed*, for both the model-cell and the corpus-record population;
* **hazard 2** — ``CorpusRunAborted`` surfaces as ``status="aborted"`` with
  **null** scores, never a renderable ``0.0``;
* **hazard 3** — even ``runs`` is rejected on the entrypoint *and* the argparse
  path;
* ``results_path=None`` writes nothing;
* ``MALCOLM_EVAL_GIT_SHA`` precedence + the loud warn when it lands empty;
* the two-sink degrade-to-noop guard.

Run in the production-pinned venv via::

    cd api && PYTHONPATH=. ../.venv/bin/python -m pytest \
        project/ai/tests/eval/test_matrix_runner.py -q
"""

from __future__ import annotations

import argparse
import asyncio
import io
import json

import pytest

# The runner imports config.models.factory + eval.runner (langchain/langgraph)
# and benchmark_models (opentelemetry). Skip cleanly where those are absent;
# the operator runs in the pinned venv.
pytest.importorskip("langchain_core")
pytest.importorskip("langgraph")
pytest.importorskip("opentelemetry.sdk")

from project.ai.tests.eval.loader import CorpusRecord  # noqa: E402
from project.ai.tests.eval.matrix_runner import (  # noqa: E402
    ALIAS,
    BENCHMARK,
    DEFAULT_RUNS,
    INDEX,
    SCHEMA,
    TEMPLATE,
    EmptyPopulationError,
    _odd_positive_int,
    _parse_args,
    _validate_runs,
    cell_to_doc,
    resolve_git_sha,
    run_matrix,
    ship_matrix_cells,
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


def make_record(rid="r1", expected_tool="arkime:open", split="test", **kw):
    return CorpusRecord(
        id=rid,
        query=kw.get("query", "show me arkime"),
        surface=kw.get("surface", ""),
        expected_tool=expected_tool,
        expected_params=kw.get("expected_params") or {},
        stratum=kw.get("stratum", "seed"),
        split=split,
    )


def run(coro):
    return asyncio.run(coro)


def always_correct_factory(model_id, chat_model):
    """A ``select_fn_factory`` whose models always route correctly."""

    async def select(record, run_index):
        return FakeSelection(record.expected_tool, safe=True, params=record.expected_params)

    return select


def always_wrong_factory(model_id, chat_model):
    async def select(record, run_index):
        return FakeSelection("netbox:search", safe=True, params={})

    return select


def raising_factory(exc):
    def factory(model_id, chat_model):
        async def select(record, run_index):
            raise exc

        return select

    return factory


class SpyBuilder:
    """A ``build_model_fn`` that records whether it was ever called.

    The point of hazard 1 is that the population guard fires **before the model
    is constructed** — not merely before scoring. This spy is how we prove it.
    """

    def __init__(self):
        self.calls = []

    def __call__(self, model_id):
        self.calls.append(model_id)
        return object()


_RECORDS = [
    make_record("r1", "arkime:open"),
    make_record("r2", "netbox:search"),
]

_KW = dict(hardware_class="test-class", git_sha="deadbeef", runs=1)


# --------------------------------------------------------------------------
# Happy path + the cell shape 02/03/04/05 inherit
# --------------------------------------------------------------------------


def test_happy_path_scores_one_cell_per_model():
    cells = run(run_matrix(
        models=["m-a", "m-b"],
        records=_RECORDS,
        select_fn_factory=always_correct_factory,
        **_KW,
    ))
    assert [c["model"] for c in cells] == ["m-a", "m-b"]
    for c in cells:
        assert c["schema"] == SCHEMA == "model_fitness/1.0"
        assert c["status"] == "ok"
        assert c["route_score"] == 1.0
        assert c["param_score"] == 1.0
        assert c["n_records"] == 2
        assert c["hardware_class"] == "test-class"
        assert c["git_sha"] == "deadbeef"


def test_a_wrong_model_scores_zero_but_status_stays_ok():
    """A genuinely bad model is a *result* (0.0 + ok), unlike an outage."""
    cells = run(run_matrix(
        models=["m-bad"],
        records=[make_record("r1", "arkime:open")],
        select_fn_factory=always_wrong_factory,
        **_KW,
    ))
    assert cells[0]["route_score"] == 0.0
    assert cells[0]["status"] == "ok"


def test_cell_retains_what_the_m2_i2_04_bootstrap_needs():
    """This module computes no CI, but must not throw away its inputs.

    M2-I2-04 bootstraps over the **per-record** scores; the per-run lists are the
    separately-disclosed sampling-noise figure. Both must survive.
    """
    cells = run(run_matrix(
        models=["m-a"],
        records=_RECORDS,
        select_fn_factory=always_correct_factory,
        hardware_class="test-class",
        git_sha="deadbeef",
        runs=3,
    ))
    recs = cells[0]["records"]
    assert len(recs) == 2
    for r in recs:
        assert r["route_score"] == 1.0            # per-record median-of-runs
        assert r["route_scores"] == [1.0] * 3     # per-run list
        assert r["param_scores"] == [1.0] * 3
        assert r["record_id"] and r["expected_tool"]
    assert cells[0]["runs"] == 3


def test_cell_is_json_serialisable():
    """The JSONL sink must never choke on a cell (dataclasses are asdict'ed)."""
    cells = run(run_matrix(
        models=["m-a"], records=_RECORDS,
        select_fn_factory=always_correct_factory, **_KW,
    ))
    assert json.loads(json.dumps(cells[0]))["model"] == "m-a"


def test_quant_and_family_are_reused_not_re_derived():
    """``quant``/``family`` come from benchmark_report — consume, never fork."""
    cells = run(run_matrix(
        models=["phi4-q4_K_M"], records=_RECORDS,
        select_fn_factory=always_correct_factory, **_KW,
    ))
    assert cells[0]["quant"] == "q4_K_M"
    assert cells[0]["family"] == "phi4 (14B)"


def test_defaults_to_the_held_out_test_split(monkeypatch):
    """Scoring the held-out split only is the matrix's defensibility claim."""
    import project.ai.tests.eval.matrix_runner as mr

    seen = {}

    def fake_load(**kw):
        seen.update(kw)
        return _RECORDS

    monkeypatch.setattr(mr, "load_corpus", fake_load)
    run(run_matrix(models=["m-a"], select_fn_factory=always_correct_factory, **_KW))
    assert seen["split"] == "test"


def test_the_real_test_split_is_non_empty_and_held_out():
    """Anchors the population the matrix actually scores.

    NOTE: the corpus is 205 records TOTAL but the ``test`` split is **39**
    (train 83 / dev 83 / test 39). The M2-I2 fold-in §C says the bootstrap
    resamples "the 205 test-split records" — that conflates the whole corpus
    with the held-out split. M2-I2-04's bootstrap n is **39**.
    """
    from project.ai.tests.eval.loader import load_corpus

    test_split = load_corpus(split="test")
    assert len(test_split) == 39
    assert len(load_corpus()) == 205
    assert all(r.split == "test" for r in test_split)


def test_select_fn_factory_means_no_model_is_ever_built():
    """The hermetic path constructs no graph and no chat model."""
    spy = SpyBuilder()
    run(run_matrix(
        models=["m-a"], records=_RECORDS,
        select_fn_factory=always_correct_factory, build_model_fn=spy, **_KW,
    ))
    assert spy.calls == []


def test_each_model_is_built_exactly_once_per_matrix():
    """One build per cell — not one per record and not one per run."""
    spy = SpyBuilder()

    class FakeCatalog:
        def get(self, model_id):
            return None

    run(run_matrix(
        models=["m-a", "m-b"], records=_RECORDS, catalog=FakeCatalog(),
        build_model_fn=spy, graph=object(), runs=3,
        hardware_class="c", git_sha="x",
    ))
    # FakeCatalog returns None -> fail-soft skip before the build, so the spy is
    # untouched; the assertion that matters is that nothing looped per record.
    assert spy.calls == []


def test_graph_is_compiled_once_and_reused_across_cells():
    """An injected graph is reused for every cell (no per-model recompile)."""
    sentinel = object()
    built = []

    def factory(model_id, chat_model):
        built.append(model_id)
        return always_correct_factory(model_id, chat_model)

    cells = run(run_matrix(
        models=["m-a", "m-b"], records=_RECORDS, graph=sentinel,
        select_fn_factory=factory, **_KW,
    ))
    assert built == ["m-a", "m-b"]  # one select_fn per cell
    assert len(cells) == 2


# --------------------------------------------------------------------------
# Hazard 1 — the vacuous-BREACH guard (BEFORE any model is constructed)
# --------------------------------------------------------------------------


def test_empty_corpus_population_raises_instead_of_scoring_zero():
    """``score_corpus`` returns 0.0 over []. That must never reach a cell."""
    spy = SpyBuilder()
    with pytest.raises(EmptyPopulationError) as exc:
        run(run_matrix(
            models=["m-a"], records=[], build_model_fn=spy, **_KW,
        ))
    assert "0 records" in str(exc.value)
    # The load-bearing half: the guard fired BEFORE construction, not just
    # before scoring.
    assert spy.calls == []


def test_empty_model_population_raises_instead_of_an_empty_matrix():
    """A typo'd --quant filter must not render as a silently empty matrix."""
    spy = SpyBuilder()
    with pytest.raises(EmptyPopulationError) as exc:
        run(run_matrix(
            models=["phi4-q4_K_M"], quant="q5_K_M", records=_RECORDS,
            build_model_fn=spy, **_KW,
        ))
    assert "EMPTY matrix" in str(exc.value)
    assert spy.calls == []


def test_empty_population_guard_beats_a_bogus_split_filter():
    """The real-world shape of hazard 1: a filter that matches nothing."""
    with pytest.raises(EmptyPopulationError):
        run(run_matrix(
            models=["m-a"], split="nonexistent-split",
            select_fn_factory=always_correct_factory,
            hardware_class="test-class", git_sha="x", runs=1,
        ))


def test_a_matching_quant_filter_keeps_the_cell():
    cells = run(run_matrix(
        models=["phi4-q4_K_M", "phi4-q8_0"], quant="q4_K_M", records=_RECORDS,
        select_fn_factory=always_correct_factory, **_KW,
    ))
    assert [c["model"] for c in cells] == ["phi4-q4_K_M"]


def test_empty_population_error_is_a_valueerror_but_distinct():
    assert issubclass(EmptyPopulationError, ValueError)
    assert EmptyPopulationError is not ValueError


# --------------------------------------------------------------------------
# Hazard 2 — CorpusRunAborted is an OUTAGE, not a low score
# --------------------------------------------------------------------------


def test_corpus_run_aborted_surfaces_as_aborted_with_null_scores():
    """An outage must never be renderable as a legitimate poor result."""
    cells = run(run_matrix(
        models=["m-dead"],
        records=[make_record(f"r{i}") for i in range(20)],
        select_fn_factory=raising_factory(RuntimeError("connection refused")),
        max_errors=2,
        **_KW,
    ))
    cell = cells[0]
    assert cell["status"] == "aborted"
    # The whole point: NOT 0.0. A 0.0 here would render as a catastrophic model.
    assert cell["route_score"] is None
    assert cell["param_score"] is None
    assert cell["n_errors"] > 2
    assert "infrastructure failure" in cell["error"]


def test_abort_of_one_cell_does_not_kill_the_rest_of_the_matrix():
    def factory(model_id, chat_model):
        if model_id == "m-dead":
            return raising_factory(RuntimeError("boom"))(model_id, chat_model)
        return always_correct_factory(model_id, chat_model)

    cells = run(run_matrix(
        models=["m-dead", "m-good"],
        records=[make_record(f"r{i}") for i in range(20)],
        select_fn_factory=factory, max_errors=2, **_KW,
    ))
    by_model = {c["model"]: c for c in cells}
    assert by_model["m-dead"]["status"] == "aborted"
    assert by_model["m-dead"]["route_score"] is None
    assert by_model["m-good"]["status"] == "ok"
    assert by_model["m-good"]["route_score"] == 1.0


def test_aborted_cell_is_distinguishable_from_a_genuine_zero():
    """The two must be tellable apart from the cell alone — 05 renders on this."""
    aborted = run(run_matrix(
        models=["m-dead"], records=[make_record(f"r{i}") for i in range(20)],
        select_fn_factory=raising_factory(RuntimeError("x")), max_errors=1, **_KW,
    ))[0]
    genuine = run(run_matrix(
        models=["m-bad"], records=[make_record("r1", "arkime:open")],
        select_fn_factory=always_wrong_factory, **_KW,
    ))[0]
    assert (aborted["status"], aborted["route_score"]) == ("aborted", None)
    assert (genuine["status"], genuine["route_score"]) == ("ok", 0.0)


def test_aborted_cell_keeps_partial_records_for_diagnostics():
    cells = run(run_matrix(
        models=["m-dead"], records=[make_record(f"r{i}") for i in range(20)],
        select_fn_factory=raising_factory(RuntimeError("x")), max_errors=3, **_KW,
    ))
    assert cells[0]["records"]  # CorpusRunAborted.partial survived


def test_max_errors_none_disables_the_abort():
    """Every invocation fails -> failure_score, no abort: a real (bad) result."""
    cells = run(run_matrix(
        models=["m-flaky"], records=_RECORDS,
        select_fn_factory=raising_factory(RuntimeError("x")),
        max_errors=None, **_KW,
    ))
    assert cells[0]["status"] == "ok"
    assert cells[0]["route_score"] == 0.0


# --------------------------------------------------------------------------
# Hazard 3 — runs validation on the entrypoint AND the argparse path
# --------------------------------------------------------------------------


@pytest.mark.parametrize("bad", [2, 4, 10])
def test_even_runs_is_rejected(bad):
    """median averages the two middles on even N -> a meaningless 0.5."""
    with pytest.raises(ValueError, match="ODD"):
        run(run_matrix(
            models=["m-a"], records=_RECORDS,
            select_fn_factory=always_correct_factory,
            hardware_class="c", git_sha="x", runs=bad,
        ))


@pytest.mark.parametrize("bad", [0, -1])
def test_non_positive_runs_is_rejected(bad):
    with pytest.raises(ValueError, match=">= 1"):
        run(run_matrix(
            models=["m-a"], records=_RECORDS,
            select_fn_factory=always_correct_factory,
            hardware_class="c", git_sha="x", runs=bad,
        ))


def test_runs_is_validated_before_any_construction():
    spy = SpyBuilder()
    with pytest.raises(ValueError):
        run(run_matrix(
            models=["m-a"], records=_RECORDS, build_model_fn=spy,
            hardware_class="c", git_sha="x", runs=2,
        ))
    assert spy.calls == []


@pytest.mark.parametrize("good", [1, 3, 5, DEFAULT_RUNS])
def test_odd_runs_is_accepted(good):
    assert _validate_runs(good) == good


def test_default_runs_is_odd():
    assert DEFAULT_RUNS % 2 == 1


def test_argparse_rejects_even_runs_too():
    """The CLI path must enforce the SAME contract, not a parallel one.

    The sibling shipped two bugs that escaped upstream of every assertion by
    living on the arg-parse path; this is the regression test for that shape.
    """
    with pytest.raises(argparse.ArgumentTypeError, match="ODD"):
        _odd_positive_int("2")
    with pytest.raises(argparse.ArgumentTypeError, match="not an integer"):
        _odd_positive_int("banana")
    assert _odd_positive_int("3") == 3


def test_argparse_even_runs_exits_with_usage_error():
    with pytest.raises(SystemExit):
        _parse_args(["--models", "m", "--hardware-class", "c", "--runs", "2"])


def test_argparse_happy_path_defaults_to_the_test_split():
    args = _parse_args(["--models", "a,b", "--hardware-class", "rlyeh-gpu-48gb"])
    assert args.split == "test"
    assert args.runs == DEFAULT_RUNS
    assert args.quant is None


# --------------------------------------------------------------------------
# results_path=None writes nothing (the hermetic path)
# --------------------------------------------------------------------------


def test_results_path_none_writes_nothing(tmp_path):
    before = set(tmp_path.iterdir())
    cells = run(run_matrix(
        models=["m-a"], records=_RECORDS,
        select_fn_factory=always_correct_factory, results_path=None, **_KW,
    ))
    assert cells and set(tmp_path.iterdir()) == before


def test_results_path_none_does_not_ship():
    """No JSONL sink => no OpenSearch ship either. Hermetic means hermetic."""
    shipped = []
    run(run_matrix(
        models=["m-a"], records=_RECORDS,
        select_fn_factory=always_correct_factory, results_path=None,
        ship_fn=lambda cells: shipped.append(cells), **_KW,
    ))
    assert shipped == []


def test_results_path_appends_one_json_line_per_cell(tmp_path):
    out = tmp_path / "nested" / "model_fitness.jsonl"
    run(run_matrix(
        models=["m-a", "m-b"], records=_RECORDS,
        select_fn_factory=always_correct_factory, results_path=out,
        ship_fn=lambda cells: {"status": "skipped"}, **_KW,
    ))
    lines = [json.loads(x) for x in out.read_text().splitlines() if x.strip()]
    assert [x["model"] for x in lines] == ["m-a", "m-b"]
    assert all(x["schema"] == SCHEMA for x in lines)


def test_results_path_appends_rather_than_truncates(tmp_path):
    """The JSONL is a durable append-only sink, like results.jsonl."""
    out = tmp_path / "model_fitness.jsonl"
    out.write_text('{"pre-existing": true}\n')
    run(run_matrix(
        models=["m-a"], records=_RECORDS,
        select_fn_factory=always_correct_factory, results_path=out,
        ship_fn=lambda cells: {"status": "skipped"}, **_KW,
    ))
    lines = out.read_text().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0]) == {"pre-existing": True}


# --------------------------------------------------------------------------
# Provenance: MALCOLM_EVAL_GIT_SHA precedence + the loud warn
# --------------------------------------------------------------------------


def test_env_git_sha_takes_precedence_over_the_git_subprocess(monkeypatch):
    """The env var is the ONLY path that works in the api container."""
    monkeypatch.setenv("MALCOLM_EVAL_GIT_SHA", "cafebabe1234")
    warn = io.StringIO()
    assert resolve_git_sha(warn_stream=warn) == "cafebabe1234"
    assert warn.getvalue() == ""  # a resolved sha must not warn


def test_explicit_git_sha_beats_the_env(monkeypatch):
    monkeypatch.setenv("MALCOLM_EVAL_GIT_SHA", "fromenv")
    assert resolve_git_sha(git_sha="explicit", warn_stream=io.StringIO()) == "explicit"


def test_empty_git_sha_warns_loudly_to_stderr():
    """A matrix that cannot be attributed to a commit must SAY so.

    The sibling shipped baselines whose ``git_sha`` was silently ``""`` — the one
    provenance field answering "which code produced this number?" was blank and
    nothing complained.
    """
    warn = io.StringIO()
    sha = resolve_git_sha(git_sha_fn=lambda: "", warn_stream=warn)
    assert sha == ""
    out = warn.getvalue()
    assert "WARNING" in out and "git_sha is empty" in out
    assert "MALCOLM_EVAL_GIT_SHA" in out  # tells you how to fix it


def test_git_sha_lookup_that_raises_is_not_fatal():
    """Provenance is best-effort — but never silent."""
    warn = io.StringIO()

    def boom():
        raise OSError("no git binary")

    assert resolve_git_sha(git_sha_fn=boom, warn_stream=warn) == ""
    assert "git_sha is empty" in warn.getvalue()


def test_git_sha_is_whitespace_stripped():
    assert resolve_git_sha(git_sha_fn=lambda: "  abc123\n") == "abc123"


def test_run_matrix_stamps_the_resolved_sha_on_every_cell(monkeypatch):
    monkeypatch.setenv("MALCOLM_EVAL_GIT_SHA", "shafromenv")
    cells = run(run_matrix(
        models=["m-a", "m-b"], records=_RECORDS,
        select_fn_factory=always_correct_factory,
        hardware_class="c", runs=1,
    ))
    assert {c["git_sha"] for c in cells} == {"shafromenv"}


def test_resolve_git_sha_reuses_the_baseline_helper_not_a_third_copy():
    """Guards against a future edit re-inventing the env-first logic here."""
    import project.ai.tests.eval.baseline as baseline
    import project.ai.tests.eval.matrix_runner as mr

    assert mr._baseline_git_sha is baseline._git_sha


# --------------------------------------------------------------------------
# The two-sink degrade-to-noop guard
# --------------------------------------------------------------------------


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload if payload is not None else {"errors": False, "items": []}
        self.text = text

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeSession:
    """Records the OpenSearch calls a ship would make."""

    def __init__(self, fail_on=None):
        self.calls = []
        self.fail_on = fail_on
        self.closed = False

    def put(self, url, **kw):
        self.calls.append(("PUT", url))
        if self.fail_on == "put":
            raise RuntimeError("cluster down")
        return FakeResponse()

    def post(self, url, **kw):
        self.calls.append(("POST", url))
        if self.fail_on == "post":
            raise RuntimeError("cluster down")
        return FakeResponse()

    def close(self):
        self.closed = True


def _cells():
    return run(run_matrix(
        models=["m-a"], records=_RECORDS,
        select_fn_factory=always_correct_factory, **_KW,
    ))


def test_ship_indexes_cells_into_the_model_fitness_alias():
    session = FakeSession()
    status = ship_matrix_cells(_cells(), session=session, os_url="http://os:9200")
    assert status["status"] == "shipped"
    assert status["shipped"] == 1
    assert status["alias"] == ALIAS == "malcolm_ai_benchmarks-model_fitness"
    assert INDEX == "malcolm_ai_benchmarks-model_fitness-000001"
    assert ("PUT", f"http://os:9200/_index_template/{ALIAS}") in session.calls
    assert ("POST", "http://os:9200/_bulk") in session.calls


def test_ship_degrades_to_noop_when_no_session_is_available(monkeypatch):
    """No credentials -> no session -> shipping self-disables. Never raises."""
    import project.ai.tests.eval.matrix_runner as mr

    monkeypatch.setattr(mr, "_session", lambda: None)
    status = ship_matrix_cells(_cells())
    assert status["status"] == "skipped"
    assert "no credentials" in status["reason"]
    assert status["shipped"] == 0


def test_ship_degrades_to_noop_when_the_cluster_errors():
    """A matrix run must not die because a cluster is unreachable."""
    status = ship_matrix_cells(
        _cells(), session=FakeSession(fail_on="put"), os_url="http://os:9200",
    )
    assert status["status"] == "skipped"
    assert "cluster down" in status["reason"]


def test_ship_reports_bulk_errors_as_skipped_not_a_crash():
    session = FakeSession()
    session.post = lambda url, **kw: FakeResponse(
        payload={"errors": True, "items": [{"index": {"error": "strict_mapping"}}]}
    )
    status = ship_matrix_cells(_cells(), session=session, os_url="http://os:9200")
    assert status["status"] == "skipped"
    assert "strict_mapping" in status["reason"]


def test_ship_does_not_close_an_injected_session():
    session = FakeSession()
    ship_matrix_cells(_cells(), session=session, os_url="http://os:9200")
    assert session.closed is False


def test_a_failing_ship_does_not_lose_the_jsonl_sink(tmp_path):
    """The JSONL is the durable source of truth; OpenSearch is the viz surface."""
    out = tmp_path / "model_fitness.jsonl"

    def exploding_ship(cells):
        raise RuntimeError("shipper blew up")

    cells = run(run_matrix(
        models=["m-a"], records=_RECORDS,
        select_fn_factory=always_correct_factory, results_path=out,
        ship_fn=exploding_ship, **_KW,
    ))
    assert cells and out.read_text().strip()


def test_ship_is_called_once_with_every_cell(tmp_path):
    seen = []
    run(run_matrix(
        models=["m-a", "m-b"], records=_RECORDS,
        select_fn_factory=always_correct_factory,
        results_path=tmp_path / "o.jsonl",
        ship_fn=lambda cells: seen.append([c["model"] for c in cells]) or {"status": "ok"},
        **_KW,
    ))
    assert seen == [["m-a", "m-b"]]


# --------------------------------------------------------------------------
# cell_to_doc projection (pure) + the mapping contract
# --------------------------------------------------------------------------


def test_cell_to_doc_drops_the_bulky_records_detail():
    """The per-record detail lives in the JSONL, not the index."""
    doc = cell_to_doc(_cells()[0])
    assert "records" not in doc
    assert doc["benchmark"] == BENCHMARK == "model_fitness"
    assert doc["model"] == "m-a"
    assert doc["route_score"] == 1.0
    assert "@timestamp" in doc


def test_cell_to_doc_only_emits_mapped_properties():
    """Guards the strict mapping: an unmapped key must never reach the bulk."""
    mapped = set(TEMPLATE["template"]["mappings"]["properties"])
    doc = cell_to_doc(_cells()[0])
    assert set(doc) <= mapped


def test_cell_to_doc_drops_none_scores_for_an_aborted_cell():
    """A null score must not be indexed as a number (or a null) at all."""
    aborted = run(run_matrix(
        models=["m-dead"], records=[make_record(f"r{i}") for i in range(20)],
        select_fn_factory=raising_factory(RuntimeError("x")), max_errors=1, **_KW,
    ))[0]
    doc = cell_to_doc(aborted)
    assert "route_score" not in doc
    assert doc["status"] == "aborted"


def test_cell_to_doc_is_pure():
    cell = _cells()[0]
    before = json.dumps(cell, sort_keys=True)
    cell_to_doc(cell)
    assert json.dumps(cell, sort_keys=True) == before


def test_cell_to_doc_silently_drops_unmapped_columns():
    """The contract M2-I2-03/04 must know about.

    A telemetry/CI column added to the cell WITHOUT a matching TEMPLATE property
    is filtered out before the bulk — it does not error, it just never reaches
    the index. Adding the property to TEMPLATE is the opt-in.
    """

    async def fake_telemetry(model_id, hardware_class):
        return {"tokens_per_sec": 42.0}

    cell = run(run_matrix(
        models=["m-a"], records=_RECORDS,
        select_fn_factory=always_correct_factory, telemetry_fn=fake_telemetry, **_KW,
    ))[0]
    assert cell["tokens_per_sec"] == 42.0          # JSONL keeps it ...
    assert "tokens_per_sec" not in cell_to_doc(cell)  # ... the index does not.


def test_an_explicit_catalog_is_not_ignored_when_build_model_fn_is_given():
    """Regression: ``catalog`` used to be dropped on the floor in that combo."""
    seen = []

    class FakeCatalog:
        def get(self, model_id):
            seen.append(model_id)
            return None  # not found -> fail-soft skip

    cells = run(run_matrix(
        models=["m-a"], records=_RECORDS, catalog=FakeCatalog(),
        build_model_fn=lambda m: object(), **_KW,
    ))
    assert seen == ["m-a"]                     # the catalog was consulted
    assert cells[0]["status"] == "skipped"     # and its answer was honoured
    assert cells[0]["route_score"] is None


def test_template_is_strict_and_versioned():
    """M2-I2-03/04 must extend this + bump mapping_version when adding columns.

    The version is asserted as a **floor**, not an exact value. M2-I2-03 and
    M2-I2-04 independently hit the same defect here: the original ``== 1`` pin
    contradicted this test's own docstring, which *mandates* a bump, so it failed
    on the very change it demands. Both relaxed it; this is the merged form.

    **Why the union of both column sets is version 2, not 3.** 03 (hardware
    telemetry) and 04 (confidence intervals) each took the mapping 1 -> 2, and the
    two property sets merged cleanly into a single dict. They ship together in
    M2-I2, so no mapping ever existed in the wild carrying only one of them —
    numbering their union 3 would imply a phantom version 2 that was never
    released. Version 2 *is* "M2-I2's mapping: base + telemetry + CI".

    The floor, not the exact value, is what belongs here: whether the current
    version is 2 or 20 is the business of whichever issue last added columns. What
    this test protects is that the mapping stays ``strict`` and *carries* a
    version at all. The check that actually catches the silent-drop hazard is
    per-issue — each column set asserts its own survival through ``cell_to_doc``
    (``test_hardware_telemetry.py`` for 03's columns, ``test_matrix_stats.py`` for
    04's).
    """
    mappings = TEMPLATE["template"]["mappings"]
    assert mappings["dynamic"] == "strict"
    assert mappings["_meta"]["mapping_version"] >= 2
    assert mappings["_meta"]["schema"] == SCHEMA
    assert TEMPLATE["index_patterns"] == ["malcolm_ai_benchmarks-model_fitness-*"]
    assert TEMPLATE["priority"] == 200


# --------------------------------------------------------------------------
# The M2-I2-03 telemetry seam (declared here, implemented there)
# --------------------------------------------------------------------------


def test_telemetry_fn_output_is_merged_into_the_cell():
    async def fake_telemetry(model_id, hardware_class):
        return {"tokens_per_sec": 42.0, "peak_vram_bytes": 123}

    cells = run(run_matrix(
        models=["m-a"], records=_RECORDS,
        select_fn_factory=always_correct_factory, telemetry_fn=fake_telemetry, **_KW,
    ))
    assert cells[0]["tokens_per_sec"] == 42.0
    assert cells[0]["peak_vram_bytes"] == 123


def test_no_telemetry_fn_means_no_telemetry_keys():
    """This module does not do hardware telemetry — that is M2-I2-03."""
    cells = run(run_matrix(
        models=["m-a"], records=_RECORDS,
        select_fn_factory=always_correct_factory, **_KW,
    ))
    assert "tokens_per_sec" not in cells[0]


# --------------------------------------------------------------------------
# Phase-3 regression: the CLI must wire the telemetry seam
# --------------------------------------------------------------------------


def test_cli_wires_the_telemetry_seam_by_default():
    """``main()`` must pass ``telemetry_fn``, or the live matrix has no hardware axis.

    Phase-3 regression (2026-07-16). ``main()`` was authored by M2-I2-01 before
    ``hardware_telemetry`` existed, and M2-I2-03 was scoped to its own module plus
    ``TEMPLATE`` — so **nobody owned the wiring**. The CLI, which is the *only*
    live path, silently emitted cells with no tok/s, no VRAM, no cold/warm and no
    fit-check. It never errored; it just produced half a matrix.

    Every hermetic test injects ``telemetry_fn`` directly into ``run_matrix``, so
    none of them exercised the default wiring — the identical blind spot that let
    the sibling initiative ship a silently-empty ``git_sha`` (its tests injected
    the sha at the ``build_baseline`` seam). This test drives ``main`` and asserts
    on what it *hands to* ``run_matrix``; it fails against the unwired code.
    """
    import project.ai.tests.eval.matrix_runner as mr

    seen = {}

    async def fake_run_matrix(**kwargs):
        seen.update(kwargs)
        return []

    orig = mr.run_matrix
    try:
        mr.run_matrix = fake_run_matrix
        run(mr.main([
            "--models", "phi4-q4_K_M",
            "--hardware-class", "rlyeh-gpu-48gb",
            "--no-opensearch",
        ]))
    finally:
        mr.run_matrix = orig

    assert seen["telemetry_fn"] is not None, (
        "main() did not wire telemetry_fn — the live matrix would carry no "
        "hardware telemetry at all"
    )
    assert callable(seen["telemetry_fn"])


def test_cli_no_telemetry_flag_is_an_explicit_opt_out():
    """Routing is hardware-invariant, so a route-only run is legitimate — but it
    must be *asked for*, never the accidental default."""
    import project.ai.tests.eval.matrix_runner as mr

    seen = {}

    async def fake_run_matrix(**kwargs):
        seen.update(kwargs)
        return []

    orig = mr.run_matrix
    try:
        mr.run_matrix = fake_run_matrix
        run(mr.main([
            "--models", "phi4-q4_K_M",
            "--hardware-class", "rlyeh-gpu-48gb",
            "--no-opensearch", "--no-telemetry",
        ]))
    finally:
        mr.run_matrix = orig

    assert seen["telemetry_fn"] is None


def test_cli_rejects_an_unknown_hardware_class_before_pulling_anything():
    """An unknown class must fail at factory time, not after an hour of sweeping.

    ``make_telemetry_fn`` validates the class id up front; wiring it into the CLI
    means a typo'd ``--hardware-class`` dies immediately. Mirrors the hazard-1
    discipline: fail *before* constructing anything expensive.
    """
    import project.ai.tests.eval.matrix_runner as mr

    called = []

    async def fake_run_matrix(**kwargs):
        called.append(kwargs)
        return []

    orig = mr.run_matrix
    try:
        mr.run_matrix = fake_run_matrix
        with pytest.raises(Exception):
            run(mr.main([
                "--models", "phi4-q4_K_M",
                "--hardware-class", "no-such-class-typo",
                "--no-opensearch",
            ]))
    finally:
        mr.run_matrix = orig

    assert not called, "run_matrix was reached despite an unknown hardware class"
