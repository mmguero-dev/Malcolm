---
title: Tracker Configuration
type: note
permalink: prop-grounding-0709/planning/tracker-config
sop-version: 1.3
initiative: prop-grounding-0709-grounding-telemetry-fitness
proposal: docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md
tracker: plan-tree-only
tracker-decision-date: 2026-07-09
---

# Tracker Configuration — prop-grounding-0709-grounding-telemetry-fitness

## SOP version

This plan tree was authored against **hierarchical-initiative-planning v1.3**
(`docs/ai-integration/sops/hierarchical-initiative-planning/Standard Procedure.md`).
Fixed at planning-tree creation; never changed afterward without explicit migration.

## Proposal

Plans the stable proposal **Grounding RAG, AI Telemetry & Model-Fitness (Roadmap
Initiative A)** (`prop-grounding-0709`) at
`docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md` (Status:
Stable, stabilized 2026-07-09; ~18–22d across phases P1–P5).

## Tracker choice

**Tracker: `plan-tree-only`** (Phase 8 deferred) — mirrors the sibling
`prop-dspy-route-0709` and `prop-langgraph-0513` decisions on the same fork.

Issues, milestones, and open questions live exclusively in this plan tree
(`docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/`) as markdown.
No external tracker (GitHub / GitLab / basic-memory) is wired at this time.

### Rationale

- SMART fork origin `git@github.inl.gov:SMART/malcolm.git`; inherits upstream
  cisagov `.github/ISSUE_TEMPLATE/config.yml` (`blank_issues_enabled: false`,
  routes to cisagov) — an upstream artifact, not a SMART tracking policy.
- No SMART-specific labels exist on the fork (default GitHub set only) — same
  finding as both sibling initiatives.
- The user keeps planning in-tree and revisits the tracker choice at execution
  time, matching the two sibling initiatives.

### Consequences

- **Phase 8 (Tracker Export) deferred indefinitely** — re-activate by editing
  `tracker:` and re-running Phase 8.
- Issue IDs (`M<X>-I<N>-NN`) are the only IDs in play; no reverse-mapping needed.
- Bidirectional OQ linking, status lifecycle, and review gates still apply
  (tracker-agnostic).

## Label conventions discovered

| Source | Labels found | Action |
|---|---|---|
| `gh label list --repo SMART/malcolm` (github.inl.gov) | GitHub default set only | Adopt as baseline; extend in `labels.md` |
| `.github/ISSUE_TEMPLATE/config.yml` | none (upstream contact link only) | No template-derived labels |
| `CONTRIBUTING.md` | file absent on this fork | n/a |

## Override authority

Per SOP §"Risk-Acceptance Override", overrides on blocking OQs must be recorded by
an authorized decider in each milestone's `risk-acceptance-log.md`.

**Authorized override decider**: `rcooley` (project lead on the `langchain-poc` fork).

## Cross-initiative note

M2 (`evaluate`) has a **cross-proposal dependency** on `prop-dspy-route-0709/P1`
(its versioned corpus store, `route_metric`/`param_score`, CI floor) — consumed, not
rebuilt. The sibling initiative's plan tree
(`docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/`) has all four
milestones `ready`; its M1 delivers P1. Sequence M2 after the sibling's M1 executes.

## Plan ↔ Tracker ID mapping

Not applicable while tracker is `plan-tree-only`.
