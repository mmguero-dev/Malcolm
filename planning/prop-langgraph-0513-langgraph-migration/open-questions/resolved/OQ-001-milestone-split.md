---
id: OQ-001
title: How should the 8 proposal phases (P1-P8) be grouped into milestones?
status: resolved
raised-by: proposal/OQ-R1
raised-date: 2026-05-13
raised-during: research-and-proposal-authoring Phase 7 (residual OQ carried forward)
inherited-from: proposal-OQ-R1
owner: rcooley
decider: rcooley
blocks-issues: []
blocks-milestones: [M1, M2, M3]
tags: [planning, milestones, structure]
resolved-date: 2026-05-20
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-001: How should the 8 proposal phases (P1-P8) be grouped into milestones?

## Context

The proposal's Implementation Summary (`docs/ai-integration/proposals/langgraph-migration-05-13-2026.md` L551–556) raised this as residual OQ-R1, deferring the decision to the downstream `hierarchical-initiative-planning` SOP. The proposal's recommended option was a two-milestone split if capacity is constrained:

- **M1 = P1–P5** (~9d): substrate + tools + safety + workflows
- **M2 = P6–P8** (~3.5d): caller migration + acceptance + docs

The proposal's stated leaning: *"ask the downstream planning SOP to make this call based on capacity."*

This OQ blocks all milestones because it defines what they *are*.

## Options Considered

- **Option A: 3 milestones** — M1 substrate (P1-P2, ~3.5d), M2 tools-safety-workflow (P3-P5, ~5.5d), M3 cutover-and-acceptance (P6-P8, ~3.5d).
  - Pros: hits sizing-heuristic target of 3–8 milestones per initiative; clean verifiable outcome per milestone (graph compiles → graph executes audited+gated tool calls → callers migrated and acceptance gate green); each milestone fits 1–2 iterations comfortably.
  - Cons: more milestone-review overhead than Option B (3 milestone reviews vs 2); goes beyond OQ-R1's original binary framing.
- **Option B: 2 milestones (proposal-suggested)** — M1=P1-P5 (~9d), M2=P6-P8 (~3.5d).
  - Pros: matches the proposal's recommendation; minimizes milestone-review overhead; the M1/M2 seam is genuine (a working but unwired graph).
  - Cons: below the 3–8 milestones-per-initiative sizing target (would require a `sizing-rationale:` line); M1 at 9d would carry 3–4 iterations which is at the upper end of the iterations-per-milestone target.
- **Option C: 1 milestone** — all phases in a single milestone with 3–4 iterations.
  - Pros: minimum planning overhead.
  - Cons: violates milestones-per-initiative target meaningfully; loses the natural checkpoint structure; effectively turns the milestone layer into an iteration tree.

## Investigation Log

- 2026-05-13 (proposal author): raised as OQ-R1 in proposal Phase 7; leaning recorded as "split if capacity-constrained, otherwise single milestone".
- 2026-05-20 (hierarchical-initiative-planning SOP Phase 3, rcooley): solo execution on `langchain-poc` branch means the proposal's "parallelism payoff" rationale for the M1/M2 split does not apply. However, sizing heuristics independently favor more decomposition. Reframed the original binary into a three-way choice that includes a 3-milestone option.
- 2026-05-20 (decider): selected Option A (3 milestones) via AskUserQuestion. Rationale: hits sizing target, each milestone has a crisp single verifiable outcome, no parallelism assumption required.

## Resolution

**Decision:** Option A — **3 milestones**.

- **M1: `graph-substrate`** (P1-P2, ~3.5d). Goal: foundation deps & ADR landed; `AgentState` schema, `OpenSearchSaver`, and graph topology run end-to-end against a mock model and emit OTel spans.
- **M2: `tools-safety-workflow`** (P3-P5, ~5.5d). Goal: direct + MCP tools wired through `AuditedTool` and pagination middleware; `SafetyGate`, destructive-tool HITL, and R-override fallback routing operational; workflow runtime executor passes all 5 shipped workflows end-to-end.
- **M3: `cutover-and-acceptance`** (P6-P8, ~3.5d). Goal: Flask `/mapi/ai/v1/*` and MCP `ask`/`workflow` driven by the new graph; hand-rolled loop deleted; 14-query benchmark ≥ baseline; doc supersession patches applied.

Dependencies: M2 blocked by M1; M3 blocked by M2.

**Rationale:**

- Solo execution removes the proposal's "different worktrees in parallel" argument for the 2-milestone split.
- Sizing-heuristics §1 target of 3–8 milestones per initiative is hit cleanly with 3.
- Each milestone has a single verifiable outcome that a milestone review can pass/fail on (graph compiles → tools execute under safety+audit → callers migrated and benchmarks green).
- The seams (P2→P3 substrate-to-tools, P5→P6 graph-to-callers) are the same seams the proposal already identified as architecturally meaningful.

**Decided by:** rcooley
**Date:** 2026-05-20
**Impact on issues:** none yet — issue definition begins in Phase 4. The decision shapes which issues are bundled into which iteration files.

## Deferral

Not applicable.
