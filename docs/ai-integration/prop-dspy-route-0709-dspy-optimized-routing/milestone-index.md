---
title: Milestone Index — prop-dspy-route-0709-dspy-optimized-routing
type: note
permalink: prop-dspy-route-0709/planning/milestone-index
sop-version: 1.3
initiative: prop-dspy-route-0709-dspy-optimized-routing
proposal: docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md
last-updated: 2026-07-15
---

# Milestone Index — DSPy-Optimized Routing (prop-dspy-route-0709)

Master status dashboard for the DSPy-optimized-routing + CI-gated-eval-harness initiative. Sourced from the stable proposal at `docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md` (~12–16d core effort across P1–P6; P7 is an explicitly-marked stretch).

## Status lifecycle

`not-started` → `in-progress` → `cycles-defined` → `reviews-complete` → `ready` (or `ready-with-override`)

> ⚠️ **This lifecycle describes PLANNING maturity, not execution.** `ready` is its **terminal**
> state and means "planned and reviewed, cleared to execute" — it does **not** mean "not started."
> The `Status` column in the Milestones table below is therefore frozen at `ready` even for work
> that has shipped. **For execution status, read the "Execution progress" block immediately after
> the table.** (Same convention as the sibling `prop-grounding-0709` tree.)

## Milestones

| ID | Name | Goal | Dependencies | Status | Folder |
|----|------|------|--------------|--------|--------|
| M1 | measure | CI-gated routing eval harness + hardening & telemetry operational: versioned ≥200-example stratified corpus (40/40/20), assertion-bearing CI floor gate extending the ADR-007 P7.1 gate, param-content scoring, the `safety_disabled` dead-TODO fixed with regression/guard coverage, adversarial ASR/false-abstain suite, and routing telemetry into OpenSearch. (P1+P2, ~4–6d) | — | ready | [M1-measure/](M1-measure/) |
| M2 | tune | Sampling controls + confidence/abstention + strategy bakeoff, and the DSPy offline foundation landed: `temperature`/`seed`/`structured_output` honored by `build_chat_model`, N-sample self-consistency abstention calibrated on held-out data, single-vs-two-step-vs-router bakeoff, the offline spike reproducing `route_score`, a typed `dspy.Signature` + shared `route_metric`, and a dev-only hash-pinned `dspy`/`litellm` group (`litellm<=1.82.6`). (P3+P4, ~3–4d) | M1 | ready | [M2-tune/](M2-tune/) |
| M3 | optimize-ship | MIPROv2 + GEPA evolutionary bakeoff run on the held-out test across ≥3 spectrum models; winner baked into the existing `with_structured_output` prompt path (Mode A) preserving the `render_tool_prompt` contract; version-stamped artifact store + provenance telemetry; runtime-purity invariant (no `dspy`/`litellm` reachable from the runtime image) green. (P5+P6, ~5–6d) | M2 | ready | [M3-optimize-ship/](M3-optimize-ship/) |
| M4 | stretch | (Optional) runtime DSPy `safety_dspy` feature-flagged branch behind `_invoke_with_fallback_chain` preserving the `AgentState` contract + `dspy.Refine`/`dspy.BestOfN` graded-reward constraint enforcement, OR a documented decision not to pursue Mode B. (P7, stretch) | M3 | ready | [M4-stretch/](M4-stretch/) |

**Total**: ~12–16d core aggregate effort across M1–M3 (P1–P6). M4 (P7) is an optional stretch milestone, unestimated in the proposal's core effort table and droppable in full.

> **Execution progress (updated 2026-07-20; `langchain-poc`).** The `Status` column above is the
> **planning** status (terminal `ready`) — see the lifecycle warning. Actual execution:
>
> | Milestone | Iteration | Execution status |
> |---|---|---|
> | **M1 measure** | **M1-I1** (eval corpus + scoring) | ✅ **DONE**, live-calibrated |
> | **M1 measure** | **M1-I2** (CI floor gate + adversarial) | ✅ **DONE**, live-calibrated, **gate PASSES live** |
> | **M1 measure** | **M1-I3** (hardening + telemetry) | ⬜ not started |
> | M2 tune | I1–I3 | ⬜ not started |
> | M3 optimize-ship | I1–I3 | ⬜ not started |
> | M4 stretch | I1 | ⬜ not started (optional) |
>
> **⭐ NEXT STEP: `M1-I3` (hardening + telemetry) or `M2` (tune).** Operator's choice — M1-I3 is
> not a prerequisite for M2. **Note that M1-I3-03 (the async-`StructuredTool` guard spike) is now
> obsolete and should be dropped or rewritten before M1-I3 is picked up** — see the F3 closure note
> in `M1-measure/iteration-3-hardening-and-telemetry.md`.
>
> **What M1-I1 + M1-I2 shipped:** the `route_score` metric (which also unblocked the sibling
> `prop-grounding-0709`'s M2-I2), the eval runner, the calibrated **FLOOR 0.87** (`route_score`) and
> **FLOOR 0.73** (`param_score`), both-sided budgets, and a pytest-free `merge_gate`. The full
> lifecycle was proven end-to-end: **NOT MEASURED → calibrate → PASS**. Live baseline: 205 records ×
> 3 runs = 615 invocations, `n_errors=0`, `route_score` **0.90**, `param_score` **0.7545**.
>
> **⚠️ Two facts recorded 2026-07-20 that a reader of this file must not miss:**
> 1. **FLOOR 0.87 / `route_score` is NOT invalidated** by the 2026-07-20 async-dispatch fix, nor by
>    the tool-registry growth from 20 → 34 tools. See "Registry growth does not reach the eval path"
>    below for the mechanism and its verified anchors.
> 2. **The `param_score` 0.7545 signal — the stated motivation for M2 — is under an open question.**
>    It may be **partly a scoring artifact**, not a real model weakness. See **OQ-006** below.
>    *Do not treat "param content is where the headroom is" as settled until OQ-006 is decided.*

**sizing-rationale (M4):** M4 wraps a single proposal phase (P7) and is an explicitly-optional stretch that may resolve to "documented decision not to pursue Mode B" rather than code. It is kept as a distinct milestone (not folded into M3) because it is gated behind full P1–P6 completion, carries the Mode-B runtime-DSPy supply-chain risk that Mode A was chosen to avoid, and may be dropped entirely — bundling it into M3 would blur M3's clean "ship the baked artifact, keep runtime pure" acceptance boundary. Milestone count (4) sits inside the §1 target of 3–8 milestones per initiative.

## Iteration breakdown (Phase 4 — 2026-07-09)

All four milestones are `cycles-defined`: **10 iterations, 51 issues** (IDs
verified globally unique). Reviews (Phase 5/6) not yet run.

| Milestone | Iterations | Issues | Iteration files |
|---|---|---|---|
| M1 measure | 3 | 16 | eval-corpus-and-scoring · ci-floor-gate-and-adversarial · hardening-and-telemetry |
| M2 tune | 3 | 14 | sampling-controls-and-strategy-bakeoff · confidence-and-abstention · dspy-offline-foundation |
| M3 optimize-ship | 3 | 17 | miprov2-baseline-optimizer · gepa-evolutionary-and-bakeoff · artifact-bake-and-productionization |
| M4 stretch | 1 | 4 | runtime-dspy-and-constraints (single-iteration; see M4 sizing-rationale) |

## Effort reconciliation (Phase 4 finding)

The per-issue decomposition sums **higher** than the proposal's compressed
phase estimates — flagged by the M1 and M2 planners for Phase-6 review:

| Milestone | Proposal (compressed) | Phase-4 granular sum | Delta driver |
|---|---|---|---|
| M1 | ~4–6d (P1+P2) | ~72h (~9d) | corpus authoring (M1-I1-03) + live-LLM CI work |
| M2 | ~3–4d (P3+P4) | ~61h (~7.5d) | sweep + calibration + precision/recall rigor made explicit |
| M3 | ~5–6d (P5+P6) | ~5–6d (8S·7M·2L) | in-line with proposal |
| M4 | stretch | GO ~20–48h / NO-GO ~4–8h | decision-gated |

**Disposition**: the granular estimates are the more honest post-decomposition
figure; the proposal's coarse per-phase numbers compressed the eval/optimizer
rigor. Recalibrate after M1-I1 executes (first real datapoint). This is a
`pass-with-concerns`-class note for the Phase-6 milestone review, not a blocker.

## Concurrency

Maximum concurrent in-progress milestones: **1** (solo execution on the `langchain-poc` branch; the proposal's tier ordering — P1/P2 Tier 1, P3/P4 Tier 2, P5/P6 Tier 3 — is sequential).

## Cross-milestone dependencies (summary)

| From | To | Reason |
|---|---|---|
| M1 | M2 | P3 (routing tunability) and P4 (DSPy offline foundation) both depend on P1's eval harness — they need the corpus + shared metric + CI floor to measure against (proposal Implementation Summary: P3 blocked-by P1, P4 blocked-by P1). |
| M2 | M3 | P5 (evolutionary bakeoff) is blocked-by P4 (Signature + `route_metric` + dev-only `dspy` group) and P3.1 (temperature control); GEPA/MIPROv2 compile against the P4 program using the P3.1 sampling controls. |
| M2 | M3 | P6 (artifact bake) is blocked-by P5 and gated by the P1 CI floor; it bakes the P5 winner into the production prompt path. |
| M3 | M4 | P7 (stretch) is scoped only after P1–P6 land; the Mode-B runtime module builds on the baked Mode-A artifacts and the confidence/abstention plumbing. |

## Phase → milestone mapping

| Phase | Effort | Tier | Milestone |
|---|---|---|---|
| P1 (Eval harness foundation) | 2–3d | 1 | M1 |
| P2 (Routing hardening & telemetry) | 2–3d | 1 | M1 |
| P3 (Routing tunability) | 2–3d | 2 | M2 |
| P4 (DSPy offline foundation) | 1–2d | 2 | M2 |
| P5 (Evolutionary optimization bakeoff) | 3–4d | 3 | M3 |
| P6 (Artifact bake + productionization) | 2d | 3 | M3 |
| P7 (Stretch — runtime DSPy + constraints) | stretch | — | M4 |

> `prop-dspy-route-0709/P0` (Aigentic workflow pattern — worktree strategy + subagent roles) is process scaffolding, not an implementation phase, so it is intentionally NOT mapped to a milestone (mirrors the proposal's own omission of P0 from its effort table, and the sibling `prop-langgraph-0513`'s treatment of its P0).

## Decision history

- **2026-07-09** — Milestones derived (Phase 3). Four-milestone split decided with the user: M1 `measure` (P1+P2), M2 `tune` (P3+P4), M3 `optimize-ship` (P5+P6), M4 `stretch` (P7, optional). Mapping mirrors the proposal's Tier structure (Tier 1 = M1, Tier 2 = M2, Tier 3 = M3) and pulls the explicitly-marked stretch phase out into its own optional milestone M4. Five proposal open questions seeded as OQ-001..OQ-005 (OQ-004 deferred). Ready for Phase 4 (iteration planning) — NOT yet started.
- **2026-07-09 (Phase 4)** — Iteration cycles planned for all four milestones via 4 parallel planners. **10 iterations, 51 issues** (IDs globally unique, verified). Bidirectional OQ links written: OQ-001→[M1-I1-02, M1-I1-03], OQ-003→[M1-I3-04, M1-I3-05], OQ-005→[M2-I2-01, M2-I2-02], OQ-002→[M3-I2-05] (M3-I2-05 is the bakeoff-selection issue that resolves it); OQ-004 stays deferred/non-blocking. All milestones → `cycles-defined`. Effort reconciliation finding recorded (granular > proposal-compressed for M1/M2). **NOT yet reviewed** — Phase 5 (iteration reviews) + Phase 6 (milestone reviews) are the next step.
- **2026-07-09 (Phase 5 — iteration reviews)** — All 10 iterations reviewed. Round 1: 5 `pass-with-concerns` (M1-I1, M3-I1/I2/I3, M4-I1), 5 `needs-revision` (M1-I2/I3, M2-I1/I2/I3) — every `needs-revision` had the identical cause: a missing per-iteration `sizing-rationale:` for the deliberate sub-8h solo-dev scale (§3 auto-fail). Consolidated revision: added tailored `sizing-rationale:` to all 6 M1/M2 iterations, fixed 2 Blocks/Blocked-by symmetry nits (M3-I1-06←M3-I1-05; M2-I3-04←M2-I3-01/02), archived the 5 round-1 reviews to `-r1.md`. Round 2: all 5 flipped to `pass-with-concerns`. **All 10 iterations now pass/pass-with-concerns.** (Cosmetic: M1-I1's rationale was added post-round-1 without an individual round-2 re-review; validated in the M1 milestone review as plausible.)
- **2026-07-09 (Phase 6 — milestone reviews)** — M1 `needs-iteration-revision`, M2 `needs-iteration-revision`, M3 `ready-with-override`, M4 `ready`. **Plan quality passed on all four**; M1/M2/M3 are held short of `ready` SOLELY by the mandatory open-OQ gate (dim 6), not by any plan defect. Milestones → `reviews-complete` (M1/M2/M3), `ready` (M4). **Phase-7 decisions required of rcooley (decider on all OQs):**
  - **M1** — resolve or override **OQ-001** (corpus authorship; leaning internal-seed+analyst-review) and **OQ-003** (telemetry index coupling; ties roadmap A2). Both are genuine pre-start decisions.
  - **M2** — resolve or override **OQ-005** (confidence signal source). NOTE the M2-I2 iteration is pre-shaped for Option A (N-sample self-consistency); if OQ-005 resolves to Option B (pure logprobs), M2-I2 needs real revision → resolve OQ-005 **before** starting M2-I2-01.
  - **M3** — **OQ-002** is a resolve-during-execution OQ (resolved BY issue M3-I2-05, the bakeoff selection); the milestone reviewer judged `blocks-milestones:[M3]` a deadlock mis-classification. Recommended fix (either): (a) rcooley records a risk-acceptance override → `ready-with-override`, or (b) reclassify OQ-002 to `blocks-issues:[M3-I2-05]` only (drop the milestone gate) → plain `ready`. Left for rcooley — not applied unilaterally.
- **2026-07-09 (Phase 7 — OQ resolution, rcooley)** — All four active OQs decided.
  **OQ-001** → Mixed (internal seed + analyst review); **OQ-003** → Isolated-now-alias-later
  (dedicated `malcolm_ai_routing-*`, alias into A2's `malcolm_ai_telemetry-*`; naming
  aligned with sibling `prop-grounding-0709`); **OQ-005** → Hybrid (logprobs where
  reliable, N-sample self-consistency fallback) — triggers an M2-I2 augmentation
  (new issue M2-I2-06 logprob path + calibration widened) and an M2-I2 re-review;
  **OQ-002** → reclassified `blocks-milestones:[M3]`→`[]` (kept `blocks-issues:[M3-I2-05]`),
  stays open/data-driven. OQ-001/003/005 moved to `resolved/`; OQ-002 stays active
  (intra-milestone); OQ-004 stays deferred. **Status advances:** M1 → `ready`
  (OQ-001+003 resolved), M3 → `ready` (OQ-002 gate removed), M4 `ready`. **M2 → `ready`**
  after the M2-I2 Hybrid augmentation (new issue **M2-I2-06** logprob path + widened
  calibration; iteration now 6 issues / ~28h) and a **round-3 re-review** (`pass-with-concerns`).
  **All four milestones are now `ready` — the plan is execution-ready.** No overrides
  fabricated. **Next: Phase 8 (tracker export — currently `plan-tree-only`, deferred) OR
  begin execution at M1-I1.**
- **2026-07-15 (M1-I1 EXECUTED)** — Iteration **M1-I1 (eval corpus + scoring)** executed via
  the multi-agent-iteration-execution SOP v1.3 (full-ceremony worktrees), integration branch
  `prop-dspy-route-0709/M1-I1` off `langchain-poc@21567b91`. All 6 issues landed as `--no-ff`
  merges in 3 rounds (R1 `01` → R2 `02`∥`05`∥`06` → R3 `03`∥`04`). Delivered
  `api/project/ai/tests/eval/`: versioned `CorpusRecord` schema + import-light `load_corpus()`,
  a **205-record** stratified corpus (`seed`+`core`+`adversarial`; 32 per safe routing target,
  45 `unknown`, 40/40/20 split), the frozen `param_score` partial-credit scorer, the
  taxonomy+labeling guideline, and a hermetic integrity gate. **Full eval suite: 50 passed
  (10 loader + 30 scorer + 10 integrity).** Reasons executed **ahead of Phase-8 export**: M1-I1
  is the shared linchpin — the sibling `prop-grounding-0709` M2 (corpus-fitness eval + model-fitness
  matrix) **consumes** this corpus + scorer.
- **2026-07-16 (M1-I2 BUILD PHASE EXECUTED)** — Iteration **M1-I2 (CI floor gate + adversarial suite)**
  executed via the multi-agent-execution SOP v1.3 on integration branch `prop-dspy-route-0709/M1-I2`
  off `langchain-poc@b6b1e338`. All 5 issues landed as `--no-ff` merges across 3 rounds
  (R1 `01` → R2 `03`∥`04` → R3 `02`∥`04` overlap → R4 `05`); worktree discipline held (operator
  worktree accrued **0** commits, checked every round). **Suite: 433 passed / 2 skipped**
  (2 skipped = the `live_llm` pair). Delivered: **`route_score`** in `eval/scorer.py` (the symbol the
  sibling grounding M2-I2 was blocked on), `eval/runner.py` (N-run median / `failure_score` /
  `max_errors`), `eval/baseline.py` + `baselines/` (FLOOR policy + diff renderer), `eval/adversarial_budget.py`
  + `budgets/` (both-sided ASR / false-abstain budgets), `tests/test_routing_accuracy.py`,
  `tests/test_routing_adversarial.py`, `eval/gate.py` + `eval/merge_gate.py` (the pytest-free
  local gate), `pre-merge-gate.md`, and the `eval`/`live_llm` markers.
  - **⚠️ The plan was WRONG ELEVEN TIMES** (anchors were 107 commits stale). Chief among them:
    `route_score` didn't exist; **there is no CI to wire into** (M1-I2-05 re-scoped by rcooley to a
    local exit-code gate — dead YAML would look like coverage while asserting nothing); **`pytest` is
    not installed in the api container** (so every `docker exec … python -m pytest` procedure was
    unrunnable — which is *why* 05's helper promotion into `eval/gate.py` was mandatory); the Haiku
    two-model premise is false. **Two of the eleven were introduced by the operator while correcting
    others**, one of them labelled "operator-verified". Full ledger: the iteration file's
    "Execution fold-in" block.
  - **⭐ The gate reproduces ADR-007 from first principles.** M1-I2-02's hermetic regression
    demonstration plants a fault at the real `render_tool_prompt` and scores **0.2143 = exactly 3/14**
    — ADR-007 §6's historical 10/14→3/14 incident. Verified mechanism: the seed stratum holds exactly
    14 records of which exactly 3 are `expected=unknown`, which a catalogue-blind model still answers.
    **ADR-007's "3" was never arbitrary — it is the floor of a model that has forgotten every tool.**
  - **No numbers were fabricated.** Both artifacts ship `provisional` and **raise** (`BaselineNotPopulated` /
    `BudgetNotCalibrated`) rather than defaulting, so no gate can pass vacuously against fiction.
    An independent review caught a HIGH-severity hole in 04's first commit — a `1.0` budget asserts
    nothing and was reachable **by calibration**, since the never-abstain degenerate the module exists
    to catch scores exactly `asr = 1.0`. **Phase-3 live calibration is the remaining work.**
  - Two supersession-patch candidates: **M1-I2-05's re-scope** (the proposal's "CI job" language is
    aspirational for this fork) and **the pytest-absent runbook correction**.
- **2026-07-16 (M1-I2 PHASE-3 LIVE — partially complete)** — Ran on rlyeh against the live stack
  (api container → socat → host Ollama). Fast-forwarded to `langchain-poc@fc79eed5`, pushed to
  origin + the rlyeh hub, rlyeh working tree synced.
  - **⭐ The accuracy baseline is REAL and it DISCRIMINATES.** 205 records × 3 runs = 615
    invocations, exit 0, **`n_errors=0`**: `route_score` **0.9024** (FLOOR **0.86**, sigma 0.0197),
    `param_score` **0.7545** (FLOOR **0.70**, sigma 0.0229). It sits at 0.90 with a 0.86 floor while
    an ADR-007-class regression lands at **0.2143** — real headroom between absorbing noise and going
    blind. Contrast the sibling `corpus_fitness` baseline, saturated at 1.0 and discriminating
    nothing. **COMMITTED artifact (the re-run, `git_sha 517402b0`): route 0.8976 → FLOOR 0.87,
    param 0.7545 → FLOOR 0.73, both margins from `MIN_MARGIN`.**
  - **⭐ `sigma_run` is itself very noisy at `runs=3`, and that is why `MIN_MARGIN` exists.** Two
    calibrations of *identical code* measured route sigma **0.0197** then **0.0075** (~2.6×), param
    **0.0229** then **0.0020** (~11×) — flipping the margin source from sigma to the guard and moving
    the floors 0.86→0.87 / 0.70→0.73. **A small floor delta between calibrations is noise, not
    signal.** Without `MIN_MARGIN` the floor would ratchet to the luckiest calibration and go red on
    the first ordinary run.
  - **Signal for M2/M3:** `param_score` (0.75) trails `route_score` (0.90) markedly — the model picks
    the right *tool* far more reliably than it fills the right *params*. **Param content is where the
    optimization headroom is.**
    - **⚠️ QUALIFIED 2026-07-20 — see [OQ-006](open-questions/OQ-006-param-score-dict-vs-list-scoring-artifact.md).**
      This signal — **the stated motivation for M2** — **may be partly a scoring artifact rather than
      a model weakness.** `scorer.py:177-180` returns **`0.0`** when `expected` is a dict and `actual`
      is not. All **95** `core.jsonl` records carrying `expected_params.filters` encode it as a
      **dict**, but the model's *routine* live shape is a **LIST**
      (`[{"field": ..., "value": ...}]`) — a shape **production normalizes and treats as CORRECT**
      (`field_mappings.py:106-146`, shapes observed live on rlyeh 2026-07-20). The eval path
      **never** normalizes: it scores the raw pre-normalization `ToolSelection` off the graph stash.
      So `param_score` is a **lower bound** by an **unmeasured** margin. **The magnitude is NOT
      established** — nobody has counted how often the list form was emitted across the 615
      invocations — and even fully corrected, `param_score` might still trail `route_score`.
      **Nothing has been changed**: `param_score` is frozen (`scorer.py:207`) and any change is a
      **supersession decision** that would force a **FLOOR 0.73 recalibration**. **Treat the M2
      headroom figure as provisional until OQ-006 is decided.**
  - **⭐ The gate's three-way contract is proven live:** with the relay up, a healthy model available,
    and artifacts still provisional, `merge_gate` returned **exit 2 / NOT MEASURED** and explicitly
    warned against hunting a prompt regression. It refuses to claim a pass it did not measure.
  - **⚠️ Phase-3 caught a real defect (fixed `9f2c5507`): `git_sha` provenance was silently empty**
    in the api container — which has no git binary and no `.git` dir, and is the *only* place a
    baseline can be produced. Every real baseline was unattributable; the hermetic tests could not
    catch it because they inject the sha at the `build_baseline` seam. Both `_git_sha()` copies now
    read `MALCOLM_EVAL_GIT_SHA` and the CLI warns when it lands empty. Direct analogue of the sibling
    initiative's `cosine→cosinesimil` Phase-3 catch.
  - ~~**Remaining:**~~ **✅ ALL OF THIS "Remaining" IS DONE (verified 2026-07-20).** The baseline was
    re-run with `MALCOLM_EVAL_GIT_SHA` set and **committed** (`git_sha 517402b0`, route 0.8976 →
    **FLOOR 0.87**, param 0.7545 → **FLOOR 0.73**); the adversarial-budget calibration finished;
    both artifacts are committed; and **the gate flipped from NOT MEASURED to a real live PASS**.
    The Phase-5 fast-forward into `langchain-poc` completed and all 3 hosts are synced.
    **M1-I1 and M1-I2 are both DONE and calibrated. The next step is `M1-I3` or `M2`** (see the
    Execution progress block near the top of this file). Original text retained below for the record.
  - ~~**Remaining:**~~ re-run the baseline with `MALCOLM_EVAL_GIT_SHA` set (the current artifact is
    unattributable and must not be committed as-is); finish the adversarial-budget calibration
    (573 invocations, in flight); commit both artifacts; then the gate flips from NOT MEASURED to a
    real PASS/BREACH verdict. Two ratified deviations: (i) **`param_score` wired
  ADDITIVELY** into `benchmark_models.py` (not the spec's destructive "replace `has_params`") to
  preserve the post-plan `malcolm_ai_benchmarks-routing-*` index (ADR-008) — supersession-patch
  candidate; (ii) operator-side cross-cutting fix updating 4 M1-I1-01 loader tests that over-fit the
  seed-only state. Integration branch tip carries the work; **Phase-5 fast-forward into
  `langchain-poc` pending operator go-ahead.** M1-I2 (CI floor gate + adversarial suite) is now
  unblocked. Details: the per-issue Execution-outcome bullets in `M1-measure/iteration-1-eval-corpus-and-scoring.md`.

---

## Registry growth does not reach the eval path (recorded 2026-07-20)

**Standing question:** *"Did growing the tool surface from 20 → 34 tools hurt routing accuracy?"*

**Answer for the EVAL path: NO — registry size cannot affect it, structurally.** Two independent
anchors, both opened and verified 2026-07-20:

1. **The eval never reaches the tool registry at all.** The runner drives the compiled graph, which
   has a static `interrupt_before=["tool_executor"]` (`agent/graph.py:841`). The run **pauses before
   `tool_executor`**, and the runner scores the **upstream `ToolSelection`** recovered from the
   message stash — `tests/eval/runner.py:248-253` states this explicitly ("The safety branches stash
   the serialised `ToolSelection` … `interrupt_before=["tool_executor"]`"), with the recovery at
   `:286-340`. `build_all_tools()` / `abuild_all_tools()` are **never** called on the scored path.
2. **The routing prompt is not built from the registry either.** The tool vocabulary offered to the
   router comes from `CommandCatalog.verb_constraints()` — `agent/safety.py:514-517` builds
   `_all_tool_names_cache` by unioning that catalogue's values, and `llm/prompts.py:215-216, 242-243`
   consume it. That catalogue is sourced from `config/commands/*.yml`, **not** from
   `build_all_tools()`. Adding MCP tools to the registry does not change a single token of the
   routing prompt. (`agent/graph.py:284` carries an in-code note to the same effect.)

**⇒ `route_score` 0.90 and FLOOR 0.87 are NOT invalidated** by the 20 → 34 registry growth, nor by
the 2026-07-20 async-dispatch fix (`ecbddbef` + `581ac14f`) — that fix changed *how* tools are
dispatched **after** the interrupt the eval stops at. No recalibration is owed on these grounds.
The same reasoning covers `param_score`/FLOOR 0.73, which is graded off the same `ToolSelection`.

**⚠️ This does NOT answer the question for the live `/ask` surface.** `/ask` is a different path:
it runs the real router against real traffic and, since the async fix, actually dispatches tools.
Registry size *could* affect live behaviour there through mechanisms the eval structurally excludes
(prompt/context pressure, MCP tool descriptions, latency). **The live-routing question remains
OPEN and unmeasured** — it is tracked in the demo-readiness work, not here. Do not cite this section
as evidence that the 20 → 34 growth was harmless in production.
