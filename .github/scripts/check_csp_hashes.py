#!/usr/bin/env python3
"""Fail if _headers' CSP script hashes no longer match the site's inline scripts.

A hash-based CSP fails in the worst way: edit an inline script by one character
and the browser silently refuses to run it. On this site that script is the GA4
bootstrap, so the symptom is analytics quietly going to zero on 299 pages with
nothing broken on screen. This check is what makes the hashes safe to rely on.

JSON-LD is excluded deliberately. `script-src` does not apply to
`<script type="application/ld+json">`, which was verified in a browser against
an enforcing policy using an unhashed script as the control; hashing the 675
structured-data blocks would add ~40 KB of header for nothing.

Run: python3 .github/scripts/check_csp_hashes.py
"""
from __future__ import annotations

import base64
import hashlib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
# Source and working directories that Pages does not serve.
SKIP = {".git", "node_modules", "src", "design", "output", "work", ".wrangler"}
SCRIPT_RE = re.compile(r"<script([^>]*)>(.*?)</script>", re.S)


def served_pages() -> list[pathlib.Path]:
    return sorted(
        p for p in ROOT.rglob("*.html")
        if not any(part in SKIP for part in p.relative_to(ROOT).parts)
    )


def inline_script_hashes() -> dict[str, list[str]]:
    """sha256 of every executable inline script, mapped to the pages holding it."""
    found: dict[str, list[str]] = {}
    for page in served_pages():
        html = page.read_text(encoding="utf-8", errors="replace")
        for attrs, body in SCRIPT_RE.findall(html):
            if "src=" in attrs or "ld+json" in attrs:
                continue
            digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
            found.setdefault(f"sha256-{digest}", []).append(
                str(page.relative_to(ROOT))
            )
    return found


def declared_hashes() -> set[str]:
    headers = (ROOT / "_headers").read_text(encoding="utf-8")
    policy = [ln for ln in headers.splitlines() if "Content-Security-Policy:" in ln]
    if not policy:
        sys.exit("_headers has no Content-Security-Policy line")
    return set(re.findall(r"'(sha256-[A-Za-z0-9+/=]+)'", policy[0]))


def main() -> int:
    actual = inline_script_hashes()
    declared = declared_hashes()

    missing = set(actual) - declared          # would be blocked in the browser
    stale = declared - set(actual)            # no longer matches anything

    for h in sorted(missing):
        pages = actual[h]
        print(f"MISSING from _headers: {h}")
        print(f"  {len(pages)} page(s), e.g. {pages[0]}")
        print("  → the browser will block this script. Add the hash to script-src.")
    for h in sorted(stale):
        print(f"STALE in _headers: {h}")
        print("  → no inline script matches it any more. Remove it from script-src.")

    if missing or stale:
        print(f"\n{len(missing)} missing, {len(stale)} stale.")
        return 1

    print(f"OK — {len(declared)} hash(es) cover every inline script "
          f"across {len(served_pages())} served pages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
