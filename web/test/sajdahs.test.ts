/** Whose count of the sajdahs is marked (src/sajdahs.ts), and the empty sign of a sajdah of thanks: each madhhab's signs stand after its own words (data/layout/sajdahs.json,
 *  whose pages say so) and nowhere else, for every rāwī, on every layout and in both scripts, whatever his own print marks.
 *  Every page with a sajdah of any count is checked by the corpus runner (test/corpus_units.ts, unit `sajdahs`: sajdah_checks.ts), whose
 *  totals are read here; the faults those checks must catch are put in here, on a page or a few. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { layoutPage, type PageView } from "../src/layout.ts";
import { textLayer, layerWords } from "../src/a11y.ts";
import { SAJDAH_COUNTS, withSajdahs } from "../src/sajdahs.ts";
import { openSajdah, SIGN_GLYPH } from "../src/shape.ts";
import { loadIndopak, loadShaper } from "../scripts/node.ts";
import { noFailures, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";
import { allOf, checkSajdahPage, counts, DRAWN, inOrder, LAYOUTS, printOf, sajdahData, sajdahFaults, sajdahRuwat, signed, viewFile, type SajdahContribution, type SajdahData } from "./sajdah_checks.ts";

const data = sajdahData(), RUWAT = sajdahRuwat(), COUNTS = counts();
const view = (dir: string, rawi: string, page: number) => JSON.parse(readFileSync(viewFile(dir, rawi, page), "utf8")) as PageView;

/** The pages the unit checked for a rāwī on a layout, in the order of the pages, with what each added. */
async function checked(): Promise<(id: string, rawi: string) => { page: number; c: SajdahContribution }[]> {
  const r = await usable("sajdahs");
  noFailures(r);
  const by = new Map<string, { page: number; c: SajdahContribution }[]>();
  for (const [item, c] of Object.entries(r.contrib)) {
    const [id, rawi, page] = item.split("|");
    by.set(`${id}|${rawi}`, [...(by.get(`${id}|${rawi}`) ?? []), { page: +page, c }]);
  }
  return (id, rawi) => (by.get(`${id}|${rawi}`) ?? []).sort((a, b) => a.page - b.page);
}

/** What is wrong with the data: a place with no line, a line that is not the print's, a count that is not its number, a cite of no book. */
function faults(d: SajdahData): string[] {
  const out: string[] = [], n: Record<string, number> = { hanafi: 14, maliki: 11, shafii: 14, hanbali: 14 };
  const hafs = printOf("hafs");
  if (JSON.stringify(inOrder(Object.values(d.lines).flat())) !== JSON.stringify(inOrder(hafs.overline))) out.push("lines: not the print's");
  if (JSON.stringify([...d.no_line].sort()) !== JSON.stringify(RUWAT.filter((r) => !printOf(r).overline.length).sort())) out.push("no_line: not the prints'");
  for (const [id, c] of Object.entries(d.counts)) {
    if (Object.keys(c.at).length !== n[id]) out.push(`${id}: ${Object.keys(c.at).length} places, not ${n[id]}`);
    for (const a of Object.keys(c.thanks ?? {})) if (c.at[a]) out.push(`${id} ${a}: of thanks and of the count`);
    for (const [a, w] of [...Object.entries(c.at), ...Object.entries(c.thanks ?? {})]) {
      if (!d.lines[a]?.every((s) => s.startsWith(`${a}:`))) out.push(`${id} ${a}: no line`);
      // the sign: in the same sūrah, at its āyah or at most two on (17:107 to 109)
      const [s, y] = a.split(":").map(Number), [ws, wy] = w.split(":").map(Number);
      if (s !== ws || wy < y || wy > y + 2) out.push(`${id} ${a}: the sign at ${w}`);
    }
    if (!c.cites.length) out.push(`${id}: no page`);
  }
  for (const c of [...Object.values(d.counts), ...d.differ]) for (const x of c.cites) if (!/^\w+ \d+$/.test(x) || !d.books[x.split(" ")[0]]) out.push(`cite ${x}`);
  return out;
}

test("the data: the numbers the schools give, each sign with its line, the lines as the print has them, a page for each", () => {
  assert.deepEqual(faults(data), []);
  assert.deepEqual(SAJDAH_COUNTS, ["print", ...COUNTS]);
  // broken inputs
  const broken = (f: (d: typeof data) => void) => { const d = structuredClone(data); f(d); return faults(d); };
  assert.match(broken((d) => { delete d.counts.hanafi.at["38:24"]; })[0], /13 places, not 14/);
  assert.match(broken((d) => { d.counts.maliki.at["41:37"] = "42:1:1"; })[0], /the sign at 42:1:1/);
  assert.match(broken((d) => { d.counts.shafii.at["38:24"] = "38:24:32"; }).join(), /of thanks and of the count/);
  assert.match(broken((d) => { d.lines["22:77"] = ["22:77:4"]; })[0], /not the print's/);
  assert.match(broken((d) => { d.no_line = ["warsh"]; })[0], /no_line/);
  assert.match(broken((d) => { d.counts.shafii.cites = ["umm 1"]; })[0], /cite umm 1/);
});

test("where the four are not at one", () => {
  const at = (a: string) => Object.fromEntries(COUNTS.map((c) => [c, data.counts[c].at[a] ?? null]));
  assert.deepEqual(at("38:24"), { hanafi: "38:25:9", maliki: "38:24:32", shafii: null, hanbali: null });
  // a sajdah of thanks for the last two, apart from the fourteen
  assert.deepEqual(COUNTS.map((c) => data.counts[c].thanks), [undefined, undefined, { "38:24": "38:24:32" }, { "38:24": "38:24:32" }]);
  assert.deepEqual(at("41:37"), { hanafi: "41:38:12", maliki: "41:37:19", shafii: "41:38:12", hanbali: "41:38:12" });
  assert.deepEqual(at("22:77"), { hanafi: null, maliki: null, shafii: "22:77:11", hanbali: "22:77:11" });
  for (const a of ["53:62", "84:21", "96:19"]) assert.deepEqual(COUNTS.filter((c) => !data.counts[c].at[a]), ["maliki"], a);
  // everywhere else one place for all
  for (const a of Object.keys(data.lines)) if (!["38:24", "41:37", "22:77", "53:62", "84:21", "96:19"].includes(a)) assert.equal(new Set(Object.values(at(a))).size, 1, a);
});

pageTest("every rāwī, every layout: a count's signs and lines are its own, and the rest of the page is as it was", async (t) => {
  const of = await checked();
  let n = 0;
  for (const [id] of LAYOUTS) for (const rawi of RUWAT) {
    const pages = of(id, rawi);
    assert.deepEqual(sajdahFaults(id, rawi, pages.map((p) => p.c)), []);
    n += pages.length * COUNTS.length;
  }
  t.diagnostic(`${n} pages: ${LAYOUTS.map(([id]) => `${of(id, "hafs").length} of ${id}`).join(", ")}, ${RUWAT.length} ruwāt, ${COUNTS.length} counts`);
  // broken input: the pages of a rāwī with one left out
  const some = of("madinah15", "hafs").map((p) => p.c);
  assert.match(sajdahFaults("madinah15", "hafs", some.slice(1)).join("\n"), /madinah15 hafs: his own/);
  assert.match(sajdahFaults("madinah15", "hafs", some.slice(1)).join("\n"), /madinah15 hafs hanafi: lines/);
});

test("the check of a page catches a word changed with its sign, and a sign not drawn or drawn under no count", async () => {
  const ctx = { madinah: await loadShaper(), indopak: await loadIndopak() }, v = view("build/page/madinah15", "warsh", 528);
  assert.ok(checkSajdahPage(ctx, v, "madinah15", "warsh").drawn > 0);
  // a count that changes a word's text too
  const changes: typeof withSajdahs = (view, c) => {
    const got = withSajdahs(view, c);
    return c === "print" ? got : { ...got, lines: got.lines.map((l) => (l.type !== "text" ? l : { ...l, items: l.items.map((i) => (i.t === "word" ? { ...i, text: `${i.text}\u0640` } : i)) })) };
  };
  assert.throws(() => checkSajdahPage({ ...ctx, sajdahs: changes }, v, "madinah15", "warsh"), /deep|strictly/i);
  const without: typeof layoutPage = (sh, view, o) => { const dl = layoutPage(sh, view, o); return { ...dl, glyphs: dl.glyphs.filter((g) => g.g !== sh.glyphOf(0x06e9)) }; };
  assert.throws(() => checkSajdahPage({ ...ctx, layout: without }, v, "madinah15", "warsh"), /madinah15 warsh p528 hanafi/);
});

pageTest("drawn: one sign after each word of the count, in either script, no line where none is counted; the page read aloud has it too", async (t) => {
  const of = await checked(), r = await usable("sajdahs");
  let aloud = 0;
  for (const [id, dir] of LAYOUTS) for (const rawi of DRAWN) for (const { page } of of(id, rawi)) {
    const v0 = view(dir, rawi, page);
    for (const c of COUNTS) {
      const v = withSajdahs(v0, c), want = signed(v);
      assert.equal(layerWords(textLayer(v)).filter((w) => w.includes("\u06e9")).length, want.length, `${id} ${rawi} p${page} ${c}: read aloud`);
      aloud += want.length;
    }
  }
  const drawn = total(r, (c: SajdahContribution) => c.drawn), all = COUNTS.reduce((a, c) => a + Object.keys(allOf(c)).length, 0);
  t.diagnostic(`${drawn} signs drawn`);
  assert.equal(aloud, DRAWN.length * LAYOUTS.length * all);
  assert.equal(drawn, DRAWN.length * LAYOUTS.length * 2 * all);
  // broken input: the page as his print has it, under a count that is not its own
  assert.notDeepEqual(signed(view("build/page/madinah15", "warsh", 528)), signed(withSajdahs(view("build/page/madinah15", "warsh", 528), "hanafi")));
});

test("the sign of a sajdah of thanks: the font's own sign, empty, the same size at the same place in either font", async () => {
  for (const shaper of [await loadShaper(), await loadIndopak()]) {
    const font = shaper.glyphOf(0x06e9)!, own = shaper.glyphCommands(font), open = shaper.glyphCommands(SIGN_GLYPH.sajdahThanks);
    assert.deepEqual(shaper.inkBounds(SIGN_GLYPH.sajdahThanks).map(Math.round), shaper.inkBounds(font).map(Math.round));
    // signed area: the frame one way round, the hole the other, so it is empty under either fill rule
    const parts = (cs: typeof own) => cs.reduce<number[][][]>((a, c) => { if (c.type === "M") a.push([]); if (c.values.length) a.at(-1)!.push(c.values.slice(-2)); return a; }, []);
    const area = (p: number[][]) => p.reduce((s, [x, y], i) => { const [u, v] = p[(i + 1) % p.length]; return s + x * v - u * y; }, 0) / 2;
    const [frame, hole] = parts(open).map(area), was = parts(own).map(area);
    assert.equal(parts(open).length, 2);
    assert.ok(frame * hole < 0, `${frame} ${hole}`);
    assert.ok(Math.abs(frame - was[0]) < 1 && Math.abs(hole + was[2]) < 1, `${frame} ${hole} ${was}`);
    // broken input: a sign without its middle
    const two = own.slice(0, own.findLastIndex((c) => c.type === "M"));
    assert.throws(() => openSajdah(two), /2 outlines, not 3/);
  }
});
