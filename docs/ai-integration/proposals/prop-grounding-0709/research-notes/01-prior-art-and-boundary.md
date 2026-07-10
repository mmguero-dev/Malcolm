# Prior-Art & Boundary Summary — prop-grounding-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 2 (+ Phase 4 boundary seed)
**Date**: 2026-07-09
**Method**: boundary/overlap analysis of the DRAFT roadmap vs. the stable
`prop-dspy-route-0709` (proposal + its `research-notes/`, `audit-report.md`,
`supersession-patches.md`, and open-questions), plus the roadmap's own foundations
table.

## Headline verdict

**Warranted — partial overlap, one-directional and already-declared.** The roadmap
work this proposal formalizes (all of Initiative A — A1 + A2 + A3) is **not** superseded by
`prop-dspy-route-0709`; that proposal deliberately carved OUT everything here and
left explicit "owned by roadmap A1/A3" markers. What remains is coherent and
unclaimed. Proceed to Phase 3/4.

## Prior-art findings (per SOP verdict scheme)

| # | Finding | Where | Verdict |
|---|---|---|---|
| 1 | `prop-dspy-route-0709` owns the **eval-harness mechanics** (versioned corpus store, CI floor gate, `param_score`, routing-accuracy) + the **DSPy optimizer**. Explicitly excludes A1 RAG and the A3 matrix. | `dspy-optimized-routing-07-09-2026.md:43-64`, `:99-105`; scope-statement `:61-64` | **adjacent / partial** — A3 here *consumes* P1; must not rebuild |
| 2 | `prop-langgraph-0513` owns the **routing substrate** (`StateGraph`, `safety_*`, `ToolSelection`, `render_tool_prompt`, `fallback_chain`, `benchmark_models.py`). A1's retrieval tool registers on this surface. | `dspy:454-457` | **adjacent** — declare tool-registration boundary; no topology change |
| 3 | Roadmap A1 (tiered grounding RAG) — **entirely unformalized**; `prop-dspy-route-0709` excludes it (`R5 → roadmap A1`). | roadmap:32-45; dspy:57-58 | **clean** — owned here |
| 4 | Roadmap A3 residual (**model-fitness matrix + corpus-fitness eval**) — unformalized; dspy owns only the mechanics they run on. | roadmap:56-74; dspy:52-53,102 | **clean** — owned here, consumes P1 |
| 5 | Roadmap A2 (telemetry infra/dashboards/retention-PII) — unformalized as a workstream; dspy contributes only one *producer* (T6). | roadmap:47-54; dspy:251-256 | **clean** — owned here (M-A2); dspy T6 must align to A2's index |
| 6 | Seth's `llm-doc` corpus (cisagov/Malcolm#964) — first doc (`dashboards-reference.md`) drafted; fields + query-syntax + external sources planned. | roadmap:34,140,162 | **dependency** — cross-fork corpus contract |
| 7 | Seed eval corpus = M3 14-query benchmark (`tests/benchmark_models.py`); `prop-dspy-route-0709/P1` expands it to ≥200 examples. | roadmap:142; dspy:151,186-206 | **consume** — A3 reads the expanded corpus + `param_score` |

## Boundary line (Phase 4 seed — path:line cited)

- **vs `prop-dspy-route-0709`:** it owns *measuring/optimizing the routing decision*;
  this proposal owns *grounding the agent in the Malcolm corpus (A1)* and
  *evaluating corpus-shape & model fitness (A3)*. The A3 matrix **consumes**
  `prop-dspy-route-0709/P1` (`dspy:65` "P1 produces the harness the matrix runs on";
  resolution recorded `dspy:469`). One-directional: dspy already filed its A3
  supersession marker into the DRAFT.
- **vs `prop-langgraph-0513`:** it owns the substrate; A1 registers a retrieval tool
  and changes no node topology (`dspy:454-457`).
- **vs roadmap A2:** this proposal **owns** all of A2 (M-A2) — the
  `malcolm-ai-telemetry-*` index pattern + naming decision (OQ-003), the
  operator/introspection dashboards, the corpus-fitness closed loop, and
  retention/PII. `prop-dspy-route-0709`'s T6 routing-telemetry is a *producer* that
  must align to A2's pattern.

## Three live collision seams to declare (Phase 5 → Cross-cutting section)

1. **A3 matrix runs ON the DSPy P1 harness** — consume the corpus store, `param_score`,
   and eval store; do not fork them (`dspy:151`, `:469`).
2. **Telemetry index naming (now owned by M-A2)** — shipped indices use underscores
   (`malcolm_ai_traces-*`); roadmap A2 specced hyphens (`malcolm-ai-telemetry-*`);
   dspy T6 co-produces. **M-A2 makes the naming decision** (dspy OQ-003) that dspy
   T6 and every other producer align to; it must land before dspy T6 ships to avoid
   a rename (`audit-report.md:26`).
3. **Corpus-fitness-eval ownership** — roadmap A3 lists *two* evals; dspy took only
   the routing-accuracy one. The RAG-facing corpus-fitness eval was ambiguously
   owned between A1/A3 and dspy's routing corpus — **this proposal claims it** and
   keeps it distinct from `tests/eval/corpus/*.jsonl` (`dspy:186`).

## Open questions inherited from the roadmap

The roadmap deferred 5 OQs; `prop-dspy-route-0709` inherited two (OQ-001 corpus
authorship, OQ-003 index coupling) and **resolved none**. This proposal's territory:

| Roadmap OQ | Anchor | Disposition here |
|---|---|---|
| Test-corpus authorship model (A3) | roadmap:172 | **Shared with dspy OQ-001** — A3's corpus-fitness + matrix corpora need an authorship model; align with the dspy OQ, don't re-open |
| Telemetry index coupling (shared vs isolated) | roadmap:173 | **Owned here (M-A2)** — resolve dspy OQ-003 in this proposal; dspy T6 aligns |
| Specialist-taxonomy validation | roadmap:171 | Initiative B — out of scope |
| Demo cadence | roadmap:174 | Management/Initiative B — out of scope |
| **Telemetry retention & PII** | roadmap:175 | **Owned here (M-A2)** — design retention/redaction from day one; closes the roadmap gap |

## Incidental resolution to carry forward

`prop-dspy-route-0709` keeps `litellm` dev/eval-only and pinned (`<=1.82.6`), which
**answers the roadmap's deferred LiteLLM-security-vintage management ask**
(roadmap:141,163; `audit-report.md:21`). Any runtime LLM path this proposal adds
(e.g. an embedding model for Tier 1) must stay inside that runtime-purity invariant.

## Residual Phase 3 research slices (near-independent)

1. **Tier-aware RAG over OpenSearch** — kNN/vector vs lexical for `dashboards-reference.md`;
   embedding-model choice under the runtime-purity constraint; chunking of Seth's corpus.
2. **Tier 0 nav-index auto-generation** — YAML-registry generation from markdown +
   manual override-slot ergonomics; how it loads into the orchestrator prompt.
3. **Model-fitness benchmarking methodology** — quant tiers, hardware-class harness,
   how to render a defensible customer matrix on top of `prop-dspy-route-0709/P1`.
4. **Corpus-fitness eval design** — N corpus-format × M model design that yields an
   actionable "use this corpus shape for this model" signal feeding A1.
5. **A2 telemetry index & dashboard design** — `malcolm-ai-telemetry-*` schema, the
   hyphen-vs-underscore reconciliation (OQ-003), operator vs agent-introspection
   dashboard patterns on Malcolm's OpenSearch/Dashboards stack, and
   retention/redaction for incidental PII on customer deployments.
