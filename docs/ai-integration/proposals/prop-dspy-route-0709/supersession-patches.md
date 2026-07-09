# Supersession Patches — prop-dspy-route-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 7
**Date**: 2026-07-09

One supersession candidate surfaced in Phase 2/4 (prior-art F-PA2 / synthesis
boundary). Listed with land path per the SOP's four options.

---

## Patch 1: roadmap post-cutover exec-summary §A3 (eval harness)

**Affected file**: `docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md`
**Section**: `## Initiative A — … ### A3 — Eval harness and model-fitness matrix` (lines 56–65)
**Action**: add a scope-clarification marker distinguishing the *eval-harness
mechanics* (now owned by `prop-dspy-route-0709`) from the *model-fitness
recommendation matrix* (retained by A3).

**Exact text to add at the top of the A3 subsection**:

> **Scope note (2026-07-09)**: the **eval-harness mechanics** implied here — the
> versioned labeled corpus, the assertion-bearing CI-gated routing-accuracy gate,
> param-content scoring, and (new) a **DSPy prompt-optimizer** including the GEPA
> evolutionary track — are now owned by `prop-dspy-route-0709`
> (`docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md`). A3 here
> **retains the customer-facing model-fitness recommendation matrix** (the
> N-models × quant × hardware deliverable) and the corpus-fitness-into-A2 telemetry
> framing. `prop-dspy-route-0709/P1` produces the harness the matrix runs on.

**Land via**: **Same MR** as this proposal.
Rationale: the roadmap exec-summary is a DRAFT living in-tree on `langchain-poc`
with no in-flight branch and no concurrent editing session, so the cleanest land
path (SOP Phase 7 land-path option 1) applies — the reviewer sees the boundary in
one diff. Not filed as a Tracked OQ or pending-action-note because neither
precondition (in-flight sibling branch / concurrent session) holds.

**Status**: [x] **applied** 2026-07-09 — scope-note blockquote inserted at the top
of the A3 subsection (`2026-06-10-post-cutover-roadmap-exec-summary.md`), landing in
the same commit as the proposal.

---

## Note — no substrate supersession

`prop-langgraph-0513` (the substrate owner) is **not** superseded by this proposal:
this proposal extends and optimizes on top of the substrate and deletes/re-owns no
migration-created artifact (audit Cat 1/2 verdicts: complementary/clean). No patch
against `langgraph-migration-05-13-2026.md` is required.
