---
title: 'Case Study: prop-grounding-0709 (Grounding RAG + Telemetry + Model-Fitness) authoring'
type: note
permalink: meta/procedures/research-and-proposal-authoring/case-studies/grounding-telemetry-fitness-2026-07-09
version: 1.0
tags:
- case-study
- research-and-proposal-authoring
- prop-grounding-0709
- greenfield-assumption
- repo-grounded-research
---

# Case Study: prop-grounding-0709 authoring (2026-07-09)

## Purpose

Records the authoring of `prop-grounding-0709` ("Grounding RAG, AI Telemetry &
Model-Fitness" — roadmap Initiative A) through `research-and-proposal-authoring`
v1.2, to feed future SOP revisions. The headline is a **near-miss (GR-F1)**: the
predecessor roadmap's prose framed Initiative A as three greenfield builds, but
repo-grounded Phase-3 research found the substrate already carried the spine of all
three milestones — right-sizing the effort from a naive "greenfield quarter" to
~18–22 days. Unlike the sibling's `DR-F1` (doc *lagged* code), here the doc *ignored
existing* code; and the correction came from Phase 3, not Phase 2.

## Source

- Single Claude Code session, project `31.SMART_malcolm`, branch `langchain-poc`,
  2026-07-09. Layer-2 digest CLI unavailable → pre-mined in the main thread
  (documented fallback). Committed `4a00ab2d`.
- Parent SOP: `research-and-proposal-authoring` v1.2.

## Why this case is useful evidence

It is the **third** proposal authored under this SOP in this project (after
`prop-langgraph-0513` and `prop-dspy-route-0709`), and the **first with a clean
authoring**: the overlap audit returned `pass-with-concerns` with **0 blockers**
(the sibling hit 2). Two prior-case lessons paid off live — `P0` was hand-written
slug-prefixed to dodge the `DR-F2` template blocker, and the scope-OUT discipline
kept boundary findings to "complementary/clean." It isolates a new evidence class
(doc-over-scoping vs. existing code) and a new dependency class (a proposal
consuming a sibling's not-yet-built phase).

## Companion artifacts

- Proposal: `docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
- Companion: `docs/ai-integration/proposals/prop-grounding-0709/` (research-notes
  00–03, audit-report, supersession-patches, handoff-record)

## Session timeline

1. **Review request.** User: "review the future cutoff work draft against
   prop-dspy-route and begin formalizing into a proper proposal." Identified the
   draft as the DRAFT post-cutover roadmap (`2026-06-10-post-cutover-roadmap-exec-summary.md`),
   whose A3 slice was already carved into `prop-dspy-route-0709`. Dispatched a
   boundary-analysis agent (roadmap vs. the stable sibling) while reading the SOP.
2. **Phase 1 (scope gate).** `AskUserQuestion` offered four scopes (Initiative A
   full / A1 only / both A+B / B first). User selected **no option**, note only:
   **"A2 is less important right now."** → interpreted as Initiative A minus A2
   (A1+A3), stated back explicitly, and proceeded. Wrote `00-scope-statement.md`;
   allocated slug `prop-grounding-0709` early.
3. **Scope reversal.** User: **"Add the A2 work back in as a milestone (if
   appropriately sized) then proceed with phase 3."** A2 re-added as M-A2 (assessed
   milestone-sized: separable telemetry infra, ~1–1.5wk, parallel-safe with A1).
   Scope note rewritten; the boundary note flipped A2 from "deferred" to "owned
   here"; no draft rework (draft didn't exist yet).
4. **Phase 2 (prior-art).** `01-prior-art-and-boundary.md`, substantially
   pre-completed by the boundary agent. Verdict: warranted, partial-overlap,
   one-directional (dspy already ceded all of A1/A2/A3-residual).
5. **Phase 3 (research dispatch).** Five parallel repo-grounded slices (tier-aware
   RAG / Tier-0 generation / model-fitness matrix / corpus-fitness eval / A2
   telemetry) → `03-research-dispatch.md`. This is where GR-F1 surfaced.
6. **Phase 4 (synthesis).** `02-synthesis-and-boundary.md` — per-milestone
   "reuses vs net-new" table, boundary statement (path:line), supersession
   candidates, cross-cutting table.
7. **Phase 5 (draft).** `grounding-telemetry-fitness-07-09-2026.md` from the
   template; **P0 hand-written as `## prop-grounding-0709/P0:`**, deliberately
   avoiding the `DR-F2` template blocker.
8. **Phase 6 (overlap audit).** Overlap-auditor v1.1, synchronous. Verdict
   **`pass-with-concerns`** — 0 blockers, 3 concerns, 6 informational.
9. **Phase 7 (revision + supersession).** Fixed the 3 concerns + 6 citation drifts;
   wrote `supersession-patches.md` (4 patches to the roadmap A1/A2/A3 + OQs, land
   path = same MR, applied); added a revision-history block.
10. **Phase 8 (handoff).** 12/12 checklist; flipped Status→Stable; updated SLUGS +
    README; wrote `handoff-record.md`. Committed.

## Failure modes observed

### GR-F1 — Greenfield-assumption over-scoping; corrected by Phase 3, not Phase 2 (near-miss, novel)

The roadmap prose (`2026-06-10-post-cutover-roadmap-exec-summary.md:32-74`) presented
Initiative A as three builds (grounding RAG, telemetry, eval/matrix). Repo-grounded
Phase-3 research found the substrate **already carried the spine**:
`api/project/ai/rag.py:44-236` (OpenSearch k-NN + BM25/kNN + litellm-free Ollama
embeddings), the UUID-keyed `config/dashboards/catalog.py:42` catalog,
`tests/benchmark_models.py:133-142,753-770` (size/quant sweeps + `--runs`
averaging), and the shipped `malcolm_ai_audit/traces/checkpoints` templates + the
Dashboards saved-object pipeline. Effect: the milestone estimate collapsed from a
naive greenfield quarter to ~18–22 days ("extend, don't build").

**Root cause / near-miss**: had the Phase-3 briefs not been *repo-grounded* (each
slice was given concrete anchors and told to verify what already exists), the
proposal would have over-scoped Initiative A by a large factor. Phase 2's tool/file
enumeration checks what the proposal *creates* (already-shipped risk for new
artifacts) — it does **not** systematically probe what the proposal will *extend*.
The reuse discovery therefore landed in Phase 3.

**Inverse of `DR-F1`**: there, an ADR body *lagged* merged code; here, roadmap prose
*ignored* already-merged code. Both are doc-vs-code staleness, opposite directions.

### GR-F2 — Terse scope steer (AskUserQuestion non-selection + note) as an ambiguous signal (process)

The Phase-1 `AskUserQuestion` returned **no selected option** and a one-line note
("A2 is less important right now"). This was ambiguous (defer-entirely vs.
deprioritize-but-keep). Resolved by **restating the interpretation** (Initiative A
minus A2) before proceeding, then cleanly reversed one turn later ("add A2 back as a
milestone") with only a scope-note rewrite and no draft rework. The
non-selection-with-note is a legitimate scope signal the SOP doesn't currently name.

### GR-F3 — Proposal-level dependency on a sibling's *not-yet-built* phase (new dependency class)

M-A3 (matrix + corpus-fitness eval) **consumes** `prop-dspy-route-0709/P1` (its
versioned corpus store, `route_metric`/`param_score`, CI floor) — a phase that does
not exist yet. The audit confirmed this is correctly modeled as an *unbuilt*
dependency (not an already-shipped claim), and the handoff record sequences M-A3
after the sibling's P1 stabilizes. This is distinct from prior boundary cases, which
partitioned ownership of *existing* artifacts.

### GR-F4 — Citation line-drift from a large hand-authored draft (concern, recurring)

Same class as `DR-F3`: the audit flagged an audit-middleware path (`middleware/audit.py`
→ real `agent/middleware/audit.py`, `_redact_params` at :178 not :162, with a decoy
top-level `audit.py` compounding it) plus six informational line/path drifts. A
persistent hazard of hand-authoring long proposals with many anchors.

## Annotation against the SOP's phase shape

- **Phase 1** — the four-option `AskUserQuestion` gate worked, but surfaced GR-F2:
  the user answered *out-of-band* (no option + note). The restate-interpretation
  reflex handled it; the SOP could name the pattern.
- **Phase 2** — **structural gap (GR-F1).** The prior-art enumeration is oriented to
  what the proposal *creates* (already-shipped check) and did not systematically
  enumerate the substrate the proposal would *extend*. The reuse discovery came in
  Phase 3, later than ideal for sizing.
- **Phase 3** — **the hero.** Repo-grounded, near-independent slices (each handed
  concrete anchors and told to verify existing code) are exactly what caught GR-F1.
  Strong evidence that Phase-3 briefs should always be repo-grounded, not purely
  external-knowledge.
- **Phase 5** — smooth; the `DR-F2` lesson was applied proactively (slug-prefixed
  `P0`), so the template blocker did **not** re-trip a third time.
- **Phase 6** — worked as designed; caught a real path error (F1) that would have
  misdirected an implementer, plus the P0-table omission (identical to the sibling's
  own post-audit fix) and the OQ-003 over-claim. 0 blockers — the first clean-ish
  authoring in-project.
- **Phase 7** — subtractive/corrective only; no re-audit needed (no new overlap
  surface added). 4 supersession patches landed same-MR against the roadmap.
- **Phase 8** — 12/12 handoff checklist; clean flip to Stable.

## Refinements this case supports

1. **Phase 2 step addition — "extension surface" enumeration.** Add an explicit
   instruction: for every capability the proposal will *extend* (not just create),
   grep the tree for the existing implementation and record it, so milestone sizing
   reflects reuse from the start. This is the direct GR-F1 fix and complements the
   existing already-shipped check (which covers *new* artifacts).
2. **Phase 3 brief mandate — repo-grounded slices.** Codify that research briefs
   supply concrete repo anchors and require "what already exists?" verification.
   Phase 3 caught GR-F1 precisely because the briefs did this by initiative.
3. **Phase 1 note on out-of-band scope answers.** Name the `AskUserQuestion`
   non-selection-with-note pattern (GR-F2) and prescribe the restate-interpretation
   reflex before proceeding.
4. **Handoff — cross-proposal unbuilt-dependency callout.** When a proposal consumes
   a sibling's not-yet-built phase (GR-F3), the handoff record must sequence the
   consuming milestone after the producing phase stabilizes (done here; worth
   formalizing).

## Cross-cutting questions surfaced

- Should a roadmap/exec-summary that predates implementation carry a "verify against
  current code before sizing" banner, given prose ages against a moving codebase in
  *both* directions (GR-F1 over-scope, DR-F1 under-scope)?
- When two proposals share a decision surface (here the `malcolm_ai_telemetry-*`
  index name, OQ-003), which proposal "owns" the resolution, and how is the
  supersession propagated to the *other* proposal's open-questions without editing a
  stable sibling? (Handled here via a same-MR roadmap marker + an informational note;
  a convention would help.)

## What this case adds beyond prior cases

- **dspy-optimized-routing-2026-07-09 (DR-F1)** was doc-*lagging*-code (ADR patch
  index behind merged patches); **GR-F1 is the inverse** — doc *ignoring* existing
  code — and argues for a Phase-2 *extension-surface* enumeration rather than a
  supersession-ledger read.
- **DR-F2** recommended fixing the template's non-slug-prefixed `P0`; **this case
  validates the workaround** (hand-written slug-prefixed P0 → the blocker did not
  recur), strengthening the case for the template fix.
- **guardrail-stack-2026-05-04 (F-series)** established the audit gate on a
  needs-revision incident; this is the first in-project **`pass-with-concerns`,
  0-blocker** run — evidence the gate is cheap when Phase 2/3 are repo-grounded.
- **GR-F3 (unbuilt-sibling-phase dependency)** is a dependency class none of the
  prior boundary cases (which partitioned *existing* artifacts) covers.

## Observations

- [Repo-grounded Phase-3 research caught that the roadmap over-scoped Initiative A as greenfield; substrate already existed] [trigger:novel-failure-mode] #greenfield-assumption #repo-grounded-research
- [Phase 2's already-shipped check covers new artifacts but not the extension surface; the reuse discovery landed in Phase 3] [trigger:novel-failure-mode] #prior-art-gap
- [AskUserQuestion returned no selection + a one-line note; restating the interpretation before proceeding resolved the ambiguity] [trigger:optional] #scope-gate
- [A proposal consuming a sibling's not-yet-built phase is a distinct dependency class; handoff sequences it after the producer stabilizes] [trigger:novel-failure-mode] #cross-proposal-dependency
- [Hand-written slug-prefixed P0 avoided the DR-F2 template blocker on the third proposal] [trigger:optional] #template-tension
- [Overlap audit caught a wrong middleware path (agent/middleware/audit.py) that a decoy top-level audit.py made misleading] [trigger:audit-pass-with-concerns] #citation-drift
- [OQ-003 telemetry index naming resolved in the new proposal + marked at the roadmap source; underscore matched the repo-wide convention] [trigger:sibling-modified] #cross-proposal-naming

## Relations

- relates_to [[dspy-optimized-routing-2026-07-09]]
- relates_to [[langgraph-migration-malcolm-fork-2026-05-13]]
- relates_to [[guardrail-stack-2026-05-04]]
- analyzes [[prop-grounding-0709]]
