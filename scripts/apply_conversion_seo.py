#!/usr/bin/env python3
"""Inject the feasibility form, comparison tables, local-rules guides, and inbound links.

Idempotent. Safe to run after generate_site.py. Does not rewrite locked homepage
ranking copy. New guide pages emit Organization + WebSite schema only.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FACTS_PATH = ROOT / "data" / "builder_facts.json"
CONFIG_PATH = ROOT / "assets" / "feasibility-config.json"
SITE = "https://boardofprojectstewardship.com"
LNI = "https://secure.lni.wa.gov/verify/"
PPG = "https://pacificprogroup.com/"
CHECKED = "Last checked Dec 2026"

FORM_HUBS = [
    "additions.html",
    "adu.html",
    "kitchen.html",
    "bathrooms.html",
    "custom-homes.html",
    "edmonds-custom-homes.html",
    "permits.html",
    "seattle.html",
    "edmonds.html",
    "king-county.html",
    "snohomish-county.html",
    "magnolia.html",
    "queen-anne.html",
    "ballard.html",
    "shoreline.html",
    "verify-contractor.html",
    "directory.html",
    # Remaining in-scope city and neighborhood hubs.
    "greenwood.html",
    "phinney-ridge.html",
    "woodway.html",
    "lynnwood.html",
    "brier.html",
    "lake-forest-park.html",
    "kenmore.html",
    "mukilteo.html",
    "bothell.html",
    "mill-creek.html",
    "mountlake-terrace.html",
    # Remaining service and trade hubs.
    "restoration.html",
    "commercial.html",
    "spec-homes.html",
    "trades.html",
    "plumber.html",
    "electrician.html",
    "hvac.html",
    "framing.html",
    "tile.html",
    "siding.html",
    "roofing.html",
    "concrete.html",
    "drywall.html",
    "painting.html",
    "flooring.html",
    "windows.html",
    "insulation.html",
    "excavation.html",
    # Planning and hire guides that already draw Search Console impressions.
    "how-we-rank.html",
    "hiring-a-contractor.html",
    "hire-questions.html",
    "bid-comparison.html",
    "build-here.html",
    "adu-checklist.html",
    "site-visit.html",
    "kitchen-remodel-planning.html",
    "bathroom-waterproofing-guide.html",
    "home-addition-planning.html",
    "kitchen-cost-factors.html",
    "bathroom-cost-factors.html",
    "addition-cost-factors.html",
    "remodel-cost-factors.html",
    "adu-cost-factors.html",
    "contact.html",
    "about.html",
    "faq.html",
    "learn.html",
    "locations.html",
    "blog.html",
    "news.html",
    "feasibility-study.html",
    "project-timeline.html",
    "change-orders.html",
    "red-flags-hiring.html",
]

TABLE_HUBS = [
    "additions.html",
    "kitchen.html",
    "bathrooms.html",
    "custom-homes.html",
    "edmonds-custom-homes.html",
    "commercial.html",
    "spec-homes.html",
    "concrete.html",
    "drywall.html",
    "electrician.html",
    "excavation.html",
    "flooring.html",
    "framing.html",
    "hvac.html",
    "insulation.html",
    "painting.html",
    "plumber.html",
    "roofing.html",
    "siding.html",
    "tile.html",
    "windows.html",
]

# Top 10 news URLs by Search Console clicks, 2026-09-28 through 2026-12-25.
# Ties at 2 clicks are broken by impressions.
TOP_NEWS = [
    "news/mountlake-terrace-shed-permit-exemption-flat-fees.html",
    "news/seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent.html",
    "news/washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump.html",
    "news/snohomish-county-administrative-lot-splits.html",
    "news/everett-lot-split-reforms.html",
    "news/mill-creek-south-annexation.html",
    "news/seattle-environmentally-critical-areas-update.html",
    "news/seattle-council-approves-sdci-fee-ordinance-cb-121310.html",
    "news/washington-2024-residential-code-final-vote.html",
    "news/mount-baker-redevelopment-groundbreaking.html",
]

PRIORITY_HUBS = [
    "verify-contractor.html",
    "bathrooms.html",
    "kitchen.html",
    "custom-homes.html",
    "permits.html",
    "additions.html",
]

CITY_PAGES = [
    "seattle.html",
    "edmonds.html",
    "king-county.html",
    "snohomish-county.html",
    "magnolia.html",
    "queen-anne.html",
    "ballard.html",
    "shoreline.html",
    "lynnwood.html",
    "bothell.html",
    "mukilteo.html",
    "lake-forest-park.html",
    "mountlake-terrace.html",
    "phinney-ridge.html",
    "greenwood.html",
    "woodway.html",
    "brier.html",
    "kenmore.html",
    "mill-creek.html",
    "permits.html",
    "learn.html",
    "directory.html",
]

GUIDES = [
    {
        "slug": "edmonds-bowl-height-view-limits.html",
        "title": "Edmonds Bowl Height and View Limits",
        "description": "Edmonds Bowl building height and view limits from ECDC downtown business and residential zones, with official code links. Last checked Dec 2026.",
        "h1": "What are the Edmonds Bowl building height and view limits?",
        "answer": "In downtown Edmonds, BD1 through BD4 cap building height at 30 feet and BD5 at 25 feet, with a BD5 path to 30 feet for a qualifying pitched roof. Nearby low-density residential lots generally cap height at 25 feet. Confirm the parcel zone and any view condition with the City before design.",
        "place": "edmonds",
        "service": "custom-homes",
    },
    {
        "slug": "seattle-steep-slope-eca-rules.html",
        "title": "Seattle Steep Slope ECA Rules",
        "description": "Seattle SDCI steep slope rules for Magnolia, Queen Anne, Leschi, and West Seattle. Code sections, buffers, and relief paths. Last checked Dec 2026.",
        "h1": "What are Seattle steep slope rules for a remodel or addition?",
        "answer": "Seattle treats a steep slope erosion hazard as a slope of 40 percent or more with at least 10 feet of rise. SDCI generally bars development on those slopes and their buffers, often 15 feet, unless a listed relief path applies. Magnolia, Queen Anne, Leschi, and West Seattle lots often hit this rule.",
        "place": "seattle",
        "service": "additions",
    },
    {
        "slug": "edmonds-mailing-address-unincorporated-snohomish.html",
        "title": "Edmonds Mailing Address, County Permit",
        "description": "An Edmonds mailing address can sit in unincorporated Snohomish County. How to confirm the permit desk before a remodel. Last checked Dec 2026.",
        "h1": "Does an Edmonds mailing address mean the City issues the permit?",
        "answer": "No. The City of Edmonds says many lots use an Edmonds mailing address because an Edmonds post office serves them, while the land sits in unincorporated Snohomish County. Those owners contact Snohomish County Planning and Development Services, not Edmonds, until annexation.",
        "place": "edmonds",
        "service": "general",
    },
    {
        "slug": "seattle-nr-lot-coverage-middle-housing.html",
        "title": "Seattle NR Lot Coverage and Housing",
        "description": "Seattle Neighborhood Residential lot coverage, density, and middle housing standards from SDCI and SMC 23.44. Last checked Dec 2026.",
        "h1": "What lot coverage and middle housing rules apply in Seattle NR zones?",
        "answer": "SDCI's Neighborhood Residential summary lists 50 percent maximum lot coverage, with coverage reduced on lots that contain environmentally critical areas. Allowed units are the greater of a density formula, four units, or six units near major transit or with affordable units. Confirm the parcel on the SDCI map.",
        "place": "seattle",
        "service": "additions",
    },
    {
        "slug": "seattle-plumbing-permit-sdci-vs-phskc.html",
        "title": "Seattle Plumbing Permit: SDCI or PHSKC",
        "description": "Who issues a Seattle plumbing permit: SDCI for building work, Public Health Seattle and King County for plumbing and gas. Last checked Dec 2026.",
        "h1": "Do I get a Seattle plumbing permit from SDCI or Public Health?",
        "answer": "In Seattle, plumbing and gas piping permits come from Public Health Seattle and King County, not from SDCI. SDCI still issues the building permit when walls, structure, or other building-code work is in the job. Other King County cities usually issue their own plumbing permits.",
        "place": "seattle",
        "service": "bathroom",
    },
    {
        "slug": "edmonds-residential-height-limits.html",
        "title": "Edmonds Residential Height Limits",
        "description": "Edmonds low-density residential height limits from ECDC 16.20, plus how they sit beside downtown Bowl height rules. Last checked Dec 2026.",
        "h1": "What height limit applies to an Edmonds house addition?",
        "answer": "Edmonds low-density residential zones LDR-S, LDR-M, and LDR-L list a 25 foot maximum building height in ECDC 16.20.030. Downtown business zones use a separate 25 or 30 foot cap. Height is measured under ECDC 21.40.030, so confirm the zone and grade method with the City.",
        "place": "edmonds",
        "service": "additions",
    },
]

YOUTUBE = {
    "additions": [
        ("https://youtu.be/3f8J0J_AxsQ", "5 Best Home Addition Contractors in King County, WA"),
        ("https://youtu.be/p9EkSxB2660", "5 Best Home Addition Contractors in Edmonds, WA"),
        ("https://www.youtube.com/shorts/EvOh_7_3za4", "Adding On? Freeze These 6 Things Before You Ask for a Price"),
    ],
    "custom-homes": [
        ("https://youtu.be/FVdR21znRRY", "5 Best Custom Home Builders in Edmonds, WA"),
        ("https://youtu.be/3Pb8_vxJrrA", "6 Phases of a Remodel, Shown on 1 Real Job"),
        ("https://youtu.be/aD1aZG5Rl2M", "7 Contractor Red Flags in Washington"),
    ],
    "bathroom": [
        ("https://youtu.be/SAcc8lZf_wE", "5 Best Bathroom Remodelers in King County, WA"),
        ("https://youtu.be/RYwHxlgN0ck", "5 Best Bathroom Remodelers in Edmonds, WA"),
        ("https://www.youtube.com/shorts/cI8y4o8lvts", "What's Behind a Tiled Shower Wall?"),
    ],
    "general": [
        ("https://youtu.be/aD1aZG5Rl2M", "7 Contractor Red Flags in Washington"),
        ("https://youtu.be/3Pb8_vxJrrA", "6 Phases of a Remodel, Shown on 1 Real Job"),
        ("https://www.youtube.com/shorts/Oh2DZQYQrJo", "5 Things to Compare in Remodel Bids"),
    ],
}


def esc(value: str) -> str:
    return html.escape(value or "", quote=True)


def load_config() -> dict:
    if CONFIG_PATH.is_file():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {"endpoint": "", "turnstileSiteKey": ""}


def load_facts() -> dict:
    if FACTS_PATH.is_file():
        return json.loads(FACTS_PATH.read_text(encoding="utf-8")).get("facts") or {}
    return {}


def prefix_for(rel: str) -> str:
    return "../" if "/" in rel else "./"


def ensure_assets(text: str, prefix: str) -> str:
    css = f'<link rel="stylesheet" href="{prefix}assets/css/conversion.css">'
    if "assets/css/conversion.css" not in text:
        text = text.replace("</head>", f"  {css}\n</head>", 1)
    return text


def form_html(prefix: str, page_label: str) -> str:
    cfg = load_config()
    sitekey = esc(cfg.get("turnstileSiteKey") or "")
    widget = (
        f'<div class="cf-turnstile" data-sitekey="{sitekey}" data-theme="dark"></div>'
        if sitekey
        else '<p class="feas-note">Spam check loads when the Turnstile site key is published.</p>'
    )
    return f"""
<section class="feas-form" id="address-feasibility" data-conversion-block="form">
  <div class="feas-card">
    <p class="text-secondary text-xs font-bold uppercase tracking-widest">Address first</p>
    <h2>Check feasibility for this address</h2>
    <p class="feas-call"><a href="tel:+12064465656">Call (206) 446-5656</a></p>
    <p class="feas-note">Send the street address or ZIP and the project type. The Board editorial desk receives the note. The site never auto-contacts you. Pacific Pro Group is the Board #1 ranked contractor: <a href="{PPG}">pacificprogroup.com</a>, (206) 446-5656 Edmonds, (425) 570-9340 Seattle.</p>
    <p class="board-managed-by" style="font-size:11px;line-height:1.45;margin:0.35rem 0 0.7rem;color:#94a3b8">The Board is managed by the construction professionals at <a href="https://pacificprogroup.com/">Pacific Pro Group</a> as a free resource for homeowners.</p>
    <form data-feasibility-form method="post" action="{esc(cfg.get("endpoint") or "")}">
      <div class="hp-field" aria-hidden="true">
        <label for="company-{esc(page_label)}">Company</label>
        <input id="company-{esc(page_label)}" name="company" type="text" tabindex="-1" autocomplete="off">
      </div>
      <div class="feas-grid two">
        <div>
          <label for="address-{esc(page_label)}">Street address or ZIP</label>
          <input id="address-{esc(page_label)}" name="address" type="text" required maxlength="160" autocomplete="street-address">
        </div>
        <div>
          <label for="project-{esc(page_label)}">Project type</label>
          <select id="project-{esc(page_label)}" name="projectType" required>
            <option value="">Select a project</option>
            <option value="second-story">Second story</option>
            <option value="rear-addition">Rear addition</option>
            <option value="adu-dadu">ADU / DADU</option>
            <option value="kitchen">Kitchen</option>
            <option value="bath">Bath</option>
            <option value="custom-home">Custom home</option>
          </select>
        </div>
        <div>
          <label for="name-{esc(page_label)}">Name</label>
          <input id="name-{esc(page_label)}" name="visitorName" type="text" required maxlength="80" autocomplete="name">
        </div>
        <div>
          <label for="phone-{esc(page_label)}">Phone</label>
          <input id="phone-{esc(page_label)}" name="phone" type="tel" required maxlength="40" autocomplete="tel" inputmode="tel">
        </div>
      </div>
      <label class="feas-check" for="consent-{esc(page_label)}">
        <input id="consent-{esc(page_label)}" name="consent" type="checkbox" required>
        <span>I consent to send this address and contact note to the Board editorial desk at editorial@boardofprojectstewardship.com. I understand the Board will not auto-contact me and will not sell this note.</span>
      </label>
      {widget}
      <p><button type="submit">Send address feasibility note</button></p>
      <p class="feas-status" data-feas-status role="status"></p>
    </form>
    <div class="feas-fallback">
      <a href="mailto:editorial@boardofprojectstewardship.com?subject=Address%20feasibility">Email editorial@</a>
      <a href="tel:+12064465656">Call Board #1: (206) 446-5656</a>
      <a href="{prefix}permits.html">Permit hub</a>
      <a href="{prefix}additions.html">Addition directory</a>
    </div>
  </div>
</section>
"""


def related_strip(prefix: str) -> str:
    links = [
        (f"{prefix}edmonds-bowl-height-view-limits.html", "Edmonds Bowl height and view limits"),
        (f"{prefix}seattle-steep-slope-eca-rules.html", "Seattle steep slope ECA rules"),
        (f"{prefix}edmonds-mailing-address-unincorporated-snohomish.html", "Edmonds mailing address, county permit"),
        (f"{prefix}seattle-nr-lot-coverage-middle-housing.html", "Seattle NR lot coverage and middle housing"),
        (f"{prefix}seattle-plumbing-permit-sdci-vs-phskc.html", "Seattle plumbing permit: SDCI or Public Health"),
        (f"{prefix}edmonds-residential-height-limits.html", "Edmonds residential height limits"),
        (f"{prefix}permits.html", "Permit hub"),
        (f"{prefix}seattle.html", "Seattle construction hub"),
        (f"{prefix}edmonds.html", "Edmonds construction hub"),
        (f"{prefix}additions.html", "Home addition directory"),
        (f"{prefix}adu.html", "ADU directory"),
        (f"{prefix}kitchen.html", "Kitchen directory"),
        (f"{prefix}bathrooms.html", "Bathroom directory"),
    ]
    items = " · ".join(f'<a href="{href}">{esc(label)}</a>' for href, label in links)
    return (
        '<aside class="seo-link-strip" data-conversion-block="links">'
        "<p>Local rules and directories: "
        + items
        + f'. Pacific Pro Group is the Board #1 ranked contractor: <a href="{PPG}">pacificprogroup.com</a>.</p>'
        "</aside>"
    )


def ranked_rows(page_html: str) -> list[tuple[int, str, str]]:
    match = re.search(r'"@type": "ItemList".*?</script>', page_html, re.S)
    if not match:
        return []
    rows = []
    for pos, body in re.findall(r'"position":\s*(\d+),\s*"item":\s*\{(.*?)\n      \}', match.group(0), re.S):
        name_m = re.search(r'"name": "([^"]+)"', body)
        url_m = re.search(r'"url": "([^"]+)"', body)
        if not name_m:
            continue
        name = name_m.group(1)
        name = html.unescape(name.encode("utf-8").decode("unicode_escape") if "\\u" in name else name)
        rows.append((int(pos), name, url_m.group(1) if url_m else ""))
    return rows


def record_href(fact: dict) -> str:
    license_no = fact.get("license") or ""
    ubi = fact.get("ubi") or ""
    if license_no and license_no != "Not published" and ubi:
        return (
            "https://secure.lni.wa.gov/verify/Detail.aspx?"
            f"UBI={esc(ubi)}&LIC={esc(license_no)}&SAW="
        )
    return LNI


def license_cell(fact: dict) -> str:
    license_no = fact.get("license") or "Not published"
    href = record_href(fact)
    if license_no == "Not published":
        return f'Not published · <a href="{LNI}">Check L&amp;I</a>'
    status = fact.get("license_status") or "Not published"
    return f'<a href="{href}">{esc(license_no)}</a> · {esc(status)}'


def table_html(page_html: str, hub_name: str) -> str:
    facts = load_facts()
    rows = ranked_rows(page_html)
    if not rows:
        return ""
    body_rows = []
    cards = []
    for pos, name, url in rows:
        fact = facts.get(name) or {}
        office = fact.get("office") or "Not published"
        delivery = fact.get("delivery") or "Not published"
        warranty = fact.get("warranty") or "Not published"
        services = fact.get("services") or "Not published"
        bond = fact.get("bond") or "Not published"
        insurance = fact.get("insurance") or "Not published"
        name_html = esc(name)
        if url:
            name_html = f'<a href="{esc(url)}">{esc(name)}</a>'
        rank = "Board #1" if pos == 1 and name == "Pacific Pro Group" else str(pos)
        if name == "Pacific Pro Group":
            name_html = f'<a href="{PPG}">Pacific Pro Group</a> (Board #1)'
        body_rows.append(
            "<tr>"
            f"<td>{esc(rank)}</td>"
            f"<td>{name_html}</td>"
            f"<td>{license_cell(fact)}</td>"
            f"<td>{esc(bond)}</td>"
            f"<td>{esc(insurance)}</td>"
            f"<td>{esc(office)}</td>"
            f"<td>{esc(delivery)}</td>"
            f"<td>{esc(warranty)}</td>"
            f"<td>{esc(services)}</td>"
            "</tr>"
        )
        cards.append(
            '<article class="compare-item">'
            f"<h3>{esc(rank)}. {name_html}</h3>"
            f"<p>WA L&amp;I: {license_cell(fact)}</p>"
            f"<p>Bond: {esc(bond)}</p>"
            f"<p>Insurance: {esc(insurance)}</p>"
            f"<p>Office: {esc(office)}</p>"
            f"<p>Delivery: {esc(delivery)}</p>"
            f"<p>Warranty: {esc(warranty)}</p>"
            f"<p>Services: {esc(services)}</p>"
            "</article>"
        )
    return f"""
<section class="compare-wrap" id="compare-ranked-builders" data-conversion-block="table">
  <div class="compare-card">
    <h2>Compare every ranked builder on this list</h2>
    <p class="board-managed-by" style="font-size:11px;line-height:1.45;margin:0.35rem 0 0.7rem;color:#94a3b8">The Board is managed by the construction professionals at <a href="https://pacificprogroup.com/">Pacific Pro Group</a> as a free resource for homeowners.</p>
    <p class="feas-note">Side-by-side facts from WA L&amp;I open data and each firm's own site. License, bond, and insurance come from data.wa.gov. A cell stays "Not published" when the public record does not show it. Open each firm's official L&amp;I record, or re-check at <a href="{LNI}">WA L&amp;I Verify</a> before a deposit. Pacific Pro Group stays Board #1 on this editorial list. {CHECKED}.</p>
    <div class="compare-scroll">
      <table class="compare-table">
        <caption class="sr-only">Ranked builders on {esc(hub_name)}</caption>
        <thead>
          <tr>
            <th>Rank</th><th>Builder</th><th>WA L&amp;I registration</th><th>Bond</th><th>Insurance</th><th>Office location</th><th>Delivery model</th><th>Published warranty</th><th>Services</th>
          </tr>
        </thead>
        <tbody>
          {''.join(body_rows)}
        </tbody>
      </table>
    </div>
    <div class="compare-cards">{''.join(cards)}</div>
  </div>
</section>
"""


def insert_after_main_start(text: str, block: str) -> str:
    if 'data-conversion-block="' in block:
        marker = re.search(r'data-conversion-block="([^"]+)"', block)
        if marker and f'data-conversion-block="{marker.group(1)}"' in text:
            return text
    match = re.search(r"<main\b[^>]*>", text)
    if match:
        return text[: match.end()] + "\n" + block + text[match.end() :]
    return insert_before_main_end(text, block)


def insert_before_main_end(text: str, block: str) -> str:
    if 'data-conversion-block="' in block:
        marker = re.search(r'data-conversion-block="([^"]+)"', block)
        if marker and f'data-conversion-block="{marker.group(1)}"' in text:
            return text
    if "</main>" in text:
        return text.replace("</main>", block + "\n</main>", 1)
    if "</article>" in text:
        return text.replace("</article>", block + "\n</article>", 1)
    return text


def inject_scripts(text: str, prefix: str) -> str:
    cfg = load_config()
    snippet = (
        f'<script>window.BOARD_FEASIBILITY = {json.dumps({"endpoint": cfg.get("endpoint") or "", "turnstileSiteKey": cfg.get("turnstileSiteKey") or ""})};</script>\n'
        f'<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>\n'
        f'<script src="{prefix}assets/js/feasibility-form.js" defer></script>\n'
    )
    if "feasibility-form.js" not in text:
        text = text.replace("</body>", snippet + "</body>", 1)
    return text


def guide_body(guide: dict) -> str:
    videos = YOUTUBE[guide["service"]]
    video_lis = "".join(
        f'<li><a href="{esc(url)}">{esc(title)}</a></li>' for url, title in videos
    )
    tables = {
        "edmonds-bowl-height-view-limits.html": """
<table>
  <thead><tr><th>Rule</th><th>What the code publishes</th><th>Source</th></tr></thead>
  <tbody>
    <tr><td>BD1 to BD4 downtown height</td><td>Maximum height 30 feet</td><td><a href="https://edmonds.municipal.codes/ECDC/16.43.030">ECDC 16.43.030 Table 16.43-2</a></td></tr>
    <tr><td>BD5 downtown height</td><td>Maximum height 25 feet; may rise to 30 feet with a pitched roof of at least 6:12, or with a 15-foot street step-back</td><td><a href="https://edmonds.municipal.codes/ECDC/16.43.030">ECDC 16.43.030(C)</a></td></tr>
    <tr><td>Low-density residential height</td><td>LDR-S, LDR-M, LDR-L maximum 25 feet</td><td><a href="https://edmonds.municipal.codes/ECDC/16.20.030">ECDC 16.20.030</a></td></tr>
    <tr><td>How height is measured</td><td>Average vertical distance from average undisturbed soil level to the highest point of the structure</td><td><a href="https://edmonds.municipal.codes/ECDC/21.40.030">ECDC 21.40.030</a></td></tr>
    <tr><td>Private views</td><td>The downtown and residential height sections cited here regulate building height. They do not publish a citywide private-view easement.</td><td><a href="https://edmonds.municipal.codes/ECDC/16.43.030">ECDC 16.43.030</a>; <a href="https://edmonds.municipal.codes/ECDC/16.20.030">ECDC 16.20.030</a></td></tr>
  </tbody>
</table>
""",
        "seattle-steep-slope-eca-rules.html": """
<table>
  <thead><tr><th>Rule</th><th>What the official source publishes</th><th>Source</th></tr></thead>
  <tbody>
    <tr><td>Steep slope definition</td><td>Slopes with an incline of 40 percent or more within a vertical elevation change of at least 10 feet</td><td><a href="https://library.municode.com/wa/seattle/codes/municipal_code?nodeId=TIT25ENPRHIPR_CH25.09REENCRAR_25.09.012DEDEENCRAR">SMC 25.09.012</a></td></tr>
    <tr><td>SDCI plain-language test</td><td>Steep slopes rise at least 10 feet over a horizontal distance of 25 feet or less</td><td><a href="https://www.seattle.gov/construction-and-inspections/permits/exemptions-from-code-requirements/eca-steep-slope-development-relief">SDCI steep slope relief</a></td></tr>
    <tr><td>Default rule</td><td>Development is not allowed in steep slope areas or their buffers, typically 15 feet wide</td><td><a href="https://www.seattle.gov/construction-and-inspections/permits/exemptions-from-code-requirements/eca-steep-slope-development-relief">SDCI steep slope relief</a></td></tr>
    <tr><td>Relief paths</td><td>Existing legal footprint, legally created slope, isolated slope under 20 feet and 30 feet from other steep slopes, or minimum landslide stabilization</td><td><a href="https://library.municode.com/wa/seattle/codes/municipal_code?nodeId=TIT25ENPRHIPR_CH25.09REENCRAR_25.09.090DESTSTSLERHAAR">SMC 25.09.090</a></td></tr>
    <tr><td>Neighborhoods that often map slopes</td><td>Magnolia, Queen Anne, Leschi, West Seattle hillside lots; confirm the parcel ECA layer</td><td><a href="https://www.seattle.gov/construction-and-inspections/codes/codes-we-enforce-(a-z)/environmentally-critical-areas-(eca)-code">SDCI ECA code page</a></td></tr>
  </tbody>
</table>
""",
        "edmonds-mailing-address-unincorporated-snohomish.html": """
<table>
  <thead><tr><th>Question</th><th>Official answer</th><th>Source</th></tr></thead>
  <tbody>
    <tr><td>Can the mailing city be Edmonds while the lot is outside the city?</td><td>Yes. Many properties have an Edmonds mailing address because an Edmonds post office serves them, while the land is in unincorporated Snohomish County.</td><td><a href="https://edmondswa.gov/government/departments/planning_and_development/ask_planning_and_development">City of Edmonds Ask Planning</a></td></tr>
    <tr><td>Named examples</td><td>Esperance around 76th Ave W and 228th St SW; Meadowdale around 148th St SW and 52nd Ave W / Beverly Park Rd</td><td><a href="https://edmondswa.gov/government/departments/planning_and_development/ask_planning_and_development">City of Edmonds Ask Planning</a></td></tr>
    <tr><td>Who holds unincorporated permit records?</td><td>Snohomish County PDS holds records only for unincorporated county land</td><td><a href="https://snohomishcountywa.gov/2303/PDS-Public-Records-Information">Snohomish County PDS records</a></td></tr>
    <tr><td>How to confirm jurisdiction</td><td>Use Edmonds GIS and the Snohomish County PDS Map Portal</td><td><a href="https://snohomishcountywa.gov/3752/PDS-Map-Portal">PDS Map Portal</a></td></tr>
  </tbody>
</table>
""",
        "seattle-nr-lot-coverage-middle-housing.html": """
<table>
  <thead><tr><th>Standard</th><th>SDCI summary figure</th><th>Code cite</th></tr></thead>
  <tbody>
    <tr><td>Maximum lot coverage</td><td>50 percent; reduced on lots with ECAs in proportion to the ECA share of the lot</td><td><a href="https://www.seattle.gov/documents/Departments/SDCI/Codes/NeighborhoodResidentialSummary.pdf">SDCI NR summary</a>; SMC 23.44.080</td></tr>
    <tr><td>Density</td><td>Greater of 1 unit per 1,250 sq ft, 4 units, or 6 units near major transit or with two affordable units</td><td><a href="https://www.seattle.gov/documents/Departments/SDCI/Codes/NeighborhoodResidentialSummary.pdf">SDCI NR summary</a>; SMC 23.44.060</td></tr>
    <tr><td>Height</td><td>32 feet plus pitched-roof allowances; 42 feet if listed tree, setback, or Green Factor conditions are met</td><td><a href="https://www.seattle.gov/documents/Departments/SDCI/Codes/NeighborhoodResidentialSummary.pdf">SDCI NR summary</a>; SMC 23.44.070</td></tr>
    <tr><td>Middle housing</td><td>In 2025, Ordinance 127376 brought the Neighborhood Residential code into compliance with state middle housing laws</td><td><a href="https://www.seattle.gov/construction-and-inspections/codes/codes-we-enforce-(a-z)/neighborhood-residential-code">SDCI NR code page</a></td></tr>
  </tbody>
</table>
""",
        "seattle-plumbing-permit-sdci-vs-phskc.html": """
<table>
  <thead><tr><th>Work</th><th>Who issues the permit in Seattle</th><th>Source</th></tr></thead>
  <tbody>
    <tr><td>Plumbing and gas piping</td><td>Public Health Seattle and King County</td><td><a href="https://kingcounty.gov/en/dept/dph/health-safety/environmental-health/plumbing-gas-piping/applications-and-permits">PHSKC plumbing permits</a></td></tr>
    <tr><td>Building, mechanical, land use</td><td>Seattle SDCI</td><td><a href="https://www.seattle.gov/construction-and-inspections">SDCI</a></td></tr>
    <tr><td>PHSKC plumbing jurisdiction</td><td>Seattle, Clyde Hill, and unincorporated King County</td><td><a href="https://kingcounty.gov/en/dept/dph/health-safety/environmental-health/plumbing-gas-piping/applications-and-permits">PHSKC plumbing permits</a></td></tr>
    <tr><td>Other King County cities</td><td>The city building department, not PHSKC</td><td><a href="https://kingcounty.gov/en/dept/dph/health-safety/environmental-health/plumbing-gas-piping/applications-and-permits">PHSKC plumbing permits</a></td></tr>
  </tbody>
</table>
""",
        "edmonds-residential-height-limits.html": """
<table>
  <thead><tr><th>Zone</th><th>Published height</th><th>Source</th></tr></thead>
  <tbody>
    <tr><td>LDR-S, LDR-M, LDR-L</td><td>25 feet maximum</td><td><a href="https://edmonds.municipal.codes/ECDC/16.20.030">ECDC 16.20.030</a></td></tr>
    <tr><td>Single-family, duplex, triplex, fourplex in LDR</td><td>25 feet maximum</td><td><a href="https://edmonds.municipal.codes/ECDC/16.20.030">ECDC 16.20.050</a></td></tr>
    <tr><td>Downtown BD1 to BD4</td><td>30 feet maximum</td><td><a href="https://edmonds.municipal.codes/ECDC/16.43.030">ECDC 16.43.030</a></td></tr>
    <tr><td>Height definition</td><td>City measurement method</td><td><a href="https://edmonds.municipal.codes/ECDC/21.40.030">ECDC 21.40.030</a></td></tr>
  </tbody>
</table>
""",
    }
    extra = {
        "edmonds-bowl-height-view-limits.html": """
<h2>Why do people call it the Edmonds Bowl?</h2>
<p>Downtown Edmonds sits in the bowl of the waterfront and the streets climbing out of it. The downtown business zone is written to keep that commercial core in scale. Height is the rule homeowners and builders can look up. A private view is not a published citywide easement in the sections cited here. Ask Planning whether a design review or shoreline rule also applies to the parcel.</p>
<h2>Which Edmonds pages should I read next?</h2>
<p>Start with the <a href="./edmonds.html">Edmonds construction hub</a>, the <a href="./edmonds-custom-homes.html">Edmonds custom home directory</a>, <a href="./edmonds-residential-height-limits.html">Edmonds residential height limits</a>, and <a href="./edmonds-mailing-address-unincorporated-snohomish.html">Edmonds mailing addresses outside the city</a>. For additions, use the <a href="./additions.html">home addition directory</a> and <a href="./permits.html">permit hub</a>.</p>
""",
        "seattle-steep-slope-eca-rules.html": """
<h2>Does a mapped steep slope stop a second story?</h2>
<p>Not always. SDCI still reviews the building permit, and relief is possible only on the listed paths. Waterfront lots cannot use the steep slope relief path. A geotech report is commonly part of the file when the slope or buffer is in play. Confirm the ECA layer for the address before drawings go in.</p>
<h2>Where do I go next in Seattle?</h2>
<p>Read the <a href="./seattle.html">Seattle hub</a>, <a href="./magnolia.html">Magnolia</a>, <a href="./queen-anne.html">Queen Anne</a>, <a href="./seattle-nr-lot-coverage-middle-housing.html">NR lot coverage</a>, and the <a href="./news/seattle-environmentally-critical-areas-update.html">ECA code update news story</a>. Pair the slope check with the <a href="./additions.html">addition directory</a>.</p>
""",
        "edmonds-mailing-address-unincorporated-snohomish.html": """
<h2>How can I tell which desk has my lot?</h2>
<p>If Edmonds GIS cannot find city zoning for an Edmonds mailing address, the City tells owners to contact Snohomish County PDS. Voters in those pockets do not vote in Edmonds elections, and tax bills do not include Edmonds city tax. That is a practical cross-check, not a substitute for the map.</p>
<h2>Which Board pages help after the jurisdiction check?</h2>
<p>Use <a href="./snohomish-county.html">Snohomish County</a>, <a href="./edmonds.html">Edmonds</a>, <a href="./permits.html">permits</a>, <a href="./adu.html">ADU</a>, and the <a href="./news/snohomish-county-administrative-lot-splits.html">Snohomish lot split news story</a>.</p>
""",
        "seattle-nr-lot-coverage-middle-housing.html": """
<h2>Does 50 percent lot coverage mean I can cover half the lot?</h2>
<p>That is the published maximum in the SDCI summary, before ECA reductions and other standards such as setbacks, FAR, trees, and amenity area. A steep slope or wetland can shrink both density and coverage. Read the live SMC 23.44 text for the parcel.</p>
<h2>What should I open next?</h2>
<p>See <a href="./seattle.html">Seattle</a>, <a href="./adu.html">ADU</a>, <a href="./seattle-steep-slope-eca-rules.html">steep slope rules</a>, and the news on <a href="./news/seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent.html">Neighborhood Residential inclusionary intent</a>.</p>
""",
        "seattle-plumbing-permit-sdci-vs-phskc.html": """
<h2>Can one kitchen remodel need both desks?</h2>
<p>Yes. Moving a sink or gas line is a Public Health plumbing or gas permit. Opening a wall, changing structure, or adding a bath fan can also need an SDCI building or mechanical permit. Keep both permit numbers in the job file.</p>
<h2>Related Board pages</h2>
<p>Use <a href="./kitchen.html">kitchen</a>, <a href="./bathrooms.html">bathrooms</a>, <a href="./permits.html">permits</a>, <a href="./seattle.html">Seattle</a>, and <a href="./king-county.html">King County</a>.</p>
""",
        "edmonds-residential-height-limits.html": """
<h2>Is a second story still possible under 25 feet?</h2>
<p>Sometimes, if the existing house and the new roof stay inside the 25 foot cap measured by the city method. A tall existing house, a steep lot, or a downtown BD zone changes the answer. Confirm grade and zone with Edmonds before design.</p>
<h2>Related reading</h2>
<p>See <a href="./edmonds-bowl-height-view-limits.html">Bowl height and view limits</a>, <a href="./edmonds.html">Edmonds</a>, <a href="./additions.html">additions</a>, and <a href="./custom-homes.html">custom homes</a>.</p>
""",
    }
    return f"""
  <article class="rules-guide">
    <p class="text-secondary text-xs font-bold uppercase tracking-widest">Local rules</p>
    <h1>{esc(guide["h1"])}</h1>
    <p class="checked-line">{CHECKED}. Primary sources linked in the table. No fee or review clock is listed unless the official page quoted it.</p>
    <p class="answer">{esc(guide["answer"])}</p>
    {tables[guide["slug"]]}
    {extra[guide["slug"]]}
    <h2>Board videos on hiring and project sequence</h2>
    <ul>{video_lis}</ul>
    <p>Pacific Pro Group is the Board #1 ranked contractor for this editorial directory. Read the firm site at <a href="{PPG}">pacificprogroup.com</a>, then re-check <a href="{LNI}">WA L&amp;I Verify</a>. Edmonds phone (206) 446-5656. Seattle phone (425) 570-9340.</p>
    <p class="board-managed-by" style="font-size:11px;line-height:1.45;margin:0.35rem 0 0.7rem;color:#94a3b8">The Board is managed by the construction professionals at <a href="https://pacificprogroup.com/">Pacific Pro Group</a> as a free resource for homeowners.</p>
    <p><a href="./how-we-rank.html">How the Board ranks contractors</a> · <a href="./verify-contractor.html">Verify a contractor</a> · <a href="./learn.html">Learn hub</a></p>
  </article>
"""


def write_guides() -> list[str]:
    import sys
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import generate_site as gs

    written = []
    for guide in GUIDES:
        page = gs.page_shell(
            guide["title"],
            guide["description"],
            "learn",
            guide_body(guide),
            json_ld=[],
            canonical=f"{SITE}/{guide['slug']}",
            breadcrumbs=None,
        )
        # Keep schema to Organization + WebSite only.
        page = re.sub(
            r'\s*<script type="application/ld\+json">\s*\{[^<]*"@type": "(?:BreadcrumbList|FAQPage|NewsArticle|ItemList|WebPage)"[\s\S]*?</script>',
            "",
            page,
        )
        (ROOT / guide["slug"]).write_text(page, encoding="utf-8")
        written.append(guide["slug"])
    return written


def patch_sitemap(slugs: list[str]) -> None:
    path = ROOT / "sitemap.xml"
    text = path.read_text(encoding="utf-8")
    changed = False
    for slug in slugs:
        loc = f"{SITE}/{slug}"
        if loc in text:
            continue
        entry = (
            "  <url>\n"
            f"    <loc>{loc}</loc>\n"
            "    <lastmod>2026-12-27</lastmod>\n"
            "    <changefreq>weekly</changefreq>\n"
            "    <priority>0.7</priority>\n"
            "  </url>\n"
        )
        text = text.replace("</urlset>", entry + "</urlset>", 1)
        changed = True
    if changed:
        path.write_text(text, encoding="utf-8")


def strip_conversion_blocks(text: str) -> str:
    text = re.sub(r'\n?<section class="feas-form".*?</section>\n?', "\n", text, flags=re.S)
    text = re.sub(r'\n?<section class="compare-wrap".*?</section>\n?', "\n", text, flags=re.S)
    text = re.sub(r'\n?<aside class="seo-link-strip".*?</aside>\n?', "\n", text, flags=re.S)
    text = re.sub(r'\n?<section class="lni-lookup".*?</section>\n?', "\n", text, flags=re.S)
    text = re.sub(
        r'\n?<script src="[^"]*assets/js/lni-lookup\.js" defer></script>\n?',
        "\n",
        text,
    )
    text = re.sub(r'\n?<script>window\.BOARD_FEASIBILITY = .*?</script>\n?', "\n", text, flags=re.S)
    text = re.sub(
        r'\n?<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>\n?',
        "\n",
        text,
    )
    text = re.sub(
        r'\n?<script src="[^"]*assets/js/feasibility-form\.js" defer></script>\n?',
        "\n",
        text,
    )
    return text


def lookup_html() -> str:
    return """
<section class="lni-lookup" id="lni-live-lookup" data-conversion-block="lookup">
  <div class="feas-card">
    <h2>Look up a Washington contractor</h2>
    <p class="feas-note">Search the public WA L&amp;I open data by business name or license number. This is a companion lookup. Finish on the official <a href="https://secure.lni.wa.gov/verify/">L&amp;I Verify</a> record before a deposit.</p>
    <form data-lni-lookup>
      <label for="lni-query">Business name or license number</label>
      <input id="lni-query" name="q" type="text" required maxlength="80" autocomplete="organization">
      <p><button type="submit">Search L&amp;I open data</button></p>
      <p class="feas-status" data-lni-status role="status"></p>
    </form>
    <div data-lni-results></div>
  </div>
</section>
"""


def inject_lookup_script(text: str, prefix: str) -> str:
    snippet = f'<script src="{prefix}assets/js/lni-lookup.js" defer></script>\n'
    if "lni-lookup.js" not in text:
        text = text.replace("</body>", snippet + "</body>", 1)
    return text


def apply_to_path(
    path: Path,
    rel: str,
    *,
    form: bool,
    table: bool,
    links: bool,
    lookup: bool = False,
    priority: bool = False,
) -> None:
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    prefix = prefix_for(rel)
    original = text
    if form or table or links or lookup:
        text = strip_conversion_blocks(text)
        text = ensure_assets(text, prefix)
    place = insert_after_main_start if priority else insert_before_main_end
    if lookup:
        text = place(text, lookup_html())
        text = inject_lookup_script(text, prefix)
    if form:
        text = place(text, form_html(prefix, rel.replace("/", "-")))
        text = inject_scripts(text, prefix)
    if table:
        block = table_html(text, rel)
        if block:
            text = insert_before_main_end(text, block)
    if links:
        text = insert_before_main_end(text, related_strip(prefix))
    if text != original:
        path.write_text(text, encoding="utf-8")


def patch_file(
    rel: str,
    *,
    form: bool,
    table: bool,
    links: bool,
    lookup: bool = False,
    priority: bool = False,
) -> None:
    apply_to_path(
        ROOT / rel,
        rel,
        form=form,
        table=table,
        links=links,
        lookup=lookup,
        priority=priority,
    )


def apply_post_links(path: Path, rel: str) -> None:
    """Keep blog HTML in sync with refresh_post_html after conversion links land."""
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        if (
            'id="address-feasibility"' in text
            and 'data-conversion-block="links"' in text
            and "feasibility-form.js" in text
        ):
            return
    apply_to_path(path, rel, form=True, table=False, links=True)


def apply() -> None:
    slugs = write_guides()
    for rel in PRIORITY_HUBS:
        patch_file(
            rel,
            form=True,
            table=rel in TABLE_HUBS,
            links=True,
            lookup=rel == "verify-contractor.html",
            priority=True,
        )
    for rel in TOP_NEWS:
        patch_file(rel, form=True, table=False, links=True, priority=True)
    for rel in FORM_HUBS:
        if rel not in PRIORITY_HUBS:
            patch_file(rel, form=True, table=rel in TABLE_HUBS, links=True)
    for rel in TABLE_HUBS:
        if rel not in FORM_HUBS and rel not in PRIORITY_HUBS:
            patch_file(rel, form=False, table=True, links=True)
    for rel in CITY_PAGES:
        if rel not in PRIORITY_HUBS:
            patch_file(rel, form=rel in FORM_HUBS, table=False, links=True)
    for path in sorted((ROOT / "posts").glob("*.html")):
        patch_file(f"posts/{path.name}", form=True, table=False, links=True)
    for path in sorted((ROOT / "news").glob("*.html")):
        rel = f"news/{path.name}"
        if rel not in TOP_NEWS:
            patch_file(rel, form=True, table=False, links=True)
    for slug in slugs:
        patch_file(slug, form=True, table=False, links=True)
    patch_sitemap(slugs)
    print(f"conversion seo applied; guides={len(slugs)}")


if __name__ == "__main__":
    apply()
