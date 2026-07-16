# Tier-Attribution Telemetry Contract (offline ↔ runtime mirror)

**Status:** Contract + emitter. The emitter lives at
`../corpus_fitness_tier_emit.py`; its test at `../test_corpus_fitness_tier_emit.py`.
**Owner issue:** `prop-grounding-0709` / M2-I1-05 — implements the
tier-attribution half of proposal **P3.3**.
**Mirrored by:** `M3-I1-01` (the runtime `malcolm_ai_telemetry-*` mapping).
**Resolves:** OQ-007 (shared `tier_expected` definition, 2026-07-13, rcooley).

This is the written-down **OQ-007 shared-definition guarantee**: the
tier-attribution signal has **one definition**, carried identically by the
offline corpus-fitness eval (this module) and M3's runtime telemetry, so an
offline row and a runtime row are **apples-to-apples**.

---

## 1. The shared tier triple (identical names / types / allowed values)

| Field | Type (OpenSearch) | Allowed values | Meaning |
| --- | --- | --- | --- |
| `tier_hit` | `keyword` | `"1"` \| `"2"` \| `"none"` | Which tier answered. `"none"` = the gold UUID was not reachable (missed). |
| `tier_expected` | `keyword` | `"1"` \| `"2"` \| `"none"` | The **eval-corpus join label** authored in `M2-I1-01` (`CorpusFitnessRecord.tier_expected`). **Joined on — never inferred by a runtime heuristic.** |
| `tier_correct` | `boolean` | `true` \| `false` | Deterministic `tier_hit == tier_expected`. |

The enum is exactly `corpus_fitness_loader.TIER_EXPECTED_VALUES`
(`{"1","2","none"}`) and matches the `tier_hit` values M1-I2-05's grounding
tools emit. `"none"`-tier queries carry an empty `gold_uuids` (the deliberate
missed case).

**Computation lives in `corpus_fitness_scorer.score_query` (M2-I1-03)** — the
OQ-007 tier join. M2-I1-05 only **emits** the resulting triple; it does not
recompute it.

---

## 2. The offline tier-attribution document (`TierAttributionDoc`)

`project_tier_attribution(records)` projects each sweep `corpus_fitness/1.0`
cell record into one validated document:

| Field | Type | Notes |
| --- | --- | --- |
| `tier_hit` | `Literal["1","2","none"]` | The shared triple (§1). |
| `tier_expected` | `Literal["1","2","none"]` | The shared triple (§1). |
| `tier_correct` | `bool` | The shared triple (§1). |
| `format_id` | `str` | N-axis format variant id. |
| `model` | `str` | M-axis model catalog id. |
| `query_id` | `str` | Corpus-fitness gold record id. |
| `run_id` | `str` | Sweep run id (shared by every cell of one sweep). |
| `corpus_fitness_version` | `str` | The record's `schema` tag (e.g. `corpus_fitness/1.0`). |

Validated with a pydantic v2 model (`extra="forbid"`); the `Literal` enums +
`tier_correct: bool` are what keep the offline mirror honest. Cells that
recorded an `error` (failed model call/build) carry **no** tier signal and are
**skipped + counted**.

---

## 3. Index homes — same definition, different index

| | Offline (this module) | Runtime (M3) |
| --- | --- | --- |
| Index | `malcolm_ai_benchmarks-corpus_fitness-*` | `malcolm_ai_telemetry-*` |
| Owner | M2-I1-05 | M3 (`M3-I1-01`/`M3-I1-02`) |
| Retention | indefinite (ADR-008 offline baseline) | 30–90d ISM (runtime) |
| Producer | `ship_tier_attribution` (this module) | audit-drain producer (`M3-I1-03`) |

The offline sibling `malcolm_ai_benchmarks-corpus_fitness-*` is the
ADR-008-reserved corpus-fitness benchmark index (sibling of the routing
`malcolm_ai_benchmarks-routing-*`), carrying a `benchmark` keyword discriminator
so a `malcolm_ai_benchmarks-*` cross-query can span both. **This module does not
create or touch `malcolm_ai_telemetry-*` — that index is M3-owned.** The three
tier fields carry the identical enum/types in both mappings; that identity *is*
the guarantee.

---

## 4. Shipping (consume, never fork; self-disables when no cluster)

`ship_tier_attribution(docs, *, session=None, os_url=None) -> dict` **reuses**
`benchmark_to_opensearch`'s `credentials()` / `_session()` helpers and mirrors
its template-PUT + bulk-index + self-disable pattern. With no credentials (no
session) or an unreachable cluster it returns a `"skipped"` status and **never
raises** — an eval/report run must not die because a cluster is absent. Docs are
keyed on `(run_id, format_id, model, query_id)`; the tier triple is
deterministic per cell, so `runs` repeats dedup by overwrite (idempotent).

---

## 5. Cross-references

| Reference | Relationship |
| --- | --- |
| `corpus_fitness_scorer.score_query` (M2-I1-03) | Computes the tier triple (OQ-007 join); this module emits it. |
| `corpus_fitness_sweep.run_sweep` (M2-I1-04) | Produces the `corpus_fitness/1.0` records this module consumes. |
| `corpus_fitness_loader.TIER_EXPECTED_VALUES` (M2-I1-01) | The authoritative `tier_expected` enum. |
| `benchmark_to_opensearch` (`credentials`/`_session`) | Shipping helpers reused, not forked. |
| `M3-I1-01` telemetry mapping | Mirrors `tier_hit`/`tier_expected`/`tier_correct` with identical enum/types. |
| ADR-008 (`docs/adr/008-ai-benchmark-index-topology.md`) | Reserves the `malcolm_ai_benchmarks-corpus_fitness-*` sibling. |
