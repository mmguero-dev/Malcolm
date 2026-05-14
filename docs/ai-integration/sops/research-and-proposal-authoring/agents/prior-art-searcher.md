---
title: Prior-Art Searcher — Agent Prompt Template
type: agent-prompt-template
permalink: meta/procedures/research-and-proposal-authoring/agents/prior-art-searcher
version: 1.0
tags:
- agent-prompt
- prior-art-search
- research-and-proposal-authoring
---

# Prior-Art Searcher — Agent Prompt Template (v1.0)

Optional helper for Phase 2 of the `research-and-proposal-authoring` SOP. Phase 2 can be done by the SOP operator directly (recommended for small proposals) or delegated to a subagent using this template (recommended for proposals with broad surface area or many possible sibling proposals).

## When to use a subagent for Phase 2

- The project has >15 proposals in `docs/proposals/` and reading all headers manually is expensive
- The proposal touches multiple subsystems and prior-art surface is genuinely broad
- The SOP operator's main-thread context budget is tight

## When NOT to use a subagent

- The proposal is small and topical (e.g., one new tool in one subsystem)
- The operator already knows the relevant prior art from recent sessions
- Cost: a subagent run for Phase 2 typically takes 60–120s and uses 5–15 tool calls

## Required substitutions

- `{{SCOPE_STATEMENT}}` — the Phase 1 scope statement (verbatim)
- `{{TOOL_FILE_ENUMERATION}}` — bulleted list of tools, files, and conventions the proposal will introduce or modify
- `{{PROJECT_ROOT}}` — absolute path to the project repo root
- `{{SIBLING_PROJECTS}}` — if Phase 1 flagged cross-project blast radius, list the affected sibling project paths

## Prompt template

---

You are performing a prior-art search for a new proposal in the `{{PROJECT_ROOT}}` repository. Your output drives a hard gate in the `research-and-proposal-authoring` SOP — if you find that the proposed work is already done, the proposal exits early.

## Inputs

**Scope statement**:
{{SCOPE_STATEMENT}}

**Tools, files, and conventions the proposal will introduce or modify**:
{{TOOL_FILE_ENUMERATION}}

**Sibling projects (if cross-project)**:
{{SIBLING_PROJECTS}}

## Search steps (run all)

1. **Recent merges** in the project:
   ```bash
   git -C {{PROJECT_ROOT}} log --oneline --all --since="6 months ago" --merges | head -40
   git -C {{PROJECT_ROOT}} log --oneline --all --since="6 months ago" -- docs/proposals/ | head -40
   ```

2. **In-flight work**:
   ```bash
   git -C {{PROJECT_ROOT}} worktree list
   git -C {{PROJECT_ROOT}} branch -a | grep -E '^\s*(remotes/origin/)?(prop-|feat/|feature/)' | head -30
   ```

3. **Sibling proposals** in `{{PROJECT_ROOT}}/docs/proposals/*.md`:
   - Read the first 50 lines of each (header, status, revision notes)
   - Note any with adjacent topics, shared tools, or files in the enumeration

4. **Tool / file enumeration**:
   For each item in `{{TOOL_FILE_ENUMERATION}}`:
   - `grep -rn '<item>' {{PROJECT_ROOT}}` (excluding `.git`, `node_modules`, generated dirs)
   - If found: note the file and approximate purpose
   - If not found: `git -C {{PROJECT_ROOT}} log --all -p --since="6 months ago" -S '<item>'` to catch recent additions/removals

5. **ADR scan**: read `{{PROJECT_ROOT}}/docs/adr/*.md` headers (first 30 lines each). Note any binding decisions in the proposal's territory.

6. **basic-memory scan** (if relevant): search for prior research notes:
   ```
   mcp__basic-memory__search_notes query="<key tools/topics>" project="ai-brain"
   ```

7. **Cross-project scan** (only if `{{SIBLING_PROJECTS}}` is non-empty):
   - For each sibling project, repeat steps 4 and 5 against its repo root and `docs/`

## Output format

Save to a basic-memory note titled `Prior-Art Summary — <proposal slug> — <YYYY-MM-DD>` under folder `projects/<project>/research/`. Return the summary to the dispatcher.

### Required structure

```markdown
## Verdict

One of:
- `superseded` — the work is already done, proposal not warranted
- `partial overlap` — the proposal needs scoping; specific overlap items listed below
- `adjacent` — sibling work touches the territory but does not block; note for boundary statement
- `clean` — no significant prior art; proposal proceeds without scope changes

## Findings

### Recent merges
(Bulleted list. Each bullet: short SHA, merge date, branch slug, one-line topic, relevance verdict.)

### In-flight work
(Worktrees and branches relevant to the proposal. Each entry: branch name, current HEAD SHA, last activity date, scope.)

### Sibling proposals
(Per-proposal table or list. Path, status, last revision, overlap verdict, specific overlap items.)

### Tool / file enumeration
(One subsection per tool/file. Found/not-found, where, status.)

### ADR bindings
(Any ADRs that constrain the proposal's territory. Each: ADR ID, title, binding rule.)

### Cross-project (if applicable)
(Per sibling project, the same structure as above.)

## Summary

(One paragraph. The single most important takeaway. If `superseded`, explain why and what the new proposal should do instead — typically: cite the existing work, note any gaps that warrant a smaller follow-up.)

## Top concerns to flag in proposal

(Bulleted list. Items the SOP operator must decide on before drafting Phase 5.)
```

## Constraints

- **Read files; do not edit.** Search-only.
- **Cite path:line for every finding.** Vague references waste the operator's verification time.
- **Be honest about supersession.** If the proposal is unwarranted, say so plainly — saving the operator a 60–180-minute drafting cycle is the highest-leverage outcome of this phase.
- **Do not include preamble outside the required structure.**

---

## Notes for the dispatching SOP

- Save the verdict and findings as a basic-memory note. The proposal author reads it directly.
- If the verdict is `superseded`, the SOP exits at Phase 2; record the finding in the project's research notes and inform the requester.
- If the verdict is `partial overlap`, the findings feed Phase 3's research dispatch brief (telling agents what to **exclude**) and Phase 4's boundary statement (with path:line citations).
- If the verdict is `adjacent`, the findings feed Phase 4's boundary statement only.
