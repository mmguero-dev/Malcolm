---
title: Corpus Data Issues — vendored llm-doc corpus vs config/dashboards catalog
type: note
permalink: prop-grounding-0709/corpus-data-issues
initiative: prop-grounding-0709-grounding-telemetry-fitness
created: 2026-07-15
status: open
---

# Corpus Data Issues — vendored `llm-doc` corpus ↔ `config/dashboards/*.yml`

Living tracker for **upstream corpus data issues** surfaced by the bidirectional
UUID-reconciliation check shipped in **M1-I1-07**. These are things to **raise with the
corpus author (mmguero)** and **revisit at the next corpus re-pin** — they are absorbed
today as documented exceptions so CI stays green, but they represent real
catalog↔corpus divergence, not noise.

- **Vendored pin:** `github.com/mmguero-dev/Malcolm@llm-doc`, commit
  `c155c6782e792e1ed3b05c78eaecd15678be8744`, file `docs/dashboards-reference.md`
  (SHA-256 `1dc6843f…`, 96 262 B). See `corpus/VENDOR.md`.
- **Source of truth for the raw orphan sets:**
  `api/project/ai/config/grounding/corpus/RECONCILE_EXCEPTIONS.yml` (the reconciliation
  test asserts `orphans − exceptions == ∅`, so a NEW drift fails loudly).
- **Reconciliation summary at this pin:** 85 corpus UUIDs vs 61 catalog UUIDs →
  **26 corpus-only** + **2 catalog-only** orphans.

## Priority issues to raise with mmguero

### 1. Redis dashboard — one-character UUID drift (data bug)

The **same** "Redis" dashboard carries **different UUIDs** on the two sides:

| Side | File | UUID |
|---|---|---|
| Catalog | `config/dashboards/protocols.yml` | `ef0f9be0-7d3d-11f0-9ca7-8bfd0076f5c**5**` |
| Corpus | `docs/dashboards-reference.md` | `ef0f9be0-7d3d-11f0-9ca7-8bfd0076f5c**9**` |

They differ only in the final character (`…f5c5` vs `…f5c9`). Because neither UUID
resolves on the other side, **Redis is currently dropped from the generated Tier-0 index
entirely** (this is why the `protocols` area holds 35 entries, not 36).

- **Likely cause:** a transcription/generation drift on one side.
- **Impact:** the Redis dashboard is not navigable via the always-loaded Tier-0 block
  until the UUIDs are aligned.
- **Remediation:** confirm the correct UUID (the OpenSearch saved-object is
  authoritative), align both sides, then **drop both** the `corpus_only` and
  `catalog_only` Redis exceptions in `RECONCILE_EXCEPTIONS.yml`. The reconciliation test
  will then require Redis to resolve on both sides.

### 2. 'Security Overview' — present in catalog, absent from corpus

- **Catalog:** `config/dashboards/security.yml` → `7bea79a0-2013-11ec-a1f2-bfc5a90bcc57`
  ("Security Overview").
- **Corpus:** the vendored snapshot documents **'ICS/IoT Security Overview'**
  (`4a4bde20…`, shared) but **not** this general 'Security Overview'.
- **Impact:** the general Security Overview dashboard is a curated catalog dashboard with
  no corpus entry, so it carries no Tier-0 hint/description.
- **Remediation:** ask whether 'Security Overview' should be documented in
  `dashboards-reference.md`; if it is intentionally omitted, keep the `catalog_only`
  exception. Re-check at the next re-pin.

## Broader divergence (decision, not a bug): 20 uncurated upstream dashboards

The other 20 corpus-only UUIDs are **real upstream dashboards the local
`config/dashboards/*.yml` keyspace simply does not track** — not variants. They are
skipped from the Tier-0 index today (per the operator "skip catalog-orphans" policy) but
are a **product decision** waiting to be made: *do we want these searchable/navigable?*

`X.509 · OSPF · Syslog · STUN · Zeek Weird · Zeek Notices · File Tree · Tabular Data
Stream (+ RPC, + SQL) · Redis` and the ICS set `GENISYS · Synchrophasor · HART-IP ·
EtherCAT · Omron FINS · BSAP · ROC Plus · ANSI C12.22 · GE SRTP`.

- **To surface any of them:** either add the dashboard to `config/dashboards/*.yml` (gives
  it an `area` so the generator emits it) **or** add a synthetic entry via
  `tier0.overrides.yml` `additions:`.
- The remaining **6** corpus-only orphans are genuine Connections geo/region-map and
  byte/duration **sub-views** — correctly excluded (they mirror the `low_priority`
  `connection_variants.yml` treatment). No action.

## Handling today (why CI is green)

All 28 orphans are categorized in `RECONCILE_EXCEPTIONS.yml` (`corpus_only` /
`catalog_only`, each `uuid/title/category/reason`). The M1-I1-07 test
`test_exceptions_are_live_not_stale` asserts the exception set **equals** the orphan set
exactly, so: (a) resolving an issue upstream and re-pinning will make that orphan
disappear and the test will demand the exception be removed; (b) any brand-new drift at a
future pin fails the test loudly rather than being silently absorbed.

## Action items

- [ ] Raise issues **1 (Redis UUID drift)** and **2 (Security Overview gap)** with mmguero.
- [ ] Decide whether the 20 uncurated upstream dashboards should be added to the catalog
      (searchable) or left as corpus-only surplus.
- [ ] At the next corpus re-pin (`tools/refresh_grounding_corpus.py`), re-run the
      reconciliation and prune any exceptions that upstream fixes have resolved.

## References

- `api/project/ai/config/grounding/corpus/RECONCILE_EXCEPTIONS.yml` — the exception list.
- `api/project/ai/config/grounding/CORPUS_CONTRACT.md` §4 — the tolerance/reconciliation contract.
- `api/project/ai/tests/test_grounding_corpus.py` — the bidirectional check.
- M1-I1-07 execution outcome in
  `M1-ground/iteration-1-grounding-corpus-and-tier0.md`.
