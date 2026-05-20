# Prior-Art Summary — LangGraph Migration of AI Agent Loop

**Date**: 2026-05-13
**SOP**: research-and-proposal-authoring v1.2 (Phase 2 output)
**Phase**: 2 (Prior-Art Search — MANDATORY GATE)
**Verdict**: **partial overlap → SOP-choice gate required before Phase 3**
**Companion to**: `scope-statement-langgraph-migration.md`

---

## Summary

The scope itself is not superseded. Nobody has shipped LangGraph in this fork. However, the prior-art search surfaced **a structural problem that must be resolved before Phase 3 dispatches research**: this fork has *two* proposal SOPs with different shapes, and the one we adopted in Phase 1 (vendored, v1.2) does not match the proposals-folder layout the fork is already configured for. The other SOP (fork-local, v0.1 draft) was authored specifically to handle this exact migration as its motivating example. The user needs to choose.

Everything else in this scan is clean.

---

## Findings (numbered, all evidence cited)

### PA-1 — Two competing SOPs in this repo  *(blocking — needs user decision)*

**What was found**: The fork ships two procedures for this kind of work.

| SOP | Path | Version | Status | Phases | Slug format | Layout |
|---|---|---|---|---|---|---|
| **Vendored** (in use as of Phase 1) | `docs/ai-integration/sops/research-and-proposal-authoring/` | v1.2 | stable | 9 (P1–P9) | `prop-<short>-<MMDD>` | `docs/proposals/<descriptive-name>-MM-DD-YYYY.md` + optional `<slug>/` companion |
| **Fork-local** | `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/` | v0.1 | **draft** | 4 (brainstorm → research → proposal → implementation) | `prop-<descriptive-slug>` (no date) | `docs/ai-integration/proposals/prop-<slug>/{proposal.md,implementation.md,research/,spikes/}` |

The fork-local SOP's `README.md:18` literally says:

> *"Replacing or rearchitecting a major subsystem (e.g. swap the hand-rolled agent loop for LangChain/LangGraph)."*

…as the **first** when-to-use example. Slug examples include `langchain-langgraph-migration` (`README.md:91`). Templates are ready (`templates/proposal.md`, `templates/implementation-guide.md`, `templates/research-note.md`, `templates/spike-readme.md`).

The fork-local proposals folder is already wired for this SOP — `docs/ai-integration/proposals/README.md` references "Phase 2 produces research and spikes; Phase 3 produces the proposal; Phase 4 produces the implementation guide", which maps directly to the 4-phase SOP, not the 9-phase one. The README's link to `../SOP/new-idea-investigation/README.md` is broken (file is actually at the case-studies path above).

**Where**: `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/` (entire tree); `docs/ai-integration/proposals/README.md:5`.

**Verdict**: not `clean` for the SOP choice. **partial overlap**. The vendored SOP can be made to work, but the fork-local SOP is closer to the project's existing setup and was authored *with this migration as the worked example*.

### PA-2 — The original integration plan called for LangGraph

**What was found**: This migration is not a new idea — it's a return to the originally-documented architecture.

`malcolm-ai-integration.md` (March 2026 plan) §3 is titled **"The orchestrator: LangGraph + langchain-mcp-adapters"** and contains a worked example using `MultiServerMCPClient` + `create_react_agent` (`malcolm-ai-integration.md:152-175`). The coworker rejected LangGraph during implementation:

> *"LangChain/LangGraph rejected. Tested live — phi4 doesn't support Ollama's native tool-calling API, and llama3.1:8b can't chain multi-step reliably. The hand-rolled agent loop uses any-llm + response_format=Pydantic for structured output, which works with all models."* — `malcolm-ai-integration.md:510`

**Implication for the proposal**: the proposal must explicitly **reverse a documented rejection**. This is more weight than a clean-slate decision. The proposal's Background section needs to address the rejection directly and the Risks section must own the R-override risk recorded in Phase 1.

**Verdict**: `adjacent` — informs framing, doesn't block.

### PA-3 — `langchain-poc` branch is the current branch

**What was found**: We are currently on branch `langchain-poc`. It is tracked at `origin/langchain-poc`. No commits on this branch have introduced LangChain/LangGraph code yet (last commit `09c58a45` is "started use-cases folder…").

```
* langchain-poc                       ← current
  main
  demoable
  remotes/origin/{langchain-poc,demoable,initial,main}
```

`git worktree list` shows only the current worktree. No in-flight sibling proposals or feature branches.

**Implication**: the branch name signals an expectation of LangChain work, and the branch is clean — proposal authoring can land directly on `langchain-poc` (or a child branch) without conflicting with anyone else's work.

**Verdict**: `clean` — supportive of the proposal.

### PA-4 — No prior proposals, no ADRs

**What was found**:

- `docs/ai-integration/proposals/` is empty except for `README.md` and the `_working/` scratch we just created. **No existing proposals to overlap with.**
- No `docs/adr/`, no `docs/ADR/`, no `adr-*.md` files anywhere in the repo. **The "ADR-007" that `run_servers.py:73` cites does not exist** (audit §2.13.S already flagged this). Our proposal may want to file ADR-001 or ADR-007 (matching the existing citation) as part of its supersession patch list.
- No `SLUGS.md` exists in either the vendored-SOP or fork-local-SOP layout. Whichever SOP we pick, we'll be creating the first registry entry.
- **No `AGENTS.md` or `CLAUDE.md` files in the repo at all** (only the user-global `/home/rcooley/CLAUDE.md`). No binding-standards docs to scan. Phase 2 step 6 (binding-standards scan, SOP v1.1 mandate) returns empty for this fork.

**Verdict**: `clean` on overlap; flags one supersession-patch candidate (ADR for the LangGraph adoption decision, dual-purposed to satisfy the dangling `run_servers.py:73` citation).

### PA-5 — Files the proposal will modify (enumerated)

Per Phase 2 step 4, the tools/files this proposal will introduce or modify, with current state:

| File / module | Current state | Action |
|---|---|---|
| `api/project/ai/agent/loop.py` | `~419 LOC` hand-rolled ReAct (`audit §2.3`) | **rewrite** as LangGraph state graph |
| `api/project/ai/agent/models.py` | `AgentState`, `StepDecision`, etc. | **rewrite** as LangGraph state schema (`TypedDict`/`Pydantic`) |
| `api/project/ai/agent/tools.py` | 16 tools, direct HTTP, SSL-off (`audit §2.4`) | **wrap as `@tool`** for LangChain; keep direct-HTTP semantics |
| `api/project/ai/agent/workflows.py` | YAML loader | **keep YAML, change execution path** to drive graph |
| `api/project/ai/llm/safety.py` | 3 modes (single/two_step/disabled) | **rewrite** as graph node(s); evaluate dropping two-step in favor of LangGraph router pattern |
| `api/project/ai/llm/client.py` | `any-llm` wrapper | **adapt** to LangChain `BaseChatModel` or keep + bridge |
| `api/project/ai/routes.py` | Flask `/mapi/ai/v1/{ask,workflow,...}` | **migrate** callers to drive graph; preserve API shape |
| `api/project/ai/mcp/malcolm_server.py` | `ask`, `workflow`, etc. tools | **migrate** `ask`/`workflow` MCP tools to graph |
| `requirements.txt` | `any-llm-sdk[ollama,anthropic,openai]`, `mcp>=1.0.0`, `pydantic>=2.7.2` | **add** `langgraph`, `langchain`, `langchain-mcp-adapters`, optionally `langchain-core` pin |
| `docker-compose.override.yml` | pip-installs at container start (`audit §2.12`) | **extend** to install new deps |
| `api/project/ai/agent/graph.py` *(new)* | — | **create** — LangGraph graph definition |
| `api/project/ai/tests/benchmark_models.py` | 14-query bench, results in `results.jsonl` | **re-run** post-migration as acceptance gate (R-override mitigation) |
| `api/project/ai/tests/test_integration.py` | currently expects external MCPs on 8086/8087 (`audit §2.13.R`) | **review** — may need updates but out of scope |
| `nginx/landingpage/js/malcolm-ai-widget.js` | 906-line widget | **out of scope** (greenfield rewrite is engine-only, widget contract preserved) |

`grep -ic 'langchain\|langgraph'` across the repo (excluding the SOPs themselves) shows **zero** import sites in code — confirming nothing is wired yet.

**Verdict**: `clean` — no existing implementation to conflict with.

### PA-6 — Documentation surfaces that will need supersession patches

When the proposal stabilizes, these existing docs make claims that the proposal will invalidate. The supersession patch list (Phase 7) will need entries for each:

| File | Line(s) | Current claim | Will become |
|---|---|---|---|
| `docs/ai-integration/AI_BRANCH_OVERVIEW.md` | `:296` | "**No LangChain/LangGraph** — Hand-rolled agent loop, simpler and controllable" | Mark as historical / point to new proposal |
| `docs/ai-integration/malcolm-ai-integration.md` | `:510` | "LangChain/LangGraph rejected. Tested live — phi4 doesn't support Ollama's native tool-calling API…" | Mark as historical with reversal pointer to new proposal + new ADR |
| `docs/ai-integration/onboarding-05-08-2026.md` | `:30, :54, :213` | "No LangChain — they tested it and rejected it" / "LangGraph orchestrator ❌→ rejected and replaced with hand-rolled loop" | Add 2026-05-13 update marker pointing at this proposal |
| `api/project/ai/mcp/run_servers.py` | `:73` | Cites non-existent `docs/adr/007` | Create the ADR as part of this proposal |

**Verdict**: `adjacent` — handled in Phase 7, not blocking.

### PA-7 — Cross-project blast radius: confirmed nil

Per Phase 1, scope is fork-local. Phase 2 confirms:

- No `_hub/` directory in this repo.
- No sibling AIGENTIC project references in any modified file.
- The only "external" thing the proposal pulls is the public PyPI packages (`langgraph`, `langchain`, `langchain-mcp-adapters`) — and these are added the same way `any-llm-sdk`, `mcp`, `pyyaml` already are.

**Verdict**: `clean`.

### PA-8 — basic-memory scan: N/A

There is no basic-memory MCP wired to this project. The vendored SOP's Phase 2 step 8 (`mcp__basic-memory__search_notes`) is not applicable here. The `managing-basic-memory` skill is available in this Claude session, but no `ai-brain` or fork-specific project is configured.

**Verdict**: `clean` — no basic-memory prior art to consume.

---

## Verdicts roll-up

| Step | Verdict |
|---|---|
| PA-1 SOP-choice gate | **needs user decision** |
| PA-2 Returns to documented architecture | `adjacent` |
| PA-3 `langchain-poc` branch | `clean` (supportive) |
| PA-4 No prior proposals/ADRs | `clean` |
| PA-5 Files to modify | `clean` (no conflicts) |
| PA-6 Doc supersession candidates | `adjacent` (handled in P7) |
| PA-7 Cross-project blast radius | `clean` |
| PA-8 basic-memory | `clean` (not applicable) |

**Overall verdict**: **partial overlap** — proposal is warranted; PA-1 resolved 2026-05-13.

## PA-1 resolution (2026-05-13)

**User chose the vendored v1.2 SOP.** Consequences:

- Slug format: `prop-<short>-<MMDD>` → tentative `prop-langgraph-0513` (formalized in Phase 5).
- Proposals folder: `docs/ai-integration/proposals/` (not the SOP's literal `docs/proposals/`) — fork-local convention. The companion `<slug>/` folder will live at `docs/ai-integration/proposals/<slug>/`.
- The fork-local `new-idea-investigation` v0.1 SOP is *not* deprecated by this choice, but it is **not the procedure we're following here**. Its status remains `draft` in its own metadata. Whether to formally deprecate it is an Open Question to surface in the proposal (Phase 5) and not a blocker.
- The broken link in `docs/ai-integration/proposals/README.md:5` (`../SOP/new-idea-investigation/README.md`) becomes a documentation issue. Listed for Phase 7 supersession patch list (along with the broader question of whether to update that README to reference the vendored SOP).

## Exit criteria — Phase 2

- [x] Every tool/file/convention from Phase 1 enumerated and checked (PA-5)
- [x] Summary answers "Is the proposal still warranted?" — **yes**
- [x] No `superseded` findings → continue
- [x] `partial overlap` finding (PA-1) surfaced to user for resolution before Phase 3

→ Phase 3 dispatch **blocked** pending PA-1 resolution.
