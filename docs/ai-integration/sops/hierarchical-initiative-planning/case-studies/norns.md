---
title: "Case Study: Norns AI Platform — Hierarchical Initiative Planning"
type: note
permalink: meta/procedures/hierarchical-initiative-planning/case-studies/norns
tags:
  - case-study
  - planning
  - norns
  - sop-assessment
  - agentic-workflow
---

# Case Study: Norns AI Platform

**Subject:** Retroactive assessment of the hierarchical-initiative-planning workflow
as applied to the Norns Agentic Analysis Platform initiative.

**Date:** 2026-04-17
**Assessor:** Claude Opus 4.6 + rcooley
**Planning period:** 2026-04-03 through 2026-04-06
**Execution period:** 2026-04-10 onward (in progress)

---

## 1. Executive Summary

The Norns AI Platform was the first real-world application of the hierarchical
planning workflow that later became the AIGENTIC
[hierarchical-initiative-planning SOP](basic-memory://meta/procedures/hierarchical-initiative-planning/standard-procedure).
The workflow was defined in an `AGENTS.md` file and executed across 3 primary
Claude Code sessions over 4 days, producing:

| Metric | Value |
|---|---|
| Milestones | 11 (9 active, 1 eliminated, 1 deferred) |
| Iterations | 30 |
| Issues | 185 |
| Open Questions | 30 |
| Iteration Reviews | 60 (30 current + 30 archived R1) |
| Milestone Reviews | 9 of 11 |
| Planning Sessions | 3 primary (+ 2 supporting) |
| Total Tokens | 66.8M |
| Total Agent Calls | 114 (18 + 78 + 18) |
| Planning Duration | ~121 wall-clock hours across sessions |

### Top 3 Strengths

1. **Comprehensive decomposition.** 185 issues with clear dependency chains, effort
   estimates, and milestone-to-issue traceability. The structure held through execution
   — M3's actual implementation matched the plan with high fidelity.
2. **Review-driven improvement.** Iteration reviews were technically deep and drove
   substantive changes: ~95% of R1 findings resulted in concrete plan modifications
   (new issues added, dependencies corrected, factual errors fixed).
3. **Strategic adaptability.** The RoboPatch strategic review (April 6) cleanly
   eliminated M9 and deferred M11, demonstrating the workflow's ability to absorb
   external decisions without corrupting the plan tree.

### Top 3 Gaps

1. **Open question gating not enforced.** 20 of 30 OQs remain open while all active
   milestones are marked `ready`. No risk-acceptance-log exists for any milestone. This
   is the SOP's most critical enforcement mechanism and it was completely absent.
2. **Review verdict calibration.** Every R1 verdict was `pass-with-concerns`; every R2
   was `pass`. The uniform pattern masks severity differences — a missing critical issue
   (M6 containerd config) received the same verdict as a namespace typo.
3. **OQ management understructured.** A single flat file instead of per-file OQs with
   lifecycle states. No bidirectional OQ-to-issue linking. No investigation logs or
   immutability rules.

---

## 2. Process Fidelity

The workflow was defined in `AGENTS.md` (231 lines), which served as both the planning
guide and the in-repo convention document. The SOP was later extracted and generalized
from this file (SOP v1.0 explicitly states: "Initial SOP extracted and generalized from
Norns AI Platform planning workflow").

### Phase Coverage

| SOP Phase | AGENTS.md | Status | Notes |
|---|---|---|---|
| 1. Intake & Tracker Choice | Not covered | SKIPPED | No `tracker-config.md` created; tracker choice implicit |
| 2. Initialize Planning Tree | Implicit | MINIMAL | `planning/` created but no formal scaffolding step |
| 3. Derive Milestones | Fully covered | EXECUTED | 11 milestones in `milestone-index.md` |
| 4. Plan Iteration Cycles | Fully covered | EXECUTED | 30 iterations, 185 issues |
| 5. Iteration Review Loop | Fully covered | EXECUTED | 60 reviews (30 R1 + 30 current) |
| 6. Milestone Review | Fully covered | EXECUTED | 9 of 11 milestones reviewed |
| 7. OQ Resolution Pass | Minimal | PARTIAL | Flat file; no per-file structure, no gating |
| 8. Tracker Export | Not covered | SKIPPED | Issues remain in plan files only |

### Structural Divergences from SOP

- **No frontmatter** on iteration or review files (SOP requires YAML with title, type,
  permalink, tags)
- **No `labels.md`** as a standalone file (labels defined inline in AGENTS.md)
- **No bidirectional OQ linking** (issues reference OQs; OQs don't list blocked issues)
- **No risk-acceptance-override mechanism** (no `risk-acceptance-log.md` files)
- **M1 and M3 missing `review-milestone.md`** despite being marked `ready`

### Innovations Adopted by the SOP

AGENTS.md invented several patterns the SOP later standardized:

- **Banner pattern** for retired files (SUPERSEDED / ELIMINATED / DEFERRED blockquotes
  with links to decision records)
- **Strategic review at proposal level** (decision records one level up from `planning/`)
- **Review versioning convention** (`-r1.md`, `-r2.md` archives with "Superseded by"
  headers)
- **Effort sizing scale** (XS / S / M / L / XL)

---

## 3. Sizing & Decomposition Quality

Retroactive application of
[sizing-heuristics.md](basic-memory://meta/procedures/hierarchical-initiative-planning/sizing-heuristics)
targets to the norns plan.

### Iteration Count per Milestone

| Milestone | Iterations | Target (2-5) | Verdict |
|---|---|---|---|
| M1 (LiteLLM) | 2 | In range | OK |
| M2 (Langfuse) | 2 | In range | OK |
| M3 (Norns Repo) | 3 | In range | OK |
| M4 (CVE Committee) | 4 | In range | OK |
| M5 (CVE Integration) | 3 | In range | OK |
| M6 (GPU Serving) | 3 | In range | OK |
| M7 (Temporal) | 2 | In range | OK |
| M8 (CVE Temporal) | 2 | In range | OK |
| M9 (RoboPatch) | 2 | In range | OK (eliminated) |
| M10 (Interactive) | 5 | At ceiling | WARN |
| M11 (CVE-to-Patch) | 2 | In range | OK (deferred) |

M10 at 5 iterations is at the ceiling. With 31 issues it is the largest milestone and
would benefit from a `sizing-rationale:` under the new rules.

### Issue Count per Iteration

Average: **6.2 issues/iteration** (within the 6-10 target).

Distribution: min 3 (M3-I3), max 9 (M2-I1, M7-I1). Two iterations below the 3-issue
floor (M3-I3 with 3 issues — at the warn threshold). No iteration exceeds 10.

### Effort Estimate Distribution

| Size | Count | Percentage | 8/80 Rule Mapping |
|---|---|---|---|
| XS (< 1h) | 0 | 0% | Below 8h floor |
| S (1-4h) | 59 | 32% | Below 8h floor |
| M (4-8h) | 76 | 41% | Borderline (4h below, 8h at floor) |
| L (1-3 days) | 40 | 22% | In range (8-24h) |
| XL (3+ days) | 7 | 4% | In range (24-80h+) |
| XXL | 0 | 0% | — |

**Key finding:** The effort scale's S and M tiers (1-8h) fall below or at the 8/80
rule's 8-hour floor. 59 S-sized issues (32%) would be merge candidates under strict
application of the heuristic. However, the "atomic unit implementable by one dev" criterion
is met — these are genuine discrete tasks, not administrative fragments. **Recommendation:**
the 8/80 rule's floor should be adapted for AI-assisted development workflows where
small discrete issues are legitimate and overhead per issue is near-zero.

### Vertical Slicing

All iteration names describe outcomes, not architectural layers:

- "chart-development", "deployment-validation" (M1)
- "repo-scaffolding", "common-libraries" (M3)
- "graph-architecture-dispatcher", "specialist-agents-data-sources" (M4)
- "gpu-node-integration", "local-model-serving", "benchmarking-operations" (M6)

No horizontal "database iteration" or "UI iteration" patterns detected. **Pass.**

### Single-Child Collapse

No single-issue iterations or single-iteration milestones detected. **Pass.**

### 100% Rule

Iteration goals within each milestone appear to cover the milestone goal without gaps.
M3's three iterations (scaffolding → libraries → robopatch review) fully decompose the
"bootstrap the norns repo" goal. M4's four iterations trace a clear path from graph
architecture through specialist agents to the judge agent. No obvious gaps or overlaps
identified.

---

## 4. Review Effectiveness

### Verdict Distribution

| Round | pass | pass-with-concerns | needs-revision |
|---|---|---|---|
| R1 (archived) | 0 | 30 (100%) | 0 |
| R2 (current) | 29 (97%) | 1 (3%) | 0 |

The sole R2 `pass-with-concerns` was M3-I2 (Common Libraries), where the OpenSearch
schema investigation (OQ-12) was deferred to M4-I3.

### Deep-Dive: Were Reviews Genuine or Rubber-Stamp?

Four review pairs were sampled across different milestones (M1, M4, M6, M10).

**Finding: Reviews were technically deep and drove substantive changes.**

| Pair | R1 Findings | Substantive Changes | Grade |
|---|---|---|---|
| M1-I1 (Chart Dev) | 6 findings: CNPG placement, kubeconform schema, Langfuse flag, values structure, namespace convention | All 6 addressed. Issue descriptions rewritten, dependency added, bold "NOT optional" annotation | Genuine improvement |
| M4-I2 (Data Source Agents) | 5 findings: ExploitDB client gap, dependency notation, local model risk, system prompt files, OQ-12 status | All 5 addressed. 3 new paragraphs added, ExploitDB resolution options documented | Genuine improvement |
| M6-I1 (GPU Integration) | 7 findings: missing containerd config issue, Kubespray factual error, false M1-I2 prerequisite, SSH escalation, namespace, device plugin limits | Entirely new issue (M6-I1-05) added. Factual corrections applied. Prerequisites trimmed. | Genuine improvement |
| M10-I3 (FastAPI Streaming) | 6 findings: missing M10-I2-05 dependency, Traefik config, CNPG decision, network pre-check, splitting M10-I3-04, concurrency guard | 5 of 6 addressed. M10-I3-04 not split but effort raised to XL. Concurrency guard added. | Genuine improvement |

~95% of R1 findings (23 of 24 across the sample) drove concrete plan changes.

### Calibration Problem

The reviews caught real issues but the verdict rubric lacks granularity. M6-I1's
R1 called the missing containerd config issue "the most significant omission" and a
"likely failure point" — yet gave the same `pass-with-concerns` verdict as M1-I1's
namespace convention note. Under the current SOP's sizing-heuristics additions, the
M6-I1 omission (a missing issue in the dependency chain) would warrant `needs-revision`.

**Recommendation:** The reviewer prompt should include concrete `needs-revision`
triggers: missing issues that break the dependency chain, factual errors in
technical details, unresolvable circular dependencies, or sizing violations
without rationale.

---

## 5. Open Question Management

### Format Assessment

The workflow used a single consolidated `open-questions.md` (232 lines, 30 OQs) with
per-OQ entries containing Status, Impact, Context, Decision-deadline, and Source fields.

**vs. SOP requirements:**

| SOP Requirement | Norns Implementation | Gap? |
|---|---|---|
| Individual OQ files | Single flat file | YES |
| YAML frontmatter with lifecycle fields | Inline markdown entries | YES |
| `blocks-issues` / `blocks-milestones` in OQ | Not present | YES |
| Bidirectional OQ-to-issue linking | One-directional (issues → OQs only) | YES |
| Investigation log (append-only) | Not present | YES |
| Immutable resolution section | Not present | YES |
| `resolved/` and `deferred/` subdirectories | Status field in flat file | YES |
| Risk-acceptance-log per milestone | Not present | YES |

### Gating Gap Analysis

**20 of 30 OQs remain open while all 9 active milestones are marked `ready`.**

Every active milestone has at least one unresolved blocking OQ. No
`risk-acceptance-log.md` exists for any milestone.

| Milestone | Open OQs | Most Critical |
|---|---|---|
| M1 (LiteLLM) | OQ-21, OQ-22 | Auth model and load balancing strategy |
| M2 (Langfuse) | OQ-02, OQ-03, OQ-17 | ClickHouse deployment, S3 storage, operational commitment |
| M3 (Norns Repo) | OQ-18, OQ-19 | LangGraph reassessment, checkpoint serialization |
| M4 (CVE Agents) | OQ-11, OQ-13 | CPE vs OSV, training data availability |
| M5 (Integration) | OQ-10, OQ-13 | Index retention, training data (shared with M4) |
| M6 (GPU Serving) | OQ-01, OQ-29 | Ollama vs vLLM, Lambda GPU specs |
| M7 (Temporal) | OQ-04, OQ-07, OQ-26 | DB sizing, task queue granularity |
| M10 (Interactive) | OQ-05, OQ-08, OQ-09, OQ-14, OQ-15, OQ-16, OQ-20 | 7 open OQs — most exposed |

### Five Most Critical OQs

1. **OQ-13** (Training data availability) — blocks both M4 and M5 (critical path)
2. **OQ-11** (CPE vs OSV.dev) — blocks M4; determines core data source strategy
3. **OQ-02/03/17** (Langfuse storage cluster) — 3 coupled OQs blocking M2 (critical path)
4. **OQ-16** (Plugin MCP architecture) — referenced by 3 issues across M10
5. **OQ-29** (Lambda GPU specs) — blocks M6; cascades into OQ-01

### Assessment

The planning workflow treats OQ resolution as **inline work within iteration issues**
(many issues are scoped as "Resolve OQ-XX" tasks) rather than as **prerequisites for
readiness**. This is a pragmatic design-as-you-go approach, but it directly contradicts
the SOP's gating rule.

Under strict SOP enforcement, no milestone could have been promoted to `ready`. The
correct status would have been `reviews-complete` (planning done, execution prerequisites
not met). A risk-acceptance-log documenting the deliberate decision to treat OQ resolution
as in-iteration work would have been the proper mechanism to bridge this gap.

**This is the case study's most significant finding.** The gating rule was the primary
motivation for extracting and formalizing the SOP, precisely because its absence was
felt during norns planning.

---

## 6. Execution Fidelity

### Milestone Execution Status (as of 2026-04-17)

| Milestone | Evidence of Execution | Source |
|---|---|---|
| M1 (LiteLLM) | Unknown | Helm charts in clustersetup (not available locally) |
| M2 (Langfuse) | Unknown | Helm charts in clustersetup |
| M3 (Norns Repo) | **Executed** (April 10) | norns repo commits `e0a2a85`, `694fdca` |
| M4 (CVE Agents) | Not started in norns repo | — |
| M5-M8, M10 | Not started | — |
| M9 | Eliminated (April 6) | Strategic review |
| M11 | Deferred (April 6) | Strategic review |

### M3: Plan vs. Reality

M3 is the only milestone with verifiable execution evidence in the norns repo.

**Planned structure (M3-I1-03):**
```
common/ (dto/, llm/, observability/, opensearch/, temporal/)
workflows/ (cve-committee/, robopatch/, binary-analysis/)
workers/
tests/
```

**Actual structure:**
```
common/ (dto/, llm/, observability/, opensearch/, temporal/)   -- MATCHES
workflows/ (cve_committee/, binary_analysis/)                  -- MATCHES minus robopatch/
workers/                                                        -- MATCHES (placeholder)
tests/ (common/, workflows/)                                   -- MATCHES
```

Key differences:
- `robopatch/` correctly absent (M9 eliminated)
- Python naming convention (`cve_committee` not `cve-committee`) — necessary for valid
  Python packages
- Missing Dockerfile and LICENSE (minor gaps)
- M3-I2 libraries match plan: `config.py`, `llm/client.py`, `opensearch/client.py`,
  `observability/tracing.py`, all 5 planned schemas, 153 tests passing

### Unplanned Work

Two items appeared that were not in M3 iteration plans:

1. **CVE Committee tool clients** (osv, epss, kev, nvd, simplecveserve) — planned for
   M4-I2 but pulled forward into M3. Scope creep upward: helpful, not harmful, as it
   accelerates M4 by pre-building the tool client layer.
2. **EMBA index mapping analysis** — documentation investigating OQ-12 (EMBA SBOM
   format). Not a planned deliverable but directly supports OQ resolution.

### Strategic Review Fidelity

The `robopatch-strategic-review.md` exists and is thorough. `milestone-index.md`
correctly shows M9 eliminated and M11 deferred on 2026-04-06, with OQ-23/24/25 resolved.

### Plan Accuracy Grade: **B+**

The executed portion (M3) matched the plan with high fidelity — module names, function
signatures, configuration patterns, and test strategy all track the iteration files. The
strategic review operated as designed. Deductions: only 1 of 9 milestones executed in
11 days (pace slower than projected), and tool clients were pulled forward from M4
(suggesting iteration boundaries were too conservative for a single-developer workflow).

---

## 7. Agentic Workflow Performance

### Session Inventory

| Session | Created | Duration | Tokens | Tool Calls | Agent Calls | Milestones |
|---|---|---|---|---|---|---|
| b26cc242 | Apr 3, 16:44 | 48.9h | 16.2M | 111 | 18 | M1, M3 |
| c74be6da | Apr 5, 17:38 | 22.8h | 34.4M | 187 | 78 | M2, M4-M11 |
| d5bbebcc | Apr 3, 16:44 | 48.9h | 16.2M | 111 | 18 | M1, M3 |

**Note:** Sessions b26cc242 and d5bbebcc have identical timestamps, durations, and token
counts — likely a parallel/duplicate session scenario (possibly a branched conversation).
Combined unique work covers M1, M2, M3, and M4-M11 across 2-3 distinct sessions.

### Token Economics

| Metric | Value |
|---|---|
| Total tokens consumed | 66.8M |
| Cache hit rate | 94.1% |
| Average tokens per turn | 97,092 |
| Average output per turn | 338 |
| Average tool calls per turn | 0.6 |
| Total compaction events | 2 (1 per b26cc242/d5bbebcc) |

**Cache efficiency was excellent** at 94.1%, indicating effective prompt caching and
sustained context reuse across long planning sessions. The low compaction count (2 total)
suggests context was managed well within the sessions.

### Per-Milestone Token Estimates

| Milestone(s) | Session | Tokens | Agent Calls | Notes |
|---|---|---|---|---|
| M1 + M3 | b26cc242 | ~16.2M (shared) | 18 | Includes AGENTS.md creation, OQs, index |
| M2 | c74be6da (partial) | ~5.2M est. | 5 | First milestone in the session |
| M4 | c74be6da (partial) | ~5.4M est. | 13 | Heaviest agent usage per milestone |
| M5-M11 | c74be6da (partial) | ~23.7M est. | 60 | Batch-planned after M4 pattern established |

### Subagent Usage Analysis

Session c74be6da (the heavy session with 78 Agent calls) reveals the workflow pattern:

| Milestone | Agent Calls | Pattern |
|---|---|---|
| M2 | 5 | R1 review (2) → R2 review (2) → milestone review (1) |
| M4 | 13 | Plan (1) → R1 review (4) → revise (2) → R2 review (4) → milestone review (2) |
| M5 | 10 | Plan (2) → R1 review (3) → revise (1) → R2 review (3) → milestone review (1) |
| M6 | 9 | Plan (1) → R1 review (3) → revise (1) → R2 review (3) → milestone review (1) |
| M7 | 7 | Plan (1) → R1 review (2) → revise (1) → R2 review (2) → milestone review (1) |
| M8 | 7 | Same as M7 |
| M9 | 7 | Same as M7 |
| M10 | 13 | Plan (1) → R1 review (5) → revise (1) → R2 review (5) → milestone review (1) |
| M11 | 7 | Same as M7 |

**Pattern:** The workflow converged to a consistent formula:
`Plan (1) → R1 Review (N) → Revise (1) → R2 Review (N) → Milestone Review (1)`
where N = number of iterations. Reviews were launched in parallel (R1 reviews for all
iterations in a milestone fired within seconds of each other).

**Key observation:** The agent calls per milestone correlate directly with iteration
count, not milestone complexity. M4 and M10 (13 calls each) both have the most
iterations (4 and 5). The revision step is always a single agent call regardless of
how many iterations were revised — suggesting batch revision rather than per-iteration
revision agents.

### Tool Call Distribution

| Tool | b26cc242 | c74be6da | d5bbebcc | Total |
|---|---|---|---|---|
| Agent | 18 | 78 | 18 | 114 |
| Read | 27 | 42 | 27 | 96 |
| Write | 22 | 2 | 22 | 46 |
| Edit | 12 | 31 | 12 | 55 |
| Glob | 4 | 13 | 4 | 21 |
| Grep | 3 | 10 | 3 | 16 |
| Bash | 5 | 9 | 5 | 19 |
| TaskUpdate | 13 | 0 | 13 | 26 |
| TaskCreate | 6 | 0 | 6 | 12 |
| ToolSearch | 1 | 1 | 1 | 3 |

**Observations:**
- **Agent-dominated workflow:** 114 of 409 tool calls (28%) were subagent launches.
  In c74be6da, agents accounted for 42% of all tool calls.
- **Write vs Edit shift:** b26cc242 used Write(22)/Edit(12) (creating files from
  scratch); c74be6da used Write(2)/Edit(31) (revising existing files). This reflects
  the session role: b26cc242 bootstrapped the planning tree, c74be6da refined it.
- **Task tracking only in b26cc242:** TaskCreate(6)/TaskUpdate(13) used to track
  planning progress in the bootstrapping session but abandoned in later sessions.

### Context Growth

| Session | Min Cache Read | Median Cache Read | Max Cache Read | Zero-Cache Turns |
|---|---|---|---|---|
| b26cc242 | 0 | 79,146 | 156,239 | 10 of 178 (5.6%) |
| c74be6da | 0 | 105,029 | 174,021 | 7 of 331 (2.1%) |
| d5bbebcc | 0 | 79,146 | 156,239 | 11 of 179 (6.1%) |

The low zero-cache turn rate (2-6%) indicates context was well-maintained. Session
c74be6da's higher median cache read (105K vs 79K) reflects its larger working set
(planning files for M2-M11 vs M1+M3 only).

### Throughput Metrics

Based on the c74be6da session timeline (M2 through M11 planned in ~10 active hours):

- **Milestones planned per active hour:** ~1.0
- **Iterations defined per active hour:** ~2.8
- **Issues defined per active hour:** ~17.1
- **Agent calls per milestone:** ~8.7 average
- **Time per plan→review→revise→review cycle:** ~30-45 min per milestone

### Human Intervention Points

From the transcript narrative, the user (rcooley) intervened at these points:

- **Session start:** Directed which milestones to plan next
- **Between milestones:** Approved proceeding to the next milestone
- **Strategic review:** Initiated the RoboPatch strategic review on April 6
- **Post-planning:** Directed migration to the norns repo on April 10

The workflow was largely autonomous within a milestone — the user set direction and
the agent handled planning, reviewing, and revision without per-issue intervention.

---

## 8. SOP Gap Analysis & Recommendations

### What the Workflow Got Right (SOP should preserve)

1. **Hierarchical decomposition with stable IDs.** The M-I-seq format worked well for
   traceability. Issues were never renumbered, splits used `a/b` suffixes.
2. **Parallel subagent reviews.** Launching all iteration reviews simultaneously was
   efficient — no reason to review sequentially.
3. **Strategic review as a first-class pattern.** The ability to eliminate/defer
   milestones via a documented decision record (outside the planning tree) was valuable.
4. **Banner pattern for retired artifacts.** SUPERSEDED / ELIMINATED / DEFERRED
   blockquotes preserve audit trail without deleting files.
5. **Effort sizing scale.** XS-XL is practical and well-calibrated for AI-assisted
   single-developer work.

### What Was Missing (SOP now addresses)

1. **OQ gating rule.** The SOP's blocking-gate mechanism directly addresses the biggest
   gap found in this case study. The norns workflow advanced all milestones to `ready`
   with 20 unresolved OQs — precisely the failure mode the gating rule prevents.
2. **Bidirectional OQ-to-issue linking.** One-directional linking made it impossible to
   assess OQ impact without grepping all iteration files. The SOP's `blocks-issues`
   frontmatter field solves this.
3. **Per-file OQ structure.** The flat-file approach doesn't scale and prevents lifecycle
   tracking. The SOP's individual OQ files with investigation logs and immutability rules
   address this.
4. **Review verdict calibration.** The sizing-heuristics additions give reviewers concrete
   `needs-revision` triggers instead of relying on subjective judgment.
5. **Tracker configuration.** The SOP's Phase 1 tracker choice and `tracker-config.md`
   prevents the ambiguity seen here.

### What's Still Missing (new SOP revision candidates)

1. **Adapt 8/80 rule for AI-assisted workflows.** 32% of norns issues were S-sized
   (1-4h). These are legitimate atomic tasks in an AI-assisted single-developer context.
   The 8h floor is too high. **Recommendation:** introduce a "4/40 rule" variant for
   AI-assisted workflows, or adjust the effort scale mapping in `sizing-heuristics.md`.

2. **Review verdict calibration rubric.** The uniform pass-with-concerns pattern suggests
   reviewers need concrete severity tiers. **Recommendation:** add a severity matrix to
   the reviewer prompts:
   - Missing issue in dependency chain → `needs-revision`
   - Factual error in technical details → `needs-revision`
   - Missing OQ bidirectional link → `needs-revision` (already in SOP)
   - Polish items (naming, documentation) → `pass-with-concerns`

3. **Milestone review coverage enforcement.** M1 and M3 reached `ready` without
   `review-milestone.md`. The consume-initiative-plan skill catches this (Workflow E),
   but the SOP should add a Phase 6 exit criterion: "No milestone may advance to
   `ready` without a `review-milestone.md` with verdict `ready` or `ready-with-override`."

4. **Planning session guidance.** The SOP describes *what* to produce but not *how* to
   structure the agentic workflow. **Recommendation:** add a "Workflow Patterns" appendix
   documenting the efficient pattern discovered here:
   `Plan(1) → R1 Review(N parallel) → Revise(1 batch) → R2 Review(N parallel) → Milestone Review(1)`

5. **OQ-as-inline-work pattern.** Many norns OQs are resolved *by* iteration issues
   ("Resolve OQ-XX" as issue scope). This is pragmatic but conflicts with the gating
   rule. **Recommendation:** formalize a "resolve-during-execution" OQ category that
   explicitly marks certain OQs as expected to be resolved by planned issues, with a
   lighter gating treatment than truly blocking OQs.

6. **Duplicate/parallel session handling.** Sessions b26cc242 and d5bbebcc appear to
   be duplicates. **Recommendation:** the transcript tooling should detect and flag
   duplicate sessions to avoid double-counting in metrics.

### Agentic Workflow Lessons Learned

1. **Subagent-per-review is the right granularity.** Each review agent sees only its
   iteration file + context — no bloat from unrelated milestones. The reviews were
   technically deep because context was focused.
2. **Batch revision is efficient.** One revision agent per milestone (not per iteration)
   is the right call — revision decisions interact across iterations.
3. **94% cache hit rate validates long sessions.** The planning workflow benefits from
   sustained context — switching sessions would lose cache efficiency.
4. **Agent-to-human ratio was high.** The user set direction; the agent autonomously
   planned, reviewed, and revised. This is the right operating model for planning (vs.
   implementation, where human review of code changes is more important).
5. **~1 milestone per active hour** is a good planning throughput benchmark for
   medium-complexity milestones (2-3 iterations, 6-10 issues).

---

## Appendix: Data Sources

| Source | Location |
|---|---|
| Planning artifacts | `/home/rcooley/_workspace/50.projects/31.SMART_norns-personal/docs/proposals/norns-ai-platform/planning/` |
| JSONL session files | `~/.claude/projects/-home-rcooley--workspace-50-projects-31-SMART-clustersetup-dev/{b26cc242,c74be6da,d5bbebcc}*.jsonl` |
| JSONL session data | `~/.claude/projects/-home-rcooley--workspace-50-projects-31-SMART-clustersetup-dev/{b26cc242,c74be6da,d5bbebcc}*.jsonl` |
| Session analysis script | `meta/procedures/hierarchical-initiative-planning/case-studies/analyze-sessions.py` |
| Session analysis output | `meta/procedures/hierarchical-initiative-planning/case-studies/session-analysis.json` |
| SOP | `meta/procedures/hierarchical-initiative-planning/Standard Procedure.md` |
| Sizing heuristics | `meta/procedures/hierarchical-initiative-planning/sizing-heuristics.md` |
