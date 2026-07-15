#!/usr/bin/env python3
"""Tier-0 index generator (dev-only, build-time).

Parses the vendored ``llm-doc`` dashboard corpus
(``config/grounding/corpus/dashboards-reference.md``) and emits a deterministic
``config/grounding/tier0.index.yml`` conforming to ``TIER0_SCHEMA.md``.

Two *distinct* inputs (never conflated):

1. **Content** — parsed from the vendored markdown corpus: ``title`` (the
   ``### <Title>`` heading), ``uuid`` (the inline ``* ID:`` bullet), ``pointer``
   (the ``## Table of Contents`` anchor for that title), ``hint`` (the first
   sentence of the description), ``fields_of_interest`` (the ``#### Fields``
   list).
2. **Capability-area** — joined to each corpus entry **by UUID** against the
   ``config/dashboards/*.yml`` file split (area = the ``*.yml`` basename). The
   corpus's own ``##`` reading-order groups are NOT used for ``area``.

Area exclusion / fold rule (TIER0_SCHEMA.md §3, applied mechanically per UUID):

* not found in the catalog keyspace          -> SKIP (corpus-only surplus)
* basename ``connection_variants`` OR the
  catalog entry is ``low_priority: true``     -> EXCLUDE
* basename ``opensearch``                     -> area ``overview`` (sanctioned rename)
* otherwise                                   -> area = the basename

Determinism (hard requirement — M1-I1-06 asserts byte-identical regeneration):
areas sorted alphabetically; entries within an area sorted by (title, uuid);
serialized with ``sort_keys=True``, block style, no anchors/aliases, a single
trailing newline, under a ``# GENERATED — DO NOT EDIT`` header carrying the
corpus pin + content SHA for provenance. Run twice -> identical bytes.

Usage (from anywhere; paths resolve relative to this file):

    python api/project/ai/tools/gen_tier0.py
"""

from __future__ import annotations

import glob
import hashlib
import os
import re
from pathlib import Path

import yaml

# --- Paths (resolved from this file; cwd-independent) -----------------------
# .../api/project/ai/tools/gen_tier0.py -> parents[1] == .../ai
_AI_DIR = Path(__file__).resolve().parents[1]
_CONFIG_DIR = _AI_DIR / "config"
_CORPUS_FILE = _CONFIG_DIR / "grounding" / "corpus" / "dashboards-reference.md"
_VENDOR_FILE = _CONFIG_DIR / "grounding" / "corpus" / "VENDOR.md"
_DASHBOARDS_DIR = _CONFIG_DIR / "dashboards"
_OUTPUT_FILE = _CONFIG_DIR / "grounding" / "tier0.index.yml"

# Repo-relative label for the corpus, for the provenance header (stable string).
_CORPUS_REL = "api/project/ai/config/grounding/corpus/dashboards-reference.md"

# --- Regexes ----------------------------------------------------------------
# Inline ``* ID: [<uuid>](#/dashboard/<uuid>)`` bullet — the corpus join key
# (reused from tests/test_grounding_corpus.py; UUID normalised to lowercase).
_CORPUS_ID_RE = re.compile(
    r"^\* ID: \[([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\]",
    re.MULTILINE,
)
# A ``### <Title>`` heading (entry candidate).
_H3_RE = re.compile(r"^### (.+?)\s*$")
# A ``## <Group>`` heading (section boundary).
_H2_RE = re.compile(r"^## (.+?)\s*$")
# A ToC bullet ``* [Title](#anchor)``.
_TOC_LINK_RE = re.compile(r"^\* \[(.+?)\]\((#[^)]+)\)\s*$")
# A ``#### <Subsection>`` heading.
_H4_RE = re.compile(r"^#### (.+?)\s*$")
# A field bullet ``* `field.name` `` (backticks optional).
_FIELD_RE = re.compile(r"^\*\s+(.+?)\s*$")
# Markdown inline link ``[text](url)`` — url may carry one level of nested parens
# (e.g. wikipedia ``Kerberos_(protocol)``); reduced to its ``text``.
_LINK_RE = re.compile(r"\[([^\]]+)\]\((?:[^()]|\([^()]*\))*\)")
# The pinned upstream SHA recorded in VENDOR.md (for the provenance header).
_PIN_RE = re.compile(r"\*\*Pinned commit SHA:\*\*\s*`([0-9a-fA-F]{40})`")

_SKIP_GROUPS = {"Common Fields", "Table of Contents"}


# --- Catalog keyspace (area + low_priority, joined by UUID) ------------------
def _load_catalog() -> dict[str, dict]:
    """UUID -> {'area': <basename>, 'low_priority': bool} from ``*.yml``.

    Direct ``yaml.safe_load`` over ``config/dashboards/*.yml`` (the hermetic
    equivalent of ``catalog._discover_dashboards`` — no ``project`` import), the
    same ``data['dashboards']`` mapping the catalog loads. ``area`` is the file
    basename (without ``.yml``).
    """
    catalog: dict[str, dict] = {}
    for path in sorted(glob.glob(os.path.join(str(_DASHBOARDS_DIR), "*.yml"))):
        basename = os.path.splitext(os.path.basename(path))[0]
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        if not data or "dashboards" not in data:
            continue
        for uuid, entry in data["dashboards"].items():
            catalog[str(uuid).lower()] = {
                "area": basename,
                "low_priority": bool((entry or {}).get("low_priority")),
            }
    return catalog


def _resolve_area(info: dict) -> str | None:
    """Apply the exclusion/fold rule. Returns the area, or None to EXCLUDE."""
    if info["area"] == "connection_variants" or info["low_priority"]:
        return None
    if info["area"] == "opensearch":
        return "overview"
    return info["area"]


# --- Corpus parsing ---------------------------------------------------------
def _slugify_gfm(title: str) -> str:
    """GitHub-Flavored-Markdown heading slug (fallback for titles not in ToC)."""
    s = title.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)  # drop punctuation except word chars/space/hyphen
    s = re.sub(r"\s+", "-", s)      # whitespace runs -> single hyphen
    return s


def _parse_toc(lines: list[str]) -> dict[str, str]:
    """Map ``title -> #anchor`` from the ``## Table of Contents`` section.

    The ToC carries the authoritative GFM anchors (e.g. ``#dcerpc``, ``#x509``,
    ``#ansi-c1222``); prefer them over re-deriving a slug.
    """
    toc: dict[str, str] = {}
    in_toc = False
    for line in lines:
        h2 = _H2_RE.match(line)
        if h2:
            in_toc = h2.group(1).strip() == "Table of Contents"
            continue
        if in_toc:
            m = _TOC_LINK_RE.match(line)
            if m:
                toc[m.group(1).strip()] = m.group(2).strip()
    return toc


def _reduce_links(text: str) -> str:
    """Reduce ``[text](url)`` to ``text`` (so URLs don't confuse sentence split)."""
    return _LINK_RE.sub(lambda m: m.group(1), text)


# A whole-line markdown-emphasis span ``*...*`` (not a ``* `` bullet). Some
# entries open with an italic metadata caption (e.g. BACnet's
# ``*Dashboard for the BACnet ... Protocol*``, IP Connections Tree's
# ``*Trees are Malcolm analytics ...*``) before the real description paragraph.
_EMPHASIS_LINE_RE = re.compile(r"^\*(?!\s).*\*$", re.DOTALL)


def _lead_paragraph(description: str) -> str:
    """The first *prose* paragraph — skipping any leading emphasis-only caption."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", description) if p.strip()]
    for para in paragraphs:
        if _EMPHASIS_LINE_RE.match(para):
            continue  # italic metadata caption, not the description
        return para
    return paragraphs[0] if paragraphs else ""


def _first_sentence(description: str) -> str:
    """First sentence of the description, with markdown links reduced to text.

    Skips a leading emphasis-only caption line, then takes the first sentence of
    the real description paragraph. Links are reduced *before* sentence splitting
    so periods inside URLs (e.g. ``file-scanning.md#...``) can't cause a
    mid-sentence cut. The terminator is a ``.``/``!``/``?`` followed by
    whitespace + a capital/opening-quote/digit, or end-of-text — robust to inline
    links and parenthetical abbreviations like ``Domain Name System (DNS)``.
    """
    text = _reduce_links(_lead_paragraph(description))
    text = " ".join(text.split())  # collapse all whitespace/newlines to single spaces
    m = re.search(r'^(.*?[.!?])(?:\s+[A-Z0-9"\'(\[“]|\s*$)', text)
    return (m.group(1) if m else text).strip()


def _parse_entries(lines: list[str]) -> list[dict]:
    """Every corpus dashboard entry as a dict of raw fields.

    An entry is an ``### <Title>`` section that (a) is not under a skipped group
    (``## Common Fields`` / ``## Table of Contents``) and (b) carries an inline
    ``* ID:`` bullet. Returns dicts with title/uuid/description/fields.
    """
    entries: list[dict] = []
    current_group: str | None = None
    i, n = 0, len(lines)

    while i < n:
        line = lines[i]

        h2 = _H2_RE.match(line)
        if h2:
            current_group = h2.group(1).strip()
            i += 1
            continue

        h3 = _H3_RE.match(line)
        if not h3:
            i += 1
            continue

        # Collect the block: this ### heading up to the next ### / ## heading.
        title = h3.group(1).strip()
        j = i + 1
        block: list[str] = []
        while j < n and not _H3_RE.match(lines[j]) and not _H2_RE.match(lines[j]):
            block.append(lines[j])
            j += 1

        # Skip non-entries: skipped groups, or no inline ``* ID:`` bullet.
        block_text = "\n".join(block)
        id_match = _CORPUS_ID_RE.search(block_text)
        if current_group in _SKIP_GROUPS or id_match is None:
            i = j
            continue

        uuid = id_match.group(1).lower()
        entries.append(
            {
                "title": title,
                "uuid": uuid,
                "description": _extract_description(block, id_match),
                "fields_of_interest": _extract_fields(block),
            }
        )
        i = j

    return entries


def _extract_description(block: list[str], id_match: re.Match) -> str:
    """Prose between the ``* ID:`` bullet and the first ``#### `` subsection."""
    # Find the index of the ``* ID:`` line within the block.
    id_idx = 0
    for idx, ln in enumerate(block):
        if _CORPUS_ID_RE.match(ln):
            id_idx = idx
            break
    desc: list[str] = []
    for ln in block[id_idx + 1:]:
        if _H4_RE.match(ln):
            break
        desc.append(ln)
    return "\n".join(desc).strip()


def _extract_fields(block: list[str]) -> list[str]:
    """The ``#### Fields`` bullet list (backticks stripped); [] when absent."""
    fields: list[str] = []
    in_fields = False
    for ln in block:
        h4 = _H4_RE.match(ln)
        if h4:
            in_fields = h4.group(1).strip() == "Fields"
            continue
        if not in_fields:
            continue
        if ln.strip().startswith("---") or not ln.strip():
            # blank lines are tolerated inside the list; a ``---`` rule ends it.
            if ln.strip().startswith("---"):
                break
            continue
        m = _FIELD_RE.match(ln)
        if m:
            fields.append(m.group(1).strip().strip("`").strip())
    return fields


# --- Assembly + serialization -----------------------------------------------
def build_index() -> tuple[dict, dict]:
    """Return (index_dict, stats) — the ``{'areas': {...}}`` structure + a report."""
    text = _CORPUS_FILE.read_text(encoding="utf-8")
    lines = text.splitlines()

    catalog = _load_catalog()
    toc = _parse_toc(lines)
    raw_entries = _parse_entries(lines)

    areas: dict[str, list[dict]] = {}
    skipped_corpus_only: list[str] = []
    excluded: list[str] = []

    for e in raw_entries:
        info = catalog.get(e["uuid"])
        if info is None:
            skipped_corpus_only.append(f"{e['title']} ({e['uuid']})")
            continue
        area = _resolve_area(info)
        if area is None:
            excluded.append(f"{e['title']} ({e['uuid']}) [{info['area']}]")
            continue

        pointer = toc.get(e["title"]) or ("#" + _slugify_gfm(e["title"]))
        entry: dict = {
            "title": e["title"],
            "uuid": e["uuid"],
            "tier": 1,
            "area": area,
            "pointer": pointer,
            "hint": _first_sentence(e["description"]),
        }
        if e["fields_of_interest"]:
            entry["fields_of_interest"] = e["fields_of_interest"]
        areas.setdefault(area, []).append(entry)

    # Determinism: sort areas (dump also sorts keys) and entries within an area.
    for entries in areas.values():
        entries.sort(key=lambda x: (x["title"], x["uuid"]))

    index = {"areas": {area: areas[area] for area in sorted(areas)}}
    stats = {
        "total": sum(len(v) for v in areas.values()),
        "per_area": {area: len(areas[area]) for area in sorted(areas)},
        "skipped_corpus_only": skipped_corpus_only,
        "excluded": excluded,
        "corpus_entries": len(raw_entries),
    }
    return index, stats


class _Dumper(yaml.SafeDumper):
    """SafeDumper that never emits anchors/aliases (determinism guarantee)."""


_Dumper.ignore_aliases = lambda self, data: True  # type: ignore[assignment]


def _provenance_header() -> str:
    """The ``# GENERATED`` header naming the corpus pin + content SHA."""
    pin = "<unknown>"
    m = _PIN_RE.search(_VENDOR_FILE.read_text(encoding="utf-8"))
    if m:
        pin = m.group(1)
    corpus_sha = hashlib.sha256(_CORPUS_FILE.read_bytes()).hexdigest()
    return (
        "# GENERATED — DO NOT EDIT\n"
        "#\n"
        f"# Regenerate: python api/project/ai/tools/gen_tier0.py\n"
        f"# Source corpus: {_CORPUS_REL}\n"
        f"# Upstream pin:  mmguero-dev/Malcolm@{pin} (see corpus/VENDOR.md)\n"
        f"# Corpus SHA-256: {corpus_sha}\n"
        "#\n"
    )


def render(index: dict) -> str:
    """Serialize the index deterministically (header + block YAML, one trailing \\n)."""
    body = yaml.dump(
        index,
        Dumper=_Dumper,
        default_flow_style=False,
        sort_keys=True,
        allow_unicode=True,
        width=1000,
    )
    if not body.endswith("\n"):
        body += "\n"
    return _provenance_header() + body


def main() -> None:
    index, stats = build_index()
    output = render(index)
    _OUTPUT_FILE.write_text(output, encoding="utf-8")

    print(f"wrote {_OUTPUT_FILE}")
    print(f"corpus entries parsed: {stats['corpus_entries']}")
    print(f"emitted entries:       {stats['total']}")
    print(f"per-area:              {stats['per_area']}")
    print(f"skipped (corpus-only): {len(stats['skipped_corpus_only'])}")
    print(f"excluded (variant/lp): {len(stats['excluded'])}")


if __name__ == "__main__":
    main()
