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

## [1.1] — 2026-06-10

### Added

Five execution-time conventions folded back from `prop-langgraph-0513-langgraph-migration` M1-I2 + M2-I1 + M2-I2 execution memory. Each had proven generic enough across multiple iterations to warrant promotion from per-project feedback into the canonical SOP. Sources for each are the per-project memories `feedback-multi-agent-execution` and `feedback-python-env-conventions` (Malcolm fork, rcooley) — the project-specific implementation details (e.g., the exact langchain-* pin set, the Malcolm `conftest` stub-the-project trick, the curlrc credential pattern) remain in those memories; only the cross-cutting principles were promoted.

- **Standard Procedure** §"Subagent contract" — added items #8 (runtime-environment pinning) and #9 (commit hygiene) to the numbered list of what the subagent prompt must include. Items #10 and #11 are the previously-existing commit-message and report-back-format items, renumbered.
- **Standard Procedure** §"Phase 1" step 7 — added a "Pre-flight: operator-environment prep commits" sub-section instructing operators to land docker-compose / lock-file / generated-config changes as separate `infra:` (or `chore:`) commits on the base branch BEFORE creating the integration worktree, so issue commits stay focused on feature work.
- **Standard Procedure** §"Phase 1" step 9 — extended the pre-resolve guidance with a sub-step about verifying `:L<start>-L<end>` citations against the named files before pasting them into subagent prompts. Drift between planning and execution is common; stale ranges send subagents to wrong code.
- **Standard Procedure** §"Failure modes during a round" — added an entry for the "operator-side cross-cutting fix surfaced mid-execution" pattern: fix and verify operator-side, record as a supersession patch in the proposal's audit trail, continue execution. Do NOT retroactively edit prior subagent prompts — the supersession-patch record is the durable audit surface.
- **Standard Procedure** §"Common pitfalls" — added four rows mirroring the above: stray verification scripts blocking worktree teardown, host-vs-production env drift causing false positives, operator-env edits muddying feature commits, stale line-range citations.
- **Subagent Prompt Template** — added a new optional `## Runtime environment (when applicable)` section to the template body, after `## Scope discipline` and before `## Verification`. The section names the production dependency pin set the subagent must resolve against and explicitly warns that the host environment is not a reliable proxy for production.
- **Subagent Prompt Template** — extended `## Commit` with a pre-staging `git status` cleanliness check + instruction to delete stray verification scripts (`_smoke_test.py`, ad-hoc debug files) before staging.
- **Subagent Prompt Template** §"Common prompt anti-patterns to avoid" — added three rows mirroring the SP additions (stray scripts, host-env verification, stale line-range citations).
- **Quick Reference** — added the Runtime-environment skeleton line to the subagent prompt skeleton; extended the Commit skeleton line with the cleanliness check; added four rows to the Common-pitfalls table.

### Changed

- All four artifact `version:` frontmatter fields bumped from `"1.0"` to `"1.1"`.
- Standard Procedure footer `Current version:` line updated to `**1.1** (2026-06-10; promotable conventions from M1-I2 + M2-I1 + M2-I2 execution-time learnings folded back into the SOP — see CHANGELOG entry).`

### Notes

- Promotion criteria applied: a convention promoted to v1.1 had to be (a) observed working across ≥2 independent executions, (b) applicable beyond the originating project, and (c) not already covered by v1.0 verbatim. Conventions that were genuinely project-specific (curlrc password handoff for Malcolm, the langchain-1.x ecosystem pin enumeration, the LangGraph `Command(update=...)` xor `raise` contract, the Malcolm `conftest` eager-import workaround, OTLP HTTP-vs-gRPC detection) were left in the per-project memory deliberately.
- v1.1 is **additive**: any iteration that began execution under v1.0 can complete under v1.0 without retroactive compliance. New iterations starting after 2026-06-10 default to v1.1.
- Re-vendor is pending. The malcolm fork's `docs/ai-integration/sops/multi-agent-iteration-execution/` copy remains at v1.0 until the next re-bundle from this hub source.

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
- Registered in [[ai-brain/meta/architecture/planning-and-execution-ecosystem]] as the execution-time companion to `hierarchical-initiative-planning`.

### Notes

- This is the first execution-time SOP in the hub collection. Prior SOPs in `meta/procedures/` are planning-, capture-, or synthesis-oriented (`hierarchical-initiative-planning`, `research-and-proposal-authoring`, `case-study-capture`, `weekly-regroup-synthesis`, etc.).
- The procedures are direct codifications of what worked in the M1-I1 execution session. Specifically validated patterns:
  - Two parallel rounds (M1-I1-01∥03, then M1-I1-02∥04) followed by three serial rounds (M1-I1-05 → 06 → 07) cleanly handled the iteration's mixed dependency graph.
  - Pre-resolving the `langchain_ollama` vs `ollama` naming divergence in the subagent prompt under "Resolved-for-you decisions" prevented a new OQ raise mid-execution.
  - Recording the `langchain-mcp-adapters` pin deviation (`>=0.2.0,<0.2.2`) inline as an Execution outcome bullet, while flagging it as a supersession-patch candidate in the recap, kept the planning tree honest without re-opening the proposal.
  - Per-issue feature branches preserved through fast-forward, then `-d` deleted in Phase 5, gave a clean audit trail without leaving long-lived branches.
- The case study for the M1-I1 execution is captured in-place in the iteration file's execution-outcome bullets and the milestone-index decision history. A formal `case-studies/` entry was not authored at v1.0; future iterations may add one if patterns evolve.
