"""Tier-0 override merge — composes ``tier0.overrides.yml`` over the generated index.

This module is the **load/build-time deep-merge** half of ``prop-grounding-0709``
P1.2 (issue M1-I1-04). It reads two files that live beside it under
``config/grounding/``:

* ``tier0.index.yml`` — the ``# GENERATED — DO NOT EDIT`` navigation index emitted
  by ``tools/gen_tier0.py`` (M1-I1-03). Shape: top-level ``areas:`` mapping
  ``area -> [entry]``; every entry is a ``TIER0_SCHEMA.md`` §1 record and is
  UUID-unique across all areas.
* ``tier0.overrides.yml`` — the **hand-curated** override file (authored alongside
  this module). Two optional top-level keys, ``overrides:`` and ``additions:``.

``load_merged_tier0()`` returns the merged ``{"areas": {area: [entry]}}`` structure
that the prompt injection (M1-I1-05) renders into ``render_tool_prompt``. The
merge mirrors the repo's curated-YAML-over-discovered idiom (``DashboardCatalog``
merges ``profile:`` blocks over discovered ``config/dashboards/*.yml`` entries),
but the composition here is an **explicit per-key** merge — never a bespoke
recursive merger — so generator-owned identity can never be silently overwritten.

Merge contract (pinned in ``TIER0_SCHEMA.md`` §4; asserted by M1-I1-06):

* ``overrides:`` is **UUID-keyed**. For a matched UUID an override **wins** on the
  three grantable keys — ``hint``, ``tier``, ``fields_of_interest`` — only.
  ``fields_of_interest`` is **replaced wholesale** (no element union) for
  determinism. Generator-owned ``title``/``uuid``/``area``/``pointer`` are
  **preserved** and may not be granted (an override carrying one is a hard error).
  An override whose UUID is **absent** from the generated index is a **hard
  error** — overrides never create entries.
* ``additions:`` is **area-keyed** lists of synthetic, docless entries (``uuid``/
  ``pointer`` null/omitted). They are **appended** under their area, creating the
  area if it does not exist — the only sanctioned way to introduce an ``area``
  outside the generated ``{protocols, ics, files, security, overview}`` enum.

Determinism: the returned structure is stably ordered (areas sorted; entries
within an area sorted by ``(title, uuid or "")``, matching the generator) so the
M1-I1-05 prompt-cache is stable.

This module is import-hermetic: it depends only on ``pathlib`` + ``PyYAML`` and
never imports ``project`` — it is safe to import from anywhere on ``PYTHONPATH``.
"""

from __future__ import annotations

from pathlib import Path

import yaml

# --- Paths (resolved from this file; cwd-independent) ------------------------
# .../api/project/ai/config/grounding/tier0.py -> parent == .../grounding
_GROUNDING_DIR = Path(__file__).resolve().parent
_DEFAULT_INDEX_PATH = _GROUNDING_DIR / "tier0.index.yml"
_DEFAULT_OVERRIDES_PATH = _GROUNDING_DIR / "tier0.overrides.yml"

# The three keys an override may replace (TIER0_SCHEMA.md §4.1). Everything else
# on a generated entry — title/uuid/area/pointer — is generator-owned identity.
_GRANTABLE_KEYS = ("hint", "tier", "fields_of_interest")

# Legal top-level keys in tier0.overrides.yml (TIER0_SCHEMA.md §4).
_OVERRIDE_TOP_LEVEL_KEYS = ("overrides", "additions")


class Tier0MergeError(ValueError):
    """A ``tier0.overrides.yml`` merge violated the TIER0_SCHEMA.md §4 contract.

    Raised for: an override keyed by a UUID absent from the generated index; an
    override carrying a non-grantable (generator-owned) key; or a structurally
    malformed override file (wrong top-level keys / wrong value shapes).
    """


def _load_index(index_path: Path) -> dict[str, list[dict]]:
    """Load the generated index into an ``area -> [entry]`` map (copied entries).

    ``yaml.safe_load`` skips the leading ``# GENERATED`` comment automatically.
    Entries are shallow-copied so the merge never mutates a cached load.
    """
    with open(index_path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    areas_raw = data.get("areas") or {}
    if not isinstance(areas_raw, dict):
        raise Tier0MergeError(
            f"{index_path}: top-level 'areas' must be a mapping, got {type(areas_raw).__name__}"
        )
    return {area: [dict(entry) for entry in entries] for area, entries in areas_raw.items()}


def _load_overrides(overrides_path: Path) -> tuple[dict, dict]:
    """Load ``(overrides, additions)`` from the override file.

    A missing file, an empty file, or absent keys all yield empty mappings — the
    override file is optional and may start minimal-but-valid. Unknown top-level
    keys are a hard error (catches e.g. a singular ``override:`` typo).
    """
    if not overrides_path.exists():
        return {}, {}
    with open(overrides_path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise Tier0MergeError(
            f"{overrides_path}: file must be a mapping with 'overrides'/'additions' keys, "
            f"got {type(data).__name__}"
        )
    unknown = set(data) - set(_OVERRIDE_TOP_LEVEL_KEYS)
    if unknown:
        raise Tier0MergeError(
            f"{overrides_path}: unknown top-level key(s) {sorted(unknown)}; "
            f"only {list(_OVERRIDE_TOP_LEVEL_KEYS)} are allowed"
        )
    overrides = data.get("overrides") or {}
    additions = data.get("additions") or {}
    if not isinstance(overrides, dict):
        raise Tier0MergeError(
            f"{overrides_path}: 'overrides' must be a UUID-keyed mapping, "
            f"got {type(overrides).__name__}"
        )
    if not isinstance(additions, dict):
        raise Tier0MergeError(
            f"{overrides_path}: 'additions' must be an area-keyed mapping, "
            f"got {type(additions).__name__}"
        )
    return overrides, additions


def _apply_overrides(areas: dict[str, list[dict]], overrides: dict) -> None:
    """Apply UUID-keyed overrides in place. Override wins on grantable keys only.

    UUIDs are matched case-insensitively (the generator lowercases them). An
    override for an unknown UUID, or one carrying a generator-owned key, is a
    hard error.
    """
    by_uuid: dict[str, dict] = {}
    for entries in areas.values():
        for entry in entries:
            uuid = entry.get("uuid")
            if uuid is not None:
                by_uuid[str(uuid).lower()] = entry

    for raw_uuid, patch in overrides.items():
        uuid = str(raw_uuid).lower()
        entry = by_uuid.get(uuid)
        if entry is None:
            raise Tier0MergeError(
                f"tier0.overrides.yml: override for UUID {raw_uuid!r} which is absent "
                f"from the generated tier0.index.yml — overrides may only refine an "
                f"existing entry (use 'additions:' to introduce a new one)."
            )
        if not isinstance(patch, dict):
            raise Tier0MergeError(
                f"tier0.overrides.yml: override for {raw_uuid!r} must be a mapping of "
                f"grantable keys, got {type(patch).__name__}"
            )
        illegal = set(patch) - set(_GRANTABLE_KEYS)
        if illegal:
            raise Tier0MergeError(
                f"tier0.overrides.yml: override for {raw_uuid!r} may only set "
                f"{list(_GRANTABLE_KEYS)}; generator-owned key(s) {sorted(illegal)} are "
                f"not grantable (fix title/area/pointer upstream in the corpus/keyspace)."
            )
        for key in _GRANTABLE_KEYS:  # explicit per-key merge; absent keys left as generated
            if key in patch:
                entry[key] = patch[key]


def _apply_additions(areas: dict[str, list[dict]], additions: dict) -> None:
    """Append synthetic, docless ``additions:`` entries under their area keys."""
    for area_key, entries in additions.items():
        if entries is None:
            continue
        if not isinstance(entries, list):
            raise Tier0MergeError(
                f"tier0.overrides.yml: additions['{area_key}'] must be a list of entries, "
                f"got {type(entries).__name__}"
            )
        for entry in entries:
            if not isinstance(entry, dict):
                raise Tier0MergeError(
                    f"tier0.overrides.yml: each additions['{area_key}'] entry must be a "
                    f"mapping, got {type(entry).__name__}"
                )
            areas.setdefault(area_key, []).append(dict(entry))


def load_merged_tier0(
    index_path: str | Path | None = None,
    overrides_path: str | Path | None = None,
) -> dict:
    """Return the Tier-0 index deep-merged with its curated overrides.

    Composes ``tier0.overrides.yml`` over the generated ``tier0.index.yml`` per
    ``TIER0_SCHEMA.md`` §4 and returns the same ``{"areas": {area: [entry]}}``
    structure the generator emits — with UUID overrides applied (grantable keys
    only), ``additions:`` appended (synthetic areas present), and a stable order
    (areas sorted; entries sorted by ``(title, uuid or "")``).

    Both paths default to the files beside this module, resolved from ``__file__``
    so the loader works regardless of the caller's cwd. Consumed by M1-I1-05.

    Raises ``Tier0MergeError`` on any §4 violation (unknown-UUID override,
    non-grantable key, malformed override file).
    """
    index_path = Path(index_path) if index_path is not None else _DEFAULT_INDEX_PATH
    overrides_path = (
        Path(overrides_path) if overrides_path is not None else _DEFAULT_OVERRIDES_PATH
    )

    areas = _load_index(index_path)
    overrides, additions = _load_overrides(overrides_path)

    _apply_overrides(areas, overrides)
    _apply_additions(areas, additions)

    # Determinism: entries sorted by (title, uuid or "") within each area; areas
    # sorted alphabetically — mirrors the generator so the prompt-cache is stable.
    for entries in areas.values():
        entries.sort(key=lambda e: (str(e.get("title", "")), str(e.get("uuid") or "")))
    return {"areas": {area: areas[area] for area in sorted(areas)}}
