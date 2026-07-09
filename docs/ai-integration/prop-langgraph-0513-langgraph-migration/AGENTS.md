# prop-langgraph-0513-langgraph-migration Planning Workflow

This directory follows the AIGENTIC **hierarchical-initiative-planning** SOP version `1.3` (recorded in `tracker-config.md` at planning-tree creation; never changed afterward without explicit migration).

See `docs/ai-integration/sops/hierarchical-initiative-planning/Standard Procedure.md` (in-repo copy) for the full SOP and the upstream basic-memory path `basic-memory://meta/procedures/hierarchical-initiative-planning/standard-procedure` for the authoritative source.

> **Location convention (this fork):** the vendored planning SOPs place initiative trees under `planning/<slug>/`. This fork keeps them under `docs/ai-integration/<slug>/` instead — this tree lives at `docs/ai-integration/prop-langgraph-0513-langgraph-migration/`. See `docs/ai-integration/sops/README.md` § *Local conventions* for the fork-wide statement.

**Execution-time SOP**: when an iteration is ready to implement, follow `docs/ai-integration/sops/multi-agent-iteration-execution/Standard Procedure.md` (project-originated, v1.0+). It defines the worktree etiquette, round-based fan-out, subagent-prompt template, planning-doc update pattern, and recap-to-user handoff used by this initiative. The M1-I1 execution at 2026-06-05 was the SOP's first invocation; its patterns are direct codifications of what worked there.

**Upstream proposal**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md` (Stable, stabilized 2026-05-13). The proposal is frozen for this planning effort; any changes to it after this point are tracked via supersession patches at `docs/ai-integration/proposals/prop-langgraph-0513/supersession-patches.md`.

## Hierarchy

```
Milestones > Iteration Cycles > Issues
```

**Issue ID format:** `M<milestone>-I<iteration>-<sequential>` (e.g., `M1-I1-01`). IDs are never reused.

## Directory Structure

```
docs/ai-integration/prop-langgraph-0513-langgraph-migration/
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

Agent prompt templates: `docs/ai-integration/sops/hierarchical-initiative-planning/agents/iteration-reviewer.md` and `.../milestone-reviewer.md`.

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

See `labels.md`. The label scan in Phase 1 found only GitHub-default labels on `github.inl.gov:SMART/malcolm`; the initiative uses the SOP minimum set plus initiative-specific extensions (`langgraph`, `mcp`, `flask-api`, `audit`, `hitl`, `checkpointer`, `model-routing`, `benchmark`, `supersession`, `breaking-change`).

## Tracker

See `tracker-config.md`. **Tracker is `plan-tree-only`** for this initiative — Phase 8 (export) is deferred indefinitely. All issues and OQs live as markdown files in this tree. If a tracker is later chosen, the `tracker:` field in `tracker-config.md` is updated and Phase 8 is re-run.

## Contributing to This Plan

1. Read this file and the SOP.
2. Work one milestone at a time.
3. For new issues or iterations, follow the templates in the SOP.
4. If you hit an ambiguity, raise an OQ — do not resolve inline.
5. Never advance a milestone to `ready` with unresolved blocking OQs unless an override exists.

## Documentation Review During Planning (mandatory, per SOP v1.1+)

Before drafting any iteration or issue, **search the project's existing documentation for content relevant to the work being planned**. Sources to scan:

- `docs/ai-integration/AI_BRANCH_OVERVIEW.md`, `docs/ai-integration/malcolm-ai-integration.md` — AI integration narrative + March 2026 history
- `docs/ai-integration/proposals/prop-langgraph-0513/` — the proposal's own audit report, research notes, and supersession patches (binding context)
- `docs/ai-integration/use-cases/` — captured use-case discussions (e.g., dashboard widget context)
- `api/project/ai/` — current code being migrated (read-only reference during planning)
- `docs/ai-integration/sops/` — SOP suite (this one + research-and-proposal-authoring + case-study-capture)
- Upstream Malcolm docs (`docs/`) — for tool/component contracts the migration must preserve

If the planning is influenced by anything found, **cite the source as an anchored permalink** (commit-SHA-pinned for repo files) in the issue's `Notes` field or the iteration's preamble. The iteration-reviewer (dimension #15) and milestone-reviewer (dimension #13) enforce this.

### Permalink format (in-repo, this fork)

```
github.inl.gov:SMART/malcolm@<short-sha>:<path>[:L<start>-L<end>]
```

Example:

```
github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L195-L253
```

For basic-memory notes, use `basic-memory://<permalink>`. For external web sources, `<url> (retrieved YYYY-MM-DD)`.
