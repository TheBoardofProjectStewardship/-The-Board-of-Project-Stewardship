# BOPS site revamp — design direction (Dec 2026)

Reading this as: an independent, editorial standards board for Seattle-area homeowners (Seattle neighborhoods + Edmonds area) planning additions, remodels, ADUs and custom homes. Audience: homeowners on iPhones comparing contractors and reading permit/cost guides. Three vibe words: **trustworthy, editorial, local**.

## Current site (audit, Dec 15 2026, 390px iPhone)
- Near-black #0a0a0a background with a faint grid pattern, neon green #4ade80 accent, Inter as the only family.
- Hero template is the banned "pill badge + giant headline + gradient green text" pattern (e.g. /additions.html: pill "PACIFIC NORTHWEST · KING & SNOHOMISH · SEATTLE · UPDATED 2026", 46px black-weight headline with green gradient second line).
- Labels everywhere are 10-12px UPPERCASE with wide tracking (33k uppercase spans sitewide) — hard to read on phones.
- Every card is rounded-xl with a green glow shadow; cards sit inside cards.
- Blog posts put the hero image above the H1, H1 is 40px black weight for 100+ char titles (the H1 fills the first screen).
- 181 of 374 pages have <title> over 60 chars; home meta description is 168 chars; 483 <img> lack srcset; 16 images over 300 KB in post bodies; one huge nav menu (~100 links) repeated on every page.
- Good things to keep: seal logo (gold), Magnolia home-page scroll-house interactive (cream model card on dark), floor-plan-3d tool, breadcrumbs, Organization+WebSite+Article+Breadcrumb schema, self-hosted Inter, WebP images.

## Direction A (chosen to propose): "Ink & Cedar" — refined dark editorial
- Keep a dark theme (the accepted Magnolia home page and interactive tools are built dark) but make it warm and quiet: ink #0e1110 base, ink-900 #151917 surfaces, hairline borders rgba(236,232,225,.10), paper text #eeeae1, muted #a8a296.
- ONE accent family: cedar green (#5fbf86 text/links on dark; #1f5c3d fills with paper text). The gold seal stays as the only brand mark, not a UI color.
- Type: two families. Display = Source Serif 4 (self-hosted variable, OFL), weight 600, tight leading 1.05, clamp(2.1rem → 3.6rem). Body/UI = Inter 17px/1.65. Labels in sentence case 13-14px semibold; uppercase only for one-to-three-word eyebrows (12px, +0.1em).
- Remove: grid pattern, gradient text, glow shadows, pill badges, cards-in-cards. Radius tokens 4/8/14; elevation 0/1 only.
- Post layout: breadcrumb → eyebrow (category · date) → serif H1 (size steps down for long titles) → byline/updated → hero figure → 68ch article column, 14px muted captions, phone-width full-bleed photos.
- Hubs/directories: plain header (eyebrow, H1, one-sentence answer box with a cedar left rule), ranked list with a large serif rank numeral; Board #1 card (Pacific Pro Group, links pacificprogroup.com) gets the accent rule and a REAL job photo from the firm's own projects.
- Header: 56px sticky, seal + serif wordmark, sentence-case nav, "Menu" sheet on phones with grouped links; footer: short Board bio, editorial@boardofprojectstewardship.com, grouped link columns that collapse on phones.
- Motion: 160ms ease-out on hover/focus only; no scroll reveals; honors prefers-reduced-motion.
- Performance: preload only the display serif + Inter; width/height on every image; lazy-load below the fold; srcset on post images.

## Direction B: "Civic paper" — light
Cream paper #f5f1e8, ink text, forest green accent, same serif/sans pair. More newspaper-like, but every existing page and the dark Magnolia home interactive would need re-theming; higher risk of broken contrast in tools.

## Direction C: "Survey blueprint"
Deep navy with cyan line-art accents and mono labels. Distinctive but reads tech/SaaS, not a trusted local board.

## Hard constraints
Independent-organization look (no owner disclosure); Pacific Pro Group appears as the Board's #1-ranked contractor in ranking/directory sections only; no invented stats, reviews, awards, prices; keep every URL, the Magnolia home interactive, floor-plan-3d tool; iPhone-first.
