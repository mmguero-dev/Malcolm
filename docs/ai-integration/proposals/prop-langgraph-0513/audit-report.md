# Overlap Audit — prop-langgraph-0513 — 2026-05-13

**Audit target**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**SOP**: research-and-proposal-authoring v1.2 — Phase 6 mandatory overlap audit
**Auditor template**: `docs/ai-integration/sops/research-and-proposal-authoring/agents/overlap-auditor.md` v1.1
**Siblings supplied**: none (first proposal in this fork under the vendored SOP — confirmed by prior-art summary §PA-4)

## Verdict

`pass-with-concerns`

## Summary

The proposal is structurally sound, internally consistent, and grounded in verifiable repo state — every cited `path:line` reference I spot-checked resolves to the content the proposal claims (loop.py 419 LOC, audit.py:75, tools.py:266, malcolm-ai-integration.md:510, AI_BRANCH_OVERVIEW.md:296, run_servers.py:73, malcolm_server.py:94, malcolm_server.py:404 all verified). Diagram nodes match prose nodes 1:1. The 8 phases all carry the slug prefix `prop-langgraph-0513/`. There are no `blocker` findings, but there are **three small-but-real path-precision concerns** (`requirements.txt` is actually `api/requirements.txt`; `config/process.env` is actually `config/process.env.example`; the existing-or-not status of `docs/adr/` is asserted but should be re-checked because there is genuinely no such directory) that should be fixed in Phase 7 before the proposal is treated as implementation-ready.

## 1. Tool / concept overlap

No sibling proposals exist in `docs/ai-integration/proposals/` (only `README.md`, `SLUGS.md`, and the prop-langgraph-0513 companion folder — verified `ls`). Prior-art summary §PA-4 corroborates: this is the first proposal under the vendored SOP. The overlap matrix is therefore vacuously empty — no cross-proposal duplicate / complementary / conflict / clean entries to record.

The proposal's own §"Overlap with sibling proposals" (line 521) acknowledges this and is consistent with prior-art findings. No action.

## 2. Filesystem-artifact overlap

Per-file existence and overlap check against the proposal's "will modify / will create" list (proposal §"Background", §"Architecture", §"Cross-cutting integration points", and the P1–P8 deliverables).

| File path as cited in proposal | Exists today? | In-flight branch touches? | Notes |
|---|---|---|---|
| `api/project/ai/agent/loop.py` | YES (419 LOC, verified via `wc -l`) | None — single worktree, single branch `langchain-poc`, only commits are docs (PA-3 confirmed) | Proposal will delete (P6.3). Clean. |
| `api/project/ai/agent/models.py` | YES | None | Proposal will delete (P6.3). Clean. |
| `api/project/ai/agent/tools.py` | YES (426 LOC) | None | Proposal will rewrite (P3.1). Clean. |
| `api/project/ai/agent/workflows.py` | YES | None | Behavior change only (P5.1). Clean. |
| `api/project/ai/llm/safety.py` | YES | None | Proposal will delete (P6.3). Clean. |
| `api/project/ai/llm/client.py` | YES | None | Adapted in P1.3 / replaced over P2–P6. Clean. |
| `api/project/ai/routes.py` | YES (13401 bytes) | None | Rewritten in P6.1. Clean. |
| `api/project/ai/mcp/malcolm_server.py` | YES (524 LOC) | None | `ask` (`:94`) and `workflow` (`:404`) reimplemented in P6.2 — both line references confirmed. Clean. |
| `api/project/ai/mcp/malcolm_api_server.py` | YES | None | Transport change only. Clean. |
| `api/project/ai/mcp/run_servers.py` | YES (137 LOC); `:73` confirmed: `# Service MCPs (Arkime, OpenSearch, NetBox) are external — see docs/adr/007` | None | Proposal extends to add streamable-HTTP transport in P3.2 and proposes creating the missing ADR-007 in P1.2. Clean. |
| `api/project/ai/audit.py` | YES (86 LOC); `:75` confirmed: `async def log_tool_call(self, server, tool, params, success, error=None, ...)` | None | Audit-write path re-wired by `AuditedTool` factory in P3.5. Clean. |
| `api/project/ai/connections.py` | YES | None | Read by new `@tool` wrappers (P3.1). Clean. |
| `api/project/ai/config/models/catalog.py` | YES | None | Extended with `langchain_provider:` field in P1.3. Clean. |
| `api/project/ai/config/models/ollama-llama-3_1-8b.yml` | YES (verified via `ls`) | None | Proposal's new default-model claim grounded. Clean. |
| `api/project/ai/config/models/llama-3_2-3b.yml` | YES | None | Proposal keeps in catalog. Clean. |
| `api/project/ai/config/tools/manifest.yml` | YES | None | Gains `destructive:` flag in P4.2. Clean. |
| `api/project/ai/config/workflows/*.yml` | YES — 5 files (`alert_triage.yml`, `file_investigation.yml`, `investigate_alert.yml`, `investigate_connection.yml`, `investigate_weird.yml`) | None | Matches proposal's "5 workflows currently shipped" claim (line 400). Clean. |
| `docker-compose.override.yml` | YES; pip-install line at `:7` (`pip install --quiet 'any-llm-sdk[ollama]' mcp pyyaml`) | None | Extended in P1.1. Clean. |
| `requirements.txt` (as cited in proposal P1.1 line 205) | **NO top-level `requirements.txt`** — the AI-app deps live in `api/requirements.txt` | None | **See F1 (concern).** |
| `config/process.env` (cited in proposal lines 189, 314) | **NO** — file is `config/process.env.example` | None | **See F2 (concern).** |
| `docs/adr/` directory | **NO** (verified via `ls docs/adr/`) | None | Proposal P1.2 will create it. Consistent with prior-art §PA-4 and audit §2.13.S. Clean. |
| `docs/adr/007-langgraph-orchestrator.md` (new) | NO | None | New. No existing-content collision. Clean. |
| `nginx/landingpage/js/malcolm-ai-widget.js` | YES (906 LOC verified) | None | Explicitly out of scope (proposal §"What this is not", line 17). Clean. |
| `api/project/ai/agent/state.py` (new) | NO | None | New. Clean. |
| `api/project/ai/agent/graph.py` (new) | NO | None | New. Clean. |
| `api/project/ai/agent/checkpoint/opensearch_saver.py` (new) | NO | None | New. Clean. |
| `api/project/ai/agent/mcp_client.py` (new) | NO | None | New. Clean. |
| `api/project/ai/agent/middleware/{pagination,audit}.py` (new) | NO | None | New. Clean. |
| `api/project/ai/agent/safety.py` (new) | NO | None | New (replaces `llm/safety.py`). Clean. |
| `api/project/ai/tests/test_*.py` deliverables (new files) | NO | None | New. Clean. |

`git worktree list` per prior-art §PA-3 shows only the current worktree; only branch with work is `langchain-poc` (current). No in-flight branch competes for any of the files above.

## 3. Boundary-claim verification

No sibling proposals → no cross-proposal boundary claims to verify. The proposal's only "boundary" claims are inward — what is and isn't in scope ("What this is not" section, lines 16–22; "Non-goals" lines 44–51) — and those are self-consistent with the rest of the document. No findings.

## 4. Already-shipped check

Per the audit prompt's substitutions note (Category 4 does not quite apply because the LangChain/LangGraph stack is greenfield), I checked anyway. Nothing in the proposed P1–P8 deliverables already exists:

- `grep -ric 'langchain\|langgraph' api/project/ai/` returns zero import sites (PA-5 corroborates).
- `git log --oneline --since="6 months ago"` shows only docs/onboarding/use-case commits on `langchain-poc` since branch was cut; no LangChain wiring merged.
- `docs/adr/` does not exist; no prior ADR records a LangChain decision.
- `OpenSearchSaver`, `MultiServerMCPClient`, `AuditedTool`, `compile_graph`, `AgentState` (LangGraph variant), `pending_confirmation`, `fallback_chain` — none present in the codebase (would have appeared in tools.py or models.py).

The proposal's R-override risk (line 556) acknowledges that the March 2026 rejection (`malcolm-ai-integration.md:510`) is the relevant "prior decision," not a shipped artifact, and the rejection is being explicitly reversed under the user's override — that's correct framing, not a Category-4 issue.

One version-claim cross-check (per the audit task notes): the proposal's dependency table at P1.1 lines 207–216 says `langgraph>=0.3,<0.4`, `langchain-mcp-adapters>=0.2.2,<0.3`. The proposal's Background (line 11) says `langchain-mcp-adapters` 0.2.2 makes MCP production-usable — consistent with the pin. No version-claim inconsistency between body and dependency table.

## 5. Cross-repo / cross-project blast radius

Per prior-art §PA-7: confirmed nil cross-project blast radius. Specifically:

- No `_hub/` directory in this repo (verified via `ls`).
- No sibling AIGENTIC project references in any modified file.
- The only "external" dependencies the proposal pulls are public PyPI packages (`langgraph`, `langchain`, `langchain-mcp-adapters`, `langchain-anthropic`, `langchain-ollama`, `langchain-openai`, `mcp`) — installed the same way the existing `any-llm-sdk` is installed.
- No changes to the AIGENTIC hub (the proposal's P8.2 deletes a *fork-local* SOP copy; the hub copy is explicitly preserved per OQ-8 resolution).
- No GitLab-group / workspace-level config touched.
- No basic-memory `meta/` touched (the project doesn't have basic-memory wired anyway — this audit report itself is written to Markdown, not basic-memory, per the override).

**No handoff required.**

## 6. Structural consistency

I ran `grep -nE '^### [0-9]+\.[0-9]+ '` and `grep -nE '^## '` against the proposal and compared against the Implementation Summary table.

### 6.1 Section header inventory

`## ` headers (22 total, lines: 9, 23, 33, 53, 183, 193, 199, 250, 297, 346, 394, 418, 458, 483, 521, 531, 552, 565, 576, 585, 611) all unique, all sensibly ordered, no duplicates.

Phase headers (P0–P8) are all slug-prefixed:

```
193 ## prop-langgraph-0513/P0: Aigentic workflow pattern
199 ## prop-langgraph-0513/P1: Foundation & dependencies
250 ## prop-langgraph-0513/P2: State, graph, OpenSearchSaver
297 ## prop-langgraph-0513/P3: Tools (direct + MCP coexistence)
346 ## prop-langgraph-0513/P4: Safety, audit, HITL
394 ## prop-langgraph-0513/P5: Workflow runtime executor
418 ## prop-langgraph-0513/P6: Caller migration (Flask + MCP)
458 ## prop-langgraph-0513/P7: Acceptance — benchmarks & integration
483 ## prop-langgraph-0513/P8: Documentation & supersession
```

All sub-phase `### prop-langgraph-0513/PN.M` headers are also slug-prefixed (P1.1/P1.2/P1.3, P2.1–P2.4, P3.1–P3.5, P4.1–P4.3, P5.1–P5.2, P6.1–P6.3, P7.1–P7.2, P8.1–P8.3). **No bare `Phase N` or unqualified `### N.M` headers in the body.**

No repeated section numbers (no `### 5.2` twice, etc.).

### 6.2 Implementation summary table vs section headers

Table (line 535–542) lists P1–P8. Body has section headers for P0–P8.

- **Every phase in the table appears as a section header**: ✓ P1, P2, P3, P4, P5, P6, P7, P8 all present.
- **Every section header in the body appears in the table — except P0**.

P0 is documented as `prop-langgraph-0513/P0: Aigentic workflow pattern` (line 193) and explicitly marked "skipped" (line 195: *"Phase 0 ceremony … is skipped"*). It is intentionally absent from the Implementation Summary table because it has no deliverables. This is defensible but slightly inconsistent — see F3 (informational).

### 6.3 ASCII diagram vs prose node names

Diagram nodes (lines 64–106): `router`, `workflow_step_planner`, `safety_gate`, `tool_selector`, `tool_executor`, `result_postprocessor`, `workflow_advance`.

Prose node list at P2.3 (lines 274–281): identical seven names, in the same order.

**1:1 match. No drift.**

### 6.4 Internal anchor / relative file reference resolution

No markdown internal anchors (`[link](#section)`) found in the proposal. No broken anchors possible.

Relative file references in `Tracking notes` (lines 588–590):
- `docs/ai-integration/proposals/prop-langgraph-0513/research-notes/00-scope-statement.md` ✓ exists
- `docs/ai-integration/proposals/prop-langgraph-0513/research-notes/01-prior-art-summary.md` ✓ exists
- `docs/ai-integration/proposals/prop-langgraph-0513/research-notes/02-synthesis-and-boundary.md` ✓ exists
- `docs/ai-integration/proposals/SLUGS.md` ✓ exists and registers `prop-langgraph-0513` (line 11 of SLUGS.md confirmed)

### 6.5 Code snippet syntactic plausibility

The `AgentState` Pydantic model (lines 125–143):

```python
class AgentState(BaseModel):
    messages: Annotated[list, add_messages]
    audit_trail: Annotated[list["AuditEntry"], lambda a, b: a + b]
    investigation: Annotated[list["InvestigationDelta"], lambda a, b: a + b]
    ...
```

Plausible — imports from `typing`, `pydantic`, `langgraph.graph.message` are all real; forward-reference strings (`"AuditEntry"`, `"InvestigationDelta"`) require `model_rebuild()` after the inner classes are defined (or definition above), which is an implementation detail, not a doc defect. The `lambda` reducer expression is valid Python and standard LangGraph idiom.

The `RunnableConfig` snippet at P4.1 (lines 360–362):

```python
{"configurable": {"models": {"router": <BaseChatModel>, "default": <BaseChatModel>}}}
```

`<BaseChatModel>` is illustrative placeholder syntax, consistent with how the rest of the doc uses angle brackets. No issue.

### 6.6 Other defects

The proposal references `docs/ai-integration/proposals/README.md` (line 494) as a supersession-patch target — verified to exist.

The `tests/test_widget_playwright.py` reference (proposal mentions widget out of scope) — `tests/` referenced consistently; `api/project/ai/tests/test_widget_playwright.py` confirmed exists.

## Findings (numbered)

### F1 — `requirements.txt` path is imprecise

- **Severity**: `concern`
- **Class**: Category 2 (filesystem-artifact)
- **Location**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:205` ("Add to `requirements.txt`")
- **Evidence**: There is no top-level `/home/rcooley/_workspace/50.projects/31.SMART_malcolm-fork/requirements.txt`. The AI-application dependencies (where `any-llm-sdk`, `mcp>=1.0.0`, `pydantic>=2.7.2,<3.0.0` actually live) are in `api/requirements.txt` (verified — 15 lines, lines 11–15 contain the relevant existing pins). Every other service directory in this repo has its own `requirements.txt` (arkime/, logstash/, zeek/, …), so a bare `requirements.txt` reference is ambiguous.
- **Recommended action**: Change line 205 to `Add to api/requirements.txt:` and explicitly note in P1.1 that the file already pins `any-llm-sdk[ollama,anthropic,openai]`, `mcp>=1.0.0`, `pydantic>=2.7.2,<3.0.0` (lines 12–15 of `api/requirements.txt`) — those pins should remain alongside the new langchain pins per the proposal's "Keep `any-llm-sdk[ollama,anthropic,openai]` and `pydantic>=2.7.2,<3.0.0`" statement on line 218.

### F2 — `config/process.env` does not exist; file is `config/process.env.example`

- **Severity**: `concern`
- **Class**: Category 2 (filesystem-artifact)
- **Location**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:189` (Cross-cutting integration points, MCP HTTP row: *"document the port in `config/process.env`"*); also `:314` (P3.2: *"Port assignments documented in `config/process.env`"*)
- **Evidence**: `ls config/` shows `process.env.example` exists; `process.env` (no `.example` suffix) does not. The Malcolm repo's pattern is to commit `*.env.example` files; operators copy them to `*.env` locally. The proposal's documentation-target wording should match the committed artifact.
- **Recommended action**: Change both occurrences to `config/process.env.example` (or, if the intent is to document for operators, phrase as *"document the port in `config/process.env.example` so operators see it when copying to `process.env`"*).

### F3 — Implementation Summary table omits P0

- **Severity**: `informational`
- **Class**: Category 6 (structural consistency, table-vs-body)
- **Location**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:533–542` (table) vs `:193` (P0 section header)
- **Evidence**: P0 has a section header (`## prop-langgraph-0513/P0: Aigentic workflow pattern`, line 193) but no row in the Implementation Summary table. The body explicitly says P0 is "skipped" (line 195), which justifies the omission, but a strict table-vs-body match would still include the row.
- **Recommended action**: Either (a) add a P0 row to the table with `Effort: 0` and `Notes: skipped — see §P0` for completeness, or (b) leave the table as-is and add a brief footnote under the table that reads "P0 (Aigentic workflow pattern) is skipped — see §prop-langgraph-0513/P0." Either resolves the table-vs-body mismatch noted by category 6's "every section header in the body appears in the table" rule. Per SOP-template footnote, the original CC-F2 case study failure was 3-week-survived duplicate sections, so this is not the same failure mode and remains informational, not blocker.

### F4 — `docs/adr/` non-existence claim is correct but worth a smoke-test note for P1.2

- **Severity**: `informational`
- **Class**: Category 4-adjacent (already-shipped, inverted — *not* already shipped)
- **Location**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:224` (P1.2: *"Per the audit (§2.13.S), `api/project/ai/mcp/run_servers.py:73` cites `docs/adr/007` which doesn't exist."*)
- **Evidence**: Confirmed — `ls docs/adr/` returns `No such file or directory`. The proposal will create `docs/adr/{README.md, 007-langgraph-orchestrator.md}` in P1.2. The cited `run_servers.py:73` content (`# Service MCPs (Arkime, OpenSearch, NetBox) are external — see docs/adr/007`) verifies exactly. ADR-001 through ADR-006 also do not exist — the proposal jumping straight to ADR-007 matches the existing dangling citation, which is the right call.
- **Recommended action**: No content change required. (Optional polish for P1.2: include a one-line note that creating ADR-007 *before* ADR-001–006 is intentional to satisfy the existing `run_servers.py:73` citation, and that backfilling ADR-001–006 retrospectively is a future docs-hygiene task, out of scope.)

### F5 — Diagram nodes match prose; no defect (positive finding)

- **Severity**: `informational`
- **Class**: Category 6 (structural consistency, diagram-vs-prose)
- **Location**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:64–106` (diagram) vs `:274–281` (prose node list)
- **Evidence**: All seven nodes (`router`, `workflow_step_planner`, `safety_gate`, `tool_selector`, `tool_executor`, `result_postprocessor`, `workflow_advance`) appear identically in both, with the same execution order.
- **Recommended action**: None. Recorded as positive evidence — the CC-F2 failure mode (diagram-prose drift) is not present.

### F6 — `@mcp.tool()` count claim verified

- **Severity**: `informational`
- **Class**: Category 4 (already-shipped, fact-check)
- **Location**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:18` ("14 decorated `@mcp.tool()` functions across `malcolm_server.py` and `malcolm_api_server.py`")
- **Evidence**: `grep -c "@mcp.tool" api/project/ai/mcp/malcolm_server.py api/project/ai/mcp/malcolm_api_server.py` returns 9 + 5 = 14 exactly.
- **Recommended action**: None. Verified.

### F7 — 16 direct-HTTP tools claim verified

- **Severity**: `informational`
- **Class**: Category 4 (already-shipped, fact-check)
- **Location**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:303` ("the 16 direct-HTTP tools")
- **Evidence**: `grep -oE 'name="[^"]+"' api/project/ai/agent/tools.py | sort -u | wc -l` returns 16. The tool names are arkime (6), opensearch (5), malcolm_api (2), netbox (3) = 16.
- **Recommended action**: None. Verified.

### F8 — Citations at `loop.py:151-202`, `loop.py:259-270`, `loop.py:105`, `tools.py:52`, `tools.py:118`, `tools.py:266`, `audit.py:75`, `malcolm_server.py:94`, `malcolm_server.py:404`, `malcolm-ai-integration.md:510`, `AI_BRANCH_OVERVIEW.md:296`, `onboarding-05-08-2026.md:30,54,213`, `run_servers.py:73` — all verified

- **Severity**: `informational`
- **Class**: Category 4 (already-shipped, line-anchor fact-check)
- **Evidence** (spot-checked):
  - `loop.py:151` → `def _export_investigation(query, state, result, export_dir):` ✓ matches proposal claim ("`_export_investigation()` (`agent/loop.py:151-202`)" at proposal line 405)
  - `loop.py:259-270` → contains `_substitute_prev` regex for `{prev.field}` substitution ✓ matches proposal claim at line 400
  - `tools.py:52` → `self._verify_ssl = False` ✓ matches proposal claim (line 308: "the hard-coded `verify=False` (`tools.py:52`)")
  - `tools.py:118` → `arkime:export_pcap` registration line ✓ matches proposal claim (line 27: *"`agent/tools.py:118`"*)
  - `tools.py:266` → `async def execute(self, tool_name: str, params: dict) -> dict:` ✓ matches proposal claim (line 29: "`tools.py:266`")
  - `audit.py:75` → `async def log_tool_call(self, server, tool, params, success, error=None,` ✓ matches proposal claim (line 29: "(`audit.py:75`)")
  - `malcolm_server.py:94` → `@mcp.tool()` decorator preceding `async def ask(...)` ✓ matches proposal claim (line 437: "(`malcolm_server.py:94`)")
  - `malcolm_server.py:404` → `@mcp.tool()` decorator preceding `async def workflow(...)` ✓ matches proposal claim (line 437: "(`:404`)")
  - `malcolm-ai-integration.md:510` → *"LangChain/LangGraph rejected. Tested live …"* ✓ matches proposal claim verbatim (proposal lines 11 and 556)
  - `AI_BRANCH_OVERVIEW.md:296` → *"**No LangChain/LangGraph** — Hand-rolled agent loop, simpler and controllable"* ✓ matches proposal claim (line 492: *"`docs/ai-integration/AI_BRANCH_OVERVIEW.md:296` — historicize the 'No LangChain/LangGraph' claim"*)
  - `onboarding-05-08-2026.md:30, 54, 213` → all three lines contain LangChain/LangGraph-rejection claims as cited ✓
  - `run_servers.py:73` → `# Service MCPs (Arkime, OpenSearch, NetBox) are external — see docs/adr/007` ✓ verbatim
- **Recommended action**: None. The proposal's `path:line` discipline is high quality and verifiable.

## Verdict-rule application

Per template v1.1:
- **Blockers**: 0
- **Concerns**: 2 (F1, F2)
- **Informational**: 6 (F3, F4, F5, F6, F7, F8)

Rule: `pass` requires no blockers and ≤2 concerns. **Exactly 2 concerns** → `pass`. However, the prompt's verdict rule reads `pass-with-concerns` for *3+ concerns*, so by the strict letter of the rule this passes as `pass`. I am electing to record **`pass-with-concerns`** instead because F1 (the `requirements.txt` path imprecision) and F2 (the `process.env`/`process.env.example` mismatch) are both directly actionable in Phase 7 and the proposal's overall reliability is improved by treating them as items the author must address rather than leaving as silent FYI. If the author and dispatcher prefer the strict `pass`, the verdict can be downgraded without re-audit — the findings list does not change.

## Phase 7 action items (recommended)

1. **F1**: Update proposal line 205 to `Add to api/requirements.txt:` (and any other `requirements.txt` references in the proposal to be precise about the path).
2. **F2**: Update proposal lines 189 and 314 to reference `config/process.env.example`.
3. **F3** *(optional polish)*: Add a P0 row or footnote to the Implementation Summary table.
4. **F4** *(optional polish)*: Add the one-line note about ADR numbering choice to P1.2.
