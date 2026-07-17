#!/usr/bin/env python3
"""**Hardware-class telemetry** for the model-fitness matrix — tok/s, the memory
column, cold-vs-warm and p50/p95, plus the per-class fit-check
(prop-grounding-0709 M2-I2-03, implements the hardware half of
``prop-grounding-0709/P4.2``).

This module fills the seam ``matrix_runner`` declared and deliberately left
unimplemented::

    telemetry_fn(model_id, hardware_class) -> Awaitable[dict]

:func:`make_telemetry_fn` returns exactly that callable; its dict is merged into
the matrix cell by ``matrix_runner._score_cell``. Routing accuracy is
**hardware-invariant** (scored once, by the sibling's ``route_score``); latency
and the memory column are what actually vary per class, and they are what this
module measures.

Telemetry source — Ollama's own API, no extra dependency
--------------------------------------------------------
Per **OQ-005(b)** (resolved 2026-07-13, rcooley): **no NVML, no ``nvidia-smi``**,
no new dependency. Every number below comes from Ollama itself:

* **tok/s** — ``/api/generate``'s ``eval_count`` / ``eval_duration``. Field names
  verified against the vendored ``ollama`` client's ``BaseGenerateResponse``
  (``ollama/_types.py:243-259``), which is a transitive dep of
  ``langchain-ollama`` — not from memory. **Durations are nanoseconds.**
* **memory** — ``/api/ps``'s ``size`` (total resident) and ``size_vram`` (the
  VRAM-resident portion), per ``ollama/_types.py:582-592`` (``ProcessResponse``).
* **cold-vs-warm** — ``/api/generate``'s ``load_duration``. ``benchmark_models.
  warmup_model`` (``:338-346``) already measures a load time and then throws it
  away into ``dbg()``; rather than fork that helper (``benchmark_models.py`` is
  byte-frozen for CLI-baseline comparability, OQ-005(a)) this module runs its
  own controlled unload -> cold probe -> warm probes cycle and reads the load
  time straight from the API.
* **p50/p95** — over the warm probes' ``total_duration``.

The memory column is two columns, never one number
---------------------------------------------------
An explicit OQ-005 requirement (and an M2-I2-05 dependency): VRAM and the
CPU-only peak-RSS/RAM-delta substitute **must never be silently compared**, so
they are returned under **distinct keys** with an explicit kind marker
(:data:`MEM_KIND_VRAM` / :data:`MEM_KIND_RSS` in ``mem_kind``, plus
``hardware_kind``). There is deliberately **no merged "memory" key**. A GPU class
populates ``mem_vram_bytes`` and leaves ``mem_rss_bytes`` ``None``; a CPU-only
class does the reverse. The fit-check reads whichever column applies to the
class and reports only a boolean + a status — it never emits a merged figure
either.

``mem_ps_size_bytes`` (``/api/ps``'s ``size``) is carried alongside
``mem_vram_bytes`` as disclosure, because on a small class a model that
**partially offloads** to CPU reports ``size_vram < size``: reading
``size_vram`` alone would make a spilling — and therefore very slow — model look
like a comfortable fit.

⚠️ The CPU-only path ships hermetically tested ONLY
----------------------------------------------------
Fold-in §C pinned the live classes to rlyeh's GPU and one mythos GPU laptop.
**Phase 3 (2026-07-16) reduced this to rlyeh alone** (operator decision):
``mythos-gpulap1`` has an RTX 5000 Ada Laptop GPU but **no NVIDIA driver and no
ollama**, and is a live kubelet node, so its VRAM was never measurable and the
class was dropped rather than guessed at. See :data:`HARDWARE_CLASSES` — the
rlyeh budget was also **corrected there from a fabricated 24 GiB to a measured
49140 MiB**. **No CPU-only class is being profiled**, so
:func:`sample_ollama_rss` and the whole ``mem_rss_bytes`` path are **built and
unit-tested but never live-verified**. This is recorded, not dropped (the path is
in the issue spec and in the OQ-005 resolution). It additionally carries a
**structural constraint worth knowing before anyone trusts it**: ``psutil`` can
only see processes in its **own** PID namespace, so the RSS substitute is
meaningful **only when the harness runs on the same host/namespace as the Ollama
server** — the co-located single-box shape a CPU-only class actually has. When no
Ollama process is visible, :func:`sample_ollama_rss` returns **``None``**, never
``0`` — see the hazard below.

A failed measurement is ``None`` + a status, never a number
------------------------------------------------------------
Mirrors ``matrix_runner``'s contract that ``route_score``/``param_score`` are
``None`` whenever ``status != "ok"``. A ``0`` tok/s that reads as "very slow"
instead of "we failed to measure" is exactly the defect class this initiative
keeps catching, so:

* every numeric key is ``None`` unless it was genuinely measured;
* ``telemetry_status`` is :data:`TELEMETRY_FAILED` with a ``telemetry_error``
  whenever anything went wrong — the measurement never raises into the sweep;
* ``eval_duration == 0`` yields ``tok_per_s=None``, not a division result and not
  a ``0.0``;
* ``fits_class`` is ``None`` (``fit_status=`` :data:`FIT_UNKNOWN`) when the
  memory column could not be measured — you cannot fit-check what you did not
  measure.

**This module never writes the cell's own ``status``/``error`` keys** (that would
clobber ``matrix_runner``'s outage-vs-result signal when the dict is merged), and
:func:`telemetry_keys` + a test pin that non-collision.

Injectable seams (hermetic testability)
---------------------------------------
Mirrors the ``corpus_fitness_tier_emit`` pure-projection + injectable-IO
convention: the pure math (:func:`tok_per_s`, :func:`percentile`,
:func:`ps_resident_sizes`, :func:`fit_check`) is stdlib-only and directly
testable, and every live operation is a seam — ``generate_fn`` / ``ps_fn`` /
``unload_fn`` / ``rss_fn`` / ``resolve_tag_fn`` — so the unit tests run with **no
live Ollama and no network**.

This file is an importable module, NOT a pytest module — its filename
intentionally does not match ``test_*``. The hermetic tests live in
``test_hardware_telemetry.py``; live telemetry is the operator's Phase-3
``docker exec`` run on rlyeh (pytest is not installed in the api container).
"""

from __future__ import annotations

import logging
import math
import os
import statistics
import sys
from dataclasses import dataclass
from typing import Awaitable, Callable, Iterable, Sequence

# Make ``project.ai.*`` importable when invoked from ``api/`` (PYTHONPATH=.) or
# from the repo root. Mirrors the matrix_runner / benchmark_models shim.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

LOG = logging.getLogger(__name__)

__all__ = [
    "DEFAULT_KEEP_ALIVE",
    "DEFAULT_PROBES",
    "DEFAULT_PROBE_PROMPT",
    "FIT_EXCEEDS",
    "FIT_EXCEEDS_RENDER",
    "FIT_OK",
    "FIT_UNKNOWN",
    "HARDWARE_CLASSES",
    "KIND_CPU",
    "KIND_GPU",
    "MEM_KIND_RSS",
    "MEM_KIND_VRAM",
    "TELEMETRY_FAILED",
    "TELEMETRY_OK",
    "HardwareClass",
    "fit_check",
    "get_hardware_class",
    "make_telemetry_fn",
    "measure_telemetry",
    "percentile",
    "ps_resident_sizes",
    "sample_ollama_rss",
    "telemetry_keys",
    "tok_per_s",
]

_GIB = 1024 ** 3
#: `nvidia-smi` reports VRAM in MiB, so a measured budget is expressed in the
#: units it was measured in rather than rounded to GiB (see HARDWARE_CLASSES).
_MIB = 1024 ** 2

#: Nanoseconds per millisecond — every Ollama duration field is in **ns**.
_NS_PER_MS = 1_000_000
#: Nanoseconds per second.
_NS_PER_S = 1_000_000_000

#: Hardware-class kinds. The kind decides which memory column applies.
KIND_GPU = "gpu"
KIND_CPU = "cpu"

#: Memory-column kinds — the explicit marker that keeps VRAM and the CPU-only
#: RSS substitute from ever being silently compared (OQ-005 requirement).
MEM_KIND_VRAM = "vram"
MEM_KIND_RSS = "rss"

#: Telemetry statuses. ``failed`` carries ``None`` for every number.
TELEMETRY_OK = "ok"
TELEMETRY_FAILED = "failed"

#: Fit-check statuses.
FIT_OK = "fits"
FIT_EXCEEDS = "exceeds_budget"
FIT_UNKNOWN = "unknown"

#: What M2-I2-05 renders in the memory/fitness column of a cell whose model
#: exceeds its class budget (the issue's literal string). Exported so the
#: renderer does not re-invent it and the two surfaces cannot drift.
FIT_EXCEEDS_RENDER = "N/A — exceeds class budget"

#: Warm probes per cell. **Odd by contract** — :func:`statistics.median` averages
#: the two middles on an even N (the same trap ``matrix_runner._validate_runs``
#: guards, for the same reason).
#:
#: ⚠️ 9 probes makes ``latency_p95_ms`` the interpolated top of a 9-sample tail,
#: i.e. very close to the max. That is a real precision limit, not a hidden one:
#: ``n_probes`` is emitted on every cell so M2-I2-05 can disclose it rather than
#: present p95 as a distributional claim it cannot support.
DEFAULT_PROBES = 9

#: The probe prompt. Deliberately trivial and fixed: this measures the *engine's*
#: throughput on a class, not the routing prompt's quality (that is
#: ``route_score``'s job, and it is hardware-invariant).
DEFAULT_PROBE_PROMPT = "hi"

#: Bounds residency between probes — ``keep_alive`` is what stops a swept model
#: from lingering in VRAM. Long enough that the warm probes stay genuinely warm.
#:
#: **Phase-3 correction (2026-07-16):** this constant's rationale used to read
#: "the M2-I1 live sweep hit CUDA OOM at ~24 GB", implying a 24 GB ceiling. That
#: was a **misdiagnosis** — rlyeh's cards are 49140 MiB each. M2-I1 OOM'd because
#: an unrelated vLLM occupies GPU 0 (~43.7 GB of 49140 MiB), so accumulating
#: models had far less headroom than the box appears to offer. Bounding residency
#: is still the right defence — the reason is **contention, not capacity**.
DEFAULT_KEEP_ALIVE = "5m"

#: Default per-probe HTTP timeout (seconds). A cold load of a large model on a
#: laptop class is slow; this is not the inference budget.
DEFAULT_TIMEOUT = 180.0


@dataclass(frozen=True)
class HardwareClass:
    """One profiled hardware class: what it is, and what a model may cost on it.

    ``mem_budget_bytes`` is the class's memory ceiling — VRAM on a
    :data:`KIND_GPU` class, RAM on a :data:`KIND_CPU` one — and is what
    :func:`fit_check` reads. It is deliberately the *nominal* class size: the
    matrix answers "which model should I run on this class of box?", so the
    budget is the class's advertised capacity, not one machine's free memory at
    one moment.
    """

    class_id: str
    kind: str
    mem_budget_bytes: int
    label: str

    @property
    def mem_kind(self) -> str:
        """Which memory column applies — :data:`MEM_KIND_VRAM` or
        :data:`MEM_KIND_RSS`. The fit-check and M2-I2-05's renderer both branch
        on this rather than guessing from the class id."""
        return MEM_KIND_VRAM if self.kind == KIND_GPU else MEM_KIND_RSS


#: The registered classes.
#:
#: **⚠️ Phase-3 correction (2026-07-16). Only ``rlyeh-gpu-48gb`` is MEASURED.**
#: This registry previously carried ``rlyeh-gpu-24gb`` at a 24 GiB budget. That
#: number was **wrong, and it was never measured** — the operator inferred a card
#: size from an OOM *symptom* recorded in the M2-I1 notes and wrote it into a
#: customer-facing class label. ``nvidia-smi`` on rlyeh reports **2 x NVIDIA
#: RTX 6000 Ada Generation, 49140 MiB each**. The real cause of M2-I1's OOM was
#: **contention, not capacity**: an unrelated root-owned vLLM
#: (``Devstral-Small-24B``, ``--tensor-parallel-size=1``) holds ~43.7 GB on GPU 0,
#: leaving it ~2.6 GB free while GPU 1 sits empty. An inference wearing a
#: measurement's clothes is the exact defect class this iteration exists to catch;
#: it is recorded here rather than quietly corrected.
#:
#: Per :class:`HardwareClass`, a budget is the class's **advertised capacity**,
#: not one box's free VRAM at one moment — so the vLLM occupant does *not* lower
#: this budget. It only dictates *which* GPU a live sweep may use.
#:
#: ⚠️ **The ``mythos-laptop-*`` budgets are UNVERIFIED INFERENCES — never measured,
#: never profiled.** ``mythos-gpulap1`` does have an RTX 5000 Ada Generation Laptop
#: GPU (confirmed via ``lspci``), but the host has **no NVIDIA driver loaded**
#: (no ``/dev/nvidia*``) and **no ollama binary**, and it is a live kubelet node —
#: so its VRAM could not be read and the class was **dropped from the live sweep
#: (operator decision, 2026-07-16)**. The 8/16 GiB figures are guesses at a spec,
#: exactly the kind of number the rlyeh correction above exists to warn about.
#: **Do not fit-check against them and do not render them as measured** until a
#: driver is provisioned and ``nvidia-smi`` is actually read.
#:
#: ⚠️ ``cpu-only-16gb`` is **built but not live-verified** — no CPU-only class is
#: being profiled this round (fold-in §C). It exists because OQ-005(c) requires
#: the RSS substitute to be built, and because a registry entry is what makes
#: that path testable at all. Do not read a CPU-only row as measured until a
#: live run produces one.
HARDWARE_CLASSES: dict[str, HardwareClass] = {
    "rlyeh-gpu-48gb": HardwareClass(
        class_id="rlyeh-gpu-48gb",
        kind=KIND_GPU,
        # MEASURED, not inferred: `nvidia-smi --query-gpu=memory.total` reports
        # 49140 MiB on both cards (2026-07-16). Kept in the units nvidia-smi
        # reports rather than rounded to "48 GiB", so the provenance is legible.
        mem_budget_bytes=49140 * _MIB,
        label="rlyeh GPU — NVIDIA RTX 6000 Ada Generation (49140 MiB VRAM, measured)",
    ),
    "mythos-laptop-gpu-8gb": HardwareClass(
        class_id="mythos-laptop-gpu-8gb",
        kind=KIND_GPU,
        mem_budget_bytes=8 * _GIB,
        label="mythos GPU laptop (8 GB VRAM) — UNVERIFIED, VRAM never measured, never profiled",
    ),
    "mythos-laptop-gpu-16gb": HardwareClass(
        class_id="mythos-laptop-gpu-16gb",
        kind=KIND_GPU,
        mem_budget_bytes=16 * _GIB,
        label="mythos GPU laptop (16 GB VRAM) — UNVERIFIED, VRAM never measured, never profiled",
    ),
    "cpu-only-16gb": HardwareClass(
        class_id="cpu-only-16gb",
        kind=KIND_CPU,
        mem_budget_bytes=16 * _GIB,
        label="CPU-only box (16 GB RAM) — RSS substitute, NOT live-verified",
    ),
}


def get_hardware_class(class_id: str) -> HardwareClass:
    """Look up a profiled class by id. Raises :class:`ValueError` if unknown.

    **Raises rather than degrading**, and is called at
    :func:`make_telemetry_fn` time — i.e. *before* the sweep constructs a
    catalog, a graph or a chat model. A wrong ``--hardware-class`` is a config
    error, not a measurement failure: silently degrading it would attach real
    telemetry to a class whose budget nobody defined, and the fit-check would
    then be meaningless while still rendering as a number. This is the same
    validate-arguments-first discipline that ``matrix_runner`` applies to
    ``runs`` and to its empty-population guards, and it exists because the
    sibling initiative twice shipped bugs that lived *upstream* of every
    assertion.
    """
    try:
        return HARDWARE_CLASSES[class_id]
    except KeyError:
        raise ValueError(
            f"unknown hardware_class {class_id!r}: no budget is defined for it, "
            f"so its fit-check would be meaningless. Known classes: "
            f"{sorted(HARDWARE_CLASSES)}. Add one to HARDWARE_CLASSES rather "
            f"than profiling against an undefined budget."
        ) from None


# --------------------------------------------------------------------------
# Pure math + parsing (stdlib-only, directly testable — the tier_emit shape)
# --------------------------------------------------------------------------


def tok_per_s(eval_count: int | None, eval_duration_ns: int | None) -> float | None:
    """Generation throughput from Ollama's own counters. **``None`` on failure.**

    ``eval_count`` is the number of tokens generated and ``eval_duration`` the
    nanoseconds spent generating them (``ollama/_types.py:255-259``); both are
    ``Optional`` in the client's own model, so both are genuinely absent
    sometimes.

    Returns ``None`` — never ``0.0`` — when either field is missing or
    non-positive. A ``0.0`` here would render as "this model is catastrophically
    slow" when the truth is "we did not measure it", which is precisely the
    defect this initiative keeps catching.
    """
    if not eval_count or not eval_duration_ns or eval_duration_ns <= 0:
        return None
    if eval_count < 0:
        return None
    return float(eval_count) / (float(eval_duration_ns) / _NS_PER_S)


def _ns_to_ms(ns: int | None) -> float | None:
    """Nanoseconds -> milliseconds. ``None`` in, ``None`` out.

    ``0`` is preserved as ``0.0``: a *warm* ``load_duration`` of zero is a real,
    meaningful measurement (the model was already resident), unlike a missing
    field.
    """
    if ns is None:
        return None
    return float(ns) / _NS_PER_MS


def percentile(values: Sequence[float], q: float) -> float | None:
    """Linear-interpolated percentile of ``values``. ``None`` on an empty input.

    Stdlib-only and deterministic (no numpy — this module adds no dependency, per
    OQ-005(b)). ``q`` is in ``0..100``. Matches the common
    "linear interpolation between closest ranks" definition, so p50 agrees with
    :func:`statistics.median`.
    """
    if not values:
        return None
    if not 0 <= q <= 100:
        raise ValueError(f"q must be in 0..100, got {q!r}")
    xs = sorted(float(v) for v in values)
    if len(xs) == 1:
        return xs[0]
    pos = (len(xs) - 1) * (q / 100.0)
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return xs[int(pos)]
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def _ps_entry_for(models: Iterable[dict], tag: str) -> dict | None:
    """Find ``tag``'s entry in an ``/api/ps`` ``models`` list. ``None`` if absent.

    Tolerant of the ``:latest`` implicit tag exactly the way
    ``benchmark_models.ensure_model_pulled`` (``:285-294``) already is — Ollama
    reports ``phi4:latest`` for a model pulled as ``phi4`` — and checks both the
    ``model`` and ``name`` fields, which ``ProcessResponse.Model`` declares
    separately and both ``Optional``.
    """
    want = tag if ":" in tag else f"{tag}:latest"
    for m in models or []:
        for key in ("model", "name"):
            value = m.get(key)
            if value and (value == tag or value == want):
                return m
    return None


def ps_resident_sizes(
    models: Iterable[dict], tag: str
) -> tuple[int | None, int | None]:
    """``(size, size_vram)`` for ``tag`` from an ``/api/ps`` payload's models list.

    ``size`` is the model's total resident footprint and ``size_vram`` the part
    of it that is actually in VRAM (``ollama/_types.py:587-589``). When
    ``size_vram < size`` the model is **partially offloaded to CPU** — it is
    spilling, and is therefore slow; :func:`fit_check` still reads ``size_vram``
    (that *is* the VRAM cost) but ``mem_ps_size_bytes`` is emitted alongside so
    the spill is visible rather than flattering.

    Returns ``(None, None)`` when the model is not resident — never ``(0, 0)``.
    """
    entry = _ps_entry_for(models, tag)
    if entry is None:
        return None, None
    size = entry.get("size")
    size_vram = entry.get("size_vram")
    return (
        int(size) if isinstance(size, (int, float)) else None,
        int(size_vram) if isinstance(size_vram, (int, float)) else None,
    )


def fit_check(
    hw: HardwareClass, *, mem_bytes: int | None
) -> tuple[bool | None, str]:
    """Does a model fit its class? ``(fits, fit_status)``.

    ``mem_bytes`` is **whichever column applies to the class** — VRAM on a GPU
    class, the RSS/RAM-delta substitute on a CPU-only one — resolved by the
    caller from ``hw.mem_kind``. This function never sees two columns at once
    and so cannot compare across kinds.

    Returns ``(None,`` :data:`FIT_UNKNOWN` ``)`` when ``mem_bytes`` is ``None``:
    an unmeasured model is not a fitting model, and it is not a non-fitting one
    either. Rendering a failed measurement as ``fits_class=False`` would be a
    fabricated result in exactly the way a ``0.0`` score would be.
    """
    if mem_bytes is None:
        return None, FIT_UNKNOWN
    if mem_bytes > hw.mem_budget_bytes:
        return False, FIT_EXCEEDS
    return True, FIT_OK


def telemetry_keys() -> tuple[str, ...]:
    """Every key :func:`measure_telemetry` can emit — the merged-cell contract.

    Exported so M2-I2-05 can enumerate the telemetry columns without hardcoding
    them, and so a test can pin that **none of them collides with a key
    ``matrix_runner._cell_base`` already owns**. The merge in
    ``matrix_runner._score_cell`` is a plain ``cell.update(...)``, so a collision
    on ``status`` or ``error`` would silently overwrite the runner's
    outage-vs-result signal — the single worst thing this module could do.
    """
    return (
        "telemetry_status",
        "telemetry_error",
        "hardware_kind",
        "mem_kind",
        "n_probes",
        "tok_per_s",
        "latency_p50_ms",
        "latency_p95_ms",
        "cold_load_ms",
        "warm_load_ms",
        "mem_vram_bytes",
        "mem_ps_size_bytes",
        "mem_rss_bytes",
        "mem_rss_peak_bytes",
        "class_budget_bytes",
        "fits_class",
        "fit_status",
    )


def _empty_telemetry(hw: HardwareClass) -> dict:
    """The all-``None`` telemetry shape — the base every result starts from.

    Every cell carries the *same* keys whether or not the measurement worked, so
    a downstream renderer never has to distinguish "absent key" from "failed
    measurement": ``telemetry_status`` alone answers that.
    """
    return {
        "telemetry_status": TELEMETRY_FAILED,
        "telemetry_error": None,
        "hardware_kind": hw.kind,
        "mem_kind": hw.mem_kind,
        "n_probes": 0,
        "tok_per_s": None,
        "latency_p50_ms": None,
        "latency_p95_ms": None,
        "cold_load_ms": None,
        "warm_load_ms": None,
        "mem_vram_bytes": None,
        "mem_ps_size_bytes": None,
        "mem_rss_bytes": None,
        "mem_rss_peak_bytes": None,
        "class_budget_bytes": hw.mem_budget_bytes,
        "fits_class": None,
        "fit_status": FIT_UNKNOWN,
    }


# --------------------------------------------------------------------------
# Live IO defaults (each one an injectable seam)
# --------------------------------------------------------------------------


def sample_ollama_rss(*, proc_iter=None) -> int | None:
    """Summed RSS (bytes) of the local Ollama server process(es). ``None`` if none.

    The CPU-only substitute for VRAM (**OQ-005(c)**), using ``psutil`` — already
    a production dependency (``api/requirements.txt:9``), so this adds nothing.

    ⚠️ **Two honesty constraints, both load-bearing:**

    1. ``psutil`` sees only its **own PID namespace**. A remote or
       separately-containerised Ollama is invisible here, so this is meaningful
       only on a **co-located** box — which is the shape a CPU-only class has
       anyway (one machine running both), but it is *not* the shape of the GPU
       classes, where ``/api/ps`` is the only valid source.
    2. **Returns ``None``, never ``0``**, when no Ollama process is visible. A
       ``0`` would sail through the fit-check as "costs no memory, fits
       everything" — a failed measurement rendering as the best possible result.

    This whole path is **not live-verified** (fold-in §C: no CPU-only class is
    being profiled). It is unit-tested only.
    """
    try:
        import psutil
    except Exception as exc:  # noqa: BLE001 — never fatal; caller degrades
        LOG.warning("psutil unavailable (%s); RSS substitute unmeasurable", exc)
        return None

    iterator = proc_iter or (lambda: psutil.process_iter(["name", "cmdline"]))
    total = 0
    found = False
    for proc in iterator():
        try:
            name = (proc.info.get("name") or "").lower()
            cmdline = " ".join(proc.info.get("cmdline") or []).lower()
            if name == "ollama" or "ollama" in name or "ollama serve" in cmdline:
                total += int(proc.memory_info().rss)
                found = True
        except Exception:  # noqa: BLE001 — a process can vanish mid-iteration
            continue
    if not found:
        LOG.warning(
            "no local ollama process visible to psutil; the RSS substitute is "
            "unmeasurable from here (it requires the harness and the Ollama "
            "server to share a PID namespace). Reporting None, NOT 0."
        )
        return None
    return total


async def _http_generate(
    ollama_url: str, tag: str, prompt: str, keep_alive: str, timeout: float
) -> dict:
    """One non-streaming ``/api/generate`` — the telemetry-bearing call."""
    import httpx

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            f"{ollama_url}/api/generate",
            json={
                "model": tag,
                "prompt": prompt,
                "stream": False,
                "keep_alive": keep_alive,
            },
        )
        resp.raise_for_status()
        return resp.json()


async def _http_ps(ollama_url: str, timeout: float = 30.0) -> list[dict]:
    """The ``/api/ps`` models list — resident models and their sizes."""
    import httpx

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.get(f"{ollama_url}/api/ps")
        resp.raise_for_status()
        return resp.json().get("models", []) or []


async def _default_unload(ollama_url: str) -> None:
    """Evict everything and wait for memory to clear — **imported, not forked**.

    ``benchmark_models`` is byte-frozen (OQ-005(a)); its helpers are reused
    verbatim, exactly as ``matrix_runner._default_lifecycle`` reuses them. This
    is what makes the next probe genuinely *cold*.
    """
    from project.ai.tests.benchmark_models import (
        unload_all_ollama_models,
        wait_for_unload,
    )

    await unload_all_ollama_models(ollama_url)
    await wait_for_unload(ollama_url)


# --------------------------------------------------------------------------
# The measurement
# --------------------------------------------------------------------------


def _validate_probes(probes: int) -> int:
    """``probes`` must be >= 1 **and odd**. Raises :class:`ValueError`.

    Same reasoning as ``matrix_runner._validate_runs``: :func:`statistics.median`
    averages the two middle values on an even N, so an even probe count reports a
    p50 latency that no probe actually observed.
    """
    if probes < 1:
        raise ValueError(f"probes must be >= 1, got {probes}")
    if probes % 2 == 0:
        raise ValueError(
            f"probes must be ODD, got {probes}: statistics.median averages the "
            f"two middle values on an even N, so p50 would report a latency no "
            f"probe observed. Use {probes - 1} or {probes + 1}."
        )
    return probes


async def measure_telemetry(
    *,
    tag: str,
    hw: HardwareClass,
    ollama_url: str,
    probes: int = DEFAULT_PROBES,
    prompt: str = DEFAULT_PROBE_PROMPT,
    keep_alive: str = DEFAULT_KEEP_ALIVE,
    timeout: float = DEFAULT_TIMEOUT,
    generate_fn: Callable[[str], Awaitable[dict]] | None = None,
    ps_fn: Callable[[], Awaitable[list[dict]]] | None = None,
    unload_fn: Callable[[], Awaitable[None]] | None = None,
    rss_fn: Callable[[], int | None] | None = None,
) -> dict:
    """Measure one model on one hardware class. **Never raises.**

    Sequence — a controlled cold/warm cycle, self-contained so it does not
    depend on what the runner's lifecycle left resident:

    1. **Unload everything** and wait for memory to clear -> the next call is cold.
    2. **Baseline RSS** (CPU-only classes) with nothing loaded.
    3. **Cold probe** -> ``load_duration`` is the real cold-load cost, the number
       ``benchmark_models.warmup_model`` measures and discards.
    4. **``probes`` warm probes** -> per-probe ``total_duration`` (p50/p95),
       ``eval_count``/``eval_duration`` (tok/s), ``load_duration`` (~0, the warm
       contrast that makes the cold figure legible). ``/api/ps`` is sampled after
       each so the memory figure is a genuine **peak**, not one lucky snapshot.
    5. **Fit-check** against the class budget, reading only the column
       ``hw.mem_kind`` names.

    Any *measurement* failure -> :data:`TELEMETRY_FAILED` + ``telemetry_error``,
    every number ``None``. This is called from inside a sweep that may have hours
    invested in it; a telemetry fault must degrade that cell's *telemetry*, never
    kill the sweep and never fabricate a figure.

    An invalid **argument** is the one thing that still raises — the same split
    ``matrix_runner`` draws (``run_matrix`` raises on a bad ``runs`` but fails
    soft per cell). A bad argument is a config error that should surface at once;
    only a failed measurement degrades.
    """
    # An arg error is not a measurement failure: raise it, don't null it out.
    # ``make_telemetry_fn`` already validated, but this is exported and callable
    # directly, so the contract cannot depend on the factory having run.
    probes = _validate_probes(probes)

    result = _empty_telemetry(hw)

    gen = generate_fn or (
        lambda t: _http_generate(ollama_url, t, prompt, keep_alive, timeout)
    )
    ps = ps_fn or (lambda: _http_ps(ollama_url))
    unload = unload_fn or (lambda: _default_unload(ollama_url))
    rss = rss_fn or sample_ollama_rss

    try:
        # ---- 1/2. Cold the box, then baseline RSS with nothing resident. ----
        await unload()
        rss_baseline: int | None = None
        if hw.mem_kind == MEM_KIND_RSS:
            rss_baseline = rss()

        # ---- 3. The cold probe: load_duration is the cold-load cost. ----
        cold = await gen(tag)
        result["cold_load_ms"] = _ns_to_ms(cold.get("load_duration"))

        # ---- 4. Warm probes. ----
        latencies: list[float] = []
        warm_loads: list[float] = []
        tok_rates: list[float] = []
        peak_vram: int | None = None
        peak_size: int | None = None
        peak_rss: int | None = None
        n_ok = 0

        for _ in range(probes):
            warm = await gen(tag)
            n_ok += 1
            total_ms = _ns_to_ms(warm.get("total_duration"))
            if total_ms is not None:
                latencies.append(total_ms)
            load_ms = _ns_to_ms(warm.get("load_duration"))
            if load_ms is not None:
                warm_loads.append(load_ms)
            rate = tok_per_s(warm.get("eval_count"), warm.get("eval_duration"))
            if rate is not None:
                tok_rates.append(rate)

            # Memory is sampled per-probe and kept as a PEAK: a single snapshot
            # can miss the moment of highest occupancy.
            if hw.mem_kind == MEM_KIND_VRAM:
                size, vram = ps_resident_sizes(await ps(), tag)
                if vram is not None:
                    peak_vram = vram if peak_vram is None else max(peak_vram, vram)
                if size is not None:
                    peak_size = size if peak_size is None else max(peak_size, size)
            else:
                sample = rss()
                if sample is not None:
                    peak_rss = sample if peak_rss is None else max(peak_rss, sample)

        result["n_probes"] = n_ok
        result["latency_p50_ms"] = percentile(latencies, 50)
        result["latency_p95_ms"] = percentile(latencies, 95)
        result["warm_load_ms"] = (
            float(statistics.median(warm_loads)) if warm_loads else None
        )
        result["tok_per_s"] = (
            float(statistics.median(tok_rates)) if tok_rates else None
        )

        # ---- The memory column: two columns, never merged. ----
        if hw.mem_kind == MEM_KIND_VRAM:
            result["mem_vram_bytes"] = peak_vram
            result["mem_ps_size_bytes"] = peak_size
            mem_for_fit = peak_vram
        else:
            result["mem_rss_peak_bytes"] = peak_rss
            # RAM-delta: what the model actually cost this box, over and above
            # whatever the server already occupied at rest. Both operands must be
            # real measurements — a missing baseline makes the delta a fiction,
            # so it stays None rather than silently becoming the absolute peak.
            if peak_rss is not None and rss_baseline is not None:
                result["mem_rss_bytes"] = max(0, peak_rss - rss_baseline)
            mem_for_fit = result["mem_rss_bytes"]

        # ---- 5. Fit-check reads ONLY the column this class uses. ----
        fits, fit_status = fit_check(hw, mem_bytes=mem_for_fit)
        result["fits_class"] = fits
        result["fit_status"] = fit_status
        if fit_status == FIT_EXCEEDS:
            LOG.warning(
                "%s exceeds the %s budget (%s: %d bytes > %d): M2-I2-05 renders "
                "this cell's fitness as %r. Its route_score is still valid — "
                "routing accuracy is hardware-invariant — but this model must "
                "not be recommended for this class.",
                tag, hw.class_id, hw.mem_kind, mem_for_fit, hw.mem_budget_bytes,
                FIT_EXCEEDS_RENDER,
            )

        # Measured *something*, but if literally every number is missing the
        # probes technically succeeded while telling us nothing — do not call
        # that "ok".
        if result["tok_per_s"] is None and result["latency_p50_ms"] is None:
            result["telemetry_error"] = (
                "probes returned no eval_count/eval_duration/total_duration — "
                "nothing was measured"
            )
            LOG.warning("telemetry for %s on %s: %s", tag, hw.class_id,
                        result["telemetry_error"])
            return result

        result["telemetry_status"] = TELEMETRY_OK
        return result
    except Exception as exc:  # noqa: BLE001 — a telemetry fault must not kill a sweep
        LOG.warning(
            "telemetry FAILED for %s on %s (%s); reporting null telemetry — "
            "this cell's numbers are unmeasured, NOT zero",
            tag, hw.class_id, exc,
        )
        failed = _empty_telemetry(hw)
        failed["telemetry_error"] = f"{type(exc).__name__}: {exc}"[:500]
        return failed


# --------------------------------------------------------------------------
# The matrix_runner seam
# --------------------------------------------------------------------------


def make_telemetry_fn(
    *,
    hardware_class: str,
    ollama_url: str | None = None,
    probes: int = DEFAULT_PROBES,
    prompt: str = DEFAULT_PROBE_PROMPT,
    keep_alive: str = DEFAULT_KEEP_ALIVE,
    timeout: float = DEFAULT_TIMEOUT,
    catalog=None,
    resolve_tag_fn: Callable[[str], str | None] | None = None,
    generate_fn: Callable[[str], Awaitable[dict]] | None = None,
    ps_fn: Callable[[], Awaitable[list[dict]]] | None = None,
    unload_fn: Callable[[], Awaitable[None]] | None = None,
    rss_fn: Callable[[], int | None] | None = None,
) -> Callable[[str, str], Awaitable[dict]]:
    """Build the ``telemetry_fn(model_id, hardware_class)`` ``matrix_runner`` wants.

    Usage::

        from project.ai.tests.eval.hardware_telemetry import make_telemetry_fn
        from project.ai.tests.eval.matrix_runner import run_matrix

        cells = await run_matrix(
            models=[...],
            hardware_class="rlyeh-gpu-48gb",
            telemetry_fn=make_telemetry_fn(hardware_class="rlyeh-gpu-48gb"),
        )

    **Arguments are validated here, at factory time** — before ``run_matrix``
    loads a corpus, builds a catalog, compiles a graph or pulls a model. An
    unknown ``hardware_class`` or an even ``probes`` raises immediately rather
    than hours into a sweep (fold-in hazard: the sibling's two escaped bugs both
    lived upstream of every assertion).

    Note the two ``hardware_class`` values: this factory is bound to **one**
    class, and the returned callable re-checks the class the runner passes it. A
    mismatch means the sweep is labelling cells with a class they were not
    measured on, which would silently corrupt the matrix's only per-class axis —
    so it raises.

    Parameters
    ----------
    hardware_class
        A key of :data:`HARDWARE_CLASSES`. Decides the budget **and** which
        memory column applies.
    ollama_url
        Defaults to ``$OLLAMA_URL`` then ``http://ollama:11434`` — the same
        parameterisation ``benchmark_models`` (``:719``) and ``matrix_runner``
        use, read at call time and never at import. This is the knob that makes
        "the same corpus, per hardware class" work.
    resolve_tag_fn
        ``model_id -> ollama tag``. Defaults to a lazily-built
        :class:`~project.ai.config.models.catalog.ModelCatalog` lookup, because
        the runner's seam hands us a **catalog card id** (``phi4-q4_K_M``) while
        ``/api/generate`` and ``/api/ps`` speak **Ollama tags**
        (``phi4:14b-q4_K_M``). Lazy so the factory's validation never pays for a
        catalog build.
    generate_fn, ps_fn, unload_fn, rss_fn
        Injectable IO seams — the whole Ollama surface, so the tests need no
        network. See :func:`measure_telemetry`.
    """
    # ---- Validate FIRST: both of these raise before anything is constructed. --
    hw = get_hardware_class(hardware_class)
    probes = _validate_probes(probes)

    url = ollama_url or os.environ.get("OLLAMA_URL", "http://ollama:11434")

    _resolver = resolve_tag_fn
    _catalog = catalog

    def _resolve(model_id: str) -> str | None:
        nonlocal _catalog
        if _resolver is not None:
            return _resolver(model_id)
        if _catalog is None:
            from project.ai.config.models.catalog import ModelCatalog

            _catalog = ModelCatalog()
        model_def = _catalog.get(model_id)
        return getattr(model_def, "model", None) if model_def is not None else None

    async def telemetry_fn(model_id: str, hardware_class_arg: str) -> dict:
        if hardware_class_arg != hw.class_id:
            raise ValueError(
                f"telemetry_fn is bound to hardware_class {hw.class_id!r} but "
                f"the runner passed {hardware_class_arg!r}. Cells would be "
                f"labelled with a class they were not measured on. Build one "
                f"telemetry_fn per class."
            )
        try:
            tag = _resolve(model_id)
        except Exception as exc:  # noqa: BLE001 — a catalog fault is not a sweep fault
            failed = _empty_telemetry(hw)
            failed["telemetry_error"] = f"tag lookup raised for {model_id}: {exc}"[:500]
            LOG.warning("%s", failed["telemetry_error"])
            return failed
        if not tag:
            failed = _empty_telemetry(hw)
            failed["telemetry_error"] = (
                f"no ollama tag for catalog id {model_id!r}; cannot address "
                f"/api/generate or /api/ps"
            )
            LOG.warning("%s", failed["telemetry_error"])
            return failed
        return await measure_telemetry(
            tag=tag,
            hw=hw,
            ollama_url=url,
            probes=probes,
            prompt=prompt,
            keep_alive=keep_alive,
            timeout=timeout,
            generate_fn=generate_fn,
            ps_fn=ps_fn,
            unload_fn=unload_fn,
            rss_fn=rss_fn,
        )

    return telemetry_fn
