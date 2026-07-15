"""Bidirectional UUID reconciliation: vendored corpus vs dashboard catalog.

Guards the vendored ``llm-doc`` grounding corpus
(``config/grounding/corpus/dashboards-reference.md``) against the dashboard
UUID keyspace (``config/dashboards/*.yml``). Per CORPUS_CONTRACT.md §0/§4 the
two sources cooperate with a strict division of authority — the corpus owns
*content*, the catalog owns the *UUID keyspace* — and neither is derived from
the other. So the check is **bidirectional**: every corpus UUID must resolve in
the catalog and vice-versa, MINUS a committed, documented exception list
(``RECONCILE_EXCEPTIONS.yml``) that absorbs the expected 85-vs-61 drift.

Hermetic: reads local files only (no network, no ``project`` bootstrap). The
catalog is parsed by direct ``yaml.safe_load`` of the ``*.yml`` files — the
same ``data['dashboards']`` mapping ``catalog.py`` loads — rather than by
importing the catalog machinery, so the test collects without the Flask/OpenSearch
runtime (see ``api/conftest.py``).
"""

from __future__ import annotations

import glob
import os
import re
from pathlib import Path

import pytest
import yaml

# --- Paths (resolved from this file, cwd-independent) -----------------------
# .../api/project/ai/tests/test_grounding_corpus.py -> parents[1] == .../ai
_AI_DIR = Path(__file__).resolve().parents[1]
_CONFIG_DIR = _AI_DIR / "config"
_CORPUS_FILE = _CONFIG_DIR / "grounding" / "corpus" / "dashboards-reference.md"
_VENDOR_FILE = _CONFIG_DIR / "grounding" / "corpus" / "VENDOR.md"
_EXCEPTIONS_FILE = _CONFIG_DIR / "grounding" / "corpus" / "RECONCILE_EXCEPTIONS.yml"
_DASHBOARDS_DIR = _CONFIG_DIR / "dashboards"

# Inline ``* ID: [<uuid>](#/dashboard/<uuid>)`` bullet — the corpus join key
# (CORPUS_CONTRACT.md §3.2, §4.1.3). Anchored at line start; UUID is the first
# capture. Case-insensitive hex; UUIDs are normalised to lowercase downstream.
_CORPUS_ID_RE = re.compile(
    r"^\* ID: \[([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\]",
    re.MULTILINE,
)
_PIN_RE = re.compile(r"\*\*Pinned commit SHA:\*\*\s*`([0-9a-fA-F]{40})`")


def _corpus_uuids() -> set[str]:
    """Every inline ``* ID:`` UUID in the vendored corpus, lowercased."""
    text = _CORPUS_FILE.read_text(encoding="utf-8")
    return {m.group(1).lower() for m in _CORPUS_ID_RE.finditer(text)}


def _catalog_uuids() -> set[str]:
    """The ``config/dashboards/*.yml`` UUID keyspace (``data['dashboards']`` keys).

    Direct yaml load — the hermetic equivalent of ``catalog._discover_dashboards``
    without importing the ``project`` package.
    """
    uuids: set[str] = set()
    for path in sorted(glob.glob(os.path.join(str(_DASHBOARDS_DIR), "*.yml"))):
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        if not data or "dashboards" not in data:
            continue
        for uuid in data["dashboards"]:
            uuids.add(str(uuid).lower())
    return uuids


def _exceptions() -> tuple[set[str], set[str]]:
    """(corpus_only, catalog_only) exempted UUID sets from the exception list."""
    with open(_EXCEPTIONS_FILE, encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}

    def _ids(key: str) -> set[str]:
        return {
            str(entry["uuid"]).lower()
            for entry in (data.get(key) or [])
            if entry and entry.get("uuid")
        }

    return _ids("corpus_only"), _ids("catalog_only")


def _pin() -> str:
    """The pinned upstream SHA recorded in VENDOR.md (for failure messages)."""
    try:
        m = _PIN_RE.search(_VENDOR_FILE.read_text(encoding="utf-8"))
        return m.group(1) if m else "<unknown — VENDOR.md unparsable>"
    except OSError:
        return "<unknown — VENDOR.md missing>"


# --- Sanity fixtures: the parsers actually see the sources ------------------

def test_corpus_file_present_and_parsed():
    """The vendored corpus exists and yields the expected UUID count at the pin."""
    assert _CORPUS_FILE.is_file(), f"vendored corpus missing at {_CORPUS_FILE}"
    corpus = _corpus_uuids()
    # 85 inline * ID: entries at pin c155c678 (CORPUS_CONTRACT.md §3, §4.1.2).
    assert len(corpus) == 85, (
        f"expected 85 corpus UUIDs at the pin, parsed {len(corpus)}. If the "
        f"corpus was re-pinned, update this count and re-derive "
        f"RECONCILE_EXCEPTIONS.yml from a fresh reconciliation run."
    )


def test_catalog_keyspace_present_and_parsed():
    """The catalog keyspace loads and is non-empty."""
    catalog = _catalog_uuids()
    assert catalog, f"no dashboard UUIDs parsed from {_DASHBOARDS_DIR}/*.yml"
    assert len(catalog) == 61, (
        f"expected 61 catalog UUIDs, parsed {len(catalog)}. If the catalog "
        f"changed, re-derive RECONCILE_EXCEPTIONS.yml from a fresh run."
    )


# --- The bidirectional reconciliation ---------------------------------------

def test_uuid_reconciliation_bidirectional():
    """corpus↔catalog UUID sets are equal, minus the documented exceptions."""
    corpus = _corpus_uuids()
    catalog = _catalog_uuids()
    corpus_exc, catalog_exc = _exceptions()

    corpus_only = (corpus - catalog) - corpus_exc
    catalog_only = (catalog - corpus) - catalog_exc

    if corpus_only or catalog_only:
        pin = _pin()
        lines = [
            "",
            "UUID reconciliation FAILED — new drift between the vendored corpus "
            "and the dashboard catalog.",
            f"  vendored pin (VENDOR.md): {pin}",
            f"  corpus file:  {_CORPUS_FILE}",
            f"  catalog dir:  {_DASHBOARDS_DIR}/*.yml",
            f"  exceptions:   {_EXCEPTIONS_FILE}",
            "",
            f"  corpus-only orphans (in corpus, not in catalog, not excepted): "
            f"{len(corpus_only)}",
        ]
        for u in sorted(corpus_only):
            lines.append(f"    - {u}")
        lines.append(
            f"  catalog-only orphans (in catalog, not in corpus, not excepted): "
            f"{len(catalog_only)}"
        )
        for u in sorted(catalog_only):
            lines.append(f"    - {u}")
        lines += [
            "",
            "  Remediation (pick one per orphan):",
            "    * corpus-only: re-pin the corpus (VENDOR.md), OR add the "
            "dashboard to config/dashboards/*.yml, OR add a labelled entry to "
            "RECONCILE_EXCEPTIONS.yml:corpus_only.",
            "    * catalog-only: re-pin the corpus, OR remove/relocate the "
            "catalog UUID, OR add a labelled entry to "
            "RECONCILE_EXCEPTIONS.yml:catalog_only.",
            "  Do not blindly add exceptions — a genuinely new drift usually "
            "means the corpus and catalog have diverged and need a re-pin.",
        ]
        pytest.fail("\n".join(lines))


def test_exceptions_are_live_not_stale():
    """Every exempted UUID is an actual current orphan on its declared side.

    Stops the exception list from silently rotting: if a re-pin removes an
    orphan, its exception must be removed too (otherwise it masks nothing and
    misleads the next reader).
    """
    corpus = _corpus_uuids()
    catalog = _catalog_uuids()
    corpus_exc, catalog_exc = _exceptions()

    stale_corpus = sorted(corpus_exc - (corpus - catalog))
    stale_catalog = sorted(catalog_exc - (catalog - corpus))

    assert not stale_corpus and not stale_catalog, (
        "RECONCILE_EXCEPTIONS.yml has stale entries no longer orphaned "
        "(remove them):\n"
        f"  stale corpus_only: {stale_corpus}\n"
        f"  stale catalog_only: {stale_catalog}"
    )
