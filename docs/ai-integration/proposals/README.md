# Proposal index

Each proposal here is the canonical artifact for one investigation. Each large proposal also has a companion folder `prop-<slug>/` containing the prior-art summary, research notes, audit report, and supersession patches.

Produced by the [`research-and-proposal-authoring` SOP](../sops/research-and-proposal-authoring/Standard%20Procedure.md) (v1.2 vendored from the AIGENTIC hub). The SOP's 9 phases turn an idea into a stable, audit-passed proposal that can be handed off to the `hierarchical-initiative-planning` SOP for milestone decomposition. See [`SLUGS.md`](SLUGS.md) for the slug registry.

## Metadata

```yaml
type: proposal-index
last_updated: 2026-06-10
maintainer: fork maintainers
```

## Structure

```
proposals/
├── README.md                          # this file
├── SLUGS.md                           # slug registry
├── <proposal-slug>-<date>.md          # the canonical proposal artifact
└── prop-<slug>/                       # companion folder for large proposals
    ├── research-notes/                # Phase 2/4 outputs
    │   ├── 00-scope-statement.md
    │   ├── 01-prior-art-summary.md
    │   └── NN-<topic>.md ...
    ├── audit-report.md                # Phase 6 overlap audit
    ├── supersession-patches.md        # Phase 7 deliverable
    └── spikes/                        # optional throwaway code
        └── <spike-name>/
```

## Active proposals

| Slug | Status | Date | Proposal | Companion |
|---|---|---|---|---|
| `prop-langgraph-0513` | implementing | 2026-05-13 | [`langgraph-migration-05-13-2026.md`](langgraph-migration-05-13-2026.md) | [`prop-langgraph-0513/`](prop-langgraph-0513/) |
| `prop-dspy-route-0709` | stable | 2026-07-09 | [`dspy-optimized-routing-07-09-2026.md`](dspy-optimized-routing-07-09-2026.md) | [`prop-dspy-route-0709/`](prop-dspy-route-0709/) |
| `prop-grounding-0709` | stable | 2026-07-09 | [`grounding-telemetry-fitness-07-09-2026.md`](grounding-telemetry-fitness-07-09-2026.md) | [`prop-grounding-0709/`](prop-grounding-0709/) |

## Approved (awaiting / in implementation)

| Slug | Approved | Status | Proposal | Companion |
|---|---|---|---|---|
| _none yet_ | | | | |

## Done

| Slug | Completed | Proposal | Companion |
|---|---|---|---|
| _none yet_ | | | |

## Superseded / rejected

| Slug | Date | Replaced by | Note |
|---|---|---|---|
| _none yet_ | | | |

## Status values

- `draft` — Phase 5 in progress, not yet stabilized
- `stable` — Phase 8 stability declared; ready for downstream planning SOP
- `implementing` — handed off to `hierarchical-initiative-planning`; milestones executing
- `done` — All milestones complete and validated
- `superseded` — Replaced by a later proposal (link the replacement)
- `rejected` — Reviewed and not adopted; kept for institutional memory
- `parked` — Approved in principle, deferred indefinitely

## Adding a new entry

After Phase 5 of `research-and-proposal-authoring` produces `<slug>-<date>.md` and (for large proposals) the `prop-<slug>/` companion, add the row to **Active proposals** with status `draft`. After Phase 8 stabilization, flip status to `stable`. When handed off to `hierarchical-initiative-planning`, move to **Approved** with status `implementing`, then **Done** when the planning tree reports milestone completion.
