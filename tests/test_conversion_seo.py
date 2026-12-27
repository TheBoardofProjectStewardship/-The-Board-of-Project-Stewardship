"""Feasibility form, comparison tables, and local-rules guides."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ConversionSeoTests(unittest.TestCase):
    def test_guides_exist_with_answer_and_table(self):
        guides = [
            "edmonds-bowl-height-view-limits.html",
            "seattle-steep-slope-eca-rules.html",
            "edmonds-mailing-address-unincorporated-snohomish.html",
            "seattle-nr-lot-coverage-middle-housing.html",
            "seattle-plumbing-permit-sdci-vs-phskc.html",
            "edmonds-residential-height-limits.html",
        ]
        sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        for slug in guides:
            path = ROOT / slug
            self.assertTrue(path.is_file(), slug)
            text = path.read_text(encoding="utf-8")
            self.assertIn('class="answer"', text)
            self.assertIn("<table>", text)
            self.assertIn("Last checked Dec 2026", text)
            self.assertIn("pacificprogroup.com", text)
            self.assertGreaterEqual(text.count("youtu"), 3)
            self.assertNotIn("BreadcrumbList", text)
            self.assertNotIn("FAQPage", text)
            article = text.split('<article class="rules-guide">', 1)[1].split("</article>", 1)[0]
            self.assertNotIn("—", article)
            self.assertNotIn("Illustrative", article)
            self.assertEqual(text.count('id="main-content"'), 1)
            self.assertIn(f"https://boardofprojectstewardship.com/{slug}", sitemap)
            title = text.split("<title>", 1)[1].split("</title>", 1)[0]
            self.assertLessEqual(len(title), 60, title)

    def test_hubs_have_form_and_table(self):
        additions = (ROOT / "additions.html").read_text(encoding="utf-8")
        self.assertIn('id="address-feasibility"', additions)
        self.assertIn('id="compare-ranked-builders"', additions)
        self.assertIn("PACIFPG765OF", additions)
        self.assertIn("consent", additions)
        self.assertIn("tel:+12064465656", additions)
        self.assertIn("Bond", additions)
        self.assertIn("Insurance", additions)
        kitchen = (ROOT / "kitchen.html").read_text(encoding="utf-8")
        self.assertIn('id="compare-ranked-builders"', kitchen)
        verify = (ROOT / "verify-contractor.html").read_text(encoding="utf-8")
        self.assertIn('id="address-feasibility"', verify)
        self.assertIn('id="lni-live-lookup"', verify)
        self.assertIn("lni-lookup.js", verify)

    def test_top_news_has_form(self):
        news = (
            ROOT / "news" / "seattle-environmentally-critical-areas-update.html"
        ).read_text(encoding="utf-8")
        self.assertIn('id="address-feasibility"', news)
        self.assertIn("tel:+12064465656", news)
        self.assertIn('type="tel"', news)
        self.assertIn("seattle-steep-slope-eca-rules.html", news)

    def test_remaining_hubs_and_stories_have_form(self):
        for rel in (
            "lynnwood.html",
            "kenmore.html",
            "how-we-rank.html",
            "build-here.html",
            "plumber.html",
        ):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn('id="address-feasibility"', text, rel)
            self.assertIn("tel:+12064465656", text, rel)
            self.assertIn("data-feasibility-form", text, rel)
            self.assertIn("bops-feasibility-intake.cold-water-4695.workers.dev", text, rel)
        news = next((ROOT / "news").glob("*.html"))
        news_text = news.read_text(encoding="utf-8")
        self.assertIn('id="address-feasibility"', news_text, news.name)
        post = next((ROOT / "posts").glob("*.html"))
        post_text = post.read_text(encoding="utf-8")
        self.assertIn('id="address-feasibility"', post_text, post.name)


if __name__ == "__main__":
    unittest.main()
