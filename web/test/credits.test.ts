/** The credits (src/credits.ts): everything published that is another's has a line, and every licence linked is published whole. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { WORKS } from "../src/books.ts";
import { CREDITS, creditsHtml, type Credit } from "../src/credits.ts";
import { useLang } from "../src/i18n.ts";
import { landingCredits } from "../scripts/landing_html.ts";
import { REPO } from "../scripts/node.ts";
import { licenceFiles } from "../vite.config.ts";

const read = (f: string) => readFileSync(join(REPO, f), "utf8");
const packages = [...Object.keys(JSON.parse(read("web/package.json")).dependencies), ...Object.keys(JSON.parse(read("mobile/package.json")).dependencies)];
const parts = [...packages, ...readdirSync(join(REPO, "web/src/fonts")), ...readdirSync(join(REPO, "web/licenses")), "hb-madina.otf", "indopak.otf"];

test("every package, font and licence of the builds has a line, and no line is of something gone", () => {
  const uncredited = (of: readonly string[], list = CREDITS) => of.filter((p) => !list.some((c) => c.of?.includes(p)));
  assert.deepEqual(uncredited(parts), []);
  assert.deepEqual(uncredited([...parts, "left-pad"]), ["left-pad"], "broken input");
  assert.deepEqual(CREDITS.flatMap((c) => c.of ?? []).filter((p) => !parts.includes(p)), []);
});

test("each licence linked is a file of the build that names its holder", () => {
  const out = licenceFiles();
  // the two of the page's fonts and QUL's are written by scripts/assets.mjs
  const made = new Set(["/hb-madina.otf.LICENSE.txt", "/indopak16/CREDIT.txt"]);
  const faults = (list: readonly Credit[]) => list.filter((c) => c.text && !made.has(c.text)).flatMap((c) => {
    const from = out.get(c.text!.slice(1));
    return !from || !existsSync(from) ? [`${c.name.en}: no ${c.text}`] : /copyright/i.test(readFileSync(from, "utf8")) ? [] : [`${c.name.en}: no holder`];
  });
  assert.deepEqual(faults(CREDITS), []);
  assert.deepEqual(faults([{ ...CREDITS[0], text: "/licenses/none.txt" }]), ["The readings: no /licenses/none.txt"]);
  for (const c of CREDITS) assert.ok(!c.text || c.licence, `${c.name.en}: a text and no licence named`);
});

test("HarfBuzz's and Capacitor's notices are those of the packages installed", () => {
  assert.ok(read("web/licenses/harfbuzz.txt").includes(read("web/node_modules/harfbuzzjs/LICENSE").trim()));
  assert.ok(read("web/licenses/harfbuzz.txt").includes(`harfbuzzjs ${JSON.parse(read("web/package.json")).dependencies.harfbuzzjs}`));
});

test("the lists: the phone app's shell is credited in the app alone, in both languages", () => {
  assert.match(creditsHtml(true), /Capacitor/);
  assert.doesNotMatch(creditsHtml(false), /Capacitor/);
  assert.doesNotMatch(landingCredits(), /Capacitor/);
  // the page about it says what is ours in its own words and has the books as a bibliography; the rest is a list of others' work
  const listed = (c: Credit) => landingCredits().includes(`<b>${c.name.en}</b>`);
  for (const c of CREDITS.filter((c) => !c.app)) assert.equal(listed(c), !c.ours && !c.books, c.name.en);
  assert.deepEqual(CREDITS.filter((c) => c.ours || c.books).map((c) => c.name.en), ["The readings", "The books and the two poems", "The code of Wujūh"]);
  for (const w of WORKS.flatMap((g) => g.works)) assert.ok(creditsHtml(false).includes(`>${w.title.en}</a>`), w.title.en);
  useLang("ar");
  try { for (const c of CREDITS) assert.ok(!c.what || (creditsHtml(true).includes(c.what.ar) && /[\u0600-\u06ff]/.test(c.what.ar)), c.name.en); } finally { useLang("en"); }
});

/** What a line of a list with no sentence of what it is for would leave behind: an empty place, or a word of the code's. */
const hollow = (html: string) => html.match(/<span>\s*<\/span>|<div>\s*<\/div>|undefined|<\/(?:a|b)>\s+<\/div>/g) ?? [];

test("a credit that says no more than its name and licence leaves nothing empty behind, in either language", () => {
  const bare = CREDITS.filter((c) => !c.what);
  assert.deepEqual(bare.map((c) => c.name.en), ["Noto Sans Arabic"]);
  for (const lang of ["en", "ar"] as const) {
    useLang(lang);
    try {
      for (const html of [creditsHtml(false), creditsHtml(true), landingCredits(lang)]) {
        assert.deepEqual(hollow(html), [], lang);
        for (const c of bare) assert.ok(html.includes(`<b>${c.name.en}</b>`) && html.includes(c.licence![lang]), c.name.en);
      }
    } finally { useLang("en"); }
  }
  assert.deepEqual(hollow('<li><b>x</b><span></span></li><li><div><b>x</b> </div> <span>undefined</span></li>'), ["<span></span>", "</b> </div>", "undefined"], "broken input");
});
