/**
 * Shapes for the maddah's second form (form B, a ṭūl; src/madd.ts): 2026-12-04 doubled was the clearest but the ugliest,
 * so a shape of our own; `boat` is the reader's (src/madd_reader.ts), the others are candidates kept for the sheets. Each sits where the font's maddah sits (its glyph's own frame,
 * font units, y up) and reads as "a maddah, more of it".
 *
 * The strokes are drawn as by a broad pen (`penStroke`): a centre line through points (Catmull-Rom), its width at each
 * point the nib's footprint across the stroke's direction, `nib · |sin(direction − angle)|`, never under `min`, tapered
 * to a point at both ends. The nib and its angle are measured from the font's maddah (hb-madina.otf, 330 × 156 units):
 * about 50-55 units thick where it runs level, a hairline where it climbs to its tip, so a 58-unit nib held at 70°;
 * `GEN_PLAIN` draws the ordinary maddah this way, to set beside the font's and see the hand is the same.
 *
 *   crest  one stroke with two waves, a third longer than the maddah
 *   curl   the maddah, its tip turned back in a small hook
 *   tick   the font's own maddah with a short pen stroke over its middle
 *   head   the stroke swelling to a heavy round head at its end, as a qalam stroke ends
 *   tall   the same width, the wave twice as high
 *   double the font's maddah twice, the second above (the reference)
 *
 * Round 3 (2026-12-04, after research into how muṣḥafs and Unicode mark a longer madd; the sources are in the
 * sheet build/print_sheets/madd/round3_candidates.png and the report of that day). Where a print or a font has a
 * second madd sign it keeps the maddah and adds weight or a second line at the same place; none found widens the
 * wave. These are cut from the font's own outline, not from the stroke model: the outline kept whole with a line
 * added (`ribbon`), scaled, or warped. A stroke that is not the maddah's is drawn by `nibStroke`, the broad pen as a
 * sweep of the nib's own edge (50 units at 78°, opened and turned in the foot): it writes the font's maddah to within
 * 8% of its area with the heel smooth inside (`GEN_PLAIN3`), where `penStroke` (round 1) folds the inner edge of the
 * heel into a corner the font does not have and is 25% off. The round-1 shapes are kept as they were drawn.
 *
 *   lined   the maddah and a hairline riding its whole back, the foot included, a narrow white gap between: the
 *           Tunis Qālūn muṣḥaf's sign for its three-alif madd beside the plain maddah for tawassuṭ (U+089E ARABIC
 *           DOUBLED MADDA; unicode.org/L2/L2019/19306-quranic-additions.pdf pp. 17-18)
 *   twin    the maddah and a smaller, lighter maddah nested over its back (the doubled maddah made light: between
 *           "double" and "lined")
 *   wajib   the maddah heavier, its foot drawn down into a long barb (U+089C ARABIC MADDA WAAJIB, the Indonesian
 *           standard muṣḥaf's wājib sign against the plain jāʾiz one; the chart's glyph and Lateef's)
 *   hollow  the maddah larger and drawn in outline (the outlined madda of some Indo-Pak tajwīd muṣḥafs, proposed in
 *           unicode.org/L2/L2026/26125-arabic-indo-pak-mushafs.pdf §2.7; not encoded)
 *   deep    the font's maddah with its head and tip lifted, the dip where it was: the same stroke, a deeper wave
 *           (our own; no print found)
 *   long    the maddah drawn out: the heel and the tip as the font cuts them, the level run half as long again (a
 *           maṭṭah, the drawn line the sign is named for; no print found widens it)
 *   word    the word مد in the font's own letters at the maddah's width (the sign as the word worn down, the
 *           Maghribī ḍabṭ's account of it; the small word under a word in a Turkish print, U+10EFF). The letters are
 *           given by the caller (`font.word`); without them the shape is the plain maddah.
 *
 * Drawn and dropped (round 3): the dāl's upper arm put back on the heel (a fish's tail), a spine on the heel with
 * the mīm's head on the tip (a thorn and a ball), a loop on the tip; a second line raised clear of the back from the
 * heel on (an echo: two signs at phone width), a scaled maddah over the heel half, the maddah scaled 1.2 × 1.6, a
 * full tilde.
 *
 * Round 4 (2026-12-18; the sheets build/print_sheets/madd/round4_angular … round7_bar): a sign of its own, not the
 * maddah with something added, worn down from a letter as the shaddah is from the shīn. Drawn by `penStroke`.
 *
 *   boat    the ṭāʾ of ṭūl with its loop worn to one drawn line, curved up at both ends, its upright still standing
 *           on it (our own; no print found). A small whole ṭāʾ over the line is a stop sign in Indo-Pak prints.
 */

export type Round1Id = "crest" | "curl" | "tick" | "head" | "tall";
export type Round3Id = "lined" | "twin" | "wajib" | "hollow" | "deep" | "long" | "word";
export type Round4Id = "boat";
export type ShapeId = Round1Id | Round3Id | Round4Id;
export const ROUND3: readonly Round3Id[] = ["lined", "twin", "wajib", "hollow", "deep", "long", "word"];
export type Pt = [number, number];
export const PEN = { nib: 58, angle: (70 * Math.PI) / 180, min: 7 } as const;

/** Catmull-Rom through `ps`, `n` samples per span. */
function spline(ps: readonly Pt[], n = 24): Pt[] {
  const out: Pt[] = [];
  for (let i = 0; i + 1 < ps.length; i++) {
    const p0 = ps[Math.max(0, i - 1)], p1 = ps[i], p2 = ps[i + 1], p3 = ps[Math.min(ps.length - 1, i + 2)];
    for (let k = 0; k < n; k++) {
      const t = k / n, t2 = t * t, t3 = t2 * t;
      const f = (a: number, b: number, c: number, d: number) =>
        0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3);
      out.push([f(p0[0], p1[0], p2[0], p3[0]), f(p0[1], p1[1], p2[1], p3[1])]);
    }
  }
  out.push(ps[ps.length - 1]);
  return out;
}

export interface StrokeOpt {
  nib?: number; angle?: number; min?: number;
  /** Width multiplier along the stroke, t in [0, 1]. */
  profile?: (t: number) => number;
  /** Taper the start / the end to a point (default both). */
  taper?: [boolean, boolean];
}

/** The outline of a broad-pen stroke along `pts`: a closed polygon, as an SVG path (font units, y up). */
export function penStroke(pts: readonly Pt[], o: StrokeOpt = {}): { d: string; poly: Pt[] } {
  const nib = o.nib ?? PEN.nib, ang = o.angle ?? PEN.angle, min = o.min ?? PEN.min;
  const [t0, t1] = o.taper ?? [true, true];
  const c = spline(pts);
  // the nib's width at each sample, smoothed along the stroke (the ink spreads: a turn thickens gradually, not in a step)
  const phis = c.map((p, i) => {
    const a = c[Math.max(0, i - 1)], b = c[Math.min(c.length - 1, i + 1)];
    return Math.atan2(b[1] - a[1], b[0] - a[0]);
  });
  const raw = phis.map((phi) => Math.max(min, nib * Math.abs(Math.sin(phi - ang))));
  const K = 6;
  const ws = raw.map((_, i) => {
    let sum = 0, n = 0;
    for (let j = Math.max(0, i - K); j <= Math.min(raw.length - 1, i + K); j++) { sum += raw[j]; n++; }
    return sum / n;
  });
  const L: Pt[] = [], R: Pt[] = [];
  c.forEach((p, i) => {
    const phi = phis[i];
    const t = i / (c.length - 1);
    let w = ws[i] * (o.profile?.(t) ?? 1);
    const e = 0.1;
    if (t0 && t < e) w *= 0.08 + 0.92 * Math.sin((t / e) * Math.PI / 2);
    if (t1 && t > 1 - e) w *= 0.08 + 0.92 * Math.sin(((1 - t) / e) * Math.PI / 2);
    const nx = -Math.sin(phi), ny = Math.cos(phi);
    L.push([p[0] + (nx * w) / 2, p[1] + (ny * w) / 2]);
    R.push([p[0] - (nx * w) / 2, p[1] - (ny * w) / 2]);
  });
  // the outline as triangles between successive samples, each turned counter-clockwise, so the nonzero fill is their union
  // (a tight turn folds a single outline over itself, and a fold drawn against the winding would leave a hole)
  const quads: Pt[][] = [];
  // (triangles, not quads: a quad whose sides cross where the stroke turns sharply is a bow tie, half of it wound back)
  for (let i = 0; i + 1 < L.length; i++) quads.push(ccw([L[i], L[i + 1], R[i]]), ccw([L[i + 1], R[i + 1], R[i]]));
  return { d: quads.map(polyPath).join(""), poly: [...L, ...R.reverse()] };
}

function ccw(p: Pt[]): Pt[] {
  let a = 0;
  for (let i = 0; i < p.length; i++) { const [x0, y0] = p[i], [x1, y1] = p[(i + 1) % p.length]; a += x0 * y1 - x1 * y0; }
  return a < 0 ? [...p].reverse() : p;
}

const r1 = (x: number) => Math.round(x * 10) / 10;
export const polyPath = (poly: readonly Pt[]) => `M${poly.map(([x, y]) => `${r1(x)} ${r1(y)}`).join("L")}Z`;
const discPath = (poly: Pt[]) => polyPath(ccw(poly));

/** A round dot (the qalam's head), as a polygon. */
function disc(cx: number, cy: number, rx: number, ry: number, rot = 0, n = 28): Pt[] {
  return Array.from({ length: n }, (_, k) => {
    const a = (2 * Math.PI * k) / n, x = rx * Math.cos(a), y = ry * Math.sin(a);
    return [cx + x * Math.cos(rot) - y * Math.sin(rot), cy + x * Math.sin(rot) + y * Math.cos(rot)] as Pt;
  });
}


// --- round 3: the font's outline as the material -----------------------------------------------

/** The broad pen as it writes: the nib's edge (a segment `nib` long at `angle`) swept along the centre line; `open`
 *  is how much of the nib is on the paper along the stroke (t in [0, 1] → 0..1: the pen set down and lifted). A
 *  `hair`-wide line runs under it, so a stretch written along the nib's own edge does not vanish. */
export const NIB = { nib: 50, angle: (78 * Math.PI) / 180, hair: 6 } as const;
export interface NibOpt {
  nib?: number; angle?: number; hair?: number;
  /** How much of the nib is on the paper, by the length written (t in [0, 1] → 0..1). */
  open?: (t: number) => number;
  /** The nib turned from `angle`, radians, by the length written (the hand turns it in the foot). */
  turn?: (t: number) => number;
}
export function nibStroke(pts: readonly Pt[], o: NibOpt = {}): { d: string; poly: Pt[] } {
  const nib = o.nib ?? NIB.nib, ang = o.angle ?? NIB.angle, hair = o.hair ?? NIB.hair;
  const c = spline(pts);
  // t by the length written, not by the sample
  const len = [0];
  for (let i = 1; i < c.length; i++) len.push(len[i - 1] + Math.hypot(c[i][0] - c[i - 1][0], c[i][1] - c[i - 1][1]));
  const A: Pt[] = [], B: Pt[] = [], HL: Pt[] = [], HR: Pt[] = [];
  c.forEach((p, i) => {
    const t = len[i] / len[len.length - 1];
    const s = Math.max(0, Math.min(1, o.open?.(t) ?? 1)), th = ang + (o.turn?.(t) ?? 0);
    const hx = (nib / 2) * Math.cos(th) * s, hy = (nib / 2) * Math.sin(th) * s;
    A.push([p[0] + hx, p[1] + hy]);
    B.push([p[0] - hx, p[1] - hy]);
    const a = c[Math.max(0, i - 1)], b = c[Math.min(c.length - 1, i + 1)];
    // (the hairline closed at both ends: its square end would stand out of the nib's own edge)
    const phi = Math.atan2(b[1] - a[1], b[0] - a[0]), w = (hair / 2) * Math.min(1, 0.15 + s, 12 * t, 12 * (1 - t));
    HL.push([p[0] - Math.sin(phi) * w, p[1] + Math.cos(phi) * w]);
    HR.push([p[0] + Math.sin(phi) * w, p[1] - Math.cos(phi) * w]);
  });
  const tris: Pt[][] = [];
  for (let i = 0; i + 1 < c.length; i++) {
    tris.push(ccw([A[i], A[i + 1], B[i]]), ccw([A[i + 1], B[i + 1], B[i]]));
    tris.push(ccw([HL[i], HL[i + 1], HR[i]]), ccw([HL[i + 1], HR[i + 1], HR[i]]));
  }
  return { d: tris.filter(area).map(polyPath).join(""), poly: [...A, ...B, ...HL, ...HR] };
}
const area = (p: Pt[]) => Math.abs((p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[2][0] - p[0][0]) * (p[1][1] - p[0][1])) > 1e-6;

/** A glyph outline (absolute M / L / Q / C / Z) as polygons. */
export function flatten(d: string, n = 16): Pt[][] {
  const out: Pt[][] = [];
  let cur: Pt[] = [], px = 0, py = 0;
  for (const m of d.matchAll(/([MLQCZ])([^MLQCZ]*)/g)) {
    const v = (m[2].match(/-?[\d.]+(?:e-?\d+)?/g) ?? []).map(Number);
    if (m[1] === "M") { if (cur.length) out.push(cur); cur = [[v[0], v[1]]]; [px, py] = [v[0], v[1]]; }
    else if (m[1] === "L") { cur.push([v[0], v[1]]); [px, py] = [v[0], v[1]]; }
    else if (m[1] === "Q" || m[1] === "C") {
      const k = m[1] === "Q" ? 2 : 3;
      for (let t = 1; t <= n; t++) {
        const u = t / n, w = 1 - u;
        const f = (a: number, b: number, c: number, e: number) =>
          k === 2 ? w * w * a + 2 * w * u * b + u * u * c : w * w * w * a + 3 * w * w * u * b + 3 * w * u * u * c + u * u * u * e;
        cur.push([f(px, v[0], v[2], v[4]), f(py, v[1], v[3], v[5])]);
      }
      [px, py] = [v[2 * k - 2], v[2 * k - 1]];
    } else if (cur.length) { out.push(cur); cur = []; }
  }
  if (cur.length) out.push(cur);
  return out;
}

/** The ink of a one-stroke outline on the vertical at x: its lowest and highest y (null off the stroke). */
export function spanAt(polys: readonly (readonly Pt[])[], x: number): [number, number] | null {
  let lo = Infinity, hi = -Infinity;
  for (const p of polys) for (let i = 0; i < p.length; i++) {
    const [x0, y0] = p[i], [x1, y1] = p[(i + 1) % p.length];
    if ((x0 <= x) === (x1 <= x)) continue;
    const y = y0 + ((x - x0) / (x1 - x0)) * (y1 - y0);
    lo = Math.min(lo, y); hi = Math.max(hi, y);
  }
  return hi >= lo ? [lo, hi] : null;
}

const scaled = (polys: readonly (readonly Pt[])[], sx: number, sy: number, tx = 0, ty = 0): Pt[][] =>
  polys.map((p) => p.map(([x, y]) => [x * sx + tx, y * sy + ty] as Pt));
const smooth = (t: number) => { const u = Math.max(0, Math.min(1, t)); return u * u * (3 - 2 * u); };

// the ordinary maddah by the nib (to set beside the font's): the foot written upward as the nib opens and turns to
// its angle, the heel, the level dip, the climb, the nib lifted whole at the tip
const PLAIN3: Pt[] = [[5, 4], [14, 30], [26, 58], [40, 79], [62, 75], [89, 63], [134, 55.5], [215, 68], [265, 89.5], [298, 112.5], [324.5, 136]];
const FOOT3 = 0.235;  // the foot's share of the length written
export const GEN_PLAIN3 = nibStroke(PLAIN3, {
  open: (t) => (0.03 + 0.97 * smooth(t / FOOT3) ** 0.8) * (1 - 0.3 * smooth((t - 0.8) / 0.2)),
  turn: (t) => ((30 * Math.PI) / 180) * (1 - smooth(t / (FOOT3 * 1.1))),
}).d;

// the ordinary maddah's centre line, read off the font's outline: a hairline foot rising from the lower left, a
// level dip, then the wave climbing to the tip at the upper right
const PLAIN: Pt[] = [[4, 2], [22, 56], [44, 86], [92, 70], [140, 56], [210, 64], [272, 90], [328, 153]];
export const GEN_PLAIN = penStroke(PLAIN).d;

function boxOf(polys: readonly (readonly Pt[])[]): [number, number, number, number] {
  const xs = polys.flat().map((p) => p[0]), ys = polys.flat().map((p) => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

/** boat over a dagger alif: 9 units clear as the maddah sits (the start of sūrah 4, Warsh p. 77), raised by this. */
export const BOAT_LIFT = 30;

export interface Shape {
  d: string; box: [number, number, number, number];
  /** The shape's x set on the font maddah's ink centre (default its own box's centre): a shape that keeps the font's
   *  maddah whole and adds to it says where the maddah is, so the maddah stays where the font put it. */
  cx?: number;
  /** Font units the shape is raised where its letter also carries a dagger alif (U+0670) under it (not before ؤ): a shape with an
   *  upright of its own, which would stand on the small alif and read as one mark with it. */
  overDagger?: number;
}

/** The font's maddah: its outline path and ink box; `word`: the glyphs of the word مد as the font shapes it, each
 *  an outline and its place (font units), for the `word` shape. */
export interface FontMaddah { d: string; box: [number, number, number, number]; word?: { d: string; x: number; y: number }[] }

/** The candidates; `font` is the font's maddah (`tick` draws on it). */
export function maddShapes(font: FontMaddah): Record<ShapeId, Shape> {
  const one = (s: { d: string; poly: Pt[] }, ...more: Pt[][]): Shape =>
    ({ d: s.d + more.map(discPath).join(""), box: boxOf([s.poly, ...more]) });
  // crest: two waves, the second crest a little higher, ending at the tip as the maddah does
  const crest = penStroke([[4, 2], [22, 56], [44, 86], [92, 66], [150, 60], [200, 98], [260, 66], [320, 70], [380, 100], [432, 168]]);
  // curl: the maddah, its tip turned back over itself in a small hook
  const curl = penStroke([...PLAIN.slice(0, -1), [326, 140], [356, 200], [348, 246], [314, 254], [292, 232]], { min: 7, nib: 46 });
  // tick: the font's own maddah and a short stroke over its middle (the pen turned, so it keeps some weight)
  const tickS = penStroke([[150, 140], [168, 186], [190, 232]], { min: 24, taper: [true, true] });
  const tick: Shape = { d: font.d + tickS.d, box: boxOf([[[font.box[0], font.box[1]], [font.box[2], font.box[3]]], tickS.poly]) };
  // head: the stroke runs level from the foot and swells to a heavy round head at its end
  const headS = penStroke([[4, 2], [22, 56], [44, 86], [92, 70], [140, 58], [214, 70], [272, 96]], { profile: (t) => 1 + 0.5 * t * t, taper: [true, false] });
  const head = one(headS, disc(294, 108, 44, 36, 0.45));
  // tall: the maddah's width, its wave twice as high
  const tall = penStroke([[4, 2], [24, 80], [48, 124], [96, 106], [140, 92], [210, 112], [272, 160], [326, 270]]);
  // boat: the line (the maddah's nib, kept at least 26 thick where it turns up at the ends) and the upright (the nib turned flat, so the upright
  // has weight; set down to a point at its top, whole where it meets the line)
  const keel = penStroke([[20, 116], [58, 68], [150, 42], [244, 54], [306, 116]], { nib: 58, min: 26 });
  const stem = penStroke([[112, 205], [118, 155], [125, 104], [130, 54]], { nib: 36, angle: (20 * Math.PI) / 180, taper: [true, false] });
  const boat: Shape = { d: keel.d + stem.d, box: boxOf([keel.poly, stem.poly]), overDagger: BOAT_LIFT };
  return { crest: one(crest), curl: one(curl), tick, head, tall: one(tall), ...round3(font), boat };
}

/** Points `step` apart along a polyline, by length (its last point kept). */
function resample(pts: readonly Pt[], step: number): Pt[] {
  const out: Pt[] = [pts[0]];
  let left = step;
  for (let i = 1; i < pts.length; i++) {
    const [x0, y0] = pts[i - 1], [x1, y1] = pts[i], l = Math.hypot(x1 - x0, y1 - y0);
    let s = left;
    for (; s <= l; s += step) out.push([x0 + ((x1 - x0) * s) / l, y0 + ((y1 - y0) * s) / l]);
    left = s - l;
  }
  const z = pts[pts.length - 1], q = out[out.length - 1];
  if (Math.hypot(z[0] - q[0], z[1] - q[1]) > step / 3) out.push(z); else out[out.length - 1] = z;
  return out;
}

/** The unit normal to the left of the direction of travel at each point (the tangent over `k` points each way). */
function normals(p: readonly Pt[], k: number, closed = false): Pt[] {
  const n = p.length, at = (i: number) => p[closed ? ((i % n) + n) % n : Math.max(0, Math.min(n - 1, i))];
  return p.map((_, i) => {
    const a = at(i - k), b = at(i + k), dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1;
    return [-dy / l, dx / l] as Pt;
  });
}

/** A moving average over `k` points each way (the ends kept). */
function smoothLine(p: readonly Pt[], k: number): Pt[] {
  return p.map((q, i) => {
    if (i === 0 || i === p.length - 1) return q;
    const j0 = Math.max(0, i - k), j1 = Math.min(p.length - 1, i + k);
    let x = 0, y = 0;
    for (let j = j0; j <= j1; j++) { x += p[j][0]; y += p[j][1]; }
    return [x / (j1 - j0 + 1), y / (j1 - j0 + 1)] as Pt;
  });
}

/** A band `w(t)` wide centred on the polyline `pts` (t by length; `closed`: round a closed contour), as triangles
 *  turned counter-clockwise (their nonzero union is the band, however tightly it turns). */
export function ribbon(pts: readonly Pt[], w: (t: number) => number, closed = false): { d: string; poly: Pt[] } {
  const p = closed ? [...pts, pts[0]] : [...pts];
  const len = [0];
  for (let i = 1; i < p.length; i++) len.push(len[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
  const N = normals(p, 2, closed);
  const L: Pt[] = [], R: Pt[] = [];
  p.forEach((q, i) => {
    const h = w(len[i] / len[len.length - 1]) / 2;
    L.push([q[0] + N[i][0] * h, q[1] + N[i][1] * h]);
    R.push([q[0] - N[i][0] * h, q[1] - N[i][1] * h]);
  });
  const tris: Pt[][] = [];
  for (let i = 0; i + 1 < p.length; i++) tris.push(ccw([L[i], L[i + 1], R[i]]), ccw([L[i + 1], R[i + 1], R[i]]));
  return { d: tris.filter(area).map(polyPath).join(""), poly: [...L, ...R] };
}

/** Round 3's measures (font units), each shape's own; see the head of the file. */
export const R3 = {
  /** lined: the gap between the back and the hairline, its width, where it starts (the foot's height) and how far
   *  short of the tip it stops (along the back). */
  lined: { gap: 24, w: 20, from: 44, short: 24 },
  /** twin: the upper maddah's scale (x, y), the gap over the back at the closest, its shift to the left. */
  twin: { sx: 0.8, sy: 0.62, gap: 26, dx: 18 },
  /** wajib: the maddah scaled (x, y: the stroke heavier), its foot drawn down and out into a barb. */
  wajib: { sx: 1.12, sy: 1.45, down: 38, out: 12 },
  /** hollow: the outline's scale (x, y) and its line's width. */
  hollow: { sx: 1.15, sy: 1.5, w: 21 },
  /** deep: the head lifted, the tip lifted, the width. */
  deep: { head: 34, tip: 80, sx: 1.12 },
  /** long: the level run between the heel (x < a) and the tip (x > b) drawn out `k` times, eased over `m`. */
  long: { a: 78, b: 250, k: 1.5, m: 34 },
} as const;

/** Round 3: each cut from the font's own maddah (see the head of the file). */
function round3(font: FontMaddah): Record<Round3Id, Shape> {
  // (every piece counter-clockwise: pieces that overlap are then one ink under the nonzero fill)
  const F0 = flatten(font.d, 24), F = F0.map(ccw);
  const [fx0, , fx1] = font.box;
  const made = (...polys: Pt[][]): Shape => ({ d: polys.map(discPath).join(""), box: boxOf(polys) });
  const withFont = (...polys: Pt[][]): Shape => made(...F, ...polys);
  const keep = (s: Shape): Shape => ({ ...s, cx: (fx0 + fx1) / 2 });
  const withStroke = (s: { d: string; poly: Pt[] }): Shape => keep({ d: F.map(discPath).join("") + s.d, box: boxOf([...F, s.poly]) });

  // lined: the outline from the foot's lowest point up its outer edge, over the head and along the back to the tip
  // (the font's own order), moved out along its normal by the gap and half the line, and drawn as a hairline
  const LN = R3.lined;
  const C = F0[0], tip = C.reduce((b, q, i) => (q[0] > C[b][0] ? i : b), 0);
  const back = resample(C.slice(0, tip + 1), 3), nb = normals(back, 3);
  const k0 = back.findIndex((q) => q[1] >= LN.from);
  const lineC = resample(smoothLine(back.map((q, i) => [q[0] + nb[i][0] * (LN.gap + LN.w / 2), q[1] + nb[i][1] * (LN.gap + LN.w / 2)] as Pt)
    .slice(k0, back.length - Math.round(LN.short / 3)), 4), 4);
  // (set down to a point at the foot, full over the head and the back, drawn off to a point short of the tip)
  const lined = withStroke(ribbon(lineC, (t) => LN.w * Math.min(smooth(t / 0.16) ** 0.7, smooth((1 - t) / 0.3) ** 0.6)));

  // twin: a smaller, lighter copy of the maddah over its back, as close as `gap` at the closest
  const TW = R3.twin, cx = (fx0 + fx1) / 2;
  const up0 = scaled(F, TW.sx, TW.sy, cx * (1 - TW.sx) + TW.dx, 0);
  let lift = -Infinity;
  for (let x = fx0; x <= fx1; x += 2) {
    const lo = spanAt(F, x), hi = spanAt(up0, x);
    if (lo && hi) lift = Math.max(lift, lo[1] - hi[0]);
  }
  const twin = keep(withFont(...scaled(up0, 1, 1, 0, lift + TW.gap)));

  // wajib: the font's maddah heavier (scaled, the stroke thicker by `sy`) and its foot drawn down and out into a barb,
  // the pull fading up the foot and toward the heel so the inner corner keeps its curve
  const WJ = R3.wajib;
  const wajib = keep(made(...scaled(flatten(font.d, 48), WJ.sx, WJ.sy, cx * (1 - WJ.sx), 0).map((p) => ccw(p.map(([x, y]) => {
    const f = smooth((70 - y) / 70) * (1 - smooth((x - 10) / 50));
    return [x - WJ.out * f, y - WJ.down * f] as Pt;
  })))));

  // hollow: the maddah larger, its outline drawn as a line (the thin foot and tip fill)
  const HL = R3.hollow;
  const big = resample(smoothLine(resample(scaled([C], HL.sx, HL.sy, cx * (1 - HL.sx), 0)[0], 3), 2), 3);
  const hr = ribbon(big, () => HL.w, true);
  const hollow: Shape = { d: hr.d, box: boxOf([hr.poly]) };

  // deep: the outline warped upward, the head by `head`, the tip by `tip` (eased in, so the climb keeps the font's
  // curve), the dip left where it is (over the letter)
  const DP = R3.deep;
  const deep = made(...flatten(font.d, 48).map(ccw).map((p) => p.map(([x, y]) =>
    [cx + (x - cx) * DP.sx, y + DP.head * Math.exp(-(((x - 45) / 50) ** 2)) + DP.tip * Math.max(0, Math.min(1, (x - 120) / 210)) ** 2] as Pt)));

  // long: the level run drawn out, the stretch eased in and out so the back keeps one curve
  const L = R3.long;
  const lmap: number[] = [0];
  for (let x = 1; x <= Math.ceil(fx1) + 1; x++) {
    const w = smooth((x - L.a + L.m) / (2 * L.m)) * (1 - smooth((x - L.b + L.m) / (2 * L.m)));
    lmap.push(lmap[x - 1] + 1 + (L.k - 1) * w);
  }
  const lx = (x: number) => { const i = Math.max(0, Math.min(lmap.length - 2, Math.floor(x))); return lmap[i] + (x - i) * (lmap[i + 1] - lmap[i]); };
  const long = made(...flatten(font.d, 64).map(ccw).map((p) => p.map(([x, y]) => [lx(x), y] as Pt)));

  // word: the word مد itself in the font's own letters (the mīm and the final dāl as the font joins them), at the
  // maddah's width, standing where the maddah stands
  const W = font.word ?? [];
  const wPolys = W.flatMap((g) => flatten(g.d, 12).map((p) => p.map(([x, y]) => [x + g.x, y + g.y] as Pt)));
  const [wx0, wy0, wx1] = wPolys.length ? boxOf(wPolys) : [0, 0, 1, 1];
  const wk = (fx1 - fx0) / (wx1 - wx0);
  // (the letters keep the font's own winding: a counter stays open, the join of the two is one ink)
  const wScaled = scaled(wPolys, wk, wk, fx0 - wx0 * wk, -wy0 * wk);
  const word: Shape = wPolys.length ? { d: wScaled.map(polyPath).join(""), box: boxOf(wScaled) } : withFont();
  return { lined, twin, wajib, hollow, deep, long, word };
}
