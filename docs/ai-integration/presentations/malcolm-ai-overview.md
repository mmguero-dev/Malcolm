---
marp: true
theme: default
paginate: true
---

<!-- _paginate: false -->

# Malcolm AI Assistant

### A natural-language analyst assistant for network-security investigation

**Status:** working system on a development branch
**Audience:** program / stakeholder overview
**Date:** 2026-07-20

---

## The problem we set out to solve

Malcolm is a network-security analysis platform. To get an answer out of it, an analyst has to know **how to ask**.

- Malcolm exposes **five different query syntaxes** across its interfaces — Lucene, DQL, PPL, SQL, and Arkime expressions.
- The right syntax depends on which screen you are on.
- There are **hundreds of indexed fields** across Zeek, Suricata, and Arkime, with different names in different tools.

> Our own internal research called query-syntax fragmentation *"Malcolm's primary barrier to entry"* and the field-naming problem *"the single biggest barrier to Malcolm adoption."*

The expertise gap is not in the analysis. It is in the typing.

---

## What we built

An assistant that lets an analyst ask in plain English, and lands them on the right screen with the right filters already applied.

**"show me DNS traffic from 10.0.0.1 in the last day"**
→ opens the DNS dashboard, filtered to that host, over that time range.

Two ways to reach it:

1. **A chat panel** available on every Malcolm page.
2. **A programmatic interface** so external security tooling can query Malcolm directly.<sup>1</sup>

The assistant *navigates and filters*. It does not invent charts, and it does not replace the analyst's judgment.

<sub>1. Model Context Protocol — an open standard for connecting external AI tooling to a data source.</sub>

---

## What it can do today

| Capability | What the analyst gets |
|---|---|
| **Search** | Ask across sessions, alerts, protocols, and file scans in plain language |
| **Open** | Jump to the right dashboard by topic — DNS, HTTP, SSH, connections, alerts |
| **Filter** | Narrow the current view, or change the time range, by describing it |
| **Pivot** | Carry the current investigation across to another tool, filters intact |
| **Export** | Pull the packet capture for a set of traffic *(requires approval)* |
| **Asset lookup** | "Who owns this IP?" — answered from the asset inventory |

Behind these sit **61 dashboards** the assistant knows how to reach, and **34 individual capabilities** it can call at runtime.

Five guided multi-step investigation workflows are also defined — these are built but **not yet demonstrated end-to-end against real data.**

---

## What a real request looked like — verified today

**Analyst types:** *"export the pcap for traffic from 10.0.0.1"*

1. The request is understood and matched to the packet-capture export action.
2. Export is classified **destructive** — so the system **stops and asks for a human decision**. Nothing has run yet.
3. An operator approves.
4. The export executes with the correct filter: `ip.src == 10.0.0.1`

Every step above was observed end-to-end on the live stack on 2026-07-20 — including the deny path, and the correct rejection of a duplicate approval.

---

## Headline feature #1 — it will not act without a human

This is the part that matters most for a security product.

- Actions are marked **destructive in configuration**, not buried in code. Today that is **packet-capture export** and **payload hunts** — both expensive or sensitive.
- When the assistant selects one, the system **pauses and holds its state**. It cannot proceed on its own.
- A human must explicitly **approve, deny, or modify the parameters**.
- The paused state is durable — it survives a process restart, and any authorized operator can resolve it.
- **Denials are recorded too.** A refused action is as auditable as an approved one.

Adding a new action to the approval list is a configuration change, not a code change.

> **Why the human sees the parameters, not just the action name:** an interim bug this week could have caused an approved export to match *all* traffic instead of the requested host. It was caught and fixed — but an operator reviewing the actual filter would have caught it too.

---

## Headline feature #2 — everything is written down

**Every tool the assistant invokes produces an audit record**, written to Malcolm's own datastore.

Each record carries: what was run, with what parameters, on which screen, what the outcome was, how long it took, and — where relevant — **the human approval decision**.<sup>*</sup>

<sub>* The record has a field for *which model* answered, but it is currently populated only when a routing attempt failed — on a clean run it is empty. Listed under Risks.</sub>

- The analyst's raw question is **not** stored; only a one-way hash of it.
- Records land in Malcolm's existing search index, so they are queryable with the tools operators already use.

Two purpose-built operator dashboards ship with the system for reviewing this activity.

---

## Headline feature #3 — every request is traced

Separately from the audit trail, each request emits a full **execution trace** — a step-by-step record of how the assistant reached its decision.

- Roughly a dozen trace steps per request.
- Viewable in Malcolm's existing Observability screens; no new product to deploy.
- Written in a standard tracing format, so it can be exported to external observability tooling later without re-indexing.

**Why this matters:** when the assistant gets something wrong, we can show *exactly* where it went wrong — rather than shrugging at a black box.

---

## It runs on your hardware

The model that interprets analyst questions runs **locally**, on the same infrastructure as Malcolm.

- The deployed stack uses a local **Phi-4 14B** model served by Ollama.<sup>2</sup>
- Its automatic backup model is **also local** — no request silently escapes to the internet.
- **Analyst queries do not leave the network.**

Cloud models (Claude, OpenAI) are supported as a **deliberate opt-in** for customers who want them — they require an operator to configure an API key, and are inert without one.

Designed air-gapped-first, for the government and critical-infrastructure users Malcolm serves.

<sub>2. Model card `phi4-q4_K_M`; selected via the stack's deployment configuration.</sub>

---

## We measured before we picked

The default model was not chosen by reputation. We built a routing benchmark and ran it.

- **27 models** evaluated, across a size range and multiple compression levels.
- **160+ benchmark runs** recorded, and kept — results are stored and queryable, not summarized away.

The selected model scored **13 of 14** on that internal routing benchmark, with **zero run-to-run variation across six repeat runs**, at roughly **one second** per decision. It replaced a previous default that scored 9 of 14.

<sub>This is our own 14-question benchmark, not an industry-standard eval. It measures "did it pick the right tool and parameters," not general intelligence.</sub>

---

## Engineering quality

- **1,582 automated tests passing.**
- Test coverage includes the approval round-trip, the paused-state-survives-restart case, all five investigation workflows, and the backup-model chain.
- The full stack — **28 containers** — runs and the assistant is functionally complete.

**And an honest note:** those tests did not catch everything. A defect that made the assistant unable to execute *any* tool survived a green test suite, because every test invoked tools directly and bypassed the real dispatch path. A live run found it in an afternoon.

> The lesson we took: *a seam that is always mocked under test is a seam that is never tested.* We now require live verification, not just green tests.

---

## Current state — verified vs. pending

**Verified working on the live stack:**
- Natural-language routing to dashboards, sessions, filters, and asset lookups
- The human-approval gate — approve, deny, and duplicate-approval paths
- Audit records and execution traces landing in Malcolm's datastore

**Built, but not yet proven end-to-end:**
- The **external-tool interface** — it now starts and loads, but its dispatch path has not been exercised under test
- The five **multi-step investigation workflows**
- Chat-panel interactions, which need a human at a browser to confirm

**Not yet done:**
- **Demo recording is pending** — script written and dry-run, not yet recorded
- Several defects were fixed **this week**; that code is days old and the internal docs still lag it
- This lives on a **development branch**, not merged to Malcolm's mainline

---

## Risks and known gaps

| Risk | Assessment |
|---|---|
| **No approve/deny buttons in the chat panel yet** | The approval gate is fully functional, but today it is driven through the API. The analyst-facing UI is not built. **Highest-priority gap.** |
| **Routing is not fully deterministic** | Real issue, not a footnote. Common phrasings are reliable, but one tested phrasing routed correctly only **1 time in 6**. Acceptable for navigation — and it is precisely why destructive actions require a human. |
| **Docs lag the code by days** | Several internal docs still describe defects that were fixed this week. Reconcile before any external claim. |
| **Audit is off unless enabled** | Enabled in the deployed stack, but the shipping default is off. Should be flipped before any customer delivery. |
| **Audit does not record which model answered** | The field exists but is written only when a routing attempt *failed*, so on successful requests it is empty. For an auditable security product, "which model made this call" should always be recorded. Small fix, not yet made. |
| **Secret-scrubbing is shallow** | Credentials nested inside parameters could reach the audit index. Known, tracked, deliberately failing test in place. |
| **Recent code, thin field time** | Functionally complete, but not yet exercised by real analysts over weeks. |
| **One tool not natively integrated** | File-scanning results are reached indirectly rather than through a dedicated connector. |

---

## What's next

**Near term**
1. Complete the live verification run this week's tool-execution fix still requires, then record the demo.
2. Build the approve/deny UI into the chat panel — close the highest-priority gap.
3. Flip audit on by default; fix the secret-scrubbing gap.

**Then**
4. Put it in front of real analysts and measure whether it actually saves them time. *We have not measured this yet, and we should not claim it until we have.*
5. Improve routing reliability through systematic prompt optimization — work is already underway.
6. Decide on a path to merge into Malcolm's mainline.

---

## The case, in one slide

- Malcolm's hardest problem for new analysts is **query syntax**, not analysis. This directly attacks that.
- It is **safe by construction**: destructive actions cannot execute without an explicit human decision, and that gate is configuration-driven.
- It is **accountable**: every action audited, every request traced, denials recorded, all inside Malcolm's own datastore.
- It is **self-contained**: runs locally, air-gap-compatible, no cloud dependency and no new products to deploy.
- It is **measured**: the model was selected on benchmark evidence, and 1,582 tests guard the behavior.

**It is not yet a shipped product.** It is a working system on a development branch, with a demo pending, a known UI gap, and no field data yet.

---

<!-- _paginate: false -->

# Questions

**Deeper technical detail:** see `malcolm-ai-technical.md` in this directory.

**Full engineering record:** `docs/ai-integration/`
