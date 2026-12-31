/**
 * The Indo-Pak pause signs on a page (src/pausesigns.ts; test/corpus_units.ts, units `pauses` and `pauses13_indopak`, `pauses16_indopak`, `pauses15_indopak`): each
 * sign of the table (data/layout/pause_indopak13.json) that belongs to a word of the page is drawn, once, in its place, and no
 * other; none lies on a letter; and a line with one at its end is still filled.
 */
import assert from "node:assert/strict";
import { join } from "node:path";
import { layoutPage, pauseCollisions, type DrawList, type FitLine, type PageView } from "../src/layout.ts";
import { PAUSE_SIGN_NAMES, type PauseSignName } from "../src/pause_shapes.ts";
import { table } from "../src/pause_table.ts";
import { withPauseSigns, type PauseTable } from "../src/pausesigns.ts";
import { pauseGroupGlyph } from "../src/shape.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { sections, SectionsFailed } from "./sections.ts";
import { spacedFrom, type ViewCtx } from "./fits.ts";
import { rawiOf } from "../src/ruwat.ts";

export const withTable = (v: PageView): PageView => withPauseSigns(v, table);

/** The glyphs the page's signs should be, in the page's order: read off the table and the engine's own view, apart from
 *  `withPauseSigns`. */
export function wanted(v: PageView, t: PauseTable): { slot: string; g: number }[] {
  // the page as one row of words and circles
  const row = v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).flatMap((it) =>
    it.t === "ayah" ? [null] : it.t === "word" && (it.text ?? it.hafs) != null ? [it.slot.replace(/[a-h]$/, "")] : []);
  const out: { slot: string; g: number }[] = [];
  row.forEach((slot, k) => {
    if (slot === null || row[k + 1] === slot) return;
    const circle = k + 1 < row.length && row[k + 1] === null;
    const names = ((t.words[slot] ?? "") + " " + (t.ends[slot] ?? "")).trim().split(" ").filter((n) => n && !(circle && n === "five") && !(rawiOf(v.rawi) !== "hafs" && t.hafs_only.includes(n)));
    if (names.length) out.push({ slot, g: pauseGroupGlyph(names.map((n) => String.fromCodePoint(PAUSE_SIGN_NAMES[n as PauseSignName])).join(""), circle ? "row" : "column") });
  });
  return out;
}

export interface PauseContribution { columns: number; rows: number; tails: number; near: number }

/** `drawn`: the view with its signs, in the script it is drawn in. `unmarked`: its layout with the marks off at the even pitch
 *  (view_checks.ts `layoutUnmarked`), where another check of it has made it. */
export function checkPauses(c: Pick<ViewCtx, "shaper" | "geom">, engine: PageView, drawn: PageView, fitLine?: FitLine, unmarked?: () => DrawList): PauseContribution {
  const S = sections(), out: PauseContribution = { columns: 0, rows: 0, tails: 0, near: 0 }, at = `${drawn.rawi} p${drawn.page}`;
  const opt = { style: SLICE_STYLE, geometry: c.geom, marks: false, ...(fitLine ? { fitLine } : {}) };
  const dl = spacedFrom(c.shaper, drawn, opt, unmarked ? unmarked() : layoutPage(c.shaper, drawn, opt)), signs = dl.glyphs.filter((g) => g.mark === "pause");
  S.run("table", () => {
    const want = wanted(engine, table);
    assert.deepEqual(signs.map((g) => g.g), want.map((w) => w.g), `${at}: the signs drawn are not the table's`);
    out.rows = signs.filter((g) => g.slot === null).length;
    out.columns = signs.length - out.rows;
  });
  S.run("letters", () => {
    // each of a line's signs against the line's own letters, by their boxes; between two lines: view_checks.ts `clear`
    for (const l of dl.lines) {
      const hits = pauseCollisions(c.shaper, { glyphs: dl.glyphs.slice(...l.glyphs), scale: dl.scale });
      out.near += hits.length;
      const on = hits.filter((h) => h.dist < TOUCH);
      assert.deepEqual(on.map((h) => `${h.slot} on ${h.other}: ${h.dist.toFixed(0)}`), [], `${at} line ${l.n}`);
    }
  });
  S.run("full", () => {
    // as full as without any sign (a sūrah's last line may be short): laid out so only where a line is not filled
    let plain: DrawList | undefined;
    dl.lines.forEach((l, k) => {
      if (l.tail) out.tails++;
      const left = l.target - (l.tail ?? 0) - l.width;
      if (l.type !== "text" || Math.abs(left) < 1) return;
      const p = (plain ??= layoutPage(c.shaper, bare(drawn), opt)).lines[k];
      assert.ok(left > 0 && left < p.target - p.width + 1, `${at} line ${l.n}: ${left.toFixed(0)} units not filled`);
    });
  });
  if (S.fails.length) throw new SectionsFailed(S.fails);
  return out;
}
/** Font units: a sign's box nearer than this to a letter's of its line is on it. */
const TOUCH = 20;
const bare = (v: PageView): PageView => ({
  ...v, lines: v.lines.map((l) => (l.type === "text" ? { ...l, items: l.items.map((it) => (it.t === "word" || it.t === "ayah" ? { ...it, pause: undefined } : it)) } : l)),
});
