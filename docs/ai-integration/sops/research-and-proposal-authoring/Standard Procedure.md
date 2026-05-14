---
title: Standard Procedure
type: note
permalink: meta/procedures/research-and-proposal-authoring/standard-procedure
version: 1.2
tags:
- standard-procedure
- sop
- proposal-authoring
- research
- pre-planning
- overlap-audit
---

# Research and Proposal Authoring — Standard Procedure

## Overview

This SOP turns an idea or problem statement into a **review-hardened, stable, handoff-ready proposal document** that the downstream `hierarchical-initiative-planning` SOP can consume without re-litigating overlap, ownership, or scope. It is the upstream sibling of that SOP — together they cover idea → proposal → milestones → iterations → issues → execution.

**When to use this SOP:**

- A new initiative is being scoped that may become a multi-milestone proposal.
- Multiple parallel initiatives are in flight and overlap risk is non-trivial.
- The idea touches files, tools, or conventions that other proposals have introduced or are introducing.
- The work spans more than a single feature (single-feature work uses spec-kit directly).

**When NOT to use this SOP:**

- Single-feature work — use spec-kit (`/speckit.specify`, `/speckit.plan`, `/speckit.tasks`).
- Architectural decisions that are settled enough to record but not implement — use ADRs (`docs/adr/NNN-*.md`).
- Bug fixes, dependency bumps, or routine maintenance — use git directly.
- Idea capture or brainstorming — use basic-memory notes.

**Relationship to other SOPs:**

- **Upstream**: nothing — this is the first formal stage.
- **Sibling**: `hierarchical-initiative-planning` (downstream consumer of the proposal this SOP produces). Contract is enforced at handoff (Phase 8).
- **Sibling**: spec-kit (per-feature). Spec-kit operates one level below this SOP and is invoked from inside the planning tree.
- **Downstream (after planning)**: execution-time SOPs (development session resumption, etc.).

**Total time**: 4–12 hours depending on scope. A small proposal (1–2 day implementation) takes ~4 hours. A large multi-phase proposal (multiple weeks of work) takes 8–12 hours, often spread across multiple sessions.

---

## Why this SOP exists

This SOP was authored 2026-05-04 in response to a specific failure pattern: the **agentic-guardrail-stack proposal** was drafted, then audited, and the audit found four substantive problems (one section already shipped via a sibling proposal, a tool placed in the wrong layer, an internal-consistency drift between a boundary table and the section it claimed to summarize, and a direct file-collision with a sibling proposal's pre-commit config). These failures were caught by an overlap-audit subagent that ran *only because the user explicitly requested it*. Without the audit, the proposal would have shipped with all four issues. See `case-studies/guardrail-stack-2026-05-04.md` for the full evidence base.

The failure modes were not specific to that one proposal. They are predictable consequences of authoring proposals without:
1. A mandatory prior-art search before drafting
2. A naming convention that prevents phase-number namespace collision
3. A required overlap audit before the proposal is declared stable
4. A supersession step that propagates changes back to affected upstream docs
5. A handoff contract matching the downstream planning SOP's input expectations

This SOP encodes those gates so they happen automatically, not by user prompt.

---

## Core Concepts

### The 9-phase shape

```
Phase 1: Scope Intake & Stability Check          (15-30m)
Phase 2: Prior-Art Search (mandatory gate)       (15-45m)
Phase 3: Research Dispatch                       (30-90m, mostly parallel agent time)
Phase 4: Synthesis & Boundary Statement          (30-60m)
Phase 5: Slug Allocation & Draft Proposal        (60-180m)
Phase 6: Overlap Audit (mandatory subagent)      (20-45m)
Phase 7: Revision & Supersession Patch List      (30-90m)
Phase 8: Stability Declaration & Handoff         (15-30m)
Phase 9: Case Study Capture (conditional)        (5-45m, often skipped)
```

Phases 1–8 are sequential, not parallel. Phase 3 dispatches parallel subagents, but the rest of the SOP executes in order. Phases 6 and 7 may iterate (audit → revise → re-audit) until stable. Phase 9 is conditional — runs only when the decision gate trips. See the `case-study-capture` shared sub-procedure for details.

### The proposal slug

Every proposal allocated under this SOP gets a unique `slug` of the form:

```
prop-<short>-<MMDD>
```

Where `<short>` is a kebab-case 1-3 word summary and `<MMDD>` is the date the proposal is allocated. Examples: `prop-cicd-0413`, `prop-guardrails-0504`, `prop-eso-0314`.

The slug is the **single source of identity** for the proposal across all artifacts:
- Proposal filename: `docs/proposals/<descriptive-name>-<MM-DD-YYYY>.md`
- Branch names: `<slug>/<phase-slug>` (e.g., `prop-cicd-0413/phase-1-2.1`)
- Worktree directories: `../<slug>-<phase-slug>`
- Phase headers in the proposal: `## <slug>/P1: <Phase Name>` (see Naming Convention below)
- Cross-proposal references: `<slug>/<their-section>` (never bare `Phase N`)

The slug is allocated and registered in Phase 5 (see Slug Allocation Sub-Procedure).

### The proposal template (enforced)

Every proposal authored under this SOP starts from `proposal-template.md` in this SOP package. The template is **not optional**. It enforces:

- Header block: `Date`, `Status`, `Branch`, `Slug`
- Slug-prefixed phase headers (preventing the namespace collision failure mode)
- Required sections: Background, Goals/Non-goals, Architecture or equivalent design, Phases, Implementation Summary, Risks, Success Criteria, Open Questions, Tracking Notes

Exemptions exist for very small proposals (see Phase 1 sizing heuristic) but the slug and the phase-header convention are never optional.

### The overlap audit as mandatory gate

Phase 6 dispatches an overlap-audit subagent using a **structured prompt template** at `agents/overlap-auditor.md`. The audit is mandatory before the proposal can advance to Phase 7. The audit prompt is itself versioned — improvements roll forward in the SOP changelog.

The audit performs six fixed check categories:
1. **Tool/concept overlap** — every tool/file/concept the new proposal proposes, checked against sibling proposals
2. **Filesystem-artifact overlap** — every file the proposal will create/edit, checked against in-flight branches and sibling proposals
3. **Boundary-claim verification** — every "X is owned by [other]" claim must cite path:line in the named owner doc
4. **Already-shipped check** — every "this proposal will create X" statement, checked against current repo state and recent merges
5. **Cross-repo / cross-project blast radius** — flag anything that touches `_hub/`, sibling project repos, or shared infrastructure
6. **Structural consistency** — proposal's own structure (duplicate section numbers, broken anchors, slug-naming violations, table-vs-body mismatches) — added v1.1 from the CI/CD case (CC-F2)

The audit returns a verdict: `pass` | `pass-with-concerns` | `needs-revision`. Verdicts other than `pass` block Phase 8 until resolved.

### The supersession patch list

When the audit finds that the new proposal supersedes part of a sibling proposal, the new proposal's revision step (Phase 7) does **not** just edit itself. It produces a `supersession-patches.md` artifact listing each affected upstream doc and the exact text/marker to add. Patches either land in the same MR as the new proposal, or are recorded as tracked Open Questions (using the downstream SOP's OQ machinery) so they are not silently lost.

### The handoff contract

Phase 8 produces a checklist matching `hierarchical-initiative-planning`'s Phase 1 input requirements. The proposal cannot advance past this SOP without the checklist passing. The checklist is the formal handoff seam between the two SOPs.

---

## Directory Structure

Proposals live in the project's `docs/proposals/` directory. Per-proposal artifacts:

```
<project-root>/
  docs/
    proposals/
      <descriptive-name>-<MM-DD-YYYY>.md       # The proposal itself
      SLUGS.md                                  # Project-local slug registry
      <slug>/                                   # Optional companion folder for large proposals
        supersession-patches.md                 # Phase 7 output
        audit-report.md                         # Phase 6 output (or basic-memory note)
        research-notes/                         # Phase 3 outputs (or basic-memory)
```

Companion folders are recommended for proposals >2000 lines, optional otherwise. For smaller proposals the audit report and supersession list can live as basic-memory notes under `projects/<project>/research/`.

The proposal text itself is the canonical artifact. Everything else can be regenerated from it plus the source repo state.

---

## The 8-Phase Process

### Phase 1: Scope Intake & Stability Check (15–30m)

**Purpose**: produce a written scope statement; decide whether this idea actually warrants a proposal at all.

**Steps:**

1. **Capture the user's intent verbatim.** Copy the original prompt or problem statement into a working note (basic-memory or a scratch file).
2. **Answer four scope questions explicitly.** Write them down.
   - **What does "done" look like?** One sentence. If you can't answer in one sentence, the scope is too vague.
   - **Rough effort** in days or weeks. Order-of-magnitude is fine.
   - **Standalone or extension?** Choose one of:
     - (a) Standalone proposal under this SOP
     - (b) Revision/extension to an existing proposal — record which one
     - (c) Architectural decision only — use an ADR instead, exit this SOP
     - (d) Bug fix or routine maintenance — use git directly, exit this SOP
     - (e) Single-feature work — use spec-kit directly, exit this SOP
   - **Cross-project blast radius?** Does it touch `_hub/`, multiple AIGENTIC projects, or shared infrastructure? If yes, flag for hub maintainer.
3. **Sizing-heuristic check.** Order-of-magnitude effort:
   - **<1 day**: probably not a proposal — consider an ADR or direct implementation.
   - **1–3 days**: small proposal. Lighter Phase 5 (skip Phase 0 ceremony, fewer phases inside the proposal).
   - **3 days – 2 weeks**: standard proposal. Full SOP applies.
   - **>2 weeks**: large proposal. Plan to split into multiple smaller proposals OR accept that planning will require multiple sessions.
4. **Stability check.** Is the underlying intent stable, or still evolving? If still evolving — stop. Stabilize the intent first (with the user, or by writing alternatives down). A moving scope wastes Phase 2–7 effort.
5. **Deployment-dependencies enumeration.** List every external system or piece of infrastructure that must be reachable to *complete* (not just plan) any phase. This is distinct from listing dependencies in the Risks section — those are can-go-wrong items; this list captures must-be-up items. Examples: `gitlab.skynet` for pushing branches, `registry.mythos.cluster` for image pushes, in-cluster ESO controllers for secret reconciliation, the cluster API server for `kubectl apply`, hub maintainer availability for cross-project changes. Each item gets one line: `<system>: needed for <which phase> <which step>`. Originated from the CI/CD case (CC-F4): Phase 3.1 was "local-complete since 2026-04-15" because pushing to `gitlab.skynet` was DNS-blocked — a dependency the proposal didn't surface.

**Output**: a 1-paragraph scope statement saved to a working note, with explicit answers to all four scope questions and a sizing-heuristic verdict.

**Exit criteria:**
- Scope statement is written and stable
- Outcome (a) is selected — if any other outcome was selected, this SOP exits here

---

### Phase 2: Prior-Art Search (15–45m, MANDATORY GATE)

**Purpose**: discover everything in the repo and adjacent repos that already covers, conflicts with, or constrains the proposed work — *before* research dispatch and *before* drafting.

This phase is non-skippable. It is the highest-leverage phase in the entire SOP. The 2026-05-04 case study showed that skipping it caused the two most expensive failure modes (an obsolete-by-already-shipped section, and a direct file collision with a sibling proposal). Both would have been caught here.

**Steps:**

1. **Recent-merges scan.** From the project root:
   ```bash
   git log --oneline --all --since="6 months ago" --merges | head -40
   git log --oneline --all --since="6 months ago" -- docs/proposals/ | head -40
   ```
   Note any merged proposals with adjacent slugs or topics.
2. **In-flight work scan.** From the project root:
   ```bash
   git worktree list
   git branch -a | grep -E '^\s*(remotes/origin/)?(prop-|feat/|feature/)' | head -30
   ```
   Note in-flight worktrees and branches. Any branch named `prop-*` is an active proposal — read its parent proposal doc.
3. **Sibling-proposal scan.** Read the headers (first 50 lines) and revision notes of every `docs/proposals/*.md` from the last 12 months. Note overlapping topics, shared tools, or files the new proposal expects to touch.
4. **Tool and file enumeration.** List the tools, files, and conventions the new proposal will introduce or modify. For each:
   - Grep the current tree to see if it already exists.
   - Grep recent commits (`git log -p --since="6 months ago"`) for mentions.
   - Note where it lives if found.
5. **ADR scan.** Read all ADRs in `docs/adr/`. Note any that bind decisions in the proposal's territory.
6. **Binding-standards scan.** Read every `docs/<category>/AGENTS.md` file in the project (component contracts), every `docs/<category>/<component>/` subtree the proposal touches, and any cross-cutting standards docs (e.g., `docs/certificates/certificate-management.md`, `docs/infrastructure/`, `docs/identity/`). Also read top-level `CLAUDE.md` and `docs/AGENTS.md` for binding rules. The Phase 6 ML case (P6-F1) showed: an iteration was planned without consulting `docs/certificates/certificate-management.md`, which contained a binding MUST-use rule that contradicted the planned approach. The downstream `hierarchical-initiative-planning` SOP added this requirement at v1.1 for planning; the upstream proposal SOP needs the same coverage at proposal time. Cite anchored permalinks for every binding rule that constrains the proposal (format per the existing SOP v1.1 mandate).
7. **Cross-project scan.** If Phase 1 flagged cross-project blast radius:
   - List sibling repos via `mani list projects` from the workspace root.
   - For each affected repo, grep for the same tools/files/conventions.
   - Read `_hub/_config/` for any centralized config that would be affected.
8. **basic-memory scan.** Search for relevant prior research:
   ```
   mcp__basic-memory__search_notes query="<key tools/topics>" project="ai-brain"
   ```

**Output**: `prior-art-summary.md` (working note, can live in basic-memory or a scratch file). Lists, for each finding:
- What was found
- Where (file path, branch name, commit SHA, basic-memory permalink)
- Whether it constrains, conflicts with, or already implements part of the proposed work
- Verdict: `superseded` (the proposal is unnecessary), `partial overlap` (proposal needs scoping), `adjacent` (note for boundary statement), `clean` (no impact)

**Exit criteria:**
- Every tool/file/convention from Phase 1's enumeration is checked
- The summary explicitly answers: "Is the proposal still warranted, or has it been overtaken by other work?"
- If `superseded` — exit this SOP, recommend a smaller follow-up or no action
- If `partial overlap` — feed findings into Phase 3 brief so research agents know what to exclude

---

### Phase 3: Research Dispatch (30–90m, mostly parallel agent time)

**Purpose**: gather current external knowledge (tools, libraries, patterns, prior art outside the repo) that will inform the proposal's content.

**Steps:**

1. **Decide research slices.** A typical proposal benefits from 2–4 parallel research streams. Identify orthogonal slices (e.g., for a guardrail proposal: ADR tooling / spec-planning tools / validation policy tools). Slices should be near-independent — overlap signals weak slicing.
2. **Build per-slice briefs.** Each brief includes:
   - The Phase 1 scope statement
   - The Phase 2 prior-art summary (so agents know what to **exclude**)
   - The slice's specific question
   - Word budget (typical: 500–800 words per slice)
   - Output format requirements (e.g., "rank by leverage", "include install method", "include maturity signal")
3. **Dispatch agents in a single message** (parallel tool use). Use the `general-purpose` agent type unless a specialized one fits.
4. **Collect outputs.** Each agent returns its slice's report. Save raw outputs (the user-facing summary plus the saved basic-memory note if any) to a working note.

**Quality signal**: if 3+ independent agents converge on the same recommendations, that's evidence the recommendation is robust. If agents diverge, surface the divergence in synthesis.

**When to skip Phase 3**: very small proposals where the research is already known (e.g., a refactor that uses tools the team has shipped before). Document the skip in Phase 4 synthesis.

**Output**: per-slice research reports (raw) and a working note linking them.

---

### Phase 4: Synthesis & Boundary Statement (30–60m)

**Purpose**: turn raw research outputs into a coherent recommendation, with explicit evidence for every cross-proposal claim.

**Steps:**

1. **Synthesize across slices.** Build a single recommendation table or layered architecture. Note where slices converged (high-confidence picks) and where they diverged (decision points to surface in the proposal).
2. **Draft the boundary statement** (if the proposal is adjacent to a sibling proposal). For each claim of the form "this proposal covers X; sibling covers Y":
   - **Evidence requirement**: cite path:line in the sibling proposal that owns Y.
   - If you can't cite path:line, the boundary claim is vague — refine it until you can, or remove it.
3. **Identify supersessions early.** If Phase 2 surfaced any sibling-proposal sections that this proposal will obsolete, list them now. They become Phase 7 patch list entries.
4. **Write a one-paragraph plain-language synthesis.** Used to frame the proposal's Background section in Phase 5.

**Output**: synthesis note (working) with: recommendation table, boundary statement (with path:line citations), supersession candidates list, plain-language synthesis paragraph.

**Quality bar**: every "X owns Y" boundary claim has a path:line citation. If any claim is vague, revise before Phase 5.

---

### Phase 5: Slug Allocation & Draft Proposal (60–180m)

**Purpose**: produce the proposal document itself, in the canonical template, with naming conventions enforced.

**Steps:**

1. **Allocate the slug.** Following the format `prop-<short>-<MMDD>`:
   - Open `<project>/docs/proposals/SLUGS.md` (create if absent — see Slug Allocation Sub-Procedure below).
   - Choose `<short>`. Verify uniqueness via `grep -E '^- prop-<short>-' SLUGS.md`. Iterate if collision.
   - Append the new entry: `- prop-<short>-<MMDD> — <one-line description> — allocated <YYYY-MM-DD>`.
   - This entry stays in `SLUGS.md` permanently. Slugs are never recycled.
2. **Copy the proposal template** from this SOP package (`proposal-template.md`) to `docs/proposals/<descriptive-name>-<MM-DD-YYYY>.md`. Substitute the slug, date, and basic identity in the header.
3. **Fill the template.** Populate Background, Goals/Non-goals, Architecture (or equivalent design section), Phases, Implementation Summary, Risks, Success Criteria, Open Questions, Tracking Notes.
4. **Enforce phase-header naming.** Every phase header uses the slug prefix:
   ```markdown
   ## <slug>/P1: Foundation
   ## <slug>/P2: Spec-kit Frontmatter Contracts
   ```
   Cross-proposal references use the same convention: `<other-slug>/<their-section>`. **Never** use bare `Phase N` to reference any proposal — own or sibling.
5. **Use Phase 4's synthesis** as the proposal's Background and Architecture. The boundary statement (with path:line citations) goes into a `## Overlap with sibling proposals` section.
6. **Mark supersession candidates** inside the proposal — typically as an explicit subsection like `## Supersedes` listing each affected sibling-proposal section. These will be turned into patch entries in Phase 7.

**Output**: a complete proposal at `docs/proposals/<descriptive-name>-<MM-DD-YYYY>.md` with `Status: Draft` in its header.

**Quality bar**:
- Every phase header is slug-prefixed
- Every cross-proposal reference is slug-qualified
- Every boundary claim cites path:line
- Every supersession candidate is listed explicitly

---

### Phase 6: Overlap Audit (20–45m, MANDATORY GATE)

**Purpose**: independent verification that the proposal is internally consistent, externally bounded, and not overtaken by recent work the author may have missed.

**Steps:**

1. **Dispatch the overlap-auditor subagent** using the prompt template at `agents/overlap-auditor.md`. Pass in:
   - Path to the new proposal
   - Path to the prior-art summary (Phase 2 output)
   - Paths to the top 5 most-likely sibling proposals (from Phase 2)
   - Verdict format requirements (per the template)
2. **Receive verdict.**
   - `pass` — proceed to Phase 7 (revisions may still be cosmetic but not blocking).
   - `pass-with-concerns` — record concerns; address what's feasible; surface the rest as Open Questions in the proposal.
   - `needs-revision` — block. Apply revisions. Re-dispatch.
3. **Save the audit report.** Either inline in the proposal as a `## Audit (YYYY-MM-DD)` revision-notes block, or as a basic-memory note linked from the proposal's Tracking Notes.

**The audit prompt is versioned.** Improvements to the audit prompt are recorded in this SOP's CHANGELOG. The currently-canonical audit prompt is the one at `agents/overlap-auditor.md` at the SOP version recorded in the proposal's frontmatter.

**The audit must run.** The 2026-05-04 case study showed that without it, the user becomes the de-facto audit gate — which is unreliable, doesn't scale, and depends on the user remembering to ask. The SOP encodes the gate so it happens automatically.

**Output**: audit report (verdict + findings + recommended actions).

**Exit criteria:**
- Audit verdict is `pass` or `pass-with-concerns` with concerns explicitly documented
- All `needs-revision` findings have been addressed and re-audited

---

### Phase 7: Revision & Supersession Patch List (30–90m)

**Purpose**: apply audit findings to the proposal **and** to every affected upstream doc.

**Steps:**

1. **Apply audit findings to the proposal.** Edit the proposal in place. If the audit found multiple substantive issues (>3), add a revision-notes block at the top of the proposal listing the corrections, mirroring the pattern used by `ci-cd-pipeline-improvements-04-13-2026.md` and the original `agentic-guardrail-stack-05-04-2026.md`.
2. **Build the supersession patch list.** Create `docs/proposals/<slug>/supersession-patches.md` (or a basic-memory note for smaller proposals). One entry per affected upstream doc:
   ```markdown
   ## Patch: ci-cd-pipeline-improvements-04-13-2026.md §4.3

   **Affected file**: `docs/proposals/ci-cd-pipeline-improvements-04-13-2026.md`
   **Section**: §4.3 Pre-commit Hooks (line 424)
   **Action**: add supersession marker
   **Exact text to add at top of section**:

   > **Status (2026-05-04)**: superseded by `prop-guardrails-0504/P1.1`
   > (`docs/proposals/agentic-guardrail-stack-05-04-2026.md` §1.1).
   > The `.pre-commit-config.yaml` proposed here is now owned by that proposal.
   > This section is retained for historical context only.

   **Land via**: same MR as new proposal | tracked OQ | other (specify)
   ```
3. **Decide land path** for each patch:
   - **Same MR as new proposal** — preferred when the affected sibling is in `main` and not actively being revised.
   - **Tracked OQ** — when the sibling is in flight on a branch; opening a tracked Open Question in the downstream SOP's machinery (or the project's issue tracker) prevents loss without conflicting with active work.
   - **Pending-action-note** (added v1.2) — when the affected sibling is being revised in another active session, file a basic-memory note at `projects/<project>/notes/pending-<f-id>-<short>` with copy-paste-ready edits the other session can apply verbatim. The other session adds a `## Resolution` section pointing to the MR + commit. Used successfully end-to-end for F8 closure 2026-05-04 → 2026-05-05 across two concurrent sessions. Prefer this over Tracked OQ when (a) the other session is reachable and (b) the edit is small (a few lines), otherwise OQ.
   - **Defer with rationale** — only when the affected section will be rewritten anyway in active work; record the rationale in the patch entry.
4. **Inline section-level supersession chain.** When a single section of *this* proposal is itself superseded mid-execution by an upstream event (tool archived, constraint surfacing late, vendor change), follow the canonical pattern at `clusterbase-holos/docs/AGENTS.md` §"Supersession of in-flight proposal sections" — create an ADR, add a superseded callout, mark prose in place with **SUPERSEDED** notes, add a new subsection (`§5.1.1`, `§5.1.2`, ...), update the effort estimate with a "revised in §X.Y.Z" pointer, and update the proposal's top-level Revision Notes. The CI/CD case (`prop-cicd-0413`) demonstrated this pattern with the kaniko → BuildKit (ADR-007) → Buildah (ADR-009) chain over 4 days.
5. **Re-audit if substantive changes.** If Phase 7 made substantive changes (new sections, reorganization, scope shifts), re-run Phase 6.

**Output**: revised proposal + supersession patch list with land paths.

**Exit criteria:**
- All audit findings resolved or explicitly accepted
- Every supersession candidate has a patch entry with a chosen land path
- If patches land in the same MR, they are committed; if tracked OQs, they are filed

---

### Phase 8: Stability Declaration & Handoff (15–30m)

**Purpose**: declare the proposal stable and transfer it to the downstream `hierarchical-initiative-planning` SOP — or to direct execution if the proposal is small enough to skip planning.

**Steps:**

1. **Run the handoff checklist.** The proposal must satisfy every item:

   | # | Item | Source |
   |---|---|---|
   | 1 | Proposal exists at a stable path under `docs/proposals/` | Phase 5 |
   | 2 | Status header reads `Stable` (not `Draft`) | Phase 8 (this step) |
   | 3 | Every phase header is slug-prefixed | Phase 5 quality bar |
   | 4 | Every cross-proposal reference is slug-qualified | Phase 5 quality bar |
   | 5 | Every boundary claim cites path:line | Phase 4 quality bar |
   | 6 | Audit report is filed and verdict is `pass` or `pass-with-concerns` | Phase 6 |
   | 7 | Supersession patches are applied or tracked | Phase 7 |
   | 8 | Phases inside the proposal are sized in milestone-derivable units | Phase 5 |
   | 9 | Risks and Open Questions sections are populated | Phase 5 |
   | 10 | SLUGS.md entry is committed | Phase 5 |
   | 11 | **Planning-tree path is specified** in the handoff record (`planning/<slug-or-initiative-name>/`) | Phase 8 (this step) |
   | 12 | **For large proposals (>3d effort): no `prop-<slug>/<phase-slug>` branches have been pushed to remote before this checklist completes** — the planning tree must exist first | Phase 8 (this step) |

2. **Update the proposal header**: change `Status: Draft` to `Status: Stable` and add a `Stabilized: <YYYY-MM-DD>` line. This is the formal handoff signal.

3. **Decide downstream path**:
   - **Large proposal (>3d effort or >1 milestone of work)** — hand off to `hierarchical-initiative-planning` SOP. Its Phase 1 input contract is satisfied by the handoff checklist above. **Shipping-threshold gate**: if any `prop-<slug>/<phase-slug>` branch has already been pushed to remote, you have shipped phases without a planning tree — pause this SOP, hand off to the planning SOP retroactively, and only resume work after the planning tree is initialized. Originated from the CI/CD case (CC-F5): ~30% of effort shipped before the planning tree existed, requiring a `prop-cicd-0413/planning-tree-retroactive` branch to backfill.
   - **Small proposal (≤1 milestone)** — execute directly. Use spec-kit if per-feature, or follow the proposal's phases as written.
   - **No-op** — Phase 6/7 may have shown the proposal is no longer warranted (e.g., audit revealed it duplicates already-shipped work). Mark `Status: Withdrawn` and record why. The proposal stays in `docs/proposals/` for audit trail; SLUGS.md keeps the entry.

4. **Specify the planning-tree path** (if handing off to planning SOP). Standard location: `<project-root>/planning/<slug>-<descriptive-name>/` (mirroring `planning/cicd-pipeline-improvements-04-13-2026/` and `planning/phase-6-ml-platform-production-readiness/`). Record this path in the handoff record so the downstream SOP's Phase 1 doesn't re-litigate it. Originated from the Phase 6 case (P6-F3): the planning tree was originally at flat `planning/M1-...` and had to be refactored to nested `planning/phase-6-ml-platform-production-readiness/M1-...` mid-flight.

5. **Record the handoff** in basic-memory under `projects/<project>/proposals/<slug>` (or equivalent project-local location) so future sessions can pick up the thread.

**Output**: stable proposal handed off to its downstream consumer (planning SOP, direct execution, or formal withdrawal).

**Exit criteria:**
- Handoff checklist passes 100%
- Status is `Stable` or `Withdrawn`
- Downstream consumer is identified and notified (record in tracking notes)

---

### Phase 9: Case Study Capture (conditional, 5–45m)

**Purpose**: turn this SOP execution into a case study artifact (in `case-studies/`) if the execution surfaced something worth recording. Most executions skip; the decision gate filters routine runs out.

This phase invokes the shared **`case-study-capture`** sub-procedure at `basic-memory://meta/procedures/case-study-capture/standard-procedure`. See that sub-procedure for the 4-step process.

**Decision gate triggers** for this SOP specifically (any one is sufficient):

1. Audit verdict (Phase 6) reached `needs-revision`
2. Supersession patches (Phase 7) modified a sibling SOP or a sibling proposal
3. Phase 5/Phase 8 revealed the proposal needed scope changes mid-flight
4. This was the first execution against a new SOP version
5. Novel failure mode identified (using `{{CASE_PREFIX}}-F<N>` IDs)
6. Cross-project blast radius was real (Phase 1 / Phase 6.5)
7. User explicit request

**Steps:**

1. **Run the decision gate.** Either trigger fires → proceed. Else → log skip in the proposal's tracking notes and end Phase 9.
2. **Generate the digest** per `case-study-capture` step 2 (Layer 2 CLI when available; fallback otherwise).
3. **Dispatch the synthesizer** using `case-study-capture/agents/case-study-synthesizer.md`. Save target: `meta/procedures/research-and-proposal-authoring/case-studies/<slug>-<YYYY-MM-DD>.md`. Use case prefix that doesn't collide with existing cases (current taxonomy: `F<N>` seed, `CC-F<N>` ci/cd, `P6-F<N>` phase-6-ml).
4. **Cross-link**: if the case surfaces refinements that may inform a future v1.x of this SOP, add a `relates_to` from this SOP's CHANGELOG to the new case study.

**Output**: case study saved (or skip logged).

**Exit criteria:**

- Decision-gate verdict recorded in the proposal's tracking notes
- If captured: case study filed in this SOP's `case-studies/` folder

---

## Slug Allocation Sub-Procedure

The slug is the proposal's permanent identity across all artifacts. This sub-procedure defines how slugs are allocated, registered, and recycled (they aren't).

### Format

```
prop-<short>-<MMDD>
```

- `prop-` — prefix, fixed
- `<short>` — 1–3 kebab-case words, lowercase, alphanumeric. Examples: `cicd`, `guardrails`, `eso`, `phase-6-ml`.
- `<MMDD>` — month and day allocated. The year is implied by the SLUGS.md entry's allocation date.

### SLUGS.md format

Each project keeps a `docs/proposals/SLUGS.md` file:

```markdown
# Proposal Slug Registry — <project name>

This file is the single source of truth for proposal slugs in this project.
Slugs are permanent identifiers — never recycle.
Format: `prop-<short>-<MMDD>` (see SOP at
`basic-memory://meta/procedures/research-and-proposal-authoring/standard-procedure`).

## Active

- prop-cicd-0413 — CI/CD pipeline improvements — allocated 2026-04-13 — Status: In Progress
- prop-guardrails-0504 — Agentic guardrail stack — allocated 2026-05-04 — Status: Draft

## Withdrawn / Superseded

- (none yet)
```

### Allocation steps

1. Choose `<short>` based on the proposal's central topic.
2. Compute `<MMDD>` from today's date.
3. `grep -E '^- prop-<short>-' docs/proposals/SLUGS.md` — must return zero results. If there's a collision, refine `<short>`.
4. Append the entry to the `## Active` section. Commit `SLUGS.md` in the same commit as the proposal scaffold.

### Why per-project, not workspace-wide

A workspace-wide registry was considered. Rejected because:
- The cost of a cross-project collision is low (slugs are identifiers, not URLs)
- The cost of maintaining a workspace registry is high (every proposal in any project must update it)
- Per-project registries align with the existing GitLab group structure
- Cross-project references can use `<project>:<slug>` if needed (rare)

If cross-project collisions become a real problem, the registry can be promoted to `_hub/_config/proposal-slugs.md` later. Until then, project-local is sufficient.

---

## Retroactive-Application Sub-Procedure (added v1.2)

When a proposal authored against an older SOP version (or no SOP at all) is dogfooded against a newer version, the run **skips phases that produce inputs the proposal already has**. This is a feature, not a defect — the dogfood pass is about applying *new* mandates to *existing* content, not re-running the full lifecycle.

### When this sub-procedure applies

- A proposal exists at `Status: Draft` or `Status: In Progress` and was authored before the current SOP version.
- A new SOP version ships mandates that the proposal has not yet been measured against.
- The user explicitly requests a dogfood pass.

### Phase applicability for retroactive passes

| Phase | Retroactive applicability |
|---|---|
| P1 (Scope intake) | **Skip** — the scope is fixed by the existing proposal. If the dogfood reveals a scope problem, exit the dogfood and return to a normal authoring cycle. |
| P2 (Prior-art search) | **Run, scoped to the new version's additions** — e.g., v1.1 added the binding-standards scan; a retroactive v1.1 pass should run that scan even though v1.0's recent-merges scan already happened. |
| P3 (Research dispatch) | **Skip** — research was done in the original authoring. If the proposal needs more research, that's a normal-authoring concern, not a dogfood concern. |
| P4 (Synthesis & boundary statement) | **Run, scoped** — verify that v1.1+ evidence requirements (path:line citations, slug-qualified cross-proposal refs) are met. Update boundary cells where needed. |
| P5 (Slug allocation & draft proposal) | **Run as revision** — apply slug-prefixing to phase headers; add v1.1+ template sections (`Cross-cutting integration points`); add SOP-version field. Don't re-allocate slug. |
| P6 (Overlap audit) | **Run** — the audit is what produces the dogfood findings. Use the current audit prompt version (with all categories, including any added in the new SOP version). |
| P7 (Revision & supersession patch list) | **Run** — apply audit findings. |
| P8 (Stability declaration & handoff) | **Run** — the handoff checklist may have new items the original proposal didn't satisfy. SLUGS.md missing? Create. Status still Draft? Decide whether the dogfood justifies flipping to Stable. |
| P9 (Case study capture) | **Run with decision-gate trigger 4** ("first-use of new SOP version"). The dogfood case is exactly what this trigger was added to capture. |

### Cost expectation

Retroactive-application is roughly **3× the cost of initial-application** of the same SOP version. A v1.1 pass that would have taken ~30 minutes during initial drafting takes ~90 minutes retroactively. Drivers: mechanical rewrites that compound (slug-prefixing all headers + all body references + all table cells), section additions (cross-cutting integration), and structural artifacts (SLUGS.md, handoff checklist, case study).

This cost is acceptable for one-off dogfood passes; it scales poorly across many pre-version proposals. If you find yourself with >3 pre-version proposals to dogfood, consider authoring a small CLI helper (e.g., `aigent-testing transcripts retro-slugify --proposal=<path> --slug=<slug>`) for the mechanical parts.

### Source

This sub-procedure was added to v1.2 after the dogfood pass on `prop-guardrails-0504` (2026-05-05). The pass quantified the cost and demonstrated the skip-pattern. See `case-studies/guardrails-stack-dogfood-2026-05-05.md` (failure modes GD-F1, GD-F3).

---

## Audit Prompt Sub-Procedure

The Phase 6 overlap audit uses a versioned, structured prompt template at `agents/overlap-auditor.md`. The template specifies six fixed check categories (see Core Concepts above). Improvements to the audit prompt roll forward in the SOP CHANGELOG. Proposals record the SOP version they were authored against in their frontmatter; auditors use the audit prompt at that version.

### When to evolve the audit prompt

When a real audit misses a class of failure that future audits should catch. The 2026-05-04 case study seeded the v1.0 prompt. Future case studies in `case-studies/` are the source of evolution evidence.

### Audit prompt principles

- **Templated, not free-form.** Free-form audit briefs miss the failure mode they weren't told to look for.
- **Five fixed check categories.** More than five becomes unwieldy; fewer misses real classes of failure observed in case studies.
- **Verdict format is required.** `pass | pass-with-concerns | needs-revision`. No other verbiage in the verdict line.
- **Findings are numbered.** Each finding gets `F1`, `F2`, ... so revisions can target them precisely.
- **Path:line citations are required for every claim.** No vague references.

---

## Supersession Sub-Procedure

When a new proposal supersedes part of a sibling proposal, the supersession is propagated explicitly. Silent supersession (where only the new doc reflects the new ownership) creates drift and is the failure mode `F8` in the 2026-05-04 case study.

### When supersession applies

- A new proposal's section will replace ownership of a tool, file, or convention currently owned by a sibling proposal.
- A new proposal's existence makes a sibling proposal section obsolete (e.g., because it shipped or was reorganized).
- A new ADR overrides a decision in a sibling proposal.

### Supersession patch entry format

See Phase 7 step 2 for the patch entry template.

### Land paths

Four options, in order of preference:

1. **Same MR.** The new proposal's MR also contains the supersession edits to affected upstream docs. Cleanest; reviewer sees the full picture.
2. **Pending-action-note** (added v1.2). When the affected sibling is being actively revised in a concurrent session, file a basic-memory note at `projects/<project>/notes/pending-<f-id>-<short>` with copy-paste-ready edits. The other session applies them and adds a `## Resolution` section linking to the MR + commit. Used successfully end-to-end on 2026-05-04/05 for F8 closure across two sessions; pattern validated by the dogfood case study `guardrails-stack-dogfood-2026-05-05`. Prefer this over Tracked OQ when the other session is reachable and the edit is small.
3. **Tracked OQ.** When the affected sibling is on an in-flight branch with no concurrent session attached (or the edit is large enough to need its own discussion), file the supersession as an Open Question (using the downstream `hierarchical-initiative-planning` SOP's OQ machinery, or the project's issue tracker). Prevents silent loss.
4. **Defer with rationale.** Only when the affected section will be rewritten in active work and the supersession would be churn. Record explicit rationale in the patch entry.

### Exception: supersession of in-progress proposals

If the affected sibling proposal is itself going through major changes in another session, do not push edits onto the sibling proposal's branch from the new proposal's session. The two preferred land paths in this case are **pending-action-note** (v1.2; preferred when the other session is reachable) and **tracked OQ** (preferred when not). Either way, the sibling's owner reconciles when their session reaches a stable point.

This was the explicit guidance from the 2026-05-04 session for the F8 (CI/CD §4.3 supersession marker) case; the pending-action-note pattern was used and the closure round-trip was clean.

### Inline section-level supersession (own proposal)

A separate concern from sibling-supersession: when a section of *this* proposal is itself superseded mid-execution by an upstream event (a tool gets archived, a CVE surfaces, a vendor pricing changes, a cluster constraint surfaces late), the rest of the proposal is still sound. Don't tear down the proposal — pivot the affected section in place.

The canonical pattern lives at `clusterbase-holos/docs/AGENTS.md` §"Supersession of in-flight proposal sections" (lines 188-205 as of 2026-05-05). Pattern in order: (1) create an ADR; (2) add a one-line superseded blockquote at top of the affected section; (3) mark superseded prose in place with **SUPERSEDED** notes (don't delete); (4) add a new subsection (`§5.1.1`, `§5.1.2`, ...) below the affected one; (5) update the effort estimate with a "revised in §X.Y.Z" pointer; (6) update the proposal's top-level Revision Notes.

The CI/CD case (`prop-cicd-0413`) demonstrated this with the kaniko → BuildKit (ADR-007) → Buildah (ADR-009) chain over 4 days — `§5.1` → `§5.1.1` → `§5.1.2`, three ADRs, one proposal still coherent. Worth referencing as the canonical worked example.

---

## Handoff Contract

The Phase 8 handoff checklist is the seam between this SOP and `hierarchical-initiative-planning`. Every item in the checklist maps to an input expectation in that SOP's Phase 1.

| This SOP's checklist item | hierarchical-initiative-planning Phase 1 expectation |
|---|---|
| Proposal exists at stable path | Step 2: "identify the proposal location" |
| Status reads `Stable`, not `Draft` | Step 1: "if it's still evolving, stop" |
| Phase headers slug-prefixed | (new — prevents the namespace collision F1) |
| Cross-proposal refs slug-qualified | (new — prevents F1) |
| Boundary claims cite path:line | (new — prevents F4, F6) |
| Audit verdict `pass`/`pass-with-concerns` | (new — prevents F2–F5, F7) |
| Supersession patches applied/tracked | (new — prevents F8) |
| Phases sized in milestone-derivable units | Phase 3: "identify natural milestone boundaries" |
| Risks and OQs populated | Phase 4 / OQ machinery in downstream SOP |
| SLUGS.md entry committed | (new — prevents future collisions) |

The new items (the ones marked `(new — ...)`) are gates this SOP adds that the downstream SOP previously had to discover the hard way.

---

## Success Criteria

| Metric | Target |
|---|---|
| Every proposal's slug is unique within its project | 100% |
| Every proposal's phase headers are slug-prefixed | 100% |
| Every proposal has a recorded audit verdict | 100% |
| Every audit verdict that was not `pass` resulted in revisions before Phase 8 | 100% |
| Every supersession candidate has a patch entry with a land path | 100% |
| Every proposal that handed off to planning passed the handoff checklist | 100% |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Phase 1 keeps surfacing new scope variants | Underlying intent unstable | Stop. Stabilize with the user before continuing. |
| Phase 2 finds the work is already done | Proposal not warranted | Exit SOP. Record finding for the requester. |
| Phase 3 agents stall or fail | Too many sources to mine in one brief | Split slices smaller; pre-mine evidence in main thread; provide explicit known paths |
| Phase 4 boundary claim can't get a path:line citation | Boundary is vague | Refine boundary or remove claim |
| Phase 6 audit verdict is always `needs-revision` | Author and auditor are using different scope | Re-read Phase 1 scope statement; align |
| Phase 7 supersession patches conflict with in-flight sibling work | Sibling is being revised in parallel | Use tracked OQ land path; do not push edits from this SOP's session |
| Phase 8 handoff checklist fails repeatedly | Earlier phase exit criteria were skipped | Go back to the failing phase, complete its exit criteria |

---

## Related Procedures

- **`hierarchical-initiative-planning`** (downstream sibling) — consumes the proposal this SOP produces. Phase 1 input contract = this SOP's handoff checklist.
- **Spec-kit workflow** (`/speckit.specify`, `/speckit.plan`, `/speckit.tasks`) — per-feature; nested inside execution of an iteration.
- **Creating Standard Operating Procedures** — used to author this SOP.
- **Development Session Resumption** — load proposal context when a session resumes mid-flight.

---

## Version History

The full machine-readable changelog lives at `basic-memory://meta/procedures/research-and-proposal-authoring/changelog`. This section is the human-readable summary.

- **v1.2** (2026-05-05): Four refinements driven by the dogfood case study. Phase 7 land-paths gained a fourth option (pending-action-note pattern) for cross-session supersession handoff. New Phase 7 step 4 covers inline section-level supersession chains within one proposal (CI/CD `§5.1 → §5.1.1 → §5.1.2` class). New Retroactive-Application Sub-Procedure documents how dogfood passes against pre-existing proposals work (skip P1, P3; scope P2, P4; quantified cost ~3× of initial-application). proposal-template `SOP version` field gained an inline comment. Seed evidence: `case-studies/guardrails-stack-dogfood-2026-05-05.md`.
- **v1.1** (2026-05-05): Five evidence-driven changes from cross-case analysis of the 2026-05-04 seed + retroactive case studies for `prop-cicd-0413` and `phase-6-ml`. P1 step 5: deployment-dependencies enumeration (CC-F4). P2 step 6: binding-standards scan including `docs/<category>/AGENTS.md` (P6-F1). Audit category 6: structural consistency, catches duplicate sections / slug-naming violations (CC-F2). P5 template: `## Cross-cutting integration points` section (P6-F6). P8 handoff checklist items 11+12: planning-tree path + shipping-threshold gate for large proposals (P6-F3, CC-F5). Audit prompt versioned 1.0 → 1.1.
- **v1.0** (2026-05-04): Initial SOP. Authored after the agentic-guardrail-stack proposal authoring session surfaced 9 distinct failure modes, of which 4 substantive ones (F2–F5) were caught only because the user explicitly requested an overlap audit. The SOP encodes that audit as a mandatory gate, adds the slug naming convention to prevent phase-N namespace collisions (F1), introduces the supersession patch list to prevent silent supersession (F8), and defines the handoff contract to the downstream `hierarchical-initiative-planning` SOP. Seed case study: `case-studies/guardrail-stack-2026-05-04.md`.
