# Phase 6 Overlap Audit — prop-dspy-route-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 6 (MANDATORY GATE)
**Auditor**: independent reader (did not author the proposal)
**Date**: 2026-07-09
**Document under audit**: `docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md`

## Verdict

`needs-revision`

## Summary

The proposal is well-scoped, honest about its adjacency to `prop-langgraph-0513`, and its cross-project blast-radius claim (dev-only `dspy`/`litellm`, litellm-free runtime) verifies clean. But it was authored against the ADR-007 body without reading the **post-M3 supersession patches (15–19)** that landed on its own base branch: one of the three "known defects" its T4 phase claims to fix — the `_safety_two_step_impl` two-step rewire — is **already shipped (Patch 15)**, and a second (the sync-over-async `StructuredTool` defect) was **misdiagnosed and reframed as latent by Patch 18**. That already-shipped defect (Category 4) plus a phase-header convention break (Category 6) are both blocker-class, forcing `needs-revision`.

## 1. Tool / concept overlap

| Tool / concept | In new proposal | In sibling | Verdict | Resolution |
|---|---|---|---|---|
| `dspy` library + MIPROv2/GEPA optimizers | Background:34-36, P4-P5 | Nowhere (grep: no `dspy` in `api/` or `docs/adr/`) | clean | Introduce as dev-only group; greenfield |
| `litellm` (transitive) | Background:38-40, P4.1:293, Risks:478 | ADR-007 Decision Driver 4 (supply-chain); roadmap A3 exec-summary:132,154 ("LiteLLM dev endpoint", "security-vintage check") | complementary | Dev-only + pin `<=1.82.6`; directly answers roadmap A3's open LiteLLM-vintage question |
| Eval corpus + scoring (`benchmark_models.py`) | P1.1/P1.3 | prop-langgraph-0513 P7.1 (migration:44,495); roadmap A3 (exec-summary:60,133) | complementary | Extend, keep 14-query baseline comparable (as stated) |
| CI floor gate | P1.2:190 | ADR-007 §Validation P7.1 (adr:347-359) | complementary | Extends, not competes (proposal states this) |
| Model-card `temperature`/`seed` | P3.1:253 | prop-langgraph-0513 owns `ModelDef`+loader (migration:196,245) | complementary | Additive optional fields; not shipped (verified absent in `catalog.py`) |
| `ToolSelection` / `render_tool_prompt` bake | P6.1 | prop-langgraph-0513 substrate (ToolSelection at migration:296) | complementary | Optimize contents, preserve contract |
| Routing telemetry index | P2.3:234 | roadmap A2 `malcolm-ai-telemetry-*` (exec-summary:49); shipped `malcolm_ai_traces-*` | conflict (naming) | Proposal already flags "align before landing"; note shipped indices use underscores |
| Confidence / abstention | P3.2 | None; roadmap R7 explicitly OUT | clean | — |
| Two-step defect fix (T4-a) | P2.1:220 | **Patch 15 (already applied)** | **duplicate/conflict** | See F1 — remove; already shipped |
| sync-async `StructuredTool` fix (T4-c) | P2.1:224 | Patch 16 (misdiagnosed) → Patch 18 | duplicate/stale | See F3 — re-characterize as latent |
| `safety_disabled` dead-TODO fix (T4-b) | P2.1:223 | Genuinely open (graph.py:189 TODO present) | clean | Valid work |

## 2. Filesystem-artifact overlap

Files the proposal creates (all confirmed absent — clean):
- `api/project/ai/tests/eval/corpus/*.jsonl` — no `tests/eval/` dir exists. clean.
- `api/project/ai/tests/test_routing_accuracy.py` — absent. clean.
- `api/project/ai/tests/test_routing_adversarial.py` — absent. clean.
- Spike script under `docs/ai-integration/proposals/prop-dspy-route-0709/spikes/` — dir exists (empty). clean.

Files the proposal edits (exist; overlap check):
- `api/project/ai/tests/benchmark_models.py` (P1.1/P1.3), `api/project/ai/agent/safety.py` (T4/P6) — **touched by ≥2 sources**: the DSPy proposal AND already-merged Patch 15/18 (safety.py: 183 lines changed; benchmark_models.py: 532 lines changed vs the stale M3-I2 pointer). See F8 — the "in-flight" branch is actually already merged.
- `api/project/ai/agent/graph.py`, `config/models/catalog.py`, `config/models/factory.py`, `llm/prompts.py`, `agent/tracing.py` — all exist; none edited by any currently-in-flight branch. clean.

In-flight state: `git worktree list` shows `../SMART_malcolm-m3-i2` on branch `prop-langgraph-0513/M3-I2` @ `0830391e`, **no uncommitted changes**. `git merge-base --is-ancestor` confirms `0830391e` is an **ancestor of `langchain-poc`** — i.e., M3-I2 is already merged. The only working-tree modification on `langchain-poc` is `api/project/ai/tests/benchmark_results/results.jsonl` (uncommitted). No concurrent competing edit exists. (F8)

## 3. Boundary-claim verification

Boundary statement (proposal:436-437): "prop-langgraph-0513 owns the routing substrate (graph, `safety_*`, `ToolSelection`, `render_tool_prompt`, `fallback_chain`, `benchmark_models.py`); prop-dspy-route-0709 owns measuring/optimizing." **Substantively correct** — the migration effort produced all these artifacts. But two supporting citations are wrong:

- **`langgraph-migration-05-13-2026.md:63`** (cited at proposal:47 and proposal:448) — line 63 is a box-drawing border inside the ASCII architecture diagram (`┌────...┐`). It mentions none of the claimed concepts. Actual locations: `benchmark_models.py` at migration:23,44,495,596; `ToolSelection` at migration:296,475. And **`render_tool_prompt` appears nowhere in the migration proposal** — it is an ADR-007 §6 / landed-code artifact (adr:463), not migration-proposal content. → F4.
- ADR-007 P7.1 gate cite `docs/adr/007…:354` (proposal:79,196) — adr:354 is the "Acceptance threshold" bullet inside §Validation. Correct. ✓
- Roadmap A3 `…exec-summary.md:56` (proposal:451) → "### A3 — Eval harness and model-fitness matrix". ✓ Correct.
- Roadmap A3 recommendation-matrix `…exec-summary.md:61` (proposal:51) → the customer-facing recommendation-matrix bullet. ✓ Correct.
- Roadmap A2 `…exec-summary.md:47` (proposal:452) → "### A2 — Agent telemetry…". ✓ Correct.

Source-code citations verified: `safety.py:125` (`_SAFETY_SUFFIX`) ✓, `safety.py:227` (`_invoke_with_fallback_chain`) ✓, `graph.py:189` (safety_disabled dead-TODO) ✓, `factory.py:30` (`build_chat_model`) ✓, `benchmark_models.py:86` (`BENCHMARK_QUERIES`) ✓, `llm/prompts.py:69` (`render_tool_prompt`) ✓, `catalog.py` `structured_output` "loaded-but-ignored" ✓ (loaded at catalog.py:53; not consumed by factory.py). **`benchmark_models.py:413` for `has_params` is WRONG** (line 413 = `graph.invoke`; `has_params` is at 432/443/457/472) → F5. `safety.py:613` for the "single `with_structured_output` call" lands on the `_safety_single_impl` def (routing actually walks `_invoke_with_fallback_chain`); acceptable simplification.

## 4. Already-shipped check

The highest-cost class, and where this proposal breaks. Proposal was written against ADR-007's body (whose Patch index stops at Patch 14 and lists the two-step + sync-async defects as "Patch-15/16 candidates (flagged; not authored here)", adr:664). But **`git log --since="6 months ago"` and `supersession-patches.md` show Patches 15–19 landed post-M3**, after the ADR was frozen:

- **T4 defect (a) — two-step step-2 shortcut-name mismatch — ALREADY SHIPPED.** Patch 15 (commit `4591692e`; landed `5aaa360b`) rewired `_safety_two_step_impl`. `supersession-patches.md:494` = `[x] Patch 15 … applied`. Current `safety.py:811,949` carry "M3 post-supersession Patch 15" markers and the `build_all_tools()`-name lookup is gone. Proposal:220,271,493 still treat it as unfixed. → **F1 (blocker)**.
- **T4 defect (c) — sync-over-async `StructuredTool` — misdiagnosed/latent.** Patch 16 was documented-only, then **superseded by Patch 18** (`07afc00d`): the `intent=unknown` routing regression blamed on it was actually the `/ask` RunnableConfig missing `configurable.models`. `supersession-patches.md:495` marks Patch 16 `[~] MISDIAGNOSED`; the async defect "remains potentially latent (re-open … if reproduced)." Proposal:92,224 frames it as an active known routing defect citing the stale adr:664 candidate list. → **F3 (concern)**.
- **T4 defect (b) — `safety_disabled` dead-TODO — genuinely open.** `graph.py:186-200` still forces `tool_name = "unknown"` under a `TODO(future)`. Valid work.
- `factory.py` (`build_chat_model`, proposal:83) — **created by Patch 18**, not pre-existing; the proposal correctly references it as extant. `temperature`/`seed` not shipped (verified). `structured_output` genuinely loaded-but-ignored (verified). These are fine.

## 5. Cross-repo / cross-project blast radius

Proposal claims **no cross-project blast radius** — **verified true**:
- No `_hub/` in the repo or the parent workspace. The only sibling project (`../21.ask_softly-INL-GITHUB`) is untouched.
- `litellm` is **not imported by any runtime code** — it appears only as a comment in `factory.py:15` (`ChatOpenAI (vllm / litellm / openai-compatible)`). Runtime is litellm-free today; the dev-only `dspy`/`litellm` group + the P6.3 runtime-purity CI invariant preserve that. The supply-chain claim holds.
- Only one other `AGENTS.md` exists (`docs/ai-integration/prop-langgraph-0513-langgraph-migration/AGENTS.md`); the proposal creates a sibling planning tree and mirrors conventions rather than editing it. No cross-project convention edit.
- Global `CLAUDE.md` (`uv` for deps, `docker compose`) is respected (`uv add --group dev`).
- Minor: proposal references `uv lock` hash-pinning but no `uv.lock` currently exists in the repo (only `pyproject.toml`); adding the dev group would create it. Informational, within-repo.

## 6. Structural consistency

- `grep '^## '` / `grep '^### '`: **no repeated section numbers** (P1.1–P6.3 unique; multiple `### Deliverables` are legitimate subsections).
- **Phase-header convention broken**: `## Phase 0: Aigentic workflow pattern` (proposal:154) and `### 0.1`/`### 0.2` (proposal:156,167) are **not** slug-prefixed, while every other phase header IS (`## prop-dspy-route-0709/P1:` …) and the sibling uses `## prop-langgraph-0513/P0:` (migration:198). → **F2 (blocker)**.
- **Table↔body symmetry**: Implementation Summary (proposal:462-471) lists P1–P7; body has P1–P7 sections — symmetric. But **Phase 0 is a body section absent from the table with no footnote**, whereas the sibling footnotes the same omission (migration:576). → F6.
- Relative refs: `./langgraph-migration-05-13-2026.md` ✓, `./2026-06-10-post-cutover-roadmap-exec-summary.md` ✓, `../../adr/007-langgraph-orchestrator.md` ✓, research-notes `00/01/02` ✓, `SLUGS.md` (has the `prop-dspy-route-0709` entry) ✓. **Non-resolving**: `prop-dspy-route-0709/supersession-patches.md` (proposal:456) and planning-tree `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/` (proposal:8) — both are expected-not-yet-created Phase-7/downstream artifacts. → F9 (informational).
- No bare cross-proposal `Phase N` refs to sibling implementation phases found (roadmap refs use `A1/A2/A3/B1`; SOP-phase mentions are legitimate).

---

## Findings (numbered)

### F1 — Two-step defect (T4-a) is already shipped by Patch 15
- **Severity**: blocker
- **Class**: 4 (already-shipped)
- **Location**: proposal:220 (P2.1/T4 defect a); also proposal:92 (Goal 6), proposal:271 (P3.3 "After P2.1 fixes two-step"), proposal:493 (Success criterion 5)
- **Evidence**: commit `4591692e` "apply supersession Patches 15 + 17"; `supersession-patches.md:494` `[x] Patch 15 … applied` (landed `5aaa360b`); current `api/project/ai/agent/safety.py:811,949` carry "M3 post-supersession Patch 15" markers; the `build_all_tools()`-name step-2 lookup is deleted.
- **Recommended action**: Remove defect (a) from T4 scope. Re-scope T4 to defect (b) (`safety_disabled` dead-TODO, still open) and, if desired, a *regression test only* pinning the Patch-15 two-step behavior. Drop the "After P2.1 fixes two-step" premise in P3.3 (proposal:271) and reduce Success-criterion-5 from "three known routing defects" accordingly. Cite `supersession-patches.md`, not adr:664.

### F2 — Phase 0 header violates the slug-prefixed convention
- **Severity**: blocker
- **Class**: 6 (structural)
- **Location**: proposal:154 (`## Phase 0: Aigentic workflow pattern`), :156 (`### 0.1`), :167 (`### 0.2`)
- **Evidence**: every other phase header is slug-prefixed (`## prop-dspy-route-0709/P1:` proposal:177 …); sibling precedent `## prop-langgraph-0513/P0: Aigentic workflow pattern` (migration:198).
- **Recommended action**: Rename to `## prop-dspy-route-0709/P0: Aigentic workflow pattern`, `### prop-dspy-route-0709/P0.1 Worktree strategy`, `### prop-dspy-route-0709/P0.2 Subagent roles`.

### ~~F3 — sync-async StructuredTool defect (T4-c) is misdiagnosed/latent, not an active defect~~
### 🛑 F3 — **THIS FINDING WAS WRONG. The defect WAS active.** (corrected 2026-07-20)

> **F3 asserted the sync-async `StructuredTool` defect was *latent, not active*. That is false,
> and it was false when written.** Measured 2026-07-20: `_tool_executor` was a sync `def` while
> **all 19 `@tool`s are `async def`**, so it could execute **no tool at all** — every dispatch
> raised *"StructuredTool does not support sync invocation."* Two compounding defects surfaced with
> it: `ToolManifest.resolve()` had **zero callers repo-wide** (so every LLM-emitted tool name missed
> the audited registry) and the sync `build_all_tools` degraded the registry **34 → 20** inside a
> live event loop.
>
> **Where F3's reasoning went wrong.** Its evidence is accurate but its inference is not. Patch 16
> *was* misdiagnosed, and Patch 18 *was* the real fix for the `/ask intent=unknown` regression — F3
> got that right. But it then treated "the symptom Patch 16 chased had another cause" as grounds to
> downgrade the **separate** async defect to "potentially latent." Absence of *that* symptom was
> never evidence of absence of *this* defect. The defect was **masked**, not absent:
> `AI_EXECUTE_ENABLED` defaults false, `/ask` halts at `interrupt_before=["tool_executor"]` before
> reaching the executor, and the hermetic suite dispatched via `.func`/`.coroutine` rather than
> through the composed path ([[feedback_hermetic_test_blind_spots]] species 1).
>
> **Consequence of the error:** F3 demoted a real, total defect to a *bounded spike* (`M1-I3-03`),
> which deferred it indefinitely. It was ultimately found from the **sibling** `prop-grounding-0709`
> tree while chasing a null `tier_hit` — not by this initiative.
>
> **Fixed and live-verified on rlyeh 2026-07-20** by `prop-langgraph-0513/M4-I1`: `ecbddbef` (fix)
> + `581ac14f` (mutation-verified gate driving the real compiled graph via `graph.ainvoke`).
> Suite **1566 passed / 18 skipped / 1 xfailed**.

- **Severity**: concern ~~→~~ **understated; the underlying defect was blocker-class**
- **Class**: 4 (already-shipped / stale)
- **Location**: proposal:92, proposal:224 (T4 defect c), citing `docs/adr/007-langgraph-orchestrator.md:664`
- **Evidence**: `supersession-patches.md:495` `[~] Patch 16 … MISDIAGNOSED`; commit `07afc00d` (Patch 18) body: the `intent=unknown` regression's real cause was `/ask` RunnableConfig missing `configurable.models`, fixed by Patch 18; the async `StructuredTool` issue "remains potentially latent (re-open … if reproduced)."
- **Recommended action**: Re-characterize (c) as a latent, non-currently-reproducing code issue (per Patch 16/18), not a live routing defect. Cite `supersession-patches.md` Patch 16/18 rather than the frozen adr:664 candidate list.

### F4 — `langgraph-migration-05-13-2026.md:63` mis-cited; `render_tool_prompt` absent from that doc
- **Severity**: concern
- **Class**: 3 (boundary/citation)
- **Location**: proposal:47 ("What this is not") and proposal:448 (overlap matrix)
- **Evidence**: migration:63 is `┌────…┐` (ASCII diagram border). `benchmark_models.py` is at migration:23,44,495,596; `ToolSelection` at migration:296,475; `render_tool_prompt` appears **nowhere** in the migration proposal (it is at adr:463 / ADR-007 §6).
- **Recommended action**: Repoint to real lines (e.g. migration:44 for the benchmark, migration:296 for `ToolSelection`); cite ADR-007:454/463 for `render_tool_prompt`. Ownership claim itself is fine.

### F5 — `benchmark_models.py:413` does not point at `has_params`
- **Severity**: concern
- **Class**: 3 (citation)
- **Location**: proposal:202 (P1.3)
- **Evidence**: `benchmark_models.py:413` is `asyncio.to_thread(graph.invoke, initial, config)`; `has_params` is at lines 432/443/457/472 (line drift likely from Patch 18's −66-line rewrite).
- **Recommended action**: Update citation to `benchmark_models.py:432`.

### F6 — Phase 0 omitted from Implementation Summary table without a footnote
- **Severity**: concern
- **Class**: 6 (structural)
- **Location**: proposal:462-471 (table) vs proposal:154 (body Phase 0)
- **Evidence**: the sibling handles the identical omission with an explicit footnote (migration:576, "P0 … is omitted from this table because it is intentionally skipped").
- **Recommended action**: Add a one-line footnote under the table noting P0 is intentionally absent (mirror the sibling), or add a P0 row.

### F7 — Stale test count ("201-test suite")
- **Severity**: informational
- **Class**: 4 (staleness)
- **Location**: proposal:27
- **Evidence**: commit `07afc00d` (Patch 18) verification: "310 passed / 7 skipped / 0 failed"; ADR Patch 11 recorded 278/278.
- **Recommended action**: Update to the current count or soften to "the hermetic suite".

### F8 — "In-flight" M3-I2 branch is actually already merged
- **Severity**: informational
- **Class**: 2 (filesystem/in-flight)
- **Location**: proposal:215 (P2 "Land after `prop-langgraph-0513/M3-I2` merges"), proposal:485 (Risks)
- **Evidence**: `git merge-base --is-ancestor prop-langgraph-0513/M3-I2 langchain-poc` → true; worktree `../SMART_malcolm-m3-i2` has no uncommitted changes; `langchain-poc` log contains "Merge M3-I2-01..08" plus post-M3 Patches 15–19.
- **Recommended action**: Update the sequencing note — M3-I2 and Patches 15–19 are already on the base branch; T4 should rebase on that landed state (which also drives F1/F3/F5).

### F9 — Forward references to not-yet-created artifacts
- **Severity**: informational
- **Class**: 6 (structural, forward-ref)
- **Location**: proposal:456 (`prop-dspy-route-0709/supersession-patches.md`), proposal:8 (planning-tree dir)
- **Evidence**: neither path exists yet; both are expected Phase-7 / downstream-planning deliverables.
- **Recommended action**: None required now; file `supersession-patches.md` in Phase 7 (as the sibling did). Noted for completeness.

---

## Re-audit (2026-07-09)

Re-verified against the current file state after Phase-7 revisions (proposal revision-history entry "Revision 2026-07-09 (b)"). All nine findings are resolved; no new blocker was introduced by the edits.

### Updated verdict

`pass`

(0 blockers, 0 concerns remaining. Down from the original 2 blockers + 3 concerns + 4 informational.)

### Finding-by-finding resolution

| # | Orig severity | Status | Evidence in current file / repo |
|---|---|---|---|
| F1 | blocker | **RESOLVED** | P2.1 (proposal:219-240) rebased onto post-M3 patch state: (a) demoted to a regression test citing Patch 15 (`5aaa360b`; markers **confirmed present** at `safety.py:811` "use the same routing-shortcut catalogue" and `:949` "the legacy per-tool-description lookup"); (b) `safety_disabled` (`graph.py:186-200`) is the one real fix; (c) async is a guard test. Cascades all applied: Goal 6 (proposal:91-94), P3.3 (proposal:285-290, "already routing-shortcut-aligned since Patch 15 … No longer blocked on a two-step fix"), Success-criterion 5 (proposal:514). |
| F2 | blocker | **RESOLVED** | `## prop-dspy-route-0709/P0:` (proposal:156), `### prop-dspy-route-0709/P0.1` (proposal:158), `### prop-dspy-route-0709/P0.2` (proposal:169). No bare `## Phase 0` remains. |
| F3 | concern | ~~**RESOLVED**~~ **🛑 RESOLVED-ON-A-FALSE-BASIS → now CLOSED CORRECTLY (2026-07-20)** | The 2026-07-09 "RESOLVED" was **valid as bookkeeping but wrong on the merits**: it recorded only that the proposal had been edited to match F3's re-characterization, and **F3's re-characterization was itself false.** The async `StructuredTool` defect was **not latent — it was active and total** (`_tool_executor` sync vs 19 async-only `@tool`s ⇒ **no tool could execute**). **Fixed and live-verified 2026-07-20** in `prop-langgraph-0513/M4-I1` (`ecbddbef` + `581ac14f`; suite 1566/18/1). **F3 now closes as "confirmed real, fixed"**, and the guard-test spike it spawned (`M1-I3-03`) is **obsolete**. See the corrected F3 finding above. *(Original basis: P2.1(c) (proposal:234-240) re-characterized as "LATENT, reframed by Patch 16→18", citing `supersession-patches.md` Patch 16/18 notes; demoted to a guard test.)* |
| F4 | concern | **RESOLVED** | Diagram-border cite `…migration:63` replaced: proposal:47 now cites `…migration-05-13-2026.md:39` (verified = Goal 1, "replaced by an idiomatic LangGraph `StateGraph`"); overlap matrix proposal:465 now cites `:44` (verified = Goal 6, "The 14-query routing benchmark"). Both anchors are real substrate-ownership statements. Residual (informational, not a concern): `render_tool_prompt` is still an ADR-007 §6 artifact not literally named in the migration proposal, but the citation now lands on a substantive ownership Goal rather than whitespace. |
| F5 | concern | **RESOLVED** | proposal:204 now cites `api/project/ai/tests/benchmark_models.py:432`; verified line 432 = `has_params = bool(sel.params) and sel.params != {}`. |
| F6 | concern | **RESOLVED** | Footnote under the Implementation Summary table (proposal:490-492): "`prop-dspy-route-0709/P0` … is intentionally omitted from this effort table (mirrors `prop-langgraph-0513`'s treatment of its own P0)." |
| F7 | informational | **RESOLVED** | proposal:27 now reads "The hermetic test suite (310 collected tests)". |
| F8 | informational | **RESOLVED** | Sequencing updated: P2 header (proposal:217) and table (proposal:482) note "M3-I2 / Patches 15–19 already merged"; new "Stale-baseline drift" risk row (proposal:506) instructs re-verifying the patch index before any defect phase. |
| F9 | informational | **RESOLVED** | `docs/ai-integration/proposals/prop-dspy-route-0709/supersession-patches.md` now exists (2275 bytes; proper Phase-7 content — Patch 1 = roadmap A3 scope-clarification marker). Forward ref at proposal:473 now resolves. |

### New-blocker scan

The Phase-7 edits are subtractive/corrective (removed already-shipped work, repointed citations, slug-prefixed one header, added a footnote + a risk row + a revision-history entry). No new phase, file-artifact, tool/concept, or cross-project surface was introduced; section numbering remains unique; the revision history uses non-colliding `(a)`/`(b)` subsections. No new blocker found.

**Gate outcome: `pass` — the proposal proceeds.**
