---
id: OQ-005
title: Should the workflow_executor's `{prev.field}` substitution resolve against the legacy `state.extracted` or the new `state.investigation` (Investigation IR)?
status: resolved
raised-by: rcooley (M2 Phase 4 planning)
raised-date: 2026-05-21
raised-during: M2 Phase 4 iteration planning (drafting M2-I2-05 workflow_executor)
owner: rcooley
decider: rcooley
blocks-issues: [M2-I2-05]
blocks-milestones: [M2]
tags: [langgraph, workflow]
resolved-date: 2026-05-26
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-005: Should the workflow_executor's `{prev.field}` substitution resolve against the legacy `state.extracted` or the new `state.investigation` (Investigation IR)?

## Context

Proposal P5.1 (`github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L402-L407`) commits the workflow runtime executor to two things simultaneously: keep the 5 shipped workflow YAML files unchanged, AND apply the same `{prev.field}` substitution semantics as the legacy `loop.py:259-270`. P5.2 (`L408-L412`) makes `state.investigation` the new canonical store, and proposal §Success-criteria (`L571-L582`) requires the legacy `agent/loop.py` (including its `state.extracted` accumulator) to be deleted at cutover.

The legacy accumulator stores **dotted field names as literal string keys** in a flat dict (`state.extracted["network.community_id"] = [...]`), and the legacy resolver does a single `.get(field, ...)` lookup with no path traversal. The new `state.investigation` is a structured Pydantic accumulator with deep-merge semantics — shape-incompatible with the legacy flat-key lookup.

This blocked M2-I2-05 description finalization.

## Options Considered

- **Option A**: Resolve `{prev.field}` against `state.investigation` directly (requires YAML migration since field paths differ between flat-key and nested-object representations).
- **Option B**: Maintain a parallel `state.extracted` shim populated alongside `state.investigation` (state duplication; contradicts P5.2's "canonical store is `state` + `OpenSearchSaver`" framing).
- **Option C**: Path-rewriting layer at workflow load (mapping table from legacy flat-key paths → IR paths; YAMLs untouched).

## Investigation Log

- 2026-05-21 (rcooley / M2 Phase 4 planning scan): raised after the planning-scan agent reported the flat-key vs. nested-object shape mismatch.
- 2026-05-26 (rcooley + Explore-agent spike): read-only spike across the 5 workflow YAMLs, the legacy resolver and accumulator (`loop.py:L259-L270`, `L316-L345`), the M1-I1-05 schema-design text, and the proposal's Goals/Architecture/Success-criteria sections. Findings verified by direct `grep -n "prev\." api/project/ai/config/workflows/*.yml`:

  Enumeration of every `{prev.*}` token across the 5 workflows (6 references, 3 unique field names):

  | Workflow | Token | Line | Notes |
  |---|---|---|---|
  | `alert_triage.yml` | `{prev.network.community_id}` | 27 | feeds `arkime:list_sessions` step prompt |
  | `alert_triage.yml` | `{prev.source.ip}` | 35 | feeds `netbox:lookup_device` step prompt |
  | `file_investigation.yml` | `{prev.network.community_id}` | 28 | feeds `arkime:list_sessions` step prompt |
  | `investigate_alert.yml` | `{prev.network.community_id}` | 33 | feeds `arkime:list_sessions` step prompt |
  | `investigate_weird.yml` | `{prev.rootId}` | 33 | feeds `opensearch:search` step prompt |
  | `investigate_weird.yml` | `{prev.network.community_id}` | 41 | feeds `arkime:list_sessions` step prompt |
  | `investigate_connection.yml` | — | — | no `{prev.*}` references (single-step workflow) |

  Unique paths: `network.community_id` (×4), `source.ip` (×1), `rootId` (×1).

  Legacy resolver shape (verified at `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/agent/loop.py:L259-L270`): `state.extracted.get(field, f"(no {field} found yet)")` — flat lookup with dotted key as literal string.

  Legacy accumulator shape (verified at `api/project/ai/agent/loop.py:L316-L345`): `state.extracted[field] = sorted(values)` — values stored as sorted lists of strings, keyed by dotted ECS field name.

  M1 schema design (`docs/ai-integration/prop-langgraph-0513-langgraph-migration/M1-graph-substrate/iteration-1-foundation-and-state.md` M1-I1-04 / M1-I1-05): `state.investigation` is a `list[InvestigationDelta]` with deep-merge reducer. **No `state.extracted` shim planned.** Legacy `agent/loop.py` (with its `state.extracted` accumulator) is targeted for deletion at cutover (proposal §Success-criteria L573).

  Proposal P5.1 (L402-L407): commits to "YAML format unchanged" and "same substitution semantics" — does **not** commit to the same state source.

  Cross-reference: all 6 `{prev.*}` paths are ECS-style field names that will naturally exist in extracted data drawn from OpenSearch/Arkime results. None reference fields the new IR cannot carry — but the **storage shape** differs (flat literal-string keys vs. nested object navigation).

## Resolution

**Decision:** **Option C — path-rewriting layer in `agent/workflow_executor.py` at substitution time.**

**Rationale:**

- **Option A is ruled out** by the proposal's explicit "YAML format unchanged" commitment in P5.1 — direct resolution against `state.investigation` would require rewriting every `{prev.<flat-key>}` reference in the 5 YAMLs to a nested IR path.
- **Option B is ruled out** by the proposal's §Success-criteria (L573) requirement that `state.extracted` and the legacy accumulator be removed entirely; a parallel shim contradicts the "canonical store" framing in P5.2.
- **Option C** is small (one mapping table + ~15 LOC of resolver code), preserves YAML unchanged, and keeps the legacy → IR translation explicit and auditable in one location.
- Token diversity is low (3 unique paths) — the mapping table is trivially small and not a maintenance hazard.

**Implementation impact on M2-I2-05:**

- Effort stays at **M** (4-8 hr). The `agent/workflow_executor.py` module adds a small `LEGACY_FIELD_MAPPING` table and a resolver function that navigates `state.investigation` via dotted paths. Skeleton (subject to refinement against the actual `InvestigationDelta` shape from M1-I1-05 — see "Follow-up dependency" below):

```python
# agent/workflow_executor.py

# Maps the workflow-YAML `{prev.<flat-key>}` form to a dotted path
# into state.investigation. The mapping exists because the legacy
# state.extracted dict used dotted field names as literal keys,
# while state.investigation is a structured Pydantic accumulator.
LEGACY_FIELD_MAPPING: dict[str, str] = {
    "network.community_id": "extracted.network.community_id",
    "source.ip":            "extracted.source.ip",
    "rootId":               "extracted.rootId",
    # Add new entries here when workflow YAMLs reference new fields.
}

def _resolve_prev_field(field_name: str, state: AgentState) -> str:
    target_path = LEGACY_FIELD_MAPPING.get(field_name, field_name)
    value = _deep_get(state.investigation, target_path)
    if value is None:
        return f"(no {field_name} found yet)"
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value)
```

- The exact target paths (right-hand side of `LEGACY_FIELD_MAPPING`) depend on the final `InvestigationDelta` shape from M1-I1-05. The skeleton above assumes the IR exposes an `extracted` sub-structure that mirrors the legacy flat-key shape under a structured roof; M1-I1-05 may land a different shape, in which case the right-hand sides are adjusted (left-hand sides — the YAML-facing paths — are immutable).
- **Backwards compatibility**: zero workflow YAML edits required. All 5 shipped workflows run unchanged.
- **Failure semantics preserved**: the resolver returns `f"(no {field_name} found yet)"` on missing data, matching the legacy resolver at L265.
- **List-flattening preserved**: lists are joined with `", "` matching the legacy resolver at L267.

**Follow-up dependency:** When M1-I1-05 finalizes the `InvestigationDelta` shape, the right-hand side of `LEGACY_FIELD_MAPPING` is set. If M1-I1-05's shape places extracted ECS fields somewhere other than the assumed `extracted.<dotted-path>` location, M2-I2-05 implementer should: (a) update the mapping accordingly; (b) verify all 3 unique paths resolve correctly via M2-I2-08's E2E workflow tests (which is already the iteration acceptance gate).

**Decided by:** rcooley
**Date:** 2026-05-26
**Impact on issues:** M2-I2-05 description finalized; `[[OQ-005-prev-field-substitution-source]]` link in that issue now points to this resolved file. The earlier "Hold off finalizing the substitution code path until OQ-005 resolves" note in M2-I2-05's Notes can be removed during Phase 5 iteration review.

## Deferral

Not applicable — resolved.
