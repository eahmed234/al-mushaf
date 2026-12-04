/** The sajdah line (schema 3 `overline`), measured on the final draw list: over every exported Ḥafṣ line that has
 *  overline words, with the default fit (scaled, space-tightened and stretched lines alike). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { layoutPage, type DrawList, type Item, type PageView } from "../src/layout.ts";
import { madinaGeometry } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView, viewFiles } from "../scripts/node.ts";

const shaper = await loadShaper();
const geom = madinaGeometry(1040, shaper.upem);
const SIGN = shaper.glyphOf(0x06e9);

/** Ink extent [left, right] px of a word's drawn glyphs, without the sajdah sign. */
function ink(dl: DrawList, slot: string): [number, number] {
  let L = Infinity, R = -Infinity;
  for (const g of dl.glyphs) {
    if (g.slot !== slot || g.g === SIGN) continue;
    const b = shaper.inkBounds(g.g);
    if (b[0] === b[2]) continue;
    const k = g.scale * (g.sx ?? 1);
    L = Math.min(L, g.x + b[0] * k);
    R = Math.max(R, g.x + b[2] * k);
  }
  return [L, R];
}

test("the sajdah line spans its words exactly, on the final draw list, whatever the line's fit", (t) => {
  const views: PageView[] = viewFiles().filter((f) => f.rawi === "hafs").map((f) => loadView("hafs", f.page))
    .filter((v) => v.lines.some((l) => l.type === "text" && l.items.some((i) => i.t === "word" && i.overline)));
  let lines = 0, words = 0, scaled = 0;
  for (const v of views) {
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
    const rules = dl.decorations.filter((d) => d.kind === "rule");
    for (const ln of v.lines) {
      if (ln.type !== "text") continue;
      // runs of consecutive overline words (other items, an āyah end, do not break a run)
      const groups: Extract<Item, { t: "word" }>[][] = [];
      let cur: Extract<Item, { t: "word" }>[] | null = null;
      for (const it of ln.items) {
        if (it.t !== "word") continue;
        if (it.overline) { if (!cur) groups.push((cur = [])); cur.push(it); } else cur = null;
      }
      if (!groups.length) continue;
      lines++;
      const dline = dl.lines.find((x) => x.n === ln.n)!;
      if (dline.xScale !== 1) scaled++;
      const lineRules = rules.filter((d) => d.kind === "rule" && Math.abs(d.y - (dline.y - SLICE_STYLE.overline.y * dl.scale)) < 0.01);
      assert.equal(lineRules.length, groups.length, `p${v.page}:${ln.n}`);
      for (const g of groups) {
        words += g.length;
        const first = dl.words.find((w) => w.slot === g[0].slot)!, last = dl.words.find((w) => w.slot === g[g.length - 1].slot)!;
        const r = lineRules.find((d) => d.kind === "rule" && Math.abs(d.x2 - first.x1) < 1e-6)!;
        assert.ok(r && r.kind === "rule", `p${v.page}:${ln.n} no rule from ${g[0].slot}'s right edge`);
        // left end: the last word's left edge, or the ink edge of its sajdah sign when it ends with one
        const signRight = dl.glyphs.filter((x) => x.slot === last.slot && x.g === SIGN)
          .map((x) => x.x + shaper.inkBounds(x.g)[2] * x.scale * (x.sx ?? 1));
        assert.ok(Math.abs(r.x1 - Math.max(last.x0, ...signRight)) < 1e-6, `p${v.page}:${ln.n} left end`);
        // and the words' own ink lies under the rule, filling it to within a side bearing at each end
        const inks = g.map((w) => ink(dl, w.slot));
        const L = Math.min(...inks.map((x) => x[0])), R = Math.max(...inks.map((x) => x[1]));
        const tol = 0.15 * dl.scale * 1000 * dline.xScale;   // 150 font units
        assert.ok(L >= r.x1 - tol && R <= r.x2 + tol, `p${v.page}:${ln.n} ink [${L.toFixed(1)}, ${R.toFixed(1)}] outside the rule [${r.x1.toFixed(1)}, ${r.x2.toFixed(1)}]`);
        assert.ok(L <= r.x1 + tol && R >= r.x2 - tol, `p${v.page}:${ln.n} ink [${L.toFixed(1)}, ${R.toFixed(1)}] does not fill the rule [${r.x1.toFixed(1)}, ${r.x2.toFixed(1)}]`);
      }
    }
  }
  t.diagnostic(`${views.length} Ḥafṣ views, ${lines} lines with a sajdah line (${scaled} scaled), ${words} overline words`);
  assert.equal(words, 26);
});
