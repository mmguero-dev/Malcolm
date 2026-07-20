---
title: "Milestone Review: M4 — Async Tool Execution (Retrospective)"
type: note
permalink: prop-langgraph-0513/planning/m4-async-tool-execution/review-milestone
tags: [planning-review, milestone-review, milestone-4, retrospective]
---

# Milestone Review: M4 — Async Tool Execution (Retrospective)

**Reviewed:** 2026-07-20
**Review type:** retrospective (post-execution) — M4 was scoped 2026-07-17 and executed 2026-07-20 without the mandatory review pass required by `AGENTS.md:50-55`. This review is that missing gate, run after the fact.
**Iteration review:** [I1 R1 (retrospective) = `pass-with-concerns`](review-iteration-1-async-tool-dispatch.md)
**Verdict:** ready

## Summary

This is a **retrospective** milestone review. It certifies the **shipped outcome**, not a permission to proceed — execution is already complete across five commits (`ecbddbef`, `581ac14f`, `fce34e5d`, `b49ef308`, `b38e4f35`). That distinction is load-bearing here, because the two things being judged diverge sharply.

**The shipped outcome is sound.** M4's goal — that `tool_executor` can dispatch the shipped tool set — is met and is defended by a mutation-verified acceptance gate that drives the real compiled graph and refuses the `.func`/`.coroutine` shortcut that hid the defect from 1548 green tests. The milestone additionally repaired a second, unplanned defect of comparable weight (`ToolManifest.resolve()` had zero callers, so no LLM-emitted tool name reached the audited registry), and its live Phase-3 run caught three downstream defects including a genuine safety defect — a fail-closed guard on unconstrained PCAP export.

**The plan was materially weaker than the outcome.** It undercounted the graph-driver migration surface by 2× (asserted five callsites in five separate places; there were ten, including two on the external MCP surface), never scoped the co-equal defect that constitutes roughly half the shipped change, left ~24 test-side driver conversions unbudgeted, filed its single most valuable requirement under "out of scope", and ran a one-directional blast-radius analysis that asked only what was broken and never what became newly *dangerous* once dispatch worked.

**Stated plainly: a pre-execution milestone review of this plan would have returned `needs-iteration-revision`.** The verdict is `ready` only because the review is retrospective and the executed artifact is verified-good. The gap between plan quality and outcome quality was closed by execution-time judgement — the executor's catch, not the plan's — and that is not a repeatable mechanism.

The OQ blocking gate clears without an override (zero OQs scoped to M4; `ready-with-override` would be a misuse of the term, which `AGENTS.md:70-72` reserves for a risk-acceptance override on an unresolved blocking OQ).

## Evidence Classes

Kept distinct throughout, per this initiative's convention and per `feedback_hermetic_test_blind_spots`:

- **Reviewer-verified (this pass):** commit diffs, `--stat`, and messages for all five commits; `git grep` censuses at `ba15217f` and at working-tree HEAD; 16 plan anchors read at `ba15217f`; `test_async_tool_dispatch_gate.py` audited line-by-line; `labels.md`, `AGENTS.md`, `milestone-index.md`, and `config/tools/catalog.py` opened.
- **Author-reported HERMETIC:** suite counts (`1548/18/1` pre-M4 → `1594 passed / 18 skipped / 1 xfailed` at `b38e4f35`). Read from commit trailers; **not re-run** in this pass — this fork has no CI and no pytest in the api container.
- **Author-reported LIVE (rlyeh):** the 34-tool registry (and the 34→20 degradation the `abuild_all_tools` swap fixed), the full HITL export chain dispatching the correct expression, `tier_hit` populating, and the 20-run rehearsal producing the 35% unconstrained-export rate. Recorded in `ecbddbef` and `b38e4f35` commit bodies. **Not reviewer-reproducible.** These are categorically different claims from the hermetic suite and are the ones that carry M4's real weight — the whole premise of the milestone is that a green hermetic suite proved nothing here.

## Goal Coverage Analysis

The milestone goal (`milestone-index.md:27`): *"`tool_executor` can actually dispatch the shipped tool set: an async path through all three wrapper layers (`paginate` → `audit_wrap` → `_tool_executor`), the graph driven by `ainvoke` at the five `routes.py` callsites, and an acceptance gate that dispatches a real async tool **through the compiled graph**."*

| Goal clause | Planned issue | Shipped | Status |
|---|---|---|---|
| Async path through `paginate` | M4-I1-01 | `ecbddbef` — `_apaginated` awaiting `inner.ainvoke`, `coroutine=` twin | **met** |
| Async path through `audit_wrap` | M4-I1-02 | `ecbddbef` — `_awrapped`, option (a) named in `audit.py:60-68` | **met** |
| Async `_tool_executor` | M4-I1-03 | `ecbddbef` — `async def`, `await bound.ainvoke(...)`; plus the unforeseen `abuild_all_tools` swap | **met, exceeded** |
| Graph driven by `ainvoke` at "the five `routes.py` callsites" | M4-I1-04 | `ecbddbef` — **ten** callsites across five files | **met, and the goal statement itself is wrong** |
| Acceptance gate through the compiled graph | M4-I1-05 | `581ac14f` — 408 lines, 7 tests, mutation-verified | **met** |
| — (unscoped) | — | `ecbddbef` — M4-I1-06, `ToolManifest.resolve()` wiring | **shipped outside the goal** |
| — (unscoped) | — | `fce34e5d`, `b49ef308`, `b38e4f35` — live-run fallout | **shipped outside the goal** |

Two coverage defects, in opposite directions:

**The goal statement is itself inaccurate.** "the five `routes.py` callsites" appears in the milestone goal at `milestone-index.md:27` and is repeated five times inside the iteration file (`:15`, `:25`, `:50`, `:102`, `:104`). Reviewer-verified via `git grep` at `ba15217f`, there were ten: `routes.py:351/687/987/1028/1340`, `mcp/malcolm_server.py:217/604`, `agent/tracing.py:808`, `tests/benchmark_models.py:524`, `tests/eval/runner.py:327`. The two MCP entries are substantive — M3-I1-05 shipped MCP `ask`/`workflow` as a first-class caller surface for external clients (Claude Desktop, Cursor), and shipping only the five routes would have left that surface, the one with no local test coverage, on the broken path.

**Roughly half of what shipped is outside the goal entirely.** M4-I1-06 is not a scope creep to be criticised — it is a *hard prerequisite* the goal decomposition missed. Reviewer-verified at `ba15217f`: `ToolManifest.resolve()` (`api/project/ai/config/tools/catalog.py:69`) had zero callers repo-wide, and `graph.py:414` read `bound = by_name.get(enforced.tool)` with no translation. The LLM emits UI-level names (`arkime:export`, `netbox:search`, `opensearch_dashboards:filter`); the registry is keyed by `@tool` names (`arkime:export_pcap`, `netbox:lookup_device`, `opensearch:search`). Had M4 shipped its goal exactly as written, the async fix would have been complete and correct, the gate would have passed, 1594 tests would have been green — **and no real user query would have executed anything.** The milestone's stated goal was insufficient to achieve the milestone's stated outcome.

**Coverage verdict: goal met in substance, but the goal as written was both inaccurate (2× callsite undercount) and incomplete (missing a hard prerequisite). Both errors are recorded in `milestone-index.md` and must be corrected there.**

## Iteration Sequencing

One iteration. Below the SOP's 2–5 iteration target band, and the milestone-index does not carry a rationale for it.

Assessed on the merits, **the single-iteration structure is correct**: M4 is defect remediation of a single composed call chain, its five planned issues form a strict serial line following composition order (`M4-I1-01 → -02 → -03 → -04 → -05`, reviewer-verified from the `Blocks:`/`Blocked by:` fields), and there is no second cohesive outcome to split off. Splitting it would have produced an iteration boundary in the middle of one wrapper stack.

However, execution surfaced a boundary the plan did not see. What shipped decomposes naturally into **two** outcomes:

1. **Make dispatch work** — M4-I1-01..04 + M4-I1-06 + the gate (`ecbddbef`, `581ac14f`).
2. **Make the newly-live path correct and safe** — the three downstream fixes (`fce34e5d`, `b49ef308`, `b38e4f35`), all found by the live run, all on code that had never executed before outcome 1 landed.

Outcome 2 is a real vertical slice with its own acceptance surface, and it was not merely unplanned but *unanticipated in kind* (see Restructuring Signal below). This does not retroactively require restructuring — outcome 2's existence was only discoverable after outcome 1 shipped — but it is the correct shape for the record and for any future defect-remediation milestone in this tree.

## Cross-Iteration Dependencies

N/A — single iteration. Cross-**initiative** dependencies are the substantive ones here and are handled well:

| Edge | Contract | Status |
|---|---|---|
| `prop-grounding-0709` M3 Phase-3 → M4 | The defect's discovery; addendum at `M3-observe/phase-3-runbook.md`, commit `9efaf069` | **Verified** — SHA exists, is the Phase-3 addendum, and the runbook file is present |
| M4 → `prop-grounding-0709` OQ-007 | `tier_hit` recorded there as structurally unpopulatable; M4 gate item (e) is what changes that | **Discharged** — `test_e_grounding_dispatch_populates_tier_hit` at `test_async_tool_dispatch_gate.py:365`, driving `compile_graph`/`ainvoke`. Iteration file `:121` correctly requires notifying the sibling tree on green |
| `prop-grounding-0709` P5.2 (telemetry drain) → M4 | Option (b) from `audit.py:60-68` already shipped; M4 is option (a); complementary not alternative | **Verified** — reasoning stated at iteration `:52` and `:68`, and the `AuditEntry`-shape-parity requirement at `:90` protects the drain's projection |
| M3-I1-06 telemetry drain ↔ M4-I1-04 | `_drain_telemetry` (`routes.py:145`) must keep firing exactly once per thread; `/confirm` deliberately undrained | **Verified as specified** at iteration `:104`; correct and non-obvious |

The cross-initiative handling is the strongest structural aspect of this milestone. The dependency was correctly identified as bidirectional, the discharging assertion was designed into the gate rather than bolted on, and the notify-on-green obligation was written down.

## Iteration Review Summary

### Iteration 1 — async-tool-dispatch (retrospective verdict: `pass-with-concerns`, R1)

**What the plan got right (6):**

- **S1** — The acceptance-gate spec (`:112-121`) forbids `.func`/`.coroutine`/directly-constructed tools *by name*, enumerates coverage (a)–(e), and demands mutation verification with a stated criterion ("a gate that cannot reproduce the original defect is not a gate"). Reviewer-verified in `test_async_tool_dispatch_gate.py`: 7 tests, all via `compile_graph(MemorySaver())` + `graph.ainvoke`; `.func`/`.coroutine` appear only in an inverted precondition at `:88-89`. **The mutation demand paid directly** — `581ac14f` records an earlier draft that patched the registry builder and failed mutation 3 on the patch target rather than the property, "a gate that looked green for the wrong reason." The plan's own clause caught a bad gate.
- **S2** — M4-I1-03's "confirm rather than assume" instruction (`:94`) is what surfaced the unforeseen `abuild_all_tools` defect (sync builder refuses to run in a live loop; registry silently degraded 34 → 20 tools, dropping all 14 MCP tools).
- **S3** — Twin-drift named as *silent corruption* of the telemetry projection (`:80`, `:90`) and mitigated exactly as prescribed (shared body for everything shaping an `AuditEntry`).
- **S4** — The `audit.py:60-68` docstring-staleness instruction (`:90`), with the "planned-but-described-as-present" hazard named.
- **S5** — HITL pause-point framed as a safety property, not a refactor detail (`:100`); discharged by gate item (d).
- **S6** — **16/16 spot-checked anchors byte-exact** at `ba15217f`. Notable given this tree's recorded anchor-rot history.

**Findings (9):**

| # | Sev | Finding |
|---|---|---|
| F1 | major | Graph-driver census wrong by 2× — five asserted (`:15`,`:25`,`:50`,`:102`,`:104`), ten actual. The 2 MCP callsites are substantive. Method was a per-file grep presented as an exhaustive census. |
| F2 | major | M4-I1-06 never scoped/sized/reviewed, ~half the shipped diff. The causal chain (`:44-52`) reasoned backward from a stack trace, so it found every link that *raises* and was structurally blind to a defect that produces a silent `outcome=skipped`. Related: the plan's three-mask blind-spot analysis (`:54-57`) missed a fourth species — two tests green *because* dispatch was broken. |
| F8 | major | Blast-radius analysis (`:59-63`) one-directional. Never asked what becomes newly *dangerous* when an inert destructive path goes live. Cost: a safety defect reached live rehearsal (see below). |
| F3 | moderate | ~24 test-side driver conversions across 19 test functions unbudgeted. Survived only via the cheap technique (`asyncio.run(app.ainvoke(...))` inside still-sync tests; `async def test` count = 0 in all five converted files). |
| F4 | moderate | Zero SHA anchoring — M2 anchored at `5284be80`, M3 at `c639e740`; M4 declares no base. Accurate but unfalsifiably so. |
| F5 | moderate | Three undeclared labels: `defect`, `middleware`, `api` (the last colliding with the declared `flask-api`). First label-compliance failure in M1–M4. |
| F7 | structural | The live-Phase-3-run requirement — described in its own text as "required before this milestone is closed" — was filed under **"Deferred / explicitly out of scope"** (`:127`). Right call, wrong section; a mandatory close gate placed in the section a reader is told to skip. |
| F6 | minor | Missing `## Iteration completion criteria` (also `## Documentation references` and `## Proposal anchors`). Interacts with F7 — the requirement had no structurally correct home to live in. |
| F9 | minor | "~300 green tests" (`:25`, `:54`) is the M2-era figure; actual pre-M4 suite was 1548/18/1. Error runs *against* the plan's own argument. |

**Outstanding for milestone review:** F1, F2, F5 and the `milestone-index.md:27` goal-statement error are **record corrections that remain open** — the plan and the commit history currently disagree about what M4 contains. Carried into Recommendations 1–4 below.

## Cumulative Effort Assessment

| Iteration | Issues planned | Issues shipped | Effort range (header) | Actual |
|---|---|---|---|---|
| I1 — async-tool-dispatch | 5 (2 S, 3 M) | 6 + 3 downstream fix commits | ≈20h (≈2.5d) | **not recoverable** |

Actuals cannot be recovered. The five commits span `07-20 00:54` → `07-20 01:40`, which reflects agent-assisted commit cadence rather than human effort and does not bound the session. No effort record exists in the tree.

M3's milestone review, Recommendation 7, required: *"Track actual vs estimated effort at each iteration close."* **That was not honored for M4 and cannot now be honored retroactively.** This is the second-order cost of skipping the review gate: the calibration loop that M2 and M3 both fed has no M4 data point.

What can be said directionally: ≈20h was scoped for five issues; six shipped, one of them unsized and comparable in diff weight to the async work; plus ~24 unbudgeted test conversions; plus three unbudgeted downstream fix commits. **The ≈20h figure should be marked not-calibratable and explicitly excluded from forward sizing.**

## Open-Question Blocking Status

Per Dimension 6 (MANDATORY GATE):

| OQ | Status | `blocks-milestones` | `blocks-issues` | Override needed? | Disposition |
|---|---|---|---|---|---|
| — | — | — | — | — | **No OQ is scoped to M4.** |

Reviewer-verified: all five issues carry `Open Questions: —`; no `OQ-NNN-` token appears anywhere in the iteration file; `open-questions/index.md` scopes no OQ to M4. The `Prerequisites` section (`:68`) asserts "No open OQs" with substantive justification — the one design question that could have been an OQ ("(a) async wrapper or (b) graph-end drain?", posed in `audit.py:60-68`) is correctly analysed as **already settled**: (b) shipped as `prop-grounding-0709/P5.2`, (a) is required for execution and is this milestone, and they are complementary rather than alternatives. That is the right disposition and it is reasoned, not asserted.

**Gate result: CLEARS.** No blocking OQs in `open` or `investigating`. No `risk-acceptance-log.md` needed, and the file correctly does not exist. **The verdict floor is `ready`, not `ready-with-override`** — the latter is reserved by `AGENTS.md:70-72` for a risk-acceptance override on an unresolved blocking OQ, which is not the situation here. Using it to signal "the plan had defects" would misuse the term.

Cross-initiative: `prop-grounding-0709`'s **OQ-007 is unblocked** by this milestone. Gate item (e) is the discharging assertion and it is committed. The sibling tree's Phase-3 sign-off records `tier_hit` as structurally unpopulatable; that record is now superseded and the iteration file's notify-on-green obligation (`:121`) should be executed if it has not been.

## Integration Points

### Inbound (M3 → M4)

| Handoff | M3 ships | M4 consumes | Status |
|---|---|---|---|
| `audit_wrap(paginate(tool))` composed stack | M2-I1-04/05, carried through M3 | M4-I1-01, M4-I1-02 | **Well-defined** — M4 repairs the composition without changing its shape |
| `_tool_executor` real body + its docstring contract (`graph.py:274-300`) | M3-I1-01 | M4-I1-03 | **Well-defined** — the contract is enumerated item-by-item at iteration `:94` (no-stash no-op, `enforce_allowlist` re-application, newest-first stash walk, envelope shape, `pending_confirmation` clearing, `Command` vs dict returns) |
| Five Flask route callsites | M3-I1-03/04 | M4-I1-04 | **Underspecified** — see F1; the real inbound surface was ten across five files |
| MCP `ask`/`workflow` graph drivers | M3-I1-05 | *(unlisted)* | **MISSED at planning time** — `malcolm_server.py:217/604`. Caught at execution |
| `_drain_telemetry` once-per-thread policy; `/confirm` undrained | M3-I1-06 / `prop-grounding-0709` P5.2 | M4-I1-04 | **Well-defined** — preserved as specified |
| `build_all_tools` / `abuild_all_tools` twin precedent | M2-I1-05 | M4-I1-01/02 naming convention | **Well-defined** — cited at `:67`; and the swap to `abuild_all_tools` proved load-bearing beyond the naming point |
| `ToolManifest.resolve()` + `manifest.yml` `service_tool:` field | M1/M2 config layer | *(unlisted)* | **MISSED at planning time** — zero callers, reviewer-verified. Caught at execution as M4-I1-06 |

Two of seven inbound handoffs were missed. Both are on the same axis: the plan enumerated the surfaces that *raise* and not the surfaces that *silently do nothing*.

### Outbound (M4 → production / downstream)

| Handoff | M4 ships | Consumed by | Locatability |
|---|---|---|---|
| Async dispatch through the full wrapper stack | `ecbddbef` — `pagination.py`, `audit.py`, `graph.py` | every tool-executing path | **Locatable** — three named `coroutine=` twins |
| UI-name → registry translation | `ecbddbef` — `_resolve_service_tool` (`graph.py:276`, called `:493`) | every LLM-emitted tool name | **Locatable**, with the HITL-ordering constraint (resolve *after* `enforce_allowlist`/`detect_destructive`, because `manifest.yml` keys `destructive: true` by UI name) documented **only in the commit message** — see Recommendation 1 |
| 34-tool registry inside async nodes | `ecbddbef` — `abuild_all_tools` swap | MCP tool availability at runtime | **Locatable**; the 34 count is author-reported LIVE, not reviewer-reproducible |
| Composed-stack acceptance gate + reusable fixture | `581ac14f` — `test_async_tool_dispatch_gate.py` | future tests needing real dispatch | **Locatable** — and the iteration file (`:120`) explicitly asked for the setup to be reusable, which it is |
| `tier_hit` runtime population | `581ac14f` gate item (e) | `prop-grounding-0709` OQ-007, tier panels, corpus-fitness loop | **Locatable** — closes a cross-initiative claim recorded as impossible |
| Fail-closed guard on unconstrained PCAP export | `b38e4f35` — guard in `arkime_export_pcap` itself | agent, MCP, `/execute` — every caller | **Locatable**; placement in the tool rather than the translator is the correct choice and is reasoned in the commit |
| Filter-shape normalization | `fce34e5d`, `b49ef308`, `b38e4f35` — `field_mappings.normalize_filters()`, `_filters_of`, `_parse_filter_string` | translators, `routes._build_action`, dashboard filter path | **Locatable** |

**No underspecified outbound handoffs.** Every one names a file, a function, or a committed test. The one gap is documentary, not structural: the HITL-ordering constraint on `_resolve_service_tool` is a subtle safety invariant that currently survives only in a commit body.

## Restructuring Signal

**No restructuring signal for M4 as executed** — but one genuine structural finding that belongs to the *planning pattern*, not to this milestone's shape.

M4 is the first defect-remediation milestone in this tree (M1–M3 are feature milestones tracking proposal phases P1–P8). It was planned with the feature-milestone instrument: decompose the goal, size the issues, gate with a test. That instrument has a blind spot for defect remediation, and F8 is what the blind spot cost.

The finding, stated generally: **repairing an inert code path is a risk-increasing change.** The plan's blast-radius section (`:59-63`) runs the analysis backward — what is broken while the defect stands — and every item in it is correct and verified. It never runs it forward: *what becomes reachable, and therefore newly dangerous, the moment this is fixed? What code on the newly-live path has never executed in production?*

For M4 the honest answer was "a destructive PCAP export whose argument-construction path has never run." Reviewer-verified in the commit diffs, two latent defects sat on that path, unobservable for exactly as long as dispatch was broken:

- `translators.py:arkime_export` read `params["expression"]` — a key the model does not emit — while its sibling `arkime_open` correctly read `filters` (`fce34e5d`, whose message states: *"The translator had never executed before M4-I1-06 wired up `ToolManifest.resolve()`"*).
- `routes._build_action`'s `arkime:export` branch carried a duplicate of the same defect (`b49ef308`).

And the one that matters, per `b38e4f35`: `arkime_export_pcap(expression="*")` sends `date=-1`, so an unconstrained expression means **the entire capture across all time**. Over 20 rehearsal runs of *"export the pcap for traffic from 10.0.0.1"*, **7 (35%)** reached the tool with `"*"`; for the scripted demo query it was **3/3**. Author-reported LIVE: *"Since M4 made tool dispatch work, those calls ACTUALLY EXECUTED — only an incidental Arkime 401 prevented a full-capture export, and the graph still recorded `outcome: success`."*

The plan did flag `/confirm` as the highest-risk callsite (`:110`) — but framed the risk as *resume-mechanics correctness*. The actual risk was a level up, and it is a consent property: an operator approving at the HITL gate approves **the request they saw**, and a silently-widened expression converts a narrow approved export into a total one. `b38e4f35`'s guard is correctly placed in the tool so every caller is covered, and correctly *not* applied to search/open tools ("'show me everything' is a legitimate search, it is not a legitimate export").

Had the forward question been asked at planning time, the rehearsal becomes an explicit pre-close gate rather than a deferral, and the fail-closed guard plausibly becomes in-scope work rather than post-hoc fallout. **Verdict component: pass for M4's structure; the finding is carried forward as Recommendation 6.**

## Sizing Assessment

- **Iteration count:** 1 (target 2–5). **Below band, justified on the merits** (single composed call chain, strictly serial decomposition, no second cohesive outcome visible at planning time) — but the justification is not written down anywhere in `milestone-index.md`. **SOFT-FAIL on record; PASS on substance.**
- **Implied time-span:** ~2.5d planned. Well under any warn threshold. **PASS** — though see Effort Assessment; the figure is not calibratable.
- **Child-count balance:** N/A (single iteration).
- **100% rule at the milestone boundary:** **FAIL as planned, PASS as shipped.** The five planned issues do not cover the milestone's own stated outcome — M4-I1-06 is a hard prerequisite for "the agent can actually execute a tool" and is absent. The shipped set (six issues + three fixes) does cover it. This is the single most consequential sizing finding: the decomposition was internally consistent and externally incomplete.
- **Vertical slicing:** **PASS.** "the outcome is that the agent can actually execute a tool" (iteration `:19`) is a genuine outcome. The best sentence in the frontmatter.
- **`sizing-rationale:` disposition:** **plausible as reasoning, materially inaccurate as fact, and now stale.** Its merge-objection pre-emption ("a single untestable 'make it async' commit spanning four files and five route callsites") rests on counts that are both wrong (six files, ten callsites). It opens "Five issues, ~20h" and six issues shipped.
- **Label compliance:** **FAIL** — `defect`, `middleware`, `api` are all undeclared in `labels.md`, whose Notes section explicitly requires new labels to be documented there. First such failure across M1–M4.

## Documentation References Coverage (v1.1+)

- **Aggregate reference count:** ~20 inline `file:line` citations distributed through issue bodies, plus one commit SHA (`9efaf069`) and one cross-initiative doc path. Compare M2 (~53 anchored) and M3 (~28 distinct preamble references, 56 raw SHA citations). **M4's footprint is by far the thinnest in the initiative.**
- **`## Documentation references consulted during planning` section:** **ABSENT.** Present in every M1/M2/M3 iteration file.
- **SOP version:** `sop-version: 1.3` in the iteration frontmatter, matching `tracker-config.md`. **Matches: yes.**
- **SHA-anchor drift check:** **N/A — no SHA base declared.** Reconstructing `ba15217f` as the planning-time HEAD, **16/16 spot-checked anchors are byte-exact** (`graph.py:269/458/15/107/112`, `audit.py:704`, `pagination.py:271/304`, `routes.py:351/687/987/1028/1340/93/145`, `tools_registry.py:3`). `9efaf069` verified to exist and to be the Phase-3 addendum; the referenced `phase-3-runbook.md` verified present.
- **Subsystems touched without anchored doc reference:** the **LangGraph async-node contract itself**. The claim at iteration `:94` — *"LangGraph supports async node callables; a graph containing one must be driven with `ainvoke`"* — is the load-bearing framework assumption of the entire milestone and carries no external citation. M2 and M3 both cited external LangGraph docs with retrieval dates for equivalent claims. The claim is correct; it is simply uncited in a tree that cites.
- **Verdict:** **soft-fail.** The `:30-63` evidence block (live repro transcript, five-link causal chain with per-link anchors, blast-radius statement) is genuinely excellent and is worth more than a reference list would have been — it is the reason the plan's technical thesis was right. But the absent SHA base, the absent references section, and the uncited framework claim are three regressions against a standard M2's review called "the strongest in the initiative."

## Recommendations

Retrospective, so these split into **record corrections (required — the plan and history currently disagree)** and **forward-carries**.

### Record corrections — required

1. **Add M4-I1-06 to the iteration file** as a properly scoped issue: description, labels, effort, and its dependency position between M4-I1-03 and M4-I1-05. **Critically, migrate the HITL-ordering rationale out of the commit message and into the issue body** — that `_resolve_service_tool` must run *after* `enforce_allowlist` and `detect_destructive`, because `manifest.yml` keys `destructive: true` by UI name and resolving earlier would defeat the HITL gate. That is a safety invariant currently documented only in `ecbddbef`'s body, where the next person to touch the executor will not find it.

2. **Correct the callsite count everywhere it appears** — `milestone-index.md:27` (the milestone goal) and iteration `:15`, `:25`, `:50`, `:102`, `:104` — from five to ten, with the five-file table. The goal statement in the index is the canonical record of what M4 was for and it is currently wrong.

3. **Update `milestone-index.md:27`'s status field**, which still reads *"`ready` (scoped 2026-07-17; 1 iteration, 5 issues, unexecuted)"*. M4 is executed, with 6 issues plus 3 downstream fix commits. Add the single-iteration rationale while there.

4. **Declare `defect` and `middleware` in `labels.md`** with meanings — `defect` in particular, since M4 establishes post-hoc defect remediation as a milestone kind in this tree and future ones will want the label. Retag M4-I1-04's `api` → `flask-api`, or split the issue if the label was meant to span the Flask, MCP, and harness surfaces (which, per F1, it should have).

5. **Add an `## Iteration completion criteria` section** and move the live-Phase-3-run requirement into it from "Deferred / explicitly out of scope". Record what the run produced: three fix commits, one of them a safety fix. Also correct the "~300 green tests" figure to 1548.

### Forward-carries

6. **(Highest value)** **Add a forward-facing risk question to the defect-remediation planning pattern:** *"What becomes reachable, and therefore newly dangerous, when this defect is fixed? What code on the newly-live path has never executed in production?"* Run the blast radius in both directions. For M4 the answer was a destructive PCAP export with an unvalidated argument path, and asking it would have promoted the rehearsal to a pre-close gate and plausibly pulled the fail-closed guard into scope.

7. **Census driver surfaces repo-wide, never per-file.** A single `git grep` was the whole cost of the 2× undercount. Any "convert all callsites of X" issue should carry the grep command and its output inline as its scope statement.

8. **Budget test-side caller conversion explicitly** when converting a sync seam to async, and state the technique (wrap the driver vs. convert the test). Given `feedback_hermetic_test_blind_spots`'s recorded incident of seven async tests silently not running, a mass async test conversion is a standing hazard in this codebase.

9. **Add "assertions that would invert if the defect were fixed" to the blind-spot checklist.** The plan's three-mask analysis is a good instrument that missed a fourth species — two tests green *because* dispatch was broken. That species is a reliable tell for a second, silent defect on the same path.

10. **Restore SHA anchoring** for any future milestone in this tree; `ba15217f` is the correct retroactive base for M4.

11. **Propagate the M4 result to `prop-grounding-0709`.** Its M3 Phase-3 sign-off records `tier_hit` as structurally unpopulatable and OQ-007's runtime mirror as unclosable. Gate item (e) supersedes both. Execute the notify-on-green obligation at iteration `:121` if it has not been.

12. **Do not skip the review gate again.** This document is the itemized cost of skipping it once: a 2× scope error that shipped into the milestone goal, a hard prerequisite that went unscoped, an unbudgeted test migration, a lost effort-calibration data point, and a one-directional risk analysis that let a full-capture-export defect reach a live rehearsal. Every one is the kind of thing a reviewer catches in an hour.

---

**Final verdict: `ready`** — retrospective, and scoped to the **shipped outcome**, not to the plan.

M4's goal is met and defended by a real gate: `tool_executor` dispatches the shipped tool set, the acceptance test drives the compiled graph and refuses the shortcut that hid the defect from 1548 green tests, its mutation verification caught a bad draft of itself, and the live run caught three downstream defects including a genuine safety fix. The OQ gate clears without an override. Outbound handoffs are locatable, and the cross-initiative obligation to `prop-grounding-0709`'s OQ-007 is discharged by a committed assertion.

That verdict certifies the artifact. It does not certify the plan. **A pre-execution review of this same plan would have returned `needs-iteration-revision`** — the callsite census was wrong by 2× in five places including the milestone goal itself, a hard prerequisite constituting roughly half the shipped change was never scoped, the 100% rule failed at the milestone boundary as planned, three labels were undeclared, and the risk analysis ran in one direction only. The distance between plan quality and outcome quality was closed entirely by execution-time judgement. That is a good outcome and a bad mechanism, and the record should say so.
