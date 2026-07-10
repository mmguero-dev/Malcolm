---
id: OQ-007
title: Corpus-fitness tier_expected labeling source (eval-corpus join vs runtime heuristic)
status: open
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: [M2-I1-05, M3-I1-01]
blocks-milestones: [M2, M3]
tags: [eval, telemetry, open-question]
resolved-date: null
resolution-decided-by: null
superseded-by: null
supersedes: null
---

# OQ-007: tier_expected labeling source

## Context

The corpus-fitness signal records `tier_hit`, `tier_expected`, `tier_correct`. Where
does the **`tier_expected`** ground truth come from — a label carried in the eval
corpus (join), or a runtime heuristic (e.g., "concise-answer queries should hit Tier
1")? This spans M2 (the offline eval, P3) and M3 (the runtime telemetry signal, P5),
so the two must agree on the definition.

## Options Considered

- **Option A: eval-corpus join** (leaning) — each corpus-fitness query carries a
  labeled `tier_expected`; deterministic and auditable; M3 telemetry mirrors the same
  label for the offline↔runtime comparison.
- **Option B: runtime heuristic** — infer expected tier from query shape at runtime;
  no labeling burden but noisier and harder to validate.
- **Option C: hybrid** — corpus labels for the eval, heuristic fallback at runtime for
  unlabeled live queries.

## Investigation Log

- 2026-07-09 (proposal author): raised (corpus-fitness `tier_expected` source).
- 2026-07-09 (HIP Phase 3, rcooley): seeded OQ-007, `open`, blocking **M2 + M3**
  (the eval and the telemetry signal must share the definition).

## Resolution

_Not yet resolved._

## Notes / Anchored references

- Proposal P3.3 (tier-attribution → telemetry) + P5.1 fields: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
- Roadmap closed-loop framing: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md`
