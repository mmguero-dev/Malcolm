# Vendored Grounding Corpus — Provenance Record

**Vendored-and-generated, never hand-edited.** This directory is a verbatim
snapshot of an upstream artifact plus this mechanically maintained provenance
record. Do **not** hand-edit `dashboards-reference.md` or the pin fields below;
the only sanctioned way to change them is to re-run the refresh procedure
(see *Refresh + reconciliation* below), which rewrites the corpus file and the
pin fields together. A local edit is a contract violation caught by the
content-hash check here and by the reconciliation test. See
`api/project/ai/config/grounding/CORPUS_CONTRACT.md` §1–§2.

## Provenance (pin)

<!-- The four value fields below (Pinned commit SHA / Content hash /
     Vendored file size / Vendoring date) are rewritten mechanically by
     tools/refresh_grounding_corpus.py. Keep the exact `- **Key:** `value``
     line shape so the refresh regexes keep matching. -->

- **Upstream repo:** `github.com/mmguero-dev/Malcolm`
- **Upstream branch:** `llm-doc`
- **Pinned commit SHA:** `c155c6782e792e1ed3b05c78eaecd15678be8744`
- **Vendored source path:** `docs/dashboards-reference.md`
- **Content hash (SHA-256):** `1dc6843fdca428a65636b0bc26492d2fd8fa3bf26d8177fb3865fb30d59dd33d`
- **Vendored file size:** `96262` bytes
- **Vendoring date:** `2026-07-15`
- **Vendorer:** `rcooley (via Claude Code, M1-I1-07)`
- **Eventual upstream:** `cisagov/Malcolm#964` (`llm-doc`)

## Why pin content, not just a ref

A dev-fork branch can be force-pushed, which can make a pinned SHA unreachable
or silently repoint. The **content hash** gives an integrity guarantee
independent of git history: any byte change to the vendored file — whether an
upstream rewrite or an in-repo hand-edit — is detected as *changed content*
rather than a *missing ref*. The refresh script recomputes the hash on every
run; the reconciliation test and the freshness check (M1-I1-06) fail if the
committed corpus does not match this record.

## On the two upstreams

The corpus **currently** lives on the coworker dev fork
`mmguero-dev/Malcolm@llm-doc` (the pin above, verified reachable 2026-07-15).
`cisagov/Malcolm#964` is the **eventual** upstream home and the **refresh
target**: when `#964` lands, re-run the refresh with the `cisagov` ref, and the
content hash catches any content change across the move. Until then the
`mmguero-dev` pin is authoritative.

## Refresh + reconciliation

- **Refresh script:** `api/project/ai/tools/refresh_grounding_corpus.py`
  Re-pulls `docs/dashboards-reference.md` at a given `--ref` (default: the
  current pin above), rewrites the four pin fields in this file, and prints a
  diff summary (old→new SHA, byte-size delta, added/removed UUID counts). It is
  a no-op — leaving the working tree clean — when re-run at the current pin.
  Example:
  ```bash
  # refresh at the current pin (no-op if unchanged):
  python api/project/ai/tools/refresh_grounding_corpus.py
  # re-pin to a new upstream commit (e.g. when cisagov/Malcolm#964 lands):
  python api/project/ai/tools/refresh_grounding_corpus.py --ref <new-sha> \
      --repo cisagov/Malcolm
  ```
- **Reconciliation check:** `api/project/ai/tests/test_grounding_corpus.py`
  (runs under the existing pytest CI). Parses the inline `* ID: [<uuid>]`
  UUIDs from this corpus and the `config/dashboards/*.yml` UUID keyspace, then
  asserts **bidirectionally** that every corpus UUID resolves in the catalog and
  vice-versa, minus the documented exception list
  `RECONCILE_EXCEPTIONS.yml`. A genuinely new drift fails loudly with the
  orphan UUIDs on each side, this pin, and the remediation.
- **Contract:** `api/project/ai/config/grounding/CORPUS_CONTRACT.md` (§4 —
  consumer contract and reconciliation authority).

## Corpus shape (at this pin)

- 2 959 lines, 96 262 bytes, **85 dashboard entries** (88 `###` headings; 3 are
  `## Table of Contents` sub-headings the generator skips — they carry no inline
  `* ID:` bullet). No YAML frontmatter; the stable anchors are the
  `### <Title>` heading and the inline `* ID: [<uuid>]` bullet.
- Reconciliation against the 61-UUID catalog keyspace surfaces the expected
  85-vs-61 drift: 26 corpus-only + 2 catalog-only orphans, all documented in
  `RECONCILE_EXCEPTIONS.yml`.
