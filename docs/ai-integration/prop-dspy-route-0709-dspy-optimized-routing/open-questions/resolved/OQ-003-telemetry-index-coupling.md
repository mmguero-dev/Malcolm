---
id: OQ-003
title: Should routing telemetry share the agent-queried OpenSearch index or use an isolated one?
status: resolved
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: [M1-I3-04, M1-I3-05]
blocks-milestones: [M1]
tags: [routing, infrastructure, integration, configuration, open-question]
resolved-date: 2026-07-09
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-003: Should routing telemetry share the agent-queried OpenSearch index or use an isolated one?

## Context

M1 (P2.3 / T6) emits chosen tool, confidence, latency, and model-id into the existing OTel→OpenSearch path (`api/project/ai/agent/tracing.py`), index-aligned with roadmap A2's `malcolm-ai-telemetry-*` pattern. The open coupling question: does routing telemetry **share** the same OpenSearch index/pattern the agent itself queries (and that roadmap A2's dashboards read), or does it land in an **isolated** index dedicated to routing-fitness signals? The cross-cutting integration table flags that **index naming must align with roadmap A2 before landing to avoid a rename later** — the exact hazard that produced the `malcolm_ai_threads-*` → `malcolm_ai_checkpoints-*` rename in the sibling initiative.

This OQ blocks **M1** because T6 (telemetry) is an M1 deliverable and the index decision must be fixed before the first telemetry document lands.

## Options Considered

- **Option A: Shared index / A2-aligned pattern.** Routing telemetry writes into the roadmap A2 `malcolm-ai-telemetry-*` pattern alongside other AI telemetry.
  - Pros: single dashboard surface; no rename risk if A2's naming is adopted verbatim; closed-loop corpus-fitness signal co-located with other AI signals.
  - Cons: couples this initiative's landing to A2's naming being finalized; schema/mapping must accommodate both producers.
- **Option B: Isolated routing index.** A dedicated `malcolm_ai_routing-*` (or similar) index just for routing-fitness documents.
  - Pros: schema freedom; no cross-initiative coordination blocker; can land before A2 finalizes.
  - Cons: risks a later reconciliation/rename to fold into A2; two index patterns for operators to know.
- **Option C: Isolated now, alias to A2 later.** Land isolated with an alias plan so a future A2 rollout can adopt it without a hard rename.
  - Pros: unblocks M1 immediately while keeping the A2 migration path cheap (alias, not reindex).
  - Cons: alias plumbing to design; still needs A2 naming ratified eventually.

## Investigation Log

- 2026-07-09 (proposal author): raised in Open Questions as "telemetry index coupling (shared with agent-queried OpenSearch vs isolated)"; ties roadmap A2's open question.
- 2026-07-09 (hierarchical-initiative-planning Phase 3, rcooley): seeded as OQ-003; `open`, blocking **M1**. Flagged the concrete rename hazard (sibling's `malcolm_ai_threads-*`→`malcolm_ai_checkpoints-*` precedent) as the reason to resolve before the first T6 document lands.
- 2026-07-09 (hierarchical-initiative-planning Phase 4, rcooley): bidirectional link established — `blocks-issues` set to `M1-I3-04` (routing-telemetry schema + index alignment) and `M1-I3-05` (routing-telemetry emission to OpenSearch) in `M1-measure/iteration-3-hardening-and-telemetry.md`; both issues list OQ-003 in their Open Questions field.

## Resolution

**Decision:** Option C — **Isolated now, alias to A2 later.** Routing-fitness
telemetry lands in a **dedicated `malcolm_ai_routing-*` index** (underscore /
snake_case-suffix, matching the repo convention `arkime_sessions3-*`,
`malcolm_ai_audit/traces/checkpoints`), with an **alias plan** so a future roadmap
A2 rollout can adopt it without a hard reindex.
**Rationale:** unblocks M1 immediately without coupling its landing to roadmap A2's
finalization, while keeping the A2 migration cheap (alias, not reindex) — avoiding
the `malcolm_ai_threads-*`→`malcolm_ai_checkpoints-*` rename hazard.
**Naming cross-reference:** the *naming* half of the telemetry-index question was
settled by the sibling `prop-grounding-0709` (roadmap A2): use
**`malcolm_ai_telemetry-*` (underscore)**, superseding the hyphenated
`malcolm-ai-telemetry-*` spelling. This proposal's isolated index therefore uses
the same underscore convention (`malcolm_ai_routing-*`) and aliases toward
`malcolm_ai_telemetry-*` when A2 lands.
**Decided by:** rcooley (2026-07-09, Phase 7).
**Impact on issues:** unblocks **M1-I3-04** (telemetry schema + index alignment —
target `malcolm_ai_routing-*` + register the alias-to-`malcolm_ai_telemetry-*`
plan) and **M1-I3-05** (emission to OpenSearch).

## Deferral

Not applicable (status `open`).

## Notes / Anchored references

- Proposal Open Questions: `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L518-L524`
- Proposal P2.3 routing telemetry signal (T6): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L251-L256`
- Proposal cross-cutting integration table — routing-telemetry index constraint ("align with roadmap A2 before landing"): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L152`
- Roadmap A2 (telemetry / `malcolm-ai-telemetry-*`; owns the parallel index-coupling OQ): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md:L47`
