# Prior-Art Summary — prop-dspy-route-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 2 (MANDATORY GATE)
**Date**: 2026-07-09

## Method

Ran the Phase-2 mechanical scans (recent-merges 6mo, worktree/branch list, ADR
scan, AGENTS.md binding-standards scan) plus a deep read of the AI integration
(`api/project/ai/**`) via three parallel Explore subagents (routing architecture,
test suite, LLM-provider layer) and direct reads of `agent/safety.py`,
`agent/selections.py`, `tests/benchmark_models.py`, `docs/adr/007`, and the
post-cutover roadmap exec-summary.

## Findings

### F-PA1 — Sibling proposal `prop-langgraph-0513` (LangGraph migration) — **adjacent**

- **Where**: `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
  (Status: Stable, Stabilized 2026-05-13; SLUGS.md status: implementing).
- **Constrains?** Yes — it built the entire substrate this proposal optimizes:
  the `StateGraph`, the `safety_*` routing nodes, `ToolSelection` schema, the
  `render_tool_prompt` catalog, the `fallback_chain` model-failover, and
  `benchmark_models.py`. This proposal does **not** re-architect any of it; it
  adds an eval harness around the existing benchmark and a DSPy optimizer behind
  the existing `with_structured_output` seam.
- **Verdict**: `adjacent`. Boundary: prop-langgraph-0513 *owns the routing
  substrate*; prop-dspy-route-0709 *owns measuring and optimizing the routing
  decision quality*. No file the migration created is deleted or re-owned.

### F-PA2 — Post-cutover roadmap exec-summary (DRAFT) — **partial overlap**

- **Where**: `docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md`
  (Status: DRAFT; not a slug'd SOP proposal — a pre-proposal brainstorm).
- **Overlap**: Initiative **A3** ("Eval harness and model-fitness matrix",
  lines 56–65) contains two evals: a corpus-fitness eval and a model-fitness
  matrix, both piping telemetry into A2's index. It explicitly names
  `tests/benchmark_models.py` as the "seed eval corpus … needs O(hundreds)-query
  expansion for A3" (line 133).
- **Resolution**: This proposal implements the **eval-harness mechanics** (the
  assertion-bearing, CI-gated corpus + scoring) that A3 assumed but did not
  specify, and adds a **DSPy optimizer** A3 never contemplated. The
  **customer-facing model-fitness recommendation matrix** (A3's headline
  deliverable) stays with the roadmap. → **supersession patch** filed against A3
  (Phase 7) marking the eval-harness-mechanics slice as owned here; land path =
  same MR (the roadmap is a DRAFT in `main`/`langchain-poc`, not on an in-flight
  branch).
- **Verdict**: `partial overlap` — scoped by the Phase-1 OUT list (R5→A1, R6→A3).

### F-PA3 — ADR-007 (LangGraph orchestrator + defensive routing) — **binding**

- **Where**: `docs/adr/007-langgraph-orchestrator.md` (Status: Implemented).
- **Binding constraints on this proposal's territory**:
  - The R-override fallback chain is **model-failover**, not intent routing
    (§"Defensive-routing mitigation"). This proposal must not conflate the two;
    R7 (confidence cascade) is explicitly OUT of the Core scope.
  - The P7.1 acceptance gate (§Validation): default model routing accuracy must
    stay ≥ baseline; fallback ≥95%. Our eval-harness quality-floor gate (T2)
    should *reuse/extend* this gate, not invent a competing one.
  - §6 "routing-shortcut catalogue restoration": advertising raw MCP tool names
    regressed the benchmark **10/14 → 3/14**. This is the load-bearing evidence
    for the DSPy thesis (prompt fragility) and must be cited.
  - §17 sync-over-async `StructuredTool` defect and the `_safety_two_step_impl`
    step-2 shortcut-name incompatibility are named Patch-15/16 candidates — this
    proposal's T4 adopts them as defect-regression work.
- **Verdict**: `adjacent`/`binding` — cite anchored line refs; do not contradict.

### F-PA4 — `benchmark_models.py` + `benchmark_results/results.jsonl` — **already-shipped seed**

- **Where**: `api/project/ai/tests/benchmark_models.py` (14-query corpus,
  `route_score`/`param_score`/`avg_ms`, `--spectrum` sweep of 11 models);
  `benchmark_results/results.jsonl` (14 run records).
- **Impact**: This proposal *builds on* it (T1 promotes the corpus to a versioned
  labeled dataset; T3 upgrades boolean `has_params` → param-content scoring). It
  does **not** replace the CLI; it adds an assertion-bearing pytest layer. Note
  the file is deliberately NOT collected by pytest (filename lacks `test_`).
- **Verdict**: `clean` (extend, don't collide).

### F-PA5 — Binding standard `docs/…/prop-langgraph-0513-langgraph-migration/AGENTS.md` — **check**

- The only `AGENTS.md` in `docs/`. It governs the langgraph-migration planning
  tree's execution conventions. This proposal will produce a *sibling* planning
  tree at `docs/ai-integration/prop-dspy-route-0709-.../`; it should mirror the
  same conventions, not modify the existing file.
- **Verdict**: `adjacent`.

### F-PA6 — Global `CLAUDE.md` conventions — **binding (light)**

- `docker compose` (not `docker-compose`); `uv` for all Python + dependency
  adds; no Bitnami charts. Relevant: any spike/eval tooling uses `uv add` for
  `dspy`/deps, and any container work uses `docker compose`.
- **Verdict**: `adjacent`/`binding`.

### F-PA7 — In-flight work — **no collision**

- Active worktree/branch `prop-langgraph-0513/M3-I2` (`../SMART_malcolm-m3-i2`).
  It is the M3 acceptance-gate branch; it touches the same *files*
  (`safety.py`, `benchmark_models.py`) but is a **closing** milestone, not an
  active feature front. Any T4 defect fix must rebase on its merged state, but
  there is no concurrent competing edit to the same lines expected.
- No `dspy` reference exists anywhere in the repo (greenfield) — confirmed by
  `grep -rl -i dspy` returning nothing.
- **Verdict**: `clean`, with a sequencing note (land after M3-I2 merges).

## Is the proposal still warranted?

**Yes.** No prior work implements: (a) an assertion-bearing, CI-gated routing
eval; (b) param-content scoring; (c) any prompt/program optimizer; (d) sampling
controls in the card schema; (e) confidence/abstention on the tool pick. The
roadmap A3 *assumes* an eval harness but does not specify or build one, and never
contemplates DSPy. The proposal is warranted and cleanly scoped.

## Feeds into Phase 3 (what research agents must EXCLUDE)

Research agents are briefed to **exclude** repo-internal facts (already mapped
above) and focus on *external/current DSPy knowledge*: optimizer selection, LM
provider integration, structured output, production artifact management,
confidence/abstention methods, and eval-corpus design.
