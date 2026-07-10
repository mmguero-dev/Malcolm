---
title: "Iteration 1: Grounding Corpus and Tier 0"
type: note
permalink: prop-grounding-0709/planning/m1-ground/iteration-1-grounding-corpus-and-tier0
sop-version: 1.3
tags: [planning, milestone-1, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-6h). This is a
  deliberate initiative-wide scale convention (documented in the sibling
  prop-dspy-route-0709 M1 tree and its M3-I1 iteration), NOT under-decomposition:
  the iteration totals ~24h (about one 8/80 work package), and each issue is a
  distinct independently-reviewable outcome across the ingest-contract /
  entry-and-override-schema / generator / override-merge / prompt-injection /
  test-suite seams (merging would blur those seams and couple the cross-fork
  corpus decision to the prompt-budget wiring). No issue exceeds the
  one-third-iteration-capacity cap (~8h). Hours reflect solo-dev +
  Claude-assisted execution. Justified exception to the section-1 8h floor per
  sizing-heuristics section-3.
---

# Iteration 1: Grounding Corpus and Tier 0

**Milestone:** M1 — ground
**Goal:** A build-time Tier-0 navigation index exists and is injected into the routing prompt under a token budget: (a) a documented corpus-ingest contract against Seth's `llm-doc` / cisagov#964 with an in-repo-catalog-first + drift-reconciliation plan; (b) `tools/gen_tier0.py` deterministically emits a `# GENERATED — DO NOT EDIT` `tier0.index.yml` with per-entry `title`/`uuid`/`tier`/`pointer`/`hint`/optional `fields_of_interest`, capability-areas grouped by the existing `config/dashboards/*.yml` file split; (c) a UUID-keyed `tier0.overrides.yml` deep-merges over the generated index (override `hint`/`tier` wins; `additions:` block carries synthetic areas); and (d) the merged Tier-0 block is injected into `render_tool_prompt` (replacing the thin `{dashboard_topics}` line on both context and no-context paths), UUIDs kept resolution-only, guarded by a build-time token-budget assertion. Committed under `api/project/ai/tools/`, `api/project/ai/config/`, and the prompt module, loadable by the pytest harness.
**Estimated Effort:** ≈24h (≈3d) — 4×S + 2×M

This iteration realizes proposal `prop-grounding-0709/P1` (Grounding corpus & Tier 0 nav index — P1.1 corpus contract, P1.2 Tier-0 generator + override merge, P1.3 prompt injection + budget). It is the substrate the whole milestone stands on: Iteration 2's `malcolm-ai-grounding` index and retrieval `@tool`s (P2) ground the *agent*, but the always-loaded Tier-0 nav block is what lets the router point at a capability-area and a specific dashboard UUID before any retrieval call fires. The proposal's thesis — *extend, don't build* — was verified against the code as planned: the generator reuses the catalog's glob-and-merge idiom, and the prompt block slots into the existing `render_tool_prompt` contract with **no node-topology change** (owned by `prop-langgraph-0513`).

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P1 (Grounding corpus & Tier 0): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L191-L231`
- Cross-cutting integration table (corpus contract, prompt surface, UUID-keyed catalog rows): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L156-L165`
- Existing glob-and-merge idiom the generator/override reuse (`_discover_dashboards`): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L21-L49`
- Prompt surface the Tier-0 block replaces (`{dashboard_topics}` at L32/L46; resolution-only rule at L39; `render_tool_prompt` at L69): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/llm/prompts.py:L10-L147`
- `system_text` assembly point (Tier-0 flows through here, unchanged contract): `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/agent/safety.py:L641`
- Boundary (M1 registers a prompt block only; no routing-topology change — owned by prop-langgraph-0513): `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L433`

## Prerequisites

- **None within M1** — this is the initiative's first milestone and first iteration; no upstream milestone dependency. (Milestone M1 as a whole "needs cisagov#964 corpus to *complete*", but the in-repo-catalog-first path unblocks execution now.)
- **OQ-004 (corpus source-of-truth + UUID drift)** blocks `M1-I1-01` (the ingest contract that documents the source decision) and `M1-I1-03` (the generator, whose parse target — in-repo `*.yml` vs #964 markdown — depends on the decision). Resolve it (or record a risk-acceptance override) before those two issues execute; the leaning ("in-repo now, #964 later") keeps them low-risk.
- **OQ-003 (Tier-0 area-grouping source)** blocks `M1-I1-03` (the generator groups entries into capability-areas). The leaning ("reuse the `config/dashboards/*.yml` file split") is zero-new-taxonomy; if it holds, the generator ships against the existing split.

## Issues

### M1-I1-01: Corpus-ingest contract & #964 drift-reconciliation plan

- **Description:** Author the cross-fork ingest contract against Seth's `dashboards-reference.md` (`llm-doc` branch, cisagov/Malcolm#964): the required per-dashboard **stable anchors/frontmatter**, **stable UUIDs**, and the **tier content split** (Tier-1 concise = title/UUID/viz-list/fields-of-interest; Tier-2 detail = use-cases, panels, related log types). Include the near-term **in-repo-catalog-first** decision and a **drift-reconciliation plan** — the concrete check that in-repo catalog UUIDs ⊆ #964 UUIDs at the switch, and what happens on a mismatch. This contract note is the foundational agreement the generator (`M1-I1-03`) and Iteration 2's index key both consume; it is a documentation/contract artifact, not code. Implements `prop-grounding-0709/P1.1`.
- **Labels:** corpus-contract, documentation, integration, research
- **Effort:** S (3–4h)
- **Blocks:** M1-I1-03
- **Blocked by:** none
- **Open Questions:** OQ-004
- **Notes:** The source-of-truth choice (in-repo vs #964) and the UUID-drift reconciliation are exactly OQ-004's decision — hence the block. Anchors: proposal P1.1 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L195-L201`; cross-cutting `llm-doc` corpus-contract row `…:L163`; in-repo UUID-keyed catalog the near-term source `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L27-L37`. This is the one cross-fork dependency in the initiative (proposal risk row `…:L468`).

### M1-I1-02: Tier-0 entry schema & override-file contract

- **Description:** Fix the per-entry Tier-0 record shape — `title`, `uuid`, `tier`, `pointer` (deeplink/anchor into the corpus), one-line `hint`, optional `fields_of_interest` — and the **`tier0.overrides.yml` contract**: UUID-keyed, deep-merge precedence (override `hint`/`tier` wins over generated), and the `additions:` block schema for **synthetic capability-areas with no backing doc** (the "agent-skills-subsumed-into-Tier-0" hints). This is the pure data-contract both the generator (`M1-I1-03`) emits to and the override merge (`M1-I1-04`) merges against — pinned before either so their seam is stable. No parsing/generation code here. Implements the schema half of `prop-grounding-0709/P1.2`.
- **Labels:** grounding, documentation, python
- **Effort:** S (2–4h)
- **Blocks:** M1-I1-03, M1-I1-04
- **Blocked by:** none
- **Open Questions:** none
- **Notes:** Per-entry shape and `additions:` block are specified verbatim in proposal P1.2 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L204-L214`. The override file mirrors the repo's existing curated-YAML-over-discovered pattern (`config/dashboards/*.yml` profiles), so the shape stays consistent with `DashboardCatalog`'s `profile` blocks `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L139-L149`.

### M1-I1-03: Tier-0 generator (`tools/gen_tier0.py`) + generated `tier0.index.yml`

- **Description:** Build the dev-only, build-time generator `api/project/ai/tools/gen_tier0.py` that parses the corpus (per OQ-004's resolved source: in-repo `config/dashboards/*.yml` near-term, `dashboards-reference.md` markdown-AST later) into `tier0.index.yml` with a `# GENERATED — DO NOT EDIT` header, entries conforming to `M1-I1-02`'s schema, **grouped into capability-areas by reusing the existing `config/dashboards/*.yml` file split** (protocols/ics/security/files/… — zero new taxonomy). Output must be **deterministic** (same corpus → byte-identical index) so it is diff-reviewable and regeneration is a no-op when the corpus is unchanged. Implements the generator core of `prop-grounding-0709/P1.2`.
- **Labels:** grounding, python
- **Effort:** M (4–6h)
- **Blocks:** M1-I1-04, M1-I1-06
- **Blocked by:** M1-I1-01, M1-I1-02, OQ-003, OQ-004
- **Open Questions:** OQ-003, OQ-004
- **Notes:** OQ-003 fixes the **capability-area grouping source** (leaning: reuse the `*.yml` file split) and OQ-004 fixes the **parse target** (in-repo YAML vs #964 markdown) — the two decisions that materially change this file's implementation, hence both block it. Reuse the glob idiom `_discover_dashboards` `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L42-L49`. Generator + generated/curated split spec: proposal P1.2 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L204-L214`. Determinism is asserted by `M1-I1-06`.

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
- **Notes:** Directly validates the outputs of `M1-I1-03`/`04`/`05`. Deliverable list: proposal P1 `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md:L228-L231`. Determinism + prompt-cache rationale ties to the always-loaded-budget risk `…:L473`.
