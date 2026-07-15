"""Tier-0 acceptance-gate suite (prop-grounding-0709 M1-I1-06).

The consolidated, hermetic guard on **every** Tier-0 artifact produced this
iteration — the executable form of the ``# GENERATED — DO NOT EDIT`` header and
the ``TIER0_SCHEMA.md`` §4 merge contract. If a corpus re-pin, a hand-edit, a
merge-logic change, or a prompt-wiring regression silently drifts any Tier-0
output, one of these assertions goes red.

Artifacts under test (all merged on ``prop-grounding-0709/M1-I1``):

* ``ai/tools/gen_tier0.py``                 (M1-I1-03) — deterministic generator
* ``ai/config/grounding/tier0.index.yml``   (M1-I1-03) — the committed index
* ``ai/config/grounding/tier0.py``          (M1-I1-04/05) — merge + render + budget
* ``ai/llm/prompts.py``                     (M1-I1-05) — Tier-0 block injection

Hermetic by construction: **no LLM, no OpenSearch, no network**. It imports only
the stdlib, PyYAML, and the project modules under test. The two prompt-facing
imports (``tier0`` / ``prompts``) walk ``project.__init__`` — which the
``api/conftest.py`` stub short-circuits off-container — so this collects and runs
host-side under the existing pytest CI exactly like ``test_grounding_corpus.py``.

Coverage (the acceptance gate):
    1. generator determinism (byte-identical regeneration)
    2. committed-index freshness (committed == fresh regen)
    3. override-merge precedence (grantable keys win; identity preserved;
       additions appended; unknown-UUID / non-grantable-key / unknown-top-level
       each a hard error)
    4. token budget (real block under budget; synthetic over-budget raises
       informatively)
    5. Tier-0 block present after the system header on BOTH render paths, with
       the old ``{dashboard_topics}`` line gone
    6. resolution-only (no UUID surfaces in the block)
    7. render cache / byte-stability
"""

from __future__ import annotations

import re

import pytest
import yaml

from project.ai.config.grounding.tier0 import (
    TIER0_TOKEN_BUDGET,
    Tier0BudgetError,
    Tier0MergeError,
    assert_tier0_within_budget,
    count_tokens,
    load_merged_tier0,
    render_tier0_block,
    tier0_block_token_count,
)
from project.ai.llm.prompts import _SYSTEM_HEADER, render_tool_prompt
from project.ai.tools import gen_tier0

# A canonical 8-4-4-4-12 UUID. Used both as a guaranteed-absent override key and
# for the resolution-only scan of the rendered block.
_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
_ABSENT_UUID = "00000000-0000-0000-0000-000000000000"

# The four generator-owned identity keys the merge must always preserve.
_IDENTITY_KEYS = ("title", "uuid", "area", "pointer")


# --- Helpers ----------------------------------------------------------------
def _first_real_entry() -> dict:
    """The first UUID-bearing entry of the real merged index (stable order)."""
    merged = load_merged_tier0()
    for entries in merged["areas"].values():
        for entry in entries:
            if entry.get("uuid"):
                return entry
    raise AssertionError("no UUID-bearing entry found in the generated index")


def _find_by_uuid(merged: dict, uuid: str) -> dict | None:
    """The merged entry whose UUID matches (case-insensitive), or None."""
    for entries in merged["areas"].values():
        for entry in entries:
            if str(entry.get("uuid") or "").lower() == uuid.lower():
                return entry
    return None


def _write_overrides(tmp_path, data: dict):
    """Serialize an override mapping to a tmp ``tier0.overrides.yml`` and return it."""
    path = tmp_path / "tier0.overrides.yml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


# --- Fakes for the render-path invariants -----------------------------------
class _FakeDashboardCatalog:
    """Minimal ``DashboardCatalog`` stand-in — only ``summary()`` is exercised."""

    def summary(self):
        return []


class _FakeCommandCatalog:
    """Minimal ``CommandCatalog`` stand-in for both render paths."""

    def build_tool_list(self, tools, current_tool=None):
        return "  fake_tool — a stand-in tool description"

    def verb_constraints(self):
        return {}


class _FakeUIContext:
    """Minimal UI context: just enough to take the context render path."""

    def __init__(self, current_tool="arkime:open"):
        self.current_tool = current_tool


# ============================================================================
# 1. Generator determinism
# ============================================================================
def test_generator_regeneration_is_byte_identical():
    """Two regenerations from the vendored corpus yield byte-identical output.

    Exercised through the generator's pure ``build_index()`` + ``render()`` (no
    ``main()`` — the committed ``tier0.index.yml`` is never touched).
    """
    first = gen_tier0.render(gen_tier0.build_index()[0])
    second = gen_tier0.render(gen_tier0.build_index()[0])
    assert first == second
    assert first.encode("utf-8") == second.encode("utf-8")


# ============================================================================
# 2. Freshness — the executable form of "# GENERATED — DO NOT EDIT"
# ============================================================================
def test_committed_index_byte_equals_fresh_regeneration():
    """The committed ``tier0.index.yml`` byte-equals a fresh regeneration.

    Catches a hand-edit of the generated file or a stale check-in after a corpus
    re-pin.
    """
    fresh = gen_tier0.render(gen_tier0.build_index()[0])
    committed_text = gen_tier0._OUTPUT_FILE.read_text(encoding="utf-8")
    assert fresh == committed_text, (
        "committed tier0.index.yml differs from a fresh regeneration — it was "
        "hand-edited or the corpus was re-pinned without regenerating. Run: "
        "python api/project/ai/tools/gen_tier0.py"
    )
    assert fresh.encode("utf-8") == gen_tier0._OUTPUT_FILE.read_bytes()


# ============================================================================
# 3. Override-merge precedence (TIER0_SCHEMA.md §4)
# ============================================================================
def test_override_wins_grantable_keys_identity_preserved(tmp_path):
    """An override's hint/tier/fields_of_interest win; identity keys survive."""
    entry = _first_real_entry()
    uuid = entry["uuid"]
    original_identity = {k: entry.get(k) for k in _IDENTITY_KEYS}

    sentinel_hint = "SENTINEL HINT — the override must win over the generated one"
    sentinel_fields = ["sentinel.field.one", "sentinel.field.two"]
    overrides = _write_overrides(
        tmp_path,
        {
            "overrides": {
                uuid: {
                    "hint": sentinel_hint,
                    "tier": 2,  # generator emits tier 1 — 2 proves the override won
                    "fields_of_interest": sentinel_fields,
                }
            }
        },
    )

    merged = load_merged_tier0(overrides_path=overrides)
    found = _find_by_uuid(merged, uuid)
    assert found is not None, f"overridden UUID {uuid} vanished from the merge"

    # Grantable keys: override value wins.
    assert found["hint"] == sentinel_hint
    assert found["tier"] == 2
    assert found["fields_of_interest"] == sentinel_fields

    # Generator-owned identity: preserved byte-for-byte.
    for key, value in original_identity.items():
        assert found[key] == value, f"generator-owned {key!r} was overwritten"


def test_additions_entry_appears_in_merge(tmp_path):
    """An ``additions:`` entry is appended under its (possibly new) area."""
    overrides = _write_overrides(
        tmp_path,
        {
            "additions": {
                "synthetic_nav": [
                    {
                        "title": "Synthetic Nav Entry",
                        "area": "synthetic_nav",
                        "tier": 1,
                        "hint": "A docless synthetic addition for the merge test.",
                    }
                ]
            }
        },
    )

    merged = load_merged_tier0(overrides_path=overrides)
    assert "synthetic_nav" in merged["areas"], "additions area was not created"
    titles = [e.get("title") for e in merged["areas"]["synthetic_nav"]]
    assert "Synthetic Nav Entry" in titles


def test_unknown_uuid_override_is_hard_error(tmp_path):
    """An override keyed by a UUID absent from the index is a hard error."""
    overrides = _write_overrides(
        tmp_path, {"overrides": {_ABSENT_UUID: {"hint": "orphan override"}}}
    )
    with pytest.raises(Tier0MergeError):
        load_merged_tier0(overrides_path=overrides)


def test_non_grantable_key_override_is_hard_error(tmp_path):
    """An override carrying a generator-owned key is a hard error."""
    entry = _first_real_entry()
    overrides = _write_overrides(
        tmp_path, {"overrides": {entry["uuid"]: {"title": "hijacked title"}}}
    )
    with pytest.raises(Tier0MergeError):
        load_merged_tier0(overrides_path=overrides)


def test_unknown_top_level_key_is_hard_error(tmp_path):
    """An unknown top-level key in the override file is a hard error."""
    overrides = _write_overrides(tmp_path, {"bogus_top_level_key": {}})
    with pytest.raises(Tier0MergeError):
        load_merged_tier0(overrides_path=overrides)


# ============================================================================
# 4. Token budget
# ============================================================================
def test_real_block_within_budget():
    """The real rendered Tier-0 block is within ``TIER0_TOKEN_BUDGET``.

    ``assert_tier0_within_budget()`` (default = real block) returns the count and
    does not raise; that count matches ``tier0_block_token_count()``.
    """
    count = tier0_block_token_count()
    assert count <= TIER0_TOKEN_BUDGET, (
        f"real Tier-0 block is {count} tokens, over the {TIER0_TOKEN_BUDGET} "
        f"budget — compact per-entry hints in tier0.py."
    )
    assert assert_tier0_within_budget() == count


def test_synthetic_over_budget_block_raises_informatively():
    """A synthetic over-budget block raises ``Tier0BudgetError`` naming the numbers.

    The message must name the actual count, the budget, and the over-budget delta
    (independent of which tokenizer is active).
    """
    big_block = "overflow " * 40000  # ~360k chars — over budget under any tokenizer
    count = count_tokens(big_block)
    assert count > TIER0_TOKEN_BUDGET, "synthetic block should be over budget"

    with pytest.raises(Tier0BudgetError) as exc_info:
        assert_tier0_within_budget(big_block)

    message = str(exc_info.value)
    assert str(count) in message, "error must name the actual token count"
    assert str(TIER0_TOKEN_BUDGET) in message, "error must name the budget"
    assert str(count - TIER0_TOKEN_BUDGET) in message, "error must name the delta"


# ============================================================================
# 5. Block-present invariants — both render_tool_prompt paths
# ============================================================================
def _assert_block_injected(prompt: str, block: str) -> None:
    assert block in prompt, "Tier-0 block missing from the rendered prompt"
    assert prompt.index(_SYSTEM_HEADER) < prompt.index(block), (
        "Tier-0 block must appear AFTER the system header"
    )
    assert "{dashboard_topics}" not in prompt, "old {dashboard_topics} line survived"
    assert "Available dashboards (for topic" not in prompt, (
        "old 'Available dashboards (for topic' text survived"
    )


def test_block_injected_no_context_path():
    """The no-context (generic) render path injects the Tier-0 block after the header."""
    block = render_tier0_block()
    prompt = render_tool_prompt(_FakeDashboardCatalog(), _FakeCommandCatalog())
    _assert_block_injected(prompt, block)


def test_block_injected_context_path():
    """The context render path injects the Tier-0 block after the header."""
    block = render_tier0_block()
    prompt = render_tool_prompt(
        _FakeDashboardCatalog(),
        _FakeCommandCatalog(),
        ui_context=_FakeUIContext(current_tool="arkime:open"),
        surface_tools=["arkime:open"],
    )
    _assert_block_injected(prompt, block)


# ============================================================================
# 6. Resolution-only — no UUID in the block
# ============================================================================
def test_block_surfaces_no_uuid():
    """The rendered Tier-0 block never surfaces a UUID (resolution-only)."""
    match = _UUID_RE.search(render_tier0_block())
    assert match is None, f"a UUID leaked into the Tier-0 block: {match and match.group(0)}"


# ============================================================================
# 7. Render cache / byte-stability
# ============================================================================
def test_render_block_is_cached_and_byte_stable():
    """``render_tier0_block()`` is byte-stable and module-cached across calls."""
    first = render_tier0_block()
    second = render_tier0_block()
    assert first == second
    assert first is second, "render_tier0_block() should be memoized (prompt-cache)"
