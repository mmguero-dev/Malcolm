#!/usr/bin/env python3
"""**The rendered model-fitness matrix** — the whitepaper artifact
(prop-grounding-0709 M2-I2-05, implements the rendering half of
``prop-grounding-0709/P4.3``).

The aggregation point of the M2-I2 iteration. It reduces the
``model_fitness/1.0`` cells that ``matrix_runner`` appends to
``benchmark_results/model_fitness.jsonl`` into the customer-facing answer to
*"which local model should I run on my hardware?"* — methodology, a per-class
recommendation, the full matrix appendix, and a reproducibility statement.

Why this module refuses to produce an ``argmax``
------------------------------------------------
``prop-grounding-0709/P4.3`` asks for "argmax ``route_score``". **The measured
data cannot support one**, and shipping one anyway would be the worst possible
outcome of this iteration. Two independent measurements say so:

* **M2-I2-04 measured the paired bootstrap's resolution floor**: at the held-out
  split's ``n = 39``, a difference must span roughly **4 records (≈ 0.10)**
  before the interval excludes zero. Gaps of 1/2/3 records come back ``tied``.
  Pinned by ``test_the_paired_test_cannot_resolve_gaps_under_four_records_at_n_39``.
* **The sibling initiative measured harness drift**: corpus-level ``route_score``
  moves **~0.01 run-to-run on identical code**.

So ``matrix_stats.TIE_BAND`` (0.01) is ~10x finer than this corpus can resolve —
at ``n = 39`` it is never the binding test, because the paired bootstrap's own
floor binds first. **Large tied sets are the expected, correct result.** "These
models are statistically indistinguishable on routing for this corpus" is a
legitimate and useful whitepaper finding; a fabricated ranking is not.

This initiative has repeatedly caught defects of exactly one species — *a number
that looks like a measurement but isn't*: a saturated baseline that cannot fail,
a ``0.0`` over an empty population, a silently-empty ``git_sha``, a
``quant_of() -> "default"`` collision. **An argmax over a tied set is that same
species.** So:

1. **Filter** to cells that fit the class and meet the latency budget.
   ``fits_class is None`` means **UNMEASURED, not "doesn't fit"** — excluded from
   the recommendation, but rendered distinctly from a genuine ``False``.
2. **Rank on the PAIRED bootstrap** (:func:`~project.ai.tests.eval.matrix_stats.
   cell_paired_ci`) — never on marginal CIs (they overlap for essentially every
   pair at ``n = 39``) and never on raw ``route_score`` ordering.
   The recommendation is the **non-dominated set**: every candidate that no other
   candidate is *shown* to beat. That is a statement the paired test can actually
   support, and it degrades gracefully into a tied set instead of inventing an
   order.
3. **Report the tied set, name every member**, whenever more than one candidate
   survives.
4. **Break the tie on a disclosed secondary axis**, saying so in the rendered
   text — :data:`TIE_BREAK_AXES`, in order. Never on an undisclosed axis and
   never on raw ``route_score`` ordering within the band.
5. **Name the runner-up** (or the rest of the tied set).

Rendering rules the data forces
-------------------------------
* **Bounds, never ``score ± half_width``.** The percentile CI is **not
  symmetric** about the point estimate (M2-I2-04's contract), so a ``±`` would
  misreport it. Every interval renders as ``[low, high]``.
* **The memory column is two columns, never one.** VRAM (GPU classes) and the
  peak-RSS/RAM-delta substitute (CPU-only classes) are branched on ``mem_kind``
  and land in **separate tables with separate headers**, so the two can never be
  silently compared — an explicit OQ-005 requirement.
* **``None`` is never ``0``.** ``size_GB`` is unpopulated on every card;
  telemetry can fail; ``route_score``/``param_score`` are ``None`` whenever
  ``status != "ok"``. All of these render as an explicit ``N/A — <why>``.
* **Absent telemetry != failed telemetry.** ``matrix_runner`` only runs
  ``telemetry_fn`` on the ``ok`` path, so aborted/skipped cells carry **no
  telemetry keys at all**; a cell that carries them with
  ``telemetry_status="failed"`` is a different (and differently-rendered) thing.
* **Provenance comes from the cells, not from the render host** — see
  :func:`resolve_matrix_shas`.

Import-light + offline
----------------------
Renders from the JSONL sink. Stdlib + :mod:`~project.ai.tests.eval.matrix_stats`
+ :mod:`~project.ai.tests.eval.hardware_telemetry` at module scope — both are
themselves import-light (``matrix_stats`` mirrors ``baseline.py``'s stdlib-only
discipline; ``hardware_telemetry``'s live IO is all lazy). **No
``matrix_runner`` import**: that module pulls LangGraph, the model factory and
``benchmark_models`` at module scope, and a whitepaper render must not stand up
the runtime graph. The two values shared with it — the schema tag and the ``ok``
status — are mirrored from ``matrix_stats``, which already pins them equal.

Model-card metadata (``quant_tier`` / ``params_B`` / ``size_GB``, M2-I2-02) is
**not carried on the cell**, so it is looked up from the catalog lazily at render
time and disclosed as such.

This file is a CLI script + importable module, NOT a pytest module — its filename
intentionally does not match ``test_*``. The hermetic tests live in
``test_model_fitness_report.py``.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

from project.ai.tests.eval.hardware_telemetry import (
    FIT_EXCEEDS_RENDER,
    HARDWARE_CLASSES,
    MEM_KIND_RSS,
    MEM_KIND_VRAM,
    TELEMETRY_OK,
)
from project.ai.tests.eval.matrix_stats import (
    CELL_STATUS_OK,
    DEFAULT_CONFIDENCE,
    DEFAULT_RESAMPLES,
    DEFAULT_SEED,
    TIE_BAND,
    VERDICT_A,
    VERDICT_B,
    PairedDifference,
    annotate_cell,
    cell_paired_ci,
)

LOG = logging.getLogger(__name__)

__all__ = [
    "DISCLOSURES",
    "EXPECTED_TEST_SPLIT_N",
    "MARGINAL_CI_AT_N39",
    "NA_EXCEEDS_BUDGET",
    "NA_MEASUREMENT_FAILED",
    "NA_NOT_DECLARED",
    "NA_NO_TELEMETRY",
    "NA_UNMEASURED",
    "PAIRED_FLOOR_RECORDS",
    "PAIRED_FLOOR_SCORE",
    "REFRESH_CADENCE",
    "SCHEMA",
    "TIE_BREAK_AXES",
    "BASIS_NONE",
    "BASIS_PAIRED",
    "BASIS_TIE_BREAK",
    "ClassRecommendation",
    "Disclosure",
    "Exclusion",
    "UnattributableMatrixError",
    "annotate_cells",
    "latest_cells",
    "load_cells",
    "main",
    "recommend_for_class",
    "render_report",
    "resolve_matrix_shas",
]

#: The input cell schema this reducer consumes (written by ``matrix_runner``).
#: Mirrored as a schema literal rather than imported — importing
#: ``matrix_runner`` would drag LangGraph into an offline render. Pinned equal to
#: ``matrix_runner.SCHEMA`` by ``test_model_fitness_report.py``.
SCHEMA = "model_fitness/1.0"

#: The held-out test split's size. The corpus is **205 total: train 83 / dev 83 /
#: test 39** — M2-I2-01 verified this against ``eval/corpus/*.jsonl`` and
#: overturned the plan's "205 test-split records" claim. Everything statistical
#: in this report is sized by this number, so it is a named constant and the
#: report says out loud when the cells disagree with it.
EXPECTED_TEST_SPLIT_N = 39

#: The measured marginal per-cell 95% CI half-width at ``route_score ≈ 0.90``,
#: ``n = 39``. M2-I2-04 measured **±0.0897** against the operator's ±0.09
#: estimate. Disclosed, not smoothed: it is wide, and saying so is the point.
MARGINAL_CI_AT_N39 = 0.09

#: **The paired bootstrap's resolution floor at n=39**, measured by M2-I2-04:
#: gaps of 1/2/3 records come back ``tied``; 4+ resolves.
PAIRED_FLOOR_RECORDS = 4
PAIRED_FLOOR_SCORE = PAIRED_FLOOR_RECORDS / EXPECTED_TEST_SPLIT_N  # ≈ 0.103

#: Render literals. **Every one of these exists so a failed/absent measurement
#: can never surface as a number.** :data:`NA_EXCEEDS_BUDGET` is imported from
#: ``hardware_telemetry`` rather than re-typed, so the two surfaces cannot drift.
NA_EXCEEDS_BUDGET = FIT_EXCEEDS_RENDER
NA_MEASUREMENT_FAILED = "N/A — measurement failed"
NA_UNMEASURED = "N/A — not measured"
NA_NO_TELEMETRY = "N/A — no telemetry on this cell"
NA_NOT_DECLARED = "N/A — not declared"

#: Recommendation bases — *how strong is the claim?* These are deliberately three
#: different things and the rendered text says which one it is.
#:
#: * :data:`BASIS_PAIRED` — one candidate, and the paired bootstrap shows it
#:   beating every other. A real measured win.
#: * :data:`BASIS_TIE_BREAK` — a tied set, resolved to a suggested pick on a
#:   **disclosed secondary axis**. NOT a routing win.
#: * :data:`BASIS_NONE` — a tied set that no disclosed axis can resolve. The
#:   tied set *is* the answer.
BASIS_PAIRED = "paired_bootstrap"
BASIS_TIE_BREAK = "tie_break"
BASIS_NONE = "none"

#: Exclusion reasons — why a cell is not a recommendation candidate. Each renders
#: distinctly, because "exceeds the budget" and "we could not measure whether it
#: exceeds the budget" are **different facts** and collapsing them would fabricate
#: one of them.
EXCLUDED_STATUS = "measurement_failed"
EXCLUDED_NO_TELEMETRY = "no_telemetry"
EXCLUDED_FIT_EXCEEDS = "exceeds_budget"
EXCLUDED_FIT_UNKNOWN = "fit_unmeasured"
EXCLUDED_LATENCY_EXCEEDS = "latency_over_budget"
EXCLUDED_LATENCY_UNKNOWN = "latency_unmeasured"


@dataclass(frozen=True)
class TieBreakAxis:
    """One disclosed secondary axis for resolving a tied set.

    ``band`` is the margin a lead must exceed on this axis before it counts.

    * ``param_score``'s band is :data:`~project.ai.tests.eval.matrix_stats.
      TIE_BAND` — a **measured** figure (the sibling's calibration saw ~0.01
      run-to-run drift on identical code, and param's own σ_run was measured at
      0.0020–0.0229 across two calibrations, so 0.01 sits inside the measured
      range). A lead smaller than the harness's own drift is not a fact.
    * ``tok_per_s`` and memory headroom have **no measured drift figure**, so
      inventing a band for them would be the very sin this module exists to
      avoid. They are used as raw orderings with ``band = 0.0`` — and the
      rendered text prints the **margin**, so a reader can see for themselves
      when a tie-break is thin.
    """

    key: str
    label: str
    band: float
    unit: str = ""
    banded_by_measurement: bool = False


#: The tie-break order, **disclosed**. ``param_score`` first: it is low in
#: absolute terms but it is the **most stable number** in the sibling's
#: calibration (0.7545, σ_run 0.0020), i.e. real signal. Then throughput, then
#: how much room the model leaves against its class budget.
TIE_BREAK_AXES: tuple[TieBreakAxis, ...] = (
    TieBreakAxis(
        key="param_score",
        label="param_score (parameter-extraction quality)",
        band=TIE_BAND,
        banded_by_measurement=True,
    ),
    TieBreakAxis(
        key="tok_per_s",
        label="tok/s (generation throughput)",
        band=0.0,
        unit=" tok/s",
    ),
    TieBreakAxis(
        key="mem_headroom_bytes",
        label="memory headroom against the class budget",
        band=0.0,
        unit=" bytes",
    ),
)

#: Refresh cadence for the published artifact (proposal P4.3).
REFRESH_CADENCE = (
    "**Quarterly, plus event-driven.** Re-render on any of: a corpus bump (the "
    "routing corpus is versioned — this render is pinned to its "
    "`corpus_version`); a new or changed model card (a new quant tier, a new "
    "family, a new `size_GB`); a new hardware class (a new card in the field); "
    "or `prop-dspy-route-0709/P6`'s DSPy-baked routing prompt landing. **P6 is "
    "the load-bearing one**: it compiles against the train/dev splits, which is "
    "the moment the held-out discipline stops being optional. Scoring the full "
    "205 records would buy a tighter ±0.04 marginal CI and is arguably sound "
    "*today* (the routing prompt is hand-written and nothing is fit to this "
    "corpus), but it goes contaminated the instant P6 lands — so the defensible "
    "split is the one that survives it, and this matrix uses that split now."
)


class UnattributableMatrixError(ValueError):
    """The matrix cannot be attributed to the commit that produced it.

    Raised by :func:`resolve_matrix_shas` when no cell carries a ``git_sha`` and
    no operator attestation was supplied. **This is a deliberate refusal to
    render.**

    ``baseline._git_sha`` returns ``""`` by design ("best-effort, never raises"),
    and the api container — the *only* environment that can produce live results
    — has neither a git binary nor a ``.git`` dir. So an unattributed matrix is
    not a hypothetical: it is the default failure mode. **A reproducibility
    statement that silently omits its sha is worse than one that refuses to
    render**, because the first is indistinguishable from a real one.
    """


@dataclass(frozen=True)
class Disclosure:
    """One methodology disclosure. ``key`` is what tests pin; ``body`` is prose.

    Every one of these is a **real, measured limitation**. None is softened.
    """

    key: str
    title: str
    body: str


#: The methodology section, as data. Each is rendered as a titled bullet, and
#: ``test_model_fitness_report.py`` pins that **every key survives into the
#: rendered artifact** — so a disclosure cannot be quietly dropped by an edit to
#: the renderer.
DISCLOSURES: tuple[Disclosure, ...] = (
    Disclosure(
        key="corpus_and_n",
        title="Corpus, split, and n",
        body=(
            "Routing is scored on the **held-out `test` split only**, for "
            "defensibility (proposal P4.1). The versioned routing corpus "
            f"(`prop-dspy-route-0709/P1`) is **205 records total: train 83 / dev "
            f"83 / test {EXPECTED_TEST_SPLIT_N}**, so **n = "
            f"{EXPECTED_TEST_SPLIT_N}** for every statistic below. Test-split "
            "composition: core 28 / adversarial 8 / seed 3, with `expected_tool` "
            "near-balanced (unknown 9, each real tool 6). The scores are the "
            "sibling's published `route_score` + `param_score` contracts "
            "(`eval/scorer.py`), consumed and never re-derived."
        ),
    ),
    Disclosure(
        key="marginal_ci_is_wide",
        title="The per-cell CI is wide, and that is the honest figure",
        body=(
            f"At `route_score ≈ 0.90` and n = {EXPECTED_TEST_SPLIT_N}, the "
            f"marginal 95% percentile-bootstrap CI is **≈ ±{MARGINAL_CI_AT_N39:.2f}** "
            "(M2-I2-04 measured ±0.0897). It answers *\"how well does this score "
            "predict real-world queries?\"* — the generalization question — and it "
            "**overlaps for essentially every pair of models**. That overlap is "
            "reported, not hidden. It is also **not** the comparison figure: see "
            "below. Intervals are rendered as **bounds `[low, high]`, never as "
            "`score ± half-width`**, because the percentile interval is not "
            "symmetric about the point estimate."
        ),
    ),
    Disclosure(
        key="paired_resolution_floor",
        title="What this corpus CANNOT resolve",
        body=(
            "Model-vs-model comparison uses a **paired** bootstrap: one corpus "
            "draw per resample, scored by both models, so the "
            "\"which questions did we happen to draw?\" variance **cancels**. "
            "That is far tighter than the marginal CIs suggest (measured 1.63x "
            "tighter than independent arms) — and it is still not tight enough to "
            f"rank these models. **M2-I2-04 measured the floor: at n = "
            f"{EXPECTED_TEST_SPLIT_N} a difference must span about "
            f"{PAIRED_FLOOR_RECORDS} records (≈ {PAIRED_FLOOR_SCORE:.2f}) "
            "before the interval excludes zero.** Gaps of 1, 2 or 3 records come "
            f"back **tied**. The practical-significance tie-band ({TIE_BAND}, "
            "sized from the sibling's measured ~0.01 run-to-run drift on "
            "identical code) is therefore **~10x finer than this corpus can "
            "resolve** — at this n it is never the binding test, and it only "
            "becomes operative on a larger corpus. **Large tied sets are the "
            "expected result. \"These models are statistically indistinguishable "
            "on routing for this corpus\" is the finding — a fabricated ranking "
            "would not be.**"
        ),
    ),
    Disclosure(
        key="run_spread_unstable",
        title="The across-run spread is an n=3 figure and is UNSTABLE",
        body=(
            "`runs = 3` invocations per record, reduced by median. The "
            "across-run spread (σ_run / range) is retained for comparability with "
            "the CLI baseline's `--runs` mean+range, but it **must never be read "
            "as a precision claim**: at three runs the quantity is itself mostly "
            "noise. Two calibrations of *identical code* gave route σ **0.0197 → "
            "0.0075 (2.6x)** and param σ **0.0229 → 0.0020 (11x)**. It is not "
            "comparable to the n = 39 per-record bootstrap CI and is deliberately "
            "**not** carried as an indexed column, precisely so a dashboard field "
            "cannot sit next to `route_ci_low` stripped of this caveat."
        ),
    ),
    Disclosure(
        key="telemetry_source",
        title="Telemetry source — Ollama's own API, no NVML",
        body=(
            "Every hardware number comes from **Ollama itself**: tok/s from "
            "`/api/generate`'s `eval_count` / `eval_duration`; the memory column "
            "from `/api/ps`'s `size` / `size_vram`; cold-vs-warm from "
            "`load_duration`. **No NVML and no `nvidia-smi`** (OQ-005(b)): NVML "
            "would be more precise on VRAM but adds a host-level dependency that "
            "will not exist uniformly across field hardware — precision this "
            "matrix's purpose (relative fitness per class) does not require. "
            "**Latency is Ollama's own `total_duration`, not wall clock**, so it "
            "is free of harness→server jitter but also excludes it. p50/p95 are "
            "taken over 9 warm probes — **p95 over 9 samples is close to the max**, "
            "so read it as a tail hint, not a distributional claim (`n_probes` is "
            "carried on every cell)."
        ),
    ),
    Disclosure(
        key="memory_two_columns",
        title="The memory column is TWO columns and they are never comparable",
        body=(
            "GPU classes report **peak VRAM** (`/api/ps` `size_vram`). CPU-only "
            "classes report a **peak RSS / RAM-delta** substitute — there is no "
            "VRAM to report, and RAM-delta is the directly analogous quantity "
            "(what the model actually costs the box). **These are different "
            "measurements of different things and are rendered in separate tables "
            "with separate headers so they can never be silently compared** "
            "(an explicit OQ-005 requirement). Every cell carries a `mem_kind` "
            "marker (`vram` / `rss`) and the fit-check reads only the column its "
            "class uses. Where `/api/ps` reports `size > size_vram` the model is "
            "**partially offloading to CPU** — it is spilling, and therefore slow; "
            "such rows are flagged, because reading `size_vram` alone would make a "
            "spilling model look like a comfortable fit."
        ),
    ),
    Disclosure(
        key="cpu_path_not_live_verified",
        title="⚠️ The CPU-only memory path is BUILT and unit-tested, NOT live-verified",
        body=(
            "The profiled class this round is **GPU only** (rlyeh, a measured "
            "49140 MiB RTX 6000 Ada). The peak-RSS/RAM-delta substitute required by "
            "OQ-005(c) is implemented and hermetically tested but **has never been "
            "run against a live CPU-only box**. It additionally carries a "
            "structural constraint that is easy to miss: **`psutil` sees only its "
            "own PID namespace**, so the substitute is meaningful *only* when the "
            "harness is **co-located with the Ollama server** — the natural "
            "CPU-only single-box shape, but **not** the current containerised "
            "deployment. Do not read a CPU-only row as measured until a live run "
            "produces one."
        ),
    ),
    Disclosure(
        key="quant_cost_unmeasured",
        title="⚠️ Per-family quantization cost is UNMEASURED",
        body=(
            "The quant ladder (`q3_K_M` / `q4_K_M` / `q5_K_M` / `q6_K` / `q8_0`) "
            "is swept for **mistral-7b, llama-3_2-3b and llama-3_1-8b**. But "
            "**only phi4 has an fp16 anchor**, so the *cost of quantization* "
            "cannot be priced per family from this matrix — there is no unquantized "
            "reference to compare the other families' ladders against. This is an "
            "**operator decision (rcooley, 2026-07-16), not an oversight**: adding "
            "mistral-7b / llama-3_2-3b / llama-3_1-8b fp16 would cost ~37 GB of "
            "pulls and land mostly as \"" + FIT_EXCEEDS_RENDER + "\" on the 8–16 GB "
            "laptop class (7b/8b fp16 ≈ 14–16 GB), i.e. the anchor would not be "
            "deployable on either profiled class. **P4.2's \"anchor cells to "
            "fp16\" is therefore PARTIALLY MET (phi4 only), by decision.** Do not "
            "read the fp16 column as complete."
        ),
    ),
    Disclosure(
        key="q5_gap_is_real",
        title="Q5_K_M does not exist for phi4 — that gap is real",
        body=(
            "phi4 publishes only `q4_K_M`, `q8_0` and `fp16`; there is no "
            "`q5_K_M` tag for it, so the phi4 row of the quant ladder has a hole "
            "that is a **property of what upstream ships**, not an omission in "
            "this sweep. The `q3_K_M`/`q4_K_M`/`q5_K_M`/`q6_K`/`q8_0` ladder "
            "applies to mistral-7b, llama-3_2-3b and llama-3_1-8b."
        ),
    ),
    Disclosure(
        key="card_metadata_caveats",
        title="Model-card metadata: `params_B` is advertised, `size_GB` is undeclared",
        body=(
            "**`params_B` is the Ollama tag's ADVERTISED figure** — 14.0 for "
            "phi4, not the exact 14.7B weight count `/api/show` reports. It is the "
            "canonical \"phi4 is a 14B model\" name, and the column is labelled "
            "accordingly. **`size_GB` is undeclared on every card** and therefore "
            "renders `" + NA_NOT_DECLARED + "` throughout: `/api/show` does not in "
            "fact report size (it comes from `/api/tags`), and rather than "
            "estimate a number that would land in a customer-facing whitepaper, "
            "M2-I2-02 **deferred the values**. An absent `size_GB` is rendered as "
            "absent — **never as 0**. Card metadata is read from the working "
            "tree's model cards **at render time**, not carried on the cell, so it "
            "reflects the cards as they are now."
        ),
    ),
    Disclosure(
        key="units",
        title="Units",
        body=(
            "Memory measurements and class budgets are **binary GiB** "
            "(1024³ bytes) — the budget a class advertises as \"24 GB\" of VRAM is "
            "24 GiB, and the fit-check compares bytes to that. The card-declared "
            "`size_GB` field is **decimal GB** (10⁹ bytes, matching Ollama's own "
            "CLI). **These two units are never mixed inside one column**: mixing "
            "GB and GiB in a customer table is exactly the hazard M2-I2-02 named, "
            "so each column's header states its unit."
        ),
    ),
    Disclosure(
        key="failure_is_not_a_number",
        title="A failed measurement is never rendered as a number",
        body=(
            "`route_score` / `param_score` are `None` whenever a cell's `status` "
            "is not `ok` — an infrastructure outage (`aborted`) or an unavailable "
            "model (`skipped`) must never be renderable as a legitimate poor "
            "result, so such cells render `" + NA_MEASUREMENT_FAILED + "`. "
            "Likewise `fits_class = null` means **UNMEASURED, not \"does not "
            "fit\"**, and is rendered distinctly from a genuine `false`. Cells "
            "that exceed a class budget are **not** skipped: routing accuracy is "
            "hardware-invariant, so their `route_score` is still real data — they "
            "are simply not *recommendable* for that class."
        ),
    ),
)


# --------------------------------------------------------------------------
# Loading + normalisation
# --------------------------------------------------------------------------


def load_cells(path: str | Path) -> list[dict]:
    """Load ``model_fitness/1.0`` cells from a JSONL file (blank lines skipped).

    Cells whose ``schema`` is present but is not :data:`SCHEMA` are skipped, so a
    mixed sink degrades gracefully; a cell with no ``schema`` key is kept
    (lenient for hand-built inputs), mirroring ``corpus_fitness_report``.
    """
    path = Path(path)
    out: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        cell = json.loads(line)
        schema = cell.get("schema")
        if schema is not None and schema != SCHEMA:
            continue
        out.append(cell)
    return out


def latest_cells(cells: Iterable[Mapping]) -> list[dict]:
    """Keep the **most recent** cell per ``(hardware_class, model)``.

    The JSONL sink is **append-only**, and a full matrix is produced by *several*
    ``run_matrix`` invocations (one per hardware class, hence one ``run_id``
    per class). So the sink accumulates: re-running one class leaves the old
    cells in the file, and naively rendering every line would put a model in its
    own tied set against a stale copy of itself.

    De-duplication is therefore per ``(hardware_class, model)`` — **not** by
    ``run_id``, which would keep only one class — taking the newest by
    ``(timestamp, run_id)``. ``run_id`` is a ``%Y%m%d_%H%M%S`` stamp, so its
    lexicographic order is chronological. Discards are **logged**, never silent.
    """
    newest: dict[tuple[str, str], dict] = {}
    n_discarded = 0
    for cell in cells:
        key = (str(cell.get("hardware_class")), str(cell.get("model")))
        stamp = (str(cell.get("timestamp") or ""), str(cell.get("run_id") or ""))
        prior = newest.get(key)
        if prior is None:
            newest[key] = dict(cell)
            continue
        n_discarded += 1
        prior_stamp = (
            str(prior.get("timestamp") or ""), str(prior.get("run_id") or "")
        )
        if stamp >= prior_stamp:
            newest[key] = dict(cell)
    if n_discarded:
        LOG.info(
            "model-fitness render: %d superseded cell(s) dropped — the JSONL sink "
            "is append-only, so only the newest cell per (hardware_class, model) "
            "is rendered",
            n_discarded,
        )
    return [newest[k] for k in sorted(newest)]


def annotate_cells(
    cells: Iterable[Mapping],
    *,
    confidence: float = DEFAULT_CONFIDENCE,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
) -> list[dict]:
    """Attach each cell's marginal CI columns — **the M2-I2-04 wiring gap**.

    ``matrix_stats.annotate_cell`` is deliberately **not** wired into
    ``run_matrix`` (M2-I2-04 did not own that file), so cells arrive from the
    JSONL with **no CI columns at all**. Rendering them unannotated would print
    a matrix of bare point estimates — the exact "point estimate published
    without an interval" this iteration's statistical half exists to prevent.
    This function closes that gap on the render path, and :func:`render_report`
    calls it unconditionally so a caller cannot forget.

    Pure: returns new dicts, never mutates the inputs. Idempotent — annotating an
    already-annotated cell simply recomputes from the same records.
    """
    return [
        annotate_cell(cell, confidence=confidence, resamples=resamples, seed=seed)
        for cell in cells
    ]


def resolve_matrix_shas(
    cells: Sequence[Mapping], *, git_sha: str | None = None
) -> tuple[list[str], bool]:
    """The commit(s) the matrix was **measured** at. Raises when there is none.

    Returns ``(shas, attested)``: the distinct non-empty ``git_sha`` values the
    cells carry, plus whether they came from an operator attestation rather than
    from the data.

    **Provenance is read from the cells, not from the render host.** This is a
    deliberate departure from a naive ``resolve_git_sha()`` call: that helper
    reads ``MALCOLM_EVAL_GIT_SHA`` in whatever environment happens to be
    *rendering*, which is not necessarily — and after any code change is not at
    all — the commit the sweep *measured* at. Attributing a measurement to the
    renderer's commit would be a fabricated provenance claim, which is precisely
    the defect class this module refuses. The cell's own ``git_sha`` is the only
    honest source; ``matrix_runner.resolve_git_sha`` is what puts it there, and
    its loud stderr warning is what tells the operator to set the env var *at
    sweep time*.

    Raises
    ------
    UnattributableMatrixError
        No cell carries a sha and none was attested. **Refusing to render beats
        rendering a reproducibility statement with a hole in it.**

    Parameters
    ----------
    git_sha
        An **operator attestation**: "I know these cells came from this commit."
        Rendered as such — labelled an attestation, not passed off as data.
    """
    if git_sha and git_sha.strip():
        return [git_sha.strip()], True
    shas = sorted({str(c.get("git_sha") or "").strip() for c in cells} - {""})
    if not shas:
        raise UnattributableMatrixError(
            "REFUSING TO RENDER: not one model-fitness cell carries a git_sha, so "
            "this matrix cannot be attributed to the code that produced it, and a "
            "reproducibility statement with a hole in it is worse than none.\n"
            "  Cause: the api container (the only environment that can produce "
            "live results) has no git binary and no .git dir, so the sweep's sha "
            "lookup returned ''.\n"
            "  Fix — re-run the sweep with the sha in the environment:\n"
            "    docker exec -e MALCOLM_EVAL_GIT_SHA=$(git rev-parse HEAD) \\\n"
            "      malcolm-api-1 python -m project.ai.tests.eval.matrix_runner ...\n"
            "  Or, if you know the commit these existing cells came from, attest "
            "it explicitly:\n"
            "    python -m project.ai.tests.eval.model_fitness_report "
            "--git-sha <sha>"
        )
    return shas, False


# --------------------------------------------------------------------------
# Cell accessors — every one of them distinguishes absent from failed from zero
# --------------------------------------------------------------------------


def _is_ok(cell: Mapping) -> bool:
    return cell.get("status") == CELL_STATUS_OK


def _has_telemetry(cell: Mapping) -> bool:
    """Did ``telemetry_fn`` run for this cell **at all**?

    ``matrix_runner._score_cell`` merges telemetry **only on the ok path**, so an
    aborted/skipped cell carries **no telemetry keys whatsoever**. A cell that
    *does* carry them with ``telemetry_status="failed"`` is a different fact — the
    probe ran and failed. Collapsing the two would lose the distinction between
    "we never looked" and "we looked and could not see", so this function tests
    for the key's **presence**, never its value.
    """
    return "telemetry_status" in cell


def _mem_kind(cell: Mapping) -> str | None:
    kind = cell.get("mem_kind")
    return str(kind) if kind else None


def _mem_bytes(cell: Mapping) -> int | None:
    """The memory figure **for this cell's own kind** — never a merged number.

    Branches on ``mem_kind`` (the OQ-005 requirement): VRAM occupancy on a GPU
    class, the RAM-delta substitute on a CPU-only one. Returns ``None`` — never
    ``0`` — when the applicable column was not measured, and ``None`` when the
    kind itself is unknown, because a memory number whose kind we do not know is
    not a number we may compare against anything.
    """
    kind = _mem_kind(cell)
    if kind == MEM_KIND_VRAM:
        value = cell.get("mem_vram_bytes")
    elif kind == MEM_KIND_RSS:
        value = cell.get("mem_rss_bytes")
    else:
        return None
    return int(value) if isinstance(value, (int, float)) else None


def _mem_headroom_bytes(cell: Mapping) -> int | None:
    """How much of the class budget this model leaves unused. ``None`` if unknown."""
    mem = _mem_bytes(cell)
    budget = cell.get("class_budget_bytes")
    if mem is None or not isinstance(budget, (int, float)):
        return None
    return int(budget) - mem


def _is_spilling(cell: Mapping) -> bool:
    """Is a GPU cell **partially offloaded to CPU**? (``/api/ps`` size > size_vram)

    A spilling model is slow, and reading ``size_vram`` alone would flatter it
    into looking like a comfortable fit.
    """
    if _mem_kind(cell) != MEM_KIND_VRAM:
        return False
    vram = cell.get("mem_vram_bytes")
    total = cell.get("mem_ps_size_bytes")
    if not isinstance(vram, (int, float)) or not isinstance(total, (int, float)):
        return False
    return total > vram


def _axis_value(cell: Mapping, key: str) -> float | None:
    """A tie-break axis's value on a cell. ``None`` == unmeasured on that axis."""
    if key == "mem_headroom_bytes":
        value = _mem_headroom_bytes(cell)
    else:
        value = cell.get(key)
    if value is None or isinstance(value, bool):
        return None
    return float(value) if isinstance(value, (int, float)) else None


# --------------------------------------------------------------------------
# The recommendation
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Exclusion:
    """Why one cell is not a recommendation candidate.

    ``reason`` is a stable key (``EXCLUDED_*``); ``detail`` is the rendered
    sentence. The reasons are kept **distinct** because "exceeds the budget" and
    "we could not measure whether it exceeds the budget" are different facts.
    """

    model: str
    reason: str
    detail: str


@dataclass(frozen=True)
class ClassRecommendation:
    """The recommendation for one hardware class — **or the honest absence of one**.

    ``leading_set`` is the **non-dominated set**: every candidate that no other
    candidate is *shown* to beat by the paired bootstrap. It is the strongest
    claim the data supports.

    * ``len(leading_set) == 1`` -> ``recommended`` is a **measured win**
      (``basis`` = :data:`BASIS_PAIRED`).
    * ``len(leading_set) > 1`` -> ``tied`` is True. The **tied set is the
      result**. ``recommended`` may still name a *suggested pick* resolved on a
      disclosed secondary axis (``basis`` = :data:`BASIS_TIE_BREAK`), or be
      ``None`` when no disclosed axis can resolve it (``basis`` =
      :data:`BASIS_NONE`) — in which case the tied set alone is the answer.
    """

    hardware_class: str
    label: str
    mem_kind: str | None
    n_cells: int
    candidates: list[str] = field(default_factory=list)
    excluded: list[Exclusion] = field(default_factory=list)
    leading_set: list[str] = field(default_factory=list)
    recommended: str | None = None
    runner_up: list[str] = field(default_factory=list)
    basis: str = BASIS_NONE
    tie_break_axis: str | None = None
    tie_break_detail: str = ""
    latency_budget_ms: float | None = None

    @property
    def tied(self) -> bool:
        """True when more than one candidate survives the paired comparison."""
        return len(self.leading_set) > 1


def _class_label(hardware_class: str) -> str:
    hw = HARDWARE_CLASSES.get(hardware_class)
    return hw.label if hw is not None else hardware_class


def _classify(
    cell: Mapping, *, latency_budget_ms: float | None
) -> Exclusion | None:
    """``None`` if this cell is a recommendation candidate, else why it is not.

    Order matters: a failed measurement is checked before its telemetry, and the
    fit-check before the latency budget, so the *first* honest reason is the one
    reported.
    """
    model = str(cell.get("model"))
    if not _is_ok(cell):
        return Exclusion(
            model, EXCLUDED_STATUS,
            f"{NA_MEASUREMENT_FAILED} — cell status is `{cell.get('status')}`"
            + (f" ({cell.get('error')})" if cell.get("error") else "")
            + ". Nothing was measured, so this is not a poor result and not a tie.",
        )
    if not _has_telemetry(cell):
        return Exclusion(
            model, EXCLUDED_NO_TELEMETRY,
            f"{NA_NO_TELEMETRY} — the cell carries no telemetry keys at all, so "
            "neither its fit nor its latency can be checked against this class. "
            "Its `route_score` is still real data (routing accuracy is "
            "hardware-invariant); it simply cannot be recommended for a class it "
            "was never profiled on.",
        )

    fits = cell.get("fits_class")
    if fits is False:
        detail = f"{NA_EXCEEDS_BUDGET} — "
        if _mem_bytes(cell) is not None:
            detail += (
                f"{_mem_inline(_mem_kind(cell))} {_mem_render(cell)} against a "
                f"{_gib(cell.get('class_budget_bytes'))} class budget"
            )
        else:
            detail += "the fit-check reports `fits_class = false`"
        detail += (
            ". Its `route_score` is **still real data** — routing accuracy is "
            "hardware-invariant, so the appendix reports it — it is simply not "
            "deployable on this class."
        )
        return Exclusion(model, EXCLUDED_FIT_EXCEEDS, detail)
    if fits is None:
        return Exclusion(
            model, EXCLUDED_FIT_UNKNOWN,
            "fit **UNMEASURED** (`fits_class = null`, "
            f"`fit_status = {cell.get('fit_status')!r}`, "
            f"`telemetry_status = {cell.get('telemetry_status')!r}`) — the memory "
            "column could not be read, so this cell is **neither a fit nor a "
            "non-fit**. It is excluded from the recommendation because you cannot "
            "fit-check what you did not measure — **this is not the same as "
            "exceeding the budget**.",
        )

    if latency_budget_ms is not None:
        p50 = cell.get("latency_p50_ms")
        if p50 is None:
            return Exclusion(
                model, EXCLUDED_LATENCY_UNKNOWN,
                f"latency **UNMEASURED** — a budget of {latency_budget_ms:.0f} ms "
                "was applied but this cell has no `latency_p50_ms`, so it cannot "
                "be shown to meet it. Excluded, and distinct from exceeding it.",
            )
        if float(p50) > latency_budget_ms:
            return Exclusion(
                model, EXCLUDED_LATENCY_EXCEEDS,
                f"p50 latency {float(p50):.1f} ms exceeds the applied budget of "
                f"{latency_budget_ms:.0f} ms.",
            )
    return None


def _pair_verdicts(
    cells_by_model: Mapping[str, Mapping],
    models: Sequence[str],
    *,
    confidence: float,
    resamples: int,
    seed: int,
) -> dict[tuple[str, str], PairedDifference]:
    """Every unordered pair's paired difference, computed **once**.

    ``cell_paired_ci(a, b)`` and ``cell_paired_ci(b, a)`` are mirror images, so
    only ``i < j`` is computed and :func:`_beats` reads the mirror — halving a
    bootstrap that costs 10k resamples per pair.
    """
    out: dict[tuple[str, str], PairedDifference] = {}
    ordered = sorted(models)
    for i, a in enumerate(ordered):
        for b in ordered[i + 1:]:
            out[(a, b)] = cell_paired_ci(
                cells_by_model[a], cells_by_model[b],
                metric="route", confidence=confidence,
                resamples=resamples, seed=seed,
            )
    return out


def _leading_set(
    models: Sequence[str], verdicts: Mapping[tuple[str, str], PairedDifference]
) -> list[str]:
    """The **non-dominated set**: candidates no other candidate is shown to beat.

    This is the ranking, and it is deliberately not a sort. A sort requires a
    total order; the paired test at n = 39 supplies only a partial one (and can
    be genuinely intransitive: A may beat B while both tie C). The maximal
    elements of that partial order are exactly the models for which "something
    else is better" is *not* a supportable claim — which is the question a reader
    of the matrix is asking.

    Collapses to a single model when the data really does separate one, and
    widens to a tied set when it does not. It never invents an order.
    """
    return sorted(
        m for m in models
        if not any(_beats_pair(verdicts, o, m) for o in models if o != m)
    )


def _beats_pair(
    verdicts: Mapping[tuple[str, str], PairedDifference], x: str, y: str
) -> bool:
    """Is ``x`` **shown** to beat ``y`` by the paired bootstrap?

    Note what this is *not*: it is not ``route_score[x] > route_score[y]``. A
    verdict of ``tied`` — which at n = 39 is the answer for any gap under ~4
    records — returns False, and so does ``unmeasured``. Both mean "we cannot
    show it", and the leading set is built only from what we *can* show.

    Only ``i < j`` pairs are stored, so a ``(y, x)`` lookup reads the mirror:
    ``cell_paired_ci(y, x)`` computes ``score_y − score_x``, and "x is better" is
    that comparison's :data:`~project.ai.tests.eval.matrix_stats.VERDICT_B`.
    """
    if (x, y) in verdicts:
        return verdicts[(x, y)].verdict == VERDICT_A
    mirror = verdicts.get((y, x))
    return mirror is not None and mirror.verdict == VERDICT_B


def _tie_break(
    cells_by_model: Mapping[str, Mapping], tied: Sequence[str]
) -> tuple[str | None, TieBreakAxis | None, str]:
    """Resolve a tied set on a **disclosed** secondary axis, in :data:`TIE_BREAK_AXES` order.

    Returns ``(pick, axis, detail)``; ``(None, None, why-not)`` when no disclosed
    axis can resolve the set — a real outcome, and the honest one when it
    happens.

    Two rules keep this from fabricating a winner:

    1. **An axis may only be used when EVERY tied member has a measured value on
       it.** Otherwise the "winner" would be whichever model happened to get
       telemetry, which is a fact about the harness, not the models.
    2. **The lead must exceed the axis's band.** ``param_score``'s band is the
       measured :data:`~project.ai.tests.eval.matrix_stats.TIE_BAND`; the other
       axes have no measured drift figure, so rather than invent one they are raw
       orderings whose **margin is printed** for the reader to judge.
    """
    notes: list[str] = []
    for axis in TIE_BREAK_AXES:
        values = {m: _axis_value(cells_by_model[m], axis.key) for m in tied}
        missing = sorted(m for m, v in values.items() if v is None)
        if missing:
            notes.append(
                f"`{axis.key}` is unmeasured for {_models(missing)}, so it cannot "
                f"fairly separate the set (using it would award the tie to "
                f"whichever model happened to get a measurement)"
            )
            continue
        ranked = sorted(values.items(), key=lambda kv: (-kv[1], kv[0]))
        best_model, best_value = ranked[0]
        _, second_value = ranked[1]
        margin = best_value - second_value
        if margin <= axis.band:
            band_note = (
                f"within the measured {TIE_BAND} tie-band"
                if axis.banded_by_measurement
                else "not separated"
            )
            notes.append(
                f"`{axis.key}` is {band_note} "
                f"({best_value:.4f} vs {second_value:.4f}, margin "
                f"{margin:.4f}{axis.unit})"
            )
            continue
        detail = (
            f"broken on the disclosed secondary axis **{axis.label}**: "
            f"`{best_model}` {_axis_fmt(axis, best_value)} vs "
            f"{_axis_fmt(axis, second_value)} for the next member "
            f"(margin {_axis_fmt(axis, margin)})"
        )
        if axis.banded_by_measurement:
            detail += (
                f". This axis is banded by measurement: the lead must exceed "
                f"`TIE_BAND` = {TIE_BAND}, sized from the sibling's measured "
                f"~0.01 run-to-run drift on identical code."
            )
        else:
            detail += (
                ". **This axis has no measured drift figure**, so it is a raw "
                "ordering rather than a significance test — the margin is printed "
                "so you can judge how thin it is."
            )
        if notes:
            detail += " Earlier axes could not resolve the set: " + "; ".join(notes) + "."
        return best_model, axis, detail
    return None, None, "; ".join(notes)


def _axis_fmt(axis: TieBreakAxis, value: float) -> str:
    if axis.key == "mem_headroom_bytes":
        return _gib(value)
    return f"{value:.4f}{axis.unit}" if not axis.unit else f"{value:.1f}{axis.unit}"


def recommend_for_class(
    cells: Sequence[Mapping],
    hardware_class: str,
    *,
    latency_budget_ms: float | None = None,
    confidence: float = DEFAULT_CONFIDENCE,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
) -> ClassRecommendation:
    """The recommendation for one hardware class — **or the tied set**.

    ``cells`` are this class's **annotated** cells (see :func:`annotate_cells`).

    Algorithm — and note that it is *not* the spec's "argmax `route_score`",
    which the measured data cannot support (see the module docstring):

    1. **Filter** to cells that are `ok`, that carry telemetry, whose
       ``fits_class`` is genuinely ``True``, and that meet ``latency_budget_ms``
       if one is supplied. ``fits_class is None`` is **unmeasured, not
       non-fitting**, and is excluded with its own distinct reason.
    2. **Rank on the paired bootstrap** -> the non-dominated set.
    3. If exactly one survives, it is a **measured win**.
    4. If more than one survives, that **tied set is the result**, and a
       suggested pick is resolved on a disclosed secondary axis — or not at all.

    ``latency_budget_ms`` defaults to ``None`` = **no latency budget applied**.
    No budget is defined for the profiled classes anywhere in the tree, and
    inventing one would put a fabricated threshold in a customer-facing artifact;
    the filter exists and is tested, and the report states plainly when no budget
    was applied.
    """
    mine = [c for c in cells if str(c.get("hardware_class")) == hardware_class]
    kinds = sorted({k for k in (_mem_kind(c) for c in mine) if k})
    rec_kind = kinds[0] if len(kinds) == 1 else None
    if len(kinds) > 1:
        LOG.warning(
            "hardware class %s produced more than one mem_kind (%s) — VRAM and "
            "the CPU-only RSS substitute are NOT comparable; they are rendered in "
            "separate tables",
            hardware_class, kinds,
        )

    excluded: list[Exclusion] = []
    candidates: list[str] = []
    for cell in sorted(mine, key=lambda c: str(c.get("model"))):
        verdict = _classify(cell, latency_budget_ms=latency_budget_ms)
        if verdict is None:
            candidates.append(str(cell.get("model")))
        else:
            excluded.append(verdict)

    base = dict(
        hardware_class=hardware_class,
        label=_class_label(hardware_class),
        mem_kind=rec_kind,
        n_cells=len(mine),
        candidates=candidates,
        excluded=excluded,
        latency_budget_ms=latency_budget_ms,
    )
    if not candidates:
        return ClassRecommendation(**base)

    by_model = {str(c.get("model")): c for c in mine}
    verdicts = _pair_verdicts(
        by_model, candidates,
        confidence=confidence, resamples=resamples, seed=seed,
    )
    leading = _leading_set(candidates, verdicts)

    if len(leading) == 1:
        rest = [m for m in candidates if m not in leading]
        return ClassRecommendation(
            **base,
            leading_set=leading,
            recommended=leading[0],
            runner_up=_leading_set(rest, verdicts) if rest else [],
            basis=BASIS_PAIRED,
        )

    pick, axis, detail = _tie_break(by_model, leading)
    return ClassRecommendation(
        **base,
        leading_set=leading,
        recommended=pick,
        runner_up=[m for m in leading if m != pick],
        basis=BASIS_TIE_BREAK if pick is not None else BASIS_NONE,
        tie_break_axis=axis.key if axis is not None else None,
        tie_break_detail=detail,
    )


# --------------------------------------------------------------------------
# Formatting helpers — every one of them refuses to print a fabricated number
# --------------------------------------------------------------------------

_GIB = 1024 ** 3


def _gib(value) -> str:
    """Bytes -> ``"12.34 GiB"``. **Binary** GiB — the unit the class budgets use."""
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return NA_UNMEASURED
    return f"{float(value) / _GIB:.2f} GiB"


def _num(value, spec: str = ".3f", suffix: str = "") -> str:
    """A measured number, or an explicit N/A. **Never a 0 standing in for None.**"""
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return NA_UNMEASURED
    return f"{float(value):{spec}}{suffix}"


def _models(names: Iterable[str]) -> str:
    names = list(names)
    if not names:
        return "(none)"
    return ", ".join(f"`{n}`" for n in names)


def _score_render(cell: Mapping, metric: str) -> str:
    """``route_score`` / ``param_score``, or why there is no number."""
    if not _is_ok(cell):
        return NA_MEASUREMENT_FAILED
    return _num(cell.get(f"{metric}_score"))


def _ci_render(cell: Mapping, metric: str) -> str:
    """The 95% CI as **bounds**, never as ``score ± half_width``.

    The percentile interval is **not symmetric** about the point estimate
    (M2-I2-04's contract), so a ``±`` rendering would be a different — and wrong
    — interval. A zero-width interval (every record scoring identically) is a
    real result and prints as real bounds; a failure prints as text.
    """
    if not _is_ok(cell):
        return NA_MEASUREMENT_FAILED
    low = cell.get(f"{metric}_ci_low")
    high = cell.get(f"{metric}_ci_high")
    if low is None or high is None:
        return NA_UNMEASURED
    return f"[{float(low):.3f}, {float(high):.3f}]"


def _mem_render(cell: Mapping) -> str:
    """This cell's memory figure **in its own kind's terms**, or an explicit N/A.

    Never merges VRAM and RSS: the value returned is whichever column
    ``mem_kind`` names, and the table header this lands under names that kind.
    """
    if not _has_telemetry(cell):
        return NA_NO_TELEMETRY
    mem = _mem_bytes(cell)
    if mem is None:
        return (
            NA_UNMEASURED if cell.get("telemetry_status") == TELEMETRY_OK
            else f"{NA_UNMEASURED} (telemetry failed)"
        )
    rendered = _gib(mem)
    if _is_spilling(cell):
        rendered += " ⚠️ spilling to CPU"
    return rendered


def _fit_render(cell: Mapping) -> str:
    """fits-class: ``yes`` / over-budget / **unmeasured** — three distinct facts."""
    if not _has_telemetry(cell):
        return NA_NO_TELEMETRY
    fits = cell.get("fits_class")
    if fits is True:
        return "yes"
    if fits is False:
        return NA_EXCEEDS_BUDGET
    return f"{NA_UNMEASURED} — `fits_class` is null, which is NOT `false`"


def _card_meta_from_catalog() -> dict[str, dict]:
    """``{model_id: {quant_tier, params_B, size_GB}}`` from the model cards.

    Imported **lazily**: the catalog pulls YAML and the config loader, and this
    module must stay importable for an offline render even where the cards are
    not present. Degrades to ``{}`` with a warning rather than failing the render
    — the metadata is a disclosure column, not the measurement.
    """
    try:
        from project.ai.config.models.catalog import ModelCatalog

        catalog = ModelCatalog()
    except Exception as exc:  # noqa: BLE001 — a card-metadata column is not the matrix
        LOG.warning(
            "model-card metadata unavailable (%s); params_B/size_GB will render "
            "as %r", exc, NA_NOT_DECLARED,
        )
        return {}
    return {
        name: {
            "quant_tier": getattr(model, "quant_tier", None),
            "params_B": getattr(model, "params_B", None),
            "size_GB": getattr(model, "size_GB", None),
        }
        for name, model in catalog.all_models().items()
    }


def _params_render(meta: Mapping) -> str:
    value = meta.get("params_B")
    if value is None:
        return NA_NOT_DECLARED
    return f"{float(value):.1f}B"


def _size_render(meta: Mapping) -> str:
    """``size_GB`` — **decimal** GB, and undeclared on every card today.

    Renders :data:`NA_NOT_DECLARED`, **never 0**: M2-I2-02 deferred the values
    rather than estimate them, precisely because a wrong ``size_GB`` in a
    whitepaper is worse than an absent one.
    """
    value = meta.get("size_GB")
    if value is None:
        return NA_NOT_DECLARED
    return f"{float(value):.2f} GB"


_MEM_HEADERS = {
    MEM_KIND_VRAM: "peak VRAM (GiB)",
    MEM_KIND_RSS: "peak RSS / RAM-delta (GiB) — CPU-only substitute, NOT VRAM",
}

#: The same distinction, short enough for a prose bullet. Still names the kind —
#: **there is no rendering of a memory figure anywhere in this module that does
#: not carry its kind**, which is what makes silently comparing VRAM against the
#: CPU-only RSS substitute structurally impossible rather than merely discouraged.
_MEM_INLINE = {
    MEM_KIND_VRAM: "peak VRAM",
    MEM_KIND_RSS: "peak RSS / RAM-delta (CPU-only substitute, NOT VRAM)",
}


def _mem_header(kind: str | None) -> str:
    """The memory column's header — **it names the kind**, always.

    This is the mechanism by which VRAM and the CPU-only RSS substitute can never
    be silently compared: they never share a column, and a column never fails to
    say which one it holds.
    """
    if kind is None:
        return "memory (kind unknown — unmeasured)"
    return _MEM_HEADERS.get(kind, f"memory ({kind})")


def _mem_inline(kind: str | None) -> str:
    """The memory kind's short label, for prose. Never omitted, never merged."""
    if kind is None:
        return "memory (kind unknown)"
    return _MEM_INLINE.get(kind, f"memory ({kind})")


# --------------------------------------------------------------------------
# The rendered whitepaper
# --------------------------------------------------------------------------


def render_report(
    cells: Iterable[Mapping],
    *,
    source: str | None = None,
    git_sha: str | None = None,
    latency_budget_ms: float | None = None,
    confidence: float = DEFAULT_CONFIDENCE,
    resamples: int = DEFAULT_RESAMPLES,
    seed: int = DEFAULT_SEED,
    card_meta: Mapping[str, Mapping] | None = None,
    annotate_fn: Callable[..., list[dict]] | None = None,
) -> str:
    """Render the model-fitness matrix whitepaper as a markdown string.

    Sections: **methodology** (every disclosure in :data:`DISCLOSURES`), the
    **per-hardware-class recommendation**, the **full matrix appendix**, the
    **reproducibility statement**, and the **refresh cadence**.

    Calls :func:`annotate_cells` unconditionally, closing M2-I2-04's wiring gap
    (``annotate_cell`` is not wired into ``run_matrix``, so cells arrive from the
    JSONL with no CI columns), and :func:`latest_cells` to collapse the
    append-only sink to one cell per ``(hardware_class, model)``.

    Deterministic: no timestamps and a seeded bootstrap, so it is byte-reproducible
    from a given ``model_fitness.jsonl``.

    Raises
    ------
    UnattributableMatrixError
        Non-empty input whose cells carry no ``git_sha`` and no attestation. See
        :func:`resolve_matrix_shas`.
    """
    cells = latest_cells(cells)

    lines: list[str] = []
    lines.append("# Model-fitness matrix — which local model should I run on my hardware?")
    lines.append("")
    if source:
        lines.append(f"_Source: `{source}`_")
        lines.append("")

    if not cells:
        lines.append(
            f"_No `{SCHEMA}` cells found — run "
            "`python -m project.ai.tests.eval.matrix_runner` first._"
        )
        lines.append("")
        return "\n".join(lines)

    # Provenance is resolved BEFORE any expensive bootstrap: a matrix that will
    # be refused should be refused immediately, not after a minute of resampling.
    shas, attested = resolve_matrix_shas(cells, git_sha=git_sha)

    annotate = annotate_fn or annotate_cells
    cells = annotate(cells, confidence=confidence, resamples=resamples, seed=seed)
    meta = dict(card_meta) if card_meta is not None else _card_meta_from_catalog()

    classes = sorted({str(c.get("hardware_class")) for c in cells})

    lines.append(
        "**The headline finding is a tied set, not a winner.** At this corpus's "
        f"held-out **n = {EXPECTED_TEST_SPLIT_N}**, the paired bootstrap cannot "
        f"resolve a routing difference smaller than about **{PAIRED_FLOOR_RECORDS} "
        f"records (≈ {PAIRED_FLOOR_SCORE:.2f})**. For most model pairs the honest "
        "answer is *\"these models are statistically indistinguishable on routing "
        "for this corpus\"* — so this report says that, per class, and names every "
        "member of every tied set rather than manufacturing an order out of noise."
    )
    lines.append("")

    lines.extend(_render_methodology(cells, classes, latency_budget_ms))
    lines.extend(
        _render_recommendations(
            cells, classes,
            latency_budget_ms=latency_budget_ms,
            confidence=confidence, resamples=resamples, seed=seed,
        )
    )
    lines.extend(_render_appendix(cells, classes, meta))
    lines.extend(
        _render_reproducibility(
            cells, shas, attested,
            confidence=confidence, resamples=resamples, seed=seed,
        )
    )

    lines.append("## Refresh cadence")
    lines.append("")
    lines.append(REFRESH_CADENCE)
    lines.append("")
    return "\n".join(lines)


def _render_methodology(
    cells: Sequence[Mapping], classes: Sequence[str], latency_budget_ms: float | None
) -> list[str]:
    lines = ["## Methodology", ""]

    n_values = sorted({c.get("n_records") for c in cells if _is_ok(c)})
    lines.append(
        f"**Profiled hardware classes:** {_models(classes)} — "
        + "; ".join(f"`{c}` = {_class_label(c)}" for c in classes)
        + "."
    )
    lines.append("")
    if n_values and n_values != [EXPECTED_TEST_SPLIT_N]:
        lines.append(
            f"> ⚠️ **The cells report n = {n_values}, not the expected "
            f"{EXPECTED_TEST_SPLIT_N}.** Every interval below is sized by the n "
            "the cells actually carry; the disclosures are written for the "
            "held-out test split and may not describe this data. Check the "
            "sweep's `--split` before reading anything into this matrix."
        )
        lines.append("")

    if latency_budget_ms is None:
        lines.append(
            "**Latency budget: none applied.** The recommendation is filtered on "
            "fits-in-class only. No latency budget is defined for these hardware "
            "classes anywhere in the tree, and inventing a threshold for a "
            "customer-facing artifact would be exactly the kind of "
            "number-that-looks-measured this report refuses to print. Supply one "
            "explicitly with `--latency-budget-ms` to apply it; the filter is "
            "implemented and tested."
        )
    else:
        lines.append(
            f"**Latency budget applied: p50 ≤ {latency_budget_ms:.0f} ms** "
            "(operator-supplied; no budget is defined for these classes in the "
            "tree, so this threshold is an input to this render, not a measured "
            "property of the class)."
        )
    lines.append("")

    for disclosure in DISCLOSURES:
        lines.append(f"### {disclosure.title}")
        lines.append("")
        lines.append(disclosure.body)
        lines.append("")
    return lines


def _render_recommendations(
    cells: Sequence[Mapping],
    classes: Sequence[str],
    *,
    latency_budget_ms: float | None,
    confidence: float,
    resamples: int,
    seed: int,
) -> list[str]:
    lines = ["## Recommended model per hardware class", ""]
    lines.append(
        "Candidates must **fit the class** and meet the latency budget; the "
        "ranking is the **paired bootstrap**, never the marginal CIs (which "
        "overlap for essentially every pair) and never raw `route_score` "
        "ordering. What is reported is the **non-dominated set** — every "
        "candidate that no other candidate is *shown* to beat."
    )
    lines.append("")

    for hardware_class in classes:
        rec = recommend_for_class(
            cells, hardware_class,
            latency_budget_ms=latency_budget_ms,
            confidence=confidence, resamples=resamples, seed=seed,
        )
        lines.extend(_render_one_recommendation(rec, cells, confidence=confidence))
    return lines


def _render_one_recommendation(
    rec: ClassRecommendation, cells: Sequence[Mapping], *, confidence: float
) -> list[str]:
    by_model = {
        str(c.get("model")): c
        for c in cells
        if str(c.get("hardware_class")) == rec.hardware_class
    }
    lines = [f"### {rec.label} — `{rec.hardware_class}`", ""]
    lines.append(
        f"{len(rec.candidates)} of {rec.n_cells} cell(s) qualify "
        f"(fit the class"
        + (
            f"; p50 ≤ {rec.latency_budget_ms:.0f} ms"
            if rec.latency_budget_ms is not None
            else "; no latency budget applied"
        )
        + ")."
    )
    lines.append("")

    if not rec.candidates:
        lines.append(
            "**No model can be recommended for this class.** Not one cell both "
            "measured successfully and fit the class, so there is nothing to "
            "recommend — and an empty candidate set is a fact about the sweep, "
            "not a verdict on the models."
        )
        lines.append("")
    elif rec.basis == BASIS_PAIRED:
        lines.append(
            f"**Recommended: `{rec.recommended}`** — and this one is a **measured "
            "win**: the paired bootstrap shows it beating every other qualifying "
            "model on routing, which at this corpus size is a genuinely rare and "
            "strong result."
        )
        lines.append("")
        lines.extend(_render_member_list([rec.recommended], by_model))
        if not rec.runner_up:
            lines.append("Runner-up: (none — no other candidate qualified).")
        elif len(rec.runner_up) > 1:
            lines.append(
                "Runner-up: " + _models(rec.runner_up) + " — the best of the "
                "remainder, and itself a tied set (they are indistinguishable "
                "from each other, just not from the winner's lead)."
            )
        else:
            lines.append("Runner-up: " + _models(rec.runner_up) + ".")
        lines.append("")
    else:
        lines.append(
            f"**No single model is measurably best on routing for this class.** "
            f"Under the paired bootstrap ({confidence:.0%}, "
            f"n = {_rec_n(by_model, rec)}) no qualifying model is shown to beat "
            f"any of the {len(rec.leading_set)} below, so the honest result is a "
            f"**tied set of {len(rec.leading_set)}**:"
        )
        lines.append("")
        lines.extend(_render_member_list(rec.leading_set, by_model))
        dominated = [m for m in rec.candidates if m not in rec.leading_set]
        if dominated:
            lines.append(
                f"({len(dominated)} further candidate(s) — {_models(dominated)} — "
                "qualified for this class but are **not** in the tied set: some "
                "model above *is* shown to beat them. They are a real result, "
                "just not a contender.)"
            )
            lines.append("")
        if rec.basis == BASIS_TIE_BREAK:
            lines.append(
                f"**Suggested pick within the tied set: `{rec.recommended}`** — "
                f"{rec.tie_break_detail}"
            )
            lines.append("")
            lines.append(
                "> ⚠️ **This is a tie-break convention, not a routing win.** The "
                "models above are statistically indistinguishable on routing for "
                "this corpus; the pick exists so the table yields an actionable "
                "answer, and it rests entirely on the disclosed secondary axis "
                "named above. If you care about a different axis, pick a different "
                "member of the tied set — the data does not object."
            )
            lines.append("")
            lines.append(
                "Rest of the tied set: " + _models(rec.runner_up) + "."
            )
        else:
            lines.append(
                "**No pick is offered within this tied set** — no disclosed "
                "secondary axis can resolve it"
                + (f" ({rec.tie_break_detail})" if rec.tie_break_detail else "")
                + ". **The tied set above is the answer**; any of its members is "
                "as defensible as any other on this evidence, and inventing a "
                "winner here would be reporting noise as a ranking."
            )
        lines.append("")

    if rec.excluded:
        lines.append("**Excluded from the recommendation:**")
        lines.append("")
        for exclusion in rec.excluded:
            lines.append(f"- `{exclusion.model}` — {exclusion.detail}")
        lines.append("")
    return lines


def _rec_n(by_model: Mapping[str, Mapping], rec: ClassRecommendation) -> str:
    ns = sorted({
        by_model[m].get("n_records") for m in rec.leading_set if m in by_model
    })
    return ", ".join(str(n) for n in ns) if ns else "?"


def _render_member_list(
    models: Sequence[str], by_model: Mapping[str, Mapping]
) -> list[str]:
    lines: list[str] = []
    for model in models:
        cell = by_model.get(model, {})
        lines.append(
            f"- `{model}` — route {_score_render(cell, 'route')} "
            f"{_ci_render(cell, 'route')}, param {_score_render(cell, 'param')} "
            f"{_ci_render(cell, 'param')}, {_num(cell.get('tok_per_s'), '.1f')} "
            f"tok/s, p50 {_num(cell.get('latency_p50_ms'), '.1f')} ms, "
            f"{_mem_inline(_mem_kind(cell))} {_mem_render(cell)}"
        )
    lines.append("")
    return lines


def _render_appendix(
    cells: Sequence[Mapping], classes: Sequence[str], meta: Mapping[str, Mapping]
) -> list[str]:
    lines = ["## Full matrix appendix", ""]
    lines.append(
        "Every cell, including the ones excluded from the recommendation. "
        "**Routing accuracy is hardware-invariant** — it is scored against the "
        "same held-out corpus regardless of the box — so a model's `route_score` "
        "should agree across classes to within the harness's own drift; latency "
        "and the memory column are what actually vary per class. CIs are "
        "**bounds**, not `±`. A cell exceeding its class budget still reports a "
        "**real** `route_score`; it is merely not recommendable there."
    )
    lines.append("")

    for hardware_class in classes:
        mine = [c for c in cells if str(c.get("hardware_class")) == hardware_class]
        by_kind: dict[str | None, list[Mapping]] = defaultdict(list)
        kinds = sorted({k for k in (_mem_kind(c) for c in mine) if k})
        # Cells with no kind of their own (no telemetry at all) ride with the
        # class's single kind; if a class somehow produced TWO kinds, they get
        # separate tables — VRAM and the RSS substitute must never share a column.
        default_kind = kinds[0] if len(kinds) == 1 else None
        for cell in mine:
            by_kind[_mem_kind(cell) or default_kind].append(cell)

        lines.append(f"### {_class_label(hardware_class)} — `{hardware_class}`")
        lines.append("")
        if len(kinds) > 1:
            lines.append(
                f"> ⚠️ **This class produced more than one memory kind ({kinds}).** "
                "VRAM and the CPU-only peak-RSS/RAM-delta substitute measure "
                "different things and are **not comparable**, so they are split "
                "into separate tables below. A single class reporting both means "
                "the sweep mislabelled something — check it before reading these "
                "rows."
            )
            lines.append("")
        for kind in sorted(by_kind, key=lambda k: (k is None, k or "")):
            lines.extend(_render_class_table(by_kind[kind], kind, meta))
    return lines


def _render_class_table(
    cells: Sequence[Mapping], kind: str | None, meta: Mapping[str, Mapping]
) -> list[str]:
    lines: list[str] = []
    mem_header = _mem_header(kind)
    header = (
        "| model | quant | params_B † | size_GB ‡ | status | route_score "
        "| route 95% CI | param_score | param 95% CI | p50 ms | p95 ms | tok/s "
        f"| cold load ms | {mem_header} | fits class? |"
    )
    lines.append(header)
    lines.append("|" + "|".join(["---"] * 15) + "|")
    for cell in sorted(cells, key=lambda c: str(c.get("model"))):
        model = str(cell.get("model"))
        card = meta.get(model, {})
        lines.append(
            f"| `{model}` | {cell.get('quant') or '—'} | {_params_render(card)} "
            f"| {_size_render(card)} | {cell.get('status')} "
            f"| {_score_render(cell, 'route')} | {_ci_render(cell, 'route')} "
            f"| {_score_render(cell, 'param')} | {_ci_render(cell, 'param')} "
            f"| {_num(cell.get('latency_p50_ms'), '.1f')} "
            f"| {_num(cell.get('latency_p95_ms'), '.1f')} "
            f"| {_num(cell.get('tok_per_s'), '.1f')} "
            f"| {_num(cell.get('cold_load_ms'), '.0f')} "
            f"| {_mem_render(cell)} | {_fit_render(cell)} |"
        )
    lines.append("")
    lines.append(
        "† `params_B` is the Ollama tag's **advertised** parameter count (14.0 "
        "for phi4, not the exact 14.7B `/api/show` reports). "
        "‡ `size_GB` is **decimal GB** and is undeclared on every card — see the "
        "methodology; it is rendered absent, never 0. The memory column above is "
        "**binary GiB**, and the two units never share a column."
    )
    lines.append("")
    return lines


def _render_reproducibility(
    cells: Sequence[Mapping],
    shas: Sequence[str],
    attested: bool,
    *,
    confidence: float,
    resamples: int,
    seed: int,
) -> list[str]:
    lines = ["## Reproducibility statement", ""]

    corpus_versions = sorted({
        str(c.get("corpus_version")) for c in cells if c.get("corpus_version")
    })
    run_ids = sorted({str(c.get("run_id")) for c in cells if c.get("run_id")})
    runs = sorted({c.get("runs") for c in cells if c.get("runs") is not None})
    splits = sorted({str(c.get("split")) for c in cells if c.get("split")})

    if len(shas) > 1:
        lines.append(
            f"> ⚠️ **MIXED PROVENANCE — these cells were measured at {len(shas)} "
            "different commits.** Comparing models across code shas is a "
            "confound: a routing-prompt or graph change between them would show "
            "up as a model difference. The shas are listed below rather than "
            "collapsed to one, because the reader needs to see it. Re-run the "
            "whole matrix at a single commit before publishing."
        )
        lines.append("")
    if len(corpus_versions) > 1:
        lines.append(
            f"> ⚠️ **MIXED CORPUS VERSIONS ({', '.join(corpus_versions)}).** Cells "
            "scored against different corpora are not comparable to each other. "
            "Re-run the whole matrix against one corpus version."
        )
        lines.append("")

    lines.append(f"- **Measured at commit:** {', '.join(f'`{s}`' for s in shas)}" + (
        " — ⚠️ **operator attestation**, not read from the cells: the cells "
        "themselves carry no `git_sha`, and this value was supplied at render "
        "time. It is only as good as the operator's memory."
        if attested else
        " (read from the cells' own `git_sha`, i.e. the commit the **measurement** "
        "ran at — not the commit this report was rendered at)."
    ))
    lines.append(
        f"- **Corpus version:** {', '.join(f'`{v}`' for v in corpus_versions) or '—'}"
        f" · **split:** {', '.join(f'`{s}`' for s in splits) or '—'} (held out)"
    )
    lines.append(
        f"- **Runs per record:** {', '.join(str(r) for r in runs) or '—'} "
        "(odd by contract — `statistics.median` averages the two middles on an "
        "even N, which would score a flapping record at a meaningless 0.5)"
    )
    lines.append(
        f"- **CI method:** percentile bootstrap over the **per-record** scores "
        f"(n = records, not runs) · **resamples:** {resamples:,} · "
        f"**confidence:** {confidence:.0%} · **seed:** `{seed}` "
        "(required and recorded — a whitepaper number that moves between renders "
        "of the same data is not defensible)"
    )
    lines.append(
        f"- **Ranking method:** paired percentile bootstrap on `score_A − score_B` "
        "over the **same** resampled records, so the corpus draw cancels; "
        f"tie-band `{TIE_BAND}`, non-dominated set. Never `argmax route_score`."
    )
    lines.append(f"- **Sweep run ids:** {', '.join(f'`{r}`' for r in run_ids) or '—'}")
    lines.append("")
    lines.append("Reproduce with:")
    lines.append("")
    lines.append("```sh")
    lines.append("# 1. Sweep each hardware class in the api container (pytest is NOT")
    lines.append("#    installed there; nothing live runs from the host).")
    lines.append("docker exec -e MALCOLM_EVAL_GIT_SHA=$(git rev-parse HEAD) \\")
    lines.append("  malcolm-api-1 python -m project.ai.tests.eval.matrix_runner \\")
    lines.append("    --models <ids> --hardware-class <class> --split test --runs 3")
    lines.append("")
    lines.append("# 2. Render this report from the JSONL sink (offline, deterministic).")
    lines.append("python -m project.ai.tests.eval.model_fitness_report \\")
    lines.append(
        f"  --in benchmark_results/model_fitness.jsonl --seed {seed} "
        f"--resamples {resamples}"
    )
    lines.append("```")
    lines.append("")
    return lines


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _default_results_path() -> Path:
    """``matrix_runner``'s sink — ``tests/benchmark_results/model_fitness.jsonl``."""
    return (
        Path(__file__).resolve().parent.parent
        / "benchmark_results" / "model_fitness.jsonl"
    )


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="model_fitness_report",
        description=(
            "Render the model-fitness matrix whitepaper (P4.3) from the "
            "model_fitness.jsonl sink: methodology, per-hardware-class "
            "recommendation (paired bootstrap, tied sets reported as tied sets), "
            "full matrix appendix, and a reproducibility statement."
        ),
    )
    parser.add_argument(
        "--in", dest="in_path", default=None,
        help="input model_fitness.jsonl (default: the matrix_runner sink)",
    )
    parser.add_argument(
        "--out", default=None,
        help="write the markdown report here (default: print to stdout)",
    )
    parser.add_argument(
        "--git-sha", default=None,
        help=(
            "operator ATTESTATION of the commit these cells were measured at. "
            "Only for cells whose own git_sha is empty; rendered as an "
            "attestation, not as data. Prefer re-running the sweep with "
            "MALCOLM_EVAL_GIT_SHA set."
        ),
    )
    parser.add_argument(
        "--latency-budget-ms", type=float, default=None,
        help=(
            "p50 latency budget for the fits-in-class filter. Default: NONE "
            "applied — no budget is defined for these classes, and this report "
            "will not invent one."
        ),
    )
    parser.add_argument(
        "--resamples", type=int, default=DEFAULT_RESAMPLES,
        help=f"bootstrap resamples (default {DEFAULT_RESAMPLES})",
    )
    parser.add_argument(
        "--confidence", type=float, default=DEFAULT_CONFIDENCE,
        help=f"two-sided CI coverage (default {DEFAULT_CONFIDENCE})",
    )
    parser.add_argument(
        "--seed", type=int, default=DEFAULT_SEED,
        help=f"bootstrap seed; required and recorded (default {DEFAULT_SEED})",
    )
    return parser.parse_args(list(argv))


def main(argv: Sequence[str] | None = None) -> int:
    """CLI: render the whitepaper.

    Returns a process exit code: ``0`` on success, ``2`` when the matrix is
    **unattributable** and the render is refused (see
    :class:`UnattributableMatrixError`) — a distinct code, because "we refused to
    publish an unattributable artifact" is not the same failure as a crash.
    """
    logging.basicConfig(level=logging.INFO)
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    in_path = Path(args.in_path) if args.in_path else _default_results_path()

    cells = load_cells(in_path)
    try:
        report = render_report(
            cells,
            source=str(in_path),
            git_sha=args.git_sha,
            latency_budget_ms=args.latency_budget_ms,
            confidence=args.confidence,
            resamples=args.resamples,
            seed=args.seed,
        )
    except UnattributableMatrixError as exc:
        print(f"\n{exc}\n", file=sys.stderr, flush=True)
        return 2

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(report, encoding="utf-8")
        print(f"wrote model-fitness matrix -> {out_path}", flush=True)
    else:
        print(report, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
