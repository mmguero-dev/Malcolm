"""Import-light schema + JSONL loader for the **corpus-fitness** gold set.

This is the load-bearing ground truth for the prop-grounding-0709 M2-I1
"corpus-fitness" iteration: grounding queries (e.g. *"which dashboard shows
Modbus register writes?"*) each labeled with the gold dashboard **UUID(s)**
that answer them, plus a ``tier_expected`` join label. The qrels scorer
(M2-I1-03) and the format sweep (M2-I1-04) score retrieval against this set.

This module is a **sibling** of the routing eval loader
(``project.ai.tests.eval.loader``). It **consumes, never forks** the P1
routing-corpus conventions: same versioned-record + sharded-JSONL-glob +
deterministic-sort idiom, a **physically distinct** corpus directory
(``corpus_fitness/`` vs the routing ``corpus/``), and its **own** record
class. It does NOT import — and must never depend on — ``loader.py``,
``scorer.py``, or any routing artifact.

Design constraints (mirrored from ``loader.py``, M2-I1-01 resolved decisions)
----------------------------------------------------------------------------
* **Import-light.** Only stdlib + pydantic v2. This module must NOT import
  ``langgraph``, ``flask``, ``opensearch``, ``httpx``, or ``project.ai.agent.*``,
  so the pytest gate (M2-I1) can import it without standing up the graph.
* **Sharded layout.** Gold data lives in per-shard JSONL under
  ``corpus_fitness/*.jsonl`` (``gold.jsonl`` today). The loader globs
  ``corpus_fitness/*.jsonl`` so new shards appear with no code change.
* **``tier_expected`` is the OQ-007 join label** — the eval-corpus label the
  tier-attribution signal (M2-I1-05) joins on and M3-I1-01's telemetry mapping
  references. Its allowed values are **exactly** ``"1" | "2" | "none"`` (see
  :data:`TIER_EXPECTED_VALUES` and ``corpus_fitness/CONTRACT.md``).
"""

from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

__all__ = [
    "CORPUS_FITNESS_VERSION",
    "CORPUS_FITNESS_DIR",
    "TIER_EXPECTED_VALUES",
    "CorpusFitnessRecord",
    "load_corpus_fitness",
    "make_record_id",
]

LOG = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Versioning + on-disk layout
# --------------------------------------------------------------------------

#: Semver of the corpus-fitness *schema + data contract*. Bump MINOR for an
#: added optional field, MAJOR for a required-field/filter-semantics change,
#: PATCH for data-only fixes. Downstream (scorer, sweep) may pin against this.
CORPUS_FITNESS_VERSION = "1.0.0"

#: Directory holding the JSONL shards, resolved relative to this file so it
#: works regardless of CWD (``.../project/ai/tests/eval/corpus_fitness``).
CORPUS_FITNESS_DIR = Path(__file__).resolve().parent / "corpus_fitness"

#: The exact ``tier_expected`` enumeration (Rec 3). Written down here AND in
#: ``corpus_fitness/CONTRACT.md``; M3-I1-01's telemetry mapping references it.
#: ``"1"`` = gold reachable from Tier-1 (dashboard nav); ``"2"`` = only via
#: Tier-2 (a specific panel/visualization); ``"none"`` = no good dashboard
#: (the missed case, carries an empty ``gold_uuids``). Matches the ``tier_hit``
#: string values M1-I2-05's tools emit.
TIER_EXPECTED_VALUES: frozenset[str] = frozenset({"1", "2", "none"})

# --------------------------------------------------------------------------
# Deterministic record id
# --------------------------------------------------------------------------

# Fresh namespace (distinct from the routing loader's
# ``eval.corpus.routing.malcolm.ai``) so the two corpora never collide on id
# and re-generating a shard never churns ids.
_ID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "eval.corpus.fitness.malcolm.ai")


def make_record_id(query: str) -> str:
    """Deterministic short id for a fitness record, derived from ``query``.

    Stable across runs/machines (uuid5 over a fixed namespace), so re-generating
    the shard never churns ids. Returns a 12-hex-char slug. Mirrors
    ``loader.make_record_id`` but over the fitness namespace.
    """
    return uuid.uuid5(_ID_NAMESPACE, query).hex[:12]


# --------------------------------------------------------------------------
# Record schema
# --------------------------------------------------------------------------


class CorpusFitnessRecord(BaseModel):
    """One versioned corpus-fitness gold record (a grounding qrel).

    Fields
    ------
    id
        Stable slug (see :func:`make_record_id`).
    query
        The natural-language grounding query under test.
    gold_uuids
        One or more gold dashboard UUIDs (lowercase 8-4-4-4-12 hex, 36 chars)
        that answer the query. **Empty ``[]`` iff** ``tier_expected == "none"``
        (the "no good dashboard" case). Every non-empty UUID must reconcile on
        BOTH sides (vendored corpus AND catalog keyspace) — enforced by the
        integrity test, not this schema (the schema stays import-light).
    tier_expected
        The retrieval tier the gold is expected to be reachable from — the
        OQ-007 join label. Exactly one of :data:`TIER_EXPECTED_VALUES`.
    category
        Free-text human label describing the capability area / query shape
        (e.g. ``"protocol"``, ``"ics"``, ``"panel"``). Not an enum.
    stratum
        Sampling stratum (``"fitness"`` for this corpus).
    split
        Train/dev/test assignment. One of ``train|dev|test`` (default
        ``test`` — the fitness set is a held-out evaluation gold set).
    seq
        Optional intra-stratum ordering key; preserved by the loader.
    notes
        Optional free-text annotation.
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    query: str
    gold_uuids: list[str]
    tier_expected: Literal["1", "2", "none"]
    category: str = ""
    stratum: str = "fitness"
    split: Literal["train", "dev", "test"] = "test"
    seq: int | None = None
    notes: str = ""

    @field_validator("gold_uuids")
    @classmethod
    def _normalise_uuids(cls, v: list[str]) -> list[str]:
        # Normalise to lowercase so the qrels join is case-insensitive; the
        # 36-char shape is asserted by the integrity test (fail loudly there).
        return [u.lower() for u in v]

    @model_validator(mode="after")
    def _tier_none_iff_empty(self) -> "CorpusFitnessRecord":
        # The load-bearing contract invariant: ``tier_expected == "none"`` iff
        # ``gold_uuids == []``. A "none" record is the deliberate missed case
        # (nothing to reconcile); a tiered record must name at least one gold.
        empty = len(self.gold_uuids) == 0
        none_tier = self.tier_expected == "none"
        if empty != none_tier:
            raise ValueError(
                f"record {self.id!r}: tier_expected=='none' must hold IFF "
                f"gold_uuids==[] (got tier_expected={self.tier_expected!r}, "
                f"gold_uuids={self.gold_uuids!r})"
            )
        return self


# --------------------------------------------------------------------------
# Loader / query API
# --------------------------------------------------------------------------


def _read_shard(path: Path) -> list[CorpusFitnessRecord]:
    """Parse + validate one JSONL shard, preserving file line order."""
    records: list[CorpusFitnessRecord] = []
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
            records.append(CorpusFitnessRecord.model_validate(obj))
    return records


def load_corpus_fitness(
    *,
    split: str | None = None,
    stratum: str | None = None,
    tier_expected: str | None = None,
    corpus_dir: Path | None = None,
) -> list[CorpusFitnessRecord]:
    """Load and filter the corpus-fitness gold set from ``corpus_fitness/*.jsonl``.

    All filters are keyword-only and combine with AND semantics; ``None`` means
    "no filter on this field". Returns records in a deterministic order: by
    ``stratum`` (alphabetical), then ``seq`` (records without a ``seq`` sort
    last), then the record ``id`` as a final stable tiebreak.

    Parameters
    ----------
    split, stratum, tier_expected
        Exact-match filters on the corresponding record field.
    corpus_dir
        Override the shard directory (defaults to :data:`CORPUS_FITNESS_DIR`);
        mainly for tests.
    """
    base = corpus_dir if corpus_dir is not None else CORPUS_FITNESS_DIR

    records: list[CorpusFitnessRecord] = []
    if base.is_dir():
        for shard in sorted(base.glob("*.jsonl")):
            records.extend(_read_shard(shard))

    records.sort(
        key=lambda r: (
            r.stratum,
            r.seq if r.seq is not None else 1_000_000,
            r.id,
        )
    )

    def _keep(r: CorpusFitnessRecord) -> bool:
        if split is not None and r.split != split:
            return False
        if stratum is not None and r.stratum != stratum:
            return False
        if tier_expected is not None and r.tier_expected != tier_expected:
            return False
        return True

    return [r for r in records if _keep(r)]
