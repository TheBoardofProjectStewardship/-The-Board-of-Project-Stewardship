/*! Pacific Pro Group feasibility study tool, build 20261202b. Concept floor engine plus study tool. No network calls except public map services. */
(function () {
"use strict";
/* plan-floors.js (concept floor plan engine, no network calls) */
/*!
 * plan-floors.js
 * Concept floor plan generator for the Pacific Pro Group feasibility study.
 *
 * Plain ES2020, no build step, no dependencies. Works as a classic script
 * (exposes window.PlanFloors and the legacy renderConceptFloorSheets(study))
 * and as a CommonJS module.
 *
 * Pipeline
 *   1. Rotate the mapped outline so the street side faces the bottom of the
 *      sheet, then square it onto a half foot grid.
 *   2. Split the outline into wings and zone them: garage at the street side,
 *      living wing, sleeping wing.
 *   3. Fill each zone from room templates (bands of rooms, a hall, an entry),
 *      try several variants and keep the best scoring one.
 *   4. Connect rooms with doors and openings, add windows, fixtures,
 *      furniture, porch, deck and dimension strings.
 *   5. Draw black ink SVG plans and wrap them in two sheets:
 *      EXISTING concept layout and PROPOSED concept layout.
 *
 * Every sheet is labeled CONCEPT LAYOUT, NOT EXISTING CONDITIONS, VERIFY ON SITE.
 *
 * Usage
 *   <link rel="stylesheet" href="plan-floors.css">
 *   <div id="floor-sheets"></div>
 *   <script src="plan-floors.js"><\/script>
 *   <script>
 *     PlanFloors.mount('#floor-sheets', {
 *       footprint: [[0, 0], [58, 0], [58, 28], [0, 28]],        // feet, x east, y north
 *       stories: 1, beds: 3, baths: 2, livingSqFt: 1180,
 *       city: 'Edmonds', state: 'WA', front: 'S',
 *       proposed: { type: 'addition', polygon: [[26, 28], [54, 28], [54, 46], [26, 46]] }
 *     });
 *   <\/script>
 *
 * API
 *   PlanFloors.render(input, options)          HTML string with both sheets
 *   PlanFloors.renderSheets(input, options)    { html, sheets: [{ key, title, html, plans, overview, areaData }], model }
 *   PlanFloors.mount(target, input, options)   renderSheets, plus the HTML written into target (selector or element)
 *   renderConceptFloorSheets(study, options)   HTML string from the study object the earlier version used
 *
 * Input (lengths in feet; a polygon is an array of [x, y] or { x, y })
 *   footprint          building outline from the map, required (also read from polygon or outline)
 *   stories, beds, baths, livingSqFt
 *                      public record values; any of them may be missing
 *   garage             bays 0 to 3, or false; left out, it follows footprint minus living area
 *   city, state        title block text (state falls back to WA)
 *   front              street side: 'N', 'S', 'E', 'W', a bearing in degrees, a point, or an edge { a, b };
 *                      left out, the long side is drawn toward the bottom of the sheet
 *   envelope, lot      setback envelope and lot outline for the site key plan
 *   yDown              true when y grows toward the south (screen style coordinates)
 *   proposed           { type: 'addition', polygon, stories }
 *                      { type: 'second-story', areaSqFt } or { type: 'second-story', polygon }
 *                      { type: 'adu', polygon }
 *                      optional on each: areaSqFt, costRange, timeline
 *                      shorthands: addition: polygon, secondStory: true or { areaSqFt }, adu: polygon
 *
 * Options
 *   porch, deck, furniture, cars, dims, scaleBar, keyPlan
 *                      false leaves that element out
 *   proposedWhenNone   false gives only the EXISTING sheet when the input has no proposal
 *   logoUrl, logoHtml  replace the built in title block mark
 *   footer(title)      returns custom title block HTML
 *   city, state        title block text when the input has none
 *
 * Planning ranges ($400 to $700 per sq ft) are printed for additions and
 * second stories only.
 */
(function (root, factory) {
  'use strict';
  var api = factory();
  if (typeof module === 'object' && module && module.exports) { module.exports = api; }
  if (root) {
    root.PlanFloors = api;
    root.renderConceptFloorSheets = api.renderConceptFloorSheets;
    root.inferConceptProgram = api.inferConceptProgram;
    root.packConceptLayout = api.packConceptLayout;
    root.renderFloorPlanSvg = api.renderFloorPlanSvg;
    if (typeof root.CPT_DISCLAIMER === 'undefined') {
      try { root.CPT_DISCLAIMER = api.DISCLAIMER; } catch (e) { /* read only global, ignore */ }
    }
  }
})(typeof globalThis !== 'undefined' ? globalThis : (typeof window !== 'undefined' ? window : this), function () {
  'use strict';

  /* ====================================================================== *
   *  1. Constants and small helpers
   * ====================================================================== */

  const VERSION = '2.3.0';
  const DISCLAIMER = 'CONCEPT LAYOUT, NOT EXISTING CONDITIONS, VERIFY ON SITE';
  const PRICE_LOW = 400;            // planning range, dollars per sq ft
  const PRICE_HIGH = 700;           // additions and second stories only

  const G = 2;                      // grid cells per foot (half foot grid)
  const cl = (f) => Math.round(f * G);   // feet to cells
  const ft = (c) => c / G;               // cells to feet
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const num = (v) => (typeof v === 'number' && isFinite(v) ? v : (typeof v === 'string' && v.trim() !== '' && isFinite(Number(v)) ? Number(v) : null));

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  /* Visible text safety net for wording that arrives from the host page:
     long dashes become plain words or hyphens, and wording the brand does
     not use is dropped or swapped for neutral wording. The patterns are
     assembled from pieces so this file never spells them out. */
  const LONG_DASH = '\u2012\u2013\u2014\u2015';
  const CLEAN_RULES = [
    [new RegExp('(\\d)\\s*[' + LONG_DASH + ']\\s*(?=[\\d$])', 'g'), '$1 to '],
    [new RegExp('\\s*[\u2014\u2015]\\s*', 'g'), ', '],
    [new RegExp('[\u2012\u2013]', 'g'), '-'],
    [new RegExp('tear' + '[\\s-]?' + 'downs?', 'gi'), 'removal'],
    [new RegExp('demo' + 'lition', 'gi'), 'removal'],
    [new RegExp('\\b' + 'A' + 'I' + '\\b[ -]?', 'g'), ''],
    [/\s{2,}/g, ' ']
  ];
  function clean(s) {
    let out = String(s == null ? '' : s);
    for (const rule of CLEAN_RULES) out = out.replace(rule[0], rule[1]);
    return out.trim();
  }

  function fmtFtIn(feet) {
    if (!isFinite(feet)) return '';
    let inches = Math.round(Math.abs(feet) * 12);
    const f = Math.floor(inches / 12);
    inches -= f * 12;
    return f + "'-" + inches + '"';
  }
  function fmtInt(n) { return isFinite(n) ? Math.round(n).toLocaleString('en-US') : ''; }
  function fmtSf(n) { return isFinite(n) ? fmtInt(n) + ' sf' : ''; }
  function fmtMoney(n) { return '$' + fmtInt(Math.round(n / 1000) * 1000); }
  function fmtCount(n) { return (Math.round(n * 2) / 2).toString(); }

  let UID = 0;
  function nextUid(prefix) { UID += 1; return (prefix || 'pf') + UID.toString(36); }

  /* ====================================================================== *
   *  2. Polygon helpers
   * ====================================================================== */

  function normRing(arr) {
    if (!Array.isArray(arr) || !arr.length) return null;
    if (Array.isArray(arr[0]) && Array.isArray(arr[0][0])) arr = arr[0];   // nested ring
    const out = [];
    for (const p of arr) {
      let x, y;
      if (Array.isArray(p)) { x = Number(p[0]); y = Number(p[1]); }
      else if (p && typeof p === 'object') { x = Number(p.x); y = Number(p.y); }
      if (!isFinite(x) || !isFinite(y)) continue;
      const q = out[out.length - 1];
      if (q && Math.hypot(q.x - x, q.y - y) < 0.05) continue;
      out.push({ x: x, y: y });
    }
    if (out.length > 1 && Math.hypot(out[0].x - out[out.length - 1].x, out[0].y - out[out.length - 1].y) < 0.05) out.pop();
    return out.length >= 3 ? out : null;
  }

  function onePoint(p) {
    if (Array.isArray(p) && isFinite(Number(p[0])) && isFinite(Number(p[1]))) return { x: Number(p[0]), y: Number(p[1]) };
    if (p && typeof p === 'object' && isFinite(Number(p.x)) && isFinite(Number(p.y))) return { x: Number(p.x), y: Number(p.y) };
    return null;
  }

  function polyArea(p) {
    let a = 0;
    for (let i = 0; i < p.length; i++) { const q = p[(i + 1) % p.length]; a += p[i].x * q.y - q.x * p[i].y; }
    return a / 2;
  }

  function polyCentroid(p) {
    let a = 0, cx = 0, cy = 0;
    for (let i = 0; i < p.length; i++) {
      const q = p[(i + 1) % p.length];
      const k = p[i].x * q.y - q.x * p[i].y;
      a += k; cx += (p[i].x + q.x) * k; cy += (p[i].y + q.y) * k;
    }
    if (Math.abs(a) < 1e-6) {
      let sx = 0, sy = 0;
      for (const v of p) { sx += v.x; sy += v.y; }
      return { x: sx / p.length, y: sy / p.length };
    }
    return { x: cx / (3 * a), y: cy / (3 * a) };
  }

  function ptInPoly(x, y, p) {
    let ins = false;
    for (let i = 0, j = p.length - 1; i < p.length; j = i++) {
      const xi = p[i].x, yi = p[i].y, xj = p[j].x, yj = p[j].y;
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) ins = !ins;
    }
    return ins;
  }

  function polyBounds(p) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const v of p) { if (v.x < x0) x0 = v.x; if (v.y < y0) y0 = v.y; if (v.x > x1) x1 = v.x; if (v.y > y1) y1 = v.y; }
    return { x0: x0, y0: y0, x1: x1, y1: y1, w: x1 - x0, h: y1 - y0 };
  }

  function closestOnSeg(p, a, b) {
    const dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy;
    if (d2 < 1e-9) return { x: a.x, y: a.y };
    const t = clamp(((p.x - a.x) * dx + (p.y - a.y) * dy) / d2, 0, 1);
    return { x: a.x + t * dx, y: a.y + t * dy };
  }

  /* ====================================================================== *
   *  3. Drawing frame: street side down, walls square to the sheet
   * ====================================================================== */

  /* Direction from the building toward the street, in screen space
     (x right, y down). Accepts a street edge {a, b}, a point, a vector
     {dx, dy}, a compass word or a bearing in degrees clockwise from north. */
  function frontVector(front, fp, toScreen) {
    if (front == null) return null;
    if (typeof front === 'number' && isFinite(front)) {
      const b = front * Math.PI / 180;
      return { x: Math.sin(b), y: -Math.cos(b) };
    }
    if (typeof front === 'string') {
      const m = { N: [0, -1], S: [0, 1], E: [1, 0], W: [-1, 0], NE: [1, -1], NW: [-1, -1], SE: [1, 1], SW: [-1, 1] }[front.trim().toUpperCase()];
      if (!m) return null;
      const l = Math.hypot(m[0], m[1]);
      return { x: m[0] / l, y: m[1] / l };
    }
    if (typeof front !== 'object') return null;
    const c = polyCentroid(fp);
    let v = null, target = null;
    const a = onePoint(front.a), b = onePoint(front.b);
    if (a && b) target = closestOnSeg(c, a, b);
    else if (onePoint(front.mid)) target = onePoint(front.mid);
    else if (isFinite(Number(front.dx)) && isFinite(Number(front.dy))) {
      const s0 = toScreen({ x: 0, y: 0 }), s1 = toScreen({ x: Number(front.dx), y: Number(front.dy) });
      v = { x: s1.x - s0.x, y: s1.y - s0.y };
    } else if (onePoint(front)) target = onePoint(front);
    if (target) { const sc = toScreen(c), st = toScreen(target); v = { x: st.x - sc.x, y: st.y - sc.y }; }
    if (!v) return null;
    const l = Math.hypot(v.x, v.y);
    return l > 1e-6 ? { x: v.x / l, y: v.y / l } : null;
  }

  function buildFrame(fp, front, opts) {
    const yDown = !!(opts && opts.yDown);
    const toScreen = (p) => ({ x: p.x, y: yDown ? p.y : -p.y });
    const sp = fp.map(toScreen);
    // dominant wall direction, modulo 90 degrees
    let C = 0, S = 0;
    for (let i = 0; i < sp.length; i++) {
      const a = sp[i], b = sp[(i + 1) % sp.length];
      const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy);
      if (len < 0.5) continue;
      const ang = Math.atan2(dy, dx);
      C += len * Math.cos(4 * ang); S += len * Math.sin(4 * ang);
    }
    const alpha = Math.atan2(S, C) / 4;
    const c = polyCentroid(sp);
    const rotV = (v, t) => ({ x: v.x * Math.cos(t) - v.y * Math.sin(t), y: v.x * Math.sin(t) + v.y * Math.cos(t) });
    const base = -alpha;
    const f = frontVector(front, fp, toScreen);
    let k = 0;
    if (f) {
      let best = -Infinity;
      for (let i = 0; i < 4; i++) {
        const r = rotV(f, base + i * Math.PI / 2);
        if (r.y > best + 1e-9) { best = r.y; k = i; }
      }
    } else {
      const b = polyBounds(sp.map((p) => rotV({ x: p.x - c.x, y: p.y - c.y }, base)));
      if (b.h > b.w * 1.12) k = 1;
    }
    const theta = base + k * Math.PI / 2;
    const toLocal = (p) => { const s = toScreen(p); return rotV({ x: s.x - c.x, y: s.y - c.y }, theta); };
    return {
      theta: theta,
      frontKnown: !!f,
      toLocal: toLocal,
      north: { x: Math.sin(theta), y: -Math.cos(theta) }   // screen north after rotation
    };
  }

  /* ====================================================================== *
   *  4. Half foot grid: raster, squaring, cleanup
   * ====================================================================== */

  function makeGrid(bounds) {
    const pad = 3;
    const ox = Math.floor(bounds.x0) - pad, oy = Math.floor(bounds.y0) - pad;
    const W = (Math.ceil(bounds.x1) + pad - ox) * G, H = (Math.ceil(bounds.y1) + pad - oy) * G;
    return { ox: ox, oy: oy, W: W, H: H };
  }

  function rasterize(pts, g) {
    const m = new Uint8Array(g.W * g.H);
    const n = pts.length;
    for (let gy = 0; gy < g.H; gy++) {
      const y = g.oy + (gy + 0.5) / G;
      const xs = [];
      for (let i = 0, j = n - 1; i < n; j = i++) {
        const a = pts[i], b = pts[j];
        if ((a.y > y) !== (b.y > y)) xs.push(a.x + (y - a.y) * (b.x - a.x) / (b.y - a.y));
      }
      xs.sort((p, q) => p - q);
      for (let k = 0; k + 1 < xs.length; k += 2) {
        const x0 = Math.max(0, Math.ceil((xs[k] - g.ox) * G - 0.5));
        const x1 = Math.min(g.W - 1, Math.floor((xs[k + 1] - g.ox) * G - 0.5));
        for (let gx = x0; gx <= x1; gx++) m[gy * g.W + gx] = 1;
      }
    }
    return m;
  }

  function clusterVals(list, tol) {
    list.sort((a, b) => a.v - b.v);
    const groups = [];
    let cur = null;
    for (const e of list) {
      if (!cur || e.v - cur.first > tol) { cur = { first: e.v, sum: 0, w: 0, best: e }; groups.push(cur); }
      cur.sum += e.v * e.w; cur.w += e.w;
      if (e.w > cur.best.w) cur.best = e;
    }
    const vals = groups.map((c) => (c.best.w >= 0.6 * c.w ? c.best.v : c.sum / c.w)).map((v) => Math.round(v * G) / G);
    const out = [];
    for (const v of vals) if (!out.length || v - out[out.length - 1] > 1e-6) out.push(v);
    return out;
  }

  /* Square a mapped outline: wall lines are clustered, then each cell of the
     resulting coarse lattice is kept when most of it lies inside the outline. */
  function squareOutline(pts, g, anchorsX, anchorsY) {
    const TOL = 3;
    const vx = [], hy = [];
    const b = polyBounds(pts);
    for (let i = 0; i < pts.length; i++) {
      const p = pts[i], q = pts[(i + 1) % pts.length];
      const dx = q.x - p.x, dy = q.y - p.y, len = Math.hypot(dx, dy);
      if (len < 0.3) continue;
      if (Math.abs(dx) >= Math.abs(dy)) hy.push({ v: (p.y + q.y) / 2, w: len });
      else vx.push({ v: (p.x + q.x) / 2, w: len });
    }
    vx.push({ v: b.x0, w: 0.01 }, { v: b.x1, w: 0.01 });
    hy.push({ v: b.y0, w: 0.01 }, { v: b.y1, w: 0.01 });
    (anchorsX || []).forEach((v) => vx.push({ v: v, w: 1000 }));
    (anchorsY || []).forEach((v) => hy.push({ v: v, w: 1000 }));
    const X = clusterVals(vx, TOL), Y = clusterVals(hy, TOL);
    const m = new Uint8Array(g.W * g.H);
    for (let j = 0; j + 1 < Y.length; j++) {
      for (let i = 0; i + 1 < X.length; i++) {
        const x0 = X[i], x1 = X[i + 1], y0 = Y[j], y1 = Y[j + 1];
        if (x1 - x0 < 0.25 || y1 - y0 < 0.25) continue;
        let ins = 0;
        for (let sy = 0; sy < 5; sy++) for (let sx = 0; sx < 5; sx++) {
          if (ptInPoly(x0 + (sx + 0.5) / 5 * (x1 - x0), y0 + (sy + 0.5) / 5 * (y1 - y0), pts)) ins++;
        }
        if (ins < 13) continue;
        const cx0 = clamp(Math.round((x0 - g.ox) * G), 0, g.W), cx1 = clamp(Math.round((x1 - g.ox) * G), 0, g.W);
        const cy0 = clamp(Math.round((y0 - g.oy) * G), 0, g.H), cy1 = clamp(Math.round((y1 - g.oy) * G), 0, g.H);
        for (let y = cy0; y < cy1; y++) m.fill(1, y * g.W + cx0, y * g.W + cx1);
      }
    }
    return m;
  }

  function countCells(m) { let n = 0; for (let i = 0; i < m.length; i++) n += m[i]; return n; }

  /* Morphological opening with a k by k square: the union of every k by k
     square that fits inside the mask. Removes fins thinner than k cells. */
  function openMask(m, W, H, k) {
    const I = new Int32Array((W + 1) * (H + 1));
    for (let y = 0; y < H; y++) {
      let row = 0;
      for (let x = 0; x < W; x++) {
        row += m[y * W + x];
        I[(y + 1) * (W + 1) + x + 1] = I[y * (W + 1) + x + 1] + row;
      }
    }
    const D = new Int32Array((W + 1) * (H + 1));
    for (let y = 0; y + k <= H; y++) {
      for (let x = 0; x + k <= W; x++) {
        const s = I[(y + k) * (W + 1) + x + k] - I[y * (W + 1) + x + k] - I[(y + k) * (W + 1) + x] + I[y * (W + 1) + x];
        if (s === k * k) {
          D[y * (W + 1) + x]++; D[y * (W + 1) + x + k]--;
          D[(y + k) * (W + 1) + x]--; D[(y + k) * (W + 1) + x + k]++;
        }
      }
    }
    const out = new Uint8Array(W * H);
    const acc = new Int32Array((W + 1) * (H + 1));
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        const v = D[y * (W + 1) + x] + (y > 0 ? acc[(y - 1) * (W + 1) + x] : 0) + (x > 0 ? acc[y * (W + 1) + x - 1] : 0) - (x > 0 && y > 0 ? acc[(y - 1) * (W + 1) + x - 1] : 0);
        acc[y * (W + 1) + x] = v;
        if (v > 0) out[y * W + x] = 1;
      }
    }
    return out;
  }

  /* Closing: fills notches narrower than k cells. */
  function closeMask(m, W, H, k) {
    const W2 = W + 2 * k, H2 = H + 2 * k;
    const inv = new Uint8Array(W2 * H2).fill(1);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (m[y * W + x]) inv[(y + k) * W2 + x + k] = 0;
    const op = openMask(inv, W2, H2, k);
    const out = new Uint8Array(W * H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (!op[(y + k) * W2 + x + k]) out[y * W + x] = 1;
    return out;
  }

  function components(m, W, H) {
    const lab = new Int32Array(W * H).fill(-1);
    const sizes = [];
    const stack = [];
    for (let s = 0; s < W * H; s++) {
      if (!m[s] || lab[s] >= 0) continue;
      const id = sizes.length;
      let n = 0;
      lab[s] = id; stack.push(s);
      while (stack.length) {
        const c = stack.pop(); n++;
        const x = c % W, y = (c - x) / W;
        if (x > 0 && m[c - 1] && lab[c - 1] < 0) { lab[c - 1] = id; stack.push(c - 1); }
        if (x < W - 1 && m[c + 1] && lab[c + 1] < 0) { lab[c + 1] = id; stack.push(c + 1); }
        if (y > 0 && m[c - W] && lab[c - W] < 0) { lab[c - W] = id; stack.push(c - W); }
        if (y < H - 1 && m[c + W] && lab[c + W] < 0) { lab[c + W] = id; stack.push(c + W); }
      }
      sizes.push(n);
    }
    return { lab: lab, sizes: sizes };
  }

  function largestComponent(m, W, H) {
    const c = components(m, W, H);
    if (c.sizes.length <= 1) return m;
    let bi = 0;
    for (let i = 1; i < c.sizes.length; i++) if (c.sizes[i] > c.sizes[bi]) bi = i;
    const out = new Uint8Array(W * H);
    for (let i = 0; i < W * H; i++) if (c.lab[i] === bi) out[i] = 1;
    return out;
  }

  function fillHoles(m, W, H) {
    const inv = new Uint8Array(W * H);
    for (let i = 0; i < W * H; i++) inv[i] = m[i] ? 0 : 1;
    const c = components(inv, W, H);
    const edge = new Set();
    for (let x = 0; x < W; x++) { if (inv[x]) edge.add(c.lab[x]); if (inv[(H - 1) * W + x]) edge.add(c.lab[(H - 1) * W + x]); }
    for (let y = 0; y < H; y++) { if (inv[y * W]) edge.add(c.lab[y * W]); if (inv[y * W + W - 1]) edge.add(c.lab[y * W + W - 1]); }
    const out = m.slice();
    for (let i = 0; i < W * H; i++) if (inv[i] && !edge.has(c.lab[i])) out[i] = 1;
    return out;
  }

  /* Outline polygon (local feet) to a clean, squared cell mask. */
  function outlineToMask(pts, g, anchors) {
    const K = cl(4);
    const target = Math.abs(polyArea(pts)) * G * G;
    const tidy = (m) => fillHoles(largestComponent(openMask(closeMask(m, g.W, g.H, K), g.W, g.H, K), g.W, g.H), g.W, g.H);
    const raw = rasterize(pts, g);
    let m = tidy(squareOutline(pts, g, anchors && anchors.x, anchors && anchors.y));
    let n = countCells(m), ok = false;
    if (n > 0 && target > 0) {
      let inter = 0;
      for (let i = 0; i < m.length; i++) if (m[i] && raw[i]) inter++;
      ok = n / target > 0.8 && n / target < 1.25 && inter / n > 0.8;
    }
    if (!ok) {
      m = tidy(raw);
      n = countCells(m);
      if (n < target * 0.5) {           // thin or tiny shape: fall back to its bounding box
        const b = polyBounds(pts);
        m = new Uint8Array(g.W * g.H);
        const x0 = clamp(Math.round((b.x0 - g.ox) * G), 0, g.W), x1 = clamp(Math.round((b.x1 - g.ox) * G), 0, g.W);
        const y0 = clamp(Math.round((b.y0 - g.oy) * G), 0, g.H), y1 = clamp(Math.round((b.y1 - g.oy) * G), 0, g.H);
        for (let y = y0; y < y1; y++) m.fill(1, y * g.W + x0, y * g.W + x1);
      }
    }
    return m;
  }

  function maskBounds(m, W, H) {
    let x0 = W, y0 = H, x1 = -1, y1 = -1;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (m[y * W + x]) {
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
    }
    if (x1 < 0) return null;
    return { x0: x0, y0: y0, x1: x1 + 1, y1: y1 + 1, w: x1 + 1 - x0, h: y1 + 1 - y0 };
  }

  /* ====================================================================== *
   *  5. Wings: split a squared outline into large rectangles
   * ====================================================================== */

  function breakpoints(m, W, H) {
    const xs = [], ys = [];
    for (let x = 0; x <= W; x++) {
      let brk = false;
      for (let y = 0; y < H && !brk; y++) {
        const a = x > 0 ? m[y * W + x - 1] : 0, b = x < W ? m[y * W + x] : 0;
        if (a !== b) brk = true;
      }
      if (brk) xs.push(x);
    }
    for (let y = 0; y <= H; y++) {
      let brk = false;
      for (let x = 0; x < W && !brk; x++) {
        const a = y > 0 ? m[(y - 1) * W + x] : 0, b = y < H ? m[y * W + x] : 0;
        if (a !== b) brk = true;
      }
      if (brk) ys.push(y);
    }
    return { xs: xs, ys: ys };
  }

  /* Greedy largest rectangle extraction on the lattice of outline corners. */
  function decompose(mask, W, H, minDim, minArea, maxCount) {
    const work = mask.slice();
    const rects = [];
    for (let iter = 0; iter < (maxCount || 10); iter++) {
      const bp = breakpoints(work, W, H);
      const xs = bp.xs, ys = bp.ys, nx = xs.length - 1, ny = ys.length - 1;
      if (nx < 1 || ny < 1) break;
      const P = new Int32Array((nx + 1) * (ny + 1));
      for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
        const occ = work[ys[j] * W + xs[i]] ? 1 : 0;
        P[(j + 1) * (nx + 1) + i + 1] = occ + P[j * (nx + 1) + i + 1] + P[(j + 1) * (nx + 1) + i] - P[j * (nx + 1) + i];
      }
      let best = null;
      for (let i0 = 0; i0 < nx; i0++) for (let i1 = i0; i1 < nx; i1++) {
        const w = xs[i1 + 1] - xs[i0];
        for (let j0 = 0; j0 < ny; j0++) for (let j1 = j0; j1 < ny; j1++) {
          const cnt = (i1 - i0 + 1) * (j1 - j0 + 1);
          const s = P[(j1 + 1) * (nx + 1) + i1 + 1] - P[j0 * (nx + 1) + i1 + 1] - P[(j1 + 1) * (nx + 1) + i0] + P[j0 * (nx + 1) + i0];
          if (s !== cnt) break;
          const h = ys[j1 + 1] - ys[j0];
          if (w < minDim || h < minDim || w * h < minArea) continue;
          const score = w * h * (w >= h ? 1.06 : 1);
          if (!best || score > best.score) best = { score: score, x0: xs[i0], y0: ys[j0], x1: xs[i1 + 1], y1: ys[j1 + 1] };
        }
      }
      if (!best) break;
      rects.push({ x0: best.x0, y0: best.y0, x1: best.x1, y1: best.y1 });
      for (let y = best.y0; y < best.y1; y++) work.fill(0, y * W + best.x0, y * W + best.x1);
    }
    return { rects: rects, rest: work };
  }

  const rw = (r) => r.x1 - r.x0;
  const rh = (r) => r.y1 - r.y0;
  const rarea = (r) => (r.x1 - r.x0) * (r.y1 - r.y0);
  const rectSf = (r) => rarea(r) / (G * G);

  /* Length of the shared border between two rectangles (cells), 0 if apart. */
  function rectContact(a, b) {
    if (a.x1 === b.x0 || b.x1 === a.x0) return Math.max(0, Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0));
    if (a.y1 === b.y0 || b.y1 === a.y0) return Math.max(0, Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0));
    return 0;
  }

  /* ====================================================================== *
   *  6. Program: stories, bedrooms, baths, garage
   * ====================================================================== */

  const GARAGE_SF = [0, 264, 462, 720];      // typical garage area by bay count

  function buildProgram(input, footprintSf) {
    const living0 = num(input.livingSqFt != null ? input.livingSqFt : (input.livingSf != null ? input.livingSf : input.living));
    const livingKnown = living0 != null && living0 > 0;
    const st0 = num(input.stories);
    const storiesKnown = st0 != null && st0 > 0;
    let stories = storiesKnown ? st0 : ((livingKnown && footprintSf > 600 && living0 > footprintSf * 1.2) ? 2 : 1);
    const levels = stories >= 1.5 ? 2 : 1;

    // garage bays
    let bays = null;
    const gIn = input.garage, gSf = num(input.garageSqFt);
    if (gIn === false || gIn === 'none') bays = 0;
    else if (typeof gIn === 'number' && isFinite(gIn)) bays = clamp(Math.round(gIn), 0, 3);
    else if (gSf != null) bays = gSf < 150 ? 0 : gSf < 330 ? 1 : gSf < 640 ? 2 : 3;
    const garageKnown = bays != null;
    if (bays == null) {
      if (livingKnown) {
        const spare = footprintSf - (levels === 1 ? living0 : living0 * 0.47);
        bays = spare >= 640 ? 3 : spare >= 360 ? 2 : spare >= 200 ? 1 : 0;
      } else if (levels === 1) {
        bays = footprintSf >= 3600 ? 3 : footprintSf >= 1500 ? 2 : footprintSf >= 1150 ? 1 : 0;
      } else {
        bays = footprintSf >= 2400 ? 3 : footprintSf >= 1050 ? 2 : footprintSf >= 800 ? 1 : 0;
      }
    }
    while (bays > 0 && GARAGE_SF[bays] > footprintSf * 0.42) bays--;

    const estLiving = livingKnown ? living0
      : Math.max(200, footprintSf - GARAGE_SF[bays]) + (levels === 2 ? footprintSf * 0.85 : 0);

    const b0 = num(input.beds);
    const bedsKnown = b0 != null && b0 > 0;
    let beds = bedsKnown ? Math.round(b0)
      : (estLiving < 700 ? 1 : estLiving < 1150 ? 2 : estLiving < 2000 ? 3 : 4);
    // most homes here have 2 to 4 bedrooms: an assumed program never goes past 4,
    // and extra floor area goes to living rooms, not more bedrooms
    beds = clamp(beds, 1, bedsKnown ? 6 : 4);
    // small two level houses: the upper floor sets how many bedrooms fit at a
    // real size (about 10 x 11 ft plus closet), so assumed counts follow it
    let upperSf = levels === 2 ? Math.max(0, footprintSf - GARAGE_SF[bays]) : 0;
    if (levels === 2 && !livingKnown && upperSf < 750) upperSf = footprintSf;
    const upperBedCap = levels === 2 ? (upperSf < 560 ? 1 : upperSf < 800 ? 2 : upperSf < 1250 ? 3 : 4) : 6;
    if (!bedsKnown && levels === 2) beds = clamp(Math.min(beds, upperBedCap + (upperSf < 760 ? 1 : 0)), 1, 6);

    const ba0 = num(input.baths);
    const bathsKnown = ba0 != null && ba0 > 0;
    let baths = bathsKnown ? ba0 : (beds <= 1 ? 1 : beds === 2 ? (levels === 2 ? 1.5 : 1) : beds === 3 ? 2 : beds === 4 ? 2.5 : 3);
    baths = clamp(baths, 1, 5);
    let full = Math.floor(baths), half = 0;
    const frac = baths - full;
    if (frac >= 0.7) full += 1; else if (frac >= 0.2) half = 1;
    full = Math.max(1, full);

    return {
      footprintSf: footprintSf, stories: stories, levels: levels, bays: bays, upperSf: upperSf, upperBedCap: upperBedCap,
      storiesNote: storiesKnown && input.storiesSource ? String(input.storiesSource) : null,
      beds: beds, baths: baths, full: full, half: half,
      livingSf: livingKnown ? living0 : null, estLiving: estLiving,
      livingKnown: livingKnown, storiesKnown: storiesKnown, bedsKnown: bedsKnown, bathsKnown: bathsKnown, garageKnown: garageKnown
    };
  }

  /* Split the house program across levels. */
  function levelPrograms(p) {
    if (p.levels === 1) {
      return { main: { kind: 'single', beds: p.beds, full: p.full, powder: p.half > 0, bays: p.bays } };
    }
    const guest = (p.beds >= 5 || (p.upperBedCap && p.beds > p.upperBedCap)) ? 1 : 0;
    const powder = p.half > 0;
    const mainBath = ((!powder && p.full >= 2) || (guest && p.full >= 3)) ? 1 : 0;
    return {
      main: { kind: 'main', beds: guest, full: mainBath, powder: powder, bays: p.bays },
      upper: { kind: 'upper', beds: p.beds - guest, full: Math.max(1, p.full - mainBath), powder: false, bays: 0 }
    };
  }

  /* ====================================================================== *
   *  7. Layout: a painted cell grid plus a room list
   * ====================================================================== */

  const NAMES = {
    great: 'Great Rm.', kitchen: 'Kitchen', dining: 'Dining', nook: 'Nook', family: 'Family Rm.', sunroom: 'Sunroom', rec: 'Rec Rm.',
    entry: 'Entry', hall: 'Hall', stair: 'Stair', bed: 'Bdrm.', bath: 'Bath', pwdr: 'Pwdr.', clo: 'Clo.', wic: 'W.I.C.',
    linen: 'Linen', coat: 'Clo.', pantry: 'Pntr.', ldry: 'Ldry', mud: 'Mud', storage: 'Storage', mech: 'Mech.', shop: 'Shop',
    garage: 'Garage', office: 'Office', den: 'Den', bonus: 'Bonus Rm.', loft: 'Loft', sitting: 'Sitting Rm.', exercise: 'Exercise', media: 'Media Rm.', living: 'Living Rm.'
  };

  const NO_GROW = { clo: 1, wic: 1, linen: 1, coat: 1, pantry: 1, stair: 1, pwdr: 1 };

  function Layout(W, H, mask) {
    this.W = W; this.H = H; this.mask = mask;
    this.rid = new Int16Array(W * H).fill(-1);
    this.rooms = [];
    this.newMask = null;      // cells of proposed new construction (hatched)
    this.meta = {};
    this.links = [];
    this.segs = [];
  }

  Layout.prototype.add = function (type, props) {
    const r = Object.assign({ id: this.rooms.length, type: type, name: null, owner: -1, ensuite: -1, n: 0 }, props || {});
    this.rooms.push(r);
    return r;
  };

  Layout.prototype.paint = function (room, x0, y0, x1, y1, onlyFree) {
    if (x1 < x0) { const t = x0; x0 = x1; x1 = t; }
    if (y1 < y0) { const t = y0; y0 = y1; y1 = t; }
    x0 = Math.max(0, x0); y0 = Math.max(0, y0); x1 = Math.min(this.W, x1); y1 = Math.min(this.H, y1);
    const W = this.W, id = room.id, clip = this.clip;
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
      const i = y * W + x;
      if (!this.mask[i]) continue;
      if (clip && !clip[i]) continue;
      if (onlyFree && this.rid[i] >= 0) continue;
      this.rid[i] = id;
    }
  };
  Layout.prototype.paintR = function (room, r, onlyFree) { this.paint(room, r.x0, r.y0, r.x1, r.y1, onlyFree); };

  Layout.prototype.at = function (x, y) {
    if (x < 0 || y < 0 || x >= this.W || y >= this.H) return -1;
    const i = y * this.W + x;
    return this.mask[i] ? this.rid[i] : -1;
  };

  Layout.prototype.clone = function () {
    const L = new Layout(this.W, this.H, this.mask.slice());
    L.rid = this.rid.slice();
    L.rooms = this.rooms.map((r) => Object.assign({}, r, { main: r.main ? Object.assign({}, r.main) : null, bb: r.bb ? Object.assign({}, r.bb) : null }));
    L.newMask = this.newMask ? this.newMask.slice() : null;
    L.meta = JSON.parse(JSON.stringify(this.meta));
    L.links = this.links.map((l) => Object.assign({}, l));
    return L;
  };

  /* Hand floor that no room claimed to the rooms around it. */
  Layout.prototype.absorb = function (pred) {
    const W = this.W, H = this.H, rid = this.rid, mask = this.mask, rooms = this.rooms;
    // leftovers go one rectangle at a time, each whole to the room with the
    // longest wall along it, so room edges stay straight
    const WEIGHT = { hall: 0.6, garage: 0.7, entry: 0.8 };
    const open = new Uint8Array(W * H);
    for (let guard = 0; guard < 6; guard++) {
      let any = 0;
      for (let i = 0; i < W * H; i++) { open[i] = (mask[i] && rid[i] < 0) ? 1 : 0; any += open[i]; }
      if (!any) return;
      let done = 0;
      for (const R of decompose(open, W, H, 1, 1, 24).rects) {
        const tally = {};
        const see = (x, y) => {
          if (x < 0 || y < 0 || x >= W || y >= H || !mask[y * W + x]) return;
          const id = rid[y * W + x];
          if (id < 0) return;
          const r = rooms[id];
          if (NO_GROW[r.type] || (pred && !pred(r))) return;
          tally[id] = (tally[id] || 0) + (WEIGHT[r.type] || 1);
        };
        for (let x = R.x0; x < R.x1; x++) { see(x, R.y0 - 1); see(x, R.y1); }
        for (let y = R.y0; y < R.y1; y++) { see(R.x0 - 1, y); see(R.x1, y); }
        let best = -1, bv = 0;
        for (const k in tally) if (tally[k] > bv) { bv = tally[k]; best = Number(k); }
        if (best < 0) continue;
        for (let y = R.y0; y < R.y1; y++) for (let x = R.x0; x < R.x1; x++) if (rid[y * W + x] < 0 && mask[y * W + x]) rid[y * W + x] = best;
        done++;
      }
      if (!done) break;
    }
    // floor that only touches closets, stairs and the like: flood it from whatever is there
    const q = [];
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x;
      if (!mask[i] || rid[i] < 0) continue;
      if ((x > 0 && mask[i - 1] && rid[i - 1] < 0) || (x < W - 1 && mask[i + 1] && rid[i + 1] < 0) ||
          (y > 0 && mask[i - W] && rid[i - W] < 0) || (y < H - 1 && mask[i + W] && rid[i + W] < 0)) q.push(i);
    }
    let head = 0;
    while (head < q.length) {
      const i = q[head++], x = i % W, y = (i - x) / W, id = rid[i];
      if (x > 0 && mask[i - 1] && rid[i - 1] < 0) { rid[i - 1] = id; q.push(i - 1); }
      if (x < W - 1 && mask[i + 1] && rid[i + 1] < 0) { rid[i + 1] = id; q.push(i + 1); }
      if (y > 0 && mask[i - W] && rid[i - W] < 0) { rid[i - W] = id; q.push(i - W); }
      if (y < H - 1 && mask[i + W] && rid[i + W] < 0) { rid[i + W] = id; q.push(i + W); }
    }
  };

  /* Largest rectangle that fits inside one room (cells). */
  function mainRectOf(L, id, bb) {
    const W = L.W, w = bb.x1 - bb.x0;
    const hgt = new Int32Array(w + 1);
    let best = { x0: bb.x0, y0: bb.y0, x1: bb.x0, y1: bb.y0, a: 0 };
    const st = [];
    for (let y = bb.y0; y < bb.y1; y++) {
      for (let x = 0; x < w; x++) hgt[x] = (L.mask[y * W + bb.x0 + x] && L.rid[y * W + bb.x0 + x] === id) ? hgt[x] + 1 : 0;
      hgt[w] = 0;
      st.length = 0;
      for (let x = 0; x <= w; x++) {
        while (st.length && hgt[st[st.length - 1]] >= hgt[x]) {
          const hh = hgt[st.pop()];
          const left = st.length ? st[st.length - 1] + 1 : 0;
          const a = hh * (x - left);
          if (a > best.a) best = { x0: bb.x0 + left, y0: y + 1 - hh, x1: bb.x0 + x, y1: y + 1, a: a };
        }
        st.push(x);
      }
    }
    return best;
  }

  /* Absorb leftovers, drop stray fragments, measure rooms. */
  Layout.prototype.settle = function () {
    const W = this.W, H = this.H;
    this.absorb();
    for (let round = 0; round < 3; round++) {
      // connected pieces per room: keep the largest piece of each room
      const lab = new Int32Array(W * H).fill(-1);
      const pieces = [];
      const stack = [];
      for (let s = 0; s < W * H; s++) {
        if (!this.mask[s] || this.rid[s] < 0 || lab[s] >= 0) continue;
        const id = this.rid[s], pid = pieces.length;
        let n = 0;
        lab[s] = pid; stack.push(s);
        while (stack.length) {
          const c = stack.pop(); n++;
          const x = c % W, y = (c - x) / W;
          if (x > 0 && lab[c - 1] < 0 && this.mask[c - 1] && this.rid[c - 1] === id) { lab[c - 1] = pid; stack.push(c - 1); }
          if (x < W - 1 && lab[c + 1] < 0 && this.mask[c + 1] && this.rid[c + 1] === id) { lab[c + 1] = pid; stack.push(c + 1); }
          if (y > 0 && lab[c - W] < 0 && this.mask[c - W] && this.rid[c - W] === id) { lab[c - W] = pid; stack.push(c - W); }
          if (y < H - 1 && lab[c + W] < 0 && this.mask[c + W] && this.rid[c + W] === id) { lab[c + W] = pid; stack.push(c + W); }
        }
        pieces.push({ room: id, n: n });
      }
      const keep = {};
      pieces.forEach((p, i) => { if (keep[p.room] == null || p.n > pieces[keep[p.room]].n) keep[p.room] = i; });
      let stray = 0;
      for (let i = 0; i < W * H; i++) {
        if (lab[i] >= 0 && keep[pieces[lab[i]].room] !== lab[i]) { this.rid[i] = -1; stray++; }
      }
      if (!stray) break;
      this.absorb();
    }
    for (const r of this.rooms) { r.n = 0; r.bb = { x0: W, y0: H, x1: 0, y1: 0 }; r.isNew = false; r.newN = 0; }
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x;
      if (!this.mask[i] || this.rid[i] < 0) continue;
      const r = this.rooms[this.rid[i]];
      r.n++;
      if (this.newMask && this.newMask[i]) r.newN++;
      if (x < r.bb.x0) r.bb.x0 = x; if (x + 1 > r.bb.x1) r.bb.x1 = x + 1;
      if (y < r.bb.y0) r.bb.y0 = y; if (y + 1 > r.bb.y1) r.bb.y1 = y + 1;
    }
    for (const r of this.rooms) {
      if (!r.n) { r.main = null; continue; }
      r.isNew = r.newN > r.n * 0.5;
      r.main = mainRectOf(this, r.id, r.bb);
    }
  };

  /* Wall runs between rooms and along the exterior.
     'h' run: a is the room above, b the room below. 'v' run: a left, b right.
     Outside is -1. */
  Layout.prototype.trace = function () {
    const W = this.W, H = this.H, segs = [];
    for (let y = 0; y <= H; y++) {
      let run = null;
      for (let x = 0; x < W; x++) {
        const a = this.at(x, y - 1), b = this.at(x, y);
        if (a !== b) {
          if (run && run.a === a && run.b === b && run.s1 === x) run.s1 = x + 1;
          else { run = { o: 'h', c: y, s0: x, s1: x + 1, a: a, b: b }; segs.push(run); }
        } else run = null;
      }
    }
    for (let x = 0; x <= W; x++) {
      let run = null;
      for (let y = 0; y < H; y++) {
        const a = this.at(x - 1, y), b = this.at(x, y);
        if (a !== b) {
          if (run && run.a === a && run.b === b && run.s1 === y) run.s1 = y + 1;
          else { run = { o: 'v', c: x, s0: y, s1: y + 1, a: a, b: b }; segs.push(run); }
        } else run = null;
      }
    }
    this.segs = segs;
    for (const r of this.rooms) { r.ext = 0; r.front = 0; r.rear = 0; r.frontMax = 0; r.extMax = 0; }
    const pairs = new Map();
    for (const s of segs) {
      const len = s.s1 - s.s0;
      if (s.a < 0 || s.b < 0) {
        const r = this.rooms[s.a < 0 ? s.b : s.a];
        r.ext += len;
        if (len > r.extMax) r.extMax = len;
        if (s.o === 'h' && s.b < 0 && len > r.frontMax) r.frontMax = len;
        if (s.o === 'h' && s.b < 0) r.front += len;
        if (s.o === 'h' && s.a < 0) r.rear += len;
        continue;
      }
      const key = s.a < s.b ? s.a + ':' + s.b : s.b + ':' + s.a;
      let p = pairs.get(key);
      if (!p) { p = { a: Math.min(s.a, s.b), b: Math.max(s.a, s.b), segs: [], max: 0, total: 0 }; pairs.set(key, p); }
      p.segs.push(s); p.total += len; if (len > p.max) p.max = len;
    }
    this.pairs = pairs;
  };

  /* ====================================================================== *
   *  8. Circulation: which rooms connect, and how
   * ====================================================================== */

  const GROUP = {
    great: 'liv', family: 'fam', sunroom: 'fam', rec: 'fam', living: 'liv', kitchen: 'kit', dining: 'din', nook: 'din',
    entry: 'ent', hall: 'hal', stair: 'str', bed: 'bed', bath: 'bth', pwdr: 'pwd', ldry: 'ldy', mud: 'mud',
    storage: 'sto', mech: 'sto', shop: 'sto', garage: 'gar', office: 'off', den: 'off',
    bonus: 'bon', loft: 'bon', sitting: 'bon', exercise: 'bon', media: 'bon', pantry: 'pan', coat: 'lin', linen: 'lin'
  };

  // [cost, kind]; kind: o open (no wall), c cased opening, d door, s closet doors
  const LINKS = {
    'liv:liv': [0, 'o'], 'kit:liv': [0, 'o'], 'din:liv': [0, 'o'], 'din:kit': [0, 'o'], 'din:din': [0, 'o'], 'kit:kit': [0, 'o'],
    'ent:liv': [0.3, 'c'], 'din:ent': [0.4, 'c'], 'ent:kit': [1, 'c'], 'ent:hal': [0.2, 'o'], 'ent:str': [0.2, 'o'], 'ent:off': [1, 'd'],
    'ent:pwd': [1, 'd'], 'ent:mud': [1.5, 'd'], 'bed:ent': [6, 'd'], 'ent:gar': [3, 'd'], 'ent:ldy': [3, 'd'], 'bth:ent': [3, 'd'],
    'ent:sto': [2, 'd'], 'bon:ent': [1, 'c'], 'ent:lin': [0.6, 's'], 'ent:ent': [0, 'o'],
    'hal:liv': [0.5, 'c'], 'din:hal': [0.8, 'c'], 'hal:kit': [1.5, 'c'], 'hal:hal': [0, 'o'], 'hal:str': [0.2, 'o'], 'bed:hal': [0.5, 'd'],
    'bth:hal': [0.5, 'd'], 'hal:pwd': [0.8, 'd'], 'hal:ldy': [0.8, 'd'], 'hal:off': [0.8, 'd'], 'bon:hal': [0.6, 'c'], 'hal:sto': [1, 'd'],
    'hal:mud': [1, 'd'], 'gar:hal': [3, 'd'], 'hal:lin': [0.6, 's'],
    'liv:str': [1, 'o'], 'din:str': [2, 'o'], 'kit:str': [2.5, 'o'], 'bon:str': [0.5, 'o'], 'off:str': [6, 'd'], 'bed:str': [30, 'd'], 'bth:str': [30, 'd'], 'str:str': [0, 'o'],
    'bed:liv': [5, 'd'], 'bed:din': [7, 'd'], 'bed:kit': [9, 'd'], 'bed:bed': [25, 'd'], 'bed:bth': [7, 'd'], 'bed:off': [8, 'd'], 'bed:bon': [5, 'd'],
    'bed:ldy': [12, 'd'], 'bed:mud': [14, 'd'], 'bed:gar': [40, 'd'], 'bed:pwd': [9, 'd'], 'bed:sto': [6, 'd'],
    'bth:liv': [6, 'd'], 'bth:din': [9, 'd'], 'bth:kit': [9, 'd'], 'bth:off': [4, 'd'], 'bon:bth': [4, 'd'], 'bth:mud': [4, 'd'], 'bth:ldy': [5, 'd'],
    'bth:bth': [30, 'd'], 'bth:gar': [30, 'd'], 'bth:sto': [8, 'd'], 'bth:pwd': [30, 'd'],
    'liv:pwd': [3, 'd'], 'kit:pwd': [6, 'd'], 'din:pwd': [6, 'd'], 'mud:pwd': [2, 'd'], 'ldy:pwd': [4, 'd'], 'off:pwd': [4, 'd'], 'bon:pwd': [4, 'd'], 'gar:pwd': [20, 'd'], 'pwd:sto': [8, 'd'],
    'kit:ldy': [1.2, 'd'], 'ldy:mud': [0.8, 'd'], 'ldy:liv': [4, 'd'], 'din:ldy': [4, 'd'], 'gar:ldy': [1.2, 'd'], 'ldy:off': [6, 'd'], 'bon:ldy': [5, 'd'], 'ldy:sto': [1.5, 'd'], 'ldy:ldy': [0, 'o'],
    'kit:mud': [0.8, 'd'], 'liv:mud': [3, 'd'], 'din:mud': [3, 'd'], 'gar:mud': [0.5, 'd'], 'mud:sto': [1, 'd'], 'mud:off': [5, 'd'], 'mud:mud': [0, 'o'], 'bon:mud': [5, 'd'],
    'gar:sto': [1, 'd'], 'kit:sto': [3, 'd'], 'liv:sto': [5, 'd'], 'din:sto': [5, 'd'], 'off:sto': [4, 'd'], 'bon:sto': [3, 'd'], 'sto:sto': [2, 'd'],
    'gar:kit': [2, 'd'], 'gar:liv': [6, 'd'], 'din:gar': [6, 'd'], 'gar:off': [8, 'd'], 'bon:gar': [8, 'd'], 'gar:gar': [0, 'o'],
    'liv:off': [1.5, 'd'], 'din:off': [2, 'd'], 'kit:off': [4, 'd'], 'off:off': [6, 'd'], 'bon:off': [3, 'd'],
    'bon:liv': [1, 'c'], 'bon:din': [2, 'c'], 'bon:kit': [3, 'c'], 'bon:bon': [2, 'c'],
    'kit:pan': [0.4, 'd'], 'mud:pan': [2, 'd'], 'din:pan': [3, 'd'], 'ldy:pan': [3, 'd'], 'liv:pan': [6, 'd'], 'ent:pan': [6, 'd'], 'hal:pan': [5, 'd'],
    'lin:liv': [3, 's'], 'bed:lin': [2, 's'], 'bth:lin': [1.5, 's'], 'ldy:lin': [2, 's'], 'lin:mud': [1.5, 's'], 'kit:lin': [4, 's'], 'din:lin': [4, 's'], 'bon:lin': [3, 's'], 'lin:off': [3, 's']
  };

  // family, rec and sun rooms connect like living rooms, but through a
  // cased opening instead of sharing one open space
  (function () {
    const add = {};
    Object.keys(LINKS).forEach((key) => {
      const parts = key.split(':');
      if (parts.indexOf('liv') < 0) return;
      const other = parts[0] === 'liv' ? parts[1] : parts[0];
      if (other === 'liv') return;
      const k2 = 'fam' < other ? 'fam:' + other : other + ':fam';
      const v = LINKS[key];
      add[k2] = [v[0] + (v[1] === 'o' ? 0.5 : 0.2), v[1] === 'o' ? 'c' : v[1]];
    });
    Object.assign(LINKS, add, { 'fam:liv': [0.5, 'c'], 'fam:fam': [1, 'c'] });
  })();

  function linkSpec(A, B) {
    for (let k = 0; k < 2; k++) {
      const P = k ? B : A, Q = k ? A : B;
      if (P.type === 'clo' || P.type === 'wic') {
        if (P.owner === Q.id) return { cost: 0.4, kind: P.type === 'clo' ? 's' : 'd' };
        if (P.owner >= 0) {
          if (Q.type === 'bath' && Q.ensuite === P.owner) return { cost: 2, kind: 'd' };
          return null;
        }
      }
      if (P.type === 'bath' && P.ensuite >= 0) {
        if (Q.id === P.ensuite) return { cost: 0.4, kind: 'd' };
        if ((Q.type === 'wic' || Q.type === 'clo') && Q.owner === P.ensuite) return { cost: 2, kind: 'd' };
        return null;
      }
      if (P.type === 'linen' && P.owner >= 0) return P.owner === Q.id ? { cost: 0.4, kind: 's' } : null;
    }
    let ga = GROUP[A.type] || 'bon', gb = GROUP[B.type] || 'bon';
    if (A.type === 'clo' || A.type === 'wic') ga = 'lin';
    if (B.type === 'clo' || B.type === 'wic') gb = 'lin';
    const e = LINKS[ga < gb ? ga + ':' + gb : gb + ':' + ga];
    if (!e) return { cost: 12, kind: 'd' };
    return { cost: e[0], kind: e[1] };
  }

  function needLen(kind) { return kind === 'o' ? 4 : kind === 'c' ? 6 : kind === 's' ? 5 : 7; }

  /* Minimum cost spanning tree of connections, grown from the entry.
     keep: links to preserve (used when an addition is attached later). */
  Layout.prototype.link = function (keep) {
    const rooms = this.rooms, live = rooms.filter((r) => r.n > 0);
    const visited = new Set();
    const links = [];
    if (keep && keep.length) {
      for (const l of keep) {
        if (!rooms[l.a] || !rooms[l.b] || !rooms[l.a].n || !rooms[l.b].n) continue;
        const key = l.a < l.b ? l.a + ':' + l.b : l.b + ':' + l.a;
        if (!this.pairs.has(key)) continue;
        links.push(Object.assign({}, l)); visited.add(l.a); visited.add(l.b);
      }
    }
    if (!visited.size) {
      const pick = (t) => live.filter((r) => r.type === t).sort((a, b) => b.n - a.n)[0];
      const rootRoom = pick('entry') || pick('great') || pick('living') || pick('family') || pick('hall') || pick('kitchen') || live.slice().sort((a, b) => b.n - a.n)[0];
      if (!rootRoom) { this.links = []; this.unreached = 0; this.linkCost = 0; return; }
      visited.add(rootRoom.id);
      this.root = rootRoom.id;
    }
    const byRoom = new Map();
    this.pairs.forEach((p) => {
      if (!byRoom.has(p.a)) byRoom.set(p.a, []);
      if (!byRoom.has(p.b)) byRoom.set(p.b, []);
      byRoom.get(p.a).push(p); byRoom.get(p.b).push(p);
    });
    let total = 0;
    for (let relax = 0; relax < 2; relax++) {
      let grew = true;
      while (grew) {
        grew = false;
        let best = null;
        visited.forEach((id) => {
          for (const p of (byRoom.get(id) || [])) {
            const other = p.a === id ? p.b : p.a;
            if (visited.has(other)) continue;
            let sp = linkSpec(rooms[id], rooms[other]);
            if (!sp) { if (!relax) continue; sp = { cost: 45, kind: 'd' }; }
            if (p.max < needLen(sp.kind)) { if (!relax || p.max < 5) continue; sp = { cost: sp.cost + 10, kind: 'd' }; }
            const c = sp.cost - Math.min(p.max, 40) * 0.001;
            if (!best || c < best.c) best = { c: c, from: id, to: other, sp: sp, pair: p };
          }
        });
        if (best) {
          links.push({ a: best.from, b: best.to, kind: best.sp.kind, cost: best.sp.cost });
          visited.add(best.to); total += best.sp.cost; grew = true;
        }
      }
    }
    // loops that read naturally: open plan borders and extra cased openings
    const have = new Set(links.map((l) => (l.a < l.b ? l.a + ':' + l.b : l.b + ':' + l.a)));
    this.pairs.forEach((p, key) => {
      if (have.has(key)) return;
      const sp = linkSpec(rooms[p.a], rooms[p.b]);
      if (!sp) return;
      if (sp.kind === 'o' && p.max >= 3) links.push({ a: p.a, b: p.b, kind: 'o', cost: 0, extra: true });
      else if (sp.kind === 'c' && sp.cost <= 0.5 && p.max >= 8) links.push({ a: p.a, b: p.b, kind: 'c', cost: 0, extra: true });
    });
    this.links = links;
    this.linkCost = total;
    this.unreached = live.filter((r) => !visited.has(r.id)).length;
  };

  Layout.prototype.isOpen = function (a, b) {
    if (!this._open) {
      this._open = new Set();
      for (const l of this.links) if (l.kind === 'o') this._open.add(l.a < l.b ? l.a + ':' + l.b : l.b + ':' + l.a);
    }
    return this._open.has(a < b ? a + ':' + b : b + ':' + a);
  };

  /* ====================================================================== *
   *  9. Scoring: how much a candidate layout reads like a real plan
   * ====================================================================== */

  // [min short side, min long side, max short side, max long side, weight under, weight over] in feet
  const LIMITS = {
    bed: [10, 11, 14.5, 16.5, 6, 1.5], bath: [5, 7.5, 10.5, 13, 6, 1.5], kitchen: [10, 12, 18, 22, 4, 1],
    great: [14, 16, 24, 28, 4, 1], dining: [9.5, 11, 16, 18, 3, 1], entry: [5, 6, 10, 16, 3, 0.8],
    office: [9, 9.5, 14, 16, 3, 1], den: [9, 9.5, 14, 16, 3, 1], pwdr: [3, 5, 6, 8.5, 4, 1.5], ldry: [5, 6, 9, 13, 3, 1],
    family: [12, 14, 22, 26, 3, 1], bonus: [11, 12, 22, 28, 2, 0.8], wic: [3.5, 5, 9, 14, 2, 1], pantry: [3, 4, 6.5, 10, 2, 1],
    nook: [7.5, 9, 13, 16, 2, 1], mud: [4.5, 6, 9, 13, 2, 1], hall: [3, 3, 5.5, 200, 3, 3], loft: [8, 10, 20, 26, 2, 0.8],
    clo: [2, 2.5, 8, 12, 1, 1.5], storage: [3, 4, 12, 24, 1, 1]
  };
  const WANT_WINDOW = { bed: 18, great: 9, family: 7, dining: 4, office: 5, den: 5, bonus: 6, living: 9, kitchen: 2, sitting: 4, loft: 3 };
  const WET = { bath: 1, pwdr: 1, ldry: 1, kitchen: 1 };

  function scoreLayout(L, want) {
    let s = 0;
    const live = L.rooms.filter((r) => r.n > 0);
    const count = (t) => live.filter((r) => r.type === t).length;
    const total = live.reduce((a, r) => a + r.n, 0) || 1;
    if (want) {
      const beds = count('bed'), baths = count('bath');
      if (want.beds != null) s += 60 * Math.max(0, want.beds - beds) + 25 * Math.max(0, beds - want.beds);
      if (want.full != null) s += 30 * Math.max(0, want.full - baths) + 8 * Math.max(0, baths - want.full);
    }
    for (const r of live) {
      const m = r.main, a = ft(Math.min(m.x1 - m.x0, m.y1 - m.y0)), b = ft(Math.max(m.x1 - m.x0, m.y1 - m.y0));
      let lim = LIMITS[r.type];
      if (lim) {
        if (r.type === 'bed' && r.primary) lim = [12, 13, 17, 19, 6, 1.5];
        if (a < lim[0]) s += (lim[0] - a) * lim[4];
        if (b < lim[1]) s += (lim[1] - b) * lim[4];
        if (a > lim[2]) s += (a - lim[2]) * lim[5];
        if (b > lim[3]) s += (b - lim[3]) * lim[5];
      }
      if (WANT_WINDOW[r.type] && !r.ext) s += WANT_WINDOW[r.type];
      if (a < 2.4) s += 10;                                      // sliver room
      if (r.type !== 'hall' && r.type !== 'garage' && m.a < 0.55 * r.n) s += 3;   // ragged shape
    }
    s += L.linkCost;
    for (const l of L.links) if (l.cost >= 4) s += l.cost;       // awkward doors count twice
    s += 40 * L.unreached;
    const entry = live.find((r) => r.type === 'entry');
    if (!entry) s += want && want.kind === 'upper' ? 0 : 10;
    else if (entry.frontMax < 7) s += entry.extMax >= 7 ? 5 : 18;       // the front door needs a street wall
    const garage = live.find((r) => r.type === 'garage');
    if (garage && !garage.front) s += garage.ext ? 8 : 30;
    // wet rooms like company
    const wet = live.filter((r) => WET[r.type]);
    for (const r of wet) {
      let near = false;
      L.pairs.forEach((p) => { if ((p.a === r.id && WET[L.rooms[p.b].type]) || (p.b === r.id && WET[L.rooms[p.a].type])) near = true; });
      if (!near) {
        // one wall away still counts (through a closet or hall)
        const bb = r.bb;
        near = wet.some((o) => o !== r && o.bb.x0 < bb.x1 + cl(5) && o.bb.x1 > bb.x0 - cl(5) && o.bb.y0 < bb.y1 + cl(5) && o.bb.y1 > bb.y0 - cl(5));
        if (!near) s += 2.5;
      }
    }
    const hallN = live.filter((r) => r.type === 'hall').reduce((acc, r) => acc + r.n, 0);
    if (hallN / total > 0.12) s += (hallN / total - 0.12) * 120;
    s += 25 * dormStrips(live);
    // one spare bonus room reads as a house; a row of them reads as a dormitory
    if (count('bonus') > 1) s += 6 * (count('bonus') - 1);
    return s;
  }

  /* Three secondary bedrooms in a line, each sharing a full wall with the
     next, is the dormitory pattern. Returns how many such runs a level has. */
  function dormStrips(live) {
    const sec = live.filter((r) => r.type === 'bed' && !r.primary && r.main);
    if (sec.length < 3) return 0;
    const touch = (a, b) => {
      const ox = Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0), oy = Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0);
      if ((a.x1 === b.x0 || b.x1 === a.x0) && oy >= cl(6)) return 'x';
      if ((a.y1 === b.y0 || b.y1 === a.y0) && ox >= cl(6)) return 'y';
      return null;
    };
    let n = 0;
    for (const b of sec) {
      const ax = { x: 0, y: 0 };
      for (const o of sec) if (o !== b) { const t = touch(b.main, o.main); if (t) ax[t]++; }
      if (ax.x >= 2 || ax.y >= 2) n++;
    }
    return n;
  }

  /* ====================================================================== *
   *  10. Local frames and band packing
   * ====================================================================== */

  /* A frame maps band coordinates (u along a band, v across it) onto the grid. */
  function Frame(rect, axis, uFlip, vFlip) {
    this.r = rect; this.axis = axis; this.uFlip = !!uFlip; this.vFlip = !!vFlip;
    this.L = axis === 'x' ? rw(rect) : rh(rect);
    this.S = axis === 'x' ? rh(rect) : rw(rect);
  }
  Frame.prototype.rect = function (u0, v0, u1, v1) {
    const r = this.r, ax = this.axis === 'x';
    const uLo = ax ? r.x0 : r.y0, uHi = ax ? r.x1 : r.y1, vLo = ax ? r.y0 : r.x0, vHi = ax ? r.y1 : r.x1;
    const a0 = this.uFlip ? uHi - u1 : uLo + u0, a1 = this.uFlip ? uHi - u0 : uLo + u1;
    const b0 = this.vFlip ? vHi - v1 : vLo + v0, b1 = this.vFlip ? vHi - v0 : vLo + v1;
    return ax ? { x0: a0, y0: b0, x1: a1, y1: b1 } : { x0: b0, y0: a0, x1: b1, y1: a1 };
  };
  Frame.prototype.toU = function (g) {
    const r = this.r;
    return this.axis === 'x' ? (this.uFlip ? r.x1 - g : g - r.x0) : (this.uFlip ? r.y1 - g : g - r.y0);
  };
  Frame.prototype.toV = function (g) {
    const r = this.r;
    return this.axis === 'x' ? (this.vFlip ? r.y1 - g : g - r.y0) : (this.vFlip ? r.x1 - g : g - r.x0);
  };
  function frameSides(fr) {
    if (fr.axis === 'x') return { lo: fr.vFlip ? 'B' : 'T', hi: fr.vFlip ? 'T' : 'B', near: fr.uFlip ? 'R' : 'L', far: fr.uFlip ? 'L' : 'R' };
    return { lo: fr.vFlip ? 'R' : 'L', hi: fr.vFlip ? 'L' : 'R', near: fr.uFlip ? 'B' : 'T', far: fr.uFlip ? 'T' : 'B' };
  }

  const sumOf = (row, k) => row.reduce((a, it) => a + it[k], 0);

  /* Widths (cells) for a row of rooms that must fill len exactly. */
  function fitRow(items, len) {
    if (!items.length) return null;
    const mn = sumOf(items, 'mn'), pf = sumOf(items, 'pf'), mx = sumOf(items, 'mx');
    if (len < mn) return null;
    let w;
    if (len >= pf) {
      const t = mx > pf ? Math.min(1, (len - pf) / (mx - pf)) : 0;
      w = items.map((it) => it.pf + t * (it.mx - it.pf));
      if (len > mx) { const extra = len - mx; w = w.map((v, i) => v + extra * items[i].mx / mx); }
    } else {
      const t = pf > mn ? (pf - len) / (pf - mn) : 1;
      w = items.map((it) => it.pf - t * (it.pf - it.mn));
    }
    const fl = w.map(Math.floor);
    let rem = len - fl.reduce((a, b) => a + b, 0);
    const order = w.map((v, i) => [v - fl[i], i]).sort((a, b) => b[0] - a[0]);
    for (let i = 0; rem > 0 && i < order.length * 4; i++, rem--) fl[order[i % order.length][1]]++;
    return fl;
  }

  function rowCost(items, len) {
    const mn = sumOf(items, 'mn'), pf = sumOf(items, 'pf'), mx = sumOf(items, 'mx');
    if (len < mn) return Infinity;
    if (len > mx) return 4 + ft(len - mx) * 0.8;
    if (len >= pf) { const t = mx > pf ? (len - pf) / (mx - pf) : 0; return 3 * t * t; }
    const t = pf > mn ? (pf - len) / (pf - mn) : 1;
    return 5 * t * t;
  }

  /* Public rooms: required rooms, optional rooms by priority, then fillers. */
  function packRow(len, req, opt, fillerFn) {
    const row = req.slice();
    opt.slice().sort((a, b) => a.pr - b.pr).forEach((it) => {
      if (sumOf(row, 'mn') + it.mn > len) return;
      if (sumOf(row, 'pf') + it.pf <= len + cl(0.5) || sumOf(row, 'mx') < len) row.push(it);
    });
    for (let k = 0; k < 6 && sumOf(row, 'mx') < len - cl(1); k++) {
      const f = fillerFn ? fillerFn(ft(len - sumOf(row, 'mx')), k, row) : null;
      if (f && sumOf(row, 'mn') + f.mn <= len) row.push(f);
    }
    while (sumOf(row, 'mn') > len) {
      let worst = -1;
      row.forEach((it, i) => { if (it.pr > 0 && (worst < 0 || it.pr >= row[worst].pr)) worst = i; });
      if (worst < 0) break;
      row.splice(worst, 1);
    }
    row.sort((a, b) => a.ord - b.ord);
    let widths = fitRow(row, len);
    if (!widths) {                       // tighter than the minimums: share the length
      const tot = sumOf(row, 'mn');
      let acc = 0;
      widths = row.map((it, i) => { const w = i === row.length - 1 ? len - acc : Math.max(2, Math.round(it.mn * len / tot)); acc += w; return w; });
    }
    return { row: row, widths: widths };
  }

  /* ---- private room sizing by band depth (feet) ---- */
  const PRIV_SIZE = {
    bed: (d) => (d >= 12.5 ? [10, 11.5, 14] : [10, 12.5, 15]),
    pbed: () => [12, 14, 16.5],
    psuite: () => [19, 22.5, 27],
    psuite2: () => [19, 22, 26],
    bath: (d) => (d >= 9 ? [5.5, 6, 8.5] : d >= 7 ? [6, 7.5, 10] : [Math.max(6.5, 40 / d), Math.max(8, 50 / d), Math.max(10, 72 / d)]),
    ldry: (d) => (d >= 8 ? [5.5, 6, 8] : [36 / d, 48 / d, 66 / d]),
    office: () => [9, 10.5, 13], bonus: () => [12, 15, 22], storage: () => [4, 5, 9], linen: () => [2.5, 3, 5], mech: () => [4, 5, 8],
    sitting: () => [9, 11, 14], loft: () => [10, 13, 20], family: () => [13, 16, 22]
  };
  const PRIV_MIN_DEPTH = { bed: 9.5, pbed: 10, psuite: 10, psuite2: 11.5, bath: 4.5, ldry: 4.5, office: 9, bonus: 10.5, storage: 2.5, linen: 2.5, mech: 2.5, sitting: 9, loft: 8, family: 12 };
  const PRIV_RANK = { family: 0, bath: 0.1, ldry: 0.2, linen: 0.4, mech: 0.45, storage: 0.5, loft: 0.8, office: 1, sitting: 1.5, bed: 2, bonus: 2.5, pbed: 3, psuite: 3, psuite2: 3 };
  const PRIV_EXT = { bed: 1, pbed: 1, psuite: 1, psuite2: 1, office: 1, bonus: 1, sitting: 1, family: 1 };

  function sized(it, dFt, squeeze) {
    const z = PRIV_SIZE[it.t](Math.max(1, dFt));
    const k = squeeze || 1;
    return { t: it.t, mn: cl(z[0] * k), pf: Math.max(cl(z[0] * k), cl(z[1] * (k < 1 ? (1 + k) / 2 : 1))), mx: cl(z[2]) };
  }

  /* Assign private rooms to band segments. Each segment is filled exactly;
     leftover length takes a filler room (office, bonus room, laundry, storage). */
  function solveRows(segs, items, opts) {
    // rooms may drop a little under their usual minimums when a zone is tight
    for (const q of [1, 0.9, 0.85]) {
      const r = solveRowsAt(segs, items, opts, q);
      if (r) { if (q < 1) r.cost += (1 - q) * 40; return r; }
    }
    return null;
  }

  /* Break up runs of bedrooms in one strip: a bath, linen or storage room
     goes between the second and third bedroom, so no more than two
     bedrooms ever sit side by side. */
  const SEPARATOR = { bath: 1, linen: 1, storage: 1, ldry: 1, mech: 1, office: 1 };
  function arrangeRow(row) {
    const beds = () => row.map((it, i) => (it.t === 'bed' ? i : -1)).filter((i) => i >= 0);
    let b = beds();
    for (let guard = 0; guard < 3 && b.length >= 3; guard++) {
      let run = 1, cut = -1;
      for (let k = 1; k < b.length; k++) { run = b[k] === b[k - 1] + 1 ? run + 1 : 1; if (run === 3) { cut = b[k]; break; } }
      if (cut < 0) break;
      let si = -1;
      for (let i = row.length - 1; i >= 0; i--) if (SEPARATOR[row[i].t] && (i < cut - 2 || i > cut)) { si = i; break; }
      if (si < 0) break;
      const sep = row.splice(si, 1)[0];
      const at = si < cut ? cut - 1 : cut;
      row.splice(at, 0, sep);
      b = beds();
    }
    return row;
  }

  function bedRun(row) {
    let run = 0, best = 0;
    for (const it of row) { run = it.t === 'bed' ? run + 1 : 0; best = Math.max(best, run); }
    return best;
  }

  function solveRowsAt(segs, items, opts, squeeze) {
    const n = items.length, k = segs.length;
    if (!k) return null;
    const assign = new Array(n).fill(0), minSum = new Array(k).fill(0);
    let best = null, evals = 0;
    const finish = () => {
      evals++;
      let cost = 0, ldry = items.some((it) => it.t === 'ldry') || !!(opts && opts.noLdry);
      const rows = [];
      for (let s = 0; s < k; s++) {
        const seg = segs[s], d = ft(seg.depth);
        const row = [];
        for (let i = 0; i < n; i++) if (assign[i] === s) row.push(sized(items[i], d, squeeze));
        let mx = sumOf(row, 'mx'), mn = sumOf(row, 'mn');
        for (let guard = 0; guard < 6 && seg.len - mx > cl(1.5); guard++) {
          const gap = ft(seg.len - mx);
          const tryF = (t, c) => {
            if (d < PRIV_MIN_DEPTH[t]) return null;
            const z = sized({ t: t }, d);
            if (mn + z.mn > seg.len) return null;
            z.filler = true; z.fc = c; return z;
          };
          let f = null;
          if (seg.svc) {
            // service band leftovers: laundry first, then one each of storage, mechanical, linen
            const has = (t) => row.some((it) => it.t === t);
            f = (!ldry && gap >= 3.5 && tryF('ldry', 0.5)) || (!has('storage') && tryF('storage', 2)) || (!has('mech') && gap >= 3.5 && tryF('mech', 2)) ||
              (!has('linen') && tryF('linen', 1.5)) || tryF('storage', 2.5);
          }
          else {
            if (gap >= 10) f = tryF('bonus', 1.5);
            if (!f && gap >= 6.5) f = tryF('office', 1.5);
            if (!f && gap >= 3.5 && !ldry) f = tryF('ldry', 0.5);
            if (!f && gap >= 2.5) f = tryF('storage', 2);
            if (!f) f = tryF('linen', 1.5);
          }
          if (!f) break;
          if (f.t === 'ldry') ldry = true;
          row.push(f); mx += f.mx; mn += f.mn; cost += f.fc;
        }
        if (!row.length) { cost += 1; rows.push({ row: [], widths: [] }); continue; }
        const rc = rowCost(row, seg.len);
        if (!isFinite(rc)) return;
        cost += rc;
        for (const it of row) if (PRIV_EXT[it.t] && !seg.ext) cost += 8;
        row.sort((a, b) => PRIV_RANK[a.t] - PRIV_RANK[b.t]);
        arrangeRow(row);
        // no dormitory rows: more than two secondary bedrooms side by side costs a lot
        const run = bedRun(row);
        if (run > 2) cost += 30 * (run - 2);
        // and a strip of three bedrooms, even with a closet between, reads as a dormitory hall
        const nb = row.filter((it) => it.t === 'bed').length;
        if (nb > 2) cost += 6 * (nb - 2);
        rows.push({ row: row, widths: fitRow(row, seg.len) });
      }
      if (!best || cost < best.cost) best = { cost: cost, rows: rows };
    };
    const dfs = (i) => {
      if (evals > 3000) return;
      if (i === n) { finish(); return; }
      const it = items[i];
      for (let s = 0; s < k; s++) {
        const seg = segs[s], d = ft(seg.depth);
        if (d < PRIV_MIN_DEPTH[it.t]) continue;
        if (i > 0 && items[i - 1].t === it.t && assign[i - 1] > s) continue;   // identical rooms: one ordering is enough
        const z = sized(it, d, squeeze);
        if (minSum[s] + z.mn > seg.len) continue;
        assign[i] = s; minSum[s] += z.mn;
        dfs(i + 1);
        minSum[s] -= z.mn;
      }
    };
    dfs(0);
    return best;
  }

  function privateItems(lp, needLdry) {
    const items = [];
    const ens = lp.full >= 2;
    if (lp.beds >= 1) items.push({ t: ens ? 'psuite' : 'pbed' });
    for (let i = 1; i < lp.beds; i++) items.push({ t: 'bed' });
    const hb = ens ? lp.full - 1 : lp.full;
    for (let i = 0; i < hb; i++) items.push({ t: 'bath' });
    if (needLdry) items.push({ t: 'ldry' });
    const order = { bath: 0, ldry: 1, bed: 2, pbed: 3, psuite: 3 };
    items.sort((a, b) => order[a.t] - order[b.t]);
    return items;
  }

  /* ====================================================================== *
   *  11. Private wing: hall, bands of bedrooms and baths, suite at the end
   * ====================================================================== */

  function sideExposure(L, rect) {
    const out = { T: 0, B: 0, L: 0, R: 0 };
    const inside = (x, y) => x >= 0 && y >= 0 && x < L.W && y < L.H && L.mask[y * L.W + x];
    for (let x = rect.x0; x < rect.x1; x++) { if (!inside(x, rect.y0 - 1)) out.T++; if (!inside(x, rect.y1)) out.B++; }
    for (let y = rect.y0; y < rect.y1; y++) { if (!inside(rect.x0 - 1, y)) out.L++; if (!inside(rect.x1, y)) out.R++; }
    out.T /= Math.max(1, rw(rect)); out.B /= Math.max(1, rw(rect)); out.L /= Math.max(1, rh(rect)); out.R /= Math.max(1, rh(rect));
    return out;
  }

  /* Share of one side of a rectangle that is, or will become, an outside
     wall. Floor beyond the side counts as outside when it is a shallow
     leftover (under 7 ft) that the room will take over. */
  function exposedShare(L, rect, side) {
    const W = L.W, H = L.H, reach = cl(7);
    const dx = side === 'L' ? -1 : side === 'R' ? 1 : 0, dy = side === 'T' ? -1 : side === 'B' ? 1 : 0;
    const n = dy ? rw(rect) : rh(rect);
    let open = 0;
    for (let i = 0; i < n; i++) {
      let x = dy ? rect.x0 + i : (side === 'L' ? rect.x0 - 1 : rect.x1);
      let y = dy ? (side === 'T' ? rect.y0 - 1 : rect.y1) : rect.y0 + i;
      let k = 0, blocked = false;
      while (k < reach && x >= 0 && y >= 0 && x < W && y < H && L.mask[y * W + x]) {
        if (L.rid[y * W + x] >= 0) { blocked = true; break; }
        x += dx; y += dy; k++;
      }
      if (!blocked && k < reach) open++;
    }
    return open / Math.max(1, n);
  }

  /* The next smaller program for a zone that cannot hold everything: the
     suite gives up its bath, the laundry goes, the primary bedroom becomes
     a plain one, then bedrooms and baths drop out one at a time. */
  function degrade(items) {
    if (!items || !items.length) return null;
    const count = (t) => items.filter((it) => it.t === t).length;
    const dropLast = (t) => { let idx = -1; items.forEach((it, i) => { if (it.t === t) idx = i; }); return items.filter((it, i) => i !== idx); };
    if (count('psuite')) return items.map((it) => (it.t === 'psuite' ? { t: 'pbed' } : it));
    if (count('ldry')) return dropLast('ldry');
    if (count('pbed')) return items.map((it) => (it.t === 'pbed' ? { t: 'bed' } : it));
    if (count('bed') > 1) return dropLast('bed');
    if (count('bath')) return dropLast('bath');
    return dropLast(items[items.length - 1].t);
  }

  function privSegments(band, fixed) {
    const fx = (fixed || []).filter((f) => f.band === band.name).sort((a, b) => a.u0 - b.u0);
    const out = [];
    let u = band.u0;
    for (const f of fx) {
      if (f.u0 - u >= cl(2.5)) out.push({ u0: u, u1: f.u0 });
      u = Math.max(u, f.u1);
    }
    if (band.u1 - u >= cl(2.5)) out.push({ u0: u, u1: band.u1 });
    return out.map((s) => ({ band: band, u0: s.u0, u1: s.u1, len: s.u1 - s.u0, depth: band.v1 - band.v0, ext: band.ext, svc: band.svc }));
  }

  /* One hall position in one frame: bands on either side, optional suite
     block across the far end. Returns a costed configuration or null. */
  function tryHall(fr, hv, h, items, o) {
    const S = fr.S, Lh = fr.L;
    const dB = hv, dA = S - hv - h;
    if (dB < 0 || dA < 0) return null;
    const Lp = o.endBlock ? clamp(cl(14.5), cl(13), Math.max(cl(13), Lh - cl(8))) : 0;
    const hallLen = Lh - Lp;
    if (hallLen < cl(7)) return null;
    const bands = [];
    if (dB >= cl(4.5)) bands.push({ name: 'B', v0: 0, v1: dB, hallLow: false, ext: o.extLo, svc: dB < cl(9.5), u0: 0, u1: hallLen });
    if (dA >= cl(4.5) && !o.onlyB) bands.push({ name: 'A', v0: hv + h, v1: S, hallLow: true, ext: o.extHi, svc: dA < cl(9.5), u0: 0, u1: hallLen });
    if (!bands.length) return null;
    let segs = [];
    for (const b of bands) segs = segs.concat(privSegments(b, o.fixed));
    const thin = segs.filter((sg) => sg.len < cl(4) && (o.fixed || []).length);
    segs = segs.filter((sg) => thin.indexOf(sg) < 0);
    if (!segs.length) return null;
    if (o.extFn) for (const sg of segs) sg.ext = o.extFn(sg);
    const list = o.endBlock ? items.filter((it) => it.t !== 'psuite') : items;
    let sol = solveRows(segs, list, { noLdry: o.noLdry });
    // alternative: hall bath and suite bath stacked in one slot beside the primary bedroom
    const bi = list.findIndex((it) => it.t === 'bath');
    if (!o.endBlock && bi >= 0 && list.some((it) => it.t === 'psuite')) {
      const alt = list.filter((it, i) => i !== bi).map((it) => (it.t === 'psuite' ? { t: 'psuite2' } : it));
      const sol2 = solveRows(segs, alt, { noLdry: o.noLdry });
      // the stacked version has no walk in closet, so a family sized house keeps the full suite when it can
      const extra = list.filter((it) => it.t === 'bed').length >= 2 ? 3 : 0;
      if (sol2 && (!sol || sol2.cost + 0.6 + extra < sol.cost)) sol = sol2;
    }
    if (!sol) return null;
    let cost = sol.cost;
    for (const b of bands) {
      const d = b.v1 - b.v0;
      if (d > cl(17)) cost += 1 + ft(d - cl(17)) * 0.6;
      if (d > cl(22)) cost += 6;
    }
    if (bands.length === 1) cost += 1;
    if ((dB > 0 && dB < cl(4.5)) || (dA > 0 && dA < cl(4.5) && !o.onlyB)) cost += 3;
    cost += (h * hallLen) / Math.max(1, S * Lh) * 14;
    if (o.endBlock) {
      // the suite block must not be a bowling alley
      const cover = Math.min(hv + h, S - hv);
      if (S - cover < cl(5) && S > cl(18)) cost += 2;
      if (S < cl(17)) cost += 3;
    }
    return { fr: fr, hv: hv, h: h, hallLen: hallLen, bands: bands, segs: segs, thin: thin, sol: sol, cost: cost, endBlock: !!o.endBlock, fixed: o.fixed || [], noHall: false };
  }

  function paintBandRow(L, fr, seg, rowSol, shared) {
    const band = seg.band, d = seg.depth;
    const P = (room, ua, ta, ub, tb, free) => {
      const va = band.hallLow ? band.v0 + ta : band.v1 - tb;
      const vb = band.hallLow ? band.v0 + tb : band.v1 - ta;
      L.paintR(room, fr.rect(ua, va, ub, vb), free !== false);
    };
    const slots = [];
    let u = seg.u0;
    rowSol.row.forEach((it, i) => {
      const w = rowSol.widths[i];
      if (it.t === 'psuite') {
        const ww = clamp(Math.round(w * 0.38), cl(7), Math.max(cl(7), Math.min(cl(10.5), w - cl(12))));
        slots.push({ t: 'pwet', u0: u, u1: u + ww });
        slots.push({ t: 'pbed', u0: u + ww, u1: u + w, ens: true });
      } else if (it.t === 'psuite2') {
        const ww = clamp(Math.round(w * 0.36), cl(7), Math.max(cl(7), Math.min(cl(9.5), w - cl(12))));
        slots.push({ t: 'wet2', u0: u, u1: u + ww });
        slots.push({ t: 'pbed', u0: u + ww, u1: u + w, ens: false });
      } else slots.push({ t: it.t, u0: u, u1: u + w });
      u += w;
    });
    for (const s of slots) {
      if (s.t === 'bed') s.room = L.add('bed');
      if (s.t === 'pbed') { s.room = L.add('bed', { primary: true }); shared.primary = s.room; }
    }
    const neighborBed = (i) => {
      for (const j of [i - 1, i + 1]) {
        const s = slots[j];
        if (s && (s.t === 'bed' || (s.t === 'pbed' && !s.ens)) && !s.wic) return s;
      }
      return null;
    };
    const split = (i, room, keep) => {            // room on the hall side, the rest to a neighbor closet
      const s = slots[i];
      if (d <= keep + cl(2.5)) { P(room, s.u0, 0, s.u1, d); return; }
      const nb = neighborBed(i);
      if (!nb) {
        if (d - keep >= cl(5)) { P(room, s.u0, 0, s.u1, keep); P(L.add('storage'), s.u0, keep, s.u1, d); }
        else P(room, s.u0, 0, s.u1, d);
        return;
      }
      P(room, s.u0, 0, s.u1, keep);
      const c = L.add(d - keep >= cl(4) ? 'wic' : 'clo', { owner: nb.room.id });
      P(c, s.u0, keep, s.u1, d);
      nb.wic = true;
    };
    slots.forEach((s, i) => {
      if (s.t === 'bath') split(i, L.add('bath'), d <= cl(11.5) ? d : cl(9));
      else if (s.t === 'ldry') { split(i, L.add('ldry'), d <= cl(9.5) ? d : cl(7.5)); L.meta.laundry = true; }
      else if (s.t === 'pwet') {
        const owner = shared.primary;
        let wd = d < cl(10) ? (d - cl(5.5) >= cl(3.5) ? d - cl(5.5) : 0) : clamp(Math.round(d * 0.4), cl(4.5), cl(7));
        if (d - wd > cl(11.5)) wd = Math.min(cl(8.5), d - cl(11));
        const bath = L.add('bath', { ensuite: owner ? owner.id : -1 });
        if (wd) { const w = L.add('wic', { owner: owner ? owner.id : -1 }); P(w, s.u0, 0, s.u1, wd); }
        P(bath, s.u0, wd, s.u1, d);
      } else if (s.t === 'wet2') {
        const owner = shared.primary;
        const hb = clamp(Math.round(d * 0.46), cl(5.5), cl(7));
        P(L.add('bath'), s.u0, 0, s.u1, hb);
        P(L.add('bath', { ensuite: owner ? owner.id : -1 }), s.u0, hb, s.u1, d);
      } else if (s.t !== 'bed' && s.t !== 'pbed') {
        P(L.add(s.t), s.u0, 0, s.u1, d);
      }
    });
    slots.forEach((s) => {
      if (s.t !== 'bed' && s.t !== 'pbed') return;
      P(s.room, s.u0, 0, s.u1, d);
      if ((s.t === 'pbed' && s.ens) || s.wic) return;
      const w = s.u1 - s.u0;
      if (band.svc) return;
      if (d >= cl(12.5) && w >= cl(8.5)) {
        let cd = cl(2.5);
        if (d > cl(17)) cd = Math.min(d - cl(13.5), cl(8));
        else if (s.t === 'pbed' && d >= cl(15)) cd = cl(4.5);
        const c = L.add(cd > cl(3) ? 'wic' : 'clo', { owner: s.room.id });
        P(c, s.u0 + cl(3.5), 0, s.u1, cd, false);
      } else if (w >= cl(12.5)) {
        const c = L.add('clo', { owner: s.room.id });
        P(c, s.u1 - cl(2.5), 0, s.u1, clamp(d - cl(4), cl(4), cl(6.5)), false);
      }
    });
  }

  /* Primary suite across the far end of the hall. */
  function paintEndBlock(L, cfg, shared) {
    const fr = cfg.fr, u0 = cfg.hallLen, u1 = fr.L, S = fr.S, Lp = u1 - u0;
    const h0 = cfg.hv, h1 = cfg.hv + cfg.h;
    const opts = [];
    for (const low of [true, false]) {
      const cover = low ? h1 : S - h0;
      let B = clamp(S - cl(9), Math.max(cl(12), cover), Math.max(cl(17), cover));
      B = Math.min(B, S);
      const wet = S - B;
      let pen = 0;
      if (wet < cl(5)) pen += 10;
      if (B > cl(17)) pen += ft(B - cl(17)) * 0.5;
      if (wet > cl(12)) pen += 1;
      opts.push({ low: low, B: B, wet: wet, pen: pen });
    }
    opts.sort((a, b) => a.pen - b.pen);
    const o = opts[0];
    const q = (a, b) => (o.low ? [a, b] : [S - b, S - a]);
    const bed = L.add('bed', { primary: true });
    shared.primary = bed;
    if (o.wet >= cl(5)) {
      const wq = q(o.B, S);
      if (o.wet > cl(12)) {
        const bq = q(o.B, o.B + cl(9.5)), cq = q(o.B + cl(9.5), S);
        L.paintR(L.add('bath', { ensuite: bed.id }), fr.rect(u0, bq[0], u1, bq[1]), true);
        L.paintR(L.add('wic', { owner: bed.id }), fr.rect(u0, cq[0], u1, cq[1]), true);
      } else {
        const pb = clamp(Math.round(Lp * 0.6), cl(6), Lp - cl(4));
        L.paintR(L.add('wic', { owner: bed.id }), fr.rect(u0, wq[0], u1 - pb, wq[1]), true);
        L.paintR(L.add('bath', { ensuite: bed.id }), fr.rect(u1 - pb, wq[0], u1, wq[1]), true);
      }
      const bq = q(0, o.B);
      L.paintR(bed, fr.rect(u0, bq[0], u1, bq[1]), true);
    } else {
      L.paintR(bed, fr.rect(u0, 0, u1, S), true);
    }
  }

  function paintPrivate(L, cfg) {
    const fr = cfg.fr, shared = { primary: null };
    if (!cfg.noHall) {
      const hall = L.add('hall');
      L.paintR(hall, fr.rect(0, cfg.hv, cfg.hallLen, cfg.hv + cfg.h), true);
      for (const f of cfg.fixed) {
        if (f.kind !== 'pass') continue;
        const b = cfg.bands.find((x) => x.name === f.band);
        if (b) L.paintR(hall, fr.rect(f.u0, f.v0 != null ? f.v0 : b.v0, f.u1, b.v1), true);
      }
      for (const sg of (cfg.thin || [])) L.paintR(hall, fr.rect(sg.u0, sg.band.v0, sg.u1, sg.band.v1), true);
      cfg.hall = hall;
    }
    // suite block first so the bands know the primary bedroom
    if (cfg.endBlock) paintEndBlock(L, cfg, shared);
    cfg.segs.forEach((seg, i) => paintBandRow(L, fr, seg, cfg.sol.rows[i], shared));
    return shared;
  }

  /* Bedroom plus bath and closet with no hall (small private zones, suites). */
  function laySuite(L, rect, acc, ens) {
    const horiz = rw(rect) >= rh(rect);
    const Lx = horiz ? rw(rect) : rh(rect), Sx = horiz ? rh(rect) : rw(rect);
    let wet = clamp(Math.round(Lx * 0.36), cl(6), cl(11));
    let Lb = Lx - wet;
    if (Lb < cl(11)) { wet = Math.max(0, Lx - cl(11)); Lb = Lx - wet; }
    if (wet < cl(5)) { wet = 0; Lb = Lx; }
    // bedroom at the end nearer the access run
    let bedLow = true;
    const alongLong = (horiz && (acc.side === 'T' || acc.side === 'B')) || (!horiz && (acc.side === 'L' || acc.side === 'R'));
    if (alongLong) {
      const mid = (acc.lo + acc.hi) / 2 - (horiz ? rect.x0 : rect.y0);
      bedLow = mid < Lx / 2;
    } else bedLow = horiz ? acc.side === 'L' : acc.side === 'T';
    const fr = new Frame(rect, horiz ? 'x' : 'y', !bedLow, false);
    const bed = L.add('bed', { primary: true });
    if (wet) {
      let bathS = Sx, wicS = 0;
      if (Sx >= cl(10)) { bathS = clamp(Math.round(Sx * 0.58), cl(5.5), cl(11)); wicS = Sx - bathS; }
      if (ens !== false) {
        L.paintR(L.add('bath', { ensuite: bed.id }), fr.rect(Lb, 0, Lx, bathS), true);
        if (wicS) L.paintR(L.add('wic', { owner: bed.id }), fr.rect(Lb, bathS, Lx, Sx), true);
      } else {
        L.paintR(L.add('wic', { owner: bed.id }), fr.rect(Lb, 0, Lx, Math.min(Sx, cl(8))), true);
      }
    }
    L.paintR(bed, fr.rect(0, 0, Lx, Sx), true);
    return { primary: bed };
  }

  function fillRooms(L, rect, types, dark) {
    const horiz = rw(rect) >= rh(rect);
    const len = horiz ? rw(rect) : rh(rect), across = horiz ? rh(rect) : rw(rect);
    if (across >= cl(26)) {
      // too deep for one row of rooms: two rows back to back
      const h = Math.round(across / 2);
      const a = horiz ? { x0: rect.x0, y0: rect.y0, x1: rect.x1, y1: rect.y0 + h } : { x0: rect.x0, y0: rect.y0, x1: rect.x0 + h, y1: rect.y1 };
      const b = horiz ? { x0: rect.x0, y0: rect.y0 + h, x1: rect.x1, y1: rect.y1 } : { x0: rect.x0 + h, y0: rect.y0, x1: rect.x1, y1: rect.y1 };
      const first = fillRooms(L, a, types, dark);
      const rest = types.slice(first.length).concat(['den', 'exercise', 'office', 'storage']);
      return first.concat(fillRooms(L, b, rest, dark));
    }
    const per = across >= cl(13) ? 15 : 21;                    // deeper rooms are cut shorter
    const k = clamp(Math.round(ft(len) / per), 1, types.length);
    const out = [];
    let ti = 0, di = 0;
    for (let i = 0; i < k; i++) {
      const a = Math.round(len * i / k), b = Math.round(len * (i + 1) / k);
      const sub = horiz ? { x0: rect.x0 + a, y0: rect.y0, x1: rect.x0 + b, y1: rect.y1 } : { x0: rect.x0, y0: rect.y0 + a, x1: rect.x1, y1: rect.y0 + b };
      const ex = sideExposure(L, sub);
      const lit = Math.max(ex.T, ex.B, ex.L, ex.R) >= 0.35;
      // rooms with no outside wall become media or storage rooms
      const type = (lit || !dark) ? types[Math.min(ti++, types.length - 1)] : dark[Math.min(di++, dark.length - 1)];
      const room = L.add(type);
      L.paintR(room, sub, true);
      out.push(room);
    }
    return out;
  }

  /* Lay out a private zone. acc says where circulation arrives:
     { side: 'L'|'R'|'T'|'B', lo, hi } in grid cells along that side. */
  function layPrivate(L, rect, acc, items, ctx) {
    ctx = ctx || {};
    if (!items.length) items = [];
    const hasSuite = items.some((it) => it.t === 'psuite');
    if (items.length === 1 && (items[0].t === 'psuite' || items[0].t === 'pbed') && rectSf(rect) <= 470 && Math.min(rw(rect), rh(rect)) <= cl(17)) {
      return laySuite(L, rect, acc, items[0].t === 'psuite');
    }
    const ex = sideExposure(L, rect);
    const cands = [];
    // hall running away from the access side
    {
      const fr = acc.side === 'L' ? new Frame(rect, 'x', false, true) : acc.side === 'R' ? new Frame(rect, 'x', true, true)
        : acc.side === 'T' ? new Frame(rect, 'y', false, false) : new Frame(rect, 'y', true, false);
      const sd = frameSides(fr), S = fr.S;
      let a0 = fr.toV(acc.lo), a1 = fr.toV(acc.hi);
      if (a0 > a1) { const t = a0; a0 = a1; a1 = t; }
      const h = S >= cl(27) ? cl(4) : cl(3.5);
      if (S >= cl(13)) {
        const hvs = new Set();
        if (ctx.hv != null) hvs.add(ctx.hv);
        hvs.add(Math.round((S - h) / 2));
        for (const ds of [cl(6), cl(7.5)]) { hvs.add(ds); hvs.add(S - h - ds); }
        hvs.add(0); hvs.add(S - h);
        const seen = new Set();
        hvs.forEach((hv0) => {
          let hv = hv0;
          if (a1 - a0 < S && a1 - a0 >= h) hv = clamp(hv, a0, a1 - h);
          if (hv < 0 || hv + h > S || seen.has(hv)) return;
          seen.add(hv);
          for (const eb of (hasSuite && !ctx.noEndBlock ? [false, true] : [false])) {
            const c = tryHall(fr, hv, h, items, { endBlock: eb, fixed: [], extLo: ex[sd.lo] >= 0.5, extHi: ex[sd.hi] >= 0.5, noLdry: ctx.noLdry });
            if (!c) continue;
            if (S >= cl(19.5) && ((hv === 0 && ex[sd.lo] >= 0.5) || (hv === S - h && ex[sd.hi] >= 0.5))) c.cost += 3;
            if (ctx.hv != null && hv === ctx.hv) c.cost -= 0.8;
            if (ctx.endBlock === 'no' && eb) c.cost += 2.5;
            if (ctx.endBlock === 'yes' && !eb) c.cost += 2.5;
            cands.push(c);
          }
        });
      }
    }
    // hall along the access side, or rooms opening straight onto it
    {
      const mid = (acc.lo + acc.hi) / 2;
      const vert = acc.side === 'L' || acc.side === 'R';
      const flip = vert ? (mid - rect.y0 > rh(rect) / 2) : (mid - rect.x0 > rw(rect) / 2);
      const fr = acc.side === 'L' ? new Frame(rect, 'y', flip, false) : acc.side === 'R' ? new Frame(rect, 'y', flip, true)
        : acc.side === 'T' ? new Frame(rect, 'x', flip, false) : new Frame(rect, 'x', flip, true);
      const sd = frameSides(fr), S = fr.S;
      let a0 = fr.toU(acc.lo), a1 = fr.toU(acc.hi);
      if (a0 > a1) { const t = a0; a0 = a1; a1 = t; }
      const h = cl(3.5);
      if (S - h >= cl(9.5) && S - h <= cl(22)) {
        const c = tryHall(fr, 0, h, items, { endBlock: false, fixed: [], extLo: false, extHi: ex[sd.hi] >= 0.5, noLdry: ctx.noLdry });
        if (c) { c.cost += 0.8; cands.push(c); }
      }
      if (S >= cl(23) && a1 - a0 >= h) {
        const hv = Math.round((S - h) / 2);
        const su = clamp(Math.round((a0 + a1) / 2 - h / 2), a0, a1 - h);
        const c = tryHall(fr, hv, h, items, { endBlock: false, fixed: [{ band: 'B', u0: su, u1: su + h, kind: 'pass' }], extLo: false, extHi: ex[sd.hi] >= 0.5, noLdry: ctx.noLdry });
        if (c) { c.cost += 1.2; cands.push(c); }
      }
      if (S >= cl(9.5) && S <= cl(17)) {
        const band = { name: 'A', v0: 0, v1: S, hallLow: true, ext: ex[sd.hi] >= 0.5, svc: false, u0: 0, u1: fr.L };
        const segs = privSegments(band, []);
        const sol = solveRows(segs, items, { noLdry: ctx.noLdry });
        if (sol) cands.push({ fr: fr, hv: 0, h: 0, hallLen: fr.L, bands: [band], segs: segs, sol: sol, cost: sol.cost + 4, endBlock: false, fixed: [], noHall: true });
      }
    }
    cands.sort((a, b) => a.cost - b.cost);
    const pick = cands[Math.min(ctx.alt || 0, cands.length - 1)];
    if (!pick && (ctx.depth || 0) < 8 && items.length > 1) {
      // too much program for this zone: try the next smaller one
      const next = degrade(items);
      if (next) return layPrivate(L, rect, acc, next, Object.assign({}, ctx, { depth: (ctx.depth || 0) + 1, wish: ctx.wish || items }));
    }
    if (!pick && Math.min(rw(rect), rh(rect)) < cl(9)) {
      // too shallow for bedrooms: a row of service rooms, none longer than a room should be
      const wish = ctx.wish || items, horiz = rw(rect) >= rh(rect), len = horiz ? rw(rect) : rh(rect);
      const types = [];
      if (wish.some((it) => it.t === 'bath')) types.push('bath');
      if (wish.some((it) => it.t === 'ldry') && !ctx.noLdry) types.push('ldry');
      for (const t of ['storage', 'mech', 'storage', 'storage', 'storage', 'storage']) types.push(t);
      const k = clamp(Math.ceil(ft(len) / 10), 1, types.length);
      for (let i = 0; i < k; i++) {
        const a = Math.round(len * i / k), b = Math.round(len * (i + 1) / k);
        L.paintR(L.add(types[i]), horiz ? { x0: rect.x0 + a, y0: rect.y0, x1: rect.x0 + b, y1: rect.y1 } : { x0: rect.x0, y0: rect.y0 + a, x1: rect.x1, y1: rect.y0 + b }, true);
      }
      return { primary: null };
    }
    if (!pick) {
      // nothing fits cleanly: split the zone into plain rooms
      const types = [], wish = ctx.wish || items;
      wish.forEach((it) => { if (it.t === 'psuite' || it.t === 'pbed' || it.t === 'bed') types.push('bed'); });
      wish.forEach((it) => { if (it.t === 'bath') types.splice(Math.min(1, types.length), 0, 'bath'); });
      while (types.length < 6) types.push(types.length % 2 ? 'office' : 'bonus');
      const rooms = fillRooms(L, rect, types);
      if (rooms[0] && rooms[0].type === 'bed') rooms[0].primary = true;
      return { primary: rooms[0] || null };
    }
    return paintPrivate(L, pick);
  }

  /* ====================================================================== *
   *  12. Garage and service block
   * ====================================================================== */

  function layGarage(L, g) {
    const room = L.add('garage', { bays: g.bays });
    L.paintR(room, g.rect, true);
    L.meta.garage = { rect: g.rect, bays: g.bays };
    if (!g.svc) return;
    const r = g.svc, len = rw(r);
    const types = len < cl(11) ? ['ldry'] : len < cl(17) ? ['mud', 'ldry'] : len < cl(30) ? ['mud', 'ldry', 'storage'] : ['mud', 'ldry', 'storage', 'shop'];
    const spec = { mud: [5, 7, 9], ldry: [5.5, 7, 10], storage: [4, 8, 14], shop: [8, 12, 40] };
    const row = types.map((t) => ({ t: t, mn: cl(spec[t][0]), pf: cl(spec[t][1]), mx: cl(spec[t][2]) }));
    const widths = fitRow(row, len) || [len];
    let x = g.houseSide === 'L' ? r.x0 : r.x1;
    row.forEach((it, i) => {
      const room2 = L.add(it.t);
      if (g.houseSide === 'L') { L.paint(room2, x, r.y0, x + widths[i], r.y1, true); x += widths[i]; }
      else { L.paint(room2, x - widths[i], r.y0, x, r.y1, true); x -= widths[i]; }
    });
    L.meta.laundry = true;
    L.meta.mud = types.indexOf('mud') >= 0;
  }

  /* ====================================================================== *
   *  13. Living wing: entry, great room, kitchen, dining and support rooms
   * ====================================================================== */

  const FRONT_ORDER = [
    { svc: 0, kitchen: 1, dining: 2, stair: 3, pwdr: 4, mbath: 4, entry: 5, office: 6, den: 6.5, guest: 7, gbath: 7.1, storage: 0.5 },
    { svc: 0, stair: 1, entry: 2, pwdr: 3, mbath: 3, kitchen: 4, dining: 5, office: 6, den: 6.5, guest: 7, gbath: 7.1, storage: 0.5 }
  ];

  function layLiving(L, rect, ctx) {
    const Wd = rw(rect), Dp = rh(rect);
    const fr = new Frame(rect, 'x', ctx.garageSide === 'R', true);   // u from the garage side, v from the street side
    const ord = FRONT_ORDER[(ctx.variant || 0) & 1];
    const info = { laundry: false, powder: false, guest: false, mainBath: false, dining: false, stair: null, lineY: null };
    const I = (t, mn, pf, mx, pr, o) => ({ t: t, mn: cl(mn), pf: cl(pf), mx: cl(mx), pr: pr, ord: o });
    const wantStair = ctx.stair === 'stair' || ctx.stair === 'reserve';
    const R = (u0, v0, u1, v1) => fr.rect(u0, v0, u1, v1);

    const placeStair = (u0, u1, v0, v1, rearEdge) => {
      // rearEdge true: block sits against v1 (a band line) and opens toward the rear
      const d = v1 - v0, sd = rearEdge ? Math.min(d, cl(12.5)) : Math.min(d, cl(12.5), Math.max(cl(10), d - cl(8)));
      const sv0 = rearEdge ? v1 - sd : v0, sv1 = sv0 + sd;
      const room = L.add(ctx.stair === 'reserve' ? 'storage' : 'stair', ctx.stair === 'reserve' ? { reserve: true } : {});
      const g = R(u0, sv0, u1, sv1);
      L.paintR(room, g, true);
      info.stair = { rect: g, id: room.id, open: 'T' };
      const rest = d - sd;
      if (rest >= cl(2.5)) {
        if (rearEdge) L.paintR(L.add('coat'), R(u0, v0, u1, sv0), true);
        else L.paintR(L.add('hall'), R(u0, sv1, u1, v1), true);
      } else if (rest > 0) L.paintR(room, R(u0, v0, u1, v1), true);
    };

    const seatEntry = (pk) => {
      if (!ctx.streetOpen) return;
      const ei = pk.row.findIndex((it) => it.t === 'entry');
      if (ei < 0) return;
      const open = (row, widths, idx) => {
        let u = 0;
        for (let i = 0; i < idx; i++) u += widths[i];
        const g = fr.rect(u, 0, u + widths[idx], 1);
        return ctx.streetOpen(g.x0, g.x1);
      };
      let best = { n: open(pk.row, pk.widths, ei), at: ei };
      if (best.n >= cl(4)) return;
      const item = pk.row[ei], w = pk.widths[ei];
      const row = pk.row.filter((x, i) => i !== ei), widths = pk.widths.filter((x, i) => i !== ei);
      for (let at = 0; at <= row.length; at++) {
        const r2 = row.slice(0, at).concat([item], row.slice(at)), w2 = widths.slice(0, at).concat([w], widths.slice(at));
        const n = open(r2, w2, at);
        if (n > best.n + 1 || (n >= cl(4) && best.n < cl(4))) best = { n: n, at: at, row: r2, widths: w2 };
        if (best.n >= w) break;
      }
      if (best.row) { pk.row = best.row; pk.widths = best.widths; }
    };

    const paintFront = (pk, v0, v1, kitchenSpan) => {
      const d = v1 - v0;
      seatEntry(pk);
      let u = 0;
      pk.row.forEach((it, i) => {
        const u0 = u, u1 = u + pk.widths[i];
        u = u1;
        switch (it.t) {
          case 'svc': {
            const behind = kitchenSpan && Math.min(u1, kitchenSpan[1]) - Math.max(u0, kitchenSpan[0]) >= cl(3);
            const pd = (ctx.pantry !== false && behind && d >= cl(10.5) && u1 - u0 >= cl(5.5)) ? clamp(d - cl(6.5), cl(3.5), cl(5)) : 0;
            const t = ctx.laundry ? 'ldry' : (ctx.mud ? 'mud' : 'storage');
            L.paintR(L.add(t), R(u0, v0, u1, v1 - pd), true);
            if (pd) L.paintR(L.add('pantry'), R(u0, v1 - pd, u1, v1), true);
            if (ctx.laundry) info.laundry = true;
            break;
          }
          case 'pwdr': {
            const pd = d <= cl(8.5) ? d : clamp(Math.round(d * 0.55), cl(5), cl(7));
            L.paintR(L.add('pwdr'), R(u0, v0, u1, v0 + pd), true);
            if (pd < d) L.paintR(L.add('coat'), R(u0, v0 + pd, u1, v1), true);
            info.powder = true;
            break;
          }
          case 'mbath': {
            const bd = d <= cl(11.5) ? d : cl(9);
            L.paintR(L.add('bath'), R(u0, v0, u1, v0 + bd), true);
            if (bd < d) L.paintR(L.add('coat'), R(u0, v0 + bd, u1, v1), true);
            info.mainBath = true;
            break;
          }
          case 'stair': placeStair(u0, u1, v0, v1, true); break;
          case 'guest': {
            const b = L.add('bed', { guest: true });
            L.paintR(b, R(u0, v0, u1, v1), true);
            if (u1 - u0 >= cl(12.5)) L.paintR(L.add('clo', { owner: b.id }), R(u1 - cl(2.5), v1 - Math.min(d - cl(4), cl(6)), u1, v1), false);
            info.guest = true; info.guestRoom = b;
            break;
          }
          case 'gbath': {
            const bd = d <= cl(11.5) ? d : cl(9);
            const b = L.add('bath', { ensuite: info.guestRoom ? info.guestRoom.id : -1 });
            L.paintR(b, R(u0, v0, u1, v0 + bd), true);
            if (bd < d && info.guestRoom) L.paintR(L.add('wic', { owner: info.guestRoom.id }), R(u0, v0 + bd, u1, v1), true);
            else if (bd < d) L.paintR(b, R(u0, v0, u1, v1), true);
            info.mainBath = true;
            break;
          }
          default: {
            L.paintR(L.add(it.t), R(u0, v0, u1, v1), true);
            if (it.t === 'dining') info.dining = true;
          }
        }
      });
    };

    const paintPlain = (pk, v0, v1) => {
      let u = 0, span = null;
      pk.row.forEach((it, i) => {
        const u0 = u, u1 = u + pk.widths[i];
        u = u1;
        L.paintR(L.add(it.t), R(u0, v0, u1, v1), true);
        if (it.t === 'kitchen') span = [u0, u1];
        if (it.t === 'dining') info.dining = true;
      });
      return span;
    };

    const frontFill = (gap, k, row) => {
      const has = (t) => row.some((it) => it.t === t);
      if (!has('office') && gap >= 7) return I('office', 9.5, 11, 13.5, 5, ord.office);
      if (!has('den') && gap >= 7) return I('den', 9.5, 11, 13.5, 5, ord.den);
      if (!has('storage')) return I('storage', 4, 6, 10, 5, ord.storage);
      return null;
    };
    const rearFill = (gap, k, row) => {
      const has = (t) => row.some((it) => it.t === t);
      if (!has('dining') && !has('nook') && has('kitchen') && gap >= 6) return I('nook', 8, 10, 12, 5, 1);
      if (!has('family') && gap >= 9) return I('family', 13, 16, 22, 5, 3);
      if (!has('sunroom')) return I('sunroom', 9, 12, 16, 5, 4);
      if (!has('rec')) return I('rec', 13, 16, 22, 5, 5);
      return null;
    };

    const frontLists = (kitchenHere, diningHere) => {
      const req = [], opt = [];
      if (kitchenHere) req.push(I('kitchen', 9, 11, 14, 0, ord.kitchen));
      if (diningHere) opt.push(I('dining', 10, 12, 15, 1, ord.dining));
      if (wantStair) req.push(I('stair', 7, 7, 7.5, 0, ord.stair));
      if (ctx.entry !== false) req.push(I('entry', 5.5, 7, 9.5, 0, ord.entry));
      if (ctx.powder) opt.push(I('pwdr', 4.5, 5, 5.5, 0.5, ord.pwdr));
      if (ctx.mainBath && !ctx.guest) opt.push(I('mbath', 5.5, 6, 8, 2, ord.mbath));
      if (ctx.laundry || ctx.pantry) opt.push(I('svc', 5.5, 6.5, 8.5, ctx.laundry ? 1.5 : 3.5, ord.svc));
      if (ctx.guest) {
        opt.push(I('guest', 10, 11.5, 14, 2.5, ord.guest));
        if (ctx.mainBath) opt.push(I('gbath', 5.5, 6, 8, 2.6, ord.gbath));
      }
      if (ctx.office) opt.push(I('office', 9.5, 11, 13.5, 4, ord.office));
      return { req: req, opt: opt };
    };

    // powder room or bath with the laundry or a coat closet behind it
    const utilBlock = (u0, u1, v0, v1) => {
      const d = v1 - v0, fd = clamp(Math.round(d * 0.42), cl(5), cl(8));
      let used = 0;
      if (ctx.powder) { L.paintR(L.add('pwdr'), R(u0, v0, u1, v0 + fd), true); info.powder = true; used = fd; }
      else if (ctx.mainBath) { used = Math.min(d, cl(9)); L.paintR(L.add('bath'), R(u0, v0, u1, v0 + used), true); info.mainBath = true; }
      if (d - used >= cl(3)) {
        const ld = d - used > cl(13) ? cl(8) : d - used;
        L.paintR(L.add(ctx.laundry ? 'ldry' : 'coat'), R(u0, v0 + used, u1, v0 + used + ld), true);
        if (ld < d - used) L.paintR(L.add('storage'), R(u0, v0 + used + ld, u1, v1), true);
        if (ctx.laundry) info.laundry = true;
      }
    };

    const rowMin = cl(22) + (wantStair ? cl(7) : 0);            // kitchen and great room side by side, plus a stair
    if ((Dp >= cl(16) && (Wd < cl(20) || (Dp < cl(22.5) && Wd < rowMin - cl(1)))) || (Dp >= cl(12) && Dp < cl(16) && Wd < cl(16) + (wantStair ? cl(4) : 0))) {
      // narrow living zone: great room toward the street, kitchen across the
      // back, a dining room between them when the zone runs deep
      let kd = clamp(Math.round(Dp * 0.38), cl(8), cl(13));
      if (Dp - kd < cl(11)) kd = Math.max(Dp < cl(16) ? cl(6) : cl(7), Dp - cl(11));
      let dd = 0;
      if (ctx.dining !== false && Dp - kd >= cl(25)) dd = clamp(Dp - kd - cl(17), cl(9), cl(13));
      const gd = Dp - kd - dd;
      let ku = Wd;
      if ((ctx.powder || ctx.mainBath || ctx.laundry) && Wd >= cl(14.5)) { ku = Wd - cl(5.5); utilBlock(ku, Wd, gd + dd, Dp); }
      L.paintR(L.add('kitchen'), R(0, gd + dd, ku, Dp), true);
      if (dd) { L.paintR(L.add('dining'), R(0, gd, Wd, gd + dd), true); info.dining = true; }
      let gu = Wd;
      if (wantStair) {
        // a wide stair starts at the back of the room; a single flight starts at the door
        const wide = Wd >= cl(18), sw = wide ? cl(7) : cl(4);
        const sv = wide ? 0 : cl(4.5), sd = Math.min(gd - sv, cl(12.5));
        const room = L.add(ctx.stair === 'reserve' ? 'storage' : 'stair', ctx.stair === 'reserve' ? { reserve: true } : {});
        const g = R(Wd - sw, sv, Wd, sv + sd);
        L.paintR(room, g, true);
        info.stair = { rect: g, id: room.id, open: wide ? 'T' : 'B' };
        if (!wide && ctx.entry !== false) L.paintR(L.add('entry'), R(Wd - cl(5.5), 0, Wd, sv), true);
        gu = Wd - sw;
      } else if (ctx.entry !== false && Wd >= cl(15) && gd >= cl(13)) {
        L.paintR(L.add('entry'), R(Wd - cl(5.5), 0, Wd, cl(6)), true);       // a vestibule at the door
      }
      L.paintR(L.add('great'), R(0, 0, Wd, gd), true);
      info.lineY = info.stair ? info.stair.rect.y0 : null;
      return info;
    }

    if (Dp < cl(22.5)) {
      // one band: rooms side by side, entry hall at the far end
      const req = [], opt = [];
      if (ctx.kitchen !== false) req.push(I('kitchen', 9, 12, 16, 0, 0));
      if (ctx.dining !== false) opt.push(I('dining', 9, 11, 14, 2, 1));
      req.push(I('great', 13, 17, 24, 0, 2));
      if (wantStair) req.push(I('stair', 7, 7, 7.5, 0, 3));
      if (ctx.powder || ctx.laundry || ctx.mainBath) opt.push(I('util', 5, 5.5, 7, 1, 4));
      // when the row is tight the front door opens straight into the great room
      if (ctx.entry !== false && Wd >= sumOf(req, 'mn') + cl(3.5)) req.push(I('entry', 5, 6, 8, 0, 5));
      if (ctx.guest) opt.push(I('guest', 10, 11.5, 14, 3, 6));
      const pk = packRow(Wd, req, opt, (gap, k, row) => rearFill(gap, k, row));
      let u = 0;
      pk.row.forEach((it, i) => {
        const u0 = u, u1 = u + pk.widths[i];
        u = u1;
        if (it.t === 'stair') placeStair(u0, u1, 0, Dp, false);
        else if (it.t === 'util') utilBlock(u0, u1, 0, Dp);
        else if (it.t === 'guest') {
          const b = L.add('bed', { guest: true });
          L.paintR(b, R(u0, 0, u1, Dp), true);
          info.guest = true;
        } else {
          L.paintR(L.add(it.t), R(u0, 0, u1, Dp), true);
          if (it.t === 'dining') info.dining = true;
        }
      });
      info.lineY = info.stair ? info.stair.rect.y0 : null;
      return info;
    }

    if (Dp <= cl(39)) {
      let df = ctx.df != null ? ctx.df : Math.round((Dp - cl(4)) / 2);
      df = clamp(df, cl(9.5), Math.max(cl(9.5), Math.min(cl(15), Dp - cl(13))));
      const kitRear = ctx.kitchen !== false && Wd >= cl(24);
      const rReq = [], rOpt = [];
      if (kitRear) rReq.push(I('kitchen', 10, 13, 18, 0, 0));
      if (ctx.dining !== false && Wd >= cl(34)) rOpt.push(I('dining', 9.5, 12, 16, 1, 1));
      rReq.push(I('great', 14, 18, 26, 0, 2));
      const rear = packRow(Wd, rReq, rOpt, rearFill);
      const dinRear = rear.row.some((it) => it.t === 'dining');
      const fl = frontLists(ctx.kitchen !== false && !kitRear, ctx.dining !== false && !dinRear);
      const front = packRow(Wd, fl.req, fl.opt, frontFill);
      const span = paintPlain(rear, df, Dp);
      paintFront(front, 0, df, span);
      info.lineY = rect.y1 - df;
      return info;
    }

    // deep living wings: front band, then public bands back to the great room
    {
      const df = cl(12);
      const k = Math.max(2, Math.round((Dp - df) / cl(17)));
      const dr = clamp(Math.round((Dp - df) / k) + cl(1), cl(15), cl(22));
      const dm = Math.floor((Dp - df - dr) / (k - 1));
      const lines = [df];
      for (let i = 1; i < k; i++) lines.push(df + dm * i);
      lines[k - 1] = Dp - dr;
      lines.push(Dp);
      const rear = packRow(Wd, [I('great', 14, 20, 28, 0, 2)], [], rearFill);
      paintPlain(rear, lines[k - 1], Dp);
      let span = null;
      const names = ['family', 'media', 'rec', 'exercise'];
      let used = 0;
      for (let b = k - 2; b >= 0; b--) {
        const req = [], opt = [];
        if (b === 0) {
          if (ctx.kitchen !== false) req.push(I('kitchen', 10, 14, 18, 0, 0));
          if (ctx.dining !== false) opt.push(I('dining', 10, 13, 16, 1, 1));
        } else req.push(I(names[Math.min(used++, names.length - 1)], 13, 18, 26, 0, 2));
        const row = packRow(Wd, req, opt, (gap, kk, cur) => {
          const has = (t) => cur.some((it) => it.t === t);
          for (const t of names) if (!has(t) && !L.rooms.some((q) => q.type === t)) return I(t, 13, 16, 22, 5, 3);
          if (!has('office')) return I('office', 9.5, 11, 13.5, 5, 4);
          if (!has('storage')) return I('storage', 4, 6, 10, 5, 5);
          return null;
        });
        const sp = paintPlain(row, lines[b], lines[b + 1]);
        if (b === 0) span = sp;
      }
      const fl = frontLists(false, false);
      const front = packRow(Wd, fl.req, fl.opt, frontFill);
      paintFront(front, 0, df, span);
      info.lineY = rect.y1 - df;
      return info;
    }
  }

  /* A street facing strip beside the garage that leads back to the living
     rooms: entry at the door, stair and powder room along the way. */
  function layEntryStrip(L, r, ctx) {
    const w = rw(r), d = rh(r);
    const info = { stair: null, powder: false };
    const entry = L.add('entry');
    const stairSide = ctx.wallSide === 'R' ? 'R' : 'L';          // stair hugs the garage wall
    const wantStair = (ctx.stair === 'stair' || ctx.stair === 'reserve') && w >= cl(10) && d >= cl(17);
    let y = r.y1 - clamp(Math.round(d * 0.3), cl(5.5), cl(9));
    const block = (bw, bd) => (stairSide === 'L' ? { x0: r.x0, y0: y - bd, x1: r.x0 + bw, y1: y } : { x0: r.x1 - bw, y0: y - bd, x1: r.x1, y1: y });
    if (wantStair) {
      const sd = Math.min(cl(12), y - r.y0);
      const g = block(Math.min(cl(7), w - cl(3)), sd);
      const room = L.add(ctx.stair === 'reserve' ? 'storage' : 'stair', ctx.stair === 'reserve' ? { reserve: true } : {});
      L.paintR(room, g, true);
      info.stair = { rect: g, id: room.id, open: 'B' };            // entered from the foyer at the door
      y -= sd;
    }
    if (ctx.powder && w >= cl(8) && y - r.y0 >= cl(5.5)) {
      const pd = Math.min(cl(6.5), y - r.y0);
      L.paintR(L.add('pwdr'), block(Math.min(cl(5.5), w - cl(3)), pd), true);
      info.powder = true;
      y -= pd;
    }
    if (w >= cl(8) && y - r.y0 >= cl(3)) L.paintR(L.add('coat'), block(Math.min(cl(5), w - cl(3)), Math.min(cl(3), y - r.y0)), true);
    L.paintR(entry, r, true);
    return info;
  }

  /* ====================================================================== *
   *  14. Where circulation reaches a zone, small leftover wings
   * ====================================================================== */

  const ACCESS_SCORE = {
    hall: 5, entry: 4.5, stair: 4, great: 4, family: 4, living: 4, loft: 4, dining: 3, nook: 2.5, kitchen: 2, sunroom: 2.5, rec: 3,
    bonus: 2, sitting: 2, office: 1, den: 1, mud: 1, ldry: 0.6, bed: 0.4, garage: 0.3, storage: 0.3, bath: 0.2
  };

  function findAccess(L, rect) {
    let best = null, fallback = null;
    const scan = (side, fixed, s0, s1) => {
      const vert = side === 'L' || side === 'R';
      const shortSide = vert ? rh(rect) <= rw(rect) : rw(rect) <= rh(rect);
      let run = null;
      const close = () => {
        if (!run) return;
        const len = run.hi - run.lo;
        if (run.good && len >= cl(3.5)) {
          const val = run.score * (shortSide ? 1.25 : 1);
          if (!best || val > best.val) best = { side: side, lo: run.lo, hi: run.hi, val: val, good: true, room: run.top };
        } else if (!run.good && len >= cl(3)) {
          const val = run.score * (shortSide ? 1.25 : 1);
          if (!fallback || val > fallback.val) fallback = { side: side, lo: run.lo, hi: run.hi, val: val, good: false, room: run.top };
        }
        run = null;
      };
      for (let s = s0; s < s1; s++) {
        const id = vert ? L.at(fixed, s) : L.at(s, fixed);
        if (id < 0) { close(); continue; }
        const sc = ACCESS_SCORE[L.rooms[id].type] || 0.1;
        const good = sc >= 2;
        if (!run || run.good !== good) { close(); run = { lo: s, hi: s + 1, score: 0, good: good, cnt: {}, top: id }; }
        run.hi = s + 1; run.score += sc;
        run.cnt[id] = (run.cnt[id] || 0) + sc;
        if (run.cnt[id] > (run.cnt[run.top] || 0)) run.top = id;
      }
      close();
    };
    scan('L', rect.x0 - 1, rect.y0, rect.y1);
    scan('R', rect.x1, rect.y0, rect.y1);
    scan('T', rect.y0 - 1, rect.x0, rect.x1);
    scan('B', rect.y1, rect.x0, rect.x1);
    if (best) return best;
    if (fallback) return fallback;
    return { side: 'B', lo: rect.x0, hi: rect.x1, val: 0, good: false, room: -1, none: true };
  }

  /* A small wing or bump takes one room that suits its neighbors. */
  function laySatellite(L, rect, st) {
    const acc = findAccess(L, rect);
    const sf = rectSf(rect), a = ft(Math.min(rw(rect), rh(rect))), b = ft(Math.max(rw(rect), rh(rect)));
    if (b > 16 && a < 12 && sf < 420) {
      // long and shallow: cut it into rooms and place each one
      const k = Math.ceil(b / 13), horiz = rw(rect) >= rh(rect), len = horiz ? rw(rect) : rh(rect);
      for (let i = 0; i < k; i++) {
        const p = Math.round(len * i / k), q = Math.round(len * (i + 1) / k);
        laySatellite(L, horiz ? { x0: rect.x0 + p, y0: rect.y0, x1: rect.x0 + q, y1: rect.y1 } : { x0: rect.x0, y0: rect.y0 + p, x1: rect.x1, y1: rect.y0 + q }, st);
      }
      return;
    }
    const nb = acc.room >= 0 ? L.rooms[acc.room] : null;
    const g = nb ? (GROUP[nb.type] || 'bon') : 'none';
    let type = 'storage', props = {};
    if (g === 'liv' || g === 'fam' || g === 'kit' || g === 'din' || g === 'ent') {
      if (sf >= 420) { fillRooms(L, rect, st.family ? ['rec', 'office'] : ['family', 'sunroom']); st.family = true; return; }
      if (sf >= 190 && a >= 12) { type = st.family ? 'rec' : 'family'; st.family = true; }
      else if (sf >= 100 && a >= 9) { if (!st.dining) { type = 'dining'; st.dining = true; } else type = (g === 'kit' ? 'nook' : 'sunroom'); }
      else if (sf >= 60 && a >= 6.5) type = (g === 'kit' || g === 'din') && !st.nook ? 'nook' : (st.sun ? 'storage' : 'sunroom');
      else type = (g === 'kit' || g === 'din') ? 'nook' : 'storage';
      if (type === 'nook') st.nook = true;
      if (type === 'sunroom') st.sun = true;
    } else if (g === 'hal' || g === 'str') {
      if (sf >= 110 && a >= 9.5) type = st.bedsLeft > 0 ? 'bed' : 'office';
      else if (sf >= 38 && sf <= 120 && a >= 5 && st.bathsLeft > 0) type = 'bath';
      else if (sf >= 70 && a >= 7.5) type = 'office';
      else type = sf < 30 ? 'linen' : 'storage';
      if (type === 'bed') st.bedsLeft--;
      if (type === 'bath') st.bathsLeft--;
    } else if (g === 'bed') {
      if (sf <= 120) { type = 'wic'; props = { owner: nb.id }; }
      else type = 'sitting';
    } else if (g === 'gar') type = sf >= 150 ? 'shop' : 'storage';
    else type = sf >= 150 && a >= 10 ? 'bonus' : 'storage';
    L.paintR(L.add(type, props), rect, true);
  }

  /* ====================================================================== *
   *  15. Ground level planning: garage, zoning, variants
   * ====================================================================== */

  function columnFloor(mask, W, H) {
    const out = new Int32Array(W).fill(-1);
    for (let x = 0; x < W; x++) for (let y = H - 1; y >= 0; y--) if (mask[y * W + x]) { out[x] = y; break; }
    return out;
  }
  function frontageLen(colFloor, r) {
    let n = 0;
    for (let x = r.x0; x < r.x1; x++) if (colFloor[x] === r.y1 - 1) n++;
    return n;
  }

  function areaNeeds(lp) {
    const ens = lp.full >= 2;
    let priv = (ens ? 330 : 225) + Math.max(0, lp.beds - 1) * 145 + (ens ? lp.full - 1 : lp.full) * 55;
    priv *= 1.12;
    const live = 780 + (lp.stair && lp.stair !== 'none' ? 70 : 0);
    return { live: live, priv: priv };
  }

  /* Share of the open floor that goes to living space. Small houses squeeze
     both zones toward their minimums together. */
  function livingShare(lp, total) {
    const need = areaNeeds(lp);
    const liveMin = 380, privMin = need.priv * 0.82;
    let live = need.live, priv = need.priv;
    if (total < live + priv) {
      const t = clamp((total - (liveMin + privMin)) / ((live + priv) - (liveMin + privMin)), 0, 1);
      live = liveMin + t * (live - liveMin);
      priv = privMin + t * (priv - privMin);
    } else {
      // a bigger house gets bigger living, dining and den space; the bedroom
      // wing takes only a modest share of the extra floor
      const extra = total - (live + priv);
      priv += extra * 0.2;
      live += extra * 0.8;
    }
    return clamp(live / (live + priv), 0.3, 0.72);
  }

  /* Shortest hall wing (cells) that still holds the private rooms. */
  function privMinLen(lp, across) {
    const items = privateItems(lp, false);
    const dbl = across >= cl(23);
    const d = ft(dbl ? (across - cl(3.5)) / 2 : across - cl(3.5));
    let sum = 0;
    for (const it of items) sum += sized(it, d).mn;
    return dbl ? Math.ceil(sum / 2) + 1 : sum;
  }

  /* Candidate garage positions on the street side, best first. */
  function garageOptions(env, bays) {
    const W = env.W, H = env.H, mask = env.mask;
    const out = [];
    if (bays > 0) {
      const bb = maskBounds(mask, W, H);
      const dec = decompose(mask, W, H, cl(10), cl(10) * cl(10), 8);
      const GW = { 1: [12, 13, 15], 2: [20, 22, 25], 3: [30, 32, 35] };
      for (let b = bays; b >= 1 && (b >= bays - 1 || !out.length); b--) {
        const gmn = cl(GW[b][0]), gpf = cl(GW[b][1]), gmx = cl(GW[b][2]);
        for (const R of dec.rects) {
          const hR = rh(R), wR = rw(R);
          if (hR < cl(18)) continue;
          const ivs = [];
          let run = null;
          for (let x = R.x0; x < R.x1; x++) {
            if (env.colFloor[x] === R.y1 - 1) { if (run) run[1] = x + 1; else { run = [x, x + 1]; ivs.push(run); } }
            else run = null;
          }
          for (const iv of ivs) {
            const len = iv[1] - iv[0];
            if (len < gmn) continue;
            const mk = (x0, gw, tag, bare) => {
              let gd = hR, svc = null;
              if (hR > cl(27)) {
                gd = cl(23);
                const rest = hR - gd;
                if (rest < cl(5)) gd = hR;
                else if (!(bare && rest > cl(13))) {
                  const sd = rest > cl(13) ? cl(7) : rest;
                  svc = { x0: x0, x1: x0 + gw, y0: R.y1 - gd - sd, y1: R.y1 - gd };
                }
                if (rest > cl(13) && !bare) mk(x0, gw, tag, true);
              }
              const rect = { x0: x0, y0: R.y1 - gd, x1: x0 + gw, y1: R.y1 };
              let pre = 0;
              if (x0 === bb.x0 || x0 + gw === bb.x1) pre += 3;
              if (R.y1 === bb.y1) pre += 2;
              if (tag === 'whole') pre += 5;
              const lrem = x0 - R.x0, rrem = R.x1 - (x0 + gw);
              if ((lrem > 0 && lrem < cl(10)) || (rrem > 0 && rrem < cl(10))) pre -= 4;
              const atLeft = (x0 - bb.x0) <= (bb.x1 - (x0 + gw));
              if (out.some((o) => o.rect.x0 === rect.x0 && o.rect.y0 === rect.y0 && o.rect.x1 === rect.x1 && !o.svc === !svc)) return;
              // a wing that is garage sized and faces the street is the garage; fewer bays than the records suggest costs
              out.push({ rect: rect, svc: svc, bays: b, pre: pre, houseSide: atLeft ? 'R' : 'L', pen: (bays - b) * 9 - (tag === 'whole' ? 10 : 0) });
            };
            if (len <= gmx + cl(1)) mk(iv[0], len, (len >= wR - 1 && hR <= cl(27)) ? 'whole' : 'fit');
            else {
              mk(iv[0], gpf, 'left'); mk(iv[1] - gpf, gpf, 'right');
              mk(iv[0], gmn, 'left'); mk(iv[1] - gmn, gmn, 'right');
            }
          }
        }
      }
      out.sort((a, b) => b.pre - a.pre);
    }
    const total = countCells(mask);
    const top = out.filter((o) => {
      const used = rarea(o.rect) + (o.svc ? rarea(o.svc) : 0);
      return total - used >= Math.max(cl(20) * cl(18), total * 0.5);       // the house still needs room to live in
    }).slice(0, 6);
    // the plan without a garage competes too, at a price above one lost bedroom:
    // it wins only when every garage position ruins the house
    top.push({ rect: null, svc: null, bays: 0, pen: bays ? 70 : 0 });
    return top;
  }

  function zonings(env, lp, g, majors) {
    if (!majors.length) return [];
    const total = majors.reduce((a, w) => a + w.sf, 0);
    const allLiving = () => ({ pieces: majors.map((w) => ({ r: w.r, role: 'L' })), pen: 0 });
    if (lp.kind !== 'single' || lp.beds <= 0) return [allLiving()];
    const targetL = total * livingShare(lp, total);
    const gr = g.rect ? [g.rect].concat(g.svc ? [g.svc] : []) : [];
    const touchG = (r) => gr.reduce((a, q) => a + rectContact(r, q), 0);
    const out = [], cur = [];
    const evalOpt = () => {
      const pieces = [];
      let aL = 0, mixed = -1, pen = 0;
      cur.forEach((role, i) => {
        const w = majors[i];
        if (role === 'L') { pieces.push({ r: w.r, role: 'L' }); aL += w.sf; }
        else if (role === 'S') pieces.push({ r: w.r, role: 'S' });
        else mixed = i;
      });
      if (mixed >= 0) {
        const R = majors[mixed].r, horiz = rw(R) >= rh(R);
        const len = horiz ? rw(R) : rh(R), across = horiz ? rh(R) : rw(R);
        let minL = cl(14), minS = cl(10);
        if (len - minL < minS) { minL = cl(11); minS = cl(8); }
        if (len - minL < minS) return;
        const pm = privMinLen(lp, across);
        let lenL = clamp(Math.round((targetL - aL) * G * G / across), minL, Math.max(minL, Math.min(len - minS, len - pm)));
        const low = cur[mixed] === 'M0';
        let rl, rs;
        if (horiz) {
          const mkL = (n) => (low ? { x0: R.x0, y0: R.y0, x1: R.x0 + n, y1: R.y1 } : { x0: R.x1 - n, y0: R.y0, x1: R.x1, y1: R.y1 });
          // the living part must reach the street so the front door has a wall
          if (frontageLen(env.colFloor, R) >= cl(6)) {
            while (lenL < len - minS && frontageLen(env.colFloor, mkL(lenL)) < cl(6.5)) lenL++;
          }
          rl = mkL(lenL);
          rs = low ? { x0: R.x0 + lenL, y0: R.y0, x1: R.x1, y1: R.y1 } : { x0: R.x0, y0: R.y0, x1: R.x1 - lenL, y1: R.y1 };
        } else {
          rl = low ? { x0: R.x0, y0: R.y0, x1: R.x1, y1: R.y0 + lenL } : { x0: R.x0, y0: R.y1 - lenL, x1: R.x1, y1: R.y1 };
          rs = low ? { x0: R.x0, y0: R.y0 + lenL, x1: R.x1, y1: R.y1 } : { x0: R.x0, y0: R.y0, x1: R.x1, y1: R.y1 - lenL };
        }
        pieces.push({ r: rl, role: 'L', mixed: true, horiz: horiz, across: across, privSide: horiz ? (low ? 'R' : 'L') : (low ? 'B' : 'T') });
        pieces.push({ r: rs, role: 'S', mixed: true, horiz: horiz, across: across, attach: horiz ? (low ? 'L' : 'R') : (low ? 'T' : 'B') });
        aL += rectSf(rl);
        if (gr.length && touchG(rs) > 0 && touchG(rl) === 0) pen += 3;      // living belongs at the garage end
        if (!horiz && low) pen += 1.5;                                       // living usually faces the street
      }
      const Ls = pieces.filter((p) => p.role === 'L'), Ss = pieces.filter((p) => p.role === 'S');
      if (!Ls.length || !Ss.length) return;
      pen += 12 * Math.abs(aL - targetL) / total;
      for (const s of Ss) {
        const cL = Ls.reduce((a, p) => Math.max(a, rectContact(s.r, p.r)), 0);
        if (cL < cl(4)) pen += Ss.some((o) => o !== s && rectContact(s.r, o.r) >= cl(4)) ? 3 : 12;
        if (Math.min(rw(s.r), rh(s.r)) < cl(13)) pen += 2;
      }
      if (!Ls.some((p) => frontageLen(env.colFloor, p.r) >= cl(5))) pen += 2;
      if (gr.length && !Ls.some((p) => touchG(p.r) >= cl(3))) pen += 1.5;
      out.push({ pieces: pieces, pen: pen });
    };
    const roles = ['L', 'S', 'M0', 'M1'];
    const rec = (i) => {
      if (i === majors.length) { evalOpt(); return; }
      for (const r of roles) {
        if (r[0] === 'M' && cur.some((c) => c[0] === 'M')) continue;
        cur.push(r); rec(i + 1); cur.pop();
      }
    };
    rec(0);
    out.sort((a, b) => a.pen - b.pen);
    const top = out.slice(0, 3).filter((o, i) => i === 0 || o.pen <= out[0].pen + 5);
    if (!top.length) { const z = allLiving(); z.pen = 20; z.studio = true; top.push(z); }
    return top;
  }

  function prepGround(env, lp, g) {
    const W = env.W, H = env.H;
    let m1 = env.mask;
    if (g.rect) {
      m1 = env.mask.slice();
      for (const r of [g.rect, g.svc]) if (r) for (let y = r.y0; y < r.y1; y++) m1.fill(0, y * W + r.x0, y * W + r.x1);
    }
    let dec = decompose(m1, W, H, cl(10), cl(10) * cl(9), 8);
    if (!dec.rects.length) dec = decompose(m1, W, H, cl(6), cl(6) * cl(8), 8);       // very shallow buildings
    const wings = dec.rects.map((r) => ({ r: r, sf: rectSf(r) })).sort((a, b) => b.sf - a.sf);
    let majors = wings.filter((w) => w.sf >= 420 && Math.min(rw(w.r), rh(w.r)) >= cl(14)).slice(0, 3);
    if (!majors.length && wings.length) majors = [wings[0]];
    const minors = wings.filter((w) => majors.indexOf(w) < 0);
    const dec2 = decompose(dec.rest, W, H, cl(7), cl(7) * cl(12), 8);
    const bumps = dec2.rects.map((r) => ({ r: r, sf: rectSf(r) }));
    return { majors: majors, minors: minors, bumps: bumps, zonings: zonings(env, lp, g, majors) };
  }

  function distribute(items, pieces) {
    if (pieces.length <= 1) return [items];
    const out = pieces.map(() => []);
    const sf = pieces.map((p) => rectSf(p.r)), load = pieces.map(() => 0);
    const cost = { psuite: 330, pbed: 225, bed: 150, bath: 60, ldry: 45 };
    items.slice().sort((a, b) => cost[b.t] - cost[a.t]).forEach((it) => {
      let bi = 0, bv = -Infinity;
      for (let i = 0; i < pieces.length; i++) { const v = sf[i] - load[i]; if (v > bv) { bv = v; bi = i; } }
      out[bi].push(it); load[bi] += cost[it.t] * 1.15;
    });
    const order = { bath: 0, ldry: 1, bed: 2, pbed: 3, psuite: 3 };
    out.forEach((l) => l.sort((a, b) => order[a.t] - order[b.t]));
    return out;
  }

  function accessOnSide(L, rect, side) {
    const full = findAccess(L, rect);
    if (!side || full.side === side) return full;
    // look along one side only
    const vert = side === 'L' || side === 'R';
    const fixed = side === 'L' ? rect.x0 - 1 : side === 'R' ? rect.x1 : side === 'T' ? rect.y0 - 1 : rect.y1;
    const s0 = vert ? rect.y0 : rect.x0, s1 = vert ? rect.y1 : rect.x1;
    let best = null, run = null;
    const close = () => {
      if (run && (!best || (run.good && !best.good) || (run.good === best.good && run.score > best.score))) best = run;
      run = null;
    };
    for (let s = s0; s < s1; s++) {
      const id = vert ? L.at(fixed, s) : L.at(s, fixed);
      if (id < 0) { close(); continue; }
      const sc = ACCESS_SCORE[L.rooms[id].type] || 0.1, good = sc >= 2;
      if (!run || run.good !== good) { close(); run = { lo: s, hi: s + 1, score: 0, good: good, room: id }; }
      run.hi = s + 1; run.score += sc;
    }
    close();
    if (!best) return { side: side, lo: s0, hi: s1, val: 0, good: false, room: -1 };
    return { side: side, lo: best.lo, hi: best.hi, val: best.score, good: best.good, room: best.room };
  }

  function buildGround(env, lp, g, prep, z, variant) {
    const L = new Layout(env.W, env.H, env.mask);
    L.meta.kind = lp.kind;
    if (g.rect) layGarage(L, g);
    if (!z) return L;
    const Ls = z.pieces.filter((p) => p.role === 'L'), Ss = z.pieces.filter((p) => p.role === 'S');
    const scoreL = (p) => rectSf(p.r) + (frontageLen(env.colFloor, p.r) >= cl(5) ? 300 : 0) + (p.mixed ? 150 : 0);
    Ls.sort((a, b) => scoreL(b) - scoreL(a));
    const prim = Ls[0];
    const pcx = (prim.r.x0 + prim.r.x1) / 2;
    let garageSide;
    if (prim.mixed && prim.horiz) garageSide = prim.privSide === 'R' ? 'L' : 'R';
    else if (g.rect) garageSide = (g.rect.x0 + g.rect.x1) / 2 <= pcx ? 'L' : 'R';
    else if (Ss.length) {
      const scx = Ss.reduce((a, p) => a + (p.r.x0 + p.r.x1) / 2, 0) / Ss.length;
      garageSide = scx >= pcx ? 'L' : 'R';
    } else garageSide = 'L';
    let df = null;
    if (prim.mixed && prim.horiz) {
      const h = prim.across >= cl(27) ? cl(4) : cl(3.5);
      df = clamp(Math.round((prim.across - h) / 2), cl(9.5), cl(15));
    }
    const sf = rectSf(prim.r);
    let strip = null, stripInfo = null;
    if (frontageLen(env.colFloor, prim.r) < cl(4)) {
      const pool = prep.minors.map((w) => w.r).concat(Ls.slice(1).map((p) => p.r)).concat(prep.bumps.map((w) => w.r));
      for (const r of pool) {
        if (frontageLen(env.colFloor, r) < cl(4.5) || rw(r) < cl(4.5) || rw(r) > cl(16)) continue;
        if (r.y0 !== prim.r.y1 && rectContact(r, prim.r) < cl(3.5)) continue;
        if (rectContact(r, prim.r) < cl(3.5)) continue;
        if (!strip || rarea(r) > rarea(strip)) strip = r;
      }
      if (strip) {
        const wallSide = g.rect && g.rect.x1 <= strip.x0 ? 'L' : (g.rect && g.rect.x0 >= strip.x1 ? 'R' : 'L');
        stripInfo = layEntryStrip(L, strip, { stair: lp.stair || 'none', powder: !!lp.powder, wallSide: wallSide });
      }
    }
    const stairLeft = stripInfo && stripInfo.stair ? 'none' : (lp.stair || 'none');
    const info = layLiving(L, prim.r, {
      entry: strip ? false : undefined,
      streetOpen: (x0, x1) => { let n = 0; for (let x = Math.max(0, x0); x < Math.min(env.W, x1); x++) if (env.colFloor[x] === prim.r.y1 - 1) n++; return n; },
      garageSide: garageSide, variant: variant, df: df, stair: stairLeft, powder: !!lp.powder && !(stripInfo && stripInfo.powder),
      mainBath: lp.kind === 'main' && lp.full >= 1, guest: lp.kind === 'main' && lp.beds >= 1,
      laundry: !L.meta.laundry && lp.laundryUp !== true, mud: !!g.rect && !L.meta.mud, pantry: sf >= 520,
      office: sf >= 1000 || (lp.kind === 'main' && sf >= 760)
    });
    if (info.laundry) L.meta.laundry = true;
    L.meta.stair = (stripInfo && stripInfo.stair) || info.stair;
    L.meta.lineY = info.lineY;
    const st = { family: false, dining: info.dining, bedsLeft: 0, bathsLeft: 0 };
    for (const p of Ls.slice(1)) {
      if (p.r === strip) continue;
      if (rectSf(p.r) >= 420) fillRooms(L, p.r, st.family ? ['rec', 'office', 'exercise'] : ['family', 'rec', 'office'], ['media', 'storage']);
      else fillRooms(L, p.r, [st.family ? (st.dining ? 'office' : 'dining') : 'family']);
      st.family = true;
    }
    if (Ss.length) {
      const items = privateItems(lp, !L.meta.laundry);
      const order = Ss.slice().sort((a, b) => rectSf(b.r) - rectSf(a.r));
      const shares = distribute(items, order);
      const pending = order.map((p, i) => ({ p: p, items: shares[i] }));
      while (pending.length) {
        pending.sort((a, b) => findAccess(L, b.p.r).val - findAccess(L, a.p.r).val);
        const cur = pending.shift();
        const acc = accessOnSide(L, cur.p.r, cur.p.mixed ? cur.p.attach : null);
        const ctx = { alt: 0, endBlock: (variant & 2) ? 'no' : null, noLdry: !!L.meta.laundry };
        if (cur.p.mixed && cur.p.horiz && df != null) ctx.hv = df;
        layPrivate(L, cur.p.r, acc, cur.items, ctx);
      }
    } else if (z.studio || lp.studio) {
      // too small to zone: carve a bath, the rest stays one room
      const r = prim.r, great = L.rooms.find((q) => q.type === 'great');
      if (great) great.type = 'living';
      const bw = Math.min(cl(8), rw(r) - cl(8)), bd = cl(5.5);
      if (bw >= cl(5)) L.paint(L.add('bath'), r.x1 - bw, r.y0, r.x1, r.y0 + bd, false);
    }
    const nBeds = L.rooms.filter((q) => q.type === 'bed').length, nBaths = L.rooms.filter((q) => q.type === 'bath').length;
    st.bedsLeft = Math.max(0, lp.beds - nBeds); st.bathsLeft = Math.max(0, lp.full - nBaths);
    for (const w of prep.minors.concat(prep.bumps)) if (w.r !== strip) laySatellite(L, w.r, st);
    return L;
  }

  function planGround(env, lp) {
    const run = (c, v) => {
      const L = buildGround(env, lp, c.g, c.prep, c.z, v);
      L.settle(); L.trace(); L.link();
      return { L: L, score: scoreLayout(L, lp) + (c.g.pen || 0) + (c.z ? c.z.pen * 0.5 : 500) + v * 0.01, garage: c.g };
    };
    // every garage position and zoning once, then all variants of the best two
    const combos = [];
    for (const g of garageOptions(env, lp.bays)) {
      const prep = prepGround(env, lp, g);
      for (const z of (prep.zonings.length ? prep.zonings : [null])) combos.push({ g: g, prep: prep, z: z });
    }
    let best = null;
    for (const c of combos) {
      c.first = run(c, 0);
      if (!best || c.first.score < best.score) best = c.first;
    }
    combos.sort((a, b) => a.first.score - b.first.score);
    for (const c of combos.slice(0, 2)) {
      for (let v = 1; v < 4; v++) {
        const r = run(c, v);
        if (r.score < best.score) best = r;
      }
    }
    if (!best.L.rooms.some((r) => r.n > 0)) {
      // nothing could be zoned at all: the floor is one room
      const L = best.L, bb = maskBounds(env.mask, env.W, env.H);
      if (bb) { L.paint(L.add('living'), bb.x0, bb.y0, bb.x1, bb.y1, true); L.settle(); L.trace(); L.link(); }
    }
    return best;
  }

  /* ====================================================================== *
   *  16. Upper level: hall behind the stair, bedrooms on both sides
   * ====================================================================== */

  /* Wings of an upper level and the stair that arrives from below. */
  function upperBase(env, stairIn) {
    const W = env.W, H = env.H;
    let dec = decompose(env.mask, W, H, cl(10), cl(10) * cl(9), 8);
    if (!dec.rects.length) dec = decompose(env.mask, W, H, cl(7), cl(7) * cl(8), 8);
    const wings = dec.rects.map((r) => ({ r: r, sf: rectSf(r) }));
    if (!wings.length) return null;
    const inter = (r, q) => ({ x0: Math.max(r.x0, q.x0), y0: Math.max(r.y0, q.y0), x1: Math.min(r.x1, q.x1), y1: Math.min(r.y1, q.y1) });
    let prim = wings[0], srect = stairIn && stairIn.rect ? stairIn.rect : null, open = (stairIn && stairIn.open) || 'T';
    if (srect) {
      let bo = 0;
      for (const w of wings) { const q = inter(w.r, srect); const o = Math.max(0, rw(q)) * Math.max(0, rh(q)); if (o > bo) { bo = o; prim = w; } }
      if (bo < rarea(srect) * 0.7) srect = null; else srect = inter(prim.r, srect);
    }
    const R = prim.r;
    if (!srect) {
      const sw = Math.min(cl(7), rw(R)), sd = clamp(Math.round((rh(R) - cl(4)) / 2), cl(8), cl(12));
      const x0 = R.x0 + clamp(Math.round(rw(R) * 0.38), 0, rw(R) - sw);
      srect = { x0: x0, y0: R.y1 - sd, x1: x0 + sw, y1: R.y1 };
      open = 'T';
    }
    // a switchback stair arrives above the point where it starts; a single
    // straight flight (a narrow stair) arrives at its far end
    const straight = rw(srect) < cl(6);
    const arrive = straight ? (open === 'T' ? 'B' : 'T') : open;
    return { R: R, srect: srect, arrive: arrive, straight: straight, others: wings.filter((w) => w !== prim), rest: dec.rest };
  }

  /* Rooms for the wings beside the stair wing, and for leftover corners. */
  function upperOthers(L, env, base, others, pending) {
    const st = { family: true, dining: true, bedsLeft: 0, bathsLeft: 0 };
    const isBed = (it) => it.t === 'bed' || it.t === 'pbed' || it.t === 'psuite';
    others.slice().sort((a, b) => b.sf - a.sf).forEach((w) => {
      const acc = findAccess(L, w.r);
      st.bedsLeft = pending.filter(isBed).length;
      if (pending.length && w.sf >= 150) { layPrivate(L, w.r, acc, pending, {}); pending = []; }
      else if (st.bedsLeft && w.sf >= 100 && Math.min(rw(w.r), rh(w.r)) >= cl(9.5)) {
        // room for one bedroom and nothing else
        let idx = -1;
        pending.forEach((it, i) => { if (isBed(it)) idx = i; });
        pending = pending.filter((it, i) => i !== idx);
        L.paintR(L.add('bed'), w.r, true);
      }
      else if (acc.good && w.sf >= 150 && w.sf <= 650) L.paintR(L.add('bonus'), w.r, true);
      else if (w.sf > 650 || (w.sf >= 250 && !acc.good)) layPrivate(L, w.r, acc, [], {});
      else laySatellite(L, w.r, st);
    });
    const dec2 = decompose(base.rest, env.W, env.H, cl(7), cl(7) * cl(12), 8);
    for (const r of dec2.rects) laySatellite(L, r, st);
  }

  /* Hall positions around the stair as [axis, vFlip]: behind it, in front
     of it, to its left, to its right. */
  const UPPER_PLACES = [['x', true], ['x', false], ['y', true], ['y', false]];

  /* Upper level with a hall past the stair and rooms on both sides of it.
     Returns null when the stair leaves no room for that hall position. */
  function buildUpper(env, lp, base, variant, place) {
    const W = env.W, H = env.H, srect = base.srect;
    const axis = UPPER_PLACES[place][0], vFlip = UPPER_PLACES[place][1], along = axis === 'x';
    let R = base.R, others = base.others;
    const s0 = along ? srect.x0 : srect.y0, s1 = along ? srect.x1 : srect.y1;      // stair along the hall
    const t0 = along ? srect.y0 : srect.x0, t1 = along ? srect.y1 : srect.x1;      // stair across it
    let gap = vFlip ? (along ? R.y1 : R.x1) - t1 : t0 - (along ? R.y0 : R.x0);     // floor between the stair and the wing edge
    if (gap >= cl(9.5)) {
      // deep enough for rooms of its own: that floor becomes a wing reached by a passage beside the stair
      const cut = along ? (vFlip ? { x0: R.x0, y0: R.y1 - gap, x1: R.x1, y1: R.y1 } : { x0: R.x0, y0: R.y0, x1: R.x1, y1: R.y0 + gap })
        : (vFlip ? { x0: R.x1 - gap, y0: R.y0, x1: R.x1, y1: R.y1 } : { x0: R.x0, y0: R.y0, x1: R.x0 + gap, y1: R.y1 });
      R = along ? (vFlip ? { x0: R.x0, y0: R.y0, x1: R.x1, y1: R.y1 - gap } : { x0: R.x0, y0: R.y0 + gap, x1: R.x1, y1: R.y1 })
        : (vFlip ? { x0: R.x0, y0: R.y0, x1: R.x1 - gap, y1: R.y1 } : { x0: R.x0 + gap, y0: R.y0, x1: R.x1, y1: R.y1 });
      others = others.concat([{ r: cut, sf: rectSf(cut), split: true }]);
      gap = 0;
    }
    const S = along ? rh(R) : rw(R), Lh = along ? rw(R) : rh(R);
    const hv = gap + (t1 - t0);                // the stair band runs from the wing edge to the hall
    if (S - hv < cl(3)) return null;
    const h = Math.min(S >= cl(27) ? cl(4) : cl(3.5), S - hv);
    let pen = 0, arrive = base.arrive, landing = null;
    if (along) {
      arrive = vFlip ? 'T' : 'B';
      if (arrive !== base.arrive) pen += 6;
    } else {
      // a hall beside the stair needs a landing at the end where the flight arrives
      const room = { T: srect.y0 - R.y0, B: R.y1 - srect.y1 };
      if (room[arrive] < cl(3)) { arrive = arrive === 'T' ? 'B' : 'T'; pen += 6; }
      if (room[arrive] < cl(3)) return null;
      const lw = Math.min(cl(3.5), room[arrive]);
      landing = arrive === 'T' ? [srect.y0 - lw, srect.y0] : [srect.y1, srect.y1 + lw];
    }
    const L = new Layout(W, H, env.mask);
    L.meta.kind = 'upper';
    const stair = L.add('stair');
    L.paintR(stair, srect, true);
    L.meta.stair = { rect: srect, id: stair.id, open: arrive, straight: base.straight };
    let uFlip = (s0 + s1) / 2 > (along ? R.x0 + R.x1 : R.y0 + R.y1) / 2;
    if (variant & 2) uFlip = !uFlip;
    const fr = new Frame(R, axis, uFlip, vFlip), sd = frameSides(fr);
    const span = (g0, g1) => [fr.toU(g0), fr.toU(g1)].sort((p, q) => p - q);
    const su = span(s0, s1);
    const fixed = [{ band: 'B', u0: su[0], u1: su[1], kind: 'stair' }];
    let busy = su.slice();                     // stair and landing together
    if (landing) {
      const q = span(landing[0], landing[1]);
      fixed.push({ band: 'B', u0: q[0], u1: q[1], v0: gap, kind: 'pass' });
      busy = [Math.min(busy[0], q[0]), Math.max(busy[1], q[1])];
    }
    const core = busy.slice();                 // the run of the stair band that the stair and its landing take
    let farBusy = false, room4 = 0;
    for (const w of others) {
      const o = w.r;
      if (w.sf >= 150) room4 += Math.max(1, Math.floor(w.sf / 190));
      const side = o.x1 === R.x0 ? 'L' : o.x0 === R.x1 ? 'R' : o.y1 === R.y0 ? 'T' : o.y0 === R.y1 ? 'B' : null;
      if (!side) continue;
      const horiz = side === 'T' || side === 'B';
      const c0 = Math.max(horiz ? o.x0 : o.y0, horiz ? R.x0 : R.y0), c1 = Math.min(horiz ? o.x1 : o.y1, horiz ? R.x1 : R.y1);
      if (c1 - c0 <= 0) continue;
      if (side === sd.far) { farBusy = true; continue; }
      if ((side !== sd.lo && side !== sd.hi) || c1 - c0 < h + cl(1)) continue;
      // a passage through the band to the next wing, clear of the stair
      const band = side === sd.lo ? 'B' : 'A', q = span(c0, c1);
      let p0 = clamp(Math.round((q[0] + q[1] - h) / 2), q[0], q[1] - h);
      if (band === 'B' && (w.split || (p0 < busy[1] && p0 + h > busy[0]))) {
        const after = busy[1] + h <= q[1], before = busy[0] - h >= q[0];
        if (!after && !before) continue;
        // beside the stair, on the side that leaves the longer run of rooms
        p0 = after && (!before || q[1] - busy[1] >= busy[0] - q[0]) ? busy[1] : busy[0] - h;
      }
      fixed.push({ band: band, u0: p0, u1: p0 + h, kind: 'pass' });
      if (band === 'B') busy = [Math.min(busy[0], p0), Math.max(busy[1], p0 + h)];
    }
    // a segment can hold windowed rooms when its outer wall, or the end wall
    // of a short segment, faces outside
    const extOf = (sg) => {
      const r = fr.rect(sg.u0, sg.band.v0, sg.u1, sg.band.v1);
      if (exposedShare(L, r, sg.band.hallLow ? sd.hi : sd.lo) >= 0.5) return true;
      if (sg.len > cl(16)) return false;
      return (sg.u0 === 0 && exposedShare(L, r, sd.near) >= 0.6) || (sg.u1 === Lh && exposedShare(L, r, sd.far) >= 0.6);
    };
    const dA = S - hv - h, deep = dA > cl(22);
    const opt = (eb) => ({ endBlock: eb, fixed: fixed, extLo: true, extHi: true, extFn: extOf, onlyB: deep });
    const want = privateItems(lp, !!lp.laundryUp);
    const isBed = (it) => it.t === 'bed' || it.t === 'pbed' || it.t === 'psuite';
    let items = want, cfg = null, pending = [], rearRect = null;
    if (deep) {
      // deep wings: the stair band takes what it can, the rest goes beyond the hall
      const beds = want.filter((it) => it.t === 'bed'), baths = want.filter((it) => it.t === 'bath');
      for (const sub of [beds.slice(0, 2).concat(baths.slice(0, 1)), beds.slice(0, 1).concat(baths.slice(0, 1)), beds.slice(0, 2), beds.slice(0, 1), baths.slice(0, 1), []]) {
        cfg = tryHall(fr, hv, h, sub, opt(false));
        if (cfg) { cfg.front = sub; break; }
      }
    } else {
      for (let guard = 0; guard < 16 && items && !cfg; guard++) {
        const cands = [];
        const suite = items.some((it) => it.t === 'psuite');
        for (const eb of (suite && !farBusy ? [false, true] : [false])) {
          if (eb && busy[1] > Lh - cl(14.5)) continue;
          const c = tryHall(fr, hv, h, items, opt(eb));
          if (!c) continue;
          if (((variant & 1) === 1) !== eb) c.cost += 2.5;
          cands.push(c);
        }
        cands.sort((p, q) => p.cost - q.cost);
        cfg = cands[0] || null;
        if (cfg) break;
        // other wings take bedrooms before this one gives up its suite
        let idx = -1;
        if (pending.length < room4) items.forEach((it, i) => { if (it.t === 'bed') idx = i; });
        if (idx >= 0) { pending.push(items[idx]); items = items.filter((it, i) => i !== idx); }
        else items = degrade(items);
      }
    }
    if (cfg) {
      paintPrivate(L, cfg);
      if (deep) {
        rearRect = fr.rect(0, hv + h, Lh, S);
        const used = cfg.front.slice();
        pending = want.filter((it) => { const i = used.indexOf(it); if (i >= 0) { used.splice(i, 1); return false; } return true; });
      } else {
        const have = items.filter(isBed).length + pending.length;
        for (let i = have; i < want.filter(isBed).length; i++) pending.push({ t: 'bed' });   // bedrooms the smaller program lost
      }
    } else {
      L.paintR(L.add('hall'), fr.rect(0, hv, Lh, hv + h), true);
      if (dA >= cl(9)) rearRect = fr.rect(0, hv + h, Lh, S);
      pending = want.slice();
    }
    if (rearRect) {
      // the suite prefers a wing of its own when there is one
      let away = [];
      if (others.some((w) => w.sf >= 250)) { away = pending.filter((it) => it.t === 'psuite' || it.t === 'pbed'); pending = pending.filter((it) => away.indexOf(it) < 0); }
      layPrivate(L, rearRect, { side: sd.lo, lo: along ? rearRect.x0 : rearRect.y0, hi: along ? rearRect.x1 : rearRect.y1 }, pending, {});
      pending = away;
    }
    if (gap >= cl(2)) {
      L.paintR(L.add(gap < cl(4.5) ? 'clo' : 'storage'), fr.rect(core[0], 0, core[1], gap), true);
      pen += Math.max(0, ft(gap) - 4) * 0.5;
    }
    upperOthers(L, env, base, others, pending);
    L.meta.pen = pen;
    return L;
  }

  /* Small or awkward upper levels: no hall, the rooms open off the landing. */
  function buildUpperPlain(env, lp, base) {
    const W = env.W, H = env.H, R = base.R, srect = base.srect;
    const L = new Layout(W, H, env.mask);
    L.meta.kind = 'upper';
    const stair = L.add('stair');
    L.paintR(stair, srect, true);
    let arrive = base.arrive;
    const room = { T: srect.y0 - R.y0, B: R.y1 - srect.y1 };
    if (room[arrive] < cl(3) && room[arrive === 'T' ? 'B' : 'T'] >= cl(3)) arrive = arrive === 'T' ? 'B' : 'T';
    L.meta.stair = { rect: srect, id: stair.id, open: arrive, straight: base.straight };
    if (room[arrive] >= cl(3)) {
      const d = Math.min(room[arrive], cl(3.5));
      L.paint(L.add('hall'), srect.x0, arrive === 'T' ? srect.y0 - d : srect.y1, srect.x1, arrive === 'T' ? srect.y0 : srect.y1 + d, true);
    }
    // the floor left in the stair wing, largest piece first
    const left = new Uint8Array(W * H);
    for (let y = R.y0; y < R.y1; y++) for (let x = R.x0; x < R.x1; x++) if (L.rid[y * W + x] < 0 && env.mask[y * W + x]) left[y * W + x] = 1;
    const parts = decompose(left, W, H, cl(5), cl(5) * cl(6), 6).rects;
    const count = (t) => L.rooms.filter((r) => r.n > 0 && r.type === t).length;
    let first = true;
    for (const r of parts) {
      const bedsLeft = Math.max(0, lp.beds - count('bed')), bathsLeft = Math.max(0, lp.full - count('bath'));
      if (rectSf(r) >= 180 && (bedsLeft || first)) {
        const items = first ? privateItems({ beds: bedsLeft, full: bathsLeft }, false) : [];
        if (!first) { for (let i = 0; i < bathsLeft; i++) items.push({ t: 'bath' }); for (let i = 0; i < bedsLeft; i++) items.push({ t: 'bed' }); }
        layPrivate(L, r, findAccess(L, r), items, {});
        first = false;
      } else laySatellite(L, r, { family: true, dining: true, bedsLeft: bedsLeft, bathsLeft: bathsLeft });
    }
    const pending = [];
    for (let i = count('bed'); i < lp.beds; i++) pending.push({ t: 'bed' });
    upperOthers(L, env, base, base.others, pending);
    L.meta.pen = 0;
    return L;
  }

  function planUpper(env, lp, stair) {
    const base = upperBase(env, stair);
    let best = null;
    const take = (L, extra) => {
      L.settle(); L.trace();
      // a hall that took over a whole corner of the floor reads as a loft
      for (const r of L.rooms) {
        if (r.n > 0 && r.type === 'hall' && Math.min(rw(r.main), rh(r.main)) >= cl(8) && r.n >= cl(8) * cl(10)) r.type = 'loft';
      }
      L.link();
      const sc = scoreLayout(L, lp) + extra;
      if (!best || sc < best.score) best = { L: L, score: sc };
    };
    if (!base) {
      const L = new Layout(env.W, env.H, env.mask);
      L.meta.kind = 'upper';
      const bb = maskBounds(env.mask, env.W, env.H);
      if (bb) L.paint(L.add('loft'), bb.x0, bb.y0, bb.x1, bb.y1, true);
      take(L, 0);
      return best;
    }
    for (let p = 0; p < 4; p++) {
      for (let v = 0; v < 4; v++) {
        const L = buildUpper(env, lp, base, v, p);
        if (!L) break;
        take(L, L.meta.pen + v * 0.01 + p * 0.02);
      }
    }
    take(buildUpperPlain(env, lp, base), 5);
    return best;
  }

  /* ====================================================================== *
   *  17. Additions: new rooms attached to an existing layout
   * ====================================================================== */

  /* Private rooms for an addition: a suite, plus as many bedrooms as asked
     for and as the area can hold. Leftover length takes filler rooms. */
  function additionItems(sf, moreBeds) {
    if (sf < 250) return [{ t: 'pbed' }];
    if (sf < 560) return [{ t: 'psuite' }];
    const beds = clamp(Math.min(moreBeds == null ? 1 : moreBeds, Math.floor((sf - 380) / 200)), 0, 4);
    const items = beds > 0 ? [{ t: 'bath' }] : [];
    for (let i = 0; i < beds; i++) items.push({ t: 'bed' });
    items.push({ t: 'psuite' });
    return items;
  }

  function buildAddition(base, addMask, variant) {
    const L = base.clone();
    const W = L.W, H = L.H;
    if (!L.newMask) L.newMask = new Uint8Array(W * H);
    for (let i = 0; i < W * H; i++) if (addMask[i]) { L.mask[i] = 1; L.newMask[i] = 1; }
    L.clip = addMask;
    let dec = decompose(addMask, W, H, cl(8), cl(8) * cl(8), 6);
    if (!dec.rects.length) dec = decompose(addMask, W, H, cl(5), cl(5) * cl(7), 6);   // shallow strips
    let rects = dec.rects.slice().sort((a, b) => rarea(b) - rarea(a));
    if (rects.length && Math.min(rw(rects[0]), rh(rects[0])) < cl(9.5) && Math.max(rw(rects[0]), rh(rects[0])) > cl(16)) {
      // long and shallow: one room per stretch, each suited to the room it joins
      const R0 = rects[0], horiz = rw(R0) >= rh(R0), len = horiz ? rw(R0) : rh(R0), k = Math.ceil(ft(len) / 13);
      const parts = [];
      for (let i = 0; i < k; i++) {
        const p0 = Math.round(len * i / k), p1 = Math.round(len * (i + 1) / k);
        parts.push(horiz ? { x0: R0.x0 + p0, y0: R0.y0, x1: R0.x0 + p1, y1: R0.y1 } : { x0: R0.x0, y0: R0.y0 + p0, x1: R0.x1, y1: R0.y0 + p1 });
      }
      rects = parts.concat(rects.slice(1));
    }
    const st = { family: false, dining: true, bedsLeft: 0, bathsLeft: 0 };
    // bedrooms that lose their outside wall to the addition take an interior
    // use, and the addition takes over their role
    const had = L.rooms.filter((r) => r.n > 0 && r.type === 'bed').length;
    const lost = [];
    for (const r of L.rooms) {
      if (!r.n || r.type !== 'bed') continue;
      const ext = (base.segs || []).filter((s) => (s.a === r.id && s.b < 0) || (s.b === r.id && s.a < 0));
      if (!ext.length) continue;
      let open = 0;
      for (const s of ext) for (let k = s.s0; k < s.s1; k++) {
        const x = s.o === 'h' ? k : (s.a < 0 ? s.c - 1 : s.c), y = s.o === 'h' ? (s.a < 0 ? s.c - 1 : s.c) : k;
        if (!(x >= 0 && y >= 0 && x < W && y < H && addMask[y * W + x])) open++;
      }
      if (open < 6) lost.push(r);
    }
    const USES = ['den', 'media', 'exercise', 'office'];
    lost.forEach((r, i) => { r.type = USES[i % USES.length]; r.name = null; r.primary = false; r.relit = true; });
    const moreBeds = lost.length + ((had <= 3 && countCells(addMask) / (G * G) >= 900) ? 1 : 0);
    if (rects.length) {
      const R = rects[0];
      const sf = rectSf(R), a = ft(Math.min(rw(R), rh(R))), b = ft(Math.max(rw(R), rh(R)));
      let acc = findAccess(L, R);
      let nb = acc.room >= 0 ? L.rooms[acc.room] : null;
      let grp = nb ? (GROUP[nb.type] || 'bon') : 'none';
      if (!acc.good && grp === 'bed' && sf >= 250) {
        // the bedroom next door becomes a sitting room that leads to the new rooms
        nb.type = 'sitting'; nb.name = null; nb.primary = false; nb.converted = true;
        acc = findAccess(L, R); nb = acc.room >= 0 ? L.rooms[acc.room] : null; grp = nb ? (GROUP[nb.type] || 'bon') : 'none';
      }
      const pub = acc.good && grp !== 'hal' && grp !== 'str' && !(nb && nb.converted);
      const viaHall = acc.good && !pub;
      if (sf < 250 || a < 9.5) {
        if (pub) L.paintR(L.add(sf >= 150 && a >= 10 ? 'family' : (grp === 'kit' || grp === 'din' ? 'nook' : 'sunroom')), R, true);
        else if (viaHall) L.paintR(L.add(sf >= 110 && a >= 9.5 ? 'bed' : (sf >= 40 && a >= 5 ? 'bath' : 'storage')), R, true);
        else if (grp === 'bed') {
          nb.primary = true;
          if (sf >= 75 && b >= 11) {
            const horiz = rw(R) >= rh(R), len = horiz ? rw(R) : rh(R), cut = Math.round(len * 0.58);
            const bath = L.add('bath', { ensuite: nb.id }), wic = L.add('wic', { owner: nb.id });
            if (horiz) { L.paint(bath, R.x0, R.y0, R.x0 + cut, R.y1, true); L.paint(wic, R.x0 + cut, R.y0, R.x1, R.y1, true); }
            else { L.paint(bath, R.x0, R.y0, R.x1, R.y0 + cut, true); L.paint(wic, R.x0, R.y0 + cut, R.x1, R.y1, true); }
          } else L.paintR(a >= 5 && sf >= 38 ? L.add('bath', { ensuite: nb.id }) : L.add('wic', { owner: nb.id }), R, true);
        } else if (grp === 'gar') L.paintR(L.add(sf >= 150 ? 'shop' : 'storage'), R, true);
        else L.paintR(L.add(sf >= 150 ? 'bonus' : 'storage'), R, true);
      } else if (grp === 'gar' && !acc.good) {
        if (sf < 500) L.paintR(L.add('bonus'), R, true);
        else fillRooms(L, R, ['bonus', 'office', 'storage']);
      } else if (pub && sf < 480) {
        L.paintR(L.add('family'), R, true);
        st.family = true;
      } else if (pub) {
        // family room where the house opens to it, private rooms beyond
        const vert = acc.side === 'L' || acc.side === 'R';
        const along = vert ? rh(R) : rw(R), deep = vert ? rw(R) : rh(R);
        const o0 = vert ? R.y0 : R.x0;
        let head, rest = [];
        const mkAlong = (s0, s1) => (vert ? { x0: R.x0, y0: o0 + s0, x1: R.x1, y1: o0 + s1 } : { x0: o0 + s0, y0: R.y0, x1: o0 + s1, y1: R.y1 });
        if (along >= deep) {
          // attached along its long side: head sits at the public run
          const want = clamp(Math.round(Math.min(420, sf * 0.42) * G * G / deep), cl(13), cl(24));
          let c = Math.round((acc.lo + acc.hi) / 2) - o0;
          let s0 = clamp(c - Math.round(want / 2), 0, along - want);
          if (s0 < cl(9)) s0 = 0;
          if (along - (s0 + want) < cl(9)) s0 = along - want;
          head = mkAlong(s0, s0 + want);
          if (s0 > 0) rest.push(mkAlong(0, s0));
          if (s0 + want < along) rest.push(mkAlong(s0 + want, along));
        } else {
          // attached at its end: head first, private rooms behind it
          const want = clamp(Math.round(Math.min(420, sf * 0.42) * G * G / along), cl(13), cl(22));
          const nearLow = acc.side === 'L' || acc.side === 'T';
          const lo = vert ? R.x0 : R.y0;
          const cutRect = (d0, d1) => (vert ? { x0: lo + d0, y0: R.y0, x1: lo + d1, y1: R.y1 } : { x0: R.x0, y0: lo + d0, x1: R.x1, y1: lo + d1 });
          head = nearLow ? cutRect(0, want) : cutRect(deep - want, deep);
          rest.push(nearLow ? cutRect(want, deep) : cutRect(0, deep - want));
        }
        L.paintR(L.add('family'), head, true);
        st.family = true;
        rest.sort((p, q) => rarea(q) - rarea(p));
        rest.forEach((r, i) => {
          const rsf = rectSf(r);
          if (i === 0 && rsf >= 200) layPrivate(L, r, findAccess(L, r), additionItems(rsf, moreBeds), { alt: variant & 1 });
          else if (rsf >= 200) layPrivate(L, r, findAccess(L, r), rsf >= 330 ? [{ t: 'bath' }, { t: 'bed' }] : [{ t: 'pbed' }], {});
          else laySatellite(L, r, st);
        });
      } else {
        layPrivate(L, R, acc, additionItems(sf, moreBeds), { alt: variant & 1 });
      }
    }
    for (const r of rects.slice(1)) laySatellite(L, r, st);
    L.meta.hadBeds = had;
    L.clip = null;
    return L;
  }

  /* The finished house stays a family home: at most two more bedrooms than
     before and five in all. Extra new rooms become a den, office or family room. */
  function capAddedBeds(L) {
    const had = L.meta.hadBeds || 0, W = L.W;
    const cap = Math.max(had, Math.min(5, had + 2));
    const isNew = (r) => { const m = r.main || r.bb; if (!m) return false; const cx = (m.x0 + m.x1) >> 1, cy = (m.y0 + m.y1) >> 1; return !!L.newMask[cy * W + cx]; };
    const extra = L.rooms.filter((r) => r.n > 0 && r.type === 'bed' && !r.primary && isNew(r)).sort((a, b) => a.n - b.n);
    let n = L.rooms.filter((r) => r.n > 0 && r.type === 'bed').length;
    const SPARE = ['den', 'office', 'family'];
    for (let i = 0; n > cap && i < extra.length; i++, n--) { const r = extra[i]; r.type = SPARE[i % SPARE.length]; r.name = null; r.relit = true; }
  }

  function planAddition(base, addMask) {
    let best = null;
    for (let v = 0; v < 2; v++) {
      const L = buildAddition(base, addMask, v);
      L.settle();
      capAddedBeds(L);
      L.trace(); L.link(base.links);
      const s = scoreLayout(L, null) + v * 0.01;
      if (!best || s < best.score) best = { L: L, score: s };
    }
    return best;
  }

  /* ====================================================================== *
   *  18. Openings: doors, cased openings, windows
   * ====================================================================== */

  const SWING_OUT = { wic: 1, clo: 1, pantry: 1, linen: 1, coat: 1 };
  // window width (cells), most windows per wall run, most wall runs per room
  const WINDOWS = {
    great: [12, 4, 9], living: [12, 4, 9], family: [12, 3, 9], rec: [12, 3, 9], sunroom: [12, 4, 9], dining: [10, 2, 9], nook: [8, 2, 9],
    kitchen: [8, 1, 2], bed: [10, 2, 2], office: [8, 2, 2], den: [8, 2, 2], bonus: [10, 2, 3], loft: [8, 2, 2], sitting: [8, 1, 2],
    exercise: [8, 1, 2], bath: [4, 1, 1], pwdr: [4, 1, 1], ldry: [5, 1, 1], mud: [4, 1, 1], stair: [6, 1, 1], hall: [5, 1, 1], garage: [6, 1, 1]
  };

  Layout.prototype.extSegs = function (id) {
    return this.segs.filter((s) => (s.a === id && s.b < 0) || (s.b === id && s.a < 0));
  };
  const faceOf = (s) => (s.o === 'h' ? (s.b < 0 ? 'B' : 'T') : (s.b < 0 ? 'R' : 'L'));   // side the outdoors is on

  Layout.prototype.buildOpenings = function () {
    const L = this, rooms = L.rooms;
    L._open = null;
    const doors = [], windows = [];
    const mid = (r, o) => (o === 'h' ? (r.main.x0 + r.main.x1) / 2 : (r.main.y0 + r.main.y1) / 2);
    for (const l of L.links) {
      if (l.kind === 'o') continue;
      const pair = L.pairs.get(l.a < l.b ? l.a + ':' + l.b : l.b + ':' + l.a);
      if (!pair) continue;
      const seg = pair.segs.slice().sort((p, q) => (q.s1 - q.s0) - (p.s1 - p.s0))[0];
      const len = seg.s1 - seg.s0;
      const A = rooms[l.a], B = rooms[l.b];                    // A is nearer the entry
      if (l.kind === 'c') {
        const mouth = (A.type === 'hall' || B.type === 'hall' || A.type === 'entry' || B.type === 'entry') && len <= 10;
        const m = mouth ? 0 : 1;
        const w = clamp(len - 2 * m, Math.min(len, 5), 16);
        const s0 = seg.s0 + Math.floor((len - w) / 2);
        doors.push({ o: seg.o, c: seg.c, s0: s0, s1: s0 + w, kind: 'cased', a: seg.a, b: seg.b });
      } else if (l.kind === 's') {
        const w = clamp(len - 2, Math.min(len, 4), 12);
        const s0 = seg.s0 + Math.floor((len - w) / 2);
        doors.push({ o: seg.o, c: seg.c, s0: s0, s1: s0 + w, kind: 'slide', a: seg.a, b: seg.b });
      } else {
        let w = (A.type === 'garage' || B.type === 'garage') ? 6 : 5;
        if (len < w + 2) w = Math.max(4, len - 2);
        w = Math.min(w, len);
        const m = len >= w + 2 ? 1 : Math.floor((len - w) / 2);
        const pc = mid(A, seg.o);
        const low = Math.abs(seg.s0 + m + w / 2 - pc) <= Math.abs(seg.s1 - m - w / 2 - pc);
        const s0 = low ? seg.s0 + m : seg.s1 - m - w;
        let into = B;
        if (SWING_OUT[B.type] || Math.min(B.main.x1 - B.main.x0, B.main.y1 - B.main.y0) < 9) into = A;
        if (A.type === 'garage') into = B;
        if (B.type === 'garage') into = A;
        doors.push({ o: seg.o, c: seg.c, s0: s0, s1: s0 + w, kind: 'door', a: seg.a, b: seg.b, into: seg.a === into.id ? -1 : 1, hinge: low ? 0 : 1 });
      }
    }

    const live = rooms.filter((r) => r.n > 0);
    const ground = L.meta.kind !== 'upper';
    const pickSeg = (id, faces, minLen) => {
      let best = null;
      for (const s of L.extSegs(id)) {
        const f = faceOf(s), rank = faces.indexOf(f);
        if (rank < 0 || s.s1 - s.s0 < minLen) continue;
        const val = (faces.length - rank) * 1000 + (s.s1 - s.s0);
        if (!best || val > best.val) best = { s: s, val: val, face: f };
      }
      return best;
    };
    const insideSign = (s) => (s.a < 0 ? 1 : -1);          // +1: indoors is below or right of the wall line
    L.meta.entryDoor = null; L.meta.slider = null;
    if (ground && !L.meta.noEntry) {
      const order = ['entry', 'great', 'living', 'family', 'dining', 'kitchen', 'hall', 'mud'];
      let hit = null;
      for (const faces of [['B', 'L', 'R'], ['T']]) {
        for (const t of order) {
          for (const r of live.filter((q) => q.type === t)) {
            const k = pickSeg(r.id, faces, 7);
            if (k && (!hit || k.val > hit.val)) hit = k;
          }
          if (hit) break;
        }
        if (hit) break;
      }
      if (hit) {
        const s = hit.s, w = 6;
        const s0 = s.s1 - s.s0 >= w + 2 ? clamp(Math.round((s.s0 + s.s1) / 2 - w / 2), s.s0 + 1, s.s1 - 1 - w) : s.s0 + Math.floor((s.s1 - s.s0 - w) / 2);
        const d = { o: s.o, c: s.c, s0: s0, s1: s0 + w, kind: 'entry', a: s.a, b: s.b, into: insideSign(s), hinge: 0, ext: true, face: hit.face };
        doors.push(d);
        L.meta.entryDoor = d;
      }
    }
    if (ground && !L.meta.noSlider) {
      const order = ['great', 'living', 'family', 'dining', 'nook', 'kitchen', 'sunroom', 'rec', 'bonus'];
      let hit = null;
      for (const pass of [['T'], ['L', 'R']]) {
        for (const t of order) {
          for (const r of live.filter((q) => q.type === t)) {
            const k = pickSeg(r.id, pass, 16);
            if (k && !hit) hit = k;
          }
          if (hit) break;
        }
        if (hit) break;
      }
      if (hit) {
        const s = hit.s, w = 12, len = s.s1 - s.s0;
        const s0 = len >= 34 ? s.s0 + Math.round(len * 0.3 - w / 2) : s.s0 + Math.floor((len - w) / 2);
        const d = { o: s.o, c: s.c, s0: s0, s1: s0 + w, kind: 'slider', a: s.a, b: s.b, into: insideSign(s), ext: true, face: hit.face, seg: s };
        doors.push(d);
        L.meta.slider = d;
      }
    }
    for (const r of live.filter((q) => q.type === 'garage')) {
      const k = pickSeg(r.id, ['B', 'L', 'R', 'T'], 16);
      if (!k) continue;
      const s = k.s, len = s.s1 - s.s0;
      const bays = len >= 58 ? 3 : len >= 36 ? 2 : 1;
      const push = (s0, w) => doors.push({ o: s.o, c: s.c, s0: s0, s1: s0 + w, kind: 'garage', a: s.a, b: s.b, into: insideSign(s), ext: true, face: k.face });
      if (bays === 3) {
        const tot = 32 + 4 + 18, st = s.s0 + Math.floor((len - tot) / 2);
        push(st, 32); push(st + 36, 18);
      } else {
        const w = bays === 2 ? Math.min(32, len - 4) : Math.min(18, len - 4);
        push(s.s0 + Math.floor((len - w) / 2), w);
      }
    }

    // windows
    for (const r of live) {
      const spec = WINDOWS[r.type];
      if (!spec) continue;
      let w = spec[0];
      if (r.type === 'bed' && r.primary) w = 12;
      let segs = L.extSegs(r.id).filter((s) => s.s1 - s.s0 >= w + 4);
      if (r.type === 'garage') segs = segs.filter((s) => faceOf(s) !== 'B');
      if (r.type === 'hall') segs = segs.filter((s) => s.s1 - s.s0 <= 10);
      segs.sort((p, q) => (q.s1 - q.s0) - (p.s1 - p.s0));
      segs = segs.slice(0, spec[2]);
      for (const s of segs) {
        // free stretches between exterior doors on this wall run
        let spans = [[s.s0 + 3, s.s1 - 3]];
        for (const d of doors) {
          if (!d.ext || d.o !== s.o || d.c !== s.c) continue;
          const next = [];
          for (const sp of spans) {
            if (d.s1 + 3 <= sp[0] || d.s0 - 3 >= sp[1]) { next.push(sp); continue; }
            if (d.s0 - 3 - sp[0] >= w) next.push([sp[0], d.s0 - 3]);
            if (sp[1] - (d.s1 + 3) >= w) next.push([d.s1 + 3, sp[1]]);
          }
          spans = next;
        }
        for (const sp of spans) {
          const len = sp[1] - sp[0];
          if (len < w) continue;
          const n = clamp(Math.floor((len + 8) / (w + 12)), 1, spec[1]);
          for (let i = 0; i < n; i++) {
            const c = sp[0] + len * (i + 0.5) / n;
            const s0 = Math.round(c - w / 2);
            windows.push({ o: s.o, c: s.c, s0: s0, s1: s0 + w, inside: insideSign(s), room: r.id });
          }
        }
      }
    }
    L.doors = doors;
    L.windows = windows;

    // floor that must stay clear of furniture
    const clear = [];
    for (const d of doors) {
      const w = d.s1 - d.s0;
      const box = (k0, k1) => (d.o === 'h' ? { x0: d.s0, x1: d.s1, y0: d.c + Math.min(k0, k1), y1: d.c + Math.max(k0, k1) } : { y0: d.s0, y1: d.s1, x0: d.c + Math.min(k0, k1), x1: d.c + Math.max(k0, k1) });
      if (d.kind === 'door' || d.kind === 'entry') { clear.push(box(0, d.into * (w + 1))); clear.push(box(0, -d.into * 4)); }
      else if (d.kind === 'cased') { clear.push(box(0, 5)); clear.push(box(0, -5)); }
      else if (d.kind === 'slide') { clear.push(box(0, 3)); clear.push(box(0, -3)); }
      else if (d.kind === 'slider') clear.push(box(0, d.into * 6));
    }
    L.clear = clear;
  };

  /* ====================================================================== *
   *  19. Porch and deck
   * ====================================================================== */

  Layout.prototype.buildOutdoor = function (opts) {
    const L = this;
    L.out = { porch: null, deck: null };
    if (L.meta.kind === 'upper') return;
    opts = opts || {};
    const inside = (x, y) => x >= 0 && y >= 0 && x < L.W && y < L.H && L.mask[y * L.W + x] === 1;
    const cellAt = (face, c, s, k) => (face === 'B' ? [s, c + k] : face === 'T' ? [s, c - 1 - k] : face === 'R' ? [c + k, s] : [c - 1 - k, s]);
    const clearDepth = (face, c, s, max) => {
      for (let k = 0; k < max; k++) { const p = cellAt(face, c, s, k); if (inside(p[0], p[1])) return k; }
      return max;
    };
    const outRect = (face, c, s0, s1, depth) => (face === 'B' ? { x0: s0, x1: s1, y0: c, y1: c + depth }
      : face === 'T' ? { x0: s0, x1: s1, y0: c - depth, y1: c }
        : face === 'R' ? { x0: c, x1: c + depth, y0: s0, y1: s1 } : { x0: c - depth, x1: c, y0: s0, y1: s1 });
    const grow = (face, c, d, depth, reach, lim) => {
      let s0 = d.s0, s1 = d.s1;
      while (d.s0 - s0 < reach && s0 - 1 >= lim[0] && clearDepth(face, c, s0 - 1, depth) >= depth) s0--;
      while (s1 - d.s1 < reach && s1 + 1 <= lim[1] && clearDepth(face, c, s1, depth) >= depth) s1++;
      return [s0, s1];
    };
    const span = (face) => (face === 'B' || face === 'T' ? [-40, L.W + 40] : [-40, L.H + 40]);
    const inEnv = (r) => {
      if (!opts.envelope) return true;
      const e = opts.envelope;
      return [[r.x0, r.y0], [r.x1, r.y0], [r.x1, r.y1], [r.x0, r.y1]].every((p) => ptInPoly(p[0], p[1], e));
    };

    const ed = L.meta.entryDoor;
    if (ed && opts.porch !== false) {
      let depth = 10;
      for (let s = ed.s0; s < ed.s1; s++) depth = Math.min(depth, clearDepth(ed.face, ed.c, s, depth));
      if (depth >= 6) {
        const ext = grow(ed.face, ed.c, ed, depth, 6, span(ed.face));
        L.out.porch = { r: outRect(ed.face, ed.c, ext[0], ext[1], depth), face: ed.face, door: ed };
      }
    }
    const sl = L.meta.slider;
    if (sl && opts.deck !== false) {
      let depth = 24;
      for (let s = sl.s0; s < sl.s1; s++) depth = Math.min(depth, clearDepth(sl.face, sl.c, s, depth));
      let r = null;
      while (depth >= 14) {
        const lim = [Math.max(sl.seg.s0, sl.s0 - 18), Math.min(sl.seg.s1, sl.s1 + 18)];
        const ext = grow(sl.face, sl.c, sl, depth, 18, lim);
        r = outRect(sl.face, sl.c, ext[0], ext[1], depth);
        if (inEnv(r)) break;
        r = null; depth -= 2;
      }
      if (r) L.out.deck = { r: r, face: sl.face, door: sl };
    }
    if (L.out.porch && L.out.deck) {
      const a = L.out.porch.r, b = L.out.deck.r;
      if (a.x0 < b.x1 && a.x1 > b.x0 && a.y0 < b.y1 && a.y1 > b.y0) L.out.porch = null;
    }
  };

  /* ====================================================================== *
   *  20. Drawing units and the fixture pen
   * ====================================================================== */

  const PX = 12;                    // drawing units per foot
  const CU = PX / G;                // drawing units per grid cell
  const INK = '#151515';
  const f1 = (v) => String(Math.round(v * 10) / 10);
  const SERIF = "Georgia, 'Times New Roman', Times, serif";
  const SANS = "Montserrat, 'Helvetica Neue', Helvetica, Arial, sans-serif";

  /* Pen draws one fixture in its own frame: p runs along the wall the piece
     backs onto, q runs away from that wall into the room. Both in feet. */
  function Pen(side, r) {
    const x0 = r.x0 / G, y0 = r.y0 / G, x1 = r.x1 / G, y1 = r.y1 / G;
    const horiz = side === 'T' || side === 'B';
    this.w = horiz ? x1 - x0 : y1 - y0;
    this.d = horiz ? y1 - y0 : x1 - x0;
    this.map = side === 'T' ? (p, q) => [x0 + p, y0 + q]
      : side === 'B' ? (p, q) => [x1 - p, y1 - q]
        : side === 'L' ? (p, q) => [x0 + q, y1 - p]
          : (p, q) => [x1 - q, y0 + p];
    this.swap = !horiz;
    this.s = [];
  }
  Pen.prototype.rect = function (p0, q0, p1, q1, rx, attrs) {
    const a = this.map(p0, q0), b = this.map(p1, q1);
    this.s.push('<rect x="' + f1(Math.min(a[0], b[0]) * PX) + '" y="' + f1(Math.min(a[1], b[1]) * PX) + '" width="' + f1(Math.abs(a[0] - b[0]) * PX) +
      '" height="' + f1(Math.abs(a[1] - b[1]) * PX) + '"' + (rx ? ' rx="' + f1(rx * PX) + '"' : '') + (attrs || '') + '/>');
    return this;
  };
  Pen.prototype.line = function (p0, q0, p1, q1, attrs) {
    const a = this.map(p0, q0), b = this.map(p1, q1);
    this.s.push('<line x1="' + f1(a[0] * PX) + '" y1="' + f1(a[1] * PX) + '" x2="' + f1(b[0] * PX) + '" y2="' + f1(b[1] * PX) + '"' + (attrs || '') + '/>');
    return this;
  };
  Pen.prototype.circle = function (p, q, r, attrs) {
    const a = this.map(p, q);
    this.s.push('<circle cx="' + f1(a[0] * PX) + '" cy="' + f1(a[1] * PX) + '" r="' + f1(r * PX) + '"' + (attrs || '') + '/>');
    return this;
  };
  Pen.prototype.ellipse = function (p, q, rp, rq, attrs) {
    const a = this.map(p, q);
    this.s.push('<ellipse cx="' + f1(a[0] * PX) + '" cy="' + f1(a[1] * PX) + '" rx="' + f1((this.swap ? rq : rp) * PX) + '" ry="' + f1((this.swap ? rp : rq) * PX) + '"' + (attrs || '') + '/>');
    return this;
  };
  Pen.prototype.poly = function (pts, attrs, closed) {
    const d = pts.map((pt) => { const a = this.map(pt[0], pt[1]); return f1(a[0] * PX) + ',' + f1(a[1] * PX); }).join(' ');
    this.s.push('<' + (closed ? 'polygon' : 'polyline') + ' points="' + d + '"' + (attrs || '') + '/>');
    return this;
  };
  Pen.prototype.cells = function (p0, q0, p1, q1) {
    const a = this.map(p0, q0), b = this.map(p1, q1);
    return { x0: Math.min(a[0], b[0]) * G, y0: Math.min(a[1], b[1]) * G, x1: Math.max(a[0], b[0]) * G, y1: Math.max(a[1], b[1]) * G };
  };
  Pen.prototype.svg = function () { return this.s.join(''); };

  const NOFILL = ' fill="none"';
  const DASH = ' fill="none" stroke-dasharray="3.2 2.4"';
  const LIGHT = ' stroke="#6a6a6a" stroke-width="0.7"';

  /* ====================================================================== *
   *  21. Room context: which walls are free, what floor is taken
   * ====================================================================== */

  const hitRect = (a, b) => a.x0 < b.x1 - 0.01 && a.x1 > b.x0 + 0.01 && a.y0 < b.y1 - 0.01 && a.y1 > b.y0 + 0.01;

  function runsOf(arr, ok) {
    const out = [];
    let s = -1;
    for (let i = 0; i <= arr.length; i++) {
      const good = i < arr.length && ok.indexOf(arr[i]) >= 0;
      if (good && s < 0) s = i;
      if (!good && s >= 0) { out.push([s, i]); s = -1; }
    }
    return out;
  }

  /* Per cell along each side of the room's main rectangle:
     W interior wall, X exterior wall, N window, D door or opening, O open. */
  function sideKinds(L, r) {
    const M = r.main, id = r.id;
    const kindOf = (nb) => (nb === id ? 'O' : nb < 0 ? 'X' : (L.isOpen(id, nb) ? 'O' : 'W'));
    const S = { T: [], B: [], L: [], R: [] };
    for (let x = M.x0; x < M.x1; x++) { S.T.push(kindOf(L.at(x, M.y0 - 1))); S.B.push(kindOf(L.at(x, M.y1))); }
    for (let y = M.y0; y < M.y1; y++) { S.L.push(kindOf(L.at(M.x0 - 1, y))); S.R.push(kindOf(L.at(M.x1, y))); }
    const mark = (op, ch, pad) => {
      const put = (arr, base) => { for (let i = op.s0 - pad; i < op.s1 + pad; i++) { const k = i - base; if (k >= 0 && k < arr.length && (ch === 'D' || arr[k] === 'X')) arr[k] = ch; } };
      if (op.o === 'h') { if (op.c === M.y0) put(S.T, M.x0); if (op.c === M.y1) put(S.B, M.x0); }
      else { if (op.c === M.x0) put(S.L, M.y0); if (op.c === M.x1) put(S.R, M.y0); }
    };
    for (const w of L.windows) mark(w, 'N', 0);
    for (const d of L.doors) mark(d, 'D', 1);
    return S;
  }

  function RoomCtx(L, r) {
    this.L = L; this.r = r; this.M = r.main;
    this.W = r.main.x1 - r.main.x0; this.H = r.main.y1 - r.main.y0;
    this.sides = sideKinds(L, r);
    this.clear = L.clear.filter((c) => hitRect(c, r.bb));
    this.used = [];
    this.extra = [];                      // pieces a room label may displace
    this.svg = [];
  }
  RoomCtx.prototype.span = function (side) { return side === 'T' || side === 'B' ? this.W : this.H; };
  RoomCtx.prototype.depth = function (side) { return side === 'T' || side === 'B' ? this.H : this.W; };
  RoomCtx.prototype.rectOn = function (side, i, w, d) {
    const M = this.M;
    if (side === 'T') return { x0: M.x0 + i, y0: M.y0, x1: M.x0 + i + w, y1: M.y0 + d };
    if (side === 'B') return { x0: M.x0 + i, y0: M.y1 - d, x1: M.x0 + i + w, y1: M.y1 };
    if (side === 'L') return { x0: M.x0, y0: M.y0 + i, x1: M.x0 + d, y1: M.y0 + i + w };
    return { x0: M.x1 - d, y0: M.y0 + i, x1: M.x1, y1: M.y0 + i + w };
  };
  RoomCtx.prototype.free = function (rect) {
    const M = this.M;
    if (rect.x0 < M.x0 - 0.01 || rect.y0 < M.y0 - 0.01 || rect.x1 > M.x1 + 0.01 || rect.y1 > M.y1 + 0.01) return false;
    for (const u of this.used) if (hitRect(u, rect)) return false;
    for (const c of this.clear) if (hitRect(c, rect)) return false;
    return true;
  };
  RoomCtx.prototype.use = function (rect) { this.used.push(rect); return rect; };
  /* Best free spot of width w and depth d (cells) against one wall. */
  RoomCtx.prototype.onSide = function (side, w, d, ok, pref) {
    const span = this.span(side);
    if (w > span || d > this.depth(side)) return null;
    const want = pref == null ? (span - w) / 2 : pref === 'lo' ? 0 : pref === 'hi' ? span - w : pref;
    let best = null;
    for (const run of runsOf(this.sides[side], ok)) {
      for (let i = run[0]; i + w <= run[1]; i++) {
        const cost = Math.abs(i - want);
        if (best && cost >= best.cost) continue;
        const rect = this.rectOn(side, i, w, d);
        if (this.free(rect)) best = { rect: rect, cost: cost, side: side, i: i };
      }
    }
    return best;
  };
  RoomCtx.prototype.firstOn = function (sides, w, d, ok, pref) {
    for (const sd of sides) { const h = this.onSide(sd, w, d, ok, pref); if (h) return h; }
    return null;
  };
  RoomCtx.prototype.hasDoor = function (side) { return this.sides[side].indexOf('D') >= 0; };
  RoomCtx.prototype.wallRun = function (side, ok) { return runsOf(this.sides[side], ok).reduce((m, q) => Math.max(m, q[1] - q[0]), 0); };
  /* Walls ordered best first for furniture that wants a solid wall behind it. */
  RoomCtx.prototype.rankSides = function (ok, needDepth) {
    return ['T', 'B', 'L', 'R'].map((sd) => {
      const arr = this.sides[sd];
      const inner = arr.filter((k) => k === 'W').length > arr.length / 2;
      const val = this.wallRun(sd, ok) - (this.hasDoor(sd) ? 60 : 0) + (inner ? 3 : 0) - (needDepth && this.depth(sd) < needDepth ? 90 : 0);
      return { sd: sd, val: val };
    }).sort((p, q) => q.val - p.val).map((o) => o.sd);
  };
  const OPP = { T: 'B', B: 'T', L: 'R', R: 'L' };
  const WALL = ['W', 'X', 'N'], SOLID = ['W', 'X'];

  /* ====================================================================== *
   *  22. Fixtures and furniture, room by room
   * ====================================================================== */

  function drawBed(pen, off, bw, len) {
    pen.rect(off, 0.1, off + bw, len, 0.18);
    if (bw >= 4.4) {
      pen.rect(off + 0.3, 0.4, off + bw / 2 - 0.12, 1.8, 0.28);
      pen.rect(off + bw / 2 + 0.12, 0.4, off + bw - 0.3, 1.8, 0.28);
    } else pen.rect(off + 0.4, 0.4, off + bw - 0.4, 1.8, 0.28);
    pen.line(off, 2.35, off + bw, 2.35);
    pen.poly([[off + bw, 2.35], [off + bw - 1.3, 3.5], [off + bw, 3.5]], '', true);
  }
  function drawStand(pen, p0) {
    pen.rect(p0, 0.15, p0 + 1.7, 1.85);
    pen.circle(p0 + 0.85, 1.0, 0.52);
    pen.line(p0 + 0.48, 0.63, p0 + 1.22, 1.37, LIGHT).line(p0 + 1.22, 0.63, p0 + 0.48, 1.37, LIGHT);
  }

  function furnishBed(ctx) {
    const a = Math.min(ctx.W, ctx.H);
    const bw = ctx.r.primary && a >= 24 ? 13 : a >= 21 ? 10 : a >= 19 ? 9 : 7;
    const bl = 13;
    const sides = ctx.rankSides(WALL, bl + 4);
    let done = null;
    for (const ns of [2, 1, 0]) {
      for (const sd of sides) {
        const h = ctx.onSide(sd, bw + ns * 4, bl, WALL);
        if (!h) continue;
        const pen = new Pen(sd, h.rect);
        const off = ns === 2 ? 2 : 0;
        if (ns === 2) drawStand(pen, 0.15);
        drawBed(pen, off, bw / G, bl / G);
        if (ns >= 1) drawStand(pen, off + bw / G + 0.15);
        ctx.svg.push(pen.svg()); ctx.use(h.rect);
        done = sd;
        break;
      }
      if (done) break;
    }
    if (done && a >= 20) {
      const h = ctx.firstOn([OPP[done]].concat(ctx.rankSides(SOLID)), 9, 3, SOLID);
      if (h) {
        const pen = new Pen(h.side, h.rect);
        pen.rect(0, 0.1, 4.5, 1.5).line(2.25, 0.1, 2.25, 1.5, LIGHT);
        ctx.svg.push(pen.svg()); ctx.use(h.rect);
        h.rect.soft = true;
        ctx.extra.push({ rect: h.rect, at: ctx.svg.length - 1 });
      }
    }
  }

  function drawSofa(pen, w, d) {
    pen.rect(0, 0.1, w, d, 0.3);
    pen.rect(0.55, 0.85, w - 0.55, d - 0.1, 0.2);
    const n = w >= 7.5 ? 3 : 2;
    for (let i = 1; i < n; i++) pen.line(0.55 + (w - 1.1) * i / n, 0.85, 0.55 + (w - 1.1) * i / n, d - 0.1);
  }
  function drawChair(pen, p0, q0, s) {
    pen.rect(p0, q0, p0 + s, q0 + s, 0.3);
    pen.rect(p0 + 0.45, q0 + 0.7, p0 + s - 0.45, q0 + s - 0.08, 0.18);
  }

  function furnishLiving(ctx) {
    const long = Math.max(ctx.W, ctx.H);
    const sw = clamp(Math.round(long * 0.42), 13, 17), sd = 6;
    let h = ctx.firstOn(ctx.rankSides(WALL, 18), sw, sd, WALL);
    let side = h ? h.side : null;
    if (!h) {
      // open on every side: float the group
      const M = ctx.M;
      side = ctx.W >= ctx.H ? 'T' : 'L';
      const rect = side === 'T'
        ? { x0: M.x0 + Math.round((ctx.W - sw) / 2), y0: M.y0 + Math.round(ctx.H * 0.16), x1: M.x0 + Math.round((ctx.W - sw) / 2) + sw, y1: M.y0 + Math.round(ctx.H * 0.16) + sd }
        : { x0: M.x0 + Math.round(ctx.W * 0.16), y0: M.y0 + Math.round((ctx.H - sw) / 2), x1: M.x0 + Math.round(ctx.W * 0.16) + sd, y1: M.y0 + Math.round((ctx.H - sw) / 2) + sw };
      if (ctx.free(rect)) h = { rect: rect, side: side };
    }
    if (!h) return;
    const pen = new Pen(side, h.rect), w = sw / G;
    drawSofa(pen, w, sd / G);
    ctx.use(h.rect);
    const table = pen.cells(w / 2 - 2, 4.5, w / 2 + 2, 6.6);
    if (ctx.free(table)) { pen.rect(w / 2 - 2, 4.5, w / 2 + 2, 6.6, 0.2); ctx.use(table); }
    const c1 = pen.cells(w / 2 - 3.5, 8.3, w / 2 - 0.7, 11.1), c2 = pen.cells(w / 2 + 0.7, 8.3, w / 2 + 3.5, 11.1);
    if (ctx.free(c1) && ctx.free(c2)) {
      const p2 = new Pen(OPP[side], { x0: Math.min(c1.x0, c2.x0), y0: Math.min(c1.y0, c2.y0), x1: Math.max(c1.x1, c2.x1), y1: Math.max(c1.y1, c2.y1) });
      drawChair(p2, 0, 0, 2.8); drawChair(p2, 4.2, 0, 2.8);
      pen.s.push(p2.svg());
      ctx.use(c1); ctx.use(c2);
    } else {
      const c3 = pen.cells(-3.4, 2.6, -0.6, 5.4), c4 = pen.cells(w + 0.6, 2.6, w + 3.4, 5.4);
      if (ctx.free(c3)) { drawChair(pen, -3.4, 2.6, 2.8); ctx.use(c3); }
      else if (ctx.free(c4)) { drawChair(pen, w + 0.6, 2.6, 2.8); ctx.use(c4); }
    }
    ctx.svg.push(pen.svg());
    const tv = ctx.onSide(OPP[side], 10, 3, SOLID);
    if (tv) { const p3 = new Pen(tv.side, tv.rect); p3.rect(0, 0.1, 5, 1.4).line(0.6, 0.45, 4.4, 0.45); ctx.svg.push(p3.svg()); ctx.use(tv.rect); }
  }

  function furnishSitting(ctx) {
    const h = ctx.firstOn(ctx.rankSides(WALL, 10), 16, 6, WALL);
    if (!h) return;
    const pen = new Pen(h.side, h.rect);
    drawChair(pen, 0.2, 0.2, 2.8); drawChair(pen, 5, 0.2, 2.8);
    pen.circle(4, 1.6, 0.75);
    ctx.svg.push(pen.svg()); ctx.use(h.rect);
  }

  function diningSet(tw, tl, round) {
    // returns a drawing function for a set centered in its own rect (feet), long axis along p
    return (pen) => {
      const W = pen.w, D = pen.d;
      if (round) {
        pen.circle(W / 2, D / 2, tw / 2);
        for (let i = 0; i < 4; i++) {
          const ang = Math.PI / 4 + i * Math.PI / 2, cx = W / 2 + Math.cos(ang) * (tw / 2 + 0.75), cy = D / 2 + Math.sin(ang) * (tw / 2 + 0.75);
          pen.rect(cx - 0.7, cy - 0.7, cx + 0.7, cy + 0.7, 0.3);
        }
        return;
      }
      const p0 = (W - tl) / 2, q0 = (D - tw) / 2;
      const n = tl >= 6.5 ? 3 : tl >= 5 ? 2 : 1;
      const chair = (cp, cq, back) => {
        pen.rect(cp - 0.72, cq - 0.7, cp + 0.72, cq + 0.7, 0.28);
        if (back === 'q-') pen.line(cp - 0.6, cq - 0.45, cp + 0.6, cq - 0.45);
        if (back === 'q+') pen.line(cp - 0.6, cq + 0.45, cp + 0.6, cq + 0.45);
        if (back === 'p-') pen.line(cp - 0.45, cq - 0.58, cp - 0.45, cq + 0.58);
        if (back === 'p+') pen.line(cp + 0.45, cq - 0.58, cp + 0.45, cq + 0.58);
      };
      for (let i = 0; i < n; i++) {
        const cp = p0 + tl * (i + 0.5) / n;
        chair(cp, q0 - 0.55, 'q-'); chair(cp, q0 + tw + 0.55, 'q+');
      }
      if (tl >= 5) { chair(p0 - 0.55, D / 2, 'p-'); chair(p0 + tl + 0.55, D / 2, 'p+'); }
      pen.rect(p0, q0, p0 + tl, q0 + tw, 0.15);
    };
  }

  function furnishDining(ctx) {
    const a = Math.min(ctx.W, ctx.H) / G;
    let tw = 3.5, tl = 7, round = false;
    if (a < 8.2 || ctx.r.type === 'nook') { tw = 3.6; tl = 3.6; round = true; }
    else if (a < 9.6) { tw = 3; tl = 4.6; }
    else if (a < 11) { tl = 5.6; }
    const fw = cl(tl + 3.4), fd = cl(tw + 3.4);
    const horiz = ctx.W >= ctx.H;
    const w = horiz ? fw : fd, d = horiz ? fd : fw;
    const M = ctx.M;
    const base = { x: M.x0 + Math.round((ctx.W - w) / 2), y: M.y0 + Math.round((ctx.H - d) / 2) };
    let spot = null;
    for (const off of [[0, 0], [0, -2], [0, 2], [-2, 0], [2, 0], [0, -4], [0, 4], [-4, 0], [4, 0]]) {
      const r = { x0: base.x + off[0], y0: base.y + off[1], x1: base.x + off[0] + w, y1: base.y + off[1] + d };
      if (ctx.free(r)) { spot = r; break; }
    }
    if (!spot) {
      spot = { x0: base.x, y0: base.y, x1: base.x + w, y1: base.y + d };
      if (w > ctx.W || d > ctx.H) return;
    }
    const pen = new Pen(horiz ? 'T' : 'L', spot);
    diningSet(tw, tl, round)(pen);
    ctx.svg.push(pen.svg()); ctx.use(spot);
  }

  function furnishKitchen(ctx) {
    const info = ['T', 'B', 'L', 'R'].map((sd) => {
      let best = [0, 0];
      for (const run of runsOf(ctx.sides[sd], WALL)) if (run[1] - run[0] > best[1] - best[0]) best = run;
      return { sd: sd, run: best, len: best[1] - best[0] };
    }).sort((p, q) => q.len - p.len);
    const A = info[0];
    if (A.len < 10) return;
    const perp = (sd) => ((A.sd === 'T' || A.sd === 'B') ? (sd === 'L' || sd === 'R') : (sd === 'T' || sd === 'B'));
    let B = info.find((o) => o !== A && perp(o.sd) && o.len >= 8 && (o.run[0] === 0 || o.run[1] === ctx.span(o.sd)));
    const narrow = ctx.depth(A.sd) <= 19;
    if (!B && narrow) B = info.find((o) => o.sd === OPP[A.sd] && o.len >= 8) || null;
    const strip = (o) => ctx.rectOn(o.sd, o.run[0], o.len, 4);
    const sA = strip(A);
    let pen = new Pen(A.sd, sA);
    pen.rect(0, 0, pen.w, 2);
    ctx.use(sA);
    ctx.svg.push(pen.svg());
    // refrigerator at the end of the main run that is not shared with the second run
    let fridgeLow = true;
    if (B && perp(B.sd)) {
      const atLow = (B.sd === 'L' || B.sd === 'T');           // second run sits at the low index end of A
      fridgeLow = !atLow;
    }
    const fi = fridgeLow ? A.run[0] : A.run[1] - 6;
    const fr = ctx.rectOn(A.sd, fi, 6, 5);
    pen = new Pen(A.sd, fr);
    pen.rect(0.1, 0, 2.9, 2.5).line(0.1, 0, 2.9, 2.5, LIGHT);
    ctx.svg.push(pen.svg()); ctx.use(fr);
    const restLo = fridgeLow ? A.run[0] + 6 : A.run[0], restHi = fridgeLow ? A.run[1] : A.run[1] - 6;
    const drawRange = (o, i) => {
      const r = ctx.rectOn(o.sd, i, 5, 4), p = new Pen(o.sd, r);
      p.rect(0, 0, 2.5, 2);
      for (const c of [[0.7, 0.6], [1.8, 0.6], [0.7, 1.45], [1.8, 1.45]]) p.circle(c[0], c[1], 0.3);
      ctx.svg.push(p.svg());
    };
    const drawSink = (o, i) => {
      const r = ctx.rectOn(o.sd, i, 6, 4), p = new Pen(o.sd, r);
      p.rect(0.2, 0.3, 1.4, 1.7, 0.2).rect(1.6, 0.3, 2.8, 1.7, 0.2);
      ctx.svg.push(p.svg());
    };
    const restLen = restHi - restLo;
    if (B) {
      const sB = strip(B);
      pen = new Pen(B.sd, sB);
      pen.rect(0, 0, pen.w, 2);
      ctx.svg.push(pen.svg()); ctx.use(sB);
      if (restLen >= 9) drawRange(A, restLo + Math.round((restLen - 5) / 2));
      if (B.len >= 12) drawSink(B, B.run[0] + Math.round((B.len - 6) / 2));
    } else if (restLen >= 16) {
      drawSink(A, restLo + Math.round(restLen * 0.25 - 3));
      drawRange(A, restLo + Math.round(restLen * 0.72 - 2.5));
    } else if (restLen >= 8) drawSink(A, restLo + Math.round((restLen - 6) / 2));
    // island with stools when there is floor for it
    const M = ctx.M;
    const box = { x0: M.x0 + 5, y0: M.y0 + 5, x1: M.x1 - 5, y1: M.y1 - 5 };
    const cut = (sd) => { if (sd === 'T') box.y0 = M.y0 + 11; if (sd === 'B') box.y1 = M.y1 - 11; if (sd === 'L') box.x0 = M.x0 + 11; if (sd === 'R') box.x1 = M.x1 - 11; };
    cut(A.sd); if (B) cut(B.sd);
    const along = (A.sd === 'T' || A.sd === 'B');
    const bw = box.x1 - box.x0, bh = box.y1 - box.y0;
    const il = Math.min(14, (along ? bw : bh)), iw = 7;
    if (il >= 10 && (along ? bh : bw) >= iw + 3) {
      let r;
      if (along) {
        const y0 = A.sd === 'T' ? box.y0 : box.y1 - iw - 3;
        r = { x0: box.x0 + Math.round((bw - il) / 2), y0: y0, x1: box.x0 + Math.round((bw - il) / 2) + il, y1: y0 + iw + 3 };
      } else {
        const x0 = A.sd === 'L' ? box.x0 : box.x1 - iw - 3;
        r = { x0: x0, y0: box.y0 + Math.round((bh - il) / 2), x1: x0 + iw + 3, y1: box.y0 + Math.round((bh - il) / 2) + il };
      }
      if (ctx.free(r)) {
        const p = new Pen(A.sd, r);
        p.rect(0, 0, p.w, 3.5, 0.12);
        const n = Math.max(2, Math.floor(p.w / 2.1));
        for (let i = 0; i < n; i++) p.circle(p.w * (i + 0.5) / n, 4.25, 0.58);
        ctx.svg.push(p.svg()); ctx.use(r);
      }
    }
  }

  function drawToilet(pen) {
    const c = pen.w / 2;
    pen.rect(c - 0.85, 0.08, c + 0.85, 0.72, 0.1);
    pen.ellipse(c, 1.55, 0.62, 0.86);
  }
  function drawVanity(pen) {
    const w = pen.w;
    pen.rect(0, 0, w, 1.8);
    const n = w >= 4.6 ? 2 : 1;
    for (let i = 0; i < n; i++) pen.ellipse(w * (i + 0.5) / n, 0.95, 0.62, 0.48);
  }
  function drawTub(pen) {
    pen.rect(0, 0, pen.w, pen.d, 0.15);
    pen.rect(0.28, 0.28, pen.w - 0.28, pen.d - 0.28, 0.7);
    pen.circle(0.85, pen.d / 2, 0.14);
  }
  function drawShower(pen) {
    pen.rect(0, 0, pen.w, pen.d);
    pen.line(0, 0, pen.w, pen.d, LIGHT).line(pen.w, 0, 0, pen.d, LIGHT);
    pen.circle(pen.w / 2, pen.d / 2, 0.2);
  }

  function furnishBath(ctx) {
    const r = ctx.r, a = Math.min(ctx.W, ctx.H);
    const horizLong = ctx.W >= ctx.H;
    const shorts = horizLong ? ['L', 'R'] : ['T', 'B'], longs = horizLong ? ['T', 'B'] : ['L', 'R'];
    const byDoor = (list) => list.slice().sort((p, q) => (ctx.hasDoor(p) ? 1 : 0) - (ctx.hasDoor(q) ? 1 : 0));
    const put = (h, draw) => { if (!h) return null; const pen = new Pen(h.side, h.rect); draw(pen); ctx.svg.push(pen.svg()); ctx.use(h.rect); return h; };
    if (r.type === 'pwdr' || ctx.W * ctx.H < 120) {
      const t = put(ctx.firstOn(byDoor(shorts).concat(byDoor(longs)), Math.min(5, ctx.span(byDoor(shorts)[0])), 5, WALL), drawToilet);
      const sides = byDoor(longs).concat(byDoor(shorts));
      put(ctx.firstOn(sides, 5, 4, WALL, t && t.side === shorts[0] ? 'hi' : 'lo') || ctx.firstOn(sides, 4, 3, WALL), (pen) => { pen.rect(0, 0, pen.w, Math.min(1.7, pen.d)); pen.ellipse(pen.w / 2, 0.85, 0.5, 0.42); });
      return;
    }
    if (a <= 13) {
      // classic layout: tub or shower across one end, toilet and vanity along a side
      const tubD = a >= 10 ? 5 : 6;
      const t = put(ctx.firstOn(byDoor(shorts), a, tubD, WALL, 0) || ctx.firstOn(byDoor(shorts), Math.min(a, 7), 7, WALL, 'hi'), a >= 10 ? drawTub : drawShower);
      const end = t ? t.side : byDoor(shorts)[0];
      const nearLow = end === 'L' || end === 'T';
      const sideList = byDoor(longs);
      const pos = (w) => (nearLow ? (t ? tubD + 1 : 1) : ctx.span(sideList[0]) - (t ? tubD + 1 : 1) - w);
      const toilet = put(ctx.firstOn(sideList, 5, 5, WALL, pos(5)), drawToilet);
      for (const vw of [10, 8, 6, 5]) {
        const want = nearLow ? (t ? tubD + 1 : 1) + (toilet ? 6 : 0) : ctx.span(sideList[0]) - (t ? tubD + 1 : 1) - (toilet ? 6 : 0) - vw;
        if (put(ctx.firstOn(toilet ? [toilet.side, OPP[toilet.side]] : sideList, vw, 4, WALL, want), drawVanity)) break;
      }
      return;
    }
    // roomy bath: shower in a corner, tub, double vanity, toilet
    const all = byDoor(longs).concat(byDoor(shorts));
    const big = ctx.W * ctx.H >= 300;
    put(ctx.firstOn(all, 7, 7, WALL, 'lo') || ctx.firstOn(all, 7, 7, WALL, 'hi'), drawShower);
    if (big) put(ctx.firstOn(all, 10, 5, WALL, 'hi') || ctx.firstOn(all, 10, 5, WALL), drawTub);
    for (const vw of (big ? [11, 8, 6] : [8, 6, 5])) if (put(ctx.firstOn(ctx.rankSides(SOLID), vw, 4, WALL), drawVanity)) break;
    put(ctx.firstOn(all, 5, 5, WALL, 'hi') || ctx.firstOn(all, 5, 5, WALL), drawToilet);
  }

  function furnishLaundry(ctx) {
    const sides = ctx.rankSides(WALL);
    const h = ctx.firstOn(sides, 10, 5, WALL, 'lo') || ctx.firstOn(sides, 10, 5, WALL);
    if (h) {
      const pen = new Pen(h.side, h.rect);
      for (const p0 of [0.1, 2.55]) { pen.rect(p0, 0.1, p0 + 2.35, 2.4, 0.12); pen.circle(p0 + 1.17, 1.3, 0.75); }
      ctx.svg.push(pen.svg()); ctx.use(h.rect);
    } else {
      const h1 = ctx.firstOn(sides, 5, 5, WALL);
      if (h1) { const pen = new Pen(h1.side, h1.rect); pen.rect(0.1, 0.1, 2.4, 2.4, 0.12).circle(1.25, 1.3, 0.75); ctx.svg.push(pen.svg()); ctx.use(h1.rect); }
    }
    const c = ctx.firstOn(sides, 8, 4, WALL) || ctx.firstOn(sides, 5, 4, WALL);
    if (c) { const pen = new Pen(c.side, c.rect); pen.rect(0, 0, pen.w, 2); pen.rect(pen.w / 2 - 0.8, 0.35, pen.w / 2 + 0.8, 1.6, 0.15); ctx.svg.push(pen.svg()); ctx.use(c.rect); }
  }

  function furnishMud(ctx) {
    const sides = ctx.rankSides(SOLID);
    for (const w of [12, 9, 6]) {
      const h = ctx.firstOn(sides, w, 3, WALL);
      if (!h) continue;
      const pen = new Pen(h.side, h.rect);
      pen.rect(0, 0, pen.w, 1.5);
      for (let p = 1.5; p < pen.w - 0.3; p += 1.5) pen.line(p, 0, p, 1.5, LIGHT);
      ctx.svg.push(pen.svg()); ctx.use(h.rect);
      break;
    }
  }

  function furnishCloset(ctx) {
    const M = ctx.M, r = ctx.r;
    const horiz = ctx.W >= ctx.H;
    const a = Math.min(ctx.W, ctx.H) / G;
    const shelves = r.type === 'pantry' || r.type === 'linen';
    const longs = horiz ? ['T', 'B'] : ['L', 'R'];
    const pens = [];
    if (shelves) {
      for (const sd of ['T', 'B', 'L', 'R']) {
        if (ctx.hasDoor(sd) || ctx.depth(sd) < 5) continue;
        const pen = new Pen(sd, M), off = Math.min(1.2, ctx.depth(sd) / G * 0.33);
        pen.line(0.15, off, pen.w - 0.15, off);
        pens.push(pen);
        if (a < 4.5) break;
      }
    } else if (a <= 3.6) {
      const pen = new Pen(longs[0], M), q = pen.d / 2;
      pen.line(0.2, q, pen.w - 0.2, q, DASH);
      for (let p = 0.6; p < pen.w - 0.3; p += 0.8) pen.line(p, q - Math.min(0.55, q - 0.2), p + 0.25, q + Math.min(0.55, q - 0.2), LIGHT);
      pens.push(pen);
    } else {
      const list = a >= 5.5 ? longs : [ctx.hasDoor(longs[0]) ? longs[1] : longs[0]];
      for (const sd of list) {
        const pen = new Pen(sd, M);
        pen.line(0.2, 1.05, pen.w - 0.2, 1.05, DASH);
        for (let p = 0.6; p < pen.w - 0.3; p += 0.8) pen.line(p, 0.35, p + 0.25, 1.75, LIGHT);
        pens.push(pen);
      }
    }
    for (const pen of pens) ctx.svg.push(pen.svg());
  }

  function furnishOffice(ctx) {
    const sides = ctx.rankSides(WALL, 10);
    const h = ctx.firstOn(sides, 10, 8, WALL);
    if (h) {
      const pen = new Pen(h.side, h.rect);
      pen.rect(0, 0.1, 5, 2.4);
      pen.rect(1.75, 2.75, 3.25, 3.9, 0.4);
      ctx.svg.push(pen.svg()); ctx.use(h.rect);
    }
    const b = ctx.firstOn(ctx.rankSides(SOLID), 10, 2, SOLID);
    if (b) { const pen = new Pen(b.side, b.rect); pen.rect(0, 0, 5, 1); for (let p = 1; p < 5; p += 1) pen.line(p, 0, p, 1, LIGHT); ctx.svg.push(pen.svg()); ctx.use(b.rect); }
  }

  function furnishStorage(ctx) {
    const sides = ctx.rankSides(SOLID);
    const t = ctx.r.type;
    if (t === 'mech') {
      const h = ctx.firstOn(sides, 8, 5, WALL);
      if (h) { const pen = new Pen(h.side, h.rect); pen.circle(1.1, 1.2, 0.95).rect(2.3, 0.2, 3.9, 2.3); ctx.svg.push(pen.svg()); ctx.use(h.rect); }
      return;
    }
    const sd = sides[0], span = ctx.span(sd);
    const w = Math.min(span - 2, 20);
    const h = w >= 6 ? ctx.onSide(sd, w, 3, WALL) : null;
    if (!h) return;
    const pen = new Pen(h.side, h.rect);
    pen.rect(0, 0, pen.w, 1.5);
    for (let p = 2; p < pen.w - 0.5; p += 2) pen.line(p, 0, p, 1.5, LIGHT);
    ctx.svg.push(pen.svg()); ctx.use(h.rect);
    if (t === 'exercise') {
      const m = ctx.firstOn([OPP[sd]].concat(sides), 6, 12, WALL);
      if (m) { const p2 = new Pen(m.side, m.rect); p2.rect(0.3, 0.4, 2.7, 6, 0.2).line(0.3, 1.4, 2.7, 1.4); ctx.svg.push(p2.svg()); ctx.use(m.rect); }
    }
  }

  function furnishGarage(ctx) {
    const L = ctx.L, M = ctx.M;
    const doors = L.doors.filter((d) => d.kind === 'garage' && (d.a === ctx.r.id || d.b === ctx.r.id));
    for (const d of doors) {
      const n = d.s1 - d.s0 >= 28 ? 2 : 1;
      const side = d.face;                                  // wall the door is in
      const depth = ctx.depth(side);
      const len = Math.min(31, depth - 6);
      if (len < 24) continue;
      for (let i = 0; i < n; i++) {
        const c = d.s0 + (d.s1 - d.s0) * (i + 0.5) / n;
        const base = side === 'T' || side === 'B' ? M.x0 : M.y0;
        const r = ctx.rectOn(side, Math.round(c - 6 - base), 12, len + 4);
        const pen = new Pen(side, r), w = 6, l = len / G, q0 = 2;
        pen.rect(0, q0, w, q0 + l, 1.15, LIGHT);
        pen.rect(0.55, q0 + l * 0.2, w - 0.55, q0 + l * 0.72, 0.8, LIGHT);
        pen.line(0.75, q0 + l * 0.3, w - 0.75, q0 + l * 0.3, LIGHT).line(0.75, q0 + l * 0.6, w - 0.75, q0 + l * 0.6, LIGHT);
        ctx.svg.push(pen.svg()); ctx.use(r);
      }
    }
  }

  function furnishStair(ctx) {
    const M = ctx.M, upper = ctx.L.meta.kind === 'upper';
    const st = ctx.L.meta.stair || {};
    // q runs from the end where the flight is entered toward its far end
    const pen = new Pen(st.open === 'B' ? 'B' : 'T', M);
    const w = pen.w, d = pen.d;
    pen.rect(0, 0, w, d, 0, ' fill="#fff" stroke="none"');
    let run = d, ax = w / 2;
    if (w < 6) {
      // one straight flight
      const n = Math.max(3, Math.round(d / 0.92));
      for (let i = 0; i <= n; i++) pen.line(0, d * i / n, w, d * i / n);
    } else {
      // switchback: two flights and a landing at the far end
      const land = Math.min(w / 2, 3.5, d * 0.35);
      run = d - land;
      const n = Math.max(3, Math.round(run / 0.92));
      for (let i = 0; i <= n; i++) pen.line(0, run * i / n, w, run * i / n);
      pen.line(w / 2, 0, w / 2, run, ' stroke-width="1.6"');
      ax = w * 0.75;
    }
    // travel arrow
    pen.line(ax, 0.5, ax, run - 0.6, ' stroke-width="0.8"');
    pen.poly([[ax - 0.3, run - 1.2], [ax, run - 0.5], [ax + 0.3, run - 1.2]], NOFILL + ' stroke-width="0.8"');
    if (!upper) {
      // break line: the flight carries on above the cut
      const b0 = w < 6 ? 0.2 : w / 2 + 0.2;
      pen.poly([[b0, run * 0.62], [w - 0.2, run * 0.42]], NOFILL + ' stroke-width="0.8"').poly([[b0, run * 0.62 + 0.4], [w - 0.2, run * 0.42 + 0.4]], NOFILL + ' stroke-width="0.8"');
    }
    ctx.svg.push(pen.svg());
    const a = pen.map(w < 6 ? Math.min(w * 0.3, 1.2) : w * 0.25, Math.min(1.9, run * 0.25));
    ctx.text = { x: a[0] * PX, y: a[1] * PX, t: upper ? 'DN' : 'UP' };
  }

  const FURNISH = {
    bed: furnishBed, great: furnishLiving, living: furnishLiving, family: furnishLiving, rec: furnishLiving, bonus: furnishLiving,
    loft: furnishLiving, media: furnishLiving, sunroom: furnishSitting, sitting: furnishSitting,
    dining: furnishDining, nook: furnishDining, kitchen: furnishKitchen, bath: furnishBath, pwdr: furnishBath,
    ldry: furnishLaundry, mud: furnishMud, clo: furnishCloset, wic: furnishCloset, coat: furnishCloset, linen: furnishCloset, pantry: furnishCloset,
    office: furnishOffice, den: furnishOffice, storage: furnishStorage, shop: furnishStorage, mech: furnishStorage, exercise: furnishStorage,
    garage: furnishGarage, stair: furnishStair
  };

  /* ====================================================================== *
   *  23. Room labels
   * ====================================================================== */

  const SIZE_LABEL = { bed: 1, great: 1, living: 1, kitchen: 1, dining: 1, garage: 1, office: 1, den: 1, family: 1, rec: 1, bonus: 1, loft: 1, sunroom: 1, media: 1, exercise: 1, shop: 1 };

  function textWidth(str, size) {
    let w = 0;
    for (const ch of String(str)) {
      w += ch === ' ' ? 0.3 : /[.,'":;|!]/.test(ch) ? 0.3 : /[iltfjrI\-]/.test(ch) ? 0.38 : /[mwMW]/.test(ch) ? 0.92 : /[A-Z0-9#]/.test(ch) ? 0.68 : 0.56;
    }
    return w * size;
  }

  /* Clear room size: wall thickness comes off the grid size. */
  function clearSize(ctx) {
    const thick = (arr) => {
      let x = 0, w = 0;
      for (const k of arr) { if (k === 'X' || k === 'N') x++; else if (k === 'W' || k === 'D') w++; }
      return x >= arr.length / 2 ? 0.5 : (w + x >= arr.length / 2 ? 0.17 : 0);
    };
    const S = ctx.sides;
    return [Math.max(1, ctx.W / G - thick(S.L) - thick(S.R)), Math.max(1, ctx.H / G - thick(S.T) - thick(S.B))];
  }

  function labelRoom(ctx) {
    const r = ctx.r, M = ctx.M;
    if (!r.name) return null;
    const wFt = ctx.W / G, hFt = ctx.H / G;
    const lines = [r.name];
    let size = null;
    if (SIZE_LABEL[r.type] && wFt >= 7 && hFt >= 6) {
      const cs = clearSize(ctx);
      size = fmtFtIn(cs[0]) + ' x ' + fmtFtIn(cs[1]);
    }
    const BASE = r.type === 'garage' || r.type === 'great' || r.type === 'living' ? 1.32 : 1.2;
    const fitIn = (availW, availH) => {
      let fs = Math.min(BASE, (availW - 0.5) / textWidth(r.name, 1));
      if (size) fs = Math.min(fs, (availW - 0.4) / (textWidth(size, 1) * 0.72));
      fs = Math.min(fs, (availH - 0.3) / (size ? 1.95 : 1.1));
      return fs;
    };
    let fs = fitIn(wFt, hFt), rot = 0;
    const fv = fitIn(hFt, wFt);
    if (fs < 0.78 && fv > fs * 1.25) { fs = fv; rot = -90; }
    else if (wFt < 3.6 && hFt >= 5 && fv >= 0.6) { fs = fv; rot = -90; }       // narrow closets read along their length
    if (fs < 0.5) {
      if (!size) return null;
      size = null;
      fs = rot ? fitIn(hFt, wFt) : fitIn(wFt, hFt);
      if (fs < 0.5) return null;
    }
    fs = Math.min(fs, BASE);
    const cx = (M.x0 + M.x1) / 2, cy = (M.y0 + M.y1) / 2;
    const offs = [[0, 0]];
    for (const k of [0.08, 0.16, 0.23, 0.3, 0.37]) { offs.push([0, k * ctx.H], [0, -k * ctx.H], [k * ctx.W, 0], [-k * ctx.W, 0]); }
    for (const k of [0.12, 0.22]) {
      for (const j of [0.12, 0.22, 0.32]) offs.push([k * ctx.W, j * ctx.H], [-k * ctx.W, j * ctx.H], [k * ctx.W, -j * ctx.H], [-k * ctx.W, -j * ctx.H]);
    }
    // the clearest spot in the room at each of three sizes
    const levels = [];
    for (const shrink of [1, 0.86, 0.74]) {
      const f = fs * shrink;
      if (shrink < 1 && f < 0.62) break;
      const bw = Math.max(textWidth(r.name, f), size ? textWidth(size, f * 0.72) : 0) * G + 1;      // cells
      const bh = (size ? f * 1.95 : f * 1.1) * G + 0.6;
      const w = rot ? bh : bw, h = rot ? bw : bh;
      let top = null;
      for (const c of offs) {
        const box = { x0: cx + c[0] - w / 2, y0: cy + c[1] - h / 2, x1: cx + c[0] + w / 2, y1: cy + c[1] + h / 2 };
        if (box.x0 < M.x0 + 0.6 || box.y0 < M.y0 + 0.9 || box.x1 > M.x1 - 0.6 || box.y1 > M.y1 - 0.9) { if (c[0] || c[1]) continue; }
        let ov = 0;
        for (const u of ctx.used) ov += (u.soft ? 0.15 : 1) * Math.max(0, Math.min(u.x1, box.x1) - Math.max(u.x0, box.x0)) * Math.max(0, Math.min(u.y1, box.y1) - Math.max(u.y0, box.y0));
        for (const u of ctx.clear) ov += 2 * Math.max(0, Math.min(u.x1, box.x1) - Math.max(u.x0, box.x0)) * Math.max(0, Math.min(u.y1, box.y1) - Math.max(u.y0, box.y0));
        const cost = ov + (Math.abs(c[0]) + Math.abs(c[1])) * 0.05;
        if (!top || cost < top.cost) top = { cost: cost, ov: ov, share: ov / (w * h), x: cx + c[0], y: cy + c[1], f: f, box: box };
      }
      levels.push(top);
    }
    // full size when it sits clear; a smaller label only when that clears most of a clash
    let best = levels[0];
    if (best.share >= 0.12) {
      const clear = levels.find((lv) => lv.share < 0.12);
      let low = levels[0];
      for (const lv of levels) if (lv.share < low.share) low = lv;
      if (clear) best = clear;
      else if (low.share < levels[0].share - 0.15 || ctx.W * ctx.H < 60 * G * G) best = low;   // small rooms keep fixtures readable
    }
    // a vestibule too small to hold its name beside the door goes unnamed
    if (r.type === 'entry' && best.share > 0.45) return null;
    fs = best.f;
    return { x: best.x * CU, y: best.y * CU, name: r.name, size: size, fs: fs * PX, rot: rot, box: best.box };
  }

  /* Furniture, fixtures and labels for every room of a finished layout. */
  Layout.prototype.furnish = function (opts) {
    const L = this;
    opts = opts || {};
    L.furn = []; L.labels = []; L.notes = [];
    const order = L.rooms.filter((r) => r.n > 0 && r.main);
    for (const r of order) {
      const ctx = new RoomCtx(L, r);
      const fn = FURNISH[r.type];
      if (fn && opts.furniture !== false && !(r.type === 'garage' && opts.cars === false)) {
        try { fn(ctx); } catch (e) { /* a missing chair never blocks a sheet */ }
      }
      const lab = r.type === 'stair' ? null : labelRoom(ctx);
      // the room name wins over a dresser that sits where it has to go
      if (lab) for (const e of ctx.extra) if (hitRect(e.rect, lab.box)) ctx.svg[e.at] = '';
      if (ctx.svg.length) L.furn.push(ctx.svg.join(''));
      if (ctx.text) L.notes.push(ctx.text);
      if (lab) L.labels.push(lab);
    }
  };

  /* ====================================================================== *
   *  24. Plan drawing: walls, openings, labels, dimension strings
   * ====================================================================== */

  /* Outline loops of a cell region, as arrays of [x, y] grid corners. */
  function traceLoops(test, W, H) {
    const next = new Map();
    const add = (x0, y0, x1, y1) => {
      const k = x0 + ',' + y0;
      let a = next.get(k);
      if (!a) { a = []; next.set(k, a); }
      a.push([x1, y1]);
    };
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      if (!test(x, y)) continue;
      if (!test(x, y - 1)) add(x, y, x + 1, y);
      if (!test(x + 1, y)) add(x + 1, y, x + 1, y + 1);
      if (!test(x, y + 1)) add(x + 1, y + 1, x, y + 1);
      if (!test(x - 1, y)) add(x, y + 1, x, y);
    }
    const loops = [];
    next.forEach((list, key) => {
      while (list.length) {
        const start = key.split(',').map(Number);
        let cur = start, dir = [0, 0];
        const pts = [];
        for (let guard = 0; guard < 200000; guard++) {
          const outs = next.get(cur[0] + ',' + cur[1]);
          if (!outs || !outs.length) break;
          let bi = 0;
          if (outs.length > 1) {
            let bv = -Infinity;
            outs.forEach((o, i) => { const v = dir[0] * (o[1] - cur[1]) - dir[1] * (o[0] - cur[0]); if (v > bv) { bv = v; bi = i; } });
          }
          const nx = outs.splice(bi, 1)[0];
          const nd = [nx[0] - cur[0], nx[1] - cur[1]];
          if (!pts.length || nd[0] !== dir[0] || nd[1] !== dir[1]) pts.push(cur);
          dir = nd; cur = nx;
          if (cur[0] === start[0] && cur[1] === start[1]) break;
        }
        if (pts.length >= 4) {
          // drop the first point when it lies on a straight run
          const a = pts[pts.length - 1], b = pts[0], c = pts[1];
          if ((a[0] === b[0] && b[0] === c[0]) || (a[1] === b[1] && b[1] === c[1])) pts.shift();
          loops.push(pts);
        }
      }
    });
    return loops;
  }

  function loopsPath(loops) {
    return loops.map((pts) => 'M' + pts.map((p) => f1(p[0] * CU) + ' ' + f1(p[1] * CU)).join('L') + 'Z').join('');
  }

  function renderPlan(L, o) {
    o = o || {};
    const uid = o.uid || nextUid('pf');
    const W = L.W, H = L.H;
    const inM = (x, y) => x >= 0 && y >= 0 && x < W && y < H && L.mask[y * W + x] === 1;
    const mb = maskBounds(L.mask, W, H);
    if (!mb) return null;
    const out = L.out || {};
    const ex = { x0: mb.x0, y0: mb.y0, x1: mb.x1, y1: mb.y1 };
    const grow = (r) => { ex.x0 = Math.min(ex.x0, r.x0); ex.y0 = Math.min(ex.y0, r.y0); ex.x1 = Math.max(ex.x1, r.x1); ex.y1 = Math.max(ex.y1, r.y1); };
    const thin = ' fill="none" stroke="' + INK + '" stroke-width="0.9"';
    const g = [];

    /* ---- new construction hatch, 45 degrees ---- */
    let hasNew = false;
    if (L.newMask) {
      const loops = traceLoops((x, y) => inM(x, y) && L.newMask[y * W + x] === 1, W, H);
      if (loops.length) {
        hasNew = true;
        g.push('<path d="' + loopsPath(loops) + '" fill="url(#' + uid + 'h)" fill-rule="evenodd" stroke="none"/>');
      }
    }

    /* ---- porch and deck ---- */
    const boxAttrs = ' fill="#fff" stroke="' + INK + '" stroke-width="0.9"';
    const R = (r, attrs) => '<rect x="' + f1(r.x0 * CU) + '" y="' + f1(r.y0 * CU) + '" width="' + f1((r.x1 - r.x0) * CU) + '" height="' + f1((r.y1 - r.y0) * CU) + '"' + (attrs || boxAttrs) + '/>';
    const post = (x, y) => '<rect x="' + f1(x * CU - 2.6) + '" y="' + f1(y * CU - 2.6) + '" width="5.2" height="5.2" fill="' + INK + '"/>';
    const outText = [];
    const outward = (face, r) => (face === 'B' ? [[r.x0, r.y1], [r.x1, r.y1]] : face === 'T' ? [[r.x0, r.y0], [r.x1, r.y0]] : face === 'R' ? [[r.x1, r.y0], [r.x1, r.y1]] : [[r.x0, r.y0], [r.x0, r.y1]]);
    if (out.porch) {
      const p = out.porch, r = p.r, d = p.door;
      grow(r);
      // two steps down from the porch, centered on the door
      const mid = (d.s0 + d.s1) / 2, hw = Math.min(5, ((p.face === 'B' || p.face === 'T') ? r.x1 - r.x0 : r.y1 - r.y0) / 2);
      for (let i = 1; i <= 2; i++) {
        const k = i * 2;
        const sr = p.face === 'B' ? { x0: mid - hw, x1: mid + hw, y0: r.y1, y1: r.y1 + k } : p.face === 'T' ? { x0: mid - hw, x1: mid + hw, y0: r.y0 - k, y1: r.y0 }
          : p.face === 'R' ? { x0: r.x1, x1: r.x1 + k, y0: mid - hw, y1: mid + hw } : { x0: r.x0 - k, x1: r.x0, y0: mid - hw, y1: mid + hw };
        let clear = true;
        for (let y = Math.floor(sr.y0); y < sr.y1 && clear; y++) for (let x = Math.floor(sr.x0); x < sr.x1; x++) if (inM(x, y)) { clear = false; break; }
        if (clear) { g.push(R(sr)); grow(sr); }
      }
      g.push(R(r));
      const c = outward(p.face, r);
      g.push(post(c[0][0], c[0][1]) + post(c[1][0], c[1][1]));
      if (Math.max(r.x1 - r.x0, r.y1 - r.y0) >= 14) outText.push({ x: (r.x0 + r.x1) / 2 * CU, y: (r.y0 + r.y1) / 2 * CU + (p.face === 'B' ? 5 : p.face === 'T' ? -1 : 3), name: 'Porch', fs: 10.5, rot: (p.face === 'L' || p.face === 'R') && (r.x1 - r.x0) < 16 ? -90 : 0 });
    }
    if (out.deck) {
      const p = out.deck, r = p.r, d = p.door;
      grow(r);
      const horiz = p.face === 'T' || p.face === 'B';
      // stair down to the yard at one end of the deck
      const trySt = (lowEnd) => {
        const a0 = lowEnd ? (horiz ? r.x0 : r.y0) + 2 : (horiz ? r.x1 : r.y1) - 10;
        const sr = p.face === 'T' ? { x0: a0, x1: a0 + 8, y0: r.y0 - 8, y1: r.y0 } : p.face === 'B' ? { x0: a0, x1: a0 + 8, y0: r.y1, y1: r.y1 + 8 }
          : p.face === 'L' ? { x0: r.x0 - 8, x1: r.x0, y0: a0, y1: a0 + 8 } : { x0: r.x1, x1: r.x1 + 8, y0: a0, y1: a0 + 8 };
        for (let y = sr.y0; y < sr.y1; y++) for (let x = sr.x0; x < sr.x1; x++) if (inM(x, y)) return null;
        return sr;
      };
      const dm = (d.s0 + d.s1) / 2, rm = horiz ? (r.x0 + r.x1) / 2 : (r.y0 + r.y1) / 2;
      const st = trySt(dm > rm) || trySt(dm <= rm);
      if (st) {
        grow(st);
        g.push(R(st));
        for (let i = 1; i < 4; i++) {
          g.push(horiz ? '<line x1="' + f1(st.x0 * CU) + '" y1="' + f1((st.y0 + i * 2) * CU) + '" x2="' + f1(st.x1 * CU) + '" y2="' + f1((st.y0 + i * 2) * CU) + '"' + thin + '/>'
            : '<line x1="' + f1((st.x0 + i * 2) * CU) + '" y1="' + f1(st.y0 * CU) + '" x2="' + f1((st.x0 + i * 2) * CU) + '" y2="' + f1(st.y1 * CU) + '"' + thin + '/>');
        }
      }
      g.push(R(r));
      const c = outward(p.face, r);
      g.push(post(c[0][0], c[0][1]) + post(c[1][0], c[1][1]));
      // table at the roomier end, label at the other
      const span = horiz ? r.x1 - r.x0 : r.y1 - r.y0, depth = horiz ? r.y1 - r.y0 : r.x1 - r.x0;
      const tl = span >= 40 ? 7 : 5.6, fw = cl(tl + 3.4), fd = cl(3.5 + 3.4);
      let labelAt = [(r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2];
      if (span >= fw + 11 && depth >= fd + 2) {
        const low = dm > rm;                         // table away from the door
        const a0 = low ? (horiz ? r.x0 : r.y0) + 2 : (horiz ? r.x1 : r.y1) - 2 - fw;
        const b0 = (horiz ? r.y0 : r.x0) + Math.round((depth - fd) / 2);
        const tr = horiz ? { x0: a0, y0: b0, x1: a0 + fw, y1: b0 + fd } : { x0: b0, y0: a0, x1: b0 + fd, y1: a0 + fw };
        const pen = new Pen(horiz ? 'T' : 'L', tr);
        diningSet(3.5, tl, false)(pen);
        g.push('<g fill="#fff" stroke="' + INK + '" stroke-width="0.8">' + pen.svg() + '</g>');
        const rest0 = low ? a0 + fw : (horiz ? r.x0 : r.y0), rest1 = low ? (horiz ? r.x1 : r.y1) : a0;
        labelAt = horiz ? [(rest0 + rest1) / 2, (r.y0 + r.y1) / 2] : [(r.x0 + r.x1) / 2, (rest0 + rest1) / 2];
      }
      outText.push({ x: labelAt[0] * CU, y: labelAt[1] * CU, name: 'Deck', size: fmtFtIn((r.x1 - r.x0) / G) + ' x ' + fmtFtIn((r.y1 - r.y0) / G), fs: 13, rot: 0 });
    }

    /* ---- fixtures and furniture ---- */
    if (L.furn && L.furn.length) g.push('<g fill="#fff" stroke="' + INK + '" stroke-width="0.85" stroke-linejoin="round" stroke-linecap="round">' + L.furn.join('') + '</g>');

    /* ---- interior partitions ---- */
    const isNewRoom = (id) => !!(L.rooms[id] && L.rooms[id].isNew);
    let wd = '';
    for (const s of L.segs) {
      if (s.a < 0 || s.b < 0 || L.isOpen(s.a, s.b)) continue;
      const t = hasNew && isNewRoom(s.a) !== isNewRoom(s.b) ? 6 : 4;
      const x = s.o === 'h' ? s.s0 * CU - t / 2 : s.c * CU - t / 2, y = s.o === 'h' ? s.c * CU - t / 2 : s.s0 * CU - t / 2;
      const w = s.o === 'h' ? (s.s1 - s.s0) * CU + t : t, h = s.o === 'h' ? t : (s.s1 - s.s0) * CU + t;
      wd += 'M' + f1(x) + ' ' + f1(y) + 'h' + f1(w) + 'v' + f1(h) + 'h' + f1(-w) + 'Z';
    }
    if (wd) g.push('<path d="' + wd + '" fill="' + INK + '"/>');

    /* ---- exterior walls: the band between the outline and its inset ---- */
    const solid = (x, y) => {
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) if (!inM(x + dx, y + dy)) return false;
      return true;
    };
    g.push('<path d="' + loopsPath(traceLoops(inM, W, H)) + loopsPath(traceLoops(solid, W, H)) + '" fill="' + INK + '" fill-rule="evenodd"/>');

    /* ---- openings ---- */
    const ops = [];
    const mapPt = (d, s, k) => (d.o === 'h' ? [s, d.c * CU + k] : [d.c * CU + k, s]);
    const seg = (d, s0, k0, s1, k1, attrs) => {
      const a = mapPt(d, s0, k0), b = mapPt(d, s1, k1);
      return '<line x1="' + f1(a[0]) + '" y1="' + f1(a[1]) + '" x2="' + f1(b[0]) + '" y2="' + f1(b[1]) + '"' + attrs + '/>';
    };
    const cutBox = (d, k0, k1) => {
      const a = mapPt(d, d.s0 * CU, Math.min(k0, k1)), b = mapPt(d, d.s1 * CU, Math.max(k0, k1));
      return '<rect x="' + f1(Math.min(a[0], b[0])) + '" y="' + f1(Math.min(a[1], b[1])) + '" width="' + f1(Math.abs(b[0] - a[0])) + '" height="' + f1(Math.abs(b[1] - a[1])) + '" fill="#fff"/>';
    };
    const ln = ' stroke="' + INK + '" stroke-width="0.85" fill="none"';
    const swing = (d, k0) => {
      const w = (d.s1 - d.s0) * CU;
      const sH = (d.hinge ? d.s1 : d.s0) * CU, sJ = (d.hinge ? d.s0 : d.s1) * CU;
      const tip = mapPt(d, sH, k0 + d.into * w), hin = mapPt(d, sH, k0), jam = mapPt(d, sJ, k0);
      const cross = (tip[0] - hin[0]) * (jam[1] - hin[1]) - (tip[1] - hin[1]) * (jam[0] - hin[0]);
      return '<line x1="' + f1(hin[0]) + '" y1="' + f1(hin[1]) + '" x2="' + f1(tip[0]) + '" y2="' + f1(tip[1]) + '" stroke="' + INK + '" stroke-width="1.5"/>' +
        '<path d="M' + f1(tip[0]) + ' ' + f1(tip[1]) + 'A' + f1(w) + ' ' + f1(w) + ' 0 0 ' + (cross > 0 ? 1 : 0) + ' ' + f1(jam[0]) + ' ' + f1(jam[1]) + '" fill="none" stroke="' + INK + '" stroke-width="0.7"/>';
    };
    for (const d of (L.doors || [])) {
      const a = d.s0 * CU, b = d.s1 * CU, m = (a + b) / 2;
      if (d.ext) {
        const i = d.into;                                  // +1: indoors is on the positive side
        ops.push(cutBox(d, -0.5 * i, 6.4 * i));
        if (d.kind === 'entry') {
          ops.push(seg(d, a, 0.5 * i, b, 0.5 * i, ln));
          ops.push(swing(d, 3 * i));
        } else if (d.kind === 'slider') {
          ops.push(seg(d, a, 0.6 * i, b, 0.6 * i, ln) + seg(d, a, 5.4 * i, b, 5.4 * i, ln));
          ops.push(seg(d, a, 2.2 * i, m + 3, 2.2 * i, ' stroke="' + INK + '" stroke-width="1.3"') + seg(d, m - 3, 3.8 * i, b, 3.8 * i, ' stroke="' + INK + '" stroke-width="1.3"'));
        } else {
          ops.push(seg(d, a, 0.7 * i, b, 0.7 * i, ln));
          ops.push(seg(d, a, 3.2 * i, b, 3.2 * i, ' stroke="' + INK + '" stroke-width="0.85" stroke-dasharray="5 3.5" fill="none"'));
          ops.push(seg(d, a, 0, a, 6 * i, ln) + seg(d, b, 0, b, 6 * i, ln));
        }
        continue;
      }
      ops.push(cutBox(d, -3.6, 3.6));
      if (d.kind === 'door') ops.push(swing(d, 0));
      else if (d.kind === 'slide') ops.push(seg(d, a, -0.9, m + 2, -0.9, ln) + seg(d, m - 2, 0.9, b, 0.9, ln));
    }
    for (const w of (L.windows || [])) {
      const a = w.s0 * CU, b = w.s1 * CU, i = w.inside;
      ops.push(cutBox(w, -0.5 * i, 6.4 * i));
      ops.push(seg(w, a, 0.5 * i, b, 0.5 * i, ln) + seg(w, a, 3 * i, b, 3 * i, ln) + seg(w, a, 5.5 * i, b, 5.5 * i, ln));
      ops.push(seg(w, a, 0, a, 6 * i, ln) + seg(w, b, 0, b, 6 * i, ln));
    }
    g.push(ops.join(''));

    /* ---- labels ---- */
    const halo = ' paint-order="stroke" stroke="#fff" stroke-width="3.4" stroke-linejoin="round"';
    const label = (t) => {
      const tr = t.rot ? ' transform="rotate(' + t.rot + ' ' + f1(t.x) + ' ' + f1(t.y) + ')"' : '';
      const fs = t.fs, fs2 = fs * 0.72;
      const y1 = t.size ? t.y - fs * 0.1 : t.y + fs * 0.34;
      let s = '<text x="' + f1(t.x) + '" y="' + f1(y1) + '" font-size="' + f1(fs) + '"' + tr + '>' + esc(t.name) + '</text>';
      if (t.size) s += '<text x="' + f1(t.x) + '" y="' + f1(t.y + fs * 0.1 + fs2 * 0.86) + '" font-size="' + f1(fs2) + '"' + tr + '>' + esc(t.size) + '</text>';
      return s;
    };
    g.push('<g font-family="' + SERIF + '" font-weight="700" text-anchor="middle" fill="' + INK + '"' + halo + '>' + (L.labels || []).map(label).join('') + '</g>');
    if (outText.length) g.push('<g font-family="' + SANS + '" font-weight="500" text-anchor="middle" fill="' + INK + '"' + halo + '>' + outText.map(label).join('') + '</g>');
    if (L.notes && L.notes.length) {
      g.push('<g font-family="' + SANS + '" font-weight="600" font-size="7.2" text-anchor="middle" fill="' + INK + '"' + halo + '>' +
        L.notes.map((n) => '<text x="' + f1(n.x) + '" y="' + f1(n.y) + '">' + esc(n.t) + '</text>').join('') + '</g>');
    }

    /* ---- dimension strings: front and left ---- */
    const dims = [];
    if (o.dims !== false) {
      const merge = (pts) => {
        const outp = [pts[0]];
        for (let i = 1; i < pts.length - 1; i++) if (pts[i] - outp[outp.length - 1] >= 6 && pts[pts.length - 1] - pts[i] >= 6) outp.push(pts[i]);
        outp.push(pts[pts.length - 1]);
        return outp;
      };
      const bx = [mb.x0], floor = [];
      for (let x = mb.x0; x < mb.x1; x++) { let f = -1; for (let y = H - 1; y >= 0; y--) if (inM(x, y)) { f = y + 1; break; } floor.push(f); }
      for (let x = mb.x0 + 1; x < mb.x1; x++) if (floor[x - mb.x0] !== floor[x - 1 - mb.x0]) bx.push(x);
      bx.push(mb.x1);
      const by = [mb.y0], left = [];
      for (let y = mb.y0; y < mb.y1; y++) { let f = -1; for (let x = 0; x < W; x++) if (inM(x, y)) { f = x; break; } left.push(f); }
      for (let y = mb.y0 + 1; y < mb.y1; y++) if (left[y - mb.y0] !== left[y - 1 - mb.y0]) by.push(y);
      by.push(mb.y1);
      const dl = ' stroke="' + INK + '" stroke-width="0.7" fill="none"';
      const tick = ' stroke="' + INK + '" stroke-width="1.5"';
      const hString = (pts, yb, tails) => {
        let s = '<line x1="' + f1(pts[0] * CU - 5) + '" y1="' + f1(yb) + '" x2="' + f1(pts[pts.length - 1] * CU + 5) + '" y2="' + f1(yb) + '"' + dl + '/>';
        pts.forEach((p, i) => {
          const x = p * CU;
          const edge = tails ? Math.max(floor[clamp(p - mb.x0, 0, floor.length - 1)], floor[clamp(p - 1 - mb.x0, 0, floor.length - 1)]) * CU + 5 : yb - 14;
          s += '<line x1="' + f1(x) + '" y1="' + f1(Math.min(Math.max(edge, yb - 30), yb - 4)) + '" x2="' + f1(x) + '" y2="' + f1(yb + 5) + '"' + dl + '/>';
          s += '<line x1="' + f1(x - 3.4) + '" y1="' + f1(yb + 3.4) + '" x2="' + f1(x + 3.4) + '" y2="' + f1(yb - 3.4) + '"' + tick + '/>';
          if (i) s += '<text x="' + f1((pts[i - 1] + p) / 2 * CU) + '" y="' + f1(yb - 4) + '">' + esc(fmtFtIn((p - pts[i - 1]) / G)) + '</text>';
        });
        return s;
      };
      const vString = (pts, xb, tails) => {
        let s = '<line x1="' + f1(xb) + '" y1="' + f1(pts[0] * CU - 5) + '" x2="' + f1(xb) + '" y2="' + f1(pts[pts.length - 1] * CU + 5) + '"' + dl + '/>';
        pts.forEach((p, i) => {
          const y = p * CU;
          const edge = tails ? Math.min(left[clamp(p - mb.y0, 0, left.length - 1)], left[clamp(p - 1 - mb.y0, 0, left.length - 1)]) * CU - 5 : xb + 14;
          s += '<line x1="' + f1(Math.max(Math.min(edge, xb + 30), xb + 4)) + '" y1="' + f1(y) + '" x2="' + f1(xb - 5) + '" y2="' + f1(y) + '"' + dl + '/>';
          s += '<line x1="' + f1(xb - 3.4) + '" y1="' + f1(y + 3.4) + '" x2="' + f1(xb + 3.4) + '" y2="' + f1(y - 3.4) + '"' + tick + '/>';
          if (i) { const my = (pts[i - 1] + p) / 2 * CU; s += '<text x="' + f1(xb - 4) + '" y="' + f1(my) + '" transform="rotate(-90 ' + f1(xb - 4) + ' ' + f1(my) + ')">' + esc(fmtFtIn((p - pts[i - 1]) / G)) + '</text>'; }
        });
        return s;
      };
      const mx = merge(bx), my = merge(by);
      let yb = ex.y1 * CU + 26, xb = ex.x0 * CU - 26;
      let s = '';
      if (mx.length > 2) { s += hString(mx, yb, true); yb += 22; }
      s += hString([mb.x0, mb.x1], yb, mx.length <= 2);
      if (my.length > 2) { s += vString(my, xb, true); xb -= 22; }
      s += vString([mb.y0, mb.y1], xb, my.length <= 2);
      dims.push('<g font-family="' + SANS + '" font-size="9.4" font-weight="500" text-anchor="middle" fill="' + INK + '">' + s + '</g>');
      ex.dimY = yb + 8; ex.dimX = xb - 14;
    }

    /* ---- caption row: level name, note, legend, scale bar, north arrow ---- */
    const vx0 = Math.min(ex.x0 * CU - 14, ex.dimX != null ? ex.dimX : Infinity);
    const vx1 = ex.x1 * CU + 14;
    const vy0 = ex.y0 * CU - 14;
    let cy = (ex.dimY != null ? ex.dimY : ex.y1 * CU + 10) + 26;
    const cap = [];
    const caption = clean(o.caption || '');
    const capW = textWidth(caption, 15) * 1.12 + 6;
    cap.push('<text x="' + f1(vx0 + 4) + '" y="' + f1(cy) + '" font-family="' + SANS + '" font-size="15" font-weight="500" letter-spacing="1.4" fill="' + INK + '">' + esc(caption) + '</text>');
    cap.push('<line x1="' + f1(vx0 + 4) + '" y1="' + f1(cy + 4.5) + '" x2="' + f1(vx0 + 4 + capW) + '" y2="' + f1(cy + 4.5) + '" stroke="' + INK + '" stroke-width="1"/>');
    // legend, scale bar and north arrow: one row when the plan is wide enough,
    // otherwise the north arrow stays beside the caption and the rest drops a row
    const width = vx1 - vx0;
    const bits = [];
    if (hasNew && o.legend) {
      const text = clean(o.legend).toUpperCase();
      bits.push({ w: 30 + textWidth(text, 8.2) * 1.1, draw: (x, y) =>
        '<rect x="' + f1(x) + '" y="' + f1(y - 10) + '" width="24" height="12" fill="url(#' + uid + 'h)" stroke="' + INK + '" stroke-width="0.8"/>' +
        '<text x="' + f1(x + 30) + '" y="' + f1(y) + '" font-family="' + SANS + '" font-size="8.2" font-weight="600" letter-spacing="0.8" fill="' + INK + '">' + esc(text) + '</text>' });
    }
    if (o.scaleBar !== false) {
      const marks = width >= 560 ? [0, 5, 10, 20] : [0, 5, 10];
      bits.push({ w: marks[marks.length - 1] * PX + 22, draw: (x, y) => {
        let q = '';
        for (let i = 1; i < marks.length; i++) {
          q += '<rect x="' + f1(x + marks[i - 1] * PX) + '" y="' + f1(y - 7) + '" width="' + f1((marks[i] - marks[i - 1]) * PX) + '" height="4.5" fill="' + (i % 2 ? INK : '#fff') + '" stroke="' + INK + '" stroke-width="0.7"/>';
        }
        marks.forEach((m, i) => { q += '<text x="' + f1(x + m * PX) + '" y="' + f1(y + 7.5) + '" text-anchor="middle">' + m + (i === marks.length - 1 ? ' FT' : '') + '</text>'; });
        return '<g font-family="' + SANS + '" font-size="7" font-weight="500" fill="' + INK + '">' + q + '</g>';
      } });
    }
    const northMark = (x, y) => {
      const rr = 13, nx = o.north.x, ny = o.north.y;
      return '<g stroke="' + INK + '" fill="none"><circle cx="' + f1(x) + '" cy="' + f1(y) + '" r="' + rr + '" stroke-width="0.8"/>' +
        '<line x1="' + f1(x - rr - 4) + '" y1="' + f1(y) + '" x2="' + f1(x + rr + 4) + '" y2="' + f1(y) + '" stroke-width="0.6"/>' +
        '<line x1="' + f1(x) + '" y1="' + f1(y - rr - 4) + '" x2="' + f1(x) + '" y2="' + f1(y + rr + 4) + '" stroke-width="0.6"/>' +
        '<line x1="' + f1(x) + '" y1="' + f1(y) + '" x2="' + f1(x + nx * (rr + 5)) + '" y2="' + f1(y + ny * (rr + 5)) + '" stroke-width="2.6"/></g>' +
        '<text x="' + f1(x + nx * (rr + 12)) + '" y="' + f1(y + ny * (rr + 12) + 3) + '" text-anchor="middle" font-family="' + SANS + '" font-size="8" font-weight="600" fill="' + INK + '">N</text>';
    };
    const bitsW = bits.reduce((acc, q) => acc + q.w + 18, 0);
    const northW = o.north ? 52 : 0;
    let rowY = cy, needW = capW + 8;
    if (capW + 22 + bitsW + northW <= width - 6) {
      let x = vx0 + 4 + capW + 22;
      for (const q of bits) { cap.push(q.draw(x, rowY)); x += q.w + 18; }
      if (o.north) cap.push(northMark(x + 20, rowY - 5));
    } else {
      if (o.north) { cap.push(northMark(vx0 + 4 + capW + 40, rowY - 5)); needW = capW + 80; }
      if (bits.length) {
        rowY += 30;
        let x = vx0 + 4;
        for (const q of bits) { cap.push(q.draw(x, rowY)); x += q.w + 18; }
        needW = Math.max(needW, x - vx0);
      }
    }
    const noteY = rowY + 22;
    cap.push('<text x="' + f1(vx0 + 4) + '" y="' + f1(noteY) + '" font-family="' + SANS + '" font-size="7" font-weight="600" letter-spacing="0.9" fill="#3a3a3a">' + esc(DISCLAIMER) + '</text>');
    const vy1 = noteY + 10;
    const vbw = Math.max(width, needW, textWidth(DISCLAIMER, 7) * 1.25 + 12);

    const defs = '<defs><pattern id="' + uid + 'h" width="7.5" height="7.5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">' +
      '<rect width="7.5" height="7.5" fill="#fff"/><line x1="0" y1="0" x2="0" y2="7.5" stroke="#555" stroke-width="1.1"/></pattern></defs>';
    const svg = '<svg class="pf-svg" xmlns="http://www.w3.org/2000/svg" viewBox="' + f1(vx0) + ' ' + f1(vy0) + ' ' + f1(vbw) + ' ' + f1(vy1 - vy0) + '" role="img" aria-label="' + esc(caption + ' concept floor layout') + '">' +
      defs + '<rect x="' + f1(vx0) + '" y="' + f1(vy0) + '" width="' + f1(vbw) + '" height="' + f1(vy1 - vy0) + '" fill="#fff"/>' +
      g.join('') + dims.join('') + cap.join('') + '</svg>';
    return { svg: svg, width: vbw, height: vy1 - vy0 };
  }

  /* ====================================================================== *
   *  25. Model: existing and proposed layouts from one input
   * ====================================================================== */

  function readProposal(input) {
    let p = input.proposed || input.proposal || null;
    if (!p && input.addition) p = { type: 'addition', polygon: Array.isArray(input.addition) ? input.addition : input.addition.polygon, areaSqFt: input.addition.areaSqFt, stories: input.addition.stories };
    if (!p && input.secondStory) p = Object.assign({ type: 'second-story' }, typeof input.secondStory === 'object' ? input.secondStory : {});
    if (!p && input.adu) p = { type: 'adu', polygon: Array.isArray(input.adu) ? input.adu : input.adu.polygon, areaSqFt: input.adu.areaSqFt };
    if (!p || !p.type) return null;
    const type = String(p.type).toLowerCase().replace(/[_\s]+/g, '-');
    const out = { type: type === 'secondstory' ? 'second-story' : type, polygon: normRing(p.polygon), areaSqFt: num(p.areaSqFt != null ? p.areaSqFt : p.areaSf), stories: num(p.stories) || 1, costRange: p.costRange || null, timeline: p.timeline || null };
    if (out.type === 'addition' && !out.polygon) return null;
    if (out.type === 'adu' && !out.polygon) return null;
    if (out.type !== 'addition' && out.type !== 'second-story' && out.type !== 'adu') return null;
    return out;
  }

  /* Size of upper floor the concept fills well: the whole house stays near
     five bedrooms, so a house that already has most of them gets a smaller
     upper floor instead of one padded with spare rooms. */
  const UPPER_SF_FOR_ROOM = [0, 700, 1000, 1300, 1600];
  function secondStoryCapSf(existingBeds) {
    const room = Math.max(1, 5 - (isFinite(existingBeds) && existingBeds > 0 ? existingBeds : 3));
    return UPPER_SF_FOR_ROOM[Math.min(4, room)];
  }
  function secondStoryTargetSf(input) {
    const fp = num(input && (input.footprintSqFt != null ? input.footprintSqFt : input.footprintSf));
    if (!(fp > 0)) return 1600;
    const prog = buildProgram(Object.assign({}, input, { stories: 1 }), fp);
    return secondStoryCapSf(prog.beds);
  }

  function secondStoryProgram(sf, existingBeds) {
    const lp = { kind: 'upper', powder: false, bays: 0, laundryUp: sf >= 700 };
    // a suite first, then bedrooms; spare area becomes a bonus room or loft
    if (sf < 560) { lp.beds = 1; lp.full = sf >= 380 ? 2 : 1; }
    else if (sf < 950) { lp.beds = 2; lp.full = 2; }
    else if (sf < 1500) { lp.beds = 3; lp.full = 2; }
    else { lp.beds = 4; lp.full = 3; }
    // the whole house stays near five bedrooms
    if (existingBeds != null && isFinite(existingBeds)) {
      const room = Math.max(1, 5 - existingBeds);
      if (lp.beds > room) { lp.beds = room; lp.full = Math.min(lp.full, room <= 1 ? 1 : 2); }
    }
    return lp;
  }

  /* Part of the footprint a smaller upper level would sit on. */
  function partialUpper(mask, W, H, stairRect, targetCells) {
    const dec = decompose(mask, W, H, cl(10), cl(10) * cl(9), 8);
    if (!dec.rects.length) return mask;
    let R = dec.rects[0];
    if (stairRect) {
      let bo = -1;
      for (const r of dec.rects) {
        const o = Math.max(0, Math.min(r.x1, stairRect.x1) - Math.max(r.x0, stairRect.x0)) * Math.max(0, Math.min(r.y1, stairRect.y1) - Math.max(r.y0, stairRect.y0));
        if (o > bo) { bo = o; R = r; }
      }
    }
    let r = { x0: R.x0, y0: R.y0, x1: R.x1, y1: R.y1 };
    if (rarea(r) > targetCells * 1.2) {
      if (rw(r) >= rh(r)) {
        const want = clamp(Math.round(targetCells / rh(r)), cl(20), rw(r));
        const sc = stairRect ? (stairRect.x0 + stairRect.x1) / 2 : (r.x0 + r.x1) / 2;
        const x0 = clamp(Math.round(sc - want * 0.4), r.x0, r.x1 - want);
        r = { x0: x0, y0: r.y0, x1: x0 + want, y1: r.y1 };
      } else {
        const want = clamp(Math.round(targetCells / rw(r)), cl(20), rh(r));
        const sc = stairRect ? stairRect.y1 : r.y1;
        const y1 = clamp(Math.round(sc + want * 0.15), r.y0 + want, r.y1);
        r = { x0: r.x0, y0: y1 - want, x1: r.x1, y1: y1 };
      }
    }
    const out = new Uint8Array(W * H);
    for (let y = r.y0; y < r.y1; y++) for (let x = r.x0; x < r.x1; x++) if (mask[y * W + x]) out[y * W + x] = 1;
    return out;
  }

  /* Upper level outline of an existing two level house. */
  function existingUpperMask(env, main, prog) {
    const W = env.W, H = env.H, total = countCells(env.mask);
    const g = main.meta.garage;
    if (!g) return env.mask;
    const gCells = rarea(g.rect);
    const noGarage = env.mask.slice();
    for (let y = g.rect.y0; y < g.rect.y1; y++) noGarage.fill(0, y * W + g.rect.x0, y * W + g.rect.x1);
    // whole wings only: strips too shallow for a room stay one story, and so
    // do wings that meet the stair wing at no more than a corner
    const st = main.meta.stair && main.meta.stair.rect;
    const wings = decompose(noGarage, W, H, cl(10), cl(10) * cl(12), 6).rects;
    let start = 0, bo = -1;
    wings.forEach((r, i) => {
      const o = st ? Math.max(0, Math.min(r.x1, st.x1) - Math.max(r.x0, st.x0)) * Math.max(0, Math.min(r.y1, st.y1) - Math.max(r.y0, st.y0)) : rarea(r);
      if (o > bo) { bo = o; start = i; }
    });
    const joined = new Set(wings.length ? [start] : []), todo = wings.length ? [start] : [];
    while (todo.length) {
      const i = todo.pop();
      wings.forEach((r, j) => { if (!joined.has(j) && rectContact(wings[i], r) >= cl(3.5)) { joined.add(j); todo.push(j); } });
    }
    const cand = new Uint8Array(W * H);
    joined.forEach((i) => { const r = wings[i]; for (let y = r.y0; y < r.y1; y++) cand.fill(1, y * W + r.x0, y * W + r.x1); });
    const holdsStair = (m) => !st || (m[st.y0 * W + st.x0] && m[(st.y1 - 1) * W + st.x1 - 1]);
    if (!holdsStair(cand) || countCells(cand) < total * 0.45) return env.mask;
    const big = decompose(cand, W, H, cl(14), cl(14) * cl(18), 1).rects[0];
    if (!big || rarea(big) < countCells(cand) * 0.5) return env.mask;
    // small houses build over the garage too, so the upper floor keeps room for real bedrooms
    if (!prog.livingKnown) return (gCells > total * 0.3 && (total - gCells) >= 750 * G * G) ? cand : env.mask;
    const upTarget = prog.livingSf * G * G - (total - gCells);
    return upTarget >= total * 0.93 ? env.mask : cand;
  }

  /* Names for rooms that do not have one yet. Bedrooms and baths are
     numbered, the primary bedroom first; numbers freed by converted rooms
     are used again. */
  function nameRooms(levels, st) {
    const beds = [], baths = [], usedBed = new Set(), usedBath = new Set();
    let primaryNamed = !!(st && st.primary), plainBath = null, bathCount = 0;
    levels.forEach((lv, li) => lv.L.rooms.forEach((r) => {
      if (!r.n) return;
      if (r.type === 'bed') {
        const m = r.name && /^Bdrm\. #(\d+)$/.exec(r.name);
        if (m) { usedBed.add(Number(m[1])); if (r.primary) primaryNamed = true; }
        else if (r.name) primaryNamed = primaryNamed || !!r.primary;
        else beds.push({ r: r, li: li });
      } else if (r.type === 'bath') {
        bathCount++;
        const m = r.name && /^Bath (\d+)$/.exec(r.name);
        if (m) usedBath.add(Number(m[1]));
        else if (r.name === 'Bath') plainBath = r;
        else baths.push({ r: r, li: li, L: lv.L });
      }
    }));
    const next = (used) => { let n = 1; while (used.has(n)) n++; used.add(n); return n; };
    const pos = (o) => o.r.main.y0 * 10000 + o.r.main.x0;
    beds.sort((a, b) => ((b.r.primary ? 1 : 0) - (a.r.primary ? 1 : 0)) || (b.li - a.li) || (pos(a) - pos(b)));
    for (const o of beds) {
      if (o.r.primary && primaryNamed) o.r.name = 'Primary Suite';
      else { if (o.r.primary) primaryNamed = true; o.r.name = 'Bdrm. #' + next(usedBed); }
    }
    if (plainBath && baths.length) { plainBath.name = 'Bath ' + next(usedBath); }
    const rank = (o) => { const e = o.r.ensuite >= 0 ? o.L.rooms[o.r.ensuite] : null; return e && e.primary ? 0 : 1; };
    baths.sort((a, b) => (rank(a) - rank(b)) || (b.li - a.li) || (pos(a) - pos(b)));
    for (const o of baths) o.r.name = bathCount === 1 ? 'Bath' : 'Bath ' + next(usedBath);
    levels.forEach((lv) => lv.L.rooms.forEach((r) => { if (r.n && !r.name) r.name = NAMES[r.type] || 'Room'; }));
    if (st) st.primary = primaryNamed;
  }

  function finishLayout(L, opts, env) {
    L.buildOpenings();
    L.buildOutdoor({ porch: opts.porch, deck: opts.deck, envelope: env || null });
    L.furnish({ furniture: opts.furniture, cars: opts.cars });
  }

  const sfOfRoom = (L, type) => L.rooms.filter((r) => r.n > 0 && r.type === type).reduce((a, r) => a + r.n, 0) / (G * G);
  const countType = (levels, type) => levels.reduce((a, lv) => a + lv.L.rooms.filter((r) => r.n > 0 && r.type === type).length, 0);

  function buildModel(input, options) {
    const opts = options || {};
    input = input || {};
    const fp = normRing(input.footprint || input.polygon || input.outline);
    if (!fp) return { ok: false, reason: 'no footprint' };
    const mapped = Math.abs(polyArea(fp));
    const fpSf = num(input.footprintSqFt) || mapped;
    const frame = buildFrame(fp, input.front != null ? input.front : (input.street != null ? input.street : input.frontEdge), { yDown: !!input.yDown });
    let prop = readProposal(input);
    const loc = fp.map(frame.toLocal);
    const addLoc = prop && prop.polygon ? prop.polygon.map(frame.toLocal) : null;
    const grid = makeGrid(polyBounds(prop && prop.type === 'addition' && addLoc ? loc.concat(addLoc) : loc));
    const W = grid.W, H = grid.H;
    const mask = outlineToMask(loc, grid);
    const maskCells = countCells(mask);
    if (maskCells < 100 * G * G) return { ok: false, reason: 'footprint too small' };
    const toCells = (pts) => pts.map((p) => ({ x: (p.x - grid.ox) * G, y: (p.y - grid.oy) * G }));
    const envRing = normRing(input.envelope || input.setbackEnvelope || input.setback);
    const lotRing = normRing(input.lot || input.parcel);
    const envCells = envRing ? toCells(envRing.map(frame.toLocal)) : null;
    const env = { W: W, H: H, mask: mask, colFloor: columnFloor(mask, W, H) };

    const prog = buildProgram(input, fpSf);
    const lv = levelPrograms(prog);
    const wantSecond = !!(prop && prop.type === 'second-story' && prog.levels === 1);
    if (prog.levels === 2) lv.main.stair = 'stair';
    else if (wantSecond) lv.main.stair = 'reserve';

    const main = planGround(env, lv.main).L;
    const existing = [{ key: 'main', caption: prog.levels === 2 ? 'MAIN LEVEL' : (opts.singleCaption || 'MAIN LEVEL'), L: main }];
    let upMask = null;
    if (lv.upper) {
      upMask = existingUpperMask(env, main, prog);
      lv.upper.laundryUp = !main.meta.laundry;
      existing.push({ key: 'upper', caption: 'UPPER LEVEL', L: planUpper({ W: W, H: H, mask: upMask }, lv.upper, main.meta.stair).L });
    }
    nameRooms(existing, { primary: false });

    /* ---- proposed work ---- */
    let proposed = existing, kind = 'none', newSf = 0, where = '', note = null;
    const anchors = (() => {
      const bp = breakpoints(mask, W, H);
      return { x: bp.xs.map((c) => grid.ox + c / G), y: bp.ys.map((c) => grid.oy + c / G) };
    })();
    if (prop && prop.type === 'addition' && addLoc) {
      const raw = outlineToMask(addLoc, grid, anchors);
      let add = new Uint8Array(W * H), uni = new Uint8Array(W * H);
      for (let i = 0; i < W * H; i++) { if (raw[i] && !mask[i]) add[i] = 1; uni[i] = (raw[i] || mask[i]) ? 1 : 0; }
      const closed = closeMask(uni, W, H, cl(4));               // bridge slivers of yard between house and addition
      for (let i = 0; i < W * H; i++) if (closed[i] && !mask[i]) add[i] = 1;
      add = openMask(add, W, H, cl(4));
      // keep the parts that touch the house
      const comp = components(add, W, H);
      const touch = comp.sizes.map(() => false);
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const i = y * W + x;
        if (!add[i]) continue;
        if ((x > 0 && mask[i - 1]) || (x < W - 1 && mask[i + 1]) || (y > 0 && mask[i - W]) || (y < H - 1 && mask[i + W])) touch[comp.lab[i]] = true;
      }
      for (let i = 0; i < W * H; i++) if (add[i] && !(touch[comp.lab[i]] && comp.sizes[comp.lab[i]] >= 30 * G * G)) add[i] = 0;
      const addCells = countCells(add);
      if (addCells >= 40 * G * G) {
        kind = 'addition';
        const mainP = planAddition(main, add).L;
        proposed = [{ key: 'main', caption: existing[0].caption, L: mainP, legend: 'New addition' }];
        if (existing[1]) {
          let upP = existing[1].L;
          if (prop.stories >= 2) { upP = planAddition(existing[1].L, add).L; upP.meta.kind = 'upper'; }
          proposed.push({ key: 'upper', caption: 'UPPER LEVEL', L: upP, legend: prop.stories >= 2 ? 'New addition' : null });
        }
        newSf = prop.areaSqFt || (addCells / (G * G)) * (prop.stories >= 2 && existing[1] ? 2 : 1);
        // where the addition sits relative to the house, in sheet terms
        let ax = 0, ay = 0, hx = 0, hy = 0;
        for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const i = y * W + x; if (add[i]) { ax += x; ay += y; } if (mask[i]) { hx += x; hy += y; } }
        ax /= addCells; ay /= addCells; hx /= maskCells; hy /= maskCells;
        where = Math.abs(ay - hy) >= Math.abs(ax - hx) ? (ay < hy ? 'rear' : 'street side') : 'side';
        if (envCells) {
          let outside = 0;
          for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (add[y * W + x] && !ptInPoly(x + 0.5, y + 0.5, envCells)) outside++;
          note = outside > addCells * 0.03 ? 'env-out' : 'env-in';
        }
      }
    } else if (wantSecond) {
      kind = 'second-story';
      const mainP = main.clone();
      const rr = mainP.rooms.find((r) => r.reserve);
      if (rr) { rr.type = 'stair'; rr.name = null; rr.reserve = false; }
      mainP.settle(); mainP.trace(); mainP.link();
      let um = mask;
      const upCap = secondStoryCapSf(countType(existing, 'bed'));
      if (!prop.polygon && (!prop.areaSqFt || prop.areaSqFt > upCap)) prop = Object.assign({}, prop, { areaSqFt: Math.min(prop.areaSqFt || upCap, upCap, maskCells / (G * G)) });
      if (prop.polygon) {
        const raw = outlineToMask(prop.polygon.map(frame.toLocal), grid, anchors);
        const cut = new Uint8Array(W * H);
        for (let i = 0; i < W * H; i++) if (raw[i] && mask[i]) cut[i] = 1;
        const tidy = largestComponent(openMask(cut, W, H, cl(8)), W, H);
        if (countCells(tidy) >= 200 * G * G) um = tidy;
      } else if (prop.areaSqFt && prop.areaSqFt < (maskCells / (G * G)) * 0.8) {
        um = partialUpper(mask, W, H, mainP.meta.stair && mainP.meta.stair.rect, prop.areaSqFt * G * G);
      }
      const umSf = countCells(um) / (G * G);
      const up = planUpper({ W: W, H: H, mask: um }, secondStoryProgram(umSf, countType(existing, 'bed')), mainP.meta.stair).L;
      up.newMask = um.slice();
      up.settle(); up.trace(); up.link();
      proposed = [{ key: 'main', caption: 'MAIN LEVEL', L: mainP }, { key: 'upper', caption: 'UPPER LEVEL', L: up, legend: 'New second story' }];
      newSf = prop.areaSqFt || umSf;
    }
    // an addition outline that stands clear of the house is a separate building;
    // one that lies over the house adds no ground floor and is left out
    let unitCells = null;
    let strayAddition = !!(prop && prop.type === 'addition' && addLoc && kind === 'none');
    if (strayAddition) {
      const raw = outlineToMask(addLoc, grid);
      let all = 0, over = 0;
      for (let i = 0; i < W * H; i++) if (raw[i]) { all++; if (mask[i]) over++; }
      if (!all || over > all * 0.2) strayAddition = false;
    }
    if (kind !== 'none' || !prop || !addLoc) {
      // handled above, or nothing more to place
    } else if (prop.type === 'adu' || strayAddition) {
      const g2 = makeGrid(polyBounds(addLoc));
      const m2 = outlineToMask(addLoc, g2);
      const sf = countCells(m2) / (G * G);
      if (sf >= 150) {
        kind = 'adu';
        const lp = { kind: 'single', beds: sf < 420 ? 0 : sf < 900 ? 1 : 2, full: 1, powder: false, bays: 0, studio: sf < 420 };
        const unit = planGround({ W: g2.W, H: g2.H, mask: m2, colFloor: columnFloor(m2, g2.W, g2.H) }, lp).L;
        unit.newMask = m2.slice();
        unit.settle(); unit.trace(); unit.link();
        unit.meta.detached = true;
        proposed = existing.concat([{ key: 'adu', caption: strayAddition ? 'DETACHED ADDITION' : 'DETACHED UNIT', L: unit, legend: strayAddition ? 'New detached addition' : 'New detached unit', own: true }]);
        unitCells = toCells(addLoc);                              // where it stands on the lot, for the key plan
        where = strayAddition ? 'detached' : '';
        newSf = prop.areaSqFt || sf;
      }
    }
    if (proposed !== existing) nameRooms(proposed.filter((p) => !p.own), { primary: true });
    proposed.forEach((p) => { if (p.own) nameRooms([p], { primary: false }); });

    const done = new Set();
    for (const p of existing.concat(proposed)) {
      if (done.has(p.L)) continue;
      done.add(p.L);
      finishLayout(p.L, p.own ? Object.assign({}, opts, { deck: false }) : opts, p.own ? null : envCells);
    }

    /* ---- numbers for the area tables ---- */
    const garageSf = sfOfRoom(main, 'garage');
    const mainSf = maskCells / (G * G);
    const upSf = upMask ? countCells(upMask) / (G * G) : 0;
    const estLiving = Math.round((mainSf - garageSf + upSf) / 10) * 10;
    const outSf = (L, k) => (L.out && L.out[k] ? rarea(L.out[k].r) / (G * G) : 0);
    return {
      ok: true, input: input, prog: prog, frame: frame, grid: grid, kind: kind, prop: prop, where: where, note: note,
      existing: existing, proposed: proposed, mask: mask, envCells: envCells, lotCells: lotRing ? toCells(lotRing.map(frame.toLocal)) : null, unitCells: unitCells,
      numbers: {
        footprintSf: fpSf, garageSf: garageSf, living: prog.livingKnown ? prog.livingSf : estLiving, livingKnown: prog.livingKnown,
        newSf: newSf, porchSf: outSf(proposed[0].L, 'porch'), deckSf: outSf(proposed[0].L, 'deck'),
        porchSf0: outSf(main, 'porch'), deckSf0: outSf(main, 'deck'),
        beds0: countType(existing, 'bed'), baths0: countType(existing, 'bath') + 0.5 * countType(existing, 'pwdr'),
        beds1: countType(proposed, 'bed'), baths1: countType(proposed, 'bath') + 0.5 * countType(proposed, 'pwdr')
      }
    };
  }

  /* ====================================================================== *
   *  26. Sheet copy: overview text and area data
   * ====================================================================== */

  const ROOM_WORDS = {
    family: ['a family room', 'family rooms'], bed: ['a bedroom', 'bedrooms'], bath: ['a bath', 'baths'], ldry: ['a laundry', 'laundry rooms'],
    office: ['an office', 'offices'], den: ['a den', 'dens'], bonus: ['a bonus room', 'bonus rooms'], loft: ['a loft', 'lofts'],
    sitting: ['a sitting room', 'sitting rooms'], storage: ['storage', 'storage rooms'], nook: ['a dining nook', 'dining nooks'],
    sunroom: ['a sunroom', 'sunrooms'], great: ['a great room', 'great rooms'], living: ['a living room', 'living rooms'],
    kitchen: ['a kitchen', 'kitchens'], dining: ['a dining room', 'dining rooms'], shop: ['a shop', 'shops'], pwdr: ['a powder room', 'powder rooms'],
    mud: ['a mud room', 'mud rooms'], rec: ['a rec room', 'rec rooms'], media: ['a media room', 'media rooms'], exercise: ['an exercise room', 'exercise rooms'],
    suite: ['a primary suite', 'primary suites']
  };
  const NUM_WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six'];

  function describeRooms(rooms) {
    const count = {}, order = [];
    const hasEnsuite = (r) => rooms.some((q) => q.type === 'bath' && q.ensuite === r.id);
    for (const r of rooms) {
      let key = r.type;
      if (r.type === 'bed' && r.primary && hasEnsuite(r)) key = 'suite';
      if (r.type === 'bath' && r.ensuite >= 0 && rooms.some((q) => q.id === r.ensuite && q.primary)) continue;
      if (!ROOM_WORDS[key]) continue;
      if (!count[key]) { count[key] = 0; order.push(key); }
      count[key]++;
    }
    const rank = { great: 0, living: 0, family: 1, kitchen: 2, dining: 3, suite: 4, bed: 5, bath: 6 };
    order.sort((a, b) => (rank[a] != null ? rank[a] : 9) - (rank[b] != null ? rank[b] : 9));
    const parts = order.map((k) => (count[k] === 1 ? ROOM_WORDS[k][0] : (NUM_WORDS[count[k]] || count[k]) + ' ' + ROOM_WORDS[k][1]));
    if (!parts.length) return '';
    if (parts.length === 1) return parts[0];
    return parts.slice(0, -1).join(', ') + ' and ' + parts[parts.length - 1];
  }

  function overviewText(model, which) {
    const prog = model.prog, n = model.numbers, out = [];
    const verify = 'Verify all rooms, dimensions and structure on site before design or permitting.';
    if (which === 'existing') {
      const main = model.existing[0].L;
      const has = (t) => main.rooms.some((r) => r.n > 0 && r.type === t);
      const bits = ['living spaces are grouped in one wing'];
      if (model.existing.length > 1) bits.push('bedrooms sit on the upper level off a hall');
      else if (has('hall')) bits.push('bedrooms open off a hall');
      bits.push('wet rooms are clustered');
      if (has('garage')) bits.push('the garage sits at the street side');
      const zoning = bits.slice(0, -1).join(', ') + ' and ' + bits[bits.length - 1];
      out.push('This sheet shows a concept room layout fitted to the mapped outline of the home, drawn on ' + (model.existing.length > 1 ? 'two levels' : 'one level') +
        '. ' + zoning.charAt(0).toUpperCase() + zoning.slice(1) + '. It illustrates scale, zoning and circulation only and is not a measured drawing of the current interior.');
      let p2 = (prog.bedsKnown && prog.bathsKnown)
        ? 'Bedroom and bath counts follow public records.'
        : 'Bedroom and bath counts are not on file for this address, so a typical program for the floor area is shown.';
      // say so when the outline could not hold the bedroom count on record
      if (prog.bedsKnown && n.beds0 !== prog.beds) {
        p2 = 'Public records list ' + prog.beds + (prog.beds === 1 ? ' bedroom' : ' bedrooms') + ' and this concept fits ' + n.beds0 + ' within the mapped outline.';
      }
      if (model.input.nonResidential) p2 += ' Public records suggest this building may not be a single family home. The rooms shown are a typical residential arrangement for discussion of the mapped footprint.';
      out.push(p2 + ' ' + verify);
      return out;
    }
    const closing = 'The proposed layout is conceptual and intended to show scale, massing and spatial organization. Final design, structure and zoning review follow a site visit.';
    const price = () => {
      if (model.prop && model.prop.costRange) return 'Planning range: ' + clean(model.prop.costRange).replace(/\.$/, '') + ', based on $' + PRICE_LOW + ' to $' + PRICE_HIGH + ' per sq ft.';
      return 'Planning range: ' + fmtMoney(n.newSf * PRICE_LOW) + ' to ' + fmtMoney(n.newSf * PRICE_HIGH) + ', based on $' + PRICE_LOW + ' to $' + PRICE_HIGH + ' per sq ft.';
    };
    const time = () => (model.prop && model.prop.timeline ? ' Typical timeline: ' + clean(model.prop.timeline).replace(/\.$/, '') + '.' : '');
    if (model.kind === 'addition') {
      const L = model.proposed[0].L;
      const fresh = L.rooms.filter((r) => r.n > 0 && r.isNew);
      const conv = L.rooms.some((r) => r.converted);
      const relit = L.rooms.filter((r) => r.n > 0 && r.relit).length;
      out.push('This option explores ' + (model.prop.stories >= 2 ? 'a two story addition' : 'an addition') + ' of about ' + fmtSf(n.newSf) + ' at the ' + model.where +
        ' of the home, shown hatched. ' + (describeRooms(fresh) ? 'The concept places ' + describeRooms(fresh) + ' in the new space' : 'The new space extends the adjoining rooms') + (conv ? ', and the adjoining bedroom becomes a sitting room that leads to it' : '') + '.' +
        (relit ? ' ' + (relit === 1 ? 'One existing bedroom loses its outside wall and is shown with an interior use.' : 'Existing bedrooms that lose their outside wall are shown with interior uses.') : ''));
      out.push(price() + time());
      let p3 = '';
      if (model.note === 'env-in') p3 = 'The hatched footprint sits inside the setback envelope provided for this lot. ';
      if (model.note === 'env-out') p3 = 'Part of the hatched footprint extends past the setback envelope provided for this lot and would need zoning review. ';
      out.push(p3 + closing);
    } else if (model.kind === 'second-story') {
      const up = model.proposed[1].L;
      out.push('This option explores a second story of about ' + fmtSf(n.newSf) + ' over the existing main level, shown hatched on the upper level plan. The concept places ' +
        describeRooms(up.rooms.filter((r) => r.n > 0)) + ' upstairs, reached by a stair added on the main level.');
      out.push(price() + time());
      out.push(closing);
    } else if (model.kind === 'adu') {
      const unit = model.proposed[model.proposed.length - 1].L;
      out.push('This option explores a detached ' + (model.where === 'detached' ? 'addition' : 'accessory dwelling') + ' of about ' + fmtSf(n.newSf) + ', shown hatched beside the existing layout. The concept places ' +
        describeRooms(unit.rooms.filter((r) => r.n > 0)) + ' in the unit.');
      out.push('Pricing for detached work is prepared in a written estimate.' + time());
      out.push(closing);
    } else {
      out.push('No addition or second story is part of this study yet, so this sheet repeats the concept layout for the mapped footprint.');
      out.push(closing + ' ' + verify);
    }
    return out;
  }

  function areaRows(model, which) {
    const p = model.prog, n = model.numbers, rows = [];
    const add = (k, v) => rows.push([k, v]);
    const outdoor = (porch, deck) => { if (porch >= 20) add('Porch', fmtSf(porch)); if (deck >= 40) add('Deck', fmtSf(deck)); };
    if (which === 'existing' || model.kind === 'none') {
      add('Mapped Footprint', fmtSf(n.footprintSf));
      add(n.livingKnown ? 'Living Area' : 'Living Area (est.)', fmtSf(n.living));
      if (n.garageSf >= 100) add('Garage', fmtSf(n.garageSf));
      outdoor(n.porchSf0, n.deckSf0);
      add('Stories', fmtCount(p.stories) + (p.storiesKnown ? (p.storiesNote ? ' (' + clean(p.storiesNote) + ')' : '') : ' (assumed)'));
      add('Bedrooms', String(p.bedsKnown ? p.beds : n.beds0) + (p.bedsKnown ? '' : ' (assumed)'));
      add('Baths', fmtCount(p.bathsKnown ? p.baths : n.baths0) + (p.bathsKnown ? '' : ' (assumed)'));
      return rows;
    }
    const label = model.kind === 'addition' ? 'Addition' : model.kind === 'second-story' ? 'Second Story' : (model.where === 'detached' ? 'Detached Addition' : 'Detached Unit');
    add(label, fmtSf(n.newSf));
    add(n.livingKnown ? 'Total Living' : 'Total Living (est.)', fmtSf(n.living + n.newSf));
    if (n.garageSf >= 100) add('Garage', fmtSf(n.garageSf));
    outdoor(n.porchSf, n.deckSf);
    add('Bedrooms', String(n.beds1));
    add('Baths', fmtCount(n.baths1));
    if (model.kind !== 'adu') add('Planning Range', fmtMoney(n.newSf * PRICE_LOW) + ' to ' + fmtMoney(n.newSf * PRICE_HIGH));
    return rows;
  }

  /* ====================================================================== *
   *  27. Site key plan: lot, setback envelope, footprint, addition
   * ====================================================================== */

  function renderKeyPlan(model, which) {
    if (!model.envCells && !model.lotCells) return '';
    const L = (which === 'proposed' ? model.proposed : model.existing)[0].L;
    const W = L.W, H = L.H;
    const inM = (x, y) => x >= 0 && y >= 0 && x < W && y < H && L.mask[y * W + x] === 1;
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    const eat = (pts) => { for (const p of pts) { if (p.x < x0) x0 = p.x; if (p.y < y0) y0 = p.y; if (p.x > x1) x1 = p.x; if (p.y > y1) y1 = p.y; } };
    const unit = which === 'proposed' ? model.unitCells : null;
    if (model.envCells) eat(model.envCells);
    if (model.lotCells) eat(model.lotCells);
    if (unit) eat(unit);
    const mb = maskBounds(L.mask, W, H);
    eat([{ x: mb.x0, y: mb.y0 }, { x: mb.x1, y: mb.y1 }]);
    const pad = (x1 - x0) * 0.06 + 4;
    x0 -= pad; y0 -= pad; x1 += pad; y1 += pad * 2.2;
    const k = (x1 - x0) / 300;                       // one drawing unit of a 300 unit wide frame
    const uid = nextUid('pk');
    const ring = (pts) => pts.map((p) => f1(p.x) + ',' + f1(p.y)).join(' ');
    const path = (loops) => loops.map((pts) => 'M' + pts.map((p) => p[0] + ' ' + p[1]).join('L') + 'Z').join('');
    let s = '<svg class="pf-key-svg" xmlns="http://www.w3.org/2000/svg" viewBox="' + f1(x0) + ' ' + f1(y0) + ' ' + f1(x1 - x0) + ' ' + f1(y1 - y0) + '" role="img" aria-label="Site key plan">';
    s += '<defs><pattern id="' + uid + '" width="' + f1(5 * k) + '" height="' + f1(5 * k) + '" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="' + f1(5 * k) + '" stroke="#333" stroke-width="' + f1(1.6 * k) + '"/></pattern></defs>';
    if (model.lotCells) s += '<polygon points="' + ring(model.lotCells) + '" fill="none" stroke="#151515" stroke-width="' + f1(1.1 * k) + '"/>';
    if (model.envCells) s += '<polygon points="' + ring(model.envCells) + '" fill="none" stroke="#151515" stroke-width="' + f1(0.9 * k) + '" stroke-dasharray="' + f1(5 * k) + ' ' + f1(3.5 * k) + '"/>';
    s += '<path d="' + path(traceLoops(inM, W, H)) + '" fill="#fff" fill-rule="evenodd" stroke="#151515" stroke-width="' + f1(2.2 * k) + '" stroke-linejoin="miter"/>';
    if (L.newMask) {
      const loops = traceLoops((x, y) => inM(x, y) && L.newMask[y * W + x] === 1, W, H);
      if (loops.length) s += '<path d="' + path(loops) + '" fill="url(#' + uid + ')" fill-rule="evenodd" stroke="#151515" stroke-width="' + f1(1.4 * k) + '"/>';
    }
    if (unit) s += '<polygon points="' + ring(unit) + '" fill="url(#' + uid + ')" stroke="#151515" stroke-width="' + f1(1.4 * k) + '"/>';
    s += '<text x="' + f1((x0 + x1) / 2) + '" y="' + f1(y1 - pad * 0.5) + '" text-anchor="middle" font-family="' + SANS + '" font-size="' + f1(9.5 * k) + '" font-weight="600" letter-spacing="' + f1(2.5 * k) + '" fill="#151515">STREET SIDE</text>';
    const nx = model.frame.north.x, ny = model.frame.north.y, cx = x1 - 20 * k, cy = y0 + 22 * k, r = 9 * k;
    s += '<g stroke="#151515" fill="none"><circle cx="' + f1(cx) + '" cy="' + f1(cy) + '" r="' + f1(r) + '" stroke-width="' + f1(0.8 * k) + '"/><line x1="' + f1(cx) + '" y1="' + f1(cy) + '" x2="' + f1(cx + nx * r * 1.45) + '" y2="' + f1(cy + ny * r * 1.45) + '" stroke-width="' + f1(2.4 * k) + '"/></g>';
    s += '<text x="' + f1(cx + nx * r * 2.2) + '" y="' + f1(cy + ny * r * 2.2 + 3 * k) + '" text-anchor="middle" font-family="' + SANS + '" font-size="' + f1(8 * k) + '" font-weight="600" fill="#151515">N</text>';
    return s + '</svg>';
  }

  /* ====================================================================== *
   *  28. Sheets
   * ====================================================================== */

  const LOGO = '<svg class="pf-logo" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 92" role="img" aria-label="Pacific Pro Group LLC">' +
    '<g fill="none" stroke="#2c3838" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round">' +
    '<path d="M34 46 54 24 62 32 78 8 96 32 104 24 126 46"/><path d="M54 24 57 36 62 32M78 8 73 26 80 33 85 24 90 30M104 24 107 36"/></g>' +
    '<text x="80" y="68" text-anchor="middle" font-family="' + SERIF + '" font-size="18" letter-spacing="5.5" fill="#2c3838">PACIFIC</text>' +
    '<text x="80" y="81" text-anchor="middle" font-family="' + SERIF + '" font-size="5.8" letter-spacing="2.6" fill="#2c3838">PRO GROUP LLC</text></svg>';

  function titleFor(model, which) {
    if (which === 'existing') return ['EXISTING', 'CONCEPT LAYOUT'];
    if (model.kind === 'addition') return ['PROPOSED', 'ADDITION CONCEPT'];
    if (model.kind === 'second-story') return ['PROPOSED', 'SECOND STORY CONCEPT'];
    if (model.kind === 'adu') return ['PROPOSED', model.where === 'detached' ? 'DETACHED ADDITION CONCEPT' : 'ADU CONCEPT'];
    return ['PROPOSED', 'CONCEPT LAYOUT'];
  }

  function titleBlock(model, title, opts) {
    const host = opts.footer ? opts.footer(title.join(' ')) : '';
    if (host) return String(host);
    const city = clean(model.input.city || opts.city || '').toUpperCase();
    const state = clean(model.input.state || opts.state || 'WA').toUpperCase();
    const logo = opts.logoHtml ? String(opts.logoHtml) : (opts.logoUrl ? '<img class="pf-logo" src="' + esc(opts.logoUrl) + '" alt="Pacific Pro Group LLC">' : LOGO);
    return '<footer class="pf-titleblock"><div class="pf-tb-text"><span class="pf-tb-city">' + esc(city ? city + ' | ' + state : state) + '</span>' +
      '<span class="pf-tb-title">' + esc(title[0] + ' | ' + title[1]) + '</span></div><div class="pf-tb-logo">' + logo + '</div></footer>';
  }

  function renderSheet(model, which, opts) {
    const levels = which === 'existing' ? model.existing : model.proposed;
    const plans = levels.map((lv, i) => {
      const r = renderPlan(lv.L, { caption: lv.caption, north: i === 0 ? model.frame.north : null, legend: which === 'proposed' ? lv.legend : null, dims: opts.dims, scaleBar: opts.scaleBar });
      return { key: lv.key, caption: lv.caption, svg: r.svg, width: r.width, height: r.height };
    });
    const totalW = plans.reduce((a, p) => a + p.width, 0) + 30 * (plans.length - 1);
    const maxH = plans.reduce((a, p) => Math.max(a, p.height), 0);
    // which arrangement draws the plans larger: on screen the sheet may run
    // tall, in print it is a 17 x 11 landscape page
    const side = Math.min(1130 / totalW, 1400 / maxH) > Math.min(1600 / totalW, 1170 / maxH);
    const printSide = Math.min(1130 / totalW, 865 / maxH) >= Math.min(1600 / totalW, 625 / maxH);
    const title = titleFor(model, which);
    const paras = overviewText(model, which).map(clean);
    const rows = areaRows(model, which);
    const key = opts.keyPlan === false ? '' : renderKeyPlan(model, which);
    const heading = which === 'existing' ? 'Existing Layout Overview' : (model.kind === 'none' ? 'Proposed Layout Overview' : title[1].replace(/ CONCEPT$/, '').replace(/\b([A-Z])([A-Z]+)/g, (m, a, b) => a + b.toLowerCase()).replace('Adu', 'ADU') + ' Overview');
    let html = '<article class="pf-sheet pf-sheet--' + which + (side ? ' pf-sheet--side' : ' pf-sheet--stack') + (printSide ? ' pf-print--side' : ' pf-print--stack') + '" aria-label="' + esc((which === 'existing' ? 'Existing' : 'Proposed') + ' concept layout') + '">';
    html += '<header class="pf-flag">' + DISCLAIMER + '</header>';
    html += '<div class="pf-body"><div class="pf-plans" style="--pf-ratio:' + f1(totalW / maxH) + '">';
    for (const p of plans) html += '<figure class="pf-plan" style="flex:' + Math.round(p.width) + ' 1 0%">' + p.svg + '</figure>';
    html += '</div><div class="pf-info">';
    html += '<section class="pf-overview"><h3>' + esc(heading) + '</h3>' + paras.map((t) => '<p>' + esc(t) + '</p>').join('') + '</section>';
    html += '<section class="pf-area"><h3>Area Data</h3><table><tbody>' + rows.map((r) => '<tr><th scope="row">' + esc(clean(r[0])) + '</th><td>' + esc(clean(r[1])) + '</td></tr>').join('') + '</tbody></table></section>';
    if (key) {
      const notes = [];
      if (model.envCells) notes.push('Dashed line: setback envelope.');
      if (which === 'proposed' && model.kind !== 'none') notes.push('Hatch: proposed work.');
      html += '<section class="pf-key"><h3>Site Key Plan</h3>' + key + (notes.length ? '<p class="pf-key-note">' + notes.join(' ') + '</p>' : '') + '</section>';
    }
    html += '</div></div>';
    html += titleBlock(model, title, opts);
    html += '</article>';
    return { key: which, title: title.join(' | '), html: html, plans: plans, overview: paras, areaData: rows };
  }

  function renderSheets(input, options) {
    const opts = options || {};
    const fpIn = normRing((input || {}).footprint || (input || {}).polygon || (input || {}).outline);
    const fpSfIn = num((input || {}).footprintSqFt) || (fpIn ? Math.abs(polyArea(fpIn)) : 0);
    const maxSf = opts.maxFootprintSf != null ? opts.maxFootprintSf : 4000;
    if ((input && input.nonResidential) || (maxSf && fpSfIn > maxSf)) {
      const why = (input && input.nonResidential)
        ? 'Public records suggest this building may not be a single family home.'
        : 'The mapped building outline is about ' + fmtSf(fpSfIn) + ', larger than the homes these concept layouts are drawn for.';
      const html = '<section class="pf-wrap pf-wrap--note" data-pf-version="' + VERSION + '"><article class="pf-sheet pf-sheet--empty pf-sheet--note"><header class="pf-flag">' + DISCLAIMER + '</header>' +
        '<p class="pf-empty">' + esc(why) + ' Concept floor layouts are skipped for this address. A room by room layout is prepared after a site walk, when the real floor plan can be measured.</p></article></section>';
      return { html: html, sheets: [], model: { ok: false, reason: 'skipped' } };
    }
    let model;
    try { model = buildModel(input, opts); } catch (e) { model = { ok: false, reason: 'error', error: e }; }
    if (!model.ok) {
      if (model.error && opts.debug) throw model.error;
      const html = '<section class="pf-wrap"><article class="pf-sheet pf-sheet--empty"><header class="pf-flag">' + DISCLAIMER + '</header>' +
        '<p class="pf-empty">A concept layout can be drawn once a building outline is found for this address.</p></article></section>';
      return { html: html, sheets: [], model: model };
    }
    const sheets = [renderSheet(model, 'existing', opts)];
    if (model.kind !== 'none' || opts.proposedWhenNone === true) sheets.push(renderSheet(model, 'proposed', opts));
    return { html: '<section class="pf-wrap" data-pf-version="' + VERSION + '">' + sheets.map((s) => s.html).join('') + '</section>', sheets: sheets, model: model };
  }

  /* ====================================================================== *
   *  29. Legacy entry points (study object from the feasibility page)
   * ====================================================================== */

  function fromStudy(study) {
    study = study || {};
    const b = study.buildings || {}, prim = b.primary || {};
    const parcel = study.parcel || {}, meta = parcel.meta || {};
    const env = study.envelope || {};
    const opt = study.optimized || null;
    const first = (...v) => { for (const x of v) if (x != null && x !== '') return x; return null; };
    const land = String(meta.landUse || '');
    const input = {
      footprint: prim.polygon, footprintSqFt: prim.areaSqFt,
      stories: first(meta.stories, prim.estStories), storiesSource: meta.stories ? null : (prim.estStories ? 'mapped roof height' : null),
      beds: meta.beds, baths: meta.baths, livingSqFt: meta.livingSqFt, garageSqFt: meta.garageSqFt,
      city: first(study.city, meta.city, parcel.city, study.address && study.address.city, study.location && study.location.city, study.place && study.place.city),
      state: first(study.state, meta.state, parcel.state, study.address && study.address.state),
      front: env.frontEdge || study.frontEdge || null,
      envelope: first(env.polygon, env.ring, env.buildable, env.envelope, Array.isArray(env) ? env : null),
      lot: first(parcel.polygon, parcel.ring, parcel.boundary),
      nonResidential: !!(study.nonSf && (study.nonSf === true || study.nonSf.flag || study.nonSf.flagged || study.nonSf.triggered || study.nonSf.isNonHouse)) ||
        /government|commercial|office|civic|school|church|public|industrial|park/i.test(land)
    };
    if (opt && opt.type === 'addition' && Array.isArray(opt.polygon) && opt.polygon.length >= 3) {
      input.proposed = { type: 'addition', polygon: opt.polygon, areaSqFt: opt.areaSqFt, stories: opt.stories, costRange: opt.costRange, timeline: opt.timeline };
    } else if (opt && opt.type === 'second-story' && !(opt.areaSqFt < 200)) {
      const fullUp = !(opt.areaSqFt && prim.areaSqFt && opt.areaSqFt < prim.areaSqFt * 0.8);
      input.proposed = { type: 'second-story', polygon: fullUp ? opt.polygon : null, areaSqFt: opt.areaSqFt, costRange: opt.costRange, timeline: opt.timeline };
    } else if (opt && opt.type === 'adu' && Array.isArray(opt.polygon) && opt.polygon.length >= 3) {
      input.proposed = { type: 'adu', polygon: opt.polygon, areaSqFt: opt.areaSqFt, timeline: opt.timeline };
    }
    return input;
  }

  /* Drop in replacement for the previous renderConceptFloorSheets(study). */
  function renderConceptFloorSheets(study, options) {
    const opts = Object.assign({}, options || {});
    if (opts.footer == null && opts.hostFooter !== false && typeof renderSheetFooter === 'function') {
      opts.footer = (title) => renderSheetFooter(study, title);       // eslint-disable-line no-undef
    }
    return renderSheets(fromStudy(study), opts).html;
  }

  function inferConceptProgram(study, kind) {
    const input = fromStudy(study);
    const ring = normRing(input.footprint);
    const p = buildProgram(input, num(input.footprintSqFt) || (ring ? Math.abs(polyArea(ring)) : 0));
    return {
      beds: p.beds, baths: p.baths, fullBaths: p.full, halfBaths: p.half, stories: p.stories, twoLevel: p.levels === 2, garageBays: p.bays,
      livingSf: p.livingKnown ? p.livingSf : p.estLiving, footprintSf: p.footprintSf,
      livingKnown: p.livingKnown, storiesKnown: p.storiesKnown, bedsKnown: p.bedsKnown, bathsKnown: p.bathsKnown,
      inferred: !(p.bedsKnown && p.bathsKnown && p.livingKnown), kind: kind || 'existing'
    };
  }

  /* One finished level from an outline. Kept for callers of the old packer. */
  function packConceptLayout(polygon, program, options) {
    const o = options || {}, p = program || {};
    const model = buildModel({ footprint: polygon, beds: p.beds, baths: p.baths, stories: p.stories, livingSqFt: p.livingKnown === false ? null : p.livingSf, front: o.frontEdge || o.front || null }, {});
    if (!model.ok) return null;
    const lv = model.existing[o.levelName === 'upper' && model.existing[1] ? 1 : 0];
    lv.L.caption = lv.caption;
    lv.L.north = model.frame.north;
    return lv.L;
  }

  function renderFloorPlanSvg(layout, opts) {
    if (!layout || !layout.segs) return '';
    const o = opts || {};
    const r = renderPlan(layout, { caption: o.caption || layout.caption || 'MAIN LEVEL', north: layout.north || null, uid: o.uid ? 'pf' + String(o.uid).replace(/[^\w]/g, '') : null, legend: o.legend || null });
    return r ? r.svg : '';
  }

  function mount(target, input, options) {
    const el = typeof target === 'string' ? (typeof document !== 'undefined' ? document.querySelector(target) : null) : target;
    const res = renderSheets(input, options);
    if (el) el.innerHTML = res.html;
    return res;
  }

  return {
    VERSION: VERSION,
    DISCLAIMER: DISCLAIMER,
    render: function (input, options) { return renderSheets(input, options).html; },
    renderSheets: renderSheets,
    mount: mount,
    buildModel: buildModel,
    fromStudy: fromStudy,
    secondStoryTargetSf: secondStoryTargetSf,
    renderConceptFloorSheets: renderConceptFloorSheets,
    inferConceptProgram: inferConceptProgram,
    packConceptLayout: packConceptLayout,
    renderFloorPlanSvg: renderFloorPlanSvg
  };
});


var NOOP_EL = { addEventListener: function () {} };
function mount(ROOT, CFG) {
  CFG = CFG || {};

    /* =========================================================================
       CONSTANTS & PUBLIC DATA ENDPOINTS (FREE, NO API KEYS)
       ========================================================================= */
    const EARTH_RADIUS_FT = 20925646;
    const METERS_TO_FEET = 3.28084;
    const SQFT_PER_ACRE = 43560;

    const ENDPOINTS = {
      esriGeocode: 'https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates',
      censusGeocode: 'https://geocoding.geo.census.gov/geocoder/locations/onelineaddress',
      waParcels: 'https://services.arcgis.com/jsIt88o09Q0r1j8h/arcgis/rest/services/Current_Parcels/FeatureServer/0/query',
      kingParcels: 'https://gismaps.kingcounty.gov/arcgis/rest/services/Property/KingCo_PropertyInfo/MapServer/2/query',
      snoCoPropertyBase: 'https://gis.snoco.org/sas/rest/services/SnoCo_Property/MapServer',
      snoCoParcels: 'https://gis.snoco.org/sas/rest/services/SAS_Services/SAS_Parcels/MapServer/0/query',
      zoneSeattle: 'https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Current_Land_Use_Zoning_Detail_2/FeatureServer/0/query',
      zoneEdmonds: 'https://maps.edmondswa.gov/gis/rest/services/DevServices/Zoning/MapServer/5/query',
      zoneKing: 'https://gismaps.kingcounty.gov/arcgis/rest/services/Planning/KingCo_Zoning/MapServer/1/query',
      zoneWoodway: 'https://services7.arcgis.com/VvsBv7Vn1kZ2wCCG/arcgis/rest/services/ToW_Zoning/FeatureServer/0/query',
      zoneMlt: 'https://services.arcgis.com/efPDmjgxOd3NdvZV/arcgis/rest/services/Zoning_Master_July2026_Sara_Legend/FeatureServer/0/query',
      zoneLynnwoodDraft: 'https://services2.arcgis.com/W2b0jYHWnOivta60/arcgis/rest/services/Future_Zones_Draft_4_25/FeatureServer/0/query',
      zoneSnoCo: 'https://gis.snoco.org/host/rest/services/Hosted/PLANNING__zoning/FeatureServer/0/query',
      zoneSnoCoBase: 'https://gis.snoco.org/host/rest/services/Hosted/PLANNING__zoning',
      bldgSeattle: 'https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Building_Outlines_2023/FeatureServer/0/query',
      bldgSnoCo: 'https://gis.snoco.org/host/rest/services/Hosted/BUILDINGS__roofprints/FeatureServer/0/query',
      bldgMsbfp2: 'https://services.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services/MSBFP2/FeatureServer/0/query',
      overpass: 'https://overpass-api.de/api/interpreter',
      usgs3depSamples: 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/getSamples',
      usgsEpqs: 'https://epqs.nationalmap.gov/v1/json',
      femaNfhl: 'https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/28/query',
      seattleEcaSlope: 'https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services/Environmentally_Critical_Areas_Steep_Slope/FeatureServer/9/query',
      waDnrPortal: 'https://lidarportal.dnr.wa.gov/'
    };

    const state = {
      runId: 0,
      activeControllers: [],
      lastStudy: null,
      cachedSnoCoParcelLayer: null,
      cachedSnoCoZoneUrl: null,
      timerInterval: null,
      startTime: 0
    };

    /* =========================================================================
       DOM HELPERS & FORMATTERS
       ========================================================================= */
    const $ = (sel) => ROOT.querySelector(sel);

    function esc(str) {
      if (str === null || str === undefined) return '';
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    function fmtNum(val, decimals = 0) {
      if (val === null || val === undefined || !Number.isFinite(val)) return 'Not available';
      return val.toLocaleString('en-US', {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals
      });
    }

    function fmtSf(val) {
      if (val === null || val === undefined || !Number.isFinite(val)) return 'Not available';
      return `${fmtNum(Math.round(val))} sf`;
    }

    function fmtDollars(val) {
      return `$${Math.round(val).toLocaleString('en-US')}`;
    }

    function fmtCostRange(sf) {
      const low = Math.round((sf * 400) / 1000) * 1000;
      const high = Math.round((sf * 700) / 1000) * 1000;
      return `about ${fmtDollars(low)} to ${fmtDollars(high)}`;
    }

    function showToast(msg) {
      const el = $('#toast');
      el.textContent = msg;
      el.classList.add('show');
      clearTimeout(el._t);
      el._t = setTimeout(() => el.classList.remove('show'), 2600);
    }

    async function copyCurrentAddress() {
      const addr = state.lastStudy?.geocode?.matchedAddress || $('#address-input').value.trim();
      if (!addr) {
        showToast('Enter or look up an address first.');
        return;
      }
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(addr);
        } else {
          const ta = document.createElement('textarea');
          ta.value = addr;
          ta.style.position = 'fixed';
          ta.style.opacity = '0';
          document.body.appendChild(ta);
          ta.select();
          document.execCommand('copy');
          document.body.removeChild(ta);
        }
        showToast(`Copied: ${addr}`);
      } catch {
        showToast('Could not copy automatically. Select and copy the address above.');
      }
    }

    /* =========================================================================
       FETCH WITH TIMEOUT, CANCELLATION & PLAIN-ENGLISH ERRORS
       ========================================================================= */
    function friendlyError(err, label, timeoutMs) {
      if (!err) return `${label} did not respond.`;
      if (err.name === 'AbortError' || /abort/i.test(String(err.message))) {
        return `${label} timed out after ${Math.round(timeoutMs / 1000)} seconds.`;
      }
      if (err.isArcGisError) {
        return `${label} returned a service error (${err.message}).`;
      }
      if (err instanceof TypeError) {
        return `${label} could not be reached from this browser (network or cross-origin block).`;
      }
      return `${label}: ${err.message || 'service unavailable.'}`;
    }

    let arcgisWarmPromise = null;
    function warmupArcGisOnline() {
      if (arcgisWarmPromise) return arcgisWarmPromise;
      const urls = [
        'https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/info?f=json',
        'https://services.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/info?f=json',
        'https://services.arcgis.com/jsIt88o09Q0r1j8h/arcgis/rest/info?f=json'
      ];
      arcgisWarmPromise = Promise.all(urls.map(async (u) => {
        try {
          const res = await fetch(u, { credentials: 'omit', mode: 'cors' });
          if (res.ok) return true;
        } catch (err) { /* first-contact warmup only */ }
        return false;
      })).then((hits) => {
        if (!hits.some(Boolean)) arcgisWarmPromise = null;
      });
      return arcgisWarmPromise;
    }
    // Kick this off as soon as the script runs so a later lookup can reuse the live connection
    warmupArcGisOnline();

    const _fetchGate = { count: 0, waiters: [] };
    function _acquireFetchSlot() {
      if (_fetchGate.count < 5) {
        _fetchGate.count += 1;
        return Promise.resolve();
      }
      return new Promise((resolve) => { _fetchGate.waiters.push(resolve); });
    }
    function _releaseFetchSlot() {
      const next = _fetchGate.waiters.shift();
      if (next) next();
      else _fetchGate.count = Math.max(0, _fetchGate.count - 1);
    }

    async function fetchJson(url, options = {}, timeoutMs = 12000, label = 'Service') {
      const { retry = true, ...fetchOpts } = options;
      const controller = new AbortController();
      state.activeControllers.push(controller);
      const timer = setTimeout(() => controller.abort(), timeoutMs);

      const once = async (reqUrl, reqOpts) => {
        await _acquireFetchSlot();
        try {
          const res = await fetch(reqUrl, { ...reqOpts, signal: controller.signal, credentials: 'omit', mode: 'cors' });
          if (!res.ok) {
            throw new Error(`HTTP ${res.status}`);
          }
          const data = await res.json();
          if (data && data.error) {
            const e = new Error(data.error.message || `code ${data.error.code || 'unknown'}`);
            e.isArcGisError = true;
            throw e;
          }
          return data;
        } finally {
          _releaseFetchSlot();
        }
      };

      const isGet = !fetchOpts.method || String(fetchOpts.method).toUpperCase() === 'GET';
      const canPostArcGis = isGet && /\/(query|getSamples)\b/i.test(url);
      const maxAttempts = retry ? 3 : 1;

      const tryPost = async () => {
        const u = new URL(url);
        return once(`${u.origin}${u.pathname}`, {
          method: 'POST',
          body: u.searchParams
        });
      };

      let lastErr;
      try {
        for (let i = 0; i < maxAttempts; i++) {
          if (controller.signal.aborted) break;
          try {
            return await once(url, fetchOpts);
          } catch (err) {
            lastErr = err;
            if (err && err.isArcGisError) throw err;
            if (controller.signal.aborted) throw err;
          }
          if (canPostArcGis && !controller.signal.aborted) {
            try {
              return await tryPost();
            } catch (err) {
              lastErr = err;
              if (err && err.isArcGisError) throw err;
              if (controller.signal.aborted) throw err;
            }
          }
          if (i < maxAttempts - 1) {
            await new Promise((r) => setTimeout(r, 500 * (i + 1)));
            if (controller.signal.aborted) break;
          }
        }
        throw lastErr || new Error('Request failed');
      } catch (err) {
        throw new Error(friendlyError(err, label, timeoutMs));
      } finally {
        clearTimeout(timer);
        const idx = state.activeControllers.indexOf(controller);
        if (idx >= 0) state.activeControllers.splice(idx, 1);
      }
    }

    function fetchJsonp(url, timeoutMs = 12000, label = 'Census geocoder') {
      return new Promise((resolve, reject) => {
        const cbName = `__ppgJsonp_${Date.now()}_${Math.floor(Math.random() * 100000)}`;
        const script = document.createElement('script');
        let settled = false;

        const cleanup = () => {
          clearTimeout(timer);
          if (script.parentNode) script.parentNode.removeChild(script);
          try { delete window[cbName]; } catch { window[cbName] = undefined; }
        };

        const timer = setTimeout(() => {
          if (settled) return;
          settled = true;
          cleanup();
          reject(new Error(`${label} timed out after ${Math.round(timeoutMs / 1000)} seconds.`));
        }, timeoutMs);

        window[cbName] = (data) => {
          if (settled) return;
          settled = true;
          cleanup();
          resolve(data);
        };

        script.onerror = () => {
          if (settled) return;
          settled = true;
          cleanup();
          reject(new Error(`${label} could not be loaded.`));
        };

        const sep = url.includes('?') ? '&' : '?';
        script.src = `${url}${sep}callback=${cbName}`;
        document.head.appendChild(script);
      });
    }

    /* =========================================================================
       GEOMETRY & LOCAL FOOT PROJECTION ENGINE
       ========================================================================= */
    function makeProjector(originLon, originLat) {
      const cosLat = Math.cos((originLat * Math.PI) / 180);
      const degToRad = Math.PI / 180;
      return {
        originLon,
        originLat,
        cosLat,
        toFeet(lon, lat) {
          return {
            x: (lon - originLon) * degToRad * EARTH_RADIUS_FT * cosLat,
            y: (lat - originLat) * degToRad * EARTH_RADIUS_FT
          };
        },
        toLonLat(x, y) {
          return {
            lon: originLon + (x / (EARTH_RADIUS_FT * cosLat)) / degToRad,
            lat: originLat + (y / EARTH_RADIUS_FT) / degToRad
          };
        }
      };
    }

    function ringSignedArea(pts) {
      let a = 0;
      for (let i = 0; i < pts.length; i++) {
        const p1 = pts[i];
        const p2 = pts[(i + 1) % pts.length];
        a += p1.x * p2.y - p2.x * p1.y;
      }
      return a * 0.5;
    }

    function cleanRing(pts, eps = 0.05) {
      const out = [];
      for (const p of pts) {
        if (!Number.isFinite(p.x) || !Number.isFinite(p.y)) continue;
        if (out.length === 0) {
          out.push({ x: p.x, y: p.y });
        } else {
          const prev = out[out.length - 1];
          if (Math.hypot(p.x - prev.x, p.y - prev.y) > eps) {
            out.push({ x: p.x, y: p.y });
          }
        }
      }
      if (out.length > 1) {
        const first = out[0];
        const last = out[out.length - 1];
        if (Math.hypot(first.x - last.x, first.y - last.y) <= eps) {
          out.pop();
        }
      }
      return out;
    }

    function ensureCCW(pts) {
      const cleaned = cleanRing(pts);
      if (cleaned.length < 3) return cleaned;
      return ringSignedArea(cleaned) < 0 ? cleaned.slice().reverse() : cleaned;
    }

    function pointInPolygon(pt, poly) {
      let inside = false;
      for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
        const xi = poly[i].x, yi = poly[i].y;
        const xj = poly[j].x, yj = poly[j].y;
        const intersect = ((yi > pt.y) !== (yj > pt.y)) &&
          (pt.x < ((xj - xi) * (pt.y - yi)) / ((yj - yi) || 1e-12) + xi);
        if (intersect) inside = !inside;
      }
      return inside;
    }

    function pointToSegmentDist(p, a, b) {
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const l2 = dx * dx + dy * dy;
      if (l2 < 1e-10) return Math.hypot(p.x - a.x, p.y - a.y);
      let t = ((p.x - a.x) * dx + (p.y - a.y) * dy) / l2;
      t = Math.max(0, Math.min(1, t));
      return Math.hypot(p.x - (a.x + t * dx), p.y - (a.y + t * dy));
    }

    function pointToPolygonDist(pt, poly) {
      if (!poly || poly.length < 3) return Infinity;
      if (pointInPolygon(pt, poly)) return 0;
      let minD = Infinity;
      for (let i = 0; i < poly.length; i++) {
        const d = pointToSegmentDist(pt, poly[i], poly[(i + 1) % poly.length]);
        if (d < minD) minD = d;
      }
      return minD;
    }

    function polygonCentroid(poly) {
      let a = 0, cx = 0, cy = 0;
      for (let i = 0; i < poly.length; i++) {
        const p1 = poly[i];
        const p2 = poly[(i + 1) % poly.length];
        const f = p1.x * p2.y - p2.x * p1.y;
        a += f;
        cx += (p1.x + p2.x) * f;
        cy += (p1.y + p2.y) * f;
      }
      if (Math.abs(a) < 1e-6) {
        const sx = poly.reduce((s, p) => s + p.x, 0) / poly.length;
        const sy = poly.reduce((s, p) => s + p.y, 0) / poly.length;
        return { x: sx, y: sy };
      }
      return { x: cx / (3 * a), y: cy / (3 * a) };
    }

    function polygonInteriorPoint(poly) {
      const c = polygonCentroid(poly);
      if (pointInPolygon(c, poly)) return c;
      const bb = getBounds(poly);
      let bestPt = c;
      let bestDist = -1;
      const steps = 12;
      for (let ix = 1; ix < steps; ix++) {
        for (let iy = 1; iy < steps; iy++) {
          const p = {
            x: bb.minX + (ix / steps) * (bb.maxX - bb.minX),
            y: bb.minY + (iy / steps) * (bb.maxY - bb.minY)
          };
          if (pointInPolygon(p, poly)) {
            let minEdge = Infinity;
            for (let k = 0; k < poly.length; k++) {
              const d = pointToSegmentDist(p, poly[k], poly[(k + 1) % poly.length]);
              if (d < minEdge) minEdge = d;
            }
            if (minEdge > bestDist) {
              bestDist = minEdge;
              bestPt = p;
            }
          }
        }
      }
      return bestPt;
    }

    function getBounds(pts) {
      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
      for (const p of pts) {
        if (p.x < minX) minX = p.x;
        if (p.x > maxX) maxX = p.x;
        if (p.y < minY) minY = p.y;
        if (p.y > maxY) maxY = p.y;
      }
      return { minX, maxX, minY, maxY, width: maxX - minX, height: maxY - minY };
    }

    function segmentsIntersect(a, b, c, d) {
      const ccw = (p1, p2, p3) => (p3.y - p1.y) * (p2.x - p1.x) - (p2.y - p1.y) * (p3.x - p1.x);
      const d1 = ccw(a, b, c);
      const d2 = ccw(a, b, d);
      const d3 = ccw(c, d, a);
      const d4 = ccw(c, d, b);
      if (((d1 > 1e-6 && d2 < -1e-6) || (d1 < -1e-6 && d2 > 1e-6)) &&
          ((d3 > 1e-6 && d4 < -1e-6) || (d3 < -1e-6 && d4 > 1e-6))) {
        return true;
      }
      return false;
    }

    function polygonSelfIntersects(poly) {
      const n = poly.length;
      if (n < 4) return false;
      for (let i = 0; i < n; i++) {
        const a = poly[i], b = poly[(i + 1) % n];
        for (let j = i + 2; j < n; j++) {
          if (i === 0 && j === n - 1) continue;
          const c = poly[j], d = poly[(j + 1) % n];
          if (segmentsIntersect(a, b, c, d)) return true;
        }
      }
      return false;
    }

    function simplifyClosedPolygon(pts, distTol = 0.65) {
      if (pts.length <= 4) return pts.slice();
      let cur = pts.slice();
      let changed = true;
      let guard = 0;
      while (changed && cur.length > 3 && guard < 12) {
        changed = false;
        guard++;
        const next = [];
        const n = cur.length;
        for (let i = 0; i < n; i++) {
          const prev = cur[(i - 1 + n) % n];
          const p = cur[i];
          const nxt = cur[(i + 1) % n];
          const d = pointToSegmentDist(p, prev, nxt);
          if (d < distTol && (cur.length - (i - next.length)) > 3) {
            changed = true;
          } else {
            next.push(p);
          }
        }
        cur = next;
      }
      return cur.length >= 3 ? cur : pts.slice();
    }

    function isConvexCCW(pts, tol = -1e-2) {
      const n = pts.length;
      if (n < 3) return false;
      for (let i = 0; i < n; i++) {
        const p0 = pts[i];
        const p1 = pts[(i + 1) % n];
        const p2 = pts[(i + 2) % n];
        const cross = (p1.x - p0.x) * (p2.y - p1.y) - (p1.y - p0.y) * (p2.x - p1.x);
        const scale = Math.hypot(p1.x - p0.x, p1.y - p0.y) * Math.hypot(p2.x - p1.x, p2.y - p1.y);
        if (scale > 1e-6 && cross / scale < tol) {
          return false;
        }
      }
      return true;
    }

    /* Clip polygon by half-plane: dot(p, normal) >= offset */
    function clipPolygonByHalfPlane(poly, nx, ny, offset) {
      if (!poly || poly.length < 3) return [];
      const out = [];
      const evalPt = (p) => p.x * nx + p.y * ny - offset;
      for (let i = 0; i < poly.length; i++) {
        const a = poly[i];
        const b = poly[(i + 1) % poly.length];
        const da = evalPt(a);
        const db = evalPt(b);
        const aIn = da >= -1e-6;
        const bIn = db >= -1e-6;
        if (aIn && bIn) {
          out.push(b);
        } else if (aIn && !bIn) {
          const t = da / (da - db);
          out.push({ x: a.x + t * (b.x - a.x), y: a.y + t * (b.y - a.y) });
        } else if (!aIn && bIn) {
          const t = da / (da - db);
          out.push({ x: a.x + t * (b.x - a.x), y: a.y + t * (b.y - a.y) });
          out.push(b);
        }
      }
      return cleanRing(out, 0.05);
    }

    function uniformInsetPolygon(poly, insetFt) {
      const n = poly.length;
      if (n < 3 || insetFt <= 0) return null;
      const lines = [];
      for (let i = 0; i < n; i++) {
        const a = poly[i];
        const b = poly[(i + 1) % n];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const len = Math.hypot(dx, dy);
        if (len < 1e-4) continue;
        // Inward normal for CCW polygon
        const nx = -dy / len;
        const ny = dx / len;
        const p = { x: a.x + nx * insetFt, y: a.y + ny * insetFt };
        lines.push({ p, dir: { x: dx / len, y: dy / len }, n: { x: nx, y: ny } });
      }
      if (lines.length < 3) return null;
      const out = [];
      for (let i = 0; i < lines.length; i++) {
        const l1 = lines[(i - 1 + lines.length) % lines.length];
        const l2 = lines[i];
        const denom = l1.dir.x * l2.dir.y - l1.dir.y * l2.dir.x;
        if (Math.abs(denom) < 1e-3) {
          out.push(l2.p);
        } else {
          const rx = l2.p.x - l1.p.x;
          const ry = l2.p.y - l1.p.y;
          const t = (rx * l2.dir.y - ry * l2.dir.x) / denom;
          let ix = l1.p.x + t * l1.dir.x;
          let iy = l1.p.y + t * l1.dir.y;
          const origV = poly[i % poly.length];
          const dist = Math.hypot(ix - origV.x, iy - origV.y);
          const maxMiter = insetFt * 2.5;
          if (dist > maxMiter) {
            const scale = maxMiter / dist;
            ix = origV.x + (ix - origV.x) * scale;
            iy = origV.y + (iy - origV.y) * scale;
          }
          out.push({ x: ix, y: iy });
        }
      }
      const cleaned = cleanRing(out, 0.1);
      if (cleaned.length < 3) return null;
      if (ringSignedArea(cleaned) < 50) return null;
      if (polygonSelfIntersects(cleaned)) return null;
      for (const v of cleaned) {
        if (!pointInPolygon(v, poly)) return null;
      }
      return cleaned;
    }

    function fractionInside(polyA, polyB) {
      const bb = getBounds(polyA);
      let total = 0;
      let inside = 0;
      const steps = 6;
      for (let ix = 0; ix < steps; ix++) {
        for (let iy = 0; iy < steps; iy++) {
          const pt = {
            x: bb.minX + ((ix + 0.5) / steps) * bb.width,
            y: bb.minY + ((iy + 0.5) / steps) * bb.height
          };
          if (pointInPolygon(pt, polyA)) {
            total++;
            if (pointInPolygon(pt, polyB)) inside++;
          }
        }
      }
      if (total === 0) {
        const c = polygonCentroid(polyA);
        return pointInPolygon(c, polyB) ? 1 : 0;
      }
      return inside / total;
    }

    function polyToPolyMinDist(polyA, polyB) {
      let minD = Infinity;
      for (const p of polyA) {
        const d = pointToPolygonDist(p, polyB);
        if (d < minD) minD = d;
        if (minD === 0) return 0;
      }
      for (const p of polyB) {
        const d = pointToPolygonDist(p, polyA);
        if (d < minD) minD = d;
        if (minD === 0) return 0;
      }
      return minD;
    }

    function compassFromVector(dx, dy) {
      if (Math.hypot(dx, dy) < 1e-6) return 'Level';
      // +y is North, +x is East -> bearing clockwise from North
      let deg = (Math.atan2(dx, dy) * 180) / Math.PI;
      if (deg < 0) deg += 360;
      const dirs = ['North', 'Northeast', 'East', 'Southeast', 'South', 'Southwest', 'West', 'Northwest'];
      return dirs[Math.round(deg / 45) % 8];
    }

    /* =========================================================================
       STAGE 1: ADDRESS GEOCODING
       ========================================================================= */
    async function geocodeAddress(rawAddress) {
      const sources = [];
      const t0 = performance.now();
      try {
        const url = `${ENDPOINTS.esriGeocode}?f=json&outSR=4326&maxLocations=1&outFields=*&singleLine=${encodeURIComponent(rawAddress)}`;
        const data = await fetchJson(url, {}, 12000, 'Esri World Geocoder');
        const cand = data?.candidates?.[0];
        if (cand && cand.location && Number.isFinite(cand.location.x) && Number.isFinite(cand.location.y)) {
          const a = cand.attributes || {};
          sources.push({ name: 'Esri World Geocoder', status: 'Loaded', ms: Math.round(performance.now() - t0), note: `Match score ${Math.round(cand.score || 0)}` });
          return {
            lat: cand.location.y,
            lon: cand.location.x,
            matchedAddress: cand.address || a.Match_addr || rawAddress,
            streetNum: a.AddNum || (rawAddress.match(/^\s*(\d+)/)?.[1] || ''),
            city: a.City || '',
            county: a.Subregion || '',
            state: a.RegionAbbr || a.Region || '',
            postal: a.Postal || '',
            source: 'Esri World Geocoder',
            sources
          };
        }
        sources.push({ name: 'Esri World Geocoder', status: 'Unavailable', ms: Math.round(performance.now() - t0), note: 'No matching address candidate found.' });
      } catch (err) {
        sources.push({ name: 'Esri World Geocoder', status: 'Unavailable', ms: Math.round(performance.now() - t0), note: err.message });
      }

      // Fallback: US Census Bureau JSONP
      const t1 = performance.now();
      try {
        const cUrl = `${ENDPOINTS.censusGeocode}?benchmark=Public_AR_Current&vintage=Current_Current&format=jsonp&address=${encodeURIComponent(rawAddress)}`;
        const data = await fetchJsonp(cUrl, 12000, 'US Census Geocoder');
        const match = data?.result?.addressMatches?.[0];
        if (match && match.coordinates) {
          const comp = match.addressComponents || {};
          sources.push({ name: 'US Census Geocoder', status: 'Fallback used', ms: Math.round(performance.now() - t1), note: 'Matched via JSONP fallback' });
          return {
            lat: Number(match.coordinates.y),
            lon: Number(match.coordinates.x),
            matchedAddress: match.matchedAddress || rawAddress,
            streetNum: comp.fromAddress || (rawAddress.match(/^\s*(\d+)/)?.[1] || ''),
            city: comp.city || '',
            county: '',
            state: comp.state || '',
            postal: comp.zip || '',
            source: 'US Census Geocoder',
            sources
          };
        }
        sources.push({ name: 'US Census Geocoder', status: 'Unavailable', ms: Math.round(performance.now() - t1), note: 'No matching address returned.' });
      } catch (err) {
        sources.push({ name: 'US Census Geocoder', status: 'Unavailable', ms: Math.round(performance.now() - t1), note: err.message });
      }

      const err = new Error('We could not locate that street address. Check the spelling, include city and WA, and try again.');
      err.sources = sources;
      throw err;
    }

    /* =========================================================================
       STAGE 2: PARCEL LOOKUP
       ========================================================================= */
    function pickAttr(attrs, keys) {
      if (!attrs) return null;
      const map = {};
      for (const k of Object.keys(attrs)) map[k.toLowerCase()] = attrs[k];
      for (const k of keys) {
        const val = map[k.toLowerCase()];
        if (val !== undefined && val !== null && String(val).trim() !== '' && String(val).trim() !== '0') {
          return val;
        }
      }
      return null;
    }

    function pickNumericAttr(attrs, keys) {
      const val = pickAttr(attrs, keys);
      if (val === null) return null;
      const n = Number(val);
      return Number.isFinite(n) && n > 0 ? n : null;
    }

    async function discoverSnoCoParcelLayer() {
      if (state.cachedSnoCoParcelLayer !== null) return state.cachedSnoCoParcelLayer;
      const meta = await fetchJson(`${ENDPOINTS.snoCoPropertyBase}?f=json`, {}, 8000, 'Snohomish County Property MapServer');
      const layers = meta?.layers || [];
      const match =
        layers.find((l) => /parcel/i.test(l.name || '') && !l.subLayerIds) ||
        layers.find((l) => /parcel/i.test(l.name || ''));
      if (!match) throw new Error('No parcel layer listed on Snohomish County Property MapServer.');
      state.cachedSnoCoParcelLayer = match.id;
      return match.id;
    }

    async function queryParcelService(queryUrl, lon, lat, label, timeoutMs = 12000) {
      const baseParams = {
        f: 'json',
        inSR: '4326',
        outSR: '4326',
        returnGeometry: 'true',
        outFields: '*',
        spatialRel: 'esriSpatialRelIntersects'
      };
      // Try exact point-in-polygon first
      const ptParams = new URLSearchParams({
        ...baseParams,
        geometry: `${lon},${lat}`,
        geometryType: 'esriGeometryPoint'
      });
      let ptData = null;
      try {
        ptData = await fetchJson(`${queryUrl}?${ptParams}`, {}, timeoutMs, label);
      } catch (err) {
        ptData = null;
      }
      if (ptData?.features?.length > 0) {
        return { features: ptData.features, hitType: 'point' };
      }

      // Fallback: ~55 m search box around address point (handles street centerline geocodes)
      const dx = 55 / (111320 * Math.cos((lat * Math.PI) / 180));
      const dy = 55 / 110540;
      const envParams = new URLSearchParams({
        ...baseParams,
        geometry: `${(lon - dx).toFixed(6)},${(lat - dy).toFixed(6)},${(lon + dx).toFixed(6)},${(lat + dy).toFixed(6)}`,
        geometryType: 'esriGeometryEnvelope'
      });
      const envData = await fetchJson(`${queryUrl}?${envParams}`, {}, timeoutMs, label);
      return { features: envData?.features || [], hitType: 'nearby' };
    }

    function selectBestParcelFeature(features, lon, lat, streetNum) {
      if (!features || features.length === 0) return null;
      const proj = makeProjector(lon, lat);
      const addrPt = { x: 0, y: 0 };

      const scored = [];
      for (const f of features) {
        const ringsRaw = f?.geometry?.rings;
        if (!ringsRaw || ringsRaw.length === 0) continue;

        const projectedRings = ringsRaw
          .map((ring) => ensureCCW(ring.map(([x, y]) => proj.toFeet(x, y))))
          .filter((r) => r.length >= 3 && Math.abs(ringSignedArea(r)) > 20);

        if (projectedRings.length === 0) continue;

        // Separate exterior rings vs holes
        projectedRings.sort((a, b) => Math.abs(ringSignedArea(b)) - Math.abs(ringSignedArea(a)));
        const exteriors = [];
        const holesByExt = new Map();

        for (const r of projectedRings) {
          const testPt = r[0];
          const parentIdx = exteriors.findIndex((ext) => pointInPolygon(testPt, ext));
          if (parentIdx >= 0) {
            if (!holesByExt.has(parentIdx)) holesByExt.set(parentIdx, []);
            holesByExt.get(parentIdx).push(r);
          } else {
            exteriors.push(r);
          }
        }

        // Pick best exterior part for this feature
        let bestExtIdx = 0;
        let bestDist = Infinity;
        let contains = false;
        exteriors.forEach((ext, idx) => {
          const inExt = pointInPolygon(addrPt, ext);
          const d = inExt ? 0 : pointToPolygonDist(addrPt, ext);
          if (inExt && !contains) {
            contains = true;
            bestDist = 0;
            bestExtIdx = idx;
          } else if (inExt === contains && d < bestDist) {
            bestDist = d;
            bestExtIdx = idx;
          }
        });

        const outer = exteriors[bestExtIdx];
        const holes = holesByExt.get(bestExtIdx) || [];
        let area = Math.abs(ringSignedArea(outer));
        for (const h of holes) area -= Math.abs(ringSignedArea(h));

        const attrs = f.attributes || {};
        const situs = String(pickAttr(attrs, ['ADDR_FULL', 'SITUSLINE1', 'SITUSADDR', 'SITUS_ADDR', 'SITE_ADDR', 'Site_Address', 'ADDRESS', 'PROP_ADDR', 'FULL_ADDR']) || '');
        const numMatch = streetNum && situs && new RegExp(`^\\s*${streetNum}\\b`).test(situs);

        scored.push({
          feature: f,
          attrs,
          outerRingsLonLat: ringsRaw,
          contains,
          distFt: bestDist,
          areaSqFt: Math.max(area, 1),
          numMatch
        });
      }

      if (scored.length === 0) return null;

      // Prefer exact containing parcel (smallest containing if nested), then address-number match if close, then nearest
      const containing = scored.filter((s) => s.contains);
      if (containing.length > 0) {
        containing.sort((a, b) => a.areaSqFt - b.areaSqFt);
        return containing[0];
      }

      const closeMatches = scored.filter((s) => s.numMatch && s.distFt <= 130);
      if (closeMatches.length > 0) {
        closeMatches.sort((a, b) => a.distFt - b.distFt);
        return closeMatches[0];
      }

      scored.sort((a, b) => a.distFt - b.distFt);
      return scored[0];
    }

    function extractParcelMeta(attrs, sourceName) {
      if (!attrs) return {};
      const major = pickAttr(attrs, ['MAJOR']);
      const minor = pickAttr(attrs, ['MINOR']);
      const pinCombined = (major && minor) ? `${String(major).padStart(6, '0')}${String(minor).padStart(4, '0')}` : null;
      const parcelId = pickAttr(attrs, ['PIN', 'PARCEL_ID', 'Parcel_ID', 'ORIG_PARCEL_ID', 'PARCEL_NUM', 'APN', 'TAXPARCELN', 'POLY_ID', 'PROP_ID', 'ParcelNumber']) || pinCombined;
      const situs = pickAttr(attrs, ['ADDR_FULL', 'SITUSLINE1', 'SITUSADDR', 'SITUS_ADDR', 'SITE_ADDR', 'Site_Address', 'PROP_ADDR', 'ADDRESS', 'FULL_ADDR']);
      const city = pickAttr(attrs, ['CTYNAME', 'SITUSCITY', 'CITY', 'CITYNAME', 'Site_City', 'JURISDICT', 'MUNICIPALI', 'POSTALCTYNAME']);
      const landUse = pickAttr(attrs, ['PREUSE_DESC', 'PRESENTUSE', 'LANDUSE_DESC', 'LANDUSE', 'USE_DESC', 'DOR_DESC', 'PROP_TYPE', 'PROPTYPE', 'STATELANDUSE', 'USECODE', 'PROPERTY_USE']);
      const kcaZoning = pickAttr(attrs, ['KCA_ZONING', 'COUNTY_ZONING', 'ASSESSOR_ZONE']);
      const livingSqFt = pickNumericAttr(attrs, ['SQFT_TOT_LIVING', 'SqFtTotLiving', 'LIVING_SQFT', 'LIVING_ARE', 'FIN_SQFT', 'RES_SQFT', 'TOT_LIVING', 'BLDG_SQFT']);
      const stories = pickNumericAttr(attrs, ['STORIES', 'NUM_STORIES', 'STORY_CNT', 'STORIES_CNT', 'NBR_STORIES']);
      const beds = pickNumericAttr(attrs, ['BEDROOMS', 'BEDS', 'NBR_BEDROOMS', 'BEDS_CNT', 'BEDROOM_CNT', 'NOOFBEDROOMS', 'NoOfBedrooms', 'BEDROOMS_CNT', 'NBRBEDRM']);
      const baths = pickNumericAttr(attrs, ['BATHS', 'BATHROOMS', 'BATH_COUNT', 'BATH_FULL', 'FULL_BATHS', 'BATHFULLCOUNT', 'BathFullCount', 'NBR_BATHS', 'BATHS_CNT']);
      const yearBuilt = pickNumericAttr(attrs, ['YR_BUILT', 'YEAR_BUILT', 'YRBUILT', 'EFF_YR']);
      let assessorLotSqFt = pickNumericAttr(attrs, ['LOTSQFT', 'SQFTLOT', 'LOT_SQFT', 'GIS_SQFT']);
      const assessorAcres = pickNumericAttr(attrs, ['ACRES', 'GIS_ACRES', 'LEGAL_ACRE', 'LOT_ACRES']);
      if (!assessorLotSqFt && assessorAcres && assessorAcres < 5000) {
        assessorLotSqFt = Math.round(assessorAcres * SQFT_PER_ACRE);
      }
      return {
        sourceName,
        parcelId: parcelId ? String(parcelId).trim() : null,
        situs: situs ? String(situs).trim() : null,
        city: city ? String(city).trim() : null,
        landUse: landUse ? String(landUse).trim() : null,
        livingSqFt,
        stories,
        beds,
        baths,
        yearBuilt,
        assessorLotSqFt,
        kcaZoning: kcaZoning ? String(kcaZoning).trim() : null
      };
    }

    async function fetchParcel(geo) {
      const { lon, lat, streetNum, county, city } = geo;
      const sources = [];
      const inKing = (lat >= 47.08 && lat <= 47.785 && lon >= -122.55 && lon <= -121.05) || /king/i.test(county);
      const inSnoCo = (lat >= 47.765 && lat <= 48.32 && lon >= -122.45 && lon <= -121.00) || /snohomish/i.test(county) || /edmonds|woodway|lynnwood|mountlake/i.test(city);

      const tasks = [];

      // WA Statewide Current Parcels
      tasks.push((async () => {
        const t0 = performance.now();
        try {
          const res = await queryParcelService(ENDPOINTS.waParcels, lon, lat, 'WA Current Parcels', 12000);
          const best = selectBestParcelFeature(res.features, lon, lat, streetNum);
          sources.push({
            name: 'WA Current Parcels',
            status: best ? 'Loaded' : 'Unavailable',
            ms: Math.round(performance.now() - t0),
            note: best ? (best.contains ? 'Point inside parcel' : `Nearest parcel (${Math.round(best.distFt)} ft from point)`) : 'No parcel found near point.'
          });
          return best ? { key: 'wa', best, meta: extractParcelMeta(best.attrs, 'WA Current Parcels') } : null;
        } catch (err) {
          sources.push({ name: 'WA Current Parcels', status: 'Unavailable', ms: Math.round(performance.now() - t0), note: err.message });
          return null;
        }
      })());

      if (inKing) {
        tasks.push((async () => {
          const t0 = performance.now();
          try {
            const res = await queryParcelService(ENDPOINTS.kingParcels, lon, lat, 'King County PropertyInfo', 12000);
            const best = selectBestParcelFeature(res.features, lon, lat, streetNum);
            sources.push({
              name: 'King County PropertyInfo',
              status: best ? 'Loaded' : 'Unavailable',
              ms: Math.round(performance.now() - t0),
              note: best ? (best.contains ? 'Point inside parcel' : `Nearest parcel (${Math.round(best.distFt)} ft from point)`) : 'No King County parcel at point.'
            });
            return best ? { key: 'king', best, meta: extractParcelMeta(best.attrs, 'King County PropertyInfo') } : null;
          } catch (err) {
            sources.push({ name: 'King County PropertyInfo', status: 'Unavailable', ms: Math.round(performance.now() - t0), note: err.message });
            return null;
          }
        })());
      }

      if (inSnoCo) {
        tasks.push((async () => {
          const t0 = performance.now();
          try {
            let res;
            try {
              res = await queryParcelService(ENDPOINTS.snoCoParcels, lon, lat, 'Snohomish County Parcels', 12000);
            } catch (firstErr) {
              const layerId = await discoverSnoCoParcelLayer();
              const url = `${ENDPOINTS.snoCoPropertyBase}/${layerId}/query`;
              res = await queryParcelService(url, lon, lat, 'Snohomish County Parcels', 12000);
            }
            const best = selectBestParcelFeature(res.features, lon, lat, streetNum);
            sources.push({
              name: 'Snohomish County Parcels',
              status: best ? 'Loaded' : 'Unavailable',
              ms: Math.round(performance.now() - t0),
              note: best ? (best.contains ? 'Point inside parcel' : `Nearest parcel (${Math.round(best.distFt)} ft from point)`) : 'No Snohomish County parcel at point.'
            });
            return best ? { key: 'snoco', best, meta: extractParcelMeta(best.attrs, 'Snohomish County Parcels') } : null;
          } catch (err) {
            sources.push({ name: 'Snohomish County Parcels', status: 'Unavailable', ms: Math.round(performance.now() - t0), note: err.message });
            return null;
          }
        })());
      }

      const settled = (await Promise.all(tasks)).filter(Boolean);
      if (settled.length === 0) {
        return { found: false, sources };
      }

      // Prefer county parcel geometry if exact match, else WA parcels, and merge attributes from all
      const primary =
        settled.find((s) => s.key !== 'wa' && s.best.contains) ||
        settled.find((s) => s.key === 'wa' && s.best.contains) ||
        settled.sort((a, b) => a.best.distFt - b.best.distFt)[0];

      // Merge richer assessor fields across responses
      const mergedMeta = { ...primary.meta };
      for (const s of settled) {
        for (const k of ['parcelId', 'situs', 'city', 'landUse', 'livingSqFt', 'stories', 'beds', 'baths', 'yearBuilt', 'assessorLotSqFt', 'kcaZoning']) {
          if (!mergedMeta[k] && s.meta[k]) mergedMeta[k] = s.meta[k];
        }
      }

      // Build canonical parcel geometry centered at parcel centroid
      const rawRings = primary.best.outerRingsLonLat;
      const tempProj = makeProjector(lon, lat);
      const tempRings = rawRings
        .map((r) => ensureCCW(r.map(([x, y]) => tempProj.toFeet(x, y))))
        .filter((r) => r.length >= 3);
      tempRings.sort((a, b) => Math.abs(ringSignedArea(b)) - Math.abs(ringSignedArea(a)));

      // Pick the exterior ring containing or nearest to address point
      const exteriorsTemp = [];
      const holesTemp = [];
      for (const r of tempRings) {
        if (exteriorsTemp.some((ext) => pointInPolygon(r[0], ext))) {
          holesTemp.push(r);
        } else {
          exteriorsTemp.push(r);
        }
      }
      let chosenIdx = 0;
      let minDist = Infinity;
      exteriorsTemp.forEach((ext, i) => {
        const d = pointToPolygonDist({ x: 0, y: 0 }, ext);
        if (d < minDist) {
          minDist = d;
          chosenIdx = i;
        }
      });
      const chosenTemp = exteriorsTemp[chosenIdx];
      const centroidTemp = polygonCentroid(chosenTemp);
      const centroidLL = tempProj.toLonLat(centroidTemp.x, centroidTemp.y);

      // Final projector centered at parcel centroid
      const projector = makeProjector(centroidLL.lon, centroidLL.lat);
      const projectedAll = rawRings
        .map((r) => ensureCCW(r.map(([x, y]) => projector.toFeet(x, y))))
        .filter((r) => r.length >= 3);
      projectedAll.sort((a, b) => Math.abs(ringSignedArea(b)) - Math.abs(ringSignedArea(a)));

      const exts = [];
      const holes = [];
      for (const r of projectedAll) {
        if (exts.some((e) => pointInPolygon(r[0], e))) holes.push(r);
        else exts.push(r);
      }

      const addrPtLocal = projector.toFeet(lon, lat);
      let finalOuter = exts[0];
      let dBest = Infinity;
      for (const e of exts) {
        const d = pointToPolygonDist(addrPtLocal, e);
        if (d < dBest) {
          dBest = d;
          finalOuter = e;
        }
      }
      const innerHoles = holes.filter((h) => pointInPolygon(h[0], finalOuter));

      let areaSqFt = Math.abs(ringSignedArea(finalOuter));
      for (const h of innerHoles) areaSqFt -= Math.abs(ringSignedArea(h));

      const interiorLocal = polygonInteriorPoint(finalOuter);
      const interiorLL = projector.toLonLat(interiorLocal.x, interiorLocal.y);

      const bbLocal = getBounds(finalOuter);
      const swLL = projector.toLonLat(bbLocal.minX, bbLocal.minY);
      const neLL = projector.toLonLat(bbLocal.maxX, bbLocal.maxY);

      return {
        found: true,
        sourceName: primary.meta.sourceName,
        containsAddressPoint: primary.best.contains,
        distanceFromAddressFt: primary.best.distFt,
        projector,
        polygon: finalOuter,
        holes: innerHoles,
        addressPointLocal: addrPtLocal,
        interiorLocal,
        interiorLL,
        bboxLonLat: { minLon: swLL.lon, minLat: swLL.lat, maxLon: neLL.lon, maxLat: neLL.lat },
        bboxLocal: bbLocal,
        areaSqFt,
        acres: areaSqFt / SQFT_PER_ACRE,
        overTwoAcres: areaSqFt > 2 * SQFT_PER_ACRE,
        overOnePointFiveAcres: areaSqFt > 1.5 * SQFT_PER_ACRE,
        meta: mergedMeta,
        sources
      };
    }

    /* =========================================================================
       STAGE 3: ZONING LOOKUP & CODED STANDARDS TABLE
       ========================================================================= */
    async function queryZonePoint(url, lon, lat, label, timeoutMs = 10000) {
      const params = new URLSearchParams({
        f: 'json',
        geometry: `${lon},${lat}`,
        geometryType: 'esriGeometryPoint',
        inSR: '4326',
        spatialRel: 'esriSpatialRelIntersects',
        returnGeometry: 'false',
        outFields: '*',
        outSR: '4326'
      });
      const data = await fetchJson(`${url}?${params}`, {}, timeoutMs, label);
      return data?.features?.[0]?.attributes || null;
    }

    async function querySnoCoZoningWithFallback(lon, lat) {
      if (state.cachedSnoCoZoneUrl) {
        return await queryZonePoint(state.cachedSnoCoZoneUrl, lon, lat, 'Snohomish County Zoning', 16000);
      }
      try {
        const res = await queryZonePoint(ENDPOINTS.zoneSnoCo, lon, lat, 'Snohomish County Zoning', 16000);
        state.cachedSnoCoZoneUrl = ENDPOINTS.zoneSnoCo;
        return res;
      } catch {
        // Discover alternate layer list on SnoCo Planning zoning service
        const candidates = [
          `${ENDPOINTS.zoneSnoCoBase}/FeatureServer?f=json`,
          `${ENDPOINTS.zoneSnoCoBase}/MapServer?f=json`
        ];
        for (const metaUrl of candidates) {
          try {
            const meta = await fetchJson(metaUrl, {}, 7000, 'Snohomish County Zoning directory');
            const layer = (meta?.layers || []).find((l) => /zon/i.test(l.name || '')) || (meta?.layers || [])[0];
            if (layer) {
              const base = metaUrl.replace(/\?f=json$/, '');
              const qUrl = `${base}/${layer.id}/query`;
              const res = await queryZonePoint(qUrl, lon, lat, 'Snohomish County Zoning', 10000);
              state.cachedSnoCoZoneUrl = qUrl;
              return res;
            }
          } catch {
            // continue trying
          }
        }
        throw new Error('Snohomish County zoning service did not respond.');
      }
    }

    function normalizeZoneCode(raw) {
      return String(raw || '').trim().replace(/\s+/g, ' ');
    }

    function detectNonHouseZone(zoneCode, classDesc) {
      const z = normalizeZoneCode(zoneCode).toUpperCase();
      const d = String(classDesc || '').toLowerCase();

      if (/commercial|industrial|manufacturing|public|civic|institutional|park|open space|downtown|mixed|multi-?family|lowrise|midrise|highrise|business|town center|neighborhood commercial|office|warehouse|waterfront/i.test(d)) {
        return true;
      }
      if (!z) return false;
      // Known detached-house codes are safe
      if (/^(LDR-[SML]|NR[123]?|SF\s?\d+|SR\s*R-?14\.?5|R-?14\.?5|R-?(4|6|8|12)|RS[\s-]?\d+|RS)$/i.test(z)) {
        return false;
      }
      // Common commercial / civic / industrial / multifamily / mixed-use prefixes
      if (/^(C|C[1-9]|CB|CG|CN|CR|CC|CW|NC|NC[1-9]|BD|BD\d*|BN|BC|TC|TC-?\d*|DT|DMC|DOC|DRC|SM|MB|NB|MU|MUR|MX|I|IG|IB|IC|LI|HI|M[12]?|BP|P|PF|PR|OS|INST|MIO|CIV|GOV|PUB|REC|PARK|MR|HR|RM|LR[123]?|R-?(18|24|48)|HDR|MDR|MF|AP|W)\b/i.test(z)) {
        return true;
      }
      return false;
    }

    function isOrdinaryDetachedResidentialCode(code) {
      const z = normalizeZoneCode(code).toUpperCase();
      return /^(R-?(1|2|3|4|6|8|12)|RS([\s-]?(4|7|8|4800|7200|8400|9600))?|SF|LDR|NR[123]?|RES[\s-]?LOW)$/i.test(z);
    }

    function evaluateZoneStandards(zoneInfo, parcelAreaSqFt) {
      const code = normalizeZoneCode(zoneInfo.code);
      const upper = code.toUpperCase();
      const juris = zoneInfo.jurisdiction || '';
      // Snohomish County MR / LDMR are residential zones where detached houses stand today; show the zone
      // and ask to confirm standards instead of warning that the lot may not be a house.
      const snoResidentialMulti = /Snohomish County Zoning/i.test(zoneInfo.sourceName || '') && /^(MR|LDMR)$/i.test(upper);
      const isNonHouse = snoResidentialMulti ? false : detectNonHouseZone(code, zoneInfo.classDesc);

      // 1. Edmonds LDR-S and LDR-M (ECDC 16.20 / 16.30)
      if (/edmonds/i.test(juris) || /^LDR[\s-]?[SML]$/i.test(upper)) {
        if (/^LDR[\s-]?S$/i.test(upper)) {
          return {
            coded: true,
            isPlaceholder: false,
            isNonHouse: false,
            zoneLabel: code,
            sourceLabel: 'Edmonds Community Development Code 16.20 / 16.30',
            setbacks: { front: 20, side: 5, rear: 15, streetSideNote: null },
            heightFt: 25,
            heightNote: null,
            coveragePct: 35,
            far: null,
            farText: 'No floor area ratio in this zone',
            minLotSqFt: null,
            notes: []
          };
        }
        if (/^LDR[\s-]?L$/i.test(upper)) {
          return {
            coded: true,
            isPlaceholder: false,
            isNonHouse: false,
            zoneLabel: code,
            sourceLabel: 'Edmonds Community Development Code 16.20.030',
            setbacks: { front: 25, side: 10, rear: 25, streetSideNote: null },
            heightFt: 25,
            heightNote: null,
            coveragePct: 35,
            far: null,
            farText: 'No floor area ratio in this zone',
            minLotSqFt: 12000,
            notes: []
          };
        }
        if (/^LDR[\s-]?M$/i.test(upper)) {
          return {
            coded: true,
            isPlaceholder: false,
            isNonHouse: false,
            zoneLabel: code,
            sourceLabel: 'Edmonds Community Development Code 16.20 / 16.30',
            setbacks: { front: 25, side: 7.5, rear: 15, streetSideNote: null },
            heightFt: 25,
            heightNote: null,
            coveragePct: 35,
            far: null,
            farText: 'No floor area ratio in this zone',
            minLotSqFt: null,
            notes: []
          };
        }
      }

      // 2. Seattle Neighborhood Residential (NR)
      if (/seattle/i.test(juris) && (/^NR[123]?\b/i.test(upper) || /neighborhood residential/i.test(zoneInfo.classDesc || ''))) {
        return {
          coded: true,
          isPlaceholder: false,
          isNonHouse: false,
          zoneLabel: code,
          sourceLabel: 'City of Seattle Neighborhood Residential standards',
          setbacks: { front: 15, side: 5, rear: 15, streetSideNote: '15 ft street side setback on a corner lot' },
          heightFt: 32,
          heightNote: 'Plus 5 ft for a pitched roof at 4:12 or steeper',
          coveragePct: 50,
          far: 0.6,
          farText: '0.6 times lot area',
          minLotSqFt: null,
          notes: ['Corner lots carry a 15 ft street side setback.']
        };
      }

      // 3. Seattle Lowrise (LR) zones
      if (/seattle/i.test(juris) && /^LR[123]\b/i.test(upper)) {
        const mhaMatch = code.match(/\((M\d?)\)/i) || code.match(/\b(M\d?)\b/i);
        const mhaSuffix = mhaMatch ? mhaMatch[1].toUpperCase() : null;
        return {
          coded: false,
          isSeattleLR: true,
          mhaSuffix,
          isPlaceholder: false,
          isNonHouse: true,
          zoneLabel: code,
          sourceLabel: 'City of Seattle Zoning GIS (Lowrise)',
          setbacks: null,
          heightFt: null,
          heightNote: null,
          coveragePct: null,
          far: null,
          farText: 'Verify coverage and FAR with the City of Seattle',
          minLotSqFt: null,
          unrecognizedMsg: 'Verify coverage and FAR with the City of Seattle.',
          notes: mhaSuffix ? [`MHA suffix ${mhaSuffix} detected on this Lowrise zone.`] : []
        };
      }

      // 4. Woodway R-14.5 (Town Code 14.32.040)
      if (/woodway/i.test(juris) || /R[\s-]?14\.?5/i.test(upper)) {
        if (/R[\s-]?14\.?5/i.test(upper)) {
          const isLargeLot = Number.isFinite(parcelAreaSqFt) && parcelAreaSqFt >= SQFT_PER_ACRE;
          return {
            coded: true,
            isPlaceholder: false,
            isNonHouse: false,
            zoneLabel: code,
            sourceLabel: 'Town of Woodway Code 14.32.040',
            setbacks: {
              front: 30,
              side: isLargeLot ? 20 : 10,
              rear: 20,
              streetSideNote: null
            },
            heightFt: isLargeLot ? 30 : 25,
            heightNote: isLargeLot
              ? 'One-acre lot alternative applied (lots 43,560 sf or larger: 20 ft side, 30 ft height, 20% coverage)'
              : 'Lots 43,560 sf or larger have an alternative table (20 ft side, 30 ft height, 20% coverage)',
            coveragePct: isLargeLot ? 20 : 30,
            far: null,
            farText: 'No floor area ratio in this zone',
            minLotSqFt: 14520,
            notes: [isLargeLot ? 'One-acre alternative standards applied from Town Code 14.32.040.' : 'Minimum lot area is 14,520 sf under Town Code 14.32.040.']
          };
        }
      }

      // 5. Shoreline, Lynnwood, Mountlake Terrace ordinary detached-house residential zones (conservative placeholder)
      if (/shoreline|lynnwood|mountlake terrace/i.test(juris) && !isNonHouse && isOrdinaryDetachedResidentialCode(code)) {
        const notes = ['Typical residential figures used for this sketch, confirm with the city.'];
        if (zoneInfo.isDraft) {
          notes.unshift('Zone read from the City of Lynnwood draft future-zone map. Confirm the adopted zone with the City of Lynnwood.');
        }
        return {
          coded: true,
          isPlaceholder: true,
          isNonHouse: false,
          zoneLabel: code,
          sourceLabel: `${juris} zoning map (typical residential figures used for this sketch, confirm with the city)`,
          setbacks: { front: 15, side: 5, rear: 15, streetSideNote: null },
          heightFt: 35,
          heightNote: 'Typical residential figures used for this sketch, confirm with the city',
          coveragePct: 35,
          far: null,
          farText: 'No floor area ratio assumed, confirm with the city',
          minLotSqFt: null,
          notes
        };
      }

      // 6. Uncoded / non-residential / unrecognized zone
      return {
        coded: false,
        isPlaceholder: false,
        isNonHouse,
        zoneLabel: code || 'Not found',
        sourceLabel: zoneInfo.sourceName || 'Public zoning GIS',
        setbacks: null,
        heightFt: null,
        heightNote: null,
        coveragePct: null,
        far: null,
        farText: 'Confirm with the local planning department',
        minLotSqFt: null,
        unrecognizedMsg: code
          ? 'This zone is not yet in the standards table, confirm with the local planning department.'
          : 'No mapped zoning layer returned a zone at this location. Confirm with the local planning department.',
        notes: zoneInfo.isDraft ? ['Zone read from the City of Lynnwood draft future-zone map. Confirm the adopted zone with the City of Lynnwood.'] : []
      };
    }

    async function fetchZoning(geo, parcel) {
      const qPt = parcel?.found ? parcel.interiorLL : { lon: geo.lon, lat: geo.lat };
      const { lon, lat } = qPt;
      const cityHint = `${geo.city || ''} ${parcel?.meta?.city || ''}`.toLowerCase();
      const sources = [];

      const inKing = lat <= 47.785;
      const inSnoCo = lat >= 47.765;

      const checks = [];
      const runCheck = (id, priority, label, fn) => {
        checks.push((async () => {
          const t0 = performance.now();
          try {
            const attrs = await fn();
            const ms = Math.round(performance.now() - t0);
            if (attrs) {
              sources.push({ name: label, status: 'Loaded', ms, note: 'Matched zoning polygon' });
              return { id, priority, label, attrs };
            }
            sources.push({ name: label, status: 'No feature', ms, note: 'Outside this jurisdiction layer' });
            return null;
          } catch (err) {
            sources.push({ name: label, status: 'Unavailable', ms: Math.round(performance.now() - t0), note: err.message });
            return null;
          }
        })());
      };

      if (inKing && (lat <= 47.745 || /seattle/i.test(cityHint))) {
        runCheck('seattle', 1, 'City of Seattle Zoning', () => queryZonePoint(ENDPOINTS.zoneSeattle, lon, lat, 'City of Seattle Zoning'));
      }
      if (inSnoCo) {
        runCheck('edmonds', 2, 'City of Edmonds Zoning', () => queryZonePoint(ENDPOINTS.zoneEdmonds, lon, lat, 'City of Edmonds Zoning'));
        runCheck('woodway', 3, 'Town of Woodway Zoning', () => queryZonePoint(ENDPOINTS.zoneWoodway, lon, lat, 'Town of Woodway Zoning'));
        runCheck('mlt', 4, 'City of Mountlake Terrace Zoning', () => queryZonePoint(ENDPOINTS.zoneMlt, lon, lat, 'Mountlake Terrace Zoning'));
      }
      if (inKing) {
        runCheck('king', 5, 'King County Zoning', () => queryZonePoint(ENDPOINTS.zoneKing, lon, lat, 'King County Zoning'));
      }
      if (inSnoCo) {
        runCheck('snoco', 6, 'Snohomish County Zoning', () => querySnoCoZoningWithFallback(lon, lat));
        runCheck('lynnwood', 7, 'City of Lynnwood Future Zones (Draft)', () => queryZonePoint(ENDPOINTS.zoneLynnwoodDraft, lon, lat, 'Lynnwood Draft Future Zones'));
      }

      const hits = (await Promise.all(checks)).filter(Boolean);
      hits.sort((a, b) => a.priority - b.priority);

      let chosen = null;
      for (const h of hits) {
        const a = h.attrs;
        if (h.id === 'seattle') {
          const code = pickAttr(a, ['ZONING', 'ZONELUT']);
          if (code) {
            chosen = {
              code: String(code),
              zoneLut: pickAttr(a, ['ZONELUT']),
              classDesc: pickAttr(a, ['CLASS_DESC', 'CATEGORY_DESC', 'ZONING_DESC']),
              jurisdiction: 'Seattle',
              sourceName: h.label,
              isDraft: false
            };
            break;
          }
        } else if (h.id === 'edmonds') {
          const code = pickAttr(a, ['ZONING', 'ZONE', 'ZONE_CODE']);
          if (code) {
            chosen = {
              code: String(code),
              classDesc: pickAttr(a, ['DESCRIPTION', 'ZONE_DESC', 'DESCRIPT']),
              jurisdiction: 'Edmonds',
              sourceName: h.label,
              isDraft: false
            };
            break;
          }
        } else if (h.id === 'woodway') {
          const code = pickAttr(a, ['ZONE_LABEL', 'ZONING', 'ZONE']);
          if (code) {
            chosen = {
              code: String(code),
              classDesc: pickAttr(a, ['ZONE_DESC', 'DESCRIPTION']),
              jurisdiction: 'Woodway',
              sourceName: h.label,
              isDraft: false
            };
            break;
          }
        } else if (h.id === 'mlt') {
          const code = pickAttr(a, ['Zoning', 'ZONING', 'ZONE']);
          if (code) {
            chosen = {
              code: String(code),
              classDesc: pickAttr(a, ['Description', 'ZONE_DESC', 'LABEL']),
              jurisdiction: 'Mountlake Terrace',
              sourceName: h.label,
              isDraft: false
            };
            break;
          }
        } else if (h.id === 'king') {
          const code = pickAttr(a, ['CURRZONE', 'ZONING', 'ZONE']);
          if (code) {
            const rawJuris = pickAttr(a, ['JURIS', 'CITY', 'JURISDICTION']) || geo.city || parcel?.meta?.city || 'King County';
            let jurisName = String(rawJuris).trim();
            if (/^SH$/i.test(jurisName) || /shoreline/i.test(cityHint)) jurisName = 'Shoreline';
            else if (/^SE$/i.test(jurisName) || /seattle/i.test(cityHint)) jurisName = 'Seattle';
            else if (/^KC$/i.test(jurisName)) jurisName = 'Unincorporated King County';
            chosen = {
              code: String(code),
              classDesc: pickAttr(a, ['ZONEDESC', 'ZONE_DESC', 'DESCRIPTION', 'CATEGORY']),
              jurisdiction: jurisName,
              sourceName: h.label,
              isDraft: false
            };
            break;
          }
        } else if (h.id === 'snoco') {
          const code = pickAttr(a, ['ZONING', 'ZONE', 'ABBREV', 'ZONE_CODE', 'ZONING_CODE']);
          if (code && !/^(CITY|INCORP|MUNICIPAL|WATER|ROW)$/i.test(String(code).trim())) {
            chosen = {
              code: String(code),
              classDesc: pickAttr(a, ['LABEL', 'DESCRIPTION', 'ZONE_DESC']),
              jurisdiction: geo.city || 'Snohomish County',
              sourceName: h.label,
              isDraft: false
            };
            break;
          }
        } else if (h.id === 'lynnwood') {
          const code = pickAttr(a, ['Future_Zon', 'FUTURE_ZON', 'ZONING', 'ZONE']);
          if (code) {
            chosen = {
              code: String(code),
              classDesc: pickAttr(a, ['Description', 'DESC', 'LABEL']),
              jurisdiction: 'Lynnwood',
              sourceName: 'City of Lynnwood Future Zones (Draft Map)',
              isDraft: true
            };
            break;
          }
        }
      }

      if (!chosen || !chosen.code) {
        const kca = parcel?.meta?.kcaZoning;
        if (kca) {
          chosen = {
            code: String(kca),
            classDesc: parcel?.meta?.landUse || '',
            jurisdiction: parcel?.meta?.city || geo.city || 'King County',
            sourceName: 'King County Assessor zoning field',
            isDraft: false
          };
          sources.push({
            name: 'King County Assessor zoning field',
            status: 'Loaded',
            ms: 0,
            note: `Used KCA_ZONING ${kca} after city zoning layers did not return a code.`
          });
        }
      }
      if (!chosen) {
        chosen = {
          code: '',
          classDesc: '',
          jurisdiction: geo.city || parcel?.meta?.city || 'Unknown jurisdiction',
          sourceName: 'No matching zoning layer',
          isDraft: false
        };
      }

      const standards = evaluateZoneStandards(chosen, parcel?.areaSqFt || null);
      return { ...chosen, standards, sources };
    }

    /* =========================================================================
       STAGE 4: BUILDING FOOTPRINTS (STRICT PRIORITY ORDER)
       ========================================================================= */
    function filterFootprintsOnLot(rawPolysLonLat, parcel, geo) {
      const proj = parcel?.found ? parcel.projector : makeProjector(geo.lon, geo.lat);
      const addrPt = parcel?.found ? parcel.addressPointLocal : { x: 0, y: 0 };

      const candidates = [];
      for (const item of rawPolysLonLat) {
        const ring = ensureCCW(item.ring.map(([x, y]) => proj.toFeet(x, y)));
        if (ring.length < 3) continue;
        const areaSqFt = Math.abs(ringSignedArea(ring));
        if (areaSqFt < 60) continue;

        let onLot = false;
        if (parcel?.found) {
          const c = polygonCentroid(ring);
          const frac = fractionInside(ring, parcel.polygon);
          onLot = pointInPolygon(c, parcel.polygon) || frac >= 0.4;
        } else {
          const d = pointToPolygonDist(addrPt, ring);
          onLot = d <= 60;
        }

        if (onLot) {
          const distToAddr = pointToPolygonDist(addrPt, ring);
          candidates.push({
            polygon: ring,
            areaSqFt,
            distToAddrFt: distToAddr,
            containsAddr: distToAddr === 0,
            attrs: item.attrs || {}
          });
        }
      }

      if (candidates.length === 0) return null;

      // Pick primary building: containing address point first, else nearest substantial structure (>300 sf), else largest
      candidates.sort((a, b) => {
        if (a.containsAddr !== b.containsAddr) return a.containsAddr ? -1 : 1;
        const aBig = a.areaSqFt >= 300;
        const bBig = b.areaSqFt >= 300;
        if (aBig !== bBig) return aBig ? -1 : 1;
        if (Math.abs(a.distToAddrFt - b.distToAddrFt) > 15) return a.distToAddrFt - b.distToAddrFt;
        return b.areaSqFt - a.areaSqFt;
      });

      const primary = candidates[0];
      // Snohomish County roofprints carry lidar roof heights (feet). A clean 95th
      // percentile height reads as one or two stories; tree noise is ignored.
      const pa = primary.attrs || {};
      const h95 = Number(pa.ht_95), hMax = Number(pa.ht_max);
      if (Number.isFinite(h95) && h95 > 0) {
        const clean = !Number.isFinite(hMax) || hMax - h95 <= 8;
        if (clean && h95 >= 23.5 && h95 <= 40) primary.estStories = 2;
        else if (clean && h95 < 19.5 && (!Number.isFinite(hMax) || hMax < 24)) primary.estStories = 1;
      }
      const totalAreaSqFt = candidates.reduce((s, b) => s + b.areaSqFt, 0);
      return {
        found: true,
        primary,
        all: candidates,
        totalAreaSqFt,
        primaryAreaSqFt: primary.areaSqFt,
        nearestDistFt: Math.min(...candidates.map((c) => c.distToAddrFt))
      };
    }

    async function queryArcGisBuildings(url, bbox, label, timeoutMs = 10000) {
      const params = new URLSearchParams({
        f: 'json',
        geometry: `${bbox.minLon.toFixed(6)},${bbox.minLat.toFixed(6)},${bbox.maxLon.toFixed(6)},${bbox.maxLat.toFixed(6)}`,
        geometryType: 'esriGeometryEnvelope',
        inSR: '4326',
        outSR: '4326',
        spatialRel: 'esriSpatialRelIntersects',
        returnGeometry: 'true',
        outFields: '*'
      });
      const data = await fetchJson(`${url}?${params}`, {}, timeoutMs, label);
      const out = [];
      for (const f of (data?.features || [])) {
        const rings = f?.geometry?.rings;
        if (rings && rings[0]) {
          out.push({ ring: rings[0], attrs: f.attributes || {} });
        }
      }
      return out;
    }

    async function queryOverpassBuildings(bbox) {
      const q = `[out:json][timeout:8];(way["building"](${bbox.minLat.toFixed(6)},${bbox.minLon.toFixed(6)},${bbox.maxLat.toFixed(6)},${bbox.maxLon.toFixed(6)}););out body;>;out skel qt;`;
      const body = new URLSearchParams({ data: q });
      const mirrors = [
        ENDPOINTS.overpass,
        'https://overpass.kumi.systems/api/interpreter',
        'https://overpass.private.coffee/api/interpreter'
      ];
      let data = null;
      let lastErr = null;
      for (const endpoint of mirrors) {
        try {
          data = await fetchJson(endpoint, { method: 'POST', body, retry: false }, 7000, 'OpenStreetMap Overpass');
          lastErr = null;
          break;
        } catch (err) {
          lastErr = err;
        }
      }
      if (!data) throw lastErr || new Error('OpenStreetMap Overpass could not be reached.');

      const nodes = new Map();
      const out = [];
      for (const el of (data?.elements || [])) {
        if (el.type === 'node') nodes.set(el.id, [el.lon, el.lat]);
      }
      for (const el of (data?.elements || [])) {
        if (el.type === 'way' && Array.isArray(el.nodes) && el.nodes.length >= 4) {
          const ring = el.nodes.map((nid) => nodes.get(nid)).filter(Boolean);
          if (ring.length >= 4) out.push({ ring, attrs: el.tags || {} });
        }
      }
      return out;
    }

    async function fetchBuildings(geo, parcel) {
      const sources = [];
      const padLon = 0.00018;
      const padLat = 0.00012;
      const bbox = parcel?.found
        ? {
            minLon: parcel.bboxLonLat.minLon - padLon,
            minLat: parcel.bboxLonLat.minLat - padLat,
            maxLon: parcel.bboxLonLat.maxLon + padLon,
            maxLat: parcel.bboxLonLat.maxLat + padLat
          }
        : {
            minLon: geo.lon - 0.0005,
            minLat: geo.lat - 0.00035,
            maxLon: geo.lon + 0.0005,
            maxLat: geo.lat + 0.00035
          };

      const inSeattle = geo.lat >= 47.49 && geo.lat <= 47.745 && geo.lon >= -122.44 && geo.lon <= -122.23;
      const inSnoCo = geo.lat >= 47.765 && geo.lat <= 48.32 && geo.lon >= -122.45 && geo.lon <= -121.00;

      const chain = [];
      if (inSeattle) {
        chain.push({ name: 'Seattle Building Outlines 2023', run: () => queryArcGisBuildings(ENDPOINTS.bldgSeattle, bbox, 'Seattle Building Outlines 2023', 10000) });
      }
      if (inSnoCo) {
        chain.push({ name: 'Snohomish County Roofprints', run: () => queryArcGisBuildings(ENDPOINTS.bldgSnoCo, bbox, 'Snohomish County Roofprints', 10000) });
      }
      chain.push({ name: 'Microsoft US Building Footprints (MSBFP2)', run: () => queryArcGisBuildings(ENDPOINTS.bldgMsbfp2, bbox, 'Microsoft US Building Footprints', 12000) });
      chain.push({ name: 'OpenStreetMap (Overpass)', run: () => queryOverpassBuildings(bbox) });

      for (const step of chain) {
        const t0 = performance.now();
        try {
          const rawPolys = await step.run();
          const filtered = filterFootprintsOnLot(rawPolys, parcel, geo);
          const ms = Math.round(performance.now() - t0);
          if (filtered) {
            sources.push({
              name: step.name,
              status: 'Loaded',
              ms,
              note: `${filtered.all.length} building outline${filtered.all.length > 1 ? 's' : ''} matched on lot`
            });
            return { ...filtered, sourceName: step.name, sources };
          }
          sources.push({ name: step.name, status: 'No match', ms, note: 'No building outline overlapped this lot.' });
        } catch (err) {
          sources.push({ name: step.name, status: 'Unavailable', ms: Math.round(performance.now() - t0), note: err.message });
        }
      }

      return {
        found: false,
        primary: null,
        all: [],
        totalAreaSqFt: null,
        primaryAreaSqFt: null,
        nearestDistFt: null,
        sourceName: 'None',
        sources
      };
    }

    /* =========================================================================
       STAGE 5: NATIONAL LIDAR SLOPE (USGS 3DEP) + CRITICAL AREAS (FEMA & ECA)
       ========================================================================= */
    function buildParcelSampleGrid(parcel, geo) {
      if (!parcel?.found) {
        // Fallback small 60x60 ft grid around geocoded point if parcel was unavailable
        const proj = makeProjector(geo.lon, geo.lat);
        const pts = [];
        const step = 15;
        for (let row = 0; row < 5; row++) {
          for (let col = 0; col < 5; col++) {
            const x = (col - 2) * step;
            const y = (row - 2) * step;
            const ll = proj.toLonLat(x, y);
            pts.push({ col, row, x, y, lon: ll.lon, lat: ll.lat });
          }
        }
        return { points: pts, stepFt: step, isParcelGrid: false };
      }

      const { polygon, bboxLocal, areaSqFt, projector } = parcel;
      let step = Math.max(10, Math.min(20, Math.round(Math.sqrt(areaSqFt / 150))));
      if (areaSqFt > 180 * 400) {
        step = Math.ceil(Math.sqrt(areaSqFt / 175));
      }

      const generate = (s) => {
        const pts = [];
        const cols = Math.max(1, Math.floor(bboxLocal.width / s));
        const rows = Math.max(1, Math.floor(bboxLocal.height / s));
        for (let r = 0; r <= rows; r++) {
          for (let c = 0; c <= cols; c++) {
            const x = bboxLocal.minX + (c + 0.5) * s;
            const y = bboxLocal.minY + (r + 0.5) * s;
            if (pointInPolygon({ x, y }, polygon)) {
              const ll = projector.toLonLat(x, y);
              pts.push({ col: c, row: r, x, y, lon: ll.lon, lat: ll.lat });
            }
          }
        }
        return pts;
      };

      let pts = generate(step);
      while (pts.length > 198) {
        step = Math.ceil(step * 1.18);
        pts = generate(step);
      }
      if (pts.length < 12 && step > 8) {
        step = 8;
        pts = generate(step);
      }
      return { points: pts, stepFt: step, isParcelGrid: true };
    }

    function create3DepBatches(points) {
      const batches = [];
      let current = [];

      const buildUrl = (batch) => {
        const coords = batch.map((p) => [Number(p.lon.toFixed(6)), Number(p.lat.toFixed(6))]);
        const geom = JSON.stringify({ points: coords, spatialReference: { wkid: 4326 } });
        const params = new URLSearchParams({
          f: 'json',
          geometryType: 'esriGeometryMultipoint',
          returnFirstValueOnly: 'true',
          geometry: geom
        });
        return { url: `${ENDPOINTS.usgs3depSamples}?${params.toString()}`, params };
      };

      for (const pt of points) {
        const test = current.concat(pt);
        const { url } = buildUrl(test);
        if (current.length > 0 && (test.length > 40 || url.length > 1750)) {
          batches.push({ items: current, ...buildUrl(current) });
          current = [pt];
        } else {
          current = test;
        }
      }
      if (current.length > 0) {
        batches.push({ items: current, ...buildUrl(current) });
      }
      return batches;
    }

    async function fetch3DepBatch(batch) {
      let lastErr = null;
      for (let attempt = 0; attempt < 2; attempt++) {
        try {
          if (batch.url.length <= 1800) {
            return await fetchJson(batch.url, {}, 15000, 'USGS 3DEP Lidar');
          }
          return await fetchJson(ENDPOINTS.usgs3depSamples, {
            method: 'POST',
            body: batch.params
          }, 15000, 'USGS 3DEP Lidar');
        } catch (err) {
          lastErr = err;
          if (attempt === 0) {
            await new Promise((r) => setTimeout(r, 400));
            // On second attempt, try POST fallback if GET failed
            try {
              return await fetchJson(ENDPOINTS.usgs3depSamples, {
                method: 'POST',
                body: batch.params
              }, 15000, 'USGS 3DEP Lidar');
            } catch (postErr) {
              lastErr = postErr;
            }
          }
        }
      }
      throw lastErr || new Error('USGS 3DEP Lidar did not respond.');
    }

    async function fetchLidarSlope(geo, parcel) {
      const t0 = performance.now();
      const grid = buildParcelSampleGrid(parcel, geo);
      const batches = create3DepBatches(grid.points);
      const validSamples = [];
      const resolutions = [];
      let failedBatches = 0;
      let lastErrorMsg = '';

      // Process up to 2 batches concurrently to stay polite to USGS
      for (let i = 0; i < batches.length; i += 2) {
        const slice = batches.slice(i, i + 2);
        const results = await Promise.allSettled(slice.map((b) => fetch3DepBatch(b)));
        results.forEach((res, idx) => {
          const batch = slice[idx];
          if (res.status === 'fulfilled' && Array.isArray(res.value?.samples)) {
            res.value.samples.forEach((s, sIdx) => {
              const valM = Number(s.value);
              if (!Number.isFinite(valM) || valM < -500 || valM > 9000) return;
              const locId = Number.isInteger(s.locationId) && batch.items[s.locationId]
                ? s.locationId
                : sIdx;
              const pt = batch.items[locId];
              if (!pt) return;
              if (Number.isFinite(Number(s.resolution)) && Number(s.resolution) > 0) {
                resolutions.push(Number(s.resolution));
              }
              validSamples.push({
                ...pt,
                elevM: valM,
                elevFt: valM * METERS_TO_FEET
              });
            });
          } else {
            failedBatches++;
            lastErrorMsg = res.reason?.message || 'USGS 3DEP did not return elevation samples.';
          }
        });
      }

      if (validSamples.length >= 4) {
        // Index by (col, row)
        const cellMap = new Map();
        for (const s of validSamples) {
          cellMap.set(`${s.col},${s.row}`, s);
        }

        const step = grid.stepFt;
        const interiorSlopes = [];
        const allValidSlopes = [];
        let sumGx = 0;
        let sumGy = 0;
        let gradCount = 0;

        for (const s of validSamples) {
          const left = cellMap.get(`${s.col - 1},${s.row}`);
          const right = cellMap.get(`${s.col + 1},${s.row}`);
          const down = cellMap.get(`${s.col},${s.row - 1}`);
          const up = cellMap.get(`${s.col},${s.row + 1}`);

          let gx = null;
          let gy = null;
          const isStrictInterior = Boolean(left && right && down && up);

          if (left && right) gx = (right.elevFt - left.elevFt) / (2 * step);
          else if (right) gx = (right.elevFt - s.elevFt) / step;
          else if (left) gx = (s.elevFt - left.elevFt) / step;

          if (down && up) gy = (up.elevFt - down.elevFt) / (2 * step);
          else if (up) gy = (up.elevFt - s.elevFt) / step;
          else if (down) gy = (s.elevFt - down.elevFt) / step;

          if (gx !== null && gy !== null) {
            const pct = 100 * Math.sqrt(gx * gx + gy * gy);
            s.slopePct = pct;
            allValidSlopes.push(pct);
            if (isStrictInterior) interiorSlopes.push(pct);
            sumGx += gx;
            sumGy += gy;
            gradCount++;
          }
        }

        const slopeArr = (interiorSlopes.length >= 6 ? interiorSlopes : allValidSlopes).slice().sort((a, b) => a - b);
        if (slopeArr.length > 0) {
          const avgSlope = slopeArr.reduce((a, b) => a + b, 0) / slopeArr.length;
          const mid = Math.floor(slopeArr.length / 2);
          const medianSlope = slopeArr.length % 2 ? slopeArr[mid] : (slopeArr[mid - 1] + slopeArr[mid]) / 2;
          const maxSlope = slopeArr[slopeArr.length - 1];
          const share25 = (100 * slopeArr.filter((v) => v >= 25).length) / slopeArr.length;
          const share40 = (100 * slopeArr.filter((v) => v >= 40).length) / slopeArr.length;

          const elevs = validSamples.map((s) => s.elevFt);
          const minElevFt = Math.min(...elevs);
          const maxElevFt = Math.max(...elevs);
          const fallFt = maxElevFt - minElevFt;

          const meanGx = gradCount > 0 ? sumGx / gradCount : 0;
          const meanGy = gradCount > 0 ? sumGy / gradCount : 0;
          const overallGrad = Math.hypot(meanGx, meanGy);
          const downhillDirection = overallGrad < 0.008
            ? 'Nearly level (no clear downhill direction)'
            : compassFromVector(-meanGx, -meanGy);

          let demResolution = 'USGS 3DEP DEM';
          if (resolutions.length > 0) {
            resolutions.sort((a, b) => a - b);
            const medRes = resolutions[Math.floor(resolutions.length / 2)];
            if (medRes <= 1.5) demResolution = '1 m lidar DEM (about 3.3 ft)';
            else if (medRes <= 4) demResolution = `${Math.round(medRes)} m lidar DEM`;
            else demResolution = `${Math.round(medRes)} m DEM (about 1/3 arc-second)`;
          }

          return {
            ok: true,
            sourceName: 'USGS 3DEP Elevation ImageServer (getSamples)',
            samples: validSamples,
            sampleCount: validSamples.length,
            cellCount: slopeArr.length,
            stepFt: step,
            avgSlope,
            medianSlope,
            maxSlope,
            share25,
            share40,
            minElevFt,
            maxElevFt,
            fallFt,
            downhillDirection,
            demResolution,
            partialWarning: failedBatches > 0 ? `${failedBatches} elevation batch${failedBatches > 1 ? 'es' : ''} timed out; remaining samples used.` : null,
            sourceLog: {
              name: 'USGS 3DEP Lidar (getSamples)',
              status: failedBatches > 0 ? 'Partial' : 'Loaded',
              ms: Math.round(performance.now() - t0),
              note: `${validSamples.length} elevation samples across ${batches.length} GET batch${batches.length > 1 ? 'es' : ''} (${demResolution})`
            }
          };
        }
      }

      // Single-point EPQS fallback only (never used for whole grid)
      const pt = parcel?.found ? parcel.interiorLL : { lon: geo.lon, lat: geo.lat };
      let spotElevFt = null;
      let epqsNote = '';
      try {
        const epqsUrl = `${ENDPOINTS.usgsEpqs}?x=${pt.lon.toFixed(6)}&y=${pt.lat.toFixed(6)}&wkid=4326&units=Feet`;
        const epqs = await fetchJson(epqsUrl, {}, 10000, 'USGS EPQS Spot Elevation');
        const v = Number(epqs?.value);
        if (Number.isFinite(v) && v > -1000 && v < 30000) {
          spotElevFt = v;
          epqsNote = `Single spot elevation returned (${fmtNum(v, 1)} ft).`;
        }
      } catch {
        // EPQS also unavailable
      }

      return {
        ok: false,
        spotElevFt,
        errorMessage: lastErrorMsg || 'USGS 3DEP elevation grid did not return enough points to calculate lot slope.',
        sourceLog: {
          name: 'USGS 3DEP Lidar',
          status: 'Unavailable',
          ms: Math.round(performance.now() - t0),
          note: epqsNote ? `Grid unavailable; ${epqsNote}` : (lastErrorMsg || 'Elevation service did not respond.')
        }
      };
    }

    async function fetchCriticalAreas(geo, parcel) {
      const sources = [];
      const qPt = parcel?.found ? parcel.interiorLL : { lon: geo.lon, lat: geo.lat };
      const inSeattle = geo.lat >= 47.49 && geo.lat <= 47.745 && geo.lon >= -122.44 && geo.lon <= -122.23;

      const femaTask = (async () => {
        const t0 = performance.now();
        try {
          const geomParams = parcel?.found
            ? {
                geometry: `${parcel.bboxLonLat.minLon.toFixed(6)},${parcel.bboxLonLat.minLat.toFixed(6)},${parcel.bboxLonLat.maxLon.toFixed(6)},${parcel.bboxLonLat.maxLat.toFixed(6)}`,
                geometryType: 'esriGeometryEnvelope'
              }
            : {
                geometry: `${qPt.lon.toFixed(6)},${qPt.lat.toFixed(6)}`,
                geometryType: 'esriGeometryPoint'
              };
          const params = new URLSearchParams({
            f: 'json',
            ...geomParams,
            inSR: '4326',
            outSR: '4326',
            spatialRel: 'esriSpatialRelIntersects',
            returnGeometry: 'false',
            outFields: 'FLD_ZONE,ZONE_SUBTY,SFHA_TF,STATIC_BFE'
          });
          const data = await fetchJson(`${ENDPOINTS.femaNfhl}?${params}`, {}, 12000, 'FEMA NFHL Flood Hazard');
          const feats = data?.features || [];
          const zones = [];
          let sfha = false;
          for (const f of feats) {
            const a = f.attributes || {};
            const z = a.FLD_ZONE ? String(a.FLD_ZONE).trim() : '';
            const sub = a.ZONE_SUBTY ? String(a.ZONE_SUBTY).trim() : '';
            if (a.SFHA_TF === 'T' || /^[AV]/i.test(z)) sfha = true;
            if (z) zones.push(sub ? `${z} (${sub})` : z);
          }
          const uniqueZones = [...new Set(zones)];
          sources.push({
            name: 'FEMA NFHL Flood Hazard',
            status: 'Loaded',
            ms: Math.round(performance.now() - t0),
            note: uniqueZones.length ? uniqueZones.join('; ') : 'No flood polygon returned'
          });
          return {
            ok: true,
            sfha,
            zones: uniqueZones,
            summary: sfha
              ? `Special Flood Hazard Area mapped (${uniqueZones.join(', ')})`
              : uniqueZones.length
                ? `Flood Zone ${uniqueZones.join(', ')} (outside Special Flood Hazard Area)`
                : 'No FEMA Special Flood Hazard Area mapped at this point'
          };
        } catch (err) {
          sources.push({ name: 'FEMA NFHL Flood Hazard', status: 'Unavailable', ms: Math.round(performance.now() - t0), note: err.message });
          return { ok: false, sfha: false, zones: [], summary: 'FEMA flood map unavailable right now; verify on the FEMA Flood Map Service Center.' };
        }
      })();

      const ecaTask = (async () => {
        if (!inSeattle) {
          return { applicable: false, hit: false, summary: 'Seattle ECA layer applies inside Seattle city limits only' };
        }
        const t0 = performance.now();
        try {
          const geomParams = parcel?.found
            ? {
                geometry: `${parcel.bboxLonLat.minLon.toFixed(6)},${parcel.bboxLonLat.minLat.toFixed(6)},${parcel.bboxLonLat.maxLon.toFixed(6)},${parcel.bboxLonLat.maxLat.toFixed(6)}`,
                geometryType: 'esriGeometryEnvelope'
              }
            : {
                geometry: `${qPt.lon.toFixed(6)},${qPt.lat.toFixed(6)}`,
                geometryType: 'esriGeometryPoint'
              };
          const params = new URLSearchParams({
            f: 'json',
            ...geomParams,
            inSR: '4326',
            outSR: '4326',
            spatialRel: 'esriSpatialRelIntersects',
            returnGeometry: 'false',
            outFields: '*'
          });
          const data = await fetchJson(`${ENDPOINTS.seattleEcaSlope}?${params}`, {}, 10000, 'Seattle ECA Steep Slope');
          const count = data?.features?.length || 0;
          sources.push({
            name: 'Seattle ECA Steep Slope',
            status: 'Loaded',
            ms: Math.round(performance.now() - t0),
            note: count > 0 ? `${count} mapped steep slope overlay feature${count > 1 ? 's' : ''}` : 'None mapped on parcel'
          });
          return {
            applicable: true,
            ok: true,
            hit: count > 0,
            summary: count > 0 ? 'Mapped Seattle ECA Steep Slope intersects this parcel' : 'Not inside a mapped Seattle ECA Steep Slope area'
          };
        } catch (err) {
          sources.push({ name: 'Seattle ECA Steep Slope', status: 'Unavailable', ms: Math.round(performance.now() - t0), note: err.message });
          return { applicable: true, ok: false, hit: false, summary: 'Seattle ECA Steep Slope layer unavailable right now.' };
        }
      })();

      const [fema, seattleEca] = await Promise.all([femaTask, ecaTask]);
      return { fema, seattleEca, sources };
    }

    /* =========================================================================
       STAGE 6: 2D ENVELOPE & OPTIMIZED PLACEMENT ALGORITHM
       ========================================================================= */
    function classifyParcelEdges(parcelPoly, addrPtLocal) {
      const simplified = simplifyClosedPolygon(parcelPoly, 0.75);
      const edges = [];
      for (let i = 0; i < simplified.length; i++) {
        const a = simplified[i];
        const b = simplified[(i + 1) % simplified.length];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const len = Math.hypot(dx, dy);
        if (len < 0.5) continue;
        // Outward normal for CCW polygon is (dy/len, -dx/len)
        edges.push({
          a,
          b,
          len,
          outNormal: { x: dy / len, y: -dx / len },
          inNormal: { x: -dy / len, y: dx / len },
          mid: { x: (a.x + b.x) * 0.5, y: (a.y + b.y) * 0.5 },
          distToAddr: pointToSegmentDist(addrPtLocal, a, b)
        });
      }

      if (edges.length === 0) return { simplified, edges: [], frontNormal: { x: 0, y: -1 }, frontEdge: null };

      // Front edge = edge closest to address point (preferring edges at least 10 ft wide when available)
      const sizable = edges.filter((e) => e.len >= 10);
      const pool = sizable.length > 0 ? sizable : edges;
      let frontEdge = pool[0];
      for (const e of pool) {
        if (e.distToAddr < frontEdge.distToAddr) frontEdge = e;
      }

      const fn = frontEdge.outNormal;
      for (const e of edges) {
        const dot = e.outNormal.x * fn.x + e.outNormal.y * fn.y;
        if (dot >= 0.707) e.role = 'front';
        else if (dot <= -0.707) e.role = 'rear';
        else e.role = 'side';
      }

      return { simplified, edges, frontNormal: fn, frontEdge };
    }

    function computeBuildableEnvelope(parcel, zoneStandards) {
      if (!parcel?.found) {
        return { ok: false, polygon: null, method: 'No parcel geometry', frontNormal: { x: 0, y: -1 }, edges: [] };
      }
      const { simplified, edges, frontNormal, frontEdge } = classifyParcelEdges(parcel.polygon, parcel.addressPointLocal);

      if (!zoneStandards?.coded || !zoneStandards?.setbacks) {
        return {
          ok: false,
          polygon: null,
          areaSqFt: 0,
          method: 'No residential setback table applied for this zone',
          fallbackUsed: false,
          frontNormal,
          frontEdge,
          edges
        };
      }

      const sb = zoneStandards.setbacks;
      const convex = isConvexCCW(simplified, -0.06);

      // Method 1: Half-plane intersection on convex parcel using front / side / rear setbacks
      if (convex) {
        let env = simplified.slice();
        for (const e of edges) {
          const inset = e.role === 'front' ? sb.front : e.role === 'rear' ? sb.rear : sb.side;
          const offset = e.a.x * e.inNormal.x + e.a.y * e.inNormal.y + inset;
          env = clipPolygonByHalfPlane(env, e.inNormal.x, e.inNormal.y, offset);
          if (env.length < 3) break;
        }
        if (env.length >= 3 && ringSignedArea(env) >= 80) {
          const allInside = env.every((v) => pointInPolygon(v, parcel.polygon) || pointToPolygonDist(v, parcel.polygon) < 0.75);
          if (allInside) {
            return {
              ok: true,
              polygon: env,
              areaSqFt: Math.abs(ringSignedArea(env)),
              method: 'Half-plane inset using front, side, and rear setbacks',
              fallbackUsed: false,
              frontNormal,
              frontEdge,
              edges
            };
          }
        }
      }

      // Fallback: Uniform inset of smallest known setback
      const minSb = Math.min(sb.front, sb.side, sb.rear);
      const uniform = uniformInsetPolygon(simplified, minSb);
      if (uniform) {
        return {
          ok: true,
          polygon: uniform,
          areaSqFt: Math.abs(ringSignedArea(uniform)),
          method: `Uniform inset of smallest setback (${minSb} ft) due to irregular parcel shape`,
          fallbackUsed: true,
          fallbackNote: `Parcel shape is irregular; the envelope shown uses a uniform ${minSb} ft inset of the smallest setback. Confirm exact setbacks with a survey.`,
          frontNormal,
          frontEdge,
          edges
        };
      }

      return {
        ok: false,
        polygon: null,
        areaSqFt: 0,
        method: 'Parcel geometry too narrow for automated setback inset',
        fallbackUsed: true,
        fallbackNote: 'Lot geometry is too narrow or irregular to draw an automated setback inset. Confirm buildable area with a survey.',
        frontNormal,
        frontEdge,
        edges
      };
    }

    function rectFullyInsidePolygon(corners, poly) {
      for (const c of corners) {
        if (!pointInPolygon(c, poly)) return false;
      }
      // Check midpoints & center
      for (let i = 0; i < 4; i++) {
        const a = corners[i];
        const b = corners[(i + 1) % 4];
        const mid = { x: (a.x + b.x) * 0.5, y: (a.y + b.y) * 0.5 };
        if (!pointInPolygon(mid, poly)) return false;
      }
      const center = {
        x: (corners[0].x + corners[2].x) * 0.5,
        y: (corners[0].y + corners[2].y) * 0.5
      };
      if (!pointInPolygon(center, poly)) return false;

      // Exact edge crossing check
      for (let i = 0; i < 4; i++) {
        const a = corners[i];
        const b = corners[(i + 1) % 4];
        for (let j = 0; j < poly.length; j++) {
          const c = poly[j];
          const d = poly[(j + 1) % poly.length];
          if (segmentsIntersect(a, b, c, d)) return false;
        }
      }
      return true;
    }

    function rectOverlapsPolygon(corners, poly, minClearanceFt = 0) {
      if (!poly || poly.length < 3) return false;
      if (minClearanceFt > 0) {
        return polyToPolyMinDist(corners, poly) < minClearanceFt;
      }
      // Check interior overlap (touching a wall edge is allowed for attached addition)
      const cx = (corners[0].x + corners[2].x) * 0.5;
      const cy = (corners[0].y + corners[2].y) * 0.5;
      if (pointInPolygon({ x: cx, y: cy }, poly)) return true;
      for (const p of corners) {
        const inward = { x: p.x + (cx - p.x) * 0.06, y: p.y + (cy - p.y) * 0.06 };
        if (pointInPolygon(inward, poly)) return true;
      }
      for (const p of poly) {
        if (pointInPolygon(p, corners)) return true;
      }
      return false;
    }

    function computeOptimizedPlan(parcel, zoning, buildings, envelope) {
      const std = zoning.standards;
      if (!parcel?.found) {
        return {
          type: 'none',
          label: 'No parcel geometry',
          note: 'Parcel boundaries were not available, so an optimized placement sketch could not be drawn.'
        };
      }
      if (!std.coded || !envelope.ok) {
        return {
          type: 'none',
          label: 'Confirm zoning standards first',
          note: std.unrecognizedMsg || envelope.fallbackNote || 'Confirm zoning standards with the local planning department before sketching an envelope.'
        };
      }

      const maxCovSqFt = parcel.areaSqFt * (std.coveragePct / 100);
      const usedCovSqFt = buildings.found ? buildings.totalAreaSqFt : 0;
      const remainingCovSqFt = Math.max(0, maxCovSqFt - usedCovSqFt);

      const farCapSqFt = std.far ? parcel.areaSqFt * std.far : null;
      const knownLivingSqFt = parcel.meta?.livingSqFt || null;
      const remainingFarSqFt = (farCapSqFt !== null && knownLivingSqFt !== null)
        ? Math.max(0, farCapSqFt - knownLivingSqFt)
        : null;

      if (!buildings.found) {
        return {
          type: 'none',
          label: 'No mapped building outline',
          note: 'No mapped building outline was found on this lot. The buildable envelope is shown inside setbacks so you can review potential placement.',
          maxCovSqFt,
          remainingCovSqFt,
          farCapSqFt,
          remainingFarSqFt
        };
      }

      // Typical attached additions run up to about 900 sf and stay roughly
      // room shaped (no long thin strips).
      const ADDITION_CAP_SF = 900;
      const storiesNow = Number(parcel.meta?.stories) || Number(buildings.primary?.estStories) || null;
      const alreadyTwoStory = storiesNow !== null && storiesNow >= 2;
      const groundBudget = remainingFarSqFt !== null
        ? Math.min(remainingCovSqFt, remainingFarSqFt)
        : remainingCovSqFt;

      // Local lot-aligned orthonormal basis: +v points away from front street (into rear yard), +u points along street
      const vAxis = { x: -envelope.frontNormal.x, y: -envelope.frontNormal.y };
      const uAxis = { x: vAxis.y, y: -vAxis.x };
      const toUV = (p) => ({ u: p.x * uAxis.x + p.y * uAxis.y, v: p.x * vAxis.x + p.y * vAxis.y });
      const fromUV = (u, v) => ({ x: u * uAxis.x + v * vAxis.x, y: u * uAxis.y + v * vAxis.y });

      const housePoly = buildings.primary.polygon;
      const otherBldgs = buildings.all.slice(1).map((b) => b.polygon);
      const houseUV = housePoly.map(toUV);
      let uMinH = Infinity, uMaxH = -Infinity, vMinH = Infinity, vMaxH = -Infinity;
      for (const p of houseUV) {
        if (p.u < uMinH) uMinH = p.u;
        if (p.u > uMaxH) uMaxH = p.u;
        if (p.v < vMinH) vMinH = p.v;
        if (p.v > vMaxH) vMaxH = p.v;
      }
      const houseW = uMaxH - uMinH;
      const houseD = vMaxH - vMinH;

      const envUV = envelope.polygon.map(toUV);
      let uMinE = Infinity, uMaxE = -Infinity, vMinE = Infinity, vMaxE = -Infinity;
      for (const p of envUV) {
        if (p.u < uMinE) uMinE = p.u;
        if (p.u > uMaxE) uMaxE = p.u;
        if (p.v < vMinE) vMinE = p.v;
        if (p.v > vMaxE) vMaxE = p.v;
      }

      const makeRectXY = (u0, v0, u1, v1) => [
        fromUV(u0, v0),
        fromUV(u1, v0),
        fromUV(u1, v1),
        fromUV(u0, v1)
      ];

      // 1. Search attached rear addition (preferred)
      let bestRear = null;
      if (groundBudget >= 180) {
        const maxDepthRear = Math.min(24, Math.floor(vMaxE - vMaxH));
        const maxWidthRear = Math.min(Math.max(houseW, 20), Math.floor(uMaxE - uMinE));
        for (let d = maxDepthRear; d >= 12; d -= 2) {
          for (let w = maxWidthRear; w >= 12; w -= 2) {
            const area = w * d;
            if (area > groundBudget || area < 160 || area > ADDITION_CAP_SF || Math.max(w, d) / Math.min(w, d) > 2.6) continue;
            if (bestRear && area <= bestRear.areaSqFt) continue;

            // Try centered on house, left-aligned, right-aligned
            const uStarts = [
              Math.max(uMinE, Math.min(uMaxE - w, (uMinH + uMaxH) * 0.5 - w * 0.5)),
              Math.max(uMinE, Math.min(uMaxE - w, uMinH)),
              Math.max(uMinE, Math.min(uMaxE - w, uMaxH - w))
            ];
            for (const u0 of uStarts) {
              const v0 = vMaxH;
              const corners = makeRectXY(u0, v0, u0 + w, v0 + d);
              if (!rectFullyInsidePolygon(corners, envelope.polygon)) continue;
              if (rectOverlapsPolygon(corners, housePoly, 0)) continue;
              if (otherBldgs.some((ob) => rectOverlapsPolygon(corners, ob, 4))) continue;
              bestRear = {
                type: 'addition',
                placement: 'rear',
                polygon: corners,
                widthFt: Math.round(w),
                depthFt: Math.round(d),
                areaSqFt: Math.round(area)
              };
              break;
            }
          }
        }
      }

      // 2. Search attached side addition (left or right side of house)
      let bestSide = null;
      if (groundBudget >= 180) {
        const sides = [
          { name: 'side', dir: 1, edgeU: uMaxH, maxW: Math.min(24, Math.floor(uMaxE - uMaxH)) },
          { name: 'side', dir: -1, edgeU: uMinH, maxW: Math.min(24, Math.floor(uMinH - uMinE)) }
        ];
        for (const side of sides) {
          if (side.maxW < 12) continue;
          const maxLen = Math.min(Math.max(houseD, 18), Math.floor(vMaxE - vMinE));
          for (let w = side.maxW; w >= 12; w -= 2) {
            for (let len = maxLen; len >= 12; len -= 2) {
              const area = w * len;
              if (area > groundBudget || area < 160 || area > ADDITION_CAP_SF || Math.max(w, len) / Math.min(w, len) > 2.6) continue;
              if (bestSide && area <= bestSide.areaSqFt) continue;

              const vStarts = [
                Math.max(vMinE, Math.min(vMaxE - len, vMaxH - len)),
                Math.max(vMinE, Math.min(vMaxE - len, (vMinH + vMaxH) * 0.5 - len * 0.5)),
                Math.max(vMinE, Math.min(vMaxE - len, vMinH))
              ];
              for (const v0 of vStarts) {
                const u0 = side.dir === 1 ? side.edgeU : side.edgeU - w;
                const u1 = side.dir === 1 ? side.edgeU + w : side.edgeU;
                const corners = makeRectXY(u0, v0, u1, v0 + len);
                if (!rectFullyInsidePolygon(corners, envelope.polygon)) continue;
                if (rectOverlapsPolygon(corners, housePoly, 0)) continue;
                if (otherBldgs.some((ob) => rectOverlapsPolygon(corners, ob, 4))) continue;
                bestSide = {
                  type: 'addition',
                  placement: 'side',
                  polygon: corners,
                  widthFt: Math.round(w),
                  depthFt: Math.round(len),
                  areaSqFt: Math.round(area)
                };
                break;
              }
            }
          }
        }
      }

      // 3. Search detached ADU rectangle (400 to 1,000 sf) in leftover rear or side yard with 10 ft separation
      let bestAdu = null;
      if (groundBudget >= 400) {
        const aduCap = Math.min(1000, Math.floor(groundBudget));
        const aduSizes = [
          [32, 30], [32, 26], [30, 26], [28, 24], [26, 22], [24, 20], [22, 20], [20, 20]
        ];
        const stepU = Math.max(4, Math.round((uMaxE - uMinE) / 14));
        const stepV = Math.max(4, Math.round((vMaxE - vMinE) / 14));

        for (const [rw, rd] of aduSizes) {
          const area = rw * rd;
          if (area > aduCap || area < 400) continue;
          if (bestAdu && area <= bestAdu.areaSqFt) continue;

          // Prefer rear yard first (higher v)
          for (let v1 = vMaxE - 1; v1 - rd >= vMinE + 1; v1 -= stepV) {
            for (let u0 = uMinE + 1; u0 + rw <= uMaxE - 1; u0 += stepU) {
              const corners = makeRectXY(u0, v1 - rd, u0 + rw, v1);
              if (!rectFullyInsidePolygon(corners, envelope.polygon)) continue;
              if (rectOverlapsPolygon(corners, housePoly, 10)) continue;
              if (otherBldgs.some((ob) => rectOverlapsPolygon(corners, ob, 8))) continue;
              const isRear = (v1 - rd) >= vMaxH - 2;
              bestAdu = {
                type: 'adu',
                placement: isRear ? 'rear yard' : 'side yard',
                polygon: corners,
                widthFt: rw,
                depthFt: rd,
                areaSqFt: area
              };
              break;
            }
            if (bestAdu && bestAdu.areaSqFt === area) break;
          }
          if (bestAdu) break;
        }
      }

      // Pick best attached addition (prefer rear unless side is notably larger)
      let bestAddition = bestRear;
      if (bestSide && (!bestRear || bestSide.areaSqFt > bestRear.areaSqFt * 1.25)) {
        bestAddition = bestSide;
      }

      // Decision hierarchy per specification:
      // If remaining coverage under ~200 sf or leftover ground envelope is tight, and height >= 25 ft -> second story
      const heightAllowsSecondStory = (std.heightFt || 0) >= 25 && !alreadyTwoStory;
      const farAllowsSecondStory = remainingFarSqFt === null || remainingFarSqFt >= 300;
      // Upper floor over the living area: an attached garage usually stays one story.
      let upperBaseSqFt = Math.min(1600, buildings.primaryAreaSqFt >= 1500 ? buildings.primaryAreaSqFt * 0.8 : buildings.primaryAreaSqFt);
      // keep the upper floor to what the concept layout fills with real rooms
      try {
        const PFq = window.PlanFloors;
        if (PFq && PFq.secondStoryTargetSf) {
          upperBaseSqFt = Math.min(upperBaseSqFt, PFq.secondStoryTargetSf({
            footprintSqFt: buildings.primaryAreaSqFt, livingSqFt: knownLivingSqFt,
            beds: parcel.meta?.beds || null, baths: parcel.meta?.baths || null
          }));
        }
      } catch (e) { /* keep the base size */ }
      const secondStorySqFt = Math.round(
        remainingFarSqFt !== null
          ? Math.min(upperBaseSqFt, remainingFarSqFt)
          : upperBaseSqFt
      );

      if ((remainingCovSqFt < 200 || !bestAddition) && heightAllowsSecondStory && farAllowsSecondStory && secondStorySqFt >= 300) {
        // Check if a detached ADU is actually a strong fit when coverage is open but attached envelope is tight
        if (remainingCovSqFt >= 450 && bestAdu) {
          return {
            ...bestAdu,
            label: `Detached ADU (${fmtSf(bestAdu.areaSqFt)}, ${bestAdu.widthFt} ft by ${bestAdu.depthFt} ft in ${bestAdu.placement})`,
            note: `Ground room adjacent to the house is tight, while the ${bestAdu.placement} has room inside setbacks for a detached ADU of about ${fmtSf(bestAdu.areaSqFt)}. Priced in a written estimate.`,
            maxCovSqFt,
            remainingCovSqFt,
            farCapSqFt,
            remainingFarSqFt
          };
        }
        return {
          type: 'second-story',
          placement: 'existing footprint',
          polygon: housePoly,
          areaSqFt: secondStorySqFt,
          label: `Second story over the existing house (about ${fmtSf(secondStorySqFt)})`,
          costRange: fmtCostRange(secondStorySqFt),
          timeline: '7 to 9 months construction plus 2 to 3 months for permits',
          note: `Ground coverage or yard room inside setbacks is tight, and the ${std.heightFt} ft height limit supports going up over the existing house footprint.`,
          maxCovSqFt,
          remainingCovSqFt,
          farCapSqFt,
          remainingFarSqFt
        };
      }

      if (bestAddition) {
        return {
          ...bestAddition,
          label: `Attached ${bestAddition.placement} addition (${fmtSf(bestAddition.areaSqFt)}, ${bestAddition.widthFt} ft by ${bestAddition.depthFt} ft)`,
          costRange: fmtCostRange(bestAddition.areaSqFt),
          timeline: '6 to 9 months construction plus 2 to 3 months for permits',
          note: `Fits inside the setback envelope and remaining lot coverage with an attached ${bestAddition.placement} footprint of about ${fmtSf(bestAddition.areaSqFt)}.`,
          maxCovSqFt,
          remainingCovSqFt,
          farCapSqFt,
          remainingFarSqFt
        };
      }

      if (bestAdu) {
        return {
          ...bestAdu,
          label: `Detached ADU (${fmtSf(bestAdu.areaSqFt)}, ${bestAdu.widthFt} ft by ${bestAdu.depthFt} ft in ${bestAdu.placement})`,
          note: `Fits in the leftover ${bestAdu.placement} inside setbacks and coverage. Priced in a written estimate.`,
          maxCovSqFt,
          remainingCovSqFt,
          farCapSqFt,
          remainingFarSqFt
        };
      }

      return {
        type: 'none',
        label: 'No clear expansion rectangle inside current limits',
        note: 'Remaining lot coverage, floor area ratio, or setback clearance leaves little room for a standard addition or detached unit. A whole house remodel or a new custom home may be worth reviewing on site.',
        maxCovSqFt,
        remainingCovSqFt,
        farCapSqFt,
        remainingFarSqFt
      };
    }

    /* =========================================================================
       NON-SINGLE-FAMILY DETECTOR
       ========================================================================= */
    function checkNonSingleFamily(parcel, zoning, buildings) {
      const reasons = [];
      if (zoning.standards?.isNonHouse) {
        reasons.push(`Zone ${zoning.code || 'mapped'} is not a standard detached-house residential zone.`);
      }
      if (buildings.found && buildings.totalAreaSqFt > 4000) {
        reasons.push(`Mapped building footprint on the lot is about ${fmtSf(buildings.totalAreaSqFt)} (over 4,000 sf).`);
      }
      if (parcel?.found && parcel.overOnePointFiveAcres) {
        reasons.push(`Parcel area is about ${fmtNum(parcel.acres, 2)} acres (over 1.5 acres).`);
      }
      const landUse = String(parcel?.meta?.landUse || '');
      if (/school|church|civic|public|municipal|government|library|commercial|office|industrial|warehouse|park|exempt|apart|multi|condo|retail|hospital|fire|police|city hall/i.test(landUse)) {
        reasons.push(`Assessor land use reads "${landUse}".`);
      }
      return {
        flagged: reasons.length > 0,
        reasons
      };
    }

    /* =========================================================================
       SVG 2D PLAN RENDERER (SHARED SCALE, NORTH ARROW, SCALE BAR)
       ========================================================================= */
    function chooseScaleBarFeet(spanFeet) {
      const target = spanFeet * 0.24;
      const nice = [10, 20, 25, 40, 50, 75, 100, 150, 200, 250, 500];
      let best = nice[0];
      for (const n of nice) {
        if (n <= target) best = n;
      }
      return best;
    }

    function polyToSvgPoints(poly, mapPt) {
      return poly.map((p) => {
        const s = mapPt(p);
        return `${s.x.toFixed(1)},${s.y.toFixed(1)}`;
      }).join(' ');
    }

    function computeSharedViewport(parcel, buildings) {
      const allPts = [];
      if (parcel?.found) {
        allPts.push(...parcel.polygon);
      }
      if (buildings?.found) {
        for (const b of buildings.all) allPts.push(...b.polygon);
      }
      if (allPts.length === 0) {
        return {
          vbW: 520,
          vbH: 430,
          scale: 1,
          spanFt: 100,
          mapPt: (p) => ({ x: 260 + p.x, y: 215 - p.y })
        };
      }

      const bb = getBounds(allPts);
      const vbW = 520;
      const vbH = 430;
      const padL = 46;
      const padR = 46;
      const padT = 56;
      const padB = 64;
      const drawW = vbW - padL - padR;
      const drawH = vbH - padT - padB;

      const worldW = Math.max(bb.width, 20);
      const worldH = Math.max(bb.height, 20);
      const scale = Math.min(drawW / worldW, drawH / worldH);

      const cx = (bb.minX + bb.maxX) * 0.5;
      const cy = (bb.minY + bb.maxY) * 0.5;
      const svgCx = padL + drawW * 0.5;
      const svgCy = padT + drawH * 0.5;

      return {
        vbW,
        vbH,
        scale,
        spanFt: Math.max(worldW, worldH),
        mapPt(p) {
          return {
            x: svgCx + (p.x - cx) * scale,
            y: svgCy - (p.y - cy) * scale
          };
        }
      };
    }


    /* --- Drafted site-plan renderer (Gemini Neon restyle) --- */
/* Pacific Pro Group drafted architectural site-plan renderer, tables, and concept massing helpers */

function cleanCopyText(str) {
  if (str == null) return '';
  return String(str)
    .replace(/(\d)\s*[\u2013\u2014]\s*(\d)/g, '$1 to $2')
    .replace(/\s*[\u2013\u2014]\s*/g, ' - ')
    .trim();
}

function fmtFtIn(ft, opts) {
  const v = Number(ft);
  if (!isFinite(v) || v <= 0) return '';
  const totalIn = Math.round(v * 12);
  const wholeFt = Math.floor(totalIn / 12);
  const remIn = totalIn % 12;
  if (opts && opts.compact) {
    return remIn === 0 ? `${wholeFt}'` : `${wholeFt}'-${remIn}"`;
  }
  return `${wholeFt}'-${remIn}"`;
}

function getRunUid(suffix) {
  const base = (typeof state !== 'undefined' && state && state.runId != null)
    ? String(state.runId)
    : '1';
  return `${suffix}_${base}`.replace(/[^a-zA-Z0-9_-]/g, '_');
}

function clampVal(v, lo, hi) {
  if (hi < lo) return (lo + hi) * 0.5;
  return Math.max(lo, Math.min(hi, v));
}

function normalizeDraftAngle(deg) {
  let a = ((deg + 180) % 360 + 360) % 360 - 180;
  if (a > 89) a -= 180;
  else if (a <= -91) a += 180;
  return a;
}

function extractStreetName(study) {
  const raw = (study && study.geocode && study.geocode.matchedAddress)
    || (study && study.parcel && study.parcel.meta && study.parcel.meta.situs)
    || '';
  if (!raw) return 'FRONT STREET';
  let line = String(raw).split(',')[0].trim();
  const streetNum = study && study.geocode && study.geocode.streetNum;
  if (streetNum) {
    const escaped = String(streetNum).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    line = line.replace(new RegExp('^\\s*' + escaped + '[A-Za-z]?\\s+'), '');
  }
  line = line.replace(/^\s*\d+[A-Za-z]?(?:\s*-\s*\d+[A-Za-z]?)?\s+/, '');
  line = line.replace(/\s+(?:APT|UNIT|STE|SUITE|BLDG|#)\s*\S+.*$/i, '');
  line = cleanCopyText(line).toUpperCase();
  if (!/[A-Z]{2,}/.test(line)) return 'FRONT STREET';
  if (line.length > 34) line = line.slice(0, 34).trim();
  return line;
}

function extractCityFooter(study) {
  const raw = (study && study.geocode && study.geocode.city)
    || (study && study.parcel && study.parcel.meta && study.parcel.meta.city)
    || '';
  const city = cleanCopyText(raw).toUpperCase();
  return city ? `${city} | WA` : 'GREATER SEATTLE | WA';
}

function getProposedSheetTitle(optimized) {
  const t = optimized && optimized.type;
  if (t === 'addition') return 'PROPOSED ADDITION';
  if (t === 'second-story') return 'PROPOSED SECOND STORY';
  if (t === 'adu') return 'PROPOSED ADU';
  return 'PRELIMINARY SITE PLAN';
}

function getConceptSheetTitle(optimized) {
  const t = optimized && optimized.type;
  if (t === 'addition') return 'ADDITION CONCEPT';
  if (t === 'second-story') return 'SECOND STORY CONCEPT';
  if (t === 'adu') return 'ADU CONCEPT';
  return 'EXISTING MASSING';
}

function formatBudgetRange(optimized) {
  if (!optimized || (optimized.type !== 'addition' && optimized.type !== 'second-story')) return '';
  const cr = optimized.costRange;
  let out = '';
  if (typeof cr === 'string' && cr.trim()) {
    out = cr.trim();
  } else if (cr && typeof cr === 'object') {
    if (typeof fmtCostRange === 'function') {
      try {
        const res = fmtCostRange(cr);
        if (typeof res === 'string' && res.trim() && !/NaN|undefined/i.test(res)) {
          out = res.trim();
        }
      } catch (e) {}
    }
    if (!out) {
      const lo = Number(cr.low != null ? cr.low : (cr.min != null ? cr.min : cr[0]));
      const hi = Number(cr.high != null ? cr.high : (cr.max != null ? cr.max : cr[1]));
      if (lo > 0 && hi > 0) {
        out = `$${fmtNum(Math.round(lo))} to $${fmtNum(Math.round(hi))}`;
      }
    }
  } else if (Number(optimized.areaSqFt) > 0) {
    const lo = Math.round((Number(optimized.areaSqFt) * 400) / 1000) * 1000;
    const hi = Math.round((Number(optimized.areaSqFt) * 700) / 1000) * 1000;
    out = `$${fmtNum(lo)} to $${fmtNum(hi)}`;
  }
  return cleanCopyText(out);
}

function getLotAreaSqFt(study) {
  const p = study && study.parcel;
  if (!p) return 0;
  if (Number(p.areaSqFt) > 0) return Number(p.areaSqFt);
  if (p.meta && Number(p.meta.assessorLotSqFt) > 0) return Number(p.meta.assessorLotSqFt);
  return 0;
}

function getCoveragePctNumber(standards) {
  if (!standards || standards.coveragePct == null) return null;
  const v = Number(standards.coveragePct);
  if (!isFinite(v) || v <= 0) return null;
  return v <= 1 ? v * 100 : v;
}

function getAccessoryAreaSqFt(buildings) {
  if (!buildings || !buildings.found || !Array.isArray(buildings.all) || buildings.all.length <= 1) return 0;
  let sum = 0;
  for (let i = 1; i < buildings.all.length; i++) {
    sum += Number(buildings.all[i] && buildings.all[i].areaSqFt) || 0;
  }
  if (sum <= 0 && Number(buildings.totalAreaSqFt) > Number(buildings.primaryAreaSqFt)) {
    sum = Number(buildings.totalAreaSqFt) - Number(buildings.primaryAreaSqFt);
  }
  return Math.max(0, sum);
}

function pointInPoly(pt, poly) {
  if (!pt || !Array.isArray(poly) || poly.length < 3) return false;
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const xi = poly[i].x, yi = poly[i].y;
    const xj = poly[j].x, yj = poly[j].y;
    const hit = ((yi > pt.y) !== (yj > pt.y))
      && (pt.x < ((xj - xi) * (pt.y - yi)) / ((yj - yi) || 1e-9) + xi);
    if (hit) inside = !inside;
  }
  return inside;
}

function polyAreaAbs(poly) {
  if (!Array.isArray(poly) || poly.length < 3) return 0;
  let s = 0;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    s += (poly[j].x * poly[i].y) - (poly[i].x * poly[j].y);
  }
  return Math.abs(s) * 0.5;
}

function polySvgBBox(poly, mapFn) {
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  for (let i = 0; i < poly.length; i++) {
    const p = mapFn(poly[i]);
    if (p.x < minX) minX = p.x;
    if (p.x > maxX) maxX = p.x;
    if (p.y < minY) minY = p.y;
    if (p.y > maxY) maxY = p.y;
  }
  return {
    minX, maxX, minY, maxY,
    w: Math.max(0, maxX - minX),
    h: Math.max(0, maxY - minY),
    cx: (minX + maxX) * 0.5,
    cy: (minY + maxY) * 0.5
  };
}

function getOrientedBounds(poly, knownAreaSqFt) {
  if (!Array.isArray(poly) || poly.length < 3) return null;
  const pts = [];
  for (let i = 0; i < poly.length; i++) {
    const p = poly[i];
    const prev = pts[pts.length - 1];
    if (!prev || Math.hypot(p.x - prev.x, p.y - prev.y) > 1e-3) {
      pts.push({ x: p.x, y: p.y });
    }
  }
  if (pts.length > 2 && Math.hypot(pts[0].x - pts[pts.length - 1].x, pts[0].y - pts[pts.length - 1].y) < 1e-3) {
    pts.pop();
  }
  if (pts.length < 3) return null;

  let sx4 = 0, cx4 = 0, perim = 0;
  for (let i = 0; i < pts.length; i++) {
    const a = pts[i];
    const b = pts[(i + 1) % pts.length];
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const len = Math.hypot(dx, dy);
    if (len < 1e-3) continue;
    const ang = Math.atan2(dy, dx);
    sx4 += len * Math.sin(4 * ang);
    cx4 += len * Math.cos(4 * ang);
    perim += len;
  }
  if (perim < 1e-3) return null;
  const theta = Math.atan2(sx4, cx4) / 4;
  const u = { x: Math.cos(theta), y: Math.sin(theta) };
  const v = { x: -Math.sin(theta), y: Math.cos(theta) };

  let uMin = Infinity, uMax = -Infinity, vMin = Infinity, vMax = -Infinity;
  for (let i = 0; i < pts.length; i++) {
    const pu = pts[i].x * u.x + pts[i].y * u.y;
    const pv = pts[i].x * v.x + pts[i].y * v.y;
    if (pu < uMin) uMin = pu;
    if (pu > uMax) uMax = pu;
    if (pv < vMin) vMin = pv;
    if (pv > vMax) vMax = pv;
  }

  let alignedPerim = 0;
  for (let i = 0; i < pts.length; i++) {
    const a = pts[i];
    const b = pts[(i + 1) % pts.length];
    const len = Math.hypot(b.x - a.x, b.y - a.y);
    if (len < 1e-3) continue;
    const ang = Math.atan2(b.y - a.y, b.x - a.x);
    if (Math.abs(Math.sin(2 * (ang - theta))) <= 0.41) {
      alignedPerim += len;
    }
  }

  const uLen = uMax - uMin;
  const vLen = vMax - vMin;
  const obbArea = uLen * vLen;
  const area = Number(knownAreaSqFt) > 0 ? Number(knownAreaSqFt) : polyAreaAbs(pts);
  const fillRatio = obbArea > 0 ? area / obbArea : 0;
  const alignedFrac = alignedPerim / perim;
  const isRectilinear = fillRatio >= 0.72 && alignedFrac >= 0.75 && uLen >= 6 && vLen >= 6;

  const mkCorner = (cu, cv) => ({
    x: u.x * cu + v.x * cv,
    y: u.y * cu + v.y * cv
  });
  const c00 = mkCorner(uMin, vMin);
  const c10 = mkCorner(uMax, vMin);
  const c11 = mkCorner(uMax, vMax);
  const c01 = mkCorner(uMin, vMax);

  return {
    u, v, uLen, vLen, isRectilinear, fillRatio, alignedFrac,
    uFaces: [
      { a: c00, b: c10, len: uLen, mid: mkCorner((uMin + uMax) * 0.5, vMin), outNormal: { x: -v.x, y: -v.y } },
      { a: c01, b: c11, len: uLen, mid: mkCorner((uMin + uMax) * 0.5, vMax), outNormal: { x: v.x, y: v.y } }
    ],
    vFaces: [
      { a: c10, b: c11, len: vLen, mid: mkCorner(uMax, (vMin + vMax) * 0.5), outNormal: { x: u.x, y: u.y } },
      { a: c00, b: c01, len: vLen, mid: mkCorner(uMin, (vMin + vMax) * 0.5), outNormal: { x: -u.x, y: -u.y } }
    ]
  };
}

function mapOutNormalSvg(originWorld, outNormalWorld, mapFn) {
  const p0 = mapFn(originWorld);
  const p1 = mapFn({ x: originWorld.x + outNormalWorld.x, y: originWorld.y + outNormalWorld.y });
  const dx = p1.x - p0.x;
  const dy = p1.y - p0.y;
  const d = Math.hypot(dx, dy) || 1;
  return { x: dx / d, y: dy / d };
}

function makeLabelGuard(bounds) {
  const placed = [];
  function estimateBox(cx, cy, w, h, angleDeg) {
    const rad = (angleDeg || 0) * Math.PI / 180;
    const hw = Math.abs(Math.cos(rad)) * (w * 0.5) + Math.abs(Math.sin(rad)) * (h * 0.5) + 2;
    const hh = Math.abs(Math.sin(rad)) * (w * 0.5) + Math.abs(Math.cos(rad)) * (h * 0.5) + 2;
    return { x1: cx - hw, y1: cy - hh, x2: cx + hw, y2: cy + hh, hw, hh };
  }
  function overlaps(box) {
    for (let i = 0; i < placed.length; i++) {
      const b = placed[i];
      if (box.x1 < b.x2 && box.x2 > b.x1 && box.y1 < b.y2 && box.y2 > b.y1) return true;
    }
    return false;
  }
  function clampPos(cx, cy, w, h, angleDeg) {
    const b = estimateBox(cx, cy, w, h, angleDeg);
    return {
      x: clampVal(cx, bounds.minX + b.hw, bounds.maxX - b.hw),
      y: clampVal(cy, bounds.minY + b.hh, bounds.maxY - b.hh)
    };
  }
  function reserve(box) {
    placed.push(box);
  }
  return { estimateBox, overlaps, clampPos, reserve };
}

function drawDimension(pA, pB, outSvg, label, opts) {
  const o = opts || {};
  const offsetPx = o.offsetPx != null ? o.offsetPx : 14;
  const segLen = Math.hypot(pB.x - pA.x, pB.y - pA.y);
  if (segLen < 12 || !label) return '';

  const extStart = 3;
  const extEnd = offsetPx + 4.5;
  const a0 = { x: pA.x + outSvg.x * extStart, y: pA.y + outSvg.y * extStart };
  const a1 = { x: pA.x + outSvg.x * extEnd, y: pA.y + outSvg.y * extEnd };
  const b0 = { x: pB.x + outSvg.x * extStart, y: pB.y + outSvg.y * extStart };
  const b1 = { x: pB.x + outSvg.x * extEnd, y: pB.y + outSvg.y * extEnd };

  const dA = { x: pA.x + outSvg.x * offsetPx, y: pA.y + outSvg.y * offsetPx };
  const dB = { x: pB.x + outSvg.x * offsetPx, y: pB.y + outSvg.y * offsetPx };

  const tickHalf = 4.0;
  const tA0 = { x: dA.x - outSvg.x * tickHalf, y: dA.y - outSvg.y * tickHalf };
  const tA1 = { x: dA.x + outSvg.x * tickHalf, y: dA.y + outSvg.y * tickHalf };
  const tB0 = { x: dB.x - outSvg.x * tickHalf, y: dB.y - outSvg.y * tickHalf };
  const tB1 = { x: dB.x + outSvg.x * tickHalf, y: dB.y + outSvg.y * tickHalf };

  const mid = { x: (dA.x + dB.x) * 0.5, y: (dA.y + dB.y) * 0.5 };
  const angle = normalizeDraftAngle(Math.atan2(dB.y - dA.y, dB.x - dA.x) * 180 / Math.PI);
  const rad = angle * Math.PI / 180;
  const upVec = { x: Math.sin(rad), y: -Math.cos(rad) };

  const fontSize = segLen < 38 ? 7.4 : (o.fontSize || 8.6);
  const labelPt = { x: mid.x + upVec.x * 3.8, y: mid.y + upVec.y * 3.8 };
  const parts = [];

  parts.push('<g class="dim-string">');
  parts.push(`<line x1="${a0.x.toFixed(1)}" y1="${a0.y.toFixed(1)}" x2="${a1.x.toFixed(1)}" y2="${a1.y.toFixed(1)}" stroke="#4a4a4a" stroke-width="0.65"/>`);
  parts.push(`<line x1="${b0.x.toFixed(1)}" y1="${b0.y.toFixed(1)}" x2="${b1.x.toFixed(1)}" y2="${b1.y.toFixed(1)}" stroke="#4a4a4a" stroke-width="0.65"/>`);
  parts.push(`<line x1="${dA.x.toFixed(1)}" y1="${dA.y.toFixed(1)}" x2="${dB.x.toFixed(1)}" y2="${dB.y.toFixed(1)}" stroke="#222222" stroke-width="0.8"/>`);
  parts.push(`<line x1="${tA0.x.toFixed(1)}" y1="${tA0.y.toFixed(1)}" x2="${tA1.x.toFixed(1)}" y2="${tA1.y.toFixed(1)}" stroke="#161616" stroke-width="1.25"/>`);
  parts.push(`<line x1="${tB0.x.toFixed(1)}" y1="${tB0.y.toFixed(1)}" x2="${tB1.x.toFixed(1)}" y2="${tB1.y.toFixed(1)}" stroke="#161616" stroke-width="1.25"/>`);
  parts.push(
    `<text x="${labelPt.x.toFixed(1)}" y="${labelPt.y.toFixed(1)}" transform="rotate(${angle.toFixed(1)} ${labelPt.x.toFixed(1)} ${labelPt.y.toFixed(1)})" ` +
    `text-anchor="middle" font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="${fontSize}" font-weight="600" ` +
    `fill="#1a1a1a" paint-order="stroke fill" stroke="#ffffff" stroke-width="3" stroke-linejoin="round">${esc(label)}</text>`
  );

  if (o.subLabel && segLen >= 42) {
    const subPt = { x: mid.x - upVec.x * 8.6, y: mid.y - upVec.y * 8.6 };
    parts.push(
      `<text x="${subPt.x.toFixed(1)}" y="${subPt.y.toFixed(1)}" transform="rotate(${angle.toFixed(1)} ${subPt.x.toFixed(1)} ${subPt.y.toFixed(1)})" ` +
      `text-anchor="middle" font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="6.8" font-weight="600" letter-spacing="0.08em" ` +
      `fill="#4d4d4d" paint-order="stroke fill" stroke="#ffffff" stroke-width="2.6" stroke-linejoin="round">${esc(o.subLabel)}</text>`
    );
  }
  parts.push('</g>');
  return parts.join('');
}

function drawCivilNorthArrow(cx, cy, r) {
  const R = r || 11.5;
  const cross = R + 2.5;
  const tipN = -(R + 2.5);
  const tipS = R * 0.78;
  const halfBase = R * 0.24;
  return (
    `<g transform="translate(${cx.toFixed(1)}, ${cy.toFixed(1)})" aria-label="North arrow">` +
      `<circle cx="0" cy="0" r="${R.toFixed(1)}" fill="#ffffff" stroke="#555555" stroke-width="0.9"/>` +
      `<line x1="${(-cross).toFixed(1)}" y1="0" x2="${cross.toFixed(1)}" y2="0" stroke="#7d7d7d" stroke-width="0.65"/>` +
      `<line x1="0" y1="${tipN.toFixed(1)}" x2="0" y2="${cross.toFixed(1)}" stroke="#666666" stroke-width="0.7"/>` +
      `<polygon points="0,${tipN.toFixed(1)} ${halfBase.toFixed(1)},0 ${(-halfBase).toFixed(1)},0" fill="#161616"/>` +
      `<polygon points="0,${tipS.toFixed(1)} ${(halfBase * 0.76).toFixed(1)},0 ${(-halfBase * 0.76).toFixed(1)},0" fill="#ffffff" stroke="#666666" stroke-width="0.7"/>` +
      `<text x="0" y="${(tipN - 2.8).toFixed(1)}" text-anchor="middle" font-family="Montserrat, sans-serif" font-size="6.5" font-weight="600" fill="#333333" letter-spacing="0.06em">N</text>` +
    `</g>`
  );
}

function ppgWordmarkSvg() {
  return (
    `<svg viewBox="0 0 180 76" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Pacific Pro Group LLC">` +
      `<g fill="none" stroke="#1b1b1b" stroke-width="1.3" stroke-linejoin="miter" stroke-linecap="round">` +
        `<path d="M 22 41 L 35 33 L 44 26 L 54 16 L 64 25"/>` +
        `<path d="M 60 28 L 72 19 L 81 12 L 90 5 L 101 15 L 112 25"/>` +
        `<path d="M 109 27 L 117 20 L 124 15 L 136 27 L 146 34 L 158 41"/>` +
      `</g>` +
      `<g fill="#1b1b1b">` +
        `<path d="M 22 41 L 35 33 L 43 32 L 39 38 L 30 39 Z"/>` +
        `<path d="M 54 16 L 64 25 L 58 31 L 61 38 L 51 33 L 49 26 L 53 23 Z"/>` +
        `<path d="M 75 21 L 80 24 L 74 34 L 66 37 L 71 27 Z"/>` +
        `<path d="M 90 5 L 101 15 L 111 24 L 104 33 L 98 28 L 94 37 L 88 28 L 83 34 L 80 25 L 87 19 L 86 13 Z"/>` +
        `<path d="M 111 24 L 117 26 L 114 35 L 107 37 Z"/>` +
        `<path d="M 124 15 L 136 27 L 146 34 L 158 41 L 145 39 L 138 33 L 132 37 L 125 29 L 121 33 L 120 24 Z"/>` +
      `</g>` +
      `<text x="90" y="60" text-anchor="middle" font-family="'Cormorant Garamond', 'Playfair Display', Georgia, 'Times New Roman', serif" font-size="21" font-weight="400" letter-spacing="4.2" fill="#1c1c1c">PACIFIC</text>` +
      `<text x="90" y="72" text-anchor="middle" font-family="'Montserrat', 'Calibri', sans-serif" font-size="6.3" font-weight="500" letter-spacing="2.3" fill="#4f4f4f">PRO GROUP LLC</text>` +
    `</svg>`
  );
}

function selectBestDimFace(faces, mapFn, bounds, avoidPolys, offsetPx) {
  let best = null;
  let bestScore = -Infinity;
  for (let i = 0; i < faces.length; i++) {
    const f = faces[i];
    const pA = mapFn(f.a);
    const pB = mapFn(f.b);
    const segLen = Math.hypot(pB.x - pA.x, pB.y - pA.y);
    if (segLen < 18) continue;
    const outSvg = mapOutNormalSvg(f.mid, f.outNormal, mapFn);
    const testPt = {
      x: (pA.x + pB.x) * 0.5 + outSvg.x * (offsetPx + 6),
      y: (pA.y + pB.y) * 0.5 + outSvg.y * (offsetPx + 6)
    };
    const testWorld = {
      x: f.mid.x + f.outNormal.x * 6,
      y: f.mid.y + f.outNormal.y * 6
    };

    let score = 0;
    const marginX = Math.min(testPt.x - bounds.minX, bounds.maxX - testPt.x);
    const marginY = Math.min(testPt.y - bounds.minY, bounds.maxY - testPt.y);
    const minMargin = Math.min(marginX, marginY);
    if (minMargin < 12) score -= 500;
    else score += Math.min(minMargin, 60);

    // Prefer faces pointing away from other structures
    for (let k = 0; k < avoidPolys.length; k++) {
      const poly = avoidPolys[k];
      if (!poly || poly.length < 3) continue;
      if (pointInPoly(testWorld, poly)) {
        score -= 400;
      } else {
        const c = polygonCentroid(poly);
        const dist = Math.hypot(testWorld.x - c.x, testWorld.y - c.y);
        score += Math.min(dist, 40) * 1.4;
      }
    }

    // Gentle architectural preference for bottom/right faces when otherwise equal
    score += outSvg.y * 8 + outSvg.x * 6;

    if (score > bestScore) {
      bestScore = score;
      best = { face: f, pA, pB, outSvg, segLen };
    }
  }
  return best;
}

function renderMultilineLabel(cx, cy, lines, opts) {
  const o = opts || {};
  const fontSize = o.fontSize || 9.2;
  const lineH = o.lineH || (fontSize * 1.24);
  const startY = cy - ((lines.length - 1) * lineH) * 0.5 + fontSize * 0.34;
  const family = o.fontFamily || "Montserrat, 'Calibri', sans-serif";
  const weight = o.fontWeight || '600';
  const fill = o.fill || '#161616';
  const letterSpacing = o.letterSpacing || '0.07em';
  const halo = o.halo != null ? o.halo : 3.4;

  const out = [];
  for (let i = 0; i < lines.length; i++) {
    const item = typeof lines[i] === 'object' ? lines[i] : { text: lines[i] };
    const y = startY + i * lineH;
    const fs = item.fontSize || fontSize;
    const fw = item.fontWeight || weight;
    const fl = item.fill || fill;
    out.push(
      `<text x="${cx.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="middle" font-family="${family}" ` +
      `font-size="${fs}" font-weight="${fw}" letter-spacing="${letterSpacing}" fill="${fl}" ` +
      `paint-order="stroke fill" stroke="#ffffff" stroke-width="${halo}" stroke-linejoin="round">${esc(item.text)}</text>`
    );
  }
  return out.join('');
}

function selectRoleEdges(envelope) {
  const edges = (envelope && Array.isArray(envelope.edges)) ? envelope.edges : [];
  const chosen = [];

  // Front edge
  const frontCandidates = edges.filter((e) => e && e.role === 'front').sort((a, b) => (b.len || 0) - (a.len || 0));
  const frontEdge = (envelope && envelope.frontEdge) || frontCandidates[0] || null;
  if (frontEdge) chosen.push(frontEdge);

  // Rear edge (longest)
  const rearCandidates = edges.filter((e) => e && e.role === 'rear' && (e.len || 0) >= 10)
    .sort((a, b) => (b.len || 0) - (a.len || 0));
  if (rearCandidates[0]) chosen.push(rearCandidates[0]);

  // Side edges (up to 2 opposite sides)
  const sideCandidates = edges.filter((e) => e && e.role === 'side' && (e.len || 0) >= 10)
    .sort((a, b) => (b.len || 0) - (a.len || 0));
  if (sideCandidates[0]) {
    const s1 = sideCandidates[0];
    chosen.push(s1);
    for (let i = 1; i < sideCandidates.length; i++) {
      const s2 = sideCandidates[i];
      const dot = (s1.outNormal.x * s2.outNormal.x) + (s1.outNormal.y * s2.outNormal.y);
      if (dot < -0.25) {
        chosen.push(s2);
        break;
      }
    }
  }

  return { frontEdge, roleEdges: chosen };
}


/* --- v8: existing site features, slope shading, contours, spot elevations and downhill arrow on the site plan --- */
const SITE_STYLE = {
  driveway: { fill: '#e4e1dc', stroke: '#8c877f', pat: 'pave' },
  paved: { fill: '#e4e1dc', stroke: '#8c877f', pat: 'pave' },
  walk: { fill: '#ecebe7', stroke: '#9b978f', pat: null },
  patio: { fill: '#ecebe7', stroke: '#8c877f', pat: 'grid' },
  court: { fill: '#ecebe7', stroke: '#8c877f', pat: null },
  gravel: { fill: '#f1eee8', stroke: '#b3ada3', pat: 'dots' },
  deck: { fill: '#f6f0e6', stroke: '#7a6a55', pat: 'plank' },
  pool: { fill: '#e3edf1', stroke: '#4f6f7a', pat: null },
  trees: { fill: '#e6eee1', stroke: '#7f9a76', pat: 'leaf' },
  shrub: { fill: '#f1f5ee', stroke: '#a9bba2', pat: null },
  water: { fill: '#e3edf1', stroke: '#6b8a94', pat: null },
  hard: { fill: '#e4e1dc', stroke: 'none', pat: 'pave' }
};
function sitePatternDefs(uid) {
  return (
    `<pattern id="pave_${uid}" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="#e4e1dc"/><circle cx="1.5" cy="1.5" r="0.45" fill="#a39d93"/><circle cx="4.5" cy="4.2" r="0.4" fill="#b2ada4"/></pattern>` +
    `<pattern id="grid_${uid}" width="7" height="7" patternUnits="userSpaceOnUse"><rect width="7" height="7" fill="#ecebe7"/><path d="M0 0H7M0 0V7" stroke="#c2bdb4" stroke-width="0.5"/></pattern>` +
    `<pattern id="dots_${uid}" width="5" height="5" patternUnits="userSpaceOnUse"><rect width="5" height="5" fill="#f1eee8"/><circle cx="2.5" cy="2.5" r="0.55" fill="#b8b1a6"/></pattern>` +
    `<pattern id="plank_${uid}" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(0)"><rect width="4" height="4" fill="#f6f0e6"/><path d="M0 3.6H4" stroke="#b9a68b" stroke-width="0.55"/></pattern>` +
    `<pattern id="leaf_${uid}" width="9" height="9" patternUnits="userSpaceOnUse"><rect width="9" height="9" fill="#e6eee1"/><path d="M2 3.2a1.6 1.6 0 1 1 3.2 0M5.5 7.6a1.6 1.6 0 1 1 3.2 0" fill="none" stroke="#9db394" stroke-width="0.55"/></pattern>`
  );
}
function ringsPath(rings, mapPt) {
  return rings.map((r) => 'M' + r.map((p) => { const q = mapPt(p); return `${q.x.toFixed(1)},${q.y.toFixed(1)}`; }).join('L') + 'Z').join('');
}
function siteFillFor(key, uid) {
  const st = SITE_STYLE[key];
  if (!st) return null;
  return st.pat ? `url(#${st.pat}_${uid})` : st.fill;
}

function renderSiteLayers(study, mapPt, scale, uid, mode, guard, bounds) {
  const out = { defs: sitePatternDefs(uid), under: [], labels: [], dims: [], legend: {} };
  const parcel = study && study.parcel;
  if (!parcel || !parcel.found) return out;
  const cover = study.siteCover;
  const lidar = study.lidar;
  const clipId = `lotclip_${uid}`;
  out.defs += `<clipPath id="${clipId}"><path d="${ringsPath([parcel.polygon], mapPt)}"/></clipPath>`;
  const g = [];
  const weak = mode === 'optimized';
  // 1. land cover (polygons) or county rasters
  if (cover && cover.ok && cover.method === 'polygons') {
    const order = ['yard', 'shrub', 'trees', 'gravel', 'driveway', 'paved', 'walk', 'patio', 'court', 'pool', 'water', 'deck'];
    const byKey = {};
    for (const f of cover.features) {
      const key = LANDCOVER_GROUPS[f.cat].key;
      if (key === 'roof' || key === 'yard' || key === 'bare') continue;
      (byKey[key] = byKey[key] || []).push(f);
    }
    for (const key of order) {
      if (!byKey[key]) continue;
      const fill = siteFillFor(key, uid);
      const st = SITE_STYLE[key];
      const d = byKey[key].map((f) => ringsPath(f.rings, mapPt)).join('');
      g.push(`<path d="${d}" fill="${fill}" fill-rule="evenodd" stroke="${st.stroke}" stroke-width="${key === 'trees' || key === 'shrub' ? 0.5 : 0.7}" ${key === 'trees' ? 'stroke-dasharray="2 1.6"' : ''} opacity="${weak ? 0.75 : 1}"/>`);
      out.legend[key] = true;
    }
    // other roofed structures that the building outline layers missed
    for (const o of cover.otherStructures || []) {
      out.under.push({ kind: 'structure', polygon: o.polygon, areaSqFt: o.areaSqFt });
    }
  } else if (cover && cover.ok && cover.method === 'raster') {
    const rect = (r) => {
      const a = mapPt({ x: r.x0, y: r.y0 }), b = mapPt({ x: r.x1, y: r.y1 });
      return `M${a.x.toFixed(1)},${a.y.toFixed(1)}H${b.x.toFixed(1)}V${b.y.toFixed(1)}H${a.x.toFixed(1)}Z`;
    };
    if (cover.canopyRuns && cover.canopyRuns.length) {
      g.push(`<path d="${cover.canopyRuns.map(rect).join('')}" fill="url(#leaf_${uid})" stroke="none" opacity="${weak ? 0.75 : 0.95}"/>`);
      out.legend.trees = true;
    }
    if (cover.hardRuns && cover.hardRuns.length) {
      g.push(`<path d="${cover.hardRuns.map(rect).join('')}" fill="url(#pave_${uid})" stroke="none" opacity="${weak ? 0.8 : 1}"/>`);
      out.legend.hard = true;
    }
  }
  // 2. slope shading from the elevation raster (25% and steeper)
  if (lidar && lidar.ok && lidar.dem && lidar.slopeGrid) {
    const dem = lidar.dem;
    const runs = { s25: [], s40: [] };
    for (let r = 0; r < dem.h; r++) {
      let cur = null, curK = null;
      const flush = () => { if (cur) runs[curK].push(cur); cur = null; curK = null; };
      for (let c = 0; c < dem.w; c++) {
        const s = lidar.slopeGrid[r * dem.w + c];
        const k = !Number.isFinite(s) ? null : (s >= 40 ? 's40' : (s >= 25 ? 's25' : null));
        if (k && k === curK) { cur.c1 = c; continue; }
        flush();
        if (k) { cur = { r, c0: c, c1: c }; curK = k; }
      }
      flush();
    }
    const rr = (o) => {
      const p0 = dem.cellXY(o.c0, o.r), p1 = dem.cellXY(o.c1, o.r);
      const a = mapPt({ x: p0.x - dem.cx / 2, y: p0.y + dem.cy / 2 }), b = mapPt({ x: p1.x + dem.cx / 2, y: p1.y - dem.cy / 2 });
      return `M${a.x.toFixed(1)},${a.y.toFixed(1)}H${b.x.toFixed(1)}V${b.y.toFixed(1)}H${a.x.toFixed(1)}Z`;
    };
    if (runs.s25.length) { g.push(`<path d="${runs.s25.map(rr).join('')}" fill="#d9a35a" fill-opacity="0.28"/>`); out.legend.s25 = true; }
    if (runs.s40.length) { g.push(`<path d="${runs.s40.map(rr).join('')}" fill="#a84434" fill-opacity="0.30"/>`); out.legend.s40 = true; }
  }
  // 3. contours
  const ct = study.contours;
  const labelCands = [];
  if (ct && ct.lines && ct.lines.length) {
    const iv = ct.intervalFt;
    const idx = iv * 5;
    const minor = [], major = [];
    for (const ln of ct.lines) {
      const isMajor = Math.abs(ln.elevFt / idx - Math.round(ln.elevFt / idx)) < 1e-6 || ct.lines.length <= 6;
      const d = 'M' + ln.points.map((p) => { const q = mapPt(p); return `${q.x.toFixed(1)},${q.y.toFixed(1)}`; }).join('L');
      (isMajor ? major : minor).push(d);
      if (ln.lengthFt * scale > 50) labelCands.push({ ln, isMajor });
    }
    if (minor.length) g.push(`<path d="${minor.join('')}" fill="none" stroke="#6f6a62" stroke-width="0.75" stroke-dasharray="3.2 1.6"/>`);
    if (major.length) g.push(`<path d="${major.join('')}" fill="none" stroke="#3f3b35" stroke-width="1.1" stroke-dasharray="6 2"/>`);
    out.legend.contour = iv;
  }
  out.base = `<g clip-path="url(#${clipId})">${g.join('')}</g>`;
  out.annotate = () => {
  // contour labels (inside the lot, clear of other labels)
  const inLot = (p) => pointInPolygon(p, parcel.polygon);
  let placed = 0;
  labelCands.sort((a, b) => (b.isMajor - a.isMajor) || (b.ln.lengthFt - a.ln.lengthFt));
  const usedElev = new Set();
  for (const cand of labelCands) {
    if (placed >= 6) break;
    if (usedElev.has(cand.ln.elevFt)) continue;
    const pts = cand.ln.points;
    for (const t of [0.5, 0.3, 0.7]) {
      const k = Math.max(1, Math.min(pts.length - 2, Math.floor(pts.length * t)));
      const p = pts[k], q = pts[k + 1] || pts[k - 1];
      if (!inLot(p)) continue;
      const a = mapPt(p), b = mapPt(q);
      const ang = normalizeDraftAngle(Math.atan2(b.y - a.y, b.x - a.x) * 180 / Math.PI);
      const txt = `${Math.round(cand.ln.elevFt)}'`;
      const box = guard.estimateBox(a.x, a.y, txt.length * 4.6 + 4, 9, ang);
      if (guard.overlaps(box)) continue;
      if ((study.buildings && study.buildings.found ? study.buildings.all : []).some((bd) => pointInPoly(p, bd.polygon))) continue;
      guard.reserve(box);
      out.labels.push(`<text x="${a.x.toFixed(1)}" y="${a.y.toFixed(1)}" transform="rotate(${ang.toFixed(1)} ${a.x.toFixed(1)} ${a.y.toFixed(1)})" text-anchor="middle" dominant-baseline="central" font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="7" font-weight="600" fill="#4d4d4d" paint-order="stroke fill" stroke="#ffffff" stroke-width="2.6">${esc(txt)}</text>`);
      placed++; usedElev.add(cand.ln.elevFt);
      break;
    }
  }
  // 4. spot elevations at the high and low points
  if (lidar && lidar.ok && lidar.highPt && lidar.lowPt && lidar.fallFt >= 0.8) {
    for (const [pt, tag] of [[lidar.highPt, 'HIGH'], [lidar.lowPt, 'LOW']]) {
      const a = mapPt(pt);
      const txt = `EL. ${Math.round(pt.elevFt)}'`;
      let lx = a.x + 6, anchor = 'start';
      if (lx + txt.length * 4.8 > bounds.maxX) { lx = a.x - 6; anchor = 'end'; }
      const box = guard.estimateBox(anchor === 'start' ? lx + txt.length * 2.4 : lx - txt.length * 2.4, a.y - 5, txt.length * 4.9, 9, 0);
      out.dims.push(`<g aria-label="Spot elevation ${tag.toLowerCase()} point"><line x1="${(a.x - 3).toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${(a.x + 3).toFixed(1)}" y2="${a.y.toFixed(1)}" stroke="#222" stroke-width="0.9"/><line x1="${a.x.toFixed(1)}" y1="${(a.y - 3).toFixed(1)}" x2="${a.x.toFixed(1)}" y2="${(a.y + 3).toFixed(1)}" stroke="#222" stroke-width="0.9"/></g>`);
      if (!guard.overlaps(box)) {
        guard.reserve(box);
        out.labels.push(`<text x="${lx.toFixed(1)}" y="${(a.y - 3.5).toFixed(1)}" text-anchor="${anchor}" font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="7.2" font-weight="700" fill="#222" paint-order="stroke fill" stroke="#ffffff" stroke-width="2.6">${esc(txt)}</text>`);
      }
    }
    out.legend.spot = true;
  }
  // 5. downhill arrow in the most open spot of the lot
  if (lidar && lidar.ok && lidar.downhillVec) {
    const bb = parcel.bboxLocal;
    const blds = (study.buildings && study.buildings.found ? study.buildings.all : []).map((b) => b.polygon);
    const extra = (study.optimized && Array.isArray(study.optimized.polygon) && mode === 'optimized') ? [study.optimized.polygon] : [];
    let best = null;
    const stepF = Math.max(4, Math.min(bb.width, bb.height) / 14);
    for (let y = bb.minY + stepF; y < bb.maxY; y += stepF) for (let x = bb.minX + stepF; x < bb.maxX; x += stepF) {
      const p = { x, y };
      if (!pointInPolygon(p, parcel.polygon)) continue;
      let d = pointToPolygonDist(p, parcel.polygon);
      for (const poly of blds.concat(extra)) { if (pointInPolygon(p, poly)) { d = -1; break; } d = Math.min(d, pointToPolygonDist(p, poly)); }
      const a = mapPt(p);
      const box = guard.estimateBox(a.x, a.y + 8, 62, 30, 0);
      if (d > 0 && !guard.overlaps(box) && (!best || d > best.d)) best = { p, d, a, box };
    }
    let spot = (best && best.d * scale >= 12) ? { a: best.a, box: best.box, L: Math.min(26, Math.max(16, best.d * scale * 0.9)) } : null;
    if (!spot) {
      // Small or full lots: set the arrow just outside the lot on its downhill side.
      const v0 = lidar.downhillVec;
      const c = { x: (bb.minX + bb.maxX) / 2, y: (bb.minY + bb.maxY) / 2 };
      const half = Math.abs(v0.x) * bb.width / 2 + Math.abs(v0.y) * bb.height / 2;
      for (const px of [22, 32, 44]) {
        const q = { x: c.x + v0.x * (half + px / scale), y: c.y + v0.y * (half + px / scale) };
        const a = mapPt(q);
        if (a.x < bounds.minX + 34 || a.x > bounds.maxX - 34 || a.y < bounds.minY + 14 || a.y > bounds.maxY - 22) continue;
        const box = guard.estimateBox(a.x, a.y + 8, 62, 30, 0);
        if (!guard.overlaps(box)) { spot = { a, box, L: 18 }; break; }
      }
    }
    if (spot) {
      best = spot;
      const v = lidar.downhillVec; // local ft unit vector, y north
      const L = spot.L;
      const dx = v.x * L, dy = -v.y * L;
      const x0 = best.a.x - dx / 2, y0 = best.a.y - dy / 2, x1 = best.a.x + dx / 2, y1 = best.a.y + dy / 2;
      const ang = Math.atan2(dy, dx);
      const hx = (t) => (x1 - 5 * Math.cos(ang + t)).toFixed(1), hy = (t) => (y1 - 5 * Math.sin(ang + t)).toFixed(1);
      guard.reserve(best.box);
      out.dims.push(`<g aria-label="Downhill direction"><line x1="${x0.toFixed(1)}" y1="${y0.toFixed(1)}" x2="${x1.toFixed(1)}" y2="${y1.toFixed(1)}" stroke="#7a4a1f" stroke-width="1.3"/><polygon points="${x1.toFixed(1)},${y1.toFixed(1)} ${hx(0.45)},${hy(0.45)} ${hx(-0.45)},${hy(-0.45)}" fill="#7a4a1f"/></g>`);
      const ly = Math.max(y0, y1) + 9;
      out.labels.push(`<text x="${best.a.x.toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="middle" font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="6.8" font-weight="700" letter-spacing="0.06em" fill="#5b3a1a" paint-order="stroke fill" stroke="#ffffff" stroke-width="2.6">DOWNHILL, ${esc(fmtNum(lidar.fallFt, 0))} FT FALL</text>`);
      out.legend.downhill = true;
    }
  }
  // 6. feature callouts (driveway, deck, patio, pool) on the existing sheet
  if (mode === 'current' && cover && cover.ok && cover.method === 'polygons') {
    const names = { driveway: 'EXISTING DRIVEWAY', deck: 'EXISTING DECK', patio: 'EXISTING PATIO', pool: 'EXISTING POOL', court: 'SPORT COURT' };
    const done = {};
    const feats = cover.features.filter((f) => names[LANDCOVER_GROUPS[f.cat].key]).map((f) => {
      const ring = f.rings[0];
      return { f, key: LANDCOVER_GROUPS[f.cat].key, area: Math.abs(ringSignedArea(ring)), ring };
    }).sort((a, b) => b.area - a.area);
    for (const it of feats) {
      if (done[it.key] || it.area < 30) continue;
      // label point: inside both the feature and the lot
      const c = polygonInteriorPoint(it.ring);
      if (!pointInPolygon(c, parcel.polygon)) continue;
      const a = mapPt(c);
      const txt = names[it.key];
      const box = guard.estimateBox(a.x, a.y, txt.length * 4.5, 9, 0);
      if (guard.overlaps(box)) continue;
      guard.reserve(box);
      done[it.key] = true;
      out.labels.push(`<text x="${a.x.toFixed(1)}" y="${(a.y + 2.4).toFixed(1)}" text-anchor="middle" font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="6.6" font-weight="700" letter-spacing="0.05em" fill="#3c3a36" paint-order="stroke fill" stroke="#ffffff" stroke-width="2.4">${esc(txt)}</text>`);
    }
  }
  };
  return out;
}

function renderPlanSvg(mode, study, vp) {
  const parcel = study && study.parcel;
  const buildings = study && study.buildings;
  const envelope = study && study.envelope;
  const optimized = study && study.optimized;
  const standards = (study && study.zoning && study.zoning.standards) || {};
  const setbacks = standards.setbacks || {};

  const vbW = (vp && vp.vbW) || 600;
  const vbH = (vp && vp.vbH) || 460;
  const scale = (vp && vp.scale) || 1;
  const mapPt = (vp && vp.mapPt) || ((p) => p);
  const spanFt = (vp && vp.spanFt) || 100;

  const padX = 24;
  const padTop = 18;
  const padBottom = 54;
  const totalW = vbW + padX * 2;
  const totalH = vbH + padTop + padBottom;
  const uid = getRunUid(`site_${mode}`);

  const bounds = {
    minX: -padX + 10,
    maxX: vbW + padX - 10,
    minY: -padTop + 12,
    maxY: vbH - 8
  };
  const guard = makeLabelGuard(bounds);

  const layerBase = [];
  const layerMass = [];
  const layerDims = [];
  const layerLabels = [];

  const isOptimized = mode === 'optimized';
  let siteLayers = { defs: '', dims: [], labels: [] };
  const hasProposed = Boolean(
    isOptimized && optimized && optimized.type && optimized.type !== 'none' &&
    Array.isArray(optimized.polygon) && optimized.polygon.length >= 3
  );

  // 1. Missing parcel quiet ink state
  if (!parcel || !parcel.found || !Array.isArray(parcel.polygon) || parcel.polygon.length < 3) {
    layerLabels.push(
      `<text x="${(vbW * 0.5).toFixed(1)}" y="${(vbH * 0.48).toFixed(1)}" text-anchor="middle" ` +
      `font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="13" fill="#4a4a4a">` +
      `Parcel boundary not found in public GIS data.</text>`
    );
  } else {
    // Parcel lot polygon (paper white inside medium continuous black property line)
    const parcelPts = polyToSvgPoints(parcel.polygon, mapPt);
    layerBase.push(
      `<polygon points="${parcelPts}" fill="#ffffff" stroke="#161616" stroke-width="2.0" stroke-linejoin="miter" stroke-miterlimit="4"/>`
    );

    // Parcel holes if any
    const holes = parcel.holes || [];
    for (let i = 0; i < holes.length; i++) {
      layerBase.push(
        `<polygon points="${polyToSvgPoints(holes[i], mapPt)}" fill="#ffffff" stroke="#161616" stroke-width="1.1" stroke-dasharray="5 3" stroke-linejoin="miter"/>`
      );
    }

    // v8 site features, slope shading and contours (clipped to the lot)
    siteLayers = renderSiteLayers(study, mapPt, scale, uid, mode, guard, bounds);
    if (siteLayers.base) layerBase.push(siteLayers.base);
    for (const u of siteLayers.under) {
      if (u.kind === 'structure') {
        layerBase.push(`<polygon points="${polyToSvgPoints(u.polygon, mapPt)}" fill="#ffffff" stroke="#2a2a2a" stroke-width="1.1" stroke-linejoin="miter"/>`);
        const box = polySvgBBox(u.polygon, mapPt);
        const c = mapPt(polygonCentroid(u.polygon));
        if (box.w >= 30 && box.h >= 14) {
          const lb = guard.estimateBox(c.x, c.y, 40, 16, 0);
          if (!guard.overlaps(lb)) {
            guard.reserve(lb);
            layerLabels.push(renderMultilineLabel(c.x, c.y, ['(E)', 'STRUCTURE'], { fontSize: 6.2, fontWeight: '600', fill: '#333333', letterSpacing: '0.04em' }));
          }
        }
      }
    }

    // Existing building paper-white knockouts (drawn under dashed setback line)
    if (buildings && buildings.found && Array.isArray(buildings.all)) {
      for (let i = 0; i < buildings.all.length; i++) {
        const bPts = polyToSvgPoints(buildings.all[i].polygon, mapPt);
        layerBase.push(`<polygon points="${bPts}" fill="#ffffff" stroke="none"/>`);
      }
    }

    // Dashed setback envelope (no fill)
    if (envelope && envelope.ok && Array.isArray(envelope.polygon) && envelope.polygon.length >= 3) {
      const envPts = polyToSvgPoints(envelope.polygon, mapPt);
      layerBase.push(
        `<polygon points="${envPts}" fill="none" stroke="#444444" stroke-width="1.15" stroke-dasharray="6.5 4.5" stroke-linejoin="miter"/>`
      );
    }

    // Frontage heavier continuous line + rotated street name
    const { frontEdge, roleEdges } = selectRoleEdges(envelope);
    let frontSetbackOutside = false;

    if (frontEdge) {
      const fa = mapPt(frontEdge.a);
      const fb = mapPt(frontEdge.b);
      const outSvg = mapOutNormalSvg(frontEdge.mid, frontEdge.outNormal, mapPt);
      const frontAngle = normalizeDraftAngle(Math.atan2(fb.y - fa.y, fb.x - fa.x) * 180 / Math.PI);

      layerBase.push(
        `<line x1="${fa.x.toFixed(1)}" y1="${fa.y.toFixed(1)}" x2="${fb.x.toFixed(1)}" y2="${fb.y.toFixed(1)}" ` +
        `stroke="#111111" stroke-width="3.0" stroke-linecap="square"/>`
      );

      // Check whether front setback callout will sit outside the lot
      const frontSbFt = Number(setbacks.front);
      if (isFinite(frontSbFt) && frontSbFt > 0 && frontSbFt * scale < 15) {
        frontSetbackOutside = true;
      }

      const streetName = extractStreetName(study);
      const frontSegPx = Math.hypot(fb.x - fa.x, fb.y - fa.y);
      const streetFs = frontSegPx < 85 ? 8.8 : 10.2;
      const estW = streetName.length * (streetFs * 0.72);
      const estH = streetFs + 4;
      const midSvg = mapPt(frontEdge.mid);
      const streetOffset = frontSetbackOutside ? 27 : 21;
      const rawX = midSvg.x + outSvg.x * streetOffset;
      const rawY = midSvg.y + outSvg.y * streetOffset;
      const clamped = guard.clampPos(rawX, rawY, estW, estH, frontAngle);
      const streetBox = guard.estimateBox(clamped.x, clamped.y, estW, estH, frontAngle);
      guard.reserve(streetBox);

      layerLabels.push(
        `<text x="${clamped.x.toFixed(1)}" y="${clamped.y.toFixed(1)}" ` +
        `transform="rotate(${frontAngle.toFixed(1)} ${clamped.x.toFixed(1)} ${clamped.y.toFixed(1)})" ` +
        `text-anchor="middle" dominant-baseline="central" font-family="Montserrat, sans-serif" ` +
        `font-size="${streetFs}" font-weight="500" letter-spacing="0.16em" fill="#202020" ` +
        `paint-order="stroke fill" stroke="#ffffff" stroke-width="3.2" stroke-linejoin="round">${esc(streetName)}</text>`
      );
    }

    // Existing building walls + labels
    const allBuildingPolys = [];
    if (buildings && buildings.found && Array.isArray(buildings.all) && buildings.all.length > 0) {
      for (let i = 0; i < buildings.all.length; i++) {
        const b = buildings.all[i];
        if (!b || !Array.isArray(b.polygon) || b.polygon.length < 3) continue;
        allBuildingPolys.push(b.polygon);
        const isPrimary = i === 0;
        const bPts = polyToSvgPoints(b.polygon, mapPt);
        layerMass.push(
          `<polygon points="${bPts}" fill="none" stroke="#141414" stroke-width="${isPrimary ? '1.65' : '1.2'}" stroke-linejoin="miter"/>`
        );

        const cWorld = polygonCentroid(b.polygon);
        const c = mapPt(cWorld);
        const box = polySvgBBox(b.polygon, mapPt);

        if (isPrimary) {
          // If second-story hatch covers primary in optimized mode, draw the second-story label instead
          if (!(hasProposed && optimized.type === 'second-story')) {
            const minDim = Math.min(box.w, box.h);
            const fs = minDim < 44 ? 7.2 : (minDim < 62 ? 8.2 : 9.2);
            const lines = [{ text: 'EXISTING' }, { text: 'RESIDENCE' }];
            if (b.areaSqFt >= 120 && box.h >= 34) {
              lines.push({
                text: `${fmtNum(Math.round(b.areaSqFt))} SF`,
                fontSize: Math.max(6.8, fs - 0.9),
                fontWeight: '500',
                fill: '#444444'
              });
            }
            layerLabels.push(renderMultilineLabel(c.x, c.y, lines, { fontSize: fs, fontWeight: '600', letterSpacing: '0.07em' }));
            guard.reserve(guard.estimateBox(c.x, c.y, Math.min(box.w * 0.85, 72), lines.length * fs * 1.25, 0));
          }
        } else if (b.areaSqFt >= 100) {
          // Clearly separate accessory structure
          const pCentroid = buildings.primary && buildings.primary.polygon
            ? mapPt(polygonCentroid(buildings.primary.polygon))
            : null;
          const distFromPrimary = pCentroid ? Math.hypot(c.x - pCentroid.x, c.y - pCentroid.y) : 999;
          const insidePrimary = buildings.primary && buildings.primary.polygon
            ? pointInPoly(cWorld, buildings.primary.polygon)
            : false;

          if (!insidePrimary && distFromPrimary >= 18) {
            if (box.w >= 48 && box.h >= 24) {
              layerLabels.push(renderMultilineLabel(c.x, c.y, ['EXISTING', 'STRUCTURE'], {
                fontSize: 7.0, fontWeight: '600', fill: '#333333', letterSpacing: '0.05em'
              }));
              guard.reserve(guard.estimateBox(c.x, c.y, 48, 18, 0));
            } else {
              // Quiet short leader callout for compact separate accessory outline
              const dirX = pCentroid && c.x < pCentroid.x ? -1 : 1;
              const dirY = pCentroid && c.y < pCentroid.y ? -1 : 1;
              const lx = clampVal(c.x + dirX * (box.w * 0.5 + 34), bounds.minX + 42, bounds.maxX - 42);
              const ly = clampVal(c.y + dirY * (box.h * 0.5 + 14), bounds.minY + 10, bounds.maxY - 10);
              const lBox = guard.estimateBox(lx, ly, 76, 11, 0);
              if (!guard.overlaps(lBox)) {
                guard.reserve(lBox);
                const anchor = lx >= c.x ? 'start' : 'end';
                const elbowX = lx >= c.x ? lx - 4 : lx + 4;
                layerDims.push(
                  `<polyline points="${c.x.toFixed(1)},${c.y.toFixed(1)} ${elbowX.toFixed(1)},${ly.toFixed(1)}" ` +
                  `fill="none" stroke="#555555" stroke-width="0.65"/>` +
                  `<circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="1.4" fill="#333333"/>`
                );
                layerLabels.push(
                  `<text x="${lx.toFixed(1)}" y="${(ly + 2.6).toFixed(1)}" text-anchor="${anchor}" ` +
                  `font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="7.4" font-weight="600" ` +
                  `letter-spacing="0.04em" fill="#3a3a3a" paint-order="stroke fill" stroke="#ffffff" stroke-width="2.6">EXISTING STRUCTURE</text>`
                );
              }
            }
          }
        }
      }
    } else {
      // Missing building outline: plain ink note, no cream chip
      const centerWorld = parcel.interiorLocal || polygonCentroid(parcel.polygon);
      const c = mapPt(centerWorld);
      layerLabels.push(
        `<text x="${c.x.toFixed(1)}" y="${c.y.toFixed(1)}" text-anchor="middle" ` +
        `font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="11" fill="#4a4a4a" ` +
        `paint-order="stroke fill" stroke="#ffffff" stroke-width="3">Building outline not found</text>`
      );
    }

    // Proposed work overlay (45-degree black diagonal hatch, no cream or gold fill)
    if (hasProposed) {
      const optPts = polyToSvgPoints(optimized.polygon, mapPt);
      const optC = mapPt(polygonCentroid(optimized.polygon));
      const optBox = polySvgBBox(optimized.polygon, mapPt);

      if (optimized.type === 'second-story') {
        // Hatch directly over existing footprint while keeping existing walls crisp and visible
        layerMass.push(
          `<polygon points="${optPts}" fill="url(#hatch_${uid})" stroke="#141414" stroke-width="1.85" stroke-linejoin="miter"/>`
        );
        if (buildings && buildings.found && buildings.primary && buildings.primary.polygon) {
          layerMass.push(
            `<polygon points="${polyToSvgPoints(buildings.primary.polygon, mapPt)}" fill="none" stroke="#111111" stroke-width="1.9" stroke-linejoin="miter"/>`
          );
        }

        const minDim = Math.min(optBox.w, optBox.h);
        const fs = minDim < 44 ? 7.4 : (minDim < 62 ? 8.4 : 9.4);
        const lines = [
          { text: 'SECOND STORY' },
          { text: `${fmtNum(Math.round(optimized.areaSqFt))} SF`, fontSize: Math.max(7.2, fs - 0.5) }
        ];
        if (optBox.h >= 46) {
          lines.push({ text: 'OVER EXISTING', fontSize: Math.max(6.5, fs - 1.8), fontWeight: '500', fill: '#3d3d3d' });
        }
        layerLabels.push(renderMultilineLabel(optC.x, optC.y, lines, { fontSize: fs, fontWeight: '700', halo: 4.0 }));
        guard.reserve(guard.estimateBox(optC.x, optC.y, Math.min(optBox.w * 0.9, 86), lines.length * fs * 1.3, 0));
      } else {
        // Addition or detached ADU
        layerMass.push(
          `<polygon points="${optPts}" fill="#ffffff" stroke="none"/>` +
          `<polygon points="${optPts}" fill="url(#hatch_${uid})" stroke="#141414" stroke-width="1.8" stroke-linejoin="miter"/>`
        );

        const isAdu = optimized.type === 'adu';
        const minDim = Math.min(optBox.w, optBox.h);
        const fs = minDim < 36 ? 7.0 : (minDim < 54 ? 8.0 : 9.0);
        const areaText = `${fmtNum(Math.round(optimized.areaSqFt))} SF`;
        const lines = isAdu
          ? [{ text: 'NEW' }, { text: areaText }, { text: 'DETACHED ADU' }]
          : [{ text: 'NEW' }, { text: areaText }, { text: 'ADDITION' }];

        if (optimized.widthFt && optimized.depthFt && optBox.h >= 54 && optBox.w >= 54) {
          lines.push({
            text: `${Math.round(optimized.widthFt)}' x ${Math.round(optimized.depthFt)}'`,
            fontSize: Math.max(6.6, fs - 1.3),
            fontWeight: '500',
            fill: '#383838'
          });
        }

        if (optBox.w >= 34 && optBox.h >= 24) {
          layerLabels.push(renderMultilineLabel(optC.x, optC.y, lines, { fontSize: fs, fontWeight: '700', halo: 4.0 }));
          guard.reserve(guard.estimateBox(optC.x, optC.y, Math.min(optBox.w * 0.95, 80), lines.length * fs * 1.25, 0));
        } else {
          // Small footprint: quiet leader label so nothing clips
          const lx = clampVal(optC.x + 48, bounds.minX + 54, bounds.maxX - 54);
          const ly = clampVal(optC.y - 24, bounds.minY + 14, bounds.maxY - 14);
          const singleLine = isAdu ? `NEW ${areaText} ADU` : `NEW ${areaText} ADDITION`;
          layerDims.push(
            `<line x1="${optC.x.toFixed(1)}" y1="${optC.y.toFixed(1)}" x2="${(lx - 4).toFixed(1)}" y2="${ly.toFixed(1)}" stroke="#333333" stroke-width="0.7"/>` +
            `<circle cx="${optC.x.toFixed(1)}" cy="${optC.y.toFixed(1)}" r="1.5" fill="#161616"/>`
          );
          layerLabels.push(
            `<text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="start" font-family="Montserrat, sans-serif" ` +
            `font-size="8.0" font-weight="700" fill="#161616" paint-order="stroke fill" stroke="#ffffff" stroke-width="3">${esc(singleLine)}</text>`
          );
          guard.reserve(guard.estimateBox(lx + 40, ly, 92, 12, 0));
        }
      }

      // Overall architectural dimensions on the proposed mass
      const optBounds = getOrientedBounds(optimized.polygon, optimized.areaSqFt);
      if (optBounds) {
        let uLabelFt = optBounds.uLen;
        let vLabelFt = optBounds.vLen;
        if (Number(optimized.widthFt) > 0 && Number(optimized.depthFt) > 0) {
          const w = Number(optimized.widthFt);
          const d = Number(optimized.depthFt);
          const errDirect = Math.abs(optBounds.uLen - w) + Math.abs(optBounds.vLen - d);
          const errSwap = Math.abs(optBounds.uLen - d) + Math.abs(optBounds.vLen - w);
          if (Math.min(errDirect, errSwap) <= Math.max(w, d) * 0.22) {
            uLabelFt = errDirect <= errSwap ? w : d;
            vLabelFt = errDirect <= errSwap ? d : w;
          }
        }

        const avoidList = optimized.type === 'second-story' ? [] : allBuildingPolys;
        const uPick = selectBestDimFace(optBounds.uFaces, mapPt, bounds, avoidList, 14);
        const vPick = selectBestDimFace(optBounds.vFaces, mapPt, bounds, avoidList, 14);
        const longerIsU = uLabelFt >= vLabelFt;

        if (uPick) {
          const lbl = fmtFtIn(uLabelFt);
          const ang = normalizeDraftAngle(Math.atan2(uPick.pB.y - uPick.pA.y, uPick.pB.x - uPick.pA.x) * 180 / Math.PI);
          const m = {
            x: (uPick.pA.x + uPick.pB.x) * 0.5 + uPick.outSvg.x * 15,
            y: (uPick.pA.y + uPick.pB.y) * 0.5 + uPick.outSvg.y * 15
          };
          guard.reserve(guard.estimateBox(m.x, m.y, lbl.length * 6.2, 14, ang));
          layerDims.push(drawDimension(uPick.pA, uPick.pB, uPick.outSvg, lbl, {
            offsetPx: 14,
            subLabel: longerIsU ? 'VERIFY' : ''
          }));
        }
        if (vPick) {
          const lbl = fmtFtIn(vLabelFt);
          const ang = normalizeDraftAngle(Math.atan2(vPick.pB.y - vPick.pA.y, vPick.pB.x - vPick.pA.x) * 180 / Math.PI);
          const m = {
            x: (vPick.pA.x + vPick.pB.x) * 0.5 + vPick.outSvg.x * 15,
            y: (vPick.pA.y + vPick.pB.y) * 0.5 + vPick.outSvg.y * 15
          };
          guard.reserve(guard.estimateBox(m.x, m.y, lbl.length * 6.2, 14, ang));
          layerDims.push(drawDimension(vPick.pA, vPick.pB, vPick.outSvg, lbl, {
            offsetPx: 14,
            subLabel: !longerIsU ? 'VERIFY' : ''
          }));
        }
      }
    }

    // Overall architectural dimensions on the existing primary residence when reasonably rectilinear
    if (
      buildings && buildings.found && buildings.primary &&
      Array.isArray(buildings.primary.polygon) && buildings.primary.polygon.length >= 3 &&
      !(hasProposed && optimized.type === 'second-story')
    ) {
      const exBounds = getOrientedBounds(buildings.primary.polygon, buildings.primary.areaSqFt);
      if (exBounds && exBounds.isRectilinear) {
        const avoidList = hasProposed ? [optimized.polygon] : [];
        const exU = selectBestDimFace(exBounds.uFaces, mapPt, bounds, avoidList, 13);
        const exV = selectBestDimFace(exBounds.vFaces, mapPt, bounds, avoidList, 13);
        const candidates = [
          exU ? { pick: exU, len: exBounds.uLen } : null,
          exV ? { pick: exV, len: exBounds.vLen } : null
        ];
        for (let i = 0; i < candidates.length; i++) {
          const c = candidates[i];
          if (!c || c.pick.segLen < 24) continue;
          const lbl = fmtFtIn(c.len);
          const ang = normalizeDraftAngle(Math.atan2(c.pick.pB.y - c.pick.pA.y, c.pick.pB.x - c.pick.pA.x) * 180 / Math.PI);
          const m = {
            x: (c.pick.pA.x + c.pick.pB.x) * 0.5 + c.pick.outSvg.x * 14,
            y: (c.pick.pA.y + c.pick.pB.y) * 0.5 + c.pick.outSvg.y * 14
          };
          const box = guard.estimateBox(m.x, m.y, lbl.length * 6.0, 13, ang);
          if (!guard.overlaps(box)) {
            guard.reserve(box);
            layerDims.push(drawDimension(c.pick.pA, c.pick.pB, c.pick.outSvg, lbl, { offsetPx: 13, fontSize: 8.2 }));
          }
        }
      }
    }

    // Setback callouts along front, side, and rear lot edges with architectural ticks
    const allMassPolys = hasProposed ? allBuildingPolys.concat([optimized.polygon]) : allBuildingPolys;
    const roleTextMap = { front: 'FRONT', side: 'SIDE', rear: 'REAR' };

    for (let i = 0; i < roleEdges.length; i++) {
      const edge = roleEdges[i];
      if (!edge || !edge.role) continue;
      const sbVal = Number(setbacks[edge.role]);
      if (!isFinite(sbVal) || sbVal <= 0) continue;

      const pa = mapPt(edge.a);
      const pb = mapPt(edge.b);
      const segLenPx = Math.hypot(pb.x - pa.x, pb.y - pa.y);
      if (segLenPx < 24) continue;

      const outSvg = mapOutNormalSvg(edge.mid, edge.outNormal, mapPt);
      const inSvg = { x: -outSvg.x, y: -outSvg.y };
      const angle = normalizeDraftAngle(Math.atan2(pb.y - pa.y, pb.x - pa.x) * 180 / Math.PI);
      const sbPx = sbVal * scale;
      const sbText = `${roleTextMap[edge.role] || edge.role.toUpperCase()} ${fmtFtIn(sbVal, { compact: true })}`;

      // Choose a clean sample point along the edge (prefer midpoint, fallback to 0.3 / 0.7)
      const tOrder = [0.5, 0.3, 0.7];
      let chosenT = 0.5;
      let bandClear = false;
      for (let ti = 0; ti < tOrder.length; ti++) {
        const t = tOrder[ti];
        const wPt = {
          x: edge.a.x + (edge.b.x - edge.a.x) * t + edge.inNormal.x * (sbVal * 0.5),
          y: edge.a.y + (edge.b.y - edge.a.y) * t + edge.inNormal.y * (sbVal * 0.5)
        };
        let hits = false;
        for (let m = 0; m < allMassPolys.length; m++) {
          if (pointInPoly(wPt, allMassPolys[m])) {
            hits = true;
            break;
          }
        }
        if (!hits) {
          chosenT = t;
          bandClear = true;
          break;
        }
      }

      const ePt = {
        x: pa.x + (pb.x - pa.x) * chosenT,
        y: pa.y + (pb.y - pa.y) * chosenT
      };

      // Draw perpendicular architectural setback span with end ticks when band is visible
      if (envelope && envelope.ok && sbPx >= 4.5 && bandClear) {
        const dirX = (pb.x - pa.x) / segLenPx;
        const dirY = (pb.y - pa.y) / segLenPx;
        const tickOff = segLenPx >= 78 ? (chosenT <= 0.5 ? -24 : 24) : 0;
        const tOrigin = {
          x: ePt.x + dirX * tickOff,
          y: ePt.y + dirY * tickOff
        };
        const tInner = {
          x: tOrigin.x + inSvg.x * sbPx,
          y: tOrigin.y + inSvg.y * sbPx
        };
        const tk = 3.2;
        layerDims.push(
          `<g class="setback-tick">` +
            `<line x1="${tOrigin.x.toFixed(1)}" y1="${tOrigin.y.toFixed(1)}" x2="${tInner.x.toFixed(1)}" y2="${tInner.y.toFixed(1)}" stroke="#555555" stroke-width="0.65"/>` +
            `<line x1="${(tOrigin.x - dirX * tk).toFixed(1)}" y1="${(tOrigin.y - dirY * tk).toFixed(1)}" x2="${(tOrigin.x + dirX * tk).toFixed(1)}" y2="${(tOrigin.y + dirY * tk).toFixed(1)}" stroke="#222222" stroke-width="1.1"/>` +
            `<line x1="${(tInner.x - dirX * tk).toFixed(1)}" y1="${(tInner.y - dirY * tk).toFixed(1)}" x2="${(tInner.x + dirX * tk).toFixed(1)}" y2="${(tInner.y + dirY * tk).toFixed(1)}" stroke="#222222" stroke-width="1.1"/>` +
          `</g>`
        );
      }

      // Place setback label inside the setback band when space allows, else just outside lot
      const placeInside = sbPx >= 14.5 && bandClear && segLenPx >= 48;
      const rawPt = placeInside
        ? { x: ePt.x + inSvg.x * (sbPx * 0.5), y: ePt.y + inSvg.y * (sbPx * 0.5) }
        : { x: ePt.x + outSvg.x * 10.5, y: ePt.y + outSvg.y * 10.5 };

      const estW = sbText.length * 5.2;
      const estH = 10.5;
      const clamped = guard.clampPos(rawPt.x, rawPt.y, estW, estH, angle);
      const sbBox = guard.estimateBox(clamped.x, clamped.y, estW, estH, angle);

      if (!guard.overlaps(sbBox)) {
        guard.reserve(sbBox);
        layerLabels.push(
          `<text x="${clamped.x.toFixed(1)}" y="${clamped.y.toFixed(1)}" ` +
          `transform="rotate(${angle.toFixed(1)} ${clamped.x.toFixed(1)} ${clamped.y.toFixed(1)})" ` +
          `text-anchor="middle" dominant-baseline="central" ` +
          `font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="8.0" font-weight="600" ` +
          `letter-spacing="0.05em" fill="#363636" paint-order="stroke fill" stroke="#ffffff" stroke-width="2.8" stroke-linejoin="round">${esc(sbText)}</text>`
        );
      }

      // Quiet property-edge length callout just outside the lot when room is clear
      if (placeInside && segLenPx >= 72 && edge.len >= 18) {
        const lenStr = `${Number(edge.len).toFixed(1)}'`;
        const lenPt = { x: ePt.x + outSvg.x * 9.5, y: ePt.y + outSvg.y * 9.5 };
        const lenClamped = guard.clampPos(lenPt.x, lenPt.y, lenStr.length * 4.8, 9.5, angle);
        const lenBox = guard.estimateBox(lenClamped.x, lenClamped.y, lenStr.length * 4.8, 9.5, angle);
        if (!guard.overlaps(lenBox)) {
          guard.reserve(lenBox);
          layerLabels.push(
            `<text x="${lenClamped.x.toFixed(1)}" y="${lenClamped.y.toFixed(1)}" ` +
            `transform="rotate(${angle.toFixed(1)} ${lenClamped.x.toFixed(1)} ${lenClamped.y.toFixed(1)})" ` +
            `text-anchor="middle" dominant-baseline="central" ` +
            `font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="7.6" font-weight="500" ` +
            `fill="#555555" paint-order="stroke fill" stroke="#ffffff" stroke-width="2.6" stroke-linejoin="round">${esc(lenStr)}</text>`
          );
        }
      }
    }
  }

  if (siteLayers.annotate) { try { siteLayers.annotate(); } catch (e) { /* drawing notes are optional */ } }

  // Bottom bar inside viewBox: PRELIMINARY SITE PLAN + Civil North Arrow + thin ink scale bar
  const barCenterY = vbH + padTop + 29;
  const captionX = 20;
  const northCx = Math.min(204, Math.max(178, totalW * 0.38));

  const scaleBarFt = chooseScaleBarFeet(spanFt);
  const maxAllowedBarPx = Math.max(40, totalW - northCx - 66);
  const scaleBarPx = Math.max(36, Math.min(156, maxAllowedBarPx, scaleBarFt * scale));
  const sbRight = totalW - 22;
  const sbLeft = sbRight - scaleBarPx;
  const sbMid = (sbLeft + sbRight) * 0.5;
  const sbY = barCenterY + 2;

  const bottomChrome = [];
  bottomChrome.push(
    `<text x="${captionX}" y="${(barCenterY + 3.5).toFixed(1)}" font-family="Montserrat, sans-serif" ` +
    `font-size="9.8" font-weight="500" letter-spacing="0.1em" fill="#1e1e1e">PRELIMINARY SITE PLAN</text>`
  );
  bottomChrome.push(drawCivilNorthArrow(northCx, barCenterY, 11.5));

  if (isFinite(scale) && scale > 0 && sbLeft > northCx + 24) {
    bottomChrome.push('<g aria-label="Graphic scale bar">');
    bottomChrome.push(`<line x1="${sbLeft.toFixed(1)}" y1="${sbY.toFixed(1)}" x2="${sbRight.toFixed(1)}" y2="${sbY.toFixed(1)}" stroke="#161616" stroke-width="1.25"/>`);
    bottomChrome.push(`<line x1="${sbLeft.toFixed(1)}" y1="${(sbY - 5.5).toFixed(1)}" x2="${sbLeft.toFixed(1)}" y2="${(sbY + 2).toFixed(1)}" stroke="#161616" stroke-width="1.1"/>`);
    bottomChrome.push(`<line x1="${sbMid.toFixed(1)}" y1="${(sbY - 3.5).toFixed(1)}" x2="${sbMid.toFixed(1)}" y2="${(sbY + 1).toFixed(1)}" stroke="#444444" stroke-width="0.85"/>`);
    bottomChrome.push(`<line x1="${sbRight.toFixed(1)}" y1="${(sbY - 5.5).toFixed(1)}" x2="${sbRight.toFixed(1)}" y2="${(sbY + 2).toFixed(1)}" stroke="#161616" stroke-width="1.1"/>`);
    bottomChrome.push(
      `<text x="${sbLeft.toFixed(1)}" y="${(sbY - 8).toFixed(1)}" text-anchor="middle" ` +
      `font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="8.2" font-weight="600" fill="#222222">0</text>`
    );
    bottomChrome.push(
      `<text x="${sbRight.toFixed(1)}" y="${(sbY - 8).toFixed(1)}" text-anchor="middle" ` +
      `font-family="Calibri, Carlito, 'Segoe UI', Montserrat, sans-serif" font-size="8.2" font-weight="600" fill="#222222">${scaleBarFt} ft</text>`
    );
    bottomChrome.push('</g>');
  }

  const ariaLabel = mode === 'current'
    ? 'Existing residence preliminary site plan'
    : 'Proposed preliminary site plan';

  return (
    `<svg viewBox="0 0 ${totalW} ${totalH}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${esc(ariaLabel)}">` +
      `<defs>` +
        `<pattern id="hatch_${uid}" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">` +
          `<line x1="0" y1="0" x2="0" y2="7" stroke="#1e1e1e" stroke-width="0.95"/>` +
        `</pattern>` +
        (siteLayers.defs || '') +
      `</defs>` +
      `<rect x="0" y="0" width="${totalW}" height="${totalH}" fill="#ffffff"/>` +
      `<g transform="translate(${padX}, ${padTop})">` +
        layerBase.join('') +
        layerMass.join('') +
        layerDims.join('') +
        (siteLayers.dims || []).join('') +
        layerLabels.join('') +
        (siteLayers.labels || []).join('') +
      `</g>` +
      bottomChrome.join('') +
    `</svg>`
  );
}

function fmtPct(num, denom) {
  if (!isFinite(num) || !isFinite(denom) || denom <= 0) return '';
  const pct = (num / denom) * 100;
  return `${pct.toFixed(1)}%`;
}

function renderCoverageTable(mode, study) {
  const lotSqFt = getLotAreaSqFt(study);
  const standards = (study && study.zoning && study.zoning.standards) || {};
  const buildings = study && study.buildings;
  const optimized = study && study.optimized;
  const isProposed = mode === 'optimized';

  const covPct = getCoveragePctNumber(standards);
  const allowedCovSqFt = (lotSqFt > 0 && covPct != null)
    ? Math.round(lotSqFt * (covPct / 100))
    : (optimized && Number(optimized.maxCovSqFt) > 0 ? Math.round(optimized.maxCovSqFt) : 0);

  const primarySqFt = (buildings && buildings.found && Number(buildings.primaryAreaSqFt) > 0)
    ? Math.round(buildings.primaryAreaSqFt)
    : 0;
  const lcOther = (study && study.siteCover && study.siteCover.ok && study.siteCover.method === 'polygons')
    ? Math.round((study.siteCover.otherStructures || []).reduce((sum, o) => sum + o.areaSqFt, 0)) : 0;
  const accessorySqFt = Math.round(getAccessoryAreaSqFt(buildings)) + lcOther;

  const hasNewFootprint = Boolean(
    isProposed && optimized && (optimized.type === 'addition' || optimized.type === 'adu') &&
    Number(optimized.areaSqFt) > 0
  );
  const newFootprintSqFt = hasNewFootprint ? Math.round(optimized.areaSqFt) : 0;
  const isSecondStory = Boolean(isProposed && optimized && optimized.type === 'second-story');

  const totalCovSqFt = primarySqFt + accessorySqFt + newFootprintSqFt;
  const heading = isProposed ? 'LOT COVERAGE CALCULATIONS' : 'EXISTING LOT COVERAGE CALCULATIONS';

  const rows = [];
  if (lotSqFt > 0) {
    let landRight = `${fmtNum(Math.round(lotSqFt))} SF`;
    if (covPct != null && allowedCovSqFt > 0) {
      landRight = `${fmtNum(Math.round(lotSqFt))} SF (${covPct.toFixed(0)}% = ${fmtNum(allowedCovSqFt)} SF)`;
    }
    rows.push(`<tr class="calc-row-land"><td>LAND SF</td><td>${esc(landRight)}</td></tr>`);
  }

  if (buildings && buildings.found) {
    rows.push(`<tr><td>(E) RESIDENCE FOOTPRINT</td><td>${esc(fmtNum(primarySqFt))} SF</td></tr>`);
    if (accessorySqFt > 0) {
      rows.push(`<tr><td>(E) ACCESSORY STRUCTURE</td><td>${esc(fmtNum(accessorySqFt))} SF</td></tr>`);
    }
  } else {
    rows.push(`<tr><td>(E) BUILDING FOOTPRINT</td><td>NOT MAPPED</td></tr>`);
  }

  if (hasNewFootprint) {
    const newLabel = optimized.type === 'adu' ? '(N) DETACHED ADU FOOTPRINT' : '(N) ADDITION FOOTPRINT';
    rows.push(`<tr><td>${newLabel}</td><td>${esc(fmtNum(newFootprintSqFt))} SF</td></tr>`);
  } else if (isSecondStory) {
    rows.push(`<tr><td>(N) SECOND STORY FOOTPRINT</td><td>0 SF</td></tr>`);
  }

  let totalRight = (buildings && buildings.found) || hasNewFootprint
    ? `${fmtNum(totalCovSqFt)} SF`
    : 'N/A';
  if (lotSqFt > 0 && ((buildings && buildings.found) || hasNewFootprint)) {
    totalRight = `${fmtNum(totalCovSqFt)} SF (${fmtPct(totalCovSqFt, lotSqFt)})`;
  }
  rows.push(`<tr class="calc-row-total"><td>TOTAL</td><td>${esc(totalRight)}</td></tr>`);
  if (allowedCovSqFt > 0 && ((buildings && buildings.found) || hasNewFootprint)) {
    const ok = totalCovSqFt <= allowedCovSqFt;
    rows.push(`<tr class="calc-row-check"><td>COVERAGE CHECK</td><td>${esc(fmtNum(totalCovSqFt))} SF ${ok ? '&le;' : '&gt;'} ${esc(fmtNum(allowedCovSqFt))} SF, ${ok ? 'WITHIN LIMIT' : 'OVER LIMIT'}</td></tr>`);
  }

  return (
    `<div class="calc-block">` +
      `<div class="calc-heading">${heading}</div>` +
      `<table class="calc-table"><tbody>${rows.join('')}</tbody></table>` +
    `</div>`
  );
}

function renderImperviousTable(mode, study) {
  const ex = study && study.existing;
  if (!ex || !ex.ok) return '';
  const optimized = study.optimized;
  const isProposed = mode === 'optimized';
  const lot = ex.lot;
  const rows = [];
  rows.push(`<tr class="calc-row-land"><td>LAND SF</td><td>${esc(fmtNum(Math.round(lot)))} SF</td></tr>`);
  const label = {
    house: '(E) ROOF, MAIN HOUSE', other: '(E) ROOF, OTHER STRUCTURE', driveway: '(E) DRIVEWAY', patio: '(E) PATIO / HARDSCAPE',
    walk: '(E) WALKS / SIDEWALK', paved: '(E) OTHER PAVING', deck: '(E) DECKS', pool: '(E) POOL', court: '(E) SPORT COURT',
    hard: '(E) DRIVEWAY, WALKS, PATIOS'
  };
  for (const r of ex.rows) if (r.hard && label[r.key]) rows.push(`<tr><td>${label[r.key]}</td><td>${esc(fmtNum(r.sf))} SF</td></tr>`);
  let total = ex.hardSf;
  if (isProposed && optimized && (optimized.type === 'addition' || optimized.type === 'adu') && Number(optimized.areaSqFt) > 0) {
    const n = Math.round(optimized.areaSqFt);
    rows.push(`<tr><td>${optimized.type === 'adu' ? '(N) DETACHED ADU ROOF' : '(N) ADDITION ROOF'}</td><td>${esc(fmtNum(n))} SF</td></tr>`);
    total += n;
  }
  rows.push(`<tr class="calc-row-total"><td>TOTAL HARD SURFACE</td><td>${esc(fmtNum(total))} SF (${esc(fmtPct(total, lot))})</td></tr>`);
  return (
    `<div class="calc-block">` +
      `<div class="calc-heading">${isProposed ? 'IMPERVIOUS (HARD SURFACE) CALCULATIONS' : 'EXISTING IMPERVIOUS (HARD SURFACE) CALCULATIONS'}</div>` +
      `<table class="calc-table"><tbody>${rows.join('')}</tbody></table>` +
    `</div>`
  );
}

function renderGfaTable(mode, study) {
  const lotSqFt = getLotAreaSqFt(study);
  const parcelMeta = (study && study.parcel && study.parcel.meta) || {};
  const standards = (study && study.zoning && study.zoning.standards) || {};
  const optimized = study && study.optimized;
  const isProposed = mode === 'optimized';

  const existingLiving = Number(parcelMeta.livingSqFt) > 0 ? Math.round(parcelMeta.livingSqFt) : 0;
  const hasNewGfa = Boolean(
    isProposed && optimized && optimized.type && optimized.type !== 'none' && Number(optimized.areaSqFt) > 0
  );
  const newGfa = hasNewGfa ? Math.round(optimized.areaSqFt) : 0;

  if (existingLiving <= 0 && newGfa <= 0) return '';

  const farNum = Number(standards.far);
  const farCapSqFt = (optimized && Number(optimized.farCapSqFt) > 0)
    ? Math.round(optimized.farCapSqFt)
    : ((lotSqFt > 0 && isFinite(farNum) && farNum > 0) ? Math.round(lotSqFt * farNum) : 0);

  const heading = isProposed ? 'GFA CALCULATIONS' : 'EXISTING GFA CALCULATIONS';
  const rows = [];

  if (lotSqFt > 0) {
    let landRight = `${fmtNum(Math.round(lotSqFt))} SF`;
    if (isFinite(farNum) && farNum > 0 && farCapSqFt > 0) {
      const farPct = Math.round(farNum * 100);
      landRight = `${fmtNum(Math.round(lotSqFt))} SF (${farPct}% = ${fmtNum(farCapSqFt)} SF)`;
    } else if (standards.farText) {
      landRight = `${fmtNum(Math.round(lotSqFt))} SF (${cleanCopyText(standards.farText)})`;
    }
    rows.push(`<tr class="calc-row-land"><td>LAND SF</td><td>${esc(landRight)}</td></tr>`);
  }

  if (existingLiving > 0) {
    rows.push(`<tr><td>(E) LIVING AREA</td><td>${esc(fmtNum(existingLiving))} SF</td></tr>`);
  }

  if (hasNewGfa) {
    let newLabel = '(N) PROPOSED ADDITION';
    if (optimized.type === 'second-story') newLabel = '(N) SECOND STORY';
    else if (optimized.type === 'adu') newLabel = '(N) DETACHED ADU';
    rows.push(`<tr><td>${newLabel}</td><td>${esc(fmtNum(newGfa))} SF</td></tr>`);
  }

  const totalGfa = existingLiving + newGfa;
  let totalRight = `${fmtNum(totalGfa)} SF`;
  if (lotSqFt > 0) {
    totalRight = `${fmtNum(totalGfa)} SF (${fmtPct(totalGfa, lotSqFt)})`;
  }
  rows.push(`<tr class="calc-row-total"><td>TOTAL</td><td>${esc(totalRight)}</td></tr>`);

  return (
    `<div class="calc-block">` +
      `<div class="calc-heading">${heading}</div>` +
      `<table class="calc-table"><tbody>${rows.join('')}</tbody></table>` +
    `</div>`
  );
}

function renderSheetFooter(study, sheetTitle) {
  const cityText = extractCityFooter(study);
  return (
    `<footer class="sheet-footer">` +
      `<div class="sheet-footer-city">${esc(cityText)}</div>` +
      `<div class="sheet-footer-title">${esc(sheetTitle)}</div>` +
      `<div class="sheet-footer-mark">${ppgWordmarkSvg()}</div>` +
    `</footer>`
  );
}

function renderProposedPlanningNote(study) {
  const optimized = study && study.optimized;
  if (!optimized) return '';

  const parts = [];
  if (optimized.type === 'addition' || optimized.type === 'second-story') {
    const budget = formatBudgetRange(optimized);
    if (budget) {
      parts.push(`<strong>Planning budget:</strong> ${esc(budget)} ($400 to $700 per sq ft planning range).`);
    }
    if (optimized.timeline) {
      parts.push(`<strong>Timeline:</strong> ${esc(cleanCopyText(optimized.timeline))}.`);
    }
  } else if (optimized.type === 'adu') {
    parts.push('<strong>Pricing:</strong> Detached ADU projects are priced in a written estimate after site review.');
    if (optimized.timeline) {
      parts.push(`<strong>Timeline:</strong> ${esc(cleanCopyText(optimized.timeline))}.`);
    }
  } else if (optimized.note) {
    parts.push(esc(cleanCopyText(optimized.note)));
  }

  parts.push('Preliminary planning sketch only, not for permit submittal.');
  return `<p class="sheet-planning-note">${parts.join(' ')}</p>`;
}

function renderMassingPanelSvg(poly, opts) {
  const o = opts || {};
  if (!Array.isArray(poly) || poly.length < 3) return '';

  const vbW = 360;
  const vbH = 260;
  const pad = 48;

  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  for (let i = 0; i < poly.length; i++) {
    if (poly[i].x < minX) minX = poly[i].x;
    if (poly[i].x > maxX) maxX = poly[i].x;
    if (poly[i].y < minY) minY = poly[i].y;
    if (poly[i].y > maxY) maxY = poly[i].y;
  }

  const spanX = Math.max(1, maxX - minX);
  const spanY = Math.max(1, maxY - minY);
  const scale = Math.min((vbW - pad * 2) / spanX, (vbH - pad * 2) / spanY);
  const cxW = (minX + maxX) * 0.5;
  const cyW = (minY + maxY) * 0.5;

  const mapLocal = (pt) => ({
    x: vbW * 0.5 + (pt.x - cxW) * scale,
    y: vbH * 0.5 - (pt.y - cyW) * scale
  });

  const uid = getRunUid(o.uidSuffix || 'mass');
  const ptsStr = polyToSvgPoints(poly, mapLocal);
  const fillVal = o.hatched ? `url(#hatch_${uid})` : '#ffffff';

  const parts = [];
  parts.push(`<svg viewBox="0 0 ${vbW} ${vbH}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${esc(o.ariaLabel || 'Massing plan')}">`);
  if (o.hatched) {
    parts.push(
      `<defs>` +
        `<pattern id="hatch_${uid}" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">` +
          `<line x1="0" y1="0" x2="0" y2="7" stroke="#1e1e1e" stroke-width="0.95"/>` +
        `</pattern>` +
      `</defs>`
    );
  }
  parts.push(`<rect x="0" y="0" width="${vbW}" height="${vbH}" fill="#ffffff"/>`);
  parts.push(`<polygon points="${ptsStr}" fill="${fillVal}" stroke="#141414" stroke-width="1.8" stroke-linejoin="miter"/>`);

  // Overall width and depth dimensions
  const obb = getOrientedBounds(poly, o.areaSqFt);
  if (obb) {
    let uLenFt = obb.uLen;
    let vLenFt = obb.vLen;
    if (Number(o.widthFt) > 0 && Number(o.depthFt) > 0) {
      const w = Number(o.widthFt);
      const d = Number(o.depthFt);
      const errDirect = Math.abs(obb.uLen - w) + Math.abs(obb.vLen - d);
      const errSwap = Math.abs(obb.uLen - d) + Math.abs(obb.vLen - w);
      if (Math.min(errDirect, errSwap) <= Math.max(w, d) * 0.22) {
        uLenFt = errDirect <= errSwap ? w : d;
        vLenFt = errDirect <= errSwap ? d : w;
      }
    }

    const panelBounds = { minX: 8, maxX: vbW - 8, minY: 8, maxY: vbH - 8 };
    const uPick = selectBestDimFace(obb.uFaces, mapLocal, panelBounds, [], 16);
    const vPick = selectBestDimFace(obb.vFaces, mapLocal, panelBounds, [], 16);
    if (uPick) {
      parts.push(drawDimension(uPick.pA, uPick.pB, uPick.outSvg, fmtFtIn(uLenFt), { offsetPx: 16, fontSize: 9.0 }));
    }
    if (vPick) {
      parts.push(drawDimension(vPick.pA, vPick.pB, vPick.outSvg, fmtFtIn(vLenFt), { offsetPx: 16, fontSize: 9.0 }));
    }
  }

  // Centered mass label
  const c = mapLocal(polygonCentroid(poly));
  const lines = Array.isArray(o.centerLines) ? o.centerLines : [];
  if (lines.length > 0) {
    parts.push(renderMultilineLabel(c.x, c.y, lines, { fontSize: 9.5, fontWeight: '700', halo: 4.2 }));
  }

  parts.push('</svg>');
  return parts.join('');
}

function renderConceptMassing(study) {
  const buildings = study && study.buildings;
  const optimized = study && study.optimized;
  const parcelMeta = (study && study.parcel && study.parcel.meta) || {};
  const lotSqFt = getLotAreaSqFt(study);

  const hasExisting = Boolean(
    buildings && buildings.found && buildings.primary &&
    Array.isArray(buildings.primary.polygon) && buildings.primary.polygon.length >= 3
  );
  const hasProposed = Boolean(
    optimized && optimized.type && optimized.type !== 'none' &&
    Array.isArray(optimized.polygon) && optimized.polygon.length >= 3
  );

  if (!hasExisting && !hasProposed) return '';

  const panels = [];
  if (hasExisting) {
    const exArea = Math.round(buildings.primary.areaSqFt || 0);
    const exLines = [{ text: 'EXISTING' }, { text: 'FOOTPRINT' }];
    if (exArea > 0) {
      exLines.push({ text: `${fmtNum(exArea)} SF`, fontSize: 8.6, fontWeight: '500', fill: '#444444' });
    }
    panels.push(
      `<div class="concept-panel">` +
        `<div class="concept-svg-wrap">` +
          renderMassingPanelSvg(buildings.primary.polygon, {
            uidSuffix: 'mass_ex',
            hatched: false,
            areaSqFt: exArea,
            ariaLabel: 'Existing footprint massing plan',
            centerLines: exLines
          }) +
        `</div>` +
        `<div class="concept-panel-caption">EXISTING FOOTPRINT</div>` +
      `</div>`
    );
  }

  if (hasProposed) {
    const propArea = Math.round(optimized.areaSqFt || 0);
    let caption = 'PROPOSED ADDITION MASSING';
    let centerLines = [{ text: 'NEW ADDITION' }];
    if (optimized.type === 'second-story') {
      caption = 'UPPER LEVEL MASSING';
      centerLines = [{ text: 'SECOND STORY' }];
    } else if (optimized.type === 'adu') {
      caption = 'PROPOSED ADU MASSING';
      centerLines = [{ text: 'DETACHED ADU' }];
    }
    if (propArea > 0) {
      centerLines.push({ text: `${fmtNum(propArea)} SF`, fontSize: 8.8, fontWeight: '600', fill: '#222222' });
    }
    if (optimized.widthFt && optimized.depthFt) {
      centerLines.push({
        text: `${Math.round(optimized.widthFt)}' x ${Math.round(optimized.depthFt)}'`,
        fontSize: 8.0,
        fontWeight: '500',
        fill: '#444444'
      });
    }

    panels.push(
      `<div class="concept-panel">` +
        `<div class="concept-svg-wrap">` +
          renderMassingPanelSvg(optimized.polygon, {
            uidSuffix: 'mass_prop',
            hatched: true,
            areaSqFt: propArea,
            widthFt: optimized.widthFt,
            depthFt: optimized.depthFt,
            ariaLabel: caption,
            centerLines
          }) +
        `</div>` +
        `<div class="concept-panel-caption">${esc(caption)}</div>` +
      `</div>`
    );
  }

  // Overview paragraph from existing study.optimized fields only (no invented rooms or program)
  const overviewSentences = [];
  if (optimized && optimized.label) {
    overviewSentences.push(cleanCopyText(optimized.label) + (/[.!?]$/.test(String(optimized.label).trim()) ? '' : '.'));
  }
  if (optimized && optimized.note) {
    const cleanedNote = cleanCopyText(optimized.note);
    if (cleanedNote && cleanedNote !== cleanCopyText(optimized.label || '')) {
      overviewSentences.push(cleanedNote + (/[.!?]$/.test(cleanedNote) ? '' : '.'));
    }
  }
  if (overviewSentences.length === 0) {
    overviewSentences.push('Overall massing footprint shown from public parcel and building GIS outlines.');
  }
  overviewSentences.push('Overall massing dimensions only; interior room layouts are developed during design after site verification.');

  // Area Data list
  const areaRows = [];
  if (lotSqFt > 0) {
    areaRows.push(`<tr><td>LOT AREA</td><td>${esc(fmtNum(Math.round(lotSqFt)))} SF</td></tr>`);
  }
  if (hasExisting && buildings.primary.areaSqFt > 0) {
    areaRows.push(`<tr><td>EXISTING FOOTPRINT</td><td>${esc(fmtNum(Math.round(buildings.primary.areaSqFt)))} SF</td></tr>`);
  }
  if (Number(parcelMeta.livingSqFt) > 0) {
    areaRows.push(`<tr><td>EXISTING LIVING AREA</td><td>${esc(fmtNum(Math.round(parcelMeta.livingSqFt)))} SF</td></tr>`);
  }
  if (hasProposed && Number(optimized.areaSqFt) > 0) {
    let rowLabel = 'PROPOSED ADDITION';
    if (optimized.type === 'second-story') rowLabel = 'PROPOSED SECOND STORY';
    else if (optimized.type === 'adu') rowLabel = 'PROPOSED DETACHED ADU';
    areaRows.push(`<tr><td>${rowLabel}</td><td>${esc(fmtNum(Math.round(optimized.areaSqFt)))} SF</td></tr>`);

    if (Number(parcelMeta.livingSqFt) > 0) {
      const projected = Math.round(Number(parcelMeta.livingSqFt) + Number(optimized.areaSqFt));
      areaRows.push(`<tr><td>PROJECTED TOTAL AREA</td><td>${esc(fmtNum(projected))} SF</td></tr>`);
    }
  }
  if (optimized && (optimized.type === 'addition' || optimized.type === 'second-story')) {
    const budget = formatBudgetRange(optimized);
    if (budget) {
      areaRows.push(`<tr><td>PLANNING ESTIMATE</td><td>${esc(budget)}</td></tr>`);
    }
  }
  if (optimized && optimized.timeline) {
    areaRows.push(`<tr><td>ESTIMATED TIMELINE</td><td>${esc(cleanCopyText(optimized.timeline))}</td></tr>`);
  }

  const northSvg =
    `<svg viewBox="0 0 42 42" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="North arrow">` +
      drawCivilNorthArrow(21, 23, 12.5) +
    `</svg>`;

  return (
    `<article class="sheet concept-massing" aria-label="Concept massing overview">` +
      `<div class="concept-diagrams-wrap">` +
        `<div class="concept-diagrams-grid">${panels.join('')}</div>` +
        `<div class="concept-north-wrap">${northSvg}</div>` +
      `</div>` +
      `<div class="concept-meta-grid">` +
        `<div class="concept-overview">` +
          `<div class="concept-overview-heading">OVERVIEW</div>` +
          `<p>${esc(overviewSentences.join(' '))}</p>` +
        `</div>` +
        `<div class="concept-area-data">` +
          `<div class="concept-area-heading">AREA DATA</div>` +
          `<table class="area-data-table"><tbody>${areaRows.join('')}</tbody></table>` +
        `</div>` +
      `</div>` +
      renderSheetFooter(study, getConceptSheetTitle(optimized)) +
    `</article>`
  );
}

function renderQuietLegend(study) {
  const uid = getRunUid('legend');
  const lg = {};
  const cv = study && study.siteCover;
  if (cv && cv.ok && cv.method === 'polygons') {
    for (const f of cv.features || []) { const k = LANDCOVER_GROUPS[f.cat] && LANDCOVER_GROUPS[f.cat].key; if (k) lg[k] = true; }
    if ((cv.otherStructures || []).length) lg.other = true;
  } else if (cv && cv.ok && cv.method === 'raster') { lg.hard = (cv.hardRuns || []).length > 0; lg.trees = (cv.canopyRuns || []).length > 0; }
  const ld = study && study.lidar;
  const sw = (inner, w) => `<span class="plan-legend-swatch"><svg width="${w || 16}" height="12" viewBox="0 0 ${w || 16} 12" aria-hidden="true">${inner}</svg></span>`;
  const item = (inner, text, w) => `<span class="plan-legend-item">${sw(inner, w)}${text}</span>`;
  const extra = [];
  const defs = `<defs>${sitePatternDefs(uid)}</defs>`;
  if (lg.driveway || lg.paved || lg.hard) extra.push(item(`${defs}<rect x="1.5" y="1.5" width="13" height="9" fill="url(#pave_${uid})" stroke="#8c877f" stroke-width="0.8"/>`, lg.hard ? 'Driveway, walks and patios' : 'Driveway and paving'));
  if (lg.patio || lg.walk) extra.push(item(`${defs}<rect x="1.5" y="1.5" width="13" height="9" fill="url(#grid_${uid})" stroke="#8c877f" stroke-width="0.8"/>`, 'Patio and walks'));
  if (lg.deck) extra.push(item(`${defs}<rect x="1.5" y="1.5" width="13" height="9" fill="url(#plank_${uid})" stroke="#7a6a55" stroke-width="0.8"/>`, 'Deck'));
  if (lg.pool) extra.push(item(`<rect x="1.5" y="1.5" width="13" height="9" fill="#e3edf1" stroke="#4f6f7a" stroke-width="0.8"/>`, 'Pool'));
  if (lg.trees) extra.push(item(`${defs}<rect x="1.5" y="1.5" width="13" height="9" fill="url(#leaf_${uid})" stroke="#7f9a76" stroke-width="0.6" stroke-dasharray="2 1.6"/>`, 'Tree canopy'));
  if (lg.shrub) extra.push(item(`<rect x="1.5" y="1.5" width="13" height="9" fill="#f1f5ee" stroke="#a9bba2" stroke-width="0.6"/>`, 'Shrubs and beds'));
  if (lg.other) extra.push(item(`<rect x="1.5" y="1.5" width="13" height="9" fill="#ffffff" stroke="#2a2a2a" stroke-width="1.1"/>`, 'Garage, shed or other structure'));
  if (study && study.contours && study.contours.lines && study.contours.lines.length) extra.push(item(`<path d="M1 8C7 3 15 9 23 4" fill="none" stroke="#5e5e5e" stroke-width="0.85" stroke-dasharray="5 2"/>`, `Contour, ${study.contours.intervalFt} ft interval`, 24));
  if (ld && ld.ok && ld.share25 > 0 && ld.slopeGrid) extra.push(item(`<rect x="1.5" y="1.5" width="13" height="9" fill="#d9a35a" fill-opacity="0.35"/>`, 'Ground 25% or steeper'));
  if (ld && ld.ok && ld.highPt) extra.push(item(`<path d="M5 6H11M8 3V9" stroke="#222" stroke-width="0.9"/>`, 'Spot elevation (ft)'));
  if (ld && ld.ok && ld.downhillVec) extra.push(item(`<line x1="2" y1="6" x2="18" y2="6" stroke="#7a4a1f" stroke-width="1.3"/><polygon points="22,6 17,3.5 17,8.5" fill="#7a4a1f"/>`, 'Downhill direction', 24));
  return (
    `<div class="plan-legend" aria-label="Site plan drawing key">` +
      `<span class="plan-legend-item">` +
        `<span class="plan-legend-swatch"><svg width="24" height="12" viewBox="0 0 24 12" aria-hidden="true"><line x1="1" y1="6" x2="23" y2="6" stroke="#161616" stroke-width="2"/></svg></span>` +
        `Property line` +
      `</span>` +
      `<span class="plan-legend-item">` +
        `<span class="plan-legend-swatch"><svg width="24" height="12" viewBox="0 0 24 12" aria-hidden="true"><line x1="1" y1="6" x2="23" y2="6" stroke="#111111" stroke-width="3"/></svg></span>` +
        `Front street edge` +
      `</span>` +
      `<span class="plan-legend-item">` +
        `<span class="plan-legend-swatch"><svg width="24" height="12" viewBox="0 0 24 12" aria-hidden="true"><line x1="1" y1="6" x2="23" y2="6" stroke="#444444" stroke-width="1.2" stroke-dasharray="5 3"/></svg></span>` +
        `Setback envelope` +
      `</span>` +
      `<span class="plan-legend-item">` +
        `<span class="plan-legend-swatch"><svg width="16" height="12" viewBox="0 0 16 12" aria-hidden="true"><rect x="1.5" y="1.5" width="13" height="9" fill="#ffffff" stroke="#141414" stroke-width="1.5"/></svg></span>` +
        `Existing building` +
      `</span>` +
      `<span class="plan-legend-item">` +
        `<span class="plan-legend-swatch"><svg width="16" height="12" viewBox="0 0 16 12" aria-hidden="true">` +
          `<defs><pattern id="lh_${uid}" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="5" stroke="#1e1e1e" stroke-width="0.95"/></pattern></defs>` +
          `<rect x="1.5" y="1.5" width="13" height="9" fill="url(#lh_${uid})" stroke="#141414" stroke-width="1.5"/>` +
        `</svg></span>` +
        `Proposed massing` +
      `</span>` +
      extra.join('') +
    `</div>`
  );
}

function renderSitePlanSheets(study, vp) {
  const optimized = study && study.optimized;
  const proposedTitle = getProposedSheetTitle(optimized);

  const existingSvg = renderPlanSvg('current', study, vp);
  const proposedSvg = renderPlanSvg('optimized', study, vp);

  const ex = study && study.existing;
  const coverNote = ex && ex.ok
    ? `Hard surfaces measured from ${esc(ex.sourceLabel)}. Planning figures, verify on site.`
    : 'Driveways, walks and patios were not mapped in public land cover data for this address, so they are not counted.';
  const slopeNote = study && study.lidar && study.lidar.ok && study.contours
    ? ` Contours every ${study.contours.intervalFt} ft from USGS 3DEP bare-earth lidar (NAVD88).` : '';
  const existingCalcs =
    renderCoverageTable('current', study) +
    renderImperviousTable('current', study) +
    renderGfaTable('current', study) +
    `<p class="calc-footnote">${coverNote}${slopeNote}</p>`;

  const proposedCalcs =
    renderCoverageTable('optimized', study) +
    renderImperviousTable('optimized', study) +
    renderGfaTable('optimized', study) +
    `<p class="calc-footnote">Planning figures from parcel GIS, land cover and zoning limits. Verify dimensions and hard surfaces on site.</p>`;

  const existingSheet =
    `<article class="plan-card sheet" aria-label="Existing residence site plan sheet">` +
      `<div class="sheet-body">` +
        `<div class="plan-svg-wrap">${existingSvg}</div>` +
        `<aside class="sheet-calcs" aria-label="Existing lot coverage and GFA calculations">${existingCalcs}</aside>` +
      `</div>` +
      renderSheetFooter(study, 'EXISTING RESIDENCE') +
    `</article>`;

  const proposedSheet =
    `<article class="plan-card sheet" aria-label="${esc(proposedTitle)} site plan sheet">` +
      `<div class="sheet-body">` +
        `<div class="plan-svg-wrap">${proposedSvg}</div>` +
        `<aside class="sheet-calcs" aria-label="Proposed lot coverage and GFA calculations">${proposedCalcs}</aside>` +
      `</div>` +
      renderProposedPlanningNote(study) +
      renderSheetFooter(study, proposedTitle) +
    `</article>`;

  const conceptBlock = renderConceptFloorSheets(study);
  const legendHtml = renderQuietLegend(study);

  return (
    `<section class="report-section" id="sec-layouts">` +
      `<div class="layouts-header">` +
        `<div class="layouts-kicker">Section 4 &middot; Preliminary Site Plans &amp; Massing</div>` +
        `<h2 class="layouts-title">Existing vs. Proposed Site Layout</h2>` +
        `<p class="layouts-sub">Shared scale and north orientation from public parcel and building outlines. Preliminary planning sketches only, not permit drawings.</p>` +
      `</div>` +
      `<div class="plans-grid">` +
        existingSheet +
        proposedSheet +
      `</div>` +
      conceptBlock +
      legendHtml +
    `</section>`
  );
}


    /* --- Phone zoom for the concept plans: tap to enlarge inside the frame, tap again to fit --- */
function wirePlanZoom(root) {
  if (!root) return;
  root.querySelectorAll('.pf-sheet').forEach((sheet) => {
    const plans = sheet.querySelector('.pf-plans');
    if (plans && !sheet.querySelector('.pf-zoom-hint')) {
      const hint = document.createElement('p');
      hint.className = 'pf-zoom-hint';
      hint.textContent = 'Tap a plan to enlarge it, then swipe to move around. Tap again to fit.';
      plans.parentNode.insertBefore(hint, plans);
    }
  });
  root.querySelectorAll('.pf-plan').forEach((fig) => {
    if (fig.dataset.pfZoom) return;
    fig.dataset.pfZoom = '1';
    fig.setAttribute('tabindex', '0');
    const toggle = () => {
      if (!window.matchMedia('(max-width: 760px)').matches) return;
      const on = fig.classList.toggle('pf-plan--zoom');
      fig.setAttribute('aria-expanded', on ? 'true' : 'false');
      if (on) requestAnimationFrame(() => { fig.scrollLeft = (fig.scrollWidth - fig.clientWidth) / 2; fig.scrollTop = (fig.scrollHeight - fig.clientHeight) / 2; });
    };
    fig.addEventListener('click', toggle);
    fig.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); } });
  });
}

    /* --- Concept floor-plan sheets: PlanFloors engine (plan-floors.js, inlined above the module) --- */
function renderConceptFloorSheets(study) {
  if (typeof window === 'undefined' || !window.PlanFloors) return '';
  const input = window.PlanFloors.fromStudy(study);
  // City line for the title block comes from the geocode, like the site plan sheets.
  const cityRaw = (study && study.geocode && study.geocode.city) || (study && study.parcel && study.parcel.meta && study.parcel.meta.city) || '';
  if (cityRaw) input.city = cleanCopyText(cityRaw);
  // Planning range text: pass a plain string, only for additions and second stories.
  const opt = study && study.optimized;
  if (input.proposed) {
    if (input.proposed.type === 'addition' || input.proposed.type === 'second-story') {
      const budget = formatBudgetRange(opt);
      if (budget) input.proposed.costRange = budget; else delete input.proposed.costRange;
    } else {
      delete input.proposed.costRange;
    }
    if (input.proposed.timeline) input.proposed.timeline = cleanCopyText(input.proposed.timeline);
  }
  return window.PlanFloors.renderSheets(input, { logoHtml: ppgWordmarkSvg().replace('<svg ', '<svg class="pf-logo" ') }).html;
}

    function renderSlopeMiniMap(parcel, lidar) {
      if (!parcel?.found || !lidar?.ok || !lidar.samples?.length) return '';
      const bb = getBounds(parcel.polygon);
      const vbW = 360;
      const vbH = 260;
      const pad = 26;
      const scale = Math.min((vbW - pad * 2) / Math.max(bb.width, 10), (vbH - pad * 2) / Math.max(bb.height, 10));
      const cx = (bb.minX + bb.maxX) * 0.5;
      const cy = (bb.minY + bb.maxY) * 0.5;
      const mapPt = (p) => ({
        x: vbW * 0.5 + (p.x - cx) * scale,
        y: vbH * 0.5 - (p.y - cy) * scale
      });

      const dotR = Math.max(2.6, Math.min(5.5, lidar.stepFt * scale * 0.34));
      const slopeColor = (pct) => {
        if (!Number.isFinite(pct)) return '#9AA69F';
        if (pct >= 40) return '#A84434';
        if (pct >= 25) return '#C97A2B';
        if (pct >= 15) return '#D4A94E';
        return '#3F6B51';
      };

      const dots = lidar.samples.map((s) => {
        const pt = mapPt(s);
        return `<circle cx="${pt.x.toFixed(1)}" cy="${pt.y.toFixed(1)}" r="${dotR.toFixed(1)}" fill="${slopeColor(s.slopePct)}" fill-opacity="0.86"><title>${fmtNum(s.elevFt, 1)} ft${Number.isFinite(s.slopePct) ? `, ${fmtNum(s.slopePct, 1)}% slope` : ''}</title></circle>`;
      }).join('');

      return `
        <svg viewBox="0 0 ${vbW} ${vbH}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Parcel lidar slope sample grid">
          <rect width="${vbW}" height="${vbH}" fill="#FFFCF8"/>
          <polygon points="${polyToSvgPoints(parcel.polygon, mapPt)}" fill="#F3EBDC" stroke="#132019" stroke-width="1.8"/>
          ${dots}
        </svg>
      `;
    }

    /* =========================================================================
       SUMMARY & REPORT RENDERING (ALL 8 SECTIONS OPEN)
       ========================================================================= */
    function renderSlopeMapV8(study) {
      const parcel = study.parcel, lidar = study.lidar;
      if (!parcel?.found || !lidar?.ok || !lidar.dem || !lidar.slopeGrid) return renderSlopeMiniMap(parcel, lidar);
      const dem = lidar.dem;
      const bb = getBounds(parcel.polygon);
      const vbW = 360, vbH = 260, pad = 22;
      const scale = Math.min((vbW - pad * 2) / Math.max(bb.width, 10), (vbH - pad * 2) / Math.max(bb.height, 10));
      const cx = (bb.minX + bb.maxX) / 2, cy = (bb.minY + bb.maxY) / 2;
      const mapPt = (p) => ({ x: vbW / 2 + (p.x - cx) * scale, y: vbH / 2 - (p.y - cy) * scale });
      const uid = getRunUid('slope');
      const cls = (v) => (!Number.isFinite(v) ? null : v >= 40 ? 3 : v >= 25 ? 2 : v >= 15 ? 1 : 0);
      const colors = ['#cfe0c8', '#ead9a6', '#e3b27a', '#c98272'];
      const paths = [[], [], [], []];
      for (let r = 0; r < dem.h; r++) {
        let c0 = null, k0 = null;
        const flush = (cEnd) => {
          if (k0 === null) return;
          const p0 = dem.cellXY(c0, r), p1 = dem.cellXY(cEnd, r);
          const a = mapPt({ x: p0.x - dem.cx / 2, y: p0.y + dem.cy / 2 }), b = mapPt({ x: p1.x + dem.cx / 2, y: p1.y - dem.cy / 2 });
          paths[k0].push(`M${a.x.toFixed(1)},${a.y.toFixed(1)}H${b.x.toFixed(1)}V${b.y.toFixed(1)}H${a.x.toFixed(1)}Z`);
        };
        for (let c = 0; c <= dem.w; c++) {
          const k = c < dem.w ? cls(lidar.slopeGrid[r * dem.w + c]) : null;
          if (k === k0 && k !== null) continue;
          flush(c - 1); c0 = c; k0 = k;
        }
      }
      const poly = polyToSvgPoints(parcel.polygon, mapPt);
      const ct = (study.contours && study.contours.lines || []).map((ln) => 'M' + ln.points.map((p) => { const q = mapPt(p); return `${q.x.toFixed(1)},${q.y.toFixed(1)}`; }).join('L')).join('');
      let arrow = '';
      if (lidar.downhillVec) {
        const v = lidar.downhillVec, L = 34, x0 = vbW - 44, y0 = 34;
        const x1 = x0 + v.x * L / 2, y1 = y0 - v.y * L / 2, xa = x0 - v.x * L / 2, ya = y0 + v.y * L / 2;
        const ang = Math.atan2(y1 - ya, x1 - xa);
        arrow = `<circle cx="${x0}" cy="${y0}" r="22" fill="#ffffff" stroke="#c9c1b4"/><line x1="${xa.toFixed(1)}" y1="${ya.toFixed(1)}" x2="${x1.toFixed(1)}" y2="${y1.toFixed(1)}" stroke="#7a4a1f" stroke-width="1.6"/>` +
          `<polygon points="${x1.toFixed(1)},${y1.toFixed(1)} ${(x1 - 6 * Math.cos(ang + 0.45)).toFixed(1)},${(y1 - 6 * Math.sin(ang + 0.45)).toFixed(1)} ${(x1 - 6 * Math.cos(ang - 0.45)).toFixed(1)},${(y1 - 6 * Math.sin(ang - 0.45)).toFixed(1)}" fill="#7a4a1f"/>` +
          `<text x="${x0}" y="${y0 + 33}" text-anchor="middle" font-family="Montserrat, sans-serif" font-size="8" font-weight="600" letter-spacing="0.08em" fill="#5b3a1a" stroke="#ffffff" stroke-width="3" paint-order="stroke">DOWNHILL</text>`;
      }
      const spot = (pt) => { const a = mapPt(pt); return `<path d="M${(a.x - 3).toFixed(1)} ${a.y.toFixed(1)}H${(a.x + 3).toFixed(1)}M${a.x.toFixed(1)} ${(a.y - 3).toFixed(1)}V${(a.y + 3).toFixed(1)}" stroke="#222" stroke-width="0.9"/><text x="${(a.x > vbW - 50 ? a.x - 5 : a.x + 5).toFixed(1)}" y="${(a.y < 14 ? a.y + 12 : a.y - 4).toFixed(1)}" text-anchor="${a.x > vbW - 50 ? 'end' : 'start'}" font-family="Montserrat, sans-serif" font-size="8.5" font-weight="700" fill="#222" paint-order="stroke fill" stroke="#fff" stroke-width="2.5">EL. ${Math.round(pt.elevFt)}'</text>`; };
      return `<svg viewBox="0 0 ${vbW} ${vbH}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Lot slope map from lidar">
          <defs><clipPath id="sc_${uid}"><polygon points="${poly}"/></clipPath></defs>
          <rect width="${vbW}" height="${vbH}" fill="#FFFCF8"/>
          <g clip-path="url(#sc_${uid})">${paths.map((d, i) => d.length ? `<path d="${d.join('')}" fill="${colors[i]}"/>` : '').join('')}
          ${ct ? `<path d="${ct}" fill="none" stroke="#5a5a5a" stroke-width="0.7" stroke-dasharray="4 2"/>` : ''}</g>
          <polygon points="${poly}" fill="none" stroke="#132019" stroke-width="1.8"/>
          ${lidar.highPt ? spot(lidar.highPt) : ''}${lidar.lowPt && lidar.fallFt >= 0.8 ? spot(lidar.lowPt) : ''}
          ${arrow}
        </svg>`;
    }

    function renderAerialFigure(study) {
      const a = study.aerial, parcel = study.parcel;
      if (!a || !a.ok || !parcel?.found) {
        return `<div class="aerial-missing">Aerial photo could not load for this address right now.</div>`;
      }
      const W = a.w, H = a.h, box = a.box;
      const mapPt = (p) => ({ x: (p.x - box.minX) / (box.maxX - box.minX) * W, y: (box.maxY - p.y) / (box.maxY - box.minY) * H });
      const poly = polyToSvgPoints(parcel.polygon, mapPt);
      const ftPerPx = (box.maxX - box.minX) / W;
      const barFt = chooseScaleBarFeet((box.maxX - box.minX) * 0.5);
      const barPx = barFt / ftPerPx;
      const blds = (study.buildings && study.buildings.found ? study.buildings.all : []).map((b) => `<polygon points="${polyToSvgPoints(b.polygon, mapPt)}" fill="none" stroke="#ffffff" stroke-width="1.6" stroke-dasharray="6 4" opacity="0.85"/>`).join('');
      return `<figure class="aerial-fig">
          <svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" role="img" aria-label="Aerial photo of the lot with the parcel line">
            <image href="${esc(a.url)}" xlink:href="${esc(a.url)}" x="0" y="0" width="${W}" height="${H}" preserveAspectRatio="none"/>
            <polygon points="${poly}" fill="none" stroke="#111" stroke-width="7" opacity="0.55"/>
            <polygon points="${poly}" fill="none" stroke="#E7CC9A" stroke-width="3.4"/>
            ${blds}
            <g transform="translate(${W - 56}, 62)">${drawCivilNorthArrow(0, 0, 22).replace(/fill="#ffffff"/g, 'fill="#ffffff" fill-opacity="0.9"')}</g>
            <g transform="translate(24, ${H - 30})"><rect x="-10" y="-26" width="${(barPx + 70).toFixed(0)}" height="42" rx="6" fill="#ffffff" fill-opacity="0.86"/><line x1="0" y1="0" x2="${barPx.toFixed(1)}" y2="0" stroke="#111" stroke-width="3"/><line x1="0" y1="-7" x2="0" y2="5" stroke="#111" stroke-width="2"/><line x1="${barPx.toFixed(1)}" y1="-7" x2="${barPx.toFixed(1)}" y2="5" stroke="#111" stroke-width="2"/><text x="${(barPx + 8).toFixed(1)}" y="5" font-family="Montserrat, sans-serif" font-size="17" font-weight="600" fill="#111">${barFt} ft</text></g>
          </svg>
          <figcaption>Parcel line in gold, mapped building outline dashed. ${esc(a.credit)}. Photo date may differ from today.</figcaption>
        </figure>`;
    }

    function renderOnLotTable(study) {
      const ex = study.existing;
      if (!ex || !ex.ok) {
        const note = study.siteCover && study.siteCover.note ? ` (${esc(study.siteCover.note)})` : '';
        return `<div class="banner banner-warn"><div class="banner-title">Driveway, patio and planting areas were not mapped for this address</div><div>Public land cover maps cover King County and Snohomish County. The house outline and lot size below still come from public records${note}.</div></div>`;
      }
      const lot = ex.lot;
      const pct = (v) => `${fmtNum((100 * v) / lot, 1)}%`;
      const body = ex.rows.map((r) => `<tr class="${r.hard ? 'onlot-hard' : 'onlot-soft'}"><td>${esc(r.label)}</td><td class="tabular">${fmtNum(r.sf)} sf</td><td class="tabular">${pct(r.sf)}</td></tr>`).join('');
      return `
        <table class="data-table onlot-table">
          <thead><tr><th>On the lot today</th><th>Area</th><th>Share of lot</th></tr></thead>
          <tbody>${body}
            <tr class="onlot-total"><td><strong>Hard surface total (roofs, paving, decks)</strong></td><td class="tabular"><strong>${fmtNum(ex.hardSf)} sf</strong></td><td class="tabular"><strong>${pct(ex.hardSf)}</strong></td></tr>
            <tr class="onlot-total"><td><strong>Open or planted ground</strong></td><td class="tabular"><strong>${fmtNum(ex.openSf)} sf</strong></td><td class="tabular"><strong>${pct(ex.openSf)}</strong></td></tr>
          </tbody>
        </table>
        <p class="onlot-note">Measured inside the parcel line from ${esc(ex.sourceLabel)}${ex.method === 'polygons' ? '' : '; the county map does not split driveways from patios and walks'}. ${ex.method === 'polygons' ? 'Each square foot of the lot is counted once.' : 'Tree canopy is mapped separately and can overlap paving or roofs.'} Verify on site.</p>`;
    }

    function buildWhatLikelyFitsParagraph(study) {
      const { parcel, zoning, buildings, optimized, lidar, nonSf } = study;
      const std = zoning.standards;
      const sentences = [];

      if (nonSf.flagged) {
        sentences.push('This property shows signs that it may not be a single-family house, so confirm the building type and zoning category before relying on detached-home assumptions.');
      }

      if (!parcel.found) {
        sentences.push('Because a parcel boundary polygon did not return from public GIS, lot coverage and setback room could not be calculated.');
      } else if (!std.coded) {
        sentences.push(std.unrecognizedMsg || 'This zone is not yet in the coded residential table, so confirm setbacks, coverage, and floor area ratio with the local planning department.');
      } else if (!buildings.found) {
        sentences.push(`On this ${fmtSf(parcel.areaSqFt)} parcel in zone ${zoning.code}, the mapped coverage cap is ${std.coveragePct}% (${fmtSf(parcel.areaSqFt * std.coveragePct / 100)}). No mapped building outline was found in public footprint layers, so an on-site measurement is needed to confirm remaining room.`);
      } else if (optimized.type === 'addition') {
        sentences.push(`Based on public parcel and footprint geometry, an attached ${optimized.placement} addition of about ${fmtSf(optimized.areaSqFt)} (${optimized.widthFt} ft by ${optimized.depthFt} ft) appears to fit inside the setback envelope and remaining lot coverage.`);
        sentences.push(`Planning range for an addition of that size is ${optimized.costRange} ($400 to $700 per sq ft), with a typical timeline of 6 to 9 months for construction plus 2 to 3 months for permits.`);
      } else if (optimized.type === 'second-story') {
        sentences.push(`Ground coverage or yard room inside setbacks is tight, so a second story over the existing house (about ${fmtSf(optimized.areaSqFt)} of new upper floor) is the clearest fit within the ${std.heightFt} ft height limit.`);
        sentences.push(`Planning range for a second story of that size is ${optimized.costRange} ($400 to $700 per sq ft), with a typical timeline of 7 to 9 months for construction plus 2 to 3 months for permits.`);
      } else if (optimized.type === 'adu') {
        sentences.push(`A detached ADU of about ${fmtSf(optimized.areaSqFt)} (${optimized.widthFt} ft by ${optimized.depthFt} ft) appears to fit in the ${optimized.placement} inside setbacks and lot coverage. Detached ADUs, whole house remodels, and new custom homes are priced in a written estimate.`);
      } else {
        sentences.push('Current lot coverage or setback clearances leave limited open ground for a standard addition or detached ADU. A whole house remodel, interior kitchen and bath remodel (4 to 8 weeks), or a new custom home (7 to 9 months construction plus 2 to 3 months for permits) is priced in a written estimate.');
      }

      if (lidar.ok && (lidar.share25 >= 10 || lidar.share40 >= 3)) {
        sentences.push(`Lidar terrain sampling shows steeper grades on part of the lot (${fmtNum(lidar.share25, 0)}% at 25% or steeper), which can affect foundation design and critical-area review.`);
      }

      return sentences.join(' ');
    }


    /* =========================================================================
       SIX ARCHITECTURAL & 3D FEASIBILITY SHEETS (SHEETS A-1 TO A-6)
       Pure B&W vector SVG + client-side 3D axonometric renderer.
       No Cityweft. No Google 3D tile stills in print. Unknown stays unknown.
       ========================================================================= */

    function sp6ClipPolyToRect(pts, minX, minY, maxX, maxY) {
      if (!pts || pts.length < 3) return [];
      const clipEdge = (poly, inside, intersect) => {
        const out = [];
        for (let i = 0; i < poly.length; i++) {
          const cur = poly[i];
          const prev = poly[(i + poly.length - 1) % poly.length];
          const cIn = inside(cur);
          const pIn = inside(prev);
          if (cIn) {
            if (!pIn) out.push(intersect(prev, cur));
            out.push(cur);
          } else if (pIn) {
            out.push(intersect(prev, cur));
          }
        }
        return out;
      };
      let out = pts.slice();
      out = clipEdge(out, (p) => p.x >= minX, (a, b) => {
        const t = (minX - a.x) / ((b.x - a.x) || 1e-9);
        return { x: minX, y: a.y + (b.y - a.y) * t };
      });
      out = clipEdge(out, (p) => p.x <= maxX, (a, b) => {
        const t = (maxX - a.x) / ((b.x - a.x) || 1e-9);
        return { x: maxX, y: a.y + (b.y - a.y) * t };
      });
      out = clipEdge(out, (p) => p.y >= minY, (a, b) => {
        const t = (minY - a.y) / ((b.y - a.y) || 1e-9);
        return { x: a.x + (b.x - a.x) * t, y: minY };
      });
      out = clipEdge(out, (p) => p.y <= maxY, (a, b) => {
        const t = (maxY - a.y) / ((b.y - a.y) || 1e-9);
        return { x: a.x + (b.x - a.x) * t, y: maxY };
      });
      return out;
    }

    function sp6HatchPoly(pts2d, spacing, angleDeg) {
      if (!pts2d || pts2d.length < 3 || spacing <= 0) return [];
      const rad = (angleDeg * Math.PI) / 180;
      const c = Math.cos(rad), s = Math.sin(rad);
      const rot = pts2d.map((p) => ({ x: p.x * c + p.y * s, y: -p.x * s + p.y * c }));
      let minY = Infinity, maxY = -Infinity;
      for (const p of rot) {
        if (p.y < minY) minY = p.y;
        if (p.y > maxY) maxY = p.y;
      }
      const segs = [];
      for (let y = minY + spacing * 0.5; y < maxY; y += spacing) {
        const xs = [];
        for (let i = 0; i < rot.length; i++) {
          const a = rot[i], b = rot[(i + 1) % rot.length];
          if ((a.y <= y && b.y > y) || (b.y <= y && a.y > y)) {
            const t = (y - a.y) / (b.y - a.y);
            xs.push(a.x + (b.x - a.x) * t);
          }
        }
        xs.sort((u, v) => u - v);
        for (let k = 0; k + 1 < xs.length; k += 2) {
          const x0 = xs[k], x1 = xs[k + 1];
          if (x1 - x0 < 0.8) continue;
          const p0 = { x: x0 * c - y * s, y: x0 * s + y * c };
          const p1 = { x: x1 * c - y * s, y: x1 * s + y * c };
          segs.push([p0, p1]);
        }
      }
      return segs;
    }

    function sp6ClosestPtOnSeg(p, a, b) {
      const dx = b.x - a.x, dy = b.y - a.y;
      const l2 = dx * dx + dy * dy;
      if (l2 < 1e-9) return { x: a.x, y: a.y, dist: Math.hypot(p.x - a.x, p.y - a.y) };
      let t = ((p.x - a.x) * dx + (p.y - a.y) * dy) / l2;
      t = Math.max(0, Math.min(1, t));
      const qx = a.x + t * dx, qy = a.y + t * dy;
      return { x: qx, y: qy, dist: Math.hypot(p.x - qx, p.y - qy) };
    }

    function sp6NearestPolyToSeg(poly, a, b) {
      let best = { p1: poly[0], p2: a, dist: Infinity };
      // Check vertices of poly against segment ab
      for (const v of poly) {
        const q = sp6ClosestPtOnSeg(v, a, b);
        if (q.dist < best.dist) best = { p1: v, p2: { x: q.x, y: q.y }, dist: q.dist };
      }
      // Check endpoints a, b against edges of poly
      for (let i = 0; i < poly.length; i++) {
        const u = poly[i], v = poly[(i + 1) % poly.length];
        for (const ep of [a, b]) {
          const q = sp6ClosestPtOnSeg(ep, u, v);
          if (q.dist < best.dist) best = { p1: { x: q.x, y: q.y }, p2: ep, dist: q.dist };
        }
      }
      return best;
    }

    function sp6BuildingHeight(attrs, fallbackFt) {
      if (!attrs || typeof attrs !== 'object') return fallbackFt;
      const keys = ['ht_95', 'ht_max', 'HEIGHT', 'BLDG_HGT', 'MAX_HGT', 'HGT_MAX', 'Height', 'height', 'ROOF_HT', 'APEX_HT'];
      for (const k of keys) {
        const v = Number(attrs[k]);
        if (Number.isFinite(v) && v >= 6 && v <= 160) return v;
      }
      const st = Number(attrs.STORIES || attrs.NUM_STORIE || attrs.stories);
      if (Number.isFinite(st) && st >= 1 && st <= 12) return st * 10 + 4;
      return fallbackFt;
    }

    function sp6SampleZ(dem, x, y) {
      if (!dem || !dem.ok || !dem.z) return 0;
      const fc = (x - dem.box.minX) / dem.cx - 0.5;
      const fr = (dem.box.maxY - y) / dem.cy - 0.5;
      const c0 = Math.max(0, Math.min(dem.w - 1, Math.floor(fc)));
      const r0 = Math.max(0, Math.min(dem.h - 1, Math.floor(fr)));
      const c1 = Math.min(dem.w - 1, c0 + 1);
      const r1 = Math.min(dem.h - 1, r0 + 1);
      const tx = Math.max(0, Math.min(1, fc - c0));
      const ty = Math.max(0, Math.min(1, fr - r0));
      const z00 = dem.z[r0 * dem.w + c0];
      const z10 = dem.z[r0 * dem.w + c1];
      const z01 = dem.z[r1 * dem.w + c0];
      const z11 = dem.z[r1 * dem.w + c1];
      const vals = [z00, z10, z01, z11].filter(Number.isFinite);
      if (!vals.length) return 0;
      const avg = vals.reduce((s, v) => s + v, 0) / vals.length;
      const a = Number.isFinite(z00) ? z00 : avg;
      const b = Number.isFinite(z10) ? z10 : avg;
      const c = Number.isFinite(z01) ? z01 : avg;
      const d = Number.isFinite(z11) ? z11 : avg;
      return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty;
    }

    function sp6Axo(azDeg, elDeg) {
      const th = (azDeg * Math.PI) / 180;
      const ph = (elDeg * Math.PI) / 180;
      const ct = Math.cos(th), st = Math.sin(th);
      const cp = Math.cos(ph), sp = Math.sin(ph);
      const vx = st * cp, vy = -ct * cp, vz = sp;
      let sc = 1, ox = 0, oy = 0;
      const rx = (x, y) => x * ct + y * st;
      const ry = (x, y, z) => (-x * st + y * ct) * sp + z * cp;
      return {
        rx,
        ry,
        depth(x, y, z) { return x * vx + y * vy + z * vz; },
        facing(n) { return n[0] * vx + n[1] * vy + n[2] * vz > 0; },
        fit(pts3, box2d) {
          let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
          for (const pt of pts3) {
            const u = rx(pt[0], pt[1]), v = ry(pt[0], pt[1], pt[2]);
            if (u < x0) x0 = u; if (u > x1) x1 = u;
            if (v < y0) y0 = v; if (v > y1) y1 = v;
          }
          const [bx0, by0, bx1, by1] = box2d;
          sc = Math.min((bx1 - bx0) / Math.max(x1 - x0, 1e-6), (by1 - by0) / Math.max(y1 - y0, 1e-6));
          ox = (bx0 + bx1) / 2 - ((x0 + x1) / 2) * sc;
          oy = (by0 + by1) / 2 + ((y0 + y1) / 2) * sc;
        },
        p(x, y, z) {
          return { x: ox + rx(x, y) * sc, y: oy - ry(x, y, z) * sc };
        }
      };
    }

    function sp6ShadeVal(n, L = [-0.55, -0.35, 0.76]) {
      const len = Math.hypot(n[0], n[1], n[2]) || 1;
      const d = (n[0] * L[0] + n[1] * L[1] + n[2] * L[2]) / len;
      return Math.max(0.28, Math.min(1.0, 0.62 + 0.38 * d));
    }

    function sp6Gray(v) {
      const g = Math.max(0, Math.min(255, Math.round(v)));
      return `rgb(${g},${g},${g})`;
    }

    function sp6PtsStr(pts) {
      return pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
    }

    function sp6Drape(axo, ring, dem, baseZ, lift = 0.4, stepFt = 8) {
      const out = [];
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i], b = ring[(i + 1) % ring.length];
        const L = Math.hypot(b.x - a.x, b.y - a.y);
        const n = Math.max(1, Math.ceil(L / stepFt));
        for (let k = 0; k < n; k++) {
          const t = k / n;
          const x = a.x + (b.x - a.x) * t;
          const y = a.y + (b.y - a.y) * t;
          const z = (dem && dem.ok ? sp6SampleZ(dem, x, y) - baseZ : 0) + lift;
          out.push(axo.p(x, y, z));
        }
      }
      if (out.length) out.push(out[0]);
      return out;
    }

    function sp6BuildSkirt(axo, cx, cy, half, dem, baseZ, floorZ) {
      const parts = [];
      const sides = [
        [[-half, -half], [half, -half], [0, -1, 0]],
        [[half, -half], [half, half], [1, 0, 0]],
        [[half, half], [-half, half], [0, 1, 0]],
        [[-half, half], [-half, -half], [-1, 0, 0]]
      ];
      for (const [a0, b0, n] of sides) {
        if (!axo.facing(n)) continue;
        const top = [];
        const steps = 14;
        for (let k = 0; k <= steps; k++) {
          const t = k / steps;
          const x = cx + a0[0] + (b0[0] - a0[0]) * t;
          const y = cy + a0[1] + (b0[1] - a0[1]) * t;
          const z = dem && dem.ok ? sp6SampleZ(dem, x, y) - baseZ : 0;
          top.push(axo.p(x, y, z));
        }
        const bot = [axo.p(cx + b0[0], cy + b0[1], floorZ), axo.p(cx + a0[0], cy + a0[1], floorZ)];
        const tone = sp6Gray(150 * sp6ShadeVal(n) + 18);
        parts.push(`<polygon points="${sp6PtsStr(top.concat(bot))}" fill="${tone}" stroke="#222222" stroke-width="0.6" stroke-linejoin="round"/>`);
      }
      return parts.join('');
    }

    function sp6BuildTerrainMesh(axo, cx, cy, half, step, allParcels, dem, baseZ, toneLot = 246, toneRow = 198) {
      const items = [];
      const xs = [], ys = [];
      const nSteps = Math.max(8, Math.round((half * 2) / step));
      const dx = (half * 2) / nSteps;
      for (let i = 0; i <= nSteps; i++) {
        xs.push(cx - half + i * dx);
        ys.push(cy - half + i * dx);
      }
      const hasParcels = allParcels && allParcels.length > 0;
      const inAnyParcel = (px, py) => {
        if (!hasParcels) return true;
        for (const poly of allParcels) {
          if (pointInPolygon({ x: px, y: py }, poly)) return true;
        }
        return false;
      };
      for (let i = 0; i < nSteps; i++) {
        for (let j = 0; j < nSteps; j++) {
          const x0 = xs[i], x1 = xs[i + 1], y0 = ys[j], y1 = ys[j + 1];
          const z00 = dem && dem.ok ? sp6SampleZ(dem, x0, y0) - baseZ : 0;
          const z10 = dem && dem.ok ? sp6SampleZ(dem, x1, y0) - baseZ : 0;
          const z11 = dem && dem.ok ? sp6SampleZ(dem, x1, y1) - baseZ : 0;
          const z01 = dem && dem.ok ? sp6SampleZ(dem, x0, y1) - baseZ : 0;
          const mx = (x0 + x1) * 0.5, my = (y0 + y1) * 0.5, mz = (z00 + z10 + z11 + z01) * 0.25;
          const nx = -(z10 - z00 + z11 - z01) / (2 * dx);
          const ny = -(z01 - z00 + z11 - z10) / (2 * dx);
          const sh = sp6ShadeVal([nx, ny, 1]);
          const baseTone = inAnyParcel(mx, my) ? toneLot : toneRow;
          const fill = sp6Gray(baseTone * sh);
          const pts = [axo.p(x0, y0, z00), axo.p(x1, y0, z10), axo.p(x1, y1, z11), axo.p(x0, y1, z01)];
          items.push({ depth: axo.depth(mx, my, mz), kind: 'poly', pts, fill, stroke: fill, w: 0.35 });
        }
      }
      items.sort((a, b) => a.depth - b.depth);
      return items.map((it) => `<polygon points="${sp6PtsStr(it.pts)}" fill="${it.fill}" stroke="${it.stroke}" stroke-width="${it.w}"/>`).join('');
    }

    function sp6BuildBuildingItems(axo, poly, heightFt, baseZ, opts = {}) {
      const fillTop = opts.fillTop || '#fbfbfb';
      const wallBase = opts.wallBase || 156;
      const stroke = opts.stroke || '#2a2a2a';
      const w = opts.w || 0.4;
      const tag = opts.tag || null;
      const items = [];
      const ring = ensureCCW(poly);
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i], b = ring[(i + 1) % ring.length];
        const L = Math.hypot(b.x - a.x, b.y - a.y);
        if (L < 0.3) continue;
        const n = [(b.y - a.y) / L, -(b.x - a.x) / L, 0];
        if (!axo.facing(n)) continue;
        const pts = [
          axo.p(a.x, a.y, baseZ),
          axo.p(b.x, b.y, baseZ),
          axo.p(b.x, b.y, baseZ + heightFt),
          axo.p(a.x, a.y, baseZ + heightFt)
        ];
        const d = axo.depth((a.x + b.x) * 0.5, (a.y + b.y) * 0.5, baseZ + heightFt * 0.5);
        items.push({ depth: d, kind: 'poly', pts, fill: sp6Gray(wallBase * sp6ShadeVal(n) + 46), stroke, w, tag });
      }
      const c = polygonCentroid(ring);
      const topPts = ring.map((pt) => axo.p(pt.x, pt.y, baseZ + heightFt));
      items.push({ depth: axo.depth(c.x, c.y, baseZ + heightFt) + 0.12, kind: 'poly', pts: topPts, fill: fillTop, stroke, w, tag });
      return items;
    }

    function sp6WrapLines(text, maxChars) {
      const words = String(text || '').split(' ').filter(Boolean);
      const lines = [];
      let cur = '';
      for (const word of words) {
        if (cur && (cur.length + 1 + word.length) > maxChars) {
          lines.push(cur);
          cur = word;
        } else {
          cur = cur ? cur + ' ' + word : word;
        }
      }
      if (cur) lines.push(cur);
      return lines;
    }

    function sp6Para(parts, x, y, text, maxChars, opts = {}) {
      const size = opts.size || 7.6;
      const weight = opts.weight || 'normal';
      const fill = opts.fill || '#222222';
      const lh = size * 1.38;
      const lines = sp6WrapLines(text, maxChars);
      let yy = y;
      for (const ln of lines) {
        parts.push(`<text x="${x.toFixed(1)}" y="${yy.toFixed(1)}" font-family="Montserrat, Arial, sans-serif" font-size="${size}" font-weight="${weight}" fill="${fill}">${esc(ln)}</text>`);
        yy += lh;
      }
      return yy;
    }

    function sp6ColHead(parts, x, w, y, title) {
      parts.push(`<text x="${x}" y="${y}" font-family="Montserrat, Arial, sans-serif" font-size="7.4" font-weight="700" letter-spacing="1.2" fill="#000000">${esc(title.toUpperCase())}</text>`);
      parts.push(`<line x1="${x}" y1="${y + 3.5}" x2="${x + w}" y2="${y + 3.5}" stroke="#000000" stroke-width="0.6"/>`);
      return y + 15;
    }

    function sp6Badge(parts, x, y, state) {
      const map = {
        data: { label: 'Public data', fill: '#e6e6e6', stroke: 'none', text: '#000000' },
        confirmed: { label: 'Coded zone', fill: '#111111', stroke: '#111111', text: '#ffffff' },
        nyc: { label: 'Not yet confirmed', fill: '#ffffff', stroke: '#000000', text: '#000000' },
        na: { label: 'Not available', fill: '#ffffff', stroke: '#888888', text: '#444444' },
        illustrative: { label: 'Illustrative only', fill: '#ffffff', stroke: '#000000', text: '#000000' }
      };
      const cfg = map[state] || map.data;
      const bw = Math.max(54, cfg.label.length * 4.7 + 12);
      parts.push(`<rect x="${x}" y="${y}" width="${bw.toFixed(1)}" height="11.5" fill="${cfg.fill}" stroke="${cfg.stroke}" stroke-width="0.6"/>`);
      parts.push(`<text x="${(x + bw / 2).toFixed(1)}" y="${(y + 8.3).toFixed(1)}" font-family="Montserrat, Arial, sans-serif" font-size="6.8" font-weight="600" text-anchor="middle" fill="${cfg.text}">${esc(cfg.label)}</text>`);
      return y + 16;
    }

    function sp6Row(parts, x, w, y, label, value, state, note) {
      parts.push(`<text x="${x}" y="${y}" font-family="Montserrat, Arial, sans-serif" font-size="7.4" fill="#333333">${esc(label)}</text>`);
      let yy = y + 10.5;
      if (value) yy = sp6Para(parts, x, yy, value, Math.floor(w / 5.2), { size: 8.4, weight: '700', fill: '#000000' });
      if (state) yy = sp6Badge(parts, x, yy - 2, state);
      if (note) yy = sp6Para(parts, x, yy + 5.5, note, Math.floor(w / 4.45), { size: 7.0, fill: '#444444' });
      return yy + 6;
    }

    function sp6SheetShell(sheetCode, pageIdx, title, subtitle, footerCenter, parcelLabel, bodySvgParts) {
      const dateStr = new Date().toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
      return `<svg class="sp6-svg" viewBox="0 0 792 612" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${esc(sheetCode + ' ' + title)}">
        <rect x="0" y="0" width="792" height="612" fill="#ffffff"/>
        <text x="30" y="42" font-family="Montserrat, Arial, sans-serif" font-size="17.5" font-weight="700" fill="#000000">${esc(title)}</text>
        <text x="30" y="56" font-family="Montserrat, Arial, sans-serif" font-size="8.0" fill="#333333">${esc(subtitle)}</text>
        <text x="762" y="42" font-family="Montserrat, Arial, sans-serif" font-size="8.0" font-weight="600" letter-spacing="1.2" text-anchor="end" fill="#222222">${esc(sheetCode)} &middot; PAGE ${pageIdx} OF 6</text>
        ${bodySvgParts.join('')}
        <line x1="30" y1="572" x2="762" y2="572" stroke="#000000" stroke-width="0.9"/>
        <text x="30" y="586" font-family="Montserrat, Arial, sans-serif" font-size="7.2" letter-spacing="1.0" fill="#222222">FEASIBILITY STUDY | ${esc(parcelLabel)} | ${esc(dateStr)}</text>
        <text x="412" y="586" font-family="Montserrat, Arial, sans-serif" font-size="7.2" letter-spacing="1.1" text-anchor="middle" fill="#222222">${esc(footerCenter.toUpperCase())}</text>
        <text x="762" y="586" font-family="Montserrat, Arial, sans-serif" font-size="7.8" font-weight="700" letter-spacing="0.9" text-anchor="end" fill="#000000">PACIFIC PRO GROUP</text>
        <text x="762" y="596" font-family="Montserrat, Arial, sans-serif" font-size="6.4" letter-spacing="0.8" text-anchor="end" fill="#555555">WA REG. # PACIFPG765OF</text>
      </svg>`;
    }

    function sp6NorthArrow(parts, x, y, size = 28) {
      parts.push(`<polygon points="${x},${y - size * 0.55} ${x - size * 0.22},${y + size * 0.35} ${x},${y + size * 0.14} ${x + size * 0.22},${y + size * 0.35}" fill="#000000"/>`);
      parts.push(`<text x="${x}" y="${y - size * 0.68}" font-family="Montserrat, Arial, sans-serif" font-size="7.2" font-weight="700" text-anchor="middle" fill="#000000">N</text>`);
    }

    function sp6ScaleBar(parts, x, y, pxPerFt, maxWidthPx = 150) {
      const niceFeet = [10, 20, 30, 40, 50, 60, 80, 100, 150, 200, 300];
      let totalFt = 60;
      for (const ft of niceFeet) {
        if (ft * pxPerFt <= maxWidthPx && ft * pxPerFt >= 60) totalFt = ft;
      }
      const w = totalFt * pxPerFt;
      const segs = 4;
      const sw = w / segs;
      const ftPerIn = Math.round((72 / Math.max(pxPerFt, 0.01)) / 5) * 5 || Math.round(72 / Math.max(pxPerFt, 0.01));
      parts.push(`<text x="${x}" y="${y - 6}" font-family="Montserrat, Arial, sans-serif" font-size="7.0" letter-spacing="0.6" fill="#000000">GRAPHIC SCALE  1 inch = approx. ${ftPerIn} feet</text>`);
      for (let i = 0; i < segs; i++) {
        parts.push(`<rect x="${(x + i * sw).toFixed(1)}" y="${y}" width="${sw.toFixed(1)}" height="4.5" fill="${i % 2 === 0 ? '#000000' : '#ffffff'}" stroke="#000000" stroke-width="0.6"/>`);
      }
      for (let i = 0; i <= segs; i++) {
        const val = Math.round((totalFt / segs) * i);
        parts.push(`<text x="${(x + i * sw).toFixed(1)}" y="${y + 13}" font-family="Montserrat, Arial, sans-serif" font-size="6.5" text-anchor="middle" fill="#000000">${val}</text>`);
      }
      parts.push(`<text x="${(x + w + 8).toFixed(1)}" y="${y + 4.5}" font-family="Montserrat, Arial, sans-serif" font-size="6.5" fill="#000000">feet</text>`);
      // 1-inch print check bar (72pt in 792x612 letter landscape)
      parts.push(`<line x1="${x}" y1="${y + 23}" x2="${x + 72}" y2="${y + 23}" stroke="#000000" stroke-width="0.8"/>`);
      parts.push(`<line x1="${x}" y1="${y + 20}" x2="${x}" y2="${y + 26}" stroke="#000000" stroke-width="0.8"/>`);
      parts.push(`<line x1="${x + 72}" y1="${y + 20}" x2="${x + 72}" y2="${y + 26}" stroke="#000000" stroke-width="0.8"/>`);
      parts.push(`<text x="${x + 79}" y="${y + 25.5}" font-family="Montserrat, Arial, sans-serif" font-size="6.4" fill="#333333">Check bar: 1 inch when printed at full size (11 by 8.5 in)</text>`);
    }

    function sp6DetectFrontage(parcelPoly, neighborPolys, addrPt) {
      const simplified = simplifyClosedPolygon(parcelPoly, 0.75);
      const edges = [];
      for (let i = 0; i < simplified.length; i++) {
        const a = simplified[i], b = simplified[(i + 1) % simplified.length];
        const L = Math.hypot(b.x - a.x, b.y - a.y);
        if (L < 1) continue;
        edges.push({
          idx: edges.length,
          a,
          b,
          len: L,
          nx: (b.y - a.y) / L,
          ny: -(b.x - a.x) / L,
          mid: { x: (a.x + b.x) * 0.5, y: (a.y + b.y) * 0.5 }
        });
      }
      const frontageIndices = [];
      if (neighborPolys && neighborPolys.length > 0) {
        for (const e of edges) {
          if (e.len < 15) continue;
          let hits = 0;
          for (const t of [0.25, 0.5, 0.75]) {
            const px = e.a.x + (e.b.x - e.a.x) * t + e.nx * 12;
            const py = e.a.y + (e.b.y - e.a.y) * t + e.ny * 12;
            for (const np of neighborPolys) {
              if (pointInPolygon({ x: px, y: py }, np)) { hits++; break; }
            }
          }
          if (hits === 0) frontageIndices.push(e.idx);
        }
      }
      if (!frontageIndices.length && edges.length) {
        let best = 0, bestD = Infinity;
        for (const e of edges) {
          if (e.len < 10 && edges.some((o) => o.len >= 10)) continue;
          const d = pointToSegmentDist(addrPt || { x: 0, y: 0 }, e.a, e.b);
          if (d < bestD) { bestD = d; best = e.idx; }
        }
        frontageIndices.push(best);
      }
      return { simplified, edges, frontageIndices };
    }

    async function fetchSixPagesContext(geo, parcel, zoning) {
      const ctx = {
        ok: false,
        neighborParcels: [],
        neighborBuildings: [],
        hoodDem: null,
        femaPolys: [],
        zoningPolys: [],
        femaPanel: null
      };
      if (!parcel || !parcel.found || !parcel.projector) return ctx;
      const proj = parcel.projector;
      const pc = polygonCentroid(parcel.polygon);
      const halfHood = 360;
      const sw = proj.toLonLat(pc.x - halfHood, pc.y - halfHood);
      const ne = proj.toLonLat(pc.x + halfHood, pc.y + halfHood);
      const envStr = `${sw.lon.toFixed(6)},${sw.lat.toFixed(6)},${ne.lon.toFixed(6)},${ne.lat.toFixed(6)}`;

      const inSnoCo = geo.lat >= 47.765 && geo.lat <= 48.32 && geo.lon >= -122.45 && geo.lon <= -121.00;
      const inKing = geo.lat >= 47.08 && geo.lat <= 47.78 && geo.lon >= -122.55 && geo.lon <= -121.06;
      const inSeattle = geo.lat >= 47.49 && geo.lat <= 47.745 && geo.lon >= -122.44 && geo.lon <= -122.23;
      const inWa = geo.lat >= 45.5 && geo.lat <= 49.05 && geo.lon >= -124.8 && geo.lon <= -116.9;

      const parcelUrl = inSnoCo ? ENDPOINTS.snoCoParcels : (inKing ? ENDPOINTS.kingParcels : (inWa ? ENDPOINTS.waParcels : null));
      const bldgUrl = inSeattle ? ENDPOINTS.bldgSeattle : (inSnoCo ? ENDPOINTS.bldgSnoCo : ENDPOINTS.bldgMsbfp2);

      const qArcGis = async (url, outFields, maxRec = 140, timeoutMs = 8000) => {
        if (!url) return [];
        const params = new URLSearchParams({
          f: 'json',
          geometry: envStr,
          geometryType: 'esriGeometryEnvelope',
          inSR: '4326',
          outSR: '4326',
          spatialRel: 'esriSpatialRelIntersects',
          returnGeometry: 'true',
          outFields,
          resultRecordCount: String(maxRec)
        });
        const data = await fetchJson(`${url}?${params}`, { retry: false }, timeoutMs, 'Neighborhood GIS');
        return data?.features || [];
      };

      const fetchHoodDem = async () => {
        const box0 = {
          minLon: sw.lon, minLat: sw.lat, maxLon: ne.lon, maxLat: ne.lat,
          minX: pc.x - halfHood, minY: pc.y - halfHood, maxX: pc.x + halfHood, maxY: pc.y + halfHood
        };
        const sz = degSquareSize(box0, 44, 'rows');
        const w = sz.w, h = sz.h;
        const box = exportedExtent(box0, w, h, proj);
        const params = new URLSearchParams({
          bbox: `${box.minLon.toFixed(7)},${box.minLat.toFixed(7)},${box.maxLon.toFixed(7)},${box.maxLat.toFixed(7)}`,
          bboxSR: '4326', imageSR: '4326', size: `${w},${h}`, format: 'bsq', pixelType: 'F32',
          noData: '-9999', interpolation: 'RSP_BilinearInterpolation', f: 'image'
        });
        const buf = await fetchBinary(`${SITE_ENDPOINTS.demExport}?${params}`, 10000, 'USGS 3DEP neighborhood DEM');
        if (!buf || buf.byteLength < w * h * 4) return null;
        const raw = new Float32Array(buf.slice(0, w * h * 4));
        const z = new Float64Array(w * h);
        let good = 0;
        for (let i = 0; i < w * h; i++) {
          const v = raw[i];
          if (Number.isFinite(v) && v > -500 && v < 9000) { z[i] = v * FT_PER_M; good++; } else z[i] = NaN;
        }
        if (good < w * h * 0.4) return null;
        const cx = (box.maxX - box.minX) / w, cy = (box.maxY - box.minY) / h;
        return {
          ok: true, w, h, cx, cy, box, z,
          cellXY: (c, r) => ({ x: box.minX + (c + 0.5) * cx, y: box.maxY - (r + 0.5) * cy })
        };
      };

      let zoneUrl = null;
      const zSrc = (zoning && zoning.sourceName) || '';
      if (/Edmonds/i.test(zSrc)) zoneUrl = ENDPOINTS.zoneEdmonds;
      else if (/Seattle/i.test(zSrc)) zoneUrl = ENDPOINTS.zoneSeattle;
      else if (/Woodway/i.test(zSrc)) zoneUrl = ENDPOINTS.zoneWoodway;
      else if (/Mountlake/i.test(zSrc)) zoneUrl = ENDPOINTS.zoneMlt;
      else if (/King/i.test(zSrc)) zoneUrl = ENDPOINTS.zoneKing;
      else if (/Snohomish/i.test(zSrc)) zoneUrl = ENDPOINTS.zoneSnoCo;

      const [parcelsRes, bldgsRes, demRes, femaRes, zoneRes] = await Promise.allSettled([
        qArcGis(parcelUrl, '*', 140, 8000),
        qArcGis(bldgUrl, '*', 150, 8000),
        fetchHoodDem(),
        qArcGis(ENDPOINTS.femaNfhl, 'FLD_ZONE,ZONE_SUBTY,SFHA_TF,DFIRM_ID', 35, 7000),
        qArcGis(zoneUrl, '*', 30, 7000)
      ]);

      const subjArea = parcel.areaSqFt || 1;
      if (parcelsRes.status === 'fulfilled') {
        for (const f of parcelsRes.value) {
          const ring0 = f?.geometry?.rings?.[0];
          if (!ring0 || ring0.length < 4) continue;
          const pts = ensureCCW(ring0.map(([lon, lat]) => proj.toFeet(lon, lat)));
          if (pts.length < 3) continue;
          const c = polygonCentroid(pts);
          const area = Math.abs(ringSignedArea(pts));
          // Skip subject parcel itself
          if (Math.hypot(c.x - pc.x, c.y - pc.y) < 12 && Math.abs(area - subjArea) / subjArea < 0.2) continue;
          ctx.neighborParcels.push(pts);
        }
      }

      if (bldgsRes.status === 'fulfilled') {
        for (const f of bldgsRes.value) {
          const ring0 = f?.geometry?.rings?.[0];
          if (!ring0 || ring0.length < 4) continue;
          const pts = ensureCCW(ring0.map(([lon, lat]) => proj.toFeet(lon, lat)));
          if (pts.length < 3) continue;
          const area = Math.abs(ringSignedArea(pts));
          if (area < 80) continue;
          const c = polygonCentroid(pts);
          const isSubject = pointInPolygon(c, parcel.polygon);
          ctx.neighborBuildings.push({
            poly: pts,
            heightFt: sp6BuildingHeight(f.attributes, isSubject ? 16 : 15),
            hasHeightAttr: Number.isFinite(Number(f.attributes?.ht_95 || f.attributes?.HEIGHT || f.attributes?.BLDG_HGT)),
            isSubject
          });
        }
      }

      if (demRes.status === 'fulfilled' && demRes.value) {
        ctx.hoodDem = demRes.value;
      }

      if (femaRes.status === 'fulfilled') {
        for (const f of femaRes.value) {
          const ring0 = f?.geometry?.rings?.[0];
          if (!ring0 || ring0.length < 4) continue;
          const pts = ensureCCW(ring0.map(([lon, lat]) => proj.toFeet(lon, lat)));
          const a = f.attributes || {};
          const code = String(a.FLD_ZONE || '').trim();
          const sfha = a.SFHA_TF === 'T' || /^[AV]/i.test(code);
          ctx.femaPolys.push({ poly: pts, zone: code, subty: a.ZONE_SUBTY || '', sfha });
        }
      }

      if (zoneRes.status === 'fulfilled') {
        for (const f of zoneRes.value) {
          const ring0 = f?.geometry?.rings?.[0];
          if (!ring0 || ring0.length < 4) continue;
          const pts = ensureCCW(ring0.map(([lon, lat]) => proj.toFeet(lon, lat)));
          const a = f.attributes || {};
          const zc = pickAttr(a, ['ZONING', 'ZONE', 'ZONE_CODE', 'ZONING_CODE', 'ZONING_LAB', 'ZONECLASS', 'LABEL']) || '';
          ctx.zoningPolys.push({ poly: pts, code: String(zc).trim() });
        }
      }

      ctx.ok = true;
      return ctx;
    }

    function sp6IllustrativeAddition(study, frontEdge) {
      if (study.optimized && study.optimized.additionPolygon && study.optimized.additionPolygon.length >= 3) {
        return {
          poly: ensureCCW(study.optimized.additionPolygon),
          areaSqFt: Math.round(Math.abs(ringSignedArea(study.optimized.additionPolygon))),
          source: 'planning sketch'
        };
      }
      const house = study.buildings?.primary?.polygon;
      if (!house || house.length < 3 || !study.parcel?.found) return null;
      const hb = getBounds(house);
      const pb = study.parcel.bboxLocal;
      // Place an illustrative 14 x 20 ft block behind the house (away from frontEdge)
      const fn = frontEdge ? { x: frontEdge.nx, y: frontEdge.ny } : { x: 0, y: -1 };
      const intoX = -fn.x, intoY = -fn.y;
      const hc = polygonCentroid(house);
      const w = Math.min(20, Math.max(12, Math.round((hb.width || 24) * 0.55)));
      const d = 14;
      // Find furthest house point in into-lot direction
      let maxProj = -Infinity;
      for (const p of house) {
        const pr = (p.x - hc.x) * intoX + (p.y - hc.y) * intoY;
        if (pr > maxProj) maxProj = pr;
      }
      const px = -intoY, py = intoX;
      const cx0 = hc.x + intoX * (maxProj + d * 0.5);
      const cy0 = hc.y + intoY * (maxProj + d * 0.5);
      const cand = [
        { x: cx0 - px * w * 0.5 - intoX * d * 0.5, y: cy0 - py * w * 0.5 - intoY * d * 0.5 },
        { x: cx0 + px * w * 0.5 - intoX * d * 0.5, y: cy0 + py * w * 0.5 - intoY * d * 0.5 },
        { x: cx0 + px * w * 0.5 + intoX * d * 0.5, y: cy0 + py * w * 0.5 + intoY * d * 0.5 },
        { x: cx0 - px * w * 0.5 + intoX * d * 0.5, y: cy0 - py * w * 0.5 + intoY * d * 0.5 }
      ];
      if (cand.every((p) => p.x >= pb.minX && p.x <= pb.maxX && p.y >= pb.minY && p.y <= pb.maxY)) {
        return { poly: ensureCCW(cand), areaSqFt: w * d, source: 'illustrative example' };
      }
      return null;
    }

    /* ---------- SHEET A-1: PRELIMINARY PARCEL DIAGRAM (TO SCALE) ---------- */
    function renderSheetA1(study, ctx) {
      const { parcel, buildings, geocode, zoning } = study;
      const parts = [];
      const DRAW = [30, 72, 546, 488];
      const COLX = 566, COLW = 196;
      const parcelLabel = parcel.meta?.parcelId ? `PARCEL ${parcel.meta.parcelId}` : 'SUBJECT LOT';

      if (!parcel.found) {
        parts.push(`<rect x="${DRAW[0]}" y="${DRAW[1]}" width="${DRAW[2] - DRAW[0]}" height="${DRAW[3] - DRAW[1]}" fill="#fafafa" stroke="#cccccc" stroke-width="0.8"/>`);
        sp6Para(parts, DRAW[0] + 24, DRAW[1] + 40, 'Parcel boundary geometry is not available in public GIS for this address. A to-scale preliminary parcel diagram cannot be drawn without mapped lot lines.', 68, { size: 9.5, fill: '#333333' });
      } else {
        const bb = parcel.bboxLocal;
        const pad = Math.max(28, Math.max(bb.width, bb.height) * 0.24);
        const wMinX = bb.minX - pad, wMaxX = bb.maxX + pad;
        const wMinY = bb.minY - pad, wMaxY = bb.maxY + pad;
        const dw = DRAW[2] - DRAW[0], dh = DRAW[3] - DRAW[1];
        const pxPerFt = Math.min(dw / Math.max(wMaxX - wMinX, 20), dh / Math.max(wMaxY - wMinY, 20));
        const cx = (wMinX + wMaxX) * 0.5, cy = (wMinY + wMaxY) * 0.5;
        const sx = (DRAW[0] + DRAW[2]) * 0.5, sy = (DRAW[1] + DRAW[3]) * 0.5;
        const P = (x, y) => ({ x: sx + (x - cx) * pxPerFt, y: sy - (y - cy) * pxPerFt });
        const clipId = getRunUid('sp6a1');
        parts.push(`<defs><clipPath id="${clipId}"><rect x="${DRAW[0]}" y="${DRAW[1]}" width="${dw}" height="${dh}"/></clipPath></defs>`);
        parts.push(`<rect x="${DRAW[0]}" y="${DRAW[1]}" width="${dw}" height="${dh}" fill="#ffffff" stroke="#d8d8d8" stroke-width="0.6"/>`);

        // Clipped neighbor context
        const inner = [];
        for (const np of (ctx.neighborParcels || [])) {
          const cl = sp6ClipPolyToRect(np, wMinX - 40, wMinY - 40, wMaxX + 40, wMaxY + 40);
          if (cl.length >= 3) {
            inner.push(`<polygon points="${sp6PtsStr(cl.map((q) => P(q.x, q.y)))}" fill="none" stroke="#a6a6a6" stroke-width="0.45"/>`);
          }
        }
        for (const nb of (ctx.neighborBuildings || [])) {
          if (nb.isSubject) continue;
          const cl = sp6ClipPolyToRect(nb.poly, wMinX - 40, wMinY - 40, wMaxX + 40, wMaxY + 40);
          if (cl.length >= 3) {
            inner.push(`<polygon points="${sp6PtsStr(cl.map((q) => P(q.x, q.y)))}" fill="#f7f7f7" stroke="#9a9a9a" stroke-width="0.45"/>`);
          }
        }
        parts.push(`<g clip-path="url(#${clipId})">${inner.join('')}</g>`);

        // Street side detection + heavy frontage highlight
        const frontInfo = sp6DetectFrontage(parcel.polygon, ctx.neighborParcels, parcel.addressPointLocal);
        const frontSet = new Set(frontInfo.frontageIndices);
        for (const fi of frontInfo.frontageIndices) {
          const e = frontInfo.edges[fi];
          if (!e) continue;
          const pA = P(e.a.x + e.nx * 1.4, e.a.y + e.ny * 1.4);
          const pB = P(e.b.x + e.nx * 1.4, e.b.y + e.ny * 1.4);
          parts.push(`<line x1="${pA.x.toFixed(1)}" y1="${pA.y.toFixed(1)}" x2="${pB.x.toFixed(1)}" y2="${pB.y.toFixed(1)}" stroke="#000000" stroke-width="1.5"/>`);
          const m = P(e.mid.x + e.nx * 13, e.mid.y + e.ny * 13);
          let ang = -Math.atan2(e.b.y - e.a.y, e.b.x - e.a.x) * 180 / Math.PI;
          if (ang > 90) ang -= 180;
          if (ang < -90) ang += 180;
          parts.push(`<text x="${m.x.toFixed(1)}" y="${m.y.toFixed(1)}" font-family="Montserrat, Arial, sans-serif" font-size="6.8" font-weight="600" letter-spacing="1.3" text-anchor="middle" fill="#111111" transform="rotate(${ang.toFixed(1)} ${m.x.toFixed(1)} ${m.y.toFixed(1)})">STREET SIDE</text>`);
        }

        // Subject parcel outline (heavy continuous)
        parts.push(`<polygon points="${sp6PtsStr(parcel.polygon.map((q) => P(q.x, q.y)))}" fill="none" stroke="#000000" stroke-width="1.75"/>`);

        // Existing house roof outline + label box (computed early for collision avoidance!)
        const house = buildings.found && buildings.primary ? buildings.primary.polygon : null;
        let houseBox = null;
        if (house) {
          const hPts = house.map((q) => P(q.x, q.y));
          parts.push(`<polygon points="${sp6PtsStr(hPts)}" fill="#ffffff" stroke="#000000" stroke-width="0.9"/>`);
          // Draw secondary structures on lot if any
          for (let i = 1; i < (buildings.all || []).length; i++) {
            const subPts = buildings.all[i].polygon.map((q) => P(q.x, q.y));
            parts.push(`<polygon points="${sp6PtsStr(subPts)}" fill="#f3f3f3" stroke="#333333" stroke-width="0.6"/>`);
          }
          const hc = polygonInteriorPoint(house);
          const hp = P(hc.x, hc.y);
          houseBox = { x: hp.x, y: hp.y, w: 94, h: 22 };
        }

        // Approximate roof-to-lot-line clearances (Alex's Dec 17 decision: show with approximate note + zero overlap!)
        const placedBoxes = houseBox ? [{ x0: houseBox.x - houseBox.w / 2 - 6, y0: houseBox.y - houseBox.h / 2 - 6, x1: houseBox.x + houseBox.w / 2 + 6, y1: houseBox.y + houseBox.h / 2 + 6 }] : [];
        // Pre-register whole-foot edge label boxes so clearance pills never collide with edge labels
        for (const e of frontInfo.edges) {
          if (e.len < 6) continue;
          const offFt = frontSet.has(e.idx) ? 23 : 9;
          const em = P(e.mid.x + e.nx * offFt, e.mid.y + e.ny * offFt);
          placedBoxes.push({ x0: em.x - 32, y0: em.y - 8, x1: em.x + 32, y1: em.y + 8 });
        }
        const boxesOverlap = (a, b) => !(a.x1 < b.x0 || a.x0 > b.x1 || a.y1 < b.y0 || a.y0 > b.y1);

        if (house) {
          for (const e of frontInfo.edges) {
            if (e.len < 18) continue;
            const nr = sp6NearestPolyToSeg(house, e.a, e.b);
            if (!Number.isFinite(nr.dist) || nr.dist < 1.5) continue;
            const A = P(nr.p1.x, nr.p1.y), B = P(nr.p2.x, nr.p2.y);
            const segLenPx = Math.hypot(B.x - A.x, B.y - A.y);
            if (segLenPx < 4) continue;
            parts.push(`<line x1="${A.x.toFixed(1)}" y1="${A.y.toFixed(1)}" x2="${B.x.toFixed(1)}" y2="${B.y.toFixed(1)}" stroke="#111111" stroke-width="0.55" stroke-dasharray="3 1.8"/>`);
            // End ticks
            const ux = (B.x - A.x) / segLenPx, uy = (B.y - A.y) / segLenPx;
            const tx = -uy * 3.2, ty = ux * 3.2;
            for (const q of [A, B]) {
              parts.push(`<line x1="${(q.x - tx).toFixed(1)}" y1="${(q.y - ty).toFixed(1)}" x2="${(q.x + tx).toFixed(1)}" y2="${(q.y + ty).toFixed(1)}" stroke="#111111" stroke-width="0.65"/>`);
            }
            // Place clearance label cleanly with collision avoidance (horizontal pill for readability & zero overlap)
            const lbl = `${Math.round(nr.dist)} ft approx.`;
            const lw = lbl.length * 4.2 + 8, lh = 10.5;
            const candidates = [
              { x: (A.x + B.x) * 0.5, y: (A.y + B.y) * 0.5 },
              { x: (A.x + B.x) * 0.5 + (-uy) * 14, y: (A.y + B.y) * 0.5 + ux * 14 },
              { x: (A.x + B.x) * 0.5 - (-uy) * 14, y: (A.y + B.y) * 0.5 - ux * 14 },
              { x: B.x + ux * 22, y: B.y + uy * 22 },
              { x: A.x - ux * 22, y: A.y - uy * 22 }
            ];
            let chosen = candidates[0];
            for (const cand of candidates) {
              const box = { x0: cand.x - lw / 2, y0: cand.y - lh / 2, x1: cand.x + lw / 2, y1: cand.y + lh / 2 };
              if (box.x0 > DRAW[0] + 2 && box.x1 < DRAW[2] - 2 && box.y0 > DRAW[1] + 2 && box.y1 < DRAW[3] - 2 && !placedBoxes.some((b) => boxesOverlap(box, b))) {
                chosen = cand;
                placedBoxes.push(box);
                break;
              }
            }
            parts.push(`<rect x="${(chosen.x - lw / 2).toFixed(1)}" y="${(chosen.y - lh / 2).toFixed(1)}" width="${lw.toFixed(1)}" height="${lh}" fill="#ffffff" fill-opacity="0.94" rx="1"/>`);
            parts.push(`<text x="${chosen.x.toFixed(1)}" y="${(chosen.y + 2.4).toFixed(1)}" font-family="Montserrat, Arial, sans-serif" font-size="6.8" font-weight="600" text-anchor="middle" fill="#111111">${esc(lbl)}</text>`);
          }
        }

        // Draw EXISTING HOUSE label LAST on top of opaque white halo so no dimension line ever cuts through it!
        if (houseBox) {
          parts.push(`<rect x="${(houseBox.x - houseBox.w / 2).toFixed(1)}" y="${(houseBox.y - houseBox.h / 2).toFixed(1)}" width="${houseBox.w}" height="${houseBox.h}" fill="#ffffff" fill-opacity="0.96" rx="1.5"/>`);
          parts.push(`<text x="${houseBox.x.toFixed(1)}" y="${(houseBox.y - 1.5).toFixed(1)}" font-family="Montserrat, Arial, sans-serif" font-size="7.0" font-weight="700" letter-spacing="0.9" text-anchor="middle" fill="#000000">EXISTING HOUSE</text>`);
          parts.push(`<text x="${houseBox.x.toFixed(1)}" y="${(houseBox.y + 7.2).toFixed(1)}" font-family="Montserrat, Arial, sans-serif" font-size="6.0" text-anchor="middle" fill="#333333">roof outline, approx.</text>`);
        }

        // Whole-foot lot line lengths (no bearings)
        for (const e of frontInfo.edges) {
          if (e.len < 6) continue;
          const offFt = frontSet.has(e.idx) ? 23 : 8;
          const m = P(e.mid.x + e.nx * offFt, e.mid.y + e.ny * offFt);
          let ang = -Math.atan2(e.b.y - e.a.y, e.b.x - e.a.x) * 180 / Math.PI;
          if (ang > 90) ang -= 180;
          if (ang < -90) ang += 180;
          const txt = `${Math.round(e.len)} ft approx.`;
          const tw = txt.length * 4.4 + 6;
          parts.push(`<rect x="${(m.x - tw / 2).toFixed(1)}" y="${(m.y - 5.2).toFixed(1)}" width="${tw.toFixed(1)}" height="9.5" fill="#ffffff" fill-opacity="0.9" transform="rotate(${ang.toFixed(1)} ${m.x.toFixed(1)} ${m.y.toFixed(1)})"/>`);
          parts.push(`<text x="${m.x.toFixed(1)}" y="${(m.y + 1.8).toFixed(1)}" font-family="Montserrat, Arial, sans-serif" font-size="7.2" font-weight="700" text-anchor="middle" fill="#000000" transform="rotate(${ang.toFixed(1)} ${m.x.toFixed(1)} ${m.y.toFixed(1)})">${esc(txt)}</text>`);
        }

        sp6NorthArrow(parts, DRAW[2] - 24, DRAW[1] + 34, 28);
        sp6ScaleBar(parts, DRAW[0], 512, pxPerFt, 160);
      }

      // Right info column
      let y = sp6ColHead(parts, COLX, COLW, 84, 'Lot');
      y = sp6Row(parts, COLX, COLW, y, 'Lot area, approximate', parcel.found ? `About ${fmtSf(parcel.areaSqFt)}` : 'Unknown', parcel.found ? 'data' : 'na', 'From public parcel lines. Not a survey.');
      y = sp6Row(parts, COLX, COLW, y, 'Lot line lengths', 'Whole feet, approximate', 'data', 'No bearings are shown on this sheet.');
      y = sp6Row(parts, COLX, COLW, y, 'Existing house roof outline', buildings.found ? `About ${fmtSf(buildings.primaryAreaSqFt)} of roof` : 'Not available', buildings.found ? 'data' : 'na', 'Dashed dimensions show approximate roof-to-lot-line distances measured from public outlines. They are not surveyed setbacks.');

      y = sp6ColHead(parts, COLX, COLW, y + 4, 'Rules');
      const std = zoning.standards || {};
      const sbText = std.coded && std.setbacks ? `Front ${std.setbacks.front} ft, Side ${std.setbacks.side} ft, Rear ${std.setbacks.rear} ft` : null;
      y = sp6Row(parts, COLX, COLW, y, 'Zoning setbacks', sbText || 'Not yet confirmed', std.coded ? 'confirmed' : 'nyc', std.coded ? 'Coded zone standard. Corner, alley, shoreline, and critical-area adjustments require permit review.' : 'Confirm adopted setbacks with the local planning department.');

      // Prominent NOT A SURVEY box
      const bx = COLX, by = 478, bw = COLW, bh = 82;
      parts.push(`<rect x="${bx}" y="${by}" width="${bw}" height="${bh}" fill="#ffffff" stroke="#000000" stroke-width="1.0"/>`);
      parts.push(`<text x="${bx + 8}" y="${by + 14}" font-family="Montserrat, Arial, sans-serif" font-size="7.8" font-weight="700" letter-spacing="1.0" fill="#000000">NOT A SURVEY</text>`);
      sp6Para(parts, bx + 8, by + 25, 'Preliminary parcel diagram prepared from public parcel and building outline data for early planning only. Property lines, easements, and setbacks must be verified by a licensed land surveyor before design or construction.', 40, { size: 6.5, fill: '#222222' });

      return sp6SheetShell('SHEET A-1', 1, 'Preliminary parcel diagram', `${geocode.matchedAddress || ''} | To scale, whole-foot lengths, approximate roof clearances`, 'Preliminary parcel diagram', parcelLabel, parts);
    }

    /* ---------- SHEET A-2: SITE ANALYSIS (TERRAIN, CONTOURS, NEIGHBORS) ---------- */
    function renderSheetA2(study, ctx) {
      const { parcel, buildings, lidar, contours, geocode } = study;
      const parts = [];
      const DRAW = [30, 72, 546, 510];
      const COLX = 566, COLW = 196;
      const parcelLabel = parcel.meta?.parcelId ? `PARCEL ${parcel.meta.parcelId}` : 'SUBJECT LOT';
      const dem = (ctx.hoodDem && ctx.hoodDem.ok) ? ctx.hoodDem : (lidar && lidar.ok && lidar.dem ? lidar.dem : null);

      if (!parcel.found) {
        parts.push(`<rect x="${DRAW[0]}" y="${DRAW[1]}" width="${DRAW[2] - DRAW[0]}" height="${DRAW[3] - DRAW[1]}" fill="#fafafa" stroke="#cccccc" stroke-width="0.8"/>`);
        sp6Para(parts, DRAW[0] + 24, DRAW[1] + 40, 'Site analysis map requires mapped parcel geometry, which is unavailable for this address.', 68, { size: 9.5, fill: '#333333' });
      } else {
        const pc = polygonCentroid(parcel.polygon);
        const bb = parcel.bboxLocal;
        const half = Math.max(150, Math.max(bb.width, bb.height) * 1.15);
        const wMinX = pc.x - half, wMaxX = pc.x + half, wMinY = pc.y - half, wMaxY = pc.y + half;
        const dw = DRAW[2] - DRAW[0], dh = DRAW[3] - DRAW[1];
        const pxPerFt = Math.min(dw / (half * 2), dh / (half * 2));
        const sx = (DRAW[0] + DRAW[2]) * 0.5, sy = (DRAW[1] + DRAW[3]) * 0.5;
        const P = (x, y) => ({ x: sx + (x - pc.x) * pxPerFt, y: sy - (y - pc.y) * pxPerFt });
        const clipId = getRunUid('sp6a2');
        parts.push(`<defs><clipPath id="${clipId}"><rect x="${DRAW[0]}" y="${DRAW[1]}" width="${dw}" height="${dh}"/></clipPath></defs>`);
        parts.push(`<rect x="${DRAW[0]}" y="${DRAW[1]}" width="${dw}" height="${dh}" fill="#fbfbfb" stroke="#cccccc" stroke-width="0.7"/>`);

        const inner = [];
        // Subtle hillshade / terrain stipple from DEM if available
        if (dem && dem.ok) {
          // Draw contours at 2 ft (thin) and 10 ft (heavier) across the view
          const iv = (lidar && lidar.ok && lidar.fallFt > 35) ? 5 : 2;
          let cLines = [];
          try { cLines = computeContours(dem, iv) || []; } catch (e) { cLines = []; }
          const majorEvery = iv === 2 ? 10 : 20;
          for (const ln of cLines) {
            if (!ln.points || ln.points.length < 2) continue;
            const isMajor = Math.round(ln.elev) % majorEvery === 0;
            const d = 'M' + ln.points.map((pt) => { const q = P(pt.x, pt.y); return `${q.x.toFixed(1)},${q.y.toFixed(1)}`; }).join('L');
            inner.push(`<path d="${d}" fill="none" stroke="${isMajor ? '#444444' : '#9e9e9e'}" stroke-width="${isMajor ? '0.85' : '0.4'}"/>`);
            if (isMajor && ln.points.length >= 6) {
              const mid = ln.points[Math.floor(ln.points.length / 2)];
              if (mid.x > wMinX + 20 && mid.x < wMaxX - 20 && mid.y > wMinY + 20 && mid.y < wMaxY - 20) {
                const mp = P(mid.x, mid.y);
                inner.push(`<rect x="${(mp.x - 11).toFixed(1)}" y="${(mp.y - 4.5).toFixed(1)}" width="22" height="8.5" fill="#fbfbfb" fill-opacity="0.88"/>`);
                inner.push(`<text x="${mp.x.toFixed(1)}" y="${(mp.y + 2).toFixed(1)}" font-family="Montserrat, Arial, sans-serif" font-size="6.0" font-weight="600" text-anchor="middle" fill="#333333">${Math.round(ln.elev)}</text>`);
              }
            }
          }
        }

        // Neighboring parcels & buildings
        for (const np of (ctx.neighborParcels || [])) {
          const cl = sp6ClipPolyToRect(np, wMinX - 20, wMinY - 20, wMaxX + 20, wMaxY + 20);
          if (cl.length >= 3) inner.push(`<polygon points="${sp6PtsStr(cl.map((q) => P(q.x, q.y)))}" fill="none" stroke="#8a8a8a" stroke-width="0.45"/>`);
        }
        for (const nb of (ctx.neighborBuildings || [])) {
          if (nb.isSubject) continue;
          const cl = sp6ClipPolyToRect(nb.poly, wMinX - 20, wMinY - 20, wMaxX + 20, wMaxY + 20);
          if (cl.length >= 3) inner.push(`<polygon points="${sp6PtsStr(cl.map((q) => P(q.x, q.y)))}" fill="#ffffff" stroke="#555555" stroke-width="0.5"/>`);
        }

        // Subject parcel bold dashed + solid outline
        const spPts = parcel.polygon.map((q) => P(q.x, q.y));
        inner.push(`<polygon points="${sp6PtsStr(spPts)}" fill="#ffffff" fill-opacity="0.35" stroke="#000000" stroke-width="1.8" stroke-dasharray="7 3"/>`);

        // Existing house hatched black/gray
        if (buildings.found && buildings.primary) {
          const hPts = buildings.primary.polygon.map((q) => P(q.x, q.y));
          inner.push(`<polygon points="${sp6PtsStr(hPts)}" fill="#ffffff" stroke="#000000" stroke-width="1.0"/>`);
          for (const [a, b] of sp6HatchPoly(hPts, 3.2, 45)) {
            inner.push(`<line x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}" stroke="#222222" stroke-width="0.45"/>`);
          }
        }

        // Downhill slope arrow if lidar ok
        if (lidar && lidar.ok && lidar.downhillVec) {
          const v = lidar.downhillVec;
          const ax0 = DRAW[0] + 44, ay0 = DRAW[1] + 40, L = 28;
          const x1 = ax0 - v.x * L * 0.5, y1 = ay0 + v.y * L * 0.5;
          const x2 = ax0 + v.x * L * 0.5, y2 = ay0 - v.y * L * 0.5;
          const ang = Math.atan2(y2 - y1, x2 - x1);
          inner.push(`<circle cx="${ax0}" cy="${ay0}" r="22" fill="#ffffff" stroke="#222222" stroke-width="0.7"/>`);
          inner.push(`<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="#000000" stroke-width="1.4"/>`);
          inner.push(`<polygon points="${x2.toFixed(1)},${y2.toFixed(1)} ${(x2 - 6 * Math.cos(ang + 0.45)).toFixed(1)},${(y2 - 6 * Math.sin(ang + 0.45)).toFixed(1)} ${(x2 - 6 * Math.cos(ang - 0.45)).toFixed(1)},${(y2 - 6 * Math.sin(ang - 0.45)).toFixed(1)}" fill="#000000"/>`);
          inner.push(`<text x="${ax0}" y="${ay0 + 31}" font-family="Montserrat, Arial, sans-serif" font-size="6.4" font-weight="600" text-anchor="middle" fill="#111111">DOWNHILL</text>`);
        }

        parts.push(`<g clip-path="url(#${clipId})">${inner.join('')}</g>`);
        sp6NorthArrow(parts, DRAW[2] - 24, DRAW[1] + 34, 26);
        sp6ScaleBar(parts, DRAW[0], 528, pxPerFt, 145);
      }

      // Right info column
      let y = sp6ColHead(parts, COLX, COLW, 84, 'Terrain on the lot');
      if (lidar && lidar.ok) {
        y = sp6Row(parts, COLX, COLW, y, 'Ground elevation range', `${Math.round(lidar.minElevFt)} to ${Math.round(lidar.maxElevFt)} ft`, 'data', `Fall across the lot about ${Math.round(lidar.fallFt)} ft. Bare-earth elevation, USGS 3DEP, NAVD88 feet.`);
        y = sp6Row(parts, COLX, COLW, y, 'Slope, average and median', `About ${fmtNum(lidar.avgSlope, 1)}% and ${fmtNum(lidar.medianSlope, 1)}%`, 'data', `Share of lot at 25% or steeper: ${Math.round(lidar.share25)}%. At 40% or steeper: ${Math.round(lidar.share40)}%.`);
      } else {
        y = sp6Row(parts, COLX, COLW, y, 'Terrain contours and slope', 'Not available', 'na', 'USGS 3DEP elevation grid did not return for this address.');
      }

      const ex = study.existing || {};
      if (ex.ok && ex.treesSf !== null && ex.lot) {
        y = sp6Row(parts, COLX, COLW, y, 'Tree canopy on the lot', `About ${Math.round(100 * ex.treesSf / ex.lot)}% of the lot`, 'data', 'From public land cover or tree canopy data. Individual trees are not surveyed.');
      } else {
        y = sp6Row(parts, COLX, COLW, y, 'Tree canopy on the lot', 'Not available', 'na', 'Public tree canopy layer is not mapped for this address.');
      }

      y = sp6ColHead(parts, COLX, COLW, y + 2, 'Not checked on this page');
      y = sp6Row(parts, COLX, COLW, y, 'Geotech and critical areas', 'Not yet confirmed', 'nyc', 'Wetlands, streams, steep-slope buffers, and soils require site verification.');

      // Legend
      y = sp6ColHead(parts, COLX, COLW, y + 2, 'Legend');
      parts.push(`<line x1="${COLX}" y1="${y}" x2="${COLX + 22}" y2="${y}" stroke="#000000" stroke-width="1.8" stroke-dasharray="6 2.5"/>`);
      parts.push(`<text x="${COLX + 28}" y="${y + 2.5}" font-family="Montserrat, Arial, sans-serif" font-size="7.0" fill="#111111">Subject parcel boundary</text>`);
      y += 12;
      parts.push(`<line x1="${COLX}" y1="${y}" x2="${COLX + 22}" y2="${y}" stroke="#444444" stroke-width="0.85"/>`);
      parts.push(`<text x="${COLX + 28}" y="${y + 2.5}" font-family="Montserrat, Arial, sans-serif" font-size="7.0" fill="#111111">Elevation contours (USGS 3DEP)</text>`);
      y += 12;
      parts.push(`<rect x="${COLX}" y="${y - 4}" width="22" height="7" fill="#ffffff" stroke="#000000" stroke-width="0.8"/>`);
      parts.push(`<text x="${COLX + 28}" y="${y + 2.5}" font-family="Montserrat, Arial, sans-serif" font-size="7.0" fill="#111111">Existing house (hatched) &amp; neighbors</text>`);

      return sp6SheetShell('SHEET A-2', 2, 'Site analysis', `${geocode.matchedAddress || ''} | Bare-earth contours, lot boundary, and surrounding structures`, 'Site analysis', parcelLabel, parts);
    }

    /* ---------- SHEET A-3: NEIGHBORHOOD CONTEXT IN 3D (AXONOMETRIC) ---------- */
    function renderSheetA3(study, ctx) {
      const { parcel, buildings, lidar, geocode } = study;
      const parts = [];
      const DRAW = [30, 72, 546, 546];
      const COLX = 566, COLW = 196;
      const parcelLabel = parcel.meta?.parcelId ? `PARCEL ${parcel.meta.parcelId}` : 'SUBJECT LOT';
      const dem = (ctx.hoodDem && ctx.hoodDem.ok) ? ctx.hoodDem : (lidar && lidar.ok && lidar.dem ? lidar.dem : null);

      let bldgCount = 0;
      if (!parcel.found) {
        parts.push(`<rect x="${DRAW[0]}" y="${DRAW[1]}" width="${DRAW[2] - DRAW[0]}" height="${DRAW[3] - DRAW[1]}" fill="#fafafa" stroke="#cccccc" stroke-width="0.8"/>`);
        sp6Para(parts, DRAW[0] + 24, DRAW[1] + 40, 'Neighborhood 3D context is not available because parcel geometry could not be loaded for this address.', 68, { size: 9.5, fill: '#333333' });
      } else {
        const pc = polygonCentroid(parcel.polygon);
        const frontInfo = sp6DetectFrontage(parcel.polygon, ctx.neighborParcels, parcel.addressPointLocal);
        const fe = frontInfo.edges[frontInfo.frontageIndices[0]];
        const az = fe ? (-Math.atan2(-fe.nx, -fe.ny) * 180 / Math.PI + 34) : 34;
        const axo = sp6Axo(az, 30);
        const half = 310;
        let baseZ = 0;
        if (dem && dem.ok) {
          let minZ = Infinity;
          for (let dx = -half; dx <= half; dx += half / 3) {
            for (let dy = -half; dy <= half; dy += half / 3) {
              const zv = sp6SampleZ(dem, pc.x + dx, pc.y + dy);
              if (zv < minZ) minZ = zv;
            }
          }
          baseZ = Number.isFinite(minZ) ? minZ - 2 : 0;
        }
        const floorZ = -26;
        const fitPts = [];
        for (const sx of [-half, half]) for (const sy of [-half, half]) {
          const z = dem && dem.ok ? sp6SampleZ(dem, pc.x + sx, pc.y + sy) - baseZ : 0;
          fitPts.push([pc.x + sx, pc.y + sy, z], [pc.x + sx, pc.y + sy, floorZ]);
        }
        fitPts.push([pc.x, pc.y, 45]);
        axo.fit(fitPts, [DRAW[0] + 6, DRAW[1] + 42, DRAW[2] - 6, DRAW[3] - 12]);

        const allParcels = [parcel.polygon, ...(ctx.neighborParcels || [])];
        parts.push(sp6BuildSkirt(axo, pc.x, pc.y, half, dem, baseZ, floorZ));
        parts.push(sp6BuildTerrainMesh(axo, pc.x, pc.y, half, 24, allParcels, dem, baseZ, 246, 198));

        // Drape subject parcel bold dashed
        const subDrape = sp6Drape(axo, parcel.polygon, dem, baseZ, 0.7, 8);
        parts.push(`<polyline points="${sp6PtsStr(subDrape)}" fill="none" stroke="#000000" stroke-width="1.8" stroke-dasharray="6 3"/>`);

        // Buildings + symbolic B&W trees depth-sorted
        const items = [];
        const bList = (ctx.neighborBuildings && ctx.neighborBuildings.length)
          ? ctx.neighborBuildings
          : (buildings.found ? buildings.all.map((b) => ({ poly: b.polygon, heightFt: 16, isSubject: true })) : []);

        for (const nb of bList) {
          const cl = sp6ClipPolyToRect(nb.poly, pc.x - half + 2, pc.y - half + 2, pc.x + half - 2, pc.y + half - 2);
          if (cl.length < 3 || Math.abs(ringSignedArea(cl)) < 60) continue;
          bldgCount++;
          let b0 = 0;
          if (dem && dem.ok) {
            let mz = Infinity;
            for (const q of cl) { const zv = sp6SampleZ(dem, q.x, q.y) - baseZ; if (zv < mz) mz = zv; }
            b0 = Number.isFinite(mz) ? mz : 0;
          }
          const subItems = sp6BuildBuildingItems(axo, cl, nb.heightFt || 15, b0, {
            fillTop: nb.isSubject ? '#ffffff' : '#f8f8f8',
            wallBase: nb.isSubject ? 125 : 162,
            stroke: nb.isSubject ? '#000000' : '#3a3a3a',
            w: nb.isSubject ? 0.75 : 0.35
          });
          for (const it of subItems) items.push(it);
        }

        // Subtle deterministic symbolic tree clusters outside buildings (when neighborhood parcels exist)
        const treePolys = bList.map((b) => b.poly);
        for (let gx = -half + 24; gx <= half - 24; gx += 38) {
          for (let gy = -half + 24; gy <= half - 24; gy += 38) {
            const hsh = Math.abs(Math.sin(gx * 12.9898 + gy * 78.233) * 43758.5453) % 1;
            if (hsh < 0.62) continue;
            const tx = pc.x + gx + (hsh - 0.8) * 18;
            const ty = pc.y + gy + ((hsh * 7) % 1 - 0.5) * 18;
            if (!allParcels.some((p) => pointInPolygon({ x: tx, y: ty }, p))) continue;
            if (treePolys.some((bp) => pointInPolygon({ x: tx, y: ty }, bp))) continue;
            const tz = dem && dem.ok ? sp6SampleZ(dem, tx, ty) - baseZ : 0;
            const pt = axo.p(tx, ty, tz + 8);
            const r = 3.2 + (hsh * 3) % 2.4;
            items.push({ depth: axo.depth(tx, ty, tz + 8), kind: 'tree', x: pt.x, y: pt.y, r });
          }
        }

        items.sort((a, b) => a.depth - b.depth);
        for (const it of items) {
          if (it.kind === 'poly') {
            parts.push(`<polygon points="${sp6PtsStr(it.pts)}" fill="${it.fill}" stroke="${it.stroke}" stroke-width="${it.w}" stroke-linejoin="round"/>`);
          } else if (it.kind === 'tree') {
            parts.push(`<circle cx="${it.x.toFixed(1)}" cy="${it.y.toFixed(1)}" r="${it.r.toFixed(1)}" fill="#e9e9e9" stroke="#555555" stroke-width="0.4"/>`);
          }
        }

        // THIS PARCEL callout pin
        const topPt = axo.p(pc.x, pc.y, (dem && dem.ok ? sp6SampleZ(dem, pc.x, pc.y) - baseZ : 0) + 18);
        const pinY = DRAW[1] + 18;
        parts.push(`<line x1="${topPt.x.toFixed(1)}" y1="${topPt.y.toFixed(1)}" x2="${topPt.x.toFixed(1)}" y2="${pinY + 13}" stroke="#000000" stroke-width="0.8"/>`);
        parts.push(`<rect x="${(topPt.x - 40).toFixed(1)}" y="${pinY}" width="80" height="13" fill="#ffffff" stroke="#000000" stroke-width="0.8"/>`);
        parts.push(`<text x="${topPt.x.toFixed(1)}" y="${pinY + 9}" font-family="Montserrat, Arial, sans-serif" font-size="6.8" font-weight="700" letter-spacing="1.0" text-anchor="middle" fill="#000000">THIS PARCEL</text>`);
      }

      // Right column
      let y = sp6ColHead(parts, COLX, COLW, 84, 'What the model shows');
      y = sp6Row(parts, COLX, COLW, y, 'Buildings', bldgCount > 0 ? `${bldgCount} mapped buildings in view` : 'Not available', bldgCount > 0 ? 'data' : 'na', 'Block heights use public roof height attributes where present and typical residential heights otherwise. Roofs are drawn flat.');
      y = sp6Row(parts, COLX, COLW, y, 'Ground', dem && dem.ok ? 'Bare-earth terrain' : 'Flat reference plane', dem && dem.ok ? 'data' : 'na', dem && dem.ok ? 'USGS 3DEP elevation mesh. Streets and rights-of-way read darker because they fall outside mapped parcels.' : 'Neighborhood elevation raster did not load; shown on a flat plane.');
      y = sp6Row(parts, COLX, COLW, y, 'Trees', 'Symbolic context only', 'illustrative', 'Tree symbols are decorative context markers. Individual trees are not surveyed.');

      y = sp6ColHead(parts, COLX, COLW, y + 2, 'How to read it');
      y = sp6Para(parts, COLX, y, 'The dashed outline marks this parcel. The view is a parallel projection, so sizes do not shrink with distance. The model is for context only. It is not a survey and is not used for any measurement in this report.', 40, { size: 7.0, fill: '#333333' }) + 10;

      y = sp6ColHead(parts, COLX, COLW, y, 'Model basis');
      sp6Para(parts, COLX, y, 'Built directly from public parcel, building outline, and elevation data. No commercial 3D map imagery or tile stills are used on this page.', 40, { size: 7.0, fill: '#333333' });

      return sp6SheetShell('SHEET A-3', 3, 'Neighborhood context in 3D', `${geocode.matchedAddress || ''} | About 620 by 620 ft around the lot, viewed from the street side`, 'Neighborhood context', parcelLabel, parts);
    }

    /* ---------- SHEET A-4: ZONING, PARCELS & FLOOD ZONES ON 3D SITE MODEL ---------- */
    function renderSheetA4(study, ctx) {
      const { parcel, zoning, critical, lidar, geocode } = study;
      const parts = [];
      const DRAW = [30, 72, 546, 546];
      const COLX = 566, COLW = 196;
      const parcelLabel = parcel.meta?.parcelId ? `PARCEL ${parcel.meta.parcelId}` : 'SUBJECT LOT';
      const dem = (ctx.hoodDem && ctx.hoodDem.ok) ? ctx.hoodDem : (lidar && lidar.ok && lidar.dem ? lidar.dem : null);
      const sfhaPolys = (ctx.femaPolys || []).filter((f) => f.sfha);

      if (!parcel.found) {
        parts.push(`<rect x="${DRAW[0]}" y="${DRAW[1]}" width="${DRAW[2] - DRAW[0]}" height="${DRAW[3] - DRAW[1]}" fill="#fafafa" stroke="#cccccc" stroke-width="0.8"/>`);
        sp6Para(parts, DRAW[0] + 24, DRAW[1] + 40, '3D GIS overlay model is not available without mapped parcel boundaries for this address.', 68, { size: 9.5, fill: '#333333' });
      } else {
        const pc = polygonCentroid(parcel.polygon);
        const frontInfo = sp6DetectFrontage(parcel.polygon, ctx.neighborParcels, parcel.addressPointLocal);
        const fe = frontInfo.edges[frontInfo.frontageIndices[0]];
        const az = fe ? (-Math.atan2(-fe.nx, -fe.ny) * 180 / Math.PI + 38) : 38;
        const axo = sp6Axo(az, 33);
        const half = 280;
        let baseZ = 0;
        if (dem && dem.ok) {
          let minZ = Infinity;
          for (let dx = -half; dx <= half; dx += half / 3) {
            for (let dy = -half; dy <= half; dy += half / 3) {
              const zv = sp6SampleZ(dem, pc.x + dx, pc.y + dy);
              if (zv < minZ) minZ = zv;
            }
          }
          baseZ = Number.isFinite(minZ) ? minZ - 2 : 0;
        }
        const floorZ = -22;
        const fitPts = [];
        for (const sx of [-half, half]) for (const sy of [-half, half]) {
          const z = dem && dem.ok ? sp6SampleZ(dem, pc.x + sx, pc.y + sy) - baseZ : 0;
          fitPts.push([pc.x + sx, pc.y + sy, z], [pc.x + sx, pc.y + sy, floorZ]);
        }
        fitPts.push([pc.x, pc.y, 44]);
        axo.fit(fitPts, [DRAW[0] + 6, DRAW[1] + 42, DRAW[2] - 6, DRAW[3] - 12]);

        const allParcels = [parcel.polygon, ...(ctx.neighborParcels || [])];
        parts.push(sp6BuildSkirt(axo, pc.x, pc.y, half, dem, baseZ, floorZ));
        parts.push(sp6BuildTerrainMesh(axo, pc.x, pc.y, half, 22, allParcels, dem, baseZ, 250, 210));

        // Drape zoning polygons matching subject zone with light 45-deg hatch
        const zCode = zoning.code || '';
        for (const zp of (ctx.zoningPolys || [])) {
          if (zCode && zp.code && zp.code.toUpperCase() !== zCode.toUpperCase()) continue;
          const cl = sp6ClipPolyToRect(zp.poly, pc.x - half + 2, pc.y - half + 2, pc.x + half - 2, pc.y + half - 2);
          if (cl.length < 3) continue;
          const dr = sp6Drape(axo, cl, dem, baseZ, 0.3, 18);
          for (const [a, b] of sp6HatchPoly(dr, 5.5, 45)) {
            parts.push(`<line x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}" stroke="#b8b8b8" stroke-width="0.35"/>`);
          }
          parts.push(`<polyline points="${sp6PtsStr(dr)}" fill="none" stroke="#666666" stroke-width="0.6" stroke-dasharray="4 2"/>`);
        }

        // Drape SFHA flood polygons with bold cross-hatch
        for (const fp of sfhaPolys) {
          const cl = sp6ClipPolyToRect(fp.poly, pc.x - half + 2, pc.y - half + 2, pc.x + half - 2, pc.y + half - 2);
          if (cl.length < 3) continue;
          const dr = sp6Drape(axo, cl, dem, baseZ, 0.5, 16);
          for (const ang of [30, -30]) {
            for (const [a, b] of sp6HatchPoly(dr, 4.2, ang)) {
              parts.push(`<line x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}" stroke="#111111" stroke-width="0.45"/>`);
            }
          }
          parts.push(`<polyline points="${sp6PtsStr(dr)}" fill="none" stroke="#000000" stroke-width="0.9"/>`);
        }

        // Drape neighbor parcels
        for (const np of (ctx.neighborParcels || [])) {
          const cl = sp6ClipPolyToRect(np, pc.x - half + 2, pc.y - half + 2, pc.x + half - 2, pc.y + half - 2);
          if (cl.length < 3) continue;
          const dr = sp6Drape(axo, cl, dem, baseZ, 0.45, 14);
          parts.push(`<polyline points="${sp6PtsStr(dr)}" fill="none" stroke="#6a6a6a" stroke-width="0.45"/>`);
        }

        // Ghosted building footprints on terrain
        for (const nb of (ctx.neighborBuildings || [])) {
          const cl = sp6ClipPolyToRect(nb.poly, pc.x - half + 2, pc.y - half + 2, pc.x + half - 2, pc.y + half - 2);
          if (cl.length < 3) continue;
          const dr = sp6Drape(axo, cl, dem, baseZ, 0.55, 12);
          parts.push(`<polygon points="${sp6PtsStr(dr)}" fill="#ffffff" fill-opacity="0.7" stroke="#888888" stroke-width="0.35"/>`);
        }

        // Subject parcel bold draped boundary with corner vertical posts
        const subDrape = sp6Drape(axo, parcel.polygon, dem, baseZ, 0.8, 8);
        parts.push(`<polyline points="${sp6PtsStr(subDrape)}" fill="none" stroke="#000000" stroke-width="2.0"/>`);
        const simp = simplifyClosedPolygon(parcel.polygon, 1.0);
        for (const pt of simp.slice(0, 8)) {
          const z0 = dem && dem.ok ? sp6SampleZ(dem, pt.x, pt.y) - baseZ : 0;
          const p0 = axo.p(pt.x, pt.y, z0);
          const p1 = axo.p(pt.x, pt.y, z0 + 18);
          parts.push(`<line x1="${p0.x.toFixed(1)}" y1="${p0.y.toFixed(1)}" x2="${p1.x.toFixed(1)}" y2="${p1.y.toFixed(1)}" stroke="#000000" stroke-width="0.8"/>`);
          parts.push(`<circle cx="${p1.x.toFixed(1)}" cy="${p1.y.toFixed(1)}" r="1.8" fill="#000000"/>`);
        }

        // Callout
        const topPt = axo.p(pc.x, pc.y, (dem && dem.ok ? sp6SampleZ(dem, pc.x, pc.y) - baseZ : 0) + 20);
        const pinY = DRAW[1] + 18;
        parts.push(`<line x1="${topPt.x.toFixed(1)}" y1="${topPt.y.toFixed(1)}" x2="${topPt.x.toFixed(1)}" y2="${pinY + 13}" stroke="#000000" stroke-width="0.8"/>`);
        parts.push(`<rect x="${(topPt.x - 62).toFixed(1)}" y="${pinY}" width="124" height="13" fill="#ffffff" stroke="#000000" stroke-width="0.8"/>`);
        parts.push(`<text x="${topPt.x.toFixed(1)}" y="${pinY + 9}" font-family="Montserrat, Arial, sans-serif" font-size="6.8" font-weight="700" letter-spacing="0.8" text-anchor="middle" fill="#000000">${esc(zCode ? `THIS PARCEL | ZONE ${zCode}` : 'THIS PARCEL')}</text>`);
      }

      // Right info column
      let y = sp6ColHead(parts, COLX, COLW, 84, 'Public GIS layers');
      y = sp6Row(parts, COLX, COLW, y, 'Mapped zone', zoning.code ? `${zoning.code}${zoning.isDraft ? ' (Draft)' : ''}` : 'Unknown', zoning.code ? 'data' : 'na', zoning.jurisdiction ? `Jurisdiction: ${zoning.jurisdiction}. Source: ${zoning.sourceName || 'Public zoning map'}.` : 'Zoning layer did not return a code.');
      const femaZones = critical?.fema?.zones || [];
      const femaDesc = femaZones.length ? femaZones.join(', ') : (critical?.fema?.ok ? 'Zone X (minimal flood hazard)' : 'Unavailable');
      y = sp6Row(parts, COLX, COLW, y, 'Mapped flood zone at the lot', femaDesc, critical?.fema?.ok ? 'data' : 'na', sfhaPolys.length ? 'One or more special flood hazard areas appear in this view and are cross-hatched.' : 'No special flood hazard area appears in this view.');

      y = sp6ColHead(parts, COLX, COLW, y + 2, 'Other overlays');
      y = sp6Row(parts, COLX, COLW, y, 'Shore buffers, critical areas, historic districts', 'Not yet confirmed', 'nyc', 'Confirm additional city or county overlays before permit submittal.');

      y = sp6ColHead(parts, COLX, COLW, y + 2, 'Legend');
      parts.push(`<line x1="${COLX}" y1="${y}" x2="${COLX + 22}" y2="${y}" stroke="#000000" stroke-width="2.0"/>`);
      parts.push(`<text x="${COLX + 28}" y="${y + 2.5}" font-family="Montserrat, Arial, sans-serif" font-size="7.0" fill="#111111">This parcel, with corner posts</text>`);
      y += 12;
      parts.push(`<line x1="${COLX}" y1="${y}" x2="${COLX + 22}" y2="${y}" stroke="#6a6a6a" stroke-width="0.55"/>`);
      parts.push(`<text x="${COLX + 28}" y="${y + 2.5}" font-family="Montserrat, Arial, sans-serif" font-size="7.0" fill="#111111">Neighboring parcels</text>`);
      y += 12;
      parts.push(`<rect x="${COLX}" y="${y - 4}" width="22" height="7" fill="#f0f0f0" stroke="#999999" stroke-width="0.5"/>`);
      parts.push(`<text x="${COLX + 28}" y="${y + 2.5}" font-family="Montserrat, Arial, sans-serif" font-size="7.0" fill="#111111">${esc(zoning.code ? `Zone ${zoning.code} area in layer` : 'Mapped zoning layer')}</text>`);
      y += 12;
      parts.push(`<rect x="${COLX}" y="${y - 4}" width="22" height="7" fill="#ffffff" stroke="#000000" stroke-width="0.6"/>`);
      parts.push(`<line x1="${COLX}" y1="${y - 4}" x2="${COLX + 22}" y2="${y + 3}" stroke="#000000" stroke-width="0.5"/>`);
      parts.push(`<line x1="${COLX + 22}" y1="${y - 4}" x2="${COLX}" y2="${y + 3}" stroke="#000000" stroke-width="0.5"/>`);
      parts.push(`<text x="${COLX + 28}" y="${y + 2.5}" font-family="Montserrat, Arial, sans-serif" font-size="7.0" fill="#111111">Special flood hazard area (SFHA)</text>`);

      return sp6SheetShell('SHEET A-4', 4, 'Zoning, parcels and flood zones on 3D site model', `${geocode.matchedAddress || ''} | Public GIS layers draped over bare-earth terrain`, 'GIS layers in 3D', parcelLabel, parts);
    }

    /* ---------- SHEET A-5: BUILDABLE ENVELOPE + ILLUSTRATIVE ADDITION MASSING 3D ---------- */
    function renderSheetA5(study, ctx) {
      const { parcel, buildings, zoning, envelope, lidar, nonSf, geocode } = study;
      const parts = [];
      const DRAW = [30, 72, 546, 546];
      const COLX = 566, COLW = 196;
      const parcelLabel = parcel.meta?.parcelId ? `PARCEL ${parcel.meta.parcelId}` : 'SUBJECT LOT';
      const dem = (lidar && lidar.ok && lidar.dem) ? lidar.dem : ((ctx.hoodDem && ctx.hoodDem.ok) ? ctx.hoodDem : null);
      const std = zoning.standards || {};
      const envelopeBlocked = Boolean(nonSf && nonSf.flagged) || !std.coded || !envelope || !envelope.ok || !envelope.polygon;
      const frontInfo = parcel.found ? sp6DetectFrontage(parcel.polygon, ctx.neighborParcels, parcel.addressPointLocal) : null;
      const fe = frontInfo ? frontInfo.edges[frontInfo.frontageIndices[0]] : null;
      const addInfo = parcel.found ? sp6IllustrativeAddition(study, fe) : null;

      if (!parcel.found) {
        parts.push(`<rect x="${DRAW[0]}" y="${DRAW[1]}" width="${DRAW[2] - DRAW[0]}" height="${DRAW[3] - DRAW[1]}" fill="#fafafa" stroke="#cccccc" stroke-width="0.8"/>`);
        sp6Para(parts, DRAW[0] + 24, DRAW[1] + 40, '3D buildable envelope and illustrative addition massing require parcel geometry, which is unavailable for this address.', 68, { size: 9.5, fill: '#333333' });
      } else {
        const pc = polygonCentroid(parcel.polygon);
        const bb = parcel.bboxLocal;
        const half = Math.max(bb.width, bb.height) * 0.62 + 26;
        const az = fe ? (-Math.atan2(-fe.nx, -fe.ny) * 180 / Math.PI + 35) : 35;
        const axo = sp6Axo(az, 32);
        let baseZ = 0;
        if (dem && dem.ok) {
          let minZ = Infinity;
          for (let dx = -half; dx <= half; dx += half / 3) {
            for (let dy = -half; dy <= half; dy += half / 3) {
              const zv = sp6SampleZ(dem, pc.x + dx, pc.y + dy);
              if (zv < minZ) minZ = zv;
            }
          }
          baseZ = Number.isFinite(minZ) ? minZ - 1.5 : 0;
        }
        const floorZ = -12;
        const hLim = (std.coded && std.heightFt) ? std.heightFt : 25;
        const fitPts = [];
        for (const sx of [-half, half]) for (const sy of [-half, half]) {
          const z = dem && dem.ok ? sp6SampleZ(dem, pc.x + sx, pc.y + sy) - baseZ : 0;
          fitPts.push([pc.x + sx, pc.y + sy, z], [pc.x + sx, pc.y + sy, floorZ]);
        }
        fitPts.push([pc.x, pc.y, hLim + 8]);
        axo.fit(fitPts, [DRAW[0] + 10, DRAW[1] + 46, DRAW[2] - 8, DRAW[3] - 12]);

        const allParcels = [parcel.polygon, ...(ctx.neighborParcels || [])];
        parts.push(sp6BuildSkirt(axo, pc.x, pc.y, half, dem, baseZ, floorZ));
        parts.push(sp6BuildTerrainMesh(axo, pc.x, pc.y, half, Math.max(8, half / 9), allParcels, dem, baseZ, 252, 214));

        // Neighbor parcel lines
        for (const np of (ctx.neighborParcels || [])) {
          const cl = sp6ClipPolyToRect(np, pc.x - half + 1, pc.y - half + 1, pc.x + half - 1, pc.y + half - 1);
          if (cl.length < 3) continue;
          const dr = sp6Drape(axo, cl, dem, baseZ, 0.25, 8);
          parts.push(`<polyline points="${sp6PtsStr(dr)}" fill="none" stroke="#8a8a8a" stroke-width="0.45"/>`);
        }

        // Subject parcel boundary
        const subDrape = sp6Drape(axo, parcel.polygon, dem, baseZ, 0.35, 6);
        parts.push(`<polyline points="${sp6PtsStr(subDrape)}" fill="none" stroke="#000000" stroke-width="1.6"/>`);

        // Buildings: neighbors + existing house + illustrative addition
        const items = [];
        for (const nb of (ctx.neighborBuildings || [])) {
          if (nb.isSubject) continue;
          const cl = sp6ClipPolyToRect(nb.poly, pc.x - half + 1, pc.y - half + 1, pc.x + half - 1, pc.y + half - 1);
          if (cl.length < 3 || Math.abs(ringSignedArea(cl)) < 40) continue;
          const b0 = dem && dem.ok ? Math.min(...cl.map((q) => sp6SampleZ(dem, q.x, q.y) - baseZ)) : 0;
          for (const it of sp6BuildBuildingItems(axo, cl, nb.heightFt || 15, b0, { fillTop: '#ffffff', wallBase: 205, stroke: '#9a9a9a', w: 0.35 })) items.push(it);
        }

        let houseTopPt = null;
        if (buildings.found && buildings.primary) {
          const hPoly = buildings.primary.polygon;
          const hb0 = dem && dem.ok ? Math.min(...hPoly.map((q) => sp6SampleZ(dem, q.x, q.y) - baseZ)) : 0;
          const hH = sp6BuildingHeight(buildings.primary.attrs, 15);
          for (const it of sp6BuildBuildingItems(axo, hPoly, hH, hb0, { fillTop: '#ffffff', wallBase: 148, stroke: '#000000', w: 0.85, tag: 'house' })) items.push(it);
          const hc = polygonCentroid(hPoly);
          houseTopPt = axo.p(hc.x, hc.y, hb0 + hH);
        }

        let addTopPt = null;
        if (addInfo && addInfo.poly) {
          const ab0 = dem && dem.ok ? Math.min(...addInfo.poly.map((q) => sp6SampleZ(dem, q.x, q.y) - baseZ)) : 0;
          for (const it of sp6BuildBuildingItems(axo, addInfo.poly, 12, ab0, { fillTop: '#ffffff', wallBase: 245, stroke: '#000000', w: 0.95, tag: 'add' })) items.push(it);
          const ac = polygonCentroid(addInfo.poly);
          addTopPt = axo.p(ac.x, ac.y, ab0 + 12);
        }

        items.sort((a, b) => a.depth - b.depth);
        for (const it of items) {
          parts.push(`<polygon points="${sp6PtsStr(it.pts)}" fill="${it.fill}" stroke="${it.stroke}" stroke-width="${it.w}" stroke-linejoin="round"/>`);
          if (it.tag === 'add') {
            for (const [a, b] of sp6HatchPoly(it.pts, 3.2, 45)) {
              parts.push(`<line x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}" stroke="#000000" stroke-width="0.45"/>`);
            }
            parts.push(`<polygon points="${sp6PtsStr(it.pts)}" fill="none" stroke="#000000" stroke-width="0.95"/>`);
          }
        }

        // Buildable envelope dashed 3D wireframe (ONLY when single-family coded zone has valid envelope)
        if (!envelopeBlocked) {
          const envRing = ensureCCW(envelope.polygon);
          const avgGz = dem && dem.ok ? envRing.reduce((s, q) => s + (sp6SampleZ(dem, q.x, q.y) - baseZ), 0) / envRing.length : 0;
          const groundDrape = sp6Drape(axo, envRing, dem, baseZ, 0.5, 6);
          const roofRing = envRing.concat([envRing[0]]).map((q) => axo.p(q.x, q.y, avgGz + hLim));
          parts.push(`<polyline points="${sp6PtsStr(groundDrape)}" fill="none" stroke="#000000" stroke-width="1.0" stroke-dasharray="5 2.5"/>`);
          parts.push(`<polyline points="${sp6PtsStr(roofRing)}" fill="none" stroke="#000000" stroke-width="0.85" stroke-dasharray="5 2.5"/>`);
          for (const q of envRing) {
            const z0 = dem && dem.ok ? sp6SampleZ(dem, q.x, q.y) - baseZ : 0;
            const p0 = axo.p(q.x, q.y, z0);
            const p1 = axo.p(q.x, q.y, avgGz + hLim);
            parts.push(`<line x1="${p0.x.toFixed(1)}" y1="${p0.y.toFixed(1)}" x2="${p1.x.toFixed(1)}" y2="${p1.y.toFixed(1)}" stroke="#000000" stroke-width="0.55" stroke-dasharray="4 2.5"/>`);
          }
        } else {
          // Explicit Not Available banner in top-left of drawing
          parts.push(`<rect x="${DRAW[0]}" y="${DRAW[1]}" width="275" height="44" fill="#ffffff" stroke="#000000" stroke-width="0.9"/>`);
          parts.push(`<text x="${DRAW[0] + 10}" y="${DRAW[1] + 14}" font-family="Montserrat, Arial, sans-serif" font-size="8.0" font-weight="700" fill="#000000">Buildable envelope: Not available</text>`);
          sp6Para(parts, DRAW[0] + 10, DRAW[1] + 25, nonSf && nonSf.flagged ? 'Apartment, mixed-use, or commercial zone. Single-family envelope rules do not apply.' : 'Zone setbacks are not yet coded for this lot. Confirm standards with the local jurisdiction.', 58, { size: 6.7, fill: '#333333' });
        }

        // Clean leader callouts for Existing House and Illustrative Addition
        if (houseTopPt) {
          const lx = DRAW[0] + 82, ly = DRAW[1] + (envelopeBlocked ? 72 : 24);
          parts.push(`<line x1="${houseTopPt.x.toFixed(1)}" y1="${houseTopPt.y.toFixed(1)}" x2="${lx + 38}" y2="${ly + 4}" stroke="#000000" stroke-width="0.7"/>`);
          parts.push(`<rect x="${lx - 42}" y="${ly - 6}" width="84" height="12" fill="#ffffff" fill-opacity="0.95"/>`);
          parts.push(`<text x="${lx}" y="${ly + 2.5}" font-family="Montserrat, Arial, sans-serif" font-size="7.0" font-weight="700" letter-spacing="0.8" text-anchor="middle" fill="#000000">EXISTING HOUSE</text>`);
        }
        if (addTopPt) {
          const lx = DRAW[2] - 88, ly = DRAW[1] + 24;
          parts.push(`<line x1="${addTopPt.x.toFixed(1)}" y1="${addTopPt.y.toFixed(1)}" x2="${lx - 58}" y2="${ly + 6}" stroke="#000000" stroke-width="0.75"/>`);
          parts.push(`<rect x="${lx - 64}" y="${ly - 8}" width="128" height="22" fill="#ffffff" fill-opacity="0.96"/>`);
          parts.push(`<text x="${lx}" y="${ly + 1}" font-family="Montserrat, Arial, sans-serif" font-size="7.0" font-weight="700" letter-spacing="0.8" text-anchor="middle" fill="#000000">ILLUSTRATIVE ADDITION</text>`);
          parts.push(`<text x="${lx}" y="${ly + 10.5}" font-family="Montserrat, Arial, sans-serif" font-size="6.1" text-anchor="middle" fill="#333333">example massing only, not a design</text>`);
        }
      }

      // Right info column
      let y = sp6ColHead(parts, COLX, COLW, 84, 'Envelope');
      if (envelopeBlocked) {
        y = sp6Row(parts, COLX, COLW, y, 'Buildable envelope', 'Not available', 'na', nonSf && nonSf.flagged ? 'Non-single-family or commercial zone.' : 'Setback and height standards not yet confirmed for this zone.');
      } else {
        y = sp6Row(parts, COLX, COLW, y, 'Setbacks (assumed interior lot)', `Front ${std.setbacks.front} ft, Side ${std.setbacks.side} ft, Rear ${std.setbacks.rear} ft`, 'confirmed', 'Assumes standard interior-lot setbacks. Corner, alley, shoreline, and critical-area adjustments are not yet confirmed.');
        y = sp6Row(parts, COLX, COLW, y, 'Height limit', `${std.heightFt} ft`, 'confirmed', 'Dashed 3D prism shows approximate setback footprint and coded height cap.');
      }

      y = sp6ColHead(parts, COLX, COLW, y + 2, 'Massing');
      y = sp6Row(parts, COLX, COLW, y, 'Existing house', buildings.found ? 'Block from public roof outline' : 'Not available', buildings.found ? 'data' : 'na', 'Height uses public attribute where available and typical height otherwise. Roof drawn flat.');
      y = sp6Row(parts, COLX, COLW, y, 'Illustrative addition', addInfo ? `Example block (~ ${fmtSf(addInfo.areaSqFt)})` : 'Not drawn', addInfo ? 'illustrative' : 'na', 'Hatched block shows an illustrative example addition on this lot. It is not a permit design or zoning approval.');

      return sp6SheetShell('SHEET A-5', 5, 'Buildable envelope and addition massing', `${geocode.matchedAddress || ''} | Lot, existing house, envelope wireframe, and illustrative addition`, 'Envelope and massing', parcelLabel, parts);
    }

    /* ---------- SHEET A-6: BUILD SEQUENCE STEPS (6-PANEL ISOMETRIC FRAMING) ---------- */
    function renderSheetA6(study) {
      const { parcel, geocode } = study;
      const parts = [];
      const parcelLabel = parcel.meta?.parcelId ? `PARCEL ${parcel.meta.parcelId}` : 'SUBJECT LOT';

      const Wd = 18.0, Dd = 14.0;
      const z0 = 0.0, zf = 2.0, zt = 10.5, rise = 4.5;
      const win = [Wd * 0.34, Wd * 0.66];
      const steps = [
        { num: 1, title: 'Layout and footings', cap: 'Footing outline set from survey and approved plans. Concrete footings placed below frost line.' },
        { num: 2, title: 'Foundation walls', cap: 'Short foundation stem walls bring the floor up to meet the existing house floor and create a crawl space.' },
        { num: 3, title: 'Floor framing', cap: 'Sill plates, rim boards, and floor joists. Subfloor follows. Sizes and spacing come from structural design.' },
        { num: 4, title: 'Wall framing', cap: 'Studs, plates, and header over window opening. New walls tie structurally into the existing house wall.' },
        { num: 5, title: 'Roof framing', cap: 'Rafters, ridge board, and ceiling ties shaped to meet the existing roof. Shown here as a simple gable.' },
        { num: 6, title: 'Closed shell', cap: 'Wall and roof sheathing, roofing, windows, and doors. The addition is weather-tight for interior trades.' }
      ];

      const makeBoxItems = (axo, bx0, by0, bz0, bx1, by1, bz1, baseTone, stroke, sw, faint) => {
        const faces = [
          { pts: [[bx0, by0, bz1], [bx1, by0, bz1], [bx1, by1, bz1], [bx0, by1, bz1]], n: [0, 0, 1] },
          { pts: [[bx0, by0, bz0], [bx1, by0, bz0], [bx1, by0, bz1], [bx0, by0, bz1]], n: [0, -1, 0] },
          { pts: [[bx1, by0, bz0], [bx1, by1, bz0], [bx1, by1, bz1], [bx1, by0, bz1]], n: [1, 0, 0] },
          { pts: [[bx1, by1, bz0], [bx0, by1, bz0], [bx0, by1, bz1], [bx1, by1, bz1]], n: [0, 1, 0] },
          { pts: [[bx0, by1, bz0], [bx0, by0, bz0], [bx0, by0, bz1], [bx0, by1, bz1]], n: [-1, 0, 0] }
        ];
        const out = [];
        for (const f of faces) {
          if (!axo.facing(f.n)) continue;
          const cx = f.pts.reduce((s, p) => s + p[0], 0) / 4;
          const cy = f.pts.reduce((s, p) => s + p[1], 0) / 4;
          const cz = f.pts.reduce((s, p) => s + p[2], 0) / 4;
          const fill = faint ? '#f5f5f5' : sp6Gray(baseTone * sp6ShadeVal(f.n) + 38);
          out.push({ depth: axo.depth(cx, cy, cz), kind: 'poly', pts: f.pts.map((p) => axo.p(p[0], p[1], p[2])), fill, stroke: faint ? '#c2c2c2' : stroke, w: faint ? 0.35 : sw });
        }
        return out;
      };

      const addStick = (items, axo, a, b, wOut = 1.9, wIn = 0.75, faint = false) => {
        const pA = axo.p(a[0], a[1], a[2]), pB = axo.p(b[0], b[1], b[2]);
        const d = axo.depth((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5, (a[2] + b[2]) * 0.5);
        items.push({ depth: d, kind: 'stick', a: pA, b: pB, wOut: faint ? 0.6 : wOut, wIn: faint ? 0 : wIn, colOut: faint ? '#bdbdbd' : '#000000' });
      };

      const cw = 238, ch = 228, gapX = 9, gapY = 10, startX = 30, startY = 72;

      for (let idx = 0; idx < 6; idx++) {
        const st = steps[idx];
        const col = idx % 3, row = Math.floor(idx / 3);
        const px0 = startX + col * (cw + gapX);
        const py0 = startY + row * (ch + gapY);

        parts.push(`<rect x="${px0}" y="${py0}" width="${cw}" height="${ch}" fill="#ffffff" stroke="#000000" stroke-width="0.75"/>`);
        parts.push(`<text x="${px0 + 11}" y="${py0 + 15}" font-family="Montserrat, Arial, sans-serif" font-size="6.8" letter-spacing="1.2" fill="#444444">STEP ${st.num} OF 6</text>`);
        parts.push(`<text x="${px0 + 11}" y="${py0 + 28}" font-family="Montserrat, Arial, sans-serif" font-size="10.0" font-weight="700" fill="#000000">${esc(st.title)}</text>`);
        // Cleanly inside panel top-right (fixes prototype border-clip nit)
        parts.push(`<text x="${px0 + cw - 10}" y="${py0 + 15}" font-family="Montserrat, Arial, sans-serif" font-size="6.0" letter-spacing="0.8" text-anchor="end" fill="#666666">EXISTING HOUSE</text>`);

        const axo = sp6Axo(38, 28);
        axo.fit(
          [[-3, -2, 0], [Wd + 3, Dd + 8, 0], [-3, -2, zt + rise + 2], [Wd + 3, Dd + 8, zt + rise + 2]],
          [px0 + 16, py0 + 34, px0 + cw - 16, py0 + ch - 58]
        );

        const items = [];
        // Ghosted existing house backdrop at rear (y = Dd .. Dd + 6)
        for (const it of makeBoxItems(axo, -2.5, Dd + 0.1, z0, Wd + 2.5, Dd + 6.5, zt + 1.5, 225, '#cccccc', 0.4, true)) items.push(it);

        // Step 1+: Footings
        const ftgFaint = st.num > 1;
        const ftgs = [
          [-0.6, -0.6, z0, Wd + 0.6, 1.0, 0.55],
          [-0.6, Dd - 1.0, z0, Wd + 0.6, Dd + 0.1, 0.55],
          [-0.6, 1.0, z0, 1.0, Dd - 1.0, 0.55],
          [Wd - 1.0, 1.0, z0, Wd + 0.6, Dd - 1.0, 0.55]
        ];
        for (const b of ftgs) {
          for (const it of makeBoxItems(axo, b[0], b[1], b[2], b[3], b[4], b[5], 175, '#111111', 0.65, ftgFaint)) items.push(it);
        }

        // Step 2+: Foundation walls
        if (st.num >= 2) {
          const fwFaint = st.num > 2;
          const walls = [
            [0, 0, 0.55, Wd, 0.7, zf],
            [0, Dd - 0.7, 0.55, Wd, Dd, zf],
            [0, 0.7, 0.55, 0.7, Dd - 0.7, zf],
            [Wd - 0.7, 0.7, 0.55, Wd, Dd - 0.7, zf]
          ];
          for (const b of walls) {
            for (const it of makeBoxItems(axo, b[0], b[1], b[2], b[3], b[4], b[5], 145, '#111111', 0.65, fwFaint)) items.push(it);
          }
        }

        // Step 3+: Floor framing
        if (st.num >= 3 && st.num < 6) {
          const flFaint = st.num > 3;
          addStick(items, axo, [0, 0, zf], [Wd, 0, zf], 2.0, 0.8, flFaint);
          addStick(items, axo, [0, Dd, zf], [Wd, Dd, zf], 2.0, 0.8, flFaint);
          addStick(items, axo, [0, 0, zf], [0, Dd, zf], 2.0, 0.8, flFaint);
          addStick(items, axo, [Wd, 0, zf], [Wd, Dd, zf], 2.0, 0.8, flFaint);
          for (let j = 1; j <= 10; j++) {
            const x = (Wd / 11) * j;
            addStick(items, axo, [x, 0, zf], [x, Dd, zf], 1.5, 0.55, flFaint);
          }
        }

        // Step 4+: Wall framing
        if (st.num >= 4 && st.num < 6) {
          const wfFaint = st.num > 4;
          // Front wall plates + studs + window opening
          addStick(items, axo, [0, 0, zf + 0.15], [Wd, 0, zf + 0.15], 2.0, 0.8, wfFaint);
          addStick(items, axo, [0, 0, zt], [Wd, 0, zt], 2.0, 0.8, wfFaint);
          addStick(items, axo, [win[0], 0, zf + 3.0], [win[1], 0, zf + 3.0], 1.8, 0.7, wfFaint);
          addStick(items, axo, [win[0], 0, zf + 6.8], [win[1], 0, zf + 6.8], 2.3, 0.9, wfFaint);
          for (let s = 0; s <= 12; s++) {
            const x = (Wd / 12) * s;
            if (x > win[0] + 0.3 && x < win[1] - 0.3) {
              addStick(items, axo, [x, 0, zf + 0.15], [x, 0, zf + 3.0], 1.4, 0.5, wfFaint);
              addStick(items, axo, [x, 0, zf + 6.8], [x, 0, zt], 1.4, 0.5, wfFaint);
            } else {
              addStick(items, axo, [x, 0, zf + 0.15], [x, 0, zt], 1.5, 0.55, wfFaint);
            }
          }
          // Side walls
          for (const xv of [0, Wd]) {
            addStick(items, axo, [xv, 0, zf + 0.15], [xv, Dd, zf + 0.15], 2.0, 0.8, wfFaint);
            addStick(items, axo, [xv, 0, zt], [xv, Dd, zt], 2.0, 0.8, wfFaint);
            for (let s = 1; s <= 8; s++) {
              const yv = (Dd / 9) * s;
              addStick(items, axo, [xv, yv, zf + 0.15], [xv, yv, zt], 1.5, 0.55, wfFaint);
            }
          }
        }

        // Step 5: Roof framing (rafters, ridge, ceiling ties)
        if (st.num === 5) {
          addStick(items, axo, [Wd * 0.5, -0.5, zt + rise], [Wd * 0.5, Dd, zt + rise], 2.2, 0.85, false);
          for (let r = 0; r <= 8; r++) {
            const yv = (Dd / 8) * r;
            addStick(items, axo, [-0.6, yv, zt - 0.3], [Wd * 0.5, yv, zt + rise], 1.6, 0.6, false);
            addStick(items, axo, [Wd + 0.6, yv, zt - 0.3], [Wd * 0.5, yv, zt + rise], 1.6, 0.6, false);
            if (r % 2 === 0) addStick(items, axo, [0, yv, zt], [Wd, yv, zt], 1.2, 0.45, false);
          }
        }

        // Step 6: Closed shell
        if (st.num === 6) {
          // Front gable wall
          const frontPts = [[0, 0, zf], [Wd, 0, zf], [Wd, 0, zt], [Wd * 0.5, 0, zt + rise], [0, 0, zt]];
          items.push({ depth: axo.depth(Wd * 0.5, 0, zf + 5), kind: 'poly', pts: frontPts.map((p) => axo.p(p[0], p[1], p[2])), fill: sp6Gray(205), stroke: '#000000', w: 0.8 });
          // Window cutout on front wall
          const winPts = [[win[0], -0.05, zf + 3.0], [win[1], -0.05, zf + 3.0], [win[1], -0.05, zf + 6.8], [win[0], -0.05, zf + 6.8]];
          items.push({ depth: axo.depth(Wd * 0.5, 0, zf + 5) + 0.5, kind: 'poly', pts: winPts.map((p) => axo.p(p[0], p[1], p[2])), fill: '#ffffff', stroke: '#000000', w: 0.75 });
          // Right side wall
          const sidePts = [[Wd, 0, zf], [Wd, Dd, zf], [Wd, Dd, zt], [Wd, 0, zt]];
          items.push({ depth: axo.depth(Wd, Dd * 0.5, zf + 4), kind: 'poly', pts: sidePts.map((p) => axo.p(p[0], p[1], p[2])), fill: sp6Gray(165), stroke: '#000000', w: 0.8 });
          // Roof planes
          const leftRoof = [[-0.8, -0.6, zt - 0.4], [Wd * 0.5, -0.6, zt + rise], [Wd * 0.5, Dd, zt + rise], [-0.8, Dd, zt - 0.4]];
          const rightRoof = [[Wd + 0.8, -0.6, zt - 0.4], [Wd * 0.5, -0.6, zt + rise], [Wd * 0.5, Dd, zt + rise], [Wd + 0.8, Dd, zt - 0.4]];
          items.push({ depth: axo.depth(Wd * 0.25, Dd * 0.5, zt + rise * 0.5) + 1.5, kind: 'poly', pts: leftRoof.map((p) => axo.p(p[0], p[1], p[2])), fill: sp6Gray(225), stroke: '#000000', w: 0.85 });
          items.push({ depth: axo.depth(Wd * 0.75, Dd * 0.5, zt + rise * 0.5) + 1.5, kind: 'poly', pts: rightRoof.map((p) => axo.p(p[0], p[1], p[2])), fill: sp6Gray(185), stroke: '#000000', w: 0.85 });
        }

        items.sort((a, b) => a.depth - b.depth);
        for (const it of items) {
          if (it.kind === 'poly') {
            parts.push(`<polygon points="${sp6PtsStr(it.pts)}" fill="${it.fill}" stroke="${it.stroke}" stroke-width="${it.w}" stroke-linejoin="round"/>`);
          } else if (it.kind === 'stick') {
            parts.push(`<line x1="${it.a.x.toFixed(1)}" y1="${it.a.y.toFixed(1)}" x2="${it.b.x.toFixed(1)}" y2="${it.b.y.toFixed(1)}" stroke="${it.colOut}" stroke-width="${it.wOut}" stroke-linecap="round"/>`);
            if (it.wIn > 0) {
              parts.push(`<line x1="${it.a.x.toFixed(1)}" y1="${it.a.y.toFixed(1)}" x2="${it.b.x.toFixed(1)}" y2="${it.b.y.toFixed(1)}" stroke="#ffffff" stroke-width="${it.wIn}" stroke-linecap="round"/>`);
            }
          }
        }

        sp6Para(parts, px0 + 11, py0 + ch - 36, st.cap, 48, { size: 6.8, fill: '#222222' });
      }

      parts.push(`<text x="30" y="560" font-family="Montserrat, Arial, sans-serif" font-size="6.8" fill="#333333">Illustrative sequence for a typical wood-framed addition. Member sizes, spacing, and the connection to the existing house are set by structural design and permit review.</text>`);
      return sp6SheetShell('SHEET A-6', 6, 'Build sequence for the illustrative addition', `${geocode.matchedAddress || ''} | Six steps, from footings to a closed shell`, 'Build sequence', parcelLabel, parts);
    }

    /* @page rules only work from the document, not from inside the widget shadow root, so add the
       landscape page size for Sheets A-1 to A-6 to the host document once. */
    function sp6EnsureDocumentPrintPage() {
      try {
        if (document.getElementById('sp6-print-page-style')) return;
        const st = document.createElement('style');
        st.id = 'sp6-print-page-style';
        st.textContent = '@page sp6-land { size: letter landscape; margin: 0.3in; }';
        document.head.appendChild(st);
      } catch (e) { /* print still works, sheets stay portrait */ }
    }

    function renderSixPagesSection(study) {
      const ctx = study.sixPagesCtx || { ok: false, neighborParcels: [], neighborBuildings: [], hoodDem: null, femaPolys: [], zoningPolys: [] };
      const sheets = [
        { id: 'sheet-a1', code: 'Sheet A-1', title: 'Preliminary Parcel Diagram (To Scale)', svg: renderSheetA1(study, ctx) },
        { id: 'sheet-a2', code: 'Sheet A-2', title: 'Site Analysis (Terrain, Contours & Neighbors)', svg: renderSheetA2(study, ctx) },
        { id: 'sheet-a3', code: 'Sheet A-3', title: 'Neighborhood Context in 3D', svg: renderSheetA3(study, ctx) },
        { id: 'sheet-a4', code: 'Sheet A-4', title: 'Zoning, Parcels & Flood Zones on 3D Site Model', svg: renderSheetA4(study, ctx) },
        { id: 'sheet-a5', code: 'Sheet A-5', title: 'Buildable Envelope & Illustrative Addition Massing (3D)', svg: renderSheetA5(study, ctx) },
        { id: 'sheet-a6', code: 'Sheet A-6', title: 'Build Sequence for the Illustrative Addition', svg: renderSheetA6(study) }
      ];
      return `
        <section class="report-section sp6-section" id="sec-six-pages">
          <div class="section-header">
            <div>
              <div class="section-kicker">Section 2 &middot; Architectural Site, 3D Context &amp; Build Sequence</div>
              <h2>Sheets A-1 to A-6 Printable B&amp;W Packet</h2>
            </div>
            <div class="section-note">Black and white printable architectural sheets &middot; One sheet per printed page</div>
          </div>
          <div class="sp6-grid">
            ${sheets.map((s) => `
              <article class="sp6-sheet" id="${s.id}">
                <div class="sp6-sheet-bar no-print">
                  <span class="sp6-sheet-code">${esc(s.code)}</span>
                  <span class="sp6-sheet-name">${esc(s.title)}</span>
                </div>
                <div class="sp6-svg-wrap">${s.svg}</div>
              </article>
            `).join('')}
          </div>
        </section>
      `;
    }


    function renderReport(study) {
      const { geocode, parcel, zoning, buildings, lidar, critical, envelope, optimized, nonSf, allSources } = study;
      const std = zoning.standards;
      const ex = study.existing || { ok: false };
      const vp = computeSharedViewport(parcel, buildings);

      const maxCovSqFt = (parcel.found && std.coded && std.coveragePct) ? parcel.areaSqFt * (std.coveragePct / 100) : null;
      const usedCovSqFt = buildings.found ? buildings.totalAreaSqFt : null;
      const usedCovPct = (parcel.found && usedCovSqFt !== null) ? (100 * usedCovSqFt) / parcel.areaSqFt : null;
      const remCovSqFt = (maxCovSqFt !== null && usedCovSqFt !== null) ? Math.max(0, maxCovSqFt - usedCovSqFt) : null;

      const farCapSqFt = (parcel.found && std.coded && std.far) ? parcel.areaSqFt * std.far : null;
      const livingSqFt = parcel.meta?.livingSqFt || null;
      const remFarSqFt = (farCapSqFt !== null && livingSqFt !== null) ? Math.max(0, farCapSqFt - livingSqFt) : null;

      const fitsParagraph = buildWhatLikelyFitsParagraph(study);

      // Build critical areas summary
      const critFlags = [];
      if (critical.fema.sfha) critFlags.push('FEMA Special Flood Hazard Area');
      if (critical.seattleEca.applicable && critical.seattleEca.hit) critFlags.push('Seattle ECA Steep Slope');
      if (lidar.ok && lidar.share40 >= 2) critFlags.push(`Lidar 40%+ steep slope (${fmtNum(lidar.share40, 0)}% of lot)`);
      else if (lidar.ok && lidar.share25 >= 10) critFlags.push(`Lidar 25%+ slope (${fmtNum(lidar.share25, 0)}% of lot)`);

      const critSummaryShort = critFlags.length > 0
        ? critFlags.join('; ')
        : (critical.fema.ok ? 'No mapped FEMA flood hazard or major steep slope flag' : 'Partially checked; see details below');

      // Banners
      const banners = [];
      if (nonSf.flagged) {
        banners.push(`
          <div class="banner banner-alert" role="alert">
            <div class="banner-title">This may not be a single-family house. Confirm the building type before using these figures.</div>
            <ul>${nonSf.reasons.map((r) => `<li>${esc(r)}</li>`).join('')}</ul>
          </div>
        `);
      }
      if (parcel.found && parcel.overTwoAcres) {
        banners.push(`
          <div class="banner banner-warn">
            <div class="banner-title">Large parcel notice (over 2 acres)</div>
            <div>This parcel is about ${fmtNum(parcel.acres, 2)} acres (${fmtSf(parcel.areaSqFt)}). Large lots often have subdivision rules, utility runs, or site-specific overlays that require a survey and pre-application check.</div>
          </div>
        `);
      }
      if (zoning.isDraft) {
        banners.push(`
          <div class="banner banner-warn">
            <div class="banner-title">Draft zoning map notice (City of Lynnwood)</div>
            <div>Zone "${esc(zoning.code)}" comes from the City of Lynnwood draft future-zone map. Confirm the adopted zone with the City of Lynnwood planning department before making design decisions.</div>
          </div>
        `);
      }
      if (buildings.found && buildings.nearestDistFt > 50) {
        banners.push(`
          <div class="banner banner-warn">
            <div class="banner-title">Building outline distance note</div>
            <div>The nearest mapped building outline on the parcel sits about ${Math.round(buildings.nearestDistFt)} ft from the geocoded address point. Confirm you are looking at the right structure on the lot.</div>
          </div>
        `);
      }

      // Key limits table rows
      const placeholderNote = std.isPlaceholder
        ? `<span class="placeholder-tag">Typical residential figures used for this sketch, confirm with the city.</span>`
        : '';

      const setbackCell = std.coded && std.setbacks
        ? `Front ${std.setbacks.front} ft, Side ${std.setbacks.side} ft, Rear ${std.setbacks.rear} ft${std.setbacks.streetSideNote ? `<div class="metric-sub">${esc(std.setbacks.streetSideNote)}</div>` : ''}${placeholderNote}`
        : `<span>${esc(std.unrecognizedMsg || 'Confirm with the local planning department.')}</span>`;

      const coverageCell = std.coded && std.coveragePct
        ? `${std.coveragePct}% cap${maxCovSqFt ? ` (${fmtSf(maxCovSqFt)})` : ''}${placeholderNote}`
        : `<span>${esc(std.isSeattleLR ? 'Verify coverage and FAR with the City of Seattle.' : 'Confirm with the local planning department.')}</span>`;

      const coverageCurrent = usedCovSqFt !== null
        ? `${fmtSf(usedCovSqFt)}${usedCovPct !== null ? ` (${fmtNum(usedCovPct, 1)}% of lot)` : ''}${remCovSqFt !== null ? `<div class="metric-sub">Room left: about ${fmtSf(remCovSqFt)}</div>` : ''}`
        : 'Building outline not found in public data';

      let farLimitCell = '';
      let farCurrentCell = '';
      let farBadge = '<span class="badge badge-muted">Check</span>';
      if (!std.coded) {
        farLimitCell = esc(std.farText);
        farCurrentCell = livingSqFt ? `Assessor living area: ${fmtSf(livingSqFt)}` : 'Living area not in public data';
      } else if (std.far) {
        farLimitCell = `${std.far} times lot area${farCapSqFt ? ` (cap ${fmtSf(farCapSqFt)})` : ''}`;
        if (livingSqFt !== null) {
          farCurrentCell = `Assessor living area: ${fmtSf(livingSqFt)}<div class="metric-sub">Estimated room left: ${fmtSf(remFarSqFt)}</div>`;
          farBadge = remFarSqFt > 250 ? '<span class="badge badge-ok">Room available</span>' : '<span class="badge badge-warn">Near cap</span>';
        } else {
          farCurrentCell = 'Existing living area is not listed in public parcel data; FAR cap is still shown.';
          farBadge = '<span class="badge badge-muted">Confirm existing sf</span>';
        }
      } else {
        farLimitCell = std.isPlaceholder
          ? 'No floor area ratio assumed, confirm with the city'
          : 'No floor area ratio in this zone';
        farCurrentCell = livingSqFt ? `Assessor living area: ${fmtSf(livingSqFt)}` : 'Not applicable';
        farBadge = '<span class="badge badge-ok">No FAR cap</span>';
      }

      const heightLimitCell = std.coded && std.heightFt
        ? `${std.heightFt} ft${std.heightNote ? `<div class="metric-sub">${esc(std.heightNote)}</div>` : ''}${placeholderNote}`
        : 'Confirm with the local planning department';

      const slopeLimitCell = 'Local steep slope review commonly starts around 25% to 40% grade';
      const slopeCurrentCell = lidar.ok
        ? `Avg ${fmtNum(lidar.avgSlope, 1)}%, median ${fmtNum(lidar.medianSlope, 1)}%, fall ${fmtNum(lidar.fallFt, 1)} ft<div class="metric-sub">25%+ area: ${fmtNum(lidar.share25, 0)}% &middot; 40%+ area: ${fmtNum(lidar.share40, 0)}%</div>`
        : esc(lidar.errorMessage || 'Slope data unavailable.');
      const slopeBadge = !lidar.ok
        ? '<span class="badge badge-warn">Unavailable</span>'
        : lidar.share40 >= 2
          ? '<span class="badge badge-alert">40%+ slope</span>'
          : lidar.share25 >= 10
            ? '<span class="badge badge-warn">25%+ slope</span>'
            : '<span class="badge badge-ok">Moderate / gentle</span>';

      const critCurrentCell = `
        <div><strong>FEMA Flood:</strong> ${esc(critical.fema.summary)}</div>
        ${critical.seattleEca.applicable ? `<div style="margin-top:4px;"><strong>Seattle ECA Steep Slope:</strong> ${esc(critical.seattleEca.summary)}</div>` : ''}
        ${lidar.ok ? `<div style="margin-top:4px;"><strong>Lidar Grade Flags:</strong> ${fmtNum(lidar.share25, 0)}% of lot at 25%+ slope, ${fmtNum(lidar.share40, 0)}% at 40%+ slope.</div>` : ''}
      `;
      const critBadge = critFlags.length > 0
        ? '<span class="badge badge-alert">Review needed</span>'
        : critical.fema.ok
          ? '<span class="badge badge-ok">No flag mapped</span>'
          : '<span class="badge badge-warn">Partial check</span>';

      // Optimized plan footer text
      let optFootHtml = `<div class="plan-sketch-label">Optimized planning sketch, not a permit drawing.</div>`;
      if (optimized.type === 'addition' || optimized.type === 'second-story') {
        optFootHtml += `
          <div><strong>${esc(optimized.label)}</strong></div>
          <div style="margin-top:4px;">Estimated range: <strong>${esc(optimized.costRange)}</strong> ($400 to $700 per sq ft). Typical timeline: ${esc(optimized.timeline)}.</div>
        `;
      } else if (optimized.type === 'adu') {
        optFootHtml += `
          <div><strong>${esc(optimized.label)}</strong></div>
          <div style="margin-top:4px;">${esc(optimized.note)}</div>
        `;
      } else {
        optFootHtml += `<div>${esc(optimized.note)}</div>`;
      }

      const currentFootHtml = `
        <div class="plan-sketch-label">Current lot and mapped footprint</div>
        <div>
          ${buildings.found
            ? `Mapped footprint: <strong>${fmtSf(buildings.totalAreaSqFt)}</strong>${usedCovPct !== null ? ` (${fmtNum(usedCovPct, 1)}% of lot)` : ''}${std.coded && std.coveragePct ? ` against a ${std.coveragePct}% coverage cap` : ''}.`
            : 'No mapped building outline was found in public footprint layers. Parcel and setback envelope are shown.'}
          ${envelope.fallbackUsed && envelope.fallbackNote ? `<div style="margin-top:4px;color:var(--warn-text);">${esc(envelope.fallbackNote)}</div>` : ''}
        </div>
      `;

      // Slope detail section HTML
      let slopeBodyHtml = '';
      if (lidar.ok) {
        const miniSvg = renderSlopeMapV8(study);
        slopeBodyHtml = `
          ${lidar.partialWarning ? `<div class="banner banner-warn">${esc(lidar.partialWarning)}</div>` : ''}
          <div class="slope-layout">
            <div class="slope-stats-grid">
              <div class="slope-stat">
                <div class="slope-stat-label">Average / Median Slope</div>
                <div class="slope-stat-val">${fmtNum(lidar.avgSlope, 1)}% / ${fmtNum(lidar.medianSlope, 1)}%</div>
                <div class="slope-stat-sub">${lidar.method === 'raster' ? `Across ${fmtNum(lidar.cellCount)} lidar cells inside the lot, measured over about 12 ft` : `Across ${lidar.cellCount} interior grid cells (${lidar.stepFt} ft spacing)`}</div>
              </div>
              <div class="slope-stat">
                <div class="slope-stat-label">Elevation Range &amp; Fall</div>
                <div class="slope-stat-val">${fmtNum(lidar.fallFt, 1)} ft fall</div>
                <div class="slope-stat-sub">Min ${fmtNum(lidar.minElevFt, 1)} ft to Max ${fmtNum(lidar.maxElevFt, 1)} ft (NAVD88)</div>
              </div>
              <div class="slope-stat">
                <div class="slope-stat-label">Steep Grade Share</div>
                <div class="slope-stat-val">${fmtNum(lidar.share25, 0)}% &ge; 25%</div>
                <div class="slope-stat-sub">${fmtNum(lidar.share40, 0)}% of lot at 40% slope or steeper</div>
              </div>
              <div class="slope-stat">
                <div class="slope-stat-label">Downhill &amp; DEM Resolution</div>
                <div class="slope-stat-val">${esc(lidar.downhillDirection)}</div>
                <div class="slope-stat-sub">${esc(lidar.demResolution)}</div>
              </div>
            </div>
            <div class="slope-map-card">
              ${miniSvg}
              <div class="slope-map-caption">
                ${lidar.method === 'raster' ? `<strong>Slope map:</strong> green under 15%, gold 15% to 25%, amber 25% to 40%, rust 40% or steeper. Dashed lines are ${study.contours ? `${study.contours.intervalFt} ft contours` : 'contours'}; EL. marks the high and low points (feet, NAVD88). From USGS 3DEP bare-earth lidar, not a topographic survey.` : `<strong>Sampled elevation grid (${lidar.sampleCount} points):</strong> Green under 15%, gold 15% to 25%, amber 25% to 40%, rust 40% or steeper. Planning estimate from USGS 3DEP bare-earth DEM, not a topographic survey.`}
              </div>
            </div>
          </div>
        `;
      } else {
        slopeBodyHtml = `
          <div class="banner banner-warn">
            <div class="banner-title">Lidar slope grid unavailable for this run</div>
            <div>${esc(lidar.errorMessage)}</div>
            ${lidar.spotElevFt !== null ? `<div style="margin-top:6px;">Single-point USGS EPQS elevation at the lot center: <strong>${fmtNum(lidar.spotElevFt, 1)} ft</strong>.</div>` : ''}
          </div>
        `;
      }

      const sourcesRows = allSources.map((s) => {
        const badgeClass = s.status === 'Loaded' ? 'badge-ok'
          : (s.status === 'Partial' || s.status === 'Fallback used') ? 'badge-warn'
          : (s.status === 'No feature' || s.status === 'No match') ? 'badge-muted'
          : 'badge-alert';
        return `
          <tr>
            <td><strong>${esc(s.name)}</strong></td>
            <td><span class="badge ${badgeClass}">${esc(s.status)}</span></td>
            <td class="tabular">${s.ms !== undefined ? `${s.ms} ms` : ''}</td>
            <td>${esc(s.note || '')}</td>
          </tr>
        `;
      }).join('');

      const html = `
        <div class="report-toolbar no-print">
          <div class="toolbar-left">
            <button type="button" id="tb-copy-btn" class="btn btn-outline">Copy address</button>
            <button type="button" id="tb-print-btn" class="btn btn-outline">Print report</button>
            <button type="button" id="tb-download-btn" class="btn btn-outline">Download summary (.txt)</button>
          </div>
          <div class="toolbar-right">
            <a href="#request-site-walk" id="tb-bt-btn" class="btn btn-brass" style="height:40px;padding:0 16px;font-size:13px;">Get your full study and a free site walk</a>
          </div>
        </div>

        <!-- 1. SITE RECORD: AERIAL, WHAT IS ON THE LOT, SLOPE (SHEET SP-1) -->
        <section class="report-section" id="sec-sheet">
          <div class="section-header">
            <div>
              <div class="section-kicker">Section 1 &middot; Existing Site Record</div>
              <h2>Sheet SP-1 Aerial, Site Coverage &amp; Slope</h2>
            </div>
            <div class="section-note">Measured from public aerial, land cover and lidar data</div>
          </div>

          <div class="sheet-frame">
            <div class="sheet-titleblock">
              <div>
                <div class="sheet-code">SHEET SP-1 &middot; EXISTING SITE RECORD</div>
                <div style="font-size:12.5px;color:rgba(255,249,242,0.82);margin-top:2px;">${esc(geocode.matchedAddress)}</div>
              </div>
              <div style="text-align:right;font-size:12px;color:var(--brass);">
                Pacific Pro Group &middot; WA Reg. # PACIFPG765OF
              </div>
            </div>

            <div class="sp1-top">
              <div class="sp1-aerial">${renderAerialFigure(study)}</div>
              <div class="sp1-onlot">
                <h3 class="sp1-h">What is already on the lot</h3>
                ${renderOnLotTable(study)}
              </div>
            </div>

            <div class="sheet-grid">
              <div class="sheet-col">
                <h3>Parcel &amp; Location</h3>
                <ul class="fact-list">
                  <li><span class="fact-k">Parcel ID / PIN</span><span class="fact-v">${esc(parcel.meta?.parcelId || 'Not listed')}</span></li>
                  <li><span class="fact-k">Jurisdiction</span><span class="fact-v">${esc(zoning.jurisdiction || geocode.city || 'Unknown')}</span></li>
                  <li><span class="fact-k">Coordinates</span><span class="fact-v">${geocode.lat.toFixed(5)}, ${geocode.lon.toFixed(5)}</span></li>
                  <li><span class="fact-k">Parcel Area (GIS)</span><span class="fact-v">${parcel.found ? fmtSf(parcel.areaSqFt) : 'Not found'}</span></li>
                  <li><span class="fact-k">Parcel Acres</span><span class="fact-v">${parcel.found ? `${fmtNum(parcel.acres, 3)} ac` : 'Not found'}</span></li>
                  <li><span class="fact-k">Parcel Source</span><span class="fact-v">${esc(parcel.sourceName || 'Unavailable')}</span></li>
                </ul>
              </div>

              <div class="sheet-col">
                <h3>Zoning &amp; Building</h3>
                <ul class="fact-list">
                  <li><span class="fact-k">Mapped Zone</span><span class="fact-v">${esc(zoning.code || 'Not mapped')}${zoning.isDraft ? ' (Draft)' : ''}</span></li>
                  <li><span class="fact-k">Zone Class</span><span class="fact-v">${esc(zoning.classDesc || 'Not listed')}</span></li>
                  <li><span class="fact-k">Assessor Land Use</span><span class="fact-v">${esc(parcel.meta?.landUse || 'Not listed')}</span></li>
                  <li><span class="fact-k">Mapped Footprint</span><span class="fact-v">${buildings.found ? fmtSf(buildings.totalAreaSqFt) : 'Not found'}</span></li>
                  <li><span class="fact-k">Footprint Source</span><span class="fact-v">${esc(buildings.sourceName)}</span></li>
                  <li><span class="fact-k">Assessor Living Area</span><span class="fact-v">${livingSqFt ? fmtSf(livingSqFt) : 'Not in public data'}</span></li>
                </ul>
              </div>

              <div class="sheet-col">
                <h3>Envelope &amp; Site Checks</h3>
                <ul class="fact-list">
                  <li><span class="fact-k">Buildable Envelope</span><span class="fact-v">${envelope.ok ? fmtSf(envelope.areaSqFt) : 'Not drawn'}</span></li>
                  <li><span class="fact-k">Max Coverage</span><span class="fact-v">${maxCovSqFt ? `${fmtSf(maxCovSqFt)} (${std.coveragePct}%)` : 'Confirm'}</span></li>
                  <li><span class="fact-k">Remaining Coverage</span><span class="fact-v">${remCovSqFt !== null ? fmtSf(remCovSqFt) : 'Confirm'}</span></li>
                  <li><span class="fact-k">Year Built</span><span class="fact-v">${parcel.meta?.yearBuilt || 'Not listed'}</span></li>
                  <li><span class="fact-k">FEMA Flood Zone</span><span class="fact-v">${critical.fema.zones.length ? esc(critical.fema.zones[0]) : (critical.fema.ok ? 'None mapped' : 'Unavailable')}</span></li>
                  <li><span class="fact-k">Optimized Sketch</span><span class="fact-v">${optimized.type !== 'none' ? fmtSf(optimized.areaSqFt) : 'Review on site'}</span></li>
                </ul>
              </div>
            </div>

            <div class="sp1-slope">
              <h3 class="sp1-h">Slope and grade</h3>
              ${slopeBodyHtml}
            </div>
          </div>
        </section>

        <!-- Report banners: kept after Section 1 in the markup so print keeps Section 1 first on page 1.
             On screen, CSS order shows them above Section 1. -->
        ${banners.length ? `<div class="report-banners">${banners.join('')}</div>` : ''}

        <!-- 2. SIX ARCHITECTURAL & 3D SHEETS (A-1 TO A-6), placed under Section 1 per Alex t15u Dec 17 -->
        ${renderSixPagesSection(study)}

        <!-- 3. FRONT SUMMARY -->
        <section class="report-section" id="sec-summary">
          <div class="section-header">
            <div>
              <div class="section-kicker">Section 3 &middot; Front Summary</div>
              <h2>Property Snapshot &amp; Key Limits</h2>
            </div>
            <div class="section-note">Free planning study &middot; Generated ${new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' })}</div>
          </div>

          <div class="summary-title-row">
            <div>
              <div class="summary-address">${esc(geocode.matchedAddress)}</div>
              <div class="summary-subline">
                <span><strong>Parcel:</strong> ${esc(parcel.meta?.parcelId || (parcel.found ? 'Matched (ID unlisted)' : 'Not found'))}</span>
                <span><strong>Jurisdiction:</strong> ${esc(zoning.jurisdiction || geocode.city || 'Unknown')}</span>
                <span class="zone-pill ${zoning.isDraft ? 'draft' : ''}">Zone: ${esc(zoning.code || 'Not mapped')}${zoning.isDraft ? ' (Draft)' : ''}</span>
              </div>
            </div>
          </div>

          <div class="metrics-grid">
            <div class="metric-box">
              <div class="metric-label">Lot Size</div>
              <div class="metric-value">${parcel.found ? fmtSf(parcel.areaSqFt) : 'Not found'}</div>
              <div class="metric-sub">${parcel.found ? `${fmtNum(parcel.acres, 2)} acres${parcel.meta?.assessorLotSqFt ? ` (Assessor: ${fmtSf(parcel.meta.assessorLotSqFt)})` : ''}` : 'Parcel polygon did not load'}</div>
            </div>

            <div class="metric-box">
              <div class="metric-label">Coverage &amp; Room Left</div>
              <div class="metric-value">${remCovSqFt !== null ? `~${fmtSf(remCovSqFt)} left` : (std.coded && maxCovSqFt ? `${std.coveragePct}% cap` : 'Confirm with city')}</div>
              <div class="metric-sub">${usedCovSqFt !== null ? `Mapped footprint ${fmtSf(usedCovSqFt)}${usedCovPct !== null ? ` (${fmtNum(usedCovPct, 1)}%)` : ''}${maxCovSqFt ? ` of ${fmtSf(maxCovSqFt)} cap` : ''}` : 'Building outline not found'}</div>
            </div>

            <div class="metric-box">
              <div class="metric-label">Floor Area Ratio (FAR)</div>
              <div class="metric-value">${!std.coded ? 'Confirm' : (std.far ? (farCapSqFt ? fmtSf(farCapSqFt) + ' cap' : `${std.far}x lot`) : 'No FAR cap')}</div>
              <div class="metric-sub">${!std.coded ? esc(std.farText) : (std.far ? (remFarSqFt !== null ? `Est. ${fmtSf(remFarSqFt)} left (living area ${fmtSf(livingSqFt)})` : 'Living area not in public data; cap shown') : esc(std.farText))}</div>
            </div>

            <div class="metric-box">
              <div class="metric-label">Setbacks &amp; Height</div>
              <div class="metric-value">${std.coded && std.setbacks ? `${std.setbacks.front}' / ${std.setbacks.side}' / ${std.setbacks.rear}'` : 'Confirm with city'}</div>
              <div class="metric-sub">${std.coded ? `Front / Side / Rear &middot; Height limit ${std.heightFt} ft${std.isPlaceholder ? ' (typical residential sketch figures)' : ''}` : esc(std.unrecognizedMsg || 'Zone not yet coded')}</div>
            </div>

            <div class="metric-box">
              <div class="metric-label">Lidar Lot Slope</div>
              <div class="metric-value">${lidar.ok ? `${fmtNum(lidar.avgSlope, 1)}% avg` : 'Unavailable'}</div>
              <div class="metric-sub">${lidar.ok ? `Median ${fmtNum(lidar.medianSlope, 1)}%, ${fmtNum(lidar.fallFt, 1)} ft fall, downhill ${esc(lidar.downhillDirection)}` : 'USGS 3DEP grid did not return'}</div>
            </div>

            <div class="metric-box">
              <div class="metric-label">Critical Areas</div>
              <div class="metric-value">${critFlags.length > 0 ? `${critFlags.length} flag${critFlags.length > 1 ? 's' : ''}` : (critical.fema.ok ? 'None mapped' : 'Partial')}</div>
              <div class="metric-sub">${esc(critSummaryShort)}</div>
            </div>

            <div class="metric-box">
              <div class="metric-label">Already Covered</div>
              <div class="metric-value">${ex.ok ? `${fmtSf(ex.hardSf)} (${fmtNum(100 * ex.hardSf / ex.lot, 0)}%)` : 'Not mapped'}</div>
              <div class="metric-sub">${ex.ok ? `Roofs ${fmtSf(ex.roofSf)}, paving ${fmtSf(ex.pavingSf)}${ex.decksSf ? `, decks ${fmtSf(ex.decksSf)}` : ''}` : 'Hard surfaces not in public land cover data here'}</div>
            </div>

            <div class="metric-box">
              <div class="metric-label">Driveway &amp; Paving</div>
              <div class="metric-value">${ex.ok ? (ex.driveSf !== null ? fmtSf(ex.driveSf) : fmtSf(ex.pavingSf)) : 'Not mapped'}</div>
              <div class="metric-sub">${ex.ok ? (ex.driveSf !== null ? `Driveway. All paving, patios and walks: ${fmtSf(ex.pavingSf)}` : 'Driveway, walks and patios combined (county map)') : 'Check on site'}</div>
            </div>

            <div class="metric-box">
              <div class="metric-label">Trees &amp; Planting</div>
              <div class="metric-value">${ex.ok && ex.treesSf !== null ? `${fmtNum(100 * ex.treesSf / ex.lot, 0)}% canopy` : 'Not mapped'}</div>
              <div class="metric-sub">${ex.ok && ex.treesSf !== null ? `${fmtSf(ex.treesSf)} under tree canopy${ex.plantedSf !== null ? `, ${fmtSf(ex.plantedSf)} yard and beds` : ''}` : 'Tree canopy map not available here'}</div>
            </div>
          </div>

          <div class="summary-takeaway">
            <strong>What likely fits:</strong> ${esc(fitsParagraph)}
          </div>
        </section>

        <!-- 4. CURRENT VS OPTIMIZED 2D LAYOUTS -->
        ${renderSitePlanSheets(study, vp)}

        <!-- 5. WHAT LIKELY FITS -->
        <section class="report-section" id="sec-fits">
          <div class="section-header">
            <div>
              <div class="section-kicker">Section 5 &middot; Planning Readout</div>
              <h2>What Likely Fits</h2>
            </div>
          </div>
          <p style="font-size:15.5px;max-width:860px;">${esc(fitsParagraph)}</p>
          <p style="font-size:13.5px;color:var(--muted);margin-top:12px;">
            Planning benchmarks from Pacific Pro Group: home additions and second stories typically run $400 to $700 per sq ft. Permits typically take 2 to 3 months. Construction timelines are 6 to 9 months for additions, 7 to 9 months for second stories and new custom homes, and 4 to 8 weeks for kitchens and baths. ADUs, whole house remodels, kitchens and baths, and new custom homes are priced in a written estimate. All work carries a lifetime labor warranty.
          </p>
        </section>

        <!-- 6. KEY LIMITS TABLE -->
        <section class="report-section" id="sec-limits">
          <div class="section-header">
            <div>
              <div class="section-kicker">Section 6 &middot; Zoning &amp; Site Limits</div>
              <h2>Key Limits Table</h2>
            </div>
            <div class="section-note">Source: ${esc(std.sourceLabel)}</div>
          </div>

          <div class="table-scroll">
            <table class="data-table">
              <thead>
                <tr>
                  <th style="width:18%;">Limit</th>
                  <th style="width:32%;">Zone Standard</th>
                  <th style="width:36%;">Observed on This Lot</th>
                  <th style="width:14%;">Status</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td><strong>Setbacks</strong></td>
                  <td>${setbackCell}</td>
                  <td>${envelope.ok ? `Buildable envelope inside setbacks: about ${fmtSf(envelope.areaSqFt)}${envelope.fallbackUsed ? ` (${esc(envelope.method)})` : ''}` : esc(envelope.method)}</td>
                  <td>${envelope.ok ? (std.isPlaceholder ? '<span class="badge badge-warn">Confirm city</span>' : '<span class="badge badge-ok">Mapped</span>') : '<span class="badge badge-muted">Confirm</span>'}</td>
                </tr>
                <tr>
                  <td><strong>Lot Coverage</strong></td>
                  <td>${coverageCell}</td>
                  <td>${coverageCurrent}</td>
                  <td>${remCovSqFt !== null ? (remCovSqFt >= 250 ? '<span class="badge badge-ok">Room left</span>' : '<span class="badge badge-warn">Tight</span>') : '<span class="badge badge-muted">Check</span>'}</td>
                </tr>
                <tr>
                  <td><strong>Floor Area Ratio (FAR)</strong></td>
                  <td>${farLimitCell}</td>
                  <td>${farCurrentCell}</td>
                  <td>${farBadge}</td>
                </tr>
                <tr>
                  <td><strong>Height Limit</strong></td>
                  <td>${heightLimitCell}</td>
                  <td>${parcel.meta?.stories ? `Assessor stories: ${parcel.meta.stories}` : 'Existing ridge height requires a site measurement'}</td>
                  <td>${std.coded && std.heightFt ? (std.isPlaceholder ? '<span class="badge badge-warn">Confirm city</span>' : '<span class="badge badge-ok">Coded</span>') : '<span class="badge badge-muted">Confirm</span>'}</td>
                </tr>
                <tr>
                  <td><strong>Lidar Slope</strong></td>
                  <td>${slopeLimitCell}</td>
                  <td>${slopeCurrentCell}</td>
                  <td>${slopeBadge}</td>
                </tr>
                <tr>
                  <td><strong>Hard Surface (Impervious)</strong></td>
                  <td>Set by city code and stormwater rules. In Western Washington, 2,000 sf or more of new plus replaced hard surface usually triggers added drainage review.</td>
                  <td>${ex.ok ? `${fmtSf(ex.hardSf)} existing (${fmtNum(100 * ex.hardSf / ex.lot, 1)}% of lot)<div class="metric-sub">Roofs ${fmtSf(ex.roofSf)}, paving ${fmtSf(ex.pavingSf)}${ex.decksSf ? `, decks ${fmtSf(ex.decksSf)}` : ''}</div>` : 'Not mapped in public land cover data for this address'}</td>
                  <td>${ex.ok ? '<span class="badge badge-ok">Measured</span>' : '<span class="badge badge-muted">Check</span>'}</td>
                </tr>
                <tr>
                  <td><strong>Critical Areas</strong></td>
                  <td>FEMA flood zones, mapped steep slopes, and lidar grade check</td>
                  <td>${critCurrentCell}</td>
                  <td>${critBadge}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <p class="report-fineprint">Planning estimate only. This is not a permit, a zoning approval or a survey.</p>
      `;

      const root = $('#report-root');
      root.innerHTML = html;
      root.hidden = false;
      wirePlanZoom(root);
      sp6EnsureDocumentPrintPage();
      $('#empty-state').hidden = true;

      // Update Buildertrend helper text
      ($('#bt-address-text') || {}).textContent = geocode.matchedAddress;

      // Wire toolbar buttons
      $('#tb-copy-btn').addEventListener('click', copyCurrentAddress);
      $('#tb-print-btn').addEventListener('click', () => (CFG.print ? CFG.print(ROOT) : window.print()));
      $('#tb-download-btn').addEventListener('click', () => downloadPlainTextSummary(study));
      $('#tb-bt-btn').addEventListener('click', (e) => {
        e.preventDefault();
        scrollToSiteWalk();
      });
    }

    function downloadPlainTextSummary(study) {
      const { geocode, parcel, zoning, buildings, lidar, critical, optimized, nonSf } = study;
      const std = zoning.standards;
      const lines = [
        'PACIFIC PRO GROUP - FREE LOT FEASIBILITY STUDY',
        'Edmonds (206) 446-5656 | Seattle (425) 570-9340 | WA Reg. # PACIFPG765OF',
        '========================================================================',
        `Address: ${geocode.matchedAddress}`,
        `Parcel ID: ${parcel.meta?.parcelId || 'Not listed'}`,
        `Jurisdiction: ${zoning.jurisdiction || geocode.city || 'Unknown'}`,
        `Zone: ${zoning.code || 'Not mapped'}${zoning.isDraft ? ' (Draft future-zone map, confirm adopted zone)' : ''}`,
        `Lot Size: ${parcel.found ? `${fmtSf(parcel.areaSqFt)} (${fmtNum(parcel.acres, 2)} acres)` : 'Not found'}`,
        `Mapped Building Footprint: ${buildings.found ? `${fmtSf(buildings.totalAreaSqFt)} (${buildings.sourceName})` : 'Not found'}`,
        '',
        'KEY LIMITS',
        `Setbacks: ${std.coded && std.setbacks ? `Front ${std.setbacks.front} ft, Side ${std.setbacks.side} ft, Rear ${std.setbacks.rear} ft` : 'Confirm with local planning department'}`,
        `Height Limit: ${std.coded && std.heightFt ? `${std.heightFt} ft` : 'Confirm with local planning department'}`,
        `Lot Coverage Cap: ${std.coded && std.coveragePct ? `${std.coveragePct}%` : 'Confirm with local planning department'}`,
        `Floor Area Ratio (FAR): ${std.farText}`,
        `Lidar Slope: ${lidar.ok ? `Avg ${fmtNum(lidar.avgSlope, 1)}%, Median ${fmtNum(lidar.medianSlope, 1)}%, Fall ${fmtNum(lidar.fallFt, 1)} ft, 25%+ share ${fmtNum(lidar.share25, 0)}%, 40%+ share ${fmtNum(lidar.share40, 0)}%, Downhill ${lidar.downhillDirection}` : 'Unavailable'}`,
        `FEMA Flood: ${critical.fema.summary}`,
        '',
        'ALREADY ON THE LOT',
        ...((study.existing && study.existing.ok)
          ? study.existing.rows.map((r) => `${r.label}: ${fmtSf(r.sf)} (${fmtNum(r.sf / study.existing.lot * 100, 1)}% of lot)`)
            .concat([`Hard surface total: ${fmtSf(study.existing.hardSf)} (${fmtNum(study.existing.hardSf / study.existing.lot * 100, 1)}% of lot)`,
              `Measured from: ${study.siteCover.sourceLabel}`])
          : ['Not mapped for this address in the free county land cover data.']),
        study.aerial && study.aerial.ok ? study.aerial.credit : '',
        '',
        'OPTIMIZED PLANNING SKETCH (NOT A PERMIT DRAWING)',
        `${optimized.label}`,
        optimized.costRange ? `Estimated Range: ${optimized.costRange} ($400 to $700 per sq ft)` : 'Other work is priced in a written estimate.',
        optimized.timeline ? `Typical Timeline: ${optimized.timeline}` : '',
        '',
        nonSf.flagged ? 'WARNING: This may not be a single-family house. Confirm the building type before using these figures.' : '',
        'DISCLAIMER: This study is a planning estimate. It is not a permit, a zoning approval or a survey.'
      ].filter((l) => l !== null && l !== undefined);

      const blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `feasibility-study-${(geocode.matchedAddress || 'property').toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 40)}.txt`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    }

    /* After a successful lookup, bring the top of the results (the toolbar and Section 1, the Existing Site Record) into view. */
    function scrollToReportTop(runId) {
      const go = () => {
        if (runId !== undefined && runId !== state.runId) return;
        const root = $('#report-root');
        if (!root || root.hidden) return;
        const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        /* Keep the results top below a sticky or fixed site header (for example the Board of Project Stewardship header).
           Uses the position the header will have once it sticks (its CSS top plus its height), so a sticky header that
           has not reached the top yet, or floats a little below it, is still counted. Looks in the document and, when the
           tool is mounted in a shadow root, inside that root too. Never shrinks a scroll margin set by the host CSS. */
        let offset = 0;
        try {
          const scopes = (ROOT && ROOT !== document && ROOT.querySelectorAll) ? [document, ROOT] : [document];
          const rootTopDoc = root.getBoundingClientRect().top + window.scrollY;
          scopes.forEach((scope) => {
            scope.querySelectorAll('header, .site-header, [data-sticky-header]').forEach((h) => {
              const cs = getComputedStyle(h);
              if (cs.display === 'none' || cs.visibility === 'hidden') return;
              const b = h.getBoundingClientRect();
              if (b.height <= 0 || b.height >= window.innerHeight / 2) return;
              const cssTop = parseFloat(cs.top);
              if (cs.position === 'fixed' && b.bottom > 0 && b.top < 80) {
                offset = Math.max(offset, b.bottom);
              } else if (cs.position === 'sticky' && Number.isFinite(cssTop) && cssTop >= 0 && cssTop < 80) {
                const parent = h.parentElement;
                const pBottomDoc = parent ? parent.getBoundingClientRect().bottom + window.scrollY : Infinity;
                if (pBottomDoc > rootTopDoc) offset = Math.max(offset, Math.max(b.bottom, cssTop + b.height));
              }
            });
          });
        } catch (e) { offset = 0; }
        root.style.scrollMarginTop = '';
        const cssMargin = parseFloat(getComputedStyle(root).scrollMarginTop) || 0;
        const needed = offset > 0 ? Math.ceil(offset + 8) : 0;
        if (needed > cssMargin) root.style.scrollMarginTop = needed + 'px';
        try {
          root.scrollIntoView({ behavior: reduce ? 'instant' : 'smooth', block: 'start' });
        } catch (e) {
          root.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
        }
        /* Move keyboard and screen reader focus to the results, and close the phone keyboard if it is open. */
        try {
          const input = $('#address-input');
          if (input && document.activeElement === input) input.blur();
          if (!root.hasAttribute('tabindex')) root.setAttribute('tabindex', '-1');
          if (!root.hasAttribute('role')) { root.setAttribute('role', 'region'); root.setAttribute('aria-label', 'Feasibility study results'); }
          root.focus({ preventScroll: true });
        } catch (e) { /* older browsers */ }
      };
      if (window.requestAnimationFrame) requestAnimationFrame(() => requestAnimationFrame(go)); else setTimeout(go, 0);
    }

    function scrollToSiteWalk() {
      const target = $('#request-site-walk') || (CFG.siteWalkTarget ? CFG.siteWalkTarget() : null);
      if (!target) return;
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      if (target.classList) {
        target.classList.add('site-walk-highlight');
        setTimeout(() => target.classList.remove('site-walk-highlight'), 1800);
      }
    }

    /* =========================================================================
       POLISHED STAGE LOADER CONTROLLER
       ========================================================================= */
    const STAGE_WEIGHTS = {
      address: 14,
      parcel: 18,
      zone: 16,
      building: 18,
      lidar: 22,
      layout: 12
    };

    const loaderState = {
      pct: 0,
      stageStatus: {}
    };

    function resetLoader(addressText) {
      $('#loader-panel').classList.add('visible');
      $('#loader-headline').textContent = `Looking up ${addressText}`;
      $('#progress-fill').classList.add('running');
      $('#progress-fill').style.width = '4%';
      $('#progress-track').setAttribute('aria-valuenow', '4');
      loaderState.pct = 4;
      loaderState.stageStatus = {};

      ROOT.querySelectorAll('.stage-pill').forEach((pill) => {
        pill.className = 'stage-pill';
        pill.querySelector('.stage-detail').textContent = 'Waiting';
      });

      clearInterval(state.timerInterval);
      state.startTime = performance.now();
      state.timerInterval = setInterval(() => {
        const sec = ((performance.now() - state.startTime) / 1000).toFixed(1);
        $('#loader-meta').textContent = `${Math.round(loaderState.pct)}% complete, ${sec}s`;
      }, 150);
    }

    function setStage(stageKey, status, detailText) {
      const pill = ROOT.querySelector(`.stage-pill[data-stage="${stageKey}"]`);
      if (!pill) return;
      pill.className = `stage-pill ${status}`;
      pill.querySelector('.stage-detail').textContent = detailText;
      loaderState.stageStatus[stageKey] = status;

      let pct = 0;
      for (const [k, w] of Object.entries(STAGE_WEIGHTS)) {
        const st = loaderState.stageStatus[k];
        if (st === 'done' || st === 'warn' || st === 'error') pct += w;
        else if (st === 'active') pct += w * 0.45;
      }
      loaderState.pct = Math.max(loaderState.pct, Math.min(100, pct));
      $('#progress-fill').style.width = `${loaderState.pct}%`;
      $('#progress-track').setAttribute('aria-valuenow', String(Math.round(loaderState.pct)));

      const sec = ((performance.now() - state.startTime) / 1000).toFixed(1);
      $('#loader-meta').textContent = `${Math.round(loaderState.pct)}% complete, ${sec}s`;
    }

    function finishLoader(headlineText) {
      clearInterval(state.timerInterval);
      loaderState.pct = 100;
      $('#progress-fill').style.width = '100%';
      $('#progress-fill').classList.remove('running');
      $('#progress-track').setAttribute('aria-valuenow', '100');
      const sec = ((performance.now() - state.startTime) / 1000).toFixed(1);
      $('#loader-headline').textContent = headlineText;
      $('#loader-meta').textContent = `100% complete, ${sec}s`;
    }

    /* =========================================================================
       MAIN ORCHESTRATOR
       ========================================================================= */
    /* =========================================================================
       v8 SITE DATA: one-request lidar raster, contours, what is on the lot, aerial photo
       ========================================================================= */
    const SITE_ENDPOINTS = {
      demExport: 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage',
      kcLandCover: 'https://services.arcgis.com/Ej0PsM5Aw677QF1W/arcgis/rest/services/LANDCOVER_LAND_CLASS_2023_AREA_3027/FeatureServer/0/query',
      snoImperviousTile: 'https://gis.snoco.org/host/rest/services/Hosted/pds_impervious/MapServer/tile',
      snoCanopyTile: 'https://gis.snoco.org/host/rest/services/Hosted/pds_tree_canopy_2020/MapServer/tile',
      kcAerial: 'https://gismaps.kingcounty.gov/arcgis/rest/services/BaseMaps/KingCo_Aerial_2025/MapServer/export',
      snoAerial: 'https://gis.snoco.org/sas/rest/services/SAS_Services/SAS_Imagery_2024/MapServer/export',
      naipAerial: 'https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer/exportImage'
    };
    const FT_PER_M = 3.28084;

    function siteCountyHint(geo, parcel) {
      const lat = geo.lat, lon = geo.lon;
      const county = String((geo && geo.county) || '');
      const city = String((geo && geo.city) || '');
      const king = /king/i.test(county) || (lat >= 47.08 && lat <= 47.785 && lon >= -122.55 && lon <= -121.05);
      const sno = /snohomish/i.test(county) || /edmonds|woodway|lynnwood|mountlake|mill creek|everett|brier/i.test(city) || (lat >= 47.765 && lat <= 48.32 && lon >= -122.45 && lon <= -121.0);
      return { king, sno };
    }

    /* ArcGIS exportImage / export with imageSR 4326 always returns pixels that are square in degrees.
       When the requested size does not match the box's degree aspect, the server widens the short side
       about the center (measured: about 1.48x taller in latitude here when the size was set from feet).
       So: pick sizes with the box's degree aspect, and use the extent the server will really return. */
    function degSquareSize(box, n, mode) {
      const dLon = box.maxLon - box.minLon, dLat = box.maxLat - box.minLat;
      if (mode === 'rows') {
        const h = Math.max(8, n);
        return { w: Math.max(8, Math.round(h * dLon / dLat)), h };
      }
      return dLon >= dLat
        ? { w: n, h: Math.max(8, Math.round(n * dLat / dLon)) }
        : { w: Math.max(8, Math.round(n * dLon / dLat)), h: n };
    }
    function exportedExtent(box, w, h, projector) {
      const dLon = box.maxLon - box.minLon, dLat = box.maxLat - box.minLat;
      const px = Math.max(dLon / w, dLat / h);
      const cLon = (box.minLon + box.maxLon) / 2, cLat = (box.minLat + box.maxLat) / 2;
      const minLon = cLon - px * w / 2, maxLon = cLon + px * w / 2, minLat = cLat - px * h / 2, maxLat = cLat + px * h / 2;
      const p0 = projector.toFeet(minLon, minLat), p1 = projector.toFeet(maxLon, maxLat);
      return { minLon, minLat, maxLon, maxLat, minX: p0.x, minY: p0.y, maxX: p1.x, maxY: p1.y };
    }

    function padLonLatBox(parcel, padFt) {
      const bb = parcel.bboxLocal;
      const sw = parcel.projector.toLonLat(bb.minX - padFt, bb.minY - padFt);
      const ne = parcel.projector.toLonLat(bb.maxX + padFt, bb.maxY + padFt);
      return { minLon: sw.lon, minLat: sw.lat, maxLon: ne.lon, maxLat: ne.lat,
        minX: bb.minX - padFt, minY: bb.minY - padFt, maxX: bb.maxX + padFt, maxY: bb.maxY + padFt };
    }

    async function fetchBinary(url, timeoutMs, label) {
      const controller = new AbortController();
      state.activeControllers.push(controller);
      const timer = setTimeout(() => controller.abort(), timeoutMs);
      try {
        await _acquireFetchSlot();
        try {
          const res = await fetch(url, { signal: controller.signal, credentials: 'omit', mode: 'cors' });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const ct = res.headers.get('content-type') || '';
          if (/json|html|xml/i.test(ct)) throw new Error('service returned a message instead of data');
          return await res.arrayBuffer();
        } finally { _releaseFetchSlot(); }
      } catch (err) {
        throw new Error(friendlyError(err, label, timeoutMs));
      } finally {
        clearTimeout(timer);
        const idx = state.activeControllers.indexOf(controller);
        if (idx >= 0) state.activeControllers.splice(idx, 1);
      }
    }

    /* --- Lidar: one USGS 3DEP exportImage request returns a raw float grid (about 1 m cells) --- */
    async function fetchDemRaster(geo, parcel) {
      if (!parcel || !parcel.found) return { ok: false, error: 'No parcel boundary to sample.' };
      const box0 = padLonLatBox(parcel, 12);
      // Rows about 3.28 ft tall; columns follow from square pixels in degrees (see exportedExtent).
      let cell = 3.28;
      let size = degSquareSize(box0, Math.round((box0.maxY - box0.minY) / cell), 'rows');
      while (size.w * size.h > 40000) { cell *= 1.25; size = degSquareSize(box0, Math.round((box0.maxY - box0.minY) / cell), 'rows'); }
      const w = size.w, h = size.h;
      const box = exportedExtent(box0, w, h, parcel.projector);
      const wFt = box.maxX - box.minX, hFt = box.maxY - box.minY;
      const params = new URLSearchParams({
        bbox: `${box.minLon.toFixed(7)},${box.minLat.toFixed(7)},${box.maxLon.toFixed(7)},${box.maxLat.toFixed(7)}`,
        bboxSR: '4326', imageSR: '4326', size: `${w},${h}`, format: 'bsq', pixelType: 'F32',
        noData: '-9999', interpolation: 'RSP_BilinearInterpolation', f: 'image'
      });
      const t0 = performance.now();
      let buf = null, lastErr = null;
      for (let attempt = 0; attempt < 2 && !buf; attempt++) {
        try { buf = await fetchBinary(`${SITE_ENDPOINTS.demExport}?${params}`, 14000, 'USGS 3DEP elevation raster'); }
        catch (e) { lastErr = e; await new Promise((r) => setTimeout(r, 500)); }
      }
      if (!buf || buf.byteLength < w * h * 4) return { ok: false, error: lastErr ? lastErr.message : 'Elevation raster was empty.', ms: Math.round(performance.now() - t0) };
      const raw = new Float32Array(buf.slice(0, w * h * 4));
      const z = new Float64Array(w * h);
      let good = 0;
      for (let i = 0; i < w * h; i++) {
        const v = raw[i];
        if (Number.isFinite(v) && v > -500 && v < 9000) { z[i] = v * FT_PER_M; good++; } else z[i] = NaN;
      }
      if (good < w * h * 0.5) return { ok: false, error: 'Elevation raster had too many empty cells.', ms: Math.round(performance.now() - t0) };
      const cx = wFt / w, cy = hFt / h;
      // cell (c, r): row 0 is north. Local feet of the cell center:
      const cellXY = (c, r) => ({ x: box.minX + (c + 0.5) * cx, y: box.maxY - (r + 0.5) * cy });
      const inside = new Uint8Array(w * h);
      for (let r = 0; r < h; r++) for (let c = 0; c < w; c++) {
        if (pointInPolygon(cellXY(c, r), parcel.polygon)) inside[r * w + c] = 1;
      }
      return { ok: true, w, h, cx, cy, box, z, inside, cellXY, ms: Math.round(performance.now() - t0), url: `${SITE_ENDPOINTS.demExport}?${params}` };
    }

    function lidarFromDem(dem) {
      const { w, h, cx, cy, z, inside } = dem;
      const slopes = [], elevs = [];
      let sumGx = 0, sumGy = 0, n = 0;
      const slope = new Float64Array(w * h).fill(NaN);
      let hi = null, lo = null;
      // planning-scale gradient: neighbors about 6 ft away on each side (a 12 to 13 ft baseline), so 1 m bumps do not read as slopes
      const kx = Math.max(1, Math.round(6 / cx)), ky = Math.max(1, Math.round(6 / cy));
      for (let r = ky; r < h - ky; r++) for (let c = kx; c < w - kx; c++) {
        const i = r * w + c;
        if (!inside[i]) continue;
        const zl = z[i - kx], zr = z[i + kx], zn = z[i - ky * w], zs = z[i + ky * w];
        if (![zl, zr, zn, zs, z[i]].every(Number.isFinite)) continue;
        const gx = (zr - zl) / (2 * kx * cx);      // ft per ft toward east
        const gy = (zn - zs) / (2 * ky * cy);      // ft per ft toward north
        const s = 100 * Math.hypot(gx, gy);
        slope[i] = s; slopes.push(s); sumGx += gx; sumGy += gy; n++;
      }
      for (let i = 0; i < w * h; i++) {
        if (!inside[i] || !Number.isFinite(z[i])) continue;
        elevs.push(z[i]);
        if (!hi || z[i] > hi.z) hi = { i, z: z[i] };
        if (!lo || z[i] < lo.z) lo = { i, z: z[i] };
      }
      if (slopes.length < 6) return null;
      const sorted = slopes.slice().sort((a, b) => a - b);
      const avgSlope = slopes.reduce((a, b) => a + b, 0) / slopes.length;
      const medianSlope = sorted[Math.floor(sorted.length / 2)];
      const share25 = 100 * slopes.filter((s) => s >= 25).length / slopes.length;
      const share40 = 100 * slopes.filter((s) => s >= 40).length / slopes.length;
      const meanGx = sumGx / n, meanGy = sumGy / n;
      const overall = Math.hypot(meanGx, meanGy);
      const downhillDirection = overall < 0.008 ? 'Nearly level (no clear downhill direction)' : compassFromVector(-meanGx, -meanGy);
      const toPt = (o) => { const p = dem.cellXY(o.i % w, Math.floor(o.i / w)); return { x: p.x, y: p.y, elevFt: o.z }; };
      // compatibility samples (about 200) for older helpers
      const stride = Math.max(1, Math.round(Math.sqrt(slopes.length / 180)));
      const samples = [];
      for (let r = 1; r < h - 1; r += stride) for (let c = 1; c < w - 1; c += stride) {
        const i = r * w + c;
        if (!inside[i] || !Number.isFinite(z[i])) continue;
        const p = dem.cellXY(c, r); samples.push({ x: p.x, y: p.y, elevFt: z[i], slopePct: slope[i] });
      }
      return {
        ok: true,
        method: 'raster',
        sourceName: 'USGS 3DEP bare-earth elevation (one raster request)',
        samples, sampleCount: elevs.length, cellCount: slopes.length,
        stepFt: Math.round(((cx + cy) / 2) * 10) / 10,
        avgSlope, medianSlope, maxSlope: sorted[sorted.length - 1], share25, share40,
        minElevFt: lo.z, maxElevFt: hi.z, fallFt: hi.z - lo.z,
        highPt: toPt(hi), lowPt: toPt(lo),
        downhillVec: overall < 0.008 ? null : { x: -meanGx / overall, y: -meanGy / overall },
        downhillDirection,
        demResolution: `USGS 3DEP bare-earth model, read on a ${fmtNum((cx + cy) / 2, 1)} ft grid`,
        slopeGrid: slope,
        partialWarning: null,
        sourceLog: { name: 'USGS 3DEP elevation raster', status: 'Loaded', ms: dem.ms, note: `${dem.w} x ${dem.h} cells in one request` }
      };
    }

    /* --- Contours by marching squares on the elevation raster --- */
    function pickContourInterval(fallFt) {
      if (!Number.isFinite(fallFt)) return 2;
      if (fallFt <= 5) return 1;
      if (fallFt <= 14) return 2;
      if (fallFt <= 40) return 5;
      return 10;
    }

    function computeContours(dem, intervalFt) {
      const { w, h, z } = dem;
      let zmin = Infinity, zmax = -Infinity;
      for (let i = 0; i < w * h; i++) { const v = z[i]; if (Number.isFinite(v)) { if (v < zmin) zmin = v; if (v > zmax) zmax = v; } }
      const out = [];
      if (!Number.isFinite(zmin)) return out;
      const pt = (c, r) => dem.cellXY(c, r);
      for (let lev = Math.ceil(zmin / intervalFt) * intervalFt; lev <= zmax; lev += intervalFt) {
        const segs = [];
        for (let r = 0; r < h - 1; r++) for (let c = 0; c < w - 1; c++) {
          const a = z[r * w + c], b = z[r * w + c + 1], cc = z[(r + 1) * w + c + 1], d = z[(r + 1) * w + c];
          if (!(Number.isFinite(a) && Number.isFinite(b) && Number.isFinite(cc) && Number.isFinite(d))) continue;
          const idx = (a >= lev ? 8 : 0) | (b >= lev ? 4 : 0) | (cc >= lev ? 2 : 0) | (d >= lev ? 1 : 0);
          if (idx === 0 || idx === 15) continue;
          const P = {
            t: () => { const f = (lev - a) / (b - a); const p0 = pt(c, r), p1 = pt(c + 1, r); return { x: p0.x + (p1.x - p0.x) * f, y: p0.y }; },
            rgt: () => { const f = (lev - b) / (cc - b); const p0 = pt(c + 1, r), p1 = pt(c + 1, r + 1); return { x: p0.x, y: p0.y + (p1.y - p0.y) * f }; },
            btm: () => { const f = (lev - d) / (cc - d); const p0 = pt(c, r + 1), p1 = pt(c + 1, r + 1); return { x: p0.x + (p1.x - p0.x) * f, y: p0.y }; },
            lft: () => { const f = (lev - a) / (d - a); const p0 = pt(c, r), p1 = pt(c, r + 1); return { x: p0.x, y: p0.y + (p1.y - p0.y) * f }; }
          };
          const table = {
            1: [['lft', 'btm']], 2: [['btm', 'rgt']], 3: [['lft', 'rgt']], 4: [['t', 'rgt']], 5: [['lft', 't'], ['btm', 'rgt']],
            6: [['t', 'btm']], 7: [['lft', 't']], 8: [['lft', 't']], 9: [['t', 'btm']], 10: [['t', 'rgt'], ['lft', 'btm']],
            11: [['t', 'rgt']], 12: [['lft', 'rgt']], 13: [['btm', 'rgt']], 14: [['lft', 'btm']]
          };
          for (const [e1, e2] of table[idx]) segs.push([P[e1](), P[e2]()]);
        }
        // chain segments into polylines
        const key = (p) => `${Math.round(p.x * 20)},${Math.round(p.y * 20)}`;
        const ends = new Map();
        segs.forEach((s, i) => { for (const k of [key(s[0]), key(s[1])]) { if (!ends.has(k)) ends.set(k, []); ends.get(k).push(i); } });
        const used = new Uint8Array(segs.length);
        for (let i = 0; i < segs.length; i++) {
          if (used[i]) continue;
          used[i] = 1;
          const line = [segs[i][0], segs[i][1]];
          for (const dir of [1, 0]) {
            let guard = 0;
            while (guard++ < 5000) {
              const tip = dir ? line[line.length - 1] : line[0];
              const cand = (ends.get(key(tip)) || []).find((j) => !used[j]);
              if (cand === undefined) break;
              used[cand] = 1;
              const s = segs[cand];
              const nxt = key(s[0]) === key(tip) ? s[1] : s[0];
              if (dir) line.push(nxt); else line.unshift(nxt);
            }
          }
          let len = 0;
          for (let k = 1; k < line.length; k++) len += Math.hypot(line[k].x - line[k - 1].x, line[k].y - line[k - 1].y);
          if (len >= 6) out.push({ elevFt: lev, points: line, lengthFt: len });
        }
      }
      return out;
    }

    /* --- Land cover: what is already on the lot --- */
    const LANDCOVER_GROUPS = {
      building: { key: 'roof', label: 'Roofed buildings' },
      driveway: { key: 'driveway', label: 'Driveway' },
      unpaved_driveway: { key: 'gravel', label: 'Gravel or compacted driveway' },
      concrete_patio: { key: 'patio', label: 'Patio and hardscape' },
      deck: { key: 'deck', label: 'Decks' },
      sidewalk: { key: 'walk', label: 'Walks and sidewalk' },
      unpaved_sidewalk: { key: 'gravel', label: 'Gravel or compacted surface' },
      pavement: { key: 'paved', label: 'Other paving and parking' },
      parking: { key: 'paved', label: 'Other paving and parking' },
      road: { key: 'paved', label: 'Other paving and parking' },
      compacted_surface: { key: 'gravel', label: 'Gravel or compacted surface' },
      unpaved_parking: { key: 'gravel', label: 'Gravel or compacted surface' },
      unpaved_road: { key: 'gravel', label: 'Gravel or compacted surface' },
      swimming_pool: { key: 'pool', label: 'Pool' },
      above_ground_swim: { key: 'pool', label: 'Pool' },
      sport_ground: { key: 'court', label: 'Sport court' },
      unpaved_sport_ground: { key: 'gravel', label: 'Gravel or compacted surface' },
      forest: { key: 'trees', label: 'Tree canopy' },
      shrub: { key: 'shrub', label: 'Shrubs and planting beds' },
      planting_strip: { key: 'shrub', label: 'Shrubs and planting beds' },
      op_sp_dev: { key: 'yard', label: 'Open yard (low planting)' },
      wild_grass: { key: 'yard', label: 'Open yard (low planting)' },
      pasture: { key: 'yard', label: 'Open yard (low planting)' },
      cultivated_crops: { key: 'yard', label: 'Open yard (low planting)' },
      bareland: { key: 'bare', label: 'Bare ground' },
      under_construction: { key: 'bare', label: 'Bare ground' },
      water: { key: 'water', label: 'Water' },
      dock: { key: 'deck', label: 'Decks' },
      bridge: { key: 'paved', label: 'Other paving and parking' },
      railway: { key: 'paved', label: 'Other paving and parking' }
    };
    const HARD_KEYS = ['roof', 'driveway', 'patio', 'walk', 'paved', 'pool', 'court', 'deck'];

    function esriRingsToLocal(rings, projector) {
      const parts = rings.map((ring) => cleanRing(ring.map(([lon, lat]) => projector.toFeet(lon, lat))));
      return parts.filter((p) => p.length >= 3);
    }
    function pointInRings(pt, rings) {
      let inside = false;
      for (const ring of rings) if (pointInPolygon(pt, ring)) inside = !inside;
      return inside;
    }

    function sampleParcelGrid(parcel, maxPts) {
      const bb = parcel.bboxLocal;
      let step = Math.max(1.2, Math.sqrt((bb.width * bb.height) / maxPts));
      const pts = [];
      for (let y = bb.minY + step / 2; y < bb.maxY; y += step) for (let x = bb.minX + step / 2; x < bb.maxX; x += step) {
        const p = { x, y };
        if (pointInPolygon(p, parcel.polygon) && !(parcel.holes || []).some((hh) => pointInPolygon(p, hh))) pts.push(p);
      }
      return { pts, step, cellSqFt: step * step };
    }

    async function fetchKingLandCover(parcel) {
      const box = padLonLatBox(parcel, 4);
      const params = new URLSearchParams({
        f: 'json', where: '1=1', geometry: `${box.minLon},${box.minLat},${box.maxLon},${box.maxLat}`, geometryType: 'esriGeometryEnvelope',
        inSR: '4326', spatialRel: 'esriSpatialRelIntersects', outFields: 'Category', returnGeometry: 'true', outSR: '4326', geometryPrecision: '7', resultRecordCount: '1500', maxAllowableOffset: '0.000001'
      });
      const data = await fetchJson(`${SITE_ENDPOINTS.kcLandCover}?${params}`, {}, 15000, 'King County 2023 land cover');
      const lb = getBounds(parcel.rings ? parcel.rings.flat() : parcel.polygon);
      const clipBox = { minX: lb.minX - 6, minY: lb.minY - 6, maxX: lb.maxX + 6, maxY: lb.maxY + 6 };
      const feats = (data.features || []).map((f) => ({
        cat: String(f.attributes && f.attributes.Category || ''),
        rings: esriRingsToLocal((f.geometry && f.geometry.rings) || [], parcel.projector)
          .map((r) => clipRingToBox(r, clipBox)).filter((r) => r.length >= 3)
      })).filter((f) => f.rings.length && LANDCOVER_GROUPS[f.cat]);
      return feats;
    }

    // Sutherland-Hodgman clip of one ring to an axis-aligned box. Land cover polygons can run
    // for blocks (one forest polygon had about 50,000 vertices); clipping keeps sampling fast.
    function clipRingToBox(ring, b) {
      let pts = ring;
      const edges = [
        (p) => p.x >= b.minX, (p) => p.x <= b.maxX, (p) => p.y >= b.minY, (p) => p.y <= b.maxY
      ];
      const cut = [
        (a, c) => ({ x: b.minX, y: a.y + (c.y - a.y) * (b.minX - a.x) / (c.x - a.x) }),
        (a, c) => ({ x: b.maxX, y: a.y + (c.y - a.y) * (b.maxX - a.x) / (c.x - a.x) }),
        (a, c) => ({ x: a.x + (c.x - a.x) * (b.minY - a.y) / (c.y - a.y), y: b.minY }),
        (a, c) => ({ x: a.x + (c.x - a.x) * (b.maxY - a.y) / (c.y - a.y), y: b.maxY })
      ];
      for (let e = 0; e < 4 && pts.length; e++) {
        const inside = edges[e], out = [];
        for (let i = 0; i < pts.length; i++) {
          const cur = pts[i], prev = pts[(i + pts.length - 1) % pts.length];
          const ci = inside(cur), pi = inside(prev);
          if (ci) { if (!pi) out.push(cut[e](prev, cur)); out.push(cur); }
          else if (pi) out.push(cut[e](prev, cur));
        }
        pts = out;
      }
      return pts;
    }

    function summarizePolygonCover(parcel, feats, buildings) {
      const grid = sampleParcelGrid(parcel, 24000);
      const area = {};
      const bboxes = feats.map((f) => getBounds(f.rings.flat()));
      let matched = 0;
      const extraRoofPts = [];
      const primaryPolys = (buildings && buildings.found ? buildings.all : []).map((b) => b.polygon);
      for (const p of grid.pts) {
        let hit = null;
        for (let i = 0; i < feats.length; i++) {
          const b = bboxes[i];
          if (p.x < b.minX || p.x > b.maxX || p.y < b.minY || p.y > b.maxY) continue;
          if (pointInRings(p, feats[i].rings)) { hit = feats[i]; break; }
        }
        if (!hit) continue;
        matched++;
        const g = LANDCOVER_GROUPS[hit.cat];
        area[g.key] = (area[g.key] || 0) + grid.cellSqFt;
        if (g.key === 'roof' && !primaryPolys.some((poly) => pointInPolygon(p, poly) || pointToPolygonDist(p, poly) < 3)) extraRoofPts.push(p);
      }
      const scale = parcel.areaSqFt / Math.max(1, grid.pts.length * grid.cellSqFt);
      Object.keys(area).forEach((k) => { area[k] *= scale; });
      // other roofed structures = land cover buildings mostly outside the mapped house outlines
      const others = [];
      for (const f of feats) {
        if (LANDCOVER_GROUPS[f.cat].key !== 'roof') continue;
        const ring = f.rings[0];
        const c = polygonCentroid(ring);
        if (!pointInPolygon(c, parcel.polygon)) continue;
        if (primaryPolys.some((poly) => pointInPolygon(c, poly) || fractionInside(ring, poly) > 0.4)) continue;
        const a = Math.abs(ringSignedArea(ring));
        if (a >= 40) others.push({ polygon: ring, areaSqFt: a });
      }
      return { area, coveredShare: matched / Math.max(1, grid.pts.length), otherStructures: others };
    }

    /* Snohomish County rasters (tiles): impervious 2021 model and tree canopy 2019 to 2020 */
    function lonLatToTilePx(lon, lat, z) {
      const n = 256 * Math.pow(2, z);
      const x = ((lon + 180) / 360) * n;
      const s = Math.sin((lat * Math.PI) / 180);
      const y = (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n;
      return { x, y };
    }
    function tilePxToLonLat(px, py, z) {
      const n = 256 * Math.pow(2, z);
      const lon = (px / n) * 360 - 180;
      const lat = (Math.atan(Math.sinh(Math.PI * (1 - (2 * py) / n))) * 180) / Math.PI;
      return { lon, lat };
    }
    async function loadTilePixels(url, timeoutMs) {
      const buf = await fetchBinary(url, timeoutMs, 'Snohomish County land cover tiles').catch((e) => {
        if (/HTTP 404/.test(e.message)) return null; // no data in this tile
        throw e;
      });
      if (!buf) return null;
      const bmp = await createImageBitmap(new Blob([buf]));
      const cv = document.createElement('canvas');
      cv.width = bmp.width; cv.height = bmp.height;
      const ctx = cv.getContext('2d', { willReadFrequently: true });
      ctx.drawImage(bmp, 0, 0);
      return ctx.getImageData(0, 0, cv.width, cv.height).data;
    }
    async function sampleSnoRaster(parcel, base, z) {
      const box = padLonLatBox(parcel, 2);
      const a = lonLatToTilePx(box.minLon, box.maxLat, z);
      const b = lonLatToTilePx(box.maxLon, box.minLat, z);
      const tx0 = Math.floor(a.x / 256), tx1 = Math.floor(b.x / 256), ty0 = Math.floor(a.y / 256), ty1 = Math.floor(b.y / 256);
      if ((tx1 - tx0 + 1) * (ty1 - ty0 + 1) > 9) throw new Error('Lot too large for the county land cover tiles.');
      const tiles = {};
      await Promise.all([...Array(tx1 - tx0 + 1).keys()].flatMap((i) => [...Array(ty1 - ty0 + 1).keys()].map(async (j) => {
        const tx = tx0 + i, ty = ty0 + j;
        tiles[`${tx},${ty}`] = await loadTilePixels(`${base}/${z}/${ty}/${tx}`, 12000);
      })));
      const cells = [];
      for (let py = Math.floor(a.y); py <= Math.ceil(b.y); py++) for (let px = Math.floor(a.x); px <= Math.ceil(b.x); px++) {
        const ll = tilePxToLonLat(px + 0.5, py + 0.5, z);
        const p = parcel.projector.toFeet(ll.lon, ll.lat);
        if (!pointInPolygon(p, parcel.polygon)) continue;
        const t = tiles[`${Math.floor(px / 256)},${Math.floor(py / 256)}`];
        let on = false, rgb = null;
        if (t) {
          const k = ((py % 256) * 256 + (px % 256)) * 4;
          on = t[k + 3] > 128; rgb = on ? [t[k], t[k + 1], t[k + 2]] : null;
        }
        const ll2 = tilePxToLonLat(px + 1, py + 1, z), ll0 = tilePxToLonLat(px, py, z);
        const p0 = parcel.projector.toFeet(ll0.lon, ll0.lat), p2 = parcel.projector.toFeet(ll2.lon, ll2.lat);
        cells.push({ p, on, rgb, x0: p0.x, y0: p0.y, x1: p2.x, y1: p2.y });
      }
      return cells;
    }

    function cellsToRuns(cells) {
      // merge horizontally adjacent "on" cells that share a row into rectangles for drawing
      const rows = new Map();
      for (const c of cells) {
        if (!c.on) continue;
        const k = Math.round(c.y0 * 4);
        if (!rows.has(k)) rows.set(k, []);
        rows.get(k).push(c);
      }
      const runs = [];
      rows.forEach((list) => {
        list.sort((m, n) => m.x0 - n.x0);
        let cur = null;
        for (const c of list) {
          if (cur && Math.abs(c.x0 - cur.x1) < 0.2) cur.x1 = c.x1;
          else { if (cur) runs.push(cur); cur = { x0: c.x0, x1: c.x1, y0: c.y0, y1: c.y1 }; }
        }
        if (cur) runs.push(cur);
      });
      return runs;
    }

    async function fetchSnoRasters(parcel) {
      const [imp, can] = await Promise.all([
        sampleSnoRaster(parcel, SITE_ENDPOINTS.snoImperviousTile, 17),
        sampleSnoRaster(parcel, SITE_ENDPOINTS.snoCanopyTile, 16).catch(() => null)
      ]);
      return { imp, can };
    }
    function finishSnoCover(raw, parcel, buildings) {
      const { imp, can } = raw;
      const polys = (buildings && buildings.found ? buildings.all : []).map((b) => b.polygon);
      const roofSqFt = buildings && buildings.found ? buildings.totalAreaSqFt : 0;
      const cellImp = parcel.areaSqFt / Math.max(1, imp.length);
      let impCount = 0, hardOutside = 0;
      const hardCells = [];
      for (const c of imp) {
        if (!c.on) continue;
        impCount++;
        if (!polys.some((poly) => pointInPolygon(c.p, poly) || pointToPolygonDist(c.p, poly) < 2.5)) { hardOutside++; hardCells.push(c); }
      }
      let canopyShare = null, canopyRuns = [];
      if (can && can.length) {
        canopyShare = can.filter((c) => c.on).length / can.length;
        canopyRuns = cellsToRuns(can);
      }
      const area = {};
      if (roofSqFt) area.roof = roofSqFt;
      area.hard = hardOutside * cellImp;
      if (canopyShare !== null) area.trees = canopyShare * parcel.areaSqFt;
      return { area, imperviousModelSqFt: impCount * cellImp, hardRuns: cellsToRuns(hardCells), canopyRuns, canopyLoaded: canopyShare !== null };
    }

    /* phase 1 (network, starts as soon as the parcel is known) */
    function startSiteCover(geo, parcel) {
      const t0 = performance.now();
      if (!parcel || !parcel.found) return Promise.resolve({ ok: false, note: 'No parcel boundary.' });
      const hint = siteCountyHint(geo, parcel);
      return (async () => {
        let lastErr = '';
        if (hint.king) {
          try {
            const feats = await fetchKingLandCover(parcel);
            if (feats.length) return { kind: 'king', feats, t0 };
          } catch (e) { lastErr = e.message; }
        }
        if (hint.sno) {
          try { return { kind: 'sno', raw: await fetchSnoRasters(parcel), t0 }; } catch (e) { lastErr = e.message; }
        }
        return { ok: false, t0, note: lastErr || 'No public land cover map covers this address.' };
      })();
    }
    /* phase 2 (needs the final building outlines) */
    function finishSiteCover(pre, parcel, buildings) {
      if (!pre || !pre.kind) return { ok: false, note: (pre && pre.note) || 'Not available.' };
      if (pre.kind === 'king') {
        const sum = summarizePolygonCover(parcel, pre.feats, buildings);
        if (sum.coveredShare > 0.5) {
          return { ok: true, method: 'polygons', ms: Math.round(performance.now() - pre.t0),
            sourceLabel: 'King County 2023 land cover, mapped from 2023 aerial imagery', features: pre.feats, ...sum };
        }
        return { ok: false, note: 'King County land cover did not cover this lot.' };
      }
      return { ok: true, method: 'raster', ms: Math.round(performance.now() - pre.t0),
        sourceLabel: 'Snohomish County impervious surface model (2021) and tree canopy map (2019 to 2020)',
        ...finishSnoCover(pre.raw, parcel, buildings) };
    }

    function summarizeExisting(study) {
      const cover = study.siteCover;
      const lot = study.parcel && study.parcel.found ? study.parcel.areaSqFt : 0;
      const b = study.buildings;
      const rows = [];
      if (!cover || !cover.ok || !lot) return { ok: false, rows, lot };
      const A = cover.area || {};
      const houseSf = b && b.found ? Math.round(b.primaryAreaSqFt || b.totalAreaSqFt) : null;
      const mappedOther = b && b.found ? Math.max(0, Math.round((b.totalAreaSqFt || 0) - (b.primaryAreaSqFt || b.totalAreaSqFt || 0))) : 0;
      const otherSf = cover.method === 'polygons'
        ? Math.round((cover.otherStructures || []).reduce((s, o) => s + o.areaSqFt, 0)) + mappedOther
        : mappedOther;
      let roofSf;
      if (cover.method === 'polygons') {
        roofSf = (houseSf || 0) + otherSf;
        if (!houseSf) roofSf = Math.round(A.roof || 0);
      } else roofSf = Math.round(b && b.found ? b.totalAreaSqFt : 0);
      const add = (key, label, sf, hard) => { if (sf && sf >= 1) rows.push({ key, label, sf: Math.round(sf), hard }); };
      add('house', 'Main house roof outline', houseSf, true);
      add('other', 'Garage, shed or other roofed structure', otherSf, true);
      if (cover.method === 'polygons') {
        add('driveway', 'Driveway', A.driveway, true);
        add('patio', 'Patio and hardscape', A.patio, true);
        add('walk', 'Walks and sidewalk', A.walk, true);
        add('paved', 'Other paving and parking', A.paved, true);
        add('deck', 'Decks', A.deck, true);
        add('pool', 'Pool', A.pool, true);
        add('court', 'Sport court', A.court, true);
        add('gravel', 'Gravel or compacted surface', A.gravel, false);
        add('trees', 'Tree canopy over the lot', A.trees, false);
        add('shrub', 'Shrubs and planting beds', A.shrub, false);
        add('yard', 'Open yard (low planting)', A.yard, false);
        add('bare', 'Bare ground', A.bare, false);
        add('water', 'Water', A.water, false);
      } else {
        add('hard', 'Driveway, walks, patios and other hard surface', A.hard, true);
        add('trees', 'Tree canopy over the lot', A.trees, false);
      }
      const hardSf = rows.filter((r) => r.hard).reduce((s, r) => s + r.sf, 0);
      const coverageSf = roofSf + (cover.method === 'polygons' ? Math.round(A.deck || 0) : 0);
      const openSf = Math.max(0, lot - hardSf);
      return {
        ok: true, rows, lot, roofSf, hardSf, coverageSf, openSf,
        decksSf: Math.round(A.deck || 0),
        driveSf: cover.method === 'polygons' ? Math.round((A.driveway || 0)) : null,
        pavingSf: cover.method === 'polygons' ? Math.round((A.driveway || 0) + (A.patio || 0) + (A.walk || 0) + (A.paved || 0)) : Math.round(A.hard || 0),
        treesSf: A.trees != null ? Math.round(A.trees) : null,
        plantedSf: cover.method === 'polygons' ? Math.round((A.shrub || 0) + (A.yard || 0)) : null,
        method: cover.method, sourceLabel: cover.sourceLabel
      };
    }

    /* --- Aerial photo: county orthophoto first, then USGS NAIP --- */
    function loadImageOk(url, timeoutMs) {
      return new Promise((resolve) => {
        const img = new Image();
        let done = false;
        const fin = (ok) => { if (done) return; done = true; clearTimeout(t); resolve(ok ? img : null); };
        const t = setTimeout(() => fin(false), timeoutMs);
        img.onload = () => fin(img.naturalWidth > 10);
        img.onerror = () => fin(false);
        img.referrerPolicy = 'no-referrer';
        img.src = url;
      });
    }
    async function fetchAerial(geo, parcel) {
      if (!parcel || !parcel.found) return { ok: false };
      const bb = parcel.bboxLocal;
      const pad = Math.max(30, Math.max(bb.width, bb.height) * 0.28);
      const box0 = padLonLatBox(parcel, pad);
      // Request pixels square in degrees so the server keeps this exact extent, then show the
      // photo at its true ground shape (feet), which is taller than the pixel grid in latitude.
      const req = degSquareSize(box0, 1000, 'long');
      const box = exportedExtent(box0, req.w, req.h, parcel.projector);
      const wFt = box.maxX - box.minX, hFt = box.maxY - box.minY;
      const w = wFt >= hFt ? 1000 : Math.round(1000 * wFt / hFt);
      const h = wFt >= hFt ? Math.round(1000 * hFt / wFt) : 1000;
      const bbox = `${box.minLon.toFixed(7)},${box.minLat.toFixed(7)},${box.maxLon.toFixed(7)},${box.maxLat.toFixed(7)}`;
      const hint = siteCountyHint(geo, parcel);
      const list = [];
      const mapExport = (u) => `${u}?bbox=${bbox}&bboxSR=4326&imageSR=4326&size=${req.w},${req.h}&format=jpg&transparent=false&f=image`;
      if (hint.king) list.push({ url: mapExport(SITE_ENDPOINTS.kcAerial), credit: 'Aerial photo: King County 2025 orthoimagery (EagleView)' });
      if (hint.sno) list.push({ url: mapExport(SITE_ENDPOINTS.snoAerial), credit: 'Aerial photo: Snohomish County 2024 orthoimagery' });
      list.push({ url: `${SITE_ENDPOINTS.naipAerial}?bbox=${bbox}&bboxSR=4326&imageSR=4326&size=${req.w},${req.h}&format=jpg&f=image`, credit: 'Aerial photo: USGS National Agriculture Imagery Program (NAIP)' });
      for (const cand of list) {
        const img = await loadImageOk(cand.url, 15000);
        if (img) return { ok: true, url: cand.url, credit: cand.credit, w, h, box };
      }
      return { ok: false };
    }

    async function runFeasibilityStudy(rawAddress) {
      const trimmed = rawAddress.trim();
      if (!trimmed) return;

      // Cancel any in-flight fetches from a prior lookup
      state.activeControllers.forEach((c) => {
        try { c.abort(); } catch { /* ignore */ }
      });
      state.activeControllers = [];
      const myRunId = ++state.runId;

      const btn = $('#lookup-btn');
      btn.disabled = true;
      btn.textContent = 'Looking up...';
      resetLoader(trimmed);
      await warmupArcGisOnline();
      if (myRunId !== state.runId) return;

      const allSources = [];

      try {
        // Stage 1: Address
        setStage('address', 'active', 'Geocoding street address...');
        const geocode = await geocodeAddress(trimmed);
        if (myRunId !== state.runId) return;
        allSources.push(...geocode.sources);
        setStage('address', 'done', geocode.city ? `${geocode.city}, ${geocode.state || 'WA'}` : 'Located');

        // Stage 2: Parcel
        setStage('parcel', 'active', 'Querying parcel GIS...');
        const parcel = await fetchParcel(geocode);
        if (myRunId !== state.runId) return;
        allSources.push(...parcel.sources);
        if (parcel.found) {
          setStage('parcel', 'done', `${fmtSf(parcel.areaSqFt)}`);
        } else {
          setStage('parcel', 'warn', 'Parcel polygon unavailable');
        }

        // Stages 3, 4, 5 in parallel (Zone, Building, Lidar + Critical Areas)
        setStage('zone', 'active', 'Checking city & county zoning...');
        setStage('building', 'active', 'Checking building outlines...');
        setStage('lidar', 'active', 'Sampling USGS 3DEP lidar...');

        const zonePromise = fetchZoning(geocode, parcel).then((z) => {
          if (myRunId !== state.runId) return z;
          if (z.code) {
            setStage('zone', z.isDraft ? 'warn' : 'done', z.isDraft ? `${z.code} (Draft)` : z.code);
          } else {
            setStage('zone', 'warn', 'Zone not mapped');
          }
          return z;
        });

        const buildingPromise = fetchBuildings(geocode, parcel).then((b) => {
          if (myRunId !== state.runId) return b;
          if (b.found) {
            setStage('building', 'done', `${fmtSf(b.totalAreaSqFt)}`);
          } else {
            setStage('building', 'warn', 'Outline not found');
          }
          return b;
        });

        // v8: one elevation raster request first; the older point sampler is the fallback
        const demPromise = fetchDemRaster(geocode, parcel).catch((e) => ({ ok: false, error: e.message }));
        const coverPre = startSiteCover(geocode, parcel).catch((e) => ({ ok: false, note: e.message }));
        const aerialPromise = fetchAerial(geocode, parcel).catch(() => ({ ok: false }));
        const lidarPromise = demPromise.then((dem) => {
          const viaRaster = dem && dem.ok ? lidarFromDem(dem) : null;
          if (viaRaster) { viaRaster.dem = dem; return viaRaster; }
          return fetchLidarSlope(geocode, parcel);
        }).then((l) => {
          if (myRunId !== state.runId) return l;
          if (l.ok) {
            setStage('lidar', l.partialWarning ? 'warn' : 'done', `${fmtNum(l.avgSlope, 1)}% avg slope`);
          } else {
            setStage('lidar', 'warn', 'Unavailable (plain notice shown)');
          }
          return l;
        });

        const criticalPromise = fetchCriticalAreas(geocode, parcel);

        let [zoning, buildings, lidar, critical] = await Promise.all([
          zonePromise,
          buildingPromise,
          lidarPromise,
          criticalPromise
        ]);
        if (myRunId !== state.runId) return;

        const zoneNeedsRetry = !zoning.code || /Assessor zoning field/i.test(zoning.sourceName || '');
        const bldgNeedsRetry = !buildings.found;
        if (zoneNeedsRetry || bldgNeedsRetry) {
          await new Promise((r) => setTimeout(r, 600));
          if (myRunId !== state.runId) return;
          if (zoneNeedsRetry) {
            setStage('zone', 'active', 'Checking city zoning again...');
            const z2 = await fetchZoning(geocode, parcel);
            if (myRunId !== state.runId) return;
            const z2Better = z2.code && !/Assessor zoning field/i.test(z2.sourceName || '');
            if (z2Better || (z2.code && !zoning.code)) zoning = z2;
            else zoning.sources = [...zoning.sources, ...z2.sources];
            if (zoning.code) setStage('zone', zoning.isDraft ? 'warn' : 'done', zoning.isDraft ? `${zoning.code} (Draft)` : zoning.code);
            else setStage('zone', 'warn', 'Zone not mapped');
          }
          if (bldgNeedsRetry) {
            setStage('building', 'active', 'Checking building outlines again...');
            const b2 = await fetchBuildings(geocode, parcel);
            if (myRunId !== state.runId) return;
            if (b2.found) buildings = b2;
            else buildings.sources = [...buildings.sources, ...b2.sources];
            if (buildings.found) setStage('building', 'done', `${fmtSf(buildings.totalAreaSqFt)}`);
            else setStage('building', 'warn', 'Outline not found');
          }
        }

        allSources.push(...zoning.sources, ...buildings.sources, lidar.sourceLog, ...critical.sources);

        setStage('layout', 'active', 'Mapping what is on the lot...');
        const sixPagesPromise = fetchSixPagesContext(geocode, parcel, zoning).catch(() => ({ ok: false, neighborParcels: [], neighborBuildings: [], hoodDem: null, femaPolys: [], zoningPolys: [] }));
        const [coverRaw, aerial, sixPagesCtx] = await Promise.all([coverPre, aerialPromise, sixPagesPromise]);
        if (myRunId !== state.runId) return;
        let siteCover;
        try { siteCover = finishSiteCover(coverRaw, parcel, buildings); } catch (e) { siteCover = { ok: false, note: e.message }; }
        let contours = null;
        if (lidar && lidar.ok && lidar.dem) {
          try {
            const iv = pickContourInterval(lidar.fallFt);
            contours = { intervalFt: iv, lines: computeContours(lidar.dem, iv) };
          } catch (e) { contours = null; }
        }

        // Stage 6: Layout
        setStage('layout', 'active', 'Drawing current & optimized plans...');
        const envelope = computeBuildableEnvelope(parcel, zoning.standards);
        const optimized = computeOptimizedPlan(parcel, zoning, buildings, envelope);
        const nonSf = checkNonSingleFamily(parcel, zoning, buildings);

        const study = {
          geocode,
          parcel,
          zoning,
          buildings,
          lidar,
          critical,
          envelope,
          optimized,
          nonSf,
          allSources,
          siteCover,
          aerial,
          contours,
          sixPagesCtx
        };
        study.existing = summarizeExisting(study);
        state.lastStudy = study;
        try { Object.defineProperty(ROOT, '__lastStudy', { value: study, configurable: true }); } catch (e) { /* test hook only */ }

        renderReport(study);
        setStage('layout', 'done', '2D plans ready');
        finishLoader(`Study ready for ${geocode.matchedAddress}`);
        scrollToReportTop(myRunId);
      } catch (err) {
        if (myRunId !== state.runId) return;
        setStage('address', 'error', 'Address not found');
        finishLoader('Could not complete lookup');
        $('#empty-state').hidden = true;
        const root = $('#report-root');
        root.hidden = false;
        root.innerHTML = `
          <div class="fatal-error" role="alert">
            <h3>We could not locate that address</h3>
            <p>${esc(err.message || 'Please check the street address and try again.')}</p>
            <p style="font-size:13px;margin-top:8px;">Tip: Include street number, street name, city, and WA, or click one of the three public test addresses above.</p>
          </div>
        `;
        scrollToReportTop(myRunId);
      } finally {
        if (myRunId === state.runId) {
          btn.disabled = false;
          btn.textContent = 'Look it up';
        }
      }
    }

    /* =========================================================================
       EVENT WIRING
       ========================================================================= */
    $('#lookup-form').addEventListener('submit', (e) => {
      e.preventDefault();
      const typedInput = $('#address-input');
      if (typedInput && typeof typedInput.blur === 'function') typedInput.blur();
      runFeasibilityStudy(typedInput.value);
    });

    ROOT.querySelectorAll('.sample-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const addr = btn.getAttribute('data-address') || '';
        $('#address-input').value = addr;
        runFeasibilityStudy(addr);
      });
    });

    ($('#scroll-bt-btn') || NOOP_EL).addEventListener('click', (e) => {
      e.preventDefault();
      scrollToSiteWalk();
    });

    ($('#next-copy-btn') || NOOP_EL).addEventListener('click', copyCurrentAddress);
    ($('#bt-copy-btn') || NOOP_EL).addEventListener('click', copyCurrentAddress);

    // Optional URL query parameter ?address=... for direct testing
    const urlAddr = new URLSearchParams(window.location.search).get('address');
    if (urlAddr) {
      // the address is taken out of the page link once it is read
      try {
        const u = new URL(window.location.href);
        u.searchParams.delete('address');
        history.replaceState(history.state, '', u.pathname + (u.search ? u.search : '') + u.hash);
      } catch (e) { /* keep going */ }
      $('#address-input').value = urlAddr;
      const start = () => runFeasibilityStudy(urlAddr);
      if (document.readyState === 'complete') start();
      else window.addEventListener('load', start, { once: true });
    }
  
}
window.PPGFeasibilityTool = { version: '20261202b', mount: mount, template: "<div class=\"ppgfs-root\"><main class=\"wrap\">\n    <section class=\"search-panel\" aria-label=\"Address lookup\">\n      <div class=\"search-eyebrow\">Design-Build Planning Tool (Free Study)</div>\n      <h2 class=\"search-title\">Check what fits on your lot</h2>\n      <p class=\"search-lead\">\n        Enter an address in Edmonds and Greater Seattle to look up parcel boundaries, zoning limits, mapped building footprints, national USGS lidar slope, flood and steep slope overlays, and side-by-side current and optimized 2D planning layouts.\n      </p>\n\n      <form id=\"lookup-form\" class=\"search-form\" autocomplete=\"off\">\n        <div class=\"search-input-wrap\">\n          <input\n            id=\"address-input\"\n            class=\"search-input\"\n            type=\"text\"\n            placeholder=\"Street address, city, WA ZIP\"\n            aria-label=\"Property street address\"\n            required\n          >\n        </div>\n        <button id=\"lookup-btn\" type=\"submit\" class=\"btn btn-primary\">Look it up</button>\n      </form>\n    </section>\n\n    <section id=\"loader-panel\" class=\"loader-panel\" aria-live=\"polite\">\n      <div class=\"loader-top\">\n        <div id=\"loader-headline\" class=\"loader-headline\">Starting study...</div>\n        <div id=\"loader-meta\" class=\"loader-meta\">0% complete, 0.0s</div>\n      </div>\n      <div class=\"progress-track\" role=\"progressbar\" aria-valuemin=\"0\" aria-valuemax=\"100\" aria-valuenow=\"0\" id=\"progress-track\">\n        <div id=\"progress-fill\" class=\"progress-fill running\"></div>\n      </div>\n      <div class=\"stages-grid\" id=\"stages-grid\">\n        <div class=\"stage-pill\" data-stage=\"address\">\n          <div class=\"stage-name-row\"><span>Address</span><span class=\"stage-dot\"></span></div>\n          <div class=\"stage-detail\">Waiting</div>\n        </div>\n        <div class=\"stage-pill\" data-stage=\"parcel\">\n          <div class=\"stage-name-row\"><span>Parcel</span><span class=\"stage-dot\"></span></div>\n          <div class=\"stage-detail\">Waiting</div>\n        </div>\n        <div class=\"stage-pill\" data-stage=\"zone\">\n          <div class=\"stage-name-row\"><span>Zone</span><span class=\"stage-dot\"></span></div>\n          <div class=\"stage-detail\">Waiting</div>\n        </div>\n        <div class=\"stage-pill\" data-stage=\"building\">\n          <div class=\"stage-name-row\"><span>Building</span><span class=\"stage-dot\"></span></div>\n          <div class=\"stage-detail\">Waiting</div>\n        </div>\n        <div class=\"stage-pill\" data-stage=\"lidar\">\n          <div class=\"stage-name-row\"><span>Lidar</span><span class=\"stage-dot\"></span></div>\n          <div class=\"stage-detail\">Waiting</div>\n        </div>\n        <div class=\"stage-pill\" data-stage=\"layout\">\n          <div class=\"stage-name-row\"><span>Layout</span><span class=\"stage-dot\"></span></div>\n          <div class=\"stage-detail\">Waiting</div>\n        </div>\n      </div>\n    </section>\n\n    <div id=\"empty-state\" class=\"empty-state\">\n      <h2>Ready to look up a property</h2>\n      <p>\n        Type a street address above. The study reads public parcel, zoning, building outline, FEMA flood and USGS lidar data, and the full report opens right here.\n      </p>\n    </div>\n\n    <div id=\"report-root\" hidden></div>\n  </main><div id=\"toast\" class=\"toast\" role=\"status\" aria-live=\"polite\"></div></div>" };
})();
