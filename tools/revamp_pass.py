"""Revamp pass (Dec 2026): small, idempotent HTML touches for the Ink & Cedar
design. generate_site.apply_performance_pass calls apply_revamp() on every
page it finalizes, so regenerated pages and hand-run passes match.

Only template/chrome markup changes here. Post and news body text is never
touched (locked content and data holds keep passing).
"""
from __future__ import annotations

import re

SERIF_PRELOAD = '<link rel="preload" href="/assets/fonts/SourceSerif4Latin.woff2" as="font" type="font/woff2" crossorigin>'
INTER_PRELOAD_RE = re.compile(r'(<link rel="preload" href="/assets/fonts/InterLatin\.woff2" as="font" type="font/woff2" crossorigin>)')
THEME_RE = re.compile(r'<meta name="theme-color" content="#0a0a0a">')

# Generated blog post header: breadcrumb, hero figure, eyebrow, h1, byline.
POST_HEAD_RE = re.compile(
    r'(?P<crumb></nav>\n)'
    r'(?P<fig>    <figure class="mb-8 overflow-hidden rounded-xl border border-white/10">\n.*?</figure>\n)'
    r'(?P<eyebrow>    <div class="text-\[11px\] uppercase tracking-widest text-secondary font-bold mb-3">(?P<eb>.*?)</div>\n)'
    r'(?P<h1>    <h1 class="text-3xl sm:text-4xl font-black text-white tracking-tight mb-4">(?P<title>.*?)</h1>\n)'
    r'(?P<by>    <p class="text-sm text-slate-400 mb-10">(?P<byline>By [^<]*)</p>\n)',
    re.S,
)

LONG_TITLE = 70


def _post_head(m: re.Match) -> str:
    fig = m.group("fig")
    fig = fig.replace(
        '<figure class="mb-8 overflow-hidden rounded-xl border border-white/10">',
        '<figure class="rv-hero">',
        1,
    )
    fig = re.sub(r'class="w-full h-52 sm:h-72 object-cover"', 'class="w-full object-cover"', fig, count=1)
    fig = fig.replace('<figcaption class="px-4 py-2 text-xs text-slate-400 font-light">', '<figcaption>', 1)
    title = m.group("title")
    long_cls = " rv-long" if len(re.sub(r"&[a-z#0-9]+;", "x", title)) > LONG_TITLE else ""
    eb = m.group("eb")
    parts = [p.strip() for p in eb.split("·")]
    cat = parts[0] if parts else eb
    date = parts[1] if len(parts) > 1 else ""
    if re.match(r"\d{4}-\d{2}-\d{2}$", date):
        import datetime as _dt
        d = _dt.date.fromisoformat(date)
        time_html = f' <time datetime="{date}">{d.strftime("%B")} {d.day}, {d.year}</time>'
    else:
        time_html = f" <span>{date}</span>" if date else ""
    return (
        m.group("crumb")
        + f'    <p class="rv-eyebrow">{cat}</p>\n'
        + f'    <h1 class="rv-post-title text-3xl sm:text-4xl font-black text-white tracking-tight mb-4{long_cls}">{title}</h1>\n'
        + f'    <p class="rv-post-meta"><span>{m.group("byline")}</span>{time_html}</p>\n'
        + fig
    )


BRAND = " | Board of Project Stewardship"
TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S)
TITLE_MAX = 62


def seo_post_title(full: str) -> str:
    """Short <title> for long blog-post titles ("Topic City WA — A, B, C and Hiring").

    The H1 and og:title keep the full title. Only the document title shrinks
    so search results show the topic and city instead of a cut-off list.
    """
    text = full[: -len(BRAND)] if full.endswith(BRAND) else full
    if len(full) <= 65 or " — " not in text:
        return full
    head = text.split(" — ", 1)[0].strip()
    rest = text.split(" — ", 1)[1]
    cands = []
    if "Permit" in rest and "Hiring" in rest:
        cands.append(f"{head}: Permits &amp; Hiring Guide")
    if "Cost" in rest or "Price" in rest:
        cands.append(f"{head}: Costs, Permits &amp; Hiring")
    cands += [head + BRAND, f"{head} Guide", head]
    for c in cands:
        if len(re.sub(r"&[a-z#0-9]+;", "x", c)) <= TITLE_MAX:
            return c
    return head


def _post_title(html: str) -> str:
    m = TITLE_RE.search(html)
    if not m or 'property="og:type" content="article"' not in html or "rv-post-title" not in html:
        return html
    new = seo_post_title(m.group(1))
    if new == m.group(1):
        return html
    return html[: m.start(1)] + new + html[m.end(1):]


def apply_revamp(html: str) -> str:
    if re.search(r"http-equiv=[\"']refresh[\"']", html, re.I):
        return html
    if "SourceSerif4Latin.woff2" not in html and INTER_PRELOAD_RE.search(html):
        html = INTER_PRELOAD_RE.sub(lambda m: m.group(1) + "\n  " + SERIF_PRELOAD, html, count=1)
    html = THEME_RE.sub('<meta name="theme-color" content="#0e1110">', html)
    if 'class="rv-post-title' not in html:
        html = POST_HEAD_RE.sub(_post_head, html, count=1)
    html = _post_title(html)
    return html
