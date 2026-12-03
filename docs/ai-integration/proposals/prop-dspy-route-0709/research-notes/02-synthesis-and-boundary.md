# Synthesis & Boundary Statement — prop-dspy-route-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 4
**Date**: 2026-07-09
**Inputs**: `00-scope-statement.md`, `01-prior-art-summary.md`, three Phase-3
research slices (optimizers/metric, LM-provider/structured-output/portability,
eval/assertions/confidence).

## Plain-language synthesis (frames the proposal Background)

Malcolm's AI router already works but is *fragile and unmeasured*: the tool-choice
is one `with_structured_output(ToolSelection)` call whose accuracy swings wildly
with prompt wording (ADR-007 §6: 10/14 → 3/14 from a catalog change), yet the only
accuracy signal lives in a benchmark CLI pytest never runs. The fix is two moves
that reinforce each other. First, **measure**: promote the benchmark into a
versioned, CI-gated eval harness with a quality floor. Second, **optimize the
instructions, not by hand**: DSPy's MIPROv2 rewrites the exact thing that is
fragile — the instruction text — and co-tunes a few demos, using the Haiku
fallback as a teacher to bootstrap examples for the small local models. Crucially,
DSPy runs **offline only**: we compile a program, extract the optimized
instruction string + demos as plain data, and bake them into the *existing*
production prompt path. DSPy and its transitive LiteLLM dependency never touch the
runtime image — which preserves the LiteLLM-dev / `any-llm`-prod portability
requirement and sidesteps the real, named LiteLLM supply-chain compromise.

## Cross-slice recommendation table (convergent picks)

| Decision | Recommendation | Evidence (slice) | Confidence |
|---|---|---|---|
| DSPy version | 3.2.x (stable; adapters decoupled from litellm at 3.2.0) | S1, S2 | High |
| Optimizer (baseline rung) | **MIPROv2** (`auto="light"` first) — rewrites *instructions* + co-tunes ~4 demos; BootstrapFewShotWithRandomSearch as cheap floor | S1 (instruction-tuning generalizes; demo-tuning overfits) | High |
| Optimizer (evolutionary track — **first-class**, per user 2026-07-09) | **GEPA** (Genetic-Pareto reflective evolution) — mutates instructions via NL-reflection on *textual feedback*, keeps a Pareto frontier; paper reports ~35× fewer rollouts and ~10–14% over MIPROv2. Fits because our eval emits rich per-example failure feedback (near-miss confusion, injection-not-refused). Run as a comparative bakeoff vs MIPROv2 | S1, GEPA slice | Med-High |
| Teacher model | Anthropic **Haiku** bootstraps demos for the small models | S1 | High |
| Signature/module | Typed `dspy.Predict` with a `Literal` tool enum + `dict` params; **skip CoT** on <3B models | S1 | High |
| Structured output on small models | DSPy ChatAdapter→JSONAdapter fallback + `json_repair` is *more forgiving* than a single `with_structured_output` call; neither guarantees valid JSON without decode-time constraints | S2 | Med-High |
| Integration mode | **Mode A** — offline compile → extract `p.signature.instructions` + `p.demos` (or `save(save_program=False)` JSON) → bake into existing `with_structured_output` path. Mode B (runtime DSPy) deferred | S2 (Mode A is the intended offline/online split) | High |
| Eval harness | `dspy.Evaluate(devset, metric)` → `.score`; write the CI floor-gate yourself (`assert score >= FLOOR`), `save_as_json` for baseline diffing | S3 | High |
| Metric | one `route_metric` — float (weighted route+param) when `trace is None`, bool when bootstrapping; drives Evaluate AND optimizer | S1, S3 | High |
| Constraint enforcement | **`dspy.Refine`/`dspy.BestOfN`** (graded reward) — `dspy.Assert`/`Suggest` are **DEPRECATED** (2.6+) | S3 | High |
| Confidence/abstention (R2) | **N-sample self-consistency agreement** (verbalized confidence saturates on small models; Ollama logprobs fragile over OpenAI-compat). Decide abstain→`unknown`/escalate in routing code, calibrate threshold on held-out set | S3 | High |
| Adversarial eval (T5) | Gate CI on **both** attack-success-rate (injection/off-topic → `unknown`) *and* false-abstain-rate (benign must still route) | S3 | High |
| Corpus (T1) | 40/40/20 train/dev/test, stratified by category×surface, ≥200 examples before MIPROv2, ground-truth params + dedicated adversarial-`unknown` stratum | S1, S3 | High |
| Sampling controls (R1) | Add temperature/seed to card schema+factory; final routing near-temp-0 for reproducible exact-match, temp>0 only during bootstrap | S1, S2 | High |
| Supply-chain | dev-only dep group; **hash-pin via `uv lock`**, `litellm<=1.82.6` (1.82.7/1.82.8 malicious, 2026-03-24); never in runtime image; audit transitives (`uv pip tree`) | S2 | High |

## Boundary statement

`prop-langgraph-0513` **owns the routing substrate** (the `StateGraph`, the
`safety_*` nodes, `ToolSelection`, `render_tool_prompt`, `fallback_chain`,
`benchmark_models.py`); `prop-dspy-route-0709` **owns measuring and optimizing the
routing decision quality** on top of that substrate, changing no node topology and
deleting no file the migration created. Against the roadmap, **roadmap A3 retains
the customer-facing model-fitness recommendation matrix**; this proposal owns the
**eval-harness mechanics and the DSPy optimizer** that A3 assumed but never
specified.

### Boundary claims (path:line)

| Claim | Owner cited | Evidence |
|---|---|---|
| The routing substrate (graph, safety nodes, ToolSelection) is pre-existing and not re-architected | `prop-langgraph-0513` | `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:39` (Goal 1: StateGraph replaces loop) |
| Prompt fragility (10/14→3/14) is the motivating evidence | ADR-007 | `docs/adr/007-langgraph-orchestrator.md:454` (§6 routing-shortcut catalogue restoration) |
| The P7.1 acceptance gate (≥ baseline; fallback ≥95%) is the floor our T2 extends, not replaces | ADR-007 | `docs/adr/007-langgraph-orchestrator.md:354` (Validation acceptance threshold) |
| The 14-query benchmark is the seed corpus to expand | roadmap A3 | `docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md:133` ("Seed only — needs O(hundreds)-query expansion for A3") |
| The model-fitness matrix (customer deliverable) stays with the roadmap | roadmap A3 | `docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md:61` (matrix "Published as a customer-facing recommendation matrix") |
| The two-step step-2 shortcut-name defect + sync-over-async defect are pre-identified | ADR-007 | `docs/adr/007-langgraph-orchestrator.md:664` (Patch-15/16 candidates) |

## Supersession candidates (→ Phase 7 patch list)

1. **roadmap A3** (`2026-06-10-post-cutover-roadmap-exec-summary.md` §A3, lines
   56–65): add a marker that the *eval-harness mechanics* (assertion-bearing,
   CI-gated corpus + scoring + DSPy optimizer) are now owned by
   `prop-dspy-route-0709`; A3 retains the model-fitness recommendation matrix.
   Land path: **same MR** (roadmap is a DRAFT in-tree, no in-flight branch).
