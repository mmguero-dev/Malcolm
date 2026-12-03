---
id: OQ-006
title: Telemetry same-cluster vs isolated; retention window + redaction depth tunability
status: resolved
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: rcooley
decider: rcooley
blocks-issues: [M3-I1-02, M3-I2-01, M3-I2-02, M3-I2-04]
blocks-milestones: [M3]
tags: [telemetry, opensearch, security, open-question]
resolved-date: 2026-07-13
resolution-decided-by: rcooley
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
- 2026-07-13 (HIP Phase 7, rcooley): **resolved — same-cluster + customer-tunable.**
  Telemetry co-locates on **Malcolm's existing OpenSearch** (the agent-introspection tool
  must query it at runtime); the **failure-mode coupling is explicitly accepted** as the
  cost of introspection. ISM **retention window is customer-tunable via env** (~30–90d
  default) and **redaction depth is tunable**. Status → `resolved`; file moved to
  `open-questions/resolved/`; M3-I1-02, M3-I2-01, M3-I2-02, M3-I2-04 unblocked.

## Resolution

**Decision:** **Same-cluster + customer-tunable.**

- **Coupling:** AI telemetry **co-locates on Malcolm's existing OpenSearch** cluster
  (index pattern `malcolm_ai_telemetry-*`, underscore spelling per the naming half already
  settled in the proposal). No isolated telemetry cluster.
- **Accepted risk:** the **failure-mode coupling is explicitly accepted** — if Malcolm's
  OpenSearch is degraded, AI telemetry (and the introspection surface built on it) is
  degraded with it. This is accepted **as the cost of introspection**, not overlooked.
- **Retention:** the **ISM retention window is customer-tunable via an env var**, with a
  default in the **~30–90 day** range.
- **Redaction:** **redaction depth is likewise tunable** per deployment.

**Rationale:** the deciding constraint is that **the agent-introspection tool must query
the telemetry index at runtime** — that is the whole point of the closed loop (the agent
reasoning over its own behavior). An isolated cluster would force a second connection,
second set of credentials, and a cross-cluster query path into the agent's hot path,
which is strictly worse for the primary use case. The failure-mode separation an isolated
cluster buys is real but secondary: telemetry is a diagnostic surface, and losing it
alongside the cluster it describes is an acceptable degradation. On tunability,
field-deployed instances have genuinely different constraints — disk budgets and data-handling
policies differ per customer — so a **fixed** retention window or redaction depth would be
wrong somewhere by construction; making both env-configurable (with sane defaults) pushes
that choice to the deployment where the constraint actually lives.

**Decided by:** rcooley (2026-07-13, Phase 7).

**Date:** 2026-07-13.

**Impact on issues:**
- **M3-I1-02** (telemetry index bootstrap + rollover alias) — **unblocked**. Bootstrap
  targets **Malcolm's existing OpenSearch** cluster; reuse the existing connection rather
  than introducing a second client/credential path.
- **M3-I2-01** (query hashing + write-time redaction at the drain boundary) —
  **unblocked**, with an added requirement: **redaction depth must be env-tunable**, not
  hard-coded.
- **M3-I2-02** (ISM retention policy for `malcolm_ai_telemetry-*`) — **unblocked**, with
  an added requirement: the **retention window is an env var** (default in the ~30–90d
  band), not a fixed policy value.
- **M3-I2-04** (agent-introspection dashboard bundle + retrieval tool) — **unblocked**.
  The retrieval tool queries the **same cluster** the agent already talks to; this is the
  requirement that drove the same-cluster decision.
- **Risk register:** the accepted **failure-mode coupling** (telemetry unavailable when
  Malcolm's OpenSearch is degraded) should be recorded as an accepted risk in M3's
  `risk-acceptance-log.md`.

## Notes / Anchored references

- Proposal P5.1/P5.3 + Open Questions: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
- Redactor to reuse: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L178`
- Sibling `prop-dspy-route-0709` OQ-003 resolution (aligned naming; isolated `malcolm_ai_routing-*` aliasing toward `malcolm_ai_telemetry-*`): `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/open-questions/resolved/OQ-003-telemetry-index-coupling.md`
