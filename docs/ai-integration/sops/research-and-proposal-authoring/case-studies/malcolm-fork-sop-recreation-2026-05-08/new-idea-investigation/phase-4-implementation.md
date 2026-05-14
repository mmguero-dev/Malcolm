# Phase 4 — Implementation guide

## Metadata

```yaml
type: sop
sop: new-idea-investigation
version: 0.1
status: draft
last_updated: 2026-05-08
maintainer: fork maintainers
```

**Goal**: Decompose the approved proposal into atomic (or semi-atomic) units of work that a human or LLM agent can pick up and execute one at a time, in order, without losing the thread.

**Inputs**: `proposals/prop-<slug>/proposal.md` (status: approved) + everything it cites.

**Output**: `proposals/prop-<slug>/implementation.md`

## What "atomic" means here

A task is **atomic** if all four hold:

1. **One concern.** Touches one subsystem at one level of abstraction. ("Add the LangGraph state graph for the ask flow" — yes. "Migrate the agent loop to LangGraph and update the widget" — no.)
2. **Bounded duration.** Fits in a single Claude session (rough rule: ≤ 2000 lines changed, ≤ 8 files touched, ≤ 2 hours of focused work).
3. **Independently verifiable.** Has a check the executor can run that confirms "this task is done" without running the whole feature end-to-end.
4. **Reversible in isolation.** Reverting just this task leaves the codebase in a sensible state (even if the larger feature is incomplete).

A task is **semi-atomic** if it satisfies 1, 2, and 4 but not 3 — its verification depends on a sibling task being done. Mark these explicitly so the executor knows.

If a task fails any of (1)–(4), split it.

## Required structure of `implementation.md`

Use [`templates/implementation-guide.md`](templates/implementation-guide.md). Sections:

1. **Metadata block** (required, see SOP catalog schema): `sop`, `sop_version`, `phase: 4`, `slug`, `status` (`draft` / `approved` / `in-progress` / `done` / `abandoned`), `created`, `updated`, `model`, `author`. Plus a separate line linking to the source `proposal.md`.
2. **Summary**: one paragraph restating what's being built and why, so the doc stands alone.
3. **Pre-flight**: things that must be true *before* task 1 starts — env vars, branches, dependencies, mental models. Include checks the executor can run.
4. **Task list**: numbered, dependency-ordered. Each task in the format below.
5. **Cross-cutting verification**: end-to-end checks that span tasks, run after the relevant tasks complete (e.g. "After tasks 6, 7, 8: run integration test X").
6. **Rollback plan**: if the whole effort needs to be backed out, what's the order? Are there points of no return (data migrations, deleted files in committed history)?
7. **Open from the proposal**: if the proposal punted decisions, list them here with the chosen default the implementation will assume.

## Task format

Each task gets a numbered subsection:

```
### Task N — <imperative one-liner>

- ID: T<NN> (zero-padded so T07 sorts before T10)
- Status: pending | in-progress | done | blocked | dropped
- Depends on: T<NN>, T<NN>  (or "none")
- Atomicity: atomic | semi-atomic (if semi, name the sibling task it pairs with)
- Files: list of file paths to create / modify / delete
- Estimated size: S (≤ 100 lines) / M (100–500) / L (500+, consider splitting)

**What:** one paragraph describing the change.

**Why (citation):** one line linking to the section of proposal.md this serves.

**How (sketch):** 3–8 bullets — algorithm, key data structures, control flow. Pseudocode only when control flow is non-obvious.

**Acceptance criteria:**
- [ ] concrete check 1
- [ ] concrete check 2

**Verification command(s):**
   <shell command(s) the executor runs to confirm acceptance>

**Risk / gotchas:** anything to watch out for (race conditions, file-locking, env-var precedence, etc.).
```

## Ordering rules

- **Topological by dependency.** A task can only depend on tasks earlier in the list.
- **Boring before exciting.** Scaffolding (new dirs, new module skeletons, dependency adds) before the load-bearing logic.
- **Read-only before destructive.** Add the new code path before deleting the old one. Two tasks: "T10 add new X", "T11 remove old X" — never one task that does both.
- **Group by reversibility.** Cluster tasks that share a rollback unit, so partial work doesn't leave the repo in an unrecoverable state.

## Sizing the breakdown

For most investigations, the right cardinality is **8–25 tasks**.

- < 8 tasks: probably not atomic enough. Look for tasks doing more than one concern.
- > 25 tasks: probably over-decomposed. Look for trivial tasks that should be merged ("create empty file" + "add docstring" → one task).
- > 40 tasks: the proposal is too big. Push back: ask the human if this should be split into multiple proposals.

## Cross-cutting concerns to surface

The breakdown agent should explicitly look for these and either thread them through tasks or call them out in pre-flight / cross-cutting verification:

- **Tests.** Every load-bearing task should either include or be paired with a test task. No "T20: add tests for everything at the end."
- **Docs.** Updates to `AI_BRANCH_OVERVIEW.md`, `CLAUDE.md`, `README.md`, etc. should be tasks of their own, not bolted onto code tasks.
- **Migrations.** Schema changes, env-var renames, file moves — explicit tasks with rollback notes.
- **Audit / observability.** If the proposal touches the audit path (`audit.py`) or adds new operations worth logging, those audit hooks are tasks.
- **Security gates.** New routes / new env vars / new external calls each get their own task explicitly listing the security review.

## Phase 4 gate

Present:

```
Implementation guide: <slug>
Total tasks: N
Size distribution: <S>/<M>/<L>
Critical path length: <number of dependency-ordered tasks on the longest path>
First 3 tasks: <T01 title>, <T02 title>, <T03 title>
Rollback complexity: trivial | moderate | involved

Full guide: docs/ai-integration/proposals/prop-<slug>/implementation.md
```

Ask:
- "Approve, start executing?"
- "Approve, but I'll execute later — file under done."
- "Revise — split task X / merge tasks Y, Z / reorder."
- "Reject — proposal needs to change first."

On approval and immediate execution, the human (or agent) starts working through tasks T01, T02, ... — updating each task's `Status:` field as they go. The implementation guide is the source of truth for "where are we"; do not maintain a parallel TODO list.

## Anti-patterns

- **Catch-all tasks.** "T17: misc cleanup". Either it has acceptance criteria or it doesn't exist.
- **Trailing test task.** "T22: add tests for tasks 5–18." Tests are paired with the code, not deferred.
- **Skipping pre-flight.** If the human ends up pip-installing something the guide didn't mention, pre-flight failed.
- **Overly clever ordering.** If the dependency graph requires a sticky note to follow, it's wrong. Linearize harder.
- **Acceptance criteria that say "works".** "The agent loop works" is not a check. "`pytest api/project/ai/tests/test_loop.py::test_workflow_threading` passes" is.

## Agent invocation guide

```
1. Read this file + the approved proposal at proposals/prop-<slug>/proposal.md.
2. Re-read every research note that the proposal cites. Take notes on anything implementation-relevant the proposal didn't surface.
3. Sketch a draft task list (in conversation, not in the file yet) of 8-25 tasks. Check ordering, atomicity, sizing.
4. Copy templates/implementation-guide.md → proposals/prop-<slug>/implementation.md
5. Fill out the file fully — every task gets every field.
6. Self-review: each Phase 1 success criterion is reachable through the task list; each section in the proposal Approach has at least one task implementing it.
7. (Optional) dispatch a code-reviewer subagent against the implementation.md for atomicity / dependency-ordering review.
8. Present the gate block.
```

## Hand-off contract — to execution

Execution can begin when:

- [ ] `implementation.md` exists, all tasks have all fields.
- [ ] Pre-flight section exists and the human has done the pre-flight steps.
- [ ] Task ordering is acyclic and topological.
- [ ] Acceptance criteria are concrete and verifiable.
- [ ] Rollback plan exists.
- [ ] Human has approved the gate.

If any are missing, the implementation guide is not ready to execute.
