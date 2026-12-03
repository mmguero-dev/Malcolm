---
title: Case Study — Guardrails-Stack Proposal v1.1 Dogfood Pass (2026-05-05)
type: note
permalink: meta/procedures/research-and-proposal-authoring/case-studies/guardrails-stack-dogfood-2026-05-05
version: 1.0
tags:
- case-study
- research-and-proposal-authoring
- v1.1-dogfood
- guardrails-stack
- evidence
---

# Case Study — Guardrails-Stack Proposal v1.1 Dogfood Pass (2026-05-05)

**Purpose**: fourth case study in the SOP's evidence base. The first three (`guardrail-stack-2026-05-04`, `cicd-pipeline-2026-04-13`, `phase-6-ml-2026-04-28`) drove SOP v1.1; this one **dogfoods v1.1 against the same proposal that produced its seed case study**, retroactively applying the new mandates and recording where they fit and where they grate.

**Source**: `docs/proposals/agentic-guardrail-stack-05-04-2026.md` in `clusterbase-holos`. Slug `prop-guardrails-0504`. Branch `prop-guardrails-0504/proposal-doc`.

**Why this case is useful evidence**:

- **Recursive validation** — the proposal exists *because* of the SOP it's now being audited against. If v1.1 catches issues here, that's the strongest possible evidence of the SOP working as intended.
- **Retroactive-application cost** — every other case so far has been "authored against vN of the SOP". This is the first retroactive pass: a proposal authored before any SOP existed, dogfooded against v1.1.
- **End-to-end flow** — runs Phase 6 (audit) → Phase 7 (revision) → Phase 8 (handoff) for a real proposal. The seed case study only ran the audit; this one closes the loop to `Status: Stable`.

**Companion artifacts**:

- Source proposal (revised in this pass): `docs/proposals/agentic-guardrail-stack-05-04-2026.md`
- Seed case (drove v1.0): `meta/procedures/research-and-proposal-authoring/case-studies/guardrail-stack-2026-05-04`
- Cross-case analysis (drove v1.1): `meta/procedures/research-and-proposal-authoring/case-studies/_cross-case-analysis-2026-05-05`
- F8 cross-session handoff note: `projects/clusterbase-holos/notes/pending-f8-ci-cd-ss4-3-supersession-marker`
- Session log: `projects/clusterbase-holos/notes/session-2026-05-04-05-guardrail-proposal-sop-authoring-rlyeh-install`

---

## Session timeline (actual flow)

1. **Plan A selected.** User picked "dogfood v1.1 against the proposal" over alternatives (full planning SOP, ship as-is, withdraw).
2. **Pre-flight branch recovery.** Concurrent agent had reset local `prop-guardrails-0504/proposal-doc` to match origin/main (and tagged the original commit `6b6a5da` as `other-session/guardrails-proposal-wip-20260505` for safety). Recovered the branch via `git reset --hard origin/prop-guardrails-0504/proposal-doc`.
3. **Category 6 audit (structural consistency)** — manual grep pass. Findings: phase headers use bare `Phase N` (F1 violation); §6 boundary table uses ambiguous `Phase X.Y` for both own and sibling proposals; Implementation Summary table uses bare `1. Foundation` style. No duplicate sections, no broken links.
4. **P2 binding-standards scan** — read `docs/AGENTS.md` and adjacent binding docs. Findings: §1.2 path `docs/schemas/` not in `docs/AGENTS.md` documented directory structure (lines 22-72); supersession pattern documented at lines 188-205 partially applies to P5 (caught at draft time, so partial-application is honest).
5. **Mechanical header rewrite via sed** — slug-prefixed all 7 phase headers and 14 sub-section headers (`Phase N` → `prop-guardrails-0504/PN`, `N.M` → `prop-guardrails-0504/PN.M`). One sed invocation; safe because the regex anchors on `^## Phase ` and `^### N.M `.
6. **§6 boundary-table rewrite** — single Edit replacing all rows; cells now use `prop-guardrails-0504/P{N.M}` for own and `prop-cicd-0413/§{N.M}` for sibling. F8 marker updated to "resolved via MR !29".
7. **Implementation Summary rewrite** — single Edit; phase column uses slug-prefixed form; Blocks/Blocked-by columns use short `P1, P2` form (slug implicit within the doc).
8. **Cross-cutting integration section added** — between Architecture and `P0`, per v1.1 P5 template. Lists 5 integration points: hub spec-kit templates, `.gitleaks.toml`, `docs/templates/schemas/`, `docs/AGENTS.md` supersession pattern, ADR retrofit.
9. **Schema location moved** — `docs/schemas/` → `docs/templates/schemas/` via sed; resolves the P2 finding without requiring a `docs/AGENTS.md` directory-structure update.
10. **Revision Notes block expanded** — added 2026-05-05 sections covering F8 closure, the v1.1 dogfood pass itself, and the SOP-version field.
11. **SLUGS.md created** — first entry in the project's slug registry, retroactively listing `prop-cicd-0413` and registering `prop-guardrails-0504`. Bootstrapped per v1.1 P8 step 10.
12. **P8 handoff checklist run** — 12 items, all pass; one `pass-with-concerns` for the hub template change in P2 (already flagged in cross-cutting integration points). Checklist appended to Tracking notes section.
13. **Status flipped Draft → Stable**. `Stabilized: 2026-05-05` line added.

---

## Failure modes observed

**GD-F1 — Pre-SOP proposals carry F1 mechanically.** The proposal predates v1.0 of the SOP, so phase headers were authored as bare `Phase N`. Every retroactive dogfood will trip this. Reinforcement of seed F1; specific to retroactive-application class.

**GD-F2 — P2 binding-standards finding requires non-trivial fix.** `docs/schemas/` violated `docs/AGENTS.md` directory structure (only 12 named subdirs allowed). Choosing between (a) move schema to `docs/templates/schemas/` (under existing dir) or (b) propose adding `docs/schemas/` to the documented structure required judgment. Picked (a) for lower-touch. P2 caught a real binding-rule miss; v1.1's broader P2 scope was correct.

**GD-F3 — Retroactive-application cost is ~3× initial-application cost.** Estimated initial-pass cost if v1.1 had existed at draft time: ~30 min (apply slug convention + cross-cutting section during writing). Retroactive-pass actual cost: ~90 min (sed for headers + manual table updates + section addition + schema-path migration + SLUGS.md creation + checklist + revision notes). Acceptable for a one-off dogfood; concerning for projects with multiple pre-v1.1 proposals.

**GD-F4 — Concurrent-session branch hygiene gotcha.** Mid-pass, a parallel session had reset the local branch to match origin/main while tagging the original commit for recovery. The recovery path was clean (the commit was on origin already), but the local branch state was unexpected. The other agent's coordination (recovery tag + user-relayed message) prevented data loss. Encodes a pattern: when one session sees another's WIP commit on a shared branch, tag-then-reset is safer than rebase-or-cherry-pick.

**GD-F5 — Audit verdict is `pass-with-concerns`, not `pass`.** The hub-template change in P2 (touches `_hub/_config/specify-templates/*` cross-cutting to 9 projects) was flagged as a concern in the cross-cutting integration points table. v1.1's P6 audit category 5 (cross-repo blast radius) catches this. The concern stays open through Stable status and surfaces again in execution.

---

## Annotation against the parent SOP's phase shape

### P1: Scope intake & stability check

- **What happened**: skipped in this pass. The proposal exists; no scope renegotiation. The dogfood treats the existing scope as fixed.
- **Did the phase mechanism help?**: N/A.
- **Refinement implied**: SOP could note that retroactive-pass dogfoods skip P1.

### P2: Prior-art search

- **What happened**: ran the v1.1 binding-standards scan retroactively. Found the `docs/schemas/` path violation (GD-F2) — real catch.
- **Did the phase mechanism help?**: Yes. Without v1.1's binding-standards scan addition, the schema would have shipped to a non-documented dir.
- **Refinement implied**: works as designed.

### P3: Research dispatch

- **What happened**: skipped. Research was already done in the original 2026-05-04 session (3 parallel slices).
- **Did the phase mechanism help?**: N/A for retroactive pass.

### P4: Synthesis & boundary statement

- **What happened**: §6 boundary table rewritten with slug-qualified cross-proposal references. Boundary statement (CI/CD validates rendered output / this validates authored input) preserved.
- **Did the phase mechanism help?**: Yes — slug-qualification surfaced previously-ambiguous cells.

### P5: Slug allocation & draft proposal

- **What happened**: slug already allocated (`prop-guardrails-0504`). Proposal already drafted. Dogfood applied: slug-prefixed headers, cross-cutting integration section.
- **Did the phase mechanism help?**: The header convention works as designed; the cross-cutting integration template addition was the right v1.1 call.
- **Refinement implied**: none.

### P6: Overlap audit (mandatory)

- **What happened**: ran category 6 (new) manually. Caught the structural-consistency violations.
- **Did the phase mechanism help?**: Yes — category 6 was the entire reason this pass surfaced fixable items.
- **Refinement implied**: none. Category 6 worked as designed.

### P7: Revision & supersession patch list

- **What happened**: applied audit findings (header rewrite, table updates, section addition, schema path move). F8 supersession (CI/CD §4.3 marker) was already closed by the parallel session before this pass started.
- **Did the phase mechanism help?**: Yes for the in-proposal revisions. The cross-session F8 closure was orchestrated outside P7 via the pending-action-note pattern, which itself is a P7-adjacent mechanism worth codifying.
- **Refinement implied**: P7's "land paths" list could explicitly add the pending-action-note pattern as a fourth option (alongside same-MR, tracked-OQ, defer-with-rationale). The seed case spawned it; this case validates it.

### P8: Stability declaration & handoff

- **What happened**: 12-item checklist run; SLUGS.md created retroactively (item 10); Status flipped Stable. Verdict: pass-with-concerns (one item, hub template change).
- **Did the phase mechanism help?**: Yes — every item was mechanically checkable. SLUGS.md absence was caught here, would have been silent otherwise.
- **Refinement implied**: none.

### P9: Case study capture

- **What happened**: this document. Decision-gate triggered by trigger 4 ("first-use of new SOP version") and trigger 1 ("novel failure mode identified" — GD-F3, GD-F4).
- **Did the phase mechanism help?**: Yes — the decision gate fired correctly; the synthesis-with-pre-mined-evidence pattern carries forward (this case is authored manually in-session, but the digest was the proposal's own change history rather than a separate Layer 2 extraction).

---

## Refinements the case study supports

1. **Add a "retroactive-application" note to the SOP** — explicitly handle the case where a proposal predates the SOP version it's being audited against. Skipped phases (P1, P3) are a feature, not a defect.
2. **Promote the pending-action-note pattern into P7's land-paths list** — fourth option alongside same-MR, tracked-OQ, defer-with-rationale. Used successfully for F8 closure across sessions.
3. **Consider a CLI helper for header rewriting** — `aigent-testing transcripts retro-slugify --proposal=<path> --slug=<slug>` could automate the sed-style rewrite. Defer until a second retroactive pass needs it.
4. **Document the SOP-version field convention in the proposal template** — the template has a placeholder but the original draft of this proposal omitted the field. Add an example with a populated `SOP version: research-and-proposal-authoring vX.Y` to the template.

---

## Cross-cutting questions surfaced

- **When a proposal is dogfooded against a newer SOP version, does its `SOP version` field record (a) the version it was authored against, (b) the version it was last audited against, or (c) both?** This proposal's field now reads "v1.1 (this proposal predates v1.0; v1.1 dogfood retroactively applied)" — informative but verbose. The template should pick a convention.
- **Is the dogfood pass itself a P9 case study, or a P6 audit re-run?** This document treats it as both (P6 audit + P9 case study) — they happened in the same session and the case study is the audit's evidence. Future versions might separate them.
- **Should the cross-cutting integration section have its own audit category?** Currently P6 category 5 (cross-repo blast radius) covers part of it; the template addition is in P5; the actual content is authored ad-hoc. A dedicated audit pass might catch under-flagged integration points.

---

## What this case adds beyond prior cases

1. **First retroactive-application case** — the prior three were "authored against the SOP" or "predates SOP entirely without dogfood". This is the first proposal that existed pre-SOP and got *dogfooded* against the SOP afterward. Distinct workflow.
2. **First case to reach `Status: Stable`** — seed case stopped at audit-and-revise; CI/CD and Phase 6 cases were retrospective (proposal was already in execution). This one closes the loop to handoff.
3. **First successful P9 invocation** — the case study itself is the first artifact produced under the v1.1 Phase 9 (case study capture) decision gate.
4. **First documented use of the pending-action-note cross-session handoff pattern** (F8). The seed case identified the pattern; CI/CD case noted it abstractly; this case shows it working end-to-end with a closed-loop resolution section.
5. **Quantifies retroactive-application cost** (~3× of initial-application). Useful for sizing future SOP-version migrations across the proposal corpus.

---

## Observations

- [observation] [trigger:retroactive-dogfood] First retroactive-application of an SOP version to a pre-existing proposal. Cost ~3× of initial-application. Cleanly executed via sed + targeted Edits + checklist, but mechanical scope was substantial #methodology
- [observation] [trigger:concurrent-session-coordination] Parallel session reset the local branch mid-pass after tagging the WIP commit for recovery. Recovery was trivial (commit was on origin); coordination message + recovery tag prevented confusion. Pattern worth promoting #cross-session-handoff
- [observation] [trigger:audit-category-6-validation] Category 6 (structural consistency) caught the F1 pattern that the SOP was authored to prevent — exactly the right finding from the right category #sop-design
- [observation] [trigger:p2-binding-standards-validation] P2 binding-standards scan caught a real path violation (`docs/schemas/` not in documented directory structure). v1.1's broader P2 scope produced a fix that wouldn't have surfaced under v1.0's narrower ADR-only scan #sop-design
- [observation] [trigger:status-stable-handoff] First proposal in the corpus to reach `Status: Stable` via the v1.1 P8 handoff checklist. SLUGS.md absence caught at step 10, created retroactively #methodology

---

## Relations

- analyzes [[Standard Procedure (research-and-proposal-authoring v1.1)]]
- companion_to [[agentic-guardrail-stack-05-04-2026.md]]
- evidence_for [[Research and Proposal Authoring SOP — v1.2 (proposed)]]
- relates_to [[Case Study — Guardrail Stack Proposal (2026-05-04)]]
- relates_to [[Case Study — CI/CD Pipeline Improvements Proposal (2026-04-13)]]
- relates_to [[Case Study — Phase 6 ML Platform Production-Readiness Proposal (2026-04-28)]]
- relates_to [[Cross-Case Analysis — research-and-proposal-authoring SOP v1.0]]
- closes_loop_with [[Pending F8 — CI/CD §4.3 Supersession Marker]]
