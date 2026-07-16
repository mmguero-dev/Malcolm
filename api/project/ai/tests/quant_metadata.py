"""Derive model-card quant metadata from a live Ollama (M2-I2-02, P4.2).

    python -m project.ai.tests.quant_metadata [--model TAG ...] [--url URL]

This is an **authoring tool**, not a runtime dependency. It reads the real
numbers off a live Ollama and prints a YAML block you paste into the model
card. Card *loading* never runs this — see the module docstring of
``project.ai.config.models.catalog``: cards carry static values so they load
with no network at all.

Why a separate module
---------------------
``quant_tier`` and ``params_B`` are derivable offline from the Ollama tag
(``catalog.quant_tier_from_tag`` / ``params_B_from_tag``), so they live in
``catalog.py`` as pure functions. ``size_GB`` — the real footprint, which is
what a hardware fit-check actually needs — is **not** in the tag. It is only
knowable from a live server, which is why this half is quarantined here:
``catalog.py`` must never import an HTTP client.

Sources (and one spec correction)
---------------------------------
The iteration spec says "derive from the Ollama tag + ``/api/show``". In fact
``/api/show`` does **not** report the model's size:

* ``/api/show``  -> ``model_info['general.parameter_count']`` (exact param
  count) and ``details.quantization_level`` (e.g. ``"Q4_K_M"``).
* ``/api/tags``  -> ``size`` in bytes, per installed tag. This is the only
  source for ``size_GB``.

So this module reads both. ``/api/ps`` additionally reports ``size_vram`` for
*resident* models, which is M2-I2-03's telemetry concern, not ours.

GB convention
-------------
``size_GB`` is **decimal** GB (bytes / 1e9), matching what Ollama's own CLI
prints (``phi4:14b-q4_K_M`` = 9053116391 B -> "9.1 GB"). Using GiB (/2**30)
would render 8.4 for the same weights. Both conventions are defensible in
isolation; silently mixing them in a customer-facing table is not. Decimal,
everywhere, because it matches the tool the reader will compare against.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys

_API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from project.ai.config.models.catalog import (  # noqa: E402
    ALLOWED_QUANT_TIERS,
    params_B_from_tag,
    quant_tier_from_tag,
)

__all__ = [
    "normalize_quant_level",
    "parse_show_response",
    "parse_tags_response",
    "fetch_quant_metadata",
    "render_card_block",
    "main",
]

# Ollama reports quantization_level in its own casing ("Q4_K_M", "F16"); our
# card vocabulary is the GGUF tag spelling ("q4_K_M", "fp16"). Map explicitly
# rather than lowercasing, because F16 -> fp16 is a rename, not a case change.
_QUANT_LEVEL_ALIASES = {
    "f16": "fp16",
    "fp16": "fp16",
    "f32": "f32",
    "fp32": "f32",
}


def normalize_quant_level(level):
    """Map an Ollama ``details.quantization_level`` onto our card vocabulary.

    ``"Q4_K_M"`` -> ``"q4_K_M"``; ``"F16"`` -> ``"fp16"``. Returns ``None``
    for anything that does not land in :data:`ALLOWED_QUANT_TIERS` — an
    unrecognized level is reported as unknown, never guessed onto a card.
    """
    if not isinstance(level, str) or not level:
        return None
    key = level.strip().lower()
    if key in _QUANT_LEVEL_ALIASES:
        return _QUANT_LEVEL_ALIASES[key]
    for tier in ALLOWED_QUANT_TIERS:
        if tier.lower() == key:
            return tier
    return None


def parse_show_response(payload):
    """Extract ``params_B`` / ``quant_tier`` from an ``/api/show`` payload.

    Pure. Returns a dict with both keys, each possibly ``None``. Prefers the
    exact ``model_info['general.parameter_count']`` over the rounded
    ``details.parameter_size`` string.
    """
    result = {"params_B": None, "quant_tier": None}
    if not isinstance(payload, dict):
        return result

    info = payload.get("model_info") or {}
    count = info.get("general.parameter_count") if isinstance(info, dict) else None
    if isinstance(count, (int, float)) and not isinstance(count, bool) and count > 0:
        result["params_B"] = round(count / 1e9, 2)

    details = payload.get("details") or {}
    if not isinstance(details, dict):
        return result

    if result["params_B"] is None:
        # Fall back to the rounded display string, e.g. "14.7B".
        size = details.get("parameter_size")
        if isinstance(size, str) and size.strip().lower().endswith("b"):
            try:
                result["params_B"] = float(size.strip()[:-1])
            except ValueError:
                pass

    result["quant_tier"] = normalize_quant_level(details.get("quantization_level"))
    return result


def parse_tags_response(payload, model_tag):
    """Extract ``size_GB`` for ``model_tag`` from an ``/api/tags`` payload.

    Pure. Returns ``None`` if the tag is not installed or carries no usable
    size. See the module docstring for the decimal-GB convention.
    """
    if not isinstance(payload, dict):
        return None
    for entry in payload.get("models") or []:
        if not isinstance(entry, dict):
            continue
        if model_tag not in (entry.get("name"), entry.get("model")):
            continue
        size = entry.get("size")
        if isinstance(size, (int, float)) and not isinstance(size, bool) and size > 0:
            return round(size / 1e9, 2)
        return None
    return None


async def fetch_quant_metadata(model_tag, ollama_url, *, show_fn=None, tags_fn=None):
    """Read live quant metadata for ``model_tag`` off an Ollama server.

    Returns ``{"model": tag, "quant_tier": str|None, "params_B": float|None,
    "size_GB": float|None}``.

    ``show_fn(tag) -> dict`` and ``tags_fn() -> dict`` are injection seams so
    this is testable with no server; both default to real HTTP calls. ``httpx``
    is imported lazily inside the default implementations, keeping this module
    importable — and every parse path testable — with no HTTP stack present.

    Falls back to the offline tag derivation for ``quant_tier``/``params_B``
    when the server does not report them. ``size_GB`` has no offline fallback
    by design: an estimated footprint is exactly the kind of number that must
    not reach a whitepaper, so an unknown size stays ``None``.
    """
    if show_fn is None or tags_fn is None:
        import httpx

        async def _default_show(tag):
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{ollama_url}/api/show", json={"model": tag}
                )
                resp.raise_for_status()
                return resp.json()

        async def _default_tags():
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.get(f"{ollama_url}/api/tags")
                resp.raise_for_status()
                return resp.json()

        show_fn = show_fn or _default_show
        tags_fn = tags_fn or _default_tags

    show_payload = await show_fn(model_tag)
    tags_payload = await tags_fn()

    derived = parse_show_response(show_payload)
    return {
        "model": model_tag,
        "quant_tier": derived["quant_tier"] or quant_tier_from_tag(model_tag),
        "params_B": derived["params_B"] or params_B_from_tag(model_tag),
        "size_GB": parse_tags_response(tags_payload, model_tag),
    }


def render_card_block(meta):
    """Render a ``fetch_quant_metadata`` result as a pasteable YAML block.

    Omits keys whose value is unknown rather than emitting ``null`` — an
    absent field and a null field both mean "not declared" to the loader, and
    omitting keeps the card honest about what was actually measured.
    """
    lines = ["# M2-I2-02 (prop-grounding-0709/P4.2): additive, optional quant metadata."]
    lines.append(f"# Sourced live from Ollama /api/show + /api/tags for {meta['model']}.")
    for key in ("quant_tier", "params_B", "size_GB"):
        value = meta.get(key)
        if value is not None:
            lines.append(f"{key}: {value}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Print live quant metadata for Ollama model tags."
    )
    parser.add_argument(
        "--model", action="append", dest="models", metavar="TAG",
        help="Ollama tag, e.g. phi4:14b-q4_K_M (repeatable)",
    )
    parser.add_argument(
        "--url", default=os.environ.get("OLLAMA_URL", "http://ollama:11434"),
        help="Ollama base URL (default: $OLLAMA_URL or http://ollama:11434)",
    )
    parser.add_argument(
        "--json", action="store_true", help="emit JSON instead of YAML blocks"
    )
    args = parser.parse_args(argv)

    if not args.models:
        parser.error("at least one --model is required")

    async def _run():
        return [await fetch_quant_metadata(m, args.url) for m in args.models]

    results = asyncio.run(_run())
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for meta in results:
            print(f"--- {meta['model']}")
            print(render_card_block(meta))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
