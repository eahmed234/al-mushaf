/**
 * The pictures of the landing page (web/landing.html), drawn from the published readings (web/public/, `npm run assets`) by
 * the renderer the reader uses (drawn.ts), into web/public/landing/ (not in git), with pictures.json saying which picture is which:
 *
 *   node scripts/landing.ts
 *
 * - al-Fātiḥah for the twenty ruwāt, at their default choices; drawings that come out the same are one file, so which
 *   ruwāt share a page is computed here and written nowhere by hand;
 * - two lines of Warsh's page 3 (the badal's and the alif from yāʾ's) for each pair of badal and imālah that the page
 *   offers. The pairs go through src/settle.ts and src/pack.ts: one the data refuses fails this script, and so does a pair
 *   the page calls "not read" that the data takes;
 * - why each pair the page calls "not read" is not, as the app's panel says it of a dimmed way (`reasons`);
 * - one line of page 3 as Warsh and as Ḥafṣ read it, the words they read differently shaded as the app's Compare shades them;
 * - each word marked in the three lines of page 3 round 2:9 that Warsh and Ḥafṣ read otherwise, alone and pressed in those
 *   lines, with the verse that rules it (as the app finds it, src/shawahid.ts);
 * - a page of each layout as its print has it: the 15 lines in the Madinah script, the 13 and the 16 in the IndoPak one, each
 *   with the pause signs of its print;
 * - the picture a link to the site is shown with (og.ts).
 *
 * Each picture of a page or a word is drawn a second time for the black-and-white page colour, by the style the reader uses
 * there (src/mono.ts: black ink, a line under each letter that is coloured on paper), its frames as that page's
 * (theme.ts `PAGE_MARKS.mono`). `bw` names it by the day picture's `src`; src/landing.ts changes one for the other. It is cut
 * where the day picture is, and wider only if a line under a letter goes past that.
 *
 * With the pictures of al-Fātiḥah and of the two lines go their words' boxes, in shares of the picture, and a short hash of
 * what each word reads: the page marks the words that a press has changed (src/landing.ts).
 *
 * A picture is cropped round its ink, never inside it, and named by a hash of its content (scripts/landing_html.ts puts
 * the names into the HTML). Nothing here decides a reading.
 */
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { choiceOn } from "../src/dress.ts";
import type { WordShare } from "../src/landing.ts";
import type { Script } from "../src/edition.ts";
import { LINE_PITCH } from "../src/justify.ts";
import { verseOf, type DrawGlyph, type DrawList, type PageView, type WordBox } from "../src/layout.ts";
import type { WordItem } from "../src/layout/types.ts";
import { resolve } from "../src/pack.ts";
import { toSVG } from "../src/paint.ts";
import { catalogueOf, drawn, packOf, PUB, SHAPERS, site, STYLE, type Rawi } from "./drawn.ts";
import { publishedFile, publishedIndex } from "./node.ts";
import { OG_SIZE, ogPicture } from "./og.ts";
import type { SlimCatalogue } from "../src/publish.ts";
import { monoStyle } from "../src/mono.ts";
import { offer, settle } from "../src/settle.ts";
import { compareReadings } from "../src/compare.ts";
import { saidCites, t, term, useLang } from "../src/i18n.ts";
import { citeLine } from "../src/options.ts";
import type { Lang } from "../src/lang.ts";
import { farshShahid, shahidOf, type Shahid, type Shawahid } from "../src/shawahid.ts";
import type { Shaper } from "../src/shape.ts";
import type { Style } from "../src/style.ts";
import { PAGE_MARKS } from "../src/theme.ts";

export const OUT = join(PUB, "landing");
const TEMPLATE = fileURLToPath(new URL("../landing.html", import.meta.url));

/** The index.html token --mute: the second word of 2:9 is drawn in it, as the landing page sets it apart. */
const MUTE = "#5b5854";
/** Black and white (scripts of the reader's own, src/mono.ts), and the second word there: --mute's grey of that colour, which
 *  is no colour's. */
const MONO = monoStyle(STYLE), MONO_MUTE = "#333333";

/** The four pairs of badal and imālah the page offers, and the two it calls "not read" (Warsh, page 3). */
export const SHOWN: readonly (readonly [string, string])[] = [["qasr", "fath"], ["tawassut", "taqlil"], ["tul", "fath"], ["tul", "taqlil"]];
export const NOT_READ: readonly (readonly [string, string])[] = [["tawassut", "fath"], ["qasr", "taqlil"]];
export const pairId = ([badal, imala]: readonly [string, string]) => `${badal}-${imala}`;
/** The lines of page 3 shown: the badal's (2:8) and the one with a word of dhawāt al-yāʾ (2:16). */
const LINES = { a: 4, b: 15 } as const;
/** A page of each layout: its page number, and the script of its print. */
export const PAGES: Readonly<Record<string, { page: number; script: Script }>> = {
  madinah15: { page: 3, script: "madinah" }, indopak13: { page: 4, script: "indopak" }, indopak16: { page: 4, script: "indopak" }, indopak15: { page: 4, script: "indopak" } };

export interface Picture { src: string; w: number; h: number }
/** A word pressed in the three lines of the word figure: how Warsh reads it (`text`), Warsh's and Ḥafṣ's picture of it, the
 *  lines with it in hand, its box in them, its verse by the rāwī's count, and the verse that rules it. */
export interface Card { slot: string; ayah: number; text: string; his: string; warsh: Picture; hafs: Picture; tap: Picture; box: [x: number, y: number, w: number, h: number]; shahid: Shahid }
/** Why a pair is not read: the way dimmed, the app's sentence naming the one it is not read with, and the books' pages. */
export interface Reason { who: string; why: string; cites: string }
export interface Manifest {
  /** Per rāwī, in the picker's order: his al-Fātiḥah, his name, and who else has the same page. */
  fatihah: Record<string, Picture & { full: string; same: string }>;
  /** By `pairId`: the two lines. */
  pairs: Record<string, { a: Picture; b: Picture }>;
  /** The pairs the data refuses. */
  refused: string[];
  /** Of each pair of `NOT_READ`, by `pairId`. */
  why: Record<Lang, Record<string, Reason>>;
  /** The line of page 3 as the two read it. */
  compare: { warsh: Picture; hafs: Picture };
  /** Its words, and those shaded in it: for a reader who is read the page, a picture giving none. */
  said: Record<"warsh" | "hafs", { text: string; shaded: string }>;
  pages: Record<string, Picture>;
  /** The words of each picture of al-Fātiḥah and of the two lines, by its `src`. */
  words: Record<string, WordShare[]>;
  word: { warsh: Picture; hafs: Picture };
  /** Warsh's word in hand: its line and the ones round it. */
  tap: Picture;
  /** The words of those lines that can be pressed, in reading order; one of them is `word` and `tap`. */
  cards: Card[];
  og: Picture;
  /** The black-and-white picture of each picture, by its `src`; `og` has none. */
  bw: Record<string, string>;
}

/** A page as the reader reads and dresses it with `choice` (madd signs, sajdahs, the 16-line print's pause signs), and
 *  its draw list. */
async function page(rawi: string, n: number, layout: string, choice: Record<string, string> = {}, style: Style = STYLE, marks = true, script: Script = "madinah") {
  const pack = await packOf(rawi, n, layout), cat = await catalogueOf(rawi, layout);
  const view = resolve(pack, choiceOn(pack, cat, choice).choice);
  return { ...await drawn(rawi, pack, view, layout, style, marks, script), view };
}

// --- the words -----------------------------------------------------------------------------------------------------------

/** What a word reads, whatever the line does to its shape: its letters, the signs on them and the rules that mark it (by
 *  name, a view's ids being its own), hashed short. Two pictures' words with the same hash are read alike. */
export function readingOf(it: WordItem, rules: PageView["rules"]): string {
  const name = (id: number) => { const r = rules.find((x) => x.id === id); return r ? `${r.cat}:${r.wajh}` : String(id); };
  const said = [it.text ?? it.hafs, it.dot, it.taqlil, it.maddB, it.thick, it.thin, it.marks?.map((m) => [name(m.rule), m.cp]).sort(), it.bars?.map(name).sort()];
  return createHash("sha256").update(JSON.stringify(said)).digest("hex").slice(0, 6);
}
/** The word items of a view, by slot. */
const wordsBySlot = (v: Pick<PageView, "lines">) =>
  new Map(v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((it): it is WordItem => it.t === "word").map((it) => [it.slot, it]));
/** A word's box in shares of the picture cut at `frame`, as the app frames the word in hand (3 px beside it, 4 px inside its
 *  line's box above and below), kept within the picture. */
export function shareOf(w: WordBox, [x0, y0, x1, y1]: Box): [number, number, number, number] {
  const at = (v: number, from: number, size: number) => Math.round(Math.min(1, Math.max(0, (v - from) / size)) * 1000) / 1000;
  const a = at(w.x0 - 3, x0, x1 - x0), b = at(w.y0 + 4, y0, y1 - y0), c = at(w.x1 + 3, x0, x1 - x0), d = at(w.y1 - 4, y0, y1 - y0);
  return [a, b, Math.round((c - a) * 1000) / 1000, Math.round((d - b) * 1000) / 1000];
}
/** The words of a picture cut at `frame` out of a page drawn as `written`: of one line, or of all. */
export function wordsOf(dl: Pick<DrawList, "words">, written: PageView, frame: Box, line?: number): WordShare[] {
  const items = wordsBySlot(written);
  return dl.words.filter((w) => line === undefined || w.line === line).map((w) => {
    const it = items.get(w.slot);
    if (!it) throw new Error(`no word ${w.slot} in the view that was drawn`);
    return [w.slot, ...shareOf(w, frame), readingOf(it, written.rules)];
  });
}

// --- the crop ----------------------------------------------------------------------------------------------------------

export type Box = [x0: number, y0: number, x1: number, y1: number];
const union = (boxes: readonly Box[]): Box => {
  if (!boxes.length) throw new Error("a picture with no ink");
  return [Math.min(...boxes.map((b) => b[0])), Math.min(...boxes.map((b) => b[1])), Math.max(...boxes.map((b) => b[2])), Math.max(...boxes.map((b) => b[3]))];
};
function glyphBox(g: DrawGlyph, shaper: Shaper): Box | null {
  let font: readonly number[];
  if (g.path) {
    // (an outline of its own: its points and control points, in pairs)
    const n = g.path.match(/-?\d+(?:\.\d+)?/g)!.map(Number), xs = n.filter((_, i) => !(i % 2)), ys = n.filter((_, i) => i % 2);
    font = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  } else font = shaper.inkBounds(g.g);
  const [a, lo, c, hi] = font;
  if (a === c) return null;
  const sx = g.scale * (g.sx ?? 1);
  return [g.x + a * sx, g.y - hi * g.scale, g.x + c * sx, g.y - lo * g.scale];
}
/** The box of all that a draw list paints, page px. */
export function inkBox(dl: Pick<DrawList, "glyphs" | "decorations">, shaper = SHAPERS.madinah): Box {
  const boxes: Box[] = [];
  for (const g of dl.glyphs) { const b = glyphBox(g, shaper); if (b) boxes.push(b); }
  for (const d of dl.decorations) {
    if (d.kind === "rect" || d.kind === "frame") boxes.push([d.x, d.y, d.x + d.w, d.y + d.h]);
    else if (d.kind === "bar" || d.kind === "rule") boxes.push([d.x1, d.y - d.width, d.x2, d.y + d.width]);
    else if (d.kind === "poly") boxes.push(union(d.points.map(([x, y]) => [x - d.width, y - d.width, x + d.width, y + d.width] as Box)));
  }
  return union(boxes);
}
/** `box` grown by `pad` and set on whole px; `full`: the page's whole width, its margins kept. */
const framed = (box: Box, pad: number, full?: number): Box =>
  [full ? 0 : Math.floor(box[0] - pad), Math.floor(box[1] - pad), full ?? Math.ceil(box[2] + pad), Math.ceil(box[3] + pad)];

// --- the files ---------------------------------------------------------------------------------------------------------

export interface Drawn { files: Map<string, string | Buffer>; manifest: Manifest }

const named = (name: string, content: string | Buffer, ext: string) => `${name}.${createHash("sha256").update(content).digest("hex").slice(0, 16)}.${ext}`;

function writer(files: Map<string, string | Buffer>) {
  return (name: string, dl: DrawList, [x0, y0, x1, y1]: Box, under = "", shaper = SHAPERS.madinah): Picture => {
    const w = x1 - x0, h = y1 - y0;
    // (the page's own root says where it starts: at y 0; these are cut where their ink is)
    const svg = toSVG(dl, shaper, { background: null }).replace(/^<svg [^>]*>/,
      `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${w}" height="${h}" viewBox="${x0} ${y0} ${w} ${h}">${under}`);
    const file = named(name, svg, "svg");
    files.set(file, svg);
    return { src: `/landing/${file}`, w, h };
  };
}

/** Who else has the same page as `rawi`, in words. */
export function sameAs(rawi: string, src: Readonly<Record<string, string>>, ruwat: readonly Rawi[]): string {
  const o = ruwat.filter((r) => r.id !== rawi && src[r.id] === src[rawi]).map((r) => r.label);
  if (!o.length) return "No other reader has this page.";
  return `The same page for ${o.length === 1 ? o[0] : `${o.slice(0, -1).join(", ")} and ${o.at(-1)}`}.`;
}

/** The pairs of the badal's lengths and the imālah's two ways that Warsh's choices stand with, by the data. */
export function pairsOf(cat: SlimCatalogue): { read: string[]; refused: string[] } {
  const ways = (key: string) => {
    const k = cat.keys.find((x) => x.key === key);
    if (!k) throw new Error(`no key ${key} in ${cat.rawi}'s catalogue`);
    return k.wujuh.map((w) => w.wajh);
  };
  const out = { read: [] as string[], refused: [] as string[] };
  for (const badal of ways("badal")) for (const imala of ways("imala_ya")) (settle(cat, { badal, imala_ya: imala }) ? out.read : out.refused).push(pairId([badal, imala]));
  return out;
}
/** What the page says of the pairs that the data does not. */
export function pairFaults(cat: SlimCatalogue, shown: readonly (readonly [string, string])[] = SHOWN, notRead: readonly (readonly [string, string])[] = NOT_READ): string[] {
  const { read, refused } = pairsOf(cat), said = [...shown, ...notRead].map(pairId);
  return [...shown.map(pairId).filter((p) => !read.includes(p)).map((p) => `the page offers ${p}, which the data refuses`),
    ...notRead.map(pairId).filter((p) => !refused.includes(p)).map((p) => `the page calls ${p} not read, and the data takes it`),
    ...[...read, ...refused].filter((p) => !said.includes(p)).map((p) => `the page says nothing of ${p}`)];
}

/** The reason the app gives where the imālah's way is chosen and the badal's, dimmed, is pressed (src/reader/panel.ts
 *  `whyOf`; a way is named as src/reader/notes.ts `setName` names it, which cannot be loaded with no DOM). Fails on a pair
 *  the data gives no reason or no page for. */
export function reasons(cat: SlimCatalogue, lang: Lang, notRead: readonly (readonly [string, string])[] = NOT_READ): Record<string, Reason> {
  useLang(lang);
  try {
    const named = (key: string, wajh: string) => {
      const k = cat.keys.find((x) => x.key === key)!, l = k.labels![wajh];
      return `${(lang === "ar" ? l.ar : "") || l.en!.split(/,| \(/u)[0]} (${term(k.label!)})`;
    };
    return Object.fromEntries(notRead.map(([badal, imala]) => {
      const o = offer(cat, { imala_ya: imala }, "badal", badal);
      if (o.open || !o.blockers?.includes("imala_ya") || !o.cites.length) throw new Error(`no reason for ${pairId([badal, imala])}`);
      return [pairId([badal, imala]), { who: named("badal", badal), why: t("Not read with {0}.", named("imala_ya", imala)), cites: saidCites(citeLine(o.cites)) }];
    }));
  } finally { useLang("en"); }
}

/** Every picture of the landing page, and which is which. */
export async function pictures(): Promise<Drawn> {
  const files = new Map<string, string | Buffer>(), write = writer(files);
  const bw: Manifest["bw"] = {};
  /** `day`, with its black-and-white form drawn from `dl` and cut where it is. */
  const pair = (day: Picture, name: string, dl: DrawList, cut: Box, under = "", shaper = SHAPERS.madinah): Picture => {
    const { src } = write(`${name}-bw`, dl, union([cut, framed(inkBox(dl, shaper), 1)].map((b, i) => (i ? [Math.max(b[0], 0), b[1], Math.min(b[2], dl.width), b[3]] as Box : b))), under, shaper);
    if (bw[day.src] && bw[day.src] !== src) throw new Error(`${day.src} is drawn alike and in black and white otherwise`);
    bw[day.src] = src;
    return day;
  };
  const { ruwat } = site();

  const fatihas: DrawList[] = [], written: PageView[] = [], plain: DrawList[] = [];
  for (const r of ruwat) {
    const p = await page(r.id, 1, "madinah15");
    fatihas.push(p.dl); written.push(p.written);
    plain.push((await page(r.id, 1, "madinah15", {}, MONO)).dl);
  }
  // one box for all, so that the page does not move under the reader's eye from one rāwī to the next
  const frame = framed(union(fatihas.map((dl) => inkBox(dl))), 2, fatihas[0].width);
  const fatihah: Manifest["fatihah"] = {};
  const words: Manifest["words"] = {};
  /** One picture's words: the same whoever's page it is. */
  const keep = (src: string, of: WordShare[]) => {
    if (words[src] && JSON.stringify(words[src]) !== JSON.stringify(of)) throw new Error(`${src} is drawn alike and read otherwise`);
    words[src] = of;
  };
  ruwat.forEach((r, i) => {
    fatihah[r.id] = { ...pair(write("fatihah", fatihas[i], frame), "fatihah", plain[i], frame), full: r.full, same: "" };
    keep(fatihah[r.id].src, wordsOf(fatihas[i], written[i], frame));
  });
  const srcs = Object.fromEntries(ruwat.map((r) => [r.id, fatihah[r.id].src]));
  for (const r of ruwat) fatihah[r.id].same = sameAs(r.id, srcs, ruwat);

  const cat = await catalogueOf("warsh"), wrong = pairFaults(cat);
  if (wrong.length) throw new Error(wrong.join("; "));
  const drawn: { id: string; lines: Record<"a" | "b", DrawList>; plain: Record<"a" | "b", DrawList>; written: PageView }[] = [];
  for (const two of SHOWN) {
    const settled = settle(cat, { badal: two[0], imala_ya: two[1] });
    if (!settled) throw new Error(`the data refuses ${pairId(two)}`);
    const { dl, written } = await page("warsh", 3, "madinah15", settled.choice);
    const line = (n: number, dl: DrawList): DrawList => {
      const l = dl.lines.find((x) => x.n === n);
      if (!l) throw new Error(`Warsh's page 3 has no line ${n}`);
      // its own glyphs, and the bars in its box
      return { ...dl, glyphs: dl.glyphs.slice(...l.glyphs), decorations: dl.decorations.filter((d) => d.kind === "bar" && d.y >= l.y && d.y < l.y + LINE_PITCH * dl.scale / 2) };
    };
    const mono = (await page("warsh", 3, "madinah15", settled.choice, MONO)).dl;
    drawn.push({ id: pairId(two), lines: { a: line(LINES.a, dl), b: line(LINES.b, dl) }, plain: { a: line(LINES.a, mono), b: line(LINES.b, mono) }, written });
  }
  const pairs: Manifest["pairs"] = {};
  const boxes = { a: framed(union(drawn.map((d) => inkBox(d.lines.a))), 3, drawn[0].lines.a.width), b: framed(union(drawn.map((d) => inkBox(d.lines.b))), 3, drawn[0].lines.b.width) };
  for (const d of drawn) {
    pairs[d.id] = { a: pair(write("badal", d.lines.a, boxes.a), "badal", d.plain.a, boxes.a), b: pair(write("imalah", d.lines.b, boxes.b), "imalah", d.plain.b, boxes.b) };
    for (const l of ["a", "b"] as const) keep(pairs[d.id][l].src, wordsOf(d.lines[l], d.written, boxes[l], LINES[l]));
  }

  const pages: Manifest["pages"] = {};
  for (const [layout, { page: n, script }] of Object.entries(PAGES)) {
    const { dl, shaper } = await page("hafs", n, layout, {}, STYLE, true, script);
    const cut = framed(inkBox(dl, shaper), 2, dl.width), mono = (await page("hafs", n, layout, {}, MONO, true, script)).dl;
    pages[layout] = pair(write(layout, dl, cut, "", shaper), layout, mono, cut, "", shaper);
  }

  // the word of 2:9 that the two read otherwise: Warsh's farsh word of that āyah
  const third = await page("warsh", 3, "madinah15"), marked = [...wordsBySlot(third.view).values()].filter((it) => it.slot.startsWith("2:9:") && !!it.farsh);
  if (marked.length !== 1) throw new Error(`2:9 has ${marked.length} words read otherwise by Warsh, not one`);
  const slot = marked[0].slot;
  // that word's line, with the line over it and the line under it, as the reader draws them
  const whole = third.dl, place = (of: string) => whole.words.find((x) => x.slot === of);
  const at = place(slot);
  if (!at) throw new Error(`Warsh's page 3 has no ${slot}`);
  const near = whole.lines.filter((l) => Math.abs(l.n - at.line) <= 1), [from, to] = [near[0], near[near.length - 1]];
  const ofNear = (dl: DrawList): DrawList => ({ ...dl, glyphs: dl.glyphs.slice(from.glyphs[0], to.glyphs[1]),
    decorations: dl.decorations.filter((d) => d.kind === "bar" && d.y >= from.y && d.y < to.y + LINE_PITCH * whole.scale / 2) });
  const lines = ofNear(whole), plainLines = ofNear((await page("warsh", 3, "madinah15", {}, MONO)).dl);
  const linesAt = framed(inkBox(lines), 3, whole.width);
  /** Those lines with a word in hand, as the reader draws it (src/reader.ts `buildSection`). */
  const pressed = (w: WordBox) => {
    const inHand = ({ chosen, line }: { chosen: string; line: string }) =>
      `<rect x="${(w.x0 - 3).toFixed(1)}" y="${(w.y0 + 4).toFixed(1)}" width="${(w.x1 - w.x0 + 6).toFixed(1)}" height="${(w.y1 - w.y0 - 8).toFixed(1)}" rx="6" fill="${chosen}" stroke="${line}" stroke-width="2"/>`;
    return pair(write("tap", lines, linesAt, inHand(PAGE_MARKS.day)), "tap", plainLines, linesAt, inHand(PAGE_MARKS.mono));
  };

  /** A word alone, as Warsh and as Ḥafṣ read it: the same top and bottom for both, so that the two stand on one line. */
  const alone = async (of: string) => {
    const one = async (rawi: string, style: Style) => {
      const { dl, view } = await page(rawi, 3, "madinah15", {}, style, false);
      const text = wordsBySlot(view).get(of)?.text;
      // (of the bars, only the lines under its letters, which black and white alone has)
      return { dl: { ...dl, glyphs: dl.glyphs.filter((g) => g.slot === of), decorations: dl.decorations.filter((d) => d.kind === "bar" && d.label === "letter" && d.slot === of) } as DrawList, text };
    };
    /** The two words' cuts: each its own width, one top and bottom. */
    const cuts = (a: Box, b: Box): [Box, Box] => { const [, top, , bottom] = union([a, b]); return [framed([a[0], top, a[2], bottom], 2), framed([b[0], top, b[2], bottom], 2)]; };
    const w = await one("warsh", STYLE), h = await one("hafs", { ...STYLE, ink: MUTE });
    const mw = await one("warsh", MONO), mh = await one("hafs", { ...MONO, ink: MONO_MUTE });
    const [wc, hc] = cuts(inkBox(w.dl), inkBox(h.dl)), [mwc, mhc] = cuts(inkBox(mw.dl), inkBox(mh.dl));
    return { alike: w.text === h.text, his: h.text ?? "", warsh: pair(write("word-warsh", w.dl, wc), "word-warsh", mw.dl, union([wc, mwc])), hafs: pair(write("word-hafs", h.dl, hc), "word-hafs", mh.dl, union([hc, mhc])) };
  };

  // every marked word of the three lines that has a verse to show, each with its own card
  const verses = publishedFile<Shawahid>(publishedIndex()!.more.shawahid.file), cards: Card[] = [];
  const cat3 = third.view.rules;
  for (const w of whole.words.filter((x) => x.line >= from.n && x.line <= to.n)) {
    const it = wordsBySlot(third.view).get(w.slot)!;
    if (!it.farsh && !it.marks?.length) continue;
    const shahid = it.farsh ? farshShahid(verses, w.slot, "warsh")
      : it.marks!.map((m) => cat3.find((r) => r.id === m.rule)!).map((r) => shahidOf(verses, r.cat, "warsh", r.wajh, w.slot)).find((x) => x);
    const two = shahid && await alone(w.slot), ayah = verseOf(third.view, w.slot);
    if (!shahid || !two || two.alike || ayah === null || !it.text) continue;
    cards.push({ slot: w.slot, ayah, text: it.text, his: two.his, warsh: two.warsh, hafs: two.hafs, tap: pressed(w), box: shareOf(w, linesAt), shahid });
  }
  const farsh = cards.find((c) => c.slot === slot);
  if (!farsh) throw new Error(`Warsh and Ḥafṣ read ${slot} alike, or no verse rules it`);

  // the line of that word as each of the two reads it, what they read differently shaded (src/reader.ts `buildSection`)
  const his = await page("hafs", 3, "madinah15"), differs = compareReadings(third.view, his.view);
  const lineAt = (dl: DrawList): DrawList => {
    const l = dl.lines.find((x) => x.n === at.line)!;
    return { ...dl, glyphs: dl.glyphs.slice(...l.glyphs), decorations: dl.decorations.filter((d) => d.kind === "bar" && d.y >= l.y && d.y < l.y + LINE_PITCH * dl.scale / 2) };
  };
  const shaded = (dl: DrawList) => dl.words.filter((w) => w.line === at.line && differs.has(w.slot))
    .map((w) => ({ x: w.x0 - 3, y: w.y0 + 4, w: w.x1 - w.x0 + 6, h: w.y1 - w.y0 - 8 }));
  const both = [{ id: "warsh" as const, day: third.dl, mono: (await page("warsh", 3, "madinah15", {}, MONO)).dl },
    { id: "hafs" as const, day: his.dl, mono: (await page("hafs", 3, "madinah15", {}, MONO)).dl }];
  // one top and bottom for the two, round their ink and their shading
  const cutAt = framed(union(both.flatMap((b) => [inkBox(lineAt(b.day)), ...shaded(b.day).map((q): Box => [q.x, q.y, q.x + q.w, q.y + q.h])])), 3, whole.width);
  const compare = {} as Manifest["compare"], said = {} as Manifest["said"];
  for (const b of both) {
    const by = wordsBySlot(b.id === "warsh" ? third.view : his.view), on = b.day.words.filter((w) => w.line === at.line);
    const text = (words: typeof on, between: string) => words.map((w) => by.get(w.slot)!.text).join(between);
    said[b.id] = { text: text(on, " "), shaded: text(on.filter((w) => differs.has(w.slot)), "، ") };
    const under = (dl: DrawList, fill: string) => shaded(dl).map((q) => `<rect x="${q.x.toFixed(1)}" y="${q.y.toFixed(1)}" width="${q.w.toFixed(1)}" height="${q.h.toFixed(1)}" rx="6" fill="${fill}"/>`).join("");
    const day = write(`compare-${b.id}`, lineAt(b.day), cutAt, under(b.day, PAGE_MARKS.day.changed));
    compare[b.id] = pair(day, `compare-${b.id}`, lineAt(b.mono), cutAt, under(b.mono, PAGE_MARKS.mono.changed));
  }

  const png = ogPicture(readFileSync(TEMPLATE, "utf8")), file = named("og", png, "png");
  files.set(file, png);
  const og = { src: `/landing/${file}`, ...OG_SIZE };

  return { files, manifest: { fatihah, pairs, refused: pairsOf(cat).refused, why: { en: reasons(cat, "en"), ar: reasons(cat, "ar") }, compare, said, pages, words, word: { warsh: farsh.warsh, hafs: farsh.hafs }, tap: farsh.tap, cards, og, bw } };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const t0 = performance.now();
  const { files, manifest } = await pictures();
  rmSync(OUT, { recursive: true, force: true });
  mkdirSync(OUT, { recursive: true });
  for (const [file, svg] of files) writeFileSync(join(OUT, file), svg);
  writeFileSync(join(OUT, "pictures.json"), JSON.stringify(manifest, null, 1));
  const groups = new Map<string, string[]>();
  for (const [r, p] of Object.entries(manifest.fatihah)) groups.set(p.src, [...(groups.get(p.src) ?? []), r]);
  console.log(`al-Fātiḥah: ${groups.size} different pages for ${Object.keys(manifest.fatihah).length} ruwāt: ${[...groups.values()].map((g) => g.join("+")).join(" ")}`);
  console.log(`pairs read: ${Object.keys(manifest.pairs).join(" ")}; refused: ${manifest.refused.join(" ")}`);
  console.log(`${OUT}: ${files.size} pictures, ${[...files.values()].reduce((n, s) => n + s.length, 0)} bytes, ${((performance.now() - t0) / 1000).toFixed(1)} s`);
}
