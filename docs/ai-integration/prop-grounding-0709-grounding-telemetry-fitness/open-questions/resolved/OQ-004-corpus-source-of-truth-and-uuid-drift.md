---
id: OQ-004
title: Corpus source-of-truth (in-repo catalog vs llm-doc #964) and UUID-drift reconciliation
status: resolved
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: rcooley
decider: rcooley
blocks-issues: [M1-I1-01, M1-I1-03, M2-I1-01]
blocks-milestones: [M1, M2]
tags: [grounding, corpus-contract, integration, open-question]
resolved-date: 2026-07-13
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-004: Corpus source-of-truth + UUID-drift

## Context

Two renderings of the same dashboard-UUID keyspace exist: the in-repo UUID-keyed
`config/dashboards/*.yml` catalog, and Seth's cross-fork `dashboards-reference.md`
(`llm-doc` branch, cisagov/Malcolm#964). M1 ingest (P1.1) and M2's corpus-fitness eval
(P3) both need a stable source. If the two drift on UUIDs/anchors, grounding + qrels
break silently. This is the one cross-fork dependency in the initiative.

## Options Considered

- **Option A: in-repo catalog now, switch to `dashboards-reference.md` (#964) when it
  hardens** — original leaning. Unblocks M1/M2 immediately; adds a drift-reconciliation
  step (a check that in-repo UUIDs ⊆ #964 UUIDs) when the switch happens.
- **Option B: block on #964** — cleanest single source but couples the whole
  initiative to Seth's cross-fork timeline.
- **Option C: dual-source with a reconciliation manifest** — most robust, most build
  machinery.
- **Option D — Vendor** (raised and chosen at Phase 7, not in the original option set):
  **vendor Seth's `llm-doc` LLM-readable corpus INTO this repo now**, pinned to a
  specific upstream commit, with a documented **refresh + UUID-reconciliation
  procedure** against cisagov/Malcolm#964. The vendored corpus is the **content**
  source-of-truth; `config/dashboards/*.yml` remains the **UUID keyspace**. Converts
  the cross-fork dependency from a **blocker** into a **refresh concern**.

## Investigation Log

- 2026-07-09 (proposal author): raised; leaning in-repo now, #964 later.
- 2026-07-09 (HIP Phase 3, rcooley): seeded OQ-004, `open`, blocking **M1 + M2**
  (ingest + corpus-fitness both consume the source). Genuine cross-fork decision.
- 2026-07-13 (HIP Phase 7, rcooley): **resolved — new "Option D — Vendor"**, chosen
  over the three originally listed. Vendor the `llm-doc` corpus into this repo now,
  pinned to an upstream commit, with a refresh + UUID-reconciliation procedure against
  cisagov/Malcolm#964. Split the source-of-truth by *concern*: vendored corpus = content
  (Tier-1/Tier-2 text + corpus-fitness gold set); `config/dashboards/*.yml` = UUID
  keyspace (area taxonomy per OQ-003, plus a UUID cross-check against the vendored
  corpus). **Key effect: the cross-fork dependency stops being a blocker and becomes a
  refresh concern — M1/M2 no longer wait on Seth's branch timeline.** A new issue
  **M1-I1-07** is created to carry the vendor mechanism + reconciliation check. Status →
  `resolved`; file moved to `open-questions/resolved/`; M1-I1-01, M1-I1-03, M2-I1-01
  unblocked.

## Resolution

**Decision:** **Option D — Vendor** (a new option, recorded above; chosen over Options
A/B/C). **Vendor Seth's `llm-doc` LLM-readable corpus into this repo now**, pinned to a
specific upstream commit, together with a documented **refresh + UUID-reconciliation
procedure** against cisagov/Malcolm#964.

Source-of-truth is split by **concern**, not by phase:
- The **vendored corpus is the content source-of-truth** — it supplies the Tier-1 /
  Tier-2 text *and* the corpus-fitness gold set.
- **`config/dashboards/*.yml` remains the UUID keyspace** — it supplies the
  capability-area taxonomy (per OQ-003) and serves as the **UUID cross-check** against
  the vendored corpus (the reconciliation assertion: the two agree on the dashboard-UUID
  set; drift fails the check loudly rather than silently corrupting grounding + qrels).

**Rationale:** the three original options all treated the cross-fork branch as a
*timeline* dependency — either wait for it (B), plan a switch to it (A), or maintain a
manifest bridging both (C). Vendoring changes the shape of the dependency entirely:
the corpus content is in-tree, at a known commit, reviewable and diffable, so **M1 and
M2 no longer wait on Seth's branch timeline**. What remains is a bounded, scheduled
*refresh* task (re-pin to a newer upstream commit and re-run reconciliation), not a
blocker on the critical path. It also gives the eval a stable, versioned corpus — a
prerequisite for reproducible corpus-fitness numbers, which a moving cross-fork branch
could not provide. The cost is a vendoring mechanism plus a reconciliation check, which
is strictly less machinery than Option C's dual-source manifest.

**Decided by:** rcooley (2026-07-13, Phase 7).

**Date:** 2026-07-13.

**Impact on issues:**
- **M1-I1-01** (corpus-ingest contract & #964 drift-reconciliation plan) — **unblocked**
  and **materially re-scoped**: it becomes **vendor + pin + refresh** rather than a
  cross-fork *contract negotiation*. The "contract" is now with an in-tree, pinned
  artifact; the deliverable is the ingest contract against the vendored markdown plus
  the documented refresh procedure.
- **M1-I1-03** (Tier-0 generator + generated `tier0.index.yml`) — **unblocked**; its
  **parse target is the vendored markdown** (with grouping still from the
  `config/dashboards/*.yml` split, per OQ-003).
- **M2-I1-01** (corpus-fitness gold set — grounding queries → gold UUIDs) —
  **unblocked**; the **gold set derives from the vendored corpus**, cross-checked
  against the `config/dashboards/*.yml` catalog for UUID agreement.
- **M1-I1-07** (**new issue**) — covers the **vendor mechanism** (where the corpus
  lands in-tree, the upstream commit pin, and the refresh procedure) **and the
  UUID-reconciliation check** (vendored-corpus UUIDs vs. `config/dashboards/*.yml`
  UUIDs). To be added to `M1-ground/iteration-1-grounding-corpus-and-tier0.md`.
- **Cross-cutting:** the initiative's one cross-fork dependency (cisagov/Malcolm#964) is
  **downgraded from a blocking dependency to a refresh concern**; risk registers and the
  milestone dependency notes that describe it as blocking should be updated accordingly.

## Notes / Anchored references

- Proposal P1.1 corpus contract + cross-cutting `llm-doc` row: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
- In-repo UUID-keyed catalog: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L27`
- Tracking (refresh source, no longer a blocker): cisagov/Malcolm#964 (`llm-doc` branch)
- Related: OQ-003 (`config/dashboards/*.yml` split = Tier-0 area taxonomy, on the UUID-keyspace side of this split)
