/** The free layout (src/free.ts): the stored settings, lines broken anew over real pages, screens of them, and the views of several
 *  pages made one. Each with an input it must refuse. */
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  asWritten, breaks, clampSize, columnOf, COLUMN, DEFAULT_FREE, eased, endsOpen, firstSlot, freeGeometry, joinViews, largeText, lineOf, numbered,
  OVER, ownAyat, pageEm, pageLines, readFree, rowsOf, sameLines, screenBefore, screenFrom, SIZE, SPACING, usualSize, WIDE,
  type Lines, type LinesOf, type Place, type Screen,
} from "../src/free.ts";
import { lineRuns, naturalWidth, type Item, type PageView, type Run, type ViewLine } from "../src/layout.ts";
import { layoutSpaced } from "../src/setting.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView } from "../scripts/node.ts";

const shaper = await loadShaper();
const space = shaper.shapeWord(" ").advance;
/** A phone's geometry and measure at `size` CSS px. */
const at = (size: number, column = 390) => {
  const g = freeGeometry(shaper.upem, column, size, SPACING.usual, 8);
  return { g, target: (g.width - g.marginLeft - g.marginRight) * shaper.upem / g.fontSize };
};
const itemsOf = (vs: readonly PageView[]): Item[] => vs.flatMap((v) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])));
const linesItems = (lines: readonly ViewLine[]): Item[] => lines.flatMap((l) => (l.type === "text" ? l.items : []));
const id = (it: Item) => `${it.t} ${it.slot}`;
/** `got` has every item of `want`, once each, in order. */
const same = (got: readonly Item[], want: readonly Item[], where = "") => assert.deepEqual(got.map(id), want.map(id), where);
/** Pages each broken alone, as the reader makes them (the text goes on where the last āyah does, or the next page has no header). */
const broken = (rawi: string, pages: readonly number[], target: number) => {
  const views = pages.map((p) => numbered(loadView(rawi, p)));
  const lines = views.map((v) => pageLines(shaper, [v], { target, goesOn: endsOpen(v) || loadView(rawi, v.page + 1).lines[0].type === "text", ayat: false }));
  return { views, lines };
};
const PAGES = [["hafs", [48, 49, 50, 51]], ["warsh", [84, 85, 86]], ["khalaf_an_hamzah", [601, 602, 603]]] as const;

test("stored settings: nonsense is the default, a good value is kept", () => {
  for (const bad of [null, undefined, 3, "x", [], {}, { size: "20", spacing: "2100", width: "50", pages: "no", ayat: "yes" },
    { size: SIZE.min - 1, spacing: SPACING.min - 1, width: 39 }, { size: SIZE.max + 1, spacing: SPACING.max + 1, width: 101 },
    { size: NaN, spacing: Infinity, width: null, ayat: 1 }])
    assert.deepEqual(readFree(bad), DEFAULT_FREE, JSON.stringify(bad));
  const good = { size: 33.5, spacing: 2500, width: 65, pages: false, ayat: true };
  assert.deepEqual(readFree(good), good);
  for (const size of [SIZE.min, SIZE.max]) assert.equal(readFree({ size }).size, size);
  assert.deepEqual([clampSize(1), clampSize(1000), clampSize(20.04), clampSize(20.06)], [SIZE.min, SIZE.max, 20, 20.1]);
});

test("the column, the usual size and the lines of a screen keep their bounds", () => {
  assert.deepEqual([columnOf(390, { width: null }), columnOf(1200, { width: null }), columnOf(1000, { width: 50 }), columnOf(390, { width: 40 }), columnOf(150, { width: 40 })],
    [390, COLUMN, 500, 200, 150]);
  assert.ok(usualSize(5000) === 40 && usualSize(100) === 26);
  assert.equal(rowsOf(10, 40, 2100), 1);
  assert.ok(rowsOf(800, 20, 2100) > rowsOf(800, 40, 2100));
  // a screen's lines fill its height
  const g = freeGeometry(shaper.upem, 390, 30, 2100, 8, { height: 700, rows: 9 });
  assert.ok(Math.abs((g.top + g.bottom! + 9 * g.lineHeight) * g.px - 700) < 1e-6);
});

test("broken into lines page by page and joined: every word once, in its order, an āyah's end with its last word", () => {
  for (const [rawi, pages] of PAGES) for (const size of [20, 34, 60]) {
    const { target } = at(size), { views, lines } = broken(rawi, pages, target), where = `${rawi} p${pages[0]} at ${size}`;
    const joined = joinViews(views, lines.flatMap((l) => l.lines));
    same(linesItems(joined.lines), itemsOf(views), where);
    assert.deepEqual(joined.lines.map((l) => l.n), joined.lines.map((_, i) => i + 1));
    for (const l of joined.lines) if (l.type === "text") assert.notEqual(l.items[0].t, "ayah", where);
    assert.equal(new Set(joined.rules.map((r) => r.id)).size, joined.rules.length, `${where}: a rule id twice`);
    // broken input: a line lost, a line said twice, two lines the other way round
    const all = lines.flatMap((l) => l.lines), k = all.findIndex((l, i) => l.type === "text" && all[i + 1]?.type === "text");
    for (const bad of [all.toSpliced(k, 1), all.toSpliced(k, 0, all[k]), all.toSpliced(k, 2, all[k + 1], all[k])])
      assert.throws(() => same(linesItems(bad), itemsOf(views)), where);
  }
});

test("a page's rules are made its own, and its words still name them", () => {
  const a = loadView("warsh", 3), b = numbered(a);
  const named = (v: PageView) => itemsOf([v]).flatMap((it) => (it.t === "word" ? [...(it.marks ?? []).map((m) => m.rule), ...(it.bars ?? [])] : []));
  assert.ok(named(a).length);
  assert.ok(named(b).every((n) => b.rules.some((r) => r.id === n)));
  // broken input: the words' ids left as they were
  assert.ok(!named(a).every((n) => b.rules.some((r) => r.id === n)));
});

test("set by the layout: words inside the page, no line squeezed far, nothing warned", () => {
  for (const [rawi, page] of [["hafs", 293], ["warsh", 2], ["khalaf_an_hamzah", 604]] as const) for (const size of [18, 34, 60]) {
    const { g, target } = at(size), v = numbered(loadView(rawi, page)), where = `${rawi} p${page} at ${size}`;
    let view = joinViews([v], pageLines(shaper, [v], { target, goesOn: false, ayat: false }).lines);
    const opt = { style: SLICE_STYLE, geometry: g, legend: false };
    let dl = layoutSpaced(shaper, view, opt);
    const two = eased(view, dl);
    if (two) dl = layoutSpaced(shaper, view = two, opt);
    const inside = (width: number) => dl.words.every((w) => w.x0 >= g.marginLeft - 1 && w.x1 <= width - g.marginRight + 1);
    assert.ok(inside(g.width), `${where}: a word outside the page`);
    assert.ok(dl.lines.every((l) => l.xScale === undefined || l.xScale > 0.9), `${where}: a line squeezed`);
    assert.deepEqual(dl.warnings, [], where);
    // broken input: a page narrower than the lines were broken for
    assert.ok(!inside(g.width * 0.8), where);
  }
});

test("a word its signs widen: the line it is stretched on keeps to its measure (Shuʿbah's 53:18, two imālah signs side by side)", () => {
  const v = numbered(loadView("shuba", 526));
  for (const size of [40, 42, 44, 46]) {
    const g = freeGeometry(shaper.upem, 390, size, SPACING.usual, 22), target = (g.width - g.marginLeft - g.marginRight) * shaper.upem / g.fontSize;
    const { lines } = pageLines(shaper, [v], { target, goesOn: false, ayat: true });
    const dl = layoutSpaced(shaper, joinViews([v], lines), { style: SLICE_STYLE, geometry: g, legend: false });
    const out = dl.words.filter((w) => w.x0 < g.marginLeft - 0.5 || w.x1 > g.width - g.marginRight + 0.5).map((w) => w.slot);
    assert.deepEqual(out, [], `at ${size}`);
  }
  // broken input: the word measured as shaped, before its signs are placed, is narrower than it is drawn
  const [run] = lineRuns(shaper, { n: 1, type: "text", items: itemsOf([v]).filter((it) => it.slot === "53:18:2") });
  assert.ok(shaper.shapeWord(run.text).advance < run.advance - 1);
});

test("a gap too wide: the line stands at its own width, at the line's start", () => {
  const view = { lines: [{ n: 1, type: "text", items: [] }, { n: 2, type: "text", items: [] }] } as unknown as PageView;
  const line = (gap: number) => ({ gaps: [gap], naturalWidth: 3000, target: 10_000 });
  const got = eased(view, { lines: [line(WIDE + 1), line(WIDE)] } as never)!;
  const [a, b] = got.lines as Extract<ViewLine, { type: "text" }>[];
  assert.deepEqual([a.width, a.side, b.width], [0.33, "start", undefined]);
  // broken input: no gap over the limit changes nothing
  assert.equal(eased(view, { lines: [line(WIDE), line(100)] } as never), null);
});

test("a larger letter puts fewer words on a line", () => {
  const perLine = (size: number) => {
    const { target } = at(size), l = pageLines(shaper, [loadView("hafs", 50)], { target, goesOn: false, ayat: false }).lines.filter((x) => x.type === "text");
    for (const x of l) if (x.type === "text" && x.items.length > 2) assert.ok(naturalWidth(lineRuns(shaper, x), space) <= target * OVER + 1e-6, `at ${size}: a line too wide`);
    return linesItems(l).length / l.length;
  };
  const got = [18, 26, 36, 52, 80].map(perLine), falling = (xs: number[]) => xs.every((x, i) => !i || x < xs[i - 1]);
  assert.ok(falling(got), got.join());
  assert.ok(!falling([...got].reverse()));   // broken input
});

test("a basmalah the print has in the header stands on a line of its own, on more than one where it must", () => {
  const v = loadView("hafs", 50), k = v.lines.findIndex((l) => l.type === "surah_header"), bas = v.lines[k + 1];
  assert.ok(bas.type === "basmalah");
  const shared = { ...v, lines: v.lines.toSpliced(k, 2, { ...v.lines[k], text: bas.text } as ViewLine) };
  const o = { target: at(20).target, goesOn: false, ayat: false };
  assert.deepEqual(pageLines(shaper, [shared], o).lines, pageLines(shaper, [v], o).lines);
  // broken input: the header alone, its basmalah gone
  assert.notDeepEqual(pageLines(shaper, [{ ...v, lines: v.lines.toSpliced(k + 1, 1) }], o).lines, pageLines(shaper, [v], o).lines);
  const narrow = pageLines(shaper, [v], { ...o, target: at(120, 320).target }).lines.filter((l) => l.type === "basmalah");
  assert.ok(narrow.length > 1);
  assert.equal(narrow.map((l) => l.type === "basmalah" && l.text).join(" "), bas.text);
});

test("lines are broken where they come out even, never inside what is held together", () => {
  const run = (advance: number, kind = "word") => ({ kind, advance, pieces: [], item: {}, text: "" }) as unknown as Run;
  // a greedy setting would leave 40 30 | 60 | 20: this evens the first two
  assert.deepEqual(breaks([run(40), run(30), run(60), run(20)], 0, 100), [0, 2]);
  assert.deepEqual(breaks([run(50), run(40), run(30), run(80), run(10)], 0, 100), [0, 1, 3]);
  // the āyah's end goes with its word, a ḥizb sign with the word after it
  assert.deepEqual(breaks([run(60), run(40), run(20, "ayah"), run(30)], 0, 100), [0, 1]);
  assert.deepEqual(breaks([run(60), run(30, "hizb"), run(40)], 0, 100), [0, 1]);
  // a word wider than the line has a line of its own
  assert.deepEqual(breaks([run(20), run(150), run(20)], 0, 100), [0, 1, 2]);
  // a little over the measure is one line, more is two
  assert.deepEqual(breaks([run(50), run(100 * OVER - 50)], 0, 100), [0]);
  assert.deepEqual(breaks([run(50), run(100 * OVER - 49)], 0, 100), [0, 1]);
  // the last line counts where the text goes on: it is filled like the others
  assert.deepEqual(breaks([run(60), run(40), run(40)], 0, 100), [0, 2]);
  assert.deepEqual(breaks([run(60), run(40), run(40)], 0, 100, true), [0, 1]);
  assert.deepEqual(breaks([], 0, 100), []);
});

test("a last line is short only where the text does not go on", () => {
  const v = loadView("hafs", 49), o = { target: at(34).target, ayat: false };
  const last = (goesOn: boolean) => pageLines(shaper, [v], { ...o, goesOn }).lines.at(-1)!;
  const short = last(false), full = last(true);
  assert.ok(short.type === "text" && full.type === "text");
  assert.equal(full.width, undefined);
  assert.ok(short.width !== undefined && short.width < 1, "p49's last line is short when the text stops there");
});

test("each āyah on a new line: one end a line at most and at its end, the short line at the right", () => {
  const v = loadView("hafs", 50), got = pageLines(shaper, [v], { target: at(26).target, goesOn: false, ayat: true }).lines;
  same(linesItems(got), itemsOf([v]));
  const text = got.filter((l) => l.type === "text");
  const starts = (ls: typeof text) => ls.every((l, i) => {
    if (l.type !== "text") return true;
    const z = l.items.findIndex((it) => it.t === "ayah"), before = ls[i - 1];
    return (z < 0 || z === l.items.length - 1) && (!before || before.type !== "text" || before.width === undefined || before.items.at(-1)!.t === "ayah");
  });
  assert.ok(starts(text));
  assert.equal(text.filter((l) => l.type === "text" && l.items.at(-1)!.t === "ayah").length, itemsOf([v]).filter((it) => it.t === "ayah").length);
  assert.ok(text.some((l) => l.type === "text" && l.width !== undefined));
  assert.ok(text.every((l) => l.type !== "text" || l.width === undefined || l.side === "start"));
  // broken input: the running text, whose āyāt end inside its lines
  assert.ok(!starts(pageLines(shaper, [v], { target: at(26).target, goesOn: false, ayat: false }).lines.filter((l) => l.type === "text")));
});

test("each āyah on a new line: a page has the āyāt that begin on it, whole", () => {
  const pages = [84, 85, 86, 353, 354, 355, 356], rawi = "warsh";
  for (const run of [pages.slice(0, 3), pages.slice(3)]) {
    const views = run.map((p) => loadView(rawi, p)), lead = loadView(rawi, run[0] - 1);
    assert.ok(!endsOpen(lead) && views.some(endsOpen), "the run begins at an āyah and has one over a page's end");
    const got: Item[] = [];
    for (let i = 0; i < views.length; i++) {
      // the pages after, as far as the last āyah goes
      const from = views.slice(i), opens = i > 0 && endsOpen(views[i - 1]);
      const own = ownAyat(from, opens), l = pageLines(shaper, from, { target: at(26).target, goesOn: false, ayat: true }, own).lines;
      got.push(...linesItems(l));
    }
    // (the last page's own open āyah has no page after it here)
    same(got, itemsOf(views), `${rawi} p${run[0]}`);
    // broken input: taken as if no page began inside an āyah
    const bad = views.flatMap((v, i) => linesItems(pageLines(shaper, views.slice(i), { target: at(26).target, goesOn: false, ayat: true }, ownAyat(views.slice(i), false)).lines));
    assert.throws(() => same(bad, itemsOf(views)));
  }
});

test("the printed page of each line: where a page begins is where it changes", () => {
  const views = [84, 85, 86].map((p) => loadView("warsh", p)), of = new Map(views.flatMap((v) => itemsOf([v]).map((it) => [it, v.page] as const)));
  const { lines, page } = pageLines(shaper, views.slice(1), { target: at(26).target, goesOn: false, ayat: true }, ownAyat(views.slice(1), true));
  const right = (p: readonly number[]) => p.length === lines.length && lines.every((l, i) => l.type !== "text" || of.get(l.items[0]) === p[i]);
  assert.ok(right(page));
  assert.ok(new Set(page).size > 1, "lines of two pages");
  assert.ok(!right(page.map(() => 85)));   // broken input
});

test("another reading's lines begin with the same words", () => {
  const { target } = at(30), a = loadView("hafs", 7), b = loadView("warsh", 7);
  const as = pageLines(shaper, [a], { target, goesOn: true, ayat: false }), got = sameLines(as, [b]);
  same(linesItems(got.lines), itemsOf([b]));
  const firsts = (l: Lines) => l.lines.map((x) => firstSlot([x]));
  assert.deepEqual(firsts(got), firsts(as));
  assert.deepEqual(got.page, as.page);
  // broken input: broken on its own, the lines do not fall alike
  assert.notDeepEqual(firsts(pageLines(shaper, [b], { target: at(36).target, goesOn: true, ayat: false })), firsts(as));
});

// --- screens ----------------------------------------------------------------------------------------------------

/** The lines of pages 45 to 52, as the reader asks for them. */
const PAGED = new Map([45, 46, 47, 48, 49, 50, 51, 52].map((p) => [p, pageLines(shaper, [loadView("hafs", p)], { target: at(34).target, goesOn: false, ayat: false })]));
const of: LinesOf = async (p) => PAGED.get(p) ?? null;
const flatPlaces = [...PAGED].flatMap(([page, l]) => l.lines.map((_, line) => `${page}:${line}`));
const placesOf = (s: Screen) => s.parts.flatMap((p) => Array.from({ length: p.to - p.from }, (_, k) => `${p.page}:${p.from + k}`));
const screens = async (rows: number) => {
  const out: { at: Place; s: Screen }[] = [];
  for (let at: Place | null = { page: 45, line: 0 }; at; ) { const s: Screen = await screenFrom(at, rows, of); out.push({ at, s }); at = s.next; }
  return out;
};

test("screens join with no line lost or said twice, and no header at a screen's foot", async () => {
  const head = (place: string) => { const [p, l] = place.split(":").map(Number); return PAGED.get(p)!.lines[l].type !== "text"; };
  for (const rows of [3, 7, 11]) {
    const got = await screens(rows), all = got.flatMap((x) => placesOf(x.s));
    assert.deepEqual(all, flatPlaces, `${rows} lines`);
    for (const { s } of got) { const p = placesOf(s); assert.ok(p.length <= rows && p.length > 0 && !head(p.at(-1)!), `${rows} lines: ${p.join()}`); }
  }
  // a screen that would end on the header of p50 stops before it
  const k = flatPlaces.indexOf("50:0"), from = flatPlaces[k - 3].split(":").map(Number), s = await screenFrom({ page: from[0], line: from[1] }, 4, of);
  assert.ok(head(flatPlaces[k]));   // broken input: four lines by number alone end on the header
  assert.deepEqual([placesOf(s).at(-1), s.next], [flatPlaces[k - 1], { page: 50, line: 0 }]);
});

test("screen back: the one before ends where this one starts; back and on again is the same screen", async () => {
  for (const rows of [3, 7, 11]) {
    const got = await screens(rows);
    for (let i = 1; i < got.length; i++) {
      const prev = (await screenBefore(got[i].at, rows, of))!, s = await screenFrom(prev, rows, of);
      const k = flatPlaces.indexOf(`${got[i].at.page}:${got[i].at.line}`), j = flatPlaces.indexOf(`${prev.page}:${prev.line}`);
      assert.equal(j, Math.max(0, k - rows), `${rows} lines, screen ${i}`);
      // where no header was carried over, it is the very screen gone on from
      if (placesOf(got[i - 1].s).length === rows) { assert.deepEqual(prev, got[i - 1].at); assert.deepEqual(s, got[i - 1].s); }
      else assert.ok(j < flatPlaces.indexOf(`${got[i - 1].at.page}:${got[i - 1].at.line}`));
    }
  }
  assert.equal(await screenBefore({ page: 45, line: 0 }, 5, of), null);
  assert.deepEqual(await screenBefore({ page: 45, line: 2 }, 5, of), { page: 45, line: 0 });
});

test("a page with no line of its own is passed over, both ways", async () => {
  const text = { n: 1, type: "text", items: [] } as ViewLine;
  const holes: LinesOf = async (p) => (p < 1 || p > 3 ? null : { lines: p === 2 ? [] : [text, text], page: p === 2 ? [] : [p, p] });
  assert.deepEqual(await screenFrom({ page: 1, line: 0 }, 2, holes), { parts: [{ page: 1, from: 0, to: 2 }], next: { page: 3, line: 0 } });
  assert.deepEqual(await screenBefore({ page: 3, line: 0 }, 2, holes), { page: 1, line: 0 });
  assert.equal((await screenFrom({ page: 3, line: 0 }, 2, holes)).next, null);
});

test("the line of a word, with the header and basmalah over a sūrah's first; the first word of lines", () => {
  const got = PAGED.get(50)!, word = got.lines.findIndex((l) => l.type === "text");
  assert.ok(word >= 2);
  assert.equal(lineOf(got, "3:1:1"), 0);
  const inner = got.lines[word + 2];
  assert.ok(inner.type === "text");
  assert.equal(lineOf(got, inner.items[1].slot), word + 2);
  assert.equal(lineOf(got, "2:1:1"), null);   // broken input: a word of another page
  assert.equal(firstSlot(got.lines), "3:1:1");
  assert.equal(firstSlot(got.lines.slice(word + 2)), firstSlot([inner]));
  assert.equal(firstSlot(got.lines.slice(0, word)), null);
});

test("views joined keep the rukūʿ marks of the words present, the first page's ref and numbers", () => {
  const views = [6, 7].map((p) => numbered(loadView("hafs", p))), t = { target: at(26).target, goesOn: true, ayat: false };
  const lines = pageLines(shaper, [views[1]], t).lines, k = lines.findIndex((l) => l.type === "text" && l.items.some((it) => it.slot === "2:39:10"));
  const all = joinViews(views, lines);
  assert.deepEqual(Object.keys(all.ruku!.marks).sort(), ["2:39:10", "2:46:8"]);
  const one = joinViews(views, lines.slice(0, k + 1));
  assert.deepEqual(Object.keys(one.ruku!.marks), ["2:39:10"]);
  // broken input: lines without the word have no mark for it
  assert.ok(!("2:39:10" in joinViews(views, lines.slice(k + 1)).ruku!.marks));
  assert.equal(one.ref, firstSlot(lines));
  assert.equal(one.page, 6);
  assert.deepEqual(one.lines.map((l) => l.n), one.lines.map((_, i) => i + 1));
});

test("lines given back their items as written", () => {
  const v = loadView("warsh", 3), drawn = { ...v, lines: v.lines.map((l) => (l.type !== "text" ? l : { ...l, items: l.items.map((it) => (it.t === "word" ? { ...it, text: "x" } : it)) })) };
  const lines = pageLines(shaper, [v], { target: at(30).target, goesOn: false, ayat: false }).lines;
  const got = asWritten(lines, [drawn]), words = linesItems(got).filter((it) => it.t === "word");
  assert.ok(words.length && words.every((it) => it.t === "word" && it.text === "x"));
  assert.ok(linesItems(asWritten(lines, [v])).every((it) => it.t !== "word" || it.text !== "x"));   // broken input
});

test("large text, as it was saved before free text: letters of the same size", () => {
  assert.equal(largeText({ mode: "wrap", f: 1.5 }, 390), clampSize(pageEm(390) * 1.5));
  assert.equal(largeText({ mode: "wrap", f: 2 }, 1400), largeText({ mode: "wrap", f: 2 }, 760));
  assert.ok(largeText({ mode: "wrap", f: 3 }, 390)! > largeText({ mode: "wrap", f: 1.25 }, 390)!);
  // broken input: another page size, or no size
  for (const z of [null, undefined, { mode: "scale", f: 1.5 }, { mode: "wrap" }, { mode: "wrap", f: 40 }, { mode: "wrap", f: "2" }]) assert.equal(largeText(z, 390), null);
});

test("a sūrah's name keeps inside its frame, however large the letters", async () => {
  const shaper = await loadShaper();
  let past = 0;
  for (const p of [50, 562, 554]) for (const size of [14, 26, 40, 50, 70, 120]) for (const column of [374, 760]) {
    const v = loadView("hafs", p), head = v.lines.find((l) => l.type === "surah_header")!, where = `p${p}, ${size} px in ${column}`;
    const g = freeGeometry(shaper.upem, column, size, SPACING.usual, 12);
    const dl = layoutSpaced(shaper, { ...v, lines: [{ ...head, n: 1 }] }, { style: SLICE_STYLE, geometry: g, legend: false });
    // the first shape drawn is the name's; its ends are drawn in, so the name keeps from them
    const xs = dl.decorations.flatMap((d) => (d.kind === "poly" ? [d.points.map(([x]) => x)] : []))[0], a = Math.min(...xs), b = Math.max(...xs);
    const ink = dl.glyphs.flatMap((q) => { const [l, , r] = shaper.inkBounds(q.g); return l === r ? [] : [q.x + l * q.scale, q.x + r * q.scale]; });
    const lo = Math.min(...ink), hi = Math.max(...ink), end = (b - a) * 0.05;
    assert.ok(lo > a + end && hi < b - end, `${where}: the name past its frame`);
    assert.ok(a > g.marginLeft && b < g.width - g.marginRight, `${where}: the frame past the band`);
    // broken input: a printed page's frame, of the same share of the line at every size, is not long enough
    if (hi - lo > (g.width - g.marginLeft - g.marginRight) * SLICE_STYLE.header.cartouche * 0.9) past++;
  }
  assert.ok(past > 3);
});
