# Tier-0 Entry Schema & `tier0.overrides.yml` Contract

**Issue:** `prop-grounding-0709` / M1-I1-02 — implements the schema half of proposal `P1.2`.
**Status:** data-contract / documentation artifact. **No parsing or generation code lives here.**

This document pins, in exactly one place, two things:

1. the **per-entry Tier-0 record schema** — the shape every entry in the generated
   `tier0.index.yml` conforms to; and
2. the **`tier0.overrides.yml` override-file contract** — the UUID-keyed deep-merge and the
   `additions:` block that composes over the generated index.

It is the **single seam** between the generator and the override merge:

- **M1-I1-03** (`tools/gen_tier0.py`) parses the vendored corpus and **emits** `tier0.index.yml`
  conforming to the record schema in [§1](#1-per-entry-record-schema).
- **M1-I1-04** (`tier0.overrides.yml` + deep-merge) **merges against** that same schema using the
  contract in [§4](#4-tier0overridesyml-contract).

Neither issue may introduce vocabulary (fields, `area` values, `tier` values, container keys) that
is not defined here. If a change is needed, it is made **here first**, then consumed downstream.

---

## 0. Sources of truth (who owns what)

| Concern | Source of truth | Notes |
| --- | --- | --- |
| Entry **content** (title, description→`hint`, viz/fields) | Vendored corpus `api/project/ai/config/grounding/corpus/dashboards-reference.md` | Single markdown file; `### <Title>` sections with an inline `* ID: [<uuid>]` first bullet (per M1-I1-01). Parsed by M1-I1-03. |
| **UUID keyspace** + **`area` taxonomy** | `api/project/ai/config/dashboards/*.yml` | The YAML **basename IS the area key** (OQ-003). Loaded via the `catalog.py` glob idiom. |
| Corpus↔keyspace **reconciliation** | M1-I1-07 | 85 corpus UUIDs vs 61 keyspace UUIDs; bidirectional check, documented exception list. Out of scope here. |

`area` values and per-area counts in this document are measured against the **61-entry
`config/dashboards/*.yml` keyspace** (the authority for `area`), not the corpus. The join of corpus
entries onto that keyspace is M1-I1-03's job; the drift between the two counts is M1-I1-07's.

---

## 1. Per-entry record schema

Every Tier-0 entry — whether generated (M1-I1-03) or injected via an `additions:` block
(M1-I1-04) — is a mapping with these fields and no others:

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `title` | string | **required** | Human-readable dashboard name. From the corpus `### <Title>` heading. This is the value the router routes **by** (route by name, never by UUID). |
| `uuid` | string | **required** for generated entries; **optional / `null`** for docless `additions:` entries | OpenSearch dashboard UUID, from the corpus inline `* ID:` bullet, and the join key into the `config/dashboards/*.yml` keyspace. **Resolution-only** — carried for deeplink resolution, never surfaced to the router as a route target (preserves the existing `llm/prompts.py` "route by a dashboard name … NOT a UUID" rule). |
| `tier` | integer, `1` or `2` | **required** | Content-tier of the entry (see [§2](#2-tier-content-split)). Keys directly to the corpus Tier-1/Tier-2 content split. |
| `area` | string (enum) | **required** | Capability-area key. Allowed values are the `config/dashboards/*.yml` basenames after the exclusion/fold rule, plus synthetic keys from `additions:` (see [§3](#3-area-enumerated-values--exclusionfold-rule)). |
| `pointer` | string | **required** for generated entries; **optional / `null`** for docless `additions:` entries | Deeplink/anchor **into the corpus** — a GitHub-style `#<slugified-title>` fragment resolving into `grounding/corpus/dashboards-reference.md` (see [§2](#pointer-corpus-anchor)). Like `uuid`, this is resolution/citation only, not a route target. |
| `hint` | string (one line) | **required** | Single-line routing hint — the first sentence of the corpus description paragraph. This is the discriminator the router reads. Compaction of this line is the primary token-budget lever (M1-I1-05 asserts the budget). |
| `fields_of_interest` | list of strings | optional | Notable fields for the dashboard, from the corpus `#### Fields` list. Omit when empty (do not emit an empty list — keeps the generated output minimal and the diff stable). |

### Illustrative single entry (shape only — not the real index)

```yaml
- title: DNS
  uuid: 2cf94cd0-ecab-40a5-95a7-8419f3a39cd9
  tier: 1
  area: protocols
  pointer: "#dns"
  hint: "Zeek DNS query/response logs — resolve names, spot tunneling and NXDOMAIN spikes."
  fields_of_interest: [dns.question.name, dns.answers, source.ip, destination.ip]
```

Notes for consumers:

- **`title`, `uuid`, `area`, `pointer` are generator-owned identity/structure** and are normally
  preserved through the override merge; **`tier`, `hint`, `fields_of_interest` are the fields an
  override may replace** (see [§4](#4-tier0overridesyml-contract)).
- The exact slugifier for `pointer` and the field-order/serialization discipline that makes the
  generated file byte-deterministic are **M1-I1-03's** concern; this schema pins only the
  field set, types, and the *form* of each value.

---

## 2. `tier` content split

`tier` selects how much of the corpus content an entry projects into the **always-loaded** Tier-0
block. Its two values key one-to-one to the corpus content split defined by the M1-I1-01 contract:

- **`tier: 1` — concise (default).** The always-loaded projection: `title`, `uuid`,
  one-line `hint`, and optional `fields_of_interest`. This is what the vast majority of entries
  carry, because Tier-0 is loaded on every request and must stay under budget.
- **`tier: 2` — detail-bearing.** The entry additionally stands in for the corpus Tier-2 detail
  (the full description prose + `#### Visualizations` panel list). Reserved for a small,
  high-value set of entries; **promotion to `tier: 2` is normally a curated override decision**
  (override `tier` wins), not something the generator emits by default.

The schema pins the field's domain (`1` | `2`) and this meaning. The **rendering policy** — exactly
how many characters/tokens a `tier: 1` vs `tier: 2` entry is allowed to spend in the assembled
prompt block — belongs to **M1-I1-05** (prompt injection + `TIER0_TOKEN_BUDGET`). Generators and
mergers must not assume a rendering beyond "tier 2 may render strictly more than tier 1."

### `pointer`: corpus anchor

`pointer` is the stable deeplink from a Tier-0 entry back into the vendored corpus so a consumer can
fetch the Tier-2 detail on demand. Its form is a **GitHub-style heading anchor**:

- value = `#<slugified-title>`, e.g. a corpus section `### DNS` → `pointer: "#dns"`;
  `### Zeek Logs (SSL/TLS)` → `pointer: "#zeek-logs-ssltls"`.
- it resolves **relative to the vendored corpus file**
  `api/project/ai/config/grounding/corpus/dashboards-reference.md`.
- it is **resolution-only** (same rule as `uuid`): it is a citation/deeplink target, never a value
  the router emits as a route.

---

## 3. `area`: enumerated values + exclusion/fold rule

Per **OQ-003** (resolved 2026-07-13): the capability-area taxonomy is **exactly the
`config/dashboards/*.yml` basenames — zero new taxonomy.** The six files present in-repo, with the
entry counts observed by direct count of UUID keys (`2026-07-15`, verified against the working tree):

| Basename (`*.yml`) | Entries | Share | Disposition in Tier-0 |
| --- | ---: | ---: | --- |
| `protocols` | 36 | 59% | **emitted** as area `protocols` |
| `ics` | 9 | 15% | **emitted** as area `ics` |
| `connection_variants` | 8 | 13% | **EXCLUDED** — not emitted (all 8 are `low_priority: true`) |
| `files` | 3 | 5% | **emitted** as area `files` |
| `security` | 3 | 5% | **emitted** as area `security` |
| `opensearch` | 2 | 3% | **FOLDED** into area `overview` (not surfaced as a service-named area) |
| **Total** | **61** | | 53 candidate entries after exclusion (8 dropped) |

### Exclusion / fold rules (authoritative — these drive the always-loaded token budget)

1. **EXCLUDE `connection_variants` entirely.** All 8 entries are `low_priority: true` geo-map /
   sub-view variants of the Connections dashboard — useless as router navigation hints and pure
   token cost in an always-loaded block. `connection_variants` is **not** emitted as a Tier-0
   `area`, and none of its 8 UUIDs appear as Tier-0 entries. (The catalog already tracks these via
   `low_priority_ids` in `catalog.py:L33-L34`; the generator uses that same `low_priority` marker as
   the drop predicate.)

2. **FOLD `opensearch` → `overview`.** The 2 `opensearch.yml` entries are service-named
   "Overview"-class dashboards; surfacing a service-named area (`opensearch`) as a capability area
   would be misleading. Re-home both under a generic area key **`overview`**. This is the **one
   sanctioned rename** of a basename→area mapping; it introduces no new *capability* taxonomy (it
   generalizes a service name), consistent with OQ-003's intent.

3. **`protocols` is unavoidably large (36 of 61 = 59%).** The area layer alone therefore gives
   **weak discrimination** inside `protocols`; per-entry `hint` compaction is expected there.
   The compaction lever and the budget assertion belong to **M1-I1-05**; M1-I1-03 applies rules 1–2
   above. This schema only records that `protocols` is the area where the per-entry `hint` must earn
   its tokens.

### Resulting allowed `area` values

The complete set of legal `area` values in a merged Tier-0 index is:

```
protocols | ics | files | security | overview        # from the *.yml basenames (post-rule)
<synthetic-area-key>                                  # ONLY via tier0.overrides.yml `additions:`
```

`connection_variants` and `opensearch` **must never appear** as `area` values in the emitted index.
Any `area` outside `{protocols, ics, files, security, overview}` is legal **only** if it was
introduced by an `additions:` block (see [§4](#4-tier0overridesyml-contract)).

---

## 4. `tier0.overrides.yml` contract

`tier0.overrides.yml` is a **hand-curated** file (authored by M1-I1-04 — not by this issue and not by
the generator) that **deep-merges over** the generated `tier0.index.yml` at load/build time. It
mirrors the repo's existing **curated-YAML-over-discovered** pattern — the same idea as the
`profile:` blocks curated into `config/dashboards/*.yml` and merged by `DashboardCatalog`
(`catalog.py:L35-L36, L139-L148`) — so its shape stays consistent with the rest of the AI config.

It has exactly two top-level keys, both optional:

```yaml
# tier0.overrides.yml  (hand-authored; NOT generated)

overrides:      # UUID-keyed per-entry overrides — deep-merge, override value WINS
  <uuid>:
    hint: "..."                    # replaces the generated hint
    tier: 2                        # replaces the generated tier
    fields_of_interest: [a, b]     # optional; replaces the generated list wholesale

additions:      # synthetic, docless capability-areas / entries — no backing corpus doc
  <synthetic-area-key>:
    - title: "..."
      hint: "..."
      tier: 1
      # uuid / pointer omitted or null — these entries have no backing dashboard
      fields_of_interest: [...]    # optional
```

### 4.1 `overrides:` — UUID-keyed deep-merge precedence

- **Keying.** Top-level keys under `overrides:` are dashboard **UUIDs** that already exist in the
  generated index. An override whose UUID is absent from the generated index is a **hard error**
  surfaced by the merge (M1-I1-04) — overrides do not create entries (use `additions:` for that).
- **Deep-merge, not replace.** For a matched UUID, each key present in the override **replaces** the
  corresponding key on the generated entry; keys **absent** from the override are **left as
  generated**. There is no per-entry wholesale replacement.
- **Precedence: override WINS.** For the fields an override may set — `hint`, `tier`, and optionally
  `fields_of_interest` — the override value takes precedence over the generated value. This is the
  operative rule the test suite (M1-I1-06) asserts.
- **Generator-owned identity is protected.** `title`, `uuid`, `area`, and `pointer` are structural
  identity emitted by the generator; the override contract does **not** grant these to overrides.
  (If a title/area correction is ever needed it is fixed upstream in the corpus/keyspace, not here —
  keeps the UUID join and the `area` taxonomy single-sourced.)
- **List semantics.** `fields_of_interest`, when present in an override, **replaces** the generated
  list wholesale (no element-wise union). This keeps the merge deterministic and diff-reviewable.

### 4.2 `additions:` — synthetic, docless capability-areas

The `additions:` block injects capability-area hints that have **no backing corpus doc** — the
"agent-skills-subsumed-into-Tier-0" hand hints (e.g. a query-syntax or fields navigation hint the
router benefits from that is not itself a dashboard).

- **Shape.** `additions:` is a mapping of `<synthetic-area-key> → list of entries`, where each entry
  is a [§1](#1-per-entry-record-schema) record. Because these are docless, `uuid` and `pointer` are
  **omitted or `null`**, and `title`/`hint`/`tier` carry the payload. The synthetic `area` key need
  **not** be one of the `*.yml` basenames — this is the **only** sanctioned way to introduce an
  `area` value outside `{protocols, ics, files, security, overview}`.
- **Merge behavior.** `additions:` entries are **appended** into the merged index under their
  synthetic area (creating the area if it does not yet exist). They never collide with a
  UUID-keyed generated entry (docless → no UUID to collide on). The test suite (M1-I1-06) asserts an
  `additions:` area appears in the merged output.

### 4.3 Small worked example

Given a generated entry and this override file:

```yaml
# (generated, in tier0.index.yml — shown for context only)
# areas:
#   protocols:
#     - {title: DNS, uuid: 2cf94cd0-…, tier: 1, area: protocols,
#        pointer: "#dns", hint: "Zeek DNS logs."}

overrides:
  2cf94cd0-ecab-40a5-95a7-8419f3a39cd9:
    hint: "DNS — first stop for tunneling, NXDOMAIN spikes, and DGA beaconing."
    tier: 2

additions:
  query_syntax:
    - title: "OpenSearch query syntax"
      tier: 1
      area: query_syntax
      hint: "Use field:value, AND/OR/NOT, and now-24h style relative times."
```

Merged result: the DNS entry keeps its generated `title`/`uuid`/`area`/`pointer` but takes the
override's `hint` and `tier: 2`; a new docless area `query_syntax` appears carrying the synthetic
"OpenSearch query syntax" entry (no `uuid`, no `pointer`).

---

## 5. The single seam (why this file exists)

```
corpus (dashboards-reference.md) ──parse──▶  M1-I1-03  ──emit──▶  tier0.index.yml
                                                 │                      │
config/dashboards/*.yml (area + UUID keyspace) ──┘                      │
                                                                        ▼
                              tier0.overrides.yml ──▶  M1-I1-04 deep-merge  ──▶  merged Tier-0
                                                                        │                 │
                                                                        ▼                 ▼
                                                             M1-I1-05 injects into    M1-I1-06
                                                             render_tool_prompt       asserts
                                                             under TIER0_TOKEN_BUDGET
```

- **M1-I1-03** emits entries conforming to [§1](#1-per-entry-record-schema), grouped by `area` under
  a top-level `areas:` map, applying the [§3](#3-area-enumerated-values--exclusionfold-rule)
  exclusion/fold rule. Suggested container: `areas: { <area>: [ <entry>, … ] }`, preceded by the
  `# GENERATED — DO NOT EDIT` header. The generated file also carries every entry's `tier`
  (default `1`).
- **M1-I1-04** deep-merges `tier0.overrides.yml` per [§4](#4-tier0overridesyml-contract): UUID
  overrides win on `hint`/`tier`/`fields_of_interest`; `additions:` inject docless synthetic areas.
- **M1-I1-05** renders the merged structure into the prompt (replacing the thin `{dashboard_topics}`
  line on both the context and no-context paths) and asserts `TIER0_TOKEN_BUDGET`; `uuid`/`pointer`
  stay resolution-only.
- **M1-I1-06** asserts generator determinism, the override precedence in [§4.1](#41-overrides--uuid-keyed-deep-merge-precedence),
  the `additions:` behavior in [§4.2](#42-additions--synthetic-docless-capability-areas), and the budget.

Any deviation from the field set, `area` enum, `tier` domain, or override semantics above must be
recorded **in this document first**, so the generator/override seam is never defined in two places.
