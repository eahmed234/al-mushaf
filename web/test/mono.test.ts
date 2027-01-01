/** The page in black and white (src/mono.ts): nothing on it is said by colour alone. Every colour of the page is black, white or
 *  grey, and every letter the paper page colours has a line under it (`Style.letterLine`), under its own word and clear of the
 *  word's bar; the letters themselves stand where they stand on paper. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { layoutPage, SHARED_LINE, type DrawGlyph, type DrawList } from "../src/layout.ts";
import { monoSample, monoStyle } from "../src/mono.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH } from "../src/justify.ts";
import { layoutSpaced, LINE_CLEAR, lineNeeds, readerGeometry } from "../src/setting.ts";
import { toSVG } from "../src/paint.ts";
import type { Shaper } from "../src/shape.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { inIndopak } from "./dressed.ts";
import { loadIndopak, loadShaper, loadView } from "../scripts/node.ts";

const madina = await loadShaper(), indopak = await loadIndopak(), MONO = monoStyle(SLICE_STYLE);
const geom = readerGeometry(madina.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH);
const PAGES: [string, number][] = [["warsh", 3], ["khalaf_an_hamzah", 4], ["susi", 200], ["abul_harith", 226], ["ibn_wardan", 235], ["duri_abuamr", 19], ["bazzi", 249], ["ibn_jammaz", 282]];
const lay = (rawi: string, p: number, style = MONO, ip = false) => {
  const v = loadView(rawi, p);
  return layoutSpaced(ip ? indopak : madina, ip ? inIndopak(v) : v, { style, geometry: geom, legend: false });
};
const hues = (svg: string) => [...new Set(svg.match(/#[0-9a-f]{6}\b/gi) ?? [])].filter((c) => !(c.slice(1, 3) === c.slice(3, 5) && c.slice(3, 5) === c.slice(5, 7)));
const lines = (dl: DrawList) => dl.decorations.filter((d) => d.kind === "bar" && d.label === "letter") as Extract<DrawList["decorations"][number], { kind: "bar" }>[];
/** The letters coloured on paper that have no line under them in black and white (by where they stand: neighbours under two rules
 *  share one line), and the lines under no such letter. A letter's own vowel may stand further off than its line. */
const unmarked = (sh: Shaper, paper: DrawList, mono: DrawList) => {
  const mid = (g: DrawGlyph) => { const [a, , b] = sh.inkBounds(g.g); return g.x + ((a + b) / 2) * g.scale * (g.sx ?? 1); }, near = 150 * paper.scale;
  const on = paper.glyphs.filter((g) => { const [a, , b] = sh.inkBounds(g.g); return g.slot && !g.mark && b > a && g.colour !== SLICE_STYLE.ink; });
  const over = (g: DrawGlyph, d: { slot?: string | null; x1: number; x2: number }) => g.slot === d.slot && mid(g) > d.x1 - near && mid(g) < d.x2 + near;
  const vowel = new Set([0x064e, 0x064f, 0x0650].map((c) => sh.glyphOf(c)));
  return { missing: on.filter((g) => !vowel.has(g.g) && !lines(mono).some((d) => over(g, d))).map((g) => `${g.slot} ${g.g}`), extra: lines(mono).filter((d) => !on.some((g) => over(g, d))).map((d) => d.slot) };
};

test("no colour on the page, and a line under every letter that has one on paper, in both scripts", () => {
  let n = 0;
  for (const ip of [false, true]) for (const [r, p] of PAGES) {
    const paper = lay(r, p, SLICE_STYLE, ip), mono = lay(r, p, MONO, ip), sh = ip ? indopak : madina;
    assert.deepEqual(hues(toSVG(mono, sh)), [], `${r} p${p}`);
    assert.ok(hues(toSVG(paper, sh)).length > 0, "broken input: the paper page has colours");
    assert.deepEqual(unmarked(sh, paper, mono), { missing: [], extra: [] }, `${r} p${p}`);
    n += lines(mono).length;
    // the letters and their signs are where they are on paper, line by line
    const place = (dl: DrawList) => dl.glyphs.map((g) => { const l = dl.lines.find((q, i) => dl.glyphs.indexOf(g) < q.glyphs[1])!; return `${g.g} ${g.x.toFixed(3)} ${(g.y - l.y).toFixed(3)}`; });
    if (p === 3) assert.deepEqual(place(mono), place(paper));
  }
  assert.ok(n > 100, `${n} lines under letters`);
  // broken input: the black page with no lines leaves its letters unmarked
  assert.ok(unmarked(madina, lay("warsh", 3, SLICE_STYLE), lay("warsh", 3, { ...MONO, letterLine: false })).missing.length > 10);
});

test("a letter's line is under its word, clear of the word's bar and of the line below", () => {
  const faults = (dl: DrawList) => {
    const out: string[] = [], bars = dl.decorations.filter((d) => d.kind === "bar") as ReturnType<typeof lines>;
    for (const d of lines(dl)) {
      if (!dl.words.some((w) => w.slot === d.slot && d.x1 > w.x0 - 120 * dl.scale && d.x2 < w.x1 + 120 * dl.scale)) out.push(`${d.slot} off its word`);
      for (const b of bars) if (b !== d && b.slot === d.slot && b.label !== "letter" && Math.min(b.x2, d.x2) > Math.max(b.x1, d.x1) && Math.abs(b.y - d.y) < (b.width + d.width) / 2 + 1) out.push(`${d.slot} on its bar`);
    }
    lineNeeds(madina, dl).forEach((x, i) => { if (x && (dl.lines[i + 1].y - dl.lines[i].y) / dl.scale < x + LINE_CLEAR - 1e-6) out.push(`line ${dl.lines[i].n} on the next`); });
    return out;
  };
  for (const [r, p] of PAGES) assert.deepEqual(faults(lay(r, p)), [], `${r} p${p}`);
  // broken inputs: the lines moved aside, and set at the bars' height
  const dl = lay("warsh", 3), bar = dl.decorations.find((d) => d.kind === "bar" && d.label !== "letter") as ReturnType<typeof lines>[number], w = dl.words.find((q) => q.slot === bar.slot)!;
  assert.ok(faults({ ...dl, decorations: dl.decorations.map((d) => (d.kind === "bar" && d.label === "letter" ? { ...d, x1: d.x1 - 900 * dl.scale, x2: d.x2 - 900 * dl.scale } : d)) }).some((x) => /off its word/.test(x)));
  assert.ok(faults({ ...dl, decorations: [...dl.decorations, { ...bar, label: "letter", x1: w.x0, x2: w.x1 }] }).some((x) => /on its bar/.test(x)));
  assert.ok(faults(layoutPage(madina, loadView("khalaf_an_hamzah", 7), { style: MONO, geometry: geom, legend: false })).some((x) => /on the next/.test(x)));
});

test("the Key's sample of each entry is the line the black and white page draws for it", () => {
  // (the legend's words are the catalogue's; here the rule's own name, a farsh feature's as labels.ts begins it)
  const label = (r: { cat: string; wajh: string }) => ({ bar: r.cat, legend: r.cat === "farsh_feature" ? `farsh · ${r.wajh}` : r.cat });
  type Entry = DrawList["legend"][number];
  const seen = new Set<string>();
  const faults = (sample: (e: Entry) => string) => PAGES.flatMap(([r, p]) => {
    const dl = layoutSpaced(madina, loadView(r, p), { style: MONO, geometry: geom, legend: false, label });
    const bars = dl.decorations.filter((d) => d.kind === "bar") as ReturnType<typeof lines>;
    return dl.legend.flatMap((e) => {
      const drawn = bars.filter((d) => (e.how === "letter" ? d.label === "letter" : d.label !== "letter" && d.name === (e.label === "farsh (word)" ? "farsh" : e.label)));
      const want = `bar${e.how === "letter" ? " letter" : drawn.some((d) => d.dash) ? " dash" : ""}`;
      seen.add(want);
      return drawn.length && sample(e) === want ? [] : [`${r} p${p} ${e.label}: ${sample(e)}, drawn ${drawn.length ? want : "nowhere"}`];
    });
  });
  assert.deepEqual(faults(monoSample), []);
  assert.ok(seen.has("bar letter") && seen.has("bar"), [...seen].join());
  // broken input: a letter's entry sampled as a word's bar
  assert.ok(faults((e) => (e.how === "word bar" && e.label.startsWith("farsh") ? "bar dash" : "bar")).length > 0);
});

test("two rules on one letter, one shown nowhere else: a line under it in that rule's colour, in black and white a second under its own", () => {
  for (const [rawi, page, slot] of [["susi", 6, "2:31:12"], ["warsh", 544, "58:13:1"]] as const) {
    const paper = lay(rawi, page, SLICE_STYLE), mono = lay(rawi, page), second = (dl: DrawList) => lines(dl).filter((d) => d.second);
    const [a, b] = [second(paper), second(mono)];
    assert.deepEqual([a.map((d) => d.slot), b.map((d) => d.slot)], [[slot], [slot]], `${rawi} p${page}`);
    assert.ok(a[0].colour !== SLICE_STYLE.ink && b[0].colour === MONO.ink, `${a[0].colour} ${b[0].colour}`);
    // the letter's own line over it, and white between the two
    const own = lines(mono).filter((d) => !d.second && d.slot === slot && Math.min(d.x2, b[0].x2) > Math.max(d.x1, b[0].x1));
    assert.ok(own.length > 0 && own.every((d) => b[0].y - d.y >= MONO.bar.step - 1e-6 && MONO.bar.step > MONO.bar.width), `${rawi} p${page}`);
  }
  // broken input: no such line
  SHARED_LINE.on = false;
  try { assert.equal(lines(lay("susi", 6, SLICE_STYLE)).length, 0); } finally { SHARED_LINE.on = true; }
});
