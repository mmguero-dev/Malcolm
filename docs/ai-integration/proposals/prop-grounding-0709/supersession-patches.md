# Supersession Patches — prop-grounding-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 7
**Date**: 2026-07-09
**Land path (all)**: **same MR as this proposal** — the affected upstream
(`2026-06-10-post-cutover-roadmap-exec-summary.md`) is a DRAFT in `main`, not on an
in-flight branch, so the markers land alongside the new proposal (cleanest path per SOP
Phase 7 step 3). The `prop-dspy-route-0709` confirmation is informational only (no edit
required to a stable sibling).

---

## Patch 1: roadmap A1 (Tiered grounding RAG layer)

**Affected file**: `docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md`
**Section**: `### A1 — Tiered grounding RAG layer`
**Action**: add formalization marker at top of section.
**Exact text**:

> **Status (2026-07-09)**: formalized by `prop-grounding-0709/P1–P2`
> (`docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`). Phase-3
> research found A1 is **extension of the existing `rag.py` k-NN/hybrid retrieval + the
> UUID-keyed `config/dashboards/*.yml` catalog**, not a greenfield build.

**Land via**: same MR.

---

## Patch 2: roadmap A2 (Agent telemetry into OpenSearch)

**Affected file**: same roadmap doc
**Section**: `### A2 — Agent telemetry into Malcolm-native OpenSearch`
**Action**: add formalization marker + record the OQ-003 naming resolution at source
(the roadmap's hyphenated `malcolm-ai-telemetry-*` spelling is the outlier).
**Exact text**:

> **Status (2026-07-09)**: formalized by `prop-grounding-0709/P5`. Initially deferred,
> re-added as milestone M-A2 on user direction. **Index-naming resolved (OQ-003):** use
> `malcolm_ai_telemetry-*` (**underscore**), matching the repo-wide `snake_case-suffix`
> convention (`arkime_sessions3-*`, shipped `malcolm_ai_audit/traces/checkpoints`); the
> hyphenated spelling below is superseded. The coupling half of OQ-003 (same-cluster vs
> isolated) remains open in the proposal. Retention/PII (roadmap OQ below) is owned here.

**Land via**: same MR.

---

## Patch 3: roadmap A3 residual (matrix + corpus-fitness eval)

**Affected file**: same roadmap doc
**Section**: `### A3 — Eval harness and model-fitness matrix` (already carries the
2026-07-09 `prop-dspy-route-0709` harness-mechanics scope-note)
**Action**: extend the existing scope-note to point the **retained** deliverables to
this proposal.
**Exact text to append to the existing scope-note**:

> **Update (2026-07-09)**: the deliverables A3 *retains* — the customer-facing
> **model-fitness matrix** and the **corpus-fitness eval** — are formalized by
> `prop-grounding-0709/P4` and `/P3` respectively, both **consuming** (not rebuilding)
> the `prop-dspy-route-0709/P1` harness.

**Land via**: same MR.

---

## Patch 4: roadmap Open Questions (retention/PII + index coupling)

**Affected file**: same roadmap doc
**Section**: `## Open questions deferred to formal proposal phase`
**Action**: mark the two telemetry OQs as owned/partially-resolved.
**Exact text** (append to the relevant bullets):

> - *Telemetry index coupling* — **naming resolved** to `malcolm_ai_telemetry-*`
>   (underscore) by `prop-grounding-0709/P5`; the same-cluster-vs-isolated coupling half
>   remains open in that proposal.
> - *Telemetry retention and PII* — **owned by `prop-grounding-0709/P5.3`** (ISM
>   retention + write-time `_redact_params` + query hashing).

**Land via**: same MR.

---

## Confirmation (informational — no edit to a stable sibling)

**`prop-dspy-route-0709`** cross-cutting row "Routing telemetry index
(`malcolm_ai_*` / roadmap A2 `malcolm-ai-telemetry-*`)"
(`dspy-optimized-routing-07-09-2026.md:152`): the index M-A2 owns is
**`malcolm_ai_telemetry-*` (underscore)**; the sibling's T6 producer aligns to it. Its
open OQ-003 (`prop-dspy-route-0709-dspy-optimized-routing/open-questions/OQ-003-...`)
can cite `prop-grounding-0709/P5.1` as the resolving owner for the naming half. No edit
is pushed onto the stable sibling from this session; recorded here for the sibling's
owner to reconcile at a stable point (SOP supersession-of-stable-sibling guidance).
