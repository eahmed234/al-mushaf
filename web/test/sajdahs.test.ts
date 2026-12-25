/** Whose count of the sajdahs is marked (src/sajdahs.ts): each madhhab's signs stand after its own words (data/layout/sajdahs.json,
 *  whose pages say so) and nowhere else, for every rāwī, on both layouts and in both scripts, whatever his own print marks. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { layoutPage, type Item, type PageView } from "../src/layout.ts";
import { madinaGeometry, textWidthOf } from "../src/justify.ts";
import { indopakView } from "../src/indopak.ts";
import { textLayer, layerWords } from "../src/a11y.ts";
import { changedSlots } from "../src/pack.ts";
import { SAJDAH_COUNTS, withSajdahs, type Madhhab } from "../src/sajdahs.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadIndopak, loadShaper, REPO } from "../scripts/node.ts";

const json = (f: string) => JSON.parse(readFileSync(join(REPO, f), "utf8"));
const data = json("data/layout/sajdahs.json") as { counts: Record<Madhhab, { at: Record<string, string>; cites: string[] }>; lines: Record<string, string[]>; no_line: string[]; books: Record<string, unknown>; differ: { at: string; cites: string[] }[] };
const signs = json("data/layout/signs.json") as { prints: Record<string, { sajdah: string[]; overline: string[] }>; ruwat: Record<string, { print: string }> };
const printOf = (rawi: string) => signs.prints[signs.ruwat[rawi].print];
const RUWAT = Object.keys(signs.ruwat), COUNTS = Object.keys(data.counts) as Madhhab[];
const LAYOUTS = [["madinah15", "build/page/madinah15", 1, 604], ["indopak13", "build/indopak13/page/indopak13", 2, 848]] as const;
const view = (dir: string, rawi: string, page: number) => json(`${dir}/${rawi}_p${String(page).padStart(3, "0")}.json`) as PageView;
type Word = Extract<Item, { t: "word" }>;
const wordsOf = (v: PageView): Word[] => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((i): i is Word => i.t === "word");
const signed = (v: PageView) => wordsOf(v).filter((w) => w.sajdah !== undefined).map((w) => w.slot);
const lined = (v: PageView) => wordsOf(v).filter((w) => w.overline).map((w) => w.slot);
const inOrder = (s: string[]) => [...s].sort((a, b) => { const x = a.split(":").map(Number), y = b.split(":").map(Number); return x[0] - y[0] || x[1] - y[1] || x[2] - y[2]; });
/** The pages with a sajdah of any count, by layout: every rāwī's page has the same words. */
const pages = Object.fromEntries(LAYOUTS.map(([id, dir, a, b]) => {
  const all = new Set([...COUNTS.flatMap((c) => Object.values(data.counts[c].at)), ...Object.values(data.lines).flat()]), out: number[] = [];
  for (let p = a; p <= b; p++) if (existsSync(join(REPO, `${dir}/hafs_p${String(p).padStart(3, "0")}.json`)) && wordsOf(view(dir, "hafs", p)).some((w) => all.has(w.slot))) out.push(p);
  return [id, out];
}));

/** What is wrong with the data: a place with no line, a line that is not the print's, a count that is not its number, a cite of no book. */
function faults(d: typeof data): string[] {
  const out: string[] = [], n: Record<string, number> = { hanafi: 14, maliki: 11, shafii: 14, hanbali: 14 };
  const hafs = printOf("hafs");
  if (JSON.stringify(inOrder(Object.values(d.lines).flat())) !== JSON.stringify(inOrder(hafs.overline))) out.push("lines: not the print's");
  if (JSON.stringify([...d.no_line].sort()) !== JSON.stringify(RUWAT.filter((r) => !printOf(r).overline.length).sort())) out.push("no_line: not the prints'");
  for (const [id, c] of Object.entries(d.counts)) {
    if (Object.keys(c.at).length !== n[id]) out.push(`${id}: ${Object.keys(c.at).length} places, not ${n[id]}`);
    for (const [a, w] of Object.entries(c.at)) {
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
  assert.match(broken((d) => { d.lines["22:77"] = ["22:77:4"]; })[0], /not the print's/);
  assert.match(broken((d) => { d.no_line = ["warsh"]; })[0], /no_line/);
  assert.match(broken((d) => { d.counts.shafii.cites = ["umm 1"]; })[0], /cite umm 1/);
});

test("where the four are not at one", () => {
  const at = (a: string) => Object.fromEntries(COUNTS.map((c) => [c, data.counts[c].at[a] ?? null]));
  assert.deepEqual(at("38:24"), { hanafi: "38:25:9", maliki: "38:24:32", shafii: null, hanbali: null });
  assert.deepEqual(at("41:37"), { hanafi: "41:38:12", maliki: "41:37:19", shafii: "41:38:12", hanbali: "41:38:12" });
  assert.deepEqual(at("22:77"), { hanafi: null, maliki: null, shafii: "22:77:11", hanbali: "22:77:11" });
  for (const a of ["53:62", "84:21", "96:19"]) assert.deepEqual(COUNTS.filter((c) => !data.counts[c].at[a]), ["maliki"], a);
  // everywhere else one place for all
  for (const a of Object.keys(data.lines)) if (!["38:24", "41:37", "22:77", "53:62", "84:21", "96:19"].includes(a)) assert.equal(new Set(Object.values(at(a))).size, 1, a);
});

test("every rāwī, both layouts: a count's signs and lines are its own, and the rest of the page is as it was", (t) => {
  let n = 0;
  for (const [id, dir] of LAYOUTS) for (const rawi of RUWAT) {
    const vs = pages[id].map((p) => view(dir, rawi, p)), own = vs.flatMap(signed);
    for (const v of vs) assert.equal(withSajdahs(v, "print"), v);
    assert.deepEqual(inOrder(own), inOrder(printOf(rawi).sajdah), `${id} ${rawi}: his own`);
    for (const c of COUNTS) {
      const got = vs.map((v) => withSajdahs(v, c));
      assert.deepEqual(inOrder(got.flatMap(signed)), inOrder(Object.values(data.counts[c].at)), `${id} ${rawi} ${c}`);
      assert.deepEqual(inOrder(got.flatMap(lined)), data.no_line.includes(rawi) ? [] : inOrder(Object.keys(data.counts[c].at).flatMap((a) => data.lines[a])), `${id} ${rawi} ${c}: lines`);
      for (const [i, v] of vs.entries()) {
        const before = new Map(wordsOf(v).map((w) => [w.slot, w]));
        for (const w of wordsOf(got[i])) {
          const b = before.get(w.slot)!;
          // where the engine has a sign too, the same place in the word
          if (w.sajdah !== undefined && b.sajdah !== undefined) assert.equal(w.sajdah, b.sajdah, `${rawi} ${w.slot}`);
          const { sajdah: _a, overline: _b, ...x } = w, { sajdah: _c, overline: _d, ...y } = b;
          assert.deepEqual(x, y);
        }
        // a count is no difference of reading: Compare and the highlight do not mark it
        assert.equal(changedSlots(v, got[i]).size, 0, `${rawi} p${v.page}`);
        n++;
      }
    }
  }
  t.diagnostic(`${n} pages: ${pages.madinah15.length} of 15 lines, ${pages.indopak13.length} of 13, ${RUWAT.length} ruwāt, ${COUNTS.length} counts`);
});

test("drawn: one sign after each word of the count, in either script, no line where none is counted; the page read aloud has it too", async (t) => {
  const madinah = await loadShaper(), indopak = await loadIndopak();
  let drawn = 0;
  for (const [id, dir] of LAYOUTS) for (const rawi of ["hafs", "warsh", "qalun", "duri_kisai", "ibn_wardan"]) for (const p of pages[id]) for (const c of COUNTS) {
    const v = withSajdahs(view(dir, rawi, p), c), want = signed(v), at = `${id} ${rawi} p${p} ${c}`;
    assert.equal(layerWords(textLayer(v)).filter((w) => w.includes("\u06e9")).length, want.length, `${at}: read aloud`);
    for (const shaper of [madinah, indopak]) {
      const shown = shaper === indopak ? indopakView(v, {}) : v;
      const dl = layoutPage(shaper, shown, { style: SLICE_STYLE, geometry: madinaGeometry(1040, shaper.upem, textWidthOf(id)), marks: false });
      const SIGN = shaper.glyphOf(0x06e9);
      assert.deepEqual(dl.glyphs.filter((g) => g.g === SIGN).map((g) => g.slot), want, at);
      if (!lined(v).length) assert.equal(dl.decorations.filter((d) => d.kind === "rule").length, 0, `${at}: a line under no count`);
      drawn += want.length;
    }
  }
  t.diagnostic(`${drawn} signs drawn`);
  assert.equal(drawn, 5 * 2 * 2 * COUNTS.reduce((a, c) => a + Object.keys(data.counts[c].at).length, 0));
  // broken input: the page as his print has it, under a count that is not its own
  assert.notDeepEqual(signed(view("build/page/madinah15", "warsh", 598)), signed(withSajdahs(view("build/page/madinah15", "warsh", 598), "hanafi")));
});
