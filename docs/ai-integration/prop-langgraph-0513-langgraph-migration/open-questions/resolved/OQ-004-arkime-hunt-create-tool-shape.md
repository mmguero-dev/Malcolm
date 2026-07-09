---
id: OQ-004
title: Does `arkime:hunt_create` exist as a real tool on the Arkime MCP server today, and if so what is its parameter schema?
status: resolved
raised-by: rcooley (M2 Phase 4 planning)
raised-date: 2026-05-21
raised-during: M2 Phase 4 iteration planning (drafting M2-I2-02 destructive-tool manifest)
owner: rcooley
decider: rcooley
blocks-issues: [M2-I2-02]
blocks-milestones: [M2]
tags: [mcp, hitl, manifest]
resolved-date: 2026-05-26
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-004: Does `arkime:hunt_create` exist as a real tool on the Arkime MCP server today, and if so what is its parameter schema?

## Context

Proposal P4.2 (`github.inl.gov:SMART/malcolm@5284be80:docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L368-L375`) names two destructive tools that must gain a `destructive: true` flag in the tool manifest:

1. `arkime:export_pcap` — already present in the current manifest as `arkime:export` (the manifest UI-level tool name differs from the direct-HTTP service-tool name, per the manifest's `service_tool:` mapping convention).
2. `arkime:hunt_create` — at planning time, **not present** in the current manifest (no UI-level entry for hunts). M2-I2-02 needed to know whether the underlying direct-HTTP tool exists, exists upstream-only, or is a placeholder.

## Options Considered

- **Option A: `arkime:hunt_create` already exists as a real direct-HTTP tool in Malcolm.** Manifest amendment is the only work.
- **Option B: Tool exists in Arkime upstream but is not exposed by Malcolm.** M2 must add MCP-server exposure work.
- **Option C: Placeholder.** Drop the entry; file a supersession patch.

## Investigation Log

- 2026-05-21 (rcooley / M2 Phase 4 planning scan): raised as OQ-004; spike deferred.
- 2026-05-26 (rcooley + Explore-agent spike): read-only spike across `api/project/ai/agent/tools.py`, `api/project/ai/mcp/`, `api/project/ai/config/tools/manifest.yml`, and the proposal/audit-report/research-notes corpus. Findings verified by direct `grep` after the agent reported them:
  1. **Tool exists in the direct-HTTP layer** at `github.inl.gov:SMART/malcolm@5284be80:api/project/ai/agent/tools.py:L129-L140` (registration) and `:L350-L364` (request builder). Verified by `grep -n "hunt_create" api/project/ai/agent/tools.py` returning matches at L130, L139, L146, L350.
  2. **Endpoint**: `POST {arkime_url}/api/hunt` (constructed in `_build_arkime_hunt_create`).
  3. **Parameter schema** (from the request-builder body construction):
     - `search_text` (string, required) — text/pattern to search; also used as hunt-name prefix (`f"AI Hunt: {search_text[:50]}"`)
     - `search_type` (string enum: `'ascii'` | `'hex'` | `'regex'`; default `'ascii'`)
     - `expression` (string, optional) — Arkime filter expression; if present, sent as `body["query"] = {"expression": expression}`
     - `src_or_dst` (string enum: `'src'` | `'dst'` | `'either'`; default `'either'`) — sets `body.type`, `body.src`, `body.dst`
     - Hard-coded body fields: `totalSessions: 0`, `size: 10000`, `name: "AI Hunt: {search_text[:50]}"`
  4. **Return shape** (per Arkime upstream): `{ "huntId": "<id>" }` — polled via the sibling `arkime:hunt_status` tool (`tools.py:L142-L151`).
  5. **Manifest currently has 7 entries** (`api/project/ai/config/tools/manifest.yml`): `arkime:open`, `opensearch_dashboards:open`, `opensearch_dashboards:filter`, `netbox:search`, `arkime:export`, `strelka:open`, `unknown`. No hunt-related entry. (Earlier planning-scan said "8 tools" — minor inaccuracy; doesn't affect resolution.)
  6. **Audit-report and research-notes**: no references to `hunt_create` beyond restating the proposal text. Tool is real, documented in the in-fork `/docs/arkime.md` "Hunt" section, and ready for HITL gating.

## Resolution

**Decision:** **Option A — `arkime:hunt_create` exists today as a real direct-HTTP tool. M2-I2-02 is a manifest-only amendment.**

**Rationale:**

- Tool registration, request builder, and the sibling `arkime:hunt_status` polling tool all exist on the stable proposal SHA. No new MCP server work, no new tool implementation.
- The direct-HTTP layer (`agent/tools.py`) is what M2-I1-01 migrates to `@tool` decorators — so `arkime:hunt_create` automatically rides along as one of the 16 tools in that migration.
- The manifest needs **two** changes for the destructive-HITL gating to work: (a) `destructive: true` on the existing `arkime:export` entry; (b) a new `arkime:hunt_create` UI-level entry so the LLM-facing routing vocabulary includes the hunt tool and the SafetyGate can intercept it.

**Implementation impact on M2-I2-02:**

- Effort stays at **S** (1-4 hr) — manifest amendment only.
- The new entry follows the existing manifest pattern (`service_tool:` maps the UI-level name to the direct-HTTP tool name; both are `arkime:hunt_create` here since there's no translator-mediation needed).
- Suggested YAML to add (subject to implementer refinement of `params:` descriptions):

```yaml
arkime:export:
  description: Export PCAP from Arkime
  service_tool: arkime:export_pcap
  translator: arkime_export
  destructive: true               # <-- new line
  params:
    expression: "Arkime expression to match sessions"
    time_from: "Optional start time"
    time_to: "Optional end time"
  example: '{"expression": "ip.src == 10.0.0.1 && protocols == dns"}'

arkime:hunt_create:               # <-- new entry
  description: Create an Arkime hunt to search packet payloads for strings, hex, or regex patterns. High-cost operation.
  service_tool: arkime:hunt_create
  translator: null
  destructive: true
  params:
    search_text: "Text, hex string, or regex pattern to find in packet payloads"
    search_type: "Search format: 'ascii', 'hex', or 'regex'. Default: 'ascii'"
    expression: "Optional Arkime filter expression to scope the hunt (e.g., 'ip.src == 10.0.0.1'). Omit to hunt all sessions."
    src_or_dst: "Which packets to search: 'src', 'dst', or 'either'. Default: 'either'"
  example: '{"search_text": "malware-string", "search_type": "ascii", "expression": "ip.src == 10.0.0.1"}'
```

- The actual manifest path is `api/project/ai/config/tools/manifest.yml` (not `config/tools/manifest.yml` — the iteration file's reference is corrected as part of this resolution; see Cross-cutting fix below).
- Cost-estimate computation for `arkime:hunt_create` (per P4.2): no preceding-step session count is reliably available for a hunt (hunts search payloads, not session metadata), so the cost-estimate emits `null` with `estimate_unavailable: true` until a future proposal adds payload-cost modeling.

**Decided by:** rcooley
**Date:** 2026-05-26
**Impact on issues:** M2-I2-02 description finalized; `[[OQ-004-arkime-hunt-create-tool-shape]]` link in that issue now points to the resolved file. The earlier "if OQ-004 resolves to 'tool does not exist'" fork in M2-I2-02's Notes is no longer reachable and may be pruned during Phase 5 iteration review.

## Cross-cutting fix

While verifying the manifest entry citation, discovered the iteration files reference `config/tools/manifest.yml` and `config/workflows/` — both should be `api/project/ai/config/tools/manifest.yml` and `api/project/ai/config/workflows/`. Corrected in the same change as this resolution.

## Deferral

Not applicable — resolved.
