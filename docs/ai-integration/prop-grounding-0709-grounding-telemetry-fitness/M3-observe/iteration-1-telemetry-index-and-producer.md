---
title: "Iteration 1: Telemetry Index and Producer"
type: note
permalink: prop-grounding-0709/planning/m3-observe/iteration-1-telemetry-index-and-producer
sop-version: 1.3
tags: [planning, milestone-3, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-5h). This is a
  deliberate initiative-wide scale convention (shared with the sibling
  prop-dspy-route-0709 tree and the M1/M2 grounding iterations), NOT
  under-decomposition: the iteration totals ~16h (about two 8/80 work packages),
  each issue is a distinct independently-reviewable outcome across the
  schema-contract / bootstrap-and-rollover / producer-drain / cross-proposal-T6-seam /
  integrity-validation boundaries (merging would blur those seams), and no issue
  exceeds the one-third-iteration-capacity cap. Hours reflect solo-dev +
  Claude-assisted execution against an already-shipped substrate (audit
  middleware + checkpoint bootstrap). Justified exception to the section-1 8h
  floor per sizing-heuristics section-3.
---

# Iteration 1: Telemetry Index and Producer

**Milestone:** M3 — observe
**Goal:** A **new** `malcolm_ai_telemetry-*` fact-table index exists — an explicit (non-`dynamic:true`) mapping carrying the P5.1 field set (`event_type`, `node_name`, `tool_name`, `params_redacted`, `outcome`, `size`, `user_decision`, `destructive`, `duration_ms`, `model_id`, `surface`, `traceId`+`thread_id` join keys, and the corpus-fitness fields `tier_hit`/`tier_expected`/`tier_correct`/`route_confidence`), registered with a rollover write-alias at checkpoint-bootstrap time — and a producer drains the deferred audit-middleware write into it, with `prop-dspy-route-0709/T6` confirmed to align to the same underscore-named index with no rename.
**Estimated Effort:** ≈16h (≈2d) — 4×S + 1×M

This iteration realizes proposal `prop-grounding-0709/P5.1` (telemetry index) and `prop-grounding-0709/P5.2` (producer drain). It stands up the fact table and the write path; Iteration 2 adds the dashboards, ISM retention, and query hashing/redaction on top. **It does not extend `malcolm_ai_traces` (OTel/Data-Prepper-locked, `dynamic:true`) or `malcolm_ai_checkpoints` (`dynamic:strict` opaque blobs)** — a net-new fact-table index, per the proposal. The **roadmap** OQ-003's naming half is already resolved in the proposal to `malcolm_ai_telemetry-*` (underscore, matching the repo convention) — not to be confused with this tree's OQ-003 (Tier-0 area grouping) — and this iteration does not re-open it; its coupling half is this tree's OQ-006, resolved below.

**Parallelism / soft dependency:** M3 is **parallel-safe with M1** — the index, bootstrap wiring, and producer drain depend only on the already-shipped audit middleware and checkpoint bootstrap, not on M1/M2 deliverables. The `tier_*`/`route_confidence` columns, however, are the *corpus-fitness closed loop* whose values are **produced by M1's tier-hit emit (P2.3) and M2's tier-attribution (P3.3)** — a **soft** dependency: the schema is authored here so the offline eval and the runtime telemetry share one signal definition, but the fields simply stay unpopulated until M1/M2 land. Per the **OQ-007 resolution (2026-07-13, rcooley)**, that shared definition is now fixed: **`tier_expected` is a labeled field carried by M2's corpus-fitness eval corpus (the join), and this runtime telemetry mirrors the identical definition** — same field semantics, same allowed values — so offline↔runtime rows are apples-to-apples. **No runtime heuristic** infers it; the field is simply nullable/absent for unlabeled live queries.

**Cluster coupling:** per the **OQ-006 resolution (2026-07-13, rcooley)**, this telemetry index is **co-located on Malcolm's existing OpenSearch cluster** (same-cluster) — the agent-introspection surface (`M3-I2-04`) must query it at runtime, which is the deciding constraint. The **failure-mode coupling is explicitly accepted** (if Malcolm's OpenSearch is degraded, AI telemetry degrades with it) as the cost of introspection, and belongs in M3's `risk-acceptance-log.md`. No isolated telemetry cluster, no second client/credential path.

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P5 (milestone M-A2): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L366-L408`
- P5.1 index + field list + "do not extend traces/checkpoints": `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L370-L382`
- P5.2 producer drain: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L384-L389`
- Cross-cutting telemetry-index row (P5 owns, T6 co-produces): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L160`
- Deferred audit write + graph-end-drain option (b): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L52-L68`
- Bootstrap template-registration pattern to mirror: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/bootstrap.py:L117` (`_put_traces_template`), `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/bootstrap.py:L182` (prefix env in `main()`)
- Traces template is `dynamic:true` (do-not-extend): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/traces_index_template.json:L14`
- Checkpoints template is `dynamic:strict` opaque blobs (do-not-extend): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/index_template.json:L14`
- Sibling T6 routing-telemetry (co-producer that aligns here): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L251-L262`
- Format/quality model for this tree: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/M1-measure/iteration-1-eval-corpus-and-scoring.md`

## Prerequisites

- **None hard within the initiative** — M3 is parallel-safe with M1/M2; the substrate this iteration extends (audit middleware `agent/middleware/audit.py`, checkpoint bootstrap `agent/checkpoint/bootstrap.py`) already ships from `prop-langgraph-0513`.
- **Soft:** the `tier_hit`/`tier_expected`/`tier_correct`/`route_confidence` columns are populated by M1 (P2.3 tier-hit emit) and M2 (P3.3 tier-attribution); authored here as unfilled schema. Their **definition** is already settled (OQ-007, below), so the schema is authoritative even while the values are pending.
- **All Iteration-1 open questions are resolved** — **OQ-006** (telemetry cluster coupling + retention/redaction tunability) and **OQ-007** (`tier_expected` labeling source, shared with M2) were both decided on **2026-07-13 by rcooley**. OQ-006: telemetry **co-locates on Malcolm's existing OpenSearch** (same-cluster; failure-mode coupling explicitly accepted), with the ISM retention window and redaction depth **customer-tunable via env** (the tunability clauses land in Iteration 2). OQ-007: **`tier_expected` is the eval-corpus label** (join, Option A) authored in M2's `M2-I1-01`, and **this iteration's runtime telemetry mirrors the identical definition** — no runtime heuristic. Both decisions are folded into `M3-I1-01` and `M3-I1-02`; **no issue in this iteration carries an open OQ.** The reciprocal `blocks-issues` edges are recorded on the resolved OQ files (OQ-006 → `M3-I1-02`; OQ-007 → `M3-I1-01`).

## Execution corrections (2026-07-17) — BINDING over the pre-execution issue text

Kickoff pre-flight per [[feedback_multi_agent_execution]] rule 22: every code citation in this
file was re-opened at its cited range against `langchain-poc @ 89e498d1` — **146 commits** past
the `@89b4dc56` anchors. Corrections below are **binding**; where they conflict with the issue
prose above, these win.

**⭐ THE HEADLINE, AND IT INVERTS THE SIBLINGS' LESSON: the anchors did NOT rot — the CLAIMS did.**
8 of 10 code citations are **byte-exact** after 146 commits (M3-I2's are 6/7; the proposal's are
10/10). The sibling trees found 13 and 5 false premises *from line drift*; this tree found **zero**
worth fixing. **A mechanical line-check would have passed this plan clean.** Every real defect is
semantic: the cited line still says what it said, but the claim *about* it is untrue. ⇒ Rule 22's
mechanical anchor-check is **necessary but not sufficient** — it verifies that a citation still
*points* somewhere, never that the sentence built on it is *true*. Feed this to the SOP amendment.

### False premises found (verified in-pass; operator independently re-verified 1, 2, 5)

1. **`tier_hit` HAS NO DATA PATH — this would have shipped a permanently-null column.** Issue
   `M3-I1-03` says the drain carries "the tier-hit signal emitted by the M1 grounding tools." It
   cannot. The tools emit it in their **return dict** (`agent/tools.py:659` `"tier_hit": "1"`,
   `:678` `"tier_hit": "2"`), but `_build_result_summary` (`agent/middleware/audit.py:258-309`)
   records **only** `outcome`/`node_name`/`size`/`first_row_keys`/`error` and drops it, and
   `AuditEntry` (`agent/state.py:38-60`) is `model_config = ConfigDict(frozen=True)` with exactly
   6 fields — nowhere to put it. A drain sourced from `state.audit_trail` emits `tier_hit: null`
   forever. **This is species 5 of [[feedback_hermetic_test_blind_spots]]** (a number that looks
   like a measurement but isn't), caught pre-execution for once rather than in Phase 3.
   → **RESOLVED by operator decision D1, below.**
2. **`route_confidence` HAS NEVER EXISTED IN CODE.** The proposal (`:381`) groups it with the tier
   triple as though M2 mirrors all four; **it does not**. `corpus_fitness_tier_emit.py`
   (`TierAttributionDoc`, `:187-214`, `extra="forbid"`) implements exactly `tier_hit` /
   `tier_expected` / `tier_correct` — a **triple, not a quartet**. Repo-wide
   `grep route_confidence` over `*.py`/`*.json`/`*.yml` → **0 hits** (operator re-verified; it
   lives only in planning prose and the proposal). There is **no producer and no offline mirror**.
   OQ-007's "one shared definition" guarantee covers **three** fields.
   → `M3-I1-01` maps `route_confidence` as **nullable, explicitly unpopulated**, disclosed as
   having no producer. It is **not** part of the OQ-007 mirror claim. Do not describe the mapping
   as "mirroring M2" for this field — that sentence would be false the day it is written.
3. **The T6 citation is misattributed AND the contract contradicts itself.**
   `dspy-optimized-routing-07-09-2026.md:L251-L262` does **not** contain the quoted "must align
   before landing to avoid a rename later" — that phrase is at **`:152`** (a cross-cutting table
   row). Worse: T6's *actual* stated mechanism (`:251-256`) is **"the existing OTel→OpenSearch path
   (`api/project/ai/agent/tracing.py`)"** — which **P5.1 explicitly forbids extending**
   (`traces` is OTel/Data-Prepper-locked, `dynamic:true`). A **shared writer helper does not fit a
   producer specced to emit via OTel spans.** Also: `:255` still spells the index
   **`malcolm-ai-telemetry-*` with HYPHENS** — the exact rename OQ-003 exists to prevent. And
   "co-producer" is **not the sibling's word** (it appears only in *our* proposal, `:160`/`:389`) —
   the role is assigned to them, never accepted. → **RESOLVED by operator decision D4, below.**
4. **The rollover write-alias is NOT net-new** (this file `:65` and the milestone-index Phase-4
   finding both claim it is). The `is_write_index` alias idiom already ships **three times**:
   `tests/eval/matrix_runner.py:472`, `tests/eval/corpus_fitness_tier_emit.py:305`,
   `tests/benchmark_to_opensearch.py:254` — all `INDEX = f"{PREFIX}-000001"` / `ALIAS = PREFIX`
   with `already_exists` tolerance. **Mirror that proven idiom; do not invent one.** What IS
   genuinely net-new is the **ISM rollover policy** (M3-I2-02) — the plan conflated the two.
   *Confirmed true:* no ISM policy exists anywhere in `api/`; `malcolm_ai_telemetry` has no index,
   template, or creating code. `tests/benchmark_to_opensearch.py:24` already **reserves** the name
   as "the planned runtime fact table."
5. **`size` will be a CONSTANT `4` for exactly the grounding tools M3 cares about.**
   `_ROW_KEYS` (`agent/middleware/audit.py:204`) is `("rows", "documents", "sessions")`; the
   grounding tools return `dashboards` / `panels`. Neither matches, so
   `_result_size_and_first_keys` falls through to `return len(result), None` (`:239`) — `size` =
   the **dict-key count**, and `first_row_keys` = `None`. The plan's `result_summary`→`size`
   mapping (`:75`) therefore emits a meaningless constant. → `M3-I1-03` must either extend
   `_ROW_KEYS` with `("dashboards", "panels")` or map `size` as null for these tools. **Do not
   ship the constant 4** — a `4` reads as a measurement; it isn't one.

### Anchor corrections (all minor — the symbols survived)

- `bootstrap.py:117` `_put_traces_template` → **`def` is at `:116`** (`:117` is its docstring). Off-by-one.
- `bootstrap.py:182` "prefix env in `main()`" → **incomplete**: `main()` reads **two** env vars,
  `AI_CHECKPOINT_INDEX_PREFIX` (`:182`) **and** `AI_TRACES_INDEX_PREFIX` (`:183`). The full pattern
  `M3-I1-02` must mirror for `AI_TELEMETRY_INDEX_PREFIX` is **`:182-183` plus the paired calls at
  `:193-194`**.
- `api/project/ai/audit.py:75` "async write style to reuse" → `:75` is `async def log_tool_call`, a
  **wrapper that only delegates**; the reusable async-httpx write body is **`:46-56`** inside
  `log()`. ⚠️ **`log_tool_call` has ZERO callers repo-wide — it is dead code.** Do not model the
  drain on an unexercised path without saying so.
- **SURVIVED byte-exact** (do not re-check): `middleware/audit.py:52-68`, `:162`, `:178`;
  `traces_index_template.json:14` (`dynamic:true`); `index_template.json:14` (`dynamic:strict`);
  `audit.py:22`; `tracing.py:364-380` (the "no ISM rollover yet" comment is real and quoted correctly).

### Inherited-machinery truths (consume, do not rebuild)

- **⚠️ `ship_matrix_cells` is in `tests/eval/matrix_runner.py:508`, NOT in `benchmark_to_opensearch`**
  (which ships `ship_run(record)` at `:292` for the *routing* benchmark). Three shippers exist, each
  owning its own `BENCHMARK`/`PREFIX`/`TEMPLATE`, sharing only `credentials()`/`_session()`.
  *(This corrects an error in the operator's own carried notes — logged as evidence for rule 21.)*
- `_session()` (`benchmark_to_opensearch.py:158-165`) returns **`None` when no creds**, which is what
  makes shipping self-disable. `credentials()` (`:140-155`) prefers env, else parses the curlrc via
  `malcolm_utils.ParseCurlFile` — the value **is quoted** (`user: "u:p"`).
- **⚠️ THE SILENT-DROP HAZARD IS `cell_to_doc`-SPECIFIC, NOT a property of `dynamic:strict`.**
  `matrix_runner.py:446-459` projects `{k: v for k, v in cell.items() if k in mapped and v is not None}`
  **before** the bulk request, so an unmapped column never reaches OpenSearch and strict never fires.
  Note `and v is not None` **also drops null-valued mapped fields** — directly relevant to the nullable
  `route_confidence`/`tier_hit` columns above. **`matrix_runner.py:228-229` asserts strict "fails
  loudly" — that comment is FALSE**; the correct description is 46 lines later at `:274-281`. Two
  comments in one file assert opposites. **If M3-I1-01/03 copy the projection pattern, they must copy
  a `CI_COLUMNS`-style pinning test with it.**
- `tier_hit` enum is `Literal["1","2","none"]` (`corpus_fitness_tier_emit.py:200`), **but the runtime
  tools can only ever emit `"1"` or `"2"`** — `"none"` is an eval-side computed value. A runtime
  mapping mirroring the eval enum will never see `"none"` from the tool path. Mirror the enum for
  apples-to-apples comparison, but **do not write a test asserting runtime emits `"none"`.**

### Operator decisions — 2026-07-17, rcooley. Do not re-litigate.

- **D1 — `tier_hit` reaches the drain via `_build_result_summary`.** Add `tier_hit` to the compact
  JSON that `_build_result_summary` (`middleware/audit.py:258-309`) encodes into
  `AuditEntry.result_summary` (which is a **`str`**, `state.py:55` — verified). This is **additive
  and leaves the frozen `AuditEntry` untouched**; that model is langgraph-0513 substrate shared
  beyond this initiative, and mutating it is out of scope. ⚠️ **`_build_result_summary` is bounded by
  `_RESULT_SUMMARY_MAX_LEN` and sheds fields on overflow** (`first_row_keys` first, then `error`
  truncated) — **`tier_hit` MUST join the never-dropped set**, or it silently vanishes on large
  results and we ship the null column by a different door. A regression test must cover the
  overflow path, not just the happy path.
- **D4 — `M3-I1-04` is REDUCED to a contract note; no shared writer helper is built.** Building a
  writer helper against a producer specced to emit via OTel spans would be machinery for a
  mechanism that contradicts P5.1. Instead: (a) write the boundary note **into the sibling's
  planning tree** addressed to *whoever executes dspy T6* — per rule 20, the agreement's purpose is
  to bind a session that does not exist yet, so a note in *our* tree or a scratchpad would
  evaporate; (b) **fix the hyphenated `malcolm-ai-telemetry-*` at its source** (`:255`) to the
  resolved underscore name — that is the rename OQ-003 exists to prevent, and it is one character.
  `M3-I1-04` already `Blocks: none`, so this de-scoping costs the DAG nothing.

  > **⚠️ EXECUTION FINDING (2026-07-17, M3-I1-04) — D4's clause (b) was itself built on a false
  > premise, and was NOT executed as written. Two corrections:**
  >
  > **(i) The sibling's OQ-003 is RESOLVED, and it resolved AGAINST us — T6 is not a co-producer
  > of this index at all.** `prop-dspy-route-0709-dspy-optimized-routing/open-questions/resolved/OQ-003-telemetry-index-coupling.md`
  > (`status: resolved`, decided **2026-07-09 by rcooley**, Phase 7) chose **Option C — isolated
  > `malcolm_ai_routing-*` now, alias toward `malcolm_ai_telemetry-*` later**, explicitly rejecting
  > Option A (shared/A2-aligned). So T6 does **not** write into `malcolm_ai_telemetry-*`; it writes
  > its own index and aliases later. **Our proposal's cross-cutting row calling T6 a "co-producer"
  > of this index (`grounding-telemetry-fitness-07-09-2026.md:160`, `:389`) contradicts an
  > operator-resolved OQ that predates it by zero days — and *we* are the stale side.** This is the
  > 4th false premise under `M3-I1-04` and the deepest: the whole "shared writer helper so both
  > producers write one index" framing was answered *no* on 2026-07-09, before M3 was planned.
  > D4 cancelled the helper for the right reason (the OTel/`traces` conflict) but arrived at it via
  > the wrong route; OQ-003 alone was already dispositive. **Do not re-raise the helper.**
  >
  > **(ii) The `:255` hyphen fix was NOT applied — "it is one character" is false.** Per resolved
  > OQ-003, T6's target index is **`malcolm_ai_routing-*`**, not `malcolm_ai_telemetry-*`. Rewriting
  > `:255` to the underscore telemetry name would have written a *newly false* sentence into a
  > `Status: Stable` proposal — encoding Option A, the option OQ-003 rejected. Additionally:
  > `dspy-optimized-routing-07-09-2026.md` is **`Status: Stable` / `Stabilized: 2026-07-09`**, and
  > this initiative already committed **in writing** not to edit it — `proposals/prop-grounding-0709/supersession-patches.md:121-130`:
  > *"No edit is pushed onto the stable sibling from this session; recorded here for the sibling's
  > owner to reconcile at a stable point (SOP supersession-of-stable-sibling guidance)."* The house
  > pattern for a superseded spelling is **mark, don't rewrite** — proven by roadmap A2 itself, where
  > Patch 2's marker (`2026-06-10-post-cutover-roadmap-exec-summary.md:54-59`) says *"the hyphenated
  > spelling below is superseded"* and the hyphen at `:61` is **deliberately left standing**. Even the
  > DRAFT roadmap was not body-edited. **Every remaining `malcolm-ai-telemetry` hit repo-wide is a
  > deliberate quotation of the superseded spelling** (audit reports, research notes, resolved OQ-003's
  > own supersession sentence, and `tests/test_telemetry_index_template.py:33,118` which documents the
  > sibling's spelling on purpose) — a blanket `grep`-and-replace would have destroyed meaning, not
  > fixed a rename. The correction is already landed at the true source (roadmap A2, the origin of the
  > hyphen; `:255` merely *quotes* A2) and is already acknowledged in the sibling's own resolved OQ-003.
  > **Where the hyphen is live, normative, and binding — `M1-I3-04`'s description at
  > `…/M1-measure/iteration-3-hardening-and-telemetry.md:73` — it is flagged in the boundary note
  > rather than silently rewritten, because fixing the character there would encode Option A too.**
- **D-route_confidence — map nullable + disclose** (see false premise 2). Consistent with the
  initiative's standing rule: *an unmeasured value must be `None` + an explicit status, never `0.0`,
  never a silently-absent key.*
- **D-env-naming — `AI_TELEMETRY_*`**, matching the `AI_CHECKPOINT_INDEX_PREFIX` /
  `AI_TRACES_INDEX_PREFIX` precedent in the same `main()` this issue extends. NB Malcolm ships a
  separate deployment-level `INDEX_MANAGEMENT_*` convention (`config/arkime.env.example:24-36`,
  applied by `arkime/scripts/initarkime.sh:68-73`) — **deliberately not reused**: it is Arkime-scoped
  and would couple AI-telemetry retention to session-data retention, which have different budgets.
  Its `INDEX_MANAGEMENT_RETENTION_TIME=90d` default does, however, anchor M3-I2-02's default to the
  **top of the plan's 30–90d band**.

## Issues

### M3-I1-01: Telemetry fact-table index template

- **Description:** Author a **new** `malcolm_ai_telemetry_index_template.json` (alongside the existing `index_template.json` and `traces_index_template.json`) with `index_patterns: ["malcolm_ai_telemetry-*"]` and an **explicit** (not `dynamic:true`) mapping covering the P5.1 field set: `event_type` (keyword: `ask|tool_call|hitl_decision|route`), `node_name`, `tool_name`, `params_redacted`, `outcome`, `size` (long), `user_decision`, `destructive` (boolean), `duration_ms` (long), `model_id`, `surface`, the `traceId`+`thread_id` join keys, the corpus-fitness columns `tier_hit`/`tier_expected`/`tier_correct` (keyword/boolean) + `route_confidence` (float), and `query_hash` (keyword). **`tier_expected` mirrors M2's eval-corpus label definition exactly** — same field semantics, same allowed values as the label authored in `M2-I1-01` — and is **nullable/absent for unlabeled live queries** rather than heuristically populated; `tier_correct` is the deterministic comparison of `tier_hit` against that label. `query_hash` is produced at the drain boundary (`M3-I2-01`) and keyed on by the introspection dashboard (`M3-I2-04`), so it must have a home in this strict (non-`dynamic`) mapping even though the proposal only introduces it in P5.3. This is the fact-table contract the drain (`M3-I1-03`) and the sibling T6 (`M3-I1-04`) both write against. Implements the schema half of `prop-grounding-0709/P5.1`.
- **Labels:** telemetry, opensearch, configuration
- **Effort:** S (3–4h)
- **Blocks:** M3-I1-02, M3-I1-03, M3-I1-04, M3-I1-05, (cross-iteration) M3-I2-01, M3-I2-03, M3-I2-04
- **Blocked by:** none
- **Open Questions:** none
- **✅ Execution outcome (2026-07-17, `20a0658a`):** DONE. Ships
  `agent/checkpoint/malcolm_ai_telemetry_index_template.json` (58 lines, **19 fields**,
  `dynamic:strict`, `priority:200`, `mappings._meta.mapping_version:1`, `schema:"telemetry/1.0"`) +
  `tests/test_telemetry_index_template.py` (**31 passed / 0 skipped**, operator-re-run independently
  in a fresh venv pinned from `api/requirements.txt`). The contract is **enumerated a second time**
  in the test (`EXPECTED_PROPERTIES`) rather than read back out of the artifact — a test that derives
  its expectations from the file under test asserts nothing. Drift is caught **bidirectionally**
  (missing *and* unexpected columns). **Mutation-verified: 8 seeded defects, each caught by exactly
  one test.** The OQ-007 mirror test imports the real `TierAttributionDoc` and fails from either
  side. `route_confidence` is mapped-nullable with its no-producer status recorded in
  `mappings._meta.unpopulated_fields` — the disclosure is **in the artifact**, not just in this doc.
  **Two further false premises found (beyond the 5 in the binding block), both in the operator's own
  prompt:** (1) the conftest stub-the-`project` trick is at **`api/conftest.py`**, NOT
  `api/project/ai/tests/conftest.py` (which is an MCP TCP port probe) — following the operator's
  pointer would have duplicated it; (2) `_meta` is **two distinct OpenSearch fields** — the on-disk
  siblings put `description` at *template* top level, the three shippers put `mapping_version` inside
  `mappings._meta`. Both used for their established purposes; one source of truth for the version.
  **Two unspecified judgment calls, both accepted:** `params_redacted` is `keyword` +
  **`ignore_above: 1024`** — a bare keyword >32766 B triggers Lucene's immense-term error and
  **rejects the whole document**, so with `dynamic:strict` + a bulk drain one fat param dict would
  kill the write (precedent: `traces_index_template.json` uses 256); and `refresh_interval: "5s"`
  mirroring traces, the closest analogue.
  **⚠️ Handoff to `M3-I1-03`:** this mapping is now the `cell_to_doc` hazard's target — that
  projection's `and v is not None` clause would drop exactly the nullable
  `route_confidence`/`tier_hit` columns this template exists to reserve. The contract test pins the
  **schema** side; it **cannot** catch a drain that never sends the field.
- **Notes:** **OQ-007 resolved 2026-07-13 (rcooley): `tier_expected` comes from the eval-corpus label (join, Option A), and this template mirrors that definition exactly** — offline eval (`M2-I1-05`) and runtime telemetry therefore measure the same quantity, which is the entire point of emitting the signal at runtime. **No runtime heuristic** (Option B rejected; Option C's heuristic fallback not adopted): ground truth inferred by a heuristic would silently fold its errors into `tier_correct`. Explicitly a **new** index — do **not** extend `traces` (`dynamic:true`, `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/traces_index_template.json:L14`) or `checkpoints` (`dynamic:strict` opaque blobs, `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/index_template.json:L14`). Field list per `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L378-L382`.

### M3-I1-02: Telemetry index bootstrap + rollover alias

- **Description:** Extend `agent/checkpoint/bootstrap.py` with a `_put_telemetry_template` + `_ensure_telemetry_index` pair and a **rollover write-alias** (`malcolm_ai_telemetry` → `malcolm_ai_telemetry-000001`), registered in `main()` behind an `AI_TELEMETRY_INDEX_PREFIX` env var — mirroring the `_put_traces_template`/`_ensure_traces_index` idiom (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/bootstrap.py:L117,L182`). Bootstrap targets **Malcolm's existing OpenSearch cluster** (same-cluster, per OQ-006): **reuse the checkpoint bootstrap's existing OpenSearch client** — no second client, endpoint, or credential path is introduced. The write-alias is **net-new relative to the existing pattern** (traces/checkpoints create a bare `-000001` with no rollover alias); it is the anchor the Iteration-2 ISM rollover policy attaches to. Idempotent (treat `resource_already_exists_exception` as no-op, as the existing helpers do). Realizes the "rollover alias + registered at bootstrap" half of `prop-grounding-0709/P5.1`.
- **Labels:** telemetry, opensearch, infrastructure
- **Effort:** S (3–4h)
- **Blocks:** M3-I1-05, (cross-iteration) M3-I2-02
- **Blocked by:** M3-I1-01
- **Open Questions:** none
- **Notes:** **OQ-006 resolved 2026-07-13 (rcooley): same-cluster — telemetry co-locates on Malcolm's existing OpenSearch**, because the `M3-I2-04` agent-introspection tool must query the telemetry index at runtime; an isolated cluster would force a second connection, second credential set, and a cross-cluster query into the agent's hot path. The **failure-mode coupling is explicitly accepted** (telemetry degrades with the cluster it describes) — record it in M3's `risk-acceptance-log.md`. There is therefore **no isolated-endpoint variant** of this issue: reusing the checkpoint bootstrap's OpenSearch client *is* the resolution. Rollover-pattern reference (single-index `-000001`, "no ISM rollover yet"): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/tracing.py:L364-L380`.

### M3-I1-03: Producer drain from the deferred audit write

- **Description:** Add the graph-end drain (option (b) named in the audit-middleware docstring) that projects the in-memory `state.audit_trail` `AuditEntry` list into the `malcolm_ai_telemetry-*` index at graph end. Map `AuditEntry` fields onto the fact-table columns: `tool_name`→`tool_name`, `params` (already `_redact_params`-scrubbed)→`params_redacted`, the JSON `result_summary`→`outcome`/`node_name`/`size`, `thread_id`→`thread_id` join key, `user_decision_for_destructive_tools`→`user_decision`; carry `event_type`, `model_id`, `surface`, `duration_ms`, and the tier-hit signal emitted by the M1 grounding tools. Reuse the existing async OpenSearch write style (`audit.py`'s `AuditLogger`, `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/audit.py:L75`), non-breaking per the docstring. Implements `prop-grounding-0709/P5.2`.
- **Labels:** telemetry, python, integration
- **Effort:** M (5–6h)
- **Blocks:** M3-I1-05, (cross-iteration) M3-I2-01
- **Blocked by:** M3-I1-01
- **Open Questions:** none
- **Notes:** The middleware currently **defers** the OpenSearch write and appends `AuditEntry` in memory only — the drain is the sanctioned follow-up (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L52-L68`). Params are already redacted before the `AuditEntry` is built (`_redact_params`, `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L178`); Iteration-2 `M3-I2-01` adds query hashing + redaction-depth tunability at the telemetry write boundary. Existing daily-index audit target for reference: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/audit.py:L22`.

### M3-I1-04: T6 co-producer alignment contract

- **Description:** Produce the cross-proposal seam artifact: a short contract note plus a **shared field-mapping/writer helper** so `prop-dspy-route-0709/T6` (routing telemetry — chosen tool, `route_confidence`, latency, `event_type:route`) writes into the **same** `malcolm_ai_telemetry-*` index with the identical field names the drain uses, landing **no rename**. Confirms the underscore naming resolution (**roadmap** OQ-003, already resolved in the proposal) holds end-to-end and records the co-producer boundary (P5 owns the pattern+naming; T6 aligns). Both producers write to the **same-cluster** index (this tree's OQ-006, resolved 2026-07-13), so the shared writer helper needs no second-endpoint variant. Realizes the "T6 alignment confirmed" deliverable of `prop-grounding-0709/P5.2`.
- **Labels:** telemetry, integration, documentation
- **Effort:** S (2–3h)
- **Blocks:** none (informs `prop-dspy-route-0709/T6` execution)
- **Blocked by:** M3-I1-01
- **Open Questions:** none
- **Notes:** T6 is the sibling's routing-telemetry signal and an explicit co-producer of this index (`github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L251-L262`); the sibling flags that the name "must align before landing to avoid a rename later." Cross-cutting ownership row: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L160`. Sharing the writer helper (not just prose) keeps both producers structurally in lock-step.

### M3-I1-05: Telemetry index + drain integrity test

- **Description:** A committed pytest (hermetic — fake/smoke OpenSearch prefix, no live cluster required) asserting: the telemetry template registers idempotently, the concrete mapping matches the `M3-I1-01` field contract (types + presence of the `tier_*`/`route_confidence` columns), the rollover write-alias resolves to `-000001`, and a sample `AuditEntry` round-trips through the `M3-I1-03` drain into a schema-valid telemetry document (join keys populated, `params_redacted` present, no dropped-on-the-floor fields). Guards the schema+drain against silent drift as the fact table grows. Realizes the verifiable half of this iteration's goal.
- **Labels:** telemetry, testing, python
- **Effort:** S (3–4h)
- **Blocks:** none
- **Blocked by:** M3-I1-02, M3-I1-03
- **Open Questions:** none
- **Notes:** Mirrors the sibling's dedicated integrity-validation issue (`M1-I1-06`, `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/M1-measure/iteration-1-eval-corpus-and-scoring.md`). Hermetic — no LLM, no live OpenSearch — so it runs in CI alongside the existing checkpoint/traces bootstrap tests.
- **⚠️ SCOPE CORRECTION (2026-07-17):** this issue's round-trip assertion **will pass against an
  unwired drain** — it drives the drain directly. It therefore **cannot** discharge `M3-I1-06`'s
  wiring, and must not be read as doing so. `M3-I1-06` lands first; **this issue then asserts the
  wiring via the real entrypoint**, and its `Blocked by` gains `M3-I1-06`.

### M3-I1-06: Wire the drain into the graph-end path (NEW — 2026-07-17)

- **Description:** Call the `M3-I1-03` drain from the graph-end path in `api/project/ai/routes.py`,
  passing `last_trace_id` for the `traceId` join key. **This issue exists because the drain has no
  caller**: `grep telemetry_drain api/project/ai/routes.py` → **0 hits** (operator-verified in-pass).
  The exact wiring (~5 lines) is documented in `agent/telemetry_drain.py`'s module docstring by its
  author. Must be behind the existing audit/telemetry enablement gate, non-breaking, and **must not
  fail the request path if the telemetry write fails** — telemetry degrading must not degrade the
  agent (the OQ-006 coupling is accepted for *reads*, not for breaking `/ask`).
- **Labels:** telemetry, python, integration
- **Effort:** S (2–3h)
- **Blocks:** M3-I1-05
- **Blocked by:** M3-I1-03
- **Open Questions:** none
- **Notes:** ⭐ **This is [[feedback_hermetic_test_blind_spots]] shape 2 — "nobody owns the wiring" —
  caught PRE-Phase-3 for the first time on this initiative.** Clean per-issue file ownership is what
  made R2's three-way fan-out conflict-free, and it is exactly what left the integration unowned:
  `-03` owned `audit.py` + the drain and correctly stayed there; `-02` owned `bootstrap.py`; `-04`
  was docs. **Each issue was right in isolation; the product was inert.** `M3-I1-03`'s author
  flagged it rather than reaching outside ownership — the correct call, and the reason this is an
  issue instead of a Phase-3 postmortem. The precedent it would otherwise have repeated is
  `74c2f3ef` (M2-I2's `main()` that never wired `telemetry_fn`, shipping half-empty cells silently).
  **The test must drive the real entrypoint and be mutation-verified** (remove the wiring line → the
  test must fail); a test that injects the drain asserts nothing about the default path.

## Round-2 execution outcomes (2026-07-17)

**All three R2 issues merged. Worktree discipline held — operator worktree accrued 0 commits.**

- **`M3-I1-02` → `30b61fa7`.** Bootstrap + rollover write-alias behind `AI_TELEMETRY_INDEX_PREFIX`
  (default `malcolm_ai_telemetry`), third env var alongside the checkpoint/traces pair.
  `bootstrap.py` +94/−4 + `tests/test_telemetry_index_bootstrap.py` (**19 passed / 0 skipped**).
  **9 mutations seeded, all killed** — including the exact shipped-`telemetry_fn` defect shape
  (delete both `main()` calls → 5 failures) and the hyphenated-default OQ-003 regression (→ 3).
  7 of 19 tests drive the **real `main()`**, patching only `_build_client`.
  **False premise found:** the operator's "find and mirror the existing bootstrap tests" — **there
  were none.** `bootstrap.py` had **zero** test coverage; this commit is its first. No
  fake-OpenSearch-client idiom existed to reuse either.
  **Nuance for `M3-I2-02`:** the three shippers' alias idiom is `requests`-based blind-PUT +
  string-matched `already_exists`; this uses the opensearchpy client + typed `RequestError`, so the
  mirror is **semantic, not literal** — don't diff them expecting a copy. Bounded known gap
  (documented at the helper): if the index exists *without* the alias, the exists-check returns early
  and the alias is not retro-fitted — unreachable while this is the index's only creator, but
  **M3-I2-02's ISM policy attaches to that alias**.
  **Unowned doc drift reported:** `docs/ai-integration/AI_BRANCH_OVERVIEW.md:339-352` says "three
  index families" and calls ISM/rollover "a forward-compatible post-M2 follow-on" — telemetry is now
  a **fourth** and the claim has a counterexample. **No M3-I1 issue owns that doc.**
- **`M3-I1-03` → `a77874e9`.** The drain: `agent/telemetry_drain.py` (546) + `audit.py` +233/−21 +
  `tests/test_telemetry_drain.py` (**57 new, 0 skipped**). Tree-wide **1386 passed / 18 skipped** vs
  a **measured** `2f84f58b` baseline of **1329 / 18** (stashed + re-ran to pin it) = exactly +57,
  zero regressions, **skip count 18 — the venv-stable figure**. **14 mutants seeded, all caught**;
  one initially survived (`summary.get("duration_ms") or ctx.duration_ms` — the test used a truthy
  duration so the fallback never fired) → null/zero cases added.
  **`size` decision: extend `_ROW_KEYS` with `("dashboards","panels")`**, not null-mapping — the
  measurement is right there (`len(dashboards)`) and discarding it to ship a null is a worse answer
  than the constant 4. Now a **superset** of `pagination._ROW_KEYS`, safe only in that direction
  (audit sits outside pagination; a key audit knows and pagination doesn't means the list was never
  truncated). A test pins the shared prefix **order**, since `_result_size_and_first_keys` returns on
  first match.
  **`tier_hit` survives overflow — proven**: all three shedding stages driven, **plus a guard test
  asserting the driver actually overflows** (else the overflow tests silently degrade into happy-path
  tests). Mutant "shed `tier_hit` at stage 1" → 5 failures.
  **Three further false premises found:** (1) **`duration_ms` had no data path either** — same
  species as `tier_hit`, and nobody had noticed; measured in the wrapper via D1's sanctioned
  mechanism. **This extends D1 beyond its letter; the author flagged it for review rather than
  quietly widening scope — operator ACCEPTS** (same defect, same fix, one JSON key to revert).
  (2) `_build_result_summary`'s last-resort branch **hard-sliced the encoded JSON string**, returning
  an undecodable document that dropped *every* field including the never-dropped set — reachable via
  a long `node_name` (which comes from LangGraph config, not this module); fixed with a bounded
  rebuild. (3) the error path's **`size: 0` was a sentinel** the code itself labelled as such — it
  would have read as "measured, empty"; now null.
  Confirmed: `audit.py:46-56` is the right anchor; `log_tool_call` is dead **and** targets the wrong
  index (legacy `malcolm_ai_audit-*` daily). Not modelled on it.
  **⚠️ Loudest finding → became `M3-I1-06`: the drain has no caller.**
- **`M3-I1-04` → `886d22b3`.** De-scoped to docs by D4. Boundary note landed in the **sibling's**
  tree at `prop-dspy-route-0709-dspy-optimized-routing/M1-measure/iteration-3-hardening-and-telemetry.md`
  (T6/P2.3's real home — issues `M1-I3-04`/`-05`), in Prerequisites, matching the form of the
  sibling's own `ModelDef.__slots__` note. Titled **"BOUNDARY," not "AGREEMENT"** — nothing was
  agreed, and every T6 design call was left to them.
  **⭐ THE 4TH AND DECISIVE FALSE PREMISE — the whole issue was answered "no" before M3 was planned.**
  The **sibling's OQ-003 is RESOLVED** (`open-questions/resolved/OQ-003-telemetry-index-coupling.md`,
  `status: resolved`, decider **rcooley, 2026-07-09**) and it resolved **against us**: **Option C —
  isolated `malcolm_ai_routing-*`, alias toward `malcolm_ai_telemetry-*` later**, explicitly
  rejecting the shared index. **T6 is NOT a co-producer of our index at all.** Operator
  independently re-verified. ⇒ **Our proposal is the stale side**: the cross-cutting "P5 owns, T6
  co-produces" row (`grounding-telemetry-fitness-07-09-2026.md:160`, `:389`) is **contradicted by a
  resolved sibling OQ**, as is our own `supersession-patches.md:121-130` ("the sibling's T6 producer
  aligns to it"). D4 cancelled the helper for the right reason but by the wrong route — **OQ-003
  alone was already dispositive.** → **Follow-up owed: reconcile the proposal + supersession patch.**
  **⚠️ THE AGENT REFUSED OPERATOR DECISION D4(b) — AND WAS RIGHT (the 3rd such overturn on this
  initiative).** "Fix the hyphen at `:255`, it is one character" was **the operator's error**: per
  resolved OQ-003, `malcolm_ai_telemetry-*` is the **wrong index for T6**, so the one-character fix
  would have written a **newly false** sentence encoding the *rejected* Option A into a
  `Status: Stable` proposal. Three independent supports: this initiative **already committed in
  writing** not to edit the stable sibling (`supersession-patches.md:121-130`); the house pattern is
  **mark, don't rewrite** (roadmap A2 leaves its own hyphen at `:61` standing under a "superseded"
  marker); and the correction is already landed at the true source (A2 — `:255` merely *quotes* it).
  **Repo-wide sweep: every remaining `malcolm-ai-telemetry` hit is a deliberate quotation of the
  superseded spelling — none should be mechanically fixed.** A blanket replace would have destroyed
  meaning. *Evidence for rule 21: the operator's "it is one character" was itself an unverified claim.*
  **Further sibling-tree drift reported (theirs to fix):** `M1-I3-04`/`-05` still carry
  `Blocked by: OQ-003` + the `blocked` label though it resolved 2026-07-09; `M1-I3-04`'s description
  still presupposes Option A (flagged twice by their own reviews, never applied); resolved OQ-003's
  `## Deferral` still reads "Not applicable (status `open`)".

## Round-3 / Round-4 outcomes + iteration close (2026-07-17)

- **R3 `M3-I1-06` → `1611cfea`** (the wiring issue R2 surfaced). Drain wired into the graph-end path
  in `routes.py` (+106) behind the existing `AI_AUDIT_ENABLED` gate, best-effort (a drain exception
  is swallowed + logged, **never fails the request** — tested explicitly) + `test_telemetry_wiring.py`
  (**10 tests**). **7-mutation table, all killed** — including empty-`traceId` join key and the
  gate-always-on and error-propagation mutants; the tests drive the **real** `/ask`/`/workflow`/
  `/execute` entrypoints, not the drain directly.
  **⭐ The author caught a duplicate-emission bug in the operator's own wiring recipe and was right:**
  the recipe said "one call at each `graph.invoke` site"; applied to `/confirm` that re-drains a
  **cumulative** `audit_trail` (append-reducer, auto-ids, no dedup) and re-emits every pre-pause row.
  Fix: drain only the **three thread-starting** entrypoints; `/confirm` deliberately undrained (a
  thread drains exactly once). **Known cost, documented:** a destructive tool's *post-resume* row is
  not telemetered — a follow-up owns it. The recipe's `getattr(handler, "last_trace_id")` also
  assumed a local `handler` that doesn't exist here; adapted to read it off the graph's bound
  `RunnableConfig` callbacks.
- **⚠️ OPERATOR FOLD-IN `c0a57baa` — a false-green in already-merged M3-I1-03, caught by
  Phase-3-style re-verification.** `test_telemetry_drain.py` marked **7** tests `@pytest.mark.asyncio`.
  `pytest-asyncio` is **NOT pinned in `api/requirements.txt`**, and **no other test in the repo** uses
  that marker — the convention is an explicit `asyncio.run()` in a sync `def` (verified: ~11 files).
  In a production-faithful venv those 7 tests **do not run** ("async functions are not natively
  supported"); the M3-I1-03 subagent's venv had drifted to include the plugin, giving a **false
  green** on 7 tests. This is [[feedback_hermetic_test_blind_spots]] shape 3 (an *un-run* test read as
  passed) crossed with [[feedback_python_env_conventions]] (a subagent venv must mirror production, not
  add convenience plugins). Converted all 7 to `asyncio.run()`; **0 `pytest.mark.asyncio` remain
  tree-wide**; all 57 drain tests now genuinely run and pass without the plugin. *The subagent's own
  reported counts were the tell — an operator re-run in a clean venv is why it surfaced before Phase 3.*
- **R4 `M3-I1-05` → `271629e6`** (acceptance gate). `test_telemetry_integrity.py` (**28 tests**).
  **The operator's prompt premise was FALSE — caught in-pass (the 4th such overturn this iteration):**
  the brief said "nobody asserts `DRAIN_COLUMNS ⊆ template_properties`"; M3-I1-03 **already** asserts
  it **bidirectionally** (`test_drain_columns_are_all_mapped_in_the_template` +
  `test_every_mapped_column_is_emitted_by_the_drain`, both loading the real artifacts) — operator
  re-verified at `test_telemetry_drain.py:113,119`. The key-set seam was already crossed, and the two
  sets are **exactly equal** (19 = 19). The subagent pivoted to the genuinely-uncovered axis: **type
  acceptance under `dynamic:strict`** — a strict-mapping type-acceptance oracle driving real documents
  (tier-1/tier-2, overflow, error, HITL, ndjson wire body) from the real `_build_result_summary` →
  `entry_to_doc` → template. **4-mutation table incl. a vacuity self-check** (mutate the oracle to
  always-accept → 9 self-tests fail). **No production defect** — the drain emits mapping-compatible
  types on every path today; the gate guards that invariant against future drift.

### ✅ ITERATION 1 ACCEPTANCE GATE — PASS (2026-07-17, integration tip `271629e6`)
Full AI suite on the integration tip in a venv pinned from `api/requirements.txt`:
**`api/project/ai/tests/` = 1443 passed / 18 skipped / 0 failed** (operator-run; **skip count 18 =
the venv-stable figure** — a drifted venv reports more and gives a false green, per M2-I2-03).
Net-new tests this iteration: **template 31 + bootstrap 19 + drain 57 + wiring 10 + integrity 28 =
145**, all hermetic (no live cluster, no LLM), all mutation-verified by their authors.
**All 6 issues (01–06) merged; ff-only invariant to `langchain-poc` intact; operator worktree accrued
0 commits Phase 1→here.**

**Deferred to Phase 3 (live cluster on rlyeh) — nothing silently dropped:** the bootstrap actually
registering the template + rollover alias on live OpenSearch; a real graph-end drain emitting a
document that a live `dynamic:strict` index **accepts** (the integrity oracle is hermetic — only a
live write proves strict doesn't reject); the `/ask` latency cost of the synchronous best-effort
drain when `AI_AUDIT_ENABLED=true`.

**Follow-ups owed (tracked, non-blocking):**
1. ✅ **DONE (2026-07-17) — reconciled as supersession Patch 6.** The proposal's "P5 owns, T6
   co-produces" framing (`grounding-telemetry-fitness-07-09-2026.md:160,388-389,406`) is contradicted
   by the sibling's **resolved** OQ-003 (Option C: isolated `malcolm_ai_routing-*`). Per **operator
   decision option 3 (rcooley, 2026-07-17)**: correct the framing AND **explicitly re-set the
   convergence trigger** — the sibling deferred the routing→telemetry alias to "when A2 lands," and A2
   is landing *now*, so Patch 6 records that convergence is **deliberately not** performed as part of
   this A2 landing (M3 touches neither `malcolm_ai_routing-*` nor any cross-index alias); the trigger
   moves to a named future point (T6 executing **and** a consumer needing unified routing+tool
   telemetry). Ledger patch, not a body edit (proposal is `Status: Stable`, per Patch 5's discipline).
   The prior "Confirmation (informational)" note is marked SUPERSEDED BY PATCH 6.
2. **`AI_BRANCH_OVERVIEW.md:339-352`** says "three index families" + calls ISM/rollover a
   "post-M2 follow-on" — telemetry is now a **fourth** and the claim has a counterexample. Unowned.
3. **A destructive tool's post-`/confirm`-resume audit row is not telemetered** (the drain-once policy
   above). Needs dedup (stable doc ids or a drained-watermark) before `/confirm` can safely drain.
