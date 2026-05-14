---
title: SOP Created — Research and Proposal Authoring v1.0
type: note
permalink: meta/procedures/research-and-proposal-authoring/sop-created-research-and-proposal-authoring-v1-0
tags:
- sop
- research-and-proposal-authoring
- v1.0
- hub
- milestone
---

# SOP Created — Research and Proposal Authoring v1.0

**Date**: 2026-05-04
**Location**: `_hub/ai-brain/meta/procedures/research-and-proposal-authoring/`
**Trigger**: 2026-05-04 agentic-guardrail-stack proposal authoring session surfaced 9 distinct failure modes (F1–F9), of which 4 substantive ones (F2–F5) were caught only because the user explicitly requested an overlap audit. Without that audit, the proposal would have shipped with all four issues.

## Package contents (all written 2026-05-04)

- **Standard Procedure.md** — 8-phase SOP (~7000 words). Phases: Scope intake / Prior-art search (mandatory gate) / Research dispatch / Synthesis / Slug allocation & draft / Overlap audit (mandatory gate) / Revision & supersession / Stability declaration & handoff.
- **Quick Reference.md** — 60-second cheat sheet.
- **proposal-template.md** — canonical template enforced by P5. Slug-prefixed phase headers required.
- **CHANGELOG.md** — v1.0 entry only (initial).
- **agents/overlap-auditor.md** — versioned 5-category audit prompt template. Mandatory P6 gate.
- **agents/prior-art-searcher.md** — optional helper for P2.
- **agents/research-dispatcher.md** — per-slice brief template for P3 parallel agents.
- **case-studies/guardrail-stack-2026-05-04.md** — seed case study (mirrored from `projects/clusterbase-holos/research/`).

## Existing SOP updated

`hierarchical-initiative-planning` SOP (now at v1.2):
- Standard Procedure §"Relationship to other SOPs" — Upstream is now the new SOP, not "gap"
- Standard Procedure §"Related Procedures" — gap entry replaced with forward reference
- Standard Procedure §"When NOT to use this SOP" — points to upstream SOP for proposal authoring
- CHANGELOG — v1.2 entry added for documentation-only change

## Failure modes prevented

| F# | Prevented by |
|---|---|
| F1 (phase-N namespace collision) | Slug-prefixed phase headers (P5) |
| F2 (obsolete-by-shipped content) | Prior-art search (P2) + already-shipped check (P6.4) |
| F3 (filesystem collision) | Prior-art search (P2) + filesystem-overlap check (P6.2) |
| F4 (boundary-claim drift) | Synthesis evidence requirement (P4) + boundary verification (P6.3) |
| F5 (tool misclassification) | Tool/concept overlap check (P6.1) |
| F6 (vague boundary) | Synthesis evidence requirement (P4) |
| F7 (audit was discretionary) | P6 mandatory gate |
| F8 (silent supersession) | Supersession patch list (P7) + handoff checklist (P8) |
| F9 (cross-project blast radius under-flagged) | P1 cross-project question + P6.5 |

## Promotion path

User authorized direct hub authoring (not project-local-first promotion). Pattern differs from the existing SOP's v1.0→v1.1 promotion path. Rationale: the seed case study + the existing SOP's own evolution provide enough evidence to author at the hub directly. Hardening through real use is still expected.

## What was NOT included (deferred)

- Workspace-wide slug registry (per-project SLUGS.md only)
- Audit prompt's potential 6th check category for "temporal drift" (both proposals in flight, neither shipped)
- Small-proposal fast path (combine P1+P2, skip P3, lighter P5)

These are noted in the v1.0 CHANGELOG's "Open questions for future versions" section. They will be revisited if a future case study surfaces evidence that they're needed.

## Open follow-ups

- **F8 outstanding** for the 2026-05-04 case: CI/CD §4.3 still needs its supersession marker. Per user, this is left as a separate task because the CI/CD proposal is going through major changes in another session.
- **First real test**: the next proposal authored in any AIGENTIC project should follow this SOP. Surface any friction back as a case study under `case-studies/` and roll evidence forward to v1.1.

## Observations

- [observation] [trigger:sop-symmetry] The new SOP's 8-phase structure deliberately mirrors the existing `hierarchical-initiative-planning` SOP's 8-phase structure. The seam at Phase 8 (this SOP) → Phase 1 (existing SOP) is the formal handoff. Symmetry was a design choice to make the two SOPs easy to teach as a pair #sop-design
- [observation] [trigger:agent-stall] Four parallel case-study agents stalled at 600s during this session because their briefs included too many sources to mine before reaching the synthesis phase. Lesson: agent briefs that require both heavy I/O *and* synthesis in one pass are unreliable; pre-mine evidence in the main thread or split into two phases #agentic-workflow
- [observation] [trigger:user-as-gate] In the seed case, the user acted as the de-facto P6 audit gate (asking for the audit) and the F1 namespace check (asking "where are these defined"). Encoding both as automatic gates is the SOP's central value-add #sop-design

## Relations

- supersedes [[Hierarchical Initiative Planning Standard Procedure]] gap reference
- complements [[Hierarchical Initiative Planning Standard Procedure]]
- evidence_from [[Case Study — Guardrail Stack Proposal (2026-05-04)]]
- relates_to [[Static Tooling for Agentic Guardrails — Research 2026-05-04]]
