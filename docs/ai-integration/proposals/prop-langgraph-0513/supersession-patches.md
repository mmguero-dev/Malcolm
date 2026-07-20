# Supersession Patches — prop-langgraph-0513

**Companion to**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**SOP**: research-and-proposal-authoring v1.2 — Phase 7 deliverable
**Date**: 2026-05-13 (last applied: 2026-06-10, M3-I2-07)

> **Applied (2026-06-10, M3-I2-07)**: Patches 1–6 + 8–14 landed in a single commit (`0ae7fd48`). Patch 7 was superseded by Patch 11 and not applied. See the Exit-criteria block at the bottom for per-patch landing status; the per-section bodies below are preserved verbatim as the historical authoring record.

This file lists every upstream document that the LangGraph migration proposal supersedes, modifies, or deletes. Each entry specifies the exact change and a chosen land path. All six entries land via **Same MR as the new proposal** unless otherwise noted — there are no sibling proposals in flight to coordinate with.

---

## Patch 1: `docs/ai-integration/malcolm-ai-integration.md` §"Implementation lessons"

**Affected file**: `docs/ai-integration/malcolm-ai-integration.md`
**Section**: line 510 (and surrounding lessons-learned block)
**Action**: add reversal marker immediately above the existing "LangChain/LangGraph rejected" bullet.

**Exact text to add at line 510 (preserving the original bullet below)**:

> **Status (2026-05-13)**: this rejection is being **reversed** by `prop-langgraph-0513` (`docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`) and ADR-007 (`docs/adr/007-langgraph-orchestrator.md`). The reasoning here is preserved for historical context and as the seed of the R-override risk; see the new proposal's Risks section for how that risk is mitigated.

**Land via**: same MR as new proposal — `malcolm-ai-integration.md` is in `main`, not actively being revised, safe to edit alongside the proposal commit.

---

## Patch 2: `docs/ai-integration/AI_BRANCH_OVERVIEW.md` §"Design principles"

**Affected file**: `docs/ai-integration/AI_BRANCH_OVERVIEW.md`
**Section**: line 296 (the "No LangChain/LangGraph — Hand-rolled agent loop" claim under design principles)
**Action**: historicize the claim. The line moves from "current state" to "historical context"; the new state is described in the LangGraph proposal.

**Exact text replacement at line 296**:

Before:
```
- **No LangChain/LangGraph** — Hand-rolled agent loop, simpler and controllable
```

After:
```
- ~~**No LangChain/LangGraph** — Hand-rolled agent loop, simpler and controllable~~ *(historical — superseded by `prop-langgraph-0513` on 2026-05-13; the hand-rolled loop is being replaced with an idiomatic LangGraph `StateGraph` per `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md` and `docs/adr/007-langgraph-orchestrator.md`.)*
```

**Note on timing**: the SOP normally lands historicization edits at Phase 8 stabilization, not draft. For this fork there are no other readers of `AI_BRANCH_OVERVIEW.md` racing the change, so landing in the same MR is safe. Confirm at Phase 8 that no other in-flight work touches line 296.

**Land via**: same MR as new proposal.

---

## Patch 3: `docs/ai-integration/onboarding-05-08-2026.md` (append-only)

**Affected file**: `docs/ai-integration/onboarding-05-08-2026.md`
**Sections**: lines 30, 54, 213 (claims that LangGraph was rejected and replaced with the hand-rolled loop)
**Action**: **append-only**. The onboarding document is an audit snapshot of state as-of 2026-05-08; we do not edit its body. Instead, append a 2026-05-13 update marker at the top of Part 2 (immediately after line 7 — the "Compiled from four parallel deep-read passes" sentence at §2 introduction).

**Exact text to insert as a new block immediately after the §2 introduction (before §2.1)**:

```markdown
> **Update (2026-05-13)**: This audit captured the project state as of 2026-05-08. Several of the rejection-and-deferral claims in §2.3 and §2.7 (specifically: "LangChain explicitly rejected", "LangGraph orchestrator ❌→ rejected and replaced with hand-rolled loop") are being **reversed** by proposal `prop-langgraph-0513` (`docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`) and ADR-007. The audit body below is preserved unedited as a snapshot; the reversal is recorded here for readers who arrive at the audit via search and need to know the current direction.
```

**Land via**: same MR as new proposal.

---

## Patch 4: `docs/ai-integration/proposals/README.md` — broken-link fix + SOP pointer

**Affected file**: `docs/ai-integration/proposals/README.md`
**Section**: lines 3–5 (intro paragraph that references `../SOP/new-idea-investigation/README.md`)
**Action**: full rewrite of the intro paragraph. The fork-local `new-idea-investigation` SOP that the README originally pointed at (a) lives at a different path than the README claims (`sops/research-and-proposal-authoring/case-studies/malcolm-fork-sop-recreation-2026-05-08/`), and (b) is being deleted per OQ-8 resolution (see Patch 6). The README must point at the vendored SOP instead.

**Exact text replacement of lines 3–5**:

Before:
```markdown
Each subdirectory holds **all artifacts for one investigation** — the research that led to the proposal, the proposal itself, the implementation guide, and any throwaway spike code.

Produced by the [`new-idea-investigation` SOP](../SOP/new-idea-investigation/README.md). Phase 3 produces the proposal, Phase 4 produces the implementation guide, Phase 2 produces the research and any spikes.
```

After:
```markdown
Each proposal here is the canonical artifact for one investigation. Each large proposal also has a companion folder `prop-<slug>/` containing the prior-art summary, research notes, audit report, and supersession patches.

Produced by the [`research-and-proposal-authoring` SOP](../sops/research-and-proposal-authoring/Standard%20Procedure.md) (v1.2 vendored from the AIGENTIC hub). The SOP's 9 phases turn an idea into a stable, audit-passed proposal that can be handed off to the `hierarchical-initiative-planning` SOP for milestone decomposition. See [`SLUGS.md`](SLUGS.md) for the slug registry.
```

Also update the "Structure" code block (lines 17–30) to drop the `implementation.md` line (the vendored SOP doesn't produce that artifact — implementation guidance lives inside the proposal's Phase sections + a separate downstream planning SOP) and rename `research/` to `research-notes/` (matching the actual layout under `prop-langgraph-0513/research-notes/`).

**Land via**: same MR as new proposal.

---

## Patch 5: `docs/ai-integration/rafe-notes.md` — strike the `any-llm` gateway item

**Affected file**: `docs/ai-integration/rafe-notes.md`
**Section**: line 7 (`- [ ] get any-llm gateway container deployed and wired`)
**Action**: strike-through and append a 2026-05-13 supersession note. The HYBRID provider layer (OQ-4 resolution) keeps `any-llm` as a library/airgap-fallback but does not deploy the gateway container.

**Exact text replacement at line 7**:

Before:
```markdown
- [ ] get any-llm gateway container deployed and wired
```

After:
```markdown
- [x] ~~get any-llm gateway container deployed and wired~~ *(superseded 2026-05-13 by `prop-langgraph-0513`'s HYBRID provider layer — `any-llm` is retained as a library for airgap fallback, but the gateway container is not deployed. Mozilla also deprecated the bundled gateway on 2026-05-18 in favor of standalone `mozilla-ai/gateway`; see Slice 4 research note. Closed.)*
```

The other items in `rafe-notes.md` are untouched. The OTel-via-OpenSearch item (line 6) is **not** struck because the proposal embraces it (OQ-6 resolution) but does not yet complete it — line 6 stays open until P2.4 ships.

**Land via**: same MR as new proposal.

---

## Patch 6: Delete fork-local `new-idea-investigation` v0.1 SOP

**Affected path**: `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/malcolm-fork-sop-recreation-2026-05-08/` (entire subtree)
**Action**: `git rm -r`. The fork-local SOP was authored 2026-05-08 as a `draft` v0.1 procedure tailored to this fork. Per OQ-8 resolution it is preserved in the AIGENTIC hub as a case study; the in-repo copy is now redundant given the fork has standardized on the vendored v1.2 SOP.

**Files removed (verified via `find`)**:
- `malcolm-fork-sop-recreation-2026-05-08/README.md`
- `malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/README.md`
- `malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/phase-1-brainstorm.md`
- `malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/phase-2-research.md`
- `malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/phase-3-proposal.md`
- `malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/phase-4-implementation.md`
- `malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/reviews/2026-05-08-auditability-review.md`
- `malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/templates/proposal.md`
- `malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/templates/implementation-guide.md`
- `malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/templates/research-note.md`
- `malcolm-fork-sop-recreation-2026-05-08/new-idea-investigation/templates/spike-readme.md`

**Note on filing**: The deletion lands in this proposal's MR but is conceptually a separate concern from the LangGraph migration. The Phase 8 commit message must call this out so reviewers don't miss it. The MR description should link the AIGENTIC-hub location where the SOP is preserved.

**Land via**: same MR as new proposal.

---

## Patches surfaced during M1 execution (added 2026-06-08)

The following patches were not present in the proposal at Phase 7 stabilization (2026-05-13). They were ratified during M1-I1 and M1-I2 execution and recorded as supersession-patch candidates in the iteration files' Execution-outcome bullets. Land path for all four: **next proposal-text revision** (no urgency — none of these block M2 or M3; they are clarifications + pin adjustments that the proposal text should reflect when next opened).

---

## Patch 7: Proposal P1.1 — `langchain-mcp-adapters` pin window

**Affected file**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**Section**: line 213 (P1.1 dependency pin list)
**Discovered**: M1-I1-01 execution, 2026-06-05 (commit `44ad7f92`)

**Issue**: Proposal pin `langchain-mcp-adapters>=0.2.2,<0.3` is unresolvable in combination with the proposal's other pin `langchain-core>=0.3,<0.4`, because `langchain-mcp-adapters==0.2.2` requires `langchain-core>=1.0.0`. The resolver only has `0.2.0–0.2.1` in the window that satisfies both.

**Action**: change the pin window to `langchain-mcp-adapters>=0.2.0,<0.2.2` (what M1-I1-01 actually landed in `docker-compose.override.yml`). Alternative path: bump `langchain-core` to `>=1.0,<2.0` — defer that to M3 cutover if the 0.2.0/0.2.1 adapter API turns out to have gaps for M2's MCP tool wiring.

**Land via**: next proposal-text revision.

---

## Patch 8: Proposal P2.1 — `langchain_provider` value naming

**Affected file**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**Section**: lines 238–243 (P2.1 model-card schema extension)
**Discovered**: M1-I1-03 execution, 2026-06-05 (commit `46151560`)

**Issue**: Proposal lists bare `ollama` / `anthropic` as the allowed values for the new `langchain_provider:` field on model cards. The landed implementation uses `langchain_ollama` / `langchain_anthropic` / `langchain_openai` (matching the Python package names) — disambiguates from the existing `provider:` field and lines up with the import strings each card resolves to.

**Action**: update the proposal text to use the `langchain_*`-prefixed values. All 22 model cards in `api/project/ai/config/models/*.yml` were updated to the longer form; the loader (`catalog.py`) rejects any value not in `ALLOWED_LANGCHAIN_PROVIDERS`.

**Related footnote (informational, not a separate patch)**: proposal markdown L141 renders `investigation: list["InvestigationDelta"]` but the landed schema (M1-I1-04 + M1-I1-05) is the singular `investigation: InvestigationDelta` folded by `_investigation_reducer` (the deep-merge framing on L147 supports the singular reading). The iteration spec's wording won the deviation. Folding this footnote into Patch 8 is acceptable.

**Land via**: next proposal-text revision.

---

## Patch 9: Proposal P2.3 — `workflow_step_planner → safety_gate` edge

**Affected file**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**Section**: lines 274–287 (P2.3 graph topology)
**Discovered**: M1-I2-04 execution, 2026-06-08 (commit `77beb1d7`)

**Issue**: P2.3's node enumeration is clear, but the edge from `workflow_step_planner` to the next node is not explicitly diagrammed. M1-I2-04 wired `workflow_step_planner → safety_gate` on the (reasonable) assumption that safety gating applies per workflow step. M2-I2-01 (workflow runtime executor) will be the first issue to consume this routing — if the proposal author intended workflows to bypass `safety_gate`, this is the re-route point. M1-I2-07's acceptance test verified the wired behavior at runtime; switching the route is mechanically simple.

**Action**: update the proposal text to either (a) diagram `workflow_step_planner → safety_gate` explicitly (ratifying the landed behavior), or (b) add a note that workflows bypass `safety_gate` and route directly to `tool_selector` (and then M2-I2-01's first task becomes the re-route).

**Land via**: M2-I2-01 should decide first (it's the first M2 consumer); proposal text update follows from that decision.

---

## Patch 11: Proposal P1.1 — bump entire langchain-* + langgraph ecosystem to 1.x (supersedes Patch 7)

**Affected file**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**Section**: line 213 (P1.1 dependency pin list — same line as Patch 7)
**Discovered**: M2-I1-03 execution, 2026-06-08 (commit `7ed27171`); pin landed in `M2-I1` integration commit `bd2b4022`.

**Issue (supersedes Patch 7's analysis)**: Patch 7 proposed changing the `langchain-mcp-adapters` pin window to `>=0.2.0,<0.2.2`, on the belief that 0.2.0/0.2.1 worked with the proposal's `langchain-core>=0.3,<0.4`. Closer M2 investigation showed that window is *also* unusable: adapter 0.2.0 fails at import (`ModuleNotFoundError: langchain_core.messages.content`), and adapter 0.2.1 requires `langchain-core>=1.0.0`. Furthermore, `langgraph>=0.3,<0.4` itself pins `langchain-core<0.4`, so no single combination of the proposal's stated pin set is satisfiable. The only viable resolution is to **bump the entire langchain-* ecosystem (plus `langgraph`) to 1.x** — at which point the resolver lands on the proposal's *original* adapter window (`>=0.2.2,<0.3`, specifically 0.2.2) and Patch 7 becomes moot.

**Action (applied at `bd2b4022`)**: rewrite the P1.1 pin block in the proposal as:

```
langgraph>=1.0,<2
langchain>=1.0,<2
langchain-core>=1.0,<2
langchain-anthropic>=1.0,<2
langchain-ollama>=1.0,<2
langchain-openai>=1.0,<2
langchain-mcp-adapters>=0.2.2,<0.3     # ← back to proposal's original window
```

This **supersedes Patch 7** (the `langchain-mcp-adapters>=0.2.0,<0.2.2` window is not viable in any configuration — strike Patch 7 from the proposal-text revision when applying these patches).

**Verification before commit**: full M1 host-runnable test suite — 126/126 green against the bumped pin set (21 `test_state_reducers.py` + 90 `test_model_card_schema.py` + 7 `test_graph_topology.py` + 8 live-OpenSearch `test_opensearch_saver.py`). `agent/mcp_client.py`, `agent/tools.py`, and `agent/middleware/pagination.py` all import cleanly against the new pins. LangGraph 1.0 release notes (2025-10-22) state "no breaking changes" in the core `StateGraph`/`BaseCheckpointSaver` API surface; the only deprecation relevant to us (`create_react_agent`) is not in use anywhere in this fork.

**Implications for other patches**:
- **Patch 7** is superseded — strike from the proposal-text revision.
- **Patch 10** (saver clarifications) is unaffected — the `BaseCheckpointSaver` contract is unchanged in langgraph 1.x.
- **Patches 8, 9** are unaffected.

**Land via**: next proposal-text revision (same MR as Patches 1–6 if Phase 8 hasn't run yet; otherwise the next opening).

---

## Patch 10: Proposal P2.2 — `OpenSearchSaver` builder + `version` field semantics

**Affected file**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**Section**: lines 262–273 (P2.2 OpenSearchSaver)
**Discovered**: M1-I2-01 execution, 2026-06-08 (commit `4d5f00fb`)

**Issue**: Two clarifications:
1. The proposal text leaves the saver's client-construction pattern implicit. M1-I2-01 landed pure dependency injection: `OpenSearchSaver(client=os_client, index_prefix=...)`. A future env-vars-to-client builder helper is intentionally NOT inside the saver — bootstrap (M1-I2-02) owns container-startup wiring; tests (M1-I2-03) own per-fixture client construction. A one-line clarification in the proposal would prevent re-litigation.
2. The proposal mentions a checkpoint `version` ordering. The landed implementation derives `version` (a `long` field) from a hash of the first 8 bytes of `checkpoint_id` — it is monotonic-ish but NOT a strict counter. `list()` sorts by `checkpoint_id` keyword desc (langgraph's ULID-prefix ordering guarantee) as the primary order; `version` exists for `before=` range filters. Tests asserting "latest first" must sort by `checkpoint_id`, not `version`.

**Action**: clarify both points in the proposal. Also note: the single rollover-style `{index_prefix}-000001` index is the M1 target; ISM/rollover is a forward-compatible post-M1 follow-on (no saver API change required).

**Land via**: next proposal-text revision.

---

## Patch 12: Proposal P2.2 — `OpenSearchSaver.put_writes` upsert + `put` retry-on-conflict

**Affected file**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**Section**: lines 262–273 (P2.2 OpenSearchSaver) — same section as Patch 10.
**Discovered**: M2 Phase 3 deferred verification, 2026-06-09 (commits `343b2f75` + `21dd766a`).

**Issue**: The proposal's P2.2 description of `OpenSearchSaver` left two write-path failure modes undocumented; both bit the live HITL flow at the operator-UI layer the moment a real `OpenSearchSaver` (rather than `MemorySaver`) was driven through the `interrupt_before=["tool_executor"]` resume path:

1. **`put_writes` on a missing parent doc**: the landed implementation used `client.update(..., body={...}, retry_on_conflict=3)`, which requires the doc to exist. langgraph's interrupt/resume flow legitimately calls `put_writes` for a `checkpoint_id` whose parent `put` hasn't landed yet (the resume `Command` writes channel deltas before the next full snapshot), producing `NotFoundError(404, 'document_missing_exception')`. `MemorySaver` tolerates this via `defaultdict`, which is why the entire 267-test M2 unit suite missed the bug.

2. **`put` seq_no race vs. concurrent `put_writes`**: once the upsert at #1 was in place, the live smoke surfaced a second race: a `put_writes` upserts the doc with `pending_writes` filled, then the subsequent `put` for the same `checkpoint_id` reads stale `seq_no` (it was bumped by the `put_writes`) and the conditional update raises 409. Same root cause: real-backend optimistic concurrency that `MemorySaver` doesn't model.

**Action (applied at `343b2f75` + `21dd766a`)**: clarify P2.2's write-path contract in the proposal:
- `put_writes` MUST be `scripted_upsert` (or `doc_as_upsert`) so a fresh `checkpoint_id` whose parent `put` hasn't landed yet creates a minimal seed doc (`{thread_id, checkpoint_ns, checkpoint_id, pending_writes: []}`) instead of raising 404. The existing painless dedup script (negative-slot OVERWRITE / positive-slot SKIP-EXISTING per Patch 10) runs on both fresh and existing docs.
- `put` MUST retry on conflict (bounded — landed `_MAX_PUT_RETRIES=5`) so an interleaved `put_writes` bumping seq_no doesn't propagate as `CheckpointConflictError` to the caller.

**Verification before commit**: live-OS regression test `test_put_writes_upserts_on_missing_parent` added to `tests/test_opensearch_saver.py` (M1-I2-03 suite); end-to-end HITL smoke against the api container with `OpenSearchSaver` returns HTTP 200 on first `/confirm` (was 500 before fix). 278/278 host-runnable tests green post-fix.

**Implications for other patches**: Patch 10's `version` / `list()`-ordering / single-rollover-index clarifications are unaffected. Patch 9's `workflow_step_planner → safety_gate` edge is unaffected.

**Land via**: next proposal-text revision (same MR as Patch 10 ideally — both touch P2.2).

---

## Patch 13: Proposal P4.2 — `/mapi/ai/v1/confirm` clears `pending_confirmation` on resume

**Affected file**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**Section**: lines 368–375 (P4.2 destructive-tool HITL).
**Discovered**: M2 Phase 3 deferred verification, 2026-06-09 (commit `6566f96a`).

**Issue**: The proposal's P4.2 text describes the `/confirm` route's resume path as "amend `params` from `modifications`, then call `graph.invoke(Command(resume=approve), ...)`" — but does not specify what becomes of `state.pending_confirmation` on the resume side. The landed M2-I2-03 implementation re-stamped the field with the amended `PendingConfirmation` so the audit entry could record the modifications. **This made the route's documented 409 `"already_resolved"` race-condition path unreachable**: a second `/confirm` call against the same `thread_id` saw `pending_confirmation` still set and tried to resume again instead of returning 409.

The amended params are already preserved on the resume's `AuditEntry.params["amended_params"]`, so clearing `pending_confirmation` on resume loses no audit information. The field is for HITL signaling only.

**Action (applied at `6566f96a`)**: tighten P4.2's resume-path contract in the proposal to state explicitly that `/confirm` MUST clear `state.pending_confirmation` (write `None`) on the resume `Command`, and that the audit entry's `params["amended_params"]` is the authoritative record of any modifications. The route's HTTP 409 `{"error": "already_resolved", "thread_id": ...}` branch becomes reachable for any second-operator UI surface.

`tests/test_confirm_endpoint.py::test_confirm_409_on_double_resolve` was pre-existing but tolerated `== 200 or == 409`; tightened to strict `== 409` with the documented error envelope. `tests/test_destructive_interrupt.py::test_confirm_modifications_amend_params_with_audit` (M2-I2-07) was updated in lockstep (`84592847`) so its post-resume `pending_confirmation` assertion matches the new contract; the amended-params assertion is preserved on the AuditEntry surface.

**Land via**: next proposal-text revision.

---

## Patch 14: Proposal P2.2 + P6.1 — wire `LangGraphSpanCallbackHandler` into runtime + add `malcolm_ai_traces` index template

**Affected files**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**Sections**: lines 262–273 (P2.2 — index-template registration alongside checkpoints) and lines 420–440 ish (P6.1 caller-migration — runtime callback wiring) — verify exact line range when applying.
**Discovered**: M2 Phase 3 deferred verification, 2026-06-09 (commit `56d0b0fb`).

**Issue**: Two related wiring gaps in the M1-I2-05 OTel exporter + M2-I2-03 route deliverables that the unit-test suite couldn't catch:

1. **`LangGraphSpanCallbackHandler` was exercised in M1-I2-05's tests but never installed into the api runtime's invoke config.** The handler exists; the OpenSearch `_bulk` exporter pipeline (resolved via OQ-003 Option B) exists; the Langfuse secondary OTLP-HTTP path exists; but the handler was never attached to the compiled graph or to any `graph.invoke(...)` config dict in the production code path. The `malcolm_ai_traces-*` index was therefore empty system-wide even after 18 successful HITL checkpoint commits in the Phase 3(b) smoke.

2. **No index template registered for `malcolm_ai_traces-*`.** The concrete index `malcolm_ai_traces-000001` existed with a dynamically-inferred mapping (from a prior live-OS test run at M1-I2-05), but no template was added to `agent/checkpoint/bootstrap.py` alongside the checkpoint template. Rolled / re-bootstrapped indices would not inherit a managed Data-Prepper-compatible shape.

**Action (applied at `56d0b0fb`)**: clarify the proposal at two points:

1. **P2.2 (bootstrap section)**: bootstrap MUST register BOTH the `malcolm_ai_checkpoints` template AND the `malcolm_ai_traces` template; both are idempotent. The traces template carries the 19 Data-Prepper-compatible top-level fields (`traceId`, `spanId`, `parentSpanId`, `traceState`, `name`, `kind`, `startTime`, `endTime`, `durationInNanos`, `serviceName`, `traceGroup`, `traceGroupFields`, `droppedAttributesCount`, `droppedEventsCount`, `droppedLinksCount`, `status`, `attributes`, `instrumentationScope`, `resource`, plus `events` and `links`).

2. **P6.1 (caller migration / runtime wiring)**: any caller compiling a graph against `OpenSearchSaver` MUST attach `LangGraphSpanCallbackHandler` to the runtime invoke config — typically via `graph.with_config({"callbacks": [handler]})` at compile time so every subsequent `.invoke(...)` picks it up. Gate via the M1-I2-05 `MALCOLM_AI_TRACING_DISABLED` env var (presence ⇒ no-op; absence ⇒ wire the callback). The `make_tracing_callback()` builder is idempotent at the TracerProvider level (bootstraps OpenSearch `_bulk` primary + optional Langfuse secondary on first call; subsequent calls return the existing provider's handler).

**Verification before commit**: new hermetic test file `tests/test_tracing_wiring.py` (2 tests) asserts via `InMemorySpanExporter` that (a) attaching the callback produces spans with `node_name`/`thread_id`/`state_size` attributes per graph invocation; (b) not attaching produces zero spans. Live end-to-end verification: 57 trace documents landed in `malcolm_ai_traces-*` from the post-fix HITL smoke (4 graph invocations × ~14 spans each). Template registration verified via `GET /_index_template/malcolm_ai_traces*` returning the full mapping.

**Implications for other patches**: Patch 10's saver clarifications are unaffected. The single-rollover-index pattern (`malcolm_ai_traces-000001`) is the M1-I2-05 / M2 Phase 3 target; ISM/rollover is a forward-compatible post-M2 follow-on (the concrete index retains its inferred mapping until reindexed).

**Land via**: next proposal-text revision (P2.2 + P6.1 — same MR as Patches 10, 12 if Phase 8 hasn't run yet).

---

## Patches surfaced post-M3 milestone (added 2026-06-10)

The following patches were ratified after the M3 milestone executed (commit `61efd27b`, 2026-06-10T17:00). Patches 15 + 17 were applied in a single post-M3 follow-up commit; Patch 16 was documented as a deferred-investigation candidate but the subsequent live-reproduction iteration (2026-06-10 evening) revealed the symptom traced to a different root cause — see **Patch 16 misdiagnosis note** below and Patch 18 for the actual fix that landed. Patches 18 + 19 were ratified during that same iteration: 18 is the real `/ask`-route routing-regression fix, and 19 is the dev-stack DNS wiring required to make Langfuse traces reach the dev cluster from inside the api container.

---

## Patch 15: `_safety_two_step_impl` — rewire to `render_tool_prompt()` + delete dead `_tool_catalog`

**Affected file**: `api/project/ai/agent/safety.py`
**Section**: `_safety_two_step_impl` (formerly `:L768-L1050`); `_tool_catalog` function (formerly `:L464-L475`); NOTE comment at `:L457`.
**Discovered**: M3-I2-07 follow-on (the M3-I2-01 routing-shortcut restoration left the two-step branch on the old catalogue; M3-I2-07 marked `_tool_catalog` as a "Patch-15/16 candidate" but deferred the rewire so the M3 stabilization commit could land cleanly).

**Issue**: Post M3-I2-01, `_safety_single_impl` constructs its system prompt via `_render_safety_system_prompt(state)`, which wraps `render_tool_prompt(dashboard_catalog, command_catalog, prompt_catalog, ui_context, surface_tools, all_tools)` with `current_context.surface` threaded from `state.messages[0].additional_kwargs`. That restored routing accuracy from the 3/14 M2-I2 regression to the 10-11/14 pre-langgraph baseline. The two-step branch (`_safety_two_step_impl`) was left on the old `_tool_catalog(build_all_tools())` body for two reasons: (a) the M3-I2-01 fix focused on the production single-step path; (b) the two-step step-2 description lookup (`for t in tools: if t.name == route.tool: chosen_desc = (t.description or "").strip()`) is incompatible with routing-shortcut names from step-1 — shortcuts like `arkime:open`, `opensearch_dashboards:open`, `netbox:search` are not BaseTool names in `build_all_tools()`, so the lookup silently degrades to `chosen_desc = ""` and the model sees only the bare tool name with no context.

**Action (applied at post-M3 commit)**:
- Step-1 (router) prompt construction now uses `_render_safety_system_prompt(state)` — same routing-shortcut catalogue + `_SAFETY_SUFFIX` as `_safety_single_impl`. The legacy "pick exactly one tool" lead-in is preserved.
- Step-2 (params) prompt drops the per-tool description lookup entirely; the LLM sees the full routing catalogue (which already includes per-tool descriptions via `render_tool_prompt`) plus an explicit `"You are filling parameters for the Malcolm tool: {route.tool}"` lead-in.
- `_tool_catalog(tools: list[BaseTool]) -> str` function deleted (zero remaining callers; verified via `grep -rn "_tool_catalog" api/project/ai/`).
- M3-I2-01-era NOTE comment marking `_tool_catalog` as a Patch-15/16 candidate removed.
- Unused imports cleaned: `from langchain_core.tools import BaseTool` and `from project.ai.agent.tools_registry import build_all_tools` both dropped from `safety.py`'s import block.

**Verification before commit**: full host-runnable test suite — 288 passed / 1 skipped (the M3 baseline) preserved. No new regressions in `tests/test_safety.py` (the two-step impl's targeted test file).

**Land via**: post-M3 follow-up commit (this iteration's commit).

---

## Patch 16: Sync `StructuredTool` over `async def @tool` defect — **hypothesis misdiagnosed (superseded by Patch 18); underlying defect REAL and fixed by Patch 20**

> **2026-07-20 — RESOLVED. Read this before the 2026-06-10 note below.** The defect described in
> this entry was **real all along**, and it is what milestone M4 fixed on 2026-07-20 (`ecbddbef`;
> see **Patch 20**). What was misdiagnosed in June was the *symptom attribution* — this defect was
> not the cause of the `intent=unknown` regression (Patch 18 was that fix) — **not the existence of
> the defect**. The June note's hedge that it "may still be a latent defect" understated it: it was
> not latent, it was **total**. `_tool_executor` could not execute *any* tool; every dispatch
> through the compiled graph raised `NotImplementedError: StructuredTool does not support sync
> invocation`. It stayed invisible for ~5 weeks because `AI_EXECUTE_ENABLED` defaults false, `/ask`
> abandons its thread at the static `interrupt_before` without ever reaching the executor, and every
> test invoked tools via `.func`/`.coroutine` to sidestep `InjectedState` marker-stripping — so no
> caller and no test ever drove the composed production path.
>
> The June note's re-open condition — *"if/when a future change wired `/ask` (or another sync caller)
> into a path that actually invokes a production async `@tool`"* — was **correct in mechanism but
> too narrow in scope**: it framed the risk as conditional on a future change, when in fact every
> existing caller was already on the broken path and merely never reached the dispatch line. **Land
> path status is flipped to APPLIED below.**

> **2026-06-10 evening update — misdiagnosis correction.** The live end-to-end reproduction of the `intent=unknown`-from-Flask-`/ask` symptom (after the api container was rebuilt against the dev devstack with `AI_DEFAULT_MODEL=ollama-llama-3_1-8b`) revealed the actual root cause: **the Flask `/ask` route's RunnableConfig never carried `configurable.models.{router,default}` nor `configurable.model_lookup`**, so `_safety_single_impl` at `safety.py:649` hit the `model is None` branch and emitted `_ts_unparseable("no model configured on RunnableConfig")` *before* any LLM call (let alone any `_tool_executor` / `@tool` invocation) could happen. Confirmed by `POST /mapi/ai/v1/ask {"mode":"data"}` returning `{"params": {"reason": "no model configured on RunnableConfig"}, "model_used": "", "tool": "unknown"}` — the `_ts_unparseable` shape, never reachable from the async-tool path. The async `StructuredTool` issue described below may still be a latent defect in `_tool_executor`, but it cannot be the cause of the `intent=unknown` symptom Patch 16 was written to address: `/ask` in `navigate` mode pauses at `interrupt_before=tool_executor` and never enters `_tool_executor`, and the routing failure observed here happened *upstream* of any tool invocation.
>
> See **Patch 18** below for the actual landed fix. The diagnosis and three candidate approaches recorded below are preserved verbatim as historical record — they remain accurate descriptions of a *different* potential defect that would only surface if a future change wired `/ask` (or another sync caller) into a path that actually invokes a production async `@tool`. Tracking that latent risk: re-open as a new patch entry if/when reproduced.
>
> **[2026-07-20 correction to the paragraph above]** Reproduced — through `/execute`, not `/ask`. The defect was **not** conditional on a future change; every caller was already on the broken path. Fixed by M4; see the RESOLVED banner at the top of this section and **Patch 20**.

## Patch 16 (original entry, retained as historical): Sync `StructuredTool` over `async def @tool` defect

**Affected files (when implemented)**:
- `api/project/ai/agent/nodes.py` (or wherever `_tool_executor` is defined)
- `api/project/ai/agent/tools.py` and the production direct-HTTP `@tool` decorators (`arkime`, `opensearch`, `netbox` tool modules)
- `api/project/ai/agent/middleware/pagination.py` (`paginate` wrapper)
- `api/project/ai/agent/middleware/audit_wrap.py` (`audit_wrap` wrapper)
- `api/project/ai/routes.py` (Flask `/ask` route)

**Discovered**: M3-I2-03 (`test_e2e_workflow.py`) authoring surfaced the underlying error; the M3-I2-08-era UI prep (rebuilding the api container against the live Malcolm devstack) reproduced the symptom end-to-end as Flask `/ask` returning `intent=unknown` for queries that route correctly under the benchmark harness.

**Diagnosis**: `StructuredTool` over `async def` `@tool`-decorated functions raises `NotImplementedError: StructuredTool does not support sync invocation.` under `langchain-core>=1.0` (P1.1 / Patch 11 ecosystem) whenever the tool is invoked via the sync `.invoke()` API. The pre-1.0 stack would silently call the underlying coroutine; the 1.0 contract requires `.ainvoke()` for async tools. The breakage path in this fork:

1. Production direct-HTTP tools (`@tool async def arkime_list_sessions(...)` etc.) decorate to `StructuredTool` instances with `coroutine=...` set and `func=None`.
2. `paginate(...)` and `audit_wrap(...)` middleware both call `tool.invoke(kwargs)` synchronously (no `await`, no `ainvoke`).
3. The graph's `_tool_executor` node calls the wrapped tool sync.
4. When the graph is driven via `graph.invoke(...)` from the Flask `/ask` route, the sync path is taken; the tool raises `NotImplementedError`.
5. The exception is swallowed somewhere upstream (probably in the audit-wrap try/except), the tool-prompt construction degrades, and the router returns `intent=unknown` — masking the real error.

Only `graph.ainvoke(...)` paths work end-to-end today. The async-driven test suite (`test_e2e_workflow.py`, `test_hitl_resume.py`) passes because those tests use `await graph.ainvoke(...)`; the sync benchmark harness happens to route correctly because it constructs the tool prompt directly without invoking tools (it asserts on the routed `ToolSelection`, not on tool execution).

**Three candidate fix approaches** (with trade-offs):

**(a) Convert `_tool_executor` and graph callers to async; route `graph.ainvoke()` from Flask `/ask`.**
- *Pros*: Most idiomatic for the langgraph-1.x + langchain-core-1.x stack. Aligns with how `langchain-mcp-adapters` 0.2.2 expects tools to be driven. Future-proof.
- *Cons*: Biggest blast radius. Changes signatures of `_tool_executor`, `paginate`, `audit_wrap`, plus the Flask handler (which must `asyncio.run()` or use `asgiref.sync.async_to_sync` since Flask is sync-by-default in this fork). Risks subtle behaviour changes if any middleware relied on sync-call ordering.
- *Effort*: Large. Touches ~8-10 files and the live HTTP entrypoint.

**(b) Wrap async tools in sync shims in `build_all_tools()` via `asyncio.run`-style adapters.**
- *Pros*: Contained — only `build_all_tools()` and the `@tool` registration site need to change. The graph + middleware stay sync.
- *Cons*: Risks event-loop reentry issues. If any caller is already inside a running event loop (e.g., a future async Flask handler, or pytest-asyncio test fixtures), `asyncio.run()` raises `RuntimeError: asyncio.run() cannot be called from a running event loop`. Workarounds (`nest_asyncio`, a long-lived background loop in a thread) add their own fragility.
- *Effort*: Medium. Localized but fragile.

**(c) Fix the `StructuredTool` creation in `@tool` to provide BOTH `func` (sync wrapper) and `coroutine` (the original async).**
- *Pros*: Most surgical. The `@tool` decorator wraps the async function once and emits a `StructuredTool` whose `func` calls a `run_until_complete`-style adapter and whose `coroutine` retains the original. Sync `.invoke()` works; async `.ainvoke()` works without spawning a new loop. No changes to the graph, middleware, or Flask handler.
- *Cons*: Requires intercepting the `@tool` decoration path for the production direct-HTTP tools (we don't own `langchain_core.tools.tool` — we'd write our own decorator, or post-process the `StructuredTool` returned by the upstream decorator). Has the same event-loop-reentry concern as (b) but localized to the sync-wrapper path.
- *Effort*: Small-to-medium. Code change is small; the design needs care.

**Recommendation**: investigation needed. The next session will rebuild the local Malcolm devstack chat UI, reproduce the `intent=unknown` failure end-to-end through Flask `/ask`, and validate the chosen approach against that reproduction. Decision criteria:
- Does the reproduction repro reliably under `graph.invoke()` (confirming the diagnosis above)?
- Does swapping to `graph.ainvoke()` from the Flask handler immediately fix it (validating (a))?
- If the team prefers to keep the Flask handler sync, (c) is the next-most-defensible path; fall back to (b) only if (c)'s decorator-surgery turns out to be invasive.

**Land path status**: ~~**NOT YET APPLIED**~~ → **APPLIED 2026-07-20** at `ecbddbef` (+ acceptance gate `581ac14f`), via milestone **M4 — async-tool-execution**, iteration `M4-I1`. The "dedicated post-M3 iteration" this entry anticipated is exactly what M4 turned out to be. See **Patch 20** for the full remediation record, and `docs/ai-integration/prop-langgraph-0513-langgraph-migration/M4-async-tool-execution/` for the issue-level detail.

**Land via**: ~~dedicated post-M3 iteration~~ → landed as milestone M4 on `langchain-poc`, separate from the proposal-text revision lane. **Note on the decision criteria above**: the entry proposed reproducing the failure through Flask `/ask`. That test would have come back **negative** — `/ask` pauses at `interrupt_before=["tool_executor"]` and never reaches dispatch — and could have retired a real defect as unreproducible. The actual reproduction came through `/execute` with `AI_EXECUTE_ENABLED=true` on 2026-07-17, during the sibling `prop-grounding-0709` M3 Phase-3 live run. **The diagnostic surface mattered more than the diagnosis.**

---

## Patch 17: Proposal text — `malcolm_ai_threads-*` → `malcolm_ai_checkpoints-*`

**Affected file**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**Sections**: line 160 (P2 saver intro), line 189 (cross-cutting integration points table), line 538 (M3 deliverables index-name list).
**Discovered**: M1-I2-01 chose `malcolm_ai_checkpoints-*` as the checkpoint index family name; AI_BRANCH_OVERVIEW.md + ADR-007 were aligned to landed reality in M3-I2-08; the proposal text was deferred until a post-M3 cleanup pass.

**Issue**: Three `malcolm_ai_threads-*` references in the proposal text contradicted the landed index name and confused readers cross-checking the proposal against the running index in OpenSearch.

**Action (applied at post-M3 commit)**: every `malcolm_ai_threads` occurrence in the proposal text replaced with `malcolm_ai_checkpoints`. A one-line provenance comment was added immediately after the §"Checkpointer: `OpenSearchSaver`" paragraph noting that M1-I2-01 was the rename source.

**Verification before commit**: `grep -n 'malcolm_ai_threads' docs/ai-integration/proposals/langgraph-migration-05-13-2026.md` returns only the provenance-comment line.

**Land via**: post-M3 follow-up commit (this iteration's commit, alongside Patch 15).

---

## Patch 18: `/ask` RunnableConfig missing `configurable.models` + `model_lookup` — production routing regression

**Affected files**:
- `api/project/ai/routes.py` (`_get_confirm_graph()` and `ask_route()`)
- `api/project/ai/config/models/factory.py` (new — promoted from `tests/benchmark_models.py:_build_chat_model`)
- `api/project/ai/tests/benchmark_models.py` (import + thin shim retained for the per-step `no_think` signature)

**Discovered**: M3-I2-08 follow-on UI-prep iteration (2026-06-10 evening). Live reproduction against the rebuilt api container with `AI_DEFAULT_MODEL=ollama-llama-3_1-8b` showed every routing query through `POST /mapi/ai/v1/ask` returning the off-topic `intent=unknown` envelope. The handoff doc (`/tmp/m3-i2-ui-prep-handoff-2026-06-10.md`) attributed this to Patch 16's async/sync `StructuredTool` defect; a one-shot diagnostic via `mode=data` revealed the actual fallback shape was `{"params": {"reason": "no model configured on RunnableConfig"}, "model_used": "", "tool": "unknown"}` — the `_ts_unparseable("no model configured on RunnableConfig")` branch at `safety.py:649`, fired *before* any LLM call.

**Diagnosis**: `ask_route()` (`routes.py:235-240`) built its per-call `RunnableConfig` with only `thread_id` + `safety_mode`. The shared `_get_confirm_graph()` singleton wrapped the compiled graph in `.with_config({"callbacks": [...]})` for tracing (M1-I2-05) but never wired `configurable.models.{router,default}` nor a `configurable.model_lookup` callable. Result: `_models_from_config(config)` returned `{router: None, default: None}`, `model = None` at `safety.py:649`, `_ts_unparseable("no model configured on RunnableConfig")` fired, the response shaper at `routes.py:368-381` rendered the `_UNKNOWN_MESSAGES["off_topic"]` envelope. Tests didn't catch this because the test client uses `_set_confirm_graph_for_tests(graph)` with a stub model injected via `graph.with_config({"configurable": {"models": {"default": stub, ...}}})` at the test fixture layer (see `test_routes.py:185`, `test_hitl_resume.py:210`) — that injection path never exercises the production `_get_confirm_graph()` model-wiring. Analogous to the M3-I2-08 "live OpenSearch reveals what MemorySaver hides" gap.

The benchmark harness (`benchmark_models.py:333-342`) avoids the bug by passing `configurable.models = {router: ..., default: chat_model}` per invocation — that's why benchmark queries scored 10-11/14 against the same model + same compiled graph while `/ask` returned `unknown` for every query.

**Action (applied at this commit)**:
- New module `api/project/ai/config/models/factory.py` houses `build_chat_model(model_def)` (promoted out of `tests/benchmark_models.py`, where it lived as `_build_chat_model`) and a new `build_model_lookup(catalog)` helper that returns a per-process-cached `(model_id) -> BaseChatModel | None` callable suitable for `safety._invoke_with_fallback_chain`'s `model_lookup` parameter (M2-I2-04 / ADR-007 defensive-routing).
- `tests/benchmark_models.py:_build_chat_model` reduced to a thin shim that delegates to `factory.build_chat_model` (preserves the per-step `no_think` signature; zero behaviour change in benchmark runs).
- `routes.py:_get_confirm_graph()` extended: at graph build time, resolves `AI_DEFAULT_MODEL` env via the catalog-backed model_lookup, bakes both `configurable.models.{default, router}` and `configurable.model_lookup` into the graph via `.with_config({...})` alongside the existing tracing callback. Fails soft when `AI_DEFAULT_MODEL` is unset / unknown / unavailable — logs a warning and leaves `models.default` unset so the legacy "no model configured" surface remains observable rather than crashing startup. The shared `_get_model_lookup()` helper ensures `ModelCatalog` loads once per process.
- `routes.py:ask_route()` adds an opt-in per-request model override: when the request body carries `"model": "<catalog-id>"`, the route resolves it via the cached lookup and merges into `configurable.models.default` for that invocation only. LangChain's per-key config merge guarantees the per-call value beats the graph-level default; the model_lookup remains graph-level. Unknown / unavailable IDs are silently ignored — the graph-level default wins.

**Verification before commit**:
- Pre-fix repro: `POST /mapi/ai/v1/ask {"query":"show DNS traffic from 10.200.1.252","current_context":{"surface":"arkime"},"mode":"single"}` → `{"intent": "unknown", "message": "That request isn't related to Malcolm network analysis...", "status": "error"}` (consistent across every query).
- Post-fix routing parity: 3/4 representative queries route correctly with proper tool + params; the remaining 1/4 (`"show DNS traffic from 10.200.1.252"`, `"who owns 10.50.1.10"`) come back `unknown` consistent with the benchmark's intrinsic ~75% accuracy for `llama3.1:8b`. Confirmed by `curl -X POST /mapi/ai/v1/ask {"query":"open arkime"}` returning `{"intent":"arkime:open","actions":[{"type":"url","url":"/arkime/sessions?expression=%2A&date=-1"}],"auto_navigate":true,"status":"resolved"}`.
- Per-request override path: `{"query":"open arkime","model":"ollama-llama-3_1-8b"}` resolves cleanly; bogus ID (`"model":"bogus-model-name"`) gracefully falls through to graph default with no error.
- Test suite: 310 passed / 7 skipped / 0 failed (no regressions; baseline 288 was on pre-venv-setup collection; M3 baseline 303/0 preserved minimum). `test_routes.py` + `test_hitl_resume.py` + `test_tracing_wiring.py` all green — stub-model injection via test-side `.with_config(...)` continues to work because LangChain merges per-key.

**Relationship to Patch 16**: this fix is what should have been Patch 16 *for the `intent=unknown` symptom*. The original Patch 16 entry documented an async/sync `StructuredTool` defect that is *not* the cause of that symptom — which originates upstream of any tool invocation. See the misdiagnosis note prepended to Patch 16's section for the discrimination evidence. **[2026-07-20 correction]** the hedge "may still be a latent issue … for future sync callers" is now known to have been too weak: the defect was total and already affecting every caller, and it is fixed by **Patch 20**. Both patches were needed; neither superseded the other. The June discrimination work was correct and remains valid — it separated two genuinely distinct defects that shared one symptom surface.

**Open follow-ups** (not blockers for this commit):
- ~~The original Patch 16 defect remains potentially latent. Re-open as a fresh patch if/when a sync caller drives the graph into `_tool_executor` and reproduces `NotImplementedError`.~~ **CLOSED 2026-07-20** — reproduced 2026-07-17 through `/execute` (`AI_EXECUTE_ENABLED=true`) during the `prop-grounding-0709` M3 Phase-3 live run, and fixed by milestone M4 at `ecbddbef`. Not latent: `_tool_executor` could execute **no** tool at all. See **Patch 20**.
- Per-request override is wired only at `/ask` today. `/workflow` and `/confirm` inherit the graph-level default but do not yet accept per-request `"model"` body fields. Add when first user need arises.
- The fix lands a missing-test gap: a regression test that exercises the production `_get_confirm_graph()` path (not the `_set_confirm_graph_for_tests` short-circuit) with a stub model registry, asserting no `_ts_unparseable("no model configured on RunnableConfig")` for a routable query. Track as a separate stabilization task.

**Land via**: this commit (post-M3 follow-up — production-fix lane), separate from the proposal-text revision lane.

---

## Patch 19: api container DNS for `langfuse.dev.asgard.lan` via compose `extra_hosts`

**Affected file**: `docker-compose.override.yml` (dev-stack only — not landed in tracked compose files).

**Discovered**: M3-I2-08 follow-on UI-prep iteration. Container-side `getent hosts langfuse.dev.asgard.lan` failed (`NameResolutionError` in OTel span-export retries every ~5s); host-side `getent` resolved the asgard ingress hostname to `172.16.37.70` via a host-only `/etc/hosts` entry that the container doesn't inherit. The cert bundle at `~/.local/share/malcolm-ai-tracing/langfuse-ca.pem` was already bind-mounted at `/etc/ssl/certs/langfuse-ca.pem` (referenced by `OTEL_EXPORTER_OTLP_TRACES_CERTIFICATE`); DNS was the only missing piece for the Langfuse OTel exporter to land traces in the dev cluster.

**Action (applied at this commit)**: added a single `extra_hosts:` mapping to the `api:` service in `docker-compose.override.yml` pinning `langfuse.dev.asgard.lan` to `172.16.37.70`. IP confirmed via `openssl s_client -connect langfuse.dev.asgard.lan:443 -showcerts` (CN matches) and host-side `getent hosts`. Container recreation required (not just restart — `extra_hosts` is a compose-time directive).

**Verification before commit**: post-recreation `docker exec 31smart_malcolm-api-1 getent hosts langfuse.dev.asgard.lan` returns `172.16.37.70`. Tracing pipeline confirmed working: trace `6fdddba21fd1fa1507b2b6bf35e939c9` (thread_id `ask-29fabf332905`) landed in Langfuse at 2026-06-10T23:22:15Z within seconds of a `/ask` invocation; the recurring `NameResolutionError` spam in api logs is gone.

**Land via**: this commit (post-M3 follow-up — test-stand-config lane). The `extra_hosts` entry is dev-stack-only and should not propagate to production deployments where Langfuse DNS comes from the cluster's own resolver.

---

## Patches surfaced during M4 execution (added 2026-07-20)

## Patch 20: `_tool_executor` async dispatch + `ToolManifest.resolve()` wiring + fail-closed PCAP export — **the real Patch 16 fix**

**Affected files**:
- `api/project/ai/agent/middleware/pagination.py` (`_apaginated` at `:309`, `coroutine=` at `:339`)
- `api/project/ai/agent/middleware/audit.py` (`_awrapped` at `:740`, `coroutine=` at `:802`; module docstring `:60-69` de-hypotheticalised)
- `api/project/ai/agent/graph.py` (`async def _tool_executor` `:321`; `await abuild_all_tools` `:467`; `await bound.ainvoke` `:551`; `_TOOL_MANIFEST.resolve(...)` `:308`)
- `api/project/ai/routes.py` (5 drivers → `ainvoke`), `api/project/ai/mcp/malcolm_server.py` (`:218`, `:606`), `api/project/ai/tests/eval/runner.py:329`, `api/project/ai/tests/benchmark_models.py:525`
- `api/project/ai/config/tools/translators.py`, `field_mappings.py`, `routes._build_action` (filter-shape normalisation + fail-closed export guard)
- `api/project/ai/tests/test_async_tool_dispatch_gate.py` (new — acceptance gate)

**Discovered**: 2026-07-17 during the sibling `prop-grounding-0709` M3 Phase-3 live run (`9efaf069`), chasing a null `tier_hit` column. Reproduced through `/execute` with `AI_EXECUTE_ENABLED=true`. `malcolm_api:list_fields` — a long-shipped, non-grounding tool — failed identically, establishing the defect as substrate-level rather than grounding-specific.

**Issue** — three coupled defects, all in the tool-execution path:

1. **Async dispatch (the Patch 16 defect, now confirmed real).** All 19 `@tool`s in `agent/tools.py` are `async def`, so their `.func` is `None`, but the entire wrapper chain was sync — every dispatch raised `NotImplementedError: StructuredTool does not support sync invocation`. `_tool_executor` had **never executed a single tool**.
2. **UI-intent → registry translation never wired.** `ToolManifest.resolve()` (`config/tools/catalog.py:69`) had **zero callers repo-wide**. The LLM emits UI-level names from `config/commands/*.yml` (`arkime:export`, `netbox:search`, …); the audited registry is keyed by `@tool` names (`arkime:export_pcap`, `netbox:lookup_device`, …). Every dispatch degraded to `outcome=skipped, tool not in audited registry`. **Async dispatch alone would not have made one tool run.**
3. **Downstream fallout, visible only once dispatch worked.** LLM-authored `filters` routinely arrives as a list of objects; every consumer expected a dict, and commit `39196dbb` had degraded non-dicts to `{}` — which the ECS→Arkime converter renders as the match-all `"*"`. Combined with `arkime_export_pcap`'s `date=-1`, an approved *narrow* export could execute as **the entire capture across all time**: 7 of 20 rehearsal runs, 3/3 on the scripted demo query. Post-M4 those calls **actually executed**; only an incidental Arkime 401 prevented a full-capture dump, and the graph still recorded `outcome: success`.

**Action (applied across 5 commits on `langchain-poc`, 2026-07-20)**:
- `ecbddbef` — `coroutine=` twins at both middleware layers (sync/async twins share one `AuditEntry`-shaping body so the telemetry-drain projection cannot drift); `_tool_executor` → `async def` awaiting `bound.ainvoke`; **nine** graph drivers → `ainvoke` (the M4 plan had listed five — the four unlisted were the two MCP entrypoints and two runners hidden inside `asyncio.to_thread(graph.invoke, ...)`); `await abuild_all_tools` replacing the sync builder, which **refuses to run in a live event loop and had been silently degrading the registry 34 → 20 tools, dropping all 14 MCP tools**; `ToolManifest.resolve()` wired at `graph.py:308`, deliberately **after** `enforce_allowlist`/`detect_destructive` because `manifest.yml` keys `destructive: true` by UI name — translating earlier would defeat the HITL gate.
- `581ac14f` — acceptance gate, 7 tests, all driving the real compiled graph via `graph.ainvoke`; **mutation-verified** (each half of the fix reverted, original defect reproduced).
- `fce34e5d` + `b49ef308` — `normalize_filters()` coerces the known LLM filter shapes to one dict; `arkime_export` reads `filters`; `routes._build_action`'s duplicate of the same defect fixed.
- `b38e4f35` — **`arkime_export_pcap` now FAILS CLOSED**, refusing an empty or `"*"` expression and returning `{"error": ..., "refused": true}` rather than calling Arkime. The guard lives **in the tool**, so every caller (agent, MCP, `/execute`) is covered rather than just the translator path. This is the durable half: shape coverage is best-effort and will always lag the model, whereas the refusal does not depend on it. Search/open tools are deliberately **not** guarded — "show me everything" is a legitimate search, not a legitimate export.

**Verification** — two distinct evidence classes, deliberately not conflated:
- **Hermetic**: suite 1594 passed / 18 skipped / 1 xfailed (from a 1548 baseline). *Author-reported from commit trailers; this fork has no CI and no pytest in the api container, so it is not independently reproducible from the repo.*
- **Live (Phase 3, rlyeh)**: 34-tool registry confirmed; full HITL export chain dispatching with the correct expression (`safety_single(arkime:export)` → `tool_selector` → [interrupt] → `confirm_endpoint(approved)` → `arkime:export_pcap` `{"outcome":"success","node_name":"tool_executor","duration_ms":4}`); `tier_hit` populating. **The live run is what found defect 3** — no hermetic test could have, because the dangerous path only becomes reachable once dispatch works.

**Downstream**: closes `prop-grounding-0709`'s **OQ-007 runtime mirror**, recorded in that tree's M3 Phase-3 sign-off as structurally impossible.

**Land via**: milestone **M4 — async-tool-execution** (`docs/ai-integration/prop-langgraph-0513-langgraph-migration/M4-async-tool-execution/`), landed directly on `langchain-poc` — production-fix lane, separate from the proposal-text revision lane. Note that M4 executed **without** the pre-execution review pass `AGENTS.md:50-55` requires; a retrospective review was conducted rather than waived, and the plan defects it found (notably the five-vs-nine callsite census) are recorded in the iteration file's *Plan defects surfaced during execution* section.

---

## Summary

| # | Target | Action | Land path |
|---|---|---|---|
| 1 | `malcolm-ai-integration.md:510` | Add reversal marker | Same MR |
| 2 | `AI_BRANCH_OVERVIEW.md:296` | Historicize claim (strikethrough + note) | Same MR |
| 3 | `onboarding-05-08-2026.md` (§2 intro) | Append 2026-05-13 update block | Same MR |
| 4 | `proposals/README.md` (lines 3–5, 17–30) | Rewrite intro + structure to point at vendored SOP | Same MR |
| 5 | `rafe-notes.md:7` | Strike `any-llm gateway` item | Same MR |
| 6 | `sops/.../malcolm-fork-sop-recreation-2026-05-08/` (entire tree) | `git rm -r` per OQ-8 | Same MR |
| 7 | ~~Proposal P1.1 (line 213) — `langchain-mcp-adapters` pin window~~ | **SUPERSEDED by Patch 11** — the proposed `>=0.2.0,<0.2.2` window is also unusable | — |
| 8 | Proposal P2.1 (lines 238–243) — `langchain_provider` values | Use `langchain_*` prefix; absorb singular-`investigation` footnote | Next proposal-text revision |
| 9 | Proposal P2.3 (lines 274–287) — `workflow_step_planner → safety_gate` edge | Diagram explicitly OR re-route in M2-I2-01 | After M2-I2-01 decision |
| 10 | Proposal P2.2 (lines 262–273) — saver DI + `version` semantics + rollover note | Clarify | Next proposal-text revision |
| 11 | Proposal P1.1 (line 213) — bump langchain-* + langgraph to 1.x; restore `>=0.2.2,<0.3` adapter window | Replace pin block | Next proposal-text revision (applied at integration commit `bd2b4022`) |
| 12 | Proposal P2.2 (lines 262–273) — `OpenSearchSaver.put_writes` scripted_upsert + `put` bounded retry-on-conflict | Add write-path clarifications | Next proposal-text revision (applied at `343b2f75` + `21dd766a`) |
| 13 | Proposal P4.2 (lines 368–375) — `/confirm` clears `pending_confirmation` on resume; 409 path becomes reachable | Tighten resume-contract description | Next proposal-text revision (applied at `6566f96a`) |
| 14 | Proposal P2.2 + P6.1 — register `malcolm_ai_traces` index template alongside checkpoints; attach `LangGraphSpanCallbackHandler` to runtime graph via `.with_config({"callbacks": [...]})` gated by `MALCOLM_AI_TRACING_DISABLED` | Add bootstrap + runtime-wiring directives | Next proposal-text revision (applied at `56d0b0fb`) |
| 15 | `api/project/ai/agent/safety.py` — rewire `_safety_two_step_impl` to use `_render_safety_system_prompt(state)` (routing-shortcut catalogue, both steps); delete dead `_tool_catalog` function + stale NOTE comment + unused `BaseTool` / `build_all_tools` imports | Apply | Post-M3 follow-up commit (applied at `5aaa360b`) |
| 16 | `_tool_executor` + production direct-HTTP `@tool`s — sync `StructuredTool` over `async def` raises `NotImplementedError` under langchain-core>=1.0 (~~Flask `/ask` sync `graph.invoke()` silently degrades to `intent=unknown`~~ — that symptom attribution was wrong) | **Symptom MISDIAGNOSED (→ Patch 18); DEFECT REAL and APPLIED.** The `intent=unknown` symptom traces to missing `configurable.models` in `/ask`'s RunnableConfig, not to the async-tool path — but the async-tool defect itself was real and total: `_tool_executor` could execute no tool at all. Fixed by milestone M4. | **Applied 2026-07-20** at `ecbddbef` + `581ac14f` (see Patch 20) |
| 17 | Proposal text (lines 160, 189, 538) — `malcolm_ai_threads-*` → `malcolm_ai_checkpoints-*` with provenance note pointing at M1-I2-01 | Apply | Post-M3 follow-up commit (applied at `5aaa360b`) |
| 18 | `routes.py:_get_confirm_graph()` + `ask_route()` + new `config/models/factory.py` — bake `configurable.models.default` + `configurable.model_lookup` into the compiled graph via `.with_config({...})` so safety_single's `_invoke_with_fallback_chain` actually receives a model; per-request `"model"` body field opts into override via LangChain config-merge. Resolves the real `intent=unknown` regression that Patch 16 misdiagnosed. | Apply | Post-M3 follow-up commit (this iteration) |
| 19 | `docker-compose.override.yml` (dev-stack only) — add `extra_hosts: ["langfuse.dev.asgard.lan:172.16.37.70"]` to the api service so the container resolves the dev-cluster Langfuse ingress (host-side `/etc/hosts` entry doesn't propagate to containers). | Apply | Post-M3 follow-up commit (this iteration — test-stand lane) |
| 20 | `agent/middleware/{pagination,audit}.py` + `agent/graph.py` + 9 graph drivers + `config/tools/{translators,field_mappings}.py` — **the real Patch 16 fix**: `coroutine=` twins at both middleware layers, `_tool_executor` → `async def` awaiting `bound.ainvoke`, `abuild_all_tools` (the sync builder was silently dropping all 14 MCP tools, 34→20), `ToolManifest.resolve()` wired at `graph.py:308` (it had **zero callers**, so every LLM-emitted tool name missed the registry), LLM `filters` shape normalisation, and a **fail-closed** guard on unconstrained PCAP export. | Apply | **Applied 2026-07-20** via milestone M4 — `ecbddbef`, `581ac14f`, `fce34e5d`, `b49ef308`, `b38e4f35` |

Patches 1–6 are stabilization-time edits; patches 7–11 are M1 + M2-I1 execution-time discoveries (with Patch 11 superseding Patch 7); patches 12–14 are M2 Phase 3 deferred-verification discoveries — latent defects in M1-I2-01 / M2-I2-03 / M1-I2-05 deliverables that the MemorySaver-based unit suite couldn't catch, surfaced only by driving the live `OpenSearchSaver` through the `/confirm` HITL flow. Patches 15–17 are the first post-M3 follow-up: 15 + 17 are mechanical alignment landed in a single commit; 16 was documented as deferred-investigation but its hypothesis (sync `StructuredTool` over async `@tool`) turned out to be misdiagnosis — see the misdiagnosis note prepended to its section and **Patch 18** for the real root cause + fix. Patches 18 + 19 are the second post-M3 follow-up landed during the 2026-06-10-evening UI-prep iteration: 18 is the actual `/ask` routing-regression fix (the symptom Patch 16 was written to address); 19 is the dev-stack DNS wiring required for Langfuse traces to reach the dev cluster from inside the api container. No cross-session coordination required. **Patch 20** is the third post-M3 follow-up, landed 2026-07-20 as milestone M4: it is **the fix Patch 16 anticipated**. The June entry was right that the defect existed and wrong only about which symptom it caused — a distinction worth preserving, because "misdiagnosed" was carried in this ledger for five weeks in a way that read as "not a real defect", and during those five weeks `_tool_executor` could not execute a single tool. **The transferable lesson**: when a hypothesis is disproved *as an explanation of a symptom*, that is not evidence against the mechanism it describes; the two need separate dispositions. Patch 16's re-open condition was also scoped too narrowly (it awaited "a future change" wiring a sync caller into the dispatch path, when every existing caller was already on it and merely never reached the dispatch line), and its proposed reproduction through Flask `/ask` would have come back negative because `/ask` pauses at `interrupt_before` before reaching the executor.

## Exit criteria — SOP Phase 7

- [x] Audit findings F1, F2 applied to proposal (2 concerns)
- [x] Audit findings F3, F4 applied as optional polish (2 informational)
- [x] Supersession patches enumerated with land paths (6 entries, all "Same MR" — patches 1–6)
- [x] No substantive content changes since audit → no re-audit required
- [x] Patches actually applied at MR commit time — applied 2026-06-10 in M3-I2-07 (commit `559d1510`)
- [x] Patches 8–10 (M1-execution-discovered) folded into proposal text — applied 2026-06-10 in M3-I2-07 (commit `559d1510`) — Patch 7 superseded by Patch 11 (not applied); Patch 9 `workflow_step_planner → safety_gate` ratified per M2-I2-01 landing
- [x] Patch 11 (M2-I1-03 execution-discovered, supersedes Patch 7) folded into proposal text — applied 2026-06-10 in M3-I2-07 (commit `559d1510`)
- [x] Patches 12–14 (M2 Phase 3 deferred-verification discoveries) folded into proposal text — applied 2026-06-10 in M3-I2-07 (commit `559d1510`)
- [x] Patch 15 (post-M3 — `_safety_two_step_impl` rewire + `_tool_catalog` deletion) applied — landed 2026-06-10 post-M3 follow-up commit (`5aaa360b`)
- [x] Patch 16 (post-M3 — sync `StructuredTool` over `async def` defect) — **symptom attribution misdiagnosed** (superseded by Patch 18 after the 2026-06-10-evening live reproduction showed the `intent=unknown` root cause was the `/ask` route's RunnableConfig missing `configurable.models`), **but the defect itself was real and is now APPLIED** — landed 2026-07-20 at `ecbddbef` + acceptance gate `581ac14f` via milestone M4. Reproduced 2026-07-17 through `/execute`, not `/ask`; it was never latent — `_tool_executor` could execute no tool at all. See **Patch 20**.
- [x] Patch 20 (post-M3 — M4 async tool dispatch + `ToolManifest.resolve()` wiring + fail-closed PCAP export) applied — landed 2026-07-20 across `ecbddbef`, `581ac14f`, `fce34e5d`, `b49ef308`, `b38e4f35`
- [x] Patch 17 (post-M3 — proposal text `malcolm_ai_threads-*` → `malcolm_ai_checkpoints-*` catch-up) applied — landed 2026-06-10 post-M3 follow-up commit (`5aaa360b`)
- [x] Patch 18 (post-M3 — `/ask` RunnableConfig wiring: `_get_confirm_graph` bakes `configurable.models.default` + `configurable.model_lookup`; `ask_route` opts into per-request `model` override; new `config/models/factory.py`) applied — landed 2026-06-10 post-M3 follow-up commit (this iteration)
- [x] Patch 19 (post-M3 — dev-stack `docker-compose.override.yml` `extra_hosts` for `langfuse.dev.asgard.lan`) applied — landed 2026-06-10 post-M3 follow-up commit (this iteration)
