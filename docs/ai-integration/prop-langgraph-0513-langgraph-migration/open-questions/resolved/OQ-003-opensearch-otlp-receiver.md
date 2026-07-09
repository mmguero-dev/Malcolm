---
id: OQ-003
title: Does the OpenSearch version in this compose stack ship an OTLP receiver, or do we need a `_bulk` fallback path?
status: resolved
raised-by: iteration-reviewer (Phase 5, M1-I2 review round 1)
raised-date: 2026-05-20
raised-during: M1-I2 iteration review round 1
owner: rcooley
decider: rcooley
blocks-issues: [M1-I2-05]
blocks-milestones: [M1]
tags: [observability, opensearch, otel, infrastructure]
resolved-date: 2026-05-21
resolution-decided-by: rcooley
superseded-by: null
supersedes: null
---

# OQ-003: Does the OpenSearch version in this compose stack ship an OTLP receiver, or do we need a `_bulk` fallback path?

## Context

M1-I2-05 (OTel SDK + exporter wiring) needs to choose between two implementation paths:

1. **OTLP-receiver path**: configure `OTLPSpanExporter` to send to OpenSearch's native OTLP endpoint.
2. **`_bulk` direct-write path**: write spans directly via OpenSearch's `_bulk` API as indexed documents in `malcolm_ai_traces-*`.

The OpenSearch project added a built-in OTLP receiver in some recent versions, but not all. The choice between paths is a meaningful fork in M1-I2-05 (S estimate → possibly M if the fallback is required). The proposal (`docs/ai-integration/proposals/langgraph-migration-05-13-2026.md:L288-L291`) names `malcolm_ai_traces-*` as the destination index but does not specify the transport.

This blocks M1-I2-05 implementation and is therefore on the M1-graph-substrate critical path.

## Options Considered

- **Option A: OTLP receiver available — use `OTLPSpanExporter` directly.**
  - Pros: standard OTel transport; future-proof; minimal custom code; the exporter handles batching, retries, and compression.
  - Cons: requires the OpenSearch version to ship an OTLP receiver and the receiver to be enabled in the compose config.
- **Option B: `_bulk` direct-write path.**
  - Pros: works against any OpenSearch version; explicit control over the index document shape.
  - Cons: more custom code in `agent/tracing.py`; bypasses the OTel transport conventions; harder to swap to a generic OTel collector later.
- **Option C: Always use `_bulk` regardless of OTLP availability.**
  - Pros: single code path; one less branch to test.
  - Cons: gives up the OTel standard transport even when it's available; harder to integrate with non-OpenSearch observability backends in the future.

## Investigation Log

- 2026-05-20 (iteration-reviewer / M1-I2 round 1): flagged the embedded uncertainty in M1-I2-05; recommended pre-iteration spike OR re-sizing M1-I2-05 to S-M; OR raising as an OQ. Raised as OQ-003.
- 2026-05-21 (rcooley / planning-time spike): executed in-session (no compose stack runtime needed). Findings:
  1. **OpenSearch base version**: `github.inl.gov:SMART/malcolm@5284be80:Dockerfiles/opensearch.Dockerfile:L1` → `FROM opensearchproject/opensearch:3.5.0`. OpenSearch 3.5.0 is well past the 2.16+ baseline where OTLP-receiver support was added upstream.
  2. **Malcolm's OpenSearch plugin set**: `Dockerfiles/opensearch.Dockerfile:L52-L53` removes `opensearch-performance-analyzer` and installs **only** `repository-s3`. No `opensearch-observability`, no `telemetry-otlp-receiver`, no OTel-related plugins are installed. Whatever OTLP-receiver capability upstream OpenSearch 3.5.0 ships is **not enabled in Malcolm's build**.
  3. **Malcolm compose-stack inventory**: `github.inl.gov:SMART/malcolm@5284be80:docker-compose.yml` was scanned for `data prepper`, `otel`, `opentelemetry`, `collector` — **zero matches**. No Data Prepper service, no OTel Collector. None of the OTLP-ingestion sidecars exist in the stack.
  4. **Conclusion**: There is no OTLP receiver anywhere in the Malcolm stack at `5284be80`. The OTLP path (Option A) would require either (a) installing an additional OpenSearch plugin and configuring it, or (b) adding a Data Prepper / OTel Collector container — both of which are out of scope for M1 per the proposal's "What this is not" section.

## Resolution

**Decision:** **Option B — `_bulk` direct-write path.** The OTel SDK writes spans to the `malcolm_ai_traces-*` index via OpenSearch's `_bulk` API. No new compose-stack services are added.

**Rationale:**

- Malcolm's compose stack at `5284be80` has no OTLP-capable service. Installing/configuring one is out of scope for M1 (and arguably out of scope for the entire migration — it would deserve its own proposal).
- The `_bulk` path is well-understood, minimal-dependency, and gives explicit control over the trace document shape (useful for the OpenSearch Dashboards smoke test in M1-I2-05's acceptance criteria).
- Option C (always-`_bulk`) and Option B converge to the same code path under the current finding; recording as Option B because the question was *which path applies given the empirical situation*, and B is the answer.

**Implementation impact on M1-I2-05:**

- Effort: bump from `S` to `M` (per the iteration file's pre-existing annotation: "bumps to M if OQ-003 resolves toward the `_bulk` fallback path").
- Implementation pattern: use `opentelemetry-sdk`'s `BatchSpanProcessor` with a custom `SpanExporter` subclass that translates spans to OpenSearch `_bulk` request bodies. Reference for shape: OpenSearch Observability data-prepper trace schema (use the same field names so future Data Prepper / Collector adoption requires no re-indexing).
- Notes Updated to point at this resolved OQ. Remove the conditional language; the path is now definitive.

**Decided by:** rcooley
**Date:** 2026-05-21
**Impact on issues:** M1-I2-05 description and effort estimate updated; Open Questions field stays linked to this resolved OQ for audit trail.

## Deferral

Not applicable — resolved.
