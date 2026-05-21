---
title: Milestone Index — prop-langgraph-0513-langgraph-migration
type: note
permalink: prop-langgraph-0513/planning/milestone-index
sop-version: 1.3
initiative: prop-langgraph-0513-langgraph-migration
proposal: docs/ai-integration/proposals/langgraph-migration-05-13-2026.md
last-updated: 2026-05-20
---

# Milestone Index — LangGraph Migration (prop-langgraph-0513)

Master status dashboard for the LangGraph migration initiative. Sourced from the stable proposal at `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md` (12.5d aggregate effort across P1–P8).

## Status lifecycle

`not-started` → `in-progress` → `cycles-defined` → `reviews-complete` → `ready` (or `ready-with-override`)

## Milestones

| ID | Name | Goal | Dependencies | Status | Folder |
|----|------|------|--------------|--------|--------|
| M1 | graph-substrate | Foundation deps & ADR-007 landed; `AgentState`, `OpenSearchSaver`, and graph topology run end-to-end against a mock model and emit OTel spans. (P1-P2, ~3.5d) | — | ready | [M1-graph-substrate/](M1-graph-substrate/) |
| M2 | tools-safety-workflow | Direct + MCP tools wired through `AuditedTool` and pagination middleware; `SafetyGate`, destructive-tool HITL, and R-override fallback routing operational; workflow runtime executor passes all 5 shipped workflows end-to-end. (P3-P5, ~5.5d) | M1 | not-started | [M2-tools-safety-workflow/](M2-tools-safety-workflow/) |
| M3 | cutover-and-acceptance | Flask `/mapi/ai/v1/*` and MCP `ask`/`workflow` driven by the new graph; hand-rolled loop deleted; 14-query benchmark ≥ baseline; doc supersession patches applied. (P6-P8, ~3.5d) | M2 | not-started | [M3-cutover-and-acceptance/](M3-cutover-and-acceptance/) |

**Total**: 12.5d aggregate effort across 3 milestones (matches proposal Implementation Summary).

## Concurrency

Maximum concurrent in-progress milestones: **1** (solo execution on the `langchain-poc` branch; sequential cutover per the proposal's Architecture section).

## Cross-milestone dependencies (summary)

| From | To | Reason |
|---|---|---|
| M1 | M2 | M2's tool wiring (`@tool` decorators, `AuditedTool` factory, MCP client) requires the `AgentState` schema and graph topology landed in M1. The graph's `tool_executor` node cannot bind tools until P2.3 ships. |
| M1 | M2 | M2's safety gate as graph nodes (P4.1) requires the M1 graph compile path. |
| M1 | M2 | M2's workflow executor (P5.1) drives the `workflow_step_planner` node which is defined in M1. |
| M2 | M3 | M3's caller migration (P6.1, P6.2) drives the *fully wired* graph — Flask and MCP need every node (router, safety_gate, tool_selector, tool_executor, workflow_step_planner, etc.) to be functional and pointed at audited+gated tools. |
| M2 | M3 | M3's benchmark acceptance (P7.1) measures end-to-end routing accuracy through the M2 stack. |

## Phase → milestone mapping

| Phase | Effort | Milestone |
|---|---|---|
| P1 (Foundation & dependencies) | ~1.5d | M1 |
| P2 (State, graph, OpenSearchSaver) | ~2d | M1 |
| P3 (Tools — direct + MCP coexistence) | ~2.5d | M2 |
| P4 (Safety, audit, HITL) | ~2d | M2 |
| P5 (Workflow runtime executor) | ~1d | M2 |
| P6 (Caller migration — Flask + MCP) | ~1.5d | M3 |
| P7 (Acceptance — benchmarks & integration) | ~1.5d | M3 |
| P8 (Documentation & supersession) | ~0.5d | M3 |

## Decision history

- **2026-05-20** — milestone count and split resolved via [OQ-001](open-questions/resolved/OQ-001-milestone-split.md) (3-milestone Option A). Inherited from proposal OQ-R1.
