---
title: "Iteration 2: Dashboards and Retention"
type: note
permalink: prop-grounding-0709/planning/m3-observe/iteration-2-dashboards-and-retention
sop-version: 1.3
tags: [planning, milestone-3, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-6h), the same
  deliberate initiative-wide scale convention as Iteration 1 and the sibling
  prop-dspy-route-0709 tree — NOT under-decomposition. The iteration totals ~18h;
  each issue is a distinct independently-reviewable outcome across the
  hashing-and-redaction / ISM-retention / operator-dashboard /
  agent-introspection-dashboard / import-and-retention-validation boundaries
  (merging would blur those seams and couple a PII/redaction change to a
  saved-object ndjson change), and no issue exceeds the one-third-iteration-capacity
  cap. Hours reflect solo-dev + Claude-assisted execution reusing the shipped
  saved-object pipeline and the write-time redactor. Justified exception to the
  section-1 8h floor per sizing-heuristics section-3.
---

# Iteration 2: Dashboards and Retention

**Milestone:** M3 — observe
**Goal:** The `malcolm_ai_telemetry-*` fact table is **observable and safe by default**: two saved-object ndjson bundles ship via the existing Dashboards pipeline — an **operator** pack (tool volume, HITL override rate, `outcome:error` stalls, latency by model, activity timeline) and an **agent-introspection** pack keyed on `query_hash`+`tier_hit` ("seen this query before?", surfaced to the agent as a retrieval tool that queries the **same-cluster** telemetry index directly) — an **ISM retention policy** (rollover→delete, window **env-tunable per deployment**, default in the **~30–90d** band) is applied to the rollover alias, and raw query text is **never persisted**: `_redact_params` runs at telemetry write time at an **env-tunable redaction depth** and the raw query is hashed (sha256 → `query_hash`).
**Estimated Effort:** ≈18h (≈2.25d) — 3×S + 2×M

This iteration realizes proposal `prop-grounding-0709/P5.3` (dashboards + retention/PII). It sits directly on Iteration 1: the operator/introspection dashboards render the fact table stood up in `M3-I1-01`, the ISM policy attaches to the rollover alias from `M3-I1-02`, and the hashing/redaction hook wraps the producer drain from `M3-I1-03`. It closes the roadmap OQ that AI indices ship with **no** retention/redaction today (`docs/index-management.md`).

**Cross-cutting doc references (form-at-time-of-reference):**
- P5.3 dashboards + retention/PII: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L391-L401`
- P5 deliverables checklist: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L403-L408`
- Saved-object pipeline (ndjson convert / import / index-pattern): `github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L225`, `github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L590`, `github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L504`, `github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L546`
- Write-time redactor to reuse: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L178` (`_redact_params`), `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L162` (`_REDACT_SUBSTRINGS` blocklist)
- No ISM policy on any AI index today (the gap this closes): `github.inl.gov:SMART/malcolm@89b4dc56:docs/index-management.md`
- Rollover alias this ISM policy attaches to (Iteration 1): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/checkpoint/bootstrap.py:L117,L182`

## Prerequisites

- **Iteration 1 (`M3-observe/iteration-1`) complete** — the telemetry index (`M3-I1-01`), its rollover alias + bootstrap (`M3-I1-02`), and the producer drain (`M3-I1-03`) must exist before dashboards can render, ISM can attach, or hashing/redaction can wrap the write.
- **All Iteration-2 open questions are resolved** — **OQ-006** (telemetry cluster coupling + retention/redaction tunability) was decided on **2026-07-13 by rcooley**: telemetry **co-locates on Malcolm's existing OpenSearch** (same-cluster — the `M3-I2-04` introspection tool queries the telemetry index directly, on the connection the agent already holds; the failure-mode coupling is explicitly accepted and belongs in M3's `risk-acceptance-log.md`); the **ISM retention window is customer-tunable via an env var** with a **~30–90 day default**; and **redaction depth is likewise env-tunable** rather than hard-coded. Folded into `M3-I2-01`, `M3-I2-02`, and `M3-I2-04`; **no issue in this iteration carries an open OQ.** The reciprocal `blocks-issues` edges (`M3-I2-01`, `M3-I2-02`, `M3-I2-04`) are recorded on the resolved OQ-006 file.

## Execution corrections (2026-07-17) — BINDING over the pre-execution issue text

Landed during the **M3-I1** kickoff pre-flight (rule 22), because the decisions could not wait:
two of this iteration's premises are false against `langchain-poc @ 89e498d1` (**146 commits** past
the `@89b4dc56` anchors) and one of them contradicts an OQ resolution. Recorded here now so that
whoever executes M3-I2 inherits the decisions rather than re-deriving them.

**Anchors are healthy — 6 of 7 byte-exact.** `shared-object-creation.sh:225/504/546/590` all
**SURVIVED** at their exact lines; `middleware/audit.py:162/178` **SURVIVED**. The defects are
semantic. (See M3-I1's fold-in for the general lesson: a mechanical line-check would have passed
this plan clean.)

### False premises found

1. **⭐ "ENV-TUNABLE REDACTION DEPTH" HAS NO DEPTH TO TUNE — and this contradicts OQ-006 as written.**
   This file asserts it four times as settled fact (`:24`, `:46`, `:52`, `:86`), including
   `:52`'s *"the env var tunes its depth, it does not replace it."* But `_redact_params`
   (`agent/middleware/audit.py:178-196`) is a **flat, single-level, key-name substring match** —
   its own docstring reads *"Return a shallow-redacted copy"* / *"Only the top level is scanned"*
   (operator re-verified verbatim). **No recursion, no nested traversal, no depth parameter.**
   Values pass through **unchanged and un-inspected**. The `_REDACT_SUBSTRINGS` axis (`:162-170`:
   `api_key, apikey, token, password, secret, credential, authorization`) is a **breadth/blocklist**
   axis, not depth. ⇒ The issue's "reuse, don't duplicate the shipped redactor" constraint and its
   "env-tunable depth" constraint are **mutually exclusive as written**: a depth knob requires
   building the recursive traversal the issue forbids building. → **RESOLVED by D2, below.**
   **⚠️ This surfaced a REAL DEFECT IN SHIPPED CODE, not just a planning error:** a sensitive value
   nested one level down — `{"filter": {"api_key": "..."}}` — **is persisted verbatim today** by
   the existing audit path. Single production call site: `audit.py:382`. See D2 for disposition.
2. **`docs/index-management.md` does not support the claim cited to it** (`:27`, `:34`, `:62`). The
   file exists (11 lines, last touched May 8 — it **predates the AI work**) and **never mentions AI
   indices, `malcolm_ai_*`, or telemetry**. It is an argument from silence dressed as documentation.
   The *narrow* claims are independently TRUE and were verified: **no ISM policy JSON exists anywhere
   in the repo**, and **no ISM policy is applied to any AI index**. But the strong claim at `:62`
   ("No ISM policy exists anywhere in the repo today") is **FALSE** — **Malcolm already ships a
   working ISM path for Arkime**: `arkime/scripts/initarkime.sh:68-73` (`INDEX_MANAGEMENT_ENABLED`
   → `db.pl ... ism ...`), with `INDEX_MANAGEMENT_RETENTION_TIME=90d` already in
   `config/arkime.env.example:28`. ⇒ **M3-I2-02 is net-new for AI indices but NOT precedent-free.**
   Re-point the evidence at the code, not at this doc, and study the Arkime path before authoring.
3. **"Reuse the shipped pipeline verbatim — no new machinery" (`:66`, `:72`) ignores that the only
   AI-dashboard prior art BYPASSES that pipeline.** `api/project/ai/tests/benchmark_dashboards.py`
   generates ndjson in Python and POSTs **directly** to `_import` (`:725-727`); its docstring says
   it emits a bundle *"in the same shape"* `shared-object-creation.sh` imports — deliberately
   **shaped like, not routed through**. Two viable paths exist; the plan silently assumes the one
   the prior art rejected, and does not mention the rebuild or the timestamp gate. → **RESOLVED by
   D3, below.** *Useful prior art either way:* three `malcolm_ai_*` index-pattern saved objects
   already ship (`benchmark_dashboards.py:45-47`) with **fixed object IDs so re-import overwrites in
   place** — a convention a new bundle should follow.

### Operator decisions — 2026-07-17, rcooley. Do not re-litigate.

- **D2 — DROP the redaction-depth knob. Ship fixed shallow redaction + `query_hash`, and DISCLOSE
  the nested-value hole as a known limitation with a named follow-up owner.** This is a **deliberate
  partial de-scope of the OQ-006 resolution**, made with the code in hand: OQ-006 resolved
  "redaction depth is env-tunable" against an assumed recursive redactor that **does not exist**.
  Rather than smuggle a redactor rewrite into a PII issue scoped to *reuse*, M3-I2 ships the
  honest surface. **⚠️ The disclosure is mandatory, not optional** — `_redact_params` is shallow by
  design and nested secrets reach the fact table. An undisclosed known hole in a PII deliverable is
  strictly worse than a disclosed one. `M3-I2-05`'s "at the default and at a non-default redaction
  depth" acceptance clause is **void** (it tests a knob that will not exist); replace it with an
  assertion that **top-level redaction + hashing hold**, plus an **xfail/documented test pinning the
  nested-value gap** so the limitation is executable knowledge rather than a sentence in a doc.
  **Follow-up to file (NOT M3 scope):** recursive redaction in `_redact_params`, which fixes the
  live audit path as well as telemetry.
- **D3 — ship dashboards via `dashboards/dashboards/<uuid>.json` + `shared-object-creation.sh`**,
  i.e. the plan as written, **not** the `benchmark_dashboards.py` direct-POST precedent. These are
  operator-facing Malcolm dashboards and belong in Malcolm proper. **Two consequences the plan does
  not mention and the executor MUST handle:**
  1. **A dashboards-helper image rebuild is REQUIRED.** Bundles are baked in at build time —
     `Dockerfiles/dashboards-helper.Dockerfile:56` (`ADD dashboards/dashboards /opt/dashboards`).
     *(This intersects the dashboards-helper rebuild already tracked as a live carryover in
     [[project_langgraph_migration]] — sequence them together.)*
  2. **⚠️ A `.updated_at` freshness gate will SILENTLY SKIP the bundle.**
     `shared-object-creation.sh:585` imports **only** if the file's `.updated_at` is newer than the
     installed object's. A bundle with a stale or missing timestamp **is skipped with no error** —
     the import "succeeds" and nothing appears. This is a Phase-3-shaped trap:
     [[feedback_hermetic_test_blind_spots]] species 1, a default path no hermetic test will drive.
     `M3-I2-05` must assert the bundle **actually landed**, by querying the saved object back — not
     by checking the script's exit code.
  On-disk format is **old-style JSON** (`{"objects": [...], "version": ...}`), **not** ndjson —
  `:216` detects it and `:225` converts to ndjson at runtime; the real discovery glob is `:594`
  (`find ... -name "*.ndjson"`).

## Kickoff — inherited from M3-I1 (built + merged 2026-07-17, integration tip `0041e4a8`)

M3-I1 is DONE (1443/18 gate PASS). M3-I2 sits directly on it. The abstract citations in the issue
prose below now have **concrete, verified anchors in shipped code** — grounded in-pass 2026-07-17.
Consume these; do not rebuild.

- **`agent/telemetry_drain.py`** (M3-I1-03/06) — the drain M3-I2-01 wraps:
  - **`entry_to_doc(entry, ctx)` (`:302`) already sets `"query_hash": None` (`:370`)** — M3-I2-01's job
    is to *populate* it, nothing structural to add. `query_hash` is already in `DRAIN_COLUMNS` (`:163`)
    and **already mapped `keyword`** in the template (`malcolm_ai_telemetry_index_template.json:49`).
  - `params_redacted` is already produced (`_params_redacted`, `:280`) from the **already-redacted**
    `entry.params` (upstream `middleware/audit.py:_redact_params`). So M3-I2-01 does **not** re-redact
    params — that path is done. Its redaction work is the **query-text** side (below) + the D2 disclosure.
  - `DrainContext` (`:195`) is the per-invocation carrier (`event_type`/`model_id`/`surface`/`trace_id`,
    all default `None`). **The raw query is NOT on `AuditEntry`** (it's the user's route input), so
    `query_hash` must be threaded via `DrainContext` and stamped on **every** doc of the invocation
    (so "seen this query before?" dedups across all rows). `telemetry_alias()`/`TELEMETRY_INDEX_PREFIX_ENV`
    /`DEFAULT_TELEMETRY_PREFIX` (`:185-191`) are the alias surface.
- **`routes.py`** (M3-I1-06) — `_drain_telemetry(graph, audit_trail, *, surface, model_used)` (`:145`)
  builds the `DrainContext` (`:171`) and is called from `/ask`,`/workflow`,`/execute`. **The raw query
  is in scope at each callsite** (`query` at `:255` in `ask_route`, `:610` in `workflow_route`). M3-I2-01
  threads it into `_drain_telemetry` → hashes it → `DrainContext.query_hash`. (M3-I2-01 owns BOTH
  `telemetry_drain.py` and `routes.py` — no other I2 issue touches them.)
- **`bootstrap.py`** (M3-I1-02) — `_ensure_telemetry_index` (`:185`) creates `-000001` with an
  **`is_write_index: true` alias** (`:222`); registered in `main()` (`:276-277`) behind
  `AI_TELEMETRY_INDEX_PREFIX`. **This is the alias M3-I2-02's ISM policy attaches to.** M3-I2-02 adds a
  `_put_telemetry_ism_policy` + wires it in `main()` next to the template registration.
- **The template schema** (M3-I1-01, 19 fields, `dynamic:strict`) is what M3-I2-03/04 dashboards render.
  It is the source of truth; do not copy the field list into a dashboard saved-object comment.

### ISM precedent M3-I2-02 must study (verified 2026-07-17)
The plan cited `docs/index-management.md` for "no ISM anywhere" — **that doc never mentions AI indices
and is misleading** (false premise 2 above). The REAL precedent: **Malcolm already ships a working ISM
path for Arkime** — `arkime/scripts/initarkime.sh:66-73` (`INDEX_MANAGEMENT_ENABLED` → `db.pl ... ism
<optimization_period> <retention_time> ...`), with `config/arkime.env.example:24-36`
(`INDEX_MANAGEMENT_RETENTION_TIME=90d` — the **top of this plan's 30–90d band**). M3-I2-02 is net-new for
**AI** indices but NOT precedent-free. **Env naming (D-env-naming): `AI_TELEMETRY_*`** (the drain/bootstrap
convention) — do **not** overload Arkime's deployment-level `INDEX_MANAGEMENT_*`, which would couple AI
retention to session-data retention (different budgets). Numeric-env precedent for the retention window:
`routes.py:AI_EXECUTE_RATE_LIMIT` via `int(os.environ.get(...))`.

### Round plan (M3-I1 all done ⇒ every I2 issue's M3-I1 deps are satisfied)
- **R1 = `01 ∥ 02 ∥ 03`** — disjoint files: `01`→`telemetry_drain.py`+`routes.py`; `02`→`bootstrap.py`+
  new ISM JSON; `03`→`dashboards/dashboards/*.json`(+its test). No collisions.
- **R2 = `04`** (introspection dashboard + retrieval `@tool`) — **Blocked by `01`** (needs `query_hash`).
  ⚠️ Adds a direct `@tool` → **bumps the tool-count invariant 18→19** (`test_tools.py` `_DIRECT_TOOL_NAMES`
  assertion + register in `_DIRECT_TOOL_MIN_ARGS`, the M1-I2-05 pattern) — bake this into its prompt.
- **R3 = `05`** (acceptance gate) — **Blocked by `01,02,03,04`**. ⚠️ D2 **voids** its "non-default
  redaction depth" clause (no depth knob exists); replace with top-level-redaction + hashing assertions
  **plus an xfail pinning the nested-value gap**. Also assert the dashboard bundle **actually landed**
  (query the saved object back) — the `.updated_at` gate (D3) silently skips stale bundles, so an exit-0
  import is not evidence.

## Round-1 execution outcomes (2026-07-17) — all disjoint, merged, 0 collisions

- **`M3-I2-01` → `c661960f`.** `hash_query()` (sha256 of `.strip().lower()` raw query) + `DrainContext.query_hash`
  threaded from `routes.py` `_drain_telemetry` at all 3 callsites; `entry_to_doc` stamps it (was `None`).
  **Raw query text is NEVER persisted — only the 64-char digest.** Stamped on every row of an invocation so
  identical queries collide (the M3-I2-04 dedup key). `/execute` (no NL query) → null; `/help`-style empty
  → clean null, never `sha256("")`. **Mutation-verified via the real `/ask` route** (null the hash → 3
  wiring tests fail). **D2 honoured:** no depth knob added, `_redact_params` untouched; the nested-secret
  hole is pinned as a **strict `xfail`** (`test_a_nested_secret_is_redacted_KNOWN_HOLE`) that flips to a
  failure the day recursive redaction lands, + a present-tense test proving the verbatim leak today; the
  follow-up is named in the docstrings. Corrected a now-false docstring claiming "M3-I2-01 owns
  redaction-depth tunability."
- **`M3-I2-02` → `307117d4`.** `malcolm_ai_telemetry_ism_policy.json` (rollover→delete) +
  `_put_telemetry_ism_policy` wired in `main()`. **Retention env `AI_TELEMETRY_RETENTION_DAYS` default 90**
  (rendered `90d`, band 30–90; non-numeric raises loudly). **⭐ The subtle correctness catch:** the ISM
  `rollover` action needs `index.plugins.index_state_management.rollover_alias`, injected into the
  **template PUT body** (not just `-000001`) so every rolled `-00000N` carries it — otherwise the *second*
  rollover stalls on "Missing rollover_alias index setting." Dual attach (`ism_template` for future rolled
  indices + explicit `add_policy` on the pre-existing `-000001`), both idempotent. **Mutation-verified**
  (`main()` wiring deleted → `test_main_registers_the_ism_policy` fails). **Required cross-file touch,
  disclosed:** taught `test_telemetry_index_bootstrap.py`'s fake client a `client.plugins` surface (a real
  client always has it) — the alternative (a graceful-degrade branch) would be the exact "seam injected
  under test, never exercised" anti-pattern, correctly rejected. Merge-safe (no parallel worktree touches
  that file).
- **`M3-I2-03` → `bbc7913b`.** `dashboards/dashboards/malcolm-ai-telemetry-operator.json` (old-style
  `{"objects":[...]}`, 7 objects: index-pattern + dashboard + 5 viz) via a Python **generator** that
  derives the index-pattern field list **from the M3-I1-01 template** so it can't drift, + a 12-test
  hermetic guard. **Every panel field confirmed present in the mapping** (guard proven non-vacuous —
  inject an unmapped field → caught). Fixed object ids (re-import overwrites in place, per the
  `benchmark_dashboards.py:45-47` convention); index-pattern title `malcolm_ai_telemetry-*` (underscore
  regression guard), `timeFieldName:@timestamp`. **D3 caveats baked in:** the `UPDATED_AT` constant carries
  a fresh valid timestamp (defeats the `.updated_at` silent-skip) and MUST be bumped on any change (drift
  test pins committed==generated); the bundle needs a **dashboards-helper image rebuild** to take effect
  (Phase 3). Note: the issue prose's "ndjson bundle" wording is loose — on-disk is old-style JSON,
  converted to ndjson at runtime by `shared-object-creation.sh:225`.

**R1 gate: `api/project/ai/tests/` = 1499 passed / 18 skipped / 1 xfailed** (production-pinned venv, skip 18;
the xfail is M3-I2-01's pinned nested-redaction hole). All three compose cleanly.

## Round-2 execution outcome (2026-07-17)

- **`M3-I2-04` → `536ec19b`** (introspection tool + dashboard). New READ-only `@tool`
  **`telemetry:query_history`** (`agent/telemetry_query.py` — a new module keeping the drain write-only)
  querying `malcolm_ai_telemetry-*` on the agent's existing OS connection (same-cluster, OQ-006). Returns
  `{query_hash, seen_count, tiers, last_seen, status}`; **never returns raw query text**; empty query
  short-circuits with no OS call; index-absent (404) + outage degrade to `not_seen`/`unavailable`, never
  raise. **⭐ Reuses `hash_query` from M3-I2-01** (consume-not-fork; mutation: swap for a raw `sha256` → 5
  tests fail incl. `test_search_term_equals_hash_query_exactly`) so the tool's search key matches what the
  drain wrote. Introspection dashboard bundle (`dashboards/dashboards/malcolm-ai-telemetry-introspection.json`,
  6 objects) keyed on `query_hash`/`tier_hit`/`tier_correct`; ships a **byte-identical** copy of M3-I2-03's
  index-pattern object (same id) because `shared-object-creation.sh` imports bundles separately in ~alpha
  order → a cross-bundle reference would dangle on first import; a byte-identical copy is an idempotent
  `overwrite=true` no-op instead (test-pinned identical to the operator bundle's IP).
  **Tool-count invariant bumped 18→19 in BOTH places** — `test_tools.py:775` AND a **second** hardcoded
  assertion the operator's prompt missed, `test_grounding_retrieval.py:405` (`..._count_18`), found on the
  first full-suite run. Registered in `_DIRECT_TOOL_MIN_ARGS` (audit-wrap coverage) + added
  `assert direct_names == set(_DIRECT_TOOL_MIN_ARGS)` so a future missing tool fails loudly instead of
  silently skipping. **No false premises** — all inherited anchors re-verified live.

**R2 gate: `api/project/ai/tests/` = 1533 passed / 18 skipped / 1 xfailed** (operator-run independently on
the merged integration tip in a full-production-pinned venv; skip 18).

## Issues

### M3-I2-01: Query hashing + write-time redaction at the drain boundary

- **Description:** At the telemetry write boundary (the `M3-I1-03` drain), **reuse `_redact_params`** (`agent/middleware/audit.py:178`) so sensitive param values never reach the fact table, and **hash the raw query** with sha256 into a `query_hash` field so introspection dedup ("seen this query before?") survives **without persisting field-site query text**. **Redaction depth is an env var, not hard-coded** (per the OQ-006 resolution): field-deployed instances have genuinely different data-handling policies, so the depth is set per deployment with a sane default. Realizes the PII half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, security, python
- **Effort:** S (2–3h)
- **Blocks:** M3-I2-04, M3-I2-05
- **Blocked by:** M3-I1-01, M3-I1-03
- **Open Questions:** none
- **Notes:** **OQ-006 resolved 2026-07-13 (rcooley): redaction depth is customer-tunable via env var** (alongside the env-tunable retention window in `M3-I2-02` and the same-cluster coupling) — a fixed depth would be wrong somewhere by construction, so the choice is pushed to the deployment where the constraint lives. Reuse, don't duplicate, the shipped redactor (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L178`) and its substring blocklist (`github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/middleware/audit.py:L162`) — the env var tunes its depth, it does not replace it. `query_hash` is the join key the `M3-I2-04` introspection dashboard/tool dedups on. Closes roadmap OQ that raw query text persists indefinitely (`github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L77`).

### M3-I2-02: ISM retention policy for `malcolm_ai_telemetry-*`

- **Description:** Author an ISM policy JSON (rollover → delete) and apply it to the `malcolm_ai_telemetry-*` rollover write-alias created in `M3-I1-02`, wired at bootstrap **on Malcolm's existing OpenSearch cluster** (same-cluster, per OQ-006). The **retention window is an env var, not a fixed policy value** — default in the **~30–90 day** band, overridable per deployment (disk budgets and data-retention policies differ per customer). AI indices ship with **no** ISM policy today, so this is net-new (not an edit to an existing policy). Realizes the retention half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, opensearch, infrastructure
- **Effort:** S (3h)
- **Blocks:** M3-I2-05
- **Blocked by:** M3-I1-02
- **Open Questions:** none
- **Notes:** **OQ-006 resolved 2026-07-13 (rcooley): the retention window is customer-tunable via env (default ~30–90d), and the policy lands on Malcolm's own OpenSearch cluster (same-cluster)** — so there is no isolated-cluster variant of this policy and no second client path. No ISM policy exists anywhere in the repo today — the gap the proposal calls out via `github.inl.gov:SMART/malcolm@89b4dc56:docs/index-management.md`. Attaches to the rollover alias from `M3-I1-02`; the ISM `rollover` action is the reason that issue creates a write-alias rather than a bare `-000001`.

### M3-I2-03: Operator dashboard bundle

- **Description:** Author the **operator** saved-object ndjson bundle — tool volume, HITL override rate, `outcome:error` stall count, latency by `model_id`, and an activity timeline — plus the `malcolm_ai_telemetry-*` index-pattern saved object, shipped via the existing Dashboards saved-object pipeline (`dashboards/scripts/shared-object-creation.sh`: `:225` json→ndjson convert, `:590` `_import`, `:504`/`:546` index-pattern create). Realizes the operator-pack half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, opensearch, documentation
- **Effort:** M (5–6h)
- **Blocks:** M3-I2-05
- **Blocked by:** M3-I1-01
- **Open Questions:** none
- **Notes:** Reuse the shipped pipeline verbatim (`github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L225,L504,L546,L590`) — no new machinery. Authorable against the `M3-I1-01` schema; **soft** dependency on `M3-I1-03` (a populated index) only to eyeball-verify rendering. Fields visualized are the operator-facing subset of the fact table (`event_type`, `tool_name`, `user_decision`, `outcome`, `duration_ms`, `model_id`).

### M3-I2-04: Agent-introspection dashboard bundle + retrieval tool

- **Description:** Author the **agent-introspection** saved-object ndjson bundle keyed on `query_hash`+`tier_hit` ("has this query been seen before, and which tier answered?"), shipped via the same saved-object pipeline, and surface it to the agent as a retrieval tool that **queries the `malcolm_ai_telemetry-*` index directly on Malcolm's own OpenSearch cluster** — the same connection the agent already holds (same-cluster, per OQ-006; no second endpoint, credential set, or cross-cluster hop in the agent's hot path). This is the runtime side of the corpus-fitness closed loop (the offline mirror is M2's tier-attribution). Realizes the introspection-pack half of `prop-grounding-0709/P5.3`.
- **Labels:** telemetry, grounding, integration
- **Effort:** M (5–6h)
- **Blocks:** M3-I2-05
- **Blocked by:** M3-I2-01, M3-I1-01
- **Open Questions:** none
- **Notes:** **OQ-006 resolved 2026-07-13 (rcooley): same-cluster** — and *this* issue is the requirement that drove the decision: the introspection tool must query the telemetry index at runtime, so the index lives where the agent already is. The **failure-mode coupling is explicitly accepted** (introspection degrades with Malcolm's OpenSearch) as the cost of the closed loop. Dedups on `query_hash` from `M3-I2-01` (so no raw query text is exposed) and reads `tier_hit`/`tier_correct` from the `M3-I1-01` schema — whose `tier_expected` mirrors M2's eval-corpus label (OQ-007, resolved same day), keeping runtime introspection and the offline eval apples-to-apples. Closed-loop framing: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L151-L154`.

### M3-I2-05: Dashboard import + retention/redaction validation

- **Description:** A committed validation (test + short runbook) asserting the end-to-end P5 acceptance: both ndjson bundles **import cleanly** via the saved-object pipeline and render against `malcolm_ai_telemetry-*`; the ISM policy applies and transitions (rollover→delete simulated on a short window — an **env override** of the tunable retention window, not a policy edit); and no raw query text or sensitive param value is persisted (redaction + `query_hash` verified on a drained sample, at the default and at a non-default **redaction depth**, since both are env-tunable per OQ-006). Guards the observability + PII guarantees against regression. Realizes the verifiable close of milestone M3.
- **Labels:** telemetry, testing, security
- **Effort:** S (3–4h)
- **Blocks:** none
- **Blocked by:** M3-I2-01, M3-I2-02, M3-I2-03, M3-I2-04
- **Open Questions:** none
- **Notes:** Maps onto proposal success criteria 4 and 5 (`github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L485-L488`). Import verification exercises the saved-object `_import` path (`github.inl.gov:SMART/malcolm@89b4dc56:dashboards/scripts/shared-object-creation.sh:L590`); the redaction/hash assertion reuses the `M3-I2-01` write-boundary hook.
- **✅ Execution outcome (2026-07-17, `2b9a4a9e`):** the P5 acceptance gate.
  `test_telemetry_p5_acceptance_gate.py` (**15 cross-cutting tests**) + `M3-observe/phase-3-runbook.md`.
  **The whole P5 story COMPOSES — no bundle collision, no unmapped panel field, no redaction leak.** The
  gate's real value is the union no single issue could assert: both bundles' index-pattern objects are
  **byte-identical** (loaded fresh off disk) with no other id collision; the PII guarantee holds on a
  **real drained sample** (drive `drain_audit_trail` with a capturing client → assert on the serialized
  `_bulk` wire body: secret `<redacted>`, `query_hash` present, **raw query text in no byte**); the panel-field
  **union** across both bundles is fully mapped; ISM policy + template + both index-patterns all name
  `malcolm_ai_telemetry-*` and the rollover action depends on exactly the `rollover_alias` setting bootstrap
  injects. **Per D2** the voided "non-default redaction depth" clause is replaced by top-level-redaction +
  hashing + a gate assertion that M3-I2-01's nested-hole `xfail` still exists and is strict. Non-vacuity
  mutation-checked (unmapped field / IP divergence / rogue shared id — all caught). No shipped code
  modified; no defect found in 01–04.

## ✅ PHASE 3 — LIVE VERIFICATION ON RLYEH, DONE (2026-07-17). Full teardown + rebuild. **1 REAL DEFECT CAUGHT.**

**Method:** `langchain-poc` fast-forwarded to `355e6cf9` and pushed to all 3 hosts; then a **full stack
teardown and rebuild** on rlyeh — `docker compose down`, **OpenSearch index data wiped**
(`opensearch/nodes/` removed; the keystore deliberately preserved), the `dashboards-helper-data-init`
volume dropped, and a **targeted `build dashboards-helper`** (never `up --build` — the dev overlay would
rebuild every service). Ollama models and Keycloak/postgres state kept by operator decision. Benchmark
indices snapshotted first to `~/m3-phase3-snapshots/` (3020 docs). **`malcolm_ai_telemetry-*` did not
exist pre-rebuild — this was a genuine from-scratch test.**

**⭐ THE DEFECT — `fix(ai)` `b3df022b`: `connections.OPENSEARCH_AUTH` NEVER READ THE CURLRC, so every
write authenticated as `admin/admin` and got 401.** The drain fired correctly (M3-I1-06's wiring is
live-proven) but **every `_bulk` returned 401 and 0 docs landed** — visible only as
`telemetry drain: bulk failed` in the log, because the drain is best-effort by contract and never raises.
Measured in-container: `("admin","admin")` → **401**; curlrc creds (`malcolm_internal`) → **200**.
`connections.py` read only `OPENSEARCH_USER`/`OPENSEARCH_PASSWORD` (unset in the api container) and fell
back to a hardcoded `admin/admin`; the real creds live in `OPENSEARCH_CREDS_CONFIG_FILE`.
**⚠️ Blast radius is WIDER THAN M3 and pre-existing:** the legacy `audit.py` writer imports the same
symbol, so `malcolm_ai_audit-*` writes had been failing **silently all along** (`AuditLogger.log` catches
and warns) — that index did not exist on the dev stack. Fixed by resolving env → curlrc
(`malcolm_utils.ParseCurlFile`, the parser `benchmark_to_opensearch.credentials()` already uses) →
historical `admin/admin`. **This also corrects a memory belief**: `OPENSEARCH_AUTH` was thought to
"resolve under gunicorn only" — it fails under gunicorn too. **Why hermetic tests could not catch it:
every telemetry test injects a fake OpenSearch client, so the real credential path never executed —
[[feedback_hermetic_test_blind_spots]] species 1, for the 4th time in this initiative.**

**Results against the runbook:**
- **LIVE-1 PASS** — and via the **real default path** (bootstrap runs at container start, not invoked by
  hand): template `malcolm_ai_telemetry` registered `dynamic:strict` `mapping_version:1` patterns
  `['malcolm_ai_telemetry-*']`; write alias → `-000001` with `is_write_index:true`; **the
  `index.plugins.index_state_management.rollover_alias` setting present on the concrete index**; ISM
  policy `malcolm_ai_telemetry_ism` with states `['hot','delete']` and matching `ism_template`.
- **LIVE-2 PASS (after the fix)** — real `/ask` → drain → **docs ACCEPTED by the `dynamic:strict` index**
  (4 docs, no rejections in the log post-fix). **PII guarantee holds live:** `query_hash` is a 64-char
  hex digest, and the raw query string appears in **no** `_source` field. `traceId`/`thread_id` join keys
  populated; `params_redacted` present.
- **LIVE-3 PASS (load-bearing)** — both bundles **queried back**, not trusted from an exit-0 import:
  `malcolm-ai-telemetry-operator-dashboard` ("Malcolm AI — Telemetry (Operator)"),
  `malcolm-ai-telemetry-introspection-dashboard`, and `malcolm-ai-telemetry-index-pattern`
  (title `malcolm_ai_telemetry-*`, **underscore**) all HTTP 200. The `.updated_at` gate did **not** skip
  them; the byte-identical index-pattern shipped by both bundles resolved to one object with no conflict.
  ⚠️ **Runbook corrections for next time:** the Dashboards API base path is
  **`http://dashboards:5601/dashboards/api/...`** (the runbook's `DB=` omitted `/dashboards` **and**
  named the wrong host) and it **requires the curlrc auth** — querying without either yields a
  misleading 404/401 that reads as "bundle missing."
- **LIVE-4 PASS** — ISM **attached and actively managing**: `policy_id: malcolm_ai_telemetry_ism`,
  `state: hot`, `action: rollover`, **`failed: false`**. That last flag is the live proof M3-I2-02's
  `rollover_alias` template injection was right — without it the rollover action errors with
  "Missing rollover_alias index setting." (The full aged rollover→delete on a short window remains
  unrun; the state machine is confirmed healthy.)
- **LIVE-5 PARTIAL, honestly reported** — panel aggregations run against the live index: **POPULATE** =
  tool volume (`tool_name`), activity timeline (`event_type`), repeat queries (`query_hash`); **EMPTY** =
  HITL override (`user_decision`) and error stalls (both **legitimately** — no destructive decision and
  zero errors occurred), and **`model_id` / `duration_ms` / `tier_hit`**.
  🛑 **CORRECTED 2026-07-20 — THE ROOT CAUSE RECORDED HERE WAS WRONG.** This bullet originally
  attributed the null `tier_hit` to the deterministic **fast-path router** (below). That attribution
  is **incorrect for `tier_hit`**. The actual cause was **sync tool dispatch**: `_tool_executor` was
  a sync `def` while all 19 `@tool`s are `async def`, so the executor could not execute **any** tool
  — `tier_hit` was **structurally** unpopulatable, and would have stayed null even on a query that
  *did* reach the agent path. Two further defects compounded it (`ToolManifest.resolve()` had zero
  callers, so every LLM-emitted tool name missed the audited registry; and the sync `build_all_tools`
  silently degraded the registry 34→20 inside the event loop). **Fixed and live-verified 2026-07-20**
  by `prop-langgraph-0513/M4-I1` — `ecbddbef` + `581ac14f`. Measured through the real registry with
  real grounding retrieval:
  `{"outcome":"success","node_name":"tool_executor","tier_hit":"1","duration_ms":1037}` (3 results,
  hybrid retrieval). **The D1 `tier_hit` data path is now LIVE-PROVEN end-to-end, and the OQ-007
  runtime mirror is CLOSED.** See `phase-3-runbook.md`'s superseded addendum for the full diagnosis.
  ~~⚠️ **Root cause of the last group, and it is NOT an M3 defect:**~~ **(retained, and still valid
  for `model_id` / `duration_ms` only):** every `/ask` on this stack resolved through the
  **deterministic fast-path router** (`opensearch_dashboards:open`, `model_used: ""`), which never
  invokes the LLM — three different query shapes were tried, including an open-ended one. So those
  two columns were correctly `null` (the standing rule: an unmeasured value is null, never a sentinel).
  The original text also credited the fast path with never invoking the grounding `@tool`s; that was
  true but **not the operative reason** `tier_hit` was null — no path could invoke them.
  **Consequence to know: "latency by model" stays sparse until agent-path traffic exists**, and the
  tier panels fill as that traffic accumulates. Neither the M3 telemetry code nor D1 was ever at
  fault. **Not re-verified:** a browser render of the tier panels against populated data.
- **⭐ CLOSED LOOP PROVEN LIVE** — the `telemetry:query_history` tool (M3-I2-04) against real drained
  rows: `"show me dns queries"` → `seen_count: 8`, real `last_seen`, `status: ok`; an unseen query →
  `seen_count: 0`, `last_seen: null`, clean (not an error). The tool reused `hash_query`, so its search
  key matched what the drain wrote — **consume-not-fork validated on real data.**
- **Grounding rebuilt from zero** — `create_grounding_index` + `ensure_grounding_pipeline` +
  `ingest_grounding_corpus` → **85 tier:1 + 795 tier:2**, matching M1-I2 exactly; hybrid search live
  ("dns queries" → DNS dashboard, score 1.0). `build_knowledge_base` then added **5666 `tier:field`**
  docs and **the M1-I2 footgun stayed dead on a fresh cluster** (tier:1/tier:2 preserved). Final:
  `malcolm-ai-grounding` **6546**, `malcolm_ai_telemetry-000001` live, checkpoints + traces rebuilt.

**Deferred (not blocking):** the aged ISM rollover→delete walk on a smoke prefix (LIVE-4 steps 2–3);
a browser render of both dashboards (aggregations verified programmatically instead); ~~exercising the
agent path so `tier_hit`/`model_id`/`route_confidence` populate~~ — **`tier_hit` is DONE (live-verified
2026-07-20, see the corrected LIVE-5 bullet above); `model_id`/`route_confidence` remain deferred**,
pending routine agent-path (non-fast-path) `/ask` traffic.

## ✅ ITERATION 2 + MILESTONE M3 CLOSE — build+hermetic complete (2026-07-17, integration tip `2b9a4a9e`)

**All 5 M3-I2 issues merged** (R1 `01∥02∥03` → R2 `04` → R3 `05`); worktree discipline held (operator
worktree 0 commits); ff-only invariant to `langchain-poc` intact (whole M3 = **25 commits ahead**).
**Milestone acceptance suite: `api/project/ai/tests/` = 1548 passed / 18 skipped / 1 xfailed** (operator-run
independently on the merged tip, full-production-pinned venv, skip 18). Net-new M3-I2 tests: **01:19 +
02:26 + 03:12 + 04:34 + 05:15 = ~106** (plus the 145 from M3-I1). The 1 xfail is M3-I2-01's disclosed
nested-redaction hole; the 18 skips are pre-existing live-cluster/LLM/MCP gates, none introduced by M3.

**~~⚠️ NOT DONE — Phase 3 (live verification on rlyeh)~~ — ✅ SUPERSEDED: PHASE 3 IS DONE.**
> **Reading order note (added 2026-07-20).** This section was written at the **hermetic close**
> (2026-07-17, tip `2b9a4a9e`) and is **chronologically earlier** than the "✅ PHASE 3 — LIVE
> VERIFICATION ON RLYEH, DONE" section above it, which was appended later the same day at
> `355e6cf9`. The two appeared to contradict each other. **The section above is authoritative:
> Phase 3 ran, in full, via a complete teardown + rebuild, and caught the `b3df022b` credential
> defect.** The prerequisite named below (a dashboards-helper image rebuild) **was performed** —
> as a targeted `build dashboards-helper`. The paragraph is retained unedited below as the
> point-in-time record of what was outstanding *before* Phase 3 ran; **every item in it has since
> been executed** except the explicitly-deferred ones listed in the "Deferred (not blocking)"
> bullet above. Do not read it as open work.

The genuinely-live
half is documented in `phase-3-runbook.md` and was, at the time of writing, DEFERRED: real `bootstrap.main()` registering
template+alias+ISM on live OpenSearch; a real drain writing a doc a live `dynamic:strict` index **accepts**;
**both bundles actually landing** (import via `shared-object-creation.sh` then GET the saved objects back —
the `.updated_at` gate silently skips, so exit-0 is not evidence); the ISM rollover→delete transition;
dashboards rendering. **Prerequisite: a dashboards-helper image rebuild** (bundles bake in at
`Dockerfiles/dashboards-helper.Dockerfile:56`). On this fork Phase 3 has caught a real defect **every** time
— see [[feedback_hermetic_test_blind_spots]]; a green hermetic suite is not evidence the live path works.

**~~Also NOT DONE:~~ ✅ DONE (2026-07-20 verification):** ~~the whole M3 branch is **unpushed and not
fast-forwarded** onto `langchain-poc`~~ — the M3 work **is** fast-forwarded onto `langchain-poc`.
Verified 2026-07-20 by `git merge-base --is-ancestor`: `2b9a4a9e` (hermetic close), `355e6cf9`
(Phase-3 tip), `b3df022b` (the credential fix) and `bc7d68ce` (initiative close) are **all ancestors
of `langchain-poc` HEAD**. Operator Phase-5 ff + the 3-host sync per
[[reference_git_sync_topology]] were completed.

**Follow-ups still owed (non-blocking, from M3-I1):** `AI_BRANCH_OVERVIEW.md:339-352` index-family count
(now genuinely stale — telemetry is a 4th family AND ships dashboards+ISM); post-`/confirm`-resume telemetry
dedup (a destructive tool's resume row is not drained under the drain-once-per-thread policy).
