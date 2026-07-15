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

## Execution corrections (2026-07-15) — BINDING on M1-I1-01, M1-I1-03, M1-I1-07

Folded in at execution kickoff after resolving the round-2 reviews' highest risk (the
`llm-doc` reachability/pin gate). Recorded authoritatively in
`docs/ai-integration/proposals/prop-grounding-0709/supersession-patches.md` **Patch 5**.
These override the pre-execution assumptions in the issues below wherever they conflict.

- **Corpus source (concrete pin).** The `llm-doc` LLM-readable corpus lives **now** on a
  coworker's dev fork: **`github.com/mmguero-dev/Malcolm`, branch `llm-doc`, pinned at
  commit `c155c6782e792e1ed3b05c78eaecd15678be8744`** (verified reachable 2026-07-15 via
  `gh --hostname github.com`). This **supersedes the plan's assumed `cisagov/Malcolm#964`
  source** throughout M1-I1-01/03/07: `#964` remains the *eventual* upstream home and the
  refresh target, but the vendored snapshot is pinned from `mmguero-dev@llm-doc` until
  #964 lands. OQ-004's "vendor at a pinned commit" property is satisfied by this pin; the
  access coupling the reviews flagged (Risk 1) is **resolved**.
- **Corpus artifact = a single file, not a directory.** The corpus is one markdown file,
  **`docs/dashboards-reference.md`** (~96 KB, ~2960 lines), **not** a tree of per-dashboard
  files. Vendor it to a single path: `api/project/ai/config/grounding/corpus/dashboards-reference.md`.
- **Document shape (authoritative for the M1-I1-01 contract and the M1-I1-03 parser).**
  Verified against the file at the pin:
  - Three capability groupings as `##` headers — `## General Network Logs`,
    `## Common Protocols`, `## ICS/IoT Protocols` — plus `## Common Fields` and
    `## Table of Contents` (both **skipped** by the generator).
  - Each dashboard is an `### <Title>` section whose **first bullet** is
    `* ID: [<uuid>](#/dashboard/<uuid>)` — **the UUID is inline** (85 present), followed by
    a prose description paragraph, a `#### Visualizations` bullet list (panel names), and a
    `#### Fields` bullet list (fields of interest).
  - Schema mapping: `title` ← the `###` header; `uuid` ← the inline `* ID:` bullet;
    `pointer` ← the GitHub-style `#<slugified-title>` anchor; `hint` ← the first sentence of
    the description; `fields_of_interest` ← the `#### Fields` list. Tier-1 concise =
    title/uuid/viz-list/fields; Tier-2 detail = the description prose + `#### Visualizations`.
  - The corpus keys entries by **name-anchor**, but carries the **UUID inline**, so the
    UUID join to `config/dashboards/*.yml` (M1-I1-03 grouping, M1-I1-07 reconciliation) is
    feasible exactly as planned. The proposal's "stable frontmatter" phrasing does not
    apply — there is no YAML frontmatter; the stable anchor is the `### <Title>` heading +
    inline `* ID:` bullet. M1-I1-01's contract must describe *this* shape.
- **Expect UUID drift (this is why the check is bidirectional).** 85 corpus UUIDs vs 61 in
  `config/dashboards/*.yml`; the surplus is region-map / variant entries (e.g. the many
  "Connections - … (region map)" sections). M1-I1-07's bidirectional reconciliation reports
  the orphans on each side; the remediation is a documented exception list, not a hard stop.
- **VENDOR.md records SHA + content-hash** (reviews Risk 2 / Rec 3): a dev-fork branch can be
  force-pushed, so pin the upstream commit **and** a content hash of the vendored file, so an
  upstream rewrite is detected as *changed content* rather than a *missing ref*.

## Issues

### M1-I1-01: Vendored-corpus contract (vendor path, provenance pin, document shape, consumer contract)

- **Description:** Author the **vendored-corpus contract** that governs Seth's `llm-doc` LLM-readable corpus once it lives in-tree (per the OQ-004 resolution). Fix four things: (1) the **vendor path** under the AI package — proposed `api/project/ai/config/grounding/corpus/` — and the rule that everything under it is vendored-and-generated, never hand-edited; (2) the **`VENDOR.md` provenance record** that must sit alongside it (upstream repo/branch = cisagov/Malcolm `llm-doc` / #964, **pinned upstream commit SHA**, vendoring date, vendorer, and a pointer to the refresh + reconciliation procedure); (3) the **expected document shape** — per-dashboard entries with **stable UUIDs** and **stable anchors/frontmatter**, and the **tier content split** (Tier-1 concise = title/UUID/viz-list/fields-of-interest; Tier-2 detail = use-cases, panels, related log types); and (4) the **consumer contract** — precisely what the Tier-0 generator (`M1-I1-03`) and the grounding-index ingest (Iteration 2, `M1-I2-03`) may rely on (UUID keys, anchor stability, section boundaries, chunk-per-panel granularity) and what they must tolerate. Also record the invariant that `config/dashboards/*.yml` remains the **UUID keyspace** and the cross-check target, while the vendored corpus is the **content** source-of-truth. Documentation/contract artifact, not code; the vendoring mechanics + reconciliation check are `M1-I1-07`. Implements `prop-grounding-0709/P1.1`.
- **Labels:** corpus-contract, documentation, integration, research
- **Effort:** S (3–4h)
- **Blocks:** M1-I1-03, M1-I1-07
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** **OQ-004 resolved 2026-07-13 (rcooley): vendor the `llm-doc` corpus into this repo at a pinned upstream commit, with a documented refresh + UUID-reconciliation procedure against cisagov/Malcolm#964.** The cross-fork tie is therefore **refresh-based, not blocking** — this issue no longer negotiates a cross-fork contract or an in-repo-catalog-first fallback; it specifies the shape of the thing we now own a snapshot of. Anchors: proposal P1.1 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L195-L201`; cross-cutting `llm-doc` corpus-contract row `…:L163`; UUID-keyed catalog that remains the keyspace + cross-check `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L27-L37`. The cross-fork risk row (`…:L468`) is downgraded accordingly: staleness, not schedule coupling. **Execution corrections (2026-07-15, BINDING — see the Execution-corrections block above):** the concrete pin is `github.com/mmguero-dev/Malcolm@llm-doc c155c6782e792e1ed3b05c78eaecd15678be8744` (not `cisagov#964`); the artifact is the **single file `docs/dashboards-reference.md`** (not a directory of per-dashboard files); and the "document shape" clause (3) must describe the **actual** shape — `### <Title>` sections with an inline `* ID: [<uuid>]` first bullet, a description paragraph, `#### Visualizations`, and `#### Fields` — there is **no YAML frontmatter**, so drop the "stable frontmatter" phrasing and anchor stability to the `### <Title>` heading + inline `* ID:` bullet. `VENDOR.md` records SHA + content-hash.
- **Execution outcome (2026-07-15, commit `2e960bf9`, merged `1000735c` on `prop-grounding-0709/M1-I1`):** Delivered `api/project/ai/config/grounding/CORPUS_CONTRACT.md` (271 lines) — §0 SoT invariant, §1 vendor path + hands-off rule, §2 `VENDOR.md` required fields (as a table), §3 document shape + field mapping + tier split, §4 consumer contract (MAY-rely / MUST-tolerate / reconciliation authority), §5 cross-refs. The subagent fetched the pinned file read-only to verify (nothing vendored). **Inherited by downstream issues:** (a) the corpus content-hash for `M1-I1-07` is **SHA-256 `1dc6843fdca428a65636b0bc26492d2fd8fa3bf26d8177fb3865fb30d59dd33d`** (96 262 bytes, **85 dashboard entries**, 88 `###` headings of which 3 are ToC non-entries the generator skips); (b) **`#### Fields` is optional** — the "Actions and Results" entry has none, so `fields_of_interest` MUST be tolerated absent (every entry does have `#### Visualizations`); (c) `pointer` must use the **GFM slug algorithm** (slug-sensitive titles: `DCE/RPC`, `EtherNet/IP`, `X.509`, `ANSI C12.22`, …), and hint extraction must survive inline links/parentheticals; (d) the corpus's three `##` groups are **not** the `area` taxonomy (area = `*.yml` split, joined by UUID). No deviations from spec.

### M1-I1-02: Tier-0 entry schema & override-file contract

- **Description:** Fix the per-entry Tier-0 record shape — `title`, `uuid`, `tier`, **`area`**, `pointer` (deeplink/anchor into the corpus), one-line `hint`, optional `fields_of_interest` — where **`area` is the capability-area key whose allowed values are exactly the `config/dashboards/*.yml` basenames** (`protocols` / `ics` / `security` / `files` / …), per the **OQ-003 resolution**: the YAML filename *is* the area key, and no new taxonomy is introduced. Enumerate those allowed values here — this is the schema the generator (`M1-I1-03`) must populate and the override merge (`M1-I1-04`) merges against, so the area vocabulary is pinned in exactly one place. Also fix the **`tier0.overrides.yml` contract**: UUID-keyed, deep-merge precedence (override `hint`/`tier` wins over generated), and the `additions:` block schema for **synthetic capability-areas with no backing doc** (the "agent-skills-subsumed-into-Tier-0" hints). This is the pure data-contract both the generator (`M1-I1-03`) emits to and the override merge (`M1-I1-04`) merges against — pinned before either so their seam is stable. No parsing/generation code here. Implements the schema half of `prop-grounding-0709/P1.2`.
- **Labels:** grounding, documentation, python
- **Effort:** S (2–4h)
- **Blocks:** M1-I1-03, M1-I1-04
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** Per-entry shape and `additions:` block are specified verbatim in proposal P1.2 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L204-L214`. The override file mirrors the repo's existing curated-YAML-over-discovered pattern (`config/dashboards/*.yml` profiles), so the shape stays consistent with `DashboardCatalog`'s `profile` blocks `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L139-L148`. **OQ-003 resolved 2026-07-13 (rcooley): reuse the `config/dashboards/*.yml` file split as the capability-area taxonomy** — OQ-003's *Impact on issues* names **this issue** as "clarified: the `area` field's allowed values are exactly the `config/dashboards/*.yml` basenames," which is why `area` is now an explicit field of the record shape above (round-2 re-review, 2026-07-14: the clarification had landed in `M1-I1-03` but the schema issue that must *define* the field never carried it). **Grouping edge cases to settle here, not in the generator:** the file split is not uniformly capability-shaped — `connection_variants.yml` holds 8 dashboards that are **all `low_priority: true`** (geo maps and sub-views, not a capability area) and `opensearch.yml` holds 2 service-named "Overview" dashboards, while `protocols.yml` alone holds **36 of 61** entries (59%). The schema must state the exclusion/fold-in rule (which basenames are *not* emitted as Tier-0 areas, and where their entries go, if anywhere), because Tier-0 is **always-loaded** and this rule directly drives the token budget `M1-I1-05` asserts against. Area vocabulary source: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L42`.
- **Execution outcome (2026-07-15, commit `94ad59ed`, merged `ca115bd3` on `prop-grounding-0709/M1-I1`):** Delivered `api/project/ai/config/grounding/TIER0_SCHEMA.md` (282 lines). Per-file counts re-verified against the working tree (`protocols` 36 · `ics` 9 · `connection_variants` 8 all-`low_priority` · `files` 3 · `security` 3 · `opensearch` 2 = 61). **Contract decisions inherited downstream** (a few pinned where the plan left them open — flagged, not deviations): (a) **generated index container** = top-level `areas: { <area>: [entries] }` under `# GENERATED — DO NOT EDIT` (M1-I1-03 emits this); (b) **override file** has two optional top-level keys `overrides:` (UUID-keyed per-entry) + `additions:` (area-keyed lists), mirroring the catalog's top-level key, avoiding UUID/`additions` collision (M1-I1-04); (c) **merge semantics**: override wins on `hint`/`tier`/`fields_of_interest` only (`title`/`uuid`/`area`/`pointer` generator-owned, not grantable), `fields_of_interest` replaces wholesale (determinism), override for an unknown UUID is a **hard error** (overrides never create entries); (d) **`opensearch`→`overview`** is the one sanctioned basename→area rename, `connection_variants` excluded → legal `area` set `{protocols, ics, files, security, overview}` + synthetic keys via `additions:` only (**53 candidate entries** post-exclusion); (e) `uuid`/`pointer` are **resolution-only**, `tier ∈ {1,2}`, default `tier: 1`; the slug algorithm + byte-deterministic serialization are deferred to M1-I1-03, and `TIER0_TOKEN_BUDGET` to M1-I1-05.

### M1-I1-03: Tier-0 generator (`tools/gen_tier0.py`) + generated `tier0.index.yml`

- **Description:** Build the dev-only, build-time generator `api/project/ai/tools/gen_tier0.py` with two **explicitly different inputs**: (1) its **parse target is the vendored markdown corpus** (markdown-AST over the `llm-doc` snapshot vendored by `M1-I1-07` under `api/project/ai/config/grounding/corpus/`, per the OQ-004 resolution) — **not** the in-repo `config/dashboards/*.yml`, which is no longer a parse fallback; and (2) its **capability-area grouping still comes from the `config/dashboards/*.yml` file split** (protocols/ics/security/files/… — per the OQ-003 resolution, zero new taxonomy), joined to corpus entries by **UUID**. Emit `tier0.index.yml` with a `# GENERATED — DO NOT EDIT` header and entries conforming to `M1-I1-02`'s schema. Output must be **deterministic** (same vendored corpus → byte-identical index) so it is diff-reviewable and regeneration is a no-op when the pinned corpus is unchanged. A corpus UUID that does not resolve into the `*.yml` keyspace (or vice-versa) is a hard error surfaced by `M1-I1-07`'s reconciliation check, not silently dropped here. Implements the generator core of `prop-grounding-0709/P1.2`.
- **Labels:** grounding, python
- **Effort:** M (4–6h)
- **Blocks:** M1-I1-04, M1-I1-06
- **Blocked by:** M1-I1-01, M1-I1-02, M1-I1-07
- **Open Questions:** none
- **Notes:** **OQ-003 resolved 2026-07-13 (rcooley): reuse the `config/dashboards/*.yml` file split for capability-area grouping.** **OQ-004 resolved 2026-07-13 (rcooley): the vendored `llm-doc` corpus (pinned commit) is the content source-of-truth, so it is the parse target; `config/dashboards/*.yml` is the UUID keyspace.** Both decisions are now baked into the description above (content from the corpus, taxonomy + UUID keyspace from the `*.yml` split) — hence `M1-I1-07` (the vendoring + reconciliation) blocks this issue instead of an open OQ. Reuse the glob idiom `_discover_dashboards` `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L42-L49` to derive the area split. Generator + generated/curated split spec: proposal P1.2 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L204-L214`. Determinism is asserted by `M1-I1-06`. **Execution correction (2026-07-15, see the Execution-corrections block above):** the parse target is the single vendored file `api/project/ai/config/grounding/corpus/dashboards-reference.md` (not a corpus directory); parse it by markdown-AST over `### <Title>` sections with the inline `* ID:` bullet, `#### Visualizations`, and `#### Fields`. **Engineer determinism explicitly (review Rec 5):** emit YAML with a fixed key order, block style (`default_flow_style=False`), `sort_keys` pinned, anchors/aliases suppressed, and a trailing newline, so the byte-identical guarantee is built rather than incidental — otherwise `M1-I1-06`'s determinism assertion will flap. **Area edge-case policy (consumed from `M1-I1-02`, review Rec 2):** exclude the 8 `low_priority: true` `connection_variants.yml` entries from Tier-0 (the catalog already tracks `low_priority_ids` at `catalog.py:L33-L34`), and fold `opensearch.yml`'s 2 "Overview"-class dashboards into a generic/overview area; `protocols` legitimately holds 36 of 61, so lean on the proposal's compaction lever (`…:L473`) for that area's per-entry hints.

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
- **Notes:** Injection points and the resolution-only rule verified in place: `_SYSTEM_HEADER` `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/llm/prompts.py:L10-L27`, `{dashboard_topics}` at `…:L32` and `…:L46`, resolution-only at `…:L39`, `render_tool_prompt` + no-context path `…:L69-L147`. `system_text` assembly `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/safety.py:L641`. Token-budget assertion is net-new (no token accounting exists — see cross-cutting prompt-surface row `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L165` and the always-loaded-budget risk row `…:L473`). Proposal P1.3: `…:L217-L224`. **Pin the budget source (review Rec 4):** define the budget as a **named module constant `TIER0_TOKEN_BUDGET = 2000`** (≈12% of the 16k context window of the default model `phi4-q4_K_M`, leaving headroom for the tool list, UI context, and generation) with the derivation documented inline; **tokenizer** = `tiktoken` `cl100k_base` if it is already importable in the api image, else a conservative `ceil(len(text)/4)` char heuristic — record which was used. `M1-I1-06` asserts the real merged Tier-0 block is under this constant and that a synthetic over-budget block trips the assertion informatively. The `2000` value is confirmable against the real corpus during this issue; treat it as a documented default, not a magic number.

### M1-I1-06: Tier-0 test suite (determinism, override precedence, budget)

- **Description:** Commit a hermetic pytest (no LLM, no OpenSearch) asserting: (1) **generator determinism** — regenerating from a fixed corpus yields a byte-identical `tier0.index.yml`; (2) **override-merge precedence** — a fixture override's `hint`/`tier` wins over the generated entry and an `additions:` area appears in the merged output; (3) **budget assertion** — the assembled Tier-0 block is within the token budget on the real corpus, and the assertion fails informatively on a synthetic over-budget block. Guards the Tier-0 artifacts against silent drift as dashboards/areas are added. Realizes the "unit tests: generator determinism, override-merge precedence, budget assertion" deliverable of `prop-grounding-0709/P1`.
- **Labels:** grounding, testing, python
- **Effort:** S (2–3h)
- **Blocks:** none
- **Blocked by:** M1-I1-03, M1-I1-04, M1-I1-05
- **Open Questions:** none
- **Notes:** Directly validates the outputs of `M1-I1-03`/`04`/`05`. Deliverable list: proposal P1 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L228-L231`. Determinism + prompt-cache rationale ties to the always-loaded-budget risk `…:L473`. The corpus-side reconciliation check lives with the vendoring (`M1-I1-07`), not here — this suite guards the Tier-0 artifacts, that one guards the corpus snapshot. **Fold in (review Rec 6):** add a **freshness assertion** — the committed `tier0.index.yml` byte-equals a fresh regeneration from the vendored corpus (catches a hand-edit or a stale check-in), which is the executable form of the "GENERATED — DO NOT EDIT" header. State that this suite runs under the existing pytest CI (it is not a local-only guard).

### M1-I1-07: Corpus vendoring + UUID reconciliation

- **Description:** **Vendor Seth's `llm-doc` LLM-readable corpus into this repo** at a **pinned upstream commit**, under the vendor path fixed by `M1-I1-01` (proposed `api/project/ai/config/grounding/corpus/`), with the `VENDOR.md` provenance record (upstream repo/branch = cisagov/Malcolm `llm-doc` / #964, pinned commit SHA, vendoring date, refresh procedure). Three deliverables: (1) **the vendored snapshot itself**, committed and marked generated/vendored (no hand-edits); (2) a **refresh script + documented procedure** (`tools/refresh_grounding_corpus.py` or equivalent) that re-pulls the upstream corpus at a given ref, re-pins `VENDOR.md`, and emits a reviewable diff — so a corpus refresh is a routine, auditable operation rather than a re-negotiation; and (3) an **automated UUID-reconciliation check**, runnable in CI, asserting that **every UUID in the vendored corpus resolves in `config/dashboards/*.yml` and vice-versa**, failing **informatively** on drift (report the orphan UUIDs on each side, the vendored pin, and the remediation — re-pin, add the dashboard, or add a documented exception list). This is the issue that converts the initiative's one cross-fork dependency from a schedule blocker into a periodic refresh concern, and it is what makes the vendored corpus safely parseable by the Tier-0 generator (`M1-I1-03`) and ingestible by Iteration 2's grounding-index ingest (`M1-I2-03`). Realizes the vendoring/reconciliation half of `prop-grounding-0709/P1.1`.
- **Labels:** corpus-contract, integration, python, testing
- **Effort:** S–M (4–6h)
- **Blocks:** M1-I1-03; M1-I2-03 (cross-iteration — Iteration 2 grounding-corpus ingest)
- **Blocked by:** M1-I1-01
- **Open Questions:** none
- **Notes:** Net-new issue from the **OQ-004 resolution (2026-07-13, rcooley)**: vendor the `llm-doc` corpus in-repo at a pinned upstream commit, with a documented refresh + UUID-reconciliation procedure against cisagov/Malcolm#964. Division of authority set by that resolution and by OQ-003 (resolved same day): the **vendored corpus is the content source-of-truth** (Tier-1/Tier-2 text; also the M2 corpus-fitness gold set — `M2-I1-01`), while **`config/dashboards/*.yml` is the UUID keyspace** and supplies the Tier-0 capability-area taxonomy — which is exactly why the reconciliation check is bidirectional. Contract/path/provenance shape comes from `M1-I1-01` (hence the block). Cross-check target: UUID-keyed catalog loader `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L27-L49`. Corpus-contract row: proposal `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L163`; cross-fork risk row now downgraded to staleness `…:L468`. Iteration 2's `M1-I2-03` records this dependency in prose (its UUID keyspace is fixed by the Iteration-1 corpus contract); the edge is cross-iteration and does not participate in this iteration's Blocks/Blocked-by symmetry. **Execution corrections (2026-07-15, see the Execution-corrections block above):** vendor source = `github.com/mmguero-dev/Malcolm@llm-doc` pinned at `c155c6782e792e1ed3b05c78eaecd15678be8744` (supersedes `cisagov/Malcolm#964` as the *current* source; #964 stays the refresh target); the snapshot is the single file `dashboards-reference.md`; `VENDOR.md` records the upstream **SHA + a content-hash** of the vendored file (review Rec 3); and the reconciliation check runs under the existing pytest CI (review Rec 6 — "runnable in CI" made explicit). Expect the 85-vs-61 UUID drift to surface region-map/variant orphans; ship the initial documented exception list rather than failing the first run.
