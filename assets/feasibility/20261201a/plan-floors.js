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
 *   <script src="plan-floors.js"></script>
 *   <script>
 *     PlanFloors.mount('#floor-sheets', {
 *       footprint: [[0, 0], [58, 0], [58, 28], [0, 28]],        // feet, x east, y north
 *       stories: 1, beds: 3, baths: 2, livingSqFt: 1180,
 *       city: 'Edmonds', state: 'WA', front: 'S',
 *       proposed: { type: 'addition', polygon: [[26, 28], [54, 28], [54, 46], [26, 46]] }
 *     });
 *   </script>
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
