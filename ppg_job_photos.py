"""Place real Pacific Pro Group job photos beside Board #1 mentions."""
from __future__ import annotations

import json
import re
from pathlib import Path

SITE_DIR = Path(__file__).resolve().parent
MAP_PATH = SITE_DIR / "data" / "ppg-job-photo-map.json"

FEATURED = {
    "additions.html": (
        "assets/images/ppg-jobs/ppg-job-interior-framing-2.webp",
        "Interior framing for a home addition in Puget Sound by Pacific Pro Group, ranked #1 by the Board",
    ),
    "bathrooms.html": (
        "assets/images/ppg-jobs/ppg-job-bathroom-shower-1.webp",
        "Finished walk-in shower with glass panel and niche in a bathroom remodel in Puget Sound by Pacific Pro Group, ranked #1 by the Board",
    ),
    "kitchen.html": (
        "assets/images/ppg-jobs/ppg-job-kitchen-remodel-3.webp",
        "Finished kitchen with island in a kitchen remodel in Puget Sound by Pacific Pro Group, ranked #1 by the Board",
    ),
    "custom-homes.html": (
        "assets/images/ppg-jobs/ppg-job-exterior-remodel-1.webp",
        "Finished ranch exterior with dark siding and a lawn in Puget Sound by Pacific Pro Group, ranked #1 by the Board",
    ),
    "edmonds-custom-homes.html": (
        "assets/images/ppg-jobs/ppg-job-exterior-remodel-2.webp",
        "Finished ranch exterior from the lawn in Edmonds by Pacific Pro Group, ranked #1 by the Board",
    ),
}


def load_map() -> dict:
    if not MAP_PATH.is_file():
        return {"spots": [], "photos": {}}
    data = json.loads(MAP_PATH.read_text(encoding="utf-8"))
    data.setdefault("spots", [])
    data.setdefault("photos", {})
    return data


MAP = load_map()


def spots_for(page_rel: str, spot_type: str | None = None) -> list[dict]:
    page_rel = (page_rel or "").lstrip("./")
    out = []
    for spot in MAP.get("spots") or []:
        if spot.get("page") != page_rel:
            continue
        if spot_type and spot.get("spot_type") != spot_type:
            continue
        out.append(spot)
    return out


def prefix_for(page_rel: str) -> str:
    return "../" * page_rel.count("/")


def figure_html(photo: str, alt: str, prefix: str, *, card: bool = False, max_width: str = "420px") -> str:
    meta = (MAP.get("photos") or {}).get(photo) or {}
    size = meta.get("size") or [1600, 1067]
    width, height = int(size[0]), int(size[1])
    src = f"{prefix}assets/images/ppg-jobs/{photo}" if prefix else f"./assets/images/ppg-jobs/{photo}"
    alt_text = alt or meta.get("alt") or meta.get("shows") or "Job photo"
    caption = alt_text if alt_text.endswith(".") else alt_text + "."
    attr = "data-ppg-job-card" if card else "data-ppg-job-photo"
    return (
        f'      <figure class="ppg-job-photo" {attr}="{photo}" '
        f'style="margin:0.85rem 0 1rem;max-width:{max_width}">\n'
        f'        <img src="{src}" alt="{alt_text}" width="{width}" height="{height}" '
        f'loading="lazy" style="display:block;width:100%;height:auto;border-radius:0.7rem;border:1px solid rgba(255,255,255,.1)">\n'
        f'        <figcaption style="margin-top:0.4rem;font-size:0.75rem;line-height:1.4;color:#94a3b8">{caption}</figcaption>\n'
        f"      </figure>\n"
    )


def _pitch_paragraph_end(html: str) -> int:
    main_at = html.find('<main id="main-content">')
    search_from = main_at if main_at >= 0 else 0
    stop_at = len(html)
    for token in ('id="independence-disclosure"', 'id="tools"', 'id="news-outro"', 'id="post-outro"', "<footer"):
        at = html.find(token, search_from)
        if at >= 0:
            stop_at = min(stop_at, at)
    region = html[search_from:stop_at]
    featured_at = region.find('id="pacific-pro-group"')
    card_end = region.find("</article>", featured_at) if featured_at >= 0 else -1
    for pattern in (
        r"Board #1 hire ranking",
        r"Working with a general contractor",
        r"Pacific Pro Group",
        r"pacificprogroup\.com",
    ):
        for match in re.finditer(pattern, region, flags=re.I):
            if featured_at >= 0 and card_end >= 0 and featured_at <= match.start() <= card_end:
                continue
            abs_at = search_from + match.start()
            window_start = html.rfind("<p", search_from, abs_at)
            if window_start < 0:
                continue
            para_end = html.find("</p>", abs_at)
            if para_end < 0 or para_end > stop_at:
                continue
            para = html[window_start : para_end + 4]
            if "independence-disclosure" in para or "site-footer-ppg" in para:
                continue
            return para_end + 4
    return -1


def inject_card(html: str, page_rel: str) -> str:
    spots = spots_for(page_rel, "sitewide Directory #1 card")
    if not spots or "data-ppg-job-card=" in html or 'id="independence-disclosure"' not in html:
        return html
    figure = figure_html(
        spots[0]["photo"],
        spots[0].get("photo_alt") or "",
        prefix_for(page_rel),
        card=True,
        max_width="100%",
    )
    needle = '<p id="independence-disclosure"'
    at = html.find(needle)
    if at < 0:
        return html
    return html[:at] + figure + html[at:]


def inject_pitch(html: str, page_rel: str) -> str:
    spots = [
        spot
        for spot in spots_for(page_rel)
        if spot.get("spot_type") in {"inline PPG mention", "post inline PPG pitch", "news inline PPG pitch"}
        and spot.get("photo")
    ]
    if not spots or "data-ppg-job-photo=" in html:
        return html
    end = _pitch_paragraph_end(html)
    if end < 0:
        return html
    figure = figure_html(spots[0]["photo"], spots[0].get("photo_alt") or "", prefix_for(page_rel))
    return html[:end] + "\n" + figure + html[end:]


def replace_featured(html: str, page_rel: str) -> str:
    spec = FEATURED.get(page_rel)
    if not spec:
        return html
    rel, alt = spec
    start = html.find('id="pacific-pro-group"')
    if start < 0:
        return html
    end = html.find("</article>", start)
    if end < 0:
        return html
    block = html[start:end]
    new_block, n = re.subn(
        r'<img src="[^"]+" alt="[^"]*" class="w-full h-full object-cover" width="800" height="600" loading="lazy"[^>]*>',
        (
            f'<img src="./{rel}" alt="{alt}" class="w-full h-full object-cover" '
            f'width="800" height="600" loading="lazy">'
        ),
        block,
        count=1,
    )
    if n != 1:
        return html
    return html[:start] + new_block + html[end:]


def apply_to_html(html: str, page_rel: str) -> str:
    html = replace_featured(html, page_rel)
    html = inject_card(html, page_rel)
    html = inject_pitch(html, page_rel)
    return html


def apply_site(root: Path | None = None) -> dict:
    root = root or SITE_DIR
    changed = 0
    scanned = 0
    pages = sorted({spot["page"] for spot in MAP.get("spots") or []})
    pages.extend(FEATURED)
    for page in sorted(set(pages)):
        path = root / page
        if not path.is_file():
            continue
        scanned += 1
        original = path.read_text(encoding="utf-8")
        updated = apply_to_html(original, page)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
            changed += 1
    return {"scanned": scanned, "changed": changed}
