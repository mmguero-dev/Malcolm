#!/usr/bin/env python3
"""N x M **corpus-fitness sweep** — the executable eval on the P1 runner.

The integrating sweep for the prop-grounding-0709 M2-I1 "corpus-fitness"
iteration (implements the sweep-integration of ``prop-grounding-0709/P3.1``).
It wires three already-landed pieces together *around* the
``prop-dspy-route-0709/P1`` runner without forking it:

* the **format-variant renderer** (M2-I1-02,
  ``corpus_fitness_renderer.render_corpus_variant`` / ``load_format`` /
  ``list_formats`` / ``parse_corpus``) — the N axis;
* the **judge-free qrels scorer** (M2-I1-03,
  ``corpus_fitness_scorer.score_query``) — the metric bundle;
* the **grounding retrieval + model lifecycle** (M1 ``rag``,
  ``config.models.factory.build_chat_model`` + ``ModelCatalog``) — the M axis;

and runs an **N-format x M-model** sweep over the corpus-fitness gold set
(M2-I1-01, ``corpus_fitness_loader.load_corpus_fitness``). Each
**(format x model x query)** cell produces one scored, ``format_id`` / ``model``
-tagged record appended to ``benchmark_results/corpus_fitness.jsonl`` — a
SEPARATE sink from the routing ``results.jsonl`` (mirrors, never mutates, the
runner's append/lifecycle pattern at ``benchmark_models.py:L803-L818``).

Two metric layers per cell (P3.2)
---------------------------------
1. **Retrieval (embedder-based, per format x query, deterministic).** For each
   format we ingest its rendered docs into a **per-format temp grounding index**
   (``malcolm-ai-grounding-fit-<format_id>``), embedding each Tier-1 doc via the
   Ollama ``nomic-embed-text`` path, then run
   ``rag.search_grounding_dashboards(query)`` -> the ordered retrieved ``uuid``s.
   This yields ``recall@k`` / ``mrr`` / ``ndcg`` — the "which shape retrieves
   best" signal. The query text is the fixed gold ``query`` (not model-rephrased).
2. **End-to-end grounding (per format x model x query).** The chat **model** is
   asked, given the query + the retrieved dashboards (title+uuid list), which
   dashboard UUID best answers the query — a bounded structured "cite the uuid"
   call (NOT the full agent graph; keeps it comparable + tractable) ->
   ``cited_uuid``. This yields ``citation_exact_match``; it is where the M axis
   enters.

The cell is scored judge-free with
``corpus_fitness_scorer.score_query(record, retrieved_uuids, tier_hit,
cited_uuid)`` -> the 9-key bundle.

Consume, never fork
-------------------
This module modifies **none** of ``benchmark_models.py`` / ``rag.py`` / the
renderer / the scorer / the loader. It reuses the runner's PATTERN (a model
loop, a per-model lifecycle, a JSONL append) and the M1 ``rag`` retrieval /
index primitives *as imports*. The per-format temp index is stood up by
**repointing rag's module globals** (``_GROUNDING_INDEX`` / ``_RAG_INDEX``) —
the ``*_live``-test idiom in ``test_grounding_retrieval._point_rag_at_live_cluster``
— and torn down in a ``finally`` so the sweep leaves no residue.

Injectable seams (hermetic testability)
---------------------------------------
:func:`run_sweep` routes every live operation through an injectable seam so the
wiring test can run WITHOUT a live OpenSearch / Ollama:

* ``retrieve_fn(query, k)``           -> ``rag.search_grounding_dashboards``
* ``embed_fn(text)``                  -> ``rag.get_embedding`` (ingest embeddings)
* ``cite_fn(model_id, model, q, hits)``-> :func:`_cite_best_uuid` (the model call)
* ``os_client_factory()``             -> ``rag.httpx.AsyncClient`` (temp-index I/O)
* ``build_model_fn(model_id)``        -> ``build_chat_model(catalog.get(id))``

The default temp-index create/ingest/refresh/delete are routed through
``os_client_factory`` (reusing rag's PURE body builders ``_grounding_index_body``
/ ``_grounding_pipeline_body`` and ``rag._flush_bulk``) rather than calling
``rag.create_grounding_index`` directly — so the hermetic test can assert the
create/delete calls land on a fake OS client without monkeypatching rag
internals. No rag code is modified.

This file is a CLI script + importable module, NOT a pytest module — its
filename intentionally does not match ``test_*``, so pytest does not collect it.
The live N x M x queries sweep is deferred to the operator's Phase-3 run (it
needs the live grounding stack + Ollama models); the hermetic wiring test lives
in ``test_corpus_fitness_sweep.py``.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime
import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Awaitable, Callable, Sequence

# Make ``project.ai.*`` importable when invoked from ``api/`` (PYTHONPATH=.) or
# from the repo root. Mirrors the benchmark_models.py / test_* path shim.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from langchain_core.messages import HumanMessage  # noqa: E402

from project.ai import rag  # noqa: E402
from project.ai.config.models.catalog import ModelCatalog  # noqa: E402
from project.ai.config.models.factory import build_chat_model  # noqa: E402
from project.ai.tests.eval.corpus_fitness_loader import (  # noqa: E402
    CorpusFitnessRecord,
    load_corpus_fitness,
)
from project.ai.tests.eval.corpus_fitness_renderer import (  # noqa: E402
    list_formats,
    load_format,
    parse_corpus,
    render_corpus_variant,
)
from project.ai.tests.eval.corpus_fitness_scorer import score_query  # noqa: E402

logger = logging.getLogger(__name__)

__all__ = [
    "SCHEMA",
    "TEMP_INDEX_PREFIX",
    "temp_index_name",
    "run_sweep",
    "main",
]

#: Record schema tag written on every appended line (mirrors the additive
#: ``run_index`` precedent — the sweep tags, it never mutates the runner shape).
SCHEMA = "corpus_fitness/1.0"

#: Per-format temp grounding index name prefix. Namespaced with ``-fit-`` so it
#: can never collide with the live ``malcolm-ai-grounding`` index, and so a
#: best-effort DELETE only ever targets a sweep-owned index (non-destructive to
#: any real grounding data).
TEMP_INDEX_PREFIX = "malcolm-ai-grounding-fit-"

#: Strict 8-4-4-4-12 hex UUID matcher for parsing the model's citation reply.
_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


def temp_index_name(format_id: str) -> str:
    """The per-format temp grounding index name for ``format_id``."""
    return f"{TEMP_INDEX_PREFIX}{format_id}"


# --------------------------------------------------------------------------
# Seam defaults
# --------------------------------------------------------------------------


def _default_os_client_factory():
    """Default OpenSearch client factory — a live ``rag.httpx.AsyncClient``.

    Reads rag's module-level ``_OS_VERIFY`` / ``_OS_AUTH`` at call time (bound
    from ``connections`` at import), so the same repoint idiom that redirects
    the index also carries the auth/verify config.
    """
    return rag.httpx.AsyncClient(
        verify=rag._OS_VERIFY, auth=rag._OS_AUTH, timeout=30.0,
    )


def _coerce_text(content) -> str:
    """Coerce a LangChain message ``.content`` (str | list-of-blocks) to text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                parts.append(str(block.get("text", "")))
        return " ".join(p for p in parts if p)
    return str(content)


async def _cite_best_uuid(
    model_id: str,
    chat_model,
    query: str,
    retrieved: Sequence[dict],
) -> str | None:
    """Bounded "cite the best dashboard uuid" call — the end-to-end M-axis step.

    Prompts ``chat_model`` with ``query`` + a numbered ``{title, uuid}`` list of
    the retrieved dashboards and asks for the single best ``uuid`` (or ``none``).
    Parses the reply with :data:`_UUID_RE` (a strict 36-char uuid match) and
    returns the lowercased uuid, or ``None`` when the model declines / no uuid is
    found / nothing was retrieved. Small + deterministic: temperature is bound to
    0 where the provider honors it (``.bind`` never raises). NOT the full agent
    graph — a comparable, tractable single call.

    Raising is the caller's signal to record ``cited_uuid=None`` + an ``error``
    and continue; this function itself does not swallow model errors.
    """
    if not retrieved:
        return None
    listing = "\n".join(
        f"{i}. {r.get('title', '') or ''} - {r.get('uuid', '') or ''}"
        for i, r in enumerate(retrieved, start=1)
    )
    prompt = (
        "You are grounding a Malcolm network-security question to the single "
        "best dashboard. Given the QUESTION and the numbered CANDIDATES "
        "(title - uuid), reply with ONLY the uuid of the dashboard that best "
        "answers the question, or the word none if no candidate answers it. "
        "Output the uuid alone, nothing else.\n\n"
        f"QUESTION: {query}\n\nCANDIDATES:\n{listing}\n\nBest dashboard uuid:"
    )
    model = chat_model
    try:
        # Most LangChain chat models honor a bound ``temperature`` call kwarg;
        # ``.bind`` returns a RunnableBinding and never raises, so this degrades
        # to the plain model for providers that ignore it.
        model = chat_model.bind(temperature=0)
    except Exception:  # noqa: BLE001 — best-effort determinism knob
        model = chat_model

    msg = await model.ainvoke([HumanMessage(content=prompt)])
    text = _coerce_text(getattr(msg, "content", msg))
    match = _UUID_RE.search(text)
    if match:
        return match.group(0).lower()
    # No uuid found: an explicit "none" (or any non-uuid reply) means "declined".
    return None


# --------------------------------------------------------------------------
# Per-format temp-index lifecycle (repoint rag globals; route I/O via a seam)
# --------------------------------------------------------------------------


async def _setup_format_index(
    format_id: str,
    docs: Sequence[dict],
    *,
    embed_fn: Callable[[str], Awaitable[list[float]]],
    os_client_factory: Callable[[], object],
) -> tuple[str, tuple[str, str]]:
    """Stand up the per-format temp grounding index and ingest ``docs``.

    Repoints rag's ``_GROUNDING_INDEX`` / ``_RAG_INDEX`` module globals to the
    temp name (returning the saved originals so the caller can restore them),
    ensures the hybrid pipeline + creates the temp index (HEAD-guarded, reusing
    rag's PURE body builders), embeds each Tier-1 doc via ``embed_fn`` and
    bulk-ingests via ``rag._flush_bulk``, then refreshes. Tier-2 docs are
    ingested WITHOUT embeddings (matching ``ingest_grounding_corpus``). All
    OpenSearch I/O goes through ``os_client_factory`` so it is hermetically
    injectable.

    On any failure the globals are restored before re-raising, so a later format
    is never left pointing at a half-built temp index. On success the globals
    STAY repointed (the retrieval loop reads them) — :func:`_teardown_format_index`
    restores them.
    """
    temp = temp_index_name(format_id)
    saved = (rag._GROUNDING_INDEX, rag._RAG_INDEX)
    rag._GROUNDING_INDEX = temp
    rag._RAG_INDEX = temp
    try:
        os_url = rag._OS_URL
        async with os_client_factory() as client:
            # Hybrid search pipeline (needed by the live Tier-1 hybrid path);
            # idempotent, air-gap-safe — create only when absent.
            existing = await client.get(
                f"{os_url}/_search/pipeline/{rag._GROUNDING_PIPELINE}"
            )
            if getattr(existing, "status_code", 200) != 200:
                await client.put(
                    f"{os_url}/_search/pipeline/{rag._GROUNDING_PIPELINE}",
                    json=rag._grounding_pipeline_body(),
                    headers={"Content-Type": "application/json"},
                )
            # Temp index create (HEAD-guarded, like create_grounding_index; the
            # 768/cosinesimil mapping comes verbatim from rag's pure builder).
            head = await client.head(f"{os_url}/{temp}")
            if getattr(head, "status_code", 404) != 200:
                await client.put(
                    f"{os_url}/{temp}",
                    json=rag._grounding_index_body(),
                    headers={"Content-Type": "application/json"},
                )
            # Embed Tier-1 docs + bulk ingest (Tier-2 docs carry no embedding).
            bulk: list[str] = []
            for doc in docs:
                d = dict(doc)
                if d.get("tier") == "1":
                    embed_text = " ".join(
                        x for x in (
                            d.get("title", ""), d.get("keywords", ""), d.get("text", ""),
                        ) if x
                    )
                    d["embedding"] = await embed_fn(embed_text)
                bulk.append('{"index":{}}')
                bulk.append(json.dumps(d))
            if bulk:
                # _flush_bulk targets rag._RAG_INDEX (== temp) via module globals.
                await rag._flush_bulk(client, bulk)
            await client.post(f"{os_url}/{temp}/_refresh")
    except Exception:
        rag._GROUNDING_INDEX, rag._RAG_INDEX = saved
        raise
    return temp, saved


async def _teardown_format_index(
    temp: str,
    saved: tuple[str, str],
    *,
    os_client_factory: Callable[[], object],
) -> None:
    """Delete the per-format temp index and restore the saved rag globals.

    Best-effort DELETE (only ever a ``-fit-`` sweep-owned index); the globals are
    restored in a ``finally`` so retrieval never stays repointed even if the
    delete fails.
    """
    try:
        async with os_client_factory() as client:
            await client.delete(f"{rag._OS_URL}/{temp}")
    finally:
        rag._GROUNDING_INDEX, rag._RAG_INDEX = saved


# --------------------------------------------------------------------------
# The sweep
# --------------------------------------------------------------------------


async def run_sweep(
    *,
    models: Sequence[str],
    formats: Sequence[str] | None = None,
    limit: int | None = None,
    runs: int = 1,
    k: int = 5,
    results_path: str | Path | None = None,
    corpus_path: str | Path | None = None,
    catalog: ModelCatalog | None = None,
    build_model_fn: Callable[[str], object] | None = None,
    retrieve_fn: Callable[[str, int], Awaitable[list[dict]]] | None = None,
    embed_fn: Callable[[str], Awaitable[list[float]]] | None = None,
    cite_fn: Callable[[str, object, str, Sequence[dict]], Awaitable[str | None]] | None = None,
    os_client_factory: Callable[[], object] | None = None,
) -> list[dict]:
    """Execute the N-format x M-model corpus-fitness sweep.

    For each ``format_id`` (N axis) the sweep renders the vendored corpus into
    that format's grounding-doc shape, stands up a per-format temp index and
    ingests the (embedded) docs, then — per gold ``query`` — retrieves over the
    temp index (deterministic; shared across models/runs) and, per ``model``
    (M axis) x ``run_index``, asks the model to cite the best dashboard uuid and
    scores the cell judge-free. One ``format_id`` / ``model`` -tagged record is
    produced per **(format x query x run x model)** cell.

    Parameters
    ----------
    models
        Model catalog ids to sweep (the M axis).
    formats
        Format ids (default: all :func:`list_formats`) — the N axis.
    limit
        Optional cap on the number of gold queries (a subset for a quick sweep).
    runs
        Repeat each model's citation call ``runs`` times (averages sampling
        variance; retrieval is deterministic so it is computed once per
        format x query and reused across runs/models).
    k
        Retrieval depth passed to ``retrieve_fn`` (default 5).
    results_path
        When set, each cell record is appended as a JSON line here (the durable
        ``corpus_fitness.jsonl`` sink). ``None`` returns records only (the
        hermetic test path — never writes the real results file).
    corpus_path
        Override the vendored corpus path (defaults to the renderer's vendored
        corpus); mainly for tests.
    catalog, build_model_fn, retrieve_fn, embed_fn, cite_fn, os_client_factory
        Injectable seams (see the module docstring). All default to the real
        rag / factory paths; the wiring test injects fakes.

    Returns
    -------
    list[dict]
        Every cell record, in ``(format, query, run, model)`` emission order.
    """
    formats = list(formats) if formats is not None else list_formats()
    embed_fn = embed_fn or rag.get_embedding
    retrieve_fn = retrieve_fn or rag.search_grounding_dashboards
    cite_fn = cite_fn or _cite_best_uuid
    os_client_factory = os_client_factory or _default_os_client_factory
    if build_model_fn is None:
        _catalog = catalog or ModelCatalog()

        def build_model_fn(model_id: str):  # noqa: ANN001
            return build_chat_model(_catalog.get(model_id))

    records: list[CorpusFitnessRecord] = load_corpus_fitness()
    if limit is not None:
        records = records[:limit]

    entries, viz_by_uuid = parse_corpus(corpus_path)

    run_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    # Build each model ONCE (M-axis lifecycle). A build failure is not fatal:
    # every cell for that model degrades to cited_uuid=None + error.
    chat_models: dict[str, object] = {}
    model_build_errors: dict[str, str] = {}
    for model_id in models:
        try:
            chat_models[model_id] = build_model_fn(model_id)
        except Exception as exc:  # noqa: BLE001 — degrade, do not abort the sweep
            chat_models[model_id] = None
            model_build_errors[model_id] = f"build_chat_model failed: {exc}"[:200]

    out: list[dict] = []
    sink = None
    if results_path is not None:
        results_path = Path(results_path)
        results_path.parent.mkdir(parents=True, exist_ok=True)
        sink = results_path.open("a", encoding="utf-8")

    try:
        for format_id in formats:
            spec = load_format(format_id)
            docs = render_corpus_variant(entries, viz_by_uuid, spec)
            temp, saved = await _setup_format_index(
                format_id, docs, embed_fn=embed_fn, os_client_factory=os_client_factory,
            )
            try:
                for rec in records:
                    # Retrieval layer — per (format x query), deterministic, so
                    # computed once and reused across every model + run.
                    results = await retrieve_fn(rec.query, k)
                    retrieved_uuids = [r.get("uuid") for r in results]
                    tier_hit = "1" if results else "none"

                    for run_index in range(runs):
                        for model_id in models:
                            error = model_build_errors.get(model_id)
                            cited_uuid: str | None = None
                            if error is None:
                                try:
                                    cited_uuid = await cite_fn(
                                        model_id,
                                        chat_models.get(model_id),
                                        rec.query,
                                        results,
                                    )
                                except Exception as exc:  # noqa: BLE001
                                    cited_uuid = None
                                    error = f"cite failed: {exc}"[:200]

                            bundle = score_query(
                                rec, retrieved_uuids, tier_hit, cited_uuid,
                            )
                            record = {
                                "schema": SCHEMA,
                                "run_id": run_id,
                                "run_index": run_index,
                                "format_id": format_id,
                                "model": model_id,
                                "query_id": rec.id,
                                "query": rec.query,
                                "gold_uuids": list(rec.gold_uuids),
                                "tier_expected": rec.tier_expected,
                                "retrieved_uuids": list(retrieved_uuids),
                                "cited_uuid": cited_uuid,
                                **bundle,
                            }
                            if error is not None:
                                record["error"] = error
                            out.append(record)
                            if sink is not None:
                                sink.write(json.dumps(record) + "\n")
                                sink.flush()
            finally:
                await _teardown_format_index(
                    temp, saved, os_client_factory=os_client_factory,
                )
    finally:
        if sink is not None:
            sink.close()

    return out


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="corpus_fitness_sweep",
        description=(
            "N-format x M-model corpus-fitness sweep over the grounding index "
            "(P3.1). Appends format_id/model-tagged scored records to "
            "benchmark_results/corpus_fitness.jsonl."
        ),
    )
    parser.add_argument(
        "--models", required=True,
        help="comma-separated model catalog ids (the M axis)",
    )
    parser.add_argument(
        "--formats", default=None,
        help="comma-separated format ids (default: all corpus_fitness formats)",
    )
    parser.add_argument(
        "--limit", type=int, default=None,
        help="cap the number of gold queries (subset for a quick sweep)",
    )
    parser.add_argument(
        "--runs", type=int, default=1,
        help="repeat each model's citation call N times (default 1)",
    )
    parser.add_argument(
        "--k", type=int, default=5, help="retrieval depth (default 5)",
    )
    parser.add_argument(
        "--out", default=None,
        help="override the output jsonl (default benchmark_results/corpus_fitness.jsonl)",
    )
    return parser.parse_args(list(argv))


def _default_results_path() -> Path:
    return (
        Path(__file__).resolve().parent.parent
        / "benchmark_results" / "corpus_fitness.jsonl"
    )


async def main(argv: Sequence[str] | None = None) -> list[dict]:
    logging.basicConfig(level=logging.INFO)
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    formats = (
        [f.strip() for f in args.formats.split(",") if f.strip()]
        if args.formats else None
    )
    out_path = Path(args.out) if args.out else _default_results_path()

    logger.info(
        "corpus-fitness sweep: models=%s formats=%s limit=%s runs=%s -> %s",
        models, formats or "ALL", args.limit, args.runs, out_path,
    )
    records = await run_sweep(
        models=models,
        formats=formats,
        limit=args.limit,
        runs=args.runs,
        k=args.k,
        results_path=out_path,
    )
    logger.info("corpus-fitness sweep complete: %d cell records", len(records))
    print(f"wrote {len(records)} corpus-fitness cell records to {out_path}", flush=True)
    return records


if __name__ == "__main__":
    asyncio.run(main())
