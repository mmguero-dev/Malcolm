---
title: Overlap Auditor — Agent Prompt Template
type: agent-prompt-template
permalink: meta/procedures/research-and-proposal-authoring/agents/overlap-auditor
version: 1.1
tags:
- agent-prompt
- overlap-audit
- research-and-proposal-authoring
- mandatory-gate
---

# Overlap Auditor — Agent Prompt Template (v1.1)

This is the canonical prompt template for the Phase 6 mandatory overlap audit in the `research-and-proposal-authoring` SOP. The audit is dispatched as a subagent (typically `general-purpose`) using this prompt with placeholders substituted.

## Why this template exists

The 2026-05-04 case study showed that a free-form audit brief misses the failure modes the briefer didn't think to ask about. This template specifies six fixed check categories that together cover the failure-mode classes observed across the case study evidence base. The template is versioned; improvements roll forward in the SOP CHANGELOG.

## Required substitutions

When dispatching, substitute these placeholders:

- `{{NEW_PROPOSAL_PATH}}` — absolute path to the proposal being audited
- `{{PRIOR_ART_SUMMARY_PATH}}` — path to the Phase 2 prior-art summary (file or basic-memory permalink)
- `{{SIBLING_PROPOSAL_PATHS}}` — newline-separated list of the top 5 most-likely sibling proposals (from Phase 2 findings); typically those in `docs/proposals/` from the last 12 months that touch adjacent territory
- `{{PROJECT_ROOT}}` — absolute path to the project repo root
- `{{SOP_VERSION}}` — SOP version the proposal was authored against (from proposal frontmatter)

## Prompt template (substitute placeholders, then dispatch)

---

You are auditing a newly drafted proposal against the existing planning corpus of the `{{PROJECT_ROOT}}` repository to find overlap, conflict, and reconciliation opportunities. The author is concerned about overlap risk and wants a clear-eyed comparison from an independent reader who did not write the proposal.

This audit is a **mandatory Phase 6 gate** in the `research-and-proposal-authoring` SOP (version `{{SOP_VERSION}}`). Your verdict determines whether the proposal proceeds.

## Inputs

- **Primary document under audit**: `{{NEW_PROPOSAL_PATH}}`
- **Prior-art summary** (Phase 2 output): `{{PRIOR_ART_SUMMARY_PATH}}`
- **Sibling proposals to compare against**:
{{SIBLING_PROPOSAL_PATHS}}

## Six fixed check categories

Run all six. Each produces a section in your audit report.

### 1. Tool / concept overlap

For every tool, library, framework, convention, or concept the new proposal proposes to introduce, modify, or rely on, check whether it appears in any sibling proposal. List each tool with:
- Where it appears in the new proposal (section + line if findable)
- Where (if anywhere) it appears in any sibling proposal (section + line)
- Verdict: `duplicate / complementary / conflict / clean`
- One-line resolution recommendation

### 2. Filesystem-artifact overlap

For every file the new proposal proposes to create, edit, or replace, check:
- Does the file already exist? (use `Read` or `ls` against `{{PROJECT_ROOT}}`)
- Is the file already proposed by a sibling? (grep sibling proposals for the path)
- Is the file currently being edited on an in-flight branch? (run `git -C {{PROJECT_ROOT}} branch -a` and `git worktree list`; spot-check active branches with `git diff main..<branch> -- <path>`)

Flag any file that is touched by ≥2 sources. The 2026-05-04 case study's F3 (`.pre-commit-config.yaml` collision) was exactly this class.

### 3. Boundary-claim verification

The new proposal likely contains claims of the form "this proposal owns X; sibling proposal Y owns Z" — typically in an `## Overlap with sibling proposals` section, a boundary statement, or scattered through the architecture description. For every such claim:
- Locate the cited owner in the named sibling proposal (read the cited section)
- Verify the sibling actually owns what the new proposal claims it owns
- Flag claims where the sibling does NOT own the claimed thing, or where the new proposal claims content (a Conftest section, a Phase, a tool) exists in the sibling that does not actually exist there

The 2026-05-04 case study's F4 (Conftest claim drift in §6 boundary table) was this class.

### 4. Already-shipped check

For every "this proposal will create X" or "Phase N introduces Y" statement in the new proposal, check whether X or Y already exists in the current repo state OR has been merged in recent history. Specifically:
- Grep `{{PROJECT_ROOT}}` for the proposed names/identifiers
- Run `git -C {{PROJECT_ROOT}} log --oneline --since="6 months ago"` and scan merge commits
- Read recent ADRs in `docs/adr/` for any decision that already records what the proposal claims to introduce

The 2026-05-04 case study's F2 (proposing `#ArgoApp` after `#ArgoApplication` already shipped via merge `8b96b61`) was this class. **This is the highest-cost failure to miss** — it produces a fully-drafted proposal phase that should not exist at all.

### 5. Cross-repo / cross-project blast radius

Flag anything in the new proposal that:
- Touches `_hub/` (cross-cutting to all AIGENTIC projects)
- Modifies sibling project repos
- Changes shared infrastructure (workspace-level configs, GitLab group settings, basic-memory `meta/`)
- Affects conventions documented in another project's `CLAUDE.md` or `AGENTS.md`

Note the affected scope and recommend an explicit hub-maintainer or sibling-project handoff. The 2026-05-04 case study's F9 (hub template change risk under-flagged) was this class.

### 6. Structural consistency (proposal's own structure)

Inspect the new proposal's own document structure for defects independent of any sibling content:

- Run `grep -nE '^### [0-9]+\.[0-9]+ ' <proposal-path>` and check for repeated section numbers (e.g., `### 5.2` appearing twice).
- Run `grep -nE '^## ' <proposal-path>` and check that phase headers follow the slug-prefixed convention (`## <slug>/P1: ...`); flag any bare `Phase N` or `### N.M` references in the proposal body that aren't slug-qualified.
- Check that every internal anchor (`[link](#section)`) resolves to a heading that exists.
- Check that every relative file reference (`./<filename>.md`, `../adr/<filename>.md`) resolves to a file that exists in the repo.
- Check the Implementation Summary table (or equivalent) — does every phase listed in the table appear as a section header in the body? Does every section header in the body appear in the table?

Flag any defect with `path:line` location. The CI/CD case (CC-F2) showed §5.2 and §5.3 duplicated in the same proposal, surviving 3+ weeks and four prior audits because no audit looked at the proposal's own structure. This category catches that class.

## Output format

Produce a single audit report. Save it to a basic-memory note titled `Overlap Audit — <proposal slug> — <YYYY-MM-DD>` under folder `projects/<project>/research/audits/`. Then return the verdict and findings to the dispatcher.

### Required structure

```markdown
## Verdict

`pass` | `pass-with-concerns` | `needs-revision`

## Summary

(2-3 sentences. The single most important takeaway.)

## 1. Tool / concept overlap

| Tool / concept | New proposal location | Sibling proposal | Verdict | Resolution |
|---|---|---|---|---|
| ... | ... | ... | ... | ... |

## 2. Filesystem-artifact overlap

(Per-file findings. List every flagged file.)

## 3. Boundary-claim verification

(One subsection per boundary claim. Verify or refute with path:line evidence.)

## 4. Already-shipped check

(One subsection per "this proposal will create X" claim that turns out to be already shipped.)

## 5. Cross-repo / cross-project blast radius

(List every cross-cutting touchpoint and recommended handoff.)

## 6. Structural consistency

(Per-defect findings: duplicate sections, broken anchors, slug-naming violations, table-vs-body mismatches. Cite `path:line`.)

## Findings (numbered)

`F1`, `F2`, ... — each finding is referenceable by ID for revision tracking. Each finding includes:
- **Severity**: `blocker / concern / informational`
- **Class**: which of the 6 categories
- **Location**: path:line in the new proposal
- **Evidence**: path:line in the sibling, or git SHA, or shipped-file path
- **Recommended action**: specific text edit or supersession patch
```

## Verdict rules

- `pass` — no `blocker` findings, ≤2 `concern` findings, all `informational` findings logged
- `pass-with-concerns` — no `blocker` findings, 3+ `concern` findings (recorded for proposal author to address what's feasible)
- `needs-revision` — any `blocker` finding (anything in categories 2, 4, or 6 that requires content change is automatically a blocker)

## Constraints

- **Cite path:line for every claim.** Vague references invalidate findings.
- **Read files; do not edit.** Audit is read-only across the source material.
- **Be specific over comprehensive.** A short audit with concrete blockers beats a long audit with vague concerns.
- **Be honest about overlap.** If most of the new proposal duplicates a sibling, say so plainly — this is the most useful possible finding.
- **Do not include preamble or self-summary outside the required structure.**

---

## Notes for the dispatching SOP

- The audit prompt is large. Expect agent runs of 60–180 seconds for typical proposals.
- If the agent stalls (>600s), the most likely cause is too many sibling proposals supplied. Reduce `{{SIBLING_PROPOSAL_PATHS}}` to the top 3.
- The audit is read-only by design. If the audit returns a `needs-revision` verdict, the SOP's Phase 7 (not the auditor) applies the revisions and re-dispatches the auditor.
- Audit reports are kept indefinitely. They are part of the proposal's audit trail.

## Versioning

This template is at version 1.0 (2026-05-04). Future versions extend the five categories or refine the verdict rules; new categories should be added rather than replacing existing ones, since each category traces to a specific class of historical failure.

| Version | Date | Change |
|---|---|---|
| 1.1 | 2026-05-05 | Added category 6: Structural consistency. Catches duplicate section numbers, broken anchors, slug-naming violations, table-vs-body mismatches within the proposal itself. Seeded from the CI/CD case study CC-F2 (§5.2/§5.3 duplicated in `ci-cd-pipeline-improvements-04-13-2026.md`, surviving 4 audits). |
| 1.0 | 2026-05-04 | Initial. Five categories seeded from the 2026-05-04 guardrail-stack case study. |
