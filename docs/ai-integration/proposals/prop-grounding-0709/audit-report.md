# Phase 6 Overlap Audit — prop-grounding-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 6 (MANDATORY GATE)
**Auditor**: independent reader (did not author the proposal)
**Date**: 2026-07-09
**Document under audit**: `docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
**Template**: overlap-auditor v1.1 (six fixed categories)

## Verdict

`pass-with-concerns`

## Summary

The proposal is unusually well-grounded: its central "extend, don't build" thesis is
verified true — `rag.py`, the UUID-keyed `config/dashboards/*.yml` catalog,
`benchmark_models.py`'s quant/averaging sweep, the shipped `malcolm_ai_*` index
templates, and the saved-object pipeline all exist as claimed, and the DSPy P1 harness it
consumes is correctly treated as a not-yet-built dependency (verified absent). Structure
is clean (slug-prefixed headers, no duplicate section numbers, no broken anchors). The
findings are all non-blocker: the audit-middleware file is cited at a non-resolving path
(`middleware/audit.py` — the real file is `agent/middleware/audit.py`), `P0` is dropped
from the Implementation Summary table without the footnote the sibling used, and the
"OQ-003 resolved" claim resolves only the naming-alignment half of a coupling-titled OQ.
No blocker in categories 2/4/6 ⇒ the proposal proceeds.

## 1. Tool / concept overlap

| Tool / concept | New proposal location | Sibling proposal | Verdict | Resolution |
|---|---|---|---|---|
| OpenSearch k-NN / retrieval (`rag.py`) | Background:37, P2.1:239 | `prop-langgraph-0513` owns substrate (dspy:454-457) | complementary | Extend `rag.py`; register tools only, no topology change |
| Dedicated small embedder (`nomic-embed-text`/`bge-small`) | P2.1:241 | none | clean | Net-new; swap 4096-d `llama3.1:8b` (connections.py:56) |
| OpenSearch normalization/RRF hybrid search-pipeline | P2.2:249 | none | clean | Net-new (OpenSearch 3.5.0 confirmed, opensearch.Dockerfile:1) |
| Tier-0 YAML generator (markdown-AST) | P1.2:203 | none | clean | Net-new dev-only `tools/gen_tier0.py` |
| LangGraph `@tool` / `_DIRECT_TOOLS` registration | P2.3:259 | `prop-langgraph-0513` (tool surface) | complementary | Register in `agent/tools.py:618`; auto audit-wrapped |
| DSPy P1 eval harness (`route_metric`/`param_score`/CI floor) | P3/P4, consumed | `prop-dspy-route-0709/P1` (dspy:79-82) | complementary | Consume, never fork; harness verified not-yet-shipped |
| Corpus-fitness corpus (`tests/eval/corpus_fitness/`) | P3.1:286 | `prop-dspy-route-0709` routing corpus `tests/eval/corpus/*.jsonl` (dspy:186) | complementary | Two corpora, one harness — kept separate |
| UUID qrels (recall@k/MRR/nDCG, BEIR/TREC; RAGAS defs) | P3.2:292 | none | clean | Net-new, judge-free, Anthropic-portable |
| `matrix_runner.py` + quant/hardware sweep | P4.1:324, P4.2:333 | `prop-dspy-route-0709/P1` extends same `benchmark_models.py` | complementary | Different axes (quant×hardware vs corpus/scoring); consume P1 corpus |
| `malcolm_ai_telemetry-*` index | owned P5.1:368 | `prop-dspy-route-0709/T6` co-produces (dspy:251) | complementary | P5 owns pattern+naming; T6 aligns (OQ-003) |
| `ModelDef` quant metadata (`quant_tier`/`params_B`/`size_GB`) | P4.2:337 | `prop-dspy-route-0709/P3.1` adds `temperature`/`seed` (dspy:149); `prop-langgraph-0513` owns loader | complementary | Additive/optional; both touch `config/models/catalog.py` — see F7 |
| ISM retention / `_redact_params` / query hashing | P5.3:398 | none | clean | Reuses `_redact_params` (agent/middleware/audit.py:178) |
| Runtime-purity (no `litellm`/`dspy`) | Non-goals:64 | `prop-dspy-route-0709/P6` invariant | complementary | Preserves the sibling's Mode-A guarantee |

No duplicates, no conflicts — every overlap is either clean (net-new) or complementary
(declared consume/extend boundary).

## 2. Filesystem-artifact overlap

**Files the proposal CREATES — all confirmed absent (clean):**
- `api/project/ai/tools/gen_tier0.py` + `tier0.index.yml` + `tier0.overrides.yml` — `tools/` dir absent. clean (minor: new top-level `tools/` pkg sits beside existing `agent/tools.py`; not a collision).
- `api/project/ai/tests/eval/corpus_fitness/` — `tests/eval/` does not exist. clean.
- `api/project/ai/matrix_runner.py` — absent. clean.
- `malcolm-ai-grounding` index — new (retires existing `malcolm_knowledge`, rag.py:23, acknowledged).
- `malcolm_ai_telemetry-*` index template + ISM policy + two saved-object ndjson bundles — all new; `malcolm_ai_telemetry`/`malcolm-ai-telemetry` verified absent from code (prose-only today).

**Files the proposal EDITS — exist; overlap check:**
- `api/project/ai/rag.py` (247 LOC) ✓, `api/project/ai/llm/prompts.py` (260) ✓, `api/project/ai/agent/tools.py` ✓, `api/project/ai/tests/benchmark_models.py` (814) ✓, `api/project/ai/agent/middleware/audit.py` ✓, `api/project/ai/agent/tracing.py` ✓, `api/project/ai/config/dashboards/*.yml` + `catalog.py` ✓, `api/project/ai/agent/checkpoint/bootstrap.py` ✓, `dashboards/scripts/shared-object-creation.sh` ✓ — all exist.
- `api/project/ai/config/models/catalog.py` (`ModelDef`) — **touched by ≥2 proposals**: `prop-dspy-route-0709/P3.1` (`temperature`/`seed`) AND this proposal's `P4.2` (`quant_tier`/`params_B`/`size_GB`). Both additive/optional; declared in the cross-cutting table (:162). complementary. See F7.

**In-flight branch state:** `git worktree list` → `../SMART_malcolm-m3-i2` on `prop-langgraph-0513/M3-I2` @ `0830391e`, already an ancestor of `langchain-poc` (merged). No in-flight branch competes for any file this proposal edits. clean.

**Path defect (not a collision):** the audit-middleware file is cited at `middleware/audit.py` / fully-spelled `api/project/ai/middleware/audit.py:52-68` — a **non-resolving path**. Real file is `agent/middleware/audit.py` (content at :52-68 verified). See F1.

## 3. Boundary-claim verification

**Boundary statement (proposal:412-421)** — "`prop-dspy-route-0709` owns measuring/optimizing the routing decision; `prop-grounding-0709` owns A1 grounding + A3 corpus/model-fitness + A2 telemetry; `prop-langgraph-0513` owns the substrate." Verified:

- **"eval harness owned by `prop-dspy-route-0709/P1`" (dspy:79-82)** — dspy:79-82 = Goals 1-2 (versioned CI-gated eval harness + param-content scoring). ✓ Correct owner. M-A3 consume-not-fork boundary is coherent.
- **"routing substrate owned by `prop-langgraph-0513`" (dspy:454-457)** — dspy:454-457 IS the sibling's boundary statement naming graph / `safety_*` / `ToolSelection` / `render_tool_prompt` / `fallback_chain` / `benchmark_models.py`. ✓ The grounding proposal cites the sibling's assertion, which is accurate to that text. (Nuance carried from the sibling's own audit F4: `render_tool_prompt` is an ADR-007 §6 / landed-code artifact, but it IS named at dspy:455 — the citation is accurate.)
- **"T6 co-producer" (dspy:251)** — dspy:251 = `### prop-dspy-route-0709/P2.3 Routing telemetry signal (T6)`; :252-256 emits into the OTel→OpenSearch path index-aligned with roadmap A2. ✓ Consistent with M-A2 owning that pattern and T6 aligning.
- **"model-card temperature/seed owned by dspy P3.1" (dspy:149)** — dspy:149 = cross-cutting row "This proposal (adds `temperature`/`seed`)". ✓
- **"retrieval-augmented routing excluded by dspy" (dspy:57-58)** — dspy:57-58 = "Not retrieval-augmented routing … roadmap Initiative A1". ✓ This proposal legitimately claims A1 (clean).
- **`prop-dspy-route-0709/audit-report.md:26`** (cited at proposal:158 for the rename hazard) — line 26 = the routing-telemetry-index overlap row noting "shipped indices use underscores". ✓ Supports the claim.

**OQ-003 claim — overstated.** The proposal asserts "OQ-003 resolved" (Goal 6:99-100, P5.1 header:368, motivating:77) meaning the `malcolm_ai_telemetry-*` **underscore naming**. The canonical OQ-003 (`docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/open-questions/OQ-003-telemetry-index-coupling.md:3`) is titled *"Should routing telemetry share the agent-queried OpenSearch index or use an isolated one?"* — a **coupling** question, with naming-alignment as a flagged hazard within it. The proposal resolves only the naming hazard and re-lists the coupling half as its own open question (proposal:498, citing roadmap OQ :174). See F3.

**Underscore-naming claim — verified TRUE.** Shipped indices are all underscore: `malcolm_ai_audit` (audit.py:22, settings.py:20), `malcolm_ai_traces` (traces_index_template.json:2, tracing.py:101), `malcolm_ai_checkpoints` (index_template.json:2, bootstrap.py:182). `arkime_sessions3-*` repo-convention confirmed at `config/opensearch.env.example:45`. The hyphen `malcolm-ai-telemetry-*` appears only in prose (roadmap/dspy), never in code — migration cost is genuinely zero as claimed.

## 4. Already-shipped check

The highest-cost category — and this proposal is **clean**.

- **DSPy P1 harness (consumed by P3/P4) is NOT shipped.** `route_metric`, `test_routing_accuracy.py`, `tests/eval/`, and `corpus_fitness` are all absent (grep). `param_score` exists only inside `benchmark_models.py` (the CLI scorer) — not the versioned CI harness dspy P1 will build. The proposal correctly frames it as a not-yet-built dependency (P3/P4 "Blocked by `prop-dspy-route-0709/P1`"; risk row proposal:463). ✓
- **No shipped grounding/telemetry/matrix work beyond what's acknowledged.** `git log --since="6 months ago"` AI-relevant commits are the benchmark quant sweep (`4290f3e9` "averaged size + quant sweep results", `7c4eff7c` "quant sweep + --runs averaging") — exactly the `QUANT_MODELS` (benchmark_models.py:133-142) + `--runs` averaging (:753) the proposal acknowledges and extends. The remaining commits are upstream Malcolm dashboard-content fixes. No grounding RAG, no telemetry index, no matrix runner exists.
- **`Q5_K_M` is genuinely net-new** — absent from `QUANT_MODELS` (only q3/q4/q6/q8/fp16 present). P4.2's "add Q5_K_M" claim is accurate.
- **`malcolm_knowledge` exists and is correctly slated for retirement** (rag.py:23, malcolm_server.py:760) — acknowledged in P2.1 and Open Questions.
- **CI upgrade from `--runs` mean+range → confidence interval is net-new** — current code does mean+range (:753-770), not CI. Accurate.

## 5. Cross-repo / cross-project blast radius

- **No `_hub/`** in the repo or the parent workspace (`ls ../_hub` → absent) — no AIGENTIC-hub cross-cutting.
- **No sibling-project edits.** Parent workspace holds `21.ask_softly-INL-GITHUB`, `31.SMART_app`, `31.SMART_clustersetup*` etc.; the proposal touches none. The only `AGENTS.md` files are the two sibling **planning trees** (`prop-langgraph-0513-…/AGENTS.md`, `prop-dspy-route-0709-…/AGENTS.md`); this proposal creates its own downstream planning tree and mirrors conventions rather than editing them.
- **Global `CLAUDE.md`** conventions (`uv`, `docker compose`) are not contradicted (dev-only tooling, no runtime `litellm`/`dspy`).
- **Cross-fork dependency (the one real external touchpoint):** the corpus contract with Seth's `llm-doc` branch, tracked at **cisagov/Malcolm#964**. The proposal ingests `dashboards-reference.md` (stable anchors/frontmatter/UUIDs) into P1. Appropriately flagged in the risk table (:461), cross-cutting table (:161), and P1.1. See F9 — recommend an explicit cross-fork contract confirmation with Seth before the P2 index freeze (the proposal already mitigates by generating from the in-repo catalog first).

## 6. Structural consistency

- **Phase headers — clean.** All `## ` phase headers are slug-prefixed: `## prop-grounding-0709/P0:` … `/P5:` (proposal:167-364). All `### ` sub-headers slug-prefixed (`P0.1`…`P5.3`). This proposal does **not** repeat the sibling's F2 blocker (bare `## Phase 0`).
- **No duplicate section numbers.** `grep -oE 'P[0-9]+\.[0-9]+' | sort | uniq -d` → empty. Multiple `### Deliverables` are legitimate per-phase subsections. Does not repeat the CI/CD CC-F2 §5.2/§5.3 class.
- **Internal anchors — none used** (`grep '](#…)'` → empty). No broken anchors.
- **Relative file refs — all resolve** except one forward-ref: `./dspy-optimized-routing-07-09-2026.md` ✓, `./langgraph-migration-05-13-2026.md` ✓, `./2026-06-10-post-cutover-roadmap-exec-summary.md` ✓, `../../adr/007-langgraph-orchestrator.md` ✓, research-notes `00`/`01`/`02`/`03` ✓, `SLUGS.md` entry present (`prop-grounding-0709`, SLUGS.md:12). **Non-resolving (forward ref):** planning-tree dir `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/` (frontmatter Downstream, proposal:8) — not yet created; expected downstream artifact (parallel to the sibling's F9). See F6.
- **Table ↔ body symmetry:** Implementation Summary (proposal:445-452) lists P1–P5; body has P1–P5 sections — symmetric. **But `P0` is a body section (proposal:167) absent from the table with NO footnote**, whereas the sibling footnotes the identical omission (dspy:490-492, after its own F6). See F2.

---

## Findings (numbered)

### F1 — Audit-middleware cited at a non-resolving path; `_redact_params` line drift
- **Severity**: concern
- **Class**: 2 (filesystem-artifact) / 3 (citation)
- **Location**: proposal:144 (arch diagram `middleware/audit.py:52-68`), proposal:386 (P5.2, fully-spelled `api/project/ai/middleware/audit.py:52-68`), proposal:398 (P5.3, `_redact_params (middleware/audit.py:162)`), proposal:163 (cross-cutting)
- **Evidence**: `api/project/ai/middleware/audit.py` does not exist; the real file is `api/project/ai/agent/middleware/audit.py`. The deferred-write block IS at `agent/middleware/audit.py:52-68` (verified: "The wrapper therefore DEFERS the OpenSearch write…"). But `def _redact_params` is at `agent/middleware/audit.py:178`, not :162 (line 162 is the `_REDACT_SUBSTRINGS` blocklist the function consumes). There IS a decoy `api/project/ai/audit.py` (the legacy writer) which makes the truncated path especially misleading.
- **Recommended action**: Repath all `middleware/audit.py` refs to `agent/middleware/audit.py`; keep `:52-68` for the deferred write, correct `_redact_params` to `:178`.

### F2 — `P0` omitted from the Implementation Summary table without a footnote
- **Severity**: concern
- **Class**: 6 (structural, table↔body)
- **Location**: proposal:445-452 (table) vs proposal:167 (body `## prop-grounding-0709/P0`)
- **Evidence**: the table lists P1–P5 only; `P0` (Aigentic workflow pattern) is a body section with no table row and no explanatory footnote. The sibling handles the identical omission with an explicit footnote (dspy:490-492, "`prop-dspy-route-0709/P0` … is intentionally omitted from this effort table") — added there in response to its own audit F6.
- **Recommended action**: Add a one-line footnote under the table noting `P0` is process scaffolding intentionally omitted (mirror the sibling), or add a `P0` row.

### F3 — "OQ-003 resolved" overstates: resolves naming, not the coupling question it is titled after
- **Severity**: concern
- **Class**: 3 (boundary-claim)
- **Location**: proposal:99-100 (Goal 6), proposal:368 (P5.1 header "OQ-003 resolved"), proposal:77 (motivating table)
- **Evidence**: the canonical OQ-003 (`docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/open-questions/OQ-003-telemetry-index-coupling.md:3`, status `open`) is titled *"Should routing telemetry share the agent-queried OpenSearch index or use an isolated one?"* — coupling, with naming-alignment as one hazard (its :24). The proposal resolves only the naming hazard and re-lists the coupling half as its own open question (proposal:498, "Telemetry same-cluster vs isolated (roadmap OQ …174)"). A reader reconciling "is OQ-003 resolved?" hits an apparent contradiction (P5.1 says yes; the coupling core is still open here).
- **Recommended action**: Reword to "OQ-003 **naming-alignment** resolved (`malcolm_ai_telemetry-*` underscore); the coupling half (shared vs isolated) remains open — see Open Questions." Or split the sibling OQ into OQ-003a (naming, resolved) / OQ-003b (coupling, open).

### F4 — Minor line-number drift on otherwise-correct citations
- **Severity**: informational
- **Class**: 3 (citation)
- **Location / Evidence**:
  - `connections.py:59` (proposal:241) → `OLLAMA_EMBED_MODEL` is at `connections.py:56` (claim "4096-d llama3.1:8b embedder" correct).
  - `traces_index_template.json:5` (proposal:376) → `"dynamic": "true"` is at line **14** (line 5 is the `_meta` description). The claim (traces is `dynamic:true`, don't extend it) is **correct**; only the anchor is off.
  - `config/dashboards/catalog.py:43` (proposal:212) → `def _discover_dashboards` is at line **42** (43 is its body).
  - `prompts.py:150` (proposal:283, grouped with `build_dashboard_topics_str`/`render_tool_prompt`) → line 150 is `def _build_dashboard_context`, not a render entrypoint.
- **Recommended action**: Nudge the four anchors; no claim changes. (Checkpoints `dynamic:strict` at `index_template.json:14` and opaque-blob at `:22` verified correct.)

### F5 — Bare path shorthands drop the subdirectory prefix
- **Severity**: informational
- **Class**: 2/3 (path shorthand)
- **Location**: `tools.py:618`/`tools.py:252` (proposal:259, arch:130) → real `agent/tools.py` (lines correct: `_DIRECT_TOOLS` at 618, `@tool("opensearch:search")` at 252); `prompts.py:*` → real `llm/prompts.py` (lines correct).
- **Evidence**: basenames are unique in-tree so these still resolve, but the style is inconsistent with the full `api/project/ai/…` paths used elsewhere and with the F1 path defect.
- **Recommended action**: Normalize to `agent/tools.py` / `llm/prompts.py` for consistency (optional polish).

### F6 — Forward reference to the not-yet-created planning tree
- **Severity**: informational
- **Class**: 6 (structural, forward-ref)
- **Location**: proposal:8 (frontmatter Downstream: `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/`)
- **Evidence**: the dir does not exist yet; it is a downstream `hierarchical-initiative-planning` artifact (the sibling's equivalent tree exists because it already ran planning). Parallel to the sibling audit's F9.
- **Recommended action**: None now; the dir is created when this proposal enters downstream planning.

### F7 — `config/models/catalog.py` `ModelDef` edited by two sibling proposals (additive, declared)
- **Severity**: informational
- **Class**: 2 (filesystem, ≥2 sources)
- **Location**: proposal:337 (P4.2 adds `quant_tier`/`params_B`/`size_GB`), proposal:162 (cross-cutting)
- **Evidence**: `prop-dspy-route-0709/P3.1` (dspy:270-273) also edits `ModelDef` (adds `temperature`/`seed`). Current `__slots__` (catalog.py:40-42) carries neither set — both additions are net-new, optional, loader-compatible. The proposal declares the overlap and mirrors the sibling's additive pattern.
- **Recommended action**: None required; coordinate landing order so both additive field sets reach `__slots__`/loader without clobbering (both are backward-compatible).

### F8 — Background labels `rag.py` retrieval "hybrid BM25+kNN"; today it is BM25 *or* kNN
- **Severity**: informational
- **Class**: 3 (claim precision)
- **Location**: proposal:37-38 (Background), proposal:12-13 of research-notes 02
- **Evidence**: `rag.py:185` `search_knowledge(query, k=5, method="text")` selects BM25 (`method="text"`, default) **or** vector k-NN (`method="vector"`) — not a combined/RRF hybrid. The true hybrid (normalization/RRF search-pipeline) is correctly scoped as net-new P2.2 work (proposal:249). The Background's "hybrid BM25+kNN retrieval" thus slightly over-describes the current state.
- **Recommended action**: Soften Background to "BM25-or-kNN retrieval (BM25 default), which P2 upgrades to a true hybrid RRF pipeline." Minor.

### F9 — Cross-fork corpus dependency (cisagov/Malcolm#964) — flagged; recommend an explicit contract confirmation
- **Severity**: informational
- **Class**: 5 (cross-repo blast radius)
- **Location**: proposal:118, :161, :193-199 (P1.1), :461 (risk)
- **Evidence**: P1 ingests Seth's `llm-doc` `dashboards-reference.md` (stable anchors/frontmatter/UUIDs) from a different fork. The proposal already mitigates (generate from the in-repo UUID-keyed catalog first; harden the contract before the P2 index freeze).
- **Recommended action**: None blocking. Confirm the cross-fork anchor/UUID contract with Seth via #964 before P2's grounding-index freeze, as the risk row states.

---

## Verdict rationale

0 blockers (nothing in categories 2/4/6 requires a content change that invalidates a
phase, collides with an existing/parallel artifact, or breaks the proposal's own
structure), 3 concerns (F1–F3), 6 informational (F4–F9). Per the v1.1 verdict rules
(no blocker + 3 concerns) the gate outcome is **`pass-with-concerns`** — the proposal
proceeds; F1–F3 are recorded for the author to address in Phase 7 where feasible.
