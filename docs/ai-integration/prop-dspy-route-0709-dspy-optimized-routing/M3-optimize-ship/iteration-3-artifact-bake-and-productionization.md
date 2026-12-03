---
title: "Iteration 3: Artifact Bake and Productionization"
type: note
permalink: prop-dspy-route-0709/planning/m3-optimize-ship/iteration-3-artifact-bake-and-productionization
sop-version: 1.3
tags: [planning, milestone-3, iteration]
sizing-rationale: >
  Six issues — within the 4–8 per-iteration target for a solo/small team.
  Four S-rated issues (M3-I3-01 in-process extraction, M3-I3-03 CI-floor
  verification, M3-I3-04 artifact-store convention, M3-I3-06 runtime-purity
  invariant) sit below the strict PMBOK 8h floor cited in sizing-heuristics
  § 2; this is intentional and consistent across the initiative (mirrors
  M1-I1). Each is a coherent atomic work package (an in-process extraction
  guarded against PR #8093, a CI-floor equal-or-better gate, a version-stamp
  naming convention + store, an import-graph purity check) that would lose
  reviewability if merged into the M-scale bake or telemetry issues. No issue
  exceeds the 80h ceiling. Vertical slice: the outcome is the winning artifact
  live in the production `with_structured_output` prompt path with a
  proven-DSPy-free runtime — not a horizontal "prompts layer / telemetry
  layer" split.
---

# Iteration 3: Artifact Bake and Productionization

**Milestone:** M3 — optimize-ship
**Goal:** The **winning compiled artifact is baked into the production prompt path** (Mode A) — instructions + demos extracted in-process (avoiding the DSPy PR #8093 demo-drop bug) into `llm/prompts.py` constants + `config/prompts/*/*.yml` few-shot, preserving the `render_tool_prompt` contract, and verified **equal-or-better** on the held-out test via the M1 CI floor — with a **version-stamped artifact store + provenance telemetry**, and a **runtime-purity CI invariant** proving **no `dspy`/`litellm` import is reachable from the runtime image**.
**Estimated Effort:** ~1.5–2.5 calendar days at solo pace (4×S + 2×M; the proposal's P6 ~2d).

## Prerequisites

- **M3-I2 (`gepa-evolutionary-and-bakeoff`) complete.** Iteration 3 bakes the winning compiled program selected in M3-I2-05 (the resolution of OQ-002). Without a selected winner there is nothing to extract or bake.
- Transitively: M1 (`measure`) supplies the **P1 CI floor gate** (`tests/test_routing_accuracy.py`) that M3-I3-03 verifies against, and the **P2.3 routing-telemetry loop** (`agent/tracing.py`) that M3-I3-05 extends; M2 supplies the dev-only `dspy` group whose runtime-absence M3-I3-06 asserts.

## Documentation references consulted during planning

- Proposal P6.1 (extract + bake — Mode A; in-process `program.predictors()`; PR #8093 avoidance; preserve `render_tool_prompt`): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L399-L405`
- Proposal P6.2 (artifact versioning — D5; `router_<optimizer>_<score>_<date>.json` + provenance telemetry): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L407-L411`
- Proposal P6.3 (runtime-purity invariant): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L414-L418`
- Proposal cross-cutting integration table (prompt surface — preserve `render_tool_prompt` contract + `_SAFETY_SUFFIX` append): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L150`
- Proposal Success criterion 3 (baked prompt matches-or-beats hand-written on held-out test; no `dspy`/`litellm` reachable from runtime image): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L513`
- `render_tool_prompt` (contract the bake must preserve): `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/llm/prompts.py:L69`
- `_SAFETY_SUFFIX` append point (production system-prompt suffix): `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L125`
- `config/prompts/*/*.yml` few-shot files (bake target; arkime / opensearch_dashboards / netbox / strelka exist today): `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/config/prompts/`
- `agent/tracing.py` (OTel → OpenSearch `_bulk` exporter — the P2.3 telemetry path M3-I3-05 extends): `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/tracing.py`
- SOP sizing-heuristics (binding for issue-count + 8/80 evaluation): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/sops/hierarchical-initiative-planning/sizing-heuristics.md`

## Proposal anchors

- P6 § Artifact bake + productionization (parent phase; gated by the P1 CI floor): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L395-L397`
- P6.1 § Extract + bake (Mode A): `...:L399-L405`
- P6.2 § Artifact versioning (D5): `...:L407-L411`
- P6.3 § Runtime-purity invariant: `...:L414-L418`
- P6 § Deliverables: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L420-L424`

## Issues

### M3-I3-01: In-process winning-artifact extraction

- **Description:** Extract `p.signature.instructions` + `p.demos` **in-process** from the winning compiled program (M3-I2-05) via `program.predictors()` — NOT via a save/reload round-trip, which avoids the DSPy PR #8093 demo-drop bug — asserting the extracted demo set is non-empty. Produce a plain-Python `{instructions, demos}` artifact that the bake step (M3-I3-02) and the artifact store (M3-I3-04) consume. **Acceptance:** an extracted `{instructions, demos}` artifact from the selected winner, obtained in-process (no save/reload), with a non-empty-demos assertion.
- **Labels:** `dspy`, `python`
- **Effort:** S (1-4 hr)
- **Blocks:** M3-I3-02, M3-I3-04
- **Blocked by:** M3-I2-05
- **Open Questions:** —
- **Notes:** In-process `program.predictors()` extraction avoids PR #8093 (demos dropped on reload) per proposal P6.1 `...:L399-L405` and the risk row `...:L502`. The non-empty-demos assertion mirrors the M3-I1-03 teacher-bootstrap guard.

### M3-I3-02: Baked optimized prompt + few-shot

- **Description:** Bake the extracted instructions into `llm/prompts.py` constants and the extracted demos into the `config/prompts/*/*.yml` few-shot files, **preserving the `render_tool_prompt` contract** (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/llm/prompts.py:L69`) and the `_SAFETY_SUFFIX` append (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L125`). No node topology or schema change — the production transport stays LangChain `with_structured_output(ToolSelection)`. **Acceptance:** the baked constants + yml render through `render_tool_prompt` with an unchanged signature/shape, `_SAFETY_SUFFIX` is still appended, and the existing hermetic prompt/rendering tests pass.
- **Labels:** `routing`, `python`
- **Effort:** M (4-8 hr)
- **Blocks:** M3-I3-03
- **Blocked by:** M3-I3-01
- **Open Questions:** —
- **Notes:** Preserve the `render_tool_prompt` contract per the cross-cutting integration table `...:L150` and P6.1 `...:L399-L405`. Production lane transport unchanged (`with_structured_output`) `...:L128-L133`. The `config/prompts/*/*.yml` few-shot tree exists today (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/config/prompts/`).

### M3-I3-03: CI-floor equal-or-better verification

- **Description:** Verify the baked prompt **matches-or-beats** the hand-written prompt on the **held-out test** via the M1 CI floor gate (`tests/test_routing_accuracy.py`), across the spectrum models — the P6.1 acceptance and Success-criterion 3 gate. The bake fails if the baked artifact regresses the committed floor. **Acceptance:** the M1 CI floor gate is green with the baked artifact and records a delta ≥ 0 vs the hand-written baseline on the held-out test.
- **Labels:** `eval-harness`, `testing`
- **Effort:** S (1-4 hr)
- **Blocks:** —
- **Blocked by:** M3-I3-02
- **Open Questions:** —
- **Notes:** Extends the M1/P1 CI floor gate (T2) — not a competing gate. Cite proposal Success criterion 3 `...:L513`, P6.1 verify `...:L405`, and P6 gated-by-P1-CI-floor `...:L395-L397`.

### M3-I3-04: Version-stamped artifact store

- **Description:** Store the compiled programs + baked-artifact provenance version-stamped as `router_<optimizer>_<score>_<date>.json` (D5) — the durable record of which optimizer / held-out score / date produced the live baked prompt, enabling re-compile-cadence decisions as the corpus grows. **Acceptance:** the winning + candidate compiled programs are persisted under the `router_<optimizer>_<score>_<date>.json` convention with provenance fields (optimizer, held-out score, date, corpus version).
- **Labels:** `dspy`, `configuration`
- **Effort:** S (1-4 hr)
- **Blocks:** M3-I3-05
- **Blocked by:** M3-I3-01
- **Open Questions:** —
- **Notes:** Cite proposal P6.2 (D5) `...:L407-L411`. The naming ties the served artifact back to its bakeoff evidence (M3-I2-05).

### M3-I3-05: Artifact-provenance telemetry

- **Description:** Log which baked-artifact version served each request into the M1 / P2.3 routing-telemetry loop (`agent/tracing.py`, OTel → OpenSearch `_bulk` exporter), closing the loop between the served prompt and the corpus-fitness signal (re-compile cadence). **Acceptance:** routing-telemetry documents in OpenSearch carry the artifact-version field alongside the existing chosen-tool / confidence / latency / model-id fields.
- **Labels:** `routing`, `integration`
- **Effort:** M (4-8 hr)
- **Blocks:** —
- **Blocked by:** M3-I3-04
- **Open Questions:** —
- **Notes:** Extends the M1 / P2.3 telemetry signal (T6) at `agent/tracing.py` (`github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/tracing.py`). Cite proposal P6.2 provenance-telemetry `...:L407-L411` and P2.3 `...:L251-L256`. Telemetry index naming ties roadmap A2 / OQ-003, which is **M1-scoped and resolved before M3** — no action here beyond the field addition.

### M3-I3-06: Runtime-purity CI invariant

- **Description:** Add a CI invariant asserting **no `dspy`/`litellm` import is reachable from the runtime image** (the Mode-A guarantee that preserves provider portability + neutralizes the LiteLLM supply-chain class). E.g., an import-graph / AST check over the runtime package plus a container-side `python -c "import dspy"` expected-to-fail assertion, wired into the merge gate. **Acceptance:** a green CI check that fails the merge if any runtime-reachable module imports `dspy` or `litellm`.
- **Labels:** `supply-chain`, `testing`
- **Effort:** S (1-4 hr)
- **Blocks:** —
- **Blocked by:** — (independent of the bake chain; can run in parallel once the M2 dev-only `dspy` group exists)
- **Open Questions:** —
- **Notes:** Cite proposal P6.3 `...:L414-L418`, Success criterion 3 (no `dspy`/`litellm` reachable from runtime image) `...:L513`, the LiteLLM supply-chain risk row (Mode A keeps them out) `...:L500`, and the dev-only-group constraint `...:L153`.

## Iteration completion criteria

- [ ] All 6 issues closed.
- [ ] Winning `{instructions, demos}` extracted in-process (no save/reload), demos asserted non-empty (M3-I3-01).
- [ ] Instructions baked into `llm/prompts.py`, demos into `config/prompts/*/*.yml`, `render_tool_prompt` contract + `_SAFETY_SUFFIX` preserved (M3-I3-02).
- [ ] M1 CI floor gate green: baked prompt ≥ hand-written on the held-out test across the spectrum (M3-I3-03).
- [ ] Compiled programs + provenance version-stamped as `router_<optimizer>_<score>_<date>.json` (M3-I3-04).
- [ ] Served artifact version logged into the P2.3 OpenSearch telemetry loop (M3-I3-05).
- [ ] Runtime-purity CI invariant green: no `dspy`/`litellm` import reachable from the runtime image (M3-I3-06).
