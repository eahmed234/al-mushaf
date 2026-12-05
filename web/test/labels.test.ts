/** The text the page draws for rules: the published catalogue's labels, never a key or wajh id (layer 4, item 1). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { layoutPage, sliceGeometry, type PageView } from "../src/layout.ts";
import { catalogueLabeller, missingFeatureLabels } from "../src/labels.ts";
import type { SlimCatalogue } from "../src/publish.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView, REPO, viewFiles } from "../scripts/node.ts";

const OPTS = join(REPO, "web/public/options");
const shaper = await loadShaper();
const geom = sliceGeometry(0.05, shaper.upem);
const cats = new Map<string, SlimCatalogue>();
const catOf = (rawi: string) => {
  if (!cats.has(rawi)) cats.set(rawi, JSON.parse(readFileSync(join(OPTS, `${rawi}.json`), "utf8")));
  return cats.get(rawi)!;
};

test("bar and legend text is the catalogue's labels; no id is drawn", { skip: !existsSync(OPTS) && "no web/public/options (npm run assets)" }, (t) => {
  let bars = 0, labelled = 0, unlabelled = new Map<string, number>();
  const views: PageView[] = viewFiles().filter(({ rawi }) => existsSync(join(OPTS, `${rawi}.json`))).map(({ rawi, page }) => loadView(rawi, page));
  for (const v of views) {
    const label = catalogueLabeller(catOf(v.rawi));
    // every drawn word is a label the catalogue gives (bar, or legend entry), or the farsh bar's or letters' own
    const allowed = new Set<string>(["farsh", "farsh ?", "farsh (word) (word bar)", "farsh (letter)"]);
    for (const r of v.rules) {
      const l = label(r);
      if (l) for (const x of [l.bar, `${l.legend} (letter)`, `${l.legend} (word bar)`]) allowed.add(x);
    }
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, label });
    for (const d of dl.decorations) {
      if (d.kind === "label" && d.size !== SLICE_STYLE.lineNumbers!.size) assert.ok(allowed.has(d.text), `${v.rawi} p${v.page}: drawn text not a label: ${JSON.stringify(d.text)}`);
    }
    for (const d of dl.decorations) {
      if (d.kind !== "bar" || d.dash) continue;
      bars++;
      const r = v.rules.find((x) => x.id === d.rule)!;
      if (label(r)) labelled++;
      else unlabelled.set(`${r.cat}:${r.wajh}`, (unlabelled.get(`${r.cat}:${r.wajh}`) ?? 0) + 1);
    }
  }
  t.diagnostic(`${views.length} views, ${bars} rule bars, ${labelled} labelled; unlabelled ${JSON.stringify([...unlabelled])}`);
  assert.equal(unlabelled.size, 0);
  // no text is painted under a word (with or without a labeller): the bar carries its name only for a tooltip
  const v = views.find((x) => x.lines.some((l) => l.type === "text" && l.items.some((i) => i.t === "word" && i.bars?.length)))!;
  for (const lab of [undefined, catalogueLabeller(catOf(v.rawi))]) {
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, label: lab });
    assert.equal(dl.decorations.filter((d) => d.kind === "label" && d.role !== "line" && d.role !== "legend").length, 0);
  }
});

test("the labeller: a place key before its category, the wajh label cut at its first gloss, null where none", () => {
  const cat = {
    keys: [
      { key: "badal", label: "madd al-badal", labels: { tawassut: { en: "tawassuṭ, 2 alifs (4 ḥarakāt)", ar: "التوسط" } } },
      { key: "badal@2:1:1", label: "madd al-badal", labels: { qasr: { ar: "القصر" } } },
      { key: "farsh_feature" },
    ],
  } as unknown as SlimCatalogue;
  const l = catalogueLabeller(cat);
  assert.deepEqual(l({ cat: "badal", wajh: "tawassut", slot: "2:3:1" }), { bar: "tawassuṭ", legend: "madd al-badal · tawassuṭ" });
  assert.deepEqual(l({ cat: "badal", wajh: "qasr", slot: "2:1:1" }), { bar: "القصر", legend: "madd al-badal · القصر" });
  assert.equal(l({ cat: "badal", wajh: "qasr", slot: "2:3:1" }), null);
  // a farsh feature is no catalogue key: labels.ts's own name for it; an unknown name gets none
  assert.deepEqual(l({ cat: "farsh_feature", wajh: "ishmam", slot: "2:11:3" }), { bar: "ishmām", legend: "farsh · ishmām" });
  assert.equal(l({ cat: "farsh_feature", wajh: "rawm", slot: "2:11:3" }), null);
});

test("every farsh feature of the engine's closed set has a label", () => {
  // mushaf_data/farsh_features.py: FARSH_FEATURES = {"name": (...), ...}
  const py = readFileSync(join(REPO, "mushaf_data/farsh_features.py"), "utf8");
  const block = /^FARSH_FEATURES = \{([\s\S]*?)^\}/m.exec(py);
  assert.ok(block, "FARSH_FEATURES not found in mushaf_data/farsh_features.py");
  const names = [...block[1].matchAll(/^\s*"([a-z_]+)":/gm)].map((m) => m[1]);
  assert.ok(names.includes("ishmam") && names.includes("ikhtilas"), `parsed ${names}`);
  assert.deepEqual(missingFeatureLabels(names), []);
  // broken input: a feature name the engine adds and the web does not label is caught
  assert.deepEqual(missingFeatureLabels([...names, "imalah_sughra"]), ["imalah_sughra"]);
});
