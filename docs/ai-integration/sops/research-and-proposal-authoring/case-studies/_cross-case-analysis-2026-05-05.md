---
title: Cross-Case Analysis — research-and-proposal-authoring SOP v1.0
type: note
permalink: meta/procedures/research-and-proposal-authoring/case-studies/cross-case-analysis-2026-05-05
version: 1.0
tags:
- cross-case-analysis
- sop-development
- research-and-proposal-authoring
- v1.0-assessment
- v1.1-input
---

# Cross-Case Analysis — research-and-proposal-authoring SOP v1.0

**Date**: 2026-05-05
**Scope**: assess SOP v1.0 against three case studies — `guardrail-stack-2026-05-04` (seed), `cicd-pipeline-2026-04-13`, `phase-6-ml-2026-04-28`.
**Purpose**: identify what v1.0 design choices the cases validate, what gaps they surface, and which v1.1 changes have evidence backing.

## Cases under analysis

| Slug | Pattern | Size | Window | Distinguishing feature |
|---|---|---|---|---|
| `guardrail-stack-2026-05-04` (seed) | Single-session draft | ~5d effort | 1 day | Failure modes only caught because user requested audit |
| `cicd-pipeline-2026-04-13` | Long-lived multi-revision | ~37–39h, 6 phases | 3+ weeks, ongoing | Inline supersession chain (kaniko→BuildKit→Buildah); retroactive planning tree |
| `phase-6-ml-2026-04-28` | Themes-for-handoff | Multi-milestone | 1 day → 1 week | Authored explicitly for downstream SOP; produced v1.0→v1.1 of planning SOP |

Total numbered failure modes across the corpus: 21 (F1–F9 seed + CC-F1–CC-F6 + P6-F1–P6-F6). 11 are net-new beyond the seed.

## Failure-mode taxonomy by SOP design response

### Validated (v1.0 design holds; case is reinforcement)

| Failure mode | v1.0 mechanism | Case evidence |
|---|---|---|
| F1 / CC-F1 (namespace collision) | P5 slug-prefixed phase headers | CI/CD case shows the slug convention exists at branch level but was never applied to phase headers — exactly the gap v1.0 closes |
| F7 (audit was discretionary) | P6 mandatory gate | CI/CD case ran a 4-agent audit on 2026-04-14 that caught real issues; Phase 6 case ran inline 10-gap audit before drafting |
| F2 (already-shipped) | P2 prior-art + P6.4 already-shipped check | Both new cases would have benefited; specifically CI/CD's `#ArgoApplication` shipped during seed-case authoring is the canonical instance |

### Refined (v1.0 mechanism right, scope incomplete)

| Failure mode | v1.0 mechanism | Refinement needed |
|---|---|---|
| P6-F1 (doc-review / binding-standards gap) | P2 prior-art search includes ADRs | **Expand P2 to include `docs/<category>/AGENTS.md` files and binding-standards docs** (e.g., `docs/certificates/certificate-management.md` was the actual contradiction source in Phase 6's M1 incident). The downstream planning SOP got this in v1.1; the upstream proposal SOP needs the same coverage. |
| F8 / CC-F3 (silent supersession) | P7 supersession patch list | **Extend to inline section-level supersession chains within one proposal**. CI/CD's §5.1 → §5.1.1 → §5.1.2 over 4 days, each spawning an ADR, is a class v1.0's P7 doesn't address (P7 assumes external/sibling supersession). |

### Gap (v1.0 has no mechanism)

| Failure mode | Description | Recommended v1.1 mechanism |
|---|---|---|
| CC-F2 (structural duplication) | §5.2/§5.3 duplicated in CI/CD proposal; survived 3 weeks + 4 audits | **Audit category 6: structural consistency.** Grep `^### N\.M ` for repeated headers; flag any. |
| CC-F4 (deployment dependencies hidden) | Phase 3.1 "local-complete since 2026-04-15"; push blocked on `gitlab.skynet` DNS | **P1 step 5: deployment-dependencies enumeration.** "What infrastructure must be reachable to *complete* (not just plan) each phase?" |
| CC-F5 (retroactive planning tree) | CI/CD shipped ~30% of effort before planning tree existed | **P8 shipping-threshold gate.** Large proposals (>3d effort) MUST hand off to planning SOP before any phase ships. Branch creation `prop-<slug>/<phase-slug>` requires a planning tree to exist. |
| CC-F6 (mid-flight scope expansion) | §5.0 (runner readiness) added as NEW to Phase 5; not in original proposal | **OQ class: `phase-scope-expansion`.** When a phase grows in scope mid-execution, the expansion is captured as a tracked OQ; >25% expansion triggers a Phase 7 re-audit. |
| P6-F2 (OQ pre-resolution) | OQ-A, OQ-C, OQ-E carried inline user leanings before formal SOP intake | **Stance needed.** Either ban (preserves planner agency) or codify (record pre-resolutions explicitly with `pre-resolved-by:` field, distinct from open OQs). Recommend codify; the planner should see the lean and decide whether to investigate further. |
| P6-F3 (planning-tree path mismatch) | Phase 6 planning was at `planning/M1-...` flat, then refactored to `planning/phase-6-ml-...` nested | **P8 handoff checklist item:** specify the planning-tree path (`planning/<slug-or-initiative-name>/`). Downstream SOP's Phase 1 expects this path. |
| P6-F4 (ADR spawned mid-execution) | ADR-008 spawned during M1 implementation despite thorough audit | **Process note (not failure).** Distinguish "we forgot this" (P2 gap) from "execution revealed a new constraint" (legitimate ADR). v1.1 SOP should normalize the latter and add a check to log it back to the proposal's audit trail. |
| P6-F5 (project-level phase namespace) | Phase 5 → Phase 6 → Phase 7 of clusterbase-holos history is a third namespace beyond proposal slugs and proposal-internal phases | **Slug allocation guidance.** When a proposal *is* a project-level phase (e.g., Phase 6 ML Platform), the slug should reflect it (`prop-phase-6-ml-0428`). Add a P5 sub-step: "if this proposal is a project-level phase, encode it in the slug." |
| P6-F6 (cross-cutting integration points) | Phase 6 listed Vault paths, Traefik registry, Keycloak realm, OBC creation — explicit cross-cutting deps without a template slot | **Template addition.** New required section in `proposal-template.md`: `## Cross-Cutting Integration Points` between Architecture and Phases. |

## What v1.0 got right

- **Symmetry with downstream SOP** — 8-phase structure mirroring `hierarchical-initiative-planning` is correct. Phase 6 case explicitly framed itself for handoff; the seam is clean.
- **Slug naming convention** — CI/CD case demonstrates the convention works at branch level and would close the namespace gap if applied to phase headers.
- **Mandatory audit gate** — both new cases ran audits informally; v1.0's mandatory P6 just makes a working pattern non-skippable.
- **Per-project SLUGS.md** — no case has surfaced a cross-project collision yet; per-project registry is right for now.
- **Proposal template enforced** — both new cases would benefit; Phase 6 case shows themes-shape variant exists, which v1.0 doesn't yet handle.

## What v1.0 got wrong or under-specified

1. **Single-shape proposal template** — assumes phases-shape; Phase 6 used themes-shape. Need to either extend template or document selection guidance.
2. **No long-lived-proposal handling** — v1.0 reads as a one-shot authoring procedure. CI/CD shows proposals can be 3+-week revision processes with rolling supersession. No phase covers the "proposal is alive and evolving" state.
3. **Audit prompt hadn't seen CC-F2** — duplicate-header detection isn't in any of v1.0's five categories. Add as category 6.
4. **Handoff checklist lacks shipping threshold** — nothing prevents shipping phases before planning-tree handoff.
5. **No cross-cutting integration template slot** — Phase 6 had to invent the section.
6. **OQ pre-resolution undefined** — Phase 6 set inline user leanings; v1.0 doesn't address.

## Convergent themes across all three cases

| Theme | Cases | Implication |
|---|---|---|
| Namespace problems at multiple levels | seed (proposals), CI/CD (branches vs headers), Phase 6 (project-level phases) | Slug allocation needs to encode all three potential namespace sources |
| Mid-flight evolution is poorly handled | CI/CD (inline supersession, retroactive planning, scope expansion), Phase 6 (ADR spawn) | v1.0 is a single-pass author-and-handoff procedure; needs a "proposal-in-progress" sub-procedure |
| Boundary/standards enumeration is incomplete | seed (sibling proposals), Phase 6 (binding standards), CI/CD (deployment deps) | P2 prior-art search needs broader scope: not just sibling proposals, also binding standards, also infrastructure dependencies |
| Structural hygiene of the proposal isn't audited | CI/CD §5.2/§5.3 duplication | P6 audit needs a category for the proposal's own structure |

## Recommended v1.1 changes (ranked by evidence weight)

| # | Change | Cases supporting | Effort |
|---|---|---|---|
| 1 | P6 audit category 6: structural consistency (duplicate headers, internal-link rot) | CC-F2 | S |
| 2 | P2 expansion: search `docs/<category>/AGENTS.md` and binding-standards docs | P6-F1, also matches v1.1 of downstream SOP | S |
| 3 | P5 template addition: `## Cross-Cutting Integration Points` section | P6-F6 | S |
| 4 | P8 shipping-threshold gate: large proposals must hand off before phases ship | CC-F5 | M |
| 5 | P8 handoff checklist item: specify planning-tree path | P6-F3 | XS |
| 6 | P5 template variant: themes-shape selection guidance | P6 overall | M |
| 7 | OQ class: `phase-scope-expansion` with re-audit trigger at 25% growth | CC-F6 | M |
| 8 | P7 expansion: inline section-level supersession chain pattern | CC-F3 | M |
| 9 | P1 step: deployment-dependencies enumeration | CC-F4 | S |
| 10 | OQ pre-resolution: `pre-resolved-by:` field convention | P6-F2 | S |
| 11 | Slug allocation: project-level phase encoding guidance | P6-F5 | XS |

Total: ~3–5 hours of authoring effort if all 11 are applied. Items 1–5 are the highest-evidence-per-effort and could ship as v1.1 alone; items 6–11 are weaker evidence and could defer to v1.2 or wait for further case studies.

## Failure modes NOT yet observed (v1.0 may still hold)

- **F3 (filesystem-artifact collision)** — seed only. CI/CD and Phase 6 didn't surface it.
- **F5 (tool/concept misclassification)** — seed only.
- **F9 (cross-project blast radius)** — seed only; Phase 6 hub-template change was flagged but not as failure.

These don't need v1.1 changes yet; v1.0 mechanisms appear sufficient until a fourth case surfaces evidence.

## Should v1.1 ship now?

**Lean: ship items 1–5 as v1.1 in a single revision.** Highest-evidence, lowest-effort, all backed by concrete case-study failures. Hold items 6–11 for v1.2 pending more evidence — especially items 6 (themes vs phases) and 10 (OQ pre-resolution philosophy), which are stance questions where one more case could swing the design.

**Alternative: hold all of v1.1 until 1–2 more cases land**, treating these three as the seed batch and waiting for a fourth (e.g., the next real proposal authored using v1.0). Risk: v1.0 ships into use with known gaps that the next author will hit.

## Observations

- [observation] [trigger:case-density] Three case studies surfaced 11 net-new failure modes, of which 5 are actionable v1.1 changes with strong evidence. Ratio of evidence-to-noise was higher than expected for a seed-case + 2-case batch — suggests case studies are paying off as an SOP-development methodology #sop-development
- [observation] [trigger:long-lived-proposals] CI/CD case revealed a class v1.0 didn't anticipate: proposals that live for weeks with rolling revision, supersession chains, and partial shipping. Either v1.1 must address this OR v1.0 should explicitly scope-out long-lived proposals and treat them as a separate procedure #sop-design
- [observation] [trigger:downstream-co-evolution] The downstream SOP's v1.0→v1.1 migration was triggered by a Phase 6 incident; the upstream SOP's v1.0→v1.1 evidence comes partly from the same Phase 6 case. SOPs in a chain co-evolve from shared incidents. Worth tracking explicitly #sop-design

## Relations

- analyzes [[Case Study — Guardrail Stack Proposal (2026-05-04)]]
- analyzes [[Case Study — CI/CD Pipeline Improvements Proposal (2026-04-13)]]
- analyzes [[Case Study — Phase 6 ML Platform Production-Readiness Proposal (2026-04-28)]]
- assesses [[Standard Procedure (research-and-proposal-authoring v1.0)]]
- input_for [[Research and Proposal Authoring SOP — Changelog v1.1 (proposed)]]
