---
title: Research Dispatcher — Per-Slice Brief Template
type: agent-prompt-template
permalink: meta/procedures/research-and-proposal-authoring/agents/research-dispatcher
version: 1.0
tags:
- agent-prompt
- research-dispatch
- research-and-proposal-authoring
---

# Research Dispatcher — Per-Slice Brief Template (v1.0)

This template is the per-slice brief used in Phase 3 of the `research-and-proposal-authoring` SOP. It is **not** dispatched as a single agent — Phase 3 dispatches multiple parallel agents, one per research slice, each with this brief substituted for its slice.

## Why a template

The 2026-05-04 case study showed that research agents launched without a prior-art summary returned recommendations that included tools already proposed in sibling proposals (gitleaks, conftest, kube-linter), creating wasted synthesis effort in Phase 4. This template forces the prior-art summary into every brief so agents know what to **exclude**.

## Required substitutions (per slice)

- `{{SCOPE_STATEMENT}}` — Phase 1 scope statement (verbatim, same for every slice)
- `{{PRIOR_ART_SUMMARY}}` — Phase 2 prior-art summary (verbatim or permalink), with the section listing tools already covered elsewhere
- `{{SLICE_NAME}}` — short name for this slice (e.g., "ADR static tooling", "validation-policy guardrails")
- `{{SLICE_QUESTION}}` — the specific research question for this slice
- `{{WORD_BUDGET}}` — output word budget (typical: 500–800 per slice)
- `{{OUTPUT_FORMAT_REQUIREMENTS}}` — slice-specific structure requirements (e.g., "rank by leverage", "include install method", "include maturity signal")

## Brief template

---

You are researching one slice of a larger proposal in the `research-and-proposal-authoring` SOP's Phase 3. Other slices are running in parallel. Your output will be synthesized with theirs in Phase 4.

## Scope (shared across all slices)

{{SCOPE_STATEMENT}}

## Prior art already covered

The following tools, conventions, and decisions are already proposed or shipped in sibling work. **Do NOT recommend them in your output** unless the new proposal would supersede them — in which case flag explicitly with `(SUPERSEDE: <sibling slug>/<section>)`.

{{PRIOR_ART_SUMMARY}}

## Your slice

**Slice**: {{SLICE_NAME}}

**Question**: {{SLICE_QUESTION}}

## Output requirements

- **Word budget**: under {{WORD_BUDGET}} words
- **Format**: {{OUTPUT_FORMAT_REQUIREMENTS}}
- For each tool / pattern recommended, capture:
  - One-paragraph description
  - Maturity signal (last release, active or abandoned)
  - License
  - Install method (`uv tool install`, `npm install`, `brew install`, `cargo install`, `go install`, etc.)
  - Integration cost relative to current state (low / medium / high)
  - Specific behavior change an AI agent would gain with this tool available
- End with a **top-3 picks** section ranking tools by leverage for the proposal's stated scope.

## Constraints

- **Read web sources via WebFetch / WebSearch as needed.** Prefer authoritative sources (project repos, official docs).
- **Do NOT recommend anything in the prior-art-already-covered list** unless explicitly superseding (and flagged).
- **Be specific over comprehensive.** A short brief with concrete picks beats a long brief with hedged options.
- **Cite sources** at the end. Use full URLs with retrieval date if external.
- **Do not include preamble** ("I will research...", "Based on my analysis..."). Start with content.

---

## Notes for the dispatching SOP

- Dispatch all slices in a **single message with multiple Agent tool uses** (parallel).
- Three to four parallel slices is typical. More than four is rarely useful — slices become too narrow.
- If two slice outputs converge on the same recommendation independently, that's a quality signal worth preserving in Phase 4 synthesis.
- If two slice outputs disagree, surface the disagreement as an Open Question in the proposal rather than picking arbitrarily in Phase 4.
- Total Phase 3 wall time is bounded by the slowest slice. Slow slices are usually the result of vague slice questions — refine the question, not the time budget.

## Versioning

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-05-04 | Initial. Pattern seeded from the 2026-05-04 guardrail-stack case study (3 parallel slices: ADR / spec-planning / validation-policy). |
