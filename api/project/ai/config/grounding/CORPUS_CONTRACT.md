# Vendored Grounding-Corpus Contract

**Status:** Contract / specification (no code, no generated artifacts).
**Owner issue:** `prop-grounding-0709` / M1-I1-01 — implements proposal **P1.1**.
**Consumed by:** M1-I1-03 (Tier-0 generator), M1-I1-07 (corpus vendoring + UUID
reconciliation), M1-I2-03 (Iteration-2 grounding-index ingest), M2-I1-01 (corpus-fitness
gold set).
**Governs:** everything under `api/project/ai/config/grounding/corpus/`.

This document is the single authoritative contract for the vendored **`llm-doc`
LLM-readable dashboard corpus** once it lives in-tree. It fixes four things:

1. the **vendor path** and the hands-off rule for it;
2. the **`VENDOR.md` provenance record** that must sit beside the corpus (this contract
   specifies its required fields — M1-I1-07 creates the file);
3. the **expected document shape** of the corpus file (the actual, verified shape — there
   is **no YAML frontmatter**); and
4. the **consumer contract** — what downstream parsers and ingest MAY rely on and what
   they must TOLERATE.

It does **not** vendor the corpus, generate any index, or create `VENDOR.md`; those are
M1-I1-07 and M1-I1-03. This is a documentation artifact only.

---

## 0. Source-of-truth invariant (read this first)

Two in-tree sources cooperate, with a strict division of authority:

| Source | Role | Authority |
| --- | --- | --- |
| **Vendored corpus** (`api/project/ai/config/grounding/corpus/dashboards-reference.md`) | **Content** source-of-truth — Tier-1/Tier-2 prose, visualization lists, fields-of-interest, and the M2 corpus-fitness gold set | Owns *what a dashboard is about* |
| **`config/dashboards/*.yml`** (`api/project/ai/config/dashboards/`) | **UUID keyspace** and the reconciliation cross-check target; also supplies the Tier-0 **capability-area taxonomy** (the file split, per OQ-003) | Owns *which UUIDs exist and how they group into areas* |

Neither is derived from the other. The corpus is joined to the catalog **by UUID**. This
invariant is why M1-I1-07's reconciliation check is **bidirectional** (see §4).

---

## 1. Vendor path and hands-off rule

- **Vendor directory:** `api/project/ai/config/grounding/corpus/`
- **Vendored corpus file:** `api/project/ai/config/grounding/corpus/dashboards-reference.md`
  (a **single markdown file**, not a directory of per-dashboard files).
- **Provenance record:** `api/project/ai/config/grounding/corpus/VENDOR.md`
  (created by M1-I1-07; fields specified in §2).

**Rule — vendored-and-generated, never hand-edited.** Everything under
`api/project/ai/config/grounding/corpus/` is a verbatim snapshot of an upstream artifact
(or a mechanically produced provenance record). It is **never** hand-edited in this repo.
The only sanctioned way to change the corpus file is to re-run the refresh procedure
(M1-I1-07) against a new upstream pin, which re-writes both the corpus file and
`VENDOR.md` together. A local edit is a contract violation and must be caught by the
content-hash check in `VENDOR.md` (§2) and the freshness/reconciliation assertions
(M1-I1-06 / M1-I1-07).

This mirrors the repo's existing `# GENERATED — DO NOT EDIT` discipline for
`tier0.index.yml`: the corpus file is the *vendored* analog of a generated artifact.

---

## 2. `VENDOR.md` provenance record (required fields)

M1-I1-07 creates `api/project/ai/config/grounding/corpus/VENDOR.md`. This contract
requires it to record **at least** the following fields. A dev-fork branch can be
force-pushed, so provenance pins **content, not just a ref**.

| Field | Requirement | Value at contract authoring (2026-07-15) |
| --- | --- | --- |
| **Upstream repo** | The fork the snapshot was taken from | `github.com/mmguero-dev/Malcolm` |
| **Upstream branch** | Branch on that fork | `llm-doc` |
| **Pinned commit SHA** | Full 40-char commit the snapshot was taken at | `c155c6782e792e1ed3b05c78eaecd15678be8744` |
| **Vendored source path** | Path of the file within the upstream repo | `docs/dashboards-reference.md` |
| **Content hash** | Hash of the vendored file bytes, so an upstream rewrite is detected as *changed content* rather than a *missing ref* | **SHA-256** `1dc6843fdca428a65636b0bc26492d2fd8fa3bf26d8177fb3865fb30d59dd33d` (96 262 bytes) |
| **Vendoring date** | Date the snapshot was taken | (set by M1-I1-07) |
| **Vendorer** | Who vendored it | (set by M1-I1-07) |
| **Refresh + reconciliation pointer** | Link to the refresh script/procedure and the UUID-reconciliation check | M1-I1-07 (`tools/refresh_grounding_corpus.py` or equivalent) + this contract §4 |
| **Eventual upstream** | The upstream home / refresh target the pin will migrate to | `cisagov/Malcolm#964` (`llm-doc`) |

**On the two upstreams.** The corpus **currently** lives on the coworker dev fork
`mmguero-dev/Malcolm@llm-doc` (the concrete pin above, verified reachable 2026-07-15 via
`gh --hostname github.com`). `cisagov/Malcolm#964` is the **eventual** upstream home and
the **refresh target**: when `#964` lands, the refresh procedure re-pins `VENDOR.md` to
`cisagov` and the content hash catches any content change across the move. Until then, the
`mmguero-dev` pin is authoritative. (This supersedes the plan's earlier assumption that
`cisagov/Malcolm#964` was the current source.)

**Content-hash rationale.** Pinning the SHA alone is insufficient because the `llm-doc`
branch on a dev fork can be force-pushed, which can make a pinned SHA unreachable or
silently repoint. The content hash gives an **integrity** guarantee independent of git
history: any byte change to the vendored file — whether an upstream rewrite or an
in-repo hand-edit — is detected. The hash above is the expected value for a verbatim
vendoring of the pinned file; M1-I1-07 must confirm its vendored copy matches it.

---

## 3. Expected document shape

Verified against the file at the pin (2026-07-15): `dashboards-reference.md`, 2 959 lines,
96 262 bytes, **85 dashboard entries**. **There is no YAML frontmatter** — the document
opens directly with an H1 title. The stable parsing anchors are the **`### <Title>`
heading** and the **inline `* ID:` bullet**, not frontmatter.

### 3.1 Top-level structure

```
# Malcolm Dashboard Reference              ← H1 title
> one-line purpose blockquote

## Common Fields                           ← NON-ENTRY (skipped by the generator)
## Table of Contents                       ← NON-ENTRY (skipped by the generator)

## General Network Logs                    ← capability group  (##)
### <Title>                                  ← dashboard entry  (###)
### <Title>
...
## Common Protocols                        ← capability group  (##)
### <Title>
...
## ICS/IoT Protocols                       ← capability group  (##)
### <Title>
...
```

- **`# Malcolm Dashboard Reference`** — H1 title, followed by a one-line purpose
  blockquote (`> …`).
- **`## Common Fields`** — a shared field list (`* \`destination.ip\``, …) used across
  nearly all dashboards and *not* repeated in per-entry field lists. **This is not a
  dashboard entry; the generator skips it.**
- **`## Table of Contents`** — anchor links. **Not a dashboard entry; skipped.** Note it
  contains three `###` sub-headings (`### General Network Logs`, `### Common Protocols`,
  `### ICS/IoT Protocols`) that mirror the group names but carry **no `* ID:` bullet** —
  see the skip rule in §4.
- **Three capability groupings**, each an `##` header, in order:
  `## General Network Logs`, `## Common Protocols`, `## ICS/IoT Protocols`. Every
  dashboard entry lives under exactly one of these three.

### 3.2 Per-entry structure

Each dashboard is an `### <Title>` section. A representative entry (verbatim shape):

```
### DNS

* ID: [2cf94cd0-ecab-40a5-95a7-8419f3a39cd9](#/dashboard/2cf94cd0-ecab-40a5-95a7-8419f3a39cd9)

The DNS dashboard provides a comprehensive view of Domain Name System (DNS) activity
observed on the network. It covers query volumes over time, top queried domains, response
codes, query types, and the hosts generating DNS traffic. Analysts use it to detect
DNS-based threats such as data exfiltration via DNS tunneling ...

#### Visualizations

* DNS - Answers
* DNS - Client
* DNS - Log Count Over Time
* (… panel names …)

#### Fields

* `dns.host`
* `event.freq_score_v1`
* `zeek.dns.query`
* (… fields of interest …)

---
```

Field extraction from an entry:

| Schema field | Source in the entry |
| --- | --- |
| `title` | the `### ` heading text |
| `uuid` | parsed from the **first** `* ID: [<uuid>](#/dashboard/<uuid>)` bullet — the UUID is **inline**, lowercase 8-4-4-4-12 hex |
| `pointer` | the GitHub-style `#<slugified-title>` anchor derived from the title (GFM slug algorithm — see §4 tolerance note) |
| `hint` | the **first sentence** of the description paragraph (the prose between the `* ID:` bullet and the first `####` subsection) |
| `fields_of_interest` | the `#### Fields` bullet list (**optional** — one entry has no `#### Fields`; see §4) |

Entries are separated by a `---` horizontal rule.

### 3.3 Tier content split

| Tier | Content | Sourced from |
| --- | --- | --- |
| **Tier-1** (concise, always-loaded nav) | `title` / `uuid` / visualization (panel) list / fields-of-interest | `### <Title>`, inline `* ID:`, `#### Visualizations`, `#### Fields` |
| **Tier-2** (lazy detail) | the description prose (use-cases, interpretation) + the `#### Visualizations` panel names | the description paragraph + `#### Visualizations` |

---

## 4. Consumer contract

Applies to the Tier-0 generator (**M1-I1-03**) and the Iteration-2 grounding-index ingest
(**M1-I2-03**). Counts below are at the current pin.

### 4.1 What consumers MAY rely on

1. **No frontmatter.** The stable anchors are the `### <Title>` heading and the inline
   `* ID:` bullet. Do not parse for YAML frontmatter.
2. **One dashboard entry per `### <Title>`** that carries an inline `* ID:` bullet.
   **85 such entries** at the pin.
3. **UUIDs are inline and unique.** Each entry's UUID appears in the first
   `* ID: [<uuid>](#/dashboard/<uuid>)` bullet under the heading; the 85 UUIDs are
   distinct. This is the join key to `config/dashboards/*.yml`.
4. **Exactly three capability groups**, in order: `## General Network Logs`,
   `## Common Protocols`, `## ICS/IoT Protocols`. Every dashboard entry sits under one of
   them. (These are corpus reading-order groupings, **not** the Tier-0 `area` taxonomy —
   the `area` taxonomy comes from the `config/dashboards/*.yml` file split per OQ-003 and
   is joined by UUID, not by these headers.)
5. **Literal subsection markers.** `#### Visualizations` and `#### Fields` are exact,
   case-sensitive literals. Every entry has a `#### Visualizations` subsection (85/85).
6. **Entry boundaries.** An entry runs from its `### <Title>` heading to the next
   `### `/`## ` heading; a `---` rule closes each entry.

### 4.2 What consumers MUST TOLERATE

1. **`#### Fields` may be absent.** 84 of 85 entries have a `#### Fields` subsection; the
   entry **"Actions and Results"** has none. `fields_of_interest` is therefore
   **optional** — treat a missing `#### Fields` as an empty/absent field list, not an
   error.
2. **`###` headings that are not entries.** The `## Table of Contents` section contains
   three `###` sub-headings mirroring the group names with **no `* ID:` bullet**. Skip
   rule: **skip everything under `## Common Fields` and `## Table of Contents`, and skip
   any `###` section that has no inline `* ID:` bullet.** (Either test alone filters these
   three; apply both for robustness. 88 `###` headings total → 85 entries.)
3. **UUID-keyspace drift (corpus surplus).** The corpus carries **85 UUIDs**; the catalog
   `config/dashboards/*.yml` carries **61 UUIDs** (protocols 36, ics 9, connection_variants
   8 — all `low_priority: true`, files 3, security 3, opensearch 2). The **~24-UUID
   surplus** on the corpus side is region-map / variant entries — including **8 explicit
   "… (region map)"** dashboards (e.g. *Connections - Destination - Originator Bytes
   (region map)*) — that are **not** in the catalog keyspace. Consumers must not treat a
   corpus UUID absent from `config/dashboards/*.yml` (or vice-versa) as a hard failure at
   parse/ingest time. This is precisely why **M1-I1-07's reconciliation is bidirectional
   with a documented exception list** (report orphans on each side + the pin + the
   remediation) rather than a hard stop on the first run.
4. **Slug-sensitive titles.** Some titles contain punctuation that a naive
   space→hyphen replace will mis-slug: `DCE/RPC`, `EtherNet/IP`, `ICS/IoT Security
   Overview`, `S7comm / S7comm Plus`, `Telnet, rlogin and rsh`, `X.509`, `ANSI C12.22`.
   The `pointer` must be produced by the **GitHub-Flavored-Markdown slug algorithm**
   (lowercase; strip punctuation except hyphens; spaces→hyphens; collapse repeats), not a
   naive replacement, so anchors resolve.
5. **Rich description prose.** First sentences may contain inline markdown links and
   parenthetical abbreviations, e.g. `[Domain Name System (DNS)](…)`,
   `domain generation algorithm (DGA)`. The `hint` (first-sentence) extractor must be
   robust to inline links and parentheses — do not naively split on the first `.` or
   strip link syntax blindly.
6. **Duplicate visualization/field labels & count skew.** Panel and field bullet lists
   vary in length; `protocols` alone backs 36 of 61 catalog UUIDs. Consumers should not
   assume a fixed cardinality per entry.

### 4.3 Reconciliation authority (restated)

`config/dashboards/*.yml` is the **UUID keyspace** and reconciliation cross-check; the
vendored corpus is the **content** source-of-truth. M1-I1-07 owns the bidirectional
UUID-reconciliation check and the exception list for the region-map/variant surplus. The
Tier-0 generator (M1-I1-03) joins corpus content to the catalog **by UUID** and derives
`area` from the catalog file split — it does not invent a taxonomy from the corpus's three
reading-order groups.

---

## 5. Cross-references

| Issue | Relationship |
| --- | --- |
| **M1-I1-03** (Tier-0 generator) | Parses the vendored corpus per §3; obeys the consumer contract §4; joins by UUID to `config/dashboards/*.yml` for `area`. |
| **M1-I1-07** (corpus vendoring + reconciliation) | Vendors the file to the path in §1, creates `VENDOR.md` with the fields in §2, and implements the bidirectional UUID reconciliation + exception list per §4. |
| **M1-I2-03** (grounding-index ingest) | Ingests the same vendored corpus as the content source; relies on §4.1 and tolerates §4.2. |
| **M2-I1-01** (corpus-fitness gold set) | Uses the vendored corpus content as the fitness gold set. |
| `api/project/ai/config/dashboards/*.yml` | The UUID keyspace and reconciliation target (§0, §4.3); `_discover_dashboards` glob-and-merge idiom at `catalog.py:42-49`; `low_priority` at `catalog.py:33-34`. |
| Proposal P1.1 | `docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md` (Corpus contract). |
| Execution corrections (2026-07-15, BINDING) | `docs/ai-integration/prop-grounding-0709-grounding-telemetry-fitness/M1-ground/iteration-1-grounding-corpus-and-tier0.md`; supersession `docs/ai-integration/proposals/prop-grounding-0709/supersession-patches.md` Patch 5. |
