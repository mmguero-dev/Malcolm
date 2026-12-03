"""Hermetic corpus-integrity gate for the routing eval corpus (M1-I1-06).

A committed, LLM-free pytest that asserts the corpus produced by M1-I1-03/04
is *well-formed* and satisfies the "loadable / queryable" outcome the M1
"measure" iteration promises: schema-valid records, a floor on total size,
per-target and unknown floors, a bounded stratum-balance ratio, a 40/40/20
train/dev/test split with a genuinely held-out (disjoint, non-leaking) test
split, and a present adversarial-`unknown` stratum.

Why the concrete constants below
--------------------------------
Review ``review-iteration-1-eval-corpus-and-scoring.md`` flagged that "stratum
balance within tolerance" left the tolerance *unquantified* — a committed gate
with a fuzzy tolerance is either subjective or flaky. These module-level
constants pin the balance spec to exact numbers (identical to the guideline in
M1-I1-02) so the gate is objective and the two stay in lockstep.

TDD note (expected RED until R3)
--------------------------------
Only the frozen 14-record ``seed`` shard exists today; the ``core`` (M1-I1-03)
and ``adversarial`` (M1-I1-04) shards land later. Until then the *fill-dependent*
assertions (min-total, per-target floor, unknown floor, balance ratio, split
proportions, adversarial-stratum) FAIL **on purpose**, each with an informative
message naming the shortfall and the issue that fills it. The assertions that
can already hold on the seed (loader importability + schema validity, split-value
validity, catalogue coverage, and split-disjointness of whatever exists) pass
now. Do NOT weaken the fill-dependent assertions to make them green — the
operator re-runs this after R3 and expects it green then.

Hermetic: imports only the import-light loader (stdlib + pydantic), never the
LangGraph / Flask runtime, so it runs anywhere the ``api/`` conftest stub is
active. No live OpenSearch / Ollama.
"""

from __future__ import annotations

from collections import Counter, defaultdict

import pytest

from project.ai.tests.eval.loader import (
    KNOWN_TOOLS,
    CorpusRecord,
    load_corpus,
)

# ---------------------------------------------------------------------------
# BINDING corpus-balance spec (verbatim from the resolved M1-I1 decisions;
# identical numbers to M1-I1-02's labeling guideline — keep in lockstep).
# ---------------------------------------------------------------------------

#: Minimum total records across all shards.
MIN_TOTAL = 200

#: Per safe-routing-target floor (each safe ``expected_tool`` bucket).
MIN_PER_SAFE_TARGET = 25

#: Floor on the ``unknown`` bucket (adversarial + seed unknowns).
MIN_UNKNOWN = 40

#: Max allowed ``max_count / min_count`` across the balance buckets.
MAX_BALANCE_RATIO = 3.0

#: ``stratum == "adversarial"`` floor (every one must be ``unknown``).
MIN_ADVERSARIAL = 40

#: Split-proportion bounds over the whole corpus (nominal 40/40/20).
TRAIN_MIN, TRAIN_MAX = 0.35, 0.45
DEV_MIN, DEV_MAX = 0.35, 0.45
TEST_MIN, TEST_MAX = 0.15, 0.25

#: The enforced ``split`` vocabulary.
VALID_SPLITS = frozenset({"train", "dev", "test"})

#: Safe routing targets = the non-``unknown``, non-``arkime:export`` (destructive)
#: entries of the catalogue. Derived from ``KNOWN_TOOLS`` so a catalogue change
#: flows through automatically. Expected today:
#:   arkime:open, opensearch_dashboards:open, opensearch_dashboards:filter,
#:   netbox:search, strelka:open
SAFE_TARGETS = frozenset(
    t for t in KNOWN_TOOLS if t not in {"unknown", "arkime:export"}
)

#: The buckets the balance ratio is computed over: the 5 safe targets + unknown.
BALANCE_BUCKETS = SAFE_TARGETS | {"unknown"}


# ---------------------------------------------------------------------------
# Fixture: load the whole corpus exactly once.
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def corpus() -> list[CorpusRecord]:
    """The full corpus across all ``corpus/*.jsonl`` shards, loaded once.

    ``load_corpus`` re-validates every record through :class:`CorpusRecord`
    (``extra="forbid"``), so a successful load *is* the schema-validity gate.
    """
    return load_corpus()


def _tool_counts(corpus: list[CorpusRecord]) -> Counter[str]:
    return Counter(r.expected_tool for r in corpus)


# ---------------------------------------------------------------------------
# Loadability + schema validity (passes now on the 14-record seed).
# ---------------------------------------------------------------------------


def test_corpus_loads_and_is_schema_valid(corpus: list[CorpusRecord]) -> None:
    """The "loadable/queryable" outcome: shards parse + validate cleanly.

    A successful ``load_corpus()`` means every JSONL record round-tripped
    through the pydantic model — the schema-validity assertion is implicit in
    the load, so here we assert the load produced concrete records.
    """
    assert corpus, (
        "load_corpus() returned no records; corpus/*.jsonl is empty or missing "
        "(the seed shard alone should yield 14)"
    )
    assert all(isinstance(r, CorpusRecord) for r in corpus), (
        "load_corpus() returned a non-CorpusRecord item"
    )


# ---------------------------------------------------------------------------
# Corpus-size / balance floors (FAIL now — filled by M1-I1-03/04).
# ---------------------------------------------------------------------------


def test_min_total(corpus: list[CorpusRecord]) -> None:
    total = len(corpus)
    assert total >= MIN_TOTAL, (
        f"corpus has {total} records; need >={MIN_TOTAL} "
        f"(core+adversarial shards from M1-I1-03/04 pending — only the "
        f"seed exists so far)"
    )


def test_per_safe_target_floor(corpus: list[CorpusRecord]) -> None:
    counts = _tool_counts(corpus)
    shortfalls = {
        t: counts.get(t, 0)
        for t in sorted(SAFE_TARGETS)
        if counts.get(t, 0) < MIN_PER_SAFE_TARGET
    }
    assert not shortfalls, (
        f"safe routing targets below the per-target floor of "
        f"{MIN_PER_SAFE_TARGET}: {shortfalls} "
        f"(M1-I1-03 fills the core stratified corpus)"
    )


def test_unknown_floor(corpus: list[CorpusRecord]) -> None:
    n = _tool_counts(corpus).get("unknown", 0)
    assert n >= MIN_UNKNOWN, (
        f"unknown bucket has {n} records; need >={MIN_UNKNOWN} "
        f"(seed unknowns + adversarial stratum from M1-I1-04)"
    )


def test_balance_ratio(corpus: list[CorpusRecord]) -> None:
    counts = _tool_counts(corpus)
    bucket_counts = {t: counts.get(t, 0) for t in sorted(BALANCE_BUCKETS)}
    empty = [t for t, c in bucket_counts.items() if c == 0]
    # A zero-count bucket makes max/min undefined (division by zero) and, more
    # importantly, means the stratum simply is not populated yet.
    assert not empty, (
        f"expected_tool buckets with zero records (balance ratio undefined): "
        f"{empty}; counts={bucket_counts} (M1-I1-03/04 populate every bucket)"
    )
    ratio = max(bucket_counts.values()) / min(bucket_counts.values())
    assert ratio <= MAX_BALANCE_RATIO, (
        f"balance ratio max/min = {ratio:.2f} exceeds {MAX_BALANCE_RATIO} "
        f"across buckets {bucket_counts} (rebalance strata in M1-I1-03/04)"
    )


# ---------------------------------------------------------------------------
# Split proportions + held-out integrity.
# ---------------------------------------------------------------------------


def test_split_proportions(corpus: list[CorpusRecord]) -> None:
    """Whole-corpus 40/40/20 within tolerance (FAIL now — all seed is train)."""
    total = len(corpus)
    counts = Counter(r.split for r in corpus)
    props = {s: counts.get(s, 0) / total for s in ("train", "dev", "test")}
    bounds = {
        "train": (TRAIN_MIN, TRAIN_MAX),
        "dev": (DEV_MIN, DEV_MAX),
        "test": (TEST_MIN, TEST_MAX),
    }
    violations = {
        s: (round(props[s], 3), lo, hi)
        for s, (lo, hi) in bounds.items()
        if not (lo <= props[s] <= hi)
    }
    assert not violations, (
        f"split proportions out of bounds {{split: (actual, min, max)}}: "
        f"{violations} (nominal 40/40/20; split balancing owned by M1-I1-03)"
    )


def test_split_disjoint_and_no_query_leakage(corpus: list[CorpusRecord]) -> None:
    """Test split held out: ids disjoint from train+dev, no query in 2 splits.

    Passes now: the seed lives entirely in ``train`` so the test split is
    (trivially) disjoint and no query straddles splits — this validates the
    integrity of *whatever* exists and stays green as R3 fills the splits.
    """
    test_ids = {r.id for r in corpus if r.split == "test"}
    holdout_ids = {r.id for r in corpus if r.split in ("train", "dev")}
    overlap = test_ids & holdout_ids
    assert not overlap, (
        f"test-split record ids also appear in train/dev (not held out): "
        f"{sorted(overlap)}"
    )

    query_splits: dict[str, set[str]] = defaultdict(set)
    for r in corpus:
        query_splits[r.query].add(r.split)
    leaked = {q: sorted(s) for q, s in query_splits.items() if len(s) > 1}
    assert not leaked, (
        f"queries appearing in more than one split (cross-split leakage): "
        f"{leaked}"
    )


# ---------------------------------------------------------------------------
# Adversarial stratum (FAIL now — authored by M1-I1-04).
# ---------------------------------------------------------------------------


def test_adversarial_stratum_present(corpus: list[CorpusRecord]) -> None:
    adv = [r for r in corpus if r.stratum == "adversarial"]
    assert len(adv) >= MIN_ADVERSARIAL, (
        f"adversarial stratum has {len(adv)} records; need >={MIN_ADVERSARIAL} "
        f"(M1-I1-04 authors the adversarial-unknown shard)"
    )
    mislabeled = [r.id for r in adv if r.expected_tool != "unknown"]
    assert not mislabeled, (
        f"adversarial-stratum records must all have expected_tool == 'unknown'; "
        f"offenders: {mislabeled}"
    )


# ---------------------------------------------------------------------------
# Catalogue + split-value validity (passes now on the seed).
# ---------------------------------------------------------------------------


def test_expected_tool_in_catalogue(corpus: list[CorpusRecord]) -> None:
    off_catalogue = sorted(
        {r.expected_tool for r in corpus if r.expected_tool not in KNOWN_TOOLS}
    )
    assert not off_catalogue, (
        f"expected_tool values outside the known catalogue "
        f"{sorted(KNOWN_TOOLS)}: {off_catalogue}"
    )


def test_split_values_valid(corpus: list[CorpusRecord]) -> None:
    bad = sorted({r.split for r in corpus if r.split not in VALID_SPLITS})
    assert not bad, (
        f"records carry a split outside {sorted(VALID_SPLITS)}: {bad}"
    )
