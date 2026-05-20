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

## Summary

| # | Target | Action | Land path |
|---|---|---|---|
| 1 | `malcolm-ai-integration.md:510` | Add reversal marker | Same MR |
| 2 | `AI_BRANCH_OVERVIEW.md:296` | Historicize claim (strikethrough + note) | Same MR |
| 3 | `onboarding-05-08-2026.md` (§2 intro) | Append 2026-05-13 update block | Same MR |
| 4 | `proposals/README.md` (lines 3–5, 17–30) | Rewrite intro + structure to point at vendored SOP | Same MR |
| 5 | `rafe-notes.md:7` | Strike `any-llm gateway` item | Same MR |
| 6 | `sops/.../malcolm-fork-sop-recreation-2026-05-08/` (entire tree) | `git rm -r` per OQ-8 | Same MR |

No `Tracked OQ` land paths used. No `Pending-action-note` land paths used. No cross-session coordination required. No defer-with-rationale patches.

## Exit criteria — SOP Phase 7

- [x] Audit findings F1, F2 applied to proposal (2 concerns)
- [x] Audit findings F3, F4 applied as optional polish (2 informational)
- [x] Supersession patches enumerated with land paths (6 entries, all "Same MR")
- [x] No substantive content changes since audit → no re-audit required
- [ ] Patches actually applied at MR commit time (deferred to Phase 8 stabilization + MR creation)
