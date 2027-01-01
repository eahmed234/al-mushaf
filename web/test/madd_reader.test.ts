/** The madd signs in the reader (src/madd_reader.ts, src/reader.ts): the path a page takes (where its signs sit → `maddView` →
 *  `layoutPage` with the ṭūl sign and the madd bars off), beside the page drawn without it. Needs
 *  build/pack and build/madd_data (`./mushaf build`). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { layoutPage, type DrawList } from "../src/layout.ts";
import { madinaGeometry } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { catalogueLabeller } from "../src/labels.ts";
import { slimCatalogue } from "../src/publish.ts";
import { changedSlots, defaultView } from "../src/pack.ts";
import { decodeHash, encodeHash } from "../src/options.ts";
import { MADD_CATS } from "../src/madd.ts";
import { KEY_SIGNS, KEY_SQUARES, lengthNames, maddBarSlots, squareSlots, type MaddShown } from "../src/madd_reader.ts";
import { loadShaper, REPO } from "../scripts/node.ts";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { BUILT_WHY, builtMadd, readerPage } from "./madd_built.ts";

const skip = !builtMadd() && BUILT_WHY;
const PAGES = [3, 77, 497];
const cat = (rawi: string) => slimCatalogue(JSON.parse(readFileSync(join(REPO, "build/pack/options", `${rawi}.json`), "utf8")));

/** The page drawn as the reader draws it: `layoutPage` with the reader's options and, added, what the madd path says; a view
 *  given with no layout options of that path is drawn with none (the bars, no signs). */
async function draw(rawi: string, shown: { view: MaddShown["view"]; layout?: Partial<MaddShown["layout"]> }, view = shown.view): Promise<DrawList> {
  const shaper = await loadShaper();
  return layoutPage(shaper, view, { style: SLICE_STYLE, geometry: madinaGeometry(1040, shaper.upem), marks: true, label: catalogueLabeller(cat(rawi)), ruku: false, legend: false, ...shown.layout });
}
const madBars = (dl: DrawList) => dl.decorations.filter((d) => d.kind === "bar" && MADD_CATS.has(d.label.split(":")[0]));
const signs = (dl: DrawList) => dl.glyphs.filter((g) => g.maddB && g.path);

test("Warsh p3, p77, p497: the data, maddView and layoutPage give the signs and no madd bar; the page without them has the bars", { skip }, async () => {
  for (const p of PAGES) {
    const r = readerPage("warsh", p);
    const on = await draw("warsh", r.madd);
    const off = await draw("warsh", { view: r.view });
    assert.ok(signs(on).length > 0, `page ${p}: no ṭūl sign`);
    assert.equal(madBars(on).length, 0, `page ${p}: a madd bar is drawn with the signs on`);
    assert.ok(madBars(off).length > 0, `page ${p}: the page as it was has madd bars`);
    // (page 3 and 77 hold ṭūl places at the default; the sign count is the data's, never a guess)
    assert.equal(signs(on).length, r.madd.placed.filter((x) => x.form === "B").length, `page ${p}`);
    // broken input: the options without the madd kinds' bars off keep the bars (the check above has teeth)
    const keep = await draw("warsh", { ...r.madd, layout: { maddSign: r.madd.layout.maddSign } });
    assert.ok(madBars(keep).length > 0, `page ${p}`);
  }
});

test("the reader's consumers: the highlight of changed words reads the resolved view, not the drawn one; the words that had madd bars stay tappable", { skip }, async () => {
  const r = readerPage("warsh", 77);
  const base = defaultView(r.pack);
  assert.equal(changedSlots(base, r.view).size, 0);
  // (the drawn view differs from the default's in each word whose maddah moved: using it would tint them all)
  assert.ok(changedSlots(base, r.madd.view).size > 0);
  const tap = maddBarSlots(r.madd.view);
  assert.ok(tap.size > 0);
  assert.deepEqual([...tap].sort(), [...maddBarSlots(r.view)].sort());
  // every word with a drawn sign is among them, but where the sign is of a length no rule of the word names (the lāzim's: no rule, no bar)
  // or the word has its marks in colour (the ṣilah's)
  const marked = new Set(r.madd.view.lines.flatMap((l) => (l.type === "text" ? l.items : [])).flatMap((i) => (i.t === "word" && i.marks?.length ? [i.slot] : [])));
  for (const x of r.madd.placed) if ((x.form === "A" || x.form === "B") && x.cat !== "madd_lazim") assert.ok(tap.has(x.slot) || marked.has(x.slot), x.slot);
  // and so is every word with a square, which had no bar (NO_BAR in engine/src/page.rs); the page without signs has none
  const sq = squareSlots(await draw("warsh", r.madd));
  assert.ok(sq.size > 0);
  assert.deepEqual([...sq].sort(), r.madd.view.lines.flatMap((l) => (l.type === "text" ? l.items : [])).flatMap((i) => (i.t === "word" && (i.thick || i.thin) ? [i.slot] : [])).sort());
  assert.ok([...sq].some((s) => !tap.has(s)), "the squares add no word of their own");
  assert.equal(squareSlots(await draw("warsh", { view: r.view })).size, 0);
  // broken input: a view with no rules has no madd bars
  assert.equal(maddBarSlots({ ...r.view, rules: [] }).size, 0);
});

test("the key names the three signs by the catalogue's own length names", { skip }, () => {
  const names = lengthNames(cat("warsh").keys, { qasr: 1, tawassut: 2, tul: 3, ishba: 3 });
  assert.deepEqual([...names.keys()], [1, 2, 3]);
  assert.match(names.get(1)!, /^qaṣr/);
  assert.match(names.get(2)!, /^tawassuṭ/);
  assert.match(names.get(3)!, /^ṭūl/);
  assert.deepEqual(KEY_SIGNS.map((k) => k.alifs), [1, 2, 3]);
  assert.deepEqual(KEY_SQUARES.map((k) => k.how.split(",")[0]), ["full square: taghlīẓ", "empty square: tarqīq"]);
  // al-Sūsī's first such key is his idghām's ("qaṣr", "madd, 3 alifs"): the one that numbers each is taken, for every rāwī alike
  const of = (r: string) => [...lengthNames(cat(r).keys, { qasr: 1, tawassut: 2, ishba: 3 }).values()];
  assert.deepEqual(of("susi"), of("hafs"));
  assert.ok(of("susi").every((t, i) => t.includes(String(i + 1))), of("susi").join(" | "));
  // broken input: a key set with no label for a length names none of them (no half a legend)
  assert.equal(lengthNames([{ labels: { qasr: { en: "qaṣr" } } }], { qasr: 1, tawassut: 2, tul: 3 }).size, 0);
  assert.equal(lengthNames(cat("warsh").keys, { qasr: 1, tawassut: 2 }).size, 0);
});

test("no setting turns the signs off: an old link that did opens the page as any other, and none is written", () => {
  const none = () => undefined;
  assert.deepEqual(decodeHash("#r=warsh&p=3&madd=0", none), decodeHash("#r=warsh&p=3", none));
  assert.doesNotMatch(encodeHash({ rawi: "warsh", page: 3, choice: {}, marks: false, ruku: true }, none), /madd/);
  // (a field that does mean something is not passed over)
  assert.notDeepEqual(decodeHash("#r=warsh&p=3&m=0", none), decodeHash("#r=warsh&p=3", none));
  assert.doesNotMatch(readFileSync(new URL("../index.html", import.meta.url), "utf8"), /id="madd(-row|-sub)?"/);
});
