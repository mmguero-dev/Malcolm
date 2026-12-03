---
title: "Review: Iteration 1 — Tools and Audit (round 1, superseded)"
type: note
permalink: prop-langgraph-0513/planning/m2-tools-safety-workflow/review-iteration-1-tools-and-audit-r1
tags: [planning-review, iteration-review, milestone-2, superseded]
---

**Superseded by:** [review-iteration-1-tools-and-audit.md](review-iteration-1-tools-and-audit.md) (round 2, 2026-05-26 — iteration revised to address Round 1 required findings: audit-doc path corrections, `agent/connections.py` → `connections.py` path fix, stdio/HTTP current-state correction, env-var name fix; plus recommended fixes: Blocks tightening, lifecycle clarification, R-mcp-structured-content survey, redaction-by-composition, fixture strategy, error-path test group, structural-enforcement test group).

# Review: Iteration 1 — Tools and Audit

**Milestone:** M2 — tools-safety-workflow
**Reviewed:** 2026-05-26
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

Iteration 1 is a well-scoped, vertically-sliced slice of P3 (tools + audit) with strong issue-level specificity, a clean DAG, and an unusually thorough documentation preamble (rare among the initiative's iteration files to date). The principal concerns are factual: (1) the iteration twice describes `mcp/run_servers.py` as "stdio only" when the current code at `api/project/ai/mcp/run_servers.py:84` already exposes only `streamable_http_app()` (no stdio binding) — the proposal inherits this mis-statement of current state at L316-L319 and the iteration carries it forward; (2) the iteration references `agent/connections.py`, but the file is actually at `api/project/ai/connections.py` (no `agent/` directory in that path), matching the same path-correction pattern the 2026-05-26 milestone-index entry called out for the YAML config dirs; (3) the `audit-report §2.4 / §2.8 / §2.13.R` citations point at `prop-langgraph-0513/audit-report.md`, but those sections don't exist there — they live in `docs/ai-integration/onboarding-05-08-2026.md` (the actual "audit" the proposal references). None of these block execution; all are surface-level corrections to the iteration file. No hard signals fire on sizing, OQs, IDs, dependencies, or vertical slicing.

## Goal Coverage

The iteration goal has six clauses; mapping:

| Clause | Issue(s) |
|---|---|
| 16 direct-HTTP tools migrated to `@tool` decorators | M2-I1-01 |
| Audit `§2.4` SSL-verify and NetBox-token fixes applied | M2-I1-01 (embedded) |
| `mcp/run_servers.py` exposes both stdio and streamable-HTTP transports | M2-I1-02 |
| `agent/mcp_client.py` builds `MultiServerMCPClient` returning tools | M2-I1-03 |
| Every tool wrapped by `AuditedTool` factory; pagination middleware + `core:next_page` | M2-I1-04, M2-I1-05 |
| `tests/test_tools.py` proves audit-entry-per-call + paginated-cursor-on-large-response | M2-I1-06 |

100% rule holds across the six issues; no gap, no overlap. One subtle observation: the goal sentence says "all 16 direct-HTTP tools migrated" and M2-I1-01 says "the 16-tool count must match exactly" — but the audit-report's F7 verified exactly 16 direct-HTTP tools at SHA `5284be80`, so this is a true count and not an estimate. Good.

Mid-coverage observation: the iteration completion criterion mentions "trace spans (M1-I2-05) showing per-tool execution" in the manual smoke. M1-I2-05's OTel exporter writes `malcolm_ai_traces-*`; the iteration doesn't define any new tracing surface, only consumes the existing one. The smoke is appropriately scoped (an exercise of M1 output, not a new M2 deliverable).

## Issue Quality

Issue quality is high throughout; each issue names target files, function signatures, and traces back to a specific proposal anchor with line numbers. INVEST notes per issue:

- **M2-I1-01** — clear and concrete; names the SSL-off line (`tools.py:52` — verified on disk at HEAD, comment matches the audit finding), the NetBox dead-code, the factory entry-point (`build_direct_tools() -> list[StructuredTool]`), and the JSON-shape preservation contract. The "do not introduce new tool families" guardrail is appropriate. One small ambiguity: the env-var name in the description is `OPENSEARCH_VERIFY_SSL` but `connections.py:17-18` shows the **Python constant** is `OPENSEARCH_VERIFY_SSL` while the **actual env var read** is `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION`. The iteration should clarify whether the env-var name to honor is the existing `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION` (consistent with current code and `mcp/run_servers.py:31`) or a new `OPENSEARCH_VERIFY_SSL` env-var (which would itself be a behavior change beyond simply "respect the env var").

- **M2-I1-02** — clear. Names default ports (`malcolm` 8085, `malcolm-api` 8088), env-var names, and the additive nature of the change. **Factual issue:** the description says "register both stdio (existing) and streamable-HTTP (new)" — but the current `run_servers.py:70-91` already only registers streamable-HTTP (via `mod.mcp.streamable_http_app()`), not stdio. There is no stdio binding to preserve. Two interpretations are possible: (a) the proposal/iteration mean to **add** stdio as a new transport, in which case "(existing)" should become "(new for non-localhost external MCP clients)"; or (b) the current HTTP-only registration is itself the satisfied half of P3.2 and the iteration's "extension" is unnecessary because the work is already done. Resolve this ambiguity in the description. The ports cited (8085, 8088) already match the constants in `run_servers.py:71-72`, which suggests the issue may collapse to a no-op or a documentation-only change.

- **M2-I1-03** — clear. Names `tool_name_prefix=True`, the prefix mapping (`malcolm_*`, `malcolm_api_*`), and the same-shape contract with `build_direct_tools()`. Notes correctly flag that `tool_name_prefix=True` is non-default. One minor question: the issue says "instantiate a `MultiServerMCPClient`" but doesn't specify whether it is instantiated once at module import (singleton) or once per `build_mcp_tools()` call. The latter is wasteful (HTTP handshake per call); the former requires reasoning about whether the underlying MCP server processes are up by the time the LangGraph process imports `mcp_client.py`. Recommend the issue specify the singleton-with-lazy-init pattern explicitly.

- **M2-I1-04** — clear and concrete. Names `_PAGE_SIZE=50` (matches legacy), the cursor scheme (UUID4 + deterministic prefix from tool name + thread_id), the in-place advance through the reducer rather than re-fetch, and the `core:next_page` tool surface. The cross-reference to M3-P7.1 (14-query benchmark performance gate) anchors the "non-negotiable" framing. Excellent issue.

- **M2-I1-05** — clear; the "single registration path" contract is the core value proposition and the issue correctly names a lint-or-test enforcement mechanism. Reuses the existing `audit.py:75` redaction list, which is the right move (verified — `audit.py:75` is `async def log_tool_call(self, server, tool, params, success, ...)`; the redaction logic lives in `audit.py:30-56`'s `log()` method). One small request: explicitly enumerate the redaction-list fields (or quote the existing `audit.py` definition) so the wrapper author isn't guessing — e.g., are `auth`, `password`, `token`, `api_key`, `cookie` all in scope? The current code's behavior should be the literal contract.

- **M2-I1-06** — clear and well-bounded. The test enumeration (a)-(d) is concrete. The deliberate exclusion of the broken `tests/test_integration.py` external-MCP fixture (audit §2.13.R) is the right call. Reuse of M1-I2-03/M1-I2-07 fixture patterns is a good economy. One refinement: the test for "for every tool returned by `build_all_tools()`" implies dynamic-discovery iteration over 16+N (MCP) tools. Some tools take required positional args that don't have sensible default invocations (e.g., `arkime:hunt_create` needs `search_text`); the issue should specify whether the test passes empty/dummy params and asserts audit-entry-shape only, or invokes each tool with a hand-curated minimal-valid-arg set. The former is simpler and adequate; the latter is more thorough.

## Dependency Analysis

Declared edges:

| From | To | Note |
|---|---|---|
| M1-I1-01 | M2-I1-01 | `langchain-core` dep needed for `@tool`/`StructuredTool` |
| M1-I1-04 | M2-I1-01 | `AgentState` for `injected_state` typing on tools |
| M1-I1-01 | M2-I1-02 | `langchain-mcp-adapters` dep (used by I1-03; transitively by transport selection) |
| M2-I1-02 | M2-I1-03 | HTTP transport must be running before `MultiServerMCPClient` can connect |
| M1-I1-04 | M2-I1-04 | `state.paged_handle` schema lives in `AgentState` |
| M2-I1-01 | M2-I1-05 | Direct tools must exist before they can be wrapped |
| M2-I1-03 | M2-I1-05 | MCP tools must exist before they can be wrapped |
| M2-I1-04 | M2-I1-05 | Pagination wrapper composes with audit wrapper |
| M1-I1-06 | M2-I1-05 | Audit reducer must exist for the wrapper to call it |
| M2-I1-05 | M2-I1-06 | Tests gate on the full registration pipeline |

Internal graph:
```
M2-I1-01 ─┐
M2-I1-02 ─→ M2-I1-03 ─┤
M2-I1-04 ─────────────┴→ M2-I1-05 ─→ M2-I1-06
```

No circular dependencies. No false dependencies. **Forward-edge completeness check** (the systematic issue from M1-I2): M2-I1-01 declares `Blocks: M2-I1-05, M2-I1-06` — verify forward to M2-I1-05 (correct), but M2-I1-06's `Blocked by: M2-I1-05` only goes through I1-05, so the forward edge from I1-01 → I1-06 is over-declared (I1-06 is not directly blocked by I1-01; it's transitively blocked through I1-05). Recommend tightening M2-I1-01's `Blocks` to just `M2-I1-05` (transitive blocks via I1-05). Same observation for M2-I1-03 (declared `Blocks: M2-I1-05, M2-I1-06`) and M2-I1-04 (declared `Blocks: M2-I1-05, M2-I1-06`). This is a minor hygiene issue, not a correctness one — the `Blocked by` edges are the operative scheduling signal.

**Cross-iteration:** M2-I1 declares no edges into M2-I2 (this iteration ships infrastructure; I2 consumes via `build_all_tools()`). The M2-I2 review will verify that M2-I2-* issues correctly declare blocked-by on M2-I1-05 (the public entry point) and not on internal I1 issues.

## Effort Assessment

Per-issue:
- **M2-I1-01** L (1-3 days) — Rewriting 16 tools' `@tool` decorators + JSON-shape preservation + two embedded audit fixes is genuinely L. The sizing-rationale block defends this (SPIDR per-tool would create 16 micro-PRs). Concur.
- **M2-I1-02** S (1-4 hr) — If the proposal's "extend with HTTP" framing is correct, ~4h is reasonable. If the current HTTP-only state is sufficient and the issue collapses to a documentation-only change (env-var name in `process.env.example`), this drops to 1-2h. See Issue Quality concern.
- **M2-I1-03** S (1-4 hr) — `MultiServerMCPClient` instantiation + `get_tools()` + prefix config + return list. Reasonable; tight at upper bound if singleton-vs-per-call decision adds an hour.
- **M2-I1-04** M (4-8 hr) — Pagination wrapper with cursor scheme + reducer-based handle advance + `core:next_page` tool. Reasonable.
- **M2-I1-05** M (4-8 hr) — `audit_wrap()` + `build_all_tools()` orchestration + the lint-or-test enforcement of "single registration path". Reasonable; the enforcement test could push toward 8h.
- **M2-I1-06** M (4-8 hr) — Four test groups (a)-(d) against a `MemorySaver`-backed graph + stub MCP server. Reasonable.

Sum at lower bound: L(8h) + S(1h) + S(1h) + M(4h) + M(4h) + M(4h) = **22h ≈ 2.8d**.
Sum at upper bound: L(24h) + S(4h) + S(4h) + M(8h) + M(8h) + M(8h) = **56h ≈ 7d**.

Iteration header says `~20-32h (~2.5-4 calendar days)`. The lower bound matches; the upper bound (32h ≈ 4d) is below the full upper sum (56h). The header's "conservative end of the envelope" framing is honest if the writer intends to bias toward the lower-mid range. **Header is internally consistent at the low end and slightly optimistic at the high end** — a minor refinement, not a blocker. The proposal's P3 allocation is ~2.5d, which this iteration overshoots by ~0.3-1.5d in honest terms. Consistent with the M1 effort-drift pattern (per-iteration sums tend to be ~30-50% above proposal-allocation; recorded in M1 milestone review).

## Ordering

Implied execution order:
```
M2-I1-01 (parallel start, longest path)
M2-I1-02 → M2-I1-03 (parallel branch)
M2-I1-04 (parallel start)
            ↓
         M2-I1-05 (waits on 01, 03, 04)
            ↓
         M2-I1-06
```

For a solo developer:
1. Start M2-I1-01 first (longest L issue, sets the StructuredTool shape contract).
2. Start M2-I1-02 in parallel (small; resolves the stdio-vs-HTTP ambiguity early, which may inform whether M2-I1-03's `MultiServerMCPClient` URL is unchanged).
3. M2-I1-04 can start any time after M1 lands (depends only on `state.paged_handle`).
4. M2-I1-03 after M2-I1-02.
5. M2-I1-05 once 01, 03, 04 are merged.
6. M2-I1-06 last.

No reordering required. Parallelism is naturally limited by solo execution; the DAG accommodates an efficient sequencing.

## Risks

1. **R-current-state-mis-statement (M2-I1-02).** The iteration believes `run_servers.py` is stdio-only; the file at HEAD is HTTP-only. If the developer reads the iteration literally, they may add stdio binding **as a new requirement** (and break external Claude Desktop / Cursor users if the proposal's claim that stdio remains was load-bearing on those clients). If the developer reads the code first, they may correctly conclude P3.2 is mostly done and the iteration over-scopes. Resolve the ambiguity in the iteration before execution.

2. **R-env-var-naming (M2-I1-01).** The iteration says `OPENSEARCH_VERIFY_SSL` but the existing env-var is `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION` (read at `connections.py:18`). A literal read of the iteration's env-var name would introduce a **new** env var alongside the existing one, fragmenting the SSL-verify configuration surface. Almost certainly the intent is to honor the existing `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION`. Tighten the description.

3. **R-MCP-port-collision (M2-I1-02).** Ports 8085/8088 — verified in `run_servers.py` constants and in `DEFAULTS` block (lines 27-44) — are the same ports the file already uses. So no NEW collision risk. (The iteration's "planning scan of the current registration" Notes is accurate.) Low risk.

4. **R-tool-name-prefix-collision (M2-I1-03).** The iteration correctly cites `tool_name_prefix=True` to avoid collision with direct-tool names. Worth double-checking that no MCP server tool, once prefixed, collides with a direct-tool name (e.g., `malcolm_api_<something>` matching `opensearch:something` — unlikely given the `:` vs `_` separator, but worth an assertion in M2-I1-06's tests).

5. **R-redaction-list-drift (M2-I1-05).** The "reuse the existing redaction list from `audit.py:75`" framing requires the new `audit_wrap()` to either (a) call the existing `log_tool_call` shape directly, or (b) duplicate the redaction list inline. (b) creates drift risk if the existing list is updated. Prefer (a); the issue should specify.

6. **R-MCP-structured-content (proposal R-mcp-structured-content).** Per the proposal's Risks block, `langchain-mcp-adapters` issue #283 may strip structured tool results. The iteration doesn't mention this risk in M2-I1-03 Notes. If any of today's MCP tools depend on `structuredContent`, the migration regresses. Recommend a one-line Notes addition flagging the dependency on the per-tool survey the proposal mandates for P3.

7. **R-tool-iteration-coverage (M2-I1-06).** The test "for every tool returned by `build_all_tools()`" requires each tool to be invocable with a fixture state and minimal valid args. Tools like `arkime:hunt_create` (verified at `agent/tools.py:L129-L140`) need at minimum `search_text`. The test fixture set must be designed; flag as the most likely source of M2-I1-06 effort drift.

## Missing Issues

- **Process-env-example diff verification.** M2-I1-02 says "Document the env vars in `config/process.env.example` alongside the existing MCP env vars" — but there is no separate verification or smoke. Fold into M2-I1-02 done criteria (one-line check that the file diff lands).
- **Tool registry path-of-record check.** The "single registration path" enforcement in M2-I1-05 should be lint-or-test-checkable. M2-I1-06 covers the runtime side (every tool produces an audit entry) but not the structural side (no module other than `tools_registry.py` exposes a `StructuredTool` to the graph). Recommend either a unit test that imports `agent.graph` and asserts every node-bound tool went through `audit_wrap`, OR a `ruff`/`grep`-based linter rule in CI. Fold into M2-I1-05 done criteria.
- **R-mcp-structured-content survey.** Per the proposal's Risks table, "for any tool that genuinely depends on `structuredContent`, document the limitation". This isn't a separate issue today; could be folded into M2-I1-03 Notes or made an explicit one-line subtask in the iteration's completion criteria.
- **`AuditedTool` failure-path test.** M2-I1-06 enumerates `outcome=success` tests; the audit entry shape includes `outcome=error` / `outcome=interrupted`. Recommend adding a `(e)` group testing the error path (a tool that raises produces an audit entry with `outcome=error`).

None of these are blocking; they are refinements.

## OQ Bidirectional Linkage Check

This iteration has **no** issues with OQ references — confirmed by inspection of all six `Open Questions: —` lines.

OQ index (`open-questions/index.md`) shows zero active OQs and six resolved OQs (OQ-001 through OQ-006). No OQ file's `blocks-issues` frontmatter could refer to an M2-I1-* issue, because (per the author's verification) M2-I1 raised no OQs and the resolved OQs target M2-I2 (OQ-004 → M2-I2-02; OQ-005 → M2-I2-05) or other milestones.

**Result: n/a — no OQ refs in this iteration.** PASS (no mismatch possible).

## Label Compliance

Labels used:
- `langgraph` ✓ (initiative-specific, in `labels.md`)
- `security` ✓ (generic)
- `infrastructure` ✓ (generic)
- `mcp` ✓ (initiative-specific)
- `configuration` ✓ (generic)
- `integration` ✓ (generic)
- `audit` ✓ (initiative-specific)
- `testing` ✓ (generic)

All eight distinct labels are defined in `labels.md`. No unknown labels. **PASS.**

## Issue ID Integrity

IDs used: M2-I1-01, M2-I1-02, M2-I1-03, M2-I1-04, M2-I1-05, M2-I1-06.

- Format conforms to `M<X>-I<N>-<seq>`. ✓
- Sequence is contiguous, 01-06, no gaps. ✓
- No duplicates within iteration. ✓
- Disjoint from M2-I2-* (which uses 01-08 per milestone-index). ✓

**PASS.**

## Sizing Assessment

- **Issue count:** 6 (target 6-10). **PASS** at lower bound.
- **Granularity outliers (8/80 strict-reading):**
  - L (1-3 days = 8h-24h): M2-I1-01. Within 8/80.
  - M (4-8h): M2-I1-04, M2-I1-05, M2-I1-06. Within 8/80 at upper edge.
  - S (1-4h): M2-I1-02, M2-I1-03. **Below 8h floor strictly.** Same pattern as M1-I1 and M1-I2 (intentional below-8h work packages whose merger would harm reviewability). The frontmatter `sizing-rationale:` block explicitly addresses this with the language "both are focused single-file changes consistent with the initiative-wide S-issue pattern." **Disposition: plausible** per § 3 escape hatch.
- **Vertical slicing:** **PASS.** The iteration name "Tools and Audit" names two coupled outcomes (a working tool registry; audit-everywhere). The deliverables (16 migrated tools, MCP client wired, pagination, AuditedTool wrapping, integration test) constitute a vertically-sliced "tool layer is complete and audited" outcome, not a horizontal "schema layer" or "API layer" split.
- **Noun test:** Issue names lead with verbs ("Migrate", "Add", "Implement", "AuditedTool factory + ...", "...tests"). M2-I1-04 ("Pagination middleware + `core:next_page` tool") and M2-I1-05 ("`AuditedTool` factory + mandatory tool-registration pipeline") are noun-led. The others lead with a verb but name the outcome immediately after (Migrate **tools**; Add **MCP HTTP transport**; Implement **MultiServerMCPClient wiring**). Acceptable in practice; consistent with the initiative-wide pattern. **Soft pass** matching the M1 disposition.
- **`sizing-rationale:` entries:** Frontmatter block scalar (lines 7-18) addresses both the L outlier (M2-I1-01) and the two below-8h-floor S issues (M2-I1-02, M2-I1-03). The content is consistent with sizing-heuristics.md § 3 format (frontmatter, not body section — better than M1-I1's original body-section pattern). **Disposition: plausible.**

Net: sizing is healthy. No hard signal fires.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **Yes.** The `## Documentation references consulted during planning` section (lines 33-47) lists 12 references. The separate `## Proposal anchors` block (lines 49-56) lists 6 more anchored permalinks to proposal sub-sections. This is the strongest doc-references preamble in the initiative to date — substantially exceeds the M1-I1/I2 baseline.

- **Reference inventory:**
  - **Preamble (12 references):** all carry a SHA prefix `github.inl.gov:SMART/malcolm@5284be80:` and target either the upstream proposal at specific line ranges or in-repo source files (`agent/tools.py`, `agent/connections.py`, `mcp/run_servers.py`, `audit.py`, the audit-report.md). Two are external (LangChain custom_tools docs, langchain-mcp-adapters GitHub) with `retrieved 2026-05-21` date stamps. **All 12 anchored or retrieval-dated.**
  - **Proposal anchors (6 references):** all SHA-anchored at `5284be80` with explicit line ranges (`L305-L314`, `L316-L319`, `L320-L325`, `L326-L334`, `L335-L338`, `L339-L347`). **All 6 anchored.**
  - **Per-issue Notes references:**
    - M2-I1-01 Notes: proposal `L305-L314` (anchored), proposal `L185-L193` (anchored), audit-report §2.4 (SHA-anchored but no line range)
    - M2-I1-02 Notes: proposal `L316-L319` (anchored), `mcp/run_servers.py:L70-L100` (anchored)
    - M2-I1-03 Notes: proposal `L320-L325` (anchored)
    - M2-I1-04 Notes: proposal `L326-L334` (anchored), R2 §5 prior-art synthesis (named but not directly linked in Notes; covered in preamble)
    - M2-I1-05 Notes: proposal `L335-L338` (anchored), audit-report §2.8 (SHA-anchored but no line range), `audit.py:L75` (anchored)
    - M2-I1-06 Notes: proposal `L339-L347` (anchored), audit §2.13.R (SHA-anchored but no line range)
  - **Aggregate:** ~24 references total; all carry SHA or retrieval-date stamps. Three references (audit §2.4 in M2-I1-01, §2.8 in M2-I1-05, §2.13.R in M2-I1-06 and preamble) are SHA-anchored but **target the wrong document** — see below.

- **Unanchored references requiring revision:** None strictly unanchored. However, the **§2.4/§2.8/§2.13.R audit-report references resolve to a non-existent section** in the cited file:
  - The preamble cites these sections as living in `docs/ai-integration/proposals/prop-langgraph-0513/audit-report.md`.
  - `audit-report.md` has no §2.4, §2.8, or §2.13.R. Its top-level section "## 2." is "Filesystem-artifact overlap" (no sub-numbering past 2).
  - These section numbers exist in **`docs/ai-integration/onboarding-05-08-2026.md`** — verified §2.4 ("Tool registry & external service surface"), §2.8 ("MCP-security claims, point-by-point"), §2.13 ("Undocumented surface", which has sub-letters including .R = `tests/test_integration.py` external-MCP fixture).
  - The proposal itself (at the L312, L314, L337, L474 anchors cited) does refer to "audit §2.4 / §2.8 / §2.13.R" — but in the proposal context, "audit" canonically refers to `onboarding-05-08-2026.md` (the Part 2 Feature-by-Feature Audit), **not** the `audit-report.md` (which is the audit *of* the proposal). This is a target-path error in the iteration's preamble and Notes references — corrigible to:
    `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/onboarding-05-08-2026.md:L179` (§2.4)
    `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/onboarding-05-08-2026.md:L219` (§2.8)
    `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/onboarding-05-08-2026.md:L296` (§2.13.R)

- **High-impact spot-check results:**
  - **Proposal P3.1 (`L305-L314`):** verified — content exactly matches M2-I1-01's description (16 tools, `@tool`-decorated, name preservation, SSL-off fix at `tools.py:52`, NetBox token dead-code fix). **Resolves correctly.**
  - **Proposal P3.2 (`L316-L319`):** verified — content says "Extend `run_servers.py` to register both stdio and streamable-HTTP transports". **Resolves correctly to the proposal text**, but the proposal itself mis-states the current state (current code is HTTP-only, not stdio-only — see Risks #1).
  - **Proposal P3.4 (`L326-L334`):** verified — content matches M2-I1-04's pagination directives.
  - **`agent/tools.py:52`:** verified — `self._verify_ssl = False  # internal communication usually bypasses strict SSL for ease of deployment`. The audit finding (hard-coded `False`, ignores env var) is accurate; M2-I1-01's fix is correctly scoped.
  - **`mcp/run_servers.py:L70-L100`:** verified — covers the `SERVERS` registry and the `_start_server` function. Line 84 specifically calls `mod.mcp.streamable_http_app()`, confirming the current state is **HTTP-only**, not stdio-only. The iteration's claim "(stdio only; P3.2 extends)" is factually wrong (see Risks #1).
  - **`audit.py:L75`:** verified — `async def log_tool_call(self, server, tool, params, success, error=None, duration_ms=None):`. M2-I1-05's redaction-reuse claim correctly identifies this as the existing logger surface.
  - **`agent/connections.py`:** **path resolution fails.** The actual file is at `api/project/ai/connections.py` (no `agent/` directory in that path). The iteration's preamble entry references "HTTP auth env-var conventions (preserved by P3.1): `…api/project/ai/agent/connections.py`" — the SHA is correct but the path is wrong. The intended file (verified content matches the iteration's description) is at `api/project/ai/connections.py`.

- **Missing standard references:** None. The iteration touches the tool surface, MCP transport layer, audit logger, and pagination middleware — each has an anchored reference. The preamble's coverage is unusually complete.

- **Net documentation-references disposition:** The preamble is the **strongest in the initiative**, but three high-impact references resolve to wrong targets (audit-report.md sections that don't exist; `agent/connections.py` path that doesn't exist). The semantic content of the references is correct (the audit findings cited are real and verifiable in `onboarding-05-08-2026.md`; the env-var conventions are real and verifiable in `api/project/ai/connections.py`); only the cited paths/sections are off. Per the SOP's Documentation Review guidance, a SHA-anchored reference whose target doesn't resolve at the cited revision is functionally unanchored. **Soft warn → pass-with-concerns trigger.**

## Recommendations

The verdict can clear to `pass` after items 1-4 are addressed; items 5+ are optional refinements. Numbered list:

1. **(REQUIRED for `pass`)** Fix the three audit-report target-path errors. In the preamble and in M2-I1-01, M2-I1-05, M2-I1-06 Notes, change `prop-langgraph-0513/audit-report.md` to `onboarding-05-08-2026.md` for the §2.4 / §2.8 / §2.13.R citations, and add explicit line anchors (§2.4 → `L179`, §2.8 → `L219`, §2.13 → `L296`). The audit-report.md is the audit *of* the proposal, not the original audit; the original audit lives in `onboarding-05-08-2026.md` Part 2.

2. **(REQUIRED for `pass`)** Fix the `agent/connections.py` path in the preamble — the actual file is `api/project/ai/connections.py`. Same path-correction pattern caught during M2-cycles-defined OQ verification (the workflow YAML dirs).

3. **(REQUIRED for `pass`)** Resolve the stdio-vs-HTTP current-state ambiguity in M2-I1-02. Either (a) re-scope the issue to "register stdio (new) in addition to the already-existing streamable-HTTP transport" with explicit language that the HTTP half is already implemented, or (b) collapse to a documentation-only change (env-var docs in `config/process.env.example`) if HTTP-only is the actually-desired end state. The current "(stdio only; P3.2 extends)" wording will mislead the implementer. Cross-reference the proposal text at `L316-L319` and consider raising an OQ if the desired end-state is genuinely unclear.

4. **(REQUIRED for `pass`)** Disambiguate the SSL env-var name in M2-I1-01. The actual env-var read by `connections.py:18` is `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION`. The iteration says `OPENSEARCH_VERIFY_SSL` (which is the **Python constant** name, not the env-var name). Tighten the description: "respect the existing `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION` env var (read by `connections.py:OPENSEARCH_VERIFY_SSL`)".

5. **(Recommended)** Tighten M2-I1-05's redaction-list reuse contract. Specify whether the new `audit_wrap()` (a) calls the existing `audit.log_tool_call()` (preserving the redaction logic by composition) or (b) re-implements it inline. Prefer (a).

6. **(Recommended)** Tighten M2-I1-03's `MultiServerMCPClient` lifecycle. Specify singleton-with-lazy-init vs per-call instantiation. Add a one-sentence comment to the issue description.

7. **(Recommended)** Tighten M2-I1-06 by enumerating either (a) a hand-curated minimal-args fixture set for the 16+N tools or (b) a "audit-entry-shape-only" assertion against dummy args. The current "for every tool" framing under-specifies.

8. **(Recommended)** Add a `(e)` test group to M2-I1-06 covering the error-path audit-entry (`outcome=error`).

9. **(Recommended)** Tighten the iteration's `Blocks` over-declarations on M2-I1-01, M2-I1-03, M2-I1-04 — each declares `Blocks: M2-I1-05, M2-I1-06`, but I1-06 is only transitively blocked through I1-05. Remove `M2-I1-06` from those three `Blocks` lines for hygiene parity with the M1 forward-edge corrections.

10. **(Recommended)** Add a one-line Notes addition to M2-I1-03 flagging R-mcp-structured-content (proposal Risks block) and the per-tool survey the proposal mandates for tools that genuinely depend on `structuredContent`.

11. **(Optional)** Add a "single registration path" structural enforcement to M2-I1-05 done criteria — either a lint rule or a unit test that asserts no `StructuredTool` reaches the graph without flowing through `audit_wrap()`. The iteration's Notes mention this as desirable; promote to a checkbox.

12. **(Optional)** Header effort estimate (`~20-32h`) is honest at the low end but tight at the upper bound vs. the full per-issue upper sum (~56h). Either accept the conservative-end framing as deliberate, or widen the header to `~22-50h`. Not blocking.

**Final verdict: pass-with-concerns.** No hard signals fire (no OQ mismatch, no ID collisions, no circular deps, no goal-coverage gap, no sizing § 1 hard violation). The three target-path errors (audit-report sections, `agent/connections.py` path, stdio-only current state) are factual corrections to the iteration file — none of them require re-decomposing issues, re-estimating effort, or rewriting the DAG. Once recommendations 1-4 are applied, this iteration is ready to execute.
