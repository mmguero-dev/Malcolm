---
id: OQ-002
title: Should langchain-openai ship in requirements.txt despite no OpenAI model cards existing today?
status: resolved
raised-by: proposal/OQ-R3
raised-date: 2026-05-13
raised-during: research-and-proposal-authoring Phase 7 (residual OQ carried forward)
inherited-from: proposal-OQ-R3
owner: rcooley
decider: rcooley
blocks-issues: [M1-I1-01]
blocks-milestones: []
tags: [dependencies, byoapi, model-routing]
resolved-date: 2026-05-20
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-002: Should langchain-openai ship in requirements.txt despite no OpenAI model cards existing today?

## Context

The proposal carried this forward as OQ-R3 (`docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L588`). No OpenAI-provider model cards currently exist in `api/project/ai/config/models/` (only Ollama-family and Anthropic-family cards). The question is whether to install `langchain-openai` defensively now — anticipating a common BYOAPI request — or wait until a card actually needs it.

The proposal's leaning was *yes (cheap, common BYOAPI request)*.

This blocks M1-I1-01 (the dep-adds issue) because the answer determines whether `langchain-openai` is in the package list.

## Options Considered

- **Option A: Ship langchain-openai now.**
  - Pros: trivial install footprint (~3MB wheel); enables BYOAPI users to drop in an OpenAI-compatible card with no rebuild; matches LangChain's first-party provider ergonomics already used for Anthropic and Ollama; supports any OpenAI-API-compatible endpoint (vLLM, llama.cpp server, LiteLLM, etc.) which has broad SMART research relevance.
  - Cons: imports something nobody calls today; adds a small dep-tree surface; could rot if not exercised.
- **Option B: Defer until needed.**
  - Pros: minimum dep footprint; lazy-load principle.
  - Cons: adding a card later would require a container rebuild; pushes the dep choice into an operator's path rather than a developer's.

## Investigation Log

- 2026-05-13 (proposal author): raised as OQ-R3 with leaning "yes".
- 2026-05-20 (M1-I1-01 issue definition, rcooley): the BYOAPI use case for OpenAI-compatible endpoints (especially LiteLLM proxy and local OpenAI-compatible servers like vLLM) is genuinely common in SMART research contexts. The 3MB wheel cost is negligible. Decided to ship.

## Resolution

**Decision:** Option A — ship `langchain-openai` in `requirements.txt`.

**Rationale:** The BYOAPI / OpenAI-compatible-endpoint use case is real for SMART research workflows. Install footprint is trivial. Shipping now lets operators drop in an OpenAI-compatible card without a container rebuild.

**Decided by:** rcooley
**Date:** 2026-05-20
**Impact on issues:** M1-I1-01 includes `langchain-openai` in the dep list.

## Deferral

Not applicable.
