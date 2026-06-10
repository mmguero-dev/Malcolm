---
title: Subagent Prompt Template
type: note
permalink: ai-brain/meta/procedures/multi-agent-iteration-execution/agents/subagent-prompt-template
version: "1.1"
tags:
- agent-prompt
- template
- sop
- execution
- multi-agent
- worktree
---

# Subagent Prompt Template — Per-Issue Execution

This is the canonical prompt the **operator** sends to a subagent when fanning out an iteration. Every subagent invocation in Phase 2 of the `multi-agent-iteration-execution` SOP uses this template.

The template is **deliberately self-contained**: a subagent has no memory of prior turns and no access to the operator's running state. The prompt has to carry every fact the subagent needs in order to land its issue correctly.

---

## Template (copy and fill in the `<…>` placeholders)

```
You are executing issue **<ISSUE-ID>** from the <INITIATIVE-NAME> planning tree
(`<initiative-slug>`). You are operating on <PROJECT-NAME> at
`<absolute path to operator's repo>`.

## Worktree etiquette (mandatory)

The repo currently has these worktrees (do NOT touch any of them):
- `<operator worktree>` — branch `<base-branch>` (parent's checkout)
- `<integration worktree>` — branch `<integration-branch>` (M<X>-I<Y> integration;
  the parent merges your work here)
<For each concurrent subagent in the same round, list its worktree:>
- `<concurrent subagent's worktree>` — running issue <SIBLING-ID>; leave it alone

**First action**: create your own worktree branched off the integration branch:

```bash
git -C <operator-worktree-absolute-path> worktree add \
  -b <initiative-slug>/<ISSUE-ID> \
  <new worktree absolute path> \
  <integration-branch>
```

All edits and `git` commands MUST happen inside `<new worktree absolute path>`.
Do not push. Do not edit anything in the other worktrees.

## Issue spec (verbatim from `<absolute path to iteration file>`, issue <ISSUE-ID>)

> <paste the bullet block verbatim — Description, Labels, Effort, Blocks,
>  Blocked by, Open Questions, Notes>

## Resolved-for-you decisions

<List any ambiguity the operator has pre-adjudicated. The subagent applies these
without raising a new OQ. Each entry includes the decision + the reasoning so the
subagent can defend it in their report. Examples:>

- **Naming convention X vs Y**: use X (the iteration spec wording wins over the
  proposal text because <reason>). Note the divergence in your "Planning-doc
  updates suggested" section so the parent records it.
- **Default-value choice for field Z**: use <value>; the rationale is <reason>.

## What to read first (binding context)

<List with absolute paths and L<start>-L<end> ranges where applicable. Subagents
that skip this section bind too loosely to the spec.>

1. `<file>` — <one-line on what's there and why it matters>
2. `<file>:L<start>-L<end>` — <one-line>
3. ...

## What to do

<Step list with explicit file paths. Be concrete.>

1. ...
2. ...

## Scope discipline (when applicable)

<If this issue could over-reach into work that belongs to a sibling/successor
issue, name those edges explicitly and tell the subagent NOT to do them.
Example: "Sub-schemas X, Y, Z are defined in M<X>-I<Y>-05 — not here. Use
forward references." This prevents scope creep.>

## Runtime environment (when applicable)

<Include this section ONLY when this issue's verification step runs
language-runtime checks (tests, type-check, compile). The operator's host
environment is NOT a reliable proxy for production: it may have newer
libraries than production pins, or lack libraries that production has.
Tests passing against the host can fail against production.

Name the production dependency pin set the subagent must resolve against.
Examples of what to write here:

- "Build a worktree-local Python venv with these pins (mirrors production):
  `langgraph==1.2.4`, `langchain==1.3.4`, `langchain-core==1.4.2`, ...
  Use `uv venv` + `uv pip install --python .venv/bin/python ...`; do NOT
  fall back to the host environment."
- "Run tests via `cd <subdir> && PYTHONPATH=. .venv/bin/python -m pytest <path>`
  — do not invoke the system pytest."

Omit this section when the verification is environment-agnostic (file
existence, grep audits, docstring checks).>

## Verification

<Acceptance check the subagent runs. Distinguish:
 - what they MUST verify and report results for,
 - what they should attempt best-effort and skip cleanly if env doesn't cooperate.
 Be explicit about what gets deferred — these become the parent's Phase 3 work.>

- `<command>`: <pass criterion>
- `<command>`: <pass criterion, or "skipped — defer to parent if X">

## Commit

**Before staging**: run `git status` and confirm the working tree contains
ONLY the files you intend to commit. If verification produced stray
scripts (`_smoke_test.py`, ad-hoc debug files, scratch outputs), delete
them. A dirty tree blocks `git worktree remove` in the operator's
post-merge teardown.

Stage `<files>` and create one commit using a HEREDOC for the message:

```
<ISSUE-ID>: <imperative-mood subject line, max 70 chars>

<2-4 line body explaining what landed and why. Reference the issue, the
proposal phase, and any deviations from the spec. Don't restate the diff.>

Refs <initiative-slug> <proposal-phase>; iteration plan <ISSUE-ID>.

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>
```

Do not push the branch. Do not modify CLAUDE.md or any planning file.

## Report back (final reply IS the report; this exact format, NO preamble)

```
## <ISSUE-ID> — execution report

**Branch:** <initiative-slug>/<ISSUE-ID>
**Worktree:** <full absolute path>
**Commit SHA:** <short-sha>

### Files changed
- <path>: <one-line description>
- ...

### Decisions / deviations
- <each non-trivial decision, with reasoning>

### Verification attempted
- <command>: <result; include version numbers and key outputs when relevant>

### Acceptance status
- <each acceptance criterion: pass | fail | skipped — reason>

### Open issues / blockers
- (concerns, follow-up, or "none")

### Planning-doc updates suggested
- <text the parent should append to the iteration file or milestone-index;
  include anything that needs to be recorded for the audit trail or that
  downstream issues will inherit as decisions>
```

Be terse. Do NOT include any text outside the report block.
```

---

## How the operator uses this template

1. Open the iteration file (`planning/<initiative-slug>/M<X>-<name>/iteration-<N>-<name>.md`).
2. For each issue in the current round, copy this template into an Agent invocation.
3. Fill in:
   - `<ISSUE-ID>`, `<INITIATIVE-NAME>`, `<initiative-slug>` from the iteration's frontmatter / index.
   - Worktree paths from `git worktree list` and the planned per-issue worktree paths.
   - The verbatim issue spec block from the iteration file (paste exactly — do not paraphrase).
   - Resolved-for-you decisions from the operator's Phase 1 adjudication notes.
   - Binding-context paths from the issue's Notes field + the iteration's "Documentation references consulted during planning" section.
   - Step list — concrete, file-path-explicit. Avoid generic guidance.
   - Verification — what's mandatory vs deferred.
   - Commit message body — fill in the proposal-phase reference.
4. **Send all Agent invocations for the round in a single message** so they run in parallel.

The operator's prompt-writing rule of thumb: a colleague who just walked into the room — has not seen the prior conversation, has not been working on this initiative — must be able to land the issue cleanly with only this prompt as input.

## Common prompt anti-patterns to avoid

| Anti-pattern | Why it fails |
|--------------|--------------|
| Paraphrasing the issue spec instead of pasting verbatim | The iteration file is the binding source — paraphrase introduces drift |
| "Read the proposal" without line ranges | Subagents skim; line ranges force them to anchor on the right text |
| Leaving naming/pin/value ambiguities unresolved | Subagent raises an OQ mid-execution or guesses badly; round stalls |
| Generic "verify your work" without acceptance commands | Subagents declare success too readily; verification has to be concrete |
| Report-back format without exact field list | Subagents return prose that the operator can't compare across rounds |
| Allowing pushes or planning-doc edits | Subagents step on the operator's audit trail; merge conflicts in planning files |
| Letting subagents resolve scope-creep ambiguities themselves | The spec was reviewed for a reason; subagent decisions don't get reviewed |
| Skipping the `git status` cleanliness check before commit | Stray verification scripts left in the worktree block `git worktree remove`; operator teardown stalls |
| Omitting the production dependency pin set for runtime checks | Subagent resolves against the host environment; verification passes locally but breaks in production |
| Skipping line-range verification when pasting binding context | Stale `:L<start>-L<end>` ranges send the subagent to wrong code |

## When the template needs an extension

Some issues are unusual enough to warrant an addition to the template — e.g., issues that author a long-form artifact (an ADR, a research note) often benefit from a **Self-review checklist** section that the subagent must run before commit. See the M1-I1-02 prompt in the iteration-1-foundation-and-state.md execution history for an example of how this looks in practice.

Document any standing extensions in this file's "Optional sections" appendix (below) and update the CHANGELOG.

## Optional sections

These are added when the issue's nature calls for them. They are not required by the template.

### Self-review checklist

For issues that author a long-form document (ADR, research note, design doc). Include a numbered checklist of properties the document must have (e.g., "(a) Override framing reads as a deliberate, time-bounded choice — not a quiet reversal"). The subagent runs the checklist before committing and reports each item as `PASS | concerns: …` in their report under a `### Self-review checklist` section.

### Inherited decisions

For issues mid-chain that build on a predecessor (e.g., M1-I1-05 extends agent/state.py created in M1-I1-04). Include a numbered list of decisions ratified by the predecessor's execution that this issue MUST honor. The subagent reports compliance on each in a `### Inherited-decision compliance` section.

### File-organization decision

For issues that may grow a file past a comfortable size. Include a one-paragraph note explaining the file-split threshold (e.g., "stay in `state.py` unless the line count exceeds ~400") and ask the subagent to report their decision and rationale in a `### File-organization decision` section.
