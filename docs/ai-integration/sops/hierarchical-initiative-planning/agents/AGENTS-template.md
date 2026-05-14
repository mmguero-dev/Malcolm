---
name: agents-template
description: Template to copy into a project's planning/AGENTS.md as an in-repo workflow guide.
type: document-template
permalink: meta/procedures/hierarchical-initiative-planning/agents/agents-template
version: 1.1
tags:
- template
- planning
- in-repo-guide
---

# AGENTS Template

Copy this file into `<project>/planning/AGENTS.md` when initializing a new initiative's planning tree (Phase 2 of the SOP). Substitute `<initiative-name>` and any project-specific details.

The rest of this file IS the template to copy — contents between the lines.

---

# <initiative-name> Planning Workflow

This directory follows the AIGENTIC **hierarchical-initiative-planning** SOP version `<sop-version-X.Y>` (recorded in `tracker-config.md` at planning-tree creation; never changed afterward without explicit migration).

See `basic-memory://meta/procedures/hierarchical-initiative-planning/standard-procedure` for the full SOP and `basic-memory://meta/procedures/hierarchical-initiative-planning/changelog` for version history.

## Hierarchy

```
Milestones > Iteration Cycles > Issues
```

**Issue ID format:** `M<milestone>-I<iteration>-<sequential>` (e.g., `M1-I1-01`). IDs are never reused.

## Directory Structure

```
planning/
  AGENTS.md                     # This file
  milestone-index.md            # Master status dashboard
  tracker-config.md             # Tracker choice + project label scan
  labels.md                     # Effective labels for this initiative
  open-questions/
    index.md                    # Auto-generated dashboard
    OQ-NNN-<slug>.md
    resolved/
    deferred/
  M<X>-<name>/
    iteration-<N>-<name>.md
    review-iteration-<N>-<name>.md
    review-iteration-<N>-<name>-r<round>.md   # Archived review rounds
    review-milestone.md
    risk-acceptance-log.md                     # If any overrides exist
```

## Planning Status Lifecycle

Tracked in `milestone-index.md`:

1. `not-started` → 2. `in-progress` → 3. `cycles-defined` → 4. `reviews-complete` → 5. `ready` (or `ready-with-override`)

## Review Workflow

Every iteration and every milestone gets a critical review by a subagent before advancing. Review verdicts:

- **Iteration:** `pass` | `pass-with-concerns` | `needs-revision`
- **Milestone:** `ready` | `ready-with-override` | `needs-iteration-revision` | `needs-restructuring`

When an iteration/milestone is revised after review, archive the existing review as `...-r<round>.md` with a `**Superseded by:**` header before writing the new review. Full audit trail is preserved.

Agent prompt templates: `basic-memory://meta/procedures/hierarchical-initiative-planning/agents/iteration-reviewer` and `.../milestone-reviewer`.

## Open Questions — Rules

**Questions are never deleted.** They transition through states and are preserved as files.

**States:** `open` → `investigating` → `resolved` (or `→ deferred`, both terminal).

**Bidirectional linking is mandatory:**
- Every issue referencing an OQ lists it in its **Open Questions** field.
- Every OQ lists its blocked issues in frontmatter `blocks-issues`.
- Every OQ blocking a full milestone lists it in `blocks-milestones`.

**Gating rule:** a milestone cannot advance to `ready` while it has unresolved blocking OQs. The only path past this is a **risk-acceptance override** recorded in the milestone's `risk-acceptance-log.md`, which puts the milestone in `ready-with-override`.

When an OQ is resolved or deferred, move its file into `open-questions/resolved/` or `open-questions/deferred/`. Regenerate `open-questions/index.md` from the files; do not hand-edit it.

## Labels

See `labels.md`. Project-specific labels were discovered during Phase 1 intake and merged with the generic minimum set.

## Tracker

See `tracker-config.md` for the chosen tracker (`gitlab | github | basic-memory`) and any plan↔tracker ID mapping once Phase 8 (export) is complete.

## Contributing to This Plan

1. Read this file and the SOP.
2. Work one milestone at a time.
3. For new issues or iterations, follow the templates in the SOP.
4. If you hit an ambiguity, raise an OQ — do not resolve inline.
5. Never advance a milestone to `ready` with unresolved blocking OQs unless an override exists.

## Documentation Review During Planning (mandatory, per SOP v1.1+)

Before drafting any iteration or issue, **search the project's existing documentation for content relevant to the work being planned**. Sources to scan:

- `docs/{category}/{component}/AGENTS.md` — per-component contracts
- `docs/adr/` — architectural decisions (binding rules)
- `docs/certificates/`, `docs/infrastructure/`, etc. — cross-cutting standards
- `docs/proposals/` — recently merged proposals that may contain binding patterns
- `docs/procedures/` — operational SOPs
- basic-memory `projects/<project>/{plans,reviews,research,incidents}/` — historical context

If the planning is influenced by anything found, **cite the source as an anchored permalink** in the issue's `Notes` field (or in the iteration's preamble for cross-cutting references). The permalink must capture the *form-at-time-of-reference*.

### Permalink format

| Source type | Format | Example |
|---|---|---|
| In-repo (current project) | `<git-host>:<group>/<repo>@<short-sha>:<path>[:L<start>-L<end>]` | `gitlab.skynet:AIGENTIC/<project>@<sha>:docs/...md:L72-L129` |
| In-repo (other project) | `<git-host>:<group>/<repo>@<short-sha>:<path>` | `gitlab.skynet:AIGENTIC/<sister-repo>@<sha>:<path>` |
| basic-memory note | `basic-memory://<permalink>` | `basic-memory://meta/procedures/.../standard-procedure` |
| Web (external) | `<url> (retrieved YYYY-MM-DD)` | `https://example.com/docs (retrieved YYYY-MM-DD)` |

### Why this matters

A planning artifact can outlive the documentation it cites. If a doc is rewritten between when an iteration was planned and when it executes, an unanchored reference becomes ambiguous (or actively misleading). Anchoring lets a future reader retrieve the exact document state the planner was reasoning against. The iteration-reviewer (dimension #15) and milestone-reviewer (dimension #13) agent prompts enforce this rule.
