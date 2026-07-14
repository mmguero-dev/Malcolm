---
title: "Iteration 1: Grounding Corpus and Tier 0"
type: note
permalink: prop-grounding-0709/planning/m1-ground/iteration-1-grounding-corpus-and-tier0
sop-version: 1.3
tags: [planning, milestone-1, iteration]
sizing-rationale: >
  All seven issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-6h). This
  is a deliberate initiative-wide scale convention (documented in the sibling
  prop-dspy-route-0709 M1 tree and its M3-I1 iteration), NOT under-decomposition:
  the iteration totals ~29h (about one 8/80 work package), and each issue is a
  distinct independently-reviewable outcome across the vendored-corpus-contract /
  entry-and-override-schema / generator / override-merge / prompt-injection /
  test-suite / corpus-vendoring-and-UUID-reconciliation seams (merging would blur
  those seams and couple the corpus-vendoring mechanics to the prompt-budget
  wiring). The seventh issue (M1-I1-07) is net-new from the OQ-004 resolution
  (2026-07-13: vendor Seth's `llm-doc` corpus in-repo at a pinned commit), which
  turned the cross-fork dependency from a blocker into a periodic refresh
  concern. No issue exceeds the one-third-iteration-capacity cap (~9h). Hours
  reflect solo-dev + Claude-assisted execution. Justified exception to the
  section-1 8h floor per sizing-heuristics section-3.
---

# Iteration 1: Grounding Corpus and Tier 0

**Milestone:** M1 — ground
**Goal:** A build-time Tier-0 navigation index exists and is injected into the routing prompt under a token budget: (a) a documented **vendored-corpus contract** — Seth's `llm-doc` LLM-readable corpus vendored into this repo at a pinned upstream commit, with a `VENDOR.md` provenance record, a refresh procedure, and an automated UUID-reconciliation check against `config/dashboards/*.yml` (the UUID keyspace); (b) `tools/gen_tier0.py` deterministically parses the **vendored markdown corpus** and emits a `# GENERATED — DO NOT EDIT` `tier0.index.yml` with per-entry `title`/`uuid`/`tier`/`pointer`/`hint`/optional `fields_of_interest`, capability-areas grouped by the existing `config/dashboards/*.yml` file split; (c) a UUID-keyed `tier0.overrides.yml` deep-merges over the generated index (override `hint`/`tier` wins; `additions:` block carries synthetic areas); and (d) the merged Tier-0 block is injected into `render_tool_prompt` (replacing the thin `{dashboard_topics}` line on both context and no-context paths), UUIDs kept resolution-only, guarded by a build-time token-budget assertion. Committed under `api/project/ai/tools/`, `api/project/ai/config/`, and the prompt module, loadable by the pytest harness.
**Estimated Effort:** ≈29h (≈3.5d) — 4×S + 2×M + 1×S–M (7 issues)

This iteration realizes proposal `prop-grounding-0709/P1` (Grounding corpus & Tier 0 nav index — P1.1 corpus contract, P1.2 Tier-0 generator + override merge, P1.3 prompt injection + budget). It is the substrate the whole milestone stands on: Iteration 2's `malcolm-ai-grounding` index and retrieval `@tool`s (P2) ground the *agent*, but the always-loaded Tier-0 nav block is what lets the router point at a capability-area and a specific dashboard UUID before any retrieval call fires. The proposal's thesis — *extend, don't build* — was verified against the code as planned: the generator reuses the catalog's glob-and-merge idiom, and the prompt block slots into the existing `render_tool_prompt` contract with **no node-topology change** (owned by `prop-langgraph-0513`).

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P1 (Grounding corpus & Tier 0): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L191-L231`
- Cross-cutting integration table (corpus contract, prompt surface, UUID-keyed catalog rows): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L156-L165`
- Existing glob-and-merge idiom the generator/override reuse (`_discover_dashboards`): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L21-L49`
- Prompt surface the Tier-0 block replaces (`{dashboard_topics}` at L32/L46; resolution-only rule at L39; `render_tool_prompt` at L69): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/llm/prompts.py:L10-L147`
- `system_text` assembly point (Tier-0 flows through here, unchanged contract): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/safety.py:L641`
- Boundary (M1 registers a prompt block only; no routing-topology change — owned by prop-langgraph-0513): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L433`

## Prerequisites

- **None within M1** — this is the initiative's first milestone and first iteration; no upstream milestone dependency.
- **cisagov/Malcolm#964 (`llm-doc`) is NOT a blocking prerequisite.** Per the **OQ-004 resolution (2026-07-13, rcooley)**, Seth's `llm-doc` LLM-readable corpus is **vendored into this repo at a pinned upstream commit** (`M1-I1-07`). The cross-fork tie is therefore a **periodic refresh + UUID-reconciliation concern**, not a schedule dependency: M1 (and M2) execute against the vendored snapshot on their own timeline, and re-pin when upstream hardens. The vendored corpus is the **content** source-of-truth (Tier-1/Tier-2 text, and the M2 corpus-fitness gold set); `config/dashboards/*.yml` remains the **UUID keyspace** and the reconciliation cross-check.
- **All Iteration-1 open questions are resolved** — OQ-003 (Tier-0 area grouping: reuse the `config/dashboards/*.yml` file split, zero new taxonomy) and OQ-004 (corpus source-of-truth: vendor `llm-doc` at a pinned commit; refresh + UUID reconciliation) were both decided on 2026-07-13 by rcooley. No issue in this iteration carries an open OQ; the two decisions are folded into `M1-I1-01`, `M1-I1-02`, `M1-I1-03`, and `M1-I1-07`. (`M1-I1-02` was added to this list on 2026-07-14: OQ-003's *Impact on issues* had always named it — the `area` field's allowed values are exactly the `config/dashboards/*.yml` basenames — but the clarification had only been written into `M1-I1-03`, leaving the schema issue that must *define* `area` without it. The round-2 re-review caught the omission.)

## Issues

### M1-I1-01: Vendored-corpus contract (vendor path, provenance pin, document shape, consumer contract)

- **Description:** Author the **vendored-corpus contract** that governs Seth's `llm-doc` LLM-readable corpus once it lives in-tree (per the OQ-004 resolution). Fix four things: (1) the **vendor path** under the AI package — proposed `api/project/ai/config/grounding/corpus/` — and the rule that everything under it is vendored-and-generated, never hand-edited; (2) the **`VENDOR.md` provenance record** that must sit alongside it (upstream repo/branch = cisagov/Malcolm `llm-doc` / #964, **pinned upstream commit SHA**, vendoring date, vendorer, and a pointer to the refresh + reconciliation procedure); (3) the **expected document shape** — per-dashboard entries with **stable UUIDs** and **stable anchors/frontmatter**, and the **tier content split** (Tier-1 concise = title/UUID/viz-list/fields-of-interest; Tier-2 detail = use-cases, panels, related log types); and (4) the **consumer contract** — precisely what the Tier-0 generator (`M1-I1-03`) and the grounding-index ingest (Iteration 2, `M1-I2-03`) may rely on (UUID keys, anchor stability, section boundaries, chunk-per-panel granularity) and what they must tolerate. Also record the invariant that `config/dashboards/*.yml` remains the **UUID keyspace** and the cross-check target, while the vendored corpus is the **content** source-of-truth. Documentation/contract artifact, not code; the vendoring mechanics + reconciliation check are `M1-I1-07`. Implements `prop-grounding-0709/P1.1`.
- **Labels:** corpus-contract, documentation, integration, research
- **Effort:** S (3–4h)
- **Blocks:** M1-I1-03, M1-I1-07
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** **OQ-004 resolved 2026-07-13 (rcooley): vendor the `llm-doc` corpus into this repo at a pinned upstream commit, with a documented refresh + UUID-reconciliation procedure against cisagov/Malcolm#964.** The cross-fork tie is therefore **refresh-based, not blocking** — this issue no longer negotiates a cross-fork contract or an in-repo-catalog-first fallback; it specifies the shape of the thing we now own a snapshot of. Anchors: proposal P1.1 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L195-L201`; cross-cutting `llm-doc` corpus-contract row `…:L163`; UUID-keyed catalog that remains the keyspace + cross-check `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L27-L37`. The cross-fork risk row (`…:L468`) is downgraded accordingly: staleness, not schedule coupling.

### M1-I1-02: Tier-0 entry schema & override-file contract

- **Description:** Fix the per-entry Tier-0 record shape — `title`, `uuid`, `tier`, **`area`**, `pointer` (deeplink/anchor into the corpus), one-line `hint`, optional `fields_of_interest` — where **`area` is the capability-area key whose allowed values are exactly the `config/dashboards/*.yml` basenames** (`protocols` / `ics` / `security` / `files` / …), per the **OQ-003 resolution**: the YAML filename *is* the area key, and no new taxonomy is introduced. Enumerate those allowed values here — this is the schema the generator (`M1-I1-03`) must populate and the override merge (`M1-I1-04`) merges against, so the area vocabulary is pinned in exactly one place. Also fix the **`tier0.overrides.yml` contract**: UUID-keyed, deep-merge precedence (override `hint`/`tier` wins over generated), and the `additions:` block schema for **synthetic capability-areas with no backing doc** (the "agent-skills-subsumed-into-Tier-0" hints). This is the pure data-contract both the generator (`M1-I1-03`) emits to and the override merge (`M1-I1-04`) merges against — pinned before either so their seam is stable. No parsing/generation code here. Implements the schema half of `prop-grounding-0709/P1.2`.
- **Labels:** grounding, documentation, python
- **Effort:** S (2–4h)
- **Blocks:** M1-I1-03, M1-I1-04
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** Per-entry shape and `additions:` block are specified verbatim in proposal P1.2 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L204-L214`. The override file mirrors the repo's existing curated-YAML-over-discovered pattern (`config/dashboards/*.yml` profiles), so the shape stays consistent with `DashboardCatalog`'s `profile` blocks `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L139-L148`. **OQ-003 resolved 2026-07-13 (rcooley): reuse the `config/dashboards/*.yml` file split as the capability-area taxonomy** — OQ-003's *Impact on issues* names **this issue** as "clarified: the `area` field's allowed values are exactly the `config/dashboards/*.yml` basenames," which is why `area` is now an explicit field of the record shape above (round-2 re-review, 2026-07-14: the clarification had landed in `M1-I1-03` but the schema issue that must *define* the field never carried it). **Grouping edge cases to settle here, not in the generator:** the file split is not uniformly capability-shaped — `connection_variants.yml` holds 8 dashboards that are **all `low_priority: true`** (geo maps and sub-views, not a capability area) and `opensearch.yml` holds 2 service-named "Overview" dashboards, while `protocols.yml` alone holds **36 of 61** entries (59%). The schema must state the exclusion/fold-in rule (which basenames are *not* emitted as Tier-0 areas, and where their entries go, if anywhere), because Tier-0 is **always-loaded** and this rule directly drives the token budget `M1-I1-05` asserts against. Area vocabulary source: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L42`.

### M1-I1-03: Tier-0 generator (`tools/gen_tier0.py`) + generated `tier0.index.yml`

- **Description:** Build the dev-only, build-time generator `api/project/ai/tools/gen_tier0.py` with two **explicitly different inputs**: (1) its **parse target is the vendored markdown corpus** (markdown-AST over the `llm-doc` snapshot vendored by `M1-I1-07` under `api/project/ai/config/grounding/corpus/`, per the OQ-004 resolution) — **not** the in-repo `config/dashboards/*.yml`, which is no longer a parse fallback; and (2) its **capability-area grouping still comes from the `config/dashboards/*.yml` file split** (protocols/ics/security/files/… — per the OQ-003 resolution, zero new taxonomy), joined to corpus entries by **UUID**. Emit `tier0.index.yml` with a `# GENERATED — DO NOT EDIT` header and entries conforming to `M1-I1-02`'s schema. Output must be **deterministic** (same vendored corpus → byte-identical index) so it is diff-reviewable and regeneration is a no-op when the pinned corpus is unchanged. A corpus UUID that does not resolve into the `*.yml` keyspace (or vice-versa) is a hard error surfaced by `M1-I1-07`'s reconciliation check, not silently dropped here. Implements the generator core of `prop-grounding-0709/P1.2`.
- **Labels:** grounding, python
- **Effort:** M (4–6h)
- **Blocks:** M1-I1-04, M1-I1-06
- **Blocked by:** M1-I1-01, M1-I1-02, M1-I1-07
- **Open Questions:** none
- **Notes:** **OQ-003 resolved 2026-07-13 (rcooley): reuse the `config/dashboards/*.yml` file split for capability-area grouping.** **OQ-004 resolved 2026-07-13 (rcooley): the vendored `llm-doc` corpus (pinned commit) is the content source-of-truth, so it is the parse target; `config/dashboards/*.yml` is the UUID keyspace.** Both decisions are now baked into the description above (content from the corpus, taxonomy + UUID keyspace from the `*.yml` split) — hence `M1-I1-07` (the vendoring + reconciliation) blocks this issue instead of an open OQ. Reuse the glob idiom `_discover_dashboards` `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L42-L49` to derive the area split. Generator + generated/curated split spec: proposal P1.2 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L204-L214`. Determinism is asserted by `M1-I1-06`.

### M1-I1-04: Tier-0 override merge & precedence (`tier0.overrides.yml`)

- **Description:** Author the hand-curated `api/project/ai/config/tier0.overrides.yml` and implement the **deep-merge** that composes it over the generated `tier0.index.yml`: per-UUID override of `hint`/`tier` wins; the `additions:` block injects synthetic capability-areas with no backing doc. Merge must be applied at load/build time and reuse the repo's glob-and-merge idiom rather than a bespoke merger, so behavior matches `PromptCatalog._discover` / `DashboardCatalog._discover_dashboards` expectations. The merged structure is the artifact the prompt injection (`M1-I1-05`) consumes. Implements the override-merge half of `prop-grounding-0709/P1.2`.
- **Labels:** grounding, python
- **Effort:** S (3–4h)
- **Blocks:** M1-I1-05, M1-I1-06
- **Blocked by:** M1-I1-02, M1-I1-03
- **Open Questions:** none
- **Notes:** Precedence (override wins; `additions:` for docless areas) and the glob-and-merge reuse are specified in proposal P1.2 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L204-L214`; idiom to reuse `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L21-L49`. Merge precedence is asserted by `M1-I1-06`.

### M1-I1-05: Tier-0 prompt-block injection + build-time token-budget assertion

- **Description:** Inject the merged Tier-0 block into `render_tool_prompt` between `_SYSTEM_HEADER` and the tool list, **replacing the thin `{dashboard_topics}` line** in both the context path (`_CONTEXT_FOOTER`, `{dashboard_topics}` at L46) and the no-context generic path (`_SYSTEM_FOOTER`, `{dashboard_topics}` at L32, assembled at L145). Keep UUIDs **resolution-only** — preserve the existing "route by a dashboard name … NOT a UUID" rule (`llm/prompts.py:L39`). Add a **build-time token-budget assertion** (the package has no token accounting today — `max_tokens` governs generation only) that fails the build when the always-loaded static block exceeds the budget, and prompt-cache the static block. The block flows unchanged through `system_text` assembly at `agent/safety.py:641` — no `render_tool_prompt` signature change, no node-topology change. Implements `prop-grounding-0709/P1.3`.
- **Labels:** grounding, python
- **Effort:** M (5–6h)
- **Blocks:** M1-I1-06
- **Blocked by:** M1-I1-04
- **Open Questions:** none
- **Notes:** Injection points and the resolution-only rule verified in place: `_SYSTEM_HEADER` `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/llm/prompts.py:L10-L27`, `{dashboard_topics}` at `…:L32` and `…:L46`, resolution-only at `…:L39`, `render_tool_prompt` + no-context path `…:L69-L147`. `system_text` assembly `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/safety.py:L641`. Token-budget assertion is net-new (no token accounting exists — see cross-cutting prompt-surface row `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L165` and the always-loaded-budget risk row `…:L473`). Proposal P1.3: `…:L217-L224`.

### M1-I1-06: Tier-0 test suite (determinism, override precedence, budget)

- **Description:** Commit a hermetic pytest (no LLM, no OpenSearch) asserting: (1) **generator determinism** — regenerating from a fixed corpus yields a byte-identical `tier0.index.yml`; (2) **override-merge precedence** — a fixture override's `hint`/`tier` wins over the generated entry and an `additions:` area appears in the merged output; (3) **budget assertion** — the assembled Tier-0 block is within the token budget on the real corpus, and the assertion fails informatively on a synthetic over-budget block. Guards the Tier-0 artifacts against silent drift as dashboards/areas are added. Realizes the "unit tests: generator determinism, override-merge precedence, budget assertion" deliverable of `prop-grounding-0709/P1`.
- **Labels:** grounding, testing, python
- **Effort:** S (2–3h)
- **Blocks:** none
- **Blocked by:** M1-I1-03, M1-I1-04, M1-I1-05
- **Open Questions:** none
- **Notes:** Directly validates the outputs of `M1-I1-03`/`04`/`05`. Deliverable list: proposal P1 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L228-L231`. Determinism + prompt-cache rationale ties to the always-loaded-budget risk `…:L473`. The corpus-side reconciliation check lives with the vendoring (`M1-I1-07`), not here — this suite guards the Tier-0 artifacts, that one guards the corpus snapshot.

### M1-I1-07: Corpus vendoring + UUID reconciliation

- **Description:** **Vendor Seth's `llm-doc` LLM-readable corpus into this repo** at a **pinned upstream commit**, under the vendor path fixed by `M1-I1-01` (proposed `api/project/ai/config/grounding/corpus/`), with the `VENDOR.md` provenance record (upstream repo/branch = cisagov/Malcolm `llm-doc` / #964, pinned commit SHA, vendoring date, refresh procedure). Three deliverables: (1) **the vendored snapshot itself**, committed and marked generated/vendored (no hand-edits); (2) a **refresh script + documented procedure** (`tools/refresh_grounding_corpus.py` or equivalent) that re-pulls the upstream corpus at a given ref, re-pins `VENDOR.md`, and emits a reviewable diff — so a corpus refresh is a routine, auditable operation rather than a re-negotiation; and (3) an **automated UUID-reconciliation check**, runnable in CI, asserting that **every UUID in the vendored corpus resolves in `config/dashboards/*.yml` and vice-versa**, failing **informatively** on drift (report the orphan UUIDs on each side, the vendored pin, and the remediation — re-pin, add the dashboard, or add a documented exception list). This is the issue that converts the initiative's one cross-fork dependency from a schedule blocker into a periodic refresh concern, and it is what makes the vendored corpus safely parseable by the Tier-0 generator (`M1-I1-03`) and ingestible by Iteration 2's grounding-index ingest (`M1-I2-03`). Realizes the vendoring/reconciliation half of `prop-grounding-0709/P1.1`.
- **Labels:** corpus-contract, integration, python, testing
- **Effort:** S–M (4–6h)
- **Blocks:** M1-I1-03; M1-I2-03 (cross-iteration — Iteration 2 grounding-corpus ingest)
- **Blocked by:** M1-I1-01
- **Open Questions:** none
- **Notes:** Net-new issue from the **OQ-004 resolution (2026-07-13, rcooley)**: vendor the `llm-doc` corpus in-repo at a pinned upstream commit, with a documented refresh + UUID-reconciliation procedure against cisagov/Malcolm#964. Division of authority set by that resolution and by OQ-003 (resolved same day): the **vendored corpus is the content source-of-truth** (Tier-1/Tier-2 text; also the M2 corpus-fitness gold set — `M2-I1-01`), while **`config/dashboards/*.yml` is the UUID keyspace** and supplies the Tier-0 capability-area taxonomy — which is exactly why the reconciliation check is bidirectional. Contract/path/provenance shape comes from `M1-I1-01` (hence the block). Cross-check target: UUID-keyed catalog loader `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L27-L49`. Corpus-contract row: proposal `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L163`; cross-fork risk row now downgraded to staleness `…:L468`. Iteration 2's `M1-I2-03` records this dependency in prose (its UUID keyspace is fixed by the Iteration-1 corpus contract); the edge is cross-iteration and does not participate in this iteration's Blocks/Blocked-by symmetry.
