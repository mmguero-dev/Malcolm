# Routing eval corpus

Versioned, file-backed evaluation corpus for tool-routing accuracy, plus an
import-light loader (`loader.py`). Owned by **prop-dspy-route-0709 / M1-I1**;
this file (M1-I1-01) establishes the data contract the rest of the iteration
fills in.

- **Corpus version:** `1.0.0` (see `CORPUS_VERSION` in `loader.py` — the single
  source of truth; this doc mirrors it).

## Why this exists

The tool-routing benchmark and the DSPy optimizer both need a genuinely
loadable/queryable, versioned dataset of `(query → expected routing)` records.
This promotes the previously-inline `BENCHMARK_QUERIES` literal in
`benchmark_models.py` into a file-backed dataset that both the CLI and the
pytest harness import through one loader.

## On-disk layout

```
eval/
  loader.py          # schema + load_corpus() query API (import-light)
  README.md          # this file
  corpus/
    seed.jsonl       # the frozen 14-query benchmark seed (this issue)
    core.jsonl       # ≥200 stratified routing queries      (M1-I1-03, later)
    adversarial.jsonl# adversarial / unknown stratum          (M1-I1-04, later)
```

One **JSONL shard per stratum group**. The loader globs `corpus/*.jsonl`, so
new shards appear automatically with no code change — this is what lets the
core (03) and adversarial (04) shards land in parallel without file
collisions. Do **not** switch to a single-file-append layout.

`split` is a **per-record field**, never encoded in a filename. Blank lines and
`#`-prefixed comment lines in a shard are ignored.

## Record schema (`CorpusRecord`, pydantic v2)

| field             | type                     | notes |
|-------------------|--------------------------|-------|
| `id`              | `str`                    | Stable slug, `make_record_id(query)` (uuid5, deterministic). |
| `query`           | `str`                    | The natural-language user query under test. |
| `surface`         | `str`                    | UI surface: `arkime` \| `opensearch_dashboards` \| `netbox` \| `strelka` \| `""` (no surface). |
| `category`        | `str`                    | Free-text intent label (not an enum), e.g. `"IP+protocol on surface"`. |
| `expected_tool`   | `str`                    | Ground-truth routing shortcut, colon form — one of the catalogue below. |
| `expected_params` | `dict`                   | Ground-truth param dict. `{}` = no param ground-truth yet. |
| `stratum`         | `str`                    | Sampling stratum: `seed` \| `core` \| `adversarial`. |
| `split`           | `train` \| `dev` \| `test` | Train/dev/test assignment (enforced). |
| `seq`             | `int \| None`            | Optional intra-stratum ordering key (the seed uses `0..13`). |
| `notes`           | `str`                    | Optional free-text annotation. |

Unknown fields are rejected (`extra="forbid"`).

### `expected_tool` catalogue (ADR-007 routing shortcuts, colon form)

Source of truth: the translator registry `TRANSLATORS` in
`project/ai/config/tools/translators.py` (underscore keys) paired with the
colon-form shortcut names in `config/tools/manifest.yml`. `KNOWN_TOOLS` in
`loader.py` mirrors:

```
arkime:open
opensearch_dashboards:open
opensearch_dashboards:filter
netbox:search
strelka:open
arkime:export      # DESTRUCTIVE — a real shortcut, excluded from the seed
unknown
```

Values outside this set are **accepted with a logged warning** (not a hard
reject), so a future catalogue addition doesn't break loading already-shipped
corpora. Author-time typos still surface in the warning.

### `stratum` vocabulary

- `seed` — the frozen 14-query benchmark (this issue). Its tuple shape, order,
  and shipped record schema are **FROZEN for cross-baseline comparability**
  (ADR-008); `benchmark_models.py` derives `BENCHMARK_QUERIES` from this shard.
- `core` — the ≥200-record stratified routing corpus (M1-I1-03).
- `adversarial` — adversarial / prompt-injection / unknown-intent queries
  (M1-I1-04).

### `split` semantics

`train | dev | test`. Standard ML split roles: fit/optimize on `train`, tune on
`dev`, report held-out on `test`. **All seed records are provisionally
`split="train"`** — final split balancing across strata is owned by **M1-I1-03**.

## Loader API

```python
from project.ai.tests.eval.loader import load_corpus, CorpusRecord, CORPUS_VERSION

recs = load_corpus()                              # all records
seed = load_corpus(stratum="seed")                # frozen 14, ordered by seq 0..13
arki = load_corpus(surface="arkime")              # by surface
nb   = load_corpus(expected_tool="netbox:search") # by expected tool
test = load_corpus(split="test")                  # by split
```

`load_corpus(*, split=None, stratum=None, surface=None, category=None,
expected_tool=None, corpus_dir=None)` — all filters are keyword-only, AND-combined,
`None` = no filter. Returns `list[CorpusRecord]` ordered **seed-first** (by `seq`),
then other strata alphabetically (by `seq`, then file line order).

The loader imports **only stdlib + pydantic v2** — no LangGraph / Flask /
`project.ai.agent.*` — so the pytest harness (M1-I1-06) and DSPy code can import
it without standing up the graph.

## Provenance & versioning

- **1.0.0** (M1-I1-01) — initial schema + 14-query seed promoted verbatim from
  `benchmark_models.py`'s inline `BENCHMARK_QUERIES` literal. Seed
  `expected_params` are all `{}`; **param ground-truth is backfilled by
  M1-I1-03**. Provisional `split="train"` for all seed records.

Bump `CORPUS_VERSION` (in `loader.py`) with the usual semver discipline:
MINOR for an additive optional field, MAJOR for a required-field shape change or
a filter-semantics change, PATCH for data-only fixes.
