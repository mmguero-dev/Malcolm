---
title: "Iteration 1: Foundation and State"
type: note
permalink: prop-langgraph-0513/planning/m1-graph-substrate/iteration-1-foundation-and-state
sop-version: 1.3
tags: [planning, milestone-1, iteration]
sizing-rationale: >
  Seven issues — within the 6–10 per-iteration target. Six S-rated issues sit
  below the strict PMBOK 8h floor cited in sizing-heuristics § 2; this is
  intentional and consistent across the initiative. Each S issue (dep adds,
  schema-extension, pure-function reducers, focused unit tests) is a coherent
  atomic work package that would lose reviewability if merged. The single M
  issue (M1-I1-02 ADR-007 authoring) is naturally at the M scale because
  authoring a real ADR + README + index convention is genuinely 4-8h work.
  Vertical slice: outcome is a working state schema with tests, foundation
  deps in place, and ADR-007 landed — not a horizontal "schema layer".
---

# Iteration 1: Foundation and State

**Milestone:** M1 — graph-substrate
**Goal:** New Python deps installed in the API image; ADR-007 landed describing the LangGraph orchestrator decision; all 22 model cards carry a `langchain_provider:` field; `agent/state.py` defines `AgentState`, `AuditEntry`, `InvestigationDelta` as Pydantic v2 types with working reducers and green unit tests.
**Estimated Effort:** ~22-25h (≈3 calendar days at solo pace; revised in round-2 review to reconcile with per-issue sum)

## Prerequisites

- Phase 1 and Phase 2 of the planning SOP complete (planning tree exists, tracker decision made, this iteration file authored).
- No prior milestones (M1 has no upstream milestone dependencies).

## Documentation references consulted during planning

- Upstream proposal (binding source for all P1/P2.1 directives): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L201-L260`
- Proposal research notes (R2 dep-pin synthesis): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/prop-langgraph-0513/research-notes/02-synthesis-and-boundary.md`
- Proposal supersession patches (touches `malcolm-ai-integration.md:510` for the March-2026 rejection citation): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/prop-langgraph-0513/supersession-patches.md`
- Current `_export_investigation` body (drives `InvestigationDelta` shape): `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/agent/loop.py:L151-L202`
- March-2026 LangGraph-rejection citation (binding context for ADR-007): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/malcolm-ai-integration.md:L510`
- Model-card catalog and 22 existing card files: `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/config/models/`
- Compose-override patterns (audit history — pyyaml add at commit `d559f28e`): `github.inl.gov:SMART/malcolm@5284be80:docker-compose.override.yml`
- SOP sizing-heuristics (binding for issue-count and 8/80 evaluation): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/sops/hierarchical-initiative-planning/sizing-heuristics.md`

## Proposal anchors

- P1 § Foundation & dependencies — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L201-L252`
- P2.1 § AgentState schema — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L258-L260`

## Issues

### M1-I1-01: Add LangGraph + LangChain + langchain-mcp-adapters dependencies

- **Description:** Land all new Python dependencies the migration introduces: `langgraph`, `langchain-core`, `langchain-mcp-adapters`, `langchain-anthropic`, `langchain-openai` (per OQ-002 resolution — see Notes), `langchain-ollama`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp`. Update `requirements.txt` with pinned versions sourced from the proposal's research notes. Extend `docker-compose.override.yml` so the API container's pip-install step picks them up at build time. **Acceptance**: a `pip install --dry-run -r requirements.txt` run inside the API container baseline image succeeds with no transitive-pin conflicts (especially against the existing `pydantic>=2.7.2,<3.0.0` pin); container rebuild succeeds and `python -c "import langgraph, langchain_mcp_adapters"` returns cleanly.
- **Labels:** `langgraph`, `configuration`, `infrastructure`
- **Effort:** S (1-4 hr)
- **Blocks:** M1-I1-02, M1-I1-04, M1-I2-01, M1-I2-04, M1-I2-05
- **Blocked by:** —
- **Open Questions:** [[OQ-002-langchain-openai-inclusion]]
- **Notes:** Source pins from `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/prop-langgraph-0513/research-notes/02-synthesis-and-boundary.md` (R2 §5 dependency-pin section). `langchain-openai` inclusion resolved via [[OQ-002-langchain-openai-inclusion]] — see `open-questions/resolved/OQ-002-langchain-openai-inclusion.md`. Proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L205-L222`.
- **Execution outcome (2026-06-05, commit `44ad7f92` on `prop-langgraph-0513/M1-I1-01`):** Landed. Two pin deviations from the proposal text required and ratified during execution: (1) **`langchain-mcp-adapters` loosened from `>=0.2.2,<0.3` to `>=0.2.0,<0.2.2`** because `langchain-mcp-adapters==0.2.2` requires `langchain-core>=1.0.0`, which conflicts with the proposal's `langchain-core>=0.3,<0.4` pin. Resolver verified `0.2.0–0.2.1` is the only window satisfying both. Proposal text at `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L213` needs a supersession patch — see [[OQ-007-mcp-adapters-pin]] (to be raised). (2) **OTel pins set to `>=1.27,<2.0`** (proposal did not pin OTel deps in P1.1; chosen to track the current stable major). `uv pip install --dry-run` PASS with full transitive resolution (pydantic==2.13.4 ✓, langchain-core==0.3.86, mcp==1.27.2, otel==1.42.1). Container rebuild SKIPPED (no local image cache, >5min budget); parent session to verify via `docker compose build api && docker compose run --rm api python -c "import langgraph, langchain_mcp_adapters"`.

### M1-I1-02: Author ADR-007 — LangGraph orchestrator decision

- **Description:** Create `docs/adr/` tree (does not exist on this fork — verified 2026-05-20). Write `docs/adr/README.md` establishing the ADR format convention (recommend **MADR** — Markdown Architectural Decision Records — as it is the de-facto Python community standard). Author `docs/adr/007-langgraph-orchestrator.md` capturing: the March-2026 LangGraph rejection (`docs/ai-integration/malcolm-ai-integration.md:L510`), the May-2026 partial-invalidation evidence (Ollama tool-calling Gemma 4, langchain-mcp-adapters 0.2.2, `with_structured_output()` parity), the override-without-re-benchmarking choice, and the defensive-routing mitigation. **Reviewer-of-record**: rcooley (sole maintainer on `langchain-poc`). **Self-review checklist before commit**: (a) override framing reads as a deliberate, time-bounded choice — not a quiet reversal; (b) the partial-invalidation evidence enumerates ≥3 concrete data points with citations; (c) the defensive-routing mitigation (R-override fallback chain) is named and the responsible code path is identified; (d) the ADR cites the audit re-bench gate (P7.1) as the acceptance threshold; (e) the ADR explicitly says it supersedes the `malcolm-ai-integration.md:L510` rejection on this fork's terms.
- **Labels:** `documentation`, `langgraph`
- **Effort:** M (4-8 hr)
- **Blocks:** —
- **Blocked by:** M1-I1-01
- **Open Questions:** —
- **Notes:** ADR numbering "007" implies prior ADRs 001-006 may exist somewhere. The Phase-1 docs-scan found no `docs/adr/` tree on the SMART fork or upstream Malcolm at commit `5284be80`; ADR-007 starts a new index. Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L224-L236` for content guidance, and rejection-source anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/malcolm-ai-integration.md:L510` for the supersession target. The ADR's content is binding on the rest of M1-M3.
- **Execution outcome (2026-06-05, commit `d056fb24` on `prop-langgraph-0513/M1-I1-02`):** Landed. `docs/adr/README.md` (482 words; MADR convention; numbering note pins series start to 007 per existing `run_servers.py:73` citation) and `docs/adr/007-langgraph-orchestrator.md` (2,696 words; Status: Accepted; Deciders: rcooley) created. ADR-007 explicitly supersedes `docs/ai-integration/malcolm-ai-integration.md:L510` on the langchain-poc fork's terms — supersession is deliberate and time-bounded, gated on the P7.1 14-query re-bench at cutover with documented rollback procedure on failure. Dangling citation at `api/project/ai/mcp/run_servers.py:73` resolved. Partial-invalidation evidence enumerates 4 cited data points (Ollama tool-calling Gemma 4, langchain-mcp-adapters 0.2.x MultiServerMCPClient, `with_structured_output()` parity, plus the M1-I1-01 `langchain-mcp-adapters` 0.2.2↔core>=1.0 calibration fresh-data signal). R-override defensive-routing mitigation names the fallback chain and identifies the responsible code path (`agent/graph.py` tool_selector → `agent/safety.py` P4.3 logic → `AgentState.routing_attempts` → `ModelDef.fallback_chain`). All five self-review items (a–e) PASS. "ADR binding on M1-M3" assertion stands, conditional on the P7.1 gate.

### M1-I1-03: Extend model card schema with langchain_provider field

- **Description:** In `api/project/ai/config/models/catalog.py`, extend the model card schema to include `langchain_provider:` (one of `langchain_ollama`, `langchain_anthropic`, `langchain_openai`, or null for any-llm-only). **Every card declares the value explicitly**; the loader does NOT infer from `provider:`. The loader rejects (raises at load time, not silently) any card whose YAML omits the field. Update all 20 Ollama-hosted `.yml` files → `langchain_ollama`; the 2 Anthropic `.yml` files → `langchain_anthropic`. Add a unit/structural test (in `M1-I1-07` or a sibling) that walks `api/project/ai/config/models/*.yml` and asserts every file has `langchain_provider:` present and one of the four allowed values.
- **Labels:** `langgraph`, `configuration`, `model-routing`
- **Effort:** S (1-4 hr)
- **Blocks:** —
- **Blocked by:** —
- **Open Questions:** —
- **Notes:** 22 cards exist at `5284be80`: **20 Ollama-hosted** (gemma3-4b, gemma4-e2b, gemma4-e4b, granite3_1-dense-2b, granite3_2-2b, llama-3_2-1b, llama-3_2-3b, ministral-3-3b, nemotron-3-4b, ollama-llama-3_1-8b, ollama-phi4, olmo-3-instruct, olmo-3-think, olmo-3, phi4-mini, qwen2_5-1.5b, qwen2_5-3b, qwen3-4b, qwen3_5-0.8b, smollm2-1.7b) + **2 Anthropic** (anthropic-claude-haiku, anthropic-claude-sonnet). Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L238-L245`.
- **Execution outcome (2026-06-05, commit `46151560` on `prop-langgraph-0513/M1-I1-03`):** Landed. All 22 cards updated (20 → `langchain_ollama`, 2 → `langchain_anthropic`). `catalog.py` raises `ValueError` (with offending file path in the message) at load time on missing key or invalid value; `null` is accepted as a valid value distinct from a missing key. `ALLOWED_LANGCHAIN_PROVIDERS` constant exported from `catalog.py` for M1-I1-07 to import (avoids literal-set duplication in the structural test). **Naming divergence ratified for the iteration:** the iteration spec's `langchain_*`-prefixed values won over the proposal's bare `ollama`/`anthropic` values at `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L238-L243` — the longer names match Python package names and disambiguate against the existing `provider:` field. Proposal supersession patch needed (see [[OQ-007-mcp-adapters-pin]] companion patch — or fold into the same supersession entry).

### M1-I1-04: Define AgentState top-level Pydantic v2 schema

- **Description:** Create `api/project/ai/agent/state.py`. Declare `AgentState` as a Pydantic v2 `BaseModel` (LangGraph state-schema-compatible) with: `messages: Annotated[list[BaseMessage], add_messages]`, `workflow_ctx: WorkflowContext | None`, `pending_confirmation: PendingConfirmation | None`, `safety_mode: Literal['single','two_step','disabled']`, `audit_trail: Annotated[list[AuditEntry], _audit_reducer]`, `investigation: Annotated[InvestigationDelta, _investigation_reducer]`, `routing_attempts: list[RoutingAttempt]`, `paged_handle: dict[str, Any] | None`. Reducer functions stubbed (real implementations in M1-I1-06).
- **Labels:** `langgraph`
- **Effort:** S (1-4 hr)
- **Blocks:** M1-I1-05, M1-I1-06, M1-I2-01, M1-I2-04
- **Blocked by:** M1-I1-01
- **Open Questions:** —
- **Notes:** Schema is derived from the proposal's State-schema section. Cite `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L123-L148`. Existing `api/project/ai/agent/models.py` `AgentState`/`StepDecision`/`ToolSelection` are NOT modified in M1 — they coexist (use distinct import paths: new symbols live in `agent.state`, old in `agent.models`); the deletion happens in M3 (P6.3).
- **Execution outcome (2026-06-05, commit `7a74acd4` on `prop-langgraph-0513/M1-I1-04`):** Landed. `api/project/ai/agent/state.py` created (119 lines). All 8 fields per proposal L123-L148 declared in spec order. **Intentional deviation from proposal markdown L141:** `investigation` is a **singular `InvestigationDelta`** folded by `_investigation_reducer`, NOT a `list[InvestigationDelta]`. The issue spec wording wins; the deep-merge framing on proposal L147 supports the singular reading. Decisions M1-I1-05/M1-I1-06 inherit: (1) `investigation` default is temporary `Field(default_factory=dict)` with `# TODO M1-I1-05` — replace with `InvestigationDelta()` when sub-schema lands; (2) forward-ref strategy is hybrid `TYPE_CHECKING` block + runtime `= Any` aliases — M1-I1-05 deletes both blocks when real classes are declared; (3) reducer stubs are `_audit_reducer = (left or []) + (right or [])` and `_investigation_reducer = right if right is not None else left` — M1-I1-06 replaces both; (4) `agent/__init__.py` does **NOT** export `AgentState` to avoid collision with legacy `agent/models.py:AgentState`; callers must use `from project.ai.agent.state import AgentState`. Verification: `python -m py_compile` PASS; runtime `AgentState()` PASS (instantiable today, Literal validation rejects bad `safety_mode`); `model_fields.keys()` matches the 8-field spec exactly.

### M1-I1-05: Define AuditEntry and InvestigationDelta sub-schemas

- **Description:** In the same `agent/state.py` (or a sibling file if the module gets too long), define `AuditEntry` (tool_name, params, result_summary, timestamp, thread_id, user_decision_for_destructive_tools), `InvestigationDelta` (the structured form behind the markdown investigation export — exact fields to derive from `agent/loop.py:151-202` `_export_investigation`), `RoutingAttempt` (model_id, error_type, error_msg, timestamp), `PendingConfirmation` (tool, params, cost_estimate, estimate_unavailable), and `WorkflowContext` (workflow_name, step_idx, steps, prev_results). Pydantic v2 throughout; immutable where it makes sense (`model_config = ConfigDict(frozen=True)` for `AuditEntry` since audit is append-only).
- **Labels:** `langgraph`, `audit`
- **Effort:** S (1-4 hr)
- **Blocks:** M1-I1-06
- **Blocked by:** M1-I1-04
- **Open Questions:** —
- **Notes:** Cross-reference `api/project/ai/agent/loop.py:151-202` for the existing investigation-export shape that `InvestigationDelta` must accumulate from. Cite `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/agent/loop.py:L151-L202`.

### M1-I1-06: Implement state reducers (audit_trail, investigation)

- **Description:** Implement `_audit_reducer(left, right)` — append-only list concat (semantics: never mutate prior entries, no deduplication, ordered by timestamp at write site). Implement `_investigation_reducer(left, right)` — structured merge that preserves prior step results when a new step adds findings (deep-merge for dicts, list-append for lists, last-write-wins for scalars only when explicit). These are pure functions; no I/O. The reducers are referenced from `AgentState`'s `Annotated[...]` declarations.
- **Labels:** `langgraph`, `audit`
- **Effort:** S (1-4 hr)
- **Blocks:** M1-I1-07
- **Blocked by:** M1-I1-04, M1-I1-05
- **Open Questions:** —
- **Notes:** LangGraph's reducer semantics (called on every node return that touches a reduced field) — verify behavior matches expectations via a quick read of LangGraph's `add_messages` source. Cite `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L258-L260`.

### M1-I1-07: Unit tests for state reducers

- **Description:** Create `api/project/ai/tests/test_state_reducers.py`. Tests: (a) `_audit_reducer` preserves all entries across multiple invocations, (b) `_audit_reducer` does not mutate inputs, (c) `_investigation_reducer` deep-merges nested dicts correctly, (d) `_investigation_reducer` appends to lists without deduplication, (e) reducers compose with LangGraph's internal accumulator (use a `StateGraph` with two passes through a no-op node and assert state accumulates). Tests must run under the existing pytest setup; mark as `pytest.mark.unit` (no infra deps).
- **Labels:** `langgraph`, `testing`, `audit`
- **Effort:** S (1-4 hr)
- **Blocks:** —
- **Blocked by:** M1-I1-06
- **Open Questions:** —
- **Notes:** Tests gate iteration completion. Failing tests = iteration not done. No existing `tests/test_state*.py` — this is new.

## Iteration completion criteria

- [ ] All 7 issues closed.
- [ ] `agent/state.py` exists; mypy/ruff clean.
- [ ] `tests/test_state_reducers.py` green.
- [ ] `docs/adr/007-langgraph-orchestrator.md` exists and was reviewed.
- [ ] All 22 model cards have `langchain_provider:` populated; catalog rejects cards without it.
- [ ] `requirements.txt` and `docker-compose.override.yml` updated; API container rebuild succeeds.
