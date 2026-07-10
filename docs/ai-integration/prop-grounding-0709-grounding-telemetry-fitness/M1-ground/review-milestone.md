---
title: "Milestone Review: M1 — ground"
type: note
permalink: prop-grounding-0709/planning/m1-ground/review-milestone
tags: [planning-review, milestone-review, milestone-1]
---

# Milestone Review: M1 — ground

**Reviewed:** 2026-07-10
**Verdict:** needs-iteration-revision

> **Verdict is gated SOLELY by the mandatory open-OQ rule (dimension 6), NOT by any
> plan defect.** All four OQs that block M1 (OQ-001, OQ-002, OQ-003, OQ-004) are
> `open`, and no `risk-acceptance-log.md` exists for this milestone — so per the
> template's MANDATORY GATE the verdict cannot be `ready`/`ready-with-override` and
> its floor is `needs-iteration-revision`. **Independent of that gate, the plan
> quality is `ready`-grade:** no restructuring is warranted, no iteration carries a
> defect that would require revision, sizing/100%-rule/balance/docs all pass, and the
> only open iteration-review concerns are explicitly non-blocking. The clearing action
> is a **decision act, not a plan rewrite**: resolve the four OQs (all carry strong,
> low-risk leanings likely to settle fast in Phase 7) or log a valid risk-acceptance
> override — either flips this to `ready` / `ready-with-override` with no edit to the
> iteration files.

## Summary

M1 decomposes P1+P2 into two well-formed, balanced iterations (6 issues each, 12
total) that vertically slice the grounding substrate: I1 builds the build-time Tier-0
nav index (corpus contract → schema → deterministic generator → override merge →
prompt injection + budget → tests); I2 builds runtime tiered retrieval over OpenSearch
(index mapping/topology → embedder swap → ingest/reindex → hybrid Tier-1 + lazy Tier-2
→ two `@tool`s + tier-hit signal → tests). Both iterations passed Phase-5 review at
`pass-with-concerns`, with all hard checks green and only non-blocking concerns
(sub-8h sizing with plausible rationale, benign dependency-edge asymmetries, one soft
tier-hit test gap). Documentation anchoring is exemplary and cross-iteration
consistent (single SHA `89b4dc56` throughout). The milestone is held short of `ready`
**only** by the four open blocking OQs with no override logged.

## Goal Coverage Analysis

The M1 goal (per milestone-index) is the union of proposal P1 (Tier-0 nav index +
prompt injection under a budget) and P2 (`malcolm-ai-grounding` index, hybrid Tier-1 /
lazy Tier-2 retrieval, dedicated small embedder, two `@tool`s emitting a tier-hit
signal). Completing both iterations achieves it in full:

- **P1 (Iteration 1):** corpus-ingest contract + #964 drift plan (M1-I1-01);
  deterministic `gen_tier0.py` → `tier0.index.yml` (M1-I1-03, schema pinned by
  M1-I1-02); UUID-keyed `tier0.overrides.yml` deep-merge (M1-I1-04); prompt injection
  on both context + no-context paths, UUIDs resolution-only, build-time token-budget
  assertion (M1-I1-05); determinism/precedence/budget tests (M1-I1-06). All four P1
  deliverables (proposal L228-231) are represented.
- **P2 (Iteration 2):** index mapping/topology + `malcolm_knowledge` retirement
  (M1-I2-01, M1-I2-03); dedicated small embedder swap + forced reindex (M1-I2-02,
  M1-I2-03); hybrid Tier-1 (BM25+kNN/RRF) + lazy Tier-2 + BM25 fallback (M1-I2-04); two
  `@tool`s + tier-hit emission with the `16→18` count-invariant bump (M1-I2-05);
  retrieval/registration tests (M1-I2-06). All five P2 deliverables (proposal
  L268-272) are represented.

**Gaps:** none at the milestone level. The only softness is a *guard*, not a
deliverable — the tier-hit signal (M1-I2-05) is the load-bearing seam into M2/P3 and
M3/P5, but M1-I2-06's cases do not yet explicitly assert its emission (see Integration
Points + Recommendation 2). One documentation-side item (token-budget *value*/tokenizer
source) is a design decision deferred to execution, correctly, not a coverage gap.

## Iteration Sequencing

Order (I1 → I2) is correct and appropriately conservative. I1's corpus-ingest contract
(M1-I1-01) fixes the UUID keyspace and the Tier-1/Tier-2 content split that I2's index
key (M1-I2-01) and ingest (M1-I2-03) consume, so I2's *index freeze* legitimately
depends on I1 landing. The iterations are not strictly serial, though: I2's retrieval
scaffolding (mapping, embedder, retrieval logic) can be developed in parallel with I1
once OQ-001/002 resolve — only the ingest/freeze step is a hard successor to the corpus
contract. This overlap is captured in I2's Prerequisites prose. No reordering needed;
no iteration should be split or merged for sequencing reasons.

## Cross-Iteration Dependencies

The single real cross-iteration coupling is the **UUID keyspace + tier content split**,
and it is captured:

```
M1-I1-01 (corpus contract)
   ├── fixes UUID keyspace ─────────────► M1-I2-01 (index keyed on tier/uuid)
   └── fixes Tier-1/Tier-2 content split ─► M1-I2-03 (ingest materializes both tiers)
```

- Modeled as a **soft dependency** in I2's Prerequisites ("retrieval can be developed
  in parallel … the index freeze depends on the corpus contract landing") and
  reciprocated in I1's M1-I1-01 Notes ("Iteration 2's index key … consume[s]" it).
  Consistent with the tree's convention of encoding cross-iteration soft deps as
  Prerequisites prose rather than hard `Blocked-by` edges (both iteration reviews
  concur). No hidden hard dependency is missing.
- The Tier-0 nav block (I1) and the retrieval tools (I2) are **complementary, not
  coupled**: Tier-0 is always-loaded and points at capability-areas/UUIDs; retrieval
  fires when Tier-0 is insufficient. No build-order dependency exists between them
  beyond the shared keyspace above.
- **OQ-004 straddles both iterations** (blocks M1-I1-01 and M1-I1-03 in I1) and its
  corpus decision also fixes the keyspace I2 keys on — correctly reflected by OQ-004
  also blocking M2-I1-01 downstream.

No cross-iteration dependency is un-captured; iteration boundaries are not stressed by
hidden edges (no restructuring signal).

## Iteration Review Summary

**Iteration 1 — Grounding Corpus and Tier 0 (`pass-with-concerns`, round 1):**
- Sub-8h sizing across all 6 issues — intentional initiative-wide convention with a
  **plausible** frontmatter `sizing-rationale:` (§3 caps at pass-with-concerns; not a
  revision trigger). *Accepted, no action.*
- Blocks↔Blocked-by asymmetry on M1-I1-06 (declares 03/04/05 as blockers; 03 and 04 do
  not reciprocate). Benign (DAG valid, order unambiguous), non-blocking. **Outstanding**
  — iteration file not yet edited (round-1 recommendation).
- Minor: token-budget value/tokenizer unpinned (M1-I1-05); YAML-serialization
  determinism left implicit (M1-I1-03); OQ-blocking representation inconsistent between
  M1-I1-01 and M1-I1-03. All non-blocking, all **outstanding**.

**Iteration 2 — Tiered Retrieval (`pass-with-concerns`, round 1):**
- Sub-8h sizing across all 6 issues — same plausible `sizing-rationale:`. *Accepted, no
  action.*
- Redundant/unmirrored edge: M1-I2-01 `Blocks` names M1-I2-04, which lists only
  M1-I2-03 as `Blocked by` (transitively satisfied). Benign, non-blocking.
  **Outstanding.**
- Soft gap: M1-I2-06 does not explicitly assert the `tier_hit` emission that M2/P3 and
  M3/P5 depend on. Non-blocking but the most consequential of the concerns (see
  Integration Points). **Outstanding.**

None of the outstanding concerns from either review is a `needs-revision` trigger; they
are graph-consistency tidy-ups and one recommended extra test assertion. They do not
contribute to this milestone's verdict.

## Cumulative Effort Assessment

| Iteration | Header | Per-issue sum | Mix |
|---|---|---|---|
| I1 Grounding corpus + Tier 0 | ≈24h (≈3d) | 19–27h | 4×S + 2×M |
| I2 Tiered retrieval | ≈28h (≈3.5d) | ≈29h | 4×M + 2×S |
| **M1 total** | **≈52h (≈6.5d)** | ~48–56h | 12 issues |

Reconciles with the proposal's M1 estimate of **~6–8d (P1+P2)** — at the low end, which
is consistent with the "extend, don't build" thesis (each issue extends an existing
`prompts.py`/`rag.py`/`tools.py`/`catalog.py` idiom rather than building net-new). The
milestone-index effort-reconciliation table independently records the same ~52h/~6.5d.
The two genuinely net-new surfaces — the build-time token-budget assertion (M1-I1-05)
and the RRF/normalization hybrid-fusion pipeline (M1-I2-04) — correctly carry the
larger M estimates and are the likeliest overrun points. Realistic for a single
developer with Claude assistance; no stated hard deadline to breach. Implied time-span
(~1.5 weeks of focused solo work) is far under the 12-week warn / 26-week split
thresholds.

## Open-Question Blocking Status

**MANDATORY GATE result: FIRES.** `risk-acceptance-log.md` does not exist for M1; all
four blocking OQs are `open` with no override → verdict floor is
`needs-iteration-revision`.

| OQ | Status | Blocks-issues (in M1) | Override present? | Disposition |
|---|---|---|---|---|
| OQ-001 (embedder + dim + `space_type`) | open | M1-I2-01, M1-I2-02 | none | **Gate fires** — leaning `nomic-embed-text` 768-d, cosine |
| OQ-002 (single vs per-tier index) | open | M1-I2-01 | none | **Gate fires** — leaning single `malcolm-ai-grounding` |
| OQ-003 (Tier-0 area-grouping source) | open | M1-I1-03 | none | **Gate fires** — leaning reuse `config/dashboards/*.yml` split |
| OQ-004 (corpus source-of-truth + UUID drift) | open | M1-I1-01, M1-I1-03 (+ M2-I1-01) | none | **Gate fires** — leaning in-repo now, #964 later |

Bidirectional linkage for all four was verified reciprocal in the two iteration reviews
(OQ↔issue symmetric on every edge). **Risk profile of the gate:** three of the four
(OQ-001/002/003) carry strong, low-risk leanings that the plan already assumes and that
are likely to resolve quickly in Phase 7; only OQ-004 is a genuine cross-fork decision,
and its leaning ("in-repo now, #964 later") is explicitly de-risked by the
drift-reconciliation plan built into M1-I1-01. The gate is therefore a decision
formality here, not a signal of planning immaturity — but it is mandatory and
un-waivable without an OQ resolution or a logged override.

## Integration Points

Per milestone-index and the proposal's cross-cutting table:

- **M1 → M2 (P3 corpus-fitness eval):** M2 measures retrieval over M1's
  `malcolm-ai-grounding` index/corpus and consumes the **tier-hit signal** emitted by
  M1-I2-05. Interface is specified (tier-hit in the tool result payload; UUID qrels;
  grounding index). **Underspecified guard, not interface:** M1-I2-06 does not yet
  assert tier-hit emission — a silent regression there would break two downstream
  milestones. Flagged as Recommendation 2 (milestone-elevated from the I2 review; not a
  verdict-blocker, but the single most important cross-milestone seam).
- **M1 + M2 → M3 (P5 telemetry):** M3's corpus-fitness closed loop consumes M1's
  tier-hit + tier-attribution signals (soft dependency; the telemetry index/dashboards
  are parallel-safe). Same tier-hit seam as above; well-defined.
- **OQ-004 → M2-I1-01:** M1's corpus source-of-truth decision also fixes the keyspace
  M2's eval qrels join on — an explicit, captured cross-milestone tie.
- **Cross-proposal boundary (clean):** M1 *extends* substrate and *owns nothing* from
  siblings — preserves the `render_tool_prompt` contract with no signature and **no
  node-topology change** (owned by `prop-langgraph-0513`, boundary proposal L433,
  verified at SHA in both iteration reviews); does not touch the eval harness owned by
  `prop-dspy-route-0709`; reuses `catalog.py`'s glob-and-merge idiom rather than forking.

## Sizing Assessment

- **Iteration count:** 2 (target 2–5). PASS — within range at the lower edge; not `=1`
  (no single-child collapse), not `>6`.
- **Implied time-span:** ~52h ≈ 6.5d ≈ 1.5 weeks. PASS — far below the 12-week warn and
  26-week split thresholds.
- **Child-count balance across iterations:** 6 / 6. PASS — perfectly balanced; no
  imbalance signal.
- **100% rule at iteration boundary:** PASS. I1 = build-time Tier-0 nav index + prompt
  injection (P1); I2 = runtime tiered retrieval over OpenSearch + tools (P2). Together
  they cover 100% of the M1 goal (P1+P2) with a clean seam (build-time static block vs
  runtime retrieval) — **no gap, no overlap.** The shared UUID keyspace is an
  integration seam, not a scope overlap.
- **`sizing-rationale:` dispositions:**
  - I1 frontmatter (initiative-wide sub-8h convention) → **plausible** (matches sibling
    `prop-dspy-route-0709` M1/M3-I1; iteration totals ~24h ≈ one 8/80 package; each
    issue a distinct reviewable seam; max issue ~6h < ⅓-cap ~8h).
  - I2 frontmatter (same convention) → **plausible** (totals ~28h; max issue ~6h < ⅓-cap
    ~9.3h).
  - No per-issue rationales required beyond the two frontmatter entries. No
    missing-but-required rationale anywhere. Per §3, plausible rationale over a Section-1
    violation caps each iteration at `pass-with-concerns` — which is exactly where both
    landed and is **not** a milestone-verdict driver.

## Documentation References Coverage (v1.1+)

- **Aggregate reference count across iterations:** ~55 (I1 ~25 + I2 ~30), all
  SHA-anchored. **0 unanchored** in either iteration.
- **SOP version recorded in `tracker-config.md`:** **1.3** — internally consistent with
  both iteration files (`sop-version: 1.3`) and milestone-index (`sop-version: 1.3`).
  Matches current SOP: **yes** (self-consistent at 1.3 across the tree; note the
  reviewer *template*/sizing-heuristics files carry their own agent-template version
  1.1, which is a separate versioning axis from the SOP and is not a mismatch). Minor
  hygiene note only, not a verdict factor.
- **Subsystems touched without anchored doc reference:** none. Every load-bearing
  surface is anchored in at least one iteration — `render_tool_prompt`/prompt contract
  (`llm/prompts.py`), the `prop-langgraph-0513` no-topology-change boundary (proposal
  L433), `rag.py` k-NN index, the `_DIRECT_TOOLS` tool surface + `len==16` invariant,
  the OpenSearch 3.5.0 image, and `catalog.py`'s glob-and-merge idiom. The one subsystem
  with no existing standard (token accounting) is explicitly flagged net-new in both the
  iteration and the proposal risk row — correct handling, not a gap.
- **Cross-iteration SHA inconsistencies:** none. Both iterations pin **every** reference
  to the same SHA `89b4dc56`; no stale-SHA divergence between I1 and I2.
- **Verdict:** **pass.**

## Recommendations

None of the following blocks execution or, except (1)/(2), affects the verdict path.
The verdict clears via OQ resolution or override, independent of these.

1. **Clear the mandatory OQ gate (verdict-determining).** Either (a) resolve OQ-001,
   OQ-002, OQ-003, OQ-004 in Phase 7 — three carry strong low-risk leanings the plan
   already assumes; OQ-004 is the one genuine cross-fork decision and its leaning is
   pre-hedged by M1-I1-01's drift-reconciliation plan — or (b) record a valid
   risk-acceptance override (decider `rcooley`) in a new `M1-ground/risk-acceptance-log.md`.
   Path (a) → `ready`; path (b) → `ready-with-override`. **No iteration-file edits are
   required for either path.**
2. **Guard the tier-hit seam (cross-milestone integration).** Add a 5th test case to
   **M1-I2-06** asserting each grounding `@tool` emits the `tier_hit` signal — it is the
   load-bearing interface into both M2/P3 and M3/P5, and no current case covers it.
   (Elevated from the I2 review to milestone level because two downstream milestones
   depend on it.)
3. **Apply the two benign dependency-edge fixes** when convenient: add `M1-I1-06` to the
   `Blocks:` lists of **M1-I1-03** and **M1-I1-04** (I1); and reconcile the
   **M1-I2-01 → M1-I2-04** redundant edge (drop it from M1-I2-01's `Blocks`, preferred).
   Graph-consistency only; neither affects execution order.
4. **Pin the token-budget source/value and tokenizer** in **M1-I1-05**, and make
   **M1-I1-03** YAML-serialization determinism explicit, so M1-I1-06's budget and
   byte-identical assertions have concrete targets. Non-blocking execution-detail
   tightening.
5. (Optional) Align OQ-blocking representation between **M1-I1-01** and **M1-I1-03**
   (one convention for `Blocked by` vs `Open Questions`), and note in **M1-I2-02** that
   the embedder swap can proceed in parallel with M1-I2-01 once OQ-001 resolves.

---

**Plan-quality verdict (OQ gate set aside): `ready`.** No restructuring signal, no
iteration defect requiring revision, all sizing/100%-rule/balance/effort/docs checks
pass. **Effective verdict (gate applied): `needs-iteration-revision`**, held there
**solely** by four open blocking OQs with no logged override — a decision act, not a
plan rewrite, stands between M1 and `ready`.
