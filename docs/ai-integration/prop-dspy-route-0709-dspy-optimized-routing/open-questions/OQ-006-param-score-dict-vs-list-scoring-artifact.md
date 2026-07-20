---
id: OQ-006
title: Is param_score 0.7545 depressed by a dict-vs-list scoring artifact rather than model weakness?
status: open
raised-by: doc-reconciliation-2026-07-20
raised-date: 2026-07-20
raised-during: sibling-tree reconciliation after the prop-langgraph-0513 async-dispatch fix
inherited-from: null
owner: null
decider: rcooley
blocks-issues: []
blocks-milestones: []
tags: [eval, scoring, routing, supersession-candidate, open-question]
resolved-date: null
resolution-decided-by: null
superseded-by: null
supersedes: null
---

# OQ-006: Is `param_score` 0.7545 a scoring artifact rather than model weakness?

> **⚠️ RECORD-ONLY. Nothing has been changed.** The scorer, the corpus, and every threshold are
> **untouched**. This file exists so the operator can decide; it does not presume the outcome.
> It is raised as a **supersession candidate** because acting on it would change a metric that is
> explicitly frozen.

## Why this matters

The M1-I2 live calibration produced `route_score` **0.90** vs `param_score` **0.7545**, and the
initiative recorded the gap as a substantive finding:

> "**Signal for M2/M3:** `param_score` (0.75) trails `route_score` (0.90) markedly — the model picks
> the right *tool* far more reliably than it fills the right *params*. **Param content is where the
> optimization headroom is.**" — `milestone-index.md`

**That sentence is the stated motivation for M2.** If the gap is partly an artifact, M2's premise is
partly built on a measurement error, and the size of the real headroom is unknown.

## The mechanism (all anchors opened and verified 2026-07-20)

1. **The scorer hard-zeroes a dict/non-dict mismatch.**
   `api/project/ai/tests/eval/scorer.py:177-180`, in `_score_value`:

   ```python
   if isinstance(expected, dict):
       if not expected:
           return 1.0  # empty expected dict = no constraint (vacuous)
       if not isinstance(actual, dict):
           return 0.0
   ```

   A non-dict `actual` against a dict `expected` scores **0.0** — no partial credit, regardless of
   whether the *content* is right.

2. **The corpus encodes `filters` as a dict — in every single case.**
   Counted programmatically over `api/project/ai/tests/eval/corpus/core.jsonl`: **149 records total,
   95 carry `expected_params.filters`, and all 95 are dicts** (0 lists, 0 other shapes).

3. **The model's routine live shape is a LIST, and production treats that as CORRECT.**
   `api/project/ai/field_mappings.py:106-146` (`normalize_filters`) documents shapes **observed
   live on rlyeh 2026-07-20**, explicitly "none hypothetical", including
   `[{"field": "source.ip", "value": "10.0.0.1"}]` and `["source.ip:10.0.0.1"]`. Production
   **normalizes these into the dict shape and proceeds** — the list form is a fully valid answer.

4. **The eval never applies that normalization.** `normalize_filters` has exactly three call sites
   (`field_mappings.py:198`, `:218`, `config/dashboards/catalog.py:111`) — all **downstream** of
   routing. It is **not referenced anywhere under `api/project/ai/tests/eval/`** (verified by grep).
   The runner scores the `ToolSelection` recovered from the graph stash
   (`tests/eval/runner.py:248-253, 286-340`), which is the **raw, pre-normalization** LLM output.

**Net:** whenever the model emits the list form of `filters` — a shape production accepts as
correct — the scorer awards **0.0** for that field. `param_score` is therefore a **lower bound**
on param-filling ability by an unmeasured margin.

## What is NOT established

- **The size of the effect is unmeasured.** Nobody has counted how many of the 615 calibration
  invocations emitted the list form. It could be small. The claim here is directional, not
  quantitative — *this depresses `param_score`*, not *this explains the whole 0.15 gap*.
- **It does not follow that the model is good at params.** Even fully corrected, `param_score`
  might still trail `route_score`. M2's premise may well survive intact.
- `route_score` is **not** affected — it grades the tool name, not params.

## Why this cannot simply be fixed

`param_score` is **frozen by contract**. `scorer.py:207`:

> "PUBLIC — frozen for M2/M3 route_metric; do not change without a supersession patch."

So any change is a **supersession decision, not a bug fix**, and it is not free:

- Changing the scorer (or normalizing in the eval path, or re-encoding the corpus) **changes the
  metric's meaning**, which **forces a recalibration of FLOOR 0.73** — the `param_score` floor.
  A corrected scorer would score higher, and a floor calibrated against the old metric would become
  simultaneously stale and too lenient.
- M1-I2 established that **floor deltas between calibrations are noisy** (param sigma moved ~11×
  across two calibrations of identical code), so a recalibration is not a cheap re-run.
- The committed baseline artifact would need reissuing; the historical 0.7545 stops being
  comparable to anything measured after.

## Options (not decided)

| # | Option | Effect |
|---|---|---|
| A | **Do nothing; keep the metric frozen** | 0.7545 stands as a documented lower bound. M2 proceeds on a possibly-inflated headroom estimate. Zero cost. |
| B | **Measure first, decide later** | Count list-shaped `filters` across a calibration run and quantify the artifact **without changing anything**. Cheap, non-destructive, and converts this OQ from directional to quantitative. **Strictly dominates A as a next action.** |
| C | **Normalize in the eval path** (apply `normalize_filters` to `actual` before scoring) | Scorer untouched; aligns eval with production semantics. Still a metric change → **forces FLOOR 0.73 recalibration**. |
| D | **Supersede the scorer** (accept equivalent shapes in `_score_value`) | Most invasive; breaks the freeze contract; forces recalibration and a supersession patch. |
| E | **Re-encode the corpus** | Rejected on sight — the corpus is ground truth and the dict form is the correct canonical shape. |

**Recommendation for the operator's consideration: Option B first.** It is the only option that
costs nothing, forecloses nothing, and replaces a hypothesis with a number.

## Impact if left open

**Low and bounded.** No gate is wrong today: FLOOR 0.73 was calibrated against this exact metric,
so the gate remains internally consistent and will not misfire. The only live risk is **M2 being
scoped against an overstated param-headroom figure**.
