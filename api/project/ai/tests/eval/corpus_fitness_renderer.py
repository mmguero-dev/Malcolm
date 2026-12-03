"""Deterministic **format-variant renderer** for the corpus-fitness sweep.

The load-bearing producer for the prop-grounding-0709 M2-I1 "corpus-fitness"
iteration (P3.1): given the vendored ``llm-doc`` dashboard corpus and a
:class:`FormatSpec` (loaded from ``corpus_fitness/formats/<id>.yml``), emit the
**grounding-index Tier-1 (and, optionally, Tier-2) doc shapes** that the N x M
sweep (M2-I1-04) ingests into a grounding index and scores against the
M2-I1-01 gold set. Each format varies *how a dashboard is rendered into an
embedded/BM25-searchable doc*; the sweep measures which shape retrieves best.

Reconciled render target (citation drift, verified 2026-07-15)
--------------------------------------------------------------
The iteration plan cited ``build_dashboard_topics_str`` /
``render_tool_prompt`` (``llm/prompts.py``). ``build_dashboard_topics_str`` was
**removed by M1-I1** (the ``{dashboard_topics}`` prompt substitution is gone)
and ``render_tool_prompt`` now injects the always-loaded Tier-0 block — neither
is the "corpus shape" a format varies. The real target is the Tier-1 doc shape
produced by ``rag.ingest_grounding_corpus`` (``api/project/ai/rag.py``): per
dashboard, ``{"tier":"1", "uuid", "title", "text": <hint>, "keywords":
<fields>}`` (plus an ``embedding`` computed *at ingest time* from
``title + keywords + text``). **That ``{title, text, keywords}`` construction
is what gets embedded + BM25-searched, and therefore what a format varies.**

This renderer produces those doc *shapes* WITHOUT the ``embedding`` field: the
embedding is a pure function of ``title + keywords + text`` and is computed by
the sweep at ingest (see ``formats/README.md`` "embed_text contract"). A
``baseline`` format reproduces today's ``ingest_grounding_corpus`` Tier-1 shape
exactly, so the sweep's baseline cell measures the current corpus.

Import-light (Rec)
------------------
Only stdlib + pyyaml + pydantic v2. Reuses the import-light corpus parser
``project.ai.tools.gen_tier0`` (``_parse_entries`` / ``_first_sentence`` /
``_lead_paragraph``) and a **mirror** of ``rag._parse_visualizations_by_uuid``
(the ``#### Visualizations`` extractor — ``rag.py`` is NOT imported: it pulls
``httpx`` + live connections). No ``langgraph`` / ``flask`` / ``opensearch`` /
``httpx`` import, so the pytest gate collects it without standing up the graph.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

from project.ai.tools.gen_tier0 import (
    _CORPUS_FILE,
    _CORPUS_ID_RE,
    _FIELD_RE,
    _H2_RE,
    _H3_RE,
    _H4_RE,
    _SKIP_GROUPS,
    _first_sentence,
    _lead_paragraph,
    _parse_entries,
    _reduce_links,
)

__all__ = [
    "BASELINE_FORMAT_ID",
    "FORMATS_DIR",
    "FormatSpec",
    "list_formats",
    "load_format",
    "parse_corpus",
    "render_corpus_variant",
]

#: Directory holding the per-format ``<id>.yml`` specs, resolved relative to
#: this file so it works regardless of CWD.
FORMATS_DIR = Path(__file__).resolve().parent / "corpus_fitness" / "formats"

#: The format whose output is byte-for-byte the current
#: ``ingest_grounding_corpus`` Tier-1 shape (the sweep's control cell).
BASELINE_FORMAT_ID = "baseline"


# --------------------------------------------------------------------------
# Format spec
# --------------------------------------------------------------------------


class FormatSpec(BaseModel):
    """One corpus-format variant — the swept axes as config.

    Loaded from ``corpus_fitness/formats/<id>.yml``. ``id`` matches the
    filename stem and is the ``format_id`` the sweep (M2-I1-04) tags its JSONL
    records with (additively, mirroring the ``run_index`` precedent — the
    renderer does NOT touch the shared runner or record).

    Axes (each maps to the Tier-1/Tier-2 embedded-doc shape; see
    ``formats/README.md`` for the curated budget and the spec axes that do NOT
    map to a doc shape post-M1-I2)
    ------------------------------------------------------------------------
    verbosity
        ``terse`` -> ``text`` is the first-sentence hint (today's shape);
        ``verbose`` -> ``text`` is the full lead paragraph.
    fields_of_interest
        ``True`` -> the ``#### Fields`` list is joined into ``keywords``;
        ``False`` -> ``keywords`` omits the fields (empty unless viz is folded
        in).
    viz_panels_in_keywords
        ``True`` -> the ``#### Visualizations`` panel names are folded into
        ``keywords`` (term expansion — the "chunk granularity" axis realized
        for Tier-1; folded into ``keywords`` rather than ``text`` so ``text``
        stays the clean verbosity axis).
    tier_scope
        ``t1`` -> emit only the per-dashboard Tier-1 nav doc; ``t1_t2`` -> also
        emit the per-panel Tier-2 docs (mirrors ``ingest_grounding_corpus``'s
        Tier-2 shape: ``{"tier":"2","uuid","title":<panel>,"text":"<panel>
        (<dashboard>)"}``, no embedding).
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    description: str = ""
    verbosity: Literal["terse", "verbose"] = "terse"
    fields_of_interest: bool = True
    viz_panels_in_keywords: bool = False
    tier_scope: Literal["t1", "t1_t2"] = "t1"


def list_formats() -> list[str]:
    """All format ids (``formats/*.yml`` stems), sorted. New files appear here
    with no code change (mirrors the sharded-glob idiom of the loaders)."""
    return sorted(p.stem for p in FORMATS_DIR.glob("*.yml"))


def load_format(format_id: str) -> FormatSpec:
    """Load + validate ``formats/<format_id>.yml`` into a :class:`FormatSpec`.

    Asserts the in-file ``id`` matches the filename stem (so ``format_id`` is
    unambiguous). Raises ``FileNotFoundError`` for an unknown id and
    ``ValueError`` on an id/filename mismatch.
    """
    path = FORMATS_DIR / f"{format_id}.yml"
    if not path.is_file():
        raise FileNotFoundError(
            f"no such format spec: {path} (known: {list_formats()})"
        )
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    spec = FormatSpec.model_validate(data)
    if spec.id != format_id:
        raise ValueError(
            f"format id mismatch: file {path.name!r} declares id={spec.id!r}"
        )
    return spec


# --------------------------------------------------------------------------
# Corpus parsing (import-light; mirror of rag._parse_visualizations_by_uuid)
# --------------------------------------------------------------------------


def _parse_visualizations_by_uuid(lines: list[str]) -> dict[str, list[str]]:
    """``uuid -> [panel name, ...]`` from each entry's ``#### Visualizations``.

    A byte-faithful mirror of ``rag._parse_visualizations_by_uuid`` (reusing
    the SAME ``gen_tier0`` regexes / skip groups it reuses), so the Tier-2 doc
    set this renderer emits matches ``ingest_grounding_corpus``'s. ``rag.py``
    itself is not imported (it pulls ``httpx`` + connections).
    """
    viz: dict[str, list[str]] = {}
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

        # Collect this ### block up to the next ###/## heading (same bounds as
        # _parse_entries).
        j = i + 1
        block: list[str] = []
        while j < n and not _H3_RE.match(lines[j]) and not _H2_RE.match(lines[j]):
            block.append(lines[j])
            j += 1

        block_text = "\n".join(block)
        id_match = _CORPUS_ID_RE.search(block_text)
        if current_group in _SKIP_GROUPS or id_match is None:
            i = j
            continue

        uuid = id_match.group(1).lower()
        panels: list[str] = []
        in_viz = False
        for ln in block:
            h4 = _H4_RE.match(ln)
            if h4:
                in_viz = h4.group(1).strip() == "Visualizations"
                continue
            if not in_viz:
                continue
            if ln.strip().startswith("---"):
                break
            if not ln.strip():
                continue
            m = _FIELD_RE.match(ln)
            if m:
                panels.append(m.group(1).strip().strip("`").strip())
        viz[uuid] = panels
        i = j

    return viz


def parse_corpus(
    corpus_path: str | Path | None = None,
) -> tuple[list[dict], dict[str, list[str]]]:
    """Parse the vendored corpus once into ``(entries, viz_by_uuid)``.

    ``entries`` is the ``gen_tier0._parse_entries`` output (title / uuid /
    description / fields_of_interest); ``viz_by_uuid`` is the panel map. Feed
    both to :func:`render_corpus_variant`. Defaults to the vendored corpus
    (``gen_tier0._CORPUS_FILE``); hermetic (no network).
    """
    path = Path(corpus_path) if corpus_path else _CORPUS_FILE
    lines = path.read_text(encoding="utf-8").splitlines()
    return _parse_entries(lines), _parse_visualizations_by_uuid(lines)


# --------------------------------------------------------------------------
# Renderer
# --------------------------------------------------------------------------


def _verbose_text(description: str) -> str:
    """The full lead paragraph, links reduced + whitespace collapsed.

    Same preprocessing as ``gen_tier0._first_sentence`` (``_reduce_links`` over
    ``_lead_paragraph``, then whitespace-collapse) *minus* the first-sentence
    cut — so ``verbose`` is a strict superset of the ``terse`` ``text``.
    """
    return " ".join(_reduce_links(_lead_paragraph(description)).split())


def render_corpus_variant(
    entries: list[dict],
    viz_by_uuid: dict[str, list[str]],
    format_spec: FormatSpec,
) -> list[dict]:
    """Render ``entries`` into this format's grounding-doc set.

    Deterministic: a pure function of its inputs (entry order + panel order are
    fixed by the parser), so identical inputs yield an identical list. Emits,
    per entry in corpus order, one Tier-1 doc, then (when
    ``tier_scope == "t1_t2"``) that dashboard's Tier-2 panel docs in panel
    order — the same emission order as ``ingest_grounding_corpus``.

    The Tier-1 doc is ``{"tier":"1", "uuid", "title", "text", "keywords"}``
    with NO ``embedding`` (the sweep computes it from ``title + keywords +
    text`` at ingest). ``BASELINE_FORMAT_ID`` reproduces today's shape exactly.
    """
    docs: list[dict] = []
    for e in entries:
        uuid = e["uuid"]
        title = e["title"]
        fields = e.get("fields_of_interest") or []
        panels = viz_by_uuid.get(uuid, [])
        description = e.get("description") or ""

        if format_spec.verbosity == "verbose":
            text = _verbose_text(description)
        else:
            text = _first_sentence(description)

        kw_parts: list[str] = []
        if format_spec.fields_of_interest:
            kw_parts.append(" ".join(fields))
        if format_spec.viz_panels_in_keywords:
            kw_parts.append(" ".join(panels))
        keywords = " ".join(p for p in kw_parts if p)

        docs.append(
            {
                "tier": "1",
                "uuid": uuid,
                "title": title,
                "text": text,
                "keywords": keywords,
            }
        )

        if format_spec.tier_scope == "t1_t2":
            for panel in panels:
                docs.append(
                    {
                        "tier": "2",
                        "uuid": uuid,
                        "title": panel,
                        "text": f"{panel} ({title})",
                    }
                )

    return docs
