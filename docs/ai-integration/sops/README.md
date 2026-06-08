# SOPs

This directory contains Standard Operating Procedures used by this fork.
Two categories live side-by-side and follow different update rules.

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

**Provenance for vendored SOPs:**

- **Source:** `_hub/ai-brain/meta/procedures/` in the AIGENTIC workspace
  (`gitlab.skynet:AIGENTIC/ai-brain`)
- **Bundled from commit:** `4e30312` (2026-05-05)
- **Shipped:** 2026-05-13

These SOPs are currently distributed as a one-shot bundle. A
Quarto-published docs site is planned as the long-term distribution
mechanism. Until then, re-bundle from the source repo when updates are
needed.

## Project-originated SOPs (edit here)

The following SOPs were authored in this fork to capture patterns that
emerged during execution. They live here as their canonical source until
they are upstreamed to the AIGENTIC hub. **Edit these in-place; bump the
version in the SOP's `CHANGELOG.md` for each change.**

- `multi-agent-iteration-execution/` — Execution-time companion to
  `hierarchical-initiative-planning`. Describes how to fan one planned
  iteration's issues across worktree-isolated subagents (round-based
  dependency-respecting execution, inline planning-doc updates,
  recap-to-user handoff). Authored 2026-06-05 during
  `prop-langgraph-0513/M1-I1` execution.

When a project-originated SOP stabilizes (typically after 2–3 executions
across different initiatives), it becomes a candidate for upstreaming.
The upstream path is the same `gitlab.skynet:AIGENTIC/ai-brain`
re-bundling flow as the vendored SOPs.

## Folder layout (both categories)

Each SOP folder typically contains:

- `Standard Procedure.md` — the full procedure
- `Quick Reference.md` — condensed cheat-sheet
- `CHANGELOG.md` — version history
- `agents/` — reusable agent prompt templates (where applicable)
- `case-studies/` — retrospective case studies (where applicable)
