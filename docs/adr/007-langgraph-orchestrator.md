# ADR-007: LangGraph as the AI agent orchestrator (greenfield rewrite with defensive routing)

- **Status**: Accepted
- **Date**: 2026-06-05
- **Deciders**: rcooley (sole maintainer on `langchain-poc`)
- **Consulted**: prior-art summary and four parallel research slices R1–R4
  recorded under
  `docs/ai-integration/proposals/prop-langgraph-0513/research-notes/`;
  audit report at `docs/ai-integration/proposals/prop-langgraph-0513/audit-report.md`.
- **Informed**: downstream implementers of `prop-langgraph-0513` phases P1–P8
  and any operator who relies on the AI integration's current behaviour.
- **Supersedes**: the March-2026 rejection paragraph at
  `docs/ai-integration/malcolm-ai-integration.md:510` (see Decision Outcome
  for the exact framing and scope).

---

## Context and Problem Statement

The Malcolm AI integration on the `langchain-poc` fork currently runs a
hand-rolled ReAct loop (`api/project/ai/agent/loop.py`, ~419 LOC) backed by
`any-llm` for provider portability and `response_format=Pydantic` for
structured output. The choice was documented in March 2026 in
`docs/ai-integration/malcolm-ai-integration.md` under "Key architectural
decisions" (`:510`):

> **LangChain/LangGraph rejected.** Tested live — phi4 doesn't support
> Ollama's native tool-calling API, and llama3.1:8b can't chain multi-step
> reliably. The hand-rolled agent loop uses `any-llm` +
> `response_format=Pydantic` for structured output, which works with all
> models.

That rejection was correct at the time it was written — it reflected
empirical, run-the-model evidence on the exact small Ollama models the fork
targets. Two months of ecosystem evolution have since changed enough of the
inputs that the rejection's conclusion no longer holds end-to-end, but
**enough of its spirit holds** that the right response is a deliberate,
gated override rather than a quiet flip.

The question this ADR decides:

> **Should the SMART/Malcolm `langchain-poc` fork adopt LangGraph as the AI
> agent orchestrator, given the May-2026 ecosystem evolution and given that
> the user has explicitly chosen to override the March-2026 rejection
> without re-benchmarking pre-migration?**

A related operational driver: `api/project/ai/mcp/run_servers.py:73`
already contains a forward-referencing citation to `docs/adr/007` — that
line of code has been waiting for this ADR to exist. The decision in this
document fills that dangling reference.

## Decision Drivers

In rough priority order:

1. **Explainability and audit.** Operators need to be able to answer "which
   tools did the AI invoke last Tuesday and on whose behalf?" The current
   `audit.py` write path is wired but never invoked from `tools.py:266`
   (audit §2.8). LangGraph's state-reducer pattern makes audit a structural
   property of the graph (every tool wrapped by an `AuditedTool` factory)
   rather than something the developer must remember.
2. **MCP integration maturity.** The fork's external surface is MCP — Claude
   Desktop, Cursor, and future community clients consume the
   `@mcp.tool()`-decorated functions. The agent loop needs to consume those
   same tools internally. `langchain-mcp-adapters`' `MultiServerMCPClient`
   over streamable-HTTP is now the path of least friction; the alternative
   (continuing with hand-rolled per-tool wrappers) means re-implementing
   pagination, audit hooks, and HITL gating from scratch.
3. **Small-model tool-calling reliability.** The fork's airgapped deployment
   profile means small Ollama models (3B–8B) are first-class. Reliability
   on those models is the dominant risk and has historically been the
   reason LangGraph was rejected. The decision must include a concrete
   mitigation, not just a hope that the situation has improved.
4. **Supply-chain risk.** Adopting LangChain/LangGraph adds a substantial
   transitive dependency graph and brings the project into proximity with
   ecosystems that have had recent supply-chain incidents (e.g., the
   LiteLLM compromise). This must be acknowledged and accepted, not waved
   away.
5. **Migration effort and reversibility.** A greenfield rewrite is more
   work than incremental adoption, but it produces a single legible
   topology rather than a hybrid loop-plus-graph. Reversibility is
   provided by the rejection being recoverable from git history if the
   acceptance gate fails (see Validation).
6. **Audit-finding coverage.** The migration opportunistically closes three
   audit-identified gaps the hand-rolled loop has not addressed: missing
   audit-logging coverage (audit §2.8), missing HITL for destructive
   Arkime tools (audit §2.4), and the missing Investigation IR substrate
   (audit §2.5). LangGraph primitives — tool wrappers, `interrupt_before`,
   custom `BaseCheckpointSaver` — map onto those gaps without bespoke
   scaffolding.

## Considered Options

### Option A — Keep the hand-rolled ReAct loop

Stay with `agent/loop.py` and `any-llm`; close the audit gaps by surgical
patches (wire `audit.py` into `tools.py`, add an interrupt mechanism to the
loop, add an Investigation IR store separately).

- **Pros**: Zero supply-chain risk added. No re-benchmarking required.
  Empirically validated on the fork's small-model targets in March 2026.
- **Cons**: Each audit-gap fix is bespoke and lives in a non-idiomatic
  place. Persistence, HITL, audit, and Investigation IR each require
  custom code where LangGraph provides the primitive directly. The fork
  diverges further from the LangChain ecosystem with every fix.

### Option B — Adopt LangGraph greenfield with defensive routing **(chosen)**

Greenfield rewrite onto a `StateGraph` with a Pydantic state schema,
first-party LangChain providers as the primary LLM transport, `any-llm`
retained as an airgap-fallback secondary path, MCP tools surfaced through
`MultiServerMCPClient` over a new streamable-HTTP transport on
`malcolm_server.py`, and a runtime fallback chain ("R-override defensive
routing") that catches small-Ollama-model tool-call failures and routes to
a stronger fallback model.

- **Pros**: Audit, HITL, and Investigation IR fall out of LangGraph
  primitives instead of being bespoke. Single legible topology. Future
  improvements (richer checkpointing, additional providers, tracing) land
  on a well-trodden path.
- **Cons**: Large transitive dependency surface. Re-validation deferred to
  post-migration acceptance gate. Small-Ollama-model risk persists and
  must be mitigated at runtime.

### Option C — Adopt the LangChain Agents executor only (no LangGraph)

Use `langchain.agents.AgentExecutor` (or a `create_react_agent`-style
helper) with `with_structured_output()` for tool binding, but skip the
`StateGraph` substrate. Keep the existing investigation export and
persistence as bespoke code.

- **Pros**: Smaller change than full LangGraph. Brings in the structured-
  output and provider parity benefits without the graph topology.
- **Cons**: No native checkpointer story → Investigation IR substrate
  still needs bespoke storage. No `interrupt_before` → HITL is still
  hand-rolled. The R3 synthesis (research-notes/02) explicitly
  recommends a custom `StateGraph` over `create_react_agent`. Picking
  this option preserves the worst of both worlds: new dependency
  surface without the architectural primitives that justify it.

## Decision Outcome

**Chosen option: B — Adopt LangGraph greenfield with defensive routing.**

Rationale: Option A's bespoke-fix cost compounds with every audit gap;
Option C imports the dependency cost without the primitives that justify
it. Option B is the only choice that turns audit, HITL, and Investigation
IR from features-to-be-built into properties-of-the-substrate, and it is
the only choice that closes the dangling `docs/adr/007` citation with a
coherent architecture rather than a stopgap.

**This ADR explicitly supersedes the
`docs/ai-integration/malcolm-ai-integration.md:510` rejection on this
fork's terms.** The supersession is scoped to the `langchain-poc` fork's
implementation choice; the March-2026 evidence that produced the rejection
is preserved verbatim above (Context section) and is acknowledged as
correct on its date — what changed is the ecosystem inputs and the
mitigation available, not the truthfulness of the original observation.

The supersession is **deliberate and time-bounded**. It is gated on the
P7.1 audit re-bench at cutover (see Validation). If the post-migration
14-query benchmark regresses below the recorded `llama-3_2-3b` baseline on
the new default model, this supersession is rolled back, ADR-007 is moved
to status **Deprecated** (with a successor ADR recording the rollback),
and the `:510` rejection is restored to current-state.

## Positive Consequences

1. **Audit becomes structural.** The `AuditedTool` factory (proposal P3.5)
   wraps every direct or MCP-sourced tool; the `audit_trail` reducer on
   `AgentState` accumulates entries on every node return. The audit §2.8
   finding ("Audit every MCP tool call — not wired") closes by
   construction — there is no code path that registers a tool without
   passing through the factory.
2. **HITL for destructive tools becomes structural.** `interrupt_before=
   ["tool_executor"]` (proposal P4.2) pauses the graph before any
   destructive call; the new Flask `/mapi/ai/v1/confirm` endpoint and
   `Command(resume=...)` semantics turn approval into a first-class
   protocol.
3. **Investigation IR substrate ships in v1.** The `state.investigation`
   accumulator plus `OpenSearchSaver` checkpointing (proposal P2.2)
   together form the substrate the March-2026 plan called for, mapping
   investigations to per-`thread_id` checkpoints and turning the markdown
   export into a projection rather than the canonical store.
4. **Tracing parity with the rest of the platform.** OpenTelemetry export
   into the in-cluster OpenSearch (proposal P2.4) aligns with the
   `rafe-notes.md` "OTel via OpenSearch so we don't require Langfuse as
   external dependency" direction; Langfuse remains available as an
   optional `LANGFUSE_*` env wiring for BYOAPI deployments.
5. **The dangling `docs/adr/007` citation in
   `api/project/ai/mcp/run_servers.py:73` is resolved.**
6. **Future MCP-side improvements compound.** The added streamable-HTTP
   transport on `malcolm_server.py` is reusable by future in-cluster
   consumers (not just LangGraph), and the `MultiServerMCPClient` wiring
   benefits from upstream improvements in `langchain-mcp-adapters`
   without re-architecting the fork.

## Negative Consequences

1. **The override is deliberate and time-bounded — not a quiet reversal.**
   This ADR commits the fork to LangGraph on the understanding that the
   post-migration 14-query benchmark (P7.1) is the acceptance gate. Until
   that gate is cleared, the supersession of `:510` is provisional in
   spirit even though its status is "Accepted" — the rollback path is
   real and documented (see Validation).
2. **Small-Ollama-model risk persists.** R1's research and `ChatOllama`'s
   open issues (Issue #29410 nested-Pydantic, Issue #36349 silent tool-
   call failure) show the underlying small-model reliability story is
   not resolved by the LangChain wrappers. The R-override defensive
   routing (below) is the mitigation; it does not make the underlying
   risk go away.
3. **Supply-chain risk now applies to the LangChain ecosystem.** Adopting
   `langgraph`, `langchain-core`, `langchain-anthropic`, `langchain-
   ollama`, and `langchain-mcp-adapters` brings the fork's transitive
   dependency graph into proximity with the same incident class that
   has recently hit other LLM-ecosystem packages (LiteLLM-style
   supply-chain compromises). Pinning, dependency review at MR time,
   and `pip-audit` integration are mandatory hygiene; they do not
   eliminate the class.
4. **Calibration signal — `langchain-mcp-adapters` 0.2.x is a moving
   target.** During M1-I1-01 execution the planned `>=0.2.2,<0.3` pin
   was downgraded to `>=0.2.0,<0.2.2` because the 0.2.2 release added
   a hard `langchain-core>=1.0.0` requirement that conflicts with the
   fork's `langchain-core>=0.3,<0.4` pin. This is **not a regression**
   in the ecosystem — it is a fresh-data calibration point that the
   ecosystem is still actively versioning past the seams the proposal
   was written against. Future minor-version moves will need the same
   resolver-led discipline.
5. **Reversal cost is real.** Deleting the hand-rolled loop (proposal
   P6.3) is part of the migration; should the P7.1 gate fail, restoring
   it requires reverting the relevant commits or re-authoring against
   the new state schema. The cost is bounded by the same diff that
   lands the migration, but it is not free.
6. **Documentation surface grows.** ADR-007, the supersession patches
   listed in `supersession-patches.md`, and the operator-facing docs
   from P8 are an ongoing maintenance burden — but one that produces
   the traceability operators have been asking for.

## Partial-invalidation evidence (May 2026)

The March-2026 rejection was supported by three live-tested observations:
phi4 didn't tool-call on Ollama, `llama3.1:8b` chained unreliably, and
`response_format=Pydantic` worked across the model catalog. The May-2026
evidence below partially invalidates the first two and confirms the
ecosystem now offers what the third gave us, plus more. Citations point
to the supporting research notes and proposal sections.

1. **Ollama added native tool-calling for Gemma 4 (April 2026).** Ollama's
   tool-call API now covers Gemma 4 and Phi-4-mini natively, closing one
   of the two specific gaps the March-2026 rejection cited. Source:
   `docs/ai-integration/proposals/prop-langgraph-0513/research-notes/02-synthesis-and-boundary.md`
   "Plain-language synthesis" paragraph; underlying R1 slice.
2. **`langchain-mcp-adapters` 0.2.x is production-usable with
   `MultiServerMCPClient` over streamable-HTTP.** The adapter library
   reached a point where the originally-planned `MultiServerMCPClient`
   integration is feasible without bespoke transport glue. Source:
   `docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
   §"MCP coexistence (HTTP + stdio)" (P3.2 / P3.3) and the matching
   recommendation row in research-notes/02.
3. **`with_structured_output()` parity in `langchain-anthropic` and
   `langchain-ollama` matches the shape the fork's `any-llm` already
   provides.** First-party LangChain providers expose
   `with_structured_output(PydanticModel)` with the same Pydantic-driven
   contract the fork already uses; the migration does not have to
   re-tool prompt shaping or output parsing. Source: research-notes/02
   §"Recommendation table" row "Structured output"; proposal §"Provider
   layer (HYBRID)".
4. **Fresh-data calibration: `langchain-mcp-adapters` 0.2.2 ↔
   `langchain-core>=1.0` conflict surfaced during M1-I1-01.** During
   execution of the dependency-add issue on 2026-06-05 (commit
   `44ad7f92` on `prop-langgraph-0513/M1-I1-01`), the planned
   `langchain-mcp-adapters>=0.2.2,<0.3` pin had to be loosened to
   `>=0.2.0,<0.2.2` because 0.2.2 requires `langchain-core>=1.0.0` —
   incompatible with the fork's `langchain-core>=0.3,<0.4` pin. This is
   a calibration data point on ecosystem maturity (the relevant
   packages are still moving versions actively past the seams the
   proposal was written against), **not a regression** in the
   May-2026 evidence above. Source:
   `planning/prop-langgraph-0513-langgraph-migration/M1-graph-substrate/iteration-1-foundation-and-state.md`
   M1-I1-01 execution outcome.

The three primary data points are the evidence base for "partially but
not decisively invalidated"; the fourth is fresh ground-truth from
inside this iteration that confirms the calibration cost is non-zero.

## Defensive-routing mitigation: the R-override fallback chain

The R-override mitigation, named explicitly so future readers can grep
for it, is a **two-layer runtime fallback chain** that catches
small-model tool-call failures before they propagate into analyst-
visible errors. Layer one is a per-node retry chain; layer two is the
P7.1 acceptance benchmark (see Validation).

### Layer 1 — per-node fallback chain

The graph's `tool_selector` node is the responsible code path. It will
live at `api/project/ai/agent/graph.py` (the `compile_graph()` factory
introduced in proposal P2.3) with the failure-handling logic itself in
the safety/routing module at `api/project/ai/agent/safety.py`
(proposal P4.1 / P4.3). On each invocation, `tool_selector`:

1. Calls the primary `BaseChatModel` (selected via the model card's
   `langchain_provider` field) with `with_structured_output(ToolSelection)`.
2. Detects failure on any of:
   - Empty `tool_calls` field on the returned message.
   - Malformed JSON in the structured-output payload (validation error
     against the `ToolSelection` Pydantic schema).
   - Empty `structured_response` per LangChain Issue #36349.
   - An exception thrown out of `with_structured_output()`.
3. On failure: appends a record to `state.routing_attempts` (the
   dedicated field on `AgentState` — proposal §"State schema" line for
   `routing_attempts: list[str]`), walks the model card's
   `fallback_chain: [<model-id>, ...]` field, and retries against the
   next entry in the chain. The reference chain is
   `ollama-llama-3_1-8b` → `anthropic-claude-haiku`.
4. If the chain exhausts without a parseable `ToolSelection`, emits a
   `core:fallback_exhausted` final answer carrying the failure trail so
   the analyst sees structured information, not a vague "no result".

The fallback-chain field is added to the model card schema as part of
proposal P4.3; cards without an explicit chain default to no fallback
(primary-only). The cards that ship with a chain at v1 are at minimum
the default-model card (`ollama-llama-3_1-8b`) chaining to
`anthropic-claude-haiku`.

### Layer 2 — acceptance gate

Layer 1 handles runtime survivability; Layer 2 handles whether the
override decision was correct in aggregate. See Validation.

Naming the responsible code path is a non-negotiable part of this
mitigation — without it, the "deliberate, time-bounded override"
framing reads as hand-wave. The code path is, in summary:

- `api/project/ai/agent/graph.py` — node wiring (`tool_selector`'s
  position in the graph; proposal P2.3).
- `api/project/ai/agent/safety.py` — fallback-chain implementation;
  proposal P4.3.
- `api/project/ai/agent/state.py` — `AgentState.routing_attempts`
  field that records the trail; proposal §"State schema".
- Model-card schema (proposal P4.3) — `fallback_chain` field on
  `ModelDef` (`config/models/catalog.py`).

## Validation

The decision recorded in this ADR is validated by the **P7.1 audit
re-bench gate** described in
`docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`
§"prop-langgraph-0513/P7.1 Re-run the 14-query benchmark":

- `api/project/ai/tests/benchmark_models.py` is re-run against the
  migrated stack at cutover.
- **Acceptance threshold**: the new default model
  (`ollama-llama-3_1-8b`) must achieve routing accuracy ≥ the current
  default's (`llama-3_2-3b`) recorded accuracy in `results.jsonl` on
  the same 14-query set.
- The fallback model (`anthropic-claude-haiku`) must achieve ≥ 95%
  routing accuracy as the floor of the fallback chain.

**If the gate fails**, this ADR is reverted. The rollback procedure is:

1. Move ADR-007 to status `Deprecated` and author a successor ADR
   recording the regression and the rollback decision.
2. Restore the `malcolm-ai-integration.md:510` rejection to
   current-state (the supersession patch from `supersession-patches.md`
   is itself reverted).
3. Re-evaluate the default-model choice; the proposal text already
   identifies Gemma 4 (once Ollama support stabilises) as the next
   candidate.

Until the gate is cleared, the supersession is provisional in spirit
even though its formal status is "Accepted" — the rollback path is the
mechanism that makes "deliberate and time-bounded" meaningful.

This ADR is **binding on M1–M3 of the planning tree** because every
subsequent iteration assumes the LangGraph substrate exists (state
schema, reducers, OpenSearchSaver, graph topology, safety/routing).
The binding is conditional on the P7.1 gate; should the gate fail,
M1–M3's deliverables are subject to the rollback above.

## References

- **Proposal**:
  [`docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`](../ai-integration/proposals/langgraph-migration-05-13-2026.md)
  (full proposal — Background, Architecture, P1–P8 phase plans, Risks).
- **Research notes**:
  - [`docs/ai-integration/proposals/prop-langgraph-0513/research-notes/00-scope-statement.md`](../ai-integration/proposals/prop-langgraph-0513/research-notes/00-scope-statement.md)
  - [`docs/ai-integration/proposals/prop-langgraph-0513/research-notes/01-prior-art-summary.md`](../ai-integration/proposals/prop-langgraph-0513/research-notes/01-prior-art-summary.md)
  - [`docs/ai-integration/proposals/prop-langgraph-0513/research-notes/02-synthesis-and-boundary.md`](../ai-integration/proposals/prop-langgraph-0513/research-notes/02-synthesis-and-boundary.md)
    — the partial-invalidation evidence is recorded here.
- **Audit report**:
  [`docs/ai-integration/proposals/prop-langgraph-0513/audit-report.md`](../ai-integration/proposals/prop-langgraph-0513/audit-report.md).
- **Superseded rejection (verbatim quoted in Context)**:
  [`docs/ai-integration/malcolm-ai-integration.md:510`](../ai-integration/malcolm-ai-integration.md).
- **Dangling citation this ADR resolves**:
  [`api/project/ai/mcp/run_servers.py:73`](../../api/project/ai/mcp/run_servers.py)
  — the comment "Service MCPs (Arkime, OpenSearch, NetBox) are external —
  see docs/adr/007" referenced this ADR before it existed.
- **Iteration spec**:
  [`planning/prop-langgraph-0513-langgraph-migration/M1-graph-substrate/iteration-1-foundation-and-state.md`](../../planning/prop-langgraph-0513-langgraph-migration/M1-graph-substrate/iteration-1-foundation-and-state.md)
  M1-I1-02; M1-I1-01 execution outcome (the
  `langchain-mcp-adapters` pin calibration data point).
- **MADR format spec**: <https://adr.github.io/madr/>.
- **External issue trackers referenced in the proposal**:
  [LangChain Issue #29410](https://github.com/langchain-ai/langchain/issues/29410),
  [LangChain Issue #36349](https://github.com/langchain-ai/langchain/issues/36349),
  [Ollama Issue #13519](https://github.com/ollama/ollama/issues/13519).
