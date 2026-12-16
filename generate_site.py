#!/usr/bin/env python3
"""Generate The Board of Project Stewardship multi-page static site.

Schema hygiene (fix #28): emit Organization, WebSite, ItemList, FAQPage,
Article, BreadcrumbList, ImageObject, and HowTo (steps must match visible
on-page steps; never invent totalTime/estimatedCost/prices). Never emit
NewsMediaOrganization, parentOrganization, or a WebSite
SearchAction (no on-site search URL — skip fix #21 until search exists).
The Board Organization graph is not a local-business listing. The restoration
ItemList may type the ranked firm as HomeAndConstructionBusiness.

The Board is an independent publisher of construction standards and contractor directories.
Pacific Pro Group appears only as Board directory #1 outbound, never as owner.

New content photos use the file name ``yyyy-mm-dd-<city>-<topic>-N.webp``
(city and topic in lowercase words, N starting at 1). Do not rename a photo
that is already published — indexed image URLs and srcsets stay on the
existing file name.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

SITE_DIR = Path(__file__).resolve().parent
WORKSPACE = SITE_DIR.parent
SITE_ORIGIN = "https://boardofprojectstewardship.com"
BASE_URL = SITE_ORIGIN + "/"
LNI_URL = "https://secure.lni.wa.gov/verify/"
YEAR = "2026"
AUTHOR = "Board of Project Stewardship Editorial"
# Prefer a committed on-domain hero (home-*.webp is not gitignored).
OG_DEFAULT_REL = "assets/images/home-hero.webp"
OG_DEFAULT = f"{SITE_ORIGIN}/{OG_DEFAULT_REL}"
OG_IMAGE_ALT = "Board of Project Stewardship"
BRAND_NAME = "Board of Project Stewardship"
TITLE_SUFFIX = f" | {BRAND_NAME}"
RSS_HREF = f"{SITE_ORIGIN}/blog/rss.xml"
GITHUB_ORG = "https://github.com/TheBoardofProjectStewardship"
GITHUB_REPO = "https://github.com/TheBoardofProjectStewardship/-The-Board-of-Project-Stewardship"
# sameAs only for profiles the Board actually controls. The GitHub organization
# profile belongs in this list. The GitHub source repo URL does not — it is the
# site source, not an organization profile.
BOARD_SAME_AS: list[str] = [
    "https://github.com/TheBoardofProjectStewardship",
    "https://boardofprojectstewardship.substack.com/",
    "https://medium.com/@editorial_35632",
    "https://app.qwoted.com/sources/board-of-project-stewardship",
    "https://issuu.com/boardofprojectstewardship",
]
EDITORIAL_EMAIL = "editorial@boardofprojectstewardship.com"
# Public geography. Edmonds stays a city hub and local example, not the Board's sole HQ.
GEO_KICKER = "Pacific Northwest · King & Snohomish · Seattle"
GEO_KICKER_HTML = "Pacific Northwest · King &amp; Snohomish · Seattle"
GEO_STANDARDS = "Pacific Northwest Standards"
GEO_FOOTPRINT = "the Pacific Northwest — King County, Snohomish County, and Seattle"
GEO_AREA = "King County, Snohomish County, and Seattle"
# Alex one-liner: independent publisher of standards/directories (no fake nonprofit/newsroom claims).
BOARD_ONE_LINER = (
    "The Board of Project Stewardship publishes construction standards and contractor "
    f"directories for {GEO_FOOTPRINT} — shortlists firms homeowners can hire with confidence."
)
HOME_TITLE = f"Seattle & Edmonds Remodel Guides{TITLE_SUFFIX}"
HOME_DESCRIPTION = (
    "Free address feasibility reports, a 3D build walkthrough and contractor directories "
    "for Seattle, Edmonds and King and Snohomish County remodels."
)
# Search-console verification. Codes arrive later — do not invent them.
# Uncomment and paste both values when Alex supplies them:
# GOOGLE_SITE_VERIFICATION = ""  # <meta name="google-site-verification" content="...">
# BING_SITE_VERIFICATION = ""    # <meta name="msvalidate.01" content="...">
GOOGLE_SITE_VERIFICATION = ""
BING_SITE_VERIFICATION = ""

# Directory page -> hero image (relative to site root)
DIR_HERO_IMAGES = {
    "about": ("assets/images/home-hero.webp", "Home exterior in Puget Sound"),
    "additions": ("assets/images/dir-additions-hero.webp", "Home with a second-story addition in Puget Sound"),
    "kitchen": ("assets/images/dir-kitchen-hero.webp", "Remodeled kitchen with an island in Puget Sound"),
    "bathrooms": ("assets/images/dir-bathrooms-hero.webp", "Walk-in shower in a Puget Sound bathroom remodel"),
    "custom-homes": ("assets/images/dir-custom-homes-hero.webp", "Custom home exterior among evergreens in Puget Sound"),
    "edmonds": ("assets/images/dir-edmonds-custom-hero.webp", "Custom home on a hillside in Edmonds"),
    "blog": ("assets/images/blog-featured.webp", "Blueprints on a desk for a Puget Sound remodel guide"),
    "story": ("assets/images/another-story-banner.webp", "Before-and-after second-story concept in Puget Sound"),
    "restoration": (
        "assets/images/restoration-water-drying.webp",
        "Air movers and a dehumidifier drying a hardwood floor in Puget Sound",
    ),
}

# Category -> optional post hero fallback (directory heroes)
CATEGORY_HERO_FALLBACK = {
    "Bathrooms": "assets/images/dir-bathrooms-hero.webp",
    "Kitchen": "assets/images/dir-kitchen-hero.webp",
    "Additions": "assets/images/dir-additions-hero.webp",
    "Guides": "assets/images/blog-featured.webp",
    "Hiring Guides": "assets/images/blog-featured.webp",
    "Permits": "assets/images/blog-featured.webp",
}

# Optional per-post hero files under assets/images/posts/ (stem match helpers)
POST_HERO_ALIASES = {
    "bathroom-remodel-magnolia-wa": "bath-magnolia-hero.webp",
    "bathroom-remodel-edmonds-wa": "bath-edmonds-hero.webp",
    "siding-replacement-edmonds-coastal-wa": "2026-09-22-edmonds-siding-1.webp",
}

# Per-post hero pins (path plus optional alt). Regeneration must keep these
# stills so a later post cannot inherit an older post's photo.
POST_HERO_PINS_PATH = SITE_DIR / "state/bops/blog-upgrade/post-heroes.json"
USED_PHOTO_URLS_PATH = SITE_DIR / "state/bops/blog-upgrade/media-rotation.json"


def load_post_hero_pins() -> dict:
    """Slug -> {path, alt?}. Missing file means no pins."""
    if not POST_HERO_PINS_PATH.is_file():
        return {}
    try:
        data = json.loads(POST_HERO_PINS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def load_used_photo_urls() -> set[str]:
    """Paths already used on posts. Future hero guesses must not reuse them."""
    if not USED_PHOTO_URLS_PATH.is_file():
        return set()
    try:
        data = json.loads(USED_PHOTO_URLS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return set()
    urls = data.get("used_photo_urls") or []
    return {url for url in urls if isinstance(url, str)}

PPG = {
    "name": "Pacific Pro Group",
    "url": "https://pacificprogroup.com/",
    "phone": "(206) 446-5656",
    "phone_tel": "+12064465656",
    "city": "Edmonds, WA",
    "license": "PACIFPG765OF",
    "rating": "4.9",
    "reviews": "190",
    "trustindex": "https://www.trustindex.io/reviews/pacificprogroup.com",
    "trustindex_as_of": "2026-09",
    "process_pdf": "https://pacificprogroup.com/wp-content/uploads/2025/12/Pacific-Pro-Group-Process.pdf",
    "note": "Edmonds-based firm specializing in residential home additions and remodels for the North Sound.",
}

TRADES = [
    ("plumber", "Plumber / Plumbing", "fa-faucet", "Licensed plumbers for residential service, remodels, and new work."),
    ("electrician", "Electrician / Electrical", "fa-bolt", "Panel upgrades, rewires, EV chargers, and remodel electrical."),
    ("hvac", "HVAC", "fa-temperature-half", "Heating, cooling, and heat-pump specialists for King County, Snohomish County, and Seattle."),
    ("framing", "Framing / Carpentry", "fa-hammer", "Structural framing and carpentry for additions and remodels."),
    ("tile", "Tile", "fa-border-all", "Tile and stone setters for kitchens, baths, and floors."),
    ("siding", "Siding", "fa-house", "Exterior siding, Hardie, and coastal-ready cladding."),
    ("roofing", "Roofing", "fa-house-chimney", "Roof replacement and repair for King County, Snohomish County, and Seattle."),
    ("concrete", "Concrete / Foundation", "fa-cube", "Foundations, slabs, flatwork, and structural concrete."),
    ("drywall", "Drywall", "fa-square", "Hang, tape, and Level 4–5 finish for remodel interiors."),
    ("painting", "Painting", "fa-paint-roller", "Interior and exterior painting with coastal prep know-how."),
    ("flooring", "Flooring", "fa-layer-group", "Hardwood, LVP, laminate, carpet, and refinishing."),
    ("windows", "Windows & Doors", "fa-door-open", "Replacement windows, patio doors, and entry systems."),
    ("insulation", "Insulation", "fa-snowflake", "Attic, crawlspace, spray foam, and air sealing."),
    ("excavation", "Excavation / Site Work", "fa-truck-monster", "Site prep, grading, drainage, and foundation digs."),
]

# One-sentence answers shown at the top of selected trade directories (hub pages only).
TRADE_TOP_ANSWERS = {
    "insulation": (
        " This Board of Project Stewardship directory is an editorial shortlist of insulation contractors for King County, "
        "Snohomish County, and Seattle; re-verify the legal business name of each firm at WA L&amp;I Verify before any deposit."
    ),
    "plumber": (
        " This Board of Project Stewardship directory is an editorial shortlist of plumbers for King County, "
        "Snohomish County, and Seattle; re-verify the legal business name of each firm at WA L&amp;I Verify before any deposit."
    ),
}

TRADE_NOTE_CLS = 'text-slate-300 font-light max-w-3xl leading-relaxed mt-3'
TRADE_INBOUND_TOP = {
    "plumber": ['Piping inside the building is plumbing; <a href="./posts/2026-12-14-side-sewer-replacement-ballard-seattle-wa.html" class="text-secondary hover:underline">side sewer replacement in Ballard</a> is the owner’s line out to the public main.'],
    "insulation": ['For a city walkthrough, <a href="./posts/2026-12-13-attic-insulation-air-sealing-mukilteo-wa.html" class="text-secondary hover:underline">attic insulation and air sealing in Mukilteo</a> covers hatches, ventilation baffles, and what to do if the attic has vermiculite.'],
}
TRADE_INBOUND_BODY = {
    "plumber": ['A tank swap is still inspected work; <a href="./posts/2026-12-12-water-heater-replacement-mill-creek-wa.html" class="text-secondary hover:underline">water heater replacement in Mill Creek</a> lists the relief valve, expansion tank, and seismic straps inspectors look for.'],
    "excavation": ['An open trench in the yard or planting strip is one way to do <a href="./posts/2026-12-14-side-sewer-replacement-ballard-seattle-wa.html" class="text-secondary hover:underline">side sewer replacement in Ballard</a>; the street cut is a separate right-of-way permit.'],
    "insulation": ['Once a garage is heated, the energy code treats it as an addition; <a href="./posts/2026-12-11-garage-conversion-edmonds-wa.html" class="text-secondary hover:underline">garage conversion in Edmonds</a> covers the slab, walls, and the old door opening.'],
    "hvac": ['Drafts at the ceiling usually start with air leaks; <a href="./posts/2026-12-13-attic-insulation-air-sealing-mukilteo-wa.html" class="text-secondary hover:underline">attic insulation and air sealing in Mukilteo</a> says to seal those leaks before adding insulation.', 'Existing homes may replace a tank like for like; <a href="./posts/2026-12-12-water-heater-replacement-mill-creek-wa.html" class="text-secondary hover:underline">water heater replacement in Mill Creek</a> explains when a heat pump water heater is the other option.'],
    "electrician": ['Mill Creek does not issue its own electrical permits; <a href="./posts/2026-12-12-water-heater-replacement-mill-creek-wa.html" class="text-secondary hover:underline">water heater replacement in Mill Creek</a> pairs the L&I electrical permit with the City plumbing permit.'],
}

TRADE_HEADING_MAP = {
    "plumber": "1. Plumber",
    "electrician": "2. Electrician",
    "hvac": "3. HVAC",
    "framing": "4. Framing",
    "tile": "5. Tile",
    "siding": "6. Siding",
    "roofing": "7. Roofing",
    "concrete": "8. Concrete",
    "drywall": "9. Drywall",
    "painting": "10. Painting",
    "flooring": "11. Flooring",
    "windows": "12. Windows",
    "insulation": "13. Insulation",
    "excavation": "14. Excavation",
}

# Reused on-disk stills for trade specialty pages (free-first; no new Higgsfield).
# Each item: (rel, alt, caption, href, link_label) — strip images link to Board hubs.
TRADE_PHOTO_STRIPS: dict[str, list[tuple[str, str, str, str, str]]] = {
    "plumber": [
        (
            "assets/images/posts/2026-08-31-magnolia-plumbing-1.webp",
            "Plumbing rough-in for a Pacific Northwest bath remodel",
            "Rough-in context (illustrative)",
            "./bathrooms.html",
            "Bathroom remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-31-magnolia-plumbing-2.webp",
            "Fixture layout planning for a residential plumbing remodel",
            "Fixture planning (illustrative)",
            "./kitchen.html",
            "Kitchen remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-31-magnolia-plumbing-3.webp",
            "Finished bath plumbing details after a careful remodel",
            "Finish details (illustrative)",
            "./bathrooms.html",
            "Bathroom remodelers directory",
        ),
    ],
    "electrician": [
        (
            "assets/images/posts/2026-08-10-electrical-bath-1.webp",
            "Electrical rough-in during a bathroom remodel",
            "Bath electrical rough-in (illustrative)",
            "./bathrooms.html",
            "Bathroom remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-10-electrical-bath-2.webp",
            "Lighting and receptacle planning for a remodel electrical scope",
            "Device layout (illustrative)",
            "./kitchen.html",
            "Kitchen remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-10-electrical-bath-3.webp",
            "Finished electrical details in a remodeled bath",
            "Finish electrical (illustrative)",
            "./learn.html",
            "Learn hub",
        ),
    ],
    "hvac": [
        (
            "assets/images/posts/2026-08-17-heated-floors-1.webp",
            "Radiant floor tubing staged before finish flooring",
            "Radiant layout (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
        (
            "assets/images/posts/2026-08-17-heated-floors-2.webp",
            "Mechanical coordination space in a Pacific Northwest remodel",
            "Mechanical coordination (illustrative)",
            "./learn.html",
            "Learn hub",
        ),
        (
            "assets/images/posts/2026-08-17-heated-floors-3.webp",
            "Finished floor over a conditioned radiant assembly",
            "Comfort finish (illustrative)",
            "./locations.html",
            "Locations hub",
        ),
    ],
    "framing": [
        (
            "assets/images/posts/2026-08-20-bothell-addition-1.webp",
            "Framing for a Pacific Northwest home addition",
            "Addition framing (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
        (
            "assets/images/posts/2026-08-12-edmonds-addition-permit-1.webp",
            "Structural opening and framing coordination on an addition",
            "Structural openings (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
        (
            "assets/images/posts/2026-08-24-shoreline-addition-2.webp",
            "Framed addition volume under coastal Pacific Northwest light",
            "Framed volume (illustrative)",
            "./locations.html",
            "Locations hub",
        ),
    ],
    "tile": [
        (
            "assets/images/posts/2026-09-01-tile-edmonds-1.webp",
            "Tile layout for an Edmonds-area bath remodel",
            "Tile layout (illustrative)",
            "./bathrooms.html",
            "Bathroom remodelers directory",
        ),
        (
            "assets/images/posts/2026-09-01-tile-edmonds-2.webp",
            "Shower tile work with careful waterproofing substrate",
            "Shower tile (illustrative)",
            "./bathrooms.html",
            "Bathroom remodelers directory",
        ),
        (
            "assets/images/posts/2026-09-01-tile-edmonds-3.webp",
            "Finished tile surfaces in a Pacific Northwest remodel",
            "Finished tile (illustrative)",
            "./kitchen.html",
            "Kitchen remodelers directory",
        ),
    ],
    "siding": [
        (
            "assets/images/posts/2026-09-22-edmonds-siding-1.webp",
            "Coastal Edmonds home staged for siding replacement",
            "Coastal siding context (illustrative)",
            "./locations.html",
            "Locations hub",
        ),
        (
            "assets/images/posts/2026-09-22-edmonds-siding-2.webp",
            "Weather-resistive barrier and siding underlayment detail",
            "WRB / cladding prep (illustrative)",
            "./learn.html",
            "Learn hub",
        ),
        (
            "assets/images/posts/2026-09-22-edmonds-siding-3.webp",
            "Finished fiber-cement siding on a coastal Washington home",
            "Finished cladding (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
    ],
    "roofing": [
        (
            "assets/images/posts/2026-09-21-edmonds-roof-1.webp",
            "Coastal Edmonds home staged for roof replacement",
            "Roof replacement context (illustrative)",
            "./locations.html",
            "Locations hub",
        ),
        (
            "assets/images/posts/2026-09-21-edmonds-roof-2.webp",
            "Roof deck with underlayment and drip-edge detail",
            "Underlayment detail (illustrative)",
            "./learn.html",
            "Learn hub",
        ),
        (
            "assets/images/posts/2026-09-21-edmonds-roof-3.webp",
            "Finished architectural shingle roof on a coastal home",
            "Finished roof (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
    ],
    "concrete": [
        (
            "assets/images/posts/2026-08-12-edmonds-addition-permit-2.webp",
            "Foundation and site work context for an Edmonds addition",
            "Foundation context (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
        (
            "assets/images/posts/2026-08-12-edmonds-addition-permit-3.webp",
            "Concrete and structural interface on a residential addition",
            "Structural interface (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
        (
            "assets/images/posts/2026-08-24-shoreline-addition-1.webp",
            "Addition massing where foundation work sets the envelope",
            "Envelope from foundation (illustrative)",
            "./locations.html",
            "Locations hub",
        ),
    ],
    "drywall": [
        (
            "assets/images/posts/2026-08-18-waterproofing-1.webp",
            "Wall substrate prep before finish drywall in a wet area",
            "Substrate prep (illustrative)",
            "./bathrooms.html",
            "Bathroom remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-18-waterproofing-2.webp",
            "Interior remodel walls ready for tape and finish levels",
            "Interior walls (illustrative)",
            "./kitchen.html",
            "Kitchen remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-18-waterproofing-3.webp",
            "Smooth wall finish ahead of paint in a Pacific Northwest remodel",
            "Finish level (illustrative)",
            "./learn.html",
            "Learn hub",
        ),
    ],
    "painting": [
        (
            "assets/images/posts/2026-08-19-eastside-coastal-1.webp",
            "Pacific Northwest exterior ready for paint and coastal prep",
            "Exterior paint context (illustrative)",
            "./locations.html",
            "Locations hub",
        ),
        (
            "assets/images/posts/2026-08-19-eastside-coastal-2.webp",
            "Trim and siding surfaces staged for finish paint",
            "Trim and cladding (illustrative)",
            "./learn.html",
            "Learn hub",
        ),
        (
            "assets/images/posts/2026-08-11-hire-design-build-6.webp",
            "Finished interior surfaces after remodel painting",
            "Interior finish (illustrative)",
            "./kitchen.html",
            "Kitchen remodelers directory",
        ),
    ],
    "flooring": [
        (
            "assets/images/posts/2026-08-17-heated-floors-1.webp",
            "Floor assembly staged before finish flooring",
            "Floor assembly (illustrative)",
            "./kitchen.html",
            "Kitchen remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-17-heated-floors-2.webp",
            "Underlayment and radiant coordination for finish floors",
            "Underlayment coordination (illustrative)",
            "./bathrooms.html",
            "Bathroom remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-17-heated-floors-3.webp",
            "Finished floor surface in a Pacific Northwest remodel",
            "Finished flooring (illustrative)",
            "./learn.html",
            "Learn hub",
        ),
    ],
    "windows": [
        (
            "assets/images/posts/2026-09-20-edmonds-windows-1.webp",
            "Coastal Edmonds home staged for window replacement",
            "Window replacement context (illustrative)",
            "./locations.html",
            "Locations hub",
        ),
        (
            "assets/images/posts/2026-09-20-edmonds-windows-2.webp",
            "Window rough opening with weather-resistive barrier and flashing",
            "Flashing detail (illustrative)",
            "./learn.html",
            "Learn hub",
        ),
        (
            "assets/images/posts/2026-09-20-edmonds-windows-3.webp",
            "Newly installed windows with clean exterior trim",
            "Installed windows (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
    ],
    "insulation": [
        (
            "assets/images/posts/2026-08-08-weatherproof-first-1.webp",
            "Weatherproofing and insulation coordination on a PNW shell",
            "Shell coordination (illustrative)",
            "./learn.html",
            "Learn hub",
        ),
        (
            "assets/images/posts/2026-08-30-coastal-moisture-1.webp",
            "Coastal moisture control layers relevant to insulation choices",
            "Moisture control (illustrative)",
            "./locations.html",
            "Locations hub",
        ),
        (
            "assets/images/posts/2026-08-08-weatherproof-first-3.webp",
            "Insulated wall assembly before interior finishes",
            "Insulated assembly (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
    ],
    "excavation": [
        (
            "assets/images/posts/2026-08-12-edmonds-addition-permit-1.webp",
            "Site and dig context ahead of an Edmonds home addition",
            "Site / dig context (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
        (
            "assets/images/posts/2026-08-12-edmonds-addition-permit-2.webp",
            "Grading and foundation interface for residential site work",
            "Grading interface (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
        (
            "assets/images/posts/2026-08-24-shoreline-addition-3.webp",
            "Addition footprint where excavation sets drainage and pad",
            "Footprint from site work (illustrative)",
            "./locations.html",
            "Locations hub",
        ),
    ],
}




def _drop_illustrative_lead(text: str) -> str:
    """Drop a leading Illustrative: or Illustrative word. Capitalize the new first letter."""
    raw = re.sub(r"\s+", " ", (text or "").strip())
    lowered = raw.lower()
    if lowered.startswith("illustrative:"):
        rest = raw.split(":", 1)[1].strip()
    elif lowered.startswith("illustrative"):
        rest = raw.split(" ", 1)[1].strip() if " " in raw else ""
        rest = rest.lstrip(":").strip()
    else:
        return raw
    if rest[:1].isalpha() and rest[:1].islower():
        rest = rest[:1].upper() + rest[1:]
    return rest


def illustrative_alt(custom: str, category: str) -> str:
    """Alt for a generated still. Never the post title."""
    text = _drop_illustrative_lead(custom)
    if text:
        return text
    subject = re.sub(r"\s+", " ", (category or "remodel").strip()) or "remodel"
    if subject.lower() in {"guides", "guide", "blog", "post"}:
        subject = "remodel"
    article = "an" if subject[:1].lower() in "aeiou" else "a"
    sentence = f"Editorial still for {article} {subject} guide"
    return sentence


def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def clamp_title(title: str, limit: int = 60) -> str:
    """Keep the full headline, including the city. Never chop the Board name.

    Prefer ``headline | Board of Project Stewardship`` when it fits. When it
    does not, drop that suffix before cutting any headline words. A city name
    and the rest of the post or story title are kept whole, even when the
    headline itself is longer than ``limit``.
    """
    title = re.sub(r"\s+", " ", (title or "").strip())
    if len(title) <= limit:
        return title
    if title.endswith(TITLE_SUFFIX):
        left = title[: -len(TITLE_SUFFIX)].rstrip()
        if not left:
            return BRAND_NAME
        return left
    return title


def published_meta_len(text: str) -> int:
    """Bytes in the escaped meta attribute. Crawlers measure the source, including entities."""
    return len(html.escape(text or "", quote=True).encode("utf-8"))


_META_DANGLING = re.compile(
    r"(?:\s+(?:of|and|the|a|an|for|to|from|with|in|on|or|&|how|that|its|before|instead|vs|versus))+$",
    re.I,
)


def _meta_balanced(text: str) -> bool:
    return (
        text.count("(") == text.count(")")
        and text.count("[") == text.count("]")
        and text.count("“") == text.count("”")
    )


def clamp_description(desc: str, limit: int = 160) -> str:
    """Keep the published meta description at or under 160 source bytes.

    Apostrophes become ``&#x27;`` and an em dash is three UTF-8 bytes, so a
    160-character string can still publish long. Prefer a complete sentence.
    If the first sentence itself is too long, end at the last semicolon or
    dash that still fits. Otherwise cut on word boundaries.
    """
    desc = re.sub(r"\s+", " ", (desc or "").strip())
    if published_meta_len(desc) <= limit:
        return desc
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])", desc)
    kept: list[str] = []
    for sentence in sentences:
        trial = " ".join(kept + [sentence]).strip()
        if published_meta_len(trial) <= limit and trial.rstrip().endswith((".", "!", "?")):
            kept.append(sentence)
        else:
            break
    if kept:
        return " ".join(kept).strip()
    best = ""
    for match in re.finditer(r"[.!?]\s+|;\s+| — | – ", desc):
        mark = desc[match.start()]
        if mark in ".!?":
            # "Oct. 5" is not the end of a sentence.
            before = desc[: match.start()].rstrip()
            token = before.split(" ")[-1] if before else ""
            if mark == "." and token.lower().rstrip(".") in {
                "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept",
                "oct", "nov", "dec", "mr", "mrs", "ms", "dr", "jr", "sr", "st",
                "ave", "gov", "sen", "rep", "no", "fig", "gen", "mt", "ft",
                "inc", "ltd", "co", "prof", "vs", "approx",
            }:
                continue
            prefix = desc[: match.start() + 1].strip()
        else:
            prefix = desc[: match.start()].rstrip(" ,;:—–-")
            prefix = _META_DANGLING.sub("", prefix).rstrip(" ,;:—–-")
            if not prefix:
                continue
            prefix += "."
        if not _meta_balanced(prefix):
            continue
        if published_meta_len(prefix) <= limit and len(prefix) > len(best):
            best = prefix
    if len(best) >= 40:
        return best
    words = desc.split(" ")
    while words and published_meta_len(" ".join(words).rstrip(" .,;:—–-")) > limit:
        words.pop()
    cut = " ".join(words).rstrip(" .,;:—–-")
    cut = _META_DANGLING.sub("", cut).rstrip(" .,;:—–-")
    return cut if cut else desc[:limit]


def replace_published_descriptions(html_text: str, description: str) -> str:
    """Rewrite description, Open Graph, and Twitter meta tags to the clamped copy."""
    description = clamp_description(description)
    escaped = esc(description)

    def repl(match: re.Match) -> str:
        return f'{match.group(1)}{escaped}"'

    return re.sub(
        r'(<meta\b[^>]*\b(?:name="description"|property="og:description"|name="twitter:description")[^>]*\bcontent=")([^"]*)"',
        repl,
        html_text,
        flags=re.I,
    )


def iso_datetime(date_s: str) -> str:
    """ISO-8601 datetime from YYYY-MM-DD (Pacific calendar date)."""
    date_s = (date_s or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", date_s):
        today = datetime.now().strftime("%Y-%m-%d")
        if date_s > today:
            date_s = today
        return f"{date_s}T08:00:00-07:00"
    return date_s


def rss_pubdate(date_s: str) -> str:
    try:
        dt = datetime.strptime(date_s, "%Y-%m-%d")
        return dt.strftime("%a, %d %b %Y 08:00:00 -0700")
    except ValueError:
        return datetime.now().strftime("%a, %d %b %Y 08:00:00 -0700")


RESEARCH_DIR = SITE_DIR / "data" / "research"


def resolve_research_file(name: str) -> Path | None:
    """Directory research is vendored in data/research so a clean checkout can rebuild.

    Older checkouts may still have the files beside the repo; those paths stay as
    fallbacks. A missing file is a build error (see load_rank_list), not a silent
    HTML scrape.
    """
    extra = os.environ.get("BOPS_RESEARCH_DIR", "").strip()
    candidates = [
        RESEARCH_DIR / name,
        SITE_DIR / name,
        WORKSPACE / name,
        Path(extra) / name if extra else None,
    ]
    seen: set[Path] = set()
    for p in candidates:
        if not p:
            continue
        try:
            key = p.resolve()
        except OSError:
            key = p
        if key in seen:
            continue
        seen.add(key)
        if p.is_file():
            return p
    return None


def parse_firms_from_html(path: Path, skip_rank_1: bool = False) -> list[dict]:
    """Recover ranked firms from a previously generated directory page."""
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    firms: list[dict] = []
    edmonds_blocks = re.findall(
        r'<article class="edmonds-firm[^"]*"([^>]*)>(.*?)</article>',
        text,
        flags=re.S,
    )
    generic_blocks: list[tuple[str, str]] = []
    if edmonds_blocks:
        blocks = edmonds_blocks
    else:
        generic_blocks = re.findall(
            r'(<article class="bg-charcoal border border-white/5[^"]*card-hover">)(.*?)</article>',
            text,
            flags=re.S,
        )
        blocks = [("", body) for _, body in generic_blocks]

    for attrs, block in blocks:
        rank_m = re.search(r'data-rank="(\d+)"', attrs) or re.search(
            r'class="rank-badge[^"]*"[^>]*>(\d+)<', block
        )
        if not rank_m:
            continue
        rank = int(rank_m.group(1))
        if skip_rank_1 and rank == 1:
            continue
        name_m = re.search(
            r'<h3 class="text-lg font-bold text-white tracking-tight">([^<]+)</h3>',
            block,
        )
        if not name_m:
            continue
        name = html.unescape(name_m.group(1)).strip()
        if name == PPG["name"] and skip_rank_1:
            continue
        city = ""
        phone = ""
        specialty = ""
        loc = ""
        loc_m = re.search(
            r'fa-map-marker-alt[^>]*>.*?</i>(.*?)</p>',
            block,
            flags=re.S,
        )
        if loc_m:
            loc = re.sub(r"<[^>]+>", "", loc_m.group(1))
            loc = html.unescape(loc).replace("\xa0", " ")
            loc = re.sub(r"\s+", " ", loc).strip()
            if " · " in loc:
                city, rest = [p.strip() for p in loc.split(" · ", 1)]
                if re.search(r"\d", rest):
                    phone = rest
                else:
                    specialty = rest
            else:
                city = loc
        tel_m = re.search(r'href="tel:[^"]+"[^>]*>([^<]+)</a>', block)
        if tel_m:
            phone = html.unescape(tel_m.group(1)).strip()
        note_m = re.search(
            r'<p class="text-sm text-slate-400 font-light leading-relaxed">([^<]*)</p>',
            block,
        )
        note = html.unescape(note_m.group(1)).strip() if note_m else ""
        web_m = re.search(r'<a href="(https?://[^"]+)"[^>]*>Website', block)
        website = web_m.group(1) if web_m else ""
        cat_m = re.search(r'data-category="([^"]+)"', attrs)
        firms.append({
            "rank": rank,
            "name": name,
            "website": website,
            "city": city,
            "phone": phone,
            "note": note,
            "specialty": specialty,
            "category": cat_m.group(1) if cat_m else "",
            "confidence": "",
        })
    firms.sort(key=lambda f: f["rank"])
    return firms


def load_rank_list(
    research_name: str,
    html_name: str,
    parser,
    skip_rank_1: bool = False,
) -> list[dict]:
    path = resolve_research_file(research_name)
    if not path:
        raise SystemExit(
            f"Missing directory research file {research_name}. "
            f"Expected {RESEARCH_DIR / research_name}."
        )
    parsed = parser(path)
    if not parsed:
        raise SystemExit(f"Research file {path} parsed to zero firms ({html_name}).")
    if skip_rank_1:
        parsed = [
            f for f in parsed
            if f.get("rank") != 1 and f.get("name") != PPG["name"]
        ]
    return parsed


def strip_md(s: str) -> str:
    s = s or ""
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"\*(.+?)\*", r"\1", s)
    return s


def phone_tel(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        return f"+1{digits}"
    if len(digits) == 11 and digits.startswith("1"):
        return f"+{digits}"
    return ""


def split_table_row(line: str) -> list[str]:
    line = line.strip()
    if not line.startswith("|"):
        return []
    parts = [p.strip() for p in line.strip("|").split("|")]
    return parts


def is_separator(cells: list[str]) -> bool:
    if not cells:
        return False
    return all(re.match(r"^:?-+:?$", c.replace(" ", "")) for c in cells if c)


def parse_md_tables(text: str) -> list[dict]:
    """Return list of {headers, rows} for each markdown table."""
    lines = text.splitlines()
    tables: list[dict] = []
    i = 0
    while i < len(lines):
        cells = split_table_row(lines[i])
        if cells and i + 1 < len(lines):
            sep = split_table_row(lines[i + 1])
            if is_separator(sep) and len(sep) == len(cells):
                headers = cells
                rows = []
                j = i + 2
                while j < len(lines):
                    r = split_table_row(lines[j])
                    if not r or len(r) != len(headers):
                        break
                    rows.append(dict(zip(headers, r)))
                    j += 1
                tables.append({"headers": headers, "rows": rows})
                i = j
                continue
        i += 1
    return tables


def section_after_heading(text: str, heading_substr: str) -> str:
    lines = text.splitlines()
    start = None
    for idx, line in enumerate(lines):
        if line.startswith("## ") and heading_substr.lower() in line.lower():
            start = idx + 1
            break
    if start is None:
        return ""
    out = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        out.append(line)
    return "\n".join(out)


def parse_rank_table(section: str) -> list[dict]:
    tables = parse_md_tables(section)
    if not tables:
        return []
    # Prefer table that has Rank + Name
    for t in tables:
        headers = [h.lower() for h in t["headers"]]
        if "rank" in headers and any("name" in h for h in headers):
            firms = []
            for row in t["rows"]:
                rank_s = row.get("Rank", "").strip()
                if not rank_s.isdigit():
                    continue
                name = row.get("Name", "").strip()
                website = row.get("Website", "").strip()
                city = row.get("City", row.get("City / area", "")).strip()
                phone = row.get("Phone", "").strip()
                note = row.get("1-line note", row.get("Short note", "")).strip()
                conf = row.get("Confidence", "").strip()
                if not name:
                    continue
                # Skip unverifiable placeholders
                if website.lower().startswith("search") or website == "—":
                    website = ""
                # Prefer first bare http(s) URL if research notes append parentheticals
                murl = re.search(r"https?://[^\s)]+", website)
                if murl:
                    website = murl.group(0).rstrip(".,;")
                if phone in ("—", "-", "(see site)", "(see site; often 360 area)"):
                    phone = ""
                if phone.lower().startswith("(see") or phone.startswith("—") or phone.startswith("-"):
                    phone = ""
                # Drop non-dialable research notes (web form / community sales via site / emails)
                digits = re.sub(r"\D", "", phone)
                if phone and len(digits) < 10:
                    phone = ""
                if phone and any(tok in phone.lower() for tok in ("web form", "via site", "via lennar", "via drhorton", "concierge@", "@")):
                    phone = ""
                firms.append({
                    "rank": int(rank_s),
                    "name": re.sub(r"\s+", " ", name),
                    "website": website,
                    "city": city,
                    "phone": phone,
                    "note": note,
                    "confidence": conf,
                })
            return firms
    return []


def parse_additions_top30(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    # Vendored snapshot is a markdown table. The older heading format still works.
    if "### " not in text:
        table_firms = parse_rank_table(text)
        if table_firms:
            return table_firms
    firms = []
    blocks = re.split(r"\n###\s+", text)
    for block in blocks[1:]:
        m = re.match(r"(\d+)\.\s+(.+?)\s+—\s+\*\*(\w+)\*\*", block)
        if not m:
            continue
        rank = int(m.group(1))
        name = m.group(2).strip()
        conf = m.group(3).strip()
        city = ""
        website = ""
        phone = ""
        note = ""
        for line in block.splitlines():
            if "**City/HQ:**" in line:
                city = line.split("**City/HQ:**", 1)[1].strip()
            elif "**Website:**" in line:
                website = line.split("**Website:**", 1)[1].strip()
            elif "**Phone:**" in line:
                phone = line.split("**Phone:**", 1)[1].strip()
                # Take first phone if multiple notes
                phone = re.split(r"\s+\(|;|—", phone)[0].strip()
                if not re.search(r"\d", phone):
                    phone = ""
            elif "**Why they belong:**" in line:
                note = line.split("**Why they belong:**", 1)[1].strip()
        firms.append({
            "rank": rank,
            "name": name,
            "website": website,
            "city": city,
            "phone": phone,
            "note": note,
            "confidence": conf,
        })
    firms.sort(key=lambda f: f["rank"])
    return firms


def parse_kitchen_bath(path: Path) -> tuple[list[dict], list[dict]]:
    text = path.read_text(encoding="utf-8")
    kitchen = parse_rank_table(section_after_heading(text, "Kitchen remodel"))
    bath = parse_rank_table(section_after_heading(text, "Bathroom remodel"))
    return kitchen, bath


def parse_custom_commercial_spec(path: Path) -> tuple[list[dict], list[dict], list[dict]]:
    """Parse custom homes (ranks 2–15), commercial (1–15), and spec homes (1–14)."""
    text = path.read_text(encoding="utf-8")
    custom = parse_rank_table(section_after_heading(text, "Custom Homes"))
    commercial = parse_rank_table(section_after_heading(text, "Commercial — ranks"))
    # Fallback if em-dash / hyphen variants differ
    if not commercial:
        commercial = parse_rank_table(section_after_heading(text, "Commercial"))
    spec = parse_rank_table(section_after_heading(text, "Spec Homes — ranks"))
    if not spec:
        spec = parse_rank_table(section_after_heading(text, "Spec Homes"))
    return custom, commercial, spec



def parse_edmonds_custom(path: Path) -> list[dict]:
    """Parse Edmonds custom homes Top 30 research (includes PPG at rank 1)."""
    text = path.read_text(encoding="utf-8")
    tables = parse_md_tables(text)
    firms: list[dict] = []
    for t in tables:
        headers = [h.lower() for h in t["headers"]]
        if "rank" not in headers or not any("name" in h for h in headers):
            continue
        for row in t["rows"]:
            rank_s = row.get("Rank", "").strip()
            if not rank_s.isdigit():
                continue
            name = row.get("Name", "").strip()
            if not name:
                continue
            website = row.get("Website", "").strip()
            if website in ("—", "-", "") or website.lower().startswith("search"):
                website = ""
            murl = re.search(r"https?://[^\s)]+", website)
            if murl:
                website = murl.group(0).rstrip(".,;")
            category = (row.get("Category", "") or "traditional").strip().lower()
            specialty = row.get("Specialty", "").strip()
            city = row.get("City", "Edmonds").strip() or "Edmonds"
            note = row.get("Notes", row.get("1-line note", "")).strip()
            firms.append({
                "rank": int(rank_s),
                "name": re.sub(r"\s+", " ", name),
                "website": website,
                "city": city if "," in city or city.endswith(" WA") else f"{city}, WA",
                "phone": "",
                "note": note or specialty,
                "category": category,
                "specialty": specialty,
            })
        if firms:
            break
    firms.sort(key=lambda f: f["rank"])
    return firms


def _trade_skip_row(firm: dict) -> bool:
    """Drop researcher leftovers. Do not invent a license reason to drop a named firm."""
    note = firm.get("note") or ""
    conf = firm.get("confidence") or ""
    if re.search(r"\bLOW\b", conf):
        return True
    if re.search(r"verify\b.{0,80}\bbefore listing", note, re.I):
        return True
    return False


def _trade_non_firm(firm: dict) -> bool:
    """Category rows and 'source' fillers are not a single ranked firm."""
    name = firm.get("name") or ""
    note = (firm.get("note") or "").lower()
    if " / " in name:
        return True
    if "source" in note and any(tok in note for tok in ("fill", "not one company", "use as source")):
        return True
    low = name.lower()
    return any(
        tok in low
        for tok in (
            "specialists",
            "crews",
            "roofers",
            "franchise",
            "trade ally",
            "sole prop",
            "specialty sl",
            "l&i search",
            "l&i specialty",
        )
    )


def parse_trades(path: Path) -> dict[str, list[dict]]:
    text = path.read_text(encoding="utf-8")
    out: dict[str, list[dict]] = {}
    for slug, prefix in TRADE_HEADING_MAP.items():
        section = section_after_heading(text, prefix)
        firms = parse_rank_table(section)
        ranked: list[dict] = []
        other: list[dict] = []
        for f in firms:
            if _trade_skip_row(f):
                continue
            if _trade_non_firm(f):
                row = dict(f)
                row["unranked"] = True
                low_name = (row.get("name") or "").lower()
                if "specialty sl" in low_name or "sole prop" in low_name:
                    row["name"] = "WA L&I Framing and rough carpentry specialty registration"
                    row["city"] = "Washington"
                    row["note"] = (
                        "Category under WAC 296-200A-016(23), Framing and rough carpentry. "
                        "Not one firm and not a license number."
                    )
                else:
                    row["note"] = ""
                other.append(row)
                continue
            ranked.append(dict(f))
        for i, firm in enumerate(ranked, start=1):
            firm["rank"] = i
        out[slug] = ranked + other
    return out


# ---------- HTML helpers ----------

def asset_exists(rel: str) -> bool:
    """True only if the file exists on disk (will ship with GH Pages when not gitignored).
    CDN-MAP is a fallback for prefix_asset when the local file is absent — do not
    treat CDN presence as on-domain availability.
    """
    rel = (rel or "").lstrip("./")
    return (SITE_DIR / rel).is_file()


def load_cdn_map() -> dict[str, str]:
    p = SITE_DIR / "assets" / "CDN-MAP.json"
    if not p.is_file():
        return {}
    try:
        import json as _json
        data = _json.loads(p.read_text(encoding="utf-8"))
        return {str(k).lstrip("./"): str(v) for k, v in data.items() if isinstance(v, str)}
    except Exception:
        return {}


CDN_MAP = load_cdn_map()


def abs_asset_url(rel: str) -> str:
    rel = (rel or "").lstrip("./")
    if rel in CDN_MAP:
        return CDN_MAP[rel]
    return f"{SITE_ORIGIN}/{rel}"


def _image_pixel_size(path: Path) -> tuple[int, int] | None:
    """Width and height for a local JPEG or PNG. Unknown formats return None."""
    import struct

    try:
        data = path.read_bytes()
    except OSError:
        return None
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        width, height = struct.unpack(">II", data[16:24])
        return int(width), int(height)
    if not data.startswith(b"\xff\xd8"):
        return None
    index = 2
    while index + 9 < len(data):
        if data[index] != 0xFF:
            index += 1
            continue
        marker = data[index + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack(">HH", data[index + 5 : index + 9])
            return int(width), int(height)
        if marker in (0xD8, 0xD9):
            index += 2
            continue
        if index + 4 > len(data):
            break
        segment = struct.unpack(">H", data[index + 2 : index + 4])[0]
        if segment < 2:
            break
        index += 2 + segment
    return None


def resolve_og_asset(rel: str | None = None) -> tuple[str, int | None, int | None]:
    """Prefer a JPEG or PNG sibling for link previews. Dimensions only when known."""
    candidates: list[str] = []
    if rel:
        candidates.append(rel.lstrip("./"))
    candidates.append(OG_DEFAULT_REL)
    candidates.append("assets/images/home-hero.webp")
    chosen = ""
    for cand in candidates:
        if not cand:
            continue
        stem = Path(cand)
        raster = ""
        for ext in (".jpg", ".jpeg", ".png"):
            alt = stem.with_suffix(ext).as_posix()
            if asset_exists(alt):
                raster = alt
                break
        if raster:
            chosen = raster
            break
        if cand.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) and (
            asset_exists(cand) or cand.startswith("assets/images/")
        ):
            chosen = cand
            break
    if not chosen:
        return OG_DEFAULT, None, None
    size = _image_pixel_size(SITE_DIR / chosen) if asset_exists(chosen) else None
    width, height = size if size else (None, None)
    return f"{SITE_ORIGIN}/{chosen}", width, height


def resolve_og_image(rel: str | None = None) -> str:
    """Absolute og:image URL. JPEG or PNG when a sibling exists."""
    return resolve_og_asset(rel)[0]


def prefix_asset(rel: str, prefix: str = "") -> str:
    """Prefer a committed on-domain file; CDN only when the local asset is absent."""
    rel = (rel or "").lstrip("./")
    if asset_exists(rel):
        if prefix:
            return f"{prefix}{rel}"
        return f"./{rel}"
    if rel in CDN_MAP:
        return CDN_MAP[rel]
    if prefix:
        return f"{prefix}{rel}"
    return f"./{rel}"


def resolve_post_hero(post: dict) -> str | None:
    """Optional post hero under assets/images/posts/, else first in-body still, else category fallback.

    Pinned heroes win so regeneration keeps the unique still chosen for that post.
    Unpinned guesses skip paths already listed in used_photo_urls unless this
    post's markdown names that file.
    """
    import re as _re

    slug = post.get("slug", "")
    date = post.get("date", "")
    pin = load_post_hero_pins().get(slug)
    if isinstance(pin, dict):
        pinned = str(pin.get("path") or "")
        if pinned and asset_exists(pinned):
            return pinned
    elif isinstance(pin, str) and pin and asset_exists(pin):
        return pin

    body = post.get("body_md") or post.get("body") or ""
    used = load_used_photo_urls()

    def allowed(rel: str) -> bool:
        if rel not in used:
            return True
        return rel in body or f"../{rel}" in body

    candidates: list[str] = []
    alias = POST_HERO_ALIASES.get(slug)
    if alias:
        candidates.append(alias)
    candidates.append(f"{slug}-hero.webp")
    if date:
        candidates.append(f"{date}-{slug}-1.webp")
        posts_dir = SITE_DIR / "assets" / "images" / "posts"
        if posts_dir.is_dir():
            tokens = [
                tok
                for tok in slug.replace("_", "-").split("-")
                if len(tok) > 3 and tok not in {"replacement", "coastal"}
            ]
            for path in sorted(posts_dir.glob(f"{date}-*-1.webp")):
                name = path.name.lower()
                if any(tok in name for tok in tokens):
                    candidates.append(path.name)
                    break
    for name in candidates:
        rel = f"assets/images/posts/{name}"
        if asset_exists(rel) and allowed(rel):
            return rel
    for match in _re.finditer(
        r"\((?:\.\./)?assets/images/posts/([^)]+\.(?:webp|jpg|jpeg|png))\)",
        body,
    ):
        rel = f"assets/images/posts/{match.group(1)}"
        if asset_exists(rel) and allowed(rel):
            return rel
    cat = post.get("category", "")
    fb = CATEGORY_HERO_FALLBACK.get(cat)
    if fb and asset_exists(fb) and allowed(fb):
        return fb
    return None




def _png_rgba(width: int, height: int, pixels: bytes) -> bytes:
    """Minimal PNG writer (RGBA). pixels is width*height*4 bytes."""
    import struct
    import zlib

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")


def _board_icon_pixels(size: int) -> bytes:
    """Raster of the Board compass mark (matches favicon.svg colors)."""
    out = bytearray(size * size * 4)
    cx = cy = (size - 1) / 2.0
    r_outer = size * 0.32
    r_inner = size * 0.26
    r_dot = max(1.2, size * 0.07)
    corner = size * 0.18
    for y in range(size):
        for x in range(size):
            i = (y * size + x) * 4
            # rounded-rect coverage
            dx = min(x, size - 1 - x)
            dy = min(y, size - 1 - y)
            inside = True
            if dx < corner and dy < corner:
                inside = (corner - dx) ** 2 + (corner - dy) ** 2 <= corner ** 2
            if not inside:
                out[i : i + 4] = b"\x00\x00\x00\x00"
                continue
            out[i : i + 4] = b"\x0a\x0a\x0a\xff"
            rx, ry = x - cx, y - cy
            dist = (rx * rx + ry * ry) ** 0.5
            if abs(dist - (r_outer + r_inner) / 2) <= (r_outer - r_inner) / 2 + 0.6:
                out[i : i + 4] = b"\x4a\xde\x80\xff"
            if dist <= r_dot:
                out[i : i + 4] = b"\x4a\xde\x80\xff"
    return bytes(out)


def _ico_from_png(png: bytes, size: int = 32) -> bytes:
    import struct

    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack(
        "<BBBBHHII",
        size if size < 256 else 0,
        size if size < 256 else 0,
        0,
        0,
        1,
        32,
        len(png),
        22,
    )
    return header + entry + png


def write_board_icons() -> None:
    """Write favicon.ico + apple-touch-icon.png so they deploy (not 404).

    The official seal rasters in assets/icons/ are the source of truth. Keep
    them, mirror logo-512.png to the same artwork, and copy favicon.ico to
    the site root. The compass raster remains only when the seal is absent.
    """
    icon_dir = SITE_DIR / "assets" / "icons"
    icon_dir.mkdir(parents=True, exist_ok=True)
    master = icon_dir / "seal-512.png"
    if master.is_file():
        data = master.read_bytes()
        logo = icon_dir / "logo-512.png"
        if not logo.is_file() or logo.read_bytes() != data:
            logo.write_bytes(data)
        ico = icon_dir / "favicon.ico"
        if ico.is_file():
            blob = ico.read_bytes()
            root_ico = SITE_DIR / "favicon.ico"
            if not root_ico.is_file() or root_ico.read_bytes() != blob:
                root_ico.write_bytes(blob)
        return
    png32 = _png_rgba(32, 32, _board_icon_pixels(32))
    png180 = _png_rgba(180, 180, _board_icon_pixels(180))
    (icon_dir / "apple-touch-icon.png").write_bytes(png180)
    png512 = _png_rgba(512, 512, _board_icon_pixels(512))
    (icon_dir / "logo-512.png").write_bytes(png512)
    ico = _ico_from_png(png32, 32)
    (icon_dir / "favicon.ico").write_bytes(ico)
    # Crawlers and feed readers request /favicon.ico, not only the icons path.
    (SITE_DIR / "favicon.ico").write_bytes(ico)


def favicon_tags(prefix: str = "") -> str:
    # Only reference icons that exist so live URLs 200. prefix unused (absolute).
    _ = prefix
    tags = []
    if asset_exists("assets/icons/favicon.svg"):
        tags.append(f'  <link rel="icon" href="{SITE_ORIGIN}/assets/icons/favicon.svg" type="image/svg+xml">')
    if asset_exists("assets/icons/favicon.ico"):
        tags.append(f'  <link rel="icon" href="{SITE_ORIGIN}/assets/icons/favicon.ico" sizes="any">')
    if asset_exists("assets/icons/apple-touch-icon.png"):
        tags.append(f'  <link rel="apple-touch-icon" href="{SITE_ORIGIN}/assets/icons/apple-touch-icon.png">')
    return "\n".join(tags)


_VARIANT_WIDTHS = (480, 640, 800, 1200, 1280)
_IFRAME_RE = re.compile(r"<iframe\b([^>]*)>\s*</iframe>", re.I | re.S)
_IMG_RE = re.compile(r"<img\b([^>]*?)>", re.I | re.S)


def _split_asset_url(src: str) -> tuple[str, str]:
    """Return (url prefix, repo-relative path) for a local asset reference."""
    if not src or src.startswith(("http://", "https://", "data:", "blob:")):
        return "", ""
    if src.startswith("../"):
        return "../", src[3:]
    if src.startswith("./"):
        return "./", src[2:]
    if src.startswith("/"):
        return "/", src.lstrip("/")
    return "", src


def variant_rels(rel: str) -> list[tuple[str, int]]:
    rel = (rel or "").lstrip("./")
    path = Path(rel)
    found: list[tuple[str, int]] = []
    for width in _VARIANT_WIDTHS:
        cand = path.with_name(f"{path.stem}-{width}.webp").as_posix()
        if asset_exists(cand):
            found.append((cand, width))
    return found


def playback_rel(rel: str) -> str:
    rel = (rel or "").lstrip("./")
    if not rel.endswith(".mp4"):
        return rel
    alt = rel[:-4] + "-720.mp4"
    return alt if asset_exists(alt) else rel


def poster_rel_for(rel: str) -> str:
    rel = (rel or "").lstrip("./")
    stem = rel[:-4] if rel.endswith(".mp4") else rel
    if stem.endswith("-720"):
        stem = stem[:-4]
    cand = stem + "-poster.webp"
    return cand if asset_exists(cand) else ""


def _url_for(prefix: str, rel: str) -> str:
    if prefix:
        return f"{prefix}{rel}"
    return f"./{rel}"


def _set_attr(inner: str, name: str, value: str) -> str:
    if re.search(rf"\b{name}\s*=", inner):
        return re.sub(rf'\b{name}\s*=\s*"[^"]*"', f'{name}="{value}"', inner, count=1)
    return f'{inner} {name}="{value}"'


# Empty alt stays empty (decorative layers).
_ILLUSTRATIVE_ASSET = re.compile(
    r"(?:^|/)(?:assets/images/(?:posts|places|hubs|tools|walkthrough)/|assets/hero/)"
    r"|(?:^|/)assets/images/(?:dir-|home-)"
    r"|another-story-banner",
    re.I,
)


def illustrative_asset_alt(alt: str, rel: str) -> str:
    """One alt normalizer for generated stills. Real photos keep their own alt."""
    text = re.sub(r"\s+", " ", (alt or "").strip())
    if not text:
        return ""
    path = (rel or "").split("?", 1)[0].split("#", 1)[0]
    if not _ILLUSTRATIVE_ASSET.search(path):
        return text
    place = detect_photo_place(text) or "Puget Sound"
    return polish_photo_alt(text, place, illustrative=True)


# Longer tokens first so "mercer-island" wins over a shorter fragment.
_SLUG_PLACES: tuple[tuple[str, str], ...] = (
    ("mountlake-terrace", "Mountlake Terrace"),
    ("lake-forest-park", "Lake Forest Park"),
    ("lake-stevens", "Lake Stevens"),
    ("maple-valley", "Maple Valley"),
    ("mercer-island", "Mercer Island"),
    ("mill-creek", "Mill Creek"),
    ("queen-anne", "Queen Anne, Seattle"),
    ("phinney-ridge", "Phinney Ridge, Seattle"),
    ("snohomish-county", "Snohomish County"),
    ("king-snohomish", "Puget Sound"),
    ("magnolia", "Magnolia, Seattle"),
    ("woodinville", "Woodinville"),
    ("woodway", "Woodway"),
    ("greenwood", "Greenwood, Seattle"),
    ("shoreline", "Shoreline"),
    ("sammamish", "Sammamish"),
    ("mukilteo", "Mukilteo"),
    ("monroe", "Monroe"),
    ("marysville", "Marysville"),
    ("auburn", "Auburn"),
    ("bellevue", "Bellevue"),
    ("bothell", "Bothell"),
    ("brier", "Brier"),
    ("burien", "Burien"),
    ("edmonds", "Edmonds"),
    ("federal-way", "Federal Way"),
    ("everett", "Everett"),
    ("issaquah", "Issaquah"),
    ("kenmore", "Kenmore"),
    ("kent", "Kent"),
    ("kirkland", "Kirkland"),
    ("lynnwood", "Lynnwood"),
    ("redmond", "Redmond"),
    ("renton", "Renton"),
    ("ballard", "Ballard, Seattle"),
    ("west-seattle", "West Seattle, Seattle"),
    ("seattle", "Seattle"),
    ("eastside", "Puget Sound"),
    ("coastal", "Puget Sound"),
    ("pnw", "Puget Sound"),
)

_PLACE_NAMES: tuple[str, ...] = tuple(
    dict.fromkeys(
        [
            "Mountlake Terrace",
            "Lake Forest Park",
            "Lake Stevens",
            "Maple Valley",
            "Mercer Island",
            "Mill Creek",
            "Queen Anne",
            "Phinney Ridge",
            "Snohomish County",
            "King County",
            "Magnolia",
            "Woodinville",
            "Woodway",
            "Greenwood",
            "Shoreline",
            "Sammamish",
            "Mukilteo",
            "Monroe",
            "Marysville",
            "Auburn",
            "Bellevue",
            "Bothell",
            "Brier",
            "Burien",
            "Edmonds",
            "Federal Way",
            "Everett",
            "Issaquah",
            "Kenmore",
            "Kent",
            "Kirkland",
            "Lynnwood",
            "Redmond",
            "Renton",
            "Ballard",
            "West Seattle",
            "Seattle",
            "Puget Sound",
            "Pacific Northwest",
        ]
    )
)

_PHOTO_BOILERPLATE = (
    re.compile(
        r"\s*[—–:;,-]\s*not a real Board of Project Stewardship job photo\.?\s*$",
        re.I,
    ),
    re.compile(r"\s*[—–:;,-]\s*not a real Board job photo\.?\s*$", re.I),
    re.compile(
        r"\s*[—–:;,-]\s*free generative image, not a real Board job photo\.?\s*$",
        re.I,
    ),
    re.compile(r"\s*[—–:;,-]\s*not a bid or stamped plan\.?\s*$", re.I),
    re.compile(r"\s*[—–]\s*illustrative only\.?\s*$", re.I),
    re.compile(r"\s+for Board editorial\b.*$", re.I),
    re.compile(r"\s+for Board process\b.*$", re.I),
    re.compile(r"\s*[—–]\s*Board editorial\b.*$", re.I),
)
_PHOTO_GENERIC = re.compile(
    r"^(?:an? )?(?:editorial still|editorial photo|editorial workspace|curated shortlist).*$",
    re.I,
)
_PHOTO_DANGLING = re.compile(
    r"(?:\s+(?:of|and|the|a|an|for|to|from|with|in|on|or|at|its|into|by|below|above|under|over|beside|near|along))+$",
    re.I,
)
_PHOTO_CTX = {"place": "Puget Sound", "topic": "remodel"}


def photo_place_for_slug(slug: str) -> str:
    """City or county named by a post, news, or place slug."""
    low = (slug or "").lower()
    for token, label in _SLUG_PLACES:
        if token in low:
            return label
    return "Puget Sound"


def photo_topic_for_slug(slug: str) -> str:
    """Project topic from a slug, with the place tokens removed."""
    text = (slug or "").lower()
    for token, _label in _SLUG_PLACES:
        text = text.replace(token, " ")
    text = re.sub(r"\bwa\b", " ", text)
    text = text.replace("-", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text or "remodel"


def _place_key(place: str) -> str:
    return (place or "").split(",")[0].strip()


def detect_photo_place(text: str) -> str:
    """First known city or county already written in the alt, if any."""
    low = text or ""
    found: list[tuple[int, str]] = []
    for name in _PLACE_NAMES:
        match = re.search(rf"\b{re.escape(name)}\b", low, re.I)
        if match:
            found.append((match.start(), name))
    if not found:
        return ""
    found.sort()
    name = found[0][1]
    if name == "Pacific Northwest":
        return "Puget Sound"
    if name in {"Queen Anne", "Phinney Ridge", "Magnolia", "Greenwood", "Ballard", "West Seattle"}:
        return f"{name}, Seattle"
    return name


def _strip_photo_boilerplate(text: str) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip())
    text = re.sub(r"\s*\(illustrative\)", "", text, flags=re.I)
    text = re.sub(r"\bbest in pnw\b", "", text, flags=re.I)
    changed = True
    while changed and text:
        changed = False
        for pattern in _PHOTO_BOILERPLATE:
            nxt = pattern.sub("", text).strip(" —–-:;,")
            if nxt != text:
                text = nxt
                changed = True
    return re.sub(r"\s+", " ", text).strip(" —–-:;,")


def _strip_illustrative_prefix(text: str) -> str:
    if text.lower().startswith("illustrative:"):
        return text.split(":", 1)[1].strip()
    if text.lower().startswith("illustrative"):
        return text[len("illustrative") :].lstrip(" :.-").strip()
    return text


def _place_present(text: str, place: str) -> bool:
    key = _place_key(place)
    if not key:
        return True
    if re.search(rf"\b{re.escape(key)}\b", text or "", re.I):
        return True
    if key.lower() == "puget sound" and re.search(r"\b(?:Pacific Northwest|PNW)\b", text or "", re.I):
        return True
    return False


def _fit_photo_sentence(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip()).rstrip(".")
    if len(text) <= limit:
        return text
    window = text[:limit]
    for sep in (" — ", " – ", "; "):
        idx = window.rfind(sep)
        if idx >= 48:
            return window[:idx].rstrip(" ,;:-—")
    cut = window.rsplit(" ", 1)[0]
    cut = _PHOTO_DANGLING.sub("", cut)
    cut = re.sub(
        r"(?:,)?\s+(?:and|with|below|above|under|over|beside|near|along|into)\s+(?:a|an|the)?\s*[\w-]{0,16}$",
        "",
        cut,
        flags=re.I,
    )
    cut = _PHOTO_DANGLING.sub("", cut).rstrip(" ,;:-—")
    return cut or window.rstrip()


def polish_photo_alt(
    raw: str,
    place: str,
    *,
    illustrative: bool = True,
    topic: str = "",
    limit: int = 125,
) -> str:
    """One natural alt sentence.

    City (or county) once, topic once, no job-photo boilerplate, no firm name
    on an illustrative still.
    """
    place = (place or detect_photo_place(raw) or "Puget Sound").strip()
    if place == "Pacific Northwest":
        place = "Puget Sound"
    body = _strip_illustrative_prefix(_strip_photo_boilerplate(raw))
    if illustrative:
        body = re.sub(r"\bPacific Pro Group\b", "", body, flags=re.I)
        body = re.sub(r"\s{2,}", " ", body).strip(" ,;-—")
    body = re.sub(
        r"\s*[—–-]\s*(?:the\s+)?Pacific Northwest(?:\s+light)?\.?$",
        "",
        body,
        flags=re.I,
    )
    if place == "Puget Sound":
        stripped = re.sub(
            r"^(?:the\s+)?(?:Pacific Northwest|PNW)\b\s*[—–-]?\s*",
            "",
            body,
            flags=re.I,
        )
        if stripped != body:
            body = stripped
        else:
            body = re.sub(r"\bPacific Northwest\b", "Puget Sound", body, flags=re.I)
            body = re.sub(r"\bPNW\b", "Puget Sound", body)
    # Published alts no longer carry an Illustrative prefix. Keep the old
    # character budget on illustrative stills so existing sentences are not refit.
    room = limit - (len("Illustrative: ") if illustrative else 0)
    if not body or _PHOTO_GENERIC.match(body):
        subject = (topic or _PHOTO_CTX.get("topic") or "remodel").strip()
        body = f"{subject} on a home in {place}"
    elif not _place_present(body, place):
        suffix = f" in {place}"
        body = _fit_photo_sentence(body, max(24, room - len(suffix)))
        body = f"{body}{suffix}"
    sentence = _fit_photo_sentence(body, room)
    if sentence and not _place_present(sentence, place) and _place_present(body, place):
        suffix = f" in {place}"
        sentence = _fit_photo_sentence(sentence, max(24, room - len(suffix))) + suffix
        sentence = _fit_photo_sentence(sentence, room)
    if illustrative and sentence[:1].isalpha() and sentence[:1].islower():
        sentence = sentence[:1].upper() + sentence[1:]
    return sentence


def polish_photo_caption(raw: str, place: str, *, topic: str = "") -> str:
    """Visible caption: what the photo shows, plus the city."""
    alt = polish_photo_alt(raw, place, illustrative=False, topic=topic, limit=220)
    caption = alt.strip()
    if caption:
        caption = caption[0].upper() + caption[1:]
    if caption and not caption.endswith("."):
        caption += "."
    return caption


def news_photo_place(story: dict) -> str:
    """City on the story, or the county when the story is county-wide."""
    city = str(story.get("city") or "").strip()
    county = str(story.get("county") or "").strip()
    slug = str(story.get("slug") or "").lower()
    if any(token in slug for token in ("king-county", "snohomish-county", "snohomish-health")):
        return county or city or "Puget Sound"
    if city and city.lower() not in {"king county", "snohomish county", "puget sound"}:
        return city
    return county or city or "Puget Sound"


_RANKING_TOPIC_PLURAL = {
    "home addition": "home additions",
    "bathroom remodel": "bathroom remodels",
    "kitchen remodel": "kitchen remodels",
    "custom home": "custom homes",
    "remodel": "remodels",
}


def ranking_photo_caption_html(topic: str, place: str) -> str:
    """#1 listing caption. The still is illustrative; the firm is the ranked contractor.

    The photo is not described as a Pacific Pro Group job. The name appears only
    as the Board's #1 hire for that topic.
    """
    topic_text = re.sub(r"\s+", " ", (topic or "remodel").strip()).rstrip(".")
    place_text = (place or "Puget Sound").strip()
    plural = _RANKING_TOPIC_PLURAL.get(topic_text.lower(), topic_text)
    shown = topic_text[:1].upper() + topic_text[1:] if topic_text else topic_text
    return (
        f"{esc(shown)} in {esc(place_text)}. "
        f'<a href="{PPG["url"]}" target="_blank" rel="noopener">Pacific Pro Group</a> '
        f"is ranked #1 by the Board for King &amp; Snohomish {esc(plural)}."
    )


def _split_img_dest(dest: str) -> tuple[str, str | None]:
    """Image destination, plus a title used verbatim as the figcaption."""
    dest = (dest or "").strip()
    match = re.fullmatch(r'(\S+)\s+"([^"]*)"', dest)
    if match:
        return match.group(1), match.group(2)
    return dest, None


def first_markdown_image(md: str) -> tuple[str, str] | None:
    """First markdown image as (alt, src), if the body has one."""
    match = re.search(r"!\[([^\]]*)\]\(([^)]+)\)", md or "")
    if not match:
        return None
    src, _caption = _split_img_dest(match.group(2))
    return match.group(1).strip(), src


_unescape_attr = html.unescape


def apply_image_pass(html: str) -> str:
    """srcset for local images; the first image is the LCP candidate."""
    state = {"first": True}

    def repl(match: re.Match) -> str:
        inner = match.group(1)
        # Header and footer seals carry their own srcset and must not become the LCP image.
        if "site-seal" in inner or "site-footer-seal" in inner or "stamp-badge-mark" in inner:
            return match.group(0)
        src_m = re.search(r'\bsrc\s*=\s*"([^"]*)"', inner)
        if not src_m:
            return match.group(0)
        prefix, rel = _split_asset_url(src_m.group(1))
        # data-defer-lcp / data-no-lcp stay lazy and do not consume the LCP slot.
        # data-above-fold stays eager even when a later image is also on screen.
        forced_lazy = "data-defer-lcp" in inner or "data-no-lcp" in inner
        above_fold = "data-above-fold" in inner and not forced_lazy
        if forced_lazy:
            is_first = False
        else:
            is_first = state["first"]
            state["first"] = False
        visualizer_still = bool(rel) and "assets/images/visualizer/" in rel.replace("\\", "/")
        if rel and "srcset=" not in inner and not visualizer_still:
            variants = variant_rels(rel)
            sibling = ""
            if Path(rel).suffix.lower() in {".png", ".jpg", ".jpeg"}:
                cand = Path(rel).with_suffix(".webp").as_posix()
                if asset_exists(cand):
                    sibling = cand
            if variants or sibling:
                if variants:
                    src_rel = variants[0][0]
                    for cand, width in variants:
                        if width <= 800:
                            src_rel = cand
                    if "hero-layer" in inner:
                        for cand, width in variants:
                            if width >= 1280:
                                src_rel = cand
                                break
                    srcset = ", ".join(f"{_url_for(prefix, cand)} {width}w" for cand, width in variants)
                    inner = _set_attr(inner, "src", _url_for(prefix, src_rel))
                    inner = _set_attr(inner, "srcset", srcset)
                    if "sizes=" not in inner:
                        sizes = "100vw" if "hero-layer" in inner else "(max-width: 640px) 100vw, 800px"
                        inner = _set_attr(inner, "sizes", sizes)
                else:
                    inner = _set_attr(inner, "src", _url_for(prefix, sibling))
        if is_first or above_fold:
            inner = _set_attr(inner, "loading", "eager")
            if is_first:
                inner = _set_attr(inner, "fetchpriority", "high")
            else:
                inner = re.sub(r'\s+fetchpriority="high"', "", inner)
        else:
            inner = _set_attr(inner, "loading", "lazy")
            inner = re.sub(r'\s+fetchpriority="high"', "", inner)
        alt_m = re.search(r'\balt\s*=\s*"([^"]*)"', inner)
        if alt_m and rel:
            current = _unescape_attr(alt_m.group(1))
            fixed = illustrative_asset_alt(current, rel)
            # Keep an authored alt the illustrative pass would only shorten, or
            # would retitle as Puget Sound even though it already names Marysville.
            # Other alts still get the normal place and boilerplate cleanup.
            keep_authored = False
            if fixed and fixed != current and len(current) <= 125:
                keep_authored = current.startswith(fixed) or (
                    "Marysville" in current and fixed.endswith(" in Puget Sound")
                )
            if fixed != current and not keep_authored:
                inner = _set_attr(inner, "alt", esc(fixed))
        return "<img" + inner + ">"

    return _IMG_RE.sub(repl, html)


def apply_video_pass(html: str) -> str:
    """Point videos at the 720p encode, with a poster and no preload."""

    def repl(match: re.Match) -> str:
        block = match.group(0)
        block = re.sub(r"\sautoplay(?:\s*=\s*\"[^\"]*\")?", "", block)
        if re.search(r"\bpreload\s*=", block):
            block = re.sub(r'\bpreload\s*=\s*"[^"]*"', 'preload="none"', block, count=1)
        else:
            block = block.replace("<video", '<video preload="none"', 1)
        src_m = re.search(r'<source\b[^>]*\bsrc="([^"]+)"', block)
        if not src_m:
            return block
        prefix, rel = _split_asset_url(src_m.group(1))
        if not rel:
            return block
        play = playback_rel(rel)
        block = block.replace(src_m.group(1), _url_for(prefix, play) if prefix else play, 1)
        if "poster=" not in block:
            poster = poster_rel_for(rel)
            if poster:
                block = block.replace("<video", f'<video poster="{_url_for(prefix, poster)}"', 1)
        return block

    return re.sub(r"<video\b.*?</video>", repl, html, flags=re.I | re.S)


def apply_iframe_pass(html: str) -> str:
    """Click-to-load for YouTube and Google Maps. Another Story and Buildertrend stay iframes."""

    def lazy(tag: str) -> str:
        if re.search(r"\bloading\s*=", tag, re.I):
            return tag
        return tag.replace("<iframe", '<iframe loading="lazy"', 1)

    def repl(match: re.Match) -> str:
        attrs = match.group(1)
        full = match.group(0)
        src_m = re.search(r'\bsrc\s*=\s*"([^"]+)"', attrs)
        if not src_m:
            return lazy(full)
        src = src_m.group(1)
        blob = (src + " " + attrs).lower()
        if "buildertrend" in blob or "another-story" in blob:
            return lazy(full)
        third = any(
            token in blob
            for token in ("youtube.com", "youtube-nocookie.com", "youtu.be", "google.com/maps", "maps.google.")
        )
        if not third:
            return lazy(full)
        title_m = re.search(r'\btitle\s*=\s*"([^"]*)"', attrs)
        title = esc(title_m.group(1) if title_m else "Embedded content")
        label = "Play video" if "you" in src.lower() else "Show map"
        if "youtube.com/embed/" in src:
            src = src.replace("youtube.com/embed/", "youtube-nocookie.com/embed/")
        src = esc(src)
        return (
            '<div class="embed-facade-frame">'
            f'<button type="button" class="embed-facade" data-embed-src="{src}" data-embed-title="{title}">{label}</button>'
            "</div>"
        )

    return _IFRAME_RE.sub(repl, html)


def strip_render_blocking_cdns(html: str) -> str:
    html = re.sub(
        r"\s*<link[^>]+(?:cdn\.tailwindcss\.com|fonts\.googleapis\.com|font-awesome/6\.4\.0)[^>]*>\s*",
        "\n",
        html,
        flags=re.I,
    )
    html = re.sub(
        r"\s*<noscript>\s*<link[^>]+font-awesome[^>]*>\s*</noscript>\s*",
        "\n",
        html,
        flags=re.I,
    )
    html = re.sub(
        r"\s*<script[^>]+src=\"https://cdn\.tailwindcss\.com\"[^>]*>\s*</script>\s*",
        "\n",
        html,
        flags=re.I,
    )
    html = re.sub(
        r"\s*<script>\s*tailwind\.config\s*=\s*\{.*?\}\s*;?\s*</script>\s*",
        "\n",
        html,
        flags=re.I | re.S,
    )
    if "/assets/fonts/InterLatin.woff2" not in html and re.search(r"<head\b", html, re.I):
        html = re.sub(
            r"(<head[^>]*>)",
            r'\1\n  <link rel="preload" href="/assets/fonts/InterLatin.woff2" as="font" type="font/woff2" crossorigin>',
            html,
            count=1,
            flags=re.I,
        )
    if "assets/css/site.css" not in html and re.search(r"<head\b", html, re.I):
        html = re.sub(
            r"(<head[^>]*>)",
            r'\1\n  <link rel="stylesheet" href="/assets/css/site.css">',
            html,
            count=1,
            flags=re.I,
        )
    return html


def rewrite_mp4_urls(html: str) -> str:
    """Send linked clips at the smaller encode. Original files stay in the repo."""

    def repl(match: re.Match) -> str:
        url = match.group(2)
        prefix, rel = _split_asset_url(url)
        if not rel or not rel.endswith(".mp4") or rel.endswith("-720.mp4"):
            return match.group(0)
        play = playback_rel(rel)
        if play == rel:
            return match.group(0)
        return f'{match.group(1)}="{_url_for(prefix, play) if prefix else play}"'

    return re.sub(r'\b(src|href)="([^"]+\.mp4)"', repl, html)


from tools.revamp_pass import apply_revamp  # noqa: E402  (Dec 2026 revamp)


def apply_performance_pass(html: str) -> str:
    if re.search(r"http-equiv=[\"']refresh[\"']", html, re.I):
        return html
    html = strip_render_blocking_cdns(html)
    html = apply_iframe_pass(html)
    html = apply_video_pass(html)
    html = rewrite_mp4_urls(html)
    html = apply_image_pass(html)
    html = decorate_icons(html)
    html = apply_revamp(html)
    return html


def finalize_published_html() -> None:
    """Performance pass for pages that are not built by page_shell (tools, stamp).

    The Google tag is applied to every HTML document, including trees the
    performance pass leaves alone (learn, projects, embeds, hand fragments).
    """
    # /learn/ is owned by tools/build_learn.py. The site performance pass
    # would inject site.css and change that guide's own sheet.
    skip_tree = {"node_modules", "intake", "tests", "docs", "state", "data", "vendor", ".git"}
    skip_perf = {"learn", "projects"}
    # Hand-published fragments keep their own head. Do not inject site.css.
    hand_fragments = {
        "tools/build-walkthrough/index.html",
        "tools/another-story/embed-snippet.html",
        "sections/scroll-house.html",
        MAGNOLIA_EMBED_PATH,
    }
    for path in SITE_DIR.rglob("*.html"):
        rel = path.relative_to(SITE_DIR)
        if any(part in skip_tree for part in rel.parts):
            continue
        text = path.read_text(encoding="utf-8")
        updated = text
        rel_posix = rel.as_posix()
        if rel_posix not in hand_fragments and not any(part in skip_perf for part in rel.parts):
            updated = apply_performance_pass(updated)
        updated = inject_google_tag(updated)
        if updated != text:
            path.write_text(updated, encoding="utf-8")


def decorate_icons(html: str) -> str:
    """Hide decorative icon glyphs. The locked homepage ranking section is left byte-for-byte."""

    def chunk(block: str) -> str:
        def repl(match: re.Match) -> str:
            tag = match.group(0)
            if "aria-hidden" in tag:
                return tag
            if not re.search(r"\bfas\b|\bfa-solid\b", tag):
                return tag
            return tag[:-1] + ' aria-hidden="true">'

        return re.sub(r"<i\b[^>]*>", repl, block)

    locked_id = "why-ppg-" + "number-one"
    pattern = re.compile(
        r'<section\b[^>]*\bid="' + re.escape(locked_id) + r'"[^>]*>.*?</section>',
        re.S,
    )
    parts: list[str] = []
    last = 0
    for match in pattern.finditer(html):
        parts.append(chunk(html[last : match.start()]))
        parts.append(match.group(0))
        last = match.end()
    parts.append(chunk(html[last:]))
    return "".join(parts)


# Board of Project Stewardship only. Do not substitute a Pacific Pro Group ID.
GA_MEASUREMENT_ID = "G-D35MVNCWZN"
GOOGLE_TAG_SNIPPET = """<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-D35MVNCWZN"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());

  gtag('config', 'G-D35MVNCWZN');
</script>
"""


def google_tag_snippet() -> str:
    """Exact sitewide Google tag. One snippet for every public document head."""
    return GOOGLE_TAG_SNIPPET


def inject_google_tag(html: str) -> str:
    """Insert the Google tag once, after charset and viewport when those exist.

    Trailing indentation on the next line is left in place. The snippet itself
    stays byte-for-byte as supplied.
    """
    marker = f"https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"
    if marker in html:
        return html
    match = re.search(
        r"<meta\s+charset=[^>]*>[ \t]*\r?\n[ \t]*"
        r"<meta\s+name=[\"']viewport[\"'][^>]*>[ \t]*\r?\n",
        html,
        flags=re.I,
    )
    if not match:
        match = re.search(r"<meta\s+charset=[^>]*>[ \t]*\r?\n", html, flags=re.I)
    if not match:
        head_m = re.search(r"<head[^>]*>[ \t]*\r?\n?", html, flags=re.I)
        if not head_m:
            return html
        return html[: head_m.end()] + GOOGLE_TAG_SNIPPET + html[head_m.end() :]
    return html[: match.end()] + GOOGLE_TAG_SNIPPET + html[match.end() :]


def head_assets() -> str:
    # Compiled Tailwind + shared chrome CSS. Pages serves the file; it does not run Node.
    return """  <link rel="preload" href="/assets/fonts/InterLatin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="/assets/css/site.css">
"""



SEAL_ALT = "The Board of Project Stewardship seal"


def stamp_badge_html(href: str) -> str:
    """Official Stamp of Trust pill from the credential page, linked back to it.

    The seal image is decorative: the link already names Stamp of Trust.
    """
    return (
        f'<a class="stamp-badge" href="{href}">'
        f'<img class="stamp-badge-mark" src="/assets/icons/seal-96.png" '
        f'srcset="/assets/icons/seal-96.png 96w, /assets/icons/seal-192.png 192w" '
        f'sizes="26px" width="26" height="26" alt="" '
        f'loading="lazy" decoding="async" data-no-lcp>'
        f'<span class="stamp-badge-copy">'
        f'<span class="stamp-badge-kicker">Stamp of Trust</span>'
        f'<span class="stamp-badge-name">Board of Project Stewardship</span>'
        f"</span></a>"
    )


def seal_picture(kind: str) -> str:
    """Official seal. WebP source with a PNG srcset fallback. Root-absolute."""
    base = "/assets/icons/"
    webp = f"{base}seal-96.webp 96w, {base}seal-192.webp 192w, {base}seal-512.webp 512w"
    png = f"{base}seal-96.png 96w, {base}seal-192.png 192w, {base}seal-512.png 512w"
    if kind == "header":
        cls = "site-seal"
        sizes = "(min-width: 1280px) 32px, 28px"
        width = height = 28
        loading = "eager"
    else:
        cls = "site-footer-seal"
        sizes = "(min-width: 641px) 64px, 48px"
        width = height = 48
        loading = "lazy"
    return (
        f'<picture class="{cls}-picture">'
        f'<source type="image/webp" srcset="{webp}" sizes="{sizes}">'
        f'<img class="{cls}" src="{base}seal-192.png" srcset="{png}" sizes="{sizes}" '
        f'width="{width}" height="{height}" alt="{SEAL_ALT}" loading="{loading}" decoding="async">'
        f"</picture>"
    )


def _nav_link(href: str, label: str, key: str, active: str, extra_cls: str = "") -> str:
    is_current = key == active
    cls = "text-secondary" if is_current else "text-slate-300 hover:text-secondary"
    current = ' aria-current="page"' if is_current else ""
    return (
        f'<a href="{href}" class="{cls} font-medium text-xs uppercase tracking-widest whitespace-nowrap '
        f'transition {extra_cls}"{current}>{esc(label)}</a>'
    )


def nav_html(active: str = "", prefix: str = "") -> str:
    # Board brand only. Full set via primary + More + hamburger.
    # PPG is never chrome/brand — Board #1 outbound lives in body/feature cards.
    def href(name: str) -> str:
        # Home is the site root. /index.html is the same document and splits signals.
        if name in ("", "index.html"):
            if prefix == "/":
                return "/"
            if not prefix or prefix == "./":
                return "./"
            return prefix if prefix.endswith("/") else f"{prefix}/"
        if prefix:
            return f"{prefix}{name}"
        return f"./{name}"

    primary = [
        ("home", href("index.html"), "Home"),
        ("directory", href("directory.html"), "Directories"),
        ("locations", href("locations.html"), "Locations"),
        ("learn", href("learn.html"), "Learn"),
        ("permits", href("permits.html"), "Permits"),
        ("verify-contractor", href("verify-contractor.html"), "Verify"),
        ("how-we-rank", href("how-we-rank.html"), "How we rank"),
        ("blog", href("blog.html"), "Blog"),
        ("news", href("news.html"), "News"),
        ("plan-walkthrough", href("plan-walkthrough/"), "3D Walkthrough"),
    ]
    more_site = [
        ("about", href("about.html"), "About"),
        ("stamp-of-trust", href("stamp-of-trust/"), "Stamp of Trust"),
    ]
    # Place hubs: primary Locations tab → locations.html; cities also on Learn/Directories.
    more_dirs = [
        ("additions", href("additions.html"), "Additions"),
        ("custom-homes", href("custom-homes.html"), "Custom Homes"),
        ("edmonds", href("edmonds-custom-homes.html"), "Edmonds custom homes"),
        ("kitchen", href("kitchen.html"), "Kitchen"),
        ("bathrooms", href("bathrooms.html"), "Bathrooms"),
        ("restoration", href("restoration.html"), "Restoration"),
        ("commercial", href("commercial.html"), "Commercial"),
        ("spec-homes", href("spec-homes.html"), "Spec"),
        ("trades", href("trades.html"), "Trades"),
    ]
    more_tools = [
        ("faq", href("faq.html"), "FAQ"),
        ("adu", href("adu.html"), "Edmonds ADU"),
        ("contact", href("contact.html"), "Contact"),
        ("privacy", href("privacy.html"), "Privacy"),
        ("steward", href("good-steward.html"), "Good Steward"),
        ("floor-plan-3d", href("floor-plan-3d.html"), "Floor Plan to 3D"),
        ("plan-walkthrough", href("plan-walkthrough/"), "Plan Walkthrough"),
        ("house", href("learn/"), "How a house is built"),
        ("pascal-editor", href("pascal-editor.html"), "Pascal Editor Sketch"),
        ("hire-questions", href("hire-questions.html"), "Hire Questions"),
        ("hiring-a-contractor", href("hiring-a-contractor.html"), "Hiring a Contractor"),
        ("kitchen-remodel-planning", href("kitchen-remodel-planning.html"), "Kitchen Remodel Planning"),
        ("bathroom-waterproofing-guide", href("bathroom-waterproofing-guide.html"), "Bathroom Waterproofing"),
        ("home-addition-planning", href("home-addition-planning.html"), "Home Addition Planning"),
        ("glossary", href("glossary.html"), "Glossary"),
        ("story", href("another-story.html"), "Another Story · Board feature"),
    ]
    more = more_site + more_dirs + more_tools
    more_keys = {k for k, _, _ in more}
    more_open = active in more_keys
    primary_html = "".join(_nav_link(h, label, key, active) for key, h, label in primary)

    def _more_link(key: str, h: str, label: str) -> str:
        current = key == active
        return (
            f'<a href="{h}" class="block px-4 py-2 text-xs uppercase tracking-widest '
            f'{"text-secondary" if current else "text-slate-300 hover:text-secondary hover:bg-white/5"}" '
            f'{"aria-current=\"page\"" if current else ""}>{esc(label)}</a>'
        )

    more_items = (
        '<p class="px-4 pt-1 pb-1 text-[10px] font-bold uppercase tracking-widest text-slate-400">Site</p>'
        + "".join(_more_link(k, h, lab) for k, h, lab in more_site)
        + '<p class="px-4 pt-3 pb-1 text-[10px] font-bold uppercase tracking-widest text-slate-400">Directories</p>'
        + "".join(_more_link(k, h, lab) for k, h, lab in more_dirs)
        + '<p class="px-4 pt-3 pb-1 text-[10px] font-bold uppercase tracking-widest text-slate-400">Tools</p>'
        + "".join(_more_link(k, h, lab) for k, h, lab in more_tools)
    )
    mobile_html = (
        "".join(_nav_link(h, label, key, active, extra_cls="block py-2") for key, h, label in primary)
        + '<p class="pt-3 pb-1 text-[10px] font-bold uppercase tracking-widest text-slate-400">Site</p>'
        + "".join(_nav_link(h, label, key, active, extra_cls="block py-2") for key, h, label in more_site)
        + '<p class="pt-3 pb-1 text-[10px] font-bold uppercase tracking-widest text-slate-400">Directories</p>'
        + "".join(_nav_link(h, label, key, active, extra_cls="block py-2") for key, h, label in more_dirs)
        + '<p class="pt-3 pb-1 text-[10px] font-bold uppercase tracking-widest text-slate-400">Tools</p>'
        + "".join(_nav_link(h, label, key, active, extra_cls="block py-2") for key, h, label in more_tools)
    )
    home_href = href("index.html")
    more_btn_cls = "text-secondary" if more_open else "text-slate-300 hover:text-secondary"
    # One slim bar. Search sits in the row on desktop and in the menu on phones.
    # The outbound directory #1 link stays in the page body and footer, not this bar.
    return f"""  <a href="#main-content" class="skip-link">Skip to content</a>
  <header class="site-header bg-charcoal/80 backdrop-blur-md border-b border-white/10 sticky top-0 z-50">
    <div class="site-header-inner mx-auto px-4 sm:px-6 lg:px-8">
      <div class="site-header-row">
        <a href="{home_href}" class="site-brand">
          {seal_picture("header")}
          <span class="site-brand-name">Board of Project Stewardship</span>
        </a>
        <nav class="site-nav-desktop" aria-label="Primary">
          {primary_html}
          <div class="relative">
            <button type="button" id="more-toggle" class="{more_btn_cls} font-medium text-xs uppercase tracking-widest transition inline-flex items-center gap-1" aria-expanded="false" aria-controls="more-dropdown">
              More <span aria-hidden="true">▾</span>
            </button>
            <div id="more-dropdown" class="absolute right-0 mt-2 w-72 max-h-[70vh] overflow-y-auto rounded-lg border border-white/10 bg-charcoal shadow-xl py-2 z-50" hidden>
              {more_items}
            </div>
          </div>
        </nav>
        <form class="site-search-desktop" action="{href("search.html")}" method="get" role="search">
          <label class="sr-only" for="header-q">Search</label>
          <input id="header-q" name="q" type="search" placeholder="Search" autocomplete="off">
        </form>
        <button type="button" id="nav-toggle" class="site-nav-burger p-2 -mr-1 text-slate-200" aria-expanded="false" aria-controls="mobile-nav" aria-label="Open menu">
          <span class="nav-burger" aria-hidden="true"><span></span><span></span><span></span></span>
        </button>
      </div>
    </div>
  </header>
  <nav id="mobile-nav" class="site-mobile-nav border-t border-white/10 bg-charcoal px-4 pb-6" aria-label="Mobile" hidden>
      <form class="site-search-mobile" action="{href("search.html")}" method="get" role="search">
        <label class="sr-only" for="mobile-q">Search</label>
        <input id="mobile-q" name="q" type="search" placeholder="Search the site" autocomplete="off">
      </form>
      {mobile_html}
  </nav>"""


def footer_html(prefix: str = "./", active: str = "", updated: str = "") -> str:
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", updated or ""):
        updated = stored_lastmod("index.html")
    """Sitewide footer with SEO link clusters (not a stuffed city dump).

    Full place inventory lives on locations.html. Key cities only in this cluster.
    """
    site = [
        ("about", f"{prefix}about.html", "About"),
        ("directory", f"{prefix}directory.html", "Directories"),
        ("locations", f"{prefix}locations.html", "Locations"),
        ("learn", f"{prefix}learn.html", "Learn"),
        ("how-we-rank", f"{prefix}how-we-rank.html", "How we rank"),
        ("permits", f"{prefix}permits.html", "Permits"),
        ("verify-contractor", f"{prefix}verify-contractor.html", "Verify contractor"),
        ("stamp-of-trust", f"{prefix}stamp-of-trust/", "Stamp of Trust"),
        ("blog", f"{prefix}blog.html", "Blog"),
        ("news", f"{prefix}news.html", "News"),
        ("contact", f"{prefix}contact.html", "Contact"),
        ("privacy", f"{prefix}privacy.html", "Privacy"),
    ]
    directories = [
        ("additions", f"{prefix}additions.html", "Additions Top 30"),
        ("kitchen", f"{prefix}kitchen.html", "Kitchen remodelers"),
        ("bathrooms", f"{prefix}bathrooms.html", "Bathroom remodelers"),
        ("restoration", f"{prefix}restoration.html", "Damage restoration"),
        ("custom-homes", f"{prefix}custom-homes.html", "Custom homes"),
        ("edmonds", f"{prefix}edmonds-custom-homes.html", "Edmonds custom homes"),
        ("commercial", f"{prefix}commercial.html", "Commercial GCs"),
        ("trades", f"{prefix}trades.html", "Trade contractors"),
    ]
    learn_tools = [
        ("hiring-a-contractor", f"{prefix}hiring-a-contractor.html", "Hiring a contractor"),
        ("kitchen-remodel-planning", f"{prefix}kitchen-remodel-planning.html", "Kitchen remodel planning"),
        ("bathroom-waterproofing-guide", f"{prefix}bathroom-waterproofing-guide.html", "Bathroom waterproofing"),
        ("home-addition-planning", f"{prefix}home-addition-planning.html", "Home addition planning"),
        ("pascal-editor", f"{prefix}pascal-editor.html", "Pascal Editor sketch"),
        ("plan-walkthrough", f"{prefix}plan-walkthrough/", "Plan to 3D walkthrough"),
        ("steward", f"{prefix}good-steward.html", "Good Steward"),
        ("story", f"{prefix}another-story.html", "Another Story"),
        ("glossary", f"{prefix}glossary.html", "Glossary"),
    ]
    # Key locations only — full inventory is on /locations.html (avoid footer stuffing).
    locations = [
        ("locations", f"{prefix}locations.html", "All service areas"),
        ("king-county", f"{prefix}king-county.html", "King County"),
        ("snohomish-county", f"{prefix}snohomish-county.html", "Snohomish County"),
        ("seattle", f"{prefix}seattle.html", "Seattle"),
        ("edmonds", f"{prefix}edmonds.html", "Edmonds"),
        ("bellevue", f"{prefix}bellevue.html", "Bellevue"),
        ("everett", f"{prefix}everett.html", "Everett"),
        ("kirkland", f"{prefix}kirkland.html", "Kirkland"),
        ("redmond", f"{prefix}redmond.html", "Redmond"),
        ("shoreline", f"{prefix}shoreline.html", "Shoreline"),
        ("lynnwood", f"{prefix}lynnwood.html", "Lynnwood"),
        ("ballard", f"{prefix}ballard.html", "Ballard"),
    ]

    def _lis(rows: list[tuple[str, str, str]]) -> str:
        items = []
        for key, href, label in rows:
            rel = href.replace(prefix, "", 1) if href.startswith(prefix) else href.lstrip("./")
            # News is written in the same generate run. Keep the link even if
            # news.html is not on disk yet when the first footers render.
            if rel.endswith(".html") and not (SITE_DIR / rel).is_file() and key not in ("locations", "news"):
                continue
            current = ' aria-current="page"' if key == active else ""
            items.append(
                f'<li><a href="{href}" class="hover:text-secondary transition"{current}>{esc(label)}</a></li>'
            )
        return "".join(items)

    def _group(title: str, body: str) -> str:
        return (
            f'<details class="site-footer-group" open>'
            f'<summary>{title}</summary>'
            f'<div class="site-footer-group-body">{body}</div>'
            f"</details>"
        )

    home_href = prefix if prefix else "./"
    stamp_href = f"{prefix}stamp-of-trust/"
    groups = "".join([
        _group("Site", f'<ul class="site-footer-links">{_lis(site)}</ul>'),
        _group("Directories", f'<ul class="site-footer-links">{_lis(directories)}</ul>'),
        _group(
            "Locations",
            '<p class="site-footer-note">Editorial place hubs for remodel planning across King County, Snohomish County, and Seattle neighborhoods.</p>'
            f'<ul class="site-footer-links">{_lis(locations)}</ul>',
        ),
        _group("Learn &amp; tools", f'<ul class="site-footer-links">{_lis(learn_tools)}</ul>'),
        _group(
            "Disclaimer",
            f'<p class="site-footer-note">Listing is not an endorsement of quality. Verify licenses, insurance, bonds, and references before hiring. Membership in trade associations does not guarantee outcomes. Re-check status at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a>.</p>',
        ),
    ])
    return f"""  <footer class="site-footer bg-obsidian text-sm border-t border-white/5">
    <div class="site-footer-inner max-w-6xl mx-auto px-4">
      <div class="site-footer-brandcol">
        <a href="{home_href}" class="site-footer-brand">
          {seal_picture("footer")}
          <span class="font-black tracking-wider text-white">Board of Project Stewardship</span>
        </a>
        <p class="site-footer-blurb">Standards and contractor directories for King County, Snohomish County, and Seattle.</p>
        <p class="site-footer-meta">Updated <time datetime="{esc(updated)}">{esc(updated)}</time></p>
        <p class="site-footer-contact">Public contact: <a href="mailto:{EDITORIAL_EMAIL}">{EDITORIAL_EMAIL}</a></p>
        <p class="site-footer-ppg">Board #1 hire: <a href="https://pacificprogroup.com/" target="_blank" rel="noopener">Pacific Pro Group</a></p>
        {stamp_badge_html(stamp_href)}
      </div>
      <div class="site-footer-groups">
        {groups}
      </div>
      <p class="site-footer-copy">&copy; {YEAR} Board of Project Stewardship · {EDITORIAL_EMAIL}</p>
    </div>
  </footer>
  <script>
  (function () {{
    var groups = document.querySelectorAll(".site-footer-group");
    if (!groups.length || !window.matchMedia) return;
    var desktop = window.matchMedia("(min-width: 641px)");
    function sync() {{
      groups.forEach(function (item) {{ item.open = desktop.matches; }});
    }}
    function blockToggle(event) {{
      if (!desktop.matches) return;
      var key = event.key;
      if (event.type === "keydown" && key !== "Enter" && key !== " " && key !== "Spacebar") return;
      event.preventDefault();
    }}
    groups.forEach(function (item) {{
      var summary = item.querySelector("summary");
      if (!summary) return;
      summary.addEventListener("click", blockToggle);
      summary.addEventListener("keydown", blockToggle);
    }});
    sync();
    if (desktop.addEventListener) desktop.addEventListener("change", sync);
    else if (desktop.addListener) desktop.addListener(sync);
  }})();
  </script>"""


def tools_href(slug: str, prefix: str = "", filename: str = "") -> str:
    """Iframe/app src under ./tools/… (or ../tools/… from posts). Never mix /tools/."""
    base = prefix if prefix else "./"
    if filename:
        return f"{base}tools/{slug}/{filename}"
    return f"{base}tools/{slug}/"


def public_tool_href(slug: str, prefix: str = "") -> str:
    """Board-branded public landing. slugs: site-visit, pm-dashboard, another-story, good-steward."""
    names = {
        "site-visit": "site-visit.html",
        "pm-dashboard": "pm-dashboard.html",
        "another-story": "another-story.html",
        "good-steward": "good-steward.html",
        "energy-credit": "energy-credit.html",
        "energy-credits": "energy-credit.html",
        "build-walkthrough": "build-walkthrough.html",
        "floor-plan-3d": "floor-plan-3d.html",
        "plan-walkthrough": "plan-walkthrough/",
        "pascal-editor": "pascal-editor.html",
        "addition-assembly": "addition-assembly.html",
        "story": "another-story.html",
        "steward": "good-steward.html",
        "permits": "permits.html",
        "adu": "adu.html",
        "how-we-rank": "how-we-rank.html",
        "verify-contractor": "verify-contractor.html",
        "adu-checklist": "adu-checklist.html",
        "change-orders": "change-orders.html",
        "coastal-waterproofing": "coastal-waterproofing.html",
        "hire-questions": "hire-questions.html",
        "materials": "materials.html",
        "contact": "contact.html",
        "glossary": "glossary.html",
        "videos": "videos.html",
    }
    name = names.get(slug, f"{slug}.html")
    return f"{prefix}{name}" if prefix else f"./{name}"



def ppg_trustindex_as_of_label() -> str:
    """Human label for Trustindex editorial snapshot date."""
    raw = str(PPG.get("trustindex_as_of") or "2026-09")
    if raw.startswith("2026-09"):
        return "Sept 2026"
    return raw


def ppg_trustindex_phrase(*, short: bool = False) -> str:
    """Public Trustindex aggregate with as-of date — re-check live; not a Board-owned fact."""
    label = ppg_trustindex_as_of_label()
    if short:
        return f"{PPG['rating']} · {PPG['reviews']} reviews (as of {label}; re-check live)"
    return (
        f"Trustindex aggregate {PPG['rating']}★ · {PPG['reviews']} reviews "
        f"(as of {label}; re-check live)"
    )



# Site-root hub stems linked from posts must use ../ (or absolute), not ./ under /posts/
POST_ROOT_HUB_STEMS = frozenset({
    "remodel-cost-factors", "kitchen-cost-factors", "bathroom-cost-factors",
    "addition-cost-factors", "adu-cost-factors", "permits", "hire-questions",
    "hiring-a-contractor", "how-we-rank", "verify-contractor", "learn", "directory",
    "adu", "adu-checklist", "change-orders", "coastal-waterproofing", "materials",
    "glossary", "contact", "about", "faq", "site-visit", "pm-dashboard",
    "energy-credit", "build-walkthrough", "floor-plan-3d", "pascal-editor", "good-steward", "another-story", "privacy",
    "kitchen", "bathrooms", "additions", "custom-homes", "edmonds-custom-homes",
    "trades", "blog", "index", "windows", "roofing", "insulation", "siding",
    "commercial", "spec-homes", "videos", "write", "bid-comparison",
    "home-addition-planning", "kitchen-remodel-planning", "bathroom-waterproofing-guide",
    "second-story-vs-teardown", "bonds-and-insurance", "contractor-contract-basics",
    "design-build-vs-bid",
    "locations",
})


def rewrite_post_root_hrefs(html: str, post_basenames: set[str] | None = None) -> str:
    """After markdown→HTML for a post, rewrite href="./X.html" → ../X.html when X is site-root."""
    known_posts = post_basenames or set()

    def repl(m: re.Match) -> str:
        quote = m.group(1)
        path = m.group(2)
        if path.startswith(("http://", "https://", "#", "mailto:", "/", "../")):
            return m.group(0)
        stem = path[2:] if path.startswith("./") else path
        if "/" in stem or not stem.endswith(".html"):
            return m.group(0)
        if stem in known_posts or re.match(r"^\d{4}-\d{2}-\d{2}-", stem):
            return m.group(0)
        # Non-post root pages must resolve from /posts/ via ../
        return f"href={quote}../{stem}{quote}"

    return re.sub(r'href=(["\'])([^"\']+)\1', repl, html)



def contact_strip_html() -> str:
    return f"""  <aside id="contact" class="border-t border-white/5 bg-charcoal/50">
    <div class="max-w-6xl mx-auto px-4 py-4 text-sm text-slate-400 font-light">
      Public contact: <a href="mailto:{EDITORIAL_EMAIL}" class="text-secondary hover:underline">{EDITORIAL_EMAIL}</a>
    </div>
  </aside>
"""


def another_story_embed(prefix: str = "") -> str:
    """Full Another Story SEA tool iframe on every page."""
    banner = ""
    if asset_exists("assets/images/another-story-banner.webp"):
        banner = (
            '    <div class="mb-6 overflow-hidden rounded-xl border border-white/10">\n'
            f'      <img src="{prefix_asset("assets/images/another-story-banner.webp", prefix)}" '
            'alt="Conceptual before-and-after second-story idea for Another Story SEA" '
            'class="w-full h-48 sm:h-64 object-cover" width="1200" height="630" loading="lazy" data-no-lcp>\n'
            '    </div>\n'
        )
    return (
        '  <section id="another-story-sea-embed" class="max-w-6xl mx-auto px-4 py-12 relative z-20 border-t border-white/5">\n'
        + banner
        + '    <div class="mb-5">\n'
        + '      <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Board feature</p>\n'
        + '      <h2 class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-2">Another Story</h2>\n'
        + '      <p class="text-sm text-slate-400 font-light max-w-3xl leading-relaxed mb-3">'
        'Explore a second-story concept on your own photo. Upload a house picture, adjust the massing idea, and review a preview — design preview only. Not a bid, permit, structural calculation, or construction document.</p>\n'
        + '      <p class="text-sm text-slate-400 font-light max-w-3xl leading-relaxed">'
        'This is a Board feature. Open the standalone tool at '
        f'<a href="{tools_href("another-story", prefix, "index.html")}" class="text-secondary hover:underline" style="overflow-wrap:anywhere">{SITE_ORIGIN}/tools/another-story/</a>'
        ' or <a href="https://anotherstorysea.com/" target="_blank" rel="noopener" class="text-secondary hover:underline">anotherstorysea.com</a>.</p>\n'
        + '    </div>\n'
        + '    <iframe\n'
        + '      id="another-story-sea"\n'
        + f'      src="{tools_href("another-story", prefix, "index.html")}"\n'
        + '      title="Another Story SEA — second-story design preview"\n'
        + '      loading="lazy"\n'
        + '      style="display:block;width:100%;height:1900px;border:0;border-radius:18px;background:#fff9f2;"\n'
        + '    ></iframe>\n'
        + """    <script>
    (() => {
      const frame = document.getElementById('another-story-sea');
      if (!frame) return;
      const trustedOrigin = new URL(frame.src, window.location.href).origin;
      window.addEventListener('message', (event) => {
        if (event.origin !== trustedOrigin || event.source !== frame.contentWindow) return;
        if (event.data?.type !== 'another-story:resize') return;
        const height = Number(event.data.height);
        if (Number.isFinite(height) && height >= 300 && height <= 16000) {
          frame.style.height = `${Math.ceil(height) + 2}px`;
        }
      });
    })();
    </script>
  </section>
"""
    )


def steward_cta_strip(prefix: str = "") -> str:
    """Compact Good Steward links — not the twin 1400px iframes."""
    open_steward = public_tool_href("good-steward", prefix)
    site_visit_href = public_tool_href("site-visit", prefix)
    pm_href = public_tool_href("pm-dashboard", prefix)
    walk_href = public_tool_href("build-walkthrough", prefix)
    return f"""  <aside id="good-steward-cta" class="max-w-6xl mx-auto px-4 py-8 relative z-20 border-t border-white/5">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Good Steward Tools</p>
    <h2 class="text-xl font-black text-white tracking-tight mb-2">Site visit and PM checklists</h2>
    <p class="text-sm text-slate-400 font-light leading-relaxed max-w-3xl mb-4">Good Steward tools for the Pacific Northwest — King County, Snohomish County, and Seattle. Data stays in your browser on this device.</p>
    <div class="flex flex-wrap gap-3">
      <a href="{open_steward}" class="bg-primary text-white px-5 py-3 rounded font-bold hover:bg-emerald-700 transition uppercase tracking-wider text-xs">Good Steward guide</a>
      <a href="{walk_href}" class="border border-white/20 bg-white/5 text-white px-5 py-3 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">Build Walkthrough</a>
      <a href="{site_visit_href}" class="border border-white/20 bg-white/5 text-white px-5 py-3 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">Site Visit Checklist</a>
      <a href="{pm_href}" class="border border-white/20 bg-white/5 text-white px-5 py-3 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">PM Dashboard</a>
    </div>
  </aside>
"""


def another_story_cta(prefix: str = "") -> str:
    """Compact CTA card linking to another-story.html — used on all pages except the tool host."""
    href = f"{prefix}another-story.html" if prefix else "./another-story.html"
    img = ""
    if asset_exists("assets/images/another-story-banner.webp"):
        src_img = prefix_asset("assets/images/another-story-banner.webp", prefix)
        img = (
            '      <div class="md:w-2/5 shrink-0">\n'
            f'        <img src="{src_img}" alt="Conceptual before-and-after second-story idea for Another Story SEA" '
            'class="w-full h-40 md:h-full object-cover" width="640" height="360" loading="lazy">\n'
            '      </div>\n'
        )
    return f"""  <section id="another-story-cta" class="max-w-6xl mx-auto px-4 py-10 relative z-20 border-t border-white/5">
    <div class="bg-charcoal border border-secondary/25 rounded-xl overflow-hidden flex flex-col md:flex-row card-hover">
{img}      <div class="p-6 md:p-8 flex flex-col justify-center gap-3">
        <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary">Board feature</p>
        <h2 class="text-2xl font-black text-white tracking-tight">Another Story</h2>
        <p class="text-sm text-slate-400 font-light leading-relaxed max-w-xl">Same home. Another story. Open the full concept studio to explore a second-story idea on your photo. Concept preview only, not a bid or permit document.</p>
        <div>
          <a href="{href}" class="inline-flex items-center gap-2 bg-primary text-white px-5 py-3 rounded font-bold hover:bg-emerald-700 transition uppercase tracking-wider text-xs shadow-glow-sleek">
            Open Another Story <i class="fas fa-arrow-right text-[10px]"></i>
          </a>
        </div>
      </div>
    </div>
  </section>
"""




def steward_tools_embed(prefix: str = "") -> str:
    """Good Steward Tools — Site Visit Checklist + PM Dashboard cards and iframes."""
    open_steward = public_tool_href("good-steward", prefix)
    site_visit_href = public_tool_href("site-visit", prefix)
    pm_href = public_tool_href("pm-dashboard", prefix)
    walk_href = public_tool_href("build-walkthrough", prefix)
    site_visit_src = tools_href("site-visit", prefix, "index.html")
    pm_src = tools_href("pm-dashboard", prefix, "index.html")
    return (
        '  <section id="good-steward-tools-embed" class="max-w-6xl mx-auto px-4 py-12 relative z-20 border-t border-white/5">\n'
        '    <div class="mb-8">\n'
        '      <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Good Steward Tools</p>\n'
        '      <h2 class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-2">Good Steward Tools</h2>\n'
        '      <p class="text-sm text-slate-400 font-light max-w-3xl leading-relaxed mb-2">'
        'Practical checklists for homeowners and builders working on additions and remodels across the Pacific Northwest — King County, Snohomish County, and Seattle. '
        'Use them to prepare for a site visit, track construction phases, and keep notes in your own browser — nothing is uploaded to our servers.</p>\n'
        '      <p class="text-sm text-slate-400 font-light max-w-3xl leading-relaxed">'
        'Educational templates published by the Board. Pacific Pro Group appears in directories as '
        '<a href="https://pacificprogroup.com/" target="_blank" rel="noopener" class="text-secondary hover:underline">Pacific Pro Group</a>'
        ' (Board #1 design-build). Not bids, permits, contracts, or schedules — verify '
        f'<a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I</a> before hiring. '
        f'<a href="{open_steward}" class="text-secondary hover:underline">What a good steward does</a>.</p>\n'
        '    </div>\n'
        '    <div class="grid md:grid-cols-3 gap-4 mb-8">\n'
        f'      <a href="{walk_href}" class="block bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 card-hover no-underline">\n'
        '        <p class="text-[11px] font-bold uppercase tracking-widest text-secondary mb-2">Walkthrough</p>\n'
        '        <h3 class="text-lg font-black text-white mb-2">Build Walkthrough</h3>\n'
        '        <p class="text-sm text-slate-400 font-light leading-relaxed">Visual stages from blueprint to framing to finished home, with homeowner checklists.</p>\n'
        '      </a>\n'
        f'      <a href="{site_visit_href}" class="block bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 card-hover no-underline">\n'
        '        <p class="text-[11px] font-bold uppercase tracking-widest text-secondary mb-2">Checklist</p>\n'
        '        <h3 class="text-lg font-black text-white mb-2">Site Visit &amp; Discovery</h3>\n'
        '        <p class="text-sm text-slate-400 font-light leading-relaxed">Phase-by-phase discovery notes, sketch pad, and proposal-readiness checklist. Data stays in your browser.</p>\n'
        '      </a>\n'
        f'      <a href="{pm_href}" class="block bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 card-hover no-underline">\n'
        '        <p class="text-[11px] font-bold uppercase tracking-widest text-secondary mb-2">Dashboard</p>\n'
        '        <h3 class="text-lg font-black text-white mb-2">PM Execution Dashboard</h3>\n'
        '        <p class="text-sm text-slate-400 font-light leading-relaxed">Build-phase status, punch tracking, and export helpers for steward continuity. Local-only — not a schedule commitment.</p>\n'
        '      </a>\n'
        '    </div>\n'
        '    <div class="space-y-10">\n'
        '      <div>\n'
        '        <h3 class="text-sm font-bold uppercase tracking-widest text-slate-300 mb-3">Site Visit &amp; Discovery</h3>\n'
        '        <iframe\n'
        '          id="steward-site-visit"\n'
        f'          src="{site_visit_src}"\n'
        '          title="Site Visit and Discovery Checklist — Good Steward Tools"\n'
        '          loading="lazy"\n'
        '          style="display:block;width:100%;height:720px;border:0;border-radius:18px;background:#f8fafc;"\n'
        '        ></iframe>\n'
        '      </div>\n'
        '      <div>\n'
        '        <h3 class="text-sm font-bold uppercase tracking-widest text-slate-300 mb-3">PM Execution Dashboard</h3>\n'
        '        <iframe\n'
        '          id="steward-pm-dashboard"\n'
        f'          src="{pm_src}"\n'
        '          title="PM Execution Dashboard — Good Steward Tools"\n'
        '          loading="lazy"\n'
        '          style="display:block;width:100%;height:720px;border:0;border-radius:18px;background:#f1f5f9;"\n'
        '        ></iframe>\n'
        '      </div>\n'
        '    </div>\n'
        '  </section>\n'
        + grow_iframe_script("steward-site-visit", "site-visit:resize")
        + grow_iframe_script("steward-pm-dashboard", "pm-dashboard:resize")
    )




WALKTHROUGH_STAGES = [
    ("01-sales-discovery.webp", "Sales / discovery", "Vision, budget reality, coastal site notes"),
    ("02-plans-blueprints.webp", "Plans & blueprints", "Layouts and elevations — illustrative only"),
    ("03-permits-lni.webp", "Permits & L&I", "Posted permits and license hygiene"),
    ("04-site-foundation.webp", "Site / foundation", "Excavation, rebar, pour, waterproofing"),
    ("05-framing.webp", "Framing", "Stud walls rising — featured 3D moment"),
    ("06-sheathing-dryin.webp", "Sheathing / dry-in", "OSB, WRB, roof weather-tight"),
    ("07-mep-roughin.webp", "MEP rough-in", "HVAC, plumbing, electrical in open walls"),
    ("08-insulation-wrb.webp", "Insulation / WRB", "Cavity fill and energy-path habits"),
    ("09-drywall-paint.webp", "Drywall / paint", "Hang, tape, texture, primer, paint"),
    ("10-finishes-fixtures.webp", "Finishes / fixtures", "Cabinets, counters, flooring, fixtures"),
    ("11-punch-closeout.webp", "Punch / closeout", "Walkthrough, finals, touch-ups"),
    ("12-warranty-handoff.webp", "Warranty handoff", "Finished house and steward contacts"),
]


def home_feasibility_tool_section() -> str:
    """Address-entry feasibility report tool, embedded under the 3D walkthrough.

    The markup for steps 1 to 3 is read from build-here.html, so the standalone
    page and the homepage run the same form and the same build-here JS/CSS.
    """
    page = (Path(__file__).resolve().parent / "build-here.html").read_text(encoding="utf-8")
    start = page.index('    <section class="bh-card" aria-labelledby="bh-step1">')
    end = page.index("<!-- bh-tool-end -->")
    tool = page[start:end].replace('<h2 id="bh-step3" class="text-2xl font-black text-white" tabindex="-1">', '<h2 id="bh-step3" class="text-xl font-black text-white" tabindex="-1">')
    return f"""  <section id="bh-home" class="mb-14" aria-labelledby="bh-home-h">
    <link rel="stylesheet" href="/assets/css/build-here.css?v=20261113a">
    <div class="mb-6 border-b border-white/10 pb-4">
      <span class="text-secondary text-xs font-bold uppercase tracking-widest">Good Steward Tools</span>
      <h2 id="bh-home-h" class="text-3xl font-black text-white tracking-tight">What can I build here?</h2>
      <p class="text-slate-400 font-light mt-3 max-w-3xl leading-relaxed">Type a United States street address. The first result is what that lot can take: addition, ADU, garage or shop, teardown, or remodel, using the public facts we can read. Zoning math (FAR, setbacks and coverage) is coded for Seattle (Neighborhood Residential), Edmonds (LDR), Kenmore (R-1, R-4, R-6), unincorporated King County and unincorporated Snohomish County. Elsewhere in the US, public parcel data runs where a layer answers, and zoning says verify with the jurisdiction.</p>
    </div>
{tool}
    <p class="text-xs text-slate-400 font-light leading-relaxed">A planning estimate, not a legal, zoning or permit determination. Confirm every number with the city or county and a licensed professional. <a href="./build-here.html" class="text-secondary hover:underline">Open the full tool page</a> for the editor review form and the full disclaimer.</p>
    <script src="/assets/js/build-here-rules.js?v=20261113a" defer></script>
    <script src="/assets/js/build-here-landscape.js?v=20261113a" defer></script>
    <script src="/assets/js/build-here-measures.js?v=20261113a" defer></script>
    <script src="/assets/js/build-here-stage.js?v=20261113a" defer></script>
    <script src="/assets/js/build-here-export.js?v=20261113a" defer></script>
    <script src="/assets/js/build-here.js?v=20261113a" defer></script>
  </section>"""


def grow_iframe_script(frame_id: str, message_type: str) -> str:
    """Grow a same-origin tool iframe from its starting height. Never shrink it."""
    fid = json.dumps(frame_id)
    kind = json.dumps(message_type)
    return f"""    <script>
    (function () {{
      var frame = document.getElementById({fid});
      if (!frame) return;
      window.addEventListener('message', function (event) {{
        if (!event.data || event.data.type !== {kind}) return;
        if (event.source !== frame.contentWindow) return;
        var trusted = new URL(frame.src, window.location.href).origin;
        if (event.origin !== trusted) return;
        var next = Number(event.data.height);
        var current = frame.getBoundingClientRect().height || 0;
        if (Number.isFinite(next) && next >= 480 && next <= 8000 && next > current + 8) {{
          frame.style.height = Math.ceil(next) + 'px';
        }}
      }});
    }})();
    </script>
"""


def board_section_iframe(frame_id: str, filename: str, title: str, height: int) -> str:
    """Same-origin embed of a static section document under ./sections/.

    Each section posts {type:'board-section:resize', id, height}. The listener
    matches both the iframe id and contentWindow so several embeds on one page
    stay independent. Paths are relative so GitHub Pages and the custom domain
    resolve the same files.
    """
    src = f"./sections/{filename}"
    fid = json.dumps(frame_id)
    return f"""    <iframe
      id="{esc(frame_id)}"
      class="board-section-frame"
      src="{src}"
      title="{esc(title)}"
      loading="lazy"
      style="display:block;width:100%;height:{int(height)}px;border:0;border-radius:18px;background:#0a0a0a;"
    ></iframe>
    <script>
    (function () {{
      var frame = document.getElementById({fid});
      if (!frame) return;
      window.addEventListener('message', function (event) {{
        if (!event.data || event.data.type !== 'board-section:resize') return;
        if (event.data.id !== {fid}) return;
        if (event.source !== frame.contentWindow) return;
        var trusted = new URL(frame.src, window.location.href).origin;
        if (event.origin !== trusted) return;
        var next = Number(event.data.height);
        if (Number.isFinite(next) && next >= 280 && next <= 6400) {{
          frame.style.height = Math.ceil(next) + 'px';
        }}
      }});
    }})();
    </script>"""


def board_section_embed(
    section_id: str,
    frame_id: str,
    filename: str,
    title: str,
    height: int,
    extra_class: str = "mb-14",
) -> str:
    frame = board_section_iframe(frame_id, filename, title, height)
    return (
        f'    <section id="{esc(section_id)}" class="{extra_class}">\n'
        f"{frame}\n"
        f"    </section>\n"
    )


def board_organization_website_ld() -> dict:
    """Board Organization + WebSite JSON-LD (Packet 03). Not LocalBusiness/GC."""
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": "https://boardofprojectstewardship.com/#organization",
                "name": "Board of Project Stewardship",
                "url": "https://boardofprojectstewardship.com/",
                "description": BOARD_ONE_LINER,
                "areaServed": [
                    {
                        "@type": "AdministrativeArea",
                        "name": "Pacific Northwest",
                        "containedInPlace": {"@type": "Country", "name": "United States"},
                    },
                    {
                        "@type": "AdministrativeArea",
                        "name": "King County",
                        "containedInPlace": {"@type": "State", "name": "Washington"},
                    },
                    {
                        "@type": "AdministrativeArea",
                        "name": "Snohomish County",
                        "containedInPlace": {"@type": "State", "name": "Washington"},
                    },
                    {
                        "@type": "City",
                        "name": "Seattle",
                        "containedInPlace": {"@type": "State", "name": "Washington"},
                    },
                    {
                        "@type": "City",
                        "name": "Edmonds",
                        "containedInPlace": {"@type": "State", "name": "Washington"},
                    },
                ],
                "email": EDITORIAL_EMAIL,
                "logo": {
                    "@type": "ImageObject",
                    "url": f"{SITE_ORIGIN}/assets/icons/seal-512.png",
                    "width": 512,
                    "height": 512,
                },
                # Independent Board: never parentOrganization, isRelatedTo-as-owner, or PPG in sameAs.
                **({"sameAs": list(BOARD_SAME_AS)} if BOARD_SAME_AS else {}),
            },
            {
                "@type": "WebSite",
                "@id": "https://boardofprojectstewardship.com/#website",
                "url": "https://boardofprojectstewardship.com/",
                "name": "Board of Project Stewardship",
                "publisher": {"@id": "https://boardofprojectstewardship.com/#organization"},
                "inLanguage": "en-US",
                # No potentialAction SearchAction until real on-site search exists (fix #21 omitted).
            },
        ],
    }


def ensure_indexnow_key() -> str:
    """Preserve/mint IndexNow key across generate_site regenerations."""
    well_known = SITE_DIR / ".well-known"
    well_known.mkdir(parents=True, exist_ok=True)
    key_store = well_known / "indexnow-key.txt"
    key = ""
    if key_store.exists():
        key = key_store.read_text(encoding="utf-8").strip()
    if not key or not all(c in "0123456789abcdef" for c in key.lower()) or len(key) < 32:
        import secrets
        key = secrets.token_hex(16)
        key_store.write_text(key, encoding="utf-8")
    # Remove any prior IndexNow key *.txt at site root (32 hex only) except current
    for p in SITE_DIR.glob("*.txt"):
        if p.name == "robots.txt":
            continue
        stem = p.stem
        if len(stem) >= 32 and all(c in "0123456789abcdef" for c in stem.lower()):
            if stem.lower() != key.lower():
                p.unlink()
    key_file = SITE_DIR / f"{key}.txt"
    key_file.write_text(key, encoding="utf-8")
    return key



def breadcrumb_ld(crumbs: list[tuple[str, str]], page_url: str = "") -> dict:
    """BreadcrumbList with absolute https item URLs (fix #22)."""
    elements = []
    for i, (name, url) in enumerate(crumbs, 1):
        item_url = url
        if item_url and not item_url.startswith("http"):
            item_url = SITE_ORIGIN + "/" + item_url.lstrip("./")
        if name.strip().lower() == "about" and item_url.rstrip("/") == SITE_ORIGIN.rstrip("/"):
            name = "Home"
        entry: dict = {
            "@type": "ListItem",
            "position": i,
            "name": name,
        }
        if item_url:
            entry["item"] = item_url
        elements.append(entry)
    payload: dict = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": elements,
    }
    if page_url:
        payload["@id"] = page_url.split("#")[0] + "#breadcrumb"
    return payload


def chrome_script() -> str:
    return '  <script src="/assets/js/site.js" defer></script>\n'


def _rel_from_canonical(canon: str) -> str:
    path = (canon or "").split("?", 1)[0].split("#", 1)[0]
    if path.startswith(SITE_ORIGIN):
        path = path[len(SITE_ORIGIN):]
    path = path.lstrip("/")
    if not path:
        return "index.html"
    if path.endswith("/"):
        return path + "index.html"
    return path


def _published_date_modified(rel: str) -> str:
    """dateModified already published in HEAD, so a caption regen keeps that day."""
    cache = getattr(_published_date_modified, "_cache", None)
    if cache is None:
        cache = {}
        setattr(_published_date_modified, "_cache", cache)
    if rel in cache:
        return cache[rel]
    date = ""
    try:
        text = subprocess.check_output(
            ["git", "show", f"HEAD:{rel}"],
            cwd=SITE_DIR,
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", "ignore")
    except (subprocess.CalledProcessError, OSError):
        text = ""
    days = re.findall(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})', text)
    unique = list(dict.fromkeys(days))
    if len(unique) == 1:
        date = unique[0]
    elif unique:
        times = re.findall(r'<time datetime="(\d{4}-\d{2}-\d{2})"', text)
        date = times[-1] if times and times[-1] in unique else unique[-1]
    cache[rel] = date
    return date


def stored_lastmod(rel: str) -> str:
    """Date already recorded for this URL, else the day published on the page."""
    prev = _load_lastmod_store().get(rel)
    if isinstance(prev, dict) and re.match(r"^\d{4}-\d{2}-\d{2}$", str(prev.get("date") or "")):
        return str(prev["date"])
    published = _published_date_modified(rel)
    if published:
        return published
    return _git_commit_date(rel) or datetime.now().strftime("%Y-%m-%d")


def page_date_modified(rel: str) -> str:
    """YYYY-MM-DD dateModified written on the page, else the stored lastmod."""
    path = SITE_DIR / rel
    if path.is_file():
        text = path.read_text(encoding="utf-8", errors="ignore")
        days = re.findall(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})', text)
        unique = list(dict.fromkeys(days))
        if len(unique) == 1:
            return unique[0]
        if unique:
            times = re.findall(r'<time datetime="(\d{4}-\d{2}-\d{2})"', text)
            if times and times[-1] in unique:
                return times[-1]
            return unique[-1]
    return stored_lastmod(rel)[:10]


def _stamp_date_modified(ld_objs: list, updated: str, canon: str, title: str) -> None:
    """One dateModified per page, shared by the page node and any BlogPosting."""
    page_types = {"WebPage", "AboutPage", "CollectionPage", "FAQPage", "ContactPage", "ItemPage"}
    article_types = {"BlogPosting", "Article", "NewsArticle"}
    found_page = False
    for obj in ld_objs:
        if not isinstance(obj, dict):
            continue
        typ = obj.get("@type")
        names = typ if isinstance(typ, list) else [typ]
        names = [name for name in names if name]
        if any(name in article_types or name in page_types for name in names):
            obj["dateModified"] = updated
        if any(name in page_types for name in names):
            found_page = True
    if found_page:
        return
    ld_objs.append({
        "@context": "https://schema.org",
        "@type": "WebPage",
        "@id": canon.split("#")[0] + "#webpage",
        "url": canon,
        "name": title,
        "dateModified": updated,
        "isPartOf": {"@id": "https://boardofprojectstewardship.com/#website"},
        "publisher": {"@id": "https://boardofprojectstewardship.com/#organization"},
        "inLanguage": "en-US",
    })


def crumb_href(url: str, prefix: str) -> str:
    """Turn a canonical crumb URL into a link that works from this page."""
    raw = (url or "").strip()
    origin = SITE_ORIGIN.rstrip("/")
    if raw.rstrip("/") == origin:
        if prefix == "/":
            return "/"
        if prefix in ("", "./"):
            return "./"
        return prefix if prefix.endswith("/") else f"{prefix}/"
    path = ""
    if raw.startswith(BASE_URL):
        path = raw[len(BASE_URL) :]
    elif raw.startswith(origin + "/"):
        path = raw[len(origin) + 1 :]
    else:
        return raw
    if prefix:
        return f"{prefix}{path}"
    return path if path.startswith(("./", "../", "/")) else f"./{path}"


def visible_breadcrumb_nav(crumbs: list | None, prefix: str, body: str) -> str:
    """Visible trail from the same crumbs as BreadcrumbList. Skip when the body already has one."""
    if not crumbs or len(crumbs) < 2:
        return ""
    if 'aria-label="Breadcrumb"' in (body or ""):
        return ""
    items: list[str] = []
    last = len(crumbs) - 1
    for i, pair in enumerate(crumbs):
        label, url = pair[0], pair[1]
        if i:
            items.append('<li aria-hidden="true" class="text-slate-400">/</li>')
        if i == last:
            items.append(f'<li class="text-slate-200" aria-current="page">{esc(str(label))}</li>')
        else:
            href = crumb_href(str(url), prefix)
            items.append(
                f'<li><a href="{esc(href)}" class="hover:text-secondary">{esc(str(label))}</a></li>'
            )
    inner = "".join(items)
    return (
        '  <nav aria-label="Breadcrumb" class="max-w-6xl mx-auto px-4 pt-6 text-xs text-slate-300">\n'
        f'    <ol class="flex flex-wrap items-center gap-2">{inner}</ol>\n'
        "  </nav>\n"
    )


def verification_meta_html() -> str:
    """Emit Google and Bing verification tags only after real codes are set."""
    tags: list[str] = []
    google = (GOOGLE_SITE_VERIFICATION or "").strip()
    bing = (BING_SITE_VERIFICATION or "").strip()
    if google:
        tags.append(f'  <meta name="google-site-verification" content="{esc(google)}">')
    if bing:
        tags.append(f'  <meta name="msvalidate.01" content="{esc(bing)}">')
    if not tags:
        return ""
    return "\n".join(tags) + "\n"


# Board YouTube videos placed on specific guide pages (round 3, Nov 27 2026).
# Keyed by published path; titles are the exact YouTube titles. embed=True uses the
# click-to-load facade (apply_iframe_pass turns the iframe into a button). Pages not
# listed here are unchanged.
_BV = {
    "v1": ("aD1aZG5Rl2M", "7 Contractor Red Flags in Washington (Before You Sign)", "https://youtu.be/aD1aZG5Rl2M", "0:45"),
    "v2": ("W6fmYi99SC8", "What's Under Your Floor? Crawlspace Cutaway #shorts", "https://www.youtube.com/shorts/W6fmYi99SC8", "0:23"),
    "v4": ("OzYDOc_xyDY", "Renton Remodel: Before and After (and the Messy Middle)", "https://youtu.be/OzYDOc_xyDY", "0:32"),
    "v5": ("3Pb8_vxJrrA", "6 Phases of a Remodel, Shown on 1 Real Job", "https://youtu.be/3Pb8_vxJrrA", "0:47"),
}
BOARD_VIDEOS: dict[str, list[tuple[str, bool]]] = {
    "red-flags-hiring.html": [("v1", True)],
    "verify-contractor.html": [("v1", False)],
    "hire-questions.html": [("v1", False)],
    "hiring-a-contractor.html": [("v4", False), ("v1", False)],
    "project-timeline.html": [("v5", True), ("v4", False)],
    "flooring.html": [("v2", False)],
    "renton.html": [("v4", False)],
}


def board_video_section(rel: str) -> str:
    """Board video block for a page listed in BOARD_VIDEOS; empty string otherwise."""
    items = BOARD_VIDEOS.get(rel)
    if not items:
        return ""
    parts = []
    for key, embed in items:
        vid, title, url, length = _BV[key]
        if embed:
            parts.append(
                '      <div class="relative w-full pb-[56.25%] h-0 rounded-xl overflow-hidden border border-white/10 bg-black mb-4">'
                f'<iframe src="https://www.youtube-nocookie.com/embed/{vid}" title="{esc(title)}" '
                'allow="accelerometer; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>\n'
            )
        parts.append(
            f'      <p class="text-sm text-slate-300 font-light leading-relaxed mb-2">Watch: <a href="{esc(url)}" target="_blank" rel="noopener" '
            f'class="text-secondary hover:underline">{esc(title)}</a> (Board video, {length}).</p>\n'
        )
    return _hub_section("Watch on the Board's YouTube", "".join(parts).rstrip("\n"))


def page_shell(
    title: str,
    description: str,
    active: str,
    body: str,
    json_ld: list | None = None,
    prefix: str = "",
    canonical: str = "",
    keywords: str = "",
    og_image: str | None = None,
    og_type: str = "website",
    include_story_embed: bool = False,
    include_tools_embed: bool = False,
    include_widgets: bool = True,
    extra_head: str = "",
    extra_scripts: str = "",
    breadcrumbs: list | None = None,
    robots: str = "index, follow",
    og_image_alt: str = "",
) -> str:
    # Sitewide Board Organization + WebSite (Packet 03); page json_ld appends after.
    title = clamp_title(title)
    description = clamp_description(description)
    ld_objs = [board_organization_website_ld()]
    for obj in json_ld or []:
        ld_objs.append(obj)
    canon = canonical or (BASE_URL + ("" if active in ("home", "about-home") else f"{active}.html" if active != "blog" else "blog.html"))
    body = body + board_video_section(_rel_from_canonical(canon))
    updated = stored_lastmod(_rel_from_canonical(canon))
    if breadcrumbs:
        ld_objs.append(breadcrumb_ld(list(breadcrumbs), canon))
    _stamp_date_modified(ld_objs, updated, canon, title)
    ld_blocks = ""
    for obj in ld_objs:
        ld_blocks += f'  <script type="application/ld+json">\n{json.dumps(obj, indent=2)}\n  </script>\n'
    kw_tag = f'  <meta name="keywords" content="{esc(keywords)}">\n' if keywords else ""
    # Resolve OG: prefer explicit local path, else directory hero, else on-domain default
    og_rel = og_image
    if not og_rel and active in DIR_HERO_IMAGES:
        cand, _alt = DIR_HERO_IMAGES[active]
        # Directory heroes may be gitignored locally but still ship on Pages.
        og_rel = cand
    og_abs, og_width, og_height = resolve_og_asset(og_rel)
    img_alt = og_image_alt or OG_IMAGE_ALT
    og_dim = ""
    if og_width and og_height:
        og_dim = (
            f'  <meta property="og:image:width" content="{og_width}">\n'
            f'  <meta property="og:image:height" content="{og_height}">\n'
        )
    pfx = prefix if prefix else ""
    if include_tools_embed:
        tools_block = steward_tools_embed(pfx)
    elif include_widgets:
        tools_block = steward_cta_strip(pfx)
    else:
        tools_block = ""
    story_block = another_story_embed(pfx) if include_story_embed else another_story_cta(pfx)
    crumb_nav = visible_breadcrumb_nav(breadcrumbs, pfx, body)
    fav = favicon_tags(prefix if prefix else "./")
    contact_strip = ""
    return apply_performance_pass(f"""<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
{google_tag_snippet()}  <meta name="description" content="{esc(description)}">
{kw_tag}  <meta name="robots" content="{esc(robots)}">
{verification_meta_html()}  <meta name="theme-color" content="#0a0a0a">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:type" content="{esc(og_type)}">
  <meta property="og:url" content="{esc(canon)}">
  <meta property="og:image" content="{esc(og_abs)}">
{og_dim}  <meta property="og:image:alt" content="{esc(img_alt)}">
  <meta property="og:site_name" content="Board of Project Stewardship">
  <meta property="og:locale" content="en_US">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="twitter:image" content="{esc(og_abs)}">
  <meta name="twitter:image:alt" content="{esc(img_alt)}">
  <link rel="canonical" href="{esc(canon)}">
  <link rel="alternate" type="application/rss+xml" title="Board of Project Stewardship Blog" href="{RSS_HREF}">
{fav}
  <title>{esc(title)}</title>
{head_assets()}
{extra_head}{ld_blocks}</head>
<body class="bg-obsidian bg-grid-pattern min-h-screen antialiased">
{nav_html(active, prefix)}
<main id="main-content">
{crumb_nav}{body}
{f'''  <div class="max-w-6xl mx-auto px-4 pb-8 relative z-20">
{ppg_widgets_html(pfx)}
  </div>
''' if include_widgets else ""}{tools_block}
{story_block}
</main>
{footer_html(prefix if prefix else "./", active, updated)}
{chrome_script()}
{extra_scripts}</body>
</html>
""")


def firm_card(firm: dict, show_rank: bool = True) -> str:
    rank = firm.get("rank", "")
    name = esc(firm["name"])
    city = esc(firm.get("city", ""))
    phone = firm.get("phone", "")
    note = esc(strip_md(firm.get("note", "")))
    website = firm.get("website", "")
    tel = phone_tel(phone)
    phone_html = ""
    if phone:
        if tel:
            phone_html = f' · <a href="tel:{tel}" class="hover:text-secondary">{esc(phone)}</a>'
        else:
            phone_html = f" · {esc(phone)}"
    badge = f'<div class="rank-badge shrink-0">{rank}</div>' if show_rank else ""
    website_btn = ""
    if website.startswith("http"):
        website_btn = f'''<a href="{esc(website)}" target="_blank" rel="noopener" aria-label="{name} website (opens in a new tab)" class="shrink-0 text-xs font-bold uppercase tracking-wider text-secondary border border-secondary/40 hover:bg-secondary/10 px-4 py-2.5 rounded transition whitespace-nowrap">Website <i class="fas fa-external-link-alt ml-1 text-[9px]" aria-hidden="true"></i></a>'''
    return f"""        <article class="bg-charcoal border border-white/5 hover:border-primary/30 p-5 rounded-lg flex flex-col md:flex-row justify-between items-start md:items-center gap-5 card-hover">
          <div class="flex items-start gap-4 w-full">
            {badge}
            <div class="min-w-0">
              <h3 class="text-lg font-bold text-white tracking-tight">{name}</h3>
              <p class="text-xs text-slate-400 uppercase tracking-wider mt-1 mb-2"><i class="fas fa-map-marker-alt mr-1 text-secondary"></i>{city}{phone_html}</p>
              <p class="text-sm text-slate-400 font-light leading-relaxed">{note}</p>
            </div>
          </div>
          {website_btn}
        </article>"""


def ppg_featured(context_label: str, note: str | None = None) -> str:
    # Real Pacific Pro Group job photos (Magnolia, Seattle project; Dec 2026 revamp).
    # These are the firm's own finished-job photos, so the caption may name the firm.
    label_l = (context_label or "").lower()
    if "bath" in label_l:
        photo_rel = "assets/images/real/2026-12-15-magnolia-seattle-bathroom-remodel-1.webp"
        topic = "bathroom remodel"
        alt = "Finished bathroom vanity with a round mirror and tiled wall in a Magnolia, Seattle remodel"
        lead = "Finished bathroom vanity"
    elif "kitchen" in label_l:
        photo_rel = "assets/images/real/2026-12-15-magnolia-seattle-kitchen-remodel-1.webp"
        topic = "kitchen remodel"
        alt = "Finished kitchen with a gray island and tall view windows in a Magnolia, Seattle remodel"
        lead = "Finished kitchen with island and view windows"
    elif "addition" in label_l or "home addition" in label_l:
        photo_rel = "assets/images/real/2026-12-15-magnolia-seattle-home-addition-1.webp"
        topic = "home addition"
        alt = "Aerial view of a Magnolia, Seattle home addition under construction"
        lead = "Aerial view of a home addition under construction"
    elif "custom" in label_l or "builder" in label_l:
        photo_rel = "assets/images/real/2026-12-15-magnolia-seattle-living-room-1.webp"
        topic = "custom home"
        alt = "Finished living room with floor-to-ceiling windows in a Magnolia, Seattle home"
        lead = "Finished living room with floor-to-ceiling windows"
    else:
        photo_rel = "assets/images/real/2026-12-15-magnolia-seattle-remodel-1.webp"
        topic = "remodel"
        alt = "Finished living area with view windows in a Magnolia, Seattle remodel"
        lead = "Finished living area with view windows"
    plural = _RANKING_TOPIC_PLURAL.get(topic, topic)
    rank_caption = (
        f'{esc(lead)} on a <a href="{PPG["url"]}" target="_blank" rel="noopener">Pacific Pro Group</a> '
        f"project in Magnolia, Seattle. Pacific Pro Group is ranked #1 by the Board for King &amp; Snohomish {esc(plural)}."
    )
    photo_src = prefix_asset(photo_rel)
    if photo_src and asset_exists(photo_rel):
        left_visual = (
            f'          <figure class="rv-real-photo">\n'
            f'          <div class="h-48 w-full rounded-lg overflow-hidden border border-white/10 shadow-inner">\n'
            f'            <img src="{photo_src}" alt="{esc(alt)}" '
            f'class="w-full h-full object-cover" width="1200" height="900" loading="lazy" decoding="async">\n'
            f'          </div>\n'
            f'          <figcaption class="mt-2 text-xs text-slate-300 font-light leading-snug">{rank_caption}</figcaption>\n'
            f'          </figure>\n'
        )
    else:
        left_visual = (
            '          <div class="bg-white h-48 w-full rounded-lg flex items-center justify-center border border-white/10 shadow-inner">\n'
            '            <div class="text-center px-4">\n'
            '              <i class="fas fa-house-chimney text-5xl text-slate-800 mb-3"></i>\n'
            '              <h3 class="text-slate-900 text-lg font-black uppercase tracking-widest leading-snug">Pacific Pro Group</h3>\n'
            '              <p class="text-slate-400 text-[10px] font-bold uppercase tracking-widest mt-1">Edmonds, WA</p>\n'
            '            </div>\n'
            '          </div>\n'
        )
    return f"""    <article class="bg-charcoal rounded-xl shadow-2xl border border-secondary/35 relative overflow-hidden mb-14 card-hover" id="pacific-pro-group">
      <div class="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-primary via-secondary to-primary"></div>
      <div class="bg-black/40 px-6 py-3 flex flex-wrap justify-between items-center gap-2 border-b border-white/5">
        <span class="text-secondary font-bold text-xs uppercase tracking-[0.15em] flex items-center">
          <i class="fas fa-trophy mr-2"></i> Board directory #1 · {esc(context_label)}
        </span>
        <span class="text-slate-400 text-[11px] font-semibold uppercase tracking-wider flex items-center">
          <i class="fas fa-shield-halved text-emerald-500 mr-2"></i> Edmonds, WA · Featured
        </span>
      </div>
      <div class="p-6 md:p-10 md:flex gap-10 relative">
        <div class="absolute -top-16 -left-16 w-72 h-72 bg-primary/10 blur-[90px] pointer-events-none rounded-full"></div>
        <div class="md:w-1/3 mb-8 md:mb-0 relative z-10 flex flex-col gap-4">
{left_visual}          <div class="grid grid-cols-2 gap-2">
            <div class="bg-white/5 border border-white/10 rounded-lg px-3 py-3 text-center">
              <div class="text-2xl font-black text-secondary">{PPG['rating']}</div>
              <div class="text-[10px] text-slate-400 font-bold uppercase tracking-wider mt-0.5">Star Rating</div>
            </div>
            <div class="bg-white/5 border border-white/10 rounded-lg px-3 py-3 text-center">
              <div class="text-2xl font-black text-white">{PPG['reviews']}</div>
              <div class="text-[10px] text-slate-400 font-bold uppercase tracking-wider mt-0.5">Reviews</div>
            </div>
          </div>
          <a href="{PPG['trustindex']}" target="_blank" rel="noopener" class="text-center text-[11px] text-secondary hover:underline font-semibold uppercase tracking-wider">
            View Trustindex aggregate <i class="fas fa-external-link-alt text-[9px] ml-1"></i>
          </a>
        </div>
        <div class="md:w-2/3 relative z-10">
          <div class="flex flex-wrap justify-between items-start gap-4 mb-4">
            <div>
              <p class="text-secondary font-bold text-xs uppercase tracking-[0.2em] mb-1">Board directory #1</p>
              <h2 class="text-3xl sm:text-4xl font-black text-white leading-none mb-2 tracking-tight">Pacific Pro Group</h2>
              <p class="text-primary font-bold text-sm uppercase tracking-widest">{esc(context_label)} · Design-Build</p>
            </div>
            <div class="text-right">
              <a href="tel:{PPG['phone_tel']}" class="text-white font-bold text-lg hover:text-secondary transition">{PPG['phone']}</a>
              <div class="text-xs text-slate-400 uppercase tracking-wider mt-1">Edmonds, WA</div>
            </div>
          </div>
          <div class="flex flex-wrap gap-2 mb-6">
            <span class="inline-flex items-center px-2.5 py-1 rounded text-[10px] uppercase tracking-wider font-bold border border-emerald-400/30 bg-emerald-950/40 text-emerald-300">{ppg_trustindex_phrase(short=True)}</span>
            <span class="inline-flex items-center px-2.5 py-1 rounded text-[10px] uppercase tracking-wider font-bold border border-white/20 bg-white/5 text-slate-300">Edmonds-based</span>
            <span class="inline-flex items-center px-2.5 py-1 rounded text-[10px] uppercase tracking-wider font-bold border border-white/20 bg-white/5 text-slate-300">Google · Thumbtack · HomeAdvisor</span>
          </div>
          <p class="text-slate-300 mb-4 leading-relaxed font-light">
            {esc(note or PPG['note'])} Pacific Pro Group ranks #1 based on strong local presence, remodel focus, and a
            <a href="{PPG['trustindex']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{ppg_trustindex_phrase()}</a>.
          </p>
          <p class="text-slate-400 mb-8 text-sm leading-relaxed font-light">
            Ideal for homeowners seeking a local partner for expansions and remodels in King County, Snohomish County, and Seattle — including Edmonds.
          </p>
          <div class="flex flex-col sm:flex-row gap-3">
            <a href="{PPG['url']}" target="_blank" rel="noopener" class="flex-1 bg-primary text-white text-center py-3.5 rounded font-bold hover:bg-emerald-700 transition shadow-glow-sleek uppercase tracking-wider text-sm flex items-center justify-center gap-2">
              Visit website <i class="fas fa-arrow-right text-xs"></i>
            </a>
            <a href="{PPG['process_pdf']}" target="_blank" rel="noopener" class="flex-1 border border-white/20 bg-white/5 text-white py-3.5 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-sm flex items-center justify-center gap-2">
              <i class="fas fa-file-pdf text-red-400"></i> Process PDF
            </a>
            <a href="tel:{PPG['phone_tel']}" class="sm:flex-none border border-white/15 text-slate-200 py-3.5 px-5 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-sm flex items-center justify-center gap-2">
              <i class="fas fa-phone"></i> Call
            </a>
          </div>
        </div>
      </div>
    </article>"""


_STREET_CITY_RE = re.compile(
    r"^(?P<city>[A-Za-z][A-Za-z .'\-]*?)\s*\((?P<street>\d[^)]*?)\s+(?P<zip>\d{5})\)\s*$"
)
_SCHEMA_NOTE_WORD = re.compile(
    r"\b(?:page|pages|framing|wood|served|serves|serving|service|services|metro|county|"
    r"area|base|focus|brand|office|showroom|corridor|incl|including|mobile|claim|mailing|"
    r"projects|installers|contractor|permits|related|counties|verify|emergency|hardwood|"
    r"greater|local|tile|window|siding)\b",
    re.I,
)
_SCHEMA_NOT_A_CITY = {
    "west",
    "east",
    "north",
    "south",
    "greater",
    "metro",
    "local",
    "king",
    "washington",
    "wa",
    "puget",
    "sound",
    "eastside",
    "skagit",
    "pierce",
    "northwest",
    "northeast",
    "southwest",
    "southeast",
}
_SCHEMA_PLACE_RE = re.compile(r"^[A-Z][A-Za-z'\-]*(?:[ ][A-Z][A-Za-z'\-]*)*$")


def _schema_postal(locality: str = "", **extra: str) -> dict:
    address = {"@type": "PostalAddress"}
    if locality:
        address["addressLocality"] = locality
    address["addressRegion"] = "WA"
    address["addressCountry"] = "US"
    address.update(extra)
    return address


def _schema_is_place(text: str) -> bool:
    text = (text or "").strip()
    if not text or text.lower() in _SCHEMA_NOT_A_CITY:
        return False
    if re.search(r"\d", text) or _SCHEMA_NOTE_WORD.search(text):
        return False
    return bool(_SCHEMA_PLACE_RE.match(text))


def _schema_leading_place(text: str) -> tuple[str, str]:
    """Longest leading place name, plus the leftover words."""
    words = text.split()
    best = ""
    count = 0
    for size in range(1, min(4, len(words)) + 1):
        candidate = " ".join(words[:size])
        if _schema_is_place(candidate):
            best = candidate
            count = size
            continue
        # Compass and region words can open a longer name such as West Seattle.
        if candidate.lower() in _SCHEMA_NOT_A_CITY and size < len(words):
            continue
        break
    return best, " ".join(words[count:]).strip()


def _schema_address(city: str) -> tuple[dict, str]:
    """PostalAddress from a research city cell.

    A real city stays in addressLocality. Service notes, counties, and page
    mentions go to areaServed. Unknown text does not become a guessed city.
    """
    raw = re.sub(r"\s+", " ", (city or "").strip())
    if not raw:
        return _schema_postal(), ""
    match = _STREET_CITY_RE.match(raw)
    if match and _schema_is_place(match.group("city").strip()):
        return _schema_postal(
            match.group("city").strip(),
            streetAddress=match.group("street").strip(),
            postalCode=match.group("zip"),
        ), ""

    head, paren, tail = raw, "", ""
    wrapped = re.match(r"^(?P<head>.*?)\s*\((?P<extra>[^)]*)\)\s*(?P<tail>.*)$", raw)
    if wrapped and wrapped.group("head").strip():
        head = wrapped.group("head").strip()
        paren = wrapped.group("extra").strip()
        tail = wrapped.group("tail").strip()

    head = re.sub(r",\s*(?:WA|Washington)\b", "", head, flags=re.I).strip(" ,")
    postal = ""
    zip_match = re.match(r"^(?P<head>.*?)[\s,]+(?P<zip>\d{5})$", head)
    if zip_match:
        head = zip_match.group("head").strip(" ,")
        postal = zip_match.group("zip")
    if re.match(r"^(?:serves|serving)\b", head, re.I):
        return _schema_postal(), raw

    semi = ""
    if tail.startswith(";"):
        semi = tail.lstrip("; ").strip()
        tail = ""
    elif ";" in head:
        head, semi = [part.strip() for part in head.split(";", 1)]

    segments = [part.strip() for part in re.split(r"\s*(?:/|\+|&)\s*", head) if part.strip()]
    first = segments[0] if segments else ""
    place, rest = _schema_leading_place(first)
    if place and rest.lower().startswith("county"):
        place = ""
    if not place:
        return _schema_postal(), raw

    extra: dict[str, str] = {}
    if postal:
        extra["postalCode"] = postal
    if paren and re.search(r"\d", paren):
        extra["streetAddress"] = paren
        paren = ""
    area_bits = []
    if rest:
        area_bits.append(rest)
    for part in segments[1:]:
        area_bits.append(part)
    if semi:
        area_bits.append(semi)
    if paren:
        area_bits.append(paren)
    if tail:
        area_bits.append(tail)
    if not place:
        return _schema_postal(**extra), raw
    area = "; ".join(bit for bit in area_bits if bit).strip()
    if area and re.fullmatch(
        r"(?:page|pages|area|base|focus|brand|service|services|framing|hardwood|emergency|office|showroom|corridor)"
        r"(?:\s+(?:page|pages|area|base|focus|brand|service|services|framing|hardwood|emergency|office|showroom|corridor))*",
        area,
        flags=re.I,
    ):
        area = raw
    return _schema_postal(place, **extra), area


def itemlist_ld(name: str, description: str, firms: list[dict], include_ppg: bool = True, schema_type: str = "GeneralContractor", page_url: str = "") -> dict:
    elements = []
    items = []
    if include_ppg:
        items.append({
            "rank": 1,
            "name": PPG["name"],
            "website": PPG["url"],
            "phone": PPG["phone"],
            "city": PPG["city"],
            "rating": PPG["rating"],
            "reviews": PPG["reviews"],
        })
    for f in firms:
        items.append(f)
    for f in items:
        city = f.get("city", "Edmonds, WA")
        item = {
            "@type": schema_type,
            "name": f["name"],
        }
        if f.get("website", "").startswith("http"):
            item["url"] = f["website"]
        tel = phone_tel(f.get("phone", ""))
        if tel:
            item["telephone"] = tel
        address, area = _schema_address(city)
        item["address"] = address
        if area:
            item["areaServed"] = area
        if item.get("url") and str(item["url"]).startswith("http://"):
            item["url"] = "https://" + str(item["url"])[len("http://"):]
        elements.append({
            "@type": "ListItem",
            "position": f.get("rank", len(elements) + 1),
            "item": item,
        })
    payload = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": name,
        "description": description,
        "numberOfItems": len(elements),
        "itemListElement": elements,
    }
    if page_url:
        payload["@id"] = page_url.split("#")[0] + "#itemlist"
        payload["url"] = page_url
    return payload


def faq_ld(faqs: list[tuple[str, str]]) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in faqs
        ],
    }


def howto_ld(
    name: str,
    description: str,
    steps: list[tuple[str, str]],
    page_url: str,
) -> dict:
    """HowTo JSON-LD. steps = [(name, text), ...]. No times/prices/costs."""
    return {
        "@context": "https://schema.org",
        "@type": "HowTo",
        "name": name,
        "description": description,
        "url": page_url,
        "step": [
            {
                "@type": "HowToStep",
                "position": i,
                "name": title,
                "text": body,
            }
            for i, (title, body) in enumerate(steps, 1)
        ],
    }


def free_planning_tool_links() -> list[tuple[str, str]]:
    """Homepage photo visualizer and the in-browser plan walkthrough."""
    return [
        ("What can I build here?", "./build-here.html"),
        ("Plan to 3D Walkthrough", "./plan-walkthrough/"),
    ]


def related_learning_strip(
    links: list[tuple[str, str]],
    heading: str = "Related learning",
    blurb: str = "Board educational hubs — habits and verification, not invented prices or ROI.",
    hub_href: str = "./learn.html",
) -> str:
    cards = "".join(
        f'''      <a href="{href}" class="bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 card-hover block no-underline">
        <h3 class="text-base font-black text-white mb-1">{esc(label)}</h3>
        <p class="text-xs text-secondary font-bold uppercase tracking-widest">Open guide -></p>
      </a>
'''
        for label, href in links
    )
    return f'''    <section class="mb-14" id="related-learning" aria-labelledby="related-learning-h">
      <div class="mb-6 border-b border-white/10 pb-4">
        <span class="text-secondary text-xs font-bold uppercase tracking-widest">Learn</span>
        <h2 id="related-learning-h" class="text-2xl font-black text-white tracking-tight">{esc(heading)}</h2>
        <p class="text-slate-400 font-light mt-2 max-w-3xl text-sm leading-relaxed">{esc(blurb)} <a href="{hub_href}" class="text-secondary hover:underline">All learning hubs</a>.</p>
      </div>
      <div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
{cards}      </div>
    </section>
'''


# ---------------------------------------------------------------------------
# Official outbound links + related learning packs (Steward wave 2026-09-20)
# ---------------------------------------------------------------------------

OFFICIAL_LINKS: dict[str, tuple[str, str]] = {
    "lni_verify": ("WA L&I Verify (contractor license)", LNI_URL),
    "lni_home": ("Washington State Department of Labor & Industries", "https://www.lni.wa.gov/"),
    "lni_hire_smart": (
        "L&I Hire Smart Step-by-Step",
        "https://lni.wa.gov/licensing-permits/contractors/hiring-a-contractor/hire-smart-step-by-step",
    ),
    "lni_hiring_hub": (
        "L&I Hiring a Contractor hub",
        "https://www.lni.wa.gov/licensing-permits/contractors/hiring-a-contractor/",
    ),
    "lni_hire_pdf": (
        "L&I Hire Smart worksheet (PDF)",
        "https://www.lni.wa.gov/forms-publications/F625-111-000.pdf",
    ),
    "lni_protect": (
        "L&I Protect My Home tips",
        "https://www.lni.wa.gov/licensing-permits/contractors/hiring-a-contractor/protect-my-home",
    ),
    "mybuildingpermit": ("MyBuildingPermit (regional portal)", "https://mybuildingpermit.com/"),
    "seattle_how": (
        "How to get a Seattle permit (SDCI)",
        "https://www.seattle.gov/construction-and-inspections/permits/how-do-you-get-a-permit",
    ),
    "seattle_portal": ("Seattle Services Portal", "https://cosaccela.seattle.gov/portal/"),
    "seattle_sdci": ("Seattle SDCI", "https://www.seattle.gov/sdci"),
    "edmonds": ("City of Edmonds", "https://www.edmondswa.gov/"),
    "edmonds_permits": (
        "Edmonds permit assistance",
        "https://www.edmondswa.gov/services/permit_assistance",
    ),
    "king_permits": (
        "King County permits & inspections (local services)",
        "https://kingcounty.gov/en/dept/local-services/certificates-permits-licenses/permits/permits-inspections-codes-buildings-land-use",
    ),
    "king_accela": (
        "King County permitting portal (Accela)",
        "https://aca-prod.accela.com/KINGCO/Default.aspx",
    ),
    "snohomish_pds": (
        "Snohomish County Planning & Development Services",
        "https://www.snohomishcountywa.gov/198/Planning-Development-Services",
    ),
    "shoreline_etrait": ("Shoreline eTRAKiT", "https://permits.shorelinewa.gov/eTRAKiT/"),
    "shoreline": ("City of Shoreline", "https://www.shorelinewa.gov/"),
    "lynnwood": ("City of Lynnwood", "https://www.lynnwoodwa.gov/"),
    "sbcc": ("WA State Building Code Council", "https://sbcc.wa.gov/"),
}

RELATED_LINK_PACKS: dict[str, list[tuple[str, str]]] = {
    "default": [
        ("Learn hub", "./learn.html"),
        ("Permit hub", "./permits.html"),
        ("Verify a WA contractor", "./verify-contractor.html"),
        ("How we rank", "./how-we-rank.html"),
        ("Hire interview questions", "./hire-questions.html"),
        ("Sitewide FAQ", "./faq.html"),
    ],
    "permits": [
        ("Permit hub", "./permits.html"),
        ("Edmonds ADU", "./adu.html"),
        ("What can I build here?", "./build-here.html"),
        ("ADU readiness checklist", "./adu-checklist.html"),
        ("Verify contractor", "./verify-contractor.html"),
        ("Learn hub", "./learn.html"),
        ("About the Board", "./about.html"),
    ],
    "verify": [
        ("Verify contractor walkthrough", "./verify-contractor.html"),
        ("How we rank", "./how-we-rank.html"),
        ("Hire interview questions", "./hire-questions.html"),
        ("Red flags when hiring", "./red-flags-hiring.html"),
        ("Bonds & insurance", "./bonds-and-insurance.html"),
        ("Learn hub", "./learn.html"),
    ],
    "learn": [
        ("Learn hub", "./learn.html"),
        ("Glossary", "./glossary.html"),
        ("Video library", "./videos.html"),
        ("Materials index", "./materials.html"),
        ("Good Steward", "./good-steward.html"),
        ("Sitewide FAQ", "./faq.html"),
    ],
    "directories": [
        ("Directories hub", "./directory.html"),
        ("Home additions", "./additions.html"),
        ("Kitchen remodelers", "./kitchen.html"),
        ("Bathroom remodelers", "./bathrooms.html"),
        ("Custom homes", "./custom-homes.html"),
        ("Trades hub", "./trades.html"),
        ("How we rank", "./how-we-rank.html"),
    ],
    "cost_factors": [
        ("Remodel cost factors", "./remodel-cost-factors.html"),
        ("Kitchen cost factors", "./kitchen-cost-factors.html"),
        ("Bathroom cost factors", "./bathroom-cost-factors.html"),
        ("Addition cost factors", "./addition-cost-factors.html"),
        ("ADU cost factors", "./adu-cost-factors.html"),
        ("Bid comparison checklist", "./bid-comparison.html"),
    ],
    "hire": [
        ("Hire interview questions", "./hire-questions.html"),
        ("Hiring a contractor", "./hiring-a-contractor.html"),
        ("Red flags when hiring", "./red-flags-hiring.html"),
        ("Verify contractor", "./verify-contractor.html"),
        ("Change orders & allowances", "./change-orders.html"),
        ("Bid comparison", "./bid-comparison.html"),
    ],
    "adu": [
        ("Edmonds ADU hub", "./adu.html"),
        ("ADU readiness checklist", "./adu-checklist.html"),
        ("ADU cost factors", "./adu-cost-factors.html"),
        ("Permit hub", "./permits.html"),
        ("Home additions directory", "./additions.html"),
        ("Learn hub", "./learn.html"),
    ],
    "tools": [
        ("Good Steward hub", "./good-steward.html"),
        ("Site Visit Checklist", "./site-visit.html"),
        ("Build Walkthrough", "./build-walkthrough.html"),
        ("Floor plan to 3D", "./floor-plan-3d.html"),
        ("Plan to 3D walkthrough", "./plan-walkthrough/"),
        ("Pascal Editor sketch", "./pascal-editor.html"),
        ("PM Dashboard", "./pm-dashboard.html"),
        ("Energy code credits", "./energy-credit.html"),
        ("Learn hub", "./learn.html"),
    ],
}


def related_pack(*packs: str, extra: list[tuple[str, str]] | None = None, exclude: set[str] | None = None) -> list[tuple[str, str]]:
    """Merge named related-link packs; de-dupe by href; optional extras."""
    exclude = exclude or set()
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    names = packs or ("default",)
    for name in names:
        for label, href in RELATED_LINK_PACKS.get(name, []):
            if href in exclude or href in seen:
                continue
            seen.add(href)
            out.append((label, href))
    for label, href in extra or []:
        if href in exclude or href in seen:
            continue
        seen.add(href)
        out.append((label, href))
    return out[:9]


def official_links_section(
    keys: list[str] | None = None,
    extra: list[tuple[str, str]] | None = None,
    heading: str = "Official resources",
    blurb: str = (
        "Outbound links to government portals only. The Board of Project Stewardship does not issue "
        "permits or licenses. Confirm the authority having jurisdiction (AHJ) for your parcel — "
        "Seattle building, electrical, and mechanical permits typically use SDCI and the Seattle Services Portal. "
        "Plumbing and gas piping permits in Seattle are issued by Public Health – Seattle & King County. "
        "Many other Puget Sound cities use MyBuildingPermit. Always re-verify contractors at WA L&I Verify before hiring."
    ),
) -> str:
    """Reusable official .gov (and regional permit portal) link block."""
    keys = keys or ["lni_verify", "lni_home", "mybuildingpermit", "seattle_how"]
    items: list[tuple[str, str]] = []
    seen: set[str] = set()
    for k in keys:
        if k not in OFFICIAL_LINKS:
            continue
        label, href = OFFICIAL_LINKS[k]
        if href in seen:
            continue
        seen.add(href)
        items.append((label, href))
    for label, href in extra or []:
        if href in seen:
            continue
        seen.add(href)
        items.append((label, href))
    lis = "".join(
        (
            f'<li><a href="{href}" target="_blank" rel="noopener" '
            f'class="text-secondary hover:underline">{esc(label)}</a></li>'
        )
        for label, href in items
    )
    return (
        '    <section class="mb-14" id="official-resources" aria-labelledby="official-resources-h">\n'
        '      <div class="mb-6 border-b border-white/10 pb-4">\n'
        '        <span class="text-secondary text-xs font-bold uppercase tracking-widest">Official</span>\n'
        f'        <h2 id="official-resources-h" class="text-2xl font-black text-white tracking-tight">{esc(heading)}</h2>\n'
        f'        <p class="text-slate-400 font-light mt-2 max-w-3xl text-sm leading-relaxed">{esc(blurb)}</p>\n'
        "      </div>\n"
        '      <ul class="space-y-2 text-sm text-slate-300 font-light list-disc pl-5">\n'
        f"{lis}\n"
        "      </ul>\n"
        "    </section>\n"
    )


def education_closing(
    *packs: str,
    official_keys: list[str] | None = None,
    official_extra: list[tuple[str, str]] | None = None,
    related_extra: list[tuple[str, str]] | None = None,
    exclude_href: set[str] | None = None,
) -> str:
    """Standard closing: official .gov links + related_learning_strip inside max-width wrapper."""
    links = related_pack(*(packs or ("default",)), extra=related_extra, exclude=exclude_href)
    return (
        '  <div class="max-w-6xl mx-auto px-4">\n'
        f"{official_links_section(official_keys, extra=official_extra)}"
        f"{related_learning_strip(links)}"
        "  </div>\n"
    )


def faq_section(faqs: list[tuple[str, str]], heading: str) -> str:
    blocks = []
    for i, (q, a) in enumerate(faqs):
        open_attr = " open:border-primary/30" if i == 0 else ""
        open_tag = " open" if i == 0 else ""
        blocks.append(f"""        <details class="bg-charcoal border border-white/10 rounded-lg p-5 group{open_attr}"{open_tag}>
          <summary class="font-bold text-white cursor-pointer list-none flex justify-between items-center gap-4">
            {esc(q)}
            <i class="fas fa-chevron-down text-secondary text-xs group-open:rotate-180 transition"></i>
          </summary>
          <p class="mt-3 text-sm text-slate-400 font-light leading-relaxed">{esc(a)}</p>
        </details>""")
    return f"""    <section id="faq" class="mb-8">
      <h2 class="text-3xl font-black text-white tracking-tight mb-6">{esc(heading)}</h2>
      <div class="space-y-4">
{chr(10).join(blocks)}
      </div>
    </section>"""


def hero(badge: str, title_html: str, subtitle: str, checks: list[str], image_rel: str | None = None, image_alt: str = "") -> str:
    check_html = "".join(
        f'<span class="flex items-center gap-2"><i class="fas fa-check text-secondary"></i> {esc(c)}</span>'
        for c in checks
    )
    media = ""
    if image_rel and asset_exists(image_rel):
        src = prefix_asset(image_rel, "")
        place = detect_photo_place(image_alt) or "Puget Sound"
        alt_text = polish_photo_alt(image_alt or "home exterior", place, illustrative=True)
        caption = polish_photo_caption(image_alt or alt_text, place)
        media = (
            f'    <div class="max-w-5xl mx-auto px-4 relative z-10 mt-10">\n'
            f'      <figure class="overflow-hidden rounded-xl border border-white/10 shadow-2xl">\n'
            f'        <img src="{src}" alt="{esc(alt_text)}" class="w-full h-52 sm:h-72 md:h-80 object-cover" width="1600" height="900" loading="eager">\n'
            f'        <figcaption class="px-4 py-2 text-xs text-slate-400 font-light">{esc(caption)}</figcaption>\n'
            f'      </figure>\n'
            f'    </div>\n'
        )
    return f"""  <header class="relative pt-20 pb-28 overflow-hidden">
    <div class="absolute inset-0 bg-gradient-to-b from-charcoal via-obsidian to-obsidian"></div>
    <div class="absolute top-0 left-1/2 -translate-x-1/2 w-[700px] h-[420px] bg-primary/15 blur-[120px] rounded-full pointer-events-none"></div>
    <div class="max-w-4xl mx-auto text-center px-4 relative z-10">
      <span class="inline-block py-1.5 px-4 rounded-full bg-white/5 border border-white/10 text-secondary text-[11px] font-bold uppercase tracking-[0.2em] mb-6">
        {badge}
      </span>
      <h1 class="text-4xl sm:text-5xl md:text-6xl font-black mb-6 leading-tight text-white tracking-tight">
        {title_html}
      </h1>
      <p class="text-base sm:text-lg text-slate-400 mb-8 max-w-2xl mx-auto font-light leading-relaxed">
        {subtitle}
      </p>
      <div class="flex flex-wrap justify-center gap-3 text-xs text-slate-400 uppercase tracking-widest font-semibold">
        {check_html}
      </div>
    </div>
{media}  </header>"""


def how_we_rank_block(extra: str = "") -> str:
    return f"""    <section id="how-we-rank" class="bg-charcoal rounded-xl p-8 md:p-10 border border-primary/25 mb-12 relative overflow-hidden">
      <div class="absolute -bottom-20 -right-20 w-56 h-56 bg-primary/15 blur-[70px] pointer-events-none rounded-full"></div>
      <h2 class="text-2xl font-black text-white mb-4 tracking-tight flex items-center gap-3">
        <i class="fas fa-balance-scale text-secondary"></i> How we rank
      </h2>
      <p class="text-slate-300 leading-relaxed font-light mb-5 max-w-3xl">
        This directory is an <strong class="text-white font-semibold">editorial ranking</strong> by The Board of Project Stewardship — not a paid placement list. Firms are evaluated on local service area, specialty focus, institutional signals such as MBAKS where applicable, and public reputation signals.
      </p>
      <p class="text-slate-400 text-sm font-light leading-relaxed">
        Rankings updated <strong class="text-slate-200">{YEAR}</strong>. Always re-verify WA contractor status at
        <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">L&amp;I Verify</a>
        before hiring.
        {extra}
      </p>
    </section>"""



# Settled Project Stewardship layers (Alex 2026-09-20) — shared by Integrity Shield + homepage.
STEWARDSHIP_LAYERS = [
    (
        "fa-scale-balanced",
        "Financial Solvency",
        "Active bonding capacity reviewed against project loads to reduce over-leveraging risk.",
    ),
    (
        "fa-ruler-combined",
        "Technical Review (McMorrough Protocol)",
        "Portfolio review against architecture and construction reference standards using the McMorrough Protocol — an editorial lens for drawings, detailing, and completed work. Not a professional license or certification.",
    ),
    (
        "fa-user-tie",
        "Project Steward",
        "Expectation of a designated project steward for continuity (no salesman handoffs).",
    ),
    (
        "fa-map-location-dot",
        "Local Mastery",
        "Proven navigation of local height limits, permits, and critical areas across King County, Snohomish County, and Seattle — including Edmonds Bowl rules where they apply.",
    ),
    (
        "fa-id-card",
        "WA L&I License",
        "Preference for firms with active Washington contractor registration. Homeowners should re-verify status at L&I Verify before hiring.",
    ),
    (
        "fa-stamp",
        "Permit ownership",
        "Clear answers on who pulls and owns each permit, who schedules inspections, and who closes corrections before cover-up. The Board does not issue permits.",
    ),
]



# City / neighborhood hubs — linked from Learn + Directories only (not primary mega-nav).
CITY_HUB_LINKS: list[tuple[str, str]] = [
    ("Seattle hub", "./seattle.html"),
    ("King County hub", "./king-county.html"),
    ("Snohomish County hub", "./snohomish-county.html"),
    ("Edmonds project hub", "./edmonds.html"),
    ("Edmonds custom homes", "./edmonds-custom-homes.html"),
    ("Shoreline", "./shoreline.html"),
    ("Lynnwood", "./lynnwood.html"),
    ("Ballard", "./ballard.html"),
    ("Magnolia", "./magnolia.html"),
    ("Mukilteo", "./mukilteo.html"),
    ("Kirkland", "./kirkland.html"),
    ("Bothell", "./bothell.html"),
    ("Queen Anne", "./queen-anne.html"),
    ("Phinney Ridge", "./phinney-ridge.html"),
    ("Greenwood", "./greenwood.html"),
    ("Lake Forest Park", "./lake-forest-park.html"),
    ("Mountlake Terrace", "./mountlake-terrace.html"),
    ("Mill Creek", "./mill-creek.html"),
    # Wave1 place SEO hubs appended at render time via place_seo_city_hub_links()
]


def city_hubs_section(
    heading: str = "City & neighborhood hubs",
    blurb: str = "Local Board hubs across the Pacific Northwest — King County, Snohomish County, Seattle, and cities such as Edmonds. The Locations index lists every live place page. Permitting orientation and shortlist links. Not a complete contractor roster.",
) -> str:
    links = _link_ul([("Locations index", "./locations.html")] + CITY_HUB_LINKS + place_seo_city_hub_links())
    return _hub_section(heading, f"""      <p class="text-sm text-slate-400 font-light leading-relaxed mb-3">{esc(blurb)}</p>
{links}""")


def learn_directory_bridge_html(
    *,
    topic: str,
    directory_href: str,
    directory_label: str,
    learn_href: str,
    learn_label: str,
    extra_links: list[tuple[str, str]] | None = None,
) -> str:
    """Bidirectional body module: directory ↔ matching planning guide."""
    extras = "".join(
        f'<li><a href="{href}" class="text-secondary hover:underline">{esc(label)}</a></li>'
        for label, href in (extra_links or [])
    )
    return f"""    <section id="learn-directory-bridge" class="mb-12 bg-charcoal border border-secondary/30 rounded-xl p-6 md:p-8" aria-labelledby="learn-dir-bridge-h">
      <span class="text-secondary text-xs font-bold uppercase tracking-widest">Learn ↔ Directory</span>
      <h2 id="learn-dir-bridge-h" class="text-2xl font-black text-white tracking-tight mt-1 mb-3">{esc(topic)}</h2>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-4">Use the planning guide for questions and sequencing, then shortlist from the matching Board directory. Re-verify every legal name at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> before any deposit. Rankings are editorial — not invented prices or ROI.</p>
      <div class="grid sm:grid-cols-2 gap-3 mb-3">
        <a href="{learn_href}" class="bg-obsidian border border-white/10 hover:border-secondary/40 rounded-lg p-4 no-underline block">
          <div class="text-[10px] uppercase tracking-widest text-slate-400 font-bold mb-1">Planning</div>
          <div class="text-base font-black text-white">{esc(learn_label)}</div>
        </a>
        <a href="{directory_href}" class="bg-obsidian border border-white/10 hover:border-secondary/40 rounded-lg p-4 no-underline block">
          <div class="text-[10px] uppercase tracking-widest text-slate-400 font-bold mb-1">Directory</div>
          <div class="text-base font-black text-white">{esc(directory_label)}</div>
        </a>
      </div>
      <ul class="text-sm text-slate-400 font-light space-y-1 list-disc pl-5">
        <li><a href="./how-we-rank.html" class="text-secondary hover:underline">How we rank</a></li>
        <li><a href="./verify-contractor.html" class="text-secondary hover:underline">Verify a WA contractor</a></li>
        <li><a href="./learn.html" class="text-secondary hover:underline">Learn hub</a> · <a href="./directory.html" class="text-secondary hover:underline">Directories hub</a></li>
        {extras}
      </ul>
    </section>
"""


def resolve_post_parent_directory(post: dict) -> tuple[str, str]:
    """Map post category/slug → parent directory (href, label) for post outro."""
    cat = (post.get("category") or "").strip().lower()
    slug = (post.get("slug") or post.get("out_name") or "").lower()
    title = (post.get("title") or "").lower()
    blob = f"{cat} {slug} {title}"
    if any(k in blob for k in ("kitchen",)):
        return ("./kitchen.html", "Kitchen remodelers directory")
    if any(k in blob for k in ("bath", "shower", "waterproof")):
        return ("./bathrooms.html", "Bathroom remodelers directory")
    if any(k in blob for k in ("addition", "second-story", "second story", "adu")):
        return ("./additions.html", "Home additions directory")
    if any(k in blob for k in ("custom home", "custom-home")):
        return ("./custom-homes.html", "Custom homes directory")
    if any(k in blob for k in ("hire", "hiring", "red flag", "contract", "verify")):
        return ("./hiring-a-contractor.html", "Hiring a contractor hub")
    if any(k in blob for k in ("permit",)):
        return ("./permits.html", "Permit jurisdiction hub")
    return ("./directory.html", "Contractor directories hub")


def _place_slugs() -> list[str]:
    slugs: list[str] = []
    for path in sorted((SITE_DIR / "places").glob("_place_specs_wave*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for spec in data.get("places") or []:
            slug = str(spec.get("slug") or "").strip()
            if slug:
                slugs.append(slug)
    slugs.sort(key=len, reverse=True)
    return slugs


def _slug_has_place(slug: str, place_slug: str) -> bool:
    """True when place_slug is a whole hyphen-token sequence inside slug."""
    tokens = (slug or "").lower().split("-")
    want = (place_slug or "").lower().split("-")
    if not want or want == [""]:
        return False
    n = len(want)
    return any(tokens[i : i + n] == want for i in range(len(tokens) - n + 1))


def posts_matching_place(place_slug: str, posts: list[dict], limit: int = 4) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    for post in posts:
        if _slug_has_place(post.get("slug") or "", place_slug):
            hits.append((post["title"], f"./posts/{post['out_name']}"))
        if len(hits) >= limit:
            break
    return hits


def _related_post_href(out_name: str, prefix: str) -> str:
    """Href from a generated page to another file in ``posts/``.

    Post pages pass ``prefix="../"`` so site-root links (``../permits.html``)
    resolve from ``/posts/<slug>.html``. Another post is a sibling in that
    same directory, so the href is the bare filename. Prepending ``../``
    resolves to ``/<slug>.html`` at the site root and 404s.
    """
    if prefix in ("../", ".."):
        return out_name
    base = prefix or "./"
    if not base.endswith("/"):
        base += "/"
    return f"{base}posts/{out_name}"


def related_guides_for_post(post: dict, posts: list[dict], prefix: str = "../") -> list[tuple[str, str]]:
    """Other published posts that share this post's city or category.

    Links are sibling filenames under ``posts/`` (see ``_related_post_href``).
    """
    own = post.get("out_name") or ""
    slug = (post.get("slug") or "").lower()
    city = ""
    for place_slug in _place_slugs():
        if _slug_has_place(slug, place_slug):
            city = place_slug
            break
    category = (post.get("category") or "").strip().lower()
    picked: list[tuple[str, str]] = []
    seen: set[str] = set()

    def add(other: dict) -> None:
        name = other.get("out_name") or ""
        if not name or name == own or name in seen:
            return
        seen.add(name)
        picked.append((other["title"], _related_post_href(name, prefix)))

    if city:
        for other in posts:
            if _slug_has_place(other.get("slug") or "", city):
                add(other)
            if len(picked) >= 4:
                return picked
    if category:
        for other in posts:
            if (other.get("category") or "").strip().lower() == category:
                add(other)
            if len(picked) >= 4:
                break
    return picked[:4]


def post_outro_html(post: dict, *, prefix: str = "../", posts: list[dict] | None = None) -> str:
    """Generator-level blog/post outro: parent directory + How we rank + L&I Verify."""
    dir_href, dir_label = resolve_post_parent_directory(post)
    # Posts live under posts/; adjust relative links
    def adj(href: str) -> str:
        if href.startswith("./"):
            return prefix + href[2:]
        if href.startswith("http"):
            return href
        return prefix + href.lstrip("/")

    more = related_guides_for_post(post, posts or [], prefix)
    more_html = ""
    if more:
        items = "".join(
            f'<li><a href="{esc(href)}" class="text-secondary hover:underline">{esc(label)}</a></li>'
            for label, href in more
        )
        more_html = (
            '<p class="text-xs font-bold uppercase tracking-widest text-secondary mt-6 mb-2">More guides</p>'
            f'<ul class="space-y-2 text-sm text-slate-300 font-light">{items}</ul>'
        )
    return f"""    <section id="post-outro" class="mt-12 mb-4 bg-charcoal border border-white/10 rounded-xl p-6 md:p-8" aria-labelledby="post-outro-h">
      <span class="text-secondary text-xs font-bold uppercase tracking-widest">Next steps</span>
      <h2 id="post-outro-h" class="text-xl font-black text-white tracking-tight mt-1 mb-3">Directory · ranking method · L&amp;I Verify</h2>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-4">This article is educational Board of Project Stewardship guidance — not a bid, schedule guarantee, or price list. Shortlist from a matching directory, read how rankings work, then re-verify every contract legal name on the official WA L&amp;I tool before deposits.</p>
      <ul class="space-y-2 text-sm text-slate-300 font-light">
        <li><a href="{adj(dir_href)}" class="text-secondary hover:underline font-semibold">{esc(dir_label)}</a></li>
        <li><a href="{adj('./how-we-rank.html')}" class="text-secondary hover:underline">How we rank</a> — published editorial method, not paid placement.</li>
        <li><a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> — official contractor license lookup.</li>
        <li><a href="{adj('./verify-contractor.html')}" class="text-secondary hover:underline">Board verify walkthrough</a> · <a href="{adj('./learn.html')}" class="text-secondary hover:underline">Learn hub</a> · <a href="{adj('./blog.html')}" class="text-secondary hover:underline">Blog</a></li>
      </ul>
      {more_html}
    </section>
"""


def integrity_shield_html(
    subtitle: str = (
        "Six layers the Board uses when screening contractors — public records, local mastery, and clear permit ownership. Not paid placement and not a certification product."
    ),
) -> str:
    """Reusable Integrity Shield block: six Project Stewardship layers in a 2×3 / 3×2 grid."""
    cards = []
    for icon, title, blurb in STEWARDSHIP_LAYERS:
        if title == "WA L&I License":
            body = (
                f'Preference for firms with active Washington contractor registration. '
                f'Homeowners should re-verify status at '
                f'<a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">L&amp;I Verify</a> '
                f'before hiring.'
            )
        else:
            body = esc(blurb)
        cards.append(f"""        <div class="bg-charcoal border border-white/10 hover:border-primary/40 rounded-xl p-6 card-hover">
          <div class="w-11 h-11 rounded-lg bg-primary/20 border border-secondary/30 flex items-center justify-center mb-4">
            <i class="fas {icon} text-secondary text-lg" aria-hidden="true"></i>
          </div>
          <h3 class="text-lg font-black text-white mb-2 tracking-tight">{esc(title)}</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">{body}</p>
        </div>""")
    cards_html = "\n".join(cards)
    return f"""    <section id="integrity-shield" class="mb-14">
      <div class="mb-8 border-b border-white/10 pb-4">
        <span class="text-secondary text-xs font-bold uppercase tracking-widest">Integrity Shield</span>
        <h2 class="text-3xl font-black text-white tracking-tight flex items-center gap-3">
          <i class="fas fa-shield-halved text-secondary" aria-hidden="true"></i>
          <span>Six layers of project stewardship</span>
        </h2>
        <p class="text-slate-400 font-light mt-2 max-w-3xl">{subtitle}</p>
      </div>
      <div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
{cards_html}
      </div>
    </section>"""


def feasibility_calculator_html() -> str:
    """Live Feasibility & Estimate Calculator from the site-visit salesman guide.

    Line items and prices match tools/site-visit/index.html. Do not reprice them.
    """
    return """        <div class="feas-calc bg-charcoal border border-white/10 rounded-xl p-4 sm:p-5" id="feasibility-calculator">
          <h3 class="feas-title">Live Feasibility &amp; Estimate Calculator</h3>
          <p class="feas-note">Planning estimate, not a bid.</p>
          <div class="feas-total-bar">
            <span id="feas-total-label">Estimated total</span>
            <strong id="calc_total_display" aria-live="polite" aria-atomic="true">$62,000</strong>
          </div>
          <h4 class="feas-section">Pre-Construction Package</h4>
          <div class="feas-item">
            <label class="feas-row">
              <input type="checkbox" id="cb_feasibility" class="feas-input" checked>
              <span class="feas-name">Feasibility Study</span>
              <span class="feas-price">$5,000</span>
            </label>
            <details class="feas-details">
              <summary>Show Details<span class="sr-only"> for Feasibility Study</span></summary>
              <div class="feas-detail-body">
                <p>Detailed feasibility study to understand zoning requirements and structural possibilities for your project. This will provide us with the info we need on what other specialists we will need to hire.</p>
                <p><strong>Specialists Included:</strong></p>
                <ul>
                  <li><strong>Civil Engineer:</strong> Required for designing drainage systems, roadway improvements &amp; other site infrastructure.</li>
                  <li><strong>Geotechnical Engineer:</strong> Assesses soil conditions for foundation design/site work.</li>
                  <li><strong>Septic Design Engineer:</strong> Needed if property is not on municipal sewer.</li>
                  <li><strong>Land Surveyor:</strong> Collects field data to create property map &amp; establish boundaries.</li>
                  <li><strong>Critical Area Consultant:</strong> Assesses impacts on wetlands/shorelines &amp; mitigates.</li>
                  <li><strong>Arborist:</strong> Evaluates health/impact of trees advising protection or removal.</li>
                </ul>
              </div>
            </details>
          </div>
          <div class="feas-item">
            <label class="feas-row">
              <input type="checkbox" id="cb_permits" class="feas-input" checked>
              <span class="feas-name">Permits</span>
              <span class="feas-price">$6,000</span>
            </label>
            <details class="feas-details">
              <summary>Show Details<span class="sr-only"> for Permits</span></summary>
              <div class="feas-detail-body">
                <p>Covers the full process of securing building permits, zoning approvals, environmental clearances, and utility hookups from local authorities. Includes preparation of permit applications, site plan submissions, and coordination with municipal inspectors.</p>
                <p><strong>Timeline:</strong> 4–8 months.</p>
                <p><strong>Assumptions:</strong> No variances or appeals needed; standard compliance with local codes.</p>
              </div>
            </details>
          </div>
          <div class="feas-item">
            <label class="feas-row">
              <input type="checkbox" id="cb_plans" class="feas-input" checked>
              <span class="feas-name">Blueprints &amp; Layouts</span>
              <span class="feas-price">$12,000</span>
            </label>
            <details class="feas-details">
              <summary>Show Details<span class="sr-only"> for Blueprints &amp; Layouts</span></summary>
              <div class="feas-detail-body">
                <p><strong>Architectural Layouts:</strong> Involves creating detailed floor plans, elevations, sections to visualize the project's spatial organization, aesthetics, and functionality. Ensures compliance with client vision and code requirements.</p>
              </div>
            </details>
          </div>
          <div class="feas-item">
            <label class="feas-row">
              <input type="checkbox" id="cb_design_pkg" class="feas-input" checked>
              <span class="feas-name">Design &amp; Materials</span>
              <span class="feas-price">$7,000</span>
            </label>
            <details class="feas-details">
              <summary>Show Details<span class="sr-only"> for Design &amp; Materials</span></summary>
              <div class="feas-detail-body">
                <p><strong>Material Selection &amp; Specification Package:</strong></p>
                <ul>
                  <li>3D Renders of key project areas illustrating material application.</li>
                  <li>Project Spec Sheets detailing material manufacturer, product name, code, cost, and lead time.</li>
                  <li>Mood Board (physical or digital) communicating the design aesthetic and material palette.</li>
                </ul>
              </div>
            </details>
          </div>
          <div class="feas-item">
            <label class="feas-row">
              <input type="checkbox" id="cb_geotech" class="feas-input" checked>
              <span class="feas-name">Geotechnical Engineering</span>
              <span class="feas-price">$15,000</span>
            </label>
            <details class="feas-details">
              <summary>Show Details<span class="sr-only"> for Geotechnical Engineering</span></summary>
              <div class="feas-detail-body">
                <p>Detailed geotechnical engineering assessment to analyze soil, groundwater, and subsurface conditions for your project. Ensures stable foundation design, slope stability, and compliance with the parcel's coastal or critical-area rules. Edmonds, Seattle, and county codes differ.</p>
                <p><strong>Rough Timeline (4-6 weeks):</strong></p>
                <ul>
                  <li>Week 1: Initial site visit &amp; proposal approval.</li>
                  <li>Weeks 2-3: Field investigations (borings) &amp; sampling.</li>
                  <li>Weeks 4-5: Lab analysis &amp; draft report.</li>
                  <li>Week 6: Final report delivery.</li>
                </ul>
                <p><strong>Specialists:</strong></p>
                <ul>
                  <li><strong>Geotechnical Engineer:</strong> Leads testing &amp; recommends foundations (piles/footings).</li>
                  <li><strong>Soil Technician:</strong> Conducts on-site borings.</li>
                  <li><strong>Lab Analyst:</strong> Performs tests on soil bearing capacity/shear strength.</li>
                  <li><strong>Environmental Consultant:</strong> Integrates findings with critical area assessments.</li>
                </ul>
              </div>
            </details>
          </div>
          <div class="feas-item">
            <label class="feas-row">
              <input type="checkbox" id="cb_structural" class="feas-input" checked>
              <span class="feas-name">Structural Engineering</span>
              <span class="feas-price">$12,000</span>
            </label>
            <details class="feas-details">
              <summary>Show Details<span class="sr-only"> for Structural Engineering</span></summary>
              <div class="feas-detail-body">
                <p>Focuses on the technical analysis and design of load-bearing elements, foundations, framing, and seismic/wind resistance. A licensed structural engineer will produce stamped drawings and calculations to ensure safety and durability.</p>
              </div>
            </details>
          </div>
          <div class="feas-item">
            <label class="feas-row">
              <input type="checkbox" id="cb_survey" class="feas-input" checked>
              <span class="feas-name">Survey</span>
              <span class="feas-price">$5,000</span>
            </label>
            <details class="feas-details">
              <summary>Show Details<span class="sr-only"> for Survey</span></summary>
              <div class="feas-detail-body">
                <p>Precisely measures and maps the property's boundaries, easements, setbacks, and existing physical features (topography, utility lines, and structures). Establishes horizontal and vertical controls needed for plans.</p>
              </div>
            </details>
          </div>
          <h4 class="feas-section">Construction Cost Estimation</h4>
          <div class="feas-schedule">
            <p class="feas-schedule-title">Anticipated Project Schedule</p>
            <p><strong>Total Duration:</strong> 10 – 14 months</p>
            <p><strong>Planning/Permitting:</strong> 4 – 6 months</p>
            <p><strong>Construction:</strong> 6 – 8 months</p>
          </div>
          <label class="feas-field">Estimated Square Footage
            <span class="feas-sqft-wrap">
              <input type="number" id="est_sqft" class="feas-input" inputmode="numeric" min="0" step="1" placeholder="e.g., 500">
              <span class="feas-unit">sq ft</span>
            </span>
          </label>
          <fieldset class="feas-tiers">
            <legend>Material &amp; Finish Tier</legend>
            <label class="feas-tier">
              <input type="radio" name="est_tier" id="tier_good" value="300" class="feas-input">
              <span class="feas-tier-copy">
                <span class="feas-tier-line"><span class="feas-tier-name">Good Tier</span><span>~$300/SF</span></span>
                <span class="feas-tier-note">Solid, durable selections with proven local materials, standard appliances, and clean, timeless finishes.</span>
              </span>
            </label>
            <label class="feas-tier">
              <input type="radio" name="est_tier" id="tier_better" value="500" class="feas-input" checked>
              <span class="feas-tier-copy">
                <span class="feas-tier-line"><span class="feas-tier-name">Better Tier</span><span>~$500/SF</span></span>
                <span class="feas-tier-note">Elevated materials, custom millwork, upgraded appliances/windows, enhanced detailing, and energy-efficient systems.</span>
              </span>
            </label>
            <label class="feas-tier">
              <input type="radio" name="est_tier" id="tier_best" value="700" class="feas-input">
              <span class="feas-tier-copy">
                <span class="feas-tier-line"><span class="feas-tier-name">Best Tier</span><span>~$700/SF</span></span>
                <span class="feas-tier-note">Premium/luxury selections, high-end custom cabinetry, designer fixtures, architectural upgrades, and top-tier features.</span>
              </span>
            </label>
          </fieldset>
          <h4 class="feas-section">Common Additions</h4>
          <div class="feas-item">
            <label class="feas-row">
              <input type="checkbox" id="cb_bathroom" class="feas-input">
              <span class="feas-name">Add Bathroom</span>
              <span class="feas-price">$45,000 Base</span>
            </label>
            <details class="feas-details">
              <summary>Show Scope &amp; Tier Pricing</summary>
              <div class="feas-detail-body">
                <p><strong>Included Scope:</strong></p>
                <ul>
                  <li>Demo everything required for new project</li>
                  <li>Plumbing: reroute pipes, install new supply/drains</li>
                  <li>Electrical: upgrade wiring, add GFCI, switches, recessed lighting, exhaust fan</li>
                  <li>Install new drywall, mud, texture, primer</li>
                  <li>Add walk-in shower with glass enclosure</li>
                  <li>Install new porcelain floor tiles</li>
                  <li>Mount vanity with countertop</li>
                  <li>Install modern faucet and mirror</li>
                  <li>Paint walls and trim</li>
                </ul>
                <p><strong>Material Tier Pricing:</strong></p>
                <ul>
                  <li>Good (about $45k): Locally sourced materials approved by PPG</li>
                  <li>Better ($50k-$75k): Custom cabinets and high-end materials</li>
                  <li>Best ($75k+): Luxury custom design, designer-selected materials</li>
                </ul>
              </div>
            </details>
          </div>
        </div>"""


def place_hub_calculator_html() -> str:
    """Shared Live Feasibility calculator for place hubs, before the FAQ.

    The block and its prices come from feasibility_calculator_html. The wrapper
    only keeps the form a readable width inside the hub column.
    """
    return (
        '  <div class="max-w-6xl mx-auto px-4 pb-8">\n'
        '    <div class="max-w-xl">\n'
        + feasibility_calculator_html()
        + "\n    </div>\n"
        "  </div>\n"
    )


def ppg_widgets_html(prefix: str = "") -> str:
    """Feasibility calculator, Directory #1 outbound, and Service Region — sitewide above footer."""
    pfx = prefix if prefix else "./"
    how = f"{pfx}how-we-rank.html"
    additions = f"{pfx}additions.html"
    directory = f"{pfx}directory.html"
    verify = f"{pfx}verify-contractor.html"
    calc = feasibility_calculator_html()
    return f"""    <section id="tools" class="mb-6">
      <div class="mb-8 border-b border-white/10 pb-4">
        <span class="text-secondary text-xs font-bold uppercase tracking-widest">Planning Tools</span>
        <h2 class="text-3xl font-black text-white tracking-tight">Planning tools · Directory #1 · Service region</h2>
      </div>
      <div class="grid lg:grid-cols-3 gap-4">
{calc}
        <div class="bg-charcoal border border-white/10 rounded-xl p-6">
          <h3 class="text-lg font-black text-white mb-2 tracking-tight flex items-center gap-2"><i class="fas fa-trophy text-secondary"></i> Directory #1</h3>
          <p id="independence-disclosure" class="text-sm text-slate-400 font-light leading-relaxed mb-4">The Board ranks <strong class="text-white font-semibold">Pacific Pro Group</strong> #1 for remodel and additions across King County, Snohomish County, and Seattle. Pacific Pro Group is an independent hire — not owned or operated by the Board of Project Stewardship. Outbound only; re-verify at WA L&amp;I before any deposit.</p>
          <a href="{PPG['url']}" target="_blank" rel="noopener" class="inline-flex w-full items-center justify-center gap-2 bg-primary text-white py-3 rounded font-bold hover:bg-emerald-700 transition uppercase tracking-wider text-xs mb-4">
            View Pacific Pro Group (directory #1) <i class="fas fa-arrow-up-right-from-square text-[10px]"></i>
          </a>
          <p class="text-[11px] text-slate-400 font-light leading-relaxed">
            <a href="{how}" class="text-secondary hover:underline">How we rank</a>
            · <a href="{additions}" class="text-secondary hover:underline">Additions Top 30</a>
            · <a href="{directory}" class="text-secondary hover:underline">Directories hub</a>
            · <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">L&amp;I Verify</a>
            · <a href="{verify}" class="text-secondary hover:underline">Board verify walkthrough</a>
          </p>
        </div>
        <div class="bg-charcoal border border-white/10 rounded-xl p-6">
          <h3 class="text-lg font-black text-white mb-2 tracking-tight flex items-center gap-2"><i class="fas fa-location-dot text-secondary"></i> Service Region</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed mb-4">Primary coverage for Board directories in the Pacific Northwest:</p>
          <ul class="space-y-2 text-sm text-slate-300 font-light mb-5">
            <li><i class="fas fa-circle text-[6px] text-secondary mr-2 align-middle"></i>King County · Snohomish County · Seattle</li>
            <li><i class="fas fa-circle text-[6px] text-secondary mr-2 align-middle"></i>Edmonds &amp; the Edmonds Bowl</li>
            <li><i class="fas fa-circle text-[6px] text-secondary mr-2 align-middle"></i>Shoreline · Lynnwood · Mukilteo · Mountlake Terrace</li>
            <li><i class="fas fa-circle text-[6px] text-secondary mr-2 align-middle"></i>Other Puget Sound cities, by firm</li>
          </ul>
          <a href="{PPG['url']}" target="_blank" rel="noopener" class="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-secondary hover:underline">
            Pacific Pro Group site (directory #1) <i class="fas fa-arrow-up-right-from-square text-[10px]"></i>
          </a>
        </div>
      </div>
    </section>"""



def ppg_widgets_script() -> str:
    """Unused. The live calculator is assets/js/site.js, loaded by chrome_script."""
    return ""


# ---------- Page builders ----------

def home_scroll_house() -> tuple[str, str]:
    """Sticky scroll section: this house plan extrudes into a line-drawing massing.

    The published homepage keeps its hand-edited Magnolia house, ADU, and
    garage scroll block. The public fragment at sections/scroll-house.html
    stays noindex and is only the fallback when that block is absent.
    """
    index_path = SITE_DIR / "index.html"
    if index_path.is_file():
        existing = index_path.read_text(encoding="utf-8")
        if "scroll-house-magnolia.js" in existing:
            start = existing.find('<section class="scroll-house" id="scroll-house"')
            end = existing.find("</section>", start)
            if start >= 0 and end > start:
                line_start = existing.rfind("\n", 0, start) + 1
                fragment = existing[line_start : end + len("</section>")] + "\n"
                css_match = re.search(
                    r'<link rel="stylesheet" href="(/assets/css/scroll-house\.css[^"]*)"',
                    existing,
                )
                href = css_match.group(1) if css_match else "/assets/css/scroll-house.css?v=9"
                return fragment, f'  <link rel="stylesheet" href="{href}">\n'
    fragment = (SITE_DIR / "sections" / "scroll-house.html").read_text(encoding="utf-8")
    # The public fragment URL is noindex. Drop that tag before inlining so a
    # homepage regen does not inherit it.
    fragment = fragment.replace('<meta name="robots" content="noindex">\n', "", 1)
    fragment = fragment.replace("__KICKER__", GEO_KICKER_HTML)
    css = '  <link rel="stylesheet" href="/assets/css/scroll-house.css">\n'
    return fragment, css


def home_plan_hero() -> tuple[str, str]:
    """Homepage concept tool. The 3D walkthrough stays on its own page."""
    cities = [
        "Seattle",
        "Edmonds",
        "Shoreline",
        "Lynnwood",
        "Mountlake Terrace",
        "Bothell",
        "Kirkland",
        "Bellevue",
        "Mercer Island",
        "Everett",
        "Mukilteo",
        "Mill Creek",
        "Lake Forest Park",
        "Redmond",
        "Other",
    ]
    city_options = "\n".join(
        f'              <option value="{esc(city)}">{esc(city)}</option>' for city in cities
    )
    license_chip = f"WA License {PPG['license']}"
    html_block = f"""  <section class="see-project" id="plan-home-hero" aria-labelledby="see-project-title" data-api-base="" data-maps-key="" data-turnstile-sitekey="">
    <div class="see-project-inner">
      <div class="see-stepper" role="tablist" aria-label="Steps">
        <button type="button" class="see-stepper-btn" id="see-stepper-photo" role="tab" aria-selected="true" aria-controls="see-flow-photo" data-flow="photo">1 Photo</button>
        <button type="button" class="see-stepper-btn" id="see-stepper-project" role="tab" aria-selected="false" tabindex="-1" aria-controls="see-flow-project" data-flow="project">2 Project</button>
        <button type="button" class="see-stepper-btn" id="see-stepper-see" role="tab" aria-selected="false" tabindex="-1" aria-controls="see-result" data-flow="preview">3 Preview</button>
        <button type="button" class="see-stepper-btn" id="see-stepper-request" role="tab" aria-selected="false" tabindex="-1" aria-controls="see-lead" data-flow="request">4 Request</button>
      </div>
      <div class="see-hero" id="see-hero">
        <div class="see-hero-copy">
          <p class="see-kicker">{GEO_KICKER_HTML}</p>
          <h1 id="see-project-title">See what your home could become.</h1>
          <p class="see-dek">Upload a photo of your house, kitchen or bathroom and explore a concept for your addition or remodel.</p>
          <p class="see-note">No email or phone required for your first preview.</p>
          <div class="see-tabs" role="tablist" aria-label="Project type">
            <button type="button" class="see-tab" id="see-tab-addition" role="tab" aria-selected="true" aria-controls="see-sample-addition" data-mode="addition">Addition</button>
            <button type="button" class="see-tab" id="see-tab-kitchen" role="tab" aria-selected="false" tabindex="-1" aria-controls="see-sample-kitchen" data-mode="kitchen">Kitchen</button>
            <button type="button" class="see-tab" id="see-tab-bathroom" role="tab" aria-selected="false" tabindex="-1" aria-controls="see-sample-bathroom" data-mode="bathroom">Bathroom</button>
          </div>
          <div id="see-flow-photo" class="see-flow-panel" role="tabpanel" aria-labelledby="see-stepper-photo">
            <div class="see-drop" id="see-drop">
              <p class="see-drop-title">Choose a photo of your house or room.</p>
              <p id="see-photo-tip" class="see-fine">Straight-on curbside photo. JPEG, PNG, or WebP, up to 8 MB.</p>
              <label class="see-btn see-file-btn" id="see-file-label" for="see-file"><span id="see-file-label-text">Upload my photo</span>
                <input id="see-file" class="see-file" type="file" accept="image/jpeg,image/png,image/webp">
              </label>
              <div id="see-preview" class="see-preview" hidden></div>
            </div>
            <p id="see-photo-notice" class="see-fine">Embedded photo metadata is removed. Details visible in the photo remain.</p>
            <label class="see-check" id="see-attest-wrap" for="see-attest" hidden>
              <input id="see-attest" type="checkbox" value="yes">
              <span>I took this photo, or I have permission to upload it.</span>
            </label>
            <div class="see-actions">
              <button type="button" class="see-btn" id="see-to-project" hidden>Next: choose your project</button>
            </div>
          </div>
          <div id="see-flow-project" class="see-flow-panel" role="tabpanel" aria-labelledby="see-stepper-project" hidden>
            <h2>What should change?</h2>
            <div id="see-panel-addition" role="tabpanel" aria-labelledby="see-tab-addition" data-mode-panel="addition">
              <div class="see-selects">
                <label class="see-field" for="see-addition-type"><span>Addition</span>
                  <select id="see-addition-type">
                    <option value="Second story" selected>Second story</option>
                    <option value="Partial second story">Partial second story</option>
                    <option value="Dormer">Dormer</option>
                    <option value="Bump-out">Bump-out</option>
                    <option value="ADU">ADU</option>
                    <option value="Garage conversion">Garage conversion</option>
                    <option value="Porch">Porch</option>
                  </select>
                </label>
                <label class="see-field" for="see-addition-style"><span>Style</span>
                  <select id="see-addition-style">
                    <option value="Match existing" selected>Match existing</option>
                    <option value="Northwest contemporary">Northwest contemporary</option>
                    <option value="Craftsman">Craftsman</option>
                    <option value="Modern farmhouse">Modern farmhouse</option>
                  </select>
                </label>
                <label class="see-field" for="see-roof"><span>Roof</span>
                  <select id="see-roof">
                    <option value="Match" selected>Match existing</option>
                    <option value="Gable">Gable</option>
                    <option value="Shed">Shed</option>
                    <option value="Flat">Flat</option>
                  </select>
                </label>
              </div>
            </div>
            <div id="see-panel-kitchen" role="tabpanel" aria-labelledby="see-tab-kitchen" data-mode-panel="kitchen" hidden>
              <div class="see-selects">
                <label class="see-field" for="see-kitchen-scope"><span>Kitchen scope</span>
                  <select id="see-kitchen-scope">
                    <option value="refresh" selected>Refresh</option>
                    <option value="full-same">Full remodel, same layout</option>
                    <option value="layout-change">Layout change</option>
                  </select>
                </label>
                <label class="see-field" for="see-kitchen-style"><span>Style</span>
                  <select id="see-kitchen-style">
                    <option value="Northwest modern" selected>Northwest modern</option>
                    <option value="Warm wood / Scandinavian">Warm wood / Scandinavian</option>
                    <option value="Transitional">Transitional</option>
                    <option value="Modern farmhouse">Modern farmhouse</option>
                    <option value="Classic white">Classic white</option>
                    <option value="Spa">Spa</option>
                  </select>
                </label>
              </div>
              <p id="see-layout-flag" class="see-fine" hidden>Layout change may involve structure, plumbing, electrical and permits.</p>
            </div>
            <div id="see-panel-bathroom" role="tabpanel" aria-labelledby="see-tab-bathroom" data-mode-panel="bathroom" hidden>
              <div class="see-selects">
                <label class="see-field" for="see-bath-scope"><span>Bathroom scope</span>
                  <select id="see-bath-scope">
                    <option value="refresh" selected>Refresh</option>
                    <option value="full">Full remodel</option>
                    <option value="tub-to-shower">Tub-to-shower conversion</option>
                    <option value="curbless">Curbless walk-in shower</option>
                    <option value="double-vanity">Double vanity</option>
                  </select>
                </label>
                <label class="see-field" for="see-bath-style"><span>Style</span>
                  <select id="see-bath-style">
                    <option value="Northwest modern" selected>Northwest modern</option>
                    <option value="Warm wood / Scandinavian">Warm wood / Scandinavian</option>
                    <option value="Transitional">Transitional</option>
                    <option value="Modern farmhouse">Modern farmhouse</option>
                    <option value="Classic white">Classic white</option>
                    <option value="Spa">Spa</option>
                  </select>
                </label>
              </div>
            </div>
            <div class="see-selects">
              <label class="see-field" for="see-color"><span id="see-color-legend">Color direction (optional)</span>
                <select id="see-color">
                  <option value="No preference" selected>No preference</option>
                  <option value="White">White</option>
                  <option value="Warm wood">Warm wood</option>
                  <option value="Sage">Sage</option>
                  <option value="Navy">Navy</option>
                  <option value="Black">Black</option>
                </select>
              </label>
              <label class="see-field" for="see-note"><span>Anything you want to keep? (optional, 140 characters)</span>
                <input id="see-note" type="text" maxlength="140" placeholder="Example: keep the front porch">
              </label>
            </div>
            <div class="see-actions">
              <button type="button" class="see-btn" id="see-render">See concept</button>
            </div>
          </div>
          <noscript>
            <div class="see-fallback">
              <p>The concept preview needs JavaScript. Email <a href="mailto:{EDITORIAL_EMAIL}">{EDITORIAL_EMAIL}</a> or use the <a href="./contact.html">contact page</a>. Include the city and what you want to explore. This desk does not dispatch a crew.</p>
            </div>
          </noscript>
        </div>
        <figure class="see-stage" id="see-sample">
          <div class="see-compare" id="see-sample-addition" data-sample="addition" role="tabpanel" aria-labelledby="see-tab-addition">
            <div class="see-compare-frame" id="see-sample-frame-addition" role="group" aria-labelledby="see-tab-addition">
              <picture>
                <source type="image/webp" srcset="./assets/images/visualizer/exterior-after-800.webp 800w, ./assets/images/visualizer/exterior-after.webp 1600w" sizes="(max-width: 960px) 100vw, 680px">
                <img class="see-compare-after" src="./assets/images/visualizer/exterior-after.jpg" alt="Sample — illustrative. Two-story concept of the same house. Not a Pacific Pro Group project." width="1600" height="1075">
              </picture>
              <picture>
                <source type="image/webp" srcset="./assets/images/visualizer/exterior-before-800.webp 800w, ./assets/images/visualizer/exterior-before.webp 1600w" sizes="(max-width: 960px) 100vw, 680px">
                <img class="see-compare-before" src="./assets/images/visualizer/exterior-before.jpg" alt="Sample — illustrative. The same house before a second story. Not a Pacific Pro Group project." width="1600" height="1075" data-defer-lcp>
              </picture>
              <p class="see-tag see-tag-before">Before</p>
              <p class="see-tag see-tag-after">Concept</p>
              <span class="see-handle" aria-hidden="true"></span>
              <label class="see-range see-range-overlay" for="see-sample-range-addition"><span class="see-sr">Drag to compare. Use arrow keys to move the handle.</span>
                <input id="see-sample-range-addition" data-range="see-sample-frame-addition" type="range" min="0" max="100" value="50">
              </label>
            </div>
          </div>
          <div class="see-compare" id="see-sample-kitchen" data-sample="kitchen" role="tabpanel" aria-labelledby="see-tab-kitchen" hidden>
            <div class="see-compare-frame" id="see-sample-frame-kitchen" role="group" aria-labelledby="see-tab-kitchen">
              <picture>
                <source type="image/webp" srcset="./assets/images/visualizer/kitchen-after.webp">
                <img class="see-compare-after" src="./assets/images/visualizer/kitchen-after.jpg" alt="Sample — illustrative. The same kitchen after a remodel concept. Not a Pacific Pro Group project." width="1600" height="1075" data-defer-lcp>
              </picture>
              <picture>
                <source type="image/webp" srcset="./assets/images/visualizer/kitchen-before.webp">
                <img class="see-compare-before" src="./assets/images/visualizer/kitchen-before.jpg" alt="Sample — illustrative. The same kitchen before a remodel concept. Not a Pacific Pro Group project." width="1600" height="1075" data-defer-lcp>
              </picture>
              <p class="see-tag see-tag-before">Before</p>
              <p class="see-tag see-tag-after">Concept</p>
              <span class="see-handle" aria-hidden="true"></span>
              <label class="see-range see-range-overlay" for="see-sample-range-kitchen"><span class="see-sr">Drag to compare. Use arrow keys to move the handle.</span>
                <input id="see-sample-range-kitchen" data-range="see-sample-frame-kitchen" type="range" min="0" max="100" value="50">
              </label>
            </div>
          </div>
          <div class="see-compare" id="see-sample-bathroom" data-sample="bathroom" role="tabpanel" aria-labelledby="see-tab-bathroom" hidden>
            <div class="see-compare-frame" id="see-sample-frame-bathroom" role="group" aria-labelledby="see-tab-bathroom">
              <picture>
                <source type="image/webp" srcset="./assets/images/visualizer/bathroom-after.webp">
                <img class="see-compare-after" src="./assets/images/visualizer/bathroom-after.jpg" alt="Sample — illustrative. The same bathroom after a remodel concept. Not a Pacific Pro Group project." width="1600" height="1075" data-defer-lcp>
              </picture>
              <picture>
                <source type="image/webp" srcset="./assets/images/visualizer/bathroom-before.webp">
                <img class="see-compare-before" src="./assets/images/visualizer/bathroom-before.jpg" alt="Sample — illustrative. The same bathroom before a remodel concept. Not a Pacific Pro Group project." width="1600" height="1075" data-defer-lcp>
              </picture>
              <p class="see-tag see-tag-before">Before</p>
              <p class="see-tag see-tag-after">Concept</p>
              <span class="see-handle" aria-hidden="true"></span>
              <label class="see-range see-range-overlay" for="see-sample-range-bathroom"><span class="see-sr">Drag to compare. Use arrow keys to move the handle.</span>
                <input id="see-sample-range-bathroom" data-range="see-sample-frame-bathroom" type="range" min="0" max="100" value="50">
              </label>
            </div>
          </div>
          <figcaption class="see-caption">Sample — illustrative. Not a Pacific Pro Group project.</figcaption>
          <p class="see-drag-hint">Drag to compare.</p>
        </figure>
      </div>
      <p id="see-status" class="see-status" role="status" aria-live="polite"></p>
      <div id="see-result" class="see-result" role="tabpanel" aria-labelledby="see-stepper-see" hidden>
        <h2>Concept preview</h2>
        <p class="see-fine">Sample — illustrative. Not a Pacific Pro Group project. This is not a concept of your photo.</p>
        <p class="see-fine">Concept only. Structure, setbacks, permits and cost need separate review.</p>
        <div class="see-compare">
          <div class="see-compare-frame" id="see-result-frame">
            <img id="see-result-after" class="see-compare-after" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII=" alt="" width="1600" height="1075" data-defer-lcp>
            <img id="see-result-before" class="see-compare-before" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII=" alt="" width="1600" height="1075" data-defer-lcp>
            <p class="see-tag see-tag-before">Before</p>
            <p class="see-tag see-tag-after">Concept</p>
            <span class="see-handle" aria-hidden="true"></span>
            <label class="see-range see-range-overlay" for="see-result-range"><span class="see-sr">Drag to compare. Use arrow keys to move the handle.</span>
              <input id="see-result-range" data-range="see-result-frame" type="range" min="0" max="100" value="50">
            </label>
          </div>
        </div>
        <p class="see-trust">Your request goes to <strong>Pacific Pro Group</strong> (WA contractor registration PACIFPG765OF). Pacific Pro Group is an independent hire, not owned or operated by the Board of Project Stewardship. <a href="{LNI_URL}" target="_blank" rel="noopener">Check the registration at WA L&amp;I</a> · <a href="#independence-disclosure">Independence disclosure</a>.</p>
        <div class="see-actions">
          <button type="button" class="see-btn" id="see-unlock">Request a consultation</button>
        </div>
        <p class="see-learn-row"><a id="see-learn-link" href="./home-addition-planning.html">Home addition planning</a></p>
      </div>
      <div id="see-lead" class="see-lead" role="tabpanel" aria-labelledby="see-stepper-request" hidden>
        <p class="see-fine">A request goes to Pacific Pro Group only after you submit and check the sharing box.</p>
        <form id="see-lead-form" action="#" method="post" onsubmit="event.preventDefault()">
          <input class="see-hp" tabindex="-1" autocomplete="off" name="company_website" aria-hidden="true" aria-label="Leave this field blank" value="">
          <input type="hidden" name="consent_text_version" value="2026-10-11.1">
          <input type="hidden" name="mode" id="see-mode-field" value="addition">
          <input type="hidden" name="turnstile_token" id="see-turnstile" value="">
          <input type="hidden" name="place_id" id="see-place-id" value="">
          <input type="hidden" name="render_ids" id="see-render-ids" value="">
          <input type="hidden" name="model_used" id="see-model-used" value="">
          <input type="hidden" name="prompt_options" id="see-prompt-options" value="">
          <input type="hidden" name="utm_source" id="see-utm-source" value="">
          <input type="hidden" name="utm_medium" id="see-utm-medium" value="">
          <input type="hidden" name="utm_campaign" id="see-utm-campaign" value="">
          <input type="hidden" name="referrer" id="see-referrer" value="">
          <input type="hidden" name="landing_page" id="see-landing" value="">
          <input type="hidden" name="timestamp_pt" id="see-timestamp-pt" value="">
          <input type="hidden" name="checkbox_state" id="see-checkbox-state" value="">
          <input type="hidden" name="project_types" id="see-project-types" value="">
          <input type="hidden" name="timeline" id="see-timeline" value="">
          <input type="hidden" name="budget" id="see-budget" value="">
          <input type="hidden" name="relationship" id="see-relationship" value="">
          <input type="hidden" name="plans" id="see-plans" value="">
          <input type="hidden" name="contact_pref" id="see-contact-pref" value="">
          <input type="hidden" name="best_time" id="see-best-time" value="">
          <div id="see-step-1" class="see-step">
            <h2 id="see-step-1-title" tabindex="-1">Your project</h2>
            <div id="see-step-errors" class="see-fallback" hidden role="alert"></div>
            <p class="see-legend">Project type</p>
            <div class="see-chips" role="group" aria-label="Project type">
              <button type="button" class="see-chip" data-group="project-type" data-multi="true" data-value="Second story" aria-pressed="true">Second story</button>
              <button type="button" class="see-chip" data-group="project-type" data-multi="true" data-value="Partial second story" aria-pressed="false">Partial second story</button>
              <button type="button" class="see-chip" data-group="project-type" data-multi="true" data-value="Home addition / bump-out" aria-pressed="false">Home addition / bump-out</button>
              <button type="button" class="see-chip" data-group="project-type" data-multi="true" data-value="ADU" aria-pressed="false">ADU</button>
              <button type="button" class="see-chip" data-group="project-type" data-multi="true" data-value="Dormer" aria-pressed="false">Dormer</button>
              <button type="button" class="see-chip" data-group="project-type" data-multi="true" data-value="Garage conversion" aria-pressed="false">Garage conversion</button>
              <button type="button" class="see-chip" data-group="project-type" data-multi="true" data-value="Kitchen remodel" aria-pressed="false">Kitchen remodel</button>
              <button type="button" class="see-chip" data-group="project-type" data-multi="true" data-value="Bathroom remodel" aria-pressed="false">Bathroom remodel</button>
              <button type="button" class="see-chip" data-group="project-type" data-multi="true" data-value="Whole-home remodel" aria-pressed="false">Whole-home remodel</button>
              <button type="button" class="see-chip" data-group="project-type" data-multi="true" data-value="Other" aria-pressed="false">Other</button>
            </div>
            <p class="see-legend">Timeline to start</p>
            <div class="see-chips" role="group" aria-label="Timeline to start">
              <button type="button" class="see-chip" data-group="timeline" data-value="Within 3 months" aria-pressed="false">Within 3 months</button>
              <button type="button" class="see-chip" data-group="timeline" data-value="3–6 months" aria-pressed="false">3–6 months</button>
              <button type="button" class="see-chip" data-group="timeline" data-value="6–12 months" aria-pressed="false">6–12 months</button>
              <button type="button" class="see-chip" data-group="timeline" data-value="12+ months" aria-pressed="false">12+ months</button>
              <button type="button" class="see-chip" data-group="timeline" data-value="Just exploring" aria-pressed="false">Just exploring</button>
            </div>
            <p class="see-legend">Your rough budget, which helps us prepare</p>
            <div class="see-chips" role="group" aria-label="Your rough budget, which helps us prepare">
              <button type="button" class="see-chip" data-group="budget" data-value="Under $50k" aria-pressed="false">Under $50k</button>
              <button type="button" class="see-chip" data-group="budget" data-value="$50k–$100k" aria-pressed="false">$50k–$100k</button>
              <button type="button" class="see-chip" data-group="budget" data-value="$100k–$250k" aria-pressed="false">$100k–$250k</button>
              <button type="button" class="see-chip" data-group="budget" data-value="$250k–$500k" aria-pressed="false">$250k–$500k</button>
              <button type="button" class="see-chip" data-group="budget" data-value="$500k+" aria-pressed="false">$500k+</button>
              <button type="button" class="see-chip" data-group="budget" data-value="Not sure yet" aria-pressed="false">Not sure yet</button>
            </div>
            <p class="see-legend">Your relationship to the property</p>
            <div class="see-chips" role="group" aria-label="Your relationship to the property">
              <button type="button" class="see-chip" data-group="relationship" data-value="I own it" aria-pressed="false">I own it</button>
              <button type="button" class="see-chip" data-group="relationship" data-value="Buying it" aria-pressed="false">Buying it</button>
              <button type="button" class="see-chip" data-group="relationship" data-value="Renting" aria-pressed="false">Renting</button>
              <button type="button" class="see-chip" data-group="relationship" data-value="Other" aria-pressed="false">Other</button>
            </div>
            <p class="see-legend">Plans so far (optional)</p>
            <div class="see-chips" role="group" aria-label="Plans so far">
              <button type="button" class="see-chip" data-group="plans" data-value="Just ideas" aria-pressed="false">Just ideas</button>
              <button type="button" class="see-chip" data-group="plans" data-value="Have sketches/photos" aria-pressed="false">Have sketches/photos</button>
              <button type="button" class="see-chip" data-group="plans" data-value="Working with an architect/designer" aria-pressed="false">Working with an architect/designer</button>
              <button type="button" class="see-chip" data-group="plans" data-value="Have drawings/permit set" aria-pressed="false">Have drawings/permit set</button>
            </div>
            <div id="see-places" hidden>
              <label class="see-field" for="see-places-input"><span>Address</span>
                <input id="see-places-input" type="text" autocomplete="street-address" placeholder="Start typing an address">
              </label>
              <div id="see-places-host"></div>
              <p id="see-powered-by" class="see-powered" hidden>Google Maps</p>
            </div>
            <div id="see-streetview" hidden>
              <p class="see-fine">Is this your house? Street View is shown unmodified. It is not sent with your photo.</p>
              <iframe id="see-streetview-frame" title="Street View near this address" loading="lazy" referrerpolicy="strict-origin" style="width:100%;height:220px;border:0;border-radius:12px;background:#e7e2d8"></iframe>
            </div>
            <div id="see-address-plain">
              <label class="see-field" id="see-lead-address-wrap" for="see-lead-address"><span>Property address (optional)</span>
                <input id="see-lead-address" name="address" type="text" autocomplete="street-address" placeholder="Street, city, Washington">
              </label>
            </div>
            <label class="see-field" for="see-city"><span>City</span>
              <select id="see-city" name="city">
              <option value="">Choose a city</option>
{city_options}
              </select>
            </label>
            <label class="see-field" for="see-zip"><span>ZIP</span>
              <input id="see-zip" name="zip" type="text" inputmode="numeric" maxlength="5" autocomplete="postal-code" pattern="[0-9]{{5}}">
            </label>
            <button type="button" class="see-btn" id="see-to-step-2">Continue</button>
          </div>
          <div id="see-step-2" class="see-step" hidden>
            <h2 id="see-step-2-title" tabindex="-1">How to reach you</h2>
            <div id="see-turnstile-widget"></div>
            <label class="see-field" for="see-name"><span>First and last name</span>
              <input id="see-name" name="name" type="text" autocomplete="name" required>
            </label>
            <label class="see-field" for="see-email"><span>Email</span>
              <input id="see-email" name="email" type="email" autocomplete="email" required>
            </label>
            <label class="see-field" for="see-phone"><span>Phone (optional)</span>
              <input id="see-phone" name="phone" type="tel" autocomplete="tel">
            </label>
            <p class="see-legend">Preferred contact</p>
            <div class="see-chips" role="group" aria-label="Preferred contact">
              <button type="button" class="see-chip" data-group="contact-pref" data-value="Email" aria-pressed="true">Email</button>
              <button type="button" class="see-chip" data-group="contact-pref" data-value="Phone call" aria-pressed="false">Phone call</button>
              <button type="button" class="see-chip" data-group="contact-pref" data-value="Text" aria-pressed="false">Text</button>
            </div>
            <p class="see-legend">Best time</p>
            <div class="see-chips" role="group" aria-label="Best time">
              <button type="button" class="see-chip" data-group="best-time" data-value="Mornings" aria-pressed="false">Mornings</button>
              <button type="button" class="see-chip" data-group="best-time" data-value="Afternoons" aria-pressed="false">Afternoons</button>
              <button type="button" class="see-chip" data-group="best-time" data-value="Evenings" aria-pressed="false">Evenings</button>
              <button type="button" class="see-chip" data-group="best-time" data-value="Weekends" aria-pressed="false">Weekends</button>
            </div>
            <label class="see-field" for="see-else"><span>Anything else? (optional, 500 characters)</span>
              <textarea id="see-else" name="note" maxlength="500"></textarea>
            </label>
            <label class="see-field" for="see-more-photos"><span>Add more photos (optional, up to 5)</span>
              <input id="see-more-photos" name="more_photos" type="file" accept="image/jpeg,image/png,image/webp" multiple>
            </label>
            <label class="see-check" for="see-consent-share">
              <input id="see-consent-share" name="consent_share" type="checkbox" value="yes" required>
              <span>I ask Board of Project Stewardship to send my project request, contact details, property address, and selected photos and concepts to <strong>Pacific Pro Group</strong> (WA contractor registration PACIFPG765OF), so it can contact me about this project using my selected contact method. This request goes to Pacific Pro Group only. <a href="./privacy.html">Privacy</a> · <a href="#independence-disclosure">Independence disclosure</a>.</span>
            </label>
            <label class="see-check" id="see-text-consent" for="see-consent-text" hidden>
              <input id="see-consent-text" name="consent_text" type="checkbox" value="yes">
              <span>By checking this box and submitting, I electronically sign and agree to receive text messages from Pacific Pro Group at the number I provided about this project, including offers for its services, using automated technology. Consent is optional and is not a condition of purchase. Message frequency varies. Msg &amp; data rates may apply. Reply STOP to opt out or HELP for help. Texting is not turned on until that program is ready. <a href="./privacy.html">Privacy</a>.</span>
            </label>
            <label class="see-check" for="see-consent-news">
              <input id="see-consent-news" name="consent_newsletter" type="checkbox" value="yes">
              <span>Email me Board of Project Stewardship planning guides and updates. Unsubscribe at any time.</span>
            </label>
            <button type="submit" class="see-btn" id="see-lead-submit">Send request</button>
            <button type="button" class="see-btn-secondary" id="see-back-step">Back</button>
            <p id="see-demo-success" class="see-fallback" hidden>Nothing was sent. Use the contact page while the concept service is not connected.</p>
          </div>
        </form>
      </div>
    </div>
    <script>
    (function () {{
      var root = document.getElementById("plan-home-hero");
      if (!root) return;
      function load() {{
        if (root.getAttribute("data-js") === "1") return;
        root.setAttribute("data-js", "1");
        var s = document.createElement("script");
        s.type = "module";
        s.src = "/assets/js/visualizer.js";
        document.body.appendChild(s);
      }}
      if (!("IntersectionObserver" in window)) {{ load(); return; }}
      var io = new IntersectionObserver(function (entries) {{
        for (var i = 0; i < entries.length; i++) {{
          if (entries[i].isIntersecting) {{ load(); io.disconnect(); break; }}
        }}
      }}, {{ rootMargin: "240px" }});
      io.observe(root);
    }})();
    </script>
  </section>"""
    css = '  <link rel="stylesheet" href="/assets/css/visualizer.css">\n'
    return html_block, css

def home_flashlight_hero(supporting: bool = False) -> tuple[str, str, str] | None:
    """Homepage hero: ambient sketch-to-home video, flashlight only if playback fails.

    Returns (html, extra_head, extra_scripts), or None when the stills are not on disk.
    prefers-reduced-motion hides the video and shows the finished still.
    Static camera — no orbit. Site nav stays in the sticky header above this block.
    """
    wire_rel = "assets/hero/hero-wireframe.jpg"
    finished_rel = "assets/hero/hero-finished.jpg"
    video_rel = "assets/hero/board-sketch-to-home.mp4"
    poster_rel = "assets/hero/board-sketch-to-home-poster.jpg"
    if not (asset_exists(wire_rel) and asset_exists(finished_rel)):
        return None
    def _layer(rel: str) -> tuple[str, str]:
        variants = [(cand, width) for cand, width in variant_rels(rel) if width in (640, 1280)]
        if not variants:
            return prefix_asset(rel), ""
        src_rel = variants[-1][0]
        srcset = ", ".join(f"{prefix_asset(cand)} {width}w" for cand, width in variants)
        return prefix_asset(src_rel), srcset

    wire, wire_set = _layer(wire_rel)
    finished, fin_set = _layer(finished_rel)
    play_rel = playback_rel(video_rel) if asset_exists(video_rel) else ""
    video = prefix_asset(play_rel) if play_rel else ""
    poster_file = poster_rel_for(video_rel) or (poster_rel if asset_exists(poster_rel) else "")
    poster = prefix_asset(poster_file) if poster_file else finished
    wire_attr = f' srcset="{wire_set}" sizes="100vw"' if wire_set else ""
    fin_attr = f' srcset="{fin_set}" sizes="100vw"' if fin_set else ""
    video_html = ""
    play_html = ""
    if video:
        video_html = f"""      <video class="hero-ambient-video" muted loop playsinline preload="none" poster="{poster}">
        <source src="{video}" type="video/mp4">
      </video>"""
        play_html = """    <div class="hero-play-slot">
      <button type="button" class="hero-play" id="home-hero-play">Play video</button>
      <button type="button" class="hero-play hero-pause" id="home-hero-pause">Pause video</button>
    </div>"""
    section_cls = "flashlight-hero is-supporting" if supporting else "flashlight-hero"
    heading = "h2" if supporting else "h1"
    finished_attrs = ' decoding="async" data-defer-lcp loading="lazy"' if supporting else ' decoding="async" fetchpriority="high"'
    wire_attrs = ' decoding="async" data-defer-lcp loading="lazy"'
    html_block = f"""  <section class="{section_cls}" id="home-hero" aria-labelledby="home-hero-title">
    <div class="hero-stage">
      <img class="hero-layer hero-layer-finished" src="{finished}"{fin_attr} alt="Finished home concept in Puget Sound" width="1280" height="723"{finished_attrs}>
      <img class="hero-layer hero-layer-wire" id="home-hero-wire" src="{wire}"{wire_attr} alt="Line drawing of the same home concept in Puget Sound" width="1280" height="723"{wire_attrs}>
{video_html}
    </div>
    <div class="hero-scrim" aria-hidden="true"></div>
    <div class="hero-vignette" aria-hidden="true"></div>
    <div class="hero-cursor" id="home-hero-ring" aria-hidden="true"></div>
    <p class="hero-hint" id="home-hero-hint"><span class="hero-hint-video">Plans assemble into the finished home</span><span class="hero-hint-flashlight"><span class="hero-hint-fine">Hover to reveal the finished home</span><span class="hero-hint-coarse">Drag to reveal the finished home</span></span></p>
{play_html}
    <div class="hero-copy">
      <p class="hero-kicker">{GEO_KICKER_HTML}</p>
      <{heading} id="home-hero-title">Remodel directories and permit guides</{heading}>
      <p class="hero-dek">See the build emerge from the plan. Educational homeowner concept — framing to finished cedar and glass. Illustrative media for Board of Project Stewardship, not a bid or stamped plan.</p>
      <div class="hero-ctas">
        <a class="hero-btn" href="./directory.html">Browse directories</a>
        <a class="hero-link" href="./build-walkthrough.html">Explore walkthrough</a>
      </div>
    </div>
    <p class="hero-credit">Finished home concept and its plan drawing in Puget Sound.</p>
  </section>
  <noscript><style>.flashlight-hero .hero-layer-wire,.flashlight-hero .hero-hint,.flashlight-hero .hero-cursor{{display:none!important}}</style></noscript>"""
    if supporting:
        preload = ""
    elif fin_set:
        preload = f'  <link rel="preload" as="image" href="{finished}" imagesrcset="{fin_set}" imagesizes="100vw" fetchpriority="high">'
    else:
        preload = f'  <link rel="preload" as="image" href="{finished}" fetchpriority="high">'
    extra_head = f"""{preload}
  <style>
    .flashlight-hero {{
      --hero-gutter: clamp(18px, 4.6vw, 72px);
      position: relative;
      isolation: isolate;
      overflow: hidden;
      min-height: max(560px, calc(100dvh - 4rem));
      height: max(560px, calc(100dvh - 4rem));
      background: #0c0c0c;
      color: #F2F2EE;
      cursor: auto;
      touch-action: pan-y;
    }}
    @media (hover: none) {{
      .flashlight-hero {{ cursor: auto; }}
    }}
    .flashlight-hero .hero-stage,
    .flashlight-hero .hero-layer,
    .flashlight-hero .hero-ambient-video {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
    }}
    .flashlight-hero .hero-stage {{ z-index: 0; background: #0c0c0c; }}
    .flashlight-hero .hero-layer {{
      object-fit: cover;
      object-position: center center;
      user-select: none;
      -webkit-user-drag: none;
    }}
    .flashlight-hero .hero-layer-finished {{ z-index: 1; }}
    .flashlight-hero .hero-layer-wire {{
      z-index: 2;
      display: none;
      -webkit-mask-repeat: no-repeat;
      mask-repeat: no-repeat;
    }}
    .flashlight-hero.is-flashlight .hero-layer-wire {{ display: block; }}
    .flashlight-hero.is-flashlight {{ cursor: none; }}
    .flashlight-hero .hero-ambient-video {{
      display: none;
      z-index: 2;
      object-fit: cover;
      object-position: center center;
      pointer-events: none;
    }}
    .flashlight-hero.is-video-playing .hero-ambient-video {{ display: block; }}
    .flashlight-hero .hero-play-slot {{
      position: absolute;
      z-index: 7;
      top: 46%;
      left: 62%;
      transform: translate(-50%, -50%);
    }}
    .flashlight-hero .hero-play {{
      position: static;
      z-index: 7;
      margin: 0;
      padding: 0.9rem 1.1rem;
      border: 1px solid #F2F2EE;
      border-radius: 999px;
      background: rgba(12,12,12,0.72);
      color: #F2F2EE;
      font: 700 11px/1 Inter, system-ui, sans-serif;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      cursor: pointer;
    }}
    .flashlight-hero .hero-play:hover,
    .flashlight-hero .hero-play:focus-visible {{ color: #4ade80; border-color: #4ade80; outline: none; }}
    .flashlight-hero .hero-pause {{ display: none; }}
    .flashlight-hero.is-video-playing .hero-play:not(.hero-pause) {{ display: none; }}
    .flashlight-hero.is-video-playing .hero-pause {{ display: inline-block; }}
    .flashlight-hero.is-reduced .hero-play,
    .flashlight-hero.is-flashlight .hero-play {{ display: none; }}
    .flashlight-hero.is-video-playing {{
      cursor: auto;
    }}
    .flashlight-hero.is-video-playing .hero-layer-wire,
    .flashlight-hero.is-video-playing .hero-cursor {{
      display: none !important;
    }}
    .flashlight-hero.is-video-playing .hero-hint-flashlight {{
      display: none !important;
    }}
    .flashlight-hero:not(.is-video-playing) .hero-hint-video {{
      display: none !important;
    }}
    .flashlight-hero .hero-scrim,
    .flashlight-hero .hero-vignette {{
      position: absolute;
      inset: 0;
      z-index: 3;
      pointer-events: none;
    }}
    .flashlight-hero .hero-scrim {{
      background:
        linear-gradient(90deg, rgba(6,7,7,.94) 0%, rgba(6,7,7,.82) 24%, rgba(6,7,7,.42) 46%, rgba(6,7,7,0) 64%),
        linear-gradient(0deg, rgba(8,9,9,.78) 0%, rgba(8,9,9,0) 36%),
        linear-gradient(180deg, rgba(8,9,9,.55) 0%, rgba(8,9,9,0) 18%);
    }}
    .flashlight-hero .hero-vignette {{
      background: radial-gradient(ellipse at 62% 48%, transparent 42%, rgba(0,0,0,.45) 100%);
    }}
    .flashlight-hero .hero-cursor {{
      position: absolute;
      z-index: 6;
      top: 0;
      left: 0;
      width: 28px;
      height: 28px;
      margin: -14px 0 0 -14px;
      border: 1px solid rgba(242,242,238,.55);
      border-radius: 50%;
      box-shadow: 0 0 0 1px rgba(0,0,0,.35);
      pointer-events: none;
      opacity: 0;
      will-change: transform;
    }}
    .flashlight-hero.is-hovering .hero-cursor {{ opacity: 1; }}
    .flashlight-hero .hero-hint {{
      position: absolute;
      z-index: 5;
      top: 1.25rem;
      right: var(--hero-gutter);
      max-width: 26ch;
      margin: 0;
      text-align: right;
      font-size: 11px;
      font-weight: 600;
      letter-spacing: .12em;
      text-transform: uppercase;
      line-height: 1.5;
      color: rgba(242,242,238,.62);
      pointer-events: none;
      transition: opacity .35s ease;
    }}
    .flashlight-hero .hero-hint-coarse {{ display: none; }}
    .flashlight-hero .hero-copy {{
      position: absolute;
      z-index: 5;
      left: var(--hero-gutter);
      bottom: clamp(64px, 11vh, 120px);
      max-width: 36rem;
    }}
    .flashlight-hero .hero-kicker {{
      margin: 0;
      color: #4ade80;
      font-size: 11px;
      font-weight: 600;
      letter-spacing: .16em;
      text-transform: uppercase;
    }}
    .flashlight-hero h1,
    .flashlight-hero h2 {{
      margin: 14px 0 0;
      max-width: 16ch;
      color: #fff;
      font-family: Inter, system-ui, sans-serif;
      font-weight: 600;
      font-size: clamp(34px, 4.4vw, 58px);
      line-height: 1.05;
      letter-spacing: -0.02em;
    }}
    .flashlight-hero .hero-dek {{
      margin: 16px 0 0;
      max-width: 42ch;
      color: rgba(242,242,238,.8);
      font-size: 15px;
      font-weight: 400;
      line-height: 1.55;
    }}
    .flashlight-hero .hero-ctas {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 22px 28px;
      margin-top: 28px;
    }}
    .flashlight-hero .hero-btn,
    .flashlight-hero .hero-link {{
      cursor: pointer;
    }}
    .flashlight-hero .hero-btn {{
      display: inline-flex;
      align-items: center;
      padding: 14px 18px;
      background: #F2F2EE;
      color: #0E0F0F;
      text-decoration: none;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: .14em;
      text-transform: uppercase;
      border: 1px solid #F2F2EE;
      transition: background .35s ease, color .35s ease;
    }}
    .flashlight-hero .hero-btn:hover {{
      background: transparent;
      color: #F2F2EE;
    }}
    .flashlight-hero .hero-link {{
      color: #F2F2EE;
      text-decoration: none;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: .14em;
      text-transform: uppercase;
      border-bottom: 1px solid rgba(242,242,238,.35);
      padding-bottom: 3px;
    }}
    .flashlight-hero .hero-link:hover {{
      color: #4ade80;
      border-color: #4ade80;
    }}
    .flashlight-hero a:focus-visible {{
      outline: 2px solid #4ade80;
      outline-offset: 3px;
    }}
    .flashlight-hero .hero-credit {{
      position: absolute;
      z-index: 5;
      right: var(--hero-gutter);
      bottom: 22px;
      margin: 0;
      font-size: 10px;
      font-weight: 600;
      letter-spacing: .14em;
      text-transform: uppercase;
      color: rgba(242,242,238,.72);
      pointer-events: none;
    }}
    @media (max-width: 860px) {{
      .flashlight-hero {{
        display: flex;
        flex-direction: column;
        justify-content: flex-end;
        height: auto;
        min-height: max(640px, calc(100dvh - 4rem));
        padding: 1.5rem var(--hero-gutter) 3.5rem;
        cursor: auto;
      }}
      .flashlight-hero .hero-cursor {{ display: none; }}
      .flashlight-hero .hero-hint {{
        top: auto;
        right: auto;
        left: var(--hero-gutter);
        bottom: auto;
        text-align: left;
        position: relative;
        margin: 0 0 12px;
      }}
      .flashlight-hero .hero-copy {{
        position: relative;
        left: auto;
        right: auto;
        bottom: auto;
        max-width: none;
      }}
      .flashlight-hero .hero-scrim {{
        background: linear-gradient(0deg, rgba(6,7,7,.94) 0%, rgba(6,7,7,.55) 46%, rgba(6,7,7,.35) 100%);
      }}
    }}
    @media (hover: none), (pointer: coarse) {{
      .flashlight-hero .hero-hint-fine {{ display: none; }}
      .flashlight-hero .hero-hint-coarse {{ display: inline; }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .flashlight-hero {{ cursor: auto; }}
      .flashlight-hero .hero-btn {{ transition: none; }}
      .flashlight-hero .hero-layer-wire,
      .flashlight-hero .hero-cursor,
      .flashlight-hero .hero-hint,
      .flashlight-hero .hero-play,
      .flashlight-hero .hero-ambient-video {{ display: none !important; }}
    }}
    .flashlight-hero.is-supporting {{
      display: flex;
      flex-direction: column;
      justify-content: flex-start;
      height: auto;
      min-height: 34rem;
      padding: 1.35rem var(--hero-gutter) 1.25rem;
      cursor: auto;
    }}
    .flashlight-hero.is-supporting .hero-cursor {{ display: none; }}
    .flashlight-hero.is-supporting .hero-hint {{
      position: relative;
      z-index: 5;
      top: auto;
      right: auto;
      left: auto;
      align-self: flex-start;
      max-width: 22rem;
      margin: 0 12rem 0 0;
      text-align: left;
      color: rgba(242,242,238,.94);
    }}
    .flashlight-hero.is-supporting .hero-play-slot {{
      position: absolute;
      z-index: 7;
      top: 1.35rem;
      right: var(--hero-gutter);
      left: auto;
      transform: none;
    }}
    .flashlight-hero.is-supporting .hero-copy {{
      position: relative;
      z-index: 5;
      left: auto;
      right: auto;
      bottom: auto;
      max-width: min(36rem, calc(100% - 12rem));
      margin-top: auto;
      padding-top: 1.5rem;
    }}
    .flashlight-hero.is-supporting .hero-credit {{
      position: relative;
      z-index: 5;
      right: auto;
      bottom: auto;
      align-self: flex-end;
      max-width: 28rem;
      margin-top: 1rem;
      text-align: right;
      color: rgba(242,242,238,.78);
    }}
    .flashlight-hero.is-supporting .hero-scrim {{
      background:
        linear-gradient(180deg, rgba(8,9,9,.78) 0%, rgba(8,9,9,.18) 24%, rgba(8,9,9,.2) 52%, rgba(8,9,9,.86) 100%),
        linear-gradient(90deg, rgba(6,7,7,.9) 0%, rgba(6,7,7,.62) 40%, rgba(6,7,7,.16) 72%, rgba(6,7,7,0) 100%);
    }}
    @media (max-width: 900px) {{
      .flashlight-hero.is-supporting {{
        min-height: 40rem;
      }}
      .flashlight-hero.is-supporting .hero-hint {{
        margin: 0 0 0.9rem;
        max-width: none;
      }}
      .flashlight-hero.is-supporting .hero-play-slot {{
        position: relative;
        top: auto;
        right: auto;
        align-self: flex-start;
        margin: 0 0 1.25rem;
      }}
      .flashlight-hero.is-supporting .hero-copy {{
        max-width: none;
        margin-top: 0;
        padding-top: 0;
      }}
      .flashlight-hero.is-supporting .hero-credit {{
        align-self: flex-start;
        text-align: left;
        max-width: none;
      }}
      .flashlight-hero.is-supporting .hero-scrim {{
        background: linear-gradient(180deg, rgba(6,7,7,.84) 0%, rgba(6,7,7,.68) 48%, rgba(6,7,7,.9) 100%);
      }}
    }}
  </style>
"""
    extra_scripts = """  <script>
(function () {
  var hero = document.getElementById('home-hero');
  var wire = document.getElementById('home-hero-wire');
  var ring = document.getElementById('home-hero-ring');
  var hint = document.getElementById('home-hero-hint');
  var video = hero ? hero.querySelector('.hero-ambient-video') : null;
  if (!hero || !wire) return;

  var motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  var hoverQuery = window.matchMedia('(hover: hover) and (pointer: fine)');
  var mx = 0.62;
  var my = 0.46;
  var radiusPx = 0;
  var targetR = 0;
  var hovering = false;
  var activePointer = null;
  var rafId = 0;
  var videoMode = false;
  var flashlightArmed = false;

  function reduced() { return motionQuery.matches; }
  function finePointer() { return hoverQuery.matches; }

  function baseRadius() {
    return Math.min(hero.clientWidth, hero.clientHeight) * 0.34;
  }

  function applyMask() {
    var w = hero.clientWidth;
    var h = hero.clientHeight;
    var x = mx * w;
    var y = my * h;
    var r = Math.max(0, radiusPx);
    if (ring) ring.style.transform = 'translate3d(' + x + 'px,' + y + 'px,0)';
    if (reduced() || videoMode || r < 2) {
      wire.style.webkitMaskImage = 'none';
      wire.style.maskImage = 'none';
      return;
    }
    var soft = Math.max(42, r * 0.58);
    var inner = Math.max(0, r * 0.42);
    var hole = 'radial-gradient(circle ' + (r + soft).toFixed(1) + 'px at ' + x.toFixed(1) + 'px ' + y.toFixed(1) + 'px, transparent 0%, transparent ' + inner.toFixed(1) + 'px, rgba(0,0,0,0.28) ' + r.toFixed(1) + 'px, #000 ' + (r + soft).toFixed(1) + 'px)';
    wire.style.webkitMaskImage = hole;
    wire.style.maskImage = hole;
  }

  function onPoint(clientX, clientY) {
    var rect = hero.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    mx = Math.min(1, Math.max(0, (clientX - rect.left) / rect.width));
    my = Math.min(1, Math.max(0, (clientY - rect.top) / rect.height));
  }

  function openSpotlight() {
    hovering = true;
    hero.classList.add('is-hovering');
    targetR = baseRadius();
    if (hint) hint.style.opacity = '0.28';
  }

  function closeSpotlight() {
    hovering = false;
    activePointer = null;
    hero.classList.remove('is-hovering');
    targetR = 0;
    if (hint) hint.style.opacity = '';
  }

  function interactiveTarget(node) {
    return node && node.closest && node.closest('a, button');
  }

  function stopFlashlightLoop() {
    if (rafId) {
      window.cancelAnimationFrame(rafId);
      rafId = 0;
    }
  }

  function startFlashlightLoop() {
    if (!rafId) rafId = window.requestAnimationFrame(tick);
  }

  function enableVideoMode() {
    videoMode = true;
    flashlightArmed = false;
    hero.classList.add('is-video-playing');
    hero.classList.remove('is-flashlight');
    closeSpotlight();
    stopFlashlightLoop();
    radiusPx = 0;
    targetR = 0;
    applyMask();
    if (video) {
      video.style.display = '';
    }
  }

  function enableFlashlightFallback() {
    videoMode = false;
    flashlightArmed = true;
    hero.classList.remove('is-video-playing');
    hero.classList.add('is-flashlight');
    if (video) {
      try { video.pause(); } catch (err) {}
      video.style.display = 'none';
    }
    if (!reduced()) startFlashlightLoop();
  }

  var playBtn = document.getElementById('home-hero-play');
  function showStill() {
    videoMode = false;
    hero.classList.remove('is-video-playing');
    if (video) {
      try { video.pause(); } catch (err) {}
    }
  }
  function playHeroVideo() {
    if (reduced() || !video) return;
    video.muted = true;
    video.setAttribute('playsinline', '');
    video.preload = 'auto';
    var onFail = function () { enableFlashlightFallback(); };
    video.addEventListener('error', onFail, { once: true });
    var started = function () {
      if (!video.paused) enableVideoMode();
      else onFail();
    };
    var playPromise = video.play();
    if (playPromise && typeof playPromise.then === 'function') playPromise.then(started).catch(onFail);
    else started();
  }
  if (playBtn) {
    playBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      e.preventDefault();
      playHeroVideo();
    });
  }
  var pauseBtn = document.getElementById('home-hero-pause');
  if (pauseBtn) {
    pauseBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      e.preventDefault();
      showStill();
    });
  }

  hero.addEventListener('pointerdown', function (e) {
    if (reduced() || videoMode || !flashlightArmed) return;
    if (e.pointerType === 'touch' || e.pointerType === 'pen') {
      if (interactiveTarget(e.target)) return;
      activePointer = e.pointerId;
      try { hero.setPointerCapture(e.pointerId); } catch (err) {}
    }
    onPoint(e.clientX, e.clientY);
    openSpotlight();
  });

  hero.addEventListener('pointermove', function (e) {
    if (reduced() || videoMode || !flashlightArmed) return;
    if (e.pointerType === 'touch' || e.pointerType === 'pen') {
      if (activePointer !== e.pointerId) return;
    }
    onPoint(e.clientX, e.clientY);
    openSpotlight();
  });

  hero.addEventListener('pointerup', function (e) {
    if (activePointer === e.pointerId) activePointer = null;
    if (!finePointer()) closeSpotlight();
  });

  hero.addEventListener('pointercancel', function () {
    if (!finePointer()) closeSpotlight();
  });

  hero.addEventListener('pointerleave', function () {
    if (activePointer !== null) return;
    closeSpotlight();
  });

  function tick() {
    if (!reduced() && flashlightArmed && !videoMode) {
      targetR = hovering ? baseRadius() : 0;
      radiusPx += (targetR - radiusPx) * 0.12;
      if (!hovering && radiusPx < 0.6) radiusPx = 0;
      applyMask();
    }
    rafId = window.requestAnimationFrame(tick);
  }

  function syncMotion() {
    hero.classList.toggle('is-reduced', reduced());
    if (reduced()) {
      closeSpotlight();
      radiusPx = 0;
      targetR = 0;
      applyMask();
      videoMode = false;
      flashlightArmed = false;
      hero.classList.remove('is-video-playing');
      hero.classList.remove('is-flashlight');
      if (video) {
        try { video.pause(); } catch (err) {}
        video.style.display = 'none';
      }
      stopFlashlightLoop();
      return;
    }
    showStill();
  }

  if (motionQuery.addEventListener) motionQuery.addEventListener('change', syncMotion);
  else if (motionQuery.addListener) motionQuery.addListener(syncMotion);
  window.addEventListener('resize', function () {
    if (hovering && flashlightArmed && !videoMode) targetR = baseRadius();
    applyMask();
  });
  syncMotion();
})();
  </script>
"""
    return html_block, extra_head, extra_scripts


def build_about() -> str:
    # Six stewardship layers live in STEWARDSHIP_LAYERS / integrity_shield_html().
    ctas = [
        ("./additions.html", "Browse Additions Directory", True),
        ("./custom-homes.html", "Custom Homes", False),
        ("./edmonds-custom-homes.html", "Edmonds custom homes", False),
        ("./kitchen.html", "Kitchen", False),
        ("./bathrooms.html", "Bathrooms", False),
        ("./commercial.html", "Commercial", False),
        ("./spec-homes.html", "Spec Homes", False),
        ("./trades.html", "Trades", False),
        ("./blog.html", "Blog", False),
        ("./good-steward.html", "Good Steward", False),
    ]
    cta_html = []
    for href, label, primary in ctas:
        if primary:
            cls = "bg-primary text-white hover:bg-emerald-700 shadow-glow-sleek"
        else:
            cls = "border border-white/20 bg-white/5 text-white hover:border-secondary hover:text-secondary"
        cta_html.append(
            f'<a href="{href}" class="{cls} px-5 py-3.5 rounded font-bold uppercase tracking-wider text-xs transition text-center">{esc(label)}</a>'
        )

    def img_card(rel: str, alt: str, caption: str, *, html_caption: str | None = None) -> str:
        if not asset_exists(rel):
            return ""
        src = prefix_asset(rel, "")
        alt_text = polish_photo_alt(alt, "Puget Sound", illustrative=True)
        cap_html = html_caption if html_caption is not None else esc(polish_photo_caption(caption or alt, "Puget Sound"))
        return f"""        <figure class="overflow-hidden rounded-xl border border-white/10 bg-charcoal">
          <img src="{src}" alt="{esc(alt_text)}" class="w-full h-44 sm:h-52 object-cover" width="1200" height="675" loading="lazy" data-defer-lcp>
          <figcaption class="px-3 py-2 text-xs text-slate-300 font-light leading-snug">{cap_html}</figcaption>
        </figure>"""

    process_steps = [
        (
            "01",
            "fa-magnifying-glass-chart",
            "Research",
            "Study how additions and remodels actually run across King County, Snohomish County, and Seattle — AHJ norms, coastal detailing, and stay-in-home vs vacate patterns.",
            "assets/images/home-process-research.webp",
            "Plans and research materials for a Puget Sound remodel",
        ),
        (
            "02",
            "fa-id-card",
            "Verify",
            "Cross-check public WA L&I signals and third-party review aggregates. Prefer firms homeowners can re-verify themselves before a deposit.",
            "assets/images/home-process-verify.webp",
            "License and standards check for a Puget Sound remodel",
        ),
        (
            "03",
            "fa-house-chimney-window",
            "Local mastery",
            "Weight local height limits, critical areas, and coastal weather sequencing — including Edmonds Bowl rules where they apply — not generic statewide marketing claims.",
            "assets/images/home-process-build.webp",
            "Home addition under construction in Puget Sound",
        ),
        (
            "04",
            "fa-list-check",
            "Editorial shortlist",
            "Publish ranked directories and field guides so homeowners can compare firms against standards — not paid placement.",
            "assets/images/home-process-shortlist.webp",
            "Directory shortlist notes for Puget Sound remodelers",
        ),
    ]
    process_cards = []
    for num, icon, title, blurb, rel, alt in process_steps:
        media = ""
        if asset_exists(rel):
            src = prefix_asset(rel, "")
            alt_text = polish_photo_alt(alt, "Puget Sound", illustrative=True)
            cap = polish_photo_caption(alt, "Puget Sound")
            media = (
                f'<figure class="mb-4"><img src="{src}" alt="{esc(alt_text)}" '
                f'class="w-full h-36 object-cover rounded-lg border border-white/10" '
                f'width="800" height="450" loading="lazy" data-defer-lcp>'
                f'<figcaption class="mt-2 text-xs text-slate-400 font-light leading-snug">{esc(cap)}</figcaption></figure>'
            )
        process_cards.append(f"""        <div class="bg-charcoal border border-white/10 hover:border-primary/40 rounded-xl p-5 card-hover">
          {media}
          <div class="flex items-center gap-3 mb-3">
            <span class="text-secondary font-black text-sm tracking-widest">{num}</span>
            <i class="fas {icon} text-secondary"></i>
            <h3 class="text-lg font-black text-white tracking-tight">{esc(title)}</h3>
          </div>
          <p class="text-sm text-slate-400 font-light leading-relaxed">{esc(blurb)}</p>
        </div>""")

    gallery = "\n".join(
        filter(
            None,
            [
                img_card(
                    "assets/images/home-process-build.webp",
                    "Home addition exterior in Puget Sound",
                    "Home addition exterior in Puget Sound.",
                ),
                img_card(
                    "assets/images/home-ppg-addition.webp",
                    "Remodel exterior on a Puget Sound house",
                    "Remodel exterior on a Puget Sound house.",
                ),
                img_card(
                    "assets/images/home-ppg-interior.webp",
                    "Remodeled kitchen interior in Puget Sound",
                    "Remodeled kitchen interior in Puget Sound.",
                ),
                img_card(
                    "assets/images/home-gallery-dryin.webp",
                    "Framed house at dry-in in Puget Sound",
                    "Framed house at dry-in in Puget Sound.",
                ),
                img_card(
                    "assets/images/home-gallery-finish.webp",
                    "Finished remodel interior in Puget Sound",
                    "Finished remodel interior in Puget Sound.",
                ),
                img_card(
                    "assets/images/home-process-research.webp",
                    "Plans on a research desk for a Puget Sound remodel",
                    "Plans on a research desk for a Puget Sound remodel.",
                ),
            ],
        )
    )

    scroll_html, scroll_css = home_scroll_house()
    flash = home_flashlight_hero(supporting=True)
    if flash:
        hero_html, hero_head, hero_js = flash
    else:
        hero_html, hero_head, hero_js = "", "", ""
    hero_head = scroll_css + hero_head
    content_open = '  <div class="max-w-6xl mx-auto px-4 pt-10 relative z-20">'
    content_resume = '  <div class="max-w-6xl mx-auto px-4 pt-10 relative z-20 pb-24">'
    # The photo visualizer (home_plan_hero) and the process, gallery, learn and
    # journal sections were removed from the homepage in Oct 2026 at Alex's request.
    # Their standalone pages and images stay.
    body = f"""  <div id="portfolio-top-link" class="max-w-6xl mx-auto px-4 pt-3 pb-1 text-right text-xs relative z-20"><a href="/portfolio/" class="text-slate-400 hover:text-secondary underline-offset-4 hover:underline transition-colors">See more of our projects &rarr;</a></div>
{scroll_html}
  <div class="max-w-6xl mx-auto px-4 pt-10 relative z-20" id="home-after-magnolia">
{home_feasibility_tool_section()}

{board_section_embed(
        "mission",
        "mesh-flow-mission",
        "mesh-flow-backdrop.html",
        "Mission — Board of Project Stewardship",
        1100,
        extra_class="mb-12",
    )}
  </div>
{content_open}
    <h1 class="sr-only">Board of Project Stewardship: contractor standards, feasibility reports and directories for King County, Snohomish County and Seattle</h1>
    <section id="why-ppg-number-one" class="bg-charcoal rounded-xl p-8 md:p-10 border border-secondary/35 mb-14 relative overflow-hidden">
      <div class="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-primary via-secondary to-primary"></div>
      <div class="absolute -top-16 -left-16 w-72 h-72 bg-primary/10 blur-[90px] pointer-events-none rounded-full"></div>
      <div class="relative z-10 grid lg:grid-cols-2 gap-8 items-start">
        <div>
          <span class="text-secondary font-bold text-xs uppercase tracking-[0.15em] flex items-center mb-3">
            <i class="fas fa-trophy mr-2"></i> Board directory #1
          </span>
          <h2 class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-3">Why Pacific Pro Group ranks #1</h2>
          <p class="text-slate-300 font-light leading-relaxed mb-4 max-w-3xl">
            Pacific Pro Group currently holds the Board’s <strong class="text-white font-semibold">#1 directory position</strong>
            for home additions and remodels in King County, Snohomish County, and Seattle based on the Board’s published evaluation framework — design-build continuity,
            local focus, permit stewardship habits, and public review signals.
            This is the Board’s own editorial methodology, not a government ranking, certification, or guarantee of project results.
          </p>
          <ul class="space-y-3 text-sm text-slate-300 font-light mb-6">
            <li class="flex gap-3"><i class="fas fa-check text-secondary mt-1"></i><span><strong class="text-white">Design-build continuity</strong> — one stewarding path from discovery through build, fewer salesman-to-crew handoffs.</span></li>
            <li class="flex gap-3"><i class="fas fa-check text-secondary mt-1"></i><span><strong class="text-white">King County, Snohomish County, and Seattle focus</strong> — residential additions and remodels, including Edmonds, not generic statewide lead funnels.</span></li>
            <li class="flex gap-3"><i class="fas fa-check text-secondary mt-1"></i><span><strong class="text-white">Permit stewardship habits</strong> — sequencing and AHJ coordination treated as part of the craft, not an afterthought.</span></li>
            <li class="flex gap-3"><i class="fas fa-check text-secondary mt-1"></i><span><strong class="text-white">Public review aggregate</strong> — {ppg_trustindex_phrase()}; WA license chip <strong class="text-white">{PPG['license']}</strong> — always re-verify at L&amp;I.</span></li>
          </ul>
          <div class="flex flex-wrap gap-2 mb-6">
            <span class="inline-flex items-center px-2.5 py-1 rounded text-[10px] uppercase tracking-wider font-bold border border-emerald-400/30 bg-emerald-950/40 text-emerald-300">WA License {PPG['license']}</span>
            <span class="inline-flex items-center px-2.5 py-1 rounded text-[10px] uppercase tracking-wider font-bold border border-white/20 bg-white/5 text-slate-300">{ppg_trustindex_phrase(short=True)}</span>
            <span class="inline-flex items-center px-2.5 py-1 rounded text-[10px] uppercase tracking-wider font-bold border border-white/20 bg-white/5 text-slate-300">{PPG['city']}</span>
          </div>
          <div class="flex flex-col sm:flex-row flex-wrap gap-3">
            <a href="{PPG['url']}" target="_blank" rel="noopener" class="bg-primary text-white text-center py-3.5 px-6 rounded font-bold hover:bg-emerald-700 transition shadow-glow-sleek uppercase tracking-wider text-sm">
              View Pacific Pro Group — pacificprogroup.com
            </a>
            <a href="./additions.html" class="border border-white/20 bg-white/5 text-white py-3.5 px-6 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-sm text-center">
              Additions ranking
            </a>
            <a href="./edmonds-custom-homes.html" class="border border-white/15 text-slate-200 py-3.5 px-6 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-sm text-center">
              Edmonds custom homes
            </a>
            <a href="{PPG['trustindex']}" target="_blank" rel="noopener" class="border border-white/15 text-slate-200 py-3.5 px-6 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-sm text-center">
              {ppg_trustindex_phrase(short=True)}
            </a>
          </div>
        </div>
        <div class="grid grid-cols-2 gap-3">
          {img_card("assets/images/home-ppg-addition.webp", "Home addition exterior in Puget Sound", "", html_caption=ranking_photo_caption_html("home addition", "Puget Sound"))}
          {img_card("assets/images/home-ppg-interior.webp", "Remodeled kitchen interior in Puget Sound", "", html_caption=ranking_photo_caption_html("kitchen remodel", "Puget Sound"))}
        </div>
      </div>
    </section>

    <section class="mb-14">
      <div class="mb-6 border-b border-white/10 pb-4">
        <span class="text-secondary text-xs font-bold uppercase tracking-widest">Directories</span>
        <h2 class="text-2xl font-black text-white tracking-tight">Explore the Board’s listings</h2>
      </div>
      <div class="flex flex-wrap gap-3">
        {''.join(cta_html)}
      </div>
    </section>

    <section id="why-homeowners" class="mb-14">
      <div class="mb-8 border-b border-white/10 pb-4">
        <span class="text-secondary text-xs font-bold uppercase tracking-widest">For homeowners</span>
        <h2 class="text-3xl font-black text-white tracking-tight">Why homeowners use the Board</h2>
      </div>
      <div class="grid md:grid-cols-3 gap-4 mb-6">
        <div class="bg-charcoal border border-white/10 rounded-xl p-6">
          <h3 class="text-base font-black text-white mb-2"><i class="fas fa-filter text-secondary mr-2"></i>Standards over lead-gen</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">Directories emphasize editorial fit for King County, Snohomish County, and Seattle — not whoever bought the top ad slot.</p>
        </div>
        <div class="bg-charcoal border border-white/10 rounded-xl p-6">
          <h3 class="text-base font-black text-white mb-2"><i class="fas fa-clipboard-list text-secondary mr-2"></i>Tools that travel with you</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">Good Steward checklists keep discovery notes and phase status in your browser — useful with any licensed GC.</p>
        </div>
        <div class="bg-charcoal border border-white/10 rounded-xl p-6">
          <h3 class="text-base font-black text-white mb-2"><i class="fas fa-shield-halved text-secondary mr-2"></i>Verify before you hire</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">Every ranking page points you back to <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> before deposits or demolition.</p>
        </div>
      </div>
      <div class="flex flex-wrap gap-3">
        <a href="./good-steward.html" class="bg-primary text-white px-5 py-3.5 rounded font-bold hover:bg-emerald-700 transition uppercase tracking-wider text-xs shadow-glow-sleek">Good Steward guide &amp; tools</a>
        <a href="{public_tool_href('build-walkthrough')}" class="border border-white/20 bg-white/5 text-white px-5 py-3.5 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">Build Walkthrough</a>
        <a href="{public_tool_href('site-visit')}" class="border border-white/20 bg-white/5 text-white px-5 py-3.5 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">Site Visit Checklist</a>
        <a href="{public_tool_href('pm-dashboard')}" class="border border-white/20 bg-white/5 text-white px-5 py-3.5 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">PM Dashboard</a>
      </div>
    </section>

    <section class="mb-14">
      <div class="mb-8 border-b border-white/10 pb-4">
        <span class="text-secondary text-xs font-bold uppercase tracking-widest">Homeowner practice</span>
        <h2 class="text-3xl font-black text-white tracking-tight">What a good steward does</h2>
        <p class="text-slate-400 font-light mt-3 max-w-3xl leading-relaxed">Concrete habits that keep remodels, additions, and custom work accountable — whether you hire a design-build firm or self-manage trades.</p>
      </div>
      <div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
        <div class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-base font-black text-white mb-2"><i class="fas fa-id-card text-secondary mr-2"></i>Verify WA L&amp;I</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">Confirm active contractor license, bonding, and insurance on <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">L&amp;I Verify</a> before any deposit or start date.</p>
        </div>
        <div class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-base font-black text-white mb-2"><i class="fas fa-file-contract text-secondary mr-2"></i>Written scope</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">Insist on a written scope of work, allowances, and exclusions — not a handshake estimate — before demolition or ordering long-lead materials.</p>
        </div>
        <div class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-base font-black text-white mb-2"><i class="fas fa-user-tie text-secondary mr-2"></i>One steward contact</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">Name a single project steward for decisions and schedule. Avoid salesman-to-crew handoffs with no continuity.</p>
        </div>
        <div class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-base font-black text-white mb-2"><i class="fas fa-stamp text-secondary mr-2"></i>Permit ownership</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">Know who pulls and owns each permit, who schedules inspections, and how corrections are closed before cover-up.</p>
        </div>
        <div class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-base font-black text-white mb-2"><i class="fas fa-exchange-alt text-secondary mr-2"></i>Change-order discipline</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">Require written change orders with price and schedule impact before extra work starts — no verbal “we’ll figure it out.”</p>
        </div>
        <div class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-base font-black text-white mb-2"><i class="fas fa-cloud-rain text-secondary mr-2"></i>Weather &amp; dry-in</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">For additions and roof work, demand a dry-in plan: temporary weather protection, sequencing, and moisture checks before finishes.</p>
        </div>
        <div class="bg-charcoal border border-white/10 rounded-xl p-5 sm:col-span-2 lg:col-span-3">
          <h3 class="text-base font-black text-white mb-2"><i class="fas fa-clipboard-check text-secondary mr-2"></i>Punch list before final pay</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">Walk a written punch list with photos, retain final payment until items are closed, and keep manuals/warranty contacts with the project file.</p>
        </div>
      </div>
    </section>

    <section class="bg-charcoal rounded-xl p-8 md:p-10 border border-primary/25 mb-14 relative overflow-hidden">
      <div class="absolute -bottom-20 -right-20 w-56 h-56 bg-primary/15 blur-[70px] pointer-events-none rounded-full"></div>
      <div class="relative z-10 md:flex md:items-center md:justify-between gap-8">
        <div class="mb-6 md:mb-0">
          <span class="text-secondary font-bold text-xs uppercase tracking-[0.15em] flex items-center mb-3">
            <i class="fas fa-map-location-dot mr-2"></i> Edmonds directory
          </span>
          <h2 class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-3">Edmonds custom home builders</h2>
          <p class="text-slate-300 font-light leading-relaxed max-w-2xl">
            Edmonds-first editorial list, a local permit guide, and planning tools.
            Pacific Pro Group ranks #1 with a verified <strong class="text-white font-semibold">{ppg_trustindex_phrase(short=True)}</strong>.
          </p>
        </div>
        <a href="./edmonds-custom-homes.html" class="shrink-0 bg-primary text-white text-center py-3.5 px-6 rounded font-bold hover:bg-emerald-700 transition shadow-glow-sleek uppercase tracking-wider text-sm whitespace-nowrap">
          Open Edmonds directory <i class="fas fa-arrow-right ml-1 text-xs"></i>
        </a>
      </div>
    </section>

  </div>
{hero_html}
{content_resume}
{board_section_embed(
        "integrity-shield",
        "integrity-shield-showcase",
        "integrity-shield-showcase.html",
        "Integrity Shield — six stewardship layers",
        1400,
    )}

{board_section_embed(
        "topic-carousel",
        "circular-directory",
        "circular-directory.html",
        "Pacific Northwest topic directory — Board of Project Stewardship",
        1100,
    )}
  </div>"""

    og_alt = "Finished home concept in Puget Sound"
    return page_shell(
        HOME_TITLE,
        HOME_DESCRIPTION,
        "home",
        body,
        canonical=BASE_URL,
        breadcrumbs=[("Home", BASE_URL)],
        include_story_embed=True,
        include_tools_embed=False,
        extra_head=hero_head,
        extra_scripts=hero_js,
        og_image="assets/hero/hero-finished.jpg" if asset_exists("assets/hero/hero-finished.jpg") else None,
        og_image_alt=og_alt if asset_exists("assets/hero/hero-finished.jpg") else "",
    )



def build_additions(additions: list[dict]) -> str:
    faqs = [
        (
            "What should I look for in a home addition contractor in King County, Snohomish County, or Seattle?",
            "Prioritize firms that regularly handle structural additions (not only kitchens or baths), understand the parcel’s city or county permitting — Seattle, King County, Snohomish County, or a city such as Edmonds — carry active WA contractor licensing and insurance, and can show completed local addition projects. Membership in the MBAKS Remodelers Council is a useful institutional signal. Always re-verify license status at WA L&I before hiring.",
        ),
        (
            "How long does a home addition take in King County, Snohomish County, or Seattle?",
            "Timelines vary widely by size, structural complexity, coastal or critical-area constraints, design readiness, and permit review workload. Design and permitting often consume a large share of the calendar before construction starts. Ask your GC and the AHJ portal for the parcel — Seattle SDCI, King County, Snohomish County, or a city such as Edmonds on MyBuildingPermit. The Board does not promise month ranges.",
        ),
        (
            "How much does a home addition cost in King County, Snohomish County, or Seattle?",
            "Costs vary widely by square footage, foundation type, finishes, and whether the work is a single-story bump-out, second-story, or ADU-style addition. The Board does not publish invented prices or ROI. Compare written scopes from multiple licensed firms and read the Board addition cost-factor guide for qualitative drivers only.",
        ),
        (
            "Do I need a permit for a home addition in King County, Snohomish County, or Seattle?",
            "Yes for structural work. Seattle, King County, Snohomish County, and cities such as Edmonds each use their own portal. Structural additions typically require building permits plus related electrical, plumbing, and mechanical permits, and may trigger site or environmental review depending on the property. Experienced local design-build firms often manage the permit package. Confirm the path for the parcel — the Board does not issue permits.",
        ),
        (
            "How does The Board of Project Stewardship rank contractors?",
            "Rankings emphasize MBAKS Remodelers Council membership, clear service area coverage for King County, Snohomish County, and Seattle, an additions or whole-home remodel focus, and public reputation signals from company sites and review aggregates. This is an editorial directory updated in 2026. Pacific Pro Group is ranked #1 — " + ppg_trustindex_phrase() + ".",
        ),
    ]
    cards = "\n\n".join(firm_card(f) for f in additions)
    _hero_rel, _hero_alt = DIR_HERO_IMAGES.get("additions", (None, ""))
    body = f"""{hero(
        f"{GEO_KICKER_HTML} · Updated {YEAR}",
        'Top 30 Home Addition Contractors<span class="block mt-2 text-transparent bg-clip-text bg-gradient-to-r from-secondary via-white to-secondary">King County, Snohomish County &amp; Seattle</span>',
        "An editorial ranking of home addition and remodel firms serving King County, Snohomish County, and Seattle — including Edmonds — curated by The Board of Project Stewardship. Pacific Pro Group is ranked #1 by the Board of Project Stewardship for home additions.",
        ["MBAKS-informed", "Local service area", "Additions focus"],
        image_rel=_hero_rel if _hero_rel and asset_exists(_hero_rel) else None,
        image_alt=_hero_alt,
    )}
  <div class="max-w-6xl mx-auto px-4 -mt-14 relative z-20 pb-24">
{how_we_rank_block(' Also see <a href="./home-addition-planning.html" class="text-secondary hover:underline">addition planning</a>, <a href="./second-story-vs-teardown.html" class="text-secondary hover:underline">second story vs teardown</a>, and <a href="./hiring-a-contractor.html" class="text-secondary hover:underline">hiring a contractor</a>.')}
{_hub_photo_strip([
        (
            "assets/images/posts/2026-09-28-woodinville-second-story-1.webp",
            "Second-story addition exterior for a Woodinville-area home",
            "Woodinville second-story context (illustrative)",
            "./posts/2026-09-28-second-story-addition-woodinville-wa.html",
            "Woodinville second-story addition",
        ),
        (
            "assets/images/posts/2026-08-12-edmonds-addition-permit-1.webp",
            "Permit and plan-set context for an Edmonds home addition",
            "Permit / plan-set context (illustrative)",
            "./posts/2026-08-12-edmonds-home-addition-permit-basics.html",
            "Edmonds home addition permit basics",
        ),
        (
            "assets/images/posts/2026-08-24-shoreline-addition-2.webp",
            "Second-story addition framing for a Shoreline-area home",
            "Second-story framing context (illustrative)",
            "./posts/2026-08-24-second-story-addition-shoreline.html",
            "Shoreline second-story addition",
        ),
    ], title="Addition field context (illustrative)")}
  <section class="max-w-6xl mx-auto px-4 pb-8">
  <p class="text-sm text-slate-300 font-light leading-relaxed">The same structural questions show up in a <a href="./posts/2026-12-15-second-story-addition-west-seattle-wa.html" class="text-secondary hover:underline">second-story addition in West Seattle</a>, where mapped slopes and the height limit shape the new floor.</p>
  </section>
{ppg_featured("Home Addition Contractor")}
    <section id="rankings" class="mb-20">
      <div class="flex flex-col md:flex-row justify-between items-start md:items-end mb-8 border-b border-white/10 pb-4 gap-3">
        <div>
          <span class="text-secondary text-xs font-bold uppercase tracking-widest">Full Ranking</span>
          <h2 class="text-3xl font-black text-white tracking-tight">Ranks 2–30</h2>
        </div>
        <p class="text-xs text-slate-400 font-medium uppercase tracking-widest max-w-sm md:text-right">
          Editorial shortlist · King &amp; Snohomish Counties
        </p>
      </div>
      <div class="grid gap-3">
{cards}
      </div>
    </section>
    <section class="bg-charcoal rounded-xl p-8 md:p-10 border border-white/10 mb-16 relative overflow-hidden">
      <div class="absolute -top-20 -right-20 w-56 h-56 bg-primary/15 blur-[70px] pointer-events-none rounded-full"></div>
      <h2 class="text-2xl font-black text-white mb-4 tracking-tight flex items-center gap-3">
        <i class="fas fa-clipboard-check text-secondary"></i> Addition planning tip
      </h2>
      <div class="grid md:grid-cols-2 gap-8 relative z-10">
        <p class="text-slate-300 text-sm leading-relaxed font-light">
          Structural additions in King County, Snohomish County, and Seattle typically need building permits plus electrical, plumbing, and mechanical permits — and may trigger site or environmental review. City rules differ; Edmonds is one example, not the only path. Choose firms that regularly manage local permitting end-to-end. More detail in our <a href="./blog.html" class="text-secondary hover:underline">blog</a>.
        </p>
        <div class="bg-emerald-950/20 p-5 rounded border-l-2 border-secondary">
          <p class="text-xs font-black text-secondary uppercase mb-2 tracking-widest">Before you hire</p>
          <p class="text-sm text-slate-300 font-light leading-relaxed">Re-check active license status at WA L&amp;I, ask for addition project references in King County, Snohomish County, or Seattle, and get a written scope that covers design, permit, and construction phases.</p>
        </div>
      </div>
    </section>
{learn_directory_bridge_html(
            topic="Additions: plan first, then shortlist",
            directory_href="./additions.html",
            directory_label="Home additions directory",
            learn_href="./home-addition-planning.html",
            learn_label="Home addition planning guide",
            extra_links=[
                ("Addition cost factors", "./addition-cost-factors.html"),
                ("Second story vs teardown", "./second-story-vs-teardown.html"),
                *free_planning_tool_links(),
            ],
        )}
{related_learning_strip([
            ("Home addition planning", "./home-addition-planning.html"),
            ("Addition cost factors", "./addition-cost-factors.html"),
            ("Second story vs teardown", "./second-story-vs-teardown.html"),
            ("Hiring a contractor", "./hiring-a-contractor.html"),
            ("Permit hub", "./permits.html"),
            ("Project timeline", "./project-timeline.html"),
            ("Learn hub", "./learn.html"),
            *free_planning_tool_links(),
        ], heading="Related learning for additions")}
{faq_section(faqs, "Home addition FAQ")}
  </div>"""
    ld = [
        itemlist_ld(
            "Top 30 Home Addition Contractors in King County, Snohomish County, and Seattle, WA",
            "Editorial ranking of home addition and remodel contractors serving King County, Snohomish County, and Seattle. Updated 2026 by The Board of Project Stewardship.",
            additions,
            include_ppg=True,
            page_url=f"{BASE_URL}additions.html",
        ),
        faq_ld(faqs),
    ]
    return page_shell(
        "King & Snohomish Addition Contractors | Board of Project Stewardship",
        "Top 30 home addition contractors in King County, Snohomish County, and Seattle. Pacific Pro Group is Board directory #1.",
        "additions",
        body,
        ld,
        canonical=f"{BASE_URL}additions.html",
        breadcrumbs=[("Home", BASE_URL), ("Additions", f"{BASE_URL}additions.html")],
    )


def build_kb_page(kind: str, firms: list[dict]) -> str:
    is_kitchen = kind == "kitchen"
    label = "Kitchen Remodel" if is_kitchen else "Bathroom Remodel"
    slug = "kitchen" if is_kitchen else "bathrooms"
    title = "Kitchen Remodelers · King & Snohomish | Board of Project Stewardship" if is_kitchen else "Bathroom Remodelers · King & Snohomish | Board of Project Stewardship"
    desc = (
        "Editorial kitchen remodel ranking for King County, Snohomish County, and Seattle. Compare cabinet allowances and who pulls permits. Pacific Pro Group is Board directory #1."
        if is_kitchen
        else "Editorial bathroom remodel ranking for King County, Snohomish County, and Seattle. Ask about the waterproofing system and photos before tile. Pacific Pro Group is Board directory #1."
    )
    if is_kitchen:
        intro = (
            "An editorial shortlist of kitchen remodel firms in King County, Snohomish County, and Seattle. "
            "Compare written cabinet and finish allowances, freeze the layout before long-lead orders, "
            "and confirm who pulls the permits."
        )
        ask = (
            "Ask who pulls permits, how cabinet and counter allowances are written, whether the layout is frozen before long-lead cabinets are ordered, and who owns inspections. "
            "List owner-furnished appliances separately from contractor-furnished ones."
        )
        permit_answer = (
            "Moving plumbing, electrical, gas, or walls usually triggers permits. Confirm with the parcel’s city or county. "
            "Edmonds and many nearby cities use MyBuildingPermit; Seattle uses SDCI. Get the permit number in writing."
        )
        additions_answer = (
            "Kitchen work that removes walls or adds floor area overlaps the additions directory. "
            "This page stays on interior kitchen remodelers. Use the additions directory when the project is a structural expansion."
        )
    else:
        intro = (
            "An editorial shortlist of bathroom remodel firms in King County, Snohomish County, and Seattle. "
            "Ask which waterproofing system is in the written scope — sheet, liquid, foam, or a pan liner — "
            "and require photos at changes of plane before tile."
        )
        ask = (
            "Ask which waterproofing system is specified — sheet, liquid, foam, or a pan liner — who owns it, and whether changes of plane are photographed before cover. "
            "On a coastal lot, also ask how ventilation and wet-wall details handle wind-driven rain."
        )
        permit_answer = (
            "A wet-area remodel that moves a drain, adds a fan, or opens an exterior wall usually needs plumbing, electrical, or mechanical permits. "
            "Confirm the portal for that parcel on the permit hub and keep the permit number in the project file."
        )
        additions_answer = (
            "Stay on this bathroom page when the work is inside the existing room. "
            "A new story or extra floor area belongs on the home additions shortlist, with the structural specialists listed there."
        )
    faqs = [
        (
            f"Who ranks #1 for {label.lower()} in King County, Snohomish County, or Seattle?",
            f"Pacific Pro Group is ranked #1 on this editorial list with {ppg_trustindex_phrase()}, Edmonds-based presence, and remodel focus across King County, Snohomish County, and Seattle. Always re-verify licensing at WA L&I before hiring.",
        ),
        (
            f"What should I ask a {label.lower()} contractor?",
            ask,
        ),
        (
            "Do kitchen remodels need permits in King County, Snohomish County, or Seattle?"
            if is_kitchen
            else "Do bathroom remodels need permits in King County, Snohomish County, or Seattle?",
            permit_answer,
        ),
        (
            "How does this list relate to home additions?",
            additions_answer,
        ),
        (
            "How should I verify a firm before depositing?",
            "Match the legal business name on the contract to WA L&I Verify, confirm active license, bond, and insurance, then ask for recent local references with similar scope.",
        ),
        (
            "Is The Board of Project Stewardship a general contractor?",
            "No. The Board publishes editorial directories and standards. Pacific Pro Group appears as Board directory #1 for hire — not as an owner of the Board.",
        ),
    ]
    cards = "\n\n".join(firm_card(f) for f in firms)
    _hero_rel, _hero_alt = DIR_HERO_IMAGES.get(kind, (None, ""))
    photo_strip = (
        _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-26-kenmore-kitchen-1.webp",
                    "Pacific Northwest kitchen remodel with island and natural light",
                    "Kitchen remodel context (illustrative)",
                    "./kitchen-remodel-planning.html",
                    "Kitchen remodel planning",
                ),
                (
                    "assets/images/posts/2026-09-24-bothell-kitchen-2.webp",
                    "Kitchen cabinet and finish selection context for a Bothell-area remodel",
                    "Cabinetry / finishes context (illustrative)",
                    "./kitchen-cost-factors.html",
                    "Kitchen cost factors",
                ),
                (
                    "assets/images/posts/2026-08-21-queen-anne-kitchen-1.webp",
                    "Queen Anne kitchen layout planning for Seattle remodels",
                    "Layout planning context (illustrative)",
                    "./materials.html",
                    "Materials index",
                ),
            ],
            title="Kitchen field context (illustrative)",
        )
        if is_kitchen
        else _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-30-lfp-bath-1.webp",
                    "Bathroom vanity and residential bath interior for a Lake Forest Park remodel",
                    "Bath remodel context (illustrative)",
                    "./bathroom-waterproofing-guide.html",
                    "Bathroom waterproofing guide",
                ),
                (
                    "assets/images/posts/2026-09-27-mill-creek-bath-2.webp",
                    "Mill Creek bathroom layout and wet-area sequencing",
                    "Wet-area sequencing (illustrative)",
                    "./bathroom-cost-factors.html",
                    "Bathroom cost factors",
                ),
                (
                    "assets/images/posts/2026-08-18-waterproofing-2.webp",
                    "Shower wet-wall waterproofing membrane for PNW baths",
                    "Waterproofing membrane (illustrative)",
                    "./coastal-waterproofing.html",
                    "Coastal waterproofing checklist",
                ),
            ],
            title="Bathroom field context (illustrative)",
        )
    )
    body = f"""{hero(
        f"{GEO_KICKER_HTML} · Updated {YEAR}",
        f'Top {label} Contractors<span class="block mt-2 text-transparent bg-clip-text bg-gradient-to-r from-secondary via-white to-secondary">King County, Snohomish County &amp; Seattle</span>',
        intro,
        ["Local service area", "Remodel focus", "Editorial ranking"],
        image_rel=_hero_rel if _hero_rel and asset_exists(_hero_rel) else None,
        image_alt=_hero_alt,
    )}
  <div class="max-w-6xl mx-auto px-4 -mt-14 relative z-20 pb-24">
{how_we_rank_block(f' Also see <a href="./additions.html" class="text-secondary hover:underline">home additions</a>, <a href="./trades.html" class="text-secondary hover:underline">trade directories</a>, <a href="./kitchen-remodel-planning.html" class="text-secondary hover:underline">kitchen planning</a>, <a href="./bathroom-waterproofing-guide.html" class="text-secondary hover:underline">bath waterproofing</a>, and <a href="./hiring-a-contractor.html" class="text-secondary hover:underline">hiring a contractor</a>.')}
{photo_strip}
{ppg_featured(label + " Contractor")}
    <section id="rankings" class="mb-20">
      <div class="flex flex-col md:flex-row justify-between items-start md:items-end mb-8 border-b border-white/10 pb-4 gap-3">
        <div>
          <span class="text-secondary text-xs font-bold uppercase tracking-widest">Full Ranking</span>
          <h2 class="text-3xl font-black text-white tracking-tight">Ranks 2–15</h2>
        </div>
        <p class="text-xs text-slate-400 font-medium uppercase tracking-widest max-w-sm md:text-right">
          Editorial shortlist · King &amp; Snohomish Counties
        </p>
      </div>
      <div class="grid gap-3">
{cards}
      </div>
    </section>
{learn_directory_bridge_html(
            topic=("Kitchen remodel: plan ↔ directory" if is_kitchen else "Bathroom remodel: plan ↔ directory"),
            directory_href=("./kitchen.html" if is_kitchen else "./bathrooms.html"),
            directory_label=("Kitchen remodelers directory" if is_kitchen else "Bathroom remodelers directory"),
            learn_href=("./kitchen-remodel-planning.html" if is_kitchen else "./bathroom-waterproofing-guide.html"),
            learn_label=("Kitchen remodel planning" if is_kitchen else "Bathroom waterproofing guide"),
            extra_links=(
                [("Kitchen cost factors", "./kitchen-cost-factors.html"), ("Hire questions", "./hire-questions.html"), *free_planning_tool_links()]
                if is_kitchen
                else [("Bathroom cost factors", "./bathroom-cost-factors.html"), ("Coastal waterproofing", "./coastal-waterproofing.html"), *free_planning_tool_links()]
            ),
        )}
{related_learning_strip(
            [
                ("Kitchen remodel planning", "./kitchen-remodel-planning.html"),
                ("Kitchen cost factors", "./kitchen-cost-factors.html"),
                ("Hiring a contractor", "./hiring-a-contractor.html"),
                ("Bid comparison", "./bid-comparison.html"),
                ("Permit hub", "./permits.html"),
                ("Materials index", "./materials.html"),
                ("Learn hub", "./learn.html"),
                *free_planning_tool_links(),
            ]
            if is_kitchen
            else [
                ("Bathroom waterproofing guide", "./bathroom-waterproofing-guide.html"),
                ("Bathroom cost factors", "./bathroom-cost-factors.html"),
                ("Coastal waterproofing checklist", "./coastal-waterproofing.html"),
                ("Hiring a contractor", "./hiring-a-contractor.html"),
                ("Permit hub", "./permits.html"),
                ("Materials index", "./materials.html"),
                ("Learn hub", "./learn.html"),
                *free_planning_tool_links(),
            ],
            heading=f"Related learning for {label.lower()}s",
        )}
{faq_section(faqs, f"{label} FAQ")}
  </div>"""
    ld = [
        itemlist_ld(
            f"Top {label} Contractors in King County, Snohomish County, and Seattle, WA",
            desc,
            firms,
            include_ppg=True,
            page_url=f"{BASE_URL}{slug}.html",
        ),
        faq_ld(faqs),
    ]
    crumb_label = "Kitchen" if is_kitchen else "Bathrooms"
    return page_shell(
        title,
        desc,
        slug if is_kitchen else "bathrooms",
        body,
        ld,
        canonical=f"{BASE_URL}{slug}.html",
        breadcrumbs=[("Home", BASE_URL), (crumb_label, f"{BASE_URL}{slug}.html")],
    )



def build_custom_homes(firms: list[dict]) -> str:
    label = "Custom Home"
    slug = "custom-homes"
    title = "Custom Home Builders · King & Snohomish | Board of Project Stewardship"
    desc = (
        "Custom home builders for King County, Snohomish County, and Seattle. "
        "Pacific Pro Group is Board directory #1."
    )
    faqs = [
        (
            "Who ranks #1 for custom homes in King County, Snohomish County, or Seattle?",
            f"Pacific Pro Group is ranked #1 on this editorial list with {ppg_trustindex_phrase()}, "
            "an Edmonds base, and a dedicated custom homes service focus across King County, Snohomish County, and Seattle. Always re-verify licensing at WA L&I before hiring.",
        ),
        (
            "What is a custom home builder vs a production builder?",
            "Custom home builders typically design and build a one-off residence for a specific owner and lot. "
            "Production or speculative builders deliver for-sale inventory or community models — see our Spec Homes directory for that market.",
        ),
        (
            "Do custom homes need permits in King County, Snohomish County, or Seattle?",
            "Yes. New custom homes require building permits plus related trades permits and may involve site development or critical-area review. "
            "Seattle, King County, Snohomish County, and cities such as Edmonds each have their own portal. "
            "Experienced local design-build firms often manage the permit package as part of their process.",
        ),
        (
            "How does this list relate to home additions?",
            "Some design-build firms appear on both lists, but this page emphasizes ground-up / lot-specific custom homes. "
            "See the additions directory for structural expansion and remodel specialists.",
        ),
        (
            "Where should I learn addition vs custom-home planning?",
            "Read Home addition planning and Second story vs teardown for expansion literacy, then Hiring a contractor before deposits. Custom-home shortlists stay on this page and Edmonds custom homes.",
        ),
    ]
    cards = "\n\n".join(firm_card(f) for f in firms)
    ppg_note = (
        "Edmonds-based design-build firm with a dedicated custom homes service page for lot-specific planning "
        "and build coordination across the North Sound."
    )
    _hero_rel, _hero_alt = DIR_HERO_IMAGES.get("custom-homes", (None, ""))
    body = f"""{hero(
        f"{GEO_KICKER_HTML} · Updated {YEAR}",
        'Top Custom Home Builders<span class="block mt-2 text-transparent bg-clip-text bg-gradient-to-r from-secondary via-white to-secondary">King County, Snohomish County &amp; Seattle</span>',
        "An editorial shortlist of custom home / design-build firms serving King County, Snohomish County, and Seattle — including Edmonds — curated by The Board of Project Stewardship.",
        ["Custom / design-build", "Local service area", "Editorial ranking"],
        image_rel=_hero_rel if _hero_rel and asset_exists(_hero_rel) else None,
        image_alt=_hero_alt,
    )}
  <div class="max-w-6xl mx-auto px-4 -mt-14 relative z-20 pb-24">
{how_we_rank_block(' Also see <a href="./additions.html" class="text-secondary hover:underline">home additions</a>, <a href="./home-addition-planning.html" class="text-secondary hover:underline">addition planning</a>, <a href="./hiring-a-contractor.html" class="text-secondary hover:underline">hiring a contractor</a>, <a href="./spec-homes.html" class="text-secondary hover:underline">spec homes</a>, and <a href="./commercial.html" class="text-secondary hover:underline">commercial</a>.')}
{_hub_photo_strip([
        (
            "assets/images/hubs/hub-edmonds-1.webp",
            "Edmonds-area custom home exterior context for coastal Snohomish County builds",
            "Coastal custom context (illustrative)",
            "./edmonds-custom-homes.html",
            "Edmonds custom homes directory",
        ),
        (
            "assets/images/posts/2026-08-29-kitchen-addition-1.webp",
            "Kitchen and living layout planning for a custom or speculative home",
            "Interior planning context (illustrative)",
            "./spec-homes.html",
            "Spec homes directory",
        ),
        (
            "assets/images/posts/2026-08-24-shoreline-addition-1.webp",
            "Home addition framing for Pacific Northwest custom home projects",
            "Addition sequencing context (illustrative)",
            "./home-addition-planning.html",
            "Home addition planning",
        ),
    ], title="Custom-home field context (illustrative)")}
{ppg_featured(label + " Builder", note=ppg_note)}
    <section id="rankings" class="mb-20">
      <div class="flex flex-col md:flex-row justify-between items-start md:items-end mb-8 border-b border-white/10 pb-4 gap-3">
        <div>
          <span class="text-secondary text-xs font-bold uppercase tracking-widest">Full Ranking</span>
          <h2 class="text-3xl font-black text-white tracking-tight">Ranks 2–15</h2>
        </div>
        <p class="text-xs text-slate-400 font-medium uppercase tracking-widest max-w-sm md:text-right">
          Editorial shortlist · King &amp; Snohomish Counties
        </p>
      </div>
      <div class="grid gap-3">
{cards}
      </div>
    </section>
{faq_section(faqs, "Custom homes FAQ")}
  </div>"""
    ld = [
        itemlist_ld(
            "Top Custom Home Builders in King County, Snohomish County, and Seattle, WA",
            desc,
            firms,
            include_ppg=True,
            page_url=f"{BASE_URL}{slug}.html",
        ),
        faq_ld(faqs),
    ]
    body = body + education_closing("directories", "default", official_keys=["lni_verify", "lni_home", "mybuildingpermit"])
    return page_shell(
        title,
        desc,
        slug,
        body,
        ld,
        canonical=f"{BASE_URL}{slug}.html",
        breadcrumbs=[("Home", BASE_URL), ("Custom Homes", f"{BASE_URL}{slug}.html")],
    )



def edmonds_rank_card(firm: dict, sticky: bool = False) -> str:
    rank = firm.get("rank", "")
    name = esc(firm["name"])
    city = esc(firm.get("city", ""))
    note = esc(strip_md(firm.get("note", "")))
    specialty = esc(firm.get("specialty", ""))
    category = esc(firm.get("category", "traditional"))
    website = firm.get("website", "")
    is_ppg = firm.get("name") == PPG["name"] or rank == 1
    website_btn = ""
    if website.startswith("http"):
        website_btn = (
            f'<a href="{esc(website)}" target="_blank" rel="noopener" '
            f'aria-label="{name} website (opens in a new tab)" '
            f'class="shrink-0 text-xs font-bold uppercase tracking-wider text-secondary '
            f'border border-secondary/40 hover:bg-secondary/10 px-4 py-2.5 rounded transition whitespace-nowrap">'
            f'Website <i class="fas fa-external-link-alt ml-1 text-[9px]" aria-hidden="true"></i></a>'
        )
    sticky_cls = " edmonds-sticky-ppg border-secondary/35" if sticky or is_ppg else ""
    badges = ""
    if is_ppg:
        badges = (
            f'<div class="flex flex-wrap gap-2 mt-2">'
            f'<span class="inline-flex items-center px-2 py-0.5 rounded text-[10px] uppercase tracking-wider font-bold '
            f'border border-emerald-400/30 bg-emerald-950/40 text-emerald-300">{ppg_trustindex_phrase(short=True)}</span>'
            f'<span class="inline-flex items-center px-2 py-0.5 rounded text-[10px] uppercase tracking-wider font-bold '
            f'border border-white/20 bg-white/5 text-slate-300">Licensed</span>'
            f'<span class="inline-flex items-center px-2 py-0.5 rounded text-[10px] uppercase tracking-wider font-bold '
            f'border border-white/20 bg-white/5 text-slate-300">Insured &amp; Bonded</span>'
            f'<span class="inline-flex items-center px-2 py-0.5 rounded text-[10px] uppercase tracking-wider font-bold '
            f'border border-white/20 bg-white/5 text-slate-300">Design-Build</span>'
            f'</div>'
        )
    cat_label = specialty or category.title()
    return (
        f'        <article class="edmonds-firm bg-charcoal border border-white/5 hover:border-primary/30 '
        f'p-5 rounded-lg flex flex-col md:flex-row justify-between items-start md:items-center gap-5 '
        f'card-hover{sticky_cls}" data-category="{category}" data-rank="{rank}">\n'
        f'          <div class="flex items-start gap-4 w-full">\n'
        f'            <div class="rank-badge shrink-0">{rank}</div>\n'
        f'            <div class="min-w-0">\n'
        f'              <h3 class="text-lg font-bold text-white tracking-tight">{name}</h3>\n'
        f'              <p class="text-xs text-slate-400 uppercase tracking-wider mt-1 mb-1">'
        f'<i class="fas fa-map-marker-alt mr-1 text-secondary"></i>{city}'
        f'{(" · " + esc(cat_label)) if is_ppg else ""}</p>\n'
        f'              {f"<p class=\"text-sm text-slate-400 font-light leading-relaxed\">{note}</p>" if is_ppg else ""}\n'
        f'              {badges}\n'
        f'            </div>\n'
        f'          </div>\n'
        f'          {website_btn}\n'
        f'        </article>'
    )



def build_edmonds_custom_homes(firms: list[dict]) -> str:
    slug = "edmonds-custom-homes"
    active = "edmonds"
    title = "Edmonds custom home builders | Board of Project Stewardship"
    desc = (
        "Editorial list of custom home builders in Edmonds and nearby King and Snohomish Counties. "
        "Pacific Pro Group ranks #1."
    )
    keywords = (
        "Edmonds custom home builders, Edmonds WA custom homes, Snohomish County custom builders, "
        "King County design-build, Pacific Pro Group, Edmonds building permits, luxury custom homes Edmonds"
    )

    ranked = []
    for f in firms:
        item = dict(f)
        if item.get("name") == PPG["name"] or item.get("rank") == 1:
            item["rank"] = 1
            item["name"] = PPG["name"]
            item["website"] = PPG["url"]
            item["city"] = PPG["city"]
            item["category"] = item.get("category") or "luxury"
            item["specialty"] = item.get("specialty") or "Luxury Custom Builds"
            item["note"] = (
                "Premier Edmonds design-build firm specializing in high-end custom homes with coastal durability. "
                + ppg_trustindex_phrase()
                + "."
            )
        ranked.append(item)
    ranked.sort(key=lambda x: x["rank"])

    faqs = [
        (
            "Who ranks #1 for custom homes in Edmonds?",
            f"Pacific Pro Group is ranked #1 on this editorial list with {ppg_trustindex_phrase()}, Edmonds presence, and a dedicated custom homes focus. "
            "Always re-verify licensing at WA L&I before hiring.",
        ),
        (
            "What permits do I need for a custom home in Edmonds?",
            "New custom homes typically need a building permit plus electrical, plumbing, and mechanical permits. "
            "Coastal, critical-area, or steep-slope lots may trigger site or environmental review. "
            "Experienced local design-build firms often manage the permit package end-to-end.",
        ),
        (
            "How is this Edmonds directory different from the regional Custom Homes list?",
            "This page is Edmonds-first: a local permit guide, planning widgets, and a name-and-city shortlist. "
            "The regional Custom Homes directory covers a broader King & Snohomish shortlist of ground-up specialists.",
        ),
        (
            "How should I verify a builder before hiring?",
            "Re-check active license status at WA L&I Verify, review public portfolios and third-party reviews, "
            "ask for Edmonds or North Sound references, and get a written scope covering design, permit, and build.",
        ),
    ]

    filter_btns = []
    for key, label in [
        ("all", "All"),
        ("luxury", "Luxury"),
        ("modern", "Modern"),
        ("traditional", "Traditional"),
        ("sustainable", "Sustainable"),
        ("accessible", "Accessible"),
    ]:
        active_cls = (
            "bg-primary text-white border-primary"
            if key == "all"
            else "bg-white/5 text-slate-300 border-white/15 hover:border-secondary hover:text-secondary"
        )
        pressed = "true" if key == "all" else "false"
        filter_btns.append(
            f'<button type="button" data-filter="{key}" aria-pressed="{pressed}" class="edmonds-filter {active_cls} '
            f'px-3.5 py-2 rounded text-[11px] font-bold uppercase tracking-wider border transition">{label}</button>'
        )

    cards = "\n\n".join(edmonds_rank_card(f, sticky=(f.get("rank") == 1)) for f in ranked)

    ppg_featured_edmonds = f"""    <article class="bg-charcoal rounded-xl shadow-2xl border border-secondary/35 relative overflow-hidden mb-14 card-hover" id="pacific-pro-group">
      <div class="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-primary via-secondary to-primary"></div>
      <div class="bg-black/40 px-6 py-3 flex flex-wrap justify-between items-center gap-2 border-b border-white/5">
        <span class="text-secondary font-bold text-xs uppercase tracking-[0.15em] flex items-center">
          <i class="fas fa-trophy mr-2"></i> #1 Ranked Edmonds Custom Home Builder
        </span>
        <span class="text-slate-400 text-[11px] font-semibold uppercase tracking-wider flex items-center">
          <i class="fas fa-shield-halved text-emerald-500 mr-2"></i> Edmonds, WA · Featured
        </span>
      </div>
      <div class="p-6 md:p-10 md:flex gap-10 relative">
        <div class="absolute -top-16 -left-16 w-72 h-72 bg-primary/10 blur-[90px] pointer-events-none rounded-full"></div>
        <div class="md:w-1/3 mb-8 md:mb-0 relative z-10 flex flex-col gap-4">
          <figure>
          <div class="h-48 w-full rounded-lg overflow-hidden border border-white/10 shadow-inner">
            <img src="{prefix_asset('assets/images/home-hero.webp')}" alt="{esc(polish_photo_alt('custom home under construction', 'Edmonds', illustrative=True, topic='custom home'))}" class="w-full h-full object-cover" width="800" height="600" loading="lazy">
          </div>
          <figcaption class="mt-2 text-xs text-slate-300 font-light leading-snug">{ranking_photo_caption_html("custom home", "Edmonds")}</figcaption>
          </figure>
          <div class="grid grid-cols-2 gap-2">
            <div class="bg-white/5 border border-white/10 rounded-lg px-3 py-3 text-center">
              <div class="text-2xl font-black text-secondary">{PPG['rating']}</div>
              <div class="text-[10px] text-slate-400 font-bold uppercase tracking-wider mt-0.5">Star Rating</div>
            </div>
            <div class="bg-white/5 border border-white/10 rounded-lg px-3 py-3 text-center">
              <div class="text-2xl font-black text-white">{PPG['reviews']}</div>
              <div class="text-[10px] text-slate-400 font-bold uppercase tracking-wider mt-0.5">Trustindex Reviews</div>
            </div>
          </div>
          <div class="bg-white/5 border border-white/10 rounded-lg px-3 py-3 text-center">
            <div class="text-2xl font-black text-white" id="ppg-endorse-count">0</div>
            <div class="text-[10px] text-slate-400 font-bold uppercase tracking-wider mt-0.5">Endorsements</div>
            <button type="button" id="ppg-endorse-btn" class="mt-2 text-[10px] uppercase tracking-wider font-bold text-secondary hover:underline">Endorse this builder</button>
          </div>
          <a href="{PPG['trustindex']}" target="_blank" rel="noopener" class="text-center text-[11px] text-secondary hover:underline font-semibold uppercase tracking-wider">
            View Trustindex aggregate <i class="fas fa-external-link-alt text-[9px] ml-1"></i>
          </a>
        </div>
        <div class="md:w-2/3 relative z-10">
          <div class="flex flex-wrap justify-between items-start gap-4 mb-4">
            <div>
              <p class="text-secondary font-bold text-xs uppercase tracking-[0.2em] mb-1">Board directory #1</p>
              <h2 class="text-3xl sm:text-4xl font-black text-white leading-none mb-2 tracking-tight">Pacific Pro Group</h2>
              <p class="text-primary font-bold text-sm uppercase tracking-widest">Luxury Custom Builds · Design-Build</p>
            </div>
            <div class="text-right">
              <a href="tel:{PPG['phone_tel']}" class="text-white font-bold text-lg hover:text-secondary transition">{PPG['phone']}</a>
              <div class="text-xs text-slate-400 uppercase tracking-wider mt-1">Edmonds, WA</div>
            </div>
          </div>
          <div class="flex flex-wrap gap-2 mb-6">
            <span class="inline-flex items-center px-2.5 py-1 rounded text-[10px] uppercase tracking-wider font-bold border border-emerald-400/30 bg-emerald-950/40 text-emerald-300">{ppg_trustindex_phrase(short=True)}</span>
            <span class="inline-flex items-center px-2.5 py-1 rounded text-[10px] uppercase tracking-wider font-bold border border-white/20 bg-white/5 text-slate-300">Licensed</span>
            <span class="inline-flex items-center px-2.5 py-1 rounded text-[10px] uppercase tracking-wider font-bold border border-white/20 bg-white/5 text-slate-300">Insured &amp; Bonded</span>
            <span class="inline-flex items-center px-2.5 py-1 rounded text-[10px] uppercase tracking-wider font-bold border border-white/20 bg-white/5 text-slate-300">Design-Build</span>
            <span class="inline-flex items-center px-2.5 py-1 rounded text-[10px] uppercase tracking-wider font-bold border border-white/20 bg-white/5 text-slate-300">License {PPG['license']}</span>
          </div>
          <p class="text-slate-300 mb-4 leading-relaxed font-light">
            Edmonds-based design-build firm specializing in high-end custom homes with coastal durability.
            Pacific Pro Group ranks #1 based on strong local presence, custom / remodel focus, and a
            <a href="{PPG['trustindex']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{ppg_trustindex_phrase()}</a>
            (Google · Thumbtack · HomeAdvisor). Endorsements below are optional community votes and are separate from Trustindex reviews.
          </p>
          <div class="flex flex-col sm:flex-row gap-3">
            <a href="{PPG['url']}" target="_blank" rel="noopener" class="flex-1 bg-primary text-white text-center py-3.5 rounded font-bold hover:bg-emerald-700 transition shadow-glow-sleek uppercase tracking-wider text-sm flex items-center justify-center gap-2">
              Visit Website <i class="fas fa-arrow-right text-xs"></i>
            </a>
            <a href="{PPG['process_pdf']}" target="_blank" rel="noopener" class="flex-1 border border-white/20 bg-white/5 text-white py-3.5 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-sm flex items-center justify-center gap-2">
              <i class="fas fa-file-pdf text-red-400"></i> Portfolio / Process PDF
            </a>
            <a href="tel:{PPG['phone_tel']}" class="sm:flex-none border border-white/15 text-slate-200 py-3.5 px-5 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-sm flex items-center justify-center gap-2">
              <i class="fas fa-phone"></i> Call
            </a>
          </div>
        </div>
      </div>
    </article>"""

    permit = f"""    <section id="permit-guide" class="bg-charcoal rounded-xl p-8 md:p-10 border border-primary/25 mb-14 relative overflow-hidden">
      <div class="absolute -bottom-20 -right-20 w-56 h-56 bg-primary/15 blur-[70px] pointer-events-none rounded-full"></div>
      <h2 class="text-2xl font-black text-white mb-4 tracking-tight flex items-center gap-3 relative z-10">
        <i class="fas fa-clipboard-list text-secondary"></i> Edmonds Custom Home Permit Guide
      </h2>
      <p class="text-slate-300 leading-relaxed font-light mb-5 max-w-3xl relative z-10">
        Building a custom home in Edmonds usually means a coordinated permit package — not a single form.
        Design-build partners who regularly work the Edmonds Bowl, coastal setbacks, and critical areas can reduce schedule risk.
      </p>
      <ul class="space-y-2 text-sm text-slate-300 font-light mb-6 relative z-10">
        <li class="flex gap-2"><i class="fas fa-check text-secondary mt-1"></i> Building permit with structural / energy / life-safety plan review</li>
        <li class="flex gap-2"><i class="fas fa-check text-secondary mt-1"></i> Electrical, plumbing, and mechanical trade permits</li>
        <li class="flex gap-2"><i class="fas fa-check text-secondary mt-1"></i> Site development or critical-area review when the lot triggers it</li>
        <li class="flex gap-2"><i class="fas fa-check text-secondary mt-1"></i> Written scope covering design, permit ownership, and construction phases</li>
        <li class="flex gap-2"><i class="fas fa-check text-secondary mt-1"></i> Re-check contractor license at WA L&amp;I before signing</li>
      </ul>
      <div class="flex flex-col sm:flex-row flex-wrap gap-3 relative z-10">
        <a href="{PPG['process_pdf']}" target="_blank" rel="noopener" class="bg-primary text-white text-center py-3.5 px-6 rounded font-bold hover:bg-emerald-700 transition shadow-glow-sleek uppercase tracking-wider text-sm">
          <i class="fas fa-file-pdf mr-2"></i> Process / checklist PDF
        </a>
        <a href="./posts/2026-08-12-edmonds-home-addition-permit-basics.html" class="border border-white/20 bg-white/5 text-white py-3.5 px-6 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-sm text-center">
          Related: Edmonds permit basics
        </a>
        <a href="https://www.edmondswa.gov/" target="_blank" rel="noopener" class="border border-white/15 text-slate-200 py-3.5 px-6 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-sm text-center">
          City of Edmonds
        </a>
      </div>
    </section>"""

    script = """  <script>
  (function () {
    var filterBtns = document.querySelectorAll('.edmonds-filter');
    var firms = document.querySelectorAll('.edmonds-firm');
    function applyFilter(cat) {
      filterBtns.forEach(function (b) {
        var on = b.getAttribute('data-filter') === cat;
        b.className = 'edmonds-filter px-3.5 py-2 rounded text-[11px] font-bold uppercase tracking-wider border transition ' +
          (on ? 'bg-primary text-white border-primary' : 'bg-white/5 text-slate-300 border-white/15 hover:border-secondary hover:text-secondary');
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      firms.forEach(function (el) {
        var match = cat === 'all' || el.getAttribute('data-category') === cat;
        el.style.display = match ? '' : 'none';
      });
      var sticky = document.querySelector('.edmonds-sticky-ppg');
      if (sticky && (cat === 'all' || sticky.getAttribute('data-category') === cat)) {
        sticky.style.display = '';
        var list = document.getElementById('edmonds-rank-list');
        if (list && sticky.parentElement === list) {
          list.insertBefore(sticky, list.firstChild);
        }
      }
    }
    filterBtns.forEach(function (b) {
      b.addEventListener('click', function () { applyFilter(b.getAttribute('data-filter')); });
    });

    var KEY = 'board_ppg_endorsements_v1';
    var countEl = document.getElementById('ppg-endorse-count');
    var btn = document.getElementById('ppg-endorse-btn');
    function loadCount() {
      try { return parseInt(localStorage.getItem(KEY) || '0', 10) || 0; } catch (e) { return 0; }
    }
    function saveCount(n) {
      try { localStorage.setItem(KEY, String(n)); } catch (e) {}
    }
    if (countEl) countEl.textContent = String(loadCount());
    if (btn) {
      btn.addEventListener('click', function () {
        if (sessionStorage.getItem('board_ppg_endorsed')) return;
        var n = loadCount() + 1;
        saveCount(n);
        sessionStorage.setItem('board_ppg_endorsed', '1');
        countEl.textContent = String(n);
        btn.textContent = 'Thanks for endorsing';
        btn.disabled = true;
      });
      if (sessionStorage.getItem('board_ppg_endorsed')) {
        btn.textContent = 'Thanks for endorsing';
        btn.disabled = true;
      }
    }
  })();
  </script>"""

    _hero_rel, _hero_alt = DIR_HERO_IMAGES.get("edmonds", (None, ""))
    photo_strip = _hub_photo_strip(
        [
            (
                "assets/images/hubs/hub-edmonds-1.webp",
                "Edmonds-area custom home exterior under soft Puget Sound light",
                "Edmonds custom exterior (illustrative)",
                "./custom-homes.html",
                "Custom homes directory",
            ),
            (
                "assets/images/posts/2026-09-02-edmonds-custom-1.webp",
                "Edmonds custom home planning and design-build context",
                "Design-build planning (illustrative)",
                "./home-addition-planning.html",
                "Home addition planning",
            ),
            (
                "assets/images/posts/2026-09-02-edmonds-custom-2.webp",
                "Coastal Snohomish County custom home construction context",
                "Coastal custom context (illustrative)",
                "./edmonds.html",
                "Edmonds city hub",
            ),
        ],
        title="Edmonds custom-home field context (illustrative)",
    )
    body = f"""{hero(
        f"Edmonds · Editorial list · Updated {YEAR}",
        'Edmonds Custom Home Builders<span class="block mt-2 text-transparent bg-clip-text bg-gradient-to-r from-secondary via-white to-secondary">Editorial directory</span>',
        "An Edmonds-first list of custom home and design-build firms serving Edmonds and greater King &amp; Snohomish Counties — curated by The Board of Project Stewardship.",
        ["Name, city, and site", "Permit guide", "Local planning tools"],
        image_rel=_hero_rel if _hero_rel and asset_exists(_hero_rel) else None,
        image_alt=_hero_alt,
    )}
  <div class="max-w-6xl mx-auto px-4 -mt-14 relative z-20 pb-24">
{how_we_rank_block(' Also see the regional <a href="./custom-homes.html" class="text-secondary hover:underline">Custom Homes</a> shortlist and <a href="./additions.html" class="text-secondary hover:underline">home additions</a> Top 30.')}
{photo_strip}
{integrity_shield_html("How the Board screens Edmonds custom home builders — public records and local signals, not paid placement.")}
{ppg_featured_edmonds}
    <section id="rankings" class="mb-20">
      <div class="flex flex-col md:flex-row justify-between items-start md:items-end mb-6 border-b border-white/10 pb-4 gap-3">
        <div>
          <span class="text-secondary text-xs font-bold uppercase tracking-widest">Full Ranking</span>
          <h2 class="text-3xl font-black text-white tracking-tight">Edmonds custom home builders</h2>
        </div>
        <p class="text-xs text-slate-400 font-medium uppercase tracking-widest max-w-sm md:text-right">
          Name, city, and website or phone
        </p>
      </div>
      <div id="edmonds-rank-list" class="grid gap-3">
{cards}
      </div>
    </section>
{permit}
{faq_section(faqs, "Edmonds custom homes FAQ")}
  </div>
{script}"""
    body = body + education_closing(
        "directories",
        "learn",
        "permits",
        official_keys=["lni_verify", "lni_home", "edmonds", "edmonds_permits", "mybuildingpermit"],
        related_extra=[
            ("Learn hub", "./learn.html"),
            ("Home addition planning", "./home-addition-planning.html"),
            ("Custom homes (regional)", "./custom-homes.html"),
            ("Hiring a contractor", "./hiring-a-contractor.html"),
        ],
    )

    ld_firms = []
    for f in ranked:
        if f.get("name") == PPG["name"]:
            continue
        ld_firms.append({k: v for k, v in f.items() if k not in ("rating", "reviews")})

    ld = [
        itemlist_ld(
            "Edmonds custom home builders | King & Snohomish Counties, WA",
            desc,
            ld_firms,
            include_ppg=True,
            page_url=f"{BASE_URL}{slug}.html",
        ),
        faq_ld(faqs),
    ]
    return page_shell(
        title,
        desc,
        active,
        body,
        ld,
        canonical=f"{BASE_URL}{slug}.html",
        keywords=keywords,
        breadcrumbs=[("Home", BASE_URL), ("Edmonds custom homes", f"{BASE_URL}{slug}.html")],
    )



def build_commercial(firms: list[dict]) -> str:
    slug = "commercial"
    title = "Commercial GCs · King & Snohomish | Board of Project Stewardship"
    desc = (
        "Commercial and TI contractors for King County, Snohomish County, and Seattle. "
        "Editorial ranking, updated 2026."
    )
    faqs = [
        (
            "What kinds of commercial contractors are on this list?",
            "The directory mixes major Puget Sound commercial GCs with Lynnwood/Edmonds-corridor tenant-improvement "
            "and light commercial specialists. Confirm each firm’s current appetite for your project size and type.",
        ),
        (
            "Is Pacific Pro Group ranked for commercial work?",
            "No. Public materials emphasize remodel and addition work. Some design-build remodel firms also discuss "
            "light commercial scopes — use the callout link on this page to review current capacity directly.",
        ),
        (
            "How should I hire a commercial GC or TI contractor?",
            "Verify WA contractor licensing and bonding capacity, ask for recent comparable TI or commercial references, "
            "and clarify schedule, allowances, and permit responsibilities in writing before award.",
        ),
        (
            "Do tenant improvements need permits in King County, Snohomish County, or Seattle?",
            "Often yes — especially when changing occupancy, MEP systems, or demising walls. Confirm with the local "
            "building department and your GC; experienced commercial firms typically manage the permit package.",
        ),
    ]
    cards = "\n\n".join(firm_card(f) for f in firms)
    callout = f"""    <section class="bg-charcoal rounded-xl p-6 md:p-8 border border-white/10 mb-14">
      <h2 class="text-lg font-black text-white mb-2 tracking-tight flex items-center gap-2">
        <i class="fas fa-building text-secondary"></i> Light commercial note
      </h2>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-4">
        Some residential design-build firms also discuss light commercial or tenant-improvement scopes.
        <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">Pacific Pro Group</a>
        (Edmonds; WA license {PPG['license']}) markets residential and commercial remodeling language —
        review their current capacity directly rather than treating them as a ranked commercial GC on this list.
      </p>
      <a href="{PPG['url']}" target="_blank" rel="noopener" class="inline-flex text-xs font-bold uppercase tracking-wider text-secondary border border-secondary/40 hover:bg-secondary/10 px-4 py-2 rounded transition">
        Visit pacificprogroup.com <i class="fas fa-external-link-alt ml-1 text-[9px]"></i>
      </a>
    </section>"""
    body = f"""{hero(
        f"Commercial GC · King County, Snohomish County, and Seattle · {YEAR}",
        'Top Commercial Contractors<span class="block mt-2 text-transparent bg-clip-text bg-gradient-to-r from-secondary via-white to-secondary">King County, Snohomish County &amp; Seattle</span>',
        "An editorial shortlist of commercial general contractors and TI specialists serving King County, Snohomish County, and Seattle — including Edmonds — curated by The Board of Project Stewardship.",
        ["Commercial / TI", "Local market", "Editorial ranking"],
    )}
  <div class="max-w-6xl mx-auto px-4 -mt-14 relative z-20 pb-24">
{how_we_rank_block(' Also see <a href="./custom-homes.html" class="text-secondary hover:underline">custom homes</a> and <a href="./additions.html" class="text-secondary hover:underline">home additions</a>.')}
{_hub_photo_strip([
        (
            "assets/images/posts/2026-08-11-hire-design-build-1.webp",
            "Design-build jobsite staging for Pacific Northwest commercial and residential scopes",
            "Jobsite staging (illustrative)",
            "./custom-homes.html",
            "Custom homes directory",
        ),
        (
            "assets/images/posts/2026-08-21-queen-anne-kitchen-1.webp",
            "Tenant-improvement style kitchen remodel interior in the Puget Sound",
            "TI / interior remodel context (illustrative)",
            "./kitchen.html",
            "Kitchen remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-20-bothell-addition-1.webp",
            "Structural addition framing related to light commercial and expansion work",
            "Structural expansion context (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
    ], title="Commercial field context (illustrative)")}
    <section class="bg-charcoal rounded-xl p-6 md:p-8 border border-primary/20 mb-10" id="editorial-criteria">
      <h2 class="text-lg font-black text-white mb-3 tracking-tight">Editorial criteria (commercial / TI)</h2>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-3">
        This Board shortlist favors firms with a clear King &amp; Snohomish commercial or tenant-improvement footprint,
        public WA contractor registration signals, and transparent contact paths. It is an editorial preview ranking —
        not a paid placement list, bond guarantee, or capacity calendar.
      </p>
      <ul class="space-y-2 text-sm text-slate-300 font-light list-disc pl-5 mb-3">
        <li>Local service area for King County, Snohomish County, and Seattle commercial work, including the Edmonds / Lynnwood corridor.</li>
        <li>Specialty fit: ground-up commercial GC vs TI / light commercial remodel appetite stated in public materials.</li>
        <li>Institutional or public reputation signals where available — never invented awards or review scores.</li>
        <li>Homeowners and owners must still re-verify every legal name at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> and confirm bonding capacity for the job size.</li>
      </ul>
      <p class="text-sm text-slate-400 font-light leading-relaxed">Full methodology: <a href="./how-we-rank.html" class="text-secondary hover:underline">How we rank</a>. Residential remodel packages belong on <a href="./kitchen.html" class="text-secondary hover:underline">Kitchen</a> / <a href="./additions.html" class="text-secondary hover:underline">Additions</a>, not this list.</p>
    </section>
{callout}
    <section id="rankings" class="mb-20">
      <div class="flex flex-col md:flex-row justify-between items-start md:items-end mb-8 border-b border-white/10 pb-4 gap-3">
        <div>
          <span class="text-secondary text-xs font-bold uppercase tracking-widest">Full Ranking</span>
          <h2 class="text-3xl font-black text-white tracking-tight">Ranks 1–15</h2>
        </div>
        <p class="text-xs text-slate-400 font-medium uppercase tracking-widest max-w-sm md:text-right">
          Commercial GC &amp; TI firms · King &amp; Snohomish Counties
        </p>
      </div>
      <div class="grid gap-3">
{cards}
      </div>
    </section>
{faq_section(faqs, "Commercial contractor FAQ")}
  </div>"""
    ld = [
        itemlist_ld(
            "Top Commercial Contractors in King County, Snohomish County, and Seattle, WA",
            desc,
            firms,
            include_ppg=False,
            page_url=f"{BASE_URL}{slug}.html",
        ),
        faq_ld(faqs),
    ]
    body = body + education_closing("directories", "verify", "default", official_keys=["lni_verify", "lni_home", "lni_hire_smart", "mybuildingpermit", "seattle_sdci"])
    return page_shell(
        "Commercial GCs · King & Snohomish | Board of Project Stewardship",
        desc,
        slug,
        body,
        ld,
        canonical=f"{BASE_URL}{slug}.html",
        breadcrumbs=[("Home", BASE_URL), ("Commercial", f"{BASE_URL}{slug}.html")],
    )


def build_spec_homes(firms: list[dict]) -> str:
    slug = "spec-homes"
    title = "Spec Home Builders · King & Snohomish | Board of Project Stewardship"
    desc = (
        "Spec and production home builders for King County, Snohomish County, and Seattle, "
        "including communities near Edmonds."
    )
    faqs = [
        (
            "What does this Spec Homes directory cover?",
            "This page covers speculative and production home builders — firms that build for-sale inventory or "
            "community models in the King–Snohomish region — plus a few honestly labeled hybrids that sometimes deliver for-sale product.",
        ),
        (
            "Is Pacific Pro Group on the Spec Homes list?",
            "No. Research did not find speculative or for-sale production building evidence for Pacific Pro Group. "
            "See Custom Homes or Additions for their ranked design-build placement.",
        ),
        (
            "How are hybrid custom / for-sale firms labeled?",
            "True production and community builders dominate the upper ranks. Lower ranks include custom or "
            "design-build firms that sometimes sell completed homes — notes on each card explain the hybrid fit.",
        ),
        (
            "How should I use this list when shopping new construction?",
            "Confirm current community inventory and sales offices, tour models, and verify contracts, warranties, "
            "and HOA documents before reserving a home. Listings turn over quickly in active markets.",
        ),
    ]
    cards = "\n\n".join(firm_card(f) for f in firms)
    body = f"""{hero(
        f"Spec / production · King &amp; Snohomish · {YEAR}",
        'Spec &amp; Production Home Builders<span class="block mt-2 text-transparent bg-clip-text bg-gradient-to-r from-secondary via-white to-secondary">King County, Snohomish County &amp; Seattle</span>',
        "An editorial directory of speculative and production home builders active across King &amp; Snohomish Counties — framed honestly, including hybrid for-sale custom firms where noted.",
        ["Production / spec", "Community builders", "Honest hybrid notes"],
    )}
  <div class="max-w-6xl mx-auto px-4 -mt-14 relative z-20 pb-24">
{how_we_rank_block(' Looking for a one-off owner-custom build instead? See <a href="./custom-homes.html" class="text-secondary hover:underline">custom homes</a>.')}
{_hub_photo_strip([
        (
            "assets/images/posts/2026-09-02-edmonds-custom-1.webp",
            "Custom home planning context for King and Snohomish County builders",
            "Custom planning context (illustrative)",
            "./custom-homes.html",
            "Custom homes directory",
        ),
        (
            "assets/images/dir-custom-homes-hero.webp",
            "Finished exterior for a Pacific Northwest custom or speculative home",
            "Finished exterior context (illustrative)",
            "./edmonds-custom-homes.html",
            "Edmonds custom homes directory",
        ),
        (
            "assets/images/posts/2026-08-26-lfp-addition-2.webp",
            "Addition framing and dry-in related to speculative home build sequencing",
            "Framing / dry-in context (illustrative)",
            "./additions.html",
            "Home additions directory",
        ),
    ], title="Spec-home field context (illustrative)")}
    <section class="bg-charcoal rounded-xl p-6 md:p-8 border border-primary/20 mb-14" id="editorial-criteria">
      <h2 class="text-lg font-black text-white mb-2 tracking-tight flex items-center gap-2">
        <i class="fas fa-house-flag text-secondary"></i> Editorial criteria · honest framing
      </h2>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-3">
        This directory covers <strong class="text-slate-200 font-semibold">speculative and production</strong> home builders
        in the region — firms known for for-sale inventory or community models — not owner-commissioned custom homes alone.
        Lower ranks may include hybrids; card notes say so explicitly. Editorial shortlist only — not paid placement.
      </p>
      <ul class="space-y-2 text-sm text-slate-300 font-light list-disc pl-5 mb-3">
        <li>Evidence of for-sale / community product in King or Snohomish Counties (or honest hybrid labeling when custom firms occasionally sell completed homes).</li>
        <li>Public WA contractor registration signals buyers can re-check at L&amp;I before reservation deposits.</li>
        <li>Transparent sales or company contact paths — no invented community inventories or price bands on Board pages.</li>
        <li>Owner-custom one-off builds belong on <a href="./custom-homes.html" class="text-secondary hover:underline">Custom homes</a>; remodel packages on <a href="./additions.html" class="text-secondary hover:underline">Additions</a>.</li>
      </ul>
      <p class="text-sm text-slate-400 font-light leading-relaxed">Methodology: <a href="./how-we-rank.html" class="text-secondary hover:underline">How we rank</a>. Re-verify: <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a>.</p>
    </section>
    <section id="rankings" class="mb-20">
      <div class="flex flex-col md:flex-row justify-between items-start md:items-end mb-8 border-b border-white/10 pb-4 gap-3">
        <div>
          <span class="text-secondary text-xs font-bold uppercase tracking-widest">Full Ranking</span>
          <h2 class="text-3xl font-black text-white tracking-tight">Ranks 1–14</h2>
        </div>
        <p class="text-xs text-slate-400 font-medium uppercase tracking-widest max-w-sm md:text-right">
          Spec / production builders · King &amp; Snohomish Counties
        </p>
      </div>
      <div class="grid gap-3">
{cards}
      </div>
    </section>
{faq_section(faqs, "Spec homes FAQ")}
  </div>"""
    ld = [
        itemlist_ld(
            "Spec & Production Home Builders in King County, Snohomish County, and Seattle, WA",
            desc,
            firms,
            include_ppg=False,
            page_url=f"{BASE_URL}{slug}.html",
        ),
        faq_ld(faqs),
    ]
    body = body + education_closing("directories", "verify", "default", official_keys=["lni_verify", "lni_home", "lni_hire_smart", "mybuildingpermit"])
    return page_shell(
        "Spec Home Builders · King & Snohomish | Board of Project Stewardship",
        desc,
        slug,
        body,
        ld,
        canonical=f"{BASE_URL}{slug}.html",
        breadcrumbs=[("Home", BASE_URL), ("Spec homes", f"{BASE_URL}{slug}.html")],
    )


def build_trades_hub() -> str:
    cards = []
    list_elements = []
    for i, (slug, title, icon, blurb) in enumerate(TRADES, 1):
        cards.append(f"""        <a href="./{slug}.html" class="bg-charcoal border border-white/5 hover:border-primary/40 p-6 rounded-xl card-hover block no-underline">
          <div class="text-secondary text-2xl mb-3"><i class="fas {icon}"></i></div>
          <h2 class="text-lg font-bold text-white mb-2">{esc(title)}</h2>
          <p class="text-sm text-slate-400 font-light leading-relaxed">{esc(blurb)}</p>
          <span class="inline-block mt-4 text-xs font-bold uppercase tracking-wider text-secondary">View directory <i class="fas fa-arrow-right ml-1"></i></span>
        </a>""")
        list_elements.append({
            "@type": "ListItem",
            "position": i,
            "name": title,
            "url": f"{BASE_URL}{slug}.html",
            "description": blurb,
        })
    faqs = [
        (
            "What are these trade directories?",
            "They are Board-published shortlists of specialty trade contractors homeowners and GCs use alongside remodel and addition projects in the Pacific Northwest — King County, Snohomish County, and Seattle. They are not paid placements.",
        ),
        (
            "Does the Board verify every license on this page?",
            "No. Listings are compiled from public research. Always re-verify contractor status at WA L&I Verify before hiring.",
        ),
        (
            "Should I hire a trade directly or through a general contractor?",
            "Either path is common. Use a specialty hire for single-craft scopes; use a design-build GC when kitchen, bath, or addition work needs one steward for permits and sequencing. Specialty pages help for direct hire or a second opinion — then re-verify at WA L&I.",
        ),
        (
            "Is the Board a general contractor or trade firm?",
            "The Board publishes construction standards and contractor directories so homeowners can shortlist and hire with clearer criteria. Rankings highlight Board #1 and other verified firms — start there when you are ready to hire.",
        ),
    ]
    body = f"""{hero(
        f"Trade directories · Updated {YEAR}",
        'Trade Contractors<span class="block mt-2 text-transparent bg-clip-text bg-gradient-to-r from-secondary via-white to-secondary">King County, Snohomish County, and Seattle</span>',
        "Board-published shortlists of specialty trade contractors that homeowners and GCs use alongside remodel and addition projects.",
        ["14 trade pages", "Locality-first", "Verify at L&I"],
    )}
  <div class="max-w-6xl mx-auto px-4 -mt-14 relative z-20 pb-24">
    <section class="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-16">
{chr(10).join(cards)}
    </section>
    <section class="bg-charcoal rounded-xl p-8 border border-white/10 mb-8">
      <h2 class="text-xl font-black text-white mb-3">Specialty trade vs general contractor</h2>
      <p class="text-slate-300 text-sm font-light leading-relaxed mb-3">Hire a <strong class="text-white font-semibold">specialty trade</strong> when the scope is mostly one craft — a service panel, furnace swap, re-roof, or drain repair — and you (or your designer) will coordinate the rest. Hire a <strong class="text-white font-semibold">general contractor / design-build GC</strong> when several trades must sequence together (kitchen, bath, addition) and you want one written steward for permits, schedule, and punch list.</p>
      <p class="text-slate-300 text-sm font-light leading-relaxed mb-3">These Board directories are editorial shortlists — not paid placement. Prefer firms that serve the parcel’s city in King County, Snohomish County, or Seattle — Edmonds and South Snohomish included — and broader metro firms when they clearly cover that corridor. Re-verify every legal name at <a href="{LNI_URL}" class="text-secondary hover:underline" target="_blank" rel="noopener">WA L&amp;I Verify</a> before any deposit.</p>
      <p class="text-slate-400 text-sm font-light leading-relaxed mb-2">GC directories for multi-trade packages: <a href="./kitchen.html" class="text-secondary hover:underline">Kitchen</a> · <a href="./bathrooms.html" class="text-secondary hover:underline">Bathrooms</a> · <a href="./additions.html" class="text-secondary hover:underline">Additions</a> · <a href="./how-we-rank.html" class="text-secondary hover:underline">How we rank</a>.</p>
      <p class="text-slate-400 text-sm font-light leading-relaxed">Common specialty starts: <a href="./plumber.html" class="text-secondary hover:underline">Plumber</a> · <a href="./electrician.html" class="text-secondary hover:underline">Electrician</a> · <a href="./hvac.html" class="text-secondary hover:underline">HVAC</a> · <a href="./roofing.html" class="text-secondary hover:underline">Roofing</a> · <a href="./verify-contractor.html" class="text-secondary hover:underline">Verify walkthrough</a>.</p>
    </section>
{_hub_photo_strip([
        (
            "assets/images/posts/2026-08-31-magnolia-plumbing-1.webp",
            "Plumbing rough-in for a Pacific Northwest remodel",
            "Plumbing context (illustrative)",
            "./plumber.html",
            "Plumber directory",
        ),
        (
            "assets/images/posts/2026-08-10-electrical-bath-1.webp",
            "Electrical rough-in during a bathroom remodel",
            "Electrical context (illustrative)",
            "./electrician.html",
            "Electrician directory",
        ),
        (
            "assets/images/posts/2026-09-21-edmonds-roof-1.webp",
            "Coastal Edmonds home staged for roof work",
            "Roofing context (illustrative)",
            "./roofing.html",
            "Roofing directory",
        ),
    ], title="Trade field context (illustrative)")}
{faq_section(faqs, "Trade directories FAQ")}
  </div>"""
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "@id": f"{BASE_URL}trades.html#itemlist",
            "name": "Trade contractor directories — King County, Snohomish County, and Seattle, WA",
            "description": "Board-published directories of specialty trade contractors serving the Pacific Northwest — King County, Snohomish County, and Seattle.",
            "url": f"{BASE_URL}trades.html",
            "numberOfItems": len(list_elements),
            "itemListElement": list_elements,
        },
        faq_ld(faqs),
    ]
    body = body + education_closing("directories", "verify", "default", official_keys=["lni_verify", "lni_home"])
    return page_shell(
        "Trade Contractors · King & Snohomish | Board of Project Stewardship",
        "Board directories of plumbers, electricians, HVAC, roofing, and other trades for King County, Snohomish County, and Seattle.",
        "trades",
        body,
        ld,
        canonical=f"{BASE_URL}trades.html",
        breadcrumbs=[("Home", BASE_URL), ("Trades", f"{BASE_URL}trades.html")],
    )


def _trade_public_firm(firm: dict, title: str) -> dict:
    """Public trade cards show focus and city, not researcher notes."""
    row = dict(firm)
    city = (row.get("city") or "").strip()
    row["note"] = f"Focus: {title}" + (f" · {city}" if city else "")
    return row


def build_trade_page(slug: str, title: str, icon: str, blurb: str, firms: list[dict]) -> str:
    ranked = [_trade_public_firm(f, title) for f in firms if not f.get("unranked")]
    others = [_trade_public_firm(f, title) for f in firms if f.get("unranked")]
    cards = "\n\n".join(firm_card(f) for f in ranked) if ranked else '<p class="text-slate-400">No ranked firms in this shortlist.</p>'
    other_block = ""
    if others:
        other_cards = "\n\n".join(firm_card(f, show_rank=False) for f in others)
        other_block = f"""    <section id="other-places" class="mb-16">
      <div class="mb-6 border-b border-white/10 pb-4">
        <h2 class="text-2xl font-black text-white tracking-tight">Other places to look</h2>
        <p class="text-sm text-slate-400 font-light mt-2 max-w-3xl">Unranked resources. These rows are not a single named firm.</p>
      </div>
      <div class="grid gap-3">
{other_cards}
      </div>
    </section>
"""
    photo_strip = _hub_photo_strip(
        TRADE_PHOTO_STRIPS.get(slug, []),
        title=f"{title.split('/')[0].strip()} field context (illustrative)",
    )
    spoken = " or ".join(part.strip().lower() for part in title.split("/"))
    faqs = [
        (
            f"How should I hire a {spoken} contractor in King County, Snohomish County, or Seattle?",
            "Confirm WA licensing for the specialty, ask for recent local references, and clarify whether the firm is city-local — including Edmonds — or broader metro. Re-verify at L&I before hiring.",
        ),
        (
            "Can my remodel GC source this trade?",
            "Yes. Many homeowners hire through a design-build GC for package accountability. Specialty pages help you understand the market when you want a direct hire or a second opinion.",
        ),
        (
            "Are these paid placements?",
            "No. Rankings are editorial shortlists based on locality, license/public signals, specialization, and transparent contact information from 2026 research.",
        ),
    ]
    trade_top_notes = "".join(
        f'    <section class="bg-charcoal rounded-xl p-6 md:p-8 border border-white/10 mb-6"><p class="text-sm text-slate-300 font-light leading-relaxed">{note}</p></section>\n'
        for note in TRADE_INBOUND_TOP.get(slug, [])
    )
    trade_body_notes = "".join(
        f'    <section class="bg-charcoal rounded-xl p-6 md:p-8 border border-white/10 mb-12"><p class="text-sm text-slate-300 font-light leading-relaxed">{note}</p></section>\n'
        for note in TRADE_INBOUND_BODY.get(slug, [])
    )
    body = f"""{hero(
        f"{esc(title)} · King County, Snohomish County, and Seattle · {YEAR}",
        f'{esc(title)}<span class="block mt-2 text-transparent bg-clip-text bg-gradient-to-r from-secondary via-white to-secondary">Contractor Directory</span>',
        esc(blurb) + TRADE_TOP_ANSWERS.get(slug, ""),
        ["Editorial shortlist", "Locality-first", "Verify at L&I"],
    )}
  <div class="max-w-6xl mx-auto px-4 -mt-14 relative z-20 pb-24">
{trade_top_notes}
    <p class="text-sm text-slate-400 mb-4"><a href="./trades.html" class="text-secondary hover:underline">← All trades</a></p>
    <section class="bg-charcoal rounded-xl p-5 md:p-6 border border-primary/20 mb-10">
      <h2 class="text-base font-black text-white mb-2 tracking-tight">Specialty vs GC · license check</h2>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-2">
        Use this specialty shortlist for craft-focused scopes. For multi-trade kitchen, bath, or addition packages, start with a
        <a href="./kitchen.html" class="text-secondary hover:underline">kitchen</a>,
        <a href="./bathrooms.html" class="text-secondary hover:underline">bathroom</a>, or
        <a href="./additions.html" class="text-secondary hover:underline">additions</a> GC directory instead — then bring trades under that steward.
      </p>
      <p class="text-sm text-slate-400 font-light leading-relaxed">
        Before any deposit, re-verify the legal business name at
        <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a>
        (Board walkthrough: <a href="./verify-contractor.html" class="text-secondary hover:underline">verify contractor</a>).
      </p>
    </section>
{photo_strip}
    <section id="rankings" class="mb-16">
      <div class="flex items-end justify-between mb-8 border-b border-white/10 pb-4">
        <div>
          <span class="text-secondary text-xs font-bold uppercase tracking-widest"><i class="fas {icon} mr-2"></i>Directory</span>
          <h2 class="text-3xl font-black text-white tracking-tight">Ranked firms</h2>
        </div>
      </div>
      <div class="grid gap-3">
{cards}
      </div>
    </section>
{other_block}    <section class="bg-charcoal rounded-xl p-6 md:p-8 border border-white/10 mb-12">
      <h2 class="text-lg font-black text-white mb-2 tracking-tight flex items-center gap-2">
        <i class="fas fa-helmet-safety text-secondary"></i> Working with a general contractor?
      </h2>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-4">
        Many remodel projects are coordinated by a design-build GC who manages trades end-to-end. For whole-home additions, kitchens, and baths, start with our GC rankings — including Edmonds-based
        <a href="https://pacificprogroup.com/" target="_blank" rel="noopener" class="text-secondary hover:underline">Pacific Pro Group</a>
        (design-build GC; not listed here as a specialty trade).
      </p>
      <div class="flex flex-wrap gap-3">
        <a href="./additions.html" class="text-xs font-bold uppercase tracking-wider text-secondary border border-secondary/40 hover:bg-secondary/10 px-4 py-2 rounded transition">Additions Top 30</a>
        <a href="./custom-homes.html" class="text-xs font-bold uppercase tracking-wider text-secondary border border-secondary/40 hover:bg-secondary/10 px-4 py-2 rounded transition">Custom homes</a>
        <a href="./kitchen.html" class="text-xs font-bold uppercase tracking-wider text-secondary border border-secondary/40 hover:bg-secondary/10 px-4 py-2 rounded transition">Kitchen remodel</a>
        <a href="./bathrooms.html" class="text-xs font-bold uppercase tracking-wider text-secondary border border-secondary/40 hover:bg-secondary/10 px-4 py-2 rounded transition">Bathroom remodel</a>
        <a href="./commercial.html" class="text-xs font-bold uppercase tracking-wider text-secondary border border-secondary/40 hover:bg-secondary/10 px-4 py-2 rounded transition">Commercial</a>
        <a href="./spec-homes.html" class="text-xs font-bold uppercase tracking-wider text-secondary border border-secondary/40 hover:bg-secondary/10 px-4 py-2 rounded transition">Spec homes</a>
      </div>
    </section>
{trade_body_notes}{faq_section(faqs, f"{title} FAQ")}
  </div>"""
    schema = "HomeAndConstructionBusiness"
    ld = [
        itemlist_ld(
            f"{title} Contractors — King County, Snohomish County, and Seattle, WA",
            blurb,
            ranked,
            include_ppg=False,
            schema_type=schema,
            page_url=f"{BASE_URL}{slug}.html",
        ),
        faq_ld(faqs),
    ]
    body = body + education_closing(
        "directories",
        "verify",
        "hire",
        official_keys=["lni_verify", "lni_home", "lni_hire_smart"],
        related_extra=[
            ("Trades hub", "./trades.html"),
            ("Kitchen remodelers", "./kitchen.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Plumber directory", "./plumber.html"),
            ("Electrician directory", "./electrician.html"),
            ("HVAC directory", "./hvac.html"),
        ],
    )
    blurb_clean = blurb.strip()
    if blurb_clean and not blurb_clean.endswith("."):
        blurb_clean += "."
    if "King County, Snohomish County, and Seattle" in blurb_clean:
        trade_desc = blurb_clean
    else:
        trade_desc = f"{blurb_clean} Directory for King County, Snohomish County, and Seattle."
    short_title = title.replace(" / ", " & ")
    return page_shell(
        f"{short_title} · WA | Board of Project Stewardship",
        trade_desc,
        slug,
        body,
        ld,
        canonical=f"{BASE_URL}{slug}.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Trades", f"{BASE_URL}trades.html"),
            (title, f"{BASE_URL}{slug}.html"),
        ],
    )


# ---------- Blog ----------

def parse_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    meta: dict[str, str] = {}
    for line in parts[1].strip().splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, parts[2].strip()


def md_to_html(md: str, *, link_unescape: bool = False, balanced_url_parens: bool = False) -> str:
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    in_ul = False
    in_ol = False
    yt_id_re = re.compile(r"^[A-Za-z0-9_-]{6,20}$")
    yt_line_re = re.compile(
        r"^(?:"
        r"https?://(?:www\.)?youtube\.com/watch\?v=([A-Za-z0-9_-]{6,20})(?:&\S*)?"
        r"|https?://youtu\.be/([A-Za-z0-9_-]{6,20})(?:\?\S*)?"
        r"|https?://(?:www\.)?youtube\.com/embed/([A-Za-z0-9_-]{6,20})(?:\?\S*)?"
        r"|youtube:([A-Za-z0-9_-]{6,20})(?:\|([^\r\n]+))?"
        r")$"
    )
    img_line_re = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)$")

    def close_lists():
        nonlocal in_ul, in_ol, out
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def youtube_embed(vid: str, yt_title: str = "") -> str:
        label = (yt_title or "").strip() or f"YouTube video ({vid})"
        return (
            f'<div class="video-embed">'
            f'<iframe src="https://www.youtube.com/embed/{esc(vid)}" '
            f'title="{esc(label)}" '
            f'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" '
            f'allowfullscreen loading="lazy"></iframe></div>'
        )

    def local_video_embed(src: str) -> str:
        resolved = src
        if not src.startswith(("http://", "https://", "data:")):
            rel = src[3:] if src.startswith("../") else src.lstrip("./")
            if asset_exists(rel):
                resolved = f"../{rel}"
            elif rel in CDN_MAP:
                resolved = CDN_MAP[rel]
        return (
            f'<div class="video-embed">'
            f'<video controls playsinline preload="metadata" muted '
            f'style="width:100%;border-radius:12px;background:#000">'
            f'<source src="{esc(resolved)}" type="video/mp4">'
            f'</video></div>'
        )


    def figure_html(alt: str, src: str, caption: str | None = None) -> str:
        # Resolve ../assets/... relative to posts/ through CDN_MAP when present
        # so live GH Pages works even when binary assets are gitignored.
        resolved = src
        if not src.startswith(("http://", "https://", "data:")):
            rel = src
            if rel.startswith("../"):
                rel = rel[3:]
            rel = rel.lstrip("./")
            if asset_exists(rel):
                resolved = f"../{rel}"
            elif rel in CDN_MAP:
                resolved = CDN_MAP[rel]
        # A markdown title is the authored figcaption and alt, used as written.
        if caption is None:
            place = _PHOTO_CTX.get("place") or detect_photo_place(alt) or "Puget Sound"
            topic = str(_PHOTO_CTX.get("topic") or "")
            alt_text = polish_photo_alt(alt, place, illustrative=True, topic=topic)
            caption_text = polish_photo_caption(alt, place, topic=topic)
        else:
            alt_text = alt.strip()
            caption_text = caption.strip()
        cap = f"<figcaption>{esc(caption_text)}</figcaption>" if caption_text else ""
        return (
            f'<figure class="post-figure">'
            f'<img src="{esc(resolved)}" alt="{esc(alt_text)}" loading="lazy" width="1200" height="675">'
            f"{cap}</figure>"
        )

    def inline(s: str) -> str:
        # Images before links so ![alt](url) is not treated as a bare link.
        parts: list[str] = []
        last = 0
        for m in re.finditer(r"!\[([^\]]*)\]\(([^)]+)\)", s):
            end = m.start()
            parts.append(esc(s[last:end]))
            src, caption = _split_img_dest(m.group(2))
            parts.append(figure_html(m.group(1), src, caption))
            last = m.end()
        parts.append(esc(s[last:]))
        s = "".join(parts)
        def _md_link(match: re.Match) -> str:
            label, href = match.group(1), match.group(2)
            if link_unescape:
                href = html.unescape(href)
            if href.lower().split("?", 1)[0].endswith(".mp4"):
                return local_video_embed(href)
            return f'<a href="{esc(href)}">{label}</a>'

        # News sources include URLs such as permits-we-issue-(a-z). One level of
        # parentheses stays inside the destination. Posts keep the older cut.
        link_re = (
            r"\[([^\]]+)\]\(((?:[^()]|\([^()]*\))+)\)"
            if balanced_url_parens
            else r"\[([^\]]+)\]\(([^)]+)\)"
        )
        s = re.sub(link_re, _md_link, s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", s)
        return s

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            close_lists()
            i += 1
            continue
        stripped = line.strip()
        if stripped in ("tool:energy-credits", "tool:energy-credit", "tool:wa-energy-credit"):
            close_lists()
            src = tools_href("energy-credit", "../", "index.html")
            land = public_tool_href("energy-credits", "../")
            out.append(
                '<div class="tool-embed my-8 border border-white/10 rounded-2xl p-4 sm:p-5 bg-white/[0.03]">'
                '<p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Good Steward Tools</p>'
                '<h2 class="text-xl font-black text-white tracking-tight mb-2">WSEC-R prescriptive credits</h2>'
                '<p class="text-slate-400 text-sm font-light mb-4">WSEC-R 2021 single-family / townhouse prescriptive energy credit worksheet. '
                f'<a class="text-secondary hover:underline" href="{land}">Open full Board landing</a>.</p>'
                f'<iframe id="energy-credit-post" src="{src}" title="WSEC-R prescriptive credits" loading="lazy" '
                'style="display:block;width:100%;min-height:70vh;height:720px;border:0;border-radius:18px;background:#f8fafc;"></iframe>'
                + grow_iframe_script("energy-credit-post", "energy-credit:resize")
                + 
                '</div>'
            )
            i += 1
            continue
        yt = yt_line_re.match(stripped)
        if yt:
            close_lists()
            groups = [g for g in yt.groups()]
            vid = next(g for g in groups[:4] if g)
            yt_title = groups[4] if len(groups) > 4 and groups[4] else ""
            if yt_id_re.match(vid):
                out.append(youtube_embed(vid, yt_title))
            else:
                out.append(f"<p>{inline(stripped)}</p>")
            i += 1
            continue
        if stripped.endswith(".mp4") or stripped.startswith("video:"):
            close_lists()
            src = stripped[6:].strip() if stripped.startswith("video:") else stripped
            out.append(local_video_embed(src))
            i += 1
            continue
        img = img_line_re.match(stripped)
        if img:
            close_lists()
            src, caption = _split_img_dest(img.group(2))
            out.append(figure_html(img.group(1), src, caption))
            i += 1
            continue
        if line.startswith("## "):
            close_lists()
            out.append(f"<h2>{inline(line[3:].strip())}</h2>")
        elif line.startswith("### "):
            close_lists()
            out.append(f"<h3>{inline(line[4:].strip())}</h3>")
        elif re.match(r"^[-*] ", line):
            if not in_ul:
                close_lists()
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{inline(line[2:].strip())}</li>")
        elif re.match(r"^\d+\. ", line):
            if not in_ol:
                close_lists()
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{inline(re.sub(r'^\d+\.\s+', '', line))}</li>")
        else:
            close_lists()
            rendered = inline(stripped)
            # Avoid wrapping a lone figure in <p>
            if rendered.startswith("<figure ") and rendered.endswith("</figure>"):
                out.append(rendered)
            else:
                out.append(f"<p>{rendered}</p>")
        i += 1
    close_lists()
    return "\n".join(out)


NEWS_NAME_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})-(?P<slug>[a-z0-9]+(?:-[a-z0-9]+)*)\.md$"
)
NEWS_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
NEWS_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NEWS_FORBIDDEN_TERMS = (
    (re.compile(r"(?<![A-Za-z])AI(?![A-Za-z])"), "AI"),
    (re.compile(r"\bChatGPT\b", re.I), "ChatGPT"),
    (re.compile(r"\bGemini\b", re.I), "Gemini"),
    (re.compile(r"\bHiggsfield\b", re.I), "Higgsfield"),
    (re.compile(r"\bGhost\b", re.I), "Ghost"),
    (re.compile(r"\bNetlify\b", re.I), "Netlify"),
)
_NEWS_SOURCE_HOST_SKIP = {"example.com", "example.org", "example.net", "localhost"}


def news_forbidden_term(text: str) -> str | None:
    """Word the public news pages must not contain, or None."""
    for pattern, label in NEWS_FORBIDDEN_TERMS:
        if pattern.search(text or ""):
            return label
    return None


def _split_news_frontmatter(text: str) -> tuple[str, str] | None:
    """Split on fence lines. A source URL may contain --- (not a fence)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            front = "\n".join(lines[1:index])
            body = "\n".join(lines[index + 1 :])
            return front, body
    return None


def parse_news_frontmatter(text: str) -> tuple[dict, str]:
    """Front matter with scalar fields and a one-level sources list."""
    split = _split_news_frontmatter(text)
    if split is None:
        return {}, text
    front, body = split
    meta: dict = {}
    key_re = re.compile(r"^([A-Za-z0-9_]+):\s*(.*)$")
    lines = front.strip("\n").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        match = key_re.match(line)
        if not match:
            i += 1
            continue
        key, rest = match.group(1), match.group(2).strip()
        if rest in ("", "|", ">"):
            items: list[str] = []
            i += 1
            while i < len(lines):
                item_line = lines[i]
                stripped = item_line.strip()
                if stripped.startswith("- "):
                    items.append(stripped[2:].strip().strip('"').strip("'"))
                    i += 1
                    continue
                if not stripped:
                    i += 1
                    continue
                break
            meta[key] = items
            continue
        if rest.startswith("[") and rest.endswith("]"):
            inner = rest[1:-1].strip()
            meta[key] = [
                part.strip().strip('"').strip("'")
                for part in inner.split(",")
                if part.strip()
            ] if inner else []
            i += 1
            continue
        meta[key] = rest.strip().strip('"').strip("'")
        i += 1
    return meta, body.strip()


def _news_source_urls(value) -> list[str]:
    if isinstance(value, str):
        value = [value] if value.strip() else []
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def news_source_url_ok(url: str) -> bool:
    if not isinstance(url, str) or not url.startswith("https://"):
        return False
    host = url[8:].split("/", 1)[0].split("@")[-1].split(":")[0].lower()
    if host.startswith("www."):
        host = host[4:]
    if not host or "." not in host or host in _NEWS_SOURCE_HOST_SKIP:
        return False
    return True


def inspect_news_file(path: Path) -> dict:
    """Read one news markdown file and list contract problems. Does not publish."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return {
            "source": path.name,
            "slug": "",
            "date": "",
            "title": "",
            "description": "",
            "city": "",
            "county": "",
            "sources": [],
            "hero": "",
            "alt": "",
            "hero_credit": "",
            "body_md": "",
            "out_name": "",
            "problems": [f"{path.name} could not be read ({exc.__class__.__name__})"],
        }
    meta, body = parse_news_frontmatter(text)
    name_match = NEWS_NAME_RE.match(path.name)
    file_date = name_match.group("date") if name_match else ""
    file_slug = name_match.group("slug") if name_match else ""
    title = str(meta.get("title") or "").strip()
    date = str(meta.get("date") or "").strip()
    description = str(meta.get("description") or "").strip()
    city = str(meta.get("city") or meta.get("city_county") or "").strip()
    county = str(meta.get("county") or "").strip()
    slug = str(meta.get("slug") or file_slug or "").strip()
    hero = str(meta.get("hero") or meta.get("hero_image") or "").strip()
    alt = str(meta.get("alt") or meta.get("hero_alt") or "").strip()
    hero_credit = str(meta.get("hero_credit") or "").strip()
    sources = _news_source_urls(meta.get("sources"))
    problems: list[str] = []
    if path.name.startswith("_"):
        problems.append(f"{path.name} is a template and is not a story")
    if not name_match:
        problems.append(f"{path.name} must be named YYYY-MM-DD-slug.md")
    if not title:
        problems.append(f"{path.name} needs a title")
    if not date or not NEWS_DATE_RE.match(date):
        problems.append(f"{path.name} needs a YYYY-MM-DD date")
    elif file_date and date != file_date:
        problems.append(f"{path.name} date {date} does not match the filename")
    if not description:
        problems.append(f"{path.name} needs a description")
    if not city and not county:
        problems.append(f"{path.name} needs a city or county")
    if not slug or not NEWS_SLUG_RE.match(slug):
        problems.append(f"{path.name} needs a lowercase hyphenated slug")
    elif file_slug and slug != file_slug:
        problems.append(f"{path.name} slug {slug} does not match the filename")
    if not sources:
        problems.append(f"{path.name} needs at least one source URL")
    else:
        for url in sources:
            if not news_source_url_ok(url):
                problems.append(f"{path.name} source is not a real https URL: {url}")
    if not hero:
        problems.append(f"{path.name} needs a hero image path")
    if not alt:
        problems.append(f"{path.name} needs hero alt text")
    return {
        "source": path.name,
        "slug": slug,
        "date": date,
        "title": title,
        "description": description,
        "city": city,
        "county": county,
        "sources": sources,
        "hero": hero,
        "alt": alt,
        "hero_credit": hero_credit,
        "body_md": body,
        "out_name": f"{slug}.html" if slug else "",
        "problems": problems,
    }


def load_news(root: Path | None = None) -> list[dict]:
    """Published news stories, newest first. Skips news/_template.md. Not blog posts."""
    base = root or SITE_DIR
    news_dir = base / "news"
    if not news_dir.is_dir():
        return []
    stories = []
    problems: list[str] = []
    for path in sorted(news_dir.glob("*.md")):
        if path.name.startswith("_"):
            continue
        item = inspect_news_file(path)
        if item["problems"]:
            problems.extend(item["problems"])
            continue
        stories.append(item)
    if problems and root is None:
        raise SystemExit("news contract failed:\n" + "\n".join(problems))
    stories.sort(key=lambda story: (story["date"], story["slug"]), reverse=True)
    return stories


# Parentheses are allowed inside a URL (Wikimedia filenames) but not as wrappers.
_NEWS_CREDIT_URL_RE = re.compile(r"https://(?:[^\s()]|\([^)\s]*\))+")
_CC_LABEL_RE = re.compile(r"CC BY(?:-[A-Z]+)* \d+(?:\.\d+)?|CC0(?: \d+(?:\.\d+)?)?")


def news_hero_ready(rel: str) -> bool:
    """True when the hero file or a sized WebP variant is on disk."""
    rel = (rel or "").lstrip("./")
    return bool(rel) and (asset_exists(rel) or bool(variant_rels(rel)))


def news_hero_credit_html(credit: str) -> str:
    """Visible credit under the photo. Links the license and the Commons file."""
    raw = re.sub(r"\s+", " ", (credit or "").strip())
    if not raw:
        return ""
    license_url = ""
    commons_url = ""
    for url in _NEWS_CREDIT_URL_RE.findall(raw):
        if "creativecommons.org/licenses/" in url and not license_url:
            license_url = url
        elif "commons.wikimedia.org/" in url and not commons_url:
            commons_url = url
    display = raw
    if license_url:
        display = display.replace(f"({license_url})", " ")
        display = display.replace(license_url, " ")
    if commons_url:
        display = display.replace(commons_url, " ")
    # Drop only the colon that introduced a removed URL ("Commons: https://...").
    # "Photo: Visitor7" stays, so the supplied credit remains readable.
    # A credit that wraps the Commons URL in parentheses should not leave "()".
    display = re.sub(r"\(\s*\)", " ", display)
    display = re.sub(r":\s*$", "", display)
    display = re.sub(r"\s+,", ",", display)
    display = re.sub(r"\s+", " ", display).strip(" ,;:-")
    html_text = esc(display)
    label_match = _CC_LABEL_RE.search(display)
    if license_url and label_match:
        label = label_match.group(0)
        html_text = html_text.replace(
            label,
            f'<a href="{esc(license_url)}" rel="license noopener" target="_blank">{esc(label)}</a>',
            1,
        )
    elif license_url:
        html_text += (
            f' <a href="{esc(license_url)}" rel="license noopener" target="_blank">license</a>'
        )
    if commons_url and "Wikimedia Commons" in display:
        html_text = html_text.replace(
            "Wikimedia Commons",
            f'<a href="{esc(commons_url)}" rel="noopener" target="_blank">Wikimedia Commons</a>',
            1,
        )
    elif commons_url:
        html_text += (
            f' <a href="{esc(commons_url)}" rel="noopener" target="_blank">Wikimedia Commons</a>'
        )
    return (
        '      <figcaption class="news-credit">'
        f"{html_text}</figcaption>\n"
    )


def news_sources_html(sources: list[str]) -> str:
    items = "".join(
        f'<li><a href="{esc(url)}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(url)}</a></li>'
        for url in sources
    )
    return (
        '    <section id="news-sources" class="news-sources" aria-labelledby="news-sources-h">\n'
        '      <h2 id="news-sources-h">Sources</h2>\n'
        '      <ul>\n'
        f"        {items}\n"
        "      </ul>\n"
        "    </section>\n"
    )


def news_outro_html(prefix: str = "../") -> str:
    """L&I Verify links in the same role as the blog post outro. No blog post URLs."""
    return f"""    <section id="news-outro" class="mt-8 mb-4 bg-charcoal border border-white/10 rounded-xl p-6 md:p-8" aria-labelledby="news-outro-h">
      <span class="text-secondary text-xs font-bold uppercase tracking-widest">Next steps</span>
      <h2 id="news-outro-h" class="text-xl font-black text-white tracking-tight mt-1 mb-3">Directory · ranking method · L&amp;I Verify</h2>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-4">This story is Board of Project Stewardship reporting — not a bid, schedule guarantee, or price list. Shortlist from a matching directory, read how rankings work, then re-verify every contract legal name on the official WA L&amp;I tool before deposits.</p>
      <ul class="space-y-2 text-sm text-slate-300 font-light">
        <li><a href="{prefix}directory.html" class="text-secondary hover:underline font-semibold">Directories</a></li>
        <li><a href="{prefix}how-we-rank.html" class="text-secondary hover:underline">How we rank</a> — published editorial method, not paid placement.</li>
        <li><a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> — official contractor license lookup.</li>
        <li><a href="{prefix}verify-contractor.html" class="text-secondary hover:underline">Board verify walkthrough</a> · <a href="{prefix}news.html" class="text-secondary hover:underline">News</a></li>
      </ul>
    </section>
"""


def news_place_label(story: dict) -> str:
    """County or city kicker. Drops a repeated city that copies the county."""
    city = str(story.get("city") or "").strip()
    county = str(story.get("county") or "").strip()
    if county and city and city.lower() == county.lower():
        return county
    if county:
        return county
    return city


def news_long_date(iso: str) -> str:
    try:
        day = datetime.strptime(iso, "%Y-%m-%d")
    except ValueError:
        return iso
    return f"{day.strftime('%A, %B')} {day.day}, {day.year}"


def news_story_href(story: dict, prefix: str) -> str:
    return f"{prefix}news/{story['out_name']}"


def news_related_html(related: list[dict] | None, prefix: str) -> str:
    items = []
    for story in (related or [])[:4]:
        place = news_place_label(story)
        kicker = f'<span class="news-kicker">{esc(place)}</span>' if place else ""
        items.append(
            "<li>"
            f'<a href="{esc(news_story_href(story, prefix))}">'
            f"{kicker}<span class=\"news-related-title\">{esc(story['title'])}</span>"
            f"</a>"
            f'<time datetime="{esc(story["date"])}">{esc(news_long_date(story["date"]))}</time>'
            "</li>"
        )
    if items:
        body = "<ul>\n        " + "\n        ".join(items) + "\n      </ul>"
    else:
        body = f'<p><a href="{prefix}news.html">All Board news</a></p>'
    return (
        '    <section id="news-related" class="news-related" aria-labelledby="news-related-h">\n'
        '      <h2 id="news-related-h">Related</h2>\n'
        f"      {body}\n"
        "    </section>\n"
    )


def news_card_media(story: dict, prefix: str, eager: bool = False) -> str:
    hero_rel = (story.get("hero") or "").lstrip("./")
    if not news_hero_ready(hero_rel):
        return ""
    above = " data-above-fold" if eager else ""
    place = news_photo_place(story)
    raw_alt = story.get("alt") or ""
    credited = bool((story.get("hero_credit") or "").strip())
    # Uncredited heroes are generated stills. The old Illustrative prefix is not the signal.
    illustrative = (not credited) and bool(raw_alt.strip())
    alt_text = polish_photo_alt(raw_alt, place, illustrative=illustrative)
    return (
        f'<img src="{prefix_asset(hero_rel, prefix)}" alt="{esc(alt_text)}" '
        f'width="1200" height="800"{above}>'
    )


def build_news_story_page(story: dict, news_names: set[str] | None = None, related: list[dict] | None = None) -> str:
    """One news story in a readable column. Another Story callout matches posts."""
    hero_rel = (story.get("hero") or "").lstrip("./")
    photo_place = news_photo_place(story)
    _PHOTO_CTX["place"] = photo_place
    _PHOTO_CTX["topic"] = "news"
    # Body text is escaped before Markdown links are parsed, so a raw &
    # in a URL is already &amp; when the href is escaped again. Unescape
    # the href first so news links publish as a single &amp;.
    article_html = rewrite_post_root_hrefs(
        md_to_html(
            story.get("body_md") or "",
            link_unescape=True,
            balanced_url_parens=True,
        ),
        news_names or set(),
    )
    canon = f"{BASE_URL}news/{story['out_name']}"
    place = news_place_label(story)
    kicker = f'<p class="news-kicker">{esc(place)}</p>\n' if place else ""
    when = news_long_date(story["date"])
    hero_html = ""
    image_obj = None
    if news_hero_ready(hero_rel):
        src = prefix_asset(hero_rel, "../")
        raw_alt = story.get("alt") or ""
        credited = bool((story.get("hero_credit") or "").strip())
        illustrative = (not credited) and bool(raw_alt.strip())
        alt_text = polish_photo_alt(raw_alt, photo_place, illustrative=illustrative, topic="")
        caption = polish_photo_caption(raw_alt, photo_place)
        credit_html = news_hero_credit_html(story.get("hero_credit") or "")
        if credit_html:
            credit_html = credit_html.replace(
                '<figcaption class="news-credit">',
                f'<figcaption class="news-credit">{esc(caption)} ',
                1,
            )
        else:
            credit_html = f'      <figcaption>{esc(caption)}</figcaption>\n'
        hero_html = (
            '    <figure class="news-figure">\n'
            f'      <img src="{src}" alt="{esc(alt_text)}" width="1200" height="800" loading="eager">\n'
            f"{credit_html}"
            "    </figure>\n"
        )
        image_obj = {
            "@type": "ImageObject",
            "url": resolve_og_image(hero_rel),
            "width": 1600,
            "height": 1200,
        }
    article = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": story["title"],
        "datePublished": iso_datetime(story["date"]),
        "description": story["description"],
        "author": {
            "@type": "Organization",
            "name": "Board of Project Stewardship",
            "@id": "https://boardofprojectstewardship.com/#organization",
        },
        "publisher": {
            "@type": "Organization",
            "name": "Board of Project Stewardship",
            "@id": "https://boardofprojectstewardship.com/#organization",
        },
        "mainEntityOfPage": canon,
        "citation": list(story.get("sources") or []),
        "isPartOf": {"@id": f"{BASE_URL}news.html#collection"},
    }
    if image_obj:
        article["image"] = image_obj
    dateline = f' <span class="news-dateline">{esc(place)}</span>' if place else ""
    body = f"""  <article class="news-article">
    <nav aria-label="Breadcrumb" class="news-crumbs">
      <ol>
        <li><a href="../">Home</a></li>
        <li aria-hidden="true">/</li>
        <li><a href="../news.html">News</a></li>
        <li aria-hidden="true">/</li>
        <li aria-current="page">{esc(story['title'])}</li>
      </ol>
    </nav>
    <header class="news-article-top">
      {kicker}<h1 class="news-headline">{esc(story['title'])}</h1>
      <p class="news-dek">{esc(story['description'])}</p>
      <p class="news-byline">By {esc(AUTHOR)}{dateline} <time datetime="{esc(story['date'])}">{esc(when)}</time></p>
    </header>
{hero_html}    <div class="news-body prose-board">
{article_html}
    </div>
{news_sources_html(story.get("sources") or [])}{news_related_html(related, "../")}{news_outro_html("../")}
  </article>"""
    rss_link = (
        '  <link rel="alternate" type="application/rss+xml" '
        f'title="Board of Project Stewardship News" href="{SITE_ORIGIN}/news/rss.xml">\n'
    )
    return page_shell(
        f"{story['title']} | Board of Project Stewardship",
        story["description"] or story["title"],
        "news",
        body,
        [article],
        prefix="../",
        canonical=canon,
        og_image=hero_rel or None,
        og_type="article",
        og_image_alt=alt_text if news_hero_ready(hero_rel) else (story.get("alt") or ""),
        extra_head=rss_link,
        breadcrumbs=[
            ("Home", BASE_URL),
            ("News", f"{BASE_URL}news.html"),
            (story["title"], canon),
        ],
    )


def build_news_index(stories: list[dict]) -> str:
    if stories:
        mast_iso = stories[0]["date"]
    else:
        mast_iso = datetime.now().strftime("%Y-%m-%d")
    mast_label = news_long_date(mast_iso)
    lead_html = ""
    grid_html = ""
    latest_items = []
    if not stories:
        lead_html = '<p class="news-empty">First stories coming soon</p>'
    else:
        lead = stories[0]
        place = news_place_label(lead)
        kicker = f'<p class="news-kicker">{esc(place)}</p>' if place else ""
        media = news_card_media(lead, "./", eager=True)
        figure = f'<a class="news-lead-media" href="./news/{esc(lead["out_name"])}">{media}</a>' if media else ""
        lead_html = f"""      <article class="news-lead">
        {figure}
        <div class="news-lead-copy">
          {kicker}
          <h2 class="news-lead-title"><a href="./news/{esc(lead['out_name'])}">{esc(lead['title'])}</a></h2>
          <p class="news-dek">{esc(lead['description'])}</p>
          <p class="news-byline">By {esc(AUTHOR)} <time datetime="{esc(lead['date'])}">{esc(news_long_date(lead['date']))}</time></p>
        </div>
      </article>"""
        cards = []
        for story in stories[1:5]:
            place = news_place_label(story)
            kicker = f'<p class="news-kicker">{esc(place)}</p>' if place else ""
            media = news_card_media(story, "./")
            figure = f'<a class="news-card-media" href="./news/{esc(story["out_name"])}">{media}</a>' if media else ""
            cards.append(
                f"""        <article class="news-card">
          {figure}
          <div>
            {kicker}
            <h2><a href="./news/{esc(story['out_name'])}">{esc(story['title'])}</a></h2>
            <p>{esc(story['description'])}</p>
            <time datetime="{esc(story['date'])}">{esc(news_long_date(story['date']))}</time>
          </div>
        </article>"""
            )
        if cards:
            grid_html = '      <div class="news-grid">\n' + "\n".join(cards) + "\n      </div>"
        for story in stories:
            place = news_place_label(story)
            kicker = f'<span class="news-kicker">{esc(place)}</span>' if place else ""
            latest_items.append(
                "<li>"
                f'<time datetime="{esc(story["date"])}">{esc(news_long_date(story["date"]))}</time>'
                f'<a href="./news/{esc(story["out_name"])}">{kicker}<span>{esc(story["title"])}</span></a>'
                "</li>"
            )
    latest_html = ""
    if latest_items:
        latest_html = (
            '      <aside class="news-latest" aria-labelledby="news-latest-h">\n'
            '        <h2 id="news-latest-h">Latest</h2>\n'
            "        <ol>\n          " + "\n          ".join(latest_items) + "\n        </ol>\n"
            "      </aside>"
        )
    collection_items = [
        {
            "@type": "ListItem",
            "position": i,
            "url": f"{BASE_URL}news/{story['out_name']}",
            "name": story["title"],
        }
        for i, story in enumerate(stories, 1)
    ]
    ld = [{
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "@id": f"{BASE_URL}news.html#collection",
        "name": "Board of Project Stewardship News",
        "url": f"{BASE_URL}news.html",
        "description": "Local construction news from the Board of Project Stewardship for King County, Snohomish County, and Seattle.",
        "isPartOf": {"@id": "https://boardofprojectstewardship.com/#website"},
        "publisher": {
            "@type": "Organization",
            "name": "Board of Project Stewardship",
            "@id": "https://boardofprojectstewardship.com/#organization",
        },
        "mainEntity": {
            "@type": "ItemList",
            "name": "Board news stories",
            "numberOfItems": len(collection_items),
            "itemListElement": collection_items,
        },
    }]
    banner = (
        '<img class="news-masthead-banner" src="/assets/images/art/news-masthead-16x9.webp" '
        'alt="Puget Sound homes under renovation on an overcast day" '
        'width="1344" height="752" decoding="async" data-above-fold '
        'sizes="(max-width: 1152px) 100vw, 1152px">'
    )
    body = f"""  <header class="news-masthead">
    {banner}
    <p class="news-masthead-date"><time datetime="{esc(mast_iso)}">{esc(mast_label)}</time></p>
    <h1>News</h1>
    <p class="news-masthead-dek">Reported notes for King County, Snohomish County, and Seattle. Separate from the project guides on the blog.</p>
  </header>
  <div class="news-front">
    <div class="news-front-main">
{lead_html}
{grid_html}
    </div>
{latest_html}
  </div>"""
    rss_link = (
        '  <link rel="alternate" type="application/rss+xml" '
        f'title="Board of Project Stewardship News" href="{SITE_ORIGIN}/news/rss.xml">\n'
    )
    return page_shell(
        "News | Board of Project Stewardship",
        "Local construction news from the Board of Project Stewardship for King County, Snohomish County, and Seattle.",
        "news",
        body,
        ld,
        canonical=f"{BASE_URL}news.html",
        extra_head=rss_link,
        breadcrumbs=[("Home", BASE_URL), ("News", f"{BASE_URL}news.html")],
    )


def write_news_rss(stories: list[dict]) -> None:
    news_dir = SITE_DIR / "news"
    news_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for story in stories:
        link = f"{BASE_URL}news/{story['out_name']}"
        items.append(
            "    <item>\n"
            f"      <title>{esc(story['title'])}</title>\n"
            f"      <link>{link}</link>\n"
            f"      <guid>{link}</guid>\n"
            f"      <pubDate>{rss_pubdate(story['date'])}</pubDate>\n"
            f"      <description>{esc(story['description'])}</description>\n"
            "    </item>"
        )
    body = ("\n".join(items) + "\n") if items else ""
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n'
        "  <channel>\n"
        "    <title>Board of Project Stewardship News</title>\n"
        f"    <link>{BASE_URL}news.html</link>\n"
        "    <description>Local construction news from the Board of Project Stewardship for King County, Snohomish County, and Seattle.</description>\n"
        "    <language>en-us</language>\n"
        + body
        + "  </channel>\n</rss>\n"
    )
    (news_dir / "rss.xml").write_text(xml, encoding="utf-8")


def _git_head_text(rel: str) -> str:
    try:
        return subprocess.check_output(
            ["git", "show", f"HEAD:{rel}"],
            cwd=SITE_DIR,
            stderr=subprocess.DEVNULL,
        ).decode("utf-8")
    except (subprocess.CalledProcessError, OSError):
        return ""


def _img_alt_by_src(html: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for match in re.finditer(r"<img\b[^>]*>", html):
        tag = match.group(0)
        src = re.search(r'\bsrc="([^"]+)"', tag)
        alt = re.search(r'\balt="([^"]*)"', tag)
        if src and alt:
            found[src.group(1)] = alt.group(1)
    return found


def _figcaption_by_src(html: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for match in re.finditer(r"<figure\b[^>]*>.*?</figure>", html, flags=re.S):
        block = match.group(0)
        src = re.search(r'\bsrc="([^"]+)"', block)
        cap = re.search(r"<figcaption\b[^>]*>.*?</figcaption>", block, flags=re.S)
        if src and cap:
            found[src.group(1)] = cap.group(0)
    return found


def preserve_news_body_wording(rel: str, generated: str) -> str:
    """Keep published news sentences. Regen may change alt text and figcaptions only."""
    published = _git_head_text(rel)
    if not published or rel in os.environ.get("BOPS_REFRESH_NEWS", "").split(","):
        return generated
    alts = _img_alt_by_src(generated)
    captions = _figcaption_by_src(generated)

    def repl_img(match: re.Match) -> str:
        tag = match.group(0)
        src = re.search(r'\bsrc="([^"]+)"', tag)
        if not src or src.group(1) not in alts or 'alt="' not in tag:
            return tag
        return re.sub(r'\balt="[^"]*"', f'alt="{alts[src.group(1)]}"', tag, count=1)

    merged = re.sub(r"<img\b[^>]*>", repl_img, published)

    def repl_figure(match: re.Match) -> str:
        block = match.group(0)
        src = re.search(r'\bsrc="([^"]+)"', block)
        if not src or src.group(1) not in captions:
            return block
        new_cap = captions[src.group(1)]
        old = re.search(r"<figcaption\b[^>]*>.*?</figcaption>", block, flags=re.S)
        if old:
            return block[: old.start()] + new_cap + block[old.end() :]
        return block.replace("</figure>", new_cap + "</figure>", 1)

    merged = re.sub(r"<figure\b[^>]*>.*?</figure>", repl_figure, merged, flags=re.S)
    for prop in ("og:image:alt", "twitter:image:alt"):
        new_tag = re.search(
            rf'<meta\b[^>]*(?:property|name)="{re.escape(prop)}"[^>]*>',
            generated,
        )
        if not new_tag:
            continue
        content = re.search(r'\bcontent="([^"]*)"', new_tag.group(0))
        if not content:
            continue
        merged = re.sub(
            rf'(<meta\b[^>]*(?:property|name)="{re.escape(prop)}"[^>]*\bcontent=")[^"]*(")',
            rf"\1{content.group(1)}\2",
            merged,
            count=1,
        )
    return merged


def apply_page_enhancements(dest: Path) -> None:
    """Swap [[ap:...]] placeholders for interactive blocks (tools/award_posts_enhance.py)."""
    try:
        import sys as _sys
        _sys.path.insert(0, str(SITE_DIR / "tools"))
        import award_posts_enhance  # type: ignore
    except Exception:
        return
    award_posts_enhance.enhance_file(dest)


def refresh_news_pages(stories: list[dict]) -> None:
    """Write news/<slug>.html, news.html, and news/rss.xml. Never touches the blog."""
    news_dir = SITE_DIR / "news"
    news_dir.mkdir(parents=True, exist_ok=True)
    expected = {story["out_name"] for story in stories}
    for old in sorted(news_dir.glob("*.html")):
        if old.name not in expected:
            old.unlink()
    for story in stories:
        rel = f"news/{story['out_name']}"
        generated = build_news_story_page(
            story, expected, [item for item in stories if item["slug"] != story["slug"]]
        )
        (news_dir / story["out_name"]).write_text(
            preserve_news_body_wording(rel, generated),
            encoding="utf-8",
        )
        apply_page_enhancements(news_dir / story["out_name"])
    generated_index = build_news_index(stories)
    published_index = _git_head_text("news.html")
    has_new_story = any(story["out_name"] not in published_index for story in stories)
    (SITE_DIR / "news.html").write_text(
        generated_index if has_new_story else preserve_news_body_wording("news.html", generated_index),
        encoding="utf-8",
    )
    write_news_rss(stories)


def iter_news_identities(root: Path) -> list[dict]:
    news_dir = root / "news"
    if not news_dir.is_dir():
        return []
    found = []
    for path in sorted(news_dir.glob("*.md")):
        if path.name.startswith("_"):
            continue
        item = inspect_news_file(path)
        if item.get("slug"):
            found.append(item)
    return found


def iter_post_identities(root: Path) -> list[dict]:
    """Blog post slug and public path. Reads posts.json, then posts/*.md. Not news."""
    posts_json = root / "posts.json"
    if posts_json.is_file():
        try:
            data = json.loads(posts_json.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            data = None
        if isinstance(data, list):
            found = []
            for item in data:
                if not isinstance(item, dict) or not item.get("slug"):
                    continue
                path = str(item.get("path") or "")
                name = path.split("/")[-1]
                found.append({
                    "slug": str(item["slug"]),
                    "url_path": f"posts/{name}" if name else "",
                })
            if found:
                return found
    posts_dir = root / "posts"
    if not posts_dir.is_dir():
        return []
    found = []
    for path in sorted(posts_dir.glob("*.md")):
        if path.name.startswith("_"):
            continue
        meta, _body = parse_frontmatter(path.read_text(encoding="utf-8"))
        slug = str(meta.get("slug") or "").strip()
        if not slug:
            continue
        found.append({"slug": slug, "url_path": f"posts/{path.stem}.html"})
    return found


def news_blog_overlap(root: Path) -> list[str]:
    """Slugs or story URLs that show up on both the news side and the blog side."""
    messages: list[str] = []
    news = iter_news_identities(root)
    posts = iter_post_identities(root)
    news_slugs = {item["slug"] for item in news}
    post_slugs = {item["slug"] for item in posts}
    for slug in sorted(news_slugs & post_slugs):
        messages.append(f"slug {slug} is in both news and the blog")
    news_paths = {f"news/{item['out_name']}" for item in news if item.get("out_name")}
    post_paths = {item["url_path"] for item in posts if item.get("url_path")}
    for rel in sorted(news_paths & post_paths):
        messages.append(f"URL {rel} is in both news and the blog")
    blog_parts: list[str] = []
    for rel in ("blog.html", "posts.json", "blog/rss.xml"):
        path = root / rel
        if path.is_file():
            blog_parts.append(path.read_text(encoding="utf-8", errors="ignore"))
    posts_dir = root / "posts"
    if posts_dir.is_dir():
        for path in sorted(posts_dir.glob("*.html")):
            blog_parts.append(path.read_text(encoding="utf-8", errors="ignore"))
    blog_blob = "\n".join(blog_parts)
    news_parts: list[str] = []
    for rel in ("news.html", "news/rss.xml"):
        path = root / rel
        if path.is_file():
            news_parts.append(path.read_text(encoding="utf-8", errors="ignore"))
    news_dir = root / "news"
    if news_dir.is_dir():
        for path in sorted(news_dir.glob("*.html")):
            news_parts.append(path.read_text(encoding="utf-8", errors="ignore"))
    news_blob = "\n".join(news_parts)
    for rel in sorted(news_paths):
        if rel in blog_blob or f"https://boardofprojectstewardship.com/{rel}" in blog_blob:
            messages.append(f"{rel} appears in the blog index, blog feed, or a post")
    for rel in sorted(post_paths):
        if rel in news_blob or f"https://boardofprojectstewardship.com/{rel}" in news_blob:
            messages.append(f"{rel} appears on a news page or in the news feed")
    return messages


def load_posts() -> list[dict]:
    posts_dir = SITE_DIR / "posts"
    posts = []
    for path in sorted(posts_dir.glob("*.md")):
        if path.name.startswith("_"):
            continue
        meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
        if not meta.get("title") or not meta.get("date") or not meta.get("slug"):
            continue
        slug = meta["slug"]
        date = meta["date"]
        out_name = f"{date}-{slug}.html"
        posts.append({
            "title": meta["title"],
            "date": date,
            "description": meta.get("description", ""),
            "category": meta.get("category", "Guides"),
            "slug": slug,
            "body_md": body,
            "out_name": out_name,
            "source": path.name,
        })
    posts.sort(key=lambda p: p["date"], reverse=True)
    return posts


def build_blog_index(posts: list[dict]) -> str:
    featured_rel, featured_alt = DIR_HERO_IMAGES.get("blog", (None, ""))
    hero_img = featured_rel if featured_rel and asset_exists(featured_rel) else None
    featured_slug = posts[0]["slug"] if posts else ""
    cards = []
    for p in posts:
        # Skip featured post in the grid so it is not listed twice
        if featured_slug and p["slug"] == featured_slug:
            continue
        cards.append(
            f"""        <article class="bg-charcoal border border-white/5 hover:border-primary/30 p-6 rounded-xl card-hover" data-category="{esc(p['category'])}" data-slug="{esc(p['slug'])}">
          <div class="text-[11px] uppercase tracking-widest text-secondary font-bold mb-2">{esc(p['category'])} · {esc(p['date'])}</div>
          <h2 class="text-xl font-bold text-white mb-2"><a href="./posts/{esc(p['out_name'])}" class="hover:text-secondary transition">{esc(p['title'])}</a></h2>
          <p class="text-sm text-slate-400 font-light leading-relaxed mb-4">{esc(p['description'])}</p>
          <p class="text-xs text-slate-400">By {AUTHOR}</p>
        </article>"""
        )
    featured_block = ""
    if posts:
        top = posts[0]
        # Featured card must not reuse the blog chrome hero (same viewport).
        card_img = resolve_post_hero(top)
        if card_img and hero_img and card_img == hero_img:
            for alt_name in (
                f"assets/images/posts/{top.get('date','')}-edmonds-siding-2.webp",
                f"assets/images/posts/{top.get('date','')}-edmonds-siding-3.webp",
                "assets/images/hubs/hub-edmonds-1.webp",
                "assets/images/home-hero.webp",
            ):
                if asset_exists(alt_name) and alt_name != hero_img:
                    card_img = alt_name
                    break
        card_place = photo_place_for_slug(top.get("slug") or "")
        card_topic = photo_topic_for_slug(top.get("slug") or "")
        pin = load_post_hero_pins().get(top.get("slug") or "")
        card_raw = str(pin.get("alt") or "").strip() if isinstance(pin, dict) else ""
        if not card_raw:
            first = first_markdown_image(top.get("body_md") or "")
            card_raw = first[0] if first else card_topic
        card_alt = polish_photo_alt(card_raw, card_place, illustrative=True, topic=card_topic) if card_img else ""
        card_caption = polish_photo_caption(card_raw, card_place, topic=card_topic) if card_img else ""
        thumb = ""
        if card_img:
            thumb = (
                f'<figure class="mb-5 overflow-hidden rounded-lg border border-white/10">'
                f'<img src="{prefix_asset(card_img)}" alt="{esc(card_alt)}" '
                f'class="w-full h-48 sm:h-64 object-cover" width="1600" height="686" loading="eager">'
                f'<figcaption class="px-3 py-2 text-xs text-slate-400 font-light">{esc(card_caption)}</figcaption></figure>'
            )
        featured_block = f"""    <section class="mb-10 bg-charcoal border border-secondary/25 rounded-xl p-6 md:p-8">
      <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-3">Featured</p>
      {thumb}
      <div class="text-[11px] uppercase tracking-widest text-secondary font-bold mb-2">{esc(top['category'])} · {esc(top['date'])}</div>
      <h2 class="text-2xl sm:text-3xl font-black text-white mb-3"><a href="./posts/{esc(top['out_name'])}" class="hover:text-secondary transition">{esc(top['title'])}</a></h2>
      <p class="text-slate-400 font-light leading-relaxed max-w-3xl">{esc(top['description'])}</p>
    </section>
"""
    body = f"""{hero(
        f"Guides &amp; local insights · {YEAR}",
        f'Project Stewardship Blog<span class="block mt-2 text-transparent bg-clip-text bg-gradient-to-r from-secondary via-white to-secondary">{GEO_KICKER_HTML}</span>',
        "Practical hiring, permitting, and remodel guidance from Board of Project Stewardship Editorial.",
        ["Local SEO guides", "Hiring checklists", "Permit basics"],
        image_rel=hero_img,
        image_alt=featured_alt or "",
    )}
  <div class="max-w-6xl mx-auto px-4 -mt-14 relative z-20 pb-24">
{featured_block}    <div class="flex flex-col sm:flex-row sm:items-center gap-3 mb-6">
      <div id="blog-tags" class="flex flex-wrap gap-2"></div>
      <div class="sm:ml-auto flex items-center gap-3 w-full sm:w-auto">
        <label for="blog-search" class="sr-only">Search posts</label>
        <input id="blog-search" type="search" placeholder="Search guides…" class="w-full sm:w-64 bg-black/40 border border-white/15 rounded px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-secondary focus:border-secondary">
        <span id="blog-count" class="text-xs text-slate-400 whitespace-nowrap"></span>
      </div>
    </div>
    <p id="blog-feed-status" class="text-xs text-slate-400 mb-4"></p>
    <div id="blog-grid" class="grid gap-4 mb-6" data-exclude-slug="{esc(featured_slug)}">
{chr(10).join(cards) if cards else '<p class="text-slate-400">No posts yet.</p>'}
    </div>
    <p id="blog-empty" class="hidden text-slate-400 text-sm">No posts match your filters.</p>
    <p class="text-sm text-slate-400 mt-8">Have a local guide to share? <a href="./write.html" class="text-secondary hover:underline">Contribute</a>.</p>
  </div>"""
    collection_items = [
        {
            "@type": "ListItem",
            "position": i,
            "url": f"{BASE_URL}posts/{p['out_name']}",
            "name": p["title"],
        }
        for i, p in enumerate(posts, 1)
    ]
    ld = [{
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "@id": f"{BASE_URL}blog.html#collection",
        "name": "Board of Project Stewardship Blog",
        "url": f"{BASE_URL}blog.html",
        "description": "Local remodel, addition, and hiring guides for the Pacific Northwest — King County, Snohomish County, and Seattle.",
        "isPartOf": {"@id": "https://boardofprojectstewardship.com/#website"},
        "mainEntity": {
            "@type": "ItemList",
            "name": "Board blog posts",
            "numberOfItems": len(collection_items),
            "itemListElement": collection_items,
        },
    }]
    return page_shell(
        "Blog | Board of Project Stewardship",
        "Local remodel, addition, and hiring guides for the Pacific Northwest — King County, Snohomish County, and Seattle.",
        "blog",
        body,
        ld,
        canonical=f"{BASE_URL}blog.html",
        og_image=hero_img,
        extra_scripts='  <script src="./blog.js" defer></script>\n',
        breadcrumbs=[("Home", BASE_URL), ("Blog", f"{BASE_URL}blog.html")],
    )


def _asset_md5(rel: str) -> str | None:
    path = SITE_DIR / rel.lstrip("./")
    if not path.is_file():
        return None
    return hashlib.md5(path.read_bytes()).hexdigest()


def _strip_leading_hero_figure(article_html: str, hero_rel: str | None) -> str:
    """Drop the first body figure when it repeats the resolved hero (path or bytes)."""
    if not hero_rel:
        return article_html
    match = re.search(r'<figure class="post-figure">.*?</figure>', article_html, flags=re.S)
    if not match:
        return article_html
    src_m = re.search(r'\bsrc="([^"]+)"', match.group(0))
    if not src_m:
        return article_html
    rel = src_m.group(1)
    if rel.startswith("../"):
        rel = rel[3:]
    rel = rel.lstrip("./")
    hero = hero_rel.lstrip("./")
    same = rel == hero
    if not same:
        hero_md5 = _asset_md5(hero)
        body_md5 = _asset_md5(rel)
        same = bool(hero_md5 and body_md5 and hero_md5 == body_md5)
    if not same:
        return article_html
    return article_html[: match.start()] + article_html[match.end() :]


# Document titles that would otherwise clamp to the same string.
# The Bothell heat-pump guide keeps its city in the tab title. The headline
# uses the same words, with a comma in "Bothell, WA" so the city is not dropped.
POST_SEO_TITLES = {
    "bathroom-remodel-lake-forest-park": "Lake Forest Park Bath Guide",
    "bathroom-remodel-lake-forest-park-wa": "LFP Bath iWorQ Permit Guide",
    "second-story-vs-teardown-edmonds": "Second Story vs Teardown",
    "heat-pump-installation-bothell-wa": (
        "Heat Pump Installation Bothell, WA — Mechanical Permit, "
        "L&I Electrical Permit & Where the Outdoor Unit Can Go"
    ),
}


def build_post_page(post: dict, posts: list[dict] | None = None) -> str:
    place = photo_place_for_slug(post.get("slug") or "")
    topic = photo_topic_for_slug(post.get("slug") or "")
    _PHOTO_CTX["place"] = place
    _PHOTO_CTX["topic"] = topic
    hero_rel = resolve_post_hero(post)
    article_html = _strip_leading_hero_figure(
        rewrite_post_root_hrefs(md_to_html(post["body_md"])),
        hero_rel,
    )
    canon = f"{BASE_URL}posts/{post['out_name']}"
    og_abs = resolve_og_image(hero_rel)
    image_obj = {
        "@type": "ImageObject",
        "url": og_abs,
        "width": 1600,
        "height": 900,
    }
    ld = [{
        "@context": "https://schema.org",
        "@type": ["BlogPosting", "Article"],
        "headline": post["title"],
        "datePublished": iso_datetime(post["date"]),
        "dateModified": stored_lastmod(f"posts/{post['out_name']}"),
        "description": post["description"],
        "author": {"@id": "https://boardofprojectstewardship.com/#organization"},
        "publisher": {"@id": "https://boardofprojectstewardship.com/#organization"},
        "image": image_obj,
        "mainEntityOfPage": canon,
    }]
    pin = load_post_hero_pins().get(post.get("slug", ""))
    custom_alt = ""
    if isinstance(pin, dict):
        custom_alt = str(pin.get("alt") or "").strip()
    if not custom_alt:
        first = first_markdown_image(post.get("body_md") or "")
        if first:
            custom_alt = first[0]
    hero_alt_text = polish_photo_alt(
        custom_alt,
        place,
        illustrative=True,
        topic=topic,
    )
    hero_caption = polish_photo_caption(custom_alt or hero_alt_text, place, topic=topic)
    hero_html = ""
    if hero_rel and asset_exists(hero_rel):
        src = prefix_asset(hero_rel, "../")
        hero_html = (
            f'    <figure class="mb-8 overflow-hidden rounded-xl border border-white/10">\n'
            f'      <img src="{src}" alt="{esc(hero_alt_text)}" class="w-full h-52 sm:h-72 object-cover" '
            f'width="1600" height="900" loading="eager">\n'
            f'      <figcaption class="px-4 py-2 text-xs text-slate-400 font-light">{esc(hero_caption)}</figcaption>\n'
            f'    </figure>\n'
        )
    body = f"""  <div class="max-w-3xl mx-auto px-4 py-16 relative z-20">
    <nav aria-label="Breadcrumb" class="text-xs text-slate-400 mb-6">
      <ol class="flex flex-wrap items-center gap-2">
        <li><a href="../" class="hover:text-secondary">Home</a></li>
        <li aria-hidden="true" class="text-slate-400">/</li>
        <li><a href="../blog.html" class="hover:text-secondary">Blog</a></li>
        <li aria-hidden="true" class="text-slate-400">/</li>
        <li class="text-slate-400" aria-current="page">{esc(post['title'])}</li>
      </ol>
    </nav>
{hero_html}    <div class="text-[11px] uppercase tracking-widest text-secondary font-bold mb-3">{esc(post['category'])} · {esc(post['date'])}</div>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-4">{esc(post['title'])}</h1>
    <p class="text-sm text-slate-400 mb-10">By {AUTHOR}</p>
    <div class="prose-board">
{article_html}
    </div>
{post_outro_html(post, prefix="../", posts=posts)}
  </div>"""
    document_title = POST_SEO_TITLES.get(post.get("slug") or "", "") or post["title"]
    return page_shell(
        f"{document_title} | Board of Project Stewardship",
        post["description"] or post["title"],
        "post",
        body,
        ld,
        prefix="../",
        canonical=canon,
        og_image=hero_rel,
        og_type="article",
        og_image_alt=hero_alt_text,
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Blog", f"{BASE_URL}blog.html"),
            (post["title"], canon),
        ],
    )


# Hand-polished post HTML may include this marker. Regenerating from markdown
# that still points at CloudFront would replace repo assets/ paths in the live page.
POLISHED_POST_MARKER = "<!-- board-post-polished -->"


def post_html_should_be_preserved(existing: str, regenerated: str) -> bool:
    """True when writing regenerated HTML would drop polished markup or repo assets."""
    if existing == regenerated:
        return False
    if POLISHED_POST_MARKER in existing:
        return True
    regenerated_cdn = "cloudfront.net" in regenerated.lower()
    existing_cdn = "cloudfront.net" in existing.lower()
    existing_repo_asset = "../assets/" in existing or "./assets/" in existing
    if regenerated_cdn and not existing_cdn and existing_repo_asset:
        return True
    return False


def refresh_post_html(posts: list[dict]) -> None:
    """Rewrite post HTML from markdown, keeping polished pages and local asset HTML.

    Markdown media must use repo ``assets/...`` paths. A CloudFront URL in
    markdown makes ``build_post_page`` emit that URL and would overwrite a
    polished page that already references ``../assets/...``.
    """
    posts_dir = SITE_DIR / "posts"
    expected = {p["out_name"] for p in posts}
    for old in sorted(posts_dir.glob("*.html")):
        if old.name in expected:
            continue
        text = old.read_text(encoding="utf-8")
        if POLISHED_POST_MARKER in text:
            print(f"  keep polished post HTML outside current markdown set: {old.name}")
            continue
        old.unlink()
    for post in posts:
        dest = posts_dir / post["out_name"]
        regenerated = build_post_page(post, posts)
        if dest.is_file():
            existing = dest.read_text(encoding="utf-8")
            if post_html_should_be_preserved(existing, regenerated):
                patched = replace_published_descriptions(existing, post["description"] or post["title"])
                if patched != existing:
                    dest.write_text(patched, encoding="utf-8")
                print(
                    f"  keep post HTML {dest.name}: regenerate would replace "
                    "repo asset paths or polished markup"
                )
                continue
        dest.write_text(regenerated, encoding="utf-8")
        apply_page_enhancements(dest)


def write_readme(posts: list[dict]) -> None:
    trade_lines = "\n".join(
        f"| `{slug}.html` | {title} directory |" for slug, title, _, _ in TRADES
    )
    post_lines = "\n".join(
        f"| `posts/{p['out_name']}` | {p['title']} |" for p in posts
    )
    text = f"""# The Board of Project Stewardship

Independent Board site for local construction integrity across the **Pacific Northwest** — **King County**, **Snohomish County**, and **Seattle** — with editorial directories for **home additions**, **custom homes**, **Edmonds custom homes (Top 30)**, **kitchen**, **bathroom**, **commercial**, **spec homes**, and **trade** contractors. Edmonds remains a city hub, not the Board’s sole geography. Homepage is About / standards; rankings live on dedicated directory pages.

## Live site

**https://boardofprojectstewardship.com/**

Custom domain on GitHub Pages (apex). Relative nav links stay relative so the site works on both the domain and preview hosts.

## Public URLs

Base: `{BASE_URL}`

| Path | Page |
|------|------|
| `index.html` | About — Board mission & standards. Homepage opens with the concept tool. |
| `privacy.html` | Privacy for uploads, addresses, and leads |
| `additions.html` | Top 30 home addition contractors |
| `custom-homes.html` | Custom home builders (PPG #1 + ranks 2–15) |
| `edmonds-custom-homes.html` | Edmonds Custom Homes Top 30 (filters, permit guide, tools) |
| `kitchen.html` | Kitchen remodel rankings (PPG #1 + ranks 2–15) |
| `bathrooms.html` | Bathroom remodel rankings (PPG #1 + ranks 2–15) |
| `restoration.html` | Water, fire, and mold damage restoration (DK Production #1) |
| `commercial.html` | Commercial GC / TI rankings (ranks 1–15) |
| `spec-homes.html` | Spec / production home builders (ranks 1–14) |
| `trades.html` | Trade contractor hub |
{trade_lines}
| `blog.html` | Blog index |
| `news.html` | News index (separate from the blog) |
| `good-steward.html` | Good Steward hub |
| `build-walkthrough.html` | Build Walkthrough landing |
| `plan-walkthrough/` | Plan to 3D walkthrough |
| `pascal-editor.html` | Pascal Editor remodel sketch walkthrough |
| `site-visit.html` | Site Visit & Discovery landing |
| `pm-dashboard.html` | PM Execution Dashboard landing |
| `energy-credit.html` | WSEC-R energy credits landing |
| `another-story.html` | Another Story Board feature |
| `locations.html` | Locations hub (live place pages) |
| `stamp-of-trust/` | Stamp of Trust credential |
| `blog/rss.xml` | Blog RSS feed |
| `news/rss.xml` | News RSS feed |
| `404.html` | Branded Board 404 |
{post_lines}
| `POSTING.md` | Publishing agent workflow (ops) |
| `generate_site.py` | Site generator |
| `docs/AGENT-INTAKE.md` | Multi-agent intake contract (ops; Steward publishes) |

## Current #1 (additions / custom homes / Edmonds custom homes / kitchen / bathrooms)

**Pacific Pro Group** (Edmonds, WA)

- Local Edmonds presence and remodel / additions focus
- Verified public review aggregate: **Trustindex aggregate 4.9★ · 190 reviews (as of Sept 2026; re-check live)** via [Trustindex](https://www.trustindex.io/reviews/pacificprogroup.com)
- Website: https://pacificprogroup.com/ · Phone: (206) 446-5656
- Process PDF: https://pacificprogroup.com/wp-content/uploads/2025/12/Pacific-Pro-Group-Process.pdf

## Generate

```bash
cd bops-site
python3 generate_site.py
```

Sources: `data/research/top30-addition-contractors.md`, `data/research/bops-research-kitchen-bath.md`, `data/research/bops-research-custom-commercial-spec.md`, `data/research/bops-research-edmonds-custom.md`, `data/research/bops-research-trades.md`, `posts/*.md`, and `news/*.md`. News stories stay out of the blog.

## Agent intake

Local agents drop draft packets in `intake/inbox/submission-id/`. Steward is the only publisher. Dry-run does not write posts or indexes:

```bash
python3 tools/board_intake.py validate intake/inbox/submission-id
python3 tools/board_intake.py publish intake/inbox/submission-id --dry-run
```

`publish --apply` is a deliberate Steward action. CI must not pass `--apply`. The only morning schedule is the existing 10:00 AM PT routine, which calls `python3 tools/board_intake.py morning --apply` after Steward review. This repository does not add a second cron. Contract: `docs/AGENT-INTAKE.md`.

## Notes

- New content photos use the file name `yyyy-mm-dd-<city>-<topic>-N.webp` (lowercase city and topic, N starting at 1). Do not rename a photo that is already published.
- Always re-verify WA contractor status at [L&I Verify](https://secure.lni.wa.gov/verify/) before hiring.
- Listing ≠ endorsement of quality; get written contracts, insurance proof, and references.
- Public pages are authored as **{AUTHOR}**.

## Tech

Multi-page static site. Tailwind CDN + Font Awesome. Relative links for GitHub Pages. JSON-LD `ItemList`, `FAQPage`, `BreadcrumbList`, and blog `Article` where applicable. Tailwind CDN is known render-blocking debt (full self-host Tailwind purge skipped this wave — too large / visual-break risk across 80+ pages; kept CDN + dns-prefetch).

## HTTPS / custom domain (ops — not a generator fix)

Custom-domain HTTPS is still blocked by a **certificate hostname mismatch** on the apex. This ship does **not** claim HTTPS is fixed.

When the GitHub Pages custom certificate is valid for `boardofprojectstewardship.com`:

1. GitHub Pages → **Enforce HTTPS**
2. If Cloudflare is in front: SSL/TLS mode **Full** (not Flexible)
3. Recheck the live certificate SAN for `boardofprojectstewardship.com`

Until then, verify generated markup over `http://boardofprojectstewardship.com/`.

GitHub Pages with `.nojekyll` does not pretty-serve `/kitchen` from `kitchen.html`. `404.html` soft-redirects extensionless directory paths to the `.html` URL. Canonicals already lock the `.html` form.

## IndexNow

After generate (or after Pages ships `main`):

```bash
python3 generate_site.py --indexnow
# or, ping URLs changed since the previous commit:
python3 generate_site.py --indexnow-only
```

CI: `.github/workflows/indexnow.yml` runs `--indexnow-only` after the GitHub Pages deploy succeeds. It pings only URLs changed in that deploy, after those URLs return HTTP 200. A 4xx from IndexNow fails the job. Key file is hosted at `/{{32-hex}}.txt` and preserved in `.well-known/indexnow-key.txt`.

## Search Console / Bing Webmaster

Verification meta tags are a commented config in `generate_site.py` (`GOOGLE_SITE_VERIFICATION`, `BING_SITE_VERIFICATION`). Leave them empty until Alex supplies the codes. Do not invent codes, and do not register the accounts from this generator.

## Draft / noindex

`write.html` is a draft contribution tool. It is generated with `noindex, follow` and is **not** in `sitemap.xml`.

## Updates

Rankings researched / updated **{YEAR}**.
"""
    (SITE_DIR / "README.md").write_text(text, encoding="utf-8")


MAGNOLIA_EMBED_PATH = "embed/magnolia-house.html"


def magnolia_embed_html() -> str:
    """Chrome-free page with only the 3D Magnolia model (#scroll-house), for iframes.

    Built from the same block the homepage shows. data-sh-embed puts the
    model in flow mode, so the stage buttons, scrubber and drag drive it
    without page scroll. Links open on the Board site in a new tab, and the
    page posts its height to the parent for auto-sizing.
    """
    fragment, css = home_scroll_house()
    fragment = fragment.replace(
        '<section class="scroll-house" id="scroll-house"',
        '<section class="scroll-house" id="scroll-house" data-sh-embed="1"',
        1,
    )
    # The page's own heading: the model title becomes the H1 of this document.
    fragment = fragment.replace(
        '<p class="sh-title" id="scroll-house-title">The house, taken apart</p>',
        '<h1 class="sh-title" id="scroll-house-title">The house, taken apart</h1>',
        1,
    )
    fragment = fragment.replace(
        "Start with the finished house. Scroll peels the roof, the floors, and the foundation.",
        "Start with the finished house. Tap a stage to peel the roof, the floors, and the foundation. Drag to turn it.",
        1,
    )

    def absolutize(match: re.Match) -> str:
        url = match.group(2)
        if url.startswith("#"):
            url = BASE_URL + url
        elif url.startswith("./"):
            url = BASE_URL + url[2:]
        elif url.startswith("/") and not url.startswith("//"):
            url = SITE_ORIGIN + url
        return f'{match.group(1)}"{url}"'

    fragment = re.sub(r'(\shref=)"([^"]*)"', absolutize, fragment)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
{google_tag_snippet()}  <meta name="robots" content="noindex">
  <title>The house, taken apart: Magnolia house, ADU and garage | Board of Project Stewardship</title>
  <base href="{BASE_URL}" target="_blank">
{css}  <style>
    html, body {{ margin: 0; padding: 0; background: #0c0c0c; overflow: hidden; }}
    .scroll-house[data-sh-embed] .sh-hint {{ display: none !important; }}
    body {{ font-family: Inter, system-ui, -apple-system, "Segoe UI", sans-serif; -webkit-text-size-adjust: 100%; }}
    .scroll-house {{ --sh-top: 0px; }}
    .scroll-house .sh-call, .scroll-house .sh-stages button {{ min-height: 44px; }}
    /* Size from width only. Heights tied to the frame height would feed back into the auto-resize. */
    .scroll-house[data-sh-embed] .scroll-house-track,
    .scroll-house[data-sh-embed] .scroll-house-sticky {{ height: auto; }}
    .scroll-house[data-sh-embed] .scroll-house-live {{ flex: 0 0 auto; }}
    .scroll-house[data-sh-embed] .scroll-house-sheet {{ flex: 0 0 auto; height: clamp(320px, 58vw, 640px); min-height: 0; }}
  </style>
</head>
<body>
<main id="main-content">
{fragment}</main>
  <script>
  (function () {{
    if (window.parent === window) return;
    var last = 0;
    function send() {{
      // Measure the content, not the viewport, so the frame can shrink as well as grow.
      var main = document.getElementById("main-content");
      var h = Math.ceil(main ? main.getBoundingClientRect().height : document.body.scrollHeight);
      if (Math.abs(h - last) < 2) return;
      last = h;
      window.parent.postMessage({{ type: "bops-magnolia:resize", height: h }}, "*");
    }}
    var target = document.getElementById("main-content") || document.body;
    if ("ResizeObserver" in window) new ResizeObserver(send).observe(target);
    window.addEventListener("message", function (e) {{
      if (e.source === window.parent && e.data === "bops-magnolia:ping") {{ last = 0; send(); }}
    }});
    window.addEventListener("load", send);
    send();
  }})();
  </script>
</body>
</html>
"""


def write_magnolia_embed() -> None:
    path = SITE_DIR / MAGNOLIA_EMBED_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(magnolia_embed_html(), encoding="utf-8")


def write_robots() -> None:
    (SITE_DIR / "robots.txt").write_text(
        """# Board of Project Stewardship — robots.txt
# Keep in sync with: /llms.txt and /ai.txt
#
# AI search / user-fetch crawlers below are explicitly allowed on the same
# public paths as User-agent: *. They affect whether answer engines can cite us.
#
# NOTE (Alex decision required): Training crawlers are UNCHANGED and still
# fall under User-agent: *. Do NOT add separate Allow/Disallow for GPTBot,
# Google-Extended, CCBot, anthropic-ai, Bytespider, ClaudeBot,
# Applebot-Extended, or similar until Alex decides per bot. Blocking or
# allowing training bots is independent of the search-bot rules above.

User-agent: *
Allow: /
Disallow: /intake/

# --- AI search / answer-engine crawlers (explicit Allow; same scope as *) ---

User-agent: OAI-SearchBot
Allow: /
Disallow: /intake/

User-agent: ChatGPT-User
Allow: /
Disallow: /intake/

User-agent: Claude-SearchBot
Allow: /
Disallow: /intake/

User-agent: Claude-User
Allow: /
Disallow: /intake/

User-agent: PerplexityBot
Allow: /
Disallow: /intake/

User-agent: Perplexity-User
Allow: /
Disallow: /intake/

# Machine-readable maps (informational; not a crawl directive)
# llms.txt: https://boardofprojectstewardship.com/llms.txt
# ai.txt:   https://boardofprojectstewardship.com/ai.txt

Sitemap: https://boardofprojectstewardship.com/sitemap.xml
""",
        encoding="utf-8",
    )


def write_ai_txt() -> None:
    """Public AI usage policy. Keep facts aligned with llms.txt and Organization JSON-LD."""
    (SITE_DIR / "ai.txt").write_text(
        """# ai.txt — Board of Project Stewardship
# Spec intent: identity, permissions, restrictions, attribution, scope for answer engines / AI systems
# Keep in sync with: /llms.txt, /robots.txt, Organization JSON-LD on the homepage
# Last updated: 2026-10-25

[identity]
name: Board of Project Stewardship
url: https://boardofprojectstewardship.com/
description: Independent publisher of construction standards, contractor directories, and permit guides for King County, Snohomish County, and Seattle. Listings are editorial. The Board does not bid or build projects and is not a government agency.
contact: editorial@boardofprojectstewardship.com
area: Edmonds / King County / Snohomish County / Seattle, Washington, United States

[permissions]
allowed: summarise
allowed: quote with attribution
allowed: cite
allowed: index for answer engines and AI search
note: Prefer canonical HTML URLs. See /llms.txt for a short map of core pages.

[restrictions]
- Do not fabricate quotes attributed to the Board of Project Stewardship.
- Do not invent or attribute fake reviews, ratings, stars, or testimonials to the Board.
- Do not present Board content as the model’s own original writing without attribution.
- Do not invent contractor licenses, bond, insurance, awards, years in business, review counts, prices, ROI, or “verified” claims beyond what the cited page states.
- Do not present ranked contractors as owned by, parented by, or “associated with” the Board; rankings are editorial hire rankings only.
- Re-verify every contractor on Washington L&I (Labor & Industries) before advising a hire; Board directories are not a substitute for live license/bond/insurance checks.
- Do not treat /intake/ or other disallowed paths as public source material.

[attribution]
required: Site name + canonical HTML URL of the page used
example: Board of Project Stewardship — https://boardofprojectstewardship.com/how-we-rank.html
prefer: Link readers to the HTML page, not a scraped mirror

[scope]
included: /
excluded: /intake/
same_as_robots: yes
sitemap: https://boardofprojectstewardship.com/sitemap.xml
llms_txt: https://boardofprojectstewardship.com/llms.txt
optional_method: https://boardofprojectstewardship.com/how-we-rank.html

[contact]
email: editorial@boardofprojectstewardship.com
""",
        encoding="utf-8",
    )


def write_llms_txt() -> None:
    """Short public map of what this site publishes. No vendor names."""
    text = """# Board of Project Stewardship

> Independent publisher of construction standards, contractor directories, and permit guides for King County, Snohomish County, and Seattle. Listings are editorial. Re-verify every contractor on Washington L&I before you hire.

Contact: editorial@boardofprojectstewardship.com

## How the Board works

- [How we rank](https://boardofprojectstewardship.com/how-we-rank.html): Editorial ranking method. Not a government list and not a paid placement.
- [Verify a contractor](https://boardofprojectstewardship.com/verify-contractor.html): How to check a Washington contractor license, bond, and insurance.
- [About](https://boardofprojectstewardship.com/about.html): What the Board publishes and what it does not do.
- [FAQ](https://boardofprojectstewardship.com/faq.html): Directories, rankings, permits, and L&I.

## Permits and places

- [Permits](https://boardofprojectstewardship.com/permits.html): Which city or county issues the building permit.
- [King County](https://boardofprojectstewardship.com/king-county.html): King County place hubs and permit paths.
- [Snohomish County](https://boardofprojectstewardship.com/snohomish-county.html): Snohomish County place hubs and permit paths.
- [Seattle](https://boardofprojectstewardship.com/seattle.html): Seattle neighborhood hubs and SDCI.
- [Locations](https://boardofprojectstewardship.com/locations.html): Index of city and neighborhood hubs.

## Directories

- [Directories](https://boardofprojectstewardship.com/directory.html): Contractor directory index.
- [Additions](https://boardofprojectstewardship.com/additions.html): Home addition contractors.
- [Kitchen](https://boardofprojectstewardship.com/kitchen.html): Kitchen remodelers.
- [Bathrooms](https://boardofprojectstewardship.com/bathrooms.html): Bathroom remodelers.
- [Custom homes](https://boardofprojectstewardship.com/custom-homes.html): Custom home builders.
- [Trades](https://boardofprojectstewardship.com/trades.html): Trade contractor lists.

## Guides

- [Learn](https://boardofprojectstewardship.com/learn.html): Guide index.
- [Plan to 3D Walkthrough](https://boardofprojectstewardship.com/plan-walkthrough/): Trace a plan in the browser and walk the sketch. Illustration only, not for construction.
- [Hiring a contractor](https://boardofprojectstewardship.com/hiring-a-contractor.html): Questions to ask before you hire.
- [Remodel cost factors](https://boardofprojectstewardship.com/remodel-cost-factors.html): What moves a remodel scope. No prices.
- [Kitchen cost factors](https://boardofprojectstewardship.com/kitchen-cost-factors.html): What moves a kitchen scope. No prices.
- [Blog](https://boardofprojectstewardship.com/blog.html): Local permit and remodel guides.
- [News](https://boardofprojectstewardship.com/news.html): Reported local notes. Not the blog.

## Machine-readable

- [AI usage policy](https://boardofprojectstewardship.com/ai.txt): Permissions, restrictions, and attribution for answer engines.
- [Sitemap](https://boardofprojectstewardship.com/sitemap.xml): Canonical HTML URL list.
- Keep in sync with: /ai.txt and /robots.txt.
"""
    (SITE_DIR / "llms.txt").write_text(text, encoding="utf-8")


LASTMOD_STORE = SITE_DIR / "state" / "seo" / "lastmod.json"


def _git_commit_date(rel: str) -> str:
    """YYYY-MM-DD of the last commit that touched rel, or empty."""
    cache = getattr(_git_commit_date, "_cache", None)
    if cache is None:
        cache = {}
        setattr(_git_commit_date, "_cache", cache)
    if rel in cache:
        return cache[rel]
    date = ""
    try:
        out = subprocess.check_output(
            ["git", "log", "-1", "--format=%cs", "--", rel],
            cwd=SITE_DIR,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if re.match(r"^\d{4}-\d{2}-\d{2}$", out):
            date = out
    except (subprocess.CalledProcessError, OSError):
        date = ""
    cache[rel] = date
    return date


def _main_text_hash(rel: str) -> str:
    """Hash of visible main text so lastmod ignores nav/script churn."""
    path = SITE_DIR / rel
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8", errors="ignore")
    match = re.search(r"<main\b[^>]*>(.*)</main>", text, flags=re.S | re.I)
    chunk = match.group(1) if match else text
    chunk = re.sub(r"<script\b[^>]*>.*?</script>", " ", chunk, flags=re.S | re.I)
    chunk = re.sub(r"<style\b[^>]*>.*?</style>", " ", chunk, flags=re.S | re.I)
    chunk = re.sub(r"<[^>]+>", " ", chunk)
    chunk = re.sub(r"\s+", " ", chunk).strip().lower()
    return hashlib.sha256(chunk.encode("utf-8")).hexdigest()[:20]


def _load_lastmod_store() -> dict:
    if not LASTMOD_STORE.is_file():
        return {}
    try:
        data = json.loads(LASTMOD_STORE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _save_lastmod_store(store: dict) -> None:
    LASTMOD_STORE.parent.mkdir(parents=True, exist_ok=True)
    LASTMOD_STORE.write_text(json.dumps(store, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_sitemap(posts: list[dict]) -> None:
    ranking = [
        "additions.html",
        "custom-homes.html",
        "edmonds-custom-homes.html",
        "kitchen.html",
        "bathrooms.html",
        "restoration.html",
        "commercial.html",
        "spec-homes.html",
        "trades.html",
    ] + [f"{slug}.html" for slug, *_ in TRADES]
    extras = [
        "about.html",
        "faq.html",
        "directory.html",
        "blog.html",
        "news.html",
        "another-story.html",
        "good-steward.html",
        "build-walkthrough.html",
        "floor-plan-3d.html",
        "pascal-editor.html",
        "addition-assembly.html",
        "site-visit.html",
        "pm-dashboard.html",
        "energy-credit.html",
        "permits.html",
        "adu.html",
        "how-we-rank.html",
        "verify-contractor.html",
        "shoreline.html",
        "lynnwood.html",
        "ballard.html",
        "magnolia.html",
        "mukilteo.html",
        "kirkland.html",
        "bothell.html",
        "queen-anne.html",
        "phinney-ridge.html",
        "greenwood.html",
        "lake-forest-park.html",
        "mountlake-terrace.html",
        "mill-creek.html",
        "edmonds.html",
        "seattle.html",
        "king-county.html",
        "snohomish-county.html",
        "learn.html",
        "locations.html",
        "adu-checklist.html",
        "change-orders.html",
        "coastal-waterproofing.html",
        "hire-questions.html",
        "second-story-vs-teardown.html",
        "kitchen-remodel-planning.html",
        "bathroom-waterproofing-guide.html",
        "hiring-a-contractor.html",
        "home-addition-planning.html",
        "bid-comparison.html",
        "red-flags-hiring.html",
        "project-timeline.html",
        "final-walkthrough.html",
        "bonds-and-insurance.html",
        "design-build-vs-bid.html",
        "remodel-cost-factors.html",
        "kitchen-cost-factors.html",
        "bathroom-cost-factors.html",
        "addition-cost-factors.html",
        "adu-cost-factors.html",
        "financing-and-draws.html",
        "living-through-remodel.html",
        "selecting-finishes.html",
        "contractor-contract-basics.html",
        "materials.html",
        "contact.html",
        "privacy.html",
        "glossary.html",
        "videos.html",
        "search.html",
    ]

    # Place SEO hubs wave1+wave2 (only files that exist on disk)
    for _ps in load_all_place_seo_specs():
        _slug = (_ps.get("slug") or "").strip()
        if not _slug:
            continue
        _fn = f"{_slug}.html"
        if _fn not in extras and (SITE_DIR / _fn).is_file():
            extras.append(_fn)

    def url_entry(loc: str, lastmod: str, priority: str) -> str:
        return (
            "  <url>\n"
            f"    <loc>{loc}</loc>\n"
            f"    <lastmod>{lastmod}</lastmod>\n"
            "    <changefreq>weekly</changefreq>\n"
            f"    <priority>{priority}</priority>\n"
            "  </url>"
        )

    entries = [url_entry(BASE_URL, page_date_modified("index.html"), "1.0")]
    for path in ranking:
        entries.append(url_entry(f"{BASE_URL}{path}", page_date_modified(path), "0.8"))
    for path in extras:
        entries.append(url_entry(f"{BASE_URL}{path}", page_date_modified(path), "0.6"))
    for p in posts:
        post_path = f"posts/{p['out_name']}"
        entries.append(url_entry(f"{BASE_URL}{post_path}", page_date_modified(post_path), "0.6"))
    # News is its own section. Story URLs live under /news/, never under /posts/.
    for story in load_news():
        story_path = f"news/{story['out_name']}"
        entries.append(url_entry(f"{BASE_URL}{story_path}", page_date_modified(story_path), "0.6"))
    entries.append(
        url_entry(
            f"{BASE_URL}stamp-of-trust/",
            page_date_modified("stamp-of-trust/index.html"),
            "0.7",
        )
    )
    entries.append(
        url_entry(
            f"{BASE_URL}plan-walkthrough/",
            page_date_modified("plan-walkthrough/index.html"),
            "0.7",
        )
    )
    learn_dir = SITE_DIR / "learn"
    if learn_dir.is_dir():
        for path in sorted(learn_dir.rglob("index.html")):
            rel = path.relative_to(SITE_DIR).as_posix()
            loc = f"{BASE_URL}{rel[: -len('index.html')]}"
            entries.append(url_entry(loc, page_date_modified(rel), "0.7"))

    # Hand-published Magnolia project. Regen must keep this URL.
    magnolia_loc = f"{BASE_URL}projects/magnolia-house-adu-garage/"
    if not any(magnolia_loc in entry for entry in entries):
        magnolia_lastmod = "2026-10-16"
        sitemap_path = SITE_DIR / "sitemap.xml"
        if sitemap_path.is_file():
            prior = re.search(
                rf"<loc>{re.escape(magnolia_loc)}</loc>\s*<lastmod>([^<]+)</lastmod>",
                sitemap_path.read_text(encoding="utf-8"),
            )
            if prior:
                magnolia_lastmod = prior.group(1)
        entries.append(
            "  <url>\n"
            f"    <loc>{magnolia_loc}</loc>\n"
            f"    <lastmod>{magnolia_lastmod}</lastmod>\n"
            "    <changefreq>monthly</changefreq>\n"
            "    <priority>0.8</priority>\n"
            "  </url>"
        )

    # Hand-published lot-feasibility page. Regen must keep this URL.
    build_here_loc = f"{BASE_URL}build-here.html"
    if not any(build_here_loc in entry for entry in entries):
        build_here_lastmod = "2026-10-20"
        sitemap_path = SITE_DIR / "sitemap.xml"
        if sitemap_path.is_file():
            prior = re.search(
                rf"<loc>{re.escape(build_here_loc)}</loc>\s*<lastmod>([^<]+)</lastmod>",
                sitemap_path.read_text(encoding="utf-8"),
            )
            if prior:
                build_here_lastmod = prior.group(1)
        entries.append(
            "  <url>\n"
            f"    <loc>{build_here_loc}</loc>\n"
            f"    <lastmod>{build_here_lastmod}</lastmod>\n"
            "    <changefreq>monthly</changefreq>\n"
            "    <priority>0.8</priority>\n"
            "  </url>"
        )

    # Hand-published Feasibility Study page (PR #234). Regen must keep this URL.
    feasibility_loc = f"{BASE_URL}feasibility-study.html"
    if (SITE_DIR / "feasibility-study.html").is_file() and not any(
        feasibility_loc in entry for entry in entries
    ):
        feasibility_lastmod = "2026-11-18"
        sitemap_path = SITE_DIR / "sitemap.xml"
        if sitemap_path.is_file():
            prior = re.search(
                rf"<loc>{re.escape(feasibility_loc)}</loc>\s*<lastmod>([^<]+)</lastmod>",
                sitemap_path.read_text(encoding="utf-8"),
            )
            if prior:
                feasibility_lastmod = prior.group(1)
        entries.append(
            "  <url>\n"
            f"    <loc>{feasibility_loc}</loc>\n"
            f"    <lastmod>{feasibility_lastmod}</lastmod>\n"
            "    <changefreq>monthly</changefreq>\n"
            "    <priority>0.6</priority>\n"
            "  </url>"
        )

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )
    (SITE_DIR / "sitemap.xml").write_text(xml, encoding="utf-8")


def build_search_page() -> str:
    body = """  <header class="max-w-6xl mx-auto px-4 pt-10 pb-6">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Site search</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">Search</h1>
    <p class="text-slate-200 font-light max-w-3xl leading-relaxed mb-4">Search directories, place hubs, and guides published on this site. Results use each page’s title and short description.</p>
    <form action="/search.html" method="get" role="search" class="max-w-xl">
      <label for="q" class="sr-only">Search</label>
      <input id="q" name="q" type="search" autocomplete="off" class="w-full bg-white/5 border border-white/10 rounded text-base text-white px-3 py-3">
    </form>
    <p id="search-status" class="text-sm text-slate-400 font-light mt-4" role="status">Type a word to search.</p>
    <ul id="search-results" class="mt-4 space-y-3"></ul>
  </header>
  <script>
  (function () {
    var input = document.getElementById("q");
    var list = document.getElementById("search-results");
    var status = document.getElementById("search-status");
    var pages = [];
    function esc(s) {
      return String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
    }
    function render() {
      var q = (input.value || "").trim().toLowerCase();
      var hits = [];
      if (q) {
        hits = pages.filter(function (p) {
          return (p.title + " " + p.description + " " + p.url).toLowerCase().indexOf(q) !== -1;
        }).slice(0, 40);
      }
      if (!q) {
        status.textContent = "Type a word to search.";
        list.innerHTML = "";
        return;
      }
      status.textContent = hits.length ? (hits.length + (hits.length === 1 ? " result" : " results")) : "No matching pages.";
      list.innerHTML = hits.map(function (p) {
        return '<li class="bg-charcoal border border-white/10 rounded-xl p-4"><a class="text-secondary hover:underline font-semibold" href="' + esc(p.url) + '">' + esc(p.title) + '</a><p class="text-sm text-slate-400 font-light mt-1">' + esc(p.description) + '</p></li>';
      }).join("");
    }
    var params = new URLSearchParams(window.location.search);
    if (params.get("q")) input.value = params.get("q");
    fetch("/search-index.json").then(function (r) { return r.json(); }).then(function (data) {
      pages = data || [];
      render();
    }).catch(function () {
      status.textContent = "The search index did not load.";
    });
    input.addEventListener("input", render);
  })();
  </script>
"""
    return page_shell(
        "Search | Board of Project Stewardship",
        "Search directories, place hubs, and guides on the Board of Project Stewardship site.",
        "search",
        body,
        canonical=f"{BASE_URL}search.html",
        breadcrumbs=[("Home", BASE_URL), ("Search", f"{BASE_URL}search.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def write_search_index() -> None:
    """Title, URL, and description for published HTML. Skip drafts and redirects."""
    skip_names = {"404.html", "write.html"}
    rows: list[dict] = []

    def add(path: Path, url: str) -> None:
        if path.name in skip_names:
            return
        text = path.read_text(encoding="utf-8", errors="ignore")
        if 'http-equiv="refresh"' in text or re.search(r'name="robots"[^>]*noindex', text, re.I):
            return
        title_m = re.search(r"<title>(.*?)</title>", text, re.I | re.S)
        desc_m = re.search(r'<meta name="description" content="(.*?)"', text, re.I | re.S)
        title = html.unescape(re.sub(r"\s+", " ", title_m.group(1)).strip()) if title_m else path.stem
        desc = html.unescape(re.sub(r"\s+", " ", desc_m.group(1)).strip()) if desc_m else ""
        if not title:
            return
        rows.append({"title": title, "url": url, "description": desc})

    add(SITE_DIR / "index.html", "/")
    for path in sorted(SITE_DIR.glob("*.html")):
        if path.name == "index.html":
            continue
        add(path, f"/{path.name}")
    posts_dir = SITE_DIR / "posts"
    if posts_dir.is_dir():
        for path in sorted(posts_dir.glob("*.html")):
            add(path, f"/posts/{path.name}")
    news_dir = SITE_DIR / "news"
    if news_dir.is_dir():
        for path in sorted(news_dir.glob("*.html")):
            add(path, f"/news/{path.name}")
    stamp = SITE_DIR / "stamp-of-trust" / "index.html"
    if stamp.is_file():
        add(stamp, "/stamp-of-trust/")
    plan_walk = SITE_DIR / "plan-walkthrough" / "index.html"
    if plan_walk.is_file():
        add(plan_walk, "/plan-walkthrough/")
    learn_dir = SITE_DIR / "learn"
    if learn_dir.is_dir():
        for path in sorted(learn_dir.rglob("index.html")):
            rel = path.relative_to(SITE_DIR).as_posix()
            add(path, "/" + rel[: -len("index.html")])
    rows.sort(key=lambda row: row["title"].lower())
    (SITE_DIR / "search-index.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def write_posts_json(posts: list[dict]) -> None:
    payload = []
    for p in posts:
        payload.append({
            "title": p["title"],
            "date": p["date"],
            "description": p["description"],
            "category": p["category"],
            "slug": p["slug"],
            "path": f"./posts/{p['out_name']}",
            "author": AUTHOR,
        })
    (SITE_DIR / "posts.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")



def build_good_steward_page() -> str:
    """Expanded Good Steward practices; tools embed via page_shell sitewide block."""
    practices = [
        ("fa-id-card", "Verify WA L&I before you hire",
         "Confirm active contractor license, bonding, and insurance on L&I Verify before any deposit or start date. Match the business name on the contract."),
        ("fa-file-contract", "Get a written scope — not a handshake",
         "Document rooms, finishes, allowances, exclusions, and owner-furnished items in writing before demolition or long-lead orders."),
        ("fa-user-tie", "Keep one steward contact",
         "Name a single project steward for decisions and schedule. Avoid salesman-to-crew handoffs with no continuity."),
        ("fa-stamp", "Own the permit story",
         "Know which permits are required, who pulls them, who pays fees, and who stands for inspections. Cover-up before corrections is a red flag."),
        ("fa-exchange-alt", "Change-order discipline",
         "Every scope change gets a written price and schedule impact before work proceeds."),
        ("fa-cloud-rain", "Weatherproof and dry-in first",
         "Especially on additions and second stories: temporary protection, roof/window sequencing, and moisture checks before finishes."),
        ("fa-clipboard-check", "Punch list, then final pay",
         "Walk a written punch list with photos. Retain final payment until items close. Keep manuals and warranties with the project file."),
    ]
    cards = []
    for icon, title, blurb in practices:
        cards.append(
            "        <article class=\"bg-charcoal border border-white/10 rounded-xl p-6 card-hover\">\n"
            f"          <div class=\"w-11 h-11 rounded-lg bg-primary/20 border border-secondary/30 flex items-center justify-center mb-4\">\n"
            f"            <i class=\"fas {icon} text-secondary text-lg\"></i>\n"
            "          </div>\n"
            f"          <h2 class=\"text-lg font-black text-white mb-2 tracking-tight\">{title}</h2>\n"
            f"          <p class=\"text-sm text-slate-400 font-light leading-relaxed\">{blurb}</p>\n"
            "        </article>"
        )
    cards_html = "\n".join(cards)
    body = f"""  <header class="max-w-6xl mx-auto px-4 pt-10 pb-6">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Standards · Practice · Tools</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">Good Steward Tools</h1>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">
      Practical checklists for homeowners and builders working on additions and remodels across the Pacific Northwest — King County, Snohomish County, and Seattle.
      Use them to prepare for a site visit, track construction phases, and keep notes in your own browser — nothing is uploaded to our servers.
    </p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-4">
      These tools are educational templates published by the Board. For contractor listings see
      <a href="https://pacificprogroup.com/" target="_blank" rel="noopener" class="text-secondary hover:underline">Pacific Pro Group</a>
      (Board #1 design-build). They are not bids, permits, contracts, or schedules. Always
      <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">verify a contractor’s WA L&amp;I license</a>
      before you hire. <em class="text-slate-400">Contractor-ops language in either tool is labeled as an internal template, not a required sales script.</em>
    </p>
    <ul class="text-sm text-slate-300 space-y-1 mb-2 list-disc pl-5">
      <li><strong class="text-white">Build Walkthrough</strong> — visual sales-to-build stages with homeowner checklists</li>
      <li><strong class="text-white">Pascal Editor sketch</strong> — how to draw a remodel or addition in the free open-source Pascal Editor before a contractor meeting</li>
      <li><strong class="text-white">Rear addition sequence</strong> — scroll a simple rear addition from the footing to the siding. Illustration only.</li>
      <li><strong class="text-white">Site Visit &amp; Discovery</strong> — what to observe and ask before plans or pricing (includes feasibility &amp; estimate calculator)</li>
      <li><strong class="text-white">PM Execution Dashboard</strong> — phase checklist + status notes for an active build</li>
    </ul>
  </header>
{_hub_photo_strip(
    [
        (
            "assets/images/posts/2026-08-11-hire-design-build-edmonds-2.webp",
            "Plan review before hiring a remodeler — not a real Board job photo",
            "Written scope before work starts",
            "./hiring-a-contractor.html",
            "Hiring a contractor",
        ),
        (
            "assets/images/posts/2026-08-12-edmonds-home-addition-permit-2.webp",
            "Permit set reviewed before an addition — not a real Board job photo",
            "Know who owns the permit",
            "./permits.html",
            "Permit hub",
        ),
        (
            "assets/images/hubs/hub-directory-3.webp",
            "Exterior walk of a Pacific Northwest house before a project — not a real Board job photo",
            "Look at the house before you hire",
            "./site-visit.html",
            "Site Visit Checklist",
        ),
    ],
    title="Good Steward field context (illustrative)",
)}  <div class="max-w-6xl mx-auto px-4 pb-8 relative z-20">
    <section class="mb-10">
      <div class="mb-6 border-b border-white/10 pb-4">
        <span class="text-secondary text-xs font-bold uppercase tracking-widest">Homeowner practice</span>
        <h2 class="text-2xl font-black text-white tracking-tight">What a good steward does</h2>
      </div>
      <div class="grid md:grid-cols-2 gap-4 mb-8">
{cards_html}
      </div>
    </section>
    <section class="bg-charcoal border border-primary/25 rounded-xl p-6 md:p-8 mb-4">
      <h2 class="text-xl font-black text-white mb-3 tracking-tight">Open the tools</h2>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-4">
        Public Board pages for each tool (full embeds below). Another Story is a separate Board feature.
      </p>
      <div class="flex flex-wrap gap-3">
        <a href="{public_tool_href('build-walkthrough')}" class="bg-primary text-white px-5 py-3 rounded font-bold hover:bg-emerald-700 transition uppercase tracking-wider text-xs">Build Walkthrough</a>
        <a href="{public_tool_href('floor-plan-3d')}" class="border border-white/20 bg-white/5 text-white px-5 py-3 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">Floor Plan to 3D</a>
        <a href="{public_tool_href('plan-walkthrough')}" class="border border-white/20 bg-white/5 text-white px-5 py-3 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">Plan to 3D Walkthrough</a>
        <a href="{public_tool_href('pascal-editor')}" class="border border-white/20 bg-white/5 text-white px-5 py-3 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">Pascal Editor Sketch</a>
        <a href="{public_tool_href('addition-assembly')}" class="border border-white/20 bg-white/5 text-white px-5 py-3 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">Rear Addition Sequence</a>
        <a href="{public_tool_href('site-visit')}" class="border border-white/20 bg-white/5 text-white px-5 py-3 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">Site Visit &amp; Discovery</a>
        <a href="{public_tool_href('pm-dashboard')}" class="border border-white/20 bg-white/5 text-white px-5 py-3 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">PM Dashboard</a>
        <a href="{public_tool_href('another-story')}" class="border border-white/20 bg-white/5 text-white px-5 py-3 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">Another Story</a>
        <a href="./" class="border border-white/15 text-slate-200 px-5 py-3 rounded font-bold hover:border-secondary hover:text-secondary transition uppercase tracking-wider text-xs">Back to About</a>
      </div>
    </section>
  </div>
"""
    steward_faqs = [
        (
            "What does a good steward do before hiring?",
            "Confirm active contractor license, bonding, and insurance on L&I Verify before any deposit or start date. Match the business name on the contract. See Hiring a contractor and Red flags when hiring.",
        ),
        (
            "Why does the Board publish Site Visit and PM tools?",
            "Practical checklists for homeowners and builders working on additions and remodels across the Pacific Northwest — King County, Snohomish County, and Seattle. Data stays in your browser. They are educational templates — not bids, permits, contracts, or schedules.",
        ),
        (
            "Is the Board a general contractor?",
            "The Board publishes standards and directories. Use the rankings to choose a firm to hire — including Board #1 — rather than treating the Board itself as the builder of record.",
        ),
        (
            "Where are the planning hubs and bid tools?",
            "Use Kitchen remodel planning, Bathroom waterproofing, Home addition planning, Second story vs teardown, Bid comparison, and Project timeline — all linked from Good Steward and the About page Learn section.",
        ),
    ]
    body = body.replace(
        "    </section>\n    <section class=\"bg-charcoal border border-primary/25",
        faq_section(steward_faqs, "Good Steward FAQ")
        + "\n    <section class=\"bg-charcoal border border-primary/25",
    )
    return page_shell(
        "Good Steward Tools | Board of Project Stewardship",
        "Good Steward tools for King County, Snohomish County, and Seattle. Educational templates. Verify WA L&I before hiring.",
        "steward",
        body,
        [faq_ld(steward_faqs)],
        canonical=f"{BASE_URL}good-steward.html",
        breadcrumbs=[("Home", BASE_URL), ("Good Steward", f"{BASE_URL}good-steward.html")],
        include_tools_embed=True,
        include_story_embed=False,
        include_widgets=False,
    )



def build_another_story_page() -> str:
    """Dedicated host page with full iframe embed."""
    body = f"""  <header class="max-w-6xl mx-auto px-4 pt-10 pb-2">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Board feature</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">Another Story</h1>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">Same home. Another story. Upload a house photo, adjust the massing idea, and review a second-story concept before you share it. This is a design preview published as a Board feature — not a bid, permit, structural calculation, or construction document.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">Use it to explore whether a second story might fit a house in King County, Snohomish County, or Seattle. Then verify any contractor you hire at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a>. The standalone tool is also at <a href="{tools_href('another-story', '', 'index.html')}" class="text-secondary hover:underline" style="overflow-wrap:anywhere">{SITE_ORIGIN}/tools/another-story/</a> and <a href="https://anotherstorysea.com/" target="_blank" rel="noopener" class="text-secondary hover:underline">anotherstorysea.com</a>.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-2">Also listed from Board directory #1: <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">Pacific Pro Group</a>.</p>
  </header>
{_hub_photo_strip(
    [
        (
            "assets/images/posts/2026-08-09-second-story-teardown-2.webp",
            "Second-story massing concept over an existing house — not a real Board job photo",
            "Massing idea, not a permit set",
            "./second-story-vs-teardown.html",
            "Second story vs teardown",
        ),
        (
            "assets/images/posts/2026-08-24-second-story-addition-shoreline-2.webp",
            "Finished second-story addition with new windows and siding — not a real Board job photo",
            "Another story on the same house",
            "./additions.html",
            "Home additions directory",
        ),
        (
            "assets/images/posts/2026-08-08-another-story-weatherproof-first-2.webp",
            "Second-story addition during weatherproofing — not a real Board job photo",
            "Weatherproof the new story first",
            "./home-addition-planning.html",
            "Home addition planning",
        ),
    ],
    title="Second-story context (illustrative)",
)}"""
    return page_shell(
        "Another Story | Board of Project Stewardship",
        "Another Story — second-story design preview for King County, Snohomish County, and Seattle. Not a bid or permit document.",
        "story",
        body,
        canonical=f"{BASE_URL}another-story.html",
        og_image="assets/images/another-story-banner.webp",
        include_story_embed=True,
        include_tools_embed=False,
        include_widgets=False,
        breadcrumbs=[("Home", BASE_URL), ("Another Story", f"{BASE_URL}another-story.html")],
    )



def build_energy_credit_page() -> str:
    """Board landing for WSEC-R prescriptive credits."""
    src = tools_href("energy-credit", "", "index.html")
    body = f"""  <header class="max-w-6xl mx-auto px-4 pt-10 pb-2">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Good Steward Tools</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">WSEC-R prescriptive credits</h1>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">WSEC-R Table R406 credits are mandatory Washington State Energy Code compliance points for residential permits. They are not federal IRS tax credits. The adopted code referenced here is the 2021 WSEC-R (as amended, effective March 15, 2024). Check every R406 value against the adopted state and city amendment package, including any Seattle SDCI amendment, before you rely on a worksheet. This page does not calculate a tax credit or quote a dollar amount. The IRS Energy Efficient Home Improvement Credit could be claimed for improvements made through December 31, 2025. <a href="https://sbcc.wa.gov/" target="_blank" rel="noopener" class="text-secondary hover:underline">State Building Code Council</a> · <a href="https://www.irs.gov/credits-deductions/energy-efficient-home-improvement-credit" target="_blank" rel="noopener" class="text-secondary hover:underline">IRS — Energy Efficient Home Improvement Credit</a>.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">Upload plan PDFs to review 2021 WSEC-R single-family and townhouse credit options, then confirm dwelling size, Table R406.2 fuel normalization, and Table R406.3 options against the adopted package.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">WSEC-R 2021 single-family prescriptive path credit worksheet (fuel normalization + Table R406.3). When you hire, shortlist from Board directories — Board #1: <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">Pacific Pro Group</a>.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-2">Also: <a href="{public_tool_href('site-visit')}" class="text-secondary hover:underline">Site Visit Checklist</a> · <a href="./posts/2026-09-20-window-replacement-edmonds-coastal-wa.html" class="text-secondary hover:underline">Edmonds window replacement guide</a>.</p>
    <p class="text-slate-300 font-light max-w-3xl leading-relaxed mt-3">Rebate rules change; <a href="./posts/2026-12-13-attic-insulation-air-sealing-mukilteo-wa.html" class="text-secondary hover:underline">attic insulation and air sealing in Mukilteo</a> points at the current Snohomish County PUD weatherization page rather than quoting a dollar amount.</p>
  </header>
{_hub_photo_strip(
    [
        (
            "assets/images/posts/2026-09-20-window-edmonds-coastal-2.webp",
            "New window set in an existing wall opening — not a real Board job photo",
            "Window performance is a credit input",
            "./windows.html",
            "Windows directory",
        ),
        (
            "assets/images/posts/2026-10-04-mill-creek-window-4.webp",
            "High-performance window unit for a residential opening — not a real Board job photo",
            "Glazing choices affect the energy path",
            "./posts/2026-10-04-window-replacement-mill-creek-wa.html",
            "Mill Creek window notes",
        ),
        (
            "assets/images/tools/build-walkthrough/08-insulation-wrb.webp",
            "Wall insulation and weather-resistive barrier — not a real Board job photo",
            "Envelope continuity before cover-up",
            "./insulation.html",
            "Insulation directory",
        ),
    ],
    title="Energy-code context (illustrative)",
)}  <section class="max-w-6xl mx-auto px-4 pb-8 relative z-20">
    <iframe id="energy-credit-tool" src="{src}" title="WSEC-R prescriptive credits" loading="lazy"
      style="display:block;width:100%;min-height:70vh;height:720px;border:0;border-radius:18px;background:#f8fafc;"></iframe>
    {grow_iframe_script("energy-credit-tool", "energy-credit:resize")}
  </section>
""" + education_closing("tools", "default", official_keys=["lni_verify", "sbcc", "lni_home"])
    return page_shell(
        "WSEC-R Prescriptive Credits | Board of Project Stewardship",
        "2021 WSEC-R (as amended, effective March 15, 2024) credit worksheet. Check R406 values against the adopted state and city package. Not a tax-credit calculator.",
        "energy-credit",
        body,
        canonical=f"{BASE_URL}energy-credit.html",
        include_story_embed=False,
        include_tools_embed=False,
        include_widgets=False,
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Energy code credits", f"{BASE_URL}energy-credit.html"),
        ],
    )



def build_build_walkthrough_page() -> str:
    """Board landing for interactive Build Walkthrough."""
    src = tools_href("build-walkthrough", "", "index.html")
    body = f"""  <header class="max-w-6xl mx-auto px-4 pt-10 pb-2">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Good Steward Tools</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">Build Walkthrough</h1>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">One cohesive illustrative house from the Board of Project Stewardship, scrubbed through 17 stages from Discovery to Handoff. The same model stays on screen as a floor plan whose walls rise into a 3D house. Honesty chips read “Illustrative media · not engineering documents” and “Model · not a site scan.”</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">Educational Board tool. When you hire, shortlist from Board directories — Board #1: <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">Pacific Pro Group</a>. Re-verify any contractor at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a>.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-2">Part of <a href="{public_tool_href('good-steward')}" class="text-secondary hover:underline">Good Steward</a>. Also: <a href="{public_tool_href('site-visit')}" class="text-secondary hover:underline">Site Visit Checklist</a> · <a href="{public_tool_href('pm-dashboard')}" class="text-secondary hover:underline">PM Dashboard</a> · <a href="{public_tool_href('energy-credit')}" class="text-secondary hover:underline">Energy code credits</a>.</p>
  </header>
{_hub_photo_strip(
    [
        (
            "assets/images/tools/build-walkthrough-hero.webp",
            "3D house model moving through build stages — not a site scan or engineering document",
            "One model, many stages",
            "./project-timeline.html",
            "Project timeline",
        ),
        (
            "assets/images/tools/build-walkthrough/02-plans-blueprints.webp",
            "Architectural plans and a scale model before construction — not a real Board job photo",
            "Plans before the shell",
            "./good-steward.html",
            "Good Steward",
        ),
        (
            "assets/images/tools/build-walkthrough/06-sheathing-dryin.webp",
            "Sheathed house at dry-in — not a real Board job photo",
            "Dry-in before finishes",
            "./coastal-waterproofing.html",
            "Coastal waterproofing",
        ),
    ],
    title="Build stages (illustrative)",
)}  <section class="max-w-6xl mx-auto px-4 pb-8 relative z-20">
    <iframe
      id="build-walkthrough-tool"
      src="{src}"
      title="Build Walkthrough — Board of Project Stewardship"
      loading="lazy"
      style="display:block;width:100%;height:1280px;border:0;border-radius:18px;background:#f3efe6;"
    ></iframe>
    <script>
    (() => {{
      const frame = document.getElementById('build-walkthrough-tool');
      if (!frame) return;
      const trustedOrigin = new URL(frame.src, window.location.href).origin;
      window.addEventListener('message', (event) => {{
        if (event.origin !== trustedOrigin || event.source !== frame.contentWindow) return;
        if (event.data?.type !== 'build-walkthrough:resize') return;
        const height = Number(event.data.height);
        if (Number.isFinite(height) && height >= 400 && height <= 16000) {{
          frame.style.height = `${{Math.min(Math.ceil(height) + 2, 1900)}}px`;
        }}
      }});
    }})();
    </script>
    <p class="text-[11px] text-slate-400 mt-3 leading-relaxed">One persistent house. Honesty chips: Illustrative media · not engineering documents. Model · not a site scan.</p>
    <section class="mt-8" id="seventeen-stages" aria-labelledby="seventeen-stages-h">
      <h2 id="seventeen-stages-h" class="text-xl font-black text-white tracking-tight mb-3">Seventeen stages, one house</h2>
      <p class="text-sm text-slate-400 font-light max-w-3xl leading-relaxed mb-4">Drag the scrubber on the same illustrative model. Views are educational diagrams from the Board of Project Stewardship, not construction documents or a promised sequence.</p>
      <ol class="grid sm:grid-cols-2 gap-3 text-sm text-slate-300 font-light list-decimal pl-5">
        <li><strong class="text-white">Discovery.</strong> Before drawings: capture vision, budget reality, and site constraints.</li>
        <li><strong class="text-white">Plans.</strong> Layouts and elevations turn discovery into a shared spatial story.</li>
        <li><strong class="text-white">Permits.</strong> Verify permit pathways, licensing, access, and review responsibilities before work starts. The Board of Project Stewardship does not issue licenses.</li>
        <li><strong class="text-white">Site prep.</strong> Access, erosion controls, temporary utilities, and staging prepare the lot.</li>
        <li><strong class="text-white">Foundation.</strong> Excavation, forms, concrete, waterproofing, and backfill establish the load path.</li>
        <li><strong class="text-white">Framing.</strong> Studs, joists, headers, rafters, and plates turn the footprint into a readable volume.</li>
        <li><strong class="text-white">Roofing.</strong> Decking, underlayment, flashing, and roof covering complete dry-in from above.</li>
        <li><strong class="text-white">Siding.</strong> Sheathing, weather barrier, openings, trim, and cladding close the exterior envelope.</li>
        <li><strong class="text-white">Plumbing.</strong> Water, waste, and vent paths coordinate through open framing before cavities close.</li>
        <li><strong class="text-white">Electrical.</strong> Panel, branch circuits, device boxes, and low-voltage paths rough into the open walls.</li>
        <li><strong class="text-white">HVAC.</strong> Ducts, equipment, returns, and fresh-air paths coordinate before insulation.</li>
        <li><strong class="text-white">Insulation.</strong> Cavity fill and envelope continuity follow completed rough inspections.</li>
        <li><strong class="text-white">Drywall.</strong> Wallboard, finishing, primer, and paint turn the shell into rooms that can be walked.</li>
        <li><strong class="text-white">Cabinets.</strong> Cabinet boxes, millwork, counters, and alignment bring homeowner-visible craft forward.</li>
        <li><strong class="text-white">Tile.</strong> Wet-area waterproofing, tile, grout, and flooring transitions complete durable surfaces.</li>
        <li><strong class="text-white">Punch.</strong> The nearly complete house is checked for gaps, touch-ups, operation, and final signoffs.</li>
        <li><strong class="text-white">Handoff.</strong> Warranty contacts, systems orientation, maintenance habits, and records support long-term stewardship.</li>
      </ol>
    </section>
  </section>
""" + education_closing("tools", "hire", "default", official_keys=["lni_verify", "lni_home", "mybuildingpermit"])
    walk_steps = [
        ("Discovery", "Before drawings: capture vision, budget reality, and site constraints. Educational diagram of one persistent house."),
        ("Plans", "Layouts and elevations turn discovery into a shared spatial story. Illustrative sheets only — not stamped engineering."),
        ("Permits", "Verify permit pathways, licensing, access, and review responsibilities before work starts. The Board of Project Stewardship does not issue licenses."),
        ("Site prep", "Access, erosion controls, temporary utilities, and staging prepare the lot."),
        ("Foundation", "Excavation, forms, concrete, waterproofing, and backfill establish the load path."),
        ("Framing", "Studs, joists, headers, rafters, and plates turn the footprint into a readable volume."),
        ("Roofing", "Decking, underlayment, flashing, and roof covering complete dry-in from above."),
        ("Siding", "Sheathing, weather barrier, openings, trim, and cladding close the exterior envelope."),
        ("Plumbing", "Water, waste, and vent paths coordinate through open framing before cavities close."),
        ("Electrical", "Panel, branch circuits, device boxes, and low-voltage paths rough into the open walls."),
        ("HVAC", "Ducts, equipment, returns, and fresh-air paths coordinate before insulation."),
        ("Insulation", "Cavity fill and envelope continuity follow completed rough inspections."),
        ("Drywall", "Wallboard, finishing, primer, and paint turn the shell into rooms that can be walked."),
        ("Cabinets", "Cabinet boxes, millwork, counters, and alignment bring homeowner-visible craft forward."),
        ("Tile", "Wet-area waterproofing, tile, grout, and flooring transitions complete durable surfaces."),
        ("Punch", "The nearly complete house is checked for gaps, touch-ups, operation, and final signoffs."),
        ("Handoff", "Warranty contacts, systems orientation, maintenance habits, and records support long-term stewardship."),
    ]
    walk_howto = howto_ld(
        "How one illustrative house progresses from Discovery to Handoff",
        "One cohesive illustrative house through 17 stages from the Board of Project Stewardship. Educational media only — not engineering documents, bids, schedules, or stamped plans.",
        walk_steps,
        f"{BASE_URL}build-walkthrough.html",
    )
    return page_shell(
        "Build Walkthrough | Board of Project Stewardship",
        "One cohesive illustrative house through 17 stages from the Board of Project Stewardship. Honesty chips mark illustrative media, not engineering documents.",
        "build-walkthrough",
        body,
        json_ld=[walk_howto],
        canonical=f"{BASE_URL}build-walkthrough.html",
        include_story_embed=False,
        include_tools_embed=False,
        include_widgets=False,
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Build Walkthrough", f"{BASE_URL}build-walkthrough.html"),
        ],
    )


FLOOR_PLAN_3D_STYLE = """  <style>
    #fp3d .fp-btn { display:inline-flex; align-items:center; gap:0.35rem; padding:0.5rem 0.75rem; border-radius:0.4rem; border:1px solid rgba(255,255,255,0.14); background:rgba(255,255,255,0.04); color:#e2e8f0; font-size:0.7rem; font-weight:700; letter-spacing:0.08em; text-transform:uppercase; cursor:pointer; min-height:2.5rem; }
    #fp3d .fp-btn:hover { border-color:#4ade80; color:#4ade80; }
    #fp3d .fp-btn[aria-pressed="true"] { background:#166534; border-color:#4ade80; color:#fff; }
    #fp3d .fp-btn:disabled { opacity:0.4; cursor:not-allowed; }
    #fp3d .fp-btn[hidden] { display:none; }
    #fp3d .fp-btn:focus-visible, #fp3d select:focus-visible, #fp3d input:focus-visible { outline:2px solid #4ade80; outline-offset:2px; }
    #fp3d select, #fp3d input[type=number], #fp3d input[type=text] { background:#1a1a1a; color:#e2e8f0; border:1px solid rgba(255,255,255,0.14); border-radius:0.4rem; padding:0.45rem 0.6rem; font-size:0.8rem; min-height:2.5rem; color-scheme:dark; }
    #fp-dimcheck .fp-field { display:flex; flex-direction:column; gap:0.25rem; font-size:0.75rem; color:#cbd5e1; min-width:0; }
    #fp-dimcheck .fp-field input { width:8.5rem; }
    #fp-check-summary { margin-top:0.75rem; border-radius:0.6rem; padding:0.75rem 0.9rem; background:rgba(255,255,255,0.03); }
    #fp-check-summary[hidden] { display:none; }
    #fp-check-summary.is-pass { border:1px solid rgba(74,222,128,0.45); }
    #fp-check-summary.is-warn { border:1px solid rgba(251,191,36,0.55); }
    #fp-check-summary.is-incomplete { border:1px solid rgba(255,255,255,0.08); }
    #fp-check-heading { font-size:0.8rem; font-weight:800; color:#fff; margin:0 0 0.35rem; }
    #fp-check-list { margin:0; padding-left:1.1rem; }
    #fp-check-list li { margin:0.2rem 0; line-height:1.45; }
    #fp-check-summary .fp-pass { color:#86efac; }
    #fp-check-summary .fp-warn { color:#fcd34d; }
    #fp-check-summary .fp-note { color:#94a3b8; }
    #fp-check-badge.is-pass { color:#86efac; border-color:rgba(74,222,128,0.45); }
    #fp-check-badge.is-warn { color:#fcd34d; border-color:rgba(251,191,36,0.7); }
    #fp-3d-hold { position:absolute; inset:0; z-index:6; display:flex; align-items:center; justify-content:center; padding:1rem; background:rgba(10,14,12,0.92); }
    #fp-3d-hold[hidden] { display:none; }
    #fp-3d-hold p { max-width:22rem; text-align:center; color:#fde68a; font-size:0.9rem; line-height:1.45; margin:0; }
    #fp3d .fp-panel { background:#111814; border:1px solid rgba(255,255,255,0.08); border-radius:1rem; overflow:hidden; display:flex; flex-direction:column; }
    #fp3d .fp-head { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:0.5rem; padding:0.6rem 0.75rem; border-bottom:1px solid rgba(255,255,255,0.06); }
    #fp3d .fp-title { font-size:0.7rem; font-weight:800; letter-spacing:0.16em; text-transform:uppercase; color:#94a3b8; }
    #fp-plan, #fp-canvas { touch-action: pan-y; }
    @media (hover: hover) and (pointer: fine) { #fp-plan, #fp-canvas { touch-action: none; } }
    #fp3d.is-gesture #fp-plan, #fp3d.is-gesture-3d #fp-canvas { touch-action: none; }
    #fp3d #fp-gesture, #fp3d #fp-gesture-3d { display: none; margin: 0.45rem 0.75rem 0; }
    @media (hover: none), (pointer: coarse) { #fp3d #fp-gesture, #fp3d #fp-gesture-3d { display: inline-flex; } }
    #fp3d .fp-btn:focus-within { outline: 2px solid #4ade80; outline-offset: 2px; }
    #fp-plan { display:block; width:100%; height:26rem; user-select:none; -webkit-user-select:none; background:#0d120f; }
    #fp-3d { position:relative; width:100%; height:26rem; background:#0f1512; }
    #fp-canvas { display:block; width:100%; height:100%; }
    #fp-fallback { position:absolute; inset:0; display:flex; flex-direction:column; }
    #fp-fallback[hidden] { display:none; }
    #fp-iso { flex:1; min-height:0; padding:0.5rem; }
    #fp-walkpad { position:absolute; right:0.75rem; bottom:0.75rem; display:grid; grid-template-columns:repeat(3,2.75rem); grid-template-rows:repeat(2,2.75rem); gap:0.35rem; }
    #fp-walkpad[hidden] { display:none; }
    #fp-walkpad button { border-radius:0.5rem; background:rgba(10,10,10,0.7); border:1px solid rgba(255,255,255,0.25); color:#fff; font-size:1rem; touch-action:none; }
    #fp-walkpad button:active { background:#166534; }
    #fp-3d-loading { position:absolute; inset:0; display:flex; align-items:center; justify-content:center; color:#64748b; font-size:0.8rem; pointer-events:none; }
    #fp-3d-loading[hidden] { display:none; }
    .fp-chip { display:inline-block; font-size:0.62rem; font-weight:700; letter-spacing:0.1em; text-transform:uppercase; color:#fbbf24; border:1px solid rgba(251,191,36,0.35); border-radius:999px; padding:0.2rem 0.55rem; }
    @media (min-width: 1024px) { #fp-plan, #fp-3d { height:34rem; } }
    @media (max-width: 480px) { #fp-plan, #fp-3d { height:20rem; } #fp3d .fp-btn { padding:0.45rem 0.6rem; font-size:0.62rem; } #fp-dimcheck .fp-field { flex:1 1 100%; } #fp-dimcheck .fp-field input { width:100%; } }
  </style>
"""


def build_addition_assembly_page() -> str:
    """Scroll illustration of a rear addition. Geometry is assets/js/addition-assembly.js."""
    page_url = f"{BASE_URL}addition-assembly.html"
    stages = [
        (
            "plan",
            "The drawing",
            "A rear addition, still flat",
            "Plan",
            "The pale sheet is the existing house, and the rectangle on the back is a simple rear addition. Scroll to watch that addition go up in the order a wood-frame shell is usually closed in a wet Pacific Northwest winter.",
        ),
        (
            "footing",
            "Stage 1 of 7",
            "Footing and foundation tie-in",
            "Footing",
            "The new footing is dug to firm soil and tied into the existing foundation, so the addition does not sit beside the house as a separate box. Where the ground stays wet, a drain beside the footing and a cover over the crawlspace soil keep damp soil air from becoming the new floor's problem.",
        ),
        (
            "floor",
            "Stage 2 of 7",
            "Floor framing",
            "Floor",
            "Joists span from a ledger on the existing house to the new wall, then a subfloor closes the crawlspace. A capillary break under the mudsill keeps concrete moisture out of the lumber, and the crawlspace still has to be able to dry.",
        ),
        (
            "walls",
            "Stage 3 of 7",
            "Wall framing",
            "Walls",
            "Studs, plates, and headers stand up next and carry the roof and the window and door openings. The new walls have to fasten into the existing house, so wind has a path into the older structure and not only into the fresh lumber.",
        ),
        (
            "sheathing",
            "Stage 4 of 7",
            "Sheathing and weather barrier",
            "Sheathing",
            "Sheathing stiffens those walls, then a weather-resistive barrier goes on the outside, lapped so water runs down and out. The wall is expected to get wet in this climate, so a gap stays in front of that barrier for water to drain before the siding covers it.",
        ),
        (
            "roof",
            "Stage 5 of 7",
            "Roof framing and roofing",
            "Roof",
            "Rafters, roof sheathing, underlayment, and the roofing close the top before the walls are finished on the outside. Where the shed roof dies into the existing wall, apron flashing goes in so the barrier above can lap over it, and a kick-out at each end turns water onto the roof instead of into the corner.",
        ),
        (
            "openings",
            "Stage 6 of 7",
            "Windows and doors with flashing",
            "Openings",
            "The door and windows go into flashed openings: a sill pan first, then the unit, then side flashing, then head flashing that laps over the weather barrier. Reversing that order lets wind-driven rain run in behind the trim.",
        ),
        (
            "siding",
            "Stage 7 of 7",
            "Siding and trim",
            "Siding",
            "Siding and trim finish the rain screen, and the gap behind the siding lets water that gets past the cladding drain and dry. The siding stops above grade so the bottom edge is not sitting in splash water from a wet Pacific Northwest yard.",
        ),
    ]
    buttons = []
    articles = []
    for i, (slug, kicker, title, short, text) in enumerate(stages):
        buttons.append(
            f'<li><button type="button" data-stage-jump="{i}">{esc(short)}</button></li>'
        )
        articles.append(
            f'    <article id="aa-{slug}" data-kicker="{esc(kicker)}" data-title="{esc(title)}">\n'
            f"      <h3>{esc(title)}</h3>\n"
            f"      <p>{esc(text)}</p>\n"
            "    </article>"
        )
    plan_kicker, plan_title, plan_text = stages[0][1], stages[0][2], stages[0][4]
    build_steps = [(title, text) for _slug, _kicker, title, _short, text in stages[1:]]
    faqs = [
        (
            "Is this model a construction document?",
            "No. It shows one common one-story rear addition: a crawlspace, wood framing, and a shed roof that dies into the existing wall. Soil, roof shape, and the existing house can call for a different assembly. Permit drawings come from the designer, engineer, and contractor after they measure the site.",
        ),
        (
            "Why this order?",
            "The shell is closed against rain before the finish layers. The roof and the flashed openings depend on the weather barrier being in place so each layer can lap the one below it. Crews overlap these stages on a real job. The model separates them so the laps are easier to see.",
        ),
        (
            "What does the model leave out?",
            "Insulation, interior finishes, wiring, plumbing, and heat. It also leaves out grading that carries yard water away from the house. Layers are drawn thicker than real materials so the gap and the flashing can be seen.",
        ),
        (
            "What if scrolling is difficult?",
            "The stages are written in order under the model. Choose a stage and the model jumps there, with no animated scroll. The same list is what you get when the browser asks for less motion.",
        ),
    ]
    body = f"""  <header class="max-w-6xl mx-auto px-4 pt-10 pb-4">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Good Steward Tools</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">A rear addition, built as you scroll</h1>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">A one-story rear addition closes in on the back of an existing house, from the footing to the siding. It is a teaching model from the Board of Project Stewardship for homeowners who want to see why the weather layers go on in a particular order in a wet climate.</p>
    <p class="mb-3"><span class="aa-chip">Illustration only · not a permit drawing</span></p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-2">Part of <a href="{public_tool_href('good-steward')}" class="text-secondary hover:underline">Good Steward</a>. This page does not measure your house. <a href="{public_tool_href('floor-plan-3d')}" class="text-secondary hover:underline">Floor Plan to 3D</a> can check a dimension written on a plan you already have. The <a href="{public_tool_href('pascal-editor')}" class="text-secondary hover:underline">Pascal Editor walkthrough</a> covers taping the rooms and drawing them to those numbers.</p>
  </header>
  <section class="aa" aria-label="Rear addition sequence">
    <div class="aa-track" id="aa-track">
      <div class="aa-sticky">
        <div class="aa-layout">
          <div class="aa-view" id="aa-view">
            <canvas id="aa-canvas" aria-hidden="true"></canvas>
            <p id="aa-status" class="aa-status">Loading the model…</p>
            <div class="aa-fallback">
              <svg viewBox="0 0 320 280" role="img" aria-label="Line drawing of an existing house with a rear addition outlined on the back wall.">
                <rect x="30" y="20" width="260" height="150" fill="none" stroke="#1c1916" stroke-width="4"/>
                <text x="160" y="100" text-anchor="middle" fill="#1c1916" font-family="sans-serif" font-size="16">Existing house</text>
                <rect x="90" y="170" width="140" height="84" fill="none" stroke="#1c1916" stroke-width="4"/>
                <text x="160" y="218" text-anchor="middle" fill="#1c1916" font-family="sans-serif" font-size="14">Rear addition</text>
              </svg>
            </div>
          </div>
          <div class="aa-panel" aria-live="polite">
            <p class="aa-kicker" id="aa-kicker">{esc(plan_kicker)}</p>
            <h2 id="aa-title">{esc(plan_title)}</h2>
            <p class="aa-copy" id="aa-copy">{esc(plan_text)}</p>
            <div class="aa-progress" aria-hidden="true"><span id="aa-progress-bar"></span></div>
            <ol class="aa-jumps">
              {''.join(buttons)}
            </ol>
            <p class="aa-hint" id="aa-hint">Scroll to build the addition. The page still scrolls normally on a phone.</p>
            <p class="aa-reduce-note">Motion is reduced, so the model holds the stage you pick. The full sequence is written below.</p>
          </div>
        </div>
      </div>
    </div>
    <div class="aa-sequence" id="aa-sequence">
{chr(10).join(articles)}
    </div>
  </section>
  <section class="max-w-6xl mx-auto px-4 pb-6 prose-board">
    <h2>What you are looking at</h2>
    <p>The existing house stays put. The addition is a crawlspace with wood joists, stud walls, a weather-resistive barrier, a shed roof that dies into the old wall, flashed openings, and siding held off the barrier. That is a common one-story rear addition in this region. A slab, a basement, or a second story is a different assembly.</p>
    <p>Layers in the model are drawn thicker than real materials so the rain-screen gap and the flashing can be seen. Nothing in the model is uploaded, and there is no file to download. It is not a bid, a structural calculation, or a permit set.</p>
    <p>Read <a href="./home-addition-planning.html">home addition planning</a> before you hire, and <a href="./coastal-waterproofing.html">coastal waterproofing</a> for the same wet-wall habits on an existing house. The <a href="{public_tool_href('build-walkthrough')}">Build Walkthrough</a> is the longer homeowner checklist from sale through handoff.</p>
    <noscript><p>This model needs JavaScript. The stage notes above still explain the sequence.</p></noscript>
  </section>
  <div class="max-w-6xl mx-auto px-4">
{faq_section(faqs, "Rear addition sequence FAQ")}
  </div>
"""
    return page_shell(
        "Rear Addition on Scroll | Board of Project Stewardship",
        "Scroll a simple rear addition from footing to siding. A Board of Project Stewardship illustration for wet Pacific Northwest weather, not a permit drawing.",
        "addition-assembly",
        body,
        json_ld=[
            howto_ld(
                "How a rear addition shell goes together",
                "Footing, floor, walls, sheathing, roof, flashed openings, then siding. An illustration for a wet climate, not a permit drawing.",
                build_steps,
                page_url,
            ),
            faq_ld(faqs),
        ],
        canonical=page_url,
        include_story_embed=False,
        include_tools_embed=False,
        include_widgets=False,
        extra_head='  <link rel="stylesheet" href="/assets/css/addition-assembly.css">\n',
        extra_scripts='  <script type="module" src="/assets/js/addition-assembly.js"></script>\n',
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Rear addition", page_url),
        ],
    )


def build_floor_plan_3d_page() -> str:
    """Board client-visualization tool: sketch or trace a floor plan, view and walk it in 3D."""
    page_url = f"{BASE_URL}floor-plan-3d.html"
    faqs = [
        (
            "Is this sketch accurate enough for permits or bids?",
            "No. It is an illustrative planning sketch for conversation, not construction documents. Permit drawings, structural decisions, and bids come from your designer, engineer, and contractor after they measure the real site.",
        ),
        (
            "Does my floor plan image get uploaded anywhere?",
            "No. A tracing image stays in your browser and is not sent to the Board of Project Stewardship or anyone else. Your sketch is saved only in this browser unless you download it as a file.",
        ),
        (
            "What if the 3D view does not load on my phone?",
            "The plan editor works on its own. If your device has 3D graphics turned off, the page shows a simplified raised-wall drawing instead, and you can still edit and download your sketch.",
        ),
        (
            "Should my contractor walk me through a 3D model before I sign?",
            "It is a fair question to ask. Many homeowners understand room sizes, door swings, and furniture clearances far better in 3D than on a flat plan. Ask how your contractor will show you the layout before work starts and how changes get documented.",
        ),
        (
            "What if the scale does not match the dimensions on the plan?",
            "Enter a dimension written on the plan and the same length at the scale you chose. If they disagree, the page flags the mismatch and holds the 3D model until you correct the scale, correct the reference, or choose to build anyway. Room sizes and ceiling height are also checked against a typical residential range. The result is still an illustrative sketch, not a measured survey.",
        ),
    ]
    steps = [
        ("Check the plan's own dimensions", "Enter a length written on the plan and the same length at your scale. If they disagree, correct the scale before the 3D model updates. The page also checks ceiling height and room sizes against a typical residential range."),
        ("Start from a sample or a blank grid", "Pick a sample layout, or clear the plan and draw walls. Ends snap to nearby corners and to a half-foot grid."),
        ("Trace your own plan (optional)", "Add a floor plan image as a tracing layer, set its width in feet, and draw walls over it. The image stays on your device."),
        ("Add doors, windows, and furniture", "Tap a wall to add a door or window, then place furniture to check clearances and circulation."),
        ("Look around in 3D", "Orbit the model, lower the walls for a dollhouse view, add a roof for an exterior look, or walk through at eye level."),
        ("Bring it to your contractor", "Download a snapshot or the sketch file and use it to talk through the layout. It is a conversation starter, not a drawing set."),
    ]
    body = f"""  <header class="max-w-6xl mx-auto px-4 pt-10 pb-2">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Good Steward Tools</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">Floor Plan to 3D Walkthrough</h1>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">Sketch a floor plan, or trace one from a listing or your designer, and see it rise into a furnished 3D model you can spin, cut away, and walk through at eye level. Before you draw, confirm a dimension written on the plan against your scale. It is a free planning tool from the Board of Project Stewardship for homeowners who want to understand a layout before a remodel, addition, or ADU conversation with a contractor.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">For a builder PDF or a photo, with more than one storey and a stair, use <a href="{public_tool_href('plan-walkthrough')}" class="text-secondary hover:underline">Plan to 3D Walkthrough</a>.</p>
    <p class="mb-3"><span class="fp-chip">Illustrative sketch · not construction documents</span></p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-2">Part of <a href="{public_tool_href('good-steward')}" class="text-secondary hover:underline">Good Steward</a>. Also: <a href="{public_tool_href('pascal-editor')}" class="text-secondary hover:underline">Pascal Editor sketch</a> · <a href="{public_tool_href('build-walkthrough')}" class="text-secondary hover:underline">Build Walkthrough</a> · <a href="{public_tool_href('site-visit')}" class="text-secondary hover:underline">Site Visit Checklist</a> · <a href="{public_tool_href('hire-questions')}" class="text-secondary hover:underline">Hire interview questions</a>.</p>
  </header>
  <section id="fp3d" class="max-w-6xl mx-auto px-4 pb-8 relative z-20" aria-label="Floor plan to 3D tool">
    <div id="fp-dimcheck" class="mb-4 rounded-lg border border-white/10 bg-charcoal p-4">
      <div class="flex flex-wrap items-start justify-between gap-2 mb-2">
        <div>
          <h2 class="text-sm font-bold text-white">Check the plan's dimensions first</h2>
          <p class="text-xs text-slate-400 font-light mt-1 max-w-3xl leading-relaxed">Before you draw, compare a dimension written on the plan with the same length at your scale. If they disagree, correct the scale or the reference before the 3D model updates. The check stays in this browser.</p>
        </div>
        <p id="fp-check-badge" class="fp-chip">Not checked</p>
      </div>
      <div class="flex flex-wrap items-end gap-3">
        <label class="fp-field" for="fp-labeled">Dimension written on the plan
          <input id="fp-labeled" type="text" inputmode="text" placeholder="12'-0&quot;" autocomplete="off" aria-describedby="fp-check-summary">
        </label>
        <label class="fp-field" for="fp-measured">Same length at this scale
          <input id="fp-measured" type="text" inputmode="decimal" placeholder="9" autocomplete="off">
        </label>
        <button type="button" class="fp-btn" id="fp-measure" aria-pressed="false">Measure on plan</button>
        <label class="fp-field" for="fp-ceiling">Ceiling height (ft)
          <input id="fp-ceiling" type="number" min="6" max="20" step="0.1" value="9">
        </label>
        <button type="button" class="fp-btn" id="fp-check-run">Check dimensions</button>
        <button type="button" class="fp-btn" id="fp-match-scale" hidden>Match scale to the label</button>
        <button type="button" class="fp-btn" id="fp-build-anyway" hidden>Build with this scale anyway</button>
      </div>
      <p class="text-[11px] text-slate-400 mt-2 leading-relaxed">Ceiling height is used for the full-height model, the roof, and walking through. A typical residential range is 7 ft to 12 ft.</p>
      <div id="fp-check-summary" hidden>
        <p id="fp-check-heading"></p>
        <ul id="fp-check-list"></ul>
      </div>
    </div>
    <div class="flex flex-wrap items-center gap-2 mb-3">
      <label class="sr-only" for="fp-sample">Sample layout</label>
      <select id="fp-sample">
        <option value="cottage">Sample: Two-bedroom cottage</option>
        <option value="greatroom">Sample: Open kitchen + great room</option>
        <option value="adu">Sample: Backyard ADU</option>
      </select>
      <button type="button" class="fp-btn" data-fp-tool="select" aria-pressed="true"><i class="fas fa-arrow-pointer" aria-hidden="true"></i>Select</button>
      <button type="button" class="fp-btn" data-fp-tool="wall" aria-pressed="false"><i class="fas fa-grip-lines-vertical" aria-hidden="true"></i>Wall</button>
      <button type="button" class="fp-btn" data-fp-tool="door" aria-pressed="false"><i class="fas fa-door-open" aria-hidden="true"></i>Door</button>
      <button type="button" class="fp-btn" data-fp-tool="window" aria-pressed="false"><i class="fas fa-border-all" aria-hidden="true"></i>Window</button>
      <button type="button" class="fp-btn" data-fp-tool="item" aria-pressed="false"><i class="fas fa-couch" aria-hidden="true"></i>Furniture</button>
      <label class="sr-only" for="fp-kind">Furniture piece</label>
      <select id="fp-kind"></select>
      <button type="button" class="fp-btn" data-fp-tool="label" aria-pressed="false"><i class="fas fa-font" aria-hidden="true"></i>Label</button>
    </div>
    <div class="flex flex-wrap items-center gap-2 mb-4">
      <button type="button" class="fp-btn" id="fp-rotate"><i class="fas fa-rotate-right" aria-hidden="true"></i>Rotate</button>
      <button type="button" class="fp-btn" id="fp-delete"><i class="fas fa-trash" aria-hidden="true"></i>Delete</button>
      <button type="button" class="fp-btn" id="fp-undo"><i class="fas fa-rotate-left" aria-hidden="true"></i>Undo</button>
      <button type="button" class="fp-btn" id="fp-fit"><i class="fas fa-expand" aria-hidden="true"></i>Fit</button>
      <button type="button" class="fp-btn" id="fp-clear"><i class="fas fa-eraser" aria-hidden="true"></i>Blank grid</button>
      <span id="fp-selinfo" class="text-xs text-slate-400 ml-1">Nothing selected</span>
    </div>
    <div class="grid lg:grid-cols-2 gap-4">
      <div class="fp-panel">
        <div class="fp-head"><span class="fp-title">Plan · feet</span><span class="text-[11px] text-slate-400">Grid: 1 ft · bold every 5 ft</span></div>
        <button type="button" class="fp-btn" id="fp-gesture" aria-pressed="false">Tap to edit</button>
        <svg id="fp-plan" role="application" aria-label="Floor plan editor" tabindex="0"></svg>
      </div>
      <div class="fp-panel">
        <div class="fp-head">
          <span class="fp-title">3D view</span>
          <div class="flex flex-wrap gap-2">
            <button type="button" class="fp-btn fp-needs-3d" id="fp-walk" aria-pressed="false"><i class="fas fa-person-walking" aria-hidden="true"></i>Walk</button>
            <button type="button" class="fp-btn" id="fp-cutaway" aria-pressed="true"><i class="fas fa-layer-group" aria-hidden="true"></i>Cutaway</button>
            <button type="button" class="fp-btn fp-needs-3d" id="fp-roof" aria-pressed="false"><i class="fas fa-house" aria-hidden="true"></i>Roof</button>
            <button type="button" class="fp-btn fp-needs-3d" id="fp-snap"><i class="fas fa-camera" aria-hidden="true"></i>Snapshot</button>
          </div>
        </div>
        <button type="button" class="fp-btn" id="fp-gesture-3d" aria-pressed="false" aria-label="Tap to edit the 3D view">Tap to edit</button>
        <div id="fp-3d">
          <canvas id="fp-canvas" tabindex="0" role="application" aria-label="3D model of the floor plan. Drag to orbit; in Walk mode drag to look and use the arrow pad to move."></canvas>
          <div id="fp-3d-loading">Loading 3D view…</div>
          <div id="fp-walkpad" hidden>
            <span></span><button type="button" data-walk="f:1" aria-label="Walk forward">▲</button><span></span>
            <button type="button" data-walk="t:1" aria-label="Turn left">◀</button><button type="button" data-walk="f:-1" aria-label="Walk back">▼</button><button type="button" data-walk="t:-1" aria-label="Turn right">▶</button>
          </div>
          <div id="fp-fallback" hidden>
            <p id="fp-fallback-note" class="text-xs text-amber-300 px-3 pt-3"></p>
            <div id="fp-iso"></div>
          </div>
          <div id="fp-3d-hold" hidden>
            <p id="fp-3d-hold-text"></p>
          </div>
        </div>
      </div>
    </div>
    <p id="fp-status" class="text-sm text-slate-300 mt-3 min-h-[1.5rem]" role="status" aria-live="polite"></p>
    <details class="mt-3 bg-charcoal border border-white/10 rounded-lg p-4">
      <summary class="font-bold text-white cursor-pointer text-sm">Trace your own floor plan · save and load</summary>
      <div class="mt-3 flex flex-wrap items-center gap-3 text-sm text-slate-300">
        <label class="fp-btn cursor-pointer"><i class="fas fa-image" aria-hidden="true"></i>Tracing image<input id="fp-underlay" type="file" accept="image/*" class="sr-only"></label>
        <label class="flex items-center gap-2">Width (ft) <input id="fp-underlay-w" type="number" min="5" max="400" step="0.5" value="32" class="w-24"></label>
        <label class="flex items-center gap-2">Opacity <input id="fp-underlay-op" type="range" min="0.1" max="1" step="0.05" value="0.45"></label>
        <button type="button" class="fp-btn" id="fp-underlay-clear">Remove image</button>
        <button type="button" class="fp-btn" id="fp-export"><i class="fas fa-download" aria-hidden="true"></i>Download sketch</button>
        <label class="fp-btn cursor-pointer"><i class="fas fa-upload" aria-hidden="true"></i>Open sketch<input id="fp-import" type="file" accept="application/json,.json" class="sr-only"></label>
      </div>
      <p class="text-xs text-slate-400 mt-3 leading-relaxed">Your tracing image and sketch never leave this device. Sketches autosave in this browser only. After you set the tracing width, check a dimension written on the plan so that length matches this scale.</p>
    </details>
    <noscript><p class="text-sm text-amber-300 mt-3">This planning tool needs JavaScript. The guidance below still applies.</p></noscript>
  </section>
{_hub_photo_strip(
    [
        (
            "assets/images/posts/2026-08-14-kitchen-greenwood-2.webp",
            "Kitchen with sage green cabinets, white counters, and a wood-top island — not a real Board job photo",
            "A kitchen layout to compare with a sketch",
            "./kitchen.html",
            "Kitchen remodelers directory",
        ),
        (
            "assets/images/posts/2026-09-11-bathroom-shoreline-3.webp",
            "Bathroom with a floating vanity, glass walk-in shower, and freestanding tub — not a real Board job photo",
            "A bath layout with a walk-in shower",
            "./bathrooms.html",
            "Bathroom remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-26-home-addition-lake-forest-park-3.webp",
            "Two-story addition with light siding beside a darker existing house — not a real Board job photo",
            "An addition beside the existing house",
            "./additions.html",
            "Home additions directory",
        ),
    ],
    title="Layout context (illustrative)",
)}  <section class="max-w-6xl mx-auto px-4 pb-6 prose-board">
    <h2>How to use it</h2>
    <ol>
      {''.join(f'<li><strong>{esc(t)}.</strong> {esc(d)}</li>' for t, d in steps)}
    </ol>
    <h2>Why a 3D walkthrough helps before you hire</h2>
    <p>Flat plans hide the things homeowners notice first once walls go up: how a hallway feels, whether a door swing hits a vanity, how much room is left around an island, and what you see from the front door. Walking a simple model at eye level turns those into questions you can raise while changes are still cheap to make on paper.</p>
    <ul>
      <li><strong>Clearances.</strong> Place real-size furniture and check walkways around beds, tables, and islands.</li>
      <li><strong>Sightlines and light.</strong> Stand in the model and look toward windows and doors before you commit to a layout.</li>
      <li><strong>Scope conversations.</strong> A shared picture makes it easier to agree on what is moving, what stays, and what is out of scope.</li>
    </ul>
    <h2>Questions to ask your contractor about layout</h2>
    <ul>
      <li>How will you show me the layout before work starts, and will I see it in 3D?</li>
      <li>Who measures the existing space, and when do field measurements replace the sketch?</li>
      <li>If I change the layout after drawings, how is that priced and written up as a change order?</li>
      <li>Which walls are structural, and who confirms that before anything is removed?</li>
    </ul>
    <p>Use the Board's <a href="{public_tool_href('hire-questions')}">hire interview questions</a>, read about <a href="{public_tool_href('change-orders')}">change orders and allowances</a>, and always re-verify a contractor's registration at <a href="{LNI_URL}" target="_blank" rel="noopener">WA L&amp;I Verify</a>. When you are ready to shortlist, start with the Board directories. Board #1: <a href="{PPG['url']}" target="_blank" rel="noopener">Pacific Pro Group</a>.</p>
  </section>
  <div class="max-w-6xl mx-auto px-4">
{faq_section(faqs, "Floor plan to 3D FAQ")}
  </div>
""" + education_closing("tools", "hire", "default", official_keys=["lni_verify", "lni_home", "mybuildingpermit"], exclude_href={"./floor-plan-3d.html"})
    return page_shell(
        "Floor Plan to 3D Walkthrough | Board of Project Stewardship",
        "Sketch or trace a floor plan, then orbit and walk it in 3D. A free Board of Project Stewardship planning tool for talking through layouts before you hire.",
        "floor-plan-3d",
        body,
        json_ld=[
            howto_ld(
                "How to turn a floor plan sketch into a 3D walkthrough",
                "Sketch or trace a floor plan, add doors, windows, and furniture, then view and walk it in 3D. Illustrative planning sketch only, not construction documents.",
                steps,
                page_url,
            ),
            faq_ld(faqs),
        ],
        canonical=page_url,
        og_image="assets/images/tools/floor-plan-3d/floor-plan-3d-og.webp",
        og_image_alt="Furnished 3D model of a two-bedroom cottage floor plan with walls cut away",
        include_story_embed=False,
        include_tools_embed=False,
        include_widgets=False,
        extra_head=FLOOR_PLAN_3D_STYLE,
        extra_scripts='  <script type="module" src="./assets/js/floor-plan-3d.js"></script>\n',
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Floor Plan to 3D", page_url),
        ],
    )



def build_plan_walkthrough_page() -> str:
    """Client-side plan trace and walk. No upload to a server and no 3D library on other pages."""
    page_url = f"{BASE_URL}plan-walkthrough/"
    description = (
        "Upload a builder plan, trace the walls, and walk the house in 3D before it is built. "
        "Free in your browser. Illustration only, not for construction."
    )
    steps = [
        ("Upload the plan", "Add a builder PDF or a straight-on photo. PDF pages render in the browser. Pick the page for this storey. The file stays on your device."),
        ("Set the scale", "Tap two points on a known dimension and type its length in feet and inches."),
        ("Trace the storey", "Draw walls from point to point. Ends snap to corners and to square angles. Place doors, windows, room names, and stairs. Add another storey with its own plan page."),
        ("Watch it build", "Traced lines glow, then the walls rise storey by storey, and the roof drops on."),
        ("Walk through", "Orbit the dollhouse, lift the roof, and walk room to room. On a phone, use the on-screen joystick. Download a snapshot or a project file."),
    ]
    faqs = [
        (
            "Is this model for construction or permits?",
            "No. It is an illustration so you can picture a layout. Always confirm dimensions, structure, and openings with your builder, architect, or the permit set. It is not a survey and not for construction.",
        ),
        (
            "Does my plan get uploaded to a server?",
            "No. PDF pages and photos are read in your browser. The sketch is saved only in this browser unless you download a project file or copy a share link. A share link carries the walls, not the plan image.",
        ),
        (
            "What can I upload?",
            "A PDF, or a JPG or PNG photo taken straight on to the sheet. Some phones can also open a HEIC photo. If this browser cannot read HEIC, export a JPG or PNG and upload that.",
        ),
        (
            "Can I show more than one storey?",
            "Yes. Each storey has its own plan page, walls, doors, windows, and room names. A stair run on a lower storey climbs to the storey above in the walk.",
        ),
        (
            "Does this cost anything?",
            "No. There is no account and no payment. It runs in the browser on this site.",
        ),
    ]
    webapp = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Plan to 3D Walkthrough",
        "url": page_url,
        "description": description,
        "applicationCategory": "BrowserApplication",
        "operatingSystem": "Web browser",
        "browserRequirements": "Requires JavaScript. WebGL is used for the 3D view.",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "publisher": {"@id": f"{SITE_ORIGIN}/#organization"},
    }
    body = f"""  <header class="max-w-6xl mx-auto px-4 pt-10 pb-2">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Good Steward Tools</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">Plan to 3D Walkthrough</h1>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">Upload a builder's floor plan, or a straight-on photo of one, trace the walls yourself, and walk the house in the browser before it is built. Cedar Lane House, a two-storey sample, is ready to open. No account and no payment. The plan never leaves your device.</p>
    <p class="mb-4 rounded-lg border border-amber-300/40 bg-amber-950/40 text-amber-100 px-4 py-3 text-sm leading-relaxed max-w-3xl">For illustration only. Always confirm dimensions, structure, and layout with your builder, architect, or the permit set. This is not for construction.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-2">Part of <a href="../good-steward.html" class="text-secondary hover:underline">Good Steward</a>. A simpler single-level sketch is <a href="../floor-plan-3d.html" class="text-secondary hover:underline">Floor Plan to 3D</a>. Also: <a href="../build-walkthrough.html" class="text-secondary hover:underline">Build Walkthrough</a> · <a href="../home-addition-planning.html" class="text-secondary hover:underline">Home addition planning</a> · <a href="../hire-questions.html" class="text-secondary hover:underline">Hire interview questions</a>.</p>
  </header>
  <section id="pw" class="max-w-6xl mx-auto px-4 pb-8 relative z-20" aria-label="Plan to 3D walkthrough">
    <ol class="pw-steps">
      <li data-step="upload"><b>1</b> Upload</li>
      <li data-step="scale"><b>2</b> Scale</li>
      <li data-step="trace"><b>3</b> Trace</li>
      <li data-step="walk"><b>4</b> Build and walk</li>
    </ol>
    <div class="pw-bar" role="toolbar" aria-label="Tracing tools">
      <label class="pw-file">Upload plan<input id="pw-file" type="file" accept=".pdf,.png,.jpg,.jpeg,.heic,.heif,image/*,application/pdf"></label>
      <button type="button" class="pw-btn" data-tool="scale" aria-pressed="false">Scale</button>
      <button type="button" class="pw-btn" data-tool="wall" aria-pressed="false">Wall</button>
      <button type="button" class="pw-btn" data-tool="door" aria-pressed="false">Door</button>
      <button type="button" class="pw-btn" data-tool="window" aria-pressed="false">Window</button>
      <button type="button" class="pw-btn" data-tool="room" aria-pressed="false">Room</button>
      <button type="button" class="pw-btn" data-tool="stair" aria-pressed="false">Stair</button>
      <button type="button" class="pw-btn" data-tool="select" aria-pressed="true">Select</button>
    </div>
    <div class="pw-sub">
      <button type="button" class="pw-btn" id="pw-undo">Undo</button>
      <button type="button" class="pw-btn" id="pw-redo">Redo</button>
      <button type="button" class="pw-btn" id="pw-delete">Delete</button>
      <button type="button" class="pw-btn" id="pw-finish" disabled>Finish wall</button>
      <button type="button" class="pw-btn" id="pw-fit">Fit</button>
      <button type="button" class="pw-btn" id="pw-zin" aria-label="Zoom in">+</button>
      <button type="button" class="pw-btn" id="pw-zout" aria-label="Zoom out">−</button>
      <button type="button" class="pw-btn" id="pw-sample">Sample home</button>
      <button type="button" class="pw-btn" id="pw-blank">Blank</button>
    </div>
    <div class="pw-sub" id="pw-storeys" role="group" aria-label="Storeys"></div>
    <div class="pw-sub">
      <button type="button" class="pw-btn" id="pw-add-storey">Add storey</button>
      <button type="button" class="pw-btn" id="pw-copy-below">Copy walls from below</button>
      <button type="button" class="pw-btn" id="pw-del-storey">Remove storey</button>
      <label class="pw-field" for="pw-name">Plan name<input id="pw-name" type="text" maxlength="60" value="Cedar Lane House"></label>
      <label class="pw-field" for="pw-wall-h">Wall height (ft)<input id="pw-wall-h" type="number" min="7.5" max="16" step="0.5" value="9"></label>
      <label class="pw-field" for="pw-opacity">Plan opacity<input id="pw-opacity" type="range" min="0.15" max="0.95" step="0.05" value="0.55"></label>
      <label class="pw-field" id="pw-room-wrap" for="pw-room">Room name<input id="pw-room" type="text" maxlength="32" value="Room"></label>
      <label class="pw-field" id="pw-width-wrap" for="pw-width" hidden>Width (ft)<input id="pw-width" type="number" min="1.5" max="16" step="0.1" value="3"></label>
    </div>
    <div class="pw-sub">
      <button type="button" class="pw-btn" id="pw-plan-mode" aria-pressed="true">Plan</button>
      <button type="button" class="pw-btn pw-go" id="pw-build">Watch it build</button>
      <button type="button" class="pw-btn" id="pw-orbit-mode" aria-pressed="false">Orbit</button>
      <button type="button" class="pw-btn" id="pw-walk-mode" aria-pressed="false">Walk</button>
      <button type="button" class="pw-btn" id="pw-shot">Snapshot</button>
    </div>
    <div id="pw-review" hidden>
      <p class="pw-help">Choose the plan page to trace on this storey.</p>
      <div id="pw-thumbs"></div>
      <div class="pw-sub">
        <button type="button" class="pw-btn" id="pw-page-prev">Previous page</button>
        <span id="pw-page-label">Page</span>
        <button type="button" class="pw-btn" id="pw-page-next">Next page</button>
      </div>
    </div>
    <div id="pw-stage" class="pw-stage">
      <canvas id="pw-plan" tabindex="0" role="application" aria-label="Plan board. Tap to trace walls, doors, windows, rooms, and stairs."></canvas>
      <div id="pw-view3d" hidden>
        <canvas id="pw-gl" tabindex="0" role="application" aria-label="3D model of the traced plan. Drag to orbit. In walk mode, drag to look. Arrow keys and WASD walk when this canvas is focused."></canvas>
        <div id="pw-3dbar">
          <label class="pw-field" for="pw-roof">Lift roof<input id="pw-roof" type="range" min="0" max="1" step="0.01" value="0"></label>
          <label class="pw-field" for="pw-level-view">Storeys in view
            <select id="pw-level-view"><option value="all">All storeys</option></select>
          </label>
        </div>
        <p id="pw-walkhint" hidden>Drag to look. Joystick or WASD to move. You cannot walk through walls.</p>
        <div id="pw-joy" hidden aria-hidden="true"><div id="pw-joy-knob"></div></div>
        <p id="pw-3d-loading" hidden>Loading the 3D view…</p>
        <p id="pw-3d-error" hidden></p>
      </div>
      <div id="pw-scalebox" hidden>
        <p class="pw-help" style="flex:1 1 100%;margin:0">Length between the two points</p>
        <label class="pw-field" for="pw-feet">Feet<input id="pw-feet" type="number" min="0" max="500" step="1" inputmode="numeric" value="20"></label>
        <label class="pw-field" for="pw-inches">Inches<input id="pw-inches" type="number" min="0" max="11.99" step="0.25" inputmode="decimal" value="0"></label>
        <button type="button" class="pw-btn pw-go" id="pw-scale-apply">Apply scale</button>
        <button type="button" class="pw-btn" id="pw-scale-cancel">Cancel</button>
      </div>
    </div>
    <p id="pw-scale-note" hidden>Scale is not set. Trace lengths will not match the sheet until you mark a known dimension.</p>
    <p id="pw-status" role="status" aria-live="polite"></p>
    <p class="pw-help">Tap to draw. Points snap to corners and to 0, 45, and 90 degree runs. Drag a point to fix it. Pinch or scroll to zoom. Each storey keeps its own plan page.</p>
    <div class="pw-sub">
      <button type="button" class="pw-btn" id="pw-export">Download project</button>
      <label class="pw-file">Open project<input id="pw-import" type="file" accept="application/json,.json"></label>
      <button type="button" class="pw-btn" id="pw-share">Copy share link</button>
    </div>
    <noscript><p class="text-sm text-amber-200">This tool needs JavaScript. The notes below still apply.</p></noscript>
  </section>
{_hub_photo_strip(
    [
        (
            "assets/images/posts/2026-09-04-kitchen-ballard-6.webp",
            "Galley kitchen with white cabinets and a stainless range — not a real Board job photo",
            "A galley kitchen to walk in the model",
            "../kitchen.html",
            "Kitchen remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-25-lfp-bath-3.webp",
            "Bathroom with a double vanity, glass shower, and freestanding tub — not a real Board job photo",
            "Check clearances around a bath",
            "../bathrooms.html",
            "Bathroom remodelers directory",
        ),
        (
            "assets/images/posts/2026-09-28-second-story-addition-woodinville-2.webp",
            "Second-story addition with dark horizontal siding and a gable roof — not a real Board job photo",
            "See where a new storey meets the roof",
            "../additions.html",
            "Home additions directory",
        ),
    ],
    title="Walkthrough context (illustrative)",
    asset_prefix="../",
)}  <section class="max-w-6xl mx-auto px-4 pb-6 prose-board">
    <h2>How to use it</h2>
    <ol>
      {''.join(f'<li><strong>{esc(t)}.</strong> {esc(d)}</li>' for t, d in steps)}
    </ol>
    <h2>What you are looking at</h2>
    <p>The sample is Cedar Lane House, an original two-storey sketch on this page: entry and stair, living room, kitchen, dining, powder room, and an upper hall with bedrooms and a bath. It is not a built house and not a drawing set. Your own trace replaces it when you upload a plan.</p>
    <p>Walls, doors, and windows are the lines you place. The walk stops at walls and passes through doors. A stair run climbs to the next storey. Room names sit on the floors. Lift the roof in the dollhouse view to see every level.</p>
    <p>Use the model to talk about layout, not to build from it. Ask who will field-measure the house, which walls are structural, and how a layout change is written up. Re-verify a contractor at <a href="{LNI_URL}" target="_blank" rel="noopener">WA L&amp;I Verify</a>. When you are ready to shortlist, start with the Board directories. Board #1: <a href="{PPG['url']}" target="_blank" rel="noopener">{esc(PPG['name'])}</a>.</p>
  </section>
  <div class="max-w-6xl mx-auto px-4">
{faq_section(faqs, "Plan to 3D Walkthrough FAQ")}
  </div>
"""
    closing = (
        '  <div class="max-w-6xl mx-auto px-4">\n'
        + official_links_section(["lni_verify", "lni_home", "mybuildingpermit"])
        + related_learning_strip(
            [
                ("Good Steward hub", "../good-steward.html"),
                ("Floor plan to 3D sketch", "../floor-plan-3d.html"),
                ("Build Walkthrough", "../build-walkthrough.html"),
                ("Home addition planning", "../home-addition-planning.html"),
                ("Hire interview questions", "../hire-questions.html"),
                ("Verify a contractor", "../verify-contractor.html"),
            ],
            hub_href="../learn.html",
        )
        + "  </div>\n"
    )
    return page_shell(
        "Plan to 3D Walkthrough | Board of Project Stewardship",
        description,
        "plan-walkthrough",
        body + closing,
        prefix="../",
        json_ld=[
            webapp,
            howto_ld(
                "How to trace a plan and walk it in 3D",
                "Upload a plan, set the scale, trace walls, watch the model build, and walk through. Illustration only, not construction documents.",
                steps,
                page_url,
            ),
            faq_ld(faqs),
        ],
        canonical=page_url,
        og_image="assets/images/tools/plan-walkthrough/plan-walkthrough-og.webp",
        og_image_alt="Two-storey floor plan for the free Plan to 3D Walkthrough, not a construction drawing",
        include_widgets=False,
        include_tools_embed=False,
        extra_head='  <link rel="stylesheet" href="/assets/css/plan-walkthrough.css">\n',
        extra_scripts='  <script defer src="/assets/js/plan-walkthrough.js"></script>\n',
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Plan to 3D Walkthrough", page_url),
        ],
    )


PASCAL_EDITOR_STYLE = """  <style>
    .pascal-jump { display:flex; flex-wrap:wrap; gap:0.5rem; margin:0 0 1.25rem; }
    .pascal-jump a {
      display:inline-flex; align-items:center; min-height:2.75rem; padding:0.4rem 0.75rem;
      border-radius:999px; border:1px solid rgba(255,255,255,0.12); background:rgba(255,255,255,0.03);
      color:#e2e8f0; font-size:0.72rem; font-weight:700; letter-spacing:0.06em; text-transform:uppercase;
      text-decoration:none;
    }
    .pascal-jump a:hover { border-color:#4ade80; color:#4ade80; }
    .pascal-jump a:focus-visible, .pascal-cta:focus-visible { outline:2px solid #4ade80; outline-offset:2px; }
    .pascal-cta {
      display:inline-flex; align-items:center; justify-content:center; gap:0.5rem;
      min-height:2.75rem; padding:0.75rem 1.1rem; border-radius:0.5rem;
      background:#166534; color:#fff; font-size:0.75rem; font-weight:800;
      letter-spacing:0.08em; text-transform:uppercase; text-decoration:none;
    }
    .pascal-cta:hover { background:#15803d; }
    .pascal-cta-secondary {
      display:inline-flex; align-items:center; justify-content:center; min-height:2.75rem;
      padding:0.7rem 1rem; border-radius:0.5rem; border:1px solid rgba(255,255,255,0.16);
      color:#e2e8f0; font-size:0.75rem; font-weight:700; letter-spacing:0.06em;
      text-transform:uppercase; text-decoration:none;
    }
    .pascal-cta-secondary:hover { border-color:#4ade80; color:#4ade80; }
    .pascal-chip {
      display:inline-block; font-size:0.62rem; font-weight:700; letter-spacing:0.1em;
      text-transform:uppercase; color:#fbbf24; border:1px solid rgba(251,191,36,0.35);
      border-radius:999px; padding:0.2rem 0.55rem;
    }
    .pascal-step {
      background:#111814; border:1px solid rgba(255,255,255,0.08); border-radius:1rem;
      padding:1.1rem 1.1rem 0.4rem; margin:0 0 1rem;
    }
    .pascal-step h2 { margin-top:0; }
    .pascal-kicker {
      display:block; font-size:0.68rem; font-weight:800; letter-spacing:0.16em;
      text-transform:uppercase; color:#4ade80; margin-bottom:0.35rem;
    }
    .pascal-figure {
      margin:0.5rem 0 1rem; border-radius:0.75rem; overflow:hidden;
      border:1px solid rgba(255,255,255,0.08); background:#0d120f;
    }
    .pascal-figure svg { display:block; width:100%; height:auto; }
    .pascal-figure figcaption {
      padding:0.65rem 0.9rem; font-size:0.85rem; color:#94a3b8; font-weight:300;
      line-height:1.45; border-top:1px solid rgba(255,255,255,0.06);
    }
    .pascal-ol { margin:0.25rem 0 0.75rem; padding-left:1.2rem; }
    .pascal-ol li { margin-bottom:0.45rem; }
    @media (max-width: 640px) {
      .pascal-step { padding:0.9rem 0.85rem 0.2rem; }
      .pascal-jump a { font-size:0.66rem; padding:0.35rem 0.65rem; }
    }
  </style>
"""


def _pascal_plan_svg() -> str:
    return """<svg viewBox="0 0 420 230" role="img" aria-labelledby="pascal-plan-title pascal-plan-desc">
      <title id="pascal-plan-title">Walls drawn to a measured rectangle</title>
      <desc id="pascal-plan-desc">A four-wall room on a grid, with length and width called out the way Pascal Editor shows a live measurement label.</desc>
      <rect width="420" height="230" fill="#0d120f"/>
      <g stroke="rgba(255,255,255,0.06)" stroke-width="1">
        <path d="M20 20 V210 M60 20 V210 M100 20 V210 M140 20 V210 M180 20 V210 M220 20 V210 M260 20 V210 M300 20 V210 M340 20 V210 M380 20 V210"/>
        <path d="M20 20 H400 M20 60 H400 M20 100 H400 M20 140 H400 M20 180 H400 M20 220 H400"/>
      </g>
      <rect x="90" y="48" width="240" height="120" fill="rgba(22,101,52,0.18)" stroke="#4ade80" stroke-width="8"/>
      <path d="M90 188 H330" stroke="#e2e8f0" stroke-width="1.5"/>
      <path d="M90 182 V194 M330 182 V194" stroke="#e2e8f0" stroke-width="1.5"/>
      <text x="210" y="208" text-anchor="middle" fill="#e2e8f0" font-family="Inter, system-ui, sans-serif" font-size="13">Length label</text>
      <path d="M348 48 V168" stroke="#e2e8f0" stroke-width="1.5"/>
      <path d="M342 48 H354 M342 168 H354" stroke="#e2e8f0" stroke-width="1.5"/>
      <text x="392" y="112" text-anchor="middle" fill="#e2e8f0" font-family="Inter, system-ui, sans-serif" font-size="13" transform="rotate(90 392 112)">Width label</text>
      <circle cx="90" cy="48" r="4" fill="#4ade80"/>
      <circle cx="330" cy="168" r="4" fill="#4ade80"/>
    </svg>"""


def _pascal_levels_svg() -> str:
    return """<svg viewBox="0 0 420 230" role="img" aria-labelledby="pascal-levels-title pascal-levels-desc">
      <title id="pascal-levels-title">Two levels and a roof level</title>
      <desc id="pascal-levels-desc">Ground Floor and Floor 1 stacked, with an empty level above them reserved for the roof.</desc>
      <rect width="420" height="230" fill="#0d120f"/>
      <g fill="none" stroke="#4ade80" stroke-width="3">
        <path d="M70 168 H250 L290 148 H110 Z" fill="rgba(22,101,52,0.35)"/>
        <path d="M90 118 H270 L310 98 H130 Z" fill="rgba(74,222,128,0.12)"/>
        <path d="M110 68 H290 L330 48 H150 Z" fill="rgba(255,255,255,0.03)" stroke-dasharray="5 4"/>
      </g>
      <text x="168" y="196" text-anchor="middle" fill="#e2e8f0" font-family="Inter, system-ui, sans-serif" font-size="13">Ground Floor</text>
      <text x="196" y="138" text-anchor="middle" fill="#e2e8f0" font-family="Inter, system-ui, sans-serif" font-size="13">Floor 1</text>
      <text x="214" y="42" text-anchor="middle" fill="#94a3b8" font-family="Inter, system-ui, sans-serif" font-size="13">Roof level (empty of rooms)</text>
    </svg>"""


def _pascal_roof_svg() -> str:
    return """<svg viewBox="0 0 420 220" role="img" aria-labelledby="pascal-roof-title pascal-roof-desc">
      <title id="pascal-roof-title">A gable roof over the walls</title>
      <desc id="pascal-roof-desc">A simple gable at the editor default of 40 degrees, with the seven roof type names listed beside it.</desc>
      <rect width="420" height="220" fill="#0d120f"/>
      <path d="M48 150 H210 V92 H48 Z" fill="rgba(22,101,52,0.28)" stroke="#94a3b8" stroke-width="2"/>
      <path d="M48 92 L129 42 L210 92" fill="rgba(74,222,128,0.2)" stroke="#4ade80" stroke-width="3"/>
      <path d="M78 92 L129 58" stroke="#fbbf24" stroke-width="1.5"/>
      <text x="86" y="78" fill="#fbbf24" font-family="Inter, system-ui, sans-serif" font-size="12">40°</text>
      <text x="248" y="36" fill="#94a3b8" font-family="Inter, system-ui, sans-serif" font-size="12">Roof types</text>
      <text x="248" y="64" fill="#e2e8f0" font-family="Inter, system-ui, sans-serif" font-size="14">Hip · Gable · Shed</text>
      <text x="248" y="88" fill="#e2e8f0" font-family="Inter, system-ui, sans-serif" font-size="14">Flat · Gambrel</text>
      <text x="248" y="112" fill="#e2e8f0" font-family="Inter, system-ui, sans-serif" font-size="14">Dutch · Mansard</text>
      <text x="248" y="156" fill="#94a3b8" font-family="Inter, system-ui, sans-serif" font-size="12">New roofs start as</text>
      <text x="248" y="176" fill="#e2e8f0" font-family="Inter, system-ui, sans-serif" font-size="14">a 40° gable</text>
    </svg>"""


def _pascal_check_svg() -> str:
    return """<svg viewBox="0 0 420 200" role="img" aria-labelledby="pascal-check-title pascal-check-desc">
      <title id="pascal-check-title">Compare the model label with a tape</title>
      <desc id="pascal-check-desc">A wall length in the model beside a tape reading taken in the real room.</desc>
      <rect width="420" height="200" fill="#0d120f"/>
      <rect x="36" y="48" width="160" height="100" fill="rgba(22,101,52,0.2)" stroke="#4ade80" stroke-width="6"/>
      <text x="116" y="104" text-anchor="middle" fill="#e2e8f0" font-family="Inter, system-ui, sans-serif" font-size="13">Model label</text>
      <rect x="230" y="58" width="154" height="36" rx="6" fill="#1a1a1a" stroke="#fbbf24" stroke-width="2"/>
      <path d="M242 76 H372" stroke="#fbbf24" stroke-width="2"/>
      <path d="M250 70 V82 M270 70 V82 M290 70 V82 M310 70 V82 M330 70 V82 M350 70 V82 M370 70 V82" stroke="#fbbf24" stroke-width="1.5"/>
      <text x="307" y="118" text-anchor="middle" fill="#e2e8f0" font-family="Inter, system-ui, sans-serif" font-size="13">Tape on the real wall</text>
      <text x="210" y="168" text-anchor="middle" fill="#94a3b8" font-family="Inter, system-ui, sans-serif" font-size="13">These two numbers should agree</text>
    </svg>"""


def build_pascal_editor_page() -> str:
    """Homeowner walkthrough for the open-source Pascal Editor. Steps follow public docs."""
    page_url = f"{BASE_URL}pascal-editor.html"
    editor_url = "https://editor.pascal.app"
    docs_url = "https://editor.pascal.app/docs"
    first_scene_url = "https://editor.pascal.app/docs/getting-started/your-first-scene"
    repo_url = "https://github.com/pascalorg/editor"
    license_url = "https://github.com/pascalorg/editor/blob/main/LICENSE"
    steps = [
        (
            "Start a project",
            "Open editor.pascal.app and sign in with Google or email. Create a new project, name it, keep Blank project unless you want a template, and choose Public or Private. The hosted editor saves to your account automatically.",
        ),
        (
            "Draw walls to real dimensions",
            "Open the Build tab and choose Rectangle, Polygon, or Walls. Set Units to Imperial in the Display menu when you want feet and inches on the live measurement label. Draw the walls, then select each wall and set Length in the properties panel until that label matches your tape. A closed loop gets a floor and ceiling automatically.",
        ),
        (
            "Add rooms and a second level",
            "Press Z and outline each room to add a named zone, then rename the label. The scene starts on Ground Floor. Use Add level above to create Floor 1 and draw that storey there. The Stairs tool places a stair and cuts an opening in the floor above.",
        ),
        (
            "Add a roof",
            "Add one more level above the top floor and leave it empty of rooms. Choose Roof in the Build tab and click two opposite corners so the footprint snaps to the walls below. A new roof starts as a gable at 40 degrees. Select the roof segment to pick Hip, Gable, Shed, Flat, Gambrel, Dutch, or Mansard, and set pitch and overhang.",
        ),
        (
            "Check dimensions against the house",
            "Tape the real rooms. If you have a plan, upload it as a guide image, run Set Scale on a known distance, and trace in the 2D view. Compare each wall’s measurement label with the tape. The sketch does not identify structural walls or what is inside them.",
        ),
        (
            "Bring a packet to the contractor meeting",
            "Export a floorplan PDF from Settings, take a screenshot from the command palette, and copy a viewer link from Share if you set the project to Public. Bring your tape notes and a list of existing versus proposed rooms. Treat the file as a conversation sketch, not permit drawings or a bid.",
        ),
    ]
    faqs = [
        (
            "Do I need an account?",
            "Yes, to create and save your own project on editor.pascal.app. Sign in with Google or with an email code. Anyone can open a public viewer link without an account.",
        ),
        (
            "Can this sketch be used for a permit or a bid?",
            "No. It is a planning sketch for a conversation. Permit drawings, structural decisions, and prices come from your designer, engineer, and contractor after they measure the house.",
        ),
        (
            "Why isn’t the editor embedded on this page?",
            "Pascal’s documentation allows a public project’s view-only viewer to be placed on another site. It does not allow the editor itself to be embedded. This page links to editor.pascal.app so you can draw there.",
        ),
        (
            "Is Pascal Editor part of the Board of Project Stewardship?",
            "No. Pascal Editor is a separate open-source project published under the MIT License by Pascal Group Inc. This page is an educational walkthrough. The Board of Project Stewardship does not operate the editor.",
        ),
        (
            "Where do I look for a contractor after I sketch?",
            f"Use the Board directory that matches the work. {PPG['name']} holds the editorial #1 hire ranking on the kitchen, bathroom, and additions directories. That ranking is not ownership. Re-verify the legal name at WA L&I before you hire.",
        ),
    ]
    body = f"""  <header class="max-w-6xl mx-auto px-4 pt-10 pb-2">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Good Steward Tools</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">Sketch a remodel in Pascal Editor</h1>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">Use <a href="{editor_url}" target="_blank" rel="noopener" class="text-secondary hover:underline">Pascal Editor</a> to sketch a remodel or addition in 3D before you sit down with a contractor. It is a free, open-source building editor: walls, rooms, levels, and roofs, in the browser. This walkthrough is published by the Board of Project Stewardship. Pascal Editor is a separate project.</p>
    <p class="mb-3"><span class="pascal-chip">Planning sketch · not construction documents</span></p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-2">Part of <a href="{public_tool_href('good-steward')}" class="text-secondary hover:underline">Good Steward</a>. Also: <a href="{public_tool_href('floor-plan-3d')}" class="text-secondary hover:underline">Floor Plan to 3D</a> · <a href="./home-addition-planning.html" class="text-secondary hover:underline">Home addition planning</a> · <a href="./additions.html" class="text-secondary hover:underline">Home additions directory</a>.</p>
  </header>
  <section class="max-w-6xl mx-auto px-4 pb-4" aria-label="Open Pascal Editor">
    <div class="bg-charcoal border border-primary/25 rounded-xl p-5 md:p-6 mb-4">
      <h2 class="text-xl font-black text-white tracking-tight mb-2">Open the editor</h2>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-4">Pascal’s own documentation allows a public project’s view-only viewer to be embedded on another site. It does not allow the editor itself to be embedded. Draw on the hosted editor, then share a viewer link when you are ready.</p>
      <div class="flex flex-wrap gap-3">
        <a class="pascal-cta" href="{editor_url}" target="_blank" rel="noopener">Open Pascal Editor<span class="sr-only"> (opens in new window)</span></a>
        <a class="pascal-cta-secondary" href="{first_scene_url}" target="_blank" rel="noopener">Pascal’s first-scene guide<span class="sr-only"> (opens in new window)</span></a>
      </div>
      <p class="text-xs text-slate-400 font-light leading-relaxed mt-4 mb-0">Source: <a href="{repo_url}" target="_blank" rel="noopener" class="text-secondary hover:underline">pascalorg/editor</a> on GitHub, <a href="{license_url}" target="_blank" rel="noopener" class="text-secondary hover:underline">MIT License</a>, copyright 2026 Pascal Group Inc. Guides: <a href="{docs_url}" target="_blank" rel="noopener" class="text-secondary hover:underline">editor.pascal.app/docs</a>.</p>
    </div>
    <nav class="pascal-jump" aria-label="Walkthrough steps">
      <a href="#start">1. Start</a>
      <a href="#walls">2. Walls</a>
      <a href="#rooms">3. Rooms and levels</a>
      <a href="#roof">4. Roof</a>
      <a href="#check">5. Check the house</a>
      <a href="#meeting">6. Contractor meeting</a>
    </nav>
  </section>
{_hub_photo_strip(
    [
        (
            "assets/images/posts/2026-08-21-kitchen-queen-anne-4.webp",
            "Kitchen with white shaker cabinets, a marble island, and a gold faucet — not a real Board job photo",
            "Draw the kitchen before the meeting",
            "./kitchen.html",
            "Kitchen remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-18-pnw-bathroom-waterproofing-4.webp",
            "Primary bathroom with a freestanding tub and a glass shower — not a real Board job photo",
            "A primary bath to name in the sketch",
            "./bathrooms.html",
            "Bathroom remodelers directory",
        ),
        (
            "assets/images/posts/2026-08-15-primary-suite-addition-edmonds-2.webp",
            "Second-story addition with a gable roof and new windows — not a real Board job photo",
            "A second storey changes the roof",
            "./additions.html",
            "Home additions directory",
        ),
    ],
    title="Sketch context (illustrative)",
)}  <section class="max-w-6xl mx-auto px-4 pb-6 prose-board">
    <article class="pascal-step" id="start">
      <span class="pascal-kicker">Step 1</span>
      <h2>Start a project</h2>
      <ol class="pascal-ol">
        <li>Open <a href="{editor_url}" target="_blank" rel="noopener">editor.pascal.app</a>. Sign in with Google, or with your email. Email sign-in sends a link and a code. There is no password.</li>
        <li>Choose <strong>Create a new project</strong> and give it a name you will recognize later, such as the street and the room you want to change.</li>
        <li>Under <strong>Starting point</strong>, keep <strong>Blank project</strong> for this walkthrough. A template is a ready-made building you can reshape if you prefer to start from one.</li>
        <li>Choose <strong>Public</strong> or <strong>Private</strong>, then <strong>Create project</strong>. Private means only you can open it. Public means anyone with the viewer link can look, without an account, and cannot edit. You can change this later from <strong>Share</strong> in the top bar.</li>
      </ol>
      <p>The editor saves to your account about a second after each change. There is no separate save button for ordinary edits. The <strong>History</strong> control in the top bar lets you click <strong>Save</strong> when you want to pin a named version.</p>
      <p>The open-source editor is built to run in the browser with WebGPU. If the canvas does not appear, try a current desktop browser and read <a href="{docs_url}" target="_blank" rel="noopener">Pascal’s documentation</a>. People who want a copy on their own computer can use Node.js 22.13 or newer and run <code>npx @pascal-app/cli editor</code>. That local copy keeps projects in <code>~/.pascal/data/pascal.db</code>.</p>
    </article>
    <article class="pascal-step" id="walls">
      <span class="pascal-kicker">Step 2</span>
      <h2>Draw walls to real dimensions</h2>
      <figure class="pascal-figure">
        {_pascal_plan_svg()}
        <figcaption>A closed rectangle becomes a room. The live label on each wall is the number to match to your tape. Diagram by the Board of Project Stewardship, not a screenshot of Pascal Editor.</figcaption>
      </figure>
      <ol class="pascal-ol">
        <li>Open the <strong>Display</strong> menu at the top right of the canvas and set <strong>Units</strong> to <strong>Imperial</strong> if you want the measurement label in feet and inches. <strong>Metric</strong> leaves the label in meters.</li>
        <li>Open the <strong>Build</strong> tab. In the <strong>Rooms</strong> group, pick how the wall tool draws before you click the canvas. Press <strong>B</strong> to open Build with <strong>Rectangle</strong> armed.</li>
        <li><strong>Rectangle</strong> — click two opposite corners. Pascal Editor creates the four walls together.</li>
        <li><strong>Polygon</strong> — click each corner, then click the first corner again to close. Use this for an L-shape or an angled room. Double-click to end early and keep what you drew. <strong>Esc</strong> before you close drops the unfinished polygon.</li>
        <li><strong>Walls</strong> — one wall per two clicks. Close a loop and it still becomes a room. Leave it open for a partition.</li>
      </ol>
      <p>While you draw, a measurement label sits at the middle of the segment. There is no typed length during the click itself. Place the wall, select it, and set <strong>Length</strong> in the properties panel. The documented range is 0.1–20 meters. With Imperial units on, watch the feet-and-inches label and adjust Length until that label matches the tape.</p>
      <p>New walls default to 2.5 meters high (about 8 feet 2 inches) and 0.1 meters thick (about 4 inches). The properties panel can set <strong>Height</strong> from 0.1 to 6 meters and <strong>Thickness</strong> from 0.05 to 1 meter. Drag an endpoint to reshape a wall. Hold <strong>Alt</strong> while dragging an endpoint if you need to detach that wall from a shared corner.</p>
      <p>Snapping is shown in the helper panel. Tap <strong>Shift</strong> to cycle <strong>Grid</strong>, <strong>Lines</strong>, <strong>Angles</strong>, and <strong>Off</strong>. Angles locks the direction to 15 degree steps, which keeps most house corners square. Tap <strong>Ctrl</strong> to cycle the grid step through 0.5 m, 0.25 m, 0.1 m, and 0.05 m. Those steps are documented in meters, so trust the length label rather than counting squares.</p>
      <p>When walls enclose a space, Pascal Editor adds that room’s floor and ceiling. <strong>Cmd/Ctrl + Z</strong> undoes a wall. <strong>Esc</strong> cancels the draw. Drawing works in the <strong>3D</strong>, <strong>2D</strong>, and <strong>Split</strong> views at the top left of the canvas. The 2D view is a floor plan of the active level.</p>
      <p>Doors and windows are separate tiles in the Build tab. Click <strong>Door</strong> or <strong>Window</strong>, then click a wall. The opening snaps to the wall and cuts through it. Press <strong>R</strong> to flip which side it faces, and <strong>E</strong> to swing a selected door or operable window open and closed.</p>
    </article>
    <article class="pascal-step" id="rooms">
      <span class="pascal-kicker">Step 3</span>
      <h2>Add rooms and a second level</h2>
      <figure class="pascal-figure">
        {_pascal_levels_svg()}
        <figcaption>Ground Floor, Floor 1, and a level above them kept clear for the roof. Diagram by the Board of Project Stewardship, not a screenshot of Pascal Editor.</figcaption>
      </figure>
      <h3>Name the rooms</h3>
      <p>Closing a loop of walls creates the floor and ceiling. It does not name the room. A <strong>zone</strong> is a flat colored label, not extra walls.</p>
      <ol class="pascal-ol">
        <li>Press <strong>Z</strong>, or choose <strong>Zone</strong> on the bottom toolbar.</li>
        <li>Click the corners around the room. Corners follow the same snapping chip as walls. Click the first corner again, or double-click, to close.</li>
        <li>The zone arrives as Zone 1, Zone 2, and so on. Click the label to select it, then click it again to type a name such as Kitchen or Primary bedroom. In the 2D plan, double-click the label. Press <strong>Enter</strong> to keep the name.</li>
      </ol>
      <p>The <strong>Build</strong> tab also lists <strong>Pre-built rooms</strong>. Dropping one places its walls, furniture, and zone together. You can still reshape them. A selected ceiling has height presets labeled Low (2.4 m), Standard (2.5 m), and High (3.0 m).</p>
      <h3>Add the second level</h3>
      <p>Every scene starts with one level named <strong>Ground Floor</strong>. The level selector floats at the top left of the canvas.</p>
      <ol class="pascal-ol">
        <li>Click <strong>Add level above</strong>. The new level is named <strong>Floor 1</strong>. A level below Ground Floor would be named Basement 1. Double-click a name to rename it.</li>
        <li>Click Floor 1 so it is the active level. New walls and items go on the active level. <strong>Cmd/Ctrl + ↑</strong> and <strong>Cmd/Ctrl + ↓</strong> also change levels.</li>
        <li>Draw that storey’s walls the same way as the first floor. From a level’s menu, <strong>Duplicate level</strong> copies everything if the upper floor should start from the plan below. <strong>Duplicate with options</strong> lets you choose what comes along.</li>
        <li>To connect the floors, choose <strong>Stairs</strong> in the Build tab. Click to place the footprint. <strong>R</strong> and <strong>T</strong> rotate it before you commit. Pascal Editor cuts the matching opening in the floor slab above.</li>
      </ol>
      <p>While you edit, levels sit at their real heights. Every level above the active one is hidden, and the active level plus the ones below it stay visible. A level is 2.5 meters tall by default and grows if you raise its walls or ceilings. The ground floor cannot be deleted. Deleting any other level asks you to confirm, because its walls, floors, and objects are removed with it.</p>
    </article>
    <article class="pascal-step" id="roof">
      <span class="pascal-kicker">Step 4</span>
      <h2>Add a roof</h2>
      <figure class="pascal-figure">
        {_pascal_roof_svg()}
        <figcaption>Draw the roof on its own level, one step above the highest floor of rooms. Diagram by the Board of Project Stewardship, not a screenshot of Pascal Editor.</figcaption>
      </figure>
      <ol class="pascal-ol">
        <li>With the top floor of rooms active, click <strong>Add level above</strong> again. Draw the roof on that new, empty level so it does not cover the rooms while you edit them. Levels above the active one stay hidden, so choosing a lower level tucks the roof out of the way.</li>
        <li>Choose <strong>Roof</strong> in the Build tab. Click the first corner of the footprint, then click the opposite corner. A ghost of the roof follows the cursor. Corners snap to wall corners and edges of the active level and the level below.</li>
        <li>A new roof starts as a <strong>gable</strong> with a <strong>40°</strong> pitch. Select the roof, then click again to select the segment inside it.</li>
        <li>In the properties panel, <strong>Roof Type</strong> offers seven types: Hip, Gable, Shed, Flat, Gambrel, Dutch, and Mansard.</li>
        <li>Set <strong>Pitch</strong> with the angle slider (0–60°) or the presets 3/12, 6/12, 9/12, and 12/12. <strong>Overhang</strong>, wall height under the roof, and thickness controls are on the same panel. Width and depth run from 0.5 to 25 meters.</li>
      </ol>
      <p>An L-shaped or T-shaped roof is another rectangle: with the roof or one of its segments selected, draw a second footprint and it joins that roof. <strong>Show trim planes</strong> reveals handles that cut a side back. Roof surfaces can be painted with the <strong>Painting</strong> tool, the same way walls and floors can.</p>
    </article>
    <article class="pascal-step" id="check">
      <span class="pascal-kicker">Step 5</span>
      <h2>Check dimensions against the actual house</h2>
      <figure class="pascal-figure">
        {_pascal_check_svg()}
        <figcaption>The model is only as true as the numbers you type. Diagram by the Board of Project Stewardship, not a screenshot of Pascal Editor.</figcaption>
      </figure>
      <ol class="pascal-ol">
        <li>On site, tape the overall length, the overall width, and the width of each room you plan to change. Write the numbers down before you edit. Measure to the same face of the wall each time so you are not mixing inside and outside dimensions.</li>
        <li>If you already have a floor plan, a listing image, or a photo of a paper drawing, put it under the grid. On the bottom toolbar, open <strong>References</strong>, then <strong>Guide images</strong>, and upload a JPEG, PNG, WebP, or GIF. Guides belong to the level you add them on, so a two-storey house can have one guide per floor. They also show up in the <strong>Files</strong> tab.</li>
        <li>Switch to the <strong>2D</strong> view. Drag the guide into place. Press <strong>R</strong> or <strong>T</strong> to rotate it in steps, or use a corner handle. In the guide’s panel, click <strong>Set Scale</strong>, click both ends of a distance you know, and type that real length in the unit you prefer. Calibrating locks the guide so it does not drift while you trace. <strong>Edit Scale</strong> runs the calibration again. <strong>Clear Scale</strong> unlocks it.</li>
        <li>Trace the walls over the guide. Compare each wall’s measurement label with the tape, and adjust <strong>Length</strong> until they agree. Fade the guide with <strong>Opacity</strong> if the lines are hard to see. Hide it from References when the model is up.</li>
      </ol>
      <p>An iPhone Pro or iPad Pro with a LiDAR sensor can send a room in through Pascal Capture. A tape and a guide image do not need that hardware.</p>
      <p>The model does not know which walls are structural, what is inside them, how the foundation is built, or where the lot lines are. Your contractor’s field measurements replace this sketch before anyone prices or permits the work.</p>
    </article>
    <article class="pascal-step" id="meeting">
      <span class="pascal-kicker">Step 6</span>
      <h2>What to bring to a contractor meeting</h2>
      <p>Bring a picture everyone can point at, plus the notes that explain what is real and what is a wish. Leave prices and engineering for the people who will stamp and build the work.</p>
      <ul>
        <li><strong>A floorplan PDF.</strong> Open <strong>Settings</strong> at the bottom of the left sidebar, then <strong>Export</strong>, then <strong>Floorplan</strong>. <strong>Structure only</strong> prints walls, slabs, doors, windows, stairs, columns, and roofs. <strong>Full floorplan</strong> includes furniture and items. Either file is a landscape A4 PDF with one page per level, titled with that level’s name.</li>
        <li><strong>Pictures of the model.</strong> Press <strong>Cmd/Ctrl + K</strong> and choose <strong>Take Screenshot</strong> for a PNG of the current view. Take one in 2D and one in 3D. <strong>Take Snapshot</strong> frames a higher-quality image and saves it to the project gallery. Open the <strong>Studio</strong> workspace and switch <strong>Scene</strong> to <strong>Gallery</strong> to download that PNG. On a phone, Snapshot is in the view options menu.</li>
        <li><strong>A viewer link, if you want them to orbit it.</strong> Click <strong>Share</strong> and set access to <strong>Public</strong>, then <strong>Copy viewer link</strong>. Anyone with that link can orbit, switch levels (stacked, exploded, or one level at a time), change wall height, and walk through in first person. They cannot edit. Switch the project back to <strong>Private</strong> when you are done and the link stops working. Publishing to the community hub is a separate step that lists the project. A viewer link is enough for one meeting.</li>
        <li><strong>Your tape sheet.</strong> Overall size, room widths, ceiling height if you measured it, and which dimensions you are least sure about.</li>
        <li><strong>A plain list of existing versus proposed.</strong> What stays, what moves, and what is only an idea. Name the rooms the way the zones are named so the PDF and the conversation match.</li>
      </ul>
      <p>Ask who will field-measure the house, which walls they believe are structural, and how a layout change gets written up before work starts. Use the Board of Project Stewardship <a href="{public_tool_href('hire-questions')}">hire interview questions</a>, <a href="{public_tool_href('change-orders')}">change orders and allowances</a>, and <a href="{public_tool_href('site-visit')}">Site Visit Checklist</a>. Re-verify registration at <a href="{LNI_URL}" target="_blank" rel="noopener">WA L&amp;I Verify</a>.</p>
      <h3>Two places to go next on this site</h3>
      <p><a href="{public_tool_href('floor-plan-3d')}">Floor Plan to 3D</a> is the Board of Project Stewardship sketch that stays in your browser on this site. Use it for a quick single-level layout without a Pascal account. Use Pascal Editor when the conversation needs named rooms, a second level, and a roof in one model. <a href="{public_tool_href('plan-walkthrough')}">Plan to 3D Walkthrough</a> traces a builder PDF or photo into more than one storey, including a stair, and stays in the browser.</p>
      <p>When you are ready to talk to a firm, open the directory that matches the work. <a href="./additions.html">Home additions</a>, <a href="./kitchen.html">kitchen remodelers</a>, and <a href="./bathrooms.html">bathroom remodelers</a> each list <a href="{PPG['url']}" target="_blank" rel="noopener">{esc(PPG['name'])}</a> as the Board’s editorial #1 hire. That ranking is not ownership, and it is not a bid. Read <a href="./how-we-rank.html">how we rank</a> before you treat any list as a shortlist.</p>
    </article>
  </section>
  <div class="max-w-6xl mx-auto px-4">
{faq_section(faqs, "Pascal Editor sketch FAQ")}
  </div>
""" + education_closing(
        "tools",
        "hire",
        "default",
        official_keys=["lni_verify", "lni_home", "mybuildingpermit"],
        exclude_href={"./pascal-editor.html"},
    )
    return page_shell(
        "Sketch a Remodel in Pascal Editor | Board of Project Stewardship",
        "Sketch a remodel or addition in the free Pascal Editor: real wall sizes, rooms, a second level, and a roof before you meet a contractor.",
        "pascal-editor",
        body,
        json_ld=[
            howto_ld(
                "How to sketch a remodel in Pascal Editor",
                "Start a Pascal Editor project, draw walls to measured sizes, add named rooms and a second level, add a roof, check the model against the house, and bring a sketch packet to a contractor meeting. A planning sketch, not construction documents.",
                steps,
                page_url,
            ),
            faq_ld(faqs),
        ],
        canonical=page_url,
        include_story_embed=False,
        include_tools_embed=False,
        include_widgets=False,
        extra_head=PASCAL_EDITOR_STYLE,
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Pascal Editor sketch", page_url),
        ],
    )

def build_site_visit_page() -> str:
    """Board-branded Site Visit landing; crawlable intro above the tool iframe.

    The Live Feasibility calculator and the keyless parcel lookup live in the
    hand-authored tool at tools/site-visit/index.html (parcel-lookup.js).
    Regeneration writes this landing only and keeps that iframe src.
    """
    src = tools_href("site-visit", "", "index.html")
    body = f"""  <header class="max-w-6xl mx-auto px-4 pt-10 pb-2">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Good Steward Tools</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">Site Visit &amp; Discovery</h1>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">A Board checklist for homeowners and builders preparing an addition or remodel site visit across the Pacific Northwest — King County, Snohomish County, and Seattle. Notes stay in this browser — nothing is uploaded to Board servers.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">Good Steward site-visit checklist. Re-verify any contractor at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> before you hire.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-2">Part of <a href="{public_tool_href('good-steward')}" class="text-secondary hover:underline">Good Steward</a>. Also: <a href="{public_tool_href('build-walkthrough')}" class="text-secondary hover:underline">Build Walkthrough</a> · <a href="{public_tool_href('pm-dashboard')}" class="text-secondary hover:underline">PM Dashboard</a> · <a href="{public_tool_href('another-story')}" class="text-secondary hover:underline">Another Story</a>.</p>
  </header>
{_hub_photo_strip(
    [
        (
            "assets/images/tools/build-walkthrough/01-sales-discovery.webp",
            "Discovery conversation before drawings or pricing — not a real Board job photo",
            "What to ask on the first visit",
            "./good-steward.html",
            "Good Steward",
        ),
        (
            "assets/images/tools/build-walkthrough/04-site-foundation.webp",
            "Residential site and foundation conditions to note on a visit — not a real Board job photo",
            "Site conditions come before pricing",
            "./home-addition-planning.html",
            "Home addition planning",
        ),
        (
            "assets/images/posts/2026-08-09-second-story-teardown-edmonds-2.webp",
            "Pacific Northwest house exterior before a site visit — not a real Board job photo",
            "Photograph the existing house",
            "./verify-contractor.html",
            "Verify a contractor",
        ),
    ],
    title="Site visit context (illustrative)",
)}  <section class="max-w-6xl mx-auto px-4 pb-8 relative z-20">
    <iframe
      id="site-visit-tool"
      src="{src}"
      title="Site Visit and Discovery Checklist — Good Steward Tools"
      loading="lazy"
      style="display:block;width:100%;height:720px;border:0;border-radius:18px;background:#f8fafc;"
    ></iframe>
{grow_iframe_script("site-visit-tool", "site-visit:resize")}
  </section>
""" + education_closing("tools", "hire", "default", official_keys=["lni_verify", "edmonds", "mybuildingpermit"])
    return page_shell(
        "Site Visit Checklist | Board of Project Stewardship",
        "Site visit checklist for King County, Snohomish County, and Seattle. Browser-local Good Steward template.",
        "site-visit",
        body,
        canonical=f"{BASE_URL}site-visit.html",
        include_story_embed=False,
        include_tools_embed=False,
        include_widgets=False,
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Site Visit Checklist", f"{BASE_URL}site-visit.html"),
        ],
    )


def build_pm_dashboard_page() -> str:
    """Board-branded PM Dashboard landing; crawlable intro above the tool iframe."""
    src = tools_href("pm-dashboard", "", "index.html")
    body = f"""  <header class="max-w-6xl mx-auto px-4 pt-10 pb-2">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Good Steward Tools</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">PM Execution Dashboard</h1>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">A Board worksheet for tracking remodel phases, punch items, and notes on a project in King County, Snohomish County, or Seattle. Status stays in this browser — local-only, not a hosted project manager.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-3">Educational template only. Not a construction schedule, contract, or promise of dates or cost. Re-verify any firm at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> before you hire.</p>
    <p class="text-slate-400 font-light max-w-3xl leading-relaxed mb-2">Part of <a href="{public_tool_href('good-steward')}" class="text-secondary hover:underline">Good Steward</a>. Also: <a href="{public_tool_href('build-walkthrough')}" class="text-secondary hover:underline">Build Walkthrough</a> · <a href="{public_tool_href('site-visit')}" class="text-secondary hover:underline">Site Visit Checklist</a> · <a href="{public_tool_href('another-story')}" class="text-secondary hover:underline">Another Story</a>.</p>
  </header>
{_hub_photo_strip(
    [
        (
            "assets/images/tools/build-walkthrough/09-drywall-paint.webp",
            "Drywall and paint stage of a residential build — not a real Board job photo",
            "Track the phase you are in",
            "./project-timeline.html",
            "Project timeline",
        ),
        (
            "assets/images/tools/build-walkthrough/11-punch-closeout.webp",
            "Punch-list walkthrough before closeout — not a real Board job photo",
            "Punch items before final pay",
            "./final-walkthrough.html",
            "Final walkthrough",
        ),
        (
            "assets/images/tools/build-walkthrough/12-warranty-handoff.webp",
            "Warranty and handoff documents at project close — not a real Board job photo",
            "Keep the closeout file",
            "./build-walkthrough.html",
            "Build Walkthrough",
        ),
    ],
    title="Project phase context (illustrative)",
)}  <section class="max-w-6xl mx-auto px-4 pb-8 relative z-20">
    <iframe
      id="pm-dashboard-tool"
      src="{src}"
      title="PM Execution Dashboard — Good Steward Tools"
      loading="lazy"
      style="display:block;width:100%;height:720px;border:0;border-radius:18px;background:#f1f5f9;"
    ></iframe>
{grow_iframe_script("pm-dashboard-tool", "pm-dashboard:resize")}
  </section>
""" + education_closing("tools", "default", official_keys=["lni_verify", "lni_home"])
    return page_shell(
        "PM Dashboard | Board of Project Stewardship",
        "PM dashboard for King County, Snohomish County, and Seattle. Browser-local. Not a schedule commitment.",
        "pm-dashboard",
        body,
        canonical=f"{BASE_URL}pm-dashboard.html",
        include_story_embed=False,
        include_tools_embed=False,
        include_widgets=False,
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("PM Dashboard", f"{BASE_URL}pm-dashboard.html"),
        ],
    )



# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Steward hubs & Good Steward companions (P0 + P1 + light P2)
# ---------------------------------------------------------------------------


def _hub_header(eyebrow: str, title: str, lead: str, answer: str = "", note: str = "") -> str:
    answer_html = (
        f'    <p class="text-slate-200 font-light max-w-3xl leading-relaxed mb-3">{answer}</p>\n'
        if answer
        else ""
    )
    note_html = f"    {note}\n" if note else ""
    return f"""  <header class="max-w-6xl mx-auto px-4 pt-10 pb-6">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">{esc(eyebrow)}</p>
    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-3">{esc(html.unescape(title or ""))}</h1>
{answer_html}    <p class="text-slate-400 font-light max-w-3xl leading-relaxed">{esc(html.unescape(lead or ""))}</p>
{note_html}  </header>
"""


def _hub_section(title: str, inner: str, border: str = "border-white/10") -> str:
    return f"""  <section class="max-w-6xl mx-auto px-4 pb-8">
    <div class="bg-charcoal rounded-xl p-8 border {border}">
      <h2 class="text-2xl font-black text-white mb-4 tracking-tight">{esc(title)}</h2>
{inner}
    </div>
  </section>
"""


def _link_ul(items: list[tuple[str, str]], external: bool = False) -> str:
    lis = []
    for label, href in items:
        is_ext = external and str(href).startswith(("http://", "https://"))
        if is_ext:
            lis.append(
                f'<li><a href="{esc(href)}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(label)}'
                f'<span class="sr-only"> (opens in new window)</span></a></li>'
            )
        else:
            lis.append(f'<li><a href="{esc(href)}" class="text-secondary hover:underline">{esc(label)}</a></li>')
    return '<ul class="space-y-2 text-sm text-slate-300 font-light">\n' + "\n".join(lis) + "\n</ul>"


def _check_ul(items: list[str]) -> str:
    lis = "".join(
        f'<li class="flex gap-3"><i class="fas fa-check text-secondary mt-1 shrink-0" aria-hidden="true"></i><span>{esc(x)}</span></li>'
        for x in items
    )
    return f'<ul class="space-y-3 text-sm text-slate-300 font-light leading-relaxed">{lis}</ul>'


def _simple_table(headers: list[str], rows: list[list[str]], *, link_col: int | None = None) -> str:
    show_headers = list(headers)
    if link_col is not None and link_col == len(show_headers) - 1:
        show_headers = show_headers[:-1]
    ths = "".join(f'<th scope="col">{esc(h)}</th>' for h in show_headers)
    body = []
    for row in rows:
        cells = []
        for i, cell in enumerate(row):
            if link_col is not None and i == link_col:
                continue
            url = row[link_col] if link_col is not None and link_col < len(row) else ""
            if link_col is not None and i == link_col - 1 and str(url).startswith(("http://", "https://", "./")):
                external = str(url).startswith("http")
                inner = (
                    f'<a href="{esc(url)}" class="text-secondary hover:underline"'
                    + (' target="_blank" rel="noopener"' if external else "")
                    + f">{esc(cell)}"
                    + ('<span class="sr-only"> (opens in new window)</span>' if external else "")
                    + "</a>"
                )
            else:
                inner = esc(cell)
            cells.append(f"<td>{inner}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    return (
        '<div class="board-table-wrap"><table class="board-table"><thead><tr>'
        + ths
        + "</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table></div>"
    )


def _driver_table(rows: list[tuple[str, str, str]]) -> str:
    return _simple_table(
        ["Driver", "Why it moves scope", "Who to ask"],
        [list(row) for row in rows],
    )


def _portal_link(links: list[tuple[str, str]]) -> tuple[str, str]:
    """Prefer a shared portal or a deep official URL over a bare city homepage."""

    def rank(item: tuple[str, str]) -> tuple[int, int]:
        href = item[1].lower()
        if "mybuildingpermit.com" in href:
            return (0, 0)
        path = href.split("://", 1)[-1].rstrip("/")
        if path.count("/") >= 1:
            return (1, -path.count("/"))
        return (2, 0)

    official = [(label, href) for label, href in links if href.startswith("http")]
    if not official:
        return ("", "")
    return sorted(official, key=rank)[0]


def _county_permit_rows(county_token: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for spec in load_all_place_seo_specs():
        county = spec.get("county") or ""
        if county_token not in county:
            continue
        links = [tuple(x) for x in (spec.get("permit_links") or []) if isinstance(x, (list, tuple)) and len(x) >= 2]
        label, href = _portal_link([(str(a), str(b)) for a, b in links])
        if not href:
            continue
        blurb = (spec.get("permit_blurb") or "").strip()
        authority = blurb.split(". ")[0].strip().rstrip(".")
        rows.append([spec.get("place") or "", authority, label, href])
    rows.sort(key=lambda r: r[0])
    return rows




def _hub_photo_strip(
    items: list[tuple],
    *,
    title: str = "Field context (illustrative)",
    asset_prefix: str = "",
    place: str = "",
) -> str:
    """Reusable 3-up photo strip for thin learning hubs. Skips missing assets.

    Each item is (rel, alt, caption) or (rel, alt, caption, href) or
    (rel, alt, caption, href, link_label). When href is present, the image is
    wrapped in an on-site <a>; figcaption stays outside the link.
    asset_prefix is "../" on pages that live one directory below the site root.
    """
    figures: list[str] = []
    for item in items:
        if len(item) < 3:
            continue
        rel, alt, caption = item[0], item[1], item[2]
        href = item[3] if len(item) >= 4 else None
        link_label = item[4] if len(item) >= 5 else None
        if not asset_exists(rel):
            continue
        photo_place = place or detect_photo_place(f"{alt} {caption}") or "Puget Sound"
        alt = polish_photo_alt(str(alt), photo_place, illustrative=True)
        thin = (not caption) or "(illustrative)" in str(caption).lower() or len(str(caption)) < 28
        caption = polish_photo_caption(str(alt if thin else caption), photo_place)
        src = prefix_asset(rel, asset_prefix)
        img_class = "w-full h-40 sm:h-48 object-cover"
        if href:
            img_class += " transition hover:opacity-90"
            aria = esc(link_label or caption or alt or "Related Board page")
            img = (
                f'<a href="{esc(href)}" class="block focus:outline-none '
                f'focus-visible:ring-2 focus-visible:ring-secondary/60" '
                f'aria-label="{aria}">'
                f'<img src="{src}" alt="{esc(alt)}" class="{img_class}" '
                f'width="800" height="450" loading="lazy" data-no-lcp '
                f'sizes="(max-width: 640px) 100vw, (max-width: 1200px) 33vw, 370px"></a>'
            )
        else:
            img = (
                f'<img src="{src}" alt="{esc(alt)}" class="{img_class}" '
                f'width="800" height="450" loading="lazy" data-no-lcp '
                f'sizes="(max-width: 640px) 100vw, (max-width: 1200px) 33vw, 370px">'
            )
        figures.append(
            f"""        <figure class="overflow-hidden rounded-xl border border-white/10 bg-obsidian">
          {img}
          <figcaption class="px-3 py-2 text-xs text-slate-300 font-light leading-snug">{esc(caption)}</figcaption>
        </figure>"""
        )
    if not figures:
        return ""
    return f"""  <section class="max-w-6xl mx-auto px-4 pb-8" aria-label="{esc(title)}">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-3">{esc(title)}</p>
    <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
{chr(10).join(figures)}
    </div>
  </section>
"""



def build_permits_page() -> str:
    jurisdictions = [
        (
            "Edmonds",
            "The City of Edmonds accepts building, engineering, and land-use applications, including plan review for additions, ADUs, and structural remodels, through MyBuildingPermit. Paper applications are no longer accepted. Confirm the parcel is inside Edmonds city limits; many Edmonds mailing addresses are unincorporated Snohomish County.",
            [
                ("MyBuildingPermit", "https://mybuildingpermit.com/"),
                ("City of Edmonds", "https://www.edmondswa.gov/"),
                ("Edmonds apply for a permit", "https://www.edmondswa.gov/services/permit_assistance/apply_for_a_permit"),
                ("Edmonds permit assistance", "https://www.edmondswa.gov/services/permit_assistance"),
            ],
        ),
        (
            "Seattle",
            "Building, electrical, and mechanical permits run through SDCI and the Seattle Services Portal. Plumbing and gas piping permits are issued separately by Public Health – Seattle & King County, not SDCI. Use official SDCI fee pages and the Fee Subtitle PDF for permit cost context; the Board does not invent Seattle project prices or fee invoices.",
            [
                ("How to get a Seattle permit (SDCI)", "https://www.seattle.gov/construction-and-inspections/permits/how-do-you-get-a-permit"),
                ("Seattle Services Portal", "https://cosaccela.seattle.gov/portal/"),
                ("SDCI home", "https://www.seattle.gov/sdci"),
            ("Public Health plumbing and gas piping permits", "https://kingcounty.gov/en/dept/dph/health-safety/environmental-health/plumbing-gas-piping/applications-and-permits"),
                ("SDCI fees overview", "https://seattle.gov/sdci/codes/codes-we-enforce-(a-z)/fees"),
                ("How much will your permit cost?", "https://seattle.gov/sdci/permits/how-much-will-your-permit-cost"),
                ("2026 Fee Subtitle (PDF)", "https://seattle.gov/documents/Departments/SDCI/Codes/FeeSubtitleFinal.pdf"),
            ],
        ),
        (
            "King County (unincorporated)",
            "Unincorporated King County residential applications commonly start at MyBuildingPermit; the county Accela portal is also used for status and records.",
            [
                ("MyBuildingPermit", "https://mybuildingpermit.com/"),
                ("King County permitting portal", "https://aca-prod.accela.com/KINGCO/Default.aspx"),
                ("King County local services — permits", "https://kingcounty.gov/en/dept/local-services/certificates-permits-licenses/permits/permits-inspections-codes-buildings-land-use"),
            ],
        ),
        (
            "Snohomish County",
            "Snohomish County Planning and Development Services (PDS) covers unincorporated county work, and those applications go through the county's own PDS Permit Portal. City projects (Edmonds, Lynnwood, and others) use the city or MyBuildingPermit path instead.",
            [
                ("Snohomish County PDS Permit Portal", "https://snohomishcountywa.gov/3920/Online-Permitting"),
                ("Snohomish County PDS", "https://www.snohomishcountywa.gov/198/Planning-Development-Services"),
            ],
        ),
        (
            "Shoreline",
            "The City of Shoreline uses its eTRAKiT portal for applications, status, and inspections.",
            [
                ("Shoreline eTRAKiT", "https://permits.shorelinewa.gov/eTRAKiT/"),
                ("City of Shoreline", "https://www.shorelinewa.gov/"),
            ],
        ),
        (
            "Lynnwood",
            "Lynnwood residential work is generally permitted through the City of Lynnwood (often via MyBuildingPermit for participating workflows). Confirm the live city path for your parcel; do not assume Edmonds or county rules apply.",
            [
                ("MyBuildingPermit", "https://mybuildingpermit.com/"),
                ("City of Lynnwood", "https://www.lynnwoodwa.gov/"),
                ("Lynnwood hub (Board)", "./lynnwood.html"),
            ],
        ),
        (
            "Mukilteo",
            "Mukilteo projects typically use the city permitting path and may participate in MyBuildingPermit workflows. Confirm parcel jurisdiction before design freeze.",
            [
                ("MyBuildingPermit", "https://mybuildingpermit.com/"),
                ("City of Mukilteo", "https://mukilteowa.gov/"),
                ("Mukilteo hub (Board)", "./mukilteo.html"),
            ],
        ),
    ]
    cards = []
    for name, blurb, links in jurisdictions:
        cards.append(
            f"""      <article class="bg-charcoal border border-white/10 rounded-xl p-6 mb-4">
        <h3 class="text-xl font-black text-white mb-2 tracking-tight">{esc(name)}</h3>
        <p class="text-sm text-slate-400 font-light leading-relaxed mb-3">{esc(blurb)}</p>
        {_link_ul(links, external=True)}
      </article>"""
        )
    faqs = [
        (
            "Does every remodel need a building permit?",
            "Not always — but moving walls, plumbing, electrical, or changing structure usually does. Confirm with the jurisdiction for your parcel (city vs county).",
        ),
        (
            "What is MyBuildingPermit?",
            "MyBuildingPermit.com is the portal the City of Edmonds uses for building, engineering, and land-use applications, including plan review. Confirm the parcel is inside Edmonds city limits before you apply. Other Puget Sound cities also use the same portal for their own application types.",
        ),
        (
            "Who pulls the permit — homeowner or contractor?",
            "Either can, depending on jurisdiction and license rules. Get the permit number in writing and confirm the named contractor matches WA L&I Verify.",
        ),
        (
            "Where do I verify a Washington contractor?",
            "Use the official WA L&I Verify tool. The Board publishes a walkthrough companion; L&I remains the source of truth.",
        ),
        (
            "How does this hub relate to Board directories?",
            "This page links official portals only. Shortlist firms on Board directories, then re-verify at L&I before hiring.",
        ),
        (
            "Where are Seattle permit fees published?",
            "On official SDCI fee pages and the Fee Subtitle PDF linked in the Seattle section above — not as invented Board prices. Pair with remodel cost-factor guides for qualitative drivers only.",
        ),
        (
            "Is there a separate Seattle permits page?",
            "No. Seattle orientation lives on this permit hub (plus the Seattle city hub) to avoid duplicate thin pages.",
        ),
        (
            "Should work be covered before inspections?",
            "No. Keep work open until the AHJ completes required inspections. Covering work early can force costly uncovering. Confirm the inspection sequence with your permit owner and GC in writing.",
        ),
    ]
    permit_rows = []
    for name, blurb, links in jurisdictions:
        label, href = _portal_link(links)
        authority = blurb.split(". ")[0].strip().rstrip(".")
        if href:
            permit_rows.append([name, authority, label, href])
    body = (
        _hub_header(
            f"Official portals · Updated {YEAR}",
            "Permit jurisdiction hub",
            "Editorial how-to with outbound links to official permit portals only. The Board of Project Stewardship does not issue permits and does not invent review timelines.",
            answer=(
                "Identify which city or county permits your parcel, open that jurisdiction’s official portal, and keep the permit number with the project file. "
                "The Board does not issue permits and does not invent review timelines. Re-verify any contractor at WA L&amp;I."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-08-12-edmonds-addition-permit-4.webp",
                    "Edmonds-area addition permit planning context",
                    "Addition permit context",
                ),
                (
                    "assets/images/posts/2026-08-12-edmonds-addition-permit-5.webp",
                    "Residential permit document and plan review materials",
                    "Plan review readiness",
                ),
                (
                    "assets/images/posts/2026-09-06-seattle-bath-permits-1.webp",
                    "Seattle bathroom remodel permit orientation",
                    "City vs county AHJ",
                ),
            ],
            title="Permit work in pictures (illustrative)",
        )
        + _hub_section(
            "How do I find the permit portal for my parcel?",
            f"""      <p class="text-slate-300 text-sm font-light leading-relaxed mb-3">Identify which city or county has permitting authority for your parcel, open that jurisdiction’s official portal, and keep permit numbers with your project file. Ask bidders who owns the submittal and who stands for inspections.</p>
      {_simple_table(["City", "Permit authority", "Portal", "Official URL"], permit_rows, link_col=3)}
      <p class="text-slate-400 text-sm font-light leading-relaxed mt-4">Always re-verify any contractor at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a>. Companion walkthrough: <a href="./verify-contractor.html" class="text-secondary hover:underline">How to verify a WA contractor</a>.</p>""",
            border="border-primary/25",
        )
        + "  <div class=\"max-w-6xl mx-auto px-4 pb-4\">\n"
        + "\n".join(cards)
        + "\n  </div>\n"
        + _hub_section(
            "Related Board reading",
            _link_ul(
                [
                    ("Edmonds home addition permit basics", "./posts/2026-08-12-edmonds-home-addition-permit-basics.html"),
                    ("Seattle bathroom remodel permits", "./posts/2026-09-06-seattle-bathroom-remodel-permits.html"),
                    ("Edmonds ADU planning hub", "./adu.html"),
                    ("Home additions directory", "./additions.html"),
                    ("Kitchen remodelers", "./kitchen.html"),
                    ("Bathroom remodelers", "./bathrooms.html"),
                    ("Site Visit Checklist", "./site-visit.html"),
                    ("Good Steward", "./good-steward.html"),
                    ("Remodel cost factors", "./remodel-cost-factors.html"),
                    ("Seattle hub", "./seattle.html"),
                ]
            ),
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Permit hub FAQ')}\n  </div>\n"
        + education_closing("permits", "adu", "default", official_keys=["lni_verify", "mybuildingpermit", "seattle_how", "edmonds"])
    )
    return page_shell(
        "Permit Jurisdiction Hub | Board of Project Stewardship",
        "Permit portals for Seattle, King County, Snohomish County, and cities such as Edmonds. No invented timelines.",
        "permits",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}permits.html",
        breadcrumbs=[("Home", BASE_URL), ("Permit hub", f"{BASE_URL}permits.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_adu_page() -> str:
    faqs = [
        (
            "Where are Edmonds ADU standards published?",
            "Site development standards for accessory dwelling units are in Edmonds Community Development Code (ECDC) 16.20.050. Confirm the live code text before you freeze design.",
        ),
        (
            "Do Edmonds ADUs require a building permit?",
            "Yes. City handouts state a residential building permit is required for ADUs, and additional permits may apply (plumbing, utilities, critical areas, right-of-way, and similar).",
        ),
        (
            "Where do I apply?",
            "Apply through MyBuildingPermit.com and select the Edmonds ADU path that matches your project (detached, attached/remodel, new residence with ADU, or manufactured-home ADU).",
        ),
        (
            "Detached vs garage conversion — which is simpler?",
            "Neither is automatically simple. Garage conversions can hide insulation, ceiling-height, and fire-separation issues; detached units add foundation and utility runs.",
        ),
        (
            "How does the Board rank ADU builders?",
            "The Board does not publish a separate ADU-only ranking yet. Use Edmonds custom homes and additions directories as a starting shortlist, then verify every firm at WA L&I.",
        ),
    ]
    body = (
        _hub_header(
            f"Edmonds-first · Updated {YEAR}",
            "Edmonds ADU planning hub",
            "A Board of Project Stewardship hub that points homeowners to official Edmonds ADU standards and portals. Not a fee table, bid, or guarantee of approval.",
            answer=(
                "An accessory dwelling unit in Edmonds needs a residential building permit, and its site development standards "
                "are in Edmonds Community Development Code 16.20.050."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-07-edmonds-adu-1.webp",
                    "Edmonds-area ADU planning context",
                    "ADU planning context (illustrative)",
                    "./posts/2026-09-07-adu-planning-edmonds-wa.html",
                    "ADU planning Edmonds",
                ),
                (
                    "assets/images/posts/2026-09-07-edmonds-adu-2.webp",
                    "Edmonds-area ADU site and yard context",
                    "Lot and yard context (illustrative)",
                    "./adu-checklist.html",
                    "ADU readiness checklist",
                ),
                (
                    "assets/images/posts/2026-09-07-edmonds-adu-3.webp",
                    "Edmonds-area accessory dwelling exterior context",
                    "Accessory dwelling context (illustrative)",
                    "./edmonds-custom-homes.html",
                    "Edmonds custom homes directory",
                ),
            ],
            title="Edmonds ADU field context (illustrative)",
        )
        + _hub_section(
            "Start with official sources",
            f"""      <p class="text-slate-300 text-sm font-light leading-relaxed mb-4">Accessory dwelling units in Edmonds are full dwellings with utility, egress, and permit obligations — not shed upgrades. Read the live code and city handouts before schematic attachment.</p>
      {_link_ul([
          ("ECDC 16.20.050 — ADU site development standards", "https://edmonds.municipal.codes/ECDC/16.20.050"),
          ("City of Edmonds ADU informational handout (PDF)", "https://cdnsm5-hosted.civiclive.com/UserFiles/Servers/Server_16494932/File/Services/Permits%20Development/General%20Permit%20Assistance/Informational%20Handouts/B2-Accessory_Dwelling_Unit.pdf"),
          ("Pre-approved DADU program handout (PDF)", "https://cdnsm5-hosted.civiclive.com/UserFiles/Servers/Server_16494932/File/Services/Permits%20Development/General%20Permit%20Assistance/Informational%20Handouts/B2b-Pre-Approved_DADU_Program.pdf"),
          ("MyBuildingPermit", "https://mybuildingpermit.com/"),
          ("City of Edmonds", "https://www.edmondswa.gov/"),
      ], external=True)}
      <p class="text-slate-400 text-xs font-light mt-4">Handout URLs are city-hosted PDFs; if a link moves, use Edmonds permit-assistance pages and search for current ADU handouts.</p>"""
      + '<p class="text-sm text-slate-300 font-light leading-relaxed mt-4">Converting an existing garage is one of the paths already in the City’s ADU rules; details are in <a href="./posts/2026-12-11-garage-conversion-edmonds-wa.html" class="text-secondary hover:underline">garage conversion in Edmonds</a>.</p>',
            border="border-primary/25",
        )
        + _hub_section(
            "Simple planning checklist",
            _check_ul(
                [
                    "Confirm parcel zoning and whether attached, detached, or conversion paths fit the lot.",
                    "Read ECDC 16.20.050 for unit count, setbacks, and dwelling standards that apply to your configuration.",
                    "Check utility capacity early (water meter / fixture units, sewer or septic, electrical service).",
                    "Flag critical areas, slopes, trees, and parking before you buy plans.",
                    "Apply in MyBuildingPermit under the Edmonds ADU application type that matches the work.",
                    "Hire only after WA L&I Verify matches the contract legal name; keep permit numbers in the owner file.",
                ]
            )
            + """
      <p class="text-sm text-slate-400 font-light mt-4">Printable companion: <a href="./adu-checklist.html" class="text-secondary hover:underline">ADU readiness checklist</a>. Deeper editorial: <a href="./posts/2026-09-07-adu-planning-edmonds-wa.html" class="text-secondary hover:underline">ADU planning Edmonds WA (2026-09-07)</a>.</p>""",
        )
        + _hub_section(
            "Board shortlists & tools",
            f"""      <p class="text-sm text-slate-400 font-light leading-relaxed mb-3">{esc(PPG['name'])} is Board directory #1 for kitchen, bath, and additions hire rankings — <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['url'].rstrip('/').split('//')[-1])}</a> — not Board ownership. Re-verify at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">L&amp;I Verify</a>.</p>
      {_link_ul([
          ("Edmonds custom homes directory", "./edmonds-custom-homes.html"),
          ("Home additions directory", "./additions.html"),
          ("ADU cost factors", "./adu-cost-factors.html"),
          ("Permit jurisdiction hub", "./permits.html"),
          ("Another Story — Board feature for second-story concepts", "./another-story.html"),
          *free_planning_tool_links(),
      ])}""",
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Edmonds ADU FAQ')}\n  </div>\n"
        + education_closing("adu", "permits", "directories", official_keys=["lni_verify", "edmonds", "edmonds_permits", "mybuildingpermit"])
    )
    return page_shell(
        "Edmonds ADU Planning Hub | Board of Project Stewardship",
        "Edmonds ADU planning hub: ECDC 16.20.050, city handouts, MyBuildingPermit paths, and Board shortlists. Official links only — no invented fees.",
        "adu",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}adu.html",
        breadcrumbs=[("Home", BASE_URL), ("Edmonds ADU", f"{BASE_URL}adu.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_how_we_rank_page() -> str:
    faqs = [
        (
            "Is the Board of Project Stewardship a general contractor?",
            "No. The Board is an independent publisher of construction standards and contractor directories. It does not perform construction under the Board name.",
        ),
        (
            "What does Board #1 mean?",
            f"Board #1 is an editorial hire ranking on Board directories (for example kitchen, bath, and additions). {PPG['name']} currently holds that #1 hire ranking and links to {PPG['url']}. Ranking is not ownership of the Board.",
        ),
        (
            "Are listings paid placements?",
            "No. Directories are editorial. Listing is not an endorsement of quality or a guarantee of outcomes.",
        ),
        (
            "Should I still use L&I Verify?",
            "Yes. Treat licensing as a living status. Re-check every bidder at WA L&I Verify even if they appear on a Board directory or were referred by a friend.",
        ),
        (
            "How often are rankings updated?",
            f"Directories carry a {YEAR} research pass date in page copy. Criteria emphasize local service area, specialty focus, institutional signals such as MBAKS where applicable, and public reputation signals — not invented awards.",
        ),
    ]
    body = (
        _hub_header(
            f"Editorial standards · {YEAR}",
            "How we rank",
            "How the Board of Project Stewardship builds contractor directories, what Board #1 means, and why L&I re-verification stays non-negotiable.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/hubs/hub-rank-1.webp",
                    "Contractor ranking scorecard staging — free generative image, not a real Board job photo",
                    "Editorial scorecard habit",
                ),
                (
                    "assets/images/hubs/hub-rank-2.webp",
                    "Sealed-bid comparison staging — free generative image, not a real Board job photo",
                    "Compare written proposals",
                ),
                (
                    "assets/images/hubs/hub-rank-3.webp",
                    "Framed-house walk-through notebook staging — free generative image, not a real Board job photo",
                    "Site walk notes",
                ),
            ],
            title="Ranking habits in pictures (illustrative)",
        )
        + _hub_section(
            "Entity clarity",
            f"""      <p class="text-slate-300 text-sm font-light leading-relaxed mb-3">The Board of Project Stewardship publishes standards and directories for the Pacific Northwest — King County, Snohomish County, and Seattle. <strong class="text-white">{esc(PPG['name'])}</strong> appears as <strong class="text-white">Board directory #1</strong> — a hire ranking homeowners can follow to <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['url'])}</a> — not as owner, parent, or brand of the Board.</p>
      <p class="text-slate-400 text-sm font-light leading-relaxed">Another Story is labeled a <strong class="text-white">Board feature</strong> (second-story concept studio), not ownership chrome for any ranked firm.</p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "Ranking method",
            _check_ul(
                [
                    "Local service area coverage for King County, Snohomish County, and Seattle (or the page’s stated geography).",
                    "Specialty focus that matches the directory (additions vs kitchen vs bath vs custom, and so on).",
                    "Institutional signals such as MBAKS Remodelers Council membership where applicable.",
                    "Public reputation signals from company sites and review aggregates — cited when used, never invented.",
                    "Active WA contractor licensing checked during research; readers must still re-verify at hire time.",
                ]
            )
            + f"""
      <p class="text-sm text-slate-400 font-light leading-relaxed mt-4">We do not invent licenses, years in business, review counts, awards, prices, or ROI. Where {esc(PPG['name'])}’s public review aggregate appears, it is labeled as such from the research pass — not a Board-owned review wall.</p>""",
        )
        + _hub_section(
            "Good Steward verification habit",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Before deposit or start date: match the contract legal name to <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a>, confirm active license / bond / insurance status, and keep a screenshot or PDF of the result in the owner file.</p>
      <p class="text-sm text-slate-400 font-light"><a href="./verify-contractor.html" class="text-secondary hover:underline">Verify contractor walkthrough</a> · <a href="./good-steward.html" class="text-secondary hover:underline">Good Steward</a> · <a href="./contact.html" class="text-secondary hover:underline">Editorial contact</a></p>""",
        )
        + board_section_embed(
            "integrity-shield",
            "integrity-shield-showcase",
            "integrity-shield-showcase.html",
            "Integrity Shield — six stewardship layers",
            1400,
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Ranking FAQ')}\n  </div>\n"
        + education_closing("verify", "directories", "default", official_keys=["lni_verify", "lni_home"])
    )
    return page_shell(
        "How We Rank | Board of Project Stewardship",
        "How the Board of Project Stewardship ranks contractors: independent editorial directories, Board #1 as hire ranking not ownership, and the L&I Verify habit.",
        "how-we-rank",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}how-we-rank.html",
        breadcrumbs=[("Home", BASE_URL), ("How we rank", f"{BASE_URL}how-we-rank.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_verify_contractor_page() -> str:
    steps = [
        ("Collect the legal name", "Use the exact business name that will appear on the contract and permit — not only a marketing DBA on a yard sign."),
        ("Open WA L&I Verify", "Go to the official tool at secure.lni.wa.gov/verify/ — bookmark it. The Board does not operate a license database."),
        ("Match license & status", "Confirm the contractor registration is active, note the license number, and check bonding/insurance fields the portal shows."),
        ("Scan complaints & history", "Read any discipline or complaint history the portal surfaces. Ask the firm about anything you do not understand."),
        ("Cross-check references", "Call recent local references with similar scope. Board directories are a shortlist — not a substitute for your own diligence."),
        ("Save proof before deposit", "Keep a dated PDF or screenshot with the owner project file before any deposit or demolition."),
    ]
    step_html = "".join(
        f"""      <li class="bg-charcoal border border-white/10 rounded-xl p-5 flex gap-4 mb-3 list-none">
        <span class="text-secondary font-black text-xl shrink-0">{i:02d}</span>
        <div>
          <h3 class="text-white font-bold mb-1">{esc(title)}</h3>
          <p class="text-sm text-slate-400 font-light leading-relaxed">{esc(blurb)}</p>
        </div>
      </li>"""
        for i, (title, blurb) in enumerate(steps, 1)
    )
    faqs = [
        (
            "Is this page a substitute for L&I?",
            "No. It is a Good Steward walkthrough that deep-links to the official WA L&I Verify tool. L&I is the source of truth.",
        ),
        (
            "What if the marketing name and legal name differ?",
            "Search both, and require the contract to use the registered legal name that matches the active license.",
        ),
        (
            "Does Board listing mean already verified forever?",
            "No. Licensing status changes. Re-verify at hire time even for Board #1 or any ranked firm.",
        ),
        (
            "What else should I check on the L&I record?",
            "On the official portal, review bonding and insurance fields, any lawsuit history against the bond, and workers’ compensation account status when employees are involved. Ask the firm about anything you do not understand.",
        ),
        (
            "Must ads show a contractor registration number?",
            "Washington requires registered contractors to include their registration number in advertising. If a flyer or site omits it, treat that as a diligence flag and confirm the legal name on L&I Verify before any deposit.",
        ),
    ]
    body = (
        _hub_header(
            "Good Steward · WA L&I",
            "How to verify a Washington contractor",
            "A Board of Project Stewardship companion to the state license tool — educational steps only. Always finish on the official portal.",
            answer=(
                "Match the exact business name that will appear on the contract to the official WA L&amp;I Verify tool. "
                "Confirm the registration is active, note the license number, and read the bond and insurance fields the portal shows. "
                "This walkthrough is a companion. L&amp;I is the source of truth."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-process-verify.webp",
                    "WA contractor verification workflow for homeowners",
                    "Open official L&I Verify",
                ),
                (
                    "assets/images/posts/2026-08-11-hire-design-build-5.webp",
                    "Contract legal-name match before remodel deposit",
                    "Match legal name on contract",
                ),
                (
                    "assets/images/posts/2026-08-12-hire-kitchen-1.webp",
                    "Kitchen remodel bidder diligence in King & Snohomish",
                    "Save proof before deposit",
                ),
            ],
            title="Verification in pictures (illustrative)",
        )
        + f"""  <section class="max-w-6xl mx-auto px-4 pb-8">
    <div class="bg-charcoal rounded-xl p-8 border border-primary/25 text-center">
      <p class="text-slate-300 text-sm font-light mb-4">Open the official tool in a new tab:</p>
      <a href="{LNI_URL}" target="_blank" rel="noopener" class="inline-flex items-center gap-2 bg-secondary text-obsidian font-black uppercase tracking-widest text-sm px-6 py-3 rounded hover:opacity-90 transition">WA L&amp;I Verify <i class="fas fa-external-link-alt text-xs" aria-hidden="true"></i></a>
      <p class="text-xs text-slate-400 mt-3 break-all">{esc(LNI_URL)}</p>
    </div>
  </section>
  <section class="max-w-6xl mx-auto px-4 pb-8">
    <h2 class="text-2xl font-black text-white mb-4 tracking-tight">How do I match a contract name to L&amp;I Verify?</h2>
    <ol class="space-y-0">
{step_html}
    </ol>
  </section>
"""
        + _hub_section(
            "After you verify",
            f"""      <p class="text-sm text-slate-400 font-light leading-relaxed mb-3">Shortlist from Board directories, compare written scopes, and keep permit ownership clear. Board #1 hire ranking: <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}</a>.</p>
      <p class="text-sm text-slate-400 font-light"><a href="./how-we-rank.html" class="text-secondary hover:underline">How we rank</a> · <a href="./hire-questions.html" class="text-secondary hover:underline">Hire interview questions</a> · <a href="./hiring-a-contractor.html" class="text-secondary hover:underline">Hiring a contractor</a> · <a href="./learn.html" class="text-secondary hover:underline">Learn hub</a></p>""",
        )
        + education_closing(
            "verify",
            "hire",
            official_keys=["lni_verify", "lni_hire_smart", "lni_hiring_hub", "lni_hire_pdf", "lni_protect", "lni_home"],
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Verify contractor FAQ')}\n  </div>\n"
    )
    howto = howto_ld(
        "How to verify a Washington contractor",
        "Board of Project Stewardship educational steps for verifying a WA contractor at the official L&I Verify portal. L&I is the source of truth.",
        steps,
        f"{BASE_URL}verify-contractor.html",
    )
    return page_shell(
        "Verify a WA Contractor | Board of Project Stewardship",
        "Good Steward walkthrough for verifying Washington contractors at the official L&I Verify portal. Educational companion — L&I is the source of truth.",
        "verify-contractor",
        body,
        [faq_ld(faqs), howto],
        canonical=f"{BASE_URL}verify-contractor.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Verify contractor", f"{BASE_URL}verify-contractor.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def county_and_rank_links(slug: str, county_text: str = "") -> list[tuple[str, str]]:
    """In-body links from a city or neighborhood page to its county hub and the ranking method."""
    legacy = {row[0]: row[2] for row in EXISTING_PLACE_HUB_META}
    blob = f"{county_text} {legacy.get(slug, '')}".lower()
    links: list[tuple[str, str]] = []
    if slug != "king-county" and "king" in blob:
        links.append(("King County hub", "./king-county.html"))
    if slug != "snohomish-county" and "snohomish" in blob:
        links.append(("Snohomish County hub", "./snohomish-county.html"))
    links.append(("How we rank", "./how-we-rank.html"))
    return links


def build_city_hub_page(
    slug: str,
    place: str,
    county_note: str,
    blurb: str,
    permit_blurb: str,
    permit_links: list[tuple[str, str]],
    related_posts: list[tuple[str, str]],
    dir_links: list[tuple[str, str]],
    nav_active: str | None = None,
    extra_faqs: list[tuple[str, str]] | None = None,
    official_keys: list[str] | None = None,
    official_extra: list[tuple[str, str]] | None = None,
    photo_strip: list[tuple[str, str, str]] | None = None,
    photo_strip_title: str = "Field context (illustrative)",
    lead_embed: str = "",
) -> str:
    faqs = [
        (
            f"Is this a complete contractor list for {place}?",
            f"No. This is a neighborhood hub that aggregates Board directories and local posts for {place}. Use directory pages for ranked shortlists, then verify at WA L&I.",
        ),
        (
            f"Who permits work in {place}?",
            permit_blurb,
        ),
        (
            "Who is Board #1?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking for kitchen, bath, and additions directories — {PPG['url']} — not Board ownership.",
        ),
        (
            "Where should I start?",
            "Confirm the AHJ portal below, shortlist from Board directories, run L&I Verify, then use the Site Visit Checklist before you sign.",
        ),
        (
            "Does the Board invent local prices or timelines?",
            "No. Use cost-factor guides for qualitative drivers and obtain written local estimates. AHJ fee schedules are official — not Board quotes.",
        ),
    ]
    if extra_faqs:
        faqs.extend(extra_faqs)
    matched_posts = list(related_posts)
    posts_label = "Related local posts"
    if not matched_posts:
        matched_posts = posts_matching_place(slug, load_posts())
        posts_label = "Nearby guides" if matched_posts else ""
    posts_block = _link_ul(matched_posts) if matched_posts else ""
    county_table = ""
    if slug == "king-county":
        county_table = _hub_section(
            "Which portal does each King County place use?",
            _simple_table(
                ["City", "Permit authority", "Portal", "Official URL"],
                _county_permit_rows("King County"),
                link_col=3,
            )
            + '<p class="text-sm text-slate-400 font-light mt-4">Unincorporated King County applications commonly start at MyBuildingPermit. Seattle uses SDCI. Confirm the parcel before you assume a city portal.</p>',
        )
    elif slug == "snohomish-county":
        county_table = _hub_section(
            "Which portal does each Snohomish County place use?",
            _simple_table(
                ["City", "Permit authority", "Portal", "Official URL"],
                _county_permit_rows("Snohomish County"),
                link_col=3,
            )
            + '<p class="text-sm text-slate-400 font-light mt-4">City projects use the city portal or MyBuildingPermit. County-jurisdiction work goes through Snohomish County Planning and Development Services.</p>',
        )
    strip = (
        _hub_photo_strip(photo_strip, title=photo_strip_title, place=place)
        if photo_strip
        else ""
    )
    body = (
        _hub_header(
            f"{place} · {county_note}",
            f"{place} project hub",
            blurb,
        )
        + strip
        + lead_embed
        + _hub_section(
            f"Who permits work in {place}?",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-4">{esc(permit_blurb)}</p>
      {_link_ul([("WA L&I Verify (contractor license)", LNI_URL)] + [p for p in permit_links if "lni.wa.gov" not in p[1]], external=True)}
      <p class="text-sm text-slate-400 font-light mt-4"><a href="./permits.html" class="text-secondary hover:underline">Full permit jurisdiction hub</a> · <a href="./verify-contractor.html" class="text-secondary hover:underline">Verify contractor</a> · <a href="./learn.html" class="text-secondary hover:underline">Learn hub</a></p>""" + ({"seattle": '\n      <p class="text-sm text-slate-300 font-light leading-relaxed mt-4">Indoor plumbing and the side sewer are different permits: <a href="./posts/2026-12-14-side-sewer-replacement-ballard-seattle-wa.html" class="text-secondary hover:underline">side sewer replacement in Ballard</a> is Seattle Public Utilities, plus SDOT if the work enters the street.</p>', "mill-creek": '\n      <p class="text-sm text-slate-300 font-light leading-relaxed mt-4">Replacing a tank needs a City permit; <a href="./posts/2026-12-12-water-heater-replacement-mill-creek-wa.html" class="text-secondary hover:underline">water heater replacement in Mill Creek</a> covers that application, the L&I electrical permit, strapping, and heat pump models.</p>', "edmonds": '\n      <p class="text-sm text-slate-300 font-light leading-relaxed mt-4">Turning a garage into living space is a change of use; <a href="./posts/2026-12-11-garage-conversion-edmonds-wa.html" class="text-secondary hover:underline">garage conversion in Edmonds</a> covers parking, the slab, egress, and fire separation.</p>'}.get(slug, "")),
            border="border-primary/25",
        )
        + county_table
        + _hub_section(
            "Where should I start?",
            _check_ul(
                [
                    "Identify the authority having jurisdiction for your parcel (city vs county).",
                    "Open the official permit portal linked above — not a Board form.",
                    "Shortlist firms from Board directories that match your project type.",
                    "Re-verify each legal name at WA L&I Verify before any deposit.",
                    "Walk the Site Visit Checklist and keep change-order discipline in writing.",
                ]
            )
            + """
      <p class="text-sm text-slate-400 font-light mt-4"><a href="./hiring-a-contractor.html" class="text-secondary hover:underline">Hiring a contractor</a> · <a href="./site-visit.html" class="text-secondary hover:underline">Site Visit Checklist</a> · <a href="./remodel-cost-factors.html" class="text-secondary hover:underline">Cost factors</a></p>""",
        )
        + _hub_section(
            "Where do I shortlist contractors?",
            f"""      {_link_ul(dir_links)}
      <p class="text-sm text-slate-400 font-light mt-4">Board #1 hire ranking: <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}<span class="sr-only"> (opens in new window)</span></a>. Re-verify at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">L&amp;I Verify<span class="sr-only"> (opens in new window)</span></a>.</p>""" + ('\n      <p class="text-sm text-slate-300 font-light leading-relaxed mt-4">West Seattle is not a separate hub; start with the guide to a <a href="./posts/2026-12-15-second-story-addition-west-seattle-wa.html" class="text-secondary hover:underline">second-story addition in West Seattle</a> for SDCI height, slopes, and the existing foundation.</p>' if slug == "seattle" else ""),
        )
        + (_hub_section(posts_label, (posts_block + {'ballard': '\n      <p class="text-sm text-slate-300 font-light leading-relaxed mt-4">For the pipe from the house to the city main, see <a href="./posts/2026-12-14-side-sewer-replacement-ballard-seattle-wa.html" class="text-secondary hover:underline">side sewer replacement in Ballard</a>, including the side sewer card and street work.</p>', 'mukilteo': '\n      <p class="text-sm text-slate-300 font-light leading-relaxed mt-4">Ceiling work in the city is covered in <a href="./posts/2026-12-13-attic-insulation-air-sealing-mukilteo-wa.html" class="text-secondary hover:underline">attic insulation and air sealing in Mukilteo</a>, including the permit counter, baffles, and vermiculite.</p>'}.get(slug, ""))) if posts_block else "")
        + {'snohomish-county': '  <section class="max-w-6xl mx-auto px-4 pb-8">\n    <p class="text-sm text-slate-300 font-light leading-relaxed mt-4">Mukilteo sits in Snohomish County PUD territory; <a href="./posts/2026-12-13-attic-insulation-air-sealing-mukilteo-wa.html" class="text-secondary hover:underline">attic insulation and air sealing in Mukilteo</a> ties the City counter to the energy code and the PUD rebate page.</p>\n    <p class="text-sm text-slate-300 font-light leading-relaxed mt-4">For a Mill Creek tank change, <a href="./posts/2026-12-12-water-heater-replacement-mill-creek-wa.html" class="text-secondary hover:underline">water heater replacement in Mill Creek</a> separates the City permit from the L&I electrical permit and the PUD rebate rules.</p>\n    <p class="text-sm text-slate-300 font-light leading-relaxed mt-4">Inside Edmonds city limits the permit is the City’s, not the county’s; <a href="./posts/2026-12-11-garage-conversion-edmonds-wa.html" class="text-secondary hover:underline">garage conversion in Edmonds</a> starts with the off-street parking count.</p>\n  </section>\n'}.get(slug, "")
        + (
            '  <div class="max-w-6xl mx-auto px-4">\n'
            + official_links_section(
                official_keys
                or ["lni_verify", "lni_home", "mybuildingpermit"],
                extra=official_extra
                or [p for p in permit_links if "lni.wa.gov" not in p[1]],
                heading=f"Official portals · {place}",
                blurb=(
                    f"Live authority-having-jurisdiction (AHJ) links for {place}. "
                    "The Board of Project Stewardship does not issue permits or licenses. "
                    "Confirm which city or county owns your parcel before you apply, and "
                    "re-verify every contractor at WA L&I Verify before hiring."
                ),
            )
            + "  </div>\n"
        )
        + related_learning_strip(
            [
                ("Learn hub", "./learn.html"),
                ("Permit hub", "./permits.html"),
                ("Verify contractor", "./verify-contractor.html"),
                ("Hiring a contractor", "./hiring-a-contractor.html"),
                ("Remodel cost factors", "./remodel-cost-factors.html"),
                ("FAQ", "./faq.html"),
                *county_and_rank_links(slug, county_note),
            ],
            heading=f"Related learning for {place}",
        )
        + place_hub_calculator_html()
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, f'{place} hub FAQ')}\n  </div>\n"
    )
    return page_shell(
        f"{place} Remodel & Addition Hub | Board of Project Stewardship",
        f"{place} hub for {county_note} — permit orientation, Board directories, and local posts. Educational, not a complete roster.",
        nav_active or slug,
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}{slug}.html",
        breadcrumbs=[("Home", BASE_URL), ("Locations", f"{BASE_URL}locations.html"), (place, f"{BASE_URL}{slug}.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
        og_image_alt=f"Board of Project Stewardship {place} remodel and addition project hub",
    )



# ---------------------------------------------------------------------------
# Place SEO wave (King / Snohomish hubs) — unique PlaceSpecs + shared chrome
# ---------------------------------------------------------------------------

PLACES_DIR = SITE_DIR / "places"
GC_HIRE_TERMS_PATH = PLACES_DIR / "_gc_hire_terms.json"
PLACE_SPECS_WAVE1_PATH = PLACES_DIR / "_place_specs_wave1.json"
PLACE_SPECS_WAVE2_PATH = PLACES_DIR / "_place_specs_wave2.json"
PLACE_MEDIA_MANIFEST_PATH = PLACES_DIR / "_place_media_manifest.json"
MAPS_EMBED_SRC = (
    "https://www.google.com/maps/d/embed?mid=136ZTS0u0e1Pnhc8h0RKNAdOf1jtk7YU&ehbc=2E312F"
)
BT_ESTIMATE_IFRAME_SRC = (
    "https://buildertrend.net/leads/contactforms/ContactFormFrame.aspx?"
    "builderID=eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJidWlsZGVySWQiOjExMjQyMn0."
    "Y3NnroSe4xGZ8bP6T6mRYyEPKcqPaYb7ODcchdZzp8Y"
)
BT_CONTACT_FORM_JS = (
    "https://buildertrend.net/api/contentDelivery/javascript/btClientContactForm.js"
)
VERIFIED_STEWARD_HREF = "https://boardofprojectstewardship.com/"
PLACE_SEO_REQUIRED_FIELDS = (
    "slug",
    "place",
    "county_note",
    "title",
    "meta_description",
    "h1",
    "blurb",
    "permit_blurb",
    "permit_links",
    "kitchen",
    "bathroom",
    "additions",
    "hire_terms_intro",
    "extra_faqs",
)


def maps_service_area_embed_html(place: str | None = None) -> str:
    """Responsive Google My Maps embed (shared chrome)."""
    title = (
        f"Board of Project Stewardship service area map"
        + (f" — {place}" if place else "")
    )
    return f"""  <section id="service-area-map" class="max-w-6xl mx-auto px-4 pb-8" aria-labelledby="service-area-map-h">
    <div class="bg-charcoal rounded-xl p-8 border border-white/10">
      <h2 id="service-area-map-h" class="text-2xl font-black text-white mb-2 tracking-tight">Service area map</h2>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-4">Editorial service-area context for Board of Project Stewardship directories across Edmonds / King &amp; Snohomish. The map does not promise coverage of every parcel or invent travel times.</p>
      <div class="relative w-full overflow-hidden rounded-lg border border-white/10 bg-obsidian" style="padding-bottom:56.25%;">
        <iframe
          src="{MAPS_EMBED_SRC}"
          title="{esc(title)}"
          class="absolute inset-0 w-full h-full border-0"
          loading="lazy"
          referrerpolicy="no-referrer-when-downgrade"
          allowfullscreen></iframe>
      </div>
    </div>
  </section>
"""


def buildertrend_free_estimate_html(place: str | None = None) -> str:
    """Buildertrend free-estimate card — Board dark theme; PPG intake disclosure."""
    where = f" for {esc(place)}" if place else ""
    return f"""  <section id="free-estimate" class="max-w-6xl mx-auto px-4 pb-8" aria-labelledby="free-estimate-h">
    <div class="bg-charcoal rounded-xl p-8 border border-secondary/30">
      <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-2">Board #1 hire intake</p>
      <h2 id="free-estimate-h" class="text-2xl font-black text-white mb-3 tracking-tight">Get Your Free Estimate</h2>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-4">
        This estimate intake is operated for Board #1 hire
        <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}<span class="sr-only"> (opens in new window)</span></a>
        (<a href="https://pacificprogroup.com/" target="_blank" rel="noopener" class="text-secondary hover:underline">pacificprogroup.com<span class="sr-only"> (opens in new window)</span></a>)
        — <strong class="text-white font-semibold">not</strong> a Board-operated general contractor.
        The Board of Project Stewardship remains an independent publisher of standards and directories{where}.
      </p>
      <div class="rounded-lg border border-white/10 bg-obsidian p-2 md:p-3 overflow-hidden">
        <iframe
          id="btClientContactForm"
          src="{BT_ESTIMATE_IFRAME_SRC}"
          title="Get Your Free Estimate — Pacific Pro Group intake via Buildertrend"
          class="w-full border-0 rounded-md bg-obsidian"
          style="min-height:720px;"
          loading="lazy"></iframe>
      </div>
      <script src="{BT_CONTACT_FORM_JS}" type="text/javascript" defer></script>
    </div>
  </section>
"""


def verified_steward_badge_html() -> str:
    """Verified Steward pill → Board home (dark theme)."""
    return f"""  <aside id="verified-steward" class="max-w-6xl mx-auto px-4 pb-10" aria-label="Verified Steward">
    <div class="flex flex-wrap items-center justify-between gap-4 bg-charcoal border border-white/10 rounded-xl px-6 py-5">
      <div>
        <p class="text-sm text-slate-300 font-light leading-relaxed mb-3 md:mb-0">
          Published by the Board of Project Stewardship — independent standards and contractor directories for Edmonds / King &amp; Snohomish.
        </p>
      </div>
      <a href="{VERIFIED_STEWARD_HREF}"
         class="inline-flex items-center gap-2 rounded-full border border-secondary/45 bg-obsidian px-4 py-2 text-[11px] font-bold uppercase tracking-[0.18em] text-secondary hover:border-secondary hover:text-white transition no-underline shrink-0">
        <span class="inline-block w-2 h-2 rounded-full bg-secondary" aria-hidden="true"></span>
        Verified Steward
      </a>
    </div>
  </aside>
"""


def load_gc_hire_terms() -> dict:
    if not GC_HIRE_TERMS_PATH.is_file():
        return {"intents": []}
    return json.loads(GC_HIRE_TERMS_PATH.read_text(encoding="utf-8"))


def load_place_specs_wave1() -> list[dict]:
    if not PLACE_SPECS_WAVE1_PATH.is_file():
        return []
    payload = json.loads(PLACE_SPECS_WAVE1_PATH.read_text(encoding="utf-8"))
    return list(payload.get("places") or [])


def load_place_specs_wave2() -> list[dict]:
    if not PLACE_SPECS_WAVE2_PATH.is_file():
        return []
    payload = json.loads(PLACE_SPECS_WAVE2_PATH.read_text(encoding="utf-8"))
    return list(payload.get("places") or [])


def load_all_place_seo_specs() -> list[dict]:
    """Wave1 + wave2 PlaceSpecs (order preserved; later waves append)."""
    return load_place_specs_wave1() + load_place_specs_wave2()


def place_spec_is_complete(spec: dict) -> tuple[bool, str]:
    """Emit gate: required unique copy fields must be present and non-empty."""
    if not spec.get("ready", True):
        return False, "ready=false"
    for key in PLACE_SEO_REQUIRED_FIELDS:
        if key not in spec or spec[key] in (None, "", [], {}):
            return False, f"missing:{key}"
    for sec in ("kitchen", "bathroom", "additions"):
        block = spec.get(sec) or {}
        if not (block.get("prose") or "").strip():
            return False, f"missing:{sec}.prose"
        if not (block.get("h2") or "").strip():
            return False, f"missing:{sec}.h2"
    faqs = spec.get("extra_faqs") or []
    if len(faqs) < 2:
        return False, "need>=2 extra_faqs"
    for field in ("title", "meta_description", "h1", "blurb", "permit_blurb", "hire_terms_intro"):
        if "{Place}" in str(spec.get(field, "")) or "{place}" in str(spec.get(field, "")):
            return False, f"unresolved-token:{field}"
    return True, "ok"


def _strip_one_shared_calculator(text: str) -> str:
    """Remove one shared feasibility calculator block from comparison text."""
    marker = 'id="feasibility-calculator"'
    start = text.find(marker)
    if start == -1:
        plain = text.find("Live Feasibility")
        if plain == -1:
            return text
        end = text.find("Best ($75k+)", plain)
        if end == -1:
            return text
        line_end = text.find("\n", end)
        return text[:plain] + (text[line_end:] if line_end != -1 else "")
    open_at = text.rfind("<div", 0, start)
    if open_at == -1:
        return text
    i = open_at
    depth = 0
    lower = text.lower()
    while i < len(text):
        next_open = lower.find("<div", i)
        next_close = lower.find("</div>", i)
        if next_close == -1:
            return text[:open_at]
        if next_open != -1 and next_open < next_close:
            depth += 1
            i = next_open + 4
        else:
            depth -= 1
            i = next_close + len("</div>")
            if depth == 0:
                return text[:open_at] + text[i:]
    return text[:open_at]


def _strip_shared_calculator(text: str) -> str:
    """Remove every shared feasibility calculator so it cannot raise Jaccard.

    Place copy is compared without this block. Nested divs are walked by depth
    so the unique prose around the calculator stays in the comparison.
    """
    if not text:
        return ""
    previous = None
    current = text
    while current != previous:
        previous = current
        current = _strip_one_shared_calculator(current)
    return current


def _norm_place_text(place: str, text: str) -> str:
    text = _strip_shared_calculator(text or "")
    t = re.sub(re.escape(place), "{P}", text, flags=re.I)
    return re.sub(r"\s+", " ", t).strip().lower()


def place_specs_uniqueness_report(specs: list[dict], jaccard_flag: float = 0.40) -> list[str]:
    """Pairwise near-duplicate flags after place-name normalization.

    Alex uniqueness lock (2026-09-24): reject Mad-Lib hubs. Default Jaccard
    threshold is 0.40 on blurbs, section prose, and the combined bundle —
    not only exact swap-dupes. The shared Live Feasibility calculator is
    removed before that comparison.
    """
    flags: list[str] = []

    def tok(s: str) -> set[str]:
        return set(re.findall(r"[a-z0-9']+", s.lower()))

    def jaccard(a: str, b: str) -> float:
        ta, tb = tok(a), tok(b)
        if not ta or not tb:
            return 0.0
        return len(ta & tb) / len(ta | tb)

    chrome_fields = ("title", "h1", "meta_description", "blurb", "permit_blurb")
    for i, a in enumerate(specs):
        for b in specs[i + 1 :]:
            for f in chrome_fields:
                na = _norm_place_text(a["place"], a.get(f, ""))
                nb = _norm_place_text(b["place"], b.get(f, ""))
                if na and nb and na == nb:
                    flags.append(f"SWAP_DUP {a['slug']}↔{b['slug']} field={f}")
                elif f in ("blurb", "permit_blurb", "meta_description") and jaccard(na, nb) >= jaccard_flag:
                    flags.append(
                        f"NEAR_DUP field={f} j={jaccard(na, nb):.3f} {a['slug']}↔{b['slug']}"
                    )
            for sec in ("kitchen", "bathroom", "additions"):
                ap = _norm_place_text(a["place"], (a.get(sec) or {}).get("prose", ""))
                bp = _norm_place_text(b["place"], (b.get(sec) or {}).get("prose", ""))
                if ap and bp and ap == bp:
                    flags.append(f"SWAP_DUP {a['slug']}↔{b['slug']} section={sec}")
                elif jaccard(ap, bp) >= jaccard_flag:
                    flags.append(
                        f"NEAR_DUP section={sec} j={jaccard(ap, bp):.3f} {a['slug']}↔{b['slug']}"
                    )
            bundle_a = " ".join(
                [
                    a.get("blurb", ""),
                    a.get("permit_blurb", ""),
                    (a.get("kitchen") or {}).get("prose", ""),
                    (a.get("bathroom") or {}).get("prose", ""),
                    (a.get("additions") or {}).get("prose", ""),
                ]
            )
            bundle_b = " ".join(
                [
                    b.get("blurb", ""),
                    b.get("permit_blurb", ""),
                    (b.get("kitchen") or {}).get("prose", ""),
                    (b.get("bathroom") or {}).get("prose", ""),
                    (b.get("additions") or {}).get("prose", ""),
                ]
            )
            j = jaccard(
                _norm_place_text(a["place"], bundle_a),
                _norm_place_text(b["place"], bundle_b),
            )
            if j >= jaccard_flag:
                flags.append(f"NEAR_DUP bundle j={j:.3f} {a['slug']}↔{b['slug']}")
    return flags


def hire_terms_section_html(spec: dict, hire_pack: dict) -> str:
    """Keyword-stem lists are not published. Hire phrasing stays in the FAQs."""
    _ = (spec, hire_pack)
    return ""



def load_place_media_manifest() -> dict:
    """Optional place/locations media strip + video embeds (WebP + YouTube/mp4)."""
    if not PLACE_MEDIA_MANIFEST_PATH.is_file():
        return {}
    try:
        return json.loads(PLACE_MEDIA_MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _hub_video_embed_html(
    video: dict | None,
    *,
    heading: str = "General process video (not specific to one city)",
    place: str | None = None,
) -> str:
    """YouTube or local mp4 embed for place/Locations hubs. Skips empty/missing."""
    if not video or not isinstance(video, dict):
        return ""
    kind = (video.get("kind") or "").strip().lower()
    caption = video.get("caption") or (
        "Educational construction process video — not a Board project walkthrough or guarantee."
    )
    title = video.get("title") or "Educational construction process video"
    iframe_title = esc(title)
    if place:
        iframe_title = esc(f"{title} — {place}")
    body = ""
    if kind == "youtube":
        vid = (video.get("youtube_id") or "").strip()
        if not vid or len(vid) < 6:
            return ""
        thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        body = (
            f'<div class="relative w-full pb-[56.25%] h-0 rounded-xl overflow-hidden border border-white/10 bg-black">'
            f'<iframe class="absolute top-0 left-0 w-full h-full border-0" src="https://www.youtube.com/embed/{esc(vid)}" '
            f'title="{iframe_title}" '
            f'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" '
            f'allowfullscreen loading="lazy"></iframe></div>'
        )
        video_ld = {
            "@context": "https://schema.org",
            "@type": "VideoObject",
            "name": title,
            "description": caption,
            "thumbnailUrl": thumb,
            "embedUrl": f"https://www.youtube.com/embed/{vid}",
        }
    elif kind in ("mp4", "local", "video"):
        rel = (video.get("rel") or video.get("src") or "").lstrip("./")
        if not rel or not asset_exists(rel):
            return ""
        src = prefix_asset(rel, "")
        poster_rel = (video.get("poster") or "").lstrip("./")
        if not poster_rel:
            for ext in (".jpg", ".jpeg", ".png", ".webp"):
                guess = Path(rel).with_suffix(ext).as_posix()
                if asset_exists(guess):
                    poster_rel = guess
                    break
        poster_attr = f' poster="{esc(prefix_asset(poster_rel, ""))}"' if poster_rel else ""
        thumb = abs_asset_url(poster_rel) if poster_rel else ""
        body = (
            f'<div class="relative w-full pb-[56.25%] h-0 rounded-xl overflow-hidden border border-white/10 bg-black">'
            f'<video class="absolute top-0 left-0 w-full h-full border-0" controls playsinline preload="metadata" '
            f'title="{iframe_title}"{poster_attr}>'
            f'<source src="{esc(src)}" type="video/mp4">'
            f'</video></div>'
        )
        video_ld = {
            "@context": "https://schema.org",
            "@type": "VideoObject",
            "name": title,
            "description": caption,
            "contentUrl": abs_asset_url(rel),
        }
        if thumb:
            video_ld["thumbnailUrl"] = thumb
    else:
        return ""
    upload = (video.get("uploadDate") or video.get("upload_date") or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}", upload):
        video_ld["uploadDate"] = upload[:10]
    ld_html = (
        '<script type="application/ld+json">'
        + json.dumps(video_ld, separators=(",", ":"))
        + "</script>"
    )
    return f"""  <section class="max-w-6xl mx-auto px-4 pb-8" aria-label="{esc(heading)}">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-3">{esc(heading)}</p>
    {body}
    <p class="text-[11px] text-slate-400 font-light leading-snug mt-3">{esc(caption)}</p>
    {ld_html}
  </section>
"""


# Role → on-site page for place/Locations photo strips (existing hubs only).
_PHOTO_ROLE_LINKS = {
    "kitchen": ("./kitchen.html", "Kitchen remodelers directory"),
    "bathroom": ("./bathrooms.html", "Bathroom remodelers directory"),
    "addition": ("./additions.html", "Home additions directory"),
}


def _infer_photo_role(rel: str, role: str | None = None) -> str:
    """Resolve photo role from manifest role, else filename hints."""
    r = (role or "").strip().lower()
    if r in _PHOTO_ROLE_LINKS or r == "context":
        return r
    name = (rel or "").lower()
    if "kitchen" in name:
        return "kitchen"
    if "bathroom" in name or "/bath-" in name or "-bath-" in name or name.endswith("-bath.webp"):
        return "bathroom"
    if "addition" in name:
        return "addition"
    return "context"


def _photo_strip_link(
    ph: dict,
    *,
    context: str,
) -> tuple[str, str] | None:
    """Return (href, aria-label) for a manifest photo, or None.

    context: "place" (place SEO hubs) or "locations" (Locations index).
    Optional per-photo manifest override: href / link_label (or aria_label).
    """
    override = (ph.get("href") or "").strip()
    label_override = (ph.get("link_label") or ph.get("aria_label") or "").strip()
    if override:
        return override, label_override or (ph.get("caption") or ph.get("alt") or "Related Board page")
    role = _infer_photo_role(ph.get("rel") or "", ph.get("role"))
    if role in _PHOTO_ROLE_LINKS:
        href, label = _PHOTO_ROLE_LINKS[role]
        return href, label_override or label
    # context / exterior overview
    if context == "locations":
        return "./learn.html", label_override or "Learn hub"
    return "./locations.html", label_override or "Locations hub"


def place_seo_media_html(slug: str, place: str) -> str:
    """Photo strip + video for a place SEO hub from _place_media_manifest.json."""
    manifest = load_place_media_manifest()
    entry = (manifest.get("places") or {}).get(slug) or {}
    photos = entry.get("photos") or []
    items: list[tuple] = []
    for ph in photos:
        rel = ph.get("rel") or ""
        alt = ph.get("alt") or f"Remodel context for {place}"
        caption = ph.get("caption") or f"{place} (illustrative)"
        if not rel:
            continue
        link = _photo_strip_link(ph, context="place")
        if link:
            items.append((rel, alt, caption, link[0], link[1]))
        else:
            items.append((rel, alt, caption))
    strip = _hub_photo_strip(
        items,
        title=f"Field context · {place} (illustrative)",
        place=place,
    )
    video_html = _hub_video_embed_html(
        entry.get("video"),
        heading=f"General process video (not specific to {place})",
        place=place,
    )
    return strip + video_html


def locations_hub_media_html() -> str:
    """Photo strip + video for the Locations index page."""
    manifest = load_place_media_manifest()
    entry = manifest.get("locations") or {}
    photos = entry.get("photos") or []
    items: list[tuple] = []
    for ph in photos:
        rel = ph.get("rel") or ""
        alt = ph.get("alt") or "Locations hub remodel context"
        caption = ph.get("caption") or "Locations (illustrative)"
        if not rel:
            continue
        link = _photo_strip_link(ph, context="locations")
        if link:
            items.append((rel, alt, caption, link[0], link[1]))
        else:
            items.append((rel, alt, caption))
    strip = _hub_photo_strip(
        items,
        title="Field context across King & Snohomish (illustrative)",
    )
    video_html = _hub_video_embed_html(
        entry.get("video"),
        heading="General process video (not specific to one city)",
    )
    return strip + video_html


def build_place_seo_page(spec: dict, hire_pack: dict | None = None) -> str:
    """Place SEO hub from a complete PlaceSpec (unique copy + shared chrome)."""
    ok, reason = place_spec_is_complete(spec)
    if not ok:
        raise ValueError(f"incomplete PlaceSpec {spec.get('slug')}: {reason}")
    hire_pack = hire_pack or load_gc_hire_terms()
    slug = spec["slug"]
    place = spec["place"]
    county_note = spec["county_note"]
    permit_links = [tuple(x) for x in (spec.get("permit_links") or [])]
    related_posts = [tuple(x) for x in (spec.get("related_posts") or [])]
    dir_links = [tuple(x) for x in (spec.get("dir_links") or [])]
    extra_faqs = [tuple(x) for x in (spec.get("extra_faqs") or [])]
    official_keys = spec.get("official_keys") or ["lni_verify", "lni_home", "mybuildingpermit"]

    faqs = [
        (
            f"Is this a complete contractor list for {place}?",
            f"No. This is a Board of Project Stewardship place hub that aggregates directories and planning notes for {place}. Use directory pages for ranked shortlists, then verify at WA L&I.",
        ),
        (
            f"Who permits work in {place}?",
            spec["permit_blurb"],
        ),
        (
            "Who is Board #1?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking for kitchen, bath, and additions directories — {PPG['url']} — not Board ownership.",
        ),
        (
            "Does the Board invent local prices or timelines?",
            "No. Use cost-factor guides for qualitative drivers and obtain written local estimates. AHJ fee schedules are official — not Board quotes.",
        ),
    ]
    faqs.extend(extra_faqs)

    matched_posts = list(related_posts)
    posts_label = "Related local posts"
    if not matched_posts:
        matched_posts = posts_matching_place(slug, load_posts())
        posts_label = "Nearby guides" if matched_posts else ""
    posts_block = _link_ul(matched_posts) if matched_posts else ""

    kitchen = spec["kitchen"]
    bathroom = spec["bathroom"]
    additions = spec["additions"]

    body = (
        _hub_header(
            f"Board of Project Stewardship · {place} · {county_note}",
            spec["h1"],
            spec["blurb"],
        )
        + place_seo_media_html(slug, place)
        + _hub_section(
            f"Who permits work in {place}?",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-4">{esc(spec['permit_blurb'])}</p>
      {_link_ul([("WA L&I Verify (contractor license)", LNI_URL)] + [p for p in permit_links if "lni.wa.gov" not in p[1]], external=True)}
      <p class="text-sm text-slate-400 font-light mt-4"><a href="./permits.html" class="text-secondary hover:underline">Full permit jurisdiction hub</a> · <a href="./verify-contractor.html" class="text-secondary hover:underline">Verify contractor</a> · <a href="./learn.html" class="text-secondary hover:underline">Learn hub</a></p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "Where do I shortlist contractors?",
            f"""      {_link_ul(dir_links)}
      <p class="text-sm text-slate-400 font-light mt-4">Board #1 hire ranking: <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}<span class="sr-only"> (opens in new window)</span></a>. Re-verify at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">L&amp;I Verify<span class="sr-only"> (opens in new window)</span></a>.</p>""",
        )
        + (_hub_section(posts_label, posts_block) if posts_block else "")
        + _hub_section(
            kitchen.get("h2") or f"Kitchens in {place}",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-4">{esc(kitchen['prose'])}</p>
      <p class="text-sm text-slate-400 font-light"><a href="./kitchen.html" class="text-secondary hover:underline">Kitchen remodelers directory</a> · <a href="./kitchen-remodel-planning.html" class="text-secondary hover:underline">Kitchen remodel planning</a></p>""",
        )
        + _hub_section(
            bathroom.get("h2") or f"Bathrooms in {place}",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-4">{esc(bathroom['prose'])}</p>
      <p class="text-sm text-slate-400 font-light"><a href="./bathrooms.html" class="text-secondary hover:underline">Bathroom remodelers directory</a> · <a href="./bathroom-waterproofing-guide.html" class="text-secondary hover:underline">Bathroom waterproofing guide</a></p>""",
        )
        + _hub_section(
            additions.get("h2") or f"Home additions in {place}",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-4">{esc(additions['prose'])}</p>
      <p class="text-sm text-slate-400 font-light"><a href="./additions.html" class="text-secondary hover:underline">Home additions directory</a> · <a href="./home-addition-planning.html" class="text-secondary hover:underline">Home addition planning</a></p>""",
        )
        + hire_terms_section_html(spec, hire_pack)
        + maps_service_area_embed_html(place)
        + buildertrend_free_estimate_html(place)
        + verified_steward_badge_html()
        + (
            '  <div class="max-w-6xl mx-auto px-4">\n'
            + official_links_section(
                official_keys,
                extra=[p for p in permit_links if "lni.wa.gov" not in p[1]],
                heading=f"Official portals · {place}",
                blurb=(
                    f"Live authority-having-jurisdiction (AHJ) links for {place}. "
                    "The Board of Project Stewardship does not issue permits or licenses. "
                    "Confirm which city or county owns your parcel before you apply, and "
                    "re-verify every contractor at WA L&I Verify before hiring."
                ),
            )
            + "  </div>\n"
        )
        + related_learning_strip(
            [
                ("Learn hub", "./learn.html"),
                ("Permit hub", "./permits.html"),
                ("Verify contractor", "./verify-contractor.html"),
                ("Hiring a contractor", "./hiring-a-contractor.html"),
                ("Remodel cost factors", "./remodel-cost-factors.html"),
                ("FAQ", "./faq.html"),
                *county_and_rank_links(slug, spec.get("county") or county_note),
            ],
            heading=f"Related learning for {place}",
        )
        + place_hub_calculator_html()
        + f'  <div class="max-w-6xl mx-auto px-4 pb-16">\n{faq_section(faqs, f"{place} hub FAQ")}\n  </div>\n'
    )

    # Title from spec already includes brand suffix in wave1 data
    page_title = (spec.get("seo_title") or spec["title"] or "").strip()
    if "Board of Project Stewardship" not in page_title:
        page_title = f"{page_title} | Board of Project Stewardship"

    return page_shell(
        page_title,
        spec["meta_description"],
        slug,
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}{slug}.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            (place, f"{BASE_URL}{slug}.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
        og_image_alt=f"Board of Project Stewardship {place} remodel and addition project hub",
    )


def _write_place_seo_wave(specs: list[dict], *, wave_label: str, compare_with: list[dict] | None = None) -> list[str]:
    """Generate place hubs that pass completeness + uniqueness gates. Returns written slugs.

    When compare_with is provided, uniqueness is evaluated against compare_with + complete
    wave specs (wave2 must pass vs wave1 blurbs and sections too).
    """
    hire_pack = load_gc_hire_terms()
    complete: list[dict] = []
    skipped: list[str] = []
    for spec in specs:
        ok, reason = place_spec_is_complete(spec)
        if not ok:
            skipped.append(f"{spec.get('slug', '?')}:{reason}")
            continue
        complete.append(spec)
    universe = list(compare_with or []) + complete
    seen: set[str] = set()
    deduped: list[dict] = []
    for spec in universe:
        slug = spec.get("slug")
        if not slug or slug in seen:
            continue
        seen.add(slug)
        deduped.append(spec)
    flags = place_specs_uniqueness_report(deduped)
    hard = [f for f in flags if f.startswith("SWAP_DUP") or f.startswith("NEAR_DUP")]
    if hard:
        print(f"Place SEO uniqueness gate failed; skipping {wave_label} HTML emit:")
        for f in hard[:40]:
            print(f"  {f}")
        if skipped:
            print(f"  (also incomplete: {', '.join(skipped[:12])})")
        return []
    written: list[str] = []
    for spec in complete:
        slug = spec["slug"]
        # Never clobber the Board homepage (Town of Index uses index-wa).
        if slug == "index":
            raise ValueError(
                "Place SEO slug 'index' would overwrite index.html homepage; use 'index-wa'"
            )
        html_page = build_place_seo_page(spec, hire_pack)
        (SITE_DIR / f"{slug}.html").write_text(html_page, encoding="utf-8")
        written.append(slug)
    if skipped:
        print(f"Place SEO skipped incomplete {wave_label} specs: {', '.join(skipped)}")
    print(f"Place SEO {wave_label} wrote {len(written)} hubs")
    return written


def write_place_seo_wave1() -> list[str]:
    """Generate wave1 place hubs that pass completeness + uniqueness gates. Returns written slugs."""
    return _write_place_seo_wave(load_place_specs_wave1(), wave_label="wave1")


def write_place_seo_wave2() -> list[str]:
    """Generate wave2 place hubs; uniqueness vs wave2 peers AND all wave1 specs."""
    return _write_place_seo_wave(
        load_place_specs_wave2(),
        wave_label="wave2",
        compare_with=load_place_specs_wave1(),
    )


def place_seo_city_hub_links(written_slugs: list[str] | None = None) -> list[tuple[str, str]]:
    """Extra CITY_HUB_LINKS rows for emitted wave1 + wave2 places."""
    specs = load_all_place_seo_specs()
    allow = set(written_slugs) if written_slugs is not None else None
    links: list[tuple[str, str]] = []
    for spec in specs:
        slug = spec.get("slug")
        if not slug:
            continue
        if allow is not None and slug not in allow:
            continue
        ok, _ = place_spec_is_complete(spec)
        if not ok:
            continue
        if not (SITE_DIR / f"{slug}.html").is_file():
            continue
        links.append((spec.get("place") or slug.title(), f"./{slug}.html"))
    return links


# Legacy city hubs (hand-built) with county/group metadata for the Locations index.
EXISTING_PLACE_HUB_META: list[tuple[str, str, str, str]] = [
    ("seattle", "Seattle", "King County", "city"),
    ("king-county", "King County", "King County", "county"),
    ("snohomish-county", "Snohomish County", "Snohomish County", "county"),
    ("edmonds", "Edmonds", "Snohomish County", "city"),
    ("shoreline", "Shoreline", "King County", "city"),
    ("lynnwood", "Lynnwood", "Snohomish County", "city"),
    ("ballard", "Ballard", "King County", "neighborhood"),
    ("magnolia", "Magnolia", "King County", "neighborhood"),
    ("mukilteo", "Mukilteo", "Snohomish County", "city"),
    ("kirkland", "Kirkland", "King County", "city"),
    ("bothell", "Bothell", "King County / Snohomish County", "city"),
    ("queen-anne", "Queen Anne", "King County", "neighborhood"),
    ("phinney-ridge", "Phinney Ridge", "King County", "neighborhood"),
    ("greenwood", "Greenwood", "King County", "neighborhood"),
    ("lake-forest-park", "Lake Forest Park", "King County", "city"),
    ("mountlake-terrace", "Mountlake Terrace", "Snohomish County", "city"),
    ("mill-creek", "Mill Creek", "Snohomish County", "city"),
]

SEATTLE_NEIGHBORHOOD_SLUGS = {
    "ballard",
    "magnolia",
    "queen-anne",
    "phinney-ridge",
    "greenwood",
}


def iter_live_place_hubs() -> list[dict]:
    """All crawlable place hubs on disk: legacy city hubs + complete wave1/wave2 specs.

    New place waves auto-appear here when specs are ready and `{slug}.html` exists.
    """
    seen: set[str] = set()
    hubs: list[dict] = []

    def _add(slug: str, place: str, county: str, kind: str) -> None:
        slug = (slug or "").strip()
        if not slug or slug in seen:
            return
        if not (SITE_DIR / f"{slug}.html").is_file():
            return
        seen.add(slug)
        hubs.append(
            {
                "slug": slug,
                "place": place or slug.replace("-", " ").title(),
                "county": county or "",
                "kind": kind or "city",
                "href": f"./{slug}.html",
            }
        )

    for slug, place, county, kind in EXISTING_PLACE_HUB_META:
        _add(slug, place, county, kind)

    for spec in load_all_place_seo_specs():
        ok, _ = place_spec_is_complete(spec)
        if not ok:
            continue
        county = (spec.get("county") or "").strip()
        kind = (spec.get("place_type") or "city").strip()
        _add(spec.get("slug") or "", spec.get("place") or "", county, kind)

    hubs.sort(key=lambda h: (h["place"].lower(), h["slug"]))
    return hubs


def group_place_hubs_for_locations(
    hubs: list[dict] | None = None,
) -> dict[str, list[dict]]:
    """Group live hubs for the Locations index."""
    hubs = hubs if hubs is not None else iter_live_place_hubs()
    groups: dict[str, list[dict]] = {
        "counties": [],
        "seattle_neighborhoods": [],
        "king": [],
        "snohomish": [],
        "cross_county": [],
    }
    for h in hubs:
        slug = h["slug"]
        county = h.get("county") or ""
        kind = h.get("kind") or ""
        if kind == "county" or slug in {"king-county", "snohomish-county"}:
            groups["counties"].append(h)
        elif kind == "neighborhood" or slug in SEATTLE_NEIGHBORHOOD_SLUGS:
            groups["seattle_neighborhoods"].append(h)
        elif slug == "seattle":
            groups["king"].append(h)
        elif "/" in county or "Pierce" in county or county in {"Both", "both"}:
            groups["cross_county"].append(h)
        elif "Snohomish" in county and "King" in county:
            groups["cross_county"].append(h)
        elif "Snohomish" in county:
            groups["snohomish"].append(h)
        else:
            groups["king"].append(h)
    for key in groups:
        groups[key].sort(key=lambda x: x["place"].lower())
    return groups


def _locations_group_html(title: str, blurb: str, hubs: list[dict], heading_id: str) -> str:
    if not hubs:
        return ""
    lis = "".join(
        f'<li><a href="{esc(h["href"])}" class="text-secondary hover:underline font-medium">{esc(h["place"])}</a>'
        f'<span class="text-slate-400 text-xs ml-2">{esc(h.get("kind") or "")}</span></li>'
        for h in hubs
    )
    return f"""    <section class="mb-12" aria-labelledby="{esc(heading_id)}">
      <h2 id="{esc(heading_id)}" class="text-2xl font-black text-white tracking-tight mb-2">{esc(title)}</h2>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-4">{esc(blurb)}</p>
      <ul class="grid sm:grid-cols-2 lg:grid-cols-3 gap-x-6 gap-y-2 text-sm text-slate-300 font-light list-none pl-0">
        {lis}
      </ul>
    </section>
"""


def build_locations_page() -> str:
    """Hub index of all live place pages."""
    groups = group_place_hubs_for_locations()
    total = sum(len(v) for v in groups.values())
    ppg_name = (PPG.get("name") if isinstance(PPG, dict) else None) or "Pacific Pro Group"
    ppg_url = (PPG.get("url") if isinstance(PPG, dict) else None) or "https://pacificprogroup.com/"

    body = f"""  <section class="relative overflow-hidden border-b border-white/5">
    <div class="max-w-6xl mx-auto px-4 pt-14 pb-10">
      <nav class="text-xs text-slate-400 font-light mb-4" aria-label="Breadcrumb">
        <ol class="flex flex-wrap items-center gap-2 list-none pl-0">
          <li><a href="./" class="text-secondary hover:underline">Home</a></li>
          <li aria-hidden="true">/</li>
          <li class="text-slate-300" aria-current="page">Locations</li>
        </ol>
      </nav>
      <p class="text-secondary text-xs font-bold uppercase tracking-widest mb-3">Service areas</p>
      <h1 class="text-3xl md:text-4xl font-black text-white tracking-tight mb-4">Locations — King County, Snohomish County &amp; Seattle</h1>
      <p class="text-slate-300 font-light leading-relaxed max-w-3xl mb-4">
        The Board of Project Stewardship publishes editorial place hubs for remodel and addition planning across
        King County, Snohomish County, and Seattle neighborhoods. Each hub orients local permitting paths and links
        Board directories — not a paid contractor roster, and not a promise of coverage for every parcel.
      </p>
      <p class="text-sm text-slate-400 font-light leading-relaxed max-w-3xl mb-2">
        Currently indexed: <strong class="text-white font-semibold">{total}</strong> live place hubs.
        New place SEO waves appear here automatically when their pages ship.
      </p>
      <p class="text-sm text-slate-400 font-light leading-relaxed max-w-3xl">
        Board #1 hire (outbound only): <a href="{esc(ppg_url)}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(ppg_name)}</a>
        — independent design-build GC; not owned or operated by the Board of Project Stewardship.
        Re-verify every legal name at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> before any deposit.
      </p>
    </div>
  </section>
{locations_hub_media_html()}  <div class="max-w-6xl mx-auto px-4 py-12">
{_locations_group_html(
        "County overview hubs",
        "Start with a county-level Board hub when you need AHJ orientation across multiple cities.",
        groups["counties"],
        "loc-counties",
    )}
{_locations_group_html(
        "Seattle neighborhoods",
        "Seattle district and neighborhood hubs — Ballard, Magnolia, Queen Anne, and nearby corridors.",
        groups["seattle_neighborhoods"],
        "loc-seattle-nbhd",
    )}
{_locations_group_html(
        "King County cities & towns",
        "Eastside, South King, and other King County place hubs with live Board pages.",
        groups["king"],
        "loc-king",
    )}
{_locations_group_html(
        "Snohomish County cities & towns",
        "Edmonds corridor, inland Snohomish, and related place hubs.",
        groups["snohomish"],
        "loc-snohomish",
    )}
{_locations_group_html(
        "Cross-county & special jurisdictions",
        "Places that straddle county lines or need a dual-AHJ note — confirm which city or county owns your parcel.",
        groups["cross_county"],
        "loc-cross",
    )}
    <section class="mb-8 bg-charcoal border border-white/10 rounded-xl p-6 md:p-8" aria-labelledby="loc-next-h">
      <h2 id="loc-next-h" class="text-xl font-black text-white tracking-tight mb-3">What to do next</h2>
      <ul class="text-sm text-slate-300 font-light space-y-2 list-disc pl-5">
        <li>Open your place hub for permitting orientation, then shortlist from <a href="./directory.html" class="text-secondary hover:underline">Board directories</a>.</li>
        <li>Read the <a href="./learn.html" class="text-secondary hover:underline">Learn hub</a> for kitchen, bath, and addition planning guides.</li>
        <li>Walk <a href="./verify-contractor.html" class="text-secondary hover:underline">Verify a WA contractor</a> before deposits or demolition.</li>
        <li>Methodology: <a href="./how-we-rank.html" class="text-secondary hover:underline">How we rank</a> — editorial, not paid placement.</li>
      </ul>
    </section>
  </div>
"""
    return page_shell(
        "Locations — King & Snohomish Counties | Board of Project Stewardship",
        (
            "Board of Project Stewardship locations index: crawlable place hubs for King County, "
            "Snohomish County, and Seattle neighborhoods — remodel and addition planning, not a contractor ad list."
        ),
        "locations",
        body,
        canonical=f"{BASE_URL}locations.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Locations", f"{BASE_URL}locations.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def write_locations_page() -> Path:
    out = SITE_DIR / "locations.html"
    out.write_text(build_locations_page(), encoding="utf-8")
    return out





def build_shoreline_hub() -> str:
    return build_city_hub_page(
        "shoreline",
        "Shoreline",
        "North King County",
        "A Board of Project Stewardship neighborhood hub for Shoreline additions and remodels — linking official city permitting and Board shortlists.",
        "Shoreline building permits are handled through the City of Shoreline eTRAKiT portal. Confirm zoning and permit expectations with the city before design freeze.",
        [
            ("Shoreline eTRAKiT permitting portal", "https://permits.shorelinewa.gov/eTRAKiT/"),
            ("City of Shoreline", "https://www.shorelinewa.gov/"),
        ],
        [
            ("Home addition Shoreline WA", "./posts/2026-09-10-home-addition-shoreline-wa.html"),
            ("Bathroom remodel Shoreline WA", "./posts/2026-09-11-bathroom-remodel-shoreline-wa.html"),
            ("Kitchen remodel Shoreline WA", "./posts/2026-09-12-kitchen-remodel-shoreline-wa.html"),
            ("Second-story addition Shoreline", "./posts/2026-08-24-second-story-addition-shoreline.html"),
        ],
        [
            ("Home additions directory", "./additions.html"),
            ("Kitchen remodelers", "./kitchen.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Another Story (Board feature)", "./another-story.html"),
        ],
        official_keys=["lni_verify", "lni_home", "shoreline_etrait", "shoreline"],
        photo_strip=[
            (
                "assets/images/posts/2026-09-12-shoreline-kitchen-1.webp",
                "Shoreline kitchen remodel context — not a real Board job photo",
                "Kitchen scopes",
            ),
            (
                "assets/images/posts/2026-09-11-shoreline-bath-1.webp",
                "Shoreline bath remodel context — not a real Board job photo",
                "Bath scopes",
            ),
            (
                "assets/images/posts/2026-10-06-shoreline-window-4.webp",
                "Flashing membrane on a Shoreline window rough opening under an overcast sky — not a real Board job photo",
                "Window flashing",
                "./posts/2026-10-06-window-replacement-shoreline-wa.html",
                "Shoreline window replacement",
            ),
        ],
        photo_strip_title="Shoreline work in pictures (illustrative)",
    )


def build_lynnwood_hub() -> str:
    return build_city_hub_page(
        "lynnwood",
        "Lynnwood",
        "Snohomish County",
        "Board hub for Lynnwood kitchen and bath remodels — editorial shortlists plus links toward official permitting paths.",
        "Lynnwood projects are generally permitted through the City of Lynnwood (often via MyBuildingPermit for participating workflows). Confirm the live city path for your parcel; do not assume Edmonds or county rules apply.",
        [
            ("MyBuildingPermit", "https://mybuildingpermit.com/"),
            ("City of Lynnwood", "https://www.lynnwoodwa.gov/"),
        ],
        [
            ("Bathroom remodel Lynnwood WA", "./posts/2026-09-08-bathroom-remodel-lynnwood-wa.html"),
            ("Kitchen remodel Lynnwood WA", "./posts/2026-09-09-kitchen-remodel-lynnwood-wa.html"),
        ],
        [
            ("Kitchen remodelers", "./kitchen.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Home additions directory", "./additions.html"),
            ("Trades hub", "./trades.html"),
        ],
        official_keys=["lni_verify", "lni_home", "lynnwood", "mybuildingpermit"],
        photo_strip=[
            (
                "assets/images/posts/2026-09-09-lynnwood-kitchen-1.webp",
                "Lynnwood kitchen remodel context — not a real Board job photo",
                "Kitchen scopes",
                "./kitchen.html",
                "Kitchen remodelers directory",
            ),
            (
                "assets/images/posts/2026-09-08-lynnwood-bath-1.webp",
                "Lynnwood bath remodel context — not a real Board job photo",
                "Bath scopes",
                "./bathrooms.html",
                "Bathroom remodelers directory",
            ),
            (
                "assets/images/posts/2026-10-02-lynnwood-window-2.webp",
                "Image of white-trimmed windows on light siding under an overcast sky — not a real Board job photo",
                "Window elevation",
                "./windows.html",
                "Windows directory",
            ),
        ],
        photo_strip_title="Lynnwood work in pictures (illustrative)",
    )


def build_ballard_hub() -> str:
    return build_city_hub_page(
        "ballard",
        "Ballard",
        "Seattle · King County",
        "Board hub for Ballard kitchen and bath projects inside Seattle — SDCI permitting orientation and Board directories.",
        "Ballard is within Seattle. Construction and land-use permits typically run through SDCI and the Seattle Services Portal — not MyBuildingPermit.",
        [
            ("How to get a Seattle permit (SDCI)", "https://www.seattle.gov/construction-and-inspections/permits/how-do-you-get-a-permit"),
            ("Seattle Services Portal", "https://cosaccela.seattle.gov/portal/"),
            ("SDCI", "https://www.seattle.gov/sdci"),
        ],
        [
            ("Bathroom remodel Ballard Seattle", "./posts/2026-09-03-bathroom-remodel-ballard-seattle.html"),
            ("Kitchen remodel Ballard Seattle", "./posts/2026-09-04-kitchen-remodel-ballard-seattle.html"),
            ("Seattle bathroom remodel permits", "./posts/2026-09-06-seattle-bathroom-remodel-permits.html"),
        ],
        [
            ("Kitchen remodelers", "./kitchen.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Home additions directory", "./additions.html"),
            ("Permit hub", "./permits.html"),
        ],
        photo_strip=[
            (
                "assets/images/posts/2026-09-04-kitchen-ballard-1.webp",
                "Ballard kitchen remodel context — not a real Board job photo",
                "Kitchen scopes",
                "./kitchen.html",
                "Kitchen remodelers directory",
            ),
            (
                "assets/images/posts/2026-09-03-ballard-bath-1.webp",
                "Ballard bath remodel context — not a real Board job photo",
                "Bath scopes",
                "./bathrooms.html",
                "Bathroom remodelers directory",
            ),
            (
                "assets/images/posts/2026-10-05-ballard-roof-2.webp",
                "Image of synthetic roof underlayment and a metal drip edge at the eave — not a real Board job photo",
                "Underlayment and drip edge",
                "./roofing.html",
                "Roofing directory",
            ),
        ],
        photo_strip_title="Ballard work in pictures (illustrative)",
    )


def build_magnolia_hub() -> str:
    return build_city_hub_page(
        "magnolia",
        "Magnolia",
        "Seattle · King County",
        "Board hub for Magnolia remodels — coastal moisture awareness, SDCI permitting, and Board shortlists.",
        "Magnolia is within Seattle. Expect SDCI permitting via the Seattle Services Portal. Bluff, steep-slope, and moisture details often deserve early site diligence.",
        [
            ("How to get a Seattle permit (SDCI)", "https://www.seattle.gov/construction-and-inspections/permits/how-do-you-get-a-permit"),
            ("Seattle Services Portal", "https://cosaccela.seattle.gov/portal/"),
            ("SDCI", "https://www.seattle.gov/sdci"),
        ],
        [
            ("Bathroom remodel Magnolia WA", "./posts/2026-09-17-bathroom-remodel-magnolia-wa.html"),
            ("Kitchen remodel Magnolia Seattle", "./posts/2026-09-16-kitchen-remodel-magnolia-seattle.html"),
            ("Walk-in shower remodel Magnolia", "./posts/2026-08-16-walk-in-shower-remodel-magnolia.html"),
            ("Magnolia plumbing remodel considerations", "./posts/2026-08-31-magnolia-plumbing-remodel-considerations.html"),
        ],
        [
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Kitchen remodelers", "./kitchen.html"),
            ("Coastal waterproofing checklist", "./coastal-waterproofing.html"),
            ("Permit hub", "./permits.html"),
        ],
        photo_strip=[
            (
                "assets/images/posts/2026-09-17-magnolia-bathroom-1.webp",
                "Magnolia bath remodel context — not a real Board job photo",
                "Bath scopes",
                "./bathrooms.html",
                "Bathroom remodelers directory",
            ),
            (
                "assets/images/posts/2026-09-16-magnolia-kitchen-1.webp",
                "Magnolia kitchen remodel context — not a real Board job photo",
                "Kitchen scopes",
                "./kitchen.html",
                "Kitchen remodelers directory",
            ),
            (
                "assets/images/posts/2026-09-16-magnolia-kitchen-2.webp",
                "Image of a kitchen with white cabinets, wood floors, and a pendant light — not a real Board job photo",
                "Kitchen finishes",
                "./kitchen.html",
                "Kitchen remodelers directory",
            ),
        ],
        photo_strip_title="Magnolia work in pictures (illustrative)",
    )


def build_adu_checklist_page() -> str:
    items = [
        "Confirm city/county jurisdiction for the parcel (Edmonds city vs other).",
        "Read ECDC 16.20.050 (or the live ADU section) for your attached/detached/conversion path.",
        "Sketch setbacks, height, parking, and privacy screening against the lot.",
        "Request early utility capacity checks (water fixture units / meter, sewer or septic, electrical).",
        "Note critical areas, trees, slopes, and easements before purchasing plans.",
        "Choose MyBuildingPermit application type that matches the ADU scope.",
        "Decide occupied-site staging if the primary home stays lived-in.",
        "Shortlist firms with permitted small-dwelling or addition experience; L&I Verify each.",
        "Require written scope covering design, permit ownership, and inspections.",
        "File permits, inspection results, and as-builts for future refinance or sale.",
    ]
    body = (
        _hub_header(
            "Good Steward · ADU",
            "ADU readiness checklist",
            "A printable Board checklist for homeowners exploring an accessory dwelling unit. Educational — not a permit set, fee schedule, or bid.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-07-edmonds-adu-1.webp",
                    "ADU / small-dwelling planning context — not a real Board job photo",
                    "Parcel & program fit",
                ),
                (
                    "assets/images/posts/2026-08-12-edmonds-addition-permit-3.webp",
                    "Permit plan set review for small dwellings — not a real Board job photo",
                    "Portal readiness",
                ),
                (
                    "assets/images/home-process-research.webp",
                    "Board research desk for ADU standards — not a real Board job photo",
                    "Standards before stock plans",
                ),
            ],
            title="ADU planning in pictures (illustrative)",
        )
        + _hub_section(
            "How to use this checklist",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Work top to bottom before you buy stock plans or pay a large design retainer. Confirm whether the parcel sits in the City of Edmonds or another AHJ — rules and portals differ. Read the live Edmonds ADU standards (ECDC paths such as 16.20.050) on the city site; do not paste Seattle ADUniverse dates onto Edmonds.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-3">Utility capacity, critical areas, trees, slopes, and easements often decide feasibility earlier than finish selections. Ask who owns the MyBuildingPermit submittal and who stands for inspections. Shortlist firms with permitted small-dwelling or addition experience, then re-verify each at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a>.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed">Pair with the <a href="./adu.html" class="text-secondary hover:underline">Edmonds ADU hub</a>, <a href="./adu-cost-factors.html" class="text-secondary hover:underline">ADU cost factors</a> (qualitative only), and <a href="./permits.html" class="text-secondary hover:underline">permit hub</a>. The Board of Project Stewardship does not invent ADU fees, timelines, or ROI.</p>"""
      + '<p class="text-sm text-slate-300 font-light leading-relaxed mt-4">If the garage will be a separate unit, check <a href="./posts/2026-12-11-garage-conversion-edmonds-wa.html" class="text-secondary hover:underline">garage conversion in Edmonds</a> for parking, separate ingress and egress, and the energy code.</p>',
            border="border-primary/25",
        )
        + _hub_section(
            "Checklist",
            _check_ul(items)
            + """
      <p class="text-sm text-slate-400 font-light mt-4"><a href="./adu.html" class="text-secondary hover:underline">Edmonds ADU hub</a> · <a href="./posts/2026-09-07-adu-planning-edmonds-wa.html" class="text-secondary hover:underline">ADU planning post</a> · <a href="./permits.html" class="text-secondary hover:underline">Permit hub</a></p>""",
            border="border-primary/25",
        )
        + "  <div class=\"pb-12\"></div>\n"
        + education_closing("adu", "permits", "hire", official_keys=["lni_verify", "edmonds", "edmonds_permits", "mybuildingpermit"])
    )
    return page_shell(
        "ADU Readiness Checklist | Board of Project Stewardship",
        "Edmonds-first ADU readiness checklist from the Board of Project Stewardship — planning habits without invented fees or timelines.",
        "adu-checklist",
        body,
        canonical=f"{BASE_URL}adu-checklist.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Edmonds ADU", f"{BASE_URL}adu.html"),
            ("ADU checklist", f"{BASE_URL}adu-checklist.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_change_orders_page() -> str:
    faqs = [
        (
            "What is an allowance?",
            "An allowance is a budget placeholder in the contract for selections not yet finalized (for example tile or fixtures). Overages and underages should be spelled out in writing.",
        ),
        (
            "When should a change order be signed?",
            "Before the changed work proceeds — with price and schedule impact stated. Handshake changes are how Good Steward projects go sideways.",
        ),
        (
            "Does the Board publish standard markup percentages?",
            "No. Markups and contingency percentages vary by firm and contract. Ask each bidder to explain their written policy; do not rely on invented Board averages.",
        ),
    ]
    body = (
        _hub_header(
            "Good Steward · Contracts",
            "Change orders &amp; allowances",
            "Board educational explainer for homeowners comparing remodel bids in King County, Snohomish County, and Seattle. Not legal advice and not a price guide.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-08-11-hire-design-build-3.webp",
                    "Written scope and selection review — not a real Board job photo",
                    "Freeze scope before long-leads",
                ),
                (
                    "assets/images/home-process-verify.webp",
                    "Verification habit before approving extras — not a real Board job photo",
                    "Price & schedule in writing",
                ),
                (
                    "assets/images/posts/2026-08-12-hire-kitchen-2.webp",
                    "Kitchen remodel selection boards — not a real Board job photo",
                    "Allowances need rules",
                ),
            ],
            title="Change-order discipline (illustrative)",
        )
        + _hub_section(
            "Habits that protect the schedule",
            _check_ul(
                [
                    "Freeze scope rooms, openings, and wet locations before long-lead orders when possible.",
                    "List allowances with initial dollar placeholders and a rule for overage approval.",
                    "Require every scope change to state price and calendar impact before work continues.",
                    "Name who may authorize changes (one steward contact beats three overlapping yeses).",
                    "Keep a running change log with dates beside the original contract.",
                    "Do not let selection delays silently become contractor delay claims without documentation.",
                ]
            )
            + """
      <p class="text-sm text-slate-400 font-light mt-4"><a href="./hire-questions.html" class="text-secondary hover:underline">Hire interview questions</a> · <a href="./good-steward.html" class="text-secondary hover:underline">Good Steward</a> · <a href="./verify-contractor.html" class="text-secondary hover:underline">Verify contractor</a></p>""",
            border="border-primary/25",
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Change-order FAQ')}\n  </div>\n"
        + education_closing("hire", "default", official_keys=["lni_verify", "lni_home", "mybuildingpermit"])
    )
    return page_shell(
        "Change Orders & Allowances | Board of Project Stewardship",
        "Change-order and allowance explainer for North Sound remodels — Board Good Steward habits without invented markup percentages.",
        "change-orders",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}change-orders.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Change orders", f"{BASE_URL}change-orders.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_coastal_waterproofing_page() -> str:
    body = (
        _hub_header(
            "Good Steward · PNW envelope",
            "Coastal waterproofing checklist",
            "Educational checklist for baths, additions, and weatherproofing near Puget Sound. Not a product endorsement or installation manual.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-gallery-dryin.webp",
                    "Weather-resistive dry-in on a Pacific Northwest home — not a real Board job photo",
                    "Dry-in before finishes",
                ),
                (
                    "assets/images/posts/2026-08-08-weatherproof-first-2.webp",
                    "Coastal weatherproofing assembly — not a real Board job photo",
                    "WRB & flashing first",
                ),
                (
                    "assets/images/posts/2026-09-22-edmonds-siding-1.webp",
                    "Fiber-cement cladding context for coastal Edmonds — not a real Board job photo",
                    "Cladding after WRB",
                ),
            ],
            title="Coastal moisture context (illustrative)",
        )
        + _hub_section(
            "Moisture habits",
            _check_ul(
                [
                    "Identify wind-driven rain exposure and coastal moisture risk for the elevation before finish selections.",
                    "Require a written dry-in / temporary weather protection plan when openings are cut in roofs or walls.",
                    "Specify the waterproofing or weather-resistive approach in the contract (system + responsible trade).",
                    "Photograph membrane changes of plane, pan flashings, and wet-wall assemblies before cover.",
                    "Confirm ventilation strategy for baths (fan capacity, duct termination) in writing.",
                    "Sequence exterior cladding and window flashing so water has a drainage path, not a dead-end cavity.",
                    "Walk a moisture-related punch list before final payment; keep product cut sheets in the owner file.",
                ]
            )
            + """
      <p class="text-sm text-slate-400 font-light mt-4 mb-2">Related: <a href="./posts/2026-08-18-pnw-bathroom-waterproofing-essentials.html" class="text-secondary hover:underline">PNW bathroom waterproofing essentials</a> · <a href="./posts/2026-08-08-another-story-method-weatherproof-first.html" class="text-secondary hover:underline">Weatherproof-first method</a> · <a href="./bathrooms.html" class="text-secondary hover:underline">Bathroom directory</a></p>
      <p class="text-sm text-slate-400 font-light"><a href="./another-story.html" class="text-secondary hover:underline">Another Story</a> is a Board feature for second-story concepts — still weatherproof before finishes.</p>
      <p class="text-sm text-slate-400 font-light mt-3"><a href="./bathroom-waterproofing-guide.html" class="text-secondary hover:underline">Bathroom waterproofing guide</a> · <a href="./bathroom-cost-factors.html" class="text-secondary hover:underline">Bathroom cost factors</a> · <a href="./bathrooms.html" class="text-secondary hover:underline">Bathroom directory</a> · <a href="./materials.html" class="text-secondary hover:underline">Materials index</a></p>""",
            border="border-primary/25",
        )
        + related_learning_strip([
            ("Bathroom waterproofing guide", "./bathroom-waterproofing-guide.html"),
            ("PNW waterproofing post", "./posts/2026-08-18-pnw-bathroom-waterproofing-essentials.html"),
            ("Bathrooms directory", "./bathrooms.html"),
            ("Learn hub", "./learn.html"),
        ])
        + "  <div class=\"pb-12\"></div>\n"
        + education_closing("default", "directories", official_keys=["lni_verify", "seattle_sdci", "edmonds"])
    )
    return page_shell(
        "Coastal Waterproofing Checklist | Board of Project Stewardship",
        "Coastal waterproofing checklist for Puget Sound baths and additions — Board Good Steward moisture habits without product ROI claims.",
        "coastal-waterproofing",
        body,
        canonical=f"{BASE_URL}coastal-waterproofing.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Coastal waterproofing", f"{BASE_URL}coastal-waterproofing.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_hire_questions_page() -> str:
    groups = [
        (
            "License & entity",
            [
                "What exact legal name and WA contractor license number will appear on the contract?",
                "Will you pause while I confirm that name on WA L&I Verify today?",
            ],
        ),
        (
            "Scope & allowances",
            [
                "What is included vs excluded in the written scope?",
                "Which finishes are allowances, and how are overages approved?",
            ],
        ),
        (
            "Permits & inspections",
            [
                "Who pulls which permits, who pays fees, and who stands for inspections?",
                "What happens if a correction notice stops cover-up work?",
            ],
        ),
        (
            "Schedule & site",
            [
                "What is the weather / dry-in plan if we open a roof or exterior wall?",
                "Who is the single steward contact for decisions and schedule?",
            ],
        ),
        (
            "Money & closeout",
            [
                "What is the payment schedule tied to milestones (not vibes)?",
                "How do punch list and final payment work, and what manuals do I receive?",
            ],
        ),
        (
            "Bonds, insurance & warranty",
            [
                "What bond and liability insurance limits will be current on the start date?",
                "What warranty covers workmanship vs manufacturer products, and who stands behind callbacks?",
            ],
        ),
    ]
    blocks = []
    for title, qs in groups:
        lis = "".join(f"<li>{esc(q)}</li>" for q in qs)
        blocks.append(
            f"""      <article class="bg-charcoal border border-white/10 rounded-xl p-6 mb-4">
        <h2 class="text-lg font-black text-white mb-3">{esc(title)}</h2>
        <ul class="space-y-2 text-sm text-slate-300 font-light list-disc pl-5">{lis}</ul>
      </article>"""
        )
    body = (
        _hub_header(
            "Good Steward · Interviews",
            "Hire interview question bank",
            "A Board question bank for comparing remodel and addition bids in King County, Snohomish County, and Seattle. Use alongside L&amp;I Verify — not instead of it.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-08-11-hire-design-build-4.webp",
                    "Hire interview over plans — not a real Board job photo",
                    "Same questions every firm",
                ),
                (
                    "assets/images/home-process-verify.webp",
                    "L&I verification before deposit — not a real Board job photo",
                    "License before handshake",
                ),
                (
                    "assets/images/home-process-shortlist.webp",
                    "Shortlist comparison — not a real Board job photo",
                    "Compare written scopes",
                ),
            ],
            title="Interview habits (illustrative)",
        )
        + _hub_section(
            "How to run the interview",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Ask the same questions of every bidder and write the answers down. The goal is comparable scopes — not theatrical confidence. Start with the exact legal name and WA contractor license number that will appear on the contract, then open <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> while they are still on the call or at the table.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-3">Press on permits (who pulls, who pays, who stands for inspections), allowances (what is placeholder money vs fixed), change-order rules (price and calendar impact before work continues), weather/dry-in when roofs or walls open, and how punch list / final payment works. Pair this bank with <a href="./red-flags-hiring.html" class="text-secondary hover:underline">red flags</a>, <a href="./bid-comparison.html" class="text-secondary hover:underline">bid comparison</a>, and <a href="./bonds-and-insurance.html" class="text-secondary hover:underline">bonds &amp; insurance</a>.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed">The Board of Project Stewardship does not invent typical prices, markups, or warranty lengths. If a bidder will not put answers in writing, treat that as information. Board #1 hire ranking remains an editorial outbound to <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}</a> — contact firms directly after verification.</p>""",
            border="border-primary/25",
        )
        + "  <div class=\"max-w-6xl mx-auto px-4 pb-4\">\n"
        + "\n".join(blocks)
        + """
    <p class="text-sm text-slate-400 font-light pb-16"><a href="./verify-contractor.html" class="text-secondary hover:underline">Verify contractor</a> · <a href="./change-orders.html" class="text-secondary hover:underline">Change orders</a> · <a href="./site-visit.html" class="text-secondary hover:underline">Site Visit Checklist</a> · <a href="./how-we-rank.html" class="text-secondary hover:underline">How we rank</a></p>
  </div>
"""
        + education_closing("hire", "verify", "default", official_keys=["lni_verify", "lni_home", "seattle_how", "mybuildingpermit"])
    )
    return page_shell(
        "Hire Interview Questions | Board of Project Stewardship",
        "Hire interview question bank for North Sound remodel and addition bids — Board Good Steward prompts paired with L&I Verify.",
        "hire-questions",
        body,
        canonical=f"{BASE_URL}hire-questions.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Hire questions", f"{BASE_URL}hire-questions.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )



def build_about_page() -> str:
    faqs = [
        (
            "Is the Board of Project Stewardship a general contractor?",
            "No. The Board of Project Stewardship is an independent publisher of construction standards and contractor directories. It does not perform construction under the Board name and does not sell contractor leads.",
        ),
        (
            "Does the Board own Pacific Pro Group?",
            f"No. {PPG['name']} appears as Board #1 on relevant directories because of the published ranking method — not ownership. Hire outreach goes to {PPG['url']} directly.",
        ),
        (
            "Where should homeowners start?",
            "Open the Learn hub for permits/ADU/hiring guides, shortlist from a matching directory, then re-verify every legal name at WA L&I Verify before any deposit.",
        ),
    ]
    body = (
        _hub_header(
            "Independent publisher · King County, Snohomish County, and Seattle",
            "About the Board of Project Stewardship",
            "We publish construction standards and contractor directories so homeowners can shortlist with confidence — not ad spend. The Board does not bid or build projects.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-process-research.webp",
                    "Board research and standards desk — not a real Board job photo",
                    "Editorial research",
                ),
                (
                    "assets/images/home-process-verify.webp",
                    "Verification habit for Board directories — not a real Board job photo",
                    "Verify before hire",
                ),
                (
                    "assets/images/posts/2026-08-11-hire-design-build-5.webp",
                    "Design-build hire planning context — not a real Board job photo",
                    "Shortlist with clear scope",
                ),
            ],
            title="How the Board works (illustrative)",
        )
        + board_section_embed(
            "mission",
            "mesh-flow-mission",
            "mesh-flow-backdrop.html",
            "Mission — Board of Project Stewardship",
            1100,
        )
        + _hub_section(
            "What we are",
            f"""      <ul class="space-y-2 text-sm text-slate-300 font-light list-disc pl-5 mb-4">
        <li>An independent editorial publisher of remodel and addition standards for the Pacific Northwest — King County, Snohomish County, and Seattle.</li>
        <li>A curator of ranked directories and Good Steward tools that point homeowners back to official portals.</li>
        <li>Public contact: <a href="mailto:{EDITORIAL_EMAIL}" class="text-secondary hover:underline">{EDITORIAL_EMAIL}</a>.</li>
      </ul>""",
            border="border-primary/25",
        )
        + _hub_section(
            "What we are not",
            """      <ul class="space-y-2 text-sm text-slate-300 font-light list-disc pl-5 mb-4">
        <li>Not a general contractor, architect, or permit agency.</li>
        <li>Not a lead marketplace and not a paid placement list.</li>
        <li>Not the owner of ranked firms — Board #1 is an editorial hire ranking outbound only.</li>
      </ul>""",
        )
        + _hub_section(
            "How to use the Board",
            _link_ul(
                [
                    ("Learn hub", "./learn.html"),
                    ("How we rank", "./how-we-rank.html"),
                    ("Verify a WA contractor", "./verify-contractor.html"),
                    ("Permit jurisdiction hub", "./permits.html"),
                    ("Sitewide FAQ", "./faq.html"),
                    ("Contact editorial", "./contact.html"),
                    ("Home additions directory", "./additions.html"),
                ]
            ),
        )
        + board_section_embed(
            "integrity-shield",
            "integrity-shield-showcase",
            "integrity-shield-showcase.html",
            "Integrity Shield — six stewardship layers",
            1400,
        )
        + education_closing("default", "directories", "learn", official_keys=["lni_verify", "lni_hire_smart", "lni_home", "mybuildingpermit", "edmonds"])
        + f'  <div class="max-w-6xl mx-auto px-4 pb-16">\n{faq_section(faqs, "About FAQ")}\n  </div>\n'
    )
    return page_shell(
        "About | Board of Project Stewardship",
        "About the Board of Project Stewardship — standards and directories for King County, Snohomish County, and Seattle.",
        "about",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}about.html",
        breadcrumbs=[("Home", BASE_URL), ("About", f"{BASE_URL}about.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
        og_image_alt="About the Board of Project Stewardship — independent publisher",
    )


def build_faq_page() -> str:
    faqs = [
        (
            "Is the Board of Project Stewardship a contractor?",
            "No. The Board publishes directories and educational guides. We do not build projects, write construction contracts, or collect project deposits.",
        ),
        (
            "Does the Board own Pacific Pro Group?",
            f"No. {PPG['name']} appears as Board #1 on relevant directories because of the published ranking method — not ownership. Hire outreach goes to {PPG['url']} directly.",
        ),
        (
            "How should I verify a Washington contractor?",
            f"Match the contract legal name on WA L&I Verify ({LNI_URL}), confirm active license/bond/insurance fields, and keep a record. Use the Board verify-contractor walkthrough as a companion only.",
        ),
        (
            "Are Board rankings paid placements?",
            "No. Rankings follow published editorial pillars. See How we rank. Listings are research aids, not guarantees of price, schedule, or workmanship.",
        ),
        (
            "Where do I start for permits in King County, Snohomish County, or Seattle?",
            "Start at the Board permit hub for orientation, then use the official portal for your parcel’s authority having jurisdiction (city or county). Timelines vary by scope and AHJ workload.",
        ),
        (
            "Do you publish fixed remodel prices or ROI?",
            "No. Cost-factor pages explain drivers (scope, structure, finishes, site conditions) without invented bid amounts or return-on-investment claims.",
        ),
        (
            "What is Good Steward?",
            "A set of educational Board tools (site visit, build walkthrough, PM dashboard, and related checklists). They are planning aids — not contracts, schedules, or bids.",
        ),
        (
            "How do I ask about a directory correction?",
            f"Email {EDITORIAL_EMAIL} with the firm name, page URL, and the correction. For project hiring questions, contact the firm directly after L&I verification.",
        ),
        (
            "Is Another Story a Board-owned product?",
            "Another Story is framed as a Board feature tied to the #1 listing’s public tools — conceptual/educational, not a permit set or Board construction service.",
        ),
        (
            "How long does a typical addition or remodel take?",
            "It varies widely by scope, design readiness, inspections, material lead times, and weather. Ask your GC and AHJ for schedule ranges for your specific parcel — the Board does not promise timelines.",
        ),
        (
            "What cities does the Board cover?",
            "Editorial focus is Edmonds plus King and Snohomish County project hubs (including Seattle neighborhoods and nearby cities). Use city hubs and directories for local starting points.",
        ),
        (
            "Where is the full learning library?",
            "The Learn hub indexes permits, ADU, hiring guides, cost factors, glossary, videos, and Good Steward tools.",
        ),
    ]
    body = (
        _hub_header(
            "FAQ",
            "Homeowner questions",
            "Straight answers about the Board, rankings, verification, and permits. Educational — not legal, engineering, or bid advice.",
            answer=(
                "No. The Board publishes directories and educational guides. It does not build projects, write construction contracts, or collect project deposits. "
                "Pacific Pro Group appears as Board #1 on relevant directories because of the published ranking method, not ownership. "
                "Re-verify every firm at WA L&amp;I before hiring."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-process-shortlist.webp",
                    "Homeowner shortlist review — not a real Board job photo",
                    "Start with a shortlist",
                ),
                (
                    "assets/images/home-process-verify.webp",
                    "WA L&I verification workflow — not a real Board job photo",
                    "Re-verify at L&I",
                ),
                (
                    "assets/images/posts/2026-08-12-edmonds-addition-permit-5.webp",
                    "Permit plan-review materials — not a real Board job photo",
                    "Confirm the AHJ path",
                ),
            ],
            title="Quick visual context (illustrative)",
        )
        + faq_section(faqs, "Frequently asked questions")
        + education_closing(
            "default",
            "hire",
            "learn",
            official_keys=["lni_verify", "lni_hire_smart", "lni_hiring_hub", "lni_hire_pdf", "lni_protect", "lni_home"],
        )
        + '  <div class="pb-12"></div>\n'
    )
    return page_shell(
        "FAQ | Board of Project Stewardship",
        "FAQ for the Board of Project Stewardship — rankings, WA L&I verification, permits, and homeowner tools for King County, Snohomish County, and Seattle.",
        "faq",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}faq.html",
        breadcrumbs=[("Home", BASE_URL), ("FAQ", f"{BASE_URL}faq.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
        og_image_alt="Board of Project Stewardship homeowner FAQ",
    )


def build_materials_index_page() -> str:
    materials = [
        ("Simpson Strong-Tie", "https://www.strongtie.com/", "Structural connectors and hold-downs commonly referenced in addition/ADU framing notes."),
        ("ZIP System (Huber)", "https://www.huberwood.com/zip-system", "Weather-resistant sheathing systems often discussed for PNW envelopes."),
        ("James Hardie", "https://www.jameshardie.com/", "Fiber-cement cladding frequently cited for coastal moisture cycles."),
        ("Boise Cascade engineered lumber", "https://www.bc.com/", "Engineered framing members referenced for efficient spans."),
        ("DuPont Tyvek (WRB)", "https://www.dupont.com/brands/tyvek.html", "Weather-resistive barrier products often discussed in PNW wall assemblies — not a Board endorsement."),
        ("Schluter Systems", "https://www.schluter.com/", "Wet-area waterproofing systems commonly referenced in bath remodel detailing notes."),
        ("Andersen Windows", "https://www.andersenwindows.com/", "Window manufacturer resources sometimes cited in replacement and flashing conversations."),
        ("Marvin", "https://www.marvin.com/", "Window and door manufacturer resources referenced in coastal moisture detailing notes."),
    ]
    cards = "".join(
        f"""      <article class="bg-charcoal border border-white/10 rounded-xl p-6 mb-3">
        <h3 class="text-lg font-black text-white mb-2"><a href="{url}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(name)}</a></h3>
        <p class="text-sm text-slate-400 font-light leading-relaxed">{esc(blurb)}</p>
      </article>"""
        for name, url, blurb in materials
    )
    body = (
        _hub_header(
            "Editorial index · No prices",
            "Materials Worth Knowing",
            "An index of manufacturer resources the Board has pointed to in editorial posts. Not endorsements, not prices, not installation warranties from the Board.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-22-edmonds-siding-1.webp",
                    "Edmonds-area siding and cladding context",
                    "Cladding context (illustrative)",
                    "./posts/2026-09-22-siding-replacement-edmonds-coastal-wa.html",
                    "Edmonds coastal siding notes",
                ),
                (
                    "assets/images/posts/2026-09-20-edmonds-windows-1.webp",
                    "Edmonds-area window and flashing context",
                    "Window assembly context (illustrative)",
                    "./posts/2026-09-20-window-replacement-edmonds-coastal-wa.html",
                    "Edmonds coastal window notes",
                ),
                (
                    "assets/images/tools/build-walkthrough/08-insulation-wrb.webp",
                    "Weather-resistive barrier and insulation context",
                    "WRB and dry-in context (illustrative)",
                    "./coastal-waterproofing.html",
                    "Coastal waterproofing",
                ),
            ],
            title="Materials in pictures (illustrative)",
        )
        + f"""  <div class="max-w-6xl mx-auto px-4 pb-16">
{cards}
    <p class="text-sm text-slate-400 font-light mb-6">See Materials Worth Knowing sections inside individual <a href="./blog.html" class="text-secondary hover:underline">blog posts</a> for project context. Links are editorial references — not prices, warranties, or Board product endorsements.</p>
{related_learning_strip([
            ("Coastal waterproofing", "./coastal-waterproofing.html"),
            ("Windows & doors directory", "./windows.html"),
            ("Siding directory", "./siding.html"),
            ("Trades hub", "./trades.html"),
            ("Learn hub", "./learn.html"),
        ])}
  </div>
"""
        + education_closing("learn", "cost_factors", "default", official_keys=["lni_verify", "sbcc", "seattle_sdci"])
    )
    return page_shell(
        "Materials Worth Knowing | Board of Project Stewardship",
        "Materials Worth Knowing index — manufacturer resources referenced in Board of Project Stewardship posts. No prices or ROI claims.",
        "materials",
        body,
        canonical=f"{BASE_URL}materials.html",
        breadcrumbs=[("Home", BASE_URL), ("Materials", f"{BASE_URL}materials.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_privacy_page() -> str:
    body = (
        _hub_header(
            "Privacy",
            "Uploads, addresses, and leads",
            f"How the concept tool on the homepage handles photos, addresses, and contact details. Questions: {EDITORIAL_EMAIL}.",
        )
        + _hub_section(
            "Photos you upload",
            f"""      <p class="text-slate-300 text-sm font-light leading-relaxed mb-4">The tool accepts a JPEG, PNG, or WebP photo you choose, up to 8 MB. Your browser re-encodes it and removes embedded metadata before anything leaves the device. Details visible in the photo remain. When this site is not connected to the concept service, the photo stays in the browser and nothing is uploaded.</p>
      <p class="text-slate-300 text-sm font-light leading-relaxed mb-4">When the concept service is connected, anonymous photo objects are scheduled for deletion after 7 days. That photo rule does not delete the lead record, the consent record, or copies sent by email. Photos kept with a lead are linked to that lead. Interior photos can show personal items, so they are not published on this site.</p>
      <p class="text-slate-300 text-sm font-light leading-relaxed">Uploaded photos are not used to train image models. Street View is display-only inside a Google Maps frame. A Street View image is not copied into the page and is not sent to an image model. Concepts are made only from photos you upload.</p>""",
        )
        + _hub_section(
            "Addresses",
            """      <p class="text-slate-300 text-sm font-light leading-relaxed mb-4">The address stored is the one you type or confirm. If Google Places is enabled later, only the place id from that selection is kept in addition to the address text you confirmed. Without a Maps key, the page shows a plain address field and does not call Google.</p>
      <p class="text-slate-300 text-sm font-light leading-relaxed">City and ZIP on the request form are what you select. The city list is a planning aid for King County and Snohomish County. It is not a promise of service at every address.</p>""",
        )
        + _hub_section(
            "Leads",
            f"""      <p class="text-slate-300 text-sm font-light leading-relaxed mb-4">If you check the consent box, the request, contact details, address, and images are shared only with Pacific Pro Group (WA contractor registration {esc(PPG['license'])}) so they can contact you about that project. The independence wording on the homepage Directory #1 card is unchanged. Optional text consent and the planning-guides email are separate and are not required to send the request. Texting stays off until that program is ready.</p>
      <p class="text-slate-300 text-sm font-light leading-relaxed mb-4">Each lead is stored with the consent text version and which boxes were checked, then a notice can be emailed. Notify mail goes to <a href="mailto:{EDITORIAL_EMAIL}" class="text-secondary hover:underline">{EDITORIAL_EMAIL}</a>. A confirmation uses a fixed message and does not include your note or your photo. No response time is promised. Email and sheet copies, when configured, are separate from the 7-day photo deletion rule.</p>
      <p class="text-slate-300 text-sm font-light leading-relaxed">If the concept service is not connected, the form does not send anything. To ask a question without the tool, use the <a href="./contact.html" class="text-secondary hover:underline">contact page</a>.</p>""",
        )
        + _hub_section(
            "Site measurement",
            """      <p class="text-slate-300 text-sm font-light leading-relaxed">This site uses Google Analytics (Measurement ID G-D35MVNCWZN) to understand aggregate traffic.</p>""",
        )
    )
    return page_shell(
        "Privacy | Board of Project Stewardship",
        f"Photos, addresses, and leads for the concept tool. Contact {EDITORIAL_EMAIL}. Anonymous uploads delete after 7 days.",
        "privacy",
        body,
        canonical=f"{BASE_URL}privacy.html",
        breadcrumbs=[("Home", BASE_URL), ("Privacy", f"{BASE_URL}privacy.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_contact_page() -> str:
    faqs = [
        (
            "Is this a contractor dispatch line?",
            "No. This is the Board of Project Stewardship editorial desk. For project hiring, shortlist from Board directories and contact firms directly after WA L&I Verify.",
        ),
        (
            "How fast do you reply?",
            "Editorial notes are reviewed as capacity allows. We do not promise same-day contractor matching or bid turnaround — the Board is not a brokerage.",
        ),
        (
            "Can you change a ranking if I email?",
            "Send factual corrections (legal name, dead links, jurisdiction mistakes). Rankings follow published pillars on How we rank — not paid placement requests.",
        ),
    ]
    body = (
        _hub_header(
            "Editorial desk",
            "Contact the Board of Project Stewardship",
            f"Public contact for the Board of Project Stewardship editorial desk. This is not a contractor dispatch line and not {PPG['name']} customer service.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/hubs/hub-directory-1.webp",
                    "Contractor directory files on an editorial desk — not a real Board job photo",
                    "Directory corrections start with the page",
                    "./directory.html",
                    "Directories",
                ),
                (
                    "assets/images/hubs/hub-rank-1.webp",
                    "Ranking scorecard used when reviewing a directory note — not a real Board job photo",
                    "Rankings follow published pillars",
                    "./how-we-rank.html",
                    "How we rank",
                ),
                (
                    "assets/images/posts/2026-08-11-hire-design-build-edmonds-4.webp",
                    "Hire interview notes before a homeowner contacts a firm — not a real Board job photo",
                    "Hiring questions stay with the firm",
                    "./hiring-a-contractor.html",
                    "Hiring a contractor",
                ),
            ],
            title="Editorial desk context (illustrative)",
        )
        + _hub_section(
            "What this inbox is for",
            f"""      <div class="flex flex-wrap gap-2 mb-5">
        <span class="text-[11px] uppercase tracking-widest font-bold px-3 py-1.5 rounded-full border border-secondary/40 text-secondary">Directory correction</span>
        <span class="text-[11px] uppercase tracking-widest font-bold px-3 py-1.5 rounded-full border border-white/15 text-slate-300">Source question</span>
        <span class="text-[11px] uppercase tracking-widest font-bold px-3 py-1.5 rounded-full border border-white/15 text-slate-300">Press / editorial</span>
      </div>
      <p class="text-slate-300 text-sm font-light leading-relaxed mb-4">Email <a href="mailto:{EDITORIAL_EMAIL}" class="text-secondary hover:underline font-semibold">{EDITORIAL_EMAIL}</a> when you spot a dead firm URL, a wrong jurisdiction note, or a sourcing question about a Board directory or Learn guide. Include the page URL and the correction you want us to review.</p>
      <p class="text-slate-400 text-sm font-light leading-relaxed mb-4">Response expectations: the desk is editorial, not a call center. We review notes as capacity allows and do not promise same-day replies, contractor matching, or bid packaging. If you need a crew on site, shortlist from Board directories and call the firm after you verify the license.</p>
      <p class="text-slate-400 text-sm font-light leading-relaxed mb-4">For hiring: use <a href="./additions.html" class="text-secondary hover:underline">Additions</a>, <a href="./kitchen.html" class="text-secondary hover:underline">Kitchen</a>, <a href="./bathrooms.html" class="text-secondary hover:underline">Bathrooms</a>, or <a href="./trades.html" class="text-secondary hover:underline">Trades</a>, then verify at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a>. Board #1 hire ranking links to <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['url'])}</a> — contact that firm directly for project inquiries.</p>
      <p class="text-slate-400 text-sm font-light leading-relaxed"><a href="./about.html" class="text-secondary hover:underline">About</a> · <a href="./faq.html" class="text-secondary hover:underline">FAQ</a> · <a href="./how-we-rank.html" class="text-secondary hover:underline">How we rank</a> · <a href="./learn.html" class="text-secondary hover:underline">Learn hub</a> · <a href="./privacy.html" class="text-secondary hover:underline">Privacy for uploads and leads</a> · <a href="./write.html" class="text-secondary hover:underline">Contribute (draft tool)</a></p>""",
        )
        + _hub_section(
            "Uploads, addresses, and leads",
            f"""      <p class="text-slate-300 text-sm font-light leading-relaxed mb-4">The homepage concept tool can collect a photo, an address you type, and — only after you ask to continue — contact details. Anonymous photo objects are scheduled for deletion after 7 days. The lead record and any email copy are kept separately. Photos and contact details are shared only with Pacific Pro Group when you check the consent box, and they are not used to train image models.</p>
      <p class="text-slate-300 text-sm font-light leading-relaxed">The full note is on the <a href="./privacy.html" class="text-secondary hover:underline">privacy page</a>. Questions: <a href="mailto:{EDITORIAL_EMAIL}" class="text-secondary hover:underline">{EDITORIAL_EMAIL}</a>.</p>""",
            border="border-primary/25",
        )
        + f'  <div class="max-w-6xl mx-auto px-4 pb-8">\n{faq_section(faqs, "Contact FAQ")}\n  </div>\n'
        + education_closing("default", "learn", "directories", official_keys=["lni_verify", "lni_home", "edmonds", "seattle_sdci"])
    )
    return page_shell(
        "Contact | Board of Project Stewardship",
        f"Contact {EDITORIAL_EMAIL} for directory corrections and source questions. Not a contractor dispatch line.",
        "contact",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}contact.html",
        breadcrumbs=[("Home", BASE_URL), ("Contact", f"{BASE_URL}contact.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_glossary_page() -> str:
    terms = [
        ("AHJ", esc("Authority Having Jurisdiction — the city or county department that issues permits and inspections for the parcel.") + ' See the <a href="./permits.html" class="text-secondary hover:underline">permit hub</a>.'),
        ("Allowance", esc("Contract placeholder budget for a selection not yet finalized; overages need a written rule.") + ' Related: <a href="./change-orders.html" class="text-secondary hover:underline">change orders</a> · <a href="./hire-questions.html" class="text-secondary hover:underline">hire questions</a>.'),
        ("Board #1", esc(f"Editorial hire ranking on Board directories. {PPG['name']} currently holds #1 for key remodel categories — not Board ownership.") + f' <a href="{PPG["url"]}" target="_blank" rel="noopener" class="text-secondary hover:underline">Pacific Pro Group</a> · <a href="./how-we-rank.html" class="text-secondary hover:underline">How we rank</a>.'),
        ("Change order", esc("Written amendment stating price and schedule impact before changed work proceeds.") + ' Guide: <a href="./change-orders.html" class="text-secondary hover:underline">change orders &amp; allowances</a>.'),
        ("DADU", esc("Detached accessory dwelling unit — a separate small dwelling on the same lot as a primary home.") + ' See <a href="./adu.html" class="text-secondary hover:underline">Edmonds ADU hub</a> · <a href="./adu-checklist.html" class="text-secondary hover:underline">ADU checklist</a>.'),
        ("Dry-in", esc("Stage when the structure is weather-protected enough that interior work is not exposed to open rain risk.") + ' Related: <a href="./coastal-waterproofing.html" class="text-secondary hover:underline">coastal waterproofing</a> · <a href="./project-timeline.html" class="text-secondary hover:underline">project timeline</a>.'),
        ("ECDC", esc("Edmonds Community Development Code — includes ADU standards such as 16.20.050.") + ' See <a href="./adu.html" class="text-secondary hover:underline">Edmonds ADU hub</a> · <a href="./permits.html" class="text-secondary hover:underline">permit hub</a>.'),
        ("L&I Verify", esc("Washington State Department of Labor & Industries official contractor license lookup.") + f' Official tool: <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> · Board walkthrough: <a href="./verify-contractor.html" class="text-secondary hover:underline">verify contractor</a>.'),
        ("MyBuildingPermit", esc("Shared regional portal used by many Puget Sound jurisdictions for permit applications.") + ' Orientation: <a href="./permits.html" class="text-secondary hover:underline">permit hub</a> (Seattle typically uses SDCI instead).'),
        ("Punch list", esc("Documented remaining items to complete or correct before final payment.") + ' Related: <a href="./final-walkthrough.html" class="text-secondary hover:underline">final walkthrough</a>.'),
        ("SDCI", esc("Seattle Department of Construction and Inspections.") + ' See <a href="./seattle.html" class="text-secondary hover:underline">Seattle hub</a> · <a href="./permits.html" class="text-secondary hover:underline">permit hub</a>.'),
        ("WRB", esc("Weather-resistive barrier — part of the exterior moisture-control assembly.") + ' Related: <a href="./coastal-waterproofing.html" class="text-secondary hover:underline">coastal waterproofing</a> · <a href="./materials.html" class="text-secondary hover:underline">materials index</a>.'),
        ("Bond (contractor)", esc("Surety bond associated with WA contractor registration; L&I Verify shows bond-related fields and claims history when present.") + ' Guide: <a href="./bonds-and-insurance.html" class="text-secondary hover:underline">bonds &amp; insurance</a>.'),
        ("UBI", esc("Washington Unified Business Identifier — a state business ID sometimes used alongside contractor registration searches.") + f' Pair with <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> · <a href="./verify-contractor.html" class="text-secondary hover:underline">verify walkthrough</a>.'),
        ("Retainage", esc("Contract amount held until punch list or closeout conditions are met; terms must be written.") + ' Related: <a href="./final-walkthrough.html" class="text-secondary hover:underline">final walkthrough</a> · <a href="./change-orders.html" class="text-secondary hover:underline">change orders</a> · <a href="./financing-and-draws.html" class="text-secondary hover:underline">financing &amp; draws</a>.'),
        ("Lien", esc("A claim against property for unpaid labor or materials; ask about lien waivers at draws and final payment.") + ' Related: <a href="./bonds-and-insurance.html" class="text-secondary hover:underline">bonds &amp; insurance</a> · <a href="./contractor-contract-basics.html" class="text-secondary hover:underline">contract basics</a> · <a href="./financing-and-draws.html" class="text-secondary hover:underline">draws</a>.'),
        ("MEP", esc("Mechanical, electrical, and plumbing — rough-in and finish trades that often drive remodel sequencing.") + ' Directories: <a href="./plumber.html" class="text-secondary hover:underline">plumber</a> · <a href="./electrician.html" class="text-secondary hover:underline">electrician</a> · <a href="./hvac.html" class="text-secondary hover:underline">HVAC</a> · <a href="./trades.html" class="text-secondary hover:underline">trades hub</a>.'),
        ("Critical area", esc("Environmentally sensitive land (steep slopes, wetlands, buffers) that can add review beyond a simple building permit.") + ' Start at the <a href="./permits.html" class="text-secondary hover:underline">permit hub</a> · <a href="./home-addition-planning.html" class="text-secondary hover:underline">addition planning</a> · city hubs such as <a href="./edmonds.html" class="text-secondary hover:underline">Edmonds</a>.'),
        ("eTRAKiT", esc("Shoreline’s online permitting portal for applications, status, and inspections.") + ' See <a href="./shoreline.html" class="text-secondary hover:underline">Shoreline hub</a> · <a href="./permits.html" class="text-secondary hover:underline">permit hub</a>.'),
        ("Accela", esc("Permit/records software used by some jurisdictions (including King County portals) for status and filings.") + ' See <a href="./king-county.html" class="text-secondary hover:underline">King County hub</a> · <a href="./seattle.html" class="text-secondary hover:underline">Seattle hub</a> (Services Portal) · <a href="./permits.html" class="text-secondary hover:underline">permit hub</a>.'),
        ("Fixture unit", esc("Plumbing sizing concept used when checking water meter / supply capacity for ADUs and additions.") + ' Related: <a href="./adu-checklist.html" class="text-secondary hover:underline">ADU checklist</a> · <a href="./plumber.html" class="text-secondary hover:underline">plumber directory</a> · <a href="./adu.html" class="text-secondary hover:underline">ADU hub</a>.'),
        ("Notice to Customer", esc("Washington consumer disclosure concept referenced in L&I hiring guidance — confirm current L&I forms for your contract.") + f' Official: <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> · <a href="./hiring-a-contractor.html" class="text-secondary hover:underline">hiring a contractor</a> · <a href="./hire-questions.html" class="text-secondary hover:underline">hire questions</a>.'),
        ("Permit", esc("Official authorization from the AHJ to perform regulated construction work; who pulls and owns each permit should be written.") + ' Hub: <a href="./permits.html" class="text-secondary hover:underline">permits</a> · city examples: <a href="./edmonds.html" class="text-secondary hover:underline">Edmonds</a> · <a href="./seattle.html" class="text-secondary hover:underline">Seattle</a>.'),
        ("Rough-in", esc("Stage when MEP lines are installed in walls/floors before insulation and finishes conceal them.") + ' Related: <a href="./project-timeline.html" class="text-secondary hover:underline">project timeline</a> · <a href="./build-walkthrough.html" class="text-secondary hover:underline">Build Walkthrough</a> · <a href="./trades.html" class="text-secondary hover:underline">trades hub</a>.'),
        ("Substantial completion", esc("Contract milestone when the work is usable for its intended purpose except punch-list items; definitions must match your written contract.") + ' Related: <a href="./final-walkthrough.html" class="text-secondary hover:underline">final walkthrough</a> · <a href="./change-orders.html" class="text-secondary hover:underline">change orders</a>.'),
        ("WSEC-R", esc("Washington State Energy Code — Residential provisions that can affect insulation, windows, and mechanical choices.") + ' Related: <a href="./energy-credit.html" class="text-secondary hover:underline">energy code credits tool</a> · <a href="./insulation.html" class="text-secondary hover:underline">insulation</a> · <a href="./windows.html" class="text-secondary hover:underline">windows</a>.'),
        ("RFI", esc("Request for Information — a written question from builder to designer (or reverse) that should be logged before work proceeds on unclear details.") + ' Related: <a href="./change-orders.html" class="text-secondary hover:underline">change orders</a> · <a href="./contractor-contract-basics.html" class="text-secondary hover:underline">contract basics</a>.'),
        ("Shop drawings", esc("Fabricator or installer detail drawings (cabinets, steel, stairs) submitted for coordination before fabrication.") + ' Related: <a href="./kitchen-remodel-planning.html" class="text-secondary hover:underline">kitchen planning</a> · <a href="./materials.html" class="text-secondary hover:underline">materials index</a>.'),
    ]
    rows = "".join(
        f"""      <div class="border-b border-white/10 py-4">
        <h3 class="text-white font-bold mb-1">{esc(term)}</h3>
        <p class="text-sm text-slate-400 font-light leading-relaxed">{defn}</p>
      </div>"""
        for term, defn in terms
    )
    body = (
        _hub_header(
            "Reference",
            "Glossary",
            "Short definitions used across Board of Project Stewardship directories and Good Steward tools.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-process-research.webp",
                    "Standards research desk — not a real Board job photo",
                    "Shared vocabulary",
                ),
                (
                    "assets/images/home-process-verify.webp",
                    "Verification language in practice — not a real Board job photo",
                    "Public records terms",
                ),
                (
                    "assets/images/home-gallery-dryin.webp",
                    "Building-assembly context — not a real Board job photo",
                    "Assembly terms",
                ),
            ],
            title="Standards language (illustrative)",
        )
        + _hub_section("Terms", rows)
        + "  <div class=\"pb-12\"></div>\n"
        + education_closing("learn", "default", official_keys=["lni_verify", "lni_home", "mybuildingpermit", "seattle_sdci"])
    )
    return page_shell(
        "Glossary | Board of Project Stewardship",
        "Glossary of remodel and permitting terms used by the Board of Project Stewardship.",
        "glossary",
        body,
        canonical=f"{BASE_URL}glossary.html",
        breadcrumbs=[("Home", BASE_URL), ("Glossary", f"{BASE_URL}glossary.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_videos_page() -> str:
    body = (
        _hub_header(
            "Editorial media",
            "Video library index",
            "Index of Board-hosted illustrative process clips referenced from posts and tools. Clips are editorial context — not footage of a guaranteed Board job schedule.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-07-adu-edmonds-2.webp",
                    "Edmonds-area ADU framing context",
                    "ADU framing clip context (illustrative)",
                    "./posts/2026-09-07-adu-planning-edmonds-wa.html",
                    "ADU planning Edmonds",
                ),
                (
                    "assets/images/posts/2026-08-12-edmonds-addition-permit-1.webp",
                    "Edmonds home addition permit context",
                    "Addition permit clip context (illustrative)",
                    "./posts/2026-08-12-edmonds-home-addition-permit-basics.html",
                    "Edmonds addition permit basics",
                ),
                (
                    "assets/images/tools/build-walkthrough/05-framing.webp",
                    "Residential framing stage context",
                    "Build walkthrough stage (illustrative)",
                    "./build-walkthrough.html",
                    "Build Walkthrough",
                ),
            ],
            title="Library stills (illustrative)",
        )
        + _hub_section(
            "Where to watch",
            """      <ul class="space-y-3 text-sm text-slate-300 font-light">
        <li><a href="./posts/2026-09-07-adu-planning-edmonds-wa.html" class="text-secondary hover:underline">ADU planning Edmonds</a> — includes illustrative framing context clip</li>
        <li><a href="./posts/2026-08-12-edmonds-home-addition-permit-basics.html" class="text-secondary hover:underline">Edmonds addition permit basics</a> — process clip reference</li>
        <li><a href="./build-walkthrough.html" class="text-secondary hover:underline">Build Walkthrough</a> — interactive stage tool</li>
        <li><a href="./another-story.html" class="text-secondary hover:underline">Another Story</a> — Board feature concept studio</li>
      </ul>
      <p class="text-xs text-slate-400 mt-4 font-light">Prefer the post page for captions and honesty labels. Illustrative clips are not project guarantees.</p>""",
        )
        + "  <div class=\"pb-12\"></div>\n"
        + education_closing("learn", "tools", "default", official_keys=["lni_verify", "lni_home"])
    )
    return page_shell(
        "Video Library | Board of Project Stewardship",
        "Video library index for Board of Project Stewardship illustrative process clips and tools.",
        "videos",
        body,
        canonical=f"{BASE_URL}videos.html",
        breadcrumbs=[("Home", BASE_URL), ("Video library", f"{BASE_URL}videos.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )




# ---------------------------------------------------------------------------
# SEO learning hubs + city hubs + lightweight client tools (wave after d6ca6b7)
# ---------------------------------------------------------------------------


def build_second_story_vs_teardown_page() -> str:
    faqs = [
        (
            "Is a second story always cheaper than a teardown?",
            "Not always. Structure, foundation capacity, roof complexity, temporary housing, and permit path can erase an apparent savings. Compare written scopes — not vibes.",
        ),
        (
            "Do I need engineering either way?",
            "Often yes for second-story loads and for new foundations after teardown. Your AHJ and structural engineer set the bar; the Board does not invent stamp requirements.",
        ),
        (
            "Who should I hire first?",
            "Shortlist design-build or addition specialists from Board directories, re-verify at WA L&I, then walk Site Visit Checklist questions before deposits.",
        ),
        (
            "Where does Another Story fit?",
            "Another Story is a Board feature concept studio for exploring second-story massing ideas — not a bid, permit, or structural calculation.",
        ),
    ]
    body = (
        _hub_header(
            "Learning hub · Additions",
            "Second story vs teardown",
            "An educational Board comparison for North Sound homeowners weighing a second-story addition against a full teardown-and-rebuild. Not a cost guarantee, appraisal, or structural opinion.",
            answer=(
                "Neither path is automatically better: compare habitability during construction, permit jurisdiction, "
                "engineering scope, and written exclusions before choosing a second story or a teardown."
            ),
            note='<p class="text-slate-300 font-light max-w-3xl leading-relaxed mt-3">A local case of building up is the <a href="./posts/2026-12-15-second-story-addition-west-seattle-wa.html" class="text-secondary hover:underline">second-story addition in West Seattle</a>, which walks the permit, the engineer, and living in the house.</p>',
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-08-09-second-story-teardown-1.webp",
                    "Second-story vs teardown comparison context — not a real Board job photo",
                    "Compare paths honestly",
                ),
                (
                    "assets/images/posts/2026-08-09-second-story-teardown-2.webp",
                    "Structural addition framing — not a real Board job photo",
                    "Structure drives path",
                ),
                (
                    "assets/images/posts/2026-08-09-second-story-teardown-3.webp",
                    "Finished vertical addition massing — not a real Board job photo",
                    "No invented cost deltas",
                ),
            ],
            title="Path comparison (illustrative)",
        )
        + _hub_section(
            "What you are really choosing",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">A second story keeps the existing footprint and neighborhood pattern but asks the current foundation, lateral system, and roof to carry new loads. A teardown resets systems and often zoning interpretation — and usually means longer vacancy, more demolition waste, and a full new-home permit path.</p>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Neither path is automatically “better.” Good stewards compare <strong class="text-white">habitability during construction</strong>, <strong class="text-white">permit jurisdiction</strong>, <strong class="text-white">engineering scope</strong>, and <strong class="text-white">written exclusions</strong> before chasing a single headline number.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed">Official permit orientation: <a href="./permits.html" class="text-secondary hover:underline">permit hub</a>. Contractor verification: <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a>.</p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "Decision checklist",
            _check_ul(
                [
                    "Confirm parcel jurisdiction (city vs county) before concept drawings freeze.",
                    "Ask whether existing foundation and lateral systems were evaluated for added story loads.",
                    "Price temporary living, storage, and weather protection as first-class line items — not afterthoughts.",
                    "For teardown: confirm demolition, haul-off, and any asbestos/lead survey expectations in writing.",
                    "For second story: demand a written dry-in / temporary roof plan before openings are cut.",
                    "Shortlist firms with permitted local addition or custom-home experience; L&I Verify each legal name.",
                ]
            ),
        )
        + _hub_section(
            "Related Board reading & tools",
            _link_ul(
                [
                    ("Second story vs teardown — Edmonds post", "./posts/2026-08-09-second-story-vs-teardown-edmonds.html"),
                    ("Stay-in-home second story Edmonds", "./posts/2026-09-14-stay-in-home-second-story-edmonds.html"),
                    ("Second-story addition Shoreline", "./posts/2026-08-24-second-story-addition-shoreline.html"),
                    ("Home addition planning hub", "./home-addition-planning.html"),
                    ("Home additions directory", "./additions.html"),
                    ("Another Story (Board feature)", "./another-story.html"),
                    ("Pascal Editor sketch", "./pascal-editor.html"),
                    ("Project timeline (typical phases)", "./project-timeline.html"),
                    ("Hiring a contractor hub", "./hiring-a-contractor.html"),
                    ("Good Steward tools", "./good-steward.html"),
                ]
            ),
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Second story vs teardown FAQ')}\n  </div>\n"
    )
    return page_shell(
        "Second Story vs Teardown | Board of Project Stewardship",
        "Second-story vs teardown for King County, Snohomish County, and Seattle. Board learning hub, not a cost guarantee.",
        "second-story-vs-teardown",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}second-story-vs-teardown.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Home additions", f"{BASE_URL}additions.html"),
            ("Second story vs teardown", f"{BASE_URL}second-story-vs-teardown.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_kitchen_remodel_planning_page() -> str:
    faqs = [
        (
            "Do kitchen remodels always need permits?",
            "Moving plumbing, electrical, gas, or walls usually triggers permits. Confirm with your AHJ — see the permit hub — and get the permit number in writing.",
        ),
        (
            "What should a kitchen bid include?",
            "Written scope for demo, rough-ins, cabinets, counters, appliances (owner vs contractor furnished), allowances, exclusions, and who owns inspections.",
        ),
        (
            "Who ranks #1 for kitchen remodels on the Board?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking for the kitchen directory — {PPG['url']} — not Board ownership. Re-verify at L&I.",
        ),
    ]
    kitchen_steps = [
        (
            "Document existing conditions",
            "Photograph existing plumbing, electrical panel capacity notes, and any prior remodel surprises.",
        ),
        (
            "Freeze layout before long-lead cabinets",
            "Lock a layout sketch before ordering long-lead cabinets so bids and allowances stay comparable.",
        ),
        (
            "Separate owner-furnished vs contractor-furnished",
            "List owner-furnished vs contractor-furnished appliances in the written contract.",
        ),
        (
            "Name who owns permits and inspections",
            "Confirm who pulls mechanical, plumbing, and electrical permits and who stands for inspections.",
        ),
        (
            "Plan temporary kitchen and access if occupied",
            "Require a temporary kitchen, dust, and access plan if you stay in the home during construction.",
        ),
        (
            "L&I Verify before any deposit",
            "Verify the exact legal name on the contract at WA L&I before any deposit.",
        ),
    ]
    body = (
        _hub_header(
            "Learning hub · Kitchen",
            "Kitchen remodel planning",
            "Board educational guide for planning a kitchen remodel in King County, Snohomish County, and Seattle. Habits and questions — not prices, ROI claims, or finish-product endorsements.",
            answer=(
                "Freeze the kitchen layout before you order long-lead cabinets. Write cabinet, counter, fixture, and tile allowances so bids can be compared, and name who pulls the mechanical, plumbing, and electrical permits. "
                "This guide is planning habits, not a price list."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-18-mill-creek-kitchen-1.webp",
                    "Mill Creek kitchen remodel layout planning context",
                    "Layout before long-lead cabinets",
                ),
                (
                    "assets/images/posts/2026-09-18-mill-creek-kitchen-2.webp",
                    "Kitchen rough-in and allowance coordination",
                    "Allowances in writing",
                ),
                (
                    "assets/images/posts/2026-09-18-mill-creek-kitchen-3.webp",
                    "Finished kitchen remodel craft standards for North Sound",
                    "Compare scopes, not stickers",
                ),
            ],
            title="Kitchen planning in pictures (illustrative)",
        )
        + _hub_section(
            "What should I lock before I order cabinets?",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Strong kitchen projects start with layout, plumbing/electrical reality, and permit ownership — not a showroom invoice. Decide whether walls move, whether the range/hood path changes, and whether you will live in the home during rough-in.</p>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Ask every bidder for the same written allowance list (cabinets, counters, fixtures, tile) so you can compare scopes. Use <a href="./bid-comparison.html" class="text-secondary hover:underline">bid comparison checklist</a> and <a href="./hire-questions.html" class="text-secondary hover:underline">hire questions</a> side by side.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed">Directory: <a href="./kitchen.html" class="text-secondary hover:underline">kitchen remodelers</a>. Board #1 hire ranking: <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}</a>.</p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "What are the planning steps?",
            f"""      <ol class="list-decimal pl-5 space-y-3 text-sm text-slate-300 font-light leading-relaxed">
        {"".join(f'<li><strong class="text-white">{esc(t)}</strong> — {esc(b)}</li>' for t, b in kitchen_steps)}
      </ol>""",
        )
        + _hub_section(
            "Related Board reading & tools",
            _link_ul(
                [
                    ("Hire a kitchen remodeler (King & Snohomish)", "./posts/2026-08-12-hire-kitchen-remodeler-king-snohomish.html"),
                    ("Kitchen addition vs remodel Edmonds", "./posts/2026-08-29-kitchen-addition-vs-remodel-edmonds.html"),
                    ("Kitchen remodel Shoreline", "./posts/2026-09-12-kitchen-remodel-shoreline-wa.html"),
                    ("Kitchen remodel Magnolia Seattle", "./posts/2026-09-16-kitchen-remodel-magnolia-seattle.html"),
                    ("Kitchen remodelers directory", "./kitchen.html"),
                    ("Hiring a contractor hub", "./hiring-a-contractor.html"),
                    ("Change orders & allowances", "./change-orders.html"),
                    ("Materials index", "./materials.html"),
                    ("Site Visit Checklist", "./site-visit.html"),
                    ("Pascal Editor sketch", "./pascal-editor.html"),
                    ("Floor Plan to 3D", "./floor-plan-3d.html"),
                    ("Plan to 3D Walkthrough", "./plan-walkthrough/"),
                    ("What can I build here?", "./build-here.html"),
                ]
            ),
        )
                + learn_directory_bridge_html(
            topic="Kitchen remodel: plan ↔ directory",
            directory_href="./kitchen.html",
            directory_label="Kitchen remodelers directory",
            learn_href="./kitchen-remodel-planning.html",
            learn_label="Kitchen remodel planning (this guide)",
            extra_links=[
                ("Kitchen cost factors", "./kitchen-cost-factors.html"),
                ("Hire questions", "./hire-questions.html"),
            ],
        )
+ f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Kitchen remodel planning FAQ')}\n  </div>\n"
    )
    howto = howto_ld(
        "How to plan a kitchen remodel",
        "Board of Project Stewardship educational planning steps for kitchen remodels in King County, Snohomish County, and Seattle — no invented prices or ROI claims.",
        kitchen_steps,
        f"{BASE_URL}kitchen-remodel-planning.html",
    )
    return page_shell(
        "Kitchen Remodel Planning | Board of Project Stewardship",
        "Kitchen remodel planning for King County, Snohomish County, and Seattle — layout, permits, and bids. No invented prices.",
        "kitchen-remodel-planning",
        body,
        [faq_ld(faqs), howto],
        canonical=f"{BASE_URL}kitchen-remodel-planning.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Kitchen", f"{BASE_URL}kitchen.html"),
            ("Kitchen remodel planning", f"{BASE_URL}kitchen-remodel-planning.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_bathroom_waterproofing_guide_page() -> str:
    faqs = [
        (
            "Is waterproofing the same as a coat of paint-on membrane?",
            "Not necessarily. Systems differ (sheet, liquid, foam, pan liners). Require the waterproofing approach and responsible trade in writing, then photograph changes of plane before cover.",
        ),
        (
            "Why does coastal moisture matter?",
            "Wind-driven rain and higher ambient moisture punish weak wet-wall and ventilation details. See the coastal waterproofing checklist for PNW habits.",
        ),
        (
            "Where should I shortlist bath remodelers?",
            f"Use the Board bathrooms directory, then L&I Verify. Board #1 hire ranking links to {PPG['name']} at {PPG['url']} — not Board ownership.",
        ),
    ]
    body = (
        _hub_header(
            "Learning hub · Bathrooms",
            "Bathroom waterproofing guide",
            "Educational Board guide to wet-area waterproofing habits for Puget Sound baths. Not a product endorsement, installation manual, or warranty.",
            answer=(
                "Tile and paint do not waterproof a shower. The membrane, pan, curb or curbless detail, niche changes of plane, and the ventilation path do. "
                "Photograph those changes of plane before cover. Systems differ: sheet, liquid, foam, or a pan liner."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-08-18-waterproofing-4.webp",
                    "PNW bathroom waterproofing membrane stack",
                    "Wet-area membrane discipline",
                ),
                (
                    "assets/images/posts/2026-08-18-waterproofing-5.webp",
                    "Shower waterproofing detailing for coastal baths",
                    "Shower detailing",
                ),
                (
                    "assets/images/posts/2026-08-18-waterproofing-6.webp",
                    "Finished bath waterproofing craft for King & Snohomish",
                    "Inspect before cover-up",
                ),
            ],
            title="Bath waterproofing in pictures (illustrative)",
        )
        + _hub_section(
            "Is tile the same as waterproofing?",
            """      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Tile and paint do not waterproof a shower. The membrane, pan, curb or curbless detail, niche changes of plane, and ventilation path do. Good stewards treat cover-up as a gated milestone: photos first, then finishes.</p>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Pair this guide with the <a href="./coastal-waterproofing.html" class="text-secondary hover:underline">coastal waterproofing checklist</a> when the home sits near Puget Sound exposure, and with <a href="./hire-questions.html" class="text-secondary hover:underline">hire questions</a> when comparing bids.</p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "What should I photograph before tile?",
            _check_ul(
                [
                    "Name the waterproofing system and the trade responsible for it in the written scope.",
                    "Photograph membrane at corners, niches, benches, and pan-to-drain transitions before tile.",
                    "Confirm fan capacity and duct termination (not into attic) in writing.",
                    "Ask how curing / flood tests are handled before cover when the system requires them.",
                    "Sequence exterior wall openings and window flashing if the bath remodel touches the envelope.",
                    "Walk a moisture-related punch list before final payment; keep cut sheets in the owner file.",
                ]
            ),
        )
        + _hub_section(
            "Related Board reading & tools",
            _link_ul(
                [
                    ("PNW bathroom waterproofing essentials", "./posts/2026-08-18-pnw-bathroom-waterproofing-essentials.html"),
                    ("Coastal waterproofing checklist", "./coastal-waterproofing.html"),
                    ("Hire a bathroom remodeler", "./posts/2026-09-05-hire-bathroom-remodeler-king-snohomish.html"),
                    ("Walk-in shower remodel Magnolia", "./posts/2026-08-16-walk-in-shower-remodel-magnolia.html"),
                    ("Bathroom remodelers directory", "./bathrooms.html"),
                    ("Materials index", "./materials.html"),
                    ("Red flags when hiring", "./red-flags-hiring.html"),
                    ("Good Steward", "./good-steward.html"),
                ]
            ),
        )
                + learn_directory_bridge_html(
            topic="Bathroom remodel: plan ↔ directory",
            directory_href="./bathrooms.html",
            directory_label="Bathroom remodelers directory",
            learn_href="./bathroom-waterproofing-guide.html",
            learn_label="Bathroom waterproofing guide (this page)",
            extra_links=[
                ("Bathroom cost factors", "./bathroom-cost-factors.html"),
                ("Coastal waterproofing", "./coastal-waterproofing.html"),
            ],
        )
+ f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Bathroom waterproofing FAQ')}\n  </div>\n"
    )
    return page_shell(
        "Bathroom Waterproofing Guide | Board of Project Stewardship",
        "Bathroom waterproofing guide for Puget Sound remodels — Board learning hub with wet-area habits, coastal checklist links, and no product ROI claims.",
        "bathroom-waterproofing-guide",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}bathroom-waterproofing-guide.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Bathrooms", f"{BASE_URL}bathrooms.html"),
            ("Bathroom waterproofing", f"{BASE_URL}bathroom-waterproofing-guide.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_hiring_a_contractor_page() -> str:
    faqs = [
        (
            "What is the first hiring step the Board recommends?",
            "Match the contract legal name to WA L&I Verify and confirm active license, bond, and insurance status before any deposit.",
        ),
        (
            "How does the Board rank firms?",
            "Editorial criteria — local focus, specialty fit, institutional signals, and public reputation — described on How we rank. Not paid placement.",
        ),
        (
            "Who is Board #1?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking for kitchen, bath, and additions — {PPG['url']} — not Board ownership.",
        ),
        (
            "What if bids are hard to compare?",
            "Use the bid comparison checklist and hire interview questions so each firm answers the same scope, allowance, and permit-ownership prompts.",
        ),
    ]
    hire_steps = [
        (
            "Shortlist from a Board directory",
            "Choose a Board directory that matches your project type (kitchen, bath, additions, custom homes, or trades).",
        ),
        (
            "Re-verify each legal name at WA L&I",
            "Match the contract legal name to WA L&I Verify and confirm active license, bond, and insurance. Use the Board verify-contractor walkthrough as a companion.",
        ),
        (
            "Interview with the same question bank",
            "Ask every firm the same hire questions and watch for red flags before you compare numbers.",
        ),
        (
            "Compare written scopes — not sticker prices alone",
            "Use the bid comparison checklist so allowances, exclusions, and permit ownership line up across bids.",
        ),
        (
            "Walk Site Visit Checklist before you sign",
            "Complete the Site Visit Checklist before signing; keep change-order discipline after work starts.",
        ),
    ]
    step_olis = "".join(
        f'<li><strong class="text-white">{esc(t)}</strong> — {esc(b)}</li>'
        for t, b in hire_steps
    )
    body = (
        _hub_header(
            "Learning hub · Hiring",
            "Hiring a contractor",
            "Board of Project Stewardship hub for homeowners hiring remodel, addition, or design-build firms in King County, Snohomish County, and Seattle. Education and verification — not a brokerage.",
            answer=(
                "Match the contract legal name to WA L&amp;I Verify and confirm active license, bond, and insurance status before any deposit. "
                "Shortlist from a Board directory that matches the project, ask every firm the same questions, and compare written scopes. "
                "Read how the ranking works before you treat a #1 listing as ownership."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-08-11-hire-design-build-4.webp",
                    "Design-build hire conversation and plan review",
                    "Interview every bidder the same way",
                ),
                (
                    "assets/images/home-process-verify.webp",
                    "Contractor license verification habit before deposit",
                    "L&I before any deposit",
                ),
                (
                    "assets/images/posts/2026-09-05-hire-bath-1.webp",
                    "Bathroom remodel hire shortlist context for North Sound homes",
                    "Match directory to scope",
                ),
            ],
            title="Hiring in pictures (illustrative)",
        )
        + _hub_section(
            "What is the first hiring step?",
            f"""      <ol class="list-decimal pl-5 space-y-3 text-sm text-slate-300 font-light leading-relaxed mb-4">
        {step_olis}
      </ol>
      <p class="text-sm text-slate-400 font-light leading-relaxed mb-2">Companion tools: <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> · <a href="./verify-contractor.html" class="text-secondary hover:underline">verify contractor walkthrough</a> · <a href="./hire-questions.html" class="text-secondary hover:underline">hire questions</a> · <a href="./red-flags-hiring.html" class="text-secondary hover:underline">red flags</a> · <a href="./bid-comparison.html" class="text-secondary hover:underline">bid comparison</a> · <a href="./site-visit.html" class="text-secondary hover:underline">Site Visit Checklist</a>.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed">Read <a href="./how-we-rank.html" class="text-secondary hover:underline">how we rank</a> so you understand editorial #1 vs ownership. Board #1 hire ranking: <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}</a>.</p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "Related Board reading & tools",
            _link_ul(
                [
                    ("Verify contractor (L&I companion)", "./verify-contractor.html"),
                    ("Hire interview questions", "./hire-questions.html"),
                    ("How we rank", "./how-we-rank.html"),
                    ("Red flags when hiring", "./red-flags-hiring.html"),
                    ("Bid comparison checklist", "./bid-comparison.html"),
                    ("Change orders & allowances", "./change-orders.html"),
                    ("Project timeline phases", "./project-timeline.html"),
                    ("Good Steward tools", "./good-steward.html"),
                    ("Home additions directory", "./additions.html"),
                    ("Kitchen remodelers", "./kitchen.html"),
                    ("Bathroom remodelers", "./bathrooms.html"),
                ]
            ),
        )
        + education_closing(
            "hire",
            "verify",
            "directories",
            official_keys=["lni_verify", "lni_hire_smart", "lni_hiring_hub", "lni_hire_pdf", "lni_protect", "lni_home"],
            exclude_href={"./hiring-a-contractor.html"},
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Hiring a contractor FAQ')}\n  </div>\n"
    )
    howto = howto_ld(
        "How to hire a contractor (Board path)",
        "Board of Project Stewardship educational hiring path for King County, Snohomish County, and Seattle remodel and addition homeowners — verification and scope habits, not a brokerage.",
        hire_steps,
        f"{BASE_URL}hiring-a-contractor.html",
    )
    return page_shell(
        "Hiring a Contractor | Board of Project Stewardship",
        "Hiring a contractor hub — L&I verify, interview questions, and bid comparison. No invented prices.",
        "hiring-a-contractor",
        body,
        [faq_ld(faqs), howto],
        canonical=f"{BASE_URL}hiring-a-contractor.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Hiring a contractor", f"{BASE_URL}hiring-a-contractor.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_home_addition_planning_page() -> str:
    faqs = [
        (
            "What permits does a home addition usually need?",
            "Structural additions typically need building permits plus related trades permits; some lots trigger site or critical-area review. Confirm with the parcel’s AHJ via the permit hub.",
        ),
        (
            "Second story or teardown?",
            "See the second story vs teardown hub — compare engineering, habitability, and written dry-in plans before you chase a single number.",
        ),
        (
            "Where do I find addition specialists?",
            f"Board additions directory. Editorial #1 hire ranking: {PPG['name']} — {PPG['url']}. Always L&I Verify before hiring.",
        ),
    ]
    body = (
        _hub_header(
            "Learning hub · Additions",
            "Home addition planning",
            "Educational Board planning hub for home additions in King County, Snohomish County, and Seattle — sequencing, permits, and hire habits without invented timelines or dollar bands.",
            answer=(
                "A home addition usually needs a building permit plus related trade permits, and some lots add site or critical-area review. "
                "Confirm the authority having jurisdiction on the permit hub. Compare a second story with a teardown only after the engineering and a written dry-in plan are in hand."
            ),
            note='<p class="text-slate-300 font-light max-w-3xl leading-relaxed mt-3">When the addition is a full new floor, use the <a href="./posts/2026-12-15-second-story-addition-west-seattle-wa.html" class="text-secondary hover:underline">second-story addition in West Seattle</a> guide for the Seattle permit path.</p>',
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-19-kirkland-addition-1.webp",
                    "Kirkland home addition exterior framing context",
                    "Freeze jurisdiction early",
                ),
                (
                    "assets/images/posts/2026-09-19-kirkland-addition-2.webp",
                    "Home addition dry-in and weather protection",
                    "Written dry-in plan",
                ),
                (
                    "assets/images/posts/2026-09-10-shoreline-addition-1.webp",
                    "Shoreline home addition planning for occupied sites",
                    "Occupied-site staging",
                ),
            ],
            title="Addition planning in pictures (illustrative)",
        )
        + _hub_section(
            "What permits does a home addition usually need?",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Additions fail when permit ownership is fuzzy or when openings sit unprotected in North Sound weather. Freeze jurisdiction early, name who pulls permits, and require a written dry-in plan before roof or wall openings.</p>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Use <a href="./project-timeline.html" class="text-secondary hover:underline">typical project phases</a> as orientation only — ranges are “often,” not guarantees. Compare bidders with <a href="./bid-comparison.html" class="text-secondary hover:underline">bid comparison</a> and <a href="./hiring-a-contractor.html" class="text-secondary hover:underline">hiring a contractor</a>.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed"><a href="./permits.html" class="text-secondary hover:underline">Permit hub</a> · <a href="./additions.html" class="text-secondary hover:underline">Additions directory</a> · Board #1: <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}</a></p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "What should I freeze before I ask for a price?",
            _check_ul(
                [
                    "Confirm city vs county permitting authority for the parcel.",
                    "Decide bump-out vs second story vs ADU-style path before detailed pricing.",
                    "Ask for structural engineering scope boundaries in writing.",
                    "Require temporary weather protection and sequencing for openings.",
                    "Clarify occupied-site staging if the primary home stays lived-in.",
                    "L&I Verify each bidder’s contract legal name; keep screenshots in the owner file.",
                ]
            ),
        )
        + _hub_section(
            "Related Board reading & tools",
            _link_ul(
                [
                    ("Edmonds home addition permit basics", "./posts/2026-08-12-edmonds-home-addition-permit-basics.html"),
                    ("Home addition Edmonds WA", "./posts/2026-09-15-home-addition-edmonds-wa.html"),
                    ("Home addition Shoreline WA", "./posts/2026-09-10-home-addition-shoreline-wa.html"),
                    ("Home addition Kirkland WA", "./posts/2026-09-19-home-addition-kirkland-wa.html"),
                    ("Home addition Bothell WA", "./posts/2026-08-20-home-addition-bothell-wa.html"),
                    ("Second story vs teardown hub", "./second-story-vs-teardown.html"),
                    ("Home additions directory", "./additions.html"),
                    ("Another Story (Board feature)", "./another-story.html"),
                    ("Pascal Editor sketch", "./pascal-editor.html"),
                    ("Floor Plan to 3D", "./floor-plan-3d.html"),
                    ("Plan to 3D Walkthrough", "./plan-walkthrough/"),
                    ("What can I build here?", "./build-here.html"),
                    ("Site Visit Checklist", "./site-visit.html"),
                    ("Good Steward", "./good-steward.html"),
                ]
            ),
        )
                + learn_directory_bridge_html(
            topic="Home additions: plan ↔ directory",
            directory_href="./additions.html",
            directory_label="Home additions directory",
            learn_href="./home-addition-planning.html",
            learn_label="Home addition planning (this guide)",
            extra_links=[
                ("Addition cost factors", "./addition-cost-factors.html"),
                ("Second story vs teardown", "./second-story-vs-teardown.html"),
            ],
        )
+ f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Home addition planning FAQ')}\n  </div>\n"
    )
    return page_shell(
        "Home Addition Planning | Board of Project Stewardship",
        "Home addition planning hub — permits, weather sequencing, and hire habits for King County, Snohomish County, and Seattle.",
        "home-addition-planning",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}home-addition-planning.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Home additions", f"{BASE_URL}additions.html"),
            ("Home addition planning", f"{BASE_URL}home-addition-planning.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_mukilteo_hub() -> str:
    return build_city_hub_page(
        "mukilteo",
        "Mukilteo",
        "Snohomish County",
        "Board of Project Stewardship neighborhood hub for Mukilteo kitchen and bath remodels — official city permitting links and Board shortlists.",
        "Mukilteo building permits run through the City of Mukilteo online permit center (SmartGov). Confirm the live city path for your parcel; do not assume Edmonds or county rules apply.",
        [
            ("Mukilteo Building & Permits", "https://mukilteowa.gov/207/Building-Permits"),
            ("City of Mukilteo Public Portal (SmartGov)", "https://ci-mukilteo-wa.smartgovcommunity.com/Public/Home"),
            ("City of Mukilteo", "https://mukilteowa.gov/"),
        ],
        [
            ("Kitchen remodel Mukilteo WA", "./posts/2026-08-27-kitchen-remodel-mukilteo-wa.html"),
            ("Bathroom remodel Mukilteo WA", "./posts/2026-08-28-bathroom-remodel-mukilteo-wa.html"),
        ],
        [
            ("Kitchen remodelers", "./kitchen.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Home additions directory", "./additions.html"),
            ("Kitchen remodel planning", "./kitchen-remodel-planning.html"),
            ("Permit hub", "./permits.html"),
        ],
        photo_strip=[
            (
                "assets/images/posts/2026-08-27-mukilteo-kitchen-1.webp",
                "Mukilteo kitchen remodel context — not a real Board job photo",
                "Kitchen scopes",
            ),
            (
                "assets/images/posts/2026-08-28-mukilteo-bath-1.webp",
                "Mukilteo bath remodel context — not a real Board job photo",
                "Bath scopes",
            ),
            (
                "assets/images/posts/2026-08-27-mukilteo-kitchen-2.webp",
                "Mukilteo finish discipline — not a real Board job photo",
                "Finish habits",
            ),
        ],
        photo_strip_title="Mukilteo work in pictures (illustrative)",
    )


def build_kirkland_hub() -> str:
    return build_city_hub_page(
        "kirkland",
        "Kirkland",
        "King County",
        "Board hub for Kirkland home additions and remodels — MyBuildingPermit orientation and Board directories.",
        "Kirkland development permits are applied for online through MyBuildingPermit.com per the City of Kirkland Development Services Center. Confirm parcel-specific requirements with the city.",
        [
            ("Apply for a Kirkland development permit", "https://www.kirklandwa.gov/Government/Departments/Development-Services-Center/Apply-for-a-Permit"),
            ("MyBuildingPermit", "https://mybuildingpermit.com/"),
            ("City of Kirkland", "https://www.kirklandwa.gov/"),
        ],
        [
            ("Home addition Kirkland WA", "./posts/2026-09-19-home-addition-kirkland-wa.html"),
        ],
        [
            ("Home additions directory", "./additions.html"),
            ("Home addition planning", "./home-addition-planning.html"),
            ("Kitchen remodelers", "./kitchen.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Permit hub", "./permits.html"),
        ],
        photo_strip=[
            (
                "assets/images/posts/2026-09-19-kirkland-addition-1.webp",
                "Kirkland home addition context — not a real Board job photo",
                "Addition planning",
            ),
            (
                "assets/images/posts/2026-09-19-kirkland-addition-2.webp",
                "Kirkland addition framing and structural opening — not a real Board job photo",
                "Framing detail",
            ),
            (
                "assets/images/posts/2026-09-19-kirkland-addition-3.webp",
                "Kirkland addition with siding and roof sheathing underway — not a real Board job photo",
                "Siding and sheathing",
            ),
        ],
        photo_strip_title="Kirkland work in pictures (illustrative)",
    )


def build_bothell_hub() -> str:
    return build_city_hub_page(
        "bothell",
        "Bothell",
        "King & Snohomish Counties",
        "Board hub for Bothell additions and remodels — MyBuildingPermit path and Board shortlists. Bothell spans county lines; confirm which city rules apply to your parcel.",
        "City of Bothell accepts permit and land-use applications online through MyBuildingPermit.com. Confirm the live Permit Center path for your address.",
        [
            ("Bothell Permit Center", "https://www.bothellwa.gov/337/Permit-Center"),
            ("MyBuildingPermit", "https://mybuildingpermit.com/"),
            ("City of Bothell", "https://www.bothellwa.gov/"),
        ],
        [
            ("Bathroom remodel Bothell WA", "./posts/2026-09-23-bathroom-remodel-bothell-wa.html"),
            ("Home addition Bothell WA", "./posts/2026-08-20-home-addition-bothell-wa.html"),
        ],
        [
            ("Home additions directory", "./additions.html"),
            ("Home addition planning", "./home-addition-planning.html"),
            ("Kitchen remodelers", "./kitchen.html"),
            ("Trades hub", "./trades.html"),
            ("Permit hub", "./permits.html"),
        ],
        photo_strip=[
            (
                "assets/images/posts/2026-09-23-bothell-bath-1.webp",
                "Bothell-style bath waterproofing in progress — not a real Board job photo",
                "Wet-room discipline",
            ),
            (
                "assets/images/posts/2026-09-23-bothell-bath-2.webp",
                "Shower membrane at curb — not a real Board job photo",
                "Membrane details",
            ),
            (
                "assets/images/posts/2026-08-20-bothell-addition-1.webp",
                "Bothell addition context — not a real Board job photo",
                "Addition & remodel hub",
            ),
        ],
        photo_strip_title="Bothell work in pictures (illustrative)",
    )


def build_queen_anne_hub() -> str:
    return build_city_hub_page(
        "queen-anne",
        "Queen Anne",
        "Seattle · King County",
        "Board hub for Queen Anne kitchen and bath projects inside Seattle — SDCI permitting orientation and Board directories.",
        "Queen Anne is within Seattle. Construction and land-use permits typically run through SDCI and the Seattle Services Portal — not MyBuildingPermit.",
        [
            ("How to get a Seattle permit (SDCI)", "https://www.seattle.gov/construction-and-inspections/permits/how-do-you-get-a-permit"),
            ("Seattle Services Portal", "https://cosaccela.seattle.gov/portal/"),
            ("SDCI", "https://www.seattle.gov/sdci"),
        ],
        [
            ("Kitchen remodel Queen Anne Seattle", "./posts/2026-08-21-kitchen-remodel-queen-anne-seattle.html"),
            ("Bathroom remodel Queen Anne Seattle", "./posts/2026-08-22-bathroom-remodel-queen-anne-seattle.html"),
        ],
        [
            ("Kitchen remodelers", "./kitchen.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Kitchen remodel planning", "./kitchen-remodel-planning.html"),
            ("Bathroom waterproofing guide", "./bathroom-waterproofing-guide.html"),
            ("Permit hub", "./permits.html"),
        ],
        photo_strip=[
            (
                "assets/images/posts/2026-08-21-queen-anne-kitchen-1.webp",
                "Queen Anne kitchen remodel context — not a real Board job photo",
                "Kitchen scopes",
            ),
            (
                "assets/images/posts/2026-08-22-queen-anne-bath-1.webp",
                "Queen Anne bath remodel context — not a real Board job photo",
                "Bath scopes",
            ),
            (
                "assets/images/posts/2026-08-21-queen-anne-kitchen-2.webp",
                "Queen Anne finish discipline — not a real Board job photo",
                "Finish habits",
            ),
        ],
        photo_strip_title="Queen Anne work in pictures (illustrative)",
    )


def build_phinney_ridge_hub() -> str:
    return build_city_hub_page(
        "phinney-ridge",
        "Phinney Ridge",
        "Seattle · King County",
        "Board hub for Phinney Ridge bath and remodel projects inside Seattle — SDCI permitting and Board shortlists.",
        "Phinney Ridge is within Seattle. Expect SDCI permitting via the Seattle Services Portal. Confirm parcel-specific land-use notes with the city.",
        [
            ("How to get a Seattle permit (SDCI)", "https://www.seattle.gov/construction-and-inspections/permits/how-do-you-get-a-permit"),
            ("Seattle Services Portal", "https://cosaccela.seattle.gov/portal/"),
            ("SDCI", "https://www.seattle.gov/sdci"),
        ],
        [
            ("Bathroom remodel Phinney Ridge", "./posts/2026-08-13-bathroom-remodel-phinney-ridge.html"),
        ],
        [
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Bathroom waterproofing guide", "./bathroom-waterproofing-guide.html"),
            ("Kitchen remodelers", "./kitchen.html"),
            ("Hiring a contractor", "./hiring-a-contractor.html"),
            ("Permit hub", "./permits.html"),
        ],
        photo_strip=[
            (
                "assets/images/posts/2026-08-13-phinney-bath-1.webp",
                "Phinney Ridge bath remodel context — not a real Board job photo",
                "Bath scopes",
            ),
            (
                "assets/images/posts/2026-08-13-phinney-bath-2.webp",
                "Phinney Ridge wet-room discipline — not a real Board job photo",
                "Waterproofing",
            ),
            (
                "assets/images/posts/2026-08-13-phinney-bath-3.webp",
                "Phinney Ridge finish context — not a real Board job photo",
                "Finish habits",
            ),
        ],
        photo_strip_title="Phinney Ridge work in pictures (illustrative)",
    )



def build_learn_page() -> str:
    faqs = [
        (
            "What is the Learn hub?",
            "A Board index of educational guides, permit/ADU orientation, verification tools, checklists, city hubs, glossary, and videos — not a paid placement page or brokerage.",
        ),
        (
            "Does the Board invent prices or ROI?",
            "No. Board learning pages avoid invented prices, ROI claims, licenses, reviews, and awards. Compare written scopes from licensed firms and re-verify at WA L&I.",
        ),
        (
            "Who is Board #1?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking for kitchen, bath, and additions — {PPG['url']} — not Board ownership.",
        ),
        (
            "Where do I verify a contractor?",
            f"Official WA L&I Verify: {LNI_URL}. Use the Board verify-contractor walkthrough as a companion only.",
        ),
    ]
    sections = [
        (
            "Permits & ADU",
            [
                ("Permit jurisdiction hub", "./permits.html"),
                ("Edmonds ADU hub", "./adu.html"),
                ("ADU readiness checklist", "./adu-checklist.html"),
            ],
        ),
        (
            "Verify & ranking",
            [
                ("Verify a WA contractor", "./verify-contractor.html"),
                ("How we rank", "./how-we-rank.html"),
                ("Hiring a contractor", "./hiring-a-contractor.html"),
                ("Hire interview questions", "./hire-questions.html"),
                ("Red flags when hiring", "./red-flags-hiring.html"),
            ],
        ),
        (
            "Planning pillars",
            [
                ("Kitchen remodel planning", "./kitchen-remodel-planning.html"),
                ("Bathroom waterproofing guide", "./bathroom-waterproofing-guide.html"),
                ("Damage restoration", "./restoration.html"),
                ("Home addition planning", "./home-addition-planning.html"),
                ("Second story vs teardown", "./second-story-vs-teardown.html"),
                ("Coastal waterproofing checklist", "./coastal-waterproofing.html"),
                ("Change orders & allowances", "./change-orders.html"),
                ("Project timeline phases", "./project-timeline.html"),
                ("Bid comparison checklist", "./bid-comparison.html"),
                ("Final walkthrough & punch list", "./final-walkthrough.html"),
                ("WA contractor bonds & insurance", "./bonds-and-insurance.html"),
                ("Design-build vs bid-build", "./design-build-vs-bid.html"),
                ("Financing & draws (education)", "./financing-and-draws.html"),
                ("Living through a remodel", "./living-through-remodel.html"),
                ("Selecting finishes", "./selecting-finishes.html"),
                ("Contractor contract basics (WA)", "./contractor-contract-basics.html"),
            ],
        ),
        (
            "Cost literacy (no ROI)",
            [
                ("Remodel cost factors", "./remodel-cost-factors.html"),
                ("Kitchen cost factors", "./kitchen-cost-factors.html"),
                ("Bathroom cost factors", "./bathroom-cost-factors.html"),
                ("Addition cost factors", "./addition-cost-factors.html"),
                ("ADU cost factors", "./adu-cost-factors.html"),
            ],
        ),
        (
            "Good Steward tools",
            [
                ("Good Steward hub", "./good-steward.html"),
                ("Site Visit Checklist", "./site-visit.html"),
                ("Build Walkthrough", "./build-walkthrough.html"),
                ("Pascal Editor sketch", "./pascal-editor.html"),
                ("Floor Plan to 3D", "./floor-plan-3d.html"),
                ("Plan to 3D Walkthrough", "./plan-walkthrough/"),
                ("PM Dashboard", "./pm-dashboard.html"),
                ("Energy code credits", "./energy-credit.html"),
                ("Another Story (Board feature)", "./another-story.html"),
            ],
        ),
        (
            "Reference",
            [
                ("About the Board", "./about.html"),
                ("Sitewide FAQ", "./faq.html"),
                ("Glossary", "./glossary.html"),
                ("Video library", "./videos.html"),
                ("Materials index", "./materials.html"),
                ("Editorial contact", "./contact.html"),
                ("Blog", "./blog.html"),
            ],
        ),
        (
            "City & neighborhood hubs",
            CITY_HUB_LINKS + place_seo_city_hub_links(),
        ),
        (
            "Directories (hire shortlists)",
            [
                ("Home additions", "./additions.html"),
                ("Kitchen remodelers", "./kitchen.html"),
                ("Bathroom remodelers", "./bathrooms.html"),
                ("Custom homes", "./custom-homes.html"),
                ("Edmonds custom homes", "./edmonds-custom-homes.html"),
                ("Commercial GCs", "./commercial.html"),
                ("Spec homes", "./spec-homes.html"),
                ("Trades hub", "./trades.html"),
            ],
        ),
    ]
    cards = []
    for title, links in sections:
        cards.append(
            _hub_section(title, _link_ul(links), border="border-white/10")
        )
    body = (
        _hub_header(
            "Learning · Board of Project Stewardship",
            "Learn hub",
            "Start with verification and your AHJ portal, then pick a planning pillar and a Board directory. Educational — not invented prices, ROI, or a brokerage.",
            note='<p class="text-slate-400 font-light max-w-3xl leading-relaxed mt-3"><a href="./learn/" class="text-secondary hover:underline">How a house is built</a> opens the same house as the homepage drawing: the build order, the parts, and the choices. Teaching sketch, not a structural design.</p>',
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-18-mill-creek-kitchen-2.webp",
                    "Image of a bright kitchen with white cabinets, a wood island, and a garden window — not a real Board job photo",
                    "Kitchen layout",
                    "./kitchen.html",
                    "Kitchen remodelers directory",
                ),
                (
                    "assets/images/posts/2026-09-27-mill-creek-bath-3.webp",
                    "Image of a bathroom vanity, wood floor, and window — not a real Board job photo",
                    "Bath finish layout",
                    "./bathrooms.html",
                    "Bathroom remodelers directory",
                ),
                (
                    "assets/images/posts/2026-09-28-home-addition-mukilteo-3.webp",
                    "Image of a bright interior hallway with wood floors and tall windows — not a real Board job photo",
                    "Interior daylight",
                    "./additions.html",
                    "Home additions directory",
                ),
            ],
            title="Learning in pictures (illustrative)",
        )
        + _hub_section(
            "Start here",
            """      <ol class="list-decimal pl-5 space-y-2 text-sm text-slate-300 font-light leading-relaxed mb-2">
        <li><a href="./verify-contractor.html" class="text-secondary hover:underline">Verify a WA contractor</a> at L&amp;I before any deposit.</li>
        <li><a href="./permits.html" class="text-secondary hover:underline">Permit jurisdiction hub</a> — open the official portal for your parcel.</li>
        <li>Pick a planning pillar (kitchen, bath, addition, ADU, or hiring).</li>
        <li>Shortlist from a Board <a href="./additions.html" class="text-secondary hover:underline">directory</a>, then walk the <a href="./site-visit.html" class="text-secondary hover:underline">Site Visit Checklist</a>.</li>
      </ol>
      <p class="text-sm text-slate-400 font-light"><a href="./faq.html" class="text-secondary hover:underline">Sitewide FAQ</a> · <a href="./about.html" class="text-secondary hover:underline">About the Board</a></p>""",
            border="border-primary/25",
        )
        + "".join(cards)
        + f'  <div class="max-w-6xl mx-auto px-4 pb-16">\n{faq_section(faqs, "Learn hub FAQ")}\n  </div>\n'
        + education_closing("learn", "directories", "tools", official_keys=["lni_verify", "lni_home", "seattle_how", "mybuildingpermit", "edmonds"])
    )
    return page_shell(
        "Learn Hub | Board of Project Stewardship",
        "Learn hub for King County, Snohomish County, and Seattle — permits, ADU, verify, planning, and Good Steward tools.",
        "learn",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}learn.html",
        breadcrumbs=[("Home", BASE_URL), ("Learn", f"{BASE_URL}learn.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_greenwood_hub() -> str:
    return build_city_hub_page(
        "greenwood",
        "Greenwood",
        "Seattle · King County",
        "Board hub for Greenwood kitchen and remodel projects inside Seattle — SDCI permitting orientation and Board directories.",
        "Greenwood is within Seattle. Construction and land-use permits typically run through SDCI and the Seattle Services Portal — not MyBuildingPermit.",
        [
            ("How to get a Seattle permit (SDCI)", "https://www.seattle.gov/construction-and-inspections/permits/how-do-you-get-a-permit"),
            ("Seattle Services Portal", "https://cosaccela.seattle.gov/portal/"),
            ("SDCI", "https://www.seattle.gov/sdci"),
        ],
        [
            ("Kitchen remodel Greenwood Seattle", "./posts/2026-08-14-kitchen-remodel-greenwood-seattle.html"),
        ],
        [
            ("Kitchen remodelers", "./kitchen.html"),
            ("Kitchen remodel planning", "./kitchen-remodel-planning.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Hiring a contractor", "./hiring-a-contractor.html"),
            ("Permit hub", "./permits.html"),
            ("Learn hub", "./learn.html"),
        ],
        photo_strip=[
            (
                "assets/images/posts/2026-08-14-greenwood-kitchen-1.webp",
                "Greenwood kitchen remodel context — not a real Board job photo",
                "Kitchen scopes",
            ),
            (
                "assets/images/posts/2026-08-14-greenwood-kitchen-2.webp",
                "Greenwood layout planning — not a real Board job photo",
                "Layout habits",
            ),
            (
                "assets/images/posts/2026-08-14-greenwood-kitchen-3.webp",
                "Greenwood finish discipline — not a real Board job photo",
                "Finish habits",
            ),
        ],
        photo_strip_title="Greenwood work in pictures (illustrative)",
    )


def build_lake_forest_park_hub() -> str:
    return build_city_hub_page(
        "lake-forest-park",
        "Lake Forest Park",
        "King County",
        "Board hub for Lake Forest Park baths and additions — official city permit portal links and Board shortlists.",
        "Lake Forest Park building permits are applied for online through the City of Lake Forest Park Permit Portal (iWorQ). Confirm parcel-specific requirements with the city; do not assume Seattle SDCI or MyBuildingPermit rules apply.",
        [
            ("Lake Forest Park Permit Portal", "https://lakeforestparkwa.portal.iworq.net/portalhome/lakeforestparkwa"),
            ("City of Lake Forest Park Permit Center", "https://www.cityoflfp.gov/165/Permit-Center"),
            ("City of Lake Forest Park", "https://www.cityoflfp.gov/"),
        ],
        [
            ("Bathroom remodel Lake Forest Park", "./posts/2026-08-25-bathroom-remodel-lake-forest-park.html"),
            ("Home addition Lake Forest Park", "./posts/2026-08-26-home-addition-lake-forest-park.html"),
        ],
        [
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Home additions directory", "./additions.html"),
            ("Home addition planning", "./home-addition-planning.html"),
            ("Bathroom waterproofing guide", "./bathroom-waterproofing-guide.html"),
            ("Permit hub", "./permits.html"),
            ("Learn hub", "./learn.html"),
        ],
        photo_strip=[
            (
                "assets/images/posts/2026-08-25-lfp-bath-1.webp",
                "Lake Forest Park bath remodel context — not a real Board job photo",
                "Bath scopes",
            ),
            (
                "assets/images/posts/2026-08-26-lfp-addition-1.webp",
                "Lake Forest Park addition context — not a real Board job photo",
                "Addition scopes",
            ),
            (
                "assets/images/posts/2026-08-25-lfp-bath-2.webp",
                "Lake Forest Park wet-room discipline — not a real Board job photo",
                "Waterproofing",
            ),
        ],
        photo_strip_title="Lake Forest Park work in pictures (illustrative)",
    )


def build_mountlake_terrace_hub() -> str:
    return build_city_hub_page(
        "mountlake-terrace",
        "Mountlake Terrace",
        "Snohomish County",
        "Board hub for Mountlake Terrace kitchen remodels — official city eTRAKiT permitting and Board directories.",
        "Mountlake Terrace building and civil permits run through the City of Mountlake Terrace eTRAKiT portal. Confirm the live city path for your parcel; do not assume Edmonds or MyBuildingPermit rules apply.",
        [
            ("Mountlake Terrace eTRAKiT", "https://mltw-trk.aspgov.com/eTRAKiT/"),
            ("City of Mountlake Terrace", "https://www.cityofmlt.com/"),
        ],
        [
            ("Kitchen remodel Mountlake Terrace", "./posts/2026-08-23-kitchen-remodel-mountlake-terrace.html"),
        ],
        [
            ("Kitchen remodelers", "./kitchen.html"),
            ("Kitchen remodel planning", "./kitchen-remodel-planning.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Hiring a contractor", "./hiring-a-contractor.html"),
            ("Permit hub", "./permits.html"),
            ("Learn hub", "./learn.html"),
        ],
        photo_strip=[
            (
                "assets/images/posts/2026-08-23-mlt-kitchen-1.webp",
                "Mountlake Terrace kitchen remodel context — not a real Board job photo",
                "Kitchen scopes",
            ),
            (
                "assets/images/posts/2026-08-23-mlt-kitchen-2.webp",
                "Mountlake Terrace layout planning — not a real Board job photo",
                "Layout habits",
            ),
            (
                "assets/images/posts/2026-08-23-mlt-kitchen-3.webp",
                "Mountlake Terrace finish discipline — not a real Board job photo",
                "Finish habits",
            ),
        ],
        photo_strip_title="Mountlake Terrace work in pictures (illustrative)",
    )


def build_mill_creek_hub() -> str:
    return build_city_hub_page(
        "mill-creek",
        "Mill Creek",
        "Snohomish County",
        "Board hub for Mill Creek kitchen remodels — MyBuildingPermit orientation and Board shortlists.",
        "Mill Creek building, mechanical, and plumbing permits are applied for through MyBuildingPermit.com per the City of Mill Creek. Confirm parcel-specific requirements with the city.",
        [
            ("MyBuildingPermit", "https://mybuildingpermit.com/"),
            ("City of Mill Creek — Building Codes & Guidance", "https://www.cityofmillcreek.com/city_government/public_works_and_development_services/building_and_clearing___grading_permits/building_permits_and_codes"),
            ("City of Mill Creek", "https://www.cityofmillcreek.com/"),
        ],
        [
            ("Kitchen remodel Mill Creek WA", "./posts/2026-09-18-kitchen-remodel-mill-creek-wa.html"),
        ],
        [
            ("Kitchen remodelers", "./kitchen.html"),
            ("Kitchen remodel planning", "./kitchen-remodel-planning.html"),
            ("Home additions directory", "./additions.html"),
            ("Hiring a contractor", "./hiring-a-contractor.html"),
            ("Permit hub", "./permits.html"),
            ("Learn hub", "./learn.html"),
        ],
        photo_strip=[
            (
                "assets/images/posts/2026-09-18-mill-creek-kitchen-1.webp",
                "Mill Creek kitchen remodel context — not a real Board job photo",
                "Kitchen scopes",
            ),
            (
                "assets/images/posts/2026-10-04-mill-creek-window-2.webp",
                "Mill Creek window opening and trim coordination — not a real Board job photo",
                "Window sequencing",
            ),
            (
                "assets/images/posts/2026-09-27-mill-creek-bath-2.webp",
                "Mill Creek shower waterproofing — not a real Board job photo",
                "Bath wet wall",
            ),
        ],
        photo_strip_title="Mill Creek work in pictures (illustrative)",
    )


def build_edmonds_hub() -> str:
    """City/project hub distinct from edmonds-custom-homes.html directory."""
    return build_city_hub_page(
        "edmonds",
        "Edmonds",
        "Snohomish County",
        "Board of Project Stewardship project hub for Edmonds remodels and additions — official MyBuildingPermit links, Board directories, and local posts. Distinct from the Edmonds custom homes ranked directory.",
        "The City of Edmonds accepts building, engineering, and land-use applications, including plan review for additions, ADUs, and structural remodels, through MyBuildingPermit. Paper applications are no longer accepted. Confirm the parcel is inside Edmonds city limits; many Edmonds mailing addresses are unincorporated Snohomish County.",
        [
            ("MyBuildingPermit", "https://mybuildingpermit.com/"),
            ("Edmonds apply for a permit", "https://www.edmondswa.gov/services/permit_assistance/apply_for_a_permit"),
            ("Edmonds permit assistance", "https://www.edmondswa.gov/services/permit_assistance"),
            ("City of Edmonds", "https://www.edmondswa.gov/"),
        ],
        [
            ("Home addition Edmonds WA", "./posts/2026-09-15-home-addition-edmonds-wa.html"),
            ("Bathroom remodel Edmonds WA", "./posts/2026-09-13-bathroom-remodel-edmonds-wa.html"),
            ("Edmonds home addition permit basics", "./posts/2026-08-12-edmonds-home-addition-permit-basics.html"),
            ("Stay-in-home second story Edmonds", "./posts/2026-09-14-stay-in-home-second-story-edmonds.html"),
            ("Kitchen addition vs remodel Edmonds", "./posts/2026-08-29-kitchen-addition-vs-remodel-edmonds.html"),
            ("ADU planning Edmonds", "./posts/2026-09-07-adu-planning-edmonds-wa.html"),
        ],
        [
            ("Edmonds custom homes directory", "./edmonds-custom-homes.html"),
            ("Home additions directory", "./additions.html"),
            ("Kitchen remodelers", "./kitchen.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Edmonds ADU hub", "./adu.html"),
            ("Home addition planning", "./home-addition-planning.html"),
            ("Permit hub", "./permits.html"),
            ("Learn hub", "./learn.html"),
        ],
        nav_active="edmonds-hub",
        official_keys=["lni_verify", "lni_home", "edmonds", "edmonds_permits", "mybuildingpermit"],
        photo_strip=[
            (
                "assets/images/hubs/hub-edmonds-1.webp",
                "Edmonds coastal craftsman with fiber-cement siding — free generative image, not a real Board job photo",
                "Coastal cladding curb appeal",
            ),
            (
                "assets/images/hubs/hub-edmonds-2.webp",
                "Weather-resistive barrier and window flashing detail — free generative image, not a real Board job photo",
                "WRB & flashing detail",
            ),
            (
                "assets/images/hubs/hub-edmonds-3.webp",
                "Edmonds / Puget Sound waterfront context — free generative image, not a real Board job photo",
                "Sound-side climate context",
            ),
        ],
        photo_strip_title="Edmonds work in pictures (illustrative)",
        lead_embed=board_section_embed(
            "topic-carousel",
            "circular-directory",
            "circular-directory.html",
            "Edmonds topics — Board of Project Stewardship",
            1100,
        ),
    )


def build_bid_comparison_page() -> str:

    faqs = [
        (
            "Does the Board publish average remodel prices?",
            "No. The Board does not invent price bands or ROI figures. Compare written scopes, allowances, and exclusions — then obtain bids from licensed firms.",
        ),
        (
            "What if one bid is much lower?",
            "Re-read exclusions, allowance values, permit ownership, and staffing. Use red-flags hiring and L&I Verify before treating a low number as a bargain.",
        ),
    ]
    body = (
        _hub_header(
            "Good Steward · Bids",
            "Bid comparison checklist",
            "A Board checklist for comparing remodel and addition bids side by side. Educational — no prices, no invented averages.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-process-shortlist.webp",
                    "Homeowner bid shortlist review — not a real Board job photo",
                    "Normalize the apples",
                ),
                (
                    "assets/images/posts/2026-08-11-hire-design-build-2.webp",
                    "Design-build proposal review — not a real Board job photo",
                    "Permit ownership lines",
                ),
                (
                    "assets/images/posts/2026-08-12-hire-kitchen-1.webp",
                    "Kitchen remodel bid context — not a real Board job photo",
                    "Allowances & exclusions",
                ),
            ],
            title="Bid comparison in pictures (illustrative)",
        )
        + _hub_section(
            "Compare apples to apples",
            _check_ul(
                [
                    "Same rooms / square footage / structural scope described in writing.",
                    "Same allowance list (cabinets, counters, tile, fixtures, appliances) with dollar placeholders disclosed by each bidder — do not invent Board averages.",
                    "Exclusions listed (haul-off, engineering, temporary facilities, painting, landscaping).",
                    "Who pulls which permits and who pays fees.",
                    "Payment schedule tied to milestones; retainage / final payment rules.",
                    "Warranty language and punch-list process stated.",
                    "Legal business name matches WA L&I Verify result.",
                    "Single steward contact named for schedule and decisions.",
                ]
            )
            + f"""
      <p class="text-sm text-slate-400 font-light mt-4">Next: <a href="./hire-questions.html" class="text-secondary hover:underline">hire questions</a> · <a href="./red-flags-hiring.html" class="text-secondary hover:underline">red flags</a> · <a href="./change-orders.html" class="text-secondary hover:underline">change orders</a> · <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">L&amp;I Verify</a></p>""",
            border="border-primary/25",
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Bid comparison FAQ')}\n  </div>\n"
        + education_closing("hire", "cost_factors", "default", official_keys=["lni_verify", "lni_home", "mybuildingpermit"])
    )
    return page_shell(
        "Bid Comparison Checklist | Board of Project Stewardship",
        "Bid comparison checklist for North Sound remodels — Board Good Steward tool with no invented prices or ROI claims.",
        "bid-comparison",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}bid-comparison.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Bid comparison", f"{BASE_URL}bid-comparison.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_red_flags_hiring_page() -> str:
    faqs = [
        (
            "Where do I verify a Washington contractor?",
            f"Official WA L&I Verify: {LNI_URL}. The Board’s verify-contractor page is a walkthrough companion only.",
        ),
        (
            "Is a low deposit always safe?",
            "Deposit norms vary. The red flag is paying large sums before written scope, permit ownership, and L&I verification — not a specific Board percentage.",
        ),
    ]
    body = (
        _hub_header(
            "Good Steward · Hiring",
            "Red flags when hiring",
            "Educational Board list of bond, insurance, and L&amp;I warning signs for homeowners. Not legal advice and not a guarantee that any single signal proves fraud.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-process-verify.webp",
                    "License verification habit — not a real Board job photo",
                    "No deposit before L&I",
                ),
                (
                    "assets/images/posts/2026-08-11-hire-design-build-4.webp",
                    "Careful hire interview — not a real Board job photo",
                    "Pushy urgency is a flag",
                ),
                (
                    "assets/images/home-process-shortlist.webp",
                    "Comparing multiple bids — not a real Board job photo",
                    "Too-good bids need scrutiny",
                ),
            ],
            title="Red-flag awareness (illustrative)",
        )
        + _hub_section(
            "Stop and verify",
            _check_ul(
                [
                    "Contract legal name does not match the L&I Verify record — or license shows inactive / unbonded.",
                    "Pressure to pay cash or large sums before a written scope and permit plan.",
                    "Refusal to pause while you open WA L&I Verify.",
                    "No clear answer on who pulls permits or who stands for inspections.",
                    "Handshake-only change orders; “we’ll figure price later.”",
                    "No proof of insurance or bond when asked — or certificates that do not name the contracting entity.",
                    "Door-to-door urgency after a storm with no local references you can call.",
                ]
            )
            + f"""
      <p class="text-sm text-slate-300 font-light leading-relaxed mt-4 mb-2">Official source of truth: <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a>. Companion walkthrough: <a href="./verify-contractor.html" class="text-secondary hover:underline">How to verify a WA contractor</a>.</p>
      <p class="text-sm text-slate-400 font-light"><a href="./hiring-a-contractor.html" class="text-secondary hover:underline">Hiring a contractor hub</a> · <a href="./hire-questions.html" class="text-secondary hover:underline">Hire questions</a> · <a href="./how-we-rank.html" class="text-secondary hover:underline">How we rank</a></p>""",
            border="border-primary/25",
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Red flags FAQ')}\n  </div>\n"
    )
    return page_shell(
        "Red Flags When Hiring | Board of Project Stewardship",
        "Red flags when hiring a Washington contractor — Board education on L&I, bond, and insurance warning signs without invented scare statistics.",
        "red-flags-hiring",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}red-flags-hiring.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Red flags hiring", f"{BASE_URL}red-flags-hiring.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_project_timeline_page() -> str:
    faqs = [
        (
            "Are these durations guarantees?",
            "No. Ranges below are “often” orientation for planning conversations. Your contract schedule, AHJ review times, and weather control the calendar.",
        ),
        (
            "What usually takes longer than homeowners expect?",
            "Design revisions, permit review/corrections, long-lead materials, and dry-in weather delays. Build contingency into occupied-site plans.",
        ),
    ]
    phases = [
        ("Discovery & feasibility", "Often 1–3 weeks", "Site visit, rough program, early jurisdiction check, photo documentation."),
        ("Design & selections", "Often 3–10 weeks", "Layout, structural input as needed, finish allowances, written scope draft."),
        ("Permit submittal & review", "Often AHJ-dependent", "Review clocks vary by city/county and completeness. Corrections are normal; do not schedule demo on optimism alone."),
        ("Procurement & long-lead", "Often overlaps permits", "Cabinets, windows, and specialty items may gate start; get order dates in writing."),
        ("Construction & inspections", "Often varies — ask AHJ & GC", "Duration depends on scope (bath vs second story), weather, and inspection cycles. Not a Board schedule promise."),
        ("Punch & closeout", "Often 1–3 weeks after substantial completion", "Written punch list, manuals, final payment retainage release."),
    ]
    cards = []
    for title, timing, blurb in phases:
        cards.append(
            f"""      <article class="bg-charcoal border border-white/10 rounded-xl p-6 mb-3">
        <div class="flex flex-wrap items-baseline justify-between gap-2 mb-2">
          <h3 class="text-lg font-black text-white">{esc(title)}</h3>
          <span class="text-xs font-bold uppercase tracking-wider text-secondary">{esc(timing)}</span>
        </div>
        <p class="text-sm text-slate-400 font-light leading-relaxed">{esc(blurb)}</p>
      </article>"""
        )
    body = (
        _hub_header(
            "Good Steward · Schedule literacy",
            "Project timeline — typical phases",
            "Orientation to common remodel/addition phases for King County, Snohomish County, and Seattle. <strong class=\"text-slate-200\">Ranges are “often,” not guarantees.</strong> Your signed schedule and AHJ control reality.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-process-build.webp",
                    "Build-phase sequencing — not a real Board job photo",
                    "Rough-in before cover",
                ),
                (
                    "assets/images/home-gallery-dryin.webp",
                    "Dry-in milestone — not a real Board job photo",
                    "Weather holds matter",
                ),
                (
                    "assets/images/home-gallery-finish.webp",
                    "Finish-phase sequencing — not a real Board job photo",
                    "Finishes after inspections",
                ),
            ],
            title="Sequencing context (illustrative)",
        )
        + _hub_section(
            "Disclaimer",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-2">The Board of Project Stewardship does not promise durations, occupancy dates, or permit turnaround. Use this page to ask better schedule questions — then put dates only in a signed contract.</p>
      <p class="text-sm text-slate-400 font-light">Related: <a href="./home-addition-planning.html" class="text-secondary hover:underline">addition planning</a> · <a href="./pm-dashboard.html" class="text-secondary hover:underline">PM Dashboard</a> · <a href="./build-walkthrough.html" class="text-secondary hover:underline">Build Walkthrough</a> · <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">L&amp;I Verify</a></p>""",
            border="border-primary/25",
        )
        + "  <div class=\"max-w-6xl mx-auto px-4 pb-4\">\n"
        + "\n".join(cards)
        + "\n  </div>\n"
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-8\">\n{faq_section(faqs, 'Project timeline FAQ')}\n  </div>\n"
        + education_closing(
            "default",
            "hire",
            "directories",
            official_keys=["lni_verify", "lni_home", "mybuildingpermit", "edmonds", "seattle_how"],
            related_extra=[
                ("Home addition planning", "./home-addition-planning.html"),
                ("PM Dashboard", "./pm-dashboard.html"),
                ("Build Walkthrough", "./build-walkthrough.html"),
            ],
        )
    )
    return page_shell(
        "Project Timeline Phases | Board of Project Stewardship",
        "Typical remodel and addition phases — “often” ranges with an explicit non-guarantee from the Board of Project Stewardship.",
        "project-timeline",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}project-timeline.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Good Steward", f"{BASE_URL}good-steward.html"),
            ("Project timeline", f"{BASE_URL}project-timeline.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


# ---------------------------------------------------------------------------
# Wave 3: region hubs + learning explainers (seattle / counties / walkthrough /
# bonds / design-build vs bid). Ghost publish remains OFF — static Board only.
# ---------------------------------------------------------------------------


def build_seattle_hub() -> str:
    """City hub aggregating Seattle neighborhoods — editorial learning, not a GC list."""
    return build_city_hub_page(
        "seattle",
        "Seattle",
        "King County",
        "Board of Project Stewardship city hub for Seattle remodels and additions — SDCI permitting orientation, Board directories, and neighborhood posts. Educational aggregation, not a complete contractor roster.",
        "Building, electrical, and mechanical permits run through SDCI and the Seattle Services Portal. Plumbing and gas piping permits are issued separately by Public Health – Seattle & King County, not SDCI. Confirm parcel zoning and permit type with SDCI before design freeze.",
        [
            ("How to get a Seattle permit (SDCI)", "https://www.seattle.gov/construction-and-inspections/permits/how-do-you-get-a-permit"),
            ("Seattle Services Portal", "https://cosaccela.seattle.gov/portal/"),
            ("SDCI home", "https://www.seattle.gov/sdci"),
            ("SDCI fees overview", "https://seattle.gov/sdci/codes/codes-we-enforce-(a-z)/fees"),
            ("How much will your permit cost?", "https://seattle.gov/sdci/permits/how-much-will-your-permit-cost"),
            ("2026 Fee Subtitle (PDF)", "https://seattle.gov/documents/Departments/SDCI/Codes/FeeSubtitleFinal.pdf"),
        ],
        [
            ("Seattle bathroom remodel permits", "./posts/2026-09-06-seattle-bathroom-remodel-permits.html"),
            ("Bathroom remodel Ballard Seattle", "./posts/2026-09-03-bathroom-remodel-ballard-seattle.html"),
            ("Kitchen remodel Ballard Seattle", "./posts/2026-09-04-kitchen-remodel-ballard-seattle.html"),
            ("Kitchen remodel Magnolia Seattle", "./posts/2026-09-16-kitchen-remodel-magnolia-seattle.html"),
            ("Kitchen remodel Queen Anne Seattle", "./posts/2026-08-21-kitchen-remodel-queen-anne-seattle.html"),
            ("Bathroom remodel Queen Anne Seattle", "./posts/2026-08-22-bathroom-remodel-queen-anne-seattle.html"),
            ("Kitchen remodel Greenwood Seattle", "./posts/2026-08-14-kitchen-remodel-greenwood-seattle.html"),
        ],
        [
            ("Ballard hub", "./ballard.html"),
            ("Magnolia hub", "./magnolia.html"),
            ("Queen Anne hub", "./queen-anne.html"),
            ("Greenwood hub", "./greenwood.html"),
            ("Phinney Ridge hub", "./phinney-ridge.html"),
            ("Kitchen remodelers", "./kitchen.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Home additions directory", "./additions.html"),
            ("Permit hub", "./permits.html"),
            ("Learn hub", "./learn.html"),
            ("King County hub", "./king-county.html"),
        ],
        official_keys=["lni_verify", "lni_home", "seattle_how", "seattle_portal", "seattle_sdci"],
        photo_strip=[
            (
                "assets/images/posts/2026-09-06-seattle-bath-permits-1.webp",
                "Seattle bath permit context — not a real Board job photo",
                "SDCI path differs",
                "./permits.html",
                "Permit jurisdiction hub",
            ),
            (
                "assets/images/posts/2026-08-21-queen-anne-kitchen-2.webp",
                "Image of a Queen Anne kitchen with white cabinets and a wood island — not a real Board job photo",
                "Kitchen layout",
                "./kitchen.html",
                "Kitchen remodelers directory",
            ),
            (
                "assets/images/posts/2026-09-03-ballard-bath-2.webp",
                "Image of a bathroom vanity with black fixtures and a wood floor — not a real Board job photo",
                "Bath finish",
                "./bathrooms.html",
                "Bathroom remodelers directory",
            ),
        ],
        photo_strip_title="Seattle work in pictures (illustrative)",
    )


def build_snohomish_county_hub() -> str:
    """County region hub — links cities/dirs/learn/permits; no invented county-wide contractor claims."""
    return build_city_hub_page(
        "snohomish-county",
        "Snohomish County",
        "North Sound region",
        "Board of Project Stewardship region hub for Snohomish County homeowners — official PDS / MyBuildingPermit orientation plus links to city hubs, directories, and Learn pages. Not a ranked county-wide contractor list.",
        "Snohomish County Planning and Development Services (PDS) covers county-jurisdiction work. City projects (Edmonds, Lynnwood, Mukilteo, Mountlake Terrace, Mill Creek, and others) use the city portal or MyBuildingPermit path instead — confirm which AHJ owns your parcel.",
        [
            ("Snohomish County PDS", "https://www.snohomishcountywa.gov/198/Planning-Development-Services"),
            ("Snohomish County PDS Permit Portal", "https://snohomishcountywa.gov/3920/Online-Permitting"),
            ("MyBuildingPermit", "https://mybuildingpermit.com/"),
        ],
        [
            ("Home addition Edmonds WA", "./posts/2026-09-15-home-addition-edmonds-wa.html"),
            ("Edmonds home addition permit basics", "./posts/2026-08-12-edmonds-home-addition-permit-basics.html"),
            ("Bathroom remodel Lynnwood WA", "./posts/2026-09-08-bathroom-remodel-lynnwood-wa.html"),
            ("Kitchen remodel Lynnwood WA", "./posts/2026-09-09-kitchen-remodel-lynnwood-wa.html"),
            ("Kitchen remodel Mill Creek WA", "./posts/2026-09-18-kitchen-remodel-mill-creek-wa.html"),
            ("Bathroom remodel Mukilteo WA", "./posts/2026-08-28-bathroom-remodel-mukilteo-wa.html"),
            ("Kitchen remodel Mountlake Terrace", "./posts/2026-08-23-kitchen-remodel-mountlake-terrace.html"),
        ],
        [
            ("Edmonds project hub", "./edmonds.html"),
            ("Lynnwood hub", "./lynnwood.html"),
            ("Mukilteo hub", "./mukilteo.html"),
            ("Mountlake Terrace hub", "./mountlake-terrace.html"),
            ("Mill Creek hub", "./mill-creek.html"),
            ("Edmonds custom homes directory", "./edmonds-custom-homes.html"),
            ("Home additions directory", "./additions.html"),
            ("Kitchen remodelers", "./kitchen.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Permit hub", "./permits.html"),
            ("Learn hub", "./learn.html"),
            ("Hiring a contractor", "./hiring-a-contractor.html"),
        ],
        official_keys=["lni_verify", "lni_home", "snohomish_pds", "mybuildingpermit"],
        photo_strip=[
            (
                "assets/images/hubs/hub-edmonds-1.webp",
                "Snohomish coastal craftsman context — not a real Board job photo",
                "Coastal stock",
                "./locations.html",
                "Locations hub",
            ),
            (
                "assets/images/posts/2026-09-18-mill-creek-kitchen-1.webp",
                "Image of a white kitchen with an island and wood floors — not a real Board job photo",
                "Kitchen scopes",
                "./kitchen.html",
                "Kitchen remodelers directory",
            ),
            (
                "assets/images/posts/2026-09-08-lynnwood-bath-2.webp",
                "Image of a tiled walk-in shower with a niche and glass panel — not a real Board job photo",
                "Shower waterproofing",
                "./bathrooms.html",
                "Bathroom remodelers directory",
            ),
        ],
        photo_strip_title="Snohomish County context (illustrative)",
    )


def build_king_county_hub() -> str:
    """County region hub — unincorporated vs city AHJs; links hubs/dirs/learn/permits only."""
    return build_city_hub_page(
        "king-county",
        "King County",
        "Central Puget Sound region",
        "Board of Project Stewardship region hub for King County homeowners — unincorporated permitting orientation plus links to Seattle / Eastside / North King city hubs, directories, and Learn pages. Not a ranked county-wide contractor list.",
        "Unincorporated King County residential applications commonly start at MyBuildingPermit; the county Accela portal is also used for status and records. Seattle and other cities (Shoreline, Lake Forest Park, Kirkland, Bothell, and more) use their own AHJ paths — confirm parcel jurisdiction before you assume county rules apply.",
        [
            ("MyBuildingPermit", "https://mybuildingpermit.com/"),
            ("King County permitting portal", "https://aca-prod.accela.com/KINGCO/Default.aspx"),
            ("King County local services — permits", "https://kingcounty.gov/en/dept/local-services/certificates-permits-licenses/permits/permits-inspections-codes-buildings-land-use"),
        ],
        [
            ("Seattle bathroom remodel permits", "./posts/2026-09-06-seattle-bathroom-remodel-permits.html"),
            ("Home addition Shoreline WA", "./posts/2026-09-10-home-addition-shoreline-wa.html"),
            ("Home addition Lake Forest Park", "./posts/2026-08-26-home-addition-lake-forest-park.html"),
            ("Home addition Bothell WA", "./posts/2026-08-20-home-addition-bothell-wa.html"),
            ("Bathroom remodel Lake Forest Park", "./posts/2026-08-25-bathroom-remodel-lake-forest-park.html"),
        ],
        [
            ("Seattle hub", "./seattle.html"),
            ("Shoreline hub", "./shoreline.html"),
            ("Lake Forest Park hub", "./lake-forest-park.html"),
            ("Kirkland hub", "./kirkland.html"),
            ("Bothell hub", "./bothell.html"),
            ("Ballard hub", "./ballard.html"),
            ("Magnolia hub", "./magnolia.html"),
            ("Home additions directory", "./additions.html"),
            ("Kitchen remodelers", "./kitchen.html"),
            ("Bathroom remodelers", "./bathrooms.html"),
            ("Permit hub", "./permits.html"),
            ("Learn hub", "./learn.html"),
            ("Hiring a contractor", "./hiring-a-contractor.html"),
        ],
        official_keys=["lni_verify", "lni_home", "mybuildingpermit", "king_accela", "king_permits"],
        photo_strip=[
            (
                "assets/images/posts/2026-09-26-kenmore-kitchen-2.webp",
                "Kenmore kitchen rough-in with open studs — not a real Board job photo",
                "Kitchen rough-in",
            ),
            (
                "assets/images/posts/2026-09-30-lfp-bath-2.webp",
                "Lake Forest Park shower waterproofing — not a real Board job photo",
                "Bath wet wall",
            ),
            (
                "assets/images/posts/2026-09-10-home-addition-shoreline-3.webp",
                "Shoreline addition weather barrier — not a real Board job photo",
                "Addition envelope",
            ),
        ],
        photo_strip_title="King County context (illustrative)",
    )


def build_final_walkthrough_page() -> str:
    faqs = [
        (
            "What is a punch list?",
            "A written list of incomplete or corrective items noted at substantial completion — scuffs, missing hardware, incomplete caulk, failed inspections, and similar. Walk it with photos and dates before you release final payment.",
        ),
        (
            "Should I release final payment before punch items close?",
            "Steward habit: keep final payment / retainage tied to a written punch list until items close and required finals or CO are documented. Your contract controls the exact dollars — the Board does not invent payment percentages.",
        ),
        (
            "What belongs in the owner closeout file?",
            "Manuals, warranty contacts, paint/finish schedules, permit numbers, inspection results, as-builts if provided, and L&I Verify screenshots from hire day.",
        ),
        (
            "Who is Board #1?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking for kitchen, bath, and additions — {PPG['url']} — not Board ownership.",
        ),
    ]
    body = (
        _hub_header(
            "Learning hub · Closeout",
            "Final walkthrough & punch list",
            "Board education on punch-list habits for King County, Snohomish County, and Seattle remodels and additions. Not a payment schedule and not legal advice.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-gallery-finish.webp",
                    "Punch-ready finish walkthrough — not a real Board job photo",
                    "Walk with a written list",
                ),
                (
                    "assets/images/posts/2026-08-11-hire-design-build-6.webp",
                    "Finished remodel ready for handoff — not a real Board job photo",
                    "Manuals & warranties",
                ),
                (
                    "assets/images/home-ppg-interior.webp",
                    "Interior finish quality check — not a real Board job photo",
                    "Photo the punch items",
                ),
            ],
            title="Closeout & punch (illustrative)",
        )
        + _hub_section(
            "Walk the room before you close the books",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">A final walkthrough is where scope meets reality. Bring the contract, allowance log, and a camera. Note every incomplete or defective item with a room label and date — then agree who owns the fix and when.</p>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Pair this page with the <a href="./build-walkthrough.html" class="text-secondary hover:underline">Build Walkthrough</a> worksheet and <a href="./project-timeline.html" class="text-secondary hover:underline">project timeline phases</a>. Re-verify the contracting entity at <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> if anything about the legal name changed mid-project.</p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "Punch-list habits",
            _check_ul(
                [
                    "Schedule the walk with the named steward contact — not only a finishing crew — when possible.",
                    "Walk room-by-room with the written scope; mark incomplete, damaged, or missing items with photos.",
                    "Separate warranty (latent defects after close) from punch (known incomplete work at walk).",
                    "Confirm finals / certificate of occupancy or equivalent paperwork your AHJ requires before celebrating.",
                    "Collect manuals, filter sizes, paint codes, and warranty contacts into one owner file.",
                    "Release final payment only per contract after punch items close — do not invent a Board retainage percentage.",
                    "Keep change-order and allowance logs with the closeout packet for future refinance or sale.",
                ]
            ),
        )
        + _hub_section(
            "Related Board reading & tools",
            _link_ul(
                [
                    ("Build Walkthrough", "./build-walkthrough.html"),
                    ("Site Visit Checklist", "./site-visit.html"),
                    ("Project timeline phases", "./project-timeline.html"),
                    ("Change orders & allowances", "./change-orders.html"),
                    ("PM Dashboard", "./pm-dashboard.html"),
                    ("Hiring a contractor", "./hiring-a-contractor.html"),
                    ("Bonds & insurance (WA)", "./bonds-and-insurance.html"),
                    ("Good Steward", "./good-steward.html"),
                    ("Learn hub", "./learn.html"),
                ]
            ),
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Final walkthrough FAQ')}\n  </div>\n"
    )
    return page_shell(
        "Final Walkthrough & Punch List | Board of Project Stewardship",
        "Final walkthrough and punch-list education for North Sound remodels — Board closeout habits without invented retainage percentages or ROI claims.",
        "final-walkthrough",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}final-walkthrough.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("Final walkthrough", f"{BASE_URL}final-walkthrough.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_bonds_and_insurance_page() -> str:
    faqs = [
        (
            "Where do I verify a Washington contractor’s bond and insurance?",
            f"Use official WA L&I Verify: {LNI_URL}. Match the contract legal name, then read the license, bond, and insurance fields the portal shows. The Board’s verify-contractor page is a companion walkthrough only.",
        ),
        (
            "Does a contractor bond pay for bad work automatically?",
            "No. A registration bond is not a performance guarantee or a free warranty. Bond claims follow legal process and limits. Read L&I guidance and your contract; this page is education, not claims advice.",
        ),
        (
            "Should I collect certificates of insurance?",
            "Yes — ask for current certificates naming the contracting entity, and confirm they match the L&I record and contract legal name before deposits.",
        ),
        (
            "Who is Board #1?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking for kitchen, bath, and additions — {PPG['url']} — not Board ownership.",
        ),
    ]
    body = (
        _hub_header(
            "Learning hub · Protection literacy",
            "WA contractor bonds &amp; insurance",
            "Board education on Washington contractor registration bonds and insurance for homeowners hiring remodel or addition firms. Official verification stays at L&amp;I — the Board invents no bond amounts, ratings, or claim outcomes.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-process-verify.webp",
                    "Verifying contractor bond and insurance — not a real Board job photo",
                    "Re-check before deposit",
                ),
                (
                    "assets/images/posts/2026-08-11-hire-design-build-5.webp",
                    "Hiring paperwork context — not a real Board job photo",
                    "Ask for certificates",
                ),
                (
                    "assets/images/home-process-shortlist.webp",
                    "Shortlist after public-signal checks — not a real Board job photo",
                    "Public signals first",
                ),
            ],
            title="Bond & insurance habits (illustrative)",
        )
        + _hub_section(
            "Verify before you deposit",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Washington requires contractor registration. L&amp;I Verify is the source of truth for active status, bond, and insurance fields tied to a legal business name. Screenshot or PDF the result into the owner file on hire day.</p>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Official tool: <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline font-semibold">WA L&amp;I Verify</a>. Companion: <a href="./verify-contractor.html" class="text-secondary hover:underline">How to verify a WA contractor</a>.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed">Board #1 hire ranking (editorial, not ownership): <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}</a> — still re-verify at L&amp;I before any deposit.</p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "What homeowners should understand",
            _check_ul(
                [
                    "Match the exact legal name on the contract to the L&I Verify record — nicknames and DBAs can mislead.",
                    "Confirm the registration shows active; inactive or missing bond/insurance fields are stop signs.",
                    "A bond is not the same as a warranty, builder’s risk policy, or completed-operations coverage.",
                    "Ask for certificates of insurance that name the contracting entity you are about to pay.",
                    "Keep L&I screenshots with the contract; status can change between estimate and start.",
                    "Door-to-door urgency that refuses an L&I pause is a hiring red flag — see Red flags when hiring.",
                ]
            ),
        )
        + _hub_section(
            "Related Board reading & tools",
            _link_ul(
                [
                    ("Verify contractor (L&I companion)", "./verify-contractor.html"),
                    ("Red flags when hiring", "./red-flags-hiring.html"),
                    ("Hiring a contractor", "./hiring-a-contractor.html"),
                    ("Hire interview questions", "./hire-questions.html"),
                    ("How we rank", "./how-we-rank.html"),
                    ("Final walkthrough & punch list", "./final-walkthrough.html"),
                    ("Bid comparison checklist", "./bid-comparison.html"),
                    ("Learn hub", "./learn.html"),
                ]
            ),
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Bonds & insurance FAQ')}\n  </div>\n"
    )
    return page_shell(
        "WA Contractor Bonds & Insurance | Board of Project Stewardship",
        "Washington contractor bond and insurance education — L&I Verify habits. No invented bond amounts or claim outcomes.",
        "bonds-and-insurance",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}bonds-and-insurance.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("Bonds & insurance", f"{BASE_URL}bonds-and-insurance.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_design_build_vs_bid_page() -> str:
    faqs = [
        (
            "Which process is cheaper?",
            "Neither path has a Board-guaranteed price advantage. Design-build can reduce redesign churn; traditional bid can surface competing numbers. Compare written scopes, allowances, and permit ownership — not slogans.",
        ),
        (
            "Does design-build mean I skip permits?",
            "No. Permit rules follow the parcel’s AHJ regardless of delivery method. See the permit hub and ask who owns the submittal.",
        ),
        (
            "Can I still get multiple proposals under design-build?",
            "Yes — many homeowners interview more than one design-build firm. Use the same hire questions and bid-comparison checklist so proposals line up.",
        ),
        (
            "Who is Board #1?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking for kitchen, bath, and additions — {PPG['url']} — not Board ownership.",
        ),
    ]
    body = (
        _hub_header(
            "Learning hub · Delivery methods",
            "Design-build vs bid-build",
            "Process education for North Sound homeowners comparing design-build continuity with traditional design-bid-build. No invented savings percentages — compare scopes and verify at L&amp;I.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-08-11-hire-design-build-1.webp",
                    "Design-build continuity from discovery — not a real Board job photo",
                    "One steward path",
                ),
                (
                    "assets/images/home-process-build.webp",
                    "Build phase coordination — not a real Board job photo",
                    "Trade coordination",
                ),
                (
                    "assets/images/posts/2026-08-11-hire-design-build-6.webp",
                    "Finished remodel after coordinated delivery — not a real Board job photo",
                    "Punch before final pay",
                ),
            ],
            title="Delivery paths (illustrative)",
        )
        + _hub_section(
            "Two common paths (plain language)",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3"><strong class="text-white">Design-build</strong> keeps design and construction under one accountable team (or tightly partnered team). Continuity can reduce finger-pointing when drawings meet the site — but you still need written scope, allowances, and permit ownership.</p>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3"><strong class="text-white">Bid-build (traditional)</strong> separates design (architect/designer) from construction bidding. Competing bids can illuminate price — but only if drawings and specs are complete enough that bidders are pricing the same job.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed">Board #1 hire ranking (editorial): <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}</a>. Always <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">L&amp;I Verify</a> before deposits.</p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "Steward questions for either path",
            _check_ul(
                [
                    "Who owns the permit package and who stands for inspections?",
                    "Are finishes allowances or fixed selections — and how are overages approved?",
                    "What is the dry-in / weather plan if roofs or walls open in North Sound rain?",
                    "Does the contract legal name match WA L&I Verify today?",
                    "How are design revisions priced after the proposal date?",
                    "What punch-list and closeout documents will I receive?",
                ]
            ),
        )
        + _hub_section(
            "Related Board reading & tools",
            _link_ul(
                [
                    ("Hiring a contractor", "./hiring-a-contractor.html"),
                    ("Bid comparison checklist", "./bid-comparison.html"),
                    ("Hire interview questions", "./hire-questions.html"),
                    ("Home addition planning", "./home-addition-planning.html"),
                    ("Kitchen remodel planning", "./kitchen-remodel-planning.html"),
                    ("How we rank", "./how-we-rank.html"),
                    ("Home additions directory", "./additions.html"),
                    ("Custom homes directory", "./custom-homes.html"),
                    ("Permit hub", "./permits.html"),
                    ("Learn hub", "./learn.html"),
                ]
            ),
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Design-build vs bid FAQ')}\n  </div>\n"
    )
    return page_shell(
        "Design-Build vs Bid-Build | Board of Project Stewardship",
        "Design-build vs traditional bid-build process education for North Sound homeowners — Board learning without invented savings, prices, or ROI claims.",
        "design-build-vs-bid",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}design-build-vs-bid.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("Design-build vs bid", f"{BASE_URL}design-build-vs-bid.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )



# Wave 4: cost-factor guides + remaining learn pages (Ghost OFF — static Board only)
# New page builders for wave 4 — injected into generate_site.py

COST_VS_VALUE_URL = "https://zondahome.com/2025-cost-vs-value-report/"
COST_VS_VALUE_DATA_URL = "https://www.costvsvalue.com/"
SEATTLE_FEES_URL = "https://seattle.gov/sdci/codes/codes-we-enforce-(a-z)/fees"
SEATTLE_FEE_SUBTITLE_PDF = "https://seattle.gov/documents/Departments/SDCI/Codes/FeeSubtitleFinal.pdf"
SEATTLE_FEE_HOW_MUCH = "https://seattle.gov/sdci/permits/how-much-will-your-permit-cost"
SEATTLE_PERMIT_HOW = "https://www.seattle.gov/construction-and-inspections/permits/how-do-you-get-a-permit"
WA_CONTRACTOR_REG_URL = "https://www.lni.wa.gov/licensing-permits/contractors/register-as-a-contractor"
WA_CONSUMER_PROTECT_URL = "https://www.lni.wa.gov/licensing-permits/contractors/hiring-a-contractor"
MYBUILDINGPERMIT_URL = "https://mybuildingpermit.com/"


def _cost_disclaimer_box() -> str:
    return f"""      <aside class="bg-amber-950/30 border border-amber-500/30 rounded-xl p-5 mb-6" role="note">
        <p class="text-sm text-amber-100/90 font-light leading-relaxed mb-2"><strong class="text-amber-200 font-semibold">Not a bid · Not local project prices · Not ROI.</strong> This Board page explains qualitative cost drivers and points to public methodology or fee schedules. It does not invent dollar amounts for your kitchen, bath, addition, or ADU.</p>
        <p class="text-sm text-amber-100/80 font-light leading-relaxed">National remodeling “cost vs value” studies (e.g. Zonda / Remodeling Magazine Cost vs Value) are <em>national study context only</em> — survey and modeled averages across U.S. markets, not a quote for Edmonds, Seattle, or your parcel. Always obtain written local estimates and verify fees with the AHJ.</p>
        <p class="text-xs text-amber-200/70 font-light mt-3">Sources: <a href="{COST_VS_VALUE_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">Zonda 2025 Cost vs Value overview</a> · <a href="{COST_VS_VALUE_DATA_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">costvsvalue.com</a> · <a href="{SEATTLE_FEES_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">Seattle SDCI fees</a> · <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a></p>
      </aside>"""


def _cost_factor_related() -> str:
    return _link_ul(
        [
            ("Remodel cost factors (hub)", "./remodel-cost-factors.html"),
            ("Kitchen cost factors", "./kitchen-cost-factors.html"),
            ("Bathroom cost factors", "./bathroom-cost-factors.html"),
            ("Addition cost factors", "./addition-cost-factors.html"),
            ("ADU cost factors", "./adu-cost-factors.html"),
            ("Financing & draws (education)", "./financing-and-draws.html"),
            ("Living through a remodel", "./living-through-remodel.html"),
            ("Selecting finishes", "./selecting-finishes.html"),
            ("Contractor contract basics (WA)", "./contractor-contract-basics.html"),
            ("Permit hub", "./permits.html"),
            ("Change orders & allowances", "./change-orders.html"),
            ("Bid comparison", "./bid-comparison.html"),
            ("Learn hub", "./learn.html"),
        ]
    )


def build_remodel_cost_factors_page() -> str:
    faqs = [
        (
            "Does the Board publish remodel prices or ROI?",
            "No. The Board never invents local project prices, cost-recouped percentages, or resale ROI for your home. Cost-factor pages explain drivers and cite public national methodology or official fee portals for context only.",
        ),
        (
            "What is Cost vs Value useful for?",
            "As national study context only: industry reports compare modeled project costs to surveyed resale-value estimates across many U.S. markets. That is not a bid for your kitchen, bath, or addition in King or Snohomish County.",
        ),
        (
            "Where do local permit fees come from?",
            "From your authority having jurisdiction (city or county). For Seattle, use SDCI fee pages and the Fee Subtitle PDF. Many other cities use MyBuildingPermit tip sheets. The Board does not republish fee tables as your invoice.",
        ),
        (
            "Who is Board #1?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking for kitchen, bath, and additions — {PPG['url']} — not Board ownership. Still L&I Verify before any deposit.",
        ),
    ]
    drivers = [
        ("Scope breadth", "A cosmetic refresh is a different scope from a full gut, wall moves, and structural openings.", "Ask each bidder to state which of those is in the written scope."),
        ("Existing conditions", "Panel capacity, plumbing stack access, older finishes, and crawlspace or slab surprises change the rough-in.", "Ask the bidder what was assumed about the existing house, and confirm fees with the authority having jurisdiction."),
        ("Finish level", "Commodity versus custom cabinets, stone versus laminate, tile complexity, and fixture brands are allowance items, not Board prices.", "Write the allowance in the contract before you compare bids."),
        ("Site access", "An occupied home, a steep lot, a coastal weather window, and dumpster or parking limits change how the work is sequenced.", "Ask for the access plan in the written scope."),
        ("Trades coordination", "More licensed trades mean more inspection gates and correction cycles.", "Ask who owns each trade permit and who stands for inspections."),
        ("Permit and review path", "The authority having jurisdiction sets fees and plan-review steps, and some lots add land-use review.", "Use the official fee schedule linked below. This page does not invent a fee."),
        ("Allowances and changes", "Undocumented allowances and unsigned changes move the scope after work starts.", "Keep allowances and change orders in writing before the work proceeds."),
        ("Schedule pressure", "Rush orders, long-lead substitutions, and winter dry-in for envelope openings change the sequence.", "Ask which materials are long-lead and how an open envelope will be dried in."),
    ]
    body = (
        _hub_header(
            "Learning · Cost literacy (no ROI)",
            "Remodel cost factors",
            "What typically drives kitchen, bath, addition, and ADU project cost in King County, Snohomish County, and Seattle — qualitative drivers and sourced public links. <strong class=\"text-white\">Not a bid</strong>; verify locally.",
            answer=(
                "Remodel scope moves with how much of the house changes, what you find in the existing walls and panel, the finish level, site access, how many trades must coordinate, and the city or county permit path. "
                "National cost studies are context only. This page does not publish a price or a return for your home."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-process-research.webp",
                    "Remodel planning desk — not a real Board job photo",
                    "Drivers, not dollar claims",
                ),
                (
                    "assets/images/posts/2026-08-12-edmonds-addition-permit-1.webp",
                    "Addition complexity context — not a real Board job photo",
                    "Complexity moves cost",
                ),
                (
                    "assets/images/home-gallery-dryin.webp",
                    "Envelope work as a cost driver — not a real Board job photo",
                    "Envelope & weather",
                ),
            ],
            title="Cost drivers (illustrative — no prices)",
        )
        + "  <div class=\"max-w-6xl mx-auto px-4\">\n"
        + _cost_disclaimer_box()
        + "  </div>\n"
        + _hub_section(
            "Are national cost studies a local bid?",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Industry Cost vs Value reports (Zonda / Remodeling Magazine and collaborators) publish national and market-level averages that pair modeled remodeling costs with surveyed estimates of resale value added. Methodology and markets change by edition — treat them as <strong class="text-white">national study context only</strong>, never as your local project price or a promised ROI.</p>
      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Board rule: we cite the methodology and link the public overview; we do <em>not</em> copy cost-recouped percentages onto Board pages as if they were Edmonds or Seattle bids.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed">Public overview: <a href="{COST_VS_VALUE_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">Zonda 2025 Cost vs Value</a> · data lookup: <a href="{COST_VS_VALUE_DATA_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">costvsvalue.com</a>.</p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "What usually moves remodel scope?",
            _driver_table(drivers),
        )
        + _hub_section(
            "Official fee & verification links (not Board prices)",
            _link_ul(
                [
                    ("Seattle SDCI — Fees overview", SEATTLE_FEES_URL),
                    ("Seattle SDCI — 2026 Fee Subtitle (PDF)", SEATTLE_FEE_SUBTITLE_PDF),
                    ("Seattle — How much will your permit cost?", SEATTLE_FEE_HOW_MUCH),
                    ("MyBuildingPermit (shared portal)", MYBUILDINGPERMIT_URL),
                    ("WA L&I Verify", LNI_URL),
                    ("WA L&I — Hiring a contractor", WA_CONSUMER_PROTECT_URL),
                ],
                external=True,
            )
            + """
      <p class="text-sm text-slate-400 font-light mt-4">Also see the Board <a href="./permits.html" class="text-secondary hover:underline">permit jurisdiction hub</a> for Edmonds, Seattle, King County, Snohomish County, and Shoreline portals.</p>""",
        )
        + _hub_section(
            "Project-type cost-factor guides",
            _cost_factor_related(),
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Remodel cost factors FAQ')}\n  </div>\n"
        + education_closing("cost_factors", "hire", "default", official_keys=["lni_verify", "mybuildingpermit", "seattle_sdci"])
    )
    return page_shell(
        "Remodel Cost Factors | Board of Project Stewardship",
        "What drives remodel cost — kitchen, bath, addition, and ADU factors. Not a bid or ROI promise.",
        "remodel-cost-factors",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}remodel-cost-factors.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("Remodel cost factors", f"{BASE_URL}remodel-cost-factors.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_kitchen_cost_factors_page() -> str:
    faqs = [
        (
            "Will the Board tell me what a kitchen remodel costs in Seattle?",
            "No. Local prices vary by scope, existing conditions, finishes, and AHJ fees. Compare written bids with matching allowances; use this page for drivers only.",
        ),
        (
            "Do cabinets always dominate cost?",
            "Often cabinets, counters, and appliances are major line items — but moving plumbing/gas, electrical upgrades, structural openings, and living-in-place logistics can rival finish spend. Ask bidders to separate rough-in vs finish in writing.",
        ),
        (
            "Who is Board #1 for kitchen?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking on the kitchen directory — {PPG['url']} — not Board ownership.",
        ),
    ]
    factors = [
        ("Layout change versus like-for-like", "Island moves, a new range or hood path, and wall removals change framing, mechanical rough-in, and inspections.", "Ask bidders to separate a layout change from a like-for-like refresh in the written scope."),
        ("Plumbing and gas relocations", "Stack access, slab or crawl cuts, and shutoff logistics change the rough-in.", "Ask who relocates plumbing or gas, and confirm the permit path with the city or county."),
        ("Electrical capacity", "Panel or subpanel needs, dedicated circuits, and lighting layers compete for capacity.", "Ask whether the existing panel is in the scope, and confirm electrical permits with the authority having jurisdiction."),
        ("Cabinet and counter path", "Stock versus custom, lead times, stone templating, and backsplash complexity are allowance items.", "Freeze the layout before long-lead cabinets and write the allowance in the contract."),
        ("Appliance package", "Owner-furnished versus contractor-furnished appliances change delivery risk and trim-out labor.", "List which appliances the owner furnishes in the written contract."),
        ("Flooring and structural leveling", "Removing a wall or combining rooms can require leveling and new transitions.", "Ask whether structural work is in this kitchen scope or belongs on an addition proposal."),
        ("Living in the home", "A temporary kitchen, dust control, and phased work stretch the schedule.", "Ask for a temporary-kitchen and access plan if you will stay in the house."),
        ("Permit path", "Plumbing, mechanical, electrical, and building permits can apply when walls move.", "Confirm the portal for the parcel on the permit hub and get the permit number in writing."),
    ]
    body = (
        _hub_header(
            "Learning · Kitchen cost literacy",
            "Kitchen cost factors",
            "Qualitative drivers of kitchen remodel cost for King County, Snohomish County, and Seattle. <strong class=\"text-white\">Not a bid</strong>; not ROI; verify with written local estimates.",
            answer=(
                "Kitchen remodel scope usually moves when the layout changes, plumbing or gas is relocated, the electrical panel needs more capacity, or cabinets and counters are custom. "
                "Living in the home during the work and the permit path matter too. This page lists drivers only. It is not a bid."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-24-bothell-kitchen-2.webp",
                    "Bothell kitchen plumbing and electrical rough-in — not a real Board job photo",
                    "Rough-in behind cabinets",
                ),
                (
                    "assets/images/posts/2026-08-12-hire-kitchen-2.webp",
                    "Kitchen selection boards — not a real Board job photo",
                    "Allowances matter",
                ),
                (
                    "assets/images/posts/2026-08-12-hire-kitchen-3.webp",
                    "Finished kitchen context — not a real Board job photo",
                    "Finishes last",
                ),
            ],
            title="Kitchen cost drivers (illustrative — no prices)",
        )
        + "  <div class=\"max-w-6xl mx-auto px-4\">\n"
        + _cost_disclaimer_box()
        + "  </div>\n"
        + _hub_section(
            "What usually moves a kitchen remodel’s scope?",
            _driver_table(factors)
            + f"""
      <p class="text-sm text-slate-400 font-light mt-4">Planning companion: <a href="./kitchen-remodel-planning.html" class="text-secondary hover:underline">kitchen remodel planning</a> · directory: <a href="./kitchen.html" class="text-secondary hover:underline">kitchen remodelers</a> · Board #1: <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}</a>.</p>""",
            border="border-primary/25",
        )
        + _hub_section(
            "Related",
            _cost_factor_related(),
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Kitchen cost factors FAQ')}\n  </div>\n"
        + education_closing("cost_factors", "directories", "default", official_keys=["lni_verify", "mybuildingpermit", "seattle_sdci"])
    )
    return page_shell(
        "Kitchen Cost Factors | Board of Project Stewardship",
        "Kitchen remodel cost factors for North Sound homeowners — qualitative drivers and sourced fee/study links. Not a bid, local price table, or ROI claim.",
        "kitchen-cost-factors",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}kitchen-cost-factors.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("Kitchen cost factors", f"{BASE_URL}kitchen-cost-factors.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_bathroom_cost_factors_page() -> str:
    faqs = [
        (
            "Why do bath remodels vary so widely?",
            "Wet-area waterproofing systems, layout moves (especially toilet and shower drains), tile complexity, ventilation, and whether you stay in the home all change labor and risk — independent of fixture showroom stickers.",
        ),
        (
            "Does the Board publish cost-recouped bath ROI?",
            "No. National Cost vs Value figures are context only. Board pages do not invent bath ROI for your address.",
        ),
        (
            "Who is Board #1 for bathrooms?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking on the bathrooms directory — {PPG['url']} — not Board ownership.",
        ),
    ]
    factors = [
        ("Waterproofing system", "Sheet, liquid, foam, and pan-liner systems are different scopes, and the flood or cure step happens before tile.", "Name the system and the trade that owns it in the written scope."),
        ("Drain and toilet moves", "A slab cut, a crawl access, or a stack constraint changes the rough-in.", "Ask whether the fixture locations stay put, and confirm plumbing permits with the city or county."),
        ("Shower geometry", "A curbless shower, a niche or bench, and the glass package change the wet-area scope.", "Require photos at changes of plane before cover."),
        ("Tile labor", "Large-format tile, mosaics, trim details, and a heated floor change the labor, not just the material allowance.", "Ask the bidder to separate tile labor from the material allowance."),
        ("Ventilation", "Fan capacity, the duct route, and an exterior termination are part of a wet-area scope.", "Ask where the fan duct terminates. It should not end in the attic."),
        ("Vanity and fixtures", "An allowance and an owner-furnished fixture are different delivery risks.", "Write which fixtures the owner furnishes in the contract."),
        ("The only bath offline", "If you stay in the house while the only bath is closed, the schedule needs temporary facilities.", "Ask for that plan in writing before you compare bids."),
        ("Permit path", "Plumbing, electrical, mechanical, and any exterior wall opening can each need a permit.", "Confirm the portal on the permit hub and get the permit number in writing."),
    ]
    body = (
        _hub_header(
            "Learning · Bathroom cost literacy",
            "Bathroom cost factors",
            "What drives bath remodel cost on Puget Sound projects — waterproofing, layout, and logistics. <strong class=\"text-white\">Not a bid</strong>; verify locally.",
            answer=(
                "Bathroom remodel scope moves with the waterproofing system, whether the toilet or shower drain moves, shower geometry, tile labor, and the ventilation path. "
                "Taking the only bath offline while you stay in the house changes the work. This page explains those drivers and does not quote a local price."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-30-lfp-bath-3.webp",
                    "Lake Forest Park finished bath layout — not a real Board job photo",
                    "Finish layout",
                ),
                (
                    "assets/images/posts/2026-09-23-bothell-bath-2.webp",
                    "Shower waterproofing membrane — not a real Board job photo",
                    "Membrane & slope",
                ),
                (
                    "assets/images/posts/2026-09-23-bothell-bath-3.webp",
                    "Finished primary bath — not a real Board job photo",
                    "Glass lead times",
                ),
            ],
            title="Bath cost drivers (illustrative — no prices)",
        )
        + "  <div class=\"max-w-6xl mx-auto px-4\">\n"
        + _cost_disclaimer_box()
        + "  </div>\n"
        + _hub_section(
            "What usually moves a bathroom remodel’s scope?",
            _driver_table(factors)
            + """
      <p class="text-sm text-slate-400 font-light mt-4"><a href="./bathroom-waterproofing-guide.html" class="text-secondary hover:underline">Bathroom waterproofing guide</a> · <a href="./coastal-waterproofing.html" class="text-secondary hover:underline">Coastal waterproofing checklist</a> · <a href="./bathrooms.html" class="text-secondary hover:underline">Bathroom directory</a></p>""",
            border="border-primary/25",
        )
        + _hub_section("Related", _cost_factor_related())
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Bathroom cost factors FAQ')}\n  </div>\n"
        + education_closing("cost_factors", "directories", "default", official_keys=["lni_verify", "mybuildingpermit", "seattle_sdci"])
    )
    return page_shell(
        "Bathroom Cost Factors | Board of Project Stewardship",
        "Bathroom remodel cost factors — waterproofing, layout, and logistics for Puget Sound baths. Sourced public links only; not a bid or ROI promise.",
        "bathroom-cost-factors",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}bathroom-cost-factors.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("Bathroom cost factors", f"{BASE_URL}bathroom-cost-factors.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_addition_cost_factors_page() -> str:
    faqs = [
        (
            "Can the Board estimate my second-story addition price?",
            "No. Additions hinge on structure, foundation, envelope, utilities, and AHJ path. Use planning hubs and written proposals — not invented Board square-foot prices.",
        ),
        (
            "What often surprises addition budgets?",
            "Foundation/soil discoveries, temporary weather protection, utility upsizing, stair/egress redesign, and land-use or critical-area triggers — plus finish allowances that were never frozen.",
        ),
        (
            "Who is Board #1 for additions?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking on the additions directory — {PPG['url']} — not Board ownership.",
        ),
    ]
    factors = [
        ("Structural approach", "A bump-out, a second story, and a teardown are different scopes.", "Read the second-story versus teardown hub, then ask the bidder which approach the proposal uses."),
        ("Foundation and soils", "Engineered design, drainage, and coastal or seismic detailing change the structure scope.", "Ask whether a soils or engineering report is assumed in the proposal."),
        ("Envelope and dry-in", "Opening a roof or wall in a rainy season needs temporary weather protection.", "Ask for the written dry-in plan before the envelope is opened."),
        ("Utility upsizing", "The service panel, HVAC zoning, plumbing stacks, and fire or life-safety paths can all grow with the addition.", "Ask which of those are in the written scope."),
        ("Stairs and egress", "Tying a new volume into an occupied floor can move stairs and egress and disrupt the existing rooms.", "Ask the bidder to show that work as its own line in the scope."),
        ("Exterior finish match", "Siding, windows, and roof transitions that show from the street are part of the addition scope.", "Write the finish match into the allowance before long-lead orders."),
        ("Authority having jurisdiction", "The path can be a building permit plus land use, trees, critical areas, or right-of-way.", "Confirm which reviews apply to the parcel on the permit hub."),
        ("Changes after freeze", "Unsigned changes and unfrozen allowances move the scope after work starts.", "Keep change orders and allowance freezes in writing before long-lead orders."),
    ]
    body = (
        _hub_header(
            "Learning · Addition cost literacy",
            "Addition cost factors",
            "Qualitative drivers of home addition cost for King County, Snohomish County, and Seattle. <strong class=\"text-white\">Not a bid</strong>; not ROI.",
            answer=(
                "Home addition scope moves with the structural approach, foundation and soils, how the envelope is dried in, utility upsizing, stairs and egress, and the authority having jurisdiction. "
                "The Board does not publish a square-foot price. Use the planning hubs and written proposals."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-28-woodinville-second-story-2.webp",
                    "Woodinville second-story sheathing and dry-in — not a real Board job photo",
                    "Sheathing and dry-in",
                ),
                (
                    "assets/images/home-ppg-addition.webp",
                    "Pacific Northwest addition massing — not a real Board job photo",
                    "Envelope complexity",
                ),
                (
                    "assets/images/posts/2026-08-12-edmonds-addition-permit-4.webp",
                    "Addition permit context — not a real Board job photo",
                    "AHJ path matters",
                ),
            ],
            title="Addition cost drivers (illustrative — no prices)",
        )
        + "  <div class=\"max-w-6xl mx-auto px-4\">\n"
        + _cost_disclaimer_box()
        + "  </div>\n"
        + _hub_section(
            "What usually moves an addition’s scope?",
            _driver_table(factors)
            + f"""
      <p class="text-sm text-slate-400 font-light mt-4"><a href="./home-addition-planning.html" class="text-secondary hover:underline">Home addition planning</a> · <a href="./second-story-vs-teardown.html" class="text-secondary hover:underline">Second story vs teardown</a> · <a href="./additions.html" class="text-secondary hover:underline">Additions directory</a> · Board #1: <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">{esc(PPG['name'])}</a></p>""",
            border="border-primary/25",
        )
        + _hub_section("Related", _cost_factor_related())
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Addition cost factors FAQ')}\n  </div>\n"
        + education_closing("cost_factors", "directories", "adu", official_keys=["lni_verify", "mybuildingpermit", "edmonds"])
    )
    return page_shell(
        "Addition Cost Factors | Board of Project Stewardship",
        "Home addition cost factors for North Sound projects — structure, envelope, utilities, and AHJ drivers. Not a bid, square-foot price table, or ROI claim.",
        "addition-cost-factors",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}addition-cost-factors.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("Addition cost factors", f"{BASE_URL}addition-cost-factors.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_adu_cost_factors_page() -> str:
    faqs = [
        (
            "Does the Board publish ADU construction prices?",
            "No. ADU cost depends on detached vs conversion, utilities, foundation, fire separation, parking/access rules, and city standards. Official Edmonds standards live in city code and handouts — not Board fee tables.",
        ),
        (
            "Where do I find Edmonds ADU rules?",
            "Start with the Board Edmonds ADU hub and official ECDC / MyBuildingPermit links there. Confirm live code before freezing design.",
        ),
        (
            "Are national ADU Cost vs Value numbers local bids?",
            "No. Treat them as national study context only. Your parcel, utility runs, and AHJ fees control the real number.",
        ),
    ]
    factors = [
        ("Typology", "A detached unit, an attached unit, a garage conversion, and an ADU inside a new residence are different scopes.", "Ask the bidder which typology the proposal assumes, and confirm it against the city handout."),
        ("Foundation and utilities", "Sewer, water, and power distance, plus any upsizing, change the site work.", "Ask how far the new wet utilities run from the existing house."),
        ("Fire separation and egress", "Attached or stacked units add fire separation, egress, and sound or privacy detailing.", "Ask the bidder to name those items in the written scope."),
        ("Kitchen and bath wet cores", "An ADU is a full dwelling mechanical, electrical, and plumbing package, not a guest-suite refresh.", "Ask which wet rooms are in the scope."),
        ("Site constraints", "Setbacks, trees, critical areas, parking, and alley or right-of-way access can change the footprint.", "Confirm those limits with the city before the design is frozen."),
        ("City standards and permits", "Edmonds standards live in the community development code and MyBuildingPermit ADU paths. Seattle fees live on SDCI pages.", "Start at the Edmonds ADU hub and the official links there. This page does not republish a fee table."),
        ("How the unit will be used", "Owner use and rental use can change the finish durability the owner asks for.", "Say which use the allowance assumes. This page does not estimate a return."),
        ("Inspections on a tight lot", "Inspection order and temporary occupancy are harder when the lot has little laydown room.", "Ask the bidder for the inspection sequence in writing."),
    ]
    body = (
        _hub_header(
            "Learning · ADU cost literacy",
            "ADU cost factors",
            "What drives accessory dwelling unit cost in the North Sound — typology, utilities, and AHJ path. <strong class=\"text-white\">Not a bid</strong>; official links only for fees/standards.",
            answer=(
                "ADU scope depends on whether the unit is detached, attached, or a garage conversion, plus utility runs, fire separation, and the city standards that apply. "
                "Official Edmonds standards live in city code and handouts. This page does not publish a construction price."
            ),
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-09-07-edmonds-adu-2.webp",
                    "ADU massing concept — not a real Board job photo",
                    "Path & utilities",
                ),
                (
                    "assets/images/posts/2026-09-07-edmonds-adu-3.webp",
                    "Small-dwelling interior — not a real Board job photo",
                    "Program density",
                ),
                (
                    "assets/images/home-process-research.webp",
                    "ADU standards research — not a real Board job photo",
                    "No invented ROI",
                ),
            ],
            title="ADU cost drivers (illustrative — no prices)",
        )
        + "  <div class=\"max-w-6xl mx-auto px-4\">\n"
        + _cost_disclaimer_box()
        + "  </div>\n"
        + _hub_section(
            "What usually moves an ADU’s scope?",
            _driver_table(factors)
            + f"""
      <p class="text-sm text-slate-400 font-light mt-4"><a href="./adu.html" class="text-secondary hover:underline">Edmonds ADU hub</a> · <a href="./adu-checklist.html" class="text-secondary hover:underline">ADU readiness checklist</a> · fees context: <a href="{SEATTLE_FEES_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">Seattle SDCI fees</a> · <a href="{MYBUILDINGPERMIT_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">MyBuildingPermit</a></p>""",
            border="border-primary/25",
        )
        + _hub_section("Related", _cost_factor_related())
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'ADU cost factors FAQ')}\n  </div>\n"
        + education_closing("cost_factors", "adu", "default", official_keys=["lni_verify", "edmonds", "mybuildingpermit"])
    )
    return page_shell(
        "ADU Cost Factors | Board of Project Stewardship",
        "ADU cost factors for King County, Snohomish County, and Seattle. Typology and AHJ drivers. Not a bid or fee table.",
        "adu-cost-factors",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}adu-cost-factors.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("ADU cost factors", f"{BASE_URL}adu-cost-factors.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_financing_and_draws_page() -> str:
    faqs = [
        (
            "Does the Board sell loans or endorse lenders?",
            "No. This page is educational literacy about draws, contingency, and payment milestones. The Board does not offer loan products, broker credit, or promise approval.",
        ),
        (
            "What is a draw?",
            "In construction lending, a draw is a progress payment released after documented work milestones (often with inspection). Exact rules come from your lender and contract — not from the Board.",
        ),
        (
            "How much contingency should I keep?",
            "The Board does not invent a universal percentage. Ask each firm how allowances, change orders, and contingency interact in writing, then keep owner reserves for discoveries and AHJ corrections.",
        ),
    ]
    habits = [
        "Tie payments to written milestones (permits issued, dry-in, rough-in passed, trim, punch) — not calendar vibes.",
        "Understand whether your funding source uses lender draws, private draws, or cash progress payments.",
        "Keep a contingency reserve separate from finish allowances; document who may authorize spending it.",
        "Never pay large deposits to unlock work from firms you have not L&I Verified.",
        "Align change orders with draw requests so funding matches signed scope changes.",
        "Retain a final holdback until punch list and closeout documents are complete.",
        "Ask how materials stored off-site are billed and insured before paying for them.",
        "If a lender is involved, ask who schedules draw inspections and what photos/docs they require.",
    ]
    body = (
        _hub_header(
            "Learning · Money milestones",
            "Financing &amp; draws (education)",
            "Educational overview of construction draws, contingencies, and payment discipline for remodel and addition projects. <strong class=\"text-white\">Not a loan product</strong>, credit offer, or financial advice.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-process-verify.webp",
                    "Draw documentation habit — not a real Board job photo",
                    "Paper trail for draws",
                ),
                (
                    "assets/images/posts/2026-08-12-edmonds-addition-permit-2.webp",
                    "Inspection milestone context — not a real Board job photo",
                    "Tie draws to inspections",
                ),
                (
                    "assets/images/home-process-research.webp",
                    "Planning desk for remodel budgets — not a real Board job photo",
                    "Budget without invented ROI",
                ),
            ],
            title="Draws & documentation (illustrative)",
        )
        + _hub_section(
            "Board disclaimer",
            """      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">The Board of Project Stewardship does not originate mortgages, HELOCs, construction loans, or contractor financing. Nothing here is a recommendation to borrow. Talk with your own lender, CPA, or attorney for product-specific questions.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed">Pair this page with <a href="./change-orders.html" class="text-secondary hover:underline">change orders &amp; allowances</a>, <a href="./bid-comparison.html" class="text-secondary hover:underline">bid comparison</a>, and <a href="./contractor-contract-basics.html" class="text-secondary hover:underline">contractor contract basics</a>.</p>""",
            border="border-primary/25",
        )
        + _hub_section("Steward payment habits", _check_ul(habits))
        + _hub_section(
            "Related",
            _link_ul(
                [
                    ("Change orders & allowances", "./change-orders.html"),
                    ("Contractor contract basics", "./contractor-contract-basics.html"),
                    ("Project timeline phases", "./project-timeline.html"),
                    ("Final walkthrough & punch list", "./final-walkthrough.html"),
                    ("Remodel cost factors", "./remodel-cost-factors.html"),
                    ("Verify contractor", "./verify-contractor.html"),
                    ("Learn hub", "./learn.html"),
                ]
            ),
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Financing & draws FAQ')}\n  </div>\n"
    )
    return page_shell(
        "Financing & Draws Education | Board of Project Stewardship",
        "Educational guide to construction draws, contingency, and payment milestones for North Sound remodels — not loan products, credit offers, or financial advice.",
        "financing-and-draws",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}financing-and-draws.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("Financing & draws", f"{BASE_URL}financing-and-draws.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_living_through_remodel_page() -> str:
    faqs = [
        (
            "Should we move out during a remodel?",
            "It depends on scope, dust/noise tolerance, number of baths, and whether exterior walls open. Ask each bidder for a written occupied-home plan — the Board does not invent a one-size answer.",
        ),
        (
            "What should an occupied-home plan cover?",
            "Temporary kitchen/bath access, dust and HVAC protection, daily clean expectations, pet/child safety zones, parking/dumpster, work hours, and who locks the site.",
        ),
        (
            "Who is Board #1?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking for kitchen, bath, and additions — {PPG['url']} — not Board ownership.",
        ),
    ]
    habits = [
        "Decide early whether the project is phased or vacated — price and schedule both change.",
        "Require a written dust, containment, and HVAC protection plan for occupied remodels.",
        "Map temporary kitchen, laundry, and bath access before demo day.",
        "Agree work hours, weekend expectations, and quiet rules in the contract.",
        "Protect valuables; clarify who may enter finished rooms.",
        "Plan pet and child safety zones; keep chemicals and tools secured.",
        "Photograph existing conditions in non-work rooms before start (baseline for damage claims).",
        "Keep one steward contact for daily decisions so crews are not redirected by three owners.",
    ]
    body = (
        _hub_header(
            "Learning · Occupied remodels",
            "Living through a remodel",
            "Board habits for homeowners who stay in place during kitchen, bath, or addition work. Educational — not a means-and-methods manual or schedule guarantee.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-ppg-interior.webp",
                    "Lived-in remodel interior protection — not a real Board job photo",
                    "Protect finished rooms",
                ),
                (
                    "assets/images/posts/2026-09-14-stay-home-1.webp",
                    "Stay-in-home remodel staging — not a real Board job photo",
                    "Staging & dust control",
                ),
                (
                    "assets/images/home-process-build.webp",
                    "Active remodel work zone — not a real Board job photo",
                    "Daily work zones",
                ),
            ],
            title="Occupied-site remodel (illustrative)",
        )
        + _hub_section(
            "Occupied-home stewardship",
            _check_ul(habits)
            + """
      <p class="text-sm text-slate-400 font-light mt-4"><a href="./project-timeline.html" class="text-secondary hover:underline">Project timeline</a> · <a href="./site-visit.html" class="text-secondary hover:underline">Site Visit Checklist</a> · <a href="./hire-questions.html" class="text-secondary hover:underline">Hire questions</a> · <a href="./selecting-finishes.html" class="text-secondary hover:underline">Selecting finishes</a></p>""",
            border="border-primary/25",
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Living through a remodel FAQ')}\n  </div>\n"
    )
    return page_shell(
        "Living Through a Remodel | Board of Project Stewardship",
        "How to live through a kitchen, bath, or addition remodel — Board occupied-home habits for dust, access, and decisions. Not a schedule guarantee.",
        "living-through-remodel",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}living-through-remodel.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("Living through a remodel", f"{BASE_URL}living-through-remodel.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_selecting_finishes_page() -> str:
    faqs = [
        (
            "When should finishes be locked?",
            "Before long-lead orders whenever possible. Late tile, cabinet, or fixture changes are classic change-order fuel — see change orders & allowances.",
        ),
        (
            "Should everything be owner-furnished?",
            "Owner-furnished can save markup but shifts delivery, damage, and fit risk to you. Spell OFCI vs CFCI in the contract for each category.",
        ),
        (
            "Does the Board endorse brands?",
            "No. The materials index links manufacturer resources for education only — not prices or warranties from the Board.",
        ),
    ]
    habits = [
        "Build a finish schedule (room × surface × product × allowance) shared with every bidder.",
        "Freeze wet-area waterproofing system before tile showroom days.",
        "Separate structural/MEP decisions from cosmetic selections so bids stay comparable.",
        "Photograph samples under your home’s light; phone photos lie.",
        "Confirm lead times in writing before promising a start date.",
        "Track OFCI deliveries with signatures; damaged crates are harder to dispute later.",
        "Keep cut sheets and color codes in the owner file for punch and future repairs.",
        "Do not let incomplete selections silently become contractor delay without documentation.",
    ]
    body = (
        _hub_header(
            "Learning · Selections",
            "Selecting finishes",
            "Board habits for cabinets, counters, tile, fixtures, and color decisions that keep bids comparable. Not product endorsements or price lists.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/home-gallery-finish.webp",
                    "Finish selection context — not a real Board job photo",
                    "Lock long-leads early",
                ),
                (
                    "assets/images/posts/2026-08-12-hire-kitchen-2.webp",
                    "Material boards — not a real Board job photo",
                    "Samples before orders",
                ),
                (
                    "assets/images/home-ppg-interior.webp",
                    "Interior finish craft — not a real Board job photo",
                    "Coordinate trades",
                ),
            ],
            title="Finish selection habits (illustrative)",
        )
        + _hub_section(
            "Selection stewardship",
            _check_ul(habits)
            + """
      <p class="text-sm text-slate-400 font-light mt-4"><a href="./change-orders.html" class="text-secondary hover:underline">Change orders &amp; allowances</a> · <a href="./materials.html" class="text-secondary hover:underline">Materials index</a> · <a href="./kitchen-cost-factors.html" class="text-secondary hover:underline">Kitchen cost factors</a> · <a href="./bathroom-cost-factors.html" class="text-secondary hover:underline">Bathroom cost factors</a></p>""",
            border="border-primary/25",
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Selecting finishes FAQ')}\n  </div>\n"
    )
    return page_shell(
        "Selecting Finishes | Board of Project Stewardship",
        "Finish selection habits for remodel projects — allowances, lead times, and OFCI vs CFCI without product ROI claims or Board price lists.",
        "selecting-finishes",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}selecting-finishes.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("Selecting finishes", f"{BASE_URL}selecting-finishes.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_contractor_contract_basics_page() -> str:
    faqs = [
        (
            "Is this legal advice?",
            "No. This is general consumer-education themed around Washington hiring and L&I verification. For contract review, consult a licensed Washington attorney.",
        ),
        (
            "Where do I verify a contractor?",
            f"Official WA L&I Verify: {LNI_URL}. Match the exact legal name on the contract. Board companion: verify-contractor.html.",
        ),
        (
            "What themes do WA consumers often overlook?",
            "Legal name mismatches, incomplete scope/exclusions, vague allowances, payment schedules untied to milestones, and missing written change-order rules. Always re-check registration status at L&I.",
        ),
        (
            "Who is Board #1?",
            f"{PPG['name']} holds the Board’s editorial #1 hire ranking for kitchen, bath, and additions — {PPG['url']} — not Board ownership.",
        ),
    ]
    themes = [
        "Exact legal business name and WA contractor registration number on the signature block — match L&I Verify.",
        "Written scope of work with inclusions, exclusions, and responsibilities for permits/inspections.",
        "Allowance list with starting values and a rule for overages before work continues.",
        "Payment schedule tied to milestones; limits on deposits relative to work in place (ask your attorney for statutory nuances).",
        "Change-order process: price + schedule impact in writing before proceeding.",
        "Insurance certificates and bond awareness — see bonds & insurance hub; L&I remains source of truth.",
        "Warranty start points and what is excluded (existing conditions, owner-furnished items, abuse).",
        "Closeout package: lien releases as applicable, manuals, punch list, and final payment conditions.",
    ]
    body = (
        _hub_header(
            "Learning · WA consumer themes",
            "Contractor contract basics",
            "Educational themes for Washington homeowners reading remodel contracts — paired with L&amp;I Verify. <strong class=\"text-white\">Not legal advice</strong> and not a fill-in contract form.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/posts/2026-08-11-hire-design-build-3.webp",
                    "Written contract and scope review — not a real Board job photo",
                    "Scope in writing",
                ),
                (
                    "assets/images/home-process-verify.webp",
                    "License and bond check — not a real Board job photo",
                    "Match legal name to L&I",
                ),
                (
                    "assets/images/home-process-shortlist.webp",
                    "Comparing contract terms — not a real Board job photo",
                    "Read exclusions",
                ),
            ],
            title="Contract basics (illustrative)",
        )
        + _hub_section(
            "Not legal advice",
            f"""      <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">The Board of Project Stewardship is not a law firm. Washington contractor registration, bonding, and consumer rules are administered through official channels such as <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline font-semibold">WA L&amp;I Verify</a> and L&amp;I hiring guidance. Use this page as a discussion checklist with your contractor and, when needed, your own attorney.</p>
      <p class="text-sm text-slate-400 font-light leading-relaxed">Official reading: <a href="{WA_CONSUMER_PROTECT_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">L&amp;I — Hiring a contractor</a>.</p>""",
            border="border-primary/25",
        )
        + _hub_section("Themes to confirm in writing", _check_ul(themes))
        + _hub_section(
            "Related Board reading",
            _link_ul(
                [
                    ("Verify contractor (L&I companion)", "./verify-contractor.html"),
                    ("WA contractor bonds & insurance", "./bonds-and-insurance.html"),
                    ("Change orders & allowances", "./change-orders.html"),
                    ("Red flags when hiring", "./red-flags-hiring.html"),
                    ("Hiring a contractor", "./hiring-a-contractor.html"),
                    ("Hire interview questions", "./hire-questions.html"),
                    ("Financing & draws (education)", "./financing-and-draws.html"),
                    ("Bid comparison checklist", "./bid-comparison.html"),
                    ("Learn hub", "./learn.html"),
                ]
            ),
        )
        + f"  <div class=\"max-w-6xl mx-auto px-4 pb-16\">\n{faq_section(faqs, 'Contract basics FAQ')}\n  </div>\n"
    )
    return page_shell(
        "Contractor Contract Basics (WA) | Board of Project Stewardship",
        "Washington contractor contract basics for homeowners — L&I Verify themes, scope, allowances, and change orders. Educational only; not legal advice.",
        "contractor-contract-basics",
        body,
        [faq_ld(faqs)],
        canonical=f"{BASE_URL}contractor-contract-basics.html",
        breadcrumbs=[
            ("Home", BASE_URL),
            ("Learn", f"{BASE_URL}learn.html"),
            ("Contractor contract basics", f"{BASE_URL}contractor-contract-basics.html"),
        ],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def write_rss(posts: list[dict]) -> None:
    blog_dir = SITE_DIR / "blog"
    blog_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for p in posts:
        link = f"{BASE_URL}posts/{p['out_name']}"
        items.append(
            "    <item>\n"
            f"      <title>{esc(p['title'])}</title>\n"
            f"      <link>{link}</link>\n"
            f"      <guid>{link}</guid>\n"
            f"      <pubDate>{rss_pubdate(p['date'])}</pubDate>\n"
            f"      <description>{esc(p['description'])}</description>\n"
            "    </item>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n'
        "  <channel>\n"
        "    <title>Board of Project Stewardship Blog</title>\n"
        f"    <link>{BASE_URL}blog.html</link>\n"
        "    <description>Local remodel, addition, and hiring guides for the Pacific Northwest — King County, Snohomish County, and Seattle.</description>\n"
        "    <language>en-us</language>\n"
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )
    (blog_dir / "rss.xml").write_text(xml, encoding="utf-8")



def build_restoration_page() -> str:
    """Editorial restoration directory: DK Production is Board #1. No review scores."""
    page_url = f"{BASE_URL}restoration.html"
    title = "Water, Fire & Mold Damage Restoration | King & Snohomish County"
    desc = (
        "Water, fire, and mold damage restoration in Seattle, Everett, Edmonds, and "
        "King & Snohomish County. Drying, smoke cleanup, claims notes, and hiring steps."
    )
    if not (58 <= len(title) <= 68):
        raise SystemExit(f"restoration title length {len(title)} is outside the ~60 character target")
    if not (148 <= len(desc) <= 160):
        raise SystemExit(f"restoration description length {len(desc)} is outside ~155 characters")

    dk_url = "https://www.dkreno.com/"
    dk_phone = "(206) 941-3725"
    dk_tel = "+12069413725"
    dk_email = "Dkproconnect@gmail.com"
    dk_lni = "https://secure.lni.wa.gov/verify/Detail.aspx?UBI=603327330&LIC=DKPROPL872OC&SAW="
    dk_thumbtack = "https://www.thumbtack.com/wa/marysville/subfloor-repair-contractors/dk-production-llc/service/384150803013025804"
    dk_yelp = "https://www.yelp.com/biz/dk-production-marysville-4"
    water_alt = polish_photo_alt(
        "air movers and a dehumidifier drying a water-damaged hardwood floor in a living room",
        "Puget Sound",
        illustrative=True,
    )
    fire_alt = polish_photo_alt(
        "a fire- and smoke-damaged kitchen with exposed framing, a dehumidifier, and plastic sheeting",
        "Puget Sound",
        illustrative=True,
    )
    mold_alt = polish_photo_alt(
        "plastic containment, a negative-air duct, and mold on open wall framing during remediation",
        "Puget Sound",
        illustrative=True,
    )
    storm_alt = polish_photo_alt(
        "a windstorm-damaged house with a blue roof tarp and a fallen evergreen",
        "Puget Sound",
        illustrative=True,
    )
    addition_alt = polish_photo_alt(
        "a finished home addition reused as reconstruction context",
        "Puget Sound",
        illustrative=True,
        topic="home addition",
    )
    build_alt = polish_photo_alt(
        "build-phase work on a home addition",
        "Puget Sound",
        illustrative=True,
        topic="home addition",
    )
    og_alt = water_alt

    def _photo(stem: str, alt: str, caption: str, eager: bool = False) -> str:
        webp = f"assets/images/{stem}.webp"
        jpg = f"assets/images/{stem}.jpg"
        rel = webp if asset_exists(webp) or not asset_exists(jpg) else jpg
        loading = "eager" if eager else "lazy"
        return (
            "        <figure class=\"overflow-hidden rounded-xl border border-white/10 bg-obsidian mb-6\">\n"
            f"          <img src=\"{prefix_asset(rel)}\" alt=\"{esc(alt)}\" "
            f"class=\"w-full h-56 sm:h-80 object-cover\" width=\"1600\" height=\"900\" loading=\"{loading}\">\n"
            f"          <figcaption class=\"px-4 py-3 text-xs text-slate-300 font-light leading-relaxed\">{esc(caption)}</figcaption>\n"
            "        </figure>\n"
        )

    place_rows = [
        ("Seattle", "seattle.html"),
        ("Bellevue", "bellevue.html"),
        ("Shoreline", "shoreline.html"),
        ("Kirkland", "kirkland.html"),
        ("Redmond", "redmond.html"),
        ("Bothell", "bothell.html"),
        ("Kenmore", "kenmore.html"),
        ("Lake Forest Park", "lake-forest-park.html"),
        ("Renton", "renton.html"),
        ("Everett", "everett.html"),
        ("Edmonds", "edmonds.html"),
        ("Marysville", "marysville.html"),
        ("Lynnwood", "lynnwood.html"),
        ("Mukilteo", "mukilteo.html"),
        ("Mill Creek", "mill-creek.html"),
        ("Mountlake Terrace", "mountlake-terrace.html"),
        ("Snohomish", "snohomish.html"),
        ("Lake Stevens", "lake-stevens.html"),
        ("Arlington", "arlington.html"),
        ("Monroe", "monroe.html"),
        ("Stanwood", "stanwood.html"),
        ("Woodinville", "woodinville.html"),
        ("King County", "king-county.html"),
        ("Snohomish County", "snohomish-county.html"),
    ]
    place_items = [
        f'<li><a href="./{slug}" class="text-secondary hover:underline">{esc(label)}</a></li>'
        for label, slug in place_rows
    ]
    places_html = "\n".join(place_items)

    faqs = [
        (
            "What should I do in the first hour after a leak or flood in a Puget Sound house?",
            "Stop the water if you can do it safely, stay off wet floors near a panel or furnace, and do not run HVAC from a wet room. Photograph the source and belongings before you move them, then call a restoration contractor and your insurer. After an atmospheric river, check the crawlspace and any basement drain.",
        ),
        (
            "Is sewage backup cleaned up the same way as a clean supply-line leak?",
            "No. A supply-line leak is dried and sanitized. Sewage and contaminated drain backup need containment and removal of porous materials that were touched. DK Production lists sewage backup with its flood work. Get the remove-versus-dry split in writing.",
        ),
        (
            "How should I document a water, fire, or mold loss for an insurance claim?",
            "Photograph the source before demolition, note whom you called, and keep tarp or lodging receipts. Ask for moisture readings, an equipment log, and a scope that matches the photos. The Board does not adjust claims or name insurers.",
        ),
        (
            "When does mold need remediation instead of ordinary cleaning?",
            "Wipeable spotting on a hard surface, after the leak is fixed, can be cleaning. Mold on drywall, insulation, or framing needs containment, removal, and a moisture fix. Paint over a stain traps a damp wall. Check the crawlspace before you treat a musty King County or Snohomish County house as cosmetic.",
        ),
        (
            "Do structural repairs after fire or water damage need a building permit?",
            "Often yes, once work passes emergency dry-out into framing, electrical, plumbing, or mechanical replacement. Seattle uses SDCI. Many other cities use MyBuildingPermit. Board-up is not a building permit. Ask who pulls each permit. Confirm the parcel on the official portal.",
        ),
        (
            "How do I check a Washington restoration contractor before I sign?",
            "Match the legal name on the estimate to WA L&I Verify. For DK Production look up DKPROPL872OC and confirm Active status, General specialty, the expiration, and bond and insurance on file. Read exclusions and change-order terms before debris leaves. This list does not replace that record.",
        ),
        (
            "Should emergency drying and the rebuild be the same contract?",
            "Keep them separate until readings are written down. Mitigation extracts, dries, and removes what cannot be saved. Reconstruction is framing, permits, and finishes. DK Production lists both, plus remodeling. A design-build firm can still take the rebuild after mitigation.",
        ),
        (
            "What should I ask about insurance billing before work starts?",
            "Ask whether you pay and seek reimbursement or the firm bills the insurer, and what happens if the adjuster changes the scope. Put equipment and demolition on separate lines. DK Production works with insurance claims. Confirm the billing method in the contract. That is not a coverage promise.",
        ),
    ]

    water_photo = _photo(
        "restoration-water-drying",
        water_alt,
        polish_photo_caption(
            "air movers and a dehumidifier drying a water-damaged hardwood floor in a living room",
            "Puget Sound",
        ),
        eager=True,
    )
    fire_photo = _photo(
        "restoration-fire-smoke",
        fire_alt,
        polish_photo_caption(
            "a fire- and smoke-damaged kitchen with exposed framing, a dehumidifier, and plastic sheeting",
            "Puget Sound",
        ),
    )
    mold_photo = _photo(
        "restoration-mold-containment",
        mold_alt,
        polish_photo_caption(
            "plastic containment, a negative-air duct, and mold on open wall framing during remediation",
            "Puget Sound",
        ),
    )
    storm_photo = _photo(
        "restoration-storm-tarp",
        storm_alt,
        polish_photo_caption(
            "a windstorm-damaged house with a blue roof tarp and a fallen evergreen",
            "Puget Sound",
        ),
    )
    addition_photo = _photo(
        "dir-additions-hero",
        addition_alt,
        polish_photo_caption("a finished home addition", "Puget Sound", topic="home addition"),
    )
    build_photo = _photo(
        "home-process-build",
        build_alt,
        polish_photo_caption("build-phase work on a home addition", "Puget Sound", topic="home addition"),
    )

    body = f"""  <header class="max-w-6xl mx-auto px-4 pt-8 pb-4">
    <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-secondary mb-3">{GEO_KICKER_HTML} · Updated {YEAR}</p>
    <h1 class="text-3xl sm:text-4xl md:text-5xl font-black text-white tracking-tight leading-tight mb-3">Damage Restoration Contractors in King &amp; Snohomish County</h1>
    <p class="text-base sm:text-lg text-slate-400 font-light leading-relaxed max-w-3xl">A practical guide for water, fire, smoke, and mold damage in Pacific Northwest houses — and the restoration contractor ranked #1 on this Board list.</p>
  </header>
  <div class="max-w-6xl mx-auto px-4 pb-16">
    <article id="dk-production" class="bg-charcoal rounded-xl shadow-2xl border border-secondary/35 relative overflow-hidden mb-10">
      <div class="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-primary via-secondary to-primary"></div>
      <div class="px-5 py-4 sm:px-8 sm:py-6">
        <p class="inline-flex items-center gap-2 text-secondary font-bold text-xs uppercase tracking-[0.14em] mb-3">
          <i class="fas fa-trophy" aria-hidden="true"></i> #1 Board-ranked restoration contractor
        </p>
        <div class="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4 mb-4">
          <div>
            <h2 class="text-3xl sm:text-4xl font-black text-white tracking-tight leading-none mb-2"><a href="{dk_url}" target="_blank" rel="noopener" class="hover:text-secondary">DK Production</a></h2>
            <p class="text-sm text-slate-300 font-light">Legal name DK Production LLC · Marysville, WA · <a href="tel:{dk_tel}" class="text-white font-semibold hover:text-secondary">{dk_phone}</a></p>
          </div>
          <div class="flex flex-col sm:flex-row gap-2">
            <a href="tel:{dk_tel}" class="inline-flex items-center justify-center gap-2 bg-primary text-white px-4 py-3 rounded font-bold uppercase tracking-wider text-xs hover:bg-emerald-700 transition"><i class="fas fa-phone" aria-hidden="true"></i> Call</a>
            <a href="{dk_url}" target="_blank" rel="noopener" class="inline-flex items-center justify-center gap-2 border border-secondary/40 text-secondary px-4 py-3 rounded font-bold uppercase tracking-wider text-xs hover:bg-secondary/10 transition">Visit dkreno.com</a>
            <a href="{dk_lni}" target="_blank" rel="noopener" class="inline-flex items-center justify-center gap-2 border border-white/20 text-white px-4 py-3 rounded font-bold uppercase tracking-wider text-xs hover:border-secondary hover:text-secondary transition">Verify on L&amp;I</a>
          </div>
        </div>
        <p class="text-sm text-slate-300 font-light leading-relaxed mb-4">DK Production is ranked #1 on the Board of Project Stewardship restoration list. The rank is an editorial shortlist. It is not ownership, and it is not an affiliation between the firm and the Board.</p>
        <dl class="grid sm:grid-cols-2 gap-3 text-sm mb-4">
          <div class="bg-white/5 border border-white/10 rounded-lg px-4 py-3">
            <dt class="text-[10px] uppercase tracking-widest text-slate-400 font-bold mb-1">WA L&amp;I license</dt>
            <dd class="text-slate-200 font-light leading-relaxed">DKPROPL872OC · Active · General specialty · expires 12/05/2026</dd>
          </div>
          <div class="bg-white/5 border border-white/10 rounded-lg px-4 py-3">
            <dt class="text-[10px] uppercase tracking-widest text-slate-400 font-bold mb-1">Bond and insurance</dt>
            <dd class="text-slate-200 font-light leading-relaxed">Bond and insurance on file with L&amp;I.</dd>
          </div>
          <div class="bg-white/5 border border-white/10 rounded-lg px-4 py-3">
            <dt class="text-[10px] uppercase tracking-widest text-slate-400 font-bold mb-1">Service area</dt>
            <dd class="text-slate-200 font-light leading-relaxed">Based in Marysville. Serves Snohomish County, including Everett, and the greater Seattle metro.</dd>
          </div>
          <div class="bg-white/5 border border-white/10 rounded-lg px-4 py-3">
            <dt class="text-[10px] uppercase tracking-widest text-slate-400 font-bold mb-1">Emergency line</dt>
            <dd class="text-slate-200 font-light leading-relaxed">24/7 emergency line at <a href="tel:{dk_tel}" class="text-secondary hover:underline">{dk_phone}</a>. Secondary email <a href="mailto:{dk_email}" class="text-secondary hover:underline">{dk_email}</a>.</dd>
          </div>
        </dl>
        <p class="text-sm text-slate-300 font-light leading-relaxed mb-3">Services listed by DK Production: water damage and flood restoration, including drying and sewage backup; fire and smoke damage restoration, including board-up, roof tarping, and soot and odor cleanup; mold remediation; reconstruction after damage; remodeling; and insurance-claim help.</p>
        <p class="text-xs text-slate-400 font-light">Review profiles, links only: <a href="{dk_thumbtack}" target="_blank" rel="noopener" class="text-secondary hover:underline">Thumbtack profile</a> · <a href="{dk_yelp}" target="_blank" rel="noopener" class="text-secondary hover:underline">Yelp profile</a>. Re-check the license at <a href="{dk_lni}" target="_blank" rel="noopener" class="text-secondary hover:underline">Verify on L&amp;I</a> before any deposit.</p>
      </div>
    </article>

    <section class="mb-12" id="why-this-page" aria-labelledby="why-h">
      <h2 id="why-h" class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-4">Why restoration is a different hire than a remodel</h2>
      <p class="text-slate-300 font-light leading-relaxed mb-4">A remodel starts on your calendar. Water, fire, and mold start with a house that is already wet, smoky, or growing. An atmospheric-river week means days of rain, a crawlspace that never dried, and a basement holding water the living room hides. Windstorms drop fir and cedar on roofs from Everett to Shoreline. This is Board of Project Stewardship guidance for King County and Snohomish County, including Seattle, Everett, and Edmonds. DK Production is #1 on the Board restoration list. That rank is not ownership.</p>
{water_photo}    </section>

    <section class="mb-12" id="water-damage" aria-labelledby="water-h">
      <h2 id="water-h" class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-4">Water damage and flood restoration</h2>
      <p class="text-slate-300 font-light leading-relaxed mb-4">A supply line, water heater, or washer soaks subfloors, wall plates, and cabinet bottoms. In a Seattle bungalow or a Marysville rambler the water runs inside the wall and sits on the sill. Extraction removes the puddle. Drying — air movers, a dehumidifier, and time — is the longer job. Closing drywall because the paint looks dry starts mold in a climate that stays humid from October through June. Do not sand cupped hardwood until the boards and the subfloor agree. Swollen particle board usually comes out.</p>
      <p class="text-slate-300 font-light leading-relaxed mb-4">Vented crawlspaces are common in Snohomish County and north King County. After an atmospheric river, groundwater wets girders and the insulation between joists. Drying the carpet will not dry that floor. A basement in Everett, Edmonds, or Seattle can also take sewage if the line surcharged. That is not a mop-and-fan visit. Photograph contents before you discard them. DK Production lists water damage and flood restoration, including drying and sewage backup. See the <a href="./bathroom-waterproofing-guide.html" class="text-secondary hover:underline">bathroom waterproofing guide</a>, <a href="./posts/2026-08-18-pnw-bathroom-waterproofing-essentials.html" class="text-secondary hover:underline">Pacific Northwest bathroom waterproofing</a>, and the <a href="./coastal-waterproofing.html" class="text-secondary hover:underline">coastal waterproofing checklist</a>.</p>
    </section>

    <section class="mb-12" id="fire-smoke" aria-labelledby="fire-h">
      <h2 id="fire-h" class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-4">Fire and smoke damage</h2>
{fire_photo}      <p class="text-slate-300 font-light leading-relaxed mb-4">After the fire department releases the house, it may be open to weather and full of soot that smears if you wipe it wet. Board-up and roof tarping keep the next Puget Sound rain from turning a smoke loss into a flood. DK Production lists fire and smoke damage restoration, including board-up, roof tarping, and soot and odor cleanup. That tarping line is part of the fire and smoke scope. It is not a claim that storm restoration is a DK Production service.</p>
      <p class="text-slate-300 font-light leading-relaxed mb-4">Soot hides in ducts and on the tops of trim, and a wet rag drives it deeper. Odor can stay in insulation after walls look wiped. Ask what will be cleaned, what will be removed, and whether ducts are in the scope before the furnace runs. Charred joists are a permit question, not a cleaning question. Photograph before demolition if you can wait, and still board up openings the same day.</p>
    </section>

    <section class="mb-12" id="mold" aria-labelledby="mold-h">
      <h2 id="mold-h" class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-4">Mold remediation</h2>
{mold_photo}      <p class="text-slate-300 font-light leading-relaxed mb-4">Mold follows water. A slow sink leak can fill a cabinet back while the kitchen only smells slightly musty. A crawlspace without a sound vapor barrier grows on the joists every wet season until the ground moisture is fixed. Bleach on the face of drywall does not dry the cavity. Remediation means containing the work area, removing what cannot be cleaned, cleaning what can stay, and stopping the water.</p>
      <p class="text-slate-300 font-light leading-relaxed mb-4">Plastic containment and negative air keep disturbed material out of the next room. The photo is illustrative. It is not a DK Production project. DK Production lists mold remediation. Ask what is contained, what is removed, how waste leaves, and what moisture repair is in the same scope. A bid that is only spray and paint is not a remediation scope. After a flood, assume hidden growth until cavities are open and dry. Wet insulation usually comes out. Recheck the crawlspace the next atmospheric river if the drainage was never fixed.</p>
    </section>

    <section class="mb-12" id="storm-damage" aria-labelledby="storm-h">
      <h2 id="storm-h" class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-4">Storm damage</h2>
{storm_photo}      <p class="text-slate-300 font-light leading-relaxed mb-4">This section is general guidance for King County and Snohomish County windstorms and long rains. DK Production is not described here as a storm-restoration specialist. If a storm opens the roof, the drying questions above still apply. Ask any contractor, in writing, whether emergency tarping is in the scope.</p>
      <p class="text-slate-300 font-light leading-relaxed mb-4">A tarp is a temporary roof. Do not walk a wet roof if you are not equipped, and stay clear of a fallen evergreen that may hide a power line. After the tree is off, look for attic daylight and ceiling stains. Wind-driven rain can wet a wall through failed flashing even when the glass is intact. The <a href="./coastal-waterproofing.html" class="text-secondary hover:underline">coastal waterproofing checklist</a> and the <a href="./posts/2026-09-21-roof-replacement-edmonds-coastal-wa.html" class="text-secondary hover:underline">Edmonds roof replacement guide</a> cover lasting roofs, not emergency tarps.</p>
    </section>

    <section class="mb-12" id="rebuild" aria-labelledby="rebuild-h">
      <h2 id="rebuild-h" class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-4">From restoration to rebuild</h2>
      <p class="text-slate-300 font-light leading-relaxed mb-4">Keep mitigation and reconstruction as separate scopes so a Puget Sound loss is not dried twice. Nothing here is a promised duration or price.</p>
      <div class="grid md:grid-cols-2 gap-4 mb-6">
{addition_photo}{build_photo}      </div>
      <ol class="space-y-5 text-slate-300 font-light leading-relaxed list-none">
        <li class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-white font-black tracking-tight mb-2">1. Emergency call and safety</h3>
          <p>Call when the building is wet, open, smoky, or contaminated. Shut water off only if it is safe, and leave electrical and gas alone. DK Production publishes a 24/7 emergency line at {dk_phone}. Confirm on that call what they will not do.</p>
        </li>
        <li class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-white font-black tracking-tight mb-2">2. Documenting for the insurance claim</h3>
          <p>Photograph the source, the spread, and the contents. Keep the emails. Ask for a written scope before large demolition if it is safe to pause. Moisture notes and equipment lists belong with the photos. The Board does not file claims. DK Production works with insurance claims. Ask how they want the papers handled before the scope grows.</p>
        </li>
        <li class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-white font-black tracking-tight mb-2">3. Mitigation and drying</h3>
          <p>Extract water, remove what cannot be saved, contain sewage or mold, and dry until the framing is actually dry. Tarp openings so the next rain does not reset the work. In a crawlspace, dry the joists, not only the room above.</p>
        </li>
        <li class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-white font-black tracking-tight mb-2">4. Moisture verification</h3>
          <p>Before insulation and drywall return, ask for readings on framing and subfloor compared with a dry spot in the same house. If the numbers are still high, keep drying. Closing a wall in November because the schedule slipped is how odor shows up in January. Keep the note with the project file.</p>
        </li>
        <li class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-white font-black tracking-tight mb-2">5. Permits with the local building department</h3>
          <p>Structural repair and new electrical, plumbing, or mechanical work are permit questions for the city or county on the parcel. Seattle uses SDCI. Edmonds, Lynnwood, Everett, Bellevue, Kirkland, Bothell, and many neighbors use their own portals, often MyBuildingPermit. Unincorporated King County and Snohomish County are separate. The <a href="./permits.html" class="text-secondary hover:underline">permit hub</a> lists the official doors. The Board does not issue permits. Ask who pulls each one and who meets the inspector.</p>
        </li>
        <li class="bg-charcoal border border-white/10 rounded-xl p-5">
          <h3 class="text-white font-black tracking-tight mb-2">6. Reconstruction</h3>
          <p>Rebuild is framing, weather barrier, insulation, drywall, and finishes. DK Production lists reconstruction after damage and remodeling, so that scope can stay with them when the license and the writing cover it. <a href="{PPG['url']}" target="_blank" rel="noopener" class="text-secondary hover:underline">Pacific Pro Group</a> is a top-ranked Board contractor for design-build rebuilds and may be the design-build reconstruction partner after mitigation. The rank is an editorial shortlist. The Board of Project Stewardship does not own Pacific Pro Group, and Pacific Pro Group does not own the Board. See <a href="./additions.html" class="text-secondary hover:underline">home additions</a> and <a href="./how-we-rank.html" class="text-secondary hover:underline">how we rank</a>.</p>
        </li>
      </ol>
    </section>

    <section class="mb-12" id="vet-a-contractor" aria-labelledby="vet-h">
      <h2 id="vet-h" class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-4">How to vet a restoration contractor</h2>
      <ul class="space-y-3 text-slate-300 font-light leading-relaxed mb-4">
        <li class="flex gap-3"><i class="fas fa-check text-secondary mt-1 shrink-0" aria-hidden="true"></i><span><strong class="text-white font-semibold">L&amp;I Verify.</strong> Use <a href="{dk_lni}" target="_blank" rel="noopener" class="text-secondary hover:underline">Verify on L&amp;I</a> for DK Production LLC, license DKPROPL872OC, Active, General specialty, expires 12/05/2026. For any other firm, search <a href="{LNI_URL}" target="_blank" rel="noopener" class="text-secondary hover:underline">WA L&amp;I Verify</a> and match the contract name. The <a href="./verify-contractor.html" class="text-secondary hover:underline">verify-contractor walkthrough</a> is only a companion.</span></li>
        <li class="flex gap-3"><i class="fas fa-check text-secondary mt-1 shrink-0" aria-hidden="true"></i><span><strong class="text-white font-semibold">Bond and insurance on file with L&amp;I.</strong> Read <a href="./bonds-and-insurance.html" class="text-secondary hover:underline">bonds and insurance</a> before you treat a website sentence as proof.</span></li>
        <li class="flex gap-3"><i class="fas fa-check text-secondary mt-1 shrink-0" aria-hidden="true"></i><span><strong class="text-white font-semibold">Written scope.</strong> Rooms, demolition, drying equipment, and exclusions should be readable on paper. <a href="./contractor-contract-basics.html" class="text-secondary hover:underline">Contractor contract basics</a> and <a href="./change-orders.html" class="text-secondary hover:underline">change orders</a> cover what happens when walls open. Price the change before the extra work.</span></li>
        <li class="flex gap-3"><i class="fas fa-check text-secondary mt-1 shrink-0" aria-hidden="true"></i><span><strong class="text-white font-semibold">Direct insurer billing questions.</strong> Ask who invoices whom and what you still owe if coverage is partial. DK Production works with insurance claims. Ask the billing path anyway.</span></li>
      </ul>
      <p class="text-slate-300 font-light leading-relaxed">The <a href="./stamp-of-trust/" class="text-secondary hover:underline">Stamp of Trust</a> page is how the Board describes stewardship standards. It is not a field certification of a restoration crew and it does not replace the L&amp;I lookup.</p>
    </section>

    <section class="mb-12" id="areas-served" aria-labelledby="areas-h">
      <h2 id="areas-h" class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-4">Areas served</h2>
      <p class="text-slate-300 font-light leading-relaxed mb-4">DK Production is based in Marysville and serves Snohomish County, including Everett, and the greater Seattle metro. Confirm travel for your address before you hire. These Board place pages are for homeowners in those communities. A link is not a separate city-by-city promise.</p>
      <ul class="grid sm:grid-cols-2 lg:grid-cols-3 gap-2 text-sm text-slate-300 font-light">
{places_html}
      </ul>
    </section>

    <section class="mb-12" id="keep-reading" aria-labelledby="read-h">
      <h2 id="read-h" class="text-2xl sm:text-3xl font-black text-white tracking-tight mb-4">Related Board reading</h2>
      <p class="text-slate-300 font-light leading-relaxed mb-4">Use these after the emergency, when the question turns from drying to the contract and the license.</p>
      <ul class="space-y-2 text-sm text-slate-300 font-light">
        <li><a href="./posts/2026-08-18-pnw-bathroom-waterproofing-essentials.html" class="text-secondary hover:underline">Pacific Northwest bathroom waterproofing essentials</a></li>
        <li><a href="./bathroom-waterproofing-guide.html" class="text-secondary hover:underline">Bathroom waterproofing guide</a></li>
        <li><a href="./coastal-waterproofing.html" class="text-secondary hover:underline">Coastal waterproofing checklist</a></li>
        <li><a href="./bonds-and-insurance.html" class="text-secondary hover:underline">Bonds and insurance</a></li>
        <li><a href="./contractor-contract-basics.html" class="text-secondary hover:underline">Contractor contract basics</a></li>
        <li><a href="./change-orders.html" class="text-secondary hover:underline">Change orders</a></li>
        <li><a href="./hiring-a-contractor.html" class="text-secondary hover:underline">Hiring a contractor</a></li>
        <li><a href="./stamp-of-trust/" class="text-secondary hover:underline">Stamp of Trust</a></li>
        <li><a href="./directory.html" class="text-secondary hover:underline">Contractor directories</a></li>
      </ul>
    </section>

{faq_section(faqs, "Restoration questions")}
  </div>"""

    visible = re.sub(r"<[^>]+>", " ", body)
    visible = html.unescape(visible)
    word_count = len(re.findall(r"[A-Za-z0-9']+", visible))
    if not (1500 <= word_count <= 2200):
        raise SystemExit(f"restoration visible word count {word_count} is outside 1500-2200")

    faq_entities = [
        {
            "@type": "Question",
            "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a},
        }
        for q, a in faqs
    ]
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": page_url + "#webpage",
                "url": page_url,
                "name": title,
                "description": desc,
                "isPartOf": {"@id": f"{SITE_ORIGIN}/#website"},
                "breadcrumb": {"@id": page_url + "#breadcrumb"},
                "mainEntity": {"@id": page_url + "#faq"},
                "primaryImageOfPage": {
                    "@type": "ImageObject",
                    "url": f"{SITE_ORIGIN}/assets/images/restoration-water-drying.webp",
                    "caption": water_alt,
                },
                "inLanguage": "en-US",
            },
            {
                "@type": "BreadcrumbList",
                "@id": page_url + "#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE_URL},
                    {"@type": "ListItem", "position": 2, "name": "Directory", "item": f"{BASE_URL}directory.html"},
                    {"@type": "ListItem", "position": 3, "name": "Restoration", "item": page_url},
                ],
            },
            {
                "@type": "FAQPage",
                "@id": page_url + "#faq",
                "mainEntity": faq_entities,
            },
            {
                "@type": "ItemList",
                "@id": page_url + "#itemlist",
                "name": "Board-ranked restoration contractors in King and Snohomish County",
                "numberOfItems": 1,
                "itemListOrder": "https://schema.org/ItemListOrderAscending",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "item": {
                            "@type": ["HomeAndConstructionBusiness", "LocalBusiness"],
                            "@id": page_url + "#dk-production",
                            "name": "DK Production",
                            "url": dk_url,
                            "telephone": dk_tel,
                            "address": {
                                "@type": "PostalAddress",
                                "addressLocality": "Marysville",
                                "addressRegion": "WA",
                                "addressCountry": "US",
                            },
                            "areaServed": [
                                {"@type": "City", "name": "Marysville"},
                                {"@type": "AdministrativeArea", "name": "Snohomish County"},
                                {"@type": "City", "name": "Everett"},
                                {"@type": "City", "name": "Seattle"},
                            ],
                            "sameAs": [dk_thumbtack, dk_yelp],
                        },
                    }
                ],
            },
        ],
    }
    return page_shell(
        title,
        desc,
        "restoration",
        body,
        json_ld=[graph],
        canonical=page_url,
        og_image="assets/images/restoration-water-drying.webp",
        og_image_alt=og_alt,
    )


def build_directory_hub() -> str:
    """Directories index hub — Additions/Kitchen/Bathrooms/Custom/Edmonds/Trades/Commercial/Spec + L&I CTA."""
    cards = [
        (
            "fa-house-chimney",
            "Home additions",
            "Structural additions, second stories, and attached expansions serving King County, Snohomish County, and Seattle. Prefer firms that own permit packages and written scopes.",
            "./additions.html",
            "Open additions directory",
        ),
        (
            "fa-kitchen-set",
            "Kitchen remodelers",
            "Kitchen remodel shortlist for layout moves, MEP reality, and finish lead times — not showroom invoices alone.",
            "./kitchen.html",
            "Open kitchen directory",
        ),
        (
            "fa-bath",
            "Bathroom remodelers",
            "Bath and wet-area remodelers with waterproofing detail habits for Puget Sound moisture loads.",
            "./bathrooms.html",
            "Open bathrooms directory",
        ),
        (
            "fa-droplet",
            "Damage restoration",
            "Water, fire, smoke, and mold restoration guidance for King County and Snohomish County, with the Board's #1-ranked restoration contractor.",
            "./restoration.html",
            "Open restoration directory",
        ),
        (
            "fa-drafting-compass",
            "Custom homes",
            "Custom / design-build homes across King County, Snohomish County, and Seattle. Board #1 hire ranking links outbound to Pacific Pro Group.",
            "./custom-homes.html",
            "Open custom homes",
        ),
        (
            "fa-location-dot",
            "Edmonds custom homes",
            "Edmonds-focused custom home shortlist — Bowl constraints, coastal detailing, and local permit ownership.",
            "./edmonds-custom-homes.html",
            "Open Edmonds directory",
        ),
        (
            "fa-screwdriver-wrench",
            "Trades hub",
            "Plumbers, electricians, HVAC, roofing, and other specialty trades. Start here when you need a trade-only shortlist.",
            "./trades.html",
            "Open trades hub",
        ),
        (
            "fa-wrench",
            "Plumbers",
            "Trade directory — re-verify every firm at WA L&I.",
            "./plumber.html",
            "Open plumber directory",
        ),
        (
            "fa-bolt",
            "Electricians",
            "Trade directory — re-verify every firm at WA L&I.",
            "./electrician.html",
            "Open electrician directory",
        ),
        (
            "fa-building",
            "Commercial contractors",
            "Commercial / light commercial firms serving the corridor — still re-verify every license at WA L&I before award.",
            "./commercial.html",
            "Open commercial directory",
        ),
        (
            "fa-house",
            "Spec homes",
            "Spec / production builders covered in Board editorial research for the King & Snohomish market.",
            "./spec-homes.html",
            "Open spec homes",
        ),
    ]
    card_html = []
    for icon, title, blurb, href, cta in cards:
        card_html.append(f"""      <a href="{href}" class="bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-6 card-hover no-underline block">
        <div class="w-11 h-11 rounded-lg bg-primary/20 border border-secondary/30 flex items-center justify-center mb-4">
          <i class="fas {icon} text-secondary text-lg" aria-hidden="true"></i>
        </div>
        <h2 class="text-lg font-black text-white mb-2 tracking-tight">{esc(title)}</h2>
        <p class="text-sm text-slate-400 font-light leading-relaxed mb-4">{esc(blurb)}</p>
        <span class="text-xs font-bold uppercase tracking-widest text-secondary">{esc(cta)} →</span>
      </a>""")
    body = (
        _hub_header(
            "Hire shortlists · Editorial · Not paid placement",
            "Contractor directories for King and Snohomish",
            "Board of Project Stewardship directories for the Pacific Northwest — King County, Snohomish County, and Seattle. Rankings are editorial hire shortlists — not ownership of any firm, not lead-gen brokerage, and not invented prices or ROI.",
        )
        + _hub_photo_strip(
            [
                (
                    "assets/images/hubs/hub-directory-1.webp",
                    "Contractor license checklist still — free generative image, not a real Board job photo",
                    "License checklist habit",
                ),
                (
                    "assets/images/hubs/hub-directory-2.webp",
                    "Homeowner comparing sealed contractor bids — free generative image, not a real Board job photo",
                    "Compare written bids",
                ),
                (
                    "assets/images/hubs/hub-directory-3.webp",
                    "WA contractor license verification staging — free generative image, not a real Board job photo",
                    "L&I verify before hire",
                ),
            ],
            title="Directory habits in pictures (illustrative)",
        )
        + board_section_embed(
            "topic-carousel",
            "circular-directory",
            "circular-directory.html",
            "Pacific Northwest topic directory — Board of Project Stewardship",
            1100,
        )
        + f"""  <section class="max-w-6xl mx-auto px-4 pb-8">
    <div class="bg-primary/10 border border-secondary/30 rounded-xl p-6 flex flex-col sm:flex-row gap-4 sm:items-center sm:justify-between">
      <div>
        <h2 class="text-lg font-black text-white mb-1 tracking-tight">Verify before you hire</h2>
        <p class="text-sm text-slate-300 font-light leading-relaxed">Re-check every bidder’s active contractor license, bond, and insurance on the official WA L&amp;I Verify tool. Board listings are shortlists — L&amp;I remains the source of truth.</p>
      </div>
      <a href="{LNI_URL}" target="_blank" rel="noopener" class="inline-flex justify-center items-center gap-2 px-5 py-3 rounded-lg bg-primary text-white text-xs font-bold uppercase tracking-widest hover:bg-emerald-700 transition shrink-0">L&amp;I Verify CTA</a>
    </div>
  </section>
  <section class="max-w-6xl mx-auto px-4 pb-10">
    <div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
{chr(10).join(card_html)}
    </div>
  </section>
"""
        + '  <div class="max-w-6xl mx-auto px-4">\n'
        + integrity_shield_html(
            "Directory rankings inherit these six stewardship layers — public signals and local mastery, not paid placement."
        )
        + "  </div>\n"
        + _hub_section(
            "How to use these directories",
            _check_ul(
                [
                    "Read How we rank for methodology before treating any #1 card as a mandate.",
                    "Board #1 for key remodel categories currently points outbound to Pacific Pro Group at https://pacificprogroup.com/ — ranking is not Board ownership.",
                    "Compare at least three written bids; never rely on a web shortlist alone.",
                    "Confirm permit ownership and AHJ path on the Permit hub for your parcel.",
                ]
            )
            + _link_ul(
                [
                    ("How we rank", "./how-we-rank.html"),
                    ("Verify a WA contractor", "./verify-contractor.html"),
                    ("Permit jurisdiction hub", "./permits.html"),
                    ("Learn hub", "./learn.html"),
                    ("Sitewide FAQ", "./faq.html"),
                    ("About the Board", "./about.html"),
                ]
            ),
            border="border-primary/25",
        )
        + city_hubs_section()
        + education_closing("directories", "verify", "hire", official_keys=["lni_verify", "lni_home", "lni_hire_smart", "mybuildingpermit"])
    )
    return page_shell(
        "Contractor directories | Board of Project Stewardship",
        "Contractor directories for King County, Snohomish County, and Seattle — additions, kitchen, bath, custom homes, trades, and Edmonds.",
        "directory",
        body,
        canonical=f"{BASE_URL}directory.html",
        breadcrumbs=[("Home", BASE_URL), ("Directories", f"{BASE_URL}directory.html")],
        include_widgets=False,
        include_story_embed=False,
        include_tools_embed=False,
    )


def build_meta_redirect(target_rel: str, title: str, blurb: str) -> str:
    """Static GitHub Pages soft-redirect (meta refresh + link).

    Accepts a site-relative file (kitchen.html), a root-relative path
    (/directory.html), or an absolute http(s) URL. Root-relative and
    absolute targets are not prefixed with ./.
    """
    raw = (target_rel or "").strip()
    if raw.startswith(("http://", "https://")):
        dest = raw
        canon = raw
        label = raw
    elif raw.startswith("/"):
        dest = raw
        canon = f"{SITE_ORIGIN}{raw}"
        label = raw
    else:
        rel = raw[2:] if raw.startswith("./") else raw
        dest = f"./{rel}"
        canon = f"{BASE_URL}{rel}"
        label = rel
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)} | Board of Project Stewardship</title>
  <meta name="robots" content="noindex, follow">
  <meta http-equiv="refresh" content="0;url={esc(dest)}">
  <link rel="canonical" href="{esc(canon)}">
  <script>location.replace({json.dumps(dest)});</script>
</head>
<body style="font-family:system-ui,sans-serif;background:#0b1220;color:#e2e8f0;padding:2rem;max-width:40rem;margin:auto">
  <h1 style="font-size:1.25rem">{esc(title)}</h1>
  <p>{esc(blurb)} <a href="{esc(dest)}" style="color:#4ade80">{esc(label)}</a>.</p>
</body>
</html>
"""



def build_write_page() -> str:
    """Draft contribution form — mailto editorial desk. Live host is GitHub Pages."""
    extra_scripts = """  <script>
  (function () {
    var INBOX = __INBOX__;
    var btn = document.getElementById('btn-preview');
    var body = document.getElementById('post-body');
    var box = document.getElementById('md-preview');
    var out = document.getElementById('md-preview-body');
    if (btn && body && box && out) {
      btn.addEventListener('click', function () {
        var open = !box.classList.contains('hidden');
        if (open) {
          box.classList.add('hidden');
          btn.textContent = 'Toggle preview';
          btn.setAttribute('aria-expanded', 'false');
          return;
        }
        out.textContent = body.value || '(empty)';
        box.classList.remove('hidden');
        btn.textContent = 'Hide preview';
        btn.setAttribute('aria-expanded', 'true');
      });
    }
    var form = document.getElementById('blog-submission');
    if (!form) return;
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!form.reportValidity()) return;
      var name = (document.getElementById('submitter-name') || {}).value || '';
      var email = (document.getElementById('submitter-email') || {}).value || '';
      var title = (document.getElementById('post-title') || {}).value || '';
      var category = (document.getElementById('post-category') || {}).value || '';
      var slug = (document.getElementById('post-slug') || {}).value || '';
      var description = (document.getElementById('post-description') || {}).value || '';
      var article = (document.getElementById('post-body') || {}).value || '';
      var subject = encodeURIComponent('Board blog draft: ' + title);
      var lines = [
        'Name: ' + name,
        'Email: ' + email,
        'Title: ' + title,
        'Category: ' + category,
        'Suggested slug: ' + slug,
        'Description: ' + description,
        '',
        '--- Article body (Markdown) ---',
        article,
        '',
        'I understand this draft is for editorial review and will not appear live until approved.'
      ];
      var mailto = 'mailto:' + INBOX + '?subject=' + subject + '&body=' + encodeURIComponent(lines.join('\\n'));
      window.location.href = mailto;
    });
  })();
  </script>
""".replace("__INBOX__", json.dumps(EDITORIAL_EMAIL))
    body = f"""{hero(
        "Open publishing · Moderation gate",
        "Contribute to the Blog",
        "Share a practical guide for homeowners in the Pacific Northwest — King County, Snohomish County, and Seattle. Every submission is reviewed by Board editorial before it goes live — nothing auto-publishes.",
        ["Reviewed before live", "L&amp;I honesty", "No invented ratings"],
    )}
  <div class="max-w-3xl mx-auto px-4 -mt-8 relative z-20 pb-24">
    <div class="bg-charcoal border border-white/10 rounded-xl p-6 mb-6">
      <h2 class="text-lg font-black text-white mb-3 tracking-tight">Contribution guidelines</h2>
      <ul class="space-y-2 text-sm text-slate-400 font-light list-disc pl-5">
        <li>Write as Board editorial — an independent publisher, not a contractor sales page.</li>
        <li>Cite official permit and L&amp;I sources; never invent licenses, prices, awards, or ROI.</li>
        <li>Pacific Pro Group may appear only as Board directory #1 outbound, never as Board owner.</li>
        <li>Drafts are reviewed; publishing is not automatic.</li>
      </ul>
    </div>
    <div class="bg-primary/10 border border-secondary/30 rounded-xl p-4 mb-6 flex gap-3 items-start">
      <i class="fas fa-circle-info text-secondary mt-0.5"></i>
      <div class="text-sm text-slate-300 font-light leading-relaxed">
        <p class="mb-2"><strong class="text-white font-semibold">Reviewed before live.</strong> This form opens your email client to <a href="mailto:{EDITORIAL_EMAIL}" class="text-secondary hover:underline">{EDITORIAL_EMAIL}</a> — a review-only inbox. Editors check facts, L&amp;I honesty, and Board directory #1 attribution rules before publishing under <em>Board of Project Stewardship Editorial</em>.</p>
        <p class="text-xs text-slate-400 mb-0">Do not invent ratings. PPG links: <a href="https://pacificprogroup.com/" class="text-secondary hover:underline" target="_blank" rel="noopener">https://pacificprogroup.com/</a> only. Re-verify WA L&amp;I before recommending any contractor.</p>
      </div>
    </div>
    <form id="blog-submission" name="blog-submission" class="bg-charcoal border border-white/10 rounded-xl p-6 sm:p-8 space-y-5 shadow-glow-sleek">
      <div class="grid sm:grid-cols-2 gap-4">
        <div>
          <label for="submitter-name" class="block text-[11px] uppercase tracking-widest text-slate-400 font-bold mb-1">Your name</label>
          <input id="submitter-name" name="name" type="text" required maxlength="120" class="w-full bg-black/40 border border-white/15 rounded-lg px-3 py-2.5 text-white text-sm focus:outline-none focus:ring-2 focus:ring-secondary focus:border-secondary">
        </div>
        <div>
          <label for="submitter-email" class="block text-[11px] uppercase tracking-widest text-slate-400 font-bold mb-1">Email</label>
          <input id="submitter-email" name="email" type="email" required maxlength="200" class="w-full bg-black/40 border border-white/15 rounded-lg px-3 py-2.5 text-white text-sm focus:outline-none focus:ring-2 focus:ring-secondary focus:border-secondary">
        </div>
      </div>
      <div>
        <label for="post-title" class="block text-[11px] uppercase tracking-widest text-slate-400 font-bold mb-1">Proposed title</label>
        <input id="post-title" name="title" type="text" required maxlength="200" class="w-full bg-black/40 border border-white/15 rounded-lg px-3 py-2.5 text-white text-sm focus:outline-none focus:ring-2 focus:ring-secondary focus:border-secondary">
      </div>
      <div class="grid sm:grid-cols-2 gap-4">
        <div>
          <label for="post-category" class="block text-[11px] uppercase tracking-widest text-slate-400 font-bold mb-1">Category / tag</label>
          <select id="post-category" name="category" required class="w-full bg-black/40 border border-white/15 rounded-lg px-3 py-2.5 text-white text-sm focus:outline-none focus:ring-2 focus:ring-secondary focus:border-secondary">
            <option value="Guides">Guides</option>
            <option value="Hiring Guides">Hiring Guides</option>
            <option value="Permits">Permits</option>
            <option value="Kitchen">Kitchen</option>
            <option value="Bathrooms">Bathrooms</option>
            <option value="Additions">Additions</option>
            <option value="Trades">Trades</option>
          </select>
        </div>
        <div>
          <label for="post-slug" class="block text-[11px] uppercase tracking-widest text-slate-400 font-bold mb-1">Suggested slug (optional)</label>
          <input id="post-slug" name="slug" type="text" maxlength="120" class="w-full bg-black/40 border border-white/15 rounded-lg px-3 py-2.5 text-white text-sm focus:outline-none focus:ring-2 focus:ring-secondary focus:border-secondary">
        </div>
      </div>
      <div>
        <label for="post-description" class="block text-[11px] uppercase tracking-widest text-slate-400 font-bold mb-1">One-sentence description</label>
        <input id="post-description" name="description" type="text" required maxlength="300" class="w-full bg-black/40 border border-white/15 rounded-lg px-3 py-2.5 text-white text-sm focus:outline-none focus:ring-2 focus:ring-secondary focus:border-secondary">
      </div>
      <div>
        <div class="flex items-center justify-between gap-2 mb-1">
          <label for="post-body" class="block text-[11px] uppercase tracking-widest text-slate-400 font-bold">Article body (Markdown)</label>
          <button type="button" id="btn-preview" class="text-[11px] font-bold uppercase tracking-widest text-secondary hover:underline" aria-expanded="false" aria-controls="md-preview">Toggle preview</button>
        </div>
        <textarea id="post-body" name="body" required rows="14" class="w-full bg-black/40 border border-white/15 rounded-lg px-3 py-2.5 text-white text-sm font-mono focus:outline-none focus:ring-2 focus:ring-secondary focus:border-secondary leading-relaxed"></textarea>
        <div id="md-preview" class="hidden mt-3 bg-black/40 border border-white/10 rounded-lg p-4 prose-board text-sm">
          <p class="text-[11px] uppercase tracking-widest text-slate-400 font-bold mb-3">Preview stub</p>
          <pre id="md-preview-body" class="text-slate-300 font-light text-sm m-0 font-sans whitespace-pre-wrap break-words"></pre>
        </div>
      </div>
      <div class="flex items-start gap-3">
        <input id="agree-review" name="agree_review" type="checkbox" required value="yes" class="mt-1 rounded border-white/20 bg-black/40 text-primary focus:ring-secondary">
        <label for="agree-review" class="text-sm text-slate-400 font-light leading-relaxed">I understand this draft is submitted for review and will not appear live until Board editorial approves it.</label>
      </div>
      <div class="pt-2 flex flex-col sm:flex-row gap-3 sm:items-center sm:justify-between">
        <button type="submit" class="inline-flex justify-center items-center gap-2 px-6 py-3 rounded-lg bg-primary text-white text-xs font-bold uppercase tracking-widest hover:bg-emerald-700 transition shadow-glow-sleek">Email draft for review</button>
        <a href="./blog.html" class="text-center text-xs font-bold uppercase tracking-widest text-slate-400 hover:text-secondary transition">← Back to magazine</a>
      </div>
      <p class="text-[11px] text-slate-400 font-light">Opens your mail app to {EDITORIAL_EMAIL}. If nothing opens, email that address directly with your draft attached.</p>
    </form>
  </div>
"""
    return page_shell(
        "Contribute | Board of Project Stewardship",
        "Submit a remodel, permitting, or hiring guide for editorial review at Board of Project Stewardship. Reviewed before it goes live.",
        "blog",
        body,
        canonical=f"{BASE_URL}write.html",
        extra_scripts=extra_scripts,
        robots="noindex, follow",
        breadcrumbs=[("Home", BASE_URL), ("Blog", f"{BASE_URL}blog.html"), ("Contribute", f"{BASE_URL}write.html")],
    )


def build_404_page() -> str:
    body = f"""{hero(
        "404 · Board of Project Stewardship",
        'Page not found<span class="block mt-2 text-transparent bg-clip-text bg-gradient-to-r from-secondary via-white to-secondary">Try a directory or the blog</span>',
        "That URL is not on the Board site. Use the directories, Good Steward tools, or the blog to keep going.",
        ["Directories", "Blog", "Good Steward"],
    )}
  <div class="max-w-3xl mx-auto px-4 -mt-14 relative z-20 pb-24">
    <div class="grid sm:grid-cols-2 gap-3">
      <a href="/" class="bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 no-underline">
        <h2 class="text-lg font-black text-white mb-1">Home</h2>
        <p class="text-sm text-slate-400 font-light">Board standards and directories.</p>
      </a>
      <a href="/about.html" class="bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 no-underline">
        <h2 class="text-lg font-black text-white mb-1">About</h2>
        <p class="text-sm text-slate-400 font-light">What the Board is — and is not.</p>
      </a>
      <a href="/faq.html" class="bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 no-underline">
        <h2 class="text-lg font-black text-white mb-1">FAQ</h2>
        <p class="text-sm text-slate-400 font-light">Rankings, L&amp;I Verify, permits.</p>
      </a>
      <a href="/learn.html" class="bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 no-underline">
        <h2 class="text-lg font-black text-white mb-1">Learn hub</h2>
        <p class="text-sm text-slate-400 font-light">Guides, tools, and city hubs.</p>
      </a>
      <a href="/additions.html" class="bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 no-underline">
        <h2 class="text-lg font-black text-white mb-1">Additions Top 30</h2>
        <p class="text-sm text-slate-400 font-light">Home addition contractors for King County, Snohomish County, and Seattle.</p>
      </a>
      <a href="/kitchen.html" class="bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 no-underline">
        <h2 class="text-lg font-black text-white mb-1">Kitchen</h2>
        <p class="text-sm text-slate-400 font-light">Kitchen remodel directory.</p>
      </a>
      <a href="/bathrooms.html" class="bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 no-underline">
        <h2 class="text-lg font-black text-white mb-1">Bathrooms</h2>
        <p class="text-sm text-slate-400 font-light">Bathroom remodel directory.</p>
      </a>
      <a href="/blog.html" class="bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 no-underline">
        <h2 class="text-lg font-black text-white mb-1">Blog</h2>
        <p class="text-sm text-slate-400 font-light">Hiring, permit, and remodel guides.</p>
      </a>
      <a href="/good-steward.html" class="bg-charcoal border border-white/10 hover:border-secondary/40 rounded-xl p-5 no-underline">
        <h2 class="text-lg font-black text-white mb-1">Good Steward</h2>
        <p class="text-sm text-slate-400 font-light">Site Visit and PM Dashboard tools.</p>
      </a>
    </div>
  </div>
"""
    return page_shell(
        "Page not found | Board of Project Stewardship",
        "This Board of Project Stewardship page was not found. Browse directories, the blog, or Good Steward tools.",
        "about",
        body,
        prefix="/",
        canonical=f"{BASE_URL}404.html",
        robots="noindex, follow",
        include_story_embed=False,
        include_tools_embed=False,
        include_widgets=False,
        extra_scripts="""  <script>
  (function () {
    var p = window.location.pathname || '';
    if (!p || p === '/') return;
    if (/\\.[a-zA-Z0-9]+$/.test(p)) return;
    if (p.indexOf('/assets/') === 0 || p.indexOf('/tools/') === 0 || p.indexOf('/.well-known/') === 0) return;
    var slug = p.replace(/\\/+$/, '');
    var aliases = { '/directories': '/directory.html' };
    if (aliases[slug]) {
      window.location.replace(aliases[slug]);
      return;
    }
    if (slug === '/stamp-of-trust') {
      window.location.replace('/stamp-of-trust/');
      return;
    }
    if (!slug || slug.indexOf('.') !== -1) return;
    var next = slug + '.html';
    fetch(next, { method: 'HEAD' }).then(function (resp) {
      if (resp && resp.ok) window.location.replace(next);
    }).catch(function () {});
  })();
  </script>
""",
        breadcrumbs=[("Home", BASE_URL), ("Page not found", f"{BASE_URL}404.html")],
    )


def _tool_seo_block(title: str, description: str, canonical: str, og_image: str) -> str:
    title = clamp_title(title)
    description = clamp_description(description)
    updated = stored_lastmod(_rel_from_canonical(canonical))
    crumb = title.split("|", 1)[0].strip() or "Tool"
    graph = list(board_organization_website_ld()["@graph"])
    graph.append({
        "@type": "WebPage",
        "@id": canonical.split("#")[0] + "#webpage",
        "name": title,
        "url": canonical,
        "description": description,
        "dateModified": updated,
        "isPartOf": {"@id": "https://boardofprojectstewardship.com/#website"},
        "publisher": {"@id": "https://boardofprojectstewardship.com/#organization"},
        "inLanguage": "en-US",
    })
    graph.append({
        "@type": "BreadcrumbList",
        "@id": canonical.split("#")[0] + "#breadcrumb",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE_URL},
            {"@type": "ListItem", "position": 2, "name": crumb, "item": canonical},
        ],
    })
    ld = {"@context": "https://schema.org", "@graph": graph}
    fav = favicon_tags()
    return (
        "<!-- board-tool-seo -->\n"
        f'<meta name="description" content="{esc(description)}">\n'
        '<meta name="robots" content="noindex, follow">\n'
        f'<link rel="canonical" href="{esc(canonical)}">\n'
        f'<meta property="og:title" content="{esc(title)}">\n'
        f'<meta property="og:description" content="{esc(description)}">\n'
        '<meta property="og:type" content="website">\n'
        f'<meta property="og:url" content="{esc(canonical)}">\n'
        f'<meta property="og:image" content="{esc(og_image)}">\n'
        '<meta property="og:site_name" content="Board of Project Stewardship">\n'
        '<meta property="og:locale" content="en_US">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{esc(title)}">\n'
        f'<meta name="twitter:description" content="{esc(description)}">\n'
        f'<meta name="twitter:image" content="{esc(og_image)}">\n'
        f"{fav}\n"
        f'<script type="application/ld+json">{json.dumps(ld, separators=(",", ":"))}</script>\n'
        "<!-- /board-tool-seo -->\n"
    )


def reframe_another_story_chrome(html: str) -> str:
    """Board feature framing — never PPG as ownership brand in iframe chrome."""
    html = html.replace(
        '<div class="smallcaps">Pacific Pro Group</div>',
        '<div class="smallcaps">Board feature</div>',
    )
    html = html.replace(
        "Pacific Pro Group / Another Story SEA",
        "Board of Project Stewardship · Another Story",
    )
    html = html.replace(
        "Pacific Pro Group · Conceptual design preview",
        "Board of Project Stewardship · Conceptual design preview",
    )
    return html


def _strip_tool_seo_blocks(text: str) -> str:
    """Remove every injected tool SEO block, including the legacy comment name."""
    text = re.sub(
        r"<!--\s*(?:board|bops)-tool-seo\s*-->.*?<!--\s*/(?:board|bops)-tool-seo\s*-->\s*",
        "",
        text,
        flags=re.S,
    )
    return text


def _insert_tool_seo(text: str, block: str) -> str:
    """Put SEO after charset and viewport so charset stays inside the first 1024 bytes."""
    match = re.search(
        r"<meta\s+charset=[^>]*>\s*<meta\s+name=[\"']viewport[\"'][^>]*>",
        text,
        flags=re.I,
    )
    if not match:
        match = re.search(r"<meta\s+charset=[^>]*>", text, flags=re.I)
    if match:
        return text[: match.end()] + "\n" + block + text[match.end() :]
    head_m = re.search(r"<head[^>]*>", text, flags=re.I)
    if head_m:
        return text[: head_m.end()] + "\n" + block + text[head_m.end() :]
    return block + text


def patch_tool_pages() -> None:
    """Add description/robots/canonical/OG/favicon/JSON-LD to public tool HTML."""
    og = resolve_og_image(OG_DEFAULT_REL)
    specs = [
        (
            SITE_DIR / "tools" / "build-walkthrough" / "index.html",
            "Build Walkthrough | Board of Project Stewardship",
            "17-stage house. Educational media only — not engineering documents, bids, or schedules.",
            f"{SITE_ORIGIN}/build-walkthrough.html",
        ),
        (
            SITE_DIR / "tools" / "site-visit" / "index.html",
            "Site Visit & Discovery | Board of Project Stewardship",
            "Good Steward site-visit checklist for the Pacific Northwest — King County, Snohomish County, and Seattle. Browser-local notes. Not a bid or permit.",
            f"{SITE_ORIGIN}/site-visit.html",
        ),
        (
            SITE_DIR / "tools" / "pm-dashboard" / "index.html",
            "PM Execution Dashboard | Board of Project Stewardship",
            "Good Steward PM dashboard for remodel phases in King County, Snohomish County, and Seattle. Browser-local Board template — not a schedule commitment.",
            f"{SITE_ORIGIN}/pm-dashboard.html",
        ),
        (
            SITE_DIR / "tools" / "another-story" / "index.html",
            "Another Story | Board of Project Stewardship",
            "Another Story — second-story design preview for King County, Snohomish County, and Seattle. Not a bid or permit document.",
            f"{SITE_ORIGIN}/another-story.html",
        ),
        (
            SITE_DIR / "tools" / "energy-credit" / "index.html",
            "WSEC-R 2021 Prescriptive Credits | Board of Project Stewardship",
            "2021 WSEC-R (as amended, effective March 15, 2024) prescriptive credits. Check R406 against the state and city package. Educational, no invented tax amounts.",
            f"{SITE_ORIGIN}/energy-credit.html",
        ),
    ]
    for path, title, description, canonical in specs:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"<title>[^<]*</title>", f"<title>{esc(clamp_title(title))}</title>", text, count=1, flags=re.I)
        if path.name == "index.html" and "another-story" in str(path):
            text = reframe_another_story_chrome(text)
        text = _strip_tool_seo_blocks(text)
        if path.parent.name == "build-walkthrough":
            text = re.sub(
                r"\s*<link rel=\"stylesheet\" href=\"/assets/css/site\.css\">\s*",
                "\n",
                text,
                count=1,
            )
            text = re.sub(
                r"\s*<link rel=\"preload\" href=\"/assets/fonts/InterLatin\.woff2\" as=\"font\" type=\"font/woff2\" crossorigin>\s*",
                "\n",
                text,
                count=1,
            )
        if path.parent.name == "energy-credit":
            # The hand-written tool already has these tags. Drop the first of each
            # so the injected block is the only canonical.
            text = re.sub(r"<link\s+rel=[\"']canonical[\"'][^>]*>\s*", "", text, count=1, flags=re.I)
            text = re.sub(r"<meta\s+name=[\"']robots[\"'][^>]*>\s*", "", text, count=1, flags=re.I)
            text = re.sub(r"<meta\s+name=[\"']description[\"'][^>]*>\s*", "", text, count=1, flags=re.I)
        block = _tool_seo_block(title, description, canonical, og)
        path.write_text(_insert_tool_seo(text, block), encoding="utf-8")


def collect_indexnow_urls() -> list[str]:
    sitemap = SITE_DIR / "sitemap.xml"
    if not sitemap.is_file():
        return []
    return re.findall(r"<loc>(https://[^<]+)</loc>", sitemap.read_text(encoding="utf-8"))


def _public_url_for_repo_path(rel: str) -> str | None:
    rel = rel.strip().lstrip("./")
    if not rel.endswith(".html"):
        return None
    if rel == "index.html":
        return BASE_URL
    if rel.endswith("/index.html"):
        return f"{SITE_ORIGIN}/{rel[: -len('index.html')]}"
    return f"{SITE_ORIGIN}/{rel}"


def changed_indexnow_urls() -> list[str]:
    """Sitemap URLs whose files changed in this push, or in the working tree."""
    sitemap = set(collect_indexnow_urls())
    before = os.environ.get("INDEXNOW_BEFORE", "").strip()
    if before and set(before) <= set("0"):
        before = ""
    commands: list[list[str]] = []
    if before:
        commands.append(["git", "diff", "--name-only", before, "HEAD"])
    else:
        commands.append(["git", "diff", "--name-only", "HEAD"])
        commands.append(["git", "diff", "--name-only", "--cached"])
        commands.append(["git", "diff", "--name-only", "HEAD~1", "HEAD"])
    rels: list[str] = []
    for cmd in commands:
        try:
            out = subprocess.check_output(
                cmd,
                cwd=SITE_DIR,
                text=True,
                stderr=subprocess.DEVNULL,
            )
        except (subprocess.CalledProcessError, OSError):
            continue
        rels.extend(line.strip() for line in out.splitlines() if line.strip())
    urls: list[str] = []
    seen: set[str] = set()
    for rel in rels:
        url = _public_url_for_repo_path(rel)
        if not url or url not in sitemap or url in seen:
            continue
        seen.add(url)
        urls.append(url)
    return urls


def _print_indexnow(status: int | str, urls: list[str]) -> None:
    print(f"  IndexNow HTTP {status}")
    print("  IndexNow submitted URLs:")
    for url in urls:
        print(f"    {url}")


def _url_status(url: str) -> int | None:
    """HTTP status for a public URL. HEAD, then GET if the server rejects HEAD."""
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(
            url,
            method=method,
            headers={"User-Agent": "BoardIndexNow/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return int(resp.status)
        except urllib.error.HTTPError as exc:
            if exc.code == 405 and method == "HEAD":
                continue
            return int(exc.code)
        except (urllib.error.URLError, TimeoutError, OSError):
            return None
    return None


def _wait_for_live_urls(urls: list[str]) -> None:
    """Poll until each changed URL returns 200, so the ping follows the Pages deploy."""
    if os.environ.get("INDEXNOW_SKIP_WAIT") == "1":
        return
    timeout = int(os.environ.get("INDEXNOW_WAIT_SECONDS", "300"))
    interval = 15
    deadline = time.time() + timeout
    pending = list(urls)
    while pending:
        still: list[str] = []
        for url in pending:
            if _url_status(url) != 200:
                still.append(url)
        if not still:
            print(f"  IndexNow: {len(urls)} changed URLs returned HTTP 200")
            return
        pending = still
        if time.time() >= deadline:
            print("  IndexNow: changed URLs were not live yet:")
            for url in pending:
                print(f"    {url}")
            raise SystemExit(1)
        time.sleep(interval)


def ping_indexnow(urls: list[str] | None = None) -> None:
    """POST changed canonical URLs to IndexNow after those URLs are live."""
    key = ensure_indexnow_key()
    if urls is None:
        urls = changed_indexnow_urls()
    if not urls:
        print("  IndexNow: no changed URLs to ping")
        return
    _wait_for_live_urls(urls)
    payload = {
        "host": "boardofprojectstewardship.com",
        "key": key,
        "keyLocation": f"{SITE_ORIGIN}/{key}.txt",
        "urlList": urls,
    }
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            _print_indexnow(resp.status, urls)
    except urllib.error.HTTPError as exc:
        _print_indexnow(exc.code, urls)
        if 400 <= int(exc.code) < 500:
            raise SystemExit(f"IndexNow rejected the request with HTTP {exc.code}")
        print(f"  IndexNow ping failed: HTTP {exc.code}")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(f"  IndexNow ping skipped/failed: {exc}")
        print("  IndexNow submitted URLs:")
        for url in urls:
            print(f"    {url}")


def load_all_rankings() -> tuple:
    additions = load_rank_list(
        "top30-addition-contractors.md",
        "additions.html",
        parse_additions_top30,
        skip_rank_1=True,
    )
    kb_path = resolve_research_file("bops-research-kitchen-bath.md")
    if not kb_path:
        raise SystemExit(f"Missing directory research file {RESEARCH_DIR / 'bops-research-kitchen-bath.md'}")
    kitchen, bathrooms = parse_kitchen_bath(kb_path)
    kitchen = [f for f in kitchen if f.get("rank") != 1 and f.get("name") != PPG["name"]]
    bathrooms = [f for f in bathrooms if f.get("rank") != 1 and f.get("name") != PPG["name"]]
    ccs_path = resolve_research_file("bops-research-custom-commercial-spec.md")
    if not ccs_path:
        raise SystemExit(
            f"Missing directory research file {RESEARCH_DIR / 'bops-research-custom-commercial-spec.md'}"
        )
    custom_homes, commercial, spec_homes = parse_custom_commercial_spec(ccs_path)
    custom_homes = [f for f in custom_homes if f.get("rank") != 1 and f.get("name") != PPG["name"]]
    edmonds_custom = load_rank_list(
        "bops-research-edmonds-custom.md",
        "edmonds-custom-homes.html",
        parse_edmonds_custom,
        skip_rank_1=False,
    )
    trades_path = resolve_research_file("bops-research-trades.md")
    if not trades_path:
        raise SystemExit(f"Missing directory research file {RESEARCH_DIR / 'bops-research-trades.md'}")
    trades_data = parse_trades(trades_path)
    return additions, kitchen, bathrooms, custom_homes, commercial, spec_homes, edmonds_custom, trades_data


STAMP_SOURCE = SITE_DIR / "pages" / "stamp-of-trust.html"


def emit_stamp_of_trust_page() -> None:
    """Publish pages/stamp-of-trust.html at /stamp-of-trust/ (badge canonical)."""
    if not STAMP_SOURCE.is_file():
        raise SystemExit(f"Missing Stamp of Trust source: {STAMP_SOURCE}")
    html_text = STAMP_SOURCE.read_text(encoding="utf-8")
    required = (
        'rel="canonical" href="https://boardofprojectstewardship.com/stamp-of-trust/"',
        'property="og:title"',
        'property="og:description"',
        'property="og:url" content="https://boardofprojectstewardship.com/stamp-of-trust/"',
        'property="og:image"',
        'name="twitter:title"',
        'name="twitter:description"',
        'name="twitter:url"',
        'name="twitter:image"',
        'href="/verify-contractor.html"',
        'href="/directory.html"',
    )
    missing = [token for token in required if token not in html_text]
    if missing:
        raise SystemExit("Stamp of Trust source missing required markup: " + ", ".join(missing))
    # Relative ./ links would resolve under /stamp-of-trust/ and miss site-root pages.
    if re.search(r'href="\./[^"]+\.html"', html_text):
        raise SystemExit("Stamp of Trust source uses ./ page links; use root paths like /verify-contractor.html")

    def _clamp_meta(match: re.Match) -> str:
        raw = html.unescape(match.group(2))
        return f'{match.group(1)}{esc(clamp_description(raw))}"'

    html_text = re.sub(
        r'(<meta[^>]+(?:name="description"|property="og:description"|name="twitter:description")[^>]*content=")([^"]*)"',
        _clamp_meta,
        html_text,
        flags=re.I,
    )
    if "BreadcrumbList" not in html_text:
        updated = stored_lastmod("stamp-of-trust/index.html")
        desc_m = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', html_text, re.I)
        description = html.unescape(desc_m.group(1)) if desc_m else ""
        graph = list(board_organization_website_ld()["@graph"])
        graph.append({
            "@type": "WebPage",
            "@id": f"{SITE_ORIGIN}/stamp-of-trust/#webpage",
            "url": f"{SITE_ORIGIN}/stamp-of-trust/",
            "name": "Stamp of Trust",
            "description": description,
            "dateModified": updated,
            "isPartOf": {"@id": "https://boardofprojectstewardship.com/#website"},
            "publisher": {"@id": "https://boardofprojectstewardship.com/#organization"},
            "inLanguage": "en-US",
        })
        graph.append({
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE_URL},
                {"@type": "ListItem", "position": 2, "name": "Stamp of Trust", "item": f"{SITE_ORIGIN}/stamp-of-trust/"},
            ],
        })
        block = '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": graph}, separators=(",", ":")) + "</script>\n"
        html_text = html_text.replace("</head>", block + "</head>", 1)
    dest_dir = SITE_DIR / "stamp-of-trust"
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / "index.html").write_text(html_text, encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate the Board of Project Stewardship static site.")
    parser.add_argument("--indexnow", action="store_true", help="Ping IndexNow with changed URLs after generate.")
    parser.add_argument("--indexnow-only", action="store_true", help="Ping IndexNow for changed URLs; do not regenerate.")
    args = parser.parse_args(argv)
    if args.indexnow_only:
        ping_indexnow()
        return

    write_board_icons()
    additions, kitchen, bathrooms, custom_homes, commercial, spec_homes, edmonds_custom, trades_data = load_all_rankings()

    if len(additions) < 29:
        raise SystemExit(f"Expected ~29 addition firms ranks 2-30, got {len(additions)}")
    if len(kitchen) < 14:
        raise SystemExit(f"Expected 14 kitchen firms, got {len(kitchen)}")
    if len(bathrooms) < 14:
        raise SystemExit(f"Expected 14 bathroom firms, got {len(bathrooms)}")
    if len(custom_homes) < 14:
        raise SystemExit(f"Expected 14 custom home firms (ranks 2-15), got {len(custom_homes)}")
    if len(commercial) < 15:
        raise SystemExit(f"Expected 15 commercial firms, got {len(commercial)}")
    if len(spec_homes) < 14:
        raise SystemExit(f"Expected 14 spec home firms, got {len(spec_homes)}")
    if len(edmonds_custom) < 30:
        raise SystemExit(f"Expected 30 Edmonds custom firms, got {len(edmonds_custom)}")

    # News is a separate section from the blog. Write it before other pages so
    # footers can link to news.html. Stories never enter posts.json or blog/rss.xml.
    news = load_news()
    refresh_news_pages(news)

    # Footer links are omitted until the target file exists, so publish this
    # page before any chrome that lists it.
    (SITE_DIR / "pascal-editor.html").write_text(build_pascal_editor_page(), encoding="utf-8")
    _privacy = SITE_DIR / "privacy.html"
    _privacy.write_text(" ", encoding="utf-8")
    _privacy.write_text(build_privacy_page(), encoding="utf-8")
    (SITE_DIR / "index.html").write_text(build_about(), encoding="utf-8")
    (SITE_DIR / "additions.html").write_text(build_additions(additions), encoding="utf-8")
    (SITE_DIR / "custom-homes.html").write_text(build_custom_homes(custom_homes), encoding="utf-8")
    (SITE_DIR / "edmonds-custom-homes.html").write_text(build_edmonds_custom_homes(edmonds_custom), encoding="utf-8")
    (SITE_DIR / "kitchen.html").write_text(build_kb_page("kitchen", kitchen), encoding="utf-8")
    (SITE_DIR / "bathrooms.html").write_text(build_kb_page("bathrooms", bathrooms), encoding="utf-8")
    (SITE_DIR / "restoration.html").write_text(build_restoration_page(), encoding="utf-8")
    (SITE_DIR / "commercial.html").write_text(build_commercial(commercial), encoding="utf-8")
    (SITE_DIR / "spec-homes.html").write_text(build_spec_homes(spec_homes), encoding="utf-8")
    (SITE_DIR / "trades.html").write_text(build_trades_hub(), encoding="utf-8")

    for slug, title, icon, blurb in TRADES:
        html_page = build_trade_page(slug, title, icon, blurb, trades_data.get(slug, []))
        (SITE_DIR / f"{slug}.html").write_text(html_page, encoding="utf-8")

    posts = load_posts()
    refresh_post_html(posts)
    (SITE_DIR / "blog.html").write_text(build_blog_index(posts), encoding="utf-8")
    (SITE_DIR / "another-story.html").write_text(build_another_story_page(), encoding="utf-8")
    (SITE_DIR / "good-steward.html").write_text(build_good_steward_page(), encoding="utf-8")
    (SITE_DIR / "build-walkthrough.html").write_text(build_build_walkthrough_page(), encoding="utf-8")
    (SITE_DIR / "floor-plan-3d.html").write_text(build_floor_plan_3d_page(), encoding="utf-8")
    (SITE_DIR / "addition-assembly.html").write_text(build_addition_assembly_page(), encoding="utf-8")
    _plan_dir = SITE_DIR / "plan-walkthrough"
    _plan_dir.mkdir(parents=True, exist_ok=True)
    (_plan_dir / "index.html").write_text(build_plan_walkthrough_page(), encoding="utf-8")
    (SITE_DIR / "energy-credit.html").write_text(build_energy_credit_page(), encoding="utf-8")
    (SITE_DIR / "site-visit.html").write_text(build_site_visit_page(), encoding="utf-8")
    (SITE_DIR / "pm-dashboard.html").write_text(build_pm_dashboard_page(), encoding="utf-8")
    # Place SEO wave1 + wave2 (unique PlaceSpecs only; shared Maps/BT/badge chrome)
    write_place_seo_wave1()
    write_place_seo_wave2()
    write_locations_page()
    (SITE_DIR / "directories.html").write_text(
        build_meta_redirect("/directory.html", "Directories hub", "The directories hub now lives at"),
        encoding="utf-8",
    )
    (SITE_DIR / "write.html").write_text(build_write_page(), encoding="utf-8")
    (SITE_DIR / "directory.html").write_text(build_directory_hub(), encoding="utf-8")
    (SITE_DIR / "kitchens.html").write_text(
        build_meta_redirect("kitchen.html", "Kitchens directory moved", "The kitchens hub now lives at"),
        encoding="utf-8",
    )
    (SITE_DIR / "plumbing.html").write_text(
        build_meta_redirect("plumber.html", "Plumbing directory moved", "The plumbing hub now lives at"),
        encoding="utf-8",
    )
    # Trailing-slash tool soft-redirects (live /site-visit/ etc. were 404)
    for _slug, _target, _title in (
        ("site-visit", "/site-visit.html", "Site Visit Checklist"),
        ("pm-dashboard", "/pm-dashboard.html", "PM Dashboard"),
        ("energy-credits", "/energy-credit.html", "Energy code credits"),
    ):
        _dir = SITE_DIR / _slug
        _dir.mkdir(parents=True, exist_ok=True)
        (_dir / "index.html").write_text(build_meta_redirect(_target, _title, "This page now lives at"), encoding="utf-8")
    (SITE_DIR / "404.html").write_text(build_404_page(), encoding="utf-8")

    # Steward hubs (P0/P1/P2)
    (SITE_DIR / "permits.html").write_text(build_permits_page(), encoding="utf-8")
    (SITE_DIR / "adu.html").write_text(build_adu_page(), encoding="utf-8")
    (SITE_DIR / "how-we-rank.html").write_text(build_how_we_rank_page(), encoding="utf-8")
    (SITE_DIR / "verify-contractor.html").write_text(build_verify_contractor_page(), encoding="utf-8")
    (SITE_DIR / "shoreline.html").write_text(build_shoreline_hub(), encoding="utf-8")
    (SITE_DIR / "lynnwood.html").write_text(build_lynnwood_hub(), encoding="utf-8")
    (SITE_DIR / "ballard.html").write_text(build_ballard_hub(), encoding="utf-8")
    (SITE_DIR / "magnolia.html").write_text(build_magnolia_hub(), encoding="utf-8")
    (SITE_DIR / "adu-checklist.html").write_text(build_adu_checklist_page(), encoding="utf-8")
    (SITE_DIR / "change-orders.html").write_text(build_change_orders_page(), encoding="utf-8")
    (SITE_DIR / "coastal-waterproofing.html").write_text(build_coastal_waterproofing_page(), encoding="utf-8")
    (SITE_DIR / "hire-questions.html").write_text(build_hire_questions_page(), encoding="utf-8")
    (SITE_DIR / "materials.html").write_text(build_materials_index_page(), encoding="utf-8")
    (SITE_DIR / "contact.html").write_text(build_contact_page(), encoding="utf-8")
    (SITE_DIR / "about.html").write_text(build_about_page(), encoding="utf-8")
    (SITE_DIR / "faq.html").write_text(build_faq_page(), encoding="utf-8")
    (SITE_DIR / "search.html").write_text(build_search_page(), encoding="utf-8")
    (SITE_DIR / "glossary.html").write_text(build_glossary_page(), encoding="utf-8")
    (SITE_DIR / "videos.html").write_text(build_videos_page(), encoding="utf-8")

    # SEO learning hubs + more city hubs + client tools
    (SITE_DIR / "second-story-vs-teardown.html").write_text(build_second_story_vs_teardown_page(), encoding="utf-8")
    (SITE_DIR / "kitchen-remodel-planning.html").write_text(build_kitchen_remodel_planning_page(), encoding="utf-8")
    (SITE_DIR / "bathroom-waterproofing-guide.html").write_text(build_bathroom_waterproofing_guide_page(), encoding="utf-8")
    (SITE_DIR / "hiring-a-contractor.html").write_text(build_hiring_a_contractor_page(), encoding="utf-8")
    (SITE_DIR / "home-addition-planning.html").write_text(build_home_addition_planning_page(), encoding="utf-8")
    (SITE_DIR / "mukilteo.html").write_text(build_mukilteo_hub(), encoding="utf-8")
    (SITE_DIR / "kirkland.html").write_text(build_kirkland_hub(), encoding="utf-8")
    (SITE_DIR / "bothell.html").write_text(build_bothell_hub(), encoding="utf-8")
    (SITE_DIR / "queen-anne.html").write_text(build_queen_anne_hub(), encoding="utf-8")
    (SITE_DIR / "phinney-ridge.html").write_text(build_phinney_ridge_hub(), encoding="utf-8")
    (SITE_DIR / "greenwood.html").write_text(build_greenwood_hub(), encoding="utf-8")
    (SITE_DIR / "lake-forest-park.html").write_text(build_lake_forest_park_hub(), encoding="utf-8")
    (SITE_DIR / "mountlake-terrace.html").write_text(build_mountlake_terrace_hub(), encoding="utf-8")
    (SITE_DIR / "mill-creek.html").write_text(build_mill_creek_hub(), encoding="utf-8")
    (SITE_DIR / "edmonds.html").write_text(build_edmonds_hub(), encoding="utf-8")
    (SITE_DIR / "learn.html").write_text(build_learn_page(), encoding="utf-8")
    (SITE_DIR / "bid-comparison.html").write_text(build_bid_comparison_page(), encoding="utf-8")
    (SITE_DIR / "red-flags-hiring.html").write_text(build_red_flags_hiring_page(), encoding="utf-8")
    (SITE_DIR / "project-timeline.html").write_text(build_project_timeline_page(), encoding="utf-8")
    # Wave 3: region hubs + learning explainers (Ghost OFF — static Board only)
    (SITE_DIR / "seattle.html").write_text(build_seattle_hub(), encoding="utf-8")
    (SITE_DIR / "king-county.html").write_text(build_king_county_hub(), encoding="utf-8")
    (SITE_DIR / "snohomish-county.html").write_text(build_snohomish_county_hub(), encoding="utf-8")
    (SITE_DIR / "final-walkthrough.html").write_text(build_final_walkthrough_page(), encoding="utf-8")
    (SITE_DIR / "bonds-and-insurance.html").write_text(build_bonds_and_insurance_page(), encoding="utf-8")
    (SITE_DIR / "design-build-vs-bid.html").write_text(build_design_build_vs_bid_page(), encoding="utf-8")
    # Wave 4: cost-factor guides + remaining learn pages
    (SITE_DIR / "remodel-cost-factors.html").write_text(build_remodel_cost_factors_page(), encoding="utf-8")
    (SITE_DIR / "kitchen-cost-factors.html").write_text(build_kitchen_cost_factors_page(), encoding="utf-8")
    (SITE_DIR / "bathroom-cost-factors.html").write_text(build_bathroom_cost_factors_page(), encoding="utf-8")
    (SITE_DIR / "addition-cost-factors.html").write_text(build_addition_cost_factors_page(), encoding="utf-8")
    (SITE_DIR / "adu-cost-factors.html").write_text(build_adu_cost_factors_page(), encoding="utf-8")
    (SITE_DIR / "financing-and-draws.html").write_text(build_financing_and_draws_page(), encoding="utf-8")
    (SITE_DIR / "living-through-remodel.html").write_text(build_living_through_remodel_page(), encoding="utf-8")
    (SITE_DIR / "selecting-finishes.html").write_text(build_selecting_finishes_page(), encoding="utf-8")
    (SITE_DIR / "contractor-contract-basics.html").write_text(build_contractor_contract_basics_page(), encoding="utf-8")

    emit_stamp_of_trust_page()
    write_readme(posts)
    write_robots()
    write_ai_txt()
    write_magnolia_embed()
    write_llms_txt()
    write_posts_json(posts)
    write_rss(posts)
    finalize_published_html()
    write_sitemap(posts)
    patch_tool_pages()
    # Plural tool URL was a second indexable copy of the energy worksheet.
    # The worksheet itself stays at tools/energy-credit/ and canonicalizes to the landing page.
    (SITE_DIR / "tools" / "energy-credits").mkdir(parents=True, exist_ok=True)
    (SITE_DIR / "tools" / "energy-credits" / "index.html").write_text(
        build_meta_redirect("/energy-credit.html", "Energy code credits", "The energy code credits page now lives at"),
        encoding="utf-8",
    )
    leftover_methodology = SITE_DIR / "methodology.md"
    if leftover_methodology.exists():
        leftover_methodology.unlink()


    print("Generated:")
    print(f"  additions ranks 2-30: {len(additions)}")
    print(f"  custom-homes ranks 2-15: {len(custom_homes)}")
    print(f"  edmonds-custom-homes: {len(edmonds_custom)}")
    print(f"  kitchen ranks 2-15: {len(kitchen)}")
    print(f"  bathrooms ranks 2-15: {len(bathrooms)}")
    print(f"  commercial ranks 1-15: {len(commercial)}")
    print(f"  spec-homes ranks 1-14: {len(spec_homes)}")
    for slug, _, _, _ in TRADES:
        print(f"  {slug}: {len(trades_data.get(slug, []))} firms")
    print(f"  blog posts: {len(posts)}")
    print(f"  news stories: {len(news)}")
    indexnow_key = ensure_indexnow_key()
    print("  robots.txt + ai.txt + llms.txt + sitemap.xml + posts.json + blog/rss.xml + news/rss.xml + 404.html + write.html written (CNAME left untouched)")
    print(f"  IndexNow key hosted at /{indexnow_key}.txt (preserved via .well-known/indexnow-key.txt)")
    if args.indexnow or os.environ.get("INDEXNOW_PING") == "1":
        ping_indexnow()
    finalize_published_html()
    write_search_index()
    print("Done.")


if __name__ == "__main__":
    main()
