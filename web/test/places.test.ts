/** The reader's places and what he keeps: an āyah asked for in Go to (src/nav.ts `splitQuery`), the āyāt of a page
 *  (src/ayat.ts), bookmarks (src/bookmarks.ts) and saved sets of choices (src/sets.ts). Each with an input it must refuse. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { matchSurahs, splitQuery } from "../src/nav.ts";
import { ayahAt, ayatOf, runsOf, wordsOfAyah } from "../src/ayat.ts";
import { listed, readBookmarks, toggled, type Bookmark } from "../src/bookmarks.ts";
import { readSets, sameChosen, suggestedName, withoutSet, withSet } from "../src/sets.ts";
import type { PageView } from "../src/layout.ts";

const SURAHS = [{ n: 1, name: "الفاتحة", en: "Al-Fātiḥah", page: 1 }, { n: 2, name: "البقرة", en: "Al-Baqarah", page: 2 },
  { n: 18, name: "الكهف", en: "Al-Kahf", page: 293 }, { n: 25, name: "الفرقان", en: "Al-Furqān", page: 359 }];

test("Go to: a sūrah and its āyah in one field, however they are written", () => {
  for (const q of ["2:255", " 2 : 255", "2 255", "2.255", "٢:٢٥٥", "۲:۲۵۵"]) {
    assert.deepEqual(splitQuery(q), { surah: "2", ayah: 255 }, q);
    assert.deepEqual(matchSurahs(SURAHS, q).map((s) => s.n), [2], q);
  }
  for (const q of ["kahf 10", "al-kahf:10", "الكهف ١٠", "Al-Kahf 10"]) {
    assert.equal(splitQuery(q).ayah, 10, q);
    assert.deepEqual(matchSurahs(SURAHS, q).map((s) => s.n), [18], q);
  }
  // no āyah: the sūrah as before, also while the āyah is still to be typed
  assert.deepEqual(splitQuery("al-kahf"), { surah: "al-kahf", ayah: null });
  assert.deepEqual(matchSurahs(SURAHS, "2:").map((s) => s.n), [2, 25]);
  assert.deepEqual(matchSurahs(SURAHS, "2").map((s) => s.n), [2, 25]);
  assert.deepEqual(matchSurahs(SURAHS, ""), SURAHS);
  // no such sūrah
  assert.deepEqual(matchSurahs(SURAHS, "115:1"), []);
});

const w = (slot: string) => ({ t: "word", slot, text: "x" }), end = (slot: string, n: number) => ({ t: "ayah", slot, n, text: `(${n})` });
const view = (...lines: object[]) => ({ lines }) as unknown as PageView;
const text = (...items: object[]) => ({ type: "text", n: 1, items });

test("the āyāt of a page: in the rāwī's own numbers, one that began before the page and one that ends after it", () => {
  // Ḥafṣ's 2:1 and 2:2 are one āyah here, as a count that does not end an āyah at 2:1 has it
  const v = view(text(w("1:7:8"), w("1:7:9"), end("1:7:9", 6)), { type: "surah_header", surah: 2, n: 2 },
    text(w("2:1:1"), w("2:2:1")), text(w("2:2:2"), end("2:2:2", 1), w("2:3:1")));
  assert.deepEqual(ayatOf(v).map((a) => [a.surah, a.ayah, a.slots.length, a.end !== null, a.begins]),
    [[1, 6, 2, true, false], [2, 1, 3, true, true], [2, 2, 1, false, true]]);
  assert.deepEqual(wordsOfAyah(v, 2, 1), ["2:1:1", "2:2:1", "2:2:2"]);
  assert.deepEqual(wordsOfAyah(v, 2, 2), ["2:3:1"]);
  assert.equal(ayahAt(v, "2:2:1")?.ayah, 1);
  // not here: another sūrah's, an āyah of a page that says its numbers, a word of another page
  assert.deepEqual(wordsOfAyah(v, 3, 1), []);
  assert.deepEqual(wordsOfAyah(v, 2, 9), []);
  assert.equal(ayahAt(v, "2:9:1"), null);
  // an āyah as long as the page: no end tells its number, and the index says it is this one
  const long = view(text(w("2:282:5"), w("2:282:6")));
  assert.equal(ayatOf(long)[0].ayah, null);
  assert.deepEqual(wordsOfAyah(long, 2, 281), ["2:282:5", "2:282:6"]);
});

test("the boxes of an āyah: one for each line, none over a word that is not of it", () => {
  const b = (slot: string, line: number, x0: number) => ({ slot, line, x0, x1: x0 + 10, y0: line * 20, y1: line * 20 + 20 });
  const words = [b("a", 0, 30), b("b", 0, 20), b("c", 0, 10), b("d", 1, 30), b("e", 1, 20)];
  assert.deepEqual(runsOf(words, new Set(["b", "c", "d"])), [{ x0: 10, x1: 30, y0: 0, y1: 20 }, { x0: 30, x1: 40, y0: 20, y1: 40 }]);
  assert.equal(runsOf(words, new Set(["a", "c"])).length, 2, "the word between them is not in a box");
  assert.deepEqual(runsOf(words, new Set()), []);
});

const mark = (rawi: string, slot: string, at: number, of: "ayah" | "page" = "ayah"): Bookmark => ({ rawi, slot, of, surah: +slot.split(":")[0], ayah: 1, at });

test("bookmarks: put in and taken out, each rāwī's apart, listed newest first or in the muṣḥaf's order", () => {
  const a = mark("warsh", "18:1:1", 1), b = mark("hafs", "2:255:1", 2), c = mark("warsh", "2:9:1", 3);
  const all = [a, b, c].reduce<Bookmark[]>((xs, x) => toggled(xs, x), []);
  assert.deepEqual(listed(all, "newest", null), [c, b, a]);
  assert.deepEqual(listed(all, "place", null), [c, b, a]);
  assert.deepEqual(listed(all, "place", "warsh"), [c, a]);
  // the same āyah in another rāwī's muṣḥaf, and the page that begins with it, are others
  assert.equal(toggled(all, { ...a, rawi: "hafs" }).length, 4);
  assert.equal(toggled(all, { ...a, of: "page" }).length, 4);
  assert.deepEqual(toggled(all, { ...a, at: 99 }), [b, c]);
  // stored and read again; what is not a bookmark is passed over
  assert.deepEqual(readBookmarks(JSON.stringify(all)), all);
  assert.deepEqual(readBookmarks(JSON.stringify([a, { ...b, slot: "two" }, null, { ...c, at: "x" }])), [a]);
  for (const bad of [null, "", "{", "{}", "3"]) assert.deepEqual(readBookmarks(bad), []);
});

test("saved sets: kept by name for each rāwī, the same choices known whatever their order", () => {
  const s = { name: "ṣilah", choices: { mim: "silah", madd: "qasr" }, atStop: {} };
  let sets = withSet({}, "qalun", s);
  sets = withSet(sets, "qalun", { ...s, name: "other", choices: { madd: "tawassut" } });
  assert.deepEqual(sets.qalun.map((x) => x.name), ["ṣilah", "other"]);
  // the same name again replaces it where it stands
  assert.deepEqual(withSet(sets, "qalun", { ...s, choices: {} }).qalun.map((x) => [x.name, Object.keys(x.choices).length]), [["ṣilah", 0], ["other", 1]]);
  assert.ok(sameChosen(s, { choices: { madd: "qasr", mim: "silah" }, atStop: {} }));
  assert.ok(!sameChosen(s, { choices: { madd: "qasr" }, atStop: {} }) && !sameChosen(s, { ...s, atStop: { k: "v" } }));
  assert.deepEqual(readSets(JSON.stringify(sets)), sets);
  assert.deepEqual(withoutSet(withoutSet(sets, "qalun", "ṣilah"), "qalun", "other"), {});
  assert.deepEqual(readSets(JSON.stringify({ warsh: [{ name: "", choices: {}, atStop: {} }, { name: "x", choices: { a: 1 }, atStop: {} }], hafs: 3 })), {});
  for (const bad of [null, "[", "[]", "7"]) assert.deepEqual(readSets(bad), {});
  assert.equal(suggestedName(["tawassuṭ", "ṣilah"]), "tawassuṭ, ṣilah");
  assert.equal(suggestedName(["a".repeat(30), "b".repeat(30), "c"]), `${"a".repeat(30)} +2`);
});
