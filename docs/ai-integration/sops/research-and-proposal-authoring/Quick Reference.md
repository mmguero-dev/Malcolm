---
title: Quick Reference
type: note
permalink: meta/procedures/research-and-proposal-authoring/quick-reference
version: 1.2
tags:
- quick-reference
- research-and-proposal-authoring
---

# Research and Proposal Authoring — Quick Reference

The 60-second version of the SOP. Full procedure: `basic-memory://meta/procedures/research-and-proposal-authoring/standard-procedure`.

## What this SOP does

Turns an idea into a stable, audit-passed proposal that the downstream `hierarchical-initiative-planning` SOP can consume without re-litigating overlap.

## When to use

- New initiative spanning more than a single feature
- Multiple parallel initiatives in flight (overlap risk)
- Idea touches files/tools that other proposals introduce or are introducing

## When NOT to use

- Single-feature work → spec-kit
- Architectural decisions only → ADR (`docs/adr/NNN-*.md`)
- Bug fixes or routine maintenance → git directly
- Idea capture / brainstorming → basic-memory note

## The 9 phases

| Phase | What | Time | Output |
|---|---|---|---|
| P1 | Scope intake & stability check | 15-30m | Written scope statement, alternative-outcome decision |
| P2 | Prior-art search (**MANDATORY**) | 15-45m | `prior-art-summary.md` with `superseded`/`partial overlap`/`adjacent`/`clean` verdict |
| P3 | Research dispatch (parallel agents) | 30-90m | Per-slice research reports |
| P4 | Synthesis & boundary statement | 30-60m | Recommendation + boundary claims with path:line citations |
| P5 | Slug allocation & draft proposal | 60-180m | Proposal at `docs/proposals/<name>-<MM-DD-YYYY>.md` |
| P6 | Overlap audit (**MANDATORY**) | 20-45m | Audit report; verdict `pass`/`pass-with-concerns`/`needs-revision` |
| P7 | Revision & supersession patch list | 30-90m | Revised proposal + `supersession-patches.md` |
| P8 | Stability declaration & handoff | 15-30m | `Status: Stable` + handoff checklist passing |
| P9 | Case study capture (conditional) | 5-45m | Case study in `case-studies/` (or logged skip) — invokes `case-study-capture` sub-procedure |

## Slug format

`prop-<short>-<MMDD>` — e.g., `prop-cicd-0413`, `prop-guardrails-0504`. Registered in `<project>/docs/proposals/SLUGS.md`. Phase headers in proposal: `## <slug>/P1: ...`. Cross-proposal refs: `<other-slug>/<section>`. **Never** bare `Phase N`.

## Phase 6 audit — six fixed check categories

1. Tool / concept overlap
2. Filesystem-artifact overlap
3. Boundary-claim verification (every "X owns Y" cites path:line)
4. Already-shipped check (every "this proposal will create X" verified)
5. Cross-repo / cross-project blast radius
6. Structural consistency (duplicate section numbers, broken anchors, slug-naming violations) — added v1.1

Audit prompt template: `agents/overlap-auditor.md`. Verdict format: `pass | pass-with-concerns | needs-revision`. Findings numbered `F1`, `F2`, ...

## Handoff checklist (Phase 8)

| # | Item |
|---|---|
| 1 | Proposal exists at stable path |
| 2 | Status reads `Stable` (not `Draft`) |
| 3 | Phase headers slug-prefixed |
| 4 | Cross-proposal refs slug-qualified |
| 5 | Boundary claims cite path:line |
| 6 | Audit verdict `pass` or `pass-with-concerns` |
| 7 | Supersession patches applied or tracked |
| 8 | Phases sized in milestone-derivable units |
| 9 | Risks and Open Questions populated |
| 10 | SLUGS.md entry committed |
| 11 | Planning-tree path specified in handoff record (`planning/<slug>-<descriptive-name>/`) |
| 12 | Large proposals (>3d): no `prop-<slug>/<phase-slug>` branches pushed before checklist completes |

## Failure modes the SOP prevents

| F# | Failure | Phase that catches |
|---|---|---|
| F1 | Phase-N namespace collision between proposals | P5 (slug-prefixed headers) |
| F2 | Obsolete-by-already-shipped content | P2 (prior-art) + P6.4 (already-shipped check) |
| F3 | Filesystem-artifact collision | P2 + P6.2 |
| F4 | Boundary-claim drift | P4 evidence req + P6.3 |
| F5 | Tool/concept misclassification | P6.1 |
| F6 | Vague boundary statement | P4 evidence req |
| F7 | Audit was discretionary | P6 mandatory |
| F8 | Silent supersession | P7 patch list + Phase 8 handoff |
| F9 | Cross-project blast radius under-flagged | P1 + P6.5 |

## Key paths

- Standard Procedure: `basic-memory://meta/procedures/research-and-proposal-authoring/standard-procedure`
- Proposal template: `meta/procedures/research-and-proposal-authoring/proposal-template.md`
- Audit prompt: `meta/procedures/research-and-proposal-authoring/agents/overlap-auditor.md`
- Prior-art helper: `meta/procedures/research-and-proposal-authoring/agents/prior-art-searcher.md`
- Research dispatcher: `meta/procedures/research-and-proposal-authoring/agents/research-dispatcher.md`
- Case studies: `meta/procedures/research-and-proposal-authoring/case-studies/`
- Project slug registry: `<project>/docs/proposals/SLUGS.md`

## Downstream

- Stable proposal hands off to `basic-memory://meta/procedures/hierarchical-initiative-planning/standard-procedure` Phase 1.
- Phase 1 input contract is satisfied by this SOP's Phase 8 handoff checklist.
