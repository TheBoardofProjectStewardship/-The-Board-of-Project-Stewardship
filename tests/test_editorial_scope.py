import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import editorial_scope as es  # noqa: E402


class EditorialScopeTest(unittest.TestCase):
    def test_scope_file_valid(self):
        scope = json.loads((ROOT / "data" / "editorial-scope.json").read_text(encoding="utf-8"))
        for key in ("rule", "seattle", "edmonds_area", "out_of_scope_examples"):
            self.assertIn(key, scope)

    def test_board_pages_exist(self):
        scope = es.load_scope()
        for slug in scope["seattle"]["board_pages"] + scope["edmonds_area"]["board_pages"]:
            self.assertTrue((ROOT / f"{slug}.html").is_file(), slug)

    def test_in_scope(self):
        for t in ("Kitchen remodel Ballard WA", "ADU permit Seattle SDCI", "Edmonds remodel contractor",
                  "Second-story addition West Seattle", "Basement finishing Mukilteo WA",
                  "Snohomish County PDS rule change for Esperance homeowners", "deck-permit-snohomish-county-esperance-wa", "home-addition-lake-forest-park-wa"):
            self.assertTrue(es.classify(t)["in_scope"], t)

    def test_out_of_scope(self):
        for t in ("Roof replacement Auburn WA", "Kitchen remodel Bellevue", "Deck permit Everett",
                  "King County permitting panel", "Seattle vs Kirkland ADU rules"):
            self.assertFalse(es.classify(t)["in_scope"], t)


if __name__ == "__main__":
    unittest.main()
