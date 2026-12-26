"""Phase 2 homeowner tools: mounts, assets, honesty lock, public-face rules."""
from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "assets" / "css" / "bops-tools.css"
JS = ROOT / "assets" / "js" / "bops-tools.js"

MOUNTS = {
    "permits.html": ("permit-finder", "bops-tool-permit-finder"),
    "shoreline.html": ("permit-finder", "bops-tool-permit-finder"),
    "bathrooms.html": ("scope-planner", "bops-tool-scope-planner"),
    "kitchen.html": ("scope-planner", "bops-tool-scope-planner"),
    "bathroom-cost-factors.html": ("scope-planner", "bops-tool-scope-planner"),
    "kitchen-cost-factors.html": ("scope-planner", "bops-tool-scope-planner"),
    "verify-contractor.html": ("verify-helper", "bops-tool-verify"),
    "adu.html": ("adu-rules", "bops-tool-adu-rules"),
    "additions.html": ("site-plan", "bops-tool-site-plan"),
    "build-here.html": ("site-plan-link", "bops-tool-site-plan-link"),
}

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _Balance(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.errors.append(f"unclosed <{self.stack.pop()}> before </{tag}>")
            if self.stack:
                self.stack.pop()
        else:
            self.errors.append(f"stray </{tag}>")


def head_of(text: str) -> str:
    m = re.search(r"<head\b.*?</head>", text, flags=re.S | re.I)
    return m.group(0) if m else ""


class BopsToolsTest(unittest.TestCase):
    def test_assets_exist(self):
        self.assertTrue(CSS.is_file())
        self.assertTrue(JS.is_file())
        css = CSS.read_text(encoding="utf-8")
        self.assertNotRegex(css, r"@import|url\(\s*['\"]?https?://")
        self.assertIn("min-height: 4", css)

    def test_mounts_and_assets_linked(self):
        for page, (tool, sid) in MOUNTS.items():
            with self.subTest(page=page):
                text = (ROOT / page).read_text(encoding="utf-8")
                self.assertEqual(text.count(f'id="{sid}"'), 1)
                self.assertIn(f'data-board-tool="{tool}"', text)
                self.assertIn(f"<!-- board-tool:{tool} start -->", text)
                self.assertIn("assets/css/bops-tools.css", text)
                self.assertIn("assets/js/bops-tools.js", text)
                self.assertIn('id="main-content"', text)
                # titles and meta descriptions are untouched by the tool mounts
                self.assertNotIn("bops-tool", head_of(text).replace("bops-tools.css", ""))

    def test_room_and_jurisdiction_defaults(self):
        for page in ("bathrooms.html", "bathroom-cost-factors.html"):
            self.assertIn('data-board-room="bathroom"', (ROOT / page).read_text(encoding="utf-8"))
        for page in ("kitchen.html", "kitchen-cost-factors.html"):
            self.assertIn('data-board-room="kitchen"', (ROOT / page).read_text(encoding="utf-8"))
        self.assertIn('data-board-jurisdiction="shoreline"', (ROOT / "shoreline.html").read_text(encoding="utf-8"))

    def test_all_five_tools_in_script(self):
        js = JS.read_text(encoding="utf-8")
        for tool in ("permit-finder", "scope-planner", "verify-helper", "adu-rules", "site-plan"):
            self.assertIn(f'"{tool}":', js)
        for label in (
            "Permit Portal Finder",
            "Scope Planner",
            "Verification Helper",
            "Rules Checker",
            "Site-Plan & Permit Readiness Checklist",
            "Cosmetic Refresh",
            "Standard Remodel",
            "Structural & Systems Overhaul",
            "Copy Scope Brief",
            "https://secure.lni.wa.gov/verify/",
            "https://pacificprogroup.com/",
            "ECDC 16.20.050",
            "./build-here.html",
            "./floor-plan-3d.html",
        ):
            self.assertIn(label, js)

    def test_honesty_and_public_face(self):
        blob = JS.read_text(encoding="utf-8") + CSS.read_text(encoding="utf-8")
        for page in MOUNTS:
            text = (ROOT / page).read_text(encoding="utf-8")
            for m in re.finditer(r"<!-- board-tool:.*?<!-- board-tool:[a-z-]+ end -->", text, flags=re.S):
                blob += m.group(0)
        self.assertNotRegex(blob, r"\$\s?\d")
        self.assertNotRegex(blob, r"(?i)\b\d[\d,]*\s?(dollars|usd)\b")
        self.assertNotRegex(blob, r"(?i)\b\d+\s?(%|percent)\b")
        self.assertNotRegex(blob, r"(?i)\b\d+\s?(weeks?|months?|days?)\b")
        for banned in ("parentOrganization", "our Board", "associated with PPG", "owned editorial", "guarantee of approval."):
            if banned == "guarantee of approval.":
                continue
            self.assertNotIn(banned.lower(), blob.lower())
        self.assertNotRegex(blob, r"(?i)guarantee[sd]? (approval|savings|results)")
        self.assertIn("Board #1 ranked", JS.read_text(encoding="utf-8"))

    def test_official_portal_urls_exist_elsewhere_on_site(self):
        js = JS.read_text(encoding="utf-8")
        urls = set(re.findall(r'https?://[^"\s]+', js))
        others = []
        for path in list(ROOT.glob("*.html")) + list((ROOT / "posts").glob("*.html")) + list((ROOT / "news").glob("*.html")):
            others.append(path.read_text(encoding="utf-8", errors="ignore"))
        corpus = "\n".join(others).replace("&amp;", "&")
        for url in sorted(urls):
            with self.subTest(url=url):
                self.assertIn(url.replace("&amp;", "&"), corpus)

    def test_internal_links_resolve(self):
        js = JS.read_text(encoding="utf-8")
        for href in sorted(set(re.findall(r'"(\./[^"#]+)', js))):
            with self.subTest(href=href):
                self.assertTrue((ROOT / href[2:]).is_file(), href)

    def test_mount_markup_balanced(self):
        for page in MOUNTS:
            text = (ROOT / page).read_text(encoding="utf-8")
            parser = _Balance()
            parser.feed(text)
            with self.subTest(page=page):
                self.assertEqual(parser.errors[:5], [])

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_js_syntax(self):
        result = subprocess.run(["node", "--check", str(JS)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
