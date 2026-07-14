---
title: "Session Handoff: prop-dspy-route-0709 planning complete, all 4 milestones ready"
type: note
permalink: prop-dspy-route-0709/planning/session-handoff-2026-07-10-plan-ready-m1-i1-start
date: 2026-07-10
author: rcooley + Claude (session 5d4a504c)
purpose: hand off the prop-dspy-route-0709 initiative from the proposal-and-planning session to a fresh execution session (M1-I1) or a tracker-export session
---

# Session Handoff — 2026-07-10

> **This session was crash-terminated.** The machine rebooted on 2026-07-13 10:54
> before the operator could wrap it; last live activity was 2026-07-10 08:23.
> This handoff was **reconstructed retroactively from the session transcript**,
> not written live at the end of the session. Everything below is verified
> against the repo's committed state — but if you find a gap, prefer the
> on-disk artifacts (they are all committed) over this narrative.

## TL;DR

**The `prop-dspy-route-0709` proposal is `Stable` and its full HIP planning tree is
execution-ready.** The session took the ad-hoc langchain-poc AI-routing review and
ran it through both project SOPs end-to-end: **research-and-proposal-authoring v1.2
(Phases 1–8, audit-passed)** → **hierarchical-initiative-planning v1.3 (Phases 1–7)**.

Result: **4 milestones, 10 iterations, 52 issues, all four milestones at `ready`.**
All five open questions are resolved, deferred, or reclassified — **no risk-acceptance
overrides were fabricated**; rcooley decided all four active OQs in-session.

**Nothing is executing yet.** The next session picks one of two forks (see
[Open items](#open-items-for-next-session)): **start executing M1-I1** (the eval
corpus + scorer — the linchpin everything else measures against), or **export the
52 issues to a tracker** (Phase 8, currently `plan-tree-only`).

This file is a self-contained brief. Read top-to-bottom; no prior session context required.

---

## What got done

All work landed as **docs/planning commits on `langchain-poc`**. No source code was
modified by this session — it is a pure proposal + planning-tree session.

| SHA | What | Landed state |
|---|---|---|
| `2e99ca1e` | **Proposal stabilized** + companion research notes + registry + roadmap supersession + SOP case study + planning-tree seed (HIP Phases 1–3). 27 files, +1988. | **pushed to origin** (ancestor of `origin/langchain-poc` @ `4290f3e9`) |
| `8231f8d7` | **HIP Phase 4** — iteration cycles for all four milestones (10 iterations / 51 issues), via 4 parallel milestone planners. | committed, **unpushed** |
| `af769320` | **HIP Phase 5/6** — 10 iteration reviews + revision loop + 5 re-reviews + 4 milestone reviews (19 review agents). | committed, **unpushed** |
| `21dc3c6d` | **HIP Phase 7** — OQ resolution; M2-I2 augmented (+`M2-I2-06`) and re-reviewed; all four milestones → `ready`. | committed, **unpushed** |
| `a7767d3c` | Carried-note fold-ins — M2-I2 goal line rewritten for the OQ-005 Hybrid decision; **35 bare code locators anchored** to `@4290f3e9`. | committed, **unpushed** |

### Detail

- **Codebase review → work-item backlog (the session's origin).** Mapped the routing
  seam directly: the "routing" decision is a single
  `model.with_structured_output(ToolSelection)` call in `_safety_single_impl`
  (`api/project/ai/agent/safety.py`), the graph's three conditional edges are all
  *deterministic rules* (**zero LLM-driven routing edges**), and there is **no
  temperature / top_p / confidence threshold anywhere**. Established that
  "fallback routing" is *model failover*, not intent classification. Confirmed
  201 tests, all hermetic, **zero automated intent-accuracy coverage** — the only
  query→intent corpus is the un-collected 14-query `BENCHMARK_QUERIES`.

- **Proposal (research-and-proposal-authoring v1.2, Phases 1–8).** Four parallel
  research agents (DSPy optimizers, LM/provider integration, eval/confidence, GEPA).
  The **mandatory Phase-6 overlap audit earned its keep**: verdict `needs-revision`,
  catching that the proposal was authored against ADR-007's *body* (patch index stops
  at 14) while **Patches 15–19 had already merged** — so one planned deliverable was
  already-shipped work. Phase 7 rebased onto the real patch state; **re-audit: `pass`
  (0 blockers, 0 concerns)**. Phase 8: 12/12 handoff checklist, flipped to `Stable`.

- **Planning tree (hierarchical-initiative-planning v1.3, Phases 1–7).**

  | Milestone | Status | Iterations / issues | Shape |
  |---|---|---|---|
  | **M1 measure** | `ready` | 3 / 16 | eval-corpus+scoring → CI-floor+adversarial → hardening+telemetry |
  | **M2 tune** | `ready` | 3 / **15** | sampling+strategy-bakeoff → confidence/abstention → DSPy-offline-foundation |
  | **M3 optimize-ship** | `ready` | 3 / 17 | MIPROv2 baseline → GEPA+bakeoff → artifact-bake+productionize |
  | **M4 stretch** | `ready` | 1 / 4 | Mode-B decision-gate + 3 conditional |
  | **Total** | | **10 / 52** | |

  All 52 issue IDs globally unique (verified, zero collisions); every `Blocks` has a
  matching `Blocked by`; all OQ links bidirectional.

- **Phase 5 finding worth knowing.** Round-1 iteration reviews returned 5
  `needs-revision` — **every one for the identical mechanical cause**: a missing
  per-iteration `sizing-rationale:` documenting the deliberate sub-8h solo-dev+Claude
  scale (sizing-heuristics §3 makes a sub-8h estimate without a rationale an automatic
  fail). One consolidated fix flipped all five. **No structural or coverage defects
  anywhere in the tree.**

- **SOP case study captured** (Phase 9) at
  `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/dspy-optimized-routing-2026-07-09.md`,
  prefix `DR-F`. Cross-linked from the SOP CHANGELOG as **queued evidence (no version bump)**.

---

## Material decisions

These are ratified. Do not re-litigate; they bind execution.

1. **Mode A — optimize offline, bake the artifacts; DSPy/LiteLLM never in the runtime
   image.** The winner of the MIPROv2/GEPA bakeoff is baked into the *existing*
   `with_structured_output` prompt path, preserving the `render_tool_prompt` contract.
   Driver: the **LiteLLM supply-chain compromise is real and named** (malicious
   1.82.7/1.82.8 on 2026-03-24; DSPy itself pins `litellm<=1.82.6`). This directly
   validates ADR-007 §3. `dspy`/`litellm` land as a **dev-only, hash-pinned `uv` group**.
   M3 carries a **runtime-purity invariant** (no `dspy`/`litellm` reachable from the
   runtime image) as an acceptance gate. Mode B (runtime DSPy) is quarantined in the
   optional M4 stretch behind a decision gate.

2. **GEPA is first-class, not a fallback.** Per rcooley's mid-run steer ("evolutionary
   testing framework"), GEPA (Genetic-Pareto — genetic search + Pareto frontier +
   NL-reflection on textual feedback) sits alongside MIPROv2 in the M3 bakeoff. The
   **optimize → evaluate → gate** loop *is* the evolutionary framework. GEPA feeds on
   rich failure feedback, which dovetails with the adversarial dual-metric the M1 eval
   harness produces.

3. **`dspy.Assert` / `dspy.Suggest` are deprecated (2.6+).** Constraint enforcement is
   `dspy.Refine` / `dspy.BestOfN` with graded reward functions. The proposal is written
   to the current API.

4. **Adversarial eval gates on BOTH attack-success-rate and false-abstain-rate.** A
   single-axis gate is gameable by over-abstaining.

5. **Open-question resolutions (HIP Phase 7 — rcooley is the authorized decider):**

   | OQ | Decision | Binding consequence |
   |---|---|---|
   | **OQ-001** corpus authorship | **Mixed** (internal seed + analyst review) | `M1-I1-02` owns a labeling-guideline doc; `M1-I1-03` schedules the analyst pass + inter-rater agreement. → `resolved/` |
   | **OQ-003** telemetry index coupling | **Isolated now, alias later** | Dedicated `malcolm_ai_routing-*` (underscore — matching the sibling `prop-grounding-0709`'s naming fix), aliased into roadmap A2's `malcolm_ai_telemetry-*` later. → `resolved/` |
   | **OQ-005** confidence signal | **Hybrid** (logprobs where reliable, N-sample self-consistency fallback) | **Changed the plan**: new issue **`M2-I2-06`** (logprob path + reliability detection), calibration widened to both paths, per-path eval. M2-I2 re-reviewed (round 3, `pass-with-concerns`). → `resolved/` |
   | **OQ-002** default optimizer | **Reclassified**, not resolved | Was a self-deadlock: `blocks-milestones:[M3]` on an OQ that is *resolved by* `M3-I2-05` (an M3-internal issue). Now `blocks-issues:[M3-I2-05]` only. **Stays open and data-driven — the bakeoff decides.** |
   | **OQ-004** small-model JSON decode constraints | **Deferred** | Non-blocking. Only re-raises if small-model JSON decoding blocks P5. |

6. **Scope boundary vs. the post-cutover roadmap.** This proposal is **standalone** and
   boundary-cites roadmap **Initiative A3**. A supersession patch (applied, same MR)
   inserted a scope note at the top of A3: **eval-harness mechanics + the DSPy optimizer
   are now owned by `prop-dspy-route-0709`**; A3 retains the customer model-fitness matrix.

7. **Tracker = `plan-tree-only`.** HIP Phase 8 (tracker export) is **deferred
   indefinitely**. Rationale in `tracker-config.md`: the SMART fork inherits upstream
   cisagov's `blank_issues_enabled: false` issue-template config, and `gh label list`
   returns only GitHub's default label set — no SMART tracker decision exists yet.
   Mirrors the sibling `prop-langgraph-0513`'s call on the same fork.

8. **Sub-8h issue sizing is a deliberate initiative-wide convention**, not
   under-decomposition. Every iteration carries a `sizing-rationale:` frontmatter key
   justifying it against sizing-heuristics §3 (solo-dev + Claude-assisted scale;
   iteration totals land near one 8/80 work package).

9. **Effort reconciliation (open, non-blocking).** The per-issue decomposition sums
   **higher** than the proposal's compressed phase estimates — **M1 ~72h (~9d) vs the
   proposal's ~4–6d; M2 ~61h (~7.5d) vs ~3–4d**. The granular figure is the more honest
   one; the coarse numbers compressed the eval/optimizer rigor. **Recalibrate after
   M1-I1 executes** (the first real datapoint). Recorded in `milestone-index.md`.

10. **DR-F1 — the reusable SOP lesson from this session.** *ADR bodies lag merged code.*
    The Phase-2 prior-art scan read ADR-007's body (patch index ≤14) and missed that
    Patches 15–19 had shipped. Proposed SOP refinements (captured in the case study,
    **not yet adopted**): (a) Phase 2 must scan a sibling's `supersession-patches.md`,
    not just the ADR body; (b) the proposal template should slug-prefix its Phase 0.

---

## Repo + branch state

```
$ git -C /home/rcooley/_workspace/50.projects/31.SMART_malcolm status -sb
## langchain-poc...origin/langchain-poc [ahead 8]
```

- **Branch `langchain-poc` is 8 commits ahead of `origin/langchain-poc`** (which sits at
  `4290f3e9`). **Nothing from this session has been pushed since `2e99ca1e`.**
  The 8 unpushed commits split cleanly between two threads:

  | Thread | Unpushed commits |
  |---|---|
  | **`prop-dspy-route-0709`** (this session) | `8231f8d7` · `af769320` · `21dc3c6d` · `a7767d3c` |
  | **`prop-grounding-0709`** (sibling thread — *not this session*) | `4a00ab2d` · `89b4dc56` · `f1130542` · `0b529503` |

  **The push decision is the operator's.** Note that pushing `langchain-poc` publishes
  *both* threads' work — they are interleaved in history and cannot be pushed separately
  without a rebase.

- **The working tree is dirty (~20 files), and none of it belongs to this thread.**
  Every dirty path is under
  `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/` (plus that
  proposal's `handoff-record.md`) — the concurrent `prop-grounding-0709` session's
  in-flight work. **Do not commit, stash, or clean it as part of resuming this thread.**
  `prop-dspy-route-0709`'s own tree is **100% committed and clean**
  (`git status --short -- docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing`
  returns nothing).

- **`4290f3e9` is the code-anchor commit.** All 35 code locators in the planning tree are
  anchored as `github.inl.gov:SMART/malcolm@4290f3e9:<path>:L…`. That commit is the
  quant-bench work (`benchmark_models.py` + 15 `*-q*_K_M.yml` model cards + averaged
  results) that a *different* thread committed underneath this session's proposal.
  **Anchor any new refs at `@4290f3e9` for consistency** unless you deliberately re-baseline.

---

## Open items for next session

### The fork in the road (pick one — this is the real decision)

**Option A — Begin execution at `M1-I1` (eval corpus + scorer).** This is the Tier-1
linchpin: *every* downstream score (the CI floor gate, the adversarial gate, and the
M2/M3 MIPROv2/GEPA fitness metric) is measured against the artifacts M1-I1 produces.
Nothing else in the initiative can be honestly measured until it exists.

- **6 issues, ≈26h** — file:
  `M1-measure/iteration-1-eval-corpus-and-scoring.md`
- `M1-I1-01` (corpus schema + JSONL loader) is the **unblocked root** — it blocks all five
  siblings. Start there.
- `M1-I1-02` / `M1-I1-03` were OQ-001-gated; **OQ-001 is resolved (Mixed)**, so they are clear.
- Deliverables land under `api/project/ai/tests/eval/corpus/*.jsonl` + a shared
  `param_score` scorer importable by **both** the `benchmark_models.py` CLI and the pytest
  harness. "Shared" is load-bearing — the same function later becomes the DSPy `route_metric`.
- Drive it with the **`multi-agent-iteration-execution` SOP**
  (`docs/ai-integration/sops/multi-agent-iteration-execution/Standard Procedure.md`) — the
  same SOP the sibling `prop-langgraph-0513` used for M1–M3. Read
  `session-handoff-2026-06-10-m3-i2-start.md` in that tree for its worktree etiquette and
  the memorialized subagent-prompt gotchas; they apply verbatim here.

**Option B — Export the 52 issues to a tracker (HIP Phase 8).** Currently deferred:
`tracker-config.md` has `tracker: plan-tree-only`. To activate, flip that field and re-run
Phase 8 (which builds the plan↔tracker reverse-mapping table).

- **This is blocked on a real upstream decision, not on effort**: SMART has not decided
  where it tracks internal initiative work. The fork inherits cisagov's
  `blank_issues_enabled: false` (all issue reporting routes to upstream
  `cisagov/malcolm`), and the fork carries no project-specific labels. The
  `re-raise conditions` in `tracker-config.md` name exactly when to revisit.

### Smaller carried items

1. **`milestone-index.md` has a stale internal table.** Its "Iteration breakdown (Phase 4)"
   section still reads **51 issues / M2 = 14** (the pre-augmentation snapshot), while the
   Phase-7 decision-history entry immediately below it correctly records the `M2-I2-06`
   addition (→ **52 / 15**). The frontmatter `last-updated: 2026-07-09T22:15` is likewise
   stale. Cosmetic, but it will mislead a cold reader — worth a one-line fix on the next
   commit that touches the tree.

2. **Two code anchors are off by 2–3 lines.** In
   `api/project/ai/tests/benchmark_models.py`, the anchors at `:L86` (`BENCHMARK_QUERIES`)
   and `:L432` (`has_params`) resolve into the comment block ~2–3 lines *above* their actual
   targets — the quant-bench commit shifted those lines after the planners verified them.
   Kept as the author's intended region and flagged. Trivial to nudge at execution time.

3. **Effort recalibration** (see decision 9) — do it after M1-I1 lands, using its actuals.

4. **Coordinate with the concurrent sibling `prop-grounding-0709`** (roadmap Initiative A).
   It **consumes this proposal's P1 eval harness**, and it set the telemetry-index naming
   (`malcolm_ai_telemetry-*`) that OQ-003's `malcolm_ai_routing-*` will alias into. The two
   initiatives share the `langchain-poc` branch and the same fork. Check its planning tree
   (`docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/`) before touching
   anything telemetry-shaped.

5. **The two DR-F1 SOP refinements are proposed but unadopted** (case study is filed;
   CHANGELOG cross-link is queued evidence, no version bump). Adopt or reject them the next
   time `research-and-proposal-authoring` is versioned.

---

## Information sources

Read in this order for a cold start on this initiative.

**The plan (start here):**

1. `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/milestone-index.md`
   — master status dashboard + full decision history through Phase 7. **The single most
   useful file.** (Mind the stale Phase-4 table noted above.)
2. `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/M1-measure/iteration-1-eval-corpus-and-scoring.md`
   — what Option A actually executes: 6 issues, dependency graph, doc anchors.
3. `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/open-questions/index.md`
   — OQ index. Resolved OQs live in `open-questions/resolved/`; `OQ-002` remains active
   (intra-milestone); `OQ-004` is in `open-questions/deferred/`.
4. `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/tracker-config.md`
   — the Option-B decision surface (tracker choice + re-raise conditions + override authority).

**The proposal (the binding source the plan decomposes):**

5. `docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md`
   — **Status: Stable**, 578 lines. Phases P1–P6 core (~12–16d) + P7 stretch.
6. `docs/ai-integration/proposals/prop-dspy-route-0709/research-notes/`
   — `00-scope-statement` · `01-prior-art-summary` · `02-synthesis-and-boundary` ·
   `03-gepa-evolutionary-optimizer`.
7. `docs/ai-integration/proposals/prop-dspy-route-0709/audit-report.md`
   — the Phase-6 overlap audit **and** the clean re-audit. Read if you want to know what
   the gate caught (the ADR-vs-merged-code gap).
8. `docs/ai-integration/proposals/prop-dspy-route-0709/supersession-patches.md`
   — the roadmap-A3 scope patch (applied).
9. `docs/ai-integration/proposals/prop-dspy-route-0709/handoff-record.md`
   — the formal proposal → HIP seam.

**Context (the ground this stands on):**

10. `docs/adr/007-langgraph-orchestrator.md` — **ADR-007**, the routing design intent.
    §6 records the fragility that motivates this whole initiative: a prompt/catalog
    change swung the benchmark **10/14 → 3/14**. **Read
    `docs/ai-integration/proposals/prop-langgraph-0513/supersession-patches.md` alongside
    it, not just the ADR body** — that is the DR-F1 lesson. The ADR body's patch index
    stops at 14; the companion now carries 22, and Patches 15–19 (which shipped the
    two-step fix and reframed the async defect) are invisible from the ADR alone.
11. `docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md`
    — the roadmap. **Initiative A3** carries the supersession scope note this proposal wrote.
12. `docs/ai-integration/sops/research-and-proposal-authoring/case-studies/dspy-optimized-routing-2026-07-09.md`
    — this session's own case study (finding **DR-F1**).
13. `docs/ai-integration/sops/hierarchical-initiative-planning/Standard Procedure.md` (v1.3)
    — the planning SOP this tree was authored under. **You do not re-run it**; the plan is `ready`.
14. `docs/ai-integration/sops/multi-agent-iteration-execution/Standard Procedure.md`
    — the SOP Option A runs under.
15. `docs/ai-integration/prop-langgraph-0513-langgraph-migration/session-handoff-2026-06-10-m3-i2-start.md`
    — the sibling initiative's handoff. **Its "Worktree etiquette" and "Recurring
    subagent-prompt gotchas" sections apply verbatim to M1-I1 execution.** Also the
    source for the Python-env conventions (full production pin set; `.git` is a *file*
    in a worktree).

**Session memory (file-based; Basic Memory is NOT configured for this project):**

16. `~/.claude/projects/-home-rcooley--workspace-50-projects-31-SMART-malcolm/memory/project_prop_dspy_route_0709.md`
    — the resume checkpoint written at the end of this session, indexed from that
    directory's `MEMORY.md`. Loads automatically in a fresh Claude session in this repo.

---

## Things explicitly NOT to do

- **Do not touch the dirty working-tree files.** They all belong to the concurrent
  `prop-grounding-0709` thread. Do not commit, stash, or clean them while resuming this one.
- **Do not push `langchain-poc` without an explicit operator decision.** The 8 unpushed
  commits contain *two* threads' work; pushing publishes both.
- **Do not re-run the HIP planning SOP on this tree.** All four milestones are `ready`.
  Phases 1–7 are complete; Phase 8 is a deliberate deferral, not an omission.
- **Do not resolve `OQ-002` (MIPROv2 vs GEPA) by argument.** It is deliberately open and
  **data-driven** — `M3-I2-05` (the bakeoff) decides it. Picking a default now would throw
  away the entire point of the M3 bakeoff.
- **Do not add `dspy` or `litellm` to the production dependency set.** Mode A is the whole
  architecture: they are dev-only, hash-pinned (`litellm<=1.82.6`), and M3 has a
  runtime-purity gate that will fail if they become reachable from the runtime image.
- **Do not modify the review artifacts** (`review-iteration-*.md`, `review-milestone.md`,
  the archived `-r1`/`-r2` rounds). They are the historical record of the Phase-5/6 gates.

---

**End of handoff.** The plan is a complete, review-hardened, execution-ready artifact.
Next stop: `M1-I1-01`.
