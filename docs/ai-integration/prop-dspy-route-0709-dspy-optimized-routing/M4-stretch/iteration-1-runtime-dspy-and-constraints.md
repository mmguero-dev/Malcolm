---
title: "Iteration 1: Runtime DSPy and Constraints"
type: note
permalink: prop-dspy-route-0709/planning/m4-stretch/iteration-1-runtime-dspy-and-constraints
sop-version: 1.3
tags: [planning, milestone-4, iteration]
sizing-rationale: >
  Single-iteration milestone — this trips the PMBOK single-child-collapse
  rule (one iteration under M4) and therefore carries this rationale per
  sizing-heuristics § 3. The collapse is deliberately NOT applied because
  M4 wraps a single proposal phase (P7) that is an explicitly-optional,
  fully-gated stretch which may resolve to a decision-only, no-code outcome
  ("a documented decision not to pursue Mode B", P7 Deliverables). Folding
  P7 into an iteration under M3 would blur M3's clean "ship the baked
  Mode-A artifact, keep the runtime image pure" acceptance boundary (see the
  milestone-level sizing-rationale for M4 in milestone-index.md), and
  manufacturing a second filler iteration to hit the 2–5-iterations target
  would be spurious decomposition of work that does not yet exist — three of
  the four issues are conditional on the gate. Four issues sits below the
  6–10 per-iteration target but above the `< 3` warn floor, so no warn
  signal fires; the effective UNCONDITIONAL count is one (M4-I1-01), which
  is the honest shape of an optional stretch that may stop at a decision.
  M4-I1-01 is a bounded decision spike, verb-named per the sizing-heuristics
  § 2 noun-test spike exception, and capped at M (4–8h). The M-rated
  conditional issues straddle the strict 8h floor — intentional and
  consistent with the initiative-wide S/M single-concern issue pattern (cf.
  the M1-I1 / M3-I2 rationales in the sibling prop-langgraph-0513 tree).
  Vertical slice: the outcome is a runtime Mode-B routing capability behind
  a default-off flag (or a recorded decision not to build it) — not a
  horizontal architectural layer.
---

# Iteration 1: Runtime DSPy and Constraints

**Milestone:** M4 — stretch
**Goal:** A go/no-go decision on Mode-B runtime DSPy is recorded. On **NO-GO**, the milestone resolves to a documented decision not to pursue Mode B (P7 Deliverables) and this is the terminal outcome. On **GO**, a feature-flagged `safety_dspy` runtime branch lands behind `_invoke_with_fallback_chain` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L227`) — default-off, preserving the `AgentState` contract (`routing_attempts` union accumulation + the `tool_selection` stash) and running the M3-baked compiled program through a litellm-free `dspy.BaseLM` subclass — with `dspy.Refine`/`dspy.BestOfN` graded-reward constraint enforcement (allowlist membership + param-schema match) and the router+params flow optionally modeled as a 2-module DSPy program, all measured against the M1 held-out test / CI floor.
**Estimated Effort:** ~20–48h on the **GO** path (≈3–6 calendar days at solo pace: M4-I1-01 spike + M4-I1-02 L + M4-I1-03 M + M4-I1-04 M) — or ~4–8h on the **NO-GO** path (M4-I1-01 decision spike alone; M4-I1-02/03/04 dropped). M4-I1-01 is the only unconditional issue; the other three execute only on a GO decision.

## Prerequisites

- **M3 (optimize-ship) complete** — the entire Mode-B stretch builds on the baked Mode-A artifacts and the runtime-purity guarantee. Specifically required:
  - P5/P6 winning compiled program **baked into the `with_structured_output` prompt path** (Mode A) and the version-stamped artifact store + provenance telemetry (P6.1/P6.2) — Mode B reuses this compiled program as its runtime program rather than re-optimizing.
  - **P6.3 runtime-purity invariant green** (no `dspy`/`litellm` import reachable from the runtime image) — this is the invariant Mode B knowingly puts pressure on, so the go/no-go spike (M4-I1-01) must be measured against a known-clean baseline.
- **M2 (tune) complete** — the P3.2 confidence/abstention path and the P4 DSPy offline foundation (typed Signature + shared `route_metric` + dev-only hash-pinned `dspy`/`litellm` group) are the comparison baseline and the reusable Signature for the runtime program.
- **M1 (measure) complete** — the P1 versioned corpus + `route_score`/`param_score` scoring + assertion-bearing CI floor gate are the measurement surface the go/no-go decision and every conditional issue are scored against.
- No prior M4 iteration (M4 is a single-iteration milestone — see `sizing-rationale`).

## Documentation references consulted during planning

- Proposal P7 (binding source for all four issues): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L428-L446`
- Proposal Background — the supply-chain rationale Mode A exists to preserve (LiteLLM offline-only, March-2026 compromise): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L38-L41`
- Proposal Non-goals — "Not runtime DSPy in the hot path" (Mode A default, Mode B stretch): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L59-L61` + `:L101`
- Proposal Risks — LiteLLM supply-chain row (Mode A keeps `dspy`/`litellm` out of the runtime image; the risk Mode B reopens): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L500`
- Proposal P6.3 — the runtime-purity CI invariant Mode B pressures: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L414-L418`
- `_invoke_with_fallback_chain` — the seam Mode B branches behind, plus the `routing_attempts` no-reducer union contract (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L49-L57`) and the `_selection_stash` stash on `additional_kwargs["tool_selection"]` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L596`): `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L227` + `:L49-L57` + `:L596`
- `_safety_two_step_impl` — the router+params flow the 2-module DSPy program mirrors (routing-shortcut-aligned since Patch 15): `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L745`
- `enforce_allowlist` — the heuristic the graded-reward constraint may augment/replace (called from `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/graph.py:L213,L364`): `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/workflow_executor.py:L459`
- Milestone-index M4 milestone-level sizing-rationale (why M4 is a distinct optional milestone): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/milestone-index.md:L26-L30`
- SOP sizing-heuristics (single-child-collapse, noun-test spike exception, 8/80): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/sops/hierarchical-initiative-planning/sizing-heuristics.md`

## Proposal anchors

- P7 § header + effort ("L — deferred/stretch"): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L428-L430`
- P7 § Mode-B runtime module (D4) — `safety_dspy` behind `_invoke_with_fallback_chain`; prefer `dspy.BaseLM` over `dspy.LM`: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L432-L436`
- P7 § Constraint enforcement (D6) — `dspy.Refine`/`dspy.BestOfN` graded reward; NOT `dspy.Assert`/`dspy.Suggest`: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L437-L440`
- P7 § Two-step DSPy pipeline (D6) — router+params as a 2-module program: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L441-L442`
- P7 § Deliverables — "(stretch) `safety_dspy` branch + flag; or a documented decision not to pursue Mode B": `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L444-L446`

## Issues

### M4-I1-01: Decide go/no-go on Mode-B runtime DSPy (bounded decision spike)

- **Description:** Bounded **decision spike** (verb-named per the noun-test spike exception) that decides whether Mode-B runtime DSPy is worth the supply-chain + hot-path cost versus staying Mode-A-only, and records a **go/no-go as a decision**. This is the **gate** for the milestone: M4-I1-02/03/04 are conditional on a GO outcome. Weigh three axes against the M3-landed baseline: **(a) supply-chain** — Mode A's entire justification is keeping `dspy`/`litellm` out of the runtime image (proposal Background `:L38-L41`, Risks LiteLLM row `:L500`, and the P6.3 runtime-purity invariant `:L414-L418`). Mode B reintroduces DSPy at runtime; assess whether the litellm-free `dspy.BaseLM`-subclass path (see M4-I1-02) *fully* preserves the P6.3 invariant or only *narrows* it (DSPy itself, minus LiteLLM, would still become runtime-reachable — decide whether that is acceptable and how P6.3's CI assertion must be re-scoped). **(b) hot-path latency** — `dspy.Refine`/`dspy.BestOfN` and multi-module programs add extra model rollouts to the `/ask` critical path; estimate/measure the marginal ms against the M2 confidence-abstention + M3 baked-artifact baseline. **(c) marginal quality** — does runtime constraint enforcement + refine beat the already-baked Mode-A prompt (plus M2 abstention) on the P1 held-out test by enough to justify (a)+(b)? **Output:** a recorded decision (a `## Decision` block in this milestone folder and/or an ADR-007 addendum) with the rationale. On **NO-GO** → the milestone's terminal deliverable is "a documented decision not to pursue Mode B" (P7 Deliverables `:L444-L446`) and M4-I1-02/03/04 are dropped. On **GO** → M4-I1-02/03/04 proceed, and the decision must state the accepted P6.3 re-scoping.
- **Labels:** `research`, `dspy`, `routing`, `supply-chain`
- **Effort:** M (4–8 hr) — a bounded evaluation across three axes producing a written decision; time sinks are the supply-chain re-scoping analysis of the P6.3 invariant and a small hot-path latency measurement/estimate against the M3 baseline. Capped at M (bounded-spike discipline).
- **Blocks:** M4-I1-02, M4-I1-03, M4-I1-04 (all conditional on a GO outcome)
- **Blocked by:** M3 complete (prerequisite — needs the baked Mode-A artifacts + P6.3-green baseline + M2 abstention + M1 CI floor to measure against). No intra-iteration blocker — this is the first, unconditional issue.
- **Open Questions:** — (M4 carries no OQs. If the spike surfaces a new decision-worthy ambiguity, raise it as an OQ at that time; none is pre-registered here.)
- **Notes:** Cite proposal anchor `prop-dspy-route-0709/P7` (`github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L428-L446`). The decision is the milestone's honest branch point — a NO-GO is a *complete and valid* milestone outcome, not a failure. Do NOT begin any M4-I1-02..04 code before this decision is recorded. Keep the spike throwaway/analytical; a GO does not inherit spike code as production.

### M4-I1-02: Mode-B `safety_dspy` feature-flagged runtime routing branch (D4) — conditional on GO

- **Description:** **(Conditional — executes only on a GO decision from M4-I1-01.)** Add a feature-flagged `safety_dspy` branch behind `_invoke_with_fallback_chain` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L227`) that routes the tool-selection decision through a **runtime DSPy program** (the M3-baked compiled program) instead of the direct `with_structured_output` call, gated by a flag that is **default-off**. The branch MUST preserve the `AgentState` contract: (i) the `routing_attempts` accumulation semantics — the no-reducer union-of-prior-plus-new pattern (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L49-L57`), returned only when attempts actually accumulate; and (ii) the `tool_selection` stash on `additional_kwargs` via `_selection_stash` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L596`) so downstream nodes are unaffected. Per P7, **prefer a `dspy.BaseLM` subclass** wrapping the app's existing chat clients (litellm-free) over the default `dspy.LM` — this is the specific mechanism that keeps LiteLLM out of the runtime path even in Mode B, and its acceptance/P6.3 re-scoping is a precondition set by M4-I1-01. No node topology changes (the graph/`safety_*` nodes are owned by `prop-langgraph-0513`); this is an alternate implementation *behind* the existing seam.
- **Labels:** `dspy`, `routing`, `python`, `llm`, `supply-chain`
- **Effort:** L (1–3 days) — the core Mode-B module: the `dspy.BaseLM` subclass over the app clients, the flag plumbing, the branch wiring behind `_invoke_with_fallback_chain`, `AgentState`-contract preservation (`routing_attempts` union + stash), and coverage proving parity with the Mode-A path (same contract, flag-off unchanged). This is P7's largest single deliverable.
- **Blocks:** M4-I1-03, M4-I1-04 (both plug into / wrap the `safety_dspy` runtime program this issue establishes)
- **Blocked by:** M4-I1-01 (the go/no-go gate — conditional)
- **Open Questions:** —
- **Notes:** Cite proposal anchor `prop-dspy-route-0709/P7` D4 (`github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L432-L436`) and the seam anchors `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L227` / `:L49-L57` / `:L596`. Flag default-off is mandatory — Mode A stays the shipping default; Mode B is opt-in behind the flag. Reuse the M3 version-stamped compiled program (P6.2) as the runtime program rather than re-optimizing at runtime.

### M4-I1-03: Graded-reward routing-constraint enforcement — `dspy.Refine`/`dspy.BestOfN` (D6) — conditional on GO

- **Description:** **(Conditional — executes only on a GO decision from M4-I1-01, and builds on the `safety_dspy` branch.)** Add runtime constraint enforcement using **`dspy.Refine`/`dspy.BestOfN`** with a **graded reward** = allowlist membership + param-schema match, wrapping the `safety_dspy` program from M4-I1-02. Explicitly **NOT** `dspy.Assert`/`dspy.Suggest` (deprecated in DSPy 2.6+, per P7). The graded reward retries/selects the best-of-N candidate that satisfies membership + schema, rather than the current post-hoc "replace out-of-allowlist selection with `unknown`" heuristic. This **may augment or replace** the existing `enforce_allowlist` heuristics (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/workflow_executor.py:L459`, called from `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/graph.py:L213,L364`) — decide augment-vs-replace during execution and record it. Reuse the P1.3 `param_score` / P4.2 `route_metric` as the schema-match component of the reward so the constraint and the eval harness share one scorer.
- **Labels:** `dspy`, `routing`, `python`
- **Effort:** M (4–8 hr) — author the graded reward (reusing `param_score` for the schema-match half + allowlist-membership for the other), wire `dspy.Refine`/`dspy.BestOfN` around the `safety_dspy` program, decide + implement augment-vs-replace of `enforce_allowlist`, and cover the pass/fail-and-retry behavior.
- **Blocks:** —
- **Blocked by:** M4-I1-02 (needs the `safety_dspy` runtime program to wrap), and transitively M4-I1-01
- **Open Questions:** —
- **Notes:** Cite proposal anchor `prop-dspy-route-0709/P7` D6 constraint bullet (`github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L437-L440`) and the `enforce_allowlist` anchor (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/workflow_executor.py:L459`). The "not `dspy.Assert`/`Suggest`" constraint is binding — those APIs are deprecated. If the graded-reward path *replaces* `enforce_allowlist`, keep the heuristic as a Mode-A fallback (flag-off must still enforce the allowlist the current way).

### M4-I1-04: Two-step router+params as a 2-module DSPy program (D6) — conditional on GO

- **Description:** **(Conditional — executes only on a GO decision from M4-I1-01, and builds on the `safety_dspy` branch.)** Model the existing two-step router+params flow (`_safety_two_step_impl`, `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L745`) as a **2-module DSPy program** running under the `safety_dspy` branch: module 1 = `query + surface → tool` (routing-shortcut catalogue), module 2 = `tool + query → params`. Preserve the same `AgentState` contract and the routing-shortcut-name alignment that shipped in Patch 15 (step-2 consumes the shortcut catalogue, not raw MCP tool names). This is the runtime-DSPy analogue of the P3.3 single-vs-two-step-vs-router strategy bakeoff — score it on the M1 held-out test / eval harness so the two-step-vs-single choice under Mode B is data-driven, not assumed.
- **Labels:** `dspy`, `routing`, `python`
- **Effort:** M (4–8 hr) — author the 2-module program, wire it into the `safety_dspy` two-step path, and evaluate it against the single-module `safety_dspy` program on the held-out test.
- **Blocks:** —
- **Blocked by:** M4-I1-02 (needs the `safety_dspy` runtime branch), and transitively M4-I1-01
- **Open Questions:** —
- **Notes:** Cite proposal anchor `prop-dspy-route-0709/P7` D6 two-step bullet (`github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L441-L442`) and `_safety_two_step_impl` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L745`). Independent sibling of M4-I1-03 (both wrap M4-I1-02's program but do not depend on each other). The Patch-15 shortcut-name alignment is a hard preservation constraint — do not regress step-2 back to raw tool names.

## Iteration completion criteria

- [ ] **M4-I1-01 recorded** — a go/no-go decision on Mode-B runtime DSPy is written to the milestone folder (and/or an ADR-007 addendum) with the three-axis rationale (supply-chain / hot-path latency / marginal quality) and, on GO, the accepted P6.3 re-scoping.
- [ ] **If NO-GO:** M4-I1-02/03/04 are marked dropped; the milestone's terminal deliverable is the documented decision not to pursue Mode B (P7 Deliverables). Iteration complete.
- [ ] **If GO — M4-I1-02:** `safety_dspy` feature-flagged branch lands behind `_invoke_with_fallback_chain`, default-off, preserving the `AgentState` contract (`routing_attempts` union + `tool_selection` stash), routing through a litellm-free `dspy.BaseLM` subclass over the M3-baked program; flag-off parity with the Mode-A path proven.
- [ ] **If GO — M4-I1-03:** `dspy.Refine`/`dspy.BestOfN` graded-reward (allowlist membership + param-schema match) constraint enforcement wraps `safety_dspy`; the augment-vs-replace decision for `enforce_allowlist` is recorded; flag-off allowlist enforcement unchanged.
- [ ] **If GO — M4-I1-04:** the two-step router+params flow is modeled as a 2-module DSPy program under `safety_dspy`, Patch-15 shortcut-name alignment preserved, and scored against the single-module program on the M1 held-out test.
- [ ] **If GO:** the P6.3 runtime-purity CI invariant is re-scoped per the M4-I1-01 decision and re-verified (DSPy-reachable-but-LiteLLM-absent, or whatever the decision accepted) — the supply-chain posture is explicit, not silently regressed.
