/**
 * Writes src/margin_words.ts: the outlines of the quarters' words of the margin (src/juzquarters.ts) in Amiri Bold, the bold
 * of the plain naskh of the sūrah names (tokens.css `--poem`), drawn out as the 13-line print draws them (`KASHIDA`,
 * `SHALLOW`). The page is drawn from outlines, so it needs no second font.
 *
 * The font is read from Amiri-Bold.ttf of the Amiri 1.002 release (SIL Open Font License 1.1), which is not in this
 * repository (src/fonts/amiri.woff2 is the regular alone): give its path, or have it where a user's fonts are. Another file
 * is refused by its sha256. test/juzquarters.test.ts holds the outlines to it where it is there.
 *
 *   node scripts/margin_words.ts [path/to/Amiri-Bold.ttf]
 */
import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { PARTS } from "../src/juzquarters.ts";
import { Shaper } from "../src/shape.ts";
import { REPO } from "./node.ts";

export const AMIRI_BOLD = {
  path: join(homedir(), ".local/share/fonts/arabic-ofl/amiri/Amiri-Bold.ttf"),
  sha256: "cfccb794268e7d573d857e6d6a67f89cf8a053e8ffd85dfa0c8ec1bb36fc4827",
};

type Command = { type: string; values: number[] };

/** How long every word is drawn, font units from its outline's first point to its last: about a line of the page (layout/margin_marks.ts
 *  `QUARTER`), as the 13-line print draws each of them (pp. 10, 16, 22, 50, 91). */
export const WORD_LENGTH = 2400;
/** Where each word is drawn out to that length, as the print draws it, in the joining stroke of the shaped word: the glyph
 *  (from the left), the place across it (font units from the word's left) and its part of the length added. الربع between bāʾ
 *  and ʿayn and, less, between lām and rāʾ (pp. 10, 35, 91, 120); النصف in the body of its last fāʾ (pp. 208, 295);
 *  الثلٰثة between its second thāʾ and tāʾ marbūṭah (pp. 50, 78). */
export const KASHIDA: Readonly<Record<string, readonly { glyph: number; at: number; part: number }[]>> = {
  rub: [{ glyph: 1, at: 530, part: 0.6 }, { glyph: 3, at: 1070, part: 0.4 }],
  nisf: [{ glyph: 0, at: 400, part: 1 }],
  thalatha: [{ glyph: 1, at: 400, part: 1 }],
};
/** A tail drawn shallower, so that the word is no thicker than it need be in the margin: the glyph (from the left), and the
 *  stretch of heights, font units, that is brought to `part` of itself, gently in and out of it; all below it moves up with
 *  its foot, its strokes as heavy as before. الربع's last ʿayn hangs far under the line in Amiri, the print's hardly
 *  (pp. 10, 91). */
export const SHALLOW: Readonly<Record<string, { glyph: number; top: number; foot: number; part: number }>> = {
  rub: { glyph: 0, top: 0, foot: -480, part: 0.45 },
};
/** A height as `SHALLOW` has it. */
const shallow = (y: number, t: { top: number; foot: number; part: number }) => {
  const u = Math.max(0, Math.min(1, (t.top - y) / (t.top - t.foot)));
  return y + (t.top - t.foot) * (1 - t.part) * u * u * (3 - 2 * u);
};
/** How far the drawn-out stroke dips at its middle, font units: its lower edge and, less, its upper one, so that it is a
 *  little heavier there, as a pen's is. */
const SAG = { low: 24, high: 12 };

interface Segment { pts: [number, number][] }   // 2 points a line, 3 a quadratic
const at = (s: Segment, t: number): [number, number] => {
  let p = s.pts;
  while (p.length > 1) p = p.slice(1).map(([x, y], i): [number, number] => [p[i][0] + (x - p[i][0]) * t, p[i][1] + (y - p[i][1]) * t]);
  return p[0];
};
/** A segment cut in two at `t`. */
function split(s: Segment, t: number): [Segment, Segment] {
  const l: [number, number][] = [], r: [number, number][] = [];
  let p = s.pts;
  for (;;) {
    l.push(p[0]); r.unshift(p[p.length - 1]);
    if (p.length === 1) return [{ pts: l }, { pts: r }];
    p = p.slice(1).map(([x, y], i): [number, number] => [p[i][0] + (x - p[i][0]) * t, p[i][1] + (y - p[i][1]) * t]);
  }
}
/** Where a segment crosses x = c. */
function roots(s: Segment, c: number): number[] {
  const x = s.pts.map((p) => p[0]);
  const [a, b, d] = x.length === 2 ? [0, x[1] - x[0], x[0] - c] : [x[0] - 2 * x[1] + x[2], 2 * (x[1] - x[0]), x[0] - c];
  const all = Math.abs(a) < 1e-9 ? [-d / b] : [-1, 1].map((k) => (-b + k * Math.sqrt(b * b - 4 * a * d)) / (2 * a));
  return all.filter((t) => t > 1e-6 && t <= 1 - 1e-6).sort((p, q) => p - q);
}
function contoursOf(cmds: readonly Command[]): Segment[][] {
  const out: Segment[][] = [];
  let here: [number, number] = [0, 0], first: [number, number] = [0, 0], c: Segment[] = [];
  for (const { type, values: v } of cmds) {
    if (type === "M") { here = first = [v[0], v[1]]; out.push((c = [])); }
    else if (type === "L") { c.push({ pts: [here, [v[0], v[1]]] }); here = [v[0], v[1]]; }
    else if (type === "Q") { c.push({ pts: [here, [v[0], v[1]], [v[2], v[3]]] }); here = [v[2], v[3]]; }
    else if (type === "Z") { if (here[0] !== first[0] || here[1] !== first[1]) c.push({ pts: [here, first] }); here = first; }
    else throw new Error(`a ${type} in a TrueType outline`);
  }
  return out;
}
const boxOf = (c: readonly Segment[]) => {
  const p = c.flatMap((s) => s.pts), x = p.map((q) => q[0]), y = p.map((q) => q[1]);
  return { x0: Math.min(...x), x1: Math.max(...x), y0: Math.min(...y), y1: Math.max(...y) };
};
const round = (p: readonly number[]) => p.map((n) => Math.round(n)).join(" ");

/** A glyph's outline with its joining stroke, the largest contour, drawn out by `w` at x = `c`: what is right of `c` moves
 *  `w` on, and the two cut ends are joined by curves that leave each as the stroke does and dip at the middle. Its other
 *  contours, the dots, move whole with their middles. Throws unless the stroke crosses `c` just twice (its two edges). */
export function drawnOut(cmds: readonly Command[], c: number, w: number): string {
  const all = contoursOf(cmds), boxes = all.map(boxOf), area = boxes.map((b) => (b.x1 - b.x0) * (b.y1 - b.y0));
  const stroke = area.indexOf(Math.max(...area));
  return all.map((contour, i) => {
    const whole = i === stroke ? null : (boxes[i].x0 + boxes[i].x1) / 2 > c ? w : 0;
    const pieces = i !== stroke ? contour : contour.flatMap((s) => {
      const out: Segment[] = [];
      let rest = s, done = 0;
      for (const t of roots(s, c)) {
        const [l, r] = split(rest, (t - done) / (1 - done));
        out.push(l); rest = r; done = t;
      }
      return [...out, rest];
    });
    const side = pieces.map((s) => whole ?? (at(s, 0.5)[0] > c ? w : 0));
    const moved = pieces.map((s, k): Segment => ({ pts: s.pts.map(([x, y]) => [x + side[k], y]) }));
    const cuts = moved.map((s, k) => [k, (k + 1) % moved.length]).filter(([k, n]) => side[k] !== side[n]);
    if (i === stroke && cuts.length !== 2) throw new Error(`the stroke crosses x = ${c} ${cuts.length} times, not twice`);
    const heights = cuts.map(([k]) => at(pieces[k], 1)[1]);
    let d = `M${round(moved[0].pts[0])}`;
    moved.forEach((s, k) => {
      d += s.pts.length === 2 ? `L${round(s.pts[1])}` : `Q${round([...s.pts[1], ...s.pts[2]])}`;
      const n = (k + 1) % moved.length;
      if (i !== stroke || side[k] === side[n]) return;
      // the bridge, from the end of this piece to the start of the next, along the stroke's own slope at the cut
      const from = s.pts[s.pts.length - 1], to = moved[n].pts[0], on = Math.sign(to[0] - from[0]);
      const [ax, ay] = s.pts[s.pts.length - 2], slope = Math.max(-0.3, Math.min(0.3, (from[1] - ay) / (from[0] - ax || 1)));
      // (a short stretch dips less: a full dip over a few units would be a bump)
      const sag = (from[1] === Math.min(...heights) ? SAG.low : SAG.high) * Math.min(1, (w / 600) ** 2), mid = [(from[0] + to[0]) / 2, from[1] - sag], h = on * w / 6;
      d += `C${round([from[0] + h, from[1] + h * slope, mid[0] - h, mid[1], ...mid])}`;
      d += `C${round([mid[0] + h, mid[1], to[0] - h, to[1] - h * slope, ...to])}`;
    });
    return d + "Z";
  }).join("");
}

/** The words the margin writes (a juzʾ's own is not written there), as the data has them, each with its outline in the font
 *  at `path` (path data, font units): as the font shapes it, drawn out to `WORD_LENGTH` (`KASHIDA`), a deep tail drawn
 *  shallower (`SHALLOW`), and الثلٰثة without its
 *  dagger alif, which Amiri sets high over the lām (the word itself, and the running head, keep it). */
export async function marginOutlines(path: string): Promise<Record<string, string>> {
  const bytes = readFileSync(path), sha = createHash("sha256").update(bytes).digest("hex");
  if (sha !== AMIRI_BOLD.sha256) throw new Error(`${path} is not Amiri Bold 1.002 (sha256 ${sha})`);
  const font = await Shaper.load(bytes, { file: "Amiri-Bold.ttf", map: {} });
  if (font.upem !== 1000) throw new Error(`Amiri has ${font.upem} units to the em, not 1000`);
  const { words } = JSON.parse(readFileSync(join(REPO, "data/layout/juz_quarters_indopak13.json"), "utf8")) as { words: Record<string, string> };
  return Object.fromEntries(PARTS.slice(1).map((part) => {
    let x = 0;
    const glyphs = font.shapeWord(words[part].replace("\u0670", "")).glyphs.map((g, n) => {
      const t = SHALLOW[part]?.glyph === n ? SHALLOW[part] : null;
      const cmds = font.glyphCommands(g.g).map((c): Command => ({ type: c.type, values: c.values.map((v, i) => (i % 2 ? (t ? shallow(v + g.dy, t) : v + g.dy) : v + x + g.dx)) }));
      x += g.ax;
      return cmds;
    });
    const xs = glyphs.flat().flatMap((c) => c.values.filter((_, i) => i % 2 === 0));
    const more = WORD_LENGTH - (Math.max(...xs) - Math.min(...xs));
    if (more <= 0) throw new Error(`${words[part]} is longer than ${WORD_LENGTH} units before it is drawn out`);
    let moved = 0;
    const d = glyphs.map((cmds, i) => {
      const k = KASHIDA[part].find((q) => q.glyph === i), w = k ? Math.round(more * k.part) : 0;
      const on = cmds.map((c) => ({ type: c.type, values: c.values.map((v, j) => (j % 2 ? v : v + moved)) }));
      const out = k ? drawnOut(on, k.at + moved, w) : on.map((c) => c.type + round(c.values)).join("");
      moved += w;
      return out;
    }).join("");
    return [words[part], d];
  }));
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const path = process.argv[2] ?? AMIRI_BOLD.path;
  if (!existsSync(path)) throw new Error(`no ${path}: Amiri-Bold.ttf of the Amiri 1.002 release`);
  const shapes = Object.entries(await marginOutlines(path)).map(([word, d]) => `  ${JSON.stringify(word)}: ${JSON.stringify(d)},`);
  const text = `/**
 * The quarters' words of the margin (src/juzquarters.ts) in Amiri Bold, a plain naskh: their outlines (font units, 1000 to
 * the em, y up), each drawn out to one length and one tail made shallower. A part of the font under its own licence, the SIL Open Font License 1.1 (amiri.woff2.LICENSE.txt on the
 * site: the family's). Written by scripts/margin_words.ts from Amiri-Bold.ttf of Amiri 1.002, sha256
 * ${AMIRI_BOLD.sha256}, not by hand.
 */
export const MARGIN_WORDS: Readonly<Record<string, string>> = {
${shapes.join("\n")}
};
`;
  writeFileSync(join(REPO, "web/src/margin_words.ts"), text);
  console.log(`web/src/margin_words.ts: ${text.length} bytes`);
}
