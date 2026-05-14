# Proposal index

Each subdirectory holds **all artifacts for one investigation** — the research that led to the proposal, the proposal itself, the implementation guide, and any throwaway spike code.

Produced by the [`new-idea-investigation` SOP](../SOP/new-idea-investigation/README.md). Phase 3 produces the proposal, Phase 4 produces the implementation guide, Phase 2 produces the research and any spikes.

## Metadata

```yaml
type: proposal-index
last_updated: 2026-05-08
maintainer: fork maintainers
```

## Structure

```
proposals/
├── README.md                          # this file
└── prop-<slug>/                       # one dir per investigation
    ├── proposal.md                    # Phase 3 output
    ├── implementation.md              # Phase 4 output
    ├── research/                      # Phase 2 output
    │   ├── index.md
    │   └── NN-<topic>.md ...
    └── spikes/                        # optional (Phase 2/3 throwaway code)
        └── <spike-name>/
            ├── README.md
            └── ...
```

## Active proposals

| Slug | Status | Date | Proposal | Implementation |
|---|---|---|---|---|
| _none yet_ | | | | |

## Approved (awaiting / in implementation)

| Slug | Approved | Status | Proposal | Implementation |
|---|---|---|---|---|
| _none yet_ | | | | |

## Done

| Slug | Completed | Proposal | Implementation |
|---|---|---|---|
| _none yet_ | | | |

## Superseded / rejected

| Slug | Date | Replaced by | Note |
|---|---|---|---|
| _none yet_ | | | |

## Status values

- `draft` — Phase 3 in progress, not yet presented at the gate
- `approved` — Phase 3 gate passed; Phase 4 may or may not be done
- `implementing` — Phase 4 done, tasks being executed
- `done` — All implementation tasks complete and validated
- `superseded` — Replaced by a later proposal (link the replacement)
- `rejected` — Reviewed and not adopted; kept for institutional memory
- `parked` — Approved in principle, deferred indefinitely

## Adding a new entry

After Phase 3 produces `prop-<slug>/proposal.md`, add the row to **Active proposals** with status `draft`. After approval, move to **Approved** and update status as the work progresses.
