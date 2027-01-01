/** The three settings (src/edition.ts): what is stored, which layout opens, what a link says, and that a place saved on one
 *  layout is found by its word on the other, never by its page number. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { layoutNotice } from "../src/notices.ts";
import { carryHash, compareSlots, findPage, leadsAway, linkLayout, linkSlot, MADINAH15, offeredLayouts, onLayout, openLayout, placeIn, readSettings, startLink, textWidth, visitOf, withLayout, wordSlots, type Layout } from "../src/edition.ts";
import { decodeHash, encodeHash } from "../src/options.ts";
import { DEFAULT_FREE } from "../src/free.ts";
import { textWidthOf } from "../src/justify.ts";
import { usesPrint } from "../src/pausesigns.ts";

const second: Layout = { id: "indopak13", base: "/indopak13", first: 2, last: 848, rows: 13 };
const both = offeredLayouts({ layouts: [MADINAH15, second] });

test("stored settings: the defaults where nothing or nonsense is stored", () => {
  const dflt = { layout: "madinah15", script: "madinah", pauses: "madinah", divisions: "madinah", sajdahs: "print", stops: "joined", light: true, stopMarks: true, flow: "pages", free: false, text: DEFAULT_FREE, ways: false };
  for (const raw of [null, undefined, "", "{", "null", "[]", `{"layout":"../x","script":"kufic","pauses":"kufic","divisions":"hizb","sajdahs":"zahiri","stops":"firm","light":"no"}`, `{"layout":3}`]) assert.deepEqual(readSettings(raw), dflt, String(raw));
  // (stored before there were two sets of pause signs, or stops drawn unasked)
  assert.deepEqual(readSettings(`{"layout":"indopak13","script":"indopak"}`), { ...dflt, layout: "indopak13", script: "indopak" });
  for (const stops of ["ends", "signs"]) assert.deepEqual(readSettings(JSON.stringify({ stops })), { ...dflt, stops });
  assert.deepEqual(readSettings(`{"stops":"signs","light":false}`), { ...dflt, stops: "signs", light: false });
  assert.deepEqual(readSettings(`{"pauses":"indopak"}`), { ...dflt, pauses: "indopak" });
  assert.deepEqual(readSettings(`{"divisions":"indopak"}`), { ...dflt, divisions: "indopak" });
  for (const sajdahs of ["hanafi", "maliki", "shafii", "hanbali"]) assert.deepEqual(readSettings(JSON.stringify({ sajdahs })), { ...dflt, sajdahs });
  // the experimental readings: on only where it was turned on
  assert.deepEqual(readSettings(`{"ways":true}`), { ...dflt, ways: true });
  for (const raw of [`{"ways":"yes"}`, `{"ways":1}`]) assert.deepEqual(readSettings(raw), dflt, raw);
});

test("turned or scrolled, and the free text's own settings", () => {
  const text = { size: 31, spacing: 2400, width: 70, pages: false, ayat: true };
  const got = readSettings(JSON.stringify({ flow: "scroll", free: true, text }));
  assert.deepEqual([got.flow, got.free, got.text, got.layout], ["scroll", true, text, "madinah15"]);
  // broken input: not the values
  const bad = readSettings(JSON.stringify({ flow: "sideways", free: "yes", text: { size: 5000, spacing: "wide", width: 1 } }));
  assert.deepEqual([bad.flow, bad.free, bad.text], ["pages", false, DEFAULT_FREE]);
  // saved before there was either (and with large text, which was kept with the size, not here: the reader): the print's pages, turned
  const old = readSettings(`{"layout":"indopak13","script":"indopak","light":false}`);
  assert.deepEqual([old.layout, old.light, old.flow, old.free, old.text], ["indopak13", false, "pages", false, DEFAULT_FREE]);
});

test("a new page layout brings its print's script, pause signs and divisions, and the reader's other settings stay", () => {
  // (the 16-line print has the Madinah muṣḥaf's signs: its own are drawn by that set on its pages)
  const prints = { madinah15: ["madinah", "madinah", "madinah"], indopak15: ["indopak", "indopak", "indopak"], indopak13: ["indopak", "indopak", "indopak"], indopak16: ["indopak", "madinah", "indopak"] };
  for (const [id, [script, pauses, divisions]] of Object.entries(prints)) assert.deepEqual(onLayout(id), { layout: id, free: false, script, pauses, divisions }, id);
  assert.equal(usesPrint("indopak16", onLayout("indopak16").pauses === "indopak", false), true);
  // every layout the reader can set (a text width is known for it) has a print here
  for (const id of Object.keys(prints)) assert.ok(offeredLayouts({ layouts: [{ id, base: "/x", first: 1, last: 2, rows: 1 }] }).some((l) => l.id === id), id);
  const mine = readSettings(`{"layout":"madinah15","script":"madinah","pauses":"madinah","sajdahs":"hanafi","stops":"ends","flow":"scroll","free":true}`);
  const there = { ...mine, ...onLayout("indopak13") };
  assert.deepEqual([there.layout, there.script, there.pauses, there.divisions, there.free], ["indopak13", "indopak", "indopak", "indopak", false]);
  assert.deepEqual([there.sajdahs, there.stops, there.flow], ["hanafi", "ends", "scroll"]);
  // and back: the Madinah print's own
  assert.deepEqual({ ...there, ...onLayout("madinah15") }, { ...mine, free: false });
  // broken input: a layout of no print known here changes neither, and no name of an object's own is one (`__proto__`)
  for (const id of ["kufi12", "__proto__", "toString"]) assert.deepEqual(onLayout(id), { layout: id, free: false }, id);
});

test("a link to another layout is drawn with its print's script, pause signs and divisions, and arriving stores nothing of them", () => {
  const raw = `{"layout":"madinah15","script":"madinah","pauses":"madinah","divisions":"madinah","free":true,"stops":"ends"}`;
  const mine = readSettings(raw);
  /** The reader's visit to `opened`, that the link names `linked`. */
  const arrive = (linked: string | null, opened: string, stored = raw) => { const now = readSettings(stored); return { now, visit: visitOf(now, linked, opened) }; };
  const there = arrive("indopak13", "indopak13");
  assert.deepEqual(there.now, { ...mine, free: false, script: "indopak", pauses: "indopak", divisions: "indopak" });
  assert.deepEqual(there.visit.stored(), mine);
  assert.deepEqual(arrive("indopak16", "indopak16").now, { ...mine, ...onLayout("indopak16"), layout: "madinah15" });
  // an old link, of a page and no layout, to one who reads the 13 lines: the Madinah print's
  const kept = `{"layout":"indopak13","script":"indopak","pauses":"indopak","divisions":"indopak"}`;
  assert.deepEqual(arrive("madinah15", "madinah15", kept).now, { ...readSettings(kept), script: "madinah", pauses: "madinah", divisions: "madinah" });
  // the stored layout already: the three are the reader's own choice
  const own = `{"layout":"indopak13","script":"madinah","pauses":"madinah"}`;
  assert.deepEqual(arrive("indopak13", "indopak13", own).now, readSettings(own));
  // a link that names no layout, one whose layout could not be had, a layout of no print known here: as stored
  assert.deepEqual(arrive(null, "indopak13").now, mine);
  assert.deepEqual(arrive("indopak13", "madinah15", own).now, readSettings(own));
  const unknown = arrive("kufi12", "kufi12").now;
  assert.deepEqual([unknown.script, unknown.pauses, unknown.divisions], ["madinah", "madinah", "madinah"]);
});

test("what the reader sets during a link's visit is stored, and what the link brought still is not", () => {
  const raw = `{"layout":"madinah15","script":"madinah","pauses":"madinah","divisions":"madinah","free":true}`;
  const mine = readSettings(raw), now = readSettings(raw), visit = visitOf(now, "indopak13", "indopak13");
  visit.set({ stops: "signs" });
  assert.deepEqual(visit.stored(), { ...mine, stops: "signs" });
  visit.set({ divisions: "madinah" });
  visit.set({ divisions: "indopak" });   // (and back to the print's: his choice now)
  assert.deepEqual([now.divisions, visit.stored().divisions, visit.stored().script, visit.stored().pauses, visit.stored().free], ["indopak", "indopak", "madinah", "madinah", true]);
  // a change of layout is his for all it sets, where the visit had the value already too
  visit.set(onLayout("indopak16"));
  assert.deepEqual(visit.stored(), now);
  assert.deepEqual([now.layout, now.script, now.pauses, now.divisions, now.free], ["indopak16", "indopak", "madinah", "indopak", false]);
});

test("the two settings are independent: the width is the layout's alone", () => {
  assert.equal(textWidth("madinah15"), textWidthOf("madinah15"));
  assert.equal(textWidth("indopak13"), textWidthOf("indopak13"));
  assert.equal(new Set(["madinah15", "indopak13", "indopak16"].map((l) => textWidth(l))).size, 3);
  assert.throws(() => textWidth("kufi99"));
});

test("a site's layouts, the default first; one that cannot be set is left out", () => {
  assert.deepEqual(offeredLayouts({}), [MADINAH15]);
  assert.deepEqual(offeredLayouts(null), [MADINAH15]);
  assert.deepEqual(offeredLayouts({ layouts: "indopak13" }), [MADINAH15]);
  assert.deepEqual(offeredLayouts({ layouts: [second, MADINAH15] }).map((l) => l.id), ["madinah15", "indopak13"]);
  const bad = [{ ...second, base: "//elsewhere.example" }, { ...second, base: "https://elsewhere.example" }, { ...second, id: "unknown9" },
    { ...second, first: 9, last: 2 }, { ...second, rows: 0 }, { ...second, first: undefined }];
  for (const l of bad) assert.deepEqual(offeredLayouts({ layouts: [MADINAH15, l] }), [MADINAH15], JSON.stringify(l));
});

test("a saved layout the site does not offer, or whose files fail, opens the default and says which was asked", async () => {
  const load = (fails: string[]) => async (l: Layout) => { if (fails.includes(l.id)) throw new Error("HTTP 404"); return l.id; };
  assert.deepEqual(await openLayout("indopak13", both, load([])), { layout: second, files: "indopak13", missing: null });
  assert.deepEqual(await openLayout("madinah15", both, load([])), { layout: MADINAH15, files: "madinah15", missing: null });
  // not offered: the site lists no such layout
  assert.deepEqual(await openLayout("indopak13", offeredLayouts({}), load([])), { layout: MADINAH15, files: "madinah15", missing: "indopak13" });
  const quiet = console.error;
  console.error = () => {};
  try { assert.deepEqual(await openLayout("indopak13", both, load(["indopak13"])), { layout: MADINAH15, files: "madinah15", missing: "indopak13" }); }
  finally { console.error = quiet; }
  // the default's own failure is not swallowed
  await assert.rejects(openLayout("madinah15", both, load(["madinah15"])), /404/);
  assert.equal(layoutNotice("indopak13", MADINAH15), "The 13-line page is not available here. Showing 15 lines.");
  assert.equal(layoutNotice("indopak15", MADINAH15), "The 15-line Indo-Pak page is not available here. Showing 15 lines.");
  assert.equal(layoutNotice("indopak16", second), "The 16-line page is not available here. Showing 13 lines.");
  assert.equal(layoutNotice("zz", MADINAH15), "That page layout is not available here. Showing 15 lines.");
});

test("a link without a layout that names a page is the Madinah print's; a 13-line link says so", () => {
  // every link made before there were two layouts
  assert.equal(linkLayout("#r=warsh&p=19", ""), "madinah15");
  assert.equal(linkLayout("", "?rawi=warsh&page=19"), "madinah15");
  // no page named: the reader's own setting holds
  assert.equal(linkLayout("", ""), null);
  assert.equal(linkLayout("#r=warsh", "?dev"), null);
  const h = encodeHash({ rawi: "warsh", page: 19, choice: {}, marks: false }, () => undefined);
  assert.equal(withLayout(h, "madinah15"), h, "the default's links are as they were");
  const l = withLayout(h, "indopak13");
  assert.equal(linkLayout(l, ""), "indopak13");
  assert.deepEqual([decodeHash(l, () => undefined).page, decodeHash(l, () => undefined).marks], [19, false], "the rest of the link reads as before");
});

test("a link that comes while the reader starts is taken whole: applied, or the document loaded again on its layout", async () => {
  const p3 = "#r=warsh&p=3", p848 = "#r=warsh&p=848&l=indopak13";
  /** A start on `layout`, opened by `opened`; the address is `at` when the files are in, and `then` while a link is applied. */
  const start = async (opened: string, layout: Layout, at: string, then?: string) => {
    let hash = at;
    const applied: string[] = [];
    const ready = await startLink(() => hash, opened, (h) => leadsAway(h, "", layout, both), async (h) => { applied.push(h); await null; if (then) { hash = then; then = undefined; } });
    return { ready, applied };
  };
  assert.deepEqual(await start(p3, MADINAH15, p3), { ready: true, applied: [p3] }, "nothing came");
  assert.deepEqual(await start("", MADINAH15, p848), { ready: false, applied: [] }, "the 13-line link came while the files loaded: never its rāwī on a 15-line page");
  assert.deepEqual(await start("", MADINAH15, "", p848), { ready: false, applied: [""] }, "it came while the first was applied");
  assert.deepEqual(await start(p848, second, p848, p3), { ready: false, applied: [p848] }, "and a 15-line link on the 13 lines");
  assert.deepEqual(await start("", MADINAH15, "", p3), { ready: true, applied: ["", p3] }, "a link of the same layout is applied, not left in the address only");
  // the layout of the link it opened on could not be had: it stays on the other, and does not load again for ever
  assert.deepEqual(await start(p848, MADINAH15, p848), { ready: true, applied: [p848] });
  assert.equal(leadsAway(p848, "", MADINAH15, [MADINAH15]), false, "a layout that is not offered here is no reason to load again");
});

test("a change of layout leaves the word and the layout in the address, never the page", () => {
  const was = "#r=warsh&p=300&hl=1&cmp=qalun";
  const to13 = carryHash(was, "14:5:2", "indopak13");
  assert.equal(to13, "#r=warsh&hl=1&cmp=qalun&at=14:5:2&l=indopak13");
  assert.equal(linkSlot(to13), "14:5:2");
  assert.equal(linkLayout(to13, ""), "indopak13");
  const back = carryHash(to13, "14:4:9", "madinah15");
  assert.equal(back, "#r=warsh&hl=1&cmp=qalun&at=14:4:9");
  assert.equal(linkLayout(back, ""), null, "no page: the setting just kept holds");
  assert.equal(carryHash(was, null, "madinah15"), "#r=warsh&hl=1&cmp=qalun");
  for (const bad of ["#at=14:5", "#at=x", "#flat=1:2:3", "#at=1:2:3x"]) assert.equal(linkSlot(bad), null, bad);
});

test("a place saved on the other layout is its word, never its page number", () => {
  assert.deepEqual(placeIn({ page: 300, layout: "madinah15", slot: "14:5:2" }, "madinah15"), { page: 300 });
  assert.deepEqual(placeIn({ page: 300, slot: "14:5:2" }, "madinah15"), { page: 300 }, "saved before there were two");
  assert.deepEqual(placeIn({ page: 300, slot: "14:5:2" }, "indopak13"), { slot: "14:5:2" });
  assert.deepEqual(placeIn({ page: 420, layout: "indopak13", slot: "14:5:2" }, "madinah15"), { slot: "14:5:2" });
  assert.deepEqual(placeIn({ page: 420, layout: "indopak13" }, "madinah15"), {});
  assert.deepEqual(placeIn({ page: 420, layout: "indopak13", slot: "nonsense" }, "madinah15"), {});
});

test("the page that holds a word, from a good guess or a bad one", async () => {
  // pages 2 to 5 of a made-up layout: each holds the slots from its first to its last
  const pages: Record<number, string[]> = { 2: ["2:1:1", "2:8:3"], 3: ["2:9:1", "2:10:2"], 4: ["2:10:3", "2:100:1"], 5: ["3:1:1", "3:2:1"] };
  const on = async (p: number) => pages[p] ?? [];
  for (const [slot, page] of [["2:1:1", 2], ["2:9:4", 3], ["2:10:2", 3], ["2:10:3", 4], ["2:11:1", 4], ["3:2:1", 5]] as const)
    for (const guess of [1, 2, 3, 4, 5, 99]) assert.equal(await findPage(slot, guess, 2, 5, on), page, `${slot} from ${guess}`);
  // numbers, not text: āyah 9 is before āyah 10, and 100 after it
  assert.ok(compareSlots("2:9:1", "2:10:1") < 0);
  assert.ok(compareSlots("2:100:1", "2:11:1") > 0);
  // a word between two pages' words does not walk for ever
  assert.ok([2, 3].includes(await findPage("2:8:4", 2, 2, 5, on)));
});

test("a page view's word slots are its words', in order", () => {
  const v = { lines: [{ type: "surah_header" }, { items: [{ t: "word", slot: "2:1:1" }, { t: "ayah", slot: "2:1:1" }, { t: "word", slot: "2:2:1" }] }] };
  assert.deepEqual(wordSlots(v), ["2:1:1", "2:2:1"]);
});

test("index.html has a button for each choice", () => {
  const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  for (const [attr, value] of [["layout", "madinah15"], ["layout", "indopak13"], ["layout", "indopak16"], ["layout", "indopak15"], ["script", "madinah"], ["script", "indopak"], ["pauses", "madinah"], ["pauses", "indopak"], ["flow", "pages"], ["flow", "scroll"]])
    assert.equal(html.split(`data-${attr}="${value}"`).length, 2, value);
});
