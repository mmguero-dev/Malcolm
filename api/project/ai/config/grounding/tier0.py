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

import functools
import math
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


@functools.lru_cache(maxsize=1)
def fields_by_uuid() -> dict:
    """Map every dashboard UUID to its ``fields_of_interest``.

    The same merged Tier-0 data the routing prompt renders, keyed for the
    filter path: given the dashboard a request resolved to, what are its real
    field names? Used to snap (or drop) LLM-authored filter fields — see
    :func:`project.ai.field_mappings.canonicalize_filters`.

    Local and synchronous on purpose. The equivalent list is also reachable
    through Tier-1 retrieval, but validating an already-built filter must not
    depend on a network hop being available; the retrieval hop's job is to
    tell the model the fields BEFORE it writes them, not to police them after.

    Cached like :func:`render_tier0_block` — the merged YAML is static per
    process.
    """
    merged = load_merged_tier0()
    out: dict[str, list[str]] = {}
    for entries in merged.get("areas", {}).values():
        for entry in entries:
            uuid = entry.get("uuid")
            if uuid:
                out[str(uuid)] = list(entry.get("fields_of_interest") or [])
    return out


# --- Tier-0 nav-block rendering + token budget (M1-I1-05) --------------------
# The merged Tier-0 index is rendered into an always-loaded, area-grouped nav
# block that ``project.ai.llm.prompts.render_tool_prompt`` prepends to EVERY
# routing prompt (both the context and no-context paths), superseding the thin
# ``{dashboard_topics}`` line. Because the block is static and request-independent
# it is rendered ONCE and cached at module level (a prompt-cache): the loader
# re-reads and re-merges the YAML on every call, so caching also avoids that cost
# per request while keeping the rendered string byte-stable.

# The always-loaded block is a fixed tax on the model's context window, so it is
# budgeted at 2000 tokens ≈ 12% of the 16k-token context window of the default
# model (``phi4-q4_K_M``) — leaving headroom for the per-surface tool list, the
# UI/context block, pre-extracted artifacts, and generation. Enforced at
# build/CI time via ``assert_tier0_within_budget()``; the real merged block is
# asserted under this constant by M1-I1-06.
TIER0_TOKEN_BUDGET = 2000

# Per-entry hints are compacted to this many characters (word-boundary aware) so
# the full 51-entry block fits the budget. Measured on the real merged block: a
# full-hint render is ~2180 tokens (OVER budget), while ~100-char hints render at
# ~1440 tokens (char/4 heuristic) with comfortable headroom — so per-entry hints
# are kept on every area (no need to drop hints for the largest ``protocols``
# area). This is the proposal's "area headers always, per-entry hints compacted"
# budget lever; truncation is deterministic so the cached block stays stable.
_HINT_MAX_CHARS = 100

_BLOCK_HEADER = (
    "Malcolm dashboards by capability area (route by dashboard NAME — never a UUID):"
)


class Tier0BudgetError(ValueError):
    """The always-loaded Tier-0 nav block exceeds ``TIER0_TOKEN_BUDGET``.

    Raised by ``assert_tier0_within_budget`` with an informative message — the
    actual token count, the budget, the over-budget delta, and the tokenizer
    used — so a build/CI failure names the remedy (compact the block) rather than
    reporting a bare size.
    """


def _make_token_counter() -> tuple:
    """Return ``(count_fn, label)`` for the active tokenizer.

    Prefer ``tiktoken``'s ``cl100k_base`` encoding **only if tiktoken is already
    importable** in this environment; otherwise fall back to a conservative
    ``ceil(len(text) / 4)`` character heuristic. tiktoken is intentionally NOT a
    production dependency of the api image, so the char heuristic is the path
    production actually takes today — the budget is validated against it.
    """
    try:  # pragma: no cover - depends on whether tiktoken is installed
        import tiktoken

        _enc = tiktoken.get_encoding("cl100k_base")
        return (lambda text: len(_enc.encode(text))), "tiktoken:cl100k_base"
    except Exception:
        return (lambda text: math.ceil(len(text) / 4)), "char-heuristic:ceil(len/4)"


_count_tokens, TIER0_TOKENIZER = _make_token_counter()


def count_tokens(text: str) -> int:
    """Token count for ``text`` under the active tokenizer (``TIER0_TOKENIZER``)."""
    return _count_tokens(text)


def _short_hint(hint: str | None, limit: int = _HINT_MAX_CHARS) -> str:
    """Collapse whitespace and truncate ``hint`` to ``limit`` chars on a word
    boundary, appending an ellipsis when cut. An empty/absent hint yields ``""``.
    Pure function of its input, so the rendered block stays deterministic.
    """
    text = " ".join((hint or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    space = cut.rfind(" ")
    if space > limit // 2:
        cut = cut[:space]
    return cut.rstrip(" ,.;:—-") + "…"


def _render_tier0_block() -> str:
    """Render the merged Tier-0 index into the area-grouped nav block (uncached).

    One ``## <area>`` header per capability area (loader-sorted, stable), then one
    line per entry as ``- <dashboard name> — <short hint>``. UUIDs and pointers
    are NEVER surfaced (resolution-only per ``TIER0_SCHEMA.md``); entries whose
    hint is absent render as a bare name, and ``additions:`` entries (null
    uuid/pointer) are tolerated because only ``title``/``hint`` are read.
    """
    merged = load_merged_tier0()
    areas = merged["areas"]  # already area-sorted; entries stably ordered
    lines: list[str] = [_BLOCK_HEADER, ""]
    for area in areas:
        lines.append(f"## {area}")
        for entry in areas[area]:
            title = str(entry.get("title", "")).strip()
            hint = _short_hint(entry.get("hint"))
            lines.append(f"- {title} — {hint}" if hint else f"- {title}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


_RENDERED_BLOCK: str | None = None


def render_tier0_block() -> str:
    """Return the always-loaded Tier-0 nav block, rendered once and cached.

    The block is static and request-independent (a prompt-cache): the first call
    renders and memoizes it at module level; every later call returns the cached
    string. ``render_tool_prompt`` injects the return immediately after
    ``_SYSTEM_HEADER`` on both the context and no-context paths.
    """
    global _RENDERED_BLOCK
    if _RENDERED_BLOCK is None:
        _RENDERED_BLOCK = _render_tier0_block()
    return _RENDERED_BLOCK


def tier0_block_token_count() -> int:
    """Token count of the rendered Tier-0 block under the active tokenizer."""
    return count_tokens(render_tier0_block())


def assert_tier0_within_budget(text: str | None = None) -> int:
    """Assert the Tier-0 nav block fits ``TIER0_TOKEN_BUDGET``; return its count.

    With no argument this checks the real rendered block — the build/CI guard on
    the always-loaded prompt tax. A ``text`` may be passed to check an arbitrary
    block (M1-I1-06 uses this to feed a synthetic over-budget block). Raises
    ``Tier0BudgetError`` — carrying the actual count, the budget, the delta, and
    the tokenizer — when the block is over budget.
    """
    block = render_tier0_block() if text is None else text
    count = count_tokens(block)
    if count > TIER0_TOKEN_BUDGET:
        raise Tier0BudgetError(
            f"Tier-0 nav block is {count} tokens, over the TIER0_TOKEN_BUDGET of "
            f"{TIER0_TOKEN_BUDGET} by {count - TIER0_TOKEN_BUDGET} "
            f"(tokenizer={TIER0_TOKENIZER}). This block is prepended to EVERY "
            f"routing prompt — compact it (shorten per-entry hints, or drop hints "
            f"for the largest area and keep the area header + names only)."
        )
    return count
