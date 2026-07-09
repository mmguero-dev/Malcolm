# SOPs

This directory contains Standard Operating Procedures used by this fork.
Two categories live side-by-side and follow different update rules.

## Local conventions (this fork)

These layer on top of the vendored SOPs **without modifying their
(read-only) bodies** — a re-vendor from the hub won't clobber them.

- **Planning-tree location.** The `hierarchical-initiative-planning` and
  `research-and-proposal-authoring` SOPs describe initiative planning trees
  as living under a `planning/` directory. **In this fork they live under
  `docs/ai-integration/<slug>/` instead.** Wherever a vendored SOP says
  `planning/<slug>/`, read it as `docs/ai-integration/<slug>/` here.
  Current example: `docs/ai-integration/prop-langgraph-0513-langgraph-migration/`.

## Vendored SOPs (read-only — edit upstream)

The following SOPs are vendored from the AIGENTIC hub's ai-brain knowledge
base. **Treat these as read-only copies** — make changes in the upstream
source and re-bundle here.

- `research-and-proposal-authoring/` — SOP for authoring research notes
  and proposals (multi-agent dispatch, proposal template, case studies).
- `hierarchical-initiative-planning/` — SOP for milestone/iteration
  decomposition with sizing heuristics and reviewer agents.
- `case-study-capture/` — SOP for capturing retrospective case studies
  from completed initiatives (template, agents, CHANGELOG).
- `multi-agent-iteration-execution/` — Execution-time companion to
  `hierarchical-initiative-planning`. Describes how to fan one planned
  iteration's issues across worktree-isolated subagents (round-based
  dependency-respecting execution, inline planning-doc updates,
  recap-to-user handoff). **Authored in-fork** 2026-06-05 during
  `prop-langgraph-0513/M1-I1` execution; promoted upstream and re-vendored
  here on 2026-06-09. Canonical home is now
  `_hub/ai-brain/meta/procedures/multi-agent-iteration-execution/`.

**Provenance:**

- **Source:** `_hub/ai-brain/meta/procedures/` in the AIGENTIC workspace
  (`gitlab.skynet:AIGENTIC/ai-brain`)
- **Initial bundle** (`research-and-proposal-authoring`,
  `hierarchical-initiative-planning`, `case-study-capture`):
  bundled from commit `4e30312` (2026-05-05); shipped 2026-05-13.
- **`multi-agent-iteration-execution` v1.0**: promoted upstream from this
  fork on 2026-06-09 and re-vendored same-day. Re-bundle from upstream
  when v1.1+ ships.

These SOPs are currently distributed as a one-shot bundle. A
Quarto-published docs site is planned as the long-term distribution
mechanism. Until then, re-bundle from the source repo when updates are
needed.

## Project-originated SOPs (edit here)

*Currently none.* When a fork-specific execution pattern accumulates
enough that it warrants its own SOP, author it under this directory and
list it in this section. After 2–3 executions across different
initiatives the SOP becomes a candidate for upstreaming via the same
`gitlab.skynet:AIGENTIC/ai-brain` re-bundling flow as the vendored SOPs.

Past project-originated SOPs that have been upstreamed:

- `multi-agent-iteration-execution/` — authored 2026-06-05;
  promoted upstream 2026-06-09 (single execution; promoted early because
  the patterns are general-purpose, not fork-specific). Now listed under
  **Vendored SOPs** above.

## Folder layout (both categories)

Each SOP folder typically contains:

- `Standard Procedure.md` — the full procedure
- `Quick Reference.md` — condensed cheat-sheet
- `CHANGELOG.md` — version history
- `agents/` — reusable agent prompt templates (where applicable)
- `case-studies/` — retrospective case studies (where applicable)
