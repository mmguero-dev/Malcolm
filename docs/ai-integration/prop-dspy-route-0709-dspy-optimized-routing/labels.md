---
title: Labels — prop-dspy-route-0709-dspy-optimized-routing
type: note
permalink: prop-dspy-route-0709/planning/labels
sop-version: 1.3
initiative: prop-dspy-route-0709-dspy-optimized-routing
---

# Effective Label Set

The effective label set is the SOP's **minimal generic set** plus a small project-specific extension for the DSPy / eval-harness / routing subsystem area. The Phase 1 label scan (see `tracker-config.md`) discovered no SMART-specific labels on the GitHub Enterprise fork.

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

These map naturally onto the DSPy-optimized-routing structural seams. Reviewers may use them in issue Labels fields.

| Label | Meaning |
|---|---|
| `python` | Python code changes (config, factory, agent, tests) |
| `dspy` | Touches DSPy — Signatures, optimizers (MIPROv2 / GEPA), `route_metric`, offline optimize lane |
| `eval-harness` | Versioned corpus, scoring (`route_score`/`param_score`), CI floor gate, adversarial suite |
| `routing` | Tool-selection / `safety_single` / `safety_two_step` / confidence-abstention decision quality |
| `llm` | Model-card schema, sampling controls, `build_chat_model`, provider portability |
| `supply-chain` | LiteLLM supply-chain hardening — dev-only group, hash-pinning, runtime-purity invariant |

## Notes

- **Tracker is `plan-tree-only`** at planning time (see `tracker-config.md`); labels live in markdown only. They become tracker labels if Phase 8 export is later activated.
- The label set is **extend-as-needed**: new labels added during planning must be documented here with their meaning.
