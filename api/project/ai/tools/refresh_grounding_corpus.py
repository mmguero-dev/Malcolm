#!/usr/bin/env python3
"""Refresh the vendored ``llm-doc`` grounding corpus at a pinned upstream ref.

Dev-only maintenance script (not imported by the API). It re-pulls
``docs/dashboards-reference.md`` from the upstream fork at a given ref, writes
it to ``config/grounding/corpus/dashboards-reference.md``, recomputes the
SHA-256, rewrites the four mechanically maintained pin fields in ``VENDOR.md``
(pinned SHA, content hash, byte size, vendoring date), and prints a concise
diff summary (old→new SHA, byte-size delta, added/removed UUID counts).

Idempotent: re-running at the current pin is a **no-op** — nothing is written,
the working tree stays clean. Files are only rewritten when the fetched content
hash differs from the recorded hash OR the ref differs from the recorded pin
(a re-pin).

Stdlib only (urllib) — no new dependencies. After a real refresh, re-run the
reconciliation test to catch any new UUID drift:

    python api/project/ai/tools/refresh_grounding_corpus.py [--ref SHA] [--repo OWNER/REPO]
    cd api && PYTHONPATH=. python -m pytest project/ai/tests/test_grounding_corpus.py
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import re
import sys
import urllib.request
from pathlib import Path

# --- Paths (resolved from this file) ----------------------------------------
# .../api/project/ai/tools/refresh_grounding_corpus.py -> parents[1] == .../ai
_AI_DIR = Path(__file__).resolve().parents[1]
_CORPUS_DIR = _AI_DIR / "config" / "grounding" / "corpus"
_CORPUS_FILE = _CORPUS_DIR / "dashboards-reference.md"
_VENDOR_FILE = _CORPUS_DIR / "VENDOR.md"

# Fallback pin if VENDOR.md can't be read (kept in sync with VENDOR.md).
_DEFAULT_REPO = "mmguero-dev/Malcolm"
_DEFAULT_REF = "c155c6782e792e1ed3b05c78eaecd15678be8744"
_SRC_PATH = "docs/dashboards-reference.md"

_RAW_URL = "https://raw.githubusercontent.com/{repo}/{ref}/{path}"

_PIN_RE = re.compile(r"(\*\*Pinned commit SHA:\*\*\s*`)([0-9a-fA-F]{40})(`)")
_HASH_RE = re.compile(r"(\*\*Content hash \(SHA-256\):\*\*\s*`)([0-9a-fA-F]{64})(`)")
_SIZE_RE = re.compile(r"(\*\*Vendored file size:\*\*\s*`)(\d+)(`)")
_DATE_RE = re.compile(r"(\*\*Vendoring date:\*\*\s*`)(\d{4}-\d{2}-\d{2})(`)")

_UUID_RE = re.compile(
    r"^\* ID: \[([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\]",
    re.MULTILINE,
)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _uuids(text: str) -> set[str]:
    return {m.group(1).lower() for m in _UUID_RE.finditer(text)}


def _recorded(field_re: re.Pattern[str], vendor_text: str) -> str | None:
    m = field_re.search(vendor_text)
    return m.group(2) if m else None


def _fetch(repo: str, ref: str, timeout: float) -> bytes:
    url = _RAW_URL.format(repo=repo, ref=ref, path=_SRC_PATH)
    print(f"fetching {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "refresh-grounding-corpus"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (https only)
        return resp.read()


def _rewrite_vendor(vendor_text: str, ref: str, new_hash: str, new_size: int, date: str) -> str:
    def _sub(pattern: re.Pattern[str], value: str, text: str, label: str) -> str:
        text, n = pattern.subn(lambda m: f"{m.group(1)}{value}{m.group(3)}", text)
        if n != 1:
            raise SystemExit(
                f"error: expected exactly one '{label}' field in VENDOR.md, found {n}. "
                f"Refusing to rewrite — restore the '- **{label}:** `…`' line shape."
            )
        return text

    vendor_text = _sub(_PIN_RE, ref, vendor_text, "Pinned commit SHA")
    vendor_text = _sub(_HASH_RE, new_hash, vendor_text, "Content hash (SHA-256)")
    vendor_text = _sub(_SIZE_RE, str(new_size), vendor_text, "Vendored file size")
    vendor_text = _sub(_DATE_RE, date, vendor_text, "Vendoring date")
    return vendor_text


def main(argv: list[str] | None = None) -> int:
    vendor_text = _VENDOR_FILE.read_text(encoding="utf-8") if _VENDOR_FILE.exists() else ""
    recorded_ref = _recorded(_PIN_RE, vendor_text) or _DEFAULT_REF
    recorded_hash = _recorded(_HASH_RE, vendor_text)

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ref", default=recorded_ref,
                        help="upstream commit SHA / branch / tag (default: current pin from VENDOR.md)")
    parser.add_argument("--repo", default=_DEFAULT_REPO,
                        help=f"upstream OWNER/REPO (default: {_DEFAULT_REPO})")
    parser.add_argument("--timeout", type=float, default=30.0, help="fetch timeout seconds")
    parser.add_argument("--date", default=datetime.date.today().isoformat(),
                        help="vendoring date to record (default: today, ISO-8601)")
    args = parser.parse_args(argv)

    new_bytes = _fetch(args.repo, args.ref, args.timeout)
    new_hash = _sha256(new_bytes)
    new_size = len(new_bytes)
    new_text = new_bytes.decode("utf-8")

    old_bytes = _CORPUS_FILE.read_bytes() if _CORPUS_FILE.exists() else b""
    old_hash = _sha256(old_bytes) if old_bytes else None
    old_text = old_bytes.decode("utf-8", errors="replace") if old_bytes else ""

    content_changed = new_hash != recorded_hash or new_hash != old_hash
    ref_changed = args.ref != recorded_ref

    if not content_changed and not ref_changed:
        print("\nno-op: corpus content and pin unchanged at "
              f"{args.repo}@{args.ref[:12]} (SHA-256 {new_hash[:12]}…). "
              "Nothing written; tree stays clean.")
        return 0

    # Something changed — write both the corpus and the VENDOR.md pin fields.
    new_vendor = _rewrite_vendor(vendor_text, args.ref, new_hash, new_size, args.date) if vendor_text else ""

    _CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    _CORPUS_FILE.write_bytes(new_bytes)
    if new_vendor:
        _VENDOR_FILE.write_text(new_vendor, encoding="utf-8")
    else:
        print("warning: VENDOR.md not found; wrote corpus only — recreate VENDOR.md by hand.",
              file=sys.stderr)

    added = _uuids(new_text) - _uuids(old_text)
    removed = _uuids(old_text) - _uuids(new_text)

    print("\nREFRESHED:")
    print(f"  repo/ref:   {args.repo}@{args.ref}")
    print(f"  SHA-256:    {old_hash or '(none)'} -> {new_hash}")
    print(f"  byte size:  {len(old_bytes)} -> {new_size} "
          f"({new_size - len(old_bytes):+d} bytes)")
    print(f"  UUIDs:      +{len(added)} added, -{len(removed)} removed "
          f"({len(_uuids(new_text))} total)")
    if added:
        print("    added:   " + ", ".join(sorted(added)))
    if removed:
        print("    removed: " + ", ".join(sorted(removed)))
    print("\nNext: run the reconciliation test and review the diff before committing:")
    print("  cd api && PYTHONPATH=. python -m pytest project/ai/tests/test_grounding_corpus.py -v")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
