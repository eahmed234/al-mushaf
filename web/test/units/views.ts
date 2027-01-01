/** The unit `views`: layout.test.ts, parity.test.ts (page views), labels.test.ts, setting.test.ts. */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { FitLine, PageView } from "../../src/layout.ts";
import { marginWords, PARTS, wordsBefore } from "../../src/juzquarters.ts";
import { catalogueLabeller } from "../../src/labels.ts";
import type { SlimCatalogue } from "../../src/publish.ts";
import { need, publishedCatalogue, REPO, SHAPES, SHAPES_HOW, VIEW_HOW, type Shapes } from "../../scripts/node.ts";
import { memoFit } from "../fits.ts";
import { checkCompare, checkLabels, checkQuarters, checkShaped, checkView } from "../view_checks.ts";
import { byPage, ctx, initCtx, pageOf, stems, viewsDir } from "./drawing.ts";
import { sha256, type Part, type Unit } from "./unit.ts";

// The twenty ruwāt's views of a page are one job: the lines they share are fitted once (fits.ts `memoFit`), and a
// view is parsed once for its layouts. Part `views` reads the view alone;
// part `shaped` the view and HarfBuzz's file; part `labels` the view and its rāwī's published catalogue: a catalogue
// whose labels change re-runs only that part; part `compare` the view and Ḥafṣ's of the same page.

/** Every answer labels.ts `catalogueLabeller` can give from a catalogue: per category or key and wajh, and per place
 *  only where the place's answer is another (a place entry that labels as its category does changes nothing drawn). */
export function labelsOf(cat: SlimCatalogue): string {
  const label = catalogueLabeller(cat);
  const wujuh = new Map<string, Set<string>>();   // what can be asked of: a key's name before its `@slot`, a category
  for (const k of cat.keys)
    for (const c of [k.key.split("@")[0], k.category ?? ""])
      for (const w of Object.keys(k.labels ?? {})) wujuh.set(c, (wujuh.get(c) ?? new Set()).add(w));
  const out: unknown[] = [];
  for (const [c, ws] of [...wujuh].sort(([a], [b]) => (a < b ? -1 : 1))) for (const wajh of [...ws].sort()) out.push([c, wajh, label({ cat: c, wajh, slot: "" })]);
  for (const k of [...cat.keys].sort((a, b) => (a.key < b.key ? -1 : 1))) {
    const [c, slot] = k.key.split("@");
    if (slot === undefined) continue;
    for (const wajh of Object.keys(k.labels ?? {}).sort()) {
      const at = label({ cat: c, wajh, slot }), any = label({ cat: c, wajh, slot: "" });
      if (JSON.stringify(at) !== JSON.stringify(any)) out.push([k.key, wajh, at]);
    }
  }
  return JSON.stringify(out);
}
const catalogues = new Map<string, { cat: SlimCatalogue; hash: string }>();
function publishedOf(rawi: string): { cat: SlimCatalogue; hash: string } | null {
  let c = catalogues.get(rawi);
  if (!c) {
    const cat = publishedCatalogue(rawi);
    if (!cat) return null;
    c = { cat, hash: sha256(labelsOf(cat)) };
    catalogues.set(rawi, c);
  }
  return c;
}
let shapedTexts: { texts: Set<string>; hash: string } | undefined;
function shaped(): { texts: Set<string>; hash: string } {
  if (!shapedTexts) {
    const bytes = readFileSync(need(SHAPES, SHAPES_HOW));
    // (the texts alone are kept: the file's glyphs are 100 MB, in each worker)
    shapedTexts = { texts: new Set((JSON.parse(bytes.toString("utf8")) as Shapes).words.map((w) => w.text)), hash: sha256(bytes) };
  }
  return shapedTexts;
}

/** The quarters of the juzʾ (the Indo-Pak divisions): their words by the word before each, the same for every rāwī. */
const QUARTERS = join(REPO, "data/layout/juz_quarters_indopak13.json");
let quarters: { words: ReadonlyMap<string, string>; hash: string } | undefined;
function quarterWords(): { words: ReadonlyMap<string, string>; hash: string } {
  if (!quarters) {
    const dir = viewsDir(), data = JSON.parse(readFileSync(QUARTERS, "utf8")) as { words: Record<string, string>; marks: { at: string }[] };
    const before = wordsBefore(stems(dir, VIEW_HOW).filter((s) => s.startsWith("hafs_p")).map((s) => [+pageOf(s), JSON.parse(readFileSync(join(dir, `${s}.json`), "utf8")) as PageView]));
    const words = marginWords({ words: PARTS.map((p) => data.words[p]), before: data.marks.map((m) => before.get(m.at) ?? m.at) });
    quarters = { words, hash: sha256(JSON.stringify([...words])) };
  }
  return quarters;
}
/** Ḥafṣ's view of a page, which the other nineteen are compared with. */
let beside: { page: string; view: PageView; hash: string } | undefined;
function hafsAt(page: string): { view: PageView; hash: string } {
  if (beside?.page !== page) {
    const bytes = readFileSync(join(viewsDir(), `hafs_p${page}.json`));
    beside = { page, view: JSON.parse(bytes.toString("utf8")) as PageView, hash: sha256(bytes) };
  }
  return beside;
}
let fits: { page: string; fit: FitLine } | undefined;
export const views: Unit = {
  id: "views",
  files: [QUARTERS],
  items: () => byPage(stems(viewsDir(), VIEW_HOW)),
  chunk: 20,
  weight: 5,
  group: pageOf,
  init: initCtx,
  prepare(id) {
    const bytes = readFileSync(join(viewsDir(), `${id}.json`));
    const hash = sha256(bytes);
    let view: PageView | undefined;
    const parsed = () => (view ??= JSON.parse(bytes.toString("utf8")) as PageView);
    if (fits?.page !== pageOf(id)) fits = { page: pageOf(id), fit: memoFit() };
    const fitLine = fits.fit;
    const parts: Part[] = [{ name: "views", key: hash, run: () => checkView(ctx(), parsed(), fitLine) },
      { name: "shaped", key: sha256(hash, shaped().hash), run: () => checkShaped(shaped().texts, parsed()) },
      { name: "quarters", key: sha256(hash, quarterWords().hash), run: () => checkQuarters(ctx(), parsed(), quarterWords().words, fitLine) }];
    if (!id.startsWith("hafs_p")) {
      const hafs = hafsAt(pageOf(id));
      parts.push({ name: "compare", key: sha256(hash, hafs.hash), run: () => checkCompare(parsed(), hafs.view) });
    }
    const published = publishedOf(id.replace(/_p\d{3}$/, ""));
    if (published) parts.push({ name: "labels", key: sha256(hash, published.hash), run: () => checkLabels(ctx(), parsed(), published.cat, fitLine) });
    return { parts };
  },
};
