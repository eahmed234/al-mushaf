/** Node-side helpers: the font and the exported page views, read from the repo's build/ and sources/. */
import { readFileSync, readdirSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { Shaper, MADINA } from "../src/shape.ts";
import type { PageView } from "../src/layout.ts";

export const REPO = fileURLToPath(new URL("../../", import.meta.url));
export const FONT = join(REPO, "sources/digitalkhatt/digitalkhatt-js/hb-madina.otf");
export const VIEWS = join(REPO, "build/page/madinah15");
export const SHAPES = join(REPO, "build/page/shape");
export const SLICE = join(REPO, "build/render_slice");

export function need(path: string, how: string): string {
  if (!existsSync(path)) {
    throw new Error(`missing ${path}\n  ${how}`);
  }
  return path;
}
export const FONT_HOW = "fetch it with: python3 tools/fetch_sources.py (from the repo root)";
export const VIEW_HOW = "export the page views with: PYTHONPATH=.:../mushaf ../mushaf/.venv/bin/python -m render.page --page 3 19 --all --shape-dump";

export function fontBytes(): Uint8Array {
  return readFileSync(need(FONT, FONT_HOW));
}
export function loadShaper(): Promise<Shaper> {
  return Shaper.load(fontBytes(), MADINA);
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
