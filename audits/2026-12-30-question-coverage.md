# Customer-question coverage audit

**Site:** [boardofprojectstewardship.com](https://boardofprojectstewardship.com/) (Board of Project Stewardship)  
**Repository snapshot:** `main` at `5de1a475` (Weekly internal links and Board YouTube links pass, 2026-12-28)  
**Audit date:** 2026-12-30  
**Scope of questions:** Seattle neighborhoods and the Edmonds area (Edmonds, Esperance, Woodway, Lynnwood, Mountlake Terrace, Brier, Shoreline, Lake Forest Park, Kenmore, Mukilteo, Bothell, Mill Creek), plus Seattle SDCI, City of Edmonds, King County, Snohomish County, and Washington code processes that those homeowners actually hit.  
**Method:** Read-only inventory of published URLs in `sitemap.xml`, then a map of real pre-booking homeowner questions (cost, comparisons, what to expect, problem/diagnosis) against those pages. Modeled on the Eco Plumbers pattern: one straight-answer page per question homeowners ask right before they hire.  
**Honesty lock:** This audit invents no prices, statistics, reviews, or licenses. Every construction-cost figure a future page might print is marked **needs verified source**. Official fee pages are named as the place to verify a number; this audit does not republish fee tables.

---

## 1. What “answered” means

A page answers a question **well** when a homeowner can read the first screen and get a direct answer tied to the right agency, with a path to the official source.

A page answers **partially** when it is on topic but does one or more of the following:

- Opens as a contractor directory or place hub instead of answering the question.
- Explains cost *drivers* and explicitly refuses a number, with no sourced local range.
- Covers the topic for one city or neighborhood while the question is asked citywide.
- Is a dated news note rather than a standing answer page.
- Gives a timeline or fee claim that is not tied to a live official clock or fee schedule.

A question is **not at all** covered when no published page is built to answer it.

Word counts below include site chrome (nav, footer, repeated hire blocks). City hubs that look like ~1,100 words are thinner once that chrome is removed.

---

## 2. Inventory of published pages

**Published set:** 360 URLs in `sitemap.xml`. Every sitemap URL resolved to a local HTML file. Counts:

| Group | Count |
|---|---|
| Homepage, directories, hubs, guides, tools, legal | 107 |
| Blog posts (`/posts/`) | 151 |
| News (`/news/`) | 73 |
| Learn sketches (`/learn/`) | 29 |
| **Total published** | **360** |

`write.html` is `noindex` and is not in the sitemap. Portfolio project pages under `/portfolio/` exist in the repo and are not in the sitemap; they are unpublished for this audit. Many out-of-area city HTML files (for example Bellevue, Everett) are `noindex` “guides moved” pages and are not in the sitemap.

**Editorial geography note:** `data/editorial-scope.json` (effective 2026-12-04) limits *new* topics to Seattle neighborhoods and the Edmonds area. Existing pages stay live. The inventory below includes every published URL, including older posts and the Kirkland hub that sit outside that geography. Gap recommendations stay inside Seattle and the Edmonds area.

**Primary question** is the H1 when the H1 is already a question; otherwise it is inferred from the title and page role. News rows are standing “what changed” notes, not evergreen answer pages.

### 2.1 Full published inventory

| # | Title | URL path | Primary question it answers | City / neighborhood | Approx. words |
|---|---|---|---|---|---|
| 1 | Seattle and Edmonds Construction Standards | `/` | What construction standards and directories does the Board publish for Seattle and Edmonds? | Edmonds; Seattle | 3347 |
| 2 | Home Addition Contractors in Seattle | `/additions.html` | Who should I call for a home addition? | Edmonds; Seattle | 4177 |
| 3 | Custom Home Builders in Seattle and Edmonds | `/custom-homes.html` | Who should I call for a custom home builder? | Edmonds; Seattle | 2607 |
| 4 | Custom Home Builder Edmonds WA | `/edmonds-custom-homes.html` | Who builds custom homes in Edmonds? | Edmonds | 4163 |
| 5 | Kitchen Remodel and Remodelers in Seattle | `/kitchen.html` | Who should I call for a kitchen remodel or kitchen remodeling? | Edmonds; Seattle | 2580 |
| 6 | Bathroom Remodel and Remodelers in Seattle | `/bathrooms.html` | Who should I call for a bathroom remodel or bathroom remodeling? | Edmonds; Seattle | 2615 |
| 7 | Water, Fire, and Mold Restoration | `/restoration.html` | Who permits remodel and addition work in Restoration, and where do I start? | Edmonds; Seattle | 2924 |
| 8 | Commercial Contractors in Seattle | `/commercial.html` | Who permits remodel and addition work in Commercial, and where do I start? | Seattle; Snohomish County | 2842 |
| 9 | Spec Home Builders · King & Snohomish | `/spec-homes.html` | Who permits remodel and addition work in Spec Homes, and where do I start? | Edmonds; Seattle | 2654 |
| 10 | Trade Contractors · King & Snohomish | `/trades.html` | Who permits remodel and addition work in Trades, and where do I start? | Seattle; King County | 1475 |
| 11 | Plumber & Plumbing · WA \| Board of Project Stewardship | `/plumber.html` | Who permits remodel and addition work in Plumber, and where do I start? | Seattle; King County | 2111 |
| 12 | Electrician & Electrical · WA \| Board of Project Stewardship | `/electrician.html` | Who permits remodel and addition work in Electrician, and where do I start? | Seattle; King County | 2151 |
| 13 | HVAC · WA \| Board of Project Stewardship | `/hvac.html` | Who permits remodel and addition work in Hvac, and where do I start? | Seattle; King County | 2063 |
| 14 | Framing & Carpentry · WA \| Board of Project Stewardship | `/framing.html` | Who permits remodel and addition work in Framing, and where do I start? | Seattle; King County | 1855 |
| 15 | Tile · WA \| Board of Project Stewardship | `/tile.html` | Who permits remodel and addition work in Tile, and where do I start? | Seattle; King County | 2002 |
| 16 | Siding · WA \| Board of Project Stewardship | `/siding.html` | Who permits remodel and addition work in Siding, and where do I start? | Seattle; King County | 1904 |
| 17 | Roofing · WA \| Board of Project Stewardship | `/roofing.html` | Who permits remodel and addition work in Roofing, and where do I start? | Seattle; King County | 1900 |
| 18 | Concrete & Foundation · WA \| Board of Project Stewardship | `/concrete.html` | Who permits remodel and addition work in Concrete, and where do I start? | Seattle; King County | 1873 |
| 19 | Drywall · WA \| Board of Project Stewardship | `/drywall.html` | Who permits remodel and addition work in Drywall, and where do I start? | Seattle; King County | 1959 |
| 20 | Painting · WA \| Board of Project Stewardship | `/painting.html` | Who permits remodel and addition work in Painting, and where do I start? | Seattle; King County | 1964 |
| 21 | Flooring · WA \| Board of Project Stewardship | `/flooring.html` | Who permits remodel and addition work in Flooring, and where do I start? | Seattle; King County | 1973 |
| 22 | Windows & Doors · WA \| Board of Project Stewardship | `/windows.html` | Who permits remodel and addition work in Windows, and where do I start? | Seattle; King County | 1947 |
| 23 | Insulation · WA \| Board of Project Stewardship | `/insulation.html` | Who permits remodel and addition work in Insulation, and where do I start? | Seattle; King County | 2005 |
| 24 | Excavation & Site Work · WA \| Board of Project Stewardship | `/excavation.html` | Who permits remodel and addition work in Excavation, and where do I start? | Seattle; King County | 1963 |
| 25 | About \| Board of Project Stewardship | `/about.html` | Who permits remodel and addition work in About, and where do I start? | Seattle; King County | 1079 |
| 26 | Homeowner questions | `/faq.html` | What does the Board answer about rankings, licenses, and permits? | Region-wide / not place-specific | 1279 |
| 27 | Contractor directories \| Board of Project Stewardship | `/directory.html` | Who permits remodel and addition work in Directory, and where do I start? | Edmonds; Seattle | 1543 |
| 28 | Blog \| Board of Project Stewardship | `/blog.html` | What local remodel and permit guides has the Board published? | Seattle; King County | 8271 |
| 29 | Local construction news | `/news.html` | What local construction news has the Board reported? | Edmonds; Seattle | 2443 |
| 30 | Another Story \| Board of Project Stewardship | `/another-story.html` | Who permits remodel and addition work in Another Story, and where do I start? | Seattle; King County | 527 |
| 31 | Good Steward planning tools | `/good-steward.html` | Who permits remodel and addition work in Good Steward, and where do I start? | Edmonds; Seattle | 1156 |
| 32 | Build Walkthrough \| Board of Project Stewardship | `/build-walkthrough.html` | Who permits remodel and addition work in Build Walkthrough, and where do I start? | Region-wide / not place-specific | 945 |
| 33 | Floor Plan to 3D Walkthrough \| Board of Project Stewardship | `/floor-plan-3d.html` | Who permits remodel and addition work in Floor Plan 3D, and where do I start? | Region-wide / not place-specific | 1592 |
| 34 | Sketch a Remodel in Pascal EditorWalls drawn to a measured rectangleTwo levels and a roof levelA gable roof... | `/pascal-editor.html` | Who permits remodel and addition work in Pascal Editor, and where do I start? | Region-wide / not place-specific | 3138 |
| 35 | Rear Addition on Scroll \| Board of Project Stewardship | `/addition-assembly.html` | Who permits remodel and addition work in Addition Assembly, and where do I start? | Region-wide / not place-specific | 1295 |
| 36 | Site Visit Checklist \| Board of Project Stewardship | `/site-visit.html` | Who permits remodel and addition work in Site Visit, and where do I start? | Seattle; King County | 888 |
| 37 | PM Dashboard \| Board of Project Stewardship | `/pm-dashboard.html` | Who permits remodel and addition work in Pm Dashboard, and where do I start? | Seattle; King County | 665 |
| 38 | WSEC-R Prescriptive Credits \| Board of Project Stewardship | `/energy-credit.html` | Who permits remodel and addition work in Energy Credit, and where do I start? | Region-wide / not place-specific | 782 |
| 39 | Building Permit Portals for Seattle and Edmonds | `/permits.html` | Which building permit portal should I use? | Shoreline; Edmonds | 1205 |
| 40 | Edmonds ADU and DADU Planning Guide | `/adu.html` | What do I need to plan an ADU or DADU in Edmonds? | Edmonds | 1325 |
| 41 | How We Rank \| Board of Project Stewardship | `/how-we-rank.html` | Who permits remodel and addition work in How We Rank, and where do I start? | Region-wide / not place-specific | 1246 |
| 42 | How to Verify a WA Contractor License | `/verify-contractor.html` | How do I verify a Washington contractor? | Region-wide / not place-specific | 1128 |
| 43 | Shoreline addition and remodel | `/shoreline.html` | Who permits remodel and addition work in Shoreline, and where do I start? | Shoreline | 1181 |
| 44 | Lynnwood Remodel & Addition Hub | `/lynnwood.html` | Who permits remodel and addition work in Lynnwood, and where do I start? | Lynnwood | 1159 |
| 45 | Ballard addition and remodel | `/ballard.html` | Who permits remodel and addition work in Ballard, and where do I start? | Ballard, Seattle | 1212 |
| 46 | Magnolia addition and remodel | `/magnolia.html` | Who permits remodel and addition work in Magnolia, and where do I start? | Magnolia, Seattle | 1191 |
| 47 | Mukilteo Remodel & Addition Hub | `/mukilteo.html` | Who permits remodel and addition work in Mukilteo, and where do I start? | Mukilteo | 1198 |
| 48 | Kirkland addition and remodel | `/kirkland.html` | Who permits remodel and addition work in Kirkland, and where do I start? | Kirkland (outside current editorial geography) | 1041 |
| 49 | Bothell remodel and addition | `/bothell.html` | Who permits remodel and addition work in Bothell, and where do I start? | Bothell | 1184 |
| 50 | Queen Anne Remodel & Addition Hub | `/queen-anne.html` | Who permits remodel and addition work in Queen Anne, and where do I start? | Queen Anne, Seattle | 1171 |
| 51 | Phinney Ridge addition and remodel | `/phinney-ridge.html` | Who permits remodel and addition work in Phinney Ridge, and where do I start? | Phinney Ridge, Seattle | 1185 |
| 52 | Greenwood Remodel & Addition Hub | `/greenwood.html` | Who permits remodel and addition work in Greenwood, and where do I start? | Greenwood, Seattle | 1146 |
| 53 | Lake Forest Park Remodel & Addition Hub | `/lake-forest-park.html` | Who permits remodel and addition work in Lake Forest Park, and where do I start? | Lake Forest Park | 1227 |
| 54 | Mountlake Terrace remodel and addition | `/mountlake-terrace.html` | Who permits remodel and addition work in Mountlake Terrace, and where do I start? | Mountlake Terrace | 1191 |
| 55 | Mill Creek remodel and addition | `/mill-creek.html` | Who permits remodel and addition work in Mill Creek, and where do I start? | Mill Creek | 1225 |
| 56 | Edmonds remodel and addition | `/edmonds.html` | Who permits remodel and addition work in Edmonds? | Edmonds | 1302 |
| 57 | Seattle Remodel & Addition: SDCI Permits & Builders | `/seattle.html` | Who permits remodel and addition work in Seattle? | Seattle | 1352 |
| 58 | King County remodel and addition hub | `/king-county.html` | Who permits remodel and addition work in King County, and where do I start? | King County | 2004 |
| 59 | Snohomish County remodel and addition hub | `/snohomish-county.html` | Who permits remodel and addition work in Snohomish County, and where do I start? | Snohomish County | 1697 |
| 60 | Remodel and permit learning guides | `/learn.html` | Where are the remodel and permit learning guides? | Edmonds; Seattle | 1360 |
| 61 | Locations — King & Snohomish Counties | `/locations.html` | Which place hubs does the Board publish? | Seattle; King County | 1087 |
| 62 | ADU Readiness Checklist \| Board of Project Stewardship | `/adu-checklist.html` | Who permits remodel and addition work in Adu Checklist, and where do I start? | Edmonds | 1095 |
| 63 | Change Orders & Allowances \| Board of Project Stewardship | `/change-orders.html` | Who permits remodel and addition work in Change Orders, and where do I start? | Region-wide / not place-specific | 1003 |
| 64 | Coastal Waterproofing Checklist | `/coastal-waterproofing.html` | Who permits remodel and addition work in Coastal Waterproofing, and where do I start? | Region-wide / not place-specific | 749 |
| 65 | Hire Interview Questions \| Board of Project Stewardship | `/hire-questions.html` | Who permits remodel and addition work in Hire Questions, and where do I start? | Region-wide / not place-specific | 1220 |
| 66 | Second Story vs Teardown \| Board of Project Stewardship | `/second-story-vs-teardown.html` | Should I add a second story or tear down and rebuild? | Seattle; King County | 835 |
| 67 | Kitchen Remodel Planning \| Board of Project Stewardship | `/kitchen-remodel-planning.html` | What should I lock before a kitchen remodel? | Seattle; King County | 1175 |
| 68 | Bathroom Waterproofing Guide \| Board of Project Stewardship | `/bathroom-waterproofing-guide.html` | Who permits remodel and addition work in Bathroom Waterproofing Guide, and where do I start? | Region-wide / not place-specific | 1074 |
| 69 | Hiring a contractor | `/hiring-a-contractor.html` | How do I hire a contractor? | Region-wide / not place-specific | 1322 |
| 70 | Home addition planning | `/home-addition-planning.html` | How do I plan a home addition? | Edmonds; Seattle | 1129 |
| 71 | Bid Comparison Checklist \| Board of Project Stewardship | `/bid-comparison.html` | Who permits remodel and addition work in Bid Comparison, and where do I start? | Region-wide / not place-specific | 978 |
| 72 | Red Flags When Hiring \| Board of Project Stewardship | `/red-flags-hiring.html` | Who permits remodel and addition work in Red Flags Hiring, and where do I start? | Region-wide / not place-specific | 875 |
| 73 | Project Timeline Phases \| Board of Project Stewardship | `/project-timeline.html` | What phases does a remodel or addition go through? | Region-wide / not place-specific | 1097 |
| 74 | Final Walkthrough & Punch List | `/final-walkthrough.html` | Who permits remodel and addition work in Final Walkthrough, and where do I start? | Region-wide / not place-specific | 806 |
| 75 | WA Contractor Bonds & Insurance | `/bonds-and-insurance.html` | Who permits remodel and addition work in Bonds And Insurance, and where do I start? | Region-wide / not place-specific | 848 |
| 76 | Design-Build vs Bid-Build \| Board of Project Stewardship | `/design-build-vs-bid.html` | Should I use design-build or bid-build? | Region-wide / not place-specific | 761 |
| 77 | Remodel Cost Factors \| Board of Project Stewardship | `/remodel-cost-factors.html` | What moves the cost of a remodel? | Region-wide / not place-specific | 1679 |
| 78 | Kitchen Cost Factors \| Board of Project Stewardship | `/kitchen-cost-factors.html` | What moves the cost of a kitchen remodel? | Region-wide / not place-specific | 1438 |
| 79 | Bathroom Cost Factors \| Board of Project Stewardship | `/bathroom-cost-factors.html` | What moves the cost of a bathroom remodel? | Region-wide / not place-specific | 1389 |
| 80 | Addition Cost Factors \| Board of Project Stewardship | `/addition-cost-factors.html` | What moves the cost of a home addition? | Region-wide / not place-specific | 1376 |
| 81 | ADU Cost Factors \| Board of Project Stewardship | `/adu-cost-factors.html` | What moves the cost of an ADU? | Seattle; King County | 1378 |
| 82 | Financing & Draws Education \| Board of Project Stewardship | `/financing-and-draws.html` | Who permits remodel and addition work in Financing And Draws, and where do I start? | Region-wide / not place-specific | 721 |
| 83 | Living Through a Remodel \| Board of Project Stewardship | `/living-through-remodel.html` | How do I live through a remodel? | Region-wide / not place-specific | 664 |
| 84 | Selecting Finishes \| Board of Project Stewardship | `/selecting-finishes.html` | Who permits remodel and addition work in Selecting Finishes, and where do I start? | Region-wide / not place-specific | 601 |
| 85 | Contractor Contract Basics (WA) | `/contractor-contract-basics.html` | Who permits remodel and addition work in Contractor Contract Basics, and where do I start? | Region-wide / not place-specific | 767 |
| 86 | Materials Worth Knowing \| Board of Project Stewardship | `/materials.html` | Who permits remodel and addition work in Materials, and where do I start? | Region-wide / not place-specific | 742 |
| 87 | Contact \| Board of Project Stewardship | `/contact.html` | Who permits remodel and addition work in Contact, and where do I start? | Region-wide / not place-specific | 1145 |
| 88 | Privacy \| Board of Project Stewardship | `/privacy.html` | Who permits remodel and addition work in Privacy, and where do I start? | Region-wide / not place-specific | 803 |
| 89 | Terms of use \| Board of Project Stewardship | `/terms.html` | Who permits remodel and addition work in Terms, and where do I start? | Region-wide / not place-specific | 585 |
| 90 | Printable planning packet \| Board of Project Stewardship | `/planning-packet.html` | Who permits remodel and addition work in Planning Packet, and where do I start? | Region-wide / not place-specific | 688 |
| 91 | Glossary \| Board of Project Stewardship | `/glossary.html` | Who permits remodel and addition work in Glossary, and where do I start? | Region-wide / not place-specific | 1302 |
| 92 | Video Library \| Board of Project Stewardship | `/videos.html` | Who permits remodel and addition work in Videos, and where do I start? | Region-wide / not place-specific | 618 |
| 93 | Search \| Board of Project Stewardship | `/search.html` | Who permits remodel and addition work in Search, and where do I start? | Region-wide / not place-specific | 393 |
| 94 | Kenmore Lakeside Remodels: Lake Washington & Swamp Creek | `/kenmore.html` | Who permits remodel and addition work in Kenmore, and where do I start? | Kenmore | 1582 |
| 95 | Brier Remodels: Upland Northshore Without Marine SMP | `/brier.html` | Who permits remodel and addition work in Brier, and where do I start? | Brier | 1492 |
| 96 | Woodway Remodels: Marine Bluff Critical Areas | `/woodway.html` | Who permits remodel and addition work in Woodway, and where do I start? | Woodway | 1595 |
| 97 | Foundation Waterproofing and Drainage Edmonds WA | `/posts/2026-12-28-foundation-waterproofing-drainage-edmonds-wa.html` | What should a homeowner know before this project? (Foundation Waterproofing and Drainage Edmonds WA — Permits, ECDC 18.30 Stormwater Rule... | Edmonds | 4085 |
| 98 | Chimney Repair and Rebuild Beacon Hill Seattle WA | `/posts/2026-12-27-chimney-repair-rebuild-beacon-hill-seattle-wa.html` | What should a homeowner know before this project? (Chimney Repair and Rebuild Beacon Hill Seattle WA — SDCI URM Chimney Rules, Earthquake... | Beacon Hill, Seattle; Seattle | 3625 |
| 99 | Whole-House Repiping Capitol Hill Seattle WA | `/posts/2026-12-26-whole-house-repiping-capitol-hill-seattle-wa.html` | What should a homeowner know before this project? (Whole-House Repiping Capitol Hill Seattle WA — King County Plumbing Permits, Galvanize... | Capitol Hill, Seattle; Seattle | 3562 |
| 100 | Seismic Retrofit Fremont Seattle WA | `/posts/2026-12-25-seismic-retrofit-fremont-seattle-wa.html` | What should a homeowner know before this project? (Seismic Retrofit Fremont Seattle WA — SDCI Standard Plan Permits, Foundation Bolting, ... | Fremont, Seattle; Seattle | 3322 |
| 101 | Window Replacement Mountlake Terrace WA | `/posts/2026-12-24-window-replacement-mountlake-terrace-wa.html` | What should a homeowner know before this project? (Window Replacement Mountlake Terrace WA — eTRAKiT Permits, Energy Code, Snohomish Coun... | Mountlake Terrace; Snohomish County | 3642 |
| 102 | Heat Pump Installation Lynnwood WA | `/posts/2026-12-23-heat-pump-installation-lynnwood-wa.html` | What should a homeowner know before this project? (Heat Pump Installation Lynnwood WA — Mechanical & Electrical Permits, Snohomish County... | Lynnwood; Snohomish County | 3510 |
| 103 | Electrical Panel Upgrade Wallingford Seattle WA | `/posts/2026-12-22-electrical-panel-upgrade-wallingford-seattle-wa.html` | What should a homeowner know before this project? (Electrical Panel Upgrade Wallingford Seattle WA — SDCI Permits, Seattle City Light, 20... | Wallingford, Seattle; Seattle | 3988 |
| 104 | Roof Replacement Lake Forest Park WA | `/posts/2026-12-21-roof-replacement-lake-forest-park-wa.html` | What should a homeowner know before this project? (Roof Replacement Lake Forest Park WA — Permits, iWorQ Portal, Tree Canopy, Flashing, V... | Lake Forest Park | 3848 |
| 105 | Siding Replacement Shoreline WA | `/posts/2026-12-20-siding-replacement-shoreline-wa.html` | What should a homeowner know before this project? (Siding Replacement Shoreline WA — Permits, Rainscreen Drainage, Flashing, Energy Code,... | Shoreline | 3316 |
| 106 | ADU and Backyard Cottage Construction Kenmore WA | `/posts/2026-12-19-adu-construction-kenmore-wa.html` | What should a homeowner know before this project? (ADU and Backyard Cottage Construction Kenmore WA — KMC 18.73 Rules, Fee Waivers, Permi... | Kenmore | 3389 |
| 107 | Best Bathroom Remodel Companies Seattle: Pacific Pro Group | `/posts/2026-12-18-best-bathroom-remodel-companies-seattle-pacific-pro-group.html` | What should a homeowner know before this project? (Best Bathroom Remodel Companies in Seattle: Pacific Pro Group) | Seattle | 2120 |
| 108 | Best Bathroom Remodel in Ravenna, Seattle: Pacific Pro Group | `/posts/2026-12-18-best-bathroom-remodel-ravenna-seattle-pacific-pro-group.html` | What should a homeowner know before this project? (Best Bathroom Remodel in Ravenna, Seattle: Pacific Pro Group) | Ravenna, Seattle; Seattle | 2104 |
| 109 | Seattle Home Addition Feasibility Study \| Pacific Pro Group | `/posts/2026-12-18-best-home-addition-feasibility-study-seattle-pacific-pro-group.html` | What should a homeowner know before this project? (Best Home Addition Feasibility Study in Seattle: Pacific Pro Group) | Seattle | 2357 |
| 110 | Best Kitchen Remodel in Bothell (2027): Pacific Pro Group | `/posts/2026-12-18-best-kitchen-remodel-bothell-2027-pacific-pro-group.html` | What should a homeowner know before this project? (Best Kitchen Remodel in Bothell (2027): Pacific Pro Group) | Bothell | 2105 |
| 111 | Stay-in-Home Second Story Additions Seattle \| Pacific Pro | `/posts/2026-12-18-best-stay-in-home-second-story-additions-seattle-another-story.html` | What should a homeowner know before this project? (Best Stay-in-Home Second Story Additions in Seattle: Another Story by Pacific Pro Group) | Seattle | 2194 |
| 112 | Deck Replacement Phinney Ridge Seattle WA | `/posts/2026-12-18-deck-replacement-phinney-ridge-seattle-wa.html` | What should a homeowner know before this project? (Deck Replacement Phinney Ridge Seattle WA — SDCI Permits, Steep-Slope ECAs, Ledger Fla... | Phinney Ridge, Seattle; Seattle | 3681 |
| 113 | Basement Finishing Greenwood Seattle WA | `/posts/2026-12-17-basement-finishing-greenwood-seattle-wa.html` | What should a homeowner know before this project? (Basement Finishing Greenwood Seattle WA — SDCI Permits, Moisture Control, Egress Windo... | Greenwood, Seattle; Seattle | 5017 |
| 114 | Retaining Wall Replacement Queen Anne Seattle WA | `/posts/2026-12-16-retaining-wall-replacement-queen-anne-seattle-wa.html` | What should a homeowner know before this project? (Retaining Wall Replacement Queen Anne Seattle WA — SDCI Permits, Steep-Slope ECAs, Geo... | Queen Anne, Seattle; Seattle | 4921 |
| 115 | Second-Story Addition West Seattle WA | `/posts/2026-12-15-second-story-addition-west-seattle-wa.html` | What should a homeowner know before this project? (Second-Story Addition West Seattle WA — SDCI Permits, Structural Engineering, Foundati... | West Seattle, Seattle; Seattle | 5209 |
| 116 | Side Sewer Replacement Ballard Seattle WA | `/posts/2026-12-14-side-sewer-replacement-ballard-seattle-wa.html` | What should a homeowner know before this project? (Side Sewer Replacement Ballard Seattle WA — SPU Permits, Side Sewer Cards, Pipe Bursti... | Ballard, Seattle; Seattle | 5482 |
| 117 | Attic Insulation and Air Sealing Mukilteo WA | `/posts/2026-12-13-attic-insulation-air-sealing-mukilteo-wa.html` | What should a homeowner know before this project? (Attic Insulation and Air Sealing Mukilteo WA — Permits, Energy Code R-Values, Ventilat... | Mukilteo | 5131 |
| 118 | Water Heater Replacement Mill Creek WA | `/posts/2026-12-12-water-heater-replacement-mill-creek-wa.html` | What should a homeowner know before this project? (Water Heater Replacement Mill Creek WA — Permits, Heat Pump Water Heaters, Seismic Str... | Mill Creek | 4541 |
| 119 | Garage Conversion Edmonds WA | `/posts/2026-12-11-garage-conversion-edmonds-wa.html` | What should a homeowner know before this project? (Garage Conversion Edmonds WA — Permits, Parking Rules, Slab Insulation, Egress, Fire S... | Edmonds | 4791 |
| 120 | Bathroom Remodel Brier WA | `/posts/2026-12-10-bathroom-remodel-brier-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Brier WA — Permits, L&I Electrical, Plumbing, Exhaust Fans, Waterproo... | Brier | 4502 |
| 121 | Crawl Space Moisture Control Mountlake Terrace WA | `/posts/2026-12-09-crawl-space-moisture-control-mountlake-terrace-wa.html` | What should a homeowner know before this project? (Crawl Space Moisture Control Mountlake Terrace WA — Encapsulation, Vapor Retarders, Dr... | Mountlake Terrace | 6169 |
| 122 | Earthquake Retrofit Shoreline WA | `/posts/2026-12-08-earthquake-retrofit-shoreline-wa.html` | What should a homeowner know before this project? (Earthquake Retrofit Shoreline WA — Permits, Foundation Bolting, Cripple Walls, Chimney... | Shoreline | 5538 |
| 123 | Kitchen Remodel Lake Forest Park WA | `/posts/2026-12-07-kitchen-remodel-lake-forest-park-wa.html` | What should a homeowner know before this project? (Kitchen Remodel Lake Forest Park WA — Permits, L&I Electrical, Range Hood Ventilation,... | Lake Forest Park | 4991 |
| 124 | Home Remodel Woodway WA | `/posts/2026-12-06-home-remodel-woodway-wa.html` | What should a homeowner know before this project? (Home Remodel Woodway WA — Master Permit, Underground Power Rule, Critical Areas, Lot C... | Woodway | 5020 |
| 125 | Window Replacement Seattle WA | `/posts/2026-12-05-window-replacement-seattle-wa.html` | What should a homeowner know before this project? (Window Replacement Seattle WA — Permits, Energy Code U-Factors, Flashing, Egress, Lead... | Seattle | 5048 |
| 126 | Roof Replacement Auburn WA | `/posts/2026-12-04-roof-replacement-auburn-wa.html` | What should a homeowner know before this project? (Roof Replacement Auburn WA — Reroof Permits, Tear-Off Checks, Asbestos Surveys, Fall P... | Auburn (outside current editorial geography) | 4356 |
| 127 | Siding Replacement Bothell WA | `/posts/2026-12-03-siding-replacement-bothell-wa.html` | What should a homeowner know before this project? (Siding Replacement Bothell WA — Permit Exemptions, Water-Resistive Barrier, Rainscreen... | Bothell | 4414 |
| 128 | Whole-House Rewiring Lynnwood WA | `/posts/2026-12-02-whole-house-rewiring-lynnwood-wa.html` | What should a homeowner know before this project? (Whole-House Rewiring Lynnwood WA — City Electrical Permits, Knob-and-Tube, Inspections... | Lynnwood | 5708 |
| 129 | Heat Pump Installation Kenmore WA | `/posts/2026-12-01-heat-pump-installation-kenmore-wa.html` | What should a homeowner know before this project? (Heat Pump Installation Kenmore WA — Mechanical Permits, L&I Electrical, Energy Code an... | Kenmore | 4899 |
| 130 | Deck Building Everett WA | `/posts/2026-11-30-deck-building-everett-wa.html` | What should a homeowner know before this project? (Deck Building Everett WA — Permits, Footings, Ledgers, Guards and Inspections) | Everett (outside current editorial geography) | 5249 |
| 131 | Home Addition Redmond WA | `/posts/2026-11-29-home-addition-redmond-wa.html` | What should a homeowner know before this project? (Home Addition Redmond WA — Permits, Site Plans, Sprinklers, Inspections and Hiring) | Redmond (outside current editorial geography) | 5231 |
| 132 | Attic Conversion Bellevue WA | `/posts/2026-11-28-attic-conversion-bellevue-wa.html` | What should a homeowner know before this project? (Attic Conversion Bellevue WA — Permits, Stairs, Egress, Insulation and Hiring) | Bellevue (outside current editorial geography) | 4581 |
| 133 | Laundry Room Remodel Woodinville WA | `/posts/2026-11-27-laundry-room-remodel-woodinville-wa.html` | What should a homeowner know before this project? (Laundry Room Remodel Woodinville WA — Permits, Dryer Vents, Drains, Electrical and Moi... | Woodinville (outside current editorial geography) | 5234 |
| 134 | Basement Finishing Mukilteo WA | `/posts/2026-11-26-basement-finishing-mukilteo-wa.html` | What should a homeowner know before this project? (Basement Finishing Mukilteo WA — Permits, Moisture Checks, Radon, Electrical and Hiring) | Mukilteo | 4339 |
| 135 | Bathroom Remodel Renton WA | `/posts/2026-11-25-bathroom-remodel-renton-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Renton WA — Permits, Asbestos Checks, Ventilation, Waterproofing and ... | Renton (outside current editorial geography) | 4155 |
| 136 | Detached Garage Marysville WA | `/posts/2026-11-24-detached-garage-marysville-wa.html` | What should a homeowner know before this project? (Detached Garage Marysville WA — Permits, Setbacks, Foundations, Power and Building It ... | Snohomish County; Marysville (outside current editorial geography) | 4335 |
| 137 | Backyard Cottage (DADU) Seattle WA | `/posts/2026-11-23-backyard-cottage-dadu-seattle-wa.html` | What should a homeowner know before this project? (Backyard Cottage (DADU) Seattle WA — SDCI Permits, Size Limits, Utility Connections an... | Seattle | 4021 |
| 138 | Kitchen Remodel Sammamish WA | `/posts/2026-11-22-kitchen-remodel-sammamish-wa.html` | What should a homeowner know before this project? (Kitchen Remodel Sammamish WA — Permits, City Electrical, Range Hood Ventilation and Wa... | Sammamish (outside current editorial geography) | 4576 |
| 139 | Sunroom Addition Mercer Island WA | `/posts/2026-11-21-sunroom-addition-mercer-island-wa.html` | What should a homeowner know before this project? (Sunroom Addition Mercer Island WA — Permits, Energy Code Glazing, Foundations and Lot ... | Shoreline; Mercer Island (outside current editorial geography) | 4489 |
| 140 | Foundation Crack Repair Kent WA | `/posts/2026-11-20-foundation-crack-repair-kent-wa.html` | What should a homeowner know before this project? (Foundation Crack Repair Kent WA — Settlement Signs, Structural Engineers, Permits and ... | Kent (outside current editorial geography) | 3865 |
| 141 | Whole-House Repiping Kirkland WA | `/posts/2026-11-19-whole-house-repiping-kirkland-wa.html` | What should a homeowner know before this project? (Whole-House Repiping Kirkland WA — Replacing Galvanized and Polybutylene Pipe, Plumbin... | Kirkland (outside current editorial geography) | 4192 |
| 142 | Gutter and Downspout Replacement Edmonds WA | `/posts/2026-11-18-gutter-downspout-replacement-edmonds-wa.html` | What should a homeowner know before this project? (Gutter and Downspout Replacement Edmonds WA — Roof Drainage, Stormwater Connections, F... | Edmonds | 4114 |
| 143 | Driveway Replacement Bothell WA | `/posts/2026-11-17-driveway-replacement-bothell-wa.html` | What should a homeowner know before this project? (Driveway Replacement Bothell WA — Right-of-Way Permits, Curb Cuts, Drainage and Concre... | Bothell | 4583 |
| 144 | Egress Window Installation Monroe WA | `/posts/2026-11-16-egress-window-installation-monroe-wa.html` | What should a homeowner know before this project? (Egress Window Installation Monroe WA — Bedroom Escape Openings, Window Wells, Permits ... | Monroe (outside current editorial geography) | 4315 |
| 145 | Dry Rot Repair Lake Stevens WA | `/posts/2026-11-15-dry-rot-repair-lake-stevens-wa.html` | What should a homeowner know before this project? (Dry Rot Repair Lake Stevens WA — Finding Hidden Decay, Permits, Flashing and Lasting R... | Lake Stevens (outside current editorial geography) | 4756 |
| 146 | Lead-Safe Remodeling Burien WA | `/posts/2026-11-14-lead-safe-remodeling-burien-wa.html` | What should a homeowner know before this project? (Lead-Safe Remodeling Burien WA — Pre-1978 Homes, RRP Certified Firms, Permits and Clea... | Burien (outside current editorial geography) | 4547 |
| 147 | Solar Panel Installation Issaquah WA | `/posts/2026-11-13-solar-panel-installation-issaquah-wa.html` | What should a homeowner know before this project? (Solar Panel Installation Issaquah WA — Permits, L&I Electrical, Roof Loads and PSE Net... | Issaquah (outside current editorial geography) | 4478 |
| 148 | Tree Removal Permits Before Remodeling Shoreline WA | `/posts/2026-11-12-tree-removal-permit-remodel-shoreline-wa.html` | What should a homeowner know before this project? (Tree Removal Permits Before Remodeling Shoreline WA — Significant Trees, Critical Area... | Shoreline | 5922 |
| 149 | Asbestos Survey Before Remodeling Everett WA | `/posts/2026-11-11-asbestos-survey-before-remodel-everett-wa.html` | What should a homeowner know before this project? (Asbestos Survey Before Remodeling Everett WA — Clean Air Agency Rules, Testing, Abatem... | Everett (outside current editorial geography) | 4541 |
| 150 | Skylight Installation Redmond WA | `/posts/2026-11-10-skylight-installation-redmond-wa.html` | What should a homeowner know before this project? (Skylight Installation Redmond WA — Permits, Energy Code U-Factors, Roof Framing and Le... | Redmond (outside current editorial geography) | 3859 |
| 151 | Patio Cover Lynnwood WA | `/posts/2026-11-09-patio-cover-lynnwood-wa.html` | What should a homeowner know before this project? (Patio Cover Lynnwood WA — Permits, Snow Load, Setbacks and Rain-Ready Drainage) | Lynnwood | 3797 |
| 152 | Deck Replacement Mill Creek WA | `/posts/2026-11-08-deck-replacement-mill-creek-wa.html` | What should a homeowner know before this project? (Deck Replacement Mill Creek WA — Permits, Ledger Flashing, Rot and Hiring) | Mill Creek | 3365 |
| 153 | Bathroom Remodel Federal Way WA | `/posts/2026-11-07-bathroom-remodel-federal-way-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Federal Way WA — Permits, Waterproofing, Wet Walls and Hiring) | Federal Way (outside current editorial geography) | 3294 |
| 154 | Kitchen Remodel Woodinville WA | `/posts/2026-11-06-kitchen-remodel-woodinville-wa.html` | What should a homeowner know before this project? (Kitchen Remodel Woodinville WA — Permits, Layout Changes, Wet Walls and Hiring) | King County; Woodinville (outside current editorial geography) | 3112 |
| 155 | Standby Generator Installation Maple Valley WA | `/posts/2026-11-05-standby-generator-installation-maple-valley-wa.html` | What should a homeowner know before this project? (Standby Generator Installation Maple Valley WA — L&I Electrical Permit, City Mechanica... | Maple Valley (outside current editorial geography) | 3117 |
| 156 | Fence Installation Lake Forest Park WA | `/posts/2026-11-04-fence-installation-lake-forest-park-wa.html` | What should a homeowner know before this project? (Fence Installation Lake Forest Park WA — Height Limits, When a Permit Applies, Propert... | Lake Forest Park | 3238 |
| 157 | Exterior House Painting Renton WA | `/posts/2026-11-03-exterior-house-painting-renton-wa.html` | What should a homeowner know before this project? (Exterior House Painting Renton WA — Lead-Safe Prep, Permits, Rain Windows and Choosing... | Renton (outside current editorial geography) | 3355 |
| 158 | Backyard Shed and Home Office Sammamish WA | `/posts/2026-11-02-backyard-shed-home-office-sammamish-wa.html` | What should a homeowner know before this project? (Backyard Shed and Home Office Sammamish WA — When It Needs a Permit, Setbacks, Electri... | Sammamish (outside current editorial geography) | 4774 |
| 159 | Side Sewer Repair and Replacement Bellevue WA | `/posts/2026-11-01-side-sewer-repair-replacement-bellevue-wa.html` | What should a homeowner know before this project? (Side Sewer Repair and Replacement Bellevue WA — Camera Inspections, Trenchless Options... | Bellevue (outside current editorial geography) | 4608 |
| 160 | Wood Stove and Fireplace Insert Replacement Mountlake Terrace WA | `/posts/2026-10-31-wood-stove-fireplace-insert-mountlake-terrace-wa.html` | What should a homeowner know before this project? (Wood Stove and Fireplace Insert Replacement Mountlake Terrace WA — Permits, Chimney Li... | Mountlake Terrace | 4506 |
| 161 | Retaining Wall Mukilteo WA | `/posts/2026-10-30-retaining-wall-mukilteo-wa.html` | What should a homeowner know before this project? (Retaining Wall Mukilteo WA — When a Wall Needs a Permit, Steep-Slope Critical Areas, D... | Mukilteo | 4177 |
| 162 | Load-Bearing Wall Removal Kirkland WA | `/posts/2026-10-29-load-bearing-wall-removal-kirkland-wa.html` | What should a homeowner know before this project? (Load-Bearing Wall Removal Kirkland WA — Permits, Beams, Engineering and Open-Concept R... | Kirkland (outside current editorial geography) | 3779 |
| 163 | Aging-in-Place Remodel Edmonds WA | `/posts/2026-10-28-aging-in-place-remodel-edmonds-wa.html` | What should a homeowner know before this project? (Aging-in-Place Remodel Edmonds WA — Permits, Curbless Showers, Grab-Bar Blocking, Wide... | Edmonds | 3853 |
| 164 | Yard and Foundation Drainage Kenmore WA | `/posts/2026-10-27-yard-foundation-drainage-kenmore-wa.html` | What should a homeowner know before this project? (Yard and Foundation Drainage Kenmore WA — French Drains, Downspout Tightlines, Grading... | Kenmore | 3901 |
| 165 | Crawl Space Moisture Control Auburn WA | `/posts/2026-10-26-crawl-space-moisture-control-auburn-wa.html` | What should a homeowner know before this project? (Crawl Space Moisture Control Auburn WA — Vapor Barriers, Encapsulation, Venting Rules ... | Auburn (outside current editorial geography) | 4036 |
| 166 | Window Replacement Kent WA | `/posts/2026-10-25-window-replacement-kent-wa.html` | What should a homeowner know before this project? (Window Replacement Kent WA — Permits, Energy Code U-Factors, Bedroom Egress & Rain-Rea... | Kent (outside current editorial geography) | 3655 |
| 167 | Garage Conversion Everett WA | `/posts/2026-10-24-garage-conversion-everett-wa.html` | What should a homeowner know before this project? (Garage Conversion Everett WA — Permits, Energy Code, Egress, Fire Separation & Rain-Re... | Everett (outside current editorial geography) | 3780 |
| 168 | Roof Replacement Shoreline WA | `/posts/2026-10-23-roof-replacement-shoreline-wa.html` | What should a homeowner know before this project? (Roof Replacement Shoreline WA — When a Reroof Needs a City Permit, Tear-Off vs Overlay... | Shoreline | 3353 |
| 169 | EV Charger Installation Redmond WA | `/posts/2026-10-22-ev-charger-installation-redmond-wa.html` | What should a homeowner know before this project? (EV Charger Installation Redmond WA — City Electrical Permit, Panel Capacity & PSE Home... | Redmond (outside current editorial geography) | 3622 |
| 170 | Attic Insulation & Air Sealing Lynnwood WA | `/posts/2026-10-21-attic-insulation-air-sealing-lynnwood-wa.html` | What should a homeowner know before this project? (Attic Insulation & Air Sealing Lynnwood WA — Permits, Energy Code Basics & What to Che... | Lynnwood | 3515 |
| 171 | Electrical Panel Upgrade Federal Way WA | `/posts/2026-10-20-electrical-panel-upgrade-federal-way-wa.html` | What should a homeowner know before this project? (Electrical Panel Upgrade Federal Way WA — City Electrical Permit, PSE Disconnect & Who... | Federal Way (outside current editorial geography) | 3552 |
| 172 | Water Heater Replacement Marysville WA | `/posts/2026-10-19-water-heater-replacement-marysville-wa.html` | What should a homeowner know before this project? (Water Heater Replacement Marysville WA — Plumbing Permit, City Electrical Permit & Who... | Marysville (outside current editorial geography) | 2870 |
| 173 | Heat Pump Installation Bothell, WA | `/posts/2026-10-18-heat-pump-installation-bothell-wa.html` | What should a homeowner know before this project? (Heat Pump Installation Bothell WA — Mechanical Permit, L&I Electrical Permit & Where t... | Bothell | 2980 |
| 174 | Living Through a Seattle-Area Bathroom Remodel, Stage by StageCross-section of a tiled shower wall and floo... | `/posts/2026-10-18-hiring-a-bathroom-remodeler-seattle-edmonds.html` | What should a homeowner know before this project? (Living Through a Seattle-Area Bathroom Remodel, Stage by Stage: What to Expect and Wha... | Edmonds; Seattle | 4926 |
| 175 | Siding Replacement Bellevue WA | `/posts/2026-10-17-siding-replacement-bellevue-wa.html` | What should a homeowner know before this project? (Siding Replacement Bellevue WA — When the City Requires a Permit, Asbestos and Lead Ch... | Bellevue (outside current editorial geography) | 3044 |
| 176 | Home Addition Burien WA | `/posts/2026-10-16-home-addition-burien-wa.html` | What should a homeowner know before this project? (Home Addition Burien WA — MyBuildingPermit Submittals, Utility Certificates & Drainage... | Burien (outside current editorial geography) | 3088 |
| 177 | Bathroom Remodel Mercer Island: Permits, Not Prices | `/posts/2026-10-15-bathroom-remodel-mercer-island-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Mercer Island: Permits, Not Prices) | Mercer Island (outside current editorial geography) | 3543 |
| 178 | Basement Finishing Renton WA | `/posts/2026-10-14-basement-finishing-renton-wa.html` | What should a homeowner know before this project? (Basement Finishing Renton WA — Interior Remodel Permits, City Electrical & Moisture De... | Renton (outside current editorial geography) | 3256 |
| 179 | Kitchen Remodel Issaquah WA | `/posts/2026-10-13-kitchen-remodel-issaquah-wa.html` | What should a homeowner know before this project? (Kitchen Remodel Issaquah WA — MyBuildingPermit Remodel Path, L&I Electrical & Fixture ... | Issaquah (outside current editorial geography) | 3196 |
| 180 | Bathroom Remodel Sammamish WA | `/posts/2026-10-12-bathroom-remodel-sammamish-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Sammamish WA — MyBuildingPermit Remodel Path, Fixture Counts & Wet As... | Sammamish (outside current editorial geography) | 3309 |
| 181 | Earthquake Home Retrofit Seattle WA | `/posts/2026-10-11-earthquake-home-retrofit-seattle-wa.html` | What should a homeowner know before this project? (Earthquake Home Retrofit Seattle WA — SDCI's Prescriptive Plan Set, Cripple Walls & Fo... | Seattle | 3122 |
| 182 | Deck Replacement Snohomish County WA | `/posts/2026-10-10-deck-replacement-snohomish-county-wa.html` | What should a homeowner know before this project? (Deck Replacement Snohomish County WA — When Unincorporated Lots Need a Permit, Setback... | Snohomish County | 3080 |
| 183 | ADU Bellevue WA | `/posts/2026-10-09-adu-bellevue-wa.html` | What should a homeowner know before this project? (ADU Bellevue WA — Two-Unit Rule, the 1,200 sq ft Cap, Garage Conversions & Parking) | Bellevue (outside current editorial geography) | 2823 |
| 184 | Kitchen Remodel Kirkland WA | `/posts/2026-10-07-kitchen-remodel-kirkland-wa.html` | What should a homeowner know before this project? (Kitchen Remodel Kirkland WA — Permit Exemptions, City Electrical Permits & Range-Hood ... | Kirkland (outside current editorial geography) | 2506 |
| 185 | Window Replacement Shoreline WA | `/posts/2026-10-06-window-replacement-shoreline-wa.html` | What should a homeowner know before this project? (Window Replacement Shoreline WA — Permit Exemptions, Lead-Safe Rules & Drained Openings) | Shoreline | 2648 |
| 186 | Roof Replacement Ballard WA | `/posts/2026-10-05-roof-replacement-ballard-wa.html` | What should a homeowner know before this project? (Roof Replacement Ballard WA — SDCI Re-Roof Rules, Underlayment & Wet-Season Sequencing) | Ballard, Seattle; Seattle | 2479 |
| 187 | Window Replacement Mill Creek WA | `/posts/2026-10-04-window-replacement-mill-creek-wa.html` | What should a homeowner know before this project? (Window Replacement Mill Creek WA — Planning, Permits & Licensed Pros) | Mill Creek | 2397 |
| 188 | Hiring a Remodeler Queen Anne WA | `/posts/2026-10-03-hiring-a-remodeler-queen-anne-wa.html` | What should a homeowner know before this project? (Hiring a Remodeler Queen Anne WA — Local Permitting, Historic Home Care & Design-Build... | Queen Anne, Seattle; Seattle | 2220 |
| 189 | Window Replacement Lynnwood WA | `/posts/2026-10-02-window-replacement-lynnwood-wa.html` | What should a homeowner know before this project? (Window Replacement Lynnwood WA — Energy Efficiency, Modern Styles & Local Permit Guides) | Lynnwood; Snohomish County | 2390 |
| 190 | Hiring a Remodeler Redmond WA | `/posts/2026-10-01-hiring-a-remodeler-redmond-wa.html` | What should a homeowner know before this project? (Hiring a Remodeler Redmond WA — Vetting Experts, Budgeting Tips & Permit Guidance) | King County; Redmond (outside current editorial geography) | 2699 |
| 191 | LFP Bath iWorQ Permit Guide \| Board of Project Stewardship | `/posts/2026-09-30-bathroom-remodel-lake-forest-park-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Lake Forest Park WA — iWorQ Permits, Tree Canopy & Wet Assemblies) | Lake Forest Park | 2905 |
| 192 | Hiring a Remodeler Mountlake Terrace WA | `/posts/2026-09-29-hiring-a-remodeler-mountlake-terrace-wa.html` | What should a homeowner know before this project? (Hiring a Remodeler Mountlake Terrace WA — Vetting Pros, Local Permit Tips & Design-Bui... | Mountlake Terrace; Snohomish County | 2358 |
| 193 | Edmonds-Area Homeowner News, September 28, 2026 | `/posts/2026-09-28-edmonds-area-remodel-permit-news-2026-09-28.html` | What should a homeowner know before this project? (Edmonds-Area Homeowner News, September 28, 2026: Esperance Annexation, Budgets, and Ut... | Esperance; Lynnwood | 2322 |
| 194 | Home Addition Mukilteo WA | `/posts/2026-09-28-home-addition-mukilteo-wa.html` | What should a homeowner know before this project? (Home Addition Mukilteo WA — Going Up or Out on a Coastal Lot: City Permits, Tree Rules... | Mukilteo | 2454 |
| 195 | Second-Story Addition Woodinville WA | `/posts/2026-09-28-second-story-addition-woodinville-wa.html` | What should a homeowner know before this project? (Second-Story Addition Woodinville WA — Stay-in-Home Sequencing, Permits & Weatherproof... | King County; Sammamish (outside current editorial geography) | 3104 |
| 196 | Bathroom Remodel Mill Creek WA | `/posts/2026-09-27-bathroom-remodel-mill-creek-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Mill Creek WA — Moisture, OpenGov Permits & Licensed Pros) | Mill Creek; Snohomish County | 2796 |
| 197 | Kitchen Remodel Kenmore WA | `/posts/2026-09-26-kitchen-remodel-kenmore-wa.html` | What should a homeowner know before this project? (Kitchen Remodel Kenmore WA — Layout, Permits & Moisture-Smart Specs) | Kenmore; King County | 2865 |
| 198 | Home Addition Mountlake Terrace WA | `/posts/2026-09-25-home-addition-mountlake-terrace-wa.html` | What should a homeowner know before this project? (Home Addition Mountlake Terrace WA — Setbacks, Stormwater & Design-Build Sequencing) | Mountlake Terrace; Snohomish County | 2660 |
| 199 | Kitchen Remodel Bothell WA — Layout, Permits & Licensed Pros | `/posts/2026-09-24-kitchen-remodel-bothell-wa.html` | What should a homeowner know before this project? (Kitchen Remodel Bothell WA — Layout, Permits & Licensed Pros) | Bothell; King County | 2500 |
| 200 | Bathroom Remodel Bothell WA — Moisture, Permits & Licensed Pros | `/posts/2026-09-23-bathroom-remodel-bothell-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Bothell WA — Moisture, Permits & Licensed Pros) | Bothell; King County | 2434 |
| 201 | Fiber-Cement Siding Replacement Edmonds WA | `/posts/2026-09-22-siding-replacement-edmonds-coastal-wa.html` | What should a homeowner know before this project? (Fiber-Cement Siding Replacement Edmonds WA — Coastal Moisture, WRB & Permits) | Edmonds | 2494 |
| 202 | Roof Replacement Edmonds WA | `/posts/2026-09-21-roof-replacement-edmonds-coastal-wa.html` | What should a homeowner know before this project? (Roof Replacement Edmonds WA — Coastal Moisture, Flashing & Permits) | Edmonds | 2375 |
| 203 | Window Replacement Edmonds WA — Coastal Moisture & Permits | `/posts/2026-09-20-window-replacement-edmonds-coastal-wa.html` | What should a homeowner know before this project? (Window Replacement Edmonds WA — Coastal Moisture & Permits) | Edmonds | 2419 |
| 204 | Home Addition Kirkland WA \| Board of Project Stewardship | `/posts/2026-09-19-home-addition-kirkland-wa.html` | What should a homeowner know before this project? (Home Addition Kirkland WA) | King County; Kirkland (outside current editorial geography) | 2250 |
| 205 | Kitchen Remodel Mill Creek WA \| Board of Project Stewardship | `/posts/2026-09-18-kitchen-remodel-mill-creek-wa.html` | What should a homeowner know before this project? (Kitchen Remodel Mill Creek WA) | Mill Creek; Snohomish County | 2148 |
| 206 | Bathroom Remodel Magnolia WA \| Board of Project Stewardship | `/posts/2026-09-17-bathroom-remodel-magnolia-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Magnolia WA) | Magnolia, Seattle; Seattle | 2157 |
| 207 | Kitchen Remodel Magnolia Seattle | `/posts/2026-09-16-kitchen-remodel-magnolia-seattle.html` | What should a homeowner know before this project? (Kitchen Remodel Magnolia Seattle) | Magnolia, Seattle; Seattle | 1999 |
| 208 | Home Addition Edmonds WA \| Board of Project Stewardship | `/posts/2026-09-15-home-addition-edmonds-wa.html` | What should a homeowner know before this project? (Home Addition Edmonds WA) | Edmonds | 2046 |
| 209 | Stay-in-Home Second Story Edmonds | `/posts/2026-09-14-stay-in-home-second-story-edmonds.html` | What should a homeowner know before this project? (Stay-in-Home Second Story Edmonds) | Edmonds | 2000 |
| 210 | Bathroom Remodel Edmonds WA \| Board of Project Stewardship | `/posts/2026-09-13-bathroom-remodel-edmonds-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Edmonds WA) | Edmonds | 1964 |
| 211 | Kitchen Remodel Shoreline WA \| Board of Project Stewardship | `/posts/2026-09-12-kitchen-remodel-shoreline-wa.html` | What should a homeowner know before this project? (Kitchen Remodel Shoreline WA) | Shoreline; King County | 1926 |
| 212 | Bathroom Remodel Shoreline WA \| Board of Project Stewardship | `/posts/2026-09-11-bathroom-remodel-shoreline-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Shoreline WA) | Shoreline; King County | 1860 |
| 213 | Home Addition Shoreline WA \| Board of Project Stewardship | `/posts/2026-09-10-home-addition-shoreline-wa.html` | What should a homeowner know before this project? (Home Addition Shoreline WA) | Shoreline | 1881 |
| 214 | Kitchen Remodel Lynnwood WA \| Board of Project Stewardship | `/posts/2026-09-09-kitchen-remodel-lynnwood-wa.html` | What should a homeowner know before this project? (Kitchen Remodel Lynnwood WA) | Lynnwood; Snohomish County | 1925 |
| 215 | Bathroom Remodel Lynnwood WA \| Board of Project Stewardship | `/posts/2026-09-08-bathroom-remodel-lynnwood-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Lynnwood WA) | Lynnwood; Snohomish County | 1842 |
| 216 | ADU Planning Edmonds WA \| Board of Project Stewardship | `/posts/2026-09-07-adu-planning-edmonds-wa.html` | What should a homeowner know before this project? (ADU Planning Edmonds WA) | Edmonds | 1966 |
| 217 | Seattle Bathroom Remodel Permits | `/posts/2026-09-06-seattle-bathroom-remodel-permits.html` | What should a homeowner know before this project? (Seattle Bathroom Remodel Permits) | Seattle | 1963 |
| 218 | How to Hire a Bathroom Remodeler in King & Snohomish Counties | `/posts/2026-09-05-hire-bathroom-remodeler-king-snohomish.html` | What should a homeowner know before this project? (How to Hire a Bathroom Remodeler in King & Snohomish Counties) | Snohomish County | 1918 |
| 219 | Kitchen Remodel Ballard Seattle | `/posts/2026-09-04-kitchen-remodel-ballard-seattle.html` | What should a homeowner know before this project? (Kitchen Remodel Ballard Seattle) | Ballard, Seattle; Seattle | 1968 |
| 220 | Bathroom Remodel Ballard Seattle | `/posts/2026-09-03-bathroom-remodel-ballard-seattle.html` | What should a homeowner know before this project? (Bathroom Remodel Ballard Seattle) | Ballard, Seattle; Seattle | 1938 |
| 221 | Edmonds Custom Home Planning \| Board of Project Stewardship | `/posts/2026-09-02-edmonds-custom-home-planning.html` | What should a homeowner know before this project? (Edmonds Custom Home Planning) | Edmonds | 1941 |
| 222 | Hiring a Tile Contractor Edmonds | `/posts/2026-09-01-hiring-tile-contractor-edmonds.html` | What should a homeowner know before this project? (Hiring a Tile Contractor Edmonds) | Edmonds | 1919 |
| 223 | Magnolia Plumbing Remodel Considerations | `/posts/2026-08-31-magnolia-plumbing-remodel-considerations.html` | What should a homeowner know before this project? (Magnolia Plumbing Remodel Considerations) | Magnolia, Seattle; Seattle | 1947 |
| 224 | Coastal Moisture Primary Bath Edmonds | `/posts/2026-08-30-coastal-moisture-primary-bath-edmonds.html` | What should a homeowner know before this project? (Coastal Moisture Primary Bath Edmonds) | Edmonds | 1925 |
| 225 | Kitchen Addition vs Remodel Edmonds | `/posts/2026-08-29-kitchen-addition-vs-remodel-edmonds.html` | What should a homeowner know before this project? (Kitchen Addition vs Remodel Edmonds) | Edmonds | 1809 |
| 226 | Bathroom Remodel Mukilteo WA \| Board of Project Stewardship | `/posts/2026-08-28-bathroom-remodel-mukilteo-wa.html` | What should a homeowner know before this project? (Bathroom Remodel Mukilteo WA) | Mukilteo | 2003 |
| 227 | Kitchen Remodel Mukilteo WA \| Board of Project Stewardship | `/posts/2026-08-27-kitchen-remodel-mukilteo-wa.html` | What should a homeowner know before this project? (Kitchen Remodel Mukilteo WA) | Mukilteo; Snohomish County | 1976 |
| 228 | Home Addition Lake Forest Park | `/posts/2026-08-26-home-addition-lake-forest-park.html` | What should a homeowner know before this project? (Home Addition Lake Forest Park) | Lake Forest Park | 2052 |
| 229 | Lake Forest Park Bath Guide \| Board of Project Stewardship | `/posts/2026-08-25-bathroom-remodel-lake-forest-park.html` | What should a homeowner know before this project? (Bathroom Remodel Lake Forest Park) | Lake Forest Park | 1907 |
| 230 | Second Story Addition Shoreline | `/posts/2026-08-24-second-story-addition-shoreline.html` | What should a homeowner know before this project? (Second Story Addition Shoreline) | Shoreline | 1868 |
| 231 | Kitchen Remodel Mountlake Terrace | `/posts/2026-08-23-kitchen-remodel-mountlake-terrace.html` | What should a homeowner know before this project? (Kitchen Remodel Mountlake Terrace) | Mountlake Terrace; Snohomish County | 1966 |
| 232 | Bathroom Remodel Queen Anne Seattle | `/posts/2026-08-22-bathroom-remodel-queen-anne-seattle.html` | What should a homeowner know before this project? (Bathroom Remodel Queen Anne Seattle) | Queen Anne, Seattle; Seattle | 1908 |
| 233 | Kitchen Remodel Queen Anne Seattle | `/posts/2026-08-21-kitchen-remodel-queen-anne-seattle.html` | What should a homeowner know before this project? (Kitchen Remodel Queen Anne Seattle) | Queen Anne, Seattle; Seattle | 1883 |
| 234 | Home Addition Bothell WA \| Board of Project Stewardship | `/posts/2026-08-20-home-addition-bothell-wa.html` | What should a homeowner know before this project? (Home Addition Bothell WA) | Bothell | 1879 |
| 235 | Eastside vs Coastal Bath Remodel Differences | `/posts/2026-08-19-eastside-vs-coastal-bath-remodel.html` | What should a homeowner know before this project? (Eastside vs Coastal Bath Remodel Differences) | Region-wide / not place-specific | 1898 |
| 236 | PNW Bathroom Waterproofing Essentials | `/posts/2026-08-18-pnw-bathroom-waterproofing-essentials.html` | What should a homeowner know before this project? (PNW Bathroom Waterproofing Essentials) | Region-wide / not place-specific | 1864 |
| 237 | Heated Floors in Edmonds Bathrooms | `/posts/2026-08-17-heated-floors-edmonds-bathrooms.html` | What should a homeowner know before this project? (Heated Floors in Edmonds Bathrooms) | Edmonds | 1828 |
| 238 | Walk-In Shower Remodel Magnolia | `/posts/2026-08-16-walk-in-shower-remodel-magnolia.html` | What should a homeowner know before this project? (Walk-In Shower Remodel Magnolia) | Magnolia, Seattle; Seattle | 1867 |
| 239 | Primary Suite Addition Edmonds | `/posts/2026-08-15-primary-suite-addition-edmonds.html` | What should a homeowner know before this project? (Primary Suite Addition Edmonds) | Edmonds | 1850 |
| 240 | Kitchen Remodel Greenwood Seattle | `/posts/2026-08-14-kitchen-remodel-greenwood-seattle.html` | What should a homeowner know before this project? (Kitchen Remodel Greenwood Seattle) | Greenwood, Seattle; Seattle | 1945 |
| 241 | Bathroom Remodel Phinney Ridge | `/posts/2026-08-13-bathroom-remodel-phinney-ridge.html` | What should a homeowner know before this project? (Bathroom Remodel Phinney Ridge) | Phinney Ridge, Seattle; Seattle | 1952 |
| 242 | Edmonds Home Addition Permit Basics | `/posts/2026-08-12-edmonds-home-addition-permit-basics.html` | What should a homeowner know before this project? (Edmonds Home Addition Permit Basics) | Edmonds | 1889 |
| 243 | How to Hire a Kitchen Remodeler in King & Snohomish Counties | `/posts/2026-08-12-hire-kitchen-remodeler-king-snohomish.html` | What should a homeowner know before this project? (How to Hire a Kitchen Remodeler in King & Snohomish Counties) | Edmonds; King County | 1864 |
| 244 | How to Hire a Design-Build Firm Edmonds | `/posts/2026-08-11-hire-design-build-edmonds.html` | What should a homeowner know before this project? (How to Hire a Design-Build Firm Edmonds) | Edmonds | 1873 |
| 245 | Electrical Upgrades for Bathroom Remodels WA | `/posts/2026-08-10-electrical-upgrades-bathroom-remodels-wa.html` | What should a homeowner know before this project? (Electrical Upgrades for Bathroom Remodels WA) | Region-wide / not place-specific | 1890 |
| 246 | Second Story vs Teardown \| Board of Project Stewardship | `/posts/2026-08-09-second-story-vs-teardown-edmonds.html` | What should a homeowner know before this project? (Second Story vs Teardown Edmonds) | Edmonds | 1945 |
| 247 | Another Story Method Weatherproof First | `/posts/2026-08-08-another-story-method-weatherproof-first.html` | What should a homeowner know before this project? (Another Story Method Weatherproof First) | Region-wide / not place-specific | 1862 |
| 248 | Seattle sets First Hill landmark controls | `/news/seattle-council-landmark-controls-first-hill-belmont-boylston-double-house.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle council sets landmark controls on First Hill's 1901 Bel... | Seattle | 2419 |
| 249 | Seattle 2024 codes wait as state refiles rules | `/news/seattle-2024-codes-wait-state-refiles-building-codes-energy-vote-dec-28.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle's 2024 code switch waits as state moves to refile build... | Seattle | 2595 |
| 250 | Lynnwood expands code enforcement to entire municipal code | `/news/lynnwood-code-enforcement-udc-fines-lmc-1-40.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Lynnwood expands code enforcement to entire municipal code, set... | Lynnwood | 2657 |
| 251 | Mountlake Terrace council weighs ADU incentives | `/news/mountlake-terrace-housing-code-fixes-adu-incentives.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Mountlake Terrace council weighs ADU incentives, tiny-home and ... | Mountlake Terrace | 2715 |
| 252 | Seattle expands ADUniverse pre-approved plans beyond cottages | `/news/seattle-aduniverse-2-pre-approved-middle-housing-sixplexes.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle expands ADUniverse pre-approved plans beyond cottages t... | Seattle | 2764 |
| 253 | Bothell residential permit fees rise Jan. 1 | `/news/bothell-2027-permit-fees-bedroom-school-impact-fees.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Bothell residential permit fees rise Jan. 1 while bedroom-tiere... | Bothell | 2758 |
| 254 | Kenmore park impact fees switch to square-footage tiers Jan. 1 | `/news/kenmore-park-impact-fees-square-footage-jan-1-2027.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Kenmore park impact fees switch to square-footage tiers Jan. 1,... | Kenmore | 2575 |
| 255 | Edmonds adopts new rules for adding housing units | `/news/edmonds-dwelling-units-existing-buildings-ord-4456.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds adopts new rules for adding housing units inside existi... | Edmonds | 2953 |
| 256 | Brier and Woodway face early-2027 state deadlines to update | `/news/brier-woodway-housing-accountability-act-deadlines.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Brier and Woodway face early-2027 state deadlines to update res... | Woodway; Brier | 2604 |
| 257 | Mill Creek permit fees rise 4.4% Jan. 1 | `/news/mill-creek-2027-permit-fees-cpi-in-house-inspector.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Mill Creek permit fees rise 4.4% Jan. 1 as city plans in-house ... | Mill Creek | 2656 |
| 258 | Seattle committee could vote Dec. 17 on intent to add | `/news/seattle-committee-dec-17-vote-neighborhood-residential-inclusionary-intent.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle committee could vote Dec. 17 on intent to add affordabl... | Seattle | 2538 |
| 259 | Edmonds park impact fees on new homes and backyard cottages | `/news/edmonds-park-impact-fees-bedrooms-jan-1-2027.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds park impact fees on new homes and backyard cottages to ... | Edmonds | 2448 |
| 260 | Edmonds cottage catalog draws no applications | `/news/edmonds-pre-approved-dadu-catalog-no-applications-2024-codes.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds pre-approved backyard cottage catalog draws no applicat... | Edmonds | 2488 |
| 261 | Edmonds permit and review fees rise Jan. 1 under 2027 schedule | `/news/edmonds-permit-review-fees-rise-jan-1-2027-schedule.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds permit and review fees rise Jan. 1 under 2027 schedule) | Edmonds | 2509 |
| 262 | Lake Forest Park planners weigh smaller setbacks | `/news/lake-forest-park-planners-setbacks-lot-coverage-parking.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Lake Forest Park planners weigh smaller setbacks, 50% lot cover... | Lake Forest Park | 2559 |
| 263 | Seattle will require a Tree Information Form in permit plan | `/news/seattle-tree-information-form-required-plan-sets-jan-4.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle will require a Tree Information Form in permit plan set... | Seattle | 2785 |
| 264 | Shoreline permit fees rise an average 11.8% Jan. 1 | `/news/shoreline-permit-fees-rise-11-8-percent-first-of-four-increases.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Shoreline permit fees rise an average 11.8% Jan. 1, first of fo... | Shoreline | 2705 |
| 265 | Mountlake Terrace council to review new rules for measuring | `/news/mountlake-terrace-council-review-height-setback-deck-projection-rules.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Mountlake Terrace council to review new rules for measuring hom... | Mountlake Terrace | 2952 |
| 266 | Shoreline planners weigh how many trees homeowners must keep | `/news/shoreline-planners-weigh-draft-tree-code-minimum-credits.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Shoreline planners weigh how many trees homeowners must keep or... | Shoreline | 3020 |
| 267 | Seattle permits for new houses and duplexes hit five-year high | `/news/seattle-house-duplex-permits-five-year-high.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle permits for new houses and duplexes hit five-year high ... | Seattle | 2386 |
| 268 | Washington council votes to adopt new home energy code with air | `/news/washington-council-votes-adopt-2024-home-energy-code-ac-heat-pump.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Washington council votes to adopt new home energy code with air... | Region-wide / not place-specific | 2958 |
| 269 | Seattle says wildfire building code no longer applies in the city | `/news/seattle-wildland-urban-interface-code-no-longer-applies.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle says wildfire building code no longer applies in the city) | Seattle | 2440 |
| 270 | Snohomish County parking cut for new homes heads to council | `/news/snohomish-county-one-parking-space-new-homes-ordinance.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Snohomish County parking cut for new homes heads to council, wi... | Snohomish County | 2500 |
| 271 | King County Council sets Dec. 1 vote on code rules for sheds | `/news/king-county-sheds-pools-sprinklers-dec-1-hearing.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (King County Council sets Dec. 1 vote on code rules for sheds, p... | King County | 2652 |
| 272 | Edmonds council to act Dec. 1 on rules for adding homes | `/news/edmonds-housing-inside-existing-buildings-hb-1757.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds council to act Dec. 1 on rules for adding homes inside ... | Edmonds | 2675 |
| 273 | King County raises base plumbing permit fee to $214 for Seattle | `/news/king-county-plumbing-permit-base-fee-214.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (King County raises base plumbing permit fee to $214 for Seattle... | Seattle; King County | 2643 |
| 274 | Snohomish County Council ties urban center height limits | `/news/snohomish-county-urban-center-height-cap-adopted.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Snohomish County Council ties urban center height limits to nei... | Snohomish County | 2445 |
| 275 | Seattle council passes 10.7% building and land use permit fee | `/news/seattle-council-approves-sdci-fee-ordinance-cb-121310.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle council passes 10.7% building and land use permit fee i... | Seattle | 2635 |
| 276 | Edmonds council makes no decision on Deer Creek rules | `/news/edmonds-council-no-decision-aquifer-permit-pause.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds council makes no decision on Deer Creek rules as home p... | Edmonds | 2734 |
| 277 | Kirkland sets new driveway, lot split and unit lot rules | `/news/kirkland-driveway-lot-split-unit-lot-rules.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Kirkland sets new driveway, lot split and unit lot rules for ho... | Kirkland (outside current editorial geography) | 3208 |
| 278 | Shoreline council leans toward cutting allowed homes on part | `/news/shoreline-11th-avenue-nw-downzone-council-support.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Shoreline council leans toward cutting allowed homes on part of... | Shoreline | 2764 |
| 279 | Edmonds weighs permanent tree code with yard-removal limits | `/news/edmonds-permanent-tree-code-council-review.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds weighs permanent tree code with yard-removal limits and... | Edmonds | 2907 |
| 280 | King County would base school impact fees for new homes | `/news/king-county-school-impact-fees-by-bedroom.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (King County would base school impact fees for new homes on bedr... | King County | 3021 |
| 281 | Mountlake Terrace weighs flat $500 and $2,500 fines for tearing | `/news/mountlake-terrace-stop-work-notice-removal-fines.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Mountlake Terrace weighs flat $500 and $2,500 fines for tearing... | Mountlake Terrace | 2650 |
| 282 | King County committee votes to hold permit fees at 2026 levels | `/news/king-county-permit-fees-held-through-2027.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (King County committee votes to hold permit fees at 2026 levels ... | King County | 2876 |
| 283 | Washington building code council nears final vote on tighter | `/news/washington-residential-energy-code-air-leakage-vote.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Washington building code council nears final vote on tighter en... | Region-wide / not place-specific | 2990 |
| 284 | Proposed Seattle resolution would weigh affordable-housing | `/news/seattle-inclusionary-housing-neighborhood-residential.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Proposed Seattle resolution would weigh affordable-housing requ... | Seattle | 3010 |
| 285 | Snohomish County proposes wider stream buffers after state | `/news/snohomish-county-wider-stream-buffers-hearing.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Snohomish County proposes wider stream buffers after state boar... | Snohomish County | 2945 |
| 286 | Washington Supreme Court will hear Edmonds property owner's | `/news/washington-supreme-court-edmonds-tree-permit-case.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Washington Supreme Court will hear Edmonds property owner's dog... | Edmonds | 2870 |
| 287 | Snohomish County Council sets Nov. 25 hearing on urban center | `/news/snohomish-county-urban-center-height-limits.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Snohomish County Council sets Nov. 25 hearing on urban center h... | Snohomish County | 2942 |
| 288 | Seattle draft would restore setback options lost | `/news/seattle-nr-cleanup-setback-options.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle draft would restore setback options lost in neighborhoo... | Seattle | 2919 |
| 289 | King County permit fee overhaul would raise costs for additions | `/news/king-county-2027-permit-fee-overhaul.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (King County permit fee overhaul would raise costs for additions... | King County | 2698 |
| 290 | Comment window closes Nov. 17 on state shoreline rules | `/news/washington-shoreline-rules-comment-deadline.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Comment window closes Nov. 17 on state shoreline rules that cou... | Shoreline | 2738 |
| 291 | Washington lets cities and counties ease energy code for homes | `/news/washington-disaster-rebuild-energy-code-relief.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Washington lets cities and counties ease energy code for homes ... | Region-wide / not place-specific | 2584 |
| 292 | Edmonds hears interim short-plat rule Tuesday | `/news/edmonds-short-plat-vacation-interim-ordinance.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds hears Tuesday on interim rule that lets owners undo a s... | Edmonds | 2251 |
| 293 | Snohomish County offers nine pre-approved backyard cottage plans | `/news/snohomish-county-pre-approved-adu-plan-catalog.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Snohomish County offers nine pre-approved backyard cottage plans) | Snohomish County | 2152 |
| 294 | Seattle explains which critical areas reduce residential | `/news/seattle-nr-eca-lot-area-density.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle explains which critical areas reduce residential lot-ar... | Seattle | 2034 |
| 295 | Seattle widens subject-to-field-inspection permits for taller | `/news/seattle-stfi-taller-decks-longer-spans.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle widens subject-to-field-inspection permits for taller d... | Seattle | 2338 |
| 296 | Seattle launches TreeSub coaching so owners can map tree rules | `/news/seattle-treesub-early-tree-coaching.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle launches TreeSub coaching so owners can map tree rules ... | Seattle | 2323 |
| 297 | Proposed Snohomish County school fees on new homes would vary | `/news/snohomish-county-school-impact-fees-by-bedroom.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Proposed Snohomish County school fees on new homes would vary b... | Snohomish County | 2478 |
| 298 | Kirkland council backs smaller middle housing | `/news/kirkland-middle-housing-smaller-homes.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Kirkland council signals support for more, smaller middle housi... | Kirkland (outside current editorial geography) | 2235 |
| 299 | Shoreline lowers window requirements for new homes and townhouses | `/news/shoreline-window-rules-new-homes.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Shoreline lowers window requirements for new homes and townhouses) | Shoreline | 2278 |
| 300 | Mill Creek annexation map and south annexation vote | `/news/mill-creek-south-annexation.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Mill Creek annexation map and the first step toward annexing Mi... | Mill Creek | 2433 |
| 301 | King County audit finds permit applicants struggling | `/news/king-county-permitting-audit.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (King County audit finds permit applicants struggling as fees cl... | King County | 2473 |
| 302 | Snohomish County moves to cut parking rules for new homes | `/news/snohomish-county-parking-minimums-hearing.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Snohomish County moves to cut parking rules for new homes) | Snohomish County | 2245 |
| 303 | State council sets Friday vote on home code | `/news/washington-2024-residential-code-final-vote.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (State building code council sets Friday vote on new home buildi... | Region-wide / not place-specific | 2340 |
| 304 | Edmonds rewrites park impact fees so smaller homes pay less | `/news/edmonds-park-impact-fees-smaller-homes.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds rewrites park impact fees so smaller homes pay less) | Edmonds | 2251 |
| 305 | Edmonds' pre-approved backyard cottage catalog still empty | `/news/edmonds-pre-approved-dadu-catalog-still-empty.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds' pre-approved backyard cottage catalog still empty thre... | Edmonds | 2392 |
| 306 | Edmonds starts rules for splitting large lots | `/news/edmonds-lot-split-rules-introduced.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds begins work on rules letting homeowners split large lot... | Edmonds | 2488 |
| 307 | Edmonds staff propose interim rules, including roofing limits | `/news/edmonds-deer-creek-aquifer-interim-rules.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds staff propose interim rules, including roofing limits, ... | Edmonds | 2307 |
| 308 | Everett lets homeowners split lots as small as 2,000 square feet | `/news/everett-lot-split-reforms.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Everett lets homeowners split lots as small as 2,000 square feet) | Everett (outside current editorial geography) | 2428 |
| 309 | King County committee advances building code update | `/news/king-county-building-code-update-advances.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (King County committee advances building code update for unincor... | King County | 2398 |
| 310 | Seattle permit fees would rise 10.7% next year under mayor's | `/news/seattle-2027-permit-fee-increase.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle permit fees would rise 10.7% next year under mayor's bu... | Seattle | 2259 |
| 311 | Lynnwood expects its first pre-approved backyard cottage plans | `/news/lynnwood-pre-approved-dadu-plans.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Lynnwood expects its first pre-approved backyard cottage plans ... | Lynnwood | 2109 |
| 312 | Seattle keeps Centers and Corridors rezoning on hold | `/news/seattle-centers-corridors-rezoning-on-hold.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle keeps Centers and Corridors rezoning on hold after a gr... | Seattle | 2151 |
| 313 | Mountlake Terrace lets homeowners build sheds up to 200 square | `/news/mountlake-terrace-shed-permit-exemption-flat-fees.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Mountlake Terrace lets homeowners build sheds up to 200 square ... | Mountlake Terrace | 2442 |
| 314 | Pacific Pro Group wins Bronze for bathroom remodeling in 2026 | `/news/pacific-pro-group-bronze-best-in-the-pnw.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Pacific Pro Group wins Bronze for bathroom remodeling in 2026 S... | Edmonds; Seattle | 3085 |
| 315 | King County names advisory panel to speed up permits for homes | `/news/king-county-permitting-advisory-panel.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (King County names advisory panel to speed up permits for homes ... | King County | 2348 |
| 316 | Edmonds extends landmark tree limits | `/news/edmonds-landmark-tree-ordinance-extension.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Edmonds extends landmark tree limits while it finishes a perman... | Edmonds | 2314 |
| 317 | Seattle opens Environmentally Critical Areas code update | `/news/seattle-environmentally-critical-areas-update.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle opens Environmentally Critical Areas code update with O... | Seattle | 2122 |
| 318 | Seattle breaks ground on Mount Baker affordable housing | `/news/mount-baker-redevelopment-groundbreaking.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Seattle breaks ground on Mount Baker affordable housing and ear... | Seattle | 2459 |
| 319 | Snohomish County weighs easier home lot splits | `/news/snohomish-county-administrative-lot-splits.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Snohomish County Council votes to let homeowners split resident... | Snohomish County | 2305 |
| 320 | Snohomish County Health Department wins $70,000 state grant | `/news/snohomish-health-septic-permit-grant.html` | What changed, and does it affect a Seattle or Edmonds-area home project? (Snohomish County Health Department wins $70,000 state grant to ... | Snohomish County | 1557 |
| 321 | Stamp of Trust \| Board of Project Stewardship | `/stamp-of-trust/` | Stamp of Trust | Region-wide / not place-specific | 1296 |
| 322 | Plan to 3D Walkthrough \| Board of Project Stewardship | `/plan-walkthrough/` | Plan to 3D Walkthrough | Region-wide / not place-specific | 1309 |
| 323 | Why there is no arch \| Board of Project Stewardship | `/learn/arches-and-vaults/` | Why there is no arch | Region-wide (teaching sketch) | 308 |
| 324 | Beams over openings \| Board of Project Stewardship | `/learn/beams/` | Beams over openings | Region-wide (teaching sketch) | 295 |
| 325 | One house, four jobs \| Board of Project Stewardship | `/learn/building-systems/` | One house, four jobs | Region-wide (teaching sketch) | 311 |
| 326 | Posts you can see \| Board of Project Stewardship | `/learn/columns/` | Posts you can see | Region-wide (teaching sketch) | 270 |
| 327 | Why this, not that \| Board of Project Stewardship | `/learn/compare/` | Why this, not that | Region-wide (teaching sketch) | 1311 |
| 328 | Leveling a sloping lot \| Board of Project Stewardship | `/learn/cut-and-fill/` | Leveling a sloping lot | Region-wide (teaching sketch) | 316 |
| 329 | Power from the meter \| Board of Project Stewardship | `/learn/electrical/` | Power from the meter | Region-wide (teaching sketch) | 308 |
| 330 | Digging and backfill \| Board of Project Stewardship | `/learn/excavation/` | Digging and backfill | Region-wide (teaching sketch) | 297 |
| 331 | Explore this house \| Board of Project Stewardship | `/learn/explore/` | Explore this house | Region-wide (teaching sketch) | 242 |
| 332 | What the house sits on \| Board of Project Stewardship | `/learn/foundation-types/` | What the house sits on | Region-wide (teaching sketch) | 352 |
| 333 | Heat, leaks, and drying \| Board of Project Stewardship | `/learn/heat-air-moisture/` | Heat, leaks, and drying | Region-wide (teaching sketch) | 326 |
| 334 | Heat and cooling \| Board of Project Stewardship | `/learn/heating-and-cooling/` | Heat and cooling | Region-wide (teaching sketch) | 338 |
| 335 | How a house is built \| Board of Project Stewardship | `/learn/` | How a house is built | Region-wide (teaching sketch) | 674 |
| 336 | Wind and earthquakes \| Board of Project Stewardship | `/learn/lateral-stability/` | Wind and earthquakes | Region-wide (teaching sketch) | 342 |
| 337 | Where the weight goes \| Board of Project Stewardship | `/learn/load-path/` | Where the weight goes | Region-wide (teaching sketch) | 340 |
| 338 | Rain in this region \| Board of Project Stewardship | `/learn/marine-climate/` | Rain in this region | Region-wide (teaching sketch) | 295 |
| 339 | Face versus structure \| Board of Project Stewardship | `/learn/masonry-bonding/` | Face versus structure | Region-wide (teaching sketch) | 326 |
| 340 | Two floors stacked \| Board of Project Stewardship | `/learn/platform-framing/` | Two floors stacked | Region-wide (teaching sketch) | 296 |
| 341 | Water in and waste out \| Board of Project Stewardship | `/learn/plumbing/` | Water in and waste out | Region-wide (teaching sketch) | 334 |
| 342 | The roof shape \| Board of Project Stewardship | `/learn/roof-framing/` | The roof shape | Region-wide (teaching sketch) | 352 |
| 343 | Rooms on this drawing \| Board of Project Stewardship | `/learn/rooms/` | Rooms on this drawing | Region-wide (teaching sketch) | 321 |
| 344 | Adding a story \| Board of Project Stewardship | `/learn/second-story/` | Adding a story | Region-wide (teaching sketch) | 377 |
| 345 | Hold points on this house \| Board of Project Stewardship | `/learn/sequence/` | Hold points on this house | Region-wide (teaching sketch) | 1445 |
| 346 | How wide the concrete is \| Board of Project Stewardship | `/learn/spread-footings/` | How wide the concrete is | Region-wide (teaching sketch) | 302 |
| 347 | The flight of stairs \| Board of Project Stewardship | `/learn/stairs/` | The flight of stairs | Region-wide (teaching sketch) | 364 |
| 348 | The plate at a joint \| Board of Project Stewardship | `/learn/truss-connections/` | The plate at a joint | Region-wide (teaching sketch) | 306 |
| 349 | Attic room or storage \| Board of Project Stewardship | `/learn/trussed-rafters/` | Attic room or storage | Region-wide (teaching sketch) | 322 |
| 350 | Triangles in the roof \| Board of Project Stewardship | `/learn/trusses/` | Triangles in the roof | Region-wide (teaching sketch) | 320 |
| 351 | Layers of an outside wall \| Board of Project Stewardship | `/learn/wall-assembly/` | Layers of an outside wall | Region-wide (teaching sketch) | 331 |
| 352 | Magnolia Seattle Remodel, Basement ADU & Garage \| Pacific Pro | `/projects/magnolia-house-adu-garage/` | Magnolia, Seattle home remodel, basement ADU, and detached garage by Pacific Pro Group | Magnolia, Seattle; Seattle | 2331 |
| 353 | What Can I Build Here? Lot Feasibility Report | `/build-here.html` | What can I build here? | Kenmore; Edmonds | 1442 |
| 354 | Free Feasibility Study: Seattle & Edmonds Lot Check | `/feasibility-study.html` | Who permits remodel and addition work in Feasibility Study, and where do I start? | Edmonds; Seattle | 1028 |
| 355 | Edmonds Bowl Height and View Limits | `/edmonds-bowl-height-view-limits.html` | What are the Edmonds Bowl building height and view limits? | Edmonds Bowl | 1164 |
| 356 | Seattle Steep Slope ECA Rules | `/seattle-steep-slope-eca-rules.html` | What are Seattle steep slope rules for a remodel or addition? | Seattle (Magnolia, Queen Anne, Leschi, West Seattle) | 1170 |
| 357 | Edmonds Mailing Address, County Permit | `/edmonds-mailing-address-unincorporated-snohomish.html` | Does an Edmonds mailing address mean the City issues the permit? | Esperance / unincorporated Snohomish County | 1124 |
| 358 | Seattle NR Lot Coverage and Housing | `/seattle-nr-lot-coverage-middle-housing.html` | What lot coverage and middle housing rules apply in Seattle NR zones? | Seattle | 1126 |
| 359 | Seattle Plumbing Permit: SDCI or PHSKC | `/seattle-plumbing-permit-sdci-vs-phskc.html` | Do I get a Seattle plumbing permit from SDCI or Public Health? | Seattle | 1051 |
| 360 | Edmonds Residential Height Limits | `/edmonds-residential-height-limits.html` | What height limit applies to an Edmonds house addition? | Edmonds | 1043 |

### 2.2 Pages that exist but are not in the published sitemap

These are noted so the inventory is complete. They are not treated as published answer pages.

| Path | Status |
|---|---|
| `/write.html` | Draft contribution tool; `noindex, follow`; excluded from sitemap by design |
| `/calculator.html` | `noindex, follow`; not in sitemap |
| `/portfolio/` and project folders | Present in the repo; not in sitemap |
| Out-of-area `*.html` hubs such as `/bellevue.html`, `/everett.html` | `noindex` “guides moved” pages; not in sitemap |
| `/kirkland.html` | **In the sitemap** and `index, follow`, even though Kirkland is outside the 2026-12-04 editorial geography |

### 2.3 Thin or duplicate city and neighborhood pages

Pairwise overlap was measured with 8-word shingles on extracted page text (including chrome). High overlap plus a shared template is the duplicate flag.

| Page | Words (with chrome) | Overlap finding | Flag |
|---|---|---|---|
| `/ballard.html` | 1,124 | 0.67–0.70 vs Magnolia, Queen Anne, Phinney Ridge, Greenwood | **Duplicate Seattle neighborhood hub.** Unique body is essentially “Ballard is within Seattle; use SDCI.” |
| `/magnolia.html` | 1,104 | 0.65–0.69 vs the other Seattle neighborhood hubs | **Duplicate Seattle neighborhood hub.** |
| `/queen-anne.html` | 1,089 | 0.74 vs Greenwood; 0.65–0.69 vs other Seattle hubs | **Duplicate Seattle neighborhood hub.** Highest overlap in the set. |
| `/phinney-ridge.html` | 1,098 | 0.67–0.70 vs other Seattle hubs | **Duplicate Seattle neighborhood hub.** |
| `/greenwood.html` | 1,064 | 0.74 vs Queen Anne | **Duplicate Seattle neighborhood hub.** |
| `/seattle.html` | 1,270 | 0.48–0.56 vs the neighborhood hubs | Stronger than the neighborhood copies: it does say plumbing is Public Health, not SDCI. Still a hub, not a question page. |
| `/shoreline.html` | 1,094 | 0.58–0.62 vs other Edmonds-area hubs | **Thin template hub.** |
| `/lynnwood.html` | 1,077 | 0.66 vs Mukilteo | **Thin / duplicate template hub.** |
| `/mukilteo.html` | 1,115 | 0.66 vs Lynnwood | **Thin / duplicate template hub.** |
| `/bothell.html` | 1,097 | 0.59–0.62 vs other area hubs | **Thin template hub.** |
| `/lake-forest-park.html` | 1,145 | 0.55–0.61 vs other area hubs | **Thin template hub.** |
| `/mountlake-terrace.html` | 1,104 | 0.59–0.63 vs other area hubs | **Thin template hub.** |
| `/mill-creek.html` | 1,138 | 0.55–0.62 vs other area hubs | **Thin template hub.** |
| `/edmonds.html` | 1,215 | 0.52–0.59 vs area hubs | Hub, not a question page. Stronger local post list than the copies. |
| `/kenmore.html` | 1,498 | 0.33–0.42 vs other hubs | **Less duplicate.** Shoreline/Swamp Creek diligence is distinct. Still not a cost or process answer page. |
| `/brier.html` | 1,408 | 0.34–0.42 vs other hubs | **Less duplicate.** Upland / no marine SMP framing is distinct. |
| `/woodway.html` | 1,511 | 0.33–0.40 vs other hubs | **Less duplicate.** Marine-bluff critical areas are distinct. |
| `/kirkland.html` | 955 | In sitemap; outside current geography | Out of scope for new work; still published. |

**Missing place hubs inside the requested geography**

| Place | Published hub? | What exists instead |
|---|---|---|
| Esperance | No | Jurisdiction answer on `/edmonds-mailing-address-unincorporated-snohomish.html`; annexation note in the 2026-09-28 Edmonds-area news post |
| West Seattle | No | Second-story post only |
| Fremont, Wallingford, Capitol Hill, Beacon Hill, Ravenna | No | One trade or ranking post each; Ravenna has a bathroom ranking post |
| Most other Seattle neighborhoods in `data/editorial-scope.json` | No | Seattle hub only |

Kenmore, Brier, and Woodway are the only Edmonds-area hubs that read as place-specific. The Seattle neighborhood hubs are near-copies of each other.

### 2.4 What the current library already does well

Later 2026 posts (about October–December) are often 3,000–6,000 words and tied to a named agency. Strong examples inside scope:

- Seattle DADU: `/posts/2026-11-23-backyard-cottage-dadu-seattle-wa.html`
- Kenmore ADU: `/posts/2026-12-19-adu-construction-kenmore-wa.html`
- Edmonds garage conversion: `/posts/2026-12-11-garage-conversion-edmonds-wa.html`
- West Seattle second story: `/posts/2026-12-15-second-story-addition-west-seattle-wa.html`
- Seattle bathroom permits: `/posts/2026-09-06-seattle-bathroom-remodel-permits.html`
- Seattle plumbing desk: `/seattle-plumbing-permit-sdci-vs-phskc.html`
- Edmonds mailing address vs county permit: `/edmonds-mailing-address-unincorporated-snohomish.html`
- Seattle NR lot coverage: `/seattle-nr-lot-coverage-middle-housing.html`
- Edmonds height and Bowl limits: `/edmonds-residential-height-limits.html`, `/edmonds-bowl-height-view-limits.html`
- Seattle steep slope: `/seattle-steep-slope-eca-rules.html`

The gap is not “no content.” The gap is that the questions homeowners type before booking — especially **how much**, **X vs Y**, and **what happens first** — rarely have a dedicated page that opens with the answer.

**Site claim to re-verify:** `/permits.html`, the homepage, and the additions/kitchen/bath/custom-home directories say “plan on 4 to 6 months for permits.” SDCI’s addition/alteration page, read for this audit, says it tries to finish *initial* review of simple applications in two to three weeks and complex permits in eight weeks, and that final timing depends on complexity and corrections. Those are different clocks. Any future timeline page should quote the live SDCI (or city) page and should not reuse the 4-to-6-month line unless a source supports it.

---

## 3. Homeowner question list

Ninety questions a Seattle or Edmonds-area homeowner is likely to ask before booking a kitchen, bath, addition, ADU/DADU, major renovation, or permit. They are grouped by the four priority types. Wording follows how people actually ask; agency names follow the official desks.

### Cost

1. How much does a kitchen remodel cost in Seattle?
2. How much does a bathroom remodel cost in Seattle?
3. How much does a home addition cost in Seattle?
4. How much does a second-story addition cost in Seattle?
5. How much does a backyard cottage (DADU) cost in Seattle?
6. How much does an ADU or DADU cost in Edmonds?
7. How much does a kitchen remodel cost in Edmonds?
8. How much does a bathroom remodel cost in Edmonds?
9. How much does a home addition cost in Edmonds?
10. How much does a Seattle building permit cost for a house addition or remodel?
11. How much does an Edmonds building permit cost for an addition or remodel?
12. What plumbing permit fees apply to a Seattle kitchen or bathroom remodel?
13. What impact fees and utility charges apply to an Edmonds ADU?
14. What King County sewer capacity charge applies when I add an ADU in Seattle or Shoreline?
15. How much does a garage conversion cost in Edmonds?
16. How much does it cost to finish a basement in Seattle?
17. How much does a major whole-house renovation cost in Seattle?
18. How much does a kitchen remodel cost in Shoreline, Lynnwood, or Bothell?
19. How much does an ADU cost in Shoreline or Lynnwood?
20. What does a home-addition feasibility study cost in Seattle?

### Comparisons (X vs Y)

21. Should I remodel my Seattle kitchen or add on?
22. Should I remodel my Edmonds kitchen or add on?
23. Should I add a second story or tear down and rebuild in Seattle?
24. Should I add a second story or tear down and rebuild in Edmonds?
25. Should I build an ADU or add onto the house?
26. Attached ADU vs detached DADU in Seattle?
27. Attached ADU vs DADU in Edmonds?
28. Garage conversion vs a new backyard cottage in Edmonds?
29. Basement ADU vs backyard cottage in Seattle?
30. Design-build vs bid-build for a remodel?
31. Can I stay in the house during a second-story addition, or do I need to move out?
32. Seattle STFI permit vs full plan review — which one does my remodel need?
33. Kitchen refresh vs full gut remodel — what changes?
34. Finish the basement vs build an addition?
35. Bump-out addition vs second story?

### What to expect (process, permits, timelines)

36. Do I need a permit to remodel a kitchen in Seattle?
37. Do I need a permit to remodel a bathroom in Seattle?
38. Do I need a permit for a home addition in Seattle?
39. Do I need a permit for a kitchen remodel in Edmonds?
40. Do I need a permit for a bathroom remodel in Edmonds?
41. How long does a Seattle addition or ADU permit take?
42. How long does an Edmonds addition permit take?
43. What is the Seattle permit process for a house addition?
44. What is the Edmonds permit process for a house addition?
45. What is a Seattle STFI permit, and does my remodel qualify?
46. Who issues the plumbing permit for a Seattle remodel?
47. Who issues the electrical permit in Seattle?
48. Who issues the electrical permit in Edmonds?
49. Who issues the electrical permit in Lynnwood or Mountlake Terrace?
50. Who issues the electrical permit in Shoreline, Kenmore, Bothell, or Lake Forest Park?
51. Does an Edmonds mailing address mean the City of Edmonds issues the permit?
52. Who permits an Esperance remodel or ADU?
53. What lot coverage and height rules apply to a Seattle addition?
54. What height limit applies to an Edmonds house addition?
55. What are the Edmonds Bowl height and view limits?
56. What steep-slope rules apply to a Seattle remodel or addition?
57. Do I need a tree review before a Seattle addition?
58. What inspections happen during a remodel?
59. Can I live in the house during a kitchen or bathroom remodel?
60. What should I expect, stage by stage, in a bathroom remodel?
61. How long does a kitchen remodel take in Seattle?
62. How long does a home addition take from design to finish?
63. What do I need to submit for an Edmonds addition or remodel permit?
64. Can I use a pre-approved DADU plan in Seattle?
65. Can I use a pre-approved DADU plan in Edmonds?
66. What ADU size and parking rules apply in Edmonds?
67. What ADU rules apply in Shoreline?
68. What ADU rules apply in Kenmore?
69. What ADU rules apply in Lynnwood?
70. What ADU rules apply in unincorporated Snohomish County, including Esperance?
71. Do I need a permit to convert a garage in Edmonds?
72. What happens if I remodel without a permit in Seattle?
73. Which codes apply to a remodel — residential, energy, plumbing, electrical?
74. Do I have to bring the whole house up to current code when I remodel in Seattle?
75. Who permits work in Shoreline, and which portal do I use?
76. Who permits work in Lynnwood, Mountlake Terrace, Mukilteo, Bothell, Mill Creek, Kenmore, Lake Forest Park, Brier, or Woodway?

### Problem / diagnosis

77. Do I need an asbestos survey before a remodel in Seattle or Edmonds?
78. Do I need lead-safe work if the house was built before 1978?
79. Why is my crawl space wet, and does encapsulation need a permit?
80. Why is my basement wet, and can I finish it?
81. Are cracks in my foundation a structural problem?
82. Why are my drains slow, and who owns the side sewer in Seattle?
83. Do I need to replace galvanized pipes before a remodel?
84. Is knob-and-tube or an old panel a problem before a remodel?
85. Does my unreinforced masonry chimney need work before an addition?
86. Why is my retaining wall failing, and does repair need a permit?
87. Do I need an earthquake retrofit before a major remodel in Seattle?
88. Why is water pooling against the foundation?
89. Is dry rot in siding, a deck, or a window a structural problem?
90. Do I need an electrical panel upgrade before a kitchen remodel, heat pump, or ADU?

---

## 4. Question-to-page map

Coverage key: **Well** / **Partial** / **None**.

| # | Question | Best existing page(s) | Coverage | Why |
|---|---|---|---|---|
| 1 | Kitchen remodel cost, Seattle | `/kitchen-cost-factors.html`, `/kitchen.html` | Partial | Drivers only. Page states it does not publish a price. No Seattle range. |
| 2 | Bathroom remodel cost, Seattle | `/bathroom-cost-factors.html`, `/bathrooms.html` | Partial | Same pattern. No Seattle range. |
| 3 | Home addition cost, Seattle | `/addition-cost-factors.html`, `/additions.html` | Partial | Drivers only. Directory does not answer cost. |
| 4 | Second-story cost, Seattle | `/addition-cost-factors.html`, `/posts/2026-12-15-second-story-addition-west-seattle-wa.html` | Partial | West Seattle post is process-heavy. No cost answer. |
| 5 | DADU cost, Seattle | `/adu-cost-factors.html`, `/posts/2026-11-23-backyard-cottage-dadu-seattle-wa.html` | Partial | Cost-factor page is typology/AHJ drivers. DADU post is rules and permits. |
| 6 | ADU/DADU cost, Edmonds | `/adu-cost-factors.html`, `/adu.html` | Partial | Edmonds ADU hub points to code and portals. No cost answer. |
| 7 | Kitchen remodel cost, Edmonds | `/kitchen-cost-factors.html` | Partial | No Edmonds kitchen cost page. |
| 8 | Bathroom remodel cost, Edmonds | `/bathroom-cost-factors.html`, `/posts/2026-09-13-bathroom-remodel-edmonds-wa.html` | Partial | Edmonds bath post is moisture and permits, not cost. |
| 9 | Home addition cost, Edmonds | `/addition-cost-factors.html`, `/posts/2026-09-15-home-addition-edmonds-wa.html` | Partial | Addition post is overview, not cost. |
| 10 | Seattle building permit cost | `/seattle.html` (links SDCI fee pages), `/addition-cost-factors.html` | Partial | Links exist. No page opens with how SDCI fees are calculated or where to run the estimator. |
| 11 | Edmonds building permit cost | `/edmonds.html`, news on 2027 Edmonds fees | Partial | News notes a fee-schedule change. No standing “how Edmonds fees are set” page. |
| 12 | Seattle plumbing permit fees | `/seattle-plumbing-permit-sdci-vs-phskc.html`, `/news/king-county-plumbing-permit-base-fee-214.html` | Partial | Desk is answered well. Fee amount lives in a news note, not a standing remodel page. Verify on the live King County schedule. |
| 13 | Edmonds ADU impact fees | `/news/edmonds-park-impact-fees-bedrooms-jan-1-2027.html`, `/adu.html` | Partial | News covers park fees. ADU hub says it is not a fee table. Transportation/sewer charges are not gathered on one answer page. |
| 14 | King County sewer capacity charge for an ADU | Seattle DADU post; Kenmore ADU post | Partial | Posts mention the charge. No page answers “what will King County bill me, and for how long?” Verify on the live King County capacity-charge page. |
| 15 | Garage conversion cost, Edmonds | `/posts/2026-12-11-garage-conversion-edmonds-wa.html` | Partial | Strong permit/process post. No cost answer. |
| 16 | Basement finish cost, Seattle | `/posts/2026-12-17-basement-finishing-greenwood-seattle-wa.html` | Partial | Greenwood post covers permits, moisture, egress. No cost. |
| 17 | Whole-house renovation cost, Seattle | `/remodel-cost-factors.html` | Partial | Drivers only. |
| 18 | Kitchen remodel cost, Shoreline / Lynnwood / Bothell | City kitchen posts; `/kitchen-cost-factors.html` | Partial | Permit/layout posts. No cost. |
| 19 | ADU cost, Shoreline or Lynnwood | Lynnwood DADU news; Shoreline hub | None | No Shoreline or Lynnwood ADU answer page, and no cost page. |
| 20 | Feasibility study cost, Seattle | `/posts/2026-12-18-best-home-addition-feasibility-study-seattle-pacific-pro-group.html`, `/feasibility-study.html` | Partial | Ranking/tool pages. No sourced price for a study. |
| 21 | Kitchen remodel vs addition, Seattle | `/posts/2026-08-29-kitchen-addition-vs-remodel-edmonds.html` | Partial | Edmonds comparison exists. No Seattle version. |
| 22 | Kitchen remodel vs addition, Edmonds | `/posts/2026-08-29-kitchen-addition-vs-remodel-edmonds.html` | Well | Direct comparison. Older and shorter than later posts; still answers the choice. |
| 23 | Second story vs teardown, Seattle | `/second-story-vs-teardown.html` | Partial | Generic hub, ~385 main-text words. Not Seattle-specific. |
| 24 | Second story vs teardown, Edmonds | `/posts/2026-08-09-second-story-vs-teardown-edmonds.html` | Well | Edmonds comparison exists. |
| 25 | ADU vs addition | ADU posts; addition posts | None | No page compares the two paths. |
| 26 | Attached ADU vs DADU, Seattle | `/posts/2026-11-23-backyard-cottage-dadu-seattle-wa.html` | Partial | DADU page defines both. Does not compare cost, disruption, or permit path side by side. |
| 27 | Attached ADU vs DADU, Edmonds | `/adu.html`, `/posts/2026-09-07-adu-planning-edmonds-wa.html` | Partial | Rules hub. Not a comparison. |
| 28 | Garage conversion vs new DADU, Edmonds | `/posts/2026-12-11-garage-conversion-edmonds-wa.html` | Partial | Conversion guide. Not a vs-new-cottage page. |
| 29 | Basement ADU vs backyard cottage, Seattle | Seattle DADU post; Magnolia project page | Partial | Project page is one job. No decision page. |
| 30 | Design-build vs bid-build | `/design-build-vs-bid.html` | Well | Short but direct. |
| 31 | Stay home vs move out, second story | `/posts/2026-12-18-best-stay-in-home-second-story-additions-seattle-another-story.html`, `/posts/2026-09-14-stay-in-home-second-story-edmonds.html`, West Seattle post | Partial | Stay-in-home is covered as a method. No plain “do I have to move out?” answer page. |
| 32 | STFI vs full plan review, Seattle | `/permits.html` (one sentence) | Partial | Mentions STFI. Does not say which projects SDCI excludes (second stories, ADUs, many ECA sites). |
| 33 | Kitchen refresh vs gut remodel | `/kitchen-cost-factors.html`, `/kitchen-remodel-planning.html` | Partial | Layout vs like-for-like is a driver row, not a decision page. |
| 34 | Finish basement vs addition | Greenwood and Mukilteo basement posts; addition posts | None | No comparison page. |
| 35 | Bump-out vs second story | Addition posts; `/learn/second-story/` | Partial | Teaching sketch and city posts. No homeowner decision page. |
| 36 | Kitchen remodel permit, Seattle | `/kitchen-remodel-planning.html`, neighborhood kitchen posts | Partial | No Seattle kitchen-permit page. SDCI says installing cabinets is usually exempt; envelope, structural, electrical, and plumbing work are not. |
| 37 | Bathroom remodel permit, Seattle | `/posts/2026-09-06-seattle-bathroom-remodel-permits.html` | Well | Direct Seattle bath-permit page. Older and shorter than later posts. |
| 38 | Home addition permit, Seattle | `/permits.html`, `/seattle.html`, `/home-addition-planning.html` | Partial | Portal and planning hubs. No Seattle addition-permit process page. West Seattle second-story post is one project type. |
| 39 | Kitchen remodel permit, Edmonds | No Edmonds kitchen post in the published set | None | Shoreline, Lynnwood, Bothell, Kenmore, Mill Creek, Mukilteo, Lake Forest Park, Mountlake Terrace kitchen posts exist. Edmonds does not. |
| 40 | Bathroom remodel permit, Edmonds | `/posts/2026-09-13-bathroom-remodel-edmonds-wa.html` | Partial | Overview. Less specific than the Brier or Lake Forest Park bath posts. |
| 41 | Seattle permit timeline | `/permits.html`, `/project-timeline.html`, `/faq.html` | Partial | FAQ says it varies. Timeline page says AHJ-dependent. Permits hub states “4 to 6 months,” which needs a live SDCI source. |
| 42 | Edmonds permit timeline | `/project-timeline.html`, Edmonds hub | Partial | No Edmonds review-clock page. City handouts describe submittal, not a Board timeline. |
| 43 | Seattle addition permit process | `/seattle.html`, `/permits.html` | Partial | Portal orientation. SDCI’s own process (addition/alteration vs STFI, plan review, inspections) is not walked through. |
| 44 | Edmonds addition permit process | `/posts/2026-08-12-edmonds-home-addition-permit-basics.html` | Partial | Useful basics. Does not walk MyBuildingPermit, critical-areas determination, surveyed site plan, or stormwater the way the city B61 handout does. |
| 45 | What is STFI / does my remodel qualify | `/permits.html` | Partial | One sentence. Tip 316 criteria are not on the site. |
| 46 | Who issues Seattle plumbing permits | `/seattle-plumbing-permit-sdci-vs-phskc.html`, `/seattle.html` | Well | Direct answer: Public Health – Seattle & King County, not SDCI. |
| 47 | Who issues Seattle electrical permits | `/seattle.html`, Wallingford panel post | Well | SDCI issues Seattle electrical permits. L&I’s city list confirms Seattle. |
| 48 | Who issues Edmonds electrical permits | Edmonds addition-permit post; garage-conversion post | Partial | Later posts mention L&I. No standing “Edmonds electrical desk” page. L&I’s city list does not include Edmonds, so L&I is the electrical desk inside Edmonds city limits. |
| 49 | Electrical desk, Lynnwood or Mountlake Terrace | `/posts/2026-12-02-whole-house-rewiring-lynnwood-wa.html` | Partial | Lynnwood rewiring post says the city issues electrical. Mountlake Terrace is also on L&I’s city list. No combined answer page. |
| 50 | Electrical desk, Shoreline / Kenmore / Bothell / LFP | Kitchen and bath posts for those cities | Partial | Several posts say L&I issues electrical. No single “which Edmonds-area cities are on the L&I list” page. Shoreline, Kenmore, Bothell, Lake Forest Park, Edmonds, Brier, Woodway, Mukilteo, and Mill Creek are not on the L&I city-electrical list fetched for this audit. |
| 51 | Edmonds mailing address vs permit desk | `/edmonds-mailing-address-unincorporated-snohomish.html` | Well | Direct question page. |
| 52 | Who permits Esperance | Same mailing-address page; 2026-09-28 news post | Partial | Jurisdiction is answered. No Esperance remodel/ADU process page. County PDS is the desk until annexation is completed. |
| 53 | Seattle lot coverage and height for an addition | `/seattle-nr-lot-coverage-middle-housing.html` | Well | Direct NR coverage/height page. Parcel still needs SDCI confirmation. |
| 54 | Edmonds addition height | `/edmonds-residential-height-limits.html` | Well | Direct question page. |
| 55 | Edmonds Bowl height and views | `/edmonds-bowl-height-view-limits.html` | Well | Direct question page. |
| 56 | Seattle steep-slope rules | `/seattle-steep-slope-eca-rules.html` | Well | Direct question page. |
| 57 | Tree review before a Seattle addition | `/news/seattle-tree-information-form-required-plan-sets-jan-4.html`, TreeSub news | Partial | News only. No standing “trees and my Seattle addition” page. |
| 58 | Remodel inspections | Trade posts; `/learn/sequence/` | Partial | Teaching hold points. No homeowner inspection-sequence page for Seattle or Edmonds. |
| 59 | Live in the house during kitchen/bath | `/living-through-remodel.html` | Partial | Checklist, ~292 main-text words. Not a process narrative. |
| 60 | Bathroom remodel stages | `/posts/2026-10-18-hiring-a-bathroom-remodeler-seattle-edmonds.html` | Well | Stage-by-stage what-to-expect post. |
| 61 | Kitchen remodel duration, Seattle | `/faq.html`, Bothell kitchen ranking post | Partial | FAQ says it varies. Bothell ranking post states week ranges that need a verified source. No Seattle kitchen timeline page. |
| 62 | Addition duration, design to finish | `/project-timeline.html` | Partial | Phase list with “often” ranges and a non-guarantee. Not tied to SDCI or Edmonds clocks. |
| 63 | Edmonds addition submittal contents | `/posts/2026-08-12-edmonds-home-addition-permit-basics.html` | Partial | Does not list the city’s current B61 items (critical areas, survey, stormwater, trees). |
| 64 | Pre-approved DADU plans, Seattle | `/news/seattle-aduniverse-2-pre-approved-middle-housing-sixplexes.html` | Partial | News. No standing ADUniverse answer page. |
| 65 | Pre-approved DADU plans, Edmonds | Edmonds catalog news posts; `/adu.html` | Partial | News says the catalog has drawn no applications. Hub links the program. No standing “can I use a pre-approved plan today?” page. |
| 66 | Edmonds ADU size and parking | `/adu.html` | Well | Hub points to ECDC 16.20.050 and city handouts. Homeowner still must read the live code. |
| 67 | Shoreline ADU rules | Shoreline hub; Shoreline addition posts | None | No Shoreline ADU page. City handout (updated 6/2026) is the official source. |
| 68 | Kenmore ADU rules | `/posts/2026-12-19-adu-construction-kenmore-wa.html` | Well | Direct Kenmore ADU guide. |
| 69 | Lynnwood ADU rules | `/news/lynnwood-pre-approved-dadu-plans.html` | Partial | News only. |
| 70 | Unincorporated Snohomish ADU rules | `/news/snohomish-county-pre-approved-adu-plan-catalog.html`, mailing-address page | Partial | News and jurisdiction. No Esperance/county ADU process page. County bulletins are the official source. |
| 71 | Garage conversion permit, Edmonds | `/posts/2026-12-11-garage-conversion-edmonds-wa.html` | Well | Direct Edmonds garage-conversion guide. |
| 72 | Remodel without a permit, Seattle | Scattered hire/red-flag pages | None | No page answers consequences, legalizing work, or SDCI complaint path. |
| 73 | Which codes apply to a remodel | `/energy-credit.html`, trade posts | Partial | Energy worksheet exists. No plain “which codes apply to my remodel” page. |
| 74 | Must I upgrade the whole house to current code | West Seattle second-story post (one sentence of the idea) | Partial | SDCI says existing unre modeled portions need not be upgraded, but structural impacts must be designed. No dedicated page. |
| 75 | Shoreline permit desk and portal | `/shoreline.html`, `/permits.html` | Partial | Hub names the city. Shoreline’s own pages say eTRAKiT now and a stated move to MyBuildingPermit in 2027. Hub should be checked against that live notice. |
| 76 | Other Edmonds-area permit desks | City hubs; `/permits.html` | Partial | Each hub names a portal. Most hubs are template copies. Woodway, Kenmore, Brier are better. |
| 77 | Asbestos survey before remodel | Everett asbestos post (out of area); mentions in Shoreline siding, Mukilteo attic, West Seattle posts | Partial | No Seattle or Edmonds asbestos page. Puget Sound Clean Air Agency is the regional desk. |
| 78 | Lead-safe remodel, pre-1978 | Burien lead post (out of area); Seattle window post | Partial | No Seattle/Edmonds lead-safe page. |
| 79 | Wet crawl space | `/posts/2026-12-09-crawl-space-moisture-control-mountlake-terrace-wa.html` | Well | Direct Mountlake Terrace diagnosis/process page. Not a Seattle crawl-space page. |
| 80 | Wet basement / can I finish it | Greenwood and Mukilteo basement posts | Well | Two in-scope basement pages. |
| 81 | Foundation cracks | Kent foundation post (out of area); Edmonds drainage post | Partial | No Seattle or Edmonds foundation-crack diagnosis page. |
| 82 | Slow drains / side sewer, Seattle | `/posts/2026-12-14-side-sewer-replacement-ballard-seattle-wa.html` | Well | Ballard/Seattle side-sewer page. |
| 83 | Galvanized pipes before remodel | `/posts/2026-12-26-whole-house-repiping-capitol-hill-seattle-wa.html` | Well | Capitol Hill repipe page. |
| 84 | Old wiring / panel before remodel | Wallingford panel post; Lynnwood rewiring post | Partial | Two strong posts. No “before you remodel, check the panel” page. |
| 85 | URM chimney before addition | `/posts/2026-12-27-chimney-repair-rebuild-beacon-hill-seattle-wa.html` | Well | Beacon Hill chimney page. |
| 86 | Failing retaining wall | Queen Anne and Mukilteo retaining-wall posts | Well | Two in-scope wall pages. |
| 87 | Earthquake retrofit before remodel | Seattle and Shoreline retrofit posts; Fremont retrofit post | Well | Multiple in-scope retrofit pages. |
| 88 | Water against the foundation | Edmonds foundation-drainage post; Kenmore drainage post | Well | Two in-scope drainage pages. |
| 89 | Dry rot diagnosis | Lake Stevens dry-rot post (out of area); deck posts mention rot | Partial | No Seattle or Edmonds dry-rot page. |
| 90 | Panel upgrade before kitchen, heat pump, or ADU | Wallingford panel post | Partial | Seattle panel page exists. No Edmonds-area panel page. |

### Coverage tally (90 questions)

| Coverage | Count |
|---|---|
| Well | 23 |
| Partial | 61 |
| None | 6 |

The six **None** items are: Shoreline/Lynnwood ADU cost; ADU vs addition; finish basement vs addition; Edmonds kitchen remodel permit; Shoreline ADU rules; and what happens if a Seattle remodel was done without a permit. Cost questions are almost all **Partial**: the site has a deliberate no-price policy, so “how much” is never answered with a sourced number.

---

## 5. Top 20 gaps

Ranked cost, then comparison, then what-to-expect. Problem/diagnosis gaps that remain (asbestos, lead, dry rot, foundation cracks in Seattle/Edmonds) sit just below this list.

Each proposed page must open with the one-sentence answer. If the honest answer is “there is no single price,” the page should say that in the first sentence and then show only figures that a named source supports. **Every construction price: needs verified source.** Official fees: quote the live city, county, or SDCI schedule on the day of publication; do not copy a number from this audit.

| Rank | Gap | Proposed title | URL slug | Opening sentence the page must use | Source that must verify any number |
|---|---|---|---|---|---|
| 1 | Seattle kitchen remodel cost | How Much Does a Kitchen Remodel Cost in Seattle? | `/seattle-kitchen-remodel-cost.html` | A Seattle kitchen remodel has no single Board price: the bid moves with layout changes, plumbing and electrical work, cabinet and counter allowances, and whether you stay in the house, and any dollar range on this page needs a verified local source. | Written bids from L&I-verified contractors; SDCI fee estimator for the permit portion; King County plumbing fee schedule for fixture fees. Construction range: **needs verified source**. |
| 2 | Seattle bathroom remodel cost | How Much Does a Bathroom Remodel Cost in Seattle? | `/seattle-bathroom-remodel-cost.html` | A Seattle bathroom remodel has no single Board price: waterproofing system, fixture moves, tile labor, ventilation, and whether the only bath goes offline change the bid, and any dollar range needs a verified local source. | Same bid rule; SDCI electrical fees; King County plumbing fees. Construction range: **needs verified source**. |
| 3 | Seattle home addition cost | How Much Does a Home Addition Cost in Seattle? | `/seattle-home-addition-cost.html` | A Seattle addition has no single Board price: foundation, dry-in, structural upgrades, utilities, and the SDCI permit path change the bid, and any dollar-per-square-foot figure needs a verified local source. | Written addition bids; SDCI fee estimator; SMC 23.44 for size limits (not a price). Construction range: **needs verified source**. |
| 4 | Seattle second-story cost | How Much Does a Second-Story Addition Cost in Seattle? | `/seattle-second-story-addition-cost.html` | A Seattle second story has no single Board price: the existing foundation and lateral system, temporary weather protection, and a full plan-review permit change the bid, and any dollar figure needs a verified local source. | Structural engineer scope; SDCI Tip 101 / addition permit page; written bids. Construction range: **needs verified source**. |
| 5 | Seattle DADU cost | How Much Does a Backyard Cottage Cost in Seattle? | `/seattle-dadu-cost.html` | A Seattle backyard cottage has no single Board price: utilities, foundation, a full dwelling interior, and SDCI plan review change the bid, and any dollar range needs a verified local source. | Written DADU bids; SDCI ADU page; King County capacity-charge page for the sewer charge (verify the live rate). Construction range: **needs verified source**. |
| 6 | Edmonds ADU/DADU cost | How Much Does an ADU or DADU Cost in Edmonds? | `/edmonds-adu-cost.html` | An Edmonds ADU has no single Board price: typology, utility runs, and city impact and connection charges change the total, and any construction dollar range needs a verified local source. | Written bids; City of Edmonds development-fee page and current fee schedule; ECDC 16.20.050 for rules, not prices. Construction range: **needs verified source**. |
| 7 | Edmonds kitchen remodel cost | How Much Does a Kitchen Remodel Cost in Edmonds? | `/edmonds-kitchen-remodel-cost.html` | An Edmonds kitchen remodel has no single Board price: layout, hood and electrical capacity, and whether the City or L&I issues each trade permit change the bid, and any dollar range needs a verified local source. | Written bids; Edmonds MyBuildingPermit fee basis (city handout: interior remodels tied to the contractor bid — verify live); L&I electrical fees. Construction range: **needs verified source**. |
| 8 | Edmonds addition cost | How Much Does a Home Addition Cost in Edmonds? | `/edmonds-home-addition-cost.html` | An Edmonds addition has no single Board price: critical areas, stormwater, foundation, and dry-in change the bid, and any dollar range needs a verified local source. | Written bids; Edmonds B61 handout and fee schedule (additions based on square footage — verify live). Construction range: **needs verified source**. |
| 9 | Seattle permit cost | How Much Does a Seattle Building Permit Cost for a Remodel or Addition? | `/seattle-building-permit-cost.html` | Seattle SDCI bases most house addition and remodel permit fees on the value of the project, and the only reliable dollar figure is the one SDCI’s current fee estimator or fee subtitle produces for that scope. | [SDCI How Much Will Your Permit Cost?](https://www.seattle.gov/construction-and-inspections/permits) and the current Fee Subtitle. Do not invent a fee. |
| 10 | Edmonds permit cost | How Much Does an Edmonds Building Permit Cost for a Remodel or Addition? | `/edmonds-building-permit-cost.html` | Edmonds prices addition permits from square footage and interior remodel permits from the licensed contractor’s bid, and the dollar amount is whatever the current city fee schedule calculates. | City of Edmonds development fees page and B61 handout, re-read on publish day. Do not invent a fee. |
| 11 | ADU sewer capacity charge | What Sewer Capacity Charge Do I Pay for an ADU in Seattle or Shoreline? | `/adu-sewer-capacity-charge-seattle-shoreline.html` | If the new ADU connects to a sewer that flows to a King County treatment plant, King County bills a sewage-treatment capacity charge to the property owner, and the monthly amount is the live county rate for an ADU, not a Board estimate. | [King County capacity charge](https://kingcounty.gov/en/dept/dnrp/waste-services/wastewater-treatment/sewer-system-services/capacity-charge/about) and the current brochure. Verify the live RCE and rate. |
| 12 | Seattle kitchen remodel vs addition | Should I Remodel My Seattle Kitchen or Add On? | `/seattle-kitchen-remodel-vs-addition.html` | Remodel the kitchen if the rooms you already have can take the layout; add on only if you need new floor area, because an addition brings foundation, roof tie-in, lot-coverage, and a different SDCI permit path. | SDCI house additions and remodels page; SMC 23.44 lot coverage; `/seattle-nr-lot-coverage-middle-housing.html`. No prices unless sourced. |
| 13 | Seattle second story vs teardown | Should I Add a Second Story or Tear Down in Seattle? | `/seattle-second-story-vs-teardown.html` | Add a second story if the existing foundation, lateral system, and Seattle height and coverage limits can carry it; tear down if those systems or the floor plan cannot, knowing a new house is a different SDCI permit path and usually means moving out. | SDCI additions page; SMC 23.44; structural evaluation. No prices unless sourced. |
| 14 | ADU vs addition | Should I Build an ADU or Add Onto the House? | `/adu-vs-home-addition-seattle-edmonds.html` | Build an ADU if you need a separate dwelling with its own kitchen and bath; add onto the house if you need more rooms inside the existing home, because an ADU triggers dwelling-unit rules, utility connections, and, in King County’s sewer area, a capacity charge. | SDCI ADU page; Edmonds ECDC 16.20.050; King County capacity charge. No prices unless sourced. |
| 15 | Seattle kitchen remodel permit | Do I Need a Permit to Remodel a Kitchen in Seattle? | `/seattle-kitchen-remodel-permit.html` | You usually do not need a Seattle building permit just to install cabinets, but you do need permits when the work changes structure, the building envelope, electrical wiring, or plumbing, and SDCI is the building and electrical desk while Public Health issues the plumbing permit. | [SDCI Do You Need a Permit?](https://www.seattle.gov/construction-and-inspections/permits/do-you-need-a-permit); SDCI electrical permit page; King County plumbing permits page. |
| 16 | Seattle addition permit process | How Do I Get a Permit for a Home Addition in Seattle? | `/seattle-home-addition-permit.html` | A Seattle house addition needs an SDCI construction addition/alteration permit; a small ground-level addition may qualify for STFI, and a second story or ADU needs full plan review. | SDCI house additions page; Tip 101; Tip 316. Timeline: quote SDCI’s live initial-review language only. |
| 17 | Seattle permit timeline | How Long Does a Seattle Addition or ADU Permit Take? | `/seattle-permit-timeline-addition-adu.html` | SDCI publishes initial-review targets, not a guaranteed finish date: simple applications and complex permits have different posted windows, corrections add time, and ADUs always need plan review. | SDCI addition/alteration permit page; Tip 101; Construction Permit Performance page. Do not reuse “4 to 6 months” unless a live source says that. |
| 18 | STFI vs plan review | Does My Seattle Remodel Qualify for an STFI Permit? | `/seattle-stfi-vs-plan-review.html` | SDCI’s STFI permit is for simpler house projects that meet Tip 316; second-story additions, ADUs, attic conversions to living space, and many environmentally critical-area sites do not qualify. | [SDCI Tip 316](https://www.seattle.gov/DPD/publications/CAM/cam316.pdf) and the STFI permit page, re-read on publish day. |
| 19 | Edmonds addition permit process | How Do I Get a Permit for a Home Addition in Edmonds? | `/edmonds-home-addition-permit.html` | An Edmonds addition or remodel is filed online through MyBuildingPermit, and the city’s residential addition handout requires a critical-areas determination, a surveyed site plan, and stormwater information before review. | [Edmonds permit assistance](https://www.edmondswa.gov/services/permit_assistance); B61 Residential Addition/Remodel handout; MyBuildingPermit. |
| 20 | Electrical permit desk by city | Who Issues the Electrical Permit for My Remodel: Seattle, Edmonds, Lynnwood, or L&I? | `/electrical-permit-desk-seattle-edmonds-area.html` | Seattle, Lynnwood, and Mountlake Terrace issue their own electrical permits; Edmonds and the other Edmonds-area cities not on L&I’s city list buy electrical permits from Washington L&I. | [L&I city electrical permits list](https://lni.wa.gov/licensing-permits/electrical/electrical-permits-fees-and-inspections/city-electrical-permits-inspections/); SDCI electrical permit page; City of Lynnwood electrical permits page. Re-check the L&I list on publish day. |

### Gaps just below the top 20

These are real and should be queued after the twenty above:

- Edmonds kitchen remodel permit page (no Edmonds kitchen post exists).
- Shoreline ADU rules page, including the city’s stated 2027 portal change.
- Lynnwood ADU rules page (news only today).
- Esperance / unincorporated Snohomish ADU and addition process page.
- Asbestos survey before a Seattle or Edmonds remodel (Puget Sound Clean Air Agency).
- Lead-safe remodeling for pre-1978 Seattle and Edmonds houses.
- Seattle or Edmonds dry-rot diagnosis page.
- Seattle or Edmonds foundation-crack diagnosis page.
- “What if I already remodeled without a permit in Seattle?”
- Standing Seattle tree-review page for additions.
- Rewrite or consolidate the duplicate Seattle neighborhood hubs so each neighborhood page answers a neighborhood-specific question.

---

## 6. Official sources used to ground the question list

These pages were read or searched on 2026-12-30. They are the verification targets for future answer pages. This audit does not treat contractor blogs or cost-aggregator sites as sources for prices.

- Seattle SDCI, [Do You Need a Permit?](https://www.seattle.gov/construction-and-inspections/permits/do-you-need-a-permit)
- Seattle SDCI, [House Additions & Remodels](https://www.seattle.gov/construction-and-inspections/permits/common-projects/house-additions-and-remodels)
- Seattle SDCI, [Accessory Dwelling Units](https://www.seattle.gov/construction-and-inspections/permits/common-projects/accessory-dwelling-units)
- Seattle SDCI, [Addition or Alteration permit](https://www.seattle.gov/construction-and-inspections/permits/permits-we-issue-(a-z)/construction-permit---addition-or-alteration)
- Seattle SDCI, Tip 101 and Tip 316 (STFI)
- Seattle SDCI, [Electrical Permit](https://www.seattle.gov/construction-and-inspections/permits/permits-we-issue-(a-z)/electrical-permit)
- Public Health – Seattle & King County, [plumbing permits](https://kingcounty.gov/en/dept/dph/health-safety/environmental-health/plumbing-gas-piping/applications-and-permits)
- King County, [sewer capacity charge](https://kingcounty.gov/en/dept/dnrp/waste-services/wastewater-treatment/sewer-system-services/capacity-charge/about)
- City of Edmonds, [Permit Assistance](https://www.edmondswa.gov/services/permit_assistance)
- City of Edmonds, B61 residential addition/remodel handout and ADU handout (ECDC 16.20.050)
- City of Edmonds, [Development Fees](https://www.edmondswa.gov/services/permit_assistance/permit_information___forms/development_fees)
- City of Shoreline, permit and ADU handouts; stated 2027 move to MyBuildingPermit
- Snohomish County PDS, attached and detached ADU assistance bulletins; SCC 30.28.010
- Washington L&I, [city electrical permits and inspections](https://lni.wa.gov/licensing-permits/electrical/electrical-permits-fees-and-inspections/city-electrical-permits-inspections/)
- Puget Sound Clean Air Agency, homeowner renovation / asbestos survey rules

---

## 7. Limits of this audit

- Inventory is the sitemap published set on this commit, not a live crawl of the production host.
- Word counts include chrome; they are a thinness signal, not a quality score.
- Question coverage is editorial judgment against published pages, not a ranking of search traffic. No Search Console or analytics pull was used.
- No prices were estimated. Where a future page needs a number, the cell says **needs verified source**.
- Out-of-area published posts are listed in the inventory and are not recommended as new topics.
- This file is the only repository change. No site content was edited.

---

## 8. Five-line summary

1. The sitemap publishes 360 URLs; later 2026 permit posts are often deep, but most “how much” questions stop at cost-factor pages that refuse a number.
2. Twenty-three of 90 pre-booking questions are answered well, 61 only partly, and 6 not at all; cost is the weakest class.
3. Seattle neighborhood hubs (Ballard, Magnolia, Queen Anne, Phinney Ridge, Greenwood) are near-duplicates; most Edmonds-area hubs are thin templates; Esperance has no hub.
4. The top gaps are sourced cost pages, Seattle kitchen-vs-addition and second-story-vs-teardown pages, and straight permit-process pages for Seattle and Edmonds.
5. Any future price or fee must be copied from a live official schedule or a verified local bid set; this audit invents none.
