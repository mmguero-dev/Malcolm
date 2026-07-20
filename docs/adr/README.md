# Architecture Decision Records (ADRs)

This directory holds Architecture Decision Records for the SMART/Malcolm fork
on the `langchain-poc` branch.

## Format convention

ADRs in this tree follow the **MADR** (Markdown Architectural Decision
Records) convention — see the spec at <https://adr.github.io/madr/>. MADR is
the de-facto standard for Markdown-based ADRs in the Python community and the
broader OSS ecosystem; using it means external readers (and tooling like
`adr-tools`, `log4brains`, etc.) can interpret these records without
project-specific glue.

Each ADR is one self-contained Markdown file with a metadata block at the top
(status, date, deciders, optionally consulted/informed) followed by these
sections — order is by MADR convention, not all sections are mandatory for
every ADR:

- **Context and Problem Statement** — the decision being made and the forces
  acting on it.
- **Decision Drivers** — the criteria the decision is being weighed against.
- **Considered Options** — the alternatives that were on the table.
- **Decision Outcome** — the chosen option and the rationale, including any
  explicit supersession of prior decisions or documented positions.
- **Consequences** — positive and negative downstream effects.
- **Validation** — how the decision will be re-checked (acceptance gates,
  re-bench thresholds, sunset reviews).
- **References** — links to the supporting proposal(s), research notes, code
  paths, prior documents being superseded, and external sources.

ADRs may add custom sections (e.g., evidence sub-tables, mitigation plans)
between Consequences and Validation when the decision warrants it.

## File naming

`NNN-kebab-slug.md` — three-digit zero-padded number, hyphenated lowercase
slug. Example: `007-langgraph-orchestrator.md`.

## Numbering note

**This fork's ADR series starts at 007.** That is not a mistake. The
existing citation at `api/project/ai/mcp/run_servers.py:82` ("Service MCPs
(Arkime, OpenSearch, NetBox) are external — see docs/adr/007") locked in the
number 007 for the LangGraph orchestrator decision before this directory
existed. Creating ADR-007 first satisfies that dangling citation.

ADRs 001 through 006 are **reserved placeholders** for future retrospective
backfill of earlier architectural decisions on this fork (e.g., the original
hand-rolled ReAct loop choice, the direct-HTTP-tools-over-sidecar-MCPs
choice, the `any-llm` adoption). Backfill is a docs-hygiene exercise and is
**out of scope** for the LangGraph migration; it is intentionally deferred
until the migration stabilises.

## Status lifecycle

ADRs move through the following statuses (MADR §"Status"):

- **Proposed** — drafted, under review, not yet binding.
- **Accepted** — ratified; the decision is in force.
- **Implemented** — accepted *and* the implementing work has landed and
  cleared its acceptance gate. A local addition to the MADR set (MADR does not
  define it), kept because the distinction is load-bearing on this fork: an
  ADR can be in force long before the code exists. An ADR at this status
  carries both a `Date (Accepted)` and a `Date (Implemented)` line, the latter
  naming the milestone or gate that closed it.
- **Deprecated** — no longer recommended, but historical record kept; usually
  paired with a newer ADR that supersedes it.
- **Superseded by ADR-NNN** — explicitly replaced; the superseding ADR carries
  a reciprocal `Supersedes: ADR-NNN` line in its metadata.

Status is recorded in the metadata block at the top of each ADR. Any change
of status is itself an edit committed to this repo (no in-place silent
flips).

## Index

| ADR | Title | Status | Date | Decider(s) |
|---|---|---|---|---|
| [007](./007-langgraph-orchestrator.md) | LangGraph as the AI agent orchestrator | Implemented | 2026-06-05 | rcooley |
| [008](./008-ai-benchmark-index-topology.md) | AI benchmark results go to a dedicated OpenSearch index family | Accepted | 2026-07-14 | rcooley |

(ADRs 001–006 reserved; see "Numbering note" above.)
