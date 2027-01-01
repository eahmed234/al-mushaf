/** The page's setting (src/setting.ts, src/optical.ts, the even spaces of src/justify.ts): the word spaces of a page are
 *  alike, the lines stand at the print's pitch and never touch, a phone's page fills its height. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { layoutPage, lineRuns, naturalWidth, type DrawList, type PageView, type Run, type ViewLine } from "../src/layout.ts";
import { DEFAULT_JUSTIFY, DEFAULT_TEXT_WIDTH, fitJustified, justify, LINE_PITCH, type JustifyOptions } from "../src/justify.ts";
import { opticalOffsets, whites } from "../src/optical.ts";
import { layoutSpaced, LINE_CLEAR, lineNeeds, lineShifts, MARGIN_PX, PAGE_BOTTOM, PAGE_PX, PAGE_TOP, pagePitch, PITCH_MAX, readerGeometry, ROWS } from "../src/setting.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView } from "../scripts/node.ts";
import { noFailures, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";

const shaper = await loadShaper();
const space = shaper.shapeWord(" ").advance;
const geom = readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH);
const opt = { style: SLICE_STYLE, geometry: geom, marks: true, legend: false };
type Text = Extract<ViewLine, { type: "text" }>;
const fullLines = (v: PageView) => v.lines.filter((l): l is Text => l.type === "text" && l.width === undefined && l.items.length > 3);
const PAGES: [string, number][] = [["warsh", 3], ["warsh", 7], ["hafs", 50], ["hafs", 151], ["susi", 200], ["khallad", 300], ["warsh", 420]];
const fit = (v: PageView, l: Text, o: JustifyOptions, target: number) => {
  const runs = lineRuns(shaper, l);
  return { runs, f: justify(runs, { shaper, space, target, naturalWidth: naturalWidth(runs, space), centred: false, type: "text", page: v.page, line: l }, o) };
};
const mean = (xs: readonly number[]) => xs.reduce((a, x) => a + x, 0) / xs.length;
const spread = (xs: readonly number[]) => Math.sqrt(mean(xs.map((x) => (x - mean(xs)) ** 2))) / mean(xs);

test("even spaces: a page's word spaces vary by about a fifth from line to line, where they varied by more than a third", (t) => {
  const run = (o: JustifyOptions, width: number) => {
    const all: number[] = [];
    let narrow = 0;
    for (const [r, p] of PAGES) {
      const v = loadView(r, p);
      for (const l of fullLines(v)) {
        const { runs, f } = fit(v, l, o, width);
        // a line's plain spaces, as drawn (scaled with it); one figure a line
        const plain = f.gaps.filter((_, k) => runs[k].kind === "word" && runs[k + 1].kind === "word" && runs[k].gapMin === undefined);
        if (plain.length) all.push(mean(plain) * (f.xScale ?? 1));
        if ((f.xScale ?? 1) < 0.95) narrow++;
        assert.ok((f.xScale ?? 1) <= (o.softStretch ?? 1) + 1e-9, `${r} p${p}:${l.n} letters widened by ${f.xScale}`);
      }
    }
    return { cv: spread(all), narrow };
  };
  const now = run(DEFAULT_JUSTIFY, DEFAULT_TEXT_WIDTH);
  // broken input: the setting before it
  const old = run({ spaceFloor: 50, silahPad: 60, skipOverflow: true, pauseGap: true }, 16500);
  t.diagnostic(`spread ${now.cv.toFixed(3)} (before ${old.cv.toFixed(3)}), lines narrowed under .95: ${now.narrow} (before ${old.narrow})`);
  assert.ok(now.cv < 0.27, `spread ${now.cv}`);
  assert.ok(old.cv > 0.32, `before: ${old.cv}`);
  assert.ok(now.narrow < old.narrow);
});

test("an overfull line: the letters are narrowed under softScale only once the spaces are at their floor", () => {
  let hard = 0, soft = 0;
  const check = (o: JustifyOptions, runs: readonly Run[], f: ReturnType<typeof justify>, where: string) => {
    const x = f.xScale ?? 1;
    if (x >= 1) return;
    const clear = f.gaps.map((g, k) => g - whitesEnd(runs[k]) - whitesStart(runs[k + 1]));
    if (x < o.softScale! - 1e-6) { hard++; assert.ok(Math.min(...clear) <= o.comfort! - 1, `${where}: scaled to ${x.toFixed(3)} with the spaces at ${Math.min(...clear).toFixed(0)}`); } else soft++;
  };
  // the white of a run at its ends by its ink box, negative (as the fit measures it)
  const box = (r: Run) => { let a = Infinity, b = -Infinity; for (const p of r.pieces) { const [x0, , x1] = shaper.inkBounds(p.g); if (x0 !== x1) { a = Math.min(a, p.x + x0 * p.scale); b = Math.max(b, p.x + x1 * p.scale); } } return [a, r.advance - b]; };
  const whitesEnd = (r: Run) => -box(r)[0], whitesStart = (r: Run) => -box(r)[1];
  for (const [r, p] of PAGES) {
    const v = loadView(r, p);
    for (const l of fullLines(v)) { const q = fit(v, l, DEFAULT_JUSTIFY, DEFAULT_TEXT_WIDTH * 0.9); check(DEFAULT_JUSTIFY, q.f.runs, q.f, `${r} p${p}:${l.n}`); }
  }
  assert.ok(hard > 5 && soft > 5, `${hard} lines past softScale, ${soft} within it`);
  // broken input: a line scaled with its spaces untouched
  const v = loadView("warsh", 3), l = fullLines(v).find((x) => fit(v, x, DEFAULT_JUSTIFY, DEFAULT_TEXT_WIDTH * 0.8).f.xScale! < 0.9)!;
  const dk = fit(v, l, {}, DEFAULT_TEXT_WIDTH * 0.8);
  assert.throws(() => check(DEFAULT_JUSTIFY, dk.f.runs, { ...dk.f, gaps: dk.f.gaps.map((g) => g + 200) }, "wide spaces"));
});

test("optical gaps: they add up to nothing, and the white between the words of a line is more even with them", () => {
  let better = 0, lines = 0;
  /** The white seen in each gap (the mean over the letters' height, as opticalOffsets sees it), with the offsets in. */
  const seen = (runs: readonly Run[], off: readonly number[]) => {
    const ws = runs.map((r) => whites(shaper, r));
    return off.map((o, k) => mean(ws[k].left.map((x, b) => Math.min(260, Math.max(0, space + o + x + ws[k + 1].right[b])))));
  };
  const check = (sign: number) => {
    better = lines = 0;
    for (const [r, p] of PAGES) for (const l of fullLines(loadView(r, p))) {
      const runs = lineRuns(shaper, l), off = opticalOffsets(shaper, runs, space).map((x) => sign * x);
      assert.equal(off.length, runs.length - 1);
      assert.ok(Math.abs(off.reduce((a, x) => a + x, 0)) < 1e-6, `${r} p${p}:${l.n}`);
      assert.ok(off.every((x) => Math.abs(x) <= 140));
      lines++;
      if (spread(seen(runs, off)) < spread(seen(runs, off.map(() => 0)))) better++;
    }
  };
  check(1);
  assert.ok(better > 0.97 * lines, `${better} of ${lines}`);
  check(-1);   // broken input: the offsets the wrong way round
  assert.ok(better < 0.03 * lines, `${better} of ${lines}`);
  assert.deepEqual(opticalOffsets(shaper, [], space), []);
});

test("the pitch: the print's on a wide screen, more on a phone, and the page fits the reading area", () => {
  /** The height of a page drawn `w` px wide at a pitch. */
  const tall = (w: number, pitch: number) => (PAGE_TOP + PAGE_BOTTOM + ROWS * pitch) * w * (PAGE_PX - 2 * MARGIN_PX) / PAGE_PX / DEFAULT_TEXT_WIDTH;
  assert.equal(pagePitch(1200, 850), LINE_PITCH, "a wide screen");
  assert.equal(pagePitch(812, 300), LINE_PITCH, "a phone on its side");
  assert.equal(pagePitch(380, 1200), PITCH_MAX, "a strip");
  assert.equal(pagePitch(0, 0), LINE_PITCH);
  assert.equal(pagePitch(NaN, 700), LINE_PITCH);
  const phone = pagePitch(382, 690);
  assert.ok(phone > LINE_PITCH + 100 && phone < PITCH_MAX, `a phone: ${phone}`);
  for (let w = 300; w < 500; w += 13) for (let h = 500; h < 900; h += 17) {
    const p = pagePitch(w, h);
    assert.ok(p >= LINE_PITCH && p <= PITCH_MAX && p % 20 === 0);
    if (p === LINE_PITCH || p === PITCH_MAX) continue;
    assert.ok(tall(w, p) <= h, `${w}x${h}: ${tall(w, p)}`);
    assert.ok(tall(w, p) > h * 0.98, `${w}x${h}: ${h - tall(w, p)} px left`);
    assert.ok(tall(w, p + 20) > h);   // broken input: the next step no longer fits
  }
  // and the page laid out has the height the choice counted on
  const v = loadView("warsh", 7), g = readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, phone);
  assert.ok(Math.abs(layoutPage(shaper, v, { ...opt, geometry: g }).height * 382 / PAGE_PX - tall(382, phone)) < 0.01);
});

test("lineShifts: a tight gap gets its room from the others, none under its own need; the page keeps its height", () => {
  assert.equal(lineShifts([1000, 1800, 0, 1840], 1900), null);
  const gaps = (s: readonly number[], pitch: number) => s.slice(1).map((x, i) => pitch + x - s[i]);
  const needs = [1000, 2000, 1835, 0, 1500], s = lineShifts(needs, 1900)!;
  assert.equal(s.length, needs.length + 1);
  assert.equal(s[0], 0);
  assert.equal(s.at(-1), 0);
  const g = gaps(s, 1900);
  needs.forEach((x, i) => assert.ok(g[i] >= x + (x ? LINE_CLEAR : 0) - 1e-9, `gap ${i} ${g[i]}`));
  assert.ok(Math.abs(g[2] - 1895) < 1e-9, "a gap near its need gives only what it can");
  assert.ok(Math.abs(g[0] - g[3]) < 1e-9 && Math.abs(g[0] - g[4]) < 1e-9, "the others give alike");
  assert.equal(lineShifts([2500, 2500], 1900), null, "no room on the page: the even pitch");
  // broken input: the tight line pushed down with nothing taken from the others: the page grows
  const pushed = needs.map((x) => Math.max(1900, x + LINE_CLEAR)).reduce((a, x) => a + x, 0);
  assert.ok(pushed > 1900 * needs.length + 100);
});

test("no line touches the next, nor a bar the marks under it: the tight pages, found on all 604", () => {
  const room = (dl: DrawList) => {
    const n = lineNeeds(shaper, dl);
    return Math.min(...n.map((x, i) => (x ? (dl.lines[i + 1].y - dl.lines[i].y) / dl.scale - x : Infinity)));
  };
  let tight = 0;
  for (const [r, p] of [["warsh", 7], ["warsh", 94], ["warsh", 245], ["warsh", 418], ["warsh", 566], ["susi", 440], ["susi", 555], ["khalaf_an_hamzah", 7], ["khalaf_an_hamzah", 86], ["hafs", 84]] as const) {
    const v = loadView(r, p), dl = layoutSpaced(shaper, v, opt), even = layoutPage(shaper, v, opt);
    assert.ok(room(dl) >= LINE_CLEAR - 1e-6, `${r} p${p}: ${room(dl).toFixed(0)}`);
    assert.equal(dl.height, even.height);
    assert.equal(dl.lines[0].y, even.lines[0].y);
    assert.ok(Math.abs(dl.lines.at(-1)!.y - even.lines.at(-1)!.y) < 1e-9);
    if (room(even) < LINE_CLEAR) tight++;   // broken input: the even pitch
    // a word's box moves with its line (the taps)
    for (const w of dl.words) { const ln = dl.lines.find((l) => l.n === w.line)!; assert.ok(w.y0 < ln.y && ln.y < w.y1); }
  }
  assert.ok(tight >= 9, `${tight} pages tight on the even pitch`);
});

pageTest("every page of every rāwī: the lines have room at the print's pitch, a tight one taking it from the others", async (t) => {
  const r = await usable("views");
  noFailures(r, "clear");
  const n = total(r, (c) => c.views.shifted);
  t.diagnostic(`${n} pages with a line moved`);
  assert.ok(n > 0);
});

test("pages 1 and 2: the few lines in the middle of a page as tall as the others", () => {
  const full = layoutPage(shaper, loadView("warsh", 3), opt);
  for (const p of [1, 2]) {
    const v = loadView("warsh", p), dl = layoutPage(shaper, v, opt);
    assert.ok(v.lines.length < ROWS);
    assert.ok(Math.abs(dl.height - full.height) < 1e-6);
    const over = dl.lines[0].y - geom.baseline * geom.lineHeight - geom.top;
    const under = dl.height - geom.bottom! - (dl.lines.at(-1)!.y + (1 - geom.baseline) * geom.lineHeight);
    assert.ok(Math.abs(over - under) < 1e-6 && over > geom.lineHeight, `${over} ${under}`);
    // broken input: no row count, the lines at the top
    assert.ok(layoutPage(shaper, v, { ...opt, geometry: { ...geom, rows: undefined } }).height < full.height - geom.lineHeight);
  }
});

test("the margins hold the highest mark of a first line and the deepest letter of a last one", () => {
  for (const [r, p] of [["khalaf_an_hamzah", 171], ["khalaf_an_hamzah", 225], ["hafs", 581], ["hafs", 294], ["warsh", 378]] as const) {
    const dl = layoutSpaced(shaper, loadView(r, p), { ...opt, style: { ...SLICE_STYLE, lineNumbers: null } });
    let y0 = Infinity, y1 = -Infinity;
    for (const g of dl.glyphs) { const [a, b, c, d] = shaper.inkBounds(g.g); if (a !== c) { y0 = Math.min(y0, g.y - d * g.scale); y1 = Math.max(y1, g.y - b * g.scale); } }
    assert.ok(y0 >= 0 && y1 <= dl.height, `${r} p${p}: ${y0} ${dl.height - y1}`);
    // broken input: no margin at all
    if (p === 171 || p === 225) assert.ok(y0 - geom.top < 0);
  }
});

test("fitMadina is the default fit of the options tested here", () => {
  const v = loadView("warsh", 7);
  assert.equal(JSON.stringify(layoutPage(shaper, v, opt)), JSON.stringify(layoutPage(shaper, v, { ...opt, fitLine: fitJustified(DEFAULT_JUSTIFY) })));
});

test("a page of thirteen lines: the pitch and the geometry take its rows", () => {
  // a phone's area, where the width decides the page's size
  const fifteen = pagePitch(390, 650), thirteen = pagePitch(390, 650, DEFAULT_TEXT_WIDTH, 13);
  assert.equal(pagePitch(390, 650, DEFAULT_TEXT_WIDTH, ROWS), fifteen, "fifteen where no number is given");
  assert.ok(thirteen > fifteen, `${thirteen} ${fifteen}`);
  assert.equal(readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH).rows, ROWS);
  assert.equal(readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH, 13).rows, 13);
  // the lines fill the height: thirteen lines at their pitch take what fifteen do at theirs, to a step a line
  assert.ok(Math.abs(thirteen * 13 - fifteen * 15) <= 20 * 15, `${thirteen * 13} ${fifteen * 15}`);
});
