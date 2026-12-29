/**
 * The pictures of the landing page (web/landing.html), drawn from the published readings (web/public/, `npm run assets`) by
 * the renderer the reader uses, into web/public/landing/ (not in git), with pictures.json saying which picture is which:
 *
 *   node scripts/landing.ts
 *
 * - al-Fātiḥah for the twenty ruwāt, at their default choices; drawings that come out the same are one file, so which
 *   ruwāt share a page is computed here and written nowhere by hand;
 * - two lines of Warsh's page 3 (the badal's and the alif from yāʾ's) for each pair of badal and imālah that the page
 *   offers. The pairs go through src/settle.ts and src/pack.ts: one the data refuses fails this script, and so does a pair
 *   the page calls "not read" that the data takes;
 * - the word of 2:9 that Warsh and Ḥafṣ read otherwise, alone and pressed on its page;
 * - a page of each layout as its print has it: the 15 lines in the Madinah script, the 13 and the 16 in the IndoPak one, each
 *   with the pause signs of its print;
 * - the picture a link to the site is shown with (og.ts).
 *
 * A picture is cropped round its ink, never inside it, and named by a hash of its content (scripts/landing_html.ts puts
 * the names into the HTML). Nothing here decides a reading.
 */
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { textWidth, type Script } from "../src/edition.ts";
import { indopakView } from "../src/indopak.ts";
import { fitMadina, LINE_PITCH } from "../src/justify.ts";
import { catalogueLabeller } from "../src/labels.ts";
import type { DrawGlyph, DrawList, Item, PageView } from "../src/layout.ts";
import { maddShown } from "../src/madd_reader.ts";
import { pageChoice, resolve, type Pack } from "../src/pack.ts";
import { table as print16 } from "../src/pause_print16.ts";
import { table as pauses13 } from "../src/pause_table.ts";
import { signsShown } from "../src/pausesigns.ts";
import { toSVG } from "../src/paint.ts";
import { wholeChoice } from "../src/options.ts";
import { publishedReadings } from "./node.ts";
import { OG_SIZE, ogPicture } from "./og.ts";
import type { SlimCatalogue } from "../src/publish.ts";
import { withSajdahs } from "../src/sajdahs.ts";
import { layoutSpaced, readerGeometry } from "../src/setting.ts";
import type { PageData } from "../src/readings.ts";
import { settle } from "../src/settle.ts";
import { INDOPAK, MADINA, Shaper } from "../src/shape.ts";
import { SLICE_STYLE, type Style } from "../src/style.ts";
import { PAGE_MARKS } from "../src/theme.ts";

export const PUB = fileURLToPath(new URL("../public/", import.meta.url));
export const OUT = join(PUB, "landing");
const TEMPLATE = fileURLToPath(new URL("../landing.html", import.meta.url));

/** The page as the reader draws it by day, the sūrah header in ink lines on the page's white. */
const STYLE: Style = { ...SLICE_STYLE, lineNumbers: null, header: { ...SLICE_STYLE.header, rule: SLICE_STYLE.ink, ground: "#ffffff", panel: "#ffffff" } };
/** The index.html token --mute: the second word of 2:9 is drawn in it, as the landing page sets it apart. */
const MUTE = "#5b5854";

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
export interface Manifest {
  /** Per rāwī, in the picker's order: his al-Fātiḥah, his name, and who else has the same page. */
  fatihah: Record<string, Picture & { full: string; same: string }>;
  /** By `pairId`: the two lines. */
  pairs: Record<string, { a: Picture; b: Picture }>;
  /** The pairs the data refuses. */
  refused: string[];
  pages: Record<string, Picture>;
  word: { warsh: Picture; hafs: Picture };
  /** Warsh's word in hand: its line and the ones round it. */
  tap: Picture;
  og: Picture;
}

export interface Rawi { id: string; full: string; label: string; ar: string; qari: string; qariEn: string }
interface Site { ruwat: Rawi[]; layouts: { id: string; base: string; rows: number }[] }

const need = (path: string): string => {
  const f = join(PUB, path);
  if (!existsSync(f)) throw new Error(`web/public/${path} is missing: run npm run assets first`);
  return f;
};
const json = <T>(path: string): T => JSON.parse(readFileSync(need(path), "utf8")) as T;
export const site = (): Site => json<Site>("site.json");

export const catalogueOf = (rawi: string, layout = "madinah15"): Promise<SlimCatalogue> => publishedReadings(layout).catalogue<SlimCatalogue>(rawi);
async function pageOf(rawi: string, page: number, layout: string): Promise<PageData> {
  const p = await publishedReadings(layout).page(rawi, page);
  if (!p) throw new Error(`no published page ${page} of ${rawi} (${layout})`);
  return p;
}
export const packOf = async (rawi: string, page: number, layout = "madinah15"): Promise<Pack> => (await pageOf(rawi, page, layout)).pack;

const SHAPERS: Readonly<Record<Script, Shaper>> = {
  madinah: await Shaper.load(readFileSync(need("hb-madina.otf")), MADINA), indopak: await Shaper.load(readFileSync(need("indopak.otf")), INDOPAK) };

/** A page as the reader reads and dresses it with `choice` (madd signs, sajdahs, the 16-line print's pause signs), and
 *  its draw list. */
async function page(rawi: string, n: number, layout: string, choice: Record<string, string> = {}, style: Style = STYLE, marks = true, script: Script = "madinah") {
  const pack = await packOf(rawi, n, layout), cat = await catalogueOf(rawi, layout);
  const view = resolve(pack, pageChoice(pack, wholeChoice(cat, choice)).choice);
  return { ...await drawn(rawi, pack, view, layout, style, marks, script), view };
}

/** The draw list of `view`, a resolved view of `pack`'s page (or that page with a stop drawn), as the reader dresses it
 *  (src/demo.ts `dressed`). In the IndoPak script the 13 and the 15 lines have the Indo-Pak pause signs; the 16 have their print's in either. */
export async function drawn(rawi: string, pack: Pack, view: PageView, layout = "madinah15", style: Style = STYLE, marks = true, script: Script = "madinah") {
  const shaper = SHAPERS[script];
  const cat = await catalogueOf(rawi, layout), madd = maddShown(view, (await pageOf(rawi, pack.page, layout)).side);
  const own = withSajdahs(madd.view, "print");
  const signs = signsShown(layout, script === "indopak" && (layout === "indopak13" || layout === "indopak15") ? pauses13 : null, print16, false), signed = signs ? signs.put(own) : own;
  const written = script === "indopak" ? indopakView(signed, { before: pack.before, after: pack.after, beforeSigns: signs?.before(signed), lengths: true }) : signed;
  const l = site().layouts.find((x) => x.id === layout)!;
  const geometry = readerGeometry(shaper.upem, textWidth(layout), LINE_PITCH, l.rows);
  const dl = layoutSpaced(shaper, written, { style, geometry, marks, label: catalogueLabeller(cat), legend: false, ...madd.layout, fitLine: fitMadina });
  return { dl, shaper };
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

/** Every picture of the landing page, and which is which. */
export async function pictures(): Promise<Drawn> {
  const files = new Map<string, string | Buffer>(), write = writer(files);
  const { ruwat } = site();

  const fatihas: DrawList[] = [];
  for (const r of ruwat) fatihas.push((await page(r.id, 1, "madinah15")).dl);
  // one box for all, so that the page does not move under the reader's eye from one rāwī to the next
  const frame = framed(union(fatihas.map((dl) => inkBox(dl))), 2, fatihas[0].width);
  const fatihah: Manifest["fatihah"] = {};
  ruwat.forEach((r, i) => (fatihah[r.id] = { ...write("fatihah", fatihas[i], frame), full: r.full, same: "" }));
  const srcs = Object.fromEntries(ruwat.map((r) => [r.id, fatihah[r.id].src]));
  for (const r of ruwat) fatihah[r.id].same = sameAs(r.id, srcs, ruwat);

  const cat = await catalogueOf("warsh"), wrong = pairFaults(cat);
  if (wrong.length) throw new Error(wrong.join("; "));
  const drawn: { id: string; lines: Record<"a" | "b", DrawList> }[] = [];
  for (const pair of SHOWN) {
    const settled = settle(cat, { badal: pair[0], imala_ya: pair[1] });
    if (!settled) throw new Error(`the data refuses ${pairId(pair)}`);
    const { dl } = await page("warsh", 3, "madinah15", settled.choice);
    const line = (n: number): DrawList => {
      const l = dl.lines.find((x) => x.n === n);
      if (!l) throw new Error(`Warsh's page 3 has no line ${n}`);
      // its own glyphs, and the bars in its box
      return { ...dl, glyphs: dl.glyphs.slice(...l.glyphs), decorations: dl.decorations.filter((d) => d.kind === "bar" && d.y >= l.y && d.y < l.y + LINE_PITCH * dl.scale / 2) };
    };
    drawn.push({ id: pairId(pair), lines: { a: line(LINES.a), b: line(LINES.b) } });
  }
  const pairs: Manifest["pairs"] = {};
  const boxes = { a: framed(union(drawn.map((d) => inkBox(d.lines.a))), 3, drawn[0].lines.a.width), b: framed(union(drawn.map((d) => inkBox(d.lines.b))), 3, drawn[0].lines.b.width) };
  for (const d of drawn) pairs[d.id] = { a: write("badal", d.lines.a, boxes.a), b: write("imalah", d.lines.b, boxes.b) };

  const pages: Manifest["pages"] = {};
  for (const [layout, { page: n, script }] of Object.entries(PAGES)) {
    const { dl, shaper } = await page("hafs", n, layout, {}, STYLE, true, script);
    pages[layout] = write(layout, dl, framed(inkBox(dl, shaper), 2, dl.width), "", shaper);
  }

  // the word of 2:9 that the two read otherwise: Warsh's farsh word of that āyah
  const marked = (await page("warsh", 3, "madinah15")).view.lines.flatMap((l) => (l.type === "text" ? l.items : []))
    .filter((it): it is Extract<Item, { t: "word" }> => it.t === "word" && it.slot.startsWith("2:9:") && !!it.farsh);
  if (marked.length !== 1) throw new Error(`2:9 has ${marked.length} words read otherwise by Warsh, not one`);
  const slot = marked[0].slot;
  const word = async (rawi: string, ink: string) => {
    const { dl, view } = await page(rawi, 3, "madinah15", {}, { ...STYLE, ink }, false);
    const text = view.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((it) => it.t === "word" && it.slot === slot);
    return { dl: { ...dl, glyphs: dl.glyphs.filter((g) => g.slot === slot), decorations: [] } as DrawList, text: (text as { text?: string } | undefined)?.text };
  };
  const w = await word("warsh", STYLE.ink), h = await word("hafs", MUTE);
  if (w.text === h.text) throw new Error(`Warsh and Ḥafṣ read ${slot} alike`);
  // the same top and bottom for both, so that the two stand on one line at one size
  const [wb, hb] = [inkBox(w.dl), inkBox(h.dl)], [, top, , bottom] = union([wb, hb]);
  const two = {
    warsh: write("word-warsh", w.dl, framed([wb[0], top, wb[2], bottom], 2)),
    hafs: write("word-hafs", h.dl, framed([hb[0], top, hb[2], bottom], 2)),
  };

  // that word pressed, as the reader draws it (src/demo.ts `buildSection`), with the line over it and the line under it
  const { dl: whole } = await page("warsh", 3, "madinah15"), at = whole.words.find((x) => x.slot === slot);
  if (!at) throw new Error(`Warsh's page 3 has no ${slot}`);
  const near = whole.lines.filter((l) => Math.abs(l.n - at.line) <= 1), [from, to] = [near[0], near[near.length - 1]];
  const lines: DrawList = { ...whole, glyphs: whole.glyphs.slice(from.glyphs[0], to.glyphs[1]),
    decorations: whole.decorations.filter((d) => d.kind === "bar" && d.y >= from.y && d.y < to.y + LINE_PITCH * whole.scale / 2) };
  const { chosen, line } = PAGE_MARKS.day;
  const tap = write("tap", lines, framed(inkBox(lines), 3, whole.width),
    `<rect x="${(at.x0 - 3).toFixed(1)}" y="${(at.y0 + 4).toFixed(1)}" width="${(at.x1 - at.x0 + 6).toFixed(1)}" height="${(at.y1 - at.y0 - 8).toFixed(1)}" rx="6" fill="${chosen}" stroke="${line}" stroke-width="2"/>`);

  const png = ogPicture(readFileSync(TEMPLATE, "utf8")), file = named("og", png, "png");
  files.set(file, png);
  const og = { src: `/landing/${file}`, ...OG_SIZE };

  return { files, manifest: { fatihah, pairs, refused: pairsOf(cat).refused, pages, word: two, tap, og } };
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
