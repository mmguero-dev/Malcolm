# Phase 2 — Research

## Metadata

```yaml
type: sop
sop: new-idea-investigation
version: 0.1
status: draft
last_updated: 2026-05-08
maintainer: fork maintainers
```

**Goal**: Build a body of evidence broad enough that Phase 3's proposal can be argued from facts, not vibes. Over-collect; synthesize later.

**Inputs**: Phase 1 gate block (problem, success criteria, out-of-scope, constraints, slug).

**Outputs**:
- `docs/ai-integration/proposals/prop-<slug>/research/` directory
- One `NN-<topic>.md` note per research thread (numbered in dispatch order)
- `index.md` synthesizing the threads into a single summary the human can skim
- *(Optional)* `docs/ai-integration/proposals/prop-<slug>/spikes/<spike-name>/` for non-trivial throwaway exploration code

## Research threads — pick from this menu

Not every investigation needs every thread. The agent picks the threads that are load-bearing for the goal, then dispatches them as **parallel subagents** in a single message.

| Thread | When to run it | Agent type | What it produces |
|---|---|---|---|
| **A. Codebase audit** | Always, if the change touches existing code | `general-purpose` or `Explore` | What exists today, what would change, what depends on it. File:line citations. |
| **B. Prior planning docs** | Always | `general-purpose` (foreground) | Cross-reference to `AI_BRANCH_OVERVIEW.md`, `malcolm-ai-integration.md`, prior `onboarding-*.md`, prior proposals. What's already been said about this? |
| **C. External / library research** | When evaluating a new dep, framework, or pattern | `search-specialist` or `general-purpose` w/ web tools | Current state of the library (version, license, maintainers, recent CVEs), comparison to alternatives, real-world usage examples |
| **D. Trade-off analysis** | When ≥ 2 viable approaches exist | `general-purpose` | Side-by-side comparison: complexity, risk, reversibility, blast radius |
| **E. Upstream / fork-divergence check** | When the change might create merge conflicts with upstream Malcolm | `general-purpose` | What does upstream do here? How divergent are we already? Will this make merging harder? |
| **F. Security & licensing review** | When pulling in new code or changing trust boundaries | `security-auditor` or `general-purpose` | Supply-chain risk, license compatibility (Malcolm is BSD-3), CVE history, attack surface delta |
| **G. Operational impact** | When the change affects deployed containers, configs, or env vars | `general-purpose` | What changes for operators? Migration path? Backwards compatibility? Air-gapped impact? |
| **H. Test-coverage map** | Always, if there's existing code to change | `general-purpose` | What tests exist, what they cover, what new tests will be needed |

## Dispatch rules

- **Parallelize ruthlessly.** All independent threads in a single message with multiple `Agent` tool calls.
- **Brief each agent like a colleague who just walked in.** State the goal of the *investigation* (the Phase 1 gate block), the goal of *this thread* (one sentence), the specific files/URLs/topics to cover, and the output spec (a research note in `proposals/prop-<slug>/research/NN-<topic>.md` following the template).
- **Give each agent a target word count.** ~600–1200 words per note. Cap with "Report under 1500 words." Otherwise they ramble.
- **Demand citations.** Every claim about code → `file:line`. Every claim about external state → URL. Every claim about prior decisions → the doc that says so.
- **One note per thread.** Don't let agents write multiple files unless the thread genuinely splits into independent sub-questions.
- **Tell each agent to fill in the metadata block** at the top of its note (`sop`, `sop_version`, `phase: 2`, `slug`, `created`, `updated`, `model`, `author`). The agent's `model` is whatever model the dispatched subagent runs on.

## File naming

```
proposals/prop-<slug>/research/
├── index.md               # written last, synthesizes everything
├── 01-codebase-audit.md
├── 02-prior-planning-docs.md
├── 03-langchain-state-of-art.md     # external research
├── 04-langgraph-vs-handrolled.md    # trade-off
├── 05-license-and-supply-chain.md
└── 06-operational-impact.md
```

Numbers reflect dispatch order, not importance. Topics are short kebab-case.

## Template

Every research note must follow [`templates/research-note.md`](templates/research-note.md). Highlights:

- **Metadata block** at the top (required — see SOP catalog metadata schema)
- **Question**: one sentence the note answers
- **Method**: how the agent got the evidence (which files, which URLs, which queries)
- **Findings**: bulleted facts with citations
- **Implications for the proposal**: what this evidence supports or rules out
- **Open questions**: things the agent couldn't answer and recommends as follow-up

Notes that don't follow this shape go back for revision before the index is written.

## Spikes — optional throwaway exploration code

Sometimes the cheapest way to answer a research question is to run a few lines of code. Two tiers:

### Tier 1 — trivial spikes (≤ ~100 lines, single file, no new deps)

Inline the code in the relevant research note as a fenced code block. If actually executed, add a "**Verified**: `<sha>` `YYYY-MM-DD`" line below the snippet. No extra files, no `spikes/` directory.

### Tier 2 — non-trivial spikes (multi-file, new deps, runnable demo)

Create a `proposals/prop-<slug>/spikes/<spike-name>/` directory:

```
spikes/<spike-name>/
├── README.md           # what was tested, how, what the result was
├── requirements.txt    # if needed; spike-local deps only
└── ...                 # spike-local files
```

The spike's `README.md` follows the same metadata schema as a research note (with `phase: 2` and `author` recording who ran the spike). The README must explicitly say "this is a snapshot — not maintained code."

### Spike rules (non-negotiable)

1. **Spikes are immutable evidence.** Don't update them after the proposal is approved. If you're tempted to update a spike, you actually want to write a *new* spike or move the work into the implementation.
2. **Main code never imports from `proposals/`.** CI ignores the directory. If a spike grows into something the project depends on, it gets *moved* into `api/project/ai/...` as part of Phase 4 implementation, with a task documenting the move.
3. **Don't pre-build `spikes/` until you actually spike.** Empty directories are noise.
4. **Long-lived parallel implementations are not spikes.** If you need a "show me the new agent loop running for months before we commit," that belongs on a feature branch with its own CI lane, not in `proposals/`.

## Synthesis — `index.md`

After all threads complete, the orchestrating agent (you, not a subagent) writes `proposals/prop-<slug>/research/index.md`:

1. **Metadata block** at the top (mandatory).
2. **Investigation header**: slug, goal restatement, success criteria from Phase 1.
3. **Thread summary table**: thread → one-line takeaway → link to the note.
4. **Cross-cutting findings**: what came up in multiple notes? Conflicts between notes?
5. **Approach candidates**: 2–4 concrete approaches that the research surfaced. Bullet form. Don't pick yet — that's Phase 3.
6. **Spike summary** (if any spikes were run): what was tested, what the result was, link to spike dir or research note.
7. **Open questions for Phase 3**: things the proposal will need to decide.
8. **Recommended further research**: if any thread punted on something material.

Aim for ≤ 1000 words in `index.md`. Detail belongs in the threads.

## Phase 2 gate

Present the human with:

```
Investigation: <slug>
Threads run: A, B, C, D, ...
Spikes run: <names or "none">
Approach candidates surfaced:
  1. <one-line description>
  2. <one-line description>
  3. ...
Open questions: <bullet list>

Index at: docs/ai-integration/proposals/prop-<slug>/research/index.md
```

Ask one of:
- "Proceed to Phase 3 (proposal)?"
- "Run additional research thread X?"
- "Run a spike to test Y?"
- "Pause — I want to read the index first."

If the human asks for additional research, dispatch and append (notes get the next sequential number; update `index.md`).

**Do not start Phase 3 until the human approves.**

## Anti-patterns

- **Single-agent serial research.** Phase 2's whole point is parallelism. If you find yourself doing one thread, then another, in the orchestrator, stop and dispatch.
- **Recommending an approach inside a research note.** Notes report; they do not advocate. Save advocacy for Phase 3.
- **Ungrounded claims.** "LangChain has good Ollama support" is useless without a citation. Either link the docs page or remove the claim.
- **Skipping the index.** No index, no gate. The human shouldn't have to read 8 notes to decide.
- **Recycling the planning docs.** `AI_BRANCH_OVERVIEW.md` and `malcolm-ai-integration.md` are *primary sources for this fork's prior thinking*, not "research". Cite them in thread B; don't quote them as evidence in thread C.
- **Spike sprawl.** If you write 1000 lines of spike code, you didn't spike — you started the implementation. Stop, get to a proposal, then implement properly.
- **Skipping artifact metadata.** Every research note and spike README needs the metadata block at the top. No exceptions.

## Agent invocation guide

```
1. Read this file + the Phase 1 gate block.
2. Pick the threads from the menu above that are load-bearing for the goal.
3. mkdir -p docs/ai-integration/proposals/prop-<slug>/research/
4. Dispatch all threads in a single message with multiple Agent tool calls. Each prompt:
   - Goal of investigation (Phase 1 block)
   - Goal of this specific thread
   - Source list (files, URLs, topics)
   - Output spec: write to docs/ai-integration/proposals/prop-<slug>/research/NN-<topic>.md following templates/research-note.md, including the required metadata block at top, ≤ 1500 words, citations required.
5. (If a spike is needed) decide tier: inline (Tier 1) or spike directory (Tier 2). For Tier 2, mkdir -p docs/ai-integration/proposals/prop-<slug>/spikes/<spike-name>/ and produce a spike README plus the spike's files.
6. When all threads complete, write index.md yourself (don't delegate synthesis). Include metadata block.
7. Present the gate block to the human.
```

## Hand-off contract to Phase 3

Phase 3 needs:

- [ ] All dispatched threads have notes in `proposals/prop-<slug>/research/`.
- [ ] Each note has the metadata block.
- [ ] Each note has citations.
- [ ] `index.md` exists, has metadata, and surfaces ≥ 2 approach candidates.
- [ ] Open questions are listed (Phase 3 will resolve them or punt them).
- [ ] Any spikes have READMEs and metadata.
- [ ] Human has approved the gate.

If any are missing, do not proceed.
