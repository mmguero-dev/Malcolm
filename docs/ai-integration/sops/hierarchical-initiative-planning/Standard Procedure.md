---
title: Standard Procedure
type: note
permalink: meta/procedures/hierarchical-initiative-planning/standard-procedure
version: 1.3
tags:
- standard-procedure
- sop
- planning
- project-management
- milestones
- iterations
- multi-agent-review
- open-questions
---

# Hierarchical Initiative Planning - Standard Procedure

## Overview

This SOP turns a large proposal or research document into a review-hardened, execution-ready plan tree organized as **Milestones > Iteration Cycles > Issues**, with a full audit trail of open questions and built-in multi-agent review gates.

**When to use this SOP:**

- The initiative spans multiple milestones or phases (too large for a single `/speckit.plan`).
- Execution will take weeks-to-months and will likely be paused and resumed.
- Multiple open questions must be resolved during planning without losing history.
- You want independent agent reviews to harden the plan before issues are tracked.

**When NOT to use this SOP:**

- Single-feature work — use spec-kit (`/speckit.specify`, `/speckit.plan`, `/speckit.tasks`).
- A proposal doesn't yet exist — author one first using the upstream `research-and-proposal-authoring` SOP at `basic-memory://meta/procedures/research-and-proposal-authoring/standard-procedure`.
- Short, linear tasks that fit in a single iteration.

**Relationship to other SOPs:**

- **Upstream**: `research-and-proposal-authoring` (v1.0+, authored 2026-05-04). Its Phase 8 handoff checklist satisfies this SOP's Phase 1 input contract. See `basic-memory://meta/procedures/research-and-proposal-authoring/standard-procedure`.
- **Sibling**: spec-kit workflow (per-feature). This SOP operates one level above spec-kit.
- **Downstream**: execution-time SOPs (development session resumption, etc.).

**Total time**: 4-16 hours depending on initiative size. A small (2-3 milestone) initiative takes ~4 hours; a large (8-12 milestone) initiative takes 12-16 hours spread across multiple sessions.

---

## Core Concepts

### Hierarchy

```
Initiative (the overall proposal)
 └── Milestone          (coherent phase with a single high-level goal)
      └── Iteration     (coherent batch of work within a milestone)
           └── Issue    (atomic unit of work, implementable by one dev)
```

### Issue ID Format

`M<milestone>-I<iteration>-<sequential>` — e.g., `M1-I1-01`, `M3-I2-04`.

Every issue has a globally unique ID that encodes its place in the hierarchy. IDs are stable: if an issue is removed, its ID is retired (not reused). If an issue is split, children get new IDs (`M1-I1-04a`, `M1-I1-04b`) referencing the parent.

### Review Gates

Three review types, each performed by a subagent using a prompt template stored in the `agents/` subfolder:

1. **Iteration review** — after an iteration's issues are defined.
2. **Milestone review** — after all iterations in a milestone are defined and each iteration has passed review.
3. **(Implicit) Open-questions audit** — performed inline during iteration and milestone reviews; no separate agent.

### Open Questions as First-Class Artifacts

Every open question gets its own file with a full investigation and resolution history. Questions explicitly block issues and milestones. No milestone reaches `ready` status with unresolved blocking questions unless an explicit **risk-acceptance override** is recorded.

### Tracker Abstraction

The plan artifacts are the source of truth. At the end of planning, issues can be exported to GitLab, GitHub, or remain as basic-memory notes. The SOP is tracker-agnostic until the export step.

### Documentation Review (Cross-Cutting Mandate)

**Before drafting any iteration or issue, planners MUST search the project's existing documentation for content relevant to the work being planned.** This rule is cross-cutting — it applies in Phase 3 (deriving milestones), Phase 4 (planning iterations and issues), and Phase 7 (resolving OQs).

**Sources to scan:**

- `docs/{category}/{component}/AGENTS.md` — per-component contracts
- `docs/adr/` — architectural decisions (binding rules)
- `docs/certificates/`, `docs/infrastructure/`, etc. — cross-cutting standards
- `docs/proposals/` — recently merged proposals that may contain binding patterns
- `docs/procedures/` — operational SOPs
- basic-memory `projects/<project>/{plans,reviews,research,incidents}/` — historical context
- For cross-repo dependencies: the corresponding paths in the sibling repo

**If the planning is influenced by anything found, cite the source as an anchored permalink** in the issue's `Notes` field (or in the iteration's preamble for cross-cutting references). Permalinks must capture the *form-at-time-of-reference* so future reviewers can verify the planning was sound against the docs as they then existed.

**Permalink format table:**

| Source type | Format | Example |
|---|---|---|
| In-repo (current project) | `<git-host>:<group>/<repo>@<short-sha>:<path>[:L<start>-L<end>]` | `gitlab.skynet:AIGENTIC/clusterbase-holos@7a9b943:docs/certificates/certificate-management.md:L72-L129` |
| In-repo (other project) | `<git-host>:<group>/<repo>@<short-sha>:<path>` | `gitlab.skynet:AIGENTIC/clusterbase-kubespray@abc1234:extra_playbooks/vault-secrets.yml` |
| basic-memory note | `basic-memory://<permalink>` | `basic-memory://meta/procedures/hierarchical-initiative-planning/standard-procedure` |
| Web (external) | `<url> (retrieved YYYY-MM-DD)` | `https://cert-manager.io/docs/configuration/ca/ (retrieved 2026-04-29)` |

**Why anchored permalinks matter:** A planning artifact can outlive the documentation it cites. If a doc is rewritten between when an iteration was planned and when it executes, an unanchored reference becomes ambiguous (or actively misleading). Anchoring via commit SHA (or basic-memory's append-only model) lets a future reader retrieve the *exact* document state the planner was reasoning against.

**Enforcement:** the iteration-reviewer and milestone-reviewer agent prompt templates include explicit dimensions that flag unanchored "documented pattern" or "established convention" references. Treat unanchored doc references the same as a missing sizing-rationale on a Section 1 outlier — soft warn → revise if feasible.

**Originated:** v1.1 (2026-04-29) — promoted from a Phase 6 (clusterbase-holos) project-local supplement after a real incident where an iteration was planned without consulting an existing MUST-use standard, leading to architectural rework. See `basic-memory://meta/procedures/hierarchical-initiative-planning/changelog` for full provenance.

---

## Directory Structure

All planning artifacts live in a `planning/` directory under the project's proposal folder (or wherever the team keeps initiative docs).

```
planning/
  AGENTS.md                              # Project-specific workflow overview (optional,
                                         # generated from this SOP's template)
  milestone-index.md                     # Master index of milestones + planning status
  tracker-config.md                      # Records the chosen tracker (gitlab/github/basic-memory)
                                         # and any project-specific label conventions
  labels.md                              # Effective label set for this initiative
  open-questions/
    index.md                             # Auto-generated status dashboard
    OQ-001-<slug>.md
    OQ-002-<slug>.md
    resolved/                            # Resolved questions moved here
      OQ-001-<slug>.md
    deferred/                            # Deferred questions moved here
      OQ-005-<slug>.md
  M1-<milestone-name>/
    iteration-1-<name>.md
    iteration-2-<name>.md
    review-iteration-1-<name>.md         # Current (latest) review
    review-iteration-1-<name>-r1.md      # Archived Round 1 review (if revised)
    review-iteration-2-<name>.md
    review-milestone.md                  # Milestone-level review
    risk-acceptance-log.md               # Override records (if any)
  M2-<milestone-name>/
    ...
```

**Naming:** folder/file names use permalink-safe naming (lowercase, hyphens) per workspace CLAUDE.md conventions. Rich titles go in frontmatter.

---

## The 9-Phase Process

```
Phase 1: Intake & Tracker Choice       (15-30m)
Phase 2: Initialize Planning Tree      (15-30m)
Phase 3: Derive Milestones             (30-60m)
Phase 4: Plan Iteration Cycles         (60-120m per milestone)
Phase 5: Iteration Review Loop         (20-45m per iteration)
Phase 6: Milestone Review              (30-60m per milestone)
Phase 7: Open-Question Resolution Pass (30-90m)
Phase 8: Tracker Export                (30-90m, optional)
Phase 9: Case Study Capture            (5-45m, conditional, often skipped)
```

Phases 4-6 repeat per milestone. Phase 7 runs continuously; a dedicated pass happens before export. Phase 9 invokes the shared `case-study-capture` sub-procedure and runs only when its decision gate trips.

---

### Phase 1: Intake & Tracker Choice (15-30m)

**Purpose**: confirm the proposal is ready to plan against and decide where issues will ultimately be tracked.

**Steps:**

1. **Confirm the proposal exists and is stable.** Read the proposal end-to-end. If it's still evolving, stop — planning a moving target wastes effort. Ask the user to stabilize the proposal first.
2. **Identify the proposal location** and the `planning/` directory (create if absent).
3. **Ask the user where issues should be tracked** once planning is complete:
   - `gitlab` — AIGENTIC-standard (`git@gitlab.skynet:...`)
   - `github` — public or private GitHub repo
   - `basic-memory` — tracked as notes only (suitable for pre-repo initiatives)
4. **Scan the target project for existing label conventions:**
   - If `gitlab`: query labels via `glab label list` or API, check `.gitlab/` directory.
   - If `github`: `gh label list`, check `.github/ISSUE_TEMPLATE/`.
   - If `basic-memory`: check existing issue notes under `projects/<project>/issues/` for emergent labels.
   - Also read `CONTRIBUTING.md`, `README.md` contribution sections.
5. **Record findings in `tracker-config.md`** — tracker choice, label conventions discovered, any gaps to reconcile with the standard label set (Phase 2). **Also record the SOP version** being used for this planning effort (e.g., `sop-version: 1.1`) in `tracker-config.md`'s frontmatter. The SOP is versioned at the package level (see `basic-memory://meta/procedures/hierarchical-initiative-planning/changelog`) — every plan tree carries the version it was authored against.

**Output**: `tracker-config.md` with tracker decision, discovered labels, and `sop-version` field.

---

### Phase 2: Initialize Planning Tree (15-30m)

**Purpose**: create the skeleton directory structure, index files, and labels file.

**Steps:**

1. Create `planning/` if absent (or confirm existing).
2. Create `open-questions/`, `open-questions/resolved/`, `open-questions/deferred/`.
3. Create `milestone-index.md` with the table header only (Phase 3 fills it).
4. Create `labels.md` by merging the **minimal generic label set** (below) with project-specific labels found in Phase 1.
5. Copy the `AGENTS.md` template from this SOP's `agents/AGENTS-template.md` into `planning/AGENTS.md`, substituting the initiative name. This gives contributors an in-repo workflow guide without re-reading the SOP.

**Minimal generic label set** (extend, don't replace, based on Phase 1 scan):

```
research            — investigation or decision-making needed
documentation       — documentation updates
testing             — tests, validation, benchmarking
security            — security-related
configuration       — configuration files, env, secrets
infrastructure      — deployment / ops
integration         — connecting two systems
blocked             — cannot proceed; external dependency
open-question       — tracks an OQ (applied during export)
```

Project-specific labels (languages, frameworks, subsystems) come from the Phase 1 scan.

**Output**: bootstrapped `planning/` directory ready for milestone derivation.

---

### Phase 3: Derive Milestones (30-60m)

**Purpose**: break the proposal into discrete milestones and record them in the master index.

**Steps:**

1. Read the proposal's phases, objectives, and sections. Identify natural milestone boundaries — each milestone should have a single, verifiable outcome. **Apply the sizing targets in [sizing-heuristics.md](sizing-heuristics.md) § 1** (milestones per initiative, children per parent, 100% rule). Any milestone outside the target ranges must carry a `sizing-rationale:` line in `milestone-index.md` notes.
2. For each milestone, draft:
   - **ID** (`M1`, `M2`, ..., ordered by intended execution sequence)
   - **Name** (kebab-case, short)
   - **One-line goal** (what is true when this milestone is done)
   - **Dependencies** (other milestone IDs that must complete first)
   - **Initial status**: `not-started`
3. Write all milestones into `milestone-index.md`:

```markdown
# Milestone Index

| ID | Name | Goal | Dependencies | Status | Folder |
|----|------|------|--------------|--------|--------|
| M1 | litellm | Deploy LiteLLM proxy with auth | — | not-started | [M1-litellm/](M1-litellm/) |
| M2 | langfuse | Deploy Langfuse, wire LiteLLM → Langfuse | M1 | not-started | [M2-langfuse/](M2-langfuse/) |
...
```

4. **Status lifecycle** (update as the milestone progresses through later phases):

| Status | Meaning |
|--------|---------|
| `not-started` | Milestone identified; no iterations defined |
| `in-progress` | Iterations being defined |
| `cycles-defined` | All iteration files created with issues |
| `reviews-complete` | All iteration + milestone reviews done |
| `ready` | Planning complete; ready for execution |
| `ready-with-override` | Planning complete but blocking OQ overridden via risk acceptance |

5. Create an empty folder for each milestone: `M1-<name>/`, `M2-<name>/`, ...

**Output**: populated `milestone-index.md` and empty milestone folders.

---

### Phase 4: Plan Iteration Cycles (60-120m per milestone)

**Purpose**: inside a milestone, define iterations and their constituent issues.

Work one milestone at a time. Mark the milestone `in-progress` in the index when starting.

**Steps:**

1. **Identify iteration boundaries.** Each iteration is a coherent batch of work with its own verifiable outcome. Iterations should be small enough to complete in 1-2 weeks of execution. **Apply the sizing targets in [sizing-heuristics.md](sizing-heuristics.md) § 1 and § 2** — specifically: 2–5 iterations per milestone, 6–10 issues per iteration, 8/80 rule on issues, vertical slicing (no horizontal "DB iteration" / "UI iteration"), noun test on issue names, single-child collapse. Outliers are allowed per § 3 with a `sizing-rationale:` line.
2. **Create one file per iteration** using this template:

```markdown
---
title: Iteration <N>: <Name>
type: note
permalink: <project>/planning/m<X>-<milestone>/iteration-<N>-<name>
sop-version: <X.Y>
tags: [planning, milestone-<X>, iteration]
---

# Iteration <N>: <Name>

**Milestone:** M<X> — <Milestone Name>
**Goal:** <concrete, verifiable outcome>
**Estimated Effort:** <sum across all issues>

## Prerequisites

- <iteration or milestone IDs that must complete first>

## Issues

### <ISSUE-ID>: <Issue Name>

- **Description:** <what needs to be done and why>
- **Labels:** <from labels.md>
- **Effort:** <XS | S | M | L | XL>
  - XS: < 1 hr
  - S: 1-4 hr
  - M: 4-8 hr
  - L: 1-3 days
  - XL: 3+ days
- **Blocks:** <issue IDs that cannot start until this is done>
- **Blocked by:** <issue IDs that must complete before this starts>
- **Open Questions:** <OQ-IDs this issue depends on, if any>
- **Notes:** <links to proposal sections, context>

### <ISSUE-ID>: ...
```

3. **Raise open questions as you go.** Whenever an ambiguity blocks issue definition, create a new OQ file (see Phase 7) and reference it in the issue's **Open Questions** field. Do not try to resolve the question inline — defer to Phase 7's resolution pass.
4. **Bidirectional linking rule:** every issue that references an OQ must appear in that OQ's `blocks-issues` list, and vice versa. This is verified by the iteration review agent.
5. When all issues for a milestone are drafted (across all iterations), update index status to `cycles-defined`.

**Output**: one iteration file per iteration cycle, fully populated with issues.

---

### Phase 5: Iteration Review Loop (20-45m per iteration)

**Purpose**: harden each iteration against an independent subagent's critique before moving on.

**Steps:**

1. **Deploy the iteration review agent** using the prompt template at `agents/iteration-reviewer.md`. Pass in:
   - Path to the iteration file
   - Milestone goal
   - Iteration goal
   - Paths to related OQ files (for bidirectional verification)
   - Path to `labels.md`
   - Path to [sizing-heuristics.md](sizing-heuristics.md) (reviewer applies § 1 targets, § 2 named rules, § 3 rationale evaluation, and § 4 iteration-reviewer checklist)
2. Agent produces `review-iteration-<N>-<name>.md` with verdict: `pass` | `pass-with-concerns` | `needs-revision`.
3. **Interpret the verdict:**
   - `pass` — move on.
   - `pass-with-concerns` — fix concerns if feasible; otherwise record as known risks in the iteration file and move on.
   - `needs-revision` — must revise.
4. **Revision loop (only if verdict was not `pass`):**
   - **Archive** current review: rename `review-iteration-<N>-<name>.md` → `review-iteration-<N>-<name>-r<round>.md`. Add a `**Superseded by:**` header pointing to the (upcoming) new review.
   - Revise the iteration file to address findings.
   - Re-run the review agent → new `review-iteration-<N>-<name>.md`.
   - Repeat until `pass` or concerns are explicitly accepted.
5. Only archive if the iteration was actually revised. A `pass` with no changes needs no archive.

**Output**: one current review file per iteration (plus archived rounds if any).

---

### Phase 6: Milestone Review (30-60m per milestone)

**Purpose**: higher-level critique of the full milestone plan.

**Preconditions**: all iteration files in the milestone exist, all have current reviews with verdict `pass` or `pass-with-concerns`.

**Steps:**

1. **Deploy the milestone review agent** using `agents/milestone-reviewer.md`. Pass in:
   - Milestone folder path
   - Milestone goal
   - All iteration files and all iteration review files
   - `open-questions/index.md`
   - `milestone-index.md` (for cross-milestone integration checks)
   - Path to [sizing-heuristics.md](sizing-heuristics.md) (reviewer applies § 1 targets, § 2 named rules, § 3 rationale evaluation, and § 4 milestone-reviewer checklist)
2. Agent produces `review-milestone.md` with verdict: `ready` | `needs-iteration-revision` | `needs-restructuring`.
3. **Revision loop:**
   - `needs-iteration-revision` — revise specific iterations, re-run Phase 5 for each, then re-run milestone review.
   - `needs-restructuring` — more serious; may require redefining iteration boundaries. Treat as a Phase 4 redo for this milestone.
4. Update milestone-index status to `reviews-complete`.

**Output**: `review-milestone.md` and milestone advanced toward `ready`.

---

### Phase 7: Open-Question Resolution Pass (30-90m)

**Purpose**: drive blocking open questions to resolution or explicit deferral/override. Runs continuously during planning and as a dedicated pass before tracker export.

**See the dedicated "Open Questions Sub-Procedure" section below for full detail.**

**Phase-7 exit criteria:**

- Every OQ in `open-questions/` has a current status.
- Every OQ blocking a milestone whose status is being advanced to `ready` is either `resolved`, `deferred` with rationale, or has a **risk-acceptance override** recorded in that milestone's `risk-acceptance-log.md`.
- `open-questions/index.md` is regenerated from the individual OQ files.

---

### Phase 8: Tracker Export (30-90m, optional)

**Purpose**: create tracker-side artifacts (GitLab/GitHub issues or basic-memory notes) from the plan.

**Steps depend on tracker choice from Phase 1:**

**GitLab:**
1. For each milestone → create GitLab milestone.
2. For each issue → create GitLab issue. Labels from `labels.md`. Description links back to the iteration file and any OQs.
3. For each OQ with status `open` or `investigating` → create issue labeled `open-question`.
4. Set up dependency links via GitLab's issue-blocks feature.
5. Update each iteration file with back-references to GitLab issue IDs.

**GitHub:**
1. Equivalent steps using `gh issue create`. Use GitHub milestones and labels. Use task-list checkboxes or dependency tools for blocks/blocked-by.

**basic-memory:**
1. Create issue notes under `projects/<project>/issues/`, one per issue.
2. Create OQ notes under `projects/<project>/open-questions/`.
3. Use permalinks for cross-references.

**Always:** update `tracker-config.md` with a mapping table (plan-side ID ↔ tracker ID) so future updates stay in sync.

**Output**: tracker-side artifacts and reverse mapping.

---

### Phase 9: Case Study Capture (5-45m, conditional)

**Purpose**: turn this planning execution into a case study artifact (in `case-studies/`) if the execution surfaced something worth recording. Most executions skip; the decision gate filters routine runs out.

This phase invokes the shared **`case-study-capture`** sub-procedure at `basic-memory://meta/procedures/case-study-capture/standard-procedure`. See that sub-procedure for the 4-step process.

**Decision gate triggers** for this SOP specifically (any one is sufficient):

1. An iteration or milestone review verdict reached `needs-revision` more than once
2. An open question's resolution reversed a previously-resolved OQ (supersession chain inside planning)
3. A risk-acceptance override was invoked
4. The SOP version itself was upgraded mid-flight (as Phase 6 ML did with v1.0→v1.1)
5. A milestone or iteration boundary was significantly redrawn after planning was complete
6. Cross-cutting integration points surfaced that the proposal did not enumerate
7. First execution against a new SOP version
8. User explicit request

**Steps:**

1. **Run the decision gate.** Either trigger fires → proceed. Else → log skip in `tracker-config.md` and end Phase 9.
2. **Generate the digest** per `case-study-capture` step 2 (Layer 2 CLI when available; for now, the one-off pattern from `case-studies/analyze-sessions.py` is the documented fallback).
3. **Dispatch the synthesizer** using `case-study-capture/agents/case-study-synthesizer.md`. Save target: `meta/procedures/hierarchical-initiative-planning/case-studies/<slug>-<YYYY-MM-DD>.md`. Use a case prefix that doesn't collide with existing cases (existing: `Norns-F<N>` if you start fresh; reserve `M<N>-F<N>` for milestone-level findings).
4. **Cross-link**: if the case surfaces refinements that may inform a future v1.x of this SOP, add a `relates_to` from this SOP's CHANGELOG to the new case study.

**Output**: case study saved (or skip logged in `tracker-config.md`).

**Exit criteria:**

- Decision-gate verdict recorded
- If captured: case study filed in this SOP's `case-studies/` folder

---

## Open Questions Sub-Procedure

Open questions are first-class artifacts with a full auditable history. **Questions are never deleted**; they transition through states and are preserved as files.

### Lifecycle States

```
open ──────► investigating ──────► resolved
  │                │
  │                └──────────────► deferred
  └─────────────────────────────────► deferred
```

| State | Meaning | Can transition to |
|-------|---------|------------------|
| `open` | Raised; no owner yet | `investigating`, `deferred` |
| `investigating` | Owner assigned; actively worked | `resolved`, `deferred` |
| `resolved` | Decision recorded; immutable | (terminal) |
| `deferred` | Explicitly punted with rationale | (terminal) |

**Immutability rule:** once a question is `resolved`, the file is read-only. To reverse a decision, raise a new OQ citing the old one via `superseded-by`.

### File Schema (`OQ-<NNN>-<slug>.md`)

```markdown
---
id: OQ-001
title: <short question>
status: open | investigating | resolved | deferred
raised-by: <person or agent name>
raised-date: 2026-04-14
raised-during: <phase name, iteration ID, or review ID>
owner: <who drives resolution, or null if unowned>
decider: <who has authority to resolve>
blocks-issues: [M1-I2-03, M3-I1-01]
blocks-milestones: [M3]
tags: [architecture, security, ...]
resolved-date: null
resolution-decided-by: null
superseded-by: null
supersedes: null
---

# OQ-001: <question>

## Context
<why this question exists; what prompted it>

## Options Considered
- **Option A:** <desc> — pros / cons
- **Option B:** <desc> — pros / cons
- **Option C:** <desc> — pros / cons

## Investigation Log
<append-only log; never edit prior entries>

- 2026-04-14 (raised-by): initial question raised during Phase 4, M3-I1 planning
- 2026-04-15 (owner): initial research; Option A looks viable
- 2026-04-16 (review-agent): flagged during M1 review as blocking M1-I3-02

## Resolution
<only populated when status=resolved; immutable after>

**Decision:** <chosen option or custom resolution>
**Rationale:** <why>
**Decided by:** <person>
**Date:** <date>
**Impact on issues:** <which issues are unblocked; which need updating and how>

## Deferral
<only populated when status=deferred>

**Deferred to:** <future milestone, future initiative, or "never">
**Rationale:** <why safe to defer>
**Re-raise conditions:** <what would cause this to need re-raising>
```

### Blocking Relationships (Enforcement)

**Bidirectional linking** is the enforcement mechanism that prevents accidentally advancing past a blocking question.

- Every issue that depends on an OQ lists it in its **Open Questions** field.
- Every OQ lists the issues it blocks in its `blocks-issues` frontmatter.
- Every OQ that blocks completion of a full milestone lists the milestone in `blocks-milestones`.

**Enforcement points:**

1. **Iteration review agent** checks: for every issue in the iteration referencing an OQ, that OQ's `blocks-issues` must include the issue. Mismatches → review verdict `needs-revision`.
2. **Milestone review agent** checks: no `open` or `investigating` OQs in `blocks-milestones` of this milestone. Mismatches → verdict blocks advancing to `ready`.
3. **Status advancement rule in `milestone-index.md`:** a milestone cannot be manually marked `ready` while blocking OQs remain unresolved. The only path past this is the risk-acceptance override.

### Risk-Acceptance Override

When business needs require starting execution despite an unresolved blocking question, the override is recorded explicitly.

**Override procedure:**

1. Create or append to `M<X>-<milestone>/risk-acceptance-log.md`.
2. Record:
   ```markdown
   ## Override: OQ-<NNN> blocking M<X>-<milestone>

   **Date:** <date>
   **Decided by:** <person with authority>
   **Rationale:** <why proceeding is safer than waiting>
   **Mitigation:** <what's being done to reduce the risk>
   **Trigger to stop:** <what condition would force pausing execution to resolve the OQ>
   **OQ status at override:** <open | investigating>
   ```
3. Update the OQ file's Investigation Log with a new entry noting the override.
4. Set milestone status to `ready-with-override` (not `ready`) in `milestone-index.md`.

**Rules:**

- Override authority is the project lead or equivalent — document in `tracker-config.md` who can authorize.
- Override does NOT resolve the OQ; it stays `open`/`investigating` and must still be driven to resolution.
- Overrides are reviewed at the start of each execution session until resolved.

### Triage Cadence

| When | What |
|------|------|
| Start of each iteration-planning session | Review all `open` OQs; assign owners; transition ripe ones to `investigating` |
| End of each iteration | Review `investigating` OQs touching this iteration; resolve or defer |
| Before milestone review (Phase 6) | Ensure no `open`/`investigating` OQs block this milestone (or have explicit override in place) |
| Before tracker export (Phase 8) | Final audit; regenerate `open-questions/index.md` |

### Index File (`open-questions/index.md`)

Auto-generated dashboard. Never hand-edit.

```markdown
# Open Questions Index

**Last regenerated:** 2026-04-14

## Active

| ID | Title | Status | Owner | Blocks |
|----|-------|--------|-------|--------|
| OQ-002 | GPU node scheduling strategy | investigating | rcooley | M3-I1-02, M3 |
| OQ-007 | LiteLLM auth backend | open | — | M1-I1-03 |

## Resolved

| ID | Title | Resolved | Resolution |
|----|-------|----------|------------|
| OQ-001 | Storage class for Langfuse | 2026-04-10 | longhorn |

## Deferred

| ID | Title | Deferred | Rationale |
|----|-------|----------|-----------|
| OQ-005 | Multi-region failover | 2026-04-12 | Out of scope for v1 |
```

Regenerate with a simple script or manually at the end of each planning session.

### Moving Resolved / Deferred Files

When an OQ reaches a terminal state, move its file into the appropriate subfolder:

- `resolved/OQ-<NNN>-<slug>.md`
- `deferred/OQ-<NNN>-<slug>.md`

This keeps the top level of `open-questions/` focused on actionable items. Files are never deleted; terminal-state files remain accessible for audit.

---

## Agent Templates

Full agent prompt templates live in the `agents/` subfolder of this SOP:

- `agents/iteration-reviewer.md` — iteration cycle reviewer
- `agents/milestone-reviewer.md` — milestone-level reviewer
- `agents/AGENTS-template.md` — template to copy into a project's `planning/AGENTS.md`

These templates use plugin-style frontmatter so they can be either invoked as Task-tool prompts directly, or referenced by plugin-defined agents if the project uses the AIGENTIC plugin system. See each template for details.

---

## Success Criteria

| Metric | Target |
|--------|--------|
| Every milestone has a current review with verdict `ready` or `ready-with-override` | 100% |
| Every iteration has a current review with verdict `pass` or `pass-with-concerns` | 100% |
| Every issue referencing an OQ appears in that OQ's `blocks-issues` | 100% (bidirectional) |
| Every blocking OQ is either resolved, deferred with rationale, or overridden | 100% |
| Issue IDs are globally unique and never reused | 100% |
| Plan artifacts → tracker ID mapping exists (if exported) | 100% |

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Proposal keeps changing mid-planning | Stop. Stabilize the proposal first. Planning a moving target wastes effort. |
| Too many issues per iteration | Iteration is too large. Split into multiple iterations. |
| Effort estimates feel unreliable | Normal early on. Recalibrate after the first iteration is executed; update future estimates. |
| OQ-index.md drifted from OQ files | Regenerate. Never hand-edit the index. |
| Revision loop isn't converging | The issue may be ill-scoped. Consider splitting the iteration or raising an OQ to surface the real ambiguity. |
| Milestone review keeps flagging cross-milestone deps | Good — surface them as explicit dependencies in `milestone-index.md`. Adjust milestone ordering if needed. |
| Tracker labels conflict with plan labels | Reconcile in `labels.md`. Prefer tracker labels where they exist; extend only as needed. |
| Team wants to start execution early | Use the risk-acceptance override mechanism. Do not silently skip reviews. |

---

## Related Procedures

- **Creating Standard Operating Procedures** — used to create this SOP.
- **Development Session Resumption** — load project context when execution resumes.
- **Weekly Project Prioritization Review** — helps decide which initiative to plan next.
- **Spec-kit workflow** (`/speckit.specify`, `/speckit.plan`, `/speckit.tasks`) — per-feature planning, nested inside execution of a single iteration.
- **`research-and-proposal-authoring`** (upstream sibling, v1.0+, authored 2026-05-04) — produces the stable proposal that this SOP's Phase 1 consumes. Handoff seam: that SOP's Phase 8 checklist → this SOP's Phase 1 input.

---

## Version History

The full machine-readable changelog lives at `basic-memory://meta/procedures/hierarchical-initiative-planning/changelog`. This section is the human-readable summary.

- **v1.3** (2026-05-05): Added Phase 9 (Case Study Capture, conditional). Invokes the new shared `case-study-capture` sub-procedure (`basic-memory://meta/procedures/case-study-capture/standard-procedure`). Runs only when its decision gate trips (review verdict reached `needs-revision` more than once, OQ-resolution chain, risk-acceptance override invoked, SOP version upgraded mid-flight, etc.). Phase 9 is structurally additive — existing plans can adopt it (or not) without rework. SOP is now 9 phases.
- **v1.2** (2026-05-04): Documentation-only change — upstream sibling SOP `research-and-proposal-authoring` v1.0 was authored, closing the gap recorded in v1.0 and v1.1. References to "no proposal-writing SOP exists yet" replaced with forward links to the new SOP. No behavioral changes; existing plans unaffected.
- **v1.1** (2026-04-29): Added cross-cutting mandatory documentation-review-during-planning rule with anchored-permalink format. Iteration-reviewer dimension #15 and milestone-reviewer dimension #13 added to enforce. Phase 1 step 5 now records `sop-version` in `tracker-config.md`. Promoted from Phase 6 (clusterbase-holos) project-local supplement.
- **v1.0** (2026-04-14): Initial SOP extracted and generalized from Norns AI Platform planning workflow (`AGENTS.md` at `31.SMART_clustersetup-dev/docs/proposals/norns-ai-platform/planning/`).
