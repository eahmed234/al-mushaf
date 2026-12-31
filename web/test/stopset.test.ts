/** The stops drawn unasked (src/stopset.ts, src/stops.ts `composed`): which words the setting stops on, and a page with many
 *  stops at once. The engine's build holds every page of every rāwī to whole passages (engine/src/stops/checks.rs
 *  `check_together`); here, that the reader puts the same data together by the same rule, on small bundles written by hand and
 *  on built pages. Each test has an input that must not get through. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { changedSlots, resolve, type Pack } from "../src/pack.ts";
import type { PageView } from "../src/layout.ts";
import { PAUSE_SIGN_NAMES, type PauseSignName } from "../src/pause_shapes.ts";
import { signsBefore, withPauseSigns, type PauseTable } from "../src/pausesigns.ts";
import { composed, type StopBundle, type StopOn, type StopPage, type StopRow } from "../src/stops.ts";
import { allowsStop, stopBefore, stopSet, stopsOf, stopWords } from "../src/stopset.ts";
import { indopakView } from "../src/indopak.ts";
import { dress, signsOf, withStops, type Dressing } from "../src/dress.ts";
import { fontBytes, loadShaper, REPO } from "../scripts/node.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH } from "../src/justify.ts";
import { readerGeometry } from "../src/setting.ts";
import { checkView } from "./view_checks.ts";
import { checkPauses } from "./pause_checks.ts";
import { checkScript, scriptCtx } from "./indopak_checks.ts";
import { SectionsFailed } from "./sections.ts";
import { loadPack, loadStops } from "./packs.ts";

const marks = (...names: PauseSignName[]) => ({ mark: names.map((n) => String.fromCodePoint(PAUSE_SIGN_NAMES[n])).join("") });

test("the signs that allow a stop, each as its page says, and those that do not", () => {
  // the Madinah print's: م قلى ج صلى, not لا
  for (const m of ["\u06d8", "\u06d7", "\u06da", "\u06d6"]) assert.ok(allowsStop({ mark: m }), m);
  assert.ok(!allowsStop({ mark: "\u06d9" }));
  // the Indo-Pak print's
  for (const s of [["ta"], ["zay"], ["qif"], ["qaf"], ["sad"], ["qaf", "sala"], ["jim", "la"], ["five", "jim"]] as PauseSignName[][]) assert.ok(allowsStop(marks(...s)), s.join(" "));
  for (const s of [["la"], ["sakta"], ["waqfa"], ["five"], ["five", "la"], ["sakta", "la"]] as PauseSignName[][]) assert.ok(!allowsStop(marks(...s)), s.join(" "));
  // the pair of three dots: neither, whatever stands with them
  assert.ok(!allowsStop(marks("three")) && !allowsStop(marks("jim", "three")));
  assert.ok(!allowsStop(undefined) && !allowsStop(null) && !allowsStop({ mark: "" }));
});

test("without the light signs: صلى, ز, ق and ص allow no stop, unless another sign with them does", () => {
  for (const s of [["zay"], ["qaf"], ["sala"], ["sad"], ["qaf", "sala"], ["zay", "la"], ["sad", "la"]] as PauseSignName[][]) assert.deepEqual([allowsStop(marks(...s)), allowsStop(marks(...s), false)], [true, false], s.join(" "));
  for (const s of [["mim"], ["ta"], ["jim"], ["qif"], ["jim", "zay"], ["qaf", "ta"]] as PauseSignName[][]) assert.ok(allowsStop(marks(...s), false), s.join(" "));
  for (const m of ["\u06d8", "\u06d7", "\u06da"]) assert.ok(allowsStop({ mark: m }, false), m);
  assert.ok(!allowsStop({ mark: "\u06d6" }, false) && !allowsStop({ mark: "\u06db" }, false) && !allowsStop({ mark: "\u06d9" }, false));
  const v = line(w("2:1:1", "\u06da"), w("2:1:2", "\u06d6"), w("2:1:3"), end("\u06d6"), w("2:2:1"));
  assert.deepEqual(stopWords(v, "firm"), ["2:1:1", "2:1:3"], "an āyah's end is a stop whatever sign is over it");
  assert.deepEqual([stopBefore("ب\u06d6", undefined, "firm"), stopBefore("ب\u06da", undefined, "firm"), stopBefore(undefined, undefined, "firm")], [false, true, true]);
  // the switch speaks only with All stops
  assert.deepEqual([stopSet({ stops: "signs", light: true }), stopSet({ stops: "signs", light: false }), stopSet({ stops: "ends", light: false }), stopSet({ stops: "joined", light: false })], ["signs", "firm", "ends", "joined"]);
});

const line = (...items: unknown[]) => ({ lines: [{ type: "text", items }] }) as unknown as PageView;
const w = (slot: string, mark?: string) => ({ t: "word", slot, text: "ب", ...(mark ? { pause: { mark, at: 1 } } : {}) });
const end = (mark?: string) => ({ t: "ayah", n: 1, text: "۝", ...(mark ? { pause: { mark, at: 0 } } : {}) });

test("the words of the setting: āyah ends by the page's own circles, and the signs shown", () => {
  const v = line(w("2:1:1"), w("2:1:2", "\u06da"), w("2:1:3", "\u06d9"), end(), w("2:2:1", "\u06db"), w("2:2:2", "\u06d6"), end("\u06d9"), w("2:3:1"));
  assert.deepEqual(stopWords(v, "joined"), []);
  assert.deepEqual(stopWords(v, "ends"), ["2:1:3", "2:2:2"]);
  assert.deepEqual(stopWords(v, "signs"), ["2:1:2", "2:1:3", "2:2:2"], "لا over the circle is an āyah's end; a word is listed once");
  // the word before the page: an āyah's end, a sign of the page's own set, or of the other
  assert.deepEqual([stopBefore(undefined, undefined, "joined"), stopBefore(undefined, undefined, "ends")], [false, true]);
  assert.deepEqual([stopBefore("ب\u06da", undefined, "ends"), stopBefore("ب\u06da", undefined, "signs"), stopBefore("ب\u06d9", undefined, "signs")], [false, true, false]);
  assert.deepEqual([stopBefore("ب\u06da", null, "signs"), stopBefore("ب", marks("ta"), "signs")], [false, true], "the signs shown are the ones that say");
});

/** A page of five words, a to e; a stop on each redraws its word (`x.`) and the next (`.x`). */
const S = ["2:1:1", "2:1:2", "2:1:3", "2:1:4", "2:1:5"];
function small(m: StopPage["m"] = []): { pack: Pack; b: StopBundle; page: StopPage } {
  const pack = { page: 1, rawi: "hafs", keys: [["own", ["a", "b"], "u"]], tied: {}, as_base: {}, constraints: [], var: {}, view: { ref: "2:1", rawi: "hafs", lines: [{ type: "text", items: S.map((slot) => ({ t: "word", slot, text: "j" })) }] } } as unknown as Pack;
  const items = [{ text: "stop" }, { text: "start" }, { text: "both" }, { text: "form" }];
  const stops: Record<string, StopRow> = Object.fromEntries(S.map((s, i) => [s, { f: [[null, [], { [s]: 0, ...(S[i + 1] ? { [S[i + 1]]: 1 } : {}) }], ["other", [], { [s]: 3 }]] } as StopRow]));
  const page: StopPage = { base: "0", stops, b: ["1:9:9", { f: [[null, [], { [S[0]]: 1 }]] }], m };
  return { pack, page, b: { schema: 1, rawi: "hafs", items, keys: [["own", ["a", "b"]]], pages: { "1": page } } as unknown as StopBundle };
}
const on = (page: StopPage, slot: string, form = 0): StopOn => ({ slot, row: slot === page.b?.[0] ? page.b[1] : page.stops[slot], form, start: 0, value: 0 });
const texts = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).map((it) => (it as { text: string }).text).join(" ");

test("each word is redrawn by the stop before it or the next one, and by both only as the data says", () => {
  const { pack, b, page } = small([[S[0], S[1], { [S[1]]: 2 }], ["1:9:9", S[0], { [S[0]]: 2 }]]);
  const at = (...slots: string[]) => composed(pack, {}, b, page, slots.map((s) => on(page, s)));
  assert.equal(texts(at().view), "j j j j j");
  assert.equal(texts(at(S[0], S[3]).view), "stop start j stop start");
  assert.equal(texts(at(S[3], S[0]).view), "stop start j stop start", "in any order");
  assert.equal(texts(at(S[0], S[1]).view), "stop both start j j");
  assert.equal(texts(at("1:9:9", S[0]).view), "both start j j j", "after a stop on the word before the page");
  assert.deepEqual(at("1:9:9", S[1]).on.map((x) => x.slot), ["1:9:9", S[1]]);
  assert.deepEqual([...at(S[0]).slots], [S[0], S[1]]);
});

test("two stops nobody has said the two of are not both drawn: the one asked for stays", () => {
  const { pack, b, page } = small();
  const two = (keep?: string) => composed(pack, {}, b, page, [on(page, S[1]), on(page, S[2])], keep);
  assert.equal(texts(two(S[1]).view), "j stop start j j");
  assert.equal(texts(two(S[2]).view), "j j stop start j");
  assert.deepEqual([...two(S[2]).left], [[S[1], []]]);
  // what is said of two stops is said of their default forms
  const said = small([[S[1], S[2], { [S[2]]: 2 }]]);
  const other = composed(said.pack, {}, said.b, said.page, [on(said.page, S[1]), on(said.page, S[2], 1)], S[2]);
  assert.equal(texts(other.view), "j j form j j");
  assert.deepEqual([...other.left.keys()], [S[1]]);
});

test("a stop an option of the reader's changes is left joined, with the option's name; the others are drawn", () => {
  const { pack, b, page } = small();
  page.stops[S[0]].k = [0];
  const got = composed(pack, { own: "b" }, b, page, [on(page, S[0]), on(page, S[3])]);
  assert.equal(texts(got.view), "j j j stop start");
  assert.deepEqual([...got.left], [[S[0], ["own"]]]);
  assert.deepEqual([...composed(pack, { own: "a" }, b, page, [on(page, S[0])]).left], []);
});

// --- built pages -------------------------------------------------------------------------------------------------------

const TABLE = JSON.parse(readFileSync(join(REPO, "data", "layout", "pause_indopak13.json"), "utf8")) as PauseTable;
/** The page with the setting's stops, by the functions that draw them one by one. */
function drawn(rawi: string, n: number, set: "ends" | "firm" | "signs", signs: PauseTable | null, choice: Record<string, string> = {}) {
  const pack = loadPack(rawi, n), b = loadStops(rawi, n)!, page = b.pages[String(n)], v = resolve(pack, choice);
  const signed = signs ? withPauseSigns(v, signs) : v, wanted = stopsOf(pack, signed, page, set, signs ? signsBefore(signed, signs) : undefined);
  return { v, wanted, got: composed(pack, choice, b, page, wanted) };
}
const some = [["khalaf_an_hamzah", 7], ["warsh", 11], ["susi", 13], ["hafs", 17], ["abul_harith", 19], ["ibn_wardan", 23]] as const;

test("every stop of the setting is drawn on built pages, with either set of signs, and no other word changes", { skip: !loadStops("hafs", 1) && "no stop data" }, () => {
  let stops = 0;
  for (const [rawi, step] of some) for (let n = 2; n <= 604; n += step * 3) for (const signs of [null, TABLE]) for (const set of ["ends", "firm", "signs"] as const) {
    const { v, wanted, got } = drawn(rawi, n, set, signs), where = `${rawi} p${n} ${set}`;
    assert.deepEqual([...got.left], [], where);
    assert.equal(got.on.length, wanted.length, where);
    for (const s of changedSlots(v, got.view)) assert.ok(got.slots.has(s), `${where}: ${s} changed but is no stop's`);
    // (a mark or a bar of a rule that is gone would have no number)
    for (const l of got.view.lines) if (l.type === "text") for (const it of l.items) if (it.t === "word") {
      assert.ok(!it.marks?.some((m) => m.rule === undefined) && !it.bars?.some((x) => x === undefined), `${where}: ${it.slot} has a mark of no rule`);
    }
    stops += got.on.length;
  }
  assert.ok(stops > 2000, `${stops} stops`);
});

test("Khalaf's page 6 opens with a fresh start after the stop on page 5, and 111:4:1 is both begun and stopped on", { skip: !loadStops("khalaf_an_hamzah", 6) && "no stop data" }, () => {
  const text = (v: PageView, slot: string) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).flatMap((it) => (it.t === "word" && it.slot === slot ? [it.text] : []))[0];
  const six = drawn("khalaf_an_hamzah", 6, "ends", null);
  assert.ok(text(six.v, "2:30:1")!.includes("\u0651") && !text(six.got.view, "2:30:1")!.includes("\u0651"), "the shaddah of the idghām");
  const last = drawn("khalaf_an_hamzah", 603, "signs", TABLE);
  assert.ok(last.wanted.some((x) => x.slot === "111:4:1"), "the Indo-Pak print has a sign there");
  const it = text(last.got.view, "111:4:1")!;
  assert.ok(!it.slice(0, 3).includes("\u0651") && it.includes("\u06ec"), `begun with no shaddah, and its hamzah eased: ${it}`);
});

test("Khalaf stops at ص, 2:22:7, with the light signs and not without them; the Madinah print has no sign there", { skip: !loadStops("khalaf_an_hamzah", 4) && "no stop data" }, () => {
  const has = (set: "ends" | "firm" | "signs", signs: PauseTable | null) => {
    const { v, wanted, got } = drawn("khalaf_an_hamzah", 4, set, signs);
    return [wanted.some((x) => x.slot === "2:22:7"), changedSlots(v, got.view).has("2:22:7")];
  };
  assert.equal(TABLE.words["2:22:7"], "sad");
  assert.deepEqual(has("signs", TABLE), [true, true]);
  for (const [set, signs] of [["firm", TABLE], ["ends", TABLE], ["signs", null]] as const) assert.deepEqual(has(set, signs), [false, false], set);
});

/** The pages whose words the stops change most, by reading. */
const BUSY = [["khalaf_an_hamzah", 582], ["khalaf_an_hamzah", 285], ["warsh", 574], ["susi", 576], ["bazzi", 507], ["duri_kisai", 567]] as const;

test("the pages the stops change most pass the checks every joined page is held to, in either script", { skip: !loadStops("hafs", 1) && "no stop data" }, async () => {
  const shaper = await loadShaper(), script = await scriptCtx();
  const ctx = { shaper, geom: readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH), fontSha: createHash("sha256").update(fontBytes()).digest("hex") };
  const d: Dressing = { layout: "madinah15", script: "indopak", pauses: TABLE, print: null };
  for (const [rawi, n] of BUSY) {
    const pack = loadPack(rawi, n), b = loadStops(rawi, n)!;
    const stops = withStops(pack, {}, resolve(pack, {}), signsOf(d), { set: "signs", bundle: b, page: b.pages[String(n)] });
    const v = dress({ pack, view: stops.view }, { ...d, script: "madinah" });
    checkView(ctx, drawn(rawi, n, "signs", null).got.view);
    checkPauses(ctx, stops.view, v);
    checkScript(script, v, dress({ pack, view: stops.view, stops }, d));
  }
  // broken input: a stop form with a mark past its last letter
  const b = structuredClone(loadStops("warsh", 574)!), page = b.pages["574"], pack = loadPack("warsh", 574);
  const on = stopsOf(pack, resolve(pack, {}), page, "signs"), of = on.find((x) => x.row?.f[0][2]?.[x.slot] !== undefined)!;
  const item = b.items[of.row!.f[0][2]![of.slot]] as Record<string, unknown>;
  Object.assign(item, { rules: [{ cat: "badal", wajh: "qasr", differs: true }], marks: [{ rule: `${of.slot}#0`, cp: [[90, 91]] }] });
  assert.throws(() => checkView(ctx, composed(pack, {}, b, page, on).view), SectionsFailed);
});

test("the IndoPak script spells a word after a drawn stop as begun on, where it reads on without one", () => {
  const v = { ...line(w("2:1:1"), { ...w("2:1:2"), text: "ٱلۡبَ" }), rules: [] } as unknown as PageView;
  const second = (p: Parameters<typeof indopakView>[1]) => texts(indopakView(v, p)).split(" ")[1];
  assert.notEqual(second({ stops: new Map([["2:1:1", "ب"]]) }), second({}));
  const first = (p: Parameters<typeof indopakView>[1]) => texts(indopakView({ ...v, ...line({ ...w("2:1:2"), text: "ٱلۡبَ" }) } as PageView, p));
  assert.notEqual(first({ before: "بَ", begun: true }), first({ before: "بَ" }));
});
