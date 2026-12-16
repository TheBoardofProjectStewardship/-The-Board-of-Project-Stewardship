#!/usr/bin/env python3
"""Apply tools/revamp_pass.apply_revamp to published HTML in place (no full rebuild).

Same scope as generate_site.finalize_published_html's performance pass.
Idempotent. Usage: python3 tools/apply_revamp_all.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.revamp_pass import apply_revamp  # noqa: E402

SKIP_TREE = {"node_modules", "intake", "tests", "docs", "state", "data", "vendor", ".git", "learn", "projects"}
HAND = {"tools/build-walkthrough/index.html", "tools/another-story/embed-snippet.html", "sections/scroll-house.html", "embed/magnolia-house.html"}

changed = 0
for path in ROOT.rglob("*.html"):
    rel = path.relative_to(ROOT)
    if any(p in SKIP_TREE for p in rel.parts) or rel.as_posix() in HAND:
        continue
    text = path.read_text(encoding="utf-8")
    out = apply_revamp(text)
    if out != text:
        path.write_text(out, encoding="utf-8")
        changed += 1
print(f"revamp pass changed {changed} files")
