---
title: "Iteration 3: Hardening and Telemetry"
type: note
permalink: prop-dspy-route-0709/planning/m1-measure/iteration-3-hardening-and-telemetry
sop-version: 1.3
tags: [planning, milestone-1, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-8h). This is a
  deliberate initiative-wide scale convention (documented in the M3-I1 iteration
  and the sibling prop-langgraph-0513 tree), NOT under-decomposition: the
  iteration totals ~21h (about one 8/80 work package), each issue is a distinct
  independently-reviewable outcome across the safety_disabled-fix / two-step-regression / async-guard / telemetry-schema / telemetry-emission boundaries (merging would blur those seams),
  and no issue exceeds the one-third-iteration-capacity cap. Hours reflect
  solo-dev + Claude-assisted execution. Justified exception to the section-1 8h
  floor per sizing-heuristics section-3.
---

# Iteration 3: Hardening and Telemetry

**Milestone:** M1 — measure
**Goal:** The one genuinely-open routing defect (`safety_disabled → tool_selector` dead-TODO) is fixed with regression coverage, the two audit-reframed defects have regression/guard tests, and a routing-telemetry signal (chosen tool, confidence, latency, model-id) lands in OpenSearch via the existing OTel path, index-aligned with roadmap A2.
**Estimated Effort:** ≈21h (≈2.5–3d) — 2×M + 3×S

This iteration realizes proposal `prop-dspy-route-0709/P2.1` (T4, known-defect regression fixes, rebased onto post-M3 Patch state per audit F1/F3) and `prop-dspy-route-0709/P2.3` (T6, routing telemetry signal). T4 is scoped to **one real fix** (the `safety_disabled` dead-TODO) plus a regression test for the already-shipped Patch-15 two-step alignment and a guard test for the latent async-tool path.

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P2.1 (T4), a/b/c breakdown: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L220-L241`
- Proposal P2.3 (T6): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L251-L256`
- Telemetry-index alignment constraint ("align with roadmap A2 before landing to avoid a rename later"): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L152`
- `safety_disabled` dead-TODO: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/graph.py:L186-L200`
- Patch-15 two-step shortcut-aligned markers: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L811,L949`
- Existing OTel→OpenSearch `_bulk` exporter path: `api/project/ai/agent/tracing.py`

## Prerequisites

- **Iteration 1** (recommended, non-hard) — the eval harness lets the `safety_disabled` fix be regression-checked against the corpus; the T4 regression/guard tests themselves are hermetic (stub the LLM) and do not hard-depend on the corpus.
- **OQ-003 (telemetry index coupling)** blocks `M1-I3-04` and `M1-I3-05`. Per OQ-003's own context, the index decision (shared A2-aligned vs isolated) must be fixed before the first telemetry document lands. Resolve or record a risk-acceptance override before those two issues land data.
  - ⚠️ **STALE — OQ-003 was RESOLVED 2026-07-09 (rcooley, Option C).** It now lives in
    `open-questions/resolved/OQ-003-telemetry-index-coupling.md` (`status: resolved`), but this bullet,
    both issues' `Blocked by:` fields, and `M1-I3-04`'s `blocked` label were never updated. The
    bidirectional link rotted on resolution. See the boundary note below for what the resolution says.
- **🤝 CROSS-INITIATIVE BOUNDARY (2026-07-17) — the `malcolm_ai_telemetry-*` fact table. BINDING ON dspy M1-I3-04 / M1-I3-05 (T6).**
  Recorded by the sibling `prop-grounding-0709` session (M3-I1-04) and **verified in-pass against the files
  cited below**. This is a boundary and an **unresolved conflict**, deliberately **not** an agreement: the
  grounding side owns the index; every choice below that is T6's to make is left to whoever executes T6.
  - **The name is `malcolm_ai_telemetry-*` — UNDERSCORE.** The naming half of OQ-003 resolved to the
    repo-wide `snake_case-suffix` convention (`arkime_sessions3-*`, shipped `malcolm_ai_audit/traces/checkpoints`).
    **Your own resolved OQ-003 already records this** ("superseding the hyphenated `malcolm-ai-telemetry-*`
    spelling"), and roadmap A2 carries the marker at source
    (`docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md:54-59`). But the hyphen
    still stands in **two places that bind you**: the proposal's T6 section
    (`dspy-optimized-routing-07-09-2026.md:255`, quoting A2's superseded spelling — left in place because
    that proposal is `Status: Stable`) and **`M1-I3-04`'s own description in this file (`:73`)**. Do not take
    the hyphen from either.
  - **⚠️ Per your own OQ-003, you are NOT a co-producer of this index — and "co-producer" is not your word.**
    OQ-003 resolved to **Option C: isolated `malcolm_ai_routing-*` now, alias toward `malcolm_ai_telemetry-*`
    later**. The grounding proposal nevertheless calls T6 a "co-producer" of the telemetry index
    (`grounding-telemetry-fitness-07-09-2026.md:160`, `:389`) — that term appears **only** in the grounding
    tree; the role was assigned to T6, never accepted here. **The two documents disagree, and the grounding
    side is the one that is out of date.** Reconcile before landing data; the call is yours, not ours.
  - **The authoritative schema is the file, not a field list** (a copied list rots; the file is source of truth):
    **`api/project/ai/agent/checkpoint/malcolm_ai_telemetry_index_template.json`** — landed by grounding
    `M3-I1-01` (`20a0658a`). `dynamic: strict`, **19 mapped fields**, `template.mappings._meta.mapping_version: 1`.
    If you align, align to that file at its then-current `mapping_version`.
  - **⚠️ The mechanism conflict (unresolved — yours to settle).** T6 is specced to emit *"into the existing
    OTel→OpenSearch path (`api/project/ai/agent/tracing.py`)"* (`dspy-optimized-routing-07-09-2026.md:251-256`;
    restated by `M1-I3-05`). But grounding **P5.1 explicitly forbids extending `traces`** — it is
    OTel/Data-Prepper-locked `dynamic: true` (`agent/checkpoint/traces_index_template.json:14`, verified) —
    *"**Do not extend** `traces` … or `checkpoints`"* (`grounding-telemetry-fitness-07-09-2026.md:375-376`).
    **T6 cannot both emit via OTel spans into `traces` and land rows in `malcolm_ai_telemetry-*`.** Those are
    different indices with incompatible mappings, and no writer helper reconciles them — which is why the
    shared writer helper grounding once planned for this seam **was cancelled rather than built** (operator
    decision D4, 2026-07-17): it would have been machinery for a mechanism the owning proposal forbids.
    Pick one. **Ordering constraint if you want your rows in the fact table: write *directly* to the telemetry
    index** (as the grounding drain does, `M3-I1-03`) — an OTel span routed through `tracing.py` lands in
    `malcolm_ai_traces-*` and will never appear in `malcolm_ai_telemetry-*`. An `malcolm_ai_routing-*` alias
    (your Option C) is a **read**-side merge only; it does not make a span into a fact-table row.
  - **✅ `route_confidence` is yours to claim — it is mapped and has NO producer.** The template maps
    `route_confidence` (`float`, nullable) but **nothing in the repo writes it**: `grep` over `*.py`/`*.yml`/`*.yaml`
    outside tests → **0 hits** (re-verified 2026-07-17). It is *not* part of grounding's OQ-007 mirror —
    `corpus_fitness_tier_emit.TierAttributionDoc` implements the tier **triple**, not a quartet. **If T6 emits
    `event_type: route`, T6 is this column's natural first producer**, and the column was mapped-and-disclosed
    precisely to leave it a home. Standing rule on this index: an unmeasured value is emitted as **`null`/absent
    + an explicit status — never `0.0`**, which would read as a measurement.
  - **⚠️ `dynamic: strict` rejects an unmapped column — but only if you actually send it.** The house projection
    idiom silently drops instead of failing: `cell_to_doc` (`api/project/ai/tests/eval/matrix_runner.py:446-459`)
    builds `{k: v for k, v in cell.items() if k in mapped and v is not None}` **before** the bulk request, so an
    unmapped key never reaches OpenSearch and strict never fires. Note `and v is not None` **also drops
    null-valued *mapped* fields** — i.e. that idiom would silently erase exactly the nullable `route_confidence`
    you would be producing. (`matrix_runner.py:228-229` comments that strict "fails loudly"; **that comment is
    false** — the correct description is at `:274-281`.) If you copy the projection, copy a `CI_COLUMNS`-style
    pinning test with it.

## Issues

### M1-I3-01: `safety_disabled` routing-defect fix + regression test

- **Description:** Fix the genuinely-open dead-TODO at `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/graph.py:L186-L200`: the `safety_disabled → tool_selector` path currently forces `tool_name = "unknown"` when no `ToolSelection` stash is present, instead of performing the tool-selection LLM call (legacy reference: `llm/safety.py` `SafetyGate._acomb_disabled`). Wire the selection call for the disabled path and add a regression test pinning the corrected behavior. This is the one real defect fix in T4. Implements `prop-dspy-route-0709/P2.1`(b).
- **Labels:** python, routing, testing
- **Effort:** M (4–8h)
- **Blocks:** none
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** The in-code TODO explicitly scopes the missing LLM call ("perform a tool-selection LLM call here for the safety_disabled path"). Motivating-example row: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L72`. Success criterion 5: `…dspy-optimized-routing-07-09-2026.md:L515`.

### M1-I3-02: Patch-15 two-step alignment regression test

- **Description:** Add a regression test pinning the routing-shortcut-aligned behavior of `_safety_two_step_impl` (already shipped by Patch 15 / `5aaa360b`; markers at `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L811,L949`) so a future refactor cannot silently re-break the step-2 shortcut-name alignment. No production fix — coverage only. Implements `prop-dspy-route-0709/P2.1`(a).
- **Labels:** testing, routing
- **Effort:** S (2–3h)
- **Blocks:** none
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** Audit F1 demoted this from a fix to a regression test because Patch 15 already landed the two-step shortcut alignment (rebased onto post-M3 patch state). Proposal anchor: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L227-L231`.

### ~~M1-I3-03: Async-`StructuredTool` guard test~~ — ✅ **OBSOLETE (2026-07-20): THE DEFECT WAS REAL, AND IS FIXED ELSEWHERE**

> **🛑 DO NOT EXECUTE THIS ISSUE AS WRITTEN. Drop it or rewrite it before starting M1-I3.**
>
> This issue was scoped as a **bounded spike** to "reproduce-or-prove-absent" a defect audit F3 had
> re-characterized as **latent**. That framing is now **settled by measurement, not by spike**:
>
> **The defect was REAL, not latent, and far worse than "potentially latent" implied.**
> `_tool_executor` was a sync `def` while **all 19 `@tool`s are `async def`**, so it could execute
> **no tool at all** — every dispatch raised *"StructuredTool does not support sync invocation."*
> Two further defects compounded it: `ToolManifest.resolve()` (the UI-name → registry-name bridge)
> had **zero callers repo-wide**, so every LLM-emitted tool name missed the audited registry; and
> the sync `build_all_tools` refuses to run inside a live event loop, silently degrading the
> registry from **34 tools to 20**.
>
> **Fixed and live-verified on rlyeh, 2026-07-20**, by the sibling `prop-langgraph-0513/M4-I1`:
> - `ecbddbef` — `fix(langgraph): M4-I1-01..04,06 — tool_executor could not execute ANY tool`
> - `581ac14f` — `test(langgraph): M4-I1-05 — acceptance gate for async tool dispatch`
>
> **The standing guard this issue asked for ALREADY EXISTS**, and is stronger than what was
> specified here. `581ac14f` drives every assertion through the **real compiled graph** via
> `graph.ainvoke(...)` — never `.func`/`.coroutine` on a tool directly — and is
> **mutation-verified**: reverting `await bound.ainvoke` → `bound.invoke` reproduces the original
> `NotImplementedError`. Suite: **1566 passed / 18 skipped / 1 xfailed**.
>
> **⚠️ Note the method lesson, which outlives the issue.** This issue's own premise — drive
> `_tool_executor` "through a **sync** caller" — was the right instinct. The defect survived ~1548
> green tests precisely because every existing test reached tools via `.func`/`.coroutine` to
> sidestep `InjectedState` marker-stripping, so the composed production path was never executed
> ([[feedback_hermetic_test_blind_spots]] species 1). **A guard that repeated that shortcut would
> have recreated the blind spot verbatim.**
>
> **Effect on M1-I3:** this issue's **S (3–4h)** estimate and, more importantly, its **unbounded
> contingency fix** (flagged as a tail risk in `review-milestone.md` and as a bounding concern in
> its Recommendation 6) are **both removed** from the iteration. M1-I3 is correspondingly smaller
> and less variable.

*Original description, retained for the record:*

- **Description:** Add a guard test that reproduces-or-proves-absent the latent sync-over-async `StructuredTool` defect by driving `_tool_executor` through a **sync** caller; commit the test as a standing guard. Fix (async-all-the-way or a sync shim) **only if** it reproduces — otherwise the test documents absence. Bounded spike-style issue producing a committed artifact. Implements `prop-dspy-route-0709/P2.1`(c).
- **Labels:** testing, routing, python
- **Effort:** S (3–4h)
- **Blocks:** none
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** Audit F3 re-characterized this as latent: the `/ask` regression Patch 16 targeted was actually a RunnableConfig-missing-`configurable.models` bug fixed by Patch 18, so the async-tool defect "remains potentially latent" pending reproduction through a sync caller. Proposal anchor: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L235-L241`.
  **⚠️ CORRECTION (2026-07-20): audit F3's "latent" characterization was WRONG.** The defect was
  **active and total** — no tool could execute. F3 was right that Patch 16 misdiagnosed the *`/ask`
  intent=unknown regression* (that really was the RunnableConfig bug), but it wrongly inferred from
  that misdiagnosis that the async defect itself might not exist. It did exist; it was simply
  **masked** — `AI_EXECUTE_ENABLED` defaults false, `/ask` halts at `interrupt_before` before ever
  reaching `tool_executor`, and the hermetic suite dispatched via `.func`/`.coroutine`. **F3 is now
  CLOSED as "confirmed real, fixed" — not as "proved absent."** See `ecbddbef` + `581ac14f`.

### M1-I3-04: Routing-telemetry schema and index alignment

- **Description:** Define the routing-telemetry document schema (chosen tool, confidence, latency, model-id) and fix the target OpenSearch index pattern in alignment with roadmap A2's `malcolm-ai-telemetry-*`. Resolving the shared-vs-isolated index coupling (OQ-003) is the gate on this issue: the cross-cutting integration table requires the naming be aligned **before landing** to avoid a later rename. Realizes the schema/index-alignment half of `prop-dspy-route-0709/P2.3` (T6).
- **Labels:** routing, infrastructure, integration, configuration, blocked
- **Effort:** S (2–4h)
- **Blocks:** M1-I3-05
- **Blocked by:** OQ-003
- **Open Questions:** OQ-003
- **Notes:** Rename hazard precedent: the sibling initiative's `malcolm_ai_threads-*` → `malcolm_ai_checkpoints-*` rename. Constraint anchor: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L152`. The existing OTel exporter already writes to OpenSearch via `_bulk` (`api/project/ai/agent/tracing.py`), and a prior `prop-langgraph-0513` OQ-003 fixed that transport (no OTLP receiver) — this issue only settles the *index/pattern*, not the transport.

### M1-I3-05: Routing-telemetry emission to OpenSearch

- **Description:** Emit the routing-telemetry documents (chosen tool, confidence, latency, model-id) from the routing decision into the existing OTel→OpenSearch `_bulk` path (`api/project/ai/agent/tracing.py`), landing routing-fitness documents in the index fixed by `M1-I3-04`. This produces the visible-in-OpenSearch/Dashboards signal — the closed-loop corpus-fitness telemetry. Realizes the emission half of `prop-dspy-route-0709/P2.3` (T6).
- **Labels:** routing, infrastructure, integration, python
- **Effort:** M (4–6h)
- **Blocks:** none
- **Blocked by:** M1-I3-04, OQ-003
- **Open Questions:** OQ-003
- **Notes:** OQ-003 is referenced here as well because, per the OQ's own context, "the index decision must be fixed before the first telemetry document lands" — this issue lands that first document. `confidence` will be populated once the M2 confidence/abstention signal (P3.2) exists; until then emit the field as null/absent (documented, non-blocking). Success criterion 6 (telemetry visible in OpenSearch/Dashboards): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L516`.
