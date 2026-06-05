"""Structural tests for the model card YAML catalog (M1-I1-03's deferred test).

Walks ``api/project/ai/config/models/*.yml`` and asserts every card declares
``langchain_provider`` with a value drawn from the canonical
``ALLOWED_LANGCHAIN_PROVIDERS`` tuple (imported from
``project.ai.config.models.catalog`` rather than hardcoded — M1-I1-03 exposed
the constant precisely so this test could pin it).

Also pins the count floor (>=22 cards: 20 Ollama + 2 Anthropic per the
iteration spec; forward-compatible if new providers are added) and a
defensive ``provider``/``langchain_provider`` consistency check.

All tests are ``@pytest.mark.unit`` — pure YAML parsing, no infra deps.
"""
from __future__ import annotations

import glob
import os
import sys

import pytest
import yaml

# Make the ``project.ai.*`` package importable. See test_state_reducers.py.
_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from project.ai.config.models.catalog import (  # noqa: E402
    ALLOWED_LANGCHAIN_PROVIDERS,
)


_MODELS_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "config", "models")
)


def _model_card_paths() -> list[str]:
    return sorted(glob.glob(os.path.join(_MODELS_DIR, "*.yml")))


@pytest.fixture(scope="module")
def model_card_paths() -> list[str]:
    paths = _model_card_paths()
    assert paths, f"no model card YAML files found under {_MODELS_DIR}"
    return paths


# Parametrize over cards at collection time so pytest reports one row per file.
_CARD_PATHS = _model_card_paths()
_CARD_IDS = [os.path.basename(p) for p in _CARD_PATHS]


@pytest.mark.unit
@pytest.mark.parametrize("card_path", _CARD_PATHS, ids=_CARD_IDS)
def test_model_card_parses_as_yaml(card_path):
    """Every card file parses as a YAML mapping."""
    with open(card_path) as f:
        data = yaml.safe_load(f)
    assert isinstance(data, dict), f"{card_path!r} did not parse as a dict"


@pytest.mark.unit
@pytest.mark.parametrize("card_path", _CARD_PATHS, ids=_CARD_IDS)
def test_model_card_declares_langchain_provider(card_path):
    """``langchain_provider`` must be present as a key (value may be null)."""
    with open(card_path) as f:
        data = yaml.safe_load(f) or {}
    assert "langchain_provider" in data, (
        f"{card_path!r} is missing required key 'langchain_provider'. "
        f"M1-I1-03 mandates every card declare this key explicitly; null is "
        f"allowed but a missing key is not."
    )


@pytest.mark.unit
@pytest.mark.parametrize("card_path", _CARD_PATHS, ids=_CARD_IDS)
def test_model_card_langchain_provider_value_is_allowed(card_path):
    """The value must be in ``ALLOWED_LANGCHAIN_PROVIDERS`` (imported from catalog.py)."""
    with open(card_path) as f:
        data = yaml.safe_load(f) or {}
    value = data.get("langchain_provider")
    assert value in ALLOWED_LANGCHAIN_PROVIDERS, (
        f"{card_path!r} has langchain_provider={value!r}; allowed values are "
        f"{ALLOWED_LANGCHAIN_PROVIDERS!r}"
    )


@pytest.mark.unit
@pytest.mark.parametrize("card_path", _CARD_PATHS, ids=_CARD_IDS)
def test_model_card_provider_langchain_provider_consistency(card_path):
    """Defensive cross-check: provider and langchain_provider must be compatible.

    * ``provider: ollama``    -> ``langchain_provider in {langchain_ollama, None}``
    * ``provider: anthropic`` -> ``langchain_provider in {langchain_anthropic, None}``
    * Other providers (openai_compatible, vllm, ...) get a pass through unless
      they ever claim a mismatched native LangChain provider — extend the map
      below when those land.

    ``None`` is always acceptable (the card is any-llm-only).
    """
    with open(card_path) as f:
        data = yaml.safe_load(f) or {}
    provider = data.get("provider")
    langchain_provider = data.get("langchain_provider")

    if langchain_provider is None:
        return  # any-llm-only is always permitted

    compatibility = {
        "ollama": {"langchain_ollama"},
        "anthropic": {"langchain_anthropic"},
        "openai_compatible": {"langchain_openai"},
        "vllm": {"langchain_openai"},
    }
    allowed_for_provider = compatibility.get(provider)
    if allowed_for_provider is None:
        # Unknown provider — don't fail; new providers will add themselves to
        # the map above. The langchain_provider value is already constrained
        # by test_model_card_langchain_provider_value_is_allowed.
        return

    assert langchain_provider in allowed_for_provider, (
        f"{card_path!r} has provider={provider!r} but "
        f"langchain_provider={langchain_provider!r}; for provider={provider!r} "
        f"the only compatible langchain_provider values are "
        f"{allowed_for_provider | {None}!r}"
    )


@pytest.mark.unit
def test_model_card_count_floor(model_card_paths):
    """At least 22 cards exist (20 Ollama + 2 Anthropic per the iteration spec).

    Forward-compatible — more cards is fine; fewer signals a regression.
    """
    assert len(model_card_paths) >= 22, (
        f"expected at least 22 model cards (20 Ollama + 2 Anthropic per spec); "
        f"found {len(model_card_paths)}"
    )


@pytest.mark.unit
def test_model_card_allowed_providers_imported_not_hardcoded():
    """Smoke test: the constant we depend on is what catalog.py exports.

    Pins the relationship between this test file and ``catalog.py`` so a
    future rename / restructure can't silently break the structural test.
    """
    assert None in ALLOWED_LANGCHAIN_PROVIDERS
    assert "langchain_ollama" in ALLOWED_LANGCHAIN_PROVIDERS
    assert "langchain_anthropic" in ALLOWED_LANGCHAIN_PROVIDERS
    assert "langchain_openai" in ALLOWED_LANGCHAIN_PROVIDERS
