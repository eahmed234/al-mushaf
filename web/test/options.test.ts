/** The options UI's pure parts: URL-hash state, the cite sanitiser on the real catalogues, page keys and fixes, and
 *  hit-testing word boxes from a draw list. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { decodeHash, encodeHash, exceptionNote, fixes, pageKeys, placeOf, type Catalogue } from "../src/options.ts";
import { ARABIC, allCites, assertNoBookText, assertPublic, publicLabel, reduceCite, slimCatalogue } from "../src/publish.ts";
import { hitTest, layoutPage, verseOf, type PageView } from "../src/layout.ts";
import { madinaGeometry } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { resolve, Refused } from "../src/pack.ts";
import { loadShaper, loadView, PUBLISHED_PACKS, REPO, VIEWS } from "../scripts/node.ts";
import { loadPack } from "./packs.ts";

const OPT = join(REPO, "build/pack/options");
const cat = (rawi: string): Catalogue => slimCatalogue(JSON.parse(readFileSync(join(OPT, `${rawi}.json`), "utf8")));

test("URL hash: state round-trips, farsh wujūh as indices", () => {
  const c = cat("warsh");
  const wujuhOf = (k: string) => c.keys.find((x) => x.key === k)?.wujuh.map((w) => w.wajh);
  const farsh = c.keys.find((k) => k.kind === "farsh" && k.wujuh.length > 1)!;
  const s = {
    rawi: "warsh", page: 19, highlight: true, marks: false, fit: "natural" as const, cmp: "qalun",
    choice: { badal: "tul", madd_arid: "ishba", [farsh.key]: farsh.wujuh[1].wajh, "lin_hamz@7:20:10": "tawassut" },
  };
  const h = encodeHash(s, wujuhOf);
  assert.ok(!ARABIC.test(decodeURIComponent(h)), `no word text in the link: ${h}`);
  assert.ok(h.includes(`${farsh.key}.1`), h);
  assert.deepEqual(decodeHash(h, wujuhOf), s);
  assert.deepEqual(decodeHash(encodeHash({ choice: {} }, wujuhOf), wujuhOf), { choice: {} });
  // defaults are left out; unknown parts are ignored
  assert.equal(encodeHash({ rawi: "qalun", page: 3, choice: {}, marks: true, fit: "justified" }, wujuhOf), "#r=qalun&p=3");
  assert.deepEqual(decodeHash("#r=qalun&zz=1&c=,x.", wujuhOf), { rawi: "qalun", choice: {} });
  // compare: side=1 (the older "Beside Ḥafṣ") is Ḥafṣ and is still what Ḥafṣ is written as; another rāwī is cmp=
  assert.ok(h.includes("cmp=qalun"), h);
  assert.deepEqual(decodeHash("#r=warsh&side=1", wujuhOf), { rawi: "warsh", choice: {}, cmp: "hafs" });
  assert.equal(encodeHash({ rawi: "warsh", choice: {}, cmp: "hafs" }, wujuhOf), "#r=warsh&side=1");
  assert.deepEqual(decodeHash("#r=warsh&side=0&cmp=x%3Cy", wujuhOf), { rawi: "warsh", choice: {} });
});

test("cites: reduced to book and page; no Arabic left in any published cite", () => {
  assert.equal(reduceCite("010#26 wafi 257: بحذف الألف"), "wafi 257");
  assert.equal(reduceCite("wafi 98-103"), "wafi 98-103");
  assert.equal(reduceCite("as_hafs"), "as_hafs");
  assert.throws(() => reduceCite("الوافي 12"));
  let raw = 0, arabicRaw = 0, out = 0;
  for (const f of readdirSync(OPT).filter((x) => x.endsWith(".json"))) {
    const full = JSON.parse(readFileSync(join(OPT, f), "utf8"));
    const rc = allCites(full);
    raw += rc.length;
    arabicRaw += rc.filter((c) => ARABIC.test(c)).length;
    const slim = slimCatalogue(full);
    assertNoBookText(slim, f);
    out += allCites(slim).length;
  }
  assert.ok(arabicRaw > 0, "the build's catalogues do carry quotations: the sanitiser has work to do");
  assert.ok(out > 0 && raw > 0);
  // and what the assets script actually wrote, when it has run
  const pub = join(PUBLISHED_PACKS, "options");
  let files: string[] = [];
  try { files = readdirSync(pub).filter((x) => x.endsWith(".json")); } catch { /* not built yet */ }
  for (const f of files) assertNoBookText(JSON.parse(readFileSync(join(pub, f), "utf8")), `published options/${f}`);
});

test("public text: a published catalogue holds labels and cites only, no description, note or working note", () => {
  assert.equal(publicLabel("madd al-badal (lengths: qaṣr 1, tawassuṭ 2, ṭūl 3 alifs; ruled 2026-11-25)"), "madd al-badal");
  assert.equal(publicLabel("imala_zad: زاد", { colon: false }), "زاد");
  assert.equal(publicLabel("two hamzahs across words, same vowel", { comma: true }), "two hamzahs across words");
  assert.throws(() => assertPublic({ keys: [{ what: "x" }] }, "t"), /prose field/);
  assert.throws(() => assertPublic({ constraints: { enforced: [{ cond: "x" }] } }, "t"), /prose field/);
  assert.throws(() => assertPublic({ keys: [{ label: "madd (Eisa)" }] }, "t"), /working note/);
  assert.throws(() => assertPublic({ keys: [{ label: "seen 2026-11-25" }] }, "t"), /working note/);
  let raw = 0, labelled = 0, keys = 0;
  for (const f of readdirSync(OPT).filter((x) => x.endsWith(".json"))) {
    const text = readFileSync(join(OPT, f), "utf8");
    if (/Eisa|20\d\d-\d\d-\d\d/u.test(text)) raw++;
    const slim = slimCatalogue(JSON.parse(text));
    assertPublic(slim, f);
    const s = JSON.stringify(slim);
    assert.ok(!/Eisa|20\d\d-\d\d-\d\d/u.test(s), f);
    for (const k of slim.keys) {
      if (k.kind === "farsh") continue;
      keys++;
      if (k.label) labelled++;
      // every wajh a row can show has its label
      for (const w of [...k.wujuh.map((x) => x.wajh), ...(k.wujuh_vary ?? []).flatMap((v) => v.wujuh)]) assert.ok(k.labels?.[w], `${f} ${k.key} ${w}: no label`);
    }
  }
  assert.ok(raw > 0, "the build's catalogues do carry working notes: the publish step has work to do");
  assert.equal(labelled, keys, "every uṣūl and waqf key has a label");
  // and what the assets script actually wrote, when it has run
  const pub = join(PUBLISHED_PACKS, "options");
  let files: string[] = [];
  try { files = readdirSync(pub).filter((x) => x.endsWith(".json")); } catch { /* not built yet */ }
  for (const f of files) {
    const text = readFileSync(join(pub, f), "utf8");
    assertPublic(JSON.parse(text), `published options/${f}`);
    assert.ok(!/Eisa|20\d\d-\d\d-\d\d/u.test(text), `published options/${f}`);
  }
});

test("page keys and fixes: Warsh p19, badal tawassuṭ alone is refused; every fix offered resolves", () => {
  const pack = loadPack("warsh", 19);
  const keys = pageKeys(pack, cat("warsh"));
  // (the page end is read joined: no stop-only key here; a page that ends a sūrah has them, p349)
  assert.deepEqual(keys.map((k) => k.cat.key), ["badal", "imala_ya", "lin_hamz"]);
  assert.ok(pageKeys(loadPack("warsh", 349), cat("warsh")).find((k) => k.cat.key === "madd_arid")!.stopOnly);
  const choice = { badal: "tawassut" };
  let ids: string[] = [];
  try { resolve(pack, choice); } catch (e) { if (e instanceof Refused && e.refusal.kind === "disallowed") ids = e.refusal.ids; }
  assert.ok(ids.length > 0);
  const fx = fixes(pack, choice, ids, "badal");
  assert.ok(fx.length > 0);
  for (const f of fx) {
    assert.ok(!Object.hasOwn(f.set, "badal"), "a fix keeps the user's last switch when it can");
    resolve(pack, { ...choice, ...f.set });
  }
});

test("Ruways p4: the place-fixed khulf at 2:20:17 is its own key; the category stays iẓhār (API thaw 2026-12-03)", () => {
  const keys = pageKeys(loadPack("ruways", 4), cat("ruways"));
  const k = keys.find((x) => x.cat.key === "idgham_kabir@2:20:17")!;
  assert.deepEqual(k.here, ["izhar", "idgham"]);
  assert.equal(k.cat.switchable, true);
  const c = keys.find((x) => x.cat.key === "idgham_kabir");
  if (c) assert.deepEqual(c.here, ["izhar"]);
  assert.equal(cat("ruways").keys.find((x) => x.key === "idgham_kabir")!.switchable, false);
});

test("hit-testing: the slot under each glyph of a word is that word's", async () => {
  const shaper = await loadShaper();
  const view = resolve(loadPack("warsh", 19), {});
  const dl = layoutPage(shaper, view, { style: SLICE_STYLE, geometry: madinaGeometry(1040, shaper.upem) });
  assert.ok(dl.words.length > 100);
  let n = 0;
  for (const w of dl.words) {
    const gs = dl.glyphs.filter((g) => g.slot === w.slot);
    assert.ok(gs.length > 0);
    // a glyph's origin, on the line's baseline band
    for (const g of gs) {
      const y = (w.y0 + w.y1) / 2;
      const x = Math.min(Math.max(g.x, w.x0), w.x1);
      assert.equal(hitTest(dl, x, y), w.slot, `${w.slot} glyph ${g.g}`);
      n++;
    }
  }
  assert.ok(n > 500);
  assert.equal(hitTest(dl, 1, 1), null, "the top margin");
  assert.equal(hitTest(dl, -50, (dl.words[0].y0 + dl.words[0].y1) / 2), null, "left of the page");
});

test("place keys name the rāwī's own verse (catalogue `verse`), Ḥafṣ's beside it where they differ", () => {
  assert.equal(placeOf({ slot: "2:219:26", verse: 218 }), "2:218 (Ḥafṣ 2:219)");
  assert.equal(placeOf({ slot: "2:20:17", verse: 20 }), "2:20");
  assert.equal(placeOf({ slot: "9:100:17a", verse: 100 }), "9:100");
  // broken input: a catalogue without `verse` falls back to Ḥafṣ's, which the check below would refuse
  assert.equal(placeOf({ slot: "2:219:26" }), "2:219");
  let checked = 0, differ = 0;
  for (const f of readdirSync(OPT).filter((x) => x.endsWith(".json"))) {
    const rawi = f.replace(/\.json$/, "");
    const c = cat(rawi);
    const views = new Map<number, PageView>();
    for (const k of c.keys.filter((k) => k.slot)) {
      assert.equal(typeof k.verse, "number", `${rawi} ${k.key}: no verse`);
      // against the default views on disk: the rāwī's verse of the slot as the page's āyah ends give it
      const page = k.visible_on.find((p) => existsSync(join(VIEWS, `${rawi}_p${String(p).padStart(3, "0")}.json`)));
      if (page === undefined) continue;
      if (!views.has(page)) views.set(page, loadView(rawi, page));
      const n = verseOf(views.get(page)!, k.slot!);
      if (n == null) continue;
      assert.equal(k.verse, n, `${rawi} ${k.key} on p${page}`);
      checked++;
      if (String(n) !== k.slot!.split(":")[1].replace(/[a-h]$/, "")) differ++;
    }
  }
  assert.ok(checked > 50, `${checked} place keys checked against the views`);
  assert.ok(differ > 0, "some place key's verse differs from Ḥafṣ's");
});

test("options panel: an exception's note says whether the condition is checked, by the kind of catalogue", () => {
  const rel = { scope: "reading", rule: "", rows: [] } as unknown as NonNullable<Catalogue["relations"]>;
  // pack/v5 as the old engine builds it: judged by `binds`, the condition not evaluated here
  assert.equal(exceptionNote({}, { exception: true }), "the data notes an exception not checked here");
  // with `relations` (the model's build): the relation's row carries the condition by keys
  assert.equal(exceptionNote({ relations: rel }, { exception: true }), "the data's exceptions to this rule are taken into account");
  assert.equal(exceptionNote({ relations: rel }, {}), null);
  assert.equal(exceptionNote({}, undefined), null);
  // the real catalogue: Warsh's badal with dhawāt al-yāʾ carries its condition, and the build says which kind it is
  const c = cat("warsh");
  const pc = c.constraints.enforced.find((x) => x.id === "warsh_badal_dhawat_ya");
  assert.ok(pc?.exception, "warsh_badal_dhawat_ya keeps its exception flag");
  assert.equal(exceptionNote(c, pc), c.relations ? "the data's exceptions to this rule are taken into account"
    : "the data notes an exception not checked here");
});
