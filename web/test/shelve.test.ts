/** The publish's own proof (scripts/shelve.ts): a part of the muṣḥaf and the pages on it, of every rāwī, published into a scratch
 *  folder from the build; put together again they are the pages built, and each fault put into what was written is caught. */
import { after, test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { slotsOf, type PageFile, type StopFile, type TextFile } from "../src/readings.ts";
import { REPO } from "../scripts/node.ts";
import { makePages, makePart, pageProblems, same, type PagesJob } from "../scripts/shelve.ts";
import { plan } from "../scripts/shelve_all.ts";
import { parseRuwatPy } from "../src/ruwat.ts";
import { baseOf, LAYOUTS } from "../scripts/site_files.ts";
import { maddSide } from "./madd_built.ts";
import { loadPack, loadStops } from "./packs.ts";

const top = (id: string) => join(REPO, "build", baseOf(id));
const dirs = Object.fromEntries(LAYOUTS.map((id) => [id, { packs: join(top(id), "pack", id), stops: join(top(id), "stop", id), madds: join(top(id), "madd_data", id) }]));
const skip = !Object.values(dirs).every((d) => Object.values(d).every((x) => existsSync(x))) && "no build of every page layout (./mushaf build)";
const out = mkdtempSync(join(tmpdir(), "shelve-"));
after(() => rmSync(out, { recursive: true, force: true }));

test("two JSON values are the same only where every field and its value are", () => {
  const x = { a: [1, { b: "c" }], d: null };
  assert.ok(same(x, { d: null, a: [1, { b: "c" }] }));
  for (const y of [{ a: [1, { b: "d" }], d: null }, { a: [1, { b: "c" }] }, { ...x, e: 1 }, { a: [1], d: null }, { a: { 0: 1, 1: { b: "c" } }, d: null }, { a: x.a, d: {} }, { a: x.a, e: null }, null, "x"])
    assert.ok(!same(x, y) && !same(y, x), JSON.stringify(y));
});

/** What was written of the first part, whose pages all three kinds of file say. */
interface Made { text: TextFile; stop: StopFile; page: PageFile }

test("a page put together from what is written is the page built, and a fault in what is written is caught", { skip }, () => {
  const jobs = plan(out, dirs, parseRuwatPy(readFileSync(join(REPO, "mushaf_core/ruwat.py"), "utf8")).ruwat), layout = "madinah15", pages: [number, number] = [1, 8];
  const part = makePart(jobs.parts[0]);
  const index = jobs.index([part], Object.fromEntries(LAYOUTS.map((id) => [id, {}])), { shawahid: part.text });
  const job: PagesJob = { ...jobs.pages(index)[0], pages, parts: [0, 0] };
  const { lines, heads, ...entry } = makePages(job);   // (which fails itself where a page is not as built)
  assert.deepEqual([heads.map((h) => h.page), Object.keys(lines).length], [[1, 2, 3, 4, 5, 6, 7, 8], 20]);

  const read = <T>(file: string): T => JSON.parse(readFileSync(join(out, file), "utf8"));
  const written = (file = entry.file): Made => ({ text: read(part.text.file), stop: read(part.stop.file), page: read(file) });
  /** What is said of one page of the layout. */
  const wrong = (m: Made, rawi: string, page: number): string | null => {
    const { layout } = m.page, { at: [n, w], words } = m.page.pages[page], at = Array.from({ length: words }, (_, i): [number, number] => [n, w + i]);
    const parts = new Map([[0, { file: m.text, slots: slotsOf(m.text), stop: m.stop, ends: new Map(), hizb: new Map() }]]);
    return pageProblems(index, m.page, page, rawi, at, parts, loadPack(rawi, page, layout), maddSide(rawi, page, layout).places, loadStops(rawi, page, layout)!);
  };
  const everywhere = jobs.ruwat.flatMap((r) => heads.map((h): [string, number] => [r, h.page])), whole = written();
  assert.deepEqual(everywhere.map(([r, p]) => wrong(whole, r, p)).filter(Boolean), []);

  /** A fault put in a page of the rāwī: what is said of it. */
  const broken = (rawi: string, page: number, spoil: (m: Made, word: number) => void) => { const m = written(); spoil(m, m.page.pages[page].at[1]); return wrong(m, rawi, page); };
  assert.equal(broken("warsh", 3, (m, w) => { const x = m.text.words[m.text.ruwat.warsh.w[w + 5]][0]; x.text = [...(x.text as string)].reverse().join(""); }), "its view is not as built", "a letter of a word");
  assert.equal(broken("warsh", 3, (m) => { const e = m.text.ruwat.warsh.ends; for (let i = 0; i < e.length; i += 2) e[i]++; }), "its view is not as built", "an āyah's end a word on");
  assert.equal(broken("hafs", 2, (m) => { const e = m.text.ruwat.hafs.ends; for (let i = 1; i < e.length; i += 2) e[i]++; }), "its view is not as built", "an āyah's number");

  // what a stop redraws, given another's
  const row = (m: Made, w: number) => {
    for (let i = w; i < w + m.page.pages[3].words; i++) {
      const r = m.stop.rows[m.stop.ruwat.warsh[i]] as { f?: [unknown, unknown, (number | string)[] | null][] } | undefined;
      for (const f of r?.f ?? []) if (f[2]?.length) return f[2];
    }
    throw new Error("no stop on Warsh's page 3 redraws a word");
  };
  assert.equal(broken("warsh", 3, (m, w) => { const xs = row(m, w); xs[1] = ((xs[1] as number) + 1) % m.stop.items.length; }), "its stops are not as built", "a stop's item");

  // a word of two options, whose table is then of other readings
  const twoOf = (m: Made, r: string, p: number) => {
    const w = m.page.pages[p].at[1], his = m.page.pages[p].ruwat[r];
    for (let i = w; i < w + m.page.pages[p].words; i++) { const v = m.text.words[m.text.ruwat[r].w[i]]?.[1]; if (v && v[0].length > 1 && !his[2]?.fix) return v[0]; }
    return null;
  };
  const two = everywhere.find(([r, p]) => twoOf(whole, r, p));
  assert.ok(two, "no word of the first eight pages has two options");
  assert.equal(broken(...two, (m) => { twoOf(m, ...two)!.reverse(); }), "its var is not as built", "a word's options in another order");
  assert.equal(broken("warsh", 3, (m) => { m.page.pages[3].ruwat.warsh[0].reverse(); }), "its keys is not as built", "a page's options in another order");

  // what a page has of its own, left out: a word is kept as most of the layouts' pages have it, so this page is of another layout
  const other = written(makePages({ ...job, layout: "indopak13", pages: [7, 7] }).file), own = jobs.ruwat.find((r) => other.page.pages[7].ruwat[r][2]?.fix);
  assert.ok(own, "the 13-line page 7 has no word of its own");
  assert.equal(wrong(other, own, 7), null);
  delete other.page.pages[7].ruwat[own][2]!.fix;
  assert.match(wrong(other, own, 7)!, /not as built$/, "a page's own word");
  assert.equal(broken("warsh", 3, (m) => { m.text.madds.reverse(); }), "its madd places are not as built", "the signs' lengths");
});
