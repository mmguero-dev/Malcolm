---
title: Multi-Agent Iteration Execution — Quick Reference
type: note
permalink: ai-brain/meta/procedures/multi-agent-iteration-execution/quick-reference
version: "1.3"
tags:
- quick-reference
- sop
- execution
- multi-agent
- worktree
- cheat-sheet
---

# Multi-Agent Iteration Execution — Quick Reference

## When to use

- Executing one fully-planned iteration (`M<X>-I<Y>`) from a `hierarchical-initiative-planning` tree.
- Issues have enough disjoint scope that parallel execution beats serial.

**Not for:** unplanned work, single-file iterations, or initiatives whose proposal mandates single-worktree execution (without explicit override).

## Three worktree layers

```
operator worktree     →  base branch (langchain-poc) — READ-ONLY between Phase 1 and Phase 5
                         (no edits, no commits — ALL commits land on integration branch)
integration worktree  →  <initiative>/M<X>-I<Y>      — merges + planning + verification land here
per-issue worktrees   →  <initiative>/M<X>-I<Y>-NN   — one per subagent; transient
```

## 5-phase process

```
Phase 1  Pre-flight & integration-worktree setup   (15-30m)
Phase 2  Round-based fan-out execution             (variable; longest round dominates)
Phase 3  Deferred verification & completion        (30-60m)
Phase 4  Recap & handoff to user                   (15-30m)
Phase 5  Fast-forward, cleanup, prep next iter     (15-30m)
```

## Round assignment cheat-sheet

Group issues by their `Blocked by` edges:

- Round 1 = issues with no `Blocked by`.
- Round 2 = issues whose `Blocked by` set is fully in Round 1.
- Round N = issues whose `Blocked by` set is fully in Rounds 1…N-1.

Within a round, all issues fan out in parallel. Between rounds, merge → update plan → continue.

## Setup commands

```bash
# Integration worktree (Phase 1, once)
git worktree add -b <initiative>/M<X>-I<Y> ../<repo>-m<X>-i<Y> <base-branch>

# Per-issue worktree (Phase 2, one per issue in a round; subagent runs this itself)
git -C <operator-worktree> worktree add -b <initiative>/M<X>-I<Y>-NN \
    ../<repo>-m<X>-i<Y>-NN <initiative>/M<X>-I<Y>

# Merge back (Phase 2, operator runs this in integration worktree)
git -C ../<repo>-m<X>-i<Y> merge --no-ff <initiative>/M<X>-I<Y>-NN \
    -m "Merge M<X>-I<Y>-NN: <one-line summary>"

# Per-issue worktree teardown (Phase 2, after merge)
git worktree remove ../<repo>-m<X>-i<Y>-NN

# Fast-forward (Phase 5)
git checkout <base-branch>
git merge --ff-only <initiative>/M<X>-I<Y>

# Cleanup (Phase 5)
git branch -d <initiative>/M<X>-I<Y>-{01..NN} <initiative>/M<X>-I<Y>
git worktree remove ../<repo>-m<X>-i<Y>
```

## Subagent prompt skeleton

```
You are executing issue M<X>-I<Y>-NN from the <initiative-slug> planning tree.

## Worktree etiquette (mandatory)

Existing worktrees (do NOT touch):
- <operator worktree path> — <base-branch>
- <integration worktree path> — <integration branch>
[Other concurrent subagents — their paths and branches]

First action: create your own worktree branched off <integration branch>:
    git -C <operator worktree> worktree add -b <feature branch> <new worktree path> <integration branch>

## Issue spec (verbatim from <iteration file>)
<paste the issue's bullet block from the planning file>

## Resolved-for-you decisions
<pre-adjudicated ambiguities the subagent should apply without raising new OQs>

## What to read first
<binding-context paths with L<start>-L<end> ranges>

## What to do
<step list with explicit file paths>

## Runtime environment (when issue runs language-runtime checks)
<production pin set the subagent must resolve against; host env is not a reliable proxy>

## Verification
<acceptance check; what to defer when env doesn't cooperate>

## Commit
<pre-commit `git status` cleanliness check — delete stray verification scripts>
<HEREDOC template with conventional message + Co-Authored-By trailer>

## Report back (final reply IS the report; this format, no preamble)
<exact report skeleton with required fields>
```

Full template: `agents/subagent-prompt-template.md`.

## Required report fields

```
## M<X>-I<Y>-NN — execution report

Branch:       <feature branch>
Worktree:     <full path>
Commit SHA:   <short>

### Files changed
- <path>: <one-line>

### Decisions / deviations
- <decision>: <reasoning>

### Verification attempted
- <command>: <pass | fail | skipped — reason>

### Open issues / blockers
- (or "none")

### Planning-doc updates suggested
- <text for parent to record in iteration file or milestone-index>
```

## Execution-outcome bullet template (for the iteration file)

Append to the issue's bullet block:

```markdown
- **Execution outcome (YYYY-MM-DD, commit `<sha>` on `<initiative>/M<X>-I<Y>-NN`):**
  <paragraph summarizing what landed; deviations from spec + why; verification
  results; decisions downstream issues inherit.>
```

## Verification handoff list (typical)

Items subagents usually can't run:

- Docker container builds + import smoke tests.
- Integration tests requiring OpenSearch / Ollama / external services.
- Manual UX verification.

Operator runs these in Phase 3 and updates the completion checklist.

## Recap format (Phase 4)

1. Summary table — one row per issue (`M<X>-I<Y>-NN | commit | branch | one-liner`).
2. Worktree etiquette recap (one paragraph).
3. Ratified deviations + supersession-patch candidates.
4. Open items (deferred verifications; out-of-spec artifacts; un-raised OQs).
5. State of the integration branch (N commits ahead; named branches; worktree path).
6. Next steps (next iteration's blockers, if any).

## Common pitfalls

| Pitfall | Fix |
|---------|-----|
| Operator edits files in the operator worktree mid-execution | Don't. Use the integration worktree. |
| Two subagents in a round touch the same file | Serialize one into the next round. |
| Subagent report contradicts the diff | Trust the diff. Update your planning-doc bullet from the diff. |
| `--ff-only` fails | Base diverged. Stop. Investigate before merging. |
| Subagent skipped reading binding context | Prompt wasn't strict enough. Tighten for next iteration. |
| Deferred verification forgotten | Surface in Phase 4 recap as an open item. |
| Stray verification scripts block `git worktree remove` | Prompt's Commit section requires `git status` cleanliness check before staging. |
| Verification green on host, red in production | Prompt didn't pin runtime env. Add production pin set under "Resolved-for-you decisions" or "Runtime environment". |
| Operator-env edits mixed into feature commits | Land operator-env changes as separate `infra:` commits on base before fan-out (or forward-merge mid-execution). |
| Cross-cutting fix surfaced mid-execution | Fix operator-side, record as supersession patch, continue. Don't retroactively edit prior subagent prompts. |
| Operator commits planning bullets on the base branch instead of integration | Phase 5 `--ff-only` will fail. Operator worktree is read-only Phase 1→Phase 5; use `-C <integration-worktree>` for all planning commits. Per-round check: `git log <base>..HEAD --oneline` on operator worktree must be empty. |

## Success criteria (must all be true at end of Phase 5)

- Base branch advanced by exactly the integration branch's commit set.
- Iteration completion checklist fully checked (or explicit deferral with reason).
- No per-issue feature branches remain.
- Only the operator worktree exists.
- User has received the recap.

## Recovery patterns (when something goes wrong)

| Symptom | Recovery |
|---------|----------|
| Phase 5 `--ff-only` fails (base ↔ integration diverged) | Tag both branch tips (`backup/<branch>-pre-rebase`), rebase base onto integration. Pre-push only. See Standard Procedure § "Operator recovery patterns" Pattern B. |
| Per-round exit check shows commits on operator worktree | Cherry-pick the misplaced commit(s) onto integration, then `reset --hard HEAD~N` on the base branch. Pattern C. |
| Botched rebase | `git rebase --abort` (if mid-rebase) or `git reset --hard backup/<branch>-pre-rebase` (if completed). Pattern D. |
| Accidentally-deleted branch | `git reflog` to find the SHA, `git branch <name> <sha>` to recreate. Patterns A (backup tags) bypass entirely. |
| Divergent commits already pushed to shared remote | Rebase is unsafe. Use non-rewriting merge commit (Pattern B.2) or accept the deviation and document. |

**Universal precondition:** all rebase / reset / branch-delete recovery is safe only in the pre-push window (`git branch -vv | grep '<base>'` shows "ahead N" — N covers all divergent commits). Past that window, rewriting history breaks downstream consumers.

**Universal first step before any history mutation:** tag the current state (`git tag backup/<branch>-pre-<operation>-<date>`). Costs nothing; provides a stable handle if recovery itself needs recovery.

**Full Details:** [[ai-brain/meta/procedures/multi-agent-iteration-execution/standard-procedure]].
