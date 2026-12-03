# Scope Statement — prop-grounding-0709

**SOP**: research-and-proposal-authoring v1.2, Phase 1
**Date**: 2026-07-09
**Slug (allocated Phase 5)**: `prop-grounding-0709`

## User intent (verbatim)

> "lets review the future cutoff work draft document against the prop-dspy-route
> proposal and lets begin formalizing that draft document into a proper proposal"

Phase-1 scope steers (decision-gate notes):

> "A2 is less important right now."

> "Add the A2 work back in as a milestone (if appropriately sized) then proceed
> with phase 3."

**Interpretation (confirmed with user 2026-07-09):** formalize the **full Initiative
A of the DRAFT post-cutover roadmap** — **A1 (tiered grounding RAG) + A2 (agent
telemetry into Malcolm-native OpenSearch) + A3 (corpus-fitness eval + customer-facing
model-fitness matrix)**. A2 was initially deferred then **added back as a milestone**
on user direction; it is appropriately milestone-sized (coherent, separable
telemetry-infra deliverable, parallel-safe with A1 per roadmap:125) and carries the
lowest intra-proposal priority.

## Four scope questions

1. **What does "done" look like?** (one sentence)
   A **tier-aware grounding retrieval layer** over Seth's `llm-doc` corpus (exposed
   as a LangGraph retrieval tool) whose corpus *shape* was chosen by a
   **corpus-fitness eval**, whose model universe is published as a customer-facing
   **model × quant × hardware fitness matrix**, and whose agent activity +
   corpus-fitness signal is projected to a **Malcolm-native OpenSearch telemetry
   index** feeding operator/introspection dashboards and the A1-corpus closed loop —
   the evals running **on** the `prop-dspy-route-0709` harness, not a rebuilt one.

2. **Rough effort**: ~5–6 weeks (large proposal; three milestones A1/A2/A3). A1 is
   multi-week (Tier 0 nav-index generation, Tier 1 semantic retrieval, Tier 2 lazy
   load, corpus contract with Seth); A2 is ~1–1.5 weeks (index pattern, operator +
   introspection dashboards, corpus-fitness closed loop, retention/PII); A3 adds the
   corpus-fitness eval and the matrix-runner on top of `prop-dspy-route-0709/P1`.

3. **Standalone or extension?** **(a) Standalone proposal.** It is the **second**
   formal SOP proposal spun out of the DRAFT post-cutover roadmap
   (`docs/ai-integration/proposals/2026-06-10-post-cutover-roadmap-exec-summary.md`),
   after `prop-dspy-route-0709`. It **consumes** (does not rebuild) the
   `prop-dspy-route-0709/P1` eval harness for A3, boundary-cites `prop-langgraph-0513`
   for the substrate, and files a supersession patch against roadmap A1/A2/A3 marking
   the whole of Initiative A owned here.

4. **Cross-project blast radius?** **Yes — soft, cross-fork.** A1's ingest layer
   depends on Seth's `llm-doc` branch corpus contract (chunking shape, metadata
   fields, stable IDs) tracked at cisagov/Malcolm#964. This is cross-*fork*
   coordination within Malcolm, not a cross-AIGENTIC-repo `_hub/` change. Flag for
   the corpus-contract sync; no `_hub/` or sibling-project impact.

## Sizing-heuristic verdict

**Large proposal** (>2 weeks, multi-milestone). Full SOP applies.

**Milestone shape:** three milestones — **M-A1** grounding RAG · **M-A2** telemetry ·
**M-A3** fitness eval + matrix. A1 and A2 are **parallel-safe** (roadmap:125); A3
consumes A1's corpus + `prop-dspy-route-0709/P1`; A2's corpus-fitness closed loop
consumes A1 + A3 signals. **Kept as one proposal (not split)** because the corpus is
the spine that runs through all three — A3's corpus-fitness eval exists to choose
A1's corpus shape (roadmap:69) and A2 closes the loop over both (roadmap:54).

## Scope (confirmed 2026-07-09)

**IN**

- **A1 — Tiered grounding RAG layer**
  - Tier 0 navigation index — YAML registry of capability areas → corpus pointers,
    **auto-generated from the markdown corpus with manual override slots**, always
    loaded into the orchestrator system prompt.
  - Tier 1 — semantic retrieval over `dashboards-reference.md` descriptions.
  - Tier 2 — lazy per-dashboard detail by UUID.
  - Tier X — field definitions, query syntax (Arkime/Lucene/DQL/PPL/SQL), external
    data outputs (Strelka, Windows event logs), loaded on the trigger conditions
    in roadmap:41–43.
  - Exposed as a **LangGraph retrieval tool** (no node-topology change beyond
    registering a tool — substrate owned by `prop-langgraph-0513`).
  - The cross-fork **corpus-ingest contract** with Seth's `llm-doc` branch
    (cisagov/Malcolm#964).
- **A2 — Agent telemetry into Malcolm-native OpenSearch**
  - Project every audit-trail entry, tool call, HITL decision, latency, model-id,
    and **corpus-fitness signal** (which tier was hit; was it the right tier?) to a
    `malcolm-ai-telemetry-*`-family index pattern.
  - Dashboards for two audiences: **operators** (what the AI did, where it stalled,
    where they overrode) and **the agent itself** (introspection — "have I seen a
    query like this before?").
  - The **corpus-fitness closed loop** — Tier-miss signals tell A1 when the corpus
    needs improvement (a Tier-1 question that fell through to Tier 2 = thin Tier-1
    description).
  - **Retention & PII** design from day one (agent telemetry on customer-deployed
    Malcolm may incidentally capture sensitive data) — closes the roadmap's unowned
    OQ (roadmap:175).
  - **Owns the telemetry index-naming decision** (OQ-003, hyphen-vs-underscore),
    reconciling the shipped `malcolm_ai_*` indices with roadmap A2's pattern; the
    `prop-dspy-route-0709` T6 routing-telemetry producer must align to it.
- **A3 residual — fitness evaluation + matrix**
  - **Corpus-fitness eval** (N corpus formats × M models — *which corpus shape works
    best for which model?*), which **seeds A1's design** and runs continuously as
    A1's corpus evolves.
  - **Model-fitness matrix** (N models × M quantization tiers × K hardware classes:
    field laptop/NUC, Malcolm-typical mid-server, GPU analyst workstation),
    published as a **customer-facing recommendation matrix** on a cadence.
  - Both **consume `prop-dspy-route-0709/P1`** (versioned corpus store, `param_score`,
    eval store, CI floor gate) and the ~28 model cards — **must not fork the harness
    or the card schema**.

**OUT** (boundary-owned elsewhere)

- **Eval-harness mechanics** (versioned corpus store, assertion-bearing CI floor
  gate, `param_score`, routing-accuracy scoring) → **`prop-dspy-route-0709/P1`**.
  A3 is a *consumer*.
- **DSPy optimizer** (MIPROv2 / GEPA, artifact bake) → **`prop-dspy-route-0709`**.
- **Initiative B** (specialist taxonomy, PCAP→dashboards demo, investigation memory,
  threat-intel) → later proposal(s). B2's demo has a HARD dependency on this
  proposal's A1 + A3.
- **Routing substrate** (`StateGraph`, `safety_*`, `ToolSelection`,
  `render_tool_prompt`, `fallback_chain`) → **`prop-langgraph-0513`**.

## Deployment-dependencies enumeration (must-be-up to *complete* a phase)

- **Seth's `llm-doc` corpus** (cisagov/Malcolm#964) — needed to complete A1 ingest
  and every corpus-fitness eval; cross-fork, requires a stable corpus contract.
- **`prop-dspy-route-0709/P1` harness** — A3 consumes its corpus store + `param_score`
  + eval store + CI floor gate; those interfaces must be landed/stable before A3
  phases complete. **Proposal-level dependency**, not just infra.
- **Ollama endpoint** (rlyeh socat relay `172.17.0.1:11434`) — every corpus-fitness
  and model-fitness eval run across the small-model spectrum.
- **Anthropic API key** (`ANTHROPIC_API_KEY`) — cloud models in the fitness matrix +
  any embedding/reranker fallback.
- **OpenSearch** (dev cluster / `PYTEST_OPENSEARCH_URL`) — Tier 1 semantic retrieval
  backing (kNN/embeddings), the corpus-fitness signal sink, **and A2's
  `malcolm-ai-telemetry-*` index + dashboards**.
- **Model catalog** (`api/project/ai/config/models/*.yml`, ~28 cards) — the model
  universe for the matrix; must be loadable.
- **Representative hardware classes** — a field laptop/NUC, a mid-server, and a
  GPU workstation must be reachable to *complete* (not just plan) the K-hardware
  dimension of the model-fitness matrix.

## Stability check

Intent is **stable**. Scope confirmed with the user 2026-07-09: full Initiative A,
three milestones (A1/A2/A3), A2 re-added as a milestone. The **split question is
resolved** (one proposal, three milestones). One cosmetic item remains open: the
**slug/title** (`prop-grounding-0709` / "Malcolm AI Grounding, Telemetry &
Model-Fitness — Roadmap Initiative A") — does not block Phase 2/3.

## Exit

Outcome **(a) Standalone proposal** selected → SOP continues to Phase 2 (prior-art),
which is **substantially pre-completed** by the roadmap↔`prop-dspy-route-0709`
boundary analysis captured in `01-prior-art-and-boundary.md`. Five Phase 3 research
slices (A2 telemetry design added) identified there.
