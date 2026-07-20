---
title: "Review: Iteration 1 — Async Tool Dispatch (Retrospective)"
type: note
permalink: prop-langgraph-0513/planning/m4-async-tool-execution/review-iteration-1-async-tool-dispatch
tags: [planning-review, iteration-review, milestone-4, retrospective]
---

# Review: Iteration 1 — Async Tool Dispatch (Retrospective)

**Milestone:** M4 — async-tool-execution
**Reviewed:** 2026-07-20
**Round:** 1
**Review type:** retrospective (post-execution) — the iteration was scoped 2026-07-17 and executed 2026-07-20 without the mandatory review pass required by `AGENTS.md:50-55`. This review is the missing gate, run after the fact, against both the plan and what shipped.
**Verdict:** pass-with-concerns

## Summary

This is a **retrospective** review. It cannot gate execution — the five commits (`ecbddbef`, `581ac14f`, `fce34e5d`, `b49ef308`, `b38e4f35`) already landed. Its job is to say honestly what a pre-execution reviewer would have caught, and to record what the plan got right.

The plan's central technical thesis is correct and was proven correct: the dispatch chain refused async at three composed layers, and converting all three plus the graph drivers is what makes tools runnable. Every one of the ~16 `file:line` anchors I spot-checked is byte-exact at the pre-execution HEAD `ba15217f`. The acceptance-gate specification (`:112-121`) is the strongest artifact in the milestone and demonstrably earned its keep — its mutation-verification demand caught a bad draft of the gate itself.

Against that: the plan **undercounted the graph-driver migration surface by 2×** (asserted five callsites at `:50`; there were ten), **entirely missed a co-equal defect** that turned out to be roughly half of what shipped (`ToolManifest.resolve()` had zero callers, so no LLM-emitted tool name reached the audited registry), **did not budget the test-side conversion** (24 driver sites across 19 test functions), and ran a **one-directional blast-radius analysis** that asked only what was broken while dispatch was inert, never what became newly *dangerous* the moment dispatch worked. That last omission is why an unconstrained-PCAP-export safety defect reached a live rehearsal rather than being scoped as in-iteration work.

Verdict is `pass-with-concerns`, not `pass`: three of these findings are precisely the class a pre-execution review exists to catch, and their absence had measurable cost. Verdict is not `needs-revision`: revision is moot retrospectively, and the shipped outcome is sound.

## Verification Method and Evidence Classes

Two evidence classes are kept distinct throughout, per this initiative's convention:

- **Reviewer-verified (this pass):** anchors read at `ba15217f` and at working-tree HEAD; commit diffs and `--stat`; grep censuses; the gate test file opened and audited line-by-line. Everything cited as verified below was opened in this pass.
- **Author-reported:** suite counts (`1594 passed / 18 skipped / 1 xfailed` at `b38e4f35`; `1548/18/1` pre-M4) are read from commit trailers and were **not re-run** in this pass — there is no CI in this fork and no pytest in the api container.
- **Author-reported LIVE (rlyeh), not reviewer-reproducible:** the 34-tool registry, the full HITL export chain dispatching the correct expression, `tier_hit` populating, and the 20-run rehearsal that produced the 35% unconstrained-export rate. These are recorded in `ecbddbef` and `b38e4f35` commit bodies. They are *different claims* from the hermetic suite and are treated as such.

## What the Plan Got Right

### S1 — The acceptance-gate specification is load-bearing, and it worked

`:112-121` does three things that most gate specs do not. It **forbids the shortcut by name** ("must go through the graph — never `.func(...)`, `.coroutine(...)`, or a directly-constructed tool"), it **enumerates** coverage (a)–(e), and it **demands mutation verification** with a stated criterion: *"a gate that cannot reproduce the original defect is not a gate."*

Reviewer-verified against `api/project/ai/tests/test_async_tool_dispatch_gate.py` (581ac14f, 408 lines): seven tests, every one of which builds the real graph via `compile_graph(MemorySaver())` (`:184, :208, :253, :281, :345, :392`) and drives it via `graph.ainvoke` (`:149, :155`, and per-test). `.func` / `.coroutine` appear only at `:88-89`, inside a *precondition* assertion that the tools are async-only — the inverse of the shortcut. The constraint held.

The mutation demand paid directly. `581ac14f`'s message records: *"An earlier draft patched the builder and failed mutation 3 with an AttributeError on the patch target rather than on the property, which would have been a gate that looked green for the wrong reason."* The plan's own clause caught a bad gate. This is the single highest-value paragraph in the iteration file.

### S2 — The plan wrote the instruction that found a defect it hadn't named

M4-I1-03 (`:94`) instructs: *"Verify whether any **other** node needs converting for the async graph to compile and run … confirm rather than assume."* That posture is what surfaced the `abuild_all_tools` problem — per `ecbddbef`, the sync builder refuses to run inside a live event loop, so calling it from an async node silently degraded the registry from 34 tools to 20, dropping all 14 MCP tools. The plan did not predict that defect; it wrote the check that caught it. Credit where due — "confirm rather than assume" is cheap to write and rarely written.

### S3 — Twin-drift was named as a silent-corruption risk and mitigated as specified

`:80` ("Prefer one shared inner helper over two copies") and `:90` ("The `AuditEntry` produced on the async path must be byte-identical in shape to the sync path's, or `_build_result_summary` → telemetry-drain projection drifts silently"). Reviewer-verified against `ecbddbef`'s message: *"the sync/async twins share one body for everything that shapes an AuditEntry, so the paths cannot drift."* Implemented as prescribed.

### S4 — The docstring-staleness instruction

`:90`'s ⚠️ to update `audit.py:60-68` in the same commit, with the reason stated ("Leaving it stale would make a shipped mechanism read as unbuilt — the 'planned-but-described-as-present' hazard this fork has hit before"). Correct, specific, and unusually self-aware about this fork's documented failure mode.

### S5 — HITL safety framed as a safety property, not a refactor detail

`:100`: *"an async conversion that silently changed *when* the graph pauses would be a safety regression, not a refactor."* Gate coverage item (d) exists because of this line; reviewer-verified as `test_d_interrupt_before_still_pauses_at_tool_executor` at `test_async_tool_dispatch_gate.py:176`.

### S6 — Anchor accuracy

Sixteen anchors spot-checked against `ba15217f` — **all sixteen byte-exact**: `graph.py:269` (`def _tool_executor(`), `graph.py:458` (`result = bound.invoke(envelope, config=config)`), `audit.py:704` (`wrapped = StructuredTool.from_function(`), `pagination.py:271` (`raw = inner.invoke(kwargs)`), `pagination.py:304` (`return StructuredTool.from_function(`), `routes.py:351/687/987/1028/1340`, `routes.py:93` (`def _run_async(coro):`), `routes.py:145` (`def _drain_telemetry(`), `graph.py:15/107/112`, `tools_registry.py:3`. The cross-initiative SHA `9efaf069` also verified to exist and to be the Phase-3 addendum it is described as. Given this planning tree's recorded history of anchor rot (the sibling `prop-dspy-route-0709` shipped anchors 107 commits stale), this is a genuinely good result — see F4 for the caveat about *why* it is not fully creditable.

## Findings

### F1 (major) — The graph-driver census was wrong by 2×, and the error is stated five times

The plan asserts **five** `graph.invoke` callsites, consistently: `:15` (sizing-rationale, "five route callsites"), `:25` (Goal, "the five `routes.py` callsites"), `:50` (causal chain link 5, enumerating `routes.py:351, 687, 987, 1028, 1340`), `:102` (issue title, "all five route callsites"), `:104` (description, "Convert the five `graph.invoke(...)` callsites").

Reviewer-verified via `git grep` at `ba15217f`, there were **ten**:

| File | Line (pre-M4) | Nature |
|---|---|---|
| `api/project/ai/routes.py` | 351, 687, 987, 1028, 1340 | the five the plan named |
| `api/project/ai/mcp/malcolm_server.py` | 217, 604 | **external MCP client surface** |
| `api/project/ai/agent/tracing.py` | 808 | tracing/replay driver |
| `api/project/ai/tests/benchmark_models.py` | 524 | benchmark harness |
| `api/project/ai/tests/eval/runner.py` | 327 | routing-eval runner |

The two in `mcp/malcolm_server.py` are **substantive, not incidental**. M3-I1-05 shipped MCP `ask`/`workflow` as a first-class caller surface consumed by external clients (Claude Desktop, Cursor). Had M4 shipped only the five routes, external MCP clients would have remained on the broken sync path — the exact failure the milestone exists to eliminate, surviving in the one caller surface with no local test coverage. Post-fix these are `malcolm_server.py:218, 606` (verified in the working tree).

The census method is inferable from `:50`'s phrasing: *"`graph.invoke(...)` at `routes.py:351, 687, 987, 1028, 1340`. **No `ainvoke` path exists anywhere in `graph.py`.**"* The second sentence is true and the first is true-of-`routes.py`, but together they read as an exhaustive census while actually being a grep of one file plus a check of a second. A repo-wide `git grep 'graph\.invoke'` was the whole cost of getting this right.

Execution caught it anyway (`ecbddbef`: *"plus 2 in mcp/malcolm_server.py and the eval + benchmark runners — none of which the plan had listed"*). That is the executor's catch, not the plan's.

### F2 (major) — M4-I1-06 was never scoped, sized, or reviewed, and is ~half of what shipped

`ecbddbef` landed an unplanned issue, retro-numbered M4-I1-06: wiring `ToolManifest.resolve()` (`api/project/ai/config/tools/catalog.py:69`, reviewer-verified) into the executor. Reviewer-verified at `ba15217f`: `git grep '\.resolve('` across `api/` returns **zero** callers. The LLM's tool vocabulary is UI-level (`arkime:export`, `arkime:open`, `netbox:search`, `opensearch_dashboards:{open,filter}`, `strelka:open`); the audited registry is keyed by `@tool` names (`arkime:export_pcap`, `netbox:lookup_device`, `opensearch:search`). At `ba15217f`, `graph.py:414` reads `bound = by_name.get(enforced.tool)` — a raw lookup with no translation. So **every** name the LLM could emit missed the registry and degraded to `outcome=skipped, tool not in audited registry`.

Consequence had M4-I1-06 not been found: the async fix would have been complete and correct, `1594` tests would have been green, the M4-I1-05 gate would have passed — and the product would still have executed nothing for any real user query. The gate only escapes this because it happens to dispatch registry-level names directly.

**How the plan missed it.** The causal chain at `:44-52` is five links deep and genuinely exhaustive *on the async axis*. But every link asks the same question — *"can this layer execute?"* — and no link asks *"does the name arriving at the registry lookup exist in the registry at all?"* The plan reasoned backwards from a stack trace. `NotImplementedError` is raised at the innermost layer, so tracing it upward finds every async link by construction. The name-resolution defect raises **nothing**; it produces a *successful* `outcome=skipped` audit row on the same code path. A method anchored to an exception (`:32-42`, whose entire evidence base is the `NotImplementedError` repro) is structurally blind to a silent-degradation defect sitting one line away.

**The related miss in the plan's own blind-spot analysis.** `:54-57` asks "Why ~300 green tests never caught it" and names three masks, all specific to the async defect. `ecbddbef` records a **fourth** mask the plan did not identify: two tests asserted `"tool_executor" in trail_names` as a proxy for "the executor fired", but that name is emitted *only* by `_executor_skip_audit` — so both tests were passing **precisely because dispatch was broken**. Tautological assertions that invert on repair are a distinct species from the three the plan listed, and finding one would very likely have surfaced M4-I1-06 at planning time.

### F3 (moderate) — The test-side conversion was not budgeted

Converting `_tool_executor` to `async def` makes the graph async-driven, which breaks **every** synchronous test caller of `graph.invoke` / `app.invoke`. Nothing in the plan budgets this: M4-I1-03's M (5–6h) covers the node conversion, M4-I1-04's M (5–6h) covers five route callsites, and M4-I1-05's M covers the new gate. The existing suite's caller surface is invisible in the plan.

Reviewer-verified in `ecbddbef`: **24** sync→async driver conversions landed across pre-existing test files, spanning **19 distinct test functions**: `test_graph_topology.py` (15 conversions), `test_investigation_export.py` (5), `test_e2e_workflow.py` (2), `test_confirm_endpoint.py` (1), `test_destructive_interrupt.py` (1), plus touchpoints in `test_telemetry_wiring.py`, `tests/eval/runner.py`, `tests/eval/test_runner.py`, and `benchmark_models.py`.

The estimate survived only because the executor chose the cheap technique — wrapping the driver rather than converting the test, e.g. `test_investigation_export.py`: `- app.invoke(state, config=config)` → `+ asyncio.run(app.ainvoke(state, config=config))`, leaving the test function synchronous. Reviewer-verified: `grep -c "async def test"` returns **0** for all five converted files. Had the executor instead converted 19 tests to `async def` + `@pytest.mark.asyncio`, the fixture and event-loop churn would plausibly have doubled M4-I1-03's estimate. The plan got the right outcome by the executor's judgement, not by its own foresight.

This matters beyond arithmetic: the memory note `feedback_hermetic_test_blind_spots` records that **7 async tests silently didn't run** during `prop-grounding-0709` M3. An unbudgeted mass async test conversion is exactly the condition that produces that failure. The plan should have named the risk.

### F4 (moderate) — Zero SHA anchoring, in a tree where every prior milestone anchored

M2 anchored all references at `5284be80`; M3 at `c639e740`. Both milestone reviews audit "Cross-iteration SHA inconsistencies" as a first-class dimension, and M2's review calls its footprint "the strongest in the initiative" on exactly this basis. M4 cites roughly twenty `file:line` anchors with **no SHA anywhere in the file** except `9efaf069`, which is a cross-initiative commit reference rather than an anchor base.

As noted in S6, all sixteen spot-checked anchors were byte-exact at `ba15217f` — so the plan was *accurate*. But it was accurate **unfalsifiably**: a reader four commits later has no stated base against which to detect drift, and must reconstruct the planning-time HEAD from the milestone-index date. Given this fork's documented history of stale anchors, dropping the convention is a hygiene regression regardless of whether it bit this time.

### F5 (moderate) — Three undeclared labels

`labels.md` states: *"The label set is **extend-as-needed**: new labels added during planning must be documented here with their meaning."* Reviewer-verified against both tables in `labels.md`, the iteration uses three labels that appear in neither:

| Label | Used by | Status |
|---|---|---|
| `defect` | M4-I1-01, -02, -03, -04, -05 (all five) | **undeclared** |
| `middleware` | M4-I1-01, M4-I1-02 | **undeclared** |
| `api` | M4-I1-04 | **undeclared** — and collides semantically with the declared `flask-api` |

Compliant labels in use: `langgraph` ✓, `audit` ✓, `breaking-change` ✓, `testing` ✓.

`defect` is the one worth actually adding — M4 establishes a new *kind* of milestone in this tree (post-hoc defect remediation), and a `defect` label is the right way to mark it. `api` should simply have been `flask-api`, and is arguably wrong on the merits since M4-I1-04's real scope (per F1) spans Flask, MCP, and two harnesses.

### F6 (minor) — Three standard iteration sections are absent

M3-I1 and both M2 iteration files carry `## Documentation references consulted during planning`, `## Proposal anchors`, and `## Iteration completion criteria`. M4-I1 has none of the three; its section list is `Why this milestone exists` → `Prerequisites` → `Issues` → `Deferred / explicitly out of scope`.

The first two omissions are defensible — M4 is a defect-remediation milestone with no proposal phase to anchor to, and its "Why this milestone exists" section substitutes an evidence block that is stronger than a reference list would have been. **The missing completion criteria is not defensible**, and interacts directly with F7 below: with no iteration-level close condition, "when is this iteration done?" is answered only by M4-I1-05's per-issue DoD, which is a hermetic test gate — and a hermetic test gate is exactly the thing this milestone exists to demonstrate is insufficient.

### F7 (structural) — The deferral list was *right*, but the live-run requirement was filed in the wrong section

`:123-127` lists three deferrals. Assessed individually:

- **MCP tools** (`:125`) — *"they benefit automatically — but MCP tool dispatch is **not** verified by this iteration's gate … Note it; do not claim it."* Correct posture, and the discipline of "note it; do not claim it" is exactly right. Partially overtaken by execution: the shipped gate's coverage item (f) (`test_f_executor_uses_the_async_registry_builder`, `test_async_tool_dispatch_gate.py:303`) asserts the async node reaches the *async MCP entrypoint*, which is more than the plan promised, though still short of live MCP dispatch. **Right call.**
- **Stub nodes** (`:126`) — correctly identified as orthogonal; the `model_id`-null diagnosis is a useful pointer. **Right call.**
- **A live Phase-3 run** (`:127`) — *"Required before this milestone is closed — the defect it fixes was itself invisible to a green hermetic suite. Budget it."* **Right call, wrong section.**

The judgement was correct and it paid enormously: **three of the five shipped commits exist only because that run happened** (`fce34e5d`, `b49ef308`, `b38e4f35`). But an item described in its own text as *"required before this milestone is closed"* is a **completion criterion**, not an out-of-scope item. Filing a mandatory close gate under "Deferred / explicitly out of scope" puts it in the section a reader is being told to skip. Combined with F6 (no completion-criteria section for it to live in instead), the plan's single most valuable requirement had no structurally correct home. It got executed anyway — to the executor's credit, not the plan's.

### F8 (major) — The blast-radius analysis was one-directional, and a safety defect shipped through the gap

`:59-63` enumerates *"what is currently non-functional"*: the agent can't execute any of 19 tools, grounding tools are unreachable, `tier_hit` can never populate. All true, all verified by the live evidence.

It never asks the inverse question: **what becomes reachable — and therefore newly dangerous — the moment dispatch starts working?**

M4 un-gated a destructive tool whose argument-construction path had **never executed in production history**. Two independent latent defects sat on that path, both unobservable for exactly as long as dispatch was broken (reviewer-verified in the commit diffs):

- `config/tools/translators.py:arkime_export` read `params["expression"]` — *a key the model does not emit* — while its sibling `arkime_open` correctly read `filters`. Fixed in `fce34e5d`, whose message states plainly: *"The translator had never executed before M4-I1-06 wired up `ToolManifest.resolve()`."*
- `routes._build_action`'s `arkime:export` branch carried a duplicate of the same defect. Fixed in `b49ef308`.

And then the one that matters. Per `b38e4f35`: `arkime_export_pcap(expression="*")` sends `date=-1`, so an unconstrained expression means **the entire capture across all time**. Over 20 rehearsal runs of *"export the pcap for traffic from 10.0.0.1"*, **7 (35%)** reached the tool with `"*"`; for the scripted demo query it was **3/3**. Author-reported live: *"Since M4 made tool dispatch work, those calls ACTUALLY EXECUTED — only an incidental Arkime 401 prevented a full-capture export, and the graph still recorded `outcome: success`."*

The plan did flag `/confirm` as *"the highest-risk callsite … the surface where a HITL approval either executes a destructive tool or does not"* (`:110`) — but framed that risk entirely as **resume-mechanics correctness**. The actual risk was one level up: an operator approving at the HITL gate approves *the request they saw*, and a silently-widened expression converts a narrow approved export into a total one. `b38e4f35`'s fix is a fail-closed guard placed in the tool itself so every caller is covered.

A risk register that had asked "this is the first time in this system's history a destructive tool will actually execute — what has never been validated on that path?" would have (a) demanded the rehearsal as an explicit pre-close gate rather than a deferral, and (b) plausibly scoped the fail-closed guard as in-iteration work rather than post-hoc fallout. This is the sharpest finding in the review and the one most worth carrying into future defect-remediation planning: **repairing an inert code path is a risk-increasing change, and its risk analysis must be run forward as well as backward.**

### F9 (minor) — Stale "~300 green tests" figure

`:25` and `:54` both cite "~300 green tests". Reviewer-verified: the suite immediately pre-M4 was **1548 passed / 18 skipped / 1 xfailed** (author-reported in `ecbddbef`: *"was 1548/18/1"*). "~300" is the M2-era number (M2's milestone review records 278/278). The error runs *against* the plan's own argument — 1548 green tests missing a total-inertness defect is a far more damning statistic than 300 — so nothing downstream is affected. But a load-bearing rhetorical claim carrying a 5× stale figure is a factual error in a document whose value rests on being checkable.

## Effort Assessment

Header estimate: `≈20h (≈2.5d) — 2×S + 3×M`.

Actuals are **not recoverable** from this repository. The five commits are timestamped `07-20 00:54` through `07-20 01:40` — a 46-minute span that reflects agent-assisted commit cadence, not human effort, and does not bound the session. No effort record exists in the tree. Recommendation 7 of M3's milestone review ("Track actual vs estimated effort at each iteration close") was not honored for M4 and cannot now be honored retroactively.

What *can* be said: the plan sized five issues at ~20h and six issues shipped, one of them (M4-I1-06) unsized and comparable in diff weight to the async work; plus 24 unbudgeted test conversions (F3); plus three unbudgeted downstream fix commits (F8). The `≈20h` figure should be treated as **not calibratable** and explicitly not carried forward as a data point.

## Issue Quality

Assessed as written, pre-execution:

- **M4-I1-01** (pagination twin) — clean. Correctly identified as innermost layer, correctly ordered first, drift risk named at `:80`. Shipped as specified.
- **M4-I1-02** (audit twin) — the strongest issue body. Enumerates the contract to preserve item by item (`InjectedState` handling, `compose_injected_schema`, `_redact_params`, `AuditEntry` shape, the never-both-`Command`-and-`raise` M2 rule, the `_audit_wrapped` sentinel). The "S (4h) — small diff, high care" framing is honest about where the risk is.
- **M4-I1-03** (async executor) — good contract enumeration; the "confirm rather than assume" clause (S2) is its best feature. The `abuild_all_tools` swap that actually shipped under it was unforeseen but well within its stated remit.
- **M4-I1-04** (route callsites) — **the weakest issue in the file.** Its scope statement is wrong by 2× (F1), its title and description both hard-code "five", and it is the issue where the missing MCP surface belonged. Its per-callsite treatment ("The five are **not** homogeneous and each must be handled on its own terms") is exactly the right instinct applied to an incomplete list. The `/confirm`-remains-undrained note is correct and non-obvious.
- **M4-I1-05** (gate) — excellent; see S1.
- **M4-I1-06** — **absent.** See F2.

## Dependency Analysis

The declared chain is a strict serial line, reviewer-verified from the `Blocks:` / `Blocked by:` fields:

```
M4-I1-01 → M4-I1-02 → M4-I1-03 → M4-I1-04 → M4-I1-05
```

No cycles, no missing edges, no orphans, and the ordering is correct on the merits (composition order of `audit_wrap(paginate(tool))`, then the node, then the drivers, then the gate). Zero parallelism, which the sizing-rationale does not remark on but which is inherent to the layer-by-layer decomposition and appropriate for a solo executor.

The retro-numbered M4-I1-06 has no declared position. On the evidence it belongs between M4-I1-03 and M4-I1-05 — it is a change *inside* `_tool_executor` (`ecbddbef` places `_resolve_service_tool` at `graph.py:276`, called at `:493`, deliberately after `enforce_allowlist` and `detect_destructive` so that manifest.yml's UI-name-keyed `destructive: true` still gates HITL). That ordering constraint is subtle, correct, and was reasoned out during execution with no planning-time input.

## Sizing Assessment

- **Issue count:** 5 planned (6 shipped). Below the 6–10 target band as planned; at the floor as shipped. The `sizing-rationale` (`:7-19`) explicitly justifies the count by the composition-order decomposition and pre-empts the merge objection ("Merging them would produce a single untestable 'make it async' commit spanning four files and five route callsites"). **Reasoning is sound; the underlying fact it rests on is wrong** (four files / five callsites → six files / ten callsites).
- **Granularity outliers:** two S (M4-I1-01, M4-I1-02), both justified inline as mechanical-once-shaped. Reasonable.
- **Vertical slicing:** PASS. "the outcome is that the agent can actually execute a tool" is a genuine outcome, not a task list. Best sentence in the frontmatter.
- **Noun test:** PASS.
- **`sizing-rationale:` disposition:** **plausible as reasoning, materially inaccurate as fact.** It is now also stale in a second way — it opens "Five issues, ~20h" and six issues shipped.

## Label Compliance

**FAIL** — three undeclared labels (`defect`, `middleware`, `api`). See F5. This is the first label-compliance failure across M1–M4; M2 and M3 both cleared clean.

## Issue ID Integrity

M4-I1-01 through M4-I1-05: sequential, no gaps, no collisions, format-correct per `M<X>-I<N>-<seq>`. M4-I1-06 was assigned retroactively in `ecbddbef`'s commit subject (`M4-I1-01..04,06`) and correctly continues the sequence without collision — but it does not exist in the iteration file, so the file and the commit history disagree about the iteration's contents. **PASS on format, FAIL on plan/history correspondence.**

## OQ Bidirectional Linkage Check

All five issues carry `Open Questions: —`. `open-questions/index.md` shows no OQ scoped to M4, and `Prerequisites` (`:68`) asserts "No open OQs" with a substantive justification (the (a)-vs-(b) question from `audit.py:60-68` is settled — (b) shipped as `prop-grounding-0709/P5.2`, (a) is this iteration, and they are complementary rather than alternatives). Reviewer-verified: no `OQ-NNN-` token appears in the iteration file.

**Linkage check: PASS.** Zero OQs referenced; nothing to cross-verify. The cross-initiative note at `:121` (notify `prop-grounding-0709` on green; OQ-007's runtime mirror unblocks here) is the correct handling of the one genuine cross-tree dependency, and gate item (e) is what discharges it.

## Documentation References (v1.1+)

- **Iteration-level preamble present:** **NO.** No `## Documentation references consulted during planning` section exists (F6).
- **Reference inventory:** ~20 inline `file:line` citations distributed through issue bodies, plus one commit SHA (`9efaf069`, verified) and one cross-initiative doc path (`prop-grounding-0709-.../M3-observe/phase-3-runbook.md`, verified to exist).
- **SHA-anchor drift check:** **N/A — no SHA base is declared** (F4). Reconstructing `ba15217f` as the planning-time HEAD from the milestone-index date, 16/16 spot-checked anchors are byte-exact.
- **Missing standard references:** no external LangGraph citation for the load-bearing claim at `:94` that "LangGraph supports async node callables; a graph containing one must be driven with `ainvoke`." M2 and M3 both cited external LangGraph docs with retrieval dates for equivalent claims. The claim is correct, but it is the load-bearing framework assumption of the entire milestone and it is uncited.
- **Verdict:** **soft-fail.** The evidence block at `:30-63` is genuinely excellent — a live repro transcript, a five-link causal chain with per-link anchors, and a blast-radius statement — and is worth more than a reference list would have been. But the absent SHA base and the uncited framework claim are both regressions against this tree's established standard.

## Recommendations

Retrospective, so these are record-corrections and forward-carries rather than pre-execution gates.

1. **(Record correction, required)** Add M4-I1-06 to the iteration file as a scoped issue with description, labels, effort, and its dependency position (between M4-I1-03 and M4-I1-05, with the "resolve *after* `enforce_allowlist` / `detect_destructive`" rationale preserved — that constraint is load-bearing for HITL and currently exists only in a commit message). Update the `sizing-rationale` opener from "Five issues" to six.

2. **(Record correction, required)** Correct the callsite count in all five places it appears (`:15`, `:25`, `:50`, `:102`, `:104`) from five to ten, with the file-by-file table. The same error is duplicated at `milestone-index.md:27` and must be fixed there too.

3. **(Record correction, required)** Declare `defect` and `middleware` in `labels.md` with meanings; retag M4-I1-04's `api` → `flask-api`, or split it if the label is meant to span the MCP and harness surfaces.

4. **(Record correction)** Fix the "~300 green tests" figure at `:25` and `:54` to the verified 1548 (F9).

5. **(Record correction)** Move the live-Phase-3-run requirement out of "Deferred / explicitly out of scope" into a new `## Iteration completion criteria` section, where a mandatory close gate belongs (F6/F7). Record there what the run actually produced: three fix commits, one of them a safety fix.

6. **(Forward-carry, highest value)** **Add a forward-facing risk question to the defect-remediation planning pattern:** *"What becomes reachable, and therefore newly dangerous, when this defect is fixed? What code on the newly-live path has never executed in production?"* F8 is the concrete cost of not asking it. For M4 the honest answer was "a destructive PCAP export whose argument construction has never run" — and that answer, written at planning time, produces the fail-closed guard as in-scope work rather than as post-rehearsal fallout.

7. **(Forward-carry)** **Census graph/tool driver surfaces repo-wide, never per-file.** A single `git grep` was the entire cost of F1. Any future "convert all callsites of X" issue should carry the grep command and its output inline as the scope statement.

8. **(Forward-carry)** **When converting a sync seam to async, explicitly budget the test-side caller conversion as its own line item**, and state the technique (wrap the driver vs. convert the test). F3 plus the recorded prior incident of seven silently-non-running async tests makes this a standing hazard in this codebase, not a one-off.

9. **(Forward-carry)** **Add "assertions that would invert if the defect were fixed" to the blind-spot checklist.** The plan's three-mask analysis (`:54-57`) is a good instrument that missed a fourth species — two tests green *because* dispatch was broken. That species is a reliable tell for a second, silent defect on the same path, and finding it here would very likely have surfaced M4-I1-06 at planning time.

10. **(Hygiene)** Restore SHA anchoring for any future milestone in this tree; `ba15217f` is the correct retroactive base for M4.

---

**Verdict: `pass-with-concerns`** — retrospective. The plan's technical thesis was correct, its anchors were byte-exact, and its acceptance-gate specification was rigorous enough to catch a bad draft of itself; the milestone's shipped outcome is sound. But the plan undercounted its own migration surface by 2×, missed a co-equal defect amounting to roughly half of what shipped, left a mass test conversion unbudgeted, and ran its risk analysis in one direction only — letting a safety defect reach a live rehearsal. Each of those is a finding a pre-execution review would plausibly have caught, and this document is the evidence that skipping the mandatory gate at `AGENTS.md:50-55` had a real, itemizable cost.
