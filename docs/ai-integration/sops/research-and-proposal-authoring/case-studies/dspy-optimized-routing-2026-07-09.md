---
title: 'Case Study: prop-dspy-route-0709 (DSPy-Optimized Routing) authoring'
type: note
permalink: meta/procedures/research-and-proposal-authoring/case-studies/dspy-optimized-routing-2026-07-09
version: 1.0
tags:
- case-study
- research-and-proposal-authoring
- prop-dspy-route-0709
- overlap-audit
- stale-baseline-drift
---

# Case Study: prop-dspy-route-0709 authoring (2026-07-09)

## Purpose

Records the first-pass authoring of `prop-dspy-route-0709` (DSPy-optimized routing
+ CI-gated eval harness) through `research-and-proposal-authoring` v1.2, to feed
future SOP revisions. The headline is a **new failure mode (DR-F1)**: authoring
against an ADR *body* whose patch index lagged the merged *code* state, which the
Phase-2 prior-art scan did not catch but the Phase-6 overlap audit did.

## Source

- Single Claude Code session, project `31.SMART_malcolm`, branch `langchain-poc`,
  2026-07-09. Layer-2 digest CLI unavailable → pre-mined in the main thread
  (documented fallback).
- Parent SOP: `research-and-proposal-authoring` v1.2.

## Why this case is useful evidence

It is the **second** proposal authored under this SOP in this project (after
`prop-langgraph-0513`), and the **first** where the overlap audit returned
`needs-revision` on a *substantive* blocker rather than cosmetics. It isolates a
prior-art gap (Phase 2 read the ADR but not the sibling's supersession-patch
ledger) and shows Phase 6 functioning as the intended backstop.

## Companion artifacts

- Proposal: `docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md`
- Companion: `docs/ai-integration/proposals/prop-dspy-route-0709/` (research-notes
  00–03, audit-report with re-audit, supersession-patches, handoff-record)

## Session timeline

1. **Pre-SOP exploration.** User asked for work items (test existing routing /
   routing experiments / DSPy integration). Three parallel Explore agents mapped
   routing, tests, and the LLM-provider layer; direct reads of `agent/safety.py`,
   `benchmark_models.py`, ADR-007, and the post-cutover roadmap. Delivered a
   three-track backlog inline.
2. **SOP invocation.** User: "feed this into our proposal writing SOP." Read the
   SOP, template, overlap-auditor prompt, SLUGS, README.
3. **Phase 1 (scope gate).** Used `AskUserQuestion` for the four gating decisions:
   scope breadth (Core: eval + DSPy + R1–R3), standalone vs extension (standalone,
   boundary-cite A3), execution mode (full end-to-end), slug (`prop-dspy-route-0709`).
   Wrote `00-scope-statement.md`.
4. **Phase 2 (prior-art).** Ran the mechanical scans (merges, worktrees, branches,
   ADRs, AGENTS.md). Wrote `01-prior-art-summary.md` — read ADR-007 in depth **but
   not `prop-langgraph-0513/supersession-patches.md`** (the gap that became DR-F1).
5. **Phase 3 (research dispatch).** 3 parallel general-purpose agents (optimizers /
   provider-integration / eval+confidence). All grounded with URLs. Confirmed Mode
   A, the real LiteLLM supply-chain incident, and the `dspy.Assert` deprecation.
6. **Mid-run scope addition.** User: "incorporate the evolutionary testing
   framework." Mapped to GEPA; dispatched a 4th focused research agent; elevated
   GEPA to a first-class track (`P5.2`) without destabilizing the draft.
7. **Phase 4–5 (synthesis + draft).** Wrote `02-synthesis-and-boundary.md`,
   allocated the slug in SLUGS.md, authored the 7-phase proposal from the template.
8. **Phase 6 (overlap audit).** Dispatched the versioned auditor synchronously.
   **Verdict `needs-revision`** — 2 blockers (F1 already-shipped, F2 slug-prefix),
   4 concerns, 3 informational.
9. **Phase 7 (revision).** Verified the post-M3 patch state directly
   (`safety.py:811,949`), rebased T4, fixed cascades + citations, filed
   `supersession-patches.md`. Re-verified anchors, then re-dispatched the same
   auditor → **`pass`** (0 blockers, 0 concerns).
10. **Phase 8 (handoff).** 12/12 checklist, flipped to Stable, updated SLUGS +
    README, filed `handoff-record.md`.

## Failure modes observed

### DR-F1 — Stale-baseline drift: ADR body lagged merged code (BLOCKER)

The proposal's defect-fix phase (T4) targeted three defects it read from ADR-007's
"Patch-15/16 candidates" list (`docs/adr/007-langgraph-orchestrator.md:664`). But
ADR-007's patch **index stops at 14**; Patches 15–19 had already merged into
`langchain-poc`. Consequently **T4(a) (the two-step step-2 fix) was already
shipped by Patch 15**, and **T4(c) (the async `StructuredTool` defect) had been
reframed as latent by Patch 18** (Patch 16 was a misdiagnosis). Only T4(b)
(`safety_disabled` dead-TODO) was genuinely open.

**Root cause**: the Phase-2 prior-art scan read the ADR (a body that presents
itself as authoritative) but **not the sibling proposal's
`supersession-patches.md` ledger**, where the true post-M3 patch state lives. An
ADR is a point-in-time decision record; its "candidates" list ages. The
authoritative current state was one file over.

**Caught by**: Phase 6 audit category 4 (already-shipped check) — exactly the
"highest-cost failure to miss" the category exists for. Not caught by Phase 2.

### DR-F2 — Template's own Phase 0 header violates the slug-prefix mandate (BLOCKER, structural)

`proposal-template.md` ships `## Phase 0: Aigentic workflow pattern` and
`### 0.1` / `### 0.2` literally — not slug-prefixed. The SOP's Phase-5 quality bar
and the audit's category 6 both require **every** phase header slug-prefixed. Copying
the template verbatim therefore plants a structural blocker. (The sibling
`prop-langgraph-0513` had already hand-fixed this to `## prop-langgraph-0513/P0:`,
but the template was never updated, so each new proposal re-trips it.)

### DR-F3 — Citation line-drift from a large hand-authored draft (concern, recurring)

Two path:line citations were wrong on first draft (`migration:63` pointed at a
diagram border; `benchmark_models.py:413` at `graph.invoke`, not `has_params`).
Same class as the sibling's citation-drift; a hazard of hand-authoring long
proposals with many anchors.

## Annotation against the SOP's phase shape

- **Phase 1** — the four-question `AskUserQuestion` gate worked cleanly; scope
  stayed stable through Phase 8. The scope-OUT list (R4/R5/R6 → roadmap) is what
  kept the overlap audit's boundary findings to "complementary/clean."
- **Phase 2** — **partial miss.** The scan enumerated the ADR but the prior-art
  step has no explicit instruction to read a sibling proposal's
  `supersession-patches.md` / patch-index. This is the DR-F1 gap.
- **Phase 3** — parallel research with URL-grounding was high-value; the mid-run
  GEPA addition slotted in as one more agent with no rework — evidence the
  research-dispatch step tolerates incremental scope well.
- **Phase 5** — template copy re-planted DR-F2; otherwise smooth.
- **Phase 6** — **worked as designed.** The mandatory audit caught both blockers;
  category 4 caught DR-F1, category 6 caught DR-F2. Without it the proposal ships
  a phase of already-done work.
- **Phase 7** — the re-audit (same agent, resumed) gave a clean `pass` verdict
  cheaply, satisfying handoff item 6 honestly rather than self-clearing.

## Refinements this case supports

1. **Phase 2 step addition — sibling supersession-ledger scan.** Add an explicit
   Phase-2 instruction: for every sibling proposal in adjacent territory, read its
   `prop-<slug>/supersession-patches.md` (or patch index) — **the ADR/proposal body
   is not authoritative for post-stabilization patch state.** This is the direct
   DR-F1 fix and generalizes (any long-lived doc with an appended patch ledger).
2. **Template fix — slug-prefix Phase 0.** Change `proposal-template.md` to
   `## {{slug}}/P0:` (+ `{{slug}}/P0.1`) so the template stops planting the DR-F2
   blocker. Two proposals in a row hand-fixed the same thing.
3. **Audit-category-4 hint.** The overlap-auditor prompt could name
   "supersession-patches.md / patch-index of any sibling" as a required source for
   category 4, formalizing what this audit did by initiative.

## Cross-cutting questions surfaced

- Should ADRs whose decisions later accrue patches carry a "current state lives in
  X" pointer at the top, so a reader of the body isn't misled by an aging
  candidate list? (Relevant beyond this SOP.)
- Is "re-audit after subtractive revision" always required, or only when revisions
  add overlap surface? This case treated a purely-subtractive fix as re-audit-worthy
  to satisfy the handoff checklist; a lighter "verify-only" verdict path might be
  warranted.

## What this case adds beyond prior cases

- **guardrail-stack-2026-05-04 (F-series)** established the audit gate; this case is
  the first *in-project* instance where category 4 caught a real already-shipped
  blocker — validating the gate on live evidence, not the seed incident.
- **cicd (CC-F2)** was structural-consistency within one doc; **DR-F2** is
  structural, but sourced from the *template itself* — a new sub-class (the
  scaffolding plants the defect).
- **DR-F1 is genuinely new**: none of the prior cases involve *doc-vs-code staleness*
  where the authoritative state had moved to a sibling's patch ledger. It argues for
  a Phase-2 source the SOP doesn't currently name.

## Observations

- [Phase 6 audit caught an already-shipped phase that Phase 2 missed] [trigger:audit-needs-revision] #overlap-audit #already-shipped
- [ADR "Patch-N candidate" lists age; the live patch state lived in the sibling's supersession-patches.md] [trigger:novel-failure-mode] #stale-baseline-drift
- [proposal-template.md's own `## Phase 0` header violates the SOP's slug-prefix mandate; two proposals hand-fixed it] [trigger:novel-failure-mode] #template-tension
- [mid-run scope addition (GEPA) absorbed via one incremental research agent with no draft rework] [trigger:optional] #research-dispatch
- [re-audit via resumed same-agent gave a cheap clean verdict, satisfying handoff item 6 honestly] [trigger:optional] #re-audit

## Relations

- relates_to [[langgraph-migration-malcolm-fork-2026-05-13]]
- relates_to [[guardrail-stack-2026-05-04]]
- relates_to [[cicd-pipeline-2026-04-13]]
