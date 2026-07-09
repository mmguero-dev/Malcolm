# Research Note — GEPA (Evolutionary Optimizer) — prop-dspy-route-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 3 (supplementary slice added
per user direction 2026-07-09: "incorporate the evolutionary testing framework for
DSPy").

## Why this note

The user asked to make DSPy's **evolutionary** optimizer first-class. In DSPy that
is **GEPA (Genetic-Pareto)** — a reflective evolutionary prompt optimizer. This
note captures the grounded facts feeding `prop-dspy-route-0709/P5.2`.

## Key facts (cited)

- **What**: reflective evolutionary optimizer. Reflection LM reads trajectories +
  **textual feedback**, diagnoses failure in natural language, proposes revised
  instructions; maintains a **Pareto frontier** (keeps every candidate best on ≥1
  instance), samples parents proportional to instances-won, supports merge/crossover.
  Paper: *GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning*,
  Agrawal et al., **arXiv:2507.19457** (ICLR 2026 oral).
- **Sample efficiency**: beats MIPROv2 by >10% aggregate; up to ~35× fewer rollouts
  than RL/GRPO. (Numbers vary by paper revision.)
- **API**: `dspy.GEPA(metric, *, auto='light'|'medium'|'heavy' | max_full_evals |
  max_metric_calls [pick ONE], reflection_lm=, reflection_minibatch_size=3,
  candidate_selection_strategy='pareto', use_merge=True, seed=0, ...)`.
  Feedback-metric signature:
  `metric(gold, pred, trace, pred_name, pred_trace) -> dspy.Prediction(score, feedback)`.
  Docs: https://dspy.ai/api/optimizers/GEPA/overview/
- **Reflection LM decoupled from target**: optimize the small Ollama model (runs
  rollouts) while Haiku/Sonnet is the `reflection_lm` (DSPy default: strong model,
  `temperature=1.0`, large `max_tokens`).
- **Good feedback = specific, diagnostic, actionable** — name predicted-vs-expected
  label, category/stratum, and *why*. Our near-miss / attack-success / false-abstain
  strata are ideal feedstock.
- **Maturity**: headline feature since DSPy 3.0.0 (Aug 2025); stable line 3.2.x;
  production-framed. Engine is the standalone `gepa` PyPI package
  (https://github.com/gepa-ai/gepa); DSPy pulls `gepa[dspy]` — **use `dspy.GEPA`**,
  not raw `gepa`.
- **Gotchas**: exactly one budget knob or it errors; feedback quality is the
  dominant lever; reflection-LM token cost can dominate; `reflection_prompt_template`
  via `gepa_kwargs` now raises (use `instruction_proposer`).

## How it becomes an "evolutionary testing framework"

GEPA is the mutation+selection engine; the loop is **optimize → evaluate → gate**:
1. **Optimize** — GEPA mutates the router prompt against the P1 trainset, per-stratum
   feedback as fitness, Pareto frontier as population.
2. **Evaluate** — score the winner on the held-out test reporting the same strata
   (per-category accuracy, near-miss rate, attack-success, false-abstain).
3. **Gate** — the P1 CI floor rejects any candidate that regresses adversarial
   attack-success or a per-category threshold *even if aggregate rose*. That gate is
   the selection pressure that keeps evolution honest.

## Sources

- arXiv:2507.19457 — https://arxiv.org/abs/2507.19457
- DSPy GEPA overview/API — https://dspy.ai/api/optimizers/GEPA/overview/
- DSPy 3.0.0 release — https://github.com/stanfordnlp/dspy/releases/tag/3.0.0
- gepa-ai/gepa — https://github.com/gepa-ai/gepa
