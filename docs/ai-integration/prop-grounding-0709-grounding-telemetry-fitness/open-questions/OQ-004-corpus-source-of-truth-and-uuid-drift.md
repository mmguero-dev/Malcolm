---
id: OQ-004
title: Corpus source-of-truth (in-repo catalog vs llm-doc #964) and UUID-drift reconciliation
status: open
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: [M1-I1-01, M1-I1-03, M2-I1-01]
blocks-milestones: [M1, M2]
tags: [grounding, corpus-contract, integration, open-question]
resolved-date: null
resolution-decided-by: null
superseded-by: null
supersedes: null
---

# OQ-004: Corpus source-of-truth + UUID-drift

## Context

Two renderings of the same dashboard-UUID keyspace exist: the in-repo UUID-keyed
`config/dashboards/*.yml` catalog, and Seth's cross-fork `dashboards-reference.md`
(`llm-doc` branch, cisagov/Malcolm#964). M1 ingest (P1.1) and M2's corpus-fitness eval
(P3) both need a stable source. If the two drift on UUIDs/anchors, grounding + qrels
break silently. This is the one cross-fork dependency in the initiative.

## Options Considered

- **Option A: in-repo catalog now, switch to `dashboards-reference.md` (#964) when it
  hardens** — leaning. Unblocks M1/M2 immediately; adds a drift-reconciliation step
  (a check that in-repo UUIDs ⊆ #964 UUIDs) when the switch happens.
- **Option B: block on #964** — cleanest single source but couples the whole
  initiative to Seth's cross-fork timeline.
- **Option C: dual-source with a reconciliation manifest** — most robust, most build
  machinery.

## Investigation Log

- 2026-07-09 (proposal author): raised; leaning in-repo now, #964 later.
- 2026-07-09 (HIP Phase 3, rcooley): seeded OQ-004, `open`, blocking **M1 + M2**
  (ingest + corpus-fitness both consume the source). Genuine cross-fork decision.

## Resolution

_Not yet resolved._

## Notes / Anchored references

- Proposal P1.1 corpus contract + cross-cutting `llm-doc` row: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
- In-repo UUID-keyed catalog: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L27`
- Tracking: cisagov/Malcolm#964
