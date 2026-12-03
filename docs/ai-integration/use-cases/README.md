# Use-case index

Discovery-phase artifacts that describe how analysts and operators are
expected to interact with the Malcolm AI integration. Each use case is a
user-facing narrative — what the analyst is trying to accomplish, what
questions they ask, and which existing surfaces should answer them.

Use cases feed the [`proposals/`](../proposals/) pipeline: a use case
identifies *what an analyst wants*; a proposal decides *what we are
going to build*. Sibling docs that go deeper on architecture or model
strategy live one level up in [`docs/ai-integration/`](..).

## Metadata

```yaml
type: use-case-index
last_updated: 2026-05-13
maintainer: rafe-cooley
```

## Document shape

A use case is freeform but should cover:

- **Persona** — who is asking, what they care about
- **System context** — which Malcolm data sources / dashboards / tools
  are in scope, and which are aspirational / in-progress
- **Scenario narrative** — the realistic workflow that motivates the
  questions
- **Example questions** — concrete prompts the analyst would type into
  the AI widget, with notes on what data they need and where they
  should be routed
- **Constraints and non-goals** — what `malcolm-ai` will *not* do for
  this use case (e.g., on-the-fly visualization generation)
- **Open questions** — things that need stakeholder input before this
  use case can be turned into a proposal

## Active use cases

| Slug | Status | Date | Doc |
|---|---|---|---|
| `firmware-cve-graph-investigation` | draft | 2026-05-13 | [doc](./firmware-cve-graph-investigation.md) |

## Lifecycle

- `draft` — initial capture, may be missing details
- `validated` — reviewed with the requesting analyst / stakeholder
- `proposal-spawned` — has produced a `prop-*` under `proposals/`
- `parked` — captured but not actively pursued
