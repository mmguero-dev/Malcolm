---
title: "Review: Iteration 1 — Foundation and State"
type: note
permalink: prop-langgraph-0513/planning/m1-graph-substrate/review-iteration-1-foundation-and-state
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 1 — Foundation and State

**Milestone:** M1 — graph-substrate
**Reviewed:** 2026-05-20
**Round:** 2
**Verdict:** pass
**Supersedes:** [review-iteration-1-foundation-and-state-r1.md](review-iteration-1-foundation-and-state-r1.md) (round 1, 2026-05-20)

## Summary

Round-2 revisions land cleanly. All ten round-1 fix items are present in the iteration file, doc references are uniformly SHA-anchored, the sizing-rationale is now expressed correctly in frontmatter as a block scalar, the effort estimate is internally consistent, and the M1-I1-03 categorization miscount is corrected. Spot-checks of three high-impact anchored references (proposal SHA, research-notes file presence, 22 model cards on disk) all resolve. The iteration is ready to execute.

## Goal Coverage

Unchanged from round 1 — already verdict PASS. The four deliverables in the iteration goal (deps in API image; ADR-007 landed; 22 cards carry `langchain_provider:`; `agent/state.py` with reducers and green tests) map to issues M1-I1-01, M1-I1-02, M1-I1-03, and M1-I1-04 through M1-I1-07 respectively. 100% rule holds, no gap, no overlap.

## Issue Quality

Round-2 sharpened three of the issue descriptions per the round-1 recommendations:

- **M1-I1-01** — gained an explicit `pip install --dry-run -r requirements.txt` acceptance gate inside the API container baseline image, with the Pydantic `>=2.7.2,<3.0.0` transitive-pin conflict named as the specific risk to detect. This addresses round-1 recommendation #8 and risk #1 cleanly. PASS.
- **M1-I1-02** — now names rcooley as reviewer-of-record (sole maintainer on `langchain-poc`) and embeds a 5-item self-review checklist: (a) override framing as deliberate not quiet reversal, (b) ≥3 partial-invalidation data points with citations, (c) named R-override defensive-routing mitigation, (d) cites P7.1 audit re-bench gate as acceptance threshold, (e) explicit supersession of `malcolm-ai-integration.md:L510`. This addresses round-1 recommendation #6 and risk #3 directly. PASS.
- **M1-I1-03** — now disambiguates explicitly: every card declares `langchain_provider:` *explicitly*, the loader does NOT infer from `provider:`, and the loader rejects (raises at load time, not silently) cards omitting the field. A structural test is named to walk every `.yml` and assert presence + value validity. The Notes section enumerates the 20 Ollama-hosted card names + 2 Anthropic explicitly (correcting the round-1 cosmetic 18+2+2 miscount). This addresses round-1 recommendations #4 and #7 and a portion of missing-issue item #2. PASS.

M1-I1-04 through M1-I1-07 are unchanged from round 1; their quality was already adequate. M1-I1-04 Notes additionally clarifies the coexistence-period import-path collision avoidance ("new symbols live in `agent.state`, old in `agent.models`") which addresses round-1 risk #6. PASS across the board.

## Dependency Analysis

Edge table from round 1 still holds; round-2 added one cross-iteration edge:

- **M1-I1-04** now lists `M1-I2-01` in its Blocks field (previously only `M1-I1-05, M1-I1-06, M1-I2-04`). This is the forward-edge hygiene fix flagged in the I2 reviewer's bidirectional-edge audit — when M1-I2-01 references `AgentState`, the upstream definition must declare it as a blocker for graph integrity.

All intra-iteration edges remain acyclic (verified again): 01 → {02, 04}; 04 → {05, 06}; 05 → 06; 06 → 07. Cross-iteration: 01 → {02-01, 02-04, 02-05}; 04 → {02-01, 02-04}. No cycles, no missing intra-iteration edges. **PASS.**

## Effort Assessment

Round-1's principal concern — header `~1.5d` ≠ sizing-rationale `~22-25h` — is resolved. The header now reads `~22-25h (≈3 calendar days at solo pace; revised in round-2 review to reconcile with per-issue sum)`. The sizing-rationale block (now in frontmatter) carries the same number. Issue-sum math (6S × ~2-3h + 1M × ~6h ≈ 18-24h) lands inside the declared 22-25h window. **PASS.**

Per-issue ratings (unchanged from round 1) all remain reasonable. M1-I1-07 remains the most likely to slip given the StateGraph integration test among the otherwise pure-function unit tests; flag for awareness, not action.

## Ordering

Unchanged. Recommended solo-developer order remains: 01 → 03 (parallel cognitive context) → 04 → 05 → 06 → 07 → 02. The iteration file does not prescribe an order, which is correct — the DAG implies it.

## Risks

Round-1 risks 1, 3, 4, and 6 are now actively mitigated in the iteration text (dry-run gate, reviewer-of-record + self-review checklist, explicit-declaration + loader-rejection + structural test, distinct import path). Residual risks unchanged:

1. **`langchain-mcp-adapters` 0.2.x API churn** — still pre-1.0; the proposal narrows to `>=0.2.2,<0.3` but any minor bump in M2/M3 remains a planned-rebuild event. Out of iteration scope; flag for M2/M3 awareness.
2. **`_investigation_reducer` deep-merge semantics (M1-I1-06)** — semantics are partially defined ("deep-merge for dicts, list-append for lists, last-write-wins for scalars only when explicit"); still warrants explicit doc-string narrative in the implementation. Recommend embedding the precedence rule in the function docstring; not blocking.

No new risks introduced by round-2 changes.

## Missing Issues

Round-1 noted three potential gaps; all are now folded into existing issues:

- Smoke verification of rebuilt API container → folded into M1-I1-01 acceptance (dry-run + container rebuild + import verification).
- Loader regression test for M1-I1-03 → M1-I1-03 description now explicitly names "a unit/structural test (in M1-I1-07 or a sibling) that walks `api/project/ai/config/models/*.yml` and asserts every file has `langchain_provider:` present and one of the four allowed values".
- ADR-007 review/sign-off → M1-I1-02 names rcooley as reviewer-of-record and lists the 5-item checklist.

**No missing issues.**

## OQ Bidirectional Linkage Check

Issues with OQ references:

- **M1-I1-01** → references `[[OQ-002-langchain-openai-inclusion]]`.

OQ-002 file frontmatter (line 11): `blocks-issues: [M1-I1-01]`. **Bidirectional linkage PASS.** OQ-002 status `resolved`, resolution Option A, reflected in M1-I1-01's dep list.

Additionally verified: the `open-questions/index.md` is now regenerated (`last-regenerated: 2026-05-20`) and lists OQ-001 and OQ-002 in the Resolved table correctly, plus OQ-003 in Active blocking M1-I2-05. Round-1 flagged the stale index; round-2 cleared it. **PASS.**

## Label Compliance

All seven distinct labels used by Iteration 1 issues (`langgraph`, `configuration`, `infrastructure`, `documentation`, `model-routing`, `audit`, `testing`) are present in `labels.md`. **PASS.**

## Issue ID Integrity

IDs M1-I1-01 through M1-I1-07. Format conforms to `M<X>-I<N>-<seq>`. Sequence contiguous, no duplicates. Cross-iteration references (M1-I2-01, M1-I2-04, M1-I2-05) follow the same format. **PASS.**

## Sizing Assessment

- **Issue count:** 7 (target 6-10). **PASS.**
- **Granularity outliers:** Six S-rated issues nominally below the strict PMBOK 8h floor. Round-2 carries a plausible `sizing-rationale:` block scalar in frontmatter (lines 7-16) explaining that each S issue is a coherent atomic work package that would lose reviewability if merged. Plausible under SOP § 3 escape hatch. **PASS-with-rationale (acceptable).**
- **Vertical slicing:** The sizing-rationale block now explicitly addresses this: "Vertical slice: outcome is a working state schema with tests, foundation deps in place, and ADR-007 landed — not a horizontal 'schema layer'". This converts round-1's "borderline pass" into a clean PASS by making the vertical-slice argument explicit in the rationale. **PASS.**
- **Noun test:** Issues lead with verbs ("Add", "Author", "Extend", "Define", "Define", "Implement", "Unit tests for"). Outcome nouns follow the verbs; acceptable in practice. Low-severity style observation only; not blocking. **PASS (style).**
- **`sizing-rationale:` entries present:** Yes — in frontmatter as a YAML block scalar (lines 7-16), per SOP § 3 format. Disposition: **plausible**. The body-section `## Sizing rationale` from round 1 was removed (verified absent). **PASS.**

## Documentation References (v1.1+)

- **Iteration-level preamble present:** Yes. New `## Documentation references consulted during planning` section (lines 30-39) sits between Prerequisites and Proposal anchors, listing 8 SHA-anchored references covering the upstream proposal, research notes R2, supersession patches, the `_export_investigation` body, the March-2026 rejection citation, the model-card catalog, compose-override patterns, and the SOP sizing-heuristics. **PASS.**
- **Reference inventory:** 8 preamble references + 2 top-level Proposal anchors + per-issue references in M1-I1-01 Notes, M1-I1-02 Notes, M1-I1-03 Notes, M1-I1-04 Notes, M1-I1-05 Notes, M1-I1-06 Notes. **All references are SHA-anchored.** The two round-1 unanchored references are now anchored:
  - M1-I1-01 Notes: `research-notes/02-synthesis-and-boundary.md` is anchored at `github.inl.gov:SMART/malcolm@5284be80:...` ✓
  - M1-I1-02 Description: `malcolm-ai-integration.md:L510` is anchored at `github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/malcolm-ai-integration.md:L510` ✓ (Notes block also carries the anchored form)
- **High-impact spot-check results (round 2):**
  - `5284be80` SHA verified as `git log` HEAD-1: "stabilized langgraph migration proposal" — exists. ✓
  - `docs/ai-integration/proposals/prop-langgraph-0513/research-notes/02-synthesis-and-boundary.md` confirmed at `5284be80` via `git ls-tree` (blob `1e2670918d8a77`). ✓
  - `docs/ai-integration/malcolm-ai-integration.md` at `5284be80` contains the "LangChain/LangGraph rejected" bullet near line 510 (confirmed via `git show` extract: "**LangChain/LangGraph rejected.** Tested live — phi4 doesn't support Ollama's native tool-calling API…"). ✓
  - 22 model-card `.yml` files re-confirmed in `api/project/ai/config/models/` at HEAD — matches M1-I1-03's revised "20 Ollama + 2 Anthropic" categorization. ✓
- **Unanchored references requiring revision:** None.
- **Missing standard references:** None. Round-1's "soft warn — no iteration-level preamble" trigger is fully resolved.

## Recommendations

All round-1 recommendations 1-9 are landed. Recommendation 10 (milestone-reviewer revisit of vertical-slicing borderline) was a referral to the M-level reviewer; the round-2 sizing-rationale text now addresses it directly by naming the vertical slice explicitly, so the M-level reviewer should find no concern there.

Two minor non-blocking suggestions for the implementer, captured for awareness:

1. **M1-I1-06 implementation note:** When writing `_investigation_reducer`, embed the precedence rule ("deep-merge for dicts, list-append for lists, last-write-wins for scalars only when explicit") into the function docstring verbatim. The unit tests in M1-I1-07 already exercise these semantics, but a future maintainer reading the reducer in isolation will benefit from the inline statement.
2. **M1-I1-07 watch item:** The StateGraph two-pass test (test case e) is the only non-pure-function test in the file; if it pulls in heavier LangGraph internals than expected (e.g., requires a real checkpointer factory), consider whether it belongs in M1-I2's integration tests instead. Decide at implementation time; no action required at planning time.

**Final verdict: pass.** All round-1 concerns are addressed, no new hard signals fire (no OQ mismatch, no ID collision, no circular deps, no critical goal-coverage gap, no horizontal slicing). Iteration is ready to execute.
