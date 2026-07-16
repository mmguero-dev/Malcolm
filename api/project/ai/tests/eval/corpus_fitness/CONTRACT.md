# Corpus-Fitness Gold-Set Contract

**Status:** Contract + data (the gold `*.jsonl` shards live beside this file).
**Owner issue:** `prop-grounding-0709` / M2-I1-01 — implements proposal **P3.1**
(corpus half).
**Consumed by:** M2-I1-02 (format-variant renderer), M2-I1-03 (judge-free UUID
qrels scorer + tier join), M2-I1-04 (N×M format sweep), M2-I1-05 (tier signal),
M3-I1-01 (telemetry mapping references the `tier_expected` enum).
**Governs:** everything under `api/project/ai/tests/eval/corpus_fitness/`.

This is the **load-bearing ground truth** the whole M2-I1 corpus-fitness
iteration scores retrieval against: grounding queries labeled with the gold
dashboard **UUID(s)** that answer them, forming the qrels. It is a **separate
corpus** from the prop-dspy-route-0709 routing corpus at
`api/project/ai/tests/eval/corpus/*.jsonl` — **two corpora, one harness**. This
one **consumes, never forks** the routing-corpus conventions: same
versioned-record + sharded-JSONL-glob + deterministic-sort idiom, its own record
class (`CorpusFitnessRecord`) and loader (`corpus_fitness_loader.load_corpus_fitness`),
a physically distinct directory.

---

## 1. On-disk layout

| Path | Role |
| --- | --- |
| `corpus_fitness/gold.jsonl` | The gold shard(s). The loader globs `corpus_fitness/*.jsonl`, so additional shards can be dropped in with no code change. |
| `corpus_fitness/CONTRACT.md` | This file. |
| `../corpus_fitness_loader.py` | Import-light schema (`CorpusFitnessRecord`) + filterable loader (`load_corpus_fitness`). Sibling of the routing `eval/loader.py`; does **not** import it. |
| `../test_corpus_fitness.py` | The integrity gate (schema, determinism, **reconciliation**, tier-label coverage, id stability). |

Each JSONL line is one record; `#` comment lines and blank lines are ignored by
the loader.

---

## 2. Record schema (`CorpusFitnessRecord`)

Pydantic v2 `BaseModel`, `ConfigDict(extra="forbid")`. Import-light: **stdlib +
pydantic only** — the loader never imports langgraph/flask/opensearch/httpx/agent.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | `str` | Deterministic slug: `make_record_id(query)` = `uuid5("eval.corpus.fitness.malcolm.ai", query).hex[:12]`. A **fresh** namespace, distinct from the routing corpus, so the two never collide. |
| `query` | `str` | The natural-language grounding query. |
| `gold_uuids` | `list[str]` | One or more gold dashboard UUIDs (lowercase 8-4-4-4-12 hex, 36 chars) that answer the query. **Empty `[]` iff `tier_expected == "none"`.** |
| `tier_expected` | `Literal["1","2","none"]` | The retrieval tier the gold is expected to be reachable from — the OQ-007 join label (see §3). |
| `category` | `str = ""` | Free-text capability/shape label (`overview`, `protocol`, `ics`, `security`, `files`, `panel`, `miss`). Not an enum. |
| `stratum` | `str = "fitness"` | Sampling stratum. |
| `split` | `Literal["train","dev","test"] = "test"` | The fitness set is a held-out eval gold set → default `test`. |
| `seq` | `int \| None = None` | Optional intra-stratum ordering key; preserved by the loader. |
| `notes` | `str = ""` | Optional annotation. |

`CORPUS_FITNESS_VERSION = "1.0.0"` versions the schema + data contract (bump
MINOR for an added optional field, MAJOR for a required-field/filter change,
PATCH for data-only fixes).

The loader `load_corpus_fitness(*, split=None, stratum=None, tier_expected=None,
corpus_dir=None)` mirrors the routing `load_corpus`: keyword-only AND-combined
exact-match filters, globs `corpus_fitness/*.jsonl`, returns a deterministic
order sorted by `(stratum, seq, id)`.

---

## 3. `tier_expected` — the enum (write it down; downstream joins on it)

The allowed values are **exactly**:

| Value | Meaning |
| --- | --- |
| `"1"` | Gold reachable from **Tier-1** (the always-loaded dashboard nav — the query names the dashboard concept clearly). |
| `"2"` | Gold reachable **only via Tier-2** (a specific panel / visualization inside a dashboard — the query names a panel-level detail). |
| `"none"` | **No good dashboard** answers the query (the deliberate missed case). Carries an **empty** `gold_uuids: []`. |

These string values match the `tier_hit` values M1-I2-05's tools emit and are
the label M2-I1-05's tier-attribution signal and M3-I1-01's telemetry mapping
join on (OQ-007, resolved). The enum is mirrored in
`corpus_fitness_loader.TIER_EXPECTED_VALUES`.

**Invariant (enforced in the schema *and* the test):** `tier_expected == "none"`
**iff** `gold_uuids == []`.

---

## 4. Reconciliation rule (the load-bearing guard — fail loudly)

The gold UUID set **derives from the vendored `llm-doc` corpus** (the *content*
source-of-truth at `config/grounding/corpus/dashboards-reference.md`) and is
**cross-checked against `config/dashboards/*.yml`** (the *UUID keyspace*), using
the same **bidirectional** reconciliation the vendoring ships
(`config/grounding/CORPUS_CONTRACT.md` §4).

`test_corpus_fitness.py` asserts, for **every non-empty** `gold_uuid`, that it
resolves on **BOTH** sides:

1. present in the **vendored-corpus** UUID set (parsed via the shipped
   `tools.gen_tier0._parse_entries` — never a re-implemented parser); **AND**
2. present in the **catalog** UUID keyspace
   (`config.dashboards.catalog` / `_discover_dashboards`).

A `gold_uuid` failing either side **fails the test** rather than silently
mis-scoring retrieval. To keep this clean, gold UUIDs are authored **only from
the corpus∩catalog intersection** (~59 UUIDs) — never a corpus-only orphan (the
`corpus_only:` surplus in `config/grounding/corpus/RECONCILE_EXCEPTIONS.yml`,
e.g. the region-map variants and upstream-not-curated ICS dashboards) nor a
catalog-only one. `"none"`-tier records carry `gold_uuids: []`, so there is
nothing to reconcile — the test skips reconciliation for them but still asserts
the `tier_expected == "none"` ⇔ `gold_uuids == []` invariant.

---

## 5. Provenance

- **Content source (gold pool):** the vendored corpus
  `api/project/ai/config/grounding/corpus/dashboards-reference.md`, pinned by
  M1-I1-07 from `mmguero-dev/Malcolm@llm-doc`
  (`c155c6782e792e1ed3b05c78eaecd15678be8744`, SHA-256
  `1dc6843fdca428a65636b0bc26492d2fd8fa3bf26d8177fb3865fb30d59dd33d`; see
  `corpus/VENDOR.md`). 85 dashboard entries.
- **UUID keyspace (cross-check):** `api/project/ai/config/dashboards/*.yml`
  (61 UUIDs at this pin). corpus∩catalog = 59 UUIDs — the pool gold is authored
  from.
- **Authoring:** 24 queries at v1.0.0 — 19 `tier_expected="1"`, 3 `"2"`
  (Modbus register writes, HTTP EXE-hosting sites, PE executable capabilities),
  2 `"none"` (no-dashboard misses). Queries span overview, protocol (DNS, SSL,
  HTTP, SSH, SMB, Kerberos, DHCP, RDP, SMTP, NTLM), security (Suricata, threat
  intel), files, and ICS/IoT (DNP3, BACnet, S7comm, OPC UA, Modbus).
- **Refresh:** when the corpus is re-pinned (M1-I1-07), re-run
  `test_corpus_fitness.py`; any gold UUID that drops out of corpus∩catalog fails
  reconciliation loudly and must be re-authored or the dashboard re-added.

---

## 6. Cross-references

| Issue | Relationship |
| --- | --- |
| `prop-dspy-route-0709/P1` (`eval/loader.py`) | Convention source — **consumed, not forked**. Same record/JSONL idiom, different directory + record class. |
| `config/grounding/CORPUS_CONTRACT.md` §4 | The bidirectional reconciliation definition honored here. |
| M2-I1-02 / M2-I1-03 / M2-I1-04 | Render format variants of, score qrels against, and sweep over this gold set. |
| M2-I1-05 / M3-I1-01 | Join on the `tier_expected` enum defined in §3. |
