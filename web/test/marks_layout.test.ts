/** The marks under the words and the colour key: no text is painted under a word (the colour carries it; the legend and
 *  the word card name it, as the prints key their colours on their own pages), a bar stops short of its word's ends so
 *  neighbouring bars stand apart, and the legend is measured cells that wrap (`legendCells`). `markOverlaps` checks all
 *  of it. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { layoutPage, legendCells, LEGEND, type Decoration, type DrawList, type LegendEntry, type PageView } from "../src/layout.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH } from "../src/justify.ts";
import { layoutSpaced, readerGeometry } from "../src/setting.ts";
import { toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { catalogueLabeller } from "../src/labels.ts";
import { slimCatalogue } from "../src/publish.ts";
import { pageChoice, resolve } from "../src/pack.ts";
import { decodeHash, wholeChoice } from "../src/options.ts";
import { BAR_GAP, markOverlaps } from "../src/marks_check.ts";
import { loadShaper, REPO } from "../scripts/node.ts";
import { loadPack } from "./packs.ts";

const shaper = await loadShaper();
const geom = readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH);
const OPT = join(REPO, "build/pack/options");
const ok = existsSync(join(REPO, "build/pack/madinah15/warsh")) && existsSync(OPT);
const cat = (rawi: string) => slimCatalogue(JSON.parse(readFileSync(join(OPT, `${rawi}.json`), "utf8")));
/** A pack page laid out with a choice given as the reader's hash (`c=key.wajh,…`). */
function page(rawi: string, p: number, hash = "", lay = layoutSpaced): DrawList {
  const c = cat(rawi);
  const want = decodeHash(hash, (key) => c.keys.find((k) => k.key === key)?.wujuh.map((w) => w.wajh)).choice;
  const pack = loadPack(rawi, p);
  const view: PageView = resolve(pack, pageChoice(pack, wholeChoice(c, want)).choice);
  return lay(shaper, view, { style: SLICE_STYLE, geometry: geom, label: catalogueLabeller(c) });
}
const PAGE3_HASH = "#r=warsh&p=3&c=badal.tawassut,hamzatayn.ibdal,imala_ya.taqlil,madd_arid.ishba";

test("The Warsh p3 and the sheets' pages: no text under a word, bars apart, the legend's cells apart", { skip: !ok && "no packs" }, () => {
  for (const [r, p, h] of [["warsh", 3, PAGE3_HASH], ["khalaf_an_hamzah", 3, ""], ["susi", 3, ""], ["ibn_wardan", 235, ""]] as const) {
    const dl = page(r, p, h);
    assert.deepEqual(markOverlaps(shaper, dl), [], `${r} p${p}`);
    const bars = dl.decorations.filter((d) => d.kind === "bar");
    if (r === "warsh" || r === "khalaf_an_hamzah") assert.ok(bars.length > 0, `${r} p${p} has bars`);
    assert.ok(dl.decorations.every((d) => d.kind !== "label" || d.role !== "bar"), "no bar label");
    assert.ok(bars.every((b) => b.name || b.dash), `${r} p${p}: every rule bar has its name (for a tooltip)`);
    assert.ok(dl.legend.length > 0);
  }
  // broken input: the lines left on the even pitch, a bar of p. 7 lies on a mark of the line under it
  assert.deepEqual(markOverlaps(shaper, page("khalaf_an_hamzah", 7)), []);
  assert.ok(markOverlaps(shaper, page("khalaf_an_hamzah", 7, "", layoutPage)).some((o) => o.kind === "bar-glyph"));
});

test("broken inputs: a label under a word over its neighbour's, bars end to end, a bar on a letter, legend cells on each other", { skip: !ok && "no packs" }, () => {
  const dl = page("warsh", 3, PAGE3_HASH);
  const bars = dl.decorations.filter((d): d is Extract<Decoration, { kind: "bar" }> => d.kind === "bar");
  const add = (...ds: Decoration[]): DrawList => ({ ...dl, decorations: [...dl.decorations, ...ds] });
  const kinds = (x: DrawList) => new Set(markOverlaps(shaper, x).map((o) => o.kind));
  // broken input: a catalogue sentence under two neighbouring bars
  const lab = (b: (typeof bars)[number]): Decoration => ({ kind: "label", x: (b.x1 + b.x2) / 2, y: b.y + 11, text: "naql of the hamzah's vowel to the sākin before it", size: 9, colour: b.colour, anchor: "middle", font: "sans-serif", role: "bar" });
  const [b0, b1] = [...bars].sort((a, b) => a.y - b.y || a.x1 - b.x1);
  assert.ok(kinds(add(lab(b0), lab(b0))).has("label-label"));
  // bars of neighbouring words with no inset: end to end, a word gap apart
  const near: Decoration = { ...b0, x1: b0.x2 + 3, x2: b0.x2 + 40, slot: "x:y:z" };
  assert.ok(kinds(add(near)).has("bar-bar"));
  // a bar drawn across a line's letters (at the next line's baseline)
  const on: Decoration = { ...b1, y: dl.lines[1].y - 5 * dl.scale * 20 };
  assert.ok(kinds(add(on)).has("bar-glyph"));
  // two legend entries on one cell
  const t: Decoration = { kind: "label", x: 100, y: dl.height - 30, text: "madd al-badal · tawassuṭ (word bar)", size: 12, colour: "#000", anchor: "start", font: "sans-serif", role: "legend" };
  assert.ok(kinds(add(t, { ...t, x: 160 })).has("legend-legend"));
  assert.ok(BAR_GAP >= 6);
});

test("legendCells: long entries wrap, no two cells share space, every cell inside the line unless alone in its row", () => {
  const e = (label: string): LegendEntry => ({ colour: "#000", label, how: "word bar" });
  const leg = ["madd al-badal · tawassuṭ", "naql of a hamzah's vowel to the sākin before it · naql of the hamzah's vowel to the sākin before it",
    "farsh", "ibdāl of the sākin hamzah · the sākin hamzah turned into a madd letter matching the vowel before it", "x"].map(e);
  const cells = legendCells(leg, 20, 1020, 500);
  for (let i = 0; i < cells.length; i++) {
    const a = cells[i];
    assert.ok(a.x + a.w <= 1020 || a.x === 20, `cell ${i} past the line`);
    for (let j = i + 1; j < cells.length; j++) {
      const b = cells[j];
      assert.ok(a.y !== b.y || a.x + a.w <= b.x || b.x + b.w <= a.x, `cells ${i} and ${j} overlap`);
    }
  }
  assert.ok(new Set(cells.map((c) => c.y)).size >= 2, "wrapped");
  // broken input: the fixed three columns of before (333 px each) put a long entry over the next column's
  const fixed = leg.map((x, k) => ({ x: 20 + (k % 3) * 333, y: 500 + Math.floor(k / 3) * LEGEND.row, w: cells[k].w }));
  assert.ok(fixed.some((a, i) => fixed.some((b, j) => j > i && a.y === b.y && a.x + a.w > b.x && b.x + b.w > a.x)));
});

test("the SVG carries a bar's name as its tooltip, and no text under the words", { skip: !ok && "no packs" }, () => {
  const dl = page("warsh", 3, PAGE3_HASH);
  const svg = toSVG(dl, shaper);
  const named = dl.decorations.filter((d) => d.kind === "bar" && d.name);
  assert.ok(named.length > 0);
  assert.equal((svg.match(/<title>/g) ?? []).length, named.length);
  // the only text in the page's SVG is the line numbers and the legend
  const texts = dl.decorations.filter((d) => d.kind === "label");
  assert.ok(texts.every((d) => d.kind === "label" && (d.role === "line" || d.role === "legend")));
  // with the legend off (the reader writes it as HTML) the draw list still lists it, and draws none
  const off = layoutPage(shaper, resolve(loadPack("warsh", 3)), { style: SLICE_STYLE, geometry: geom, label: catalogueLabeller(cat("warsh")), legend: false });
  assert.ok(off.legend.length > 0 && off.decorations.every((d) => d.kind !== "label" || d.role !== "legend"));
});
