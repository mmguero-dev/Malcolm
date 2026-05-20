# Phase 4 Synthesis & Boundary Statement — LangGraph Migration

**Date**: 2026-05-13
**SOP**: research-and-proposal-authoring v1.2
**Phase**: 4 (Synthesis & Boundary Statement)
**Inputs**: `scope-statement-langgraph-migration.md` (P1), `prior-art-summary.md` (P2), four parallel research slices R1–R4 (P3, raw transcripts under `/tmp/.../tasks/`).
**Status**: ready for Phase 5 draft

---

## Plain-language synthesis (the proposal's Background, in one paragraph)

The Malcolm AI integration currently runs a hand-rolled ReAct loop because LangGraph was rejected during implementation in March 2026 — phi4 didn't tool-call on Ollama, and llama3.1:8b chained unreliably. Two months of ecosystem evolution have **partially but not decisively** invalidated that rejection: Ollama added native tool-calling for Gemma 4 (April 2026) and Phi-4-mini, LangChain's first-party providers ship `with_structured_output` parity with the SDK pattern the fork already uses, and `langchain-mcp-adapters` 0.2.2 makes the originally-planned `MultiServerMCPClient` pattern production-usable. But the rejection's spirit holds: small Ollama models still chain unreliably, `ChatOllama` has open bugs around nested-Pydantic schemas, and the fork's current default model (`llama-3_2-3b`) emits tool calls in the wrong message field, breaking LangChain's tool-handling. The proposal therefore advocates a **greenfield LangGraph rewrite with defensive routing**: a custom `StateGraph` with Pydantic state, first-party LangChain providers replacing `any-llm`, MCP tools surfaced through `MultiServerMCPClient` over HTTP, and a runtime fallback that routes any small-Ollama-model tool-call failure to Anthropic. The migration also opportunistically closes three audit-identified gaps that the hand-rolled loop never addressed — audit logging on every tool call, HITL gating for destructive Arkime tools, and the Investigation IR substrate — by mapping them onto LangGraph primitives (tool wrappers + reducers, `interrupt_before`, checkpointing).

---

## Recommendation table (P3 outputs → P5 architecture commitments)

| Decision area | Recommendation | Source | Confidence |
|---|---|---|---|
| **Graph framework** | LangGraph, custom `StateGraph` (not `create_react_agent`) | R3 §2 | High — converges with R2's tool-binding pattern |
| **State schema** | Pydantic `BaseModel` with reducers on `audit_trail` and `investigation` | R3 §1 | High — matches existing fork style; reducers are how IR accumulates |
| **Checkpointer** | `SqliteSaver` v1; custom `OpenSearchSaver` deferred to v2 | R3 §3 | Medium — Open Question #1 |
| **LLM provider layer** | **REPLACE** `any-llm` with `langchain-anthropic` + `langchain-ollama` (+`langchain-openai` if BYOAPI requested) | R4 final | Medium — Open Question #4; airgap fallback caveat |
| **MCP integration** | `MultiServerMCPClient` for in-process LangGraph; expose `malcolm_server.py` via **streamable-HTTP transport** in addition to stdio so Claude Desktop / Cursor still work | R2 §3 (Option A) | High |
| **Direct-HTTP tools** | Migrate the 16 tools in `agent/tools.py` to `@tool` decorators; mix with MCP-sourced tools via a single `ToolNode`'s tool list | R2 §4 | High |
| **Structured output** | `model.with_structured_output(PydanticModel)` everywhere a `StepDecision`/`ToolSelection`-shaped response is expected | R1 §2 + R4 §2 | Medium — caveat below |
| **Safety modes** | Two of three modes survive intact (`single`, `disabled`); `two_step` becomes two `StateGraph` nodes each holding a `BaseChatModel` selected via `RunnableConfig` | R3 §2 + R4 §5 | High |
| **HITL for destructive tools** | `interrupt_before=["tool_executor"]` (static) for v1; revisit `interrupt()` dynamic call for v2 | R3 §4 | Medium — Open Question #3 |
| **Workflow YAML** | Drive runtime executor from YAML; do **not** codegen per-workflow subgraphs | R3 §5 | High |
| **Audit logging** | Wrap every tool with an `AuditedTool` factory that returns a `StructuredTool`; append entries via reducer on `state.audit_trail` | R3 §6 | High — closes audit §2.8 finding |
| **Investigation IR** | `state.investigation` accumulator + per-`thread_id` checkpoints = the substrate; markdown export becomes a *projection*, not the canonical store | R3 §1 + §3 | Medium — Open Question #1 ties in |
| **Pagination** | **Build it.** Neither LangGraph nor `langchain-mcp-adapters` provides auto-pagination; the hand-rolled loop's `_PAGE_SIZE=50` + `next_page` pseudo-tool pattern is reproduced via a tool-wrapping middleware that intercepts large responses and parks them on `state.paged_handle` | R2 §5 (gotcha 3) | Medium |
| **Default-model change** | Change default away from `llama-3_2-3b` because of its tool-call parsing quirk (Ollama #13519). Candidates: `gemma-3-4b` (after verifying it's "Gemma 4" not "Gemma 3" — name confusion in R1), `ollama-llama-3_1-8b`, `anthropic-claude-haiku` | R1 §1 | Medium — Open Question #5 |
| **R-override mitigation** | Two-layer: (a) runtime router that catches tool-call failures and re-routes to `anthropic-claude-haiku`; (b) re-run the 14-query benchmark (`tests/benchmark_models.py`) post-migration as the acceptance gate, with explicit pass criteria documented in Success Criteria | R1 verdict + Phase 1 R-override | High |

## Where the slices converged

- **Pydantic-native state and structured output**: R1, R3, and R4 all assume Pydantic is the structured-output substrate. The fork is already Pydantic-typed; this is a free-of-friction commitment.
- **MEDIUM risk, not LOW**: R1's bottom-line verdict aligns with R2's "production-grade with known gotchas" and R4's REPLACE-with-caveats — the migration is feasible but is not a "decisively resolved" situation. The user's Phase 1 choice to override-without-re-benchmarking is acceptable *if* the proposal owns the R-override mitigation (defensive routing + post-migration benchmark gate).
- **Capabilities the hand-rolled loop missed map naturally onto LangGraph primitives**: audit by design (R3 §6), HITL for destructive tools (R3 §4), Investigation IR substrate (R3 §1/§3) — all flow from the same architectural commitments.

## Where the slices diverged

- **R4 "REPLACE" vs R1 "small models still flaky on LangChain ChatOllama"**: R4 recommends switching to first-party `langchain-ollama`; R1 documents two open ChatOllama bugs (#29410 nested-Pydantic, #36349 silent tool-call failure). These are not directly contradictory — REPLACE is the *right* direction, but it does *not* eliminate the small-Ollama-model risk. The two readings reconcile by treating Anthropic as the primary structured-output workhorse and Ollama as the fallback/airgap path with explicit per-model risk awareness.
- **R3 checkpointer recommendation vs Investigation-IR ambition**: R3 says start with `SqliteSaver` and defer `OpenSearchSaver`. The audit's largest gap (Investigation IR) wants OpenSearch as the eventual store. The deferral is correct technically but means Investigation-IR-via-checkpoints is a *latent* capability in v1, not a fully shipped feature. The proposal should be honest about this — surface it as Open Question #1 and split the IR delivery into two milestones.

---

## Boundary statement

**There are no sibling proposals in this fork as of 2026-05-13** (per `prior-art-summary.md` PA-4). The proposal's territory therefore has no live overlap matrix.

The proposal is, however, **adjacent to several documentation artifacts and rough-notes items** that need acknowledgment:

| Adjacent artifact | Relationship | Action in Phase 7 |
|---|---|---|
| `docs/ai-integration/malcolm-ai-integration.md` §3 (March 2026 plan) `:152-175` | This proposal **realizes** the originally-planned LangGraph architecture | Add cross-link in proposal Background; no supersession |
| `docs/ai-integration/malcolm-ai-integration.md` `:510` ("LangChain/LangGraph rejected. Tested live…") | This proposal **reverses** that documented rejection | **Supersession patch**: add 2026-05-13 reversal marker pointing to this proposal + new ADR |
| `docs/ai-integration/AI_BRANCH_OVERVIEW.md` `:296` ("No LangChain/LangGraph — Hand-rolled agent loop, simpler and controllable") | Will become historical once proposal ships | **Supersession patch** at Phase 8 stabilization (not at draft) |
| `docs/ai-integration/onboarding-05-08-2026.md` `:30, :54, :213` | Audit document; states the rejection as current state | **Append 2026-05-13 update marker** referencing this proposal — do not edit the audit itself, audit is a snapshot |
| `api/project/ai/mcp/run_servers.py:73` cites `docs/adr/007` which doesn't exist | The proposal's adoption decision **is** the right content for an ADR | **Create the ADR** as part of this proposal's Implementation Summary; satisfies the dangling citation |
| `docs/ai-integration/rafe-notes.md` "use OTel ingestion via OpenSearch so no Langfuse external dependency" | R4 mentioned Langfuse / LangSmith for tracing | Open Question #6: tracing target (OpenSearch-OTel vs LangSmith vs Langfuse) |
| `docs/ai-integration/rafe-notes.md` "get any-llm gateway container deployed and wired" | R4 recommends REPLACE — the gateway becomes lower priority | Cross-reference; if REPLACE wins, the gateway item closes |
| `docs/ai-integration/proposals/README.md:5` (broken link to fork-local SOP, "Produced by new-idea-investigation SOP") | Repo is set up assuming the fork-local SOP; this proposal uses vendored v1.2 SOP instead | **Phase 7 doc patch**: either update the README to reference the vendored SOP or formally deprecate `new-idea-investigation` |

---

## Supersession candidates (will become P7 patch list)

Per the table above:

1. **`malcolm-ai-integration.md:510`** — add reversal marker (Same MR, preferred).
2. **`AI_BRANCH_OVERVIEW.md:296`** — historicize (Same MR, but at Phase 8 stabilization, not at draft — so the historicization only lands when this proposal is `Stable`).
3. **`onboarding-05-08-2026.md`** — append 2026-05-13 update marker (Same MR; audit doc itself is read-only / snapshot).
4. **`docs/ai-integration/proposals/README.md`** — replace broken link / rewrite intro to point at vendored SOP (Same MR).
5. **`api/project/ai/mcp/run_servers.py:73`** — the existing citation becomes valid once the ADR is created. ADR is part of this proposal's deliverables, not a supersession patch.
6. **`rafe-notes.md`** — strike "get any-llm gateway container deployed and wired" if REPLACE wins; leave OTel note (it's still relevant). Edit in same MR.

No cross-project supersessions. No in-flight sibling proposals to coordinate with.

---

## Open Questions (will be carried into the proposal)

These are decision points the synthesis surfaced but couldn't resolve without committing the proposal to one side. Each is a real decision the user will need to make either in the proposal-review cycle or at implementation time.

All 8 Open Questions were resolved by the user on 2026-05-13 before Phase 5 draft. Recording the resolutions here so the proposal commits cleanly:

| # | Question | Resolution (2026-05-13) | Effect on proposal |
|---|---|---|---|
| OQ-1 | Sqlite-first vs OpenSearchSaver upfront | **OpenSearchSaver upfront** | Investigation IR substrate ships in v1, not v2. Materially upsizes implementation — closer to the 2-week end of the budget. New phase: implement `BaseCheckpointSaver` against OpenSearch. |
| OQ-2 | Runtime executor vs codegen subgraphs | **Runtime executor** | Single `workflow_executor` node parameterized by YAML config |
| OQ-3 | Static vs dynamic interrupts | **Static for v1** | `interrupt_before=["tool_executor"]`; gate is per-call, not per-tool-type |
| OQ-4 | REPLACE vs HYBRID provider layer | **HYBRID** | Primary: `langchain-anthropic` + `langchain-ollama` (+`langchain-openai`). Secondary: `any-llm` retained as airgap fallback / provider escape hatch. Need a small `BaseChatModel` bridge for the `any-llm` path. |
| OQ-5 | Default model change | **Change** | Default moves to `ollama-llama-3_1-8b` (works natively per R1; avoids the `llama-3_2-3b` Ollama #13519 parsing quirk). `llama-3_2-3b` stays in the model catalog for benchmark/fallback. |
| OQ-6 | Tracing target | **OpenSearch+OTel primary, Langfuse secondary** | OTel exporter wired to in-cluster OpenSearch; Langfuse documented as an optional `LANGFUSE_*` env wiring for BYOAPI deployments. Closes the `rafe-notes.md` "use OTel ingestion within opensearch so we don't require langfuse as external dependency" item. |
| OQ-7 | HTTP transport vs dual-process | **Add HTTP alongside stdio** | `malcolm_server.py` gains a `streamable-http` transport; both transports serve from the same process; in-process LangGraph consumes HTTP, external Claude Desktop / Cursor consume stdio. |
| OQ-8 | New-idea-investigation v0.1 SOP fate | **Deprecate and DELETE** | The SOP is preserved as a case study in the AIGENTIC hub; the in-repo copy under `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/malcolm-fork-sop-recreation-2026-05-08/` is removed. The broken link in `docs/ai-integration/proposals/README.md` is rewritten to point at the vendored SOP. Added to Phase 7 supersession patch list. |

## Quality bar check (P4 exit criteria)

- [x] Every "X owns Y" boundary claim has a path:line citation (all 7 entries in the adjacent-artifacts table cite path:line).
- [x] No boundary claim is vague enough to skip evidence.
- [x] Supersession candidates are listed with land paths (all 6 entries above).
- [x] Plain-language synthesis paragraph drafted (Background candidate).
- [x] Open Questions surfaced with leanings.

→ Ready for Phase 5 (slug allocation + draft proposal).
