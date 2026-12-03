---
title: Milestone Index — prop-grounding-0709-grounding-telemetry-fitness
type: note
permalink: prop-grounding-0709/planning/milestone-index
sop-version: 1.3
initiative: prop-grounding-0709-grounding-telemetry-fitness
proposal: docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md
last-updated: 2026-07-17
---

# Milestone Index — Grounding RAG, Telemetry & Model-Fitness (prop-grounding-0709)

Master status dashboard. Sourced from the stable proposal at
`docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md` (~18–22d
across P1–P5, three milestones = roadmap Initiative A minus the eval-harness
mechanics already owned by `prop-dspy-route-0709`).

## Status lifecycle

`not-started` → `in-progress` → `cycles-defined` → `reviews-complete` → `ready`
(or `ready-with-override`)

## Milestones

| ID | Name | Goal | Dependencies | Status | Folder |
|----|------|------|--------------|--------|--------|
| M1 | ground | Tiered grounding retrieval operational: a build-time Tier-0 nav-index (auto-generated from the corpus + UUID-keyed override merge) injected into `render_tool_prompt` under a token budget; `rag.py` extended to a `malcolm-ai-grounding` index (`tier`/`uuid` fields) with hybrid BM25+kNN Tier-1, lazy-by-UUID Tier-2, and a dedicated small Ollama embedder; and two `@tool`s (`grounding:search_dashboards`, `grounding:get_dashboard_detail`) returning UUID+rationale and emitting a tier-hit signal. (P1+P2, ~6–8d) | — (needs cisagov#964 corpus to *complete*) | ready | [M1-ground/](M1-ground/) |
| M2 | evaluate | Corpus-fitness eval + model-fitness matrix operational: a judge-free N-format × M-model corpus-fitness eval scoring grounding correctness by dashboard-UUID qrels (recall@k/MRR/nDCG + citation exact-match) that names the best Tier-1 corpus shape per model-class, and a customer-facing model × quant × hardware fitness matrix with disclosed CIs and per-class recommendation — **both consuming `prop-dspy-route-0709/P1`** (corpus store, `route_metric`, CI floor), not rebuilding it. (P3+P4, ~7–9d) | M1; **cross-proposal: `prop-dspy-route-0709/P1`** | ready | [M2-evaluate/](M2-evaluate/) |
| M3 | observe | Agent telemetry operational: a `malcolm_ai_telemetry-*` fact-table index (rollover + ISM), a producer drain from the deferred audit-middleware write, operator + agent-introspection dashboard bundles shipped via the saved-object pipeline, and retention/PII (ISM + write-time `_redact_params` + query hashing). Resolves the **roadmap/proposal OQ-003** telemetry-index-**naming** decision (`malcolm_ai_telemetry-*` underscore) — NB distinct from this plan tree's OQ-003 (Tier-0 grouping); the coupling half of the roadmap OQ-003 is this tree's OQ-006. (P5, ~3–4d) | — (parallel-safe with M1; soft: corpus-fitness closed loop consumes M1+M2 signals) | ready | [M3-observe/](M3-observe/) |

**Total**: ~18–22d aggregate across M1–M3 (P1–P5). No stretch milestone (the proposal
has no stretch phase; Initiative B is a separate future proposal).

> **Execution progress (2026-07-17, `langchain-poc @ e85ddd7b`, pushed origin+rlyeh, all 3 hosts synced):**
> the `Status` column above is the **planning** status (terminal `ready`). **Execution: M1 COMPLETE +
> live-verified. M2 COMPLETE — both iterations executed, live-swept and fast-forwarded.** M2-I1
> (corpus-fitness eval) → A1 answer: adopt the `verbose` Tier-1 shape. **M2-I2 (model-fitness matrix)
> executed R1→R3 + Phase 3: 18 cells × 39 held-out records × 3 runs = 2106 live invocations, 0 errors;
> 18 docs in `malcolm_ai_benchmarks-model_fitness-000001` (independently verified). Result: phi4 wins
> routing at every quant (0.923 / 0.897 / 0.846) then a cliff to 0.256–0.590 — fp16→q4 costs no
> measurable routing accuracy and buys 2.8× throughput.** The spec's `argmax route_score` was
> deliberately **not** shipped (at n=39 the paired bootstrap cannot resolve gaps under ~4 records); the
> non-dominated set ships instead. **Phase 3 caught 2 defects the hermetic suite structurally could
> not** — a fabricated 24 GiB class budget (real: 49140 MiB; the M2-I1 OOM was vLLM contention, not
> capacity) and a CLI that never wired `telemetry_fn`. ~~**Remaining: M3 (observe).**~~ Per-iteration detail
> in the iteration files' Execution-outcome bullets.

> **⭐ INITIATIVE COMPLETE — M3 IS DONE (updated 2026-07-20).** **M1, M2 and M3 have all been
> executed, live-verified on rlyeh, and fast-forwarded onto `langchain-poc`.** Nothing in M1–M3
> remains open.
>
> **M3 (observe) — COMPLETE.** Both iterations executed; milestone acceptance suite
> `api/project/ai/tests/` = **1548 passed / 18 skipped / 1 xfailed** at the hermetic close
> (`2b9a4a9e`), ~250 net-new M3 tests (145 in M3-I1, ~106 in M3-I2); the 1 xfail is M3-I2-01's
> disclosed nested-redaction hole. **Phase 3 (live verification on rlyeh) RAN IN FULL** via a
> complete stack teardown + rebuild with the OpenSearch index data wiped — a genuine from-scratch
> test — and, as on every prior Phase 3 in this fork, **caught a real defect the hermetic suite
> structurally could not**: `b3df022b`, `connections.OPENSEARCH_AUTH` never read the curlrc, so
> every telemetry `_bulk` write authenticated as `admin/admin` and 401'd silently. Blast radius
> was **wider than M3 and pre-existing** — the legacy `audit.py` writer had been failing silently
> since it shipped. LIVE-1 through LIVE-4 PASS; grounding rebuilt from zero to 6546 docs matching
> M1-I2 exactly; the corpus-fitness **closed loop proven live** via `telemetry:query_history`
> against real drained rows.
>
> **⭐ `tier_hit` — the one item Phase 3 left live-unproven — is now LIVE-PROVEN (2026-07-20).**
> Phase 3 reported LIVE-5 as PARTIAL because `tier_hit` never populated, and **mis-attributed that
> to the fast-path router**. The true cause was a substrate defect in the sibling
> `prop-langgraph-0513`: `_tool_executor` was sync while all 19 `@tool`s are async, so it could
> execute **no tool at all** (compounded by `ToolManifest.resolve()` having zero callers and by a
> 34→20 registry degradation). Fixed and live-verified 2026-07-20 in `ecbddbef` + `581ac14f`:
> `{"outcome":"success","node_name":"tool_executor","tier_hit":"1","duration_ms":1037}`.
> **This CLOSES the OQ-007 runtime mirror** and makes A1's grounding retrieval `@tool`s reachable
> at agent runtime. Corrected record: `M3-observe/iteration-2-dashboards-and-retention.md` (LIVE-5)
> and `M3-observe/phase-3-runbook.md` (addendum superseded).
>
> **Still deferred (non-blocking, explicitly accepted):** the aged ISM rollover→delete walk on a
> smoke prefix; a browser render of both dashboards (aggregations were verified programmatically);
> and `model_id`/`route_confidence` population, which awaits routine non-fast-path `/ask` traffic.
> **Both blocking OQs (OQ-006, OQ-007) were resolved 2026-07-13**, clearing M3's mandatory-gate
> review verdict from `needs-iteration-revision` to `ready`.

## Iteration breakdown (Phase 4 — 2026-07-09)

**6 iterations, 34 issues** (IDs verified globally unique). M1 gained **M1-I1-07**
(corpus vendoring + UUID reconciliation) in Phase 7 from the OQ-004 resolution.

| Milestone | Iterations | Issues | Iteration files |
|---|---|---|---|
| M1 ground | 2 | 13 | grounding-corpus-and-tier0 (7) · tiered-retrieval (6) |
| M2 evaluate | 2 | 11 | corpus-fitness-eval (6) · model-fitness-matrix (5) |
| M3 observe | 2 | 10 | telemetry-index-and-producer (5) · dashboards-and-retention (5) |

### Effort reconciliation (Phase 4 finding)

Per-issue granular sums land **near** the proposal's compressed phase estimates (the
"extend, don't build" thesis kept the granular decomposition from ballooning):

| Milestone | Proposal (compressed) | Phase-4 granular sum |
|---|---|---|
| M1 | ~6–8d (P1+P2) | ~57h (~7d, incl. M1-I1-07 vendoring) |
| M2 | ~7–9d (P3+P4) | ~44h (~5.5d) |
| M3 | ~3–4d (P5) | ~34–43h (~4–5d) |

**Disposition**: granular ≈ proposal (unlike the sibling dspy tree where granular ran
higher) — the substrate reuse is why. Recalibrate after M1-I1 executes. Not a blocker.

### Phase-4 concrete findings surfaced by the planners (for execution)

- **M1-I2**: `_DIRECT_TOOL_NAMES` hardcodes a `len(...) == 16` test invariant
  (`agent/tools.py:637-640`) — adding the two grounding tools requires bumping it to 18.
- **M3-I1**: shipped telemetry writes to `{prefix}-000001` with "no ISM rollover yet"
  (`agent/tracing.py:364-380`) — the rollover write-alias + ISM policy are genuinely net-new.

## Phase → milestone mapping

| Phase | Effort | Tier | Milestone |
|---|---|---|---|
| P1 (Grounding corpus + Tier 0) | ~3–4d | 1 | M1 |
| P2 (Tiered retrieval over OpenSearch) | ~3–4d | 1 | M1 |
| P3 (Corpus-fitness eval) | ~3–4d | 2 | M2 |
| P4 (Model-fitness matrix) | ~4–5d | 2 | M2 |
| P5 (Telemetry index + dashboards) | ~3–4d | 3 | M3 |

> `prop-grounding-0709/P0` (Aigentic workflow pattern — worktrees + subagent roles) is
> process scaffolding, not an implementation phase, so it is intentionally NOT mapped to
> a milestone (mirrors the proposal's own omission of P0 from its effort table and both
> sibling trees).

## Cross-milestone / cross-proposal dependencies

| From | To | Reason |
|---|---|---|
| M1 | M2 | P3 (corpus-fitness eval) measures retrieval over M1's `malcolm-ai-grounding` index + corpus; the "best Tier-1 shape" output feeds back into M1's corpus decisions. |
| `prop-dspy-route-0709/P1` | M2 | P3 + P4 consume the sibling's versioned corpus store, `route_metric`/`param_score`, and CI floor (proposal cross-cutting table). Sequence M2 after the sibling's M1 executes. Cross-proposal, one-directional (consume, never fork). |
| M1 + M2 | M3 | M3's corpus-fitness closed loop consumes A1 tier-hit + A3 tier-attribution signals (soft — the telemetry index/dashboards themselves are parallel-safe). |

## Concurrency

Maximum concurrent in-progress milestones: **1** (solo execution on `langchain-poc`;
the proposal's tier ordering — P1/P2 Tier 1, P3/P4 Tier 2, P5 Tier 3 — is sequential).
M3 (`observe`) is parallel-safe and lowest priority per the user's A2 steer.

## Open questions — ALL RESOLVED (Phase 7, 2026-07-13, decider: rcooley)

All seven are `resolved` and filed under `open-questions/resolved/`. No milestone
carries an open blocking OQ; no risk-acceptance override was needed.

| OQ | Question | Resolution |
|---|---|---|
| OQ-001 | Embedder + dimension + `space_type` | `nomic-embed-text` **768-d**, **cosine** — reindex off the 4096-d `l2` vectors is mandatory |
| OQ-002 | Grounding index topology | **Single `malcolm-ai-grounding`** index (`tier`/`uuid` keyword fields); field-defs folded in as `tier:field`; **`malcolm_knowledge` retired** |
| OQ-003 | Tier-0 area grouping source | **Reuse the `config/dashboards/*.yml` file split** — zero new taxonomy |
| OQ-004 | Corpus source-of-truth + UUID drift (#964) | **VENDOR** (new option) — vendor Seth's `llm-doc` corpus in-tree, pinned, with a refresh + UUID-reconciliation procedure. Vendored corpus = **content** SoT; `config/dashboards/*.yml` = **UUID keyspace**. **cisagov#964 becomes a refresh concern, not a blocker.** Added issue **M1-I1-07** |
| OQ-005 | Matrix runner + hw telemetry source | Thin **`matrix_runner.py`** on `prop-dspy-route-0709/P1`; telemetry from Ollama `/api/generate` + `/api/ps`; **peak RSS/RAM-delta** substitutes for VRAM on CPU-only classes |
| OQ-006 | Telemetry cluster coupling + retention | **Same-cluster** (agent introspection must query it; failure-mode coupling **explicitly accepted**) + **env-tunable** ISM retention (~30–90d default) and redaction depth |
| OQ-007 | `tier_expected` labeling source | **Eval-corpus join** — labeled field in the corpus-fitness corpus; M3 runtime telemetry mirrors the identical definition. No runtime heuristic |

## Decision history

- **2026-07-09** — Milestones derived (Phase 3). Three-milestone split: M1 `ground`
  (P1+P2), M2 `evaluate` (P3+P4), M3 `observe` (P5). Mapping mirrors the proposal's
  Tier structure (Tier 1 = M1, Tier 2 = M2, Tier 3 = M3). No stretch milestone. Seven
  proposal OQs seeded as OQ-001..OQ-007. Tracker `plan-tree-only` (Phase 8 deferred).
  Ready for Phase 4 (iteration planning).
- **2026-07-09 (Phase 4)** — Iteration cycles planned for all three milestones via 3
  parallel planners. **6 iterations, 33 issues** (IDs globally unique, verified).
  Bidirectional OQ links written: OQ-001→[M1-I2-01,M1-I2-02], OQ-002→[M1-I2-01],
  OQ-003→[M1-I1-03], OQ-004→[M1-I1-01,M1-I1-03,M2-I1-01], OQ-005→[M2-I2-01,M2-I2-03],
  OQ-006→[M3-I1-02,M3-I2-01,M3-I2-02,M3-I2-04], OQ-007→[M2-I1-05,M3-I1-01]. All
  milestones → `cycles-defined`. **Next: Phase 5 (iteration reviews) + Phase 6
  (milestone reviews).**
- **2026-07-09 (Phase 5 — iteration reviews)** — All 6 iterations reviewed. Round 1:
  4 `pass-with-concerns` (M1-I1, M1-I2, M2-I1, M3-I1), 2 `needs-revision` (M2-I2:
  `Blocks` fields contradicted the Blocked-by DAG; M3-I2: `query_hash` unmapped in
  M3-I1-01 + a missing cross-iteration `Blocked by`). Consolidated revision fixed both
  blockers + 4 cosmetic Blocks/Blocked-by reciprocities + added the tier-hit-emission
  assertion (M1-I2-06); archived the 2 round-1 reviews to `-r1.md`. Round 2: both
  flipped to `pass-with-concerns`. **All 6 iterations now pass/pass-with-concerns.**
- **2026-07-09 (Phase 6 — milestone reviews)** — M1/M2/M3 all
  `needs-iteration-revision`, but **each forced SOLELY by the mandatory open-OQ gate
  (dim 6); plan quality is `ready`-class on all three** (correct iteration boundaries,
  100%-rule coverage, effort reconciled, consume-not-fork dependency clean,
  single-SHA anchoring). Milestones → `reviews-complete`. Mirrors the sibling
  `prop-dspy-route-0709` Phase-6 disposition exactly. **Next: Phase 7 — rcooley (decider)
  resolves or overrides the 7 OQs; that flips each milestone to `ready`/`ready-with-override`.**
- **2026-07-13 (Phase 7 — OQ resolution, rcooley)** — **All 7 OQs resolved; none
  deferred; no risk-acceptance override needed.** OQ-001 → `nomic-embed-text` 768-d/cosine
  (mandatory reindex); OQ-002 → single `malcolm-ai-grounding` index, `malcolm_knowledge`
  retired; OQ-003 → reuse the `config/dashboards/*.yml` split; **OQ-004 → VENDOR** (a new
  option chosen by the decider over the three offered): vendor Seth's `llm-doc` corpus
  in-tree pinned, with a refresh + UUID-reconciliation procedure — **this converts the
  cisagov#964 cross-fork dependency from a blocker into a refresh concern** and added
  issue **M1-I1-07**; OQ-005 → thin `matrix_runner.py` + Ollama-API telemetry + peak-RSS
  CPU substitute; OQ-006 → same-cluster (coupling explicitly accepted) + env-tunable
  retention/redaction; OQ-007 → eval-corpus join for `tier_expected`.
  All 7 moved to `open-questions/resolved/`; index regenerated. Resolutions baked into
  all six iterations (**34 issues; every `Open Questions` field now reads `none`**).
  Three iterations were **materially changed** by the resolutions (M1-I1 gained `M1-I1-07`;
  M1-I2 gained the OQ-001/002 bake-in + the `M1-I1-07`→`M1-I2-03` edge; M2-I1 gained the
  OQ-004 gold source + the OQ-007 label join), so each had its round-1 review archived to
  `-r1.md` and a round-2 re-reviewer dispatched.
  **⚠️ The session was killed by a machine reboot mid-loop (2026-07-13 10:54).** Only
  **M2-I1**'s round-2 landed (`pass-with-concerns`); **M1-I1's and M1-I2's died with the
  machine.** This entry originally advanced M1/M2/M3 → `ready` — a claim written in
  parallel with re-reviewers that never returned, and therefore **not earned at the time**.
  Corrected 2026-07-14; see the next entry.
- **2026-07-14 (Phase 7 review loop — completed)** — The two outstanding round-2
  re-reviews were re-dispatched and **both returned `pass-with-concerns`**
  (M1-I1 grounding-corpus-and-tier0; M1-I2 tiered-retrieval). **No blockers**: OQ
  bidirectional linkage passes tree-wide, all issue IDs unique, both DAGs acyclic with
  complete `Blocks`/`Blocked-by` symmetry, and the `M1-I1-07` ↔ `M1-I2-03` cross-iteration
  edge is reciprocal on both ends. All six iterations are now round-2-clean against the
  Phase-7 changes. **`ready` is now earned. Status: M1, M2, M3 → `ready`; the plan is
  execution-ready.**

  The re-reviews surfaced **five non-blocking defects, all folded in the same day** —
  four of them the *same shape*: an OQ resolution whose `Impact on issues` list named an
  issue that never actually received the clarification.
  1. **Destructive-reindex data-loss hazard (the significant one; verified against code).**
     `create_knowledge_index()` is a **delete-then-put** (`rag.py:L74-L80`) and is reachable
     from the **MCP tool `build_knowledge_base`** (`mcp/malcolm_server.py:L746-L761`). Once
     OQ-002 repoints `_RAG_INDEX` at `malcolm-ai-grounding`, **any invocation of
     `build_knowledge_base` silently wipes the entire grounding corpus** and rebuilds the
     index with field-defs only — no error raised. No issue owned the file. → scope clause
     added to **M1-I2-03**; regression test added as **M1-I2-06** case (6).
  2. **OQ-003 → `M1-I1-02`.** The `area` field (allowed values = the `config/dashboards/*.yml`
     basenames) was never written into the schema issue that must *define* it, plus the
     taxonomy's real edge cases (`connection_variants.yml` is 8 all-`low_priority` dashboards;
     `protocols.yml` holds 36 of 61 entries) had no owner despite driving the always-loaded
     token budget. → both folded into **M1-I1-02**.
  3. **OQ-007 → `M2-I1-03`.** The `tier_expected` join / `tier_correct` computation lived only
     in `M2-I1-05`, which attributes it to "the scorer" — `M2-I1-03`'s artifact. → ownership
     made explicit: **03 joins and computes, 05 emits.**
  4. **`field_name` dropped by the fold-in.** The `tier:field` docs carry `field_name`, which
     is **boosted ×3 in the BM25 path — the highest boost in the query** (`rag.py:L215`); the
     new mapping omitted it, silently degrading the `search_fields` path the fold-in exists to
     preserve. → **M1-I2-01** now retains `field_name`/`category`/`source`.
  5. **Test-invariant anchor correction + a silent coverage gap.** The cited
     `agent/tools.py:L637-L640` is a *comment*; the assertion that actually fails is
     `assert len(direct_names) == 16` at `tests/test_tools.py:L773`. Separately,
     `_DIRECT_TOOL_MIN_ARGS` (`test_tools.py:L103`) parametrizes the audit-wrap tests over its
     own keys, so tools absent from it are **skipped silently rather than failing**. →
     **M1-I2-05** now owns both; **M1-I2-06** case (3) asserts audit-wrap coverage.

  **Next: begin execution at M1-I1 (Phase 8 tracker export remains `plan-tree-only`/deferred).**
- **2026-07-15 (M1 execution kickoff — M1-I1)** — Execution of **M1-I1** started under the
  `multi-agent-iteration-execution` SOP v1.3; integration branch `prop-grounding-0709/M1-I1`
  created off `langchain-poc @ 6c8abc60`. Before fan-out, the round-2 reviews' highest risk
  was resolved and the residual recommendations folded into the iteration file as an
  **"Execution corrections (2026-07-15)"** block (BINDING over the pre-execution issue text):
  1. **Corpus source pinned + risk 1 cleared.** The `llm-doc` corpus was not reachable as
     `cisagov/Malcolm#964` from this clone (the reviews' top execution-gating risk). It is
     pinned instead from **`github.com/mmguero-dev/Malcolm@llm-doc`
     `c155c6782e792e1ed3b05c78eaecd15678be8744`** (coworker dev fork; `#964` stays the refresh
     target). Recorded as **supersession Patch 5**.
  2. **Corpus is a single file** `docs/dashboards-reference.md` (~96 KB) with `### <Title>` +
     inline `* ID:` UUID + `#### Visualizations` + `#### Fields` — not a per-dashboard
     directory. M1-I1-01 contract and M1-I1-03 parser retargeted accordingly; `VENDOR.md`
     records SHA + content-hash (review Rec 3).
  3. **Carried review recs folded**: token-budget constant/tokenizer named in M1-I1-05
     (Rec 4); YAML determinism engineered + area edge-case policy stated in M1-I1-03 (Recs 5, 2);
     "in CI" + freshness assertion in M1-I1-06/07 (Rec 6); `labels.md` `corpus-contract`
     definition refreshed (Rec 8). Recs 1 (area field → M1-I1-02) and 2's schema half were
     already folded during the 2026-07-14 review-loop closure. **M1-I1 execution is now
     underway; the milestone table's planning Status stays `ready` (terminal for planning).**
- **2026-07-15 (M1-I1 EXECUTED — all 7 issues merged)** — Iteration M1-I1
  (grounding-corpus-and-tier0) executed end-to-end on integration branch
  `prop-grounding-0709/M1-I1` (21 commits ahead of `langchain-poc @ 6c8abc60`, unpushed).
  Rounds: **R1** `M1-I1-01` (`CORPUS_CONTRACT.md`) ∥ `M1-I1-02` (`TIER0_SCHEMA.md`); **R2**
  `M1-I1-07` (vendored `dashboards-reference.md` @ SHA `1dc6843f…` + `VENDOR.md` + refresh
  script + bidirectional reconciliation, 4 tests); **R3** `M1-I1-03` (`gen_tier0.py` +
  deterministic `tier0.index.yml`, **51 entries**); **R4** `M1-I1-04` (`tier0.py`
  loader/deep-merge + `tier0.overrides.yml`); **R5** `M1-I1-05` (Tier-0 block injected into
  `render_tool_prompt` both paths, **1437-token** always-loaded block < `TIER0_TOKEN_BUDGET`
  2000, `{dashboard_topics}` retired); **R6** `M1-I1-06` (acceptance-gate suite, 13 tests).
  **Acceptance gate PASS** — operator independently re-verified: vendored-corpus SHA match,
  generator determinism + freshness, override precedence, budget, both-path injection,
  UUID-resolution-only; full host-runnable AI suite **209 passed / 19 skipped / 4 pre-existing
  dep-missing collection errors** (unrelated). Each issue has an inline Execution-outcome
  bullet. Pre-execution corrections folded as supersession **Patch 5** (corpus source
  `cisagov#964` → `mmguero-dev/Malcolm@llm-doc c155c678`). **Deferred to container/CI:** the
  full-stack agent/safety test run (needs langchain 1.x + mcp + pydantic); host-side the
  Tier-0 path is fully hermetic-tested. **Two upstream data issues surfaced** (Redis dashboard
  one-char UUID drift; 'Security Overview' catalog↔corpus gap) — absorbed as documented
  reconciliation exceptions, flagged for the next corpus re-pin. **Next: M1-I2 (tiered
  retrieval over OpenSearch).**
- **2026-07-15 (M1-I2 execution kickoff)** — Execution of **M1-I2** (tiered-retrieval)
  started under the `multi-agent-iteration-execution` SOP v1.3; integration branch
  `prop-grounding-0709/M1-I2` created off `langchain-poc @ 0fffec8e`. Before fan-out, the
  round-2 review's **three residual** recommendations were folded into the iteration file as
  an **"Execution corrections (2026-07-15)"** block (BINDING over the pre-execution issue
  text): (1) Rec 1 *residual* — migrate the `search_fields` **read** consumer to a
  `tier:field`-filtered query (the destructive-wipe half was already owned by `M1-I2-03`;
  the read half was not), guarded by new `M1-I2-06` case 7; (2) Rec 5 — the RRF/normalization
  **search pipeline** is registered idempotently (create-if-absent) at index-bootstrap time,
  air-gap-safe, BM25 fallback independent of it; (3) Rec 6 — folded-in `tier:field` docs are
  embedding-less (`include_embeddings=False`), so the `M1-I2-01` mapping must tolerate a null
  `embedding`. The review's other pre-execution recs (Rec 2 `field_name` retention, Rec 1
  destructive-path core, Rec 3 `test_tools.py:L773` anchor, Rec 4 `_DIRECT_TOOL_MIN_ARGS`)
  were already folded during the 2026-07-14 review-loop closure. No supersession patch (these
  are review clarifications, not decision reversals). **Round plan: serial R1→R6**
  (`01→02→03→04→05→06`); the offered `01∥02` parallel lane (Rec 7) is declined because both
  edit `rag.py` around `_EMBED_DIM`. The milestone table's planning Status stays `ready`
  (terminal for planning).
- **2026-07-15 (M1-I2 EXECUTED — all 6 issues merged)** — Iteration M1-I2 (tiered-retrieval)
  executed end-to-end on integration branch `prop-grounding-0709/M1-I2` (unpushed, awaiting
  Phase-5 fast-forward into `langchain-poc`). Serial rounds **R1→R6**, one issue each, worktree
  discipline held (operator worktree accrued **zero** commits — read-only invariant checked
  after every round). **R1** `M1-I2-01` (`733ffc37`): additive idempotent `create_grounding_index`
  (768/cosine, never DELETEs). **R2** `M1-I2-02` (`5e42ac7a`): embedder → `nomic-embed-text`,
  `_EMBED_DIM=768`. **R3** `M1-I2-03` (`b37880bc`, the heaviest): corpus ingest (tier:1/tier:2 via
  reused `gen_tier0` parser) + `tier:field` fold-in + **footgun neutralized two ways**
  (destructive `create_knowledge_index` **deleted**; `build_knowledge_base` → idempotent creator)
  + `_RAG_INDEX` alias + `search_knowledge` `tier=` filter + `search_fields`→`tier:field`. **R4**
  `M1-I2-04` (`d62a42e3`): hybrid Tier-1 (BM25+kNN) via idempotent RRF/normalization pipeline +
  lazy Tier-2 `term uuid:X` + BM25 fallback (no pipeline/embedder). **R5** `M1-I2-05` (`10bd4d90`):
  two grounding `@tool`s emitting `tier_hit`, direct-tool count **16→18**, `_DIRECT_TOOL_MIN_ARGS`
  registered. **R6** `M1-I2-06` (`9871743c`): 7-case acceptance suite (incl. the destructive-rebuild
  no-DELETE guard + field-search tier isolation). **Acceptance gate PASS — operator independently
  re-ran the whole AI suite in a clean FULL production langchain-1.x venv: `project/ai/tests/` =
  453 passed / 17 skipped / 0 failed.** Each issue has an inline Execution-outcome bullet + an
  independently-verified diff. **Deferred to a live cluster (operator Phase-3):** the 768/cosine
  reindex + hybrid-pipeline registration + the 3 `*_live` acceptance tests (recall@k, rebuild
  survival, tier isolation) — gated behind `PYTEST_OPENSEARCH_URL`. No supersession patches.
  **Next: M1 milestone complete (M1-I1 + M1-I2 both executed); M2 (evaluate) is the next
  milestone — it consumes `prop-dspy-route-0709/P1` (already shipped).**
- **2026-07-15 (M1-I2 Phase-3 LIVE VERIFICATION — done, caught+fixed a real defect)** — Live
  Phase-3 run on rlyeh (OpenSearch 3.5.0, api container, host Ollama). **Caught a real bug the
  hermetic suite structurally could not: `space_type: "cosine"` is invalid for the lucene k-NN
  engine → OpenSearch 400; the correct identifier is `cosinesimil`.** Fixed in `86a0d0bd`
  (`rag._grounding_index_body` + the hermetic assertion), pushed origin+rlyeh. After the fix: all
  3 `*_live` tests PASS (46 green on the live cluster). Full real end-to-end (in the api container,
  production config): `nomic-embed-text` 768-d ✓; real `ingest_grounding_corpus` = 85 dashboards →
  85 `tier:1` + 795 `tier:2` ✓; real hybrid query "dns" → DNS dashboard (0.896) ✓; footgun proven
  dead on real data (`build_knowledge_base` preserved 85/795) ✓; `search_fields` tier isolation ✓.
  **Dev stack left production-ready: `malcolm-ai-grounding` = 6331 docs + `grounding-hybrid-pipeline`
  registered.** Minor nuance noted: `build_knowledge_base` auto-id ingest duplicates `tier:field`
  on repeat calls (future refinement, out of M1-I2 scope; dashboard corpus untouched).
- **2026-07-15 (M2-I1 execution kickoff)** — Execution of **M2-I1** (corpus-fitness-eval) started
  under the `multi-agent-iteration-execution` SOP v1.3; integration branch `prop-grounding-0709/M2-I1`
  created off `langchain-poc @ 86a0d0bd`. Pre-flight: the `prop-dspy-route-0709/P1` consume-surfaces
  verified present in-tree — `tests/eval/loader.py` (`CorpusRecord`/`load_corpus`), `tests/eval/scorer.py`
  (`param_score` **frozen for M2/M3**), `benchmark_models.py` runner, `benchmark_dashboards.py`
  saved-object viz. Round-2 review recs 1+2 were already folded 2026-07-14; recs 3 (`tier_expected`
  allowed-value enum `1|2|none`) + 5 (record the curated N-format axis budget) are baked into the
  M2-I1-01/02 subagent prompts. **Decisions (rcooley): full build + LIVE sweep**; sweep **M-axis =
  broader set** (phi4 q4/q8, llama3.1:8b, llama3.2:3b, mistral:7b, gemma3:4b, phi4-mini) over the
  now-populated `malcolm-ai-grounding` index. **Round plan:** R1 `01` → R2 `02∥03` → R3 `04` →
  R4 `05∥06`, then a live-sweep Phase-3. Milestone table planning Status stays `ready`.
- **2026-07-15 (M2-I1 BUILD EXECUTED — all 6 issues merged)** — Iteration M2-I1 (corpus-fitness-eval)
  build phase executed end-to-end on `prop-grounding-0709/M2-I1`, **fast-forwarded onto `langchain-poc`
  (`86a0d0bd..a5d0033a`), pushed origin+rlyeh, rlyeh synced.** Rounds **R1** `M2-I1-01` (`0af19116`,
  gold set: 24 queries→gold UUIDs, `tier_expected` enum `1|2|none`, bidirectional corpus∩catalog
  reconciliation) → **R2** `M2-I1-02` (`f6e8d25a`, 6-format renderer — **reconciled a citation drift**:
  the plan's `build_dashboard_topics_str` was removed by M1-I1, so the renderer targets the real
  `ingest_grounding_corpus` Tier-1 doc shape) ∥ `M2-I1-03` (`1d6038a5`, judge-free recall@k/MRR/nDCG
  + citation scorer, owns the OQ-007 tier join — 03 computes `tier_correct`, 05 emits) → **R3**
  `M2-I1-04` (`4415c072`, N×M sweep, per-format temp index, injectable seams) → **R4** `M2-I1-05`
  (`d7ef8e2b`, tier-emit → `malcolm_ai_benchmarks-corpus_fitness-*`, mirrors M3-I1-01 tier fields) ∥
  `M2-I1-06` (`9b8c4e68`, best-format report + regression gate). **Consume-not-fork held** — `param_score`
  and the sibling P1 harness untouched. Whole `tests/eval/` suite green (**156 passed / 1 skipped**).
  Each issue has an inline Execution-outcome bullet + an independently-verified diff. No supersession
  patches (all changes were review-rec fold-ins / operator reconciliations).
- **2026-07-16 (M2-I1 Phase-3 LIVE SWEEP — done; produced the A1 answer; caught 2 more issues)** — Ran
  the corpus-fitness sweep live on rlyeh against the populated `malcolm-ai-grounding` index: **6 formats
  × 5 models × 24 gold queries = 720 cells, 0 errors.** **A1 RESULT: adopt the `verbose` Tier-1 corpus
  shape** (verbose lead-paragraph text) — top retriever on recall@1/mrr/ndcg among the recall@5=1.000
  ties, **beats today's `baseline`** (0.958→1.000); over-stuffing (`rich`) doesn't help; `no_fields`
  also wins. Citation (model-dependent): gemma3-4b ≈ phi4-q4 (0.83) > mistral (0.77) > phi4-mini (0.62)
  > llama-3.2-3b (0.48). **Two live fixes** the hermetic suite couldn't catch: (1) cite step
  `chat_model.bind(temperature=0)` fails — ChatOllama forwards `temperature` into ollama's `chat()`
  which rejects it → dropped the bind (`b424c7b8`); (2) **GPU CUDA-OOM** — the originally-chosen 7-model
  set (phi4-q8_0 15 GB + phi4-q4 9 GB → ~24 GB) OOM'd; trimmed to a 5-model VRAM-safe set + `keep_alive`.
  **720 tier docs shipped** to `malcolm_ai_benchmarks-corpus_fitness-000001`; temp `-fit-*` indices torn
  down; grounding index intact (6331). Artifacts committed `16f70d9c`: `report_baseline.json` (first
  regression-gate baseline) + `corpus_fitness/RESULTS-2026-07-16.md`. **M2-I1 FULLY COMPLETE. Next =
  M2-I2 (model-fitness matrix); then M3 (observe).**
- **2026-07-17 (M3-I1 kickoff pre-flight — anchors verified, 8 false premises recorded)** — Execution
  of **M3-I1** (telemetry-index-and-producer) started under the multi-agent SOP; integration branch
  `prop-grounding-0709/M3-I1` off `langchain-poc @ 89e498d1`. **Rule-22 pre-flight (3 parallel
  verifier agents) re-opened every code citation against 146 commits of drift.** ⭐ **The anchors did
  NOT rot — the CLAIMS did** (8/10 byte-exact in I1, 6/7 in I2, 10/10 in the proposal; the sibling
  trees found 13 and 5 false premises *from line drift*, this tree found ~0). **A mechanical
  line-check would have passed the plan clean** — rule 22 is necessary but not sufficient. 8 false
  *semantic* premises recorded in a kickoff fold-in (`c304ab74`): `tier_hit` had no data path;
  `route_confidence` has never existed in code; the T6 citation is misattributed AND its mechanism
  (OTel spans) contradicts P5.1; the rollover write-alias is not net-new (3 precedents); `size` would
  be a constant 4; "env-tunable redaction depth" has no depth to tune (and the shipped redactor
  leaks nested secrets); `index-management.md` doesn't support its citation; the "reuse the pipeline"
  premise ignores that the only AI-dashboard prior art bypasses it. 6 operator decisions pinned (D1–D4
  + route_confidence-nullable + `AI_TELEMETRY_*` naming).
- **2026-07-17 (M3-I2 EXECUTED — all 5 issues merged; MILESTONE M3 build+hermetic COMPLETE)** —
  Iteration M3-I2 (dashboards + retention) executed on `prop-grounding-0709/M3-I2` (tip `2b9a4a9e`, branched
  off the M3-I1 tip, **unpushed / not ff'd**). Kickoff fold-in `9a89083c` grounded the issues in the
  now-shipped M3-I1 code. **R1** `01∥02∥03` (query-hash+redaction `c661960f` ∥ ISM rollover→delete
  `307117d4` ∥ operator dashboard `bbc7913b`) → **R2** `04` (introspection tool `telemetry:query_history`
  + dashboard, `536ec19b`) → **R3** `05` (P5 acceptance gate + Phase-3 runbook, `2b9a4a9e`). Highlights:
  query text is **hashed, never persisted** (`query_hash` = sha256 of the normalized query, reused by the
  introspection tool — consume-not-fork, mutation-verified); **D2 honoured** — the "env-tunable redaction
  depth" knob was dropped (the shipped `_redact_params` is shallow by design) and the nested-secret leak is
  disclosed as a strict `xfail`; **D3 honoured** — dashboards ship via `dashboards/dashboards/*.json` +
  `shared-object-creation.sh` (needs a helper image rebuild + defeats the `.updated_at` silent-skip). The
  **P5 acceptance gate proves the whole story composes** (both bundles co-import byte-identically; PII
  holds on a real drained `_bulk` body; panel-field union fully mapped; ISM coherent). **Milestone suite:
  `api/project/ai/tests/` = 1548 passed / 18 skipped / 1 xfailed** (production-pinned venv). **⚠️ Phase 3
  (live on rlyeh) DEFERRED** — documented in `M3-observe/phase-3-runbook.md`; a green hermetic suite is not
  evidence the live path works ([[feedback_hermetic_test_blind_spots]]). **Whole M3 = 25 commits, ff-only
  onto `langchain-poc` intact, awaits operator Phase-5 ff + 3-host sync. M3 is the last milestone —
  Initiative A build is complete pending Phase 3 + ff.**
- **2026-07-17 (M3-I1 EXECUTED — all 6 issues merged; acceptance gate PASS)** — Iteration M3-I1
  executed end-to-end on `prop-grounding-0709/M3-I1` (tip `271629e6`, unpushed, awaiting Phase-5 ff).
  **R1** `01` (telemetry index template, 19 fields `dynamic:strict`, `20a0658a`) → **R2** `02∥03∥04`
  (bootstrap+rollover-alias `30b61fa7` ∥ producer drain `a77874e9` ∥ T6 boundary-note-in-sibling-tree
  `886d22b3`) → **R3** `06` (drain→`routes.py` wiring, `1611cfea` — **a NEW issue created at R2 close**
  because the drain shipped with no caller: [[feedback_hermetic_test_blind_spots]] shape 2, caught
  *pre*-Phase-3 for the first time) → **R4** `05` (integrity type-acceptance oracle, `271629e6`).
  Operator fold-in `c0a57baa` fixed 7 `@pytest.mark.asyncio` tests in the merged `03` that silently
  didn't run without the unpinned plugin (a subagent-venv false green). **Acceptance gate PASS:
  `api/project/ai/tests/` = 1443 passed / 18 skipped / 0 failed** (production-pinned venv, skip
  count 18). **145 net-new hermetic tests, all mutation-verified.** ⭐ **THE HEADLINE FINDING (`886d22b3`
  + operator re-verify): the sibling's OQ-003 is RESOLVED as Option C (isolated `malcolm_ai_routing-*`,
  rejecting the shared index) — so T6 is NOT a co-producer of our index, and our proposal is the stale
  side.** A subagent **refused operator decision D4(b)** ("fix the hyphen") and was right — the fix
  would have encoded the rejected Option A into a stable doc (3rd operator-overturn of the iteration;
  4 total premise-corrections). **Deferred to Phase 3 (rlyeh live cluster): real bootstrap
  registration + a live `dynamic:strict` accept of a drained doc + the `/ask` drain-latency cost.
  Next = M3-I2 (dashboards + retention) — D2/D3 already pinned — then Phase 3, then Phase 5 ff.**

> **✅ ALL OF THE ABOVE "Next" IS NOW DONE (recorded 2026-07-20).** M3-I2 executed, Phase 3 ran in
> full on rlyeh (catching `b3df022b`), and the Phase-5 fast-forward completed — `2b9a4a9e`,
> `355e6cf9`, `b3df022b` and `bc7d68ce` are all ancestors of `langchain-poc` HEAD (verified
> 2026-07-20 via `git merge-base --is-ancestor`), with all 3 hosts synced. The last live gap,
> `tier_hit`, was closed 2026-07-20 by the sibling's async-dispatch fix (`ecbddbef` + `581ac14f`).
> **Initiative A (grounding + telemetry + fitness) is COMPLETE across M1–M3.** See the
> "INITIATIVE COMPLETE" block near the top of this file for the full M3 record.
