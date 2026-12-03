---
title: Hierarchical Initiative Planning SOP — Changelog
type: note
permalink: meta/procedures/hierarchical-initiative-planning/changelog
tags:
- standard-procedure
- sop
- changelog
- planning
---

# Changelog — Hierarchical Initiative Planning SOP

All notable changes to the SOP package are documented here. The SOP package version applies to all artifacts in `meta/procedures/hierarchical-initiative-planning/` (Standard Procedure, sizing-heuristics, all agent templates, AGENTS-template, this changelog).

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and uses [Semantic Versioning](https://semver.org/) at the package level.

## How to read versions in plan artifacts

Plans authored against a specific SOP version record `sop-version: X.Y` in their `tracker-config.md` frontmatter (recorded during Phase 1 intake, never changed afterward). Future SOP changes do NOT retroactively bind those plans — the plan's contract is with the SOP version it was authored against.

If a plan needs to migrate to a newer SOP version mid-execution, document the migration in the plan's `tracker-config.md` body (e.g., "Migrated from sop-version 1.1 → 1.2 on 2026-MM-DD because <reason>") and update the `sop-version` field. Such migrations should be rare and documented.

---

## [1.3] — 2026-05-05

### Added

- **Phase 9: Case Study Capture (conditional)** — invokes the new shared `case-study-capture` sub-procedure (`basic-memory://meta/procedures/case-study-capture/standard-procedure`). Runs only when the decision gate trips. The decision gate for this SOP includes: review verdict reached `needs-revision` more than once, OQ supersession chain, risk-acceptance override invoked, SOP version upgraded mid-flight (as Phase 6 ML did v1.0→v1.1 in this corpus), milestone/iteration boundary significantly redrawn, cross-cutting integration points surfaced post-planning, first execution against a new SOP version, or user explicit request.
- **9-Phase Process** — SOP shape is now 9 phases (was 8). Phases 1–8 unchanged behaviorally. Phase 9 is new and structurally additive.

### Changed

- Standard Procedure §"The 8-Phase Process" → "The 9-Phase Process".
- Phase index updated to include Phase 9.

### Notes

- Phase 9 is conditional — most plan executions skip it (per the decision gate). The skip is logged in `tracker-config.md`.
- Existing in-flight plans authored against v1.0/v1.1/v1.2 do not need rework. They may adopt Phase 9 incrementally or skip it; either is honest.
- The shared `case-study-capture` sub-procedure is itself versioned at the package level — see `basic-memory://meta/procedures/case-study-capture/changelog`.

---

## [1.2] — 2026-05-04

### Added

- **Upstream sibling SOP exists**: `research-and-proposal-authoring` v1.0 was authored, closing the long-standing "Gap" noted in v1.0's Related Procedures and v1.1's Overview. The new SOP's Phase 8 handoff checklist satisfies this SOP's Phase 1 input contract; planners can now point at a deterministic upstream artifact instead of doing ad-hoc stability checks.

### Changed

- **Standard Procedure §"Relationship to other SOPs"**: `Upstream` now points to `meta/procedures/research-and-proposal-authoring/standard-procedure` instead of recording a gap.
- **Standard Procedure §"Related Procedures"**: gap entry replaced with a forward reference to the new upstream SOP.
- **Standard Procedure §"When NOT to use this SOP"**: "create one first" line now points at the upstream SOP's Quick Reference for the path of least resistance.

### Notes

- This is a documentation-only change — no behavioral changes to phase steps, agent prompts, sizing heuristics, or AGENTS-template. Existing plans authored against v1.0 or v1.1 are not affected; their `sop-version` fields remain at their original values.
- Teams starting new initiatives after 2026-05-04 should run `research-and-proposal-authoring` Phase 1–8 first; the resulting stable proposal is the input to this SOP.

---

## [1.1] — 2026-04-29

### Added

- **Mandatory documentation-review section** added to Standard Procedure as a cross-cutting Core Concept. Before drafting any iteration or issue, planners must search the project's existing documentation for content relevant to the work being planned, and cite influencing sources as **anchored permalinks** that capture the form-at-time-of-reference (commit SHA / version / retrieval date).
- **Permalink format table** standardized across the SOP and the AGENTS-template — covers in-repo, cross-repo, basic-memory, and external-web sources.
- **Iteration-reviewer dimension #15: Documentation References Audit** — verify that every cited "documented pattern" or "established convention" carries an anchored permalink. Flag unanchored references as the equivalent of missing sizing rationale.
- **Milestone-reviewer dimension #13: Documentation References Coverage** — milestone-level audit of the iteration-level doc-references work; flag systematic gaps.
- **Sizing rationale for the addition**: the v1.1 mandate emerged from a real Phase-6 incident (clusterbase-holos): an iteration was planned without consulting `docs/certificates/certificate-management.md`, which contained a binding MUST-use rule that contradicted the planned approach. The mandate prevents recurrence by making doc-search-with-citation a planning-phase requirement, not a review-phase catch.
- **`version` field** added to frontmatter of every SOP artifact for explicit version tracking.
- **`sop-version` field** added to plan-artifact frontmatter (per the iteration-file template) so each plan records which SOP version it was authored against.
- **CHANGELOG.md** (this file) — human-readable change history at the SOP-package level.

### Changed

- **Phase 1 (Intake) step 5** now requires recording `sop-version` in `tracker-config.md`. Previously the SOP version was implicit; now it is captured explicitly at planning-tree creation time.
- **Phase 2 (Initialize Planning Tree)** AGENTS-template now includes the documentation-review section by default, so projects inherit the v1.1 mandate when copying the template.
- **iteration-file template (Phase 4)** frontmatter now includes `sop-version: <version>` field.

### Notes on Phase 6 (clusterbase-holos) provenance

Phase 6 was started against SOP v1.0 in late April 2026. The documentation-review mandate was developed mid-flight as a project-local supplement during M1's r1 review pass, then applied retroactively to M1's revised iterations and forward to M2/M3/M4 from the start of their drafting. The supplement is now promoted to SOP v1.1 (this entry); Phase 6's plan artifacts are backfilled to record `sop-version: 1.1`. The honest provenance lives in the Phase 6 `planning/tracker-config.md` body.

---

## [1.0] — 2026-04-14

### Added

- Initial SOP extracted and generalized from the Norns AI Platform planning workflow (`30.SMART_clustersetup-dev/docs/proposals/norns-ai-platform/planning/`).
- 8-phase process: Intake → Initialize Tree → Derive Milestones → Plan Iterations → Iteration Review → Milestone Review → OQ Resolution Pass → Tracker Export.
- Hierarchical structure: Initiative → Milestones → Iterations → Issues, with `M<X>-I<Y>-<NN>` issue-ID format.
- Open Questions as first-class artifacts with full lifecycle (open → investigating → resolved/deferred), bidirectional linking, and risk-acceptance override mechanism.
- Multi-agent review gates: iteration-reviewer and milestone-reviewer agent prompt templates.
- Sizing heuristics companion (`sizing-heuristics.md`) with PMBOK-derived numeric targets, named rules (8/80, 100%, vertical slicing, INVEST, SPIDR), and outlier-rationale escape hatch.
- Tracker abstraction supporting GitLab, GitHub, and basic-memory as export targets.
- AGENTS-template for in-repo planning workflow guides.

### Notes

- v1.0 was authored as a single batch; the components were extracted from the Norns retrospective and generalized for cross-project use. No prior versions exist.
