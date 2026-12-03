---
title: Tracker Configuration
type: note
permalink: prop-langgraph-0513/planning/tracker-config
sop-version: 1.3
initiative: prop-langgraph-0513-langgraph-migration
tracker: plan-tree-only
tracker-decision-date: 2026-05-20
---

# Tracker Configuration — prop-langgraph-0513-langgraph-migration

## SOP version

This plan tree was authored against **hierarchical-initiative-planning v1.3** (the Standard Procedure at `docs/ai-integration/sops/hierarchical-initiative-planning/Standard Procedure.md`). The version is fixed at planning-tree creation and never changed afterward without explicit migration.

## Tracker choice

**Tracker: `plan-tree-only`** (Phase 8 deferred).

Issues, milestones, and open questions live exclusively in this plan tree (`docs/ai-integration/prop-langgraph-0513-langgraph-migration/`) as markdown files. No external tracker (GitHub / GitLab / basic-memory) is wired up at this time.

### Rationale

- The SMART fork's origin is `git@github.inl.gov:SMART/malcolm.git`.
- The fork inherits `.github/ISSUE_TEMPLATE/config.yml` from upstream cisagov/Malcolm, which sets `blank_issues_enabled: false` and routes all issue reporting to `https://github.com/cisagov/malcolm/issues`. **This config is an upstream artifact, not a deliberate SMART policy** — but no decision has been made yet on whether/where SMART tracks internal initiative work.
- A `gh label list --repo SMART/malcolm` scan returned only the default GitHub label set (`bug`, `documentation`, `enhancement`, `duplicate`, `good first issue`, `help wanted`, `invalid`, `question`, `wontfix`) — no project-specific labels exist on the fork.
- Rather than force a tracker decision under planning pressure, the user elected to keep planning in-tree and revisit the tracker choice at execution time.

### Consequences

- **Phase 8 (Tracker Export) is deferred indefinitely.** It can be re-activated by editing this file's `tracker:` field and re-running Phase 8.
- **Issue IDs (`M<X>-I<N>-NN`) are the only IDs in play.** No reverse-mapping table is needed until/unless export happens.
- **Bidirectional OQ linking, status lifecycle, and review gates all still apply** — the SOP's correctness rules are tracker-agnostic.

### Re-raise conditions

Revisit the tracker decision if:

- SMART formalizes an internal issue tracker (GitHub Enterprise issues on a dedicated repo, GitLab, Jira, etc.).
- Execution coordination requires multi-person assignment / status visibility beyond what file-based tracking provides.
- A milestone reaches `ready` and the team wants tracker-side issues for sprint planning.

## Label conventions discovered

| Source | Labels found | Action |
|---|---|---|
| `gh label list --repo SMART/malcolm` (github.inl.gov) | GitHub default set only (bug, documentation, enhancement, duplicate, good first issue, help wanted, invalid, question, wontfix) | Adopt as baseline; no project-specific extension needed at planning time |
| `.github/ISSUE_TEMPLATE/config.yml` | n/a (only contains `blank_issues_enabled: false` and an upstream contact link) | No template-derived labels |
| `README.md` | No label conventions documented | n/a |
| `CONTRIBUTING.md` | File does not exist on this fork | n/a |

The effective label set for this initiative is therefore the **minimal generic set from the SOP** (see `labels.md`). Defaults already overlap with the SOP minimum (`documentation`, `enhancement` ≈ generic categories).

## Override authority

Per SOP §"Risk-Acceptance Override", overrides on blocking open questions must be recorded by an authorized decider in each milestone's `risk-acceptance-log.md`.

**Authorized override decider for this initiative**: `rcooley` (project lead on the langchain-poc fork).

If/when execution is delegated, this list should be extended to include the executing lead.

## Plan ↔ Tracker ID mapping

Not applicable while tracker is `plan-tree-only`. This section will be populated if Phase 8 is later activated.
