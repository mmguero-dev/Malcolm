---
title: "Review: Iteration 1 — Sampling Controls and Strategy Bakeoff"
type: note
permalink: prop-dspy-route-0709/planning/m2-tune/review-iteration-1-sampling-controls-and-strategy-bakeoff
tags: [planning-review, iteration-review, milestone-2]
---

# Review: Iteration 1 — Sampling Controls and Strategy Bakeoff

**Milestone:** M2 — tune
**Reviewed:** 2026-07-09
**Round:** 1
**Verdict:** needs-revision
**Superseded by:** review-iteration-1-sampling-controls-and-strategy-bakeoff.md (round 2, 2026-07-09)

## Summary

This is a strong, well-anchored iteration: five outcome-named issues cover the
goal cleanly, dependencies are reciprocal and acyclic, labels and IDs are clean,
and every documentation reference is SHA-pinned and (spot-checked) resolves. The
**sole blocker** is mechanical and cheap: all five issues are estimated below the
PMBOK 8h floor (2–7h) and the iteration carries no `sizing-rationale:` — a
sizing-heuristics § 1 hard signal that the reviewer verdict rules make a required
`needs-revision`. The fix is one frontmatter line mirroring the sibling
`M3-I1` iteration, which already documents exactly this sub-8h convention.

## Goal Coverage

Iteration goal: *routing generation params (`temperature`/`seed`/`structured_output`)
are tunable via the model card + factory, and the best safety strategy per model
is known (single-vs-two-step-vs-router bakeoff).*

Coverage maps completely:

- **temperature/seed tunable via card** → M2-I1-01 (schema fields) + M2-I1-02
  (factory pass-through across Ollama / Anthropic / OpenAI-compat).
- **`structured_output` honored** → M2-I1-03 (wires the loaded-but-ignored field
  into `build_chat_model`).
- **best strategy per model known** → M2-I1-05 (three-arm bakeoff), fed by
  M2-I1-04 (temperature-variance sweep + near-temp-0 baseline).

No critical gap. Two minor scoping nuances worth noting (not blockers):

1. M2-I1-03 scopes `structured_output` honoring to the `with_structured_output`
   transport used by the `safety_single` path. The two-step path
   (`_safety_two_step_impl`) also emits structured output; the issue does not say
   whether the card field governs that path too. If the intent is "card-driven
   everywhere," state it; if single-path-only is deliberate, a one-line scope note
   would close the ambiguity.
2. The goal word "honored" is validated at two levels — construction-time
   (M2-I1-02 asserts params reach the client) and behaviorally (M2-I1-04 measures
   variance). That is good layering; just confirm the near-temp-0 default is
   actually written back onto the ~28 `*.yml` cards (M2-I1-04 says it is —
   "the applied near-temp-0 default").

## Issue Quality

Uniformly high. Descriptions carry exact `file:Lx-Ly` anchors, name the seam they
touch, and state the test obligation (M2-I1-02: "Cover each branch with a
construction test asserting the params reach the client"). Two small quality
notes:

- **M2-I1-01 — `__slots__` gotcha (implementation detail):** `ModelDef` uses
  `__slots__` (`catalog.py:L40-L42`), so adding `temperature`/`seed` requires
  extending `__slots__` as well or attribute assignment raises `AttributeError`.
  This is discoverable from the cited L37–L53 range but is not called out; a
  half-sentence would prevent a stumble.
- **M2-I1-05 — mild open-endedness:** "add a minimal harness variant if one does
  not already exist" leaves the third-arm (router-then-params) scope conditional.
  Bounded enough for an M, but a spike-style "confirm arm exists, else build thin
  variant" phrasing would make the estimate firmer.

## Dependency Analysis

Reciprocal and acyclic. Verified both directions:

- 01 → 02 (02 blocked-by 01 ✓); 01 → 03 (03 blocked-by 01 ✓)
- 02 blocked-by 01 ✓; 02 → 03 (03 blocked-by 02 ✓), 02 → 04 (04 blocked-by 02 ✓),
  02 → 05 (05 blocked-by 02 ✓), 02 → M2-I2-01 (forward ref to iteration 2 — not
  verifiable in this file, but plausible: N-sample self-consistency needs the
  temperature control 02 lands)
- 03 blocked-by 01, 02 ✓✓; blocks nothing ✓ (leaf)
- 04 blocked-by 02 + M1 ✓; 04 → 05 (05 blocked-by 04 ✓)
- 05 blocked-by 02, 04, M1 ✓✓✓; feeds M3 (out-of-iteration) ✓

No cycles. The `M1 (harness — milestone prereq)` markers on 04/05 are correct and
consistent with the Prerequisites block (M2 blocked-by M1). One observation, not a
defect: 03 is serialized behind 02 largely because both edit `build_chat_model`;
that is a defensible file-level serialization rather than a true logical
dependency (see Ordering).

## Effort Assessment

Header reconciles exactly: 2+5+2+5+7 = 21h; composition "2×S + 3×M" matches
(01=S, 03=S; 02=M, 04=M, 05=M). Within the project's own compressed scale the
estimates are internally consistent and reasonable. Two mild optimism risks:

- **M2-I1-04 (M/5h)** and **M2-I1-05 (M/7h)** both drive the M1 harness across a
  model spectrum. If "effort" is hands-on-keyboard the numbers are fine; if
  local-model rollout wall-clock is being counted, sweeps/bakeoffs across the
  spectrum can dominate and push these toward the top of M. Flag as watch-items,
  not revisions.

(The fact that every estimate is < 8h is treated under Sizing, dimension 12 —
that is the blocking finding, distinct from per-estimate reasonableness.)

## Ordering

The DAG implies a clean schedule with real parallelism:

```
01 ─┬─► 02 ─┬─► 03            (leaf)
    │       ├─► 04 ─► 05      (04, 05 also gated on M1)
    │       └─► 05
```

- After 02, **03 ‖ 04** can run concurrently (03 is independent of 04/05).
- **01 → 02 → 03 are pure code changes with no M1 dependency** — they can start
  immediately, before M1 (measure) finishes. Only 04/05 (the measurement work)
  are gated on the M1 harness/corpus. This is a favorable property; consider
  stating it explicitly so the executor front-loads 01–03 during any M1 tail.

## Risks

1. **M1 slip cascades into the deliverable.** The two issues that produce the
   iteration's headline artifacts (variance report, strategy bakeoff) both
   hard-depend on M1. If M1 slips, 01–03 still land but the measurable outcomes
   do not. Acknowledged via the milestone-prereq markers; no mitigation stated.
2. **Cross-repo substrate ownership.** `ModelDef` + loader are owned by the
   sibling `prop-langgraph-0513`. M2-I1-01 correctly constrains itself to
   additive optional fields with safe defaults, but concurrent changes to
   `ModelDef` in that initiative could conflict. Coordination risk is real and
   already flagged in the issue Notes.
3. **Provider param-support asymmetry (seed on Anthropic).** M2-I1-02 says
   "thread `temperature`/`seed` … into all three provider branches," but the
   Anthropic Messages API has no `seed` knob (determinism is best-effort). The
   proposal itself (L270–L276) is careful — it lists `num_predict`/`temperature`
   only for Ollama and does not claim `seed` for Anthropic. The issue text
   slightly overreaches; the branch should gracefully no-op `seed` for Anthropic,
   and the per-branch construction test should hold provider-conditional
   expectations (do not assert a `seed` kwarg reaches `ChatAnthropic`). Worth a
   one-line clarification in M2-I1-02.
4. **Near-temp-0 vs N-sample tension.** Well-managed: M2-I1-04 explicitly surfaces
   the conflict with iteration 2's self-consistency sampling and defers it to
   OQ-005 / M2-I2-02. No action needed.

## Missing Issues

No critical omissions. Candidates considered and judged already-covered or
non-blocking: applying the near-temp-0 default to the `*.yml` cards (folded into
M2-I1-04); any harness extension needed for the sweep/bakeoff (implicitly inside
04/05); a card-schema doc update (minor, foldable). The 100%-rule coverage of the
iteration goal is satisfied.

## OQ Bidirectional Linkage Check

**MANDATORY CHECK — PASS (no mismatch).**

- **Issue → OQ:** All five issues (M2-I1-01 … 05) have `Open Questions: —`. There
  are zero issue-side OQ references to reconcile.
- **OQ → issue:** The only M2 open question is **OQ-005** (confidence signal
  source). Its frontmatter is `blocks-issues: [M2-I2-01, M2-I2-02]` — both
  **iteration-2** issues; neither belongs to this iteration. No OQ claims to block
  any M2-I1 issue.
- **Prose mention checked:** M2-I1-04's Notes mention OQ-005 ("that trade-off is
  surfaced by OQ-005 and handled in M2-I2-02"). This is contextual, not a
  "blocks" assertion, and correctly does **not** appear in M2-I1-04's Open
  Questions field (OQ-005 blocks the iteration-2 issues, not the baseline-setting
  M2-I1-04). Consistent — not a linkage failure.

No linkage failure. This dimension does not force `needs-revision`.

## Label Compliance

All labels present in `labels.md`. Usage: `python` (01,02,03), `llm`
(01,02,03,04), `configuration` (01), `routing` (03,05), `testing` (04,05),
`eval-harness` (04,05). `python`/`llm`/`routing`/`eval-harness` are the
initiative-specific extensions; `testing`/`configuration` are generic. No unknown
labels. **Pass.**

## Issue ID Integrity

IDs `M2-I1-01` … `M2-I1-05` — all unique, all conform to `M<X>-I<N>-<seq>`. No
collisions, no format errors. **Pass.**

## Sizing Assessment

- **Issue count:** 5 (target for this team ~4–8 / iteration; § 1 warn band is
  < 3 or > 10). **Within target — pass.**
- **Granularity outliers (8/80):** **ALL FIVE issues are < 8h** — M2-I1-01 (2h),
  M2-I1-02 (5h), M2-I1-03 (2h), M2-I1-04 (5h), M2-I1-05 (7h). Per
  sizing-heuristics § 2 (8/80 rule) each is a merge candidate below the 8h floor.
  This is a § 1 **hard signal**. There is **no `sizing-rationale:`** in the
  iteration frontmatter → per the reviewer verdict rules this is a **required
  `needs-revision`**. (This is the only blocking finding in the review.)
- **Vertical slicing:** **Pass.** "Sampling Controls and Strategy Bakeoff" names
  outcomes (params honored end-to-end; best strategy known), not an architectural
  layer. It bundles two outcomes, but both are vertical, shippable, testable
  slices tied to the milestone goal — not a horizontal ("schema layer",
  "factory layer") split.
- **Noun test:** **Pass.** All issue names are outcome/noun-shaped: "fields",
  "pass-through", "field" (honored), "report + baseline", "bakeoff". No
  verb-named non-spike issues.
- **`sizing-rationale:` entries present:** **None — missing-but-required.** The
  fix is well-precedented: sibling `M3-I1` (`iteration-1-miprov2-baseline-optimizer.md`)
  carries a frontmatter `sizing-rationale:` that already articulates this exact
  convention — *"S-rated issues … sit below the strict PMBOK 8h floor cited in
  sizing-heuristics § 2; this is intentional and consistent across the
  initiative (mirrors M1-I1). Each is a coherent atomic work package that would
  lose reviewability if merged."* M2-I1 should carry an equivalent line. Note
  the initiative-wide inconsistency: M1 and M2 iterations all use the same
  compressed sub-8h scale but omit the rationale, whereas every M3/M4 iteration
  includes one — this iteration should be brought in line with the M3/M4
  practice (and, ideally, M1/M2 backfilled in a later pass).

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **No.** M2-I1 has no "Documentation
  references consulted during planning" section, whereas all three M3 iterations
  and the M4 iteration carry one. The iteration touches subsystems with
  documented cross-repo constraints (model-card schema owned by
  `prop-langgraph-0513`; provider portability; the `structured_output` /
  `ToolSelection` contract). Because the per-issue references are abundant and
  properly anchored (below), this is a **pass-with-concerns-level** gap, not an
  independent blocker — but it should be added for consistency with the M3/M4
  siblings.
- **Reference inventory:** ~14 references across Prerequisites + issue Notes —
  **all anchored (SHA-pinned `github.inl.gov:SMART/malcolm@4290f3e9:path:Lx-Ly`),
  0 unanchored.** No bare `docs/foo.md` paths, no unanchored "MUST use" /
  "established convention" phrases.
- **High-impact spot-check results (verified against commit `4290f3e9`):**
  - `catalog.py:L53` — "`structured_output` (default `'json'`)" → **PASS**, exact
    match (`self.structured_output = data.get('structured_output', 'json')`).
  - `factory.py:L30-L73` — "hard-wires only `num_predict`, passes no
    temperature/seed" → **PASS**, exact: Ollama branch sets only
    `num_predict=model_def.max_tokens`; Anthropic/OpenAI branches pass no
    temperature or seed.
  - `catalog.py:L37-L53` — "`ModelDef` and its accepted-key set" → **PASS**; L37
    is `class ModelDef`, `__slots__` + `__init__` fall inside the range (and
    confirm `temperature`/`seed` are genuinely absent today).
  - `safety.py:L745` — "`_safety_two_step_impl`" → **PASS**, exact (`def
    _safety_two_step_impl(`).
  - `safety.py:L811` — "Patch-15 shortcut-catalogue marker" → **PASS**, exact
    (`# M3 post-supersession Patch 15: use the same routing-shortcut catalogue`).
  - `safety.py:L613` — "the `with_structured_output(ToolSelection)` call this
    feeds" → **PASS with minor imprecision.** L613 is the `def
    _safety_single_impl(` line; the literal `with_structured_output(ToolSelection)`
    text is in that function's docstring at L618 and the executable transport is
    the shared helper at L309 (`model.with_structured_output(schema)`, fed
    `schema=ToolSelection`). Resolves to the correct function/region; consider
    tightening the anchor to L618 (or L309) for precision.
  - Proposal anchors L83-L85 (Goal 3), L149 (model-card cross-cutting
    constraint), L270-L276 (P3.1/R1), L286-L291 (P3.3/R3), L294-L297 (P3
    deliverables), L482-L486 (P3 blocked-by P1) — **all PASS**, quoted phrases
    match the cited revision verbatim.
- **Missing standard references:** None at the per-issue level — the model-card
  cross-cutting constraint (L149), the P3.1/P3.3 proposal seams, and the
  `prop-langgraph-0513` ownership boundary are all cited. The only gap is the
  absent standalone preamble noted above.

## Recommendations

1. **(BLOCKER — resolves the verdict) Add a `sizing-rationale:` to the iteration
   frontmatter.** All five issues sit below the 8/80 floor with no rationale,
   which fires a § 1 hard signal. Mirror the M3-I1 precedent, e.g.: *"Five issues,
   all below the strict PMBOK 8h floor cited in sizing-heuristics § 2 — this is
   the initiative's intentional compressed, Claude-assisted scale (consistent
   with M1/M2). Each is a coherent atomic work package (a schema seam, a
   provider-branch pass-through, a single-field wire-through, a variance sweep, a
   three-arm bakeoff) that would lose reviewability if merged. Vertical slice:
   params honored end-to-end + best strategy per model known — not a horizontal
   factory/harness layer."* This single line moves the verdict to `pass`.
2. **Add a "Documentation references consulted during planning" preamble** for
   consistency with the M3/M4 siblings (soft — pass-with-concerns level). Roll up
   the proposal P3.1/P3.3 anchors, the model-card cross-cutting constraint
   (L149), and the `prop-langgraph-0513` ownership boundary.
3. **M2-I1-02 — note the Anthropic `seed` asymmetry.** State that `seed` has no
   Anthropic equivalent, so the Anthropic branch no-ops it and the branch's
   construction test asserts provider-appropriate params only (no `seed` kwarg on
   `ChatAnthropic`).
4. **M2-I1-01 — call out the `__slots__` update** required to add
   `temperature`/`seed` to `ModelDef` (half a sentence prevents an
   `AttributeError` stumble).
5. **M2-I1-03 — clarify structured-output scope:** does the card field govern only
   the `safety_single` transport, or the two-step path as well?
6. **M2-I1-03 — tighten the `safety.py:L613` anchor** to L618 (docstring) or L309
   (executable `with_structured_output` call), which are the literal call sites.
7. **(Optional) M2-I1-05 — firm up the third-arm scope** ("confirm router-then-
   params harness arm exists, else build thin variant") so the M estimate is not
   conditional.
