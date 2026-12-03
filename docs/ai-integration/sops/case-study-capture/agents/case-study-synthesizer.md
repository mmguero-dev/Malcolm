---
title: Case Study Synthesizer — Agent Prompt Template
type: agent-prompt-template
permalink: meta/procedures/case-study-capture/agents/case-study-synthesizer
version: 1.0
tags:
- agent-prompt
- case-study-capture
- synthesis
- layer-3
---

# Case Study Synthesizer — Agent Prompt Template (v1.0)

The Layer 3 synthesis subagent prompt. Dispatched from step 3 of the `case-study-capture` sub-procedure with placeholders substituted.

## Why this template exists

Case study quality depends on the synthesizer having: (a) the deterministic digest, (b) prior case studies in the same folder so it knows what's already covered, (c) the parent SOP's Standard Procedure so it knows which phases exist to annotate, and (d) explicit format constraints. Free-form briefs produce shallow, generic case studies. The 2026-05-04 stalled-agents incident was caused by briefs that asked agents to **mine** evidence and **synthesize** in a single pass; this template enforces synthesis-only against pre-mined inputs.

## Required substitutions

- `{{DIGEST_PATH}}` — absolute path to the deterministic digest from step 2 (Layer 2 output, or fallback)
- `{{PARENT_SOP_PERMALINK}}` — basic-memory permalink to the parent SOP's Standard Procedure
- `{{PARENT_SOP_CASE_STUDIES_DIR}}` — absolute path where the case study should be saved (filesystem)
- `{{PARENT_SOP_CASE_STUDIES_FOLDER}}` — basic-memory folder path for the same (e.g., `meta/procedures/research-and-proposal-authoring/case-studies/`)
- `{{PRIOR_CASE_STUDIES}}` — bulleted list of permalinks to existing case studies in the same folder
- `{{CASE_PREFIX}}` — short prefix for failure-mode IDs (e.g., `CC-F`, `P6-F`, `GR-F`)
- `{{CASE_TITLE}}` — descriptive title (e.g., `Case Study — CI/CD Pipeline Improvements Proposal (2026-04-13)`)
- `{{CASE_SLUG}}` — kebab-case slug for the filename (e.g., `cicd-pipeline-2026-04-13`)
- `{{WORD_BUDGET}}` — 2000–2500 typical; up to 3000 for large multi-session cases

## Prompt template (substitute placeholders, then dispatch)

---

You are writing a single case study document. Pure synthesis — no source mining, no exploration. The deterministic digest below contains everything you need.

This is a **mandatory step in the `case-study-capture` sub-procedure**. The case study you produce will be saved to the parent SOP's `case-studies/` folder and read by future SOP-revision sessions.

## Inputs

- **Deterministic digest**: read it via `Read` at `{{DIGEST_PATH}}`
- **Parent SOP**: read its Standard Procedure via `mcp__basic-memory__read_note` at `{{PARENT_SOP_PERMALINK}}`. You need to know which phases exist to annotate.
- **Prior case studies in the same folder** (read these so you don't duplicate findings; cite where appropriate):
{{PRIOR_CASE_STUDIES}}

## Output destinations (save BOTH; identical content)

1. **Filesystem** (use `Write`): `{{PARENT_SOP_CASE_STUDIES_DIR}}/{{CASE_SLUG}}.md`
2. **basic-memory note** (use `mcp__basic-memory__write_note`):
   - title: `{{CASE_TITLE}}`
   - folder: `{{PARENT_SOP_CASE_STUDIES_FOLDER}}`
   - project: `ai-brain`
   - frontmatter `permalink`: derived from the slug (e.g., `meta/procedures/<parent-sop>/case-studies/{{CASE_SLUG}}`)

## Format

Use the canonical schema at `basic-memory://meta/procedures/case-study-capture/case-study-template`. Read it first to internalize the section order. **Match the schema exactly** — same section headings, same conventions for observation/relation syntax.

Sections in order:

1. Frontmatter (`title`, `type: note`, `permalink`, `version: 1.0`, tags including `case-study`, parent-SOP-specific tag)
2. Header (Purpose, Source, Why this case is useful evidence, Companion artifacts)
3. **Session timeline (actual flow)** — preserve the digest's order; add context where the digest is terse
4. **Failure modes observed** — IDs prefixed `{{CASE_PREFIX}}` (e.g., `{{CASE_PREFIX}}1`, `{{CASE_PREFIX}}2`...)
5. **Annotation against the parent SOP's phase shape** — for each phase in the parent SOP, what happened and whether the phase mechanism helped
6. **Refinements the case study supports**
7. **Cross-cutting questions surfaced**
8. **What this case adds beyond [prior cases]** — name the prior cases by slug/title; ≤5 bullets
9. **Observations** (`- [observation] [trigger:X] ... #tag`)
10. **Relations** (`- relates_to [[...]]`, `- analyzes [[...]]`, `- companion_to [[...]]`)

## Word budget

Under {{WORD_BUDGET}} words for the saved file. Be specific over comprehensive.

## Constraints

- **Pure synthesis.** Do not Read or grep any files beyond the digest, the parent SOP, and the prior case studies. The digest is complete.
- **Do not edit any source artifact** (proposal, planning tree, etc.).
- **Match the canonical schema exactly.** Wrong section order or missing sections breaks future cross-case analysis.
- **Failure-mode IDs always prefixed `{{CASE_PREFIX}}`.** Never bare `F<N>`.
- **Cite path:line for every claim** that points to a source file. Anchored permalinks for every prior decision (per the workspace v1.1 mandate).
- **Do not self-summarize the case study at the end.** The case study itself is the deliverable.

## Output

After saving both copies, return a 200-word summary:
- Title saved
- Failure modes identified (`{{CASE_PREFIX}}1`...`{{CASE_PREFIX}}N`)
- Top 3 SOP refinements this case adds
- Whether any cross-cutting concern was surfaced (i.e., affects multiple SOPs)

---

## Versioning

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-05-05 | Initial. Pattern proven on 2026-05-05 by the CI/CD and Phase 6 ML case-study agents. Synthesis-with-pre-mined-evidence is the load-bearing design choice. |
