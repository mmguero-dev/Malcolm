---
title: Labels — prop-langgraph-0513-langgraph-migration
type: note
permalink: prop-langgraph-0513/planning/labels
sop-version: 1.3
initiative: prop-langgraph-0513-langgraph-migration
---

# Effective Label Set

The effective label set is the SOP's **minimal generic set** plus a small project-specific extension for the LangGraph/AI subsystem area. Phase 1 label scan (see `tracker-config.md`) discovered no SMART-specific labels on the GitHub Enterprise fork.

## Generic (from SOP)

| Label | Meaning |
|---|---|
| `research` | Investigation or decision-making needed |
| `documentation` | Documentation updates |
| `testing` | Tests, validation, benchmarking |
| `security` | Security-related |
| `configuration` | Configuration files, env, secrets |
| `infrastructure` | Deployment / ops |
| `integration` | Connecting two systems |
| `blocked` | Cannot proceed; external dependency |
| `open-question` | Tracks an OQ (applied during export) |

## Initiative-specific extensions

These are added to map naturally onto the LangGraph migration's structural seams. Reviewers may use them in issue Labels fields.

| Label | Meaning |
|---|---|
| `langgraph` | Touches the LangGraph `StateGraph` / nodes / reducers |
| `mcp` | Touches the MCP transport layer or `MultiServerMCPClient` integration |
| `flask-api` | Touches `/mapi/ai/v1/*` Flask routes |
| `audit` | Audit-trail wiring (`AuditedTool`, OpenSearch projection, etc.) |
| `hitl` | Human-in-the-loop interrupt / `Command(resume=…)` flows |
| `checkpointer` | OpenSearch checkpointer / persistence layer |
| `model-routing` | Provider router / fallback chain / R-override defensive routing |
| `benchmark` | 14-query benchmark run or acceptance gate |
| `supersession` | Doc supersession patches (P8.1) or proposal-level superseded content |
| `breaking-change` | Removes or renames a public API the analyst widget or MCP callers depend on |

## Notes

- **Tracker is `plan-tree-only`** at planning time (see `tracker-config.md`); labels live in markdown only. They become tracker labels if Phase 8 export is later activated.
- The label set is **extend-as-needed**: new labels added during planning must be documented here with their meaning.
