---
title: "Milestone Review: M3 — observe"
type: note
permalink: prop-grounding-0709/planning/m3-observe/review-milestone
tags: [planning-review, milestone-review, milestone-3]
---

# Milestone Review: M3 — observe

**Reviewed:** 2026-07-10
**Verdict:** ~~needs-iteration-revision~~ → **`ready` (gate cleared 2026-07-13)**

> **⚠️ STATUS BANNER (added 2026-07-20) — THIS REVIEW'S BLOCKING VERDICT IS STALE.**
> The verdict below is forced **solely** by the mandatory OQ gate on **OQ-006** and **OQ-007**
> being `open`. **Both were resolved on 2026-07-13** (verified 2026-07-20 by reading the
> frontmatter: `status: resolved`, `resolved-date: 2026-07-13`, `resolution-decided-by: rcooley`,
> both filed under `open-questions/resolved/`). Recommendation 1 — the single action this review
> named as clearing the gate — **was executed via path (a), resolution, not an override**; no
> `risk-acceptance-log.md` was needed and none exists. **The milestone therefore stands at `ready`,
> and M3 has since been EXECUTED, live-verified on rlyeh, and fast-forwarded onto `langchain-poc`**
> (see `iteration-2-dashboards-and-retention.md` and `milestone-index.md`). Read everything below
> as the point-in-time plan review it was; do not treat OQ-006/OQ-007 as open.

## Summary

**Plan quality is `ready`-class; the verdict is forced by the mandatory OQ gate alone — not by any plan defect.** On the merits M3 is a clean, well-anchored milestone: two vertically-sliced iterations (index+producer → dashboards+retention), 10 outcome-named issues in a balanced 5/5 split, a coherent cross-iteration DAG whose edges are now fully reciprocal (the round-1 `query_hash` asymmetry was fixed), 100%-rule coverage of the P5 goal with no gap or overlap, and two plausible `sizing-rationale:` entries legitimately engaging the §3 escape hatch for the initiative-wide sub-8h convention. The plan correctly stands up a **net-new** `malcolm_ai_telemetry-*` fact table and refuses to extend the locked `traces` (`dynamic:true`) / `checkpoints` (`dynamic:strict`) templates. Both iterations hold a current `pass-with-concerns`, and every residual concern is soft. **However, dimension 6 (mandatory OQ gate) blocks a `ready`/`ready-with-override` verdict:** OQ-006 and OQ-007 both list M3 in `blocks-milestones`, both are `status: open`, and no `risk-acceptance-log.md` exists — so there is no override. Per the gate the verdict MUST be `needs-iteration-revision` or higher. It lands at `needs-iteration-revision` (not `needs-restructuring` — iteration boundaries are correct); clearing it requires resolving/overriding the two OQs, not reworking the plans.

## Goal Coverage Analysis

The milestone goal — agent telemetry operational: a `malcolm_ai_telemetry-*` fact table (rollover + ISM), a producer drain from the deferred audit write, operator + agent-introspection dashboards via the saved-object pipeline, and retention/PII — decomposes across the two iterations with **full coverage and no gap**:

| Goal strand (P5) | Iteration | Issues |
|---|---|---|
| Net-new `malcolm_ai_telemetry-*` explicit (non-`dynamic`) mapping (P5.1 schema) | I1 | M3-I1-01 |
| Bootstrap registration + net-new rollover write-alias (P5.1 rollover) | I1 | M3-I1-02 |
| Producer drain from the deferred audit write (P5.2) | I1 | M3-I1-03 |
| T6 co-producer alignment (shared writer helper, no rename) (P5.2) | I1 | M3-I1-04 |
| Query hashing + write-time `_redact_params` (P5.3 PII) | I2 | M3-I2-01 |
| ISM retention policy on the rollover alias (P5.3 retention) | I2 | M3-I2-02 |
| Operator dashboard pack (P5.3) | I2 | M3-I2-03 |
| Agent-introspection pack + retrieval tool, keyed on `query_hash`+`tier_hit` (P5.3) | I2 | M3-I2-04 |
| End-to-end integrity / import / retention / PII verification | I1 + I2 | M3-I1-05, M3-I2-05 |

Every P5 deliverable checkbox (`grounding-telemetry-fitness-07-09-2026.md@89b4dc56:L403-L408`) and success criteria 4 & 5 (`…@89b4dc56:L485-L488`) map onto an owning issue. The plan correctly authors a **new** index rather than extending the OTel/Data-Prepper-locked `traces` template or the opaque-blob `checkpoints` template — verified against `traces_index_template.json@89b4dc56:L14` (`dynamic:true`) and `index_template.json@89b4dc56:L14` (`dynamic:strict`). This is the single most important architectural constraint of P5 and both iterations honor it explicitly. No critical goal gap. The only residual coverage seam is a *hardening* one (below), not a missing outcome.

## Iteration Sequencing

Declared order **I1 → I2** is correct and forced by hard dependencies: I2's dashboards render the fact table from `M3-I1-01`, the ISM policy attaches to the rollover alias from `M3-I1-02`, and the hashing/redaction hook wraps the producer drain from `M3-I1-03`. There is no reordering opportunity and no false serialization — within each iteration the issues fan out with good parallelism (I1: schema first, then bootstrap/drain/T6-seam in parallel, then integrity test; I2: three parallel waves after I1 lands). At the *milestone* scale, M3 as a whole is **parallel-safe with M1** and is the lowest-priority milestone per the user's A2 steer — correctly reflected in the milestone-index concurrency note.

## Cross-Iteration Dependencies

The I1→I2 edge set is well-formed, acyclic, and (after the I2 round-1 revision) fully symmetric:

```
M3-I1-01 (schema) ──► M3-I2-01 (hash+redact)  ──► M3-I2-04 (introspection pack) ──► M3-I2-05 (validation)
        │        └──► M3-I2-03 (operator pack) ─────────────────────────────────► M3-I2-05
        └──────────► M3-I2-04
M3-I1-02 (bootstrap/alias) ──► M3-I2-02 (ISM) ─────────────────────────────────► M3-I2-05
M3-I1-03 (drain) ──► M3-I2-01
```

The load-bearing integration point is the `query_hash` field: it is **produced** at the drain boundary (`M3-I2-01`), **mapped** in the non-`dynamic` schema (`M3-I1-01`), and **keyed on** by the introspection dashboard/tool (`M3-I2-04`). Round-1 of the I2 review caught that `query_hash` had no home in the explicit mapping and that the `M3-I1-01 → M3-I2-01` edge was unreciprocated; the Phase-5 revision closed both on both sides (schema now maps `query_hash`; `M3-I2-01 Blocked by` now lists `M3-I1-01`). No hidden cross-iteration dependency remains uncaptured. One soft asymmetry persists inside I1 (`M3-I1-01` lists transitive descendants in its `Blocks`), noted non-blocking in the I1 review.

## Iteration Review Summary

- **Iteration 1 — Telemetry Index and Producer (Round 1, `pass-with-concerns`).** No blocking defect was ever raised. Concerns are all soft: (a) the initiative-wide sub-8h sizing convention (plausible `sizing-rationale:`, the standing verdict cap); (b) the roadmap-vs-local **OQ-003 name collision** in M3-I1-01/M3-I1-04 Notes (disambiguation recommended, no linkage impact); (c) a `Blocks`/`Blocked by` asymmetry on `M3-I1-01` (root-lists-full-fan-out convention); (d) softening the Prerequisites "must add" OQ note to "confirm present" (links already exist). All outstanding but non-blocking. **Disposition: no revision required.**
- **Iteration 2 — Dashboards and Retention (Round 2, `pass-with-concerns`; `-r1.md` archived).** Round-1 `needs-revision` raised **one** blocking root cause (the `query_hash` schema-home gap + the missing reciprocal edge). **Both fully resolved** in the revision and re-verified in round 2 — this is the I1↔I2 integration seam and it is now internally consistent (producer↔schema↔consumer triangle closed). Round-2 residual concerns are all non-blocking: the sub-8h sizing cap; a *recommended* hardening (assert `query_hash` is a mapped, aggregatable field in `M3-I2-05` or `M3-I1-05`, since the contract check names `tier_*`/`route_confidence` but not `query_hash`); an effort-header reconciliation nit (≈18h header vs ~18–22h range sum); and a doc-ref nit (cite `…exec-summary.md:175` for the roadmap OQ vs `docs/index-management.md` as the gap source). **Disposition: proceed.**

## Cumulative Effort Assessment

I1 ≈16h (4×S + 1×M) + I2 ≈18h (3×S + 2×M) = **≈34h (≈4–4.5 days)** for a single developer with Claude assistance. This sits at the low edge of the milestone-index Phase-4 granular sum (~34–43h, ~4–5d) and squarely inside the proposal's compressed P5 estimate (~3–4d). The realism is credible because M3 is an **extend-don't-build** milestone against an already-shipped substrate (audit middleware + `_redact_params`, checkpoint bootstrap idiom, the saved-object ndjson pipeline) — every issue reuses a shipped pattern rather than authoring new machinery. The two genuinely net-new pieces (the rollover write-alias and the ISM policy — no AI index has ISM today) are correctly flagged in the milestone-index Phase-4 findings. No deadline pressure: M3 is the lowest-priority, parallel-safe milestone.

## Open-Question Blocking Status

**MANDATORY GATE — this section forces the verdict.** Two OQs list M3 in `blocks-milestones`; both are `open`; `risk-acceptance-log.md` **does not exist** at `M3-observe/risk-acceptance-log.md` (nor anywhere in the tree), so neither has an override.

> **✅ GATE CLEARED 2026-07-13 (recorded 2026-07-20).** The `open` status in the table below is
> **stale as of 2026-07-13**. Both OQs now read `status: resolved` / `resolved-date: 2026-07-13`
> and live in `open-questions/resolved/`. Resolution — **not** override — was the path taken, so
> the absence of a `risk-acceptance-log.md` is correct and expected. **Milestone verdict → `ready`.**

| OQ | Status | `blocks-milestones` | `blocks-issues` (M3 touched) | Override present? | Disposition |
|---|---|---|---|---|---|
| **OQ-006** — telemetry same-cluster vs isolated + retention/redaction tunability | `open` | `[M3]` | M3-I1-02, M3-I2-01, M3-I2-02, M3-I2-04 | **No** (no `risk-acceptance-log.md`) | **BLOCKS `ready`.** Verdict forced to ≥ `needs-iteration-revision`. |
| **OQ-007** — corpus-fitness `tier_expected` labeling source | `open` | `[M2, M3]` | M3-I1-01 (also M2-I1-05) | **No** (no `risk-acceptance-log.md`) | **BLOCKS `ready`.** Verdict forced to ≥ `needs-iteration-revision`. |

Bidirectional linkage is intact for both (verified against the OQ index and the iteration files): OQ-006 ↔ {M3-I1-02, M3-I2-01, M3-I2-02, M3-I2-04}; OQ-007 ↔ {M3-I1-01} (its M2 half, M2-I1-05, is out of scope here). Both deciders are `rcooley`, and `tracker-config.md` names `rcooley` as the authorized override decider — so either resolution path is available to the project lead. The iterations already model both OQs correctly as *leanings with variant handling* (OQ-006: same-cluster + env-tunable default, isolated-cluster variant noted in M3-I1-02/M3-I2-02/M3-I2-04; OQ-007: eval-corpus-join leaning, column ships either way but semantics must agree with M2's eval) — which is why this is a **gate**, not a plan defect: nothing in the iteration *files* needs rewriting, the OQs just need a decision or an override.

Per the dimension-6 rule ("`open`/`investigating` AND no `risk-acceptance-log.md` entry → verdict MUST be `needs-iteration-revision` or higher"), the milestone **cannot** be `ready` or `ready-with-override` in its current state. It is not `needs-restructuring` (boundaries are correct), so it lands at **`needs-iteration-revision`**. Clearing the gate requires, per OQ: **resolve** (record the decision, flip status to `resolved`) → milestone → `ready`; or **record a valid risk-acceptance override** in a new `M3-observe/risk-acceptance-log.md` by `rcooley` → milestone → `ready-with-override`.

**OQ-003 numbering disambiguation (mandated).** The proposal/roadmap OQ-003 is the **telemetry-index-naming** decision, and it is **resolved** in the proposal to `malcolm_ai_telemetry-*` (underscore, matching the repo `snake_case-suffix` convention) — success criterion 6 and P5.1 record this. That resolved roadmap OQ-003 is **distinct** from *this plan tree's* local **OQ-003** (Tier-0 area grouping source), which is a different, still-`open` question that blocks **M1**, not M3. The *coupling half* of the roadmap OQ-003 (same-cluster vs isolated) was carried forward as this tree's **OQ-006** — the genuine open decision blocking M3. So: roadmap OQ-003 naming = resolved (informational); tree-local OQ-003 = open but blocks M1 (out of scope here); tree OQ-006 = the live M3 blocker. The I1 review already flags the roadmap-vs-local OQ-003 name collision in M3-I1-01/M3-I1-04 as a soft disambiguation recommendation.

## Integration Points

1. **I1 → I2 (internal).** Schema (`M3-I1-01`) / rollover alias (`M3-I1-02`) / drain (`M3-I1-03`) are the substrate the I2 dashboards, ISM, and hashing sit on. Well-defined; the previously-underspecified `query_hash` seam is now explicit on both sides.
2. **M3 → sibling `prop-dspy-route-0709/T6` (cross-proposal).** `M3-I1-04` produces a shared field-mapping/**writer helper** (not just prose) so T6 writes into the same `malcolm_ai_telemetry-*` index with identical field names — "P5 owns pattern+naming, T6 aligns, no rename." This is the correct, structurally-enforced handoff. The I1 review verified a **real** rename risk: the sibling proposal still uses the hyphen form `malcolm-ai-telemetry-*` in prose at `dspy-optimized-routing-07-09-2026.md@89b4dc56:L253` — so this seam is load-bearing and must land before T6 ships. Flagged, not underspecified.
3. **M1 + M2 → M3 (soft signal-consumption).** The `tier_hit`/`tier_expected`/`tier_correct`/`route_confidence` columns are the corpus-fitness closed loop; their *values* are produced by M1's tier-hit emit (P2.3) and M2's tier-attribution (P3.3), while the *schema* is authored here (unpopulated by design) so offline eval and runtime telemetry share one signal definition. This is correctly modeled as a **soft** dependency: M3 is parallel-safe and the columns simply stay empty until M1/M2 land. The one hard coupling inside it is OQ-007 (`tier_expected` definition), shared with M2 — surfaced in every relevant issue. The introspection dashboard (`M3-I2-04`) is the runtime side of the loop; M2's tier-attribution is the offline mirror. Interface is well-defined.
4. **Roadmap OQ-003 naming resolution** is confirmed end-to-end by the underscore-named index + the T6 alignment contract (per the milestone-index M3 row and proposal SC-6).

## Sizing Assessment

- **Iteration count:** 2 (target 2–5). Pass — clears the `=1` single-child-collapse signal and is well under the `>6` split signal.
- **Implied time-span:** ≈34h ≈ 4–4.5 working days (< 1 week). Far under the warn (>12 weeks) and split (>26 weeks) thresholds.
- **Child-count balance across iterations:** 5 + 5 = **balanced**. No imbalance signal.
- **100% rule at iteration boundary:** **pass.** I1 owns the fact table + write path (schema/bootstrap/drain/T6-seam/integrity); I2 owns observability + retention + PII (dashboards/ISM/hashing/validation). Together they cover the P5 goal with no gap. The one potential overlap seam — `query_hash`, introduced by proposal P5.3 but needing a home in the P5.1 schema — was resolved cleanly (mapped in I1's `M3-I1-01`, produced in I2's `M3-I2-01`) rather than being duplicated across both iterations. Not a scope leak.
- **`sizing-rationale:` dispositions:**
  - **I1 (iteration frontmatter):** *plausible.* Initiative-wide sub-8h scale convention (shared with the sibling `prop-dspy-route-0709` tree and M1/M2), ~16h ≈ two 8/80 work packages, five distinct independently-reviewable seams, no issue over the ⅓-capacity cap. Caps I1 at `pass-with-concerns`.
  - **I2 (iteration frontmatter):** *plausible.* Same convention, ~18h, five outcome seams (hashing / ISM / operator pack / introspection pack / validation), ⅓-capacity cap holds. Caps I2 at `pass-with-concerns`.
  - No per-issue rationale is required — none of the ten issues exceeds the 80h ceiling; all sit under the 8h floor, which the two iteration-level rationales cover collectively.

## Documentation References Coverage (v1.1+)

- **Aggregate reference count across iterations:** ~36 (≈18 in I1 preamble+Notes, ≈18 in I2 preamble+Notes), **all anchored** at the SHA-pinned `github.inl.gov:SMART/malcolm@89b4dc56:<path>:L<line>` form, **0 unanchored**. Every in-repo whole-file citation (e.g. `docs/index-management.md`) carries the `@89b4dc56` SHA, so it is anchored, not bare.
- **SOP version recorded in `tracker-config.md`:** **1.3** — matches the current SOP (`CHANGELOG.md` top entry is `[1.3]`, and iteration files carry `sop-version: 1.3`). No hygiene mismatch.
- **Subsystems touched without anchored doc reference:** **none.** All load-bearing standards are cited with resolving anchors — the OpenSearch index-template pattern (`traces_index_template.json:L14`, `index_template.json:L14`), the bootstrap idiom (`bootstrap.py:L117,L182`), the audit middleware + `_redact_params` redactor (`middleware/audit.py:L52-68,L162,L178`), the saved-object pipeline (`shared-object-creation.sh:L225,L504,L546,L590`), the no-ISM-today gap (`docs/index-management.md`), and the sibling T6 seam (`dspy-optimized-routing-07-09-2026.md:L251-262`).
- **Cross-iteration SHA inconsistencies:** **none.** Both iterations pin every in-repo reference to `@89b4dc56`; no divergent SHA on any shared doc.
- **Verdict:** **pass.** Documentation discipline is a strength of this milestone (spot-checked refs in both iteration reviews resolve at `89b4dc56`).

## Recommendations

1. **✅ DONE 2026-07-13 — (GATE — clears the verdict) Resolve or override both blocking OQs.**
   **Executed via path (a): both OQ-006 and OQ-007 were RESOLVED** (not overridden) by `rcooley`
   on 2026-07-13 and moved to `open-questions/resolved/`. The gate is cleared and the milestone
   is `ready`. OQ-007 was decided once and consistently across both trees as this recommendation
   required. *(Original text retained below for the record.)* For **OQ-006** and **OQ-007** (deciders = `rcooley`), either (a) record the decision and flip status to `resolved`, or (b) create `M3-observe/risk-acceptance-log.md` and record a valid risk-acceptance override by the authorized decider. Either path lifts M3 to `ready` (resolved) or `ready-with-override` (open-but-overridden). OQ-007 is shared with M2 — decide it once, consistently across both trees, since the `tier_expected` definition must be identical offline (M2 eval) and at runtime (M3 telemetry). OQ-006 is the coupling half of the roadmap OQ-003; the same-cluster + env-tunable leaning is already the default variant in the plan.
2. **(Non-blocking — carry into execution) Adopt the outstanding iteration recommendations.** Harden the regression guard by asserting `query_hash` is a *mapped, aggregatable* field in `M3-I2-05` (or `M3-I1-05`'s contract check, which currently names `tier_*`/`route_confidence` but not `query_hash`); disambiguate the roadmap-vs-local OQ-003 name in M3-I1-01/M3-I1-04 Notes; trim or document the `Blocks`/`Blocked by` fan-out asymmetry on `M3-I1-01`; soften the Prerequisites "must add" OQ note to "confirm present"; reconcile the ≈18h I2 header with the ~18–22h range sum; and cite `…exec-summary.md:175` (not `docs/index-management.md`) as the roadmap OQ being closed. None block execution.
3. **(Execution watch, no plan change)** Treat the async graph-end drain (`M3-I1-03`) as the milestone's highest-risk implementation surface (the write was deferred because `asyncio.run` inside the LangGraph loop fails). Land the `M3-I1-04` shared writer helper before the sibling's T6 ships, to force the underscore alignment while the sibling proposal prose still uses the hyphen form. Ensure OQ-007 settles before the `tier_*` columns become load-bearing (they ship unpopulated until M1/M2 land).

**Verdict (2026-07-10, superseded): ~~`needs-iteration-revision`~~ → FINAL: `ready` as of 2026-07-13.**
The original verdict was driven **solely** by the mandatory OQ gate (OQ-006 and OQ-007 `open`, no risk-acceptance override); **both OQs were resolved 2026-07-13, clearing the gate and lifting the milestone to `ready`.** M3 has since been executed, live-verified, and merged. Original reasoning follows.

~~**Verdict: `needs-iteration-revision`** — driven **solely** by the mandatory OQ gate (OQ-006 and OQ-007 `open`, no risk-acceptance override).~~ Plan quality is otherwise `ready`-class: coverage is complete and honors the do-not-extend-`traces`/`checkpoints` constraint, the I1↔I2 `query_hash` integration seam is closed, sizing rationales are plausible, iteration boundaries are correct, effort is realistic, and documentation references are fully anchored at a single SHA. Clearing Recommendation 1 (resolve or override both OQs) is the single action that lifts this milestone to `ready` or `ready-with-override`.
