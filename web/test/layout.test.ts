/** Layout invariants over every exported page view, and line widths against the retired render/slice.py's measures. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { drawnItem, layoutPage, lineRuns, naturalWidth, pieces, sliceGeometry, verseOf, type Item, type PageView, type ViewLine } from "../src/layout.ts";
import { toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView, OLD_RENDERER, viewFiles } from "../scripts/node.ts";

const shaper = await loadShaper();
const views: PageView[] = viewFiles().map(({ rawi, page }) => loadView(rawi, page));
const geom = sliceGeometry(0.05, shaper.upem);
const textLines = (v: PageView) => v.lines.filter((l): l is Extract<ViewLine, { type: "text" }> => l.type === "text");
const items = (v: PageView): Item[] => textLines(v).flatMap((l) => l.items);

/** Each differing rule of a word whose mark colours no glyph with its rule: `under` names the later differing mark of
 *  the word that covers all its letters (layout.ts gives a letter the last mark's colour: one colour a letter), null
 *  when none does (a fault). Since stage 4 (the model's views) 10 words have two differing rules on one letter:
 *  al-Dūrī's and al-Sūsī's munfaṣil under the isqāṭ (2:31:12, 17:102:6, 34:40:7, 38:15:3), Warsh's naql under the
 *  hamzatayn (2:140:14, 58:13:1); how to show both is to be decided (docs/render.md, known limits). */
function undrawn(v: PageView, dl: ReturnType<typeof layoutPage>): { where: string; under: number | null }[] {
  const rules = new Map(v.rules.map((r) => [r.id, r]));
  const out: { where: string; under: number | null }[] = [];
  for (const it of items(v)) {
    if (it.t !== "word") continue;
    const ms = (drawnItem(it, "gap").marks ?? []).filter((m) => rules.get(m.rule)?.differs);
    ms.forEach((m, i) => {
      if (dl.glyphs.some((g) => g.slot === it.slot && g.rule === m.rule)) return;
      const later = ms.slice(i + 1).find((x) => x.rule !== m.rule && m.cp.every(([a, b]) => x.cp.some(([c, d]) => c <= a && b <= d)));
      out.push({ where: `${v.rawi} p${v.page} ${it.slot} rule ${m.rule} (${rules.get(m.rule)!.cat})`, under: later?.rule ?? null });
    });
  }
  return out;
}

test("every word item yields glyphs; every cp mark range colours a glyph", (t) => {
  let words = 0, ranges = 0;
  const shadowed: string[] = [];
  for (const v of views) {
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
    assert.deepEqual(dl.warnings, [], `${v.rawi} p${v.page}`);
    const bySlot = new Map<string, number>();
    for (const g of dl.glyphs) if (g.slot) bySlot.set(g.slot, (bySlot.get(g.slot) ?? 0) + 1);
    for (const ln of textLines(v)) for (const it of ln.items) {
      if (it.t !== "word") continue;
      words++;
      assert.ok((bySlot.get(it.slot) ?? 0) > 0, `${v.rawi} p${v.page} ${it.slot} has no glyphs`);
      // the ranges as drawn (the sajdah sign back in the text; the pause sign drawn apart), the indices the pieces carry
      for (const m of drawnItem(it, "gap").marks ?? []) {
        for (const [a, b] of m.cp) {
          ranges++;
          // the glyphs of this word whose cluster is in [a, b)
          const run = lineRuns(shaper, { ...ln, items: [it] })[0];
          assert.ok(run.pieces.some((p) => p.ch >= a && p.ch < b),
            `${v.rawi} p${v.page} ${it.slot} rule ${m.rule} [${a},${b}) colours no glyph`);
        }
      }
    }
    // every differing rule is drawn, or lies under a later differing rule's colour on the same letters
    for (const u of undrawn(v, dl)) {
      assert.ok(u.under !== null, `${u.where} not drawn`);
      shadowed.push(`${u.where} under rule ${u.under}`);
    }
  }
  t.diagnostic(`${views.length} views, ${words} word items, ${ranges} mark ranges; ${shadowed.length} differing rules ` +
    `under a later one's colour: ${shadowed.join("; ")}`);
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

test("rules that differ and aren't placed get a bar; farsh words with no differing letter a dashed bar; marks off draws neither", () => {
  for (const v of views) {
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
    const want = v.rules.filter((r) => r.differs && !r.placed && !r.off_page).length;
    const bars = dl.decorations.filter((d) => d.kind === "bar");
    assert.equal(bars.filter((b) => b.kind === "bar" && !b.dash).length, want, `${v.rawi} p${v.page} rule bars`);
    const farsh = items(v).filter((i) => i.t === "word" && i.farsh && !i.diff?.length).length;
    const fromView = items(v).reduce((a, i) => a + (i.t === "word" ? i.bars?.length ?? 0 : 0), 0);
    assert.equal(fromView, want, `${v.rawi} p${v.page}: the view's bars are its rules that differ and placed no letter`);
    assert.equal(bars.filter((b) => b.kind === "bar" && b.dash).length, farsh, `${v.rawi} p${v.page} farsh bars`);
    const off = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, marks: false });
    // with marks off only line numbers, sūrah headers (frames, ground, lozenges) and the print's sajdah lines remain
    const headerDeco = (d: (typeof off.decorations)[number]) => d.kind === "frame" || d.kind === "poly" || (d.kind === "rect" && d.colour === SLICE_STYLE.header.ground);
    assert.equal(off.decorations.filter((d) => !headerDeco(d) && d.kind !== "rule" && (d.kind !== "label" || d.size !== SLICE_STYLE.lineNumbers!.size)).length, 0);
    assert.ok(off.glyphs.every((g) => g.colour === SLICE_STYLE.ink && g.rule === undefined && g.join === undefined));
    assert.equal(off.glyphs.length, dl.glyphs.length);
  }
});

const measures = join(OLD_RENDERER, "measures_p019_widths.json");
test("line natural widths equal the retired render/slice.py's (Ḥafṣ, Warsh, al-Sūsī, page 19)", (t) => {
  const m = JSON.parse(readFileSync(measures, "utf8"));
  const sp = shaper.shapeWord(" ").advance;
  for (const rawi of ["hafs", "warsh", "susi"]) {
    const v = loadView(rawi, 19);
    // render/slice.py draws no ḥizb sign (schema 3's "hizb" items): measured without them; and it shapes the pause
    // sign into the word (no gap floor): measured so
    const got = v.lines.map((l) => naturalWidth(lineRuns(shaper, l, "word").filter((r) => r.kind !== "hizb"), sp));
    assert.deepEqual(got.map((w) => Math.round(w * 1000) / 1000), m.widths[rawi], rawi);
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
    assert.deepEqual(dl.lines.map((l) => l.naturalWidth), v.lines.map((l) => naturalWidth(lineRuns(shaper, l), sp)));
  }
  t.diagnostic("widths_all_p019.json carries only ratios (max/min/over_widest_hafs per rāwī), not widths: not compared");
});

test("tas-hīl dot letter: placed as checks/sheets/render.py (values from uharfbuzz + fontTools)", (t) => {
  let seen = 0;
  for (const rawi of ["ibn_wardan", "ibn_jammaz"]) {
    const v = loadView(rawi, 19);
    const i0 = items(v).find((i) => i.t === "word" && i.slot === "2:122:2");
    const it = i0 && i0.t === "word" ? drawnItem(i0) : i0;
    assert.ok(it && it.t === "word" && it.text && it.text.includes("\u06ec") && it.dot?.length, `${rawi} 2:122:2 has the dot letter`);
    const ref = JSON.parse(readFileSync(new URL("./dot_reference.json", import.meta.url), "utf8"));
    const r = ref[it.text!];
    assert.ok(r, "reference for this text (test/dot_reference.json, made by test/dot_reference.py)");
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

test("schema 5, the font block matches the font the shaper has", () => {
  for (const v of views) {
    assert.equal(v.schema, 5, `${v.rawi} p${v.page}`);
    assert.equal(v.font.sha256, shaper.config.sha256, `${v.rawi} p${v.page} font`);
    const map = Object.fromEntries(Object.entries(shaper.config.map).map(([k, c]) =>
      [`U+${(+k).toString(16).toUpperCase().padStart(4, "0")}`, `U+${c.toString(16).toUpperCase().padStart(4, "0")}`]));
    assert.deepEqual(v.font.map, map, `${v.rawi} p${v.page} font map`);
  }
});

test("āyah ends are drawn from the view's text; every line type is laid out", (t) => {
  const kinds: Record<string, number> = {};
  for (const v of views) {
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, marks: false });
    assert.equal(dl.lines.length, v.lines.length);
    for (const ln of v.lines) kinds[ln.type] = (kinds[ln.type] ?? 0) + 1;
    for (const ln of textLines(v)) for (const it of ln.items) {
      if (it.t !== "ayah") continue;
      assert.match(it.text, /^\u06dd[\u0660-\u0669]+$/u);
      assert.equal(it.text.slice(1), String(it.n).replace(/[0-9]/g, (d) => String.fromCharCode(0x0660 + +d)));
    }
    // a header: two frames (outer, inner), its ground and two lozenges
    const frames = dl.decorations.filter((d) => d.kind === "frame").length;
    const nh = v.lines.filter((l) => l.type === "surah_header").length;
    assert.equal(frames, 2 * nh, `${v.rawi} p${v.page} header frames`);
    assert.equal(dl.decorations.filter((d) => d.kind === "poly").length, 2 * nh, `${v.rawi} p${v.page} header lozenges`);
  }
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

test("verseOf: a word's verse in the view's own numbering (the next āyah end of its sūrah, or the last one + 1 over the page)", () => {
  for (const v of views) {
    const ends = items(v).filter((i): i is Extract<Item, { t: "ayah" }> => i.t === "ayah");
    for (const e of ends) assert.equal(verseOf(v, e.slot), e.n, `${v.rawi} p${v.page} ${e.slot}`);
    if (v.ayah_count === "kufi") {
      // the Kūfī numbering is the spine's: a word's verse is its slot's (no Kūfī āyah crosses a page)
      for (const it of items(v)) if (it.t === "word" && !it.added) assert.equal(verseOf(v, it.slot), +it.slot.split(":")[1], `${v.rawi} p${v.page} ${it.slot}`);
    }
  }
});

test("schema 3 signs: a ḥizb run before its word, the sajdah sign drawn back, one sajdah line per run of overline words", (t) => {
  let hizb = 0, sajdah = 0, rules = 0, overWords = 0;
  for (const v of views) {
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, marks: false });
    let want = 0;
    for (const ln of textLines(v)) {
      let inRun = false;
      ln.items.forEach((it, k) => {
        if (it.t === "hizb") {
          hizb++;
          const nx = ln.items[k + 1];
          assert.ok(nx && nx.slot.replace(/[a-h]$/u, "") === it.slot, `${v.rawi} p${v.page} ḥizb ${it.slot} before its word`);
        }
        if (it.t !== "word") return;
        if (it.sajdah !== undefined) {
          sajdah++;
          assert.ok(Array.from(drawnItem(it).text ?? drawnItem(it).hafs ?? "").includes("\u06e9"), `${v.rawi} ${it.slot}`);
        }
        if (it.overline) { overWords++; if (!inRun) want++; }
        inRun = !!it.overline;
      });
    }
    const got = dl.decorations.filter((d) => d.kind === "rule");
    rules += got.length;
    assert.equal(got.length, want, `${v.rawi} p${v.page} sajdah lines`);
    for (const d of got) if (d.kind === "rule") assert.ok(d.x2 > d.x1 && d.y > 0);
    const sign = shaper.glyphOf(0x06de);
    assert.ok(sign, "the font has a ḥizb sign glyph");
  }
  t.diagnostic(`${hizb} ḥizb items, ${sajdah} sajdah signs, ${overWords} overline words in ${rules} lines`);
  assert.ok(hizb > 0 && sajdah > 0 && rules > 0);
});
