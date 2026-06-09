---
title: Multi-Agent Iteration Execution SOP — Changelog
type: note
permalink: ai-brain/meta/procedures/multi-agent-iteration-execution/changelog
tags:
- standard-procedure
- sop
- changelog
- execution
- multi-agent
---

# Changelog — Multi-Agent Iteration Execution SOP

All notable changes to the SOP package are documented here. The SOP package version applies to all artifacts in `_hub/ai-brain/meta/procedures/multi-agent-iteration-execution/` (Standard Procedure, Quick Reference, this changelog, all agent templates).

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and uses [Semantic Versioning](https://semver.org/) at the package level.

## How to read versions in iteration artifacts

Iterations executed against a specific SOP version record their compliance in the iteration file's execution-outcome bullets (typically as a one-line note in the first bullet, e.g. `Executed under multi-agent-iteration-execution SOP v1.0`). Future SOP versions do not retroactively bind completed iterations — the iteration's contract is with the SOP version it was executed against.

---

## [1.0] — 2026-06-05 (promoted to hub 2026-06-09)

### Added

- Initial SOP authored from the `prop-langgraph-0513-langgraph-migration/M1-graph-substrate/iteration-1-foundation-and-state.md` execution session in the malcolm fork (`github.inl.gov:SMART/malcolm`).
- 5-phase process: Pre-flight → Round-based fan-out → Deferred verification → Recap & handoff → Fast-forward & cleanup.
- Three-worktree-layer convention: operator worktree, integration worktree, per-issue worktrees.
- Round-based fan-out pattern keyed off the `Blocked by` graph in the iteration file.
- Subagent contract: self-contained prompt with worktree etiquette, verbatim issue spec, pre-resolved decisions, binding-context paths, structured report-back format.
- Inline planning-doc updates: every merged issue gets an Execution outcome bullet appended to its iteration-file entry.
- Verification handoff: operator runs deferred checks (Docker, integration tests) in Phase 3 and updates the completion checklist.
- Recap format for Phase 4 handoff to user.
- `agents/subagent-prompt-template.md` — full prompt skeleton for spawning per-issue subagents.

### Promoted

- 2026-06-09: promoted upstream from the malcolm-fork `docs/ai-integration/sops/` tree into the hub `ai-brain` SOP collection at `_hub/ai-brain/meta/procedures/multi-agent-iteration-execution/`. Cross-references in this version target hub permalinks (`ai-brain/meta/procedures/...`); minor framing adjustments in the Provenance section and Phase 1 step 4 generalize the project-specific phrasing for cross-project use. No procedural changes.
- Same-day re-vendored back into this fork at `docs/ai-integration/sops/multi-agent-iteration-execution/`. From 2026-06-09 onward this directory is a **read-only vendored copy** — edit the upstream hub source and re-bundle here. See `docs/ai-integration/sops/README.md` ("Vendored SOPs") for the policy.
- Registered in [[ai-brain/meta/architecture/planning-and-execution-ecosystem]] as the execution-time companion to `hierarchical-initiative-planning`.

### Notes

- This is the first execution-time SOP in the hub collection. Prior SOPs in `meta/procedures/` are planning-, capture-, or synthesis-oriented (`hierarchical-initiative-planning`, `research-and-proposal-authoring`, `case-study-capture`, `weekly-regroup-synthesis`, etc.).
- The procedures are direct codifications of what worked in the M1-I1 execution session. Specifically validated patterns:
  - Two parallel rounds (M1-I1-01∥03, then M1-I1-02∥04) followed by three serial rounds (M1-I1-05 → 06 → 07) cleanly handled the iteration's mixed dependency graph.
  - Pre-resolving the `langchain_ollama` vs `ollama` naming divergence in the subagent prompt under "Resolved-for-you decisions" prevented a new OQ raise mid-execution.
  - Recording the `langchain-mcp-adapters` pin deviation (`>=0.2.0,<0.2.2`) inline as an Execution outcome bullet, while flagging it as a supersession-patch candidate in the recap, kept the planning tree honest without re-opening the proposal.
  - Per-issue feature branches preserved through fast-forward, then `-d` deleted in Phase 5, gave a clean audit trail without leaving long-lived branches.
- The case study for the M1-I1 execution is captured in-place in the iteration file's execution-outcome bullets and the milestone-index decision history. A formal `case-studies/` entry was not authored at v1.0; future iterations may add one if patterns evolve.
