# Scope Statement — prop-dspy-route-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 1
**Date**: 2026-07-09
**Slug (allocated Phase 5)**: `prop-dspy-route-0709`

## User intent (verbatim)

> "review our work on the langchain-poc ai-integration and come up with some work
> items we could do that would test our existing functionality and/or experiments
> we could run for modifying the routing capabilities and how we could integrate
> DSPy into our integration" — followed by — "use this information to feed into our
> proposal writing SOP so we can write all of this up in a proposal to maintain our
> consistent workflow and traceability."

## Four scope questions

1. **What does "done" look like?** (one sentence)
   A CI-gated routing-accuracy eval harness plus a DSPy offline-optimizer that
   emits improved prompt+few-shot artifacts into the existing `with_structured_output`
   routing path, raising and *stabilizing* tool-selection accuracy on the
   Malcolm-shaped query corpus across the small-model spectrum.

2. **Rough effort**: ~2–3 weeks (large proposal; multi-phase).

3. **Standalone or extension?** **(a) Standalone proposal.** It is the first formal
   SOP proposal spun out of the DRAFT post-cutover roadmap
   (`docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md`),
   formalizing the eval-harness mechanics + a new DSPy optimizer workstream. It
   boundary-cites roadmap Initiative A3 (which retains the *model-fitness matrix*
   customer deliverable) and files a supersession patch against A3 for the
   eval-harness-mechanics slice.

4. **Cross-project blast radius?** **No.** All changes live under
   `api/project/ai/` and `docs/ai-integration/` on the `langchain-poc` fork. No
   `_hub/`, no sibling AIGENTIC repos, no shared infra. New third-party deps
   (`dspy`, transitively `litellm`) are dev/eval-time only under the recommended
   offline-optimizer design.

## Sizing-heuristic verdict

**Large proposal** (3 days – 2 weeks+, multi-phase). Full SOP applies. Split risk
was assessed and mitigated by scoping OUT the roadmap-owned experiments (R4
structural intent-router → roadmap B1; R5 RAG routing → roadmap A1; R6
model-fitness matrix → roadmap A3). What remains is one coherent thesis:
*measure routing, then optimize it with DSPy without changing the production
transport.*

## Scope (locked with user 2026-07-09)

**IN**
- Track 1 — Eval harness (T1–T6): versioned labeled corpus, assertion-bearing
  routing-accuracy pytest with a quality-floor gate, param-content scoring,
  defect regression tests, adversarial/injection suite, routing telemetry signal.
- Track 3 — DSPy (D0–D6): offline spike, Signature+metric, optimizer compile,
  artifact-bake into existing prompt surface (Mode A), optional runtime module
  (Mode B), artifact versioning, stretch multi-stage/assertions.
- Routing knobs (R1–R3): sampling controls in the card schema+factory,
  confidence/abstention, single-vs-two-step strategy bakeoff.

**OUT** (boundary-owned by the roadmap)
- R4 structural `intent_router` LLM edge → roadmap Initiative B1 (specialists).
- R5 retrieval-augmented routing → roadmap Initiative A1 (tiered grounding RAG).
- R6 model-fitness recommendation matrix (customer deliverable) → roadmap A3.

## Deployment-dependencies enumeration (must-be-up to *complete* a phase)

- **Ollama endpoint** (rlyeh socat relay `172.17.0.1:11434`) — needed for every
  eval/benchmark run and every DSPy compile against local models (P2, P3, P4).
- **Anthropic API key** (`ANTHROPIC_API_KEY`) — needed for the fallback-floor
  model in the eval matrix and DSPi cloud-model compiles (P2, P3).
- **LiteLLM dev endpoint** — DSPy's default LM backend runs over LiteLLM; needed
  for the DSPy compile phases unless the local-Ollama-direct path is used (P3).
  (Note the ADR-007 §3 LiteLLM supply-chain caveat — see Risks.)
- **OpenSearch** (dev cluster / `PYTEST_OPENSEARCH_URL`) — needed to land the
  routing-telemetry signal (T6) and to run the `opensearch`-marked eval tests (P1).
- **Model catalog** (`api/project/ai/config/models/*.yml`) — the ~28 cards are the
  model universe for the spectrum eval; must be loadable (all phases).

## Stability check

Intent is **stable** — scope locked with the user via a Phase-1 decision gate
(scope breadth, standalone-vs-extension, execution mode, slug all confirmed
2026-07-09). Proceed.

## Exit

Outcome **(a) Standalone proposal** selected → SOP continues to Phase 2.
