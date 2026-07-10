---
id: OQ-006
title: Telemetry same-cluster vs isolated; retention window + redaction depth tunability
status: open
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: [M3-I1-02, M3-I2-01, M3-I2-02, M3-I2-04]
blocks-milestones: [M3]
tags: [telemetry, opensearch, security, open-question]
resolved-date: null
resolution-decided-by: null
superseded-by: null
supersedes: null
---

# OQ-006: Telemetry cluster coupling + retention/PII tunability

## Context

The **coupling half** of the roadmap's OQ-003 (the *naming* half was resolved in the
proposal to `malcolm_ai_telemetry-*` underscore). M3-P5 must decide whether telemetry
co-locates on Malcolm's OpenSearch (aids agent introspection) or an isolated cluster
(aids failure-mode separation), and whether the ISM retention window + redaction depth
are fixed or customer-tunable env vars — a real concern on field-deployed instances.

## Options Considered

- **Coupling: same-cluster** (leaning) — the agent-introspection tool needs to query
  the telemetry index; note the failure-mode coupling. vs. **isolated cluster**.
- **Retention/redaction: customer-tunable env vars** (leaning) — window + redaction
  depth configurable per deployment; vs. fixed policy.

## Investigation Log

- 2026-07-09 (proposal author): raised; leaning same-cluster + env-tunable.
- 2026-07-09 (HIP Phase 3, rcooley): seeded OQ-006, `open`, blocking **M3**. This is
  the coupling half of roadmap OQ-003 (naming half already resolved in the proposal).

## Resolution

_Not yet resolved._

## Notes / Anchored references

- Proposal P5.1/P5.3 + Open Questions: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
- Redactor to reuse: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L178`
- Sibling `prop-dspy-route-0709` OQ-003 resolution (aligned naming): `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/milestone-index.md`
