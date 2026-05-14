# SOP auditability review — 2026-05-08

## Metadata

```yaml
type: sop-review
sop: new-idea-investigation
sop_version_reviewed: 0.1
review_focus: auditability
reviewer: agent claude-code-reviewer
model: claude-opus-4-7
created: 2026-05-08
```

## Verdict (TL;DR)

The SOP nails the *narrative* shape of an auditable workflow — phased gates, mandatory metadata, citations, slug-keyed artifact directories, and explicit hand-off contracts — but it falls short of the stated goal of being able to reconstruct "who/what produced this and why" months later. The metadata block (`SOP/README.md:44-57`) captures author and model but no agent dispatch context, no prompt provenance, no gate-decision record, and no version history beyond a `created`/`updated` pair that any author can silently overwrite. Phase gates are presented to the human (`phase-1-brainstorm.md:48-69`, `phase-2-research.md:119-144`, `phase-3-proposal.md:88-110`, `phase-4-implementation.md:100-121`) but the *outcome* of the gate — what was approved, by whom, on what date, with what feedback — is never durably written anywhere. Subagent dispatch in Phase 2 (`phase-2-research.md:39-46`) is the load-bearing parallelism step in the whole SOP and has zero structured trace. Park/abandonment is mentioned (`phase-1-brainstorm.md:67`, `phase-2-research.md:140`) without a schema. Informal grade: **B- on structure, D on auditability**. Most fixes are cheap — additive YAML fields and one new artifact type (gate-decision record). Worth a 0.1 → 0.2 bump after these are folded in, with a 1.0 reserved for the first end-to-end run that exercises them.

## Strengths

- **Per-artifact metadata is mandatory and enforced in templates** (`SOP/README.md:42-57`, `templates/research-note.md:11-22`, `templates/proposal.md:11-23`, `templates/implementation-guide.md:11-22`, `templates/spike-readme.md:15-25`). Hard to skip; that's good.
- **One investigation, one slug, one directory** (`new-idea-investigation/README.md:55-72`, `:124`) gives every artifact a stable home and makes grep-by-slug trivial.
- **Phase versioning policy is explicit** (`SOP/README.md:19-26`): minor vs. major bumps and the rule that artifacts retain the SOP version at production time. Good for reconstructing "what rules were in force when this was produced."
- **Citation discipline is required** (`phase-2-research.md:43`, `:148-152`; `phase-3-proposal.md:60-66`). Every claim → a file:line or URL. This is the SOP's strongest auditability lever already in place.
- **Spike immutability** (`phase-2-research.md:97-103`, `templates/spike-readme.md:7-9`): "snapshot, not maintained" is exactly the right primitive for evidence preservation.
- **Status enum on proposals** (`templates/proposal.md:17`, `proposals/README.md:56-65`) including `superseded`, `rejected`, `parked` — the vocabulary exists even if the bookkeeping doesn't.
- **Hand-off contracts** at the end of each phase (`phase-1-brainstorm.md:90-101`, `phase-2-research.md:172-184`, etc.) make it explicit what the next phase relies on. Auditors love checklists.
- **Proposal index** (`proposals/README.md:32-54`) gives a single "where is everything" entry point. Good seed for richer queries later.

## Gaps & proposed additions

### Gap 1 — Gate decisions are spoken, never written

**Severity:** critical
**Where it shows up:** `phase-1-brainstorm.md:48-69`, `phase-2-research.md:119-144`, `phase-3-proposal.md:88-110`, `phase-4-implementation.md:100-121`
**The gap:** Every phase ends with the agent presenting a gate block to the human and asking "approve / revise / park / reject". The *answer* is consumed by the agent in conversation and then evaporates. There is no durable record of: who approved, on what date, what specific block they approved, what feedback drove a revision, or how many revision cycles the gate took. Reading the artifact tree months later, you can see the artifact's *final* state but cannot tell whether it was approved on attempt 1 or attempt 4, what changed each round, or whether the human ever approved it at all (the proposal `status: approved` field in `templates/proposal.md:17` is the closest thing, but it's a single flag — no history, no signer, no feedback).
**Proposed addition:** A new artifact type, `gate-decisions.md`, one per investigation, appended to throughout the SOP run. Each gate produces an entry:

```yaml
- gate: phase-1
  presented_at: 2026-05-08T14:32:00Z
  presented_block_sha256: <hash of the gate block as shown to human>
  decision: approve | revise | park | reject
  decided_by: human <name>
  decided_at: 2026-05-08T14:35:00Z
  feedback: |
    <verbatim or close paraphrase of what the human said>
  next_action: proceed-to-phase-2 | re-run-phase-1 | stop
  attempt: 1   # bumps when the same gate is re-presented
```

File path: `proposals/prop-<slug>/gate-decisions.md`. Each phase doc gets a one-line obligation: "After the gate, append the decision record to `gate-decisions.md`." The proposal status flag stays, but the *history* lives in this file.
**Cost:** Low. One append per gate (4–8 entries per investigation). No new tooling.

### Gap 2 — No subagent dispatch ledger

**Severity:** critical
**Where it shows up:** `phase-2-research.md:39-46`, `:156-170`; secondary uses at `phase-3-proposal.md:80-86` (code-reviewer pass) and `phase-4-implementation.md:140` (optional code-reviewer pass).
**The gap:** Phase 2 dispatches multiple subagents in parallel — this is *the* structural feature the SOP relies on for breadth. Each note's `author: agent <agent_id>` (`templates/research-note.md:21`) is a dead reference: there's no record of what prompt produced that agent, what model it ran, how long it ran, what tools it called, what it cost, or even what the originating dispatch message looked like. If the proposal cites that note and the citation later turns out to be wrong, you cannot diagnose whether it was a bad prompt, a wrong subagent type, the wrong model, or a tool failure. The same failure mode applies to Phase 3 / Phase 4 code-reviewer dispatches.
**Proposed addition:** Two changes.

(a) Add a `dispatch:` block to the artifact metadata schema (`SOP/README.md:44-57`) for any artifact produced by a dispatched subagent:

```yaml
dispatch:
  parent_agent_id: <orchestrator-agent-id>
  parent_model: claude-opus-4-7
  subagent_type: general-purpose | search-specialist | security-auditor | code-reviewer | Explore
  prompt_sha256: <hash of the dispatch prompt>
  prompt_excerpt: |
    <first ~200 chars of the dispatch prompt, verbatim>
  dispatched_at: 2026-05-08T14:40:11Z
  completed_at: 2026-05-08T14:43:55Z
  duration_ms: 224000
  tools_used: [Read, Grep, WebFetch]
  tokens_in: 18234        # if available
  tokens_out: 2901
```

(b) A sibling file `proposals/prop-<slug>/dispatches/NN-<topic>.prompt.md` containing the *full* dispatch prompt, named to match the research note. Then `prompt_sha256` in the metadata is verifiable: hash the prompt file and compare. This solves both "what prompt produced this" and "tamper-evidence on the prompt itself."
**Cost:** Moderate. The orchestrator has to capture and write its own dispatch prompts. But this is the single biggest auditability win in the whole review — it converts the parallel-research step from a black box into a reproducible record.

### Gap 3 — No version history within an artifact

**Severity:** important
**Where it shows up:** `SOP/README.md:53-54` (only `created` / `updated`); throughout templates.
**The gap:** `updated: YYYY-MM-DD` is bumped silently. If a research note is revised after the Phase 2 gate (e.g. during Phase 3 the agent finds a bug in note 03 and fixes it), the gate record (Gap 1) and the artifact disagree, and there's no trail of *what* changed. Same for the proposal — Phase 3 itself is iterative ("revise — I want to change X" at `phase-3-proposal.md:104`) and each revision cycle is invisible after the fact. Git can recover diffs in principle, but the SOP shouldn't push readers into `git log -p` for routine "what changed at the gate" questions.
**Proposed addition:** Add a `revisions:` list to artifact metadata (append-only, never edited in place):

```yaml
revisions:
  - rev: 1
    date: 2026-05-08
    by: agent <id>
    model: claude-opus-4-7
    summary: "Initial draft"
    sha: <git-sha-after-this-rev>     # optional
  - rev: 2
    date: 2026-05-09
    by: agent <id>
    model: claude-opus-4-7
    summary: "Phase 3 gate feedback: clarify migration story; add air-gapped section"
    triggered_by: gate-decisions.md#phase-3-attempt-1
    sha: <git-sha-after-this-rev>
```

Templates should ship with `rev: 1` pre-filled. Rule: bumping a revision is mandatory whenever `updated` changes for any reason other than a typo. The `triggered_by:` field cross-links to the gate-decisions ledger so the chain idea→research→revision→re-gate is reconstructable.
**Cost:** Low to moderate. Adds ~5 lines per substantive edit. Mostly discipline.

### Gap 4 — Prompts and human↔LLM conversation are uncaptured

**Severity:** important
**Where it shows up:** Throughout. Phase 1 is *defined* as a conversation (`phase-1-brainstorm.md:14-32`), and the entire SOP runs as a conversation between human and orchestrator. None of it is recorded.
**The gap:** "Why did we choose X over Y?" — the answer often lives in a 30-message exchange that shaped the gate block, not in the gate block itself. The gate block is the *output* of a conversation, not the conversation. If the human pushed back three times on the slug, or asked "have you considered Z?" mid-Phase-2 and triggered an extra thread, that context is gone.
**Proposed addition:** A best-effort conversation log per phase: `proposals/prop-<slug>/transcripts/phase-N.md`. The orchestrator agent appends a *summary* (not a verbatim transcript — too much noise) at each phase boundary:

```markdown
## Phase 2 — conversation summary

- 14:30 — Human: "start research"
- 14:31 — Agent: dispatched threads A, B, C, F (rationale: BSD-3 license review needed for new dep)
- 14:55 — Human: "also run thread D — I want LangGraph vs hand-rolled side-by-side"
- 14:56 — Agent: dispatched additional thread D
- 15:20 — Agent: presented gate block
- 15:24 — Human: "approved"
```

Optional verbatim mode: if the harness exposes the raw transcript JSON, drop it next to the summary as `phase-N-raw.jsonl`. Don't require this — many environments won't have it — but allow it.
**Cost:** Moderate. Adds ~50–150 lines per phase. The agent has to summarize as it goes, which is not free. But it's the *only* artifact that captures the human's reasoning in real time, which is the hardest thing to reconstruct after the fact.

### Gap 5 — No structured park/abandonment record

**Severity:** important
**Where it shows up:** `phase-1-brainstorm.md:67`, `:87`; `phase-2-research.md:140`; `proposals/README.md:65` mentions `parked` as a status with no schema.
**The gap:** Park is treated as "write a one-paragraph note and stop" (`phase-1-brainstorm.md:87`). Abandonment is not mentioned at all. This conflicts with the goal that "failures, abandonments, and supersessions should be recorded as first-class events." Today, an investigation that dies in Phase 2 leaves an orphaned `research/` directory and no story.
**Proposed addition:** Add a `parked.md` / `abandoned.md` artifact convention. Required fields:

```yaml
type: investigation-terminus
slug: <slug>
terminus: parked | abandoned | superseded
phase_reached: 1 | 2 | 3 | 4
date: YYYY-MM-DD
reason: |
  <why — be specific. "research ran into ambiguity X that we can't resolve without
   stakeholder input from team Y" beats "deferred">
revisit_when: <condition or "indefinite">
superseded_by: prop-<other-slug>     # only if terminus == superseded
```

Update the proposal index (`proposals/README.md:50-54`) to require an entry in the relevant table. Update each phase doc to say: on park/abandon, write this file and update the index — *don't just stop*.
**Cost:** Trivial. ~10 lines per terminated investigation. Big payoff: future "we already tried this and it died because…" lookups.

### Gap 6 — No cross-investigation linkage in either direction

**Severity:** important
**Where it shows up:** `templates/proposal.md:22` has `supersedes:` but no inbound `superseded_by:`. No fields anywhere for "this investigation builds on / depends on / shares research with another."
**The gap:** Auditability goal #7 explicitly: "When proposal B supersedes proposal A, are both traceable from each other?" Today only the forward edge (`supersedes:`) exists. And cross-research borrowing — investigation B citing investigation A's `research/03-...md` — is allowed but unrecorded; A doesn't know B referenced it.
**Proposed addition:**

(a) Add to proposal metadata:
```yaml
supersedes: prop-<old>     # already exists
superseded_by: prop-<new>  # NEW — must be filled when status: superseded
related: [prop-<x>, prop-<y>]  # NEW — soft links: built-on, shares-research-with
```

(b) When proposal B is approved with `supersedes: prop-A`, Phase 3 must back-edit `prop-A/proposal.md` to set `superseded_by: prop-B` and bump A's revision (Gap 3). This is the only place the SOP allows post-approval edits to a superseded artifact, and the revision entry documents why.

(c) Add a "Cross-references" row to the proposals index (`proposals/README.md`).
**Cost:** Trivial. Two extra fields and one back-edit rule.

### Gap 7 — Execution log is too thin

**Severity:** important
**Where it shows up:** `templates/implementation-guide.md:136-141`, `phase-4-implementation.md:121`.
**The gap:** "YYYY-MM-DD `<sha>` — T01 done" is what gets recorded for each task. This loses: who/what executed the task, whether they did it manually or via an agent dispatch, whether tests passed, whether the acceptance criteria were checked off, and any deviations from the task's stated approach. Auditability goal #1 ("Every artifact should be traceable to who/what produced it") fails for the implementation phase as written.
**Proposed addition:** Per-task execution record. Replace the bare line-item log with structured per-task entries (still in `implementation.md` to keep things in one place):

```yaml
execution:
  - task: T01
    started_at: 2026-05-09T09:00:00Z
    completed_at: 2026-05-09T09:45:00Z
    executed_by: agent <id> | human <name>
    model: claude-opus-4-7
    commits: [<sha1>, <sha2>]
    acceptance_passed: [check-1, check-2]
    acceptance_failed: []
    deviations: |
      Used a different file path than the proposal said because <reason>.
      See gate-decisions.md#mid-impl-1 for human approval.
    follow_ups: [T07-revisit, "open-question-3 still open"]
```

If the task was itself executed by a dispatched agent, the same `dispatch:` block from Gap 2 applies.
**Cost:** Moderate. Per-task overhead at execution time. But the task list is already structured; this is just metadata on the existing structure.

### Gap 8 — Discoverability requires queries the schema doesn't support

**Severity:** important
**Where it shows up:** Throughout — no canonical fields for the cross-cutting questions you posed in the brief.
**The gap:** "Show me every approval the human granted last month" — possible only if Gap 1's `gate-decisions.md` exists *and* uses ISO dates. "Every artifact produced by claude-opus-4-7" — `grep -r "model: claude-opus-4-7"` works *if* the spelling is consistent (`SOP/README.md:54` says "e.g. claude-opus-4-7" but doesn't enforce a controlled vocabulary). "Every superseded proposal" — works only after Gap 6. There's no schema doc that says these fields are query targets.
**Proposed addition:**

(a) Add a "Queryable fields" section to `SOP/README.md` listing the canonical fields (`sop`, `sop_version`, `phase`, `slug`, `model`, `author`, gate decisions, dispatch.subagent_type, etc.) and a note that all values for `model` use the canonical model ID exactly as the SDK reports it (no aliases).

(b) Ship a small `scripts/audit-queries.md` (or shell helpers) with the canonical greps for the common questions: approvals last month, artifacts by model, superseded proposals, parked investigations, dispatches by subagent type. This costs ~50 lines of bash and pays for itself the first time anyone asks one of those questions.
**Cost:** Low. Mostly documentation; the helper scripts are a nice-to-have.

### Gap 9 — Tamper-evidence is implicit (relies on git, not stated)

**Severity:** minor (but easy to upgrade)
**Where it shows up:** Nowhere — this is an absent property.
**The gap:** Could an artifact be silently rewritten? Yes, today: someone edits the file, doesn't bump `updated`, and there's no checksum to notice. Git of course keeps history, but the SOP makes no commitment to git as the audit source — and nothing prevents force-pushes, squashes, or cherry-pick rewrites of the proposals branch.
**Proposed addition:** Two cheap conventions, one cultural rule.

(a) **Cultural rule, document explicitly:** "The `proposals/` directory uses fast-forward-only merges; history is never rewritten. CI rejects force-pushes touching `proposals/`." Add to `SOP/README.md`. (You can choose to enforce or not, but state it.)

(b) **Hash-on-gate:** when a gate decision is recorded (Gap 1), include `presented_block_sha256` and `artifact_shas` for the artifacts that were under review:
```yaml
artifact_shas:
  - path: proposals/prop-<slug>/proposal.md
    sha256: <hash at moment of gate>
```
This pins what was approved without requiring any tooling beyond `sha256sum`.

(c) **Git-blame-friendly conventions:** prefer one-fact-per-line in metadata blocks (already mostly true), avoid reformatting whole files in unrelated commits — say so once in `SOP/README.md`.
**Cost:** Low. The cultural rule is a one-liner. Hashes are a one-line shell call when writing the gate record.

### Gap 10 — Cost & resource tracking is absent

**Severity:** minor
**Where it shows up:** Nowhere.
**The gap:** Token counts, API spend, and wall-clock are useful for retro/postmortem ("we spent $40 on research that landed in a parked proposal — when do we cut bait?") but they're not free to capture. Some harnesses surface them, some don't.
**Proposed addition:** Make cost fields **optional** inside the `dispatch:` block (Gap 2): `tokens_in`, `tokens_out`, `cost_usd`. Add an investigation-level summary in the proposal index when the investigation closes:

```yaml
# in proposals/README.md row metadata, optional
totals:
  dispatches: 7
  tokens_in: ~145k
  tokens_out: ~22k
  cost_usd: ~3.40
  wall_clock_hours: 4.5
```

Mark explicitly as best-effort. Don't make this a gate blocker — auditability shouldn't fail because the harness doesn't expose token counts.
**Cost:** Trivial when supported, zero when not. The "optional" framing matters: don't tax the workflow for data the agent can't reliably capture.

### Gap 11 — `author: agent <agent_id>` has no controlled meaning

**Severity:** minor (but easy)
**Where it shows up:** `SOP/README.md:55`, every template.
**The gap:** What is `<agent_id>`? The dispatching agent's session ID? A subagent invocation handle? A human-friendly alias? The current text doesn't say, so different runs will spell it differently and grep-by-author breaks.
**Proposed addition:** Define the format. Suggest:
- `human <firstname-lastname>` for humans (kebab-case).
- `agent <orchestrator|subagent>:<short-tag>` where short-tag is e.g. `phase-2-thread-A` or `code-reviewer-prop-3` — stable enough that two artifacts produced by the same dispatch share an ID.
- The `dispatch.parent_agent_id` (Gap 2) is the canonical link to "who spawned me"; `author` is the human-readable label.

State this in `SOP/README.md` once.
**Cost:** Trivial. Documentation only.

### Gap 12 — Phase 1 produces no durable artifact at all

**Severity:** minor (but worth fixing)
**Where it shows up:** `phase-1-brainstorm.md:18` ("no file written yet — this phase produces the *agreement* that gates Phase 2").
**The gap:** The Phase 1 gate block — the exact words the human approved — lives only in conversation context. Phase 2 starts from "the gate block" but there's no file containing it. If Phase 2 runs days later in a new session, the orchestrator has to reconstruct the gate block from a transcript that might not exist.
**Proposed addition:** Phase 1 writes `proposals/prop-<slug>/brainstorm.md` containing the gate block + metadata. It's small (≤ 1 page), but it makes the SOP fully resumable from disk and gives Phase 1 a first-class artifact like the other phases. Already foreshadowed in `phase-1-brainstorm.md:18` ("Optionally captured later in `…/research/index.md`") — promote that from optional to required, in its own file.
**Cost:** Trivial. One small file per investigation. Big resumability win.

## Things you over-engineered (push-back)

- **The "Tier 1 vs Tier 2" spike taxonomy** (`phase-2-research.md:78-103`) is reasonable but the rules around it are heavy for a feature that may rarely fire. The "≤ 100 lines, single file" boundary will cause arguments. Consider collapsing to one tier ("if you write code to learn something, put it in `spikes/<name>/` with a README"); inline snippets in research notes are still allowed without ceremony.
- **The 8–25-task sizing rule and the "> 40 tasks: push back to the human"** (`phase-4-implementation.md:84-88`) is fine guidance but not auditability-relevant. Don't promote it; if it ends up too prescriptive in practice, demote to "guideline" wording.
- **The optional code-reviewer pass** in Phase 3 (`phase-3-proposal.md:80-86`) and Phase 4 (`phase-4-implementation.md:140`) is good — but the prose says "5-minute gain on a multi-week project" (`phase-3-proposal.md:118`) which is already nudging it from optional to expected. Either make it a real gate (with its own decision record per Gap 1) or leave it advisory; don't half-commit.
- **Proposal hard cap of 5000 words** (`phase-3-proposal.md:28`). For investigations that touch the agent loop and 6 services, 5000 words is probably too low and the cap will get violated *and* discourage honest documentation. Soften to "target 1500–3500, justify any excess in the metadata."

None of these are auditability harms; they're just places the SOP is more opinionated than it needs to be.

## Suggested SOP version bump

**0.1 → 0.2 (minor)** if you take Gaps 1, 2, 3, 5, 6, 11, 12 — these are *additive*: new optional/required fields and new artifact files, but they don't reshape the four-phase structure or break artifacts produced under 0.1 (you'd just back-fill empty `dispatch:` and `revisions:` blocks if you wanted parity).

**0.2 → 1.0 (major)** is the right time to require Gaps 4 (transcripts), 7 (structured execution log), and 9 (tamper-evidence rules) after the SOP has been used end-to-end at least once. Doing all of this in 0.1 → 1.0 in one shot is a tax on a workflow that hasn't been pressure-tested. Phase the changes.

The minor bump *is* warranted right now — these gaps are real and the fixes are mostly cheap. Sitting on 0.1 with known auditability holes is worse than 0.2 with documented evolution.

## Open questions for the human

1. **Is git the audit source of record, or do you want artifacts to be self-sufficient?** If git is canonical (force-push-protected, never rebased), most of the tamper-evidence story is free. If artifacts must stand alone (e.g. exported, archived elsewhere), Gap 9 needs more weight.
2. **Does your harness expose token counts and dispatch durations programmatically?** Determines whether Gap 2's full schema is realistic or whether `tokens_in`/`duration_ms` are aspirational. Either is fine — but worth knowing before we promise it.
3. **Who is the audience for "show me every approval last month"?** Compliance-style auditor, the team itself in retros, or a future investigator who walks in cold? Drives how much we invest in queryability (Gap 8) vs prose narrative (Gap 4 transcripts).
4. **How tolerant is the team of agent-overhead-per-action?** Several proposals here ask the orchestrator to write side files (dispatch prompts, transcripts, gate-decision entries). At ~30 seconds of agent attention each, the cumulative cost in a Phase 2 with 7 threads is not zero. If you have a low tolerance, prioritize Gaps 1, 2, 5 and defer 4 and 7.
5. **Should `gate-decisions.md` be human-edited or agent-edited?** Cleanest model: agent appends, human reviews; if the human disputes an entry, they append a correction rather than editing. Want to confirm before encoding it.
6. **Do you want a CI lint** (`scripts/lint-sop-artifacts.py`) that checks every artifact has the required metadata fields, valid model ID, and a corresponding `dispatches/` prompt file when `dispatch:` is set? Cheap to write; converts "discipline" into "enforced." Not in the gaps above because it's tooling, not SOP — but it's the natural next step.
