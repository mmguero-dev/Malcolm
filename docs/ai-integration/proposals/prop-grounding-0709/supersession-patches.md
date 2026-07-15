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

## Patch 5: corpus source-of-truth pin (execution correction, 2026-07-15)

**Context**: recorded at M1-I1 execution kickoff, superseding an *assumption* in the M1-I1
iteration plan (not the stable proposal body). The round-2 iteration reviews flagged as the
highest execution risk that `M1-I1-07` must pin the `llm-doc` corpus but no such ref was
reachable from this clone, and it sits on the critical path (Risk 1 / Rec 3).

**Affected planning artifacts**:
`docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/M1-ground/iteration-1-grounding-corpus-and-tier0.md`
(issues `M1-I1-01`, `M1-I1-03`, `M1-I1-07`) and `labels.md` (`corpus-contract` definition).

**Action / resolution** (folded into the iteration file's "Execution corrections (2026-07-15)"
block, which is BINDING over the pre-execution issue text where they conflict):

- **Source pin**: the `llm-doc` corpus is vendored from **`github.com/mmguero-dev/Malcolm`,
  branch `llm-doc`, commit `c155c6782e792e1ed3b05c78eaecd15678be8744`** (a coworker's dev
  fork, verified reachable 2026-07-15). This **supersedes the plan's assumed
  `cisagov/Malcolm#964`** as the *current* source; `#964` remains the eventual upstream home
  and the refresh target. OQ-004's "vendor at a pinned commit" property is satisfied.
- **Artifact shape**: the corpus is a **single file** `docs/dashboards-reference.md`
  (~96 KB), not a directory of per-dashboard files. Vendored to
  `api/project/ai/config/grounding/corpus/dashboards-reference.md`.
- **Document shape**: `### <Title>` sections, inline `* ID: [<uuid>](#/dashboard/<uuid>)`
  first bullet (UUID inline, 85 present), description prose, `#### Visualizations`,
  `#### Fields`. No YAML frontmatter (the plan's "stable frontmatter" phrasing does not
  apply). UUID join to `config/dashboards/*.yml` is feasible as planned.
- **Provenance hardening** (review Rec 3 / Risk 2): `VENDOR.md` records the upstream **SHA
  and a content-hash**, since a dev-fork branch can be force-pushed.
- **Expected drift**: 85 corpus UUIDs vs 61 catalog UUIDs; the surplus is region-map/variant
  entries. `M1-I1-07`'s bidirectional reconciliation surfaces the orphans → documented
  exception list, not a hard stop.

**Land via**: the `prop-grounding-0709/M1-I1` integration branch (execution-time correction;
the stable proposal body is unchanged — OQ-004 always said "vendor at a pinned commit", only
the concrete upstream ref is newly known).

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
