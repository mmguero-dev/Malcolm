"""Quant metadata on model cards + the Q5_K_M sweep dimension (M2-I2-02).

Covers three surfaces, all hermetically — no Ollama, no network:

1. ``ModelDef``'s additive ``quant_tier``/``params_B``/``size_GB`` fields and
   ``ModelCatalog._validate_quant_metadata``. The load-bearing property is
   **backward compatibility**: the 25 cards that declare none of these must
   load exactly as they did before the fields existed.
2. The pure tag-derivation helpers in ``catalog.py``.
3. ``project.ai.tests.quant_metadata`` — the live ``/api/show`` + ``/api/tags``
   authoring helper, exercised through its injection seams.

Plus the coherence pins that keep the quant vocabulary from drifting across
``catalog.ALLOWED_QUANT_TIERS`` / ``benchmark_report.QUANT_ORDER`` /
``benchmark_models.QUANT_MODELS`` / the cards themselves.
"""
from __future__ import annotations

import asyncio
import math
import os
import socket
import sys
import textwrap

import pytest
import yaml

_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from project.ai.config.models.catalog import (  # noqa: E402
    ALLOWED_QUANT_TIERS,
    ModelCatalog,
    ModelDef,
    params_B_from_tag,
    quant_tier_from_tag,
)

_MODELS_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "config", "models")
)

# The exact __slots__ tuple as it stood before M2-I2-02, in order. Pinning the
# literal (rather than a length) is the point: a cross-initiative agreement
# says this tuple is only ever EXTENDED, never reordered or restructured.
_SLOTS_BEFORE_M2_I2_02 = (
    'name', 'description', 'provider', 'langchain_provider',
    'connection', 'model', 'max_tokens', 'structured_output',
    'optional', 'fallback_chain', 'raw',
)

_QUANT_METADATA_FIELDS = ('quant_tier', 'params_B', 'size_GB')


def _write_card(tmp_path, body):
    """Write one model card into an isolated dir and return that dir."""
    (tmp_path / "card.yml").write_text(textwrap.dedent(body).lstrip())
    return str(tmp_path)


# --------------------------------------------------------------------------
# 1. __slots__ is EXTENDED, not restructured (binding cross-initiative pin)
# --------------------------------------------------------------------------

@pytest.mark.unit
def test_slots_preserves_every_pre_existing_entry_in_order():
    """The original 11 slots keep their exact identity AND their positions.

    prop-dspy-route-0709 M2/P3.1 will append `temperature`/`seed` to this same
    tuple. The agreement (2026-07-16) is that both sides add additively and
    nobody rewrites the tuple; this test is that agreement, executable.
    """
    assert ModelDef.__slots__[:len(_SLOTS_BEFORE_M2_I2_02)] == _SLOTS_BEFORE_M2_I2_02


@pytest.mark.unit
def test_slots_appends_exactly_the_quant_fields():
    assert ModelDef.__slots__[len(_SLOTS_BEFORE_M2_I2_02):] == _QUANT_METADATA_FIELDS


@pytest.mark.unit
def test_modeldef_still_has_no_instance_dict():
    """__slots__ is still doing its job — a typo'd field can't silently attach."""
    card = ModelDef({"name": "x"})
    assert not hasattr(card, "__dict__")
    with pytest.raises(AttributeError):
        card.quant_teir = "q4_K_M"  # noqa: B010 — deliberate typo


# --------------------------------------------------------------------------
# 2. Backward compatibility — the whole point of "additive"
# --------------------------------------------------------------------------

@pytest.mark.unit
def test_card_without_quant_metadata_loads_unchanged(tmp_path):
    """A card predating these fields loads, and defaults all three to None."""
    directory = _write_card(tmp_path, """
        name: legacy
        description: a card written before quant metadata existed
        provider: ollama
        langchain_provider: langchain_ollama
        connection:
          url: http://ollama:11434
          timeout: 30
        model: llama3.2:3b
        max_tokens: 512
        structured_output: json
    """)
    card = ModelCatalog(directory=directory).get("legacy")
    assert card is not None
    # Pre-existing behaviour is untouched...
    assert card.model == "llama3.2:3b"
    assert card.max_tokens == 512
    assert card.optional is False
    assert card.fallback_chain == []
    # ...and the new fields default cleanly.
    assert card.quant_tier is None
    assert card.params_B is None
    assert card.size_GB is None


@pytest.mark.unit
def test_modeldef_defaults_quant_metadata_on_empty_data():
    card = ModelDef({})
    assert card.quant_tier is None
    assert card.params_B is None
    assert card.size_GB is None


@pytest.mark.unit
def test_explicit_null_is_treated_as_not_declared(tmp_path):
    directory = _write_card(tmp_path, """
        name: nulls
        langchain_provider: null
        provider: ollama
        model: llama3.2:3b
        quant_tier: null
        params_B: null
        size_GB: null
    """)
    card = ModelCatalog(directory=directory).get("nulls")
    assert (card.quant_tier, card.params_B, card.size_GB) == (None, None, None)


@pytest.mark.unit
def test_the_real_catalog_loads_and_most_cards_declare_nothing():
    """The real 43-card catalog loads, and the additive fields are genuinely optional."""
    catalog = ModelCatalog(directory=_MODELS_DIR)
    cards = catalog.all_models()
    assert len(cards) >= 40
    declared = [c for c in cards.values() if c.quant_tier is not None]
    undeclared = [c for c in cards.values() if c.quant_tier is None]
    # Both populations must be non-empty, or this test proves nothing about
    # optionality.
    assert declared, "no card declares quant_tier — the field is not exercised"
    assert undeclared, "every card declares quant_tier — optionality is untested"


# --------------------------------------------------------------------------
# 3. Cards WITH the fields load correctly
# --------------------------------------------------------------------------

@pytest.mark.unit
def test_card_with_quant_metadata_loads(tmp_path):
    directory = _write_card(tmp_path, """
        name: annotated
        langchain_provider: langchain_ollama
        provider: ollama
        model: phi4:14b-q4_K_M
        quant_tier: q4_K_M
        params_B: 14.7
        size_GB: 9.05
    """)
    card = ModelCatalog(directory=directory).get("annotated")
    assert card.quant_tier == "q4_K_M"
    assert card.params_B == pytest.approx(14.7)
    assert card.size_GB == pytest.approx(9.05)


@pytest.mark.unit
def test_integer_yaml_values_are_coerced_to_float(tmp_path):
    """`params_B: 14` and `params_B: 14.0` must not produce different types."""
    directory = _write_card(tmp_path, """
        name: ints
        langchain_provider: langchain_ollama
        provider: ollama
        model: phi4:14b-q8_0
        quant_tier: q8_0
        params_B: 14
        size_GB: 15
    """)
    card = ModelCatalog(directory=directory).get("ints")
    assert isinstance(card.params_B, float) and card.params_B == 14.0
    assert isinstance(card.size_GB, float) and card.size_GB == 15.0


@pytest.mark.unit
def test_shipped_phi4_card_carries_expected_metadata():
    catalog = ModelCatalog(directory=_MODELS_DIR)
    card = catalog.get("phi4-q4_K_M")
    assert card.quant_tier == "q4_K_M"
    assert card.params_B == pytest.approx(14.0)
    # size_GB is deliberately deferred to a live /api/tags read (Phase 3).
    assert card.size_GB is None
    # The pre-existing fallback_chain on this same card is undisturbed.
    assert card.fallback_chain == ["llama-3_2-3b-q3_K_M"]


# --------------------------------------------------------------------------
# 4. Validation fails LOUDLY, before a wrong number reaches a whitepaper
# --------------------------------------------------------------------------

@pytest.mark.unit
@pytest.mark.parametrize("bad", ["Q4_K_M", "q4_k_m", "q4", "int4", "", "default", "fp8"])
def test_invalid_quant_tier_rejected_with_path(tmp_path, bad):
    directory = _write_card(tmp_path, f"""
        name: bad
        langchain_provider: langchain_ollama
        provider: ollama
        model: phi4:14b-q4_K_M
        quant_tier: {bad!r}
    """)
    with pytest.raises(ValueError, match="quant_tier") as exc:
        ModelCatalog(directory=directory)
    assert "card.yml" in str(exc.value), "error must name the offending file"


@pytest.mark.unit
@pytest.mark.parametrize("field", ["params_B", "size_GB"])
@pytest.mark.parametrize("bad", ["'14'", "0", "-1", "-0.5", "true", "[14]", "{a: 1}"])
def test_invalid_numeric_metadata_rejected_with_path(tmp_path, field, bad):
    directory = _write_card(tmp_path, f"""
        name: bad
        langchain_provider: langchain_ollama
        provider: ollama
        model: phi4:14b-q4_K_M
        {field}: {bad}
    """)
    with pytest.raises(ValueError, match=field) as exc:
        ModelCatalog(directory=directory)
    assert "card.yml" in str(exc.value)


@pytest.mark.unit
@pytest.mark.parametrize("field", ["params_B", "size_GB"])
@pytest.mark.parametrize("bad", [".nan", ".inf", "-.inf"])
def test_non_finite_numeric_metadata_rejected(tmp_path, field, bad):
    directory = _write_card(tmp_path, f"""
        name: bad
        langchain_provider: langchain_ollama
        provider: ollama
        model: phi4:14b-q4_K_M
        {field}: {bad}
    """)
    with pytest.raises(ValueError, match=field):
        ModelCatalog(directory=directory)


@pytest.mark.unit
def test_bool_is_not_accepted_as_a_number(tmp_path):
    """`isinstance(True, int)` is True — the trap this guards."""
    directory = _write_card(tmp_path, """
        name: bad
        langchain_provider: langchain_ollama
        provider: ollama
        model: phi4:14b-q4_K_M
        params_B: true
    """)
    with pytest.raises(ValueError, match="params_B"):
        ModelCatalog(directory=directory)


@pytest.mark.unit
def test_validation_runs_before_modeldef_is_constructed(tmp_path, monkeypatch):
    """A bad card must never reach the constructor.

    Guards the ordering in `_discover`: validate, THEN build. If these ever
    swap, `float('abc')` would raise from inside __init__ with no file path —
    a much worse diagnostic.
    """
    directory = _write_card(tmp_path, """
        name: bad
        langchain_provider: langchain_ollama
        provider: ollama
        model: phi4:14b-q4_K_M
        params_B: 'not-a-number'
    """)
    constructed = []
    original = ModelDef.__init__

    def spy(self, data):
        constructed.append(data.get("name"))
        original(self, data)

    monkeypatch.setattr(ModelDef, "__init__", spy)
    with pytest.raises(ValueError, match="params_B"):
        ModelCatalog(directory=directory)
    assert constructed == [], "ModelDef was constructed from an invalid card"


# --------------------------------------------------------------------------
# 5. Card loading requires NO network
# --------------------------------------------------------------------------

@pytest.mark.unit
def test_loading_the_real_catalog_opens_no_sockets(monkeypatch):
    """Cards carry static values; /api/show must never be on the load path."""
    def explode(*args, **kwargs):
        raise AssertionError(
            "card loading attempted a network connection — quant metadata must "
            "be static on the card, never fetched at load time"
        )

    monkeypatch.setattr(socket, "socket", explode)
    monkeypatch.setattr(socket, "create_connection", explode)

    catalog = ModelCatalog(directory=_MODELS_DIR)
    assert catalog.get("phi4-q4_K_M").quant_tier == "q4_K_M"


# --------------------------------------------------------------------------
# 6. Pure tag-derivation helpers
# --------------------------------------------------------------------------

@pytest.mark.unit
@pytest.mark.parametrize("tag,expected", [
    ("phi4:14b-q4_K_M", "q4_K_M"),
    ("phi4:14b-q8_0", "q8_0"),
    ("phi4:14b-fp16", "fp16"),
    ("mistral:7b-instruct-v0.3-q5_K_M", "q5_K_M"),
    ("mistral:7b-instruct-v0.3-q6_K", "q6_K"),
    ("llama3.2:3b-instruct-q3_K_M", "q3_K_M"),
    ("llama3.1:8b-instruct-q5_K_M", "q5_K_M"),
    # No quant suffix -> None. Ollama would resolve this to its default quant
    # server-side, but the tag does not say so and we refuse to guess.
    ("llama3.2:3b", None),
    ("qwen2.5:0.5b", None),
    # Typos and junk resolve to None, never to a wrong tier.
    ("phi4:14b-Q4_K_M", None),
    ("phi4:14b-q4_k_m", None),
    ("phi4", None),
    ("", None),
    (None, None),
    (12345, None),
])
def test_quant_tier_from_tag(tag, expected):
    assert quant_tier_from_tag(tag) == expected


@pytest.mark.unit
@pytest.mark.parametrize("tag,expected", [
    ("phi4:14b-q4_K_M", 14.0),
    ("mistral:7b-instruct-v0.3-q5_K_M", 7.0),
    ("llama3.2:3b-instruct-q4_K_M", 3.0),
    ("llama3.1:8b-instruct-q8_0", 8.0),
    ("qwen2.5:0.5b", 0.5),
    ("llama3.2:1b", 1.0),
    # 'v0.3' must not be mistaken for a parameter segment.
    ("mistral:7b-instruct-v0.3", 7.0),
    ("phi4", None),
    ("", None),
    (None, None),
])
def test_params_B_from_tag(tag, expected):
    assert params_B_from_tag(tag) == expected


# --------------------------------------------------------------------------
# 7. The live /api/show + /api/tags helper, via its injection seams
# --------------------------------------------------------------------------

_SHOW_PAYLOAD = {
    "details": {
        "family": "phi3",
        "parameter_size": "14.7B",
        "quantization_level": "Q4_K_M",
    },
    "model_info": {
        "general.architecture": "phi3",
        "general.parameter_count": 14659507200,
    },
}

_TAGS_PAYLOAD = {
    "models": [
        {"name": "phi4:14b-q4_K_M", "model": "phi4:14b-q4_K_M", "size": 9053116391},
        {"name": "llama3.2:3b", "model": "llama3.2:3b", "size": 2019393189},
    ]
}


@pytest.mark.unit
@pytest.mark.parametrize("level,expected", [
    ("Q4_K_M", "q4_K_M"),
    ("q4_K_M", "q4_K_M"),
    ("Q8_0", "q8_0"),
    ("Q5_K_M", "q5_K_M"),
    # F16 -> fp16 is a rename, not a case fold.
    ("F16", "fp16"),
    ("fp16", "fp16"),
    ("F32", "f32"),
    ("unknown-thing", None),
    ("", None),
    (None, None),
])
def test_normalize_quant_level(level, expected):
    from project.ai.tests.quant_metadata import normalize_quant_level
    assert normalize_quant_level(level) == expected


@pytest.mark.unit
def test_parse_show_response_prefers_exact_parameter_count():
    from project.ai.tests.quant_metadata import parse_show_response
    parsed = parse_show_response(_SHOW_PAYLOAD)
    # 14659507200 / 1e9 -> 14.66, NOT the tag's advertised 14.0.
    assert parsed["params_B"] == pytest.approx(14.66)
    assert parsed["quant_tier"] == "q4_K_M"


@pytest.mark.unit
def test_parse_show_response_falls_back_to_parameter_size_string():
    from project.ai.tests.quant_metadata import parse_show_response
    payload = {"details": {"parameter_size": "7.2B", "quantization_level": "Q5_K_M"}}
    parsed = parse_show_response(payload)
    assert parsed["params_B"] == pytest.approx(7.2)
    assert parsed["quant_tier"] == "q5_K_M"


@pytest.mark.unit
@pytest.mark.parametrize("payload", [{}, None, {"details": None}, {"model_info": []}])
def test_parse_show_response_survives_junk(payload):
    from project.ai.tests.quant_metadata import parse_show_response
    assert parse_show_response(payload) == {"params_B": None, "quant_tier": None}


@pytest.mark.unit
def test_parse_tags_response_uses_decimal_GB():
    from project.ai.tests.quant_metadata import parse_tags_response
    # 9053116391 bytes: /1e9 -> 9.05 (what Ollama's CLI shows as "9.1 GB").
    # /2**30 would give 8.43 — the convention trap this pins.
    assert parse_tags_response(_TAGS_PAYLOAD, "phi4:14b-q4_K_M") == pytest.approx(9.05)


@pytest.mark.unit
@pytest.mark.parametrize("tag", ["not-installed:1b", ""])
def test_parse_tags_response_returns_none_for_absent_tag(tag):
    from project.ai.tests.quant_metadata import parse_tags_response
    assert parse_tags_response(_TAGS_PAYLOAD, tag) is None


@pytest.mark.unit
def test_fetch_quant_metadata_via_injected_seams():
    from project.ai.tests.quant_metadata import fetch_quant_metadata

    async def show_fn(tag):
        assert tag == "phi4:14b-q4_K_M"
        return _SHOW_PAYLOAD

    async def tags_fn():
        return _TAGS_PAYLOAD

    meta = asyncio.run(fetch_quant_metadata(
        "phi4:14b-q4_K_M", "http://unused", show_fn=show_fn, tags_fn=tags_fn
    ))
    assert meta == {
        "model": "phi4:14b-q4_K_M",
        "quant_tier": "q4_K_M",
        "params_B": pytest.approx(14.66),
        "size_GB": pytest.approx(9.05),
    }


@pytest.mark.unit
def test_fetch_quant_metadata_falls_back_to_tag_derivation():
    """A server that reports nothing useful still yields the offline figures."""
    from project.ai.tests.quant_metadata import fetch_quant_metadata

    async def show_fn(tag):
        return {}

    async def tags_fn():
        return {"models": []}

    meta = asyncio.run(fetch_quant_metadata(
        "mistral:7b-instruct-v0.3-q5_K_M", "http://unused",
        show_fn=show_fn, tags_fn=tags_fn,
    ))
    assert meta["quant_tier"] == "q5_K_M"
    assert meta["params_B"] == pytest.approx(7.0)
    # No offline fallback for size — an estimated footprint must never be
    # invented, so an unknown size stays unknown.
    assert meta["size_GB"] is None


@pytest.mark.unit
def test_render_card_block_omits_unknown_fields():
    from project.ai.tests.quant_metadata import render_card_block
    block = render_card_block({
        "model": "mistral:7b-instruct-v0.3-q5_K_M",
        "quant_tier": "q5_K_M", "params_B": 7.2, "size_GB": None,
    })
    parsed = yaml.safe_load(block)
    assert parsed == {"quant_tier": "q5_K_M", "params_B": 7.2}
    assert "size_GB" not in block
    assert "null" not in block


@pytest.mark.unit
def test_rendered_block_is_accepted_by_the_loader(tmp_path):
    """Round-trip: what the authoring tool emits must load as a valid card."""
    from project.ai.tests.quant_metadata import render_card_block
    block = render_card_block({
        "model": "phi4:14b-q4_K_M",
        "quant_tier": "q4_K_M", "params_B": 14.66, "size_GB": 9.05,
    })
    header = textwrap.dedent("""
        name: roundtrip
        langchain_provider: langchain_ollama
        provider: ollama
        model: phi4:14b-q4_K_M
    """).lstrip()
    (tmp_path / "card.yml").write_text(header + block)
    card = ModelCatalog(directory=str(tmp_path)).get("roundtrip")
    assert card.quant_tier == "q4_K_M"
    assert card.params_B == pytest.approx(14.66)
    assert card.size_GB == pytest.approx(9.05)


# --------------------------------------------------------------------------
# 8. Vocabulary coherence — the drift guards
# --------------------------------------------------------------------------

@pytest.mark.unit
def test_quant_order_is_a_subset_of_allowed_tiers():
    """`benchmark_report.QUANT_ORDER` must not name a tier a card can't declare.

    These two lists are the same vocabulary in two places; this pins them
    together so adding a tier to one and not the other fails here rather than
    in a silently-mislabelled matrix cell.
    """
    from project.ai.tests.benchmark_report import QUANT_ORDER
    unknown = set(QUANT_ORDER) - set(ALLOWED_QUANT_TIERS)
    assert not unknown, (
        f"QUANT_ORDER names tiers absent from catalog.ALLOWED_QUANT_TIERS: "
        f"{sorted(unknown)}"
    )


@pytest.mark.unit
def test_every_swept_quant_model_has_a_card():
    from project.ai.tests.benchmark_models import QUANT_MODELS
    catalog = ModelCatalog(directory=_MODELS_DIR)
    missing = [m for m in QUANT_MODELS if catalog.get(m) is None]
    assert not missing, f"QUANT_MODELS entries with no *.yml card: {missing}"


@pytest.mark.unit
def test_no_swept_model_falls_through_quant_of_to_default():
    """The regression this issue actually tripped over.

    `quant_of` returns "default" for any tier absent from QUANT_ORDER, so a
    q5_K_M card added WITHOUT extending QUANT_ORDER would report
    quant="default" and collide with its own base card in both the report
    x-axis and matrix_runner's `--quant` filter / `quant` cell column. Silent,
    and wrong in a customer-facing artifact.
    """
    from project.ai.tests.benchmark_models import QUANT_MODELS
    from project.ai.tests.benchmark_report import quant_of
    fell_through = [m for m in QUANT_MODELS if quant_of(m) == "default"]
    assert not fell_through, (
        f"these swept models are unrecognized by quant_of and would be "
        f"mislabelled quant='default': {fell_through}"
    )


@pytest.mark.unit
def test_swept_cards_agree_three_ways_on_quant_tier():
    """Card name, Ollama tag, and declared quant_tier must all say the same thing."""
    from project.ai.tests.benchmark_models import QUANT_MODELS
    from project.ai.tests.benchmark_report import quant_of
    catalog = ModelCatalog(directory=_MODELS_DIR)
    for model_id in QUANT_MODELS:
        card = catalog.get(model_id)
        from_name = quant_of(model_id)
        from_tag = quant_tier_from_tag(card.model)
        assert card.quant_tier == from_name == from_tag, (
            f"{model_id}: declared quant_tier={card.quant_tier!r}, "
            f"card name implies {from_name!r}, tag {card.model!r} implies "
            f"{from_tag!r} — these must agree"
        )


@pytest.mark.unit
def test_swept_cards_declare_params_B_matching_their_tag():
    from project.ai.tests.benchmark_models import QUANT_MODELS
    catalog = ModelCatalog(directory=_MODELS_DIR)
    for model_id in QUANT_MODELS:
        card = catalog.get(model_id)
        assert card.params_B == params_B_from_tag(card.model), (
            f"{model_id}: params_B={card.params_B} disagrees with tag {card.model!r}"
        )
        assert card.params_B is not None and math.isfinite(card.params_B)


@pytest.mark.unit
@pytest.mark.parametrize("family", ["mistral-7b", "llama-3_2-3b", "llama-3_1-8b"])
def test_q5_K_M_is_in_the_sweep_for_every_family_that_publishes_it(family):
    from project.ai.tests.benchmark_models import QUANT_MODELS
    assert f"{family}-q5_K_M" in QUANT_MODELS


@pytest.mark.unit
def test_phi4_has_no_q5_K_M_cell():
    """phi4 publishes only q4_K_M/q8_0/fp16 — a q5 cell would be a dead pull."""
    from project.ai.tests.benchmark_models import QUANT_MODELS
    assert "phi4-q5_K_M" not in QUANT_MODELS
    assert not os.path.exists(os.path.join(_MODELS_DIR, "phi4-q5_K_M.yml"))


@pytest.mark.unit
def test_q5_cards_are_wellformed_and_pullable_shaped():
    """Each new q5 card mirrors its family's existing ladder tag convention."""
    catalog = ModelCatalog(directory=_MODELS_DIR)
    expected_tags = {
        "mistral-7b-q5_K_M": "mistral:7b-instruct-v0.3-q5_K_M",
        "llama-3_2-3b-q5_K_M": "llama3.2:3b-instruct-q5_K_M",
        "llama-3_1-8b-q5_K_M": "llama3.1:8b-instruct-q5_K_M",
    }
    for model_id, tag in expected_tags.items():
        card = catalog.get(model_id)
        assert card is not None, f"{model_id} card missing"
        assert card.model == tag
        assert card.provider == "ollama"
        assert card.langchain_provider == "langchain_ollama"
        assert card.quant_tier == "q5_K_M"
        # Sibling tag convention: swap the quant suffix, change nothing else.
        sibling = catalog.get(model_id.replace("-q5_K_M", "-q4_K_M"))
        assert card.model == sibling.model.replace("q4_K_M", "q5_K_M")


@pytest.mark.unit
def test_allowed_quant_tiers_has_no_duplicates_and_excludes_the_default_sentinel():
    assert len(ALLOWED_QUANT_TIERS) == len(set(ALLOWED_QUANT_TIERS))
    # "default" is quant_of's sentinel for "unparseable", not a real tier — a
    # card must never be able to declare it.
    assert "default" not in ALLOWED_QUANT_TIERS


@pytest.mark.unit
def test_every_ladder_card_yaml_declares_quant_metadata_keys():
    """Structural check on the YAML itself, independent of the loader."""
    from project.ai.tests.benchmark_models import QUANT_MODELS
    for model_id in QUANT_MODELS:
        path = os.path.join(_MODELS_DIR, f"{model_id}.yml")
        with open(path) as f:
            data = yaml.safe_load(f)
        assert "quant_tier" in data, f"{path} does not declare quant_tier"
        assert "params_B" in data, f"{path} does not declare params_B"
