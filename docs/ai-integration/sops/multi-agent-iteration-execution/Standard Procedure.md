---
title: Multi-Agent Iteration Execution — Standard Procedure
type: note
permalink: ai-brain/meta/procedures/multi-agent-iteration-execution/standard-procedure
version: "1.3"
tags:
- standard-procedure
- sop
- execution
- multi-agent
- worktree
- iteration
---

# Multi-Agent Iteration Execution — Standard Procedure

## Overview

This SOP describes how to execute **one iteration** from an initiative-planning tree by fanning the iteration's issues across worktree-isolated subagents. It is the execution-time companion to the `hierarchical-initiative-planning` SOP: where that SOP produces an iteration file with `M<X>-I<Y>-NN` issues, this SOP turns those issues into merged commits on the integration branch.

**When to use this SOP:**

- An iteration is fully planned (issues defined, dependencies recorded, reviews passed) and ready to be implemented.
- You want to parallelize independent work across subagents while preserving a clean git history and a single integration branch.
- The iteration's issues touch enough disjoint code that parallel execution is realistically faster than serial, and the human operator wants to delegate without losing oversight.

**When NOT to use this SOP:**

- The iteration has 1–2 issues that all touch the same file — parallelism buys nothing. Execute serially in a single worktree.
- The proposal explicitly mandates single-worktree execution (e.g., `prop-langgraph-0513`'s P0 says "Single worktree, single implementer" for the underlying migration phases; an operator using this SOP is *overriding* that with informed consent — record the override decision in the iteration's execution log).
- You don't have a planning tree yet. Run `hierarchical-initiative-planning` first.

**Relationship to other SOPs:**

- **Upstream**: `hierarchical-initiative-planning` (v1.3+). Its iteration files (`planning/<initiative>/M<X>-<name>/iteration-<N>-<name>.md`) are the binding inputs to this SOP.
- **Sibling**: `case-study-capture`. After a particularly successful or troubled iteration, capture a case study (see Phase 5).
- **Downstream**: nothing yet — the next iteration is a fresh invocation of this SOP.

**Total time**: 1 calendar day for a small (≤7 issue) iteration in a single working session; up to a few days for larger iterations spanning multiple sessions. Setup (Phase 1) is 15–30 minutes; per-round execution scales with the longest subagent in the round.

---

## Core Concepts

### The iteration-execution unit

One invocation of this SOP delivers exactly one iteration's worth of merged work on an **integration branch** named `<initiative-slug>/M<X>-I<Y>` (e.g., `prop-langgraph-0513/M1-I1`). The integration branch starts at the base branch's HEAD and ends with every issue's work merged in, plus inline planning-doc updates. At the end of the SOP it fast-forwards into the base branch.

### Worktree etiquette

Three layers of git worktrees are in play during execution:

1. **Operator worktree** — the parent (you / the orchestrating agent) stays on the base branch (e.g., `langchain-poc`) in your existing checkout. **Do not edit OR COMMIT in this worktree between Phase 1 and Phase 5.** Treat the operator worktree as read-only during execution: ALL commits during the iteration — code merges, planning-doc execution-outcome bullets, milestone-index updates, supersession-patch entries, post-merge cleanups, deferred-verification recordings — land on the integration branch via the integration worktree. The only exception is a Phase 1 step 7 `infra:` prep commit (operator-environment changes that must precede fan-out, committed BEFORE the integration worktree is created). Mixing operator-worktree commits into the iteration mid-flight breaks Phase 5's `--ff-only` invariant — the base branch diverges from the integration branch and recovery requires a rebase (only safe pre-push). See Common Pitfalls.
2. **Integration worktree** — a dedicated worktree at e.g. `../<repo>-m<X>-i<Y>` checked out on the integration branch. The operator does merges, planning-doc updates, and Docker verification in this worktree. Subagents do NOT edit files here directly.
3. **Per-issue worktrees** — each subagent creates its own short-lived worktree at e.g. `../<repo>-m<X>-i<Y>-NN` checked out on a feature branch `<initiative-slug>/M<X>-I<Y>-NN` branched from the integration branch's current HEAD. Subagent edits, commits, and verifies inside its own worktree only. The operator merges the branch into the integration branch and removes the worktree after each subagent reports.

The mandatory non-collision rule: **at any moment, each worktree has exactly one in-flight editor.** If two subagents run in parallel, each must be in its own worktree on its own feature branch. They can read each other's worktrees (rarely useful) but never write.

### Round-based fan-out

An iteration's issue graph (`Blocks` / `Blocked by` fields from the planning file) groups issues into **rounds**:

- A round contains the maximum set of issues whose dependencies are already merged into the integration branch.
- Within a round, all issues run in parallel — one subagent each.
- Between rounds, the operator merges every round's feature branches into the integration branch before starting the next round. This is a hard barrier: subagents in round N must see round N-1's work in their branch base.

Worked example from `prop-langgraph-0513/M1-I1`:

| Round | Issues | Parallelism | Reason |
|-------|--------|-------------|--------|
| 1 | M1-I1-01 (deps), M1-I1-03 (model cards) | 2-way parallel | Independent — touch disjoint file sets |
| 2 | M1-I1-02 (ADR), M1-I1-04 (AgentState) | 2-way parallel | Both unblocked by Round 1's M1-I1-01; disjoint files |
| 3 | M1-I1-05 (sub-schemas) | serial | Touches `agent/state.py` — blocked by M1-I1-04 |
| 4 | M1-I1-06 (reducers) | serial | Touches `agent/state.py` — blocked by M1-I1-05 |
| 5 | M1-I1-07 (tests) | serial | New test files — blocked by M1-I1-06 |

The non-trivial decisions are at the round boundaries: when an issue *could* run in an earlier round but the planning file lists a `Blocked by` link, **honor the planning file** — those edges were ratified by the iteration review. Don't re-litigate them at execution time.

### Subagent contract

Each subagent is given a self-contained prompt that includes:

1. The issue ID and the planning tree's location.
2. **Worktree etiquette** — explicit list of worktrees that exist, an explicit don't-touch list, and the exact `git worktree add` command to create the subagent's own worktree.
3. **The issue spec verbatim** from the planning file (description, effort, labels, blocks, blocked-by, notes).
4. **Resolved-for-you decisions** — any ambiguity in the spec that the operator has already adjudicated. The subagent does not raise a new OQ here; they apply the decision and note it in the report. (If the ambiguity is genuinely undecided, raise the OQ in the planning tree *before* invoking the subagent.)
5. **What to read first** — binding-context paths with line ranges. Subagents that skip reading bind too loosely to the spec.
6. **What to do** — step list with explicit file paths.
7. **Verification** — acceptance check the subagent runs; what to defer when the environment isn't right (e.g., Docker not cached locally).
8. **Runtime-environment pinning** (when applicable) — for issues running language-runtime checks (tests, type-check, compile), name the production dependency pin set explicitly in the prompt. Subagents that resolve dependencies against the operator's host environment produce false-positive verifications when the host has drifted from production. The operator decides the pin set during Phase 1 step 9 and bakes it into the prompt under "Resolved-for-you decisions" (or a dedicated "Runtime environment" section). See [[ai-brain/meta/procedures/multi-agent-iteration-execution/agents/subagent-prompt-template]] §"Runtime environment" for the in-prompt shape.
9. **Commit hygiene** — the prompt instructs the subagent to run `git status` before staging and to delete any stray verification scripts (`_smoke_test.py`, ad-hoc debug files) they wrote during verification. A dirty tree blocks `git worktree remove` in the operator's Phase 2 teardown.
10. **Commit message** — a HEREDOC template with the issue ID, conventional message body, and the `Co-Authored-By` trailer.
11. **Report-back format** — exact field list. The subagent's final reply *is* the report; no preamble.

The reporting format is critical. Subagents return:

- Branch name + worktree path + commit SHA
- Files changed (one line each)
- Decisions made and their reasoning (especially when deviating from the spec)
- Verification results (what was run; what was skipped and why)
- Open issues / blockers
- Planning-doc updates suggested for the operator to apply

The operator never trusts the subagent's report blindly — verify by reading the diff before merging.

### Inline planning-doc updates

After each issue lands, the operator appends an **Execution outcome** bullet to that issue's entry in the iteration file:

```markdown
- **Execution outcome (YYYY-MM-DD, commit `<sha>` on `<branch>`):** <one paragraph
  summarizing what landed, any deviations from the spec and why, what verification
  ran, and decisions that downstream issues inherit.>
```

This converts the iteration file from a forward-looking plan into a back-filled execution record. Subagents in later rounds read it to learn what predecessors decided.

### Verification handoff

Some acceptance criteria can't be run inside a worktree (e.g., "container rebuild succeeds"). The operator collects these into a **deferred verification list**, runs them after all issues land, and updates the iteration's completion checklist accordingly. The deferred list typically includes:

- Docker container builds + import smoke tests.
- Integration tests requiring external services (OpenSearch, Ollama, etc.).
- Manual UX verification (loading a dashboard, clicking through a workflow).

The verification handoff is owned by the operator, not the subagents.

---

## The 5-Phase Process

```
Phase 1: Pre-flight & integration-worktree setup   (15-30m)
Phase 2: Round-based fan-out execution             (variable; longest round dominates)
Phase 3: Deferred verification & completion        (30-60m)
Phase 4: Recap & handoff to user                   (15-30m)
Phase 5: Fast-forward, cleanup, prep next iter     (15-30m)
```

Phase 2 dominates wall-clock time. Phases 1, 3, 4, 5 are operator-side ceremony.

---

## Phase 1: Pre-flight & integration-worktree setup

### Goal

Establish the integration branch and worktree; understand the issue graph; set up task tracking.

### Steps

1. **Identify the iteration** — read `planning/<initiative-slug>/milestone-index.md` to confirm the iteration is `ready` (per the planning SOP's status lifecycle). If it isn't ready, stop — return to planning.

2. **Read the iteration file** — `planning/<initiative-slug>/M<X>-<name>/iteration-<N>-<name>.md`. Capture:
   - Every issue ID + its `Blocks` / `Blocked by` edges (this is the input to round assignment).
   - Every issue's `Open Questions` field — confirm all referenced OQs are in `resolved/` or `deferred/`. If any are still `open` or `investigating`, stop and resolve them via the planning SOP.
   - Every issue's `Notes` field — these contain binding-context paths the subagents must read.

3. **Read upstream review state** — every iteration review (`review-iteration-<N>-<name>.md` in the milestone folder) and the milestone review (`review-milestone.md`). If a review is `pass-with-concerns`, the concerns become extra context for the subagent prompts.

4. **Read project conventions** — `planning/<initiative-slug>/AGENTS.md`, the project's SOP-collection root README (e.g. `docs/ai-integration/sops/README.md` or wherever the project vendors its SOPs), and any in-repo SOPs that may bind execution. Pay attention to documentation-review citations the iteration file references (these tell you which other files the subagents should be primed to read).

5. **Determine round assignment** — group issues into rounds using the `Blocked by` graph. Honor the planning file's edges; don't optimize past them.

6. **Decide on parallelism scope** — within each round, how many subagents will you spawn at once? Cap at the project's effective concurrency limit (workflow caps at ~10–16 concurrent agents; for narrative-style work, 2–4 is usually saner so you can read each report carefully).

7. **Set up the integration worktree** — from the base branch:

   ```bash
   git worktree add -b <initiative-slug>/M<X>-I<Y> ../<repo>-m<X>-i<Y> <base-branch>
   ```

   The integration branch starts at the base branch's HEAD. The operator does merges, planning-doc updates, and deferred verification in this worktree. **The operator does not edit issue source files here** — subagents do that in their own worktrees.

   **Pre-flight: operator-environment prep commits.** If executing this iteration requires changes to operator-environment files (docker-compose overlays, lock files, generated configs, dev-script outputs) that are NOT issue-scope but ARE prerequisites for fan-out, commit those to the **base branch as a focused `infra:` (or `chore:`) prep commit BEFORE creating the integration worktree**. The integration branch then branches off a base that already contains the prep, so issue commits stay focused on feature work. If the prep is discovered after the integration worktree exists, commit it on the base branch, then forward-merge base → integration in the integration worktree so subagents in later rounds see it on their base. Mixing operator-env edits into a subagent's feature commit muddies the audit trail; keep them separate.

8. **Set up task tracking** — create one TaskCreate per issue. Encode dependencies via `addBlockedBy`. This gives a visible progress dashboard while the iteration runs.

9. **(Optional) Pre-resolve adjudicable ambiguities** — if the iteration spec contains a known divergence from the proposal (e.g., a naming difference, a pin choice) that doesn't merit raising an OQ, document the decision in your subagent prompts under "Resolved-for-you decisions". Examples from M1-I1: the `langchain_ollama` vs `ollama` value-naming divergence between iteration and proposal was pre-resolved by the operator and flagged in the subagent's prompt.

   **Also verify binding-context line-range citations before quoting them in subagent prompts.** Planning files drift between authoring and execution; a stale `:L<start>-L<end>` range sends the subagent to wrong code. For each cited range, open the named file and confirm the content at that range matches what the spec claims is there. If drift surfaces, EITHER update the citation in the subagent prompt to the current correct range, OR cite by content-match phrase ("the audit-write loop at the top of `audit.py`") instead of by line number. Drift discovered here is also a candidate to surface as a planning-doc correction (a small commit on the planning side) or as a supersession-patch entry, depending on whether the planning file is still mutable or already frozen at a review SHA.

### Exit criteria

- Integration worktree exists at `../<repo>-m<X>-i<Y>` on branch `<initiative-slug>/M<X>-I<Y>`.
- Task list reflects every issue with correct `blockedBy` edges.
- Round assignment is written down (in your head or as a comment — doesn't need to be a file).
- Every blocking OQ is resolved or deferred.

---

## Phase 2: Round-based fan-out execution

### Goal

Land every issue's work on the integration branch as a merged feature branch, with planning-doc execution outcomes recorded inline.

### Per-round procedure

For each round, in order:

1. **Update task statuses** — mark every issue in this round as `in_progress` and set its owner to a stable identifier (e.g., `subagent-m1-i1-NN`).

2. **Spawn subagents in parallel** — one Agent invocation per issue in the round. **Send all invocations in a single message** so they run concurrently. Each subagent gets a self-contained prompt (see the template at `agents/subagent-prompt-template.md`).

3. **Wait for reports** — subagents return structured reports as their final reply. Do not preemptively check progress; the orchestrator notifies on completion.

4. **Read each report critically** — the subagent's claim is "I did X"; verify the diff before merging. In the operator's integration worktree:

   ```bash
   git -C ../<repo>-m<X>-i<Y> log <integration-branch>..<initiative-slug>/M<X>-I<Y>-NN --stat
   git -C ../<repo>-m<X>-i<Y> diff <integration-branch>..<initiative-slug>/M<X>-I<Y>-NN
   ```

   If the diff diverges from the report, treat the report as untrustworthy on that point and re-verify by reading the actual changes.

5. **Merge feature branches** — for each branch in the round, in the integration worktree:

   ```bash
   git -C ../<repo>-m<X>-i<Y> merge --no-ff <initiative-slug>/M<X>-I<Y>-NN \
     -m "Merge M<X>-I<Y>-NN: <one-line summary from the issue spec>"
   ```

   `--no-ff` preserves the branch topology so the per-issue diff is recoverable. If a merge conflicts, the round's parallelism was wrong — fix the round assignment by serializing the conflicting issues.

6. **Update the iteration file — in the integration worktree (NOT the operator worktree).** All planning-doc commits during Phase 2 land on the integration branch, alongside the merge commits, so Phase 5's `--ff-only` carries them. For each merged issue, append an **Execution outcome** bullet to that issue's entry. Capture commit SHA, files changed, decisions deviating from spec, verification results, and decisions downstream issues inherit. Commit the planning-doc update separately from the issue merges so the planning history is its own readable stream:

   ```bash
   git -C ../<repo>-m<X>-i<Y> add planning/.../iteration-<N>-<name>.md
   git -C ../<repo>-m<X>-i<Y> commit -m "planning(M<X>-I<Y>): record execution outcomes for <issues>"
   ```

   The `-C ../<repo>-m<X>-i<Y>` (integration worktree path) is load-bearing here. Committing this from the operator worktree (current directory = base branch) puts the planning bullet on the base branch instead of the integration branch, which breaks the Phase 5 `--ff-only` invariant.

7. **Clean up per-issue worktrees**:

   ```bash
   git worktree remove ../<repo>-m<X>-i<Y>-NN
   ```

   The feature branch (`<initiative-slug>/M<X>-I<Y>-NN`) is preserved for audit until Phase 5 cleanup. Removing the worktree only.

8. **Update task statuses** — mark each merged issue `completed` with metadata capturing the commit SHA and key notes from the report.

### Failure modes during a round

- **Subagent reports a blocker** — read the blocker carefully. If it's a real ambiguity that wasn't caught in planning, raise an OQ via the planning SOP, resolve it, and re-invoke the subagent. Do not let the subagent decide the resolution unilaterally.
- **Subagent's verification fails** — read what they tried. Often it's an environmental issue (missing package, wrong Python version) rather than a code problem. If the code looks right and only the env failed, add the verification to the deferred list and proceed.
- **Subagent commits in the wrong place** — check `git worktree list` to see which worktree the commits actually landed in. Recover by cherry-picking or re-branching from the right base.
- **Two parallel subagents touch the same file** — the round assignment was wrong. Drop one branch, re-assign that issue to a later round, and continue.
- **Execution surfaces a cross-cutting fix that affects already-merged work** (a dep-pin discovery, a contract-level defect, a library version cascade) — do the operator-side fix + verify as a small focused commit in the integration worktree, record as a supersession patch in the proposal's `supersession-patches.md` (or the project's equivalent audit trail), then continue execution. Do NOT try to retroactively fix the prior subagent's prompt — the subagent has reported and merged; the fix belongs at the operator/audit layer, not in the prompt history. The supersession-patch record is what future readers consult to understand why the proposal text and the landed reality diverge; the prompt is ephemeral.

### Exit criteria

- Every issue in the round is merged into the integration branch as a `--no-ff` merge commit.
- Every merged issue has an Execution outcome bullet in the iteration file.
- Every per-issue worktree has been removed.
- Every task in the round is `completed`.
- `git -C <operator-worktree> log <base-branch>..HEAD --oneline` returns **empty** — i.e., the operator worktree has accrued zero commits since Phase 1. (If non-empty, you've committed in the wrong worktree; stop and recover before the next round or before Phase 5. The cheapest mechanical guard against the worktree-divergence pitfall — run it after every round.)

Repeat for the next round.

---

## Phase 3: Deferred verification & completion

### Goal

Run the verifications the subagents deferred. Flip the iteration's completion criteria from un-checked to checked.

### Steps

1. **Collect the deferred verification list** — review each subagent's report for items they tagged as "skipped — deferred to parent" or similar. Typical items: Docker container builds, integration tests, smoke tests requiring external services.

2. **Run each deferred check** in the integration worktree. Examples:

   - Docker container rebuild + import smoke test:

     ```bash
     docker compose pull api
     docker run --rm --entrypoint sh ghcr.io/<image>:<tag> -c '
       pip install --quiet <the deps from docker-compose.override.yml>
       python -c "import <packages>"
     '
     ```

   - Pin compliance check after install — assert every constrained pin landed inside its window.

3. **Update the iteration completion checklist** — flip checkboxes in the iteration file's `## Iteration completion criteria` section to `[x]` with a parenthetical noting how each was verified.

4. **Update milestone-index.md** — bump `last-updated`, update the milestone row's `Status` column if appropriate, and append a Decision-history entry describing what landed.

5. **Commit the verification updates**:

   ```bash
   git -C ../<repo>-m<X>-i<Y> add planning/.../iteration-<N>-<name>.md planning/.../milestone-index.md
   git -C ../<repo>-m<X>-i<Y> commit -m "planning(M<X>-I<Y>): <verification summary>; iteration fully done"
   ```

### Exit criteria

- Every item in the iteration completion checklist is checked, OR an explicit "deferred to <issue>/<milestone>" reason is recorded for any item that remains open.
- Milestone-index reflects the iteration's terminal status.

---

## Phase 4: Recap & handoff to user

### Goal

Deliver a concise, structured handoff so the human operator (or the next session) can pick up cleanly.

### Recap format

A single text response that includes:

1. **Summary table** — one row per issue: `M<X>-I<Y>-NN | <commit> | <branch> | <one-line summary>`.

2. **Worktree etiquette recap** — one paragraph confirming the etiquette held (per-issue worktrees branched from integration, merged with `--no-ff`, per-issue worktrees removed). Note any deviations.

3. **Ratified deviations** — every place execution diverged from the proposal or the iteration spec, with a one-line rationale and a pointer to the planning-doc bullet where it's recorded. Flag any deviations that should become **supersession patches** to the proposal text.

4. **Open items** — anything the user needs to act on:
   - Deferred verifications still owed (if any).
   - Subagent-introduced artifacts the user should review before fast-forward (e.g., the M1-I1 case: a new `conftest.py` outside the spec).
   - Formal OQs that were considered but not raised (so the user can decide whether to raise them retroactively).
   - Anything else the operator caught that doesn't fit the planning machinery.

5. **State of the integration branch** — N commits ahead of base; named branches awaiting cleanup; integration worktree path.

6. **Next steps** — what comes after this iteration (the next iteration's planning state; M<X>-I<Y+1>'s blockers, if any).

The recap is the *only* place a non-trivial decision gets surfaced to the user. If the operator made a choice during execution that the user might want to revisit (e.g., scope a stub narrower, raise an OQ retroactively), it goes in **Open items**.

### Exit criteria

- User has received the recap.
- User has had the opportunity to redirect before fast-forward / cleanup.

---

## Phase 5: Fast-forward, cleanup, prep next iteration

### Goal

Land the iteration's work on the base branch, remove transient state, prepare a clean work area for the next iteration.

### Steps

1. **Final sanity check** — `git log <base-branch>..<integration-branch>` in the integration worktree. Confirm the commit list matches expectations (issue commits + their merges + planning-doc updates + verification updates).

2. **Fast-forward the base branch**:

   ```bash
   git -C <operator-worktree> checkout <base-branch>
   git -C <operator-worktree> merge --ff-only <initiative-slug>/M<X>-I<Y>
   ```

   The `--ff-only` flag is the safety net: if it can't fast-forward, the base branch has diverged and the operator must resolve before continuing.

3. **Delete per-issue feature branches** — they were preserved for audit. Now that the integration branch is in base, they can go:

   ```bash
   git -C <operator-worktree> branch -d <initiative-slug>/M<X>-I<Y>-01
   git -C <operator-worktree> branch -d <initiative-slug>/M<X>-I<Y>-02
   # ...
   ```

   Use `-d` (safe delete — refuses if not merged), not `-D` (force).

4. **Delete the integration branch** — once base contains it, the integration branch is redundant:

   ```bash
   git -C <operator-worktree> branch -d <initiative-slug>/M<X>-I<Y>
   ```

5. **Remove the integration worktree**:

   ```bash
   git -C <operator-worktree> worktree remove ../<repo>-m<X>-i<Y>
   ```

6. **Confirm clean state**:

   ```bash
   git -C <operator-worktree> worktree list   # only the operator worktree remains
   git -C <operator-worktree> branch          # no <initiative-slug>/M<X>-I<Y>* branches remain
   git -C <operator-worktree> status          # clean
   ```

7. **(Optional) Capture a case study** — if the iteration surfaced patterns worth preserving (a particularly clean fan-out, a recurring failure mode, a new technique), invoke the `case-study-capture` SOP and write the retrospective under this SOP's `case-studies/` subfolder (`_hub/ai-brain/meta/procedures/multi-agent-iteration-execution/case-studies/`, or the project-vendored equivalent if the project keeps its own copy). Most iterations do not need a case study; the gate is "did something happen here that future iterations should learn from?"

### Exit criteria

- Base branch contains every commit from the integration branch.
- No per-issue feature branches remain in the repo.
- Only the operator worktree exists.
- Work area is ready for the next iteration's Phase 1.

---

## Permalink format (in-repo, project-vendored execution)

When this SOP is executed against an in-repo project, subagents cite repo-local files in their reports using a permalink convention from the planning SOP, e.g.:

```
github.inl.gov:SMART/malcolm@<short-sha>:<path>[:L<start>-L<end>]
gitlab.skynet:AIGENTIC/<project>@<short-sha>:<path>[:L<start>-L<end>]
```

Use whichever forge convention the host project follows; the rule is "stable host-anchored ref + path + optional line range".

---

## Sizing & cost considerations

- **Per-issue subagent cost** — typically 30–100k tokens depending on the issue's scope and the binding context. M1-I1's seven subagents totaled ~340k subagent tokens (excluding the operator's tokens).
- **Wall-clock per round** — dominated by the slowest subagent. Plan to spawn parallel rounds early in the session; a stuck subagent doesn't block others within its round.
- **Operator overhead** — Phases 1, 3, 4, 5 collectively add ~1.5–2 hours of operator-driven work on top of subagent execution. For a 7-issue iteration like M1-I1, expect ~6–8 hours of total wall-clock spread across one working session.

If the iteration's per-issue subagent cost is high and the issues are independent, splitting the iteration into two smaller iterations may be cheaper than running all issues in one session. The planning SOP's iteration-sizing heuristics apply.

---

## Success criteria

| Metric | Target |
|--------|--------|
| Every issue lands as a `--no-ff` merge on the integration branch | 100% |
| Every issue has an Execution outcome bullet in the iteration file | 100% |
| Worktree etiquette held (per-issue worktrees, no cross-worktree edits) | 100% |
| Iteration completion checklist is fully checked at end of Phase 3 | 100% (or explicit deferral with reason) |
| Recap delivered before fast-forward | 100% |
| Base branch advances by exactly `<initiative-slug>/M<X>-I<Y>` worth of commits | 100% |
| Per-issue feature branches deleted post-fast-forward | 100% |

---

## Common pitfalls

| Pitfall | Fix |
|---------|-----|
| Operator edits files in the operator worktree during execution | Don't. Use the integration worktree for any operator-driven edit. |
| Two subagents in the same round touch the same file | Round assignment was wrong. Serialize the conflicting issue into a later round. |
| Subagent's report contradicts the diff | Read the diff. Trust the diff. Update the report's conclusions in your planning-doc bullet. |
| `--ff-only` fails at fast-forward | Base branch has diverged. Stop. Investigate (someone else pushed? a hotfix happened?) before merging. |
| Feature branches accumulate over many iterations | Delete at end of Phase 5. They are audit artifacts, not long-term state. |
| Subagent skipped reading binding context | Prompt didn't make it mandatory enough. Tighten the "What to read first" section in the next iteration's prompts. |
| Deferred verification is forgotten | It goes in the user-facing recap as an open item. The user is the backstop. |
| Naming divergences between proposal and iteration spec re-litigated by subagents | Pre-resolve in the subagent prompt under "Resolved-for-you decisions". |
| Subagent leaves stray verification scripts in its worktree (blocks `git worktree remove`) | Tighten the prompt's Commit section: explicit `git status` cleanliness check; delete `_smoke_test.py` / ad-hoc debug files before staging. |
| Subagent's verification passes against host environment but fails in production | The prompt didn't pin the runtime env. Add the production pin set to the prompt under "Resolved-for-you decisions" or a dedicated "Runtime environment" section; subagents must resolve dependencies against that set, not the operator's host. |
| Operator-environment edits mixed into a subagent's feature commit | Reserve operator-env edits (docker overlays, lock files, generated configs) for separate `infra:` / `chore:` commits on the base branch BEFORE fan-out, or forward-merged into the integration branch mid-execution. See Phase 1 step 7. |
| Stale line-range citations in subagent prompts send the subagent to wrong code | Verify each `:L<start>-L<end>` reference against the cited file before pasting into the prompt (Phase 1 step 9). If the planning file is mutable, fix the planning file too; if frozen at a review SHA, raise a supersession-patch entry. |
| Operator commits planning bullets (or any other commit) on the base branch instead of the integration branch | Phase 5 `--ff-only` will fail because the base branch has diverged from the integration branch. Recovery requires a rebase of base onto integration — only safe pre-push, single-developer state. Lock the rule in Worktree etiquette (operator worktree is read-only between Phase 1 and Phase 5) and Phase 2 step 6 (the `-C <integration-worktree>` path is load-bearing). Run the Phase 2 exit-criteria check (`git log <base>..HEAD --oneline` empty on the operator worktree) after every round to catch it inside the same session. See § "Operator recovery patterns" below for the rebase recovery procedure. |

---

## Operator recovery patterns

This section codifies recovery techniques the operator may need when something goes wrong mid-execution. These are not happy-path procedures — they're the "you've discovered the problem; here's how to back out cleanly" companion to the Common Pitfalls table above.

### Universal precondition: the safe pre-push window

Every recovery technique here is **safe only when the divergent commits have NOT yet been pushed to a shared remote that other clients have pulled from**. Once a divergent commit has been pulled by another working tree (CI, a teammate's clone, a second worktree on another machine), rewriting history (rebase, reset, force-push) breaks that downstream.

The safe pre-push window check:

```bash
git -C <operator-worktree> branch -vv | grep '<base-branch>'
# Look for: "[origin/<base-branch>: ahead N]" — N is the count of unpushed commits.
# If "ahead 0" or no upstream tracking listed, you're past the safe window;
# the divergent commits are public. Stop. Use a non-rewriting recovery
# (merge commit) instead of rebase.
```

If the unpushed-ahead count covers ALL the divergent commits, rebase is safe. If even one divergent commit has been pushed, treat the divergent state as public and pick a non-rewriting recovery path.

### Pattern A — backup tags before any history mutation (always)

Before any rebase, reset --hard, branch -D, or other history-mutating command, tag the affected branch tips so you can recover the original state if the mutation goes wrong:

```bash
git tag backup/<base-branch>-pre-<operation>-<date>  <base-branch>
git tag backup/<integration-branch>                   <integration-branch>
# Verify the tags landed:
git tag -l 'backup/*'
```

Backup tags are local-only by default (unless explicitly pushed); they cost nothing and provide a stable handle for `git reset --hard backup/...` if the mutation produces unexpected state. Keep them through the end of the iteration; remove them in Phase 5 cleanup once the integration is known-good.

The tag namespace `backup/<branch>-pre-<operation>-<date>` is suggested for readability. Mid-recovery `git tag -l 'backup/*'` should clearly show "what state am I trying to preserve?"

### Pattern B — Phase 5 `--ff-only` failed because base and integration diverged

**Symptom:** `git merge --ff-only <initiative>/M<X>-I<Y>` in the operator worktree returns:

```
fatal: Not possible to fast-forward, aborting.
```

The base branch has commits that aren't on the integration branch, AND the integration branch has commits that aren't on the base. This is the M3-I1 failure mode codified in SOP v1.2's Common Pitfalls table.

**Diagnosis:**

```bash
git merge-base <base-branch> <integration-branch>
# Returns the common ancestor SHA. Then:
git log --oneline <integration-branch>..<base-branch>  # commits on base not on integration
git log --oneline <base-branch>..<integration-branch>  # commits on integration not on base
```

If the base-only commits are **operator commits that should have been on the integration branch** (per the Phase 2 step 6 rule — most often planning-outcome bullets the operator committed in the wrong worktree), proceed with rebase recovery (Pattern B.1). If the base-only commits are LEGITIMATE base-branch work (a hotfix, an out-of-band SOP re-vendor, an `infra:` prep commit landed mid-iteration), recovery may need to combine with cherry-picks or a more careful rebase — see Pattern B.3.

#### Pattern B.1 — rebase base onto integration (the common case)

When the base-only commits are misplaced planning commits (the canonical M3-I1 failure mode):

```bash
# 1. Safety: verify the safe pre-push window
git -C <operator-worktree> branch -vv | grep '<base-branch>'   # see "ahead N"
# 2. Safety: tag both branch tips
git tag backup/<base-branch>-pre-rebase            <base-branch>
git tag backup/<integration-branch>                <integration-branch>
# 3. From the operator worktree (currently on the base branch):
git rebase <integration-branch>
# 4. Verify result
git log --oneline -10                              # base now has integration commits + replayed base commits on top
git merge-base --is-ancestor <integration-branch> HEAD && echo "OK: integration tip is in base ancestry"
# 5. The original base commit SHAs are NOW stale; the replayed commits have new SHAs.
#    Reflog and backup/<base>-pre-rebase preserve the originals if recovery itself needs recovery.
```

After rebase, the base branch contains the full integration work + the misplaced planning commits replayed on top (with new SHAs). The integration branch itself is unchanged; it can be pruned per Phase 5 normally.

**Worked example** (M3-I1 → M3-I2 transition, 2026-06-10): 5 misplaced `planning(M3-I1-NN)` commits on `langchain-poc` (originals `4577228b 9124e14a a8c635f6 b0906d84 0444af2c 52a55b1a`-ish) were rebased onto `prop-langgraph-0513/M3-I1` (tip `4bed1ed8`). Replayed commits got new SHAs (`9124e14a a8c635f6 b0906d84 0444af2c 52a55b1a`). Backup tags `backup/langchain-poc-pre-m3i1-rebase` and `backup/m3-i1-integration` preserved the pre-rebase state through the rest of the session. The integration branch was then pruned per Phase 5; the base branch's reflog still contains the originals if needed.

#### Pattern B.2 — non-rewriting fallback: merge commit

When the safe pre-push window has closed (divergent commits already pushed to a shared remote that consumers have pulled), or when the operator prefers preserving original SHAs:

```bash
git merge <integration-branch>                     # produces a real merge commit
# OR, with an explicit message:
git merge <integration-branch> -m "Merge <initiative>/M<X>-I<Y> into <base-branch>"
```

This deviates from the M1/M2 "Fast-forward" reflog pattern but preserves every original SHA. The merge commit is permanent in history; future readers will see the branching topology rather than a clean linear advance. Use this when rewriting history is genuinely unsafe.

#### Pattern B.3 — mixed case: legitimate base-branch commits interleaved with misplaced ones

When the base-only commits include both (a) legitimate base-branch work (e.g., an out-of-band SOP re-vendor, an `infra:` hotfix on the base branch) AND (b) misplaced planning commits, simple rebase still works but the result mixes the two. Two options:

- **B.3.a — accept the mix.** Rebase as in B.1. The resulting base branch has both kinds of commits replayed on top of the integration branch. Audit history shows the mix but the result is correct.
- **B.3.b — separate via interactive rebase or cherry-pick.** More invasive. Cherry-pick the misplaced planning commits onto the integration branch first; then rebase the base branch onto the new integration tip; the legitimate base-branch commits stay on the base, misplaced ones are absorbed into the integration. Avoid unless the planning record genuinely needs to live on the integration branch's history.

In practice, B.3.a is usually fine — the planning commits' message prefixes (e.g., `planning(M<X>-I<Y>-NN)`) and the legitimate commits' prefixes (e.g., `docs(sops):`, `infra:`) self-document the mix in `git log`.

### Pattern C — operator discovers mid-round that a commit landed in the wrong worktree

**Symptom:** during Phase 2, the operator runs the per-round exit check `git -C <operator-worktree> log <base-branch>..HEAD --oneline` and it returns a commit (or commits) that should have been on the integration branch.

**Recovery (in-session):**

```bash
# 1. Identify the misplaced commit(s)
git -C <operator-worktree> log <base-branch>..HEAD --oneline
# 2. Tag the current state for safety
git tag backup/<base-branch>-pre-fix-misplaced <base-branch>
# 3. Cherry-pick the misplaced commit(s) onto the integration branch
git -C ../<repo>-m<X>-i<Y> cherry-pick <sha-of-misplaced-commit>
# 4. Reset the base branch to drop the misplaced commit(s) — pre-push only
git -C <operator-worktree> reset --hard HEAD~N    # N = number of misplaced commits
# 5. Verify
git -C <operator-worktree> log <base-branch>..HEAD --oneline  # should now be empty
git -C ../<repo>-m<X>-i<Y> log --oneline -3                   # integration has the cherry-picked commits
```

This is the cheapest recovery — catching the misplacement inside the same session, before further commits accumulate downstream. The Phase 2 exit-criteria check (SOP v1.2) is designed to surface this so Pattern C kicks in instead of Pattern B at Phase 5.

### Pattern D — recovering from a botched rebase

If a rebase (Pattern B.1) produces unexpected conflicts or a result that looks wrong:

```bash
git rebase --abort                                 # if mid-rebase
# OR if rebase already completed:
git reset --hard backup/<base-branch>-pre-rebase   # restore from backup tag
```

The backup tag from Pattern A is the recovery handle. Without it, `git reflog` is the fallback — slower but works.

### Pattern E — recovering an accidentally-deleted branch

If `git branch -D <branch>` or `git branch -d <branch>` was run on a branch that turned out to still be needed:

```bash
# 1. Look up the deleted branch's tip in reflog:
git reflog | grep -E '<branch>|Branch:' | head -10
# 2. Or use git fsck if the reflog is stale:
git fsck --lost-found
# 3. Re-create the branch at the recovered SHA:
git branch <branch> <sha>
```

Backup tags (Pattern A) on branches you're about to delete bypass this entirely; tag first, then delete.

### When recovery is not possible (escalation)

If the divergent commits have been pushed to a shared remote AND consumers have pulled them, OR if the recovery surface includes commits the operator can't reproduce (e.g., interactive merge resolutions that were lost), the situation may require:

- Coordinating with downstream consumers to drop their local copies of the divergent commits.
- Accepting the deviation as permanent and documenting it in the iteration's execution-outcome record (the SOP's intent was X, the landed reality is Y, recovery to X was infeasible).
- In the worst case, fast-forwarding the integration branch to the divergent base branch (treating the divergence as the new canonical history). This breaks the SOP's "integration branch advances base via `--ff-only`" invariant but may be the only option.

Escalations of this kind are SOP-improvement-backlog material — surface them per the [authoring-guide](../sop-improvement-backlog/authoring-guide.md) so the SOP can learn from the failure mode.

---

## Versioning

This SOP is versioned at the package level (see `CHANGELOG.md`). All artifacts in `_hub/ai-brain/meta/procedures/multi-agent-iteration-execution/` (this Standard Procedure, the Quick Reference, the CHANGELOG, and the agent prompt templates) share the same version. Iterations executed against a specific version record their compliance in their planning-doc execution-outcome notes (typically as a one-line note in the first bullet, e.g. `Executed under multi-agent-iteration-execution SOP v1.0`). Future SOP versions do not retroactively bind completed iterations.

Full machine-readable changelog: [[ai-brain/meta/procedures/multi-agent-iteration-execution/changelog]].

Current version: **1.3** (2026-06-10; added the "Operator recovery patterns" appendix codifying backup-tags-before-history-mutation, the safe-pre-push window check, the rebase-recovery procedure for divergent base ↔ integration branches, and the in-round cherry-pick recovery. Triggered by the M3-I1 → M3-I2 transition rebase recovery in `prop-langgraph-0513`. See CHANGELOG entry).

---

## Provenance

Originally authored on 2026-06-05 in the malcolm fork (`github.inl.gov:SMART/malcolm`, `docs/ai-integration/sops/multi-agent-iteration-execution/`) during the execution of `prop-langgraph-0513-langgraph-migration/M1-graph-substrate/iteration-1-foundation-and-state.md`. The procedures here are direct codifications of what worked in that session; the case study lives in the iteration file's execution-outcome bullets and the milestone-index decision history.

Promoted to the hub `ai-brain` SOP collection on 2026-06-09 as v1.0 — the execution-time companion to `hierarchical-initiative-planning`. See [[ai-brain/meta/architecture/planning-and-execution-ecosystem]] for how it relates to the sibling planning SOPs and the shared planning data layer.

---

## Relations

- relates_to [[ai-brain/meta/architecture/planning-and-execution-ecosystem]]
- relates_to [[ai-brain/meta/procedures/hierarchical-initiative-planning/standard-procedure]]
- relates_to [[ai-brain/meta/procedures/research-and-proposal-authoring/standard-procedure]]
- relates_to [[ai-brain/meta/procedures/case-study-capture/standard-procedure]]
- relates_to [[ai-brain/meta/procedures/multi-agent-iteration-execution/agents/subagent-prompt-template]]
- relates_to [[ai-brain/meta/standards/canonical-frontmatter-schemas]]
- relates_to [[ai-brain/meta/standards/artifact-kind-filename-prefixes]]
