---
title: Proposal Template
type: document-template
permalink: meta/procedures/research-and-proposal-authoring/proposal-template
version: 1.2
tags:
- template
- proposal
- research-and-proposal-authoring
---

# Proposal Template (v1.0)

This is the canonical proposal template enforced by the `research-and-proposal-authoring` SOP. Copy the section starting at the horizontal rule below into `<project>/docs/proposals/<descriptive-name>-<MM-DD-YYYY>.md` and substitute the placeholder values.

**Mandatory fields**: Date, Status, Branch, Slug, SOP version. Phase headers must be slug-prefixed.

**Optional sections**: Architecture (only for design proposals), Motivating Examples (highly recommended), Phase 0 Aigentic Workflow Pattern (only for proposals expected to span multiple worktrees), Open Questions (omit if empty).

**Format conventions**:

- Slug-prefixed phase headers: `## <slug>/P1: Foundation`
- Cross-proposal references: `<other-slug>/<their-section>` — never bare `Phase N`
- Path:line citations for every boundary claim: `path/to/file.md:123`
- Anchored permalinks for every cited binding decision: `gitlab.skynet:AIGENTIC/<repo>@<short-sha>:<path>`

---

# Proposal: {{Title}}

**Date**: {{YYYY-MM-DD}}
**Status**: Draft
**Branch**: not yet started
**Slug**: `{{prop-<short>-<MMDD>}}`
**SOP version**: research-and-proposal-authoring v{{X.Y}} <!-- record the SOP version
this proposal was authored against. If the proposal predates the SOP entirely or
has been retroactively dogfooded against a newer version, record both: e.g.,
`v1.0 (authored); v1.1 dogfood retroactively applied 2026-05-05`. The
Retroactive-Application Sub-Procedure (Standard Procedure.md) covers this case. -->

## Background

{{One to three paragraphs. What problem prompted this proposal? What is the current state? Why now?}}

### What this is *not*

{{Bulleted list. The negative scope. Two to four bullets. Prevents readers from inferring scope you didn't intend.}}

- Not a {{counterexample 1}}
- Not a {{counterexample 2}}

## Motivating examples

{{Highly recommended. A compact table or list of concrete failures the proposal addresses, paired with what behavior the proposal would produce instead. This section makes abstract proposals concrete and is the single best filter for whether the proposal is needed.}}

| Failure mode | Today | With this proposal |
|---|---|---|
| {{example 1}} | {{current behavior}} | {{proposed behavior}} |
| {{example 2}} | {{current behavior}} | {{proposed behavior}} |

## Goals and non-goals

**Goals**:
1. {{specific, verifiable goal 1}}
2. {{specific, verifiable goal 2}}

**Non-goals**:
- {{specific exclusion 1}} — {{why excluded}}
- {{specific exclusion 2}} — {{why excluded}}

## Architecture

{{Optional — only for design proposals. ASCII diagram, layered table, or data-flow description. Omit if the proposal is process-only or refactoring-only.}}

## Cross-cutting integration points

{{Required if the proposal touches systems shared with other components, projects, or proposals. Lists every integration point that has multiple consumers OR multiple producers. Each entry must be specific enough that a downstream planner can derive a milestone-level dependency from it. Omit if the proposal is genuinely self-contained — but be honest; most proposals have at least one cross-cutting point.}}

| Integration point | Consumers | Producers | Constraints |
|---|---|---|---|
| {{e.g., Vault path schema `ml/<component>/<purpose>`}} | {{LiteLLM, Langfuse, MLflow ESO components}} | {{Vault admin}} | {{must agree on schema before drafting any ESO component}} |
| {{e.g., Traefik IngressRoute domain set}} | {{every ML UI}} | {{`clusterbase-schema.cue` PortRegistry, `mythos-cluster-domains.cue`}} | {{must be registered before TLS certs issue}} |
| {{e.g., Keycloak realm}} | {{every UI needing SSO}} | {{Keycloak admin}} | {{single artifact, multiple consumers — order before SSO themes}} |

The Phase 6 ML proposal originated this section pattern (P6-F6) — a slot was needed for cross-cutting deps that don't fit Architecture, Phases, or Risks.

---

## Phase 0: Aigentic workflow pattern

{{Optional — include only if the proposal will be implemented across multiple worktrees or by multiple subagent roles. For small proposals (<3 days, single worktree), omit and proceed to Phase 1.}}

### 0.1 Worktree strategy

| Worktree | Branch | Scope |
|---|---|---|
| `../{{slug}}-{{phase-slug}}` | `{{slug}}/{{phase-slug}}` | {{phases covered}} |

### 0.2 Subagent roles

| Role | Agent type | Responsibility | Context budget |
|---|---|---|---|
| Researcher | general-purpose | {{specific scope}} | {{budget}} |
| Implementer | {{type}} | {{specific scope}} | {{budget}} |
| Validator | {{type}} | {{specific scope}} | {{budget}} |

---

## {{slug}}/P1: {{Phase 1 Name}}

**Effort**: {{XS|S|M|L|XL}} — {{hrs or days}}.

### {{slug}}/P1.1 {{Subsection name}}

{{Description, code blocks, file paths, deliverables.}}

### {{slug}}/P1.2 {{Subsection name}}

{{...}}

### Deliverables

- [ ] {{Deliverable 1}}
- [ ] {{Deliverable 2}}

---

## {{slug}}/P2: {{Phase 2 Name}}

{{Same shape as P1.}}

---

## {{slug}}/PN: {{Phase N Name}}

{{Continue for as many phases as needed. Keep phase headers slug-prefixed throughout.}}

---

## Overlap with sibling proposals

{{Required if any sibling proposal touches adjacent territory. Lists every tool/file/concept the proposal proposes and where ownership lies. Every "X is owned by [other]" claim cites path:line.}}

### Boundary statement

{{One paragraph. The crisp boundary between this proposal and its closest sibling.}}

### Overlap matrix

| Tool / concept | This proposal | Sibling proposal | Resolution |
|---|---|---|---|
| {{tool 1}} | `{{slug}}/P1.1` | `{{other-slug}}/§N.M` ({{path/to/file.md:LINE}}) | {{verdict}} |

### Action items (post-audit)

{{Filled by Phase 7. List of supersession patches, sequencing requirements, and unresolved boundary questions.}}

---

## Implementation summary

| Phase | Effort | Tier | Blocks | Blocked by |
|---|---|---|---|---|
| P1 | {{Xd}} | {{1|2|3}} | {{phase IDs}} | {{phase IDs or none}} |
| P2 | {{Xd}} | {{1|2|3}} | {{phase IDs}} | {{phase IDs or none}} |
| **Total** | {{Xd}} | | | |

## Risks

| Risk | Mitigation |
|---|---|
| {{risk 1}} | {{mitigation}} |
| {{risk 2}} | {{mitigation}} |

## Success criteria

1. {{measurable success criterion 1}}
2. {{measurable success criterion 2}}

## Open questions

{{Track unresolved decisions here. Each gets a one-line description; the resolution discussion happens in basic-memory or in the downstream planning SOP's OQ machinery.}}

- {{question 1}} — {{leaning, if any}}
- {{question 2}}

## Tracking notes

**Research backing**: `basic-memory://projects/<project>/research/<research-permalink>`

**Slug registry entry**: `<project>/docs/proposals/SLUGS.md` — `prop-<short>-<MMDD>`

**Related proposals**:
- [{{Sibling Proposal Title}}](./{{sibling-filename}}.md) — {{relationship}}

**Related ADRs**:
- [{{ADR-NNN Title}}](../adr/{{NNN-slug}}.md) — {{relationship}}

---

## Revision history (filled as proposal evolves)

{{Append-only section. Phase 7 revisions add an entry here. Format below.}}

### Revision YYYY-MM-DD

{{What changed and why. Bulleted. Reference findings (F1, F2, ...) from the audit if applicable.}}

- {{change 1}}
- {{change 2}}
