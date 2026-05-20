# Scope Statement — LangGraph Migration of AI Agent Loop

**Date**: 2026-05-13
**SOP**: research-and-proposal-authoring v1.2
**Phase**: 1 (Scope Intake & Stability Check)
**Status**: stable — proceed to Phase 2
**Tentative slug** (formalized in Phase 5): `prop-langgraph-0513`

---

## User intent (verbatim)

> read our recent reviews of the ai-integration feature that was developed by
> a coworker (see docs/ai-integration/). then we want to start our research
> and proposal SOP for how to replace the current custom agent loop found in
> the existing ai-integration work with a langchain/langgraph implementation

Recent review consumed: `docs/ai-integration/onboarding-05-08-2026.md`
(Part 2 audit, §2.3 in particular).

## The four scope questions

| # | Question | Answer |
|---|---|---|
| 1 | **What does "done" look like?** | **Greenfield rewrite.** Treat `api/project/ai/agent/loop.py` as a reference implementation; design the LangGraph version idiomatically; accept divergence in internal APIs and contracts; migrate the Flask + MCP callers to the new shape. One sentence: *the custom ReAct loop, SafetyGate, and ToolRegistry are replaced by an idiomatic LangGraph graph with a Pydantic state schema, and every existing caller (Flask `/mapi/ai/v1/*`, MCP `workflow` tool, MCP `ask` tool) is migrated to drive that graph.* |
| 2 | **Rough effort** | **3 days – 2 weeks.** Standard proposal under this SOP. Full lifecycle applies (P1–P8, P9 conditional). |
| 3 | **Standalone or extension?** | **(a) Standalone proposal.** Not an extension of an existing proposal (there are none in `docs/ai-integration/proposals/`). Not an ADR — the decision has architectural weight but also a substantial implementation, which is what this SOP is for. Not single-feature (touches >1 file/subsystem), so not spec-kit. |
| 4 | **Cross-project blast radius?** | **Fork-local only.** Changes are confined to `api/project/ai/` in this Malcolm fork. No `_hub/` touches, no sibling AIGENTIC project edits, no shared infrastructure changes. Documentation changes are local to `docs/ai-integration/`. |

## Sizing-heuristic verdict

**Standard proposal.** 3d–2w bucket. Full SOP applies. No phase shortcuts. Phase 0 (Aigentic workflow pattern) optional; will revisit in Phase 5 based on whether the implementation naturally splits into worktrees.

## Stability check

**Stable.** Four scope questions are answered with explicit user input (2026-05-13). The prior-rejection question (would normally be a stability risk) is settled: the user has chosen to **override the coworker's prior rejection with new evidence** rather than re-test as a Phase 2 gate. This makes the proposal scope stable, but introduces a specific risk that must be surfaced in Phase 4 / Phase 5 Risks:

> **R-overide**: The original rejection rationale (`onboarding-05-08-2026.md:30, 54`:
> "phi4 doesn't speak Ollama tool-calling, llama3.1:8b can't chain reliably")
> may still hold against newer LangGraph + Ollama + structured-output combinations.
> Mitigation: the migration must include a model-routing fallback such that any
> Ollama small-model path that fails LangGraph-style tool-calling is automatically
> routed to a provider that handles structured tool-calling robustly
> (Anthropic / OpenAI via `any-llm`). The current 14-query benchmark
> (`tests/benchmark_models.py`) should be re-run post-migration as an acceptance
> gate but not as a pre-proposal gate.

## Deployment-dependencies enumeration

Distinct from Risks — these are systems that must be reachable to *complete* (not just plan) any phase.

| System | Needed for | Notes |
|---|---|---|
| `ollama` container | Phase 5 spike + Phase 8 acceptance benchmarking | Already shipped in `docker-compose.yml:1477-1504`; not a new dep |
| Anthropic API endpoint (`api.anthropic.com`) | Phase 5 spike + benchmarking | Existing `any-llm` provider path; egress dependency for non-airgapped dev |
| Python package index (`pypi.org`) | Phase 5 (install `langgraph`, `langchain`, `langchain-mcp-adapters`) | Override pip-installs at container start (`docker-compose.override.yml:5-19`); will extend with new deps |
| Malcolm API container (`/mapi/`) | Phase 5 integration testing | Internal to compose stack |
| Arkime + OpenSearch + NetBox endpoints | Phase 5 integration testing | Direct HTTP from `agent/tools.py`; same as today |
| `gitlab.skynet` (or wherever this fork pushes) | Phase 8 stability handoff (if branches push to remote) | TBD — fork's remote not yet inventoried; flag for Phase 2 |

**No identified deployment dependencies on `_hub/`, sibling project repos, or shared cluster infrastructure** (consistent with the "fork-local only" blast-radius answer above).

## Exit criteria — Phase 1

- [x] Scope statement written and stable
- [x] Outcome (a) standalone proposal selected
- [x] Deployment dependencies enumerated
- [x] User input recorded for all four scope questions

→ Proceed to Phase 2 (Prior-Art Search — mandatory gate).
