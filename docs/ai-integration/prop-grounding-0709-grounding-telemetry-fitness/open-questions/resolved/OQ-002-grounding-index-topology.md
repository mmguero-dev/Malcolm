---
id: OQ-002
title: Single malcolm-ai-grounding index (tier/uuid fields) vs per-tier indices?
status: resolved
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: rcooley
decider: rcooley
blocks-issues: [M1-I2-01]
blocks-milestones: [M1]
tags: [grounding, opensearch, open-question]
resolved-date: 2026-07-13
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-002: Grounding index topology

## Context

M1-P2 stores Tier-1 (concise), Tier-2 (detail), and `tier:field` content. A single
index with `tier`/`uuid` keyword fields (Tier-1 = hybrid query filtered `tier:1`;
Tier-2 = `term uuid:X`) vs. per-tier indices. Also whether to retire the existing
standalone `malcolm_knowledge` index.

## Options Considered

- **Option A: single `malcolm-ai-grounding` index, tier-filtered** — leaning. One
  mapping, simpler lifecycle; fold field-defs in as `tier:field`, retire
  `malcolm_knowledge`.
- **Option B: per-tier indices** — cleaner isolation, but more mappings/aliases and a
  cross-index join for "search Tier-1 then fetch Tier-2".

## Investigation Log

- 2026-07-09 (proposal author): raised; leaning single index.
- 2026-07-09 (HIP Phase 3, rcooley): seeded OQ-002, `open`, blocking **M1**.
- 2026-07-13 (HIP Phase 7, rcooley): **resolved — Option A** (single
  `malcolm-ai-grounding` index with `tier`/`uuid` keyword fields; field-defs folded in
  as `tier:field`; standalone `malcolm_knowledge` index retired). Status → `resolved`;
  file moved to `open-questions/resolved/`; M1-I2-01 unblocked.

## Resolution

**Decision:** Option A — a **single `malcolm-ai-grounding` index** carrying `tier` and
`uuid` **keyword** fields. Retrieval topology:
- **Tier-1** = the hybrid (BM25 + k-NN) query, **filtered `tier:1`**.
- **Tier-2** = a lazy **`term uuid:X`** fetch, keyed off the Tier-1 hit.
- **Field definitions** are folded into the same index as **`tier:field`** documents
  rather than living in a separate store.
- The standalone **`malcolm_knowledge` index is retired** — its content is subsumed by
  the `tier:field` documents in the unified index.

**Rationale:** one mapping and one lifecycle (one ingest path, one reindex, one ISM
policy) instead of three. The tier filter is a cheap keyword filter on an already-hot
index, and the Tier-1 → Tier-2 hand-off becomes a `term uuid:X` lookup in the *same*
index rather than a cross-index join, which is exactly the "search Tier-1 then fetch
Tier-2" access pattern the retrieval design needs. Option B (per-tier indices) buys
isolation the initiative does not need while adding mappings, aliases, and a
cross-index join to the hot path. Retiring `malcolm_knowledge` removes a second,
divergently-maintained knowledge store.

**Decided by:** rcooley (2026-07-13, Phase 7).

**Date:** 2026-07-13.

**Impact on issues:**
- **M1-I2-01** (`malcolm-ai-grounding` index mapping & topology) — **unblocked**. Its
  mapping is now fully specified: a single index, `tier` + `uuid` as `keyword`, plus
  the `knn_vector` settings fixed by OQ-001 (768-d, cosine).
- **M1-I2-03** (grounding-corpus ingest & reindex migration, `tier:field` fold-in) —
  **needs updating**: the migration now explicitly includes folding `malcolm_knowledge`
  content in as `tier:field` documents and **decommissioning `malcolm_knowledge`**.
- **M1-I2-04** (hybrid Tier-1 + lazy Tier-2 retrieval) — **clarified**: Tier-1 is a
  `tier:1`-filtered hybrid query and Tier-2 is a `term uuid:X` fetch against the same
  index (no cross-index join).

## Notes / Anchored references

- Existing k-NN index: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L44-L71`
- Proposal P2.1 / Open Questions: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
