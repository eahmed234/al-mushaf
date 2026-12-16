/** The pause sign in the gap after its word (feedback, 2026-12-04: "there should be a way to have it be between the words
 *  rather than on the last letter"): its own glyph (`DrawGlyph.mark: "pause"`) at `PAUSE_SIGN.foot`, clear of every
 *  other glyph (`pauseCollisions`), the gap kept at its floor by every fit; DigitalKhatt's fit keeps it in the word.
 *  The whole corpus: node scripts/pause_collisions.ts (and --word for the count before). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { join } from "node:path";
import { drawnItem, fitNatural, layoutPage, lineRuns, naturalWidth, pauseCollisions, PAUSE_SIGN, type DrawList, type Item, type PageView } from "../src/layout.ts";
import { DEFAULT_JUSTIFY, DEFAULT_TEXT_WIDTH, fitDigitalKhatt, fitMadina, fitWidth, justify, madinaGeometry } from "../src/justify.ts";
import { toCanvas, toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView, VIEWS } from "../scripts/node.ts";

const shaper = await loadShaper();
const geom = madinaGeometry(1040, shaper.upem);
const has = (rawi: string, page: number) => existsSync(join(VIEWS, `${rawi}_p${String(page).padStart(3, "0")}.json`));
// the pages of the sheets (build/print_sheets/pause/), the worst before, and al-Bazzī's sign before his ṣilah (2:2:5)
const SAMPLE = ([["hafs", 3], ["hafs", 48], ["hafs", 50], ["hafs", 382], ["warsh", 3], ["khalaf_an_hamzah", 3], ["ibn_wardan", 235], ["bazzi", 2]] as [string, number][])
  .filter(([r, p]) => has(r, p));
const lay = (v: PageView, o: Partial<Parameters<typeof layoutPage>[2]> = {}) => layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, ...o });
const PAUSE = /[ۖ-ۛ]/u;
const pausesOf = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items.filter((it): it is Extract<Item, { t: "word" }> => it.t === "word" && !!it.pause) : []));

test("every pause sign of the sample is its own glyph, clear of every other glyph; with the sign in the word they collide", () => {
  assert.ok(SAMPLE.length >= 4, "the sample's views are exported");
  let before = 0, signs = 0;
  for (const [r, p] of SAMPLE) {
    const v = loadView(r, p);
    const dl = lay(v);
    const drawn = dl.glyphs.filter((g) => g.mark === "pause");
    assert.equal(drawn.length, pausesOf(v).length, `${r} p${p}`);
    signs += drawn.length;
    assert.deepEqual(pauseCollisions(shaper, dl), [], `${r} p${p}`);
    // no pause sign left in a word's shaped text
    assert.ok(dl.glyphs.every((g) => g.mark === "pause" || ![...Array(6).keys()].some((k) => shaper.glyphOf(0x06d6 + k) === g.g)), `${r} p${p}`);
    // broken input: the sign shaped into the word, where the font sets it (as before 2026-12-04)
    before += pauseCollisions(shaper, lay(v, { pause: "word" })).length;
  }
  assert.ok(signs > 20 && before > 5, `${signs} signs; ${before} collisions with the sign in the word`);
});

test("broken input: a sign moved back over its word's last letter, or onto the next word, is caught", () => {
  const v = loadView("hafs", 3);
  const dl = lay(v);
  const k = dl.glyphs.findIndex((g) => g.mark === "pause" && g.slot === "2:7:6");   // سَمۡعِهِمۡۖ
  assert.ok(k >= 0);
  const word = dl.glyphs.filter((g) => g.slot === "2:7:6" && g.mark === undefined);
  const left = word.reduce((m, g) => (g.x < m.x ? g : m));
  const moved = (x: number, y: number): DrawList => ({ ...dl, glyphs: dl.glyphs.map((g, j) => (j === k ? { ...g, x, y } : g)) });
  // over the mīm, at the sukūn's height
  assert.ok(pauseCollisions(shaper, moved(left.x, left.y - 450 * dl.scale)).length > 0);
  // onto the next word (وَعَلَىٰٓ): over its first letter's body
  const next = dl.glyphs.filter((g) => g.slot === "2:7:7" && g.mark === undefined);
  const right = next.reduce((m, g) => (g.x > m.x ? g : m));
  assert.ok(pauseCollisions(shaper, moved(right.x, right.y - 150 * dl.scale)).length > 0);
});

test("the sign stands in the gap after its word, at the print's height; at a line's end over the word's end", () => {
  for (const [r, p] of SAMPLE) {
    const dl = lay(loadView(r, p));
    const words = dl.words;
    for (const g of dl.glyphs.filter((d) => d.mark === "pause")) {
      const [x0, y0, x1] = shaper.inkBounds(g.g);
      const gx0 = g.x + x0 * g.scale * (g.sx ?? 1), gx1 = g.x + x1 * g.scale * (g.sx ?? 1);
      // its foot at PAUSE_SIGN.foot (or higher at a line's end)
      const line = dl.lines.find((l) => l.glyphs[0] <= dl.glyphs.indexOf(g) && dl.glyphs.indexOf(g) < l.glyphs[1])!;
      const foot = (line.y - (g.y - y0 * g.scale)) / dl.scale;
      assert.ok(foot >= PAUSE_SIGN.foot - 0.5, `${r} p${p} ${g.slot}: foot ${foot}`);
      const k = words.findIndex((w) => w.slot === g.slot && w.line === line.n);
      const w = words[k], after = words[k + 1];
      const lastOnLine = !after || after.line !== w.line;
      if (lastOnLine && Math.abs(line.x0 - w.x0) < 2) {
        // the line's end: over the word's end, not in the margin
        assert.ok(gx0 >= w.x0 - 1 && gx1 <= w.x1, `${r} p${p} ${g.slot}: at the line's end`);
        continue;
      }
      // its middle left of the word's left edge (in the gap), not over the word
      assert.ok((gx0 + gx1) / 2 < w.x0, `${r} p${p} ${g.slot}: sign centre ${(gx0 + gx1) / 2} over the word (${w.x0})`);
      if (after && after.line === w.line) assert.ok((gx0 + gx1) / 2 > after.x1, `${r} p${p} ${g.slot}: over the next word`);
    }
  }
});

test("every fit keeps a sign's gap at its floor; DigitalKhatt's fit keeps the sign in the word", () => {
  const space = shaper.shapeWord(" ").advance;
  let floors = 0, widened = 0;
  for (const [r, p] of SAMPLE) {
    const v = loadView(r, p);
    for (const l of v.lines) {
      if (l.type !== "text") continue;
      const runs = lineRuns(shaper, l);
      if (!runs.length) continue;
      const nat = naturalWidth(runs, space);
      const ctx = { shaper, space, target: DEFAULT_TEXT_WIDTH * (l.width ?? 1), naturalWidth: nat, centred: l.width !== undefined, type: "text" as const, page: v.page, line: l };
      const f = justify(runs, ctx, DEFAULT_JUSTIFY);
      const n = fitNatural(runs, ctx);
      runs.slice(0, -1).forEach((run, k) => {
        if (run.gapMin === undefined) return;
        floors++;
        if (run.gapMin > space) widened++;
        assert.ok(f.gaps[k] >= run.gapMin - 1e-6, `${r} p${p}:${l.n} gap ${k} ${f.gaps[k]} < floor ${run.gapMin}`);
        assert.ok(n.gaps[k] >= run.gapMin - 1e-6);
      });
      // broken input: the runs with the sign in the word carry no floor
      assert.ok(lineRuns(shaper, l, "word").every((x) => x.gapMin === undefined));
    }
  }
  assert.ok(floors > 20 && widened > 0, `${floors} floors, ${widened} wider than a space`);
  assert.equal(fitMadina.pause, "gap");
  assert.equal(fitDigitalKhatt.pause, "word");
  const v = loadView("hafs", 48);
  const dk = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: madinaGeometry(1040, shaper.upem, fitWidth(true)), fitLine: fitDigitalKhatt });
  assert.ok(dk.glyphs.every((g) => g.mark !== "pause"));
  assert.ok(pauseCollisions(shaper, dk).length > 0, "DigitalKhatt's fit: the sign where the font sets it");
});

test("drawnItem: in gap mode the text has no sign and the item keeps its pause; in word mode the sign is in the text", () => {
  const it = { t: "word", slot: "2:7:7", text: "سَمۡعِهِمۡ", pause: { mark: "ۖ", at: 10 }, marks: [{ rule: 1, cp: [[8, 10]] }] } as Extract<Item, { t: "word" }>;
  const g = drawnItem(it, "gap");
  assert.equal(g.text, "سَمۡعِهِمۡ");
  assert.deepEqual(g.pause, it.pause);
  const w = drawnItem(it, "word");
  assert.ok(PAUSE.test(w.text!) && !w.pause);
});

test("both painters draw the signs: one SVG use and one canvas fill each, at the draw list's place", () => {
  const dl = lay(loadView("hafs", 3));
  const signs = dl.glyphs.filter((g) => g.mark === "pause");
  assert.ok(signs.length > 0);
  const svg = toSVG(dl, shaper);
  for (const g of signs) assert.ok(svg.includes(`#g${g.g}`), `glyph ${g.g} in the SVG`);
  // the canvas painter, through a recording context (no DOM: Path2D stubbed)
  const G = globalThis as { Path2D?: unknown };
  const had = G.Path2D;
  G.Path2D = class { d: string; constructor(d: string) { this.d = d; } };
  try {
    const fills: number[][] = [];
    let t = [1, 0, 0, 1, 0, 0];
    const ctx = new Proxy({}, {
      get: (_o, k) => k === "transform" ? (...a: number[]) => { t = a; } : k === "fill" ? () => fills.push(t) : k === "restore" ? () => { t = [1, 0, 0, 1, 0, 0]; } : () => {},
      set: () => true,
    }) as Parameters<typeof toCanvas>[0];
    toCanvas(ctx, dl, shaper);
    for (const g of signs) assert.ok(fills.some((f) => Math.abs(f[4] - g.x) < 1e-9 && Math.abs(f[5] - g.y) < 1e-9), `canvas fill at ${g.x},${g.y}`);
  } finally {
    G.Path2D = had;
  }
});
