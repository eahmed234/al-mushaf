/**
 * The sign of a ṭūl, the maddah's second form (src/madd.ts): the font's own maddah, climbing a little more to its tip,
 * with an upright standing on its level run. The slanted base keeps it apart from the small high yāʾ (U+06E7) of the text,
 * the upright from the maddah. It sits where the font's maddah sits (its glyph's own frame, font units, y up).
 *
 * The upright is drawn as by a broad pen (`penStroke`): a centre line through points (Catmull-Rom), its width at each
 * point the nib's footprint across the stroke's direction, `nib · |sin(direction − angle)|`, never under `min`, tapered
 * to a point at its top. The nib and its angle are measured from the font's maddah (hb-madina.otf, 330 × 156 units).
 */

export type Pt = [number, number];
const PEN = { nib: 58, angle: (70 * Math.PI) / 180, min: 7 } as const;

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

interface StrokeOpt {
  nib?: number; angle?: number; min?: number;
  /** Width multiplier along the stroke, t in [0, 1]. */
  profile?: (t: number) => number;
  /** Taper the start / the end to a point (default both). */
  taper?: [boolean, boolean];
}

/** The outline of a broad-pen stroke along `pts`: a closed polygon, as an SVG path (font units, y up). */
function penStroke(pts: readonly Pt[], o: StrokeOpt = {}): { d: string; poly: Pt[] } {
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

/** A glyph outline (absolute M / L / Q / C / Z) as polygons. */
function flatten(d: string, n = 16): Pt[][] {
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

function boxOf(polys: readonly (readonly Pt[])[]): [number, number, number, number] {
  const xs = polys.flat().map((p) => p[0]), ys = polys.flat().map((p) => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

/** mast: the maddah's width × `sx`, raised `climb` units per unit to the right; the upright's foot at `x`, its height, its
 *  nib; `lift`: raised over a dagger alif; `mim`: moved left and up on the ṣilah of the plural mīm, where the font's own
 *  maddah meets the mīm's ḍammah. A steeper climb, a wider maddah or a higher lift brings its tip or its foot against the
 *  marks beside it over Warsh's pages (scripts/madd_collisions.ts). */
export const MAST = { sx: 0.86, climb: 0.08, x: 200, height: 140, nib: 34, lift: 16, mim: [50, 50] } as const;

export interface Shape {
  d: string; box: [number, number, number, number];
  /** The shape's x set on the font maddah's ink centre, so the maddah stays where the font put it. */
  cx: number;
  /** Font units the shape is raised where its letter also carries a dagger alif (U+0670) under it (not before ؤ): the
   *  upright would otherwise stand on the small alif and read as one mark with it. */
  overDagger: number;
  /** Font units the shape is moved left and up where it stands on the small wāw after a mīm with ḍammah (the ṣilah). */
  overMim: readonly [number, number];
}

/** The font's maddah: its outline path and ink box. */
export interface FontMaddah { d: string; box: [number, number, number, number] }

/** The sign: the font's maddah climbing to its tip, and an upright (leaning as an alif does) on its level run. */
export function maddShape(font: FontMaddah): Shape {
  const MS = MAST, mx = (font.box[0] + font.box[2]) / 2, foot = 58 + MS.climb * (MS.x - 40);
  const wave = flatten(font.d, 24).map(ccw).map((p) => p.map(([x, y]) => [mx + (x - mx) * MS.sx, y + MS.climb * (x - 40)] as Pt));
  const up = penStroke([[MS.x - 20, foot + MS.height], [MS.x - 12, foot + MS.height * 0.66], [MS.x - 5, foot + MS.height * 0.33], [MS.x, foot]],
    { nib: MS.nib, angle: (20 * Math.PI) / 180, taper: [true, false] });
  return { d: wave.map(polyPath).join("") + up.d, box: boxOf([...wave, up.poly]), cx: mx, overDagger: MS.lift, overMim: MS.mim };
}
