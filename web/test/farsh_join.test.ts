/** Schema 5: a farsh word is marked by its letters that differ from Ḥafṣ's (`diff`, drawn in the farsh colour), with a
 *  dashed bar only where none differs; and a coloured letter's entry stroke (the previous glyph's connector,
 *  `exitEnd`) takes the letter's colour (`DrawGlyph.join`). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { join } from "node:path";
import { exitEnd, joinColours, layoutPage, outlinePolys, verticalCut, yaHeadEnd, type Item, type PageView } from "../src/layout.ts";
import { madinaGeometry } from "../src/justify.ts";
import { toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView, VIEWS } from "../scripts/node.ts";

const shaper = await loadShaper();
const geom = madinaGeometry(1040, shaper.upem);
const word = (it: Partial<Extract<Item, { t: "word" }>> & { slot: string; text: string | null }): Item => ({ t: "word", ...it });
/** A one-line view of the given items (schema 5, no rules unless given). */
function view(items: Item[], rules: PageView["rules"] = []): PageView {
  const v = loadView("hafs", 3);
  return { ...v, lines: [{ n: 1, type: "text", items }], rules, notes: [] } as PageView;
}
const glyphsOf = (dl: ReturnType<typeof layoutPage>, slot: string) => dl.glyphs.filter((g) => g.slot === slot);
const dashed = (dl: ReturnType<typeof layoutPage>) => dl.decorations.filter((d) => d.kind === "bar" && d.dash).length;

test("a farsh word's diff letters take the farsh colour and draw no bar; with no diff, a dashed bar", () => {
  // Yaʿqūb's تَرۡجِعُونَ 2:28:13 against Ḥafṣ's تُرۡجَعُونَ: the tāʾ and the jīm differ
  const it = word({ slot: "2:28:13", text: "تَرۡجِعُونَ", hafs: "تُرۡجَعُونَ", farsh: true, diff: [[0, 2], [4, 6]] });
  const dl = layoutPage(shaper, view([it]), { style: SLICE_STYLE, geometry: geom });
  const cols = glyphsOf(dl, "2:28:13").map((g) => g.colour);
  assert.ok(cols.includes(SLICE_STYLE.farsh) && cols.includes(SLICE_STYLE.ink), cols.join(" "));
  assert.equal(dashed(dl), 0);
  // broken input: the same word without its diff (schema 4's flag alone) is a bar and no coloured letter
  const { diff: _d, ...bare } = it as Extract<Item, { t: "word" }>;
  const dl4 = layoutPage(shaper, view([bare]), { style: SLICE_STYLE, geometry: geom });
  assert.equal(dashed(dl4), 1);
  assert.ok(glyphsOf(dl4, "2:28:13").every((g) => g.colour === SLICE_STYLE.ink));
  // marks off: neither
  const off = layoutPage(shaper, view([it]), { style: SLICE_STYLE, geometry: geom, marks: false });
  assert.equal(dashed(off), 0);
  assert.ok(glyphsOf(off, "2:28:13").every((g) => g.colour === SLICE_STYLE.ink));
});

test("joinColours: a coloured letter joined to a differently coloured dual-joining letter before it", () => {
  const cps = Array.from("عَلَيۡهِمُۥٓ");  // ع َ ل َ ي ۡ ه ِ م ُ ۥ ٓ
  const c = "#008c8f";
  const at: (string | undefined)[] = [];
  for (let k = 8; k < cps.length; k++) at[k] = c;   // the mīm and its ṣilah coloured
  assert.deepEqual([...joinColours(cps, at)], [[6, c]]);   // the hāʾ before it carries the join
  // broken inputs: the same colour on both letters, or a right-joining letter before (dāl): no join
  at[6] = c;
  assert.deepEqual([...joinColours(cps, at)], [[4, c]]);   // the hāʾ coloured too: its join moves to the yāʾ
  const d = Array.from("دَمُ");
  assert.equal(joinColours(d, [undefined, undefined, c, c]).size, 0);
  // a letter that joins nothing (the ṣilah's small wāw) takes no join either
  const w = Array.from("هُۥ");
  assert.equal(joinColours(w, [undefined, undefined, c]).size, 0);
});

test("exitEnd: the medial hāʾ's connector ends before its loop; a glyph with no thin stroke at its origin has none", () => {
  const hah = shaper.shapeWord("عَلَيۡهِمُ").glyphs.find((g) => g.cl === 6)!;   // the hāʾ
  const e = exitEnd(shaper, hah.g);
  assert.ok(e > 30 && e < 120, `hāʾ connector ends at ${e}`);
  // broken input: an alif, whose ink at its origin is its upright, not a thin baseline stroke
  const alif = shaper.shapeWord("ا").glyphs[0];
  assert.equal(exitEnd(shaper, alif.g), 0);
});

test("a letter's dots keep its colour where the next letter is coloured, and the cut takes the stroke alone", () => {
  // the alif after a tāʾ (Abū Jaʿfar's تَاوِيلُ 12:100:11) and the mīm after one (كُنتُمُۥ 12:43:22): feedback, 2026-12-17
  for (const [slot, text, diff] of [["12:100:11", "تَاوِيلُ", [2, 3]], ["12:43:22", "كُنتُمُۥ", [5, 8]], ["12:5:2", "يَٰبُنَيِّ", [7, 10]]] as const) {
    const dl = layoutPage(shaper, view([word({ slot, text, hafs: text, farsh: true, diff: [[...diff]] })]), { style: SLICE_STYLE, geometry: geom });
    const at = shaper.shapeWord(text).glyphs, dots = new Set(at.filter((g) => g.ax === 0).map((g) => g.g));
    const gs = glyphsOf(dl, slot);
    assert.ok(gs.some((g) => g.colour === SLICE_STYLE.farsh), slot);
    for (const g of gs) if (g.join) assert.ok(!dots.has(g.g), `${slot}: a sign of the letter is cut in two`);
    // one join: into the mīm, and the yāʾ's head on the nūn's glyph; none into the alif
    assert.equal(gs.filter((g) => g.join).length, slot === "12:100:11" ? 0 : 1, slot);
    // the broken input: the dots' own glyph passes for a stroke (its ink starts at its origin, low and thin)
    const before = at.find((g) => g.cl === diff[0] - 2 && g.ax === 0)!;
    assert.ok(exitEnd(shaper, before.g) > 0, slot);
  }
  // up to the cut the outline is the stroke alone (nothing over 130 units up); a step further it is the tooth
  const ta = shaper.shapeWord("تَاوِيلُ").glyphs.find((g) => g.cl === 0 && g.ax > 0)!;
  const e = exitEnd(shaper, ta.g), polys = outlinePolys(shaper.glyphCommands(ta.g));
  for (let x = 0; x <= e; x++) assert.ok(verticalCut(polys, x)[1] <= 130, `${x}`);
  assert.ok(verticalCut(polys, e + 10)[1] > 130);
});

test("a final yāʾ's head is coloured with it up to the tooth before; a plain tooth has no such head", () => {
  const gs = shaper.shapeWord("يَٰبُنَيِّ").glyphs, nun = gs.find((g) => g.cl === 5 && g.ax > 0)!, ba = gs.find((g) => g.cl === 3 && g.ax > 0)!;
  assert.equal(exitEnd(shaper, nun.g), 0);
  const e = yaHeadEnd(shaper, nun.g), [, , x1] = shaper.inkBounds(nun.g);
  assert.ok(e > 100 && e < x1, `${e}`);
  assert.equal(yaHeadEnd(shaper, ba.g), 0);   // the broken input: the bāʾ in the word's middle
});

const has = (rawi: string, page: number) => existsSync(join(VIEWS, `${rawi}_p${String(page).padStart(3, "0")}.json`));
test("on Warsh's page 3 every marked mīm of a ṣilah after a hāʾ gets its join, clipped in the SVG", { skip: !has("warsh", 3) && "no warsh_p003.json" }, () => {
  const v = loadView("warsh", 3);
  assert.equal(v.schema, 5);
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
  const joins = dl.glyphs.filter((g) => g.join);
  // عَلَيۡهِمُۥٓ 2:6:5 and ءَأَنذَرۡتَهُمُۥٓ 2:6:6: the hāʾ before the coloured mīm
  for (const slot of ["2:6:5", "2:6:6"]) {
    const j = joins.find((g) => g.slot === slot);
    assert.ok(j && j.join!.colour !== j.colour && j.join!.x > j.x, slot);
  }
  const svg = toSVG(dl, shaper);
  assert.equal((svg.match(/<clipPath /g) ?? []).length, 2 * joins.length);
  // every join's colour is the colour of a glyph of the same word (the letter it leads into)
  for (const g of joins) assert.ok(dl.glyphs.some((h) => h.slot === g.slot && h !== g && h.colour === g.join!.colour), g.slot!);
});
