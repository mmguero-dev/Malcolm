---
title: "Session Handoff: prop-grounding-0709 Phase-7 OQs resolved, two round-2 re-reviews outstanding"
type: note
permalink: prop-grounding-0709/planning/session-handoff-2026-07-13-phase7-rereviews-pending
date: 2026-07-13
author: rcooley + Claude Opus 4.8
purpose: hand off the prop-grounding-0709 initiative after a crash-terminated Phase-7 review loop; reconstructed retroactively from the session transcript
---

# Session Handoff — 2026-07-13

> ## ✅ SUPERSEDED 2026-07-14 — every open item below is CLOSED.
>
> The two outstanding round-2 re-reviews (**M1-I1**, **M1-I2**) were re-dispatched and
> **both returned `pass-with-concerns`** — no blockers. All six iterations are now
> round-2-clean against the Phase-7 changes, so **`ready` is earned** and the
> milestone-index no longer overclaims. Dispositions:
>
> | Open item (below) | Outcome |
> |---|---|
> | #1 `milestone-index.md` overclaims | **Closed** — reconciled; the `ready` claim is now true and the crash + correction are recorded in the decision history. Frontmatter date fixed. |
> | #2 Run the two round-2 re-reviews | **Closed** — both landed `pass-with-concerns` (2026-07-14). |
> | #3 OQ-007 never written into `M2-I1-03` | **Closed** — ownership made explicit: **03 joins and computes, 05 emits.** |
> | #4 Commit the Phase-7 batch | **Closed** — committed. |
> | #5 Branch unpushed | **Open by choice** — operator elected not to push. |
> | #6 Phase 8 tracker export | **Still deferred** (`plan-tree-only`) — not a gap. |
>
> The re-reviews also surfaced **four new non-blocking defects, all folded in** — most
> importantly a **destructive-reindex data-loss hazard** (`create_knowledge_index()` is a
> delete-then-put reachable from the MCP tool `build_knowledge_base`; repointing
> `_RAG_INDEX` at `malcolm-ai-grounding` would let any `build_knowledge_base` call silently
> wipe the grounding corpus). See the **2026-07-14** entry in `milestone-index.md` for the
> full list. **Read that entry, not this file, for current state.** This file is retained
> as the historical record of the crash.
>
> ---
>
> **⚠️ CRASH-TERMINATED SESSION — WRAPPED RETROACTIVELY.**
> The authoring session (`b09facc4`, 2026-07-10 → 2026-07-13T10:24) was killed
> by a machine reboot at **2026-07-13 10:54** while **mid-review-loop**. It never
> got a clean wrap. This note was reconstructed from the session transcript plus a
> read-only inspection of the working tree. **Two round-2 re-reviews it had
> dispatched never returned**, and the milestone index was advanced *optimistically*
> ahead of them — see [Open items](#open-items). Treat the plan-tree state as
> **claimed-`ready` but not fully re-review-verified.**

## TL;DR

`prop-grounding-0709` (Grounding RAG + telemetry + model-fitness = roadmap
**Initiative A**) went from a draft exec-summary to a **stable, audit-passed
proposal**, then through the `hierarchical-initiative-planning` SOP **Phases 1–7**:
3 milestones, 6 iterations, **34 issues**, full Phase 5–6 review loop, and **all 7
open questions resolved by the decider (rcooley) on 2026-07-13**.

The Phase-7 resolutions materially changed **three** iterations (M1-I1, M1-I2,
M2-I1), so all three were archived to `-r1.md` and re-dispatched for round-2
re-review. **Only M2-I1's round-2 landed** (`pass-with-concerns`). **M1-I1's and
M1-I2's round-2 re-reviews died with the machine.** The Phase-7 working-tree batch
(~20 entries) is **uncommitted** by operator choice.

Read top-to-bottom; no prior session context required.

---

## What got done

| Work | Landed state | Ref |
|---|---|---|
| **Proposal formalized + stabilized** — `research-and-proposal-authoring` SOP Phases 1–8 end-to-end: scope → prior-art/boundary → 5 parallel research slices → synthesis → draft → overlap audit (`pass-with-concerns`, 0 blockers) → revision + 4 supersession markers on the roadmap → **Status: Stable** | **committed (unpushed)** | `4a00ab2d` |
| **Phase-9 case study** — `sops/research-and-proposal-authoring/case-studies/grounding-telemetry-fitness-2026-07-09.md` (prefix `GR-F`; the synthesizer subagent no-op'd, so it was authored directly) | **committed (unpushed)** | `89b4dc56` |
| **HIP SOP Phases 1–4** — plan tree scaffolded (tracker-config `plan-tree-only`, labels, AGENTS, milestone-index) + 3 parallel milestone planners → 3 milestones / 6 iterations / **33 issues**, 7 OQs seeded and bidirectionally linked | **committed (unpushed)** | `f1130542` |
| **HIP SOP Phases 5–6 — review loop** — 6 iteration reviews (4 `pass-with-concerns`, 2 `needs-revision`) → consolidated revision → both re-reviewed to `pass-with-concerns`; 3 milestone reviews all `needs-iteration-revision` **forced solely by the open-OQ gate** (plan quality `ready`-class on all three); milestones → `reviews-complete` | **committed (unpushed)** | `0b529503` |
| **HIP SOP Phase 7 — OQ resolution** — all **7 OQs resolved** by rcooley; moved to `open-questions/resolved/`; index regenerated; new issue **M1-I1-07** (corpus vendoring + UUID reconciliation); resolutions baked into all six iterations (**all 34 issues now read `Open Questions: none`**); milestone index advanced to `ready`; handoff-record updated | **UNCOMMITTED** (~20 dirty entries) | working tree |
| **Round-2 re-review of M2-I1** (corpus-fitness-eval) after Phase-7 changes → `pass-with-concerns` | **UNCOMMITTED** | working tree |

> **Not mine:** `a7767d3c`, `21dc3c6d`, `af769320`, `8231f8d7` on this branch belong to
> the concurrent **`prop-dspy-route-0709`** thread. Don't attribute them here.
> All 8 branch commits (mine + theirs) are **unpushed** — `origin/langchain-poc` is 8 behind.

### The uncommitted Phase-7 batch (do not lose)

```
 M  M1-ground/iteration-1-grounding-corpus-and-tier0.md      # + M1-I1-07 vendoring issue
 M  M1-ground/iteration-2-tiered-retrieval.md                # OQ-001/002 baked in; M1-I1-07 ↔ M1-I2-03 edge
 M  M2-evaluate/iteration-1-corpus-fitness-eval.md           # OQ-004/007 baked in
 M  M2-evaluate/iteration-2-model-fitness-matrix.md          # OQ-005 baked in
 M  M2-evaluate/review-iteration-1-corpus-fitness-eval.md    # <-- the ONE round-2 re-review that landed
 M  M3-observe/iteration-1-telemetry-index-and-producer.md   # OQ-006/007 baked in
 M  M3-observe/iteration-2-dashboards-and-retention.md       # OQ-006 baked in
 M  milestone-index.md                                       # OVERCLAIMS -- see Open items #1
 M  open-questions/index.md                                  # regenerated: all resolved
 RM open-questions/OQ-001..OQ-007  ->  open-questions/resolved/OQ-001..OQ-007   (7 renames)
 M  ../proposals/prop-grounding-0709/handoff-record.md       # #964 demoted to refresh concern
 ?? M1-ground/review-iteration-1-grounding-corpus-and-tier0-r1.md   # round-1 archive
 ?? M1-ground/review-iteration-2-tiered-retrieval-r1.md             # round-1 archive
 ?? M2-evaluate/review-iteration-1-corpus-fitness-eval-r1.md        # round-1 archive
```

---

## Review-loop state — EXACTLY where it died

The Phase-7 OQ resolutions materially changed three iterations. Per the SOP, each had
its round-1 review archived to `-r1.md` and a **fresh round-2 reviewer dispatched**.
Three were dispatched. **One returned.**

| Iteration | Round-1 (Phase 5) | Materially changed by Phase 7? | Round-2 (post-Phase-7) | Live review file says |
|---|---|---|---|---|
| **M1-I1** grounding-corpus-and-tier0 | `pass-with-concerns` | ✅ gained **M1-I1-07** (corpus vendoring + UUID reconciliation, from OQ-004) | ❌ **NEVER LANDED** | still **Round 1**, 2026-07-10 |
| **M1-I2** tiered-retrieval | `pass-with-concerns` | ✅ OQ-001/002 baked in; new **M1-I1-07 ↔ M1-I2-03** edge | ❌ **NEVER LANDED** | still **Round 1**, 2026-07-10 |
| **M2-I1** corpus-fitness-eval | `pass-with-concerns` | ✅ OQ-004 vendored gold source + OQ-007 label join | ✅ **`pass-with-concerns`** (2026-07-13) | **Round 2** ✔ |
| M2-I2 · M3-I1 · M3-I2 | `pass-with-concerns` (M2-I2 + M3-I2 after a Phase-5 round 2) | ✳️ decisions baked in, **not** materially re-scoped | n/a — no re-review required | Round 1 / Round 2 as committed |

**⇒ The "two re-reviews left" are: `M1-I1` and `M1-I2`, round-2, post-Phase-7.**
Both archives (`-r1.md`) exist; both live review files are still the untouched Round-1
copies. Re-dispatch with the canonical `iteration-reviewer.md` template.

---

## Open items

### 1. ⚠️ `milestone-index.md` overclaims — reconcile BEFORE trusting `ready`

The uncommitted `milestone-index.md` was advanced *while the re-reviewers were still
running* (the session wrote it in parallel to save a turn). It currently asserts, in the
Phase-7 decision-history entry:

> "M1-I1, M1-I2, M2-I1 re-reviewed (round 2) after the material changes.
> **Status advances: M1, M2, M3 → `ready`. The plan is execution-ready.**"

**Two of those three re-reviews never happened.** So `M1: ready` is not yet earned.
Either (a) run the two re-reviews and let the claim become true, or (b) downgrade M1 to
`reviews-complete` until they land. Do **not** start executing M1-I1 on the strength of
that line. *(Also: the file's frontmatter still says `last-updated: 2026-07-09` — should
be `2026-07-13`.)*

### 2. Run the two outstanding round-2 re-reviews — **M1-I1** and **M1-I2**

See the table above. These are the direct continuation of the killed loop.

### 3. Known non-blocking gap: **OQ-007's impact was never written into M2-I1-03**

Flagged by M2-I1's round-2 reviewer (the last verdict the session ever produced).
Verified against the working tree:

- **OQ-007** resolved to an **eval-corpus join**: every corpus-fitness query carries a
  labeled `tier_expected` field; the scorer **joins on it** rather than inferring it, and
  `tier_correct` is the deterministic comparison against that label. No runtime heuristic.
- That decision was baked into **M2-I1-01** (the corpus authoring carries the label column)
  and **M2-I1-05** (the tier-attribution emitter consumes it).
- **`M2-I1-03` — the judge-free UUID qrels scorer — never mentions `tier_expected` at all.**
  Its description covers only recall@k / MRR / nDCG + citation exact-match. But 03 *is* the
  scorer that performs the join and computes `tier_correct`.
- The iteration's own OQ-triage line reinforces the omission: *"Their decisions are folded
  into `M2-I1-01` and `M2-I1-05`"* — **`M2-I1-03` is not listed.**

**Non-blocking** (traceability, not correctness — the semantics are correctly specified in
01 and 05). Fix = add the `tier_expected` join + `tier_correct` computation to M2-I1-03's
description and add `M2-I1-03` to the OQ-007 `blocks-issues` / triage line.

### 4. Commit the prop-grounding-0709 Phase-7 batch

~20 dirty entries (listed above), **deliberately left uncommitted by the operator** this
pass. It includes 7 file renames into `open-questions/resolved/` — stage with `git add -A`
on the plan-tree dir so the renames are detected. **Stage only
`docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/` +
`docs/ai-integration/proposals/prop-grounding-0709/handoff-record.md`** — a concurrent
thread owns `prop-dspy-route-0709/`. Suggested message:
`planning(prop-grounding-0709): Phase 7 OQ resolution — all 7 resolved, milestones ready`
(amend the "ready" claim per item #1).

### 5. Branch is 8 commits unpushed

`origin/langchain-poc` is 8 behind; 4 of those commits are this thread's, 4 belong to
`prop-dspy-route-0709`. Nothing has been published. Push is an explicit-direction call.

### 6. Phase 8 (tracker export) remains deferred

`tracker-config.md` is `plan-tree-only`, mirroring both sibling trees. Unchanged; not a gap.

---

## Material decisions made this session

Ratified — do not re-litigate.

1. **Scope = full roadmap Initiative A, three milestones.** A2 (telemetry) was first
   deferred on the "A2 is less important right now" steer, then **added back as a
   milestone** on operator instruction. Initiative B remains a separate future proposal.
2. **One proposal, three milestones — not two proposals.** A3's corpus-fitness eval exists
   to choose A1's corpus shape; splitting would cut through the tightest coupling.
3. **Consume, never fork.** M2 (P3+P4) **consumes** `prop-dspy-route-0709/P1` (corpus store,
   `route_metric`/`param_score`, CI floor). It does not rebuild the harness. Corpus dirs stay
   physically separate: routing at `tests/eval/corpus/*.jsonl`, corpus-fitness at
   `tests/eval/corpus_fitness/`.
4. **"Extend, don't build" — independently audit-verified.** `rag.py` already ships a
   `malcolm_knowledge` k-NN index with hybrid BM25+kNN; `config/dashboards/*.yml` is already
   a UUID-keyed catalog; `benchmark_models.py` is already ~80% of the matrix runner. This is
   why Initiative A fits ~4 weeks, not a quarter.
5. **Roadmap/proposal OQ-003 (telemetry index naming) → `malcolm_ai_telemetry-*`
   (underscore)**, overriding the roadmap's hyphenated prose. The whole repo is
   `snake_case-suffix`; migration cost zero. **NB:** this is *distinct* from the plan tree's
   own `OQ-003` (Tier-0 grouping) — the collision is disambiguated in `milestone-index.md`.

### The 7 plan-tree OQs — all resolved 2026-07-13 (decider: rcooley)

| OQ | Resolution |
|---|---|
| **OQ-001** embedder | `nomic-embed-text`, **768-d, cosine** — reindex off the 4096-d `l2` vectors is **mandatory** |
| **OQ-002** index topology | **Single `malcolm-ai-grounding`** index (`tier`/`uuid` keyword fields); **`malcolm_knowledge` retired** |
| **OQ-003** Tier-0 grouping | **Reuse the `config/dashboards/*.yml` file split** — zero new taxonomy |
| **OQ-004** corpus SoT / #964 | **VENDOR** — *a new option the decider chose over the three offered.* Vendor Seth's `llm-doc` corpus in-tree at a pinned commit, with a refresh + bidirectional UUID-reconciliation procedure. Vendored corpus = **content** SoT; `config/dashboards/*.yml` = **UUID keyspace**. **This converts cisagov#964 from a blocker into a refresh concern** and added issue **M1-I1-07**. |
| **OQ-005** matrix runner | Thin **`matrix_runner.py`** on `prop-dspy-route-0709/P1`; telemetry from Ollama `/api/generate` + `/api/ps`; **peak RSS/RAM-delta** substitutes for VRAM on CPU-only classes |
| **OQ-006** telemetry coupling | **Same-cluster** (agent introspection must query it; failure-mode coupling **explicitly accepted**) + **env-tunable** ISM retention (~30–90d default) and redaction depth |
| **OQ-007** `tier_expected` | **Eval-corpus join** — labeled corpus field; M3 runtime telemetry mirrors the identical definition. **No runtime heuristic.** *(See Open item #3 — not fully written into M2-I1-03.)* |

---

## Execution gotchas the planners surfaced (for whoever runs M1)

- **M1-I2**: `_DIRECT_TOOL_NAMES` hardcodes a `len(...) == 16` test invariant
  (`api/project/ai/agent/tools.py:637-640`). Adding the two grounding `@tool`s
  (`grounding:search_dashboards`, `grounding:get_dashboard_detail`) **requires bumping it
  to 18**, or the test fails.
- **M3-I1**: shipped telemetry writes to `{prefix}-000001` with *"no ISM rollover yet"*
  (`api/project/ai/agent/tracing.py:364-380`). The rollover write-alias + ISM policy are
  genuinely **net-new**, not an extension.
- **OQ-001's reindex is not optional** — the existing vectors are 4096-d `l2`; the decision
  is 768-d cosine.

---

## Information sources — what to load next session

Relative to repo root. Read in order:

1. **This file** — situational brief.
2. `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/milestone-index.md`
   — master status + full decision history. **Read Open item #1 first; it overclaims.**
3. `docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md` — the **stable
   proposal**; the binding source for every iteration.
4. `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/M1-ground/iteration-1-grounding-corpus-and-tier0.md`
   — 7 issues incl. the new **M1-I1-07** vendoring; the first thing to execute.
5. `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/M1-ground/iteration-2-tiered-retrieval.md`
   — 6 issues; the second of the two un-re-reviewed iterations.
6. `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/M2-evaluate/review-iteration-1-corpus-fitness-eval.md`
   — the **one round-2 re-review that landed**; its "Issue Quality" section is the model for
   the two outstanding ones, and it is where the OQ-007/M2-I1-03 gap is recorded.
7. `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/open-questions/resolved/`
   — all 7 resolutions with full options/rationale.
8. `docs/ai-integration/sops/hierarchical-initiative-planning/Standard Procedure.md` (v1.3) —
   the binding planning SOP; Phase 5 defines the re-review loop.
9. `docs/ai-integration/proposals/prop-grounding-0709/handoff-record.md` — proposal→planning
   handoff checklist.
10. `docs/ai-integration/prop-langgraph-0513-langgraph-migration/session-handoff-2026-06-08-m2-start.md`
    — worked example of the execution phase that follows planning (worktree etiquette,
    subagent-prompt gotchas, live-test ergonomics). Relevant once M1 starts executing.

---

## Things explicitly NOT to do

- **Do not touch `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/`** — a
  concurrent thread owns it. Four of this branch's unpushed commits are theirs.
- **Do not push `origin/langchain-poc`** without explicit direction. 8 commits unpushed.
- **Do not start executing M1-I1** on the milestone index's `ready` claim until the two
  outstanding re-reviews land (Open items #1 + #2).
- **Do not re-run the proposal SOP** — `grounding-telemetry-fitness-07-09-2026.md` is
  **Stable** and audit-passed. Deviations discovered during execution go into
  `proposals/prop-grounding-0709/supersession-patches.md`, not into the proposal text.
- **Do not re-litigate the 7 OQ resolutions.** They are decider-ratified.

---

**End of handoff.** The plan is one review loop away from execution-ready.
