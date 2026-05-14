# Standard Operating Procedures — Index

This directory holds **standard operating procedures** for working in the Malcolm AI integration fork. Each SOP is a multi-phase, multi-agent procedure that takes some recurring kind of work and structures it.

Each SOP lives in its own subdirectory. The subdirectory name is the SOP's slug. Inside, an `README.md` describes the SOP and individual phase documents define the procedure.

## Catalog

| SOP slug | Version | Status | Purpose | Entry point |
|---|---|---|---|---|
| [new-idea-investigation](new-idea-investigation/) | 0.1 | draft | Take a fuzzy idea from a human, run multi-agent research, produce a proposal and an actionable implementation guide. | [`new-idea-investigation/README.md`](new-idea-investigation/README.md) |

## Status values

- **draft** — first version, expect revisions after first real use.
- **stable** — used to completion at least once; minor revisions only.
- **deprecated** — superseded by another SOP; kept for context. Link the replacement in the SOP's own README.

## Versioning

SOPs use `<major>.<minor>` versioning:

- **Minor bump** for clarifications, anti-pattern additions, agent-prompt tuning, template polish — anything that doesn't change the procedure or its outputs.
- **Major bump** when a phase is added, removed, reordered, or its output contract changes — anything that would break artifacts produced under the previous version.

Every artifact produced by an SOP records the SOP slug + version that produced it (see the metadata schema below). When an SOP majors, prior artifacts retain their version stamp; rerunning the SOP on the same investigation produces a new artifact carrying the new version.

## Layout

```
SOP/
├── README.md                          # this file — catalog of SOPs
└── <sop-slug>/
    ├── README.md                      # SOP overview, when to use, layout, invocation
    ├── phase-N-<name>.md              # one file per phase
    └── templates/                     # output templates the SOP's phases produce
        └── ...
```

## Metadata schema (artifacts)

Every artifact produced by any SOP — research notes, proposals, implementation guides, brainstorm summaries — must include this metadata block at the top of the file, immediately after the H1 title:

````markdown
## Metadata

```yaml
sop: <sop-slug>
sop_version: <major>.<minor>
phase: <integer>
slug: <investigation-slug>
created: YYYY-MM-DD
updated: YYYY-MM-DD
model: <model-id>          # e.g. claude-opus-4-7, claude-sonnet-4-6, gpt-5.1
author: agent <agent_id> | human <name>
```
````

Notes for agents producing artifacts:
- `model` is the model running the agent that produced the artifact. If you're running as Claude Code, use the exact model ID from your environment (e.g. `claude-opus-4-7`). For subagent-produced artifacts, use the subagent's model.
- `created` is set on first write; never modify.
- `updated` is the date of the last meaningful edit. Bump it when you append a section, fix a finding, or revise an approach. Don't bump for typo fixes.
- If multiple agents/humans contributed, list them comma-separated in `author`.

## Metadata schema (SOP documents themselves)

Every SOP doc (the SOP's `README.md` and each `phase-N-*.md`) carries this header instead:

````markdown
## Metadata

```yaml
type: sop
sop: <sop-slug>
version: <major>.<minor>
status: draft | stable | deprecated
last_updated: YYYY-MM-DD
maintainer: <name or "fork maintainers">
```
````

Templates inside `<sop-slug>/templates/` ship with the artifact metadata block pre-filled with placeholders — the agent's job is to fill in the placeholder values when copying the template.

## Adding a new SOP

1. Pick a slug. Lowercase, kebab-case, descriptive of *what the SOP produces*, not the topic it operates on. Examples: `new-idea-investigation`, `incident-postmortem`, `dependency-upgrade`.
2. `mkdir docs/ai-integration/SOP/<sop-slug>/`
3. Write `<sop-slug>/README.md` (overview + when to use + layout + invocation).
4. Write one `phase-N-<name>.md` per phase. Each phase doc has: goal, inputs, outputs, what the agent does, tooling, anti-patterns, agent invocation guide, hand-off contract to the next phase.
5. Add templates under `<sop-slug>/templates/` for any artifact types the SOP produces.
6. Add the SOP metadata header to every doc.
7. Add a row to the **Catalog** table above.
8. Commit; let it stabilize through one real run before promoting from `draft` → `stable`.

## Metadata

```yaml
type: sop-index
last_updated: 2026-05-08
maintainer: fork maintainers
```
