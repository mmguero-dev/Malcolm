---
title: Open Questions Index — prop-dspy-route-0709-dspy-optimized-routing
type: note
permalink: prop-dspy-route-0709/planning/open-questions/index
sop-version: 1.3
last-regenerated: 2026-07-09T20:00
---

# Open Questions Index

**Last regenerated:** 2026-07-20 (hand-amended to register **OQ-006**, raised post-execution during
the 2026-07-20 sibling-tree reconciliation; the 2026-07-09 Phase-7 content is otherwise unchanged —
OQ-001/003/005 resolved by rcooley; OQ-002 reclassified to intra-milestone)

This file is **auto-generated** from the individual `OQ-NNN-<slug>.md` files in this folder and its `resolved/` and `deferred/` subfolders. **Do not hand-edit.** Regenerate at the end of each planning session and before tracker export (Phase 8).

## Active

| ID | Title | Status | Owner | Blocks |
|----|-------|--------|-------|--------|
| [OQ-002](OQ-002-default-optimizer-miprov2-vs-gepa.md) | Default optimizer — MIPROv2 vs GEPA (resolves BY the P5 held-out bakeoff; reclassified 2026-07-09 to intra-milestone, no longer gates M3 start) | open | rcooley (decider) | M3-I2-05 (issue-only) |
| [OQ-006](OQ-006-param-score-dict-vs-list-scoring-artifact.md) | **Is `param_score` 0.7545 depressed by a dict-vs-list scoring artifact rather than model weakness?** Raised 2026-07-20. `scorer.py:177-180` returns `0.0` when `expected` is a dict and `actual` is not; all 95 `filters` records in `core.jsonl` are dicts, but the model's routine live shape is a **list** that production normalizes and accepts as correct — and the eval path never normalizes. **Supersession candidate:** `param_score` is frozen (`scorer.py:207`) and any change forces a FLOOR 0.73 recalibration. Puts M2's stated motivation partly in question. | open | rcooley (decider) | none (blocks nothing; **informs M2 scoping**) |

## Resolved

| ID | Title | Resolved | Resolution |
|----|-------|----------|------------|
| [OQ-001](resolved/OQ-001-corpus-authorship-model.md) | Corpus authorship model | 2026-07-09 | **Mixed** — internal seed + analyst review (Option C) |
| [OQ-003](resolved/OQ-003-telemetry-index-coupling.md) | Telemetry index coupling | 2026-07-09 | **Isolated now, alias to A2 later** (Option C) — dedicated `malcolm_ai_routing-*`, alias into A2's `malcolm_ai_telemetry-*` |
| [OQ-005](resolved/OQ-005-confidence-signal-source.md) | Confidence signal source | 2026-07-09 | **Hybrid** — logprobs where reliable, N-sample self-consistency fallback (Option C); triggers M2-I2 augmentation |

## Deferred

| ID | Title | Deferred | Rationale |
|----|-------|----------|-----------|
| [OQ-004](deferred/OQ-004-small-model-json-decode-constraints.md) | Small-model JSON reliability — need decode-time constraints (vLLM guided decoding / Ollama grammar)? | 2026-07-09 | Explicitly-optional spike, not a committed deliverable; re-raise if small-model JSON reliability blocks P5 |
