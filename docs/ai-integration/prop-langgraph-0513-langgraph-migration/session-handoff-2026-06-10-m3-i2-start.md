---
title: "Session Handoff: M3-I1 done, M3-I2 ready to start"
type: note
permalink: prop-langgraph-0513/planning/session-handoff-2026-06-10-m3-i2-start
date: 2026-06-10
author: rcooley + Claude Opus 4.7
purpose: hand off the prop-langgraph-0513 initiative from the M3-I1-execution session to a fresh M3-I2-execution session
---

# Session Handoff — 2026-06-10

## TL;DR

**M3-I1 (caller-migration) is fully executed.** All 7 issues across 4 rounds landed on integration branch `prop-langgraph-0513/M3-I1` at HEAD `4bed1ed8`. Acceptance gate `tests/test_routes.py` GREEN at 286 passed / 2 skipped. **Integration branch is NOT yet fast-forwarded into `langchain-poc`** — Phase 5 deferred to the next session per user pause. **M3-I2 (acceptance-and-docs) is `ready` per the 2026-06-10T00:30 milestone review — start execution in a fresh session.**

This file is a self-contained brief for the next session. Read top-to-bottom; no prior session context required.

---

## Where things stand

### What's done

- **M3-I1 milestone-fragment executed**. 7 issues across 4 rounds, all merged on integration branch (per-issue `--no-ff` then integration holds; integration NOT yet fast-forwarded into `langchain-poc`):
  - R1: M3-I1-01 (`dd36f00c`) — real `_tool_executor` body driving `build_all_tools()`; closes the M2-I2-03 `pending_confirmation` follow-up.
  - R2 four-way fan-out: M3-I1-02 (`3d90f9e6`, workflow_advance + per-step model override) ∥ M3-I1-03 (`b9800f29`, Flask `/ask`+`/workflow` + `tests/_route_contracts.py` deliverable) ∥ M3-I1-04 (`24c9a550`, Flask `/execute`+`/status` AI_ENABLED + docstring) ∥ M3-I1-05 (`eb44ac28`, MCP `ask`+`workflow` + `_get_mcp_graph()` singleton). Routes.py three-way overlap auto-merged without manual conflict.
  - R2 post-merge cleanup (`ed76825d`): 4 cross-cutting `.stub` audit-name references the fan-out couldn't catch (M3-I1-01 + M3-I1-02 rename fallout).
  - R3: M3-I1-06 solo (`66cb2030`) — atomic 4-target deletion (`agent/loop.py` + legacy `agent/models.py` + `llm/safety.py` + `ToolRegistry` shim, ~830 LOC). `ToolSelection`/`ToolParams`/`ToolRoute` migrated to new `agent/selections.py`. Dead `_llm`/`_safety`/`_tool_registry` globals scrubbed from `mcp/malcolm_server.py`. Grep audit returned ZERO production hits.
  - R3 follow-up (`36c8ce10`): subagent-deletion correction — restored `tests/benchmark_models.py` with `TODO(M3-I2-01)` header (it's the M3-I2-01 binding reference, has a dangling SafetyGate import until M3-I2-01 rewrites).
  - R4: M3-I1-07 solo (`0ad0f550`) — `tests/test_routes.py` with 13 golden-path contract tests across groups (a)-(e); group (f) /confirm re-verified by sibling `test_confirm_endpoint.py` in the same pytest invocation. 3 R2 smoke files deleted per their delete-me-during-M3-I1-07 markers.

- **Acceptance gate (M3-I1-07) GREEN**: **286 passed / 2 skipped** on the integration branch. `test_confirm_409_on_double_resolve` was already at strict `== 409` post-M3-I1-01 — no tightening needed.

- **8 of 9 iteration completion criteria checked**. The single unchecked criterion (manual live-stack smoke) is **explicitly deferred to Phase 3** per the iteration spec — requires API container rebuild against the M3 code surface; unit-level proof at 286/2 is the primary gate.

- **Supersession patches catalogued**. No new patches required by M3-I1 — all behavior changes were spec-anticipated. Three "ratified deviations / supersession-patch candidates" surfaced during execution (see [milestone-index decision-history entry 2026-06-10T11:30](milestone-index.md) items i-x for the full list).

### What's NOT yet done

- **Phase 5 fast-forward** of `prop-langgraph-0513/M3-I1` into `langchain-poc`. Mirror M2 precedent: operator-side review of the integration diff, then `--ff-only` from `langchain-poc`. **Recommend doing this BEFORE M3-I2 starts** so M3-I2 work branches off `langchain-poc` cleanly (M3-I2 subagents will reference HEAD `langchain-poc` for the M3-I2 integration branch creation).

- **Phase 3 deferred verification** of M3-I1 (API container rebuild + live HITL smoke against the post-M3-I1 code surface). M2's Phase 3 surfaced 3 real defects the MemorySaver-based test suite couldn't catch (Patches 12-14). **Recommended:** run Phase 3 sweep AFTER M3-I2 lands but BEFORE the eventual M3 milestone close, so any defects surface alongside the milestone acceptance gate's eyes.

- **M3-I2 (acceptance-and-docs)** is the next executable iteration. It's at status `ready` per the 2026-06-10T00:30 milestone review at `docs/ai-integration/prop-langgraph-0513-langgraph-migration/M3-cutover-and-acceptance/review-milestone.md`. Three rounds:
  - **R1 solo: M3-I2-01** (14-query benchmark for `ollama-llama-3_1-8b` primary). Needs `benchmark_models.py` rewrite to drive `compile_graph()` instead of the deleted `SafetyGate`. The 14-query corpus + scoring logic in the restored file are the binding reference.
  - **R2 six-way fan-out**: M3-I2-02 (Haiku ≥95% floor) + M3-I2-03 (`test_e2e_workflow.py`) + M3-I2-04 (`test_hitl_resume.py` live OS) + M3-I2-05 (`test_checkpoint_resume.py` process-restart) + M3-I2-06 (`test_integration.py` skip-decorator) + M3-I2-07 (apply Patches 1-14 + delete fork-local SOP case-study tree).
  - **R3 solo: M3-I2-08** (`AI_BRANCH_OVERVIEW.md` + ADR-007 finalization — milestone acceptance gate).

- The natural first step for the fresh session: invoke the `multi-agent-iteration-execution` SOP on **M3-I2** after fast-forwarding the M3-I1 integration into `langchain-poc`.

---

## Critical environmental state

### Repo + branches

```
$ git -C /home/rcooley/_workspace/50.projects/31.SMART_malcolm log --oneline -5
77d86824 planning(M3-I1-07): record execution outcome + tick iteration completion criteria
0ad0f5500 ...  (NB: this is on the integration branch, NOT langchain-poc)
aebc897d planning(M3-I1-06): record execution outcome + post-merge benchmark_models.py restore
c7833ee8 planning(M3-I1 R2): record execution outcomes for M3-I1-02/03/04/05 + post-merge cleanup
4577228b planning(M3-I1-01): record execution outcome (commit dd36f00c -> merge 521f8720)
```

- **Operator worktree:** `/home/rcooley/_workspace/50.projects/31.SMART_malcolm` on branch `langchain-poc` at HEAD `77d86824` (planning-outcome commits only; the actual M3-I1 code lives on the integration branch waiting for fast-forward).
- **Integration worktree:** `/home/rcooley/_workspace/50.projects/31.SMART_malcolm-m3-i1` on branch `prop-langgraph-0513/M3-I1` at HEAD `4bed1ed8`. **Keep this worktree** until Phase 5 fast-forward into `langchain-poc` lands (it's the staging area; the diff from `langchain-poc..4bed1ed8` is what gets fast-forwarded).
- All M3-I1 per-issue branches + their worktrees were pruned at the end of each round per the multi-agent-execution SOP.
- `langchain-poc` is pushed to `origin/langchain-poc`; the integration branch is NOT pushed.

### Running services

- **OpenSearch is up on `https://localhost:9200`** (still the M2-Phase-3 state; 33h+ uptime as of session start). M3-I2-04 + M3-I2-05 need this for live-OS testing (HITL resume + process-restart resume).
- Credentials at `/home/rcooley/_workspace/50.projects/31.SMART_malcolm/.opensearch.primary.curlrc` — format: `user: "malcolm_internal:<password>"` + `insecure`. (Same file the M1-I2 + M2-I2 + M3-I1 sessions used.)
- Container name: `31smart_malcolm-opensearch-1`. To check: `docker compose ps opensearch`.
- **API container** (`31smart_malcolm-api-1`) is running but **stale** — it's built against the M2 code surface, NOT M3-I1. For M3-I2 live-stack work, **rebuild required**: `docker compose build api && docker compose up -d --force-recreate api`. Recommended to do this before M3-I2-04/05 issue dispatch. The rebuild will pull the post-M3-I1 `api/requirements.txt` + the post-M3-I1-06 `agent/selections.py` etc.
- **Dashboards + dashboards-helper** are still up from the M2 Phase 3 verification. Optional for M3-I2 work; can `docker compose stop dashboards dashboards-helper` if no longer needed for eyeballing `malcolm_ai_*` indices.

### Python env conventions for subagents

Per `feedback-python-env-conventions` memory + 2026-06-08 handoff. **Production pin set has bumped to langchain-* 1.x since M2-I1**; per-worktree venvs must install the FULL ecosystem (not just direct deps) — partial pinning caused production-vs-host drift in M2-I1-03 (now memorialized in [[feedback-multi-agent-execution]] rule 12).

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python \
    'langgraph>=1.0,<2' 'langchain>=1.0,<2' 'langchain-core>=1.0,<2' \
    'langchain-anthropic>=1.0,<2' 'langchain-ollama>=1.0,<2' 'langchain-openai>=1.0,<2' \
    'langchain-mcp-adapters>=0.2.2,<0.3' 'opensearch-py==3.1.0' \
    'pydantic>=2.7.2,<3.0.0' 'flask>=3.0' pytest
# Note: in a git worktree, .git is a FILE not a dir. Use the worktree's gitdir info/exclude:
GITDIR=$(cat .git | sed 's|gitdir: ||')
mkdir -p "$GITDIR/info"
echo '.venv/' > "$GITDIR/info/exclude"
```

Add `pytest-asyncio` for any subagent that needs to exercise `test_integration.py`-style async tests. **M3-I2-06's whole point** is to add the `@pytest.mark.skip_if_no_external_mcp` decorator so the existing async failures (currently 7 in the M3-I1 venv runs) skip cleanly — pytest-asyncio still needed to even run/skip them.

### Operator-environment deferred decisions

- **`.local.yml` compose-overlay decision (session-handoff #5 carryover from 2026-06-08)**: M3-I2-04 (HITL live test) + M3-I2-05 (checkpoint resume) need the live compose stack. The `d1c59eeb` commit bundled dev-box compose state into the dev branch; the question is whether to migrate that into a `.local.yml` overlay pattern before M3-I2-04/05. **Decide at issue-time.** If a one-off run is sufficient, the existing compose state works; if M3-I2 will iterate, an overlay is cleaner.

- **API container rebuild**: required for M3-I2-04 + M3-I2-05. Defer to issue-time.

- **Anthropic API key for M3-I2-02 Haiku benchmark**: existing `connections.py` env-var conventions (`ANTHROPIC_API_KEY`). Verify it's set on the dev box before M3-I2-02 dispatch. Per spec, do NOT introduce a new key; do NOT commit the key.

---

## Operating instructions

### SOPs in play

- **Planning SOP**: `docs/ai-integration/sops/hierarchical-initiative-planning/Standard Procedure.md` (v1.3). M3's plan was reviewed under this SOP and verdict was `ready`; you do not re-run the planning SOP on M3-I2.
- **Execution SOP**: `docs/ai-integration/sops/multi-agent-iteration-execution/Standard Procedure.md` (v1.0, project-originated, in-fork). Use this for M3-I2. Upstream hub is at v1.1 with 5 additional conventions promoted from `prop-langgraph-0513` per-project memory; **re-vendor is deferred to post-M3-I1 close** per the breadcrumb at `docs/ai-integration/sops/multi-agent-iteration-execution/PENDING-REVENDOR.md` (still untracked in operator worktree as of session pause). M3-I2 can either:
  - **Run under v1.0 in-fork** with v1.1 conventions applied in spirit (the 5 conventions are already in [[feedback-multi-agent-execution]] memory — M3-I1 ran this way successfully).
  - **Re-vendor v1.1 first** as a small `docs:` commit on `langchain-poc` BEFORE M3-I2 dispatch. Recommended order: (a) fast-forward M3-I1 integration into `langchain-poc`, (b) re-vendor v1.1, (c) start M3-I2.
- **Quick reference**: `docs/ai-integration/sops/multi-agent-iteration-execution/Quick Reference.md` is a cheat-sheet — useful but the Standard Procedure is binding.
- **Subagent template**: `docs/ai-integration/sops/multi-agent-iteration-execution/agents/subagent-prompt-template.md`. The 7 M3-I1 prompts in this session are good worked examples (find them via `git log --grep "M3-I1-0"` — each commit's subagent prompt is preserved in the conversation transcript, not in the repo).

### Worktree etiquette (mandatory)

Same as M3-I1 + M2 pattern. Three layers (per execution SOP):

1. **Operator worktree** = `/home/rcooley/_workspace/50.projects/31.SMART_malcolm` on `langchain-poc`. Do NOT edit during execution.
2. **Integration worktree** = `/home/rcooley/_workspace/50.projects/31.SMART_malcolm-m3-i2` on branch `prop-langgraph-0513/M3-I2`, branched off `langchain-poc` AFTER the M3-I1 fast-forward.
3. **Per-issue worktrees** = `../31.SMART_malcolm-m3-i2-NN`, one per subagent, branched from the integration branch.

After each subagent reports: verify diff → merge `--no-ff` into integration → update iteration file's Execution-outcome bullet → prune the per-issue worktree.

### Recurring subagent-prompt gotchas (memorialized from M1/M2/M3-I1 execution)

Read [[feedback-multi-agent-execution]] memory before drafting subagent prompts. Particularly:

- **Spell out delete-before-commit explicitly.** Both M3-I1-02's subagent (touched test_destructive_interrupt.py for scope-consistency cleanup) and M3-I1-06's subagent (accidentally deleted tests/benchmark_models.py as "orphan import") confirmed the lesson: subagents make judgment calls about adjacent files; constrain them explicitly with `git status` cleanliness checks before staging.
- **Tell subagents about parallel sibling worktrees by absolute path AND what they're working on.** M3-I1-03 + M3-I1-04 both edited `api/project/ai/routes.py` simultaneously; the parallel-worktree warning in both prompts kept the edits to disjoint regions, and git's `ort` merge handled the rest. Pattern that worked: `/path/to/repo-mX-iY-NN` — running issue M<X>-I<Y>-<NN> (<short desc>) IN PARALLEL with you; leave it alone (+ a MAJOR scope warning if file overlap is possible).
- **Pre-resolve every ambiguity you can.** M3-I1 prompts averaged 6-8 "Resolved-for-you decisions" each.
- **Pin Python deps to the FULL production pin set** (not just direct deps). The langchain-* 1.x ecosystem partial pinning causes uv to land on adapter 0.2.0/0.2.1 which fails at import.
- **Verify spec line-range citations before quoting them in subagent prompts.** M3-I1-02's spec said "all five test_graph_topology.py constants" but only 2 contained the `.stub` entry (the spec wording was imprecise).
- **For cross-cutting fallout (audit-name renames, deprecated imports, etc.) that the fan-out couldn't catch at branch-time**, lands an integration-level "post-merge cleanup" commit (M3-I1's `ed76825d` pattern). Don't try to retroactively fix subagent prompts; fix operator-side, document, continue.

### Live-test ergonomics (for OS-touching issues)

Same as M2 (env-var convention from M1-I2-03 / M1-I2-05):

```bash
export PYTEST_OPENSEARCH_URL=https://localhost:9200
export PYTEST_OPENSEARCH_USER=malcolm_internal
export PYTEST_OPENSEARCH_PASSWORD='<from .opensearch.primary.curlrc>'
export PYTEST_OPENSEARCH_VERIFY=false
```

M3-I2-04 + M3-I2-05 are the live-OS issues this iteration.

---

## Decisions M3-I2 inherits from M3-I1

These are ratified — do not re-litigate. (Full context in the iteration-1 file's Execution-outcome bullets.)

1. **Real `_tool_executor` body** dispatches via `tool.invoke({"name","args","id","type":"tool_call"}, config=config)` envelope; reads ToolSelection from `state.messages[-1].additional_kwargs["tool_selection"]`; clears `state.pending_confirmation = None` on the success path. Hand-rolled (NOT prebuilt `ToolNode`) because our stash convention doesn't match `AIMessage.tool_calls`.
2. **`_workflow_advance` audit tag** is plain `"workflow_advance"` (no `.stub`). `_safety_two_step` consumes the per-step model override from `state.workflow_ctx.prev_results[CURRENT_STEP_KEY]["model"]` (router model untouched; warn-and-fallback on resolution failure).
3. **`tests/_route_contracts.py`** (M3-I1-03 deliverable) is the binding pre-migration baseline for golden-path response shapes; 9 typed-dict constants + `assert_response_matches(allow_extra=True)` helper. Captured against SHA `c639e740`.
4. **`/get_confirm_graph()` is the canonical Flask graph singleton.** All four routes (`/ask`, `/workflow`, `/execute`, `/confirm`) share it. New routes/MCP tools should mirror this lazy-builder pattern; **don't introduce a second graph singleton in the same process**.
5. **`_get_mcp_graph()`** is the canonical MCP-process graph singleton (separate from Flask's; same `_build_client()` + `OpenSearchSaver(index_prefix="malcolm_ai_checkpoints")` binding so cross-process resume works).
6. **`agent/selections.py`** is the canonical home of `ToolSelection`, `ToolParams`, `ToolRoute`. No re-exports from elsewhere. The legacy `llm/safety.py` is GONE.
7. **`/ask` body-mode axis** is `navigate` | `data` | `execute` (response shape); **safety-mode axis** is `single` | `two_step` | `disabled` (sourced from `RunnableConfig.configurable.safety_mode` or `AI_DEFAULT_SAFETY_MODE` env). The two axes are independent.
8. **`/execute` graph integration** uses a pre-stashed ToolSelection on the initial state with `safety_mode="disabled"` — bypasses safety-gate LLM and dispatches straight via `_tool_selector` → `_tool_executor`. Auto-resumes past `interrupt_before` for non-destructive tools (`max_resumes=4` loop); HITL pause envelope for destructive.
9. **`AI_ENABLED` env var** (opt-out, default `true`) is honored by `/status` via the new `ai_enabled` field. Truthy values: `"true"|"1"|"yes"` (case-insensitive).
10. **Iteration acceptance gates** live in `tests/test_routes.py` (M3-I1) and the corresponding M3-I2 acceptance gate is M3-I2-08 (the milestone acceptance gate at AI_BRANCH_OVERVIEW + ADR-007 finalization).

---

## Open follow-ups (non-blocking, decide when relevant)

1. **`tests/benchmark_models.py` rewrite** — M3-I2-01 owns the rewrite. The file is restored with `TODO(M3-I2-01)` header; the dangling `SafetyGate` import will fail until M3-I2-01 lands. Not pytest-collected so harmless until invocation.

2. **Test_integration.py async failures** — 7 failures in the per-worktree venv runs because pytest-asyncio isn't installed. M3-I2-06 adds the `@pytest.mark.skip_if_no_external_mcp` decorator so the failure mode is "skipped, external MCP not running" rather than "test failed, connection refused". Combined with pytest-asyncio in the venv, the 7 tests will skip cleanly.

3. **`workflow_step_planner → safety_gate` edge** confirmed by M2-I2-01 (closes M1-I2-04 Patch 9 carryover). M3-I2's `test_e2e_workflow.py` will exercise this edge end-to-end; no re-litigation needed.

4. **Config-drift watch** (M3-I1 R1 rec #3): both Flask + MCP graph singletons compile via `compile_graph(saver)` with identical `interrupt_before=["tool_executor"]` + identical tracing-callback gating. If a future M3 issue introduces an asymmetric edit (e.g., per-singleton retry policy), flag it in the issue's outcome bullet.

5. **Restash enforce_allowlist result from `_tool_selector`** — M3-I1-01 chose to re-apply `enforce_allowlist` inside `_tool_executor` for self-containment (the workflow allowlist enforcement runs twice). Future cleanup candidate: push the enforced result into the stash from `_tool_selector` so `_tool_executor` doesn't need to re-run.

6. **`tests/_route_contracts.py:L114-L120`** references `agent.loop.run_agent` + `agent/models.py` paths inside prose comments documenting legacy contract anchors — by design (M3-I1-03 deliverable's purpose is to preserve those anchors). Not an import; not a migration target.

7. **M3 milestone close-out** — after M3-I2 acceptance gate (M3-I2-08) is GREEN, M3 advances from `in-progress` to `executed`. Per M2 precedent, expect a Phase 3 deferred-verification sweep against the live compose stack to surface 1-3 latent defects the unit-test suite couldn't catch.

---

## What to load into the next session's context

When you start fresh on M3-I2, read these (in order) before anything else:

1. **This file** — for the situational brief.
2. `docs/ai-integration/prop-langgraph-0513-langgraph-migration/milestone-index.md` — master status; decision history through 2026-06-10T11:30. Read at least the M3 status cell + the 2026-06-10T11:30 decision-history entry.
3. `docs/ai-integration/sops/multi-agent-iteration-execution/Standard Procedure.md` — the binding execution SOP. (Plus `PENDING-REVENDOR.md` if you want to re-vendor v1.1 before M3-I2 starts.)
4. `docs/ai-integration/prop-langgraph-0513-langgraph-migration/M3-cutover-and-acceptance/iteration-2-acceptance-and-docs.md` — what M3-I2 actually delivers (8 issues, dependency graph, OQ links).
5. `docs/ai-integration/prop-langgraph-0513-langgraph-migration/M3-cutover-and-acceptance/review-milestone.md` — the 2026-06-10T00:30 milestone review that put M3 at `ready`. Pay attention to the **Recommendations** section (8 non-blocking items, several explicit for M3-I2).
6. `docs/ai-integration/prop-langgraph-0513-langgraph-migration/M3-cutover-and-acceptance/iteration-1-caller-migration.md` — Execution-outcome bullets for all 7 M3-I1 issues (especially M3-I1-03 + M3-I1-05 which establish patterns M3-I2 will follow).
7. **One M3-I1 execution outcome** (any of them — pick M3-I1-03 or M3-I1-06) — as a worked example of the kind of bullet you'll be writing for M3-I2 issues.
8. `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L462-L521` — proposal P7 + P8 sections (M3-I2's binding source).
9. `docs/ai-integration/proposals/prop-langgraph-0513/supersession-patches.md` — the 14 patches M3-I2-07 applies. Particularly the **Patch 2 section-header drift** (F2 from milestone review — claims `§"Design principles"` but actual L296 is in `## What's NOT Here`); fix inline.

Approximately 30-45 minutes of reading before any tool call. Worth it.

---

## Things explicitly NOT to do

- **Do not push `prop-langgraph-0513/M3-I1` integration branch to origin** without explicit user direction. Only the operator-side `langchain-poc` planning commits are pushed.
- **Do not start M3-I2 dispatch before fast-forwarding M3-I1 into `langchain-poc`** — otherwise M3-I2's integration branch will be in an awkward state (branched off pre-M3-I1 `langchain-poc`, with all M3-I1 work hidden in a side branch). Mirror M2 precedent: review → fast-forward → start next iteration.
- **Do not run `./scripts/start --profile malcolm`** in a default session — it tries to pull every Malcolm image. Use `docker compose --profile malcolm up -d <specific-service>` for targeted needs.
- **Do not modify the M3-I1 iteration file or audit retrospectively.** It's the historical record. If M3-I2 surfaces a real M3-I1 bug, fix the code in M3-I2's normal commit flow and reference the bug in the M3-I2 issue's execution outcome.
- **Do not delete `tests/benchmark_models.py` again** — restored on integration branch with a `TODO(M3-I2-01)` header documenting the dangling SafetyGate import + the rewrite contract.
- **Do not re-apply Patch 7** from `supersession-patches.md` — it was superseded by Patch 11 (M2-I1-03 1.x bump). Strike Patch 7 from the proposal-text revision per M3-I2-07's spec.

---

**End of handoff.** Welcome to M3-I2.
