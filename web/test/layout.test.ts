/** Layout invariants over every exported page view.
 *  The per-view assertions (test/view_checks.ts) run once over the whole corpus, each view laid out once per set of
 *  options and every assertion made on that layout (test/corpus.ts, unit `views`, on worker threads, with a pass
 *  cache); the tests here read the totals and fail on any view that failed its section. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { drawnItem, layoutPage, LINE_END_PAUSE, lineRuns, naturalWidth, pieces, SHARED_LINE, sliceGeometry } from "../src/layout.ts";
import { toSVG } from "../src/paint.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH } from "../src/justify.ts";
import { readerGeometry } from "../src/setting.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView } from "../scripts/node.ts";
import { noFailures, signsOver, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";
import { inkHeld } from "./registers.ts";
import { SectionsFailed } from "./sections.ts";
import { checkView, items, undrawn, unshown } from "./view_checks.ts";

const shaper = await loadShaper();
const geom = sliceGeometry(0.05, shaper.upem);

pageTest("every word item yields glyphs; every cp mark range colours a glyph", async (t) => {
  const r = await usable("views");
  noFailures(r, "words");
  t.diagnostic(`${r.items} views, ${total(r, (c) => c.views.words)} word items, ${total(r, (c) => c.views.ranges)} mark ranges`);
});

pageTest("every differing rule of every view is shown: by a letter or sign in its colour, by a bar, or by a line under a letter", async () => {
  noFailures(await usable("views"), "shown");
});

pageTest(`every page of every rāwī: each sign over a letter once, over its word, clear of the line's ink`, async (t) => t.diagnostic(`${await signsOver("views")} signs`));

pageTest("every page of every rāwī: at a line's end a pause sign follows its word, at its height, clear and inside the text's edge", async (t) => {
  const r = await usable("views");
  noFailures(r, "line_end");
  const n = total(r, (c) => c.views.atEnd);
  assert.ok(n > 10000, `${n} line ends`);
  t.diagnostic(`${n} line ends`);
  // broken inputs (Ḥafṣ, p. 3): the sign over the word's end, and no room kept for it
  const v = loadView("hafs", 3), ctx = { shaper, geom: readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH), fontSha: v.font.sha256 };
  const fails = () => { try { checkView(ctx, v); return ""; } catch (e) { assert.ok(e instanceof SectionsFailed); return e.fails.filter((f) => f.startsWith("line_end:")).join("\n"); } };
  assert.equal(fails(), "");
  for (const [flag, want] of [["after", /not after its word/], ["room", /past the text's edge/]] as const) {
    LINE_END_PAUSE[flag] = false;
    try { assert.match(fails(), want, flag); } finally { LINE_END_PAUSE[flag] = true; }
  }
});

test("undrawn: a rule under a later rule's colour is named; a differing rule left in ink is a fault", () => {
  const v = loadView("duri_abuamr", 6);
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
  const u = undrawn(v, dl);
  assert.ok(u.length > 0 && u.every((x) => x.under !== null), JSON.stringify(u));   // 2:31:12: the munfaṣil under the isqāṭ
  // broken input: the layout leaves a drawn differing rule's letters without their rule
  const r = dl.glyphs.find((g) => g.rule !== undefined)!.rule!;
  const broken = { ...dl, glyphs: dl.glyphs.map((g) => (g.rule === r ? { ...g, rule: undefined } : g)) };
  assert.ok(undrawn(v, broken).some((x) => x.under === null && x.where.includes(`rule ${r} `)));
});

test("shown: a rule under a later rule's colour on its only letter has a line under it; without the line the check fails", () => {
  const v = loadView("duri_abuamr", 6), ctx = { shaper, geom: readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH), fontSha: v.font.sha256 };
  const fails = () => { try { checkView(ctx, v); return ""; } catch (e) { assert.ok(e instanceof SectionsFailed); return e.fails.filter((f) => f.startsWith("shown:")).join("\n"); } };
  assert.equal(fails(), "");
  SHARED_LINE.on = false;
  try { assert.match(fails(), /2:31:12 rule \d+ \(munfasil\) is shown by nothing/); } finally { SHARED_LINE.on = true; }
});

pageTest("rules that differ and aren't placed get a bar; farsh words with no differing letter a dashed bar; marks off draws neither", async () => {
  const r = await usable("views");
  noFailures(r, "bars", "bars_off");
});

test("a line's natural width is the sum of its runs (Ḥafṣ, Warsh, al-Sūsī, page 19)", () => {
  const sp = shaper.shapeWord(" ").advance;
  for (const rawi of ["hafs", "warsh", "susi"]) {
    const v = loadView(rawi, 19);
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
    assert.deepEqual(dl.lines.map((l) => l.naturalWidth), v.lines.map((l) => naturalWidth(lineRuns(shaper, l), sp)));
  }
});

test("tas-hīl dot letter: placed at the reference values of test/dot_reference.json", (t) => {
  let seen = 0;
  for (const rawi of ["ibn_wardan", "ibn_jammaz"]) {
    const v = loadView(rawi, 19);
    const i0 = items(v).find((i) => i.t === "word" && i.slot === "2:122:2");
    const it = i0 && i0.t === "word" ? drawnItem(i0) : i0;
    assert.ok(it && it.t === "word" && it.text && it.text.includes("\u06ec") && it.dot?.length, `${rawi} 2:122:2 has the dot letter`);
    const ref = JSON.parse(readFileSync(new URL("./dot_reference.json", import.meta.url), "utf8"));
    const r = ref[it.text!];
    assert.ok(r, "reference for this text (test/dot_reference.json)");
    const got = pieces(shaper, it.text!, undefined, undefined, it.dot);
    // without the view's dot ranges the letter is shaped as written (a tatweel), not as a dot
    assert.notDeepEqual(pieces(shaper, it.text!).pieces.map((q) => q.g), got.pieces.map((q) => q.g));
    assert.ok(Math.abs(got.advance - r.advance) < 1e-6, `advance ${got.advance} vs ${r.advance}`);
    assert.equal(got.pieces.length, r.pieces.length);
    got.pieces.forEach((p, k) => {
      const [g, x, y, sc, ch, cl] = r.pieces[k];
      assert.deepEqual([p.g, p.ch, p.letter, p.scale], [g, ch, cl, sc], `piece ${k}`);
      assert.ok(Math.abs(p.x - x) < 1e-6 && Math.abs(p.y - y) < 1e-6, `piece ${k} at ${p.x},${p.y} vs ${x},${y}`);
    });
    seen++;
  }
  t.diagnostic(`${seen} words`);
});

test("SVG paints every glyph", () => {
  const v = loadView("warsh", 19);
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
  const svg = toSVG(dl, shaper);
  const drawn = dl.glyphs.filter((g) => shaper.glyphPath(g.g));
  // a glyph with a join (its connector in the next letter's colour) is drawn as two clipped halves
  assert.equal(svg.split("<use ").length - 1, drawn.length + drawn.filter((g) => g.join).length);
});

pageTest("schema 5, the font block matches the font the shaper has", async () => {
  noFailures(await usable("views"), "schema5");
});

pageTest("āyah ends are drawn from the view's text; every line type is laid out; no pause sign stands before one", async (t) => {
  const r = await usable("views");
  noFailures(r, "ayah");
  // (the places where a rāwī's āyah ends on a word with a sign of the Kūfī count's: not one of the check's places missing)
  assert.ok(total(r, (c) => c.views.unsigned) > 200);
  const kinds: Record<string, number> = {};
  for (const c of Object.values(r.contrib)) for (const [k, n] of Object.entries(c.views.kinds as Record<string, number>)) kinds[k] = (kinds[k] ?? 0) + n;
  t.diagnostic(JSON.stringify(kinds));
});

test("centred lines: page 1 and the basmalah are centred on the page; full lines start at the right margin", () => {
  const v1 = loadView("hafs", 1);
  const dl = layoutPage(shaper, v1, { style: SLICE_STYLE, geometry: geom, marks: false });
  const mid = geom.width / 2;
  for (const l of dl.lines.slice(1)) assert.ok(Math.abs((l.x0 + l.x1) / 2 - mid) < 1e-6, `p1 line ${l.n}`);
  const v = loadView("hafs", 106);
  const d2 = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, marks: false });
  const bas = d2.lines.find((l) => l.type === "basmalah")!;
  assert.ok(Math.abs((bas.x0 + bas.x1) / 2 - mid) < 1e-6);
  for (const l of d2.lines.filter((l) => l.type === "text")) assert.equal(l.x1, geom.width - geom.marginRight);
  const name = v.lines.find((l) => l.type === "surah_header");
  assert.ok(name && name.type === "surah_header" && name.name, "p106 header has a name");
  assert.ok(d2.glyphs.some((g) => g.slot === null && g.y < d2.lines[6].y && g.y > d2.lines[4].y), "the name is drawn in the band");
});

pageTest("verseOf: a word's verse in the view's own numbering (the next āyah end of its sūrah, or the last one + 1 over the page)", async () => {
  noFailures(await usable("views"), "verseOf");
});

pageTest("schema 3 signs: a ḥizb run before its word, the sajdah sign drawn back, one sajdah line per run of overline words", async (t) => {
  const r = await usable("views");
  noFailures(r, "signs");
  const hizb = total(r, (c) => c.views.hizb), sajdah = total(r, (c) => c.views.sajdah), rules = total(r, (c) => c.views.rules), overWords = total(r, (c) => c.views.overWords);
  t.diagnostic(`${hizb} ḥizb items, ${sajdah} sajdah signs, ${overWords} overline words in ${rules} lines`);
  assert.ok(hizb > 0 && sajdah > 0 && rules > 0);
});

pageTest("the quarters of the juzʾ: each of the ninety words is drawn once in every rāwī's margin, on the line of the word before it", async () => {
  const r = await usable("views");
  noFailures(r, "quarters");
  // (broken input: a page whose word is left out or set elsewhere fails in corpus.test.ts; here, a quarter no page holds)
  assert.equal(total(r, (c) => c.quarters.n), 90 * (r.items / 604));
});

for (const id of ["views"])
  pageTest(`every page (${id}): no two inks of different runs touch but where ink_open.json has it`, async (t) => t.diagnostic(`${await inkHeld(id)} places`));
