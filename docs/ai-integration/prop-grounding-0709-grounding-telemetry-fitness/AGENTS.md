# prop-grounding-0709-grounding-telemetry-fitness Planning Workflow

This directory follows the AIGENTIC **hierarchical-initiative-planning** SOP version
`1.3` (recorded in `tracker-config.md` at planning-tree creation; never changed
afterward without explicit migration).

See `docs/ai-integration/sops/hierarchical-initiative-planning/Standard Procedure.md`
for the full SOP.

## Hierarchy

```
Milestones > Iteration Cycles > Issues
```

**Issue ID format:** `M<milestone>-I<iteration>-<sequential>` (e.g., `M1-I1-01`). IDs
are never reused.

## Directory Structure

```
prop-grounding-0709-grounding-telemetry-fitness/
  AGENTS.md                     # This file
  milestone-index.md            # Master status dashboard
  tracker-config.md             # Tracker choice + project label scan
  labels.md                     # Effective labels for this initiative
  open-questions/
    index.md                    # Auto-generated dashboard
    OQ-NNN-<slug>.md
    resolved/ · deferred/
  M<X>-<name>/
    iteration-<N>-<name>.md
    review-iteration-<N>-<name>.md  (+ -r<round>.md archives)
    review-milestone.md
    risk-acceptance-log.md          # If any overrides exist
```

## Planning Status Lifecycle

`not-started` → `in-progress` → `cycles-defined` → `reviews-complete` → `ready`
(or `ready-with-override`).

## Review Workflow

Every iteration and every milestone gets a critical subagent review before advancing.

- **Iteration:** `pass` | `pass-with-concerns` | `needs-revision`
- **Milestone:** `ready` | `ready-with-override` | `needs-iteration-revision` | `needs-restructuring`

When revised after review, archive the existing review as `...-r<round>.md` with a
`**Superseded by:**` header before writing the new review.

## Open Questions — Rules

**Questions are never deleted.** States: `open` → `investigating` → `resolved` (or
`→ deferred`, both terminal). **Bidirectional linking is mandatory** — every issue
referencing an OQ lists it in **Open Questions**; every OQ lists blocked issues in
`blocks-issues` (and milestones in `blocks-milestones`). A milestone cannot advance to
`ready` with unresolved blocking OQs except via a **risk-acceptance override** →
`ready-with-override`. Regenerate `open-questions/index.md` from the files; never
hand-edit it.

## Tracker

See `tracker-config.md` — currently `plan-tree-only` (Phase 8 export deferred).

## Documentation Review During Planning (mandatory, per SOP v1.1+)

Before drafting any iteration/issue, search existing docs (`docs/adr/`,
`docs/proposals/`, component `AGENTS.md`, the two sibling plan trees) and **cite any
influencing source as an anchored permalink** in the issue `Notes` field:
`github.inl.gov:SMART/malcolm@<short-sha>:<path>[:L<start>-L<end>]`. Anchoring captures
the form-at-time-of-reference so a future reader can verify the planning. The
iteration-reviewer (dim #15) and milestone-reviewer (dim #13) enforce this.

## Contributing to This Plan

1. Read this file and the SOP. 2. Work one milestone at a time. 3. Follow the SOP
templates for new issues/iterations. 4. On ambiguity, raise an OQ — don't resolve
inline. 5. Never advance a milestone to `ready` with unresolved blocking OQs unless an
override exists.
