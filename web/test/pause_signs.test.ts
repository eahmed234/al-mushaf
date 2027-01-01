/** The Indo-Pak pause signs (src/pausesigns.ts) in place of the app's own: their outlines are the font's, each stands where the
 *  table and the rāwī's own count put it, on the page (test/corpus.ts, unit `pauses`; test/pause_checks.ts; the pages of the other layouts: pause_lines.test.ts) and
 *  the words beside them are written as the Indo-Pak text writes them. And the 16-line print's own signs in the Madinah set,
 *  on that print's pages (data/layout/pause_darussalam16.json). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { indopakView, stopsAt } from "../src/indopak.ts";
import { END_SIGNS, layoutPage, lineRuns, tailRoom, type DrawList, type Item, type PageView, type Pause } from "../src/layout.ts";
import { pauseCollisions } from "./pause_hits.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH, madinaGeometry, textWidthOf } from "../src/justify.ts";
import { readerGeometry } from "../src/setting.ts";
import { PAUSE_SHAPES, PAUSE_SIGN_NAMES } from "../src/pause_shapes.ts";
import { table } from "../src/pause_table.ts";
import { table as print } from "../src/pause_print16.ts";
import { printBefore, signsBefore, signsShown, usesPrint, withPauseSigns, withPrintSigns, type PrintSigns } from "../src/pausesigns.ts";
import { pauseGroupGlyph } from "../src/shape.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { compare, hafsWords, letters, plain, printWords } from "../scripts/indopak_text.ts";
import { fileText, shapesOf } from "../scripts/pause_shapes.ts";
import { loadIndopak, loadShaper, loadView, REPO } from "../scripts/node.ts";
import { checkView } from "./view_checks.ts";
import { signsOver, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";
import { inkHeld } from "./registers.ts";
import { checkPauses } from "./pause_checks.ts";
import { SectionsFailed } from "./sections.ts";

type Word = Extract<Item, { t: "word" }>;
const madina = await loadShaper(), indopak = await loadIndopak();
const itemsOf = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : []));
const wordsOf = (v: PageView) => itemsOf(v).filter((i): i is Word => i.t === "word" && (i.text ?? i.hafs) != null);
const wordAt = (v: PageView, slot: string) => wordsOf(v).find((w) => w.slot === slot)!;
/** The signs over the circle after a word, null where no circle follows it. */
const circleAfter = (v: PageView, slot: string): Pause | null | undefined => {
  const is = itemsOf(v), n = is[is.findIndex((i) => i.t === "word" && i.slot === slot) + 1];
  return n?.t === "ayah" ? n.pause : null;
};
const N = PAUSE_SIGN_NAMES, chars = (...names: (keyof typeof N)[]) => names.map((n) => String.fromCodePoint(N[n])).join("");

test("the outlines are the IndoPak font's, as scripts/pause_shapes.ts writes them", () => {
  const file = readFileSync(join(REPO, "web/src/pause_shapes.ts"), "utf8"), shapes = shapesOf(indopak);
  assert.equal(file, fileText(shapes));
  // broken input: one number of one outline another
  assert.notEqual(file, fileText({ ...shapes, jim: shapes.jim.replace("M8 ", "M9 ") }));
});

test("several signs are one glyph, the same in both fonts: a column from the lowest up, a row from the right", () => {
  const h = (n: keyof typeof N) => { const [a, b, c, d] = madina.inkBounds(pauseGroupGlyph(chars(n), "column")); return [c - a, d - b]; };
  for (const how of ["column", "row"] as const) {
    const g = pauseGroupGlyph(chars("zay", "jim", "qif", "three"), how), b = madina.inkBounds(g);   // 47:4:20
    assert.deepEqual(b, indopak.inkBounds(g));
    assert.equal(madina.glyphPath(g), indopak.glyphPath(g));
    const sizes = (["zay", "jim", "qif", "three"] as const).map(h), i = how === "row" ? 0 : 1;
    assert.ok(Math.abs(b[2 + i] - b[i] - sizes.reduce((a, s) => a + s[i], 0) - 3 * (how === "row" ? 50 : 30)) < 1, how);
    assert.ok(Math.abs(b[3 - i] - b[1 - i] - Math.max(...sizes.map((s) => s[1 - i]))) < 1, how);
  }
  assert.notEqual(pauseGroupGlyph(chars("zay", "jim"), "column"), pauseGroupGlyph(chars("jim", "zay"), "column"));
  assert.equal(Object.keys(PAUSE_SHAPES).length, Object.keys(N).length);
  // broken inputs: no sign, five of them, one that is not of the set
  for (const bad of ["", chars("ta", "la", "jim", "zay", "sad"), "\u06d7"]) assert.throws(() => pauseGroupGlyph(bad, "row"), /not Indo-Pak pause signs/);
});

test("the signs stand by the rāwī's own count: over his circle, else after the word", () => {
  // Ḥafṣ, p. 3 of the 13-line print: 2:2 with its two pairs of dots
  const hafs = withPauseSigns(loadView("hafs", 2), table);
  assert.deepEqual(wordAt(hafs, "2:2:4").pause?.mark, chars("jim", "sala", "three"));
  assert.deepEqual(circleAfter(hafs, "2:1:1")?.mark, chars("jim"));
  // an āyah the Kūfī count alone ends there (2:1): Warsh has no circle, and the sign stands after the word
  const warsh = withPauseSigns(loadView("warsh", 2), table);
  assert.equal(circleAfter(warsh, "2:1:1"), null);
  assert.equal(wordAt(warsh, "2:1:1").pause?.mark, chars("jim"));
  // an āyah the Kūfī count does not end (2:255, after its seventh word): the print's sign for it, or the circle and the rest
  assert.equal(wordAt(withPauseSigns(loadView("hafs", 42), table), "2:255:7").pause?.mark, chars("five", "jim"));
  const counted = ["warsh", "qunbul", "duri_abuamr", "ibn_wardan", "hisham"].map((r) => withPauseSigns(loadView(r, 42), table)).filter((v) => circleAfter(v, "2:255:7") !== null);
  assert.ok(counted.length, "no count ends an āyah there");
  for (const v of counted) {
    assert.equal(wordAt(v, "2:255:7").pause, undefined, v.rawi);
    assert.equal(circleAfter(v, "2:255:7")?.mark, chars("jim"), v.rawi);
  }
  // the word saktah is Ḥafṣ's alone (7:23:4, 15-line p. 153)
  assert.equal(wordAt(withPauseSigns(loadView("hafs", 153), table), "7:23:4").pause?.mark, chars("sakta"));
  for (const r of ["shuba", "warsh", "ibn_wardan"]) {
    const v = loadView(r, 153);
    assert.equal(wordAt(withPauseSigns(v, table), "7:23:4").pause, undefined, r);
    assert.equal(wordAt(withPauseSigns(v, { ...table, hafs_only: [] }), "7:23:4").pause?.mark, chars("sakta"), r);
  }
  // nothing else of the view is touched, and no sign of the app's own is left
  const own = loadView("hafs", 3), drawn = withPauseSigns(own, table), strip = (v: PageView) => itemsOf(v).map(({ pause: _, ...i }: any) => i);
  assert.deepEqual(strip(drawn), strip(own));
  assert.ok(wordsOf(own).some((w) => w.pause) && itemsOf(drawn).every((i) => !("pause" in i) || i.pause === undefined || i.pause.set === "indopak"));
});

for (const id of ["pauses"])
  pageTest(`every page with the Indo-Pak signs (${id}): the table's signs, each once, on no letter, the lines full`, async (t) => {
    const r = await usable(id);
    assert.deepEqual(r.failures.slice(0, 3), [], `${r.failures.length} of ${r.items} fail`);
    const n = (k: string) => total(r, (c) => c.pauses[k]);
    // Ḥafṣ's pages, all of them there, alone have as many as the table
    assert.ok(n("columns") > Object.keys(table.words).length && n("rows") > Object.keys(table.ends).length);
    t.diagnostic(`${r.items} pages, ${n("columns")} signs after a word (${n("tails")} at a line's end), ${n("rows")} over a circle`);
  });

for (const id of ["pauses"])
  pageTest(`every page with the Indo-Pak signs (${id}): each sign over a letter once, over its word, clear of the line's ink`, async (t) => t.diagnostic(`${await signsOver(id)} signs`));

test("the page checks see a sign left out, one in another's place, one on a letter, and a line cut short", () => {
  const c = { shaper: madina, geom: madinaGeometry(1040, madina.upem, textWidthOf("madinah15")) }, v = loadView("hafs", 42), good = withPauseSigns(v, table);
  const failsOf = (d: PageView, fit?: Parameters<typeof checkPauses>[3]): string[] => {
    try { checkPauses(c, v, d, fit); return []; } catch (e) { assert.ok(e instanceof SectionsFailed); return e.fails.map((f) => f.split(":")[0]); }
  };
  const change = (slot: string, f: (w: Word) => Word): PageView => ({ ...good, lines: good.lines.map((l) => (l.type === "text" ? { ...l, items: l.items.map((i) => (i.t === "word" && i.slot === slot ? f(i) : i)) } : l)) });
  assert.deepEqual(failsOf(good), []);
  assert.deepEqual(failsOf(v), ["table"]);
  assert.deepEqual(failsOf(change("2:255:7", (w) => ({ ...w, pause: undefined }))), ["table"]);
  assert.deepEqual(failsOf(change("2:255:7", (w) => ({ ...w, pause: { ...w.pause!, mark: chars("jim", "five") } }))), ["table"]);
  // every gap but the font's space taken away: the signs lie on the letters beside them
  const tight = (runs: any, ctx: any) => ({ runs, gaps: runs.slice(1).map(() => 0), start: 0, xScale: 1, width: ctx.target });
  assert.ok(failsOf(good, tight).includes("letters"));
  const short = (runs: any, ctx: any) => ({ runs, gaps: runs.slice(0, -1).map((r: any) => Math.max(ctx.space, r.gapMin ?? 0) + (r.gapMin ? 500 : 0)), start: 0 });
  assert.ok(failsOf(good, short).includes("full"));
});

test("no pause sign stands on a word the rāwī's āyah ends on: the text's, the print's, over two lines; before a ḥizb sign it stays", () => {
  const geom = { ...readerGeometry(madina.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH), rows: 15 }, ctx = { shaper: madina, geom, fontSha: madina.config.sha256! };
  const drawn = (v: PageView, slot: string) => layoutPage(madina, v, { style: SLICE_STYLE, geometry: geom }).glyphs.filter((g) => g.mark === "pause" && g.slot === slot).length;
  const fails = (v: PageView) => { try { checkView(ctx, v); return []; } catch (e) { assert.ok(e instanceof SectionsFailed); return e.fails.filter((f) => f.startsWith("ayah:")); } };
  const bazzi = signsShown("indopak16", null, print, false)!.put(JSON.parse(readFileSync(join(REPO, "build/indopak16/page/indopak16/bazzi_p530.json"), "utf8")) as PageView);
  // the Kūfī count's sign where the count of Warsh (2:255, p. 42) and of Qunbul (2:219, p. 34) ends an āyah, and the 16-line
  // print's at 78:40 (al-Bazzī)
  for (const [v, slot] of [[loadView("warsh", 42), "2:255:7"], [loadView("qunbul", 34), "2:219:17"], [bazzi, "78:40:4"]] as const) {
    assert.ok(wordAt(v, slot).pause && circleAfter(v, slot) !== null, slot);
    assert.equal(drawn(v, slot), 0, slot);
    assert.deepEqual(fails(v), [], slot);
    // the same with the circle at the head of the next line
    const over: PageView = { ...v, lines: v.lines.flatMap((l) => {
      const k = l.type === "text" ? l.items.findIndex((i) => i.t === "word" && i.slot === slot) : -1;
      return l.type !== "text" || k < 0 ? [l] : [{ ...l, items: l.items.slice(0, k + 1) }, { ...l, items: l.items.slice(k + 1) }];
    }) };
    assert.equal(drawn(over, slot), 0, `${slot} over two lines`);
    // broken input: the sign kept
    END_SIGNS.dropped = false;
    try {
      assert.equal(drawn(v, slot), 1, slot);
      assert.match(fails(v).join("\n"), /a pause sign before the āyah end/, slot);
      // and the gap before the circle keeps the sign's room, which the check reads from the line's runs
      const line = v.lines.find((l) => l.type === "text" && l.items.some((i) => i.t === "word" && i.slot === slot))!;
      assert.ok(lineRuns(madina, line).find((r) => r.item.t === "word" && r.item.slot === slot)!.gapMin! > 0, `${slot}: the gap`);
    } finally { END_SIGNS.dropped = true; }
  }
  // the Indo-Pak set has its signs over the circle there, none before it
  const warsh = withPauseSigns(loadView("warsh", 42), table);
  assert.equal(wordAt(warsh, "2:255:7").pause, undefined);
  // a ḥizb sign with no āyah end before it (2:196, Warsh p. 30)
  assert.equal(drawn(loadView("warsh", 30), "2:196:44"), 1);
});

test("a sign after a line's last word has room in the line: an Indo-Pak one, and the app's own", () => {
  const geometry = madinaGeometry(1040, madina.upem, textWidthOf("madinah15")), v = withPauseSigns(loadView("hafs", 42), table);
  const dl = layoutPage(madina, v, { style: SLICE_STYLE, geometry });
  const k = dl.lines.findIndex((l) => l.tail), line = dl.lines[k];
  assert.ok(k >= 0 && line.tail! > 200);
  const g = dl.glyphs.slice(...line.glyphs).findLast((x) => x.mark === "pause")!, left = g.x + madina.inkBounds(g.g)[0] * g.scale * (g.sx ?? 1);
  assert.ok(left >= geometry.marginLeft - 1, "it stands in the margin");
  assert.ok(left < dl.words.findLast((w) => w.line === line.n)!.x0, "it is not after the word");
  // room is kept for the app's own sign too, where it ends a line, and none with no sign
  for (const l of loadView("hafs", 42).lines) {
    const runs = lineRuns(madina, l), end = runs.at(-1)?.item;
    assert.equal(tailRoom(madina, runs) > 0, end?.t === "word" && !!end.pause);
  }
});

test("where a rukūʿ ends under a sign, the two stand side by side, the sign at the right (3:171, 13-line p. 100)", () => {
  const v = withPauseSigns(JSON.parse(readFileSync(join(REPO, "build/indopak13/page/indopak13/hafs_p100.json"), "utf8")) as PageView, table);
  const geometry = { ...madinaGeometry(1040, madina.upem, textWidthOf("indopak13")), outer: 56 };
  const lay = (ruku: boolean): DrawList => layoutPage(madina, v, { style: SLICE_STYLE, geometry, ruku });
  const dl = lay(true), mark = v.ruku!.marks;
  assert.ok(mark["3:171:11"], "the page's rukūʿ");
  const box = (g: DrawList["glyphs"][number]) => { const [a, , c] = madina.inkBounds(g.g); return [g.x + a * g.scale * (g.sx ?? 1), g.x + c * g.scale * (g.sx ?? 1)]; };
  const sign = dl.glyphs.find((g) => g.g === pauseGroupGlyph(chars("jim", "three"), "row"))!, ain = dl.glyphs.find((g) => g.mark === "ruku")!;
  assert.ok(box(ain)[1] < box(sign)[0], "they meet");
  // without the rukūʿ marks the sign is over the circle's middle: there the two would lie on each other
  const alone = lay(false).glyphs.find((g) => g.g === sign.g)!;
  assert.ok(box(alone)[0] < box(sign)[0] && box(ain)[1] > box(alone)[0]);
});

test("a sign's clearance is measured: one moved onto the next word is caught", () => {
  const dl = layoutPage(madina, withPauseSigns(loadView("hafs", 42), table), { style: SLICE_STYLE, geometry: madinaGeometry(1040, madina.upem, textWidthOf("madinah15")) });
  const k = dl.glyphs.findIndex((g) => g.mark === "pause" && g.slot === "2:255:7");
  const moved = { ...dl, glyphs: dl.glyphs.map((g, j) => (j === k ? { ...g, x: g.x - 250 * dl.scale } : g)) };
  assert.equal(pauseCollisions(madina, dl).filter((h) => h.slot === "2:255:7").length, 0);
  assert.equal(pauseCollisions(madina, moved).filter((h) => h.slot === "2:255:7").length, 1);
});

test("which signs are ones to stop at: the last says, the three dots apart", () => {
  const yes = [["ta"], ["jim"], ["mim"], ["qaf"], ["qif"], ["waqfa"], ["jim", "three"], ["zay", "jim"], ["sala", "qaf"]] as const;
  const no = [["la"], ["sala"], ["zay"], ["sad"], ["three"], ["five", "la"], ["jim", "sala", "three"]] as const;
  for (const s of yes) assert.equal(stopsAt({ mark: chars(...s) }), true, s.join(" "));
  for (const s of no) assert.equal(stopsAt({ mark: chars(...s) }), false, s.join(" "));
  // the app's own: to stop at مـ, ج and قلى; not at لا, صلى, the dots; none, or the sajdah sign alone
  for (const s of ["\u06d8", "\u06da", "\u06d7"]) assert.equal(stopsAt({ mark: s }), true);
  for (const s of ["\u06d9", "\u06d6", "\u06db", "", "\u06e9"]) assert.equal(stopsAt({ mark: s }), false);
  assert.equal(stopsAt(undefined), false);
});

/** Ḥafṣ's words, the text's, where the two differ whatever the signs, and his 604 pages: read once for both tables of signs. */
function read() {
  const words = hafsWords(), print = printWords(words), slots = [...words.keys()], at = new Map(slots.map((s, i) => [s, i]));
  const c = compare(words, print), known = new Set([...c.marks, ...c.letters].map((m) => m.slot));
  return { words, print, slots, at, known, pages: Array.from({ length: 604 }, (_, i) => loadView("hafs", i + 1)) };
}
/** Ḥafṣ's words that the reader's own pages spell as the Indo-Pak text does, or not, with the signs `signs` puts in. */
function spelt({ words, print, slots, at, known, pages }: ReturnType<typeof read>, signs: (v: PageView) => PageView, before: (v: PageView) => Pick<Pause, "mark"> | null | undefined) {
  const verse = (s: string | undefined) => s?.slice(0, s.lastIndexOf(":"));
  const inside: string[] = [], edge: string[] = [];
  for (const page of pages) {
    const v = signs(page), ws = wordsOf(v), a = at.get(ws[0].slot)!, b = at.get(ws.at(-1)!.slot)!;
    const near = (i: number, j: number) => (verse(slots[i]) === verse(slots[j]) ? words.get(slots[i]) : undefined);
    const d = indopakView(v, { before: near(a - 1, a), after: near(b + 1, b), beforeSigns: before(v) });
    for (const w of wordsOf(d)) {
      const ours = plain((w.text ?? w.hafs)!), other = plain(print.get(w.slot)!.text);
      if (ours !== other && letters(ours) === letters(other) && !known.has(w.slot)) (w.slot === slots[a] || w.slot === slots[b] ? edge : inside).push(w.slot);
    }
  }
  return { inside, edge };
}
test("with these signs Ḥafṣ's pages are written as the Indo-Pak text writes them", (t) => {
  const hafs = read();
  const { inside, edge } = spelt(hafs, (v) => withPauseSigns(v, table), (v) => signsBefore(v, table));
  // the one place where the scan has another sign than the text and a word is written by it (p. 682): the maddah of a word read
  // on, with a sign it stops at everywhere else (p. 412, p. 561). (11:76:4, p. 320, takes the text's sign: the scan has none.)
  assert.deepEqual(inside, ["43:45:7"]);
  // an āyah's end that is read on past, at a page's edge, where what is beside it is on another page
  assert.ok(edge.length > 0 && edge.length < 20, edge.join(" "));
  t.diagnostic(`${edge.length} words at a page's edge written as after a stop`);
  // broken input: the app's own signs, which stop at other places
  const own = spelt(hafs, (v) => v, () => undefined);
  assert.ok(own.inside.length > 100, `${own.inside.length}`);
});

// --- the 16-line print's signs in the Madinah set --------------------------------------------------------------------------

const view16 = (rawi: string, page: number) => JSON.parse(readFileSync(join(REPO, `build/indopak16/page/indopak16/${rawi}_p${String(page).padStart(3, "0")}.json`), "utf8")) as PageView;
/** The page of the print each place of the table is on. */
const PLACES: Record<string, number> = JSON.parse(readFileSync(join(REPO, "data/layout/pause_darussalam16.json"), "utf8")).pages;
const signOf = (name: string) => (name ? String.fromCodePoint(parseInt(print.signs[name].slice(2), 16)) : "");
/** Where `b`'s signs are not `a`'s: the word, or "o" and the word its circle follows → `b`'s sign ("": none). */
function changedSigns(a: PageView, b: PageView): [string, string][] {
  const is = itemsOf(a), bs = itemsOf(b), out: [string, string][] = [];
  let word = "";
  assert.equal(is.length, bs.length);
  is.forEach((i, k) => {
    const j = bs[k];
    if (i.t === "word") word = i.slot;
    if ((i.t === "word" || i.t === "ayah") && (j.t === "word" || j.t === "ayah") && i.pause?.mark !== j.pause?.mark) out.push([i.t === "word" ? word : `o ${word}`, j.pause?.mark ?? ""]);
  });
  return out;
}
/** Ḥafṣ's 16-line pages with `t`'s signs, against the text's own: every place that changes, in the print's order. */
const onPrint = (t: PrintSigns) => [...new Set(Object.values(PLACES))].sort((a, b) => a - b).flatMap((p) => { const v = view16("hafs", p); return changedSigns(v, withPrintSigns(v, t)); });

test("on the 16-line pages the Madinah set is that print's: every place of its table changed, to its sign, and no other", () => {
  const got = onPrint(print);
  const wanted = [...Object.entries(print.words).map(([w, n]): [string, string] => [w, signOf(n)]), ...Object.entries(print.ends).map(([w, n]): [string, string] => [`o ${w}`, signOf(n)])];
  assert.deepEqual([...got].sort(), wanted.sort());
  assert.equal(got.filter(([at]) => at.startsWith("o ")).length, 14);
  // the signs drawn as the app's own are: none of the Indo-Pak set's shapes
  assert.ok(itemsOf(withPrintSigns(view16("hafs", 43), print)).every((i) => !("pause" in i) || !i.pause?.set));
  // broken inputs: a table without one of its places, and one with another sign at a place
  const { "28:35:11": _gone, ...short } = print.words;
  assert.notDeepEqual([...onPrint({ ...print, words: short })].sort(), wanted);
  assert.notDeepEqual([...onPrint({ ...print, words: { ...print.words, "28:35:11": "mim" } })].sort(), wanted);
});

test("the print's mīm stands over the circle, or after the word where the count ends none; the view keeps a sign after a word where the count ends an āyah (the layout draws none)", () => {
  // 2:274 (16-line p. 43)
  const own = view16("hafs", 43), drawn = withPrintSigns(own, print), mim = signOf("mim");
  assert.deepEqual(circleAfter(drawn, "2:274:17"), { mark: mim, at: 0 });
  assert.equal(wordAt(drawn, "2:274:17").pause, undefined);
  // (every count ends an āyah at the table's fourteen: the circle taken away is a count that does not)
  const uncircled = (v: PageView): PageView => ({ ...v, lines: v.lines.map((l) => (l.type === "text" ? { ...l, items: l.items.filter((i) => !(i.t === "ayah" && i.slot === "2:274:17")) } : l)) });
  const w = wordAt(withPrintSigns(uncircled(own), print), "2:274:17");
  assert.deepEqual(w.pause, { mark: mim, at: Array.from((w.text ?? w.hafs)!).length });
  // 10:22:34 ends an āyah in the Dimashqī count (p. 191), 78:40:4 in the Baṣrī (p. 530)
  for (const [rawi, page, slot] of [["hisham", 191, "10:22:34"], ["ruways", 530, "78:40:4"]] as const) {
    const d = withPrintSigns(view16(rawi, page), print);
    assert.notEqual(circleAfter(d, slot), null, `${rawi}: no circle at ${slot}`);
    assert.equal(circleAfter(d, slot), undefined, rawi);
    assert.equal(wordAt(d, slot).pause?.mark, signOf("sala"), rawi);
  }
  // where the print has none, the word has none (11:64, p. 207)
  const hud = view16("hafs", 207), bare = withPrintSigns(hud, print);
  for (const s of ["11:64:6", "11:64:11"]) { assert.ok(wordAt(hud, s).pause, s); assert.equal(wordAt(bare, s).pause, undefined, s); }
});

test("the print's signs are its own pages' with the Madinah set: free text and the other layouts keep the text's, the Indo-Pak set stays the 13-line print's", () => {
  assert.equal(usesPrint("indopak16", false, false), true);
  for (const [layout, indopakSet, free] of [["indopak16", false, true], ["indopak16", true, false], ["indopak13", false, false], ["madinah15", false, false]] as const)
    assert.equal(usesPrint(layout, indopakSet, free), false, `${layout} ${indopakSet} ${free}`);
  const v = view16("hafs", 43);
  assert.deepEqual(signsShown("indopak16", null, print, false)!.put(v), withPrintSigns(v, print));
  assert.notDeepEqual(withPrintSigns(v, print), v);   // (broken input below would not be seen if the page had none of its places)
  assert.equal(signsShown("indopak16", null, print, true), null);
  assert.equal(signsShown("indopak13", null, print, false), null);
  assert.equal(signsShown("indopak16", null, null, false), null);
  assert.deepEqual(signsShown("indopak16", table, print, false)!.put(v), withPauseSigns(v, table));
});

test("the IndoPak spelling goes by the print's signs, in a page and at its edge (28:35, p. 352; 3:31, p. 50)", () => {
  const spelling = (v: PageView, beforeSigns?: Pick<Pause, "mark"> | null) => {
    const { before, after } = v as PageView & { before?: string; after?: string };
    return new Map(wordsOf(indopakView(v, { before, after, ...(beforeSigns !== undefined ? { beforeSigns } : {}) })).map((w) => [w.slot, (w.text ?? w.hafs)!]));
  };
  // no stop at 28:35:11 in the print: it is written as read on
  const own = view16("hafs", 352), ours = spelling(own), theirs = spelling(withPrintSigns(own, print));
  assert.deepEqual([...ours.keys()].filter((s) => ours.get(s) !== theirs.get(s)), ["28:35:11"]);
  // the word before the page: its sign by the print (3:31:11), else undefined and the text's own is read
  const v = view16("hafs", 50);
  assert.equal(wordsOf(v)[0].slot, "3:31:12");
  assert.deepEqual(printBefore(v, print), { mark: signOf("qala") });
  assert.equal(printBefore(own, print), undefined);
  // broken input: a table that says nothing of that word
  const { "3:31:11": _gone, ...words } = print.words;
  assert.equal(printBefore(v, { ...print, words }), undefined);
});

test("the print's mīm is drawn once over its circle, in the app's own glyph, in either script, clear of the letters", () => {
  for (const [name, shaper] of [["madinah", madina], ["indopak", indopak]] as const) {
    const own = view16("hafs", 43), signed = withPrintSigns(own, print), mim = shaper.glyphOf(0x06d8)!;
    const lay = (v: PageView) => layoutPage(shaper, name === "indopak" ? indopakView(v) : v, { style: SLICE_STYLE, geometry: madinaGeometry(1040, shaper.upem, textWidthOf("indopak16")) });
    const dl = lay(signed), over = dl.glyphs.filter((g) => g.mark === "pause" && g.slot === null);
    assert.deepEqual(over.map((g) => g.g), [mim], name);
    // over the circle: above its ink, the two centres together
    const box = (g: DrawList["glyphs"][number]) => { const [a, b, c, d] = shaper.inkBounds(g.g), x = g.scale * (g.sx ?? 1); return { l: g.x + a * x, r: g.x + c * x, top: g.y - d * g.scale, foot: g.y - b * g.scale }; };
    const at = dl.glyphs.indexOf(over[0]), sign = box(over[0]), mid = (sign.l + sign.r) / 2;
    const under = dl.glyphs.filter((g, k) => k !== at && g.slot === null && !g.mark && box(g).l < mid && box(g).r > mid && box(g).top > sign.foot - 1 && box(g).top - sign.foot < 200 * g.scale);
    assert.ok(under.length, `${name}: no circle under the mīm`);
    assert.deepEqual(pauseCollisions(shaper, dl).filter((h) => h.dist < 20), [], name);
    // broken input: the text's own signs, with none over a circle
    assert.equal(lay(own).glyphs.filter((g) => g.mark === "pause" && g.slot === null).length, 0, name);
  }
});

for (const id of ["pauses"])
  pageTest(`every page (${id}): no two inks of different runs touch but where ink_open.json has it`, async (t) => t.diagnostic(`${await inkHeld(id)} places`));
