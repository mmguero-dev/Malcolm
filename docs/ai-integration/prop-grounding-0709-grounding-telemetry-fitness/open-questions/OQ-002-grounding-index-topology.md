---
id: OQ-002
title: Single malcolm-ai-grounding index (tier/uuid fields) vs per-tier indices?
status: open
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: [M1-I2-01]
blocks-milestones: [M1]
tags: [grounding, opensearch, open-question]
resolved-date: null
resolution-decided-by: null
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

## Resolution

_Not yet resolved._

## Notes / Anchored references

- Existing k-NN index: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/rag.py:L44-L71`
- Proposal P2.1 / Open Questions: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
