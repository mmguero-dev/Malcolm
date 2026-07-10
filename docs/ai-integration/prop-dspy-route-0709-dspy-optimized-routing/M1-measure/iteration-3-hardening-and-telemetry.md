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

### M1-I3-03: Async-`StructuredTool` guard test

- **Description:** Add a guard test that reproduces-or-proves-absent the latent sync-over-async `StructuredTool` defect by driving `_tool_executor` through a **sync** caller; commit the test as a standing guard. Fix (async-all-the-way or a sync shim) **only if** it reproduces — otherwise the test documents absence. Bounded spike-style issue producing a committed artifact. Implements `prop-dspy-route-0709/P2.1`(c).
- **Labels:** testing, routing, python
- **Effort:** S (3–4h)
- **Blocks:** none
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** Audit F3 re-characterized this as latent: the `/ask` regression Patch 16 targeted was actually a RunnableConfig-missing-`configurable.models` bug fixed by Patch 18, so the async-tool defect "remains potentially latent" pending reproduction through a sync caller. Proposal anchor: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L235-L241`.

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
