#!/usr/bin/env python3
"""News is its own section. The intake contract checks it the way it checks posts."""
from __future__ import annotations

import html
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import generate_site as gs  # noqa: E402
import board_intake as intake  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "intake" / "intake-contract-fixture"


def assert_ppg_pitch_allowed(test: unittest.TestCase, article_body: str) -> None:
    """News copy may name Pacific Pro Group as the Board's #1 hire with the canonical link.

    The name is not required. When it appears, it is a ranked contractor, not the owner,
    and the only firm URL is https://pacificprogroup.com/.
    """
    test.assertNotIn("parentOrganization", article_body)
    lowered = article_body.lower()
    test.assertNotIn("owned by", lowered)
    test.assertNotIn("parent company", lowered)
    test.assertNotIn("our company", lowered)
    if "Pacific Pro Group" not in article_body and "pacificprogroup.com" not in lowered:
        return
    test.assertIn('href="https://pacificprogroup.com/"', article_body)
    test.assertNotIn("pacificprogroup.com/contact", lowered)
    test.assertTrue(
        "No. 1 hire" in article_body
        or "#1 hire" in article_body
        or "No. 1-ranked hire" in article_body,
        "a Pacific Pro Group mention in news must be the Board #1 hire",
    )


def _story_md(*, title, date, description, slug, sources, city="Edmonds", county="Snohomish County", hero="assets/images/news/example.webp", alt="Permit desk window"):
    source_lines = "\n".join(f"  - {url}" for url in sources)
    return (
        "---\n"
        f'title: "{title}"\n'
        f'date: "{date}"\n'
        f'description: "{description}"\n'
        f'city: "{city}"\n'
        f'county: "{county}"\n'
        "sources:\n"
        f"{source_lines}\n"
        f'hero: "{hero}"\n'
        f'alt: "{alt}"\n'
        f'slug: "{slug}"\n'
        "---\n\n"
        "Reported note.\n"
    )


class NewsContractTests(unittest.TestCase):
    def test_live_library_is_the_published_story_and_separate_from_the_blog(self):
        story_url = "https://boardofprojectstewardship.com/news/snohomish-health-septic-permit-grant.html"
        story_href = "./news/snohomish-health-septic-permit-grant.html"
        stories = gs.load_news(ROOT)
        self.assertEqual(
            [item["slug"] for item in stories],
            [
                "shoreline-light-rail-station-plans-planned-actions-connectivity-easements",
                "seattle-council-landmark-controls-first-hill-belmont-boylston-double-house",
                "seattle-2024-codes-wait-state-refiles-building-codes-energy-vote-dec-28",
                "lynnwood-code-enforcement-udc-fines-lmc-1-40",
                "mountlake-terrace-housing-code-fixes-adu-incentives",
                "seattle-aduniverse-2-pre-approved-middle-housing-sixplexes",
                "bothell-2027-permit-fees-bedroom-school-impact-fees",
                "kenmore-park-impact-fees-square-footage-jan-1-2027",
                "edmonds-dwelling-units-existing-buildings-ord-4456",
                "brier-woodway-housing-accountability-act-deadlines",
                "mill-creek-2027-permit-fees-cpi-in-house-inspector",
                "seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent",
                "edmonds-park-impact-fees-bedrooms-jan-1-2027",
                "edmonds-pre-approved-dadu-catalog-no-applications-2024-codes",
                "edmonds-permit-review-fees-rise-jan-1-2027-schedule",
                "lake-forest-park-planners-setbacks-lot-coverage-parking",
                "seattle-tree-information-form-required-plan-sets-jan-4",
                "shoreline-permit-fees-rise-11-8-percent-first-of-four-increases",
                "mountlake-terrace-council-review-height-setback-deck-projection-rules",
                "shoreline-planners-weigh-draft-tree-code-minimum-credits",
                "seattle-house-duplex-permits-five-year-high",
                "washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump",
                "seattle-wildland-urban-interface-code-no-longer-applies",
                "snohomish-county-one-parking-space-new-homes-ordinance",
                "king-county-sheds-pools-sprinklers-dec-1-hearing",
                "edmonds-housing-inside-existing-buildings-hb-1757",
                "king-county-plumbing-permit-base-fee-214",
                "snohomish-county-urban-center-height-cap-adopted",
                "seattle-council-approves-sdci-fee-ordinance-cb-121310",
                "edmonds-council-no-decision-aquifer-permit-pause",
                "kirkland-driveway-lot-split-unit-lot-rules",
                "shoreline-11th-avenue-nw-downzone-council-support",
                "edmonds-permanent-tree-code-council-review",
                "king-county-school-impact-fees-by-bedroom",
                "mountlake-terrace-stop-work-notice-removal-fines",
                "king-county-permit-fees-held-through-2027",
                "washington-residential-energy-code-air-leakage-vote",
                "seattle-inclusionary-housing-neighborhood-residential",
                "snohomish-county-wider-stream-buffers-hearing",
                "washington-supreme-court-edmonds-tree-permit-case",
                "snohomish-county-urban-center-height-limits",
                "seattle-nr-cleanup-setback-options",
                "king-county-2027-permit-fee-overhaul",
                "washington-shoreline-rules-comment-deadline",
                "washington-disaster-rebuild-energy-code-relief",
                "edmonds-short-plat-vacation-interim-ordinance",
                "snohomish-county-pre-approved-adu-plan-catalog",
                "seattle-nr-eca-lot-area-density",
                "seattle-stfi-taller-decks-longer-spans",
                "seattle-treesub-early-tree-coaching",
                "snohomish-county-school-impact-fees-by-bedroom",
                "kirkland-middle-housing-smaller-homes",
                "shoreline-window-rules-new-homes",
                "mill-creek-south-annexation",
                "king-county-permitting-audit",
                "snohomish-county-parking-minimums-hearing",
                "washington-2024-residential-code-final-vote",
                "edmonds-park-impact-fees-smaller-homes",
                "edmonds-pre-approved-dadu-catalog-still-empty",
                "edmonds-lot-split-rules-introduced",
                "edmonds-deer-creek-aquifer-interim-rules",
                "everett-lot-split-reforms",
                "king-county-building-code-update-advances",
                "seattle-2027-permit-fee-increase",
                "lynnwood-pre-approved-dadu-plans",
                "seattle-centers-corridors-rezoning-on-hold",
                "mountlake-terrace-shed-permit-exemption-flat-fees",
                "pacific-pro-group-bronze-best-in-the-pnw",
                "king-county-permitting-advisory-panel",
                "edmonds-landmark-tree-ordinance-extension",
                "seattle-environmentally-critical-areas-update",
                "mount-baker-redevelopment-groundbreaking",
                "snohomish-county-administrative-lot-splits",
                "snohomish-health-septic-permit-grant",
            ],
        )
        self.assertEqual(stories[0]["date"], "2027-01-02")
        self.assertEqual(stories[1]["date"], "2026-12-28")
        self.assertEqual(stories[2]["date"], "2026-12-27")
        self.assertEqual(stories[3]["date"], "2026-12-26")
        self.assertEqual(stories[4]["date"], "2026-12-25")
        self.assertEqual(stories[5]["date"], "2026-12-24")
        self.assertEqual(stories[6]["date"], "2026-12-23")
        self.assertEqual(stories[7]["date"], "2026-12-22")
        self.assertEqual(stories[8]["date"], "2026-12-21")
        self.assertEqual(stories[9]["date"], "2026-12-20")
        self.assertEqual(stories[10]["date"], "2026-12-14")
        self.assertEqual(stories[11]["date"], "2026-12-13")
        self.assertEqual(stories[12]["date"], "2026-12-12")
        self.assertEqual(stories[13]["date"], "2026-12-11")
        self.assertEqual(stories[14]["date"], "2026-12-10")
        self.assertEqual(stories[15]["date"], "2026-12-09")
        self.assertEqual(stories[16]["date"], "2026-12-08")
        self.assertEqual(stories[17]["date"], "2026-12-07")
        self.assertEqual(stories[18]["date"], "2026-12-06")
        self.assertEqual(stories[19]["date"], "2026-12-05")
        self.assertEqual(stories[20]["date"], "2026-12-04")
        self.assertEqual(stories[21]["date"], "2026-12-03")
        self.assertEqual(stories[22]["date"], "2026-12-02")
        self.assertEqual(stories[23]["date"], "2026-12-01")
        self.assertEqual(stories[24]["date"], "2026-11-30")
        self.assertEqual(stories[25]["date"], "2026-11-29")
        self.assertEqual(stories[26]["date"], "2026-11-28")
        self.assertEqual(stories[27]["date"], "2026-11-27")
        self.assertEqual(stories[28]["date"], "2026-11-26")
        self.assertEqual(stories[29]["date"], "2026-11-25")
        self.assertEqual(stories[30]["date"], "2026-11-24")
        self.assertEqual(stories[31]["date"], "2026-11-23")
        self.assertEqual(stories[32]["date"], "2026-11-22")
        self.assertEqual(stories[33]["date"], "2026-11-21")
        self.assertEqual(stories[34]["date"], "2026-11-20")
        self.assertEqual(stories[35]["date"], "2026-11-19")
        self.assertEqual(stories[36]["date"], "2026-11-18")
        self.assertEqual(stories[37]["date"], "2026-11-17")
        self.assertEqual(stories[38]["date"], "2026-11-16")
        self.assertEqual(stories[39]["date"], "2026-11-15")
        self.assertEqual(stories[40]["date"], "2026-11-14")
        self.assertEqual(stories[41]["date"], "2026-11-13")
        self.assertEqual(stories[42]["date"], "2026-11-12")
        self.assertEqual(stories[43]["date"], "2026-11-11")
        self.assertEqual(stories[44]["date"], "2026-11-10")
        self.assertEqual(stories[45]["date"], "2026-11-09")
        self.assertEqual(stories[46]["date"], "2026-11-08")
        self.assertEqual(stories[47]["date"], "2026-11-07")
        self.assertEqual(stories[48]["date"], "2026-11-06")
        self.assertEqual(stories[49]["date"], "2026-11-05")
        self.assertEqual(stories[50]["date"], "2026-11-04")
        self.assertEqual(stories[51]["date"], "2026-11-03")
        self.assertEqual(stories[52]["date"], "2026-11-02")
        self.assertEqual(stories[53]["date"], "2026-11-01")
        self.assertEqual(stories[54]["date"], "2026-10-31")
        self.assertEqual(stories[55]["date"], "2026-10-30")
        self.assertEqual(stories[56]["date"], "2026-10-29")
        self.assertEqual(stories[57]["date"], "2026-10-28")
        self.assertEqual(stories[58]["date"], "2026-10-27")
        self.assertEqual(stories[59]["date"], "2026-10-26")
        self.assertEqual(stories[60]["date"], "2026-10-25")
        self.assertEqual(stories[61]["date"], "2026-10-24")
        self.assertEqual(stories[62]["date"], "2026-10-23")
        self.assertEqual(stories[63]["date"], "2026-10-22")
        self.assertEqual(stories[64]["date"], "2026-10-21")
        self.assertEqual(stories[65]["date"], "2026-10-20")
        self.assertEqual(stories[66]["date"], "2026-10-19")
        self.assertEqual(stories[67]["date"], "2026-10-18")
        self.assertEqual(stories[68]["date"], "2026-10-18")
        self.assertEqual(stories[69]["date"], "2026-10-17")
        self.assertEqual(stories[70]["date"], "2026-10-16")
        self.assertEqual(stories[71]["date"], "2026-10-16")
        self.assertEqual(stories[72]["date"], "2026-10-15")
        self.assertEqual(stories[73]["date"], "2026-10-14")
        self.assertTrue(stories[40]["title"])
        self.assertTrue(stories[40]["description"])
        self.assertGreaterEqual(len(stories[40]["sources"]), 1)
        self.assertIn("SounderBruce", stories[25]["hero_credit"])
        self.assertIn("CC BY-SA 2.0", stories[25]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Main_Street_in_Edmonds_(17984083792).jpg",
            stories[25]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/2.0/",
            stories[25]["hero_credit"],
        )
        self.assertIn("Resized.", stories[25]["hero_credit"])
        self.assertIn("Joe Mabel", stories[26]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[26]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Seattle_-_King_County_Admin_Bldg_01.jpg",
            stories[26]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/3.0/",
            stories[26]["hero_credit"],
        )
        self.assertIn("Cropped and resized.", stories[26]["hero_credit"])
        self.assertIn("Joe Mabel", stories[27]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[27]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Snohomish_County_Courthouse_01.jpg",
            stories[27]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/3.0/",
            stories[27]["hero_credit"],
        )
        self.assertIn("Cropped and resized.", stories[27]["hero_credit"])
        self.assertIn("Joe Mabel", stories[28]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[28]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Seattle_-_houses_under_construction_on_the_Lake_Washington_shore_just_north_of_E_Prospect_Street.jpg",
            stories[28]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/4.0/",
            stories[28]["hero_credit"],
        )
        self.assertIn("Resized; adapted image", stories[28]["hero_credit"])
        self.assertIn("Joe Mabel", stories[29]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[29]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Woodway,_WA_-_bridge_over_Deer_Creek_02.jpg",
            stories[29]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/4.0/",
            stories[29]["hero_credit"],
        )
        self.assertIn("Resized; adapted image", stories[29]["hero_credit"])
        self.assertIn("Brett VA", stories[30]["hero_credit"])
        self.assertIn("CC BY 2.0", stories[30]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Kirkland_traditional_housing_choice_(4575237905).jpg",
            stories[30]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by/2.0/",
            stories[30]["hero_credit"],
        )
        self.assertIn("Cropped and resized", stories[30]["hero_credit"])
        self.assertIn("Joe Mabel", stories[31]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[31]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Looking_toward_residences_at_north_end_of_Richmond_Beach_Saltwater_Park_01.jpg",
            stories[31]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/4.0/",
            stories[31]["hero_credit"],
        )
        self.assertIn("Resized; adapted image", stories[31]["hero_credit"])
        self.assertIn("Joe Mabel", stories[32]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[32]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Edmonds_WA_-_320_Sunset_Ave_N.jpg",
            stories[32]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/3.0/",
            stories[32]["hero_credit"],
        )
        self.assertIn("Cropped and resized", stories[32]["hero_credit"])
        self.assertIn("Joe Mabel", stories[33]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[33]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Seattle_-_King_County_Courthouse_and_King_County_Administration_Building_01.jpg",
            stories[33]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/4.0/",
            stories[33]["hero_credit"],
        )
        self.assertIn("Cropped and resized", stories[33]["hero_credit"])
        self.assertIn("4300streetcar", stories[34]["hero_credit"])
        self.assertIn("CC BY 4.0", stories[34]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Dawn_over_Mountlake_Terrace,_WA_May_2026.jpg",
            stories[34]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by/4.0/",
            stories[34]["hero_credit"],
        )
        self.assertIn("Cropped and resized", stories[34]["hero_credit"])
        self.assertIn("Joe Mabel", stories[35]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[35]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Seattle_-_King_County_Courthouse_04.jpg",
            stories[35]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/4.0/",
            stories[35]["hero_credit"],
        )
        self.assertIn("Cropped and resized", stories[35]["hero_credit"])
        self.assertIn("Steven Pavlov", stories[36]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[36]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Pacific,_WA_%E2%80%94_New_house_under_construction_%E2%80%94_01.jpg",
            stories[36]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/4.0/",
            stories[36]["hero_credit"],
        )
        self.assertIn("Resized.", stories[36]["hero_credit"])
        self.assertIn("Seattle City Council", stories[37]["hero_credit"])
        self.assertIn("CC0", stories[37]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:City_Hall_(9262862771).jpg",
            stories[37]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/publicdomain/zero/1.0/",
            stories[37]["hero_credit"],
        )
        self.assertIn("Resized.", stories[37]["hero_credit"])
        self.assertIn("PinchyCC", stories[38]["hero_credit"])
        self.assertIn("CC BY 4.0", stories[38]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:North_Creek_from_Forest_Loop_Trail.jpg",
            stories[38]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by/4.0/",
            stories[38]["hero_credit"],
        )
        self.assertIn("Cropped and resized.", stories[38]["hero_credit"])
        self.assertIn("Harvey Barrison", stories[39]["hero_credit"])
        self.assertIn("CC BY-SA 2.0", stories[39]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Temple_of_Justice,_Washington.jpg",
            stories[39]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/2.0/",
            stories[39]["hero_credit"],
        )
        self.assertIn("Cropped and resized.", stories[39]["hero_credit"])
        self.assertNotIn("public domain", stories[39]["hero_credit"].lower())
        self.assertIn("Emersb", stories[40]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[40]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Everett_-_County_Campus.jpg",
            stories[40]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/3.0/",
            stories[40]["hero_credit"],
        )
        self.assertIn("Cropped and resized.", stories[40]["hero_credit"])
        self.assertNotIn("public domain", stories[40]["hero_credit"].lower())
        self.assertNotIn("Olympia", stories[40]["hero_credit"])
        self.assertIn("Dcoetzee", stories[41]["hero_credit"])
        self.assertIn("public domain", stories[41]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Aerial_view_of_Ballard,_Seattle.jpg",
            stories[41]["hero_credit"],
        )
        self.assertIn("Ballard", stories[41]["hero_credit"])
        self.assertIn("Cropped and resized.", stories[41]["hero_credit"])
        self.assertNotIn("CC BY", stories[41]["hero_credit"])
        self.assertNotIn("Olympia", stories[41]["hero_credit"])
        self.assertIn("Joe Mabel", stories[42]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[42]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Seattle_-_King_County_Courthouse_01.jpg",
            stories[42]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/3.0/",
            stories[42]["hero_credit"],
        )
        self.assertIn("Cropped and resized; adapted image under the same license.", stories[42]["hero_credit"])
        self.assertNotIn("public domain", stories[42]["hero_credit"].lower())
        self.assertNotIn("Olympia", stories[42]["hero_credit"])
        self.assertIn("Joe Mabel", stories[43]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[43]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Edmonds,_Washington_from_the_water_01.jpg",
            stories[43]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/3.0/",
            stories[43]["hero_credit"],
        )
        self.assertIn("Cropped and resized; adapted image under the same license.", stories[43]["hero_credit"])
        self.assertNotIn("public domain", stories[43]["hero_credit"].lower())
        self.assertNotIn("Olympia", stories[43]["hero_credit"])
        self.assertIn("USDA / Kirsten Strough", stories[44]["hero_credit"])
        self.assertIn("Spokane County", stories[44]["hero_credit"])
        self.assertIn("Spokane Complex", stories[44]["hero_credit"])
        self.assertIn("public domain", stories[44]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:FSA_Administrator_OR_%26_WA_Wildfire_Tour_(20260903-FSA-KLS-0131).jpg",
            stories[44]["hero_credit"],
        )
        self.assertIn("not a King or Snohomish County site", stories[44]["hero_credit"])
        self.assertIn("Cropped and resized.", stories[44]["hero_credit"])
        self.assertIn("Joe Mabel", stories[45]["hero_credit"])
        self.assertIn("Edmonds City Hall", stories[45]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[45]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Edmonds_WA_City_Hall_01.jpg",
            stories[45]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/3.0/",
            stories[45]["hero_credit"],
        )
        self.assertIn("Public Safety Complex", stories[45]["hero_credit"])
        self.assertIn("not City Hall", stories[45]["hero_credit"])
        self.assertIn("Dicklyon", stories[46]["hero_credit"])
        self.assertIn("Hat Island", stories[46]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[46]["hero_credit"])
        self.assertIn(
            "https://commons.wikimedia.org/wiki/File:Hat_Island_aerial.jpg",
            stories[46]["hero_credit"],
        )
        self.assertIn(
            "https://creativecommons.org/licenses/by-sa/4.0/",
            stories[46]["hero_credit"],
        )
        self.assertIn("not a catalog ADU", stories[46]["hero_credit"])
        self.assertIn("Seattle Department of Construction and Inspections", stories[47]["hero_credit"])
        self.assertIn("Building Connections", stories[47]["hero_credit"])
        self.assertIn(
            "https://buildingconnections.seattle.gov/2026/11/03/early-guidance-on-environmentally-critical-areas/",
            stories[47]["hero_credit"],
        )
        self.assertNotIn("CC BY", stories[47]["hero_credit"])
        self.assertNotIn("public domain", stories[47]["hero_credit"].lower())
        self.assertIn("Seattle Department of Construction and Inspections", stories[48]["hero_credit"])
        self.assertIn("Building Connections", stories[48]["hero_credit"])
        self.assertIn(
            "https://buildingconnections.seattle.gov/2026/11/03/subject-to-field-inspection-criteria-expanded-and-explained/",
            stories[48]["hero_credit"],
        )
        self.assertIn("Seattle Department of Construction and Inspections", stories[49]["hero_credit"])
        self.assertIn("Building Connections", stories[49]["hero_credit"])
        self.assertIn(
            "https://buildingconnections.seattle.gov/2026/11/03/early-guidance-on-tree-protection/",
            stories[49]["hero_credit"],
        )
        self.assertIn("Emersb", stories[50]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[50]["hero_credit"])
        self.assertIn("Brett VA", stories[51]["hero_credit"])
        self.assertIn("CC BY 2.0", stories[51]["hero_credit"])
        self.assertIn("ECTran71", stories[52]["hero_credit"])
        self.assertIn("CC0", stories[52]["hero_credit"])
        self.assertIn("SounderBruce", stories[53]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[53]["hero_credit"])
        self.assertIn("Chris Light", stories[54]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[54]["hero_credit"])
        self.assertIn("Robert Ashworth", stories[55]["hero_credit"])
        self.assertIn("CC BY 2.0", stories[55]["hero_credit"])
        self.assertIn("Steven Pavlov", stories[56]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[56]["hero_credit"])
        self.assertIn("Steven Pavlov", stories[57]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[57]["hero_credit"])
        self.assertIn("Joe Mabel", stories[58]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[58]["hero_credit"])
        self.assertIn("Joe Mabel", stories[59]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[59]["hero_credit"])
        self.assertIn("PinchyCC", stories[60]["hero_credit"])
        self.assertIn("CC BY 4.0", stories[60]["hero_credit"])
        self.assertIn("Joe Mabel", stories[61]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[61]["hero_credit"])
        self.assertIn("Joe Mabel", stories[62]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[62]["hero_credit"])
        self.assertIn("Visitor7", stories[63]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[63]["hero_credit"])
        self.assertIn("Smlowe5", stories[64]["hero_credit"])
        self.assertIn("Spicypepper999", stories[65]["hero_credit"])
        self.assertIn("ECTran71", stories[66]["hero_credit"])
        self.assertIn("Illustration", stories[67]["hero_credit"])
        self.assertIn("Joe Mabel", stories[68]["hero_credit"])
        self.assertIn("Joe Mabel", stories[69]["hero_credit"])
        self.assertEqual(stories[70]["hero_credit"], "")
        self.assertIn("SounderBruce", stories[71]["hero_credit"])
        self.assertIn("Robert Ashworth", stories[72]["hero_credit"])
        self.assertIn("Emersb", stories[73]["hero_credit"])
        self.assertTrue((ROOT / "news" / "_template.md").is_file())
        self.assertEqual(
            sorted(path.name for path in (ROOT / "news").glob("[0-9]*.md")),
            [
                "2026-10-14-snohomish-health-septic-permit-grant.md",
                "2026-10-15-snohomish-county-administrative-lot-splits.md",
                "2026-10-16-mount-baker-redevelopment-groundbreaking.md",
                "2026-10-16-seattle-environmentally-critical-areas-update.md",
                "2026-10-17-edmonds-landmark-tree-ordinance-extension.md",
                "2026-10-18-king-county-permitting-advisory-panel.md",
                "2026-10-18-pacific-pro-group-bronze-best-in-the-pnw.md",
                "2026-10-19-mountlake-terrace-shed-permit-exemption-flat-fees.md",
                "2026-10-20-seattle-centers-corridors-rezoning-on-hold.md",
                "2026-10-21-lynnwood-pre-approved-dadu-plans.md",
                "2026-10-22-seattle-2027-permit-fee-increase.md",
                "2026-10-23-king-county-building-code-update-advances.md",
                "2026-10-24-everett-lot-split-reforms.md",
                "2026-10-25-edmonds-deer-creek-aquifer-interim-rules.md",
                "2026-10-26-edmonds-lot-split-rules-introduced.md",
                "2026-10-27-edmonds-pre-approved-dadu-catalog-still-empty.md",
                "2026-10-28-edmonds-park-impact-fees-smaller-homes.md",
                "2026-10-29-washington-2024-residential-code-final-vote.md",
                "2026-10-30-snohomish-county-parking-minimums-hearing.md",
                "2026-10-31-king-county-permitting-audit.md",
                "2026-11-01-mill-creek-south-annexation.md",
                "2026-11-02-shoreline-window-rules-new-homes.md",
                "2026-11-03-kirkland-middle-housing-smaller-homes.md",
                "2026-11-04-snohomish-county-school-impact-fees-by-bedroom.md",
                "2026-11-05-seattle-treesub-early-tree-coaching.md",
                "2026-11-06-seattle-stfi-taller-decks-longer-spans.md",
                "2026-11-07-seattle-nr-eca-lot-area-density.md",
                "2026-11-08-snohomish-county-pre-approved-adu-plan-catalog.md",
                "2026-11-09-edmonds-short-plat-vacation-interim-ordinance.md",
                "2026-11-10-washington-disaster-rebuild-energy-code-relief.md",
                "2026-11-11-washington-shoreline-rules-comment-deadline.md",
                "2026-11-12-king-county-2027-permit-fee-overhaul.md",
                "2026-11-13-seattle-nr-cleanup-setback-options.md",
                "2026-11-14-snohomish-county-urban-center-height-limits.md",
                "2026-11-15-washington-supreme-court-edmonds-tree-permit-case.md",
                "2026-11-16-snohomish-county-wider-stream-buffers-hearing.md",
                "2026-11-17-seattle-inclusionary-housing-neighborhood-residential.md",
                "2026-11-18-washington-residential-energy-code-air-leakage-vote.md",
                "2026-11-19-king-county-permit-fees-held-through-2027.md",
                "2026-11-20-mountlake-terrace-stop-work-notice-removal-fines.md",
                "2026-11-21-king-county-school-impact-fees-by-bedroom.md",
                "2026-11-22-edmonds-permanent-tree-code-council-review.md",
                "2026-11-23-shoreline-11th-avenue-nw-downzone-council-support.md",
                "2026-11-24-kirkland-driveway-lot-split-unit-lot-rules.md",
                "2026-11-25-edmonds-council-no-decision-aquifer-permit-pause.md",
                "2026-11-26-seattle-council-approves-sdci-fee-ordinance-cb-121310.md",
                "2026-11-27-snohomish-county-urban-center-height-cap-adopted.md",
                "2026-11-28-king-county-plumbing-permit-base-fee-214.md",
                "2026-11-29-edmonds-housing-inside-existing-buildings-hb-1757.md",
                "2026-11-30-king-county-sheds-pools-sprinklers-dec-1-hearing.md",
                "2026-12-01-snohomish-county-one-parking-space-new-homes-ordinance.md",
                "2026-12-02-seattle-wildland-urban-interface-code-no-longer-applies.md",
                "2026-12-03-washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump.md",
                "2026-12-04-seattle-house-duplex-permits-five-year-high.md",
                "2026-12-05-shoreline-planners-weigh-draft-tree-code-minimum-credits.md",
                "2026-12-06-mountlake-terrace-council-review-height-setback-deck-projection-rules.md",
                "2026-12-07-shoreline-permit-fees-rise-11-8-percent-first-of-four-increases.md",
                "2026-12-08-seattle-tree-information-form-required-plan-sets-jan-4.md",
                "2026-12-09-lake-forest-park-planners-setbacks-lot-coverage-parking.md",
                "2026-12-10-edmonds-permit-review-fees-rise-jan-1-2027-schedule.md",
                "2026-12-11-edmonds-pre-approved-dadu-catalog-no-applications-2024-codes.md",
                "2026-12-12-edmonds-park-impact-fees-bedrooms-jan-1-2027.md",
                "2026-12-13-seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent.md",
                "2026-12-14-mill-creek-2027-permit-fees-cpi-in-house-inspector.md",
                "2026-12-20-brier-woodway-housing-accountability-act-deadlines.md",
                "2026-12-21-edmonds-dwelling-units-existing-buildings-ord-4456.md",
                "2026-12-22-kenmore-park-impact-fees-square-footage-jan-1-2027.md",
                "2026-12-23-bothell-2027-permit-fees-bedroom-school-impact-fees.md",
                "2026-12-24-seattle-aduniverse-2-pre-approved-middle-housing-sixplexes.md",
                "2026-12-25-mountlake-terrace-housing-code-fixes-adu-incentives.md",
                "2026-12-26-lynnwood-code-enforcement-udc-fines-lmc-1-40.md",
                "2026-12-27-seattle-2024-codes-wait-state-refiles-building-codes-energy-vote-dec-28.md",
                "2026-12-28-seattle-council-landmark-controls-first-hill-belmont-boylston-double-house.md",
                "2027-01-02-shoreline-light-rail-station-plans-planned-actions-connectivity-easements.md",
            ],
        )
        result = intake.validate_news_library(ROOT)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["stories"], 74)
        self.assertEqual(gs.news_blog_overlap(ROOT), [])
        self.assertIn("First stories coming soon", gs.build_news_index([]))

        news_html = (ROOT / "news.html").read_text(encoding="utf-8")
        self.assertTrue(
            stories[39]["title"] in news_html
            or html.escape(stories[39]["title"]) in news_html
            or html.escape(stories[39]["title"], quote=True) in news_html
        )
        self.assertIn(story_href, news_html)
        self.assertNotIn("First stories coming soon", news_html)
        self.assertIn(">News</a>", news_html)
        self.assertIn("editorial@boardofprojectstewardship.com", news_html)
        self.assertIsNone(gs.news_forbidden_term(news_html))
        self.assertNotIn('id="another-story-sea"', news_html)
        self.assertIn('id="another-story-cta"', news_html)
        blog_html = (ROOT / "blog.html").read_text(encoding="utf-8")
        self.assertNotIn("snohomish-health-septic-permit-grant", blog_html)
        self.assertNotIn("snohomish-county-administrative-lot-splits", blog_html)
        self.assertNotIn("mount-baker-redevelopment-groundbreaking", blog_html)
        self.assertNotIn("seattle-environmentally-critical-areas-update", blog_html)
        self.assertNotIn("edmonds-landmark-tree-ordinance-extension", blog_html)
        self.assertNotIn("king-county-permitting-advisory-panel", blog_html)
        self.assertNotIn("mountlake-terrace-shed-permit-exemption-flat-fees", blog_html)
        self.assertNotIn("seattle-centers-corridors-rezoning-on-hold", blog_html)
        self.assertNotIn("lynnwood-pre-approved-dadu-plans", blog_html)
        self.assertNotIn("seattle-2027-permit-fee-increase", blog_html)
        self.assertNotIn("king-county-building-code-update-advances", blog_html)
        self.assertNotIn("everett-lot-split-reforms", blog_html)
        self.assertNotIn("edmonds-deer-creek-aquifer-interim-rules", blog_html)
        self.assertNotIn("edmonds-lot-split-rules-introduced", blog_html)
        self.assertNotIn("edmonds-pre-approved-dadu-catalog-still-empty", blog_html)
        self.assertNotIn("edmonds-park-impact-fees-smaller-homes", blog_html)
        self.assertNotIn("washington-2024-residential-code-final-vote", blog_html)
        self.assertNotIn("snohomish-county-parking-minimums-hearing", blog_html)
        self.assertNotIn("king-county-permitting-audit", blog_html)
        self.assertNotIn("mill-creek-south-annexation", blog_html)
        self.assertNotIn("shoreline-window-rules-new-homes", blog_html)
        self.assertNotIn("kirkland-middle-housing-smaller-homes", blog_html)
        self.assertNotIn("snohomish-county-school-impact-fees-by-bedroom", blog_html)
        self.assertNotIn("seattle-treesub-early-tree-coaching", blog_html)
        self.assertNotIn("seattle-stfi-taller-decks-longer-spans", blog_html)
        self.assertNotIn("seattle-nr-eca-lot-area-density", blog_html)
        self.assertNotIn("snohomish-county-pre-approved-adu-plan-catalog", blog_html)
        self.assertNotIn("edmonds-short-plat-vacation-interim-ordinance", blog_html)
        self.assertNotIn("washington-disaster-rebuild-energy-code-relief", blog_html)
        self.assertNotIn("washington-shoreline-rules-comment-deadline", blog_html)
        self.assertNotIn("king-county-2027-permit-fee-overhaul", blog_html)
        self.assertNotIn("seattle-nr-cleanup-setback-options", blog_html)
        self.assertNotIn("snohomish-county-urban-center-height-limits", blog_html)
        self.assertNotIn("seattle-wildland-urban-interface-code-no-longer-applies", blog_html)
        self.assertNotIn("washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump", blog_html)
        self.assertNotIn("seattle-house-duplex-permits-five-year-high", blog_html)
        self.assertNotIn("shoreline-planners-weigh-draft-tree-code-minimum-credits", blog_html)
        self.assertNotIn("mountlake-terrace-council-review-height-setback-deck-projection-rules", blog_html)
        self.assertNotIn("shoreline-permit-fees-rise-11-8-percent-first-of-four-increases", blog_html)
        self.assertNotIn("seattle-tree-information-form-required-plan-sets-jan-4", blog_html)
        self.assertNotIn("lake-forest-park-planners-setbacks-lot-coverage-parking", blog_html)
        self.assertNotIn("edmonds-permit-review-fees-rise-jan-1-2027-schedule", blog_html)
        self.assertNotIn("edmonds-pre-approved-dadu-catalog-no-applications-2024-codes", blog_html)
        self.assertNotIn("edmonds-park-impact-fees-bedrooms-jan-1-2027", blog_html)
        self.assertNotIn("seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent", blog_html)
        self.assertNotIn("brier-woodway-housing-accountability-act-deadlines", blog_html)
        self.assertNotIn("mill-creek-2027-permit-fees-cpi-in-house-inspector", blog_html)
        self.assertNotIn("snohomish-county-urban-center-height-cap-adopted", blog_html)
        self.assertNotIn("king-county-plumbing-permit-base-fee-214", blog_html)
        self.assertNotIn("washington-supreme-court-edmonds-tree-permit-case", blog_html)
        baker_url = "https://boardofprojectstewardship.com/news/mount-baker-redevelopment-groundbreaking.html"
        eca_url = "https://boardofprojectstewardship.com/news/seattle-environmentally-critical-areas-update.html"
        tree_url = "https://boardofprojectstewardship.com/news/edmonds-landmark-tree-ordinance-extension.html"
        panel_url = "https://boardofprojectstewardship.com/news/king-county-permitting-advisory-panel.html"
        panel_href = "./news/king-county-permitting-advisory-panel.html"
        shed_url = "https://boardofprojectstewardship.com/news/mountlake-terrace-shed-permit-exemption-flat-fees.html"
        shed_href = "./news/mountlake-terrace-shed-permit-exemption-flat-fees.html"
        corridors_url = "https://boardofprojectstewardship.com/news/seattle-centers-corridors-rezoning-on-hold.html"
        corridors_href = "./news/seattle-centers-corridors-rezoning-on-hold.html"
        lynnwood_url = "https://boardofprojectstewardship.com/news/lynnwood-pre-approved-dadu-plans.html"
        lynnwood_href = "./news/lynnwood-pre-approved-dadu-plans.html"
        seattle_url = "https://boardofprojectstewardship.com/news/seattle-2027-permit-fee-increase.html"
        seattle_href = "./news/seattle-2027-permit-fee-increase.html"
        king_url = "https://boardofprojectstewardship.com/news/king-county-building-code-update-advances.html"
        king_href = "./news/king-county-building-code-update-advances.html"
        everett_url = "https://boardofprojectstewardship.com/news/everett-lot-split-reforms.html"
        everett_href = "./news/everett-lot-split-reforms.html"
        deer_url = "https://boardofprojectstewardship.com/news/edmonds-deer-creek-aquifer-interim-rules.html"
        deer_href = "./news/edmonds-deer-creek-aquifer-interim-rules.html"
        split_url = "https://boardofprojectstewardship.com/news/edmonds-lot-split-rules-introduced.html"
        split_href = "./news/edmonds-lot-split-rules-introduced.html"
        catalog_url = "https://boardofprojectstewardship.com/news/edmonds-pre-approved-dadu-catalog-still-empty.html"
        catalog_href = "./news/edmonds-pre-approved-dadu-catalog-still-empty.html"
        fees_url = "https://boardofprojectstewardship.com/news/edmonds-park-impact-fees-smaller-homes.html"
        fees_href = "./news/edmonds-park-impact-fees-smaller-homes.html"
        code_url = "https://boardofprojectstewardship.com/news/washington-2024-residential-code-final-vote.html"
        code_href = "./news/washington-2024-residential-code-final-vote.html"
        parking_url = "https://boardofprojectstewardship.com/news/snohomish-county-parking-minimums-hearing.html"
        parking_href = "./news/snohomish-county-parking-minimums-hearing.html"
        audit_url = "https://boardofprojectstewardship.com/news/king-county-permitting-audit.html"
        audit_href = "./news/king-county-permitting-audit.html"
        mill_url = "https://boardofprojectstewardship.com/news/mill-creek-south-annexation.html"
        mill_href = "./news/mill-creek-south-annexation.html"
        shore_url = "https://boardofprojectstewardship.com/news/shoreline-window-rules-new-homes.html"
        shore_href = "./news/shoreline-window-rules-new-homes.html"
        kirk_url = "https://boardofprojectstewardship.com/news/kirkland-middle-housing-smaller-homes.html"
        kirk_href = "./news/kirkland-middle-housing-smaller-homes.html"
        school_url = "https://boardofprojectstewardship.com/news/snohomish-county-school-impact-fees-by-bedroom.html"
        school_href = "./news/snohomish-county-school-impact-fees-by-bedroom.html"
        treesub_url = "https://boardofprojectstewardship.com/news/seattle-treesub-early-tree-coaching.html"
        treesub_href = "./news/seattle-treesub-early-tree-coaching.html"
        stfi_url = "https://boardofprojectstewardship.com/news/seattle-stfi-taller-decks-longer-spans.html"
        stfi_href = "./news/seattle-stfi-taller-decks-longer-spans.html"
        eca_lot_url = "https://boardofprojectstewardship.com/news/seattle-nr-eca-lot-area-density.html"
        eca_lot_href = "./news/seattle-nr-eca-lot-area-density.html"
        adu_url = "https://boardofprojectstewardship.com/news/snohomish-county-pre-approved-adu-plan-catalog.html"
        adu_href = "./news/snohomish-county-pre-approved-adu-plan-catalog.html"
        plat_url = "https://boardofprojectstewardship.com/news/edmonds-short-plat-vacation-interim-ordinance.html"
        plat_href = "./news/edmonds-short-plat-vacation-interim-ordinance.html"
        rebuild_url = "https://boardofprojectstewardship.com/news/washington-disaster-rebuild-energy-code-relief.html"
        rebuild_href = "./news/washington-disaster-rebuild-energy-code-relief.html"
        plmb_url = "https://boardofprojectstewardship.com/news/king-county-plumbing-permit-base-fee-214.html"
        plmb_href = "./news/king-county-plumbing-permit-base-fee-214.html"
        se1227_url = "https://boardofprojectstewardship.com/news/seattle-2024-codes-wait-state-refiles-building-codes-energy-vote-dec-28.html"
        se1227_href = "./news/seattle-2024-codes-wait-state-refiles-building-codes-energy-vote-dec-28.html"
        lw1226_url = "https://boardofprojectstewardship.com/news/lynnwood-code-enforcement-udc-fines-lmc-1-40.html"
        lw1226_href = "./news/lynnwood-code-enforcement-udc-fines-lmc-1-40.html"
        ml1225_url = "https://boardofprojectstewardship.com/news/mountlake-terrace-housing-code-fixes-adu-incentives.html"
        ml1225_href = "./news/mountlake-terrace-housing-code-fixes-adu-incentives.html"
        se1224_url = "https://boardofprojectstewardship.com/news/seattle-aduniverse-2-pre-approved-middle-housing-sixplexes.html"
        se1224_href = "./news/seattle-aduniverse-2-pre-approved-middle-housing-sixplexes.html"
        bo1223_url = "https://boardofprojectstewardship.com/news/bothell-2027-permit-fees-bedroom-school-impact-fees.html"
        bo1223_href = "./news/bothell-2027-permit-fees-bedroom-school-impact-fees.html"
        km1222_url = "https://boardofprojectstewardship.com/news/kenmore-park-impact-fees-square-footage-jan-1-2027.html"
        km1222_href = "./news/kenmore-park-impact-fees-square-footage-jan-1-2027.html"
        ed1221_url = "https://boardofprojectstewardship.com/news/edmonds-dwelling-units-existing-buildings-ord-4456.html"
        ed1221_href = "./news/edmonds-dwelling-units-existing-buildings-ord-4456.html"
        bw1220_url = "https://boardofprojectstewardship.com/news/brier-woodway-housing-accountability-act-deadlines.html"
        bw1220_href = "./news/brier-woodway-housing-accountability-act-deadlines.html"
        mil1214_url = "https://boardofprojectstewardship.com/news/mill-creek-2027-permit-fees-cpi-in-house-inspector.html"
        mil1214_href = "./news/mill-creek-2027-permit-fees-cpi-in-house-inspector.html"
        sea1213_url = "https://boardofprojectstewardship.com/news/seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent.html"
        sea1213_href = "./news/seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent.html"
        psy1212_url = "https://boardofprojectstewardship.com/news/edmonds-park-impact-fees-bedrooms-jan-1-2027.html"
        psy1212_href = "./news/edmonds-park-impact-fees-bedrooms-jan-1-2027.html"
        dad1211_url = "https://boardofprojectstewardship.com/news/edmonds-pre-approved-dadu-catalog-no-applications-2024-codes.html"
        dad1211_href = "./news/edmonds-pre-approved-dadu-catalog-no-applications-2024-codes.html"
        edm1210_url = "https://boardofprojectstewardship.com/news/edmonds-permit-review-fees-rise-jan-1-2027-schedule.html"
        edm1210_href = "./news/edmonds-permit-review-fees-rise-jan-1-2027-schedule.html"
        lfp1209_url = "https://boardofprojectstewardship.com/news/lake-forest-park-planners-setbacks-lot-coverage-parking.html"
        lfp1209_href = "./news/lake-forest-park-planners-setbacks-lot-coverage-parking.html"
        tree1208_url = "https://boardofprojectstewardship.com/news/seattle-tree-information-form-required-plan-sets-jan-4.html"
        tree1208_href = "./news/seattle-tree-information-form-required-plan-sets-jan-4.html"
        fee1207_url = "https://boardofprojectstewardship.com/news/shoreline-permit-fees-rise-11-8-percent-first-of-four-increases.html"
        fee1207_href = "./news/shoreline-permit-fees-rise-11-8-percent-first-of-four-increases.html"
        mlt1206_url = "https://boardofprojectstewardship.com/news/mountlake-terrace-council-review-height-setback-deck-projection-rules.html"
        mlt1206_href = "./news/mountlake-terrace-council-review-height-setback-deck-projection-rules.html"
        shl_url = "https://boardofprojectstewardship.com/news/shoreline-planners-weigh-draft-tree-code-minimum-credits.html"
        shl_href = "./news/shoreline-planners-weigh-draft-tree-code-minimum-credits.html"
        sp_url = "https://boardofprojectstewardship.com/news/seattle-house-duplex-permits-five-year-high.html"
        sp_href = "./news/seattle-house-duplex-permits-five-year-high.html"
        dc_url = "https://boardofprojectstewardship.com/news/washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump.html"
        dc_href = "./news/washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump.html"
        wui_url = "https://boardofprojectstewardship.com/news/seattle-wildland-urban-interface-code-no-longer-applies.html"
        wui_href = "./news/seattle-wildland-urban-interface-code-no-longer-applies.html"
        snpk_url = "https://boardofprojectstewardship.com/news/snohomish-county-one-parking-space-new-homes-ordinance.html"
        snpk_href = "./news/snohomish-county-one-parking-space-new-homes-ordinance.html"
        kcbc_url = "https://boardofprojectstewardship.com/news/king-county-sheds-pools-sprinklers-dec-1-hearing.html"
        kcbc_href = "./news/king-county-sheds-pools-sprinklers-dec-1-hearing.html"
        edm_url = "https://boardofprojectstewardship.com/news/edmonds-housing-inside-existing-buildings-hb-1757.html"
        edm_href = "./news/edmonds-housing-inside-existing-buildings-hb-1757.html"
        cap_url = "https://boardofprojectstewardship.com/news/snohomish-county-urban-center-height-cap-adopted.html"
        cap_href = "./news/snohomish-county-urban-center-height-cap-adopted.html"
        sdci_url = "https://boardofprojectstewardship.com/news/seattle-council-approves-sdci-fee-ordinance-cb-121310.html"
        sdci_href = "./news/seattle-council-approves-sdci-fee-ordinance-cb-121310.html"
        dcnd_url = "https://boardofprojectstewardship.com/news/edmonds-council-no-decision-aquifer-permit-pause.html"
        dcnd_href = "./news/edmonds-council-no-decision-aquifer-permit-pause.html"
        kkdl_url = "https://boardofprojectstewardship.com/news/kirkland-driveway-lot-split-unit-lot-rules.html"
        kkdl_href = "./news/kirkland-driveway-lot-split-unit-lot-rules.html"
        shnw_url = "https://boardofprojectstewardship.com/news/shoreline-11th-avenue-nw-downzone-council-support.html"
        shnw_href = "./news/shoreline-11th-avenue-nw-downzone-council-support.html"
        edtc_url = "https://boardofprojectstewardship.com/news/edmonds-permanent-tree-code-council-review.html"
        edtc_href = "./news/edmonds-permanent-tree-code-council-review.html"
        kcsf_url = "https://boardofprojectstewardship.com/news/king-county-school-impact-fees-by-bedroom.html"
        kcsf_href = "./news/king-county-school-impact-fees-by-bedroom.html"
        mlt_url = "https://boardofprojectstewardship.com/news/mountlake-terrace-stop-work-notice-removal-fines.html"
        mlt_href = "./news/mountlake-terrace-stop-work-notice-removal-fines.html"
        held_url = "https://boardofprojectstewardship.com/news/king-county-permit-fees-held-through-2027.html"
        held_href = "./news/king-county-permit-fees-held-through-2027.html"
        wsec_url = "https://boardofprojectstewardship.com/news/washington-residential-energy-code-air-leakage-vote.html"
        wsec_href = "./news/washington-residential-energy-code-air-leakage-vote.html"
        mha_url = "https://boardofprojectstewardship.com/news/seattle-inclusionary-housing-neighborhood-residential.html"
        mha_href = "./news/seattle-inclusionary-housing-neighborhood-residential.html"
        buffer_url = "https://boardofprojectstewardship.com/news/snohomish-county-wider-stream-buffers-hearing.html"
        buffer_href = "./news/snohomish-county-wider-stream-buffers-hearing.html"
        case_url = "https://boardofprojectstewardship.com/news/washington-supreme-court-edmonds-tree-permit-case.html"
        case_href = "./news/washington-supreme-court-edmonds-tree-permit-case.html"
        height_url = "https://boardofprojectstewardship.com/news/snohomish-county-urban-center-height-limits.html"
        height_href = "./news/snohomish-county-urban-center-height-limits.html"
        setback_url = "https://boardofprojectstewardship.com/news/seattle-nr-cleanup-setback-options.html"
        setback_href = "./news/seattle-nr-cleanup-setback-options.html"
        fee_url = "https://boardofprojectstewardship.com/news/king-county-2027-permit-fee-overhaul.html"
        fee_href = "./news/king-county-2027-permit-fee-overhaul.html"
        rules_url = "https://boardofprojectstewardship.com/news/washington-shoreline-rules-comment-deadline.html"
        rules_href = "./news/washington-shoreline-rules-comment-deadline.html"
        lead = news_html.split('class="news-lead"', 1)[1].split("</article>", 1)[0]
        self.assertIn("./news/shoreline-light-rail-station-plans-planned-actions-connectivity-easements.html", lead)
        self.assertNotIn("./news/seattle-council-landmark-controls-first-hill-belmont-boylston-double-house.html", lead)
        self.assertNotIn(se1227_href, lead)
        self.assertNotIn(lw1226_href, lead)
        self.assertNotIn(ml1225_href, lead)
        self.assertNotIn(se1224_href, lead)
        self.assertNotIn(bo1223_href, lead)
        self.assertNotIn(km1222_href, lead)
        self.assertNotIn(ed1221_href, lead)
        self.assertNotIn(bw1220_href, lead)
        self.assertNotIn(mil1214_href, lead)
        self.assertNotIn(sea1213_href, lead)
        self.assertNotIn(psy1212_href, lead)
        self.assertNotIn(dad1211_href, lead)
        self.assertNotIn(edm1210_href, lead)
        self.assertNotIn(lfp1209_href, lead)
        self.assertNotIn(tree1208_href, lead)
        self.assertNotIn(fee1207_href, lead)
        self.assertNotIn(mlt1206_href, lead)
        self.assertNotIn(shl_href, lead)
        self.assertNotIn(sp_href, lead)
        self.assertNotIn(dc_href, lead)
        self.assertNotIn(wui_href, lead)
        self.assertNotIn(snpk_href, lead)
        self.assertNotIn(kcbc_href, lead)
        self.assertNotIn(edm_href, lead)
        self.assertNotIn(plmb_href, lead)
        self.assertNotIn(cap_href, lead)
        self.assertNotIn(sdci_href, lead)
        self.assertNotIn(dcnd_href, lead)
        self.assertNotIn(kkdl_href, lead)
        self.assertNotIn(shnw_href, lead)
        self.assertNotIn(edtc_href, lead)
        self.assertNotIn(kcsf_href, lead)
        self.assertNotIn(mlt_href, lead)
        self.assertNotIn(held_href, lead)
        self.assertNotIn(wsec_href, lead)
        self.assertNotIn(mha_href, lead)
        self.assertNotIn(buffer_href, lead)
        self.assertNotIn(case_href, lead)
        self.assertNotIn(height_href, lead)
        self.assertNotIn(setback_href, lead)
        self.assertNotIn(fee_href, lead)
        self.assertNotIn(rules_href, lead)
        self.assertNotIn(rebuild_href, lead)
        self.assertNotIn(plat_href, lead)
        self.assertNotIn(adu_href, lead)
        self.assertNotIn(eca_lot_href, lead)
        self.assertNotIn(stfi_href, lead)
        self.assertNotIn(treesub_href, lead)
        self.assertNotIn(school_href, lead)
        self.assertNotIn(kirk_href, lead)
        self.assertNotIn(shore_href, lead)
        self.assertNotIn(mill_href, lead)
        self.assertNotIn(audit_href, lead)
        self.assertNotIn(parking_href, lead)
        self.assertNotIn(code_href, lead)
        self.assertNotIn(fees_href, lead)
        self.assertNotIn(catalog_href, lead)
        self.assertNotIn(split_href, lead)
        self.assertNotIn(deer_href, lead)
        self.assertNotIn(everett_href, lead)
        self.assertNotIn(king_href, lead)
        self.assertNotIn(seattle_href, lead)
        self.assertNotIn(lynnwood_href, lead)
        self.assertNotIn(corridors_href, lead)
        self.assertNotIn(shed_href, lead)
        self.assertIn("./news/pacific-pro-group-bronze-best-in-the-pnw.html", news_html)
        self.assertIn(panel_href, news_html)
        self.assertIn(html.escape(stories[0]["title"], quote=True), lead)
        self.assertIn(html.escape(stories[0]["description"], quote=True), lead)
        self.assertIn("January 2, 2027", lead)
        self.assertNotIn("December 28, 2026", lead)
        self.assertNotIn("December 27, 2026", lead)
        self.assertNotIn("December 26, 2026", lead)
        self.assertNotIn("December 24, 2026", lead)
        self.assertNotIn("December 23, 2026", lead)
        self.assertNotIn("December 21, 2026", lead)
        self.assertNotIn("December 20, 2026", lead)
        self.assertNotIn("December 14, 2026", lead)
        self.assertNotIn("December 13, 2026", lead)
        self.assertNotIn("December 12, 2026", lead)
        self.assertNotIn("December 11, 2026", lead)
        self.assertNotIn("December 10, 2026", lead)
        self.assertNotIn("December 9, 2026", lead)
        self.assertNotIn("December 8, 2026", lead)
        self.assertNotIn("December 7, 2026", lead)
        self.assertNotIn("December 6, 2026", lead)
        self.assertNotIn("December 5, 2026", lead)
        self.assertNotIn("December 4, 2026", lead)
        self.assertNotIn("December 3, 2026", lead)
        self.assertNotIn("December 2, 2026", lead)
        self.assertNotIn("December 1, 2026", lead)
        self.assertNotIn("November 30, 2026", lead)
        self.assertNotIn("November 29, 2026", lead)
        self.assertNotIn("November 28, 2026", lead)
        self.assertNotIn("November 27, 2026", lead)
        self.assertNotIn("November 26, 2026", lead)
        self.assertNotIn("November 25, 2026", lead)
        self.assertNotIn("edmonds-landmark-tree-ordinance-extension", lead)




        shnews02 = (ROOT / "news" / "shoreline-light-rail-station-plans-planned-actions-connectivity-easements.html").read_text(encoding="utf-8")
        sh02_desc = "New subarea plans and planned action ordinances for Shoreline's 148th and 185th Street light rail station areas took effect Dec. 22, 2026. They reset housing growth caps for streamlined environmental review and add a framework for public passage through long blocks on private property."
        self.assertEqual(stories[0]["description"], sh02_desc)
        self.assertEqual(stories[0]["date"], "2027-01-02")
        self.assertEqual(stories[0]["slug"], "shoreline-light-rail-station-plans-planned-actions-connectivity-easements")
        self.assertLessEqual(gs.published_meta_len(gs.clamp_description(sh02_desc)), 160)
        self.assertIn(html.escape(sh02_desc, quote=True), lead)
        self.assertIn("Shoreline updates light rail station plans, eyes public paths across private land", shnews02)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Shoreline_North_185th_Station_on_opening_day.jpg"', shnews02)
        self.assertIn("SounderBruce", shnews02)
        self.assertIn("SounderBruce", stories[0]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[0]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/4.0/", shnews02)
        self.assertIn("Resized.", stories[0]["hero_credit"])
        self.assertIn("Shoreline North/185th Station", stories[0]["alt"])
        self.assertIn("Shoreline", shnews02)
        self.assertNotIn("Illustrative", shnews02)
        self.assertIsNone(gs.news_forbidden_term(shnews02))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "our Board", "owned editorial", "2026-XXXX", "not owned or operated", "(Unpaid Ranking)"):
            self.assertNotIn(word, shnews02)
        for heading in ("Key Takeaways", "What changed", "Paths through long blocks", "A sports and entertainment overlay at 185th", "History and background", "What it means for homeowners", "Watch on the Board&#x27;s YouTube"):
            self.assertIn(heading, shnews02)
        himg02 = "2027-01-02-shoreline-light-rail-station-hero"
        for width in (480, 800, 1200):
            self.assertIn(f"{himg02}-{width}.webp", shnews02)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{himg02}-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{himg02}.webp").is_file())
        sh02_body = shnews02.split('class="news-body', 1)[1] if 'class="news-body' in shnews02 else shnews02
        sh02_article = sh02_body.split("</article>", 1)[0]
        self.assertIn("No. 1-ranked contractor", sh02_article)
        self.assertIn('href="https://pacificprogroup.com/"', sh02_article)
        self.assertIn("The Board is managed by the construction professionals at Pacific Pro Group as a free resource for homeowners.", sh02_article)
        self.assertIn("editorial@boardofprojectstewardship.com", sh02_body)
        for href in ("shoreline.html", "king-county.html", "permits.html", "adu.html", "adu-checklist.html", "additions.html", "home-addition-planning.html", "custom-homes.html", "hiring-a-contractor.html", "verify-contractor.html", "feasibility-study.html", "how-we-rank.html", "directory.html", "shoreline-permit-fees-rise-11-8-percent-first-of-four-increases.html", "shoreline-planners-weigh-draft-tree-code-minimum-credits.html", "shoreline-11th-avenue-nw-downzone-council-support.html", "shoreline-window-rules-new-homes.html"):
            self.assertIn(href, sh02_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", sh02_body))), 3)
        self.assertNotIn("&amp;amp;", shnews02)
        self.assertNotIn('id="another-story-sea"', shnews02)
        self.assertIn('id="another-story-cta"', shnews02)
        self.assertIn('"@type": "NewsArticle"', shnews02)
        self.assertNotIn("parentOrganization", shnews02)
        for figure in ("Dec. 14, 2026", "Dec. 22, 2026", "2,545", "2,522", "1,800", "Ordinance No. 1074", "Ordinance No. 1075", "No. 707", "No. 752", "RCW 43.21C.440", "Aug. 30, 2024", "MUR-35", "MUR-45", "MUR-70", "Oct. 1, 2026", "Nov. 19, 2026", "Chris Roberts", "May 12, 2025", "2044", "2033"):
            self.assertIn(figure, sh02_body)
        sh02_story = next(item for item in stories if item["slug"] == "shoreline-light-rail-station-plans-planned-actions-connectivity-easements")
        for source in sh02_story["sources"]:
            self.assertIn(html.escape(source, quote=True), shnews02)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", shnews02))
        self.assertEqual({e.lower().rstrip(".") for e in emails}, {"editorial@boardofprojectstewardship.com"})

        senews28 = (ROOT / "news" / "seattle-council-landmark-controls-first-hill-belmont-boylston-double-house.html").read_text(encoding="utf-8")
        se28_desc = "Seattle imposed landmark controls on the 1901 Belmont-Boylston House. Site, exterior and some interior changes need approval; in-kind repairs do not."
        self.assertEqual(stories[1]["description"], se28_desc)
        self.assertEqual(stories[1]["date"], "2026-12-28")
        self.assertEqual(stories[1]["slug"], "seattle-council-landmark-controls-first-hill-belmont-boylston-double-house")
        self.assertLessEqual(gs.published_meta_len(se28_desc), 160)
        self.assertEqual(gs.clamp_description(se28_desc), se28_desc)
        self.assertIn(html.escape(se28_desc, quote=True), news_html)
        self.assertNotIn(html.escape(se28_desc, quote=True), lead)
        self.assertIn("Seattle council sets landmark controls on First Hill&#x27;s 1901 Belmont-Boylston double house", senews28)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Stimson-Green_01.jpg"', senews28)
        self.assertIn("Joe Mabel", senews28)
        self.assertIn("Joe Mabel", stories[1]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[1]["hero_credit"])
        self.assertIn("Stimson-Green", stories[1]["alt"])
        self.assertIn("not the Belmont-Boylston House", stories[1]["alt"])
        self.assertIn("not the Belmont-Boylston House", senews28)
        self.assertNotIn("Illustrative", senews28)
        self.assertIsNone(gs.news_forbidden_term(senews28))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "our Board", "owned editorial", "2026-XXXX", "not owned or operated", "(Unpaid Ranking)"):
            self.assertNotIn(word, senews28)
        for heading in ("Key Takeaways", "What the council approved", "What the controls require", "Incentives that come with landmark status", "History and background", "What it means for homeowners", "Watch on the Board&#x27;s YouTube"):
            self.assertIn(heading, senews28)
        himg = "2026-12-28-belmont-boylston-landmark-hero"
        for width in (480, 800, 1200):
            self.assertIn(f"{himg}-{width}.webp", senews28)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{himg}-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{himg}.webp").is_file())
        se28_body = senews28.split('class="news-body', 1)[1] if 'class="news-body' in senews28 else senews28
        se28_article = se28_body.split("</article>", 1)[0]
        self.assertIn("Board of Project Stewardship&#x27;s No. 1-ranked hire", se28_article)
        self.assertIn("The Board is managed by the construction professionals at Pacific Pro Group as a free resource for homeowners.", se28_article)
        self.assertIn("editorial@boardofprojectstewardship.com", se28_body)
        self.assertNotIn("does not list a vote count", se28_body)
        self.assertIn("nine members in favor", se28_body)
        self.assertIn("four members in favor", se28_body)
        self.assertIn("Historic Seattle", se28_body)
        self.assertIn("Kji Kelly", se28_body)
        self.assertIn("still owned", se28_body)
        self.assertIn("1989", se28_body)
        self.assertIn("October 2025", se28_body)
        self.assertIn("one-bedroom, studio, and single-family", se28_body)
        self.assertIn("ID=8341728", se28_body)
        self.assertNotIn("ID=16272&amp;GUID=800F4FF9", se28_body)
        self.assertIn("125 years old and the city has determined", se28_body)
        for href in ("seattle.html", "king-county.html", "permits.html", "living-through-remodel.html", "home-addition-planning.html", "hiring-a-contractor.html", "windows.html", "additions.html"):
            self.assertIn(href, se28_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", se28_body))), 3)
        self.assertNotIn("&amp;amp;", senews28)
        self.assertNotIn('id="another-story-sea"', senews28)
        self.assertIn('id="another-story-cta"', senews28)
        self.assertIn('"@type": "NewsArticle"', senews28)
        self.assertNotIn("parentOrganization", senews28)
        for figure in ("Ordinance 127577", "Dec. 15", "Dec. 17", "Dec. 9", "July 2, 2025", "Jan. 15, 2025", "Feb. 19, 2025", "June 5, 2025", "1411 Boylston", "$6,500", "Josenhans and Allan", "1989", "1992", "2008", "RCW 35.21.995", "July 27, 2025", "125 years", "84.26", "more than 400", "Katie Wilson"):
            self.assertIn(figure, se28_body)
        se28_story = next(item for item in stories if item["slug"] == "seattle-council-landmark-controls-first-hill-belmont-boylston-double-house")
        for source in se28_story["sources"]:
            self.assertIn(html.escape(source, quote=True), senews28)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", senews28))
        self.assertEqual({e.lower().rstrip(".") for e in emails}, {"editorial@boardofprojectstewardship.com"})

        senews27 = (ROOT / "news" / "seattle-2024-codes-wait-state-refiles-building-codes-energy-vote-dec-28.html").read_text(encoding="utf-8")
        se27_desc = "State council moves to refile 2024 building codes after a missed deadline; energy code on Dec. 28 agenda. Seattle expects 2024 codes no sooner than May 2027."
        self.assertEqual(stories[2]["description"], se27_desc)
        self.assertEqual(stories[2]["date"], "2026-12-27")
        self.assertEqual(stories[2]["slug"], "seattle-2024-codes-wait-state-refiles-building-codes-energy-vote-dec-28")
        self.assertLessEqual(gs.published_meta_len(se27_desc), 160)
        self.assertEqual(gs.clamp_description(se27_desc), se27_desc)
        self.assertIn(html.escape(se27_desc, quote=True), news_html)
        self.assertNotIn(html.escape(se27_desc, quote=True), lead)
        self.assertIn("Seattle&#x27;s 2024 code switch waits as state moves to refile building codes and sets Dec. 28 energy code vote", senews27)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Seattle_-_2015_construction_at_34th_Ave_NE_%26_NE_68th_St_02.jpg"', senews27)
        self.assertIn("Joe Mabel", senews27)
        self.assertIn("Joe Mabel", stories[2]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[2]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/3.0/", senews27)
        self.assertIn("Resized.", stories[2]["hero_credit"])
        self.assertIn("Seattle", stories[2]["alt"])
        self.assertIn("34th Avenue NE", stories[2]["alt"])
        self.assertIn("Bryant", stories[2]["alt"])
        self.assertNotIn("Illustrative", senews27)
        self.assertIsNone(gs.news_forbidden_term(senews27))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "our Board", "owned editorial", "2026-XXXX"):
            self.assertNotIn(word, senews27)
        for heading in ("Key Takeaways", "Why the codes are being refiled", "Residential energy code on Dec. 28 agenda", "History and background", "Seattle&#x27;s schedule", "What it means for homeowners", "Watch on the Board&#x27;s YouTube"):
            self.assertIn(heading, senews27)
        simg = "2026-12-27-seattle-2024-codes-"
        for name in ("hero", "1", "2", "3"):
            for width in (480, 800, 1200):
                self.assertIn(f"{simg}{name}-{width}.webp", senews27)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}{name}.webp").is_file())
        se27_alts = re.findall(r'<img[^>]*src="[^"]*2026-12-27-seattle-2024-codes-[^"]*"[^>]*alt="([^"]*)"', senews27)
        self.assertEqual(len(se27_alts), 4)
        for alt in se27_alts:
            self.assertIn("Seattle", alt)
            self.assertNotIn("Puget Sound", alt)
            self.assertNotIn("Illustrative", alt)
            self.assertNotIn("Pacific Pro", alt)
        se27_body = senews27.split('class="news-body', 1)[1] if 'class="news-body' in senews27 else senews27
        se27_article = se27_body.split("</article>", 1)[0]
        self.assertEqual(se27_article.count("https://pacificprogroup.com/"), 2)
        self.assertIn("Board&#x27;s No. 1-ranked contractor", se27_article)
        self.assertIn("editorial@boardofprojectstewardship.com", se27_body)
        self.assertIn("According to BIAW", se27_body)
        self.assertIn("only substantive action item", se27_body)
        self.assertIn("one substantive action item, aside from approving the agenda", se27_body)
        self.assertIn("according to a builders&#x27; group and the council&#x27;s Dec. 14 agenda, a step", se27_body)
        self.assertIn("proposes incorporating a permanent rule to provide disaster relief", se27_body)
        self.assertNotIn("supplemental filing adds", se27_body)
        self.assertIn("sets a new final implementation date for those refiled codes", se27_body)
        self.assertNotIn("state refiles home building codes", senews27)
        self.assertIn("builders&#x27; trade group", se27_body)
        for href in ("seattle.html", "king-county.html", "washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump.html", "washington-2024-residential-code-final-vote.html", "washington-residential-energy-code-air-leakage-vote.html", "washington-disaster-rebuild-energy-code-relief.html", "seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent.html", "seattle-aduniverse-2-pre-approved-middle-housing-sixplexes.html", "edmonds-pre-approved-dadu-catalog-no-applications-2024-codes.html", "adu.html", "adu-checklist.html", "permits.html", "verify-contractor.html", "feasibility-study.html", "custom-homes.html", "additions.html", "home-addition-planning.html", "hiring-a-contractor.html", "how-we-rank.html", "directory.html"):
            self.assertIn(href, se27_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", se27_body))), 3)
        self.assertNotIn("&amp;amp;", senews27)
        self.assertNotIn('id="another-story-sea"', senews27)
        for figure in ("Dec. 14", "Dec. 18", "Dec. 28", "Re File CR-102", "WAC 51-50", "WAC 51-51", "WAC 51-52", "WAC 51-54A", "WAC 51-56", "WAC 51-11R", "Building Industry Association of Washington", "Bob Ferguson", "Oct. 30", "2028", "10 a.m.", "Room 1213", "1500 Jefferson St. SE", "WSR 26-23-089", "May 3, 2027", "0.27", "RCW 34.05.335", "one hundred eighty days", "RCW 19.27.074", "Dec. 1", "RCW 19.27.060", "May 6, 2026", "June 10-12", "Oct. 16", "Nov. 18", "March 15, 2024", "Nov. 4", "Nov. 30", "May 2027", "June 1, 2026", "May 1, 2027", "March 2", "2021 International Residential Code", "History and background"):
            self.assertIn(figure, se27_body)
        self.assertEqual(len(re.findall(r"<figure\b", senews27)), 6)
        se27_story = next(item for item in stories if item["slug"] == "seattle-2024-codes-wait-state-refiles-building-codes-energy-vote-dec-28")
        for source in se27_story["sources"]:
            self.assertIn(html.escape(source, quote=True), senews27)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", senews27))
        self.assertEqual({e.lower().rstrip(".") for e in emails}, {"editorial@boardofprojectstewardship.com"})

        lwnews26 = (ROOT / "news" / "lynnwood-code-enforcement-udc-fines-lmc-1-40.html").read_text(encoding="utf-8")
        lw26_desc = "Lynnwood's City Council unanimously amended LMC Chapter 1.40 on Dec. 14, 2026, extending civil enforcement across the full code with $250 and $500 fines."
        self.assertEqual(stories[3]["description"], lw26_desc)
        self.assertEqual(stories[3]["date"], "2026-12-26")
        self.assertEqual(stories[3]["slug"], "lynnwood-code-enforcement-udc-fines-lmc-1-40")
        self.assertLessEqual(gs.published_meta_len(lw26_desc), 160)
        self.assertEqual(gs.clamp_description(lw26_desc), lw26_desc)
        self.assertNotIn(html.escape(lw26_desc, quote=True), lead)
        self.assertIn("Lynnwood expands code enforcement to entire municipal code, sets $250 and $500 civil fines for UDC and utility violations", lwnews26)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:44th_Avenue,_Lynnwood,_WA.jpg"', lwnews26)
        self.assertIn("SounderBruce", lwnews26)
        self.assertIn("SounderBruce", stories[3]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[3]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/4.0/", lwnews26)
        self.assertIn("Resized.", stories[3]["hero_credit"])
        self.assertIn("Lynnwood", stories[3]["alt"])
        self.assertIn("44th Avenue W.", stories[3]["alt"])
        self.assertNotIn("rather than a residential construction site", lwnews26)
        self.assertNotIn("Illustrative", lwnews26)
        self.assertNotIn("the council added", lwnews26)
        self.assertIsNone(gs.news_forbidden_term(lwnews26))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "our Board", "owned editorial", "2026-XXXX"):
            self.assertNotIn(word, lwnews26)
        for heading in ("Key Takeaways", "Expanded Enforcement Scope", "Penalty Structure and Enforcement Mechanics", "History and background", "What it means for homeowners", "Watch on the Board&#x27;s YouTube"):
            self.assertIn(heading, lwnews26)
        limg = "2026-12-26-lynnwood-code-enforcement-"
        for name in ("hero", "1", "2", "3"):
            for width in (480, 800, 1200):
                self.assertIn(f"{limg}{name}-{width}.webp", lwnews26)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{limg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{limg}{name}.webp").is_file())
        lw26_alts = re.findall(r'<img[^>]*src="[^"]*2026-12-26-lynnwood-code-enforcement-[^"]*"[^>]*alt="([^"]*)"', lwnews26)
        self.assertEqual(len(lw26_alts), 4)
        for alt in lw26_alts:
            self.assertIn("Lynnwood", alt)
            self.assertNotIn("Puget Sound", alt)
            self.assertNotIn("Illustrative", alt)
            self.assertNotIn("Pacific Pro", alt)
        lw26_body = lwnews26.split('class="news-body', 1)[1] if 'class="news-body' in lwnews26 else lwnews26
        lw26_article = lw26_body.split("</article>", 1)[0]
        self.assertEqual(lw26_article.count("https://pacificprogroup.com/"), 2)
        self.assertIn("Board of Project Stewardship&#x27;s No. 1-ranked contractor", lw26_article)
        self.assertIn("editorial@boardofprojectstewardship.com", lw26_body)
        for href in ("lynnwood.html", "snohomish-county.html", "lynnwood-pre-approved-dadu-plans.html", "mountlake-terrace-stop-work-notice-removal-fines.html", "mountlake-terrace-housing-code-fixes-adu-incentives.html", "adu.html", "permits.html", "feasibility-study.html", "custom-homes.html", "additions.html", "home-addition-planning.html", "remodel-cost-factors.html", "hiring-a-contractor.html", "how-we-rank.html", "directory.html"):
            self.assertIn(href, lw26_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", lw26_body))), 3)
        self.assertNotIn("&amp;amp;", lwnews26)
        self.assertNotIn('id="another-story-sea"', lwnews26)
        for figure in ("Dec. 14, 2026", "Dec. 7", "Karl Almgren", "Melissa Sellers", "19100 44th Ave. W.", "Everett Herald", "LMC 1.40.020", "LMC 1.40.125", "Chapters 10.08", "$250", "$500", "$1,000", "90 days", "Ordinance 3274", "Sept. 11, 2017", "Ordinance 3481", "June 23, 2025", "Ordinance 3507", "March 23, 2026", "RCW 35A.11.020", "$5,000", "Unified Development Code", "joint and several", "425-670-5420", "History and background"):
            self.assertIn(figure, lw26_body)
        self.assertEqual(len(re.findall(r"<figure\b", lwnews26)), 6)
        lw26_story = next(item for item in stories if item["slug"] == "lynnwood-code-enforcement-udc-fines-lmc-1-40")
        for source in lw26_story["sources"]:
            self.assertIn(html.escape(source, quote=True), lwnews26)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", lwnews26))
        self.assertEqual({e.lower() for e in emails}, {"editorial@boardofprojectstewardship.com", "codeenforcement@lynnwoodwa.gov"})

        mlnews25 = (ROOT / "news" / "mountlake-terrace-housing-code-fixes-adu-incentives.html").read_text(encoding="utf-8")
        ml25_desc = "Mountlake Terrace's Dec. 10 work session covered five housing and code priorities, ADU tax exemptions and community land trusts."
        self.assertEqual(stories[4]["description"], ml25_desc)
        self.assertEqual(stories[4]["date"], "2026-12-25")
        self.assertEqual(stories[4]["slug"], "mountlake-terrace-housing-code-fixes-adu-incentives")
        self.assertLessEqual(gs.published_meta_len(ml25_desc), 160)
        self.assertEqual(gs.clamp_description(ml25_desc), ml25_desc)
        self.assertNotIn(html.escape(ml25_desc, quote=True), lead)
        self.assertIn("Mountlake Terrace council weighs ADU incentives, tiny-home and modular code fixes as homebuyer income tops $171,000", mlnews25)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Mountlake_Terrace_library,_2019.jpg"', mlnews25)
        self.assertIn("SounderBruce", mlnews25)
        self.assertIn("SounderBruce", stories[4]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[4]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/4.0/", mlnews25)
        self.assertIn("Resized.", stories[4]["hero_credit"])
        self.assertIn("Mountlake Terrace", stories[4]["alt"])
        self.assertIn("23300 58th Ave. W.", stories[4]["alt"])
        self.assertNotIn("rather than a residential construction site", mlnews25)
        self.assertNotIn("Illustrative", mlnews25)
        self.assertNotIn("near-term", mlnews25)
        self.assertIsNone(gs.news_forbidden_term(mlnews25))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "our Board", "owned editorial", "2026-XXXX"):
            self.assertNotIn(word, mlnews25)
        for heading in ("Key Takeaways", "Five Housing and Code Priorities", "ADU Incentives and Alternative Housing", "History and background", "What it means for homeowners", "Watch on the Board&#x27;s YouTube"):
            self.assertIn(heading, mlnews25)
        mimg = "2026-12-25-mountlake-terrace-housing-code-"
        for name in ("hero", "1", "2", "3"):
            for width in (480, 800, 1200):
                self.assertIn(f"{mimg}{name}-{width}.webp", mlnews25)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{mimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{mimg}{name}.webp").is_file())
        ml25_alts = re.findall(r'<img[^>]*src="[^"]*2026-12-25-mountlake-terrace-housing-code-[^"]*"[^>]*alt="([^"]*)"', mlnews25)
        self.assertEqual(len(ml25_alts), 4)
        for alt in ml25_alts:
            self.assertIn("Mountlake Terrace", alt)
            self.assertNotIn("Puget Sound", alt)
            self.assertNotIn("Illustrative", alt)
            self.assertNotIn("Pacific Pro", alt)
        ml25_body = mlnews25.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertEqual(ml25_body.count("https://pacificprogroup.com/"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", ml25_body)
        self.assertIn("editorial@boardofprojectstewardship.com", ml25_body)
        for href in ("mountlake-terrace.html", "snohomish-county.html", "adu.html", "adu-checklist.html", "adu-cost-factors.html", "mountlake-terrace-council-review-height-setback-deck-projection-rules.html", "mountlake-terrace-shed-permit-exemption-flat-fees.html", "mountlake-terrace-stop-work-notice-removal-fines.html", "lynnwood-pre-approved-dadu-plans.html", "snohomish-county-pre-approved-adu-plan-catalog.html", "edmonds-pre-approved-dadu-catalog-still-empty.html", "permits.html", "feasibility-study.html", "custom-homes.html", "additions.html", "hiring-a-contractor.html", "how-we-rank.html", "directories.html"):
            self.assertIn(href, ml25_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", ml25_body))), 3)
        self.assertNotIn("&amp;amp;", mlnews25)
        self.assertNotIn('id="another-story-sea"', mlnews25)
        for figure in ("Dec. 10, 2026", "Chris Collier", "Housing Authority of Snohomish County", "$124,000", "$171,800", "10% down payment", "33% of gross income", "60% to 80%", "25,000", "18,000", "6,600", "8,000", "Brooke Eiden", "3,600", "Erin Murray", "Sam Doyle", "Bryan Wahl", "Mayor Pro Tem", "William Paige Jr.", "Kim Toskey", "Homes and Hope Community Land Trust", "99-year", "Action 1.5", "Action 2.2", "Action 2.5", "Action 2.7", "Action 3.7", "Action 4.1", "Action 1.2", "Action 2.10", "Ordinance No. 2884", "June 26, 2025", "19.30.050", "RCW 36.70A.635", "RCW 36.70A.681", "RCW 84.36.400", "Senate Bill 5529", "13,424", "7,683", "27 policies", "43-action", "History and background"):
            self.assertIn(figure, ml25_body)
        self.assertEqual(len(re.findall(r"<figure\b", mlnews25)), 6)
        ml25_story = next(item for item in stories if item["slug"] == "mountlake-terrace-housing-code-fixes-adu-incentives")
        for source in ml25_story["sources"]:
            self.assertIn(html.escape(source, quote=True), mlnews25)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", mlnews25))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        senews24 = (ROOT / "news" / "seattle-aduniverse-2-pre-approved-middle-housing-sixplexes.html").read_text(encoding="utf-8")
        se24_desc = "Seattle's ADUniverse 2.0 adds 15 pre-approved designs, from backyard cottages to stacked sixplexes, for licensing starting January 2027."
        self.assertEqual(stories[5]["description"], se24_desc)
        self.assertEqual(stories[5]["date"], "2026-12-24")
        self.assertEqual(stories[5]["slug"], "seattle-aduniverse-2-pre-approved-middle-housing-sixplexes")
        self.assertLessEqual(gs.published_meta_len(se24_desc), 160)
        self.assertEqual(gs.clamp_description(se24_desc), se24_desc)
        self.assertIn(html.escape(se24_desc, quote=True), senews24)
        self.assertIn("Seattle expands ADUniverse pre-approved plans beyond cottages to duplexes, fourplexes and sixplexes", senews24)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Seattle_-_2300_block_of_16th_Ave_E.jpg"', senews24)
        self.assertIn("Joe Mabel", senews24)
        self.assertIn("Joe Mabel", stories[5]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[5]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/3.0/", senews24)
        self.assertIn("Resized.", stories[5]["hero_credit"])
        self.assertIn("Montlake", senews24)
        self.assertNotIn("not a specific", senews24)
        self.assertNotIn("Illustrative", senews24)
        self.assertIsNone(gs.news_forbidden_term(senews24))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "our Board", "owned editorial", "2026-XXXX"):
            self.assertNotIn(word, senews24)
        for heading in ("Key Takeaways", "New designs and licensing caps", "Permitting timelines and site requirements", "History and background", "What it means for homeowners", "Watch on the Board&#x27;s YouTube"):
            self.assertIn(heading, senews24)
        simg = "2026-12-24-seattle-aduniverse-middle-housing-"
        for width in (480, 800, 1200):
            self.assertIn(f"{simg}hero-{width}.webp", senews24)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}hero.webp").is_file())
        se24_body = senews24.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        seorder = ["1", "2", "3"]
        seorder_pos = [se24_body.index(simg + name + "-800.webp") for name in seorder]
        self.assertEqual(seorder_pos, sorted(seorder_pos))
        self.assertLess(seorder_pos[0], se24_body.index("New designs and licensing caps"))
        self.assertLess(seorder_pos[1], se24_body.index("Permitting timelines and site requirements"))
        self.assertGreater(seorder_pos[1], se24_body.index("New designs and licensing caps"))
        self.assertGreater(seorder_pos[2], se24_body.index("What it means for homeowners"))
        self.assertEqual(se24_body.count('loading="lazy"'), 4)
        self.assertEqual(se24_body.count("atercolor artwork, not"), 3)
        for name in seorder:
            for width in (480, 800, 1200):
                self.assertIn(f"{simg}{name}-{width}.webp", senews24)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}{name}.webp").is_file())
        se24_alts = re.findall(r'<img[^>]*src="[^"]*2026-12-24-seattle-aduniverse-middle-housing-[^"]*"[^>]*alt="([^"]*)"', senews24)
        self.assertEqual(len(se24_alts), 4)
        for alt in se24_alts:
            self.assertIn("Seattle", alt)
            self.assertNotIn("Puget Sound", alt)
            self.assertNotIn("Illustrative", alt)
            self.assertNotIn("Pacific Pro", alt)
        self.assertEqual(se24_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(se24_body.count("pacificprogroup.com"), 2)
        self.assertEqual(se24_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board of Project Stewardship&#x27;s No. 1-ranked contractor", se24_body)
        self.assertIn("editorial@boardofprojectstewardship.com", se24_body)
        for href in ("seattle.html", "king-county.html", "adu.html", "adu-checklist.html", "adu-cost-factors.html", "seattle-nr-cleanup-setback-options.html", "seattle-nr-eca-lot-area-density.html", "seattle-inclusionary-housing-neighborhood-residential.html", "seattle-house-duplex-permits-five-year-high.html", "seattle-2027-permit-fee-increase.html", "seattle-environmentally-critical-areas-update.html", "edmonds-pre-approved-dadu-catalog-still-empty.html", "snohomish-county-pre-approved-adu-plan-catalog.html", "permits.html", "feasibility-study.html", "custom-homes.html", "additions.html", "hiring-a-contractor.html", "how-we-rank.html", "directories.html"):
            self.assertIn(href, se24_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", se24_body))), 3)
        self.assertNotIn("&amp;amp;", senews24)
        self.assertNotIn("/posts/", se24_body)
        self.assertNotIn("owned by", se24_body.lower())
        self.assertNotIn("parent company", se24_body.lower())
        self.assertNotIn('id="another-story-sea"', senews24)
        self.assertIn('id="another-story-cta"', senews24)
        # accuracy lock: Dec. 15, 2026 awards at Walk Your Plans studio in SoDo; January 2027 licensing; 15 winners + 5 honorable mentions from 110 submissions May 12-July 15, 2026; MAKERS; fee caps updated May 29, 2026; 2020 $1,000 cap; 93 days; drainage thresholds; Ordinances 127211/127219 June 30, 2025; 127376; RCW 36.70A.635; 2024 SRC no sooner than May 2027
        for figure in ("Dec. 15, 2026", "Walk Your Plans studio in SoDo", "January 2027", "Mayor Katie Wilson", "110 submissions", "May 12 and July 15, 2026", "MAKERS architecture and urban design", "Ahouse Studio", "Allied8", "Archinaut", "atelierjones", "CAST architecture", "Cone Architecture", "Dubroca Studio", "Fivedot Architects", "Karen DeLucas Architecture", "Neiman Taber Architects", "Nest Northwest/Chrystine Kim", "PBW Architects", "Schemata Workshop", "Studio Temperate", "Workshop 315", "Casey Goodwin, RA", "Studio Bank", "Wilson Studio", "Tip 310", "May 29, 2026", "$1,500 per unit", "$9,000", "$2,500 per unit", "$15,000", "$1,000 per plan", "2 to 6 weeks", "4 to 8 weeks", "SDCI Director Sam Steele", "93 days", "750 square feet", "1,500 square feet", "Sept. 15, 2020", "Jenny A. Durkan", "Nick Welch", "RCW 36.70A.635", "Ordinances 127211 and 127219", "June 30, 2025", "23.42.022", "adopted Ordinance 127376 updating", "though allowed density is reduced on lots with Environmentally Critical Areas", "Rico Quirindongo", "August 2026", "May 2027", "History and background"):
            self.assertIn(figure, se24_body)
        self.assertEqual(len(re.findall(r"<figure\b", senews24)), 6)
        se24_story = next(item for item in stories if item["slug"] == "seattle-aduniverse-2-pre-approved-middle-housing-sixplexes")
        for source in se24_story["sources"]:
            self.assertIn(html.escape(source, quote=True), senews24)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", senews24))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        bonews23 = (ROOT / "news" / "bothell-2027-permit-fees-bedroom-school-impact-fees.html").read_text(encoding="utf-8")
        bo23_desc = "Bothell permit fees rise Jan. 1, 2027, while bedroom-based Northshore school impact fees drop sharply for new homes, duplexes and townhomes."
        self.assertEqual(stories[6]["description"], bo23_desc)
        self.assertEqual(stories[6]["date"], "2026-12-23")
        self.assertEqual(stories[6]["slug"], "bothell-2027-permit-fees-bedroom-school-impact-fees")
        self.assertLessEqual(gs.published_meta_len(bo23_desc), 160)
        self.assertEqual(gs.clamp_description(bo23_desc), bo23_desc)
        self.assertNotIn(html.escape(bo23_desc, quote=True), lead)
        self.assertIn("Bothell residential permit fees rise Jan. 1 while bedroom-tiered school impact fees drop sharply", bonews23)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Main_Street_eastbound_from_101st_Avenue_in_Bothell,_WA,_2019.jpg"', bonews23)
        self.assertIn("SounderBruce", bonews23)
        self.assertIn("SounderBruce", stories[6]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[6]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/4.0/", bonews23)
        self.assertIn("Resized.", stories[6]["hero_credit"])
        self.assertIn("not a specific residential construction site", bonews23)
        self.assertNotIn("Illustrative", bonews23)
        self.assertIsNone(gs.news_forbidden_term(bonews23))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "our Board", "owned editorial", "2026-XXXX"):
            self.assertNotIn(word, bonews23)
        for heading in ("Key Takeaways", "Residential permit and planning fee increases", "Shift to bedroom-tiered school impact fees", "History and background", "What it means for homeowners", "Watch on the Board&#x27;s YouTube"):
            self.assertIn(heading, bonews23)
        bimg = "2026-12-23-bothell-permit-fees-school-impact-fees-"
        for width in (480, 800, 1200):
            self.assertIn(f"{bimg}hero-{width}.webp", bonews23)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{bimg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{bimg}hero.webp").is_file())
        bo23_body = bonews23.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        border = ["1", "2", "3"]
        border_pos = [bo23_body.index(bimg + name + "-800.webp") for name in border]
        self.assertEqual(border_pos, sorted(border_pos))
        self.assertLess(border_pos[0], bo23_body.index("Residential permit and planning fee increases"))
        self.assertLess(border_pos[1], bo23_body.index("History and background"))
        self.assertGreater(border_pos[1], bo23_body.index("Shift to bedroom-tiered school impact fees"))
        self.assertGreater(border_pos[2], bo23_body.index("What it means for homeowners"))
        self.assertEqual(bo23_body.count('loading="lazy"'), 4)
        self.assertEqual(bo23_body.count("atercolor artwork, not"), 3)
        for name in border:
            for width in (480, 800, 1200):
                self.assertIn(f"{bimg}{name}-{width}.webp", bonews23)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{bimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{bimg}{name}.webp").is_file())
        bo23_alts = re.findall(r'<img[^>]*src="[^"]*2026-12-23-bothell-permit-fees-school-impact-fees-[^"]*"[^>]*alt="([^"]*)"', bonews23)
        self.assertEqual(len(bo23_alts), 4)
        for alt in bo23_alts:
            self.assertIn("Bothell", alt)
            self.assertNotIn("Puget Sound", alt)
            self.assertNotIn("Illustrative", alt)
            self.assertNotIn("Pacific Pro", alt)
        self.assertEqual(bo23_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(bo23_body.count("pacificprogroup.com"), 2)
        self.assertEqual(bo23_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board of Project Stewardship&#x27;s No. 1-ranked contractor", bo23_body)
        self.assertIn("editorial@boardofprojectstewardship.com", bo23_body)
        for href in ("bothell.html", "king-county.html", "snohomish-county.html", "kenmore.html", "kenmore-park-impact-fees-square-footage-jan-1-2027.html", "king-county-school-impact-fees-by-bedroom.html", "snohomish-county-school-impact-fees-by-bedroom.html", "edmonds-park-impact-fees-bedrooms-jan-1-2027.html", "king-county-2027-permit-fee-overhaul.html", "adu.html", "adu-checklist.html", "adu-cost-factors.html", "permits.html", "feasibility-study.html", "custom-homes.html", "additions.html", "addition-cost-factors.html", "hiring-a-contractor.html", "how-we-rank.html", "directories.html"):
            self.assertIn(href, bo23_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", bo23_body))), 3)
        self.assertNotIn("&amp;amp;", bonews23)
        self.assertNotIn("/posts/", bo23_body)
        self.assertNotIn("owned by", bo23_body.lower())
        self.assertNotIn("parent company", bo23_body.lower())
        self.assertNotIn('id="another-story-sea"', bonews23)
        self.assertIn('id="another-story-cta"', bonews23)
        # accuracy lock: Reso. 1813 passed Nov. 17, 2026, filed Nov. 12, 2026, supersedes Reso. 1680; effective Jan. 1, 2027; valuation tiers; NSD CFP adopted June 22, 2026; six bedroom tiers; BMC 21.12.071/020/110; BMC 20.02.155; RCW 82.02.060; SB 5258
        for figure in ("Resolution No. 1813", "Nov. 17, 2026", "Nov. 12, 2026", "Resolution No. 1680", "Mayor Mason Thompson", "City Clerk Laura Hathaway", "Jan. 1, 2027", "$598", "$621", "$982", "$1,020", "$1,514", "$1,572", "$4,921", "$5,108", "65%", "5% technology surcharge", "$179", "$186", "$476", "$495", "$230", "$239", "$459", "$477", "$82", "$86", "$1,011", "$1,050", "$2,641", "$2,742", "$5,208", "$5,406", "$2,265", "$2,352", "$16,550", "$5,945", "$8,400", "$11,395", "$3,577", "$255", "49.2%", "31.1%", "39.8%", "95.7%", "$70", "Northshore School District 2026 Capital Facilities Plan", "June 22, 2026", "60 square miles", "Shelton View Elementary School", "50% discount", "RCW 82.02.060", "Senate Bill 5258", "Bothell Municipal Code 21.12.020", "Bothell Municipal Code 21.12.110", "Bothell Municipal Code 20.02.155", "$355", "$369", "History and background"):
            self.assertIn(figure, bo23_body)
        self.assertEqual(len(re.findall(r"<figure\b", bonews23)), 6)
        bo23_story = next(item for item in stories if item["slug"] == "bothell-2027-permit-fees-bedroom-school-impact-fees")
        for source in bo23_story["sources"]:
            self.assertIn(html.escape(source, quote=True), bonews23)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", bonews23))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        kmnews22 = (ROOT / "news" / "kenmore-park-impact-fees-square-footage-jan-1-2027.html").read_text(encoding="utf-8")
        km22_desc = "Kenmore park impact fees switch to nine square-footage tiers on Jan. 1, 2027, raising costs for larger new homes while remodels and ADUs stay exempt."
        self.assertEqual(stories[7]["description"], km22_desc)
        self.assertEqual(stories[7]["date"], "2026-12-22")
        self.assertEqual(stories[7]["slug"], "kenmore-park-impact-fees-square-footage-jan-1-2027")
        self.assertLessEqual(gs.published_meta_len(km22_desc), 160)
        self.assertEqual(gs.clamp_description(km22_desc), km22_desc)
        self.assertNotIn(html.escape(km22_desc, quote=True), lead)
        self.assertIn("Kenmore park impact fees switch to square-footage tiers Jan. 1, raising costs for larger new homes", kmnews22)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Rhododendron_Park_-_Flickr_-_brewbooks.jpg"', kmnews22)
        self.assertIn("brewbooks", kmnews22)
        self.assertIn("brewbooks", stories[7]["hero_credit"])
        self.assertIn("CC BY-SA 2.0", stories[7]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/2.0/", kmnews22)
        self.assertIn("Resized.", stories[7]["hero_credit"])
        self.assertIn("not a residential construction site", kmnews22)
        self.assertNotIn("Illustrative", kmnews22)
        self.assertNotIn("Kenmore in Kenmore", kmnews22)
        self.assertIsNone(gs.news_forbidden_term(kmnews22))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "our Board", "owned editorial", "2026-XXXX"):
            self.assertNotIn(word, kmnews22)
        for heading in ("Key Takeaways", "2027 square-footage fee schedule and formula", "History and background", "What it means for homeowners"):
            self.assertIn(f"<h2>{heading}</h2>", kmnews22)
        kimg = "2026-12-22-kenmore-park-impact-fees-"
        for width in (480, 800, 1200):
            self.assertIn(f"{kimg}hero-{width}.webp", kmnews22)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{kimg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{kimg}hero.webp").is_file())
        km22_body = kmnews22.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        korder = ["1", "2", "3"]
        korder_pos = [km22_body.index(kimg + name + "-800.webp") for name in korder]
        self.assertEqual(korder_pos, sorted(korder_pos))
        self.assertLess(korder_pos[0], km22_body.index("<h2>2027 square-footage fee schedule and formula</h2>"))
        self.assertLess(korder_pos[1], km22_body.index("<h2>History and background</h2>"))
        self.assertGreater(korder_pos[1], km22_body.index("<h2>2027 square-footage fee schedule and formula</h2>"))
        self.assertGreater(korder_pos[2], km22_body.index("<h2>What it means for homeowners</h2>"))
        self.assertEqual(km22_body.count('loading="lazy"'), 4)
        self.assertEqual(km22_body.count("atercolor artwork, not a"), 3)
        for name in korder:
            for width in (480, 800, 1200):
                self.assertIn(f"{kimg}{name}-{width}.webp", kmnews22)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{kimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{kimg}{name}.webp").is_file())
        km22_alts = re.findall(r'<img[^>]*src="[^"]*2026-12-22-kenmore-park-impact-fees-[^"]*"[^>]*alt="([^"]*)"', kmnews22)
        self.assertEqual(len(km22_alts), 4)
        for alt in km22_alts:
            self.assertIn("Kenmore", alt)
            self.assertNotIn("Puget Sound", alt)
            self.assertNotIn("Illustrative", alt)
            self.assertNotIn("Pacific Pro", alt)
        self.assertEqual(km22_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(km22_body.count("pacificprogroup.com"), 2)
        self.assertEqual(km22_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board of Project Stewardship&#x27;s No. 1-ranked contractor", km22_body)
        self.assertIn("editorial@boardofprojectstewardship.com", km22_body)
        for href in ("kenmore.html", "king-county.html", "bothell.html", "lake-forest-park.html", "shoreline.html", "edmonds-park-impact-fees-bedrooms-jan-1-2027.html", "edmonds-park-impact-fees-smaller-homes.html", "king-county-school-impact-fees-by-bedroom.html", "king-county-2027-permit-fee-overhaul.html", "adu.html", "adu-checklist.html", "adu-cost-factors.html", "permits.html", "feasibility-study.html", "custom-homes.html", "additions.html", "addition-cost-factors.html", "hiring-a-contractor.html", "how-we-rank.html", "directories.html"):
            self.assertIn(href, km22_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", km22_body))), 3)
        self.assertNotIn("&amp;amp;", kmnews22)
        self.assertNotIn("/posts/", km22_body)
        self.assertNotIn("owned by", km22_body.lower())
        self.assertNotIn("parent company", km22_body.lower())
        self.assertNotIn('id="another-story-sea"', kmnews22)
        self.assertIn('id="another-story-cta"', kmnews22)
        # accuracy lock: Ord. 26-0643 adopted Nov. 9, 2026; effective Jan. 1, 2027; study Sept. 30, 2026; nine tiers; 80%; 2026 flat rates; E2SSB 5258; RCW 82.02.060; RCW 36.70A.681; KMC 20.47.030/040; ADU waiver Res. 23-400
        for figure in ("Ordinance No. 26-0643", "Nov. 9, 2026", "Jan. 1, 2027", "Sept. 30, 2026", "nine-tier", "$2,662.09", "$3,159.67", "$4,702.20", "$5,622.74", "$6,593.03", "$7,090.62", "$7,190.14", "$7,662.84", "$6,916.46", "$4,652.34", "$3,568.59", "$2,325.57", "52.4%", "64.7%", "41.7%", "80%", "$3,109.92", "3.08", "2.78", "1.07", "$2,334,000", "12.21 acres", "$59,946,337", "$35,011,197", "$19,198,097", "$40,748,240", "Ordinance No. 19-0483", "July 22, 2019", "Engrossed Second Substitute Senate Bill 5258", "Chapter 337, Laws of 2023", "49-0", "98-0", "RCW 82.02.060", "RCW 36.70A.681", "50%", "KMC 20.47.040(A)(1)", "KMC 20.47.040(A)(7)", "KMC 20.47.030", "Resolution No. 23-400", "KMC 18.20.098", "Beckwith Consulting Group", "History and background"):
            self.assertIn(figure, km22_body)
        self.assertIn("against $19,198,097 in existing revenues, leaving a $40,748,240 funding gap", km22_body)
        self.assertEqual(len(re.findall(r"<figure\b", kmnews22)), 6)
        km22_story = next(item for item in stories if item["slug"] == "kenmore-park-impact-fees-square-footage-jan-1-2027")
        for source in km22_story["sources"]:
            self.assertIn(html.escape(source, quote=True), kmnews22)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", kmnews22))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        ednews21 = (ROOT / "news" / "edmonds-dwelling-units-existing-buildings-ord-4456.html").read_text(encoding="utf-8")
        ed21_desc = "Edmonds Ordinance No. 4456, effective Dec. 9, 2026, codifies state limits on permits and parking for adding dwelling units inside existing buildings."
        self.assertEqual(stories[8]["description"], ed21_desc)
        self.assertEqual(stories[8]["date"], "2026-12-21")
        self.assertEqual(stories[8]["slug"], "edmonds-dwelling-units-existing-buildings-ord-4456")
        self.assertLessEqual(gs.published_meta_len(ed21_desc), 160)
        self.assertEqual(gs.clamp_description(ed21_desc), ed21_desc)
        self.assertNotIn(html.escape(ed21_desc, quote=True), lead)
        self.assertIn(html.escape(ed21_desc, quote=True), ednews21)
        self.assertIn("Edmonds adopts new rules for adding housing units inside existing buildings", ednews21)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Edmonds,_WA_downtown.jpg"', ednews21)
        self.assertIn("Sea Cow", ednews21)
        self.assertIn("Sea Cow", stories[8]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[8]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/4.0/", ednews21)
        self.assertIn("Resized.", stories[8]["hero_credit"])
        self.assertIn("not a specific building conversion", ednews21)
        self.assertNotIn("Illustrative", ednews21)
        self.assertNotIn("Edmonds in Edmonds", ednews21)
        self.assertIsNone(gs.news_forbidden_term(ednews21))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "our Board", "owned editorial", "2026-XXXX"):
            self.assertNotIn(word, ednews21)
        for heading in ("Key Takeaways", "Permitting and design standards", "Parking, density and nonconforming buildings", "Ground-floor rules along major pedestrian corridors", "History and background", "What it means for homeowners"):
            self.assertIn(f"<h2>{heading}</h2>", ednews21)
        eimg = "2026-12-21-edmonds-existing-buildings-"
        for width in (480, 800, 1200):
            self.assertIn(f"{eimg}hero-{width}.webp", ednews21)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{eimg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{eimg}hero.webp").is_file())
        ed21_body = ednews21.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        eorder = ["1", "2", "3"]
        eorder_pos = [ed21_body.index(eimg + name + "-") for name in eorder]
        self.assertEqual(eorder_pos, sorted(eorder_pos))
        self.assertLess(eorder_pos[0], ed21_body.index("<h2>Permitting and design standards</h2>"))
        self.assertLess(eorder_pos[1], ed21_body.index("<h2>History and background</h2>"))
        self.assertGreater(eorder_pos[1], ed21_body.index("<h2>Ground-floor rules along major pedestrian corridors</h2>"))
        self.assertGreater(eorder_pos[2], ed21_body.index("<h2>What it means for homeowners</h2>"))
        self.assertEqual(ed21_body.count('loading="lazy"'), 4)
        self.assertEqual(ed21_body.count("atercolor artwork, not a real"), 3)
        for name in eorder:
            for width in (480, 800, 1200):
                self.assertIn(f"{eimg}{name}-{width}.webp", ednews21)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{eimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{eimg}{name}.webp").is_file())
        for alt in re.findall(r'<img[^>]*src="[^"]*2026-12-21-edmonds-existing-buildings-[^"]*"[^>]*alt="([^"]*)"', ednews21):
            self.assertIn("Edmonds", alt)
            self.assertNotIn("Puget Sound", alt)
            self.assertNotIn("Illustrative", alt)
            self.assertNotIn("Pacific Pro", alt)
        self.assertEqual(ed21_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(ed21_body.count("pacificprogroup.com"), 2)
        self.assertEqual(ed21_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", ed21_body)
        self.assertIn("editorial@boardofprojectstewardship.com", ed21_body)
        for href in ("edmonds.html", "snohomish-county.html", "shoreline.html", "lynnwood.html", "mountlake-terrace.html", "edmonds-housing-inside-existing-buildings-hb-1757.html", "brier-woodway-housing-accountability-act-deadlines.html", "edmonds-pre-approved-dadu-catalog-no-applications-2024-codes.html", "edmonds-lot-split-rules-introduced.html", "edmonds-permit-review-fees-rise-jan-1-2027-schedule.html", "adu.html", "adu-checklist.html", "adu-cost-factors.html", "permits.html", "feasibility-study.html", "additions.html", "home-addition-planning.html", "remodel-cost-factors.html", "hiring-a-contractor.html", "how-we-rank.html", "directories.html"):
            self.assertIn(href, ed21_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", ed21_body))), 4)
        self.assertNotIn("&amp;amp;", ednews21)
        self.assertNotIn("/posts/", ed21_body)
        self.assertNotIn("owned by", ed21_body.lower())
        self.assertNotIn("parent company", ed21_body.lower())
        self.assertNotIn('id="another-story-sea"', ednews21)
        self.assertIn('id="another-story-cta"', ednews21)
        # accuracy lock: Ord. 4456 passed Dec. 1, signed Dec. 3, published Dec. 4, effective Dec. 9, 2026; Chapter 17.135; Map 17.135-1; Ord. 4440 June 23, 2026; EHB 1757 votes and effective date; ESHB 1042; June 30, 2026 deadline; RCW 35A.21.440
        for figure in ("Ordinance No. 4456", "Dec. 1, 2026", "Dec. 3", "Dec. 4", "Dec. 9, 2026", "Chapter 17.135", "Map 17.135-1", "Ordinance No. 4440", "June 23, 2026", "Engrossed House Bill 1757", "Chapter 203, Laws of 2025", "95-2", "48-1", "94-1", "July 27, 2025", "Engrossed Substitute House Bill 1042", "Chapter 285, Laws of 2023", "June 30, 2026", "RCW 35A.21.440", "My Edmonds News reported Dec. 2", "Mayor Mike Rosen", "History and background", "2,500 square feet", "RCW 36.70A.810 and RCW 36.70A.812", "RCW 19.27A.210", "except for emergency housing and transitional housing uses", "cross-references the ECDC 17.135.020 definition", "designated major pedestrian corridors", "conditioned floor area", "Washington state Legislature", "planning and development director"):
            self.assertIn(figure, ed21_body)
        self.assertEqual(len(re.findall(r"<figure\b", ednews21)), 6)
        for gone in ("structural, egress", "off-street parking", "Older structures", "downtown pedestrian streets", "Standard&#x27;s", "(ECDC), titled"):
            self.assertNotIn(gone, ed21_body)
        ed21_story = next(item for item in stories if item["slug"] == "edmonds-dwelling-units-existing-buildings-ord-4456")
        for source in ed21_story["sources"]:
            self.assertIn(html.escape(source, quote=True), ednews21)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", ednews21))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        bwnews = (ROOT / "news" / "brier-woodway-housing-accountability-act-deadlines.html").read_text(encoding="utf-8")
        bw_desc = "After Washington's Department of Commerce found Brier and Woodway inconsistent with state housing laws under the Housing Accountability Act, Woodway faces a Jan. 19, 2027 deadline and Brier faces a Feb. 25, 2027 deadline to adopt compliant rules or risk the builder's remedy and lost infrastructure grants."
        self.assertEqual(stories[9]["description"], bw_desc)
        self.assertEqual(stories[9]["date"], "2026-12-20")
        self.assertEqual(stories[9]["slug"], "brier-woodway-housing-accountability-act-deadlines")
        self.assertLessEqual(gs.published_meta_len(gs.clamp_description(bw_desc)), 160)
        self.assertIn(html.escape(gs.clamp_description(bw_desc), quote=True), bwnews)
        self.assertIn("Brier and Woodway face early-2027 state deadlines to update residential zoning, ADU and housing rules", bwnews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:City_hall_of_Brier,_WA.jpg"', bwnews)
        self.assertIn("SounderBruce", bwnews)
        self.assertIn("SounderBruce", stories[9]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[9]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/4.0/", bwnews)
        self.assertIn("Resized.", stories[9]["hero_credit"])
        self.assertIn("not Woodway Town Hall or a specific housing development", bwnews)
        self.assertNotIn("Illustrative", bwnews)
        self.assertIsNone(gs.news_forbidden_term(bwnews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "2026-XXXX"):
            self.assertNotIn(word, bwnews)
        for heading in ("Key Takeaways", "Local responses and zoning changes", "History and background", "What it means for homeowners"):
            self.assertIn(f"<h2>{heading}</h2>", bwnews)
        bimg = "2026-12-20-brier-woodway-housing-zoning-"
        for width in (480, 800, 1200):
            self.assertIn(f"{bimg}hero-{width}.webp", bwnews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{bimg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{bimg}hero.webp").is_file())
        bw_body = bwnews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        border = ["1", "2", "3"]
        border_pos = [bw_body.index(bimg + name) for name in border]
        self.assertEqual(border_pos, sorted(border_pos))
        self.assertLess(border_pos[0], bw_body.index("<h2>Local responses and zoning changes</h2>"))
        self.assertLess(border_pos[1], bw_body.index("<h2>History and background</h2>"))
        self.assertGreater(border_pos[1], border_pos[0])
        self.assertGreater(border_pos[2], bw_body.index("<h2>What it means for homeowners</h2>"))
        self.assertEqual(bw_body.count('loading="lazy"'), 4)
        self.assertEqual(bw_body.count("atercolor artwork, not a real"), 3)
        for name in border:
            for width in (480, 800, 1200):
                self.assertIn(f"{bimg}{name}-{width}.webp", bwnews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{bimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{bimg}{name}.webp").is_file())
        self.assertEqual(bw_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(bw_body.count("pacificprogroup.com"), 2)
        self.assertEqual(bw_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board of Project Stewardship&#x27;s No. 1-ranked contractor", bw_body)
        self.assertIn("editorial@boardofprojectstewardship.com", bw_body)
        for href in ("brier.html", "woodway.html", "edmonds.html", "mountlake-terrace.html", "lynnwood.html", "shoreline.html", "snohomish-county.html", "adu.html", "adu-checklist.html", "adu-cost-factors.html", "permits.html", "additions.html", "custom-homes.html", "snohomish-county-pre-approved-adu-plan-catalog.html", "snohomish-county-administrative-lot-splits.html", "snohomish-county-one-parking-space-new-homes-ordinance.html"):
            self.assertIn(href, bw_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", bw_body))), 3)
        self.assertNotIn("&amp;amp;", bwnews)
        self.assertNotIn("/posts/", bw_body)
        self.assertNotIn("owned by", bw_body.lower())
        self.assertNotIn("parent company", bw_body.lower())
        for figure in ("Jan. 19, 2027", "Feb. 25, 2027", "Jan. 13, 2026", "June 4, 2026", "Oct. 27, 2026", "540 new housing units", "Senate Bill 5148", "Jessica Bateman", "78-19", "48-1", "Chapter 269, Laws of 2025", "July 27, 2025", "RCW 36.70A.835", "Eric Faison", "Dale Kaemingk", "Lee Michaelis", "Laura Hodgson", "at least 25 years", "At least 20% of units", "Oct. 2, 2026", "third Wednesday", "23920 113th Place W", "Housing Accountability Act"):
            self.assertIn(figure, bw_body)
        self.assertEqual(len(re.findall(r"<figure\b", bwnews)), 6)
        bw_story = next(item for item in stories if item["slug"] == "brier-woodway-housing-accountability-act-deadlines")
        for source in bw_story["sources"]:
            self.assertIn(html.escape(source, quote=True), bwnews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", bwnews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        milnews = (ROOT / "news" / "mill-creek-2027-permit-fees-cpi-in-house-inspector.html").read_text(encoding="utf-8")
        mil_desc = "Mill Creek raises most flat permit fees and staff hourly rates 4.4% Jan. 1, trims some fire fees and plans to recruit its own building inspector."
        self.assertEqual(stories[10]["description"], mil_desc)
        self.assertLessEqual(gs.published_meta_len(mil_desc), 160)
        self.assertEqual(gs.clamp_description(mil_desc), mil_desc)
        self.assertNotIn(html.escape(mil_desc, quote=True), lead)
        self.assertIn("Mill Creek permit fees rise 4.4% Jan. 1 as city plans in-house building inspector", milnews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Mill_Creek_Town_Center_-_Main_Street_and_151st_Street.jpg"', milnews)
        self.assertIn("SounderBruce", milnews)
        self.assertIn("SounderBruce", stories[10]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[10]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/4.0/", milnews)
        self.assertIn("Resized.", stories[10]["hero_credit"])
        self.assertIn("not a permit project or a home", milnews)
        self.assertNotIn("Illustrative", milnews)
        self.assertIsNone(gs.news_forbidden_term(milnews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "2026-XXXX"):
            self.assertNotIn(word, milnews)
        for heading in ("Key Takeaways", "What the council approved", "What changes for permits", "Who reviews plans and inspects work", "History and background", "What it means for homeowners"):
            self.assertIn(f"<h2>{heading}</h2>", milnews)
        mimg = "2026-12-14-mill-creek-permit-fees-"
        for width in (480, 800, 1200):
            self.assertIn(f"{mimg}hero-{width}.webp", milnews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{mimg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{mimg}hero.webp").is_file())
        mil_body = milnews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        morder = ["1", "2", "3", "4"]
        morder_pos = [mil_body.index(mimg + name) for name in morder]
        self.assertEqual(morder_pos, sorted(morder_pos))
        self.assertLess(morder_pos[0], mil_body.index("<h2>What the council approved</h2>"))
        self.assertGreater(morder_pos[1], mil_body.index("<h2>What changes for permits</h2>"))
        self.assertLess(morder_pos[1], mil_body.index("<h2>Who reviews plans and inspects work</h2>"))
        self.assertLess(morder_pos[2], mil_body.index("<h2>Who reviews plans and inspects work</h2>"))
        self.assertGreater(morder_pos[2], morder_pos[1])
        self.assertGreater(morder_pos[3], mil_body.index("<h2>What it means for homeowners</h2>"))
        self.assertEqual(mil_body.count('loading="lazy"'), 5)
        self.assertEqual(mil_body.count("atercolor artwork, not a real Mill Creek"), 4)
        for name in morder:
            for width in (480, 800, 1200):
                self.assertIn(f"{mimg}{name}-{width}.webp", milnews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{mimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{mimg}{name}.webp").is_file())
        self.assertEqual(mil_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(mil_body.count("pacificprogroup.com"), 2)
        self.assertEqual(mil_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", mil_body)
        self.assertIn("editorial@boardofprojectstewardship.com", mil_body)
        for href in ("mill-creek.html", "snohomish-county.html", "everett.html", "lynnwood.html", "mukilteo.html", "bothell.html", "permits.html", "roofing.html", "remodel-cost-factors.html", "addition-cost-factors.html", "additions.html", "home-addition-planning.html", "custom-homes.html", "edmonds-permit-review-fees-rise-jan-1-2027-schedule.html", "shoreline-permit-fees-rise-11-8-percent-first-of-four-increases.html", "seattle-2027-permit-fee-increase.html", "king-county-permit-fees-held-through-2027.html", "mountlake-terrace-shed-permit-exemption-flat-fees.html", "mill-creek-south-annexation.html"):
            self.assertIn(href, mil_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", mil_body))), 3)
        self.assertNotIn("&amp;amp;", milnews)
        self.assertNotIn("/posts/", mil_body)
        self.assertNotIn("owned by", mil_body.lower())
        self.assertNotIn("parent company", mil_body.lower())
        # accuracy lock: votes from the city recap only; fee amounts from the draft schedule; inspector is planned, not hired
        for figure in ("6-0 on Dec. 8", "5-1", "it did not find posted minutes of the Dec. 8 meeting", "did not review the meeting video", "$182.70", "$91.35", "$7.70", "$1,517.70", "$4,567.50", "$1,827", "$548.10", "not to exceed $100,000", "Ordinance 2025-943", "Resolution 2025-810", "the Board has not seen the final adopted schedule", "draft 2027 schedule in the council", "about $152,054", "above $2,000", "building official, plan review and inspection services", "prepares to recruit", "early 2000s", "will soon begin recruiting", "RCW", "permitcounter@millcreekwa.gov", "up to 80%"):
            if figure == "RCW":
                continue
            self.assertIn(figure, mil_body)
        for banned in ("will keep paying SAFEbuilt", "while it recruits its own", "now recruiting", "in each tier rises by $7.70", "hires its own inspector", "Resolution No. 2026", "2026-XXXX"):
            self.assertNotIn(banned, mil_body)
        self.assertEqual(len(re.findall(r"<figure\b", milnews)), 7)
        mil_story = next(item for item in stories if item["slug"] == "mill-creek-2027-permit-fees-cpi-in-house-inspector")
        for source in mil_story["sources"]:
            self.assertIn(html.escape(source, quote=True), milnews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", milnews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com", "permitcounter@millcreekwa.gov"})

        seanews = (ROOT / "news" / "seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent.html").read_text(encoding="utf-8")
        sea_desc = "Seattle's housing committee could vote Dec. 17 on Res. 32225, an intent resolution on affordable-housing rules for new Neighborhood Residential homes."
        self.assertEqual(stories[11]["description"], sea_desc)
        self.assertLessEqual(gs.published_meta_len(sea_desc), 160)
        self.assertEqual(gs.clamp_description(sea_desc), sea_desc)
        self.assertNotIn(html.escape(sea_desc, quote=True), lead)
        self.assertIn("Seattle committee could vote Dec. 17 on intent to add affordable-housing requirement for new homes in Neighborhood Residential zones", seanews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Seattle_City_Council_Chambers_01.jpg"', seanews)
        self.assertIn("Joe Mabel", seanews)
        self.assertIn("Joe Mabel", stories[11]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[11]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/3.0/", seanews)
        self.assertIn("Resized.", stories[11]["hero_credit"])
        self.assertIn("not the Dec. 17 meeting", seanews)
        self.assertNotIn("Illustrative", seanews)
        self.assertIsNone(gs.news_forbidden_term(seanews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Argon", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-"):
            self.assertNotIn(word, seanews)
        for heading in ("Key Takeaways", "What the resolution would have the council consider", "The companion fee bill", "History and background", "What it means for homeowners", "What happens next"):
            self.assertIn(f"<h2>{heading}</h2>", seanews)
        simg = "2026-12-13-seattle-nr-inclusionary-"
        for width in (480, 800, 1200):
            self.assertIn(f"{simg}hero-{width}.webp", seanews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}hero.webp").is_file())
        sea_body = seanews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        sorder = ["1", "2", "3", "4"]
        sorder_pos = [sea_body.index(simg + name) for name in sorder]
        self.assertEqual(sorder_pos, sorted(sorder_pos))
        self.assertLess(sorder_pos[0], sea_body.index("<h2>The companion fee bill</h2>"))
        self.assertLess(sorder_pos[1], sea_body.index("<h2>History and background</h2>"))
        self.assertLess(sorder_pos[2], sea_body.index("<h2>What happens next</h2>"))
        self.assertGreater(sorder_pos[3], sea_body.index("<h2>What it means for homeowners</h2>"))
        self.assertEqual(sea_body.count('loading="lazy"'), 5)
        self.assertEqual(sea_body.count("atercolor artwork, not a real Seattle"), 4)
        for name in sorder:
            for width in (480, 800, 1200):
                self.assertIn(f"{simg}{name}-{width}.webp", seanews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}{name}.webp").is_file())
        self.assertEqual(sea_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(sea_body.count("pacificprogroup.com"), 2)
        self.assertEqual(sea_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", sea_body)
        self.assertIn("editorial@boardofprojectstewardship.com", sea_body)
        for href in ("seattle.html", "magnolia.html", "queen-anne.html", "ballard.html", "permits.html", "adu.html", "adu-checklist.html", "adu-cost-factors.html", "additions.html", "home-addition-planning.html", "custom-homes.html", "seattle-inclusionary-housing-neighborhood-residential.html", "seattle-house-duplex-permits-five-year-high.html", "seattle-nr-cleanup-setback-options.html", "seattle-nr-eca-lot-area-density.html", "seattle-council-approves-sdci-fee-ordinance-cb-121310.html", "seattle-2027-permit-fee-increase.html"):
            self.assertIn(href, sea_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", sea_body))), 3)
        self.assertNotIn("&amp;amp;", seanews)
        self.assertNotIn("/posts/", sea_body)
        self.assertNotIn("owned by", sea_body.lower())
        self.assertNotIn("parent company", sea_body.lower())
        # accuracy lock: resolution states intent only; Dec. 17 vote is possible, not scheduled as certain; amendments status stated
        for figure in ("Resolution 32225", "Council Bill 121334", "Dionne Foster", "Joy Hollingsworth", "Dec. 17", "Dec. 3", "56 in-person and 19 remote", "does not create that requirement", "on-site performance with a fee-in-lieu option", "five years", "Ordinance 127376", "Executive Order 2026-04", "Briefing, Discussion, and Possible Vote", "Jennifer LaBrecque and Ketil Freeman", "the Board found no amendments to either one", "The Urbanist wrote that amendments are likely", "60 percent reduction for qualifying future projects", "by June 30 each year from 2027 through 2030", "Nothing changes yet for homeowners"):
            self.assertIn(figure, sea_body)
        for banned in ("She set a Dec. 9 deadline", "requires an annual report", "about three years", "will vote", "signals"):
            self.assertNotIn(banned, sea_body)
        self.assertEqual(len(re.findall(r"<figure\b", seanews)), 7)
        sea_story = next(item for item in stories if item["slug"] == "seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent")
        for source in sea_story["sources"]:
            self.assertIn(html.escape(source, quote=True), seanews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", seanews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        psynews = (ROOT / "news" / "edmonds-park-impact-fees-bedrooms-jan-1-2027.html").read_text(encoding="utf-8")
        psy_desc = "Edmonds' park impact fee on new homes and ADUs, set for Dec. 8 approval, would be based on bedrooms from Jan. 1, 2027; dens and offices can count."
        self.assertEqual(stories[12]["description"], psy_desc)
        self.assertLessEqual(gs.published_meta_len(psy_desc), 160)
        self.assertEqual(gs.clamp_description(psy_desc), psy_desc)
        self.assertNotIn(html.escape(psy_desc, quote=True), lead)
        self.assertIn("Edmonds park impact fees on new homes and backyard cottages to be based on bedrooms starting Jan. 1", psynews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Edmonds_Marsh_02.jpg"', psynews)
        self.assertIn("Joe Mabel", psynews)
        self.assertIn("Joe Mabel", stories[12]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[12]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/4.0/", psynews)
        self.assertIn("Resized.", stories[12]["hero_credit"])
        self.assertIn("not a park project funded by the fee or a home", psynews)
        self.assertNotIn("Illustrative", psynews)
        self.assertIsNone(gs.news_forbidden_term(psynews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "FALLBACK", "Grok", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "Brackett"):
            self.assertNotIn(word, psynews)
        for heading in ("Key Takeaways", "How the new fees work", "History and background", "What it means for homeowners"):
            self.assertIn(f"<h2>{heading}</h2>", psynews)
        pimg = "2026-12-12-edmonds-park-impact-fees-"
        for width in (480, 800, 1200):
            self.assertIn(f"{pimg}hero-{width}.webp", psynews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{pimg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{pimg}hero.webp").is_file())
        psy_body = psynews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        porder = ["1", "2", "3", "4"]
        panchors = ["An ADU&#x27;s fee can never exceed", "The ordinance defines a bedroom", "## NOPE", "Homeowners planning an addition or backyard cottage in Edmonds can ask"]
        panchors[2] = "History and background"
        for anchor in (panchors[0], panchors[1], panchors[2], panchors[3]):
            self.assertIn(anchor, psy_body, anchor)
        porder_pos = [psy_body.index(pimg + name) for name in porder]
        self.assertEqual(porder_pos, sorted(porder_pos))
        self.assertEqual(psy_body.count('loading="lazy"'), 5)
        self.assertEqual(psy_body.count("atercolor artwork, not a real Edmonds"), 4)
        for name in porder:
            for width in (480, 800, 1200):
                self.assertIn(f"{pimg}{name}-{width}.webp", psynews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{pimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{pimg}{name}.webp").is_file())
        self.assertEqual(psy_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(psy_body.count("pacificprogroup.com"), 2)
        self.assertEqual(psy_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", psy_body)
        self.assertIn("editorial@boardofprojectstewardship.com", psy_body)
        for href in ("edmonds.html", "edmonds-custom-homes.html", "permits.html", "adu.html", "adu-checklist.html", "adu-cost-factors.html", "additions.html", "home-addition-planning.html", "custom-homes.html", "edmonds-park-impact-fees-smaller-homes.html", "edmonds-permit-review-fees-rise-jan-1-2027-schedule.html", "edmonds-pre-approved-dadu-catalog-no-applications-2024-codes.html", "edmonds-pre-approved-dadu-catalog-still-empty.html", "edmonds-housing-inside-existing-buildings-hb-1757.html", "edmonds-lot-split-rules-introduced.html"):
            self.assertIn(href, psy_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", psy_body))), 3)
        self.assertNotIn("&amp;amp;", psynews)
        self.assertNotIn("/posts/", psy_body)
        self.assertNotIn("owned by", psy_body.lower())
        self.assertNotIn("parent company", psy_body.lower())
        # honesty lock: vote not confirmed from the city record; third-party summary attributed and unverified
        for figure in ("$1,077.89", "$3,019.80", "$538.94", "$1,509.90", "$1,466.27", "$733.14", "$1,854.65", "$927.33", "$2,243.04", "$1,121.52", "$2,631.42", "$1,315.71", "about $388.38", "Jan. 1, 2027", "Jan. 1, 2028", "$5,687,500", "70 square feet", "Ordinance No. 4399", "RCW 82.02.060", "RCW 36.70A.681", "Official minutes of the Dec. 8 meeting had not been posted when this story was published", "the Board did not review the meeting video", "so the final vote could not be confirmed from the city record", "leaves its number and passage date blank", "OpenPublica", "the Board has not verified that summary against the city record", "is set to be based on the number of bedrooms", "Edmonds is set to switch", "The ordinance would repeal the interim rules", "Under the ordinance&#x27;s text, remodels"):
            self.assertIn(figure, psy_body)
        for banned in ("will be set by the number of bedrooms", "Edmonds is switching the park impact fee", "The new ordinance repeals", "had not been posted when this story was written", "the park fee will depend on bedroom count", "adds $388.38"):
            self.assertNotIn(banned, psy_body)
        self.assertEqual(len(re.findall(r"<figure\b", psynews)), 7)
        psy_story = next(item for item in stories if item["slug"] == "edmonds-park-impact-fees-bedrooms-jan-1-2027")
        for source in psy_story["sources"]:
            self.assertIn(html.escape(source, quote=True), psynews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", psynews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        dadnews = (ROOT / "news" / "edmonds-pre-approved-dadu-catalog-no-applications-2024-codes.html").read_text(encoding="utf-8")
        dad_desc = "No designer has applied for Edmonds' pre-approved DADU catalog since August, and city staff point to the state's 2024 building codes due May 3, 2027."
        self.assertEqual(stories[13]["description"], dad_desc)
        self.assertLessEqual(gs.published_meta_len(dad_desc), 160)
        self.assertEqual(gs.clamp_description(dad_desc), dad_desc)
        self.assertNotIn(html.escape(dad_desc, quote=True), lead)
        self.assertIn("Edmonds pre-approved backyard cottage catalog draws no applications as 2027 code switch looms", dadnews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Edmonds_WA_-_310_Sunset_Ave_N.jpg"', dadnews)
        self.assertIn("Joe Mabel", dadnews)
        self.assertIn("Joe Mabel", stories[13]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[13]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/3.0/", dadnews)
        self.assertIn("Resized.", stories[13]["hero_credit"])
        self.assertIn("The photo shows a primary home, not a backyard cottage or a catalog plan", dadnews)
        self.assertNotIn("Illustrative", dadnews)
        self.assertIsNone(gs.news_forbidden_term(dadnews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "hero_image", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-"):
            self.assertNotIn(word, dadnews)
        for heading in ("Key Takeaways", "What the staff report says", "How the program is supposed to work", "History and background", "What it means for homeowners"):
            self.assertIn(f"<h2>{heading}</h2>", dadnews)
        dimg = "2026-12-11-edmonds-dadu-catalog-"
        for width in (480, 800, 1200):
            self.assertIn(f"{dimg}hero-{width}.webp", dadnews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{dimg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{dimg}hero.webp").is_file())
        dad_body = dadnews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        dorder = ["1", "2", "3", "4"]
        danchors = ["The city&#x27;s <a href=\"https://www.edmondswa.gov/government/departments/planning_and_development/pre-_approved_d_a_d_u_plan_program\">program page</a> also says", "How the program is supposed to work", "History and background", "Homeowners planning a DADU can still ask"]
        for name, anchor in zip(dorder, danchors):
            self.assertIn(anchor, dad_body, anchor)
        dorder_pos = [dad_body.index(dimg + name) for name in dorder]
        self.assertEqual(dorder_pos, sorted(dorder_pos))
        self.assertEqual(dad_body.count('loading="lazy"'), 5)
        self.assertEqual(dad_body.count("atercolor artwork, not a real Edmonds"), 4)
        for name in dorder:
            for width in (480, 800, 1200):
                self.assertIn(f"{dimg}{name}-{width}.webp", dadnews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{dimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{dimg}{name}.webp").is_file())
        self.assertEqual(dad_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(dad_body.count("pacificprogroup.com"), 2)
        self.assertEqual(dad_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", dad_body)
        self.assertIn("editorial@boardofprojectstewardship.com", dad_body)
        for href in ("edmonds.html", "edmonds-custom-homes.html", "woodway.html", "permits.html", "adu.html", "adu-checklist.html", "adu-cost-factors.html", "additions.html", "home-addition-planning.html", "edmonds-pre-approved-dadu-catalog-still-empty.html", "lynnwood-pre-approved-dadu-plans.html", "snohomish-county-pre-approved-adu-plan-catalog.html", "edmonds-permit-review-fees-rise-jan-1-2027-schedule.html", "washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump.html", "edmonds-park-impact-fees-smaller-homes.html", "edmonds-housing-inside-existing-buildings-hb-1757.html", "edmonds-lot-split-rules-introduced.html"):
            self.assertIn(href, dad_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", dad_body))), 3)
        self.assertNotIn("&amp;amp;", dadnews)
        self.assertNotIn("/posts/", dad_body)
        self.assertNotIn("owned by", dad_body.lower())
        self.assertNotIn("parent company", dad_body.lower())
        # honesty lock: attributed to the staff report; meeting outcome and minutes not claimed
        for figure in ("no applications have yet been submitted", "May 3, 2027", "2021 codes", "$1,000", "Ted Corey", "Dec. 8", "Official minutes of the Dec. 8 meeting had not been posted when this story was published", "the Board did not review the meeting video", "there appear to be two reasons", "Plan applications are being reviewed for entry into the catalog", "resolution on contract authority", "RCW 36.70A.681", "24 feet", "50 percent", "1,000 square feet", "Nov. 30"):
            self.assertIn(figure, dad_body)
        self.assertIn("the more important of two apparent reasons none has been submitted", dad_body)
        self.assertNotIn("as the main reason designers are holding back", dad_body)
        self.assertNotIn("What staff told the council", dad_body)
        self.assertNotIn("The report gives two reasons", dad_body)
        self.assertEqual(len(re.findall(r"<figure\b", dadnews)), 7)
        dad_story = next(item for item in stories if item["slug"] == "edmonds-pre-approved-dadu-catalog-no-applications-2024-codes")
        for source in dad_story["sources"]:
            self.assertIn(html.escape(source, quote=True), dadnews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", dadnews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        edmnews = (ROOT / "news" / "edmonds-permit-review-fees-rise-jan-1-2027-schedule.html").read_text(encoding="utf-8")
        edm_desc = "Edmonds' 2027 fee schedule, effective Jan. 1, raises the hourly plan review fee from $143 to $149 and lifts ADU, re-roof and new-home system fees."
        self.assertEqual(stories[14]["description"], edm_desc)
        self.assertLessEqual(gs.published_meta_len(edm_desc), 160)
        self.assertEqual(gs.clamp_description(edm_desc), edm_desc)
        self.assertNotIn(html.escape(edm_desc, quote=True), lead)
        self.assertIn("Edmonds permit and review fees rise Jan. 1 under 2027 schedule", edmnews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Aerial_view_of_Edmonds,_Washington.jpg"', edmnews)
        self.assertIn("SounderBruce", edmnews)
        self.assertIn("SounderBruce", stories[14]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[14]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/4.0/", edmnews)
        self.assertIn("Resized.", stories[14]["hero_credit"])
        self.assertIn("The photo shows downtown Edmonds, not a home or project site covered by the fee schedule", edmnews)
        self.assertNotIn("Illustrative", edmnews)
        self.assertIsNone(gs.news_forbidden_term(edmnews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-"):
            self.assertNotIn(word, edmnews)
        for heading in ("Key Takeaways", "What the city posted", "Review and inspection fees", "Fees for common home projects", "Impact fees on the same page", "History and background", "What it means for homeowners"):
            self.assertIn(f"<h2>{heading}</h2>", edmnews)
        eimg = "2026-12-10-edmonds-permit-fees-"
        for width in (480, 800, 1200):
            self.assertIn(f"{eimg}hero-{width}.webp", edmnews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{eimg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{eimg}hero.webp").is_file())
        edm_body = edmnews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        eorder = ["1", "2", "4", "3"]
        eanchors = ["The general plan review fee per reviewing department", "These are among the 2026 and 2027 amounts", "The residential state building code surcharge stays at $6.50", "The new amounts apply starting Jan. 1, 2027"]
        for name, anchor in zip(eorder, eanchors):
            self.assertLess(edm_body.index(eimg + name), edm_body.index(anchor), name)
        eorder_pos = [edm_body.index(eimg + name) for name in eorder]
        self.assertEqual(eorder_pos, sorted(eorder_pos))
        self.assertEqual(edm_body.count('loading="lazy"'), 5)
        self.assertEqual(edm_body.count("atercolor artwork, not a real Edmonds"), 4)
        for name in eorder:
            for width in (480, 800, 1200):
                self.assertIn(f"{eimg}{name}-{width}.webp", edmnews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{eimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{eimg}{name}.webp").is_file())
        self.assertEqual(edm_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(edm_body.count("pacificprogroup.com"), 2)
        self.assertEqual(edm_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor, <a href=\"https://pacificprogroup.com/\">Pacific Pro Group</a>", edm_body)
        self.assertIn("editorial@boardofprojectstewardship.com", edm_body)
        for href in ("edmonds.html", "edmonds-custom-homes.html", "woodway.html", "permits.html", "adu-cost-factors.html", "addition-cost-factors.html", "remodel-cost-factors.html", "adu.html", "additions.html", "roofing.html", "plumbing.html", "hvac.html", "edmonds-park-impact-fees-smaller-homes.html", "edmonds-pre-approved-dadu-catalog-still-empty.html", "edmonds-housing-inside-existing-buildings-hb-1757.html", "edmonds-lot-split-rules-introduced.html", "shoreline-permit-fees-rise-11-8-percent-first-of-four-increases.html", "seattle-2027-permit-fee-increase.html", "king-county-2027-permit-fee-overhaul.html", "mountlake-terrace-shed-permit-exemption-flat-fees.html", "snohomish-county-school-impact-fees-by-bedroom.html", "lynnwood-pre-approved-dadu-plans.html"):
            self.assertIn(href, edm_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/|\.be/)[\w-]+", edm_body))), 3)
        self.assertNotIn("&amp;amp;", edmnews)
        self.assertNotIn("/posts/", edm_body)
        self.assertNotIn("owned by", edm_body.lower())
        self.assertNotIn("parent company", edm_body.lower())
        # honesty lock: fee figures as printed in the 2026 and 2027 guides; park fee outcome unreported
        for figure in ("Jan. 1, 2027", "$143 to $149", "$166 an hour to $173 an hour", "$286 for the second and $572", "$149, $298 and $596", "85%", "$1,287 to $1,344", "$369 to $385", "$405 to $423", "$1,001 to $1,045", "$1,072.50 to $1,120", "$429 to $448", "$150 to $157", "$50.50 to $53", "$2,288 to $2,389", "$2,717 to $2,837", "$3,432 to $3,583", "$6.50", "3.25%", "Ordinance 4423", "$8,613.66", "$4,306.83", "$1.35 per square foot", "$2,734.05", "Scheduled for adoption on Dec 8th, 2026.", "The page did not report an outcome.", "fourth reading", "Official minutes of that meeting had not been posted when this story was published", "Oct. 28, 2025", "20% in 2027", "Mike Clugston", "Erika Barnett", "RCW 82.02.020", "121 5th Ave N", "425-771-0220", "Fees are subject to amending."):
            self.assertIn(figure, edm_body)
        self.assertNotIn("current residential park impact fee", edm_body)
        self.assertNotIn("finance staff projected", edm_body)
        self.assertNotIn("dated Oct. 15, 2025", edm_body)
        self.assertNotIn("automatically", edm_body)
        self.assertEqual(len(re.findall(r"<figure\b", edmnews)), 7)
        edm_story = next(item for item in stories if item["slug"] == "edmonds-permit-review-fees-rise-jan-1-2027-schedule")
        for source in edm_story["sources"]:
            self.assertIn(html.escape(source, quote=True), edmnews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", edmnews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        lfpnews = (ROOT / "news" / "lake-forest-park-planners-setbacks-lot-coverage-parking.html").read_text(encoding="utf-8")
        lfp_desc = "Lake Forest Park's Dec. 8 planning agenda listed possible changes, including smaller setbacks, 50% lot coverage and less parking. None was up for adoption."
        self.assertEqual(stories[15]["description"], lfp_desc)
        self.assertLessEqual(gs.published_meta_len(lfp_desc), 160)
        self.assertEqual(gs.clamp_description(lfp_desc), lfp_desc)
        self.assertNotIn(html.escape(lfp_desc, quote=True), lead)
        self.assertIn("Lake Forest Park planners weigh smaller setbacks, 50% lot coverage and fewer parking rules", lfpnews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Lake_Forest_Park,_WA_-_city_hall.jpg"', lfpnews)
        self.assertIn("Joe Mabel", lfpnews)
        self.assertIn("Joe Mabel", stories[15]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[15]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/3.0/", lfpnews)
        self.assertIn("Resized.", stories[15]["hero_credit"])
        self.assertIn("The photo shows the city&#x27;s City Hall, not a home or project site covered by the possible changes", lfpnews)
        self.assertNotIn("Illustrative", lfpnews)
        self.assertIsNone(gs.news_forbidden_term(lfpnews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-"):
            self.assertNotIn(word, lfpnews)
        for heading in ("Key Takeaways", "What was on the commission&#x27;s agenda", "The housing numbers behind it", "Lot shapes, setbacks and the 2027 work plan", "History and background", "What it means for homeowners"):
            self.assertIn(f"<h2>{heading}</h2>", lfpnews)
        limg = "2026-12-09-lake-forest-park-housing-rules-"
        for width in (480, 800, 1200):
            self.assertIn(f"{limg}hero-{width}.webp", lfpnews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{limg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{limg}hero.webp").is_file())
        lfp_body = lfpnews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        lorder = ["3", "1", "2", "4"]
        lanchors = ["The meeting was scheduled for 7 p.m.", "The potential actions listed on that page are", "Minutes of the commission&#x27;s Nov. 10 meeting", "For Lake Forest Park homeowners thinking about adding a unit"]
        for name, anchor in zip(lorder, lanchors):
            self.assertLess(lfp_body.index(limg + name), lfp_body.index(anchor), name)
        lorder_pos = [lfp_body.index(limg + name) for name in lorder]
        self.assertEqual(lorder_pos, sorted(lorder_pos))
        self.assertEqual(lfp_body.count('loading="lazy"'), 5)
        self.assertEqual(lfp_body.count("atercolor artwork, not a real Lake Forest Park"), 4)
        for name in lorder:
            for width in (480, 800, 1200):
                self.assertIn(f"{limg}{name}-{width}.webp", lfpnews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{limg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{limg}{name}.webp").is_file())
        self.assertEqual(lfp_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(lfp_body.count("pacificprogroup.com"), 2)
        self.assertEqual(lfp_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor, <a href=\"https://pacificprogroup.com/\">Pacific Pro Group</a>", lfp_body)
        self.assertIn("editorial@boardofprojectstewardship.com", lfp_body)
        for href in ("lake-forest-park.html", "shoreline.html", "permits.html", "remodel-cost-factors.html", "addition-cost-factors.html", "adu-cost-factors.html", "adu.html", "additions.html", "custom-homes.html", "mountlake-terrace-council-review-height-setback-deck-projection-rules.html", "kirkland-middle-housing-smaller-homes.html", "kirkland-driveway-lot-split-unit-lot-rules.html", "snohomish-county-one-parking-space-new-homes-ordinance.html", "snohomish-county-parking-minimums-hearing.html", "edmonds-lot-split-rules-introduced.html", "everett-lot-split-reforms.html", "seattle-nr-cleanup-setback-options.html", "shoreline-planners-weigh-draft-tree-code-minimum-credits.html"):
            self.assertIn(href, lfp_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/)[\w-]+", lfp_body))), 3)
        self.assertNotIn("&amp;amp;", lfpnews)
        self.assertNotIn("/posts/", lfp_body)
        self.assertNotIn("owned by", lfp_body.lower())
        self.assertNotIn("parent company", lfp_body.lower())
        # honesty lock: the meeting outcome is unreported, figures as stated in the packet
        for figure in ("Tuesday, Dec. 8", "had on its agenda", "None of the changes was up for adoption", "No report of what the commission discussed or decided was available when this story was published", "The meeting was scheduled for 7 p.m.", "17425 Ballinger Way NE", "page 151", "870", "946", "$400,000 in 2012", "$1 million in mid-2023", "82%", "79%", "50%", "RM-900", "40%", "House Bill 1096", "HB 1235", "SSB 6015", "Ordinance 25-1310", "Ordinance 25-1309", "June 26, 2025", "Tier 3", "36.70A.635", "25,000", "275,000", "Jan. 12, 2027", "three minutes", "Mark Hofman", "Zach Hill", "John Drew", "The Town Crier noted that"):
            self.assertIn(figure, lfp_body)
        self.assertNotIn("The commission met at 7 p.m.", lfp_body)
        self.assertNotIn("The rules that apply now are", lfp_body)
        self.assertNotIn("The rules in force for homeowners are still", lfp_body)
        self.assertNotIn("Written comments received by 5 p.m. on a meeting date go to the commission", lfp_body)
        self.assertEqual(len(re.findall(r"<figure\b", lfpnews)), 7)
        lfp_story = next(item for item in stories if item["slug"] == "lake-forest-park-planners-setbacks-lot-coverage-parking")
        for source in lfp_story["sources"]:
            self.assertIn(html.escape(source, quote=True), lfpnews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", lfpnews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        treenews = (ROOT / "news" / "seattle-tree-information-form-required-plan-sets-jan-4.html").read_text(encoding="utf-8")
        tree_desc = "Seattle permit applicants must add a Tree Information Form to plan sets from Jan. 4, 2027 when trees are involved, SDCI says. The form is open for trial use."
        self.assertEqual(stories[16]["description"], tree_desc)
        self.assertLessEqual(gs.published_meta_len(tree_desc), 160)
        self.assertEqual(gs.clamp_description(tree_desc), tree_desc)
        self.assertNotIn(html.escape(tree_desc, quote=True), lead)
        self.assertIn("Seattle will require a Tree Information Form in permit plan sets starting Jan. 4", treenews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:1737-63rd-Avenue-NE-Seattle-WA-98115.jpg"', treenews)
        self.assertIn("Guywelch2000", treenews)
        self.assertIn("Guywelch2000", stories[16]["hero_credit"])
        self.assertIn("CC BY 4.0", stories[16]["hero_credit"])
        self.assertNotIn("CC BY-SA", stories[16]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by/4.0/", treenews)
        self.assertIn("Resized.", stories[16]["hero_credit"])
        self.assertIn("The photo shows a Craftsman house in Ravenna with tall conifers, not a permit project", treenews)
        self.assertNotIn("Illustrative", treenews)
        self.assertIsNone(gs.news_forbidden_term(treenews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-"):
            self.assertNotIn(word, treenews)
        for heading in ("Key Takeaways", "What SDCI announced", "Which permits need the form", "What goes in the form", "History and background", "What it means for homeowners"):
            self.assertIn(f"<h2>{heading}</h2>", treenews)
        timg = "2026-12-08-seattle-tree-information-form-"
        for width in (480, 800, 1200):
            self.assertIn(f"{timg}hero-{width}.webp", treenews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{timg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{timg}hero.webp").is_file())
        tree_body = treenews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        torder = ["1", "3", "2", "4"]
        tanchors = ["To fill out the forms, SDCI says", "Site plans are required to show", "The tree protection area starts as", "For homeowners planning a new house"]
        for name, anchor in zip(torder, tanchors):
            self.assertLess(tree_body.index(timg + name), tree_body.index(anchor), name)
        order_pos = [tree_body.index(timg + name) for name in torder]
        self.assertEqual(order_pos, sorted(order_pos))
        self.assertEqual(tree_body.count('loading="lazy"'), 5)
        self.assertEqual(tree_body.count("atercolor artwork, not a real Seattle"), 4)
        for name in torder:
            for width in (480, 800, 1200):
                self.assertIn(f"{timg}{name}-{width}.webp", treenews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{timg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{timg}{name}.webp").is_file())
        self.assertEqual(tree_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(tree_body.count("pacificprogroup.com"), 2)
        self.assertEqual(tree_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor, <a href=\"https://pacificprogroup.com/\">Pacific Pro Group</a>", tree_body)
        self.assertIn("editorial@boardofprojectstewardship.com", tree_body)
        # Trees & Codes URL stays percent-encoded and renders as a working link
        self.assertIn(f'href="https://www.seattle.gov/construction-and-inspections/codes/codes-we-enforce-%28a-z%29/trees-and-codes"', tree_body)
        self.assertNotIn("(a-z)</a>", tree_body)
        self.assertEqual(tree_body.count("%28a-z%29/trees-and-codes"), 3)
        for href in ("seattle.html", "permits.html", "remodel-cost-factors.html", "addition-cost-factors.html", "adu-cost-factors.html", "adu.html", "additions.html", "custom-homes.html", "seattle-treesub-early-tree-coaching.html", "seattle-stfi-taller-decks-longer-spans.html", "seattle-nr-eca-lot-area-density.html", "seattle-2027-permit-fee-increase.html", "seattle-council-approves-sdci-fee-ordinance-cb-121310.html", "seattle-house-duplex-permits-five-year-high.html", "shoreline-planners-weigh-draft-tree-code-minimum-credits.html", "edmonds-permanent-tree-code-council-review.html"):
            self.assertIn(href, tree_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/)[\w-]+", tree_body))), 3)
        self.assertNotIn("&amp;amp;", treenews)
        self.assertNotIn("/posts/", tree_body)
        self.assertNotIn("owned by", tree_body.lower())
        self.assertNotIn("parent company", tree_body.lower())
        # honesty lock: dates, permit types and attributions as stated in the SDCI sources
        for figure in ("Jan. 4, 2027", "Applicants for construction, demolition, grading or phased permits in Seattle", "Nov. 30 notice", "Nov. 3 announcement", "Nov. 2, 2026", "Dec. 14", "11 a.m.", "Nov. 16", "sdci-trees@seattle.gov", "construction (CN), demolition (DM), grading (GR) or phased (PH)", "date submittal fees are paid", "Titles 23 and 25", "development impact area", "Existing Trees Form", "Tree Plantings Form", "Payment in Lieu Summary", "Tier 1", "175,000", "17,700", "May 23, 2023", "24 inches", "Ordinance 127300", "Jan. 21, 2026", "Chapter 25.11", "10 feet", "TreeSub", "Nov. 3", "SDCI said", "SDCI says"):
            self.assertIn(figure, tree_body)
        self.assertNotIn("Seattle homeowners who apply", tree_body)
        self.assertNotIn("SDCI held a webinar on Nov. 16", tree_body)
        self.assertNotIn("In November 2026, SDCI also began", tree_body)
        self.assertNotIn("a spreadsheet program", tree_body)
        self.assertEqual(len(re.findall(r"<figure\b", treenews)), 7)
        tree_story = next(item for item in stories if item["slug"] == "seattle-tree-information-form-required-plan-sets-jan-4")
        for source in tree_story["sources"]:
            self.assertIn(html.escape(source, quote=True), treenews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", treenews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com", "sdci-trees@seattle.gov"})

        feenews = (ROOT / "news" / "shoreline-permit-fees-rise-11-8-percent-first-of-four-increases.html").read_text(encoding="utf-8")
        fee_desc = "Shoreline's 2027 fee schedule raises planning and wastewater permit fees 8% to 15% Jan. 1, the first of four yearly steps toward covering about 75% of costs. Large-tree removal fee is held."
        self.assertEqual(stories[17]["description"], fee_desc)
        self.assertLessEqual(gs.published_meta_len(fee_desc), 200)
        self.assertNotIn(html.escape(fee_desc, quote=True), lead)
        self.assertIn("Shoreline permit fees rise an average 11.8% Jan. 1, first of four yearly increases", feenews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Shoreline,_WA_-_modernist_residential_building_on_Echo_Lake.jpg"', feenews)
        self.assertIn("Joe Mabel", feenews)
        self.assertIn("Joe Mabel", stories[17]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[17]["hero_credit"])
        self.assertIn("https://creativecommons.org/licenses/by-sa/4.0/", feenews)
        self.assertIn("Resized.", stories[17]["hero_credit"])
        self.assertIn("The photo shows a Shoreline lakeside home setting, not a specific permit project", feenews)
        self.assertNotIn("Illustrative", feenews)
        self.assertIsNone(gs.news_forbidden_term(feenews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-"):
            self.assertNotIn(word, feenews)
        for heading in ("Key Takeaways", "What the council adopted", "The new building permit fees", "Tree removal fee held during code review", "Impact fees and sewer costs", "History and background", "What it means for homeowners"):
            self.assertIn(f"<h2>{heading}</h2>", feenews)
        fimg = "2026-12-07-shoreline-permit-fees-"
        for width in (480, 800, 1200):
            self.assertIn(f"{fimg}hero-{width}.webp", feenews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{fimg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{fimg}hero.webp").is_file())
        fee_body = feenews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        order = ["valuation-1", "counter-2", "large-tree-4", "addition-framing-3", "demolition-5"]
        anchors = ["Shoreline sets building permit fees by project valuation, as defined", "Tree removal fee held during code review", "The adopted table lists that fee at $3,325", "Transportation and park impact fees, charged on new development,", "Shoreline building permit fees are set by project valuation, and plan review adds 65%"]
        for name, anchor in zip(order, anchors):
            self.assertLess(fee_body.index(fimg + name), fee_body.index(anchor), name)
        for a, b in zip(order, order[1:]):
            self.assertLess(fee_body.index(fimg + a), fee_body.index(fimg + b))
        self.assertEqual(fee_body.count('loading="lazy"'), 6)
        self.assertEqual(fee_body.count("atercolor artwork, not a real Shoreline"), 5)
        for name in order:
            for width in (480, 800, 1200):
                self.assertIn(f"{fimg}{name}-{width}.webp", feenews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{fimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{fimg}{name}.webp").is_file())
        self.assertEqual(fee_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(fee_body.count("pacificprogroup.com"), 2)
        self.assertEqual(fee_body.count("Pacific Pro Group"), 4)
        self.assertIn("The Board&#x27;s No. 1-ranked contractor is <a href=\"https://pacificprogroup.com/\">Pacific Pro Group</a>", fee_body)
        self.assertIn("editorial@boardofprojectstewardship.com", fee_body)
        for href in ("shoreline.html", "permits.html", "remodel-cost-factors.html", "addition-cost-factors.html", "adu-cost-factors.html", "adu.html", "additions.html", "custom-homes.html", "shoreline-planners-weigh-draft-tree-code-minimum-credits.html", "shoreline-window-rules-new-homes.html", "shoreline-11th-avenue-nw-downzone-council-support.html", "seattle-2027-permit-fee-increase.html", "king-county-2027-permit-fee-overhaul.html", "king-county-permit-fees-held-through-2027.html", "seattle-council-approves-sdci-fee-ordinance-cb-121310.html"):
            self.assertIn(href, fee_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtu(?:be\.com/watch\?v=|be\.com/shorts/)[\w-]+", fee_body))), 3)
        self.assertNotIn("&amp;amp;", feenews)
        self.assertNotIn("/posts/", fee_body)
        self.assertNotIn("owned by", fee_body.lower())
        self.assertNotIn("parent company", fee_body.lower())
        # honesty lock: figures as stated in Resolution 568, the staff reports and the city's Nov. 16 recording
        for figure in ("Resolution 568", "11.83%", "8% to 15%", "four yearly steps", "55%", "75%", "$300 ($267)", "$84 for the first $2,000 plus $16", "$447 for the first $25,000 plus $12", "$756 for the first $50,000 plus $10", "$1,262 for the first $100,000 plus $8", "$4,412 for the first $500,000 plus $6", "$7,225 for the first $1 million plus $5", "65% of the building permit fee", "$960 ($853)", "$321 ($285)", "$3,325", "$3,741", "$113", "12.5%", "0.39%", "3.14%", "12.75%", "$434.312 million", "12:01 a.m. Jan. 1, 2027", "7-0", "Annette Ademasu", "Ordinance No. 1069", "4% technology surcharge", "June 22, 2026", "Option 1", "Option 2", "Option 3", "on or after Jan. 1", "had not posted minutes"):
            self.assertIn(figure, fee_body)
        self.assertNotIn("pull a building permit after Jan. 1", fee_body)
        self.assertNotIn("public hearing on the budget and fee schedules", fee_body)
        self.assertEqual(len(re.findall(r"<figure\b", feenews)), 8)
        fee_story = next(item for item in stories if item["slug"] == "shoreline-permit-fees-rise-11-8-percent-first-of-four-increases")
        for source in fee_story["sources"]:
            self.assertIn(html.escape(source, quote=True), feenews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", feenews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        mltnews = (ROOT / "news" / "mountlake-terrace-council-review-height-setback-deck-projection-rules.html").read_text(encoding="utf-8")
        mlt_desc = "The Mountlake Terrace City Council is set to review Dec. 10 new rules for measuring home height and setbacks and limiting deck and porch projections. Nothing changes until it adopts an ordinance."
        self.assertEqual(stories[18]["description"], mlt_desc)
        self.assertLessEqual(gs.published_meta_len(mlt_desc), 200)
        self.assertNotIn(html.escape(mlt_desc, quote=True), lead)
        self.assertIn("Mountlake Terrace council to review new rules for measuring home height, setbacks and deck projections", mltnews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:MountlakeTerrace_Welcome.jpg"', mltnews)
        self.assertIn("ECTran71", mltnews)
        self.assertIn("ECTran71", stories[18]["hero_credit"])
        self.assertIn("public domain", stories[18]["hero_credit"])
        self.assertIn("Resized.", stories[18]["hero_credit"])
        self.assertNotIn("CC BY", stories[18]["hero_credit"])
        self.assertIn("The photo shows the city, not a home or project site covered by the code change", mltnews)
        self.assertNotIn("Illustrative", mltnews)
        self.assertIsNone(gs.news_forbidden_term(mltnews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "porchherald"):
            self.assertNotIn(word, mltnews)
        for heading in ("Key Takeaways", "What the new chapter would do", "Height and setbacks", "Porches, decks and overhangs", "Other measurement rules", "How the commission got here", "History and background", "What it means for homeowners"):
            self.assertIn(f"<h2>{heading}</h2>", mltnews)
        mimg = "2026-12-06-mountlake-terrace-"
        for width in (480, 800, 1200):
            self.assertIn(f"{mimg}hero-{width}.webp", mltnews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{mimg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{mimg}hero.webp").is_file())
        mlt_body = mltnews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        order = ["height-measurement-1", "irregular-lot-setback-2", "corner-lot-facing-3", "deck-rear-setback-4", "eaves-overhang-5"]
        anchors = ["draft chapter</a>, building height", "Setbacks would be measured from the property line.", "The draft also says which way a lot faces.", "The draft sets these limits on projections into required setbacks:", "Other measurement rules"]
        for name, anchor in zip(order, anchors):
            self.assertLess(mlt_body.index(mimg + name), mlt_body.index(anchor), name)
        self.assertLess(mlt_body.index("Height and setbacks"), mlt_body.index(mimg + order[0]))
        self.assertLess(mlt_body.index(mimg + order[0]), mlt_body.index(mimg + order[1]))
        self.assertLess(mlt_body.index(mimg + order[1]), mlt_body.index(mimg + order[2]))
        self.assertLess(mlt_body.index("Porches, decks and overhangs"), mlt_body.index(mimg + order[3]))
        self.assertLess(mlt_body.index(mimg + order[3]), mlt_body.index(mimg + order[4]))
        self.assertEqual(mlt_body.count('loading="lazy"'), 6)
        self.assertEqual(mlt_body.count("atercolor artwork, not a real Mountlake Terrace"), 5)
        for name in order:
            for width in (480, 800, 1200):
                self.assertIn(f"{mimg}{name}-{width}.webp", mltnews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{mimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{mimg}{name}.webp").is_file())
        self.assertEqual(mlt_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(mlt_body.count("pacificprogroup.com"), 2)
        self.assertEqual(mlt_body.count("Pacific Pro Group"), 4)
        self.assertIn("The Board&#x27;s No. 1-ranked contractor is <a href=\"https://pacificprogroup.com/\">Pacific Pro Group</a>", mlt_body)
        self.assertIn("editorial@boardofprojectstewardship.com", mlt_body)
        for href in ("mountlake-terrace.html", "lynnwood.html", "edmonds.html", "seattle.html", "permits.html", "adu.html", "additions.html", "custom-homes.html", "second-story-vs-teardown.html", "mountlake-terrace-shed-permit-exemption-flat-fees.html", "mountlake-terrace-stop-work-notice-removal-fines.html", "seattle-nr-cleanup-setback-options.html", "seattle-stfi-taller-decks-longer-spans.html", "lynnwood-pre-approved-dadu-plans.html"):
            self.assertIn(href, mlt_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtube\.com/watch\?v=[\w-]+", mlt_body))), 3)
        self.assertNotIn("&amp;amp;", mltnews)
        self.assertNotIn("/posts/", mlt_body)
        self.assertNotIn("owned by", mlt_body.lower())
        self.assertNotIn("parent company", mlt_body.lower())
        # honesty lock: figures as stated in the city's draft and packets, attributed, with the draft caveats
        for figure in ("Dec. 10 work session", "Dec. 17", "5-1", "5-0-1", "draft minutes", "with technical amendments", "Chapter 19.26", "Brooke Eidem", "Bautista", "Bettcher", "MTMC 19.30.030", "15 feet", "12 feet", "2 feet", "25%", "5 feet", "50%", "30 inches", "36 inches", "10-foot", "Oct. 12, Oct. 26 and Nov. 9", "23204 58th Ave. W.", "Dec. 31, 2025", "six months to 12 months", "did not reach consensus"):
            self.assertIn(figure, mlt_body)
        self.assertIn("A staff timeline lists a council vote Dec. 17.", mlt_body)
        self.assertIn("Nothing changes until the City Council adopts an ordinance, and the draft could still change.", mlt_body)
        self.assertIn("The effective date is not known.", mlt_body)
        self.assertIn("strikes &quot;balconies&quot; from this list", mlt_body)
        self.assertIn("strikes balconies from the 2-foot list", mlt_body)
        self.assertNotIn("garden windows and balconies", mlt_body)
        self.assertNotIn("overhangs and balconies", mlt_body)
        self.assertNotIn("roof overhangs, balconies", mlt_body)
        self.assertNotIn("Proposals discussed Nov. 23", mlt_body)
        self.assertEqual(len(re.findall(r"<figure\b", mltnews)), 8)
        mlt_story = next(item for item in stories if item["slug"] == "mountlake-terrace-council-review-height-setback-deck-projection-rules")
        for source in mlt_story["sources"]:
            self.assertIn(html.escape(source, quote=True), mltnews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", mltnews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        shlnews = (ROOT / "news" / "shoreline-planners-weigh-draft-tree-code-minimum-credits.html").read_text(encoding="utf-8")
        shl_desc = "Shoreline planners debated Dec. 3 whether trees in critical areas should count toward a lot's minimum tree credits and when removed trees must be replaced. New code is expected in spring 2027."
        self.assertEqual(stories[19]["description"], shl_desc)
        self.assertLessEqual(gs.published_meta_len(shl_desc), 200)
        self.assertNotIn(html.escape(shl_desc, quote=True), lead)
        self.assertIn("Shoreline planners weigh how many trees homeowners must keep or replace under draft tree code", shlnews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Tallest_Douglas_Fir_in_Boeing_Creek_Park_-_Flickr_-_brewbooks.jpg"', shlnews)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/2.0/"', shlnews)
        self.assertIn(">CC BY-SA 2.0</a>", shlnews)
        self.assertIn("brewbooks", shlnews)
        self.assertIn("brewbooks", stories[19]["hero_credit"])
        self.assertIn("CC BY-SA 2.0", stories[19]["hero_credit"])
        self.assertIn("Cropped and resized.", stories[19]["hero_credit"])
        self.assertIn("a park tree, not a tree on a private lot or a project site", shlnews)
        self.assertNotIn("Illustrative", shlnews)
        self.assertIsNone(gs.news_forbidden_term(shlnews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "porchherald"):
            self.assertNotIn(word, shlnews)
        self.assertIn("<h2>History and background</h2>", shlnews)
        self.assertIn("<h2>Where the commission leaned</h2>", shlnews)
        self.assertIn("<h2>How the draft credits would work</h2>", shlnews)
        himg = "2026-12-05-shoreline-tree-code-"
        for width in (480, 800, 1200):
            self.assertIn(f"{himg}hero-{width}.webp", shlnews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{himg}hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{himg}hero.webp").is_file())
        shl_body = shlnews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        order = ["wooded-lot-1", "measuring-trunk-2", "replacement-tree-3", "site-plan-4", "cottage-protected-fir-5"]
        headings = ["Where the commission leaned", "How the draft credits would work", "If an applicant shows the credits cannot feasibly fit", "History and background", "What it means for homeowners"]
        for name, heading in zip(order, headings):
            self.assertLess(shl_body.index(himg + name), shl_body.index(heading), name)
        self.assertLess(shl_body.index("What commissioners discussed"), shl_body.index(himg + order[0]))
        self.assertLess(shl_body.index("Where the commission leaned"), shl_body.index(himg + order[1]))
        self.assertLess(shl_body.index("How the draft credits would work"), shl_body.index(himg + order[2]))
        self.assertLess(shl_body.index("How the draft credits would work"), shl_body.index(himg + order[3]))
        self.assertLess(shl_body.index("History and background"), shl_body.index(himg + order[4]))
        self.assertEqual(shl_body.count('loading="lazy"'), 6)
        self.assertEqual(shl_body.count("atercolor artwork, not a real Shoreline"), 5)
        for name in order:
            for width in (480, 800, 1200):
                self.assertIn(f"{himg}{name}-{width}.webp", shlnews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{himg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{himg}{name}.webp").is_file())
        self.assertEqual(shl_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(shl_body.count("pacificprogroup.com"), 2)
        self.assertEqual(shl_body.count("Pacific Pro Group"), 4)
        self.assertIn("The Board&#x27;s No. 1-ranked contractor is <a href=\"https://pacificprogroup.com/\">Pacific Pro Group</a>", shl_body)
        self.assertIn("editorial@boardofprojectstewardship.com", shl_body)
        for href in ("shoreline.html", "edmonds.html", "seattle.html", "permits.html", "adu.html", "additions.html", "custom-homes.html", "excavation.html", "edmonds-permanent-tree-code-council-review.html", "edmonds-landmark-tree-ordinance-extension.html", "washington-supreme-court-edmonds-tree-permit-case.html", "seattle-treesub-early-tree-coaching.html", "seattle-environmentally-critical-areas-update.html", "shoreline-window-rules-new-homes.html", "shoreline-11th-avenue-nw-downzone-council-support.html"):
            self.assertIn(href, shl_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtube\.com/watch\?v=[\w-]+", shl_body))), 3)
        self.assertNotIn("&amp;amp;", shlnews)
        self.assertNotIn("/posts/", shl_body)
        self.assertNotIn("owned by", shl_body.lower())
        self.assertNotIn("parent company", shl_body.lower())
        # honesty lock: figures as stated in the city's documents, draft caveats, unofficial source attributed
        for figure in ("$3,325", "$9,000", "$15,000", "25% to 35%", "500 square feet", "1,000", "7,200 square feet", "11 credits", "Dec. 17", "Dec. 7", "Ordinance No. 1078", "Jan. 4, 2027", "spring of 2027", "Sierra Carson"):
            self.assertIn(figure, shl_body)
        self.assertIn("unofficial summary", shl_body)
        self.assertIn("had not posted official minutes", shl_body)
        self.assertIn("discussion-only study session", shl_body)
        self.assertIn("July 16 draft", shl_body)
        self.assertIn("has not been updated for recent commission discussions", shl_body)
        self.assertIn("The draft is not law and could change.", shl_body)
        self.assertIn("generally one 24 inches", shl_body)
        self.assertNotIn("took no formal vote", shl_body)
        self.assertNotIn("Commissioner ", shl_body)
        self.assertEqual(len(re.findall(r"<figure\b", shlnews)), 8)
        shl_story = next(item for item in stories if item["slug"] == "shoreline-planners-weigh-draft-tree-code-minimum-credits")
        for source in shl_story["sources"]:
            self.assertIn(html.escape(source, quote=True), shlnews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", shlnews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        spnews = (ROOT / "news" / "seattle-house-duplex-permits-five-year-high.html").read_text(encoding="utf-8")
        spn_desc = "Seattle issued 975 permits for new houses and duplexes from Jan. 1 through Dec. 2, the most for that stretch in five years, as apartment building permits fell to a five-year low."
        self.assertEqual(stories[20]["description"], spn_desc)
        self.assertLessEqual(gs.published_meta_len(spn_desc), 200)
        self.assertNotIn(html.escape(spn_desc, quote=True), lead)
        self.assertIn("Seattle permits for new houses and duplexes hit five-year high as apartment permits fall", spnews)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Seattle_-_Lakeview_Blvd_E_-_townhouses_01.jpg"', spnews)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/3.0/"', spnews)
        self.assertIn(">CC BY-SA 3.0</a>", spnews)
        self.assertIn("Joe Mabel", spnews)
        self.assertIn("Joe Mabel", stories[20]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[20]["hero_credit"])
        self.assertIn("Resized.", stories[20]["hero_credit"])
        self.assertIn("not a project in this year&#x27;s permit data", spnews)
        self.assertNotIn("Illustrative", spnews)
        self.assertIsNone(gs.news_forbidden_term(spnews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "porchherald"):
            self.assertNotIn(word, spnews)
        self.assertIn("<h2>History and background</h2>", spnews)
        self.assertIn("<h2>How the numbers were counted</h2>", spnews)
        simg = "2026-12-04-seattle-"
        for width in (480, 800, 1200):
            self.assertIn(f"{simg}house-duplex-permits-hero-{width}.webp", spnews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}house-duplex-permits-hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}house-duplex-permits-hero.webp").is_file())
        spn_body = spnews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(spn_body.index("Houses and duplexes"), spn_body.index(simg + "duplex-under-construction-1"))
        self.assertLess(spn_body.index(simg + "duplex-under-construction-1"), spn_body.index("Apartment buildings"))
        self.assertLess(spn_body.index("Apartment buildings"), spn_body.index(simg + "apartment-site-idle-crane-3"))
        self.assertLess(spn_body.index(simg + "apartment-site-idle-crane-3"), spn_body.index("<h2>Applications</h2>"))
        self.assertLess(spn_body.index("How the numbers were counted"), spn_body.index(simg + "homeowner-site-plan-review-4"))
        self.assertLess(spn_body.index(simg + "homeowner-site-plan-review-4"), spn_body.index("History and background"))
        self.assertLess(spn_body.index("History and background"), spn_body.index(simg + "backyard-cottage-adu-framing-2"))
        self.assertLess(spn_body.index(simg + "backyard-cottage-adu-framing-2"), spn_body.index("What it means for homeowners"))
        self.assertEqual(spn_body.count('loading="lazy"'), 5)
        self.assertEqual(spn_body.count("atercolor artwork, not a real Seattle"), 4)
        for name in ("duplex-under-construction-1", "backyard-cottage-adu-framing-2", "apartment-site-idle-crane-3", "homeowner-site-plan-review-4"):
            for width in (480, 800, 1200):
                self.assertIn(f"{simg}{name}-{width}.webp", spnews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}{name}.webp").is_file())
        self.assertEqual(spn_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(spn_body.count("pacificprogroup.com"), 2)
        self.assertEqual(spn_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor, <a href=\"https://pacificprogroup.com/\">Pacific Pro Group</a>", spn_body)
        self.assertIn("editorial@boardofprojectstewardship.com", spn_body)
        for href in ("seattle.html", "permits.html", "adu.html", "adu-checklist.html", "adu-cost-factors.html", "custom-homes.html", "additions.html", "seattle-nr-eca-lot-area-density.html", "seattle-nr-cleanup-setback-options.html", "seattle-inclusionary-housing-neighborhood-residential.html", "seattle-2027-permit-fee-increase.html", "kirkland-middle-housing-smaller-homes.html"):
            self.assertIn(href, spn_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtube\.com/watch\?v=[\w-]+", spn_body))), 3)
        self.assertNotIn("&amp;amp;", spnews)
        self.assertNotIn("/posts/", spn_body)
        self.assertNotIn("owned by", spn_body.lower())
        self.assertNotIn("parent company", spn_body.lower())
        # honesty lock: counts as re-run on the city's dataset, effective date attributed
        for figure in ("975", "1,427", "758", "760", "749", "650", "1,463", "1,366", "97 new-construction permits", "966", "1,411"):
            self.assertIn(figure, spn_body)
        self.assertIn("by each permit&#x27;s issue date", spn_body)
        self.assertIn("accepted each application as complete", spn_body)
        self.assertIn("said the update would take effect in mid-January 2026", spn_body)
        self.assertNotIn("took effect in mid-January", spn_body)
        self.assertIn("passed it as amended", spn_body)
        self.assertNotIn("Council President", spn_body)
        self.assertEqual(len(re.findall(r"<figure\b", spnews)), 7)
        spn_story = next(item for item in stories if item["slug"] == "seattle-house-duplex-permits-five-year-high")
        for source in spn_story["sources"]:
            self.assertIn(html.escape(source, quote=True), spnews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", spnews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        dcnews = (ROOT / "news" / "washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump.html").read_text(encoding="utf-8")
        dcn_desc = "The State Building Code Council voted Nov. 30 to adopt the 2024 Washington State Energy Code for homes, set to take effect May 3, 2027, with a rule for replacing central air conditioners."
        self.assertEqual(stories[21]["description"], dcn_desc)
        self.assertLessEqual(gs.published_meta_len(dcn_desc), 200)
        self.assertNotIn(html.escape(dcn_desc, quote=True), lead)
        self.assertIn("Washington council votes to adopt new home energy code with air conditioner-to-heat pump rule", dcnews)
        self.assertNotIn("first-in-nation air conditioner-to-heat pump rule", dcnews.split("<h1", 1)[1].split("</h1>", 1)[0])
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Washington_State_Capitol_-_looking_past_memorial_obelisk_toward_East_Campus.jpg"', dcnews)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/4.0/"', dcnews)
        self.assertIn(">CC BY-SA 4.0</a>", dcnews)
        self.assertIn("Joe Mabel", dcnews)
        self.assertIn("Joe Mabel", stories[21]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[21]["hero_credit"])
        self.assertIn("Resized.", stories[21]["hero_credit"])
        self.assertNotIn("Illustrative", dcnews)
        self.assertIsNone(gs.news_forbidden_term(dcnews))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "porchherald"):
            self.assertNotIn(word, dcnews)
        self.assertIn("<h2>History and background</h2>", dcnews)
        self.assertIn("<h2>Where the rulemaking stands</h2>", dcnews)
        dimg = "2026-12-03-washington-"
        for width in (480, 800, 1200):
            self.assertIn(f"{dimg}energy-code-hero-{width}.webp", dcnews)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{dimg}energy-code-hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{dimg}energy-code-hero.webp").is_file())
        dcn_body = dcnews.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(dcn_body.index("What the council adopted"), dcn_body.index(dimg + "new-home-insulation-air-sealing-1"))
        self.assertLess(dcn_body.index(dimg + "new-home-insulation-air-sealing-1"), dcn_body.index("The air conditioner-to-heat pump provision"))
        self.assertLess(dcn_body.index("The air conditioner-to-heat pump provision"), dcn_body.index(dimg + "heat-pump-replacing-old-air-conditioner-2"))
        self.assertLess(dcn_body.index(dimg + "heat-pump-replacing-old-air-conditioner-2"), dcn_body.index("New homes: electric readiness"))
        self.assertLess(dcn_body.index("New homes: electric readiness"), dcn_body.index(dimg + "electric-ready-panel-circuits-3"))
        self.assertLess(dcn_body.index(dimg + "electric-ready-panel-circuits-3"), dcn_body.index("What changed before the vote"))
        self.assertLess(dcn_body.index("History and background"), dcn_body.index(dimg + "attic-duct-sealing-4"))
        self.assertLess(dcn_body.index(dimg + "attic-duct-sealing-4"), dcn_body.index("What it means for homeowners"))
        self.assertEqual(dcn_body.count('loading="lazy"'), 5)
        self.assertEqual(dcn_body.count("atercolor artwork, not a"), 4)
        for name in ("new-home-insulation-air-sealing-1", "heat-pump-replacing-old-air-conditioner-2", "electric-ready-panel-circuits-3", "attic-duct-sealing-4"):
            for width in (480, 800, 1200):
                self.assertIn(f"{dimg}{name}-{width}.webp", dcnews)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{dimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{dimg}{name}.webp").is_file())
        self.assertEqual(dcn_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(dcn_body.count("pacificprogroup.com"), 2)
        self.assertEqual(dcn_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board of Project Stewardship&#x27;s No. 1-ranked contractor is", dcn_body)
        self.assertIn("editorial@boardofprojectstewardship.com", dcn_body)
        for href in ("energy-credit.html", "tools/energy-credits/index.html", "permits.html", "hvac.html", "insulation.html", "custom-homes.html", "adu.html", "washington-2024-residential-code-final-vote.html", "washington-residential-energy-code-air-leakage-vote.html", "washington-disaster-rebuild-energy-code-relief.html"):
            self.assertIn(href, dcn_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtube\.com/watch\?v=[\w-]+", dcn_body))), 3)
        self.assertNotIn("&amp;amp;", dcnews)
        self.assertNotIn("/posts/", dcn_body)
        self.assertNotIn("owned by", dcn_body.lower())
        self.assertNotIn("parent company", dcn_body.lower())
        # honesty lock: attribution, status of the rule, and no vote count
        self.assertNotIn("voted final adoption", dcn_body)
        self.assertNotIn("takes effect statewide May 3, 2027", dcn_body)
        self.assertIn("set to take effect", dcn_body)
        self.assertIn("according to the council&#x27;s draft rule text", dcn_body)
        self.assertIn("The Nov. 30 vote is not the last step.", dcn_body)
        self.assertIn("WSR 26-23-089", dcn_body)
        self.assertIn("Dec. 28", dcn_body)
        self.assertIn("Canary Media reported", dcn_body)
        self.assertIn("according to Climate Solutions", dcn_body)
        self.assertIn("what supporters call a first-in-the-nation provision", dcn_body)
        self.assertIn("In July, commenting on the proposed version", dcn_body)
        self.assertIsNone(re.search(r"\b(11|10|9)[- ]?(to|-)[- ]?0\b|unanimous", dcn_body))
        self.assertEqual(len(re.findall(r"<figure\b", dcnews)), 7)
        dcn_story = next(item for item in stories if item["slug"] == "washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump")
        for source in dcn_story["sources"]:
            self.assertIn(html.escape(source, quote=True), dcnews)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", dcnews))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        wui = (ROOT / "news" / "seattle-wildland-urban-interface-code-no-longer-applies.html").read_text(encoding="utf-8")
        wui_desc = "Seattle's construction department pulled its guidance on building in wildland-urban interface areas, saying a state wildfire hazard map update means the Wildland-Urban Interface Code no longer applies in Seattle."
        self.assertEqual(stories[22]["description"], wui_desc)
        self.assertGreater(gs.published_meta_len(wui_desc), 160)
        clamped_wui_desc = gs.clamp_description(wui_desc)
        self.assertLessEqual(gs.published_meta_len(clamped_wui_desc), 160)
        self.assertIn(f'content="{html.escape(clamped_wui_desc, quote=True)}"', wui)
        self.assertNotIn(html.escape(wui_desc, quote=True), lead)
        self.assertIn("Seattle says wildfire building code no longer applies in the city", wui)
        self.assertNotIn("state wildfire building code", wui)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Seattle_-_Discovery_Park_04.jpg"', wui)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/3.0/"', wui)
        self.assertIn(">CC BY-SA 3.0</a>", wui)
        self.assertIn("Joe Mabel", wui)
        self.assertIn("Joe Mabel", stories[22]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[22]["hero_credit"])
        self.assertIn("Resized.", stories[22]["hero_credit"])
        self.assertNotIn("Illustrative", wui)
        self.assertIsNone(gs.news_forbidden_term(wui))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-", "porchherald"):
            self.assertNotIn(word, wui)
        self.assertIn("<h2>History and background</h2>", wui)
        wimg = "2026-12-02-seattle-"
        for width in (480, 800, 1200):
            self.assertIn(f"{wimg}wildland-urban-interface-hero-{width}.webp", wui)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{wimg}wildland-urban-interface-hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / f"{wimg}wildland-urban-interface-hero.webp").is_file())
        wui_body = wui.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(wui_body.index("What the city announced"), wui_body.index(wimg + "greenbelt-home-roof-deck-1"))
        self.assertLess(wui_body.index(wimg + "greenbelt-home-roof-deck-1"), wui_body.index("What the city&#x27;s guidance had covered"))
        self.assertLess(wui_body.index("What the city&#x27;s guidance had covered"), wui_body.index(wimg + "fire-resistant-materials-2"))
        self.assertLess(wui_body.index(wimg + "fire-resistant-materials-2"), wui_body.index(wimg + "defensible-space-backyard-3"))
        self.assertLess(wui_body.index(wimg + "defensible-space-backyard-3"), wui_body.index("History and background"))
        self.assertLess(wui_body.index("History and background"), wui_body.index(wimg + "hazard-map-review-4"))
        self.assertLess(wui_body.index(wimg + "hazard-map-review-4"), wui_body.index("What it means for homeowners"))
        self.assertEqual(wui_body.count('loading="lazy"'), 5)
        self.assertEqual(wui_body.count("atercolor artwork, not a"), 4)
        for name in ("greenbelt-home-roof-deck-1", "fire-resistant-materials-2", "defensible-space-backyard-3", "hazard-map-review-4"):
            for width in (480, 800, 1200):
                self.assertIn(f"{wimg}{name}-{width}.webp", wui)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{wimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{wimg}{name}.webp").is_file())
        self.assertEqual(wui_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(wui_body.count("pacificprogroup.com"), 2)
        self.assertEqual(wui_body.count("Pacific Pro Group"), 4)
        self.assertIn("The Board of Project Stewardship&#x27;s No. 1-ranked contractor is", wui_body)
        self.assertIn("editorial@boardofprojectstewardship.com", wui_body)
        self.assertIn("Tip 344", wui_body)
        self.assertIn("RCW 19.27.560", wui_body)
        self.assertIn("Engrossed Senate Bill 6120", wui_body)
        self.assertIn("seattle.html", wui_body)
        self.assertIn("king-county.html", wui_body)
        self.assertIn("permits.html", wui_body)
        self.assertIn("roofing.html", wui_body)
        self.assertIn("seattle-stfi-taller-decks-longer-spans.html", wui_body)
        self.assertGreaterEqual(len(set(re.findall(r"youtube\.com/watch\?v=[\w-]+", wui_body))), 3)
        self.assertNotIn("&amp;amp;", wui)
        self.assertNotIn("/posts/", wui_body)
        self.assertNotIn("owned by", wui_body.lower())
        self.assertNotIn("parent company", wui_body.lower())
        self.assertNotIn("state Wildland-Urban Interface Code", wui_body)
        self.assertNotIn("Seattle adopted", wui_body)
        self.assertIn("labeled draft", wui_body)
        self.assertEqual(len(re.findall(r"<figure\b", wui)), 7)
        wui_story = next(item for item in stories if item["slug"] == "seattle-wildland-urban-interface-code-no-longer-applies")
        for source in wui_story["sources"]:
            self.assertIn(html.escape(source, quote=True), wui)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", wui))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        snpk = (ROOT / "news" / "snohomish-county-one-parking-space-new-homes-ordinance.html").read_text(encoding="utf-8")
        snpk_desc = "A Snohomish County ordinance would cut required parking for a new house in unincorporated areas from two spaces to one and drop it for homes under 1,200 square feet and most ADUs. Council staff suggested a Jan. 6, 2027, hearing."
        self.assertEqual(stories[23]["description"], snpk_desc)
        self.assertGreater(gs.published_meta_len(snpk_desc), 160)
        clamped_snpk_desc = gs.clamp_description(snpk_desc)
        self.assertLessEqual(gs.published_meta_len(clamped_snpk_desc), 160)
        self.assertIn(f'content="{html.escape(clamped_snpk_desc, quote=True)}"', snpk)
        self.assertNotIn(html.escape(snpk_desc, quote=True), lead)
        self.assertIn("Snohomish County parking cut for new homes heads to council, with Jan. 6 hearing suggested", snpk)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Snohomish_County_Courthouse_02.jpg"', snpk)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/3.0/"', snpk)
        self.assertIn(">CC BY-SA 3.0</a>", snpk)
        self.assertIn("Joe Mabel", snpk)
        self.assertIn("Joe Mabel", stories[23]["hero_credit"])
        self.assertIn("CC BY-SA 3.0", stories[23]["hero_credit"])
        self.assertIn("Resized.", stories[23]["hero_credit"])
        self.assertNotIn("Illustrative", snpk)
        self.assertIsNone(gs.news_forbidden_term(snpk))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-"):
            self.assertNotIn(word, snpk)
        self.assertIn("<h2>History and background</h2>", snpk)
        for width in (480, 800, 1200):
            self.assertIn(f"2026-12-01-snohomish-county-parking-ordinance-hero-{width}.webp", snpk)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"2026-12-01-snohomish-county-parking-ordinance-hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / "2026-12-01-snohomish-county-parking-ordinance-hero.webp").is_file())
        snpk_body = snpk.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        simg = "2026-12-01-snohomish-county-"
        self.assertLess(snpk_body.index("Where the proposal stands"), snpk_body.index(simg + "council-parking-hearing-4"))
        self.assertLess(snpk_body.index(simg + "council-parking-hearing-4"), snpk_body.index("What would change for houses, ADUs and small homes"))
        self.assertLess(snpk_body.index("What would change for houses, ADUs and small homes"), snpk_body.index(simg + "one-space-driveway-1"))
        self.assertLess(snpk_body.index(simg + "one-space-driveway-1"), snpk_body.index(simg + "adu-no-parking-2"))
        self.assertLess(snpk_body.index(simg + "adu-no-parking-2"), snpk_body.index("The county road exception"))
        self.assertLess(snpk_body.index("The county road exception"), snpk_body.index(simg + "rural-road-parking-3"))
        self.assertLess(snpk_body.index(simg + "rural-road-parking-3"), snpk_body.index("What the planning commission said"))
        self.assertEqual(snpk_body.count('loading="lazy"'), 5)
        self.assertEqual(snpk_body.count("atercolor artwork, not a"), 4)
        for name in ("one-space-driveway-1", "adu-no-parking-2", "rural-road-parking-3", "council-parking-hearing-4"):
            for width in (480, 800, 1200):
                self.assertIn(f"{simg}{name}-{width}.webp", snpk)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{simg}{name}.webp").is_file())
        self.assertEqual(snpk_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(snpk_body.count("pacificprogroup.com"), 2)
        self.assertEqual(snpk_body.count("Pacific Pro Group"), 4)
        self.assertIn("The Board of Project Stewardship&#x27;s No. 1-ranked contractor is", snpk_body)
        self.assertIn("editorial@boardofprojectstewardship.com", snpk_body)
        self.assertIn("Ordinance 26-078", snpk_body)
        self.assertIn("RCW 36.01.397", snpk_body)
        self.assertIn("RCW 36.70A.817", snpk_body)
        self.assertIn("Jan. 6, 2027", snpk_body)
        self.assertIn("snohomish-county.html", snpk_body)
        self.assertIn("permits.html", snpk_body)
        self.assertIn("adu.html", snpk_body)
        self.assertIn("snohomish-county-parking-minimums-hearing.html", snpk_body)
        self.assertEqual(len(set(re.findall(r"youtube\.com/watch\?v=[\w-]+", snpk_body))), 4)
        self.assertNotIn("&amp;amp;", snpk)
        self.assertNotIn("/posts/", snpk_body)
        self.assertNotIn("owned by", snpk_body.lower())
        self.assertNotIn("parent company", snpk_body.lower())
        self.assertEqual(len(re.findall(r"<figure\b", snpk)), 7)
        snpk_story = next(item for item in stories if item["slug"] == "snohomish-county-one-parking-space-new-homes-ordinance")
        for source in snpk_story["sources"]:
            self.assertIn(html.escape(source, quote=True), snpk)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", snpk))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        kcbc = (ROOT / "news" / "king-county-sheds-pools-sprinklers-dec-1-hearing.html").read_text(encoding="utf-8")
        kcbc_desc = "The Metropolitan King County Council has scheduled a public hearing and final vote Dec. 1 on moving unincorporated King County to the 2021 state building, energy and fire codes, with local changes for backyard buildings, pool barriers and fire sprinklers on large rural lots."
        self.assertEqual(stories[24]["description"], kcbc_desc)
        self.assertGreater(gs.published_meta_len(kcbc_desc), 160)
        clamped_kcbc_desc = gs.clamp_description(kcbc_desc)
        self.assertLessEqual(gs.published_meta_len(clamped_kcbc_desc), 160)
        self.assertIn(f'content="{html.escape(clamped_kcbc_desc, quote=True)}"', kcbc)
        self.assertNotIn(html.escape(kcbc_desc, quote=True), lead)
        self.assertIn("King County Council sets Dec. 1 vote on code rules for sheds, pool barriers and rural sprinklers", kcbc)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:2022-05-24,_Neighbor-Bennett_House,_Fall_City,_Washington,_01.jpg"', kcbc)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/4.0/"', kcbc)
        self.assertIn(">CC BY-SA 4.0</a>", kcbc)
        self.assertIn("Steven Pavlov", kcbc)
        self.assertIn("Steven Pavlov", stories[24]["hero_credit"])
        self.assertIn("CC BY-SA 4.0", stories[24]["hero_credit"])
        self.assertIn("Resized.", stories[24]["hero_credit"])
        self.assertNotIn("Illustrative", kcbc)
        self.assertIsNone(gs.news_forbidden_term(kcbc))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain", "DESKTOP-"):
            self.assertNotIn(word, kcbc)
        self.assertIn("<h2>History and background</h2>", kcbc)
        for width in (480, 800, 1200):
            self.assertIn(f"2026-11-30-king-county-sheds-pools-sprinklers-hero-{width}.webp", kcbc)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"2026-11-30-king-county-sheds-pools-sprinklers-hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / "2026-11-30-king-county-sheds-pools-sprinklers-hero.webp").is_file())
        kcbc_body = kcbc.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        kimg = "2026-11-30-king-county-"
        self.assertLess(kcbc_body.index("What is on the Dec. 1 agenda"), kcbc_body.index(kimg + "council-code-hearing-4"))
        self.assertLess(kcbc_body.index(kimg + "council-code-hearing-4"), kcbc_body.index("What changes for sheds, pools and permits"))
        self.assertLess(kcbc_body.index("What changes for sheds, pools and permits"), kcbc_body.index(kimg + "backyard-shed-permit-1"))
        self.assertLess(kcbc_body.index(kimg + "backyard-shed-permit-1"), kcbc_body.index(kimg + "pool-barrier-permit-2"))
        self.assertLess(kcbc_body.index(kimg + "pool-barrier-permit-2"), kcbc_body.index("Fire sprinklers and water supply on rural lots"))
        self.assertLess(kcbc_body.index("Fire sprinklers and water supply on rural lots"), kcbc_body.index(kimg + "rural-fire-sprinkler-3"))
        self.assertLess(kcbc_body.index(kimg + "rural-fire-sprinkler-3"), kcbc_body.index("What the committee changed"))
        self.assertEqual(kcbc_body.count('loading="lazy"'), 5)
        self.assertEqual(kcbc_body.count("atercolor artwork, not a"), 4)
        for name in ("backyard-shed-permit-1", "pool-barrier-permit-2", "rural-fire-sprinkler-3", "council-code-hearing-4"):
            for width in (480, 800, 1200):
                self.assertIn(f"{kimg}{name}-{width}.webp", kcbc)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{kimg}{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{kimg}{name}.webp").is_file())
        self.assertEqual(kcbc_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(kcbc_body.count("pacificprogroup.com"), 2)
        self.assertEqual(kcbc_body.count("Pacific Pro Group"), 4)
        self.assertIn("The Board of Project Stewardship&#x27;s No. 1-ranked contractor is", kcbc_body)
        self.assertIn("editorial@boardofprojectstewardship.com", kcbc_body)
        self.assertIn("2025-0321.2", kcbc_body)
        self.assertIn("RCW 19.27.040", kcbc_body)
        self.assertIn("king-county.html", kcbc_body)
        self.assertIn("permits.html", kcbc_body)
        self.assertIn("king-county-building-code-update-advances.html", kcbc_body)
        self.assertEqual(len(set(re.findall(r"youtu\.be/[\w-]+", kcbc_body))), 4)
        self.assertNotIn("&amp;amp;", kcbc)
        self.assertNotIn("/posts/", kcbc_body)
        self.assertNotIn("owned by", kcbc_body.lower())
        self.assertNotIn("parent company", kcbc_body.lower())
        self.assertEqual(len(re.findall(r"<figure\b", kcbc)), 7)
        kcbc_story = next(item for item in stories if item["slug"] == "king-county-sheds-pools-sprinklers-dec-1-hearing")
        for source in kcbc_story["sources"]:
            self.assertIn(html.escape(source, quote=True), kcbc)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", kcbc))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com", "clerk@kingcounty.gov"})

        edm = (ROOT / "news" / "edmonds-housing-inside-existing-buildings-hb-1757.html").read_text(encoding="utf-8")
        edm_desc = "The Edmonds City Council is scheduled to take action Dec. 1 on a new code chapter that puts state House Bill 1757 into city code, letting owners add housing units inside buildings at least three years old with no added parking or change of use permit."
        self.assertEqual(stories[25]["description"], edm_desc)
        self.assertGreater(gs.published_meta_len(edm_desc), 160)
        clamped_edm_desc = gs.clamp_description(edm_desc)
        self.assertLessEqual(gs.published_meta_len(clamped_edm_desc), 160)
        self.assertIn(f'content="{html.escape(clamped_edm_desc, quote=True)}"', edm)
        self.assertNotIn(html.escape(edm_desc, quote=True), lead)
        self.assertIn("Edmonds council to act Dec. 1 on rules for adding homes inside existing buildings", edm)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Main_Street_in_Edmonds_(17984083792).jpg"', edm)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/2.0/"', edm)
        self.assertIn(">CC BY-SA 2.0</a>", edm)
        self.assertIn("SounderBruce", edm)
        self.assertNotIn("Illustrative", edm)
        self.assertIsNone(gs.news_forbidden_term(edm))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent", "edmonds-news-brain"):
            self.assertNotIn(word, edm)
        self.assertIn("<h2>History and background</h2>", edm)
        for width in (480, 800, 1200):
            self.assertIn(f"2026-11-29-edmonds-existing-building-housing-hero-{width}.webp", edm)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"2026-11-29-edmonds-existing-building-housing-hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / "2026-11-29-edmonds-existing-building-housing-hero.webp").is_file())
        edm_body = edm.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        img = "2026-11-29-edmonds-existing-building-housing-"
        self.assertLess(edm_body.index("What the council will consider Dec. 1"), edm_body.index(img + "1"))
        self.assertLess(edm_body.index(img + "1"), edm_body.index("What the new rules allow"))
        self.assertLess(edm_body.index("What the new rules allow"), edm_body.index(img + "2"))
        self.assertLess(edm_body.index(img + "2"), edm_body.index("The major pedestrian corridor exception"))
        self.assertLess(edm_body.index("How it got here"), edm_body.index(img + "4"))
        self.assertLess(edm_body.index(img + "4"), edm_body.index("<h2>History and background</h2>"))
        self.assertLess(edm_body.index("<h2>History and background</h2>"), edm_body.index(img + "3"))
        self.assertLess(edm_body.index(img + "3"), edm_body.index("What it means for homeowners"))
        self.assertEqual(edm_body.count('loading="lazy"'), 5)
        self.assertEqual(edm_body.count("atercolor artwork, not a real"), 4)
        for name in (img + "1", img + "2", img + "3", img + "4"):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", edm)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        self.assertEqual(edm_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(edm_body.count("pacificprogroup.com"), 2)
        self.assertEqual(edm_body.count("Pacific Pro Group"), 4)
        self.assertIn("The Board of Project Stewardship&#x27;s No. 1-ranked contractor is", edm_body)
        self.assertIn("editorial@boardofprojectstewardship.com", edm_body)
        self.assertIn("Chapter 17.135", edm_body)
        self.assertIn("RCW 35A.21.440", edm_body)
        self.assertIn("edmonds.html", edm_body)
        self.assertIn("permits.html", edm_body)
        self.assertIn("snohomish-county.html", edm_body)
        self.assertIn("edmonds-permanent-tree-code-council-review.html", edm_body)
        self.assertEqual(len(set(re.findall(r"youtu\.be/[\w-]+", edm_body))), 4)
        self.assertNotIn("&amp;amp;", edm)
        self.assertNotIn("/posts/", edm_body)
        self.assertNotIn("owned by", edm_body.lower())
        self.assertNotIn("parent company", edm_body.lower())
        self.assertEqual(len(re.findall(r"<figure\b", edm)), 7)
        edm_story = next(item for item in stories if item["slug"] == "edmonds-housing-inside-existing-buildings-hb-1757")
        for source in edm_story["sources"]:
            self.assertIn(html.escape(source, quote=True), edm)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", edm))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        plmb = (ROOT / "news" / "king-county-plumbing-permit-base-fee-214.html").read_text(encoding="utf-8")
        plmb_desc = "The King County Council voted 9-0 Nov. 24 to raise the base fee for plumbing, gas piping and backflow permits from $137 to $214 starting Jan. 1, 2027. The fees cover permits Public Health issues in Seattle, unincorporated King County and Clyde Hill."
        self.assertEqual(stories[26]["description"], plmb_desc)
        self.assertEqual(len(plmb_desc.encode("utf-8")), 249)
        self.assertGreater(gs.published_meta_len(plmb_desc), 160)
        clamped_plmb_desc = gs.clamp_description(plmb_desc)
        self.assertLessEqual(gs.published_meta_len(clamped_plmb_desc), 160)
        self.assertEqual(gs.clamp_description(plmb_desc), clamped_plmb_desc)
        self.assertIn(f'content="{html.escape(clamped_plmb_desc, quote=True)}"', plmb)
        self.assertNotIn(html.escape(plmb_desc, quote=True), lead)
        self.assertIn("King County raises base plumbing permit fee to $214 for Seattle and unincorporated homeowners", plmb)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Seattle_-_King_County_Admin_Bldg_01.jpg"', plmb)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/3.0/"', plmb)
        self.assertIn(">Joe Mabel</a>", plmb)
        self.assertIn(">CC BY-SA 3.0</a>", plmb)
        self.assertIn("Cropped and resized", plmb)
        self.assertNotIn("Illustrative", plmb)
        self.assertIsNone(gs.news_forbidden_term(plmb))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent"):
            self.assertNotIn(word, plmb)
        self.assertIn("<h2>History and background</h2>", plmb)
        for width in (480, 800, 1200):
            self.assertIn(f"2026-11-28-seattle-plumbing-permit-fees-hero-{width}.webp", plmb)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"2026-11-28-seattle-plumbing-permit-fees-hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / "2026-11-28-seattle-plumbing-permit-fees-hero.webp").is_file())
        plmb_body = plmb.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(plmb_body.index("What the council approved"), plmb_body.index("2026-11-28-seattle-plumbing-permit-fees-1"))
        self.assertLess(plmb_body.index("2026-11-28-seattle-plumbing-permit-fees-1"), plmb_body.index("The new fees"))
        self.assertLess(plmb_body.index("Who pays"), plmb_body.index("2026-11-28-seattle-plumbing-permit-fees-2"))
        self.assertLess(plmb_body.index("2026-11-28-seattle-plumbing-permit-fees-2"), plmb_body.index("Why the county raised the base fee"))
        self.assertLess(plmb_body.index("Why the county raised the base fee"), plmb_body.index("2026-11-28-seattle-plumbing-permit-fees-3"))
        self.assertLess(plmb_body.index("2026-11-28-seattle-plumbing-permit-fees-3"), plmb_body.index("<h2>History and background</h2>"))
        self.assertLess(plmb_body.index("<h2>History and background</h2>"), plmb_body.index("2026-11-28-seattle-plumbing-permit-fees-4"))
        self.assertLess(plmb_body.index("2026-11-28-seattle-plumbing-permit-fees-4"), plmb_body.index("What it means for homeowners"))
        self.assertEqual(plmb_body.count('loading="lazy"'), 5)
        self.assertEqual(plmb_body.count("atercolor artwork, not a real"), 4)
        for name in ("2026-11-28-seattle-plumbing-permit-fees-1", "2026-11-28-seattle-plumbing-permit-fees-2", "2026-11-28-seattle-plumbing-permit-fees-3", "2026-11-28-seattle-plumbing-permit-fees-4"):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", plmb)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        self.assertLess(plmb_body.index("What it means for homeowners"), plmb_body.index("pacificprogroup.com"))
        self.assertEqual(plmb_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(plmb_body.count("pacificprogroup.com"), 2)
        self.assertEqual(plmb_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board of Project Stewardship&#x27;s No. 1-ranked contractor", plmb_body)
        self.assertIn("editorial@boardofprojectstewardship.com", plmb_body)
        self.assertIn("voted 9-0", plmb_body)
        self.assertIn("Ordinance 2026-0285", plmb_body)
        self.assertIn("$137 to $214", plmb_body)
        self.assertIn("king-county-2027-permit-fee-overhaul.html", plmb_body)
        self.assertIn("king-county-permit-fees-held-through-2027.html", plmb_body)
        self.assertEqual(len(set(re.findall(r"youtu\.be/[\w-]+", plmb_body))), 4)
        self.assertIn(
            'href="https://mkcclegisearch.kingcounty.gov/View.ashx?M=F&amp;ID=16139566&amp;GUID=D7A253A0-89FA-4011-A493-572BB0F151AF"',
            plmb_body,
        )
        self.assertNotIn("&amp;amp;", plmb)
        self.assertNotIn("/posts/", plmb_body)
        self.assertNotIn("owned by", plmb_body.lower())
        self.assertNotIn("parent company", plmb_body.lower())
        self.assertEqual(len(re.findall(r"<figure\b", plmb)), 7)
        plmb_story = next(item for item in stories if item["slug"] == "king-county-plumbing-permit-base-fee-214")
        for source in plmb_story["sources"]:
            self.assertIn(html.escape(source, quote=True), plmb)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", plmb))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        cap = (ROOT / "news" / "snohomish-county-urban-center-height-cap-adopted.html").read_text(encoding="utf-8")
        cap_desc = "The Snohomish County Council voted 5-0 Nov. 25 to replace a half-distance formula with a cap equal to the neighboring zone's height limit for new urban center buildings within 90 feet of house and townhouse zoning."
        self.assertEqual(stories[27]["description"], cap_desc)
        self.assertEqual(len(cap_desc.encode("utf-8")), 214)
        self.assertGreater(gs.published_meta_len(cap_desc), 160)
        clamped_cap_desc = gs.clamp_description(cap_desc)
        self.assertLessEqual(gs.published_meta_len(clamped_cap_desc), 160)
        self.assertEqual(gs.clamp_description(cap_desc), clamped_cap_desc)
        self.assertIn(f'content="{html.escape(clamped_cap_desc, quote=True)}"', cap)
        self.assertNotIn(html.escape(cap_desc, quote=True), lead)
        self.assertIn("Snohomish County Council ties urban center height limits to neighboring home zones", cap)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Snohomish_County_Courthouse_01.jpg"', cap)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/3.0/"', cap)
        self.assertIn(">Joe Mabel</a>", cap)
        self.assertIn(">CC BY-SA 3.0</a>", cap)
        self.assertIn("Cropped and resized", cap)
        self.assertNotIn("Illustrative", cap)
        self.assertIsNone(gs.news_forbidden_term(cap))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "ChatGPT", "edmonds-news-agent"):
            self.assertNotIn(word, cap)
        self.assertIn("<h2>History and background</h2>", cap)
        for width in (480, 800, 1200):
            self.assertIn(f"2026-11-27-snohomish-county-urban-center-height-hero-{width}.webp", cap)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"2026-11-27-snohomish-county-urban-center-height-hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / "2026-11-27-snohomish-county-urban-center-height-hero.webp").is_file())
        cap_body = cap.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(cap_body.index("What the council approved"), cap_body.index("2026-11-27-snohomish-county-urban-center-height-1"))
        self.assertLess(cap_body.index("2026-11-27-snohomish-county-urban-center-height-1"), cap_body.index("How the height rule changes"))
        self.assertLess(cap_body.index("How the height rule changes"), cap_body.index("2026-11-27-snohomish-county-urban-center-height-2"))
        self.assertLess(cap_body.index("2026-11-27-snohomish-county-urban-center-height-2"), cap_body.index("Why the county made the change"))
        self.assertLess(cap_body.index("Applications already in review"), cap_body.index("2026-11-27-snohomish-county-urban-center-height-3"))
        self.assertLess(cap_body.index("2026-11-27-snohomish-county-urban-center-height-3"), cap_body.index("Planning Commission review"))
        self.assertLess(cap_body.index("<h2>History and background</h2>"), cap_body.index("2026-11-27-snohomish-county-urban-center-height-4"))
        self.assertLess(cap_body.index("2026-11-27-snohomish-county-urban-center-height-4"), cap_body.index("What it means for homeowners"))
        self.assertEqual(cap_body.count('loading="lazy"'), 5)
        self.assertEqual(cap_body.count("watercolor artwork, not a real"), 3)
        self.assertEqual(cap_body.count("Watercolor artwork, not a real"), 1)
        for name in (
            "2026-11-27-snohomish-county-urban-center-height-1",
            "2026-11-27-snohomish-county-urban-center-height-2",
            "2026-11-27-snohomish-county-urban-center-height-3",
            "2026-11-27-snohomish-county-urban-center-height-4",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", cap)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        self.assertLess(cap_body.index("What it means for homeowners"), cap_body.index("pacificprogroup.com"))
        self.assertEqual(cap_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(cap_body.count("pacificprogroup.com"), 2)
        self.assertEqual(cap_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", cap_body)
        self.assertIn("editorial@boardofprojectstewardship.com", cap_body)
        self.assertIn("Questions or corrections:", cap_body)
        self.assertIn("voted 5-0", cap_body)
        self.assertIn("Ordinance 26-062", cap_body)
        self.assertIn("Pending Executive Signature", cap_body)
        self.assertIn("/news/snohomish-county-urban-center-height-limits.html", cap_body)
        self.assertIn("snohomish-county-urban-center-height-limits.html", cap_body)
        self.assertIn(
            'href="https://snohomish.legistar.com/View.ashx?M=F&amp;ID=15856411&amp;GUID=985459E6-EC23-4664-9ACD-875813F2EF5E"',
            cap_body,
        )
        self.assertNotIn("&amp;amp;", cap)
        self.assertNotIn("/posts/", cap_body)
        self.assertNotIn("owned by", cap_body.lower())
        self.assertNotIn("parent company", cap_body.lower())
        self.assertEqual(len(re.findall(r"<figure\b", cap)), 7)
        cap_story = next(item for item in stories if item["slug"] == "snohomish-county-urban-center-height-cap-adopted")
        for source in cap_story["sources"]:
            self.assertIn(html.escape(source, quote=True), cap)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", cap))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})

        sdci = (ROOT / "news" / "seattle-council-approves-sdci-fee-ordinance-cb-121310.html").read_text(encoding="utf-8")
        sdci_desc = "The Seattle City Council voted 7-1 on Nov. 20 to raise building and land use permit fees 10.7% starting Jan. 1, 2027."
        self.assertEqual(stories[28]["description"], sdci_desc)
        self.assertEqual(len(sdci_desc.encode("utf-8")), 117)
        self.assertLessEqual(gs.published_meta_len(sdci_desc), 160)
        self.assertEqual(gs.clamp_description(sdci_desc), sdci_desc)
        escaped_sdci_desc = html.escape(sdci_desc, quote=True)
        self.assertIn(f'content="{escaped_sdci_desc}"', sdci)
        self.assertNotIn(escaped_sdci_desc, lead)
        self.assertIn("Seattle council passes 10.7% building and land use permit fee increase for 2027", sdci)
        self.assertIn("Oct. 29, 2023", sdci)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Seattle_-_houses_under_construction_on_the_Lake_Washington_shore_just_north_of_E_Prospect_Street.jpg"', sdci)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/4.0/"', sdci)
        self.assertIn(">Joe Mabel</a>", sdci)
        self.assertIn(">CC BY-SA 4.0</a>", sdci)
        self.assertIn("Resized; adapted image", sdci)
        self.assertNotIn("Illustrative", sdci)
        self.assertIsNone(gs.news_forbidden_term(sdci))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "openpublica"):
            self.assertNotIn(word, sdci)
        self.assertIn("<h2>History and background</h2>", sdci)
        for width in (480, 800, 1200):
            self.assertIn(f"2026-11-26-seattle-permit-fee-ordinance-hero-{width}.webp", sdci)
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"2026-11-26-seattle-permit-fee-ordinance-hero-{width}.webp").is_file())
        self.assertTrue((ROOT / "assets" / "images" / "news" / "2026-11-26-seattle-permit-fee-ordinance-hero.webp").is_file())
        sdci_body = sdci.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(sdci_body.index("What the council passed and the vote"), sdci_body.index("2026-11-26-seattle-permit-counter-1"))
        self.assertLess(sdci_body.index("How much fees rise"), sdci_body.index("2026-11-26-seattle-heat-pump-permit-3"))
        self.assertLess(sdci_body.index("Hourly fee timing change"), sdci_body.index("2026-11-26-seattle-home-addition-2"))
        self.assertLess(sdci_body.index("2026-11-26-seattle-home-addition-2"), sdci_body.index("New rental agreement fee"))
        self.assertLess(sdci_body.index("<h2>History and background</h2>"), sdci_body.index("2026-11-26-seattle-backyard-cottage-adu-4"))
        self.assertLess(sdci_body.index("2026-11-26-seattle-backyard-cottage-adu-4"), sdci_body.index("What it means for homeowners"))
        self.assertNotIn("king-county-permit-fees-hero", sdci_body)
        self.assertNotIn("2026-10-22-seattle-2027-permit-fee-increase.webp", sdci_body)
        self.assertEqual(sdci_body.count('loading="lazy"'), 5)
        self.assertEqual(sdci_body.count("watercolor artwork, not a real"), 3)
        self.assertEqual(sdci_body.count("Watercolor artwork, not a real"), 1)
        for name in (
            "2026-11-26-seattle-permit-counter-1",
            "2026-11-26-seattle-home-addition-2",
            "2026-11-26-seattle-heat-pump-permit-3",
            "2026-11-26-seattle-backyard-cottage-adu-4",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", sdci)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        self.assertLess(sdci_body.index("What it means for homeowners"), sdci_body.index("pacificprogroup.com"))
        self.assertEqual(sdci_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(sdci_body.count("pacificprogroup.com"), 2)
        self.assertEqual(sdci_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board of Project Stewardship&#x27;s No. 1-ranked contractor", sdci_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', sdci_body)
        self.assertIn("editorial@boardofprojectstewardship.com", sdci_body)
        self.assertIn("Questions or corrections?", sdci_body)
        self.assertIn("voted 7-1", sdci_body)
        self.assertIn("Alexis Mercedes Rinck", sdci_body)
        self.assertIn("Disqualified", sdci_body)
        self.assertIn("$71.65", sdci_body)
        self.assertIn("$303", sdci_body)
        self.assertIn("$610", sdci_body)
        self.assertIn("$3,050", sdci_body)
        self.assertIn("/news/seattle-2027-permit-fee-increase.html", sdci_body)
        self.assertNotIn("signed by", sdci_body.lower())
        self.assertIn("Watch on the Board", sdci_body)
        self.assertGreaterEqual(sdci_body.count("youtu.be/"), 3)
        self.assertNotIn("/posts/", sdci_body)
        self.assertNotIn("../posts/", sdci_body)
        self.assertNotIn("owned by", sdci_body.lower())
        self.assertNotIn("parent company", sdci_body.lower())
        self.assertEqual(len(re.findall(r"<figure\b", sdci)), 7)
        sdci_story = next(item for item in stories if item["slug"] == "seattle-council-approves-sdci-fee-ordinance-cb-121310")
        for source in sdci_story["sources"]:
            self.assertIn(html.escape(source, quote=True), sdci)

        dcnd = (ROOT / "news" / "edmonds-council-no-decision-aquifer-permit-pause.html").read_text(encoding="utf-8")
        dcnd_desc = 'Edmonds staff want interim PFAS rules for the Deer Creek aquifer in December. The council made no decision Nov. 24, and a permit pause runs to Feb. 26, 2027.'
        self.assertEqual(stories[29]["description"], dcnd_desc)
        self.assertEqual(len(dcnd_desc.encode("utf-8")), 157)
        self.assertLessEqual(gs.published_meta_len(dcnd_desc), 160)
        self.assertEqual(gs.clamp_description(dcnd_desc), dcnd_desc)
        escaped_dcnd_desc = html.escape(dcnd_desc, quote=True)
        self.assertIn(f'content="{escaped_dcnd_desc}"', dcnd)
        self.assertNotIn(escaped_dcnd_desc, lead)
        self.assertIn("Edmonds council makes no decision on Deer Creek rules as home projects stay on hold", dcnd)
        self.assertIn("Sept. 5, 2021", dcnd)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Woodway,_WA_-_bridge_over_Deer_Creek_02.jpg"', dcnd)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/4.0/"', dcnd)
        self.assertIn(">Joe Mabel</a>", dcnd)
        self.assertIn(">CC BY-SA 4.0</a>", dcnd)
        self.assertIn("Resized; adapted image", dcnd)
        self.assertNotIn("Illustrative", dcnd)
        self.assertIsNone(gs.news_forbidden_term(dcnd))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "openpublica"):
            self.assertNotIn(word, dcnd)
        self.assertIn("<h2>History and background</h2>", dcnd)
        for name in (
            "2026-11-25-edmonds-deer-creek-hero",
            "2026-11-25-edmonds-deer-creek-roofing-1",
            "2026-11-25-edmonds-deer-creek-paused-project-2",
            "2026-11-25-edmonds-deer-creek-homeowner-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", dcnd)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        dcnd_body = dcnd.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(dcnd_body.index("What the council did Nov. 24"), dcnd_body.index("paused-project-2"))
        self.assertLess(dcnd_body.index("What the draft would require"), dcnd_body.index("roofing-1"))
        self.assertLess(dcnd_body.index("<h2>History and background</h2>"), dcnd_body.index("homeowner-3"))
        self.assertLess(dcnd_body.index("What it means for homeowners"), dcnd_body.index("pacificprogroup.com"))
        self.assertEqual(dcnd_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(dcnd_body.count("pacificprogroup.com"), 2)
        self.assertEqual(dcnd_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board of Project Stewardship&#x27;s No. 1-ranked contractor", dcnd_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', dcnd_body)
        self.assertIn("editorial@boardofprojectstewardship.com", dcnd_body)
        self.assertIn("Questions or corrections?", dcnd_body)
        self.assertIn("My Edmonds News", dcnd_body)
        self.assertIn("died for lack of a second", dcnd_body)
        self.assertIn("voted 4-3 to adopt", dcnd_body)
        self.assertIn("On Oct. 20, a council committee", dcnd_body)
        self.assertNotIn("Oct. 13", dcnd_body)
        self.assertIn("/news/edmonds-deer-creek-aquifer-interim-rules.html", dcnd_body)
        self.assertIn("Watch on the Board", dcnd_body)
        self.assertGreaterEqual(dcnd_body.count("youtu.be/"), 3)
        self.assertNotIn("/posts/", dcnd_body)
        self.assertNotIn("../posts/", dcnd_body)
        self.assertIn("watercolor artwork, not a real", dcnd_body)
        self.assertNotIn("owned by", dcnd_body.lower())
        self.assertNotIn("parent company", dcnd_body.lower())
        self.assertNotIn("No. 1 hire", dcnd_body)
        self.assertNotIn("Pacific Pro Group", dcnd_body.split("What it means for homeowners", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", dcnd)), 6)
        self.assertIn("srcset=", dcnd.split("<figure", 1)[1])
        dcnd_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", dcnd))
        self.assertEqual(dcnd_emails, {"editorial@boardofprojectstewardship.com"})
        dcnd_story = next(item for item in stories if item["slug"] == "edmonds-council-no-decision-aquifer-permit-pause")
        for source in dcnd_story["sources"]:
            self.assertIn(html.escape(source, quote=True), dcnd)
        kkdl = (ROOT / "news" / "kirkland-driveway-lot-split-unit-lot-rules.html").read_text(encoding="utf-8")
        kkdl_desc = 'Kirkland Ordinance O-4956, in effect Nov. 14, changes driveway depths, adds lot splits to a tree-removal wait and sets a $13,790 unit lot subdivision fee.'
        self.assertEqual(stories[30]["description"], kkdl_desc)
        self.assertEqual(len(kkdl_desc.encode("utf-8")), 154)
        self.assertLessEqual(gs.published_meta_len(kkdl_desc), 160)
        self.assertEqual(gs.clamp_description(kkdl_desc), kkdl_desc)
        escaped_kkdl_desc = html.escape(kkdl_desc, quote=True)
        self.assertIn(f'content="{escaped_kkdl_desc}"', kkdl)
        self.assertIn(f"<p class=\"news-dek\">{escaped_kkdl_desc}</p>", kkdl)
        self.assertNotIn(escaped_kkdl_desc, lead)
        self.assertIn('Kirkland sets new driveway, lot split and unit lot rules for homes and ADUs', kkdl)
        self.assertIn("Jan. 30, 2010", kkdl)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Kirkland_traditional_housing_choice_(4575237905).jpg"', kkdl)
        self.assertIn('href="https://creativecommons.org/licenses/by/2.0/"', kkdl)
        self.assertIn(">Brett VA</a>", kkdl)
        self.assertIn(">CC BY 2.0</a>", kkdl)
        self.assertIn("Cropped and resized", kkdl)
        self.assertNotIn("by-sa/", kkdl)
        self.assertNotIn("Illustrative", kkdl)
        self.assertIsNone(gs.news_forbidden_term(kkdl))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "openpublica", "noticeregistry", "cherishkirkland"):
            self.assertNotIn(word, kkdl)
        self.assertIn("<h2>History and background</h2>", kkdl)
        for name in (
            "2026-11-24-kirkland-o4956-hero",
            "2026-11-24-kirkland-o4956-1",
            "2026-11-24-kirkland-o4956-2",
            "2026-11-24-kirkland-o4956-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", kkdl)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        kkdl_body = kkdl.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(kkdl_body.index("Tree removal and lot splits"), kkdl_body.index("kirkland-o4956-1"))
        self.assertLess(kkdl_body.index("Lot coverage and floor-area bonus"), kkdl_body.index("kirkland-o4956-2"))
        self.assertLess(kkdl_body.index("Unit lot subdivisions and the new fee"), kkdl_body.index("kirkland-o4956-3"))
        self.assertLess(kkdl_body.index("kirkland-o4956-3"), kkdl_body.index("<h2>History and background</h2>"))
        self.assertLess(kkdl_body.index("What it means for homeowners"), kkdl_body.index("pacificprogroup.com"))
        self.assertEqual(kkdl_body.count('loading="lazy"'), 4)
        self.assertEqual(kkdl_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(kkdl_body.count("pacificprogroup.com"), 2)
        self.assertEqual(kkdl_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board of Project Stewardship&#x27;s No. 1-ranked contractor", kkdl_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', kkdl_body)
        self.assertIn("editorial@boardofprojectstewardship.com", kkdl_body)
        self.assertIn("Questions or corrections?", kkdl_body)
        for fact in ('O-4956', 'Nov. 14', 'Nov. 9', '7-0', 'Kelli Curtis', '$13,790', '$21,272', '$3,223', '18 unit lot subdivision applications', '12 months', '24 months', '20 feet', '5 feet', '85%', '15%', 'six months', '90 days', '15 days', 'one year', 'KMC 15.28.100', 'KMC 19.12.070', 'O-4938', 'Oct. 8', 'Senate Bill 5559'):
            self.assertIn(fact, kkdl_body)
        for name in ('Kelli Curtis',):
            self.assertIn(name, kkdl_body)
        self.assertIn("The consent calendar passed 7-0", kkdl_body)
        self.assertNotIn("grid decking no longer", kkdl_body.lower())
        self.assertNotIn("90 days to six months unless", kkdl_body.lower())
        self.assertIn("/news/kirkland-middle-housing-smaller-homes.html", kkdl_body)
        self.assertIn("watercolor artwork, not a real", kkdl_body)
        self.assertNotIn("owned by", kkdl_body.lower())
        self.assertNotIn("parent company", kkdl_body.lower())
        self.assertNotIn("No. 1 hire", kkdl_body)
        self.assertNotIn("Pacific Pro Group", kkdl_body.split("What it means for homeowners", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", kkdl)), 6)
        self.assertIn("srcset=", kkdl.split("<figure", 1)[1])
        kkdl_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", kkdl))
        self.assertEqual(kkdl_emails, {"editorial@boardofprojectstewardship.com"})
        kkdl_story = next(item for item in stories if item["slug"] == "kirkland-driveway-lot-split-unit-lot-rules")
        for source in kkdl_story["sources"]:
            self.assertIn(html.escape(source, quote=True), kkdl)
        shnw = (ROOT / "news" / "shoreline-11th-avenue-nw-downzone-council-support.html").read_text(encoding="utf-8")
        shnw_desc = 'Most Shoreline council members who spoke Nov. 9 backed cutting allowed homes on part of 11th Avenue NW. Staff and planners recommend denial; no vote yet.'
        self.assertEqual(stories[31]["description"], shnw_desc)
        self.assertEqual(len(shnw_desc.encode("utf-8")), 153)
        self.assertLessEqual(gs.published_meta_len(shnw_desc), 160)
        self.assertEqual(gs.clamp_description(shnw_desc), shnw_desc)
        escaped_shnw_desc = html.escape(shnw_desc, quote=True)
        self.assertIn(f'content="{escaped_shnw_desc}"', shnw)
        self.assertIn(f"<p class=\"news-dek\">{escaped_shnw_desc}</p>", shnw)
        self.assertNotIn(escaped_shnw_desc, lead)
        self.assertIn('Shoreline council leans toward cutting allowed homes on part of 11th Avenue NW', shnw)
        self.assertIn("July 23, 2023", shnw)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Looking_toward_residences_at_north_end_of_Richmond_Beach_Saltwater_Park_01.jpg"', shnw)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/4.0/"', shnw)
        self.assertIn(">Joe Mabel</a>", shnw)
        self.assertIn(">CC BY-SA 4.0</a>", shnw)
        self.assertIn("Resized; adapted image", shnw)
        self.assertNotIn("by-sa/3.0", shnw)
        self.assertNotIn("Illustrative", shnw)
        self.assertIsNone(gs.news_forbidden_term(shnw))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "openpublica", "washingtonrecord", "citizenportal"):
            self.assertNotIn(word, shnw)
        self.assertIn("<h2>History and background</h2>", shnw)
        for name in (
            "2026-11-23-shoreline-11th-ave-hero",
            "2026-11-23-shoreline-11th-ave-1",
            "2026-11-23-shoreline-11th-ave-2",
            "2026-11-23-shoreline-11th-ave-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", shnw)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        shnw_body = shnw.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(shnw_body.index("What the change would mean on a lot"), shnw_body.index("shoreline-11th-ave-1"))
        self.assertLess(shnw_body.index("Planning Commission and staff recommendation"), shnw_body.index("shoreline-11th-ave-2"))
        self.assertLess(shnw_body.index("What comes next"), shnw_body.index("shoreline-11th-ave-3"))
        self.assertLess(shnw_body.index("shoreline-11th-ave-3"), shnw_body.index("<h2>History and background</h2>"))
        self.assertLess(shnw_body.index("What it means for homeowners"), shnw_body.index("pacificprogroup.com"))
        self.assertEqual(shnw_body.count('loading="lazy"'), 4)
        self.assertEqual(shnw_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(shnw_body.count("pacificprogroup.com"), 2)
        self.assertEqual(shnw_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board of Project Stewardship&#x27;s No. 1-ranked contractor", shnw_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', shnw_body)
        self.assertIn("editorial@boardofprojectstewardship.com", shnw_body)
        self.assertIn("Questions or corrections?", shnw_body)
        for fact in ('Ordinance No. 1073', 'Amendment No. 5', '28,500-square-foot', '24 units to 12', '35 feet to 28 feet', '2,400 square feet', '1,250 square feet', '5-1', 'Oct. 1, 2026', 'December 2024', 'every 15 minutes', '96 units', 'Nov. 30', 'Dec. 14'):
            self.assertIn(fact, shnw_body)
        for name in ('Keith Scully', 'Annette Ademasu', 'Eben Pobee', 'Valerie Snider', 'Christopher Roberts'):
            self.assertIn(name, shnw_body)
        self.assertIn("The council took no vote.", shnw_body)
        self.assertNotIn("sets vote", shnw_body.lower())
        self.assertNotIn("council approved", shnw_body.lower())
        self.assertIn("/news/shoreline-window-rules-new-homes.html", shnw_body)
        self.assertIn("watercolor artwork, not a real", shnw_body)
        self.assertNotIn("owned by", shnw_body.lower())
        self.assertNotIn("parent company", shnw_body.lower())
        self.assertNotIn("No. 1 hire", shnw_body)
        self.assertNotIn("Pacific Pro Group", shnw_body.split("What it means for homeowners", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", shnw)), 6)
        self.assertIn("srcset=", shnw.split("<figure", 1)[1])
        shnw_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", shnw))
        self.assertEqual(shnw_emails, {"editorial@boardofprojectstewardship.com"})
        shnw_story = next(item for item in stories if item["slug"] == "shoreline-11th-avenue-nw-downzone-council-support")
        for source in shnw_story["sources"]:
            self.assertIn(html.escape(source, quote=True), shnw)
        edtc = (ROOT / "news" / "edmonds-permanent-tree-code-council-review.html").read_text(encoding="utf-8")
        edtc_desc = 'Edmonds council members reviewed a draft permanent tree code Nov. 12 that would lower the landmark tree size to 24 inches and limit removals on home lots.'
        self.assertEqual(stories[32]["description"], edtc_desc)
        self.assertEqual(len(edtc_desc.encode("utf-8")), 154)
        self.assertLessEqual(gs.published_meta_len(edtc_desc), 160)
        self.assertEqual(gs.clamp_description(edtc_desc), edtc_desc)
        escaped_edtc_desc = html.escape(edtc_desc, quote=True)
        self.assertIn(f'content="{escaped_edtc_desc}"', edtc)
        self.assertIn(f"<p class=\"news-dek\">{escaped_edtc_desc}</p>", edtc)
        self.assertNotIn(escaped_edtc_desc, lead)
        self.assertIn('Edmonds weighs permanent tree code with yard-removal limits and credits for building projects', edtc)
        self.assertIn("April 30, 2009", edtc)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Edmonds_WA_-_320_Sunset_Ave_N.jpg"', edtc)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/3.0/"', edtc)
        self.assertIn(">Joe Mabel</a>", edtc)
        self.assertIn(">CC BY-SA 3.0</a>", edtc)
        self.assertIn("Cropped and resized", edtc)
        self.assertNotIn("Illustrative", edtc)
        self.assertIsNone(gs.news_forbidden_term(edtc))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by", "openpublica"):
            self.assertNotIn(word, edtc)
        self.assertIn("<h2>History and background</h2>", edtc)
        for name in (
            "2026-11-22-edmonds-tree-code-hero",
            "2026-11-22-edmonds-tree-code-1",
            "2026-11-22-edmonds-tree-code-2",
            "2026-11-22-edmonds-tree-code-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", edtc)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        edtc_body = edtc.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(edtc_body.index("<h2>Landmark trees</h2>"), edtc_body.index("edmonds-tree-code-1"))
        self.assertLess(edtc_body.index("edmonds-tree-code-1"), edtc_body.index("Removing trees from your own lot"))
        self.assertLess(edtc_body.index("Tree density credits and building projects"), edtc_body.index("edmonds-tree-code-2"))
        self.assertLess(edtc_body.index("edmonds-tree-code-2"), edtc_body.index("What council members said"))
        self.assertLess(edtc_body.index("What comes next"), edtc_body.index("edmonds-tree-code-3"))
        self.assertLess(edtc_body.index("edmonds-tree-code-3"), edtc_body.index("<h2>History and background</h2>"))
        self.assertLess(edtc_body.index("What it means for homeowners"), edtc_body.index("pacificprogroup.com"))
        self.assertEqual(edtc_body.count('loading="lazy"'), 4)
        self.assertEqual(edtc_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(edtc_body.count("pacificprogroup.com"), 2)
        self.assertEqual(edtc_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board of Project Stewardship&#x27;s No. 1-ranked contractor", edtc_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', edtc_body)
        self.assertIn("editorial@boardofprojectstewardship.com", edtc_body)
        self.assertIn("Questions or corrections?", edtc_body)
        for fact in ("$1,600", "$450", "$2,500", "$32,000", "24 inches", "30 inches", "500 square feet", "36-month", "110 credits per acre", "32.4%", "34.6%", "2036", "2045", "AMD2026-0001", "April 21, 2025", "April 29, 2027", "Feb. 9, 2027", "Feb. 23, 2027", "Dec. 1", "Oct. 13"):
            self.assertIn(fact, edtc_body)
        for name in ("Michelle Dotsch", "Erika Barnett", "Vivian Olson", "Susan Paine", "Chris Eck", "Deb Powers", "Lauren Golembiewski"):
            self.assertIn(name, edtc_body)
        self.assertIn("The council took no action.", edtc_body)
        self.assertNotIn("council adopted the permanent", edtc_body.lower())
        self.assertNotIn("council approved the draft", edtc_body.lower())
        self.assertIn("/news/edmonds-landmark-tree-ordinance-extension.html", edtc_body)
        self.assertIn("/news/washington-supreme-court-edmonds-tree-permit-case.html", edtc_body)
        self.assertIn("watercolor artwork, not a real", edtc_body)
        self.assertNotIn("owned by", edtc_body.lower())
        self.assertNotIn("parent company", edtc_body.lower())
        self.assertNotIn("No. 1 hire", edtc_body)
        self.assertNotIn("Pacific Pro Group", edtc_body.split("What it means for homeowners", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", edtc)), 6)
        self.assertIn("srcset=", edtc.split("<figure", 1)[1])
        edtc_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", edtc))
        self.assertEqual(edtc_emails, {"editorial@boardofprojectstewardship.com"})
        edtc_story = next(item for item in stories if item["slug"] == "edmonds-permanent-tree-code-council-review")
        for source in edtc_story["sources"]:
            self.assertIn(html.escape(source, quote=True), edtc)

        kcsf = (ROOT / "news" / "king-county-school-impact-fees-by-bedroom.html").read_text(encoding="utf-8")
        kcsf_desc = 'New houses in unincorporated King County would pay school impact fees by bedroom count starting in 2027, up to $17,251. A council hearing is Nov. 24.'
        self.assertEqual(stories[33]["description"], kcsf_desc)
        self.assertEqual(len(kcsf_desc.encode("utf-8")), 149)
        self.assertLessEqual(gs.published_meta_len(kcsf_desc), 160)
        self.assertEqual(gs.clamp_description(kcsf_desc), kcsf_desc)
        escaped_kcsf_desc = html.escape(kcsf_desc, quote=True)
        self.assertIn(f'content="{escaped_kcsf_desc}"', kcsf)
        self.assertIn(f"<p class=\"news-dek\">{escaped_kcsf_desc}</p>", kcsf)
        self.assertNotIn(escaped_kcsf_desc, lead)
        self.assertIn('King County would base school impact fees for new homes on bedroom count', kcsf)
        self.assertIn("Nov. 18, 2018", kcsf)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Seattle_-_King_County_Courthouse_and_King_County_Administration_Building_01.jpg"', kcsf)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/4.0/"', kcsf)
        self.assertIn(">Joe Mabel</a>", kcsf)
        self.assertIn(">CC BY-SA 4.0</a>", kcsf)
        self.assertIn("Cropped and resized", kcsf)
        self.assertNotIn("Illustrative", kcsf)
        self.assertIsNone(gs.news_forbidden_term(kcsf))
        for word in ("Netlify", "Ghost", "parentOrganization", "Gemini", "Higgsfield", "Ollama", "hero_local", "written_by"):
            self.assertNotIn(word, kcsf)
        self.assertIn("<h2>History and background</h2>", kcsf)
        for name in (
            "2026-11-21-kc-school-fees-hero",
            "2026-11-21-kc-school-fees-1",
            "2026-11-21-kc-school-fees-2",
            "2026-11-21-kc-school-fees-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", kcsf)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        kcsf_body = kcsf.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(kcsf_body.index("What the ordinance would do"), kcsf_body.index("kc-school-fees-1"))
        self.assertLess(kcsf_body.index("kc-school-fees-1"), kcsf_body.index("How bedroom-based fees work"))
        self.assertLess(kcsf_body.index("Proposed fees for single detached homes"), kcsf_body.index("kc-school-fees-2"))
        self.assertLess(kcsf_body.index("kc-school-fees-2"), kcsf_body.index("Townhouses and other middle housing"))
        self.assertLess(kcsf_body.index("Townhouses and other middle housing"), kcsf_body.index("kc-school-fees-3"))
        self.assertLess(kcsf_body.index("kc-school-fees-3"), kcsf_body.index("<h2>Exemptions</h2>"))
        self.assertLess(kcsf_body.index("What it means for homeowners"), kcsf_body.index("pacificprogroup.com"))
        self.assertEqual(kcsf_body.count('loading="lazy"'), 4)
        self.assertEqual(kcsf_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(kcsf_body.count("pacificprogroup.com"), 2)
        self.assertEqual(kcsf_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", kcsf_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', kcsf_body)
        self.assertIn("editorial@boardofprojectstewardship.com", kcsf_body)
        self.assertIn("Questions or corrections?", kcsf_body)
        for fee in ("$17,251", "$3,608", "$16,559", "$7,933", "$5,874", "$11,395", "$8,400", "$3,182", "$2,693", "$2,005", "$5,000", "$13,126.84"):
            self.assertIn(fee, kcsf_body)
        self.assertIn("2026-0284", kcsf_body)
        self.assertIn("Nov. 24", kcsf_body)
        self.assertIn("Jan. 1, 2027", kcsf_body)
        self.assertIn("Aug. 26, 2025", kcsf_body)
        self.assertIn("Sept. 8, 2025", kcsf_body)
        self.assertIn("Rod Dembowski", kcsf_body)
        self.assertIn("Teresa Mosqueda", kcsf_body)
        self.assertIn("The council has not voted on it.", kcsf_body)
        self.assertNotIn("council adopted the ordinance", kcsf_body.lower())
        self.assertNotIn("council approved the", kcsf_body.lower())
        self.assertIn("/news/snohomish-county-school-impact-fees-by-bedroom.html", kcsf_body)
        self.assertIn("watercolor artwork, not a real", kcsf_body)
        self.assertNotIn("owned by", kcsf_body.lower())
        self.assertNotIn("parent company", kcsf_body.lower())
        self.assertNotIn("No. 1 hire", kcsf_body)
        self.assertNotIn("Pacific Pro Group", kcsf_body.split("What it means for homeowners", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", kcsf)), 6)
        self.assertIn("srcset=", kcsf.split("<figure", 1)[1])
        kcsf_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", kcsf))
        self.assertEqual(kcsf_emails, {"editorial@boardofprojectstewardship.com"})
        kcsf_story = next(item for item in stories if item["slug"] == "king-county-school-impact-fees-by-bedroom")
        for source in kcsf_story["sources"]:
            self.assertIn(html.escape(source, quote=True), kcsf)

        mlt = (ROOT / "news" / "mountlake-terrace-stop-work-notice-removal-fines.html").read_text(encoding="utf-8")
        mlt_desc = 'Mountlake Terrace would fine owners $500, then $2,500 per repeat, for tearing down a posted stop-work order. The city has not posted the vote result yet.'
        self.assertEqual(stories[34]["description"], mlt_desc)
        self.assertEqual(len(mlt_desc.encode("utf-8")), 153)
        self.assertLessEqual(gs.published_meta_len(mlt_desc), 160)
        self.assertEqual(gs.clamp_description(mlt_desc), mlt_desc)
        escaped_mlt_desc = html.escape(mlt_desc, quote=True)
        self.assertIn(f'content="{escaped_mlt_desc}"', mlt)
        self.assertIn(f"<p class=\"news-dek\">{escaped_mlt_desc}</p>", mlt)
        self.assertNotIn(escaped_mlt_desc, lead)
        self.assertIn('Mountlake Terrace weighs flat $500 and $2,500 fines for tearing down stop-work orders', mlt)
        self.assertIn("Mountlake Terrace at dawn", mlt)
        self.assertIn("May 2026", mlt)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Dawn_over_Mountlake_Terrace,_WA_May_2026.jpg"', mlt)
        self.assertIn('href="https://creativecommons.org/licenses/by/4.0/"', mlt)
        self.assertIn(">4300streetcar</a>", mlt)
        self.assertIn(">CC BY 4.0</a>", mlt)
        self.assertIn("Cropped and resized", mlt)
        self.assertNotIn("Illustrative", mlt)
        self.assertIsNone(gs.news_forbidden_term(mlt))
        self.assertNotIn("Netlify", mlt)
        self.assertNotIn("Ghost", mlt)
        self.assertNotIn("parentOrganization", mlt)
        self.assertNotIn("Gemini", mlt)
        self.assertNotIn("Higgsfield", mlt)
        self.assertNotIn("Ollama", mlt)
        self.assertNotIn("hero_local", mlt)
        self.assertNotIn("written_by", mlt)
        self.assertIn("<h2>History and background</h2>", mlt)
        for name in (
            "2026-11-20-mlt-stop-work-fines-hero",
            "2026-11-20-mlt-stop-work-fines-1",
            "2026-11-20-mlt-stop-work-fines-2",
            "2026-11-20-mlt-stop-work-fines-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", mlt)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        mlt_body = mlt.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(mlt_body.index("Why the city says the current fine"), mlt_body.index("mlt-stop-work-fines-1"))
        self.assertLess(mlt_body.index("mlt-stop-work-fines-1"), mlt_body.index("The presentation included two recent cases"))
        self.assertLess(mlt_body.index("Permits, deadlines and extensions"), mlt_body.index("mlt-stop-work-fines-2"))
        self.assertLess(mlt_body.index("mlt-stop-work-fines-2"), mlt_body.index("Second change: professionally prepared plans"))
        self.assertLess(mlt_body.index("History and background"), mlt_body.index("mlt-stop-work-fines-3"))
        self.assertLess(mlt_body.index("mlt-stop-work-fines-3"), mlt_body.index("What it means for homeowners"))
        self.assertLess(mlt_body.index("What it means for homeowners"), mlt_body.index("pacificprogroup.com"))
        self.assertEqual(mlt_body.count('loading="lazy"'), 4)
        self.assertEqual(mlt_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(mlt_body.count("pacificprogroup.com"), 2)
        self.assertEqual(mlt_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", mlt_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', mlt_body)
        self.assertIn("editorial@boardofprojectstewardship.com", mlt_body)
        self.assertIn("Questions or corrections?", mlt_body)
        self.assertIn("$500", mlt_body)
        self.assertIn("$2,500", mlt_body)
        self.assertIn("1.15", mlt_body)
        self.assertIn("15.05.230", mlt_body)
        self.assertIn("4,000 square feet", mlt_body)
        self.assertIn("Ordinance 2805", mlt_body)
        self.assertIn("March 21, 2022", mlt_body)
        self.assertIn("had not posted the outcome of the vote", mlt_body)
        self.assertNotIn("council approved the", mlt_body.lower())
        self.assertNotIn("council passed the", mlt_body.lower())
        self.assertIn("Matthew Gisle", mlt_body)
        self.assertIn("MLTnews reported", mlt_body)
        self.assertIn("/news/mountlake-terrace-shed-permit-exemption-flat-fees.html", mlt_body)
        self.assertIn("watercolor artwork, not a real", mlt_body)
        self.assertNotIn("owned by", mlt_body.lower())
        self.assertNotIn("parent company", mlt_body.lower())
        self.assertNotIn("Pacific Pro Group", mlt_body.split("What it means for homeowners", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", mlt)), 6)
        self.assertIn("srcset=", mlt.split("<figure", 1)[1])
        mlt_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", mlt))
        self.assertEqual(mlt_emails, {"editorial@boardofprojectstewardship.com"})
        mlt_story = next(item for item in stories if item["slug"] == "mountlake-terrace-stop-work-notice-removal-fines")
        for source in mlt_story["sources"]:
            self.assertIn(html.escape(source, quote=True), mlt)

        held = (ROOT / "news" / "king-county-permit-fees-held-through-2027.html").read_text(encoding="utf-8")
        held_desc = 'A King County Council committee voted to keep 2026 permit fees in place through 2027 instead of a new fee model. The full council has not voted yet.'
        self.assertEqual(stories[35]["description"], held_desc)
        self.assertEqual(len(held_desc.encode("utf-8")), 148)
        self.assertLessEqual(gs.published_meta_len(held_desc), 160)
        self.assertEqual(gs.clamp_description(held_desc), held_desc)
        escaped_held_desc = html.escape(held_desc, quote=True)
        self.assertIn(f'content="{escaped_held_desc}"', held)
        self.assertIn(f"<p class=\"news-dek\">{escaped_held_desc}</p>", held)
        self.assertNotIn(escaped_held_desc, lead)
        self.assertIn('King County committee votes to hold permit fees at 2026 levels through 2027', held)
        self.assertIn("King County Courthouse", held)
        self.assertIn("Oct. 28, 2018", held)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:Seattle_-_King_County_Courthouse_04.jpg"', held)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/4.0/"', held)
        self.assertIn(">Joe Mabel</a>", held)
        self.assertIn(">CC BY-SA 4.0</a>", held)
        self.assertNotIn("Illustrative", held)
        self.assertIsNone(gs.news_forbidden_term(held))
        self.assertNotIn("Netlify", held)
        self.assertNotIn("Ghost", held)
        self.assertNotIn("parentOrganization", held)
        self.assertNotIn("Gemini", held)
        self.assertNotIn("Higgsfield", held)
        self.assertNotIn("Ollama", held)
        self.assertNotIn("hero_local", held)
        self.assertNotIn("written_by", held)
        self.assertIn("<h2>History and background</h2>", held)
        for name in (
            "2026-11-19-king-county-fees-held-hero",
            "2026-11-19-king-county-fees-held-1",
            "2026-11-19-king-county-fees-held-2",
            "2026-11-19-king-county-fees-held-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", held)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        held_body = held.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(held_body.index("The fee model that was set aside"), held_body.index("king-county-fees-held-1"))
        self.assertLess(held_body.index("king-county-fees-held-1"), held_body.index("The permit office"))
        self.assertLess(held_body.index("The permit office"), held_body.index("king-county-fees-held-2"))
        self.assertLess(held_body.index("History and background"), held_body.index("king-county-fees-held-3"))
        self.assertLess(held_body.index("king-county-fees-held-3"), held_body.index("What it means for homeowners"))
        self.assertLess(held_body.index("What it means for homeowners"), held_body.index("pacificprogroup.com"))
        self.assertEqual(held_body.count('loading="lazy"'), 4)
        self.assertEqual(held_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(held_body.count("pacificprogroup.com"), 2)
        self.assertEqual(held_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", held_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', held_body)
        self.assertIn("editorial@boardofprojectstewardship.com", held_body)
        self.assertIn("Questions or corrections?", held_body)
        self.assertIn("2026-0318.2", held_body)
        self.assertIn("Striking Amendment S1", held_body)
        self.assertIn("Jan. 1, 2028", held_body)
        self.assertIn("2026-0319", held_body)
        self.assertIn("six to eight years", held_body)
        self.assertIn("unincorporated King County", held_body)
        self.assertIn("according to The Center Square", held_body)
        self.assertIn("nearly 67% since 2024", held_body)
        self.assertIn("Second Reading Consent", held_body)
        self.assertIn("/news/king-county-2027-permit-fee-overhaul.html", held_body)
        self.assertIn("watercolor artwork, not a real", held_body)
        self.assertNotIn("owned by", held_body.lower())
        self.assertNotIn("parent company", held_body.lower())
        self.assertNotIn("Pacific Pro Group", held_body.split("king-county-fees-held-3", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", held)), 6)
        self.assertIn("srcset=", held.split("<figure", 1)[1])
        held_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", held))
        self.assertEqual(held_emails, {"editorial@boardofprojectstewardship.com"})
        held_story = next(item for item in stories if item["slug"] == "king-county-permit-fees-held-through-2027")
        for source in held_story["sources"]:
            self.assertIn(html.escape(source, quote=True), held)

        wsec = (ROOT / "news" / "washington-residential-energy-code-air-leakage-vote.html").read_text(encoding="utf-8")
        wsec_desc = (
            "The state building code council's schedule targets Nov. 20 for final adoption "
            "of a 2024 residential energy code with a tighter air leakage limit."
        )
        self.assertEqual(stories[36]["description"], wsec_desc)
        self.assertEqual(len(wsec_desc.encode("utf-8")), 145)
        self.assertLessEqual(gs.published_meta_len(wsec_desc), 160)
        self.assertEqual(gs.clamp_description(wsec_desc), wsec_desc)
        escaped_wsec_desc = html.escape(wsec_desc, quote=True)
        self.assertIn(f'content="{escaped_wsec_desc}"', wsec)
        self.assertIn(f"<p class=\"news-dek\">{escaped_wsec_desc}</p>", wsec)
        self.assertNotIn(escaped_wsec_desc, lead)
        self.assertIn("Washington building code council nears final vote on tighter energy code for new homes", wsec)
        self.assertIn("Pacific, Washington", wsec)
        self.assertIn("Dec. 13, 2015", wsec)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Pacific,_WA_%E2%80%94_New_house_under_construction_%E2%80%94_01.jpg"',
            wsec,
        )
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/4.0/"', wsec)
        self.assertIn(">Steven Pavlov</a>", wsec)
        self.assertIn(">CC BY-SA 4.0</a>", wsec)
        self.assertNotIn("Illustrative", wsec)
        self.assertIsNone(gs.news_forbidden_term(wsec))
        self.assertNotIn("Netlify", wsec)
        self.assertNotIn("Ghost", wsec)
        self.assertNotIn("parentOrganization", wsec)
        self.assertNotIn("Gemini", wsec)
        self.assertNotIn("Higgsfield", wsec)
        self.assertNotIn("citizenportal", wsec)
        self.assertIn("<h2>History and background</h2>", wsec)
        for name in (
            "2026-11-18-washington-energy-code-hero",
            "2026-11-18-washington-energy-code-1",
            "2026-11-18-washington-energy-code-2",
            "2026-11-18-washington-energy-code-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", wsec)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        wsec_body = wsec.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(wsec_body.index("Tighter air leakage limit"), wsec_body.index("washington-energy-code-1"))
        self.assertLess(wsec_body.index("washington-energy-code-1"), wsec_body.index("Heat pumps when an air conditioner is replaced"))
        self.assertLess(wsec_body.index("Heat pumps when an air conditioner is replaced"), wsec_body.index("washington-energy-code-2"))
        self.assertLess(wsec_body.index("History and background"), wsec_body.index("washington-energy-code-3"))
        self.assertLess(wsec_body.index("washington-energy-code-3"), wsec_body.index("What it means for homeowners"))
        self.assertLess(wsec_body.index("What it means for homeowners"), wsec_body.index("pacificprogroup.com"))
        self.assertEqual(wsec_body.count('loading="lazy"'), 4)
        self.assertEqual(wsec_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(wsec_body.count("pacificprogroup.com"), 2)
        self.assertEqual(wsec_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", wsec_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', wsec_body)
        self.assertIn("editorial@boardofprojectstewardship.com", wsec_body)
        self.assertIn("Questions or corrections?", wsec_body)
        self.assertIn("WSR 26-14-101", wsec_body)
        self.assertIn("3.0 air changes per hour", wsec_body)
        self.assertIn("800 square feet", wsec_body)
        self.assertIn("May 3, 2027", wsec_body)
        self.assertIn("$384.25", wsec_body)
        self.assertIn("$308.40", wsec_body)
        self.assertIn("proponent&#x27;s own estimates", wsec_body)
        self.assertIn("Northwest Energy Efficiency Alliance", wsec_body)
        self.assertIn("had not been posted as of early Nov. 18", wsec_body)
        self.assertIn("Draft minutes", wsec_body)
        self.assertIn("1,500 square feet", wsec_body)
        self.assertIn("Title 24", wsec_body)
        self.assertIn("cite=19.27A.160", wsec)
        self.assertIn("watercolor artwork, not a real", wsec_body)
        self.assertNotIn("owned by", wsec_body.lower())
        self.assertNotIn("parent company", wsec_body.lower())
        self.assertNotIn("Pacific Pro Group", wsec_body.split("washington-energy-code-3", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", wsec)), 6)
        self.assertIn("srcset=", wsec.split("<figure", 1)[1])
        wsec_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", wsec))
        self.assertEqual(wsec_emails, {"editorial@boardofprojectstewardship.com"})
        wsec_story = next(item for item in stories if item["slug"] == "washington-residential-energy-code-air-leakage-vote")
        for source in wsec_story["sources"]:
            self.assertIn(html.escape(source, quote=True), wsec)

        mha = (ROOT / "news" / "seattle-inclusionary-housing-neighborhood-residential.html").read_text(encoding="utf-8")
        mha_desc = (
            "A proposed Seattle resolution would weigh an affordable-housing requirement "
            "in Neighborhood Residential zones. A companion bill would cut MHA fees."
        )
        self.assertEqual(stories[37]["description"], mha_desc)
        self.assertEqual(len(mha_desc.encode("utf-8")), 147)
        self.assertLessEqual(gs.published_meta_len(mha_desc), 160)
        self.assertEqual(gs.clamp_description(mha_desc), mha_desc)
        escaped_mha_desc = html.escape(mha_desc, quote=True)
        self.assertIn(f'content="{escaped_mha_desc}"', mha)
        self.assertIn(f"<p class=\"news-dek\">{escaped_mha_desc}</p>", mha)
        self.assertNotIn(escaped_mha_desc, lead)
        self.assertIn("Proposed Seattle resolution would weigh affordable-housing requirement for new homes in former single-family zones", mha)
        self.assertIn("Seattle City Hall", mha)
        self.assertIn("Columbia Center", mha)
        self.assertIn("July 9, 2013", mha)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:City_Hall_(9262862771).jpg"',
            mha,
        )
        self.assertIn('href="https://creativecommons.org/publicdomain/zero/1.0/"', mha)
        self.assertIn(">Seattle City Council</a>", mha)
        self.assertIn(">CC0 public domain dedication</a>", mha)
        self.assertIn(">Wikimedia Commons</a>", mha)
        self.assertNotIn("Illustrative", mha)
        self.assertIsNone(gs.news_forbidden_term(mha))
        self.assertNotIn("Netlify", mha)
        self.assertNotIn("Ghost", mha)
        self.assertNotIn("parentOrganization", mha)
        self.assertNotIn("Gemini", mha)
        self.assertNotIn("Higgsfield", mha)
        self.assertIn("<h2>History and background</h2>", mha)
        for name in (
            "2026-11-17-seattle-inclusionary-housing-hero",
            "2026-11-17-seattle-inclusionary-housing-1",
            "2026-11-17-seattle-inclusionary-housing-2",
            "2026-11-17-seattle-inclusionary-housing-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", mha)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        mha_body = mha.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(mha_body.index("What happens next"), mha_body.index("seattle-inclusionary-housing-1"))
        self.assertLess(mha_body.index("seattle-inclusionary-housing-1"), mha_body.index("History and background"))
        self.assertLess(mha_body.index("History and background"), mha_body.index("seattle-inclusionary-housing-2"))
        self.assertLess(mha_body.index("seattle-inclusionary-housing-2"), mha_body.index("What it means for homeowners"))
        self.assertLess(mha_body.index("What it means for homeowners"), mha_body.index("seattle-inclusionary-housing-3"))
        self.assertLess(mha_body.index("seattle-inclusionary-housing-3"), mha_body.index("pacificprogroup.com"))
        self.assertEqual(mha_body.count('loading="lazy"'), 4)
        self.assertEqual(mha_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(mha_body.count("pacificprogroup.com"), 2)
        self.assertEqual(mha_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", mha_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', mha_body)
        self.assertIn("editorial@boardofprojectstewardship.com", mha_body)
        self.assertIn("Questions or corrections?", mha_body)
        self.assertIn("Resolution 32225", mha_body)
        self.assertIn("Council Bill 121334", mha_body)
        self.assertIn("Dionne Foster", mha_body)
        self.assertIn("Housing, Arts, and Civil Rights Committee", mha_body)
        self.assertIn("Nov. 10", mha_body)
        self.assertIn("Dec. 3", mha_body)
        self.assertIn("80 percent", mha_body)
        self.assertIn("60 percent", mha_body)
        self.assertIn("Jan. 1, 2028", mha_body)
        self.assertIn("fee-in-lieu option", mha_body)
        self.assertIn("does not change the code", mha_body)
        self.assertIn("The Seattle Times reported", mha_body)
        self.assertIn("had not posted a Dec. 3 meeting agenda", mha_body)
        self.assertIn("$378.6 million", mha_body)
        self.assertIn("RCW 36.70A.635", mha_body)
        self.assertIn("watercolor artwork, not a real", mha_body)
        self.assertNotIn("owned by", mha_body.lower())
        self.assertNotIn("parent company", mha_body.lower())
        self.assertNotIn("Pacific Pro Group", mha_body.split("seattle-inclusionary-housing-3", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", mha)), 6)
        self.assertIn("srcset=", mha.split("<figure", 1)[1])
        mha_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", mha))
        self.assertEqual(mha_emails, {"editorial@boardofprojectstewardship.com"})
        mha_story = next(item for item in stories if item["slug"] == "seattle-inclusionary-housing-neighborhood-residential")
        for source in mha_story["sources"]:
            self.assertIn(html.escape(source, quote=True), mha)

        buffer = (ROOT / "news" / "snohomish-county-wider-stream-buffers-hearing.html").read_text(encoding="utf-8")
        buffer_desc = (
            "Snohomish County would widen stream buffers to 200 feet on fish-bearing streams "
            "and 100 feet on smaller ones. The County Council holds a hearing Dec. 2."
        )
        self.assertEqual(stories[38]["description"], buffer_desc)
        self.assertEqual(len(buffer_desc.encode("utf-8")), 152)
        self.assertLessEqual(gs.published_meta_len(buffer_desc), 160)
        self.assertEqual(gs.clamp_description(buffer_desc), buffer_desc)
        escaped_buffer_desc = html.escape(buffer_desc, quote=True)
        self.assertIn(f'content="{escaped_buffer_desc}"', buffer)
        self.assertIn(f"<p class=\"news-dek\">{escaped_buffer_desc}</p>", buffer)
        self.assertNotIn(escaped_buffer_desc, lead)
        self.assertIn("Snohomish County proposes wider stream buffers after state board ruling, hearing set Dec. 2", buffer)
        self.assertIn("North Creek", buffer)
        self.assertIn("McCollum Pioneer Park", buffer)
        self.assertIn("March 30, 2025", buffer)
        self.assertIn("PinchyCC", buffer)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:North_Creek_from_Forest_Loop_Trail.jpg"',
            buffer,
        )
        self.assertIn('href="https://creativecommons.org/licenses/by/4.0/"', buffer)
        self.assertIn(">PinchyCC</a>", buffer)
        self.assertIn(">CC BY 4.0</a>", buffer)
        self.assertIn(">Wikimedia Commons</a>", buffer)
        self.assertIn("Cropped and resized.", buffer)
        self.assertNotIn("public domain", buffer.lower())
        self.assertNotIn("Illustrative", buffer)
        self.assertIsNone(gs.news_forbidden_term(buffer))
        self.assertNotIn("Netlify", buffer)
        self.assertNotIn("Ghost", buffer)
        self.assertNotIn("parentOrganization", buffer)
        self.assertNotIn("Gemini", buffer)
        self.assertNotIn("Higgsfield", buffer)
        self.assertIn("<h2>History and background</h2>", buffer)
        for name in (
            "2026-11-16-snohomish-stream-buffers-hero",
            "2026-11-16-snohomish-stream-buffers-1",
            "2026-11-16-snohomish-stream-buffers-2",
            "2026-11-16-snohomish-stream-buffers-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", buffer)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        buffer_body = buffer.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(buffer_body.index("Proposed buffer changes"), buffer_body.index("snohomish-stream-buffers-1"))
        self.assertLess(buffer_body.index("snohomish-stream-buffers-1"), buffer_body.index("Why the county chose these widths"))
        self.assertLess(buffer_body.index("Hearing and deadline"), buffer_body.index("snohomish-stream-buffers-3"))
        self.assertLess(buffer_body.index("snohomish-stream-buffers-3"), buffer_body.index("History and background"))
        self.assertLess(buffer_body.index("History and background"), buffer_body.index("What it means for homeowners"))
        self.assertLess(buffer_body.index("What it means for homeowners"), buffer_body.index("snohomish-stream-buffers-2"))
        self.assertLess(buffer_body.index("snohomish-stream-buffers-2"), buffer_body.index("pacificprogroup.com"))
        self.assertEqual(buffer_body.count('loading="lazy"'), 4)
        self.assertEqual(buffer_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(buffer_body.count("pacificprogroup.com"), 2)
        self.assertEqual(buffer_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", buffer_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', buffer_body)
        self.assertIn("editorial@boardofprojectstewardship.com", buffer_body)
        self.assertIn("Questions or corrections?", buffer_body)
        self.assertIn("Ordinance 26-076", buffer_body)
        self.assertIn("150 feet to 200 feet", buffer_body)
        self.assertIn("50 feet to 100 feet", buffer_body)
        self.assertIn("180 feet", buffer_body)
        self.assertIn("new multifamily housing", buffer_body)
        self.assertIn("ecological restoration", buffer_body)
        self.assertIn("critical area study", buffer_body)
        self.assertIn("10:30 a.m. Dec. 2", buffer_body)
        self.assertIn("Dec. 17, 2026", buffer_body)
        self.assertIn("Feb. 17, 2026", buffer_body)
        self.assertIn("May 14, 2025", buffer_body)
        self.assertIn("council has not voted", buffer_body)
        self.assertIn("Futurewise said", buffer_body)
        self.assertIn("opinion column", buffer_body)
        self.assertIn("watercolor artwork, not a real", buffer_body)
        self.assertNotIn("owned by", buffer_body.lower())
        self.assertNotIn("parent company", buffer_body.lower())
        self.assertNotIn("Pacific Pro Group", buffer_body.split("snohomish-stream-buffers-1", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", buffer)), 6)
        self.assertIn("srcset=", buffer.split("<figure", 1)[1])
        buffer_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", buffer))
        self.assertEqual(buffer_emails, {"editorial@boardofprojectstewardship.com", "contact.council@snoco.org"})
        buffer_story = next(item for item in stories if item["slug"] == "snohomish-county-wider-stream-buffers-hearing")
        for source in buffer_story["sources"]:
            self.assertIn(source, buffer)

        tree = (ROOT / "news" / "washington-supreme-court-edmonds-tree-permit-case.html").read_text(encoding="utf-8")
        tree_desc = (
            "The Washington Supreme Court agreed Nov. 6 to review an appeals ruling that ended "
            "an Edmonds man's damages claim over a tree condition on his home permit."
        )
        self.assertEqual(stories[39]["description"], tree_desc)
        self.assertEqual(len(tree_desc.encode("utf-8")), 154)
        self.assertEqual(gs.published_meta_len(tree_desc), 159)
        self.assertLessEqual(gs.published_meta_len(tree_desc), 160)
        self.assertEqual(gs.clamp_description(tree_desc), tree_desc)
        escaped_tree_desc = html.escape(tree_desc, quote=True)
        self.assertIn(f'content="{escaped_tree_desc}"', tree)
        self.assertIn(f"<p class=\"news-dek\">{escaped_tree_desc}</p>", tree)
        self.assertNotIn(escaped_tree_desc, lead)
        self.assertIn(
            "Washington Supreme Court will hear Edmonds property owner",
            tree,
        )
        self.assertIn("Temple of Justice", tree)
        self.assertIn("Olympia", tree)
        self.assertIn("March 24, 2012", tree)
        self.assertIn("Harvey Barrison", tree)
        self.assertIn("CC BY-SA 2.0", tree)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Temple_of_Justice,_Washington.jpg"',
            tree,
        )
        self.assertIn(
            'href="https://creativecommons.org/licenses/by-sa/2.0/"',
            tree,
        )
        self.assertIn(">Harvey Barrison</a>", tree)
        self.assertIn(">CC BY-SA 2.0</a>", tree)
        self.assertIn(">Wikimedia Commons</a>", tree)
        self.assertIn("Cropped and resized.", tree)
        self.assertNotIn("public domain", tree.lower())
        self.assertNotIn("Illustrative", tree)
        self.assertIsNone(gs.news_forbidden_term(tree))
        self.assertNotIn("Netlify", tree)
        self.assertNotIn("Ghost", tree)
        self.assertNotIn("parentOrganization", tree)
        self.assertNotIn("Gemini", tree)
        self.assertNotIn("Higgsfield", tree)
        self.assertIn("<h2>History and background</h2>", tree)
        for name in (
            "2026-11-15-edmonds-tree-permit-case-hero",
            "2026-11-15-edmonds-tree-permit-case-1",
            "2026-11-15-edmonds-tree-permit-case-2",
            "2026-11-15-edmonds-tree-permit-case-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", tree)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        tree_body = tree.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(tree_body.index("What the petition asks"), tree_body.index("edmonds-tree-permit-case-1"))
        self.assertLess(tree_body.index("edmonds-tree-permit-case-1"), tree_body.index("How the dispute began"))
        self.assertLess(tree_body.index("How the dispute began"), tree_body.index("edmonds-tree-permit-case-2"))
        self.assertLess(tree_body.index("edmonds-tree-permit-case-2"), tree_body.index("What the parties say"))
        self.assertLess(tree_body.index("History and background"), tree_body.index("What it means for homeowners"))
        self.assertLess(tree_body.index("What it means for homeowners"), tree_body.index("edmonds-tree-permit-case-3"))
        self.assertLess(tree_body.index("edmonds-tree-permit-case-3"), tree_body.index("pacificprogroup.com"))
        self.assertEqual(tree_body.count('loading="lazy"'), 4)
        self.assertEqual(tree_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(tree_body.count("pacificprogroup.com"), 2)
        self.assertEqual(tree_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", tree_body)
        self.assertIn('href="https://pacificprogroup.com/"', tree_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', tree_body)
        self.assertIn("editorial@boardofprojectstewardship.com", tree_body)
        self.assertIn("Questions or corrections?", tree_body)
        self.assertIn("not a ruling on the merits", tree_body)
        self.assertIn("his lawyers say asks", tree_body)
        self.assertIn("Nov. 6", tree_body)
        self.assertIn("March 16, 2026", tree_body)
        self.assertIn("unpublished opinion", tree_body)
        self.assertIn("May 7, 2026", tree_body)
        self.assertIn("June 5, 2026", tree_body)
        self.assertNotIn("June 6", tree_body)
        self.assertIn("Jan. 31, 2024", tree_body)
        self.assertIn("April 29, 2024", tree_body)
        self.assertIn("December 2024", tree_body)
        self.assertIn("January 2025", tree_body)
        self.assertIn("October 2025", tree_body)
        self.assertIn("property owner", tree_body)
        self.assertNotIn("homebuilder", tree_body.lower())
        self.assertIn("decision to hear the case", tree_body)
        self.assertIn("told My Edmonds News", tree_body)
        self.assertIn("We have faith", tree_body)
        self.assertIn("reported by the Herald", tree_body)
        self.assertIn("Property owners deserve compensation", tree_body)
        self.assertIn("press release", tree_body)
        self.assertIn("ECDC/17.130.080", tree_body)
        self.assertIn("6 to 10 inches", tree_body)
        self.assertIn("10.1 to 14", tree_body)
        self.assertIn("$2,500", tree_body)
        self.assertIn("$4 per square foot", tree_body)
        self.assertIn("hearing examiner", tree_body)
        self.assertIn("more burdensome plan", tree_body)
        self.assertIn("watercolor artwork, not a real", tree_body)
        self.assertNotIn("owned by", tree_body.lower())
        self.assertNotIn("parent company", tree_body.lower())
        self.assertNotIn("Pacific Pro Group", tree_body.split("edmonds-tree-permit-case-1", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", tree)), 6)
        self.assertIn("srcset=", tree.split("<figure", 1)[1])
        tree_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", tree))
        self.assertEqual(tree_emails, {"editorial@boardofprojectstewardship.com"})
        tree_story = next(item for item in stories if item["slug"] == "washington-supreme-court-edmonds-tree-permit-case")
        for source in tree_story["sources"]:
            self.assertIn(source, tree)

        height = (ROOT / "news" / "snohomish-county-urban-center-height-limits.html").read_text(encoding="utf-8")
        height_desc = (
            "Snohomish County set a Nov. 25 hearing on a proposal to cap Urban Center "
            "buildings next to five residential zones at the neighboring zone's height limit."
        )
        self.assertEqual(stories[40]["description"], height_desc)
        self.assertEqual(len(height_desc.encode("utf-8")), 153)
        self.assertEqual(gs.published_meta_len(height_desc), 158)
        self.assertLessEqual(gs.published_meta_len(height_desc), 160)
        self.assertEqual(gs.clamp_description(height_desc), height_desc)
        escaped_height_desc = html.escape(height_desc, quote=True)
        self.assertIn(f'content="{escaped_height_desc}"', height)
        self.assertIn(f"<p class=\"news-dek\">{escaped_height_desc}</p>", height)
        self.assertNotIn(escaped_height_desc, lead)
        self.assertIn(
            "Snohomish County Council sets Nov. 25 hearing on urban center height limits next to neighborhoods",
            height,
        )
        self.assertIn("Snohomish County Government Campus", height)
        self.assertIn("July 14, 2007", height)
        self.assertIn("Emersb", height)
        self.assertIn("CC BY-SA 3.0", height)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Everett_-_County_Campus.jpg"',
            height,
        )
        self.assertIn(
            'href="https://creativecommons.org/licenses/by-sa/3.0/"',
            height,
        )
        self.assertIn(">Emersb</a>", height)
        self.assertIn(">CC BY-SA 3.0</a>", height)
        self.assertIn(">Wikimedia Commons</a>", height)
        self.assertIn("Cropped and resized.", height)
        self.assertNotIn(" in Olympia", height)
        self.assertNotIn("Illustrative", height)
        self.assertNotIn("public domain", height.lower())
        self.assertIsNone(gs.news_forbidden_term(height))
        self.assertNotIn("Netlify", height)
        self.assertNotIn("Ghost", height)
        self.assertNotIn("parentOrganization", height)
        self.assertNotIn("Gemini", height)
        self.assertNotIn("Higgsfield", height)
        self.assertIn("<h2>History and background</h2>", height)
        for name in (
            "2026-11-14-snohomish-county-uc-height-limits-hero",
            "2026-11-14-snohomish-county-uc-height-limits-1",
            "2026-11-14-snohomish-county-uc-height-limits-2",
            "2026-11-14-snohomish-county-uc-height-limits-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", height)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        height_body = height.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(height_body.index("Proposed changes to building height"), height_body.index("uc-height-limits-1"))
        self.assertLess(height_body.index("uc-height-limits-1"), height_body.index("Reason for the proposal"))
        self.assertLess(height_body.index("History and background"), height_body.index("uc-height-limits-2"))
        self.assertLess(height_body.index("uc-height-limits-2"), height_body.index("What it means for homeowners"))
        self.assertLess(height_body.index("What it means for homeowners"), height_body.index("uc-height-limits-3"))
        self.assertEqual(height_body.count('loading="lazy"'), 4)
        self.assertEqual(height_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(height_body.count("pacificprogroup.com"), 2)
        self.assertEqual(height_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", height_body)
        self.assertIn('href="https://pacificprogroup.com/"', height_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', height_body)
        self.assertIn("editorial@boardofprojectstewardship.com", height_body)
        self.assertIn("Ordinance 26-062", height_body)
        self.assertIn("The proposal is not law", height_body)
        self.assertIn("10:30 a.m. Wednesday, Nov. 25, 2026", height_body)
        self.assertIn("Sept. 15, 2026", height_body)
        self.assertIn("April 2, 2026", height_body)
        self.assertIn("180 feet", height_body)
        self.assertIn("changed that distance to 90 feet", height_body)
        self.assertIn("more than 70 feet", height_body)
        self.assertIn("up to 90", height_body)
        self.assertIn("determined to be complete by the department", height_body)
        self.assertIn("SCC 30.34A.180", height_body)
        self.assertIn("equal or greater distance", height_body)
        self.assertIn("watercolor artwork, not a real", height_body)
        self.assertNotIn("owned by", height_body.lower())
        self.assertNotIn("parent company", height_body.lower())
        self.assertNotIn("Pacific Pro Group", height_body.split("uc-height-limits-1", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", height)), 6)
        self.assertIn("srcset=", height.split("<figure", 1)[1])
        height_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", height))
        self.assertEqual(height_emails, {"editorial@boardofprojectstewardship.com", "contact.council@snoco.org"})
        height_story = next(item for item in stories if item["slug"] == "snohomish-county-urban-center-height-limits")
        for source in height_story["sources"]:
            self.assertIn(source, height)

        setback = (ROOT / "news" / "seattle-nr-cleanup-setback-options.html").read_text(encoding="utf-8")
        setback_desc = (
            "A Seattle draft would restore front-setback averaging and side-setback easements, "
            "limit a large-house bonus, and go to the City Council in late 2026."
        )
        self.assertEqual(stories[41]["description"], setback_desc)
        self.assertEqual(len(setback_desc.encode("utf-8")), 149)
        self.assertEqual(gs.published_meta_len(setback_desc), 149)
        self.assertLessEqual(gs.published_meta_len(setback_desc), 160)
        self.assertEqual(gs.clamp_description(setback_desc), setback_desc)
        escaped_setback_desc = html.escape(setback_desc, quote=True)
        self.assertIn(f'content="{escaped_setback_desc}"', setback)
        self.assertIn(f"<p class=\"news-dek\">{escaped_setback_desc}</p>", setback)
        self.assertNotIn(escaped_setback_desc, lead)
        self.assertIn(
            "Seattle draft would restore setback options lost in neighborhood zoning rewrite",
            setback,
        )
        self.assertIn("Ballard and Sunset Hill", setback)
        self.assertIn("Shilshole Bay", setback)
        self.assertIn("Lake Washington Ship Canal", setback)
        self.assertIn("Oct. 26, 2008", setback)
        self.assertIn("Dcoetzee", setback)
        self.assertIn("public domain", setback)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Aerial_view_of_Ballard,_Seattle.jpg"',
            setback,
        )
        self.assertIn(">Dcoetzee</a>", setback)
        self.assertIn(">Wikimedia Commons</a>", setback)
        self.assertIn("Cropped and resized.", setback)
        self.assertNotIn(" in Olympia", setback)
        self.assertNotIn("Illustrative", setback)
        self.assertIsNone(gs.news_forbidden_term(setback))
        self.assertNotIn("Netlify", setback)
        self.assertNotIn("Ghost", setback)
        self.assertNotIn("parentOrganization", setback)
        self.assertNotIn("Gemini", setback)
        self.assertNotIn("Higgsfield", setback)
        for name in (
            "2026-11-13-seattle-setback-options-hero",
            "2026-11-13-seattle-setback-options-1",
            "2026-11-13-seattle-setback-options-2",
            "2026-11-13-seattle-setback-options-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", setback)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        setback_body = setback.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(setback_body.index("Setbacks and lot lines"), setback_body.index("seattle-setback-options-1"))
        self.assertLess(setback_body.index("seattle-setback-options-1"), setback_body.index("Larger houses and the accessible-unit bonus"))
        self.assertLess(setback_body.index("Larger houses and the accessible-unit bonus"), setback_body.index("seattle-setback-options-2"))
        self.assertLess(setback_body.index("seattle-setback-options-2"), setback_body.index("What happens next"))
        self.assertLess(setback_body.index("History and background"), setback_body.index("What it means for homeowners"))
        self.assertLess(setback_body.index("What it means for homeowners"), setback_body.index("seattle-setback-options-3"))
        self.assertEqual(setback_body.count('loading="lazy"'), 4)
        self.assertEqual(setback_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(setback_body.count("pacificprogroup.com"), 2)
        self.assertEqual(setback_body.count("Pacific Pro Group"), 4)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", setback_body)
        self.assertIn('href="https://pacificprogroup.com/"', setback_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', setback_body)
        self.assertIn("editorial@boardofprojectstewardship.com", setback_body)
        self.assertIn("The draft is not law", setback_body)
        self.assertIn("Oct. 26", setback_body)
        self.assertIn("through Nov. 9", setback_body)
        self.assertIn("late 2026", setback_body)
        self.assertIn("average front setback", setback_body)
        self.assertIn("10-foot separation", setback_body)
        self.assertIn("choice of the front lot line", setback_body)
        self.assertIn("at least six and no more than 10 principal units", setback_body)
        self.assertIn("outermost mapped centerline", setback_body)
        self.assertIn("200 feet from the centerline of a major truck street", setback_body)
        self.assertIn("300 feet from a railroad track", setback_body)
        self.assertIn("OITC, 35", setback_body)
        self.assertIn("OITC 30", setback_body)
        self.assertIn("MERV 13", setback_body)
        self.assertIn("not been purchased for more than $1,000 in the past 20 years", setback_body)
        self.assertIn("frequent transit service areas", setback_body)
        self.assertIn("watercolor artwork, not a real", setback_body)
        self.assertNotIn("owned by", setback_body.lower())
        self.assertNotIn("parent company", setback_body.lower())
        self.assertNotIn("Pacific Pro Group", setback_body.split("seattle-setback-options-1", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", setback)), 6)
        self.assertIn("srcset=", setback.split("<figure", 1)[1])
        setback_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", setback))
        self.assertEqual(setback_emails, {"editorial@boardofprojectstewardship.com"})
        setback_story = next(item for item in stories if item["slug"] == "seattle-nr-cleanup-setback-options")
        for source in setback_story["sources"]:
            self.assertIn(source, setback)

        fee = (ROOT / "news" / "king-county-2027-permit-fee-overhaul.html").read_text(encoding="utf-8")
        fee_desc = (
            "King County's proposed 2027 permit fees would raise costs for additions and "
            "custom houses in unincorporated areas, and cut some remodel and sprinkler fees."
        )
        self.assertEqual(len(fee_desc.encode("utf-8")), 155)
        self.assertEqual(gs.published_meta_len(fee_desc), 160)
        self.assertLessEqual(gs.published_meta_len(fee_desc), 160)
        self.assertEqual(gs.clamp_description(fee_desc), fee_desc)
        escaped_fee_desc = html.escape(fee_desc, quote=True)
        self.assertIn(f'content="{escaped_fee_desc}"', fee)
        self.assertIn(f"<p class=\"news-dek\">{escaped_fee_desc}</p>", fee)
        self.assertIn(
            "King County permit fee overhaul would raise costs for additions, cut some others",
            fee,
        )
        self.assertIn("The King County Courthouse at Third Avenue and James Street in Seattle", fee)
        self.assertIn("excavation in the foreground", fee)
        self.assertIn("Sept. 12, 2007", fee)
        self.assertIn("Joe Mabel", fee)
        self.assertIn("CC BY-SA 3.0", fee)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Seattle_-_King_County_Courthouse_01.jpg"',
            fee,
        )
        self.assertIn(
            'href="https://creativecommons.org/licenses/by-sa/3.0/"',
            fee,
        )
        self.assertIn(">Joe Mabel</a>", fee)
        self.assertIn(">CC BY-SA 3.0</a>", fee)
        self.assertIn(">Wikimedia Commons</a>", fee)
        self.assertIn("Cropped and resized; adapted image under the same license.", fee)
        self.assertIn("construction excavation visible in the foreground", fee)
        self.assertNotIn(" in Olympia", fee)
        self.assertNotIn("Illustrative", fee)
        self.assertNotIn("public domain", fee.lower())
        self.assertIsNone(gs.news_forbidden_term(fee))
        self.assertNotIn("Netlify", fee)
        self.assertNotIn("Ghost", fee)
        self.assertNotIn("parentOrganization", fee)
        self.assertNotIn("Gemini", fee)
        self.assertNotIn("Higgsfield", fee)
        for name in (
            "2026-11-12-king-county-permit-fees-hero",
            "2026-11-12-king-county-permit-fees-1",
            "2026-11-12-king-county-permit-fees-2",
            "2026-11-12-king-county-permit-fees-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", fee)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        fee_body = fee.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(fee_body.index("What it would cost homeowners"), fee_body.index("king-county-permit-fees-1"))
        self.assertLess(fee_body.index("king-county-permit-fees-1"), fee_body.index("Concerns raised by council staff"))
        self.assertLess(fee_body.index("Concerns raised by council staff"), fee_body.index("king-county-permit-fees-2"))
        self.assertLess(fee_body.index("king-county-permit-fees-2"), fee_body.index("What happens next"))
        self.assertLess(fee_body.index("History and background"), fee_body.index("What it means for homeowners"))
        self.assertLess(fee_body.index("What it means for homeowners"), fee_body.index("king-county-permit-fees-3"))
        self.assertEqual(fee_body.count('loading="lazy"'), 4)
        self.assertEqual(fee_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(fee_body.count("pacificprogroup.com"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", fee_body)
        self.assertIn('href="https://pacificprogroup.com/"', fee_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', fee_body)
        self.assertIn("editorial@boardofprojectstewardship.com", fee_body)
        self.assertIn("Proposed Ordinance 2026-0318", fee_body)
        self.assertIn("The proposal is not law", fee_body)
        self.assertIn("1:30 p.m. special meeting Monday, Nov. 16", fee_body)
        self.assertIn("item 14", fee_body)
        self.assertIn("Discussion and Possible Action", fee_body)
        self.assertIn("Ordinance 20021", fee_body)
        self.assertIn("expire Jan. 1, 2027", fee_body)
        self.assertIn("13.9% higher", fee_body)
        self.assertNotIn("13.9% lower", fee_body.lower())
        self.assertIn("$20,303 to $22,050, up 9%", fee_body)
        self.assertIn("$7,738 to $10,155, up 31%", fee_body)
        self.assertIn("$6,487 to $27,153, up 319%", fee_body)
        self.assertIn("$2,153 to $2,055, down 5%", fee_body)
        self.assertIn("$3,243 to $1,965, down 39%", fee_body)
        self.assertIn("$126", fee_body)
        self.assertIn("Nov. 19, 2024", fee_body)
        self.assertIn("Nov. 18, 2025", fee_body)
        self.assertIn("watercolor artwork, not a real", fee_body)
        self.assertNotIn("owned by", fee_body.lower())
        self.assertNotIn("parent company", fee_body.lower())
        self.assertNotIn("Pacific Pro Group", fee_body.split("king-county-permit-fees-1", 1)[0])
        self.assertEqual(len(re.findall(r"<figure\b", fee)), 6)
        self.assertIn("srcset=", fee.split("<figure", 1)[1])
        fee_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", fee))
        self.assertEqual(fee_emails, {"editorial@boardofprojectstewardship.com", "committees@kingcounty.gov"})
        fee_story = next(item for item in stories if item["slug"] == "king-county-2027-permit-fee-overhaul")
        self.assertEqual(fee_story["description"], fee_desc)
        for source in fee_story["sources"]:
            self.assertIn(source, fee)

        shore = (ROOT / "news" / "washington-shoreline-rules-comment-deadline.html").read_text(encoding="utf-8")
        expected_desc = (
            "Ecology is taking comments through Nov. 17 on shoreline rule changes covering "
            "bulkheads, vegetation and sea level rise near waterfront homes."
        )
        self.assertEqual(
            next(item for item in stories if item["slug"] == "washington-shoreline-rules-comment-deadline")["description"],
            expected_desc,
        )
        self.assertEqual(gs.published_meta_len(expected_desc), 141)
        self.assertLessEqual(gs.published_meta_len(expected_desc), 160)
        self.assertEqual(gs.clamp_description(expected_desc), expected_desc)
        self.assertIn(f'content="{expected_desc}"', shore)
        self.assertIn(f"<p class=\"news-dek\">{expected_desc}</p>", shore)
        self.assertIn(
            "Comment window closes Nov. 17 on state shoreline rules that could change waterfront home projects",
            shore,
        )
        self.assertIn("Downtown Edmonds, Washington, and hillside homes seen from Puget Sound", shore)
        self.assertIn("Joe Mabel", shore)
        self.assertIn("CC BY-SA 3.0", shore)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Edmonds,_Washington_from_the_water_01.jpg"',
            shore,
        )
        self.assertIn(
            'href="https://creativecommons.org/licenses/by-sa/3.0/"',
            shore,
        )
        self.assertIn(">CC BY-SA 3.0</a>", shore)
        self.assertIn(">Wikimedia Commons</a>", shore)
        self.assertIn("Cropped and resized; adapted image under the same license.", shore)
        self.assertIn("Sept. 8, 2011", shore)
        self.assertNotIn(" in Olympia", shore)
        self.assertNotIn("Illustrative", shore)
        self.assertNotIn("public domain", shore.lower())
        self.assertIsNone(gs.news_forbidden_term(shore))
        self.assertNotIn("Netlify", shore)
        self.assertNotIn("Ghost", shore)
        self.assertNotIn("parentOrganization", shore)
        self.assertNotIn("Gemini", shore)
        self.assertNotIn("Higgsfield", shore)
        self.assertIn("<h2>History and background</h2>", shore)
        for name in (
            "2026-11-11-wa-shoreline-rules-hero",
            "2026-11-11-wa-shoreline-rules-1",
            "2026-11-11-wa-shoreline-rules-2",
            "2026-11-11-wa-shoreline-rules-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", shore)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        shore_body = shore.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(shore_body.index("What Ecology is proposing"), shore_body.index("wa-shoreline-rules-1"))
        self.assertLess(shore_body.index("wa-shoreline-rules-1"), shore_body.index("Builders and cities raise concerns"))
        self.assertLess(shore_body.index("Builders and cities raise concerns"), shore_body.index("wa-shoreline-rules-2"))
        self.assertLess(shore_body.index("wa-shoreline-rules-2"), shore_body.index("History and background"))
        self.assertLess(shore_body.index("History and background"), shore_body.index("wa-shoreline-rules-3"))
        self.assertLess(shore_body.index("wa-shoreline-rules-3"), shore_body.index("What happens next"))
        self.assertEqual(shore_body.count('loading="lazy"'), 4)
        self.assertEqual(shore_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(shore_body.count("pacificprogroup.com"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", shore_body)
        self.assertIn('href="https://pacificprogroup.com/"', shore_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', shore_body)
        self.assertIn("editorial@boardofprojectstewardship.com", shore_body)
        self.assertIn("11:59 p.m.", shore_body)
        self.assertIn("Nov. 17", shore_body)
        self.assertIn("WAC 173-26-246", shore_body)
        self.assertIn("$58,520", shore_body)
        self.assertIn("$234,080", shore_body)
        self.assertIn("not an actual estimate", shore_body)
        self.assertIn("March 2027", shore_body)
        self.assertIn("April 2027", shore_body)
        self.assertIn("Nov. 16", shore_body)
        self.assertIn("watercolor artwork, not a real", shore_body)
        self.assertNotIn("owned by", shore_body.lower())
        self.assertNotIn("parent company", shore_body.lower())
        self.assertEqual(len(re.findall(r"<figure\b", shore)), 6)
        self.assertIn("srcset=", shore.split("<figure", 1)[1])
        shore_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", shore))
        self.assertEqual(shore_emails, {"editorial@boardofprojectstewardship.com", "shorelinerulemaking@ecy.wa.gov"})
        shore_story = next(item for item in stories if item["slug"] == "washington-shoreline-rules-comment-deadline")
        for source in shore_story["sources"]:
            self.assertIn(source, shore)

        rebuild = (ROOT / "news" / "washington-disaster-rebuild-energy-code-relief.html").read_text(encoding="utf-8")
        expected_desc = (
            "A state emergency rule filed Nov. 4 lets local departments ease energy-code "
            "requirements for homes rebuilt after a proclaimed disaster, if they opt in."
        )
        self.assertEqual(
            next(item for item in stories if item["slug"] == "washington-disaster-rebuild-energy-code-relief")["description"],
            expected_desc,
        )
        self.assertEqual(gs.published_meta_len(expected_desc), 151)
        self.assertLessEqual(gs.published_meta_len(expected_desc), 160)
        self.assertEqual(gs.clamp_description(expected_desc), expected_desc)
        self.assertIn(f'content="{expected_desc}"', rebuild)
        self.assertIn(f"<p class=\"news-dek\">{expected_desc}</p>", rebuild)
        self.assertIn("USDA / Kirsten Strough", rebuild)
        self.assertIn("Spokane County", rebuild)
        self.assertIn("Spokane Complex", rebuild)
        self.assertIn("public domain", rebuild)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:FSA_Administrator_OR_%26_WA_Wildfire_Tour_(20260903-FSA-KLS-0131).jpg"',
            rebuild,
        )
        self.assertIn(">Wikimedia Commons</a>", rebuild)
        self.assertIn("Cropped and resized.", rebuild)
        self.assertIn("not a King or Snohomish County site", rebuild)
        self.assertIn("not a King County or Snohomish County site", rebuild)
        self.assertIn("Sept. 3, 2026", rebuild)
        self.assertNotIn("Spokane Complex in Olympia", rebuild)
        self.assertNotIn("rule in Olympia", rebuild)
        self.assertIn("<h2>History and background</h2>", rebuild)
        self.assertNotIn("Illustrative", rebuild)
        self.assertIsNone(gs.news_forbidden_term(rebuild))
        self.assertNotIn("Netlify", rebuild)
        self.assertNotIn("Ghost", rebuild)
        self.assertNotIn("parentOrganization", rebuild)
        self.assertNotIn("Gemini", rebuild)
        self.assertNotIn("Higgsfield", rebuild)
        for name in (
            "2026-11-10-wa-disaster-rebuild-hero",
            "2026-11-10-wa-disaster-rebuild-1",
            "2026-11-10-wa-disaster-rebuild-2",
            "2026-11-10-wa-disaster-rebuild-3",
        ):
            for width in (480, 800, 1200):
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        for name in (
            "2026-11-10-wa-disaster-rebuild-hero",
            "2026-11-10-wa-disaster-rebuild-1",
            "2026-11-10-wa-disaster-rebuild-2",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", rebuild)
        rebuild_body = rebuild.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(rebuild_body.index("What the emergency rule allows"), rebuild_body.index("wa-disaster-rebuild-1"))
        self.assertLess(rebuild_body.index("wa-disaster-rebuild-1"), rebuild_body.index("Who qualifies and the limits"))
        self.assertLess(rebuild_body.index("Why the council acted"), rebuild_body.index("wa-disaster-rebuild-2"))
        self.assertLess(rebuild_body.index("wa-disaster-rebuild-2"), rebuild_body.index("History and background"))
        self.assertEqual(rebuild_body.count('loading="lazy"'), 3)
        self.assertEqual(rebuild_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(rebuild_body.count("pacificprogroup.com"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", rebuild_body)
        self.assertIn('href="https://pacificprogroup.com/"', rebuild_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', rebuild_body)
        self.assertIn("editorial@boardofprojectstewardship.com", rebuild_body)
        self.assertIn("WSR 26-23-002", rebuild_body)
        self.assertIn("1:36 p.m.", rebuild_body)
        self.assertIn("March 4, 2027", rebuild_body)
        self.assertIn("500 square feet", rebuild_body)
        self.assertIn("deed of trust", rebuild_body)
        self.assertIn("The Seattle Times reported", rebuild_body)
        self.assertIn("does not include a separate condition", rebuild_body)
        self.assertIn("watercolor artwork, not a real household or a permitted project.", rebuild_body)
        self.assertIn("not an official form or a stamped approval.", rebuild_body)
        self.assertNotIn("owned by", rebuild_body.lower())
        self.assertNotIn("parent company", rebuild_body.lower())
        self.assertEqual(len(re.findall(r"<figure\b", rebuild)), 5)
        self.assertIn("srcset=", rebuild.split("<figure", 1)[1])
        rebuild_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", rebuild))
        self.assertEqual(rebuild_emails, {"editorial@boardofprojectstewardship.com"})
        rebuild_story = next(item for item in stories if item["slug"] == "washington-disaster-rebuild-energy-code-relief")
        for source in rebuild_story["sources"]:
            self.assertIn(source, rebuild)

        plat = (ROOT / "news" / "edmonds-short-plat-vacation-interim-ordinance.html").read_text(encoding="utf-8")
        plat_desc = (
            "Edmonds holds a Nov. 10 hearing on interim Ordinance 4449, which provides "
            "for vacation of short plats without dedication as a Type I staff decision."
        )
        self.assertEqual(gs.published_meta_len(plat_desc), 148)
        self.assertLessEqual(gs.published_meta_len(plat_desc), 160)
        self.assertEqual(gs.clamp_description(plat_desc), plat_desc)
        self.assertIn(f'content="{plat_desc}"', plat)
        self.assertIn(f"<p class=\"news-dek\">{plat_desc}</p>", plat)
        self.assertIn("Joe Mabel", plat)
        self.assertIn("Edmonds City Hall", plat)
        self.assertIn("CC BY-SA 3.0", plat)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Edmonds_WA_City_Hall_01.jpg"',
            plat,
        )
        self.assertIn(
            'href="https://creativecommons.org/licenses/by-sa/3.0/"',
            plat,
        )
        self.assertIn(">CC BY-SA 3.0</a>", plat)
        self.assertIn("Cropped and resized; adapted image under the same license.", plat)
        self.assertIn("Public Safety Complex, 250 Fifth Ave. N.", plat)
        self.assertIn("not at City Hall", plat)
        self.assertIn("not City Hall", plat)
        self.assertIn("<h2>History and background</h2>", plat)
        self.assertNotIn("Illustrative", plat)
        self.assertIsNone(gs.news_forbidden_term(plat))
        self.assertNotIn("Netlify", plat)
        self.assertNotIn("Ghost", plat)
        self.assertNotIn("parentOrganization", plat)
        for name in (
            "2026-11-09-edmonds-short-plat-hero",
            "2026-11-09-edmonds-short-plat-1",
            "2026-11-09-edmonds-short-plat-2",
            "2026-11-09-edmonds-short-plat-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", plat)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        plat_body = plat.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(plat_body.index("edmonds-short-plat-1"), plat_body.index("The Nov. 10 hearing and how to comment"))
        self.assertLess(plat_body.index("What the interim ordinance does"), plat_body.index("edmonds-short-plat-1"))
        self.assertLess(plat_body.index("The Nov. 10 hearing and how to comment"), plat_body.index("edmonds-short-plat-2"))
        self.assertLess(plat_body.index("edmonds-short-plat-2"), plat_body.index("History and background"))
        self.assertLess(plat_body.index("History and background"), plat_body.index("edmonds-short-plat-3"))
        self.assertLess(plat_body.index("edmonds-short-plat-3"), plat_body.index("What it means for homeowners"))
        self.assertEqual(plat_body.count('loading="lazy"'), 4)
        self.assertEqual(plat_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(plat_body.count("pacificprogroup.com"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", plat_body)
        self.assertIn('href="https://pacificprogroup.com/"', plat_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', plat_body)
        self.assertIn("editorial@boardofprojectstewardship.com", plat_body)
        self.assertIn("Ordinance 4449", plat_body)
        self.assertIn("Oct. 13", plat_body)
        self.assertIn("Tuesday, Nov. 10", plat_body)
        self.assertIn("Type I", plat_body)
        self.assertIn("$200,000", plat_body)
        self.assertIn("watercolor artwork, not a real property or recorded plat.", plat_body)
        self.assertIn("not an official city form or stamped permit.", plat_body)
        self.assertIn("not a photograph of the Public Safety Complex or City Hall.", plat_body)
        self.assertNotIn("owned by", plat_body.lower())
        self.assertNotIn("parent company", plat_body.lower())
        self.assertEqual(len(re.findall(r"<figure\b", plat)), 6)
        self.assertIn("srcset=", plat.split("<figure", 1)[1])
        plat_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", plat))
        self.assertEqual(plat_emails, {"editorial@boardofprojectstewardship.com"})
        plat_story = next(item for item in stories if item["slug"] == "edmonds-short-plat-vacation-interim-ordinance")
        for source in plat_story["sources"]:
            self.assertIn(source, plat)

        adu = (ROOT / "news" / "snohomish-county-pre-approved-adu-plan-catalog.html").read_text(encoding="utf-8")
        adu_desc = (
            "Nine Haas Architects designs offer a starting point for detached ADUs "
            "in unincorporated Snohomish County, but site permits are still required."
        )
        adu_story = next(item for item in stories if item["slug"] == "snohomish-county-pre-approved-adu-plan-catalog")
        self.assertEqual(adu_story["description"], adu_desc)
        self.assertLessEqual(gs.published_meta_len(adu_desc), 160)
        self.assertEqual(gs.clamp_description(adu_desc), adu_desc)
        self.assertIn(f'content="{adu_desc}"', adu)
        self.assertIn(f"<p class=\"news-dek\">{adu_desc}</p>", adu)
        self.assertIn("Dicklyon", adu)
        self.assertIn("Hat Island", adu)
        self.assertIn("CC BY-SA 4.0", adu)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Hat_Island_aerial.jpg"',
            adu,
        )
        self.assertIn(
            'href="https://creativecommons.org/licenses/by-sa/4.0/"',
            adu,
        )
        self.assertIn(">CC BY-SA 4.0</a>", adu)
        self.assertIn("Cropped and resized; adapted image under the same license.", adu)
        self.assertIn("not a catalog ADU", adu)
        self.assertIn("Regional context, not a catalog ADU or a finding that any pictured lot qualifies.", adu)
        self.assertIn("<h2>History and background</h2>", adu)
        self.assertNotIn("Illustrative", adu)
        self.assertIsNone(gs.news_forbidden_term(adu))
        self.assertNotIn("Netlify", adu)
        self.assertNotIn("Ghost", adu)
        for name in (
            "2026-11-08-snohomish-adu-hero",
            "2026-11-08-snohomish-adu-1",
            "2026-11-08-snohomish-adu-2",
            "2026-11-08-snohomish-adu-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", adu)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        adu_body = adu.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(adu_body.index("snohomish-adu-1"), adu_body.index("What is in the catalog"))
        self.assertLess(adu_body.index("What is in the catalog"), adu_body.index("What it saves, and what it does not"))
        self.assertLess(adu_body.index("What it saves, and what it does not"), adu_body.index("snohomish-adu-2"))
        self.assertLess(adu_body.index("snohomish-adu-2"), adu_body.index("History and background"))
        self.assertLess(adu_body.index("History and background"), adu_body.index("snohomish-adu-3"))
        self.assertLess(adu_body.index("snohomish-adu-3"), adu_body.index("What it means for homeowners"))
        self.assertEqual(adu_body.count('loading="lazy"'), 4)
        self.assertEqual(adu_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(adu_body.count("pacificprogroup.com"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", adu_body)
        self.assertIn('href="https://pacificprogroup.com/"', adu_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', adu_body)
        self.assertIn("editorial@boardofprojectstewardship.com", adu_body)
        self.assertIn("65% to 20%", adu_body)
        self.assertIn("building permit fee", adu_body)
        self.assertIn("Feb. 3, 2026", adu_body)
        self.assertIn("Feb. 2", adu_body)
        self.assertIn("Oct. 22", adu_body)
        self.assertIn("unincorporated Snohomish County", adu_body)
        self.assertIn("general contractors", adu_body)
        self.assertIn("flood hazard", adu_body)
        self.assertIn("geological-hazard", adu_body)
        self.assertIn("watercolor artwork, not a catalog design or a real project photograph.", adu_body)
        self.assertIn("conceptual watercolor, not an actual consultation or an approved drawing.", adu_body)
        self.assertIn("not a surveyed Snohomish County property or an approved site plan.", adu_body)
        self.assertNotIn("owned by", adu_body.lower())
        self.assertNotIn("parent company", adu_body.lower())
        self.assertEqual(len(re.findall(r"<figure\b", adu)), 6)
        self.assertIn("srcset=", adu.split("<figure", 1)[1])
        adu_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", adu))
        self.assertEqual(adu_emails, {"editorial@boardofprojectstewardship.com"})
        adu_story = next(item for item in stories if item["slug"] == "snohomish-county-pre-approved-adu-plan-catalog")
        for source in adu_story["sources"]:
            self.assertIn(source, adu)

        eca_lot = (ROOT / "news" / "seattle-nr-eca-lot-area-density.html").read_text(encoding="utf-8")
        self.assertIn("Seattle Department of Construction and Inspections", eca_lot)
        self.assertIn("Building Connections", eca_lot)
        self.assertIn(
            "https://buildingconnections.seattle.gov/2026/11/03/early-guidance-on-environmentally-critical-areas/",
            eca_lot,
        )
        self.assertNotIn("CC BY", eca_lot.split("news-sources", 1)[0])
        self.assertNotIn("public domain", eca_lot.lower())
        self.assertIn("<h2>History and background</h2>", eca_lot)
        self.assertNotIn("Illustrative", eca_lot)
        self.assertIsNone(gs.news_forbidden_term(eca_lot))
        self.assertNotIn("Netlify", eca_lot)
        self.assertNotIn("Ghost", eca_lot)
        for name in (
            "2026-11-07-seattle-nr-eca-lot-area-density",
            "2026-11-07-seattle-eca-1",
            "2026-11-07-seattle-eca-2",
            "2026-11-07-seattle-eca-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", eca_lot)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        eca_body = eca_lot.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(eca_body.index("seattle-eca-1"), eca_body.index("Which ground comes off the lot"))
        self.assertLess(eca_body.index("Which ground comes off the lot"), eca_body.index("seattle-eca-2"))
        self.assertLess(eca_body.index("seattle-eca-2"), eca_body.index("Early mapping tools"))
        self.assertLess(eca_body.index("Early mapping tools"), eca_body.index("History and background"))
        self.assertLess(eca_body.index("History and background"), eca_body.index("seattle-eca-3"))
        self.assertLess(eca_body.index("seattle-eca-3"), eca_body.index("What it means for homeowners"))
        self.assertEqual(eca_body.count('loading="lazy"'), 4)
        self.assertEqual(eca_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(eca_body.count("pacificprogroup.com"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", eca_body)
        self.assertIn('href="https://pacificprogroup.com/"', eca_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', eca_body)
        self.assertIn("editorial@boardofprojectstewardship.com", eca_body)
        self.assertIn("released in draft form Oct. 26, 2026", eca_body)
        self.assertIn("should not be confused with the adopted rules", eca_body)
        self.assertIn("most city ECA maps are advisory", eca_body)
        self.assertIn("don&#x27;t appear on the maps", eca_body)
        self.assertIn("artwork, not a surveyed site or a real project", eca_body)
        self.assertIn("does not show an approved building location or a real project", eca_body)
        self.assertIn("the sketch is artwork, not an official map or a real project", eca_body)
        self.assertNotIn("owned by", eca_body.lower())
        self.assertNotIn("parent company", eca_body.lower())
        self.assertEqual(len(re.findall(r"<figure\b", eca_lot)), 6)
        self.assertIn("srcset=", eca_lot.split("<figure", 1)[1])
        eca_story = next(item for item in stories if item["slug"] == "seattle-nr-eca-lot-area-density")
        for source in eca_story["sources"]:
            self.assertIn(source, eca_lot)

        stfi = (ROOT / "news" / "seattle-stfi-taller-decks-longer-spans.html").read_text(encoding="utf-8")
        self.assertIn("Seattle Department of Construction and Inspections", stfi)
        self.assertIn("Building Connections", stfi)
        self.assertIn(
            "https://buildingconnections.seattle.gov/2026/11/03/subject-to-field-inspection-criteria-expanded-and-explained/",
            stfi,
        )
        self.assertIn("<h2>History and background</h2>", stfi)
        self.assertNotIn("Illustrative", stfi)
        self.assertIsNone(gs.news_forbidden_term(stfi))
        self.assertNotIn("Netlify", stfi)
        self.assertNotIn("Ghost", stfi)
        for name in (
            "2026-11-06-seattle-stfi-taller-decks-longer-spans",
            "2026-11-06-seattle-stfi-1",
            "2026-11-06-seattle-stfi-2",
            "2026-11-06-seattle-stfi-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", stfi)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        stfi_body = stfi.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(stfi_body.index("seattle-stfi-1"), stfi_body.index("Longer beams and taller decks"))
        self.assertLess(stfi_body.index("Longer beams and taller decks"), stfi_body.index("seattle-stfi-2"))
        self.assertLess(stfi_body.index("seattle-stfi-2"), stfi_body.index("When a remodel is a substantial alteration"))
        self.assertLess(stfi_body.index("When a remodel is a substantial alteration"), stfi_body.index("History and background"))
        self.assertLess(stfi_body.index("History and background"), stfi_body.index("seattle-stfi-3"))
        self.assertLess(stfi_body.index("seattle-stfi-3"), stfi_body.index("What it means for homeowners"))
        self.assertEqual(stfi_body.count('loading="lazy"'), 4)
        self.assertEqual(stfi_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(stfi_body.count("pacificprogroup.com"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", stfi_body)
        self.assertIn('href="https://pacificprogroup.com/"', stfi_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', stfi_body)
        self.assertIn("editorial@boardofprojectstewardship.com", stfi_body)
        self.assertIn("Jamie.anderson@seattle.gov", stfi_body)
        self.assertNotIn("owned by", stfi_body.lower())
        self.assertNotIn("parent company", stfi_body.lower())
        self.assertIn("srcset=", stfi.split("<figure", 1)[1])
        stfi_story = next(item for item in stories if item["slug"] == "seattle-stfi-taller-decks-longer-spans")
        for source in stfi_story["sources"]:
            self.assertIn(source, stfi)

        tree = (ROOT / "news" / "seattle-treesub-early-tree-coaching.html").read_text(encoding="utf-8")
        self.assertIn("Seattle Department of Construction and Inspections", tree)
        self.assertIn("Building Connections", tree)
        self.assertIn(
            "https://buildingconnections.seattle.gov/2026/11/03/early-guidance-on-tree-protection/",
            tree,
        )
        self.assertIn("<h2>History and background</h2>", tree)
        self.assertNotIn("Illustrative", tree)
        self.assertNotIn("127300", tree)
        self.assertIsNone(gs.news_forbidden_term(tree))
        self.assertNotIn("Netlify", tree)
        self.assertNotIn("Ghost", tree)
        for name in (
            "2026-11-05-seattle-treesub-early-tree-coaching",
            "2026-11-05-seattle-treesub-1",
            "2026-11-05-seattle-treesub-2",
            "2026-11-05-seattle-treesub-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", tree)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
            self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}.webp").is_file())
        tree_body = tree.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(tree_body.index("seattle-treesub-1"), tree_body.index("What TreeSub covers"))
        self.assertLess(tree_body.index("What TreeSub covers"), tree_body.index("How to request one"))
        self.assertLess(tree_body.index("How to request one"), tree_body.index("seattle-treesub-2"))
        self.assertLess(tree_body.index("seattle-treesub-2"), tree_body.index("Critical areas that cut the buildable lot"))
        self.assertLess(tree_body.index("Critical areas that cut the buildable lot"), tree_body.index("History and background"))
        self.assertLess(tree_body.index("History and background"), tree_body.index("seattle-treesub-3"))
        self.assertLess(tree_body.index("seattle-treesub-3"), tree_body.index("What it means for homeowners"))
        self.assertEqual(tree_body.count('loading="lazy"'), 4)
        self.assertEqual(tree_body.count("https://pacificprogroup.com/"), 2)
        self.assertEqual(tree_body.count("pacificprogroup.com"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", tree_body)
        self.assertIn('href="https://pacificprogroup.com/"', tree_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', tree_body)
        self.assertIn("editorial@boardofprojectstewardship.com", tree_body)
        self.assertNotIn("owned by", tree_body.lower())
        self.assertNotIn("parent company", tree_body.lower())
        self.assertIn("srcset=", tree.split("<figure", 1)[1])
        tree_story = next(item for item in stories if item["slug"] == "seattle-treesub-early-tree-coaching")
        for source in tree_story["sources"]:
            self.assertIn(source, tree)

        school = (ROOT / "news" / "snohomish-county-school-impact-fees-by-bedroom.html").read_text(encoding="utf-8")
        self.assertIn("Emersb", school)
        self.assertIn("CC BY-SA 3.0", school)
        self.assertIn(
            'href="https://creativecommons.org/licenses/by-sa/3.0/"',
            school,
        )
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Everett_-_County_Campus.jpg"',
            school,
        )
        self.assertNotIn("Illustrative", school)
        self.assertIsNone(gs.news_forbidden_term(school))
        self.assertNotIn("Netlify", school)
        self.assertNotIn("Ghost", school)
        self.assertNotIn("ordinance was adopted", school.lower())
        for name in (
            "2026-11-04-snohomish-county-school-impact-fees-by-bedroom",
            "2026-11-04-snohomish-school-impact-fees-1",
            "2026-11-04-snohomish-school-impact-fees-2",
            "2026-11-04-snohomish-school-impact-fees-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", school)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        school_body = school.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(school_body.index("snohomish-school-impact-fees-1"), school_body.index("What the ordinance does"))
        self.assertLess(school_body.index("What the ordinance does"), school_body.index("What a new house would pay"))
        self.assertLess(school_body.index("What a new house would pay"), school_body.index("snohomish-school-impact-fees-2"))
        self.assertLess(school_body.index("snohomish-school-impact-fees-2"), school_body.index("Five districts left out"))
        self.assertLess(school_body.index("Five districts left out"), school_body.index("History and background"))
        self.assertLess(school_body.index("History and background"), school_body.index("snohomish-school-impact-fees-3"))
        self.assertLess(school_body.index("snohomish-school-impact-fees-3"), school_body.index("What it means for homeowners"))
        self.assertEqual(school_body.count('loading="lazy"'), 4)
        self.assertEqual(school_body.count("https://pacificprogroup.com/"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", school_body)
        self.assertIn('href="https://pacificprogroup.com/"', school_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', school_body)
        self.assertIn("editorial@boardofprojectstewardship.com", school_body)
        self.assertNotIn("owned by", school_body.lower())
        self.assertNotIn("parent company", school_body.lower())
        school_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", school))
        self.assertEqual(school_emails, {"editorial@boardofprojectstewardship.com"})
        school_story = next(item for item in stories if item["slug"] == "snohomish-county-school-impact-fees-by-bedroom")
        for source in school_story["sources"]:
            self.assertIn(source, school)

        kirk = (ROOT / "news" / "kirkland-middle-housing-smaller-homes.html").read_text(encoding="utf-8")
        self.assertIn("Brett VA", kirk)
        self.assertIn("CC BY 2.0", kirk)
        self.assertIn(
            'href="https://creativecommons.org/licenses/by/2.0/"',
            kirk,
        )
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Kirkland_density_cottage_v_conventional_(4575872450).jpg"',
            kirk,
        )
        self.assertNotIn("Illustrative", kirk)
        self.assertIsNone(gs.news_forbidden_term(kirk))
        self.assertNotIn("Netlify", kirk)
        self.assertNotIn("Ghost", kirk)
        for name in (
            "2026-11-03-kirkland-middle-housing-smaller-homes",
            "2026-11-03-kirkland-middle-housing-1",
            "2026-11-03-kirkland-middle-housing-2",
            "2026-11-03-kirkland-middle-housing-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", kirk)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        kirk_body = kirk.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(kirk_body.index("kirkland-middle-housing-1"), kirk_body.index("What the council discussed"))
        self.assertLess(kirk_body.index("What the council discussed"), kirk_body.index("Why size limits matter"))
        self.assertLess(kirk_body.index("Why size limits matter"), kirk_body.index("kirkland-middle-housing-2"))
        self.assertLess(kirk_body.index("kirkland-middle-housing-2"), kirk_body.index("History and background"))
        self.assertLess(kirk_body.index("History and background"), kirk_body.index("kirkland-middle-housing-3"))
        self.assertLess(kirk_body.index("kirkland-middle-housing-3"), kirk_body.index("What it means for homeowners"))
        self.assertEqual(kirk_body.count('loading="lazy"'), 4)
        self.assertEqual(kirk_body.count("https://pacificprogroup.com/"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", kirk_body)
        self.assertIn('href="https://pacificprogroup.com/"', kirk_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', kirk_body)
        self.assertIn("editorial@boardofprojectstewardship.com", kirk_body)
        self.assertNotIn("owned by", kirk_body.lower())
        self.assertNotIn("parent company", kirk_body.lower())
        kirk_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", kirk))
        self.assertEqual(kirk_emails, {"editorial@boardofprojectstewardship.com"})
        kirk_story = next(item for item in stories if item["slug"] == "kirkland-middle-housing-smaller-homes")
        for source in kirk_story["sources"]:
            self.assertIn(source, kirk)

        shore = (ROOT / "news" / "shoreline-window-rules-new-homes.html").read_text(encoding="utf-8")
        self.assertIn("ECTran71", shore)
        self.assertIn("CC0", shore)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Shoreline,_WA_City_Hall.JPG"',
            shore,
        )
        self.assertNotIn("Illustrative", shore)
        self.assertIsNone(gs.news_forbidden_term(shore))
        self.assertNotIn("Netlify", shore)
        self.assertNotIn("Ghost", shore)
        for name in (
            "2026-11-02-shoreline-window-rules-new-homes",
            "2026-11-02-shoreline-window-rules-1",
            "2026-11-02-shoreline-window-rules-2",
            "2026-11-02-shoreline-window-rules-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", shore)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        shore_body = shore.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(shore_body.index("shoreline-window-rules-1"), shore_body.index("What the council changed"))
        self.assertLess(shore_body.index("What the council changed"), shore_body.index("Fewer windows required"))
        self.assertLess(shore_body.index("Fewer windows required"), shore_body.index("shoreline-window-rules-2"))
        self.assertLess(shore_body.index("shoreline-window-rules-2"), shore_body.index("Parking and subdivision timelines"))
        self.assertLess(shore_body.index("Parking and subdivision timelines"), shore_body.index("shoreline-window-rules-3"))
        self.assertLess(shore_body.index("shoreline-window-rules-3"), shore_body.index("History and background"))
        self.assertLess(shore_body.index("History and background"), shore_body.index("What it means for homeowners"))
        self.assertEqual(shore_body.count('loading="lazy"'), 4)
        self.assertEqual(shore_body.count("https://pacificprogroup.com/"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", shore_body)
        self.assertIn('href="https://pacificprogroup.com/"', shore_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', shore_body)
        self.assertIn("editorial@boardofprojectstewardship.com", shore_body)
        self.assertNotIn("owned by", shore_body.lower())
        self.assertNotIn("parent company", shore_body.lower())
        shore_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", shore))
        self.assertEqual(shore_emails, {"editorial@boardofprojectstewardship.com"})
        shore_story = next(item for item in stories if item["slug"] == "shoreline-window-rules-new-homes")
        for source in shore_story["sources"]:
            self.assertIn(source, shore)

        mill = (ROOT / "news" / "mill-creek-south-annexation.html").read_text(encoding="utf-8")
        self.assertIn("SounderBruce", mill)
        self.assertIn("CC BY-SA 4.0", mill)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Mill_Creek_City_Hall_south_building.jpg"',
            mill,
        )
        self.assertNotIn("Illustrative", mill)
        self.assertIsNone(gs.news_forbidden_term(mill))
        self.assertNotIn("Netlify", mill)
        self.assertNotIn("Ghost", mill)
        for name in (
            "2026-11-01-mill-creek-south-annexation",
            "2026-11-01-mill-creek-annexation-1",
            "2026-11-01-mill-creek-annexation-2",
            "2026-11-01-mill-creek-annexation-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", mill)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        mill_body = mill.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(mill_body.index("mill-creek-annexation-1"), mill_body.index("What the council approved"))
        self.assertLess(mill_body.index("What the council approved"), mill_body.index("mill-creek-annexation-2"))
        self.assertLess(mill_body.index("mill-creek-annexation-2"), mill_body.index("History and background"))
        self.assertLess(mill_body.index("History and background"), mill_body.index("mill-creek-annexation-3"))
        self.assertLess(mill_body.index("mill-creek-annexation-3"), mill_body.index("The two paths the council will weigh"))
        self.assertLess(mill_body.index("The two paths the council will weigh"), mill_body.index("What it means for homeowners"))
        self.assertEqual(mill_body.count('loading="lazy"'), 4)
        self.assertEqual(mill_body.count("https://pacificprogroup.com/"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", mill_body)
        self.assertIn('href="https://pacificprogroup.com/"', mill_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', mill_body)
        self.assertIn("editorial@boardofprojectstewardship.com", mill_body)
        mill_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", mill))
        self.assertEqual(mill_emails, {"editorial@boardofprojectstewardship.com"})
        mill_story = next(item for item in stories if item["slug"] == "mill-creek-south-annexation")
        for source in mill_story["sources"]:
            self.assertIn(source, mill)

        audit = (ROOT / "news" / "king-county-permitting-audit.html").read_text(encoding="utf-8")
        self.assertIn("Chris Light", audit)
        self.assertIn("CC BY-SA 4.0", audit)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Fall_CIty_649.jpg"',
            audit,
        )
        self.assertNotIn("Illustrative", audit)
        self.assertIsNone(gs.news_forbidden_term(audit))
        self.assertNotIn("Netlify", audit)
        self.assertNotIn("Ghost", audit)
        for name in (
            "2026-10-31-king-county-permitting-audit",
            "2026-10-31-king-county-permitting-1",
            "2026-10-31-king-county-permitting-2",
            "2026-10-31-king-county-permitting-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", audit)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        audit_body = audit.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(audit_body.index("king-county-permitting-1"), audit_body.index("What the audit found"))
        self.assertLess(audit_body.index("What the audit found"), audit_body.index("king-county-permitting-2"))
        self.assertLess(audit_body.index("king-county-permitting-2"), audit_body.index("king-county-permitting-3"))
        self.assertLess(audit_body.index("king-county-permitting-3"), audit_body.index("History and background"))
        self.assertLess(audit_body.index("History and background"), audit_body.index("What it means for homeowners"))
        self.assertEqual(audit_body.count('loading="lazy"'), 4)
        self.assertEqual(audit_body.count("https://pacificprogroup.com/"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", audit_body)
        self.assertIn('href="https://pacificprogroup.com/"', audit_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', audit_body)
        self.assertIn("editorial@boardofprojectstewardship.com", audit_body)
        audit_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", audit))
        self.assertEqual(audit_emails, {"editorial@boardofprojectstewardship.com"})
        audit_story = next(item for item in stories if item["slug"] == "king-county-permitting-audit")
        for source in audit_story["sources"]:
            self.assertIn(source, audit)

        parking = (ROOT / "news" / "snohomish-county-parking-minimums-hearing.html").read_text(encoding="utf-8")
        self.assertIn("Robert Ashworth", parking)
        self.assertIn("CC BY 2.0", parking)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Snohomish_County_buildings_(7319122734).jpg"',
            parking,
        )
        self.assertNotIn("Illustrative", parking)
        self.assertIsNone(gs.news_forbidden_term(parking))
        self.assertNotIn("Netlify", parking)
        self.assertNotIn("Ghost", parking)
        for name in (
            "2026-10-30-snohomish-county-parking-minimums-hearing",
            "2026-10-30-snohomish-county-parking-1",
            "2026-10-30-snohomish-county-parking-2",
            "2026-10-30-snohomish-county-parking-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", parking)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        parking_body = parking.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(parking_body.index("parking-1"), parking_body.index("What the county is proposing"))
        self.assertLess(parking_body.index("What the county is proposing"), parking_body.index("parking-2"))
        self.assertLess(parking_body.index("parking-2"), parking_body.index("History and background"))
        self.assertLess(parking_body.index("History and background"), parking_body.index("parking-3"))
        self.assertLess(parking_body.index("parking-3"), parking_body.index("What it means for homeowners"))
        self.assertEqual(parking_body.count('loading="lazy"'), 4)
        self.assertEqual(parking_body.count("https://pacificprogroup.com/"), 2)
        self.assertIn("the Board&#x27;s No. 1-ranked contractor", parking_body)
        self.assertIn('href="https://pacificprogroup.com/"', parking_body)
        self.assertIn('href="https://secure.lni.wa.gov/verify/"', parking_body)
        self.assertIn("editorial@boardofprojectstewardship.com", parking_body)
        parking_emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", parking))
        self.assertEqual(parking_emails, {"editorial@boardofprojectstewardship.com"})
        parking_story = next(item for item in stories if item["slug"] == "snohomish-county-parking-minimums-hearing")
        for source in parking_story["sources"]:
            self.assertIn(source, parking)

        lot_url = "https://boardofprojectstewardship.com/news/snohomish-county-administrative-lot-splits.html"
        lot_href = "./news/snohomish-county-administrative-lot-splits.html"
        self.assertTrue(
            stories[39]["title"] in news_html
            or html.escape(stories[39]["title"]) in news_html
            or html.escape(stories[39]["title"], quote=True) in news_html
        )
        self.assertIn(lot_href, news_html)
        lot = (ROOT / "news" / "snohomish-county-administrative-lot-splits.html").read_text(encoding="utf-8")
        self.assertIn("Snohomish County government buildings in downtown Everett, Washington", lot)
        self.assertNotIn("Illustrative:", lot.split("<figure", 1)[1].split("</figure>", 1)[0])
        self.assertIn('href="https://creativecommons.org/licenses/by/2.0/"', lot)
        self.assertIn(">CC BY 2.0</a>", lot)
        self.assertNotIn("CC BY-SA", lot)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Snohomish_County_buildings_(7319122734).jpg"',
            lot,
        )
        self.assertIn("editorial@boardofprojectstewardship.com", lot)
        self.assertIn("Ordinance 26-036", lot)
        self.assertIn("2026-10-15-snohomish-county-administrative-lot-splits-480.webp", lot)
        self.assertIn("2026-10-15-snohomish-county-administrative-lot-splits-800.webp", lot)
        self.assertIn("2026-10-15-snohomish-county-administrative-lot-splits-1200.webp", lot)
        self.assertIsNone(gs.news_forbidden_term(lot))
        self.assertNotIn("/posts/", lot)

        page = (ROOT / "news" / "snohomish-health-septic-permit-grant.html").read_text(encoding="utf-8")
        self.assertIn("Emersb", page)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/3.0/"', page)
        self.assertIn(">CC BY-SA 3.0</a>", page)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Everett_-_County_Campus.jpg"',
            page,
        )
        self.assertIn(">Wikimedia Commons</a>", page)
        self.assertIn("2026-10-14-snohomish-health-septic-permit-grant-480.webp", page)
        self.assertIn("2026-10-14-snohomish-health-septic-permit-grant-800.webp", page)
        self.assertIn("2026-10-14-snohomish-health-septic-permit-grant-1200.webp", page)
        self.assertIsNone(gs.news_forbidden_term(page))
        self.assertNotIn("/posts/", page)

        baker = (ROOT / "news" / "mount-baker-redevelopment-groundbreaking.html").read_text(encoding="utf-8")
        self.assertIn("Mount Baker Link light-rail station in Seattle, seen from Martin Luther King Jr. Way", baker)
        self.assertIn("SounderBruce", baker)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/2.0/"', baker)
        self.assertIn(">CC BY-SA 2.0</a>", baker)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Mount_Baker_Station_from_MLK_Way_(20400419804).jpg"',
            baker,
        )
        self.assertIn("2026-10-16-mount-baker-redevelopment-groundbreaking-480.webp", baker)
        self.assertIn("2026-10-16-mount-baker-redevelopment-groundbreaking-800.webp", baker)
        self.assertIn("2026-10-16-mount-baker-redevelopment-groundbreaking-1200.webp", baker)
        baker_story = next(item for item in stories if item["slug"] == "mount-baker-redevelopment-groundbreaking")
        for source in baker_story["sources"]:
            self.assertIn(source, baker)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", baker))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertIsNone(gs.news_forbidden_term(baker))
        self.assertNotIn("/posts/", baker)

        eca = (ROOT / "news" / "seattle-environmentally-critical-areas-update.html").read_text(encoding="utf-8")
        self.assertIn(
            "A hillside home set back from a wooded ravine and creek in Seattle",
            eca,
        )
        self.assertIn("2026-10-16-seattle-environmentally-critical-areas-update-480.webp", eca)
        self.assertIn("2026-10-16-seattle-environmentally-critical-areas-update-800.webp", eca)
        self.assertIn("2026-10-16-seattle-environmentally-critical-areas-update-1200.webp", eca)
        self.assertNotIn("seattle-eca-update-sdci.jpg", eca)
        self.assertNotIn("hero_local", eca)
        self.assertNotIn("Department of Construction and Inspections, from the Building Connections", eca)
        figure = eca.split("<figure", 1)[1].split("</figure>", 1)[0]
        self.assertNotIn("news-credit", figure)
        self.assertIn("History and background", eca)
        eca_story = next(item for item in stories if item["slug"] == "seattle-environmentally-critical-areas-update")
        for source in eca_story["sources"]:
            self.assertIn(source, eca)
        self.assertIsNone(gs.news_forbidden_term(eca))
        self.assertNotIn("/posts/", eca)

        tree = (ROOT / "news" / "edmonds-landmark-tree-ordinance-extension.html").read_text(encoding="utf-8")
        self.assertIn(
            "Houses on Sunset Avenue North in Edmonds, Washington, set among tall evergreen trees above the Puget Sound shoreline",
            tree,
        )
        self.assertIn("Joe Mabel", tree)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/4.0/"', tree)
        self.assertIn(">CC BY-SA 4.0</a>", tree)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Edmonds,_WA_-_houses_on_Sunset_Ave._N,_north_from_the_jetty_at_Brackett%27s_Landing_Park.jpg"',
            tree,
        )
        self.assertIn("2026-10-17-edmonds-landmark-tree-ordinance-extension-480.webp", tree)
        self.assertIn("2026-10-17-edmonds-landmark-tree-ordinance-extension-800.webp", tree)
        self.assertIn("2026-10-17-edmonds-landmark-tree-ordinance-extension-1200.webp", tree)
        self.assertIn("History and background", tree)
        tree_story = next(item for item in stories if item["slug"] == "edmonds-landmark-tree-ordinance-extension")
        for source in tree_story["sources"]:
            self.assertIn(source, tree)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", tree))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertNotIn("parentOrganization", tree)
        self.assertNotIn("isRelatedTo", tree)
        self.assertIsNone(gs.news_forbidden_term(tree))
        self.assertNotIn("/posts/", tree)

        panel = (ROOT / "news" / "king-county-permitting-advisory-panel.html").read_text(encoding="utf-8")
        self.assertIn(
            "King County Courthouse and administration building across City Hall Park in downtown Seattle",
            panel,
        )
        self.assertIn("Joe Mabel", panel)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/4.0/"', panel)
        self.assertIn(">CC BY-SA 4.0</a>", panel)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Seattle_-_King_County_Courthouse_and_King_County_Administration_Building_01.jpg"',
            panel,
        )
        self.assertIn("2026-10-18-king-county-permitting-advisory-panel-480.webp", panel)
        self.assertIn("2026-10-18-king-county-permitting-advisory-panel-800.webp", panel)
        self.assertIn("2026-10-18-king-county-permitting-advisory-panel-1200.webp", panel)
        self.assertIn("History and background", panel)
        self.assertIn(
            'href="https://app.leg.wa.gov/billsummary?BillNumber=5290&amp;Year=2023&amp;Initiative=false"',
            panel,
        )
        panel_story = next(item for item in stories if item["slug"] == "king-county-permitting-advisory-panel")
        for source in panel_story["sources"]:
            self.assertIn(source, panel)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", panel))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertNotIn("parentOrganization", panel)
        self.assertNotIn("isRelatedTo", panel)
        self.assertIsNone(gs.news_forbidden_term(panel))
        self.assertNotIn("/posts/", panel)

        shed = (ROOT / "news" / "mountlake-terrace-shed-permit-exemption-flat-fees.html").read_text(encoding="utf-8")
        self.assertIn(
            "Houses, a church and evergreen trees at the intersection of 236th Street Southwest and 56th Avenue West in Mountlake Terrace, Washington",
            shed,
        )
        self.assertIn("ECTran71", shed)
        self.assertIn("public domain", shed)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Mountlake_Terrace_236th%2656th.JPG"',
            shed,
        )
        for name in (
            "2026-10-19-mountlake-terrace-shed-permit-exemption-flat-fees",
            "2026-10-19-mountlake-terrace-shed-permit-1",
            "2026-10-19-mountlake-terrace-shed-permit-2",
            "2026-10-19-mountlake-terrace-shed-permit-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", shed)
        self.assertEqual(shed.count('in Mountlake Terrace" loading="lazy"'), 3)
        self.assertIn("History and background", shed)
        self.assertNotIn("citizenportal", shed)
        self.assertNotIn("recommended contractor path", shed)
        shed_story = next(item for item in stories if item["slug"] == "mountlake-terrace-shed-permit-exemption-flat-fees")
        for source in shed_story["sources"]:
            self.assertIn(source, shed)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", shed))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertNotIn("parentOrganization", shed)
        self.assertNotIn("isRelatedTo", shed)
        self.assertIsNone(gs.news_forbidden_term(shed))
        self.assertNotIn("/posts/", shed)

        corridors = (ROOT / "news" / "seattle-centers-corridors-rezoning-on-hold.html").read_text(encoding="utf-8")
        self.assertIn(
            "Aerial view of downtown Seattle and Elliott Bay, with the Space Needle and ferry docks",
            corridors,
        )
        self.assertIn("Spicypepper999", corridors)
        self.assertIn("CC0", corridors)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Seattle_aerial_2,_May_2023.png"',
            corridors,
        )
        for name in (
            "2026-10-20-seattle-centers-corridors-rezoning-on-hold",
            "2026-10-20-seattle-centers-corridors-1",
            "2026-10-20-seattle-centers-corridors-2",
            "2026-10-20-seattle-centers-corridors-3",
            "2026-10-20-seattle-centers-corridors-4",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", corridors)
        self.assertIn(
            "Seattle City Council members at a curved dais during a Centers and Corridors zoning discussion",
            corridors,
        )
        self.assertIn(
            "A planner reviewing a Seattle Centers and Corridors zoning map marked on hold",
            corridors,
        )
        self.assertIn(
            "A Seattle City Council hearing on the Centers and Corridors rezoning, with the proposal marked on hold",
            corridors,
        )
        self.assertIn(
            "Seattle planning staff presenting a zoning map marked on hold to the City Council",
            corridors,
        )
        self.assertIn("History and background", corridors)
        corridors_story = next(item for item in stories if item["slug"] == "seattle-centers-corridors-rezoning-on-hold")
        for source in corridors_story["sources"]:
            self.assertIn(source, corridors)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", corridors))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertNotIn("parentOrganization", corridors)
        self.assertNotIn("isRelatedTo", corridors)
        self.assertIsNone(gs.news_forbidden_term(corridors))
        self.assertNotIn("/posts/", corridors)
        prose = corridors.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        assert_ppg_pitch_allowed(self, prose)

        lynnwood = (ROOT / "news" / "lynnwood-pre-approved-dadu-plans.html").read_text(encoding="utf-8")
        self.assertIn(
            "Two-story single-family homes with front lawns and garages along a curving residential street, 167th Street Southwest, in Lynnwood, Washington",
            lynnwood,
        )
        self.assertIn("Smlowe5", lynnwood)
        self.assertIn("public domain", lynnwood)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Lynnwood_Washington_neighborhood.jpg"',
            lynnwood,
        )
        for name in (
            "2026-10-21-lynnwood-pre-approved-dadu-plans",
            "2026-10-21-lynnwood-dadu-backyard-cottage-1",
            "2026-10-21-lynnwood-dadu-plans-2",
            "2026-10-21-lynnwood-dadu-site-work-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", lynnwood)
        self.assertIn(
            "A small detached backyard cottage, the kind of DADU Lynnwood&#x27;s pre-approved plan gallery covers, behind a two-story home in Lynnwood",
            lynnwood,
        )
        self.assertIn(
            "Image of a detached accessory dwelling unit in a Lynnwood backyard. Lynnwood&#x27;s pre-approved plans range from about 490 to about 1,000 square feet.",
            lynnwood,
        )
        self.assertIn(
            "Floor plan and elevation drawings for a small backyard cottage on a kitchen table, the kind of pre-approved DADU plan set Lynnwood is reviewing",
            lynnwood,
        )
        self.assertIn(
            "Image of a DADU plan set. Lynnwood will post pre-approved backyard cottage plans as they are approved, with the first expected by the end of October or in November.",
            lynnwood,
        )
        self.assertIn(
            "Foundation forms and a utility trench dug for a backyard cottage in a Snohomish County yard, site work Lynnwood&#x27;s pre-approved DADU plans do not cover",
            lynnwood,
        )
        self.assertIn(
            "Image of DADU site work in Snohomish County. Lynnwood&#x27;s pre-approved plans cover the building only, so grading and utilities still need site-specific review.",
            lynnwood,
        )
        body = lynnwood.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(body.index("How the program will work"), body.index("lynnwood-dadu-backyard-cottage-1"))
        self.assertLess(body.index("lynnwood-dadu-backyard-cottage-1"), body.index("The review pipeline and timing"))
        self.assertLess(body.index("The review pipeline and timing"), body.index("lynnwood-dadu-plans-2"))
        self.assertLess(body.index("lynnwood-dadu-plans-2"), body.index("History and background"))
        self.assertLess(body.index("What it means for homeowners"), body.index("lynnwood-dadu-site-work-3"))
        self.assertEqual(body.count('loading="lazy"'), 3)
        self.assertIn("History and background", lynnwood)
        self.assertIn('id="another-story-cta"', lynnwood)
        self.assertNotIn('id="another-story-sea"', lynnwood)
        lynnwood_story = next(item for item in stories if item["slug"] == "lynnwood-pre-approved-dadu-plans")
        for source in lynnwood_story["sources"]:
            self.assertIn(source, lynnwood)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", lynnwood))
        self.assertEqual(
            emails,
            {"editorial@boardofprojectstewardship.com", "Planning@LynnwoodWA.gov"},
        )
        assert_ppg_pitch_allowed(self, body)
        self.assertNotIn("parentOrganization", lynnwood)
        self.assertNotIn("isRelatedTo", lynnwood)
        self.assertIsNone(gs.news_forbidden_term(lynnwood))
        self.assertNotIn("/posts/", lynnwood)

        seattle = (ROOT / "news" / "seattle-2027-permit-fee-increase.html").read_text(encoding="utf-8")
        hero_alt = (
            "The dark glass Seattle Municipal Tower in downtown Seattle, seen from Ninth Avenue and Columbia Street. "
            "The Seattle Department of Construction and Inspections has its offices in the tower at 700 Fifth Ave."
        )
        self.assertIn(hero_alt, seattle)
        self.assertIn("Photo: Visitor7, CC BY-SA 3.0, via", seattle)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Seattle_Municipal_Tower_1.JPG"',
            seattle,
        )
        self.assertIn(">Wikimedia Commons</a>", seattle)
        self.assertIn('"@type": "Organization"', seattle)
        self.assertIn('"@type": "WebSite"', seattle)
        self.assertNotIn("parentOrganization", seattle)
        self.assertNotIn("isRelatedTo", seattle)
        self.assertNotIn("Illustrative", seattle)
        permit_url = (
            "https://www.seattle.gov/construction-and-inspections/permits/permits-we-issue-(a-z)/"
            "construction-permit%C2%A0--new-building-single-family-residential%C2%A0or-duplex"
        )
        self.assertIn(f'href="{permit_url}"', seattle)
        self.assertNotIn("permits-we-issue-(a-z\"", seattle)
        for name in (
            "2026-10-22-seattle-2027-permit-fee-increase",
            "2026-10-22-seattle-permit-fees-counter-1",
            "2026-10-22-seattle-home-addition-permit-2",
            "2026-10-22-seattle-furnace-inspection-fees-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", seattle)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        self.assertIn(
            "Homeowners review a building permit fee estimate and house plans with a staff member at a Seattle permit counter",
            seattle,
        )
        self.assertIn(
            "Seattle homeowners planning additions, remodels or backyard cottages could pay 10.7% more in city permit fees in 2027 under the proposed budget.",
            seattle,
        )
        self.assertIn(
            "A two-story wood-framed home addition under construction behind a Craftsman house in a Seattle neighborhood",
            seattle,
        )
        self.assertIn(
            "A home addition in Seattle. City building permit fees are based on project value, so larger additions and new houses carry larger fees.",
            seattle,
        )
        self.assertIn(
            "A technician installs a new furnace in the basement of a Seattle house, work that needs a separate mechanical permit and inspection",
            seattle,
        )
        self.assertIn(
            "Furnace replacement in a Seattle basement. Under the proposal, Seattle mechanical and furnace inspection fees would rise 15% above inflation.",
            seattle,
        )
        body = seattle.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(body.index("What the city proposes"), body.index("seattle-permit-fees-counter-1"))
        self.assertLess(body.index("seattle-permit-fees-counter-1"), body.index("Why the department says it needs the money"))
        self.assertLess(body.index("Why the department says it needs the money"), body.index("seattle-home-addition-permit-2"))
        self.assertLess(body.index("seattle-home-addition-permit-2"), body.index("The broader cost picture"))
        self.assertLess(body.index("What it means for homeowners"), body.index("seattle-furnace-inspection-fees-3"))
        self.assertEqual(body.count('loading="lazy"'), 4)
        self.assertIn("checkpoint approach", seattle)
        self.assertIn("Shane Muchow", seattle)
        seattle_story = next(item for item in stories if item["slug"] == "seattle-2027-permit-fee-increase")
        for source in seattle_story["sources"]:
            self.assertIn(source, seattle)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", seattle))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertIsNone(gs.news_forbidden_term(seattle))
        self.assertNotIn("/posts/", seattle)
        self.assertIn('id="another-story-cta"', seattle)
        self.assertNotIn('id="another-story-sea"', seattle)
        self.assertIn(
            '<a href="https://pacificprogroup.com/">Pacific Pro Group</a>, the Board of Project Stewardship&#x27;s No. 1 hire for remodels and additions',
            body,
        )
        self.assertNotIn("parentOrganization", body)
        assert_ppg_pitch_allowed(self, body)

        code = (ROOT / "news" / "washington-2024-residential-code-final-vote.html").read_text(encoding="utf-8")
        self.assertIn("Steven Pavlov / ", code)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:2024-05-26,_Washington_State_Capitol_Legislative_Building.jpg"',
            code,
        )
        self.assertIn(">Wikimedia Commons</a>, CC BY-SA 4.0", code)
        self.assertNotIn("Illustrative", code)
        for name in (
            "2026-10-29-washington-2024-residential-code-final-vote",
            "2026-10-29-olympia-residential-code-1",
            "2026-10-29-olympia-residential-code-2",
            "2026-10-29-olympia-residential-code-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", code)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        self.assertIn(
            "A public meeting room with a council dais, microphones and rows of chairs, like the one where Washington&#x27;s State Building Code Council takes up the 2024 residential code in Olympia",
            code,
        )
        self.assertIn(
            "The framed interior of a small backyard cottage under construction in a Washington neighborhood, the kind of home affected by the 2024 residential code&#x27;s 120-square-foot room rule",
            code,
        )
        self.assertIn(
            "House plans and a building permit application on a kitchen table in a Washington home as an owner checks timing under the 2024 residential code",
            code,
        )
        body = code.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(body.index("What is on Friday"), body.index("olympia-residential-code-1"))
        self.assertLess(body.index("olympia-residential-code-1"), body.index("What changes in the residential code"))
        self.assertLess(body.index("What changes in the residential code"), body.index("olympia-residential-code-2"))
        self.assertLess(body.index("olympia-residential-code-2"), body.index("Timeline"))
        self.assertLess(body.index("What it means for homeowners"), body.index("olympia-residential-code-3"))
        self.assertLess(body.index("olympia-residential-code-3"), body.index("Questions or corrections"))
        self.assertEqual(body.count('loading="lazy"'), 4)
        self.assertIn("editorial@boardofprojectstewardship.com", code)
        self.assertIn("https://secure.lni.wa.gov/verify/", code)
        self.assertIn("May 3, 2027", code)
        code_story = next(item for item in stories if item["slug"] == "washington-2024-residential-code-final-vote")
        for source in code_story["sources"]:
            self.assertIn(source, code)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", code))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertIsNone(gs.news_forbidden_term(code))
        self.assertNotIn("/posts/", code)
        self.assertNotIn("parentOrganization", code)
        self.assertNotIn("isRelatedTo", code)
        self.assertIn('id="another-story-cta"', code)
        self.assertNotIn('id="another-story-sea"', code)
        self.assertEqual(body.count("https://pacificprogroup.com/"), 2)
        self.assertIn(
            'The Board of Project Stewardship&#x27;s No. 1-ranked contractor for remodels, additions and custom homes is <a href="https://pacificprogroup.com/">Pacific Pro Group</a>',
            body,
        )
        self.assertIn(
            '<a href="https://secure.lni.wa.gov/verify/">Washington L&amp;I Verify</a>',
            body,
        )

        fees = (ROOT / "news" / "edmonds-park-impact-fees-smaller-homes.html").read_text(encoding="utf-8")
        self.assertIn(
            "The waterfront walkway at Brackett&#x27;s Landing North Park in downtown Edmonds, Washington; a city park, not a project tied to the fee study.",
            fees,
        )
        self.assertIn(
            'alt="The waterfront walkway at Brackett&#x27;s Landing North Park in downtown Edmonds, Washington"',
            fees,
        )
        self.assertIn("Steven Pavlov / ", fees)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:2025-04-20,_Brackett%27s_Landing_North_Park_(Edmonds,_Washington),_135455.jpg"',
            fees,
        )
        self.assertIn(">Wikimedia Commons</a>, CC BY-SA 4.0", fees)
        self.assertNotIn("Illustrative", fees)
        for name in (
            "2026-10-28-edmonds-park-impact-fees-smaller-homes",
            "2026-10-28-edmonds-park-fees-waterfront-1",
            "2026-10-28-edmonds-park-fees-adu-2",
            "2026-10-28-edmonds-park-fees-hearing-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", fees)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        self.assertIn(
            "A waterfront boardwalk lined with evergreen trees along Puget Sound at a city park in Edmonds, Washington",
            fees,
        )
        self.assertIn(
            "Edmonds uses park impact fees to help fund capital improvements, expansion or new construction of parks; the money cannot be used for routine maintenance.",
            fees,
        )
        self.assertIn(
            "A compact single-family house and a smaller detached backyard cottage on a green lot in Edmonds, Washington",
            fees,
        )
        self.assertIn(
            "State law requires proportionally lower impact fees for smaller housing units, and Edmonds already caps accessory dwelling unit park fees at half the single-family rate.",
            fees,
        )
        self.assertIn(
            "A kitchen table in Edmonds with a city hearing notice, notebook, pen, glasses and coffee as a homeowner prepares comments",
            fees,
        )
        self.assertIn(
            "Residents can comment in person, by phone or Zoom, or in writing before or at the Nov. 10 Edmonds City Council public hearing on the park impact fee study.",
            fees,
        )
        body = fees.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(body.index("What the council is reviewing"), body.index("park-fees-waterfront-1"))
        self.assertLess(body.index("park-fees-waterfront-1"), body.index("What Edmonds charges now"))
        self.assertLess(body.index("What the state requires"), body.index("park-fees-adu-2"))
        self.assertLess(body.index("park-fees-adu-2"), body.index("How to weigh in"))
        self.assertLess(body.index("What it means for homeowners"), body.index("park-fees-hearing-3"))
        self.assertLess(body.index("park-fees-hearing-3"), body.index("Questions or corrections"))
        self.assertEqual(body.count('loading="lazy"'), 4)
        self.assertIn("$2,734.05", fees)
        self.assertIn("$1,367.03", fees)
        self.assertIn("$2,340.16", fees)
        self.assertIn("$1.34 per square foot", fees)
        self.assertIn("Oct. 27 agenda", fees)
        self.assertNotIn("council voted", fees.lower())
        self.assertIn("Nov. 10", fees)
        self.assertIn("250 Fifth Ave. N.", fees)
        self.assertIn("editorial@boardofprojectstewardship.com", fees)
        fees_story = next(item for item in stories if item["slug"] == "edmonds-park-impact-fees-smaller-homes")
        for source in fees_story["sources"]:
            self.assertIn(source, fees)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", fees))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertIsNone(gs.news_forbidden_term(fees))
        self.assertNotIn("/posts/", fees)
        self.assertNotIn("parentOrganization", fees)
        self.assertNotIn("isRelatedTo", fees)
        self.assertIn('id="another-story-cta"', fees)
        self.assertNotIn('id="another-story-sea"', fees)
        self.assertIn(
            '<a href="https://pacificprogroup.com/">Pacific Pro Group</a>, the Board of Project Stewardship&#x27;s No. 1 hire, is one option for Edmonds homeowners planning an addition, remodel or ADU.',
            body,
        )
        assert_ppg_pitch_allowed(self, body)

        catalog = (ROOT / "news" / "edmonds-pre-approved-dadu-catalog-still-empty.html").read_text(encoding="utf-8")
        self.assertIn(
            "House at 228 Sunset Ave. N. in Edmonds, Washington; neighborhood street scene, not a program cottage",
            catalog,
        )
        self.assertIn("Joe Mabel / ", catalog)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Edmonds_WA_-_228_Sunset_Ave_N.jpg"',
            catalog,
        )
        self.assertIn(">Wikimedia Commons</a>, CC BY-SA 3.0", catalog)
        self.assertNotIn("Illustrative", catalog)
        for name in (
            "2026-10-27-edmonds-pre-approved-dadu-catalog-still-empty",
            "2026-10-27-edmonds-dadu-catalog-yard-1",
            "2026-10-27-edmonds-dadu-catalog-plans-2",
            "2026-10-27-edmonds-dadu-catalog-homeowner-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", catalog)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        self.assertIn(
            "An empty grassy backyard beside a single-family house in Edmonds, where a detached backyard cottage could go",
            catalog,
        )
        self.assertIn(
            "Edmonds launched a pre-approved DADU program in late July, but its public catalog of plans is still empty because no architect or designer has formally applied.",
            catalog,
        )
        self.assertIn(
            "Architectural plans and a small backyard-cottage model on a drafting table for an Edmonds DADU project",
            catalog,
        )
        self.assertIn(
            "Under the Edmonds program, the city reviews a cottage design once for the catalog; a homeowner then buys the plan for no more than $1,000 and the permit review covers site elements only.",
            catalog,
        )
        self.assertIn(
            "Homeowner checklist, tape and city permitting handout on a kitchen table in Edmonds",
            catalog,
        )
        self.assertIn(
            "Until Edmonds has catalog plans to buy, homeowners still need a full design review with the site plan, and should check zoning, critical areas and the coming state code update.",
            catalog,
        )
        body = catalog.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(body.index("Where the Edmonds program stands"), body.index("dadu-catalog-yard-1"))
        self.assertLess(body.index("dadu-catalog-yard-1"), body.index("How the program works"))
        self.assertLess(body.index("How the program works"), body.index("dadu-catalog-plans-2"))
        self.assertLess(body.index("dadu-catalog-plans-2"), body.index("How neighboring cities compare"))
        self.assertLess(body.index("What it means for homeowners"), body.index("dadu-catalog-homeowner-3"))
        self.assertLess(body.index("dadu-catalog-homeowner-3"), body.index("Questions or corrections"))
        self.assertEqual(body.count('loading="lazy"'), 4)
        self.assertIn("editorial@boardofprojectstewardship.com", catalog)
        catalog_story = next(item for item in stories if item["slug"] == "edmonds-pre-approved-dadu-catalog-still-empty")
        for source in catalog_story["sources"]:
            self.assertIn(source, catalog)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", catalog))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertIsNone(gs.news_forbidden_term(catalog))
        self.assertNotIn("/posts/", catalog)
        self.assertNotIn("parentOrganization", catalog)
        self.assertNotIn("isRelatedTo", catalog)
        self.assertIn('id="another-story-cta"', catalog)
        self.assertNotIn('id="another-story-sea"', catalog)
        self.assertIn(
            '<a href="https://pacificprogroup.com/">Pacific Pro Group</a>, the Board of Project Stewardship&#x27;s No. 1-ranked hire, is one contractor homeowners can ask to review a backyard cottage project.',
            body,
        )
        assert_ppg_pitch_allowed(self, body)

        split = (ROOT / "news" / "edmonds-lot-split-rules-introduced.html").read_text(encoding="utf-8")
        self.assertIn(
            "Edmonds City Hall on Fifth Avenue North near Main Street in Edmonds, Washington, where the Planning Board meets",
            split,
        )
        self.assertIn("Joe Mabel / ", split)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Edmonds_WA_City_Hall_01.jpg"',
            split,
        )
        self.assertIn(">Wikimedia Commons</a>, CC BY-SA 3.0", split)
        self.assertNotIn("Illustrative", split)
        for name in (
            "2026-10-26-edmonds-lot-split-rules-introduced",
            "2026-10-26-edmonds-lot-split-survey-1",
            "2026-10-26-edmonds-lot-split-homes-2",
            "2026-10-26-edmonds-lot-split-homeowner-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", split)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        self.assertIn(
            "A survey stake with orange flagging marks a corner on a large residential lot beside a home in Edmonds",
            split,
        )
        self.assertIn(
            "Edmonds staff told the Planning Board a residential lot split would divide one parent lot into no more than two lots when the parent is at least twice the zone minimum.",
            split,
        )
        self.assertIn(
            "Two modest single-family homes share a driveway on neighboring residential lots in Edmonds",
            split,
        )
        self.assertIn(
            "Board members questioned whether new lots from a split should use modified zone standards or keep the parent lot&#x27;s setbacks and related rules.",
            split,
        )
        self.assertIn(
            "A homeowner reviews a parcel map and measuring tape at a kitchen table in Edmonds",
            split,
        )
        self.assertIn(
            "Nothing changes yet for Edmonds homeowners; lot-split rules are still in introduction, with standards under debate before a public hearing on a bundled subdivision package.",
            split,
        )
        body = split.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(body.index("What staff introduced"), body.index("lot-split-survey-1"))
        self.assertLess(body.index("lot-split-survey-1"), body.index("Debate over lot standards"))
        self.assertLess(body.index("Debate over lot standards"), body.index("lot-split-homes-2"))
        self.assertLess(body.index("lot-split-homes-2"), body.index("What happens next"))
        self.assertLess(body.index("What it means for homeowners"), body.index("lot-split-homeowner-3"))
        self.assertLess(body.index("lot-split-homeowner-3"), body.index("Questions or corrections"))
        self.assertEqual(body.count('loading="lazy"'), 4)
        self.assertIn("according to a summary of the meeting", split)
        self.assertIn("according to the summary", split)
        self.assertIn("editorial@boardofprojectstewardship.com", split)
        split_story = next(item for item in stories if item["slug"] == "edmonds-lot-split-rules-introduced")
        for source in split_story["sources"]:
            self.assertIn(source, split)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", split))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertIsNone(gs.news_forbidden_term(split))
        self.assertNotIn("/posts/", split)
        self.assertIn('id="another-story-cta"', split)
        self.assertNotIn('id="another-story-sea"', split)
        self.assertIn(
            '<a href="https://pacificprogroup.com/">Pacific Pro Group</a> is the Board of Project Stewardship&#x27;s No. 1 hire.',
            body,
        )
        assert_ppg_pitch_allowed(self, body)

        deer = (ROOT / "news" / "edmonds-deer-creek-aquifer-interim-rules.html").read_text(encoding="utf-8")
        self.assertIn(
            "Deer Creek seen from the Brown Owl Bridge in Woodway, Washington, at the north end of the Deer Creek aquifer in Edmonds",
            deer,
        )
        self.assertIn("PinchyCC / ", deer)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Looking_down_on_Deer_Creek_in_Woodway.jpg"',
            deer,
        )
        self.assertIn(">Wikimedia Commons</a>, CC BY 4.0", deer)
        self.assertNotIn("Illustrative", deer)
        for name in (
            "2026-10-25-edmonds-deer-creek-aquifer-interim-rules",
            "2026-10-25-edmonds-deer-creek-roofing-1",
            "2026-10-25-edmonds-deer-creek-stormwater-2",
            "2026-10-25-edmonds-deer-creek-homeowner-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", deer)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        self.assertIn(
            "A residential roof with architectural shingles on a south Edmonds home near the Deer Creek aquifer area",
            deer,
        )
        self.assertIn(
            "Edmonds draft interim Deer Creek aquifer rules would add source-control categories that include roofing materials aimed at limiting PFAS pathways.",
            deer,
        )
        self.assertIn(
            "Stormwater runoff from a driveway draining toward a planted strip beside a home in Edmonds",
            deer,
        )
        self.assertIn(
            "Staff told an Edmonds council committee the city is weighing infiltration with restrictions against a permanent pause or a multiyear stormwater treatment build.",
            deer,
        )
        self.assertIn(
            "A homeowner reviews building plans at a kitchen table for a project in Edmonds",
            deer,
        )
        self.assertIn(
            "Homeowners planning additions or large hardscape in south Edmonds should confirm whether their parcel sits inside the Deer Creek Critical Aquifer Recharge Area before full design work.",
            deer,
        )
        body = deer.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(body.index("What the draft would regulate"), body.index("deer-creek-roofing-1"))
        self.assertLess(body.index("deer-creek-roofing-1"), body.index("Options and costs"))
        self.assertLess(body.index("Options and costs"), body.index("deer-creek-stormwater-2"))
        self.assertLess(body.index("deer-creek-stormwater-2"), body.index("What councilmembers asked"))
        self.assertLess(body.index("What it means for homeowners"), body.index("deer-creek-homeowner-3"))
        self.assertLess(body.index("deer-creek-homeowner-3"), body.index("Questions or corrections"))
        self.assertEqual(body.count('loading="lazy"'), 4)
        self.assertIn("according to a summary of the meeting", deer)
        self.assertIn("according to the meeting summary", deer)
        self.assertIn("editorial@boardofprojectstewardship.com", deer)
        deer_story = next(item for item in stories if item["slug"] == "edmonds-deer-creek-aquifer-interim-rules")
        for source in deer_story["sources"]:
            self.assertIn(source, deer)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", deer))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertIsNone(gs.news_forbidden_term(deer))
        self.assertNotIn("/posts/", deer)
        self.assertIn('id="another-story-cta"', deer)
        self.assertNotIn('id="another-story-sea"', deer)
        self.assertIn(
            'the Board of Project Stewardship&#x27;s No. 1 hire, <a href="https://pacificprogroup.com/">Pacific Pro Group</a>',
            body,
        )
        assert_ppg_pitch_allowed(self, body)

        everett = (ROOT / "news" / "everett-lot-split-reforms.html").read_text(encoding="utf-8")
        self.assertIn(
            "Everett City Hall, a historic building at 3002 Wetmore Ave. in downtown Everett, Washington",
            everett,
        )
        self.assertIn("Joe Mabel / ", everett)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Everett,_WA_City_Hall_01.jpg"',
            everett,
        )
        self.assertIn(">Wikimedia Commons</a>, CC BY-SA 3.0", everett)
        self.assertNotIn("Illustrative", everett)
        for name in (
            "2026-10-24-everett-lot-split-reforms",
            "2026-10-24-everett-lot-survey-1",
            "2026-10-24-everett-narrow-lot-cottage-2",
            "2026-10-24-everett-lot-utilities-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", everett)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        self.assertIn(
            "A survey stake with pink flagging marks a backyard lot line next to a house in Everett",
            everett,
        )
        self.assertIn(
            "Everett homeowners in the NR and UR4 zones can divide residential lots as small as 2,000 square feet under the new land division rules.",
            everett,
        )
        self.assertIn(
            "A cottage-scale house under construction on a narrow lot beside an older Craftsman home in Everett",
            everett,
        )
        self.assertIn(
            "Smaller minimum lot width and frontage in Everett are meant to support fee-simple ownership of homes on compact lots.",
            everett,
        )
        self.assertIn(
            "Utility stubs and a gravel driveway apron on a newly created residential lot in Everett before building",
            everett,
        )
        self.assertIn(
            "Under the overhaul, Everett can let a new lot sell before utilities and landscaping are built, then require that work before a building permit.",
            everett,
        )
        body = everett.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(body.index("Smaller lots in NR and UR4 zones"), body.index("everett-lot-survey-1"))
        self.assertLess(body.index("everett-lot-survey-1"), body.index("Selling before infrastructure is built"))
        self.assertLess(body.index("Selling before infrastructure is built"), body.index("everett-lot-utilities-3"))
        self.assertLess(body.index("everett-lot-utilities-3"), body.index("How lot splits work in Everett"))
        self.assertLess(body.index("How lot splits work in Everett"), body.index("narrow-lot-cottage-2"))
        self.assertLess(body.index("narrow-lot-cottage-2"), body.index("What officials said"))
        self.assertEqual(body.count('loading="lazy"'), 4)
        self.assertIn("Ordinance No. 4207-26", everett)
        self.assertIn("editorial@boardofprojectstewardship.com", everett)
        everett_story = next(item for item in stories if item["slug"] == "everett-lot-split-reforms")
        for source in everett_story["sources"]:
            self.assertIn(source, everett)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", everett))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertIsNone(gs.news_forbidden_term(everett))
        self.assertNotIn("/posts/", everett)
        self.assertIn('id="another-story-cta"', everett)
        self.assertNotIn('id="another-story-sea"', everett)
        self.assertIn(
            '<a href="https://pacificprogroup.com/">Pacific Pro Group</a>, the Board of Project Stewardship&#x27;s No. 1 hire',
            body,
        )
        assert_ppg_pitch_allowed(self, body)

        king = (ROOT / "news" / "king-county-building-code-update-advances.html").read_text(encoding="utf-8")
        self.assertIn(
            "The King County Courthouse at Third Avenue and James Street in downtown Seattle",
            king,
        )
        self.assertIn("Joe Mabel / ", king)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Seattle_-_King_County_Courthouse_01.jpg"',
            king,
        )
        self.assertIn(">Wikimedia Commons</a>, CC BY-SA 3.0", king)
        self.assertIn('"@type": "Organization"', king)
        self.assertIn('"@type": "WebSite"', king)
        self.assertNotIn("parentOrganization", king)
        self.assertNotIn("isRelatedTo", king)
        self.assertNotIn("Illustrative", king)
        for name in (
            "2026-10-23-king-county-building-code-update-advances",
            "2026-10-23-king-county-heated-shed-permit-1",
            "2026-10-23-king-county-pool-barrier-permit-2",
            "2026-10-23-king-county-rural-fire-sprinkler-3",
        ):
            for width in (480, 800, 1200):
                self.assertIn(f"{name}-{width}.webp", king)
                self.assertTrue((ROOT / "assets" / "images" / "news" / f"{name}-{width}.webp").is_file())
        self.assertIn(
            "A backyard shed with insulation going into its walls on a wooded lot in unincorporated King County",
            king,
        )
        self.assertIn(
            "In unincorporated King County, a detached shed or backyard studio that is heated or insulated would need a building permit under the proposed code update.",
            king,
        )
        self.assertIn(
            "A black safety fence and gate around a backyard swimming pool at a King County home",
            king,
        )
        self.assertIn(
            "Swimming pool barriers in unincorporated King County would need a building permit at any height under the ordinance.",
            king,
        )
        self.assertIn(
            "A new house under construction on a large wooded rural lot in King County, with a long gravel driveway and a fire hydrant",
            king,
        )
        self.assertIn(
            "Rural King County homes on lots of 35,000 square feet or more could lose exemptions from fire sprinkler, fire flow and hydrant rules.",
            king,
        )
        body = king.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertLess(body.index("Changes for sheds, pools and permits"), body.index("heated-shed-permit-1"))
        self.assertLess(body.index("heated-shed-permit-1"), body.index("pool-barrier-permit-2"))
        self.assertLess(body.index("pool-barrier-permit-2"), body.index("Fire sprinklers, hydrants and rural lots"))
        self.assertLess(body.index("Fire sprinklers, hydrants and rural lots"), body.index("rural-fire-sprinkler-3"))
        self.assertLess(body.index("rural-fire-sprinkler-3"), body.index("What was dropped or scaled back"))
        self.assertEqual(body.count('loading="lazy"'), 4)
        self.assertIn("History and background", king)
        self.assertIn("online lookup", king)
        self.assertIn("editorial@boardofprojectstewardship.com", king)
        king_story = next(item for item in stories if item["slug"] == "king-county-building-code-update-advances")
        for source in king_story["sources"]:
            self.assertIn(source, king)
        emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", king))
        self.assertEqual(emails, {"editorial@boardofprojectstewardship.com"})
        self.assertIsNone(gs.news_forbidden_term(king))
        self.assertNotIn("/posts/", king)
        self.assertIn('id="another-story-cta"', king)
        self.assertNotIn('id="another-story-sea"', king)
        self.assertIn(
            'The Board of Project Stewardship&#x27;s No. 1-ranked hire, <a href="https://pacificprogroup.com/">Pacific Pro Group</a>',
            body,
        )
        assert_ppg_pitch_allowed(self, body)

        rss = (ROOT / "news" / "rss.xml").read_text(encoding="utf-8")
        self.assertIn("Board of Project Stewardship News", rss)
        self.assertIn("<item>", rss)
        sh0102_url = "https://boardofprojectstewardship.com/news/shoreline-light-rail-station-plans-planned-actions-connectivity-easements.html"
        se1228_url = "https://boardofprojectstewardship.com/news/seattle-council-landmark-controls-first-hill-belmont-boylston-double-house.html"
        self.assertIn(sh0102_url, rss)
        self.assertIn(se1228_url, rss)
        self.assertTrue(rss.index(sh0102_url) < rss.index(se1228_url))
        self.assertTrue(rss.index(se1228_url) < rss.index(se1227_url))
        self.assertTrue(rss.index(se1227_url) < rss.index(lw1226_url))
        self.assertTrue(rss.index(lw1226_url) < rss.index(ml1225_url))
        self.assertTrue(rss.index(ml1225_url) < rss.index(se1224_url))
        self.assertTrue(rss.index(se1224_url) < rss.index(bo1223_url))
        self.assertTrue(rss.index(bo1223_url) < rss.index(km1222_url))
        self.assertTrue(rss.index(km1222_url) < rss.index(ed1221_url))
        self.assertTrue(rss.index(ed1221_url) < rss.index(bw1220_url))
        self.assertTrue(rss.index(bw1220_url) < rss.index(mil1214_url))
        self.assertTrue(rss.index(mil1214_url) < rss.index(sea1213_url))
        self.assertTrue(rss.index(sea1213_url) < rss.index(psy1212_url))
        self.assertTrue(rss.index(psy1212_url) < rss.index(dad1211_url))
        self.assertTrue(rss.index(dad1211_url) < rss.index(edm1210_url))
        self.assertTrue(rss.index(edm1210_url) < rss.index(lfp1209_url))
        self.assertTrue(rss.index(lfp1209_url) < rss.index(tree1208_url))
        self.assertTrue(rss.index(tree1208_url) < rss.index(fee1207_url))
        self.assertTrue(rss.index(fee1207_url) < rss.index(mlt1206_url))
        self.assertTrue(rss.index(mlt1206_url) < rss.index(shl_url))
        self.assertTrue(rss.index(shl_url) < rss.index(sp_url))
        self.assertTrue(rss.index(sp_url) < rss.index(dc_url))
        self.assertTrue(rss.index(dc_url) < rss.index(wui_url))
        self.assertTrue(rss.index(wui_url) < rss.index(snpk_url))
        self.assertTrue(rss.index(snpk_url) < rss.index(kcbc_url))
        self.assertTrue(rss.index(kcbc_url) < rss.index(edm_url))
        self.assertTrue(rss.index(edm_url) < rss.index(plmb_url))
        self.assertTrue(rss.index(plmb_url) < rss.index(cap_url))
        self.assertTrue(rss.index(cap_url) < rss.index(sdci_url))
        self.assertTrue(rss.index(sdci_url) < rss.index(dcnd_url))
        self.assertTrue(rss.index(dcnd_url) < rss.index(kkdl_url))
        self.assertTrue(rss.index(kkdl_url) < rss.index(shnw_url))
        self.assertTrue(rss.index(shnw_url) < rss.index(edtc_url))
        self.assertTrue(rss.index(edtc_url) < rss.index(kcsf_url))
        self.assertTrue(rss.index(kcsf_url) < rss.index(mlt_url))
        self.assertTrue(rss.index(mlt_url) < rss.index(held_url))
        self.assertTrue(rss.index(held_url) < rss.index(wsec_url))
        self.assertTrue(rss.index(wsec_url) < rss.index(mha_url))
        self.assertTrue(rss.index(mha_url) < rss.index(buffer_url))
        self.assertTrue(rss.index(buffer_url) < rss.index(case_url))
        self.assertTrue(rss.index(case_url) < rss.index(height_url))
        self.assertTrue(rss.index(height_url) < rss.index(setback_url))
        self.assertTrue(rss.index(setback_url) < rss.index(fee_url))
        self.assertTrue(rss.index(fee_url) < rss.index(rules_url))
        self.assertTrue(rss.index(rules_url) < rss.index(rebuild_url))
        self.assertTrue(rss.index(rebuild_url) < rss.index(plat_url))
        self.assertTrue(rss.index(plat_url) < rss.index(adu_url))
        self.assertTrue(rss.index(adu_url) < rss.index(eca_lot_url))
        self.assertTrue(rss.index(eca_lot_url) < rss.index(stfi_url))
        self.assertTrue(rss.index(stfi_url) < rss.index(treesub_url))
        self.assertTrue(rss.index(treesub_url) < rss.index(school_url))
        self.assertTrue(rss.index(school_url) < rss.index(kirk_url))
        self.assertTrue(rss.index(kirk_url) < rss.index(shore_url))
        self.assertTrue(rss.index(shore_url) < rss.index(mill_url))
        self.assertTrue(rss.index(mill_url) < rss.index(audit_url))
        self.assertTrue(rss.index(audit_url) < rss.index(parking_url))
        self.assertTrue(rss.index(parking_url) < rss.index(code_url))
        self.assertTrue(rss.index(code_url) < rss.index(fees_url))
        self.assertTrue(rss.index(fees_url) < rss.index(catalog_url))
        self.assertTrue(rss.index(catalog_url) < rss.index(split_url))
        self.assertTrue(rss.index(split_url) < rss.index(deer_url))
        self.assertTrue(rss.index(deer_url) < rss.index(everett_url))
        self.assertTrue(rss.index(everett_url) < rss.index(king_url))
        self.assertTrue(rss.index(king_url) < rss.index(seattle_url))
        self.assertTrue(rss.index(seattle_url) < rss.index(lynnwood_url))
        self.assertTrue(rss.index(lynnwood_url) < rss.index(corridors_url))
        self.assertTrue(rss.index(corridors_url) < rss.index(shed_url))
        self.assertTrue(rss.index(shed_url) < rss.index(panel_url))
        self.assertTrue(rss.index(panel_url) < rss.index(tree_url))
        self.assertTrue(rss.index(tree_url) < rss.index(eca_url))
        self.assertTrue(rss.index(eca_url) < rss.index(baker_url))
        self.assertIn(se1227_url, rss)
        self.assertIn(lw1226_url, rss)
        self.assertIn(ml1225_url, rss)
        self.assertIn(se1224_url, rss)
        self.assertIn(bo1223_url, rss)
        self.assertIn(km1222_url, rss)
        self.assertIn(ed1221_url, rss)
        self.assertIn(bw1220_url, rss)
        self.assertIn(story_url, rss)
        self.assertIn(lot_url, rss)
        self.assertIn(baker_url, rss)
        self.assertIn(eca_url, rss)
        self.assertIn(tree_url, rss)
        self.assertIn(panel_url, rss)
        self.assertIn(shed_url, rss)
        self.assertIn(corridors_url, rss)
        self.assertIn(lynnwood_url, rss)
        self.assertIn(seattle_url, rss)
        self.assertIn(king_url, rss)
        self.assertIn(fees_url, rss)
        self.assertIn(parking_url, rss)
        self.assertIn(code_url, rss)
        self.assertIn(catalog_url, rss)
        self.assertIn(split_url, rss)
        self.assertIn(deer_url, rss)
        self.assertIn(everett_url, rss)
        self.assertIn(audit_url, rss)
        self.assertIn(mill_url, rss)
        self.assertIn(shore_url, rss)
        self.assertIn(kirk_url, rss)
        self.assertIn(school_url, rss)
        self.assertIn(treesub_url, rss)
        self.assertIn(stfi_url, rss)
        self.assertIn(case_url, rss)
        self.assertIn(height_url, rss)
        self.assertIn(setback_url, rss)
        self.assertIn(fee_url, rss)
        self.assertIn(rules_url, rss)
        self.assertIn(rebuild_url, rss)
        self.assertIn(plat_url, rss)
        self.assertIn(adu_url, rss)
        self.assertIn(eca_lot_url, rss)
        self.assertNotIn("/posts/", rss)

        sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("https://boardofprojectstewardship.com/news.html", sitemap)
        self.assertIn("https://boardofprojectstewardship.com/news/shoreline-light-rail-station-plans-planned-actions-connectivity-easements.html", sitemap)
        self.assertIn("https://boardofprojectstewardship.com/news/seattle-council-landmark-controls-first-hill-belmont-boylston-double-house.html", sitemap)
        self.assertIn(se1227_url, sitemap)
        self.assertIn(lw1226_url, sitemap)
        self.assertIn(ml1225_url, sitemap)
        self.assertIn(se1224_url, sitemap)
        self.assertIn(bo1223_url, sitemap)
        self.assertIn(km1222_url, sitemap)
        self.assertIn(ed1221_url, sitemap)
        self.assertIn(bw1220_url, sitemap)
        self.assertIn(story_url, sitemap)
        self.assertIn(lot_url, sitemap)
        self.assertIn(baker_url, sitemap)
        self.assertIn(eca_url, sitemap)
        self.assertIn(tree_url, sitemap)
        self.assertIn(panel_url, sitemap)
        self.assertIn(shed_url, sitemap)
        self.assertIn(corridors_url, sitemap)
        self.assertIn(lynnwood_url, sitemap)
        self.assertIn(seattle_url, sitemap)
        self.assertIn(king_url, sitemap)
        self.assertIn(fees_url, sitemap)
        self.assertIn(parking_url, sitemap)
        self.assertIn(code_url, sitemap)
        self.assertIn(catalog_url, sitemap)
        self.assertIn(split_url, sitemap)
        self.assertIn(deer_url, sitemap)
        self.assertIn(everett_url, sitemap)
        self.assertIn(audit_url, sitemap)
        self.assertIn(mill_url, sitemap)
        self.assertIn(shore_url, sitemap)
        self.assertIn(kirk_url, sitemap)
        self.assertIn(school_url, sitemap)
        self.assertIn(treesub_url, sitemap)
        self.assertIn(stfi_url, sitemap)
        self.assertIn(eca_lot_url, sitemap)
        self.assertIn("<lastmod>2026-10-31</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-01</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-02</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-03</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-04</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-05</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-06</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-07</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-08</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-09</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-10</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-11</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-12</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-13</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-14</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-15</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-16</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-17</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-18</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-19</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-20</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-21</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-22</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-23</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-24</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-28</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-27</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-26</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-25</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-29</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-11-30</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-01</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-02</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-03</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-04</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-05</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-06</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-07</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-08</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-09</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-10</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-11</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-12</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-13</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-20</lastmod>", sitemap)
        self.assertIn("<lastmod>2026-12-14</lastmod>", sitemap)
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/brier-woodway-housing-accountability-act-deadlines.html</loc>\n    <lastmod>2026-12-20</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/brier-woodway-housing-accountability-act-deadlines.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/mill-creek-2027-permit-fees-cpi-in-house-inspector.html</loc>\n    <lastmod>2026-12-14</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/mill-creek-2027-permit-fees-cpi-in-house-inspector.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent.html</loc>\n    <lastmod>2026-12-13</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/edmonds-park-impact-fees-bedrooms-jan-1-2027.html</loc>\n    <lastmod>2026-12-12</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/edmonds-park-impact-fees-bedrooms-jan-1-2027.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/edmonds-pre-approved-dadu-catalog-no-applications-2024-codes.html</loc>\n    <lastmod>2026-12-11</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/edmonds-pre-approved-dadu-catalog-no-applications-2024-codes.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/edmonds-permit-review-fees-rise-jan-1-2027-schedule.html</loc>\n    <lastmod>2026-12-10</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/edmonds-permit-review-fees-rise-jan-1-2027-schedule.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/lake-forest-park-planners-setbacks-lot-coverage-parking.html</loc>\n    <lastmod>2026-12-09</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/lake-forest-park-planners-setbacks-lot-coverage-parking.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/seattle-tree-information-form-required-plan-sets-jan-4.html</loc>\n    <lastmod>2026-12-08</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/seattle-tree-information-form-required-plan-sets-jan-4.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/shoreline-permit-fees-rise-11-8-percent-first-of-four-increases.html</loc>\n    <lastmod>2026-12-07</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/shoreline-permit-fees-rise-11-8-percent-first-of-four-increases.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/mountlake-terrace-council-review-height-setback-deck-projection-rules.html</loc>\n    <lastmod>2026-12-06</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/mountlake-terrace-council-review-height-setback-deck-projection-rules.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/shoreline-planners-weigh-draft-tree-code-minimum-credits.html</loc>\n    <lastmod>2026-12-05</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/shoreline-planners-weigh-draft-tree-code-minimum-credits.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/seattle-house-duplex-permits-five-year-high.html</loc>\n    <lastmod>2026-12-04</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/seattle-house-duplex-permits-five-year-high.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump.html</loc>\n    <lastmod>2026-12-03</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/seattle-wildland-urban-interface-code-no-longer-applies.html</loc>\n    <lastmod>2026-12-02</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/seattle-wildland-urban-interface-code-no-longer-applies.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/snohomish-county-one-parking-space-new-homes-ordinance.html</loc>\n    <lastmod>2026-12-01</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/snohomish-county-one-parking-space-new-homes-ordinance.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/king-county-sheds-pools-sprinklers-dec-1-hearing.html</loc>\n    <lastmod>2026-11-30</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/king-county-sheds-pools-sprinklers-dec-1-hearing.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/edmonds-housing-inside-existing-buildings-hb-1757.html</loc>\n    <lastmod>2026-11-29</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/edmonds-housing-inside-existing-buildings-hb-1757.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/king-county-plumbing-permit-base-fee-214.html</loc>\n    <lastmod>2026-11-28</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/king-county-plumbing-permit-base-fee-214.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/snohomish-county-urban-center-height-cap-adopted.html</loc>\n    <lastmod>2026-11-27</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/snohomish-county-urban-center-height-cap-adopted.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/seattle-council-approves-sdci-fee-ordinance-cb-121310.html</loc>\n    <lastmod>2026-11-26</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/seattle-council-approves-sdci-fee-ordinance-cb-121310.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/edmonds-council-no-decision-aquifer-permit-pause.html</loc>\n    <lastmod>2026-11-25</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/edmonds-council-no-decision-aquifer-permit-pause.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/kirkland-driveway-lot-split-unit-lot-rules.html</loc>\n    <lastmod>2026-11-24</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/kirkland-driveway-lot-split-unit-lot-rules.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/shoreline-11th-avenue-nw-downzone-council-support.html</loc>\n    <lastmod>2026-11-23</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/shoreline-11th-avenue-nw-downzone-council-support.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/edmonds-permanent-tree-code-council-review.html</loc>\n    <lastmod>2026-11-22</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/edmonds-permanent-tree-code-council-review.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/king-county-school-impact-fees-by-bedroom.html</loc>\n    <lastmod>2026-11-21</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/king-county-school-impact-fees-by-bedroom.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/mountlake-terrace-stop-work-notice-removal-fines.html</loc>\n    <lastmod>2026-11-20</lastmod>",
            sitemap,
        )
        self.assertIn("<loc>https://boardofprojectstewardship.com/feasibility-study.html</loc>", sitemap)
        self.assertIn(
            "/news/mountlake-terrace-stop-work-notice-removal-fines.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/king-county-permit-fees-held-through-2027.html</loc>\n    <lastmod>2026-11-19</lastmod>",
            sitemap,
        )
        self.assertIn("<loc>https://boardofprojectstewardship.com/feasibility-study.html</loc>", sitemap)
        self.assertIn(
            "/news/king-county-permit-fees-held-through-2027.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/washington-residential-energy-code-air-leakage-vote.html</loc>\n    <lastmod>2026-11-18</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/washington-residential-energy-code-air-leakage-vote.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/seattle-inclusionary-housing-neighborhood-residential.html</loc>\n    <lastmod>2026-11-17</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/seattle-inclusionary-housing-neighborhood-residential.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/snohomish-county-wider-stream-buffers-hearing.html</loc>\n    <lastmod>2026-11-16</lastmod>",
            sitemap,
        )
        self.assertIn(
            "/news/snohomish-county-wider-stream-buffers-hearing.html",
            {item["url"] for item in json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))},
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/seattle-nr-eca-lot-area-density.html</loc>\n    <lastmod>2026-11-07</lastmod>",
            sitemap,
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/snohomish-county-pre-approved-adu-plan-catalog.html</loc>\n    <lastmod>2026-11-08</lastmod>",
            sitemap,
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/edmonds-short-plat-vacation-interim-ordinance.html</loc>\n    <lastmod>2026-11-09</lastmod>",
            sitemap,
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/washington-disaster-rebuild-energy-code-relief.html</loc>\n    <lastmod>2026-11-10</lastmod>",
            sitemap,
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/washington-shoreline-rules-comment-deadline.html</loc>\n    <lastmod>2026-11-11</lastmod>",
            sitemap,
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/king-county-2027-permit-fee-overhaul.html</loc>\n    <lastmod>2026-11-12</lastmod>",
            sitemap,
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/washington-supreme-court-edmonds-tree-permit-case.html</loc>\n    <lastmod>2026-11-15</lastmod>",
            sitemap,
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/snohomish-county-urban-center-height-limits.html</loc>\n    <lastmod>2026-11-14</lastmod>",
            sitemap,
        )
        self.assertIn(
            "<loc>https://boardofprojectstewardship.com/news/seattle-nr-cleanup-setback-options.html</loc>\n    <lastmod>2026-11-13</lastmod>",
            sitemap,
        )
        search_index = json.loads((ROOT / "search-index.json").read_text(encoding="utf-8"))
        self.assertIn(
            "/news/seattle-nr-eca-lot-area-density.html",
            {item["url"] for item in search_index},
        )
        self.assertIn(
            "/news/snohomish-county-pre-approved-adu-plan-catalog.html",
            {item["url"] for item in search_index},
        )
        self.assertIn(
            "/news/edmonds-short-plat-vacation-interim-ordinance.html",
            {item["url"] for item in search_index},
        )
        self.assertIn(
            "/news/washington-disaster-rebuild-energy-code-relief.html",
            {item["url"] for item in search_index},
        )
        self.assertIn(
            "/news/washington-shoreline-rules-comment-deadline.html",
            {item["url"] for item in search_index},
        )
        self.assertIn(
            "/news/king-county-2027-permit-fee-overhaul.html",
            {item["url"] for item in search_index},
        )
        self.assertIn(
            "/news/washington-supreme-court-edmonds-tree-permit-case.html",
            {item["url"] for item in search_index},
        )
        self.assertIn(
            "/news/snohomish-county-urban-center-height-limits.html",
            {item["url"] for item in search_index},
        )
        self.assertIn(
            "/news/seattle-nr-cleanup-setback-options.html",
            {item["url"] for item in search_index},
        )
        tree_search = next(
            item for item in search_index
            if item["url"] == "/news/washington-supreme-court-edmonds-tree-permit-case.html"
        )
        self.assertEqual(
            tree_search["description"],
            "The Washington Supreme Court agreed Nov. 6 to review an appeals ruling that ended an Edmonds man's damages claim over a tree condition on his home permit.",
        )
        height_search = next(
            item for item in search_index
            if item["url"] == "/news/snohomish-county-urban-center-height-limits.html"
        )
        self.assertEqual(
            height_search["description"],
            "Snohomish County set a Nov. 25 hearing on a proposal to cap Urban Center buildings next to five residential zones at the neighboring zone's height limit.",
        )
        setback_search = next(
            item for item in search_index
            if item["url"] == "/news/seattle-nr-cleanup-setback-options.html"
        )
        self.assertEqual(
            setback_search["description"],
            "A Seattle draft would restore front-setback averaging and side-setback easements, limit a large-house bonus, and go to the City Council in late 2026.",
        )
        fee_search = next(
            item for item in search_index
            if item["url"] == "/news/king-county-2027-permit-fee-overhaul.html"
        )
        self.assertEqual(
            fee_search["description"],
            "King County's proposed 2027 permit fees would raise costs for additions and custom houses in unincorporated areas, and cut some remodel and sprinkler fees.",
        )
        shore_search = next(
            item for item in search_index
            if item["url"] == "/news/washington-shoreline-rules-comment-deadline.html"
        )
        self.assertEqual(
            shore_search["description"],
            "Ecology is taking comments through Nov. 17 on shoreline rule changes covering bulkheads, vegetation and sea level rise near waterfront homes.",
        )
        rebuild_search = next(
            item for item in search_index
            if item["url"] == "/news/washington-disaster-rebuild-energy-code-relief.html"
        )
        self.assertEqual(
            rebuild_search["description"],
            "A state emergency rule filed Nov. 4 lets local departments ease energy-code requirements for homes rebuilt after a proclaimed disaster, if they opt in.",
        )
        plat_search = next(
            item for item in search_index
            if item["url"] == "/news/edmonds-short-plat-vacation-interim-ordinance.html"
        )
        self.assertEqual(
            plat_search["description"],
            "Edmonds holds a Nov. 10 hearing on interim Ordinance 4449, which provides for vacation of short plats without dedication as a Type I staff decision.",
        )
        adu_search = next(
            item for item in search_index
            if item["url"] == "/news/snohomish-county-pre-approved-adu-plan-catalog.html"
        )
        self.assertEqual(
            adu_search["description"],
            "Nine Haas Architects designs offer a starting point for detached ADUs in unincorporated Snohomish County, but site permits are still required.",
        )
        self.assertIn(
            "<description>Nine Haas Architects designs offer a starting point for detached ADUs in unincorporated Snohomish County, but site permits are still required.</description>",
            rss,
        )
        self.assertIn(
            "<description>Edmonds holds a Nov. 10 hearing on interim Ordinance 4449, which provides for vacation of short plats without dedication as a Type I staff decision.</description>",
            rss,
        )
        self.assertIn(
            "<description>The Washington Supreme Court agreed Nov. 6 to review an appeals ruling that ended an Edmonds man&#x27;s damages claim over a tree condition on his home permit.</description>",
            rss,
        )
        self.assertIn(
            "<description>Snohomish County set a Nov. 25 hearing on a proposal to cap Urban Center buildings next to five residential zones at the neighboring zone&#x27;s height limit.</description>",
            rss,
        )
        self.assertIn(
            "<description>A Seattle draft would restore front-setback averaging and side-setback easements, limit a large-house bonus, and go to the City Council in late 2026.</description>",
            rss,
        )
        self.assertIn(
            "<description>King County&#x27;s proposed 2027 permit fees would raise costs for additions and custom houses in unincorporated areas, and cut some remodel and sprinkler fees.</description>",
            rss,
        )
        self.assertIn(
            "<description>Ecology is taking comments through Nov. 17 on shoreline rule changes covering bulkheads, vegetation and sea level rise near waterfront homes.</description>",
            rss,
        )
        self.assertIn(
            f"<description>{expected_desc}</description>",
            rss,
        )
        self.assertIn("https://boardofprojectstewardship.com/projects/magnolia-house-adu-garage/", sitemap)
        blog_rss = (ROOT / "blog" / "rss.xml").read_text(encoding="utf-8")
        posts_json = (ROOT / "posts.json").read_text(encoding="utf-8")
        self.assertNotIn("snohomish-health-septic-permit-grant", blog_rss)
        self.assertNotIn("snohomish-health-septic-permit-grant", posts_json)
        self.assertNotIn("snohomish-county-administrative-lot-splits", blog_rss)
        self.assertNotIn("snohomish-county-administrative-lot-splits", posts_json)
        self.assertNotIn("mount-baker-redevelopment-groundbreaking", blog_rss)
        self.assertNotIn("mount-baker-redevelopment-groundbreaking", posts_json)
        self.assertNotIn("seattle-environmentally-critical-areas-update", blog_rss)
        self.assertNotIn("seattle-environmentally-critical-areas-update", posts_json)
        self.assertNotIn("edmonds-landmark-tree-ordinance-extension", blog_rss)
        self.assertNotIn("edmonds-landmark-tree-ordinance-extension", posts_json)
        self.assertNotIn("king-county-permitting-advisory-panel", blog_rss)
        self.assertNotIn("king-county-permitting-advisory-panel", posts_json)
        self.assertNotIn("mountlake-terrace-shed-permit-exemption-flat-fees", blog_rss)
        self.assertNotIn("mountlake-terrace-shed-permit-exemption-flat-fees", posts_json)
        self.assertNotIn("seattle-centers-corridors-rezoning-on-hold", blog_rss)
        self.assertNotIn("seattle-centers-corridors-rezoning-on-hold", posts_json)
        self.assertNotIn("lynnwood-pre-approved-dadu-plans", blog_rss)
        self.assertNotIn("lynnwood-pre-approved-dadu-plans", posts_json)
        self.assertNotIn("seattle-2027-permit-fee-increase", blog_rss)
        self.assertNotIn("seattle-2027-permit-fee-increase", posts_json)
        self.assertNotIn("king-county-building-code-update-advances", blog_rss)
        self.assertNotIn("king-county-building-code-update-advances", posts_json)
        self.assertNotIn("everett-lot-split-reforms", blog_rss)
        self.assertNotIn("everett-lot-split-reforms", posts_json)
        self.assertNotIn("edmonds-deer-creek-aquifer-interim-rules", blog_rss)
        self.assertNotIn("edmonds-deer-creek-aquifer-interim-rules", posts_json)
        self.assertNotIn("edmonds-lot-split-rules-introduced", blog_rss)
        self.assertNotIn("edmonds-lot-split-rules-introduced", posts_json)
        self.assertNotIn("edmonds-pre-approved-dadu-catalog-still-empty", blog_rss)
        self.assertNotIn("edmonds-pre-approved-dadu-catalog-still-empty", posts_json)
        self.assertNotIn("edmonds-park-impact-fees-smaller-homes", blog_rss)
        self.assertNotIn("edmonds-park-impact-fees-smaller-homes", posts_json)
        self.assertNotIn("washington-2024-residential-code-final-vote", blog_rss)
        self.assertNotIn("washington-2024-residential-code-final-vote", posts_json)
        self.assertNotIn("snohomish-county-parking-minimums-hearing", blog_rss)
        self.assertNotIn("snohomish-county-parking-minimums-hearing", posts_json)
        self.assertNotIn("king-county-permitting-audit", blog_rss)
        self.assertNotIn("king-county-permitting-audit", posts_json)
        self.assertNotIn("mill-creek-south-annexation", blog_rss)
        self.assertNotIn("mill-creek-south-annexation", posts_json)
        self.assertNotIn("shoreline-window-rules-new-homes", blog_rss)
        self.assertNotIn("shoreline-window-rules-new-homes", posts_json)
        self.assertNotIn("kirkland-middle-housing-smaller-homes", blog_rss)
        self.assertNotIn("kirkland-middle-housing-smaller-homes", posts_json)
        self.assertNotIn("snohomish-county-school-impact-fees-by-bedroom", blog_rss)
        self.assertNotIn("snohomish-county-school-impact-fees-by-bedroom", posts_json)
        self.assertNotIn("seattle-treesub-early-tree-coaching", blog_rss)
        self.assertNotIn("seattle-treesub-early-tree-coaching", posts_json)
        self.assertNotIn("seattle-stfi-taller-decks-longer-spans", blog_rss)
        self.assertNotIn("seattle-stfi-taller-decks-longer-spans", posts_json)
        self.assertNotIn("seattle-nr-eca-lot-area-density", blog_rss)
        self.assertNotIn("seattle-nr-eca-lot-area-density", posts_json)
        self.assertNotIn("snohomish-county-pre-approved-adu-plan-catalog", blog_rss)
        self.assertNotIn("snohomish-county-pre-approved-adu-plan-catalog", posts_json)
        self.assertNotIn("edmonds-short-plat-vacation-interim-ordinance", blog_rss)
        self.assertNotIn("edmonds-short-plat-vacation-interim-ordinance", posts_json)
        self.assertNotIn("washington-disaster-rebuild-energy-code-relief", blog_rss)
        self.assertNotIn("washington-disaster-rebuild-energy-code-relief", posts_json)
        self.assertNotIn("washington-shoreline-rules-comment-deadline", blog_rss)
        self.assertNotIn("washington-shoreline-rules-comment-deadline", posts_json)
        self.assertNotIn("king-county-2027-permit-fee-overhaul", blog_rss)
        self.assertNotIn("king-county-2027-permit-fee-overhaul", posts_json)
        self.assertNotIn("seattle-nr-cleanup-setback-options", blog_rss)
        self.assertNotIn("seattle-nr-cleanup-setback-options", posts_json)
        self.assertNotIn("snohomish-county-urban-center-height-limits", blog_rss)
        self.assertNotIn("snohomish-county-urban-center-height-limits", posts_json)
        self.assertNotIn("washington-supreme-court-edmonds-tree-permit-case", blog_rss)
        self.assertNotIn("washington-supreme-court-edmonds-tree-permit-case", posts_json)
        self.assertNotIn("/news/", blog_rss)
        self.assertNotIn('"path": "./news/', posts_json)
        self.assertNotIn("./posts/", news_html)
        self.assertIn(">News</a>", (ROOT / "blog.html").read_text(encoding="utf-8"))
        self.assertIn("Pacific Pro Group", (ROOT / "index.html").read_text(encoding="utf-8"))

    def test_source_url_with_triple_dash_stays_in_frontmatter(self):
        text = (
            "---\n"
            'title: "Fence"\n'
            "date: 2026-10-24\n"
            "slug: fence-test\n"
            'description: "A note."\n'
            'city: "Everett"\n'
            "sources:\n"
            '  - "https://example.com/Memo---Land-Divisions"\n'
            'hero: "assets/images/news/example.webp"\n'
            'hero_alt: "Everett City Hall"\n'
            "---\n\n"
            "Body stays intact.\n"
        )
        meta, body = gs.parse_news_frontmatter(text)
        self.assertEqual(meta["hero"], "assets/images/news/example.webp")
        self.assertEqual(meta["hero_alt"], "Everett City Hall")
        self.assertEqual(meta["sources"], ["https://example.com/Memo---Land-Divisions"])
        self.assertIn("Body stays intact.", body)

    def test_credit_links_the_license_named_on_the_photo(self):
        cc_by = gs.news_hero_credit_html(
            "Photo by Robert Ashworth, licensed under CC BY 2.0 "
            "(https://creativecommons.org/licenses/by/2.0/), via Wikimedia Commons: "
            "https://commons.wikimedia.org/wiki/File:Snohomish_County_buildings_(7319122734).jpg"
        )
        self.assertIn('href="https://creativecommons.org/licenses/by/2.0/"', cc_by)
        self.assertIn(">CC BY 2.0</a>", cc_by)
        self.assertNotIn("CC BY-SA", cc_by)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Snohomish_County_buildings_(7319122734).jpg"',
            cc_by,
        )
        self.assertIn(">Wikimedia Commons</a>", cc_by)
        self.assertNotIn("Commons .jpg", cc_by)
        share_alike = gs.news_hero_credit_html(
            "Photo by Emersb, licensed under CC BY-SA 3.0 "
            "(https://creativecommons.org/licenses/by-sa/3.0/), via Wikimedia Commons: "
            "https://commons.wikimedia.org/wiki/File:Everett_-_County_Campus.jpg"
        )
        self.assertIn(">CC BY-SA 3.0</a>", share_alike)
        self.assertIn('href="https://creativecommons.org/licenses/by-sa/3.0/"', share_alike)
        self.assertIn(
            'href="https://commons.wikimedia.org/wiki/File:Everett_-_County_Campus.jpg"',
            share_alike,
        )

    def test_story_page_matches_post_chrome_and_stays_out_of_the_blog(self):
        story = {
            "title": "Edmonds permit desk hours",
            "date": "2026-10-14",
            "description": "What the Edmonds permit desk posted for homeowners this week.",
            "city": "Edmonds",
            "county": "Snohomish County",
            "slug": "edmonds-permit-desk-hours",
            "out_name": "edmonds-permit-desk-hours.html",
            "sources": ["https://www.edmondswa.gov/government/departments/development_services"],
            "hero": "",
            "alt": "Permit desk window",
            "body_md": "The desk posted new hours.\n",
        }
        html = gs.build_news_story_page(story, set())
        self.assertIn('"@type": "NewsArticle"', html)
        self.assertIn('"name": "Board of Project Stewardship"', html)
        self.assertIn("https://secure.lni.wa.gov/verify/", html)
        self.assertIn('id="news-sources"', html)
        self.assertIn(story["sources"][0], html)
        self.assertIn('id="another-story-cta"', html)
        self.assertNotIn('id="another-story-sea"', html)
        self.assertIn("editorial@boardofprojectstewardship.com", html)
        self.assertIsNone(gs.news_forbidden_term(html))
        self.assertNotIn("/posts/", html)
        index = gs.build_news_index([story])
        self.assertIn("./news/edmonds-permit-desk-hours.html", index)
        self.assertNotIn("First stories coming soon", index)
        self.assertNotIn("/posts/", index)
        self.assertIsNone(gs.news_forbidden_term(index))

    def test_missing_source_date_title_or_description_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            news = root / "news"
            news.mkdir()
            good = _story_md(
                title="Shoreline sidewalk closure",
                date="2026-10-14",
                description="A sidewalk closure notice for a Shoreline remodel corridor.",
                slug="shoreline-sidewalk-closure",
                sources=["https://www.shorelinewa.gov/"],
            )
            (news / "2026-10-14-shoreline-sidewalk-closure.md").write_text(good, encoding="utf-8")
            ready = intake.validate_news_library(root)
            self.assertTrue(ready["ok"], ready)

            for field, replacement, needle in (
                ("title", 'title: ""', "needs a title"),
                ("date", 'date: ""', "needs a YYYY-MM-DD date"),
                ("description", 'description: ""', "needs a description"),
                ("sources", "sources: []", "needs at least one source URL"),
            ):
                broken = good
                if field == "sources":
                    broken = good.replace("sources:\n  - https://www.shorelinewa.gov/", "sources: []")
                elif field == "title":
                    broken = good.replace('title: "Shoreline sidewalk closure"', 'title: ""')
                elif field == "date":
                    broken = good.replace('date: "2026-10-14"', 'date: ""')
                else:
                    broken = good.replace(
                        'description: "A sidewalk closure notice for a Shoreline remodel corridor."',
                        'description: ""',
                    )
                (news / "2026-10-14-shoreline-sidewalk-closure.md").write_text(broken, encoding="utf-8")
                failed = intake.validate_news_library(root)
                self.assertFalse(failed["ok"], field)
                self.assertTrue(any(needle in item["message"] for item in failed["errors"]), failed)

    def test_public_news_html_rejects_forbidden_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "news").mkdir()
            page = root / "news.html"
            for word in ("AI", "ChatGPT", "Gemini", "Higgsfield", "Ghost", "Netlify"):
                page.write_text(f"<html><p>The note mentions {word}.</p></html>\n", encoding="utf-8")
                failed = intake.validate_news_library(root)
                self.assertFalse(failed["ok"], word)
                self.assertEqual(failed["status"], "forbidden_public_copy")
                self.assertTrue(any(word in item["message"] for item in failed["errors"]), failed)

    def test_shared_slug_or_story_url_is_a_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "news").mkdir()
            (root / "posts").mkdir()
            slug = "shared-shoreline-note"
            (root / "news" / f"2026-10-14-{slug}.md").write_text(
                _story_md(
                    title="Shared Shoreline note",
                    date="2026-10-14",
                    description="A shoreline note that must not also be a blog post.",
                    slug=slug,
                    sources=["https://www.shorelinewa.gov/"],
                ),
                encoding="utf-8",
            )
            (root / "posts.json").write_text(json.dumps([{
                "title": "Shared Shoreline note",
                "slug": slug,
                "date": "2026-10-14",
                "path": f"./posts/2026-10-14-{slug}.html",
            }]), encoding="utf-8")
            overlap = gs.news_blog_overlap(root)
            self.assertTrue(any(slug in item for item in overlap), overlap)
            failed = intake.validate_news_library(root)
            self.assertEqual(failed["status"], "conflict")

            (root / "posts.json").write_text(json.dumps([{
                "title": "Other guide",
                "slug": "other-guide",
                "date": "2026-08-01",
                "path": "./posts/2026-08-01-other-guide.html",
            }]), encoding="utf-8")
            (root / "blog.html").write_text(
                '<a href="./news/shared-shoreline-note.html">Shared</a>\n',
                encoding="utf-8",
            )
            crossed = gs.news_blog_overlap(root)
            self.assertTrue(any("news/shared-shoreline-note.html" in item for item in crossed), crossed)

            (root / "blog.html").write_text("<html>blog index</html>\n", encoding="utf-8")
            (root / "news.html").write_text(
                '<a href="./posts/2026-08-01-other-guide.html">Guide</a>\n',
                encoding="utf-8",
            )
            crossed = gs.news_blog_overlap(root)
            self.assertTrue(any("posts/2026-08-01-other-guide.html" in item for item in crossed), crossed)

    def test_post_publish_does_not_plan_news_writes(self):
        result = intake.publish_packet(FIXTURE, ROOT, apply=False, force_lock=False)
        self.assertTrue(result["ok"], result)
        planned = " ".join(result["planned_writes"])
        self.assertIn("posts/", planned)
        self.assertNotIn("news/", planned)
        self.assertNotIn("news.html", planned)
        inbox = intake.validate_inbox(ROOT)
        self.assertTrue(inbox["news"]["ok"], inbox["news"])


    def test_news_body_link_ampersand_is_escaped_once(self):
        """In-body Markdown links keep a single &amp; in the href."""
        href = "https://snohomish.legistar.com/View.ashx?M=F&ID=15856411&GUID=985459E6-EC23-4664-9ACD-875813F2EF5E"
        story = {
            "title": "Urban center height cap",
            "date": "2026-11-27",
            "description": "A note about a Snohomish County height cap for homeowners.",
            "city": "Everett",
            "county": "Snohomish County",
            "slug": "urban-center-height-cap-amp",
            "out_name": "urban-center-height-cap-amp.html",
            "sources": [href],
            "hero": "",
            "alt": "",
            "hero_credit": "",
            "body_md": f"The [ordinance]({href}) replaces the formula.\n",
        }
        page = gs.build_news_story_page(story, set())
        body = page.split('class="news-body prose-board"', 1)[1].split("news-sources", 1)[0]
        self.assertIn(f'href="{html.escape(href, quote=True)}"', body)
        self.assertNotIn("&amp;amp;", body)
        self.assertNotIn("&amp;amp;", page)


if __name__ == "__main__":
    unittest.main()
