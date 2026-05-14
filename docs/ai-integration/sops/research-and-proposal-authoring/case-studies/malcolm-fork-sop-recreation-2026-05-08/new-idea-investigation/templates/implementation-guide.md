<!--
Template for a Phase 4 implementation guide.
Filename: docs/ai-integration/proposals/prop-<slug>/implementation.md
Replace <slug> and all placeholder text. Fill in every field of the Metadata
block. Delete this comment block.
-->

# Implementation guide — <human-readable title>

## Metadata

```yaml
sop: new-idea-investigation
sop_version: 0.1
phase: 4
slug: <investigation-slug>
status: draft           # draft | approved | in-progress | done | abandoned
created: YYYY-MM-DD
updated: YYYY-MM-DD
model: <model-id>       # e.g. claude-opus-4-7
author: agent <agent_id> | human <name>
```

- **Source proposal**: [`proposal.md`](proposal.md)

## Summary

One paragraph: what is being built, why, and what the reader needs to keep in mind while executing tasks. Stand-alone (don't require reading the proposal to start work).

## Pre-flight

Things that must be true before T01 begins.

- [ ] Branch created: `<branch-name>`
- [ ] Dependency installed: `<package> >=<version>`
- [ ] Environment variable set: `<NAME>=<value>` (where, why)
- [ ] Service running: `<service>` reachable at `<addr>`
- [ ] Read: <doc paths or file:line ranges that are mental-model load-bearing>

Pre-flight verification:
```
<shell commands the executor runs to confirm the above>
```

## Task list

### Task 1 — <imperative one-liner>

- **ID**: T01
- **Status**: pending
- **Depends on**: none
- **Atomicity**: atomic
- **Files**: `<path>` (new), `<path>` (modify)
- **Estimated size**: S | M | L

**What:** one paragraph describing the change.

**Why (citation):** [proposal.md § <section>](proposal.md#<section>)

**How (sketch):**
- Bullet 1
- Bullet 2
- Bullet 3

**Acceptance criteria:**
- [ ] concrete check 1
- [ ] concrete check 2

**Verification:**
```
<shell command(s)>
```

**Risk / gotchas:** ...

---

### Task 2 — <imperative one-liner>

- **ID**: T02
- **Status**: pending
- **Depends on**: T01
- **Atomicity**: atomic
- **Files**: ...
- **Estimated size**: S | M | L

**What:** ...

**Why (citation):** ...

**How (sketch):**
- ...

**Acceptance criteria:**
- [ ] ...

**Verification:**
```
...
```

**Risk / gotchas:** ...

---

<!-- Repeat for T03, T04, ... Aim for 8-25 total tasks. -->

## Cross-cutting verification

Checks that span tasks, run after the relevant tasks complete.

| After tasks | Check |
|---|---|
| T05, T06, T07 | `<command>` — confirms the new module loads and is registered |
| T10, T11 | `<command>` — confirms the migration path works end-to-end |

## Rollback plan

How to back out the whole effort, by phase:

1. Tasks T<N>–T<M> can be reverted by `git revert <range>`. No data side-effects.
2. Task T<X> performed `<irreversible thing>` — manual rollback is `<procedure>`.
3. ...

Points of no return:
- After task T<X>, ... (describe what becomes hard to undo)

## Open questions (carried from proposal)

Decisions the proposal punted, with the default this implementation assumes:

| Question | Default assumed | Where it shows up |
|---|---|---|
| ... | ... | T<NN> |

## Execution log

Update as tasks complete. Date + commit hash + one-liner per finished task.

- YYYY-MM-DD `<sha>` — T01 done
- YYYY-MM-DD `<sha>` — T02 done
