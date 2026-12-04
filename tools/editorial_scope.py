#!/usr/bin/env python3
"""Board editorial scope check (Alex, Dec 4 2026).

New blog posts and news stories cover Seattle (any neighborhood) and the Edmonds area.
Source of truth: data/editorial-scope.json. This only governs FUTURE topic selection;
existing pages stay live.

Usage:
  python3 tools/editorial_scope.py check "Kitchen remodel Ballard WA"
  python3 tools/editorial_scope.py list
Exit code 0 = in scope, 1 = out of scope or unknown place.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCOPE_FILE = ROOT / "data" / "editorial-scope.json"


def load_scope(path: Path = SCOPE_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _norm(s: str) -> str:
    s = s.lower().replace("-", " ").replace("_", " ")
    s = re.sub(r"\(.*?\)", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def in_scope_places(scope: dict | None = None) -> list[str]:
    scope = scope or load_scope()
    sea = scope["seattle"]
    ed = scope["edmonds_area"]
    names = [sea["city"], *sea["neighborhoods"], *ed["places"], *ed["edmonds_neighborhoods"], *ed["nearby_neighborhoods"]]
    names += [p.replace("-", " ") for p in sea["board_pages"] + ed["board_pages"]]
    return sorted({_norm(n) for n in names if _norm(n)}, key=len, reverse=True)


def out_of_scope_places(scope: dict | None = None) -> list[str]:
    scope = scope or load_scope()
    return sorted({_norm(n) for n in scope["out_of_scope_examples"]}, key=len, reverse=True)


def _hits(text: str, names: list[str]) -> list[str]:
    t = " " + _norm(text) + " "
    return [n for n in names if re.search(r"(?<![a-z])" + re.escape(n) + r"(?![a-z])", t)]


def classify(text: str, scope: dict | None = None) -> dict:
    """Return {'in_scope': bool, 'matched': [...], 'out_matched': [...], 'reason': str}."""
    scope = scope or load_scope()
    hits = _hits(text, in_scope_places(scope))
    # "Snohomish (city)" normalizes to "snohomish"; ignore it when the text says Snohomish County.
    out = [o for o in _hits(text, out_of_scope_places(scope))
           if not (o == "snohomish" and "snohomish county" in _norm(text))]
    if hits and not out:
        return {"in_scope": True, "matched": hits, "out_matched": [], "reason": "names an in-scope place"}
    if hits and out:
        return {"in_scope": False, "matched": hits, "out_matched": out,
                "reason": "mixes in-scope and out-of-scope places; reframe on the Seattle or Edmonds-area place"}
    if out:
        return {"in_scope": False, "matched": [], "out_matched": out, "reason": "centers an out-of-scope city"}
    return {"in_scope": False, "matched": [], "out_matched": [],
            "reason": "no in-scope place named; county or state stories must name the Seattle or Edmonds-area places they affect"}


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[1] == "list":
        print("\n".join(in_scope_places()))
        return 0
    if len(argv) >= 3 and argv[1] == "check":
        res = classify(" ".join(argv[2:]))
        print(json.dumps(res, indent=1))
        return 0 if res["in_scope"] else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
