"""Homepage estimate calculator keeps Board planning figures and public-face copy."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class EstimateCalculatorTests(unittest.TestCase):
    def test_generator_keeps_planning_figures_without_source_line(self):
        import sys

        sys.path.insert(0, str(ROOT))
        import generate_site

        html = generate_site.feasibility_calculator_html()
        for needle in (
            "$5,000",
            "$6,000",
            "$12,000",
            "$7,000",
            "$15,000",
            "~$300/SF",
            "~$500/SF",
            "~$700/SF",
            "$45,000 Base",
            "about $45k",
            "$50k-$75k",
            "$75k+",
            "10 – 14 months",
            "4 – 6 months",
            "6 – 8 months",
            "4–8 months",
            "Planning estimate, not a bid.",
            "Enter square footage",
            'for="est_sqft"',
            'for="cb_feasibility"',
        ):
            self.assertIn(needle, html)
        self.assertNotIn("approved by PPG", html)
        self.assertNotIn("Pricing from the estimating template", html)
        self.assertNotIn("feas-source", html)
        self.assertNotIn("$62,000", html)
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn(html.strip(), home)
        self.assertIn("home-calc-toggle", home)
        js = (ROOT / "assets/js/site.js").read_text(encoding="utf-8")
        self.assertIn("Enter square footage", js)
        self.assertIn("sqft <= 0", js)

    def test_published_calculator_pages_match_generator(self):
        import sys

        sys.path.insert(0, str(ROOT))
        import generate_site

        block = generate_site.feasibility_calculator_html().strip()
        missing = []
        stale = []
        for path in list(ROOT.glob("*.html")) + list((ROOT / "posts").glob("*.html")) + list((ROOT / "news").glob("*.html")):
            text = path.read_text(encoding="utf-8")
            if 'id="feasibility-calculator"' not in text:
                continue
            if block not in text:
                stale.append(path.relative_to(ROOT).as_posix())
            if (
                "approved by PPG" in text
                or "approved by Pacific Pro Group" in text
                or "Pricing from the estimating template" in text
            ):
                missing.append(path.relative_to(ROOT).as_posix())
        self.assertEqual(stale, [])
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
