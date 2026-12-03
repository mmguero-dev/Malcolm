**Superseded by:** the current review of the same name (round 2, after the Phase-7 OQ-resolution revision 2026-07-13).

---

---
title: "Review: Iteration 2 — Tiered Retrieval"
type: note
permalink: prop-grounding-0709/planning/m1-ground/review-iteration-2-tiered-retrieval
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 2 — Tiered Retrieval

**Milestone:** M1 — ground
**Reviewed:** 2026-07-10
**Round:** 1
**Verdict:** pass-with-concerns

## Summary

A tightly-scoped, exemplary iteration: the four-part goal (index mapping/topology,
embedder swap, hybrid Tier-1 + lazy Tier-2 retrieval, two `@tool`s + tier signal,
verified by tests) is cleanly covered by six well-decomposed, richly-anchored issues.
All hard checks pass — OQ bidirectional linkage is reciprocal, IDs are unique, labels
are valid, the graph is an acyclic DAG, and the scope boundary (no routing-topology
change; two tools into `_DIRECT_TOOLS`; `len==16→18` bump) is verified against the code
at the cited SHA. The `pass-with-concerns` is driven by the Section-1 sub-8h sizing
outlier (which carries a plausible, initiative-consistent `sizing-rationale:`, capping
the verdict at pass-with-concerns per Section 3) plus one redundant/unmirrored
dependency edge and a small tier-hit test gap.

## Goal Coverage

Full coverage, 100%-rule satisfied, no gaps:

- (a) index mapping + topology + `malcolm_knowledge` retirement → **M1-I2-01** (mapping/topology) + **M1-I2-03** (retire + `tier:field` fold-in + reindex).
- (b) embedder swap + forced reindex → **M1-I2-02** (swap) + **M1-I2-03** (reindex).
- (c) hybrid Tier-1 (BM25+kNN) + lazy Tier-2 + BM25 fallback → **M1-I2-04**.
- (d) two `@tool`s + tier-hit signal → **M1-I2-05**.
- verification (recall smoke, lazy-by-UUID, tool registration) → **M1-I2-06**.

No orphan goal clauses; no issue reaches outside the stated goal.

## Issue Quality

Uniformly high. Every issue has a concrete implementation target, names the exact
symbols/files it extends, cites anchored line ranges, and states the proposal
sub-phase it realizes. A developer with Claude assistance could execute each without
ambiguity. Notable: M1-I2-05 pre-identifies the `len(_DIRECT_TOOL_NAMES) == 16` count
invariant as a concrete finding and specifies the 16→18 bump — verified accurate
against the code (16 tools in the `_DIRECT_TOOLS` tuple at the cited SHA). One soft
gap: see Missing Issues re: asserting the `tier_hit` emission in tests.

## Dependency Analysis

Graph is a valid acyclic DAG; one bookkeeping asymmetry.

- 01→02 ↔ 02←01 ✓; 01→03 ↔ 03←01 ✓; 02→03 ↔ 03←02 ✓; 03→04 ↔ 04←03 ✓; 04→05 ↔ 05←04 ✓; 05→06 ↔ 06←05 ✓.
- **Asymmetry (concern):** M1-I2-01 declares `Blocks: … M1-I2-04`, but M1-I2-04 lists only `Blocked by: M1-I2-03` — the 01→04 forward edge is not mirrored. It is *transitively* satisfied (01→03→04), so the DAG is valid and execution order is unaffected; the direct edge is redundant. Reconcile by either dropping M1-I2-04 from M1-I2-01's Blocks (preferred — it's transitive) or adding M1-I2-01 to M1-I2-04's Blocked-by.
- **Cross-iteration (M1-I1):** the Prerequisites prose correctly models the soft dependency — M1-I1-01 (corpus contract) fixes the UUID keyspace this index is keyed on, but "retrieval can be developed in parallel … the index freeze depends on the corpus contract landing." M1-I1's side reciprocates in prose (M1-I1-01 Notes: "Iteration 2's index key … consume[s]" it). Consistent with the tree's convention of encoding cross-iteration soft deps as Prerequisites rather than hard Blocked-by edges. No defect; optionally formalize if strict symmetry is desired.
- No circular dependencies.

## Effort Assessment

`4×M (5–6h) + 2×S (3–4h)`, header states ≈28h — midpoint sum ≈29h, consistent. All
estimates are plausible for solo-dev + Claude-assisted execution given the "extend,
don't build" reuse (each issue extends an existing `rag.py`/`tools.py` idiom rather
than building net-new). The only genuinely net-new surface — the RRF/normalization
hybrid-fusion pipeline in M1-I2-04 — is correctly the one carrying the largest M
estimate and an explicit risk note (proposal L556). All issues sit below the 8/80
floor (see Sizing).

## Ordering

Natural pipeline: 01 → 02 → 03 → 04 → 05 → 06. Parallelism is inherently limited by the
build-up (mapping → embedder → ingest → retrieval → tools → tests). One optimization:
M1-I2-02 (embedder swap) is serialized after M1-I2-01, but both are ultimately driven
by OQ-001's dimension decision; once OQ-001 resolves, the embedder work could begin in
parallel with the mapping (the only true coupling is that the embedder output dim must
equal the mapping's `knn_vector` dimension — a shared constant, not a sequencing
constraint). Non-blocking.

## Risks

Well-surfaced by the plan. Primary risk is OQ-002: a flip from single-index to per-tier
changes the mapping and turns the Tier-2 `term uuid:X` fetch into a cross-index join —
acknowledged in Prerequisites. Secondary: embedder-swap-forces-reindex (cited L469) and
RRF being net-new over today's separate BM25/kNN paths (cited L556). Air-gap
bakeability of the new embedder is called out. The BM25-only fallback (existing
`method="text"` default) de-risks no-embedder field sites. Good risk posture.

## Missing Issues

No missing *issue*. One missing *test assertion*: the goal and M1-I2-05 make the
`tier_hit` signal the load-bearing seam for M2/P3 (corpus-fitness) and M3/P5
(telemetry), yet M1-I2-06's four cases (recall smoke, lazy-by-UUID, tool registration,
BM25 fallback) do not explicitly assert that each tool *emits which tier answered*.
Recommend adding a 5th assertion in M1-I2-06 covering tier-hit emission, since a silent
regression there would break two downstream milestones.

## OQ Bidirectional Linkage Check

All reciprocal — **PASS**:

- OQ-001 `blocks-issues: [M1-I2-01, M1-I2-02]` ↔ M1-I2-01 references OQ-001 (Open Questions + Blocked by) ✓; M1-I2-02 references OQ-001 (Open Questions + Blocked by) ✓.
- OQ-002 `blocks-issues: [M1-I2-01]` ↔ M1-I2-01 references OQ-002 (Open Questions + Blocked by) ✓.
- Reverse sweep: M1-I2-01 refs {OQ-001, OQ-002} — both list it ✓. M1-I2-02 refs {OQ-001} — listed ✓. M1-I2-03/04/05/06 reference no OQs — nothing to reconcile ✓.

No mismatches.

## Label Compliance

All labels resolve against `labels.md` — **PASS**. Used: `opensearch`, `grounding`,
`python` (generic/extension), `llm` (02), `integration` (05), `testing` (06). No unknown
labels.

## Issue ID Integrity

**PASS.** Six IDs M1-I2-01 … M1-I2-06, all unique, all conforming to `M<X>-I<N>-<seq>`.
No collisions with M1-I1-* (separate iteration namespace).

## Sizing Assessment

- Issue count: **6** (target 6–10 absent team sizing) — within range at the low end; not `< 3`, not `> 10`. PASS.
- Granularity outliers: **all six** issues are below the 8/80 lower bound (S = 3–4h, M = 5–6h). Section-1 hard signal (`< 8h`) fires.
- Vertical slicing: PASS at the iteration level — "Tiered Retrieval" names an outcome (operational tiered grounding retrieval + tools + tests), not an architectural layer. The internal decomposition is pipeline-shaped, which the `sizing-rationale:` explicitly defends as distinct reviewable seams (mapping / embedder / ingest / retrieval / tool-surface / test).
- Noun test: PASS — all issue names are artifact/outcome nouns (index mapping, embedder swap, ingest & reindex migration, retrieval, `@tool`s + signal, test suite). No verb-named non-spikes.
- `sizing-rationale:` present: **YES** — disposition **plausible**. It matches the iteration-1 rationale and the sibling prop-dspy-route-0709 M1/M3-I1 convention verbatim in spirit: the whole iteration totals ~28h (≈ one 8/80 work package), each issue is an independently-reviewable seam, and no issue exceeds the ⅓-capacity cap (⅓ × 28h ≈ 9.3h; max issue = 6h ✓). Per Section 3, a Section-1 violation with a plausible rationale caps the verdict at **pass-with-concerns** (cannot be a clean `pass`).

## Documentation References (v1.1+)

- Iteration-level preamble present: **yes** — "Cross-cutting doc references (form-at-time-of-reference)", 7 anchored refs.
- Reference inventory: ~30 references across the preamble + per-issue Notes — **all anchored, 0 unanchored**. Every in-repo ref uses the `github.inl.gov:SMART/malcolm@89b4dc56:<path>:L…` format (SHA-pinned); proposal refs likewise SHA-pinned with line ranges.
- Unanchored references requiring revision: **none**.
- High-impact spot-check results (all against SHA `89b4dc56`):
  - `agent/tools.py:L637-L640` — `len(_DIRECT_TOOL_NAMES) == 16` invariant present; `_DIRECT_TOOLS` tuple (L618-L635) contains exactly 16 tools → 16→18 bump claim **verified**. PASS.
  - `agent/tools.py:L252-L275` — `@tool("opensearch:search")` registration idiom present. PASS.
  - `rag.py:L20-L21` — `_EMBED_DIM = 4096`; `rag.py:L60-L67` — `knn_vector` with `space_type: "l2"`, hnsw, lucene. PASS.
  - `connections.py:L56` — `OLLAMA_EMBED_MODEL` defaults to `llama3.1:8b`. PASS.
  - `Dockerfiles/opensearch.Dockerfile:L1` — `opensearchproject/opensearch:3.5.0` (3.x → hybrid RRF available). PASS.
  - Proposal `L433` (boundary) — "Routing substrate / prompt surface … prop-langgraph-0513 (render_tool_prompt, tool surface) … Preserve contract; **no topology change**." Confirms the scope boundary exactly. PASS.
- Missing standard references: **none** — the subsystems touched (rag.py k-NN, OpenSearch image, `_DIRECT_TOOLS` surface) are all covered by the preamble/Notes.
- Note (not a defect): the proposal at L261 names `build_all_tools`, but the actual factory is `build_direct_tools`; the iteration correctly uses `build_direct_tools` throughout — it silently corrected the proposal's stale symbol name.

## Recommendations

1. **M1-I2-01 / M1-I2-04 dependency edge (concern):** reconcile the asymmetry — drop `M1-I2-04` from M1-I2-01's `Blocks` (it is transitively implied via M1-I2-03), or add `M1-I2-01` to M1-I2-04's `Blocked by`. Prefer the former.
2. **M1-I2-06 (soft gap):** add a fifth test case asserting each grounding `@tool` emits the `tier_hit` signal, since that seam is what M2/P3 and M3/P5 depend on and no current case guards it.
3. **Ordering (optional):** note in M1-I2-02 that the embedder swap can proceed in parallel with M1-I2-01 once OQ-001 resolves (shared dimension constant, not a hard sequence).
4. **No action required** on sizing — the sub-8h estimates are a deliberate, initiative-consistent convention with a plausible `sizing-rationale:`; this correctly caps the verdict at `pass-with-concerns` and needs no revision.