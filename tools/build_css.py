#!/usr/bin/env python3
"""Compose assets/css/site.css = Tailwind build + chrome.css + revamp.css.

GitHub Pages serves site.css as one file. The Tailwind part is kept as is
(rebuild it with: npx tailwindcss@3.4.17 -i assets/css/tw-input.css --minify)
and the hand-written layers are appended in order. Run after editing
chrome.css or revamp.css:  python3 tools/build_css.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "assets" / "css"
MARK = "/* === BOPS revamp layer"


def main() -> None:
    site = (CSS / "site.css").read_text(encoding="utf-8")
    chrome = (CSS / "chrome.css").read_text(encoding="utf-8")
    revamp = (CSS / "revamp.css").read_text(encoding="utf-8")
    if MARK in site:
        site = site[: site.index(MARK)].rstrip() + "\n"
    idx = site.rfind(chrome.strip()[:400])
    if idx < 0:
        raise SystemExit("site.css does not end with chrome.css; rebuild Tailwind first")
    base = site[:idx]
    out = base + chrome.rstrip() + "\n\n" + revamp
    (CSS / "site.css").write_text(out, encoding="utf-8")
    print(f"site.css {len(out)} bytes (tailwind {len(base)} + chrome {len(chrome)} + revamp {len(revamp)})")


if __name__ == "__main__":
    main()
