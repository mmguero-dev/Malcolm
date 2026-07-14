---
id: OQ-001
title: Which embedding model, dimension, and space_type for the grounding index?
status: resolved
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: rcooley
decider: rcooley
blocks-issues: [M1-I2-01, M1-I2-02]
blocks-milestones: [M1]
tags: [grounding, llm, opensearch, open-question]
resolved-date: 2026-07-13
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-001: Embedder + dimension + space_type for the grounding index

## Context

`rag.py` today embeds with `llama3.1:8b` at 4096-d over httpx→Ollama and stores an
`l2` `knn_vector`. M1-P2.1 swaps to a dedicated small embedder. The choice fixes the
`malcolm-ai-grounding` `knn_vector` mapping (dimension + `space_type`) and forces a
reindex, so it must be settled before the index mapping lands.

## Options Considered

- **Option A: `nomic-embed-text` (768-d), cosine** — leaning. Purpose-built text
  embedder, small, air-gap-bakeable via Ollama, litellm-free. Cosine is the standard
  for text.
- **Option B: `bge-small-en` (384-d), cosine** — smaller/faster, slightly lower
  quality; good for the most constrained field hardware.
- **Option C: keep `llama3.1:8b` 4096-d** — no new model to bake, but wasteful vector
  size and weaker as an embedder; rejected-leaning.

## Investigation Log

- 2026-07-09 (proposal author): raised; leaning `nomic-embed-text` 768-d, cosine
  (proposal Open Questions).
- 2026-07-09 (HIP Phase 3, rcooley): seeded as OQ-001, `open`, blocking **M1**
  (fixes the `knn_vector` mapping + reindex). `blocks-issues` set in Phase 4.
- 2026-07-13 (HIP Phase 7, rcooley): **resolved — Option A** (`nomic-embed-text`,
  768-d, `space_type: cosine`). Confirms the reindex off the current 4096-d `l2`
  `knn_vector` is required, not optional. Status → `resolved`; file moved to
  `open-questions/resolved/`; M1-I2-01 and M1-I2-02 unblocked.

## Resolution

**Decision:** Option A — embed with **`nomic-embed-text`** at **768 dimensions**,
`knn_vector` `space_type: **cosine**`. This fixes the `malcolm-ai-grounding`
`knn_vector` mapping, and a **reindex off the current 4096-d `l2` vectors is
required** (dimension and space_type are both immutable on an existing mapping).

**Rationale:** `nomic-embed-text` is a purpose-built text embedder — better retrieval
quality per dimension than a generative model's hidden states, at a fraction of the
vector size (768-d vs. 4096-d, ~5.3× smaller index footprint and faster k-NN). It is
small enough to bake into an air-gapped image and is served by Ollama, so it adds no
`litellm` runtime dependency. Cosine is the standard similarity for text embeddings
and matches how `nomic-embed-text` is trained. Option B (`bge-small-en`, 384-d) was
held in reserve for the most constrained field hardware but not chosen as the default;
Option C (keep `llama3.1:8b` 4096-d) was rejected as wasteful and weaker as an embedder.

**Decided by:** rcooley (2026-07-13, Phase 7).

**Date:** 2026-07-13.

**Impact on issues:**
- **M1-I2-01** (`malcolm-ai-grounding` index mapping & topology) — **unblocked**. The
  `knn_vector` mapping is now fully specified: `dimension: 768`, `space_type: cosine`.
- **M1-I2-02** (dedicated small embedder swap — `get_embedding` + `OLLAMA_EMBED_MODEL`)
  — **unblocked**. Target model is `nomic-embed-text`; `OLLAMA_EMBED_MODEL` defaults to
  it and the model must be added to the air-gap model-bake list.
- **M1-I2-03** (grounding-corpus ingest & reindex migration) — **needs updating**: the
  reindex is confirmed mandatory (4096-d `l2` → 768-d `cosine`), so the migration step
  is a hard requirement of that issue rather than a conditional.

## Notes / Anchored references

- Proposal Open Questions + P2.1 embedder swap: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
- Current embedder + dim: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L20-L21`, `api/project/ai/connections.py:L56`
