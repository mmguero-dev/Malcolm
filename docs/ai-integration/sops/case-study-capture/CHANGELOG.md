---
title: Case Study Capture SOP — Changelog
type: note
permalink: meta/procedures/case-study-capture/changelog
tags:
- changelog
- sop-package
- case-study-capture
---

# Changelog — Case Study Capture Sub-Procedure

All notable changes to the SOP package are documented here. The package version applies to all artifacts in `meta/procedures/case-study-capture/` (Standard Procedure, Quick Reference, case-study-template, agents/, this changelog).

This is a **shared sub-procedure** referenced from the final phase of other SOPs. The version it runs at is recorded by each parent SOP's case-study artifacts.

## v1.0 — 2026-05-05

**Initial.**

Authored alongside v1.1 of `research-and-proposal-authoring` after a 2026-05-05 cross-case analysis of three case studies (`guardrail-stack-2026-05-04`, `cicd-pipeline-2026-04-13`, `phase-6-ml-2026-04-28`) established that:

- Case studies are the dominant evidence source for SOP revisions across the AIGENTIC corpus.
- Ad-hoc case-study capture leaves coverage gaps and over-weights memorable sessions.
- The synthesis-with-pre-mined-evidence pattern works reliably (proven on 2026-05-05 with the CI/CD and Phase 6 ML case studies).

### Rules introduced

- **4-step process** — Decision gate → Generate digest → Dispatch synthesizer → Cross-link
- **Decision gate** — 7 mandatory triggers, 3 optional triggers, log every skip
- **3-layer infrastructure model**:
  - Layer 1: `claude-transcripts` (Rust, systemd-active)
  - Layer 2: `aigent-testing transcripts case-study` (Python, in-flight feature request)
  - Layer 3: this sub-procedure
- **Format template** — 10-section canonical schema; sections 1–4 + 7 deterministic; 5, 6, 8, 9, 10 interpretive
- **Failure-mode prefix convention** — `<PREFIX>-F<N>` per case to avoid cross-case ID collision
- **Two-location save** — filesystem (canonical) + basic-memory note (indexable), single source of truth
- **Output location rule** — always in the **parent SOP's** `case-studies/` folder, never in this sub-procedure's package

### First parent SOPs

- `research-and-proposal-authoring` v1.1 (2026-05-05) — Phase 9 invokes this sub-procedure
- `hierarchical-initiative-planning` v1.3 (2026-05-05) — Phase 9 invokes this sub-procedure

### Pre-existing artifacts that motivated this SOP

- `guardrail-stack-2026-05-04.md` — seed case study; ad-hoc authored
- `cicd-pipeline-2026-04-13.md` — synthesis-only agent + pre-mined evidence; proves the agent pattern
- `phase-6-ml-2026-04-28.md` — same pattern as CI/CD; second proof
- `_cross-case-analysis-2026-05-05.md` — established the value of case-study evidence at scale
- `analyze-sessions.py` (in `hierarchical-initiative-planning/case-studies/`) — Layer 2 prior art (one-off, not generic)
- `claude-transcripts/` (systemd-active) — Layer 1, already producing the inputs

### Open questions for future versions

- **Should the decision gate be programmatically checked?** A small CLI helper (`case-study-capture should-i-capture --session=<id> --sop=<permalink>`) could compute the triggers automatically. Defer until Layer 2 lands and the pattern stabilizes.
- **Should there be a periodic cross-case analysis cadence built into the SOP corpus?** The 2026-05-05 cross-case analysis was ad-hoc. Defer until enough cases accumulate to know the natural cadence.
- **Should case studies live near their parent SOP, or in a dedicated `case-studies/` top-level under `meta/procedures/`?** Current design: parent SOP's folder. Reconsider if the same case study ever needs to be evidence for multiple SOPs.

### Companion artifacts

- Standard Procedure: `Standard Procedure.md`
- Quick Reference: `Quick Reference.md`
- Format template: `case-study-template.md`
- Synthesizer prompt: `agents/case-study-synthesizer.md`
