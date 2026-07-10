---
title: "Iteration 2: Dashboards and Retention"
type: note
permalink: prop-grounding-0709/planning/m3-observe/iteration-2-dashboards-and-retention
sop-version: 1.3
tags: [planning, milestone-3, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-6h), the same
  deliberate initiative-wide scale convention as Iteration 1 and the sibling
  prop-dspy-route-0709 tree — NOT under-decomposition. The iteration totals ~18h;
  each issue is a distinct independently-reviewable outcome across the
  hashing-and-redaction / ISM-retention / operator-dashboard /
  agent-introspection-dashboard / import-and-retention-validation boundaries
  (merging would blur those seams and couple a PII/redaction change to a
  saved-object ndjson change), and no issue exceeds the one-third-iteration-capacity
  cap. Hours reflect solo-dev + Claude-assisted execution reusing the shipped
  saved-object pipeline and the write-time redactor. Justified exception to the
  section-1 8h floor per sizing-heuristics section-3.
---

# Iteration 2: Dashboards and Retention

**Milestone:** M3 — observe
**Goal:** The `malcolm_ai_telemetry-*` fact table is **observable and safe by default**: two saved-object ndjson bundles ship via the existing Dashboards pipeline — an **operator** pack (tool volume, HITL override rate, `outcome:error` stalls, latency by model, activity timeline) and an **agent-introspection** pack keyed on `query_hash`+`tier_hit` ("seen this query before?", surfaced to the agent as a retrieval tool) — an **ISM retention policy** (rollover→delete, customer-tunable window) is applied to the rollover alias, and raw query text is **never persisted**: `_redact_params` runs at telemetry write time and the raw query is hashed (sha256 → `query_hash`).
**Estimated Effort:** ≈18h (≈2.25d) — 3×S + 2×M

This iteration realizes proposal `prop-grounding-0709/P5.3` (dashboards + retention/PII). It sits directly on Iteration 1: the operator/introspection dashboards render the fact table stood up in `M3-I1-01`, the ISM policy attaches to the rollover alias from `M3-I1-02`, and the hashing/redaction hook wraps the producer drain from `M3-I1-03`. It closes the roadmap OQ that AI indices ship with **no** retention/redaction today (`docs/index-management.md`).

**Cross-cutting doc references (form-at-time-of-reference):**
- P5.3 dashboards + retention/PII: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L391-L401`
- P5 deliverables checklist: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L403-L408`
- Saved-object pipeline (ndjson convert / import / index-pattern): `github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L225`, `github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L590`, `github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L504`, `github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L546`
- Write-time redactor to reuse: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L178` (`_redact_params`), `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L162` (`_REDACT_SUBSTRINGS` blocklist)
- No ISM policy on any AI index today (the gap this closes): `github.inl.gov:SMART/malcolm@89b4dc56:docs/index-management.md`
- Rollover alias this ISM policy attaches to (Iteration 1): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/bootstrap.py:L117,L182`

## Prerequisites

- **Iteration 1 (`M3-observe/iteration-1`) complete** — the telemetry index (`M3-I1-01`), its rollover alias + bootstrap (`M3-I1-02`), and the producer drain (`M3-I1-03`) must exist before dashboards can render, ISM can attach, or hashing/redaction can wrap the write.
- **Bidirectional OQ note (Phase 7 / caller):** OQ-006 must add `M3-I2-01`, `M3-I2-02`, and `M3-I2-04` to its `blocks-issues` (OQ files are not edited by this planner — see the returned mapping).

## Issues

### M3-I2-01: Query hashing + write-time redaction at the drain boundary

- **Description:** At the telemetry write boundary (the `M3-I1-03` drain), **reuse `_redact_params`** (`agent/middleware/audit.py:178`) so sensitive param values never reach the fact table, and **hash the raw query** with sha256 into a `query_hash` field so introspection dedup ("seen this query before?") survives **without persisting field-site query text**. Expose the redaction depth as a customer-tunable env var (per OQ-006). Realizes the PII half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, security, python
- **Effort:** S (2–3h)
- **Blocks:** M3-I2-04, M3-I2-05
- **Blocked by:** M3-I1-01, M3-I1-03
- **Open Questions:** OQ-006
- **Notes:** Reuse, don't duplicate, the shipped redactor (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L178`) and its substring blocklist (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L162`). `query_hash` is the join key the `M3-I2-04` introspection dashboard/tool dedups on. **OQ-006 dependency:** the "redaction depth" tunability clause (leaning: customer-tunable env var). Closes roadmap OQ that raw query text persists indefinitely (`github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L77`).

### M3-I2-02: ISM retention policy for `malcolm_ai_telemetry-*`

- **Description:** Author an ISM policy JSON (rollover → delete; default window ~30–90d, **customer-tunable** via env var) and apply it to the `malcolm_ai_telemetry-*` rollover write-alias created in `M3-I1-02`, wired at bootstrap. AI indices ship with **no** ISM policy today, so this is net-new (not an edit to an existing policy). Realizes the retention half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, opensearch, infrastructure
- **Effort:** S (3h)
- **Blocks:** M3-I2-05
- **Blocked by:** M3-I1-02
- **Open Questions:** OQ-006
- **Notes:** No ISM policy exists anywhere in the repo today — the gap the proposal calls out via `github.inl.gov:SMART/malcolm@89b4dc56:docs/index-management.md`. Attaches to the rollover alias from `M3-I1-02`; the ISM `rollover` action is the reason that issue creates a write-alias rather than a bare `-000001`. **OQ-006 dependency:** the "retention window customer-tunable" clause (leaning: env-tunable) and the same-cluster-vs-isolated coupling that decides which cluster the policy lands on.

### M3-I2-03: Operator dashboard bundle

- **Description:** Author the **operator** saved-object ndjson bundle — tool volume, HITL override rate, `outcome:error` stall count, latency by `model_id`, and an activity timeline — plus the `malcolm_ai_telemetry-*` index-pattern saved object, shipped via the existing Dashboards saved-object pipeline (`dashboards/scripts/shared-object-creation.sh`: `:225` json→ndjson convert, `:590` `_import`, `:504`/`:546` index-pattern create). Realizes the operator-pack half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, opensearch, documentation
- **Effort:** M (5–6h)
- **Blocks:** M3-I2-05
- **Blocked by:** M3-I1-01
- **Open Questions:** none
- **Notes:** Reuse the shipped pipeline verbatim (`github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L225,L504,L546,L590`) — no new machinery. Authorable against the `M3-I1-01` schema; **soft** dependency on `M3-I1-03` (a populated index) only to eyeball-verify rendering. Fields visualized are the operator-facing subset of the fact table (`event_type`, `tool_name`, `user_decision`, `outcome`, `duration_ms`, `model_id`).

### M3-I2-04: Agent-introspection dashboard bundle + retrieval tool

- **Description:** Author the **agent-introspection** saved-object ndjson bundle keyed on `query_hash`+`tier_hit` ("has this query been seen before, and which tier answered?"), shipped via the same saved-object pipeline, and surface it to the agent as a retrieval tool over the telemetry index. This is the runtime side of the corpus-fitness closed loop (the offline mirror is M2's tier-attribution). Realizes the introspection-pack half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, grounding, integration
- **Effort:** M (5–6h)
- **Blocks:** M3-I2-05
- **Blocked by:** M3-I2-01, M3-I1-01
- **Open Questions:** OQ-006
- **Notes:** Dedups on `query_hash` from `M3-I2-01` (so no raw query text is exposed) and reads `tier_hit`/`tier_correct` from the `M3-I1-01` schema. **OQ-006 dependency (coupling):** this introspection tool must **query the telemetry index at runtime** — the concrete reason for OQ-006's same-cluster leaning; an isolated-cluster resolution changes how the tool reaches the index. Closed-loop framing: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L151-L154`.

### M3-I2-05: Dashboard import + retention/redaction validation

- **Description:** A committed validation (test + short runbook) asserting the end-to-end P5 acceptance: both ndjson bundles **import cleanly** via the saved-object pipeline and render against `malcolm_ai_telemetry-*`; the ISM policy applies and transitions (rollover→delete simulated on a short window); and no raw query text or sensitive param value is persisted (redaction + `query_hash` verified on a drained sample). Guards the observability + PII guarantees against regression. Realizes the verifiable close of milestone M3.
- **Labels:** telemetry, testing, security
- **Effort:** S (3–4h)
- **Blocks:** none
- **Blocked by:** M3-I2-01, M3-I2-02, M3-I2-03, M3-I2-04
- **Open Questions:** none
- **Notes:** Maps onto proposal success criteria 4 and 5 (`github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L485-L488`). Import verification exercises the saved-object `_import` path (`github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L590`); the redaction/hash assertion reuses the `M3-I2-01` write-boundary hook.
