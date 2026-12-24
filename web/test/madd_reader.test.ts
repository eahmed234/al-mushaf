/** The madd signs in the reader (src/madd_reader.ts, src/demo.ts): the path a page takes (the madd data → `maddView` →
 *  `layoutPage` with the ṭūl sign and the madd bars off), and that every other case draws the page as it was drawn before
 *  there were any signs. Needs build/pack and build/madd_data (`python -m render.madd_data build`). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { layoutPage, type DrawList } from "../src/layout.ts";
import { madinaGeometry } from "../src/justify.ts";
import { toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { catalogueLabeller } from "../src/labels.ts";
import { slimCatalogue } from "../src/publish.ts";
import { changedSlots, defaultView } from "../src/pack.ts";
import { decodeHash, encodeHash } from "../src/options.ts";
import { MADD_CATS } from "../src/madd.ts";
import { MaddData } from "../src/madd_data.ts";
import { KEY_SIGNS, KEY_SQUARES, lengthNames, maddBarSlots, maddNotice, maddShown, squareSlots, type MaddShown } from "../src/madd_reader.ts";
import { loadShaper, REPO } from "../scripts/node.ts";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { BUILT_WHY, builtMadd, readerPage, servedMadd } from "./madd_built.ts";

const skip = !builtMadd() && BUILT_WHY;
const PAGES = [3, 77, 497];
const cat = (rawi: string) => slimCatalogue(JSON.parse(readFileSync(join(REPO, "build/pack/options", `${rawi}.json`), "utf8")));

/** The page drawn as the reader draws it: `layoutPage` with the reader's options and, added, what the madd path says. */
async function draw(rawi: string, shown: MaddShown, view = shown.view): Promise<DrawList> {
  const shaper = await loadShaper();
  return layoutPage(shaper, view, { style: SLICE_STYLE, geometry: madinaGeometry(1040, shaper.upem), marks: true, label: catalogueLabeller(cat(rawi)), ruku: false, legend: false, ...shown.layout });
}
const madBars = (dl: DrawList) => dl.decorations.filter((d) => d.kind === "bar" && MADD_CATS.has(d.label.split(":")[0]));
const signs = (dl: DrawList) => dl.glyphs.filter((g) => g.maddB && g.path);
/** A draw list as bytes: its JSON and its SVG. */
const bytes = async (dl: DrawList) => JSON.stringify(dl) + (toSVG(dl, await loadShaper()));

test("Warsh p3, p77, p497: the data, maddView and layoutPage give the signs and no madd bar; the page without them has the bars", { skip }, async () => {
  const data = new MaddData(servedMadd("warsh", PAGES).get);
  for (const p of PAGES) {
    const r = await readerPage(data, "warsh", p);
    assert.equal(r.madd.state, "on", `page ${p}`);
    const on = await draw("warsh", r.madd);
    const off = await draw("warsh", maddShown(r.view, null, false), r.view);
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

test("the setting off, data made for another page build, no data for the page or the rāwī, a failed download: the page is as it was, byte for byte", { skip }, async () => {
  const stale = servedMadd("warsh", [3], (_, t) => t.replace(/"base":"[0-9a-f]{16}"/g, '"base":"0000000000000000"'));
  const down: ConstructorParameters<typeof MaddData>[0] = async () => { throw new Error("HTTP 503"); };
  const cases: [string, MaddData, string, number, boolean, string][] = [
    ["setting off", new MaddData(servedMadd("warsh", [3]).get), "warsh", 3, false, "off"],
    ["stale", new MaddData(stale.get), "warsh", 3, true, "stale"],
    ["no data for the page", new MaddData(servedMadd("warsh", [3]).get), "warsh", 77, true, "none"],
    ["no data for the rāwī", new MaddData(servedMadd("warsh", [3]).get), "hafs", 3, true, "none"],
    ["download failed", new MaddData(down), "warsh", 3, true, "failed"],
  ];
  for (const [what, data, rawi, page, on, state] of cases) {
    const r = await readerPage(data, rawi, page, on);
    assert.equal(r.madd.state, state, what);
    assert.equal(r.madd.view, r.view, `${what}: the view itself`);
    assert.deepEqual(r.madd.layout, {}, what);
    // the draw list of today's reader (no madd option at all) and the one through the madd path: the same bytes
    const shaper = await loadShaper();
    const before = layoutPage(shaper, r.view, { style: SLICE_STYLE, geometry: madinaGeometry(1040, shaper.upem), marks: true, label: catalogueLabeller(cat(rawi)), ruku: false, legend: false });
    assert.equal(await bytes(await draw(rawi, r.madd)), await bytes(before), what);
    assert.equal(signs(before).length, 0, what);
  }
  // broken input: the same page with the signs on is not those bytes (the comparison above can fail)
  const r = await readerPage(new MaddData(servedMadd("warsh", [3]).get), "warsh", 3);
  const plain = await readerPage(new MaddData(servedMadd("warsh", [3]).get), "warsh", 3, false);
  assert.notEqual(await bytes(await draw("warsh", r.madd)), await bytes(await draw("warsh", plain.madd)));
});

test("a stale page says so, a page or rāwī with none says nothing, and a failure names the rāwī", () => {
  assert.match(maddNotice("stale", "Warsh")!, /another version of this page of Warsh/);
  assert.match(maddNotice("failed", "Warsh")!, /could not be loaded/);
  for (const s of ["on", "off", "none"] as const) assert.equal(maddNotice(s, "Warsh"), null);
});

test("the reader's consumers: the highlight of changed words reads the resolved view, not the drawn one; the words that had madd bars stay tappable", { skip }, async () => {
  const r = await readerPage(new MaddData(servedMadd("warsh", [77]).get), "warsh", 77);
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
  assert.equal(squareSlots(await draw("warsh", maddShown(r.view, null, false), r.view)).size, 0);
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

test("the link: madd=0 turns the signs off, no field means on, and the on setting leaves the link as it was", () => {
  const none = () => undefined;
  assert.equal(decodeHash("#r=warsh&p=3", none).madd, undefined);   // (an old link: the reader reads undefined as on)
  assert.equal(decodeHash("#r=warsh&p=3&madd=0", none).madd, false);
  assert.equal(decodeHash("#r=warsh&p=3&madd=1", none).madd, true);
  const s = { rawi: "warsh", page: 3, choice: {} };
  assert.equal(encodeHash({ ...s, madd: true }, none), encodeHash(s, none));
  assert.equal(encodeHash({ ...s, madd: false }, none), "#r=warsh&p=3&madd=0");
  assert.equal(decodeHash(encodeHash({ ...s, madd: false, marks: false, ruku: true }, none), none).madd, false);
  // broken input: an encoder that wrote nothing for off would round-trip to on
  assert.notEqual(encodeHash({ ...s, madd: false }, none), encodeHash({ ...s, madd: true }, none));
});
