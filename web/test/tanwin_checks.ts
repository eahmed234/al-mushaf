/**
 * The small ḍammah of a tanwīn read with ḍammah before a sākin (layout.ts `placeDamma`), checked on the page of each of its
 * places, for every rāwī, in both scripts (test/corpus_units.ts, unit `tanwin`; test/over_signs.test.ts reads the totals).
 */
import assert from "node:assert/strict";
import { layoutPage, overFont, overSigns, type DrawList, type FitLine, type PageView } from "../src/layout.ts";
import { indopakView } from "../src/indopak.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH } from "../src/justify.ts";
import { readerGeometry } from "../src/setting.ts";
import type { Shaper } from "../src/shape.ts";
import { SLICE_STYLE } from "../src/style.ts";

/** The twelve tanwīns before a sākin whose word opens with ḍammah (wafi_farsh/212-224.yaml), by page. */
export const TANWINS = [86, 135, 140, 156, 236, 259, 264, 284, 286, 360, 455, 519];
export const isDamm = (r: { cat: string; wajh: string }) => r.cat === "iltiqa_sakinayn_tanwin" && r.wajh === "damm";
/** The reader's page as the signs over a letter are measured on it. */
export const overGeometry = (madinah: Shaper) => ({ style: SLICE_STYLE, legend: false, geometry: readerGeometry(madinah.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH) });
const words = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((i) => i.t === "word" && i.text != null) as { slot: string; text: string }[];

/** The faults of a page's small ḍammahs: each on the upper stroke of its tanwīn; the strokes of a fatḥ where they were, those of a kasr
 *  lower, the ḍammah in the room they leave (no more than half of it over where their top was); no bar for it. */
export function dammFaults(sh: Shaper, v: PageView, dl: DrawList, bare: DrawList): { faults: string[]; fath: number; kasr: number } {
  const F = overFont(sh), out = { faults: [] as string[], fath: 0, kasr: 0 }, u = dl.scale;
  const box = (g: DrawList["glyphs"][number]) => { const [a, b, c, d] = sh.inkBounds(g.g); return { l: g.x + a * g.scale, r: g.x + c * g.scale, top: g.y - d * g.scale, foot: g.y - b * g.scale }; };
  for (const w of words(v)) {
    const r = v.rules.find((q) => q.slot === w.slot && isDamm(q)), kasr = /\u064d/u.test(w.text);
    if (!r || !(kasr || /\u064b/u.test(w.text))) continue;
    out[kasr ? "kasr" : "fath"]++;
    const say = (what: string) => out.faults.push(`${v.rawi} ${w.slot}: ${what}`);
    const strokes = (d: DrawList) => d.glyphs.find((g) => g.slot === w.slot && g.g === sh.glyphOf(kasr ? 0x064d : 0x064b))!;
    const sign = dl.glyphs.filter((g) => g.slot === w.slot && g.mark === "over" && g.g === F.damma);
    if (sign.length !== 1) { say(`${sign.length} small ḍammahs`); continue; }
    const s = box(sign[0]), t = box(strokes(dl)), t0 = box(strokes(bare)), down = (t.foot - t0.foot) / u;
    if (!(s.top < t.top && s.foot > t.top - 40 * u && s.foot < t.foot && s.r > t.l && s.l < t.r)) say("not on the upper stroke");
    if (kasr ? down <= 0 || t0.top - s.top > (s.foot - s.top) / 2 : down !== 0) say(`strokes ${down.toFixed(0)} lower`);
    if (sign[0].rule !== r.id || dl.decorations.some((d) => d.kind === "bar" && d.slot === w.slot && d.rule === r.id)) say("a bar beside its sign");
  }
  return out;
}

/** The page without the reading: no ḍammah is drawn, and the strokes stand where the font sets them. */
export const bare = (v: PageView) => ({ ...v, rules: v.rules.filter((r) => !isDamm(r)), lines: v.lines.map((l) => (l.type !== "text" ? l : { ...l, items: l.items.map((i) => (i.t === "word" ? { ...i, bars: undefined } : i)) })) }) as PageView;

/** One rāwī's page in one script (`v0` the built view; `fitLine` shares its fit between its two layouts): a tanwīn read with kasrah has no sign over a letter, each one read
 *  with ḍammah has its small ḍammah right, and nothing is warned of. The number of each tanwīn measured. `layout` in place of
 *  the real one: how a test makes the fault. */
export function checkTanwinPage(sh: Shaper, madinah: Shaper, v0: PageView, indopak: boolean, layout: typeof layoutPage = layoutPage, fitLine?: FitLine): { fath: number; kasr: number } {
  const v = indopak ? indopakView(v0) : v0;
  for (const r of v.rules) if (r.cat === "iltiqa_sakinayn_tanwin" && r.wajh === "kasr") assert.deepEqual(overSigns(overFont(sh), words(v).find((w) => w.slot === r.slot)!.text, [], [r]), []);
  if (!v.rules.some(isDamm)) return { fath: 0, kasr: 0 };
  const opt = { ...overGeometry(madinah), ...(fitLine ? { fitLine } : {}) }, dl = layout(sh, v, opt), f = dammFaults(sh, v, dl, layout(sh, bare(v), opt));
  assert.deepEqual(f.faults, []);
  assert.deepEqual(dl.warnings, []);
  return { fath: f.fath, kasr: f.kasr };
}
