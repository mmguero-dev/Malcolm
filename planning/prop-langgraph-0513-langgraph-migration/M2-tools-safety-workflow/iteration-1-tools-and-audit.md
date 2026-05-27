---
title: "Iteration 1: Tools and Audit"
type: note
permalink: prop-langgraph-0513/planning/m2-tools-safety-workflow/iteration-1-tools-and-audit
sop-version: 1.3
tags: [planning, milestone-2, iteration]
sizing-rationale: >
  Six issues — within the 6–10 per-iteration target. One L outlier
  (M2-I1-01) covers the 16-tool direct-HTTP `@tool` migration plus the
  audit §2.4 fixes (SSL-verify env-var wiring and NetBox token wiring); the
  noun test passes (the issue is "migrate the direct-tool surface"), and
  SPIDR splitting per-tool would create 16 micro-PRs with no independent
  review value. Two S-rated issues (M2-I1-02 MCP HTTP transport, M2-I1-03
  MultiServerMCPClient wiring) are below the strict 8h floor — both are
  focused single-file changes consistent with the initiative-wide
  S-issue pattern. Vertical slice: outcome is the complete tool layer
  (direct + MCP, paginated, audited) ready for the safety/HITL/workflow
  node bodies that I2 fills in.
---

# Iteration 1: Tools and Audit

**Milestone:** M2 — tools-safety-workflow
**Goal:** All 16 direct-HTTP tools migrated to LangChain `@tool` decorators with audit §2.4 SSL-verify and NetBox-token fixes applied; `mcp/run_servers.py` exposes both stdio and streamable-HTTP transports; `agent/mcp_client.py` builds a `MultiServerMCPClient` returning tools ready to merge with the direct list; every tool — direct or MCP-sourced — is wrapped by the `AuditedTool` factory; pagination middleware + `core:next_page` tool handle responses larger than `_PAGE_SIZE=50`; `tests/test_tools.py` proves (a) every registered tool appends an `AuditEntry` via the reducer on execution and (b) every large-response path produces a `next_page_cursor`.

**Estimated Effort:** ~20-32h (~2.5-4 calendar days at solo pace; proposal sizes P3 at ~2.5d, sum-of-issues lands at the conservative end of that envelope)

## Prerequisites

- M1 ready (or ready-with-override): `agent/state.py` with `audit_trail`, `paged_handle` fields and reducers; `compile_graph()` topology with the 7 stubbed nodes; `OpenSearchSaver` round-tripping; OTel `_bulk` exporter writing to `malcolm_ai_traces-*`.
- ADR-007 landed (M1-I1-02) — content-binding on I2-04 (R-override defensive routing) but referenced here only for the tool-registration audit contract.

## Documentation references consulted during planning

- Upstream proposal (binding for all P3 directives): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L301-L348`
- Proposal Risks section (R-mcp-structured-content drives MCP tool result shape preservation): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L558-L569`
- Proposal Cross-cutting integration points (tool surface preservation contract): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L185-L193`
- Proposal research notes — R2 synthesis (dep-pins for `langchain-mcp-adapters`, pagination gotcha 3 prior art): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/prop-langgraph-0513/research-notes/02-synthesis-and-boundary.md`
- Original audit §2.4 (SSL-off override, NetBox token dead-code) — note: the proposal calls this "the audit" and means the feature-by-feature audit in the onboarding document, NOT the `audit-report.md` (which is the audit *of the proposal*): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/onboarding-05-08-2026.md:L163`
- Original audit §2.8 (audit-every-MCP-tool-call — the gap P3.5 closes): `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/onboarding-05-08-2026.md:L219`
- Current direct-tool surface (16 tools, SSL-off line 52, NetBox dead code): `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/agent/tools.py`
- HTTP auth env-var conventions (preserved by P3.1): `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/connections.py`
- Current MCP server registration (already streamable-HTTP only at `5284be80`; P3.2 ADDS stdio alongside): `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/mcp/run_servers.py:L70-L100`
- Existing audit logger (audit §2.8 cite — `audit.py:75 → async def log_tool_call(...)`): `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/audit.py`
- LangChain `@tool` decorator + `StructuredTool` reference (external, retrieved 2026-05-21): `https://python.langchain.com/docs/how_to/custom_tools/`
- `langchain-mcp-adapters` `MultiServerMCPClient` reference (external, retrieved 2026-05-21): `https://github.com/langchain-ai/langchain-mcp-adapters`
- M1 state-field contracts consumed here (`state.audit_trail` reducer, `state.paged_handle`): M1 iteration 1 issue M1-I1-04 (top-level schema), M1-I1-06 (audit reducer)

## Proposal anchors

- P3.1 § Direct-HTTP tools migrated to `@tool` — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L305-L314`
- P3.2 § MCP streamable-HTTP transport — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L316-L319`
- P3.3 § `MultiServerMCPClient` wiring — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L320-L325`
- P3.4 § Pagination middleware — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L326-L334`
- P3.5 § `AuditedTool` factory — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L335-L338`
- P3 § Deliverables checklist — `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L339-L347`

## Issues

### M2-I1-01: Migrate 16 direct-HTTP tools to `@tool` decorators (with audit §2.4 fixes)

- **Description:** Rewrite `api/project/ai/agent/tools.py` so the 16 direct-HTTP tools (OpenSearch, Arkime, Malcolm-API, NetBox families) are exposed as LangChain `@tool`-decorated functions. Each tool: keeps its existing name (`opensearch:search`, `arkime:list_sessions`, ...) via `@tool(name="...")`; reads HTTP auth from env vars exactly as today via `agent/connections.py` (no behavioral change to the auth conventions); returns the same JSON shape today's `ToolRegistry.execute()` returns (proposal cross-cutting contract). Two embedded audit §2.4 fixes land in the same change: (a) replace the hard-coded `verify=False` at `tools.py:52` with respect-the-env-var behavior — read the existing `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION` env var (the convention used by `api/project/ai/connections.py:L17-L18`; the local Python constant is named `OPENSEARCH_VERIFY_SSL` but the env var read into it is `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION`). Default `false` for backwards compatibility, but the var is now honored — a follow-up proposal can flip the default. The same fix pattern applies to `ARKIME_SSL_CERTIFICATE_VERIFICATION` if any Arkime tool also hard-codes `verify=False`. (b) Wire `NETBOX_TOKEN` into the NetBox tools' Authorization header (currently read from env but never passed to a request — audit §2.4 dead-code finding). The new module exposes a `build_direct_tools() -> list[StructuredTool]` factory consumed by M2-I1-05's `AuditedTool` wrapper.
- **Labels:** `langgraph`, `security`, `infrastructure`
- **Effort:** L (1-3 days)
- **Blocks:** M2-I1-05
- **Blocked by:** M1-I1-01 (langchain-core dep), M1-I1-04 (AgentState — tools receive state via injected_state)
- **Open Questions:** —
- **Notes:** The audit findings are not optional clean-up — they ride with the migration per proposal P3.1's explicit "fixes" callouts. Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L305-L314` and audit §2.4 at `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/onboarding-05-08-2026.md:L163`. Preserve the existing tool-result JSON shapes — downstream callers in M3-P6.2 depend on them (proposal Cross-cutting integration points, `L185-L193`). Do **not** introduce new tool families here; the 16-tool count must match exactly.

### M2-I1-02: Add MCP stdio transport alongside the existing streamable-HTTP

- **Description:** **Current-state correction (verified 2026-05-26):** `api/project/ai/mcp/run_servers.py:84` already calls `mod.mcp.streamable_http_app()` — the current transport on both `malcolm` (port 8085) and `malcolm-api` (port 8088) is **streamable-HTTP only**. The proposal P3.2 text ("Extend ... to register both stdio and streamable-HTTP transports") is forward-looking: the end state requires both, but the work in M2-I1-02 is to **ADD stdio**, not extend an existing stdio binding. (The proposal and `audit-report.md:L37` both believed stdio was the existing transport — that was inaccurate at SHA `5284be80`; the iteration carries the correction.) Extend `run_servers.py` so both servers expose stdio transport in addition to the already-shipped HTTP transport. Stdio is the canonical transport for external Claude Desktop / Cursor users (HTTP is the in-compose transport that `MultiServerMCPClient` (M2-I1-03) will consume). The existing port constants (8085 / 8088) stay; the env-var overrides (`AI_MCP_MALCOLM_PORT`, `AI_MCP_MALCOLM_API_PORT` — see `run_servers.py:L99`) stay. New env vars are documented in `config/process.env.example` only if the stdio binding needs any (typically it doesn't — stdio is invoked directly by clients).
- **Labels:** `mcp`, `infrastructure`, `configuration`
- **Effort:** S (1-4 hr)
- **Blocks:** M2-I1-03
- **Blocked by:** M1-I1-01 (langchain-mcp-adapters dep)
- **Open Questions:** —
- **Notes:** The streamable-HTTP transport is what `MultiServerMCPClient` (M2-I1-03) consumes from the same-compose-stack LangGraph process — HTTP avoids spawning subprocesses per the proposal's P3.3 rationale; the **stdio transport added by this issue** is the canonical entry point for external Claude Desktop / Cursor users. Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L316-L319` and current registration shape at `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/mcp/run_servers.py:L70-L100` (line 84 is the HTTP-app call; stdio binding does not exist at `5284be80`). The proposal's "External Claude Desktop / Cursor users keep their stdio configuration unchanged" is a forward-looking claim about the post-M2 end state — at `5284be80` there is no stdio configuration to preserve. Document the stdio entry point (`python -m ai.mcp.run_servers --transport stdio`, or whatever invocation lands) in `config/process.env.example` and/or a README so external clients can connect after M2 lands.

### M2-I1-03: Implement `MultiServerMCPClient` wiring in `agent/mcp_client.py`

- **Description:** Create `api/project/ai/agent/mcp_client.py` exposing `build_mcp_tools() -> list[StructuredTool]`. Internals: instantiate a `MultiServerMCPClient` (from `langchain-mcp-adapters`) connecting to both MCP servers over **streamable-HTTP** (not stdio — the LangGraph process is in the same compose stack, where HTTP avoids subprocess spawning). Use a **module-level singleton with lazy init** for the client (instantiate once on first call to `build_mcp_tools()`; cache on a private module attribute) — per-call instantiation would re-handshake HTTP for every graph compile. Call `get_tools()`, set `tool_name_prefix=True` so MCP tool names get prefixed (`malcolm_ask`, `malcolm_api_list_fields`) — preventing collisions with direct-tool names like `opensearch:search`. The returned list is shaped identically to M2-I1-01's `build_direct_tools()` return so both can be merged by the `AuditedTool` factory consumer.
- **Labels:** `mcp`, `langgraph`, `integration`
- **Effort:** S (1-4 hr)
- **Blocks:** M2-I1-05
- **Blocked by:** M2-I1-02 (HTTP transport already shipped at `5284be80`; this blocker is on the documentation/config from I1-02 rather than a code dependency)
- **Open Questions:** —
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L320-L325`. The `tool_name_prefix=True` choice is non-default in `langchain-mcp-adapters` — must be set explicitly. Document the prefix mapping (which MCP server → which prefix) in a module docstring; future P6.2 (M3) callers re-bind these names when migrating Flask routes. **R-mcp-structured-content (proposal Risks):** `langchain-mcp-adapters` issue #283 may strip `structuredContent` from MCP tool responses. Before considering this issue complete, grep `api/project/ai/mcp/malcolm_server.py` and `api/project/ai/mcp/malcolm_api_server.py` for any tool whose return value is built via `structuredContent` (vs. plain string/dict text content); if any are found, pin the adapter version or document the limitation in M2-I1-06's tests. None of the current MCP tools are known to depend on `structuredContent`, but the survey is the contract M2 owes the proposal's risks table.

### M2-I1-04: Pagination middleware + `core:next_page` tool

- **Description:** Create `api/project/ai/agent/middleware/pagination.py` exposing `paginate(tool: StructuredTool) -> StructuredTool` — a wrapper that: (a) detects responses where `len(rows) > _PAGE_SIZE` (constant `_PAGE_SIZE=50`, matching the legacy `loop.py` pattern); (b) stores the full result on `state.paged_handle` keyed by a stable `cursor` (UUID4 with a deterministic prefix from tool name + thread_id for traceability); (c) returns only the first page plus a `next_page_cursor` field in the tool result JSON. Ship a new `core:next_page` tool (defined in `agent/middleware/pagination.py` or `agent/tools.py` — choose whichever keeps the module dependency direction clean) that takes a `cursor` argument, retrieves the next page from `state.paged_handle`, and updates the handle's "current position" in-place via the reducer (rather than re-fetching from the source). M2-I1-06 integration tests cover both the cursor emission and the next-page retrieval.
- **Labels:** `langgraph`, `audit`
- **Effort:** M (4-8 hr)
- **Blocks:** M2-I1-05
- **Blocked by:** M1-I1-04 (state.paged_handle schema)
- **Open Questions:** —
- **Notes:** Per proposal Risks section, neither LangGraph nor `langchain-mcp-adapters` provides auto-pagination — re-implementing the legacy loop's pattern is non-negotiable to preserve the 14-query benchmark performance gate (M3-P7.1). Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L326-L334` and R2 §5 prior-art synthesis. The `core:next_page` tool MUST also pass through the `AuditedTool` factory (M2-I1-05) so paginated retrieval is auditable.

### M2-I1-05: `AuditedTool` factory + mandatory tool-registration pipeline

- **Description:** Create `api/project/ai/agent/middleware/audit.py` exposing `audit_wrap(tool: StructuredTool) -> StructuredTool` — wraps any `StructuredTool` so that every invocation appends an `AuditEntry` to `state.audit_trail` via the reducer (M1-I1-06). **Redaction is reused by composition, not duplication**: the wrapper calls into the existing `audit.py` logger surface (`log_tool_call` at `audit.py:L75`; redaction logic at `audit.py:L30-L56`) rather than re-implementing the redaction list inline, so future updates to the redaction list propagate automatically. Entry fields appended to state: `tool_name`, `params` (post-redaction), `result_summary` (size + first-row keys; never the full payload), `timestamp`, `outcome` (`success` / `error` / `interrupted`), `thread_id`, `node_name` from the LangGraph callback context. Implement a single `build_all_tools(state) -> list[StructuredTool]` entry point in `agent/tools_registry.py` (new file) that calls `build_direct_tools()` (M2-I1-01) and `build_mcp_tools()` (M2-I1-03), pipes both through `paginate()` (M2-I1-04) and then through `audit_wrap()`, and returns the merged list. **This is the only public tool-registration path** — the compiled graph (M1-I2-04) binds tools exclusively via this function, so audit §2.8 ("audit every MCP tool call") closes by construction. The structural enforcement of "single registration path" lands as part of M2-I1-06's test set (see done criterion).
- **Labels:** `langgraph`, `audit`, `mcp`
- **Effort:** M (4-8 hr)
- **Blocks:** M2-I1-06
- **Blocked by:** M2-I1-01, M2-I1-03, M2-I1-04, M1-I1-06 (audit reducer)
- **Open Questions:** —
- **Notes:** Cite proposal anchor `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L335-L338` and audit §2.8 at `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/onboarding-05-08-2026.md:L219`. The "single registration path" contract is the actual closure of audit §2.8 — it is test-enforced in M2-I1-06's group (f): a unit test imports `agent.graph` (or the M1-I2-04 compile path), inspects every node-bound tool, and asserts each one has been wrapped by `audit_wrap` (detectable via a sentinel attribute the wrapper sets, e.g., `_audit_wrapped = True`).

### M2-I1-06: `tests/test_tools.py` — AuditedTool + pagination coverage

- **Description:** Create `api/project/ai/tests/test_tools.py`. Tests: (a) **AuditedTool success-path coverage** — for every tool returned by `build_all_tools()` (direct + MCP), invoking the tool with a fixture state and **minimal valid args** (see fixture strategy below) produces exactly one new `AuditEntry` with the expected `tool_name`, redacted params, and `outcome=success`; (b) **Pagination cursor emission** — invoking a direct tool that returns >50 rows produces a result with a `next_page_cursor` and populates `state.paged_handle`; (c) **`core:next_page` retrieval** — invoking `core:next_page` with the prior cursor returns the next page and advances the handle position; (d) **MCP prefix preservation** — MCP-sourced tools surface with `malcolm_` / `malcolm_api_` prefixes per `tool_name_prefix=True`; (e) **AuditedTool error-path coverage** — a tool that raises during invocation still produces exactly one `AuditEntry` with `outcome=error` and the error message captured in the entry (the wrapper must not swallow exceptions, only audit them); (f) **Single-registration-path structural enforcement** — import `agent.graph` (or M1-I2-04's `compile_graph()`), enumerate every node-bound tool, and assert each carries the `_audit_wrapped = True` sentinel set by `audit_wrap`. **Fixture strategy:** for group (a), use an `audit-entry-shape-only` assertion against a single hand-curated **minimal-valid-args** dict per tool family (one for OpenSearch, one for Arkime list/export/hunt, one for Malcolm-API, one for NetBox, etc.) — the test does not exercise tool *semantics*, only that the wrapper produces a correctly-shaped audit entry. Tools requiring specific args (e.g., `arkime:hunt_create` needs `search_text`; verified at `agent/tools.py:L129-L140`) get fixture entries; tools with empty params (e.g., `opensearch:list_indices` if such exists) get `{}`. Tests use a `MemorySaver`-backed graph and a stub MCP server (or `langchain_mcp_adapters`'s in-memory test harness) — the in-compose MCP HTTP transport (M2-I1-02) is exercised by a manual smoke check, **not** by these tests (audit §2.13.R: the broken `tests/test_integration.py` external-MCP fixture is explicitly out of scope; do not pattern off it).
- **Labels:** `langgraph`, `mcp`, `audit`, `testing`
- **Effort:** M (4-8 hr) — six test groups; the fixture-curation work for group (a) is the most likely effort sink.
- **Blocks:** —
- **Blocked by:** M2-I1-05
- **Open Questions:** —
- **Notes:** This is the iteration's *acceptance gate*. If the tests pass, the tool layer is complete and ready for I2 to fill in safety/HITL/workflow node bodies. Cite proposal P3 deliverables `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L339-L347` and audit §2.13.R at `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/onboarding-05-08-2026.md:L332` for the test-isolation note. Reuse the testing patterns established in M1-I2-03 and M1-I2-07 (fixtures, marker conventions).

## Iteration completion criteria

- [ ] All 6 issues closed.
- [ ] `agent/tools.py` rewrite + `agent/mcp_client.py` + `agent/middleware/pagination.py` + `agent/middleware/audit.py` + `agent/tools_registry.py` all exist; lint/type-check clean.
- [ ] `mcp/run_servers.py` registers both stdio and streamable-HTTP transports; `config/process.env.example` documents the new ports.
- [ ] `tests/test_tools.py` green: groups (a) success-path AuditedTool coverage, (b) pagination cursor emission, (c) `core:next_page` retrieval, (d) MCP prefix preservation, (e) error-path AuditedTool coverage, (f) single-registration-path structural enforcement all pass.
- [ ] Manual smoke: a graph invocation through the compiled M1 topology against the new tool registry produces (a) audit entries observable in `state.audit_trail`, (b) trace spans (M1-I2-05) showing per-tool execution, (c) a `next_page_cursor` round-trip for any tool returning >50 rows.
- [ ] Audit §2.4 fixes verified: the existing `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION` env var (read into the `OPENSEARCH_VERIFY_SSL` Python constant in `connections.py:L17-L18`) is honored by all OpenSearch tools; NetBox tools pass `NETBOX_TOKEN` in the Authorization header.
