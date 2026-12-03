---
title: Quick Reference
type: note
permalink: meta/procedures/hierarchical-initiative-planning/quick-reference
tags:
- quick-reference
- sop
- planning
- project-management
- milestones
- iterations
- cheat-sheet
---

# Hierarchical Initiative Planning - Quick Reference

## When to Use

- Initiative spans multiple milestones; too large for one `/speckit.plan`.
- Execution takes weeks-to-months; will be paused and resumed.
- Needs audit trail of open questions and agent-reviewed plan.

**Not for:** single features (use spec-kit) or proposals that don't exist yet (write the proposal first).

## Hierarchy

```
Initiative → Milestone → Iteration → Issue
```

**Issue ID format:** `M<milestone>-I<iteration>-<sequential>` (e.g., `M1-I1-01`). Never reused.

## Sizing at a Glance

See [sizing-heuristics.md](sizing-heuristics.md) for full table + sources.

| Unit | Target | Hard signal |
|---|---|---|
| Issue effort | 8–80h (PMBOK 8/80) | < 8h merge; > 80h split (SPIDR) |
| Issues/iteration | 6–10 (or 1–1.5 × team size) | < 3 or > 10 without rationale |
| Iterations/milestone | 2–5 (6–12 weeks) | 1-iter milestone or > 6 months → restructure |
| Children per parent | 3–7 | 1 child → collapse (PMBOK) |

**Escape hatch:** any outlier is allowed with a one-line `sizing-rationale:` in the file; reviewers evaluate plausibility.

## 8-Phase Process (4-16 hours total)

```
Phase 1: Intake & Tracker Choice       (15-30m)
Phase 2: Initialize Planning Tree      (15-30m)
Phase 3: Derive Milestones             (30-60m)
Phase 4: Plan Iteration Cycles         (60-120m per milestone)
Phase 5: Iteration Review Loop         (20-45m per iteration)
Phase 6: Milestone Review              (30-60m per milestone)
Phase 7: Open-Question Resolution Pass (30-90m)
Phase 8: Tracker Export                (30-90m, optional)
```

Phases 4-6 repeat per milestone. Phase 7 runs continuously.

## Directory Layout

```
planning/
  AGENTS.md                     # In-repo workflow guide (from template)
  milestone-index.md            # Master status dashboard
  tracker-config.md             # Tracker choice + project label scan
  labels.md                     # Effective labels for this initiative
  open-questions/
    index.md                    # Auto-generated dashboard
    OQ-001-<slug>.md            # One file per question
    resolved/
    deferred/
  M1-<name>/
    iteration-1-<name>.md
    review-iteration-1-<name>.md
    review-iteration-1-<name>-r1.md   # Archived rounds
    review-milestone.md
    risk-acceptance-log.md            # Override records
```

Permalink-safe naming throughout (lowercase, hyphens).

## Tracker Choice (Phase 1)

Ask user: `gitlab | github | basic-memory`

Then **scan the target project** for existing labels:
- gitlab: `glab label list`, `.gitlab/`
- github: `gh label list`, `.github/ISSUE_TEMPLATE/`
- basic-memory: existing notes under `projects/<project>/issues/`

Merge findings with the minimal generic label set. Record in `labels.md`.

## Minimal Generic Labels

```
research, documentation, testing, security, configuration,
infrastructure, integration, blocked, open-question
```

Extend with project-specific labels from the scan.

## Milestone Status Lifecycle

| Status | Meaning |
|--------|---------|
| `not-started` | Identified; no iterations yet |
| `in-progress` | Iterations being defined |
| `cycles-defined` | All iterations drafted |
| `reviews-complete` | All reviews done |
| `ready` | Planning complete, no blocking OQs |
| `ready-with-override` | Blocking OQ overridden via risk acceptance |

## Iteration File Template

```markdown
# Iteration <N>: <Name>

**Milestone:** M<X> — <name>
**Goal:** <verifiable outcome>
**Estimated Effort:** <sum>

## Prerequisites
- <iteration/milestone IDs>

## Issues

### M<X>-I<N>-01: <name>
- **Description:** ...
- **Labels:** ...
- **Effort:** XS | S | M | L | XL
- **Blocks:** ...
- **Blocked by:** ...
- **Open Questions:** OQ-NNN (if any)
- **Notes:** ...
```

**Effort scale:** XS (<1h), S (1-4h), M (4-8h), L (1-3d), XL (3+d)

## Review Loop (Phases 5-6)

1. Deploy agent with prompt from `agents/iteration-reviewer.md` or `agents/milestone-reviewer.md`.
2. Agent writes review file with verdict.
3. **If not `pass`:**
   - Archive current review: `...-r<round>.md` with `**Superseded by:**` header.
   - Revise iteration/milestone plan.
   - Re-run agent → new current review.
   - Repeat until `pass` or concerns explicitly accepted.

**Iteration verdicts:** `pass` | `pass-with-concerns` | `needs-revision`
**Milestone verdicts:** `ready` | `needs-iteration-revision` | `needs-restructuring`

## Open Questions — Critical Rules

**Never delete.** Questions transition states; files are preserved.

**States:** `open → investigating → resolved` or `→ deferred` (both terminal).

**Bidirectional linking** (enforced by review agents):
- Every issue depending on an OQ lists it in its **Open Questions** field.
- Every OQ lists blocking issues in frontmatter `blocks-issues`.
- Every OQ blocking a full milestone lists it in `blocks-milestones`.

**Gating rule:** a milestone cannot advance to `ready` while blocking OQs are in `open` or `investigating`.

**Override path:** `ready-with-override` status, record in `risk-acceptance-log.md` with rationale, mitigation, and trigger-to-stop. OQ stays open; must still be driven to resolution.

**Move to terminal folders** when resolved or deferred:
- `open-questions/resolved/OQ-NNN-<slug>.md`
- `open-questions/deferred/OQ-NNN-<slug>.md`

**Regenerate** `open-questions/index.md` from files — never hand-edit.

## OQ File Essentials

```markdown
---
id: OQ-001
status: open | investigating | resolved | deferred
raised-by: <name>
raised-date: <date>
owner: <name>
decider: <name>
blocks-issues: [M1-I2-03]
blocks-milestones: [M3]
resolved-date: null
superseded-by: null
---

# OQ-001: <question>

## Context
## Options Considered
## Investigation Log   <!-- append-only -->
## Resolution          <!-- immutable after status=resolved -->
## Deferral            <!-- if deferred -->
```

## Risk-Acceptance Override Record

```markdown
## Override: OQ-NNN blocking M<X>

**Date:** <date>
**Decided by:** <authority>
**Rationale:** why proceed now
**Mitigation:** risk reduction measures
**Trigger to stop:** condition that forces pausing
**OQ status at override:** open | investigating
```

## Triage Cadence

| When | Action |
|------|--------|
| Start of iteration planning | Review `open` OQs; assign owners |
| End of iteration | Resolve or defer `investigating` OQs |
| Before milestone review | Zero blocking OQs (or override in place) |
| Before tracker export | Final audit; regenerate index |

## Tracker Export (Phase 8)

Create tracker-side artifacts from plan. Record plan↔tracker ID mapping in `tracker-config.md`.

**GitLab:** `glab issue create`, use milestones and labels, set blocks via issue links.
**GitHub:** `gh issue create`, use milestones, labels, and task lists or issue deps.
**basic-memory:** notes under `projects/<project>/issues/` and `.../open-questions/`.

## Agent Templates (in `agents/` subfolder)

- `iteration-reviewer.md` — iteration critique
- `milestone-reviewer.md` — milestone critique
- `AGENTS-template.md` — copy into project's `planning/AGENTS.md`

## Success Criteria

| Metric | Target |
|--------|--------|
| Every milestone has current review `ready` or `ready-with-override` | 100% |
| Every iteration has current review `pass` or `pass-with-concerns` | 100% |
| Bidirectional OQ ↔ issue links | 100% |
| Every blocking OQ resolved, deferred, or overridden | 100% |
| Issue IDs globally unique, never reused | 100% |

## Common Pitfalls

| Pitfall | Fix |
|---------|-----|
| Proposal still changing | Stop; stabilize first |
| Iteration too large | Split it |
| Revision loop not converging | Raise an OQ; the ambiguity is real |
| Index drift from OQ files | Regenerate; don't hand-edit |
| Silently skipping reviews to start early | Use risk-acceptance override instead |
| Reused issue IDs | Never. Use `04a`/`04b` for splits, retire removed IDs |

**Full Details:** Standard Procedure (comprehensive 8-phase methodology with templates, agent prompts, and enforcement rules).
