---
id: OQ-003
title: What is the source for Tier-0 capability-area grouping?
status: open
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: [M1-I1-03]
blocks-milestones: [M1]
tags: [grounding, open-question]
resolved-date: null
resolution-decided-by: null
superseded-by: null
supersedes: null
---

# OQ-003: Tier-0 capability-area grouping source

## Context

The Tier-0 generator (M1-P1.2) groups dashboard entries into capability-areas. The
grouping source determines whether new taxonomy must be maintained.

## Options Considered

- **Option A: reuse the existing `config/dashboards/*.yml` file split**
  (protocols/ics/security/files/…) — leaning. Zero new taxonomy; the split already
  exists and is maintained.
- **Option B: corpus H1/H2 sections** from `dashboards-reference.md` — tracks Seth's
  authoring but couples to his heading structure (see OQ-004 UUID/anchor drift).
- **Option C: a maintained keyword→area map** — most control, most upkeep.

## Investigation Log

- 2026-07-09 (proposal author): raised; leaning reuse `config/dashboards/*.yml` split.
- 2026-07-09 (HIP Phase 3, rcooley): seeded OQ-003, `open`, blocking **M1**.

## Resolution

_Not yet resolved._

## Notes / Anchored references

- Existing UUID-keyed catalog + file split: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L42`
- Proposal P1.2: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
