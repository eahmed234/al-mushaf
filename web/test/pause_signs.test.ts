/** The Indo-Pak pause signs (src/pausesigns.ts) in place of the app's own: their outlines are the font's, each stands where the
 *  table and the rāwī's own count put it, on the page (test/corpus.ts, units `pauses`, `pauses13_indopak`, `pauses16_indopak`; test/pause_checks.ts) and
 *  the words beside them are written as the Indo-Pak text writes them. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { indopakView, stopsAt } from "../src/indopak.ts";
import { layoutPage, lineRuns, pauseCollisions, tailRoom, type DrawList, type Item, type PageView, type Pause } from "../src/layout.ts";
import { madinaGeometry, textWidthOf } from "../src/justify.ts";
import { PAUSE_SHAPES, PAUSE_SIGN_NAMES } from "../src/pause_shapes.ts";
import { table } from "../src/pause_table.ts";
import { signsBefore, withPauseSigns } from "../src/pausesigns.ts";
import { pauseGroupGlyph } from "../src/shape.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { compare, hafsWords, letters, plain, printWords } from "../scripts/indopak_text.ts";
import { fileText, shapesOf } from "../scripts/pause_shapes.ts";
import { loadIndopak, loadShaper, loadView, REPO } from "../scripts/node.ts";
import { signsOver, total, usable } from "./corpus.ts";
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

for (const id of ["pauses", "pauses13_indopak", "pauses16_indopak"])
  test(`every page with the Indo-Pak signs (${id}): the table's signs, each once, on no letter, the lines full`, async (t) => {
    const r = await usable(id);
    assert.deepEqual(r.failures.slice(0, 3), [], `${r.failures.length} of ${r.items} fail`);
    const n = (k: string) => total(r, (c) => c.pauses[k]);
    // Ḥafṣ's pages, all of them there, alone have as many as the table
    assert.ok(n("columns") > Object.keys(table.words).length && n("rows") > Object.keys(table.ends).length);
    t.diagnostic(`${r.items} pages, ${n("columns")} signs after a word (${n("tails")} at a line's end), ${n("rows")} over a circle`);
  });

for (const id of ["pauses", "pauses13_indopak", "pauses16_indopak"])
  test(`every page with the Indo-Pak signs (${id}): each sign over a letter once, over its word, clear of the line's ink`, async (t) => t.diagnostic(`${await signsOver(id)} signs`));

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

test("a sign after a line's last word has room in the line; the app's own stands over the word", () => {
  const geometry = madinaGeometry(1040, madina.upem, textWidthOf("madinah15")), v = withPauseSigns(loadView("hafs", 42), table);
  const dl = layoutPage(madina, v, { style: SLICE_STYLE, geometry });
  const k = dl.lines.findIndex((l) => l.tail), line = dl.lines[k];
  assert.ok(k >= 0 && line.tail! > 200);
  const g = dl.glyphs.slice(...line.glyphs).findLast((x) => x.mark === "pause")!, left = g.x + madina.inkBounds(g.g)[0] * g.scale * (g.sx ?? 1);
  assert.ok(left >= geometry.marginLeft - 1, "it stands in the margin");
  assert.ok(left < dl.words.findLast((w) => w.line === line.n)!.x0, "it is not after the word");
  // no room is kept for the app's own sign, nor with none
  for (const l of loadView("hafs", 42).lines) assert.equal(tailRoom(madina, lineRuns(madina, l)), 0);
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

/** Ḥafṣ's words that the reader's own pages spell as the Indo-Pak text does, or not, with the signs `signs` puts in. */
function spelt(signs: (v: PageView) => PageView, before: (v: PageView) => Pick<Pause, "mark"> | null | undefined) {
  const words = hafsWords(), print = printWords(words), slots = [...words.keys()], at = new Map(slots.map((s, i) => [s, i]));
  const c = compare(words, print), known = new Set([...c.marks, ...c.letters].map((m) => m.slot)), verse = (s: string | undefined) => s?.slice(0, s.lastIndexOf(":"));
  const inside: string[] = [], edge: string[] = [];
  for (let p = 1; p <= 604; p++) {
    const v = signs(loadView("hafs", p)), ws = wordsOf(v), a = at.get(ws[0].slot)!, b = at.get(ws.at(-1)!.slot)!;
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
  const { inside, edge } = spelt((v) => withPauseSigns(v, table), (v) => signsBefore(v, table));
  // the two places where the scan has another sign than the text and a word is written by it: the scan has the first (p. 320) as
  // here, and at the second (p. 682) the maddah of a word read on, with a sign it stops at everywhere else (p. 412, p. 561)
  assert.deepEqual(inside, ["11:76:4", "43:45:7"]);
  // an āyah's end that is read on past, at a page's edge, where what is beside it is on another page
  assert.ok(edge.length > 0 && edge.length < 20, edge.join(" "));
  t.diagnostic(`${edge.length} words at a page's edge written as after a stop`);
  // broken input: the app's own signs, which stop at other places
  const own = spelt((v) => v, () => undefined);
  assert.ok(own.inside.length > 100, `${own.inside.length}`);
});
