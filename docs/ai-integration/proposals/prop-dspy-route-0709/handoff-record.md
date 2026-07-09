# Handoff Record — prop-dspy-route-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 8
**Date**: 2026-07-09
**Downstream consumer**: `hierarchical-initiative-planning` SOP
**Planning-tree path**: `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/`
(mirrors `docs/ai-integration/prop-langgraph-0513-langgraph-migration/`)

## Handoff checklist (Phase 8)

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Proposal at a stable path under `docs/.../proposals/` | ✅ | `dspy-optimized-routing-07-09-2026.md` |
| 2 | Status header reads `Stable` (not `Draft`) | ✅ | header + `Stabilized: 2026-07-09` |
| 3 | Every phase header slug-prefixed | ✅ | P0–P7 all `## prop-dspy-route-0709/PN:` (re-audit Cat 6) |
| 4 | Every cross-proposal reference slug-qualified | ✅ | `prop-langgraph-0513`, roadmap A2/A3, ADR-007 |
| 5 | Every boundary claim cites path:line | ✅ | Overlap matrix + `research-notes/02` boundary table (F4/F5 fixed) |
| 6 | Audit report filed; verdict `pass`/`pass-with-concerns` | ✅ | `audit-report.md` — re-audit verdict **`pass`** (0 blockers, 0 concerns) |
| 7 | Supersession patches applied or tracked | ✅ | `supersession-patches.md` — Patch 1 (roadmap A3), land path = same MR |
| 8 | Phases sized in milestone-derivable units | ✅ | Implementation Summary table (effort/tier/blocks/blocked-by) |
| 9 | Risks and Open Questions populated | ✅ | 8 risks, 5 open questions |
| 10 | SLUGS.md entry committed | ✅ | `SLUGS.md` — Status: Stable |
| 11 | Planning-tree path specified | ✅ | `docs/ai-integration/prop-dspy-route-0709-dspy-optimized-routing/` |
| 12 | (large proposal) no `prop-<slug>/<phase-slug>` branch pushed before checklist | ✅ | none created; implementation branches derive post-planning |

**Result**: 12/12 → handoff checklist passes. Proposal is `Stable` and ready for
milestone decomposition.

## Downstream-path decision

**Large proposal** (~12–16d core, 7 phases) → hand off to
`hierarchical-initiative-planning`. Its Phase-1 input contract is satisfied by the
checklist above.

## Suggested milestone boundaries (advisory — planning SOP decides)

- **M1 — Measure**: `P1` (eval harness) + `P2` (hardening & telemetry). Tier-1,
  standalone value; unblocks everything.
- **M2 — Tune**: `P3` (routing knobs) + `P4` (DSPy offline foundation).
- **M3 — Optimize & ship**: `P5` (evolutionary bakeoff) + `P6` (bake +
  productionization). Tier-3; the DSPy payoff.
- **M4 — Stretch** (optional): `P7` (runtime DSPy + Refine constraints).

## Deployment dependencies (from scope statement; planning must confirm reachable)

- Ollama endpoint (rlyeh socat relay) — eval/compile against local models.
- `ANTHROPIC_API_KEY` — fallback floor + DSPy teacher/reflection LM.
- LiteLLM dev endpoint — DSPy default backend (or local-Ollama-direct).
- OpenSearch dev cluster — routing telemetry (T6) + `opensearch`-marked tests.

## Companion artifacts

- `research-notes/00-scope-statement.md`, `01-prior-art-summary.md`,
  `02-synthesis-and-boundary.md`, `03-gepa-evolutionary-optimizer.md`
- `audit-report.md` (Phase 6 + re-audit)
- `supersession-patches.md` (Phase 7)
- `spikes/` (Phase P4.1 DSPy offline spike lands here)

## Phase 9 (case study) — CAPTURED

Decision gate: trigger **1** (audit reached `needs-revision`), trigger **3/sibling**
(supersession patch modifies roadmap A3), and trigger **6** (user request) all
fired → **capture**.

**Case study filed**:
`docs/ai-integration/sops/research-and-proposal-authoring/case-studies/dspy-optimized-routing-2026-07-09.md`
(case prefix `DR-F`). Lead finding **DR-F1**: authoring against an ADR body whose
patch index (≤14) lagged the merged code state (Patches 15–19) produced an
already-shipped-work blocker — caught by the Phase-6 audit (category 4), not
Phase 2. Cross-linked from the SOP CHANGELOG (Unreleased — evidence queued).
