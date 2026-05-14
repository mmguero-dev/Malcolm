---
title: Quick Reference
type: note
permalink: meta/procedures/case-study-capture/quick-reference
version: 1.0
tags:
- quick-reference
- case-study-capture
---

# Case Study Capture — Quick Reference

The 60-second version. Full procedure: `basic-memory://meta/procedures/case-study-capture/standard-procedure`.

## What this sub-procedure does

Turns a completed SOP execution into a case study artifact saved in the parent SOP's `case-studies/` folder. Invoked from the final phase of any SOP that opts in.

## When to invoke

Run the **decision gate**. If any of these mandatory triggers is `yes`, capture is required:

1. Novel failure mode identified during execution
2. Audit verdict reached `needs-revision` at any point
3. Sibling SOP modified during the session
4. First-use of a new phase, agent prompt, or template version
5. Phase superseded mid-execution
6. User explicit request
7. Project-level milestone closed

Otherwise: skip (and log the skip).

## The 4 steps

| Step | What | Time |
|---|---|---|
| 1 | Decision gate — `capture` or `skip`; log either way | 5m |
| 2 | Generate deterministic digest (Layer 2: `aigent-testing transcripts case-study`, or fallback) | 5–15m |
| 3 | Dispatch synthesis subagent with `agents/case-study-synthesizer.md` | 10–20m wall |
| 4 | Cross-link from parent SOP's CHANGELOG; notify hub maintainer if cross-cutting | 5m |

## Three layers

| Layer | What | Status |
|---|---|---|
| 1 | `claude-transcripts` (Rust, systemd) — JSONL → structured markdown | **Active**, runs every 3h |
| 2 | `aigent-testing transcripts case-study` (Python) — markdown → digest | **In-flight feature request** at `basic-memory://projects/aigent-testing/cross-project-inbox/features/feature-request-case-study-extractor-analyzer` |
| 3 | This sub-procedure — digest → saved case study | **Active** (this SOP) |

## Output location

Always in the **parent SOP's** `case-studies/` folder:

```
meta/procedures/<parent-sop>/case-studies/<descriptive-slug>-<YYYY-MM-DD>.md
```

Two copies (filesystem + basic-memory note), same content, single source of truth.

## Format

See `case-study-template.md`. 10 sections; first 4 + section 7 are largely deterministic from the digest; sections 5, 6, 8, 9, 10 are interpretive (synthesizer fills).

## Failure-mode IDs

Always case-prefixed: `<PREFIX>-F<N>`. Examples used so far: `F<N>` (seed guardrail case), `CC-F<N>` (CI/CD case), `P6-F<N>` (Phase 6 ML case).

## Key paths

- Standard Procedure: `basic-memory://meta/procedures/case-study-capture/standard-procedure`
- Format template: `meta/procedures/case-study-capture/case-study-template.md`
- Synthesizer prompt: `meta/procedures/case-study-capture/agents/case-study-synthesizer.md`

## Parent SOPs invoking this sub-procedure

- `research-and-proposal-authoring` — Phase 9
- `hierarchical-initiative-planning` — Phase 9
- (any future SOP that adds this as a final phase)
