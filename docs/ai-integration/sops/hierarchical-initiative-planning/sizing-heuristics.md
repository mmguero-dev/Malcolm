---
title: Sizing Heuristics and Sanity Gates
type: note
permalink: meta/procedures/hierarchical-initiative-planning/sizing-heuristics
version: 1.1
tags:
  - planning
  - sop-companion
  - sizing
  - wbs
  - agile
---

# Sizing Heuristics and Sanity Gates

Companion reference to the
[hierarchical-initiative-planning Standard Procedure](basic-memory://meta/procedures/hierarchical-initiative-planning/standard-procedure).

The SOP is scope-first (decompose, then estimate), so the canonical work
breakdown structure (WBS) guardrails from PMBOK apply — blended with agile
sizing heuristics for the iteration / issue layers that WBS doesn't natively
cover.

This file is normative: Phase 3 and Phase 4 of the SOP must apply Section 1's
targets; Phase 5 and Phase 6 reviewers must apply Sections 3 and 4.

## 1. Numeric Targets

Every target below is a soft guideline with an escape hatch (Section 3). No
target is a hard block. The **warn** column is where the reviewer calls out a
concern; the **split/merge** column is where the plan requires a
`sizing-rationale:` line to proceed.

| Unit | Target | Warn | Hard split/merge signal |
|---|---|---|---|
| **Issue** (atomic unit of work) | 8–80h effort; fits in one iteration with slack | > ⅓ of iteration capacity, or not estimable | < 8h → merge; > 80h → split. Per PMBOK 8/80 rule. Agile equivalent: > 13 story points = split (Cohn). |
| **Issues per iteration** | 1–1.5 × team size (~6–10 for a typical small team) | < 3 or > 10 | 1-issue iteration → it's a story, not an iteration. Merge or justify. |
| **Iterations per milestone** | 2–5 iterations (6–12 weeks total) | > 6 iterations, or span > 3 months | 1-iteration milestone → it's an iteration, not a milestone. Milestone span > 6 months → split into sequential milestones. |
| **Milestones active concurrently** | 2–3 per quarter (Atlassian) | > 5 concurrent in-progress | Sequence them; parallelism across this many milestones is rarely real. |
| **Children per parent node** (any level) | 3–7 | 2 (collapsible?) or > 9 | 1 child → collapse into parent (PMBOK single-child rule). Miller's 7±2 as cognitive-load heuristic. |
| **Milestones per initiative** | 3–8 | > 12 | Consider staged sub-initiatives. |

### Capacity anchor

For the iteration-capacity ratio, "iteration capacity" is the sum of issue
effort estimates declared in the iteration file. Absent estimates, default to
team-size × iteration-length-in-days × 0.6 (accounting for non-coding overhead).

## 2. Named Rules (adopted verbatim)

The SOP adopts these established rules by reference. Reviewers cite them by
name in their findings.

### 100% Rule (PMBOK)

The sum of a parent's children must cover 100% of the parent's scope — no
gaps, no overlaps. Applied at every level: initiative → milestones, milestone
→ iterations, iteration → issues. Enforced by defining children as **outcomes**
(nouns), not actions (verbs). See also the noun test below.

### 8/80 Rule (PMBOK)

No work package (issue) should be less than 8 hours or more than 80 hours of
effort. Under 8h = administrative overhead exceeds execution value. Over 80h =
unreliable estimates and hidden risk.

### Single-Child Collapse (PMBOK)

If a parent has exactly one child, the decomposition is spurious — collapse
the child into the parent. A single iteration under a milestone means you
have an iteration, not a milestone; a single issue in an iteration means you
have an issue, not an iteration.

### Reporting-Period Rule (PMBOK)

No issue should span more than one iteration. If it does, split it — each
sub-issue must be checkpointable at iteration boundary.

### Noun Test (Workamajig)

If describing a node requires a verb ("refactor X", "investigate Y"), you've
decomposed too far — it's a task, not a work package. Work packages name
outcomes. Exception: spike issues (explicitly deferring a decision) may be
verb-named but must be bounded in effort.

### INVEST (Agile Alliance)

Every issue must be Independent, Negotiable, Valuable, Estimable, **Small**,
Testable. The "S" (small) is operationalized by the 8/80 rule above. Violations
of I/N/V/E/T surface during issue quality review (Phase 5).

### Vertical Slicing (Mike Cohn, Mountain Goat)

Every iteration must deliver a vertically-sliced, shippable outcome — not a
single architectural layer. Iterations named "database layer", "API layer",
"frontend" are horizontal splits and fail this rule. Correct iteration names
are outcomes ("user can authenticate", "reports export to CSV").

### SPIDR Splitting Technique (Cohn)

When an issue exceeds 80h or 13 points, split it along one of: **S**pike,
**P**aths, **I**nterfaces, **D**ata, **R**ules. Each sub-issue must still
deliver vertical value. Do not split into layered sub-tasks — that violates
vertical slicing.

## 3. Outlier-Justification Escape Hatch

A unit that violates Section 1 targets or Section 2 rules is **allowed** if
the file contains a one-line `sizing-rationale:` entry in frontmatter (for
iteration and milestone files) or inline under the issue (for issue entries)
explaining why.

### Format

```yaml
---
title: Iteration 3: Schema Migration
sizing-rationale: >
  Single-issue iteration — the migration runs as one atomic database
  transaction; splitting would break 100% rule coverage. Justified exception
  to single-child collapse.
---
```

For an issue:

```markdown
### M2-I1-04: Bulk import pipeline rewrite

**Effort:** XL (120h, over 80/80 ceiling)
**Sizing rationale:** Cannot split along SPIDR axes without losing the
performance guarantee that ties the whole pipeline to one batched transaction.
Accepting elevated estimate risk; tracked as a planning risk.
```

### Review behavior

- Reviewer finds a target violation AND matching `sizing-rationale:` → verdict is at most `pass-with-concerns` (Iteration) / `ready-with-override` (Milestone) if the rationale is plausible; otherwise `needs-revision`.
- Reviewer finds a violation AND no rationale → automatic `needs-revision`.
- Rationale text is immutable once the iteration/milestone review completes — edit only by re-running the review.

## 4. Reviewer Checklist Additions

These additions slot into the existing reviewer prompt templates without
restructuring them. Keep existing dimensions; add these as new numbered
dimensions.

### Iteration Reviewer (`agents/iteration-reviewer.md`)

Add dimensions after existing #10 (Issue ID Uniqueness):

> **11. Sizing — Issue Count.** How many issues are in this iteration?
> Against Section 1 targets: target 1–1.5 × team size (or 6–10 absent team
> sizing). Flag `< 3` (likely under-decomposed — iteration is really an issue)
> or `> 10` (likely over-scoped — split the iteration). If a
> `sizing-rationale:` exists, evaluate plausibility per Section 3.
>
> **12. Sizing — Issue Granularity.** For each issue, check the 8/80 rule:
> estimated effort between 8h and 80h. Flag any issue `< 8h` (merge
> candidate) or `> 80h` (split candidate via SPIDR). Note any issue lacking
> an estimate — that is itself a violation (INVEST Estimable).
>
> **13. Sizing — Vertical Slicing.** Does the iteration name describe an
> outcome, or an architectural layer? Flag horizontal splits ("UI iteration",
> "schema iteration") as `needs-revision` unless rationale explains why.
>
> **14. Sizing — Noun Test.** Do issue names name outcomes or actions? Flag
> verb-named issues that are not spikes.

Verdict-rules update:

> Add to `needs-revision` triggers: any Section 1 hard signal (< 3 or > 10
> issues, `< 8h` or `> 80h` issues, horizontal slicing) **without** a
> `sizing-rationale:` that the reviewer judges plausible.

Add a new section to the output template, after `Issue ID Integrity`:

```markdown
## Sizing Assessment
- Issue count: <N> (target 1–1.5 × team or 6–10)
- Granularity outliers: <list of issues violating 8/80>
- Vertical slicing: <pass | horizontal split detected>
- Noun test: <pass | list of verb-named non-spike issues>
- `sizing-rationale:` entries present: <list + disposition>
```

### Milestone Reviewer (`agents/milestone-reviewer.md`)

Add dimensions after existing #8 (Restructuring Signal):

> **9. Sizing — Iteration Count.** How many iterations does this milestone
> contain? Target 2–5. Flag `= 1` (milestone is really an iteration;
> single-child collapse) or `> 6` (milestone is too large). Check time-span
> implied by cumulative iteration effort: flag `> 3 months` (warn) and
> require split plan at `> 6 months`.
>
> **10. Sizing — Child-Count Balance.** Compare issue counts across
> iterations. Flag severe imbalance (e.g., one iteration with 15 issues, the
> rest with 3) — often a signal that iteration boundaries are mis-drawn.
>
> **11. Sizing — 100% Rule at Iteration Boundary.** Do the iteration goals
> together cover 100% of the milestone goal with no gaps? Any overlap between
> iteration scopes? Overlaps are a scope-leak and must be resolved.
>
> **12. Sizing — Rationale Review.** List all `sizing-rationale:` entries
> across iteration files and issues. For each, record disposition: plausible /
> implausible / missing-but-required. Implausible or missing rationales push
> verdict toward `needs-iteration-revision`.

Verdict-rules update:

> Add to `needs-restructuring` triggers: single-iteration milestone without
> rationale; iteration count > 6 without rationale; milestone time-span > 6
> months without a split plan; 100% rule violated (gap or overlap between
> iterations).

Add a new section to the output template, after `Integration Points`:

```markdown
## Sizing Assessment
- Iteration count: <N> (target 2–5)
- Implied time-span: <weeks> (warn > 12, split > 26)
- Child-count balance across iterations: <pass | imbalanced — details>
- 100% rule at iteration boundary: <pass | gaps | overlaps>
- `sizing-rationale:` dispositions: <list>
```

## 5. Sources

Research-backed thresholds. Cite these in review-file findings when flagging
violations — so rationale is traceable, not invented.

- **PMBOK / PMI** — 100% rule, 8/80 rule, single-child collapse, reporting-period rule:
  <https://en.wikipedia.org/wiki/Work_breakdown_structure>,
  <https://www.workamajig.com/blog/work-breakdown-structures-wbs>,
  <https://www.pmi.org/learning/library/rolling-wave-approach-project-management-10514>
- **Mike Cohn / Mountain Goat** — stories-per-sprint, 13-point split threshold, SPIDR, vertical slicing:
  <https://www.mountaingoatsoftware.com/blog/five-simple-but-powerful-ways-to-split-user-stories>,
  <https://www.mountaingoatsoftware.com/blog/should-the-daily-standup-be-person-by-person-or-story-by-story>
- **Atlassian** — epic span (weeks–3 months), initiative horizon, 2–3 epics active per quarter:
  <https://www.atlassian.com/agile/project-management/epics-stories-themes>
- **Agile Alliance** — INVEST:
  <https://agilealliance.org/glossary/invest/>
- **Scrum.org** — sprint anti-patterns (hardening sprints, variable-length sprints):
  <https://www.scrum.org/resources/blog/27-sprint-anti-patterns>
- **Ascendle** — horizontal-split anti-pattern, ⅓-velocity issue cap:
  <https://ascendle.com/ideas/splitting-epics-and-user-stories/>
- **Basecamp (Shape Up)** — appetite / circuit-breaker concept (informs outlier rationale philosophy):
  <https://basecamp.com/shapeup/1.2-chapter-03>
- **Linear** — estimate distribution as over/under-decomposition sniff test:
  <https://linear.app/docs/estimates>, <https://linear.app/docs/use-cycles>
