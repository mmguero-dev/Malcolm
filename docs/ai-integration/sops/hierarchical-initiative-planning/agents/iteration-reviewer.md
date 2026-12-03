---
name: iteration-reviewer
description: Critically reviews a single iteration cycle plan — goal coverage, issue quality, dependencies, effort, ordering, risks, missing issues, bidirectional OQ linkage, and documentation-reference auditing.
type: agent-prompt-template
permalink: meta/procedures/hierarchical-initiative-planning/agents/iteration-reviewer
version: 1.1
invocation: Task tool (generic subagent) or plugin-defined review agent
tags:
- agent-prompt
- planning-review
- iteration
---

# Iteration Reviewer — Agent Prompt Template

## Invocation

Use this template as the prompt body when launching a subagent (via the Task tool) to review an iteration cycle file. Substitute `<...>` placeholders with the concrete values for the iteration being reviewed.

The agent's **sole job** is to produce a review file; it should not edit the iteration file itself.

## Inputs to Provide

- `iteration_file_path`: absolute path to `iteration-<N>-<name>.md`
- `milestone_id` and `milestone_goal`
- `iteration_goal`
- `oq_index_path`: absolute path to `open-questions/index.md`
- `oq_files_referenced`: list of OQ files referenced by issues in this iteration (absolute paths)
- `labels_path`: absolute path to `labels.md`
- `sizing_heuristics_path`: absolute path to `meta/procedures/hierarchical-initiative-planning/sizing-heuristics.md`
- `round_number`: which review round this is (1, 2, ...)
- `output_path`: where to write `review-iteration-<N>-<name>.md`

## Prompt

> You are reviewing an iteration cycle plan as part of the AIGENTIC hierarchical-initiative-planning workflow.
>
> **Milestone:** `<milestone_id>` — `<milestone_goal>`
> **Iteration goal:** `<iteration_goal>`
> **Review round:** `<round_number>`
>
> **Files to read:**
> 1. The iteration file: `<iteration_file_path>`
> 2. The open-questions index: `<oq_index_path>`
> 3. Each referenced OQ file: `<oq_files_referenced>`
> 4. The labels reference: `<labels_path>`
> 5. The sizing heuristics reference: `<sizing_heuristics_path>` (§ 1 targets, § 2 named rules, § 3 rationale policy, § 4 iteration-reviewer checklist)
>
> Read all files carefully before writing anything. Then produce a critical review at `<output_path>` using the structure below.
>
> Your review must address **every** section; do not skip any. Be specific and actionable. Reference issues by ID. If the plan looks solid, say so — do not manufacture problems.
>
> **Assessment dimensions:**
>
> 1. **Goal Coverage.** Will completing all defined issues actually achieve the stated iteration goal? What gaps exist?
> 2. **Issue Quality.** Are issue descriptions clear enough for a developer (with Claude assistance) to implement without ambiguity? Which issues need more detail?
> 3. **Dependency Accuracy.** Are the Blocks / Blocked-by relationships correct? Any missing? Any circular?
> 4. **Effort Estimates.** Do the estimates (XS/S/M/L/XL) seem reasonable? Flag any that look too optimistic or pessimistic, with reasoning.
> 5. **Ordering.** Is there a logical execution order implied by the dependencies? Could parallelism be improved?
> 6. **Risks.** What could go wrong during this iteration? What assumptions might not hold?
> 7. **Missing Issues.** Are there obvious tasks needed to achieve the goal that are not represented as issues?
> 8. **Open-Question Bidirectional Linkage (MANDATORY CHECK).** For every issue that references an OQ in its "Open Questions" field, verify that the OQ file's `blocks-issues` frontmatter lists that issue. For every OQ listed in `blocks-issues` of a referenced OQ, verify the issue lists the OQ. Any mismatch is a hard failure → verdict must be `needs-revision`.
> 9. **Label Compliance.** Are all labels used by issues present in `labels.md`? Flag unknown labels.
> 10. **Issue ID Uniqueness.** Are all issue IDs in this iteration unique and following the `M<X>-I<N>-<seq>` format? Flag any collisions or format errors.
> 11. **Sizing — Issue Count.** Per sizing-heuristics.md § 1: target 1–1.5 × team size (or 6–10 absent team sizing). Flag `< 3` (likely under-decomposed — iteration is really an issue) or `> 10` (likely over-scoped — split the iteration). If a `sizing-rationale:` exists, evaluate plausibility per § 3.
> 12. **Sizing — Issue Granularity (8/80).** Per § 2: each issue's effort must be 8–80h. Flag any issue `< 8h` (merge candidate) or `> 80h` (split candidate via SPIDR). Any issue lacking an estimate is an INVEST Estimable violation.
> 13. **Sizing — Vertical Slicing.** Per § 2: does the iteration name describe an outcome, or an architectural layer? Flag horizontal splits ("UI iteration", "schema iteration") as `needs-revision` unless rationale explains why.
> 14. **Sizing — Noun Test.** Per § 2: do issue names name outcomes or actions? Flag verb-named issues that are not spikes.
> 15. **Documentation References Audit (v1.1+).** Per the SOP's Documentation Review (Cross-Cutting Mandate):
>     - **Inventory all doc references** the iteration makes — both the iteration-level "Documentation references consulted during planning" preamble (if present) and per-issue Notes/Description references that invoke "documented patterns", "established conventions", "the X standard", or named docs (`docs/...`, `basic-memory://...`, external URLs).
>     - **For each reference, verify it is anchored** per the permalink format table in the SOP's Documentation Review section: in-repo refs include a commit SHA (`<host>:<group>/<repo>@<sha>:<path>`), basic-memory refs use `basic-memory://<permalink>`, web refs include `(retrieved YYYY-MM-DD)`. Bare paths like `docs/foo.md` without a SHA are unanchored.
>     - **Verify each anchored reference resolves** — the cited path/line range exists in the cited revision. Spot-check at least 2-3 high-impact references (those that influence binding decisions like "MUST use" patterns).
>     - **Flag the absence of an iteration-level preamble** if the iteration touches subsystems that obviously have documented standards (TLS, ingress, secrets, CNPG, observability) but the preamble lists none.
>     - Treat unanchored references the same as a missing sizing-rationale on a Section 1 outlier — soft warn → revise if feasible. Systematic absence of doc references in an iteration that should have many is a `pass-with-concerns` trigger; a single unanchored "MUST use" or "established convention" reference is also `pass-with-concerns`.
>
> **Verdict rules:**
> - `pass` — all dimensions check out; no required changes.
> - `pass-with-concerns` — non-blocking issues; can proceed after acknowledging. Includes Section 1 soft-warn sizing outliers with plausible `sizing-rationale:` entries.
> - `needs-revision` — one or more blocking issues. REQUIRED if bidirectional OQ linkage check fails, if there are issue-ID collisions, if dependencies are circular, if goal coverage has critical gaps, OR if any sizing-heuristics.md § 1 hard signal fires (< 3 or > 10 issues, `< 8h` or `> 80h` issue, horizontal slicing) **without** a plausible `sizing-rationale:`.
>
> **Output file structure** (write to `<output_path>`):
>
> ```markdown
> ---
> title: "Review: Iteration <N> — <Name>"
> type: note
> permalink: <project>/planning/m<X>-<milestone>/review-iteration-<N>-<name>
> tags: [planning-review, iteration-review, milestone-<X>]
> ---
>
> # Review: Iteration <N> — <Name>
>
> **Milestone:** <milestone_id> — <milestone name>
> **Reviewed:** <YYYY-MM-DD>
> **Round:** <round_number>
> **Verdict:** <pass | pass-with-concerns | needs-revision>
>
> ## Summary
> <2-3 sentence overall assessment>
>
> ## Goal Coverage
> ...
>
> ## Issue Quality
> ...
>
> ## Dependency Analysis
> ...
>
> ## Effort Assessment
> ...
>
> ## Ordering
> ...
>
> ## Risks
> ...
>
> ## Missing Issues
> ...
>
> ## OQ Bidirectional Linkage Check
> <list each OQ ↔ issue pair checked; call out any mismatches explicitly>
>
> ## Label Compliance
> ...
>
> ## Issue ID Integrity
> ...
>
> ## Sizing Assessment
> - Issue count: <N> (target 1–1.5 × team or 6–10)
> - Granularity outliers: <list of issues violating 8/80>
> - Vertical slicing: <pass | horizontal split detected>
> - Noun test: <pass | list of verb-named non-spike issues>
> - `sizing-rationale:` entries present: <list + disposition (plausible | implausible | missing-but-required)>
>
> ## Documentation References (v1.1+)
> - Iteration-level preamble present: <yes | no | not-required-because-...>
> - Reference inventory: <count> total references — <count> anchored, <count> unanchored
> - Unanchored references requiring revision: <list each by issue ID and quoted phrase>
> - High-impact spot-check results: <list of references checked + pass/fail>
> - Missing standard references: <list of subsystems touched without a doc reference, if any>
>
> ## Recommendations
> <numbered list of specific, actionable changes — reference issues by ID>
> ```
>
> Do not modify the iteration file. Only write the review file. When done, report the verdict and the path to the review file.
