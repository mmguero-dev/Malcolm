"""Hermetic unit tests for the hardware-class telemetry harness (M2-I2-03).

Every test here stubs the **entire** Ollama HTTP surface (``/api/generate``,
``/api/ps``) plus the unload lifecycle and the psutil RSS sampler through
:func:`~project.ai.tests.eval.hardware_telemetry.make_telemetry_fn`'s injectable
seams — **no live Ollama, no network, no psutil dependency on the host's
processes**. Live telemetry is the operator's Phase-3 run (``docker exec`` in the
api container on rlyeh; pytest is not installed there).

Organised around the module's contract and its inherited hazards:

* tok/s derivation from ``eval_count``/``eval_duration`` (ns), including every
  way it can fail;
* the ``/api/ps`` resident-size parse (``size`` vs ``size_vram``, ``:latest``);
* cold-vs-warm — the load time ``benchmark_models.warmup_model`` discards;
* p50/p95 over the warm probes;
* **the fit-check on BOTH column kinds** (VRAM and the CPU-only RSS substitute)
  and the ``"N/A — exceeds class budget"`` render;
* **hazard 3** — a failed measurement is ``None`` + a status, *never* ``0``;
* **hazard 1** — the telemetry columns survive ``cell_to_doc``'s
  ``dynamic: strict`` projection (they would be silently dropped from the index
  otherwise, while still showing up in the JSONL — an invisible failure);
* the telemetry keys never collide with the cell keys ``matrix_runner`` owns;
* arguments are validated at factory time, before anything expensive exists.

Run in the production-pinned venv via::

    cd api && PYTHONPATH=. .venv/bin/python -m pytest \
        project/ai/tests/eval/test_hardware_telemetry.py -q
"""

from __future__ import annotations

import asyncio

import pytest

# ``hardware_telemetry`` itself is stdlib-only at module level, but the seam test
# below drives ``matrix_runner``, which imports langchain/langgraph +
# benchmark_models (opentelemetry). Skip cleanly where those are absent.
pytest.importorskip("langchain_core")
pytest.importorskip("langgraph")
pytest.importorskip("opentelemetry.sdk")

from project.ai.tests.eval.hardware_telemetry import (  # noqa: E402
    DEFAULT_PROBES,
    FIT_EXCEEDS,
    FIT_EXCEEDS_RENDER,
    FIT_OK,
    FIT_UNKNOWN,
    HARDWARE_CLASSES,
    KIND_CPU,
    KIND_GPU,
    MEM_KIND_RSS,
    MEM_KIND_VRAM,
    TELEMETRY_FAILED,
    TELEMETRY_OK,
    _validate_probes,
    fit_check,
    get_hardware_class,
    make_telemetry_fn,
    percentile,
    ps_resident_sizes,
    sample_ollama_rss,
    telemetry_keys,
    tok_per_s,
)

GIB = 1024 ** 3
MIB = 1024 ** 2
#: The MEASURED rlyeh budget (nvidia-smi: 49140 MiB). Phase-3 correction —
#: this was a fabricated `24 * GIB` until 2026-07-16.
RLYEH_BUDGET = 49140 * MIB
GPU_CLASS = "rlyeh-gpu-48gb"
LAPTOP_CLASS = "mythos-laptop-gpu-8gb"
CPU_CLASS = "cpu-only-16gb"


def _run(coro):
    """Drive a coroutine to completion (mirrors ``test_matrix_runner._run``)."""
    return asyncio.run(coro)


# --------------------------------------------------------------------------
# Fakes — the whole Ollama surface, in-memory
# --------------------------------------------------------------------------


def _gen_response(
    *,
    eval_count=100,
    eval_duration=2_000_000_000,   # 2s -> 50 tok/s
    total_duration=2_500_000_000,  # 2.5s -> 2500ms
    load_duration=0,
):
    """A non-streaming ``/api/generate`` body. Durations are **nanoseconds**, per
    ``ollama/_types.py:243-259``."""
    return {
        "model": "fake:tag",
        "response": "hi",
        "done": True,
        "eval_count": eval_count,
        "eval_duration": eval_duration,
        "total_duration": total_duration,
        "load_duration": load_duration,
        "prompt_eval_count": 3,
        "prompt_eval_duration": 100_000_000,
    }


def _ps_body(*, name="fake:tag", size=6 * GIB, size_vram=6 * GIB):
    """An ``/api/ps`` models list, per ``ProcessResponse`` (``_types.py:582``)."""
    return [{"model": name, "name": name, "size": size, "size_vram": size_vram}]


class FakeOllama:
    """Scriptable stand-in for the Ollama endpoints, recording every call.

    ``cold_load_ns`` is returned as ``load_duration`` on the **first** generate
    (the cold probe) and ``warm_load_ns`` on every subsequent one — which is
    exactly the cold/warm distinction the real API expresses.
    """

    def __init__(
        self,
        *,
        cold_load_ns=8_000_000_000,   # 8s cold load
        warm_load_ns=0,
        totals=None,
        eval_count=100,
        eval_duration=2_000_000_000,
        ps=None,
        generate_raises=None,
    ):
        self.cold_load_ns = cold_load_ns
        self.warm_load_ns = warm_load_ns
        self.totals = list(totals) if totals else None
        self.eval_count = eval_count
        self.eval_duration = eval_duration
        self._ps = ps if ps is not None else _ps_body()
        self.generate_raises = generate_raises
        self.generate_calls = []
        self.ps_calls = 0
        self.unloads = 0

    async def generate(self, tag):
        self.generate_calls.append(tag)
        if self.generate_raises is not None:
            raise self.generate_raises
        n = len(self.generate_calls)
        cold = n == 1
        if self.totals is not None:
            # index 0 is the cold probe; warm probes consume the rest
            idx = min(n - 1, len(self.totals) - 1)
            total = self.totals[idx]
        else:
            total = 2_500_000_000
        return _gen_response(
            eval_count=self.eval_count,
            eval_duration=self.eval_duration,
            total_duration=total,
            load_duration=self.cold_load_ns if cold else self.warm_load_ns,
        )

    async def ps(self):
        self.ps_calls += 1
        return self._ps

    async def unload(self):
        self.unloads += 1


def _make(hw=GPU_CLASS, fake=None, probes=3, **kw):
    """Build a telemetry_fn wired entirely to fakes."""
    fake = fake or FakeOllama()
    fn = make_telemetry_fn(
        hardware_class=hw,
        probes=probes,
        resolve_tag_fn=lambda mid: "fake:tag",
        generate_fn=fake.generate,
        ps_fn=fake.ps,
        unload_fn=fake.unload,
        **kw,
    )
    return fn, fake


# --------------------------------------------------------------------------
# tok/s — the OQ-005(b) derivation, and every way it must refuse to guess
# --------------------------------------------------------------------------


def test_tok_per_s_derives_from_eval_count_and_eval_duration_ns():
    # 100 tokens in 2e9 ns == 2s == 50 tok/s. The ns->s conversion is the whole
    # bug surface here: a ms/ns mixup would report 50,000 tok/s.
    assert tok_per_s(100, 2_000_000_000) == pytest.approx(50.0)
    assert tok_per_s(1, 1_000_000_000) == pytest.approx(1.0)
    assert tok_per_s(37, 500_000_000) == pytest.approx(74.0)


@pytest.mark.parametrize(
    "count,duration",
    [
        (None, 2_000_000_000),   # field absent (Optional in ollama's own model)
        (100, None),
        (None, None),
        (100, 0),                # zero duration -> would be ZeroDivisionError
        (0, 2_000_000_000),      # zero tokens generated
        (100, -5),
        (-1, 2_000_000_000),
    ],
)
def test_tok_per_s_is_none_never_zero_when_unmeasurable(count, duration):
    """Hazard 3: a ``0.0`` tok/s reads as "catastrophically slow" when the truth
    is "we failed to measure". It must be ``None``."""
    result = tok_per_s(count, duration)
    assert result is None
    assert result != 0.0


# --------------------------------------------------------------------------
# /api/ps parse
# --------------------------------------------------------------------------


def test_ps_resident_sizes_parses_size_and_size_vram():
    size, vram = ps_resident_sizes(_ps_body(size=6 * GIB, size_vram=6 * GIB), "fake:tag")
    assert size == 6 * GIB
    assert vram == 6 * GIB


def test_ps_resident_sizes_surfaces_a_partial_cpu_offload():
    """``size_vram < size`` means the model spilled to CPU. Both are returned so
    the spill is visible — reading ``size_vram`` alone would make a slow,
    partially-offloaded model look like a comfortable fit."""
    size, vram = ps_resident_sizes(
        _ps_body(size=10 * GIB, size_vram=6 * GIB), "fake:tag"
    )
    assert size == 10 * GIB
    assert vram == 6 * GIB
    assert vram < size


def test_ps_resident_sizes_tolerates_the_implicit_latest_tag():
    """Ollama reports ``phi4:latest`` for a model pulled as ``phi4`` — the same
    tolerance ``benchmark_models.ensure_model_pulled`` already has."""
    body = _ps_body(name="phi4:latest")
    assert ps_resident_sizes(body, "phi4")[1] == 6 * GIB
    assert ps_resident_sizes(body, "phi4:latest")[1] == 6 * GIB


def test_ps_resident_sizes_is_none_not_zero_when_model_absent():
    assert ps_resident_sizes(_ps_body(name="other:tag"), "fake:tag") == (None, None)
    assert ps_resident_sizes([], "fake:tag") == (None, None)


def test_ps_resident_sizes_is_none_when_fields_missing():
    """``size``/``size_vram`` are ``Optional`` in ``ProcessResponse.Model``."""
    assert ps_resident_sizes([{"model": "fake:tag"}], "fake:tag") == (None, None)


# --------------------------------------------------------------------------
# percentiles
# --------------------------------------------------------------------------


def test_percentile_p50_matches_median_and_p95_interpolates():
    xs = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert percentile(xs, 50) == pytest.approx(3.0)
    # (n-1)*0.95 = 3.8 -> between 4.0 and 5.0, 80% of the way
    assert percentile(xs, 95) == pytest.approx(4.8)
    assert percentile(xs, 0) == pytest.approx(1.0)
    assert percentile(xs, 100) == pytest.approx(5.0)


def test_percentile_handles_empty_and_single():
    assert percentile([], 50) is None
    assert percentile([7.0], 95) == pytest.approx(7.0)


def test_percentile_sorts_its_input():
    assert percentile([5.0, 1.0, 3.0], 50) == pytest.approx(3.0)


def test_percentile_rejects_out_of_range_q():
    with pytest.raises(ValueError):
        percentile([1.0], 101)


# --------------------------------------------------------------------------
# fit-check — BOTH column kinds
# --------------------------------------------------------------------------


def test_fit_check_on_the_vram_column():
    hw = get_hardware_class(GPU_CLASS)
    assert hw.mem_kind == MEM_KIND_VRAM
    assert fit_check(hw, mem_bytes=6 * GIB) == (True, FIT_OK)
    # 30 GiB now FITS: the card is 49140 MiB, not the 24 GiB this test used to
    # assume. Exceeding a 48 GiB budget takes a genuinely enormous model —
    # which is exactly why the fit-check does not discriminate on this class.
    assert fit_check(hw, mem_bytes=30 * GIB) == (True, FIT_OK)
    assert fit_check(hw, mem_bytes=60 * GIB) == (False, FIT_EXCEEDS)
    # exactly at the budget fits
    assert fit_check(hw, mem_bytes=RLYEH_BUDGET) == (True, FIT_OK)  # exactly at budget


def test_fit_check_on_the_rss_column():
    """The CPU-only substitute reads the same way — the *column* differs, the
    check does not."""
    hw = get_hardware_class(CPU_CLASS)
    assert hw.mem_kind == MEM_KIND_RSS
    assert fit_check(hw, mem_bytes=4 * GIB) == (True, FIT_OK)
    assert fit_check(hw, mem_bytes=20 * GIB) == (False, FIT_EXCEEDS)


def test_fit_check_is_unknown_not_false_when_unmeasured():
    """Hazard 3 again: an unmeasured model is not a fitting model, and it is not
    a non-fitting one either. ``fits_class=False`` would be fabricated."""
    fits, status = fit_check(get_hardware_class(GPU_CLASS), mem_bytes=None)
    assert fits is None
    assert status == FIT_UNKNOWN


def test_exceeds_budget_render_string_is_the_issue_literal():
    """M2-I2-05 renders this exact string; exporting it stops the two surfaces
    from drifting."""
    assert FIT_EXCEEDS_RENDER == "N/A — exceeds class budget"


# --------------------------------------------------------------------------
# Hardware-class registry + factory-time validation (validate before expensive)
# --------------------------------------------------------------------------


def test_pinned_live_classes_are_registered_with_the_right_kind_and_budget():
    """The only MEASURED class is rlyeh's; everything else is labelled unverified.

    Phase-3 correction (2026-07-16): this test used to assert
    ``rlyeh.mem_budget_bytes == 24 * GIB`` — a number the operator *inferred* from
    an OOM symptom and never measured. ``nvidia-smi`` reports 49140 MiB. The test
    now pins the measured value, and pins that every unmeasured class *says* it is
    unmeasured, so a fabricated budget cannot masquerade as a profiled one again.
    """
    rlyeh = get_hardware_class(GPU_CLASS)
    assert rlyeh.kind == KIND_GPU
    assert rlyeh.mem_budget_bytes == RLYEH_BUDGET     # measured, not inferred
    assert rlyeh.mem_kind == MEM_KIND_VRAM
    assert "measured" in rlyeh.label

    # The laptop classes were never profiled and their VRAM was never read
    # (mythos-gpulap1 has no NVIDIA driver and no ollama). Their budgets are
    # guesses at a spec sheet, so the label must disown them.
    for cid, budget in [("mythos-laptop-gpu-8gb", 8), ("mythos-laptop-gpu-16gb", 16)]:
        hw = get_hardware_class(cid)
        assert hw.kind == KIND_GPU
        assert hw.mem_budget_bytes == budget * GIB
        assert "UNVERIFIED" in hw.label

    cpu = get_hardware_class(CPU_CLASS)
    assert cpu.kind == KIND_CPU
    assert cpu.mem_kind == MEM_KIND_RSS
    # The CPU class is built-but-not-live-verified; its label must say so, so a
    # reader of a rendered matrix cannot mistake it for a measured class.
    assert "NOT live-verified" in cpu.label


def test_unknown_hardware_class_raises_at_factory_time():
    """Before ``run_matrix`` loads a corpus, builds a catalog or pulls a model —
    not hours into a sweep. A class with no defined budget has a meaningless
    fit-check."""
    with pytest.raises(ValueError, match="unknown hardware_class"):
        get_hardware_class("nope-gpu-999gb")
    with pytest.raises(ValueError, match="unknown hardware_class"):
        make_telemetry_fn(hardware_class="nope-gpu-999gb")


def test_even_probes_rejected_at_factory_time():
    """``statistics.median`` averages the two middles on an even N, so p50 would
    report a latency no probe observed (the same trap as ``runs``)."""
    with pytest.raises(ValueError, match="must be ODD"):
        make_telemetry_fn(hardware_class=GPU_CLASS, probes=4)
    with pytest.raises(ValueError, match="must be >= 1"):
        make_telemetry_fn(hardware_class=GPU_CLASS, probes=0)
    assert _validate_probes(9) == 9
    assert DEFAULT_PROBES % 2 == 1


def test_factory_validation_happens_before_any_catalog_is_built():
    """The bad argument must be caught without the resolver ever being touched."""
    touched = []

    with pytest.raises(ValueError):
        make_telemetry_fn(
            hardware_class="nope",
            resolve_tag_fn=lambda mid: touched.append(mid) or "x",
        )
    assert touched == []


def test_telemetry_fn_rejects_a_class_it_was_not_built_for():
    """A mismatch would label cells with a class they were not measured on —
    silently corrupting the matrix's only per-class axis."""
    fn, _ = _make(hw=GPU_CLASS)
    with pytest.raises(ValueError, match="bound to hardware_class"):
        _run(fn("phi4-q4_K_M", LAPTOP_CLASS))


# --------------------------------------------------------------------------
# The measurement: cold/warm, tok/s, percentiles, memory
# --------------------------------------------------------------------------


def test_happy_path_gpu_class_measures_every_column():
    fake = FakeOllama(
        cold_load_ns=8_000_000_000,
        warm_load_ns=0,
        totals=[9_000_000_000, 1_000_000_000, 2_000_000_000, 3_000_000_000],
        eval_count=100,
        eval_duration=2_000_000_000,
        ps=_ps_body(size=6 * GIB, size_vram=6 * GIB),
    )
    fn, _ = _make(hw=GPU_CLASS, fake=fake, probes=3)
    out = _run(fn("phi4-q4_K_M", GPU_CLASS))

    assert out["telemetry_status"] == TELEMETRY_OK
    assert out["telemetry_error"] is None
    assert out["hardware_kind"] == KIND_GPU
    assert out["mem_kind"] == MEM_KIND_VRAM
    assert out["n_probes"] == 3
    assert out["tok_per_s"] == pytest.approx(50.0)
    # warm totals were 1s/2s/3s -> p50 = 2000ms
    assert out["latency_p50_ms"] == pytest.approx(2000.0)
    assert out["latency_p95_ms"] == pytest.approx(2900.0)
    assert out["mem_vram_bytes"] == 6 * GIB
    assert out["mem_ps_size_bytes"] == 6 * GIB
    assert out["class_budget_bytes"] == RLYEH_BUDGET
    assert out["fits_class"] is True
    assert out["fit_status"] == FIT_OK


def test_cold_vs_warm_surfaces_the_load_time_warmup_model_discards():
    """``benchmark_models.warmup_model`` (:338-346) measures a load time and
    consumes it only via ``dbg()``. We surface it — from the API, without
    forking that byte-frozen helper."""
    fake = FakeOllama(cold_load_ns=8_000_000_000, warm_load_ns=0)
    fn, _ = _make(fake=fake, probes=3)
    out = _run(fn("phi4-q4_K_M", GPU_CLASS))

    assert out["cold_load_ms"] == pytest.approx(8000.0)
    assert out["warm_load_ms"] == pytest.approx(0.0)
    # cold really is the FIRST call, after an unload
    assert fake.unloads == 1
    assert len(fake.generate_calls) == 4  # 1 cold + 3 warm


def test_the_probe_sequence_unloads_before_the_cold_probe():
    """A "cold" load measured while the model is still resident is not cold. The
    unload must happen first, and exactly once."""
    order = []
    fake = FakeOllama()

    async def unload():
        order.append("unload")
        fake.unloads += 1

    async def generate(tag):
        order.append("generate")
        return await FakeOllama.generate(fake, tag)

    fn = make_telemetry_fn(
        hardware_class=GPU_CLASS,
        probes=1,
        resolve_tag_fn=lambda mid: "fake:tag",
        generate_fn=generate,
        ps_fn=fake.ps,
        unload_fn=unload,
    )
    _run(fn("phi4-q4_K_M", GPU_CLASS))
    assert order[0] == "unload"
    assert order[1] == "generate"


def test_memory_is_a_peak_across_probes_not_one_snapshot():
    """A single ``/api/ps`` snapshot can miss the moment of highest occupancy."""
    sizes = iter([4 * GIB, 9 * GIB, 5 * GIB])
    fake = FakeOllama()

    async def ps():
        nxt = next(sizes)
        return _ps_body(size=nxt, size_vram=nxt)

    fn = make_telemetry_fn(
        hardware_class=GPU_CLASS,
        probes=3,
        resolve_tag_fn=lambda mid: "fake:tag",
        generate_fn=fake.generate,
        ps_fn=ps,
        unload_fn=fake.unload,
    )
    out = _run(fn("phi4-q4_K_M", GPU_CLASS))
    assert out["mem_vram_bytes"] == 9 * GIB


def test_tok_per_s_is_the_median_across_warm_probes():
    """One outlier probe must not set the reported throughput."""
    counts = iter([100, 100, 100, 100])
    durations = iter([2_000_000_000, 2_000_000_000, 20_000_000_000, 2_000_000_000])
    fake = FakeOllama()

    async def generate(tag):
        fake.generate_calls.append(tag)
        return _gen_response(
            eval_count=next(counts), eval_duration=next(durations),
            load_duration=0,
        )

    fn = make_telemetry_fn(
        hardware_class=GPU_CLASS,
        probes=3,
        resolve_tag_fn=lambda mid: "fake:tag",
        generate_fn=generate,
        ps_fn=fake.ps,
        unload_fn=fake.unload,
    )
    out = _run(fn("phi4-q4_K_M", GPU_CLASS))
    # warm rates: 50, 5, 50 -> median 50, not the 35 a mean would give
    assert out["tok_per_s"] == pytest.approx(50.0)


# --------------------------------------------------------------------------
# "N/A — exceeds class budget"
# --------------------------------------------------------------------------


def test_a_model_over_the_class_budget_is_flagged_exceeds_not_skipped():
    """A 30 GB model on the 8 GB laptop class. The fitness column renders
    ``"N/A — exceeds class budget"``, but ``route_score`` stays valid —
    routing accuracy is **hardware-invariant**, so the cell is still real data;
    it just must not be *recommended* for this class."""
    fake = FakeOllama(ps=_ps_body(size=30 * GIB, size_vram=30 * GIB))
    fn, _ = _make(hw=LAPTOP_CLASS, fake=fake, probes=3)
    out = _run(fn("qwen3-30b", LAPTOP_CLASS))

    assert out["telemetry_status"] == TELEMETRY_OK   # we measured it fine
    assert out["fits_class"] is False
    assert out["fit_status"] == FIT_EXCEEDS
    assert out["mem_vram_bytes"] == 30 * GIB
    assert out["class_budget_bytes"] == 8 * GIB
    # the telemetry itself is still genuine data
    assert out["tok_per_s"] == pytest.approx(50.0)


def test_the_same_model_fits_a_bigger_class():
    """The per-class axis actually bites: one model, two classes, two verdicts."""
    for cls, expect in [(LAPTOP_CLASS, False), (GPU_CLASS, True)]:
        fake = FakeOllama(ps=_ps_body(size=12 * GIB, size_vram=12 * GIB))
        fn, _ = _make(hw=cls, fake=fake, probes=1)
        out = _run(fn("ollama-phi4", cls))
        assert out["fits_class"] is expect


# --------------------------------------------------------------------------
# The CPU-only RSS substitute (BUILT + unit-tested; NOT live-verified)
# --------------------------------------------------------------------------


def test_cpu_class_reports_rss_delta_and_leaves_vram_none():
    """OQ-005(c). ⚠️ No CPU-only class is profiled live (fold-in §C) — this path
    ships hermetically tested only."""
    samples = iter([2 * GIB, 7 * GIB, 6 * GIB, 5 * GIB])  # baseline, then 3 probes
    fake = FakeOllama()
    fn = make_telemetry_fn(
        hardware_class=CPU_CLASS,
        probes=3,
        resolve_tag_fn=lambda mid: "fake:tag",
        generate_fn=fake.generate,
        ps_fn=fake.ps,
        unload_fn=fake.unload,
        rss_fn=lambda: next(samples),
    )
    out = _run(fn("llama-3_2-3b-q4_K_M", CPU_CLASS))

    assert out["hardware_kind"] == KIND_CPU
    assert out["mem_kind"] == MEM_KIND_RSS
    assert out["mem_rss_peak_bytes"] == 7 * GIB
    assert out["mem_rss_bytes"] == 5 * GIB   # peak 7 - baseline 2
    # The VRAM column must stay empty on a CPU class — never cross-populated.
    assert out["mem_vram_bytes"] is None
    assert out["mem_ps_size_bytes"] is None
    assert out["fits_class"] is True         # 5 GiB delta < 16 GiB budget
    # /api/ps is not consulted at all on a CPU class
    assert fake.ps_calls == 0


def test_cpu_class_fit_check_reads_the_rss_column():
    samples = iter([1 * GIB, 30 * GIB])
    fake = FakeOllama()
    fn = make_telemetry_fn(
        hardware_class=CPU_CLASS,
        probes=1,
        resolve_tag_fn=lambda mid: "fake:tag",
        generate_fn=fake.generate,
        ps_fn=fake.ps,
        unload_fn=fake.unload,
        rss_fn=lambda: next(samples),
    )
    out = _run(fn("qwen3-30b", CPU_CLASS))
    assert out["mem_rss_bytes"] == 29 * GIB
    assert out["fits_class"] is False
    assert out["fit_status"] == FIT_EXCEEDS


def test_cpu_class_rss_unmeasurable_is_none_not_zero():
    """Hazard 3, the sharpest instance in this module: a ``0`` RSS would sail
    through the fit-check as "costs no memory, fits everything" — a failed
    measurement rendering as the *best possible* result."""
    fake = FakeOllama()
    fn = make_telemetry_fn(
        hardware_class=CPU_CLASS,
        probes=3,
        resolve_tag_fn=lambda mid: "fake:tag",
        generate_fn=fake.generate,
        ps_fn=fake.ps,
        unload_fn=fake.unload,
        rss_fn=lambda: None,          # no ollama process visible
    )
    out = _run(fn("llama-3_2-3b-q4_K_M", CPU_CLASS))

    assert out["mem_rss_bytes"] is None
    assert out["mem_rss_peak_bytes"] is None
    assert out["fits_class"] is None
    assert out["fit_status"] == FIT_UNKNOWN
    # the throughput numbers are still fine — only the memory column failed
    assert out["tok_per_s"] == pytest.approx(50.0)


def test_rss_delta_is_none_when_the_baseline_is_missing():
    """A delta needs both operands. Without a baseline it must not silently
    become the absolute peak."""
    samples = iter([None, 7 * GIB])
    fake = FakeOllama()
    fn = make_telemetry_fn(
        hardware_class=CPU_CLASS,
        probes=1,
        resolve_tag_fn=lambda mid: "fake:tag",
        generate_fn=fake.generate,
        ps_fn=fake.ps,
        unload_fn=fake.unload,
        rss_fn=lambda: next(samples),
    )
    out = _run(fn("llama-3_2-3b-q4_K_M", CPU_CLASS))
    assert out["mem_rss_peak_bytes"] == 7 * GIB
    assert out["mem_rss_bytes"] is None
    assert out["fit_status"] == FIT_UNKNOWN


def test_sample_ollama_rss_returns_none_when_no_ollama_process():
    """Never ``0``. Also documents the PID-namespace constraint: a remote or
    separately-containerised Ollama is simply invisible to psutil."""

    class FakeProc:
        def __init__(self, name):
            self.info = {"name": name, "cmdline": [name]}

        def memory_info(self):
            raise AssertionError("must not be sampled for a non-ollama process")

    assert sample_ollama_rss(proc_iter=lambda: [FakeProc("nginx")]) is None
    assert sample_ollama_rss(proc_iter=lambda: []) is None


def test_sample_ollama_rss_sums_matching_processes():
    class FakeProc:
        def __init__(self, name, rss, cmdline=None):
            self.info = {"name": name, "cmdline": cmdline or [name]}
            self._rss = rss

        def memory_info(self):
            return type("MI", (), {"rss": self._rss})()

    procs = [
        FakeProc("ollama", 3 * GIB),
        FakeProc("python", 1 * GIB, cmdline=["ollama", "serve"]),
        FakeProc("nginx", 99 * GIB),
    ]
    assert sample_ollama_rss(proc_iter=lambda: procs) == 4 * GIB


# --------------------------------------------------------------------------
# Hazard 3 — a failed measurement is None + a status, never a number
# --------------------------------------------------------------------------


def test_generate_failure_yields_null_telemetry_and_never_raises():
    """This runs inside a sweep with hours invested. A telemetry fault degrades
    the cell's telemetry; it must not kill the sweep and must not fabricate."""
    fake = FakeOllama(generate_raises=RuntimeError("connection refused"))
    fn, _ = _make(fake=fake, probes=3)
    out = _run(fn("phi4-q4_K_M", GPU_CLASS))

    assert out["telemetry_status"] == TELEMETRY_FAILED
    assert "connection refused" in out["telemetry_error"]
    for key in (
        "tok_per_s", "latency_p50_ms", "latency_p95_ms", "cold_load_ms",
        "warm_load_ms", "mem_vram_bytes", "mem_rss_bytes", "fits_class",
    ):
        assert out[key] is None, f"{key} must be None on a failed measurement"
    assert out["fit_status"] == FIT_UNKNOWN
    assert out["n_probes"] == 0


def test_unload_failure_yields_null_telemetry():
    fake = FakeOllama()

    async def boom():
        raise RuntimeError("ollama unreachable")

    fn = make_telemetry_fn(
        hardware_class=GPU_CLASS,
        probes=1,
        resolve_tag_fn=lambda mid: "fake:tag",
        generate_fn=fake.generate,
        ps_fn=fake.ps,
        unload_fn=boom,
    )
    out = _run(fn("phi4-q4_K_M", GPU_CLASS))
    assert out["telemetry_status"] == TELEMETRY_FAILED
    assert "ollama unreachable" in out["telemetry_error"]
    assert out["tok_per_s"] is None


def test_probes_that_return_no_counters_are_failed_not_ok():
    """The HTTP calls "succeeded" but told us nothing. That is not ``ok``."""
    fake = FakeOllama()

    async def generate(tag):
        return {"model": tag, "done": True}   # every counter absent

    fn = make_telemetry_fn(
        hardware_class=GPU_CLASS,
        probes=3,
        resolve_tag_fn=lambda mid: "fake:tag",
        generate_fn=generate,
        ps_fn=fake.ps,
        unload_fn=fake.unload,
    )
    out = _run(fn("phi4-q4_K_M", GPU_CLASS))
    assert out["telemetry_status"] == TELEMETRY_FAILED
    assert "nothing was measured" in out["telemetry_error"]
    assert out["tok_per_s"] is None
    assert out["latency_p50_ms"] is None


def test_unresolvable_model_tag_yields_null_telemetry():
    """The seam hands us a **catalog card id**; ``/api/generate`` needs an
    **Ollama tag**. A card with no tag cannot be addressed."""
    fn = make_telemetry_fn(
        hardware_class=GPU_CLASS,
        resolve_tag_fn=lambda mid: None,
    )
    out = _run(fn("ghost-model", GPU_CLASS))
    assert out["telemetry_status"] == TELEMETRY_FAILED
    assert "no ollama tag" in out["telemetry_error"]
    assert out["tok_per_s"] is None


def test_tag_resolver_raising_yields_null_telemetry():
    def boom(_mid):
        raise RuntimeError("catalog exploded")

    fn = make_telemetry_fn(hardware_class=GPU_CLASS, resolve_tag_fn=boom)
    out = _run(fn("phi4-q4_K_M", GPU_CLASS))
    assert out["telemetry_status"] == TELEMETRY_FAILED
    assert "catalog exploded" in out["telemetry_error"]


def test_failed_telemetry_still_carries_every_key():
    """A renderer must never have to distinguish "absent key" from "failed
    measurement" — ``telemetry_status`` alone answers that."""
    fake = FakeOllama(generate_raises=RuntimeError("boom"))
    fn, _ = _make(fake=fake)
    out = _run(fn("phi4-q4_K_M", GPU_CLASS))
    assert set(telemetry_keys()) == set(out)


# --------------------------------------------------------------------------
# Hazard 1 — the columns must survive cell_to_doc's strict projection
# --------------------------------------------------------------------------


def test_every_telemetry_key_is_mapped_in_the_matrix_runner_TEMPLATE():
    """⚠️ The one that fails invisibly. ``TEMPLATE`` is ``dynamic: strict`` and
    ``cell_to_doc`` projects to mapped keys only — an unmapped telemetry column
    is **silently dropped from the index** while still appearing in the JSONL,
    so you would see the data locally and never in a dashboard."""
    from project.ai.tests.eval.matrix_runner import TEMPLATE

    mapped = set(TEMPLATE["template"]["mappings"]["properties"])
    missing = sorted(set(telemetry_keys()) - mapped)
    assert not missing, (
        f"telemetry columns absent from matrix_runner.TEMPLATE: {missing} — "
        f"they will be silently dropped from OpenSearch. Add them to TEMPLATE "
        f"and bump _meta.mapping_version."
    )


def test_mapping_version_was_bumped_for_the_telemetry_columns():
    from project.ai.tests.eval.matrix_runner import TEMPLATE

    meta = TEMPLATE["template"]["mappings"]["_meta"]
    assert meta["mapping_version"] >= 2, (
        "adding mapped properties without bumping _meta.mapping_version leaves "
        "a deployed index template indistinguishable from the old one"
    )


def test_telemetry_columns_survive_cell_to_doc():
    from project.ai.tests.eval.matrix_runner import cell_to_doc

    fake = FakeOllama(ps=_ps_body(size=6 * GIB, size_vram=6 * GIB))
    fn, _ = _make(fake=fake, probes=3)
    telemetry = _run(fn("phi4-q4_K_M", GPU_CLASS))

    cell = {
        "schema": "model_fitness/1.0",
        "run_id": "r1",
        "timestamp": "2026-07-16T00:00:00+00:00",
        "model": "phi4-q4_K_M",
        "hardware_class": GPU_CLASS,
        "status": "ok",
        "route_score": 0.9,
        "records": [{"bulky": "detail"}],
        **telemetry,
    }
    doc = cell_to_doc(cell)

    assert doc["tok_per_s"] == pytest.approx(50.0)
    assert doc["mem_vram_bytes"] == 6 * GIB
    assert doc["mem_kind"] == MEM_KIND_VRAM
    assert doc["fits_class"] is True
    assert doc["fit_status"] == FIT_OK
    assert doc["latency_p50_ms"] is not None
    assert doc["cold_load_ms"] is not None
    assert doc["class_budget_bytes"] == RLYEH_BUDGET
    # the bulky detail is still dropped
    assert "records" not in doc


def test_cell_to_doc_omits_unmeasured_numbers_rather_than_zeroing_them():
    """``cell_to_doc`` drops ``None`` values, so a failed measurement leaves the
    column **absent** in OpenSearch — never ``0``. ``telemetry_status`` is what
    survives to explain the absence."""
    from project.ai.tests.eval.matrix_runner import cell_to_doc

    fake = FakeOllama(generate_raises=RuntimeError("boom"))
    fn, _ = _make(fake=fake)
    telemetry = _run(fn("phi4-q4_K_M", GPU_CLASS))

    doc = cell_to_doc({"model": "phi4-q4_K_M", "run_id": "r1", **telemetry})
    assert "tok_per_s" not in doc
    assert "mem_vram_bytes" not in doc
    assert "fits_class" not in doc
    assert doc["telemetry_status"] == TELEMETRY_FAILED
    assert doc["telemetry_error"]


def test_telemetry_keys_never_collide_with_matrix_runner_cell_keys():
    """The merge is a plain ``cell.update(...)``, so a collision on ``status`` or
    ``error`` would silently overwrite the runner's outage-vs-result signal —
    the single worst thing this module could do."""
    from project.ai.tests.eval.matrix_runner import _cell_base

    base = _cell_base("m", "hw", "run", "sha", "test", None, 3, 39)
    owned = set(base) | {
        "status", "error", "route_score", "param_score", "records", "n_errors",
    }
    collisions = sorted(set(telemetry_keys()) & owned)
    assert not collisions, (
        f"telemetry keys would clobber matrix_runner cell keys: {collisions}"
    )


# --------------------------------------------------------------------------
# End-to-end through the real matrix_runner seam
# --------------------------------------------------------------------------


def test_telemetry_merges_into_a_real_matrix_cell():
    """The contract that matters: ``run_matrix(telemetry_fn=...)`` merges our
    dict into the cell, alongside the hardware-invariant routing score."""
    from project.ai.tests.eval.loader import CorpusRecord
    from project.ai.tests.eval.matrix_runner import run_matrix

    records = [
        CorpusRecord(
            id="t1", query="show DNS traffic from 10.0.0.1", surface="arkime",
            expected_tool="arkime:open", expected_params={}, category="c",
            stratum="core", split="test",
        )
    ]

    class FakeSelection:
        tool = "arkime:open"
        safe = True
        params = {}

    async def select(record, run_index):
        return FakeSelection()

    fake = FakeOllama(ps=_ps_body(size=6 * GIB, size_vram=6 * GIB))
    telemetry_fn, _ = _make(fake=fake, probes=3)

    cells = _run(
        run_matrix(
            models=["phi4-q4_K_M"],
            hardware_class=GPU_CLASS,
            records=records,
            runs=1,
            git_sha="deadbeef",
            select_fn_factory=lambda mid, cm: select,
            telemetry_fn=telemetry_fn,
        )
    )

    assert len(cells) == 1
    cell = cells[0]
    # the runner's own contract is intact — telemetry did not clobber it
    assert cell["status"] == "ok"
    assert cell["route_score"] == pytest.approx(1.0)
    assert cell["hardware_class"] == GPU_CLASS
    # ...and ours rode along
    assert cell["tok_per_s"] == pytest.approx(50.0)
    assert cell["mem_vram_bytes"] == 6 * GIB
    assert cell["mem_kind"] == MEM_KIND_VRAM
    assert cell["fits_class"] is True
    assert cell["cold_load_ms"] == pytest.approx(8000.0)


def test_telemetry_failure_does_not_break_a_matrix_cell():
    """A dead Ollama telemetry probe must not lose the routing score that was
    already successfully measured."""
    from project.ai.tests.eval.loader import CorpusRecord
    from project.ai.tests.eval.matrix_runner import run_matrix

    records = [
        CorpusRecord(
            id="t1", query="q", surface="", expected_tool="unknown",
            expected_params={}, category="c", stratum="core", split="test",
        )
    ]

    class FakeSelection:
        tool = "unknown"
        safe = True
        params = {}

    async def select(record, run_index):
        return FakeSelection()

    fake = FakeOllama(generate_raises=RuntimeError("relay down"))
    telemetry_fn, _ = _make(fake=fake, probes=3)

    cells = _run(
        run_matrix(
            models=["phi4-q4_K_M"],
            hardware_class=GPU_CLASS,
            records=records,
            runs=1,
            git_sha="deadbeef",
            select_fn_factory=lambda mid, cm: select,
            telemetry_fn=telemetry_fn,
        )
    )
    cell = cells[0]
    assert cell["status"] == "ok"
    assert cell["route_score"] == pytest.approx(1.0)   # still real
    assert cell["telemetry_status"] == TELEMETRY_FAILED
    assert cell["tok_per_s"] is None


def test_hardware_classes_registry_is_not_accidentally_empty():
    assert set(HARDWARE_CLASSES) >= {
        GPU_CLASS, "mythos-laptop-gpu-8gb", "mythos-laptop-gpu-16gb", CPU_CLASS,
    }
    for cid, hw in HARDWARE_CLASSES.items():
        assert hw.class_id == cid
        assert hw.kind in (KIND_GPU, KIND_CPU)
        assert hw.mem_budget_bytes > 0
