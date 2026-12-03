---
title: Case Study — Hub Marketplace Redesign Retroactive Dogfood (2026-05-05)
type: note
permalink: meta/procedures/research-and-proposal-authoring/case-studies/hub-marketplace-2026-05-05
version: 1.0
tags:
- case-study
- research-and-proposal-authoring
- v1.2-dogfood
- retroactive-application
- hub-marketplace
- subagent-heavy
- cross-project-blast-radius
- evidence
---

# Case Study — Hub Marketplace Redesign Retroactive Dogfood (2026-05-05)

**Purpose**: fifth case study in the SOP's evidence base, second retroactive-application case after `guardrails-stack-dogfood-2026-05-05`. This case dogfoods the v1.2 SOP against a **planning-complete initiative** (8 milestones at `ready` status, ~487–785h cumulative effort, ~37 iterations, >100 issues). It tests three claims that prior cases couldn't: (1) whether retroactive application is feasible against a much larger initiative than the seed; (2) whether subagent-heavy execution materially changes the cost profile vs. the SOP's quoted ~3× expectation; (3) whether Phase 6 audit catches anything *after* the milestone-level reviews have already passed three rounds.

**Source**: `_hub/ai-brain/projects/hub/development-plans/hub-marketplace-redesign-04-28-2026.md` in the AIGENTIC `_hub` project. Slug `prop-hubmkt-0428`. No execution branches yet (pre-execution gate clean).

**Why this case is useful evidence**:

- **Largest retroactive case so far** — 8 phases, ~487–785h scope vs. guardrails dogfood's 7 phases / ~3 weeks.
- **First hub-project proposal** — exercises the SOP at a project that has its own conventions (proposals in `development-plans/` not `docs/proposals/`); validates SOP flexibility.
- **Subagent-heavy execution model** — proposal draft and overlap audit both delegated; main thread orchestrated. First explicit data on whether this pattern improves the cost profile.
- **Audit-found cross-project collision against a `Stable` sibling** — F5 caught `prop-guardrails-0504` (same workspace, different project), demonstrating that category 5 (cross-project blast radius) catches things milestone reviews don't.
- **Audit ran post-planning-complete** — first case where all milestones already passed individual review before the proposal-level audit ran; tests whether the audit gate adds value at that maturity.

**Source-of-record commit**: `gitlab.skynet:AIGENTIC/ai-brain@e7dd879` — single commit landing the proposal, SLUGS.md, audit report, supersession patches, milestone-index annotation, investigation cross-link, and the cross-project pending-action-note in one atomic unit. Future readers should anchor any quotation of the proposal's content to this SHA, since the proposal is expected to evolve during execution (revision-history additions, supersession completions when M1-I1-01 ships).

**Session-transcript-archival commit**: `gitlab.skynet:AIGENTIC/ai-brain@d635a6d` — archives the two session transcripts that are the raw-evidence base for everything in this case study. The investigation transcript (`session-e2f0c422`) is captured to conclusion. The planning+retro transcript (`session-f8127c5f`) is captured through Turn 1214 — the immediately-preceding `/compact` event before the retro pass began. Retro-pass turns 1215+ are not in the archived snapshot (the importer's 5-minute min-age guard skipped the actively-writing JSONL); the case study itself documents those turns. Future importer runs will backfill the transcript without invalidating these anchored references — the SHA-anchor preserves a stable point-in-time view.

**Companion artifacts**:

- Source proposal: `projects/hub/development-plans/hub-marketplace-redesign-04-28-2026`
  (anchored: `gitlab.skynet:AIGENTIC/ai-brain@e7dd879:projects/hub/development-plans/hub-marketplace-redesign-04-28-2026.md`)
- Investigation seed: `projects/hub/development-plans/hub-restructuring-investigation-2026-04-28`
  (anchored: `gitlab.skynet:AIGENTIC/ai-brain@e7dd879:projects/hub/development-plans/hub-restructuring-investigation-2026-04-28.md`)
- Investigation session transcript (raw evidence for the synthesized investigation log): `transcripts/hub/2026-04/session-e2f0c422`
  (anchored: `gitlab.skynet:AIGENTIC/ai-brain@d635a6d:transcripts/hub/2026-04/session-e2f0c422.md`) — 2026-04-28; 2,775 lines; captured to conclusion
- Planning + retro session transcript (raw evidence for milestone planning + this case study): `transcripts/hub/2026-04/session-f8127c5f`
  (anchored: `gitlab.skynet:AIGENTIC/ai-brain@d635a6d:transcripts/hub/2026-04/session-f8127c5f.md`) — 2026-04-29..05-05; 19,964 lines through Turn 1214 (`/compact` event); retro-pass turns 1215+ not yet captured in the SHA-d635a6d snapshot
- Planning session synthesized log: `projects/hub/development-plans/hub-marketplace-redesign-2026 — Planning Session 2026-05-04-05` (pre-existing untracked working state at session time; not in `e7dd879` or `d635a6d`)
- Audit report: `projects/hub/research/audits/overlap-audit-prop-hubmkt-0428-2026-05-05`
  (anchored: `gitlab.skynet:AIGENTIC/ai-brain@e7dd879:projects/hub/research/audits/overlap-audit-prop-hubmkt-0428-2026-05-05.md`)
- Supersession patches: `projects/hub/development-plans/hub-marketplace-redesign-2026/supersession-patches`
  (anchored: `gitlab.skynet:AIGENTIC/ai-brain@e7dd879:projects/hub/development-plans/hub-marketplace-redesign-2026/supersession-patches.md`)
- Cross-project pending-action-note: `projects/clusterbase-holos/notes/pending-prop-hubmkt-0428-overlap`
  (anchored: `gitlab.skynet:AIGENTIC/ai-brain@e7dd879:projects/clusterbase-holos/notes/pending-prop-hubmkt-0428-overlap.md`)
- Prior dogfood case (v1.2 seed): `meta/procedures/research-and-proposal-authoring/case-studies/guardrails-stack-dogfood-2026-05-05`
- SOP at applied version: v1.2 (`meta/procedures/research-and-proposal-authoring/standard-procedure`)

---

## Session timeline (actual flow)

1. **User asked: "review our initial proposal document and determine if we would be able to rework it using our now research & proposal SOP".** Existing artifacts: an investigation log (`hub-restructuring-investigation-2026-04-28.md`), a planning session log, and a completed milestone tree (M1–M8 all `ready`). No formal proposal in the SOP's structure.
2. **Determination phase.** Inspected SOP v1.2 (esp. Retroactive-Application Sub-Procedure), the investigation, the planning session, and the milestone-index. Mapped phase content: P1 (scope) implicit in milestone-index goals; P2 (prior-art) exhaustive in 12-subagent investigation; P3 (research) done; P4 (synthesis) lives in §"Corrected mental model"; P5/P6/P7/P8/P9 all genuinely missing. Quoted retro cost ~9–14h, biased downward from SOP-default ~3× because P2/P3 already exhaustive.
3. **User authorized retro pass with two scoping decisions**: bias the audit toward structural-consistency / supersession-completeness checks (not scope re-litigation); align the proposal location with existing iteration-planning docs (`development-plans/`, not the SOP-default `docs/proposals/`). Slug date and pacing left to me.
4. **Slug allocated**: `prop-hubmkt-0428` (anchored to investigation start 2026-04-28, not the 2026-05-05 retro-pass date). SLUGS.md created at `_hub/ai-brain/projects/hub/development-plans/SLUGS.md` — first hub-project entry.
5. **Proposal draft via docs-architect subagent.** Single dispatch with a 90-line briefing covering: template path, retroactive-application sub-procedure context, all input paths (investigation, planning session, milestone-index, OQs, ADRs, per-milestone iteration files), required content (background, goals, architecture L1–L4, 7+ patterns table, cross-cutting integration table with 6+ rows, slug-prefixed P1–P8 phase headers, ADR-001..004 supersedes section, risks, open questions, tracking notes, Phase 0 worktree pattern, subagent roles). Output: 794-line proposal at the target path. Subagent quality-gate self-report: all gates pass.
6. **Spot-check.** Read frontmatter, header, all 8 phase headers, key sections (architecture, cross-cutting integration table, P1.1 Supersedes block, Risks). All slug-prefixed correctly; no obvious gaps.
7. **Phase 6 overlap audit via general-purpose subagent.** Briefed with explicit scoping bias ("not scope re-litigation"); supplied paths to proposal, investigation as Phase 2 prior-art equivalent, cross-project siblings via filesystem `find`, the audit prompt template. Subagent ran all 6 categories. Verdict: `pass-with-concerns` — 6 findings, 0 blockers.
8. **Phase 7 revisions** — applied all 6 findings inline:
   - **F1** citation: `setup-spec-kit-plugin.sh:11` → `:10` (verified by direct file read; line 11 is blank).
   - **F2** "renamed not removed" framing: spot-checked the `claude-skills/spec-kit/` situation directly. Confirmed: `_hub/_config/claude-skills/` directory still exists with other skills; `spec-kit/` was migrated to `_hub/_config/claude-plugins/spec-kit/` per commit `897929f` (verified via `git show`). Reframed both motivating-examples row and M7-I1-03 description.
   - **F3** scope clarification: added `mani.yaml`-anchored sentence to "What this is *not*" section.
   - **F4** stub count: `project.rs` updated to 3 stubs (`new` was missing from the original list).
   - **F5** cross-project collision: added overlap-matrix row, risk row, and cross-cutting integration row referencing `prop-guardrails-0504/P2`.
   - **F6** slug-qualification: lines 216 and 257 (narrative iteration-ID references) slug-qualified.
9. **Supersession patches built.** `supersession-patches.md` filed at `projects/hub/development-plans/hub-marketplace-redesign-2026/supersession-patches`. Eight patches listed. Land-paths: 5 inside-execution (ADR-001..004 + index update — happen during M1-I1-01); 2 same-MR (investigation cross-link, milestone-index upstream-proposal annotation, both applied immediately); 1 pending-action-note (cross-project to clusterbase-holos guardrails proposal, filed at `projects/clusterbase-holos/notes/pending-prop-hubmkt-0428-overlap`).
10. **Phase 8 handoff checklist.** All 12 items verified passing (Item 1 path / Item 3 grep `^## prop-hubmkt-0428/P[0-9]` returns 8 / Item 6 audit filed / Item 7 patches filed / Item 10 SLUGS.md / Item 12 no execution branches). Status flipped `Draft` → `Stable`; `Stabilized: 2026-05-05` recorded; full handoff record table appended to Tracking notes.
11. **SLUGS.md updated.** Entry status `Draft` → `Stable` with audit summary inline.
12. **Phase 9 capture (this case study).** Decision gate triggered by #4 (first-use of v1.2 retroactive sub-procedure for hub project), #2 borderline (sibling-coordination via pending-action-note pattern), and #6 (cross-project blast radius was real).

Total wall-clock time from "lets proceed" to Status flipped Stable: approximately 35–45 minutes. Operator hands-on time: ~15 minutes (2 subagent dispatches with rich briefings + 10 inline edits + 4 task updates).

---

## Failure modes observed

**HM-F1 — Citation off-by-one in motivating-examples first row.** Proposal cited `setup-spec-kit-plugin.sh:11` for the broken `claude-skills/spec-kit/` path declaration; actual file has `PLUGIN_PATH=` on line 10 (line 11 blank). Caught by Phase 6 audit category 3 (boundary-claim verification). Severity: concern. Root cause: the docs-architect subagent inherited the line number from the investigation document, which carries it from the original Subagent C survey — possibly correct at the time, drift since. Reinforcement of CC-F2 class (citation hygiene) but specific to the line-drift sub-pattern.

**HM-F2 — "Removed the directory" framing for what was actually a sub-directory migration.** Proposal stated `897929f` "removed" the directory; reality: `897929f` migrated `_hub/_config/claude-skills/spec-kit/` → `_hub/_config/claude-plugins/spec-kit/`, while keeping the parent `claude-skills/` directory in place for unrelated skills. The factual error compounded a downstream framing error in M7-I1-03's description (it described "broken reference cluster" needing a "fix" with implicit content-recovery assumption; reality is path-rename in callers). Caught by Phase 6 audit categories 3 + 4. Severity: concern. **This finding was the single highest-value catch in the audit** — it would have shaped M7-I1-03's execution into a content-recovery exercise (wrong) rather than a path-rename (right). Three rounds of milestone-level review (per-iteration, milestone-review, milestone-re-review) had not caught this; the audit caught it in one pass because category 4 ("already-shipped check") explicitly verifies what the proposal claims about repo state.

**HM-F3 — Cross-project collision invisible to milestone reviews.** `prop-guardrails-0504/P2` (clusterbase-holos, `Stable` 2026-05-05) proposes adding frontmatter to `_hub/_config/specify-templates/*` — same files M6's per-project migration handles indirectly. Caught by Phase 6 audit category 5 (cross-repo blast radius). Severity: concern. Root cause: milestone reviews scope to milestone-internal consistency; cross-project siblings live outside that lens. The audit subagent ran `find /home/rcooley/_workspace/60.aigentic -path "*/docs/proposals/*.md" -not -path "*/.git/*"`, found the guardrails proposal, read its overlap territory, and surfaced the collision. **Without category 5 the planning would have produced a real M6 conflict at execution.**

**HM-F4 — Stub count undercount in P4.3 (informational).** Proposal listed `project.rs: info and discover stubs` — actual file has 3 TODOs (`new`, `info`, `discover`). Effort impact: ~2–4h within P4.3's 40–62h tier; well within sizing slop. Caught by Phase 6 audit category 4. Severity: informational. Reinforcement: category 4's "verify what the proposal claims about repo state" pays off even for informational findings.

**HM-F5 — Two narrative iteration-ID refs escaped slug-qualification.** Lines 216 and 257 in the original draft contained `M8-I3-05` and `M4-I2-06` references in narrative paragraphs (architecture synthesis + Phase 0 worktree footnote) without slug-qualified anchors. The proposal's pattern (verified across 30+ other refs by audit) is parenthetical clarifications next to slug-qualified sections; these two slipped past. Caught by Phase 6 audit category 6 (structural consistency). Severity: informational. Reinforcement of CC-F2 / GD-F1 class. Specific lesson: subagent-drafted proposals will still need a final structural pass; don't expect 100% pattern adherence from a single agent dispatch.

**HM-F6 — Subagent-heavy execution model improves the retro-pass cost profile substantially.** SOP v1.2 quotes ~3× initial-application cost (e.g., 30 min initial → 90 min retro per the dogfood case). This case ran at ~35–45 minutes wall-clock for an 8-phase, ~487–785h initiative. The cost compression came from delegating the proposal-draft (would have been 4–6h human-time) to one subagent dispatch (~8 min wall) and the audit to another (~7 min wall), with the human-thread doing only orchestration + inline revisions + handoff. Not strictly a *failure* mode but worth recording as a quantified pattern. Severity: informational (positive). The implication: the SOP's quoted retro cost is conservative; for projects with rich source artifacts (investigation + planning sessions + milestone-index), a single docs-architect dispatch can produce a P5 draft that passes audit with concerns-not-blockers.

---

## Annotation against the parent SOP's phase shape

### P1: Scope intake & stability check

- **What happened**: skipped per Retroactive-Application Sub-Procedure. Scope is fixed by 8 ready milestones.
- **Did the phase mechanism help?**: N/A (correctly skipped).
- **Refinement implied**: none.

### P2: Prior-art search

- **What happened**: skipped wholesale; the investigation document IS the prior-art summary (covers recent-merges, in-flight, tool/file enumeration, ADR scan, basic-memory scan). v1.1 binding-standards scan addition not run separately because the project's binding standards (`CLAUDE.md`, the SOP itself, `tracker-config.md`) had been read during planning; no new evidence.
- **Did the phase mechanism help?**: N/A (skip was correct).
- **Refinement implied**: SOP's retro sub-procedure says "Run, scoped to the new version's additions." For this case, the new-version additions had no relevant scope. Worth adding to the sub-procedure: "if the new-version additions have already been satisfied as a side-effect of milestone planning (binding-standards reads, etc.), skip cleanly and document the reason."

### P3: Research dispatch

- **What happened**: skipped. Research already done (12-subagent investigation + 4 milestone-planning subagent waves).
- **Did the phase mechanism help?**: N/A (skip was correct).

### P4: Synthesis & boundary statement

- **What happened**: synthesis pre-existed in the investigation's "Corrected mental model" section; subagent quoted it directly into the proposal's Architecture section. Boundary statement minimal because no hub-project sibling proposals existed at draft time. Path:line citations verified by audit (F1/F2 corrections needed).
- **Did the phase mechanism help?**: Yes — the path:line citation requirement caught two factual errors at audit. Without it, the errors would have shipped.
- **Refinement implied**: none.

### P5: Slug allocation & draft proposal

- **What happened**: SLUGS.md created (first hub-project entry); proposal drafted by docs-architect subagent in one dispatch; slug-prefixed phase headers correctly applied. Cross-cutting integration table populated with 6 rows.
- **Did the phase mechanism help?**: Yes — the template's mandate for slug-prefixed headers + cross-cutting integration table directly determined the proposal structure. The subagent followed the template faithfully.
- **Refinement implied**: subagent-driven P5 should still have a final main-thread structural pass (HM-F5) — drafted into the SOP suggestion below.

### P6: Overlap audit

- **What happened**: dispatched general-purpose subagent with explicit scope bias (no scope re-litigation); 6 fixed categories run; verdict `pass-with-concerns` with 6 findings, 0 blockers. Two of the 6 (F2, F5) were genuine catches that would have shaped execution wrong.
- **Did the phase mechanism help?**: Yes — strongly. F2 (already-shipped check) and F5 (cross-project blast radius) were both findings the milestone reviews hadn't caught and arguably couldn't catch. The audit gate adds value at planning-complete maturity.
- **Refinement implied**: explicitly endorse the bias-toward-structural-checks scope for retroactive passes (don't re-litigate decomposition).

### P7: Revision & supersession patch list

- **What happened**: 6 inline edits applied; supersession-patches.md filed with 8 entries; same-MR patches applied immediately; pending-action-note filed for the cross-project Stable sibling.
- **Did the phase mechanism help?**: Yes — the v1.2 land-path matrix (same-MR / pending-action-note / tracked OQ / defer) made the F5 routing decision mechanical: sibling is `Stable`, no concurrent session, edit is small → pending-action-note path.
- **Refinement implied**: the pending-action-note pattern's third use (after F8 in seed and the dogfood) confirms it as a stable land path. Worth promoting from "added v1.2" to "standard practice".

### P8: Stability declaration & handoff

- **What happened**: 12-item checklist verified; Status flipped `Draft` → `Stable` with `Stabilized: 2026-05-05`; full handoff record table embedded in Tracking notes; downstream SOP (`hierarchical-initiative-planning`) was already at planning-complete state — handoff is retroactive.
- **Did the phase mechanism help?**: Yes — the checklist mechanically verified what would otherwise have been hand-waved; Item 12 (no `prop-<slug>/<phase-slug>` branches pushed) is exactly the gate the SOP's CI/CD case (CC-F5) wanted to add.
- **Refinement implied**: SOP could note that "retroactive handoff to an already-completed planning tree is valid" — distinct from the CC-F5 case (planning-tree-retroactive, the inverse).

### P9: Case study capture

- **What happened**: this artifact.
- **Did the phase mechanism help?**: Yes — the decision-gate triggers fired clearly (#4 + #2 + #6); no judgment call required.

---

## Refinements the case study supports

1. **Promote the subagent-heavy execution model to a documented retro-pass pattern** — addresses HM-F6; modifies SOP § Retroactive-Application Sub-Procedure cost discussion. Suggested addition: "When the project has rich source artifacts (investigation + planning + milestone-index), the proposal-draft phase can be a single subagent dispatch (~5–10 min wall) instead of 4–6h human-time, compressing the retro cost from ~3× initial to ~0.5–1× initial." Quantified by this case.
2. **Add a "main-thread structural pass" recommendation to subagent-driven P5** — addresses HM-F5; modifies P5 quality-gate guidance. Specific suggestion: "After a subagent draft, the main thread should grep the proposal for bare iteration-ID references (`grep -nE 'M[0-9]+-I[0-9]+'`) and verify each is parenthetical to a slug-qualified anchor. Subagents are reliable but not perfect at structural pattern adherence."
3. **Document audit category 4's value at planning-complete maturity** — addresses HM-F2; modifies SOP § Phase 6 audit-prompt notes. Specific suggestion: "Category 4 (already-shipped check) is highest-value when the proposal documents a long investigation. Investigation findings drift between investigation date and proposal-draft date; category 4 re-anchors the proposal to current repo state."
4. **Endorse the cross-project SLUGS.md scan in audit category 5** — addresses HM-F3; modifies SOP overlap-auditor template. Specific suggestion: "Category 5's evidence-gathering should always include a `find <workspace> -path '*/docs/proposals/SLUGS.md'` (or project-specific equivalent) to enumerate cross-project siblings — the most common cross-project blast-radius source is a sibling proposal authored in a different project's repo."
5. **Add "project-specific proposal location" guidance** — addresses no specific failure but resolves an SOP flexibility question this case raised. Specific suggestion: "The SOP's `docs/proposals/` directory is a default; projects with existing planning-doc conventions (e.g., basic-memory `development-plans/`) may align proposal location with that convention. SLUGS.md must remain adjacent to the proposals it indexes."

---

## Cross-cutting questions surfaced

- **When does retroactive Phase 9 capture itself trigger another revision?** This case suggests refinements 1–5 above; should they wait for cross-case analysis, or roll into a v1.3 immediately? (Default per SOP: wait for cross-case analysis. But "subagent-heavy retro pattern" is well-evidenced after a single case if its cost-compression claim holds across one more dogfood.)
- **What's the right cadence for re-running Phase 6 audit during long-lived initiative execution?** The audit captures state at proposal-stabilization. For an ~487–785h initiative spanning many calendar months, repo state and sibling-proposal state will drift. Should Phase 6 re-run be a milestone-level event (at every milestone close) or only on supersession-trigger?
- **Does the pending-action-note pattern need a deletion convention?** The seed case's F8 note was filed and resolved; this case files another. As pending-action-notes accumulate, when do they get garbage-collected? (No SOP guidance yet.)

---

## What this case adds beyond [prior cases]

1. **Vs. `guardrail-stack-2026-05-04` (v1.0 seed)**: this case is an order of magnitude larger (8 phases / ~487–785h vs. seed's 7 phases / ~3 weeks); demonstrates the SOP scales to multi-month initiatives without restructuring.
2. **Vs. `guardrails-stack-dogfood-2026-05-05` (v1.1 dogfood seed)**: this is the second retroactive-application case, against a *different project* and a *much larger* scope. The cost profile is materially different (~30–45min vs. ~90min), driven by subagent delegation. First quantified evidence that subagent-heavy execution is the right pattern for retro passes when source artifacts are rich.
3. **Vs. `cicd-pipeline-2026-04-13`**: that case ran category-6 (structural) catches against a long-lived in-flight proposal; this case adds category-5 (cross-project) catches against a *Stable* sibling proposal, validating that workspace-wide enumeration in audit prompts is necessary, not optional.
4. **Vs. `phase-6-ml-2026-04-28`**: that case introduced cross-cutting integration points and binding-standards scan; this case exercises both at retro pass time and confirms they integrate cleanly with the retroactive sub-procedure.
5. **Vs. all prior**: first case where audit ran *after* milestone-level reviews already passed three rounds. Establishes that the audit gate adds value at planning-complete maturity (F2 + F5 catches that milestone reviews structurally cannot).

---

## Observations

- [observation] [trigger:retroactive proposal cost] subagent-heavy retro-pass cost: ~35–45 min wall-clock for 8-phase / ~487–785h initiative when source artifacts (investigation + planning sessions + milestone-index) are rich; ~3× initial estimate is conservative #cost-profile #subagent-pattern
- [observation] [trigger:audit value at planning-complete] Phase 6 caught 2 substantive findings (HM-F2, HM-F5) after milestone reviews had passed three rounds; categories 4 + 5 specifically catch what milestone reviews structurally cannot #audit-value #post-planning
- [observation] [trigger:cross-project sibling collision] enumerate workspace `SLUGS.md` files in audit category 5 evidence-gathering; sibling proposals in different project repos are the most common cross-project blast-radius source #category-5 #cross-project-enumeration
- [observation] [trigger:subagent draft structural drift] subagent-drafted proposals will have 1–3 bare iteration-ID references that escape slug-qualification; main-thread structural pass via grep is the cheapest catch #subagent-quality #main-thread-pass
- [observation] [trigger:pending-action-note third use] pending-action-note pattern used for the third time across the case base (F8 seed → guardrails dogfood → this case); pattern is stable #pending-action-note #cross-session-handoff
- [observation] [trigger:project-specific proposal location] proposal location aligned with project's existing `development-plans/` convention instead of SOP-default `docs/proposals/`; SLUGS.md placed adjacent; flexibility validated #project-flexibility
- [observation] [trigger:slug anchor for retroactive] retroactive proposal slug anchored to investigation-start date (0428), not the retro-pass date (0505); semantic anchor wins for substantive-start dates #slug-convention
- [observation] [trigger:already-shipped check value] category 4 caught HM-F2 (factual framing error in investigation-derived content); category 4's value compounds when proposal documents a long-running investigation #category-4-value

---

## Relations

- relates_to [[meta/procedures/research-and-proposal-authoring/standard-procedure]] — parent SOP being case-studied
- relates_to [[meta/procedures/research-and-proposal-authoring/case-studies/guardrails-stack-dogfood-2026-05-05]] — prior retroactive-application case (v1.2 seed)
- relates_to [[meta/procedures/research-and-proposal-authoring/case-studies/_cross-case-analysis-2026-05-05]] — cross-case analysis that drove v1.1
- relates_to [[meta/procedures/research-and-proposal-authoring/case-studies/cicd-pipeline-2026-04-13]] — category-6 retroactive-application precedent
- relates_to [[meta/procedures/research-and-proposal-authoring/case-studies/phase-6-ml-2026-04-28]] — cross-cutting integration / binding-standards source case
- relates_to [[meta/procedures/case-study-capture/standard-procedure]] — sub-procedure invoked in this case's P9
- relates_to [[projects/hub/development-plans/hub-marketplace-redesign-04-28-2026]] — proposal under audit
- relates_to [[projects/hub/development-plans/hub-restructuring-investigation-2026-04-28]] — investigation that seeded the proposal
- relates_to [[projects/clusterbase-holos/notes/pending-prop-hubmkt-0428-overlap]] — pending-action-note filed by this pass
- relates_to [[projects/hub/research/audits/overlap-audit-prop-hubmkt-0428-2026-05-05]] — audit report
- relates_to [[projects/hub/development-plans/hub-marketplace-redesign-2026/supersession-patches]] — supersession patch list
