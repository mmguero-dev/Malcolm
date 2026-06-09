# Supersession Patches — prop-langgraph-0513

**Companion to**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
**SOP**: research-and-proposal-authoring v1.2 — Phase 7 deliverable
**Date**: 2026-05-13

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

Patches 1–6 are stabilization-time edits; patches 7–11 are execution-time discoveries (with Patch 11 superseding Patch 7). No cross-session coordination required. No defer-with-rationale patches.

## Exit criteria — SOP Phase 7

- [x] Audit findings F1, F2 applied to proposal (2 concerns)
- [x] Audit findings F3, F4 applied as optional polish (2 informational)
- [x] Supersession patches enumerated with land paths (6 entries, all "Same MR" — patches 1–6)
- [x] No substantive content changes since audit → no re-audit required
- [ ] Patches actually applied at MR commit time (deferred to Phase 8 stabilization + MR creation)
- [ ] Patches 7–10 (M1-execution-discovered) folded into proposal text at next revision
