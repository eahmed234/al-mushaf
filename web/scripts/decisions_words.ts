/**
 * The words of the page /decisions/: each way of each word of build/reconciled/reconciled.json, drawn as inline SVG from
 * the published packs (web/public/, `npm run assets`) by the renderer the reader uses, in the page's ink. A way is the
 * rāwī's page read with that value chosen (src/settle.ts moves what else it needs), or with its stop drawn (src/stops.ts);
 * what is drawn is held to the text the engine gave for it. The glyphs' outlines are written once for the whole page.
 * Nothing here decides a reading.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { DrawGlyph, DrawList, Item, PageView } from "../src/layout.ts";
import { pageChoice, resolve, bundleOf, type Pack } from "../src/pack.ts";
import { toSVG } from "../src/paint.ts";
import { wholeChoice } from "../src/options.ts";
import { settle } from "../src/settle.ts";
import { STOP_SCHEMA, stoppedView, type StopBundle, type StopIndex } from "../src/stops.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { catalogueOf, drawn, inkBox, packOf, PUB, site, type Box } from "./landing.ts";
import type { Way, Word } from "./decisions_html.ts";

/** The words' size on the page: CSS px to a px of the reader's page. */
const SCALE = 0.95;
const INK = "currentColor";
const PAUSES = /[\u06d6-\u06dc]/g;

const json = <T>(path: string): T => JSON.parse(readFileSync(join(PUB, path), "utf8")) as T;

const ayat = new Map<string, number[][]>();
/** The page that holds the word, and its pack. The āyah index is by the rāwī's own numbering, a slot by Ḥafṣ's: Ḥafṣ's
 *  index gives the page to look near. */
function packWith(rawi: string, slot: string): { page: number; pack: Pack } {
  const file = (site() as unknown as { ayat: Record<string, { file: string }> }).ayat.hafs.file;
  let ix = ayat.get(file);
  if (!ix) ayat.set(file, ix = json<{ surahs: number[][] }>(file).surahs);
  const [s, a] = slot.split(":").map(Number), near = ix[s - 1]?.[a - 1];
  if (near === undefined) throw new Error(`no page for ${slot}`);
  for (const page of [near, near + 1, near - 1, near + 2, near - 2]) {
    if (page < 1 || page > 604) continue;
    const pack = packOf(rawi, page);
    if (pack.view.lines.some((l) => l.items?.some((it) => it.t === "word" && it.slot === slot))) return { page, pack };
  }
  throw new Error(`${rawi}: ${slot} is not near page ${near}`);
}

const stopIndex = () => json<StopIndex>(`stop/v${STOP_SCHEMA}/index.json`);
function stopBundle(rawi: string, page: number): StopBundle | null {
  const e = stopIndex().bundles[`${rawi}/${bundleOf(page)}`];
  return e ? json<StopBundle>(`stop/v${STOP_SCHEMA}/${e.file}`) : null;
}

/** The resolved view that shows `value` of the word's key. */
function viewOf(word: Word, value: string | undefined, page: number, pack: Pack): PageView {
  const { rawi, slot, key, stop } = word;
  const cat = catalogueOf(rawi);
  const has = (k: string) => pack.keys.some(([name]) => name === k);
  // (a choice of one word that the data has for the whole muṣḥaf alone is made there)
  const k = key && !has(key) && has(key.split("@")[0]) ? key.split("@")[0] : key;
  let choice: Record<string, string> = {};
  if (k && value !== undefined && k !== "waqf" && has(k)) {
    const s = settle(cat, { [k]: value });
    if (!s) throw new Error(`${rawi} at ${slot}: the data refuses ${k} ${value}`);
    choice = s.choice;
  }
  const asked = pageChoice(pack, wholeChoice(cat, choice));
  if (asked.dropped.some((d) => d.key === k)) throw new Error(`${rawi} at ${slot}: page ${page} has no ${k} ${value}`);
  const bundle = stop ? stopBundle(rawi, page) : null;
  const row = bundle?.pages[String(page)]?.stops[slot];
  if (!bundle || !row) return resolve(pack, asked.choice);
  let form = row.d ?? 0, own = 0;
  if (key === "waqf") {
    form = row.f.findIndex(([label]) => label === value);
    if (form < 0) throw new Error(`${rawi} at ${slot}: the stop has no form ${value}`);
  } else if (row.o && row.o[0] === key) own = Math.max(0, row.o[1].findIndex(([v]) => v === value));
  return stoppedView(pack, asked.choice, bundle, row, form, 0, own);
}

interface Ink { glyphs: DrawGlyph[]; box: Box; text: string; shaper: Awaited<ReturnType<typeof drawn>>["shaper"] }

const wordOf = (view: PageView, slot: string) => view.lines.flatMap((l) => (l.type === "text" ? l.items : []))
  .find((it): it is Extract<Item, { t: "word" }> => it.t === "word" && it.slot === slot);

/**
 * A value that only a stop reads and that the stop data has no drawing of (the imālah or taqlīl of an alif heard only
 * at a stop: the pages have no key of it, and the data's forms are read at the first value): the stopped word's own item,
 * set with the engine's text of it. Any other difference between a drawing and its text fails the build.
 */
export function withText(view: PageView, slot: string, text: string): PageView {
  const lines = view.lines.map((l) => (l.type !== "text" ? l : { ...l, items: l.items.map((it) => (it.t === "word" && it.slot === slot ? { ...it, text } : it)) }));
  return { ...view, lines };
}

export const stopOnly = (word: Word, value: string | undefined, pack: Pack): boolean =>
  word.stop && value !== undefined && !!word.key && word.key !== "waqf" && !word.key.startsWith("farsh:") &&
  value !== word.ways[0].value && !pack.keys.some(([name]) => name === word.key);

async function inkOf(word: Word, way: Way): Promise<Ink> {
  const { rawi, slot } = word, { page, pack } = packWith(rawi, slot);
  let view = viewOf(word, way.value, page, pack);
  if (stopOnly(word, way.value, pack) && wordOf(view, slot)?.text?.replace(PAUSES, "") !== way.text.replace(PAUSES, ""))
    view = withText(view, slot, way.text);
  const item = wordOf(view, slot);
  const text = (item?.text ?? item?.hafs ?? "").replace(PAUSES, "");
  const { dl, shaper } = await drawn(rawi, pack, view, "madinah15", { ...SLICE_STYLE, lineNumbers: null }, false);
  const glyphs = dl.glyphs.filter((g) => g.slot === slot && g.mark !== "pause" && !g.join)
    .concat(dl.glyphs.filter((g) => g.slot === slot && g.join).map((g) => ({ ...g, join: undefined })))
    .map((g) => ({ ...g, colour: INK }));
  if (!glyphs.length) throw new Error(`${rawi}: nothing is drawn of ${slot}`);
  return { glyphs, box: inkBox({ glyphs, decorations: [] }), text, shaper };
}

export interface Drawn {
  /** `<svg>` holding every glyph's outline once, to be put anywhere in the body. */
  defs: string;
  /** By word, by way: its `<svg>`. */
  svg: string[][];
}

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");

/** Draws every way of every word. Fails where a word cannot be drawn, or where what is drawn is not the word's text. */
export async function drawWords(words: readonly Word[]): Promise<Drawn> {
  const outlines = new Map<string, string>(), svg: string[][] = [], wrong: string[] = [];
  for (const word of words) {
    const inks: Ink[] = [];
    for (const way of word.ways) {
      const ink = await inkOf(word, way);
      if (ink.text !== way.text.replace(PAUSES, ""))
        wrong.push(`${word.rawi} at ${word.slot}${word.stop ? " (stopped on)" : ""}${way.value === undefined ? "" : ` ${way.value}`}: the reading is ${way.text}, the page draws ${ink.text}`);
      inks.push(ink);
    }
    // one top and bottom for the ways of a word, so that they stand on one line; many ways are set smaller
    const top = Math.floor(Math.min(...inks.map((i) => i.box[1])) - 2), bottom = Math.ceil(Math.max(...inks.map((i) => i.box[3])) + 2);
    const scale = word.ways.length > 4 ? SCALE * 0.75 : SCALE;
    svg.push(inks.map((ink, i) => {
      const x = Math.floor(ink.box[0] - 2), w = Math.ceil(ink.box[2] + 2) - x, h = bottom - top;
      const full = toSVG({ glyphs: ink.glyphs, decorations: [], width: w, height: h, words: [] } as unknown as DrawList, ink.shaper, { background: null });
      for (const m of full.matchAll(/<path id="(g\d+)" d="[^"]*"\/>/g)) outlines.set(m[1], m[0]);
      const body = full.slice(full.indexOf(">") + 1, -"</svg>".length).replace(/<defs>[\s\S]*?<\/defs>/, "");
      return `<svg class="w" viewBox="${x} ${top} ${w} ${h}" width="${Math.round(w * scale)}" height="${Math.round(h * scale)}" role="img" aria-label="${esc(word.ways[i].text)}">${body}</svg>`;
    }));
  }
  if (wrong.length) throw new Error(`the words are not the readings (build the packs again: ./mushaf build, npm run assets):\n  ${wrong.join("\n  ")}`);
  return { defs: `<svg class="defs" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg"><defs>${[...outlines.values()].join("")}</defs></svg>`, svg };
}
