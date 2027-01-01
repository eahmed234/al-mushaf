/** The first opening (src/tour.ts, src/tour_view.ts): its states; that its word, its two choices and what its third step
 *  says are what the built data gives; and its sentences. Every check is run again on a broken input it has to catch.
 *  The catalogues and packs are the built ones (build/pack). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { num } from "../src/i18n.ts";
import { pageKeys, type Catalogue } from "../src/options.ts";
import { cardRules } from "../src/card.ts";
import { resolve, type Bundle, type Pack } from "../src/pack.ts";
import { compareReadings } from "../src/compare.ts";
import type { PageView } from "../src/layout.ts";
import { settle } from "../src/settle.ts";
import { choose, firstOpening, move, read, says, startTour, stepNumber, proposed, ringed, PICKED, TOUR_FIRST, TOUR_KEYS, TOUR_RAWI, TOUR_RULE, TOUR_WORD, type Move, type Tour, type TourKey } from "../src/tour.ts";
import { PICKED as PRESSED } from "../src/landing.ts";
import { doneStep, saysText, twoStep } from "../src/tour_view.ts";
import { cat, PACKS } from "./pack_checks.ts";
import { readerSource } from "./reader_sources.ts";

/** Whether the reader's code takes Skip to where the introduction's last button goes, and not to its last screen. */
const skips = (src: string) => /to === "finish" \|\| to === "skip"\) void finishTour\(\);/.test(src);
test("Skip goes straight to the reader's own page, with no second press", () => {
  assert.ok(skips(readerSource()));
  assert.ok(!skips(readerSource().replace('to === "finish" || to === "skip"', 'to === "finish"')), "broken input: Skip left on a screen of its own");
});

test("the first step proposes the reader pressed on the front page, where there is one", () => {
  const known = (id: string) => id === "idris" || id === "hafs";
  assert.equal(proposed("idris", known), "idris");
  for (const none of [null, "", "nobody"]) assert.equal(proposed(none, known), TOUR_FIRST, String(none));
  // broken: a key taken as it stands would propose a reader there is none of
  const asIs = (picked: string | null) => picked ?? TOUR_FIRST;
  assert.notEqual(asIs("nobody"), proposed("nobody", known));
  assert.ok(!firstOpening(null, "#r=idris", "") && firstOpening(null, "", ""), "the key is not the reader's state: it makes no visit a return");
  const src = readerSource();
  assert.match(src, /proposed\(picked\(\), \(id\) => RAWI\.has\(id\)\)/);
  assert.match(src, /localStorage\.removeItem\(PICKED\)/, "gone once the introduction is over");
  // the front page keeps it under the key the introduction reads (two bundles, so each names it itself)
  const keys = (read: string, kept: string) => (read === kept ? [] : [`read ${read}, kept ${kept}`]);
  assert.deepEqual(keys(PICKED, PRESSED), []);
  assert.deepEqual(keys(PICKED, "al-mushaf:picked:v2"), ["read al-mushaf:picked:v1, kept al-mushaf:picked:v2"], "broken input: the front page keeps it elsewhere");
});

test("step 2 frames its word, and step 3 the word its choice changes", () => {
  const keys = [{ cat: { key: TOUR_KEYS[0] }, slots: ["2:16:5", "2:20:1"] }];
  const at = (step: Tour["at"]) => ({ ...startTour("hafs"), at: step });
  assert.equal(ringed(at("word"), TOUR_RAWI, keys), TOUR_WORD);
  assert.equal(ringed(at("choice"), TOUR_RAWI, keys), "2:16:5");
  for (const step of ["reader", "answer", "two", "done"] as const) assert.equal(ringed(at(step), TOUR_RAWI, keys), null, step);
  assert.equal(ringed(at("choice"), TOUR_FIRST, keys), null);
  assert.equal(ringed(null, TOUR_RAWI, keys), null);
  assert.equal(ringed(at("choice"), TOUR_RAWI, []), null, "broken input: a page without the choice frames nothing");
});

/** What a move function breaks of the steps' rules. */
function walk(by: (tour: Tour, m: Move) => Tour): string[] {
  const bad: string[] = [];
  const at = (tour: Tour, m: Move, want: string, why: string) => { if (by(tour, m).at !== want) bad.push(why); };
  const start = startTour("hafs"), on = (step: Tour["at"], more: Partial<Tour> = {}): Tour => ({ ...start, at: step, ...more });
  at(start, "next", "word", "Next leaves step 1");
  at(start, "back", "reader", "there is no step before the first");
  at(start, "word", "reader", "the word answers in step 2 only");
  at(on("word"), "next", "word", "step 2 is left by its word");
  at(on("word"), "word", "answer", "the word answers");
  at(on("answer"), "next", "choice", "the answer is followed by the choice");
  at(on("choice"), "next", "choice", "step 3 is not left before a press");
  at(on("choice", { pressed: true }), "next", "two", "after a press it is");
  at(on("two"), "next", "done", "step 4 is followed by the last screen");
  at(on("done"), "next", "done", "the last screen is left by its button");
  for (const [step, before] of [["word", "reader"], ["answer", "word"], ["choice", "answer"], ["two", "choice"]] as const) at(on(step), "back", before, `back from ${step}`);
  if (by(on("two", { other: true }), "back").other) bad.push("a step is entered on the tour's own reader");
  if (by(on("choice", { rawi: "qalun", pressed: true }), "next").rawi !== "qalun") bad.push("the reader chosen is kept");
  return bad;
}

test("the steps: in order, the word in step 2, a press in step 3, Back one step", () => {
  assert.deepEqual(walk(move), []);
  assert.deepEqual([1, 2, 2, 3, 4], (["reader", "word", "answer", "choice", "two"] as const).map(stepNumber));
  // broken: a machine that moves on wherever it is asked
  const order = ["reader", "word", "answer", "choice", "two", "done"] as const;
  assert.ok(walk((t, m) => ({ ...t, at: order[Math.min(5, order.indexOf(t.at) + (m === "back" ? 0 : 1))] })).includes("step 3 is not left before a press"));
});

test("it opens only where nothing is stored and the link names no page and no reader", () => {
  assert.equal(firstOpening(null, "", ""), true);
  assert.equal(firstOpening(null, "#cmp=hafs", "?dev"), true);
  for (const [stored, hash, search] of [[{ rawi: "warsh" }, "", ""], [null, "#r=warsh", ""], [null, "#p=3", ""], [null, "#l=indopak13&p=3", ""], [null, "", "?rawi=warsh"]] as const)
    assert.equal(firstOpening(stored, hash, search), false, `${JSON.stringify(stored)} ${hash} ${search}`);
});

const wordIn = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items ?? [] : [])).flatMap((i) => (i.t === "word" && i.slot === TOUR_WORD ? [i] : []))[0];
/** The page of a rāwī's built pack that holds the tour's word. */
function pageOf(rawi: string): Pack {
  const dir = join(PACKS, rawi), [surah, ayah] = TOUR_WORD.split(":");
  for (const f of readdirSync(dir).filter((f) => f.endsWith(".json")).sort())
    for (const pack of Object.values((JSON.parse(readFileSync(join(dir, f), "utf8")) as Bundle).pages))
      if (wordIn(pack.view as unknown as PageView)) return pack;
  throw new Error(`no page of ${rawi} holds ${surah}:${ayah}`);
}
const c = cat(TOUR_RAWI), page = pageOf(TOUR_RAWI);

/** What of steps 2 and 3 a page's data lacks. */
function lacks(pack: Pack): string[] {
  const view = resolve(pack, {});
  const word = wordIn(view);
  const out: string[] = [];
  if (!(word && cardRules(view, word).some((r) => r.cat === TOUR_RULE && r.differs))) out.push(`no ${TOUR_RULE} ruling on ${TOUR_WORD}`);
  const keys = pageKeys(pack, c);
  for (const key of TOUR_KEYS) if (!keys.find((k) => k.cat.key === key)?.slots.length) out.push(`no ${key} to choose on the page`);
  if (keys.find((k) => k.cat.key === TOUR_KEYS[0])?.here.length !== 2) out.push("the alif is not read two ways");
  return out;
}

test("the page of steps 2 to 4 has what they ask: the word's two hamzahs, the two choices", () => {
  assert.deepEqual(lacks(page), []);
  // broken: the page of a rāwī who reads the word as Ḥafṣ does (he is Ḥafṣ); the page without the first choice
  assert.ok(lacks(pageOf(TOUR_FIRST)).includes(`no ${TOUR_RULE} ruling on ${TOUR_WORD}`));
  assert.ok(lacks({ ...page, keys: page.keys.filter(([name]) => !name.startsWith(TOUR_KEYS[0])) }).includes(`no ${TOUR_KEYS[0]} to choose on the page`));
});

/** Step 3 as its presses go: what each is told, and the two ways then read. */
function tell(cat: Catalogue, presses: [TourKey, string][]): string[] {
  let chosen: Record<string, string> = {};
  return presses.map(([key, w]) => {
    const after = choose(cat, chosen, key, w, cat.keys.find((k) => k.key === key)!.wujuh[0].wajh);
    const s = says(cat, chosen, after, key), now = read(cat, after);
    assert.ok(settle(cat, after), "what a press leaves can be read");
    chosen = after;
    return `${key}=${w}: ${s.kind}${s.kind === "followed" ? ` ${s.from}>${s.to}` : ""} [${now.imala_ya} ${now.badal}]`;
  });
}
const PRESSES: [TourKey, string][] = [["imala_ya", "taqlil"], ["badal", "tul"], ["imala_ya", "fath"], ["badal", "tawassut"], ["imala_ya", "fath"], ["imala_ya", "taqlil"], ["badal", "qasr"]];
const TOLD = [
  "imala_ya=taqlil: followed qasr>tawassut [taqlil tawassut]",   // taqlīl moves the badal
  "badal=tul: both [taqlil tul]",                                // ṭūl moves nothing
  "imala_ya=fath: kept [fath tul]",
  "badal=tawassut: followed fath>taqlil [taqlil tawassut]",      // and tawassuṭ moves the alif
  "imala_ya=fath: start [fath qasr]",                            // a way kept out is taken all the same
  "imala_ya=taqlil: followed qasr>tawassut [taqlil tawassut]",
  "badal=qasr: start [fath qasr]",
];

test("step 3 says what the data does with each press", () => {
  assert.deepEqual(tell(c, PRESSES), TOLD);
  // broken: the data without what ties the two
  const loose = { ...c, constraints: { ...c.constraints, enforced: [] }, relations: undefined, tied: c.tied };
  assert.notDeepEqual(tell(loose, PRESSES.slice(0, 2)), TOLD.slice(0, 2));
});

test("step 3's sentences name the ways it was pressed with and moved to", () => {
  const name = (_: TourKey, w: string) => ({ qasr: "qaṣr", tawassut: "tawassuṭ", tul: "ṭūl", fath: "fatḥ", taqlil: "taqlīl" })[w]!;
  const said = (presses: [TourKey, string][]) => {
    let chosen: Record<string, string> = {}, out = saysText({ kind: "start" }, name, "Warsh", "taqlīl");
    for (const [key, w] of presses) {
      const after = choose(c, chosen, key, w, c.keys.find((k) => k.key === key)!.wujuh[0].wajh);
      out = saysText(says(c, chosen, after, key), name, "Warsh", "taqlīl");
      chosen = after;
    }
    return `${out.h} ${out.p}`;
  };
  assert.equal(said([]), "Now press taqlīl. Warsh reads this alif two ways, so the choice is yours.");
  assert.equal(said(PRESSES.slice(0, 1)), "The badal followed. Qaṣr is not read with taqlīl, so the badal moved to tawassuṭ, and the page was set again.");
  assert.equal(said(PRESSES.slice(0, 2)), "Ṭūl goes with both. With ṭūl the alif is read either way, so nothing else had to move.");
  assert.equal(said([["badal", "tawassut"]]), "The alif followed. Tawassuṭ is not read with fatḥ, so the alif moved to taqlīl, and the page was set again.");
  assert.equal(said(PRESSES.slice(0, 3)), "Nothing else had to move. Fatḥ is read with ṭūl, so it stayed.");
  assert.notEqual(said(PRESSES.slice(0, 2)), said(PRESSES.slice(0, 1)));
});

test("step 4 counts the words the two read differently on the page", () => {
  const mine = resolve(page, {}), theirs = resolve(pageOf(TOUR_FIRST), {});
  const n = compareReadings(mine, theirs).size;
  assert.ok(n > 0, "the two differ");
  assert.equal(compareReadings(mine, mine).size, 0);
  const shown = twoStep(["Warsh", "Ḥafṣ"], ["", ""], n, false);
  assert.ok(shown.includes(`${num(n)} words differ`));
  assert.ok(!twoStep(["Warsh", "Ḥafṣ"], ["", ""], null, false).includes("words differ"));
  // the switch says which of the two is shown
  assert.ok(shown.includes(`aria-checked="true" tabindex="0" data-tour="mine"`));
  assert.ok(twoStep(["Warsh", "Ḥafṣ"], ["", ""], n, true).includes(`aria-checked="true" tabindex="0" data-tour="other"`));
});

test("the last screen speaks of the phone's gestures under the page, of the keys beside it", () => {
  assert.ok(doneStep(false).includes("Swipe the page") && doneStep(false).includes("Tap the line at the foot"));
  assert.ok(!doneStep(true).includes("Swipe the page") && doneStep(true).includes("Press an arrow key"));
});
