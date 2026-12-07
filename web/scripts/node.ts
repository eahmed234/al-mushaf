/** Node-side helpers: the font and the exported page views, read from the repo's build/ and sources/. */
import { readFileSync, readdirSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { Shaper, MADINA } from "../src/shape.ts";
import { DkHarfBuzz } from "../src/dkhb.ts";
import type { PageView } from "../src/layout.ts";
import { packIndexPath, type PackIndex } from "../src/pack.ts";
import type { SlimCatalogue } from "../src/publish.ts";

export const REPO = fileURLToPath(new URL("../../", import.meta.url));
export const FONT = join(REPO, "sources/digitalkhatt/digitalkhatt-js/hb-madina.otf");
export const VIEWS = join(REPO, "build/page/madinah15");
export const SHAPES = join(REPO, "build/page/shape");
export const OLD_RENDERER = join(REPO, "tests/fixtures/old_renderer");

export function need(path: string, how: string): string {
  if (!existsSync(path)) {
    throw new Error(`missing ${path}\n  ${how}`);
  }
  return path;
}
export const FONT_HOW = "fetch it with: python3 tools/fetch_sources.py (from the repo root)";
export const VIEW_HOW = "export the page views with: .venv/bin/python -m render.page --pages 1-604 --shape-dump";

export function fontBytes(): Uint8Array {
  return readFileSync(need(FONT, FONT_HOW));
}
/** DigitalKhatt's own HarfBuzz build (a trial; build/print_sheets/justify/dk_hb/). */
export const DK_HB_WASM = join(REPO, "sources/digitalkhatt/hbwasm-be4e771/hb.wasm");
/** The shaper. TRIAL: with HB_ENGINE=dk in the environment, words are shaped by DigitalKhatt's hb.wasm (dkhb.ts);
 *  without it (the default) by stock harfbuzzjs, exactly as before. */
export async function loadShaper(): Promise<Shaper> {
  const font = fontBytes();
  if (process.env.HB_ENGINE === "dk") {
    const engine = await DkHarfBuzz.load(readFileSync(need(DK_HB_WASM, "see tools/sources.tsv digitalkhatt-hb-wasm")), font);
    return Shaper.load(font, MADINA, engine);
  }
  if (process.env.HB_ENGINE) throw new Error(`HB_ENGINE=${process.env.HB_ENGINE}: only "dk" (or unset)`);
  return Shaper.load(font, MADINA);
}
/** The published pack folder (`npm run assets`), pack/v{PACK_SCHEMA}/ under web/public/. */
export const PUBLISHED_PACKS = join(REPO, "web/public", packIndexPath().replace(/\/index\.json$/, ""));
/** The published index, or null before `npm run assets`. */
export function publishedIndex(): PackIndex | null {
  const f = join(PUBLISHED_PACKS, "index.json");
  return existsSync(f) ? JSON.parse(readFileSync(f, "utf8")) : null;
}
/** A rāwī's published options catalogue, or null when none is published. */
export function publishedCatalogue(rawi: string): SlimCatalogue | null {
  const e = publishedIndex()?.options[rawi];
  return e ? JSON.parse(readFileSync(join(PUBLISHED_PACKS, e.file), "utf8")) : null;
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
