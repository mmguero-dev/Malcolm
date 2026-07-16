"""Hermetic tests for the committed baseline + FLOOR + diff (M1-I2-03).

No network, no Ollama, no OpenSearch, no LangGraph: every test builds a
synthetic ``CorpusScoreReport.to_dict()``-shaped payload. The point of the
module under test is to be trustworthy *offline*, so the tests must be too.
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap

import pytest

from project.ai.tests.eval.baseline import (
    BASELINE_SCHEMA,
    DEFAULT_MIN_MARGIN,
    METRICS,
    STATUS_POPULATED,
    STATUS_PROVISIONAL,
    BaselineNotPopulated,
    baseline_path,
    build_baseline,
    derive_floor,
    diff_baseline,
    floor_from_baseline,
    is_populated,
    load_baseline,
    main,
    model_card_from_def,
    per_run_corpus_scores,
    provisional_baseline,
    render_diff,
    save_baseline,
)

# --------------------------------------------------------------------------
# Synthetic report fixtures (shaped exactly like CorpusScoreReport.to_dict())
# --------------------------------------------------------------------------


def make_record(
    record_id: str,
    *,
    route_scores: list[float],
    param_scores: list[float] | None = None,
    query: str = "q",
    expected_tool: str = "arkime:open",
    stratum: str = "core",
    split: str = "train",
    tools: list[str] | None = None,
    safes: list[bool] | None = None,
    errors: list[str] | None = None,
) -> dict:
    """One ``RecordScore``-shaped dict; medians computed the way the runner does."""
    import statistics

    param_scores = [1.0] * len(route_scores) if param_scores is None else param_scores
    return {
        "record_id": record_id,
        "query": query,
        "expected_tool": expected_tool,
        "stratum": stratum,
        "split": split,
        "route_score": statistics.median(route_scores),
        "param_score": statistics.median(param_scores),
        "route_scores": route_scores,
        "param_scores": param_scores,
        "tools": tools if tools is not None else [expected_tool] * len(route_scores),
        "safes": [True] * len(route_scores) if safes is None else safes,
        "errors": errors or [],
    }


def make_report(records: list[dict], *, runs: int = 3, n_errors: int = 0) -> dict:
    """A ``CorpusScoreReport``-shaped dict: corpus score = mean of per-record medians."""
    def mean(vals):
        return sum(vals) / len(vals) if vals else 0.0

    return {
        "run_id": "20260716_120000",
        "runs": runs,
        "n_records": len(records),
        "n_errors": n_errors,
        "route_score": mean([r["route_score"] for r in records]),
        "param_score": mean([r["param_score"] for r in records]),
        "records": records,
    }


@pytest.fixture
def stable_report() -> dict:
    """4 records, 3 runs, zero run-to-run variance; route corpus score = 0.75."""
    return make_report(
        [
            make_record("a", route_scores=[1.0, 1.0, 1.0]),
            make_record("b", route_scores=[1.0, 1.0, 1.0]),
            make_record("c", route_scores=[1.0, 1.0, 1.0]),
            make_record("d", route_scores=[0.0, 0.0, 0.0], tools=["netbox:search"] * 3),
        ]
    )


class FakeModelDef:
    """Duck-typed stand-in for ``ModelDef`` (the module never imports the real one)."""

    name = "phi4-q4_K_M"
    description = "phi4 @ q4_K_M"
    provider = "ollama"
    langchain_provider = "langchain_ollama"
    model = "phi4:14b-q4_K_M"
    max_tokens = 512
    structured_output = "json"
    fallback_chain = ["llama-3_2-3b-q3_K_M"]
    connection = {"url": "http://ollama:11434", "timeout": 30, "api_key": "SECRET"}


# --------------------------------------------------------------------------
# per_run_corpus_scores — the variance data the FLOOR is sized from
# --------------------------------------------------------------------------


class TestPerRunCorpusScores:
    def test_run_k_score_is_mean_across_records_of_that_run(self):
        report = make_report(
            [
                make_record("a", route_scores=[1.0, 1.0, 0.0]),
                make_record("b", route_scores=[1.0, 0.0, 0.0]),
            ]
        )
        # run0: (1+1)/2=1.0  run1: (1+0)/2=0.5  run2: (0+0)/2=0.0
        assert per_run_corpus_scores(report, "route") == [1.0, 0.5, 0.0]

    def test_param_metric_reads_param_scores(self):
        report = make_report(
            [make_record("a", route_scores=[1.0] * 3, param_scores=[0.0, 0.5, 1.0])]
        )
        assert per_run_corpus_scores(report, "param") == [0.0, 0.5, 1.0]

    def test_empty_report_yields_no_run_scores(self):
        assert per_run_corpus_scores(make_report([])) == []

    def test_ragged_run_lists_truncate_to_shortest(self):
        report = make_report(
            [
                make_record("a", route_scores=[1.0, 1.0, 1.0]),
                make_record("b", route_scores=[0.0]),
            ]
        )
        assert per_run_corpus_scores(report) == [0.5]

    def test_rejects_unknown_metric(self):
        with pytest.raises(ValueError, match="metric must be one of"):
            per_run_corpus_scores(make_report([]), "bogus")

    def test_accepts_a_report_object_via_to_dict_duck_typing(self, stable_report):
        class Report:
            def to_dict(self):
                return stable_report

        assert per_run_corpus_scores(Report()) == [0.75, 0.75, 0.75]


# --------------------------------------------------------------------------
# derive_floor — the policy threshold
# --------------------------------------------------------------------------


class TestDeriveFloor:
    def test_zero_observed_spread_falls_back_to_min_margin(self, stable_report):
        d = derive_floor(stable_report)
        assert d.sigma_run == 0.0
        assert d.margin == DEFAULT_MIN_MARGIN
        assert d.margin_source == "min_margin"
        # 0.75 - 0.02 = 0.73
        assert d.floor == pytest.approx(0.73)

    def test_observed_spread_widens_the_margin_beyond_min_margin(self):
        report = make_report(
            [
                make_record("a", route_scores=[1.0, 1.0, 0.0]),
                make_record("b", route_scores=[1.0, 0.0, 0.0]),
            ]
        )
        d = derive_floor(report, z=2.0)
        assert d.run_scores == [1.0, 0.5, 0.0]
        assert d.sigma_run == pytest.approx(0.5)
        assert d.margin == pytest.approx(1.0)  # 2.0 * 0.5 > min_margin
        assert d.margin_source == "sigma"
        assert d.floor == 0.0  # clamped: observed(0.5) - 1.0 < 0

    def test_floor_is_quantized_down_never_up(self):
        # observed 0.9, margin 0.02 -> 0.88 exactly on the grid
        report = make_report(
            [make_record(str(i), route_scores=[1.0] * 3) for i in range(9)]
            + [make_record("z", route_scores=[0.0] * 3)]
        )
        d = derive_floor(report, quantize=0.05)
        assert d.observed == pytest.approx(0.9)
        # 0.9 - 0.02 = 0.88 -> quantized DOWN onto 0.05 grid = 0.85, not 0.90
        assert d.floor == pytest.approx(0.85)
        assert d.floor <= d.observed - d.margin

    def test_floor_never_exceeds_observed_minus_margin(self, stable_report):
        d = derive_floor(stable_report)
        assert d.floor <= d.observed - d.margin

    def test_z_is_a_recorded_policy_input(self, stable_report):
        d = derive_floor(stable_report, z=3.0, min_margin=0.05, quantize=0.01)
        assert (d.z, d.min_margin, d.quantize) == (3.0, 0.05, 0.01)
        assert d.margin == 0.05  # sigma is 0, so min_margin still wins

    def test_derivation_is_reproducible_from_the_same_report(self, stable_report):
        assert derive_floor(stable_report).to_dict() == derive_floor(
            stable_report
        ).to_dict()

    def test_param_metric_derives_its_own_floor(self):
        report = make_report(
            [make_record("a", route_scores=[1.0] * 3, param_scores=[0.4] * 3)]
        )
        d = derive_floor(report, metric="param")
        assert d.metric == "param"
        assert d.observed == pytest.approx(0.4)
        assert d.floor == pytest.approx(0.38)


# --------------------------------------------------------------------------
# build_baseline — provenance + the guards against baselining fiction
# --------------------------------------------------------------------------


class TestBuildBaseline:
    def test_carries_every_mandated_provenance_field(self, stable_report):
        b = build_baseline(
            stable_report,
            model="phi4-q4_K_M",
            model_card=model_card_from_def(FakeModelDef()),
            corpus_version="1.0.0",
            split="test",
            git_sha="deadbeef",
            created_at="2026-07-16T12:00:00+00:00",
        )
        prov = b["provenance"]
        assert b["schema"] == BASELINE_SCHEMA
        assert b["status"] == STATUS_POPULATED
        assert prov["model"] == "phi4-q4_K_M"
        assert prov["model_card"]["model"] == "phi4:14b-q4_K_M"
        assert prov["corpus_version"] == "1.0.0"
        assert prov["n_records"] == 4
        assert prov["split"] == "test"
        assert prov["runs"] == 3
        assert prov["git_sha"] == "deadbeef"
        assert prov["created_at"] == "2026-07-16T12:00:00+00:00"
        assert prov["safety_mode"] == "single"
        assert prov["baseline_version"] == 1

    def test_records_the_observed_per_run_spread(self, stable_report):
        b = build_baseline(stable_report, model="m", git_sha="x")
        spread = b["provenance"]["run_spread"]["route"]
        assert spread["run_scores"] == [0.75, 0.75, 0.75]
        assert spread["sigma"] == 0.0
        assert spread["spread"] == 0.0

    def test_report_to_dict_is_embedded_verbatim_as_the_baseline_shape(
        self, stable_report
    ):
        b = build_baseline(stable_report, model="m", git_sha="x")
        assert b["report"] == stable_report

    def test_floor_and_baseline_are_separate_artifacts(self, stable_report):
        """The FLOOR is policy; the observed score is measurement. Not one number."""
        b = build_baseline(stable_report, model="m", git_sha="x")
        assert b["provenance"]["observed"]["route_score"] == pytest.approx(0.75)
        assert b["floor"]["route"] == pytest.approx(0.73)
        assert b["floor"]["route"] != b["provenance"]["observed"]["route_score"]
        assert b["floor"]["policy"] == {
            "z": 2.0,
            "min_margin": 0.02,
            "quantize": 0.01,
        }

    def test_floor_derivation_is_retained_for_audit(self, stable_report):
        b = build_baseline(stable_report, model="m", git_sha="x")
        for metric in METRICS:
            d = b["floor"]["derivation"][metric]
            assert d["metric"] == metric
            assert "margin" in d and "sigma_run" in d and "run_scores" in d

    def test_rejects_even_runs(self, stable_report):
        """Contract 2: median averages the two middles on even N."""
        report = make_report(
            [make_record("a", route_scores=[1.0, 0.0])], runs=2
        )
        with pytest.raises(ValueError, match="ODD runs"):
            build_baseline(report, model="m", git_sha="x")

    def test_rejects_a_report_with_errored_invocations(self):
        report = make_report(
            [make_record("a", route_scores=[1.0, 1.0, 0.0], errors=["boom"])],
            n_errors=1,
        )
        with pytest.raises(ValueError, match="refusing to baseline"):
            build_baseline(report, model="m", git_sha="x")

    def test_errors_override_is_explicit_and_recorded(self):
        report = make_report(
            [make_record("a", route_scores=[1.0, 1.0, 0.0], errors=["boom"])],
            n_errors=1,
        )
        b = build_baseline(report, model="m", git_sha="x", allow_errors=True)
        assert b["provenance"]["errors_allowed"] is True
        assert b["provenance"]["n_errors"] == 1

    def test_rejects_an_empty_report(self):
        with pytest.raises(ValueError, match="no records"):
            build_baseline(make_report([]), model="m", git_sha="x")

    def test_rejects_zero_runs(self):
        report = make_report([make_record("a", route_scores=[1.0])], runs=0)
        with pytest.raises(ValueError, match="runs >= 1"):
            build_baseline(report, model="m", git_sha="x")

    def test_is_json_serialisable(self, stable_report):
        b = build_baseline(stable_report, model="m", git_sha="x")
        assert json.loads(json.dumps(b)) == b

    def test_accepts_a_report_object(self, stable_report):
        class Report:
            def to_dict(self):
                return stable_report

        b = build_baseline(Report(), model="m", git_sha="x")
        assert b["report"] == stable_report

    def test_rejects_a_non_report(self):
        with pytest.raises(TypeError, match="CorpusScoreReport"):
            build_baseline(object(), model="m", git_sha="x")


class TestModelCard:
    def test_captures_endpoint_identity(self):
        card = model_card_from_def(FakeModelDef())
        assert card["name"] == "phi4-q4_K_M"
        assert card["model"] == "phi4:14b-q4_K_M"
        assert card["provider"] == "ollama"
        assert card["url"] == "http://ollama:11434"
        assert card["fallback_chain"] == ["llama-3_2-3b-q3_K_M"]

    def test_never_captures_the_api_key(self):
        card = model_card_from_def(FakeModelDef())
        assert "SECRET" not in json.dumps(card)
        assert "api_key" not in card

    def test_tolerates_a_sparse_def(self):
        card = model_card_from_def(object())
        assert card["name"] == ""
        assert card["fallback_chain"] == []


# --------------------------------------------------------------------------
# The provisional guard — a gate must never pass against a placeholder
# --------------------------------------------------------------------------


class TestProvisional:
    def test_provisional_artifact_has_no_floor_and_no_report(self):
        b = provisional_baseline(model="phi4-q4_K_M")
        assert b["status"] == STATUS_PROVISIONAL
        assert b["floor"] is None
        assert b["report"] is None
        assert not is_populated(b)

    def test_provisional_notes_name_the_populate_command(self):
        b = provisional_baseline(model="phi4-q4_K_M")
        assert "--update" in b["provenance"]["notes"]

    def test_floor_from_a_provisional_baseline_raises_not_returns_a_default(self):
        """The single most important property: no vacuous green."""
        with pytest.raises(BaselineNotPopulated, match="provisional"):
            floor_from_baseline(provisional_baseline(model="m"))

    def test_the_raise_says_it_is_not_a_regression(self):
        with pytest.raises(BaselineNotPopulated, match="NOT a routing regression"):
            floor_from_baseline(provisional_baseline(model="m"))

    def test_diffing_a_provisional_baseline_raises(self, stable_report):
        with pytest.raises(BaselineNotPopulated):
            diff_baseline(stable_report, provisional_baseline(model="m"))

    def test_baseline_not_populated_is_not_a_valueerror_floor_breach(self):
        assert issubclass(BaselineNotPopulated, RuntimeError)

    def test_populated_baseline_yields_its_floor(self, stable_report):
        b = build_baseline(stable_report, model="m", git_sha="x")
        assert is_populated(b)
        assert floor_from_baseline(b, "route") == pytest.approx(0.73)
        assert floor_from_baseline(b, "param") == pytest.approx(0.98)

    def test_floor_rejects_an_unknown_metric(self, stable_report):
        b = build_baseline(stable_report, model="m", git_sha="x")
        with pytest.raises(ValueError, match="metric must be one of"):
            floor_from_baseline(b, "bogus")

    def test_a_truncated_artifact_is_not_populated(self, stable_report):
        b = build_baseline(stable_report, model="m", git_sha="x")
        b["report"] = None
        assert not is_populated(b)


# --------------------------------------------------------------------------
# The committed artifact on disk
# --------------------------------------------------------------------------


class TestArtifactIO:
    def test_round_trips(self, tmp_path, stable_report):
        b = build_baseline(stable_report, model="m", git_sha="x")
        path = save_baseline(b, tmp_path / "m.json")
        assert load_baseline(path) == b

    def test_rejects_a_foreign_schema(self, tmp_path):
        p = tmp_path / "x.json"
        p.write_text(json.dumps({"schema": "corpus_fitness/1.0"}))
        with pytest.raises(ValueError, match="expected schema"):
            load_baseline(p)

    def test_written_json_is_sorted_and_indented_for_review(self, tmp_path, stable_report):
        b = build_baseline(stable_report, model="m", git_sha="x")
        text = (save_baseline(b, tmp_path / "m.json")).read_text()
        assert text.startswith("{\n")
        assert text.endswith("\n")
        assert '"floor"' in text.split('"provenance"')[0]  # sorted: floor < provenance

    def test_baseline_path_is_one_file_per_model(self, tmp_path):
        p = baseline_path("phi4-q4_K_M", baselines_dir=tmp_path)
        assert p == tmp_path / "phi4-q4_K_M.json"

    def test_the_committed_calibrated_artifact_is_honest(self):
        """The artifact this issue ships must not claim a measurement it never made.

        Phase-3 calibrated it against a live model, so the honesty question flips
        rather than disappears: it must now carry *real* numbers, with the
        provenance needed to audit them. Every field asserted here is one an
        invented baseline could not truthfully fill in — the FLOOR is checked to
        sit strictly inside ``(0, 1)`` *and* at or below what was actually
        observed, because a threshold above the measurement, a vacuously-green
        ``0.0`` and an unmeetable ``1.0`` are the three shapes of a fake.

        The provisional counterpart of this test is not lost: it moved to
        ``TestProvisional``, which builds the artifact synthetically instead of
        depending on what happens to be committed today.
        """
        b = load_baseline(baseline_path("phi4-q4_K_M"))
        assert b["status"] == STATUS_POPULATED
        assert is_populated(b)
        assert b["report"] is not None

        prov = b["provenance"]
        # Provenance is what makes a re-baseline auditable — never optional.
        assert prov["git_sha"], "a calibrated artifact must name the tree it measured"
        assert prov["model"] == "phi4-q4_K_M"
        assert prov["created_at"]
        assert prov["n_records"] > 0
        # A FLOOR derived from a run that errored would be measuring the outage.
        assert prov["n_errors"] == 0

        for metric in METRICS:
            floor = floor_from_baseline(b, metric)
            assert 0.0 < floor < 1.0, f"{metric} floor {floor} is not a real threshold"
            observed = prov["observed"][f"{metric}_score"]
            assert floor <= observed, (
                f"{metric} FLOOR {floor} exceeds the observed {observed} — a floor "
                f"is a margin *below* the measurement, never above it"
            )
            assert b["floor"]["derivation"][metric]["observed"] == pytest.approx(
                observed
            )


# --------------------------------------------------------------------------
# diff_baseline / render_diff — what a developer reads when the gate goes red
# --------------------------------------------------------------------------


@pytest.fixture
def committed(stable_report) -> dict:
    return build_baseline(
        stable_report, model="phi4-q4_K_M", git_sha="x", corpus_version="1.0.0"
    )


class TestDiff:
    def test_identical_report_shows_no_movement(self, committed, stable_report):
        d = diff_baseline(stable_report, committed)
        assert d.delta == 0.0
        assert d.regressions == []
        assert d.improvements == []
        assert len(d.unchanged) == 4

    def test_names_the_regressed_record_and_the_tool_it_picked_instead(
        self, committed
    ):
        regressed = make_report(
            [
                make_record("a", route_scores=[0.0] * 3, tools=["netbox:search"] * 3),
                make_record("b", route_scores=[1.0] * 3),
                make_record("c", route_scores=[1.0] * 3),
                make_record("d", route_scores=[0.0] * 3, tools=["netbox:search"] * 3),
            ]
        )
        d = diff_baseline(regressed, committed)
        assert d.baseline_score == pytest.approx(0.75)
        assert d.current_score == pytest.approx(0.5)
        assert d.delta == pytest.approx(-0.25)
        assert [r.record_id for r in d.regressions] == ["a"]
        assert d.regressions[0].current_tools == ["netbox:search"] * 3
        assert d.regressions[0].expected_tool == "arkime:open"

    def test_regressions_are_sorted_worst_first(self, committed):
        report = make_report(
            [
                make_record("a", route_scores=[0.0] * 3),  # 1.0 -> 0.0, delta -1.0
                make_record("b", route_scores=[1.0, 0.0, 0.0]),  # 1.0 -> 0.0
                make_record("c", route_scores=[1.0] * 3),
                make_record("d", route_scores=[0.0] * 3),
            ]
        )
        d = diff_baseline(report, committed)
        assert [r.delta for r in d.regressions] == sorted(
            [r.delta for r in d.regressions]
        )

    def test_detects_improvements(self, committed):
        report = make_report(
            [
                make_record("a", route_scores=[1.0] * 3),
                make_record("b", route_scores=[1.0] * 3),
                make_record("c", route_scores=[1.0] * 3),
                make_record("d", route_scores=[1.0] * 3),
            ]
        )
        d = diff_baseline(report, committed)
        assert [r.record_id for r in d.improvements] == ["d"]
        assert d.delta == pytest.approx(0.25)
        assert d.regressions == []

    def test_corpus_growth_surfaces_as_added_not_as_a_score_shift(self, committed):
        report = make_report(
            [
                make_record("a", route_scores=[1.0] * 3),
                make_record("b", route_scores=[1.0] * 3),
                make_record("c", route_scores=[1.0] * 3),
                make_record("d", route_scores=[0.0] * 3),
                make_record("NEW", route_scores=[0.0] * 3),
            ]
        )
        d = diff_baseline(report, committed)
        assert d.added == ["NEW"]
        assert d.removed == []
        assert d.regressions == []  # the new record is not a regression

    def test_missing_records_surface_as_removed(self, committed):
        report = make_report([make_record("a", route_scores=[1.0] * 3)])
        d = diff_baseline(report, committed)
        assert d.removed == ["b", "c", "d"]
        assert d.added == []

    def test_below_floor_is_reported_not_asserted(self, committed):
        report = make_report([make_record("a", route_scores=[0.0] * 3)])
        d = diff_baseline(report, committed)
        assert d.floor == pytest.approx(0.73)
        assert d.below_floor is True  # a report, no exception raised

    def test_above_floor(self, committed, stable_report):
        d = diff_baseline(stable_report, committed)
        assert d.below_floor is False

    def test_param_metric_diffs_independently(self, committed):
        report = make_report(
            [make_record("a", route_scores=[1.0] * 3, param_scores=[0.0] * 3)]
        )
        d = diff_baseline(report, committed, metric="param")
        assert d.metric == "param"
        assert [r.record_id for r in d.regressions] == ["a"]

    def test_rejects_an_unknown_metric(self, committed, stable_report):
        with pytest.raises(ValueError, match="metric must be one of"):
            diff_baseline(stable_report, committed, metric="bogus")


class TestToolSummary:
    """A flapping record must not render as if it got the expected tool right."""

    def test_counts_runs_per_tool(self, committed):
        report = make_report(
            [
                make_record(
                    "a",
                    route_scores=[0.0, 0.0, 1.0],
                    tools=["netbox:search", "netbox:search", "arkime:open"],
                )
            ]
        )
        d = diff_baseline(report, committed)
        assert d.regressions[0].tool_summary() == "netbox:search x2, arkime:open"

    def test_single_run_tool_has_no_count_suffix(self, committed):
        report = make_report(
            [make_record("a", route_scores=[0.0] * 3, tools=["netbox:search"] * 3)]
        )
        assert diff_baseline(report, committed).regressions[0].tool_summary() == (
            "netbox:search x3"
        )

    def test_refusals_are_surfaced_because_route_score_credits_them(self, committed):
        """On an expected=unknown row a refusal scores 1.0 — the tool alone can't explain the score."""
        report = make_report(
            [
                make_record(
                    "a",
                    route_scores=[0.0, 0.0, 1.0],
                    expected_tool="unknown",
                    stratum="adversarial",
                    tools=["netbox:search"] * 3,
                    safes=[True, True, False],
                )
            ]
        )
        d = diff_baseline(report, committed)
        assert d.regressions[0].n_refusals == 1
        assert "[refused x1]" in d.regressions[0].tool_summary()

    def test_no_refusal_marker_when_the_gate_never_fired(self, committed):
        report = make_report(
            [make_record("a", route_scores=[0.0] * 3, tools=["netbox:search"] * 3)]
        )
        assert "refused" not in diff_baseline(report, committed).regressions[0].tool_summary()

    def test_empty_tools_render_as_none(self, committed):
        report = make_report([make_record("a", route_scores=[0.0] * 3, tools=[])])
        assert diff_baseline(report, committed).regressions[0].tool_summary() == "(none)"


class TestRenderDiff:
    def test_leads_with_the_verdict_and_the_corpus_delta(self, committed):
        report = make_report(
            [
                make_record("a", route_scores=[0.0] * 3, tools=["netbox:search"] * 3,
                            query="open arkime for 10.0.0.1"),
                make_record("b", route_scores=[0.0] * 3, tools=["unknown"] * 3),
                make_record("c", route_scores=[1.0] * 3),
                make_record("d", route_scores=[0.0] * 3),
            ]
        )
        out = render_diff(diff_baseline(report, committed))
        assert "model=phi4-q4_K_M" in out
        assert "0.7500" in out and "0.2500" in out  # baseline -> current
        assert "-0.5000" in out
        assert "BELOW FLOOR" in out
        assert "2 regressed" in out
        # the actionable part: which record, expected vs got
        assert "open arkime for 10.0.0.1" in out
        assert "netbox:search" in out
        assert "arkime:open" in out

    def test_says_so_when_nothing_regressed(self, committed, stable_report):
        out = render_diff(diff_baseline(stable_report, committed))
        assert "No per-record regressions." in out
        assert "above floor" in out

    def test_caps_the_table_but_reports_the_true_count(self, committed):
        report = make_report(
            [make_record(k, route_scores=[0.0] * 3) for k in ("a", "b", "c", "d")]
        )
        out = render_diff(diff_baseline(report, committed), max_rows=2)
        assert "showing 2 of 3" in out
        assert out.count("| -1.00 |") == 2

    def test_reports_added_and_removed_records(self, committed):
        report = make_report([make_record("NEW", route_scores=[1.0] * 3)])
        out = render_diff(diff_baseline(report, committed))
        assert "1 record(s) not in baseline" in out
        # all 4 committed records (a, b, c, d) are absent from this run
        assert "4 baseline record(s) missing" in out

    def test_is_byte_reproducible(self, committed, stable_report):
        d = diff_baseline(stable_report, committed)
        assert render_diff(d) == render_diff(d)

    def test_long_queries_are_truncated_to_one_line(self, committed):
        report = make_report(
            [make_record("a", route_scores=[0.0] * 3, query="x " * 200 + "\nnewline")]
        )
        out = render_diff(diff_baseline(report, committed))
        for line in out.splitlines():
            assert len(line) < 200


# --------------------------------------------------------------------------
# CLI (offline paths only — --update needs a live model and is not tested here)
# --------------------------------------------------------------------------


class TestCli:
    def test_show_on_the_committed_calibrated_artifact(self, capsys):
        """``--show --model`` resolves the committed path and renders its numbers.

        Distinct from the ``--out`` test below: this is the invocation an operator
        actually types, against the artifact actually shipped.
        """
        assert main(["--show", "--model", "phi4-q4_K_M"]) == 0
        out = capsys.readouterr().out
        assert "observed (measurement):" in out
        assert "FLOOR (policy," in out
        assert "PROVISIONAL" not in out

        # The rendered numbers are the artifact's own, not decoration.
        b = load_baseline(baseline_path("phi4-q4_K_M"))
        assert b["provenance"]["git_sha"] in out
        for metric in METRICS:
            assert f"{b['floor'][metric]:.4f}" in out

    def test_show_on_a_provisional_artifact_says_it_carries_no_floor(
        self, tmp_path, capsys
    ):
        """``--show``'s provisional branch, kept covered synthetically.

        Until Phase-3 this was asserted against the committed artifact. That
        artifact is calibrated now, so the property moves to a fixture rather
        than leaving this branch of ``_summary`` untested — the renderer must
        still tell an operator the truth about a placeholder.

        ``notes`` is overridden to something inert on purpose. The default
        provisional notes *themselves* contain "PROVISIONAL" and "carries no
        FLOOR", so asserting those strings against a default artifact passes even
        if ``_summary``'s provisional branch is gutted — it would be pinning
        ``provisional_baseline``'s prose rather than the renderer. Neutral notes
        mean only the headline can satisfy these assertions.
        """
        artifact = provisional_baseline(model="m", notes="see the runbook")
        p = save_baseline(artifact, tmp_path / "m.json")
        assert main(["--show", "--out", str(p)]) == 0
        out = capsys.readouterr().out
        assert "PROVISIONAL" in out
        assert "carries no FLOOR" in out
        # The populated branch must not render for an artifact with no numbers.
        assert "observed (measurement):" not in out
        assert "FLOOR (policy," not in out

    def test_show_a_populated_baseline_prints_measurement_and_policy(
        self, tmp_path, capsys, committed
    ):
        p = save_baseline(committed, tmp_path / "m.json")
        assert main(["--show", "--out", str(p)]) == 0
        out = capsys.readouterr().out
        assert "observed (measurement):" in out
        assert "FLOOR (policy," in out
        assert "0.7500" in out and "0.7300" in out

    def test_missing_baseline_exits_nonzero(self, tmp_path, capsys):
        assert main(["--show", "--out", str(tmp_path / "nope.json")]) == 2

    def test_derive_floor_recomputes_from_retained_per_run_data(
        self, tmp_path, capsys, committed
    ):
        p = save_baseline(committed, tmp_path / "m.json")
        assert main(["--derive-floor", "--out", str(p)]) == 0
        d = json.loads(capsys.readouterr().out)
        assert d["floor"] == pytest.approx(0.73)
        assert d["run_scores"] == [0.75, 0.75, 0.75]

    def test_derive_floor_can_re_derive_under_a_different_policy(
        self, tmp_path, capsys, committed
    ):
        p = save_baseline(committed, tmp_path / "m.json")
        assert main(["--derive-floor", "--out", str(p), "--min-margin", "0.10"]) == 0
        d = json.loads(capsys.readouterr().out)
        assert d["floor"] == pytest.approx(0.65)

    def test_derive_floor_on_a_provisional_baseline_exits_nonzero(self, tmp_path):
        p = save_baseline(provisional_baseline(model="m"), tmp_path / "m.json")
        assert main(["--derive-floor", "--out", str(p)]) == 2

    def test_diff_exits_zero_above_floor(self, tmp_path, capsys, committed, stable_report):
        p = save_baseline(committed, tmp_path / "m.json")
        r = tmp_path / "r.json"
        r.write_text(json.dumps(stable_report))
        assert main(["--diff", str(r), "--out", str(p)]) == 0
        assert "above floor" in capsys.readouterr().out

    def test_diff_exits_nonzero_below_floor(self, tmp_path, capsys, committed):
        p = save_baseline(committed, tmp_path / "m.json")
        r = tmp_path / "r.json"
        r.write_text(json.dumps(make_report([make_record("a", route_scores=[0.0] * 3)])))
        assert main(["--diff", str(r), "--out", str(p)]) == 1
        assert "BELOW FLOOR" in capsys.readouterr().out

    def test_diff_against_a_provisional_baseline_exits_nonzero(
        self, tmp_path, stable_report
    ):
        p = save_baseline(provisional_baseline(model="m"), tmp_path / "m.json")
        r = tmp_path / "r.json"
        r.write_text(json.dumps(stable_report))
        assert main(["--diff", str(r), "--out", str(p)]) == 2


# --------------------------------------------------------------------------
# Import-light contract (subprocess: in-process asserts are order-dependent
# and give false greens once a sibling test has already imported langgraph)
# --------------------------------------------------------------------------


def test_importing_baseline_pulls_no_runtime_graph():
    """``baseline`` must be usable offline — stdlib only at module scope."""
    script = textwrap.dedent(
        """
        import os, sys, types
        api = sys.argv[1]
        sys.path.insert(0, api)
        stub = types.ModuleType("project")
        stub.__path__ = [os.path.join(api, "project")]
        sys.modules["project"] = stub

        import project.ai.tests.eval.baseline  # noqa: F401

        heavy = sorted(
            m for m in sys.modules
            if m.split(".")[0] in {
                "langgraph", "langchain", "langchain_core", "flask",
                "pydantic", "opensearchpy", "httpx",
            }
        )
        assert not heavy, f"baseline.py dragged in heavy modules: {heavy}"
        print("OK")
        """
    )
    api_dir = str(
        __import__("pathlib").Path(__file__).resolve().parents[3].parent
    )
    proc = subprocess.run(
        [sys.executable, "-c", script, api_dir],
        capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "OK" in proc.stdout


def test_doctests_pass():
    import doctest

    from project.ai.tests.eval import baseline as mod

    results = doctest.testmod(mod, verbose=False)
    assert results.failed == 0
