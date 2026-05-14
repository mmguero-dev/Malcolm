---
title: Case Study Template
type: document-template
permalink: meta/procedures/case-study-capture/case-study-template
version: 1.0
tags:
- template
- case-study
- case-study-capture
---

# Case Study Template (v1.0)

The canonical case-study format used by the `case-study-capture` sub-procedure. Saved case studies live under each parent SOP's `case-studies/<descriptive-slug>-<YYYY-MM-DD>.md`.

**Mandatory frontmatter fields**: `title`, `type: note`, `permalink`, `version: 1.0`, `tags`.

**Format conventions**:

- Failure-mode IDs are case-prefixed: `<PREFIX>-F<N>` (e.g., `CC-F1`, `P6-F2`, `GR-F1`). Prefix is chosen at capture time to avoid collision with sibling cases.
- Cite anchored permalinks for every prior incident or decision referenced (per the `hierarchical-initiative-planning` SOP v1.1 mandate).
- Word budget: 2000–2500 words for typical sessions; up to 3000 for large multi-session cases.

---

# Case Study — {{Descriptive Title}} ({{YYYY-MM-DD}})

**Purpose**: {{one paragraph — what this case adds to the SOP's evidence base; what's distinctive about it vs. prior cases}}

**Source**: {{primary artifact, e.g., the proposal at `docs/proposals/<name>-<date>.md`, or the planning tree at `planning/<initiative>/`}}

**Why this case is useful evidence**:

- {{distinctive feature 1 — e.g., "first long-lived proposal in the corpus"}}
- {{distinctive feature 2 — e.g., "first execution against SOP v1.1"}}
- {{distinctive feature 3 — e.g., "produced an SOP revision incident"}}

**Companion artifacts**:

- {{permalink to research note, transcript, related case studies}}
- {{...}}

---

## Session timeline (actual flow)

{{Numbered reconstruction. The deterministic digest provides this directly; the synthesizer should preserve the order and add context where the digest is terse.}}

1. {{step 1 — user prompt or major action}}
2. {{...}}

---

## Failure modes observed

{{Each failure mode in prose paragraph form, headed by ID. Include: where observed, root cause, what caught it (if anything), severity. Use the case-specific `<PREFIX>-F<N>` ID format.}}

**{{PREFIX}}-F1 — {{short title}}.** {{Where observed (path:line if applicable).}} Root cause: {{...}}. Caught by: {{user prompt | audit subagent | follow-on session | not caught}}.

**{{PREFIX}}-F2 — {{short title}}.** {{...}}

---

## Annotation against the parent SOP's phase shape

{{For each phase in the parent SOP, what happened in this session and whether the phase mechanism helped. If a phase didn't run (e.g., wasn't triggered), say so. The synthesizer reads the parent SOP's Standard Procedure to know which phases exist.}}

### {{Parent-SOP Phase 1 name}}

- **What happened**: {{description}}
- **Did the phase mechanism help?**: {{yes/no/partial — be specific}}
- **Refinement implied**: {{if any}}

### {{Parent-SOP Phase 2 name}}

{{...}}

{{...for each phase...}}

---

## Refinements the case study supports

{{Bulleted list of specific, implementable changes to the parent SOP. Each bullet cites the failure mode it addresses and the phase or artifact it modifies.}}

1. **{{Refinement 1}}** — addresses {{PREFIX}}-F<N>; modifies {{phase / artifact / template}}
2. **{{Refinement 2}}** — addresses {{...}}; modifies {{...}}

---

## Cross-cutting questions surfaced

{{Open questions this case raises that don't have an obvious answer yet. The synthesizer should NOT try to resolve them — flag them for future cross-case analysis.}}

- {{question 1}}
- {{question 2}}

---

## What this case adds beyond [prior cases]

{{≤5 bullets. The SOP-design payload. What does this case contribute that the named prior cases didn't? Be specific — name the prior cases.}}

1. {{distinctive contribution 1, vs. {{prior case A}}}}
2. {{distinctive contribution 2, vs. {{prior case B}}}}

---

## Observations

{{basic-memory observation format. Each captures a fact worth surfacing to future SOP-revision sessions. The trigger is what would make a future agent retrieve this observation.}}

- [observation] [trigger:{{trigger-phrase}}] {{fact or insight}} #{{tag}}
- [observation] [trigger:{{trigger-phrase}}] {{fact or insight}} #{{tag}}

---

## Relations

{{basic-memory relation format. Links to: prior case studies, the parent SOP, the source proposal/planning artifact, any sibling SOPs touched.}}

- analyzes [[{{Parent SOP Standard Procedure}}]]
- companion_to [[{{Source proposal or planning artifact}}]]
- evidence_for [[{{Future SOP revision (if applicable)}}]]
- relates_to [[{{Prior case studies}}]]
