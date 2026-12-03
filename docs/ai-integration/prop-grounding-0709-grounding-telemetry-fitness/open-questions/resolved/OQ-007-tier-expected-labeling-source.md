---
id: OQ-007
title: Corpus-fitness tier_expected labeling source (eval-corpus join vs runtime heuristic)
status: resolved
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: rcooley
decider: rcooley
blocks-issues: [M2-I1-05, M3-I1-01]
blocks-milestones: [M2, M3]
tags: [eval, telemetry, open-question]
resolved-date: 2026-07-13
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-007: tier_expected labeling source

## Context

The corpus-fitness signal records `tier_hit`, `tier_expected`, `tier_correct`. Where
does the **`tier_expected`** ground truth come from — a label carried in the eval
corpus (join), or a runtime heuristic (e.g., "concise-answer queries should hit Tier
1")? This spans M2 (the offline eval, P3) and M3 (the runtime telemetry signal, P5),
so the two must agree on the definition.

## Options Considered

- **Option A: eval-corpus join** (leaning) — each corpus-fitness query carries a
  labeled `tier_expected`; deterministic and auditable; M3 telemetry mirrors the same
  label for the offline↔runtime comparison.
- **Option B: runtime heuristic** — infer expected tier from query shape at runtime;
  no labeling burden but noisier and harder to validate.
- **Option C: hybrid** — corpus labels for the eval, heuristic fallback at runtime for
  unlabeled live queries.

## Investigation Log

- 2026-07-09 (proposal author): raised (corpus-fitness `tier_expected` source).
- 2026-07-09 (HIP Phase 3, rcooley): seeded OQ-007, `open`, blocking **M2 + M3**
  (the eval and the telemetry signal must share the definition).
- 2026-07-13 (HIP Phase 7, rcooley): **resolved — Option A, the eval-corpus join.** Each
  corpus-fitness query carries a labeled **`tier_expected`**; **M3's runtime telemetry
  mirrors the same label definition** so the offline↔runtime comparison is apples-to-apples.
  Deterministic and auditable; **no runtime heuristic**. Status → `resolved`; file moved to
  `open-questions/resolved/`; M2-I1-05 and M3-I1-01 unblocked.

## Resolution

**Decision:** **Option A — eval-corpus join.** Each corpus-fitness query in the eval set
**carries a labeled `tier_expected`**, and **M3's runtime telemetry mirrors the same label
definition** so that offline eval and runtime telemetry are directly comparable
(apples-to-apples). **No runtime heuristic** is introduced — Option B is rejected outright
and Option C's heuristic fallback is *not* adopted.

**Rationale:** `tier_expected` is *ground truth*, and ground truth inferred by a heuristic
is not ground truth — it is a second model whose errors would be silently folded into
`tier_correct`, making the metric unfalsifiable. A label carried in the corpus is
**deterministic and auditable**: it can be reviewed, diffed, and disagreed with explicitly.
The decisive constraint is the closed loop: M2's offline eval and M3's runtime signal must
**share one definition** of "expected tier", otherwise the offline↔runtime comparison —
which is the entire point of emitting the signal at runtime — compares two different
quantities. A hybrid (Option C) would reintroduce exactly that split: labeled semantics
offline, heuristic semantics online. Under OQ-004, the labeled gold set derives from the
vendored corpus, which makes the labels versioned and reproducible alongside the content
they describe.

**Decided by:** rcooley (2026-07-13, Phase 7).

**Date:** 2026-07-13.

**Impact on issues:**
- **M2-I1-05** (tier-attribution signal into the telemetry schema) — **unblocked**.
  `tier_expected` is read from the **eval-corpus label** (the join), not inferred;
  `tier_correct` = (`tier_hit` == `tier_expected`).
- **M3-I1-01** (telemetry fact-table index template) — **unblocked**. The template's
  `tier_expected` field **mirrors the eval-corpus label definition** exactly (same field
  semantics, same allowed values) so offline and runtime rows are comparable; the field is
  **nullable/absent for unlabeled live queries** rather than heuristically populated.
- **M2-I1-01** (corpus-fitness gold set) — **needs updating**: the gold set schema must
  carry a **`tier_expected`** label per query, alongside the gold UUIDs.
- **M2-I1-03** (judge-free UUID qrels scorer) — **clarified**: `tier_correct` is scored off
  the joined label, keeping the scorer judge-free and deterministic.

## Notes / Anchored references

- Proposal P3.3 (tier-attribution → telemetry) + P5.1 fields: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
- Roadmap closed-loop framing: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md`
- Related: OQ-004 (the labeled gold set derives from the vendored corpus)
