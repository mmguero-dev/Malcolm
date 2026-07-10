---
id: OQ-001
title: Which embedding model, dimension, and space_type for the grounding index?
status: open
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: [M1-I2-01, M1-I2-02]
blocks-milestones: [M1]
tags: [grounding, llm, opensearch, open-question]
resolved-date: null
resolution-decided-by: null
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

## Resolution

_Not yet resolved._

## Notes / Anchored references

- Proposal Open Questions + P2.1 embedder swap: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
- Current embedder + dim: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L20-L21`, `api/project/ai/connections.py:L56`
