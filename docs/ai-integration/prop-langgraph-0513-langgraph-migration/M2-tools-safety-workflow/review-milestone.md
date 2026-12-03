---
title: "Milestone Review: M2 — tools-safety-workflow"
type: note
permalink: prop-langgraph-0513/planning/m2-tools-safety-workflow/review-milestone
tags: [planning-review, milestone-review, milestone-2]
---

# Milestone Review: M2 — tools-safety-workflow

**Reviewed:** 2026-05-26
**Verdict:** ready

## Summary

M2's two-iteration plan covers proposal phases P3 (tools + audit) and P4+P5 (safety / HITL / workflow runtime) at full goal fidelity. Both iterations have current-round `pass` verdicts, all three blocking OQs (OQ-004, OQ-005, OQ-006) are resolved (so the OQ blocking gate clears without overrides), and the M1→M2 inbound handoffs (`AgentState` fields/reducers, `compile_graph()` topology with `interrupt_before`, ADR-007 prescription) are explicitly named and consumed at the issue level. The M2→M3 outbound handoffs (`build_all_tools()` registry, `safety_gate` node bodies, `POST /mapi/ai/v1/confirm`, `workflow_executor`, the projection-based investigation export) are each named and locatable in concrete files. Sizing is healthy across 14 issues (6 + 8), the 100% rule holds at the I1↔I2 boundary, and the documentation-reference footprint is the strongest in the initiative at SHA `5284be80`. Two pre-acknowledged non-blocking carryovers (I1 conservative-end effort framing; I2 ADR-007 bare-path placeholder pending M1-I1-02 landing) are recorded as recommendations, not gates.

## Goal Coverage Analysis

The milestone goal decomposes into six executable clauses; each maps 1:1 to issues in the two iterations with no gap and no overlap:

| Goal clause | Iteration | Issue(s) |
|---|---|---|
| Direct-HTTP tools migrated to `@tool` (with audit §2.4 fixes embedded) | I1 | M2-I1-01 |
| MCP transports (stdio + streamable-HTTP) exposed by `run_servers.py` | I1 | M2-I1-02 |
| `MultiServerMCPClient` wiring in `agent/mcp_client.py` | I1 | M2-I1-03 |
| Pagination middleware + `core:next_page` | I1 | M2-I1-04 |
| `AuditedTool` factory + mandatory single-registration tool path | I1 | M2-I1-05 |
| Tool-layer acceptance gate (`tests/test_tools.py`) | I1 | M2-I1-06 |
| `safety_gate` three-branch implementation (`single` / `two_step` / `disabled`) | I2 | M2-I2-01 |
| Destructive-tool manifest amendment + `pending_confirmation` detection | I2 | M2-I2-02 |
| Flask `POST /mapi/ai/v1/confirm` route (`Command(resume=…)`, audit-on-both) | I2 | M2-I2-03 |
| R-override defensive routing + model-card `fallback_chain:` field | I2 | M2-I2-04 |
| Workflow runtime executor (`agent/workflow_executor.py`) — `tools=[]` allowlist + `{prev.field}` substitution | I2 | M2-I2-05 |
| `_export_investigation` reimplemented as a stateless projection from `state.investigation` | I2 | M2-I2-06 |
| P4 test coverage (safety modes + destructive interrupt + fallback routing) | I2 | M2-I2-07 |
| P5 acceptance — 5-workflow E2E (`tests/test_workflows.py`) | I2 | M2-I2-08 |

The two acceptance-gate tests (M2-I1-06 for the tool layer, M2-I2-08 for the end-to-end workflow runtime) are correctly positioned as iteration-terminal and milestone-terminal gates respectively. **No coverage gap detected.**

## Iteration Sequencing

The sequencing is correct and matches the proposal's P3 → P4 → P5 ordering:

- **I1 first** (tools + audit): the `AuditedTool` registry is a hard prerequisite for I2 — every issue in I2 that runs tools (destructive HITL, fallback routing, workflow runtime) flows through the audited tool list built by `build_all_tools()`. There is no realistic parallelization between I1 and I2.
- **Within I1**: the internal DAG (M2-I1-01 ∥ M2-I1-02→M2-I1-03 ∥ M2-I1-04) converges at M2-I1-05 → M2-I1-06; established by I1's R2 review.
- **Within I2**: three parallel tracks (safety: M2-I2-01→M2-I2-02→M2-I2-03; routing: M2-I2-04; workflow: M2-I2-05→M2-I2-06) converge at M2-I2-07 → M2-I2-08.

For a solo developer the linearization I1 → I2 with the per-iteration sub-DAGs is the right path. No iteration could be reordered or parallelized at the milestone level.

## Cross-Iteration Dependencies

Cross-iteration deps are explicit and traceable through `Blocked by:` clauses:

| Edge | Concrete contract |
|---|---|
| M2-I2-01 → M2-I1-05 | `safety_two_step` tool calls flow through audited tools |
| M2-I2-02 → M2-I1-05 (implicit) | destructive detection runs against the M2-I1-05 registry's tool name set |
| M2-I2-04 → M2-I2-01 | `tool_selector` integration point owned by M2-I2-01 |
| M2-I2-05 → M2-I1-05 | workflow-step `tools=[]` allowlist constrains the audited tool set |
| M2-I2-07 → M2-I1-06 (gating-semantics, implicit) | P4 tests run against an already-green tool layer |
| M2-I2-08 → M2-I2-07 | P4 acceptance precedes P5 acceptance |

Dependency-graph sketch (cross-iteration edges shown):
```
I1: 01 ──┐
    02 → 03 ─┤
    04 ─────┴→ 05 ─→ 06
                 │
                 │ (registry consumed by every I2 issue running tools)
                 ▼
I2: 01 ─┐                          
    02 ─┼─→ 03 ─┐                  
    04 ─┘       │                  
                ├──→ 07 ──→ 08     
    05 ─→ 06 ───┘                  
```

No hidden deps surfaced during this review. The M2-I2-04 ↔ M1-I1-02 (ADR-007) edge is the one cross-milestone content-binding and is visibly honored in M2-I2-04's description and Notes.

## Iteration Review Summary

### Iteration 1 — tools-and-audit (current verdict: `pass`, R2)

**R1 concerns raised (4 REQUIRED-for-pass):**
1. Audit-document target-path errors (§2.4 / §2.8 / §2.13.R) → resolved (R2 verified `onboarding-05-08-2026.md:L163/L219/L332` against on-disk content).
2. `agent/connections.py` → `api/project/ai/connections.py` path correction → resolved.
3. M2-I1-02 stdio/HTTP current-state mis-statement → resolved with explicit "current-state correction (verified 2026-05-26)" block and `run_servers.py:84` citation.
4. OpenSearch env-var naming (Python constant `OPENSEARCH_VERIFY_SSL` vs env var `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION`) → resolved with parenthetical disambiguation.

**R1 recommended items (8 total): 7 applied, 1 explicitly deferred:**
- Applied: `MultiServerMCPClient` singleton-with-lazy-init lifecycle (M2-I1-03); R-mcp-structured-content survey precondition (M2-I1-03 Notes); redaction-by-composition contract (M2-I1-05); fixture strategy + (e) error-path + (f) single-registration-path structural enforcement tests (M2-I1-06); forward-edge tightening of `Blocks:` declarations; `core:next_page` audit-wrap reminder; OQ-005 link not applicable to I1.
- Deferred (acknowledged in I1 R2): header effort estimate stays at `~20-32h` conservative end (vs full upper-sum `~56h`). Self-documented via the "conservative end of that envelope" parenthetical. **Disposition: known minor concern; not a blocker.**

**Outstanding for milestone review:** none beyond the explicit deferral above.

### Iteration 2 — safety-and-workflow (current verdict: `pass`, R2)

**R1 concerns raised (2 soft-warn + 4 minor refinements):**
- Soft-warn 1 (preamble manifest path missing `api/project/ai/` prefix) → fixed in R2.
- Soft-warn 2 (M2-I2-02 residual `"if OQ-004 resolves to..."` conditional) → fixed in R2; resolved-facts inserted with `agent/tools.py:L129-L140` / `:L350-L364` line references.
- Minor refinements (all applied): M2-I2-04 model-card schema co-location callout + 4-5 model chain-length cap with retry-storm rationale; M2-I2-03 race-condition acknowledgment; M2-I2-07 "at-most-once per fallback model" assertion; M2-I2-08 timestamp-handling strategy (`freezegun` / `mock.patch('datetime.datetime')`) with legacy line citations.

**R1 forward-looking deferral (1):** ADR-007 preamble path remains bare (`docs/adr/007-langgraph-orchestrator.md` "(in-fork; same SHA after M1 lands)") pending M1-I1-02 landing. Tracked as a milestone-review watch item, **not** a Phase-5 blocker.

**Outstanding for milestone review:** the ADR-007 SHA re-anchor (post-M1 landing) is the only carryover; treated as a recommendation in this review.

## Cumulative Effort Assessment

| Iteration | Issue count | Effort range (header) | Issue-sum lower | Issue-sum upper |
|---|---|---|---|---|
| I1 — tools-and-audit | 6 (1 L, 3 M, 2 S) | ~20-32h (~2.5-4d) | ~22h | ~56h |
| I2 — safety-and-workflow | 8 (6 M, 2 S) | ~30-50h (~4-6d) | ~26h | ~50h |
| **Milestone total** | **14** | **~50-82h (~6.5-10d)** | **~48h** | **~106h** |

Proposal Implementation Summary sizes M2 (P3+P4+P5) at **~5.5d**. The plan-tree midpoint (~66h ≈ ~8d at solo pace) is moderately above the proposal's headline figure but consistent with the realized-vs-proposal drift the planning-tree decision history records for M1 (M-bunched iterations land closer to upper bound). The I1 R2 review's "conservative end of the envelope" caveat for I1 is the appropriate hedge; I2 is within its declared range. **No deadline conflict** — this initiative has no externally imposed deadline beyond the proposal's aggregate 12.5d figure, and the M1/M2/M3 ratio (~3.5d / ~5.5d / ~3.5d) is preserved.

A solo developer with Claude assistance can complete the milestone in the declared `~6.5-10d` calendar range, plausibly closer to the upper end given M1's observed drift. Recommend the M2-execution-time tracking record actual vs estimate at iteration close so M3 sizing can be calibrated.

## Open-Question Blocking Status

Per Dimension 6 (MANDATORY GATE):

| OQ | Status | Resolution date | `blocks-milestones` | `blocks-issues` | Override needed? | Disposition |
|---|---|---|---|---|---|---|
| [OQ-004-arkime-hunt-create-tool-shape](../open-questions/resolved/OQ-004-arkime-hunt-create-tool-shape.md) | resolved | 2026-05-26 | `[M2]` | `[M2-I2-02]` | n/a | **Acceptable.** Option A — tool exists in `agent/tools.py:L129-L140`; manifest-only amendment; bidirectional linkage verified by I2 R2. |
| [OQ-005-prev-field-substitution-source](../open-questions/resolved/OQ-005-prev-field-substitution-source.md) | resolved | 2026-05-26 | `[M2]` | `[M2-I2-05]` | n/a | **Acceptable.** Option C — path-rewriting table in `workflow_executor.py`; YAMLs unchanged; bidirectional linkage verified by I2 R2. |
| [OQ-006-investigation-ir-markdown-retention](../open-questions/resolved/OQ-006-investigation-ir-markdown-retention.md) | resolved | 2026-05-21 | `[M2]` | `[M2-I2-06]` | n/a | **Acceptable.** Option A — markdown drop preserved as projection from `state.investigation`; bidirectional linkage verified by I2 R2. |

**Gate result: CLEARS.** All three blocking OQs are resolved; no `open` or `investigating` status; no entries needed in `risk-acceptance-log.md` (which correctly does not exist for this milestone). Verdict floor lifts from `ready-with-override` to `ready`.

## Integration Points

### Inbound (M1 → M2): well-defined

| Handoff | M1 ships | M2 consumes (issue) | Status |
|---|---|---|---|
| `AgentState` schema + reducers (`audit_trail`, `paged_handle`, `pending_confirmation`, `safety_mode`, `routing_attempts`, `workflow_ctx`, `investigation`) | M1-I1-04, M1-I1-05, M1-I1-06 | M2-I1-04, M2-I1-05, M2-I2-01, M2-I2-02, M2-I2-04, M2-I2-05, M2-I2-06 | **Well-defined** — field-level types named at consumption sites. |
| `compile_graph()` topology + `interrupt_before=["tool_executor"]` | M1-I2-04 | M2-I2-01 (safety branch wiring), M2-I2-02 (interrupt unmodified) | **Well-defined.** |
| OpenSearchSaver `get_tuple` / checkpointer write semantics + `refresh: "wait_for"` mitigation | M1-I2-01 | M2-I2-03 (Flask resume route) | **Well-defined.** |
| ADR-007 (defensive-routing-mitigation prescription) | M1-I1-02 | M2-I2-04 (content-binding) | **Well-defined and explicitly traced** — M2-I2-04 Notes name ADR-007 by ID and frame the issue as ADR-007's verification surface. |
| Model-card schema file (`langchain_provider:` extension landing) | M1-I1-03 | M2-I2-04 (`fallback_chain:` extension co-located) | **Well-defined.** |
| `langchain-core` / `langchain-mcp-adapters` dep pins | M1-I1-01 | M2-I1-01, M2-I1-02 | **Well-defined.** |

### Outbound (M2 → M3): well-defined and locatable

M3 (`cutover-and-acceptance`) consumes M2's outputs per the milestone-index Cross-milestone dependencies table. Each handoff is named in concrete files:

| Handoff | M2 ships (issue + file) | M3 consumes (proposal phase) | Locatability |
|---|---|---|---|
| `build_all_tools(state) -> list[StructuredTool]` entry point | M2-I1-05 — `api/project/ai/agent/tools_registry.py` | P6.1 / P6.2 (Flask + MCP caller migration) | **Locatable** — single-file entry point, public function signature named. |
| `safety_gate` node bodies (three branches) bound into `compile_graph()` | M2-I2-01 — `api/project/ai/agent/safety.py` | P6.1 (Flask `/mapi/ai/v1/ask` and `/workflow` routes) | **Locatable** — module + three named `RunnableLambda`s. |
| `POST /mapi/ai/v1/confirm` Flask route (HITL resume) | M2-I2-03 — extends existing `/mapi/ai/v1/*` blueprint | P6.1 (caller migration must preserve the new route) | **Locatable** — route path declared; blueprint conventions reused. |
| `workflow_executor.execute_step` callable bound to `workflow_step_planner` | M2-I2-05 — `api/project/ai/agent/workflow_executor.py` | P6.2 (MCP `workflow` tool migration) | **Locatable** — function signature matches the M1-I2-04 stub; one-line topology rebinding. |
| Investigation projection (`_export_investigation` replacement) | M2-I2-06 — `agent/workflow_executor.py` (same module as I2-05) | P6 (existing `list_investigations` / `get_investigation` MCP tools continue working) | **Locatable** — `MALCOLM_INVESTIGATIONS_DIR` semantics preserved; byte-equivalent output guaranteed by M2-I2-08 acceptance gate. |
| Audit trail + pagination semantics | M2-I1-04, M2-I1-05 — `agent/middleware/*.py` | P7.1 (14-query benchmark relies on pagination behavior parity) | **Locatable.** |
| Model-card `fallback_chain:` field + chain-length cap | M2-I2-04 — `api/project/ai/config/models/` schema extension | P7.1 (benchmark routes through the fallback machinery) | **Locatable.** |

**No underspecified handoffs.** Every M2→M3 contract names either a file path or a public function/route.

## Restructuring Signal

No restructuring signal. The two-iteration boundary (P3 vs P4+P5) is the natural one: I1 ships the tool registry, I2 fills the safety/HITL/workflow node bodies that bind tools through that registry. The decision-history entry from 2026-05-21 explicitly justifies absorbing P5 (~1d) into I2 because P5 alone would sit below the per-iteration issue floor and its inputs come from I1, not P4. The 100% rule holds at the iteration boundary (verified below). **Verdict component: pass.**

## Sizing Assessment

- **Iteration count:** 2 (target 2–5). **PASS.**
- **Implied time-span:** ~6.5-10 calendar days. (Warn threshold is > 12 weeks; split-required at > 26 weeks.) **PASS** with substantial margin.
- **Child-count balance across iterations:** I1=6, I2=8. Both within the 6-10 target band; difference is moderate and structurally justified (I2 absorbs three concerns — safety, HITL, workflow — at one issue per concern + two test issues, while I1 is the more cohesive tool-registry build-out). **PASS** — no severe imbalance.
- **100% rule at iteration boundary:** I1 covers P3 (tools + audit) end-to-end; I2 covers P4+P5 (safety + HITL + workflow runtime + projection) end-to-end. The two iterations are disjoint by phase and converge through M2-I1-05's `build_all_tools()` (I1 output, I2 dependency). **No gap, no overlap.** **PASS.**
- **`sizing-rationale:` dispositions:**
  - I1 frontmatter rationale (lines 7-18): covers the L outlier (M2-I1-01, no SPIDR split) and the two S outliers (M2-I1-02, M2-I1-03, focused single-file changes). **Disposition: plausible.**
  - I2 frontmatter rationale (lines 7-19): covers the two S outliers (M2-I2-02 manifest amendment, M2-I2-06 projection) and justifies the I2-07/I2-08 test split. **Disposition: plausible.**
  - No issue-level `sizing-rationale:` entries (none needed beyond the iteration-level blocks).
  - No `missing-but-required` rationales detected.

## Documentation References Coverage (v1.1+)

- **Aggregate reference count across iterations:** I1 contributes ~12 preamble + 6 proposal-anchor + ~8 in-Notes ≈ **~26 references**; I2 contributes ~14 preamble + 7 proposal-anchor + ~6 in-Notes ≈ **~27 references**. **Milestone footprint: ~53 anchored references** at SHA `5284be80`.
- **SOP version recorded in `tracker-config.md`:** `v1.3` (line 4 of `tracker-config.md`). Matches the SOP version cited in `AGENTS.md` and the iteration files' `sop-version: 1.3` frontmatter field. **Matches: yes.**
- **Subsystems touched without anchored doc reference:** none. Every touched subsystem (LangChain `@tool` decorator, `langchain-mcp-adapters` `MultiServerMCPClient`, LangGraph `Command(resume=…)`, Flask `/mapi/ai/v1/*` blueprint, audit logger `audit.py`, OpenSearchSaver, MCP server registration in `mcp/run_servers.py`, manifest YAML, workflow YAMLs, ADR-007) has at least one anchored reference in the milestone's combined preambles.
- **Cross-iteration SHA inconsistencies:** none. All anchored references are at `5284be80`; external references (LangChain docs URLs, GitHub issue references, `langchain-mcp-adapters` README) carry `retrieved 2026-05-21` date stamps consistently across both iterations.
- **Cross-iteration content consistency:** I1 and I2 reference the same proposal Risks section (`L558-L569`) and the same `audit-report.md` for motivating evidence; same SHA, no divergence.
- **Known carryover (deferred):** I2 preamble line 43 cites ADR-007 as a bare path (`docs/adr/007-langgraph-orchestrator.md` "(in-fork; same SHA after M1 lands)") rather than a SHA-anchored reference. This is an acknowledged deferral pending M1-I1-02 landing. **Disposition: recommendation, not blocker** — re-anchor at execution time once M1-I1-02 ships ADR-007 at a concrete SHA.
- **Verdict:** **pass.** Documentation footprint is the strongest in the initiative (matches I1 R2's "strongest preamble in the initiative" finding); the single deferred ADR-007 anchor is the only soft warn and is documented in both the iteration file and its R2 review.

## Recommendations

The milestone clears to `ready`. The following are non-blocking observations to carry into M2 execution and M3 Phase-4 planning:

1. **(Carryover, non-blocking — I1)** Header effort range `~20-32h` for Iteration 1 is the conservative-end framing; the per-issue upper sum is ~56h. The author elected to keep the conservative framing with an explanatory parenthetical. **Action:** at iteration close (post-execution), record actual elapsed effort against the range; if actuals exceed 32h, revisit the framing convention for M3.

2. **(Carryover, non-blocking — I2)** Preamble line 43 ADR-007 reference is a bare path with a "(in-fork; same SHA after M1 lands)" placeholder. **Action:** once M1-I1-02 (ADR-007) lands at a concrete SHA, re-anchor I2's preamble entry from the bare path to the SHA-anchored form. Track as a planning-hygiene cleanup, not a Phase-6-blocker.

3. **(Forward-looking — M3 Phase 4 planning)** M2→M3 outbound handoffs are well-defined; when M3 enters Phase 4 (iteration planning), the planner should consume the following M2 outputs as documented prerequisites in each M3 iteration preamble:
   - `agent/tools_registry.py::build_all_tools()` as the sole tool-binding entry point (per M2-I1-05's "single registration path" contract — closes audit §2.8 by construction).
   - `agent/safety.py` three branches + `state.safety_mode` selector contract (M2-I2-01).
   - `POST /mapi/ai/v1/confirm` route shape `{thread_id, approve, modifications?}` and its 409 race semantics (M2-I2-03).
   - `agent/workflow_executor.py::execute_step()` signature matching M1-I2-04's `workflow_step_planner` stub (M2-I2-05).
   - Investigation projection's byte-equivalence guarantee for `MALCOLM_INVESTIGATIONS_DIR` markdown drop (M2-I2-06) — directly relevant to P7.1's 14-query benchmark assertions if the benchmark inspects exported markdown.
   - Model-card `fallback_chain:` schema extension and chain-length cap (M2-I2-04) — relevant to OQ-R2 (Gemma 4 vs Llama 3.1 8B) when M3 raises it for P7 benchmark sizing.

4. **(Implementation-time, non-blocking)** Two minor planning-hygiene items deferred from the iteration reviews remain optional:
   - M2-I1-01 description uses the informal shorthand `agent/connections.py` once where the canonical path is `api/project/ai/connections.py` (already used in the same Description and preamble). Not load-bearing; can be tightened during implementation.
   - M2-I2-03 retains the "or wherever the existing `/mapi/ai/v1/*` routes are defined — confirm before placing" hedge. A 30-second grep at implementation time resolves it.

5. **(Recommendation, M2-execution-time)** Track actual vs estimated effort at each iteration close (I1, then I2). The midpoint of `~66h` ≈ `~8d` exceeds the proposal's `~5.5d` Implementation Summary figure for P3+P4+P5; record the delta so the M3 Phase-4 planner can calibrate against observed drift rather than the proposal's headline figure.

---

**Final verdict: `ready`.** All 13 assessment dimensions clear. The OQ blocking gate clears without overrides. The two iteration reviews are both at `pass` (R2). M1→M2 inbound handoffs are well-defined and consumed; M2→M3 outbound handoffs are well-defined and locatable in concrete files. Sizing is healthy at every level; 100% rule holds. Documentation footprint is the strongest in the initiative with a single explicit, acknowledged deferral (ADR-007 SHA re-anchor pending M1-I1-02 landing). The milestone is execution-ready.
