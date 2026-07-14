---
title: "Review: Iteration 2 — Tiered Retrieval"
type: note
permalink: prop-grounding-0709/planning/m1-ground/review-iteration-2-tiered-retrieval
tags: [planning-review, iteration-review, milestone-1]
---

# Review: Iteration 2 — Tiered Retrieval

**Milestone:** M1 — ground
**Reviewed:** 2026-07-14
**Round:** 2 (re-review after the Phase-7 OQ-resolution revision)
**Verdict:** pass-with-concerns

## Summary

The Phase-7 revision lands cleanly and, on the three things this re-review exists to
check, the plan is correct: the **reindex is treated as non-optional** and is owned
outright by `M1-I2-03` (verified against the real 4096-d/`l2` mapping at `89b4dc56`);
the **`malcolm_knowledge` decommissioning is owned**, not dangling (`M1-I2-03`, "part of
this migration, not a follow-up"); and the **new cross-iteration edge is reciprocal** —
`M1-I2-03` declares `Blocked by: … (cross-iteration) M1-I1-07` and `M1-I1-07` declares
`Blocks: M1-I1-03; M1-I2-03 (cross-iteration …)`. Both round-1 findings (the 01→04
Blocks/Blocked-by asymmetry, the missing tier-hit test assertion) are **fixed**. Every
impact clause in OQ-001's and OQ-002's *Impact on issues* sections actually landed in the
named issue — a cleaner record than the sibling M2-I1 revision managed.

The `pass-with-concerns` is driven by the carried sub-8h sizing convention (plausible
rationale, §3 cap) plus **one substantive, unowned coverage gap the revision opened**:
retiring `malcolm_knowledge` and folding field-defs in as `tier:field` orphans the two
existing consumers of `rag.py` in `api/project/ai/mcp/malcolm_server.py` — and because
`create_knowledge_index()` is a destructive **delete-then-put**, repointing `_RAG_INDEX`
at `malcolm-ai-grounding` without touching those consumers turns the existing
`build_knowledge_base()` path into an index-wiping footgun. No issue mentions that file.
That is a text fix inside `M1-I2-03`, not a re-plan — but it must be folded in before
execution.

## Goal Coverage

Complete against the four-clause goal and the P2 deliverable list (100% rule satisfied):

| Goal clause / P2 deliverable (`proposal:L268-L272`) | Issue |
|---|---|
| (a) single `malcolm-ai-grounding` mapping, `tier`/`uuid` keyword, 768-d/cosine `knn_vector`; `malcolm_knowledge` decommissioned; field-defs as `tier:field` | **M1-I2-01** (mapping + topology) + **M1-I2-03** (retirement + fold-in) |
| (b) `nomic-embed-text` 768-d embedder swap over the httpx→Ollama path | **M1-I2-02** |
| (b′) **mandatory reindex** off 4096-d/`l2` | **M1-I2-03** — explicitly "mandatory, not conditional" |
| (c) hybrid Tier-1 (`tier:1`-filtered BM25+kNN via RRF pipeline) + lazy Tier-2 (`term uuid:X`) + BM25 fallback | **M1-I2-04** |
| (d) two `@tool`s in `_DIRECT_TOOLS`, auto audit-wrapped, tier-hit emitted | **M1-I2-05** |
| tests: retrieval smoke, lazy-by-UUID, tool registration | **M1-I2-06** (5 cases — the two extra are fallback + tier-hit) |

No orphan clauses; no issue reaches outside the goal. The **`_DIRECT_TOOL_NAMES` 16→18
bump is owned** (M1-I2-05 Description + Notes; asserted by M1-I2-06 case 3) — see
Runtime-Invariant Verification for the precision caveat.

**The one gap** (see Missing Issues): the goal says `malcolm_knowledge` is
*decommissioned*, but nothing in the iteration accounts for its **existing consumers**.
The outcome is owned; its blast radius is not.

## Issue Quality

Implementation-ready, and materially sharper post-revision. Each issue names the exact
symbol it extends, cites an anchored line range, and states the P2 sub-phase it realizes.

- **M1-I2-01** now carries a fully-determined mapping (`dimension: 768`,
  `space_type: cosine`, `tier`/`uuid` keyword) — nothing is left to execution-time
  judgement. Correct.
- **M1-I2-03** is the strongest issue in the tree: it distinguishes the *two* mandatory
  migration steps (re-embed/reindex from OQ-001; `tier:field` fold-in + retirement from
  OQ-002) and refuses to let either degrade into a follow-up. It also correctly threads
  OQ-004: it consumes the vendored snapshot and reuses `M1-I1-07`'s bidirectional
  reconciliation rather than re-deriving it.
- **M1-I2-05** pre-identifies the count invariant as a "Concrete finding" — exactly the
  right altitude for a planning doc.

**Residual imprecision — three spots:**

1. **`M1-I2-01`'s field list is incomplete for the doc class `M1-I2-03` must absorb.**
   The mapping enumerates `tier`/`uuid`/`title`/`text`/`keywords`/`embedding`. But
   today's field-def documents (`rag.py:L135-L140` @`89b4dc56`) are
   `{text, field_name, category:"field", source:"mapi_fields"}`, and `search_knowledge`'s
   BM25 branch **boosts `field_name` ×3** (`rag.py:L215`) and returns it in `_source`
   (`rag.py:L219`). Folding those docs in as `tier:field` against a mapping with no
   `field_name` keyword silently drops the field that the existing field-search path
   ranks on. Either the mapping keeps `field_name` (+ `source`), or `M1-I2-03` states the
   projection it applies. Neither is written down.
2. **`M1-I2-03` says nothing about `mcp/malcolm_server.py`** — see Missing Issues. This is
   the one that has teeth.
3. **`M1-I2-05`'s citation points at the comment, not the assertion.** It cites
   `agent/tools.py:L637-L640`, which is a `#:` docstring comment *describing* the
   invariant. The executable assertion is `assert len(direct_names) == 16` at
   `api/project/ai/tests/test_tools.py:L773`. The bump is owned; the pointer is one hop
   short of where the failure will actually occur.

## Dependency Analysis

**Intra-iteration DAG:** `01 → {02, 03, 04}`, `02 → 03`, `03 → 04`, `04 → 05`, `05 → 06`.
Acyclic.

**Blocks / Blocked-by symmetry — verified pairwise, fully symmetric:**

| Edge | Source `Blocks` | Target `Blocked by` | Symmetric |
|---|---|---|---|
| 01 → 02 | ✓ | ✓ | ✓ |
| 01 → 03 | ✓ | ✓ | ✓ |
| 01 → 04 | ✓ | ✓ | ✓ **(round-1 finding fixed)** |
| 02 → 03 | ✓ | ✓ | ✓ |
| 03 → 04 | ✓ | ✓ | ✓ |
| 04 → 05 | ✓ | ✓ | ✓ |
| 05 → 06 | ✓ | ✓ | ✓ |

Round-1 flagged 01→04 as declared on `Blocks` but unmirrored on `Blocked by`. The revision
resolved it by **adding** `M1-I2-01` to `M1-I2-04`'s `Blocked by` (rather than dropping the
edge). Symmetric now, which is what the check demands. The edge remains *transitively*
redundant (01→03→04) but redundancy is not a defect — only asymmetry was.

**Cross-iteration edge `M1-I1-07 → M1-I2-03` — RECIPROCAL, verified on both ends:**

- `M1-I2-03`: `Blocked by: M1-I2-01, M1-I2-02, (cross-iteration) M1-I1-07` ✓
- `M1-I1-07` (`iteration-1-grounding-corpus-and-tier0.md:L113`):
  `Blocks: M1-I1-03; M1-I2-03 (cross-iteration — Iteration 2 grounding-corpus ingest)` ✓
- Also narrated in this iteration's Prerequisites, citing the OQ-004 resolution and
  correctly demoting cisagov#964 to a refresh concern.

**Stale echo (cosmetic, on the *other* file — not this one's to fix):** `M1-I1-07`'s Notes
still say "Iteration 2's `M1-I2-03` records this dependency **in prose** … the edge is
cross-iteration and does not participate in this iteration's Blocks/Blocked-by symmetry."
That sentence predates the field-level edge that both files now actually carry. The fields
are right; the prose describing them is a survivor of the pre-revision framing. Flagged for
the M1 milestone re-review, not for this iteration.

No cycles, no dangling IDs, no self-edges.

## Effort Assessment

`4×M (5–6h) + 2×S (3–4h)` = **26–32h**, midpoint ≈29h against a stated ≈28h. Consistent.
One-third-capacity cap holds (⅓ × 28h ≈ 9.3h; max issue = 6h ✓). All six estimated — no
INVEST *Estimable* violation. None exceeds 80h.

The estimates are plausible under "extend, don't build," but **two are now carrying more
than they did at round 1 without a re-estimate**:

- **`M1-I2-03` (M, 5–6h)** now owns *three* things: the corpus ingest, a **full re-embed +
  reindex** of every document, and the `tier:field` fold-in + `malcolm_knowledge`
  retirement. Re-embedding the whole corpus through a freshly-swapped Ollama model is not
  free wall-clock time, and the retirement has a consumer-migration tail (below). This is
  the issue most likely to slip, and it sits mid-DAG with `M1-I2-04` behind it. Not
  demanding a re-estimate — flagging it as the watch item.
- **`M1-I2-04` (M, 5–6h)** carries the only genuinely net-new surface in the iteration
  (the RRF/normalization search-pipeline; today's `rag.py` has *separate* BM25 and kNN
  paths, no fusion — `rag.py:L196-L220`). Correctly at the top of the band.

## Ordering

Pipeline-shaped and essentially forced: `01 → 02 → 03 → 04 → 05 → 06`. Little parallelism
is available, and that is a property of the work, not the plan.

One standing (non-blocking) note, carried from round 1 and now *stronger*: **`M1-I2-02` no
longer has a real data dependency on `M1-I2-01`.** The only coupling was "the embedder's
output dim must equal the mapping's `knn_vector` dimension" — and OQ-001 has since frozen
that to the literal **768** in both issues. The embedder swap (`_EMBED_DIM = 768`,
`OLLAMA_EMBED_MODEL=nomic-embed-text`, air-gap bake list) could be executed in parallel
with the mapping. Keeping the edge is harmless (symmetric, acyclic) and arguably encodes
"mapping is the contract" intent — but if execution wants a parallel lane, 02 is the one.

## Risks

- **Destructive reindex against live consumers (NEW, highest).** `create_knowledge_index()`
  is **delete-then-put** (`rag.py:L74-L80` — `await client.delete(...)` then `PUT`). It is
  called by `build_knowledge_base()` in `mcp/malcolm_server.py:L746-L761`, which then
  re-ingests **only** field descriptions. Repoint `_RAG_INDEX` to `malcolm-ai-grounding`
  (the natural implementation of `M1-I2-01`/`03`) and any invocation of that MCP path
  **deletes the entire grounding index — Tier-1 and Tier-2 dashboard docs included — and
  rebuilds it with field-defs only.** Silent, total, and trivially triggerable. The plan
  does not see this. See Missing Issues / Recommendation 1.
- **Embedding quality regression is unfalsifiable at this scale.** The swap from a 4096-d
  generative model's hidden states to a 768-d purpose-built embedder is *expected* to
  improve retrieval, but `M1-I2-06`'s "recall on a small seed grounding-query set" is the
  only gate, and a small seed set will not distinguish "the embedder is good" from "the
  seed set is easy." Real measurement is M2/P3's job — correct division of labour — but it
  means M1 ships the embedder decision on faith. Acceptable; worth stating.
- **RRF pipeline is net-new.** OpenSearch 3.5.0 (`Dockerfiles/opensearch.Dockerfile:L1` —
  verified) has it GA, but nothing in `rag.py` has ever created a search pipeline. Pipeline
  registration is a cluster-level side effect with its own lifecycle (who creates it, when,
  idempotently?) — unstated in `M1-I2-04`.
- **Field-def docs are embedding-less today.** `ingest_field_descriptions(...,
  include_embeddings=False)` defaults to *no* vectors (`rag.py:L87`, `L142-L143`). Folding
  them in as `tier:field` means the unified index will hold a document class with a null
  `embedding` — fine for a `tier:1`-filtered hybrid query, but `M1-I2-03` should say so
  rather than leave it to be discovered.
- **Vendored-snapshot staleness** (OQ-004): correctly downgraded to a refresh concern and
  mitigated by `M1-I1-07`'s CI reconciliation, which this iteration reuses rather than
  re-implements. Good posture.
- **Air-gap bakeability** of `nomic-embed-text`: called out in `M1-I2-02`. Good.

## Missing Issues

**One real gap — the retired index's consumers.** OQ-002 retires `malcolm_knowledge`.
`rag.py` is not a leaf: at `89b4dc56`, `api/project/ai/mcp/malcolm_server.py` imports
`search_knowledge`, `create_knowledge_index`, `ingest_field_descriptions`, and
`index_exists` (as `rag_index_exists`) at **L27**, and exposes them as:

- **`@mcp.tool() search_fields(query, k)`** (**L728-L743**) → `rag_index_exists()` guard
  (**L739**) then `search_knowledge(query, k=k)` (**L742**). Post-fold-in this must query
  the unified index **filtered `tier:field`**, or it will rank dashboard Tier-1/Tier-2 docs
  as if they were field definitions.
- **`build_knowledge_base()`** (**L746-L761**) → `create_knowledge_index()` (destructive)
  + `ingest_field_descriptions(...)`, returning a hardcoded `"index": "malcolm_knowledge"`
  (**L760**).

No issue in this iteration names that file. This is not a missing *outcome* — the
decommissioning outcome is owned by `M1-I2-03` — so it does not trip the "critical goal
coverage gap" → `needs-revision` trigger. It is a **missing scope clause inside an existing
issue**, and the fix is a paragraph in `M1-I2-03`'s Description plus one test case in
`M1-I2-06`. But left unstated it is a data-loss hazard, not a tidiness nit, so it is the
single highest-priority thing to fold in before execution.

Everything else the goal needs is present. No new issue is warranted (the MCP surface is a
consequence of the migration, not an independently-shippable outcome) — though if it were
split out, `M1-I2-03a: retire malcolm_knowledge & migrate its consumers` would be a
defensible seventh issue.

## OQ Bidirectional Linkage Check

**PASS — no mismatches.**

All 7 initiative OQs are `resolved` (`open-questions/index.md`, regenerated 2026-07-13;
the Active table is empty). **No issue in this iteration references an open OQ** — all six
`Open Questions` fields read `none`:

| Issue | `Open Questions` field | Status |
|---|---|---|
| M1-I2-01 | `none` | ✓ (was OQ-001 + OQ-002 in round 1) |
| M1-I2-02 | `none` | ✓ (was OQ-001 in round 1) |
| M1-I2-03 | `none` | ✓ |
| M1-I2-04 | `none` | ✓ |
| M1-I2-05 | `none` | ✓ |
| M1-I2-06 | `none` | ✓ |

**Reverse sweep (the potential false positive).** The resolved OQ files retain their
`blocks-issues:` frontmatter — `resolved/OQ-001-…md → blocks-issues: [M1-I2-01, M1-I2-02]`
and `resolved/OQ-002-…md → blocks-issues: [M1-I2-01]` — while those issues no longer name
the OQs in their `Open Questions` field. **This is not a linkage failure.** The SOP's
mandatory check is scoped to *active* blocking links; on a `status: resolved` OQ,
`blocks-issues` is a historical impact trace, and both files carry an explicit *Impact on
issues* section recording those same issues as **unblocked**. Identical convention to the
sibling `prop-dspy-route-0709` tree and to this tree's M2-I1 (round-2 reviewed 2026-07-13).

**Impact-clause audit — every stated impact actually landed** (this is where the M2-I1
revision slipped; this one does not):

| OQ | Stated impact | Landed in the iteration? |
|---|---|---|
| OQ-001 | M1-I2-01 unblocked; `knn_vector` = 768-d / cosine | ✓ Description + Notes |
| OQ-001 | M1-I2-02 unblocked; `nomic-embed-text`, env default, air-gap bake list | ✓ Description + Notes |
| OQ-001 | M1-I2-03 **needs updating** — reindex is mandatory, not conditional | ✓ "Two migration steps are **mandatory, not conditional**" |
| OQ-002 | M1-I2-01 unblocked; single index, `tier`+`uuid` keyword | ✓ Description + Notes |
| OQ-002 | M1-I2-03 **needs updating** — `tier:field` fold-in + **decommission** `malcolm_knowledge` | ✓ "part of this migration, not a follow-up" |
| OQ-002 | M1-I2-04 **clarified** — `tier:1`-filtered hybrid; `term uuid:X` same index, no cross-index join | ✓ Description + Notes |
| OQ-004 | cross-iteration edge to `M1-I1-07` | ✓ reciprocal on both files (see Dependency Analysis) |

7 of 7 impact clauses traced to the named issue. Clean.

## Label Compliance

**PASS.** Labels used — `opensearch`, `grounding`, `python`, `llm`, `integration`,
`testing` — all resolve against `labels.md` (generic set + initiative-specific extensions).
No unknown labels. `llm` on `M1-I2-02` ("embedder choice, Ollama") and `integration` on
`M1-I2-05` ("connecting two systems" — the retrieval layer to the agent tool surface) are
both apt.

## Issue ID Integrity

**PASS.** `M1-I2-01` … `M1-I2-06` — six IDs, unique, contiguous, all conforming to
`M<X>-I<N>-<seq>`. No collisions with `M1-I1-01…07` (separate iteration namespace), nor
with `M2-I1-*` / `M2-I2-*` / `M3-I1-*` / `M3-I2-*`. The revision introduced no new IDs here
(the net-new `M1-I1-07` belongs to Iteration 1). No format errors.

Note: the cited `agent/tools.py` docstrings reference `M2-I1-05`/`M2-I1-06` and
`M1-I2-04`/`M2-I2-XX` — those are **prop-langgraph-0513** issue IDs baked into shipped code,
not this tree's. Coincidental namespace overlap across initiatives; harmless, but worth
knowing when grepping the codebase for `M1-I2-04` during execution.

## Sizing Assessment

- **Issue count:** 6 (target 6–10 absent team sizing) — **within range ✓**; not `<3`, not `>10`.
- **Granularity outliers:** **all six** below the 8/80 lower bound — 01 M/5–6h · 02 S/3–4h ·
  03 M/5–6h · 04 M/5–6h · 05 M/5–6h · 06 S/3–4h. Fires the §1 hard `< 8h → merge` signal on
  every issue. No issue exceeds 80h.
- **Vertical slicing:** **pass.** "Tiered Retrieval" names an outcome (operational tiered
  grounding retrieval, reachable from the agent, guarded by tests), not an architectural
  layer. The *internal* decomposition is pipeline-shaped (mapping → embedder → ingest →
  retrieval → tools → tests), which reads layer-ish in isolation; the `sizing-rationale:`
  defends it as distinct reviewable seams, and the iteration as a whole still ships a
  vertical (a query enters through a `@tool` and comes back with a UUID + rationale).
- **Noun test:** **pass.** All six heads are artifact/outcome nouns — index mapping,
  embedder swap, ingest & reindex migration, retrieval, `@tool`s + signal, test suite. No
  verb-named non-spikes.
- **`sizing-rationale:` entries present:** one, in frontmatter — **disposition: plausible.**
  It invokes the §3 escape hatch by name; matches the documented initiative-wide convention
  (mirrored in this tree's M1-I1 and M2-I1, and in the sibling `prop-dspy-route-0709` M1/M3-I1);
  states the ~28h total ≈ one 8/80 work package; argues each issue is an independently-reviewable
  seam and names the *specific* couplings a merge would reintroduce (merging the embedder into
  the mapping would couple OQ-001's model decision to OQ-002's topology decision; merging
  retrieval into the tools would blur the `rag.py`-vs-`@tool` boundary) — that specificity is
  what makes it plausible rather than boilerplate; and confirms the ⅓-capacity cap (max 6h <
  9.3h ✓). The revision correctly updated it to cite both resolved OQs by date.

  Per §3, a §1 violation **with** a plausible rationale caps the verdict at
  **`pass-with-concerns`** — it is not a `needs-revision` trigger. Applied as such.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **yes** — "Cross-cutting doc references
  (form-at-time-of-reference)", 7 entries, all SHA-anchored at `89b4dc56`.
- **Reference inventory:** **~29 total (7 preamble + ~22 in per-issue Notes/Descriptions) —
  29 anchored, 0 unanchored.** Every in-repo reference carries the full
  `github.inl.gov:SMART/malcolm@89b4dc56:<path>:L…` form, or the tree-wide `…:L…` elision
  whose SHA-bearing full form appears earlier in the same Notes block or the preamble. Two
  bare inline shorthands in Descriptions (`connections.py:56`, `rag.py:21`) are each backed
  by a fully-anchored form in the same issue's Notes — acceptable.
- **Unanchored references requiring revision:** **none.**
- **High-impact spot-check results — all resolved with `git show 89b4dc56:<path>` and line
  numbers verified** (commit exists; all cited paths present):

| Reference | Resolves to | Result |
|---|---|---|
| `api/project/ai/rag.py:L20-L21` | `# dimension depends on the model (llama3.1:8b is 4096)` / `_EMBED_DIM = 4096` | **PASS** — grounds "reindex mandatory" |
| `api/project/ai/rag.py:L60-L67` | `"embedding": {"type": "knn_vector", "dimension": _EMBED_DIM, "method": {"name": "hnsw", "space_type": "l2", "engine": "lucene"}}` | **PASS** — `l2` confirmed; **both** immutable properties change → reindex genuinely unavoidable |
| `api/project/ai/rag.py:L43-L83` | `create_knowledge_index()`, incl. `_RAG_INDEX = 'malcolm_knowledge'` (L23) and the **delete-then-put** at L74-L80 | **PASS** (and see Risks — the destructiveness is real and unremarked) |
| `api/project/ai/rag.py:L26-L40` | `get_embedding()` — httpx `POST {_OLLAMA_URL}/api/embeddings`, **no litellm** | **PASS** — runtime-purity claim holds |
| `api/project/ai/rag.py:L185-L240` | `search_knowledge(query, k=5, method="text")` — `method="text"` **is** the default (BM25 fallback claim verified); separate `knn` branch at L196-L206; **no fusion** → RRF correctly identified as net-new | **PASS** |
| `api/project/ai/connections.py:L56` | `OLLAMA_EMBED_MODEL = os.environ.get("OLLAMA_EMBED_MODEL", "llama3.1:8b")` | **PASS** |
| `api/project/ai/agent/tools.py:L252-L275` | `@tool("opensearch:search", args_schema=_OSSearchArgs)` — the registration idiom | **PASS** |
| `api/project/ai/agent/tools.py:L618-L635` | `_DIRECT_TOOLS` tuple — counted: **exactly 16** entries (L619-L634) | **PASS** — 16→18 arithmetic verified |
| `api/project/ai/agent/tools.py:L637-L640` | the `#:` comment "Canonical set of the 16 direct-HTTP tool names… `len(_DIRECT_TOOL_NAMES) == 16`" + the `frozenset` binding | **PASS with caveat** — this is the *comment*; the executable assertion is elsewhere (see below) |
| `Dockerfiles/opensearch.Dockerfile:L1` | `FROM opensearchproject/opensearch:3.5.0` | **PASS** — 3.x → normalization/RRF pipeline GA |
| proposal `:L235-L272` (P2) | P2.1 index+embedder / P2.2 tiered retrieval / P2.3 tools+signal / Deliverables — matches the iteration's four-clause goal 1:1 | **PASS** |
| proposal `:L239-L247` (P2.1) | "Extend `rag.py` to a single `malcolm-ai-grounding` index… **this forces a reindex**… retiring the standalone `malcolm_knowledge`" | **PASS** |
| proposal `:L249-L256` (P2.2) | Tier-1 hybrid RRF filtered `tier:1`; Tier-2 `term uuid:X`; per-panel chunking | **PASS** |
| proposal `:L258-L264` (P2.3) | the two `@tool` names + "emits which tier answered" | **PASS** |

- **Missing standard references:** **one.** Every subsystem the iteration *knows* it touches
  is anchored — but the iteration touches `api/project/ai/mcp/malcolm_server.py` **without
  knowing it** (via the `malcolm_knowledge` retirement), and therefore cites it nowhere. Add
  an anchored reference to `…:api/project/ai/mcp/malcolm_server.py:L27,L728-L761` in
  `M1-I2-03`'s Notes alongside the scope clause.
- **Reference-precision note (not a defect):** the proposal at `:L261` names `build_all_tools`
  as the audit-wrapping factory; the actual factory is `build_direct_tools` (with
  `build_all_tools` composing it + `core:next_page` + MCP). The iteration silently uses the
  correct symbol throughout — a good catch by the author, carried forward from round 1.

## Runtime-Invariant Verification (task-critical)

Both invariants this re-review was asked to confirm against real code — **verified at
`89b4dc56`**.

**1. The `_DIRECT_TOOL_NAMES` count invariant — OWNED, with a pointer imprecision.**

- The `_DIRECT_TOOLS` tuple (`agent/tools.py:L618-L635`) contains **exactly 16** tools.
  Adding `grounding:search_dashboards` + `grounding:get_dashboard_detail` → **18**.
  Arithmetic confirmed.
- **An issue does own the bump.** `M1-I2-05`'s Description: *"Update the `_DIRECT_TOOL_NAMES`
  count invariant (the module hardcodes 16; adding two makes 18 — the
  `len(_DIRECT_TOOL_NAMES) == 16` assertion and its test must move to 18)"*, restated in its
  Notes as a "Concrete finding," and `M1-I2-06` case 3 re-asserts the updated count. **This
  is not a coverage gap.** The handoff's worry is discharged.
- **Caveat (worth one line of text):** `agent/tools.py:L637-L639` is a **comment**, not an
  assertion. The executable statement that will fail is
  **`assert len(direct_names) == 16` at `api/project/ai/tests/test_tools.py:L773`**
  (`test_f_all_direct_tools_present_after_pipeline`). `M1-I2-05` should cite that file:line
  so execution goes straight to it.
- **Secondary surface nobody has flagged (soft, silent):** `test_tools.py:L103-…` defines
  `_DIRECT_TOOL_MIN_ARGS`, a curated per-tool min-args map that drives two parametrized
  audit-wrap tests (`L199`, `L217`) — parametrized over **the map's own keys**, not over
  `build_direct_tools()`. So the two grounding tools will **not** break those tests; they
  will **silently skip** them, leaving `M1-I2-05`'s central claim ("auto audit-wrapped")
  untested for exactly the two tools it adds. Add both to `_DIRECT_TOOL_MIN_ARGS` as part of
  `M1-I2-06`.
- Benign: `test_tools.py:L750` asserts `len(all_tools) >= 17` (inequality — unaffected).
  `tools_registry.py:L44,L166` and `test_e2e_workflow.py:L33,L46` say "16 direct tools" in
  **prose only** — cosmetic, worth a sweep during `M1-I2-05`.

**2. The mandatory reindex — GROUNDED and OWNED.**

- Existing state is genuinely **4096-d** (`rag.py:L21`, `_EMBED_DIM = 4096`) and genuinely
  **`l2`** (`rag.py:L65`, `"space_type": "l2"`), on index `malcolm_knowledge`
  (`rag.py:L23`). Target is **768-d / cosine**. Both `dimension` and `space_type` are
  immutable on an existing OpenSearch mapping, so the plan's "no in-place upgrade path
  exists" is **correct, not defensive**.
- `M1-I2-03` owns it unconditionally: *"Two migration steps are **mandatory, not
  conditional**"* — and its Notes repeat the immutability argument rather than gesturing at
  it. The reindex ships. ✓
- **`malcolm_knowledge` decommissioning is likewise owned**, in the same issue, with the
  explicit anti-deferral clause *"part of this migration, not a follow-up."* Not dangling. ✓
  What is **not** owned is the migration of that index's two live consumers — see Missing
  Issues.

## Recommendations

1. **(must fold in before execution — the one with teeth)** Extend **`M1-I2-03`**'s
   Description with a **consumer-migration clause** for the `malcolm_knowledge` retirement.
   `api/project/ai/mcp/malcolm_server.py` imports the `rag.py` surface at **L27** and exposes
   it as `@mcp.tool() search_fields` (**L728-L743**) and `build_knowledge_base()`
   (**L746-L761**). Two concrete consequences:
   - `search_fields` must query the unified index **filtered `tier:field`**, or it starts
     ranking dashboard docs as field definitions.
   - `build_knowledge_base()` calls `create_knowledge_index()`, which is a **delete-then-put**
     (`rag.py:L74-L80`) and then re-ingests **field defs only**. If `_RAG_INDEX` is repointed
     to `malcolm-ai-grounding` and this path is left alone, **invoking it wipes the entire
     grounding index.** Either make index creation non-destructive/idempotent, or split the
     grounding-index lifecycle away from `create_knowledge_index()`, or retire
     `build_knowledge_base()` outright — but decide it in the plan, not at 2am.
   Add a matching regression case to **`M1-I2-06`** (e.g. "the field-search path returns only
   `tier:field` docs" and/or "index creation is not destructive to existing grounding docs").
2. **(concern)** **`M1-I2-01`**: add `field_name` (keyword) — and `source` if the provenance
   is still wanted — to the mapping's field list, **or** have `M1-I2-03` state the projection
   it applies when folding field-defs in. Today's field-def docs are
   `{text, field_name, category:"field", source:"mapi_fields"}` (`rag.py:L135-L140`) and the
   BM25 path **boosts `field_name` ×3** (`rag.py:L215`); the proposed mapping has no
   `field_name`, so the fold-in silently drops the field the existing search ranks on.
3. **(precision)** **`M1-I2-05`**: cite **`api/project/ai/tests/test_tools.py:L773`**
   (`assert len(direct_names) == 16`) as the concrete assertion to bump. The currently-cited
   `agent/tools.py:L637-L640` is the comment that *describes* the invariant, not the code that
   *enforces* it. While there, note the prose "16 direct tools" strings in
   `agent/tools.py:L637,L644`, `agent/tools_registry.py:L44,L166`, and
   `tests/test_e2e_workflow.py:L33,L46`.
4. **(test-coverage gap)** **`M1-I2-06`**: add `grounding:search_dashboards` and
   `grounding:get_dashboard_detail` to **`_DIRECT_TOOL_MIN_ARGS`** (`test_tools.py:L103`).
   Those parametrized audit-wrap tests iterate the map's keys, not the tool registry — so the
   two new tools would otherwise be silently exempt from the very audit-wrapping guarantee
   `M1-I2-05` claims for them.
5. **(clarify)** **`M1-I2-04`**: state who creates the RRF/normalization **search pipeline**
   and when (it is a cluster-level object with its own lifecycle, idempotency, and air-gap
   story — nothing in `rag.py` has ever created one). One sentence is enough.
6. **(clarify)** **`M1-I2-03`**: note that field-def documents are ingested **without
   embeddings** by default (`include_embeddings=False`, `rag.py:L87`), so the unified index
   will legitimately hold `tier:field` docs with a null `embedding` — expected, not a bug, but
   better stated than discovered.
7. **(optional)** **`M1-I2-02`**: now that OQ-001 has frozen the dimension to the literal 768,
   the `Blocked by: M1-I2-01` edge encodes intent rather than a data dependency. If a parallel
   lane is wanted at execution, this is the one issue that can start immediately. Non-blocking
   either way.
8. **(no action)** **Sizing.** The all-issues-below-8h estimates are a deliberate,
   initiative-consistent convention with a plausible, specifically-argued `sizing-rationale:`.
   Per §3 this caps the verdict at `pass-with-concerns` and requires no change. Noted so the
   M1 milestone re-review sees it acknowledged.
9. **(out of scope for this file — for the M1 milestone re-review)** `M1-I1-07`'s Notes still
   say Iteration 2 records the cross-iteration dependency "in prose"; both files now carry it
   as a proper reciprocal `Blocks`/`Blocked by` field pair. Also, `milestone-index.md` still
   shows pre-resolution OQ *leanings*. The iteration files are correct; those two are stale.

**Round-1 findings — closed out explicitly:**

| Round-1 finding | Status |
|---|---|
| **Rec 1** — 01→04 `Blocks`/`Blocked by` asymmetry | **FIXED.** `M1-I2-04` now declares `Blocked by: M1-I2-01, M1-I2-03`. Graph fully symmetric. |
| **Rec 2** — `M1-I2-06` did not assert the `tier_hit` emission | **FIXED.** `M1-I2-06` case (5): "tier-hit signal emission — both grounding tools emit the `tier_hit` signal… asserted explicitly because it is load-bearing for M2's corpus-fitness eval (P3) and M3's telemetry (P5)." Exactly the ask. |
| **Rec 3** — note that 02 can parallel 01 once OQ-001 resolves | **Not taken.** Restated here as Rec 7 (optional, non-blocking) — and now *more* true, since OQ-001 froze the dimension to a literal. |
| **Rec 4** — sizing: no action | **Carried.** Still plausible, still caps at `pass-with-concerns`. |
| Round-1 primary risk — "OQ-002 could flip to per-tier, turning Tier-2 into a cross-index join" | **RESOLVED.** OQ-002 → single index; `M1-I2-04` now states "no cross-index join" outright. |

**Verdict: `pass-with-concerns`.** No structural blocker: linkage passes, IDs are unique, the
DAG is acyclic and symmetric (including the new cross-iteration edge), goal coverage is
complete, and the two OQ-bound mandates (reindex, decommissioning) are genuinely owned rather
than gestured at. Recommendations **1 and 2 are cheap text edits that should land before
execution** — 1 in particular, because the delete-then-put in `create_knowledge_index()` makes
an unmigrated `build_knowledge_base()` a live index-wiping hazard rather than a loose end.
Recommendations 3–6 are precision improvements that will save execution-time archaeology.
