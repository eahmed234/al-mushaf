/** The text the page draws for rules: the published catalogue's labels, never a key or wajh id (layer 4, item 1).
 *  The per-view check (test/view_checks.ts `checkLabels`) runs over the corpus in test/corpus.ts, unit `labels`. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { layoutPage, sliceGeometry, type PageView } from "../src/layout.ts";
import { legendOf, catalogueLabeller, maddLength, missingFeatureLabels } from "../src/labels.ts";
import { farshKeySaid, farshSaid, saidLabeller } from "../src/labels_said.ts";
import { useLang } from "../src/i18n.ts";
import { farshText } from "../src/pack.ts";
import type { SlimCatalogue } from "../src/publish.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, publishedCatalogue, publishedIndex, REPO } from "../scripts/node.ts";
import { noFailures, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";
import { viewsDir } from "./units/drawing.ts";

const published = publishedIndex();
const shaper = await loadShaper();
const geom = sliceGeometry(0.05, shaper.upem);
const cats = new Map<string, SlimCatalogue>();
const catOf = (rawi: string) => {
  if (!cats.has(rawi)) cats.set(rawi, publishedCatalogue(rawi)!);
  return cats.get(rawi)!;
};

test("the key's line: a rule and its way, and only one of them where it says all of the other", () => {
  assert.equal(legendOf("madd al-badal", "tawassuṭ"), "madd al-badal · tawassuṭ");
  assert.equal(legendOf("naql of a hamzah's vowel to the sākin before it", "naql of the hamzah's vowel to the sākin before it"), "naql of the hamzah's vowel to the sākin before it");
  assert.equal(legendOf("ibdāl", "ibdāl of the sākin hamzah"), "ibdāl of the sākin hamzah");
  assert.equal(legendOf("ibdāl of the sākin hamzah", "the sākin hamzah turned into a madd letter"), "ibdāl of the sākin hamzah: turned into a madd letter");
  // which of the two it is, is never left out
  assert.equal(legendOf("imālah and taqlīl", "taqlīl"), "imālah and taqlīl · taqlīl");
  assert.equal(legendOf("idghām of nūn into yāʾ with or without ghunnah", "idghām with ghunnah"), "idghām of nūn into yāʾ with or without ghunnah · idghām with ghunnah");
  assert.equal(legendOf("ibdāl of the sākin hamzah", "the sākin hamzah pronounced"), "ibdāl of the sākin hamzah · the sākin hamzah pronounced");
  assert.equal(legendOf("الإمالة والتقليل", "تقليل"), "الإمالة والتقليل · تقليل");
  // alike, and not the same
  assert.equal(legendOf("ibdāl of the sākin hamzah", "ibdāl of the hamzah with a kasrah"), "ibdāl of the sākin hamzah · ibdāl of the hamzah with a kasrah");
});

pageTest("bar and legend text is the catalogue's labels; no id is drawn", { skip: !published && "nothing published (npm run assets)" }, async (t) => {
  const r = await usable("views");
  noFailures(r, "labels");
  const withLabels = Object.entries(r.contrib).filter(([, c]) => c.labels);
  const unlabelled = new Map<string, number>();
  for (const [, c] of withLabels) for (const [k, n] of c.labels.unlabelled as [string, number][]) unlabelled.set(k, (unlabelled.get(k) ?? 0) + n);
  t.diagnostic(`${withLabels.length} views, ${total(r, (c) => c.labels?.bars ?? 0)} rule bars, ${total(r, (c) => c.labels?.labelled ?? 0)} labelled; unlabelled ${JSON.stringify([...unlabelled])}`);
  assert.equal(unlabelled.size, 0);
  // no text is painted under a word (with or without a labeller): the bar carries its name only for a tooltip
  const id = withLabels.find(([, c]) => c.labels.hasBars)![0];
  const v: PageView = JSON.parse(readFileSync(join(viewsDir(), `${id}.json`), "utf8"));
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

test("the reader's labels are in the interface's language, the checks' in English whatever it is; the reader takes no other", () => {
  const cat = { keys: [{ key: "badal", label: "madd al-badal", labels: { tawassut: { en: "tawassuṭ (4 ḥarakāt)", ar: "التوسط" } } }] } as unknown as SlimCatalogue;
  const badal = { cat: "badal", wajh: "tawassut", slot: "2:3:1" }, ishmam = { cat: "farsh_feature", wajh: "ishmam", slot: "2:11:3" };
  const english = [badal, ishmam].map(catalogueLabeller(cat));
  assert.deepEqual([badal, ishmam].map(saidLabeller(cat)), english);
  useLang("ar");
  try {
    assert.deepEqual([badal, ishmam].map(catalogueLabeller(cat)), english);
    const [b, i] = [badal, ishmam].map(saidLabeller(cat));
    assert.equal(b!.bar, "التوسط");
    for (const x of [b!.legend, i!.bar, i!.legend]) assert.ok(/[\u0600-\u06ff]/.test(x) && !english.some((e) => e!.legend === x), x);
  } finally { useLang("en"); }
  const takes = (text: string) => /^(?:import|export) [^;]*\bcatalogueLabeller\b/m.test(text);
  const src = join(REPO, "web/src");
  assert.deepEqual(readdirSync(src, { recursive: true, encoding: "utf8" }).filter((f) => f.endsWith(".ts") && takes(readFileSync(join(src, f), "utf8"))).sort(), ["labels.ts", "labels_said.ts"]);
  assert.ok(takes('import { catalogueLabeller } from "./labels.ts";'));   // (broken input)
});

test("every farsh feature of the engine's closed set has a label", () => {
  // mushaf_core/farsh_features.py: FARSH_FEATURES = {"name": (...), ...}
  const py = readFileSync(join(REPO, "mushaf_core/farsh_features.py"), "utf8");
  const block = /^FARSH_FEATURES = \{([\s\S]*?)^\}/m.exec(py);
  assert.ok(block, "FARSH_FEATURES not found in mushaf_core/farsh_features.py");
  const names = [...block[1].matchAll(/^\s*"([a-z_]+)":/gm)].map((m) => m[1]);
  assert.ok(names.includes("ishmam") && names.includes("ikhtilas"), `parsed ${names}`);
  assert.deepEqual(missingFeatureLabels(names), []);
  // broken input: a feature name the engine adds and the web does not label is caught
  assert.deepEqual(missingFeatureLabels([...names, "imalah_sughra"]), ["imalah_sughra"]);
});

test("a farsh wajh and its key in a sentence: two wujūh of a word told apart by their feature, the key by its place", () => {
  const [a, b] = ["x +ishmam@2", "x"];
  assert.deepEqual([farshSaid(a), farshSaid(b)], ["x ishmām", "x"]);
  assert.equal(farshText(a), farshText(b));   // (broken input: the word alone says the two the same)
  assert.equal(farshKeySaid({ slot: "1:6:2", verse: 6 }), "farsh 1:6");
  assert.equal(farshKeySaid({ slot: "2:220:3", verse: 219 }, true), "farsh 2:219 (Ḥafṣ 2:220)");
});

test("a madd length is read from its label, and nothing else is", () => {
  assert.deepEqual(maddLength("qaṣr, 1 alif"), { name: "qaṣr", alifs: 1 });
  assert.deepEqual(maddLength("tawassuṭ, 2 alifs (4 ḥarakāt)"), { name: "tawassuṭ", alifs: 2 });
  assert.deepEqual(maddLength("ṭūl / ishbāʿ, 3 alifs (6 ḥarakāt)"), { name: "ṭūl", alifs: 3 });
  // broken inputs: a label that says more than the length, and one with none
  for (const x of ["madd, 3 alifs (6 ḥarakāt) + idghām with ishmām", "qaṣr", "rawm (part of the vowel is read) + qaṣr", "fatḥ"]) assert.equal(maddLength(x), null, x);
});
