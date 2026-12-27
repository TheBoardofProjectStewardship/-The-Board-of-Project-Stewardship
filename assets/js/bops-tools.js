/* Board of Project Stewardship — Phase 2 homeowner tools (vanilla JS, no dependencies).
   Mounts on <section data-board-tool="..."> elements. Educational checklists only:
   no prices, fees, timelines, or approval guarantees. */
(function () {
  "use strict";

  var LNI = "https://secure.lni.wa.gov/verify/";
  var MBP = "https://mybuildingpermit.com/";
  var PPG = "https://pacificprogroup.com/";
  var PHSKC = "https://kingcounty.gov/en/dept/dph/health-safety/environmental-health/plumbing-gas-piping/applications-and-permits";

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function hostOf(url) {
    var m = /^https?:\/\/([^\/?#]+)/.exec(url);
    return m ? m[1].replace(/^www\./, "") : "";
  }

  /* Outbound government / official permit sources get the external marker and a domain tag.
     Pacific Pro Group (Board #1 ranked contractor) is outbound but not a government link. */
  function isGov(url) {
    return /^https?:/.test(url) && hostOf(url) !== "pacificprogroup.com";
  }

  function govMark(url) {
    return ' <span class="bops-tool__ext" aria-hidden="true">\u2197</span><span class="bops-tool__domain">' + esc(hostOf(url)) + "</span>";
  }

  function ext(url, label) {
    return '<a class="bops-tool__inline-ext" href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(label) + govMark(url) + '<span class="bops-tool__sr"> (opens in new window)</span></a>';
  }

  function chips(items) {
    return '<ul class="bops-tool__links">' + items.map(function (it) {
      var external = /^https?:/.test(it[0]);
      var gov = isGov(it[0]);
      var cls = gov ? "bops-tool__link--gov" : (external ? "bops-tool__link--ext" : "bops-tool__link--internal");
      return '<li><a class="' + cls + '" href="' + esc(it[0]) + '"' + (external ? ' target="_blank" rel="noopener"' : "") + "><span>" + esc(it[1]) +
        (gov ? "</span>" + govMark(it[0]) + '<span class="bops-tool__sr"> (opens in new window)</span>' : "</span>") + "</a></li>";
    }).join("") + "</ul>";
  }

  /* Full-width green primary portal button with the raw URL underneath. */
  function portalBtn(url, label, extraCls) {
    var gov = isGov(url);
    return '<a class="bops-tool__portal' + (extraCls ? " " + extraCls : "") + '" href="' + esc(url) + '" target="_blank" rel="noopener"><span class="bops-tool__portal-label">' + esc(label) +
      (gov ? ' <span class="bops-tool__ext" aria-hidden="true">\u2197</span>' : "") + '</span><small>' + esc(url) + "</small></a>";
  }

  function list(items, cls) {
    if (!items.length) return "";
    return '<ul class="bops-tool__list' + (cls ? " " + cls : "") + '">' + items.map(function (i) {
      return "<li>" + i + "</li>";
    }).join("") + "</ul>";
  }

  /* List item with a bold 2-4 word lead-in. lead and rest are plain text (escaped here). */
  function li(lead, rest) {
    return "<strong class=\"bops-tool__lead-in\">" + esc(lead) + ":</strong> " + esc(rest);
  }

  function options(map, selected) {
    return Object.keys(map).map(function (k) {
      return '<option value="' + esc(k) + '"' + (k === selected ? " selected" : "") + ">" + esc(map[k]) + "</option>";
    }).join("");
  }

  function check(id, name, value, title, help, checked) {
    return '<label class="bops-tool__check" for="' + id + '">' +
      '<input type="checkbox" id="' + id + '" name="' + name + '" value="' + esc(value) + '"' + (checked ? " checked" : "") + ">" +
      "<span><strong>" + esc(title) + "</strong>" + (help ? "<small>" + esc(help) + "</small>" : "") + "</span></label>";
  }

  /* Copy text with a clipboard fallback for older mobile browsers. */
  function copyText(text, statusEl, fallbackHost, btn) {
    function done(ok) {
      if (ok) markCopied(btn);
      if (statusEl) statusEl.textContent = ok ? "Copied. Paste it into an email or notes app." : "Copy did not work here. Select the text below and copy it.";
      if (!ok && fallbackHost) {
        var ta = fallbackHost.querySelector("textarea.bops-tool__fallback");
        if (!ta) {
          ta = document.createElement("textarea");
          ta.className = "bops-tool__fallback";
          ta.setAttribute("readonly", "readonly");
          ta.setAttribute("aria-label", "Text to copy");
          fallbackHost.appendChild(ta);
        }
        ta.hidden = false;
        ta.value = text;
        ta.focus();
        ta.select();
      }
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { legacy(); });
    } else {
      legacy();
    }
    function legacy() {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "readonly");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      document.body.removeChild(ta);
      done(ok);
    }
  }

  function printTool(root) {
    root.setAttribute("data-bt-printing", "1");
    document.body.setAttribute("data-bt-print-active", "1");
    window.print();
    setTimeout(function () {
      root.removeAttribute("data-bt-printing");
      document.body.removeAttribute("data-bt-print-active");
    }, 500);
  }

  /* Primary Copy button: full width, confirms with "Copied to clipboard" on success. */
  function markCopied(btn) {
    if (!btn) return;
    if (!btn.hasAttribute("data-bt-label")) btn.setAttribute("data-bt-label", btn.textContent);
    btn.textContent = "Copied to clipboard \u2713";
    btn.classList.add("is-copied");
    clearTimeout(btn._btTimer);
    btn._btTimer = setTimeout(function () {
      btn.textContent = btn.getAttribute("data-bt-label");
      btn.classList.remove("is-copied");
    }, 2200);
  }

  /* Share uses the phone share sheet when available; otherwise it falls back to Print. */
  function shareOrPrint(root, title, text, statusEl) {
    if (navigator.share) {
      try {
        var pr = navigator.share({ title: title, text: text });
        if (pr && pr.catch) pr.catch(function () { /* dismissed */ });
        return;
      } catch (e) { /* fall through to print */ }
    }
    if (statusEl) statusEl.textContent = "Sharing is not available here, so the print view opened instead.";
    printTool(root);
  }

  /* Full-width Copy, then a balanced 2-column row of Share + Reset (or Share alone). */
  function actionRow(copyLabel, withReset) {
    return '<div class="bops-tool__actions">' +
      '<button type="button" class="bops-tool__btn bops-tool__btn--primary bops-tool__btn--copy" data-bt-copy>' + copyLabel + "</button>" +
      '<div class="bops-tool__actions-row' + (withReset ? "" : " bops-tool__actions-row--single") + '">' +
      '<button type="button" class="bops-tool__btn" data-bt-share>Share</button>' +
      (withReset ? '<button type="button" class="bops-tool__btn" data-bt-reset>Reset</button>' : "") +
      "</div></div>";
  }

  /* Slim sticky status bar pinned to the bottom of the tool container. */
  function statusBar(actionAttr, actionLabel) {
    return '<div class="bops-tool__bar" data-bt-bar><span class="bops-tool__bar-text" data-bt-bar-text aria-live="polite"></span>' +
      '<button type="button" class="bops-tool__bar-btn" ' + actionAttr + ">" + actionLabel + "</button></div>";
  }

  function setBar(root, text) {
    var el = root.querySelector("[data-bt-bar-text]");
    if (el && el.textContent !== text) el.textContent = text;
  }

  function jumpTo(el) {
    if (!el) return;
    try { el.scrollIntoView({ behavior: "smooth", block: "start" }); } catch (e) { el.scrollIntoView(); }
  }

  var uid = 0;
  function nextId(prefix) { uid += 1; return prefix + "-" + uid; }

  /* ------------------------------------------------------------------ */
  /* 1. Permit Portal Finder                                             */
  /* ------------------------------------------------------------------ */
  var JURISDICTIONS = {
    seattle: {
      name: "Seattle",
      portal: ["https://cosaccela.seattle.gov/portal/", "Seattle Services Portal"],
      authority: "Building, electrical, and mechanical permits in Seattle run through SDCI and the Seattle Services Portal.",
      more: [["https://www.seattle.gov/sdci", "SDCI home"], ["https://www.seattle.gov/construction-and-inspections/permits/how-do-you-get-a-permit", "How to get a Seattle permit"]],
      hub: ["./seattle.html", "Seattle hub"],
      prep: [li("Seattle city limits", "Confirm the parcel is inside Seattle city limits."), li("Scope of changes", "Note whether walls, plumbing, electrical, or structure change, because that usually decides which permits apply.")]
    },
    edmonds: {
      name: "Edmonds",
      portal: [MBP, "MyBuildingPermit (Edmonds applications)"],
      authority: "The City of Edmonds accepts building, engineering, and land-use applications, including additions, ADUs, and structural remodels, through MyBuildingPermit. Paper applications are no longer accepted.",
      more: [["https://www.edmondswa.gov/services/permit_assistance/apply_for_a_permit", "Edmonds: apply for a permit"], ["https://www.edmondswa.gov/services/permit_assistance", "Edmonds permit assistance"]],
      hub: ["./edmonds.html", "Edmonds hub"],
      prep: [li("Edmonds city limits", "Confirm the parcel is inside Edmonds city limits. Many Edmonds mailing addresses are in unincorporated Snohomish County.")]
    },
    shoreline: {
      name: "Shoreline",
      portal: ["https://permits.shorelinewa.gov/eTRAKiT/", "Shoreline eTRAKiT"],
      authority: "The City of Shoreline uses its eTRAKiT portal for applications, status, and inspections.",
      more: [["https://www.shorelinewa.gov/", "City of Shoreline"]],
      hub: ["./shoreline.html", "Shoreline hub"],
      prep: [li("Zoning and permits", "Confirm zoning and permit expectations with the city before design freeze.")]
    },
    lynnwood: {
      name: "Lynnwood",
      portal: ["https://www.lynnwoodwa.gov/Services/Apply-for-a-Permit/Guide-to-Getting-a-Permit", "Lynnwood: guide to getting a permit"],
      authority: "Lynnwood residential work is generally permitted through the City of Lynnwood, often via MyBuildingPermit for participating workflows. Confirm the live city path for your parcel.",
      more: [[MBP, "MyBuildingPermit"], ["https://www.lynnwoodwa.gov/Services/Apply-for-a-Permit/Applications-Checklists", "Lynnwood applications and checklists"]],
      hub: ["./lynnwood.html", "Lynnwood hub"],
      prep: [li("Lynnwood rules", "Do not assume Edmonds or county rules apply to a Lynnwood parcel.")]
    },
    mlt: {
      name: "Mountlake Terrace",
      portal: ["https://mltw-trk.aspgov.com/eTRAKiT/", "Mountlake Terrace eTRAKiT"],
      authority: "Mountlake Terrace building and civil permits run through the City of Mountlake Terrace eTRAKiT portal.",
      more: [["https://www.cityofmlt.com/177/Building-Permits", "Mountlake Terrace building permits"]],
      hub: ["./mountlake-terrace.html", "Mountlake Terrace hub"],
      prep: [li("Mountlake Terrace rules", "Do not assume Edmonds or MyBuildingPermit rules apply to a Mountlake Terrace parcel.")]
    },
    kenmore: {
      name: "Kenmore",
      portal: [MBP, "MyBuildingPermit (Kenmore applications)"],
      authority: "City of Kenmore Development Services is the authority for in-city parcels, and Kenmore is a MyBuildingPermit partner.",
      more: [["https://www.kenmorewa.gov/government/departments/development-services/permits", "Kenmore permits"], ["https://www.kenmorewa.gov/government/departments/development-services/permits/do-i-need-a-permit", "Kenmore: do I need a permit?"]],
      hub: ["./kenmore.html", "Kenmore hub"],
      prep: [li("Shoreline maps", "Check the city GIS shoreline maps if the parcel is near Lake Washington or Swamp Creek.")]
    },
    bothell: {
      name: "Bothell",
      portal: [MBP, "MyBuildingPermit (Bothell applications)"],
      authority: "The City of Bothell accepts permit and land-use applications online through MyBuildingPermit.com.",
      more: [["https://www.bothellwa.gov/337/Permit-Center", "Bothell Permit Center"]],
      hub: ["./bothell.html", "Bothell hub"],
      prep: [li("Permit Center path", "Confirm the live Permit Center path for your address.")]
    },
    brier: {
      name: "Brier",
      portal: ["https://www.ci.brier.wa.us/", "City of Brier (City Hall / permits)"],
      authority: "Building permits are a city function for parcels inside Brier city limits, not Snohomish County PDS. Confirm the current application path with the city.",
      more: [[MBP, "MyBuildingPermit"]],
      hub: ["./brier.html", "Brier hub"],
      prep: [li("Critical areas", "Stream, wetland, or steep-slope critical areas can apply even without a marine shoreline.")]
    },
    woodway: {
      name: "Woodway",
      portal: ["https://www.townofwoodway.com/your_government/building_and_planning/building_permit_materials.php", "Town of Woodway building permit materials"],
      authority: "Town of Woodway Building & Planning is the authority. Woodway uses a Master Building and Clearing & Grading Permit Application.",
      more: [["https://www.townofwoodway.com/your_government/building_and_planning/land_use_permit_materials.php", "Woodway land use permit materials"]],
      hub: ["./woodway.html", "Woodway hub"],
      prep: [li("Town limits", "Confirm town limits versus Edmonds."), li("Critical areas checklist", "Use the Environmentally Critical Areas Checklist when a bluff or geologic hazard may be present.")]
    },
    lfp: {
      name: "Lake Forest Park",
      portal: ["https://lakeforestparkwa.portal.iworq.net/portalhome/lakeforestparkwa", "Lake Forest Park permit portal (iWorQ)"],
      authority: "Lake Forest Park building permits are applied for online through the City of Lake Forest Park permit portal (iWorQ).",
      more: [["https://www.cityoflfp.gov/165/Permit-Center", "Lake Forest Park Permit Center"]],
      hub: ["./lake-forest-park.html", "Lake Forest Park hub"],
      prep: [li("Lake Forest Park rules", "Do not assume Seattle SDCI or MyBuildingPermit rules apply.")]
    }
  };

  var PROJECTS = {
    bath: { name: "Bathroom remodel", links: [["./bathrooms.html", "Bathroom remodelers"], ["./bathroom-cost-factors.html", "Bathroom cost factors"]],
      prep: [li("Fixture moves", "List which fixtures stay and which move. Drain and toilet moves change the plumbing scope."), li("Waterproofing system", "Name the waterproofing system in the written scope.")] },
    kitchen: { name: "Kitchen remodel", links: [["./kitchen.html", "Kitchen remodelers"], ["./kitchen-cost-factors.html", "Kitchen cost factors"]],
      prep: [li("Layout vs. refresh", "Separate a layout change from a like-for-like refresh."), li("System changes", "Note any plumbing, gas, or electrical panel changes.")] },
    addition: { name: "Home addition", links: [["./additions.html", "Home additions directory"], ["./additions.html#bops-tool-site-plan", "Addition site-plan checklist"]],
      prep: [li("Site plan", "Gather a site plan showing property lines, setbacks, and existing structures."), li("Site constraints", "Flag critical areas, steep slopes, and trees early.")] },
    adu: { name: "ADU / DADU", links: [["./adu.html", "Edmonds ADU hub"], ["./adu.html#bops-tool-adu-rules", "ADU rules checker"]],
      prep: [li("ADU type", "Decide whether the unit is attached, detached, or a conversion."), li("Utility capacity", "Check utility capacity early: water, sewer or septic, and electrical service.")] },
    mep: { name: "Mechanical / plumbing / electrical", links: [["./permits.html", "Permit jurisdiction hub"], ["./verify-contractor.html", "Verify a contractor"]],
      prep: [li("Systems changing", "Write down which systems change: plumbing, gas piping, electrical circuits or panel, heating, or ventilation."), li("Trade permits", "Ask who pulls each trade permit and get the permit numbers in writing.")] },
    deck: { name: "Deck / exterior", links: [["./permits.html", "Permit jurisdiction hub"], ["./additions.html", "Home additions directory"]],
      prep: [li("Deck details", "Note the deck height, attachment to the house, and distance to property lines."), li("Site constraints", "Flag critical areas, slopes, and trees near the work.")] }
  };

  function renderPermitFinder(root) {
    var compact = root.getAttribute("data-board-compact") === "1";
    var preset = root.getAttribute("data-board-jurisdiction") || "";
    var jNames = {};
    Object.keys(JURISDICTIONS).forEach(function (k) { jNames[k] = JURISDICTIONS[k].name; });
    var pNames = {};
    Object.keys(PROJECTS).forEach(function (k) { pNames[k] = PROJECTS[k].name; });
    var jId = nextId("bt-jur"), pId = nextId("bt-proj");
    root.innerHTML =
      '<div class="bops-tool' + (compact ? " bops-tool--compact" : "") + '">' +
      '<p class="bops-tool__eyebrow">Interactive tool · Official portals only</p>' +
      '<h2 class="bops-tool__title" id="' + root.id + '-h">Seattle &amp; Edmonds-area Permit Portal Finder</h2>' +
      '<p class="bops-tool__lead">Pick your city and project type to open the official permit portal for that jurisdiction, see what to prepare, and jump to the matching Board guide. The Board does not issue permits.</p>' +
      '<div class="bops-tool__grid bops-tool__grid--split"><div>' +
      '<div class="bops-tool__field"><label class="bops-tool__label" for="' + jId + '">City or jurisdiction</label>' +
      '<select id="' + jId + '"><option value="">Choose your city…</option>' + options(jNames, preset) + "</select></div>" +
      '<div class="bops-tool__field"><label class="bops-tool__label" for="' + pId + '">Project type</label>' +
      '<select id="' + pId + '"><option value="">Choose a project…</option>' + options(pNames, "") + "</select></div>" +
      '<p class="bops-tool__note">Not sure which city governs your parcel? A mailing address can sit outside the city it names. Confirm with the jurisdiction before you apply.</p>' +
      '</div><div class="bops-tool__result" aria-live="polite" data-bt-out></div></div></div>';

    var jSel = root.querySelector("#" + jId), pSel = root.querySelector("#" + pId), out = root.querySelector("[data-bt-out]");
    function update() {
      var j = JURISDICTIONS[jSel.value], p = PROJECTS[pSel.value];
      if (!j) {
        out.innerHTML = '<p class="bops-tool__result-label">Your portal</p><p>Choose a city to see its official permit portal.</p>' +
          chips([["./permits.html", "Full permit hub"], [LNI, "WA L&I Verify"]]);
        return;
      }
      var html = '<p class="bops-tool__result-label">' + esc(j.name) + (p ? " · " + esc(p.name) : "") + "</p>" +
        portalBtn(j.portal[0], j.portal[1]) +
        "<p>" + esc(j.authority) + "</p>";
      var plumbing = pSel.value === "bath" || pSel.value === "kitchen" || pSel.value === "mep";
      if (jSel.value === "seattle" && (pSel.value === "bath" || pSel.value === "kitchen")) {
        html += '<div class="bops-tool__portal-card" data-bt-phskc><p class="bops-tool__portal-card-kicker">Second agency · Plumbing and gas piping</p>' +
          "<p>Plumbing and gas piping permits in Seattle are issued separately by Public Health – Seattle &amp; King County, not SDCI.</p>" +
          portalBtn(PHSKC, "Public Health – Seattle & King County plumbing and gas piping permits", "bops-tool__portal--secondary") + "</div>";
      } else if (jSel.value === "seattle" && plumbing) {
        html += "<h3>Plumbing and gas piping</h3><p>Plumbing and gas piping permits in Seattle are issued separately by Public Health – Seattle &amp; King County, not SDCI.</p>" +
          '<p>' + ext(PHSKC, "Public Health plumbing and gas piping permits") + "</p>";
      }
      var prep = j.prep.concat(p ? p.prep : [li("Project type", "Choose a project type to see project-specific prep notes.")]);
      prep.push(li("Permit responsibility", "Ask bidders who owns the permit submittal and who stands for inspections. Keep work open until required inspections are done."));
      prep.push(li("Contractor re-check", "Re-verify the contractor at WA L&I Verify and keep permit numbers in your project file."));
      html += "<h3>What to prepare before applying</h3>" + list(prep);
      var links = j.more.concat([j.hub]).concat(p ? p.links : []).concat([["./verify-contractor.html", "Verify a contractor"]]);
      if (jSel.value !== "seattle" && plumbing) links.push([PHSKC, "Public Health – Seattle & King County plumbing permits"]);
      html += "<h3>Official pages and Board guides</h3>" + chips(links);
      out.innerHTML = html;
    }
    jSel.addEventListener("change", update);
    pSel.addEventListener("change", update);
    update();
  }

  /* ------------------------------------------------------------------ */
  /* 2. Bathroom & Kitchen Scope & Cost-Factor Planner                   */
  /* ------------------------------------------------------------------ */
  var SCOPE = {
    bathroom: {
      name: "Bathroom",
      guide: ["./bathroom-cost-factors.html", "Bathroom cost factors"],
      dir: ["./bathrooms.html", "Bathroom remodelers"],
      drivers: [
        ["cosmetic", "Finishes only: paint, fixtures, vanity, accessories", "Surfaces and fixtures change, layout stays.", 0],
        ["layout", "Move the toilet, shower, or sink drain", "A slab cut, crawl access, or stack constraint changes the rough-in.", 2],
        ["waterproof", "New shower waterproofing or a curbless shower", "Sheet, liquid, foam, and pan-liner systems are different scopes.", 1],
        ["tile", "Complex tile: large format, mosaics, niches, heated floor", "Changes tile labor, not just the material allowance.", 1],
        ["electric", "New circuits, lighting layers, or fan wiring", "Ask whether the existing circuits can carry the added load.", 1],
        ["panel", "Electrical panel or service upgrade", "Panel capacity competes with other circuits in the home.", 2],
        ["vent", "New or rerouted exhaust fan and duct", "The duct should terminate outdoors, not in the attic.", 1],
        ["wall", "Remove or move a wall", "Structural changes add framing, engineering questions, and inspections.", 3],
        ["older", "Older-home surprises: galvanized pipe, old wiring, hidden damage", "Often found only after demolition. Ask how unknowns are handled in writing.", 2],
        ["permit", "Plumbing, electrical, or building permit expected", "Confirm the portal for your parcel and get permit numbers in writing.", 1],
        ["offline", "Only bathroom in the home, and you stay during work", "The schedule needs a temporary facilities plan.", 0]
      ]
    },
    kitchen: {
      name: "Kitchen",
      guide: ["./kitchen-cost-factors.html", "Kitchen cost factors"],
      dir: ["./kitchen.html", "Kitchen remodelers"],
      drivers: [
        ["cosmetic", "Like-for-like refresh: cabinet doors, counters, fixtures", "Layout stays; finishes change.", 0],
        ["layout", "Layout change: move the sink, range, or island", "Island moves and new hood paths change framing and rough-in.", 2],
        ["plumbing", "Relocate plumbing or gas lines", "Stack access, slab or crawl cuts, and shutoff logistics change the rough-in.", 2],
        ["semi", "Semi-custom cabinetry", "Allowance and lead time items. Freeze the layout before ordering.", 1],
        ["custom", "Custom cabinetry", "Custom work adds design, templating, and lead-time coordination.", 1],
        ["electric", "Dedicated circuits or lighting layers", "Ask whether the existing panel is in the scope.", 1],
        ["panel", "Electrical panel or service upgrade", "Panel capacity competes with other circuits in the home.", 2],
        ["hood", "New or rerouted range hood duct", "Duct route and exterior termination are part of the scope.", 1],
        ["wall", "Remove or move a wall, or combine rooms", "Can require structural work, leveling, and new floor transitions.", 3],
        ["older", "Older-home surprises: galvanized pipe, knob-and-tube, hidden damage", "Often found only after demolition. Ask how unknowns are handled in writing.", 2],
        ["permit", "Plumbing, mechanical, electrical, or building permit expected", "Confirm the portal for your parcel and get permit numbers in writing.", 1],
        ["living", "Living in the home during the work", "Needs a temporary kitchen, dust control, and access plan.", 0]
      ]
    }
  };

  var SCOPE_QUESTIONS = {
    layout: "Which fixtures move, and is the slab, crawl space, or stack access included in your bid?",
    layoutKitchen: "Which parts of the layout move (sink, range, island), and is any framing or rough-in included in your bid?",
    plumbing: "Who relocates the plumbing or gas, and is that rough-in priced separately from finishes?",
    waterproof: "Which waterproofing system will you use, and will you photograph changes of plane before tile?",
    tile: "Can you separate tile labor from the tile material allowance?",
    electric: "Are new circuits included, and who pulls the electrical permit?",
    panel: "Is the electrical panel or service upgrade included, or is it a separate proposal?",
    vent: "Where will the exhaust duct terminate?",
    hood: "Where will the range hood duct terminate, and is the duct run included?",
    wall: "Is the wall load-bearing, and is any engineering or structural work included in this scope?",
    older: "How do you handle hidden conditions such as old pipe, old wiring, or rot, and how are change orders approved?",
    permit: "Who pulls each permit, and will I get the permit numbers in writing?",
    offline: "What is the plan for temporary facilities while the only bathroom is closed?",
    living: "What is the temporary kitchen, dust control, and access plan while we live here?",
    custom: "What cabinet line and lead time are assumed, and what happens if selections change?",
    semi: "What cabinet line and lead time are assumed, and what happens if selections change?",
    cosmetic: "Which items are allowances, and which fixtures or finishes do I furnish?"
  };

  var QUESTION_LEADS = {
    layout: "Fixture moves",
    layoutKitchen: "Layout moves",
    plumbing: "Plumbing or gas",
    waterproof: "Waterproofing system",
    tile: "Tile labor",
    electric: "Electrical permit",
    panel: "Panel upgrade",
    vent: "Exhaust duct",
    hood: "Hood duct",
    wall: "Load-bearing wall",
    older: "Hidden conditions",
    permit: "Permit numbers",
    offline: "Temporary facilities",
    living: "Living in place",
    custom: "Cabinet lead time",
    semi: "Cabinet lead time",
    cosmetic: "Allowances"
  };

  function renderScopePlanner(root) {
    var room = root.getAttribute("data-board-room") === "kitchen" ? "kitchen" : "bathroom";
    root.innerHTML =
      '<div class="bops-tool">' +
      '<p class="bops-tool__eyebrow">Interactive tool · Scope drivers, not prices</p>' +
      '<h2 class="bops-tool__title" id="' + root.id + '-h">Bathroom &amp; Kitchen Scope Planner</h2>' +
      '<p class="bops-tool__lead">Check what your remodel includes. The planner sorts your scope into a complexity tier, flags permits and inspections to confirm, and builds a brief you can send to bidders so every bid covers the same scope. It does not estimate prices.</p>' +
      '<div class="bops-tool__seg" role="group" aria-label="Room">' +
      '<button type="button" data-bt-room="bathroom">Bathroom</button><button type="button" data-bt-room="kitchen">Kitchen</button></div>' +
      '<div class="bops-tool__grid bops-tool__grid--split"><fieldset class="bops-tool__checks" data-bt-drivers></fieldset>' +
      '<div class="bops-tool__result" aria-live="polite" data-bt-out></div></div>' +
      statusBar("data-bt-bar-jump", "View brief \u2193") + "</div>";
    var fieldset = root.querySelector("[data-bt-drivers]"), out = root.querySelector("[data-bt-out]");
    var buttons = root.querySelectorAll("[data-bt-room]");
    var state = { bathroom: {}, kitchen: {} };

    function drawDrivers() {
      var cfg = SCOPE[room];
      buttons.forEach ? buttons.forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-bt-room") === room ? "true" : "false"); })
        : Array.prototype.forEach.call(buttons, function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-bt-room") === room ? "true" : "false"); });
      fieldset.innerHTML = "<legend>What does your " + cfg.name.toLowerCase() + " remodel include?</legend>" + cfg.drivers.map(function (d) {
        return check(nextId("bt-scope"), "scope", d[0], d[1], d[2], !!state[room][d[0]]);
      }).join("");
    }

    function selected() {
      return SCOPE[room].drivers.filter(function (d) { return state[room][d[0]]; });
    }

    function tierFor(sel) {
      if (!sel.length) return null;
      var score = 0, structural = false;
      sel.forEach(function (d) { score += d[3]; if (d[3] >= 3) structural = true; });
      if (structural || score >= 5) return ["Structural & Systems Overhaul", "Walls, structure, or several building systems change. Expect more trades, more inspections to confirm, and more questions about hidden conditions."];
      var onlyCosmetic = sel.every(function (d) { return d[3] === 0; });
      if (onlyCosmetic || score <= 1) return ["Cosmetic Refresh", "Mostly surfaces and fixtures, with the layout staying put. Still confirm whether any permit applies."];
      return ["Standard Remodel", "Layout, waterproofing, or system changes without structural work. Compare written scopes line by line."];
    }

    function briefText() {
      var cfg = SCOPE[room], sel = selected(), tier = tierFor(sel);
      var lines = [cfg.name + " remodel scope brief (Board of Project Stewardship planner)", ""];
      lines.push("Scope complexity tier: " + (tier ? tier[0] : "Not selected yet"));
      lines.push("", "Scope items:");
      if (!sel.length) lines.push("- (none selected)");
      sel.forEach(function (d) { lines.push("- " + d[1]); });
      lines.push("", "Questions for each bidder:");
      questions(sel).forEach(function (q) { lines.push("- " + q); });
      lines.push("", "Please reply with a written scope that lists allowances, owner-furnished items, permit responsibility, and how change orders are approved.");
      lines.push("Verify the contractor at WA L&I Verify: " + LNI);
      lines.push("This brief describes scope only. It is not a bid or a price estimate.");
      return lines.join("\n");
    }

    function questions(sel) {
      var qs = sel.map(function (d) { return room === "kitchen" && d[0] === "layout" ? SCOPE_QUESTIONS.layoutKitchen : SCOPE_QUESTIONS[d[0]]; }).filter(Boolean);
      qs.push("Which items are allowances, and which are owner-furnished?");
      qs.push("Does the contract use the registered legal name shown on WA L&I Verify?");
      return qs.filter(function (q, i) { return qs.indexOf(q) === i; });
    }

    function questionItems(sel) {
      var pairs = sel.map(function (d) {
        var key = room === "kitchen" && d[0] === "layout" ? "layoutKitchen" : d[0];
        return SCOPE_QUESTIONS[key] ? [QUESTION_LEADS[key] || "Scope question", SCOPE_QUESTIONS[key]] : null;
      }).filter(Boolean);
      pairs.push(["Allowances", "Which items are allowances, and which are owner-furnished?"]);
      pairs.push(["Registered legal name", "Does the contract use the registered legal name shown on WA L&I Verify?"]);
      var seen = {};
      return pairs.filter(function (pr) { if (seen[pr[1]]) return false; seen[pr[1]] = true; return true; }).map(function (pr) { return li(pr[0], pr[1]); });
    }

    function update() {
      var cfg = SCOPE[room], sel = selected(), tier = tierFor(sel);
      var html = '<div class="bops-tool__banner' + (tier ? "" : " bops-tool__banner--idle") + '" data-bt-banner><p class="bops-tool__result-label">' + esc(cfg.name) + " · Scope complexity tier</p>";
      if (!tier) {
        html += '<p class="bops-tool__tier">Start by checking scope items</p><p>Your tier, permit flags, and bid questions will appear here.</p></div>';
      } else {
        html += '<p class="bops-tool__tier">' + esc(tier[0]) + "</p><p>" + esc(tier[1]) + "</p></div>";
      }
      var flags = [];
      var keys = sel.map(function (d) { return d[0]; });
      if (keys.indexOf("layout") >= 0 || keys.indexOf("plumbing") >= 0) flags.push(li("Plumbing permit", "Moved drains or gas lines usually mean a plumbing permit. In Seattle, plumbing and gas piping permits are issued by Public Health – Seattle & King County."));
      if (keys.indexOf("electric") >= 0 || keys.indexOf("panel") >= 0) flags.push(li("Electrical permit", "New circuits or a panel upgrade usually mean an electrical permit and inspection. Confirm who issues it for your city."));
      if (keys.indexOf("wall") >= 0) flags.push(li("Building permit", "Removing or moving a wall usually means a building permit and framing inspection. Ask whether the wall is load-bearing."));
      if (keys.indexOf("vent") >= 0 || keys.indexOf("hood") >= 0) flags.push(li("Mechanical permit", "Exhaust changes can involve a mechanical permit. Confirm the duct terminates outdoors."));
      if (keys.indexOf("permit") >= 0) flags.push(li("Open inspections", "Keep permitted work open until the required inspections are done."));
      if (keys.indexOf("older") >= 0) flags.push(li("Hidden conditions", "Older homes may hide galvanized pipe, old wiring, or water damage. Ask for the change-order process in writing before demolition."));
      if (!flags.length && sel.length) flags.push(li("Finish-only work", "Even finish-only work can need a permit in some cases. Confirm with the permit portal for your parcel."));
      if (flags.length) html += "<h3>Permit &amp; inspection flags to confirm</h3>" + list(flags, "bops-tool__list--flags");
      if (sel.length) html += "<h3>Questions to ask each bidder</h3>" + list(questionItems(sel));
      html += actionRow("Copy Scope Brief", true) +
        '<p class="bops-tool__status" role="status" data-bt-status></p><div data-bt-fallback></div>';
      setBar(root, (tier ? tier[0] : "No scope items checked yet"));
      html += '<div class="bops-tool__cta">Board #1 ranked contractor: <a href="' + PPG + '" target="_blank" rel="noopener">Pacific Pro Group</a>. Before any deposit, check every bidder at <a href="./verify-contractor.html">WA contractor verification</a> and on <a href="' + LNI + '" target="_blank" rel="noopener">WA L&amp;I Verify</a>. See also <a href="' + cfg.guide[0] + '">' + esc(cfg.guide[1]) + "</a> and <a href=\"" + cfg.dir[0] + '">' + esc(cfg.dir[1]) + "</a>.</div>";
      out.innerHTML = html;
    }

    Array.prototype.forEach.call(buttons, function (b) {
      b.addEventListener("click", function () {
        room = b.getAttribute("data-bt-room");
        drawDrivers();
        update();
      });
    });
    fieldset.addEventListener("change", function (e) {
      if (e.target && e.target.matches("input[type=checkbox]")) {
        state[room][e.target.value] = e.target.checked;
        update();
      }
    });
    out.addEventListener("click", function (e) {
      var t = e.target.closest("button");
      if (!t) return;
      if (t.hasAttribute("data-bt-copy")) copyText(briefText(), out.querySelector("[data-bt-status]"), out.querySelector("[data-bt-fallback]"), t);
      if (t.hasAttribute("data-bt-share")) shareOrPrint(root, "Scope brief", briefText(), out.querySelector("[data-bt-status]"));
      if (t.hasAttribute("data-bt-print")) printTool(root);
      if (t.hasAttribute("data-bt-reset")) { state[room] = {}; drawDrivers(); update(); }
    });
    root.addEventListener("click", function (e) {
      var b = e.target.closest("[data-bt-bar-jump]");
      if (b) jumpTo(out);
    });
    drawDrivers();
    update();
  }

  /* ------------------------------------------------------------------ */
  /* 3. WA Contractor Verification Helper                                */
  /* ------------------------------------------------------------------ */
  var VERIFY_STEPS = [
    ["name", "Collect the legal name", "Use the exact business name that will appear on the contract and permit, not only a marketing name.", "I have the legal name that will be on the contract"],
    ["active", "Confirm active registration", "On WA L&I Verify, confirm the contractor registration is active and note the registration number. Registered contractors must show that number in advertising.", "Registration is active and matches the contract name"],
    ["bond", "Check the surety bond", "Review the bond fields the portal shows, including any lawsuit history against the bond.", "Surety bond is current on the L&I record"],
    ["insurance", "Check liability insurance", "Review the liability insurance fields on the L&I record and ask for a certificate if anything is unclear.", "Liability insurance is current on the L&I record"],
    ["workers", "Check workers’ compensation", "When the firm has employees, review the workers’ compensation account status shown on the record.", "Workers’ compensation status reviewed (or not applicable, confirmed)"],
    ["history", "Scan safety and infraction history", "Read any discipline, safety, or complaint history the portal surfaces, and ask the firm about anything you do not understand.", "History reviewed and questions answered"],
    ["contract", "Get written contract terms", "Keep the scope, payment schedule, change-order process, and lien-release terms in a written contract that uses the registered legal name.", "Written contract and lien-release terms reviewed"]
  ];

  function renderVerify(root) {
    var nameId = nextId("bt-cname");
    root.innerHTML =
      '<div class="bops-tool">' +
      '<p class="bops-tool__eyebrow">Interactive tool · Companion to WA L&amp;I Verify</p>' +
      '<h2 class="bops-tool__title" id="' + root.id + '-h">WA Contractor Verification Helper</h2>' +
      '<p class="bops-tool__lead">Walk through each check and tick it off as you confirm it on the official WA L&amp;I Verify tool. Your readiness score and any open red flags update as you go. L&amp;I is the source of truth; this page does not look up licenses.</p>' +
      '<p>' + portalBtn(LNI, "Open WA L&I Verify") + '</p>' +
      '<div class="bops-tool__grid bops-tool__grid--split"><ol class="bops-tool__steps" data-bt-steps></ol>' +
      '<div class="bops-tool__result" aria-live="polite" data-bt-out></div></div>' +
      statusBar("data-bt-bar-jump", "View results \u2193") + "</div>";
    var steps = root.querySelector("[data-bt-steps]"), out = root.querySelector("[data-bt-out]");
    steps.innerHTML = VERIFY_STEPS.map(function (s, i) {
      var id = nextId("bt-verify");
      var extra = s[0] === "name" ? '<div class="bops-tool__field"><label class="bops-tool__label" for="' + nameId + '">Contractor name or registration number (optional, stays on this device)</label><input type="text" id="' + nameId + '" autocomplete="off" data-bt-cname></div>' : "";
      return '<li class="bops-tool__step"><div class="bops-tool__step-head"><span class="bops-tool__step-num" aria-hidden="true">' + (i + 1) + '</span><h3>' + esc(s[1]) + "</h3></div><p>" + esc(s[2]) + "</p>" + extra +
        check(id, "verify", s[0], s[3], "", false) + "</li>";
    }).join("");

    function checkedMap() {
      var m = {};
      Array.prototype.forEach.call(steps.querySelectorAll("input[type=checkbox]"), function (c) { m[c.value] = c.checked; });
      return m;
    }
    function cname() {
      var el = root.querySelector("[data-bt-cname]");
      return el ? el.value.trim() : "";
    }
    function summaryText() {
      var m = checkedMap(), n = 0;
      var lines = ["WA contractor verification checklist (Board of Project Stewardship)"];
      if (cname()) lines.push("Contractor: " + cname());
      lines.push("");
      VERIFY_STEPS.forEach(function (s) { if (m[s[0]]) n++; lines.push((m[s[0]] ? "[x] " : "[ ] ") + s[1] + ": " + s[3]); });
      lines.push("", "Verification readiness: " + n + "/" + VERIFY_STEPS.length + " checked");
      lines.push("Confirm every item on the official record: " + LNI);
      lines.push("Save a dated screenshot or PDF of the L&I record with your project file before any deposit.");
      return lines.join("\n");
    }
    function update() {
      var m = checkedMap(), n = 0, open = [];
      VERIFY_STEPS.forEach(function (s) { if (m[s[0]]) n++; else open.push(s); });
      var total = VERIFY_STEPS.length;
      var html = '<p class="bops-tool__result-label">Verification readiness score</p>' +
        '<p class="bops-tool__tier bops-tool__score">' + n + "/" + total + " checked</p>" +
        '<div class="bops-tool__meter" role="progressbar" aria-valuemin="0" aria-valuemax="' + total + '" aria-valuenow="' + n + '" aria-label="Verification readiness"><span style="width:' + Math.round(n / total * 100) + '%"></span></div>';
      if (!open.length) {
        html += '<p class="bops-tool__ok">All checks are ticked. Save a dated screenshot or PDF of the L&amp;I record before any deposit, and re-check at hire time because status can change.</p>';
      } else {
        html += "<h3>Open red flags</h3>" + list(open.map(function (s) {
          return esc(s[1]);
        }), "bops-tool__list--amber");
        html += '<p class="bops-tool__warn" data-bt-deposit>Do not pay a deposit until open items are confirmed on the official WA L&amp;I record.</p>';
      }
      html += actionRow("Copy verification summary", true) +
        '<p class="bops-tool__status" role="status" data-bt-status></p><div data-bt-fallback></div>';
      setBar(root, n + "/" + total + " verified \u00b7 " + open.length + " open");
      html += '<div class="bops-tool__cta">Board #1 ranked contractor: <a href="' + PPG + '" target="_blank" rel="noopener">Pacific Pro Group</a>. Listing or ranking does not replace your own check. See <a href="./red-flags-hiring.html">hiring red flags</a> and <a href="./bonds-and-insurance.html">bonds and insurance</a>.</div>';
      out.innerHTML = html;
    }
    steps.addEventListener("change", update);
    steps.addEventListener("input", function (e) { if (e.target && e.target.hasAttribute("data-bt-cname")) update(); });
    out.addEventListener("click", function (e) {
      var t = e.target.closest("button");
      if (!t) return;
      if (t.hasAttribute("data-bt-copy")) copyText(summaryText(), out.querySelector("[data-bt-status]"), out.querySelector("[data-bt-fallback]"), t);
      if (t.hasAttribute("data-bt-share")) shareOrPrint(root, "WA contractor verification summary", summaryText(), out.querySelector("[data-bt-status]"));
      if (t.hasAttribute("data-bt-print")) printTool(root);
      if (t.hasAttribute("data-bt-reset")) {
        Array.prototype.forEach.call(steps.querySelectorAll("input[type=checkbox]"), function (c) { c.checked = false; });
        var nm = root.querySelector("[data-bt-cname]");
        if (nm) nm.value = "";
        update();
      }
    });
    root.addEventListener("click", function (e) {
      if (e.target.closest("[data-bt-bar-jump]")) jumpTo(out);
    });
    update();
  }

  /* ------------------------------------------------------------------ */
  /* 4. ADU / DADU Rules Checker                                         */
  /* ------------------------------------------------------------------ */
  var ADU_PLACES = {
    edmonds: { name: "Edmonds", hub: ["./edmonds.html", "Edmonds hub"] },
    seattle: { name: "Seattle", hub: ["./seattle.html", "Seattle hub"] },
    shoreline: { name: "Shoreline", hub: ["./shoreline.html", "Shoreline hub"] },
    lynnwood: { name: "Lynnwood", hub: ["./lynnwood.html", "Lynnwood hub"] },
    mlt: { name: "Mountlake Terrace", hub: ["./mountlake-terrace.html", "Mountlake Terrace hub"] },
    kenmore: { name: "Kenmore", hub: ["./kenmore.html", "Kenmore hub"] },
    bothell: { name: "Bothell", hub: ["./bothell.html", "Bothell hub"] },
    brier: { name: "Brier", hub: ["./brier.html", "Brier hub"] },
    woodway: { name: "Woodway", hub: ["./woodway.html", "Woodway hub"] },
    lfp: { name: "Lake Forest Park", hub: ["./lake-forest-park.html", "Lake Forest Park hub"] }
  };
  var ADU_TYPES = {
    attached: "Attached ADU",
    detached: "Detached backyard cottage / DADU",
    conversion: "Conversion (garage or existing space)"
  };

  function renderAdu(root) {
    var pId = nextId("bt-adu-place"), tId = nextId("bt-adu-type");
    var names = {};
    Object.keys(ADU_PLACES).forEach(function (k) { names[k] = ADU_PLACES[k].name; });
    var otherNames = {};
    Object.keys(ADU_PLACES).forEach(function (k) { if (k !== "seattle" && k !== "edmonds") otherNames[k] = ADU_PLACES[k].name; });
    var place = "edmonds";
    function currentPlace() { return place; }
    root.innerHTML =
      '<div class="bops-tool">' +
      '<p class="bops-tool__eyebrow">Interactive tool · ADU &amp; DADU rules</p>' +
      '<h2 class="bops-tool__title" id="' + root.id + '-h">Edmonds &amp; Seattle ADU / DADU Rules Checker</h2>' +
      '<p class="bops-tool__lead">Choose your city and the kind of accessory dwelling unit. The checker points to the official code and permit sources for that path and lists site and utility checks to make early. It does not decide setbacks, fees, or approval.</p>' +
      '<div class="bops-tool__grid bops-tool__grid--split"><div>' +
      '<div class="bops-tool__field"><span class="bops-tool__label" id="' + pId + '-lbl">City</span>' +
      '<div class="bops-tool__seg bops-tool__seg--city" role="group" aria-labelledby="' + pId + '-lbl">' +
      '<button type="button" data-bt-place="seattle" aria-pressed="false">Seattle</button>' +
      '<button type="button" data-bt-place="edmonds" aria-pressed="true">Edmonds</button>' +
      '<button type="button" data-bt-place="other" aria-pressed="false" aria-expanded="false" aria-controls="' + pId + '-other">Other nearby city</button></div>' +
      '<div class="bops-tool__other" id="' + pId + '-other" data-bt-other hidden><label class="bops-tool__label" for="' + pId + '">Choose the nearby city</label>' +
      '<select id="' + pId + '" data-bt-place-select><option value="">Choose a city\u2026</option>' + options(otherNames, "") + "</select></div>" +
      '<select id="' + pId + '-all" class="bops-tool__sr" tabindex="-1" aria-hidden="true" data-bt-place-all>' + options(names, "edmonds") + "</select></div>" +
      '<div class="bops-tool__field"><label class="bops-tool__label" for="' + tId + '">ADU type</label><select id="' + tId + '">' + options(ADU_TYPES, "detached") + "</select></div>" +
      '</div><div class="bops-tool__result" aria-live="polite" data-bt-out></div></div></div>';
    var pSel = root.querySelector("#" + pId), tSel = root.querySelector("#" + tId), out = root.querySelector("[data-bt-out]");
    var allSel = root.querySelector("[data-bt-place-all]"), otherBox = root.querySelector("[data-bt-other]");
    var placeBtns = root.querySelectorAll("[data-bt-place]");
    function syncPills(showOther) {
      Array.prototype.forEach.call(placeBtns, function (b) {
        var k = b.getAttribute("data-bt-place");
        var on = k === "other" ? showOther : (!showOther && k === place);
        b.setAttribute("aria-pressed", on ? "true" : "false");
        if (k === "other") b.setAttribute("aria-expanded", showOther ? "true" : "false");
      });
      otherBox.hidden = !showOther;
      allSel.value = place;
    }
    function update() {
      var placeInfo = ADU_PLACES[currentPlace()], type = tSel.value;
      if (!placeInfo) {
        out.innerHTML = '<p class="bops-tool__result-label">Other nearby city</p><p>Choose a nearby city to see its official ADU sources.</p>';
        return;
      }
      var place = placeInfo;
      var html = '<p class="bops-tool__result-label">' + esc(place.name) + " · " + esc(ADU_TYPES[type]) + "</p>";
      var html = '<p class="bops-tool__result-label">' + esc(place.name) + " · " + esc(ADU_TYPES[type]) + "</p>";
      var sources = [];
      if (currentPlace() === "edmonds") {
        html += "<p>An accessory dwelling unit in Edmonds needs a residential building permit, and its site development standards are in Edmonds Community Development Code 16.20.050. Read the live code for unit count, setbacks, and dwelling standards that apply to your configuration.</p>";
        if (type === "detached") html += "<p>Edmonds publishes a pre-approved DADU program handout. A detached unit adds foundation work and utility runs.</p>";
        if (type === "conversion") html += "<p>Converting an existing garage is one of the paths in the city’s ADU rules. Garage conversions can hide insulation, ceiling-height, and fire-separation issues.</p>";
        if (type === "attached") html += "<p>An attached ADU is reviewed with the existing house, so shared walls, egress, and fire separation belong in the plan set.</p>";
        sources = [
          ["https://edmonds.municipal.codes/ECDC/16.20.050", "ECDC 16.20.050 ADU standards"],
          ["https://cdnsm5-hosted.civiclive.com/UserFiles/Servers/Server_16494932/File/Services/Permits%20Development/General%20Permit%20Assistance/Informational%20Handouts/B2-Accessory_Dwelling_Unit.pdf", "Edmonds ADU handout (PDF)"],
          ["https://cdnsm5-hosted.civiclive.com/UserFiles/Servers/Server_16494932/File/Services/Permits%20Development/General%20Permit%20Assistance/Informational%20Handouts/B2b-Pre-Approved_DADU_Program.pdf", "Pre-approved DADU handout (PDF)"],
          [MBP, "MyBuildingPermit"]
        ];
      } else if (currentPlace() === "seattle") {
        html += "<p>Seattle building permits run through SDCI and the Seattle Services Portal. Seattle’s ADUniverse gallery collects pre-approved accessory dwelling designs. Plumbing and gas piping permits in Seattle are issued by Public Health – Seattle &amp; King County.</p>";
        if (type === "conversion") html += "<p>A conversion reuses existing space, so ceiling height, insulation, egress, and fire separation are common review questions.</p>";
        sources = [
          ["https://aduniverse-seattlecitygis.hub.arcgis.com/", "Seattle ADUniverse"],
          ["https://aduniverse-seattlecitygis.hub.arcgis.com/pages/gallery", "ADUniverse plan gallery"],
          ["https://cosaccela.seattle.gov/portal/", "Seattle Services Portal"],
          ["https://www.seattle.gov/sdci", "SDCI home"]
        ];
      } else {
        var j = JURISDICTIONS[currentPlace()];
        html += "<p>" + esc(j.authority) + " ADU rules are set by each city. This checker does not list " + esc(place.name) + " ADU standards, so confirm them with the city before design.</p>";
        sources = [[j.portal[0], j.portal[1]]].concat(j.more);
        if (currentPlace() === "kenmore") sources.push(["https://www.kenmorewa.gov/government/departments/development-services/permits/accessory-dwelling-units-adus", "Kenmore ADU page"]);
      }
      html += "<h3>Official sources</h3>" + portalBtn(sources[0][0], sources[0][1]);
      if (sources.length > 1) html += chips(sources.slice(1));
      var checks = [
        li("Parcel zoning", "Confirm parcel zoning and whether the attached, detached, or conversion path fits the lot."),
        li("Utility capacity", "Check utility capacity early: water meter and fixture units, sewer or septic, and electrical service."),
        li("Critical areas", "Flag critical areas, steep slopes, and trees before you buy plans."),
        li("Parking and access", "Check parking and site access for construction and for the finished unit."),
        li("Permit portal", "Apply through the official portal and keep the permit number in your project file."),
        li("Contractor check", "Hire only after WA L&I Verify matches the contract legal name.")
      ];
      if (type === "detached") checks.splice(2, 0, li("Detached unit runs", "For a detached unit, plan the foundation and the water, sewer, and power runs from the house or street."));
      html += "<h3>Site &amp; utility checks</h3>" + list(checks);
      html += "<h3>Next steps on the Board</h3>" + chips([["./build-here.html", "What can I build here?"], ["./floor-plan-3d.html", "Floor Plan to 3D"], place.hub, ["./verify-contractor.html", "Verify a contractor"]]);
      html += '<p class="bops-tool__note">Not a fee table, bid, or guarantee of approval. Confirm the live code with the city.</p>';
      out.innerHTML = html;
    }
    Array.prototype.forEach.call(placeBtns, function (b) {
      b.addEventListener("click", function () {
        var k = b.getAttribute("data-bt-place");
        if (k === "other") {
          if (otherBox.hidden) {
            if (place === "seattle" || place === "edmonds") { place = ""; pSel.value = ""; }
            syncPills(true);
            update();
            pSel.focus();
          }
          return;
        }
        place = k;
        syncPills(false);
        update();
      });
    });
    pSel.addEventListener("change", function () {
      place = pSel.value;
      allSel.value = place;
      update();
    });
    allSel.addEventListener("change", function () {
      place = allSel.value;
      var other = place !== "seattle" && place !== "edmonds";
      if (other) pSel.value = place;
      syncPills(other);
      update();
    });
    tSel.addEventListener("change", update);
    syncPills(false);
    update();
  }

  /* ------------------------------------------------------------------ */
  /* 5. Addition Site-Plan & Permit Readiness Checklist                  */
  /* ------------------------------------------------------------------ */
  var SITE_ITEMS = [
    ["survey", "Boundary or topographic survey", "A survey maps boundaries, easements, topography, and existing structures."],
    ["lines", "Property lines and setbacks marked", "Show property lines, easements, and the setbacks that apply to the addition."],
    ["coverage", "Lot coverage and impervious surface", "Include the existing and proposed building footprint, driveway, and patio areas."],
    ["eca", "Environmentally critical areas", "Flag steep slopes, wetlands, streams, or shoreline areas on or near the lot."],
    ["trees", "Tree protection", "Note significant trees and any tree protection the city requires during construction."],
    ["utilities", "Utility and sewer locates", "Locate water, sewer or septic, power, and gas before design freeze."],
    ["asbuilt", "As-built drawings of the existing house", "Existing floor plans and elevations help show what changes."],
    ["drainage", "Drainage and stormwater path", "Show where roof and site water goes after the addition."],
    ["portal", "Permit portal and jurisdiction confirmed", "Confirm which city or county permits the parcel."]
  ];

  function renderSitePlan(root) {
    root.innerHTML =
      '<div class="bops-tool">' +
      '<p class="bops-tool__eyebrow">Interactive tool · Site-plan prep</p>' +
      '<h2 class="bops-tool__title" id="' + root.id + '-h">Addition Site-Plan &amp; Permit Readiness Checklist</h2>' +
      '<p class="bops-tool__lead">Tick each site-plan item as you gather it. Track readiness, see who usually prepares residential addition site plans, and copy the checklist to share with your designer or contractor.</p>' +
      '<div class="bops-tool__grid bops-tool__grid--split"><fieldset class="bops-tool__checks" data-bt-items><legend>Site-plan items</legend>' +
      SITE_ITEMS.map(function (s) { return check(nextId("bt-site"), "site", s[0], s[1], s[2], false); }).join("") +
      '</fieldset><div class="bops-tool__result" aria-live="polite" data-bt-out></div></div>' +
      statusBar("data-bt-bar-copy", "Copy checklist") + "</div>";
    var fieldset = root.querySelector("[data-bt-items]"), out = root.querySelector("[data-bt-out]");
    function checked() {
      var m = {};
      Array.prototype.forEach.call(fieldset.querySelectorAll("input[type=checkbox]"), function (c) { m[c.value] = c.checked; });
      return m;
    }
    function text() {
      var m = checked(), n = 0;
      var lines = ["Addition site-plan prep checklist (Board of Project Stewardship)", ""];
      SITE_ITEMS.forEach(function (s) { if (m[s[0]]) n++; lines.push((m[s[0]] ? "[x] " : "[ ] ") + s[1] + " — " + s[2]); });
      lines.push("", "Readiness: " + n + "/" + SITE_ITEMS.length + " items gathered");
      lines.push("Confirm site-plan requirements with the permit office for your parcel. This checklist is not a permit document.");
      return lines.join("\n");
    }
    function update() {
      var m = checked(), n = 0, open = [];
      SITE_ITEMS.forEach(function (s) { if (m[s[0]]) n++; else open.push(s[1]); });
      var total = SITE_ITEMS.length;
      var html = '<p class="bops-tool__result-label">Site-plan readiness</p>' +
        '<p class="bops-tool__tier bops-tool__score">' + n + "/" + total + " items gathered</p>" +
        '<div class="bops-tool__meter" role="progressbar" aria-valuemin="0" aria-valuemax="' + total + '" aria-valuenow="' + n + '" aria-label="Site-plan readiness"><span style="width:' + Math.round(n / total * 100) + '%"></span></div>';
      html += open.length ? "<h3>Still to gather</h3>" + list(open.map(esc)) : '<p class="bops-tool__ok">Every item is ticked. Confirm the submittal checklist with your permit office before applying.</p>';
      html += "<h3>Who prepares residential addition site plans?</h3>" + list([
        li("Design-build contractors", "Design-build general contractors often prepare the site plan as part of the addition drawings."),
        li("Architects and designers", "Architects and residential designers prepare site plans with the floor plans and elevations."),
        li("Land surveyors", "Licensed land surveyors prepare boundary and topographic surveys when property lines, easements, or grades must be established."),
        li("Specialist consultants", "Civil engineers, critical-area consultants, or arborists may be added when drainage, critical areas, or trees are involved.")
      ]);
      html += actionRow("Copy Site-Plan Prep Checklist", true) +
        '<p class="bops-tool__status" role="status" data-bt-status></p><div data-bt-fallback></div>';
      setBar(root, n + "/" + total + " gathered");
      html += "<h3>Next steps</h3>" + chips([["./build-here.html", "What can I build here?"], ["./floor-plan-3d.html", "Floor Plan to 3D"], ["./permits.html#bops-tool-permit-finder", "Permit Portal Finder"], ["./verify-contractor.html", "Verify a contractor"]]);
      html += '<div class="bops-tool__cta">Board #1 ranked design-build listing: <a href="' + PPG + '" target="_blank" rel="noopener">Pacific Pro Group</a>. Compare the <a href="./additions.html#rankings">home additions directory</a> and verify every bidder at WA L&amp;I.</div>';
      out.innerHTML = html;
    }
    fieldset.addEventListener("change", update);
    out.addEventListener("click", function (e) {
      var t = e.target.closest("button");
      if (!t) return;
      if (t.hasAttribute("data-bt-copy")) copyText(text(), out.querySelector("[data-bt-status]"), out.querySelector("[data-bt-fallback]"), t);
      if (t.hasAttribute("data-bt-share")) shareOrPrint(root, "Addition site-plan prep checklist", text(), out.querySelector("[data-bt-status]"));
      if (t.hasAttribute("data-bt-print")) printTool(root);
      if (t.hasAttribute("data-bt-reset")) {
        Array.prototype.forEach.call(fieldset.querySelectorAll("input[type=checkbox]"), function (c) { c.checked = false; });
        update();
      }
    });
    root.addEventListener("click", function (e) {
      var b = e.target.closest("[data-bt-bar-copy]");
      if (!b) return;
      copyText(text(), out.querySelector("[data-bt-status]"), out.querySelector("[data-bt-fallback]"));
      var label = b.textContent;
      b.textContent = "Copied \u2713";
      setTimeout(function () { b.textContent = label; }, 2200);
      jumpTo(out.querySelector("[data-bt-status]"));
    });
    update();
  }

  function renderLink(root) {
    root.innerHTML =
      '<div class="bops-tool bops-tool--link">' +
      '<p class="bops-tool__eyebrow">Related checklist</p>' +
      '<h2 class="bops-tool__title" id="' + root.id + '-h">Planning a home addition?</h2>' +
      "<p>Use the Addition Site-Plan &amp; Permit Readiness Checklist to gather the survey, property lines, lot coverage, critical areas, trees, utility locates, and as-built drawings before you apply.</p>" +
      chips([["./additions.html#bops-tool-site-plan", "Open the addition site-plan checklist"], ["./floor-plan-3d.html", "Floor Plan to 3D"], ["./permits.html#bops-tool-permit-finder", "Permit Portal Finder"]]) +
      "</div>";
  }

  var RENDERERS = {
    "permit-finder": renderPermitFinder,
    "scope-planner": renderScopePlanner,
    "verify-helper": renderVerify,
    "adu-rules": renderAdu,
    "site-plan": renderSitePlan,
    "site-plan-link": renderLink
  };

  function init() {
    var mounts = document.querySelectorAll("[data-board-tool]");
    Array.prototype.forEach.call(mounts, function (root) {
      var fn = RENDERERS[root.getAttribute("data-board-tool")];
      if (!fn || root.getAttribute("data-bt-ready") === "1") return;
      try {
        fn(root);
        root.setAttribute("data-bt-ready", "1");
      } catch (e) {
        if (window.console) console.error("Board tool failed", e);
      }
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
