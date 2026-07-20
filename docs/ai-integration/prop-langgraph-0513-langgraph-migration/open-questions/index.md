---
title: Open Questions Index — prop-langgraph-0513-langgraph-migration
type: note
permalink: prop-langgraph-0513/planning/open-questions/index
sop-version: 1.3
last-regenerated: 2026-05-20
---

# Open Questions Index

**Last regenerated:** 2026-07-20 (hand-amended to register **OQ-007**, raised post-execution during the
2026-07-20 trust-boundary review of `3f5e508b`, and **OQ-008**, raised the same day during the
demo-observability dashboard wiring of `f40be135`; the 2026-05-26 content is otherwise unchanged —
OQ-004 and OQ-005 resolved via read-only spikes)

This file is **auto-generated** from the individual `OQ-NNN-<slug>.md` files in this folder and its `resolved/` and `deferred/` subfolders. **Do not hand-edit.** Regenerate at the end of each planning session and before tracker export (Phase 8).

## Active

| ID | Title | Status | Owner | Blocks |
|----|-------|--------|-------|--------|
| [OQ-007](OQ-007-arkime-identity-header-trust-boundary.md) | **Arkime identity-header trust boundary — static service identity, or propagate the requesting user?** Raised 2026-07-20. `arkime/etc/config.ini:69` sets `userNameHeader=x-forwarded-user`, so Arkime trusts an identity **header unconditionally** — the value asserts an identity rather than proving one. The agent bypasses nginx and sends it itself (`connections.py:89-92`, five callsites in `tools.py`), so the service identity can act as **any** Arkime user and Arkime-side forensics cannot attribute agent actions to a human. Same trusted-network model nginx already relies on, but **newly reachable**: before M4 (2026-07-20) tool dispatch was broken and nothing had ever called Arkime. Dev-stack default is a human's account (`docker-compose.override.yml:42`). The long-term fix — propagate the requesting user through the graph to the tool layer — is **NOT DONE** (≈2.5–4d estimate, unreviewed). | open | rcooley (decider) | none (**blocks nothing**; depends on M4, which is executed) |
| [OQ-008](OQ-008-telemetry-introspection-dashboard-empty.md) | **The "Agent Introspection" telemetry dashboard is structurally empty — no normal-operation path writes a `tier_hit` row to `malcolm_ai_telemetry-*`.** Raised 2026-07-20 during the demo-observability wiring of `f40be135`; measured live: `_count` with `exists: tier_hit` = **0**. Structural, not warm-up — a confluence of three existing decisions: (1) the grounding tools (the only `tier_hit` producers, `tools.py:707-743`) are **not in the `/ask` routing vocabulary** (`graph.py:282-293`, `catalog.py:56-64`), so `/ask` never dispatches one; (2) the only path that executes selected tools, `/confirm` after a HITL approve, is **deliberately not drained** (`routes.py:1378-1384`) because the append-only `audit_trail` reducer (`state.py:205-217,302-303`) would re-emit pre-pause rows as duplicates. `tier_hit` **is** live and lands in the `/confirm` audit trail (M4 case (e)) — it just never reaches the fact table the dashboard reads. This is the observability half of the already-recorded `/confirm`-not-drained follow-up. Four options recorded (A drain-`/confirm`-with-dedup, B post-resume delta drain, C put grounding in `/ask` vocab [behavior-changing], D read from the audit index) — **not decided**; magnitude/priority UNDECIDED. | open | rcooley (decider) | none (**blocks nothing**; observability-only, bounded) |

## Resolved

| ID | Title | Resolved | Resolution |
|----|-------|----------|------------|
| [OQ-001](resolved/OQ-001-milestone-split.md) | How should the 8 proposal phases (P1-P8) be grouped into milestones? | 2026-05-20 | 3-milestone split (M1 substrate / M2 tools-safety-workflow / M3 cutover-and-acceptance) |
| [OQ-002](resolved/OQ-002-langchain-openai-inclusion.md) | Should langchain-openai ship in requirements.txt despite no OpenAI model cards existing today? | 2026-05-20 | Yes — ship now (3MB wheel; BYOAPI common request) |
| [OQ-003](resolved/OQ-003-opensearch-otlp-receiver.md) | Does the OpenSearch version in this compose stack ship an OTLP receiver, or do we need a `_bulk` fallback path? | 2026-05-21 | Option B — `_bulk` direct-write path (no OTLP receiver in Malcolm stack; out of scope to add one) |
| [OQ-006](resolved/OQ-006-investigation-ir-markdown-retention.md) | Should `MALCOLM_INVESTIGATIONS_DIR` keep the markdown drop after `state.investigation` becomes the canonical store? | 2026-05-21 | Option A — keep the markdown export as a projection from `state.investigation` (proposal P5.2 binding text) |
| [OQ-004](resolved/OQ-004-arkime-hunt-create-tool-shape.md) | Does `arkime:hunt_create` exist as a real tool on the Arkime MCP server today, and if so what is its parameter schema? | 2026-05-26 | Option A — tool exists in `agent/tools.py:L129-L140`; M2-I2-02 is manifest-only |
| [OQ-005](resolved/OQ-005-prev-field-substitution-source.md) | Should the workflow_executor's `{prev.field}` substitution resolve against the legacy `state.extracted` or the new `state.investigation`? | 2026-05-26 | Option C — path-rewriting table in `workflow_executor.py`; YAMLs unchanged |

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
| OQ-R4 | Investigation IR markdown export retention | promoted (resolved) | [OQ-006](resolved/OQ-006-investigation-ir-markdown-retention.md) |
