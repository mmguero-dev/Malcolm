---
title: Case Study — Guardrail Stack Proposal (2026-05-04)
type: note
permalink: meta/procedures/research-and-proposal-authoring/case-studies/guardrail-stack-2026-05-04
tags:
- clusterbase-holos
- case-study
- sop-development
- research-and-proposal-authoring
- evidence
- agentic-guardrails
- seed-case-study
---

> **Note**: this is the canonical SOP-package copy of the case study. A project-local mirror exists at `basic-memory://projects/clusterbase-holos/research/case-study-guardrail-proposal-authoring-2026-05-04` and is the original-context version. The two should be kept in sync; updates to either should propagate to both.


# Case Study — Guardrail Proposal Authoring (2026-05-04)

**Purpose**: evidence base for the not-yet-authored research-and-proposal-authoring SOP. This case study annotates an actual session where a proposal was authored *without* an upstream SOP, and surfaces what such an SOP would need to specify.

**Source session**: 2026-05-04, clusterbase-holos. The session produced `docs/proposals/agentic-guardrail-stack-05-04-2026.md`.

**Why this session is useful evidence**:

- It went end-to-end (research → synthesis → proposal → audit → revision) inside one conversation, so the failure modes are observable in sequence.
- The audit caught 4 substantive issues a less-rigorous process would have shipped.
- The session exposed the existing hierarchical-initiative-planning SOP's missing upstream sibling.

**Companion artifact**: `basic-memory://projects/clusterbase-holos/research/static-tooling-for-agentic-guardrails-research-2026-05-04` (the research findings themselves).

---

## Session timeline (actual flow)

1. **User prompt**: "deploy research agents to look for static tools surrounding ADR workflows and other project planning workflows..." Scope was vague; no stability check; no prior-art bound.
2. **Three parallel research subagents dispatched** (ADR tooling / spec-planning tools / validation-policy guardrails).
3. **Agents returned**; main thread synthesized findings into a recommendation table.
4. **User asked for**: save research + write proposal + deploy comparison agent.
5. **Research saved** to basic-memory (`research/static-tooling-for-agentic-guardrails-research-2026-05-04`).
6. **Proposal drafted** at `docs/proposals/agentic-guardrail-stack-05-04-2026.md` — **no prior-art search was performed before drafting**. Sections were numbered with bare `Phase 1`, `Phase 2`, ..., not slug-prefixed.
7. **Overlap audit subagent dispatched** at user's request. Found four substantive issues (see Failure modes below).
8. **One claim verified** by main thread: `git log --oneline | grep appgen` confirmed `8b96b61 Merge branch 'prop-cicd-0413/appgen' into 'main'`; `grep -nE "ApplicationTemplate|#ArgoApp" argocd.cue` confirmed `#ArgoApplication` exists at `argocd.cue:15`.
9. **5 edits applied** to the proposal: revision-notes block added, Phase 5 marked superseded, kube-linter removed from Layer 2, §6 table rewritten with 9 rows + `.gitleaks.toml` reuse note + sequencing requirement, action items section rewritten, implementation-summary table updated.
10. **User asked**: "where are these phase 5 and phase 6 items defined that you are discussing" — caught a real namespace ambiguity in the main thread's summary (CI/CD's "Phase 5" ≠ guardrail's "Phase 5" ≠ guardrail's "§6", three different things in the same paragraph).
11. **Disambiguation**: provided exact line numbers in both proposals; the namespace clash was structural, not just a summary mistake.
12. **User proposed** a research-and-proposal-authoring SOP. Investigation confirmed the gap exists in the existing SOP's "Related Procedures" section and Phase 1 preconditions.

---

## Failure modes observed

Each failure has a concrete file/line reference back to the conversation or to the proposal as it was first drafted.

**F1 — Phase-N namespace collision.** CI/CD's "Phase 5" (line 455) ≠ guardrail's "Phase 5" (line 336); main thread's summary used bare `Phase 5` for both. Root cause: no naming convention; phase IDs not slug-prefixed. Caught by user asking "where are these defined."

**F2 — Obsolete-by-already-shipped content.** Guardrail Phase 5 proposed `#ArgoApp`; `#ArgoApplication` already shipped at `argocd.cue:15` via merge `8b96b61`. Root cause: no prior-art search before drafting. Caught by overlap audit subagent.

**F3 — Filesystem-artifact collision.** Both proposals wrote `.pre-commit-config.yaml`; not detected during drafting. Root cause: no "files this proposal will touch" check against in-flight branches. Caught by overlap audit subagent.

**F4 — Boundary-claim drift.** Guardrail §6 boundary table claimed Conftest content in §4; §4 had no Conftest. Root cause: no internal-consistency self-audit. Caught by overlap audit subagent.

**F5 — Shallow misclassification.** `kube-linter` placed in Layer 2 (lint); operates on rendered manifests, owned by CI/CD §2.3. Root cause: tool was named in research output without verifying its operational layer. Caught by overlap audit subagent.

**F6 — Vague boundary statement without evidence.** Guardrail §6 originally claimed boundary "authored input vs rendered output" without per-tool path:line citations. Root cause: synthesis step had no evidence requirement. Caught by overlap audit subagent.

**F7 — Audit was discretionary.** Overlap audit only ran because user asked; if user had said "ship it," the proposal would have shipped with F2-F5. Root cause: no mandatory stability gate. Would not have been caught.

**F8 — Supersession not propagated.** Even after audit, CI/CD §4.3's stale text still says "we will install pre-commit"; no marker added to CI/CD proposal. Root cause: revision step only edits the new doc, not affected upstream docs. **Closed 2026-05-05** via the pending-action-note cross-session handoff pattern: the guardrails session filed `basic-memory://projects/clusterbase-holos/notes/pending-f8-ci-cd-ss4-3-supersession-marker` with copy-paste-ready edits; the CI/CD session applied them verbatim in MR `!29` (commit `d7ac1ed`). The pending-note was preserved with a Resolution section as historical evidence. The closure round-trip validated v1.1's Phase 7 supersession-patch-list mechanism *in retrospect* — the mechanism didn't run on this case (it didn't exist yet), but the pattern it codifies works.

**F9 — Hub template change risk under-flagged.** Phase 2 of guardrail proposal mentions changing `_hub/_config/specify-templates/*` (cross-cutting to 9 projects) but treats it as opt-in detail, not a hard dependency. Root cause: no explicit "cross-repo / cross-project blast radius" check. Mentioned in passing by overlap audit subagent.

---

## Annotation against the proposed SOP phase shape

For each proposed phase, what happened in this session and whether the phase would have helped.

### P1: Scope intake & stability check

- **What happened**: scope was set verbally in user prompt; never written down; never sized
- **Would phase have helped?**: Yes — would have surfaced "is this its own proposal or new phases of CI/CD?" upfront. The 5–6d effort estimate, if computed earlier, would have prompted the same question.
- **Refinement**: P1 must produce a one-paragraph **scope statement** with explicit answers to: (a) is this a standalone proposal or an extension of an existing one? (b) what does "done" look like? (c) what is the rough effort?

### P2: Prior-art search (mandatory)

- **What happened**: NOT DONE. No `git log` review, no in-flight branch check, no scan of recently-merged proposals.
- **Would phase have helped?**: Yes — F2 (obsolete `#ArgoApp`) and F3 (`.pre-commit-config.yaml` collision) would both have been caught here, *before* research dispatch. P2 is the highest-leverage missing phase.
- **Refinement**: P2 must include explicit checks:
  - `git log --oneline --since=<reasonable> --all` for recent merges with adjacent slugs
  - `git worktree list` and `git branch -a` for in-flight work
  - Read recently-merged proposal headers (last 6 months)
  - Grep for any tool/file the proposal expects to introduce, against the current tree
  - Read all files the proposal expects to touch — note any that already exist

### P3: Research dispatch (parallel subagents)

- **What happened**: three parallel agents on three slices. Worked well — the three independent reports converged on similar recommendations, which is itself a quality signal.
- **Would phase have helped?**: It *was* the phase that worked. But it was launched without P1/P2 first, so the agents researched a slice that included topics already covered (gitleaks, conftest, kube-linter all surfaced in research; all were already in CI/CD).
- **Refinement**: P3 brief must include the P2 prior-art summary so research agents know what to *exclude* from their recommendations. This conversation's research agents would have given a tighter, more useful report if they'd known "gitleaks/conftest/kube-linter are already proposed elsewhere — focus on what's not."

### P4: Synthesis & boundary statement (with evidence requirements)

- **What happened**: synthesis was done; boundary statement ("authored input vs rendered output") was crafted but not evidence-backed.
- **Would phase have helped?**: Partially. The synthesis was good; the boundary statement was vague. F4 (Conftest claim drift) and F6 (vague boundary) point to a missing evidence-citation requirement.
- **Refinement**: every claim of the form "X is owned by [other proposal]" must cite path:line in that proposal. Every claim of the form "this stack covers Y, theirs covers Z" must enumerate the specific tools/files in each.

### P5: Draft proposal (with naming conventions enforced)

- **What happened**: proposal drafted with bare `Phase 1...Phase 6`. Slug `prop-guardrails-0504` was assigned but only in §0.1 (worktree strategy), not in phase headers. Identical numbering to CI/CD's phases.
- **Would phase have helped?**: Yes for F1 (namespace collision). Specifically, requiring slug-prefixed phase IDs in headers (e.g., `## prop-guardrails-0504/P1: Foundation`) would have made the user's "where are these defined?" question impossible to ask.
- **Refinement**: P5 enforces:
  - Slug allocation (registered somewhere — see Open Questions below)
  - Phase headers carry the slug
  - Cross-proposal references use `<other-slug>/<their-section>`, never bare phase numbers

### P6: Overlap audit (mandatory subagent)

- **What happened**: ran, but only because user explicitly asked. Caught F2, F3, F4, F5, F9.
- **Would phase have helped?**: It *did*. Without it, the proposal would have shipped with all 5 issues.
- **Refinement**: P6 must be **mandatory**, not at-discretion. Audit prompt must include:
  - Read every "sibling" proposal in `docs/proposals/` from the last 12 months
  - For every tool/file/concept in the new proposal, check if it appears in a sibling
  - For every boundary claim, verify the claimed-owner doc actually owns it
  - For every "this proposal will create X" statement, check if X already exists
  - Flag cross-repo / cross-project blast radius (F9 root cause)

### P7: Revision & supersession marking

- **What happened**: revisions applied to the new doc only. CI/CD §4.3 was *not* edited to add a supersession marker, even though §6 of the new proposal says it will be.
- **Would phase have helped?**: Yes for F8. The revision step needs to extend to affected upstream docs.
- **Refinement**: P7 must produce a **supersession patch list** — one entry per affected doc with the exact text/marker to add. Either land the patches in the same MR as the new proposal, or open tracked OQs (using the existing SOP's OQ machinery) for them.

### P8: Stability declaration & handoff

- **What happened**: not done. No checklist confirming the proposal is ready for the hierarchical-initiative-planning SOP's Phase 1.
- **Would phase have helped?**: Marginally for this session; significantly for any session that immediately enters planning. The handoff contract from the existing SOP (proposal exists, stable, sections map to milestones, internally consistent, no unresolved overlaps) needs to be checked off explicitly.
- **Refinement**: P8 produces a **handoff checklist** at the bottom of the proposal — same fields as the existing SOP's Phase 1 input contract.

---

## Refinements to the proposed SOP shape

Original sketch (8 phases): P1 scope intake / P2 prior-art / P3 research dispatch / P4 synthesis / P5 draft / P6 overlap audit / P7 revision & supersession / P8 stability & handoff.

### Refinements the case study supports

1. **Reorder P1 outputs to feed P3**: P1 must produce a scope statement explicit enough that P3's research brief inherits its constraints. Otherwise P3 wastes effort on out-of-scope tools (as happened here).
2. **P2 is non-skippable**: codify as a hard gate before P3 launches. Cheap (~10–15 min); pays for itself once.
3. **P3 brief must inherit P2 outputs**: research agents need the prior-art summary, not just the scope.
4. **P4 evidence requirement**: every boundary claim cites path:line.
5. **P5 naming convention**: slug-prefixed phase IDs in proposal headers; cross-proposal refs are `<slug>/<section>`.
6. **P6 mandatory and structured**: audit prompt is a template, not free-form. Includes the 5 specific check categories surfaced above.
7. **P7 produces a supersession patch list**, not just edits to the new doc.
8. **P8 produces a handoff checklist** matching the existing SOP's Phase 1 input contract.

### A possible 9th phase: Slug & namespace allocation

This case study suggests **slug allocation** might want its own phase rather than being a P5 substep. If the AIGENTIC workspace had a registry of active proposal slugs (similar to the port registry in `clusterbase-schema.cue`), P0 (or a step in P1) would claim the slug, fail-fast on collision, and pin it for use in all downstream artifacts (branch names, phase IDs, worktree directories).

Open question: where would the slug registry live? Per-project (`docs/proposals/SLUGS.md`) or workspace-wide (`_hub/_config/proposal-slugs.md`)?

---

## Cross-cutting questions surfaced

- **Should the SOP enforce a proposal template?** — both proposals in this session used roughly the same shape (Phase 0 worktree pattern, numbered phases, implementation summary, risks, success criteria). A template would compound benefits with the naming convention.
- **Where do case studies live?** — the existing SOP has `meta/procedures/hierarchical-initiative-planning/case-studies/`. The new SOP should have the same. This document is the seed for that folder.
- **What's the promotion path?** — mirror the existing SOP's v1.0→v1.1 pattern: project-local first under `clusterbase-holos/docs/procedures/research-and-proposal-authoring/`, promote to `_hub/ai-brain/meta/procedures/` after surviving 1–2 real uses.
- **How does the SOP handle the "scope is actually new phases of an existing proposal" case?** — P1 should explicitly enumerate the alternative outcomes: (a) standalone proposal, (b) revision to existing proposal, (c) ADR, (d) too small for any of these.

---

## Observations

- [observation] [trigger:audit-rigor] The overlap audit caught 4 substantive issues only because its prompt was thorough (5 explicit check categories). A vaguer prompt would have missed F4 (Conftest drift) and F5 (kube-linter misclassification). The SOP should template the audit prompt, not leave it free-form #sop-design
- [observation] [trigger:user-as-gate] In this session the user acted as the missing P6 gate (asking for the audit) and the missing namespace check (asking "where are these defined"). A working SOP must encode these gates as automatic, not user-prompted #sop-design
- [observation] [trigger:research-convergence] Three independent research agents converging on the same recommendations is a quality signal worth preserving as a P3 design principle. Single-agent research is cheaper but loses this signal #methodology

## Relations

- relates_to [[Static Tooling for Agentic Guardrails — Research 2026-05-04]]
- relates_to [[Hierarchical Initiative Planning Standard Procedure]]
- evidence_for [[Research and Proposal Authoring SOP (proposed)]]
- complements [[CI-CD Pipeline Improvements Proposal]]