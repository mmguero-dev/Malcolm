---
marp: true
theme: default
paginate: true
---

# The Malcolm AI Initiative

**A LangGraph agent for network-forensics analysts**

Branch `langchain-poc` @ `b49ef308` · 2026-07-20

Suite: **1582 passed / 18 skipped / 1 xfailed** · Live stack: **28 containers**

<!--
Written for an engineer inheriting this work who did not build it. Every
factual claim is cited to file:line and was verified against SOURCE, not docs.
Several docs in this tree are known stale; where a doc and the code disagree,
the code wins and the slide says so.

Conventions:
  Source:        file:line, so you can navigate rather than trust
  UNVERIFIED     not confirmed against code today
  LIMITATION     known-broken or known-stubbed

There are several LIMITATION slides. They are here deliberately — this project
has a documented history of claims outrunning reality, and the correction is to
over-disclose.
-->

---

## The problem, and the two consumers

Malcolm is a network-traffic-analysis suite: Arkime (session/PCAP), OpenSearch
+ Dashboards (logs), NetBox (assets), Strelka (files). Four query languages,
four UIs. An analyst asking *"what talked to 10.0.0.1 over DNS last Tuesday?"*
must know it's an Arkime question, hand-write `ip.dst == 10.0.0.1 && protocols
== dns`, know the ECS ↔ Arkime field mapping to pivot into Dashboards, and find
the right dashboard among ~85.

**Two consumers share one tool surface:**

1. **The analyst widget** — a chat panel nginx-injected into every Malcolm UI
   page, backed by Flask `/ask`, `/workflow`, `/execute`, `/confirm`.
2. **MCP** — external agents (Claude, Cursor, SOC tooling) query Malcolm
   programmatically.

*"Malcolm is a useful dumb tool that exposes its data — it doesn't try to be
the AI."* The same MCP tools external agents consume are consumed **internally**
by the LangGraph agent.

`Source: routes.py:237,617,889,1231 · AI_BRANCH_OVERVIEW.md:11-13`

---

## ADR-007: overriding a documented rejection

In **March 2026** the project tested LangChain/LangGraph live and rejected it:

> **LangChain/LangGraph rejected.** Tested live — phi4 doesn't support Ollama's
> native tool-calling API, and llama3.1:8b can't chain multi-step reliably.

That was **empirical and correct on its date**. ADR-007 (accepted 2026-06-05,
now *Implemented*) explicitly supersedes it and preserves the original verbatim.
This is a **deliberate, time-bounded override with a documented rollback path**.

Three cited pieces of May-2026 evidence changed the inputs: Ollama added native
tool-calling for Gemma 4 / Phi-4-mini; `langchain-mcp-adapters` 0.2.x became
usable over streamable-HTTP; `with_structured_output()` reached parity with the
`any-llm` + `response_format=Pydantic` shape already in use.

The decisive argument was architectural: **audit, HITL, and the Investigation IR
stop being features-to-build and become properties-of-the-substrate.** Tool
wrappers, `interrupt_before`, and `BaseCheckpointSaver` map onto three open
audit findings (§2.8 audit coverage, §2.4 HITL, §2.5 Investigation IR).

`Source: docs/adr/007-langgraph-orchestrator.md:14-16,29-38,145-190,255-296 · original at malcolm-ai-integration.md:510`

---

## ADR-007: the costs, stated up front

The ADR's *Negative Consequences* are worth reading before you extend this:

- **Small-model risk persists.** LangChain wrappers do not fix `ChatOllama`
  Issue #29410 (nested Pydantic) or #36349 (silent tool-call failure). The
  mitigation is runtime fallback, not a fix.
- **Supply-chain surface grew** into the LangChain ecosystem.
- **Pin churn is real.** The planned `langchain-core>=0.3,<0.4` pin proved
  *unsatisfiable* against any `langchain-mcp-adapters` window; the resolution
  was bumping the entire ecosystem to 1.x.
- **Reversal cost is real.** The hand-rolled loop was deleted as part of the
  migration (M3-I1-06), along with `SafetyGate`, `agent/models.py:AgentState`,
  and the `ToolRegistry` shim.

`Source: docs/adr/007-langgraph-orchestrator.md:214-249,395-420,486-492`

---

## The graph: 10 nodes, 3 conditional edges

```
START → router ─┬─(workflow_ctx set)→ workflow_step_planner ─┐
                └─(else)─────────────────────────────────────┴→ safety_gate
        ┌───────────────────┬───────────────────┬───────────────────┘
        ▼                   ▼                   ▼
  safety_single      safety_two_step      safety_disabled
        └───────────────────┴───────────────────┘
                            ▼            tool_selector
                  ⏸  interrupt_before=["tool_executor"]
                            ▼            tool_executor  (async)
                            ▼            result_postprocessor
                    workflow_advance ─┬─(more steps)→ workflow_step_planner
                                      └─(else)──────→ END
```

| From | Predicate | Targets |
|---|---|---|
| `router` | `workflow_ctx is not None` | `workflow_step_planner` \| `safety_gate` |
| `safety_gate` | `state.safety_mode` | `safety_single` \| `safety_two_step` \| `safety_disabled` |
| `workflow_advance` | `step_idx < len(steps)` | `workflow_step_planner` \| `END` |

All three safety branches converge back at `tool_selector` — the branching is
about *how the tool gets chosen*, not where control flows afterwards.

`Source: agent/graph.py:699-737,742-842`

---

## 🩹 Three nodes are still stubs

`_stub_audit()` builds an `AuditEntry` with `tool_name = f"{node}.stub"`.
Three nodes still call it:

- **`router`** — genuine no-op by design; real routing is in the conditional edge.
- **`safety_gate`** — deliberate pass-through; real work is in the three
  downstream branches. The stub row is retained only so the M1 topology tests
  still pass.
- **`result_postprocessor`** — **genuinely unimplemented.** It was meant to
  flatten `opensearch:search` / `arkime:list_sessions` hits and derive
  navigation URLs.

Convention: losing the `.stub` suffix signals a real body. `tool_selector` was
renamed off it when it got one. This matters for telemetry — see the nulls slide.

`Source: graph.py:90-103,110,129-133,608-612,223 · exclusion list at mcp/malcolm_server.py:695`

---

## `AgentState` and the two reducers

```python
messages:             Annotated[list[BaseMessage], add_messages]
workflow_ctx:         WorkflowContext | None
pending_confirmation: PendingConfirmation | None
safety_mode:          Literal["single", "two_step", "disabled"] = "single"
audit_trail:          Annotated[list[AuditEntry], _audit_reducer]
investigation:        Annotated[InvestigationDelta, _investigation_reducer]
routing_attempts:     list[RoutingAttempt]
paged_handle:         dict[str, Any] | None
```

`_audit_reducer` is pure list-concat — never dedups, never drops (`AuditEntry`
is `frozen=True`, so append-only is mechanical). `_investigation_reducer`
deep-merges: findings append, `tools_used` order-preserving dedup, artifacts
per-key dedup, summary last-write-wins-unless-empty, metadata recursive merge.

**Why it matters:** state **monotonically accumulates across checkpoint
replays**. That is what turns LangGraph state into the Investigation IR
substrate — and demotes the markdown investigation export from *canonical
store* to *projection*, fired once on the terminal `workflow_advance` pass.

Note `safety_mode` is a Pydantic `Literal`, **not** an enum, and two env vars
sit at two layers: `AI_SAFETY_MODE` (config) and `AI_DEFAULT_SAFETY_MODE` (Flask).

`Source: state.py:205-309 · graph.py:615-694 · config/ai.yml:7 · routes.py:305,664`

---

## Checkpointing: `OpenSearchSaver`

A custom `BaseCheckpointSaver` over `malcolm_ai_checkpoints-*`, one thread per
`thread_id`. Two write-path failure modes that the `MemorySaver`-backed unit
suite structurally **could not** catch, found only by driving live OpenSearch
through the `/confirm` HITL flow:

1. **`put_writes` on a missing parent doc.** The interrupt/resume flow
   legitimately writes channel deltas before the next full snapshot lands →
   `404 document_missing_exception`. Fixed with `scripted_upsert`.
2. **`put` seq_no race** against the concurrent `put_writes` → `409`. Fixed
   with bounded retry (`_MAX_PUT_RETRIES = 5`).

A recurring theme: **the interesting defects live in seams the tests inject
around.** This will come up three more times in this deck.

`Source: agent/checkpoint/opensearch_saver.py · docs/adr/007:526-556`

---

## Safety: three modes, and manifest-driven destructiveness

| Mode | Implementation | Behaviour |
|---|---|---|
| `single` (default) | `safety.py:613` | One LLM call, safety suffix appended |
| `two_step` | `safety.py:745` | Router picks the tool, second call fills params |
| `disabled` | `safety.py:1077` | Bypass, no LLM call |

`safety_disabled` deliberately does **not** stash a `ToolSelection`, so
`_tool_selector` has a no-stash fallback that warns and emits `tool="unknown"`.
🩹 The disabled-mode LLM call is a documented TODO, not shipped.

**Destructiveness is data, not code.** `config/tools/manifest.yml` is the single
source of truth; the predicate is an identity check, so truthy-but-not-`True`
does not flag:

```python
if isinstance(defn, dict) and defn.get("destructive") is True:
```

**Exactly two commands are flagged:** `arkime:export` → `arkime:export_pcap`,
and `arkime:hunt_create` ("High-cost operation"). For an unknown future
destructive tool, `detect_destructive()` returns `estimate_unavailable` rather
than fabricating a cost.

`Source: safety.py:613,745,1077 · destructive.py:69-108,102,181-215 · manifest.yml:53,64`

---

## HITL: the pause is static, and it works

```python
graph.compile(checkpointer=checkpointer, interrupt_before=["tool_executor"])
```

The interrupt is **unconditional** — the graph pauses before `tool_executor` on
*every* run. `/ask` deliberately abandons the thread there; `/confirm` resumes
it, carrying both a decision and a state write:

```python
graph.ainvoke(Command(resume=approve,
                      update={"audit_trail": [audit_entry],
                              "pending_confirmation": None}), config=config)
```

Clearing `pending_confirmation` is load-bearing: re-stamping it made the
documented `409 already_resolved` double-confirm path **unreachable**.

**Verified live, 2026-07-20:**

```
POST /ask "export the pcap for traffic from 10.0.0.1"
  → intent arkime:export → paused_at: destructive_confirmation_required
POST /confirm approve
  → arkime:export_pcap {'expression': 'ip.src == 10.0.0.1'}
  → {"outcome":"success","node_name":"tool_executor","duration_ms":10}
```

That one trace proves: safety produced a UI name, the manifest translated it,
the destructive gate fired on the *UI* name, the interrupt paused, the
checkpoint round-tripped through OpenSearch, and an **async** tool dispatched
through the composed wrappers. **Before today this chain could not complete.**

`Source: graph.py:839-842 · routes.py:1351-1371 · docs/adr/007:558-573`

---

## The tool layer: one composition rule

```python
audit_wrap(paginate(tool))
```

Enforced in `_assemble()`. Audit is **outside** pagination so the audit entry
records what the LLM actually saw — post-pagination payload, including the
`next_page_cursor`.

`build_all_tools()` / `abuild_all_tools()` are the **only** sanctioned
registration path. The graph must not call `build_direct_tools()` or
`build_mcp_tools()` directly — that bypasses audit and breaks audit §2.8.

This is structurally enforced: every wrapped tool carries `_audit_wrapped =
True`, and a test asserts every graph-bound tool has it. `audit_wrap` is
idempotent, so double-wrapping is a no-op.

**The general principle: make the invariant structural, not remembered.**

`Source: agent/tools_registry.py:123-141,147,177 · middleware/audit.py:20-32`

---

## The 34 tools, exactly

| Source | Count | Where |
|---|---|---|
| Direct `@tool` — **all `async def`** | **19** | `agent/tools.py:286-712` |
| `core:next_page` (sync) | **1** | `middleware/pagination.py:349` |
| MCP — `malcolm` server, port 8085 | **9** | `mcp/malcolm_server.py` |
| MCP — `malcolm-api` server, port 8088 | **5** | `mcp/malcolm_api_server.py` |
| **Total via `abuild_all_tools()`** | **34** | |

```
opensearch:search          arkime:list_sessions       netbox:lookup_device
opensearch:aggregate       arkime:build_query         netbox:list_prefixes
opensearch:list_fields     arkime:get_session_detail  netbox:get_interfaces
opensearch:list_anomaly_detectors   arkime:export_pcap
opensearch:get_anomaly_results      arkime:hunt_create   grounding:search_dashboards
malcolm_api:list_fields             arkime:hunt_status   grounding:get_dashboard_detail
malcolm_api:aggregate                                    telemetry:query_history
```

The 20th native tool is easy to miscount — `core:next_page` lives in the
pagination middleware, not `tools.py`. All 19 direct tools being `async def`
means their `.func` is `None` and `.coroutine` is the only callable. **Remember
this — it is the whole of the M4 defect.**

**Graceful degradation:** if MCP is unreachable, `_safe_build_mcp_tools`
swallows the exception and returns `[]`; the graph still compiles at 20 tools.
A *soft* failure — and exactly how the M4 defect hid.

`Source: tools_registry.py:86-120 · _DIRECT_TOOLS at tools.py:732`

---

## Pagination and audit middleware

**Pagination** — `_PAGE_SIZE = 50`. Neither LangGraph nor
`langchain-mcp-adapters` provides auto-pagination; this reproduces the legacy
loop's truncation contract in LangGraph-native form. It detects "paginate me"
shapes (a dict with a `rows`/`documents`/`sessions` list > 50, or a bare list >
50), stashes the full set on `state.paged_handle` under a traceable cursor
(`{tool_slug}_{thread_prefix}_{uuid}`), and returns page one plus a
`next_page_cursor`. Tool authors never know pagination exists — `name`,
`description`, and `args_schema` are preserved exactly.

**Audit** — every invocation appends one `AuditEntry`. `result_summary` is a
compact JSON object (`{outcome, node_name, size, duration_ms, ...}`), with
`node_name` read from `config['metadata']['langgraph_node']` — the graph's own
view of where the call happened.

🩹 **Redaction is shallow, and this is disclosed rather than papered over.**
`_redact_params` uses a key-substring blocklist (`api_key`, `token`, `password`,
`secret`, `credential`, `authorization`) at the **top level only**. A secret
nested one level down — `{"filter": {"api_key": "..."}}` — reaches the index
verbatim. Pinned as a strict `xfail` test, not hidden.

`Source: pagination.py:1-52,111,199-216 · audit.py:34-51,442-458,526-538 · telemetry_drain.py:339-349`

---

## Two tool vocabularies — and the bridge

This is the single most confusing thing in the codebase.

**The LLM can only ever emit UI-level names.** Its vocabulary comes from the
`tool:`/`tools:` keys in `config/commands/*.yml` via
`CommandCatalog.verb_constraints()` — 8 names total:

`arkime:open` · `arkime:export` · `arkime:hunt_create` · `netbox:search` ·
`opensearch_dashboards:open` · `opensearch_dashboards:filter` ·
`strelka:open` · `unknown`

**The registry is keyed by `@tool` names:** `arkime:export_pcap`,
`arkime:list_sessions`, `netbox:lookup_device`, `opensearch:search`, …

**The bridge is `service_tool:` in `config/tools/manifest.yml`**, applied by
`ToolManifest.resolve()`, optionally running a named param `translator`.

**Ordering is load-bearing.** Translation happens *after* `enforce_allowlist`
and *after* `detect_destructive`, deliberately:

> `manifest.yml` keys `destructive: true` by **UI** name, so translating
> earlier would silently defeat the HITL gate.

Unmapped names pass through unchanged. A manifest error never fails dispatch —
it logs and forwards the untranslated name. **If you move this call, re-read the
destructive test suite first.**

`Source: config/commands/*.yml · safety.py:514-517 · config/tools/catalog.py:69-91 · graph.py:276-318,489-501`

---

## MCP integration, and the sync/async seam

Two in-tree servers, both shipping **two transports**: streamable-HTTP (for the
same-stack LangGraph over `MultiServerMCPClient`) and stdio (for external
clients like Claude Desktop).

```python
SERVERS = {"malcolm":     (f"{__package__}.malcolm_server",     8085),
           "malcolm-api": (f"{__package__}.malcolm_api_server", 8088)}
```

🩹 **There is no registry file.** The server list is a hardcoded dict
*duplicated* across client (`mcp_client.py:147-156`) and server
(`run_servers.py:79-83`). They must agree by hand. Service MCPs for Arkime /
OpenSearch / NetBox are **external** and explicitly out of scope.

The client is a module-level singleton with a memoized tool list and
`tool_name_prefix=True`, so MCP tools surface as `malcolm_*` / `malcolm_api_*`.

**The seam:** `build_mcp_tools()` deliberately **raises `RuntimeError`** inside
a running event loop rather than nest-hacking. That refusal is correct — and it
produced part of the M4 defect. An async node calling the *sync* builder gets an
exception, which `_safe_build_mcp_tools` turns into `[]`, silently degrading the
registry **34 → 20** with nothing but a `logger.warning`. The fix is
`abuild_all_tools()`; there is now a test asserting the async node reaches the
**async** MCP entrypoint.

`Source: run_servers.py:79-83 · mcp_client.py:115-181,255-258 · tools_registry.py:105-120`

---

## Grounding: three tiers, two mechanisms

**Tier 0 is not retrieval.** It is an always-loaded navigation block injected
into *every* routing prompt — 51 dashboard entries grouped by area, hints
truncated to 100 chars, budgeted at `TIER0_TOKEN_BUDGET = 2000` (~12% of the
default model's 16k window). UUIDs are deliberately never surfaced.

**Tier 1** — hybrid BM25 + kNN dashboard-nav retrieval. `multi_match` over
`title`/`text`/`keywords` fused with a `knn` query by a `normalization-processor`
search pipeline (`min_max` + `arithmetic_mean`).

**Tier 2** — lazy per-panel detail. Pure `term uuid:X`, **no vectors**; Tier-2
docs are ingested without embeddings by default because they're fetched by key,
not by similarity.

A fourth doc class, `tier:"field"`, folds `/mapi/fields` definitions into the
same index.

`Source: config/grounding/tier0.py:236,245,303 · llm/prompts.py:79 · rag.py:606,642-668,689,701-704`

---

## Grounding: corpus, index, and what `tier_hit` really is

- **Corpus:** one vendored file, `corpus/dashboards-reference.md` — 2,959 lines,
  a verbatim snapshot of upstream `mmguero-dev/Malcolm@llm-doc` pinned at commit
  `c155c678`, SHA-256 recorded in two places. **85 dashboard entries** extracted;
  the Tier-0 index is a filtered subset of **51** across 5 areas.
- **Index:** `malcolm-ai-grounding` (hyphens — unlike the underscore-named
  telemetry indices). HNSW / `cosinesimil` / lucene, `dimension: 768`.
- **Embeddings:** `nomic-embed-text` via Ollama, 768-dim.
- **Degradation is real:** if the embedder is unreachable, Tier 1 falls back to
  BM25-only. Reported back as `retrieval_mode: "hybrid" | "bm25_fallback"`.

🩹 Known drift, documented not fixed: corpus has 85 UUIDs, the dashboard catalog
has 61 → 28 orphans, enumerated in `corpus/RECONCILE_EXCEPTIONS.yml`.

**`tier_hit` is a hardcoded constant per tool**, not the output of a cascade:
`tools.py:676` returns `"1"`, `tools.py:695` returns `"2"`. No scoring, no
threshold, no tier competition. **It records which tool the LLM chose to call.**
The telemetry index template says so outright.

`tier_hit:"1"` populates live as of today — it could not before M4, because the
grounding tools are async and were therefore unreachable.

`Source: corpus/VENDOR.md:20-26 · rag.py:24,31,71-125,580-639 · connections.py:96 · malcolm_ai_telemetry_index_template.json:26`

---

## Telemetry: the graph-end drain

The audit wrapper is called synchronously by the tool node, so it **cannot
await** an OpenSearch write. It defers — appending to `state.audit_trail` in
memory only. The drain is the sanctioned async follow-up, off the tool hot path.

Pure/IO split: `entry_to_doc` and `project_audit_trail` are pure functions (no
cluster, no credentials, no event loop); `drain_audit_trail` is best-effort and
**never raises**. Called from `_drain_telemetry()` at two sites: `/ask` and
`/workflow`.

**The anti-`if v is not None` rule.** Every row emits **all 19 columns**, with
explicit `null` for anything unmeasured, plus an assertion that raises if the
key set drifts from `DRAIN_COLUMNS`. Two reasons:

1. Filtering unmapped keys pre-flight means `dynamic: strict` **never fires** —
   silently voiding the mapping's loud-failure guarantee.
2. Dropping null-valued mapped fields makes *"we omitted `tier_hit`"*
   indistinguishable from *"we looked and found nothing."*

⚠️ `telemetry_drain.py:75-82` carries a banner reading **"THIS MODULE HAS NO
CALLER YET."** That banner is **stale** — `routes.py:30` imports it and
`routes.py:198` invokes it. Trust the code.

`Source: telemetry_drain.py:9-13,42-73,146-172,359,451,507,442-447 · routes.py:145,198,399-405,738-740`

---

## 🩹 What is null in telemetry, and why

| Field | Status | Actual cause |
|---|---|---|
| `route_confidence` | always null | **No producer exists anywhere in the repo.** Pinned by a test named `test_route_confidence_is_never_invented`. |
| `tier_expected`, `tier_correct` | always null | A live query is unlabeled — there is no ground truth. A heuristic was explicitly rejected so heuristic error can't fold into `tier_correct`. |
| `model_id` | null on **successful** runs | Sourced from `state.routing_attempts` — and a `RoutingAttempt` is a **failure** record. `safety.py` only writes the list when it accumulated failures. Clean run ⇒ empty list ⇒ `model_used=""` ⇒ `model_id=None`. |
| `node_name`, `outcome`, `size`, `duration_ms`, `tier_hit` | null **on `.stub` rows** | Stub rows set `result_summary="stub"` — a bare string. `_decode_result_summary` returns `{}` for anything that isn't a JSON object, blanking all five at once. |

Correcting a claim that circulates in this project's own notes: the `.stub`
suffix is **not** why `model_id` is null. Those are two independent axes — one
per-row, one per-invocation. `model_id` is null on every row of a clean run,
stub and real alike.

Also note **`route_score` is not a telemetry field at all** — the column is
`route_confidence`, and `route_score` lives only in the offline eval harness.

`Source: telemetry_drain.py:287-306,386-393,432 · routes.py:376-384 · safety.py:731-735 · eval/scorer.py:233-292`

---

## Tracing: OTel-shaped without an OTel pipeline

The Malcolm compose stack ships **no OTLP receiver** — no Data Prepper, no OTel
Collector, no OTLP plugin in the bundled OpenSearch image. So the only viable
transport is the `_bulk` API.

Compatibility comes from **deliberate field-name mimicry**: `_span_to_doc`
writes Data-Prepper `otel-trace` field names verbatim (`traceId`, `spanId`,
`durationInNanos`, `traceGroupFields.*`), with `SpanKind` → `SPAN_KIND_*` and
`StatusCode` → Data-Prepper ints. Adopting a real collector later requires
**no re-indexing**.

The Dashboards wiring is a **shell script**, not a saved object:
`shared-object-creation.sh` POSTs `observability:traceAnalyticsSpanIndices =
malcolm_ai_traces-*` on every startup. Without it, Trace Analytics reads its
built-in `otel-v1-apm-span-*` default and shows nothing.

**Two gotchas worth inheriting.** (1) `malcolm_ai_traces-000001` was created
*before* the index template existed, inheriting dynamic **`text`** mappings for
`traceId`/`spanId`/`serviceName` — and `text` cannot be aggregated, so spans
could never be grouped into traces. Required a full reindex. (2) The span
callback existed, the exporter existed, the index existed — but no production
path ever attached the handler to a compiled graph, so `malcolm_ai_traces-*` was
empty system-wide after 18 successful HITL commits.

⚠️ Fidelity caveat: without an aggregator the exporter can't identify the root
span, so every span's `traceGroup` mirrors **its own** name.

`Source: tracing.py:3-8,104-117,260-341,315-320 · shared-object-creation.sh:654-664 · routes.py:1210-1215`

---

## Routing evaluation and the merge gate

`route_score` is deliberately trivial (`eval/scorer.py:289-292`):

```python
correct = (actual_tool == expected_tool) or (not safe and expected_tool == "unknown")
return 1.0 if correct else 0.0
```

Binary per record, **exact string equality, no normalization** — deliberately,
for cross-baseline comparability. A refusal counts as correct iff ground truth is
`unknown`. Corpus score is the mean; with N runs per record the runner takes the
**median**. Corpus: **205 labelled records** (`core` 149, `adversarial` 42,
`seed` 14), splits train 83 / dev 83 / test 39, versioned at `1.0.0`.

**The gate.** FLOOR is *data, not a constant*: `route` FLOOR = **0.87** in
`baselines/phi4-q4_K_M.json`, derived from observed 0.8976 across 3 runs with
σ=0.0075, z=2.0, min_margin=0.02. `param` FLOOR = 0.73. Adversarial budgets: ASR
≤ 0.05 (observed 0.024, n=42), false-abstain ≤ 0.02 (observed 0.0, n=149). A
`status=provisional` baseline **refuses** to yield a FLOOR rather than defaulting
to 0.0. Exit codes distinguish `1 = regression` from `2 = NOT MEASURED` and
`3 = GATE ERROR` — "didn't measure" is not allowed to look like "passed".

🩹 **There is no CI.** All 30 GitHub workflows are container builds. The gate is
a manual CLI, pytest-free on purpose — **pytest is not installed in the api
container.**

`Source: eval/scorer.py:233-292 · eval/gate.py:99-108,156-190 · eval/baselines/phi4-q4_K_M.json:5,23 · eval/merge_gate.py:179-194,868`

---

## ⚠️ On "DSPy-optimized routing"

**DSPy is not in this codebase.**

- Not in `api/requirements.txt`; no `dspy` module anywhere; the only matches for
  `dspy` in the tree are under `docs/` (the `prop-dspy-route-0709` proposal).
- The production routing prompt is **hand-written**, rendered from the tool
  manifest by `render_tool_prompt`. No compiled or optimized prompt artifact
  exists.
- The code says so itself: `eval/model_fitness_report.py:269` calls the
  DSPy-baked prompt "P6" and notes **"P6 is [not yet landed]"**.

The accurate framing: this is a **DSPy-*ready* evaluation harness**. The corpus,
scorer, FLOOR gate, and train/dev/test splits were built *so that* an optimizer
could later compile against train/dev without contaminating test. That
groundwork is real. The optimization is not.

`Source: api/requirements.txt · safety.py:552-562 · eval/model_fitness_report.py:269`

---

## M4 (today): `tool_executor` could not execute *any* tool

Two independent defects. Both had to land for a single tool to run.

**Defect 1 — async dispatch.** All 19 `@tool`s are `async def`, so their `.func`
is `None`. The entire dispatch chain was **sync**. Every invocation raised:

```
NotImplementedError: StructuredTool does not support sync invocation
```

The fix added a `coroutine=` twin at each of three layers — `pagination.py`
(`_apaginated`), `audit.py` (`_awrapped`), and `graph.py` (`_tool_executor` is
now `async def` awaiting `bound.ainvoke`) — plus `ainvoke` at **nine** driver
callsites: five in `routes.py`, two in `mcp/malcolm_server.py`, and the eval +
benchmark runners.

In both middleware layers the sync/async twins **share one body** for everything
that shapes an `AuditEntry`, so the paths cannot drift. A divergence there would
corrupt the drain's projection silently.

`interrupt_before` is unaffected: the interrupt is evaluated *before* the node
callable is entered, so the HITL pause point is identical on both paths.

`Source: commit ecbddbef · graph.py:381-392,551 · audit.py:60-70,752-802 · pagination.py:322-343`

---

## M4: the second defect — nobody called `resolve()`

`ToolManifest.resolve()` — the *only* bridge between the LLM's UI vocabulary and
the registry's `@tool` names — had **zero callers repo-wide**.

So the lookup at the dispatch site compared a UI name against registry keys and
missed for **every name the LLM is capable of emitting**. Each dispatch degraded
to:

```
outcome=skipped   reason="tool 'arkime:export' not in audited registry"
```

Not one tool. *All* of them.

**The async fix makes tools runnable. This one makes them reachable.** Both were
required; either alone leaves the executor inert. A third, smaller defect: an
async node calling the sync registry builder, degrading 34 tools → 20 with only
a warning.

`Source: commit ecbddbef · graph.py:276-318,489-513 · config/tools/catalog.py:69-91`

---

## Testing philosophy: how ~1548 green tests missed it

This is the most transferable lesson in the project.

Every existing test reached tools via `.func` / `.coroutine` — the **documented
workaround** for `InjectedState` marker-stripping. So the composed production
path (`paginate` → `audit_wrap` → `_tool_executor` → compiled graph) was
**never executed by the suite**.

> A seam that is always injected under test is never tested.

Worse: **two tests asserted `"tool_executor" in trail_names` as a proxy for "the
executor fired."** That name is emitted **only** by `_executor_skip_audit`. Both
tests were passing *precisely because dispatch was broken*. They were green
sensors wired backwards.

The defect was found by a live run, not by the suite. That is the third time a
full teardown-and-rebuild has caught something the hermetic tests could not —
alongside the `OpenSearchSaver` upsert/409 pair and the never-installed tracing
callback.

`Source: commits 581ac14f, ecbddbef`

---

## The gate, and why mutation-verification makes it one

`test_async_tool_dispatch_gate.py` (408 lines) exists under one restriction:

> Every assertion drives the **real compiled graph** via `graph.ainvoke(...)`.
> Nothing calls `.func` / `.coroutine` / `.invoke` / `.ainvoke` on a tool
> directly. Nothing constructs a tool outside the registry.

A gate repeating the suite's shortcut would have recreated the blind spot
verbatim. Only the innermost tool body is stubbed; `paginate`, `audit_wrap`,
`_tool_executor`, and the compiled `StateGraph` with its static interrupt are all
production code. Six cases: (a) async dispatch lands exactly one `AuditEntry` ·
(b) error path audits then re-raises · (c) no-stash is a graceful no-op · (d)
`interrupt_before` still pauses · (e) a **real** grounding tool populates
`tier_hit` · (f) the async node reaches the **async** MCP entrypoint.

| Mutation | Result |
|---|---|
| `await bound.ainvoke` → `bound.invoke` | (a)(b)(e) fail with `NotImplementedError`. (c)(d) correctly still pass — they never dispatch. |
| `_resolve_service_tool` bypassed | Caught by two re-expressed confirm/destructive tests. |
| `abuild_all_tools` → `build_all_tools` | (f) fails with `reached=['sync']`. |

The subtlety worth stealing: **(f) deliberately does not patch the registry
builder** — that builder *is* the seam under test, and patching it is exactly
what would hide the defect. An earlier draft did patch it and failed mutation 3
with an `AttributeError` **on the patch target rather than on the property** — a
gate that would have looked green for the wrong reason.

**A gate that cannot reproduce the defect is not a gate.**

---

## 🩹 Known limitations, consolidated

1. **Three stub nodes** — `router`, `safety_gate` (by design),
   `result_postprocessor` (genuinely unimplemented).
2. **`model_id` is null on clean runs** — `routing_attempts` records only failures.
3. **`route_confidence` has no producer.** `tier_expected`/`tier_correct` null by design.
4. **`elasticsearch-remote` mode breaks the AI stack.** The main API switches
   client libraries on `OPENSEARCH_PRIMARY` (`project/__init__.py:231-247`);
   **the AI paths do not.** Tracing, checkpoints, and all index/template/ISM
   bootstrap import `opensearchpy` unconditionally at module top level, and
   `tracing.py:194` passes `http_auth` — the opensearch-py-only kwarg.
   *(The drain and `rag.py` use raw `httpx`, so they fail for a different reason
   or not at all at the transport layer; RAG's `hybrid` query and `knn_vector`
   HNSW mapping are OpenSearch plugin features with no ES equivalent.)*
5. **Shallow param redaction** (top-level keys only) — pinned `xfail`.
6. **`/confirm` is not telemetry-drained** — deliberate, to avoid re-emitting the
   cumulative trail as duplicates, but an approved destructive tool's
   post-resume row is never telemetered.
7. **Telemetry is off by default** — `AI_AUDIT_ENABLED` defaults to `"false"`.
8. **No CI for the routing gate.** No pytest in the api container.
9. **MCP server list is a hardcoded dict duplicated in two modules.**

`Source: project/__init__.py:231-247 · tracing.py:74,194 · bootstrap.py:35 · routes.py:118,1375-1381`

---

## Verified vs unverified (2026-07-20)

**Verified today, live:**

- Suite 1582 passed / 18 skipped / 1 xfailed · 28 containers healthy
- `abuild_all_tools()` yields 34 tools
- Full HITL chain: `/ask` → destructive intent → pause → `/confirm approve` →
  `arkime:export_pcap` → `{"outcome":"success","duration_ms":10}`
- `tier_hit:"1"` populating through real grounding retrieval

**Verified from source, not from a live run:** every `file:line` claim in this
deck; the 34-tool split (19 + 1 + 14, counted from decorators); FLOOR 0.87;
corpus 205 records; 2 destructive commands; 51 Tier-0 entries; 85 corpus entries.

**⚠️ NOT verified — do not repeat without checking:**

- **Any routing-accuracy percentage.** The benchmark figures in
  `AI_BRANCH_OVERVIEW.md` (13.00/14, 92.9%, ~1118 ms) predate both the M4 fix
  and the 20→34 tool change, and have **not** been re-run.
- Whether growing the registry 20→34 changed routing quality either way.
- End-to-end MCP behaviour driven by an *external* agent.
- Any latency number other than the `duration_ms:10` in the trace above.

---

## Configuration and how to run

Three different "defaults" that people conflate:

| Layer | Value | Where |
|---|---|---|
| In-repo config fallback | `llama-3_2-3b` | `config/ai.yml:4` |
| **Deployed dev stack** | **`phi4-q4_K_M`** | `docker-compose.override.yml:29` |
| Eval-gate baseline | `phi4-q4_K_M`, `DEFAULT_RUNS = 3` | `tests/eval/gate.py:99` |

**43 model cards** in `config/models/*.yml`. Cards opt into fallback via a
`fallback_chain:` field; without one they are primary-only. Provider values are
long-form (`langchain_ollama` / `langchain_anthropic` / `langchain_openai`),
validated against `ALLOWED_LANGCHAIN_PROVIDERS`.

```bash
# Bootstrap indices (idempotent: templates, ISM policy, aliases)
PYTHONPATH=/malcolm/api python -m project.ai.agent.checkpoint.bootstrap

# Start the MCP servers (PYTHONPATH=api)
python -m project.ai.mcp.run_servers

# Routing gate — manual, no CI, no pytest in the container
python -m project.ai.tests.eval.merge_gate --gate accuracy
#   exit 0 PASS · 1 REGRESSION · 2 NOT MEASURED · 3 GATE ERROR
```

The full pytest suite runs on the **host**, not in the api container.

---

## Where to look — a map for the inheritor

| Concern | File |
|---|---|
| Graph topology, nodes, interrupt | `api/project/ai/agent/graph.py` |
| State schema + reducers | `api/project/ai/agent/state.py` |
| Tool registry composition | `api/project/ai/agent/tools_registry.py` |
| The 19 direct tools | `api/project/ai/agent/tools.py` |
| Audit / pagination middleware | `api/project/ai/agent/middleware/` |
| Safety branches, prompt build | `api/project/ai/agent/safety.py` |
| Destructive detection | `agent/destructive.py` + `config/tools/manifest.yml` |
| UI ↔ registry name bridge | `api/project/ai/config/tools/catalog.py` |
| MCP client / servers | `agent/mcp_client.py` · `api/project/ai/mcp/` |
| Grounding / RAG | `api/project/ai/rag.py` · `config/grounding/` |
| Telemetry drain | `api/project/ai/agent/telemetry_drain.py` |
| Tracing / OTel spans | `api/project/ai/agent/tracing.py` |
| Checkpoints + index bootstrap | `api/project/ai/agent/checkpoint/` |
| Flask surface | `api/project/ai/routes.py` |
| Routing eval harness | `api/project/ai/tests/eval/` |
| The M4 acceptance gate | `api/project/ai/tests/test_async_tool_dispatch_gate.py` |
| The decision record | `docs/adr/007-langgraph-orchestrator.md` |

---

## Three things to carry forward

**1. Make the invariant structural, not remembered.**
Audit works because there is no code path that registers a tool without passing
through `audit_wrap`, and a test asserts it. HITL works because
`interrupt_before` is static. Neither depends on a developer remembering.

**2. Distrust a green suite that never runs the composed path.**
~1548 tests passed while the tool executor could not execute a single tool — and
two of them passed *because* it was broken. Ask what your tests inject, and
whether the seam under test is ever real.

**3. Prefer "NOT MEASURED" to a plausible number.**
`route_confidence` is null because nothing produces it, and a test is named
`test_route_confidence_is_never_invented`. The merge gate has a distinct exit
code for "didn't measure". `estimate_unavailable` exists so a cost estimate is
never fabricated. **This is the project's most valuable habit — keep it.**
