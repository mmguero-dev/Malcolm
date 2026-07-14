---
id: OQ-003
title: What is the source for Tier-0 capability-area grouping?
status: resolved
raised-by: proposal/open-questions
raised-date: 2026-07-09
raised-during: hierarchical-initiative-planning Phase 3 (milestone derivation); inherited from proposal Open Questions
inherited-from: proposal-open-questions
owner: rcooley
decider: rcooley
blocks-issues: [M1-I1-03]
blocks-milestones: [M1]
tags: [grounding, open-question]
resolved-date: 2026-07-13
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-003: Tier-0 capability-area grouping source

## Context

The Tier-0 generator (M1-P1.2) groups dashboard entries into capability-areas. The
grouping source determines whether new taxonomy must be maintained.

## Options Considered

- **Option A: reuse the existing `config/dashboards/*.yml` file split**
  (protocols/ics/security/files/…) — leaning. Zero new taxonomy; the split already
  exists and is maintained.
- **Option B: corpus H1/H2 sections** from `dashboards-reference.md` — tracks Seth's
  authoring but couples to his heading structure (see OQ-004 UUID/anchor drift).
- **Option C: a maintained keyword→area map** — most control, most upkeep.

## Investigation Log

- 2026-07-09 (proposal author): raised; leaning reuse `config/dashboards/*.yml` split.
- 2026-07-09 (HIP Phase 3, rcooley): seeded OQ-003, `open`, blocking **M1**.
- 2026-07-13 (HIP Phase 7, rcooley): **resolved — Option A** (reuse the existing
  `config/dashboards/*.yml` file split as the Tier-0 capability-area taxonomy; zero new
  taxonomy). Coheres with the OQ-004 resolution, which keeps `config/dashboards/*.yml`
  as the **UUID keyspace** while the vendored `llm-doc` corpus supplies **content** —
  so the area taxonomy stays on the in-repo side of that split and does not couple to
  the vendored corpus's heading structure. Status → `resolved`; file moved to
  `open-questions/resolved/`; M1-I1-03 unblocked.

## Resolution

**Decision:** Option A — **reuse the existing `config/dashboards/*.yml` file split**
(`protocols` / `ics` / `security` / `files` / …) as the Tier-0 capability-area
taxonomy. The YAML filename *is* the capability-area key. **No new taxonomy is
created or maintained.**

**Rationale:** the split already exists, is already maintained as part of the catalog,
and is already the mental model the team uses for these dashboards — so Tier-0 grouping
becomes a free by-product of the file layout rather than a second artifact that can
drift from it. Option B (corpus H1/H2 headings) would couple the Tier-0 taxonomy to
Seth's `llm-doc` heading structure and re-import the anchor-drift hazard that OQ-004
works to contain; under the OQ-004 resolution the vendored corpus is the **content**
source-of-truth while `config/dashboards/*.yml` remains the **UUID keyspace**, and the
area taxonomy belongs with the keyspace. Option C (a maintained keyword→area map) is
the most upkeep for the least incremental value.

**Decided by:** rcooley (2026-07-13, Phase 7).

**Date:** 2026-07-13.

**Impact on issues:**
- **M1-I1-03** (Tier-0 generator `tools/gen_tier0.py` + generated `tier0.index.yml`) —
  **unblocked**. The generator derives capability-areas from the `config/dashboards/*.yml`
  filenames; no taxonomy file to build. Note the **combined effect with OQ-004**: this
  issue's *parse target* for Tier-0 entry **text** is the **vendored `llm-doc` markdown**,
  while its *grouping* comes from the `config/dashboards/*.yml` split — the two sources
  meet on the shared dashboard-UUID keyspace.
- **M1-I1-02** (Tier-0 entry schema & override-file contract) — **clarified**: the
  `area` field's allowed values are exactly the `config/dashboards/*.yml` basenames.

## Notes / Anchored references

- Existing UUID-keyed catalog + file split: `github.inl.gov:SMART/malcolm@89b4dc56:api/project/ai/config/dashboards/catalog.py:L42`
- Proposal P1.2: `github.inl.gov:SMART/malcolm@89b4dc56:docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md`
- Related: OQ-004 (vendored corpus = content source-of-truth; `config/dashboards/*.yml` = UUID keyspace)
