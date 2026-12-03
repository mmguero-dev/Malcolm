---
title: Labels — prop-grounding-0709-grounding-telemetry-fitness
type: note
permalink: prop-grounding-0709/planning/labels
sop-version: 1.3
initiative: prop-grounding-0709-grounding-telemetry-fitness
---

# Effective Label Set

The SOP's **minimal generic set** plus a project-specific extension for the
grounding-RAG / telemetry / model-fitness subsystem area. The Phase-1 label scan
(see `tracker-config.md`) found no SMART-specific labels on the fork.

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

| Label | Meaning |
|---|---|
| `python` | Python code changes (rag.py, config, tools, tests, runners) |
| `grounding` | Tier-0/1/2 retrieval, `rag.py`, dashboard corpus, `@tool` surface |
| `opensearch` | Index mappings, k-NN/hybrid, ISM policy, Dashboards saved-objects |
| `eval` | Corpus-fitness eval, qrels scorer, matrix runner (consumes dspy P1) |
| `telemetry` | `malcolm_ai_telemetry-*` index, producer drain, telemetry dashboards |
| `model-fitness` | Model × quant × hardware matrix, quant metadata, benchmarking |
| `llm` | Embedder choice, Ollama, model-card schema |
| `corpus-contract` | Vendored, in-tree, pinned `llm-doc` corpus contract + refresh/reconciliation (source pinned at `mmguero-dev/Malcolm@llm-doc`; `cisagov#964` is the eventual upstream) |

## Notes

- **Tracker is `plan-tree-only`** (see `tracker-config.md`); labels live in markdown
  only until/unless Phase 8 export is activated.
- Extend-as-needed: new labels added during planning must be documented here.
