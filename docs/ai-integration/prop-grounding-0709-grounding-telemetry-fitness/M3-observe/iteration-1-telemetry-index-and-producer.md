---
title: "Iteration 1: Telemetry Index and Producer"
type: note
permalink: prop-grounding-0709/planning/m3-observe/iteration-1-telemetry-index-and-producer
sop-version: 1.3
tags: [planning, milestone-3, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-5h). This is a
  deliberate initiative-wide scale convention (shared with the sibling
  prop-dspy-route-0709 tree and the M1/M2 grounding iterations), NOT
  under-decomposition: the iteration totals ~16h (about two 8/80 work packages),
  each issue is a distinct independently-reviewable outcome across the
  schema-contract / bootstrap-and-rollover / producer-drain / cross-proposal-T6-seam /
  integrity-validation boundaries (merging would blur those seams), and no issue
  exceeds the one-third-iteration-capacity cap. Hours reflect solo-dev +
  Claude-assisted execution against an already-shipped substrate (audit
  middleware + checkpoint bootstrap). Justified exception to the section-1 8h
  floor per sizing-heuristics section-3.
---

# Iteration 1: Telemetry Index and Producer

**Milestone:** M3 — observe
**Goal:** A **new** `malcolm_ai_telemetry-*` fact-table index exists — an explicit (non-`dynamic:true`) mapping carrying the P5.1 field set (`event_type`, `node_name`, `tool_name`, `params_redacted`, `outcome`, `size`, `user_decision`, `destructive`, `duration_ms`, `model_id`, `surface`, `traceId`+`thread_id` join keys, and the corpus-fitness fields `tier_hit`/`tier_expected`/`tier_correct`/`route_confidence`), registered with a rollover write-alias at checkpoint-bootstrap time — and a producer drains the deferred audit-middleware write into it, with `prop-dspy-route-0709/T6` confirmed to align to the same underscore-named index with no rename.
**Estimated Effort:** ≈16h (≈2d) — 4×S + 1×M

This iteration realizes proposal `prop-grounding-0709/P5.1` (telemetry index) and `prop-grounding-0709/P5.2` (producer drain). It stands up the fact table and the write path; Iteration 2 adds the dashboards, ISM retention, and query hashing/redaction on top. **It does not extend `malcolm_ai_traces` (OTel/Data-Prepper-locked, `dynamic:true`) or `malcolm_ai_checkpoints` (`dynamic:strict` opaque blobs)** — a net-new fact-table index, per the proposal. The **roadmap** OQ-003's naming half is already resolved in the proposal to `malcolm_ai_telemetry-*` (underscore, matching the repo convention) — not to be confused with this tree's OQ-003 (Tier-0 area grouping) — and this iteration does not re-open it; its coupling half is this tree's OQ-006, resolved below.

**Parallelism / soft dependency:** M3 is **parallel-safe with M1** — the index, bootstrap wiring, and producer drain depend only on the already-shipped audit middleware and checkpoint bootstrap, not on M1/M2 deliverables. The `tier_*`/`route_confidence` columns, however, are the *corpus-fitness closed loop* whose values are **produced by M1's tier-hit emit (P2.3) and M2's tier-attribution (P3.3)** — a **soft** dependency: the schema is authored here so the offline eval and the runtime telemetry share one signal definition, but the fields simply stay unpopulated until M1/M2 land. Per the **OQ-007 resolution (2026-07-13, rcooley)**, that shared definition is now fixed: **`tier_expected` is a labeled field carried by M2's corpus-fitness eval corpus (the join), and this runtime telemetry mirrors the identical definition** — same field semantics, same allowed values — so offline↔runtime rows are apples-to-apples. **No runtime heuristic** infers it; the field is simply nullable/absent for unlabeled live queries.

**Cluster coupling:** per the **OQ-006 resolution (2026-07-13, rcooley)**, this telemetry index is **co-located on Malcolm's existing OpenSearch cluster** (same-cluster) — the agent-introspection surface (`M3-I2-04`) must query it at runtime, which is the deciding constraint. The **failure-mode coupling is explicitly accepted** (if Malcolm's OpenSearch is degraded, AI telemetry degrades with it) as the cost of introspection, and belongs in M3's `risk-acceptance-log.md`. No isolated telemetry cluster, no second client/credential path.

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P5 (milestone M-A2): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L366-L408`
- P5.1 index + field list + "do not extend traces/checkpoints": `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L370-L382`
- P5.2 producer drain: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L384-L389`
- Cross-cutting telemetry-index row (P5 owns, T6 co-produces): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L160`
- Deferred audit write + graph-end-drain option (b): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L52-L68`
- Bootstrap template-registration pattern to mirror: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/bootstrap.py:L117` (`_put_traces_template`), `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/bootstrap.py:L182` (prefix env in `main()`)
- Traces template is `dynamic:true` (do-not-extend): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/traces_index_template.json:L14`
- Checkpoints template is `dynamic:strict` opaque blobs (do-not-extend): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/index_template.json:L14`
- Sibling T6 routing-telemetry (co-producer that aligns here): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L251-L262`
- Format/quality model for this tree: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/M1-measure/iteration-1-eval-corpus-and-scoring.md`

## Prerequisites

- **None hard within the initiative** — M3 is parallel-safe with M1/M2; the substrate this iteration extends (audit middleware `agent/middleware/audit.py`, checkpoint bootstrap `agent/checkpoint/bootstrap.py`) already ships from `prop-langgraph-0513`.
- **Soft:** the `tier_hit`/`tier_expected`/`tier_correct`/`route_confidence` columns are populated by M1 (P2.3 tier-hit emit) and M2 (P3.3 tier-attribution); authored here as unfilled schema. Their **definition** is already settled (OQ-007, below), so the schema is authoritative even while the values are pending.
- **All Iteration-1 open questions are resolved** — **OQ-006** (telemetry cluster coupling + retention/redaction tunability) and **OQ-007** (`tier_expected` labeling source, shared with M2) were both decided on **2026-07-13 by rcooley**. OQ-006: telemetry **co-locates on Malcolm's existing OpenSearch** (same-cluster; failure-mode coupling explicitly accepted), with the ISM retention window and redaction depth **customer-tunable via env** (the tunability clauses land in Iteration 2). OQ-007: **`tier_expected` is the eval-corpus label** (join, Option A) authored in M2's `M2-I1-01`, and **this iteration's runtime telemetry mirrors the identical definition** — no runtime heuristic. Both decisions are folded into `M3-I1-01` and `M3-I1-02`; **no issue in this iteration carries an open OQ.** The reciprocal `blocks-issues` edges are recorded on the resolved OQ files (OQ-006 → `M3-I1-02`; OQ-007 → `M3-I1-01`).

## Issues

### M3-I1-01: Telemetry fact-table index template

- **Description:** Author a **new** `malcolm_ai_telemetry_index_template.json` (alongside the existing `index_template.json` and `traces_index_template.json`) with `index_patterns: ["malcolm_ai_telemetry-*"]` and an **explicit** (not `dynamic:true`) mapping covering the P5.1 field set: `event_type` (keyword: `ask|tool_call|hitl_decision|route`), `node_name`, `tool_name`, `params_redacted`, `outcome`, `size` (long), `user_decision`, `destructive` (boolean), `duration_ms` (long), `model_id`, `surface`, the `traceId`+`thread_id` join keys, the corpus-fitness columns `tier_hit`/`tier_expected`/`tier_correct` (keyword/boolean) + `route_confidence` (float), and `query_hash` (keyword). **`tier_expected` mirrors M2's eval-corpus label definition exactly** — same field semantics, same allowed values as the label authored in `M2-I1-01` — and is **nullable/absent for unlabeled live queries** rather than heuristically populated; `tier_correct` is the deterministic comparison of `tier_hit` against that label. `query_hash` is produced at the drain boundary (`M3-I2-01`) and keyed on by the introspection dashboard (`M3-I2-04`), so it must have a home in this strict (non-`dynamic`) mapping even though the proposal only introduces it in P5.3. This is the fact-table contract the drain (`M3-I1-03`) and the sibling T6 (`M3-I1-04`) both write against. Implements the schema half of `prop-grounding-0709/P5.1`.
- **Labels:** telemetry, opensearch, configuration
- **Effort:** S (3–4h)
- **Blocks:** M3-I1-02, M3-I1-03, M3-I1-04, M3-I1-05, (cross-iteration) M3-I2-01, M3-I2-03, M3-I2-04
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** **OQ-007 resolved 2026-07-13 (rcooley): `tier_expected` comes from the eval-corpus label (join, Option A), and this template mirrors that definition exactly** — offline eval (`M2-I1-05`) and runtime telemetry therefore measure the same quantity, which is the entire point of emitting the signal at runtime. **No runtime heuristic** (Option B rejected; Option C's heuristic fallback not adopted): ground truth inferred by a heuristic would silently fold its errors into `tier_correct`. Explicitly a **new** index — do **not** extend `traces` (`dynamic:true`, `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/traces_index_template.json:L14`) or `checkpoints` (`dynamic:strict` opaque blobs, `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/index_template.json:L14`). Field list per `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L378-L382`.

### M3-I1-02: Telemetry index bootstrap + rollover alias

- **Description:** Extend `agent/checkpoint/bootstrap.py` with a `_put_telemetry_template` + `_ensure_telemetry_index` pair and a **rollover write-alias** (`malcolm_ai_telemetry` → `malcolm_ai_telemetry-000001`), registered in `main()` behind an `AI_TELEMETRY_INDEX_PREFIX` env var — mirroring the `_put_traces_template`/`_ensure_traces_index` idiom (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/bootstrap.py:L117,L182`). Bootstrap targets **Malcolm's existing OpenSearch cluster** (same-cluster, per OQ-006): **reuse the checkpoint bootstrap's existing OpenSearch client** — no second client, endpoint, or credential path is introduced. The write-alias is **net-new relative to the existing pattern** (traces/checkpoints create a bare `-000001` with no rollover alias); it is the anchor the Iteration-2 ISM rollover policy attaches to. Idempotent (treat `resource_already_exists_exception` as no-op, as the existing helpers do). Realizes the "rollover alias + registered at bootstrap" half of `prop-grounding-0709/P5.1`.
- **Labels:** telemetry, opensearch, infrastructure
- **Effort:** S (3–4h)
- **Blocks:** M3-I1-05, (cross-iteration) M3-I2-02
- **Blocked by:** M3-I1-01
- **Open Questions:** none
- **Notes:** **OQ-006 resolved 2026-07-13 (rcooley): same-cluster — telemetry co-locates on Malcolm's existing OpenSearch**, because the `M3-I2-04` agent-introspection tool must query the telemetry index at runtime; an isolated cluster would force a second connection, second credential set, and a cross-cluster query into the agent's hot path. The **failure-mode coupling is explicitly accepted** (telemetry degrades with the cluster it describes) — record it in M3's `risk-acceptance-log.md`. There is therefore **no isolated-endpoint variant** of this issue: reusing the checkpoint bootstrap's OpenSearch client *is* the resolution. Rollover-pattern reference (single-index `-000001`, "no ISM rollover yet"): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/tracing.py:L364-L380`.

### M3-I1-03: Producer drain from the deferred audit write

- **Description:** Add the graph-end drain (option (b) named in the audit-middleware docstring) that projects the in-memory `state.audit_trail` `AuditEntry` list into the `malcolm_ai_telemetry-*` index at graph end. Map `AuditEntry` fields onto the fact-table columns: `tool_name`→`tool_name`, `params` (already `_redact_params`-scrubbed)→`params_redacted`, the JSON `result_summary`→`outcome`/`node_name`/`size`, `thread_id`→`thread_id` join key, `user_decision_for_destructive_tools`→`user_decision`; carry `event_type`, `model_id`, `surface`, `duration_ms`, and the tier-hit signal emitted by the M1 grounding tools. Reuse the existing async OpenSearch write style (`audit.py`'s `AuditLogger`, `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/audit.py:L75`), non-breaking per the docstring. Implements `prop-grounding-0709/P5.2`.
- **Labels:** telemetry, python, integration
- **Effort:** M (5–6h)
- **Blocks:** M3-I1-05, (cross-iteration) M3-I2-01
- **Blocked by:** M3-I1-01
- **Open Questions:** none
- **Notes:** The middleware currently **defers** the OpenSearch write and appends `AuditEntry` in memory only — the drain is the sanctioned follow-up (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L52-L68`). Params are already redacted before the `AuditEntry` is built (`_redact_params`, `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L178`); Iteration-2 `M3-I2-01` adds query hashing + redaction-depth tunability at the telemetry write boundary. Existing daily-index audit target for reference: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/audit.py:L22`.

### M3-I1-04: T6 co-producer alignment contract

- **Description:** Produce the cross-proposal seam artifact: a short contract note plus a **shared field-mapping/writer helper** so `prop-dspy-route-0709/T6` (routing telemetry — chosen tool, `route_confidence`, latency, `event_type:route`) writes into the **same** `malcolm_ai_telemetry-*` index with the identical field names the drain uses, landing **no rename**. Confirms the underscore naming resolution (**roadmap** OQ-003, already resolved in the proposal) holds end-to-end and records the co-producer boundary (P5 owns the pattern+naming; T6 aligns). Both producers write to the **same-cluster** index (this tree's OQ-006, resolved 2026-07-13), so the shared writer helper needs no second-endpoint variant. Realizes the "T6 alignment confirmed" deliverable of `prop-grounding-0709/P5.2`.
- **Labels:** telemetry, integration, documentation
- **Effort:** S (2–3h)
- **Blocks:** none (informs `prop-dspy-route-0709/T6` execution)
- **Blocked by:** M3-I1-01
- **Open Questions:** none
- **Notes:** T6 is the sibling's routing-telemetry signal and an explicit co-producer of this index (`github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L251-L262`); the sibling flags that the name "must align before landing to avoid a rename later." Cross-cutting ownership row: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L160`. Sharing the writer helper (not just prose) keeps both producers structurally in lock-step.

### M3-I1-05: Telemetry index + drain integrity test

- **Description:** A committed pytest (hermetic — fake/smoke OpenSearch prefix, no live cluster required) asserting: the telemetry template registers idempotently, the concrete mapping matches the `M3-I1-01` field contract (types + presence of the `tier_*`/`route_confidence` columns), the rollover write-alias resolves to `-000001`, and a sample `AuditEntry` round-trips through the `M3-I1-03` drain into a schema-valid telemetry document (join keys populated, `params_redacted` present, no dropped-on-the-floor fields). Guards the schema+drain against silent drift as the fact table grows. Realizes the verifiable half of this iteration's goal.
- **Labels:** telemetry, testing, python
- **Effort:** S (3–4h)
- **Blocks:** none
- **Blocked by:** M3-I1-02, M3-I1-03
- **Open Questions:** none
- **Notes:** Mirrors the sibling's dedicated integrity-validation issue (`M1-I1-06`, `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/M1-measure/iteration-1-eval-corpus-and-scoring.md`). Hermetic — no LLM, no live OpenSearch — so it runs in CI alongside the existing checkpoint/traces bootstrap tests.
