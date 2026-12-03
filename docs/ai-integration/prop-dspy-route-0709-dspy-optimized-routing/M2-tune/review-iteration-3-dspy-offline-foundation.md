---
title: "Review: Iteration 3 — DSPy Offline Foundation"
type: note
permalink: prop-dspy-route-0709/planning/m2-tune/review-iteration-3-dspy-offline-foundation
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 3 — DSPy Offline Foundation

**Milestone:** M2 — tune
**Reviewed:** 2026-07-09
**Round:** 2
**Verdict:** pass-with-concerns

## Summary

Both Round 1 blockers are fixed and verified: the `sizing-rationale:` is now present in
frontmatter and is plausible, and the M2-I3-04 dependency asymmetry is resolved — its
`Blocked by` now lists M2-I3-01, M2-I3-02, M2-I3-03, which is fully symmetric with the
`Blocks` fields of those upstream issues. The iteration is well-scoped, cleanly anchored to
the proposal at a real commit SHA, and covers 100% of its goal. The only standing concern is
the one that the rationale exists to cover — every issue sits below the PMBOK 8/80 floor — and
per the escape-hatch rules that caps the verdict at `pass-with-concerns` rather than clearing
to `pass`. No blocking defects remain.

## Goal Coverage

The goal decomposes into four deliverables, each mapped to exactly one issue with no gaps or
overlaps (100% rule holds):

- Dev-only, hash-pinned `dspy`/`litellm` group → **M2-I3-01**
- DSPy reproduces the benchmark `route_score` offline → **M2-I3-02** (throwaway spike)
- Typed routing `dspy.Signature` exists → **M2-I3-03**
- Shared `route_metric` (same scorer as M1 P1.3) exists → **M2-I3-04**

The goal reads "reproduces … offline **and** the typed Signature + shared route_metric +
dev-only group **exist**." The offline-reproduction obligation is discharged by the spike
(02); the Signature/metric/group need only exist. That is satisfied.

One disclosed scope nuance (not a gap): the goal phrase "proven to sit outside the runtime
image path" is only partially in scope here — M2-I3-01 explicitly defers the P6.3
runtime-purity *verification* to M3 and commits only to dev-scoping the group at creation. This
is correct sequencing (the invariant cannot be verified until the runtime image build in M3)
and is stated plainly in the issue, so it is not a coverage defect. A second minor nuance: the
*productionizable* Signature (03) + metric (04) are not themselves re-validated against
`route_score` inside this iteration — only the throwaway spike (02) proves reproduction. That is
consistent with the goal wording ("exist"), with end-to-end optimizer validation landing in M3.

## Issue Quality

Strong. Every issue states a concrete deliverable, an explicit acceptance signal, and
SHA-anchored source references. Specifics that make these implementable without ambiguity:

- **M2-I3-01** — names the exact pin (`litellm<=1.82.6`), the mechanism (`uv add --group dev`),
  the audit step (`uv pip tree`), and the deliverable (dev group in lockfile + recorded audit).
- **M2-I3-02** — bounds the spike location (`…/spikes/`), the providers (Ollama + Anthropic),
  the corpus (M1), and the pass signal (zero-shot-vs-benchmark comparison number).
- **M2-I3-03** — spells out the Signature fields and the `tool` `Literal` set verbatim, and the
  CoT-skip-under-3B rule.
- **M2-I3-04** — specifies the dual return contract (weighted float when `trace is None`, bool
  when bootstrapping) and the hard constraint that it reuse the M1 P1.3 scorer, not
  reimplement it.

No issue needs additional detail to start.

## Dependency Analysis

The declared graph is a linear chain with explicit transitive edges:

- M2-I3-01 → {02, 03, 04}
- M2-I3-02 → {03, 04}; blocked by {01, M1 prereq}
- M2-I3-03 → {04}; blocked by {01, 02}
- M2-I3-04 → ∅ (consumed by M3); blocked by {01, 02, 03}

**Symmetry (re-verified for Round 2):** every `Blocks` edge has its matching `Blocked by`
counterpart and vice-versa. In particular the Round 1 defect is closed — 01→04, 02→04, 03→04 all
now have the reciprocal `Blocked by` entry on M2-I3-04. No mismatch remains.

**Cycles:** none. Topological order is 01 → 02 → 03 → 04.

**Observations (non-blocking):** the transitive edges are stated explicitly (e.g., 04 lists 01
even though 01 already blocks 03 which blocks 04). This is redundant but harmless and is in fact
what makes the graph pass a strict bidirectional-symmetry check, so keep it. Two edges are
knowledge/sequencing dependencies rather than hard code coupling — 03→02 (the productionizable
Signature is *informed by* the throwaway spike but does not import it) and 04→02 (`route_metric`
reuses the M1 scorer, not the spike). They are fine to declare for a solo-sequential lane; see
Ordering for the parallelism note.

## Effort Assessment

Total ~18h = 1×S (3h) + 3×M (5h). Every issue carries an estimate (INVEST Estimable satisfied),
and each label is consistent with the printed legend (S = 1–4h, M = 4–8h).

- **M2-I3-01 (S, 3h)** — add group, pin, audit tree. Reasonable, arguably generous.
- **M2-I3-02 (M, 5h)** — mildly optimistic: wiring `dspy.LM` at two providers and matching a
  benchmark number can overrun. Bounded acceptably because it is an explicitly throwaway spike;
  if it slips, it slips inside its own de-risking budget.
- **M2-I3-03 (M, 5h)** — reasonable for a bounded typed Signature.
- **M2-I3-04 (M, 5h)** — reasonable, given it reuses (not rebuilds) the M1 scorer.

All four are below the 8h floor — handled under Sizing (dimension 12) via the rationale, not
re-litigated here.

## Ordering

The dependency chain implies the correct and only sensible solo order: 01 → 02 → 03 → 04.
Parallelism is *available but unnecessary*: 04 depends on the M1 scorer and 01 (not really on the
spike), so it could begin as soon as 01 lands, overlapping 02/03. For a solo dev + Claude the
sequential order is fine and lower-risk; no reordering required.

## Risks

1. **Spike fails to reproduce `route_score`** — this is the core bet, which is precisely why 02
   exists first (fail fast, before any production-shaped change). Acceptable, and correctly
   front-loaded.
2. **`route_metric` drift from M1 P1.3** — a parallel reimplementation would silently break
   cross-baseline comparability. Mitigated by 04's explicit "same scorer, not a reimplementation"
   constraint; worth a test asserting parity (see Missing Issues).
3. **Runtime-purity leak undetected until M3** — the dev-only group is dev-scoped at creation but
   the P6.3 CI invariant is not enforced here. Disclosed and sequenced deliberately; residual
   risk is a late-caught leak, low given the pin + audit in 01.
4. **Two-provider `dspy.LM` wiring friction** (Ollama + Anthropic) — a plausible source of the
   02 overrun noted above.
5. **M1 prerequisite** — the whole iteration is blocked-by M1's corpus + P1.3 scorer; captured in
   Prerequisites and in 02's `Blocked by`.

## Missing Issues

No obvious *required* issue is absent; the four cover the goal at 100%. Two soft observations:

- A **parity test** asserting `route_metric` == M1 P1.3 scorer would harden Risk 2. It is
  reasonably read as inside 04's deliverable, so this is optional, not a missing issue.
- **Corpus → `dspy.Example` adaptation** for the spike is implied work not called out separately;
  at this scale it folds naturally into 02. Fine to leave implicit.

## OQ Bidirectional Linkage Check

`oq_files_referenced`: **none**. Every issue in this iteration has `Open Questions: —`.

Reverse check against the OQ index: no active/resolved/deferred OQ lists any `M2-I3-*` issue in
its `Blocks` — OQ-001 → M1-I1-02/03, OQ-002 → M3-I2-05, OQ-003 → M1-I3-04/05, OQ-005 →
M2-I2-01/02 (Iteration 2, not this one). Therefore the linkage check is **vacuously satisfied**:
no issue claims an OQ that fails to list it, and no OQ claims an issue in this iteration that
fails to reference it. **No mismatch. Pass.**

## Label Compliance

All labels resolve against `labels.md`:

- M2-I3-01: `supply-chain`, `configuration`, `dspy`, `security` — all present.
- M2-I3-02: `dspy`, `eval-harness`, `routing` — all present.
- M2-I3-03: `dspy`, `routing`, `python` — all present.
- M2-I3-04: `dspy`, `eval-harness`, `python` — all present.

No unknown labels.

## Issue ID Integrity

`M2-I3-01 … M2-I3-04` — four IDs, all unique, all conforming to `M<X>-I<N>-<seq>`. No collisions,
no format errors.

## Sizing Assessment

- **Issue count:** 4. Above the hard `< 3` under-decomposition signal and within the stated team
  context (solo dev + Claude, ~4–8 issues/iteration). Slightly under the generic 6–10 band but
  does **not** trip the `< 3` warn. Pass.
- **Granularity outliers:** **all four issues < 8h** (3h, 5h, 5h, 5h) — a Section 1 hard signal
  (`< 8h` → merge candidate) fires on every issue. This is the governing finding; it is covered
  by the `sizing-rationale:` (below), which under §3 review-behavior caps the verdict at
  `pass-with-concerns`.
- **Vertical slicing:** pass. "DSPy Offline Foundation" names a delivered capability (a working
  offline lane that reproduces the benchmark score plus reusable Signature/metric/dep-group), not
  a pure architectural layer. The mild "Foundation" framing is acceptable because the deliverables
  are proven artifacts, not scaffolding, and the spike (02) is the vertical proof-of-outcome.
- **Noun test:** pass. 01 "dependency group", 02 "spike" (explicit spike exception anyway), 03
  "Signature", 04 "scorer" — all outcome/noun-named; no verb-named non-spike issues.
- **`sizing-rationale:` entries present:** one, in frontmatter — **plausible**. It correctly
  invokes the §3 escape hatch and its quantitative claims check out: iteration total ~18h ≈ one
  8/80 work package; the one-third-capacity cap = 6h and the largest issue (5h) is under it; the
  four seams (dev-deps / offline-spike / Signature / route-metric) are genuinely distinct
  independently-reviewable outcomes where merging would blur the boundaries; hours reflect
  solo-dev + Claude assistance. Disposition: **plausible** → verdict ceiling `pass-with-concerns`.
  Minor: the rationale's supporting cross-reference ("documented in the M3-I1 iteration and the
  sibling prop-langgraph-0513 tree") is unanchored (no path/SHA); see Documentation References.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** no — **not required**. The iteration touches DSPy,
  dependency management, and supply-chain, none of which are the subsystems the SOP flags as
  demanding a standards preamble (TLS, ingress, secrets, CNPG, observability). Per-issue anchoring
  is thorough, so a consolidating preamble is a nice-to-have, not an obligation.
- **Reference inventory:** ~13 references total — **12 anchored, 1 unanchored**. All per-issue
  proposal and code references use the full anchored form
  `github.inl.gov:SMART/malcolm@4290f3e9:<path>:<lines>`; the `…:Lnnn` shorthands inherit the same
  SHA-anchored proposal base. The single unanchored reference is inside the `sizing-rationale:`
  ("documented in the M3-I1 iteration and the sibling prop-langgraph-0513 tree" — no path/SHA).
- **Unanchored references requiring revision:** none blocking. The one unanchored reference sits
  in a frontmatter rationale (not a per-issue "MUST use" binding decision), so per §15 it is a
  soft note, not a `pass-with-concerns` trigger on its own.
- **High-impact spot-check results (verified at SHA 4290f3e9):**
  - Commit `4290f3e9` exists ("test(bench): averaged size + quant sweep results (162 runs)"). **PASS**
  - Proposal `L305-L312` (P4.1/D0 offline spike) — matches 01/02 verbatim. **PASS**
  - Proposal `L314-L320` (P4.2/D1 Signature + `route_metric` float/bool + skip-CoT-<3B) — matches
    03/04. **PASS**
  - Proposal `L203-L207` (P1.3 "same scorer", replacing boolean `has_params`) — resolves. **PASS**
  - `api/project/ai/tests/benchmark_models.py:432` — the `has_params = bool(sel.params)` line is
    exactly here. **PASS**
  - Proposal `L153` (dev-dep-group constraint: hash-pinned, `litellm<=1.82.6`, never in runtime
    image) and `L500` (LiteLLM supply-chain risk row) — both resolve. **PASS**
- **Missing standard references:** none. The subsystems touched do not carry SOP-flagged
  documented standards that the iteration failed to cite.

## Recommendations

All items below are optional polish; none block execution.

1. **(Optional)** Anchor the `sizing-rationale:` cross-reference — replace "documented in the
   M3-I1 iteration and the sibling prop-langgraph-0513 tree" with a repo-relative path (or note
   that it is an intra-plan scale convention) so the scale-convention claim is traceable rather
   than asserted.
2. **(Optional)** In M2-I3-04, state that its deliverable includes a parity assertion that
   `route_metric` matches the M1 P1.3 scorer (hardens Risk 2 / cross-baseline comparability).
3. **(Optional)** If convenient, add a one-line iteration-level "Documentation references
   consulted during planning" preamble consolidating the `@4290f3e9` proposal anchor — the
   per-issue anchoring is already strong, so this is cosmetic.
4. **Acknowledge and proceed:** the sub-8h granularity across all four issues is accepted under
   the plausible `sizing-rationale:`; no split/merge action is required.
