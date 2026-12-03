---
title: Standard Procedure
type: note
permalink: meta/procedures/case-study-capture/standard-procedure
version: 1.0
tags:
- standard-procedure
- sop
- case-study
- post-analysis
- shared-sub-procedure
---

# Case Study Capture — Standard Procedure

## Overview

This is a **shared sub-procedure** invoked from the final phase of other SOPs (`research-and-proposal-authoring`, `hierarchical-initiative-planning`, and any future SOP that opts in). It turns a completed SOP execution into a case study artifact saved in that SOP's `case-studies/` folder, contributing evidence for future SOP revisions.

It is not a standalone SOP — it has no input scope of its own; it always runs in the context of a parent SOP's final phase.

**When to use this sub-procedure:**

- A parent SOP has just completed its execution loop (or a substantial milestone within it)
- The decision gate (below) trips — meaning the execution surfaced something worth recording
- You're the agent or operator that ran the parent SOP, and the session is still warm

**When NOT to use:**

- Routine SOP executions that produced no novel failures, no scope changes, and no first-uses (decision gate doesn't trip)
- Sessions that span multiple SOPs ambiguously — capture per-SOP, not per-session
- Standalone reflection or general retrospective — that's a different artifact

**Total time**: 15–45 minutes depending on session size. Most of that is the synthesis subagent's wall time; operator time is ~5 minutes.

---

## Why this sub-procedure exists

Across the AIGENTIC SOP corpus, case studies are the dominant evidence source for SOP revisions. The `hierarchical-initiative-planning` SOP's v1.0→v1.1 migration was driven by a single case-study incident; the `research-and-proposal-authoring` SOP's v1.0→v1.1 was driven by analysis of three case studies. **Without case studies, SOPs ossify.**

Pre-2026-05-05, case studies were authored ad-hoc — sometimes immediately after the session (`norns.md`), sometimes weeks later (`guardrail-stack-2026-05-04`), sometimes never. The ad-hoc pattern misses sessions that drift away from memory, and over-weights sessions where the operator happened to remember.

This sub-procedure encodes case-study capture as a deterministic step in every SOP's final phase, with a **decision gate** that filters routine executions out so we don't drown in noise.

---

## Core Concepts

### Three layers of infrastructure

The sub-procedure assumes (and is enabled by) three layers that run beneath it:

1. **Layer 1 — `claude-transcripts`** (Rust, systemd-active, runs every 3 hours): auto-imports Claude Code JSONL session files to structured markdown at `_hub/ai-brain/transcripts/<project>/<YYYY-MM>/session-<short>.md` with rich frontmatter (tokens, tools, subagents, files modified, git branch, working dir).

2. **Layer 2 — `aigent-testing transcripts case-study`** (Python CLI, when implemented per the open feature request): produces a deterministic markdown digest from a session given an SOP permalink. Until Layer 2 lands, fall back to the one-off pattern from `_hub/ai-brain/meta/procedures/hierarchical-initiative-planning/case-studies/analyze-sessions.py` or pre-mine evidence in the main thread.

3. **Layer 3 — this sub-procedure**: invokes Layer 2 (or its fallback) and dispatches a synthesis subagent against the digest, fills the interpretive sections, saves to `case-studies/`.

### Decision gate

Not every SOP execution warrants a case study. The decision gate is a small set of machine-checkable triggers — if **any** trips, capture is mandatory. If **none** trip, capture is optional (and usually skipped).

**Mandatory triggers** (any one of the following):

1. **Novel failure mode** — at least one new `F<N>`-style finding was identified during execution, beyond what existing case studies cover.
2. **Audit verdict reached `needs-revision`** at any point during the parent SOP's execution.
3. **Sibling SOP was modified** during the session (e.g., this SOP's execution caused a v1.x bump in another SOP).
4. **First-use of a new phase, agent prompt, or template version** — the SOP itself just shipped a change and this is the first execution against it.
5. **Phase superseded mid-execution** — content the parent SOP authored was retroactively obsoleted before the SOP completed.
6. **User explicit request** — the operator/user asked for one.
7. **Project-level milestone**: this SOP execution closed out a project-level phase (e.g., "Phase 6 ML Platform Production-Readiness" finished its M1).

**Optional triggers** (judgment, not required):

- Operator believes a design assumption was invalidated.
- Cross-SOP coordination produced an interesting pattern worth preserving.
- Subagent dispatch pattern was novel (e.g., evidence-pre-mined synthesis-only agents — pioneered in this session).

If only optional triggers apply and the operator is unsure, default to **skip**. Future-evidence cost is preferable to case-study spam.

### Output location

The case study lives in the **parent SOP's** `case-studies/` folder, not in this sub-procedure's package:

- `meta/procedures/<parent-sop>/case-studies/<descriptive-slug>-<YYYY-MM-DD>.md`

This sub-procedure has no `case-studies/` folder of its own — it doesn't accumulate evidence about itself; its evidence lives in the parent SOPs that invoke it.

### Format

Case studies follow a fixed schema (see `case-study-template.md` in this package). Mandatory sections in order:

1. Frontmatter (`title`, `type: note`, `permalink`, `version`, `tags`)
2. Header (Purpose, Source, Why this case is useful evidence, Companion artifacts)
3. **Session timeline** — numbered steps reconstructing the actual flow (Layer 2 generates a draft)
4. **Failure modes observed** — `F<N>` format with case-specific prefix (e.g., `CC-F<N>` for CI/CD case)
5. **Annotation against the parent SOP's phase shape** — for each phase, what happened and whether the phase mechanism helped
6. **Refinements the case study supports** — bulleted, focused on what's new vs. earlier cases
7. **Cross-cutting questions surfaced**
8. **What this case adds beyond [prior cases]** — the SOP-design payload, ≤5 bullets
9. **Observations** (`- [observation] [trigger:X] ... #tag`)
10. **Relations** (`- relates_to [[...]]`)

Sections 1–4 and 7 are largely deterministic (Layer 2 generates drafts). Sections 5, 6, 8, 9, 10 are interpretive (the synthesis subagent fills them).

---

## The 4-step Process

### Step 1: Decision gate (5m)

Run through the seven mandatory triggers above. For each, answer yes/no. If any is `yes`, proceed. If all are `no`, evaluate optional triggers; default to skip if unsure.

**Output**: a one-line verdict — either `capture: <triggered-rule>` or `skip: routine execution`. Record this in the parent SOP's session log or basic-memory note even when skipping (so future analyses can audit the decision).

**Exit criteria:**
- Verdict recorded
- If `capture`, proceed to step 2; if `skip`, sub-procedure ends here

---

### Step 2: Generate deterministic digest (5–15m)

If Layer 2 (`aigent-testing transcripts case-study`) is available:

```bash
aigent-testing transcripts case-study \
  --sop=<parent-sop-permalink> \
  --session=<session-id> \
  --output=<working-path>/digest.md
```

If Layer 2 is not yet available (pre-feature-request), fall back to one of:

- **Pre-mine in main thread** — operator extracts session timeline, tool counts, and correction patterns directly using `Read`, `Bash`, and basic-memory transcript queries. The seed case study and the CI/CD/Phase 6 cases were all built this way.
- **Adapt `analyze-sessions.py`** — copy `_hub/ai-brain/meta/procedures/hierarchical-initiative-planning/case-studies/analyze-sessions.py` to the parent SOP's `case-studies/` folder, edit `SESSION_IDS` and `SESSION_MILESTONES` for the current execution, run it. Produces JSON + CSV that feed the synthesis subagent.

The digest must include, at minimum:

- Session ID, project, duration, total tokens
- Tool-call counts (top 10)
- Subagent dispatches (count, types, durations, success/stall outcomes)
- User prompt count + correction-pattern count (`actually`, `wait`, `no`, `let me clarify`)
- Files modified (list)
- Phase markers if extractable (e.g., the operator labeled phases in their reports)

**Output**: a markdown digest at a working path. ≤2000 words; deterministic-only sections.

---

### Step 3: Dispatch synthesis subagent (10–20m wall time)

Use the prompt template at `agents/case-study-synthesizer.md`. Substitute:

- `{{DIGEST_PATH}}` — the Layer 2 output from step 2
- `{{PARENT_SOP_PERMALINK}}` — the SOP being case-studied
- `{{PARENT_SOP_CASE_STUDIES_DIR}}` — absolute path where the case study should be saved
- `{{PRIOR_CASE_STUDIES}}` — list of existing case studies in the same folder (so the synthesizer knows what's already covered)
- `{{CASE_PREFIX}}` — short prefix for failure-mode IDs (e.g., `CC-F`, `P6-F`, `GR-F`); chosen by the operator to avoid collision

The subagent reads the digest, fills in the interpretive sections, and saves to the case-studies folder. It returns a short summary (verdict + key new failure modes + top refinements) to the dispatcher.

**Quality bar**: the subagent should produce a case study that another reader can read cold. If the synthesis is too thin, re-dispatch with more context, NOT with the same prompt expecting different output.

---

### Step 4: Cross-link and (optionally) update CHANGELOG (5m)

1. **Add a `relates_to` from the parent SOP's CHANGELOG** to the new case study, if it surfaces material that informs a future SOP revision. Don't bump the SOP version on this turn — the case study is evidence, not a revision. The revision (if warranted) is decided later, with this and other case studies as input.

2. **If the case is a "first use of new SOP version" trigger**, mark the parent SOP's CHANGELOG entry with a `first-use-case-study:` link to the new artifact. This makes "did the new version actually work?" auditable.

3. **Notify hub maintainer** if the case surfaced a cross-cutting concern that affects multiple SOPs (e.g., a new failure-mode class that no SOP currently catches).

**Output**: cross-references committed alongside the case study.

---

## Subagent Prompt Sub-Procedure

The Layer 3 synthesis subagent uses the prompt template at `agents/case-study-synthesizer.md`. The template is versioned. Improvements to the prompt roll forward in this SOP's CHANGELOG.

The prompt enforces:

- **Pure synthesis.** No source mining beyond reading the digest, the parent SOP, and prior case studies in the same folder.
- **Schema match.** Sections 1–10 in the canonical order.
- **Failure-mode IDs prefixed.** Always with the case-specific prefix to avoid collision with sibling cases.
- **Word budget.** Default 2000–2500 words; large multi-session cases may need 3000.
- **Output to two locations.** Filesystem (canonical) + basic-memory note (indexable) — same content, single source of truth.

---

## Success Criteria

| Metric | Target |
|---|---|
| Every SOP execution that trips the decision gate produces a case study | 100% |
| Every case study follows the canonical schema | 100% |
| Every case study has a unique failure-mode prefix | 100% |
| Case studies are saved to the parent SOP's `case-studies/` folder | 100% |
| Decision-gate skips are logged (audit trail) | 100% |
| Average time from SOP completion to case study saved | <1 hour |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Subagent stalls during step 3 | Digest too large or includes raw JSONL | Re-extract with stricter bounds; pre-mine in main thread |
| Synthesis output is generic, hedged, or shallow | Digest too thin, or prior-case context missing | Re-run step 2 with more detail; supply prior case studies in the prompt |
| Case study duplicates existing findings | Prior cases not surfaced to synthesizer | Pass `{{PRIOR_CASE_STUDIES}}` explicitly |
| Decision gate trips on every execution | Triggers too lenient — interpret literally | Apply triggers strictly; default to skip on optional triggers |
| Case studies pile up unread | No revision cadence | Schedule periodic cross-case analysis (~quarterly) feeding SOP CHANGELOGs |

---

## Related Procedures

- **`research-and-proposal-authoring`** — invokes this sub-procedure from its Phase 9 (case study capture) final step.
- **`hierarchical-initiative-planning`** — invokes this sub-procedure from its Phase 9 (case study capture) final step.
- **`creating-standard-operating-procedures`** — uses case studies authored under this sub-procedure as evidence input for SOP revisions.

---

## Version History

- **v1.0** (2026-05-05): Initial. Authored alongside v1.1 of `research-and-proposal-authoring` after cross-case analysis of 3 cases established the value of case studies as the primary SOP-revision evidence source. Layered architecture (`claude-transcripts` → `aigent-testing transcripts case-study` → this sub-procedure) chosen because Layer 1 was already running on systemd; Layer 2 is in-flight as an `aigent-testing` feature request.
