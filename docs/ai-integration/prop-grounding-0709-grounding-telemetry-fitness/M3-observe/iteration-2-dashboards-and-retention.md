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
**Goal:** The `malcolm_ai_telemetry-*` fact table is **observable and safe by default**: two saved-object ndjson bundles ship via the existing Dashboards pipeline — an **operator** pack (tool volume, HITL override rate, `outcome:error` stalls, latency by model, activity timeline) and an **agent-introspection** pack keyed on `query_hash`+`tier_hit` ("seen this query before?", surfaced to the agent as a retrieval tool that queries the **same-cluster** telemetry index directly) — an **ISM retention policy** (rollover→delete, window **env-tunable per deployment**, default in the **~30–90d** band) is applied to the rollover alias, and raw query text is **never persisted**: `_redact_params` runs at telemetry write time at an **env-tunable redaction depth** and the raw query is hashed (sha256 → `query_hash`).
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
- **All Iteration-2 open questions are resolved** — **OQ-006** (telemetry cluster coupling + retention/redaction tunability) was decided on **2026-07-13 by rcooley**: telemetry **co-locates on Malcolm's existing OpenSearch** (same-cluster — the `M3-I2-04` introspection tool queries the telemetry index directly, on the connection the agent already holds; the failure-mode coupling is explicitly accepted and belongs in M3's `risk-acceptance-log.md`); the **ISM retention window is customer-tunable via an env var** with a **~30–90 day default**; and **redaction depth is likewise env-tunable** rather than hard-coded. Folded into `M3-I2-01`, `M3-I2-02`, and `M3-I2-04`; **no issue in this iteration carries an open OQ.** The reciprocal `blocks-issues` edges (`M3-I2-01`, `M3-I2-02`, `M3-I2-04`) are recorded on the resolved OQ-006 file.

## Issues

### M3-I2-01: Query hashing + write-time redaction at the drain boundary

- **Description:** At the telemetry write boundary (the `M3-I1-03` drain), **reuse `_redact_params`** (`agent/middleware/audit.py:178`) so sensitive param values never reach the fact table, and **hash the raw query** with sha256 into a `query_hash` field so introspection dedup ("seen this query before?") survives **without persisting field-site query text**. **Redaction depth is an env var, not hard-coded** (per the OQ-006 resolution): field-deployed instances have genuinely different data-handling policies, so the depth is set per deployment with a sane default. Realizes the PII half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, security, python
- **Effort:** S (2–3h)
- **Blocks:** M3-I2-04, M3-I2-05
- **Blocked by:** M3-I1-01, M3-I1-03
- **Open Questions:** none
- **Notes:** **OQ-006 resolved 2026-07-13 (rcooley): redaction depth is customer-tunable via env var** (alongside the env-tunable retention window in `M3-I2-02` and the same-cluster coupling) — a fixed depth would be wrong somewhere by construction, so the choice is pushed to the deployment where the constraint lives. Reuse, don't duplicate, the shipped redactor (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L178`) and its substring blocklist (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L162`) — the env var tunes its depth, it does not replace it. `query_hash` is the join key the `M3-I2-04` introspection dashboard/tool dedups on. Closes roadmap OQ that raw query text persists indefinitely (`github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L77`).

### M3-I2-02: ISM retention policy for `malcolm_ai_telemetry-*`

- **Description:** Author an ISM policy JSON (rollover → delete) and apply it to the `malcolm_ai_telemetry-*` rollover write-alias created in `M3-I1-02`, wired at bootstrap **on Malcolm's existing OpenSearch cluster** (same-cluster, per OQ-006). The **retention window is an env var, not a fixed policy value** — default in the **~30–90 day** band, overridable per deployment (disk budgets and data-retention policies differ per customer). AI indices ship with **no** ISM policy today, so this is net-new (not an edit to an existing policy). Realizes the retention half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, opensearch, infrastructure
- **Effort:** S (3h)
- **Blocks:** M3-I2-05
- **Blocked by:** M3-I1-02
- **Open Questions:** none
- **Notes:** **OQ-006 resolved 2026-07-13 (rcooley): the retention window is customer-tunable via env (default ~30–90d), and the policy lands on Malcolm's own OpenSearch cluster (same-cluster)** — so there is no isolated-cluster variant of this policy and no second client path. No ISM policy exists anywhere in the repo today — the gap the proposal calls out via `github.inl.gov:SMART/malcolm@89b4dc56:docs/index-management.md`. Attaches to the rollover alias from `M3-I1-02`; the ISM `rollover` action is the reason that issue creates a write-alias rather than a bare `-000001`.

### M3-I2-03: Operator dashboard bundle

- **Description:** Author the **operator** saved-object ndjson bundle — tool volume, HITL override rate, `outcome:error` stall count, latency by `model_id`, and an activity timeline — plus the `malcolm_ai_telemetry-*` index-pattern saved object, shipped via the existing Dashboards saved-object pipeline (`dashboards/scripts/shared-object-creation.sh`: `:225` json→ndjson convert, `:590` `_import`, `:504`/`:546` index-pattern create). Realizes the operator-pack half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, opensearch, documentation
- **Effort:** M (5–6h)
- **Blocks:** M3-I2-05
- **Blocked by:** M3-I1-01
- **Open Questions:** none
- **Notes:** Reuse the shipped pipeline verbatim (`github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L225,L504,L546,L590`) — no new machinery. Authorable against the `M3-I1-01` schema; **soft** dependency on `M3-I1-03` (a populated index) only to eyeball-verify rendering. Fields visualized are the operator-facing subset of the fact table (`event_type`, `tool_name`, `user_decision`, `outcome`, `duration_ms`, `model_id`).

### M3-I2-04: Agent-introspection dashboard bundle + retrieval tool

- **Description:** Author the **agent-introspection** saved-object ndjson bundle keyed on `query_hash`+`tier_hit` ("has this query been seen before, and which tier answered?"), shipped via the same saved-object pipeline, and surface it to the agent as a retrieval tool that **queries the `malcolm_ai_telemetry-*` index directly on Malcolm's own OpenSearch cluster** — the same connection the agent already holds (same-cluster, per OQ-006; no second endpoint, credential set, or cross-cluster hop in the agent's hot path). This is the runtime side of the corpus-fitness closed loop (the offline mirror is M2's tier-attribution). Realizes the introspection-pack half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, grounding, integration
- **Effort:** M (5–6h)
- **Blocks:** M3-I2-05
- **Blocked by:** M3-I2-01, M3-I1-01
- **Open Questions:** none
- **Notes:** **OQ-006 resolved 2026-07-13 (rcooley): same-cluster** — and *this* issue is the requirement that drove the decision: the introspection tool must query the telemetry index at runtime, so the index lives where the agent already is. The **failure-mode coupling is explicitly accepted** (introspection degrades with Malcolm's OpenSearch) as the cost of the closed loop. Dedups on `query_hash` from `M3-I2-01` (so no raw query text is exposed) and reads `tier_hit`/`tier_correct` from the `M3-I1-01` schema — whose `tier_expected` mirrors M2's eval-corpus label (OQ-007, resolved same day), keeping runtime introspection and the offline eval apples-to-apples. Closed-loop framing: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L151-L154`.

### M3-I2-05: Dashboard import + retention/redaction validation

- **Description:** A committed validation (test + short runbook) asserting the end-to-end P5 acceptance: both ndjson bundles **import cleanly** via the saved-object pipeline and render against `malcolm_ai_telemetry-*`; the ISM policy applies and transitions (rollover→delete simulated on a short window — an **env override** of the tunable retention window, not a policy edit); and no raw query text or sensitive param value is persisted (redaction + `query_hash` verified on a drained sample, at the default and at a non-default **redaction depth**, since both are env-tunable per OQ-006). Guards the observability + PII guarantees against regression. Realizes the verifiable close of milestone M3.
- **Labels:** telemetry, testing, security
- **Effort:** S (3–4h)
- **Blocks:** none
- **Blocked by:** M3-I2-01, M3-I2-02, M3-I2-03, M3-I2-04
- **Open Questions:** none
- **Notes:** Maps onto proposal success criteria 4 and 5 (`github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L485-L488`). Import verification exercises the saved-object `_import` path (`github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L590`); the redaction/hash assertion reuses the `M3-I2-01` write-boundary hook.
