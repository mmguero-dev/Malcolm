---
title: "Review: Iteration 1 — Tools and Audit"
type: note
permalink: prop-langgraph-0513/planning/m2-tools-safety-workflow/review-iteration-1-tools-and-audit
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 1 — Tools and Audit

**Milestone:** M2 — tools-safety-workflow
**Reviewed:** 2026-05-26
**Round:** 2
**Verdict:** pass

## Summary

Round 2 verifies that all four Round-1 REQUIRED-for-pass items land cleanly and that seven of the eight recommended items are applied without introducing regressions. The three audit-document target-path errors (§2.4, §2.8, §2.13.R) now correctly point to `onboarding-05-08-2026.md` at the verified line anchors L163 / L219 / L332; the `agent/connections.py` preamble path is corrected to `api/project/ai/connections.py`; the M2-I1-02 stdio/HTTP framing carries an explicit "current-state correction" callout that the work ADDS stdio (rather than extending an existing stdio binding); and the OpenSearch env-var name is now correctly identified as `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION` with a parenthetical clarifying the Python-constant-vs-env-var name. The single explicit Round-1 deferral (header effort estimate widening) is recorded as a known minor concern, not a blocker. No new issues surfaced during re-review of the 15 assessment dimensions. The iteration is ready for milestone review (Phase 6).

## Goal Coverage

Re-checked the six-clause goal mapping against the revised issues; mapping is unchanged from R1 and still 100% covered:

| Clause | Issue(s) |
|---|---|
| 16 direct-HTTP tools migrated to `@tool` decorators | M2-I1-01 |
| Audit §2.4 SSL-verify and NetBox-token fixes applied | M2-I1-01 (embedded) |
| `mcp/run_servers.py` exposes both stdio and streamable-HTTP transports | M2-I1-02 |
| `agent/mcp_client.py` builds `MultiServerMCPClient` returning tools | M2-I1-03 |
| Every tool wrapped by `AuditedTool` factory; pagination middleware + `core:next_page` | M2-I1-04, M2-I1-05 |
| `tests/test_tools.py` proves audit-entry-per-call + paginated-cursor-on-large-response | M2-I1-06 |

The added structural-enforcement test (M2-I1-06 group (f)) and error-path test (group (e)) tighten goal coverage rather than expanding it. The completion-criteria checklist (lines 122-127) now enumerates all six test groups (a-f), matching the issue body. No gap, no overlap.

## Issue Quality

Issue quality remains high and improved in three places relative to R1:

- **M2-I1-01** — env-var disambiguation is now explicit: "read the existing `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION` env var (the convention used by `api/project/ai/connections.py:L17-L18`; the local Python constant is named `OPENSEARCH_VERIFY_SSL` but the env var read into it is `OPENSEARCH_SSL_CERTIFICATE_VERIFICATION`)." Verified on disk at `connections.py:L17-L19` — matches. R1 concern resolved.

- **M2-I1-02** — the issue now opens with a "Current-state correction (verified 2026-05-26)" block that cites `run_servers.py:84` explicitly and frames the work as **adding** stdio alongside the already-shipped HTTP transport. The framing also flags that `audit-report.md:L37` and the proposal both inherited the inaccurate "stdio is current" belief. Verified on disk: `run_servers.py:84` is `app = mod.mcp.streamable_http_app()`, confirming HTTP-only. R1 concern resolved. (Minor residual: the "(stdio only; P3.2 extends)" wording from R1 has been fully replaced, but the issue body still uses "Extend `run_servers.py` so both servers expose stdio…" rather than "Add stdio bindings to `run_servers.py`…" — semantically equivalent given the correction block above it, so no further action.)

- **M2-I1-03** — lifecycle is now specified explicitly: "Use a **module-level singleton with lazy init** for the client (instantiate once on first call to `build_mcp_tools()`; cache on a private module attribute) — per-call instantiation would re-handshake HTTP for every graph compile." R1 recommendation #6 resolved.

- **M2-I1-03 Notes** — R-mcp-structured-content survey is now a named precondition in the Notes block, with explicit grep targets (`malcolm_server.py`, `malcolm_api_server.py`) and the documented escape hatch ("pin the adapter version or document the limitation in M2-I1-06's tests"). R1 recommendation #10 resolved.

- **M2-I1-05** — redaction-by-composition is now explicit: "**Redaction is reused by composition, not duplication**: the wrapper calls into the existing `audit.py` logger surface (`log_tool_call` at `audit.py:L75`; redaction logic at `audit.py:L30-L56`) rather than re-implementing the redaction list inline, so future updates to the redaction list propagate automatically." R1 recommendation #5 resolved.

- **M2-I1-06** — fixture strategy is now explicit ("audit-entry-shape-only against minimal-valid-args per tool family"); error-path test (group (e)) and single-registration-path structural enforcement (group (f)) are both added with concrete assertions (`outcome=error`, `_audit_wrapped = True` sentinel). R1 recommendations #7, #8, #11 resolved.

One small residual observation: M2-I1-01's Description line 62 uses the informal short form `agent/connections.py` once, but the canonical preamble entry (line 42) is correctly `api/project/ai/connections.py` and the same Description's audit-§2.4 fix block uses `api/project/ai/connections.py:L17-L18`. The informal shorthand is unambiguous in context and not load-bearing; no further revision needed.

## Dependency Analysis

R1's forward-edge-completeness hygiene recommendation (#9) is applied. Current Blocks declarations (verified):

| Issue | Blocks |
|---|---|
| M2-I1-01 | M2-I1-05 |
| M2-I1-02 | M2-I1-03 |
| M2-I1-03 | M2-I1-05 |
| M2-I1-04 | M2-I1-05 |
| M2-I1-05 | M2-I1-06 |
| M2-I1-06 | — |

The over-declarations (`Blocks: M2-I1-05, M2-I1-06` from R1) are tightened. The transitive chain `01/03/04 → 05 → 06` remains correct. No new false dependencies; no circular paths.

Internal graph (unchanged from R1):
```
M2-I1-01 ─┐
M2-I1-02 ─→ M2-I1-03 ─┤
M2-I1-04 ─────────────┴→ M2-I1-05 ─→ M2-I1-06
```

Blocked-by edges spot-checked: M2-I1-05's `Blocked by: M2-I1-01, M2-I1-03, M2-I1-04, M1-I1-06` aligns with R1's edge table and the corresponding forward `Blocks` lines. **PASS.**

## Effort Assessment

Per-issue estimates are unchanged from R1 and remain reasonable:

- **M2-I1-01** L (1-3 days) — unchanged; the env-var clarification doesn't expand scope.
- **M2-I1-02** S (1-4 hr) — the current-state correction clarifies the work is "add stdio alongside HTTP" rather than "extend stdio with HTTP"; either reading produces a small, focused change.
- **M2-I1-03** S (1-4 hr) — singleton-with-lazy-init pattern + R-mcp-structured-content survey add maybe 30-60 minutes at the upper bound; still within S.
- **M2-I1-04** M (4-8 hr) — unchanged.
- **M2-I1-05** M (4-8 hr) — redaction-by-composition wording sharpens the contract without adding work.
- **M2-I1-06** M (4-8 hr) — the (e) error-path and (f) structural-enforcement groups push toward the upper bound (~7-8h); the M-rating still accommodates this.

Sum at lower bound: ~22h ≈ 2.8d (unchanged). Sum at upper bound: ~56h ≈ 7d (unchanged). Iteration header reads `~20-32h (~2.5-4 calendar days at solo pace; proposal sizes P3 at ~2.5d, sum-of-issues lands at the conservative end of that envelope)` — the author explicitly chose the conservative-end framing per R1 recommendation #12's "explicit deferral" path. **Disposition: known minor concern; not a blocker.** The new explanatory parenthetical ("conservative end of that envelope") makes the deferral self-documenting in the file.

## Ordering

Ordering is unchanged from R1. The tightened `Blocks` declarations preserve the same execution DAG. For a solo developer:

1. M2-I1-01 (longest path)
2. M2-I1-02 (parallel; resolves the stdio binding ambiguity early)
3. M2-I1-04 (parallel; only `state.paged_handle` dep)
4. M2-I1-03 (after M2-I1-02)
5. M2-I1-05 (after 01, 03, 04)
6. M2-I1-06 (last)

**PASS.**

## Risks

R1 enumerated seven risks. The R2 revisions resolve or mitigate four of them and leave three as residual:

| R1 Risk | R2 Disposition |
|---|---|
| R-current-state-mis-statement (M2-I1-02) | **Resolved** — explicit current-state correction block. |
| R-env-var-naming (M2-I1-01) | **Resolved** — env var name disambiguated. |
| R-MCP-port-collision (M2-I1-02) | Unchanged (low risk). |
| R-tool-name-prefix-collision (M2-I1-03) | Unchanged (low risk; M2-I1-06's group (d) test catches it). |
| R-redaction-list-drift (M2-I1-05) | **Resolved** — composition contract is explicit. |
| R-MCP-structured-content (M2-I1-03) | **Mitigated** — survey-before-complete callout in Notes. |
| R-tool-iteration-coverage (M2-I1-06) | **Mitigated** — fixture strategy is explicit. |

No new risks surfaced during the R2 walk.

## Missing Issues

R1 enumerated four refinements. All four are addressed:
- **Process-env-example diff verification** — M2-I1-02 description now scopes the env-var docs explicitly to "only if the stdio binding needs any (typically it doesn't)"; completion criterion line 124 still references `config/process.env.example` as the documentation surface. Sufficient.
- **Tool-registry-path-of-record structural enforcement** — promoted to M2-I1-06 group (f); the test imports `agent.graph` and asserts the `_audit_wrapped` sentinel on every node-bound tool.
- **R-mcp-structured-content survey** — folded into M2-I1-03 Notes as a precondition.
- **AuditedTool failure-path test** — M2-I1-06 group (e).

No new missing issues.

## OQ Bidirectional Linkage Check

This iteration has **no** OQ references — confirmed by re-inspection of all six `Open Questions: —` lines. The OQ index (`open-questions/index.md`) shows zero active OQs; all six resolved OQs target other milestones or other M2 iterations (OQ-004 → M2-I2-02, OQ-005 → M2-I2-05). No OQ file's `blocks-issues` frontmatter could refer to an M2-I1-* issue.

**Result: n/a — no OQ refs in this iteration.** PASS (no mismatch possible).

## Label Compliance

Labels used across the six issues: `langgraph`, `security`, `infrastructure`, `mcp`, `configuration`, `integration`, `audit`, `testing`. All eight are defined in `labels.md` (generic set: `security`, `infrastructure`, `configuration`, `integration`, `testing`; initiative extensions: `langgraph`, `mcp`, `audit`). No unknown labels. **PASS.**

## Issue ID Integrity

IDs: M2-I1-01, M2-I1-02, M2-I1-03, M2-I1-04, M2-I1-05, M2-I1-06.

- Format conforms to `M<X>-I<N>-<seq>`. ✓
- Contiguous, 01-06, no gaps. ✓
- No duplicates within iteration. ✓
- Disjoint from M2-I2-* (uses 01-08 per milestone-index). ✓

**PASS.**

## Sizing Assessment

- **Issue count:** 6 (target 6-10). **PASS** at lower bound.
- **Granularity outliers (8/80 strict-reading):**
  - L (8-24h): M2-I1-01. Within 8/80.
  - M (4-8h): M2-I1-04, M2-I1-05, M2-I1-06. Within 8/80 at upper edge.
  - S (1-4h): M2-I1-02, M2-I1-03. **Below 8h floor strictly.** The frontmatter `sizing-rationale:` block explicitly addresses this ("both are focused single-file changes consistent with the initiative-wide S-issue pattern"). **Disposition: plausible** per § 3 escape hatch.
- **Vertical slicing:** **PASS.** "Tools and Audit" names a vertically-sliced outcome (complete tool layer; audit-everywhere).
- **Noun test:** **Soft pass** — mostly verb-led but each name immediately surfaces the outcome noun; M2-I1-04 and M2-I1-05 lead with the noun. Consistent with the M1 disposition.
- **`sizing-rationale:` entries:** Frontmatter block (lines 7-18) is unchanged from R1; covers both the L outlier and the two S issues with plausible reasoning. **Disposition: plausible.**

Net: sizing is healthy. No hard signal fires.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **Yes.** The `## Documentation references consulted during planning` section (lines 33-47) lists 12 references; the `## Proposal anchors` block (lines 49-56) lists 6 more. Strongest preamble in the initiative.

- **Reference inventory:**
  - **Preamble (12 references):** all SHA-anchored at `5284be80` with line ranges where applicable; two external references carry `retrieved 2026-05-21` date stamps. **All 12 anchored.**
  - **Proposal anchors (6 references):** all SHA-anchored with line ranges. **All 6 anchored.**
  - **Aggregate including per-issue Notes:** ~26 references total; all SHA-anchored or retrieval-dated.

- **R1 target-path errors — RESOLVED:**
  - Preamble line 39: §2.4 now cites `docs/ai-integration/onboarding-05-08-2026.md:L163`. Verified on disk: L163 is `### 2.4 Tool registry & external service surface`. **Resolves correctly.**
  - Preamble line 40: §2.8 now cites `docs/ai-integration/onboarding-05-08-2026.md:L219`. Verified on disk: L219 is `### 2.8 MCP-security claims, point-by-point`. **Resolves correctly.**
  - M2-I1-06 Notes line 118: §2.13.R now cites `docs/ai-integration/onboarding-05-08-2026.md:L332`. Verified on disk: L332 is `R. **Test suite assumes external community MCPs on ports 8086/8087**…`. **Resolves correctly.** (R1 reviewer's L296 suggestion was slightly off; the correct line in the file at `5284be80` is L332. The iteration uses the verified line, matching the user's stated final correct lines.)
  - M2-I1-01 Notes line 68 and M2-I1-05 Notes line 108: §2.4 → L163 and §2.8 → L219 respectively. Both verified. **Resolves correctly.**
  - Preamble line 42: `api/project/ai/connections.py` (no spurious `agent/` segment). Verified: file exists at `api/project/ai/connections.py`; `api/project/ai/agent/connections.py` does not exist. **Resolves correctly.**

- **High-impact spot-check results (re-run):**
  - **`onboarding-05-08-2026.md:L163` (§2.4):** verified — content matches the SSL-off / NetBox-token-dead-code claims in M2-I1-01. ✓
  - **`onboarding-05-08-2026.md:L219` (§2.8):** verified — content matches the audit-every-MCP-tool-call gap closed by M2-I1-05's `AuditedTool` wrapper. ✓
  - **`onboarding-05-08-2026.md:L332` (§2.13.R):** verified — content matches the test-isolation note in M2-I1-06. ✓
  - **`api/project/ai/connections.py:L17-L18`:** verified — `OPENSEARCH_VERIFY_SSL = os.environ.get("OPENSEARCH_SSL_CERTIFICATE_VERIFICATION", "false")…`. Matches M2-I1-01's env-var disambiguation. ✓
  - **`api/project/ai/mcp/run_servers.py:84`:** verified — `app = mod.mcp.streamable_http_app()`. Confirms HTTP-only current state cited in M2-I1-02's correction block. ✓

- **Unanchored references requiring revision:** None.

- **Missing standard references:** None.

- **Net documentation-references disposition:** **PASS.** All three R1 target-path errors are fixed and verified against the cited revision. The preamble remains the strongest in the initiative.

## Recommendations

The iteration clears to `pass`. Residual non-blocking observations (none REQUIRED, all optional):

1. **(Optional, deferred from R1)** Header effort estimate (`~20-32h`) is internally consistent at the low end but tight against the per-issue upper sum (~56h). The author elected to keep the conservative-end framing and added an explanatory parenthetical ("conservative end of that envelope") to make the deferral self-documenting. Recorded as a known minor concern. No action required; the milestone reviewer may revisit if the I1 actual exceeds 32h.

2. **(Optional, cosmetic)** M2-I1-01 Description line 62 uses the informal shorthand `agent/connections.py` once where the canonical path `api/project/ai/connections.py` is used elsewhere in the same Description and preamble. The informal form is unambiguous in context. Could be tightened during implementation but is not load-bearing.

3. **(Optional)** M2-I1-02 Description still phrases the work as "Extend `run_servers.py` so both servers expose stdio transport…" — semantically equivalent to "add stdio" given the explicit current-state-correction block immediately above it. Could be re-worded to "Add stdio transport to `run_servers.py` so both servers expose stdio in addition to the already-shipped HTTP transport." Cosmetic only.

**Final verdict: pass.** All four Round-1 REQUIRED items land cleanly and are verified against on-disk file content at SHA `5284be80`. Seven of eight Round-1 recommended items are applied; the eighth (header effort widening) is an explicit, recorded deferral. No new issues surfaced during the full 15-dimension re-review. The iteration is ready for milestone review (Phase 6).
