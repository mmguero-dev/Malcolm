---
title: Case Study — CI/CD Pipeline Improvements Proposal (2026-04-13)
type: note
permalink: meta/procedures/research-and-proposal-authoring/case-studies/cicd-pipeline-2026-04-13
version: 1.0
tags:
- clusterbase-holos
- case-study
- sop-development
- research-and-proposal-authoring
- evidence
- cicd
- seed-case-study: false
---

# Case Study — CI/CD Pipeline Improvements Proposal (2026-04-13)

**Purpose**: second evidence input (after the 2026-05-04 guardrail-stack seed case) for the research-and-proposal-authoring SOP. Where the seed case captures a *single-session* draft, this case captures a *long-lived* proposal that has been alive ~3 weeks across multiple revisions, sub-supersession chains, and partial shipping.

**Source proposal**: `docs/proposals/ci-cd-pipeline-improvements-04-13-2026.md` in `clusterbase-holos`. Slug `cicd-0413` / branch prefix `prop-cicd-0413`. ~37–39h total effort across 6 phases. Status: In Progress.

**Why this case is useful evidence**:

- It pioneered the `prop-{slug}/{phase-slug}` branch-naming convention the seed case validates — but only for branches; phase headers in the proposal still use bare numbering. The exact failure the new SOP closes is observable on its own author.
- It exercises rolling supersession: §5.1 (kaniko) → §5.1.1 (BuildKit, ADR-007) → §5.1.2 (Buildah, ADR-009) within 4 days. The seed case's P7 design covers single-shot supersession but not chains.
- It ran for ~2 weeks before a planning tree existed (`prop-cicd-0413/planning-tree-retroactive` merge), making it a natural counter-example for "when must planning-tree handoff happen?"
- It has structural defects (duplicated §5.2/§5.3) that survived three weeks, four parallel audit subagents, and multiple human reads — a signal that overlap-audit prompt categories miss intra-document hygiene.

**Companion artifacts**:
- `docs/adr/007-rootless-buildkit-substitutes-kaniko.md` (superseded)
- `docs/adr/009-userns-buildah-replaces-buildkit.md`
- `planning/cicd-pipeline-improvements-04-13-2026/` (retroactive)
- Seed case: `[[Case Study — Guardrail Proposal Authoring 2026-05-04]]`

---

## Session timeline (actual flow)

This is reconstructed from the proposal's revision-notes block, ADR chain, and merged branch list. Unlike the seed case, no single conversation contains it.

1. **2026-04-13**: Proposal authored. Three independent parallel reviews (security / testing-quality / performance-and-GitOps) feed §0 and the 6-phase structure. Phase 0 explicitly defines the "Aigentic Workflow Pattern": subagent role taxonomy, worktree naming `prop-{slug}/{phase-slug}`, tradeoff decision tables. The proposal sizes itself ("~30hrs of work spanning 6 phases ... should follow an agent-orchestrated pattern"). Phase headers use bare `Phase 1`, `§5.1`, etc. — slug appears in §0.1 only.
2. **2026-04-14**: Four parallel research subagents audit the proposal against the current repo. Findings: registry/apps count wrong (60:59 ≠ claimed 60:60); Phase 2.2 effort 3h→4.5h; Phase 3.1 effort 1h→1.5–2h; §4.1 chosen as Option B (auto-gen) over Option A (consistency script); Phase 0 aigentic-workflow guidance added.
3. **2026-04-15**: Phase 2.1 ships (`prop-cicd-0413/phase-1-2.1`). Kubeconform pinned to digest `sha256:85dbef6b4b...`; schemas sourced from datreeio/CRDs-catalog; kubectl-validate deferred to Phase 6 pending v1.0. Same day: registry/apps count corrected *again* to 60/60/59 (registry-only entry is `argocd` itself, intentional bootstrap exclusion). Phase 3.1 reaches local-complete but is **blocked from push by `gitlab.skynet` DNS** — a pre-existing operational dependency the proposal never anticipated.
4. **2026-04-15 → 2026-04-28**: Multiple sub-branches ship: `runner-bootstrap`, `runner-hotfix`, `worktree-skill`, `ci-vendor-cue-deps`, `secrets`, `gator`. Phase 5 silently grows: §5.0 (runner readiness) is added as NEW; Phase 5 effort grows from ~5h to ~9–11h. No OQ class exists for "phase scope expansion."
5. **2026-04-28**: Phase 4.1 ships fully (8 commits, branch `prop-cicd-0413/appgen`, merge `8b96b61`). Trajectory: `82a2201` Python generator → `234aebe` ported to Go using `cuelang.org/go/cue/load` → `f50ae33` `#ArgoProject` schema fix → `c8fe57c`. Implementation Summary table marks 4.1 "✅ COMPLETE + 3-way verified, 6h actual vs 4-5h est." `#ArgoApplication` lands at `argocd.cue:15` — this becomes the artifact the seed case's F2 collides with two weeks later.
6. **2026-04-30**: Google archives `GoogleContainerTools/kaniko` (effective 2025-06-03). §5.1 step 3 (kaniko build job) is **superseded by §5.1.1** (rootless BuildKit). ADR-007 captures the substitution. Effort revised 3.5h→7h. **Steps 1, 2, 4, 5 of §5.1 carry forward unchanged** — partial supersession within a section, no marker convention exists.
7. **2026-05-03 (approx)**: Planning tree authored retroactively (`prop-cicd-0413/planning-tree-retroactive` merge). At this point Phases 1, 2.1, 3.1 (local), and 4.1 have already shipped — ~25–30% of total proposal effort delivered before any planning-tree handoff existed. The downstream hierarchical-initiative-planning SOP's "stable proposal" input contract was met retroactively.
8. **2026-05-04**: Empirical PSA smoke test verifies BuildKit rootless is **incompatible with Pod Security Admission baseline**. §5.1.1 is **superseded by §5.1.2** (KEP-127 user namespaces + Buildah). ADR-009 supersedes ADR-007 only 4 days after ADR-007 landed. Phase 5.1 is now blocked on K8s 1.33 cluster upgrade. Effort revised 7h→6h post-upgrade.
9. **Concurrent (2026-05-04)**: Guardrail-stack proposal authored without prior-art search; F2 collides with `#ArgoApplication` at `argocd.cue:15` (shipped from this proposal's §4.1). The seed case's F2 is causally downstream of this proposal's success.
10. **As of writing (2026-05-04)**: 15 merged `prop-cicd-0413/*` branches. Current branch `prop-cicd-0413/m5-i2-01-cert-manager-bump` is in flight. Phase 5.1 blocked. §5.2/§5.3 are duplicated in the proposal text (lines 840+870 and 878+908) — undetected.

---

## Failure modes observed

Each prefixed `CC-F` to avoid collision with the seed case's F1–F9.

**CC-F1 — Bare phase numbering, again.** Despite *inventing* the slug-prefixed branch convention in §0.1, the proposal's own phase headers use bare `Phase 5`, `§5.1`, `§5.1.1`, `§5.1.2`. The supersession chain is comprehensible only by reading revision notes top-down. Root cause: convention applied to branches but not to in-document headers.

**CC-F2 — Section duplication unflagged.** §5.2 and §5.3 appear twice in the proposal as currently authored (lines 840+870 *and* 878+908). Survived four parallel audit subagents on 2026-04-14 plus multiple human reads. Root cause: P6 audit categories (per the seed case's design) target cross-document overlap, not intra-document structural hygiene. **Outstanding.**

**CC-F3 — Tool-substitution chain in flight.** kaniko → BuildKit → Buildah within 4 days. Both substitutions emitted ADRs (007, 009) but the proposal's main §5.1 text was patched in place rather than versioned. The chain creates an N-deep supersession tree (§5.1 ← §5.1.1 ← §5.1.2) inside one section. Root cause: no convention for "this section has been re-authored; here is the chain"; ADRs handle the *decision* but the proposal's main text drifts.

**CC-F4 — Operational/deployment dependencies hidden in progress log.** Phase 3.1 has been "local-complete" since 2026-04-15 because pushing to `gitlab.skynet` is blocked by DNS. This was not in the proposal's risk register or any "deployment dependencies" section — it surfaced only as a status-table footnote. Root cause: P1 scope intake in the seed case's design covers *technical* risk but not *infrastructure-reachability* prerequisites.

**CC-F5 — Planning-tree authored retroactively.** Proposal ran ~2 weeks and shipped ~25–30% of total effort before any planning tree existed. The downstream SOP's input contract was satisfied after-the-fact. Root cause: no checkpoint enforces planning-tree handoff before substantive shipping begins on large proposals.

**CC-F6 — Mid-flight scope expansion has no class.** §5.0 (runner readiness) was added to Phase 5 as NEW. Phase 5 effort grew from ~5h to ~9–11h. Whether this is a sub-OQ, a milestone-level scope change, or warrants a fresh proposal is unresolved by both the seed case's SOP design and the existing hierarchical-initiative-planning SOP. Root cause: OQ taxonomy lacks a "phase-scope-expansion" class.

---

## Annotation against the proposed SOP phase shape

### P1: Scope intake & stability check

- **What happened**: scope was sized realistically in §0 ("~30hrs ... agent-orchestrated"). However, no infrastructure-reachability check was performed (CC-F4: gitlab.skynet DNS).
- **Would phase have helped?**: Partially. Sizing was already done — and good. But the "what infrastructure must be reachable to actually finish each phase?" check is a gap.
- **Refinement**: P1 must include a **deployment-dependencies pre-flight** — for each phase, what external systems (registries, DNS names, clusters, runners) must be reachable to declare the phase complete?

### P2: Prior-art search (mandatory)

- **What happened**: not directly applicable — this proposal *is* the prior art that subsequent proposals (e.g. guardrail) must check against. But the proposal did not check whether kaniko was healthy upstream (it was archived 10 months before this proposal was written, on 2025-06-03 — discovered on 2026-04-30).
- **Would phase have helped?**: Yes, in modified form. P2 should include an **upstream-vendor health check** for any tool the proposal commits to.
- **Refinement**: extend P2's checklist with: for each named tool/dependency, verify upstream is not archived/deprecated (`gh repo view`, release recency, archived flag).

### P3: Research dispatch (parallel subagents)

- **What happened**: validated and reused. *Three* parallel reviews on 2026-04-13 (authoring) plus *four* parallel audit subagents on 2026-04-14 (post-authoring audit). The audit subagents caught the 60:60:59 registry/apps discrepancy and forced Option A→B on §4.1.
- **Would phase have helped?**: it *is* the phase that worked. Convergence across N agents detected real defects.
- **Refinement**: P3 design principle confirmed — N=3 for research, N=4 for post-draft audit is empirically sufficient for a 30h proposal.

### P4: Synthesis & boundary statement

- **What happened**: §6 ("Future") plus phase-level breakdown serve as boundary statement, but with no path:line evidence for sibling-doc claims (the seed case's F4/F6 root cause).
- **Would phase have helped?**: Yes. This proposal would also benefit from explicit "owned-by" citations.

### P5: Draft proposal (with naming conventions enforced)

- **What happened**: **The decisive piece of evidence for v1.0's P5**. This proposal *invented* the slug-prefix convention — see §0.1: "The `proposal-slug` derives from the proposal filename stem ... `git branch --list 'prop-cicd-0413/*'` enumerates all work in progress." It applied the convention to branches and worktrees only, not to phase headers. Result: CC-F1 + the seed case's F1 (namespace collision against guardrail's "Phase 5").
- **Would phase have helped?**: Yes — and the convention this proposal authored is exactly what P5 should mandate, just extended to phase headers.
- **Refinement**: P5 must require slug prefix in *every* numbered artifact: branches (already), worktrees (already), phase headers (gap), cross-references (gap), planning subdirectories (gap).

### P6: Overlap audit (mandatory subagent)

- **What happened**: ran *twice* (post-authoring on 2026-04-14, and again implicitly each time a sub-branch merged). Caught registry-count drift, effort revisions, Option A/B reframing. **Did not catch §5.2/§5.3 duplication** (CC-F2).
- **Would phase have helped?**: Strongly validated for cross-document checks; gap exposed for intra-document structural hygiene.
- **Refinement**: add a 6th P6 audit category — **structural consistency**: grep `^### N\.M `, look for repeated headers; verify section numbering is monotonic; check that supersession markers reference resolvable sections.

### P7: Revision & supersession marking

- **What happened**: ADR-007 and ADR-009 were spawned for substitutions, which is good. But the proposal's main §5.1 text was patched in place across three identities (kaniko / BuildKit / Buildah), creating an in-section supersession chain (CC-F3) that requires reading revision notes to disentangle. Steps 1,2,4,5 of §5.1 carry forward unchanged across all three identities — *partial* supersession with no convention.
- **Would phase have helped?**: Yes for marking; gap exposed for **chain-aware partial supersession**.
- **Refinement**: P7 must define a **section-supersession-marker** convention for in-place revisions, e.g. `## §5.1 — superseded by §5.1.1 (2026-04-30, ADR-007); steps 1,2,4,5 carry forward`. The ADR captures the decision; the proposal needs an inline pointer.

### P8: Stability declaration & handoff

- **What happened**: planning tree was authored *retroactively* (`prop-cicd-0413/planning-tree-retroactive`). The proposal shipped ~25–30% of total effort before any handoff to the downstream SOP existed. CC-F5.
- **Would phase have helped?**: Significantly. A hard threshold ("if proposal estimated >3d effort, do not ship Phase 1 until planning-tree handoff is complete") would have forced the planning tree to exist by 2026-04-15 instead of ~2026-05-03.
- **Refinement**: P8 enforces a **shipping-threshold gate**: large proposals must complete planning-tree handoff before any phase ships, full stop.

---

## Refinements the case study supports

These extend the seed case's eight-phase shape; none replace its refinements.

1. **P1 includes deployment-dependencies pre-flight.** Per-phase: what infrastructure must be reachable to declare done? (CC-F4 root cause)
2. **P2 includes upstream-vendor health check.** Verify each tool/dependency is not archived or deprecated. (CC-F3 root cause; kaniko archived 10 months before being proposed)
3. **P5 slug enforcement extends to phase headers and cross-references**, not branches alone. The CI/CD proposal authored half the convention; the SOP must mandate the other half. (CC-F1)
4. **P6 audit category 6: structural consistency.** Grep for duplicate headers; verify section numbering monotonic; verify supersession markers resolve. (CC-F2)
5. **P7 section-supersession-marker convention.** Inline marker for in-place section revisions, with carry-forward annotation. ADRs handle decisions; proposals need inline pointers to the chain. (CC-F3)
6. **P8 shipping-threshold gate.** Large proposals (>3d effort, or >25% of phases) must hand off to planning SOP before any phase ships. (CC-F5)
7. **OQ taxonomy: phase-scope-expansion class.** A formal OQ class for "this phase grew mid-flight" forces a decision: sub-OQ vs new milestone vs new proposal. (CC-F6)

---

## Cross-cutting questions surfaced

- **What is the right granularity for "supersession"?** The proposal demonstrates four flavors: (a) full-section (§5.1.1 wholly replaces §5.1 step 3), (b) partial (§5.1's steps 1,2,4,5 carry forward), (c) cross-document (ADR-009 supersedes ADR-007), (d) cross-proposal (this proposal's §4.3 supersedes guardrail's Phase 5). The SOP needs vocabulary for all four.
- **Can a proposal be partially shipped without a planning tree?** Empirically yes (this one was). Should it be allowed? P8 design must answer.
- **Where does "operational reachability" live?** It's not a technical risk, not a constraint, not a phase output. The proposal had no place for "Phase 3.1 needs gitlab.skynet DNS to ship." Maybe a per-phase pre-flight checklist?
- **How are mid-flight scope expansions audited?** §5.0 was added to Phase 5 with no audit subagent re-run. Should P6 re-run on every scope change?

---

## What this case adds beyond 2026-05-04

1. **Long-lived proposal lifecycle** (3+ weeks, 15 merged branches) — the seed case's single-session shape doesn't cover rolling revision, retroactive planning, or supersession chains.
2. **In-section supersession chain** — kaniko→BuildKit→Buildah within one §, with partial-carry-forward of unchanged steps. New SOP vocabulary needed.
3. **Operational/infrastructure dependencies as a first-class concern** — DNS to gitlab.skynet blocked Phase 3.1 for ~3 weeks; not modelable in v1.0 P1.
4. **Empirical evidence the slug convention works *partially*** — branches (worked), phase headers (didn't). Proves P5 must mandate both.
5. **Structural-hygiene gap in P6** — §5.2/§5.3 duplication survived four audit agents and multiple humans. P6 audit categories miss intra-document checks.

---

## Observations

- [observation] [trigger:convention-self-application] The proposal that *invented* the `prop-{slug}/{phase-slug}` convention failed to apply it to its own phase headers — convention adopters are not automatic convention enforcers. The SOP must encode enforcement separately from invention #sop-design
- [observation] [trigger:audit-category-gap] Four parallel audit subagents on 2026-04-14 missed the duplicated §5.2/§5.3. Audit prompts were tuned for cross-document overlap, not intra-document structure. Audit-category breadth matters more than agent count #audit-design
- [observation] [trigger:upstream-vendor-rot] kaniko was archived ~10 months before being proposed in §5.1; nobody checked. Long-lived proposals need periodic upstream-vendor revalidation, not just at authoring time #vendor-risk
- [observation] [trigger:retroactive-planning] Planning tree appeared after ~30% of effort had shipped. The downstream SOP's input contract was met after-the-fact, which means the contract was not enforced — it was reverse-engineered. Real enforcement requires a shipping-threshold gate #sop-design
- [observation] [trigger:supersession-chain] Three identities of one section (kaniko/BuildKit/Buildah) over 4 days, each with its own ADR, but the proposal's main text was patched in place. ADRs capture decisions; proposals need inline chain pointers #supersession
- [observation] [trigger:scope-creep-uncategorized] §5.0 (runner readiness) was added mid-flight with no OQ classification. The SOP needs a "phase-scope-expansion" OQ class so this kind of growth is decided, not absorbed #sop-design

## Relations

- relates_to [[Case Study — Guardrail Proposal Authoring 2026-05-04]]
- relates_to [[Hierarchical Initiative Planning Standard Procedure]]
- relates_to [[ADR-007 Rootless BuildKit Substitutes Kaniko]]
- relates_to [[ADR-009 Userns Buildah Replaces BuildKit]]
- evidence_for [[Research and Proposal Authoring SOP (proposed)]]
- predates [[Guardrail Stack Proposal 2026-05-04]]
- supersession_chain [[CI-CD Pipeline Improvements Proposal §5.1]]
