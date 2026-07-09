---
title: "Review: Iteration 2 — Safety and Workflow (round 1, superseded)"
type: note
permalink: prop-langgraph-0513/planning/m2-tools-safety-workflow/review-iteration-2-safety-and-workflow-r1
tags: [planning-review, iteration-review, milestone-2, superseded]
---

**Superseded by:** [review-iteration-2-safety-and-workflow.md](review-iteration-2-safety-and-workflow.md) (round 2, 2026-05-26 — iteration revised to address Round 1 soft-warn findings: preamble manifest path correction, M2-I2-02 conditional clause pruned, M2-I2-04 model-card schema cross-reference, M2-I2-07.c retry-storm assertion, M2-I2-08.d timestamp-handling note, M2-I2-03 race-condition note).

# Review: Iteration 2 — Safety and Workflow

**Milestone:** M2 — tools-safety-workflow
**Reviewed:** 2026-05-26
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

This iteration is a tight, well-scoped P4+P5 implementation plan: 8 issues, all M or S, each
mapping cleanly to a single M1-stubbed node body, Flask route, or test file. Goal coverage is
strong, OQ bidirectional linkage is clean across all three referenced OQs, ADR-007 binding is
explicitly traced in M2-I2-04, and the documentation-references preamble is thorough. The
only blocking-adjacent issues are minor: (a) one stale `config/tools/manifest.yml` path in
the preamble (line 44) that survived the OQ-004 cross-cutting path correction, (b) two S-rated
issues that sit below the strict 8h floor (with plausible `sizing-rationale:` in frontmatter),
and (c) one residual "if OQ-004 resolves to..." conditional clause in M2-I2-02's description
that the OQ-004 resolution itself flagged for pruning. None of these warrant `needs-revision`.

## Goal Coverage

The iteration goal is multi-clause, covering: (1) `safety_gate` three-branch implementation,
(2) destructive-tool detection setting `pending_confirmation` (the static `interrupt_before`
pauses inherited from M1-I2-04), (3) Flask `/mapi/ai/v1/confirm` resume route, (4) R-override
defensive routing via model-card `fallback_chain:`, (5) `workflow_executor.py` with allowlist
+ `{prev.field}` substitution, (6) `_export_investigation` as a projection, (7) end-to-end
test of all 5 shipped workflows.

Issue-to-goal mapping:

| Goal clause | Covering issue(s) |
|---|---|
| (1) Three `safety_gate` branches | M2-I2-01 |
| (2) Destructive tool detection + `pending_confirmation` | M2-I2-02 |
| (3) Flask `/confirm` resume route | M2-I2-03 |
| (4) R-override fallback chain | M2-I2-04 |
| (5) Workflow runtime executor | M2-I2-05 |
| (6) Investigation export as projection | M2-I2-06 |
| (7) 5-workflows E2E | M2-I2-08 |
| (cross-cutting) P4 test coverage (safety, HITL, fallback) | M2-I2-07 |

All seven clauses are covered. No critical gaps.

**Minor coverage observation:** Goal clause (2) mentions "the static `interrupt_before=
[\"tool_executor\"]` (from M1-I2-04) pauses the graph" — and M2-I2-02's description explicitly
disclaims modifying interrupt configuration. This boundary is well-drawn; no issue is missing
because the pause behavior was already wired in M1. Good clarity.

## Issue Quality

Overall issue descriptions are detailed, implementation-ready, and well-cited. Highlights:

- **M2-I2-01** spells out all three `RunnableLambda` branches by name with input/output
  contracts (state in, state-update out), the `RunnableConfig` passthrough shape, and the
  conditional-edge keying. A developer (with Claude assistance) could start typing.
- **M2-I2-04** correctly flags ADR-007 as content-binding and articulates all three failure
  modes (parse failure, empty `structured_response`, `with_structured_output` throw) plus the
  chain-exhaustion `core:fallback_exhausted` exit. Visibly traces back to ADR-007 in both
  Notes and Blocked-by — this satisfies the M1 review-milestone watch item.
- **M2-I2-05** is exceptionally well-spec'd: it names the exact stub-signature constraint
  ("one-line swap"), the LEGACY_FIELD_MAPPING design from the OQ-005 resolution, and the
  three unique field paths (`network.community_id`, `source.ip`, `rootId`) that need mapping.
- **M2-I2-07** itemizes five sub-assertions across three test files including the modification
  path that's easy to forget (approve=true + modifications).

**Issues with minor quality nits:**

- **M2-I2-02 description (line 76)** still contains the conditional clause "...add a new
  entry for `arkime:hunt_create` once [[OQ-004-arkime-hunt-create-tool-shape]] resolves (the
  OQ resolution may push the `arkime:hunt_create` entry to a follow-up issue if the tool
  doesn't exist on the Arkime MCP today)." The OQ-004 resolution itself explicitly flagged
  this for pruning in Phase 5 review: *"The earlier 'if OQ-004 resolves to tool does not
  exist' fork in M2-I2-02's Notes is no longer reachable and may be pruned during Phase 5
  iteration review."* This is the moment to prune.
- **M2-I2-03 description (line 86)** says "...lives in `api/project/ai/api/routes.py` (or
  wherever the existing `/mapi/ai/v1/*` routes are defined — confirm before placing)." The
  "confirm before placing" hedge is fine for planning, but a 30-second `grep` could resolve
  it now — minor.
- **M2-I2-04 description (line 96)** says the model-card schema extension lives under
  `api/project/ai/config/models/` but does not name the existing schema file. M1-I1-03's
  `langchain_provider:` addition is a clean precedent — the description could cross-reference
  M1-I1-03's specific file to remove ambiguity.

None of the above blocks implementation.

## Dependency Analysis

Dependency graph (intra-iteration only; cross-milestone deps to M1 are reasonable and
already listed):

```
M2-I2-01 (safety_gate branches) ──┐
                                   ├──> M2-I2-07 (P4 tests)
M2-I2-02 (destructive detect) ────┤
   └──> M2-I2-03 (Flask /confirm) ─┤
M2-I2-04 (R-override) ─────────────┘

M2-I2-05 (workflow_executor) ────┐
M2-I2-06 (investigation proj.) ──┴──> M2-I2-08 (5-workflow E2E)
                                       (also depends on M2-I2-07 — P4 passes first)
```

No circular dependencies. No missing back-edges (I checked each Blocks/Blocked-by pair for
symmetry).

**One asymmetry worth flagging:** M2-I2-08 lists M2-I2-07 in Blocked-by ("P4 must pass first
— `test_workflows.py` does not re-test P4 paths, but exercises them implicitly"). This is a
*test-ordering* dependency rather than a code-artifact dependency — the code dependencies
that actually matter for M2-I2-08 are M2-I2-05 and M2-I2-06. The "M2-I2-07 before M2-I2-08"
constraint is more of a "don't ship if P4 is red" gate. This is reasonable; just noting that
the dep is gating-semantics, not import-semantics.

**No missing dependencies.** M2-I1 prerequisites (audited-tool registry, pagination middleware)
are correctly captured in the Prerequisites section and individual `Blocked by` fields where
relevant (M2-I2-01 and M2-I2-05 both correctly cite M2-I1-05).

## Effort Assessment

| Issue | Estimate | Reasoning | Assessment |
|---|---|---|---|
| M2-I2-01 | M (4-8h) | Three RunnableLambdas + conditional-edge wiring + RunnableConfig plumbing | Plausible |
| M2-I2-02 | S (1-4h) | Manifest amendment + tool_selector hookup. Below 8h floor — `sizing-rationale:` covers | Plausible (per rationale) |
| M2-I2-03 | M (4-8h) | New Flask route + checkpointer load + `Command(resume=...)` invoke + audit write | Plausible |
| M2-I2-04 | M (4-8h) | Defensive-routing wrapping + model-card schema extension + validation | Possibly tight — see below |
| M2-I2-05 | M (4-8h) | `workflow_executor.py` + `LEGACY_FIELD_MAPPING` + resolver + allowlist enforcement | Plausible |
| M2-I2-06 | S (1-4h) | Straight port of `loop.py:151-202` to projection | Plausible (per rationale) |
| M2-I2-07 | M (4-8h) | Three test files including Flask test-client setup | Plausible — possibly tight |
| M2-I2-08 | M (4-8h) | One test file × 5 workflows × scripted ToolSelections | Plausible — possibly tight |

**Effort concerns:**

- **M2-I2-04** is the most heterogeneous M issue: it touches `agent/safety.py` (or sibling),
  the model-card YAML schema, the model-card loader's startup validation, AND has to interact
  cleanly with the conditional-edge structure from M2-I2-01. If the model-card loader changes
  ripple into the existing config-loading tests, this could push toward L. Not flagging as a
  hard split — just an effort-risk to watch.
- **M2-I2-07** bundles three test files into one M issue. The `sizing-rationale:` calls this
  out and justifies it (atomic P4 acceptance gate). Plausible, but if any of the three test
  files takes >2h due to Flask test-client fixture setup, the issue could spill. Acceptable.
- **M2-I2-08** runs 5 end-to-end workflows in one test file. The "scripted deterministic
  `ToolSelection`s" framing keeps the per-workflow cost low, but the M estimate has narrow
  slack. Could push to L if the workflow YAML loader integration is rougher than expected.

**Iteration-total estimate:** the frontmatter says ~30-50h, ~4-6 calendar days. Summing
midpoints: 6+2.5+6+6+6+2.5+6+6 = ~41h. Aligns with the stated range.

## Ordering

The dependency graph implies two roughly-parallel tracks:

**Track A (Safety + HITL — sequential):** M2-I2-01 → M2-I2-02 → M2-I2-03
**Track B (Routing):** M2-I2-04 (depends on M2-I2-01 only for `tool_selector` integration point)
**Track C (Workflow):** M2-I2-05 → M2-I2-06
**Convergence:** M2-I2-07 (after Tracks A+B) and M2-I2-08 (after Tracks A+B+C)

Tracks A, B, and C can proceed in parallel after M2-I2-01 lands. For a solo developer, the
natural order is roughly M2-I2-01 → M2-I2-04 → M2-I2-02 → M2-I2-03 → M2-I2-05 → M2-I2-06 →
M2-I2-07 → M2-I2-08, which the dependency declarations support.

**Parallelism opportunity:** for a 2-developer team, M2-I2-04 (R-override) and M2-I2-02
(destructive detection) are independent after M2-I2-01 — they touch the same module
(`agent/safety.py` or siblings) but distinct functions. Worth calling out as a parallelization
candidate if the team grows mid-iteration.

## Risks

Risks specific to this iteration (in addition to the proposal-level R-* risks already cited):

1. **OQ-005 soft dependency on M1-I1-05's final IR shape.** The `LEGACY_FIELD_MAPPING`
   right-hand-side paths (`extracted.network.community_id`, `extracted.source.ip`,
   `extracted.rootId`) assume M1-I1-05's `InvestigationDelta` shape exposes an `extracted`
   sub-structure mirroring the legacy flat-key layout. If M1-I1-05 lands with a different
   organization, M2-I2-05 has to amend the mapping. **The OQ-005 resolution explicitly notes
   this dependency and points to M2-I2-08's E2E tests as the safety net.** M2-I2-05's Notes
   captures it adequately ("right-hand-side IR paths finalize once M1-I1-05 lands the
   `InvestigationDelta` shape"). Risk is acknowledged and mitigated.

2. **Defensive-routing infinite-loop / retry-storm.** If a fallback model also returns empty
   `structured_response`, M2-I2-04's `RoutingAttempt` accumulator must not infinite-loop. The
   description implies chain exhaustion terminates correctly, but the test in M2-I2-07.c
   should also assert there's a hard upper bound on attempts (max-chain-length or
   per-attempt timeout). Suggest adding "assert chain walks ONCE through each fallback model
   (no double-retry against the same model)" to M2-I2-07.c.

3. **Flask `/mapi/ai/v1/confirm` race conditions.** M2-I2-03 correctly applies
   `refresh: "wait_for"` (from M1-I2-01) but does not address what happens if two operators
   submit conflicting decisions concurrently against the same thread_id. The proposal text
   doesn't require this either — but M2-I2-03's audit-on-deny guarantee is undermined if a
   second `approve=true` lands while the first `approve=false` is processing. Low likelihood,
   high diagnostic cost. Worth a one-line Notes addition.

4. **`MALCOLM_INVESTIGATIONS_DIR` byte-equivalence assertion (M2-I2-08.d).** "Byte-equivalent
   to the legacy `_export_investigation` output" is a strong contract. The legacy function
   uses `datetime.datetime.now().isoformat()` (loop.py:164) embedded in the markdown body,
   plus `datetime.datetime.now().strftime("%Y%m%d-%H%M%S")` in the filename (loop.py:156).
   The test must control time (mock `datetime.datetime.now`) or compare modulo the timestamp
   field. M2-I2-08's description doesn't call this out — the implementer will discover it,
   but flagging it now saves a test-debugging cycle.

5. **`safety_two_step` model-call counting in tests.** M2-I2-07.a says "use two distinct
   `RunnableLambda` mocks" to verify router and default are called separately. If the
   `RunnableConfig` passthrough is wrong, one mock could be hit twice. The mock assertion
   should also count call counts, not just call presence.

## Missing Issues

The 8 issues cover the iteration goal completely. No missing issues at the implementation
level.

**Two boundary clarifications worth noting (not missing issues, just scope acknowledgments):**

- **No `ADR-007 update issue.** M2-I2-04 *honors* ADR-007 but does not modify it. If the
  implementation of defensive routing surfaces a new design decision (e.g., per-attempt
  timeout, chain-length cap), an ADR-007 amendment may be warranted post-implementation.
  Out of scope to add as an issue now — recognize as a possible M3 / post-M2 follow-up.
- **No documentation update issue for `MALCOLM_INVESTIGATIONS_DIR`.** OQ-006 confirms the
  contract is preserved verbatim, so no doc change is needed. Correct scoping.

## OQ Bidirectional Linkage Check

| OQ | Listed `blocks-issues` | Issue's `Open Questions` field | Match |
|---|---|---|---|
| OQ-004 | `[M2-I2-02]` | M2-I2-02 references `[[OQ-004-arkime-hunt-create-tool-shape]]` | PASS |
| OQ-005 | `[M2-I2-05]` | M2-I2-05 references `[[OQ-005-prev-field-substitution-source]]` | PASS |
| OQ-006 | `[M2-I2-06]` | M2-I2-06 references `[[OQ-006-investigation-ir-markdown-retention]]` | PASS |

All three referenced OQs have clean bidirectional linkage. No mismatches.

All three OQs are in `open-questions/resolved/` and the iteration file correctly notes the
resolution status and the binding decision in each issue's Open Questions or Notes field.

## Label Compliance

All labels used by issues are present in `labels.md`:

| Label | Used by | In labels.md? |
|---|---|---|
| `langgraph` | M2-I2-01, -04, -05, -06, -07, -08 | yes |
| `model-routing` | M2-I2-01, -04, -07 | yes |
| `hitl` | M2-I2-02, -03, -07 | yes |
| `mcp` | M2-I2-02 | yes |
| `configuration` | M2-I2-02, -04, -05, -06 | yes |
| `flask-api` | M2-I2-03 | yes |
| `audit` | M2-I2-03, -08 | yes |
| `testing` | M2-I2-07, -08 | yes |

No unknown labels. PASS.

## Issue ID Integrity

All eight IDs follow the `M<X>-I<N>-<seq>` pattern correctly:
M2-I2-01, M2-I2-02, M2-I2-03, M2-I2-04, M2-I2-05, M2-I2-06, M2-I2-07, M2-I2-08.

No collisions, no format errors. Sequence is contiguous. PASS.

## Sizing Assessment

- **Issue count:** 8 (target 6-10 for an absent team-sized anchor; solo dev with team_size=1
  would target 1-1.5 issues, but the small-team default applies here). **PASS.**
- **Granularity outliers:**
  - **M2-I2-02** rated S (1-4h) — below the 8h floor.
  - **M2-I2-06** rated S (1-4h) — below the 8h floor.
  - Both have a `sizing-rationale:` in the iteration frontmatter that explicitly justifies
    them as "focused single-concern changes consistent with the initiative-wide S-issue
    pattern." Plausible. **PASS with rationale.**
  - All other issues fall cleanly in the 4-8h M band.
- **Vertical slicing:** PASS. The iteration name "Safety and Workflow" describes the outcome
  set (safe routing, destructive-tool HITL, fallback resilience, workflow runtime), and the
  `sizing-rationale:` explicitly calls this out: *"Vertical slice: outcome is the complete
  agent behavior — safe routing, destructive-tool HITL, fallback resilience, workflow
  runtime — running end-to-end against all 5 shipped workflows."* Not a horizontal "schema
  layer" / "API layer" split.
- **Noun test:** All issue names name outcomes:
  - "safety_gate three-branch implementation" — outcome
  - "Destructive-tool manifest amendment + tool_selector detection" — outcome
  - "Flask POST /mapi/ai/v1/confirm endpoint" — outcome
  - "R-override defensive routing + model-card fallback_chain: field" — outcome
  - "Workflow runtime executor" — outcome
  - "Investigation export reimplemented as a projection" — slightly verb-leaning ("reimplemented")
    but the "as a projection" qualifier turns it back into an outcome statement. Acceptable.
  - "P4 test coverage..." — outcome (test-coverage as deliverable)
  - "P5 acceptance — tests/test_workflows.py" — outcome
  - **PASS.**
- **`sizing-rationale:` entries present:**
  - Iteration-level frontmatter: present, covers both S outliers, vertical slice claim, and
    the I2-07/I2-08 test split. **Plausible.**
  - No issue-level rationale entries needed (all individual issues either fall in band or
    are covered by the iteration-level rationale).

## Documentation References (v1.1+)

- **Iteration-level preamble present:** YES — comprehensive 13-entry "Documentation
  references consulted during planning" preamble plus a 7-entry "Proposal anchors" block
  for issue-level back-references.
- **Reference inventory:** ~22 distinct anchored references across preamble and per-issue
  Notes; ~2 unanchored references.
- **Anchored references audit (spot-checks):**

  | Reference | Cited location | Verification | Result |
  |---|---|---|---|
  | Proposal P4.1 (safety-gate branches) | `...@5284be80:...L354-L366` | Read of proposal lines 354-366 | PASS — matches "SafetyGate as graph nodes" + three-branch definitions |
  | Proposal P4.2 (destructive HITL) | `...@5284be80:...L368-L375` | Read of proposal lines 368-375 | PASS — matches HITL pattern + cost-estimate text |
  | Proposal P4.3 (R-override) | `...@5284be80:...L376-L387` | Read of proposal lines 376-387 | PASS — matches defensive routing prescription |
  | Proposal P5.1 (workflow executor) | `...@5284be80:...L402-L407` | Read of proposal lines 402-407 | PASS — matches "YAML format unchanged" + allowlist + substitution |
  | Proposal P5.2 (investigation projection) | `...@5284be80:...L408-L412` | Read of proposal lines 408-412 | PASS — matches `MALCOLM_INVESTIGATIONS_DIR` retention |
  | Proposal P4 deliverables | `...@5284be80:...L388-L395` | Read of proposal lines 388-395 | PASS |
  | Proposal P5 deliverables | `...@5284be80:...L414-L418` | Read of proposal lines 414-418 | PASS |
  | `agent/loop.py:L110-L118` (allowlist) | M2-I2-05 description | Read of loop.py lines 110-118 | PASS — matches `workflow_steps[step_num].get("tools", [])` enforcement |
  | `agent/loop.py:L259-L270` (`{prev.field}`) | OQ-005, M2-I2-05 | Read of loop.py lines 259-270 | PASS — matches `_substitute_prev` regex resolver |
  | `agent/loop.py:L151-L202` (`_export_investigation`) | M2-I2-06 | Read of loop.py lines 151-202 | PASS — function spans exactly L151 to L202 |
  | Manifest `arkime:export` entry L49-L57 | M2-I2-02 description | Read of manifest.yml lines 49-57 | PASS — entry sits at L49-L57 |
  | 5 workflow YAMLs | preamble + M2-I2-08 | Directory listing | PASS — all 5 files present |

- **Unanchored references requiring revision:**
  1. **Preamble line 44:** `Current tool manifest (P4.2 destructive-flag amendment target): github.inl.gov:SMART/malcolm@5284be80:config/tools/manifest.yml` — the path is missing the `api/project/ai/` prefix. The OQ-004 resolution's "Cross-cutting fix" section explicitly corrected this from `config/tools/manifest.yml` to `api/project/ai/config/tools/manifest.yml`, and the issue-body references at lines 76 and 147 are now correct, but this preamble line was missed. **Soft warn — pass-with-concerns.**
  2. **Preamble line 43:** `ADR-007 (defensive-routing-mitigation prescription — landed by M1-I1-02): docs/adr/007-langgraph-orchestrator.md (in-fork; same SHA after M1 lands)` — bare path with no SHA. The parenthetical "same SHA after M1 lands" is a forward-looking placeholder. Acceptable for a doc that hasn't landed yet, but should be re-anchored to a concrete SHA in Round 2 if M1 has landed by then.

- **High-impact spot-check results:** all 11 high-impact references checked above resolve correctly on disk at SHA `5284be80`. The proposal anchors are accurate; the code anchors are accurate; the manifest anchor (L49-L57 for the existing `arkime:export` entry) is accurate.

- **Missing standard references:** none. The iteration touches LangGraph, Flask routing,
  MCP, YAML loaders, and audit subsystems; all relevant docs are cited.

## Recommendations

In priority order; "minor" items can be deferred but should not be left for Round 2.

1. **[soft, pass-with-concerns trigger]** Correct preamble line 44 from
   `github.inl.gov:SMART/malcolm@5284be80:config/tools/manifest.yml` to
   `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/config/tools/manifest.yml` for
   consistency with the OQ-004 cross-cutting path correction and the rest of the iteration
   file. The issue-body references at L76 and L147 already use the corrected path.

2. **[minor]** Prune the residual "if OQ-004 resolves to..." conditional clause from
   M2-I2-02's description (line 76). Specifically, remove the parenthetical *"(the OQ
   resolution may push the `arkime:hunt_create` entry to a follow-up issue if the tool
   doesn't exist on the Arkime MCP today)"* — OQ-004 has resolved with the tool confirmed to
   exist, and the OQ-004 resolution itself flagged this for pruning. Replace with the
   resolved fact: M2-I2-02 amends one existing entry (`arkime:export` gets `destructive:
   true`) AND adds one new entry (`arkime:hunt_create` with `destructive: true`).

3. **[minor]** Add a one-line cross-reference in M2-I2-04's description to M1-I1-03's
   model-card schema file (the same file that adds `langchain_provider:`), so the
   `fallback_chain:` extension lands in a known location without an additional `grep`.

4. **[minor]** Add to M2-I2-07.c (`test_fallback_routing.py`) an explicit assertion that the
   chain walks **once** through each fallback model (no double-retry against the same
   model). Catches the retry-storm risk noted in §Risks.

5. **[minor]** Add to M2-I2-08.d a Notes line about timestamp handling in the
   byte-equivalence assertion: the legacy `_export_investigation` embeds
   `datetime.now().isoformat()` and `datetime.now().strftime(...)` in both the markdown
   body and the filename — the projection test must either mock time or compare modulo
   timestamps.

6. **[minor]** Consider adding to M2-I2-03's Notes a one-line acknowledgment of the
   concurrent-confirm race condition (two operators submitting conflicting decisions
   against the same `thread_id`). Low likelihood, but the audit-on-deny contract is
   undermined if it occurs.

7. **[note for ADR-007 re-anchoring]** Once M1-I1-02 lands ADR-007 at a concrete SHA, the
   preamble line 43 reference should be re-anchored from `docs/adr/007-langgraph-orchestrator.md`
   (bare path) to a SHA-anchored form. Not a Round 1 blocker — M1 hasn't landed yet.

**Cross-cutting note (also applies to M2-I1):** the `config/tools/manifest.yml` →
`api/project/ai/config/tools/manifest.yml` path correction from OQ-004 should be searched-
and-replaced across **both** M2 iteration files. If M2-I1 has the same preamble structure,
it likely also has a stale reference. Review I1 with the same eye.

**Overall:** strong iteration plan. The OQ resolutions are deeply integrated into the
issue text, the ADR-007 binding is honored, the dependency graph is clean, sizing is tight
and justified, and the proposal anchors all resolve. The remaining gaps are editorial
polish, not structural defects.
