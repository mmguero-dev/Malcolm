<!--
Template for a Phase 3 proposal.
Filename: docs/ai-integration/proposals/prop-<slug>/proposal.md
Replace <slug> and all placeholder text. Fill in every field of the Metadata
block. Delete this comment block.
-->

# Proposal — <human-readable title>

## Metadata

```yaml
sop: new-idea-investigation
sop_version: 0.1
phase: 3
slug: <investigation-slug>
status: draft           # draft | approved | superseded | parked | rejected
created: YYYY-MM-DD
updated: YYYY-MM-DD
model: <model-id>       # e.g. claude-opus-4-7
author: agent <agent_id> | human <name>
supersedes: none        # or prop-<other-slug>
```

- **Source research**: [`research/`](research/) (sibling directory in this proposal dir)
- **Spikes** (if any): [`spikes/`](spikes/)

## Summary

≤ 5 bullets. Plain English. A reader who reads only this section should understand what's being proposed and why.

- Bullet 1
- Bullet 2

## Problem statement

One to three paragraphs. The problem this proposal solves, in the language of who feels it. Imported from the Phase 1 brainstorm gate; sharpened by what research revealed.

## Goals & non-goals

**Goals:**
- Goal 1 (observable)
- Goal 2

**Non-goals:**
- Non-goal 1 — and why it's out of scope
- Non-goal 2

## Approach

The chosen approach. Specific enough that the implementation guide can be written from it.

### Architecture

Diagram (ASCII or Mermaid) and/or prose describing components. Mark new / modified / removed.

### Public surface

What changes for the consumer of this code? List exactly:

- API endpoints (method, path, request shape, response shape)
- CLI flags / env vars (name, default, semantics)
- Config fields (file path, key, type, default)
- File formats (path, schema)

### Data flow

For the 1–3 primary use cases, walk through how data/control moves end-to-end after the change. Include the same use case's *current* flow if helpful for contrast.

### Key files

Files this proposal will create, modify, or delete. The implementation guide will use these paths verbatim.

| Path | Action | Purpose |
|---|---|---|
| `api/project/ai/...` | new | ... |
| `api/project/ai/...` | modify | ... |
| `api/project/ai/...` | delete | ... |

## Alternatives considered

### Alternative 1 — <name>

One paragraph describing the alternative. One paragraph saying why it was rejected. Cite a research note if applicable.

### Alternative 2 — <name>

(same shape)

## Trade-offs accepted

What gets worse with this approach? Be specific and quantitative when possible.

- Trade-off 1: concrete description of the regression or constraint
- Trade-off 2

## Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| ... | low/med/high | low/med/high | ... |
| ... | ... | ... | ... |

## Migration & compatibility

- **Existing code touched**: which files / subsystems
- **Breaking change?**: yes / no — if yes, what breaks
- **Backwards-compat shim?**: yes / no — if yes, removal timeline
- **Air-gapped impact**: how operators get the new artifacts; new pull steps; size delta
- **BYOAPI impact**: any change to cloud-API users
- **Data migration**: schema changes, index renames, file moves

## Validation plan

How we know this is implemented correctly. Each Phase 1 success criterion → an observable check.

| Success criterion | Validation check |
|---|---|
| Criterion from Phase 1 | Concrete check (test name, manual procedure, metric) |
| ... | ... |

Performance regressions to watch for: ...

## Open questions

| Question | Default if unresolved | Revisit when |
|---|---|---|
| Question 1 | ... | ... |

## References

- Research notes: [`research/index.md`](research/index.md) and the individual notes it links
- Prior planning: `../../AI_BRANCH_OVERVIEW.md`, `../../malcolm-ai-integration.md`, `../../onboarding-05-08-2026.md`
- External: [Title](URL)
