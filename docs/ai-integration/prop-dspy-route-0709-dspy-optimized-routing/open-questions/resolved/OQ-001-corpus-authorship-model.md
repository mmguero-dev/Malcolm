---
id: OQ-001
title: What is the corpus authorship model — internal, analyst-sourced, or mixed?
status: resolved
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: null
decider: rcooley
blocks-issues: [M1-I1-02, M1-I1-03]
blocks-milestones: [M1]
tags: [eval-harness, research, corpus, open-question]
resolved-date: 2026-07-09
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-001: What is the corpus authorship model — internal, analyst-sourced, or mixed?

## Context

The linchpin deliverable of M1 (P1.1 / T1) is a versioned labeled corpus of **≥200 examples, stratified by category × surface**, each carrying `expected_tool` **and** `expected_params`, plus a dedicated adversarial-`unknown` stratum, split 40/40/20 (proposal `prop-dspy-route-0709/P1.1`). Who authors and labels those examples — and how ground-truth params are adjudicated on ambiguous cases — is unresolved and directly shapes M1's first iteration. The proposal's leaning is **internal seed + analyst review**.

This question ties the roadmap A3 open question on corpus authorship, and the corpus cost/quality risk row explicitly flags measuring inter-rater agreement on ambiguous cases.

## Options Considered

- **Option A: Internal-authored.** Planners/engineers hand-author all ≥200 examples from the ADR-007 shortcut catalogue and known surfaces.
  - Pros: fastest to produce; full control over stratification; no external dependency to schedule.
  - Cons: risks encoding the authors' own routing assumptions (the same blind spot that produced the ADR-007 10/14→3/14 swing); weaker external validity.
- **Option B: Analyst-sourced.** Real analyst queries (scrubbed) form the corpus; labels assigned by SMEs.
  - Pros: highest external validity; captures real phrasing/injection patterns.
  - Cons: sourcing + scrubbing cost; PII/scrubbing review; slower; harder to guarantee stratum balance.
- **Option C: Mixed (internal seed + analyst review)** — proposal's leaning. Internal authors seed a stratified skeleton; analysts review/augment and adjudicate ambiguous labels; inter-rater agreement measured.
  - Pros: balances speed with external validity; the inter-rater-agreement measurement gives a quality signal; degrades gracefully if analyst time is scarce (ship the seed, backfill review).
  - Cons: two-phase process to coordinate; needs a labeling-guideline doc to keep raters consistent.

## Investigation Log

- 2026-07-09 (proposal author): raised in the proposal's Open Questions; leaning **internal seed + analyst review** (Option C). Tied to roadmap A3's corpus-authorship open question.
- 2026-07-09 (hierarchical-initiative-planning Phase 3, rcooley): seeded as OQ-001; marked `open`, blocking **M1** because the corpus (P1.1/T1) is M1's first and load-bearing deliverable — every downstream score (CI floor, MIPROv2/GEPA fitness) is measured against it.
- 2026-07-09 (hierarchical-initiative-planning Phase 4, rcooley): bidirectional link established — `blocks-issues` set to `M1-I1-02` (stratification taxonomy + labeling guideline) and `M1-I1-03` (core stratified corpus) in `M1-measure/iteration-1-eval-corpus-and-scoring.md`; both issues list OQ-001 in their Open Questions field.

## Resolution

**Decision:** Option C — **Mixed: internal seed + analyst review.**
**Rationale:** Balances speed with external validity and degrades gracefully if
analyst time is scarce (ship the seed, backfill review); the inter-rater-agreement
measurement on ambiguous cases gives a corpus-quality signal, and internal seeding
keeps full control of the category×surface stratification.
**Decided by:** rcooley (2026-07-09, hierarchical-initiative-planning Phase 7).
**Impact on issues:** unblocks **M1-I1-02** (stratification taxonomy + labeling
guideline) and **M1-I1-03** (core stratified corpus). M1-I1-02 must produce a
**labeling-guideline doc** to keep internal + analyst raters consistent, and
M1-I1-03 (or a follow-on) must schedule the analyst-review pass + record
inter-rater agreement on ambiguous labels. Ties roadmap A3's parallel
corpus-authorship OQ (keep the resolutions consistent).

## Deferral

Not applicable (status `open`).

## Notes / Anchored references

- Proposal Open Questions (form-at-time-of-reference): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L518-L524`
- Proposal P1.1 versioned labeled corpus (T1): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L184-L192`
- Proposal risk row — corpus authorship cost/quality (inter-rater agreement): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L504`
- Roadmap A3 (customer-facing model-fitness matrix; owns the parallel corpus-authorship OQ): `github.inl.gov:SMART/malcolm@0f50ef8d:docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md:L56-L61`
