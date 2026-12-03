"""Judge-free UUID qrels scorer for the corpus-fitness gold set (grounding IR).

This module is the **retrieval** metric family for the prop-grounding-0709
M2-I1 "corpus-fitness" iteration. It grades grounding retrieval against the
gold dashboard **UUIDs** carried by each :class:`CorpusFitnessRecord`
(``gold_uuids``, the qrels ground truth) using pure, deterministic
information-retrieval arithmetic — **recall@k / MRR / nDCG@k** — plus an
end-to-end grounding signal, **UUID-citation exact-match** (did the answer
cite a correct dashboard). There is **no LLM-judge** anywhere on the gated
path: every number here is a closed-form function of the gold set and the
retrieved/cited UUIDs, so it is reproducible bit-for-bit across runs and
machines.

Relationship to the routing scorer (``eval/scorer.py`` / ``param_score``)
------------------------------------------------------------------------
This is a **new, distinct metric family** that lives alongside the routing
``param_score`` and is exposed through the **same** eval-store/scorer seam
(``prop-dspy-route-0709/P1`` conventions). It **consumes, never forks** that
seam: it does NOT import, modify, or depend on ``scorer.py`` / ``param_score``
(which is PUBLIC and frozen for M2/M3), ``loader.py``, or any routing artifact.
It is deliberately import-light — **stdlib** ``math`` **+ pydantic only** (no
langchain / opensearch / httpx / rag) — so the pytest gate can import it
without standing up the runtime graph. It reads the fitness record type
(:class:`CorpusFitnessRecord`) from the pydantic-only ``corpus_fitness_loader``.

Ownership of the OQ-007 tier join (03 computes, 05 emits)
---------------------------------------------------------
This scorer **owns the tier join**. Each fitness record carries a
``tier_expected`` label (authored in M2-I1-01); :func:`score_query` **joins on
that label rather than inferring it** and computes ``tier_correct =
(tier_hit == tier_expected)`` as a deterministic string comparison — no runtime
heuristic. M2-I1-05 only *emits* the resulting
``tier_hit`` / ``tier_expected`` / ``tier_correct`` triple into the telemetry
schema; the computation lives **here**.

Public API
----------
``recall_at_k(gold, retrieved, k) -> float``
``mrr(gold, retrieved) -> float``
``ndcg_at_k(gold, retrieved, k) -> float``
``citation_exact_match(gold, cited) -> float``
``tier_correct(tier_hit, tier_expected) -> bool``
``score_query(record, retrieved_uuids, tier_hit, cited_uuid=None, ks=(1,3,5)) -> dict``

Normalization
-------------
Every UUID comparison is **case-insensitive**: gold and retrieved/cited UUIDs
are ``str.strip().lower()``-normalized before comparison (the corpus stores
lowercase, but a retriever/citation may echo a differently-cased id). Retrieved
lists are de-duplicated preserving first-seen order (a ranked result list is a
list of *distinct* documents; this prevents a repeated id from inflating DCG).

Empty-gold ("should-miss") semantics
------------------------------------
A record with ``tier_expected == "none"`` carries an **empty** ``gold_uuids``
(``[]``) — the deliberate "no good dashboard" case. There is nothing to find,
so the IR metrics are **vacuously perfect** and the citation metric flips to
reward *not* grounding:

* ``recall_at_k`` / ``mrr`` / ``ndcg_at_k`` over an empty gold set => ``1.0``
  (nothing to retrieve, so retrieval cannot fail).
* ``citation_exact_match`` over an empty gold set => ``1.0`` iff ``cited`` is
  ``None`` / ``""`` (correctly declined to ground), else ``0.0`` (citing a
  dashboard when none is correct is a false grounding).

For a **non-empty** gold set, ``citation_exact_match`` is ``1.0`` iff ``cited``
is a gold UUID, else ``0.0`` (``None`` / ``""`` => ``0.0`` — failed to ground).

Worked examples
---------------
>>> recall_at_k({"a"}, ["a", "b"], 1)
1.0
>>> recall_at_k({"a", "b"}, ["a", "x", "y"], 3)
0.5
>>> mrr({"b"}, ["a", "b", "c"])
0.5
>>> ndcg_at_k({"a"}, ["a", "b"], 2)  # gold at rank 1 => perfect
1.0
>>> citation_exact_match({"a"}, "A")  # case-insensitive
1.0
>>> citation_exact_match(set(), None)  # empty gold, declined => correct
1.0
>>> tier_correct("1", "1")
True
>>> tier_correct(None, "none")  # missing tier_hit == the "none" tier
True
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Iterable, Sequence

if TYPE_CHECKING:  # import-light: only needed for the type annotation
    from project.ai.tests.eval.corpus_fitness_loader import CorpusFitnessRecord

__all__ = [
    "recall_at_k",
    "mrr",
    "ndcg_at_k",
    "citation_exact_match",
    "tier_correct",
    "score_query",
]


# --------------------------------------------------------------------------
# Normalization helpers (case-insensitive UUID comparison)
# --------------------------------------------------------------------------


def _norm(uuid: str) -> str:
    """Case/whitespace-normalize a single UUID for comparison."""
    return str(uuid).strip().lower()


def _norm_gold(gold: Iterable[str]) -> set[str]:
    """Normalize the gold set (case-insensitive membership)."""
    return {_norm(g) for g in gold}


def _norm_dedup(retrieved: Iterable[str]) -> list[str]:
    """Normalize + de-duplicate a ranked list, preserving first-seen order.

    A ranked retrieval result is a list of *distinct* documents; de-duplicating
    keeps a repeated id from double-counting in DCG or shifting rank cutoffs.
    """
    seen: set[str] = set()
    out: list[str] = []
    for r in retrieved:
        n = _norm(r)
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


# --------------------------------------------------------------------------
# IR metrics over gold dashboard UUIDs (deterministic, judge-free)
# --------------------------------------------------------------------------


def recall_at_k(gold: Iterable[str], retrieved: Sequence[str], k: int) -> float:
    """Fraction of gold UUIDs present in the top-``k`` retrieved: |gold ∩ top-k| / |gold|.

    Case-insensitive. Empty gold => ``1.0`` (vacuous "should-miss"; see the
    module docstring). ``k <= 0`` over non-empty gold => ``0.0`` (empty window).
    """
    gold_norm = _norm_gold(gold)
    if not gold_norm:
        return 1.0
    if k <= 0:
        return 0.0
    top = _norm_dedup(retrieved)[:k]
    hits = len(gold_norm & set(top))
    return hits / len(gold_norm)


def mrr(gold: Iterable[str], retrieved: Sequence[str]) -> float:
    """Reciprocal rank of the first gold UUID in ``retrieved`` (``0.0`` if none).

    Case-insensitive. Empty gold => ``1.0`` (vacuous). The full ranked list is
    scanned (no cutoff); the first gold hit at 1-based rank ``r`` scores
    ``1/r``.
    """
    gold_norm = _norm_gold(gold)
    if not gold_norm:
        return 1.0
    for rank, u in enumerate(_norm_dedup(retrieved), start=1):
        if u in gold_norm:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(gold: Iterable[str], retrieved: Sequence[str], k: int) -> float:
    """Binary-relevance nDCG@``k`` — ``DCG@k / IDCG@k`` over gold hits.

    ``DCG@k = Σ rel_i / log2(i + 2)`` for ``i`` in ``0..k-1`` where ``rel_i`` is
    ``1`` iff the ``i``-th retrieved UUID is gold. ``IDCG@k`` is the DCG of the
    ideal ranking (all ``min(|gold|, k)`` gold hits first). Case-insensitive.
    Empty gold => ``1.0`` (vacuous). ``k <= 0`` over non-empty gold => ``0.0``.
    """
    gold_norm = _norm_gold(gold)
    if not gold_norm:
        return 1.0
    if k <= 0:
        return 0.0
    top = _norm_dedup(retrieved)[:k]
    dcg = 0.0
    for i, u in enumerate(top):
        if u in gold_norm:
            dcg += 1.0 / math.log2(i + 2)
    ideal_hits = min(len(gold_norm), k)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_hits))
    return dcg / idcg if idcg > 0 else 0.0


def citation_exact_match(gold: Iterable[str], cited: str | None) -> float:
    """End-to-end grounding: ``1.0`` iff ``cited`` is a gold UUID, else ``0.0``.

    Case-insensitive. ``cited`` of ``None`` / ``""`` (or whitespace-only) means
    "did not ground". For a **non-empty** gold set that is a miss (``0.0``). For
    an **empty** gold set (``tier_expected == "none"``) the correct behavior is
    to decline, so declining scores ``1.0`` and citing any dashboard scores
    ``0.0``.
    """
    gold_norm = _norm_gold(gold)
    cited_norm = _norm(cited) if cited is not None else ""
    if not gold_norm:
        # Empty gold ("should-miss"): correct iff nothing was cited.
        return 1.0 if cited_norm == "" else 0.0
    if cited_norm == "":
        return 0.0
    return 1.0 if cited_norm in gold_norm else 0.0


# --------------------------------------------------------------------------
# OQ-007 tier join (this module computes it; M2-I1-05 emits it)
# --------------------------------------------------------------------------


def tier_correct(tier_hit: str | None, tier_expected: str) -> bool:
    """Deterministic ``tier_hit == tier_expected`` comparison (no heuristic).

    Both are the string enum ``"1" | "2" | "none"``. A ``None`` ``tier_hit``
    (nothing answered) is coerced to ``"none"`` before comparison, so a query
    whose ``tier_expected`` is ``"none"`` scores correct exactly when nothing
    tiered answered.
    """
    hit = "none" if tier_hit is None else tier_hit
    return hit == tier_expected


# --------------------------------------------------------------------------
# Top-level per-query bundle (joins tier_expected from the record)
# --------------------------------------------------------------------------


def score_query(
    record: "CorpusFitnessRecord",
    retrieved_uuids: Sequence[str],
    tier_hit: str | None,
    cited_uuid: str | None = None,
    ks: Sequence[int] = (1, 3, 5),
) -> dict:
    """Score one grounding query, returning the corpus-fitness metric bundle.

    This is the OQ-007 join point: ``record.tier_expected`` (the eval-corpus
    label authored in M2-I1-01) is read straight off the record and joined
    against the observed ``tier_hit`` to compute ``tier_correct`` — **no runtime
    inference**. M2-I1-05 *emits* the ``tier_hit`` / ``tier_expected`` /
    ``tier_correct`` triple; it does not recompute it.

    Parameters
    ----------
    record
        The :class:`CorpusFitnessRecord` under test; supplies ``gold_uuids``
        (the qrels ground truth) and ``tier_expected`` (the join label).
    retrieved_uuids
        The retrieved dashboard UUIDs in rank order (the ``uuid`` field of
        ``rag.search_grounding_dashboards``'s result list).
    tier_hit
        Which tier answered (``"1" | "2" | "none"`` or ``None``) — the signal
        M1-I2-05's grounding tools emit.
    cited_uuid
        The dashboard UUID the answer actually cited, or ``None`` if it did not
        ground.
    ks
        Recall cutoffs to compute (default ``(1, 3, 5)``); nDCG is reported at
        the deepest cutoff (``max(ks)``).

    Returns
    -------
    dict
        With the default ``ks`` the 9-key bundle::

            {"recall@1", "recall@3", "recall@5", "mrr", "ndcg@5",
             "citation_exact_match", "tier_hit", "tier_expected",
             "tier_correct"}

        (``recall@{k}`` keys track ``ks``; ``ndcg@{max(ks)}`` tracks its
        deepest cutoff.)
    """
    gold = record.gold_uuids  # already lowercase-normalized by the loader
    retrieved = list(retrieved_uuids)
    ndcg_k = max(ks)

    bundle: dict = {}
    for k in ks:
        bundle[f"recall@{k}"] = recall_at_k(gold, retrieved, k)
    bundle["mrr"] = mrr(gold, retrieved)
    bundle[f"ndcg@{ndcg_k}"] = ndcg_at_k(gold, retrieved, ndcg_k)
    bundle["citation_exact_match"] = citation_exact_match(gold, cited_uuid)
    # OQ-007 tier join: read the expected tier off the record and compare.
    bundle["tier_hit"] = "none" if tier_hit is None else tier_hit
    bundle["tier_expected"] = record.tier_expected
    bundle["tier_correct"] = tier_correct(tier_hit, record.tier_expected)
    return bundle
