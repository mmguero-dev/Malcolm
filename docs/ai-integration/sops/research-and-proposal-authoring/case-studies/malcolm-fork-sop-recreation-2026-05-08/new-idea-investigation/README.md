# SOP — New Idea Investigation

## Metadata

```yaml
type: sop
sop: new-idea-investigation
version: 0.1
status: draft
last_updated: 2026-05-08
maintainer: fork maintainers
```

A standardized, multi-phase procedure for taking a fuzzy idea to a concrete, actionable implementation guide. Designed to be executed by an LLM agent (Claude Code) with a human-in-the-loop at each phase gate.

## When to use

- Replacing or rearchitecting a major subsystem (e.g. swap the hand-rolled agent loop for LangChain/LangGraph).
- Adding a substantial new feature that touches multiple files or services.
- Evaluating whether to adopt a new library, framework, or external service.
- Resolving a divergence between the planning docs and reality (see `../../onboarding-05-08-2026.md` §2.14).

**Don't use this SOP for**: bug fixes, doc updates, small refactors, dependency bumps, or any task where the path to "done" is already obvious.

## The four phases

```
┌────────────────────┐    ┌────────────────────┐    ┌────────────────────┐    ┌──────────────────────┐
│  1. Brainstorm     │ →  │  2. Research       │ →  │  3. Proposal       │ →  │  4. Implementation   │
│  (human ↔ agent)   │    │  (parallel agents) │    │  (synthesis)       │    │  (atomic breakdown)  │
└────────────────────┘    └────────────────────┘    └────────────────────┘    └──────────────────────┘
        │                         │                          │                          │
        ▼                         ▼                          ▼                          ▼
  agreed scope            proposals/prop-<slug>/     proposals/prop-<slug>/    proposals/prop-<slug>/
  + slug                    research/*.md +             proposal.md             implementation.md
                            (optional) spikes/
        │                         │                          │                          │
        └─[gate: scope OK?]───────┴─[gate: research OK?]─────┴─[gate: proposal OK?]─────┘
                                                                                        │
                                                                                        ▼
                                                                                  human executes
                                                                                  (or delegates)
```

Each phase is documented in its own file:

| File | Phase | Inputs | Output |
|---|---|---|---|
| [`phase-1-brainstorm.md`](phase-1-brainstorm.md) | Brainstorm | Free-form idea from human | Agreed-upon goal + slug + non-goals |
| [`phase-2-research.md`](phase-2-research.md) | Research | Phase 1 output | `proposals/prop-<slug>/research/index.md` + topic notes (+ optional `spikes/`) |
| [`phase-3-proposal.md`](phase-3-proposal.md) | Proposal | Phase 1 + Phase 2 outputs | `proposals/prop-<slug>/proposal.md` |
| [`phase-4-implementation.md`](phase-4-implementation.md) | Implementation guide | Phase 3 output | `proposals/prop-<slug>/implementation.md` |

## File layout (per investigation)

Every artifact for a single investigation lives under one directory, keyed by slug:

```
docs/ai-integration/proposals/
└── prop-<slug>/                   # one dir per investigation
    ├── proposal.md                # Phase 3 output
    ├── implementation.md          # Phase 4 output
    ├── research/                  # Phase 2 output
    │   ├── index.md               # synthesis + thread links + approach candidates
    │   ├── 01-<topic>.md          # individual research notes
    │   ├── 02-<topic>.md
    │   └── ...
    └── spikes/                    # optional — Phase 2/3 throwaway exploration code
        └── <spike-name>/
            ├── README.md          # what was tested, what the result was
            └── ...                # spike-local files
```

The SOP's own files (this directory and its phase docs) live in `docs/ai-integration/SOP/new-idea-investigation/`.

## Phase gates (human checkpoints)

Phases never roll forward automatically. The agent stops and asks the human at each `─[gate]─`:

- **After Phase 1**: agent presents the agreed scope/slug. Human approves before research kicks off.
- **After Phase 2**: agent presents the research index. Human can ask follow-up research questions or proceed.
- **After Phase 3**: agent presents the proposal. Human approves the chosen approach before the breakdown phase.
- **After Phase 4**: agent presents the task list. Human decides whether to start executing tasks, delegate, or revise.

A gate failure means: re-enter the same phase with revised inputs, not abandon the SOP.

## Slug rules

- Lowercase, kebab-case, ≤ 40 chars.
- Derived from the agreed goal, not the original idea (slug is settled in Phase 1).
- Examples: `langchain-langgraph-migration`, `arkime-mcp-sidecar`, `investigation-ir-opensearch`.
- Once chosen, used everywhere: `proposals/prop-<slug>/`, branch names if applicable.

## Metadata in artifacts

Every artifact this SOP produces (research notes, proposals, implementation guides, spike READMEs) **must** include the standard metadata block at the top of the file. See the [SOP catalog](../README.md#metadata-schema-artifacts) for the schema. The relevant fields:

- `sop: new-idea-investigation`
- `sop_version: 0.1` (whatever this SOP's version is at time of artifact creation — check the metadata header of this README)
- `phase: <1|2|3|4>` (which phase produced the artifact)
- `slug: <investigation-slug>`
- `created: YYYY-MM-DD`
- `updated: YYYY-MM-DD`
- `model: <model-id>` (the model running the agent)
- `author: agent <agent_id> | human <name>`

Templates under `templates/` ship with this block pre-filled with placeholders; the agent's job is to fill in the real values when copying the template.

## How to invoke (agent-facing)

When a human says **"run the SOP on idea X"** or **"start a new investigation"**:

1. Read this README.
2. Begin **Phase 1** by reading `phase-1-brainstorm.md` and following its agent invocation guide.
3. After Phase 1's gate passes, proceed to `phase-2-research.md`. Continue until Phase 4 is complete.
4. Treat each phase doc as authoritative for what to produce, what tools to use, and what quality bar to meet.

When a human says **"continue the SOP"** or **"run phase N"**:

1. Read the relevant phase file.
2. Locate any prior outputs for the active investigation under `proposals/prop-<slug>/`.
3. Run the requested phase against those inputs.

## Principles

- **One investigation, one slug, one proposal directory.** Don't fork; revise in place.
- **Research is cheap, opinions are expensive.** Phase 2 should produce more material than ends up in the proposal — over-collect, then synthesize.
- **Proposals commit to one approach, but cite alternatives.** Phase 3 is where the agent picks; it must show its work.
- **Implementation guides are atomic enough to delegate.** Phase 4 task units should each fit in one Claude session.
- **Human gates are non-negotiable.** Even if the agent is confident, never roll forward through a checkpoint silently.
- **Spikes are snapshots, not code.** Optional exploration code lives in `spikes/` and is allowed to rot once the proposal is approved. Main code never imports from `proposals/`.

## Index

Active and completed investigations are tracked in [`../../proposals/README.md`](../../proposals/README.md).
