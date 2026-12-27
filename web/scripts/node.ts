/** Node-side helpers: the font, the built page views and HarfBuzz's shapes of their texts, read from the repo's build/
 *  and sources/. */
import { readFileSync, readdirSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { Shaper, INDOPAK, MADINA } from "../src/shape.ts";
import type { PageView } from "../src/layout.ts";
import { dataPath, Readings, type DataIndex } from "../src/readings.ts";
import type { SlimCatalogue } from "../src/publish.ts";

export const REPO = fileURLToPath(new URL("../../", import.meta.url));
export const FONT = join(REPO, "sources/digitalkhatt/digitalkhatt-js/hb-madina.otf");
export const FONT_INDOPAK = join(REPO, "sources/digitalkhatt/digitalkhatt-js-d562f16/indopak.otf");
export const VIEWS = join(REPO, "build/page/madinah15");
export const SHAPES = join(REPO, "build/page/shapes.json");

export function need(path: string, how: string): string {
  if (!existsSync(path)) {
    throw new Error(`missing ${path}\n  ${how}`);
  }
  return path;
}
export const FONT_HOW = "fetch it with: python3 tools/fetch_sources.py (from the repo root)";
export const VIEW_HOW = "build the page views with: ./mushaf build (from the repo root)";
export const SHAPES_HOW = "shape the views' texts with: .venv/bin/python -m render.shapes (after ./mushaf build)";

/** HarfBuzz's own shaping of every text the page views draw (render/shapes.py, which names the fields). */
export interface Shapes {
  font: { file: string; sha256: string; upem: number };
  harfbuzz: string;
  uharfbuzz: string;
  font_map: Record<string, string>;
  words: { text: string; at: string; advance: number; glyphs: { g: number; cl: number; ax: number; dx: number; dy: number }[] }[];
}
let shapes: Shapes | undefined;
/** The shapes, parsed once a thread. */
export const loadShapes = (): Shapes => (shapes ??= JSON.parse(readFileSync(need(SHAPES, SHAPES_HOW), "utf8")) as Shapes);

export function fontBytes(): Uint8Array {
  return readFileSync(need(FONT, FONT_HOW));
}
export const loadShaper = (): Promise<Shaper> => Shaper.load(fontBytes(), MADINA);
export const loadIndopak = (): Promise<Shaper> => Shaper.load(readFileSync(need(FONT_INDOPAK, FONT_HOW)), INDOPAK);
/** The published readings (`npm run assets`), data/v{schema}/ under web/public/. */
export const PUBLISHED = join(REPO, "web/public", dataPath());
/** Their index, or null before `npm run assets`. */
export function publishedIndex(): DataIndex | null {
  const f = join(PUBLISHED, "index.json");
  return existsSync(f) ? JSON.parse(readFileSync(f, "utf8")) : null;
}
/** A published file by its name in the index. */
export const publishedFile = <T>(file: string): T => JSON.parse(readFileSync(join(PUBLISHED, file), "utf8")) as T;
const readings = new Map<string, Readings>();
/** The published readings of a layout, put together as the reader does. */
export function publishedReadings(layout = "madinah15"): Readings {
  let r = readings.get(layout);
  if (!r) {
    need(join(PUBLISHED, "index.json"), "publish the readings with: npm run assets (from web/)");
    readings.set(layout, (r = new Readings(publishedIndex()!, layout, async (file) => publishedFile(file))));
  }
  return r;
}
/** A rāwī's published options catalogue, or null when none is published. */
export function publishedCatalogue(rawi: string, layout = "madinah15"): SlimCatalogue | null {
  const e = publishedIndex()?.layouts[layout].options[rawi];
  return e ? publishedFile<SlimCatalogue>(e.file) : null;
}
export function loadView(rawi: string, page: number): PageView {
  const f = join(need(VIEWS, VIEW_HOW), `${rawi}_p${String(page).padStart(3, "0")}.json`);
  return JSON.parse(readFileSync(need(f, VIEW_HOW), "utf8"));
}
export function viewFiles(): { rawi: string; page: number }[] {
  return readdirSync(need(VIEWS, VIEW_HOW)).flatMap((f) => {
    const m = /^(.+)_p(\d{3})\.json$/.exec(f);
    return m ? [{ rawi: m[1], page: +m[2] }] : [];
  });
}
