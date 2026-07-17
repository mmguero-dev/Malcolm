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

## Patch 6: T6 is NOT a co-producer of `malcolm_ai_telemetry-*`; convergence explicitly deferred past this A2 landing (execution correction, 2026-07-17)

**Affected file**: `docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
(this proposal). Also **supersedes the "Confirmation (informational)" note below** in this
ledger, whose "the sibling's T6 producer aligns to it" is the same error.

**Surfaced by**: the `M3-I1` (telemetry-index-and-producer) execution kickoff pre-flight
(2026-07-17). Verified in-pass against the sibling's resolved OQ-003.

**What's wrong**: three places frame `prop-dspy-route-0709/T6` as a **co-producer of
`malcolm_ai_telemetry-*`**:
- cross-cutting integration table (`:160`): producers = "`prop-grounding-0709/P5` (owner);
  `prop-dspy-route-0709/T6` (co-producer)";
- P5.2 (`:388-389`): "`prop-dspy-route-0709/T6` is a co-producer that aligns to this index";
- P5.2 deliverable (`:406`): "Producer drain … ; **T6 alignment confirmed**".

This is **contradicted by the sibling's RESOLVED OQ-003** (decider rcooley, 2026-07-09,
Phase 7 — `prop-dspy-route-0709-dspy-optimized-routing/open-questions/resolved/OQ-003-telemetry-index-coupling.md`):
**Option C — routing telemetry lands in a dedicated, isolated `malcolm_ai_routing-*` index**,
aliasing toward `malcolm_ai_telemetry-*` only "when A2 lands." T6 is therefore **not a producer
of this index**; "co-producer" appears **only** in this tree and was never accepted by the
sibling. (NB the Confirmation note below also calls the sibling's OQ-003 "open" — it is
`resolved`.)

**Correction**:
1. The sole producer of `malcolm_ai_telemetry-*` is **`prop-grounding-0709/P5`** (the audit
   drain, `M3-I1-03` → `agent/telemetry_drain.py`). `prop-dspy-route-0709/T6` produces the
   **separate** `malcolm_ai_routing-*` index per its own resolved OQ-003.
2. The two indices share **only the underscore naming** (agreed, mutually credited — the
   sibling's OQ-003 credits `prop-grounding-0709/P5.1` as the naming owner). They do **not**
   share a writer, a field mapping, or an index at ship time.
3. The P5.2 "T6 alignment confirmed" deliverable is reduced to **naming alignment only**,
   realized by the boundary note `M3-I1-04` landed in the sibling's tree
   (`prop-dspy-route-0709-dspy-optimized-routing/M1-measure/iteration-3-hardening-and-telemetry.md`),
   **not** by any shared producer. The shared writer helper P5.2 implied was **cancelled, not
   built** (operator decision D4, 2026-07-17): it would have been machinery for a mechanism
   (T6 emits via OTel spans through `tracing.py`) that P5.1 **forbids** (`traces` is
   OTel/Data-Prepper-locked `dynamic:true`, do-not-extend).

**Convergence trigger explicitly RE-SET (option 3, rcooley 2026-07-17)**: the sibling's OQ-003
deferred the `malcolm_ai_routing-*` → `malcolm_ai_telemetry-*` alias to *"when A2 lands."*
**A2 (this proposal's P5 / milestone M3) is landing now, and convergence is deliberately NOT
performed as part of it.** M3 stands up `malcolm_ai_telemetry-*` + its own audit drain only; it
does **not** touch `malcolm_ai_routing-*` and creates **no** cross-index alias. The trigger is
re-set to a named future point: convergence happens only when **both** (a) T6 is executed and
emitting to `malcolm_ai_routing-*`, **and** (b) a concrete consumer requires unified
routing+tool telemetry in one view. Until then the two indices remain isolated and this
proposal's `event_type:route` / `route_confidence` columns stay **reserved-and-unpopulated**
(already disclosed in the mapping's `template.mappings._meta.unpopulated_fields`, `M3-I1-01`).
This exists so the *"when A2 lands"* clause is not silently read as "now" and lost. **Owner of
the eventual alias: whoever executes it (a future roadmap follow-up) — NOT M3.** *(This is the
same finding as the `route_confidence`-has-no-producer disclosure, seen from the other side: our
index reserves routing columns; the routing producer was redirected to `malcolm_ai_routing-*` by
a decision this proposal never absorbed.)*

**Why a ledger patch, not a body edit**: the proposal is `Status: Stable`; per this ledger's
discipline (Patch 5: *"the stable proposal body is unchanged"*), corrections are recorded here,
not applied to the body.

**Land via**: the `prop-grounding-0709/M3-I1` integration branch (execution correction, same
pattern as Patch 5).

---

## Confirmation (informational — no edit to a stable sibling) — ⚠️ SUPERSEDED BY PATCH 6 (2026-07-17)

> **SUPERSEDED 2026-07-17 by Patch 6.** This note recorded the *naming* half correctly but its
> **"the sibling's T6 producer aligns to it"** framing is wrong: per the sibling's now-**resolved**
> OQ-003 (Option C), T6 produces the isolated `malcolm_ai_routing-*` index, **not** this one. It
> also calls that OQ-003 "open" — it is resolved. Kept for provenance; read Patch 6 for the
> corrected position.

**`prop-dspy-route-0709`** cross-cutting row "Routing telemetry index
(`malcolm_ai_*` / roadmap A2 `malcolm-ai-telemetry-*`)"
(`dspy-optimized-routing-07-09-2026.md:152`): the index M-A2 owns is
**`malcolm_ai_telemetry-*` (underscore)**; the sibling's T6 producer aligns to it. Its
open OQ-003 (`prop-dspy-route-0709-dspy-optimized-routing/open-questions/OQ-003-...`)
can cite `prop-grounding-0709/P5.1` as the resolving owner for the naming half. No edit
is pushed onto the stable sibling from this session; recorded here for the sibling's
owner to reconcile at a stable point (SOP supersession-of-stable-sibling guidance).
