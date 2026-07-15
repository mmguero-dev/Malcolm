"""Import-light corpus schema + JSONL loader for the routing eval corpus.

This module is the foundational data contract for the prop-dspy-route-0709
M1 "measure" iteration. It defines the versioned :class:`CorpusRecord`
schema and a filterable :func:`load_corpus` query API over the on-disk
JSONL shards under ``corpus/*.jsonl``.

Design constraints (M1-I1-01 resolved decisions)
------------------------------------------------
* **Import-light.** Only stdlib + pydantic v2 (already a production dep).
  This module must NOT import ``langgraph``, ``flask``, ``project.ai.agent.*``,
  or anything that pulls the heavy runtime graph, so the pytest harness
  (M1-I1-06) and DSPy code can import it without standing up the graph.
* **Sharded layout.** Corpus data lives in per-stratum JSONL shards
  (``corpus/seed.jsonl``, later ``corpus/core.jsonl`` from M1-I1-03 and
  ``corpus/adversarial.jsonl`` from M1-I1-04). The loader globs
  ``corpus/*.jsonl`` so new shards appear automatically with no code change
  — this is what lets 03 and 04 land in parallel without file collisions.
* **``split`` is a per-record field**, never encoded in a filename.
"""

from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

__all__ = [
    "CORPUS_VERSION",
    "CORPUS_DIR",
    "KNOWN_TOOLS",
    "CorpusRecord",
    "load_corpus",
    "make_record_id",
]

LOG = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Versioning + on-disk layout
# --------------------------------------------------------------------------

#: Semver of the corpus *schema + data contract*. Bump MINOR when the schema
#: gains an optional field, MAJOR when a required field changes shape or a
#: filter's semantics change, PATCH for data-only fixes that don't touch the
#: schema. Downstream (benchmark CLI, DSPy, pytest gate) may pin against this.
CORPUS_VERSION = "1.0.0"

#: Directory holding the JSONL shards, resolved relative to this file so it
#: works regardless of CWD (``.../project/ai/tests/eval/corpus``).
CORPUS_DIR = Path(__file__).resolve().parent / "corpus"

# --------------------------------------------------------------------------
# Routing-shortcut catalogue (the ``expected_tool`` vocabulary)
# --------------------------------------------------------------------------

# Source of truth: the translator registry ``TRANSLATORS`` in
# ``project.ai.config.tools.translators`` (underscore keys) paired with the
# colon-form shortcut names keyed in ``config/tools/manifest.yml``. The
# underscore->colon map is NOT a mechanical transform (``dashboard_open`` ->
# ``opensearch_dashboards:open``), so the colon catalogue is mirrored here as
# a constant rather than derived live — that also keeps this module
# import-light (no manifest/translator import at load time).
#
#   arkime_open      -> arkime:open
#   dashboard_open   -> opensearch_dashboards:open
#   dashboard_filter -> opensearch_dashboards:filter
#   netbox_search    -> netbox:search
#   strelka_open     -> strelka:open
#   arkime_export    -> arkime:export   (DESTRUCTIVE — a real shortcut, but
#                                        intentionally excluded from the seed)
#
#: The known-good ``expected_tool`` values. Membership is validated with a
#: WARNING (not a hard reject) so a future shortcut added to the catalogue
#: doesn't break the loader on already-shipped corpora.
KNOWN_TOOLS: frozenset[str] = frozenset(
    {
        "arkime:open",
        "opensearch_dashboards:open",
        "opensearch_dashboards:filter",
        "netbox:search",
        "strelka:open",
        "arkime:export",
        "unknown",
    }
)

# --------------------------------------------------------------------------
# Deterministic record id
# --------------------------------------------------------------------------

# Fixed namespace so ``make_record_id`` is stable across runs and machines —
# re-generating a shard must not churn ids. Derived deterministically itself.
_ID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "eval.corpus.routing.malcolm.ai")


def make_record_id(query: str) -> str:
    """Deterministic short id for a corpus record, derived from ``query``.

    Stable across runs/machines (uuid5 over a fixed namespace), so downstream
    shard authors (M1-I1-03/04) get the same id for the same query text and
    re-generation never churns ids. Returns a 12-hex-char slug.
    """
    return uuid.uuid5(_ID_NAMESPACE, query).hex[:12]


# --------------------------------------------------------------------------
# Record schema
# --------------------------------------------------------------------------


class CorpusRecord(BaseModel):
    """One versioned evaluation-corpus record.

    Fields
    ------
    id
        Stable slug (see :func:`make_record_id`).
    query
        The natural-language user query under test.
    surface
        The UI surface the query was issued from (``arkime``,
        ``opensearch_dashboards``, ``netbox``, ``strelka``, or ``""`` for
        "no surface context").
    category
        Free-text human label describing the query's intent shape (e.g.
        ``"IP+protocol on surface"``). Not an enum.
    expected_tool
        Ground-truth routing shortcut in colon form — one of
        :data:`KNOWN_TOOLS`. Unknown values are accepted with a warning.
    expected_params
        Ground-truth param dict (not just labels). ``{}`` means "no param
        ground-truth yet" — the seed backfills these in M1-I1-03.
    stratum
        Sampling stratum this record belongs to (``seed`` for the frozen
        14-query benchmark; ``core`` / ``adversarial`` for later shards).
    split
        Train/dev/test assignment. One of ``train|dev|test``.
    seq
        Optional intra-stratum ordering key. Preserved by the loader so the
        seed's frozen order (0..13) is reconstructible.
    notes
        Optional free-text annotation.
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    query: str
    surface: str = ""
    category: str = ""
    expected_tool: str
    expected_params: dict = Field(default_factory=dict)
    stratum: str
    split: Literal["train", "dev", "test"] = "train"
    seq: int | None = None
    notes: str = ""

    @field_validator("expected_tool")
    @classmethod
    def _warn_unknown_tool(cls, v: str) -> str:
        # Soft validation: don't hard-reject so a future catalogue addition
        # doesn't break loading, but surface it so typos are caught in review.
        if v not in KNOWN_TOOLS:
            LOG.warning(
                "expected_tool=%r is not in the known routing-shortcut "
                "catalogue %s (accepted anyway)",
                v,
                sorted(KNOWN_TOOLS),
            )
        return v


# --------------------------------------------------------------------------
# Loader / query API
# --------------------------------------------------------------------------


def _stratum_rank(stratum: str) -> int:
    """Seed always sorts first; every other stratum after, alphabetically."""
    return 0 if stratum == "seed" else 1


def _read_shard(path: Path) -> list[CorpusRecord]:
    """Parse + validate one JSONL shard, preserving file line order."""
    records: list[CorpusRecord] = []
    with path.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue  # allow blank lines / ``#`` comment lines in shards
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{path.name}:{lineno}: invalid JSON ({exc})"
                ) from exc
            records.append(CorpusRecord.model_validate(obj))
    return records


def load_corpus(
    *,
    split: str | None = None,
    stratum: str | None = None,
    surface: str | None = None,
    category: str | None = None,
    expected_tool: str | None = None,
    corpus_dir: Path | None = None,
) -> list[CorpusRecord]:
    """Load and filter the eval corpus from ``corpus/*.jsonl``.

    All filters are keyword-only and combine with AND semantics; ``None``
    means "no filter on this field". Returns records in a deterministic
    order: the ``seed`` stratum first (ordered by ``seq``, i.e. the frozen
    0..13 benchmark order), then every other stratum alphabetically, ordered
    by ``seq`` and then original file line order.

    Parameters
    ----------
    split, stratum, surface, category, expected_tool
        Exact-match filters on the corresponding record field.
    corpus_dir
        Override the shard directory (defaults to :data:`CORPUS_DIR`); mainly
        for tests.
    """
    base = corpus_dir if corpus_dir is not None else CORPUS_DIR

    records: list[CorpusRecord] = []
    if base.is_dir():
        for shard in sorted(base.glob("*.jsonl")):
            records.extend(_read_shard(shard))

    # Stable sort: Python's sort is stable, so file read order (seed shard
    # first by sorted-glob is NOT guaranteed alphabetically, so we key on the
    # stratum rank explicitly) is preserved as the final tiebreak.
    records.sort(
        key=lambda r: (
            _stratum_rank(r.stratum),
            r.stratum,
            r.seq if r.seq is not None else 1_000_000,
        )
    )

    def _keep(r: CorpusRecord) -> bool:
        if split is not None and r.split != split:
            return False
        if stratum is not None and r.stratum != stratum:
            return False
        if surface is not None and r.surface != surface:
            return False
        if category is not None and r.category != category:
            return False
        if expected_tool is not None and r.expected_tool != expected_tool:
            return False
        return True

    return [r for r in records if _keep(r)]
