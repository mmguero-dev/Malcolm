---
title: Open Questions Index — prop-langgraph-0513-langgraph-migration
type: note
permalink: prop-langgraph-0513/planning/open-questions/index
sop-version: 1.3
last-regenerated: 2026-05-20
---

# Open Questions Index

**Last regenerated:** 2026-05-21 (post-OQ-003 spike resolution)

This file is **auto-generated** from the individual `OQ-NNN-<slug>.md` files in this folder and its `resolved/` and `deferred/` subfolders. **Do not hand-edit.** Regenerate at the end of each planning session and before tracker export (Phase 8).

## Active

| ID | Title | Status | Owner | Blocks |
|----|-------|--------|-------|--------|
| _none_ | | | | |

## Resolved

| ID | Title | Resolved | Resolution |
|----|-------|----------|------------|
| [OQ-001](resolved/OQ-001-milestone-split.md) | How should the 8 proposal phases (P1-P8) be grouped into milestones? | 2026-05-20 | 3-milestone split (M1 substrate / M2 tools-safety-workflow / M3 cutover-and-acceptance) |
| [OQ-002](resolved/OQ-002-langchain-openai-inclusion.md) | Should langchain-openai ship in requirements.txt despite no OpenAI model cards existing today? | 2026-05-20 | Yes — ship now (3MB wheel; BYOAPI common request) |
| [OQ-003](resolved/OQ-003-opensearch-otlp-receiver.md) | Does the OpenSearch version in this compose stack ship an OTLP receiver, or do we need a `_bulk` fallback path? | 2026-05-21 | Option B — `_bulk` direct-write path (no OTLP receiver in Malcolm stack; out of scope to add one) |

## Deferred

| ID | Title | Deferred | Rationale |
|----|-------|----------|-----------|
| _none yet_ | | | |

## Carried over from the proposal (not yet promoted)

These were raised in the proposal's Phase 7 as residual OQs. They are inherited by this planning SOP and will be promoted to active OQ-NNN files only when an iteration planning step depends on them.

| Proposal ID | Title | Promotion status | Promoted as |
|---|---|---|---|
| OQ-R1 | M1/M2 split — default or capacity-constrained? | promoted (resolved) | [OQ-001](resolved/OQ-001-milestone-split.md) |
| OQ-R2 | Gemma 4 vs Llama 3.1 8B trade-off — relevant at P7 benchmark | not yet promoted | _M3 Phase 4 will raise when sizing P7 issues_ |
| OQ-R3 | langchain-openai inclusion in requirements.txt | promoted (resolved) | [OQ-002](resolved/OQ-002-langchain-openai-inclusion.md) |
| OQ-R4 | Investigation IR markdown export retention | not yet promoted | _M2 Phase 4 will raise when sizing P5 issues_ |
