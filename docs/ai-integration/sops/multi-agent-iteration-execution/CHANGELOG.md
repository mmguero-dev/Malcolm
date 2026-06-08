---
title: Multi-Agent Iteration Execution SOP — Changelog
type: note
permalink: meta/procedures/multi-agent-iteration-execution/changelog
tags:
- standard-procedure
- sop
- changelog
- execution
- multi-agent
---

# Changelog — Multi-Agent Iteration Execution SOP

All notable changes to the SOP package are documented here. The SOP package version applies to all artifacts in `docs/ai-integration/sops/multi-agent-iteration-execution/` (Standard Procedure, Quick Reference, this changelog, all agent templates).

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and uses [Semantic Versioning](https://semver.org/) at the package level.

## How to read versions in iteration artifacts

Iterations executed against a specific SOP version record their compliance in the iteration file's execution-outcome bullets (typically as a one-line note in the first bullet, e.g. `Executed under multi-agent-iteration-execution SOP v1.0`). Future SOP versions do not retroactively bind completed iterations — the iteration's contract is with the SOP version it was executed against.

---

## [1.0] — 2026-06-05

### Added

- Initial SOP authored from the `prop-langgraph-0513-langgraph-migration/M1-graph-substrate/iteration-1-foundation-and-state.md` execution session.
- 5-phase process: Pre-flight → Round-based fan-out → Deferred verification → Recap & handoff → Fast-forward & cleanup.
- Three-worktree-layer convention: operator worktree, integration worktree, per-issue worktrees.
- Round-based fan-out pattern keyed off the `Blocked by` graph in the iteration file.
- Subagent contract: self-contained prompt with worktree etiquette, verbatim issue spec, pre-resolved decisions, binding-context paths, structured report-back format.
- Inline planning-doc updates: every merged issue gets an Execution outcome bullet appended to its iteration-file entry.
- Verification handoff: operator runs deferred checks (Docker, integration tests) in Phase 3 and updates the completion checklist.
- Recap format for Phase 4 handoff to user.
- `agents/subagent-prompt-template.md` — full prompt skeleton for spawning per-issue subagents.

### Notes

- This is the first **project-originated SOP** in `docs/ai-integration/sops/`. The vendored AIGENTIC SOPs (research-and-proposal-authoring, hierarchical-initiative-planning, case-study-capture) remain read-only copies sourced from upstream. See `docs/ai-integration/sops/README.md` for the distinction and the contribution-back path.
- The procedures are direct codifications of what worked in the M1-I1 execution session. Specifically validated patterns:
  - Two parallel rounds (M1-I1-01∥03, then M1-I1-02∥04) followed by three serial rounds (M1-I1-05 → 06 → 07) cleanly handled the iteration's mixed dependency graph.
  - Pre-resolving the `langchain_ollama` vs `ollama` naming divergence in the subagent prompt under "Resolved-for-you decisions" prevented a new OQ raise mid-execution.
  - Recording the `langchain-mcp-adapters` pin deviation (`>=0.2.0,<0.2.2`) inline as an Execution outcome bullet, while flagging it as a supersession-patch candidate in the recap, kept the planning tree honest without re-opening the proposal.
  - Per-issue feature branches preserved through fast-forward, then `-d` deleted in Phase 5, gave a clean audit trail without leaving long-lived branches.
- The case study for the M1-I1 execution is captured in-place in the iteration file's execution-outcome bullets and the milestone-index decision history. A formal `case-studies/` entry was not authored at v1.0; future iterations may add one if patterns evolve.
