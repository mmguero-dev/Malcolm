# Handoff Record — prop-grounding-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 8
**Date**: 2026-07-09
**Downstream consumer**: `hierarchical-initiative-planning` SOP
**Planning-tree path**: `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/`
(mirrors `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/` and
`docs/ai-integration/prop-langgraph-0513-langgraph-migration/`)

## Handoff checklist (Phase 8)

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Proposal at a stable path under `docs/.../proposals/` | ✅ | `grounding-telemetry-fitness-07-09-2026.md` |
| 2 | Status header reads `Stable` (not `Draft`) | ✅ | header + `Stabilized: 2026-07-09` |
| 3 | Every phase header slug-prefixed | ✅ | P0–P5 all `## prop-grounding-0709/PN:` (audit Cat 6 clean) |
| 4 | Every cross-proposal reference slug-qualified | ✅ | `prop-dspy-route-0709`, `prop-langgraph-0513`, roadmap A1/A2/A3, ADR-007 |
| 5 | Every boundary claim cites path:line | ✅ | Overlap matrix + `research-notes/02` boundary table (F1/F4–F9 fixed) |
| 6 | Audit report filed; verdict `pass`/`pass-with-concerns` | ✅ | `audit-report.md` — verdict **`pass-with-concerns`** (0 blockers, 3 concerns resolved) |
| 7 | Supersession patches applied or tracked | ✅ | `supersession-patches.md` — Patches 1–4 (roadmap A1/A2/A3 + OQs), land path = same MR (applied) |
| 8 | Phases sized in milestone-derivable units | ✅ | Implementation Summary table (effort/tier/blocks/blocked-by) |
| 9 | Risks and Open Questions populated | ✅ | 7 risks, 7 open questions |
| 10 | SLUGS.md entry committed | ✅ | `SLUGS.md` — Status: Stable |
| 11 | Planning-tree path specified | ✅ | `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/` |
| 12 | (large proposal) no `prop-<slug>/<phase-slug>` branch pushed before checklist | ✅ | none created; implementation branches derive post-planning |

**Result**: 12/12 → handoff checklist passes. Proposal is `Stable` and ready for
milestone decomposition.

## Downstream-path decision

**Large proposal** (~18–22d, 5 implementation phases) → hand off to
`hierarchical-initiative-planning`. Its Phase-1 input contract is satisfied by the
checklist above.

## Suggested milestone boundaries (advisory — planning SOP decides)

- **M-A1 — Ground**: `P1` (grounding corpus + Tier 0) + `P2` (tiered retrieval).
  Tier-1, foundational; extends `rag.py`; unblocks Initiative B later.
- **M-A3 — Evaluate**: `P3` (corpus-fitness eval) + `P4` (model-fitness matrix).
  **Blocked by `prop-dspy-route-0709/P1`** (consumes its harness) + A1 corpus.
- **M-A2 — Observe**: `P5` (telemetry index + dashboards). Lowest intra-proposal
  priority; parallel-safe with M-A1.

Sequencing: M-A1 first; M-A3 after the sibling's P1 stabilizes; M-A2 parallel/last.

## Deployment dependencies (from scope statement; planning must confirm reachable)

- ~~**Seth's `llm-doc` corpus** (cisagov/Malcolm#964) — A1 ingest + corpus-fitness eval;
  cross-fork, needs a stable corpus contract.~~ **RESOLVED (2026-07-13, planning OQ-004):**
  the corpus is **vendored in-tree** (pinned upstream commit + refresh/UUID-reconciliation
  procedure), so #964 is a **refresh concern, not a blocking deployment dependency**.
  M1/M2 no longer wait on the cross-fork timeline.
- **`prop-dspy-route-0709/P1` harness** — A3 consumes corpus store + `route_metric` +
  CI floor; **proposal-level dependency**.
- **Ollama endpoint** (rlyeh socat relay) — every corpus-fitness + model-fitness run.
- **`ANTHROPIC_API_KEY`** — cloud models in the matrix + optional faithfulness judge.
- **OpenSearch dev cluster** — Tier-1 semantic retrieval + telemetry index + dashboards.
- **Model catalog** (`config/models/*.yml`, ~28 cards) — matrix model universe.
- **Representative hardware classes** (laptop/NUC, mid-server, GPU workstation) — to
  *complete* the K-hardware dimension of the matrix.

## Companion artifacts

- `research-notes/00-scope-statement.md`, `01-prior-art-and-boundary.md`,
  `02-synthesis-and-boundary.md`, `03-research-dispatch.md`
- `audit-report.md` (Phase 6)
- `supersession-patches.md` (Phase 7)
- `spikes/` (empty; reserved)

## Phase 9 (case study) — decision gate

- Trigger 1 (audit `needs-revision`): **no** — verdict `pass-with-concerns`, 0 blockers.
- Trigger 2 (supersession modified a sibling proposal): **fired** — Patches 1–4 edited
  the roadmap DRAFT. But this is **planned formalization of a predecessor roadmap**, not
  a surprising cross-proposal collision.
- Trigger 3 (mid-flight scope change): **partial** — A2 was deferred then re-added on
  user direction; handled cleanly in Phase 1, no rework.
- Trigger 4 (first-use of a new SOP version): **no** — v1.2, second use in this project.
- Trigger 5 (novel failure mode): **no** — the notable finding is *positive* ("extend,
  don't build": the substrate already carries the spine).
- Trigger 6 (cross-project blast radius): **soft** — cross-fork corpus dep (#964), flagged.
- Trigger 7 (user request): **no** (not yet).

**Verdict**: gate fired on trigger 2; the user then explicitly requested capture
(trigger 7). **CAPTURED** — case study filed at
`docs/ai-integration/sops/research-and-proposal-authoring/case-studies/grounding-telemetry-fitness-2026-07-09.md`
(case prefix `GR-F`). Lead finding **GR-F1**: the roadmap's prose over-scoped Initiative A
as greenfield; repo-grounded Phase-3 research found the substrate already carried the
spine — the inverse of the sibling's DR-F1 (doc *lagged* code; here doc *ignored* code).
