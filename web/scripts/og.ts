/**
 * The picture a link to the site is shown with (Open Graph, 1200 x 630): the mark, the name in its two scripts and the
 * twenty readers' letters on the brand's red, and no text of the Qurʾān. The letters and which reader has which are read
 * off web/landing.html's own symbols and buttons; the name is outlines (og_name.ts). Painted here, so that no build needs
 * a rasteriser or a font: scripts/landing.ts writes it beside the other pictures.
 */
import { MARK, MARK_BOX } from "../src/mark.ts";
import { encodePng } from "./icons.ts";
import { ARABIC, LATIN } from "./og_name.ts";

export const OG_SIZE = { w: 1200, h: 630 } as const;
const RED = [0x7d, 0x11, 0x28], WHITE = [0xff, 0xff, 0xff];

export interface Key { rawi: string; round: boolean; box: number[]; paths: string[] }
/** The twenty buttons of the page, in its order, each with its letter's outlines: fails where one of them or its letter is
 *  not there, or there are not twenty. */
export function keysOf(html: string): Key[] {
  const symbols = new Map([...html.matchAll(/<symbol id="([\w-]+)" viewBox="([^"]+)">(.*?)<\/symbol>/gs)]
    .map((m) => [m[1], { box: m[2].split(" ").map(Number), paths: [...m[3].matchAll(/ d="([^"]+)"/g)].map((p) => p[1]) }]));
  const keys = [...html.matchAll(/<button [^>]*data-rawi="(\w+)"[^>]*><span class="t (sq|rd)"><svg[^>]*><use href="#([\w-]+)"/g)].map((m) => {
    const s = symbols.get(m[3]);
    if (!s?.paths.length) throw new Error(`landing.html: ${m[1]}'s letter #${m[3]} is not a symbol with an outline`);
    return { rawi: m[1], round: m[2] === "rd", ...s };
  });
  if (keys.length !== 20 || new Set(keys.map((k) => k.rawi)).size !== 20) throw new Error(`landing.html: ${keys.length} readers' buttons with a letter, not twenty`);
  return keys;
}

// --- painting ----------------------------------------------------------------------------------------------------------

type Point = [number, number];
/** An SVG path (the absolute commands M L H V Q C A Z) as closed polygons. */
export function polygons(d: string): Point[][] {
  const out: Point[][] = [];
  let ring: Point[] = [], at: Point = [0, 0], start: Point = [0, 0];
  const tokens = d.match(/[A-Za-z]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?/g) ?? [];
  let i = 0, cmd = "";
  const num = () => { const v = Number(tokens[i++]); if (!Number.isFinite(v)) throw new Error(`a path with too few numbers: ${d.slice(0, 40)}`); return v; };
  const to = (p: Point) => { if (!ring.length) ring.push(at); ring.push(p); at = p; };
  const close = () => { if (ring.length > 2) out.push(ring); ring = []; };
  const curve = (f: (t: number) => Point) => { for (let k = 1; k <= 16; k++) to(f(k / 16)); };
  while (i < tokens.length) {
    if (/[A-Za-z]/.test(tokens[i])) cmd = tokens[i++];
    if (cmd === "M") { close(); at = [num(), num()]; start = at; cmd = "L"; }
    else if (cmd === "L") to([num(), num()]);
    else if (cmd === "H") to([num(), at[1]]);
    else if (cmd === "V") to([at[0], num()]);
    else if (cmd === "Z") { close(); at = start; cmd = ""; }
    else if (cmd === "Q") {
      const [a, c, b]: Point[] = [at, [num(), num()], [num(), num()]];
      curve((t) => [0, 1].map((k) => (1 - t) ** 2 * a[k] + 2 * t * (1 - t) * c[k] + t * t * b[k]) as Point);
    } else if (cmd === "C") {
      const [a, c, e, b]: Point[] = [at, [num(), num()], [num(), num()], [num(), num()]];
      curve((t) => [0, 1].map((k) => (1 - t) ** 3 * a[k] + 3 * t * (1 - t) ** 2 * c[k] + 3 * t * t * (1 - t) * e[k] + t ** 3 * b[k]) as Point);
    } else if (cmd === "A") {
      // (circles only, the ones drawn here and in the mark: rx = ry, no rotation)
      const r = num(), ry = num(), turn = num(), large = num(), sweep = num(), b: Point = [num(), num()], a = at;
      if (r !== ry || turn) throw new Error("only a circle's arc is painted here");
      const [mx, my, dx, dy] = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (b[0] - a[0]) / 2, (b[1] - a[1]) / 2], half = Math.hypot(dx, dy);
      const h = Math.sqrt(Math.max(0, r * r - half * half)) / half * (large === sweep ? -1 : 1);
      const cx = mx - h * dy, cy = my + h * dx, a0 = Math.atan2(a[1] - cy, a[0] - cx);
      let turned = Math.atan2(b[1] - cy, b[0] - cx) - a0;
      if (sweep && turned < 0) turned += 2 * Math.PI;
      if (!sweep && turned > 0) turned -= 2 * Math.PI;
      curve((t) => (t === 1 ? b : [cx + Math.max(r, half) * Math.cos(a0 + t * turned), cy + Math.max(r, half) * Math.sin(a0 + t * turned)]));
    } else throw new Error(`a path command that is not painted here: ${cmd || tokens[i]}`);
  }
  close();
  return out;
}

/** An RGB canvas. `fill`: a path set at `scale` and moved by (`x`, `y`), in `colour`, its edges by the part of each pixel
 *  that is inside (four rows a pixel). */
function canvas(w: number, h: number, ground: number[]) {
  const data = new Uint8Array(w * h * 3);
  for (let i = 0; i < w * h; i++) data.set(ground, i * 3);
  const fill = (d: string, scale: number, x: number, y: number, colour: number[], evenodd = false) => {
    const rings = polygons(d).map((r) => r.map(([a, b]) => [x + a * scale, y + b * scale] as Point));
    const edges = rings.flatMap((r) => r.map((p, i) => [p, r[(i + 1) % r.length]] as const)).filter(([a, b]) => a[1] !== b[1]);
    const top = Math.max(0, Math.floor(Math.min(...rings.flat().map((p) => p[1])))), bottom = Math.min(h, Math.ceil(Math.max(...rings.flat().map((p) => p[1]))));
    for (let row = top; row < bottom; row++) {
      const cover = new Float32Array(w);
      for (let s = 0; s < 4; s++) {
        const at = row + (s + 0.5) / 4;
        const cuts = edges.filter(([a, b]) => (a[1] <= at) !== (b[1] <= at))
          .map(([a, b]) => [a[0] + ((at - a[1]) / (b[1] - a[1])) * (b[0] - a[0]), b[1] > a[1] ? 1 : -1] as const).sort((p, q) => p[0] - q[0]);
        let winding = 0;
        for (let k = 0; k + 1 < cuts.length; k++) {
          winding += cuts[k][1];
          if (evenodd ? k % 2 : !winding) continue;
          const [from, till] = [Math.max(0, cuts[k][0]), Math.min(w, cuts[k + 1][0])];
          for (let px = Math.floor(from); px < till; px++) cover[px] += (Math.min(till, px + 1) - Math.max(from, px)) / 4;
        }
      }
      for (let px = 0; px < w; px++) if (cover[px] > 0) {
        const i = (row * w + px) * 3, part = Math.min(1, cover[px]);
        for (let c = 0; c < 3; c++) data[i + c] = Math.round(data[i + c] + (colour[c] - data[i + c]) * part);
      }
    }
  };
  return { data, fill };
}

const round = (x: number, y: number, s: number, r: number) =>
  `M${x + r} ${y}H${x + s - r}A${r} ${r} 0 0 1 ${x + s} ${y + r}V${y + s - r}A${r} ${r} 0 0 1 ${x + s - r} ${y + s}H${x + r}A${r} ${r} 0 0 1 ${x} ${y + s - r}V${y + r}A${r} ${r} 0 0 1 ${x + r} ${y}Z`;

/** The picture's pixels, RGB. */
export function ogPixels(html: string): { width: number; height: number; channels: 3; data: Uint8Array } {
  const keys = keysOf(html);
  const { w, h } = OG_SIZE, c = canvas(w, h, RED);
  // the mark and the name on one baseline, as one block in the middle
  const [x0, y0, x1, y1] = MARK_BOX, mark = 132 / (y1 - y0), name = 170 / 2000, baseline = 236, gap = 40;
  const markW = (x1 - x0) * mark, nameW = (LATIN.box[2] - LATIN.box[0]) * name, left = (w - markW - gap - nameW) / 2;
  c.fill(MARK, mark, left - x0 * mark, baseline - y1 * mark, WHITE, true);
  c.fill(LATIN.d, name, left + markW + gap - LATIN.box[0] * name, baseline, WHITE);
  const arabic = 96 / 1000;
  c.fill(ARABIC.d, arabic, (w - (ARABIC.box[2] - ARABIC.box[0]) * arabic) / 2 - ARABIC.box[0] * arabic, 336, WHITE);
  // the letters, right to left as the page has them: the seven's in squares, the three's round, a pair closer together
  const size = 58, within = 8, between = 22;
  for (const [shape, y] of [[false, 420], [true, 500]] as const) {
    const row = keys.filter((k) => k.round === shape);
    const width = row.length * size + (row.length / 2) * within + (row.length / 2 - 1) * between;
    row.forEach((k, i) => {
      const x = (w + width) / 2 - (i + 1) * size - Math.ceil(i / 2) * within - Math.floor(i / 2) * between;
      const r = shape ? size / 2 : size * 0.26;
      c.fill(round(x, y, size, r), 1, 0, 0, WHITE);
      c.fill(round(x + 2, y + 2, size - 4, r - 2), 1, 0, 0, RED);
      const s = size / k.box[2];
      for (const d of k.paths) c.fill(d, s, x - k.box[0] * s, y - k.box[1] * s, WHITE);
    });
  }
  return { width: w, height: h, channels: 3, data: c.data };
}

export const ogPicture = (html: string): Buffer => encodePng(ogPixels(html));
