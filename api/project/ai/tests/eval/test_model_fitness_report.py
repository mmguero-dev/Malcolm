#!/usr/bin/env python3
"""Hermetic tests for the rendered model-fitness matrix (M2-I2-05).

**The headline behaviour under test is that a tied set renders as a tied set.**
M2-I2-04 measured the paired bootstrap's resolution floor at ``n = 39`` — a gap
must span ~4 records before the interval excludes zero — so every fixture here
whose models differ by 1/2/3 records is *expected* to tie, and the tests assert
that the report says so rather than manufacturing an order.

The rest of the suite pins the initiative's recurring defect class: **a number
that looks like a measurement but isn't**. ``None`` must never render as ``0``;
``fits_class = None`` must never render as ``False``; a failed measurement must
never render as a score; VRAM and the CPU-only RSS substitute must never share a
column; an asymmetric percentile CI must never render as ``±``; and an
unattributable matrix must refuse to render rather than publish a
reproducibility statement with a hole in it.

No network, no LLM, no Ollama, no OpenSearch. Every fixture is a literal cell.
"""

from __future__ import annotations

import json

import pytest

from project.ai.tests.eval import matrix_stats
from project.ai.tests.eval.hardware_telemetry import (
    FIT_EXCEEDS_RENDER,
    HARDWARE_CLASSES,
    telemetry_keys,
)
from project.ai.tests.eval.model_fitness_report import (
    BASIS_NONE,
    BASIS_PAIRED,
    BASIS_TIE_BREAK,
    DISCLOSURES,
    EXCLUDED_FIT_EXCEEDS,
    EXCLUDED_FIT_UNKNOWN,
    EXCLUDED_LATENCY_EXCEEDS,
    EXCLUDED_LATENCY_UNKNOWN,
    EXCLUDED_NO_TELEMETRY,
    EXCLUDED_STATUS,
    EXPECTED_TEST_SPLIT_N,
    NA_MEASUREMENT_FAILED,
    NA_NOT_DECLARED,
    SCHEMA,
    TIE_BREAK_AXES,
    ClassRecommendation,
    UnattributableMatrixError,
    annotate_cells,
    latest_cells,
    load_cells,
    main,
    recommend_for_class,
    render_report,
    resolve_matrix_shas,
)

pytestmark = [pytest.mark.unit, pytest.mark.eval]

GIB = 1024 ** 3
CLASS_GPU = "rlyeh-gpu-48gb"
CLASS_CPU = "cpu-only-16gb"

#: Small enough to keep the suite fast, large enough for the percentile tails to
#: be stable. The production default is 10k; every assertion here is about
#: *shape*, not about the third decimal.
RESAMPLES = 400


# --------------------------------------------------------------------------
# Fixture builders
# --------------------------------------------------------------------------


def _records(hits: int, n: int = EXPECTED_TEST_SPLIT_N, param: float = 0.75):
    """``hits`` of ``n`` records route correctly. Deterministic and record-aligned.

    The ``record_id``s are stable across cells, which is what lets
    ``cell_paired_ci`` align them — the pairing is by id, not by position.
    """
    return [
        {
            "record_id": f"r{i:03d}",
            "route_score": 1.0 if i < hits else 0.0,
            "param_score": param,
            "route_scores": [1.0 if i < hits else 0.0] * 3,
            "param_scores": [param] * 3,
        }
        for i in range(n)
    ]


def gpu_cell(model: str, hits: int, *, hardware_class: str = CLASS_GPU, **overrides):
    """A healthy ``model_fitness/1.0`` GPU cell with full telemetry."""
    n = overrides.pop("n", EXPECTED_TEST_SPLIT_N)
    param = overrides.pop("param", 0.75)
    cell = {
        "schema": SCHEMA,
        "run_id": "20260716_120000",
        "timestamp": "2026-07-16T12:00:00+00:00",
        "model": model,
        "family": "phi4 (14B)",
        "quant": "q4_K_M",
        "hardware_class": hardware_class,
        "split": "test",
        "stratum": "all",
        "corpus_version": "1.0.0",
        "git_sha": "0a07ca7b",
        "runs": 3,
        "n_records": n,
        "n_errors": 0,
        "status": "ok",
        "route_score": hits / n,
        "param_score": param,
        "records": _records(hits, n, param),
        # --- telemetry (hardware_telemetry emits ALL of these on the ok path) --
        "telemetry_status": "ok",
        "telemetry_error": None,
        "hardware_kind": "gpu",
        "mem_kind": "vram",
        "n_probes": 9,
        "tok_per_s": 40.0,
        "latency_p50_ms": 500.0,
        "latency_p95_ms": 900.0,
        "cold_load_ms": 7000.0,
        "warm_load_ms": 0.0,
        "mem_vram_bytes": 9 * GIB,
        "mem_ps_size_bytes": 9 * GIB,
        "mem_rss_bytes": None,
        "mem_rss_peak_bytes": None,
        "class_budget_bytes": 24 * GIB,
        "fits_class": True,
        "fit_status": "fits",
    }
    cell.update(overrides)
    return cell


def cpu_cell(model: str, hits: int, **overrides):
    """A CPU-only cell — the RSS/RAM-delta substitute, NOT VRAM."""
    cell = gpu_cell(model, hits, hardware_class=CLASS_CPU)
    cell.update(
        hardware_kind="cpu",
        mem_kind="rss",
        mem_vram_bytes=None,
        mem_ps_size_bytes=None,
        mem_rss_bytes=6 * GIB,
        mem_rss_peak_bytes=7 * GIB,
        class_budget_bytes=16 * GIB,
    )
    cell.update(overrides)
    return cell


def failed_cell(model: str, status: str = "aborted", **overrides):
    """An aborted/skipped cell: null scores and **NO telemetry keys at all**.

    ``matrix_runner._score_cell`` merges telemetry only on the ok path, so this
    is the real shape — not an all-``None`` telemetry block.
    """
    cell = {
        "schema": SCHEMA,
        "run_id": "20260716_120000",
        "timestamp": "2026-07-16T12:00:00+00:00",
        "model": model,
        "family": "phi4 (14B)",
        "quant": "q4_K_M",
        "hardware_class": CLASS_GPU,
        "split": "test",
        "stratum": "all",
        "corpus_version": "1.0.0",
        "git_sha": "0a07ca7b",
        "runs": 3,
        "n_records": EXPECTED_TEST_SPLIT_N,
        "n_errors": 10,
        "status": status,
        "route_score": None,
        "param_score": None,
        "error": "ollama relay dead",
        "records": [],
    }
    cell.update(overrides)
    return cell


def render(cells, **kwargs):
    kwargs.setdefault("card_meta", {})
    kwargs.setdefault("resamples", RESAMPLES)
    return render_report(cells, **kwargs)


def recommend(cells, hardware_class=CLASS_GPU, **kwargs):
    kwargs.setdefault("resamples", RESAMPLES)
    return recommend_for_class(annotate_cells(cells, resamples=RESAMPLES),
                               hardware_class, **kwargs)


def data_rows(out: str) -> list[str]:
    """Only the appendix's data rows.

    The methodology prose deliberately *quotes* the N/A literals and the ``±``
    it bans, so a naive substring search over the whole document tests the
    disclosure rather than the data. These assertions are about what lands in a
    **cell of the table**, so they read the table.
    """
    return [
        line for line in out.splitlines()
        if line.startswith("| `") and " | " in line
    ]


def row_for(out: str, model: str) -> str:
    matches = [line for line in data_rows(out) if line.startswith(f"| `{model}` |")]
    assert len(matches) == 1, f"expected exactly one row for {model!r}, got {matches}"
    return matches[0]


# --------------------------------------------------------------------------
# THE HEADLINE: a tied set renders as a tied set
# --------------------------------------------------------------------------


class TestTiedSetsAreTheHeadline:
    """At n=39 the paired bootstrap needs a ~4-record gap. Below that: tied."""

    @pytest.mark.parametrize("gap", [1, 2, 3])
    def test_a_sub_four_record_gap_is_a_tied_set_not_a_winner(self, gap):
        """**The behaviour this whole issue exists to protect.**

        M2-I2-04 measured that gaps of 1/2/3 records cannot be resolved at
        n = 39. A renderer that reports one of these as a winner is reporting
        noise as a ranking — the exact defect class this initiative keeps
        catching. The honest output is a tied set naming every member.
        """
        cells = [gpu_cell("model-a", 35), gpu_cell("model-b", 35 - gap)]
        rec = recommend(cells)

        assert rec.tied is True
        assert rec.leading_set == ["model-a", "model-b"]
        assert rec.basis != BASIS_PAIRED, (
            f"a {gap}-record gap was reported as a measured win; the paired "
            f"bootstrap cannot resolve it at n={EXPECTED_TEST_SPLIT_N}"
        )

    @pytest.mark.parametrize("gap", [1, 2, 3])
    def test_the_rendered_report_names_every_member_of_the_tied_set(self, gap):
        out = render([gpu_cell("model-a", 35), gpu_cell("model-b", 35 - gap)])
        assert "No single model is measurably best on routing for this class." in out
        assert "tied set of 2" in out
        assert "`model-a`" in out
        assert "`model-b`" in out

    def test_a_large_tied_set_names_all_of_its_members(self):
        """Large tied sets are the *expected* result — all members are named."""
        cells = [gpu_cell(f"model-{i}", 35 - i) for i in range(4)]
        rec = recommend(cells)
        assert rec.tied is True
        assert rec.leading_set == ["model-0", "model-1", "model-2", "model-3"]
        out = render(cells)
        for i in range(4):
            assert f"`model-{i}`" in out

    def test_a_four_record_gap_DOES_resolve_into_a_measured_win(self):
        """The floor is real, not an excuse: past it, the test does resolve.

        Guards the opposite failure — a renderer so tie-happy it can never
        report a win would be useless, and would hide a real result.
        """
        cells = [gpu_cell("model-a", 39), gpu_cell("model-b", 32)]
        rec = recommend(cells)
        assert rec.tied is False
        assert rec.recommended == "model-a"
        assert rec.basis == BASIS_PAIRED
        assert rec.runner_up == ["model-b"]
        out = render(cells)
        assert "measured win" in out

    def test_the_ranking_is_not_a_raw_route_score_sort(self):
        """A 1-record lead exists in the point estimates and is still a tie.

        This is the anti-argmax assertion: `model-a` has the strictly higher
        `route_score`, and the renderer must still refuse to rank it above
        `model-b`.
        """
        a, b = gpu_cell("model-a", 35), gpu_cell("model-b", 34)
        assert a["route_score"] > b["route_score"]
        rec = recommend([a, b])
        assert rec.tied is True
        assert set(rec.leading_set) == {"model-a", "model-b"}

    def test_a_model_versus_itself_is_always_tied(self):
        """The definitive pairing regression test, at the report layer."""
        rec = recommend([gpu_cell("twin-a", 35), gpu_cell("twin-b", 35)])
        assert rec.tied is True
        assert rec.leading_set == ["twin-a", "twin-b"]

    def test_a_dominated_candidate_is_kept_out_of_the_tied_set_and_named(self):
        """The partial order is not always a clean split.

        `strong` beats `weak` (a 7-record gap); `mid` ties both (3-record gaps
        either side). So the leading set is {mid, strong} — `weak` qualified for
        the class but is *shown* to be beaten, and must not be padded into the
        tied set. This is why the ranking is the maximal elements of a partial
        order and not a sort: no total order exists here to sort by.
        """
        cells = [
            gpu_cell("strong", 39),
            gpu_cell("mid", 36),
            gpu_cell("weak", 32),
        ]
        rec = recommend(cells)
        assert rec.candidates == ["mid", "strong", "weak"]
        assert rec.leading_set == ["mid", "strong"]
        assert "weak" not in rec.leading_set
        out = render(cells)
        assert "1 further candidate(s) — `weak` —" in out
        assert "not** in the tied set" in out
        assert "A real result, just not a contender." in out.replace(
            "They are a real result", "A real result"
        )


# --------------------------------------------------------------------------
# Tie-breaking: applied AND disclosed
# --------------------------------------------------------------------------


class TestTieBreakIsAppliedAndDisclosed:

    def test_param_score_breaks_the_tie_and_the_report_says_so(self):
        cells = [
            gpu_cell("model-a", 35, param=0.60),
            gpu_cell("model-b", 34, param=0.80),
        ]
        rec = recommend(cells)
        assert rec.tied is True
        assert rec.basis == BASIS_TIE_BREAK
        assert rec.tie_break_axis == "param_score"
        assert rec.recommended == "model-b", (
            "the tie-break must pick on param_score, NOT on the raw route_score "
            "ordering within the tied set"
        )
        out = render(cells)
        assert "disclosed secondary axis" in out
        assert "param_score (parameter-extraction quality)" in out
        assert "tie-break convention, not a routing win" in out

    def test_the_tie_break_is_never_silent(self):
        """A pick without its axis named would be an undisclosed ranking."""
        out = render([
            gpu_cell("model-a", 35, param=0.60),
            gpu_cell("model-b", 34, param=0.80),
        ])
        pick_line = next(
            line for line in out.splitlines() if "Suggested pick" in line
        )
        assert "param_score" in pick_line
        assert "margin" in pick_line

    def test_a_param_lead_inside_the_measured_tie_band_does_not_break_the_tie(self):
        """0.005 < TIE_BAND(0.01) — smaller than the harness's own drift.

        A lead under the measured run-to-run drift is not a fact about the
        models, so param must decline and the next axis takes over.
        """
        cells = [
            gpu_cell("model-a", 35, param=0.750, tok_per_s=10.0),
            gpu_cell("model-b", 34, param=0.755, tok_per_s=50.0),
        ]
        rec = recommend(cells)
        assert rec.tie_break_axis == "tok_per_s"
        assert rec.recommended == "model-b"

    def test_tok_per_s_is_the_second_disclosed_axis(self):
        cells = [
            gpu_cell("model-a", 35, tok_per_s=20.0),
            gpu_cell("model-b", 34, tok_per_s=60.0),
        ]
        rec = recommend(cells)
        assert rec.tie_break_axis == "tok_per_s"
        assert rec.recommended == "model-b"
        assert "tok/s (generation throughput)" in render(cells)

    def test_memory_headroom_is_the_third_disclosed_axis(self):
        cells = [
            gpu_cell("model-a", 35, tok_per_s=40.0, mem_vram_bytes=20 * GIB,
                     mem_ps_size_bytes=20 * GIB),
            gpu_cell("model-b", 34, tok_per_s=40.0, mem_vram_bytes=5 * GIB,
                     mem_ps_size_bytes=5 * GIB),
        ]
        rec = recommend(cells)
        assert rec.tie_break_axis == "mem_headroom_bytes"
        assert rec.recommended == "model-b"
        assert "memory headroom against the class budget" in render(cells)

    def test_the_tie_break_order_is_the_documented_one(self):
        assert [a.key for a in TIE_BREAK_AXES] == [
            "param_score", "tok_per_s", "mem_headroom_bytes"
        ]

    def test_only_param_score_is_banded_by_measurement(self):
        """The other axes have no measured drift figure — so none is invented."""
        banded = [a.key for a in TIE_BREAK_AXES if a.banded_by_measurement]
        assert banded == ["param_score"]
        assert TIE_BREAK_AXES[0].band == matrix_stats.TIE_BAND

    def test_an_axis_unmeasured_for_ANY_member_cannot_break_the_tie(self):
        """Otherwise the tie goes to whoever happened to get telemetry.

        `model-a` has a tok/s reading and `model-b` does not. Awarding the tie
        to `model-a` on that basis would be a fact about the harness, not about
        the models — so tok/s must decline and memory headroom must take over.
        """
        cells = [
            gpu_cell("model-a", 35, tok_per_s=99.0, mem_vram_bytes=20 * GIB,
                     mem_ps_size_bytes=20 * GIB),
            gpu_cell("model-b", 34, tok_per_s=None, mem_vram_bytes=5 * GIB,
                     mem_ps_size_bytes=5 * GIB),
        ]
        rec = recommend(cells)
        assert rec.tie_break_axis == "mem_headroom_bytes"
        assert rec.recommended == "model-b"
        out = render(cells)
        assert "unmeasured for `model-b`" in out

    def test_when_NOTHING_can_break_the_tie_no_winner_is_invented(self):
        """The terminus. The tied set is the answer; a pick would be fabricated."""
        cells = [
            gpu_cell("model-a", 35, tok_per_s=None, mem_vram_bytes=None,
                     mem_ps_size_bytes=None),
            gpu_cell("model-b", 34, tok_per_s=None, mem_vram_bytes=None,
                     mem_ps_size_bytes=None),
        ]
        rec = recommend(cells)
        assert rec.tied is True
        assert rec.basis == BASIS_NONE
        assert rec.recommended is None
        assert rec.tie_break_axis is None
        assert set(rec.runner_up) == {"model-a", "model-b"}
        out = render(cells)
        assert "No pick is offered within this tied set" in out
        assert "The tied set above is the answer" in out
        assert "Suggested pick" not in out

    def test_the_runner_up_is_always_named(self):
        cells = [
            gpu_cell("model-a", 35, param=0.90),
            gpu_cell("model-b", 34, param=0.10),
        ]
        rec = recommend(cells)
        assert rec.runner_up == ["model-b"]
        assert "Rest of the tied set: `model-b`." in render(cells)


# --------------------------------------------------------------------------
# fits_class: None is UNMEASURED, not False
# --------------------------------------------------------------------------


class TestFitsClassNoneIsNotFalse:

    def test_fits_class_none_is_excluded_from_the_recommendation(self):
        rec = recommend([
            gpu_cell("good", 35),
            gpu_cell("unknown-fit", 35, fits_class=None, fit_status="unknown",
                     mem_vram_bytes=None, mem_ps_size_bytes=None,
                     telemetry_status="failed",
                     telemetry_error="ps returned nothing"),
        ])
        assert rec.candidates == ["good"]
        assert [e.reason for e in rec.excluded] == [EXCLUDED_FIT_UNKNOWN]

    def test_fits_class_none_renders_DISTINCTLY_from_a_genuine_false(self):
        """The two are different facts and must not share a rendering.

        `fits_class = False` is "we measured it and it does not fit".
        `fits_class = None` is "we could not measure it". Collapsing them would
        fabricate whichever one is not true.
        """
        out = render([
            gpu_cell("over-budget", 35, fits_class=False,
                     fit_status="exceeds_budget", mem_vram_bytes=29 * GIB,
                     mem_ps_size_bytes=29 * GIB),
            gpu_cell("unmeasured-fit", 35, fits_class=None, fit_status="unknown",
                     mem_vram_bytes=None, mem_ps_size_bytes=None,
                     telemetry_status="failed", telemetry_error="boom"),
        ])
        assert FIT_EXCEEDS_RENDER in out
        assert "`fits_class` is null, which is NOT `false`" in out
        assert "neither a fit nor a non-fit" in out
        assert "this is not the same as exceeding the budget" in out.lower()

    def test_an_over_budget_cell_keeps_its_REAL_route_score(self):
        """Routing accuracy is hardware-invariant — over-budget is not skipped."""
        out = render([
            gpu_cell("over-budget", 35, fits_class=False,
                     fit_status="exceeds_budget", mem_vram_bytes=29 * GIB,
                     mem_ps_size_bytes=29 * GIB),
        ])
        row = row_for(out, "over-budget")
        assert "| 0.897 |" in row, "the over-budget cell's route_score is real data"
        assert "still real data" in out
        assert NA_MEASUREMENT_FAILED not in row, (
            "an over-budget model was measured successfully — it is simply not "
            "deployable on this class, which is not a measurement failure"
        )
        assert FIT_EXCEEDS_RENDER in row

    def test_the_exclusion_reason_uses_the_exported_literal_not_a_copy(self):
        rec = recommend([
            gpu_cell("over", 35, fits_class=False, fit_status="exceeds_budget",
                     mem_vram_bytes=29 * GIB, mem_ps_size_bytes=29 * GIB),
        ])
        assert [e.reason for e in rec.excluded] == [EXCLUDED_FIT_EXCEEDS]
        assert FIT_EXCEEDS_RENDER in rec.excluded[0].detail


# --------------------------------------------------------------------------
# None metrics -> N/A, never 0
# --------------------------------------------------------------------------


class TestNoneIsNeverZero:

    def test_size_GB_is_undeclared_on_every_card_and_renders_NA_not_zero(self):
        """M2-I2-02 DEFERRED the values rather than estimate them."""
        out = render([gpu_cell("m", 35)], card_meta={
            "m": {"quant_tier": "q4_K_M", "params_B": 14.0, "size_GB": None},
        })
        assert NA_NOT_DECLARED in out
        assert "| 0.00 GB |" not in out
        assert "0.0 GB" not in out

    def test_params_B_is_labelled_as_the_ADVERTISED_figure(self):
        out = render([gpu_cell("m", 35)], card_meta={
            "m": {"quant_tier": "q4_K_M", "params_B": 14.0, "size_GB": None},
        })
        assert "14.0B" in out
        assert "advertised" in out
        assert "14.7B" in out, "the disclosure must name the exact figure it is NOT"

    def test_the_REAL_model_cards_flow_through_the_default_catalog_path(self):
        """End-to-end against the tree's own cards — M2-I2-02's deliverable.

        The default ``card_meta`` resolver builds a real ``ModelCatalog``. Every
        other test injects ``card_meta``, so without this one M2-I2-02's quant
        metadata could be inert on the render path and nothing would notice —
        which is exactly how 02's own ``quant_of() -> "default"`` collision
        survived planning.
        """
        out = render_report(
            [gpu_cell("phi4-q4_K_M", 35), gpu_cell("mistral-7b-q5_K_M", 34)],
            resamples=RESAMPLES,
        )
        assert "| 14.0B |" in row_for(out, "phi4-q4_K_M")
        assert "| 7.0B |" in row_for(out, "mistral-7b-q5_K_M")

    def test_size_GB_is_undeclared_on_EVERY_real_card_as_M2_I2_02_recorded(self):
        """Pins the inherited decision. If a card ever declares one, this fails —
        loudly, so the whitepaper's "undeclared throughout" disclosure gets
        revisited rather than silently becoming false."""
        from project.ai.config.models.catalog import ModelCatalog

        declared = {
            name: model.size_GB
            for name, model in ModelCatalog().all_models().items()
            if model.size_GB is not None
        }
        assert declared == {}, (
            "a card now declares size_GB; the card_metadata_caveats disclosure "
            f"says it is undeclared throughout and must be updated: {declared}"
        )

    def test_a_card_metadata_lookup_failure_degrades_rather_than_killing_the_render(
        self, monkeypatch
    ):
        """The metadata is a disclosure column, not the measurement."""
        import project.ai.config.models.catalog as catalog_mod

        def boom(*a, **kw):
            raise RuntimeError("cards unreadable")

        monkeypatch.setattr(catalog_mod, "ModelCatalog", boom)
        out = render_report([gpu_cell("m", 35)], resamples=RESAMPLES)
        assert NA_NOT_DECLARED in row_for(out, "m")

    @pytest.mark.parametrize(
        "key", ["tok_per_s", "latency_p50_ms", "latency_p95_ms", "cold_load_ms"],
    )
    def test_a_none_metric_never_renders_as_a_zero(self, key):
        out = render([gpu_cell("m", 35, **{key: None})])
        assert "N/A — not measured" in out
        assert "| 0.0 |" not in out
        assert "| 0 |" not in out

    def test_an_unmeasured_memory_column_never_renders_as_zero_GiB(self):
        out = render([
            gpu_cell("m", 35, mem_vram_bytes=None, mem_ps_size_bytes=None,
                     fits_class=None, fit_status="unknown",
                     telemetry_status="failed", telemetry_error="ps failed"),
        ])
        assert "0.00 GiB" not in out
        assert "N/A — not measured (telemetry failed)" in out


# --------------------------------------------------------------------------
# Failed / aborted cells
# --------------------------------------------------------------------------


class TestFailedMeasurementsAreNeverNumbers:

    @pytest.mark.parametrize("status", ["aborted", "skipped"])
    def test_a_failed_cell_renders_NA_measurement_failed_never_a_score(self, status):
        out = render([failed_cell("dead", status=status)])
        assert NA_MEASUREMENT_FAILED in out
        assert "| 0.000 |" not in out, (
            "an infrastructure outage must never render as a catastrophic score"
        )

    @pytest.mark.parametrize("status", ["aborted", "skipped"])
    def test_a_failed_cell_carries_NO_telemetry_keys_at_all(self, status):
        """Pins the fixture against the real ``matrix_runner`` shape.

        ``_score_cell`` only merges ``telemetry_fn``'s dict on the ok path, so an
        aborted/skipped cell has *no* telemetry keys — which is a different thing
        from ``telemetry_status="failed"``, and the renderer must handle the
        **absence**.
        """
        cell = failed_cell("dead", status=status)
        assert not (set(telemetry_keys()) & set(cell))

    def test_absent_telemetry_renders_DIFFERENTLY_from_failed_telemetry(self):
        """"We never looked" and "we looked and could not see" are not the same."""
        out = render([
            failed_cell("no-telemetry-at-all"),
            gpu_cell("telemetry-failed", 35, telemetry_status="failed",
                     telemetry_error="httpx timeout", tok_per_s=None,
                     latency_p50_ms=None, latency_p95_ms=None,
                     mem_vram_bytes=None, mem_ps_size_bytes=None,
                     fits_class=None, fit_status="unknown"),
        ])
        assert "N/A — no telemetry on this cell" in out
        assert "N/A — not measured (telemetry failed)" in out

    def test_a_failed_cell_is_excluded_with_its_own_reason(self):
        rec = recommend([gpu_cell("good", 35), failed_cell("dead")])
        assert rec.candidates == ["good"]
        assert [e.reason for e in rec.excluded] == [EXCLUDED_STATUS]
        assert "not a poor result and not a tie" in rec.excluded[0].detail

    def test_an_ok_cell_with_no_telemetry_keeps_its_route_score_but_is_excluded(self):
        """A sweep run without a ``telemetry_fn`` produces exactly this shape."""
        bare = {k: v for k, v in gpu_cell("bare", 35).items()
                if k not in set(telemetry_keys())}
        rec = recommend([gpu_cell("good", 35), bare])
        assert rec.candidates == ["good"]
        assert [e.reason for e in rec.excluded] == [EXCLUDED_NO_TELEMETRY]
        out = render([bare])
        assert "0.897" in out, "route_score is hardware-invariant and still real"

    def test_a_class_with_no_qualifying_cell_recommends_nothing(self):
        rec = recommend([failed_cell("dead-a"), failed_cell("dead-b")])
        assert rec.candidates == []
        assert rec.recommended is None
        assert rec.basis == BASIS_NONE
        out = render([failed_cell("dead-a"), failed_cell("dead-b")])
        assert "No model can be recommended for this class." in out
        assert "a fact about the sweep, not a verdict on the models" in out


# --------------------------------------------------------------------------
# VRAM vs RSS: never merged, always labelled
# --------------------------------------------------------------------------


class TestMemoryColumnsAreNeverMerged:

    def test_vram_and_rss_land_in_separate_labelled_tables(self):
        out = render([gpu_cell("gpu-model", 35), cpu_cell("cpu-model", 35)])
        assert "peak VRAM (GiB)" in out
        assert "peak RSS / RAM-delta (GiB) — CPU-only substitute, NOT VRAM" in out

    def test_there_is_no_merged_memory_column_anywhere(self):
        out = render([gpu_cell("gpu-model", 35), cpu_cell("cpu-model", 35)])
        headers = [line for line in out.splitlines() if line.startswith("| model |")]
        assert len(headers) == 2, "one table per class, each with its own kind"
        for header in headers:
            assert ("peak VRAM" in header) ^ ("peak RSS" in header), (
                "a header holding both kinds would let them be compared"
            )
        assert "| memory |" not in out

    def test_every_inline_memory_figure_names_its_kind(self):
        """Not just the tables — a prose bullet must carry the kind too."""
        out = render([gpu_cell("gpu-model", 35), gpu_cell("gpu-model-2", 34)])
        for line in out.splitlines():
            if "GiB" in line and line.startswith("- `"):
                assert "peak VRAM" in line or "peak RSS" in line

    def test_the_rss_column_reads_the_ram_delta_not_the_absolute_peak(self):
        """``fit_check`` reads ``mem_rss_bytes`` (the delta), so the table must too."""
        out = render([cpu_cell("cpu-model", 35)])
        assert "6.00 GiB" in out
        assert "7.00 GiB" not in out

    def test_a_class_reporting_two_memory_kinds_is_flagged_loudly(self):
        """A single class cannot honestly have both — say so, don't merge."""
        confused = cpu_cell("cpu-ish", 35)
        confused["hardware_class"] = CLASS_GPU
        confused["class_budget_bytes"] = 24 * GIB
        out = render([gpu_cell("gpu-model", 35), confused])
        assert "produced more than one memory kind" in out
        assert "not comparable" in out

    def test_a_spilling_gpu_cell_is_flagged(self):
        """``size > size_vram`` means partial CPU offload — slow, not comfortable."""
        out = render([
            gpu_cell("spiller", 35, mem_vram_bytes=7 * GIB,
                     mem_ps_size_bytes=12 * GIB),
        ])
        assert "spilling to CPU" in out

    def test_units_are_disclosed_and_never_mixed_in_one_column(self):
        out = render([gpu_cell("m", 35)], card_meta={
            "m": {"quant_tier": "q4_K_M", "params_B": 14.0, "size_GB": 9.05},
        })
        assert "9.05 GB" in out       # card-declared: DECIMAL GB
        assert "9.00 GiB" in out      # measured: BINARY GiB
        assert "the two units never share a column" in out


# --------------------------------------------------------------------------
# CI rendering
# --------------------------------------------------------------------------


class TestConfidenceIntervalsRenderAsBounds:

    def test_no_rendered_interval_is_ever_a_plus_minus(self):
        """A percentile CI is NOT symmetric, so ``±`` would be a *different*
        interval — and a wrong one. Checked against the table's data rows: the
        methodology prose deliberately quotes the ``±`` it bans."""
        out = render([gpu_cell("a", 35), gpu_cell("b", 34), cpu_cell("c", 33)])
        rows = data_rows(out)
        assert rows
        for row in rows:
            assert "±" not in row
            assert "+/-" not in row
        for line in out.splitlines():
            if line.startswith("- `") and "route " in line:
                assert "±" not in line

    def test_the_rendered_interval_is_genuinely_asymmetric(self):
        """The reason bounds are mandatory: the two half-widths differ."""
        annotated = annotate_cells([gpu_cell("m", 35)], resamples=RESAMPLES)[0]
        point = annotated["route_score"]
        low, high = annotated["route_ci_low"], annotated["route_ci_high"]
        assert abs((point - low) - (high - point)) > 1e-6, (
            "fixture no longer exercises asymmetry; the ± ban needs a live case"
        )
        out = render([gpu_cell("m", 35)])
        assert f"[{low:.3f}, {high:.3f}]" in out

    def test_annotate_cell_IS_wired_in_by_the_renderer(self):
        """M2-I2-04's wiring gap: raw JSONL cells carry **no** CI columns.

        ``annotate_cell`` is not called by ``run_matrix`` (04 did not own that
        file), so if the renderer does not call it the matrix ships as bare point
        estimates — a point estimate published without an interval, which is the
        one thing the statistical half of this iteration exists to prevent.
        """
        raw = gpu_cell("m", 35)
        assert "route_ci_low" not in raw, "fixture must be UNannotated"
        out = render([raw])
        assert "route 95% CI" in out
        assert "[0." in out
        assert raw.get("route_ci_low") is None, "annotation must not mutate input"

    def test_the_renderer_calls_annotate_cells_exactly_once_per_render(self):
        calls: list[int] = []

        def spy(cells, **kwargs):
            calls.append(len(list(cells)))
            return annotate_cells(cells, **kwargs)

        render([gpu_cell("a", 35), gpu_cell("b", 34)], annotate_fn=spy)
        assert calls == [2]

    def test_a_failed_cell_has_no_interval_and_says_so(self):
        out = render([failed_cell("dead")])
        assert NA_MEASUREMENT_FAILED in out
        assert "[0.000, 0.000]" not in out, "±0 would read as infinite precision"

    def test_the_seed_and_resamples_are_disclosed(self):
        out = render([gpu_cell("m", 35)], seed=12345, resamples=500)
        assert "`12345`" in out
        assert "500" in out


# --------------------------------------------------------------------------
# Provenance
# --------------------------------------------------------------------------


class TestProvenanceRefusesToBeSilent:

    def test_a_missing_git_sha_REFUSES_to_render(self):
        """Better than a reproducibility statement with a hole in it."""
        with pytest.raises(UnattributableMatrixError) as exc:
            render([gpu_cell("m", 35, git_sha="")])
        assert "REFUSING TO RENDER" in str(exc.value)
        assert "MALCOLM_EVAL_GIT_SHA" in str(exc.value)

    def test_an_absent_git_sha_key_also_refuses(self):
        cell = gpu_cell("m", 35)
        cell.pop("git_sha")
        with pytest.raises(UnattributableMatrixError):
            render([cell])

    def test_the_refusal_happens_BEFORE_the_expensive_bootstrap(self):
        """A render that will be refused must be refused immediately."""
        def exploding_annotate(cells, **kwargs):
            raise AssertionError("annotation ran before provenance was checked")

        with pytest.raises(UnattributableMatrixError):
            render([gpu_cell("m", 35, git_sha="")], annotate_fn=exploding_annotate)

    def test_the_sha_comes_from_the_CELLS_not_from_the_render_host(self, monkeypatch):
        """The measurement's commit, not the renderer's.

        ``MALCOLM_EVAL_GIT_SHA`` in the *rendering* environment says nothing
        about the commit the *sweep* ran at; reading it here would fabricate
        provenance.
        """
        monkeypatch.setenv("MALCOLM_EVAL_GIT_SHA", "cafebabe-render-host")
        out = render([gpu_cell("m", 35, git_sha="0a07ca7b")])
        assert "`0a07ca7b`" in out
        assert "cafebabe-render-host" not in out

    def test_an_env_var_cannot_rescue_an_unattributed_matrix(self, monkeypatch):
        monkeypatch.setenv("MALCOLM_EVAL_GIT_SHA", "cafebabe-render-host")
        with pytest.raises(UnattributableMatrixError):
            render([gpu_cell("m", 35, git_sha="")])

    def test_an_operator_attestation_is_labelled_as_such(self):
        out = render([gpu_cell("m", 35, git_sha="")], git_sha="abc1234")
        assert "`abc1234`" in out
        assert "operator attestation" in out
        assert "only as good as the operator's memory" in out

    def test_mixed_shas_are_disclosed_loudly_not_collapsed(self):
        out = render([
            gpu_cell("a", 35, git_sha="aaaaaaa"),
            gpu_cell("b", 34, git_sha="bbbbbbb"),
        ])
        assert "MIXED PROVENANCE" in out
        assert "`aaaaaaa`" in out
        assert "`bbbbbbb`" in out
        assert "confound" in out

    def test_mixed_corpus_versions_are_disclosed_loudly(self):
        out = render([
            gpu_cell("a", 35, corpus_version="1.0.0"),
            gpu_cell("b", 34, corpus_version="2.0.0"),
        ])
        assert "MIXED CORPUS VERSIONS" in out

    def test_resolve_matrix_shas_returns_the_attestation_flag(self):
        shas, attested = resolve_matrix_shas([gpu_cell("m", 35)])
        assert shas == ["0a07ca7b"]
        assert attested is False
        shas, attested = resolve_matrix_shas([gpu_cell("m", 35)], git_sha="zzz")
        assert (shas, attested) == (["zzz"], True)


# --------------------------------------------------------------------------
# Methodology disclosures
# --------------------------------------------------------------------------


class TestMethodologyDisclosures:

    def test_every_disclosure_survives_into_the_rendered_artifact(self):
        """A disclosure that a refactor quietly drops is a softened limitation."""
        out = render([gpu_cell("m", 35)])
        for disclosure in DISCLOSURES:
            assert disclosure.title in out, f"disclosure {disclosure.key!r} vanished"
            assert disclosure.body.split(".")[0][:40] in out

    def test_the_required_disclosure_keys_are_all_present(self):
        keys = {d.key for d in DISCLOSURES}
        assert keys == {
            "corpus_and_n",
            "marginal_ci_is_wide",
            "paired_resolution_floor",
            "run_spread_unstable",
            "telemetry_source",
            "memory_two_columns",
            "cpu_path_not_live_verified",
            "quant_cost_unmeasured",
            "q5_gap_is_real",
            "card_metadata_caveats",
            "units",
            "failure_is_not_a_number",
        }

    @pytest.mark.parametrize("needle", [
        "205 records total: train 83 / dev 83 / test 39",   # the real split
        "n = 39",                                            # the bootstrap n
        "±0.09",                                             # marginal CI
        "4 records",                                         # the paired floor
        "0.0197 → 0.0075 (2.6x)",                            # run-spread instability
        "0.0229 → 0.0020 (11x)",
        "NOT live-verified",                                 # CPU RSS path
        "psutil",                                            # PID-namespace caveat
        "co-located with the Ollama server",
        "only phi4 has an fp16 anchor",                      # quant cost unmeasured
        "PARTIALLY MET (phi4 only), by decision",
        "advertised",                                        # params_B
        "no `q5_K_M` tag for it",                            # phi4 Q5 gap
        "/api/generate",                                     # telemetry source
        "/api/ps",
        "No NVML and no `nvidia-smi`",
        "not wall clock",                                    # latency source
        "`20260716`",                                        # seed
        "10,000",                                            # resamples
        "95%",                                               # confidence
        "Quarterly, plus event-driven",                      # refresh cadence
        "prop-dspy-route-0709/P6",
        "held-out discipline stops being optional",
    ])
    def test_a_required_disclosure_is_carried(self, needle):
        assert needle in render([gpu_cell("m", 35)], resamples=10_000, seed=20260716)

    def test_the_report_states_when_no_latency_budget_was_applied(self):
        out = render([gpu_cell("m", 35)])
        assert "Latency budget: none applied." in out
        assert "would be exactly the kind of number-that-looks-measured" in out

    def test_an_unexpected_n_is_flagged_rather_than_silently_restated(self):
        """The disclosures are written for n=39; data that is not must say so."""
        out = render([gpu_cell("m", 8, n=10)])
        assert "The cells report n = [10], not the expected 39" in out


# --------------------------------------------------------------------------
# Latency budget filter
# --------------------------------------------------------------------------


class TestLatencyBudget:

    def test_no_budget_is_applied_by_default(self):
        rec = recommend([gpu_cell("slow", 35, latency_p50_ms=99_999.0)])
        assert rec.candidates == ["slow"]
        assert rec.latency_budget_ms is None

    def test_a_supplied_budget_excludes_the_over_budget_cell(self):
        rec = recommend(
            [gpu_cell("fast", 35, latency_p50_ms=100.0),
             gpu_cell("slow", 35, latency_p50_ms=5_000.0)],
            latency_budget_ms=1_000.0,
        )
        assert rec.candidates == ["fast"]
        assert [e.reason for e in rec.excluded] == [EXCLUDED_LATENCY_EXCEEDS]

    def test_an_unmeasured_latency_is_excluded_DISTINCTLY_from_an_over_budget_one(self):
        rec = recommend(
            [gpu_cell("unknown", 35, latency_p50_ms=None)],
            latency_budget_ms=1_000.0,
        )
        assert [e.reason for e in rec.excluded] == [EXCLUDED_LATENCY_UNKNOWN]
        assert "distinct from exceeding it" in rec.excluded[0].detail

    def test_a_supplied_budget_is_disclosed_as_an_input_not_a_measurement(self):
        out = render([gpu_cell("m", 35)], latency_budget_ms=1_000.0)
        assert "Latency budget applied: p50 ≤ 1000 ms" in out
        assert "not a measured property of the class" in out


# --------------------------------------------------------------------------
# Loading + the append-only sink
# --------------------------------------------------------------------------


class TestLoadingAndDeduplication:

    def test_load_cells_skips_foreign_schemas_and_blank_lines(self, tmp_path):
        path = tmp_path / "model_fitness.jsonl"
        path.write_text(
            json.dumps(gpu_cell("m", 35)) + "\n\n"
            + json.dumps({"schema": "corpus_fitness/1.0", "model": "x"}) + "\n"
            + json.dumps({"model": "no-schema-key"}) + "\n",
            encoding="utf-8",
        )
        cells = load_cells(path)
        assert [c.get("model") for c in cells] == ["m", "no-schema-key"]

    def test_the_append_only_sink_is_collapsed_to_the_newest_cell_per_key(self):
        """Re-running a class leaves the old cells in the file.

        Rendering both would put a model in a tied set against a stale copy of
        itself — a fabricated comparison, and a fabricated tie.
        """
        old = gpu_cell("m", 20, timestamp="2026-07-15T00:00:00+00:00",
                       run_id="20260715_000000")
        new = gpu_cell("m", 35, timestamp="2026-07-16T12:00:00+00:00",
                       run_id="20260716_120000")
        assert [c["route_score"] for c in latest_cells([old, new])] == [35 / 39]
        assert [c["route_score"] for c in latest_cells([new, old])] == [35 / 39]

    def test_dedup_is_per_class_not_per_run_id(self):
        """Each class is its own ``run_matrix`` call, hence its own ``run_id``.

        De-duplicating by ``run_id`` would silently keep only one class.
        """
        cells = latest_cells([
            gpu_cell("m", 35, hardware_class=CLASS_GPU, run_id="20260716_120000"),
            gpu_cell("m", 35, hardware_class="mythos-laptop-gpu-8gb",
                     run_id="20260716_130000"),
        ])
        assert len(cells) == 2
        assert {c["hardware_class"] for c in cells} == {
            CLASS_GPU, "mythos-laptop-gpu-8gb"
        }

    def test_an_empty_sink_renders_a_loud_stub_and_claims_nothing(self):
        out = render([])
        assert "No `model_fitness/1.0` cells found" in out
        assert "Reproducibility statement" not in out
        assert "Recommended model per hardware class" not in out


# --------------------------------------------------------------------------
# Determinism + contracts against the modules this one consumes
# --------------------------------------------------------------------------


class TestContractsAndDeterminism:

    def test_the_render_is_byte_reproducible(self):
        cells = [gpu_cell("a", 35), gpu_cell("b", 34), failed_cell("c")]
        assert render(cells) == render(list(cells))

    def test_the_schema_literal_cannot_drift_from_the_runners(self):
        """Mirrored, not imported — importing ``matrix_runner`` would drag
        LangGraph into an offline render. So a test pins the mirror instead,
        exactly as ``matrix_stats`` pins ``CELL_STATUS_OK``."""
        from project.ai.tests.eval import matrix_runner

        assert SCHEMA == matrix_runner.SCHEMA
        assert matrix_stats.CELL_STATUS_OK == matrix_runner.STATUS_OK

    def test_the_exceeds_literal_is_imported_not_re_invented(self):
        from project.ai.tests.eval import model_fitness_report as report

        assert report.NA_EXCEEDS_BUDGET is FIT_EXCEEDS_RENDER

    def test_importing_the_renderer_pulls_no_runtime_graph(self):
        """An offline whitepaper render must not stand up the runtime graph.

        Asserted in a **subprocess**: an in-process check is order-dependent and
        gives a false green the moment any sibling test has already imported
        LangGraph. Mirrors ``test_matrix_stats``'s import-light contract.
        """
        import pathlib
        import subprocess
        import sys as _sys
        import textwrap

        script = textwrap.dedent(
            """
            import os, sys, types
            api = sys.argv[1]
            sys.path.insert(0, api)
            stub = types.ModuleType("project")
            stub.__path__ = [os.path.join(api, "project")]
            sys.modules["project"] = stub

            import project.ai.tests.eval.model_fitness_report  # noqa: F401

            assert "project.ai.tests.eval.matrix_runner" not in sys.modules, (
                "the renderer imported matrix_runner, which pulls LangGraph, the "
                "model factory and benchmark_models at module scope"
            )
            heavy = sorted(
                m for m in sys.modules
                if m.split(".")[0] in {
                    "langgraph", "langchain", "langchain_core", "flask",
                    "pydantic", "opensearchpy", "httpx", "numpy", "scipy",
                    "requests", "yaml",
                }
            )
            assert not heavy, f"the renderer dragged in heavy modules: {heavy}"
            print("OK")
            """
        )
        api_dir = str(pathlib.Path(__file__).resolve().parents[3].parent)
        proc = subprocess.run(
            [_sys.executable, "-c", script, api_dir],
            capture_output=True, text=True, timeout=120,
        )
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
        assert "OK" in proc.stdout

    def test_every_known_hardware_class_gets_a_human_label(self):
        for class_id, hw in HARDWARE_CLASSES.items():
            out = render([gpu_cell("m", 35, hardware_class=class_id)])
            assert hw.label in out

    def test_an_unknown_hardware_class_degrades_to_its_id(self):
        out = render([gpu_cell("m", 35, hardware_class="brand-new-box")])
        assert "`brand-new-box`" in out

    def test_annotate_cells_never_mutates_its_input(self):
        cell = gpu_cell("m", 35)
        before = json.dumps(cell, sort_keys=True)
        annotate_cells([cell], resamples=RESAMPLES)
        assert json.dumps(cell, sort_keys=True) == before

    def test_the_recommendation_dataclass_is_frozen(self):
        rec = recommend([gpu_cell("m", 35)])
        assert isinstance(rec, ClassRecommendation)
        with pytest.raises(Exception):
            rec.recommended = "tampered"  # type: ignore[misc]


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


class TestCli:

    def test_the_cli_writes_the_report(self, tmp_path):
        in_path = tmp_path / "model_fitness.jsonl"
        in_path.write_text(
            "\n".join(json.dumps(c) for c in [gpu_cell("a", 35), gpu_cell("b", 34)]),
            encoding="utf-8",
        )
        out_path = tmp_path / "matrix.md"
        code = main([
            "--in", str(in_path), "--out", str(out_path),
            "--resamples", str(RESAMPLES),
        ])
        assert code == 0
        text = out_path.read_text(encoding="utf-8")
        assert "tied set of 2" in text

    def test_the_cli_exits_2_on_an_unattributable_matrix(self, tmp_path, capsys):
        """A distinct code: refusing to publish is not the same as crashing."""
        in_path = tmp_path / "model_fitness.jsonl"
        in_path.write_text(json.dumps(gpu_cell("a", 35, git_sha="")), encoding="utf-8")
        code = main(["--in", str(in_path), "--resamples", str(RESAMPLES)])
        assert code == 2
        assert "REFUSING TO RENDER" in capsys.readouterr().err

    def test_the_cli_accepts_a_git_sha_attestation(self, tmp_path, capsys):
        in_path = tmp_path / "model_fitness.jsonl"
        in_path.write_text(json.dumps(gpu_cell("a", 35, git_sha="")), encoding="utf-8")
        code = main([
            "--in", str(in_path), "--git-sha", "abc1234",
            "--resamples", str(RESAMPLES),
        ])
        assert code == 0
        assert "operator attestation" in capsys.readouterr().out

    def test_the_cli_accepts_a_latency_budget(self, tmp_path, capsys):
        in_path = tmp_path / "model_fitness.jsonl"
        in_path.write_text(json.dumps(gpu_cell("a", 35)), encoding="utf-8")
        assert main([
            "--in", str(in_path), "--latency-budget-ms", "1000",
            "--resamples", str(RESAMPLES),
        ]) == 0
        assert "Latency budget applied: p50 ≤ 1000 ms" in capsys.readouterr().out
