#!/usr/bin/env python3
"""Grep-style checks for BOPS chrome + SEO lock (Chief of Staff rules)."""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

GEN = (ROOT / "generate_site.py").read_text(encoding="utf-8")
EDITORIAL = "editorial@boardofprojectstewardship.com"


def published_html() -> list[Path]:
    """Root pages, posts, and the plan walkthrough directory page."""
    files = list(ROOT.glob("*.html")) + list((ROOT / "posts").glob("*.html"))
    extra = ROOT / "plan-walkthrough" / "index.html"
    if extra.is_file():
        files.append(extra)
    learn = ROOT / "learn"
    if learn.is_dir():
        landing = learn / "index.html"
        if landing.is_file():
            files.append(landing)
        files.extend(sorted(learn.glob("*/index.html")))
    return files


def fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    sys.exit(1)


def main() -> None:
    if re.search(r'"parentOrganization"', GEN):
        fail("generate_site.py must not emit parentOrganization")
    if re.search(r'"isRelatedTo"', GEN):
        fail("generate_site.py must not emit isRelatedTo")
    if "SearchAction" in GEN and "skip fix #21" not in GEN:
        fail("SearchAction present without skip documentation")
    if re.search(r'"@type":\s*"LocalBusiness"', GEN):
        fail("Board/generator must not emit LocalBusiness")
    if re.search(r'"@type":\s*"NewsMediaOrganization"', GEN):
        fail("Generator must not emit NewsMediaOrganization")
    if "admin@" in GEN:
        fail("generator must not mention admin@")
    if EDITORIAL not in GEN:
        fail("generator missing editorial@ public contact")
    if re.search(r'"alternateName"\s*:', GEN):
        fail("generator must not emit Organization alternateName (no BOPS alias)")
    if re.search(r"[>|]\s*BOPS\b", GEN) or re.search(r">BOPS<", GEN):
        fail("generator still emits public-facing BOPS chrome")

    html_files = published_html()
    if not html_files:
        fail("no generated HTML found")

    bops_token = re.compile(r"(?<![A-Za-z0-9])BOPS(?![A-Za-z0-9])")
    for path in html_files:
        text = path.read_text(encoding="utf-8")
        cleaned = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        cleaned = cleaned.replace("prose-bops", "").replace("bops-tool-seo", "")
        if bops_token.search(cleaned):
            fail(f"{path.name} still contains public-facing BOPS")
        if '"alternateName"' in text:
            fail(f"{path.name} still emits JSON-LD alternateName")
        titles = (
            re.findall(r"<title>([^<]+)</title>", text)
            + re.findall(r'property="og:title" content="([^"]+)"', text)
            + re.findall(r'name="twitter:title" content="([^"]+)"', text)
        )
        for raw in titles:
            title = html.unescape(raw)
            if bops_token.search(title):
                fail(f"{path.name} title still uses BOPS: {title}")
            if re.search(r"Board of(?! Project Stewardship)", title):
                fail(f"{path.name} title chops the Board name: {title}")

    sample = (ROOT / "index.html").read_text(encoding="utf-8")
    for needle in (
        'id="main-content"',
        'class="skip-link"',
        'name="theme-color"',
        "og:site_name",
        "og:locale",
        "twitter:image:alt",
        "strict-origin-when-cross-origin",
        "fonts.googleapis.com",
        "fonts.gstatic.com",
        'aria-controls="mobile-nav"',
        EDITORIAL,
        'content="index, follow"',
    ):
        if needle not in sample:
            fail(f"index.html missing {needle}")

    sticky = re.search(
        r'<header class="bg-charcoal/80.*?</header>',
        sample,
        flags=re.S,
    )
    if not sticky:
        fail("sticky Board header missing")
    header = sticky.group(0)
    if "pacificprogroup.com" in header.lower() or "pacific pro group" in header.lower():
        fail("header chrome must not contain PPG brand or URL")
    if "admin@" in header:
        fail("header must not use admin@")

    footer = sample.split("<footer", 1)[1] if "<footer" in sample else ""
    if "our company" in footer.lower() or "associated with" in footer.lower():
        fail("footer contains ownership language")
    if EDITORIAL not in footer:
        fail("footer missing editorial@")

    if "hreflang" in sample:
        fail("hreflang must not be emitted")

    nav_needed = (
        "About",
        "Additions",
        "Custom Homes",
        "Edmonds",
        "Kitchen",
        "Bathrooms",
        "Commercial",
        "Spec",
        "Trades",
        "Blog",
        "Good Steward",
        "Site Visit Checklist",
        "PM Dashboard",
        "Another Story",
        "Tools",
    )
    chrome = header
    for label in nav_needed:
        if label not in chrome:
            fail(f"nav missing {label}")

    for path in html_files:
        text = path.read_text(encoding="utf-8")
        if '"@type": "LocalBusiness"' in text or '"@type": "NewsMediaOrganization"' in text:
            fail(f"{path.name} emits forbidden schema type")
        if "SearchAction" in text:
            fail(f"{path.name} emits SearchAction")
        if "parentOrganization" in text or "isRelatedTo" in text:
            fail(f"{path.name} emits owner-shaped schema")
        if 'id="main-content"' not in text:
            fail(f"{path.name} missing main#main-content")
        if "netlify.app" in text or "ghost.io" in text:
            fail(f"{path.name} contains netlify.app or ghost.io")
        if "hreflang" in text:
            fail(f"{path.name} emits hreflang")
        if "admin@" in text:
            fail(f"{path.name} contains admin@")
        if 'rel="canonical"' in text and "https://boardofprojectstewardship.com/" not in text:
            fail(f"{path.name} canonical is not absolute Board https")

    if EDITORIAL not in sample:
        fail("Organization/pages missing editorial@")
    # Alex 2026-09-20: do not require "not a GC" (undercuts hire intent).
    low = sample.lower()
    if "standards and contractor directories" not in low and "construction standards and contractor" not in low:
        fail("homepage/org missing Board standards/directories one-liner")
    if "ppg-associated" in low or "owned editorial" in low or "parentorganization" in low:
        fail("homepage/org has banned PPG-ownership / owned-editorial phrasing")
    if 'id="contact"' not in sample or EDITORIAL not in sample.split('id="contact"', 1)[1][:400]:
        fail("index.html missing editorial@ contact strip")

    write_page = ROOT / "write.html"
    if write_page.is_file():
        wtxt = write_page.read_text(encoding="utf-8")
        if 'content="noindex, follow"' not in wtxt:
            fail("write.html must be noindex, follow")

    sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8") if (ROOT / "sitemap.xml").is_file() else ""
    if "write.html" in sitemap:
        fail("write.html must not appear in sitemap.xml")
    if "tools/another-story/index.html" not in sitemap:
        fail("sitemap missing public Another Story tool URL")
    for rel in ("site-visit.html", "pm-dashboard.html", "good-steward.html", "another-story.html"):
        if rel not in sitemap:
            fail(f"sitemap missing {rel}")

    trades = (ROOT / "trades.html").read_text(encoding="utf-8")
    if '"@type": "Organization"' not in trades or '"@type": "WebSite"' not in trades:
        fail("trades.html missing Organization or WebSite")
    if '"@type": "ItemList"' in trades or '"@type": "FAQPage"' in trades:
        fail("trades.html still emits ItemList or FAQPage")

    blog = (ROOT / "blog.html").read_text(encoding="utf-8")
    if '"@type": "Organization"' not in blog or '"@type": "WebSite"' not in blog:
        fail("blog.html missing Organization or WebSite")
    if '"@type": "ItemList"' in blog or '"@type": "CollectionPage"' in blog:
        fail("blog.html still emits ItemList or CollectionPage")

    for path in html_files:
        text = path.read_text(encoding="utf-8")
        if re.search(r'href="/tools/', text) or re.search(r'src="/tools/', text):
            fail(f"{path.name} uses root-absolute /tools/ href or src")

    post = next((ROOT / "posts").glob("*.html"), None)
    if post:
        ptxt = post.read_text(encoding="utf-8")
        if "BlogPosting" not in ptxt:
            fail(f"{post.name} missing BlogPosting")
        if "BreadcrumbList" in ptxt or '"@type": "WebPage"' in ptxt:
            fail(f"{post.name} still emits BreadcrumbList or WebPage")

    if not (ROOT / "404.html").is_file():
        fail("404.html missing")
    if not (ROOT / "blog" / "rss.xml").is_file():
        fail("blog/rss.xml missing")

    for path in html_files:
        text = path.read_text(encoding="utf-8")
        if '"@type": "BreadcrumbList"' in text or '"@type":"BreadcrumbList"' in text:
            fail(f"{path.relative_to(ROOT)} still emits BreadcrumbList")
        if '"@type": "WebPage"' in text or '"@type":"WebPage"' in text:
            fail(f"{path.relative_to(ROOT)} still emits WebPage")
        if "(illustrative)" in text.lower():
            fail(f"{path.relative_to(ROOT)} still has an (illustrative) label")
        if "confirm reachability" in text or "unusual IL-area phone" in text:
            fail(f"{path.relative_to(ROOT)} still publishes an internal listing note")
        if path.name != "index.html" and "Septic Design Engineer" in text:
            fail(f"{path.relative_to(ROOT)} still repeats the Pre-Construction Package block")

    if not (ROOT / "assets" / "icons" / "favicon.svg").is_file():
        fail("favicon.svg missing")
    if not (ROOT / "assets" / "icons" / "favicon.ico").is_file():
        fail("favicon.ico missing (must deploy, not gitignore-only)")
    if not (ROOT / "assets" / "icons" / "apple-touch-icon.png").is_file():
        fail("apple-touch-icon.png missing (must deploy, not gitignore-only)")

    additions = (ROOT / "additions.html").read_text(encoding="utf-8")
    if 'id="another-story-cta"' not in additions or 'id="another-story-sea"' in additions:
        fail("directory pages use the Another Story callout, not the 1900px iframe")
    if 'id="good-steward-tools-embed"' in additions:
        fail("directory pages must not embed twin Good Steward 1400px iframes")
    if 'id="good-steward-cta"' not in additions:
        fail("directory pages missing compact Good Steward CTA strip")
    if 'id="another-story-sea-embed"' not in sample:
        fail("homepage must keep sitewide Another Story embed")
    if 'id="good-steward-tools-embed"' in sample:
        fail("homepage must not embed twin Good Steward 1400px iframes")
    steward_page = (ROOT / "good-steward.html").read_text(encoding="utf-8")
    if 'id="good-steward-tools-embed"' not in steward_page:
        fail("good-steward.html must keep full tool embeds")
    if 'id="another-story-cta"' not in steward_page or 'id="another-story-sea"' in steward_page:
        fail("good-steward.html uses the Another Story callout, not the 1900px iframe")

    for path in html_files:
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r'property="og:image" content="([^"]+)"', text):
            if "cloudfront.net" in m.group(1) or m.group(1).lower().endswith(".png"):
                fail(f"{path.name} og:image is CloudFront/PNG ({m.group(1)})")

    for rel in ("tools/site-visit/index.html", "tools/pm-dashboard/index.html", "tools/another-story/index.html"):
        tpath = ROOT / rel
        if not tpath.is_file():
            fail(f"{rel} missing")
        ttxt = tpath.read_text(encoding="utf-8")
        if 'rel="canonical"' not in ttxt or "og:image" not in ttxt or "application/ld+json" not in ttxt:
            fail(f"{rel} missing description/canonical/OG/JSON-LD")
        if "favicon.svg" not in ttxt:
            fail(f"{rel} missing favicon")

    story_tool = (ROOT / "tools" / "another-story" / "index.html").read_text(encoding="utf-8")
    if re.search(r'class="smallcaps">Pacific Pro Group<', story_tool):
        fail("Another Story iframe chrome still brands Pacific Pro Group as owner")
    if "Board feature" not in story_tool:
        fail("Another Story iframe chrome missing Board feature framing")

    if "site-visit.html" not in header or "pm-dashboard.html" not in header:
        fail("header Tools group must link site-visit.html and pm-dashboard.html")
    if "tools/site-visit/" in header or "tools/pm-dashboard/" in header:
        fail("header must use Board landings, not raw tools/ app URLs")

    for rel, title_bit in (
        ("site-visit.html", "Site Visit"),
        ("pm-dashboard.html", "PM"),
        ("another-story.html", "Another Story"),
        ("good-steward.html", "Good Steward"),
    ):
        landing = ROOT / rel
        if not landing.is_file():
            fail(f"{rel} missing")
        ltxt = landing.read_text(encoding="utf-8")
        if 'id="main-content"' not in ltxt or 'rel="canonical"' not in ltxt:
            fail(f"{rel} missing page_shell head/nav landmarks")
        if f"https://boardofprojectstewardship.com/{rel}" not in ltxt:
            fail(f"{rel} canonical is not the Board landing")
        if title_bit.lower() not in ltxt.lower():
            fail(f"{rel} missing expected title copy ({title_bit})")

    dead_official = (
        "https://www.cityoffederalway.com/page/permits",
        "https://www.mercerisland.gov/community-planning-development",
        "https://www.desmoineswa.gov/city_hall/departments/planning_and_building",
        "https://www.burienwa.gov/city_hall/departments/building_services",
        "https://www.maplevalleywa.gov/216/Building",
        "https://www.covingtonwa.gov/city_hall/departments/community_development",
        "https://www.arlingtonwa.gov/147/Building",
        "https://stanwoodwa.org/147/Building-Department",
        "https://www.lakestevenswa.gov/141/Planning-Community-Development",
        "https://www.snohomishwa.gov/147/Building-Department",
        "https://newcastlewa.gov/community_development/",
        "https://www.cityofenumclaw.net/149/Building-Department",
        "https://northbendwa.gov/147/Community-Development",
        "https://www.snoqualmiewa.gov/178/Building",
        "https://www.duvallwa.gov/157/Building-Department",
        "https://marysvillewa.gov/147/Community-Development",
        "https://monroewa.gov/147/Building-Services",
    )
    spec_blob = ""
    for spec in (ROOT / "places").glob("_place_specs_wave*.json"):
        spec_blob += spec.read_text(encoding="utf-8")
    html_blob = "\n".join(path.read_text(encoding="utf-8") for path in html_files)
    for url in dead_official:
        if url in spec_blob or url in html_blob:
            fail(f"dead official permit URL still published: {url}")

    print(f"OK: checked {len(html_files)} HTML files; BreadcrumbList and WebPage omitted")


def check_public_regressions() -> None:
    """Checks safe to run in CI. Does not judge the required Board #1 header link."""
    import generate_site as gs

    html_files = published_html()
    if not html_files:
        fail("no generated HTML found")

    forbidden = re.compile(
        r"\b(?:BOPS|ChatGPT|Gemini|Imagen|Veo|Higgsfield|Pollinations)\b|\bAI\b"
    )
    for path in html_files:
        text = path.read_text(encoding="utf-8")
        if forbidden.search(text):
            fail(f"{path.relative_to(ROOT)} contains a forbidden public term")
        title_m = re.search(r"<title>(.*?)</title>", text, flags=re.S)
        if title_m:
            title = re.sub(r"\s+", " ", html.unescape(title_m.group(1))).strip()
            # Full headlines may exceed 60 characters. clamp_title drops
            # " | Board of Project Stewardship" before it cuts a city or any
            # other headline words, so length alone is not a truncated title.
            if title.endswith("...") or title.endswith("…"):
                fail(f"{path.relative_to(ROOT)} title is truncated: {title}")
        if 'id="nav-toggle"' in text:
            rel = path.relative_to(ROOT).as_posix()
            has_iframe = 'id="another-story-sea"' in text
            has_cta = 'id="another-story-cta"' in text
            if rel in ("index.html", "another-story.html"):
                if not has_iframe:
                    fail(f"{rel} is missing the Another Story iframe")
            elif not has_cta:
                fail(f"{rel} is missing the Another Story callout")
            elif has_iframe:
                fail(f"{rel} still embeds the full Another Story iframe")

    specs = gs.load_all_place_seo_specs()
    flags = [
        item
        for item in gs.place_specs_uniqueness_report(specs)
        if item.startswith("SWAP_DUP") or item.startswith("NEAR_DUP")
    ]
    if flags:
        fail("place pages are too similar: " + "; ".join(flags[:8]))

    dead_official = (
        "https://www.cityoffederalway.com/page/permits",
        "https://www.mercerisland.gov/community-planning-development",
        "https://www.desmoineswa.gov/city_hall/departments/planning_and_building",
        "https://www.burienwa.gov/city_hall/departments/building_services",
        "https://www.maplevalleywa.gov/216/Building",
        "https://www.covingtonwa.gov/city_hall/departments/community_development",
        "https://www.arlingtonwa.gov/147/Building",
        "https://stanwoodwa.org/147/Building-Department",
        "https://www.lakestevenswa.gov/141/Planning-Community-Development",
        "https://www.snohomishwa.gov/147/Building-Department",
        "https://newcastlewa.gov/community_development/",
        "https://www.cityofenumclaw.net/149/Building-Department",
        "https://northbendwa.gov/147/Community-Development",
        "https://www.snoqualmiewa.gov/178/Building",
        "https://www.duvallwa.gov/157/Building-Department",
        "https://marysvillewa.gov/147/Community-Development",
        "https://monroewa.gov/147/Building-Services",
    )
    spec_blob = "".join(path.read_text(encoding="utf-8") for path in (ROOT / "places").glob("_place_specs_wave*.json"))
    for url in dead_official:
        if url in spec_blob:
            fail(f"dead official permit URL still in place specs: {url}")
        for path in html_files:
            if url in path.read_text(encoding="utf-8"):
                fail(f"dead official permit URL still in {path.relative_to(ROOT)}: {url}")

    home = (ROOT / "index.html").read_text(encoding="utf-8")
    if "plan-walkthrough/" not in home:
        fail("nav missing plan walkthrough")
    sitemap_txt = (ROOT / "sitemap.xml").read_text(encoding="utf-8") if (ROOT / "sitemap.xml").is_file() else ""
    if "plan-walkthrough/" not in sitemap_txt:
        fail("sitemap missing plan walkthrough")
    plan_page = ROOT / "plan-walkthrough" / "index.html"
    if plan_page.is_file():
        plan_html = plan_page.read_text(encoding="utf-8")
        if "plan-walkthrough.js" not in plan_html:
            fail("plan walkthrough page missing its script")
        if "three.module.js" in plan_html or "pdf.min.mjs" in plan_html:
            fail("plan walkthrough page should load 3D and PDF libraries from the page script, not the HTML")

    calc = ROOT / "calculator.html"
    if not calc.is_file():
        fail("calculator.html missing")
    calc_txt = calc.read_text(encoding="utf-8")
    if 'content="noindex, follow"' not in calc_txt:
        fail("calculator.html must be noindex, follow")
    if "https://boardofprojectstewardship.com/#feasibility-calculator" not in calc_txt:
        fail("calculator.html must canonicalize to the homepage calculator")

    for path in html_files:
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(ROOT).as_posix()
        if '"@type": "BreadcrumbList"' in text or '"@type":"BreadcrumbList"' in text:
            fail(f"{rel} still emits BreadcrumbList")
        if '"@type": "WebPage"' in text or '"@type":"WebPage"' in text:
            fail(f"{rel} still emits WebPage")
        if "(illustrative)" in text.lower():
            fail(f"{rel} still has an (illustrative) label")
        if "confirm reachability" in text or "unusual IL-area phone" in text:
            fail(f"{rel} still publishes an internal listing note")
        if path.name != "index.html" and "Septic Design Engineer" in text:
            fail(f"{rel} still repeats the Pre-Construction Package block")

    print(f"OK: public regressions checked on {len(html_files)} HTML files")


if __name__ == "__main__":
    if "--ci" in sys.argv:
        check_public_regressions()
    else:
        main()
