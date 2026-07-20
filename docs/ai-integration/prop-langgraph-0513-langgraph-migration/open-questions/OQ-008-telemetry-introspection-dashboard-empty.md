---
id: OQ-008
title: The AI "Agent Introspection" telemetry dashboard is structurally empty — no normal-operation path writes a tier_hit row to malcolm_ai_telemetry-*
status: open
raised-by: post-M4 demo-observability review (2026-07-20)
raised-date: 2026-07-20
raised-during: 2026-07-20 demo-observability dashboard wiring — `f40be135` (`docs(demo): real links to the telemetry/observability dashboards + honest status`)
owner: null
decider: rcooley
blocks-issues: []
blocks-milestones: []
tags: [observability, telemetry, dashboards, grounding, hitl, langgraph, open-question]
resolved-date: null
resolution-decided-by: null
superseded-by: null
supersedes: null
---

# OQ-008: The "Agent Introspection" telemetry dashboard is structurally empty — no normal-operation path writes a `tier_hit` row to `malcolm_ai_telemetry-*`

> **⚠️ RECORD-ONLY. No code, dashboard, or threshold was changed by this file.** The two grounding
> tools, the drain, the `/confirm` policy and both dashboard bundles are untouched and behaving as
> designed. This file exists so the operator can decide **which layer to change** to make the "Agent
> Introspection" dashboard show data, and so the empty-dashboard symptom is a tracked planning item
> rather than a surprise at demo time. **None of the options in §"Options" is implemented, scoped by
> the SOP's Phase-4 process, or reviewed.**

## Relationship to an already-known follow-up (read first)

This is **not a new defect**. It is the *observability-side manifestation* of a gap already recorded
in code: **`/confirm` is deliberately not telemetry-drained** — see the M3-I1-06 note at
`api/project/ai/routes.py:L1378-L1384`, which closes with *"a destructive tool's post-resume row is
not telemetered, **which is a follow-up's to own**."* **This OQ is that follow-up**, plus a second,
independent cause the M3-I1-06 note does not name (the routing vocabulary). Where the M4 iteration
file records that `tier_hit` now populates **through the compiled graph and lands in `AuditEntry`**
(`M4-async-tool-execution/iteration-1-async-tool-dispatch.md:L214-L215`, `:L126`, live-verified on
rlyeh), this OQ records the remaining gap: it populates in the audit trail but never reaches the
**fact table the dashboard reads**. The two statements are consistent — M4 closed *"`tier_hit`
can't populate"*; this OQ owns *"`tier_hit` populates but is not telemetered on any normal path."*

## Evidence classes used below

Kept distinct, per this tree's convention (OQ-007):

- **VERIFIED-IN-PASS** — the file was opened on `langchain-poc` during the authoring of this OQ (tip
  `f40be135`) and the cited line says what is claimed. All `file:line` anchors are this class unless
  marked otherwise.
- **LIVE-VERIFIED (reported)** — an observation against the running stack on rlyeh, recorded in the
  `f40be135` commit body and `demo/demo-manual.md`. **Not re-run in this pass.** Marked inline.
- **INFERRED** — a consequence that follows from the anchors but has not been built or tested. Marked
  inline.

## The symptom (LIVE-VERIFIED, reported)

Measured on rlyeh 2026-07-20 (`f40be135` commit body + `demo/demo-manual.md`; **not re-run here**):

- The `malcolm_ai_telemetry-*` fact table has **zero rows with `tier_hit` populated** — `_count` with
  `exists: tier_hit` returned **0** — so every tier panel on the **"Malcolm AI — Telemetry (Agent
  Introspection)"** dashboard renders blank. The dashboard object itself resolves and imports fine;
  it simply has no data to draw.
- The **Operator** dashboard's **"Tool volume"** panel shows only routing/stub nodes —
  `router.stub`, `safety_gate.stub`, `safety_single`, `tool_selector` (~188 each today) — **not**
  executed tools such as `arkime:export_pcap`.
- Volumes for scale: telemetry index ~752 rows total (~188 telemetered requests today); traces
  index 2,689 spans. So the index is *not* empty — it is specifically *`tier_hit`-empty*.

This is **structural, not warm-up.** No amount of normal `/ask` traffic will populate it, for the
three reasons below.

## Root cause — a confluence of three existing design decisions

### 1. The grounding tools are not in the `/ask` routing vocabulary

The LLM's tool vocabulary is **UI-level** and comes from the `tool:` / `tools:` keys in
`config/commands/*.yml`, indexed by `CommandCatalog.verb_constraints()`:

- `api/project/ai/config/commands/catalog.py:L56-L64` builds `_verb_constraints`;
  `:L89-L90` exposes it.
- `api/project/ai/agent/safety.py:L514-L517` folds every verb's tool list into the flat tool set
  offered to the model.
- The five command files yield exactly:
  `export.yml:L6` → `arkime:export`; `open.yml:L6` → `opensearch_dashboards:open`;
  `filter.yml:L6` → `opensearch_dashboards:filter`; `pivot.yml:L6` → `arkime:open, strelka:open,
  netbox:search`; `search.yml:L12` → `opensearch_dashboards:open, arkime:open,
  opensearch_dashboards:filter, netbox:search, strelka:open`.
- The executor's own docstring states the closed set authoritatively:
  `api/project/ai/agent/graph.py:L282-L293` — *"the model can only ever emit `arkime:export`,
  `arkime:open`, `netbox:search`, `opensearch_dashboards:{open,filter}`, `strelka:open` or
  `unknown`"* (`unknown` is the allowlist-rejection fallback, `graph.py:L345,L429-L441`, not a
  vocabulary entry).

**`grounding:search_dashboards` and `grounding:get_dashboard_detail` are absent from that set.** They
are fully registered and audit-wrapped (`api/project/ai/agent/tools.py:L702-L704`, `_DIRECT_TOOLS` at
`:L779`) and therefore *runnable and reachable if selected* — the M4 acceptance gate drives one
through the compiled graph by constructing the selection directly (case (e),
`tests/test_async_tool_dispatch_gate.py:L365-L403`). But **`/ask` routing can never select one**, so
normal operation never dispatches a grounding tool.

### 2. The grounding tools are the only producers of `tier_hit`

- `api/project/ai/agent/tools.py:L707-L725` — `grounding:search_dashboards` returns
  `"tier_hit": "1"`.
- `api/project/ai/agent/tools.py:L728-L743` — `grounding:get_dashboard_detail` returns
  `"tier_hit": "2"`.
- The drain lifts the signal by a single `result.get("tier_hit")`:
  `api/project/ai/agent/middleware/audit.py:L360-L390` (`_tier_hit_from_result`).
- `telemetry:query_history` (`tools.py:L758-L773`) is *not* a producer — it returns a `tiers`
  breakdown it *reads back* from the index, not a top-level `tier_hit` for the drain to lift.

So the only rows that could ever carry a non-null `tier_hit` are grounding-tool dispatches — which,
by cause 1, `/ask` never produces.

### 3. The one path that *does* execute selected tools — `/confirm` after a HITL approve — is deliberately not drained

- `interrupt_before=["tool_executor"]` (`api/project/ai/agent/graph.py:L841`) pauses every dispatch
  before it runs; the human resumes it via `/confirm`.
- The executed-tool `AuditEntry` carries the real tool name (`graph.py:L577`, `tool_name=service_tool`
  on the `tool_executor` dispatch path). On the drained `/ask` path, by contrast, the only entries
  written are the routing/stub nodes — `tool_name=f"{node_name}.stub"` (`graph.py:L98`),
  `tool_selector` (`graph.py:L223`), `tool_executor` no-op (`graph.py:L262`) — which is exactly what
  the Operator "Tool volume" panel shows.
- A thread is drained **exactly once, at its starter**: `/ask` (`routes.py:L388-L400`) and
  `/workflow` (`routes.py:L733-L739`) drain; `/execute` drains its own completion
  (`routes.py:L1074-L1081`); **`/confirm` does not** — `routes.py:L1378-L1384`.

**Why `/confirm` is undrained (verify the append-reducer concern):** `audit_trail` accumulates via an
**append-only list-concat reducer** — `_audit_reducer` (`api/project/ai/agent/state.py:L205-L217`),
wired as `audit_trail: Annotated[list[AuditEntry], _audit_reducer]` (`state.py:L302-L303`). So a
resumed thread's `audit_trail` still contains **all pre-pause rows**. Re-draining at `/confirm` would
re-ship those rows with auto-generated ids as duplicate telemetry events — the stated reason it is
undrained (`routes.py:L1380-L1382`). The cost is the one this OQ owns: the **post-resume** executed-
tool row (including any `tier_hit` from a grounding dispatch) never reaches the fact table.

### Net (INFERRED from the three anchors above)

No normal-operation path writes an *executed-tool* row **or** a `tier_hit` row to
`malcolm_ai_telemetry-*`:
- `/ask` can dispatch, but never a grounding tool (cause 1), and its drained rows are routing nodes.
- A grounding dispatch could produce `tier_hit` (cause 2), but there is no `/ask` route to one.
- The `/confirm` resume *does* execute selected tools, but is not drained (cause 3).

`tier_hit` **is live and correct** — proven through the compiled graph and landing in the `/confirm`
audit trail (M4 case (e), live-verified on rlyeh per
`iteration-1-async-tool-dispatch.md:L219-L222`). It simply never reaches the fact table the dashboard
reads.

## What the dashboard actually queries (VERIFIED-IN-PASS)

Every tier panel on the introspection bundle aggregates on a field that is null on every current row:

- `api/project/ai/tests/telemetry_introspection_dashboards.py:L274` — title
  `"Malcolm AI — Telemetry (Agent Introspection)"`; `:L1,L277` — reads `malcolm_ai_telemetry-*`.
- `:L165-L184` — "Which tier answered" pie, `terms` on `tier_hit`.
- `:L187-L213` — "Tier correctness" pie, `terms` on `tier_correct` (already null on unlabeled live
  rows by design — see its own docstring).
- `:L216-L262` — "Query volume over time", `date_histogram` split by `tier_hit`.

The Operator "Tool volume" panel aggregates on `tool_name`
(`api/project/ai/tests/telemetry_operator_dashboards.py:L241-L260`), which is why it renders the
routing/stub node names rather than executed tools.

## Options (not decided)

Magnitude and priority are **UNDECIDED**. Cheap vs behavior-changing is flagged; nothing here is
recommended.

| # | Option | Cheap / behavior-changing | Effect |
|---|--------|---------------------------|--------|
| A | **Drain `/confirm` too, with dedup** so the cumulative append-reducer trail (`state.py:L205-L217`) does not re-emit pre-pause rows. | Cheap-ish, but the dedup is the whole risk. | Post-resume executed-tool + `tier_hit` rows reach the fact table. Requires a stable per-`AuditEntry` id / seen-set so re-drain is idempotent; the append-reducer is exactly why the naive re-drain was avoided. No product-behavior change. |
| B | **Separate post-resume drain that ships only the NEW rows** added after the interrupt. | Cheap. | Same outcome as A without touching the once-per-thread invariant for the pre-pause rows — drain the delta, not the trail. Needs a marker for "where the pre-pause drain stopped." No product-behavior change. |
| C | **Make grounding tools reachable from `/ask`** (add them to the routing vocabulary) so `tier_hit` flows through the normal *drained* path. | **Behavior-changing — larger.** | Changes what the model can dispatch on every `/ask`; affects routing, safety allowlisting and the demo's routing determinism. Fixes the dashboard as a side effect but for reasons that are really a product decision, not an observability one. |
| D | **Accept it; point the dashboard at the audit index instead of the fact table** — read `tier_hit` from where it already lands (the `/confirm` audit trail). | Cheap, docs/dashboard-only. | No pipeline change. Trades the fact-table's dedup/retention/`query_hash` properties for immediacy; the two indices have different shapes and retention, so the panels would need rework. |

**Cheap:** B, then A (A only if its dedup is designed), then D (dashboard-only). **Behavior-changing:**
C. **A and B target the actual named follow-up** in `routes.py:L1384`; C and D change *where* the
signal comes from rather than *whether the executed path is telemetered.*

## Impact if left open

**Bounded and cosmetic-to-diagnostic, not a correctness or safety issue.**

- **Nothing is broken at runtime.** `tier_hit` is produced correctly, the HITL gate still records the
  approving operator and `user_decision_for_destructive_tools` in the `/confirm` audit trail, and the
  Operator dashboard's other panels (routing mix, safety mode, HITL decision, `duration_ms`) are real
  and demoable (LIVE-VERIFIED, reported).
- **The cost is observability only:** the "Agent Introspection" dashboard cannot show the corpus-
  fitness / tier-attribution signal it was built for, and the Operator "Tool volume" panel cannot
  show *which tools actually executed*. An operator reading either at face value would conclude no
  grounding retrieval and no tool execution ever happen — which is false.
- **Demo consequence (already handled in the doc, LIVE-VERIFIED reported):** `f40be135` corrected the
  demo-manual to mark this dashboard **DO-NOT-DEMO / RESOLVES-BUT-EMPTY** with the reason, so it will
  not be shown as if populated.

## Investigation log

- **2026-07-20** — Raised during demo-observability wiring (`f40be135`), which found the two AI
  dashboards were unprovisioned, imported them out-of-band, and measured the fact table live: **0
  rows with `tier_hit`**. All `file:line` anchors above opened on `langchain-poc` @ `f40be135` in this
  pass. The live counts (0 `tier_hit` rows, ~188 rows today, 752 total, 2,689 spans, the four `tool_name`
  buckets) are carried forward from the `f40be135` commit body and `demo/demo-manual.md` and were
  **not re-run** in this pass. Confirmed this is the observability half of the already-recorded
  `/confirm`-not-drained follow-up (`routes.py:L1384`), not a new defect, and reconciled it against
  M4's finding that `tier_hit` populates through the graph and lands in `AuditEntry`
  (`iteration-1-async-tool-dispatch.md:L214-L215`) — consistent: it lands in the audit trail, not the
  fact table.
</content>
</invoke>
