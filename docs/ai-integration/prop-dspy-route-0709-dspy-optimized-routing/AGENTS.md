---
title: AGENTS — prop-dspy-route-0709-dspy-optimized-routing
type: note
permalink: prop-dspy-route-0709/planning/agents
sop-version: 1.3
initiative: prop-dspy-route-0709-dspy-optimized-routing
---

# DSPy-Optimized Routing — Planning Workflow

This directory is the plan tree for the **prop-dspy-route-0709-dspy-optimized-routing** initiative. It follows the AIGENTIC **hierarchical-initiative-planning** SOP **v1.3** (recorded in `tracker-config.md`; never changed afterward without explicit migration).

- **Proposal (source of truth):** `docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md` (Status: Stable, phases P1–P7).
- **SOP:** `docs/ai-integration/sops/hierarchical-initiative-planning/Standard Procedure.md` (+ `sizing-heuristics.md`).
- **Sibling initiative (shares the fork + substrate this optimizes):** `docs/ai-integration/prop-langgraph-0513-langgraph-migration/`.

## Hierarchy

```
Milestones > Iteration Cycles > Issues
```

**Issue ID format:** `M<milestone>-I<iteration>-NN` (e.g., `M1-I1-01`). IDs are globally unique and never reused.

Milestones (see `milestone-index.md`): **M1 measure** (P1+P2) → **M2 tune** (P3+P4) → **M3 optimize-ship** (P5+P6) → **M4 stretch** (P7, optional).

## Directory structure

```
prop-dspy-route-0709-dspy-optimized-routing/
  AGENTS.md              # This file
  milestone-index.md     # Master status dashboard
  tracker-config.md      # Tracker choice + label scan + override authority
  labels.md              # Effective labels
  open-questions/
    index.md             # Auto-generated dashboard (do not hand-edit)
    OQ-NNN-<slug>.md
    resolved/  deferred/
  M1-measure/  M2-tune/  M3-optimize-ship/  M4-stretch/
    iteration-<N>-<name>.md
    review-iteration-<N>-<name>.md   (+ -r<round>.md archived rounds)
    review-milestone.md
    risk-acceptance-log.md           # If any OQ overrides exist
```

## Status lifecycle (in `milestone-index.md`)

`not-started` → `in-progress` → `cycles-defined` → `reviews-complete` → `ready` (or `ready-with-override`)

## Tracker

**`plan-tree-only`** — issues/milestones/OQs live only as markdown here; Phase 8 export is deferred (see `tracker-config.md`). Issue IDs are the only IDs in play. Override authority for blocking-OQ risk acceptance: **rcooley**.

## Open questions — rules

- Questions are **never deleted**; they transition `open` → `investigating` → `resolved` (or `→ deferred`).
- **Bidirectional linking is mandatory:** an issue referencing an OQ lists it in its **Open Questions** field; the OQ lists that issue in `blocks-issues` (and any fully-blocked milestone in `blocks-milestones`).
- A milestone cannot advance to `ready` with unresolved blocking OQs — the only path past is a risk-acceptance override in that milestone's `risk-acceptance-log.md` (→ `ready-with-override`).
- On resolve/defer, move the file to `resolved/` or `deferred/` and regenerate `index.md` (never hand-edit it).

## Contributing

1. Read this file, the SOP, and the proposal.
2. Work one milestone at a time; use the SOP's iteration/issue templates.
3. Hit an ambiguity → raise an OQ; do not resolve inline.
4. **Doc-review mandate (SOP v1.1+):** before drafting any iteration/issue, scan `docs/adr/` (esp. ADR-007), the proposal, the roadmap exec-summary, and the sibling plan tree; cite anything that influences planning as an **anchored permalink** (`github.inl.gov:SMART/malcolm@<sha>:<path>[:L..]`) in the issue Notes.
5. Every iteration and milestone gets a subagent review before advancing (verdicts: iteration `pass`/`pass-with-concerns`/`needs-revision`; milestone `ready`/`ready-with-override`/`needs-iteration-revision`/`needs-restructuring`).
