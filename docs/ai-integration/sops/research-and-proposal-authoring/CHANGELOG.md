---
title: Research and Proposal Authoring SOP — Changelog
type: note
permalink: meta/procedures/research-and-proposal-authoring/changelog
tags:
- changelog
- sop-package
- research-and-proposal-authoring
---

# Changelog — Research and Proposal Authoring SOP

All notable changes to the SOP package are documented here. The SOP package version applies to all artifacts in `meta/procedures/research-and-proposal-authoring/` (Standard Procedure, Quick Reference, proposal-template, agents/, case-studies/).

The version is recorded in each new proposal's frontmatter (`sop-version: <X.Y>`) so future readers know which rules the proposal was authored against, even if the SOP has evolved.

## Unreleased — evidence queued for a future revision

No version bump. New case study filed as evidence:

- **`case-studies/dspy-optimized-routing-2026-07-09.md`** (`prop-dspy-route-0709`
  authoring). `relates_to` this changelog. Surfaced two candidate refinements:
  - **DR-F1 — Phase 2 sibling supersession-ledger scan.** The prior-art scan read
    ADR-007's body but not `prop-langgraph-0513/supersession-patches.md`, so a stale
    patch index (≤14) propagated into a proposal phase that targeted already-shipped
    work (Patches 15–19). Caught by the Phase-6 audit (category 4), not Phase 2.
    Candidate: add an explicit Phase-2 step to read every adjacent sibling's
    `supersession-patches.md` / patch-index — the body is not authoritative for
    post-stabilization patch state.
  - **DR-F2 — template plants a slug-prefix blocker.** `proposal-template.md` ships
    `## Phase 0:` (not slug-prefixed), which the SOP's own quality bar + audit
    category 6 flag. Two proposals in a row hand-fixed it. Candidate: change the
    template to `## {{slug}}/P0:`.

## v1.2 — 2026-05-05

**Second post-seed revision.** Four refinements driven by the dogfood case study (`case-studies/guardrails-stack-dogfood-2026-05-05`) and prior cross-case analysis (`case-studies/_cross-case-analysis-2026-05-05`). Items 6, 7, 8 from the cross-case analysis were on the v1.2 candidate list; the dogfood pass added the pending-action-note and retroactive-application items.

### Added

- **Phase 7 land-paths: pending-action-note (fourth option)** — when a supersession affects a sibling proposal that's being actively revised in a concurrent session, file a basic-memory note at `projects/<project>/notes/pending-<f-id>-<short>` with copy-paste-ready edits the other session can apply verbatim. The other session adds a `## Resolution` section linking to the MR/commit. Validated end-to-end on 2026-05-04/05 for F8 closure across two concurrent sessions. Originated from seed case (filed it), CI/CD case (used abstractly), dogfood case (closed loop). Three pieces of evidence; strongest of the v1.2 additions.
- **Phase 7 step 4: Inline section-level supersession chain** — covers the case where a section of the proposal itself is superseded mid-execution (tool archived, vendor change, etc.). References `clusterbase-holos/docs/AGENTS.md` §"Supersession of in-flight proposal sections" as the canonical pattern. Driven by the CI/CD case (CC-F3): kaniko → BuildKit (ADR-007) → Buildah (ADR-009) chain over 4 days, all in one proposal section.
- **Retroactive-Application Sub-Procedure** — new top-level sub-procedure section explicitly handling the case where a pre-existing proposal is dogfooded against a newer SOP version. Documents which phases skip (P1, P3), which run scoped (P2, P4), and which run normally (P5, P6, P7, P8, P9). Quantifies the cost: roughly 3× the cost of initial-application, per the dogfood case (GD-F3). Driven by GD-F1, GD-F3, GD-F4 in the dogfood case study.
- **Supersession Sub-Procedure §"Inline section-level supersession (own proposal)"** — companion documentation for Phase 7 step 4. Spells out the 6-step pattern from `clusterbase-holos/docs/AGENTS.md` and points at the CI/CD `§5.1 → §5.1.1 → §5.1.2` chain as the canonical worked example.

### Changed

- **Phase 7 step 3 (Decide land path)**: list expanded from 3 → 4 options (added pending-action-note as preferred over Tracked OQ when the other session is reachable).
- **Phase 7 numbered steps**: shifted 1-2-3-4 → 1-2-3-4-5 to accommodate the new "Inline section-level supersession chain" step.
- **Supersession Sub-Procedure §"Land paths"**: updated from 3 options to 4, matching Phase 7 step 3.
- **Supersession Sub-Procedure §"Exception: supersession of in-progress proposals"**: now recommends pending-action-note (preferred) or Tracked OQ rather than only Tracked OQ. Notes that the F8 closure 2026-05-04/05 used pending-action-note successfully.
- **proposal-template.md `SOP version` field**: added inline comment explaining the retroactive case (record both authored-against and dogfood-against versions). Originated from GD-F4 (the original guardrails proposal omitted this field).

### Failure modes the v1.2 SOP further prevents (in addition to v1.0/v1.1)

| Failure mode | v1.2 mechanism |
|---|---|
| F8-class supersession blocked by concurrent in-flight session | Phase 7 step 3 land-path #4 (pending-action-note) |
| In-section supersession chain (CI/CD `§5.1` → `§5.1.1` → `§5.1.2` class) | Phase 7 step 4 + Supersession Sub-Procedure §"Inline section-level supersession" |
| Retroactive dogfood pass tries to redo phases that produced inputs the proposal already has | Retroactive-Application Sub-Procedure (skip P1, P3; scope P2, P4; run others normally) |
| Proposal omits SOP version field at draft time | Template inline comment explaining the convention |

### Items deferred from v1.2 candidate list

These items from the cross-case analysis remain queued for v1.3 or later:

- **Themes-shape selection guidance in P5 template** (Phase 6 case) — single-case evidence; would require either expanding the template to be shape-agnostic or providing a sibling themes-shape template. Defer until a second themes-shape proposal lands.
- **OQ class: phase-scope-expansion with re-audit at 25% growth** (CC-F6) — single-case evidence; mechanism needs more thought (where does the OQ live? how is the trigger measured?).
- **OQ pre-resolution: `pre-resolved-by:` field** (P6-F2) — judgment call between preserving planner agency and respecting author's prior research.
- **Slug allocation: project-level phase encoding guidance** (P6-F5) — single-case; affects slug convention itself which is risky to change.
- **CLI helper for retroactive header rewriting** (`aigent-testing transcripts retro-slugify`) — defer until a second retroactive pass demands it.

### Notes

- v1.2 is content additions only; the 9-phase shape, the slug convention, and the SOP-package layout are unchanged from v1.1. Existing in-flight proposals authored against v1.0 or v1.1 do not need rework.
- The `case-study-capture` shared sub-procedure (separate package at `meta/procedures/case-study-capture/`) is unchanged in this revision.
- Audit prompt template remains at v1.1 — the v1.2 changes are SOP-text additions, not audit-category additions.

### Subsequent evidence (post-shipment)

- **first-use-case-study**: `case-studies/hub-marketplace-2026-05-05` — first application of v1.2 retroactive-application sub-procedure to a *different project* (hub-project, vs. the dogfood seed which was clusterbase-holos). Initiative scope ~10× larger (8 phases, ~487–785h vs. seed's 7 phases, ~3 weeks). Quantifies subagent-heavy retro pattern: ~35–45 min wall-clock vs. seed's ~90 min, suggesting v1.2's quoted ~3× cost is conservative when source artifacts are rich. Surfaces 5 candidate refinements for v1.3 cross-case analysis — see case study §"Refinements the case study supports".

---

## v1.1 — 2026-05-05

**First post-seed revision.** Five high-evidence changes from cross-case analysis of `cicd-pipeline-2026-04-13` and `phase-6-ml-2026-04-28` (see `case-studies/_cross-case-analysis-2026-05-05.md`).

### Added

- **P1 step 5: Deployment-dependencies enumeration.** Proposals must list external systems that must be reachable to *complete* (not just plan) each phase. Originated from CI/CD case CC-F4 — Phase 3.1 was "local-complete since 2026-04-15" because pushing to `gitlab.skynet` was DNS-blocked.
- **P2 step 6: Binding-standards scan.** Prior-art search now includes every `docs/<category>/AGENTS.md`, every `docs/<category>/<component>/` subtree the proposal touches, and cross-cutting standards docs. Mirrors the v1.1 mandate of the downstream `hierarchical-initiative-planning` SOP. Originated from Phase 6 ML case P6-F1 — an iteration was planned without consulting `docs/certificates/certificate-management.md`'s binding MUST-use rule.
- **Audit category 6: Structural consistency** in `agents/overlap-auditor.md` (now v1.1). Catches duplicate section numbers, broken anchors, slug-naming violations, table-vs-body mismatches inside the proposal itself. Originated from CI/CD case CC-F2 — §5.2/§5.3 duplicated in `ci-cd-pipeline-improvements-04-13-2026.md`, surviving 4 prior audits because no audit looked at the proposal's own structure.
- **P5 template: `## Cross-cutting integration points` section** in `proposal-template.md`. Required if the proposal touches systems with multiple consumers or producers. Originated from Phase 6 ML case P6-F6 — author had to invent the section because no slot existed.
- **P8 handoff checklist items 11 and 12.** Item 11: planning-tree path must be specified in handoff record (originated from Phase 6 ML case P6-F3 — flat `planning/M1-...` had to be refactored to nested `planning/phase-6-ml-platform-production-readiness/M1-...` mid-flight). Item 12 (large proposals only): no `prop-<slug>/<phase-slug>` branches pushed before checklist completes — the planning tree must exist first (originated from CI/CD case CC-F5 — ~30% of effort shipped before planning tree existed, requiring `prop-cicd-0413/planning-tree-retroactive` to backfill).

### Changed

- **Audit prompt versioned 1.0 → 1.1.** Six fixed check categories instead of five.
- **Phase 8 step 3 (Decide downstream path)** now includes shipping-threshold guard for large proposals.
- **Phase 8** now has 5 steps (was 4) — new step 4: "Specify the planning-tree path".
- **Quick Reference** updated with the 6th audit category and 12-item handoff checklist.

### Added (Phase 9)

- **Phase 9: Case Study Capture (conditional)** — invokes the new shared `case-study-capture` sub-procedure (`basic-memory://meta/procedures/case-study-capture/standard-procedure`). Runs only when the decision gate trips (novel failure mode, audit `needs-revision`, sibling SOP modified, first-use of new SOP version, etc.). Adds Phase 9 to the SOP shape; SOP is now 9 phases, not 8.

### Notes

- The Phase 9 addition is structurally additive — existing in-flight proposals can adopt it (or not) without rework. The shape is now 9-phase; the slug convention, audit prompt, and SOP-package layout are otherwise unchanged from v1.0.
- Items 6–11 from the cross-case analysis were deferred to a future v1.2 (themes-vs-phases template variant, OQ pre-resolution stance, project-level phase namespace, ADR-spawned-mid-execution process note, mid-flight scope-expansion OQ class, P7 inline supersession chain pattern). Hold for one or two more case studies before designing.

---

## v1.0 — 2026-05-04

**Initial SOP.**

Authored after the agentic-guardrail-stack proposal authoring session (`docs/proposals/agentic-guardrail-stack-05-04-2026.md` in clusterbase-holos) surfaced 9 distinct failure modes (F1–F9), of which 4 substantive ones (F2, F3, F4, F5) were caught only because the user explicitly requested an overlap audit. Without that audit, the proposal would have shipped with all four issues. See the seed case study at `case-studies/guardrail-stack-2026-05-04.md`.

### Rules introduced

- **8-phase shape** — Scope intake, prior-art search, research dispatch, synthesis, draft, audit, revision, handoff. The shape mirrors the 8-phase structure of the downstream `hierarchical-initiative-planning` SOP for symmetry, with the seam at Phase 8 (this SOP) → Phase 1 (downstream SOP).
- **Phase 2 (prior-art) is a mandatory gate** — non-skippable. The 2026-05-04 case showed that skipping it caused F2 (obsolete-by-shipped content) and F3 (filesystem collision), the two highest-cost failure modes.
- **Phase 6 (overlap audit) is mandatory and structured** — five fixed check categories at v1.0 (tool/concept overlap, filesystem-artifact overlap, boundary-claim verification, already-shipped check, cross-repo blast radius); v1.1 added a sixth (structural consistency). The audit prompt is templated at `agents/overlap-auditor.md`.
- **Slug naming convention** — `prop-<short>-<MMDD>`. Phase headers in proposals are slug-prefixed: `## <slug>/P1: ...`. Cross-proposal references use `<slug>/<section>`. Prevents F1 (phase-N namespace collision).
- **Per-project SLUGS.md registry** — at `<project>/docs/proposals/SLUGS.md`. Workspace-wide registry deferred (see Standard Procedure §"Why per-project, not workspace-wide" for rationale).
- **Proposal template enforced** — at `proposal-template.md`. Substituting placeholders is mandatory for all SOP-authored proposals.
- **Supersession patch list** — Phase 7 produces `supersession-patches.md` listing affected upstream docs with exact text/marker to add. Three land paths: same-MR, tracked-OQ, defer-with-rationale. Prevents F8 (silent supersession).
- **Handoff checklist** — Phase 8 produces a 10-item checklist matching `hierarchical-initiative-planning`'s Phase 1 input contract. The proposal cannot advance past this SOP without the checklist passing.
- **Evidence requirements** — every "X owns Y" boundary claim cites path:line. Prevents F4 (boundary drift) and F6 (vague boundary).

### Failure modes the v1.0 SOP prevents

| F# | Failure | Phase / mechanism |
|---|---|---|
| F1 | Phase-N namespace collision | P5 slug-prefixed headers |
| F2 | Obsolete-by-already-shipped content | P2 prior-art + P6.4 already-shipped check |
| F3 | Filesystem-artifact collision | P2 + P6.2 filesystem-artifact overlap |
| F4 | Boundary-claim drift | P4 evidence requirement + P6.3 boundary verification |
| F5 | Tool/concept misclassification | P6.1 tool/concept overlap |
| F6 | Vague boundary statement without evidence | P4 evidence requirement |
| F7 | Audit was discretionary | P6 mandatory gate |
| F8 | Silent supersession | P7 supersession patch list + P8 handoff |
| F9 | Cross-project blast radius under-flagged | P1 cross-project question + P6.5 |

### Sibling SOP relationship

- **Upstream of**: `meta/procedures/hierarchical-initiative-planning` (v1.1). The handoff seam is Phase 8 of this SOP → Phase 1 of that SOP.
- **No upstream sibling** — this is the first formal stage in the idea-to-execution pipeline. Earlier than this SOP is freeform idea capture (basic-memory notes).

### Open questions for future versions

- Should the audit prompt grow a sixth check category for **temporal drift** (proposals that contradict each other but neither is shipped, both in flight)? Defer until evidence emerges.
- Should the slug registry be promoted to workspace-wide (`_hub/_config/proposal-slugs.md`)? Defer until cross-project collisions become a real problem.
- Should this SOP grow a "small-proposal fast path" (combine P1+P2 into one phase, skip P3, lighter P5)? Defer until a second case study exists for a small proposal that found the full SOP overweight.

### Companion artifacts

- Standard Procedure: `Standard Procedure.md`
- Quick Reference: `Quick Reference.md`
- Proposal template: `proposal-template.md`
- Audit prompt template: `agents/overlap-auditor.md`
- Prior-art search prompt: `agents/prior-art-searcher.md`
- Research dispatcher template: `agents/research-dispatcher.md`
- Seed case study: `case-studies/guardrail-stack-2026-05-04.md`
