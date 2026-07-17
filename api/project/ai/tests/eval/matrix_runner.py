#!/usr/bin/env python3
"""**Model-fitness matrix runner** — the M-model x hardware-class sweep on the
``prop-dspy-route-0709/P1`` harness (prop-grounding-0709 M2-I2-01, implements
``prop-grounding-0709/P4.1``).

Answers the customer question *"which local model should I run on my hardware?"*
by scoring each **(model x hardware_class)** cell of the fitness matrix with the
**same routing metric the sibling initiative optimizes against** — never a fork
of it.

Consume, never fork
-------------------
This module modifies **nothing**. It is a new orchestration surface *around* the
sibling's harness, importing its primitives:

* ``eval/loader.load_corpus`` — the versioned routing corpus (the **held-out
  ``test`` split only**, for defensibility).
* ``eval/runner.score_corpus`` — the N-run-median scoring engine, which itself
  calls ``eval/scorer.route_score`` + ``param_score``. **This module never
  re-derives route accuracy**: doing so would be the second divergent scorer the
  consume-not-fork boundary exists to prevent (``scorer.py:12,35`` names this
  file as a consumer of that published contract).
* ``benchmark_models.{ensure_model_pulled,unload_all_ollama_models,
  wait_for_unload,warmup_model}`` — the Ollama lifecycle, **imported, never
  edited**. ``benchmark_models.py`` stays byte-intact (OQ-005(a)) so the
  CLI-baseline ``results.jsonl`` it already collected stays comparable; this
  runner therefore writes its **own** sink (``model_fitness.jsonl``).
* ``benchmark_report.{family_of,quant_of}`` — the model-id -> family/quant
  parse, reused rather than re-invented.
* ``baseline._git_sha`` — the provenance helper (see "Provenance" below).

**No CI-floor is imported or computed here.** A FLOOR is a regression gate; this
matrix is a fitness table (fold-in §A.4). Orthogonal concerns.

Two sinks (mirrors ``benchmark_models.py``)
-------------------------------------------
Per run: a **JSONL append** to ``benchmark_results/model_fitness.jsonl`` (the
durable source of truth, carrying full per-record detail) **plus** a best-effort
**OpenSearch ship** to ``malcolm_ai_benchmarks-model_fitness-*`` — the ADR-008
per-benchmark sibling reserved by name at ``docs/adr/008-...:65`` — imported
under a degrade-to-noop guard and self-disabling when no cluster is reachable.
``results_path=None`` returns records only and writes **nothing** (the hermetic
path).

⚠️ **Downstream obligation (M2-I2-03 / M2-I2-04).** :data:`TEMPLATE`'s mapping is
``dynamic: strict``, mirroring ``corpus_fitness_tier_emit``, and
:func:`cell_to_doc` projects a cell down to exactly :data:`TEMPLATE`'s mapped
properties. So when 03 adds hardware telemetry columns (tok/s, VRAM/RSS, p50/p95,
cold/warm) or 04 adds the bootstrap CI bounds to the cell record, they **must**
add those properties to :data:`TEMPLATE` and bump its ``_meta.mapping_version``
— otherwise the new column is **silently dropped from the index** (it is filtered
out before the bulk, so nothing errors; the JSONL keeps it, but the viz surface
never sees it). Adding the property is the whole opt-in.

Injectable seams (hermetic testability)
---------------------------------------
:func:`run_matrix` routes every live operation through a seam, so the unit tests
run with **no live LLM, no Ollama, no OpenSearch, no network**:

* ``select_fn_factory(model_id, chat_model) -> SelectFn`` — the primary seam.
  Supplying it means **no graph and no chat model are ever constructed**
  (``score_corpus``'s single ``select_fn`` seam, one factory call per model).
* ``build_model_fn(model_id) -> chat_model``  -> ``build_chat_model(catalog.get(id))``
* ``lifecycle_fn(ollama_url, model_def) -> Awaitable[bool]`` -> the Ollama
  pull/unload/warmup sequence above (``False`` => fail-soft skip of that cell).
* ``telemetry_fn(model_id, hardware_class) -> Awaitable[dict]`` — **the M2-I2-03
  seam. Declared, deliberately NOT implemented here** (default: no telemetry
  keys). Its returned dict is merged into the cell record.
* ``ship_fn(cells) -> dict`` -> :func:`ship_matrix_cells`.
* ``git_sha`` / ``graph`` — injectable for hermetic provenance + to skip the
  ``compile_graph`` import cost.

Hazards this module is built around
-----------------------------------
1. **Vacuous-BREACH.** ``score_corpus`` over **zero records returns 0.0**, not an
   error — so a typo'd filter renders a *catastrophic* result having measured
   nothing. This runner has filter knobs (``models`` / ``quant`` / ``split`` /
   ``stratum``), so it asserts **both** populations (model cells AND corpus
   records) are non-empty and raises :class:`EmptyPopulationError` **before any
   model, graph, or lifecycle call is constructed** — not merely before scoring.
2. **Infra outage != low score.** ``score_corpus`` raises
   :class:`~project.ai.tests.eval.runner.CorpusRunAborted` once ``max_errors``
   errored *invocations* accumulate (counted per invocation, not per record).
   That is caught **per cell** and surfaced as ``status="aborted"`` with
   ``route_score``/``param_score`` explicitly **``None``** — never ``0.0`` — so a
   dead Ollama relay can never render as a legitimate poor result. M2-I2-05 must
   render a ``None`` score as "N/A — measurement failed", never as a number.
3. **Argument/env validation happens first.** ``runs`` is validated (>= 1 **and
   odd**) on the entrypoint *and* on the argparse path, before anything
   expensive: ``statistics.median`` averages the two middle values on even N, so
   ``runs=2`` yields a meaningless per-record ``0.5``.

Provenance
----------
``git_sha`` reads **``MALCOLM_EVAL_GIT_SHA`` first**, then falls back to shelling
out to git — and :func:`resolve_git_sha` **warns loudly to stderr** when it still
lands empty. The api container (the only environment that can produce live
results) has neither a git binary nor a ``.git`` dir, so the subprocess branch
always yields ``""`` there; the sibling shipped baselines that were silently
unattributable before catching this. The env-first logic is **imported** from
``baseline._git_sha`` rather than copied — this module adds only the missing warn.

Scope
-----
This module does **not** compute confidence intervals (M2-I2-04) and does **not**
do hardware telemetry (M2-I2-03). It deliberately retains what a CI needs on
every cell: ``cell["records"][i]["route_score"]`` (already a median-of-runs) and
the per-run lists ``["route_scores"]`` / ``["param_scores"]``.

This file is a CLI script + importable module, NOT a pytest module — its filename
intentionally does not match ``test_*``, so pytest does not collect it. Live
runs are ``docker exec``-ed in the api container as
``python -m project.ai.tests.eval.matrix_runner`` (pytest is not installed
there); the hermetic tests live in ``test_matrix_runner.py``.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime
import json
import logging
import os
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Awaitable, Callable, Sequence

# Make ``project.ai.*`` importable when invoked from ``api/`` (PYTHONPATH=.) or
# from the repo root. Mirrors the corpus_fitness_sweep / benchmark_models shim.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from project.ai.config.models.catalog import ModelCatalog  # noqa: E402
from project.ai.config.models.factory import build_chat_model  # noqa: E402
from project.ai.tests.benchmark_models import (  # noqa: E402
    ensure_model_pulled,
    unload_all_ollama_models,
    wait_for_unload,
    warmup_model,
)
from project.ai.tests.benchmark_report import family_of, quant_of  # noqa: E402

# Provenance: env-first git sha. Imported (NOT copied) — two naive copies of this
# helper already exist (``baseline``/``adversarial_budget``); a third is exactly
# what fold-in hazard 2 forbids. ``baseline`` is stdlib-only at module level, so
# this import is cheap and carries **no** FLOOR concept into this module.
from project.ai.tests.eval.baseline import _git_sha as _baseline_git_sha  # noqa: E402
from project.ai.tests.eval.loader import (  # noqa: E402
    CORPUS_VERSION,
    CorpusRecord,
    load_corpus,
)
from project.ai.tests.eval.runner import (  # noqa: E402
    DEFAULT_MAX_ERRORS,
    DEFAULT_TIMEOUT,
    CorpusRunAborted,
    build_graph_select_fn,
    score_corpus,
)

# Live OpenSearch shipping helpers. Guarded so a missing ``requests`` in a bare
# local env degrades to JSONL-only rather than breaking at import time — the
# same idiom as ``benchmark_models.py:103-110``.
try:  # pragma: no cover - exercised via the injected-session tests
    from project.ai.tests.benchmark_to_opensearch import (  # noqa: E402
        OS_URL as _DEFAULT_OS_URL,
    )
    from project.ai.tests.benchmark_to_opensearch import _session  # noqa: E402
except Exception:  # noqa: BLE001
    _DEFAULT_OS_URL = "https://opensearch:9200"

    def _session():  # type: ignore[misc]
        return None


LOG = logging.getLogger(__name__)

__all__ = [
    "ALIAS",
    "BENCHMARK",
    "DEFAULT_RUNS",
    "INDEX",
    "PREFIX",
    "SCHEMA",
    "TEMPLATE",
    "EmptyPopulationError",
    "cell_to_doc",
    "main",
    "resolve_git_sha",
    "run_matrix",
    "ship_matrix_cells",
]

#: Record schema tag written on every cell (mirrors the additive ``run_index``
#: precedent — this runner *tags*, it never mutates a shape it consumes).
SCHEMA = "model_fitness/1.0"

#: Scored runs per record. **Odd by contract** — ``statistics.median`` averages
#: the two middles on even N, so ``runs=2`` yields a meaningless per-record 0.5.
DEFAULT_RUNS = 3

#: The held-out split. Scoring the matrix on ``test`` only is what makes it
#: defensible (the sibling optimizes against train/dev).
DEFAULT_SPLIT = "test"

# --------------------------------------------------------------------------
# Index topology — the ADR-008 model_fitness sibling (reserved by name at
# ``docs/adr/008-ai-benchmark-index-topology.md:65``; not invented here).
# --------------------------------------------------------------------------

BENCHMARK = "model_fitness"
PREFIX = os.environ.get("AI_BENCHMARK_INDEX_PREFIX", f"malcolm_ai_benchmarks-{BENCHMARK}")
INDEX = f"{PREFIX}-000001"
ALIAS = PREFIX

TEMPLATE = {
    "index_patterns": [f"{PREFIX}-*"],
    # Explicit priority so this per-benchmark template unambiguously wins over
    # any generic malcolm_ai_benchmarks-* fallback (sibling patterns are
    # disjoint; a collision only arises against a broad -* template).
    "priority": 200,
    "template": {
        "settings": {"number_of_shards": 1, "number_of_replicas": 0},
        "mappings": {
            # strict: a column added by M2-I2-03/04 without a TEMPLATE update
            # fails loudly in the ship log rather than going silently unindexed.
            "dynamic": "strict",
            "_meta": {"mapping_version": 2, "schema": SCHEMA},
            "properties": {
                "@timestamp": {"type": "date"},
                # keyword discriminator so a malcolm_ai_benchmarks-* query can
                # tell this benchmark's docs from its siblings' (ADR-008).
                "benchmark": {"type": "keyword"},
                "schema": {"type": "keyword"},
                "run_id": {"type": "keyword"},
                # --- the matrix axes ---
                "model": {"type": "keyword"},
                "family": {"type": "keyword"},
                "quant": {"type": "keyword"},
                "hardware_class": {"type": "keyword"},
                # --- what was measured ---
                "route_score": {"type": "float"},
                "param_score": {"type": "float"},
                # --- M2-I2-04: the disclosed bootstrap CI (``matrix_stats``
                # writes these via ``annotate_cell``; ``matrix_stats.CI_COLUMNS``
                # is the authoritative list and a test pins it against this
                # mapping). The n=3 ``run_spread`` block is deliberately NOT
                # mapped — see ``matrix_stats.annotate_cell``.
                "route_ci_low": {"type": "float"},
                "route_ci_high": {"type": "float"},
                "route_ci_half_width": {"type": "float"},
                "param_ci_low": {"type": "float"},
                "param_ci_high": {"type": "float"},
                "param_ci_half_width": {"type": "float"},
                "ci_method": {"type": "keyword"},
                "ci_confidence": {"type": "float"},
                "ci_resamples": {"type": "integer"},
                "ci_seed": {"type": "long"},
                "ci_status": {"type": "keyword"},
                "runs": {"type": "integer"},
                "n_records": {"type": "integer"},
                "n_errors": {"type": "integer"},
                # --- outage vs result (hazard 2) ---
                "status": {"type": "keyword"},
                "error": {"type": "text"},
                # --- reproducibility disclosure ---
                "split": {"type": "keyword"},
                "stratum": {"type": "keyword"},
                "corpus_version": {"type": "keyword"},
                "git_sha": {"type": "keyword"},
                # --- hardware telemetry (M2-I2-03; produced by
                # ``hardware_telemetry.make_telemetry_fn``, merged via the
                # ``telemetry_fn`` seam). Mapped here because this mapping is
                # ``dynamic: strict`` + ``cell_to_doc`` projects to mapped keys
                # only, so an unmapped column is silently dropped from the index
                # while still appearing in the JSONL. See
                # ``hardware_telemetry.telemetry_keys()``, which a test pins
                # against these properties.
                "telemetry_status": {"type": "keyword"},
                "telemetry_error": {"type": "text"},
                "hardware_kind": {"type": "keyword"},
                # VRAM (GPU classes) and the peak-RSS/RAM-delta substitute
                # (CPU-only classes) are DISTINCT columns with an explicit
                # ``mem_kind`` marker, never one merged "memory" number — an
                # OQ-005 requirement, so the two can never be silently compared.
                "mem_kind": {"type": "keyword"},
                "mem_vram_bytes": {"type": "long"},
                "mem_ps_size_bytes": {"type": "long"},
                "mem_rss_bytes": {"type": "long"},
                "mem_rss_peak_bytes": {"type": "long"},
                "n_probes": {"type": "integer"},
                "tok_per_s": {"type": "float"},
                "latency_p50_ms": {"type": "float"},
                "latency_p95_ms": {"type": "float"},
                "cold_load_ms": {"type": "float"},
                "warm_load_ms": {"type": "float"},
                "class_budget_bytes": {"type": "long"},
                "fits_class": {"type": "boolean"},
                "fit_status": {"type": "keyword"},
            },
        },
    },
}

#: Cell statuses. ``ok`` carries real scores; ``aborted`` (infra outage) and
#: ``skipped`` (model unavailable / lifecycle failure) carry ``None`` scores and
#: MUST NOT be rendered as a number by M2-I2-05.
STATUS_OK = "ok"
STATUS_ABORTED = "aborted"
STATUS_SKIPPED = "skipped"


class EmptyPopulationError(ValueError):
    """A filter combination selected **zero** cells or zero corpus records.

    Raised **before any model/graph/lifecycle is constructed**, because
    ``score_corpus`` over an empty record set returns ``0.0`` rather than
    raising — which would render as a catastrophic matrix cell while having
    measured nothing at all (fold-in hazard 1). Distinct from a low score and
    distinct from :class:`~project.ai.tests.eval.runner.CorpusRunAborted`: this
    one means *the filters were wrong*, not *the infrastructure failed*.
    """


# --------------------------------------------------------------------------
# Provenance
# --------------------------------------------------------------------------


def resolve_git_sha(
    *,
    git_sha: str | None = None,
    git_sha_fn: Callable[[], str] | None = None,
    warn_stream=None,
) -> str:
    """The commit this matrix was produced by — env first, then git, then warn.

    Precedence: an explicit ``git_sha`` argument (hermetic tests / callers that
    already know it) > ``MALCOLM_EVAL_GIT_SHA`` > ``git rev-parse HEAD``. The
    env-var-first ordering and the subprocess fallback are **imported** from
    ``baseline._git_sha``, not re-implemented — a third naive copy is precisely
    what fold-in hazard 2 forbids. What this function adds is the part that was
    missing: **a loud stderr warning when the sha still lands empty**, so a
    matrix can never be silently unattributable to the code that produced it.

    Never raises — provenance is best-effort — but it is never *silent* either.

    Parameters
    ----------
    git_sha
        Short-circuit the lookup entirely (``""`` is treated as "not supplied"
        and still falls through to the env/git lookup + warn).
    git_sha_fn
        Injectable lookup seam (default ``baseline._git_sha``).
    warn_stream
        Where the empty-sha warning goes (default ``sys.stderr``).

    Returns
    -------
    str
        The resolved sha, or ``""`` when it could not be determined (warned).
    """
    if git_sha:
        return git_sha
    fn = git_sha_fn or _baseline_git_sha
    try:
        resolved = (fn() or "").strip()
    except Exception as exc:  # noqa: BLE001 — provenance must never be fatal
        LOG.warning("git sha lookup raised (%s); treating as empty", exc)
        resolved = ""
    if not resolved:
        stream = warn_stream if warn_stream is not None else sys.stderr
        print(
            "\nWARNING: git_sha is empty — this model-fitness matrix cannot be "
            "attributed to a commit.\n"
            "         The api container has no git binary and no .git dir, and "
            "it is the only\n"
            "         environment that can produce live results. Pass the sha "
            "in explicitly:\n"
            "           docker exec -e MALCOLM_EVAL_GIT_SHA=$(git rev-parse "
            "HEAD) \\\n"
            "             malcolm-api-1 python -m "
            "project.ai.tests.eval.matrix_runner ...\n",
            file=stream,
            flush=True,
        )
        LOG.warning("git_sha empty: matrix cells will be unattributable")
    return resolved


# --------------------------------------------------------------------------
# Seam defaults
# --------------------------------------------------------------------------


async def _default_lifecycle(ollama_url: str, model_def) -> bool:
    """Default Ollama lifecycle for one model — **imported**, never re-written.

    Reuses ``benchmark_models``' helpers verbatim in its own order: ensure the
    tag is pulled, unload whatever is resident (only one model resident at a
    time), wait for VRAM to clear, then warm the model in. Non-Ollama providers
    are a no-op.

    Phase-3 correction (2026-07-16): this used to justify the unload with "the
    M2-I1 live sweep hit CUDA OOM at ~24 GB", implying a 24 GB card. rlyeh's
    cards are 49140 MiB each; M2-I1 OOM'd through **contention** with an
    unrelated vLLM pinned to GPU 0, not through capacity. Unloading between
    models is still correct — the reason was wrong.

    Returns ``False`` on a hard pull failure so the caller can fail-soft-skip
    that cell (mirroring ``benchmark_models``' skip), rather than scoring a
    model that was never actually loaded.
    """
    if getattr(model_def, "provider", None) != "ollama":
        return True
    if not await ensure_model_pulled(ollama_url, model_def.model):
        LOG.warning("could not pull %s; skipping cell", model_def.model)
        return False
    await unload_all_ollama_models(ollama_url)
    await wait_for_unload(ollama_url)
    await warmup_model(ollama_url, model_def.model)
    return True


def _default_results_path() -> Path:
    """The durable model-fitness sink — a **separate file** from the routing
    ``results.jsonl``, which stays untouched for CLI-baseline comparability."""
    return (
        Path(__file__).resolve().parent.parent
        / "benchmark_results" / "model_fitness.jsonl"
    )


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


# --------------------------------------------------------------------------
# Projection + shipping (pure projection; injectable IO — the tier_emit shape)
# --------------------------------------------------------------------------


def cell_to_doc(cell: dict) -> dict:
    """Project one cell record into its OpenSearch document (**pure**).

    Drops the bulky ``records`` detail (the JSONL keeps it — it is the durable
    source of truth, and it is what M2-I2-04's bootstrap reads) and keeps only
    the mapped, queryable columns of :data:`TEMPLATE`. Unmapped keys are dropped
    rather than shipped, so a strict-mapping rejection cannot be caused by a
    detail field this projection simply does not need.
    """
    mapped = set(TEMPLATE["template"]["mappings"]["properties"])
    doc = {k: v for k, v in cell.items() if k in mapped and v is not None}
    doc.setdefault("@timestamp", cell.get("timestamp") or _now_iso())
    doc.setdefault("benchmark", BENCHMARK)
    return doc


def _ensure_index(session, os_url: str) -> None:
    """Register the template + concrete index + write alias (idempotent).

    Mirrors ``corpus_fitness_tier_emit._ensure_index`` for the model_fitness
    sibling. No ``--recreate`` path: cells are additive + deterministically keyed.
    """
    r = session.put(f"{os_url}/_index_template/{PREFIX}", json=TEMPLATE, timeout=30)
    r.raise_for_status()
    r = session.put(
        f"{os_url}/{INDEX}",
        json={"aliases": {ALIAS: {"is_write_index": True}}},
        timeout=30,
    )
    if r.status_code not in (200, 201) and "already_exists" not in r.text:
        r.raise_for_status()


def _bulk_ship(session, docs: Sequence[dict], os_url: str) -> int:
    """Bulk-index ``docs`` into the write alias. Returns the count sent.

    The natural key of a matrix cell is ``(run_id, model, hardware_class)``, so
    re-shipping a run overwrites idempotently rather than double-counting.
    """
    body: list[str] = []
    n = 0
    for doc in docs:
        _id = f"{doc.get('run_id')}:{doc.get('model')}:{doc.get('hardware_class')}"
        body.append(json.dumps({"index": {"_index": ALIAS, "_id": _id}}))
        body.append(json.dumps(doc))
        n += 1
    if not n:
        return 0
    r = session.post(
        f"{os_url}/_bulk",
        data="\n".join(body) + "\n",
        headers={"Content-Type": "application/x-ndjson"},
        timeout=180,
    )
    r.raise_for_status()
    res = r.json()
    if res.get("errors"):
        bad = [i for i in res["items"] if i.get("index", {}).get("error")][:3]
        raise RuntimeError(f"bulk had errors, first: {json.dumps(bad, indent=2)}")
    return n


def ship_matrix_cells(cells, *, session=None, os_url: str | None = None) -> dict:
    """Ship matrix cells to ``malcolm_ai_benchmarks-model_fitness-*``.

    Best-effort by contract, mirroring ``benchmark_to_opensearch.ship_run`` /
    ``corpus_fitness_tier_emit.ship_tier_attribution``: if no session can be
    built (no credentials) or the cluster is unreachable or any I/O raises, this
    **returns a "skipped" status and never raises**. The JSONL sink is the
    durable source of truth; a matrix run must not die because a cluster is
    absent (and a bare ``docker exec python`` does not inherit gunicorn's
    resolved OpenSearch auth, so "absent" is the common case).

    Parameters
    ----------
    cells
        Cell records (as returned by :func:`run_matrix`); projected via
        :func:`cell_to_doc`.
    session
        An injected ``requests.Session`` (tests inject a fake). An injected
        session is **not** closed here; a self-built one is.
    os_url
        Override the OpenSearch base URL.

    Returns
    -------
    dict
        ``{"status": "shipped"|"skipped", "shipped": int, "index": str,
        "alias": str, "reason": str?}``.
    """
    os_url = os_url or os.environ.get("OPENSEARCH_URL", _DEFAULT_OS_URL)
    docs = [cell_to_doc(c) for c in cells]
    own_session = False
    if session is None:
        session = _session()
        own_session = True
    if session is None:
        LOG.info(
            "model-fitness shipping disabled: no OpenSearch credentials "
            "(set OPENSEARCH_USER/PASSWORD or mount the curlrc)"
        )
        return {
            "status": "skipped",
            "reason": "no cluster (no credentials)",
            "shipped": 0,
            "index": INDEX,
            "alias": ALIAS,
        }
    try:
        _ensure_index(session, os_url)
        n = _bulk_ship(session, docs, os_url)
        session.post(f"{os_url}/{ALIAS}/_refresh", timeout=30)
        return {"status": "shipped", "shipped": n, "index": INDEX, "alias": ALIAS}
    except Exception as e:  # noqa: BLE001 — best-effort by contract; never raise
        LOG.warning(
            "model-fitness shipping disabled after error (%s); "
            "no cluster write, JSONL/matrix is unaffected", e
        )
        return {
            "status": "skipped",
            "reason": f"error: {e}",
            "shipped": 0,
            "index": INDEX,
            "alias": ALIAS,
        }
    finally:
        if own_session and session is not None:
            try:
                session.close()
            except Exception:  # noqa: BLE001 — teardown best-effort
                pass


# --------------------------------------------------------------------------
# Validation (hazard 3: everything the entrypoint advertises holds here, and
# the argparse path reuses exactly these functions)
# --------------------------------------------------------------------------


def _validate_runs(runs: int) -> int:
    """``runs`` must be >= 1 **and odd**. Raises :class:`ValueError`.

    Odd is not a style preference: :func:`statistics.median` (which
    ``score_corpus`` applies per record) averages the two middle values on even
    N, so ``runs=2`` produces a per-record ``0.5`` that corresponds to no
    observed outcome at all.
    """
    if runs < 1:
        raise ValueError(f"runs must be >= 1, got {runs}")
    if runs % 2 == 0:
        raise ValueError(
            f"runs must be ODD, got {runs}: statistics.median averages the two "
            f"middle values on an even N, so a record that routes correctly on "
            f"one run and not the other scores a meaningless 0.5. Use "
            f"{runs - 1} or {runs + 1}."
        )
    return runs


# --------------------------------------------------------------------------
# The matrix runner
# --------------------------------------------------------------------------


async def run_matrix(
    *,
    models: Sequence[str],
    hardware_class: str,
    quant: str | None = None,
    split: str | None = DEFAULT_SPLIT,
    stratum: str | None = None,
    runs: int = DEFAULT_RUNS,
    ollama_url: str | None = None,
    safety_mode: str = "single",
    max_errors: int | None = DEFAULT_MAX_ERRORS,
    timeout: float = DEFAULT_TIMEOUT,
    results_path: str | Path | None = None,
    records: Sequence[CorpusRecord] | None = None,
    git_sha: str | None = None,
    run_id: str | None = None,
    catalog: ModelCatalog | None = None,
    graph=None,
    build_model_fn: Callable[[str], object] | None = None,
    select_fn_factory: Callable[[str, object], object] | None = None,
    lifecycle_fn: Callable[[str, object], Awaitable[bool]] | None = None,
    telemetry_fn: Callable[[str, str], Awaitable[dict]] | None = None,
    ship_fn: Callable[[Sequence[dict]], dict] | None = None,
) -> list[dict]:
    """Score one **(models x hardware_class)** slice of the model-fitness matrix.

    One cell record per model, scored by ``score_corpus`` over the held-out
    corpus split — the *same* metric the sibling initiative optimizes against.
    Routing accuracy is **hardware-invariant** (this is the number measured
    once); ``hardware_class`` is carried as a disclosure/label column here and is
    what M2-I2-03's per-class latency + memory telemetry will hang off.

    Parameters
    ----------
    models
        Model catalog ids to score (the M axis). Must be non-empty **after** the
        ``quant`` filter, else :class:`EmptyPopulationError`.
    hardware_class
        The hardware class label this slice was measured on (e.g.
        ``"rlyeh-gpu-48gb"``). Free-text; ``OLLAMA_URL`` selects the endpoint.
    quant
        Optional filter on the model ids' quant tier (via
        ``benchmark_report.quant_of``, e.g. ``"q4_K_M"``).
    split
        Corpus split (default ``"test"``, the **held-out** split — the whole
        point of the matrix's defensibility). ``None`` = every split.
    stratum
        Optional corpus stratum filter.
    runs
        Invocations per record (default :data:`DEFAULT_RUNS`). **Must be odd.**
    ollama_url
        Ollama endpoint (default ``$OLLAMA_URL`` then ``http://ollama:11434``,
        matching ``benchmark_models``). Read at call time, never at import.
    results_path
        JSONL sink to append each cell to. **``None`` returns records only and
        writes nothing** (the hermetic path).
    records
        Pre-loaded corpus records; bypasses ``load_corpus`` (mainly for tests).
    git_sha, run_id, catalog, graph, build_model_fn, select_fn_factory,
    lifecycle_fn, telemetry_fn, ship_fn
        Injectable seams — see the module docstring.

    Returns
    -------
    list[dict]
        One ``model_fitness/1.0`` cell record per model, in ``models`` order.
        Each carries corpus-level ``route_score`` / ``param_score`` (``None``
        when ``status != "ok"``) plus the full ``records`` detail — per-record
        medians *and* the per-run lists — which is what M2-I2-04's bootstrap CI
        and M2-I2-05's rendering read.

    Raises
    ------
    EmptyPopulationError
        Zero model cells or zero corpus records survived the filters. Raised
        **before** any model/graph/lifecycle construction (hazard 1).
    ValueError
        ``runs`` < 1 or even (hazard 3).
    """
    # ---- 1. Validate arguments FIRST — before any I/O or construction. ----
    runs = _validate_runs(runs)

    # ---- 2. Guard the model-cell population (a typo'd --quant empties it). ----
    selected = [m for m in models if quant is None or quant_of(m) == quant]
    if not selected:
        raise EmptyPopulationError(
            f"no model cells selected: models={list(models)!r} quant={quant!r} "
            f"left an EMPTY matrix. Nothing would be measured, and an empty "
            f"matrix is not a result — check the filters."
        )

    # ---- 3. Guard the corpus population (score_corpus returns 0.0 on []). ----
    if records is None:
        records = load_corpus(split=split, stratum=stratum)
    records = list(records)
    if not records:
        raise EmptyPopulationError(
            f"no corpus records selected: split={split!r} stratum={stratum!r} "
            f"matched 0 records. score_corpus would return route_score=0.0 for "
            f"this — a catastrophic-looking cell that measured NOTHING. This is "
            f"a filter error, not a result."
        )

    # ---- 4. Provenance (warns loudly to stderr when it lands empty). ----
    git_sha = resolve_git_sha(git_sha=git_sha)

    # ---- 5. Only NOW is anything expensive allowed to exist. ----
    ollama_url = ollama_url or os.environ.get("OLLAMA_URL", "http://ollama:11434")
    run_id = run_id or datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )
    lifecycle_fn = lifecycle_fn or _default_lifecycle
    # An explicitly-passed ``catalog`` is honoured even alongside a custom
    # ``build_model_fn`` (it still drives the availability check + lifecycle);
    # a real ``ModelCatalog`` is only constructed when we are fully on the
    # default path, so the guards above never pay for one.
    _catalog: ModelCatalog | None = catalog
    if select_fn_factory is None and build_model_fn is None:
        _catalog = catalog or ModelCatalog()
        _resolved_catalog = _catalog

        def build_model_fn(model_id: str):  # noqa: ANN001
            return build_chat_model(_resolved_catalog.get(model_id))

    if select_fn_factory is None and graph is None:
        # Compile the graph ONCE and reuse it across every cell (mirrors
        # ``benchmark_models``' "build the graph ONCE" decision — per-cell
        # isolation rides on a unique ``thread_id``, not a fresh graph).
        # Imported lazily and only here: the guards above must be able to fire
        # without paying for a compile, and the hermetic path never needs one.
        from langgraph.checkpoint.memory import MemorySaver

        from project.ai.agent.graph import compile_graph

        graph = compile_graph(MemorySaver())

    LOG.info(
        "model-fitness matrix: models=%s hardware_class=%s split=%s runs=%d "
        "n_records=%d -> %s",
        selected, hardware_class, split, runs, len(records),
        results_path or "(return only)",
    )

    cells: list[dict] = []
    sink = None
    if results_path is not None:
        results_path = Path(results_path)
        results_path.parent.mkdir(parents=True, exist_ok=True)
        sink = results_path.open("a", encoding="utf-8")

    try:
        for model_id in selected:
            cell = await _score_cell(
                model_id=model_id,
                hardware_class=hardware_class,
                records=records,
                runs=runs,
                split=split,
                stratum=stratum,
                run_id=run_id,
                git_sha=git_sha,
                ollama_url=ollama_url,
                safety_mode=safety_mode,
                max_errors=max_errors,
                timeout=timeout,
                catalog=_catalog,
                graph=graph,
                build_model_fn=build_model_fn,
                select_fn_factory=select_fn_factory,
                lifecycle_fn=lifecycle_fn,
                telemetry_fn=telemetry_fn,
            )
            cells.append(cell)
            if sink is not None:
                sink.write(json.dumps(cell) + "\n")
                sink.flush()
    finally:
        if sink is not None:
            sink.close()

    # Second sink: best-effort OpenSearch. Only when the JSONL sink was also
    # written — ``results_path=None`` is the hermetic path and writes NOTHING.
    if results_path is not None:
        ship = ship_fn or ship_matrix_cells
        try:
            status = ship(cells)
            LOG.info("model-fitness ship: %s", status)
        except Exception as e:  # noqa: BLE001 — belt-and-braces; ship never raises
            LOG.warning("model-fitness ship raised unexpectedly (%s); ignored", e)

    return cells


async def _score_cell(
    *,
    model_id: str,
    hardware_class: str,
    records: Sequence[CorpusRecord],
    runs: int,
    split: str | None,
    stratum: str | None,
    run_id: str,
    git_sha: str,
    ollama_url: str,
    safety_mode: str,
    max_errors: int | None,
    timeout: float,
    catalog: ModelCatalog | None,
    graph,
    build_model_fn,
    select_fn_factory,
    lifecycle_fn,
    telemetry_fn,
) -> dict:
    """Score one (model x hardware_class) cell. Never raises for a model fault.

    A model that cannot be pulled/built is ``status="skipped"``; an infra outage
    (:class:`CorpusRunAborted`) is ``status="aborted"``. **Both carry
    ``route_score=None``, never ``0.0``** — hazard 2: an outage must never be
    renderable as a legitimate poor result.
    """
    base = _cell_base(
        model_id, hardware_class, run_id, git_sha, split, stratum, runs, len(records),
    )

    select_fn = None
    if select_fn_factory is not None:
        # Hermetic path: no graph, no chat model, no lifecycle. score_corpus's
        # single seam is all we need.
        select_fn = select_fn_factory(model_id, None)
    else:
        model_def = catalog.get(model_id) if catalog is not None else None
        if catalog is not None and (
            model_def is None or not model_def.is_available()
        ):
            return _skipped(base, f"{model_id} not found/available in the catalog")
        if model_def is not None:
            try:
                if not await lifecycle_fn(ollama_url, model_def):
                    return _skipped(base, f"lifecycle failed for {model_id} (pull)")
            except Exception as exc:  # noqa: BLE001 — fail-soft, mirrors the CLI
                return _skipped(base, f"lifecycle raised for {model_id}: {exc}"[:200])
        try:
            chat_model = build_model_fn(model_id)
        except Exception as exc:  # noqa: BLE001 — fail-soft, mirrors the CLI
            return _skipped(base, f"build_chat_model failed for {model_id}: {exc}"[:200])
        select_fn = build_graph_select_fn(
            graph,
            chat_model,
            safety_mode=safety_mode,
            timeout=timeout,
            run_id=f"{run_id}:{model_id}",
        )

    try:
        report = await score_corpus(
            records=records,
            select_fn=select_fn,
            runs=runs,
            max_errors=max_errors,
            timeout=timeout,
            run_id=f"{run_id}:{model_id}",
        )
    except CorpusRunAborted as exc:
        # Hazard 2: an infrastructure outage, NOT a regression. Surfaced with
        # explicitly-null scores so nothing downstream can render it as 0.0.
        LOG.error(
            "model-fitness cell %s/%s ABORTED after %d errored invocations "
            "(max_errors=%s) — this is an INFRASTRUCTURE failure, not a model "
            "result. Check the Ollama endpoint at %s before reading anything "
            "into this matrix.",
            model_id, hardware_class, exc.n_errors, exc.max_errors, ollama_url,
        )
        cell = dict(base)
        cell.update(
            status=STATUS_ABORTED,
            route_score=None,
            param_score=None,
            n_errors=exc.n_errors,
            error=str(exc)[:500],
            records=[asdict(r) for r in exc.partial],
        )
        return cell

    cell = dict(base)
    cell.update(
        status=STATUS_OK,
        route_score=report.route_score,
        param_score=report.param_score,
        n_records=report.n_records,
        n_errors=report.n_errors,
        # Retained for M2-I2-04's bootstrap: per-record medians + per-run lists.
        records=[asdict(r) for r in report.records],
    )
    if telemetry_fn is not None:
        # M2-I2-03's seam. Merged, never computed here.
        cell.update(await telemetry_fn(model_id, hardware_class))
    return cell


def _cell_base(
    model_id: str,
    hardware_class: str,
    run_id: str,
    git_sha: str,
    split: str | None,
    stratum: str | None,
    runs: int,
    n_records: int,
) -> dict:
    """The disclosure columns every cell carries, whatever its status."""
    return {
        "schema": SCHEMA,
        "run_id": run_id,
        "timestamp": _now_iso(),
        "model": model_id,
        "family": family_of(model_id),
        "quant": quant_of(model_id),
        "hardware_class": hardware_class,
        "split": split or "all",
        "stratum": stratum or "all",
        "corpus_version": CORPUS_VERSION,
        "git_sha": git_sha,
        "runs": runs,
        "n_records": n_records,
        "n_errors": 0,
    }


def _skipped(base: dict, reason: str) -> dict:
    """A fail-soft skipped cell — null scores, never 0.0."""
    LOG.warning("model-fitness cell skipped: %s", reason)
    cell = dict(base)
    cell.update(
        status=STATUS_SKIPPED, route_score=None, param_score=None,
        error=reason, records=[],
    )
    return cell


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _odd_positive_int(value: str) -> int:
    """argparse type for ``--runs``: reuses :func:`_validate_runs` verbatim.

    Hazard 3: the sibling shipped two bugs where a bad env var and an argparse
    usage error escaped *upstream of every assertion* — so the CLI path must
    enforce the same contract the entrypoint advertises, not a parallel one.
    """
    try:
        parsed = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not an integer") from None
    try:
        return _validate_runs(parsed)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="matrix_runner",
        description=(
            "Model-fitness matrix runner (P4.1): scores each (model x "
            "hardware_class) cell on the held-out routing corpus split with the "
            "sibling's route_score/param_score. Appends model_fitness/1.0 cells "
            "to benchmark_results/model_fitness.jsonl and ships them to "
            "malcolm_ai_benchmarks-model_fitness-* (best-effort)."
        ),
    )
    parser.add_argument(
        "--models", required=True,
        help="comma-separated model catalog ids (the M axis)",
    )
    parser.add_argument(
        "--hardware-class", required=True,
        help="hardware class label for this slice (e.g. rlyeh-gpu-48gb)",
    )
    parser.add_argument(
        "--quant", default=None,
        help="filter the models to one quant tier (e.g. q4_K_M)",
    )
    parser.add_argument(
        "--split", default=DEFAULT_SPLIT,
        help=f"corpus split to score (default {DEFAULT_SPLIT!r} — the held-out split)",
    )
    parser.add_argument("--stratum", default=None, help="corpus stratum filter")
    parser.add_argument(
        "--runs", type=_odd_positive_int, default=DEFAULT_RUNS,
        help=f"invocations per record; must be ODD (default {DEFAULT_RUNS})",
    )
    parser.add_argument(
        "--out", default=None,
        help="override the output jsonl (default benchmark_results/model_fitness.jsonl)",
    )
    parser.add_argument(
        "--no-opensearch", action="store_true",
        help="JSONL only; skip the OpenSearch ship",
    )
    parser.add_argument(
        "--no-telemetry", action="store_true",
        help=(
            "skip hardware telemetry (tok/s, memory, cold/warm, fit-check) and "
            "score routing only. Routing accuracy is hardware-invariant, so this "
            "is a legitimate cheap run — but the cells it writes CANNOT fill a "
            "per-class matrix. Telemetry is ON by default."
        ),
    )
    return parser.parse_args(list(argv))


async def main(argv: Sequence[str] | None = None) -> list[dict]:
    logging.basicConfig(level=logging.INFO)
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    out_path = Path(args.out) if args.out else _default_results_path()

    # ---- Wire the M2-I2-03 telemetry seam. -----------------------------------
    # Phase-3 fix (2026-07-16): this was MISSING. ``main()`` was written by
    # M2-I2-01 before ``hardware_telemetry`` existed, and M2-I2-03 was scoped to
    # its own module plus TEMPLATE — so nobody owned the wiring, and the CLI (the
    # ONLY live path) silently produced cells with no tok/s, no VRAM, no
    # cold/warm and no fit-check. It did not error; it just emitted half a matrix.
    # The hermetic tests could not catch it: they call ``run_matrix`` directly and
    # inject ``telemetry_fn``, so they never exercise the default wiring — the
    # same blind spot that let the sibling initiative ship a silently-empty
    # ``git_sha``.
    #
    # Imported inside ``main`` so only the live CLI path pays for it and the
    # module's import graph is unchanged. ``make_telemetry_fn`` validates the
    # class id and ``probes`` at factory time, so an unknown class fails HERE —
    # before a single model is pulled — rather than after an hour of sweeping.
    telemetry_fn = None
    if not args.no_telemetry:
        from project.ai.tests.eval.hardware_telemetry import make_telemetry_fn

        telemetry_fn = make_telemetry_fn(hardware_class=args.hardware_class)

    cells = await run_matrix(
        models=models,
        hardware_class=args.hardware_class,
        quant=args.quant,
        split=args.split,
        stratum=args.stratum,
        runs=args.runs,
        results_path=out_path,
        telemetry_fn=telemetry_fn,
        ship_fn=(lambda _cells: {"status": "skipped", "reason": "--no-opensearch"})
        if args.no_opensearch
        else None,
    )
    for c in cells:
        score = c["route_score"]
        rendered = "N/A (%s)" % c["status"] if score is None else f"{score:.4f}"
        print(
            f"{c['model']:<28} {c['hardware_class']:<18} route={rendered}",
            flush=True,
        )
    print(f"\nwrote {len(cells)} model-fitness cells to {out_path}", flush=True)
    return cells


if __name__ == "__main__":
    asyncio.run(main())
