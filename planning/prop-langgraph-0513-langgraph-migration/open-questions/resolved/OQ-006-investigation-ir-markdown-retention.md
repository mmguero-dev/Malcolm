---
id: OQ-006
title: Should `MALCOLM_INVESTIGATIONS_DIR` keep the markdown drop after `state.investigation` becomes the canonical store?
status: resolved
raised-by: rcooley (M2 Phase 4 planning — promotes proposal-phase OQ-R4)
raised-date: 2026-05-21
raised-during: M2 Phase 4 iteration planning (drafting M2-I2-06 investigation export projection)
owner: rcooley
decider: rcooley
blocks-issues: [M2-I2-06]
blocks-milestones: [M2]
tags: [langgraph, workflow, breaking-change]
resolved-date: 2026-05-21
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
promotes: OQ-R4
---

# OQ-006: Should `MALCOLM_INVESTIGATIONS_DIR` keep the markdown drop after `state.investigation` becomes the canonical store?

## Context

This OQ is the promotion of proposal-phase **OQ-R4** ("Investigation IR markdown export retention"), which the planning-tree's `open-questions/index.md` (line 44) listed as deferred to M2 Phase 4 ("M2 Phase 4 will raise when sizing P5 issues"). It is promoted here and resolved in the same step because the proposal's P5.2 text already answers it definitively.

Proposal P5.2 (`github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L408-L412`) says: *"The markdown export is still useful (it's the analyst handoff artifact), but the canonical store is now `state` + `OpenSearchSaver`. `MALCOLM_INVESTIGATIONS_DIR` keeps the markdown drop for backwards compatibility (`list_investigations` / `get_investigation` MCP tools keep working)."*

M2-I2-06 (Investigation export as projection) therefore implements the markdown writer as a pure projection from `state.investigation`, without changing the on-disk format or the `MALCOLM_INVESTIGATIONS_DIR` contract.

## Options Considered

- **Option A: Keep the markdown export at `MALCOLM_INVESTIGATIONS_DIR` as a projection.** New canonical store is `state.investigation` (OpenSearch-checkpointed); markdown is a derived projection emitted at workflow end.
  - Pros: zero analyst-workflow disruption; `list_investigations` and `get_investigation` MCP tools keep working; matches proposal directive.
  - Cons: dual-write (state + markdown); minor maintenance cost.
- **Option B: Drop the markdown export; state-only.** Analysts read investigations via a new state-projection endpoint (Flask or MCP).
  - Pros: single source of truth; no dual-write.
  - Cons: breaks existing analyst workflows; requires a new read path; out of scope per proposal.
- **Option C: Make markdown export opt-in.** Gate behind an env var (`MALCOLM_INVESTIGATIONS_MARKDOWN_ENABLED=true`); default off.
  - Pros: smaller default attack/footprint surface.
  - Cons: silently breaks existing workflows when default is off; not what the proposal says.

## Investigation Log

- 2026-05-13 (proposal-phase OQ-R4): raised as a residual question after the proposal was stabilized; deferred to M2 Phase 4 with the expectation that the proposal text itself was sufficient guidance.
- 2026-05-21 (rcooley / M2 Phase 4 planning): promoted to a numbered OQ for tracker-audit completeness. No new investigation needed — proposal P5.2 text is binding.

## Resolution

**Decision:** **Option A — keep the markdown export at `MALCOLM_INVESTIGATIONS_DIR` as a projection from `state.investigation`.**

**Rationale:**

- The proposal P5.2 text (`L408-L412`) explicitly directs this option. Treating the OQ as anything other than resolved would be inventing ambiguity where the proposal supplies none.
- Backwards compatibility with `list_investigations` and `get_investigation` MCP tools is a hard requirement (the MCP tools are externally consumed by Claude Desktop / Cursor users via stdio transport).
- The dual-write cost is minimal: `result_postprocessor` writes to state via the reducer; an end-of-workflow projection writes the markdown. No new abstractions required.

**Implementation impact on M2-I2-06:**

- Effort: S (1-4 hr). The implementation is a straight port of `agent/loop.py:151-202` into a stateless projection function that reads `state.investigation` and writes the same markdown shape to `MALCOLM_INVESTIGATIONS_DIR`.
- No env-var gate. Default-on, matching the legacy behavior.
- The projection function lives in `agent/workflow_executor.py` (alongside the runtime executor) since both are step-end concerns of the workflow runtime.

**Decided by:** rcooley
**Date:** 2026-05-21
**Impact on issues:** M2-I2-06 description finalized at S scope; Open Questions field cites this resolved OQ for audit trail.

## Deferral

Not applicable — resolved.
