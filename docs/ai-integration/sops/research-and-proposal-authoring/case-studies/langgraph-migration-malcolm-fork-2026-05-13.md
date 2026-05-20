---
title: Case Study — LangGraph Migration Proposal (Malcolm fork, first SOP v1.2 execution)
type: case-study
case_prefix: LG
sop: research-and-proposal-authoring
sop_version: 1.2
date: 2026-05-13
proposal_slug: prop-langgraph-0513
proposal_path: docs/ai-integration/proposals/langgraph-migration-05-13-2026.md
verdict: success
triggers_fired: [4, 2-partial, 5]
tags:
- case-study
- first-version-execution
- two-competing-sops
- oq-resolution-pre-draft
---

# LG case study — LangGraph migration proposal (Malcolm fork, 2026-05-13)

## Overview

First end-to-end execution of SOP `research-and-proposal-authoring` v1.2 in the Malcolm fork. Produced `prop-langgraph-0513` (greenfield LangGraph rewrite of the AI agent loop). One session. Audit verdict `pass-with-concerns` (0 blockers, 2 concerns, 6 informational); concerns were path-precision issues both resolvable with mechanical edits. No re-audit required. Total time across the session: roughly 3 hours of execution including 4 parallel research-agent dispatches.

## Triggers fired (Phase 9 decision gate)

- **#4 — First execution against a new SOP version**: this is the inaugural use of v1.2 in this fork. The fork inherited the vendored SOP from the AIGENTIC hub on 2026-05-13 (commit `d5ccd984`); this proposal is the first to consume it.
- **#5 — Novel failure mode identified (LG-F1)**: the Phase 2 prior-art search surfaced a second, fork-local SOP (`new-idea-investigation` v0.1 draft) sitting in the case-studies folder of the vendored SOP. The vendored SOP doesn't anticipate "the project already has another SOP for this kind of work" as a Phase 2 finding type. Documented below.
- **#2 — Supersession modified a sibling SOP (partial)**: the proposal's Patch 6 deletes the fork-local `new-idea-investigation` v0.1 SOP entirely per OQ-8 resolution. This is supersession of a sibling *procedure*, not a sibling *proposal* — strict reading of trigger 2 might say no, but the spirit (modify a sibling SOP) fires.

## What worked

1. **Phase 2 mandatory gate caught the right thing.** The prior-art search surfaced PA-1 (two competing SOPs) immediately and blocked Phase 3 dispatch pending user input. Without the mandatory gate this would have been discovered at Phase 5 draft (which folder layout to use?) or Phase 7 (rewriting the proposals/README.md with no warning).
2. **Pre-draft OQ resolution kept the draft clean.** Phase 4 surfaced 8 Open Questions. Asking the user to resolve them between Phase 4 and Phase 5 (rather than carrying them as OQs into the proposal body) produced a proposal that committed cleanly — only 4 residual OQs in the final draft, all about implementation-time tradeoffs not architecture choices. The audit found zero boundary-claim drift, which is consistent with: the architecture was committed, not left ambiguous.
3. **Parallel research dispatch was load-bearing for risk calibration.** Slice R1 ("is the LangChain/Ollama rejection still valid?") returned a MEDIUM verdict that materially shaped the proposal's R-override risk and the `fallback_chain` model-card field. A single-slice or sequential research pass might have anchored too hard on either "ship it" or "don't ship it". Four parallel slices produced enough convergence/divergence signal to commit confidently.
4. **Path:line discipline survived the audit.** The auditor spot-checked 13 cited `path:line` references; all 13 resolved exactly. The proposal's `path:line` citations themselves are an audit-trail artifact that protects against drift.
5. **Audit caught real things at the right cost.** F1 (`requirements.txt` should be `api/requirements.txt`) and F2 (`process.env` should be `process.env.example`) are exactly the class of error a human reviewer would catch on a slow pass. The audit cost ~3.7 minutes (`duration_ms: 222882`) versus an estimated 15–30 minutes of human reviewer time.

## What didn't work / refinements identified

### LG-F1 — Phase 2 has no taxonomy for "competing SOP" findings

**Class**: SOP gap (Phase 2 prior-art coverage)
**Severity**: minor
**Evidence**: `prop-langgraph-0513/research-notes/01-prior-art-summary.md` §PA-1.

The vendored SOP's Phase 2 enumerates 8 scan steps (recent-merges, in-flight branches, sibling-proposal scan, tool/file enumeration, ADR scan, binding-standards scan, cross-project scan, basic-memory scan). None covers "is there another SOP in this repo that does what we're using this SOP to do?" In this fork, the answer was yes — and the resolution determined the proposal's folder layout, slug format, and gate model.

**Suggested SOP refinement (v1.3 candidate)**: add Phase 2 step 9, "competing-procedure scan": grep the repo for other procedures/SOPs/playbooks that overlap with the in-use SOP's domain. If any exist, raise a `partial overlap` finding and require user resolution before Phase 3 dispatch. The check is one `find docs -name '*.md' | xargs grep -l 'standard procedure\|SOP\|playbook'` pattern.

### LG-F2 — `path:line` in `Cross-cutting integration points` is hard to audit before files exist

**Class**: SOP / template gap
**Severity**: trivial (no failure occurred)
**Evidence**: proposal's Cross-cutting integration points table refers to `config/process.env.example` to "document the port". The audit caught that `process.env` (no `.example`) doesn't exist — but it could have been the other way (the proposal references a file the audit can't verify against because it doesn't exist yet).

**Suggested SOP refinement (v1.3 candidate)**: the audit prompt's category 2 should explicitly distinguish (a) files the proposal will modify (must exist today), (b) files the proposal will create (must NOT exist today), and (c) files the proposal will *reference* without creating (must exist today, OR the proposal must include them in (b)). The CCIP table tends to produce class (c) references that fall through the existing audit grid.

### LG-F3 — Phase 4 OQ → "ask the user" pattern is underspecified in the SOP

**Class**: SOP guidance gap
**Severity**: trivial (no failure occurred)
**Evidence**: Phase 4 surfaced 8 OQs; the SOP says "Open Questions" go in the proposal but doesn't explicitly say "resolve them with the user before Phase 5 draft if the resolutions would change the proposal's architecture." We did this here, but it was an ad-hoc choice. A future authoring session might leave the OQs in the draft and find them resurfacing in Phase 6 audit as boundary-claim ambiguity.

**Suggested SOP refinement (v1.3 candidate)**: Phase 4 quality bar should add: "for each OQ, decide whether the resolution materially affects Architecture, Phases, or Risks. If yes — surface to user before Phase 5. If no — carry into the proposal." The CCIP cross-cutting points are particularly sensitive to this.

## Failure modes for the taxonomy

| ID | Class | Description | Caught by |
|---|---|---|---|
| LG-F1 | SOP-gap | Phase 2 doesn't scan for competing SOPs in the project | the user choosing the vendored SOP at PA-1; the case study captures this as a SOP refinement candidate |
| LG-F2 | Audit-prompt-gap | Audit category 2 doesn't distinguish modify/create/reference for file paths | manually noticed during F2 review; no operational failure |
| LG-F3 | SOP-phase-4-gap | Phase 4 doesn't specify when to ask user vs carry OQ into draft | implicit during the session; documented for future runs |

None of these is a CC-F-class or F-class failure (proposal-quality failures). They are SOP-meta findings about coverage gaps that did not cause actual proposal defects in this run but could in a different run.

## Sample of cited evidence (for the dogfood next time)

Citations the proposal makes that the audit verified:
- `api/project/ai/agent/loop.py` = 419 LOC ✓
- `api/project/ai/agent/tools.py:52` = `self._verify_ssl = False` ✓
- `api/project/ai/audit.py:75` = `async def log_tool_call(...)` ✓
- `api/project/ai/mcp/malcolm_server.py:94, :404` = `@mcp.tool()` decorators on `ask` and `workflow` ✓
- `api/project/ai/mcp/run_servers.py:73` = `# Service MCPs (Arkime, OpenSearch, NetBox) are external — see docs/adr/007` ✓
- `docs/ai-integration/malcolm-ai-integration.md:510` = "LangChain/LangGraph rejected. Tested live …" ✓
- `docs/ai-integration/AI_BRANCH_OVERVIEW.md:296` = "No LangChain/LangGraph — Hand-rolled agent loop, simpler and controllable" ✓

## Cost-to-quality observations

| Phase | Time (est) | Output | Audit relevance |
|---|---|---|---|
| P1 | 5m | scope-statement.md (1 page) | Provided exit-criteria for all later phases |
| P2 | 15m (including reading the audit doc) | prior-art-summary.md (3 pages) | Caught PA-1 SOP-choice gate; saved Phase 5/7 churn |
| P3 | 6m wall-clock (4 agents parallel; longest agent ~1.5m) | 4 research reports | Calibrated R-override risk; informed every architecture commitment |
| P4 | 10m | synthesis-and-boundary.md (3 pages) | Surfaced 8 OQs for pre-draft resolution |
| P5 | 25m | proposal (~520 lines) | The proposal itself |
| P6 | 3.7m wall-clock | audit-report.md | Caught F1, F2 path-precision concerns |
| P7 | 5m | 4 edits + supersession-patches.md (~140 lines) | Closed audit findings; catalogued doc-supersessions |
| P8 | 5m | handoff-record.md | Formal stability declaration |
| P9 | 10m | this case study | Phase 9 trigger #4 fired |

**~85 minutes wall-clock + 9 agent minutes.** Mostly within the SOP's "Total time: 4–12 hours" range on the *low* end, suggesting that:
- Per-phase output sizes were modest relative to the SOP examples
- The fork-local context made Phase 2 cheap (no `_hub/`, no siblings, small ADR corpus)
- Pre-draft OQ resolution made Phase 5 a single sitting

A more contested proposal in a larger repo would consume materially more of the budget — this run is the *low-cost* end of the SOP's envelope, not the typical.

## Recommendations for next v1.3 candidate (if/when SOP majors)

1. Add Phase 2 step 9 (competing-procedure scan) — LG-F1.
2. Refine audit prompt category 2 to distinguish modify/create/reference paths — LG-F2.
3. Add Phase 4 quality bar: classify OQs as "needs-user-input-before-draft" vs "carry-into-draft" — LG-F3.
4. The CCIP table is high-value but its `path:line` citations are auditor-hostile (often reference files the proposal proposes to create or modify). Consider an explicit `expected_state: create|modify|reference` column.

These are minor refinements. The SOP v1.2 worked as designed for this run — no rework necessary.

## Cross-link

If/when a v1.3 of the SOP is authored, the CHANGELOG can reference this case study as the seed for the four refinements above. Filed at `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/langgraph-migration-malcolm-fork-2026-05-13.md`.
