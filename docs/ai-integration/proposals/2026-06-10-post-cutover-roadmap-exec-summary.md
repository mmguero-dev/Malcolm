# Post-Cutover Roadmap — Executive Summary

**Status**: DRAFT (for internal review before circulating to management)
**Date**: 2026-06-10
**Author**: rcooley (langchain-poc fork maintainer)
**Audience**: Malcolm program management
**Predecessor**: [`prop-langgraph-0513`](langgraph-migration-05-13-2026.md) (LangGraph migration — M3 nearing acceptance)
**Successor artifacts**: two formal proposals (slugs to be allocated in [`SLUGS.md`](SLUGS.md) when each enters the [research-and-proposal-authoring SOP](../sops/research-and-proposal-authoring/))

---

## Thesis

The LangGraph migration (`prop-langgraph-0513`) gives Malcolm a production-grade agent substrate — idiomatic `StateGraph`, persistent checkpointing, audit middleware, HITL safety gate, MCP tool surface — but it does not yet deliver *customer-visible* AI value beyond parity with the prior hand-rolled loop. The next 12–18 months should turn that substrate into a measurable, navigable, and specialist-capable AI subsystem for Malcolm.

We propose **two paired initiatives**, designed to be funded together but executable partially in parallel:

| | Initiative A | Initiative B |
|---|---|---|
| **Working title** | Malcolm AI Telemetry & Grounding Infrastructure | Specialist Agents & Investigation Workflows |
| **Promise** | *consolidate the M1–M3 investment, prove it works, make it scale* | *now that we have legs, here is the new operator-visible value* |
| **Headline deliverable** | A customer-facing **model-fitness recommendation matrix** (which local model to run on which hardware for Malcolm-shaped workloads), backed by **Malcolm-native telemetry dashboards** | A live **PCAP → relevant-dashboards demo**: the agent ingests a PCAP, analyzes it, and routes the human operator to the Malcolm dashboards most relevant to what it found |

The pairing is the pitch: **A measures, B builds. A enables B's killer demo.**

---

## Initiative A — Malcolm AI Telemetry & Grounding Infrastructure

Three workstreams. Workstream A1 produces the substrate B's demo depends on; A2 produces operator-visible telemetry; A3 produces the recommendation matrix.

### A1 — Tiered grounding RAG layer

> **Status (2026-07-09)**: formalized by `prop-grounding-0709/P1–P2`
> (`grounding-telemetry-fitness-07-09-2026.md`). Phase-3 research found A1 is
> **extension of the existing `rag.py` k-NN/hybrid retrieval + the UUID-keyed
> `config/dashboards/*.yml` catalog**, not a greenfield build.

Ingest the LLM-readable Malcolm reference documentation that Seth is authoring on the [`llm-doc` branch](https://github.com/mmguero-dev/Malcolm/tree/llm-doc) (tracked at [cisagov/Malcolm#964](https://github.com/cisagov/Malcolm/issues/964)) as a **tier-aware retrieval policy**:

| Tier | Source content | Retrieval mode | Used by |
|---|---|---|---|
| 0 — Navigation index | YAML registry of capability areas → corpus pointers; **auto-generated from the markdown corpus with manual override slots** | Always loaded into system prompt | Orchestrator agent |
| 1 — Dashboard reference | `dashboards-reference.md` (concise — title, UUID, viz list, fields-of-interest) | Semantic over descriptions | Specialist agents |
| 2 — Per-dashboard detail | Use cases, anti-examples, all panels, related log types | Lazy by UUID | Specialist agents on demand |
| X — Field definitions | Malcolm custom + ICSNPP + ECS-used-by-Malcolm + Arkime built-ins | Lexical + semantic | Any agent |
| X — Query syntax | Arkime / Lucene / DQL / PPL / SQL | Loaded when a query-authoring tool fires | Tool-call-time |
| X — External data outputs | Strelka scanner output / Windows event log shapes | Loaded when those data appear in context | Specialist agents |

Exposed as a LangGraph retrieval tool the agent already knows how to call. Note: what we earlier described as a separate "agent skill" layer is **subsumed into Tier 0** in this design.

### A2 — Agent telemetry into Malcolm-native OpenSearch

> **Status (2026-07-09)**: formalized by `prop-grounding-0709/P5` (milestone M-A2;
> initially deferred, re-added on user direction). **Index-naming resolved (OQ-003):**
> use `malcolm_ai_telemetry-*` (**underscore**), matching the repo-wide
> `snake_case-suffix` convention (`arkime_sessions3-*`, shipped
> `malcolm_ai_audit/traces/checkpoints`); the hyphenated spelling below is superseded.
> The coupling half of OQ-003 (same-cluster vs isolated) remains open in the proposal.

Every audit-trail entry, tool call, HITL decision, latency measurement, model identifier, and **corpus-fitness signal** (which tier was hit, was it the right tier?) is projected to a `malcolm-ai-telemetry-*` index pattern. Dashboards visualizations built on it serve two audiences:

- **Operators** — visibility into what the AI is doing on their behalf, where it stalls, where they override
- **The agent itself** — introspection ("have I seen a query like this before?")

The corpus-fitness signal is the closed loop that tells us when A1's corpus needs to be improved. If a question that should have hit Tier 1 ended up hitting Tier 2, that's evidence the Tier-1 description is too thin.

### A3 — Eval harness and model-fitness matrix

> **Scope note (2026-07-09)**: the **eval-harness mechanics** implied here — the
> versioned labeled corpus, the assertion-bearing CI-gated routing-accuracy gate,
> param-content scoring, and (new) a **DSPy prompt-optimizer** including the GEPA
> evolutionary track — are now owned by `prop-dspy-route-0709`
> (`docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md`). A3 here
> **retains the customer-facing model-fitness recommendation matrix** (the
> N-models × quant × hardware deliverable) and the corpus-fitness-into-A2 telemetry
> framing. `prop-dspy-route-0709/P1` produces the harness the matrix runs on.
>
> **Update (2026-07-09)**: the deliverables A3 *retains* — the customer-facing
> **model-fitness matrix** and the **corpus-fitness eval** — are now formalized by
> `prop-grounding-0709/P4` and `/P3` respectively, both **consuming** (not rebuilding)
> the `prop-dspy-route-0709/P1` harness.

Two evaluations, both running through Malcolm's existing dev LiteLLM endpoint (and, where relevant, the `any-llm` path the Malcolm production prototype uses — we are committing to **provider-portability across both** for the foreseeable future):

1. **Corpus-fitness eval** — N corpus formats × M models. *Which corpus shape works best for which model?* Seeds the design decisions for A1; runs continuously as A1's corpus evolves. (This formalizes the test-bench rcooley already committed to building during the `llm-doc` chat thread.)
2. **Model-fitness matrix** — N models × M quantization tiers × K hardware classes (representative classes: field-deployable laptop / NUC, Malcolm-typical mid-server, GPU-equipped analyst workstation). Evaluated against a Malcolm-shaped query corpus of O(hundreds) with `dashboards-reference.md` UUIDs as ground truth for routing-correctness scoring. Published as a **customer-facing recommendation matrix** on a cadence (quarterly?).

Both evals pipe telemetry into A2's index pattern.

**A's headline deliverables management can hold:** the recommendation matrix (whitepaper-shaped, suitable for customer release) and the operator-facing Malcolm AI Telemetry dashboard pack.

---

## Initiative B — Specialist Agents & Investigation Workflows

Four workstreams; the first three are core, the fourth is a clearly-marked stretch.

### B1 — Specialist taxonomy

Three specialist agents, each implemented as a LangGraph subgraph with bounded context budget. Specialist scoping maps onto Initiative A's tiers — that is the cleanness payoff of the pairing:

| Specialist | Always-loaded | Searched | Lazy-loaded | Tool-bound corpora |
|---|---|---|---|---|
| **PCAP-deep-dive** | Tier 0 | Tier 1 unrestricted | Tier 2 by UUID | Field defs + Arkime query syntax |
| **Log-correlation** | Tier 0 | Tier 1 unrestricted | Tier 2 by UUID | Lucene / DQL / PPL / SQL + Strelka + Windows event log shapes |
| **Hypothesis-narrowing orchestrator** | Tier 0 only | — | — | None — routes to one of the above |

For pure-OT/ICS deployments, the orchestrator constrains Tier 1 retrieval to the ICS-IoT category already established by Seth's current document. Cheap to deliver; demos well to OT customers.

These specialist names and scopes are placeholders pending input from the Malcolm analysts who will actually use them — we should pressure-test the taxonomy with them before locking.

### B2 — PCAP → relevant-dashboards demo path

The killer demo. First-class capability: take a PCAP (or already-ingested investigation), produce a ranked list of "you should look at these dashboards next" with rationales and direct navigation links (the `dashboards-reference.md` UUIDs already encode the deeplink shape). Surfaced through a Malcolm UI affordance.

**This demo is literally impossible without A1.** Even if management prioritizes B over A, A1 (Tier 0 + Tier 1) and A3 (corpus-fitness eval) must precede the demo or the agent has nothing to retrieve from.

### B3 — Investigation memory + report generation

Leverage the LangGraph checkpointer (already shipped in M2) to expose **cross-session investigation history** — "this looks like the campaign from last week" recognition. Generate Markdown/PDF investigation reports as a closing action that customers can hand to stakeholders.

### B4 — Stretch: threat-intel correlation

MISP and OpenCTI as new MCP servers feeding the specialists. Tagged as stretch because it's a separate integration surface; should be scoped only after B1–B3 land.

**B's headline deliverable management can hold:** the PCAP → navigation demo, running live, against a real PCAP.

---

## Dependencies and sequencing

```
Initiative A                                    Initiative B
─────────────────────────────────                ───────────────────────────────
A1 — Grounding RAG (tiered)        ────┐
                                       ├──►   B1 — Specialist taxonomy
A3 — Eval harness (corpus-fitness  ────┘
       eval portion)                   ────►   B2 — PCAP→navigation demo
                                                  (HARD dependency on A1+A3)

A2 — Telemetry into OpenSearch     ────────►   B3 — Investigation memory
A3 — Model-fitness matrix          (parallel-safe)
                                                B4 — Stretch: threat-intel
                                                  (no A dependency)
```

**Sequencing recommendation:** technically A1 + A3-corpus-eval must land before B2. Other workstreams can run in parallel once A1 is established. If management prefers B-first politically, the practical answer is **"A1 first, then parallel"** — not "A and B alternating."

---

## What we build on (foundations already in place)

| Foundation | Source | Maturity |
|---|---|---|
| Idiomatic LangGraph `StateGraph`, checkpointer, audit middleware, HITL gate, MCP tool surface | `prop-langgraph-0513` M1–M3 | Production at M3 acceptance |
| LLM-readable Malcolm dashboard corpus | Seth's [`llm-doc` branch](https://github.com/mmguero-dev/Malcolm/tree/llm-doc) (tracked: [cisagov/Malcolm#964](https://github.com/cisagov/Malcolm/issues/964)) | First doc (dashboards) drafted; fields + query syntax + external sources planned |
| Multi-provider LLM routing in dev | LiteLLM dev endpoint (OpenAI / Anthropic / Lambda-hosted Llama) and `any-llm` production-prototype path — **portable across both required** | LiteLLM up; pending security-vuln-vintage check |
| Seed eval corpus | M3 14-query benchmark, `tests/benchmark_models.py` | Seed only — needs O(hundreds)-query expansion for A3 |
| Telemetry sink | Malcolm's existing OpenSearch + Dashboards stack | Production — A2 reuses, does not introduce |

---

## Design decisions already baked in

For traceability, these decisions were made during the brainstorm preceding this document and are locked into the design above:

1. **"Agent skills" as a separate tier is subsumed into Tier 0** (the navigation YAML index). One unified navigation surface, not a separate skill registry.
2. **Provider portability across `any-llm` and LiteLLM** is a hard requirement — neither is canonical, both must work.
3. **The Tier 0 YAML index is auto-generated from the markdown corpus, with manual override slots** for richer routing hints where description-alone is insufficient.
4. The exec summary intentionally **does not pitch any workstream as a new-contributor hire**. Headcount strategy is a separate conversation downstream of management's funding decision.

---

## What we ask of management

1. **Joint approval of Initiatives A and B as a paired roadmap** spanning 12–18 months. Approval of A standalone is also viable; B standalone is not (it has a hard A1 dependency).
2. **Allocation to formalize each initiative through the [research-and-proposal-authoring SOP](../sops/research-and-proposal-authoring/)** — slug allocation in `SLUGS.md`, full proposal docs, and downstream planning trees, on the precedent of `prop-langgraph-0513`.
3. **Permission to coordinate cross-fork** with Seth on the corpus contract (chunking shape, metadata fields, stable IDs) via [cisagov/Malcolm#964](https://github.com/cisagov/Malcolm/issues/964) — Initiative A's ingest layer needs a stable interface to Seth's authoring work.
4. **A decision (or deferral-with-owner) on the LiteLLM security-vintage question** raised in the May 2026 `llm-doc` chat thread, since A3's eval harness depends on the routing layer being safe to operate.

---

## Open questions deferred to formal proposal phase

These were flagged during brainstorming and are intentionally left open here so the formal proposals can take them up:

- **Specialist taxonomy validation** with Malcolm analysts (the PCAP-deep-dive / log-correlation / hypothesis-narrowing-orchestrator cut is a starting point, not a finding).
- **Test-corpus authorship model** for A3 (own internally? farm to analysts? mixed?). The defensibility of the recommendation matrix scales with corpus size and quality.
- **Telemetry index coupling** — A2's `malcolm-ai-telemetry-*` indices on the same OpenSearch as the agent queries, or isolated cluster? Closeness aids agent introspection; isolation aids failure-mode separation. **(2026-07-09: naming resolved to `malcolm_ai_telemetry-*` underscore by `prop-grounding-0709/P5`; the same-cluster-vs-isolated half remains open in that proposal.)**
- **Demo cadence beyond the headline deliverables** — what intermediate milestones are demo-able to management quarterly to maintain confidence?
- **Telemetry retention and PII** — agent telemetry on customer-deployed Malcolm instances may incidentally capture sensitive data; design for retention/redaction must be in scope from day one. **(2026-07-09: owned by `prop-grounding-0709/P5.3` — ISM retention + write-time `_redact_params` + query hashing.)**

---

## Next steps if this exec summary lands

1. Circulate this DRAFT internally (Seth, Christian, Darrin, Jason) for review and corpus-side input before management.
2. Sync with Seth on the corpus contract via [cisagov/Malcolm#964](https://github.com/cisagov/Malcolm/issues/964) — the ingest layer needs a stable interface.
3. Sketch the Tier 0 YAML format as a concrete artifact, so Initiative A has something tangible to point at in the management conversation.
4. On management approval (full or partial): allocate slugs in [`SLUGS.md`](SLUGS.md) and enter each initiative into the research-authoring SOP.
