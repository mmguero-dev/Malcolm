<!--
Template for a Tier 2 spike's README.
Filename: docs/ai-integration/proposals/prop-<slug>/spikes/<spike-name>/README.md
Replace <slug>, <spike-name>, and all placeholder text. Fill in every field of
the Metadata block. Delete this comment block.

Reminder: spikes are immutable evidence. Once the parent proposal is approved,
do not modify this directory. Main code never imports from here.
-->

# Spike — <spike-name>

## Metadata

```yaml
sop: new-idea-investigation
sop_version: 0.1
phase: 2
slug: <investigation-slug>
artifact_type: spike
created: YYYY-MM-DD
updated: YYYY-MM-DD
model: <model-id>       # e.g. claude-opus-4-7, or "n/a" if a human wrote the spike
author: agent <agent_id> | human <name>
```

> **Snapshot, not maintained code.** This spike is throwaway exploration written during Phase 2 of investigation `<slug>`. Once the parent proposal is approved, this directory is frozen. Main project code does not import from here.

## What this spike tested

One paragraph. State the question the spike answered, in the form "Does X work / behave Y way / cost Z?"

## How to run it

```
<shell commands>
```

Required environment / deps:
- ...

## Result

What happened when you ran it. Be specific:

- Output / observations
- Numbers (timings, sizes, counts) when relevant
- Conclusion: did the assumption hold?

## Implications for the proposal

How this changes the design space. 2–4 bullets. Cite the research note that summarizes this spike, if any.

## Files in this spike

- `<file>` — what it does
- `<file>` — what it does

## Known caveats

- Things that wouldn't be acceptable in production but were fine for the experiment.
- Shortcuts, hardcoded values, missing error handling, etc.
